#!/usr/bin/env bash
# Runs the TASK-004 local download matrix with the final scripts, then the interrupt tests on R5.
# Each cell runs twice: the second run shows rerun behavior. Needs tens of GB in data/spikes/ and a few hours.
# Usage, from anywhere in the repo: docs/agents/planning/product-download/01-research/spikes/run_matrix.sh <log file>
# No -e: a failing cell (or a grep with no matching rows) is a result to record, not a reason to stop.
set -uo pipefail

S=docs/agents/planning/product-download/01-research/spikes
LOG_ARG="${1:?usage: run_matrix.sh <log file>}"
LOG="$(realpath "$LOG_ARG")" || exit 1
# Every path below, including the rm -rf in interrupt(), is relative to the repo root.
cd "$(git rev-parse --show-toplevel)" || exit 1
BASE=(uv run -q --env-file .env python "$S/baseline_download.py")
SA=(uv run -q --with stac-asset --env-file .env python "$S/stac_asset_download.py")
EO=(uv run -q --with eodag --env-file .env python "$S/eodag_download.py")

rows() { grep "^| [a-z]" | grep -v "^| tool"; }

run() {
  local label="$1"
  shift
  for attempt in first rerun; do
    echo "### $label [$attempt] $(date +%T)" >> "$LOG"
    GEO_LOG_LEVEL=WARNING timeout 3600 "$@" 2>&1 | rows >> "$LOG"
  done
}

interrupt() {
  local label="$1" out="$2"
  shift 2
  rm -rf "$out"
  echo "### INTERRUPT $label $(date +%T)" >> "$LOG"
  GEO_LOG_LEVEL=WARNING timeout -s INT 15 "$@" --out "$out" > /dev/null 2>&1
  echo "files after SIGINT at 15 s:" >> "$LOG"
  find "$out" -type f -printf "  %s %P\n" 2>/dev/null | head -12 >> "$LOG"
  echo "rerun:" >> "$LOG"
  GEO_LOG_LEVEL=WARNING timeout 3600 "$@" --out "$out" 2>&1 | rows | head -1 >> "$LOG"
}

for r in R1 R2 R3 R7; do
  run "$r baseline asset" "${BASE[@]}" --row "$r" --out data/spikes/baseline-asset
  run "$r stac-asset asset https" "${SA[@]}" --row "$r" --out data/spikes/stac-asset-asset-https
  run "$r eodag asset https" "${EO[@]}" --row "$r" --out data/spikes/eodag-asset-https
done
run "R1 baseline product" "${BASE[@]}" --row R1 --granularity product --out data/spikes/baseline-product
run "R1 stac-asset product" "${SA[@]}" --row R1 --granularity product --out data/spikes/stac-asset-product
run "R1 eodag product" "${EO[@]}" --row R1 --granularity product --out data/spikes/eodag-product
for r in R4 R5 R6 R8; do
  run "$r baseline asset s3" "${BASE[@]}" --row "$r" --out data/spikes/baseline-asset
  run "$r baseline product s3" "${BASE[@]}" --row "$r" --granularity product --out data/spikes/baseline-product
  for t in https s3; do
    run "$r stac-asset asset $t" "${SA[@]}" --row "$r" --transfer "$t" --out "data/spikes/stac-asset-asset-$t"
    run "$r stac-asset product $t" "${SA[@]}" --row "$r" --granularity product --transfer "$t" --out "data/spikes/stac-asset-product-$t"
    run "$r eodag asset $t" "${EO[@]}" --row "$r" --transfer "$t" --out "data/spikes/eodag-asset-$t"
    run "$r eodag product $t" "${EO[@]}" --row "$r" --granularity product --transfer "$t" --out "data/spikes/eodag-product-$t"
  done
done

interrupt "baseline asset s3" data/spikes/int-baseline-asset "${BASE[@]}" --row R5
interrupt "stac-asset asset https" data/spikes/int-sa-asset-https "${SA[@]}" --row R5 --transfer https
interrupt "stac-asset asset s3" data/spikes/int-sa-asset-s3 "${SA[@]}" --row R5 --transfer s3
interrupt "stac-asset product https" data/spikes/int-sa-product-https "${SA[@]}" --row R5 --granularity product --transfer https
interrupt "eodag asset s3" data/spikes/int-eo-asset-s3 "${EO[@]}" --row R5 --transfer s3
interrupt "eodag product https" data/spikes/int-eo-product-https "${EO[@]}" --row R5 --granularity product --transfer https
interrupt "eodag product s3" data/spikes/int-eo-product-s3 "${EO[@]}" --row R5 --granularity product --transfer s3
echo "### DONE $(date +%T)" >> "$LOG"
