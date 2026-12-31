"""
The camera mast: side-facing cameras, one per rack level, on a pole above the robot's LiDAR.

The TurtleBot3's own camera looks ahead from 0.1 m up, so no rack level above the floor is
ever in its view; docs/03-perception.md has the measurement and the decision. The mast puts a
camera at each level, looking to the robot's left (+y of base_footprint), level, at the height
halfway between that level's location marker and its pallets' labels (nightcount_sim/scene.py):
from the middle of an aisle both are in view. Driving an aisle both ways shows both racks.

Each camera has the TurtleBot3 camera's lens and noise (from its <camera> element in
model.sdf), with another image size. The pole starts above the LiDAR's housing, so it crosses
none of its beams; it is light (0.2 kg), so it does not change how the base drives.

robot_sdf() and robot_urdf() add the same frames to Gazebo's model and to robot_state_publisher.
"""
import math
import xml.etree.ElementTree as ET

POLE_X = -0.064              # m in base_footprint: straight above the LiDAR
POLE_BOTTOM, POLE_TOP, POLE_RADIUS, POLE_MASS = 0.20, 2.70, 0.01, 0.2
LENS_Y = 0.02                # the lens in front of the pole, towards +y
CAMERAS = (('mast_camera_1', 0.30), ('mast_camera_2', 1.44), ('mast_camera_3', 2.64))
YAW = math.pi / 2            # every camera looks along +y of base_footprint
OPTICAL_RPY = (-math.pi / 2, 0.0, -math.pi / 2)   # camera link -> optical frame (z forward)
# 1280 x 960 reads a QR label to 2.0 m up to 45 deg off its normal; the TurtleBot3's 640 x 480
# only to 1.5 m head-on (results/phase3/range-20261231-051142). 5 Hz: a frame every 4 cm at
# 0.2 m/s, so each label is in view for a few dozen frames.
WIDTH, HEIGHT, RATE = 1280, 960, 5


def _num(v):
    return f'{v:.6f}'.rstrip('0').rstrip('.')


def _xyz(*values):
    return ' '.join(_num(v) for v in values)


def _camera_element(model_sdf, width, height):
    """Return the robot camera's <camera> element (lens, clip, noise), resized."""
    camera = ET.fromstring(model_sdf.encode()).find(".//sensor[@name='camera']/camera")
    camera.find('image/width').text, camera.find('image/height').text = str(width), str(height)
    camera.attrib.pop('name', None)
    return ET.tostring(camera, encoding='unicode').strip()


def robot_sdf(model_sdf, width, height, rate):
    """Return the TurtleBot3 model's SDF with the mast and its cameras added."""
    camera = _camera_element(model_sdf, width, height)
    length = POLE_TOP - POLE_BOTTOM
    i = POLE_MASS * (3 * POLE_RADIUS ** 2 + length ** 2) / 12
    parts = [f"""
    <link name="mast_link">
      <pose>{_xyz(POLE_X, 0, (POLE_BOTTOM + POLE_TOP) / 2, 0, 0, 0)}</pose>
      <inertial><mass>{POLE_MASS}</mass><inertia><ixx>{_num(i)}</ixx><iyy>{_num(i)}</iyy>
        <izz>{_num(POLE_MASS * POLE_RADIUS ** 2 / 2)}</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz>
      </inertia></inertial>
      <collision name="mast_collision"><geometry><cylinder><radius>{POLE_RADIUS}</radius>
        <length>{_num(length)}</length></cylinder></geometry></collision>
      <visual name="mast_visual"><geometry><cylinder><radius>{POLE_RADIUS}</radius>
        <length>{_num(length)}</length></cylinder></geometry>
        <material><ambient>0.2 0.2 0.2 1</ambient><diffuse>0.2 0.2 0.2 1</diffuse></material>
      </visual>
    </link>
    <joint name="mast_joint" type="fixed"><parent>base_link</parent><child>mast_link</child>
    </joint>
"""]
    for name, z in CAMERAS:
        parts.append(f"""
    <link name="{name}_link">
      <pose>{_xyz(POLE_X, LENS_Y, z, 0, 0, YAW)}</pose>
      <inertial><mass>0.01</mass><inertia><ixx>1e-6</ixx><iyy>1e-6</iyy><izz>1e-6</izz>
        <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>
      <sensor name="{name}" type="camera">
        <always_on>true</always_on>
        <update_rate>{rate}</update_rate>
        {camera}
        <topic>{name}/image_raw</topic>
        <ignition_frame_id>{name}_optical_frame</ignition_frame_id>
      </sensor>
    </link>
    <joint name="{name}_joint" type="fixed"><parent>base_link</parent><child>{name}_link</child>
    </joint>
""")
    head, tail = model_sdf.rsplit('</model>', 1)
    return head + ''.join(parts) + '  </model>' + tail


def robot_urdf(urdf):
    """Return the TurtleBot3 URDF with the mast's frames added, matching robot_sdf()."""
    length = POLE_TOP - POLE_BOTTOM
    parts = [f"""
  <joint name="mast_joint" type="fixed">
    <origin xyz="{_xyz(POLE_X, 0, (POLE_BOTTOM + POLE_TOP) / 2)}" rpy="0 0 0"/>
    <parent link="base_footprint"/>
    <child link="mast_link"/>
  </joint>
  <link name="mast_link">
    <visual><geometry><cylinder radius="{POLE_RADIUS}" length="{_num(length)}"/></geometry>
    </visual>
  </link>
"""]
    for name, z in CAMERAS:
        parts.append(f"""
  <joint name="{name}_joint" type="fixed">
    <origin xyz="{_xyz(POLE_X, LENS_Y, z)}" rpy="{_xyz(0, 0, YAW)}"/>
    <parent link="base_footprint"/>
    <child link="{name}_link"/>
  </joint>
  <link name="{name}_link"/>
  <joint name="{name}_optical_joint" type="fixed">
    <origin xyz="0 0 0" rpy="{_xyz(*OPTICAL_RPY)}"/>
    <parent link="{name}_link"/>
    <child link="{name}_optical_frame"/>
  </joint>
  <link name="{name}_optical_frame"/>
""")
    head, tail = urdf.rsplit('</robot>', 1)
    return head + ''.join(parts) + '</robot>' + tail
