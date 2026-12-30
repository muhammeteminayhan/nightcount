#!/usr/bin/env bash
# Start a shell with only the nightcount ROS 2 environment.
#   scripts/shell.sh              interactive shell
#   scripts/shell.sh <command>    run one command in the clean environment
# ~/.bashrc is skipped on purpose: it may source other ROS workspaces.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

CLEAN_ENV=(
  HOME="$HOME" USER="${USER:-}" LOGNAME="${LOGNAME:-}" SHELL=/bin/bash
  TERM="${TERM:-xterm-256color}" LANG="${LANG:-en_US.UTF-8}"
  PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
  # Display and session variables, needed by the Gazebo GUI and RViz.
  DISPLAY="${DISPLAY:-}" WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}"
  XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-}" XDG_SESSION_TYPE="${XDG_SESSION_TYPE:-}"
  XAUTHORITY="${XAUTHORITY:-}" DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-}"
)

if [ $# -gt 0 ]; then
  exec env -i "${CLEAN_ENV[@]}" bash -c \
    'source "$0/scripts/env.sh" && exec "$@"' "$ROOT" "$@"
fi
exec env -i "${CLEAN_ENV[@]}" bash --rcfile "$ROOT/scripts/env.sh" -i
