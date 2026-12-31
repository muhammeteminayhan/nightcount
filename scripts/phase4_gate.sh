#!/usr/bin/env bash
# Phase 4 gate: one night survey of a scenario, end to end. Inside scripts/shell.sh:
#
#   scripts/shell.sh scripts/phase4_gate.sh generated/scenarios/s001
#   scripts/shell.sh scripts/phase4_gate.sh generated/scenarios/s001_blocked
#   scripts/shell.sh scripts/phase4_gate.sh <scenario dir> --runs aisle2_east ...   (smoke test)
#
# Simulates the scenario's world with the camera mast, under AMCL and Nav2. label_detector
# records what the cameras read while `survey` drives every coverage run (finishing blocked
# runs from the far end) and returns to the dock, logging every LiDAR scan with its pose. Then
# coverage_report works out from that log which locations were seen, and evaluate_perception
# scores the counts for all racks, using sightings within 2.5 m only (the counting rule from
# Phase 4 on, docs/03-perception.md §7.2). A gate run also compares the coverage with the
# expectation written before the runs (scripts/phase4_expected.py; informational: a difference
# is to be explained, it does not change the exit status).
# Writes results/phase4/<scenario>-<time>/ (committed, failures included); with extra survey
# arguments it is a smoke test and writes to log/phase4/smoke-<scenario>-<time>/ instead.
# Crops and launch logs go to log/phase4/<same name>/ (not committed).
# The whole script is one { ... exit; } block: bash reads it all before running any of it, so an
# edit to this file while a gate runs cannot change the running copy (bash otherwise reads a
# script as it goes, and an edit made during a run once restarted the survey half-way).
{
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; exit 2; }
ROOT="$NIGHTCOUNT_ROOT"
cd "$ROOT"
SCEN="${1:?usage: phase4_gate.sh <scenario dir> [survey arguments]}"
shift
NAME="$(basename "$SCEN")-$(date +%Y%m%d-%H%M%S)"
if [ $# -gt 0 ]; then NAME="smoke-$NAME"; OUT="$ROOT/log/phase4/$NAME"
else OUT="$ROOT/results/phase4/$NAME"; fi
LOGS="$ROOT/log/phase4/$NAME"
mkdir -p "$OUT" "$LOGS"
PGID_FILE="$LOGS/stack.pgid"
# shellcheck source=gate_lib.sh
. "$ROOT/scripts/gate_lib.sh"

commit="$(git rev-parse --short HEAD)"
git diff --quiet HEAD -- || commit="$commit + uncommitted changes"
log "phase4_gate: commit $commit; scenario $SCEN; survey $*; logs $LOGS"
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
  --log "$LOGS/scans.jsonl" "$@" 2>&1 | grep --line-buffered -v '^\[INFO\]' | tee "$LOGS/survey.log"
survey=${PIPESTATUS[0]}
scripts/run_group.sh stop "$LOGS/detector.pgid" > /dev/null
rm -f "$LOGS/detector.pgid"
lines=$(wc -l < "$LOGS/perception/sightings.jsonl" 2>/dev/null || echo 0)
log "survey exit status $survey; $lines sightings; detector: $(tail -1 "$LOGS/detector.log")"
status=$survey
gzip -c "$LOGS/scans.jsonl" > "$OUT/scans.jsonl.gz" 2>/dev/null
gzip -c "$LOGS/perception/sightings.jsonl" > "$OUT/sightings.jsonl.gz" 2>/dev/null

if ros2 pkg executables nightcount_mission | grep -q coverage_report; then
  ros2 run nightcount_mission coverage_report "$LOGS/scans.jsonl" --survey "$OUT/survey.json" \
    --out "$OUT/coverage.json" 2>&1 | tee -a "$OUT/run.txt"
  [ "${PIPESTATUS[0]}" = 0 ] || status=1
  if [ $# -eq 0 ] && [ -f "$OUT/coverage.json" ]; then   # gate runs: against docs/04 §6
    python3 scripts/phase4_expected.py "$OUT/coverage.json" "$(basename "$SCEN")" 2>&1 \
      | tee "$OUT/expected.txt" | tee -a "$OUT/run.txt"
  fi
fi
ros2 run nightcount_eval evaluate_perception "$LOGS/perception" --scenario "$SCEN" \
  --racks A B C D E F --max-distance 2.5 --out "$OUT/perception.json" 2>&1 | tee -a "$OUT/run.txt"
[ "${PIPESTATUS[0]}" = 0 ] || status=1
exit "$status"
}
