#!/usr/bin/env bash
set -uo pipefail

ROOT="/d/paper reproduction/arraydiff-l3"
WINDOWS_ROOT="D:/paper reproduction/arraydiff-l3"
MASTER_LOG="$ROOT/results/ablation_batch.log"
HOOK_MOUNT="src=$WINDOWS_ROOT/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly"

mkdir -p "$ROOT/results"

log() {
  echo "[$(date -Is)] $*" | tee -a "$MASTER_LOG"
}

run_ablation() {
  local tag="$1"
  local outdir="$2"
  local logfile="$3"
  local container="arraydiff-ablation-${tag//_/-}"
  shift 3
  local start end status=0

  mkdir -p "$ROOT/$outdir"
  log "START $tag args=$* out=$outdir container=$container"
  start=$(date +%s)
  MSYS_NO_PATHCONV=1 docker run --rm --network none --name "$container" \
    -e PYTHONPATH=/hook \
    -e ARRAYDIFF_ENABLE_FFT=1 \
    -e ARRAYDIFF_API_SUBSET=Fft \
    -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount "$HOOK_MOUNT" \
    --mount "src=$WINDOWS_ROOT/$outdir,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b 600 -i 6 -m 16 "$@" -r /target \
    > "$ROOT/$logfile" 2>&1 || status=$?
  end=$(date +%s)
  if [ "$status" -eq 0 ]; then
    log "DONE $tag elapsed=$((end - start))s"
  else
    log "FAILED $tag exit=$status elapsed=$((end - start))s log=$logfile"
  fi
  return "$status"
}

if [ "$#" -eq 0 ]; then
  set -- random no_semantic no_custom_fitness
fi

log "Ablation batch start (offline: --network none) tags=$*"
for tag in "$@"; do
  case "$tag" in
    random)
      run_ablation "random" "results/ablation_random_b600" "results/ablation_random_b600_run.log" -a RANDOM || exit $?
      ;;
    no_semantic)
      run_ablation "no_semantic" "results/ablation_no_semantic_b600" "results/ablation_no_semantic_b600_run.log" -e || exit $?
      ;;
    no_custom_fitness)
      run_ablation "no_custom_fitness" "results/ablation_no_custom_fitness_b600" "results/ablation_no_custom_fitness_b600_run.log" -n || exit $?
      ;;
    *)
      log "UNKNOWN tag=$tag"
      exit 2
      ;;
  esac
done
log "Ablation batch complete"
