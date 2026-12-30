#!/usr/bin/env python3
"""Drive a fixed pattern open loop and compare odometry and the LiDAR with ground truth.

    scripts/shell.sh python3 scripts/check_odometry.py [--out FILE]

Needs only the simulation (nightcount_sim sim.launch.py world:=warehouse) with the robot at the
dock, facing aisle 2. After each segment it stops, waits, and reports:
  - odometry error: the motion since the start against the same in /ground_truth/odom, for
    the wheels alone (/odom) and for the odom -> base_footprint transform that Nav2 uses;
  - scan error: the LiDAR returns placed in the world, with the ground-truth pose and the
    base_footprint -> base_scan transform, against the nearest upright or wall of the layout.
Good odometry keeps the first small. A sensor model or frame that disagrees with the world, or a
world that disagrees with the layout, shows up in the second.
"""
import argparse
import math
import os
import sys

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformListener

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_map import distance_to_rects, structures  # noqa: E402
from nightcount_sim.warehouse import build, load_layout  # noqa: E402  (path set by check_map)

# name, linear [m/s], angular [rad/s], sim seconds: out along aisle 2 and back, then turns.
PATTERN = [
    ('forward 4.4 m', 0.22, 0.0, 20.0),
    ('turn left 180 deg', 0.0, 1.0, math.pi),
    ('forward 4.4 m', 0.22, 0.0, 20.0),
    ('turn left 180 deg', 0.0, 1.0, math.pi),
    ('turn right 360 deg', 0.0, -1.0, 2 * math.pi),
    ('circle r 0.4 m', 0.2, 0.5, 4 * math.pi),
]
SETTLE_S = 2.0


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def pose2d(p):
    return (p.position.x, p.position.y, yaw_of(p.orientation))


def error(estimate, truth):
    """Position [m] and signed yaw [rad] error of an estimated motion."""
    return (math.hypot(estimate[0] - truth[0], estimate[1] - truth[1]),
            math.atan2(math.sin(estimate[2] - truth[2]), math.cos(estimate[2] - truth[2])))


def relative(origin, pose):
    """Pose in the frame of origin: the motion since origin."""
    dx, dy = pose[0] - origin[0], pose[1] - origin[1]
    c, s = math.cos(origin[2]), math.sin(origin[2])
    yaw = math.atan2(math.sin(pose[2] - origin[2]), math.cos(pose[2] - origin[2]))
    return (c * dx + s * dy, -s * dx + c * dy, yaw)


class Check(Node):

    def __init__(self):
        super().__init__('check_odometry',
                         parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.odom = self.truth = self.scan = None
        self.create_subscription(Odometry, '/odom', lambda m: setattr(self, 'odom', m), 10)
        self.create_subscription(Odometry, '/ground_truth/odom',
                                 lambda m: setattr(self, 'truth', m), 10)
        self.create_subscription(LaserScan, '/scan', lambda m: setattr(self, 'scan', m),
                                 qos_profile_sensor_data)
        self.cmd = self.create_publisher(Twist, '/cmd_vel', 10)
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self)

    def now(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def hold(self, linear, angular, seconds):
        """Publish one command every 0.05 s of sim time for the given sim seconds."""
        msg = Twist()
        msg.linear.x, msg.angular.z = float(linear), float(angular)
        end, last = self.now() + seconds, -1.0
        while self.now() < end:
            if self.now() - last >= 0.05:
                self.cmd.publish(msg)
                last = self.now()
            rclpy.spin_once(self, timeout_sec=0.05)

    def wait_ready(self):
        while (self.now() <= 0 or None in (self.odom, self.truth, self.scan) or
               not self.tf.can_transform('base_footprint', 'base_scan', Time()) or
               not self.tf.can_transform('odom', 'base_footprint', Time())):
            rclpy.spin_once(self, timeout_sec=0.1)

    def odom_tf(self):
        t = self.tf.lookup_transform('odom', 'base_footprint', Time()).transform
        return (t.translation.x, t.translation.y, yaw_of(t.rotation))

    def scan_error(self, rects):
        """Distances [m] from each LiDAR return, placed with the true pose, to the layout."""
        t = self.tf.lookup_transform('base_footprint', 'base_scan', Time()).transform
        mount = (t.translation.x, t.translation.y, yaw_of(t.rotation))
        x, y, yaw = pose2d(self.truth.pose.pose)
        s = self.scan
        r = np.array(s.ranges)
        a = s.angle_min + s.angle_increment * np.arange(len(r)) + mount[2]
        keep = (r >= s.range_min) & (r <= s.range_max)
        bx = mount[0] + r[keep] * np.cos(a[keep])  # in base_footprint
        by = mount[1] + r[keep] * np.sin(a[keep])
        c, sn = math.cos(yaw), math.sin(yaw)
        points = np.column_stack([x + c * bx - sn * by, y + sn * bx + c * by])
        return distance_to_rects(points, rects)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', help='also write the report to this file')
    parser.add_argument('--layout', default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'nightcount_sim', 'config',
        'warehouse_layout.yaml'))
    args = parser.parse_args()
    rects, _ = structures(build(load_layout(args.layout)))
    rclpy.init()
    node = Check()
    lines = []

    def report(text):
        print(text, flush=True)
        lines.append(text)

    try:
        node.wait_ready()
        node.hold(0.0, 0.0, SETTLE_S)
        odom0, truth0 = pose2d(node.odom.pose.pose), pose2d(node.truth.pose.pose)
        tf0 = node.odom_tf()
        report(f'start: truth ({truth0[0]:.3f}, {truth0[1]:.3f}, {truth0[2]:.3f}), '
               f'odom ({odom0[0]:.3f}, {odom0[1]:.3f}, {odom0[2]:.3f}), '
               f'odom tf ({tf0[0]:.3f}, {tf0[1]:.3f}, {tf0[2]:.3f}) at {node.now():.1f} s sim')
        report('segment              | truth motion x, y, yaw | wheel error m, rad | '
               'tf error m, rad  | returns | to layout: median, p90, max m')
        for name, linear, angular, seconds in PATTERN:
            node.hold(linear, angular, seconds)
            node.hold(0.0, 0.0, SETTLE_S)
            truth = relative(truth0, pose2d(node.truth.pose.pose))
            wheel = error(relative(odom0, pose2d(node.odom.pose.pose)), truth)
            tf = error(relative(tf0, node.odom_tf()), truth)
            d = node.scan_error(rects)
            report(f'{name:20} | {truth[0]:6.3f} {truth[1]:6.3f} {truth[2]:6.3f}   | '
                   f'{wheel[0]:.4f} {wheel[1]:+.4f}   | {tf[0]:.4f} {tf[1]:+.4f} | {len(d):7} | '
                   + (f'{np.median(d):.3f} {np.percentile(d, 90):.3f} {d.max():.3f}'
                      if len(d) else '-'))
    finally:
        node.cmd.publish(Twist())
        if args.out:
            with open(args.out, 'w') as f:
                f.write('\n'.join(lines) + '\n')
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
