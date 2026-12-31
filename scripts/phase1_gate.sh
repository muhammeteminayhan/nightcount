#!/usr/bin/env bash
# Phase 1 gate runs. Run inside the nightcount environment:
#
#   scripts/shell.sh scripts/phase1_gate.sh map       # slam_toolbox mapping drive; saves
#                                                     #   maps/example_warehouse.{pgm,yaml}
#   scripts/shell.sh scripts/phase1_gate.sh tour      # AMCL on that map: gate tour, 3 laps
#   scripts/shell.sh scripts/phase1_gate.sh blocked   # AMCL, a box across aisle 1 at
#                                                     #   wp07_aisle1_mid: gate tour, 1 lap
#   scripts/shell.sh scripts/phase1_gate.sh tour mast # any mode with the robot's camera mast
#                                                     #   (Phase 3); without it by default
#
# Each run refuses to start next to another Gazebo or a leftover nightcount stack, logs PL1
# and load before and after, checks that the layout map is in the global costmap, measures
# the RTF while driving, stops the stack by process group and checks that no Gazebo is left.
# Every attempt keeps its own results/phase1/<mode>-<time>/ (committed, failures included);
# launch logs go to log/phase1/ (not committed).
set -uo pipefail

usage() { sed -n 2,16p "$0"; exit 2; }
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh" >&2; usage; }
MODE="${1:-}"
case "$MODE" in map|tour|blocked) ;; *) usage ;; esac
MAST=false
case "${2:-}" in '') ;; mast) MAST=true ;; *) usage ;; esac

ROOT="$NIGHTCOUNT_ROOT"
STAMP="$(date +%Y%m%d-%H%M%S)"
RUN="$MODE$([ "$MAST" = true ] && echo -mast)-$STAMP"
OUT="$ROOT/results/phase1/$RUN"
LOGS="$ROOT/log/phase1/$RUN"
mkdir -p "$OUT" "$LOGS"
PGID_FILE="$LOGS/stack.pgid"
CONFIG="$ROOT/src/nightcount_mission/config"
MAP="$ROOT/maps/example_warehouse.yaml"
ROUTE="$CONFIG/phase1_tour.yaml"; LAPS=3
[ "$MODE" = map ] && { ROUTE="$CONFIG/mapping_route.yaml"; LAPS=1; }
[ "$MODE" = blocked ] && LAPS=1
# A static box across aisle 1 that covers wp07_aisle1_mid (8.3, -4.9): 1.0 m along the
# aisle, 2.4 m of its 2.5 m width, 1.0 m high (the LiDAR scans at about 0.13 m). Its near
# face is at x = 8.2, so once the robot has seen that face the waypoint is 0.1 m behind an
# obstacle, inside the robot's inscribed radius: no plan can end there, from either side.
# (With the waypoint deep inside the box, the planner would try the box's unseen far side.)
BLOCKER_XYZ=(8.7 -4.9 0.5)
BLOCKER_SDF='<sdf version="1.8"><model name="blocker"><static>true</static><link name="l">
<collision name="c"><geometry><box><size>1.0 2.4 1.0</size></box></geometry></collision>
<visual name="v"><geometry><box><size>1.0 2.4 1.0</size></box></geometry><material>
<ambient>0.9 0.5 0.1 1</ambient><diffuse>0.9 0.5 0.1 1</diffuse></material></visual>
</link></model></sdf>'

log() { echo "$(date +%T) $*" | tee -a "$OUT/run.txt"; }
pl1() {
  local f=/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw
  if [ -r "$f" ]; then echo "$(($(cat "$f") / 1000000)) W"; else echo unreadable; fi
}
machine() { log "$1: PL1 $(pl1), load $(cut -d' ' -f1-3 /proc/loadavg)"; }
# A simulator is found by its executable, not by text in a command line: a shell that only
# mentions "ign gazebo", such as a loop waiting for this run, is no simulator. Fortress's
# `ign gazebo` and the later `gz sim` run as ruby, Gazebo Classic as gzserver.
foreign_gazebo() {
  ps -eo pid,etime,comm,args | awk '($3 ~ /^ruby/ && /ign gazebo|gz sim/) || $3 == "gzserver"' \
    | grep -v nightcount_sim | cut -c1-120
}
our_stack() { ps -eo pid,args | grep -E '[i]gn gazebo.*nightcount_sim|[r]os2 launch nightcount' | cut -c1-120; }

commit="$(git -C "$ROOT" rev-parse --short HEAD)"
git -C "$ROOT" diff --quiet HEAD -- || commit="$commit + uncommitted changes"
log "phase1_gate $MODE: commit $commit; mast $MAST; route $(basename "$ROUTE"), $LAPS lap(s); logs $LOGS"
if [ -n "$(foreign_gazebo)" ]; then log "refusing: another Gazebo runs"; foreign_gazebo | tee -a "$OUT/run.txt"; exit 1; fi
if [ -n "$(our_stack)" ]; then log "refusing: a nightcount stack runs"; our_stack | tee -a "$OUT/run.txt"; exit 1; fi
if [ "$MODE" != map ] && [ ! -f "$MAP" ]; then log "refusing: no $MAP; run the map mode first"; exit 1; fi
machine start

(while true; do foreign_gazebo | sed "s/^/$(date +%T) /"; sleep 5; done) > "$LOGS/foreign_gazebo.log" 2>&1 &
WATCHER=$!
RTF_JOB=""
cleanup() {
  kill "$WATCHER" $RTF_JOB 2>/dev/null
  if [ -f "$PGID_FILE" ]; then
    "$ROOT/scripts/run_group.sh" stop "$PGID_FILE" 2>&1 | while read -r line; do log "$line"; done
  fi
  log "foreign Gazebo samples during the run: $(grep -c . "$LOGS/foreign_gazebo.log")"
  machine end
}
trap cleanup EXIT

slam=false; [ "$MODE" = map ] && slam=true
"$ROOT/scripts/run_group.sh" start "$PGID_FILE" \
  ros2 launch nightcount_nav nav.launch.py "slam:=$slam" "map:=$MAP" "mast:=$MAST" \
  > "$LOGS/launch.log" 2>&1 &

# Wait until a lifecycle node is active. Give up at once if a lifecycle manager has aborted
# its bringup: the node will never be activated (seen in Humble when a get_state response is
# lost at startup, "failed to send response ... (timeout)"). Otherwise give up after 5 min.
wait_active() {
  local end=$((SECONDS + 300))
  while [ "$SECONDS" -lt "$end" ]; do
    if [ "$(timeout 10 ros2 lifecycle get "$1" 2>/dev/null | cut -d' ' -f1)" = active ]; then
      log "$1 active"; return 0
    fi
    if grep -q 'Aborting bringup' "$LOGS/launch.log" 2>/dev/null; then
      log "bringup aborted, $1 will not become active; from $LOGS/launch.log:"
      grep -E 'failed to send response|Failed to change state|Aborting bringup' "$LOGS/launch.log" \
        | cut -c1-220 | tee -a "$OUT/run.txt"
      return 1
    fi
    sleep 5
  done
  log "$1 not active after 5 min; see $LOGS/launch.log"; return 1
}
wait_active /bt_navigator || exit 1
if [ "$MODE" != map ]; then wait_active /amcl || exit 1; fi

if ! python3 "$ROOT/scripts/costmap_section.py" --check > "$OUT/costmap_section.txt" 2>&1; then
  log "layout map check failed; see $OUT/costmap_section.txt"; exit 1
fi
log "layout map in the global costmap, $(tail -1 "$OUT/costmap_section.txt")"

if [ "$MODE" = blocked ]; then
  if ! ros2 run ros_gz_sim create -world warehouse -name blocker -string "$BLOCKER_SDF" \
      -x "${BLOCKER_XYZ[0]}" -y "${BLOCKER_XYZ[1]}" -z "${BLOCKER_XYZ[2]}" > "$LOGS/spawn.log" 2>&1; then
    log "could not spawn the blocker; see $LOGS/spawn.log"; exit 1
  fi
  log "blocker spawned: box 1.0 x 2.4 x 1.0 m centred at (${BLOCKER_XYZ[0]}, ${BLOCKER_XYZ[1]}), near face x = 8.2"
fi

# RTF while driving: one 60 s window, a minute into the tour, in 5 s buckets (as in Phase 0).
(sleep 60; python3 "$ROOT/scripts/measure_rtf.py" --duration 60 --series 5) > "$OUT/rtf.txt" 2>&1 &
RTF_JOB=$!

log "tour started"
timeout 4h ros2 run nightcount_mission tour --route "$ROUTE" --laps "$LAPS" --out "$OUT/tour.json" \
  2>&1 | grep --line-buffered -v '^\[INFO\]' | tee "$LOGS/tour.log"
status=${PIPESTATUS[0]}
log "tour exit status $status"
wait "$RTF_JOB"; RTF_JOB=""
log "RTF while driving: $(grep 'window RTF' "$OUT/rtf.txt" || echo 'not measured; see rtf.txt')"

if [ "$MODE" = map ] && [ "$status" = 0 ]; then
  mkdir -p "$ROOT/maps"  # map_saver does not create it, and fails late, after the whole drive
  if ! ros2 run nav2_map_server map_saver_cli -f "$ROOT/maps/example_warehouse" \
      --ros-args -p save_map_timeout:=10.0 > "$LOGS/map_saver.log" 2>&1; then
    log "map_saver failed; see $LOGS/map_saver.log"; exit 1
  fi
  log "map saved: maps/example_warehouse.{pgm,yaml}"
  python3 "$ROOT/scripts/check_map.py" "$ROOT/maps/example_warehouse.yaml" > "$OUT/map_check.txt" 2>&1
  log "map check: $(grep -E 'within 0.100|uprights' "$OUT/map_check.txt" | tr -s ' ' | paste -sd ';')"
fi
exit "$status"
