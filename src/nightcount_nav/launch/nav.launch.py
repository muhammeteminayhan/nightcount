"""
Bring up Nav2 for the nightcount warehouse, with slam_toolbox or with AMCL.

Usage:
    ros2 launch nightcount_nav nav.launch.py slam:=true     # mapping with slam_toolbox
    ros2 launch nightcount_nav nav.launch.py                # AMCL on the saved SLAM map
    ros2 launch nightcount_nav nav.launch.py sim:=false     # simulation already running
    ros2 launch nightcount_nav nav.launch.py world:=<path to a scenario world.sdf>

Both modes run the full Nav2 navigation stack, whose costmaps use the layout map
(walls and rack footprints from nightcount_sim). AMCL uses the SLAM map only.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    nav_share = get_package_share_directory('nightcount_nav')
    sim_share = get_package_share_directory('nightcount_sim')
    bringup = os.path.join(get_package_share_directory('nav2_bringup'), 'launch')
    params = os.path.join(nav_share, 'config', 'nav2_params.yaml')
    slam_params = os.path.join(nav_share, 'config', 'slam_params.yaml')
    layout_map = os.path.join(sim_share, 'maps', 'warehouse_layout_map.yaml')
    default_map = os.path.join(os.environ.get('NIGHTCOUNT_ROOT', '.'),
                               'maps', 'example_warehouse.yaml')
    slam = LaunchConfiguration('slam')

    def nav2(launch_file, condition=None, **arguments):
        arguments.update(use_sim_time='true', params_file=params, autostart='true')
        return IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(bringup, launch_file)),
            launch_arguments=arguments.items(), condition=condition)

    return LaunchDescription([
        DeclareLaunchArgument('slam', default_value='false',
                              description='true: build a map with slam_toolbox'),
        DeclareLaunchArgument('map', default_value=default_map,
                              description='SLAM map for AMCL (ignored with slam:=true)'),
        DeclareLaunchArgument('sim', default_value='true',
                              description='also start the Gazebo simulation'),
        DeclareLaunchArgument('headless', default_value='true',
                              description='run Gazebo without its GUI'),
        DeclareLaunchArgument('mast', default_value='true',
                              description='add the camera mast to the robot'),
        DeclareLaunchArgument('world', default_value='warehouse',
                              description='world in nightcount_sim/worlds, or an absolute .sdf '
                                          'path such as a generated scenario world'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(sim_share, 'launch', 'sim.launch.py')),
            launch_arguments={'world': LaunchConfiguration('world'),
                              'headless': LaunchConfiguration('headless'),
                              'mast': LaunchConfiguration('mast')}.items(),
            condition=IfCondition(LaunchConfiguration('sim'))),

        # Layout map for the costmaps, with its own lifecycle manager so that it is served
        # in both modes.
        Node(package='nav2_map_server', executable='map_server', name='layout_map_server',
             output='screen', parameters=[params, {'yaml_filename': layout_map}]),
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
             name='lifecycle_manager_layout', output='screen',
             parameters=[{'use_sim_time': True, 'autostart': True,
                          'node_names': ['layout_map_server']}]),

        Node(package='slam_toolbox', executable='async_slam_toolbox_node',
             name='slam_toolbox', output='screen', parameters=[slam_params],
             condition=IfCondition(slam)),
        nav2('localization_launch.py', UnlessCondition(slam), map=LaunchConfiguration('map')),
        nav2('navigation_launch.py'),
    ])
