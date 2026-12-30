#!/usr/bin/env python3
"""Check the simulated drive's velocity and acceleration limits from /odom.

Commands a velocity far above the limits, then measures, in sim time, the top speed and the
average acceleration from rest to 90 % of it, first for a straight run, then for a turn
in place. Run in the nightcount environment against a running simulation, with room ahead:
    scripts/shell.sh python3 scripts/drive_limits_probe.py
"""
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.parameter import Parameter


class Probe(Node):

    def __init__(self):
        super().__init__('drive_limits_probe',
                         parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.samples = []  # (sim time [s], v [m/s], w [rad/s])
        self.create_subscription(Odometry, '/odom', self.on_odom, 50)

    def on_odom(self, msg):
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        self.samples.append((t, msg.twist.twist.linear.x, msg.twist.twist.angular.z))

    def now_s(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def drive(self, v, w, seconds):
        """Publish (v, w) at 20 Hz for `seconds` of sim time; return the samples taken."""
        while self.now_s() == 0.0:  # wait for /clock
            rclpy.spin_once(self, timeout_sec=0.1)
        self.samples.clear()
        cmd = Twist()
        cmd.linear.x, cmd.angular.z = v, w
        end = self.now_s() + seconds
        next_pub = 0.0
        while self.now_s() < end:
            if self.now_s() >= next_pub:
                self.pub.publish(cmd)
                next_pub = self.now_s() + 0.05
            rclpy.spin_once(self, timeout_sec=0.01)
        return list(self.samples)


def report(name, samples, index, unit):
    values = [(s[0], s[index]) for s in samples]
    top = max(abs(v) for _, v in values)
    t0 = next(t for t, v in values if abs(v) > 0.02 * top)
    t90 = next(t for t, v in values if abs(v) >= 0.9 * top)
    accel = 0.9 * top / (t90 - t0) if t90 > t0 else float('inf')
    print(f'{name:8} top {top:.3f} {unit}   rest -> 90 % in {t90 - t0:.3f} s sim   '
          f'mean accel {accel:.2f} {unit}/s')


def main():
    rclpy.init()
    probe = Probe()
    print('command 1.0 m/s straight, then 5.0 rad/s in place (limits: 0.26 m/s, 1.82 rad/s, '
          '1.0 m/s^2, 6.97 rad/s^2)')
    report('linear', probe.drive(1.0, 0.0, 2.0), 1, 'm/s')
    probe.drive(0.0, 0.0, 1.5)
    report('angular', probe.drive(0.0, 5.0, 2.0), 2, 'rad/s')
    probe.drive(0.0, 0.0, 1.5)
    probe.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
