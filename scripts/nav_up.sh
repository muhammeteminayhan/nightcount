#!/usr/bin/env bash
# Start Gazebo (headless) and Nav2 with nav.launch.py, and keep them running only once Nav2 is
# up. Nav2's lifecycle managers bring their nodes up through service calls. Under load a call
# can be lost ("async_send_request failed", "failed to send response"): the manager then aborts
# the bringup and leaves its nodes unconfigured for good. This script waits for bt_navigator and
# amcl to be active. If they are not active within the limit, it stops the whole stack and
# exits 1, so that whoever started it (docker compose, with restart: on-failure) starts it again.
#
#   scripts/shell.sh scripts/nav_up.sh [LIMIT_S [nav.launch.py arguments...]]   # default 600
set -uo pipefail
ROOT="${NIGHTCOUNT_ROOT:?source scripts/env.sh first, or run through scripts/shell.sh}"
LIMIT="${1:-600}"
shift || true
cd "$ROOT"
PGID_FILE="$(mktemp)"
scripts/run_group.sh start "$PGID_FILE" ros2 launch nightcount_nav nav.launch.py "$@" &
launch=$!
stop() { scripts/run_group.sh stop "$PGID_FILE"; }
trap 'stop; exit 143' TERM INT
active() { [ "$(timeout 20 ros2 lifecycle get "$1" 2> /dev/null | cut -d' ' -f1)" = active ]; }
end=$((SECONDS + LIMIT))
until active /bt_navigator && active /amcl; do
  if ! kill -0 "$launch" 2> /dev/null; then echo "nav_up: the launch exited"; exit 1; fi
  if [ "$SECONDS" -ge "$end" ]; then
    echo "nav_up: Nav2 not active after $LIMIT s; stopping the stack, to be started again"
    stop; exit 1
  fi
  timeout 5 tail -f /dev/null
done
echo "nav_up: bt_navigator and amcl active after $SECONDS s"
wait "$launch"
