#!/usr/bin/env bash
# Run a command in its own process group, and stop that whole group the way Ctrl-C would.
#
#   scripts/run_group.sh start <pgid file> <command...>   # blocks until the command exits
#   scripts/run_group.sh stop  <pgid file>                # SIGINT the group, then escalate
#
# Why: `ign gazebo` is a ruby wrapper whose server runs as a separate child. Signalling only
# the `ros2 launch` process reaches the wrapper but not the server, which then outlives the
# launch and keeps publishing on our IGN_PARTITION (docs/01-navigation.md).
set -uo pipefail

cmd="${1:-}"; file="${2:-}"
[ -n "$cmd" ] && [ -n "$file" ] || { sed -n 2,5p "$0"; exit 2; }
shift 2

case "$cmd" in
  start)
    # setsid makes the command a session and process group leader; its PID is the PGID.
    # A shell without job control (any script) starts background commands with SIGINT and
    # SIGQUIT ignored, and exec keeps that: reset both so that SIGINT acts like Ctrl-C.
    exec setsid -w env --default-signal=INT,QUIT bash -c 'echo $$ > "$0"; exec "$@"' "$file" "$@"
    ;;
  stop)
    pgid="$(cat "$file")"
    alive() { pgrep -g "$pgid" >/dev/null; }
    for signal in INT TERM KILL; do
      alive || break
      echo "run_group: SIG$signal to process group $pgid"
      kill -s "$signal" -- "-$pgid" 2>/dev/null
      for _ in $(seq 100); do alive || break; timeout 0.1 tail -f /dev/null; done
    done
    if alive; then echo "run_group: group $pgid still alive:" >&2; pgrep -a -g "$pgid" >&2; exit 1; fi
    leftover="$(ps -eo pid,args | grep '[i]gn gazebo' | grep nightcount)"
    if [ -n "$leftover" ]; then echo "run_group: nightcount Gazebo still running:" >&2
      echo "$leftover" >&2; exit 1; fi
    echo "run_group: group $pgid stopped, no nightcount Gazebo left"
    ;;
  *) sed -n 2,5p "$0"; exit 2 ;;
esac
