#!/usr/bin/env bash
# Headless simulation smoke test: generate a scenario's warehouse world, start Gazebo with the
# robot and the bridge (no GUI, sensors rendered offscreen), and check that every sensor the
# night depends on publishes and that simulated time advances. Used by CI; runs anywhere.
#
#   scripts/shell.sh scripts/sim_smoke.sh [SCENARIO [WORK_DIR [WAIT_S]]]    # s107, temp, 240
set -uo pipefail
ROOT="${NIGHTCOUNT_ROOT:?source scripts/env.sh first, or run through scripts/shell.sh}"
SCENARIO="${1:-s107}"
WORK="${2:-$(mktemp -d)}"
WAIT="${3:-240}"   # s to wait for the first message of each topic
cd "$ROOT"
mkdir -p "$WORK"
WORK="$(cd "$WORK" && pwd)"   # sim.launch.py reads a relative world as a name in its worlds/
[ -f "$WORK/$SCENARIO/world.sdf" ] || ros2 run nightcount_eval generate_scenario \
  "scenarios/$SCENARIO.yaml" --out "$WORK/$SCENARIO" > /dev/null || exit 1

setsid ros2 launch nightcount_sim sim.launch.py headless:=true \
  world:="$WORK/$SCENARIO/world.sdf" > "$WORK/sim.log" 2>&1 &
launch=$!
stop() {
  kill -INT -- "-$launch" 2> /dev/null
  for _ in $(seq 20); do kill -0 "$launch" 2> /dev/null || return 0; timeout 1 tail -f /dev/null; done
  kill -KILL -- "-$launch" 2> /dev/null
}
trap stop EXIT

# With its type given, `ros2 topic echo` waits for a publisher; without it, it gives up at once
# if the topic is not yet known. Best effort matches both reliable and best-effort publishers.
first() {   # first message's field on a topic, or a failure line
  local topic=$1 type=$2 field=$3 out
  if out=$(timeout "$WAIT" ros2 topic echo --once --qos-reliability best_effort \
      --field "$field" "$topic" "$type" 2> "$WORK/echo.err"); then
    echo "ok   $topic (first $field: $(echo "$out" | grep -m1 -o 'sec: [0-9]*'))"
  else
    echo "FAIL $topic: no message in $WAIT s ($(tail -1 "$WORK/echo.err"))"; return 1
  fi
}
failed=0
image=sensor_msgs/msg/Image
for t in "/clock rosgraph_msgs/msg/Clock clock" "/odom nav_msgs/msg/Odometry header.stamp" \
         "/scan sensor_msgs/msg/LaserScan header.stamp" "/camera/image_raw $image header.stamp" \
         "/mast_camera_1/image_raw $image header.stamp" \
         "/mast_camera_2/image_raw $image header.stamp" \
         "/mast_camera_3/image_raw $image header.stamp"; do
  # shellcheck disable=SC2086
  first $t || failed=1
  if [ $failed -ne 0 ] && [ "${t%% *}" = /clock ]; then break; fi   # no clock: nothing runs
done
clock() {
  # echo may print 'A message was lost!!!' before the message: keep the first plain number
  timeout 30 ros2 topic echo --once --field clock.sec /clock rosgraph_msgs/msg/Clock 2> /dev/null |
    grep -m1 -E '^[0-9]+$'
}
a=$(clock); timeout 20 tail -f /dev/null; b=$(clock)
if [ -n "$a" ] && [ -n "$b" ] && [ "$b" -gt "$a" ]; then
  echo "ok   simulated time advanced from $a s to $b s over 20 s of wall time"
else
  echo "FAIL simulated time did not advance ($a, $b)"; failed=1
fi
if [ $failed -ne 0 ]; then
  echo "--- Gazebo topics (ign topic -l):"; timeout 20 ign topic -l 2>&1 | head -20
  echo "--- ROS topics:"; timeout 20 ros2 topic list 2>&1 | head -30
  echo "--- errors in $WORK/sim.log:"; grep -inE 'error|fail|exception|abort|died' "$WORK/sim.log" |
    grep -v SetVisibilityMask | head -30
  echo "--- last lines of $WORK/sim.log"; tail -40 "$WORK/sim.log"
fi
exit $failed
