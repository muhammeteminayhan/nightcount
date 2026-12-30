#!/usr/bin/env bash
# Phase 0 gate: run the six environment checks against a running simulation and
# print their raw output. Start the simulation first, for example:
#   scripts/shell.sh ros2 launch nightcount_sim sim.launch.py headless:=true
# then, from another terminal:
#   scripts/shell.sh scripts/phase0_gate.sh <output dir> 2>&1 | tee gate.log
set -uo pipefail

OUT="${1:-$(mktemp -d)}"
mkdir -p "$OUT"
cd "$NIGHTCOUNT_ROOT"

section() { printf '\n===== %s =====\n$ %s\n' "$1" "$2"; }
foreign_gazebo() { ps -eo pid,etime,args | grep '[i]gn gazebo' | grep -v nightcount_sim | cut -c1-120; }
# Laptop thermal management lowers this limit under sustained load (down to 10 W measured),
# which throttles the CPU and the simulation with it. Log it next to every RTF number.
power_limit() {
  local f=/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw
  if [ -r "$f" ]; then echo "package power limit (intel-rapl-mmio PL1): $(($(cat "$f") / 1000000)) W"
  else echo "package power limit: $f not readable"; fi
}

# Rate and RTF numbers are only valid on a quiet machine. Sample every 5 s for Gazebo
# servers that are not ours, so an overlap with another simulation cannot go unnoticed.
(while true; do foreign_gazebo | sed "s/^/$(date +%T) /"; sleep 5; done) \
  > "$OUT/foreign_gazebo.log" &
WATCHER=$!
trap 'kill $WATCHER 2>/dev/null' EXIT

section "context" "date; isolation variables; load; package power limit; other Gazebo processes"
date -Is
echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY IGN_PARTITION=$IGN_PARTITION"
uptime
power_limit
echo "Gazebo processes not belonging to nightcount:"
foreign_gazebo || true

section "1. ros2 doctor" "ros2 doctor"
ros2 doctor

section "2. topic list" "ros2 topic list -t"
ros2 topic list -t

section "3a. /scan rate (SDF update_rate 5 Hz)" "timeout 12 ros2 topic hz /scan"
timeout 12 ros2 topic hz /scan
section "3b. camera rate (SDF update_rate 30 Hz)" "timeout 12 ros2 topic hz /camera/image_raw"
timeout 12 ros2 topic hz /camera/image_raw
# ros2 topic hz subscribes best-effort. Compare with a reliable subscriber to tell
# messages lost in transport from messages never published.
section "3c. camera delivery, best_effort vs reliable" \
  "python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability <r>"
for r in best_effort reliable; do
  python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image \
    --period 0.0333 --reliability "$r"
done

section "4. TF tree" "ros2 run tf2_tools view_frames  (then cat frames_*.gv)"
(cd "$OUT" && ros2 run tf2_tools view_frames && cat frames_*.gv)

section "5. teleop" "python3 scripts/teleop_probe.py"
python3 scripts/teleop_probe.py

section "6. real-time factor" "python3 scripts/measure_rtf.py --duration 60 --series 5"
python3 scripts/measure_rtf.py --duration 60 --series 5

section "context (end)" "load; package power limit; other Gazebo processes seen during the run (sampled every 5 s)"
uptime
power_limit
if [ -s "$OUT/foreign_gazebo.log" ]; then
  echo "Foreign Gazebo seen during the run (first and last sample):"
  head -1 "$OUT/foreign_gazebo.log"
  tail -1 "$OUT/foreign_gazebo.log"
else
  echo "No foreign Gazebo seen during the run."
fi
date -Is
