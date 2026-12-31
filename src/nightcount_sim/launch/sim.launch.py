"""
Start Gazebo Fortress with the TurtleBot3 Waffle Pi port and bridge it to ROS 2.

Usage:
    ros2 launch nightcount_sim sim.launch.py                   # with the Gazebo GUI
    ros2 launch nightcount_sim sim.launch.py headless:=true    # server only, offscreen sensors
    ros2 launch nightcount_sim sim.launch.py mast:=false       # the robot without its camera mast
"""
import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument,
                            IncludeLaunchDescription, OpaqueFunction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from nightcount_sim import mast as camera_mast


def launch_setup(context):
    sim_share = get_package_share_directory('nightcount_sim')
    world = LaunchConfiguration('world').perform(context)
    headless = LaunchConfiguration('headless').perform(context).lower() == 'true'

    world_path = (world if os.path.isabs(world)
                  else os.path.join(sim_share, 'worlds', f'{world}.sdf'))
    gz_args = f'-r -v 2 {world_path}' + (' -s --headless-rendering' if headless else '')
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': gz_args}.items())

    model = os.path.join(sim_share, 'models', 'turtlebot3_waffle_pi_fortress', 'model.sdf')
    # This URDF ships with turtlebot3_gazebo next to the SDF model and uses the same
    # link and joint names, so robot_state_publisher's TF matches the simulated sensors.
    urdf = os.path.join(get_package_share_directory('turtlebot3_gazebo'),
                        'urdf', 'turtlebot3_waffle_pi.urdf')
    with open(urdf) as f:
        robot_description = f.read()
    extra = []
    if LaunchConfiguration('mast').perform(context).lower() == 'true':
        # The camera mast (nightcount_sim/mast.py) goes into both, with the same frames.
        with open(model) as f:
            sdf = camera_mast.robot_sdf(f.read(), camera_mast.WIDTH, camera_mast.HEIGHT,
                                        camera_mast.RATE)
        model = os.path.join(tempfile.mkdtemp(prefix='nightcount_robot_'), 'model.sdf')
        with open(model, 'w') as f:
            f.write(sdf)
        robot_description = camera_mast.robot_urdf(robot_description)
        topics = [f'/{name}/{kind}@sensor_msgs/msg/{ros}[ignition.msgs.{gz}'
                  for name, _ in camera_mast.CAMERAS
                  for kind, ros, gz in (('image_raw', 'Image', 'Image'),
                                        ('camera_info', 'CameraInfo', 'CameraInfo'))]
        extra.append(Node(package='ros_gz_bridge', executable='parameter_bridge',
                          name='mast_bridge', output='screen', arguments=topics))
    spawn = Node(
        package='ros_gz_sim', executable='create', output='screen',
        arguments=['-name', 'waffle_pi', '-z', '0.01', '-file', model])

    bridge = Node(
        package='ros_gz_bridge', executable='parameter_bridge', output='screen',
        parameters=[{'config_file': os.path.join(sim_share, 'config', 'bridge.yaml')}])

    robot_state_publisher = Node(
        package='robot_state_publisher', executable='robot_state_publisher', output='screen',
        parameters=[{'robot_description': robot_description, 'use_sim_time': True}])

    # odom -> base_footprint from wheel velocity and gyro yaw rate, as on the real robot.
    ekf = Node(
        package='robot_localization', executable='ekf_node', name='ekf_filter_node',
        output='screen', parameters=[os.path.join(sim_share, 'config', 'ekf.yaml')])

    return [gazebo, spawn, bridge, robot_state_publisher, ekf] + extra


def generate_launch_description():
    tb3_models = os.path.join(get_package_share_directory('turtlebot3_gazebo'), 'models')
    return LaunchDescription([
        DeclareLaunchArgument(
            'world', default_value='empty',
            description='World in nightcount_sim/worlds, or an absolute .sdf path'),
        DeclareLaunchArgument('headless', default_value='false',
                              description='Run only the Gazebo server; sensors render offscreen'),
        DeclareLaunchArgument('mast', default_value='true',
                              description='Add the camera mast (nightcount_sim/mast.py)'),
        # The model's meshes are referenced as model://turtlebot3_common/...
        AppendEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH', tb3_models),
        OpaqueFunction(function=launch_setup),
    ])
