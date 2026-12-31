#!/usr/bin/env bash
# Phase 5: one night of a suite scenario, recorded for reconciliation. Inside scripts/shell.sh:
#
#   scripts/shell.sh scripts/phase5_night.sh generated/scenarios/s101
#
# The night of the Phase 4 gate (scripts/phase4_gate.sh), unchanged: the scenario's world with
# the camera mast under AMCL and Nav2, label_detector recording, `survey` driving every coverage
# run and returning to the dock, then coverage_report. Unlike the gate it scores nothing against
# the truth: the suite is held out until the reconciliation is frozen (docs/05-reconcile.md),
# and the scoring runs afterwards from what this records.
# Writes results/phase5/<scenario>-<time>/ (committed, failures included): run.txt,
# survey.json, scans.jsonl.gz, sightings.jsonl.gz, coverage.json. Crops and launch logs go to
# log/phase5/<same name>/ (not committed).
# One { ... exit; } block, so that an edit to this file cannot change a run in progress.
{
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; exit 2; }
ROOT="$NIGHTCOUNT_ROOT"
cd "$ROOT"
SCEN="${1:?usage: phase5_night.sh <scenario dir>}"
NAME="$(basename "$SCEN")-$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/results/phase5/$NAME"
LOGS="$ROOT/log/phase5/$NAME"
mkdir -p "$OUT" "$LOGS"
PGID_FILE="$LOGS/stack.pgid"
# shellcheck source=gate_lib.sh
. "$ROOT/scripts/gate_lib.sh"

commit="$(git rev-parse --short HEAD)"
git diff --quiet HEAD -- || commit="$commit + uncommitted changes"
log "phase5_night: commit $commit; scenario $SCEN; logs $LOGS"
[ -f "$SCEN/world.sdf" ] || { log "refusing: no $SCEN/world.sdf; generate the scenario first"; exit 1; }
log "scenario world.sdf sha256 $(sha256sum "$SCEN/world.sdf" | cut -c1-16)"
if [ -n "$(foreign_gazebo)" ]; then log "refusing: another Gazebo runs"; foreign_gazebo | tee -a "$OUT/run.txt"; exit 1; fi
if [ -n "$(our_stack)" ]; then log "refusing: a nightcount stack runs"; our_stack | tee -a "$OUT/run.txt"; exit 1; fi
machine start

(while true; do foreign_gazebo | sed "s/^/$(date +%T) /"; timeout 5 tail -f /dev/null; done) \
  > "$LOGS/foreign_gazebo.log" 2>&1 &
WATCHER=$!
cleanup() {
  kill "$WATCHER" 2>/dev/null
  for f in "$LOGS/detector.pgid" "$PGID_FILE"; do
    [ -f "$f" ] && scripts/run_group.sh stop "$f" 2>&1 | while read -r line; do log "$line"; done
  done
  log "foreign Gazebo samples during the run: $(grep -c . "$LOGS/foreign_gazebo.log")"
  machine end
}
trap cleanup EXIT

scripts/run_group.sh start "$PGID_FILE" ros2 launch nightcount_nav nav.launch.py \
  "world:=$ROOT/$SCEN/world.sdf" mast:=true > "$LOGS/launch.log" 2>&1 &
wait_active /bt_navigator || exit 1
wait_active /amcl || exit 1

scripts/run_group.sh start "$LOGS/detector.pgid" ros2 run nightcount_perception \
  label_detector --ros-args -p use_sim_time:=true -p "out_dir:=$LOGS/perception" \
  > "$LOGS/detector.log" 2>&1 &
timeout 10 tail -f /dev/null   # let the detector subscribe before the robot moves
log "survey started"
timeout 4h ros2 run nightcount_mission survey --out "$OUT/survey.json" \
  --log "$LOGS/scans.jsonl" 2>&1 | grep --line-buffered -v '^\[INFO\]' | tee "$LOGS/survey.log"
survey=${PIPESTATUS[0]}
scripts/run_group.sh stop "$LOGS/detector.pgid" > /dev/null
rm -f "$LOGS/detector.pgid"
lines=$(wc -l < "$LOGS/perception/sightings.jsonl" 2>/dev/null || echo 0)
log "survey exit status $survey; $lines sightings; detector: $(tail -1 "$LOGS/detector.log")"
status=$survey
gzip -c "$LOGS/scans.jsonl" > "$OUT/scans.jsonl.gz" 2>/dev/null
gzip -c "$LOGS/perception/sightings.jsonl" > "$OUT/sightings.jsonl.gz" 2>/dev/null
ros2 run nightcount_mission coverage_report "$LOGS/scans.jsonl" --survey "$OUT/survey.json" \
  --out "$OUT/coverage.json" 2>&1 | tee -a "$OUT/run.txt"
[ "${PIPESTATUS[0]}" = 0 ] || status=1
exit "$status"
}
