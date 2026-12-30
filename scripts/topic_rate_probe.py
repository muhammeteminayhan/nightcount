#!/usr/bin/env python3
"""Measure the arrival rate and header-stamp spacing of a ROS 2 topic.

The subscription is raw (no deserialization) and header.stamp is read straight from
the CDR bytes, so the probe stays cheap even for large messages such as images.
Run it once with best_effort and once with reliable QoS: if only best_effort misses
messages, they are lost in the transport, not missing at the publisher.

Usage, inside scripts/shell.sh with the simulation running:
  python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image \
      --period 0.0333 --reliability reliable
"""
import argparse
import statistics
import struct
import time

import rclpy
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from rosidl_runtime_py.utilities import get_message

RELIABILITY = {'best_effort': ReliabilityPolicy.BEST_EFFORT,
               'reliable': ReliabilityPolicy.RELIABLE}


def stamp_of(data):
    """Return header.stamp [s] of a raw CDR message whose first field is a Header."""
    endian = '<' if data[1] == 1 else '>'  # encapsulation id 0x0001: CDR little endian
    sec, nanosec = struct.unpack_from(endian + 'iI', data, 4)
    return sec + nanosec * 1e-9


def spread(values_ms):
    return 'min {:.1f}  median {:.1f}  max {:.1f} ms'.format(
        min(values_ms), statistics.median(values_ms), max(values_ms))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('topic')
    parser.add_argument('type', help='message type, e.g. sensor_msgs/msg/Image')
    parser.add_argument('--period', type=float, required=True,
                        help='expected spacing of header stamps [s]')
    parser.add_argument('--reliability', choices=sorted(RELIABILITY), default='best_effort')
    parser.add_argument('--depth', type=int, default=5,
                        help='history depth (ros2 topic hz uses 5)')
    parser.add_argument('--duration', type=float, default=15.0, help='listening time [s]')
    args = parser.parse_args()

    arrivals, stamps = [], []

    def callback(data):
        arrivals.append(time.monotonic())
        stamps.append(stamp_of(data))

    rclpy.init()
    node = rclpy.create_node('topic_rate_probe')
    qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=args.depth,
                     reliability=RELIABILITY[args.reliability])
    node.create_subscription(get_message(args.type), args.topic, callback, qos, raw=True)
    deadline = time.monotonic() + args.duration
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.05)
    node.destroy_node()
    rclpy.shutdown()

    print(f'topic        : {args.topic}  ({args.reliability}, depth {args.depth}, '
          f'{args.duration:.0f} s)')
    if len(stamps) < 2:
        print(f'received     : {len(stamps)} messages, too few to analyse')
        return 1
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    missing = sum(max(round(g / args.period) - 1, 0) for g in gaps)
    rate = (len(stamps) - 1) / (arrivals[-1] - arrivals[0])
    print(f'received     : {len(stamps)} messages, arrival rate {rate:.2f} Hz')
    print(f'stamp gaps   : {spread([g * 1e3 for g in gaps])}  '
          f'(expected {args.period * 1e3:.1f} ms)')
    print(f'missing      : {missing} messages between the first and last received '
          f'({len(stamps) / (len(stamps) + missing):.1%} delivered)')
    print(f'arrival gaps : {spread([(b - a) * 1e3 for a, b in zip(arrivals, arrivals[1:])])}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
