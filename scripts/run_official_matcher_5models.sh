#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -W)"
OUT_BASE="${OUT_BASE:-$ROOT/results/official_matcher_calib_20261226/real_5models_20261226}"
IMAGE="arraydiff-octave-calib:20261226"
PYTHON_BIN="${PYTHON_BIN:-/d/Python312/python.exe}"
MAX_REQUESTS="${MAX_REQUESTS:-270}"
MAX_TOTAL_TOKENS="${MAX_TOTAL_TOKENS:-2000000}"
MIN_INTERVAL="${MIN_INTERVAL:-0}"
APIS="${APIS:-sum,mean,sort,conv,zeros,ones,diag,reshape,transpose,all,diff,trace,max,eye,inv,sin}"
EXPECTED_YAML_COUNT="$("$PYTHON_BIN" -I -c 'import sys; print(len([a for a in sys.argv[1].split(",") if a.strip()]))' "$APIS")"
PROVIDERS="${PROVIDERS:-deepseek,dashscope,zhipu,ark,moonshot}"

mkdir -p "$OUT_BASE"
total_tokens=0
overall_status=0

run_provider() {
  local provider="$1"
  local key_env="$2"
  local upstream="$3"
  local model="$4"
  local port="$5"
  local key="${!key_env:-}"

  if [[ -z "$key" ]]; then
    echo "MISSING_KEY provider=$provider key_env=$key_env"
    return 2
  fi

  local dir="$OUT_BASE/$provider"
  if [[ -e "$dir" ]]; then
    echo "REFUSE_EXISTING provider=$provider dir=$dir"
    return 4
  fi

  mkdir -p "$dir/run_path" "$dir/output"
  "$PYTHON_BIN" -I - "$provider" "$model" "$key_env" "$upstream" "$MAX_REQUESTS" "$MIN_INTERVAL" "$APIS" "$dir/run_config.json" <<'PY'
import json
import sys

provider, model, key_env, upstream, max_requests, min_interval, apis, out_path = sys.argv[1:]
config = {
    "provider": provider,
    "key_env": key_env,
    "model": model,
    "temperature": 1.0,
    "apis": [api.strip() for api in apis.split(",") if api.strip()],
    "max_requests": int(max_requests),
    "min_interval_s": float(min_interval),
    "upstream": upstream,
    "script": "/run/api_matcher.py (official, unmodified)",
    "image": "arraydiff-octave-calib:20261226",
    "octave": "7.3.0",
}
with open(out_path, "w", encoding="utf-8") as f:
    f.write(json.dumps(config, indent=2) + "\n")
PY

  echo "START provider=$provider model=$model max_requests=$MAX_REQUESTS expected_yamls=$EXPECTED_YAML_COUNT port=$port"
  local status=0
  OPENAI_API_KEY="$key" MSYS_NO_PATHCONV=1 docker run --rm --entrypoint sh \
    -e OPENAI_API_KEY \
    -e OPENAI_BASE_URL="http://127.0.0.1:${port}/v1" \
    -e CALIB_PORT="$port" \
    -e CALIB_UPSTREAM="$upstream" \
    -e CALIB_MODEL="$model" \
    -e CALIB_APIS="$APIS" \
    -e CALIB_MAX_REQUESTS="$MAX_REQUESTS" \
    -e CALIB_MIN_INTERVAL="$MIN_INTERVAL" \
    -v "$ROOT/scripts:/calib_scripts:ro" \
    -v "$dir:/calib" \
    "$IMAGE" -c '
set -u
python /calib_scripts/openai_usage_proxy.py --host 127.0.0.1 --port "$CALIB_PORT" --upstream "$CALIB_UPSTREAM" --log /calib/llm_requests.jsonl --max-requests "$CALIB_MAX_REQUESTS" --min-interval "$CALIB_MIN_INTERVAL" > /calib/proxy_server.log 2>&1 &
PROXY_PID=$!
trap "kill $PROXY_PID 2>/dev/null || true" EXIT
python - <<"PY"
import os
import socket
import time

port = int(os.environ["CALIB_PORT"])
for _ in range(100):
    try:
        s = socket.create_connection(("127.0.0.1", port), 0.2)
        s.close()
        break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit("proxy did not start")
PY
cd /run
python -u api_matcher.py \
  --run-path /calib/run_path \
  --npy-matlab-path /run/artifact/npy-matlab-master/npy-matlab \
  --output-dir /calib/output \
  --model-name "$CALIB_MODEL" \
  --temperature 1.0 \
  --octave-apis "$CALIB_APIS" > /calib/matcher.log 2>&1
STATUS=$?
echo "$STATUS" > /calib/matcher_exit_code
exit "$STATUS"
' || status=$?

  printf '%s\n' "$status" > "$dir/host_exit_code"
  if [[ "$status" -ne 0 ]]; then
    overall_status=1
  fi

  local summary_line provider_tokens
  summary_line="$("$PYTHON_BIN" -I - "$dir/llm_requests.jsonl" "$dir/output" <<'PY'
import json
import sys
from pathlib import Path

log_path = Path(sys.argv[1])
output_dir = Path(sys.argv[2])
total = 0
bad_status = 0
blocked = 0
if log_path.exists():
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        usage = row.get("usage") or {}
        value = usage.get("total_tokens")
        if isinstance(value, int):
            total += value
        if row.get("blocked_by_max_requests"):
            blocked += 1
        elif row.get("upstream_status") != 200:
            bad_status += 1
yaml_count = len(list(output_dir.glob("*.yaml"))) if output_dir.exists() else 0
print(f"{total} {bad_status} {blocked} {yaml_count}")
PY
)"
  read -r provider_tokens bad_status blocked yaml_count <<< "$summary_line"
  total_tokens=$((total_tokens + provider_tokens))

  if [[ "$status" -eq 0 && ( "$yaml_count" -ne "$EXPECTED_YAML_COUNT" || "$blocked" -ne 0 ) ]]; then
    status=5
  fi
  printf '%s\n' "$status" > "$dir/verified_exit_code"
  echo "END provider=$provider exit=$status provider_tokens=$provider_tokens yamls=$yaml_count bad_status=$bad_status blocked=$blocked cumulative_tokens=$total_tokens"

  if (( total_tokens >= MAX_TOTAL_TOKENS )); then
    echo "STOP_TOTAL_TOKEN_CAP tokens=$total_tokens cap=$MAX_TOTAL_TOKENS"
    return 3
  fi
  return "$status"
}

for provider in ${PROVIDERS//,/ }; do
  status=0
  case "$provider" in
    deepseek) run_provider deepseek DEEPSEEK_API_KEY https://api.deepseek.com/v1 deepseek-flash 18090 || status=$? ;;
    dashscope) run_provider dashscope DASHSCOPE_API_KEY https://dashscope.aliyuncs.com/compatible-mode/v1 qwen3.8-flash 18091 || status=$? ;;
    zhipu) run_provider zhipu ZHIPU_API_KEY https://open.bigmodel.cn/api/paas/v4 glm-5.3-flash 18092 || status=$? ;;
    ark) run_provider ark ARK_API_KEY https://ark.cn-beijing.volces.com/api/v3 doubao-seed-2-2-turbo-261215 18093 || status=$? ;;
    moonshot) run_provider moonshot MOONSHOT_API_KEY https://api.moonshot.cn/v1 kimi-k3 18094 || status=$? ;;
    *) echo "UNKNOWN_PROVIDER provider=$provider"; status=2 ;;
  esac
  if [[ "$status" -eq 3 ]]; then
    overall_status=3
    break
  elif [[ "$status" -ne 0 ]]; then
    overall_status=1
  fi
done

echo "BATCH_DONE overall_status=$overall_status cumulative_tokens=$total_tokens"
exit "$overall_status"
