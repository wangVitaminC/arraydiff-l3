#!/usr/bin/env bash
set -uo pipefail

ROOT="/d/paper reproduction/arraydiff-l3"
WINDOWS_ROOT="D:/paper reproduction/arraydiff-l3"
HOOK_MOUNT="src=$WINDOWS_ROOT/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly"
SPEC_DIR_REL="results/llm_pilot_to_fuzzer/specs"
SPEC_MOUNT="src=$WINDOWS_ROOT/$SPEC_DIR_REL,target=/spec,type=bind,readonly"

OUT_DIR_REL="${ARRAYDIFF_FIXED_OUT_DIR:-results/requirement_semantics/fixed_rounds}"
OUT_ROOT="$ROOT/$OUT_DIR_REL"
MASTER_LOG="${ARRAYDIFF_FIXED_MASTER_LOG:-$OUT_ROOT/batch.log}"
SEEDS_TEXT="${ARRAYDIFF_FIXED_SEEDS:-20261225 20261226 20261227 20261228 20261229}"
ARMS_TEXT="${ARRAYDIFF_FIXED_ARMS:-baseline reference_aware consensus_aware}"
MAX_ROUNDS="${ARRAYDIFF_FIXED_MAX_ROUNDS:-6}"
BUDGET="${ARRAYDIFF_FIXED_BUDGET:-600}"
DO_AUDIT="${ARRAYDIFF_FIXED_AUDIT:-1}"

if ! [[ "$MAX_ROUNDS" =~ ^[1-9][0-9]*$ ]]; then
  echo "INVALID ARRAYDIFF_FIXED_MAX_ROUNDS=$MAX_ROUNDS" >&2
  exit 2
fi
if ! [[ "$BUDGET" =~ ^[1-9][0-9]*$ ]]; then
  echo "INVALID ARRAYDIFF_FIXED_BUDGET=$BUDGET" >&2
  exit 2
fi

read -r -a SEEDS <<< "$SEEDS_TEXT"
read -r -a ARMS <<< "$ARMS_TEXT"
mkdir -p "$OUT_ROOT/runs" "$OUT_ROOT/audits"

log() {
  echo "[$(date -Is)] $*" | tee -a "$MASTER_LOG"
}

seed_spec_for_arm() {
  case "$1" in
    baseline) echo "spec_reference.json" ;;
    reference_aware) echo "spec_reference.json" ;;
    consensus_aware) echo "spec_llm_consensus.json" ;;
    *) return 1 ;;
  esac
}

semantics_for_arm() {
  case "$1" in
    baseline) echo "0" ;;
    reference_aware|consensus_aware) echo "1" ;;
    *) return 1 ;;
  esac
}

log "Fixed-round requirement-semantics batch start (offline: --network none) arms=$ARMS_TEXT seeds=$SEEDS_TEXT max_rounds=$MAX_ROUNDS budget=$BUDGET"
failed=0
for seed in "${SEEDS[@]}"; do
  if ! [[ "$seed" =~ ^-?[0-9]+$ ]]; then
    log "INVALID seed=$seed"
    exit 2
  fi
  for arm in "${ARMS[@]}"; do
    spec="$(seed_spec_for_arm "$arm")" || { log "UNKNOWN arm=$arm"; exit 2; }
    sem="$(semantics_for_arm "$arm")" || { log "UNKNOWN arm=$arm"; exit 2; }
    out_rel="${OUT_DIR_REL}/runs/${arm}_${seed}"
    out_abs="$ROOT/$out_rel"
    log_abs="$ROOT/${OUT_DIR_REL}/runs/${arm}_${seed}.log"
    container="arraydiff-fixed-${arm//_/-}-${seed}"
    mkdir -p "$out_abs"
    log "START arm=$arm seed=$seed spec=$spec semantics=$sem max_rounds=$MAX_ROUNDS budget=$BUDGET container=$container"
    start=$(date +%s)
    status=0
    MSYS_NO_PATHCONV=1 docker run --rm --network none --name "$container" \
      -e PYTHONPATH=/hook \
      -e ARRAYDIFF_LLM_SPEC_PATH="/spec/$spec" \
      -e ARRAYDIFF_REQUIREMENT_SEMANTICS="$sem" \
      -e ARRAYDIFF_COMPARE_FIX=1 \
      -e ARRAYDIFF_SEED="$seed" \
      -e ARRAYDIFF_MAX_ROUNDS="$MAX_ROUNDS" \
      -e PYTHONHASHSEED=0 \
      --mount "$HOOK_MOUNT" \
      --mount "$SPEC_MOUNT" \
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

if [ "$DO_AUDIT" = "1" ] && [ "$failed" -eq 0 ]; then
  audit_failed=0
  for seed in "${SEEDS[@]}"; do
    for arm in "${ARMS[@]}"; do
      spec="$(seed_spec_for_arm "$arm")"
      audit_out="$OUT_ROOT/audits/${arm}_${seed}.json"
      audit_log="$OUT_ROOT/audits/${arm}_${seed}.log"
      if /d/Python312/python.exe "$ROOT/scripts/llm_pilot_to_fuzzer.py" audit \
        --run-dir "$ROOT/$OUT_DIR_REL/runs/${arm}_${seed}" \
        --spec "$ROOT/$SPEC_DIR_REL/$spec" \
        --output "$audit_out" \
        > "$audit_log" 2>&1; then
        log "AUDIT DONE arm=$arm seed=$seed output=${OUT_DIR_REL}/audits/${arm}_${seed}.json"
      else
        log "AUDIT FAILED arm=$arm seed=$seed log=${OUT_DIR_REL}/audits/${arm}_${seed}.log"
        audit_failed=1
      fi
    done
  done
  if [ "$audit_failed" -eq 0 ]; then
    if /d/Python312/python.exe "$ROOT/scripts/analyze_requirement_semantics.py" \
      --audits-dir "$OUT_ROOT/audits" \
      --output-dir "$OUT_ROOT" \
      > "$OUT_ROOT/summarize.log" 2>&1; then
      log "SUMMARY DONE output=${OUT_DIR_REL}/summary.json"
    else
      log "SUMMARY FAILED log=${OUT_DIR_REL}/summarize.log"
      audit_failed=1
    fi
  fi
  failed="$audit_failed"
fi

log "Fixed-round batch complete failed=$failed"
exit "$failed"
