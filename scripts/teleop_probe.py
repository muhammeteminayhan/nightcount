#!/usr/bin/env python3
"""Drive the robot with teleop_twist_keyboard and report how odometry changed.

teleop_twist_keyboard reads raw key presses from a terminal, so this script runs it
inside a pseudo-terminal and types what a person would: 'i' forward, 'k' stop,
'j' turn left. Odometry is read before and after, so the check shows the keys
actually moved the simulated robot.

    scripts/shell.sh python3 scripts/teleop_probe.py
"""
import math
import os
import pty
import select
import subprocess
import time

import yaml

SPEED = 0.2  # m/s, below the TurtleBot3 Waffle Pi limit of 0.26 m/s
TURN = 0.5   # rad/s
KEYS = [('i', 3.0), ('k', 1.0), ('j', 3.0), ('k', 1.0)]  # (key, seconds before the next key)


def odom_pose():
    """Return (x, y, yaw) from one /odom message."""
    out = subprocess.run(
        ['ros2', 'topic', 'echo', '--once', '/odom', '--field', 'pose.pose'],
        capture_output=True, text=True, timeout=30, check=True).stdout
    pose = yaml.safe_load(out.split('---')[0])
    p, q = pose['position'], pose['orientation']
    yaw = math.atan2(2 * (q['w'] * q['z'] + q['x'] * q['y']), 1 - 2 * (q['y'] ** 2 + q['z'] ** 2))
    return p['x'], p['y'], yaw


def drive():
    """Run teleop_twist_keyboard in a pty, type KEYS, return what it printed."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp('ros2', ['ros2', 'run', 'teleop_twist_keyboard', 'teleop_twist_keyboard',
                           '--ros-args', '-p', f'speed:={SPEED}', '-p', f'turn:={TURN}'])
    printed = b''

    def pump(seconds):  # keep reading so the child never blocks on a full pty buffer
        nonlocal printed
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if select.select([fd], [], [], left)[0]:
                try:
                    printed += os.read(fd, 4096)
                except OSError:
                    return

    pump(4.0)  # node start-up and DDS discovery
    for key, hold in KEYS:
        os.write(fd, key.encode())
        pump(hold)
    os.write(fd, b'\x03')  # Ctrl-C
    pump(2.0)
    os.waitpid(pid, 0)
    return printed.decode(errors='replace')


def main():
    before = odom_pose()
    printed = drive()
    after = odom_pose()
    print('teleop output (last lines):')
    for line in [ln.strip() for ln in printed.replace('\r', '\n').splitlines() if ln.strip()][-4:]:
        print(f'  {line}')
    print(f'keys typed  : {" ".join(f"{k}({t:g}s)" for k, t in KEYS)}  speed={SPEED} turn={TURN}')
    for label, (x, y, yaw) in (('odom before', before), ('odom after ', after)):
        print(f'{label} : x={x:+.3f} y={y:+.3f} yaw={math.degrees(yaw):+.1f} deg')
    dist = math.hypot(after[0] - before[0], after[1] - before[1])
    turn = math.degrees(math.remainder(after[2] - before[2], math.tau))
    print(f'change      : moved {dist:.3f} m, turned {turn:+.1f} deg')


if __name__ == '__main__':
    main()
