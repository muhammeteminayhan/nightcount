#!/usr/bin/env python3
"""Compare sensor positions in TF (upstream URDF) and in Gazebo (ported SDF).

robot_state_publisher builds TF from the URDF, while Gazebo simulates the sensors where
the SDF puts them. Both are ROBOTIS files and they are not guaranteed to agree. This
prints each sensor's position relative to base_footprint in both, and the z difference.

Usage, from the repository root:
  python3 scripts/sensor_offsets.py
"""
import xml.etree.ElementTree as ET

import numpy as np

URDF = '/opt/ros/humble/share/turtlebot3_gazebo/urdf/turtlebot3_waffle_pi.urdf'
SDF = 'src/nightcount_sim/models/turtlebot3_waffle_pi_fortress/model.sdf'
SENSORS = [  # (label, TF frame in the URDF, sensor name in the SDF)
    ('lidar', 'base_scan', 'hls_lfcd_lds'),
    ('camera', 'camera_rgb_optical_frame', 'camera'),
    ('imu', 'imu_link', 'tb3_imu'),
]


def transform(x, y, z, roll, pitch, yaw):
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)
    t = np.eye(4)
    t[:3, :3] = [[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                 [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                 [-sp, cp * sr, cp * cr]]
    t[:3, 3] = [x, y, z]
    return t


def sdf_pose(element):
    pose = element.find('pose')
    return transform(*[float(v) for v in pose.text.split()]) if pose is not None else np.eye(4)


def urdf_positions():
    joints = {}
    for joint in ET.parse(URDF).getroot().iter('joint'):
        origin = joint.find('origin')
        xyz = origin.get('xyz', '0 0 0') if origin is not None else '0 0 0'
        rpy = origin.get('rpy', '0 0 0') if origin is not None else '0 0 0'
        values = [float(v) for v in (xyz + ' ' + rpy).split()]
        joints[joint.find('child').get('link')] = (joint.find('parent').get('link'),
                                                   transform(*values))

    def position(link):
        t = np.eye(4)
        while link != 'base_footprint':
            link, joint_tf = joints[link]
            t = joint_tf @ t
        return t[:3, 3]
    return position


def sdf_positions():
    model = ET.parse(SDF).getroot().find('model')
    return {sensor.get('name'): (sdf_pose(link) @ sdf_pose(sensor))[:3, 3]
            for link in model.findall('link') for sensor in link.findall('sensor')}


def main():
    in_tf, in_gazebo = urdf_positions(), sdf_positions()

    def fmt(v):
        return ' '.join(f'{c:+.3f}' for c in v)
    print(f"{'sensor':8s} {'TF frame':26s} {'TF (URDF) x y z':24s} "
          f"{'Gazebo (SDF) x y z':24s} dz [m]")
    for label, frame, sensor in SENSORS:
        tf_pos, gz_pos = in_tf(frame), in_gazebo[sensor]
        print(f'{label:8s} {frame:26s} {fmt(tf_pos):24s} {fmt(gz_pos):24s} '
              f'{tf_pos[2] - gz_pos[2]:+.3f}')


if __name__ == '__main__':
    main()
