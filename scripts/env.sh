# shellcheck shell=bash
# Source this file to get the nightcount ROS 2 environment.
# Prefer scripts/shell.sh, which starts a clean shell and sources this file.
#
# Sourcing is additive and cannot be undone, so this script refuses to run on
# top of an already-sourced ROS environment: stacking it on another workspace
# would silently make that workspace part of every nightcount build.

if [ -n "${ROS_DISTRO:-}" ] && [ -z "${NIGHTCOUNT_ENV:-}" ]; then
  echo "nightcount: a ROS environment is already sourced in this shell:" >&2
  echo "  AMENT_PREFIX_PATH=${AMENT_PREFIX_PATH:-}" >&2
  echo "nightcount: open a clean shell with scripts/shell.sh instead." >&2
  return 1 2>/dev/null || exit 1
fi

NIGHTCOUNT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export NIGHTCOUNT_ROOT
export NIGHTCOUNT_ENV=1

# shellcheck disable=SC1091
source /opt/ros/humble/setup.bash
if [ -f "$NIGHTCOUNT_ROOT/install/setup.bash" ]; then
  # shellcheck disable=SC1091
  source "$NIGHTCOUNT_ROOT/install/setup.bash"
fi

# Isolation from other ROS 2 / Gazebo processes on the same machine.
export ROS_DOMAIN_ID=31          # DDS: nodes only discover peers with the same ID
export ROS_LOCALHOST_ONLY=1      # DDS traffic stays on the loopback interface
export IGN_PARTITION=nightcount  # gz-transport (Fortress) has its own discovery
# Ignore pip --user packages in ~/.local: they can shadow the apt Python packages ROS
# tools were built against (packaging 26.x there breaks `ros2 doctor`'s PackageCheck).
export PYTHONNOUSERSITE=1

if [[ $- == *i* ]]; then
  case "${PS1:-}" in
    "(nightcount)"*) ;;
    *) PS1="(nightcount) ${PS1:-\\$ }" ;;
  esac
fi
