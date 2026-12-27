#!/usr/bin/env bash
set -uo pipefail

ROOT="/d/paper reproduction/arraydiff-l3"
WINDOWS_ROOT="D:/paper reproduction/arraydiff-l3"
HOOK_MOUNT="src=$WINDOWS_ROOT/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly"

OUT_DIR_REL="${ARRAYDIFF_POSCTRL_OUT_DIR:-results/known_diff_positive_control}"
OUT_ROOT="$ROOT/$OUT_DIR_REL"
MASTER_LOG="${ARRAYDIFF_POSCTRL_MASTER_LOG:-$OUT_ROOT/batch.log}"
SEEDS_TEXT="${ARRAYDIFF_POSCTRL_SEEDS:-20261225 20261226 20261227 20261228 20261229}"
ARMS_TEXT="${ARRAYDIFF_POSCTRL_ARMS:-baseline trigger_aware}"
MAX_ROUNDS="${ARRAYDIFF_POSCTRL_MAX_ROUNDS:-6}"
BUDGET="${ARRAYDIFF_POSCTRL_BUDGET:-600}"
API_SUBSET="${ARRAYDIFF_POSCTRL_API_SUBSET:-Delete,DiagFlat,Trunc,Max,Sum,Mean,PTP,Take,Absolute}"
DO_PROBE="${ARRAYDIFF_POSCTRL_PROBE:-1}"
PROBE_SAMPLES="${ARRAYDIFF_POSCTRL_PROBE_SAMPLES:-200}"
PROBE_SEED="${ARRAYDIFF_POSCTRL_PROBE_SEED:-20261225}"

if ! [[ "$MAX_ROUNDS" =~ ^[1-9][0-9]*$ ]]; then
  echo "INVALID ARRAYDIFF_POSCTRL_MAX_ROUNDS=$MAX_ROUNDS" >&2
  exit 2
fi
if ! [[ "$BUDGET" =~ ^[1-9][0-9]*$ ]]; then
  echo "INVALID ARRAYDIFF_POSCTRL_BUDGET=$BUDGET" >&2
  exit 2
fi

read -r -a SEEDS <<< "$SEEDS_TEXT"
read -r -a ARMS <<< "$ARMS_TEXT"
mkdir -p "$OUT_ROOT/runs" "$OUT_ROOT/probes"

log() {
  echo "[$(date -Is)] $*" | tee -a "$MASTER_LOG"
}

semantics_for_arm() {
  case "$1" in
    baseline) echo "0" ;;
    trigger_aware) echo "1" ;;
    *) return 1 ;;
  esac
}

run_probe() {
  local arm="$1"
  local sem="$2"
  local log_abs="$OUT_ROOT/probes/probe_${arm}.log"
  local container="arraydiff-kd-probe-${arm//_/-}-${PROBE_SEED}"
  log "PROBE START arm=$arm semantics=$sem samples=$PROBE_SAMPLES seed=$PROBE_SEED container=$container"
  local status=0
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "$container" --entrypoint python3 \
    -e PYTHONPATH=/hook \
    -e ARRAYDIFF_KNOWN_DIFF_SEMANTICS="$sem" \
    -e ARRAYDIFF_API_SUBSET="$API_SUBSET" \
    -e ARRAYDIFF_COMPARE_FIX=1 \
    -e PYTHONHASHSEED=0 \
    --mount "$HOOK_MOUNT" \
    --mount "src=$WINDOWS_ROOT/scripts,target=/probe_scripts,type=bind,readonly" \
    --mount "src=$WINDOWS_ROOT/$OUT_DIR_REL/probes,target=/target,type=bind" \
    arraydiff-numpy-222-1264:latest -u /probe_scripts/known_diff_probe.py \
    --output "/target/probe_${arm}.json" \
    --samples "$PROBE_SAMPLES" --seed "$PROBE_SEED" \
    > "$log_abs" 2>&1 || status=$?
  if [ "$status" -eq 0 ]; then
    log "PROBE DONE arm=$arm output=${OUT_DIR_REL}/probes/probe_${arm}.json"
  else
    log "PROBE FAILED arm=$arm exit=$status log=${OUT_DIR_REL}/probes/probe_${arm}.log"
  fi
  return "$status"
}

log "Known-difference positive-control batch start (offline: --network none) arms=$ARMS_TEXT seeds=$SEEDS_TEXT max_rounds=$MAX_ROUNDS budget=$BUDGET api_subset=$API_SUBSET"
failed=0

if [ "$DO_PROBE" = "1" ]; then
  for arm in "${ARMS[@]}"; do
    sem="$(semantics_for_arm "$arm")" || { log "UNKNOWN arm=$arm"; exit 2; }
    if ! run_probe "$arm" "$sem"; then
      failed=1
    fi
  done
fi

for seed in "${SEEDS[@]}"; do
  if ! [[ "$seed" =~ ^-?[0-9]+$ ]]; then
    log "INVALID seed=$seed"
    exit 2
  fi
  for arm in "${ARMS[@]}"; do
    sem="$(semantics_for_arm "$arm")" || { log "UNKNOWN arm=$arm"; exit 2; }
    out_rel="${OUT_DIR_REL}/runs/${arm}_${seed}"
    out_abs="$ROOT/$out_rel"
    log_abs="$ROOT/${OUT_DIR_REL}/runs/${arm}_${seed}.log"
    container="arraydiff-kd-${arm//_/-}-${seed}"
    mkdir -p "$out_abs"
    if [ -f "$out_abs/bench_events.jsonl" ]; then
      mv "$out_abs/bench_events.jsonl" "$out_abs/bench_events.jsonl.$(date +%s).bak"
    fi
    log "START arm=$arm seed=$seed semantics=$sem max_rounds=$MAX_ROUNDS budget=$BUDGET container=$container"
    start=$(date +%s)
    status=0
    MSYS_NO_PATHCONV=1 docker run --rm --network none --name "$container" \
      -e PYTHONPATH=/hook \
      -e ARRAYDIFF_API_SUBSET="$API_SUBSET" \
      -e ARRAYDIFF_KNOWN_DIFF_SEMANTICS="$sem" \
      -e ARRAYDIFF_BENCH_TRACE_PATH=/target/bench_events.jsonl \
      -e ARRAYDIFF_COMPARE_FIX=1 \
      -e ARRAYDIFF_SEED="$seed" \
      -e ARRAYDIFF_MAX_ROUNDS="$MAX_ROUNDS" \
      -e PYTHONHASHSEED=0 \
      --mount "$HOOK_MOUNT" \
      --mount "src=$WINDOWS_ROOT/$out_rel,target=/target,type=bind" \
      arraydiff-numpy-222-1264:latest -b "$BUDGET" -i 5 -m 8 -r /target \
      > "$log_abs" 2>&1 || status=$?
    end=$(date +%s)
    if [ "$status" -eq 0 ]; then
      log "DONE arm=$arm seed=$seed elapsed=$((end - start))s log=${OUT_DIR_REL}/runs/${arm}_${seed}.log"
    else
      log "FAILED arm=$arm seed=$seed exit=$status elapsed=$((end - start))s log=${OUT_DIR_REL}/runs/${arm}_${seed}.log"
      failed=1
    fi
  done
done

if [ "$failed" -eq 0 ]; then
  if /d/Python312/python.exe "$ROOT/scripts/analyze_known_diff_positive_control.py" \
    --runs-dir "$OUT_ROOT/runs" \
    --probe-dir "$OUT_ROOT/probes" \
    --output-dir "$OUT_ROOT" \
    > "$OUT_ROOT/summarize.log" 2>&1; then
    log "SUMMARY DONE output=${OUT_DIR_REL}/summary.json"
  else
    log "SUMMARY FAILED log=${OUT_DIR_REL}/summarize.log"
    failed=1
  fi
fi

log "Known-difference batch complete failed=$failed"
exit "$failed"
