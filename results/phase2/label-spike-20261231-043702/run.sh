#!/usr/bin/env bash
# Spike: render the label world headless, grab a frame through ros_gz_bridge, detect. Inside scripts/shell.sh.
S=/tmp/claude-1000/s/733787895314/scratchpad/spike
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh"; exit 2; }
timeout 120 ign gazebo -s -r --headless-rendering -v 2 "$S/${1:-spike}.sdf" > "$S/gz.log" 2>&1 &
GZ=$!
timeout 100 ros2 run ros_gz_bridge parameter_bridge '/label_cam@sensor_msgs/msg/Image[ignition.msgs.Image' > "$S/bridge.log" 2>&1 &
BR=$!
timeout 60 python3 "$S/grab.py" "$S/${1:-spike}.png"
kill $BR $GZ 2>/dev/null; wait 2>/dev/null
pkill -f "[i]gn gazebo -s -r --headless-rendering -v 2 $S" ; true
