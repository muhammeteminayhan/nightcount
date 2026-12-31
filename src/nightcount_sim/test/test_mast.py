"""Tests for mast.py: Gazebo's mast cameras and robot_state_publisher's frames must agree."""
import os
import xml.etree.ElementTree as ET

import pytest

from nightcount_sim.mast import CAMERAS, HEIGHT, POLE_BOTTOM, RATE, robot_sdf, robot_urdf, WIDTH

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(PACKAGE_DIR, 'models', 'turtlebot3_waffle_pi_fortress', 'model.sdf')
URDF = '<robot name="r"><link name="base_footprint"/></robot>'
LIDAR_TOP = 0.111 + 0.055 / 2   # m: top of the LiDAR's collision cylinder in model.sdf


@pytest.fixture(scope='module')
def sdf():
    with open(MODEL) as f:
        return ET.fromstring(robot_sdf(f.read(), WIDTH, HEIGHT, RATE).encode())


def numbers(text):
    return [float(v) for v in text.split()]


def test_every_mast_camera_has_the_robot_camera_lens(sdf):
    lens = sdf.find(".//sensor[@name='camera']/camera")
    for name, _ in CAMERAS:
        camera = sdf.find(f".//sensor[@name='{name}']/camera")
        for path in ('horizontal_fov', 'clip/near', 'clip/far', 'noise/stddev'):
            assert camera.find(path).text == lens.find(path).text, (name, path)
        assert (camera.find('image/width').text, camera.find('image/height').text) == \
            (str(WIDTH), str(HEIGHT))
        assert sdf.find(f".//sensor[@name='{name}']/update_rate").text == str(RATE)


def test_tf_puts_each_camera_where_gazebo_simulates_it(sdf):
    # The SDF model frame is base_footprint's: that link has no pose of its own in model.sdf.
    assert sdf.find(".//link[@name='base_footprint']/pose") is None
    urdf = ET.fromstring(robot_urdf(URDF).encode())
    for name, z in CAMERAS:
        pose = numbers(sdf.find(f".//link[@name='{name}_link']/pose").text)
        joint = urdf.find(f".//joint[@name='{name}_joint']")
        assert joint.find('parent').get('link') == 'base_footprint'
        origin = joint.find('origin')
        assert numbers(origin.get('xyz')) + numbers(origin.get('rpy')) == pytest.approx(pose)
        assert pose[2] == z
        frame = sdf.find(f".//sensor[@name='{name}']/ignition_frame_id").text
        assert urdf.find(f".//link[@name='{frame}']") is not None


def test_the_pole_stays_above_the_lidar(sdf):
    assert POLE_BOTTOM > LIDAR_TOP
    pose = numbers(sdf.find(".//link[@name='mast_link']/pose").text)
    length = float(sdf.find(".//link[@name='mast_link']/collision/geometry/cylinder/length").text)
    assert pose[2] - length / 2 == pytest.approx(POLE_BOTTOM)
