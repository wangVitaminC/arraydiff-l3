#!/usr/bin/env bash
set -uo pipefail

ROOT="/d/paper reproduction/arraydiff-l3"
WINDOWS_ROOT="D:/paper reproduction/arraydiff-l3"
MASTER_LOG="$ROOT/results/l3plus_batch.log"
HOOK_MOUNT="src=$WINDOWS_ROOT/scripts/arraydiff_subset_hook,target=/hook,type=bind,readonly"

mkdir -p "$ROOT/results"
: > "$MASTER_LOG"

log() {
  echo "[$(date -Is)] $*" | tee -a "$MASTER_LOG"
}

run_fft() {
  local tag="$1"
  local budget="$2"
  local outdir="$3"
  local logfile="$4"
  local container="arraydiff-l3plus-${tag//_/-}"
  local start end status=0

  mkdir -p "$ROOT/$outdir"
  log "START $tag budget=$budget out=$outdir container=$container"
  start=$(date +%s)
  MSYS_NO_PATHCONV=1 docker run --rm --name "$container" \
    -e PYTHONPATH=/hook \
    -e ARRAYDIFF_ENABLE_FFT=1 \
    -e ARRAYDIFF_API_SUBSET=Fft \
    -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount "$HOOK_MOUNT" \
    --mount "src=$WINDOWS_ROOT/$outdir,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b "$budget" -i 6 -m 16 -r /target \
    > "$ROOT/$logfile" 2>&1 || status=$?
  end=$(date +%s)
  if [ "$status" -eq 0 ]; then
    log "DONE $tag elapsed=$((end - start))s"
  else
    log "FAILED $tag exit=$status elapsed=$((end - start))s log=$logfile"
  fi
  return "$status"
}

run_linalg() {
  local tag="linalg_b600_fix"
  local budget=600
  local outdir="results/l3plus_linalg_b600_fix"
  local logfile="results/l3plus_linalg_b600_fix_run.log"
  local container="arraydiff-l3plus-linalg-b600"
  local start end status=0

  mkdir -p "$ROOT/$outdir"
  log "START $tag budget=$budget out=$outdir container=$container"
  start=$(date +%s)
  MSYS_NO_PATHCONV=1 docker run --rm --name "$container" \
    -e PYTHONPATH=/hook \
    -e ARRAYDIFF_API_SUBSET=LinAlg \
    -e ARRAYDIFF_COMPARE_FIX=1 \
    --mount "$HOOK_MOUNT" \
    --mount "src=$WINDOWS_ROOT/$outdir,target=/target,type=bind" \
    arraydiff-numpy-222-1264 -b "$budget" -i 6 -m 16 -r /target \
    > "$ROOT/$logfile" 2>&1 || status=$?
  end=$(date +%s)
  if [ "$status" -eq 0 ]; then
    log "DONE $tag elapsed=$((end - start))s"
  else
    log "FAILED $tag exit=$status elapsed=$((end - start))s log=$logfile"
  fi
  return "$status"
}

log "L3+ batch start"
for r in 2 3 4 5; do
  run_fft "b600_fix_r$r" 600 "results/l3plus_b600_fix_r$r" "results/l3plus_b600_fix_r${r}_run.log" || exit $?
done
run_fft "b1800_fix" 1800 "results/l3plus_b1800_fix" "results/l3plus_b1800_fix_run.log" || exit $?
run_linalg || exit $?
log "L3+ batch complete"
