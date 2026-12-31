#!/usr/bin/env python3
"""Print costmap values along a line across an aisle, to check the inflation profile.

    scripts/shell.sh python3 scripts/costmap_section.py [--topic T] [--x X] [--y0 Y0 --y1 Y1]

Waits for one message on the costmap topic (transient local, like RViz), then prints the
cost of every cell from (x, y0) to (x, y1). Costs: 0 free, 253 inscribed, 254 lethal; the
OccupancyGrid form scales them to 0-100 (100 lethal, 99 inscribed).
"""
import argparse

import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--topic', default='/global_costmap/costmap')
    parser.add_argument('--x', type=float, default=8.3, help='world x of the section [m]')
    parser.add_argument('--y0', type=float, default=-1.3)
    parser.add_argument('--y1', type=float, default=1.3)
    parser.add_argument('--timeout', type=float, default=120.0, help='wall seconds')
    parser.add_argument('--check', action='store_true',
                        help='exit 1 unless both ends are lethal and the middle is passable')
    args = parser.parse_args()

    rclpy.init()
    node = Node('costmap_section')
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                     reliability=ReliabilityPolicy.RELIABLE)
    got = []
    node.create_subscription(OccupancyGrid, args.topic, got.append, qos)
    end = node.get_clock().now().nanoseconds + args.timeout * 1e9
    while not got and node.get_clock().now().nanoseconds < end:
        rclpy.spin_once(node, timeout_sec=0.5)
    if not got:
        raise SystemExit(f'no message on {args.topic} within {args.timeout:.0f} s')
    grid = got[0]
    info = grid.info
    res, ox, oy = info.resolution, info.origin.position.x, info.origin.position.y
    print(f'{args.topic}: {info.width} x {info.height} cells, {res} m, '
          f'origin ({ox:.2f}, {oy:.2f}), frame {grid.header.frame_id}')
    col = int((args.x - ox) / res)
    rows = range(int((args.y0 - oy) / res), int((args.y1 - oy) / res) + 1)
    print(f'section at x = {args.x} m (column {col}):  y [m] -> cost [0-100]')
    line, costs = [], []
    for row in rows:
        y = oy + (row + 0.5) * res
        costs.append(grid.data[row * info.width + col])
        line.append(f'{y:+.3f}:{costs[-1]:3d}')
    for i in range(0, len(line), 6):
        print('  ' + '  '.join(line[i:i + 6]))
    if args.check:
        # Lethal (100) at both rack faces: the layout map is in the costmap. A cheap middle
        # (below inscribed, 99): the aisle is open for the robot.
        ok = costs[0] == 100 and costs[-1] == 100 and min(costs) < 99 and -1 not in costs
        print(f'check: {"ok" if ok else "FAILED"} (ends {costs[0]}, {costs[-1]}; '
              f'minimum {min(costs)})')
        if not ok:
            raise SystemExit(1)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
