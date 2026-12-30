#!/usr/bin/env bash
# Show the Fortress sensor catch-up that the bridge's `lazy: false` setting avoids.
#
# A sensor with no subscribers skips its updates, but its next update time stays on
# the original grid (gz-sensors Sensor::Update: nextUpdateTime += period). The first
# late subscriber then gets one message per physics step (1 ms) until the sensor has
# caught up, and a rendering sensor slows the simulation down meanwhile.
#
# Starts its own headless Gazebo, without the ROS bridge:
#   scripts/shell.sh scripts/late_subscriber_check.sh
set -uo pipefail
cd "$NIGHTCOUNT_ROOT"
export IGN_GAZEBO_RESOURCE_PATH=/opt/ros/humble/share/turtlebot3_gazebo/models
TMP=$(mktemp -d)

# Print the spacing [ms] of the header stamps of the next N messages on a Gazebo topic.
stamp_deltas() {
  timeout 20 ign topic -e -t "$1" -n "$2" | awk -v t="$1" '
    /^header \{/ {inh=1} inh && /^  stamp \{/ {ins=1; s=0; ns=0}
    ins && /sec:/ && !/nsec/ {s=$2} ins && /nsec:/ {ns=$2}
    ins && /^  \}/ {x=s+ns/1e9; if (p!="") d=d sprintf(" %.1f", (x-p)*1000); p=x; ins=0; inh=0}
    END {print t " stamp deltas [ms]:" d}'
}

ign gazebo -s --headless-rendering -r -v 1 src/nightcount_sim/worlds/empty.sdf \
  > "$TMP/gazebo.log" 2>&1 &
GZ=$!
trap 'kill $GZ 2>/dev/null; wait $GZ 2>/dev/null' EXIT
timeout 60 ign topic -e -t /stats -n 1 > /dev/null
ros2 run ros_gz_sim create -world empty -name waffle_pi -z 0.01 \
  -file src/nightcount_sim/models/turtlebot3_waffle_pi_fortress/model.sdf > /dev/null 2>&1
echo "robot spawned at $(date +%T); nothing subscribes to its sensors for 20 s"
sleep 20

echo "[first subscriber on /imu, configured period 5 ms]"
stamp_deltas /imu 12

echo "[first subscriber on /camera/image_raw, configured period 33 ms; RTF measured meanwhile]"
python3 scripts/measure_rtf.py --duration 8 > "$TMP/rtf.txt" &
RTF=$!
timeout 9 ign topic -e -t /camera/image_raw > /dev/null &  # keeps the camera subscribed
SUB=$!
stamp_deltas /camera/image_raw 12
wait "$RTF" "$SUB"
grep -E 'window|instant' "$TMP/rtf.txt"
