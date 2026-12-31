#!/usr/bin/env bash
# Phase 5 diagnostic: each counted suite night's perception scored against its truth.db, as the
# Phase 4 gate did (evaluate_perception, racks A-F, sightings within 2.5 m), from the committed
# sightings.jsonl.gz. Inside scripts/shell.sh, after score_suite:
#
#   scripts/shell.sh scripts/phase5_perception.sh results/phase5/suite results/phase5
#
# Writes <scenario>-perception.json into the score_suite folder. Not part of the reconciliation's
# score (docs/05-reconcile.md section 1.4): it tells a perception miss from a reconciliation one.
set -euo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; exit 2; }
SUITE="${1:?usage: phase5_perception.sh SUITE_DIR RESULTS_DIR}"
RESULTS="${2:?usage: phase5_perception.sh SUITE_DIR RESULTS_DIR}"
cd "$NIGHTCOUNT_ROOT"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
python3 -c 'import json, sys
for s, n in sorted(json.load(open(sys.argv[1]))["per_night"].items()): print(s, n["night"])' \
  "$SUITE/summary.json" | while read -r scenario night; do
  mkdir -p "$TMP/$scenario"
  zcat "$RESULTS/$night/sightings.jsonl.gz" > "$TMP/$scenario/sightings.jsonl"
  ros2 run nightcount_eval evaluate_perception "$TMP/$scenario" \
    --scenario "generated/scenarios/$scenario" --racks A B C D E F --max-distance 2.5 \
    --out "$SUITE/$scenario-perception.json" | grep -v '^ '
done
