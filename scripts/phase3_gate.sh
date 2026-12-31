#!/usr/bin/env bash
# Phase 3 gate: perception in one aisle, scored against ground truth. Inside scripts/shell.sh:
#
#   scripts/shell.sh scripts/phase3_gate.sh [scenario dir]   (default generated/scenarios/s001)
#
# Simulates the scenario's world with the camera mast, under AMCL and Nav2, and drives aisle 1
# twice (phase3_aisle1.yaml: east-bound with rack B on the cameras' side, then west-bound with
# rack A). label_detector writes each pass's sightings and crops to its own directory. Then
# evaluate_perception scores each pass alone and both together, for racks A and B: the visible
# labels read, the pallets and markers counted after dedup (a second pass must not change the
# count), and the address each counted pallet gets, by volume and by nearest marker.
# Like the Phase 1 gate it refuses to start next to another Gazebo, logs PL1 and load, measures
# the RTF while driving, and stops everything by process group.
# Writes results/phase3/gate-<time>/ (committed, failures included); crops and launch logs go
# to log/phase3/gate-<time>/ (not committed).
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; exit 2; }
ROOT="$NIGHTCOUNT_ROOT"
cd "$ROOT"
SCEN="${1:-generated/scenarios/s001}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/results/phase3/gate-$STAMP"
LOGS="$ROOT/log/phase3/gate-$STAMP"
mkdir -p "$OUT" "$LOGS"
PGID_FILE="$LOGS/stack.pgid"
ROUTE="$ROOT/src/nightcount_mission/config/phase3_aisle1.yaml"

log() { echo "$(date +%T) $*" | tee -a "$OUT/run.txt"; }
pl1() {
  local f=/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw
  if [ -r "$f" ]; then echo "$(($(cat "$f") / 1000000)) W"; else echo unreadable; fi
}
machine() { log "$1: PL1 $(pl1), load $(cut -d' ' -f1-3 /proc/loadavg)"; }
foreign_gazebo() {   # by executable, as in phase1_gate.sh; ours runs a world under $ROOT
  ps -eo pid,etime,comm,args | awk '($3 ~ /^ruby/ && /ign gazebo|gz sim/) || $3 == "gzserver"' \
    | grep -v -e nightcount_sim -e "$ROOT/" | cut -c1-120
}
our_stack() { ps -eo pid,args | grep -E '[i]gn gazebo.*nightcount|[r]os2 launch nightcount' | cut -c1-120; }
wait_active() {   # $1: lifecycle node; as in phase1_gate.sh, without its abort check
  local end=$((SECONDS + 300))
  while [ "$SECONDS" -lt "$end" ]; do
    if [ "$(timeout 10 ros2 lifecycle get "$1" 2>/dev/null | cut -d' ' -f1)" = active ]; then
      log "$1 active"; return 0
    fi
    timeout 5 tail -f /dev/null
  done
  log "$1 not active after 5 min; see $LOGS/launch.log"; return 1
}

commit="$(git rev-parse --short HEAD)"
git diff --quiet HEAD -- || commit="$commit + uncommitted changes"
log "phase3_gate: commit $commit; scenario $SCEN; route $(basename "$ROUTE"), 2 passes; logs $LOGS"
[ -f "$SCEN/world.sdf" ] || { log "refusing: no $SCEN/world.sdf; generate the scenario first"; exit 1; }
log "scenario world.sdf sha256 $(sha256sum "$SCEN/world.sdf" | cut -c1-16)"
if [ -n "$(foreign_gazebo)" ]; then log "refusing: another Gazebo runs"; foreign_gazebo | tee -a "$OUT/run.txt"; exit 1; fi
if [ -n "$(our_stack)" ]; then log "refusing: a nightcount stack runs"; our_stack | tee -a "$OUT/run.txt"; exit 1; fi
machine start

(while true; do foreign_gazebo | sed "s/^/$(date +%T) /"; timeout 5 tail -f /dev/null; done) \
  > "$LOGS/foreign_gazebo.log" 2>&1 &
WATCHER=$!
RTF_JOB=""
cleanup() {
  kill "$WATCHER" $RTF_JOB 2>/dev/null
  for f in "$LOGS"/detector*.pgid "$PGID_FILE"; do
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

status=0
for pass in 1 2; do
  scripts/run_group.sh start "$LOGS/detector$pass.pgid" ros2 run nightcount_perception \
    label_detector --ros-args -p use_sim_time:=true -p "out_dir:=$LOGS/pass$pass" \
    > "$LOGS/detector$pass.log" 2>&1 &
  timeout 10 tail -f /dev/null   # let the detector subscribe before the robot moves
  if [ "$pass" = 1 ]; then   # RTF while driving: a 60 s window, a minute into the first pass
    (timeout 60 tail -f /dev/null; python3 scripts/measure_rtf.py --duration 60 --series 5) \
      > "$OUT/rtf.txt" 2>&1 &
    RTF_JOB=$!
  fi
  log "pass $pass: tour started"
  timeout 2h ros2 run nightcount_mission tour --route "$ROUTE" --laps 1 \
    --out "$OUT/tour_pass$pass.json" 2>&1 | grep --line-buffered -v '^\[INFO\]' \
    | tee "$LOGS/tour$pass.log"
  tour=${PIPESTATUS[0]}
  scripts/run_group.sh stop "$LOGS/detector$pass.pgid" > /dev/null
  rm -f "$LOGS/detector$pass.pgid"
  lines=$(wc -l < "$LOGS/pass$pass/sightings.jsonl" 2>/dev/null || echo 0)
  log "pass $pass: tour exit status $tour; $lines sightings; detector: $(tail -1 "$LOGS/detector$pass.log")"
  [ "$tour" = 0 ] || status=$tour
  gzip -c "$LOGS/pass$pass/sightings.jsonl" > "$OUT/pass${pass}_sightings.jsonl.gz" 2>/dev/null
done
[ -n "$RTF_JOB" ] && wait "$RTF_JOB"; RTF_JOB=""
log "RTF while driving: $(grep 'window RTF' "$OUT/rtf.txt" || echo 'not measured; see rtf.txt')"

ros2 run nightcount_eval evaluate_perception "$LOGS/pass1" "$LOGS/pass2" --scenario "$SCEN" \
  --racks A B --out "$OUT/perception.json" 2>&1 | tee -a "$OUT/run.txt"
[ "${PIPESTATUS[0]}" = 0 ] || status=1
exit "$status"
