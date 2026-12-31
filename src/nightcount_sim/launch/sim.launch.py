"""
Start Gazebo Fortress with the TurtleBot3 Waffle Pi port and bridge it to ROS 2.

Usage:
    ros2 launch nightcount_sim sim.launch.py                   # with the Gazebo GUI
    ros2 launch nightcount_sim sim.launch.py headless:=true    # server only, offscreen sensors
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument,
                            IncludeLaunchDescription, OpaqueFunction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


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
    spawn = Node(
        package='ros_gz_sim', executable='create', output='screen',
        arguments=['-name', 'waffle_pi', '-z', '0.01', '-file', model])

    bridge = Node(
        package='ros_gz_bridge', executable='parameter_bridge', output='screen',
        parameters=[{'config_file': os.path.join(sim_share, 'config', 'bridge.yaml')}])

    # This URDF ships with turtlebot3_gazebo next to the SDF model and uses the same
    # link and joint names, so robot_state_publisher's TF matches the simulated sensors.
    urdf = os.path.join(get_package_share_directory('turtlebot3_gazebo'),
                        'urdf', 'turtlebot3_waffle_pi.urdf')
    with open(urdf) as f:
        robot_description = f.read()
    robot_state_publisher = Node(
        package='robot_state_publisher', executable='robot_state_publisher', output='screen',
        parameters=[{'robot_description': robot_description, 'use_sim_time': True}])

    # odom -> base_footprint from wheel velocity and gyro yaw rate, as on the real robot.
    ekf = Node(
        package='robot_localization', executable='ekf_node', name='ekf_filter_node',
        output='screen', parameters=[os.path.join(sim_share, 'config', 'ekf.yaml')])

    return [gazebo, spawn, bridge, robot_state_publisher, ekf]


def generate_launch_description():
    tb3_models = os.path.join(get_package_share_directory('turtlebot3_gazebo'), 'models')
    return LaunchDescription([
        DeclareLaunchArgument(
            'world', default_value='empty',
            description='World in nightcount_sim/worlds, or an absolute .sdf path'),
        DeclareLaunchArgument('headless', default_value='false',
                              description='Run only the Gazebo server; sensors render offscreen'),
        # The model's meshes are referenced as model://turtlebot3_common/...
        AppendEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH', tb3_models),
        OpaqueFunction(function=launch_setup),
    ])
