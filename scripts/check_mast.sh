#!/usr/bin/env bash
# Check the robot's camera mast in a scenario world, headless. Run inside scripts/shell.sh:
#   scripts/shell.sh scripts/check_mast.sh [scenario dir]     (default generated/scenarios/s001)
# 1. Without the mast, then with it: the real-time factor over 30 s, and the machine's power
#    limit (PL1) and load, so the mast's cost in simulation speed is on record. The laptop
#    lowers PL1 under sustained load: each run first waits (up to 5 min) for PL1 to return
#    to its value at the start, so that both runs start from the same power limit.
# 2. With the mast: each camera's frame rate, its TF frame below base_footprint, and one frame
#    of each, taken with the robot moved into aisle 1 facing east (left: rack B) and then
#    west (left: rack A), with the codes read in it.
# Writes results/phase3/mast-<time>/ (run.txt, frames); launch logs go to log/phase3/.
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh"; exit 2; }
cd "$NIGHTCOUNT_ROOT"
SCEN=${1:-generated/scenarios/s001}
OUT=results/phase3/mast-$(date +%Y%m%d-%H%M%S)
LOGS=log/phase3/$(basename "$OUT")
mkdir -p "$OUT" "$LOGS"
exec > >(tee "$OUT/run.txt") 2>&1
PGID_FILE=$LOGS/pgid
PL1=/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw
log() { echo "[$(date +%T)] $*"; }
pl1() { echo $(($(cat $PL1) / 1000000)); }
machine() { log "$1: PL1 $(pl1) W, load $(cut -d' ' -f1-3 /proc/loadavg)"; }
sims() { ps -eo pid,etime,comm,args | awk '($3 ~ /^ruby/ && /ign gazebo|gz sim/) || $3 == "gzserver"' |
  cut -c1-120; }
wait_s() { timeout "$1" tail -f /dev/null; }
PL1_START=$(pl1)
cool() {
  local end=$((SECONDS + 300))
  while [ "$(pl1)" -lt "$PL1_START" ] && [ "$SECONDS" -lt "$end" ]; do wait_s 5; done
}
place() {   # $1: yaw as a quaternion's z and w
  ign service -s /world/warehouse/set_pose --reqtype ignition.msgs.Pose \
    --reptype ignition.msgs.Boolean --timeout 3000 \
    --req "name: \"waffle_pi\", position: {x: 8.3, y: -4.9, z: 0.01}, orientation: {$1}"
  local status=$?
  wait_s 5
  return $status
}

log "check_mast: commit $(git rev-parse --short HEAD)$(git diff --quiet HEAD -- src scripts ||
  echo ' + uncommitted changes'); scenario $SCEN"
[ -z "$(sims)" ] || { log "a simulator is running; not starting another:"; sims; exit 1; }

run() {   # $1: true or false, with or without the mast
  cool
  machine "before mast:=$1"
  scripts/run_group.sh start "$PGID_FILE" ros2 launch nightcount_sim sim.launch.py \
    headless:=true "world:=$PWD/$SCEN/world.sdf" "mast:=$1" > "$LOGS/launch_mast_$1.log" 2>&1 &
  local launch=$!
  # With the type given, echo waits for the topic instead of failing while it does not exist.
  if timeout 120 ros2 topic echo --once /clock rosgraph_msgs/msg/Clock > /dev/null; then
    wait_s 15                                         # let every sensor start
    log "mast:=$1, real-time factor over 30 s:"
    python3 scripts/measure_rtf.py --duration 30 --series 5
    machine "after the RTF window"
    if [ "$1" = true ]; then
      for n in 1 2 3; do
        log "mast_camera_$n: rate and TF"
        python3 scripts/topic_rate_probe.py "/mast_camera_$n/image_raw" sensor_msgs/msg/Image \
          --period 0.2 --reliability reliable --duration 10
        timeout 10 ros2 run tf2_ros tf2_echo base_footprint "mast_camera_${n}_optical_frame" \
          2>&1 | grep -m2 -E 'Translation|Rotation: in RPY \(radian\)'
        timeout 10 ros2 topic echo --once "/mast_camera_$n/camera_info" | awk '
          /frame_id|^height|^width/ {print "  " $0}
          /^k:/ {k = 1; printf "  k:"; next}
          k && /^- / {printf " %s", $2; if (++n == 9) {print ""; k = 0}}'
      done
      log "robot moved into aisle 1 (x 8.3, y -4.9), facing east: its left is rack B"
      place 'w: 1' && python3 scripts/grab_mast_frames.py "$OUT/frames_east" "$SCEN/truth.db"
      log "robot turned to face west: its left is rack A"
      place 'z: 1' && python3 scripts/grab_mast_frames.py "$OUT/frames_west" "$SCEN/truth.db"
    fi
  else
    log "no /clock within 120 s; see $LOGS/launch_mast_$1.log"
  fi
  scripts/run_group.sh stop "$PGID_FILE"
  wait "$launch"   # not a bare wait: that would also wait for the tee of run.txt, forever
}

run false
run true
log "done; simulators left: $(sims | wc -l)"
