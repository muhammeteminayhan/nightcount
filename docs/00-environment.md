# Phase 0 — Environment and stack verification

Dates: 2026-12-29 – 2026-12-30 · Branch: `phase-0-environment`

## Gate summary

The six checks were run on 2026-12-30 with `scripts/phase0_gate.sh` against the headless
simulation (`sim.launch.py headless:=true`, empty world), with no other simulation on the machine.
Run 2 (04:36–04:38) is the reference run; its raw output is in [Gate results](#gate-results).

| # | Check | Expected | Measured (run 2) | Result |
|---|---|---|---|---|
| 1 | `ros2 doctor` | No critical error | `All 5 checks passed`. Warnings only: 69 packages older than the newest Humble sync, the nightcount packages not in rosdistro, publishers without subscribers | Pass |
| 2 | `ros2 topic list` | `/scan`, `/odom`, camera topic, `/tf` | All four, plus `/tf_static`, `/camera/camera_info`, `/imu`, `/joint_states`, `/clock`, `/cmd_vel` | Pass |
| 3 | `ros2 topic hz` | Stable, at the configured rate | `/scan` 4.98 Hz (configured 5 Hz). Camera: every frame reaches a reliable subscriber (30.12 Hz, stamp gaps 32–34 ms); a best-effort subscriber gets 90.3 % of them | Pass, with [finding 1](#finding-1-best-effort-subscribers-lose-camera-frames) |
| 4 | `view_frames` | Complete tree, no broken link | One tree of 12 frames rooted at `odom`: `odom → base_footprint → base_link`, and below `base_link` the camera chain (`camera_link → camera_rgb_frame → camera_rgb_optical_frame`), two casters, `imu_link`, `base_scan` and two wheels ([SVG](img/phase0_tf_tree.svg)) | Pass |
| 5 | Teleop | Odometry updates | 0.598 m forward, then +85.5° turn | Pass |
| 6 | Real-time factor | ≳ 0.8 | 0.995 over 60 s, no physics step ≥ 50 ms. A separate 10-minute headless run: 0.946 | Pass headless, with [finding 2](#finding-2-the-laptop-throttles-sustained-load) |

Check 6 needs a qualification. Under sustained load the laptop lowers its CPU package power
limit, to as little as 10 W, and the simulation slows down with it (finding 2). Headless, the
10-minute run had three 10–20 s dips to 0.40–0.44 after the limit collapsed; every 60 s window
without a collapse measured 0.995. With the Gazebo GUI, the real-time factor falls to 0.17–0.37
between 45 and 75 s after start. Run 1 (04:19–04:22) measured 0.771 headless. It most likely hit
the same limit, but it did not log the limit, so that is not proven.

## Machine

Raw output, collected on the development machine on 2026-12-30 after a reboot (see the note below the block):

```text
$ grep PRETTY_NAME /etc/os-release; uname -r
PRETTY_NAME="Ubuntu 22.04.5 LTS"
6.8.0-163-generic

$ lscpu | grep 'Model name'; nproc; free -h
Model name: 13th Gen Intel(R) Core(TM) i7-13650HX
20
               total        used        free      shared  buff/cache   available
Mem:            31Gi       3.5Gi        24Gi       347Mi       2.7Gi        26Gi

$ nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
name, driver_version, memory.total [MiB]
NVIDIA GeForce RTX 5060 Laptop GPU, 595.112.07, 8151 MiB

$ lspci | grep -Ei 'vga|3d'; prime-select query
00:02.0 VGA compatible controller: Intel Corporation Device a78b (rev 04)
01:00.0 VGA compatible controller: NVIDIA Corporation Device 2d19 (rev a1)
on-demand

$ echo $XDG_SESSION_TYPE
x11

$ dpkg-query -W <key packages>
ignition-fortress 1.0.3-2~jammy
libignition-gazebo6 6.18.0-1~jammy
libignition-rendering6 6.6.4-1~jammy
libignition-sensors6 6.9.0-1~jammy
libignition-transport11 11.4.2-1~jammy
python3-colcon-common-extensions 0.3.0-100
python3-rosdep 0.27.0-1
ros-humble-desktop 0.10.0-1jammy.20261123.221435
ros-humble-nav2-bringup 1.1.20-1jammy.20261123.224650
ros-humble-navigation2 1.1.20-1jammy.20261123.222744
ros-humble-robot-state-publisher 3.0.3-2jammy.20261110.103121
ros-humble-ros-gz 0.244.27-1jammy.20261123.223715
ros-humble-ros-gz-bridge 0.244.27-1jammy.20261110.110817
ros-humble-ros-gz-sim 0.244.27-1jammy.20261110.095230
ros-humble-slam-toolbox 2.6.10-1jammy.20261123.222934
ros-humble-teleop-twist-keyboard 2.4.1-1jammy.20261105.224453
ros-humble-tf2-tools 0.25.24-1jammy.20261105.224917
ros-humble-turtlebot3-description 2.3.7-1jammy.20261110.023046
ros-humble-turtlebot3-gazebo 2.3.8-1jammy.20261110.114008

$ scripts/shell.sh ign gazebo --version
Gazebo Sim, version 6.18.0
Copyright (C) 2018 Open Source Robotics Foundation.
Released under the Apache 2.0 License.

$ python3 --version
Python 3.10.12
```

All stack packages were already installed from the 2026-11-23 Humble sync; `rosdep check`
reports every dependency of the eight packages as satisfied, so Phase 0 installed nothing.
The apt lists were last refreshed on 2026-11-24 and were deliberately not upgraded: `/opt/ros/humble`
is shared with another project whose experiments were running on the same machine.

The machine rebooted on 2026-12-30 at 03:05, between the first measurements and the final ones
below. Before that, unattended-upgrades had installed kernel 6.8.0-163 and the matching NVIDIA 595
open kernel module (2026-12-29 16:22), so the kernel changed from 6.8.0-149 to 6.8.0-163. The ROS
and Gazebo package versions were compared before and after the reboot and are identical. The
desktop session was Wayland (Xwayland on `:0`) before the reboot and is X11 (Xorg on `:1`) after
it. All gate results below were measured after the reboot.

## Stack verification

Checked on 2026-12-29 against the sources below.

| Claim | Source says | Result |
|---|---|---|
| Ubuntu 22.04 support ends | Standard security maintenance: May 2027 (ESM: May 2032) — [ubuntu.com](https://ubuntu.com/about/release-cycle) | May 2027 |
| ROS 2 Humble EOL | "Humble Hawksbill (May 2022 - May 2027)" — [REP 2000](https://github.com/ros-infrastructure/rep/blob/master/rep-2000.rst) | May 2027 |
| Gazebo Fortress EOL | Sep 2021 – May 2027, LTS — [gazebosim.org releases](https://gazebosim.org/docs/latest/releases/) | May 2027 |
| Humble + Fortress pairing | "Recommended combination"; Harmonic is "Possible, but use with caution" — [gazebosim.org](https://gazebosim.org/docs/latest/ros_installation/) | Kept |
| Nav2 on Humble | Listed as "Maintained" (Jazzy: "Active Support") — [docs.nav2.org](https://docs.nav2.org/) | Kept |
| TurtleBot3 Waffle Pi ready in Fortress | `turtlebot3_gazebo` 2.3.8 (humble) depends on `gazebo_ros_pkgs`; its `model.sdf` uses five `libgazebo_ros_*.so` plugins | **No: ported** |

The TurtleBot3 simulation package for Humble targets Gazebo Classic, so the Waffle Pi model was
ported to Fortress in `nightcount_sim` (see [Robot model port](#robot-model-port)).

## Environment isolation

Other ROS 2 workspaces and simulations live on the same machine, and the user's `~/.bashrc`
sources another workspace as an overlay. Every nightcount command therefore runs through
`scripts/shell.sh`, which starts a clean shell and sources `scripts/env.sh`:

| Variable | Value | Why |
|---|---|---|
| `ROS_DOMAIN_ID` | 31 | DDS discovery only sees nodes with the same domain ID |
| `ROS_LOCALHOST_ONLY` | 1 | DDS traffic stays on the loopback interface |
| `IGN_PARTITION` | nightcount | gz-transport has its own discovery, separate from DDS |

`env.sh` refuses to run on top of an already-sourced ROS environment. In the user's normal
terminal it reports the foreign overlay and exits with code 1. It also sets
`PYTHONNOUSERSITE=1`: `packaging` 26.4, installed with `pip --user` in `~/.local`, shadowed
the apt version 21.3 that ROS tools are built against and broke `ros2 doctor`'s package check
with `InvalidVersion: Invalid version: ''`.

## Robot model port

`turtlebot3_gazebo` 2.3.8 ships the Waffle Pi as a Gazebo Classic model.
`src/nightcount_sim/models/turtlebot3_waffle_pi_fortress/` is a copy of that `model.sdf`
(Apache-2.0; attribution in `model.config` and in the file header) with its five Classic plugins
replaced. Geometry, inertia and sensor parameters are unchanged.

| Classic plugin | Fortress replacement |
|---|---|
| `libgazebo_ros_imu_sensor.so` | gz-sensors IMU: `<topic>imu</topic>`, frame `imu_link` |
| `libgazebo_ros_ray_sensor.so` (sensor type `ray`) | sensor type `gpu_lidar`: `<topic>scan</topic>`, frame `base_scan` |
| `libgazebo_ros_camera.so` | `<topic>camera/image_raw</topic>`, frame `camera_rgb_optical_frame` |
| `libgazebo_ros_diff_drive.so` | `ignition-gazebo-diff-drive-system`: `cmd_vel` in, `odom` and `tf` (`odom` → `base_footprint`) out |
| `libgazebo_ros_joint_state_publisher.so` | `ignition-gazebo-joint-state-publisher-system`: `joint_states` |

Sensor parameters, as set in `model.sdf`:

| Sensor | Rate | Parameters |
|---|---|---|
| LiDAR (LDS) | 5 Hz | 360 beams over 0–6.28 rad, range 0.12–3.5 m, 0.015 m resolution |
| Camera | 30 Hz | 640×480 R8G8B8, horizontal FOV 1.0856 rad (62.2°), clip 0.03–100 m |
| IMU | 200 Hz | |
| Odometry | 30 Hz | DiffDrive `odom_publish_frequency` |
| Joint states | every physics step (1 kHz) | Fortress' JointStatePublisher has no rate parameter |

`src/nightcount_sim/config/bridge.yaml` connects the two middlewares. Topic names are the same on
both sides:

| Topic | ROS type | Gazebo type | Direction |
|---|---|---|---|
| `/clock` | `rosgraph_msgs/msg/Clock` | `ignition.msgs.Clock` | Gazebo → ROS |
| `/odom` | `nav_msgs/msg/Odometry` | `ignition.msgs.Odometry` | Gazebo → ROS |
| `/tf` | `tf2_msgs/msg/TFMessage` | `ignition.msgs.Pose_V` | Gazebo → ROS |
| `/joint_states` | `sensor_msgs/msg/JointState` | `ignition.msgs.Model` | Gazebo → ROS |
| `/scan` | `sensor_msgs/msg/LaserScan` | `ignition.msgs.LaserScan` | Gazebo → ROS |
| `/imu` | `sensor_msgs/msg/Imu` | `ignition.msgs.IMU` | Gazebo → ROS |
| `/camera/image_raw` | `sensor_msgs/msg/Image` | `ignition.msgs.Image` | Gazebo → ROS |
| `/camera/camera_info` | `sensor_msgs/msg/CameraInfo` | `ignition.msgs.CameraInfo` | Gazebo → ROS |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `ignition.msgs.Twist` | ROS → Gazebo |

`src/nightcount_sim/launch/sim.launch.py` starts Gazebo (`headless:=true` for server-only with
EGL rendering), spawns the robot, runs the bridge and runs `robot_state_publisher` on the
upstream URDF with `use_sim_time: true`.

## Gate results

`scripts/phase0_gate.sh <output dir>` runs the six checks in order against a running simulation
and prints their raw output. It samples every 5 s for Gazebo servers that are not ours and
reports any it saw, so an overlap with another simulation cannot go unnoticed. Check 3c and the
`--series` output of check 6 were added after run 1; the package power limit lines were added
after run 2.

### Run 2 (reference), 2026-12-30 04:36:25–04:38:44

#### context

```text
$ date; isolation variables; load; other Gazebo processes
2026-12-30T04:36:25+03:00
ROS_DOMAIN_ID=31 ROS_LOCALHOST_ONLY=1 IGN_PARTITION=nightcount
 04:36:25 up  1:30,  1 user,  load average: 1.92, 3.13, 5.50
Gazebo processes not belonging to nightcount:
```

#### 1. ros2 doctor

<details><summary>Raw output (82 lines)</summary>

```text
$ ros2 doctor
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_example has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_lint_cmake has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_lint has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_copyright has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ros2_control_test_assets has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_lint_auto has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_cartographer has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cppcheck has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: rqt_controller_manager has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_flake8 has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_flake8 has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_pep257 has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ros2controlcli has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: transmission_interface has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: hardware_interface has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_gtest has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_copyright has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_auto has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: xacro has been updated to a new version. local: 2.1.1 < latest: 2.2.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_bringup has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_xmllint has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: gps_msgs has been updated to a new version. local: 3.1.1 < latest: 4.1.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: joint_limits has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_uncrustify has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_lint_common has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ros2_control has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: rcl_lifecycle has been updated to a new version. local: 5.3.13 < latest: 5.3.14
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_core has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: parameter_traits has been updated to a new version. local: 0.7.7 < latest: 0.7.8
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_interfaces has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_libraries has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_target_dependencies has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: controller_manager_msgs has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_teleop has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_gmock has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_lint_cmake has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cpplint has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_version has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_include_directories has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: generate_parameter_library_py has been updated to a new version. local: 0.7.7 < latest: 0.7.8
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_test has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: controller_manager has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_navigation2 has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_description has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_cppcheck has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: realtime_tools has been updated to a new version. local: 2.15.1 < latest: 2.15.2
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_include_directories has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: kinematics_interface has been updated to a new version. local: 0.4.3 < latest: 0.4.4
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3_node has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: rcl_yaml_param_parser has been updated to a new version. local: 5.3.13 < latest: 5.3.14
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_python has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_targets has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: controller_interface has been updated to a new version. local: 2.54.4 < latest: 2.55.0
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_dependencies has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_definitions has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_uncrustify has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_cpplint has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_xmllint has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: control_toolbox has been updated to a new version. local: 3.7.1 < latest: 3.7.2
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_libraries has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_pep257 has been updated to a new version. local: 0.12.15 < latest: 0.12.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_gen_version_h has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_export_link_flags has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: ament_cmake_pytest has been updated to a new version. local: 1.3.15 < latest: 1.3.16
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: rcl_action has been updated to a new version. local: 5.3.13 < latest: 5.3.14
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: generate_parameter_library has been updated to a new version. local: 0.7.7 < latest: 0.7.8
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: turtlebot3 has been updated to a new version. local: 2.3.7 < latest: 2.4.1
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 112: UserWarning: rcl has been updated to a new version. local: 5.3.13 < latest: 5.3.14
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/package.py: 119: UserWarning: Cannot find the latest versions of packages: nightcount_sim nightcount_report nightcount_reconcile nightcount_perception nightcount_nav [...] Use `ros2 doctor --report` to see full list.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /camera/camera_info.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /camera/image_raw.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 45: UserWarning: Subscriber without publisher detected on /cmd_vel.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /imu.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /odom.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /robot_description.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /scan.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /tf.
/opt/ros/humble/lib/python3.10/site-packages/ros2doctor/api/topic.py: 42: UserWarning: Publisher without subscriber detected on /tf_static.

All 5 checks passed
```

</details>

#### 2. topic list

```text
$ ros2 topic list -t
/camera/camera_info [sensor_msgs/msg/CameraInfo]
/camera/image_raw [sensor_msgs/msg/Image]
/clock [rosgraph_msgs/msg/Clock]
/cmd_vel [geometry_msgs/msg/Twist]
/imu [sensor_msgs/msg/Imu]
/joint_states [sensor_msgs/msg/JointState]
/odom [nav_msgs/msg/Odometry]
/parameter_events [rcl_interfaces/msg/ParameterEvent]
/robot_description [std_msgs/msg/String]
/rosout [rcl_interfaces/msg/Log]
/scan [sensor_msgs/msg/LaserScan]
/tf [tf2_msgs/msg/TFMessage]
/tf_static [tf2_msgs/msg/TFMessage]
```

#### 3a. /scan rate (SDF update_rate 5 Hz)

```text
$ timeout 12 ros2 topic hz /scan
average rate: 4.944
	min: 0.199s max: 0.208s std dev: 0.00287s window: 6
average rate: 4.973
	min: 0.199s max: 0.208s std dev: 0.00248s window: 12
average rate: 4.979
	min: 0.199s max: 0.208s std dev: 0.00213s window: 17
average rate: 4.975
	min: 0.199s max: 0.208s std dev: 0.00247s window: 22
average rate: 4.979
	min: 0.199s max: 0.208s std dev: 0.00228s window: 27
average rate: 4.981
	min: 0.199s max: 0.208s std dev: 0.00212s window: 32
average rate: 4.978
	min: 0.199s max: 0.210s std dev: 0.00252s window: 37
average rate: 4.978
	min: 0.199s max: 0.210s std dev: 0.00244s window: 42
average rate: 4.980
	min: 0.199s max: 0.210s std dev: 0.00234s window: 47
average rate: 4.982
	min: 0.199s max: 0.210s std dev: 0.00225s window: 52
```

#### 3b. camera rate (SDF update_rate 30 Hz)

```text
$ timeout 12 ros2 topic hz /camera/image_raw
average rate: 25.832
	min: 0.029s max: 0.096s std dev: 0.01477s window: 29
average rate: 22.133
	min: 0.029s max: 0.136s std dev: 0.02406s window: 47
average rate: 23.844
	min: 0.028s max: 0.136s std dev: 0.02122s window: 75
average rate: 25.392
	min: 0.028s max: 0.136s std dev: 0.01832s window: 106
average rate: 24.418
	min: 0.028s max: 0.168s std dev: 0.02183s window: 127
average rate: 24.228
	min: 0.028s max: 0.168s std dev: 0.02192s window: 151
average rate: 24.536
	min: 0.028s max: 0.168s std dev: 0.02242s window: 178
average rate: 25.091
	min: 0.025s max: 0.168s std dev: 0.02101s window: 208
average rate: 25.431
	min: 0.025s max: 0.168s std dev: 0.02026s window: 237
average rate: 25.817
	min: 0.025s max: 0.168s std dev: 0.01927s window: 267
```

#### 3c. camera delivery, best_effort vs reliable

```text
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability <r>
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 408 messages, arrival rate 27.21 Hz
stamp gaps   : min 32.0  median 33.0  max 198.0 ms  (expected 33.3 ms)
missing      : 44 messages between the first and last received (90.3% delivered)
arrival gaps : min 25.7  median 33.2  max 197.8 ms
topic        : /camera/image_raw  (reliable, depth 5, 15 s)
received     : 453 messages, arrival rate 30.12 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 16.0  median 33.2  max 48.0 ms
```

#### 4. TF tree

```text
$ ros2 run tf2_tools view_frames  (then cat frames_*.gv)
[INFO] [1798594645.345863818] [view_frames]: Listening to tf data for 5.0 seconds...
[INFO] [1798594650.346385570] [view_frames]: Generating graph in frames.pdf file...
[INFO] [1798594650.348146582] [view_frames]: Result:tf2_msgs.srv.FrameGraph_Response(frame_yaml="...")  (same content as the .gv graph below)
digraph G {
"base_footprint" -> "base_link"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"odom" -> "base_footprint"[label=" Broadcaster: default_authority\nAverage rate: 29.615\nBuffer length: 4.93\nMost recent transform: 65.722\nOldest transform: 60.792\n"];
"base_link" -> "camera_link"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"camera_link" -> "camera_rgb_frame"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"camera_rgb_frame" -> "camera_rgb_optical_frame"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"base_link" -> "caster_back_left_link"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"base_link" -> "caster_back_right_link"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"base_link" -> "imu_link"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"base_link" -> "base_scan"[label=" Broadcaster: default_authority\nAverage rate: 10000.0\nBuffer length: 0.0\nMost recent transform: 0.0\nOldest transform: 0.0\n"];
"base_link" -> "wheel_left_link"[label=" Broadcaster: default_authority\nAverage rate: 20.202\nBuffer length: 4.95\nMost recent transform: 65.75\nOldest transform: 60.8\n"];
"base_link" -> "wheel_right_link"[label=" Broadcaster: default_authority\nAverage rate: 20.202\nBuffer length: 4.95\nMost recent transform: 65.75\nOldest transform: 60.8\n"];
edge [style=invis];
 subgraph cluster_legend { style=bold; color=black; label ="view_frames Result";
"Recorded at time: 1798594650.3543653"[ shape=plaintext ] ;
}->"odom";
}
```

#### 5. teleop

```text
$ python3 scripts/teleop_probe.py
teleop output (last lines):
  w/x : increase/decrease only linear speed by 10%
  e/c : increase/decrease only angular speed by 10%
  CTRL-C to quit
  currently:	speed 0.20	turn 0.50
keys typed  : i(3s) k(1s) j(3s) k(1s)  speed=0.2 turn=0.5
odom before : x=+0.000 y=+0.000 yaw=+0.0 deg
odom after  : x=+0.598 y=+0.000 yaw=+85.5 deg
change      : moved 0.598 m, turned +85.5 deg
```

#### 6. real-time factor

```text
$ python3 scripts/measure_rtf.py --duration 60 --series 5
messages    : 59711 in a 60 s window
sim time    : 80.123 -> 139.833 s
real time   : 85.402 -> 145.400 s
window RTF  : 0.995
instant RTF : min 0.512  median 1.000  mean 0.996  max 1.105
RTF per 5 s : 1.00 0.99 1.00 0.99 1.00 0.99 1.00 1.00 1.00 0.99 1.00 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
```

#### context (end)

```text
$ load; other Gazebo processes seen during the run (sampled every 5 s)
 04:38:44 up  1:33,  1 user,  load average: 3.45, 3.19, 5.19
No foreign Gazebo seen during the run.
2026-12-30T04:38:44+03:00
```

Notes on the raw output:

- **3a.** The last line, `failed to initialize wait set`, is printed by `ros2 topic hz` when
  `timeout` stops it. It is not a measurement problem.
- **3b.** `ros2 topic hz` subscribes best-effort, so it shows what a best-effort subscriber
  receives, not what the bridge publishes. 3c tells the two apart; see finding 1.
- **4.** `view_frames` prints `Average rate: 10000.0` for transforms from `/tf_static`; that is
  its placeholder for static transforms, not a measured rate. The wheel transforms come from
  `robot_state_publisher` at its default 20 Hz, `odom → base_footprint` from Gazebo's DiffDrive
  at 30 Hz.
- **6.** `window RTF` is elapsed sim time divided by elapsed real time over the 60 s.
  `RTF per 5 s` and `stalls` come from the same `/stats` messages, which Gazebo publishes once per
  1 ms physics step: a step that took ≥ 50 ms of real time counts as a stall.

### All real-time factor measurements

Every RTF window measured on 2026-12-30, in order. All ran with nothing else simulating on the
machine. Times are the start and end of each run as its log prints them.

| Run | Time | Mode | Sim-time window [s] | Window RTF | RTF per 5 s | Steps ≥ 50 ms |
|---|---|---|---|---|---|---|
| Gate run 1, check 6 | 04:19:52–04:22:12 | headless | 80.853 → 127.100 | **0.771** | not recorded | not recorded |
| H0 | 04:29:03–04:30:28 | headless, default environment | 17.449 → 77.146 | 0.995 | 0.99–1.00 | 0 |
| H1 | 04:30:31–04:31:55 | headless, `DISPLAY` unset | 19.957 → 79.649 | 0.995 | 0.99–1.00 | 0 |
| H2 | 04:31:58–04:33:22 | headless, only the NVIDIA EGL vendor | 19.891 → 79.598 | 0.995 | 0.99–1.00 | 0 |
| H3 | 04:33:25–04:34:50 | headless, PRIME offload variables | 16.952 → 76.651 | 0.995 | 0.99–1.00 | 0 |
| Gate run 2, check 6 | 04:36:25–04:38:44 | headless | 80.123 → 139.833 | 0.995 | 0.99–1.00 | 0 |
| GUI, Intel iGPU | 04:39:25–04:40:55 | GUI, server and GUI on Mesa `iris` | 22.591 → 52.198 | **0.493** | 0.98 0.99 0.98 0.99 0.29 0.21 0.22 0.22 0.24 0.25 0.26 0.29 | 277 (28.1 s) |
| GUI, NVIDIA | 04:40:59–04:42:26 | GUI, PRIME render offload | 20.149 → 58.210 | **0.634** | 1.00 0.99 1.00 0.99 0.83 0.60 0.37 0.36 0.37 0.36 0.36 0.37 | 0 |
| GUI, Intel iGPU, sampled | 04:44:31–04:46:18 | as above, 100 s from server start | 0.003 → 74.400 | **0.755** | 0.94, then 0.98–0.99 for 65 s, then 0.92 0.17 0.17 0.20 0.21 0.21 0.30 | 176 (21.8 s) |
| A1, default transport | 04:52:11–04:53:22 | headless, 20 s window | 54.278 → 74.171 | 0.995 | 1.00 0.99 1.00 0.99 | 0 |
| B1, 8 MiB segment | 04:53:36–04:54:47 | headless, 20 s window | 54.035 → 73.927 | 0.995 | 1.00 0.99 1.00 0.99 | 0 |
| A2, default transport | 04:55:01–04:56:12 | headless, 20 s window | 54.327 → 74.228 | 0.995 | 1.00 0.99 1.00 1.00 | 0 |
| Sustained, window 1 | 04:58:53 | headless, 10 back-to-back windows | 18.004 → 77.698 | 0.995 | 0.99 0.99 0.99 1.00 0.99 0.99 (per 10 s) | 0 |
| Sustained, window 2 | 04:59:53 | headless, 10 back-to-back windows | 77.988 → 137.665 | 0.995 | 1.00 0.99 1.00 0.99 0.99 0.99 (per 10 s) | 0 |
| Sustained, window 3 | 05:00:54 | headless, 10 back-to-back windows | 137.966 → 197.670 | 0.995 | 0.99 1.00 0.99 1.00 1.00 0.99 (per 10 s) | 0 |
| Sustained, window 4 | 05:01:54 | headless, 10 back-to-back windows | 197.974 → 257.650 | 0.995 | 0.99 1.00 1.00 0.99 0.99 0.99 (per 10 s) | 0 |
| Sustained, window 5 | 05:02:54 | headless, 10 back-to-back windows | 257.989 → 309.527 | 0.859 | 0.99 0.84 0.40 0.93 0.99 1.00 (per 10 s) | 0 |
| Sustained, window 6 | 05:03:54 | headless, 10 back-to-back windows | 309.810 → 369.487 | 0.995 | 0.99 1.00 0.99 0.99 0.99 0.99 (per 10 s) | 0 |
| Sustained, window 7 | 05:04:55 | headless, 10 back-to-back windows | 369.800 → 416.208 | 0.773 | 1.00 0.99 0.99 0.43 0.40 0.84 (per 10 s) | 0 |
| Sustained, window 8 | 05:05:55 | headless, 10 back-to-back windows | 416.473 → 476.161 | 0.995 | 1.00 0.99 0.99 0.99 1.00 0.99 (per 10 s) | 0 |
| Sustained, window 9 | 05:06:55 | headless, 10 back-to-back windows | 476.465 → 528.439 | 0.866 | 0.99 0.99 1.00 0.99 0.44 0.79 (per 10 s) | 0 |
| Sustained, window 10 | 05:07:56 | headless, 10 back-to-back windows | 528.743 → 588.436 | 0.995 | 1.00 0.99 0.99 1.00 0.99 0.99 (per 10 s) | 0 |

H0–H3 changed only how the GPU is chosen for headless rendering, and all four gave the same
result. In run 2, `nvidia-smi` lists the headless Gazebo server with a 128 MiB context on the
RTX 5060, as before the reboot; the process also maps Mesa's `iris_dri.so`. For this world the
GPU choice does not change the RTF. Re-check with the warehouse world in Phase 2.

The first GUI measurements (04:22–04:25) are not in the table. Their readiness check failed at
once (`Could not determine the type for the passed topic`), so measuring started while the GUI
was still loading. The readiness check now waits for Gazebo's `/stats`, then polls the ROS graph,
then waits 20 s more.

### Finding 1: best-effort subscribers lose camera frames

The bridge publishes every camera frame: a reliable subscriber receives all of them, stamped
32–34 ms apart. A best-effort subscriber loses 9.7–25.8 % of them. Best effort is what
`ros2 topic hz` uses, and the usual QoS for sensor data. Every 15 s window measured on the
headless simulation:

| Run | Transport | Best effort, delivered | Reliable, delivered |
|---|---|---|---|
| Gate run 1 | default (`ROS_LOCALHOST_ONLY=1`) | 74.2 % | 100.0 % |
| Gate run 2 | default | 90.3 % | 100.0 % |
| A1 | default | 83.6 %, 89.1 % | 100.0 % |
| B1 | Fast DDS profile with an 8 MiB shared-memory segment | **100.0 %, 100.0 %** | 100.0 % |
| A2 | default | 87.4 %, 83.2 % | 100.0 % |

A1, B1 and A2 ran back to back (A-B-A), so a drift in the machine's state cannot explain the
difference.

**Cause: the shared-memory segment is smaller than one frame.** Fast DDS passes data between
processes on the same host through shared memory; every participant gets a segment, by default
512 KiB (the `fastrtps_*` segment files in `/dev/shm` are 549,408 bytes each). One 640×480 RGB
frame is 921,600 bytes. Fast DDS documents that a segment "close to or smaller than the data
size poses a high risk of data loss". A reliable subscriber gets every frame anyway because lost
data is sent again; a best-effort subscriber never asks again, so it loses those frames. With an 8 MiB segment (B1) nothing was lost.

With `ROS_LOCALHOST_ONLY=1`, rmw_fastrtps turns the builtin transports off and appends its own
two to whatever the XML profile defines: UDPv4 limited to 127.0.0.1, and shared memory with the
default segment. Variant B therefore unsets it and declares the same two transports in XML, with
a bigger segment. The combination of both was not tested.

<details><summary>Variant B profile, used with <code>ROS_LOCALHOST_ONLY=0</code> and <code>FASTRTPS_DEFAULT_PROFILES_FILE</code></summary>

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!-- Variant B: what rmw_fastrtps does for ROS_LOCALHOST_ONLY=1 (UDPv4 on 127.0.0.1 plus
     shared memory, no builtin transports), but with an 8 MiB shared-memory segment.
     Use with ROS_LOCALHOST_ONLY=0, otherwise rmw appends its own default SHM transport. -->
<profiles xmlns="http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles">
  <transport_descriptors>
    <transport_descriptor>
      <transport_id>shm_big</transport_id>
      <type>SHM</type>
      <segment_size>8388608</segment_size>
    </transport_descriptor>
    <transport_descriptor>
      <transport_id>udp_lo</transport_id>
      <type>UDPv4</type>
      <interfaceWhiteList>
        <address>127.0.0.1</address>
      </interfaceWhiteList>
    </transport_descriptor>
  </transport_descriptors>
  <participant profile_name="localhost_big_shm" is_default_profile="true">
    <rtps>
      <userTransports>
        <transport_id>shm_big</transport_id>
        <transport_id>udp_lo</transport_id>
      </userTransports>
      <useBuiltinTransports>false</useBuiltinTransports>
    </rtps>
  </participant>
</profiles>
```

</details>

Two ways to handle it in Phase 3; option 1 was chosen on 2026-12-30:

1. **Keep the environment; perception subscribes reliable.** No change to the isolation setup.
   `ros2 topic hz` and other best-effort subscribers keep losing frames (9.7–25.8 % in the
   windows above); `ros2 topic hz` always subscribes with the best-effort sensor-data profile.
   RViz2 displays subscribe reliable by default (`rclcpp::QoS(5)` in
   `rviz_common/ros_topic_display.hpp`); RViz2 itself was not measured.
2. **Replace `ROS_LOCALHOST_ONLY=1` with the variant B profile.** Every subscriber gets every
   frame. This changes the isolation contract in `CLAUDE.md`. In Docker (Phase 6) `/dev/shm`
   must then be large enough for an 8 MiB segment per participant.

Option 1 keeps the change inside the one node that needs every frame and leaves the isolation
setup and `CLAUDE.md` as they are.

<details><summary>Raw output of A1, B1 and A2</summary>

```text
# A1
variant A: ROS_LOCALHOST_ONLY=1 FASTRTPS_DEFAULT_PROFILES_FILE=<unset>
start: MMIO PL1 78 W
$ shared-memory segment sizes in /dev/shm (count, bytes)
     13 0
     13 549408
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 378 messages, arrival rate 25.20 Hz
stamp gaps   : min 32.0  median 33.0  max 132.0 ms  (expected 33.3 ms)
missing      : 74 messages between the first and last received (83.6% delivered)
arrival gaps : min 26.8  median 33.6  max 139.8 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability reliable
topic        : /camera/image_raw  (reliable, depth 5, 15 s)
received     : 453 messages, arrival rate 30.16 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 15.8  median 33.2  max 49.0 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 402 messages, arrival rate 26.85 Hz
stamp gaps   : min 32.0  median 33.0  max 230.0 ms  (expected 33.3 ms)
missing      : 49 messages between the first and last received (89.1% delivered)
arrival gaps : min 19.8  median 33.2  max 230.6 ms
$ python3 scripts/measure_rtf.py --duration 20 --series 5
messages    : 19894 in a 20 s window
sim time    : 54.278 -> 74.171 s
real time   : 59.462 -> 79.459 s
window RTF  : 0.995
instant RTF : min 0.493  median 1.000  mean 0.996  max 1.102
RTF per 5 s : 1.00 0.99 1.00 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
end: MMIO PL1 111 W

# B1
variant B: ROS_LOCALHOST_ONLY=0 FASTRTPS_DEFAULT_PROFILES_FILE=/tmp/claude-1000/s/964947451291/scratchpad/fastdds_localhost_big_shm.xml
start: MMIO PL1 120 W
$ shared-memory segment sizes in /dev/shm (count, bytes)
     13 0
     10 549408
      3 8413728
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 454 messages, arrival rate 30.14 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 25.9  median 33.1  max 41.0 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability reliable
topic        : /camera/image_raw  (reliable, depth 5, 15 s)
received     : 453 messages, arrival rate 30.15 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 23.8  median 32.9  max 44.2 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 453 messages, arrival rate 30.11 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 24.4  median 33.2  max 39.5 ms
$ python3 scripts/measure_rtf.py --duration 20 --series 5
messages    : 19893 in a 20 s window
sim time    : 54.035 -> 73.927 s
real time   : 59.206 -> 79.203 s
window RTF  : 0.995
instant RTF : min 0.505  median 1.000  mean 0.996  max 1.107
RTF per 5 s : 1.00 0.99 1.00 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
end: MMIO PL1 140 W

# A2
variant A: ROS_LOCALHOST_ONLY=1 FASTRTPS_DEFAULT_PROFILES_FILE=<unset>
start: MMIO PL1 140 W
$ shared-memory segment sizes in /dev/shm (count, bytes)
     13 0
     13 549408
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 395 messages, arrival rate 26.34 Hz
stamp gaps   : min 32.0  median 33.0  max 165.0 ms  (expected 33.3 ms)
missing      : 57 messages between the first and last received (87.4% delivered)
arrival gaps : min 27.1  median 33.3  max 164.9 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability reliable
topic        : /camera/image_raw  (reliable, depth 5, 15 s)
received     : 452 messages, arrival rate 30.16 Hz
stamp gaps   : min 32.0  median 33.0  max 34.0 ms  (expected 33.3 ms)
missing      : 0 messages between the first and last received (100.0% delivered)
arrival gaps : min 18.3  median 33.2  max 47.9 ms
$ python3 scripts/topic_rate_probe.py /camera/image_raw sensor_msgs/msg/Image --period 0.0333 --reliability best_effort
topic        : /camera/image_raw  (best_effort, depth 5, 15 s)
received     : 376 messages, arrival rate 25.05 Hz
stamp gaps   : min 32.0  median 33.0  max 198.0 ms  (expected 33.3 ms)
missing      : 76 messages between the first and last received (83.2% delivered)
arrival gaps : min 25.1  median 33.6  max 199.7 ms
$ python3 scripts/measure_rtf.py --duration 20 --series 5
messages    : 19902 in a 20 s window
sim time    : 54.327 -> 74.228 s
real time   : 59.469 -> 79.468 s
window RTF  : 0.995
instant RTF : min 0.511  median 1.000  mean 0.996  max 1.083
RTF per 5 s : 1.00 0.99 1.00 1.00
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
end: MMIO PL1 13 W
```

</details>

### Finding 2: the laptop throttles sustained load

The CPU package has two power-limit interfaces, and they disagree. The MSR interface
(`intel-rapl:0`) reports PL1 = 115 W over 56 s and PL2 = 168 W. The MMIO interface
(`intel-rapl-mmio:0`) reported a PL1 of 32 W over 28 s right after the sampled GUI run below.
The MMIO value is not fixed: under a sustained CPU load it moves within seconds, and the CPU
frequency follows it, not the MSR value:

```text
$ python3 scripts/power_limit_probe.py 8 90
+  3.0s  top-8 mean 3.80 GHz  max 3.80  pkg 62 C  MMIO PL1 60 W
+  6.0s  top-8 mean 3.73 GHz  max 3.81  pkg 64 C  MMIO PL1 62 W
+  9.0s  top-8 mean 3.80 GHz  max 3.80  pkg 66 C  MMIO PL1 64 W
+ 12.0s  top-8 mean 3.73 GHz  max 3.81  pkg 67 C  MMIO PL1 65 W
+ 15.0s  top-8 mean 3.80 GHz  max 3.81  pkg 69 C  MMIO PL1 66 W
+ 18.0s  top-8 mean 3.73 GHz  max 3.80  pkg 70 C  MMIO PL1 68 W
+ 21.0s  top-8 mean 3.80 GHz  max 3.80  pkg 71 C  MMIO PL1 58 W
+ 24.0s  top-8 mean 3.80 GHz  max 3.80  pkg 73 C  MMIO PL1 58 W
+ 27.0s  top-8 mean 3.73 GHz  max 3.80  pkg 73 C  MMIO PL1 58 W
+ 30.0s  top-8 mean 3.80 GHz  max 3.80  pkg 74 C  MMIO PL1 57 W
+ 33.0s  top-8 mean 3.73 GHz  max 3.80  pkg 74 C  MMIO PL1 57 W
+ 36.1s  top-8 mean 3.80 GHz  max 3.81  pkg 77 C  MMIO PL1 57 W
+ 39.1s  top-8 mean 3.80 GHz  max 3.80  pkg 77 C  MMIO PL1 55 W
+ 42.1s  top-8 mean 3.73 GHz  max 3.80  pkg 77 C  MMIO PL1 55 W
+ 45.1s  top-8 mean 3.80 GHz  max 3.80  pkg 78 C  MMIO PL1 55 W
+ 48.1s  top-8 mean 3.80 GHz  max 3.80  pkg 79 C  MMIO PL1 55 W
+ 51.1s  top-8 mean 3.80 GHz  max 3.80  pkg 79 C  MMIO PL1 51 W
+ 54.1s  top-8 mean 3.80 GHz  max 3.80  pkg 79 C  MMIO PL1 51 W
+ 57.1s  top-8 mean 3.73 GHz  max 3.80  pkg 79 C  MMIO PL1 51 W
+ 60.1s  top-8 mean 3.73 GHz  max 3.80  pkg 81 C  MMIO PL1 43 W
+ 63.1s  top-8 mean 3.23 GHz  max 3.30  pkg 74 C  MMIO PL1 43 W
+ 66.1s  top-8 mean 3.15 GHz  max 3.29  pkg 73 C  MMIO PL1 43 W
+ 69.1s  top-8 mean 2.60 GHz  max 2.60  pkg 69 C  MMIO PL1 27 W
+ 72.1s  top-8 mean 2.44 GHz  max 2.47  pkg 67 C  MMIO PL1 27 W
+ 75.1s  top-8 mean 2.35 GHz  max 2.40  pkg 66 C  MMIO PL1 27 W
+ 78.1s  top-8 mean 2.36 GHz  max 2.48  pkg 65 C  MMIO PL1 27 W
+ 81.1s  top-8 mean 0.75 GHz  max 0.80  pkg 61 C  MMIO PL1 10 W
+ 84.1s  top-8 mean 0.70 GHz  max 0.80  pkg 60 C  MMIO PL1 10 W
+ 87.1s  top-8 mean 0.70 GHz  max 0.80  pkg 58 C  MMIO PL1 10 W
+ 90.2s  top-8 mean 0.80 GHz  max 0.80  pkg 59 C  MMIO PL1 10 W
```

The limit kept falling while the package temperature fell. So whatever controls it watches a
slower sensor, most likely one of the board or skin sensors (`SEN1`–`SEN7` in
`/sys/class/thermal`). At 10 W the CPU runs at 0.7–0.8 GHz. The kernel's thermal-throttle
counters (`/sys/devices/system/cpu/cpu*/thermal_throttle/*_count`) stayed at 0 throughout: this
is power limiting, not thermal throttling. It is also reversible. After the load stopped, the
limit climbed back:

```text
04:49:47 MMIO PL1 10 W  pkg 55 C  SEN2 53 C  SEN5 56 C
04:50:02 MMIO PL1 13 W  pkg 52 C  SEN2 52 C  SEN5 57 C
04:50:17 MMIO PL1 21 W  pkg 50 C  SEN2 51 C  SEN5 57 C
04:50:32 MMIO PL1 28 W  pkg 48 C  SEN2 49 C  SEN5 56 C
04:50:47 MMIO PL1 36 W  pkg 48 C  SEN2 48 C  SEN5 56 C
04:51:02 MMIO PL1 43 W  pkg 48 C  SEN2 48 C  SEN5 56 C
04:51:17 MMIO PL1 51 W  pkg 48 C  SEN2 48 C  SEN5 57 C
04:51:32 MMIO PL1 58 W  pkg 46 C  SEN2 48 C  SEN5 55 C
```

The sampled GUI run shows the same thing from the simulation's side. Gazebo's GUI and server,
Xorg and gnome-shell lose CPU at the same moment, and the mean CPU frequency drops from
1.2–1.6 GHz to 0.7–0.8 GHz:

<details><summary>Sampled GUI run, every 3 s (CPU % per process, mean frequency, package temperature)</summary>

```text
messages    : 74398 in a 100 s window
sim time    : 0.003 -> 74.400 s
real time   : 3.453 -> 101.950 s
window RTF  : 0.755
instant RTF : min 0.002  median 1.000  mean 0.953  max 1.104
RTF per 5 s : 0.94 0.99 0.99 0.99 0.99 0.99 0.98 0.99 0.99 0.99 0.98 0.99 0.98 0.92 0.17 0.17 0.20 0.21 0.21 0.30
stalls      : 176 steps took >= 50 ms of real time, 21.8 s in total
worst       : 408 ms at +75.1 s, 333 ms at +88.4 s, 309 ms at +90.2 s, 295 ms at +91.3 s, 288 ms at +71.4 s, 283 ms at +80.8 s, 279 ms at +77.5 s, 258 ms at +76.4 s

processes: {'Xorg': '1946', 'shell': '2222', 'server': '31110', 'gui': '31111'}
+  3.0s  Xorg     5%  gui   156%  server    73%  shell    24%  | freq 1.49 GHz  pkg 52 C  | server hot threads: ruby 22%, ruby 18%, ZMQbg/IO/0 4%
+  6.0s  Xorg    10%  gui   252%  server   152%  shell    45%  | freq 1.35 GHz  pkg 52 C  | server hot threads: ruby 55%, ruby 13%, ZMQbg/IO/0 11%
+  9.0s  Xorg     9%  gui   255%  server   158%  shell    45%  | freq 1.80 GHz  pkg 53 C  | server hot threads: ruby 60%, ruby 14%, ZMQbg/IO/0 11%
+ 12.0s  Xorg     9%  gui   249%  server   154%  shell    44%  | freq 1.38 GHz  pkg 54 C  | server hot threads: ruby 58%, ruby 13%, ZMQbg/IO/0 11%
+ 15.0s  Xorg    10%  gui   258%  server   159%  shell    46%  | freq 1.25 GHz  pkg 57 C  | server hot threads: ruby 60%, ruby 14%, ZMQbg/IO/0 11%
+ 18.0s  Xorg     9%  gui   253%  server   157%  shell    46%  | freq 1.25 GHz  pkg 56 C  | server hot threads: ruby 60%, ruby 13%, ZMQbg/IO/0 11%
+ 21.1s  Xorg    10%  gui   254%  server   156%  shell    45%  | freq 1.28 GHz  pkg 54 C  | server hot threads: ruby 59%, ruby 14%, ZMQbg/IO/0 11%
+ 24.1s  Xorg     9%  gui   232%  server   142%  shell    42%  | freq 1.41 GHz  pkg 56 C  | server hot threads: ruby 54%, ruby 12%, ZMQbg/IO/0 10%
+ 27.1s  Xorg     9%  gui   254%  server   155%  shell    45%  | freq 1.46 GHz  pkg 56 C  | server hot threads: ruby 58%, ruby 13%, ZMQbg/IO/0 11%
+ 30.1s  Xorg    10%  gui   258%  server   157%  shell    45%  | freq 1.29 GHz  pkg 56 C  | server hot threads: ruby 59%, ruby 14%, ZMQbg/IO/0 11%
+ 33.1s  Xorg     9%  gui   254%  server   156%  shell    45%  | freq 1.40 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 36.1s  Xorg    10%  gui   257%  server   156%  shell    45%  | freq 1.28 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 39.1s  Xorg    10%  gui   258%  server   159%  shell    45%  | freq 1.23 GHz  pkg 56 C  | server hot threads: ruby 60%, ruby 14%, ZMQbg/IO/0 12%
+ 42.1s  Xorg     9%  gui   255%  server   156%  shell    45%  | freq 1.57 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 45.1s  Xorg     9%  gui   251%  server   154%  shell    45%  | freq 1.32 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 48.1s  Xorg    10%  gui   257%  server   156%  shell    45%  | freq 1.36 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 14%, ZMQbg/IO/0 11%
+ 51.1s  Xorg     9%  gui   254%  server   157%  shell    44%  | freq 1.33 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 54.2s  Xorg     9%  gui   255%  server   155%  shell    44%  | freq 1.37 GHz  pkg 57 C  | server hot threads: ruby 58%, ruby 13%, ZMQbg/IO/0 11%
+ 57.2s  Xorg    10%  gui   259%  server   158%  shell    45%  | freq 1.65 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 14%, ZMQbg/IO/0 11%
+ 60.2s  Xorg     9%  gui   249%  server   154%  shell    44%  | freq 1.65 GHz  pkg 57 C  | server hot threads: ruby 58%, ruby 13%, ZMQbg/IO/0 11%
+ 63.2s  Xorg     9%  gui   257%  server   156%  shell    45%  | freq 1.18 GHz  pkg 57 C  | server hot threads: ruby 59%, ruby 13%, ZMQbg/IO/0 11%
+ 66.2s  Xorg     9%  gui   252%  server   155%  shell    45%  | freq 1.26 GHz  pkg 57 C  | server hot threads: ruby 58%, ruby 13%, ZMQbg/IO/0 11%
+ 69.2s  Xorg     9%  gui   256%  server   156%  shell    45%  | freq 1.59 GHz  pkg 56 C  | server hot threads: ruby 59%, ruby 14%, ZMQbg/IO/0 11%
+ 72.2s  Xorg     8%  gui   191%  server   129%  shell    35%  | freq 0.78 GHz  pkg 54 C  | server hot threads: ruby 46%, ruby 11%, ZMQbg/IO/0 9%
+ 75.2s  Xorg     4%  gui    99%  server    51%  shell    14%  | freq 0.74 GHz  pkg 54 C  | server hot threads: ruby 13%, ruby 4%, ZMQbg/IO/0 3%
+ 78.2s  Xorg     4%  gui   102%  server    49%  shell    15%  | freq 0.71 GHz  pkg 53 C  | server hot threads: ruby 13%, ruby 4%, ZMQbg/IO/0 3%
+ 81.2s  Xorg     4%  gui   105%  server    54%  shell    16%  | freq 0.80 GHz  pkg 53 C  | server hot threads: ruby 15%, ruby 5%, ZMQbg/IO/0 3%
+ 84.3s  Xorg     4%  gui   104%  server    57%  shell    16%  | freq 0.74 GHz  pkg 53 C  | server hot threads: ruby 16%, ruby 5%, ZMQbg/IO/0 3%
+ 87.3s  Xorg     4%  gui   107%  server    58%  shell    17%  | freq 0.74 GHz  pkg 53 C  | server hot threads: ruby 17%, ruby 5%, ZMQbg/IO/0 4%
+ 90.3s  Xorg     4%  gui   106%  server    58%  shell    17%  | freq 0.73 GHz  pkg 53 C  | server hot threads: ruby 16%, ruby 5%, ZMQbg/IO/0 3%
+ 93.3s  Xorg     4%  gui   106%  server    64%  shell    19%  | freq 0.78 GHz  pkg 52 C  | server hot threads: ruby 18%, ruby 5%, ZMQbg/IO/0 4%
+ 96.3s  Xorg     4%  gui   106%  server    60%  shell    17%  | freq 0.71 GHz  pkg 52 C  | server hot threads: ruby 17%, ruby 5%, ZMQbg/IO/0 4%
+ 99.3s  Xorg     4%  gui   113%  server    69%  shell    18%  | freq 0.78 GHz  pkg 52 C  | server hot threads: ruby 20%, ruby 6%, ZMQbg/IO/0 4%
+102.3s  Xorg     5%  gui   139%  server   123%  shell    24%  | freq 0.85 GHz  pkg 50 C  | server hot threads: ruby 37%, ruby 10%, ZMQbg/IO/0 7%
```

</details>

Who lowers the limit is not settled. `thermald` runs with `--adaptive` and logged at boot that
the manufacturer "didn't provide adequate support" for its optimized configuration. Firmware can
also write the MMIO limit. Telling the two apart needs root (`turbostat`, or stopping `thermald`
and repeating `scripts/power_limit_probe.py`), so it was not done.

**The headless simulation slows down too, once the limit collapses.** A 10-minute headless run
(ten back-to-back 60 s windows, the limit sampled every 10 s) ran at 0.995 while the limit
climbed from 91 W to 136 W. At 05:00:33 the limit fell to 13 W with the package at 54 °C, and it
stayed between 10 and 37 W until the end. Three times the simulation then fell to 0.40–0.44 for
10–20 s. Each dip came after the limit had sat at 10–12 W for 20 s or more, though not every such
stretch caused one. Over the 10 minutes, sim time advanced 567.729 s in 599.983 s of real time
(RTF 0.946); 5 of the 60 ten-second buckets were below 0.8.

<details><summary>Raw output of the 10-minute run (RTF windows, then the power limit every 10 s)</summary>

```text
--- window 1, 04:58:53
messages    : 59695 in a 60 s window
sim time    : 18.004 -> 77.698 s
real time   : 22.987 -> 82.985 s
window RTF  : 0.995
instant RTF : min 0.569  median 1.000  mean 0.996  max 1.102
RTF per 10 s : 0.99 0.99 0.99 1.00 0.99 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 2, 04:59:53
messages    : 59678 in a 60 s window
sim time    : 77.988 -> 137.665 s
real time   : 83.275 -> 143.273 s
window RTF  : 0.995
instant RTF : min 0.529  median 1.000  mean 0.996  max 1.091
RTF per 10 s : 1.00 0.99 1.00 0.99 0.99 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 3, 05:00:54
messages    : 59705 in a 60 s window
sim time    : 137.966 -> 197.670 s
real time   : 143.574 -> 203.572 s
window RTF  : 0.995
instant RTF : min 0.545  median 1.000  mean 0.996  max 1.101
RTF per 10 s : 0.99 1.00 0.99 1.00 1.00 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 4, 05:01:54
messages    : 59677 in a 60 s window
sim time    : 197.974 -> 257.650 s
real time   : 203.879 -> 263.877 s
window RTF  : 0.995
instant RTF : min 0.516  median 1.000  mean 0.996  max 1.107
RTF per 10 s : 0.99 1.00 1.00 0.99 0.99 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 5, 05:02:54
messages    : 51539 in a 60 s window
sim time    : 257.989 -> 309.527 s
real time   : 264.217 -> 324.215 s
window RTF  : 0.859
instant RTF : min 0.209  median 1.000  mean 0.928  max 1.105
RTF per 10 s : 0.99 0.84 0.40 0.93 0.99 1.00
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 6, 05:03:54
messages    : 59678 in a 60 s window
sim time    : 309.810 -> 369.487 s
real time   : 324.498 -> 384.496 s
window RTF  : 0.995
instant RTF : min 0.558  median 1.000  mean 0.996  max 1.097
RTF per 10 s : 0.99 1.00 0.99 0.99 0.99 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 7, 05:04:55
messages    : 46409 in a 60 s window
sim time    : 369.800 -> 416.208 s
real time   : 384.809 -> 444.807 s
window RTF  : 0.773
instant RTF : min 0.200  median 1.000  mean 0.880  max 1.103
RTF per 10 s : 1.00 0.99 0.99 0.43 0.40 0.84
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 8, 05:05:55
messages    : 59689 in a 60 s window
sim time    : 416.473 -> 476.161 s
real time   : 445.072 -> 505.072 s
window RTF  : 0.995
instant RTF : min 0.498  median 1.000  mean 0.996  max 1.107
RTF per 10 s : 1.00 0.99 0.99 0.99 1.00 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 9, 05:06:55
messages    : 51975 in a 60 s window
sim time    : 476.465 -> 528.439 s
real time   : 505.376 -> 565.375 s
window RTF  : 0.866
instant RTF : min 0.196  median 1.000  mean 0.935  max 1.108
RTF per 10 s : 0.99 0.99 1.00 0.99 0.44 0.79
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 
--- window 10, 05:07:56
messages    : 59694 in a 60 s window
sim time    : 528.743 -> 588.436 s
real time   : 565.679 -> 625.677 s
window RTF  : 0.995
instant RTF : min 0.489  median 1.000  mean 0.996  max 1.104
RTF per 10 s : 1.00 0.99 0.99 1.00 0.99 0.99
stalls      : 0 steps took >= 50 ms of real time, 0.0 s in total
worst       : 

04:58:53 MMIO PL1 91 W  pkg 53 C
04:59:03 MMIO PL1 96 W  pkg 53 C
04:59:13 MMIO PL1 101 W  pkg 54 C
04:59:23 MMIO PL1 106 W  pkg 53 C
04:59:33 MMIO PL1 111 W  pkg 54 C
04:59:43 MMIO PL1 116 W  pkg 54 C
04:59:53 MMIO PL1 121 W  pkg 53 C
05:00:03 MMIO PL1 126 W  pkg 54 C
05:00:13 MMIO PL1 131 W  pkg 54 C
05:00:23 MMIO PL1 136 W  pkg 54 C
05:00:33 MMIO PL1 13 W  pkg 54 C
05:00:43 MMIO PL1 12 W  pkg 54 C
05:00:53 MMIO PL1 12 W  pkg 54 C
05:01:03 MMIO PL1 11 W  pkg 55 C
05:01:13 MMIO PL1 13 W  pkg 53 C
05:01:23 MMIO PL1 13 W  pkg 53 C
05:01:33 MMIO PL1 12 W  pkg 54 C
05:01:43 MMIO PL1 11 W  pkg 54 C
05:01:53 MMIO PL1 15 W  pkg 54 C
05:02:03 MMIO PL1 12 W  pkg 54 C
05:02:13 MMIO PL1 14 W  pkg 54 C
05:02:23 MMIO PL1 12 W  pkg 54 C
05:02:33 MMIO PL1 12 W  pkg 54 C
05:02:43 MMIO PL1 12 W  pkg 54 C
05:02:53 MMIO PL1 11 W  pkg 54 C
05:03:03 MMIO PL1 11 W  pkg 53 C
05:03:13 MMIO PL1 11 W  pkg 54 C
05:03:23 MMIO PL1 12 W  pkg 53 C
05:03:33 MMIO PL1 17 W  pkg 52 C
05:03:43 MMIO PL1 22 W  pkg 53 C
05:03:53 MMIO PL1 27 W  pkg 54 C
05:04:03 MMIO PL1 32 W  pkg 53 C
05:04:13 MMIO PL1 37 W  pkg 53 C
05:04:23 MMIO PL1 11 W  pkg 54 C
05:04:33 MMIO PL1 12 W  pkg 54 C
05:04:43 MMIO PL1 13 W  pkg 53 C
05:04:53 MMIO PL1 12 W  pkg 53 C
05:05:03 MMIO PL1 12 W  pkg 54 C
05:05:13 MMIO PL1 10 W  pkg 54 C
05:05:23 MMIO PL1 10 W  pkg 53 C
05:05:33 MMIO PL1 10 W  pkg 53 C
05:05:43 MMIO PL1 12 W  pkg 53 C
05:05:53 MMIO PL1 17 W  pkg 53 C
05:06:03 MMIO PL1 22 W  pkg 53 C
05:06:13 MMIO PL1 27 W  pkg 53 C
05:06:23 MMIO PL1 11 W  pkg 53 C
05:06:33 MMIO PL1 16 W  pkg 53 C
05:06:43 MMIO PL1 21 W  pkg 53 C
05:06:53 MMIO PL1 14 W  pkg 54 C
05:07:03 MMIO PL1 13 W  pkg 53 C
05:07:13 MMIO PL1 11 W  pkg 53 C
05:07:23 MMIO PL1 10 W  pkg 55 C
05:07:33 MMIO PL1 10 W  pkg 54 C
05:07:43 MMIO PL1 11 W  pkg 53 C
05:07:53 MMIO PL1 16 W  pkg 54 C
05:08:03 MMIO PL1 21 W  pkg 54 C
05:08:13 MMIO PL1 13 W  pkg 53 C
05:08:23 MMIO PL1 12 W  pkg 53 C
05:08:34 MMIO PL1 12 W  pkg 55 C
05:08:44 MMIO PL1 12 W  pkg 54 C
05:08:54 MMIO PL1 11 W  pkg 53 C
```

</details>

What it means for the project:

- **Headless is the default for every experiment.** It ran at 0.995 in every 60 s window until
  the limit collapsed, and at 0.946 over 10 minutes. The GUI falls to 0.17–0.37 within 45–75 s,
  so it is for looking, not for measuring.
- **Heavier phases will push the load up.** Phase 1 adds slam_toolbox and Nav2, Phase 2 a larger
  world, Phase 3 perception. The empty world alone already dips at a 10 W limit, so later runs
  will spend longer below real time.
- **The fix is outside the repository.** Lenovo Legion laptops have firmware power modes; which
  mode this one runs in was not checked. Whether `thermald` takes part can be tested by stopping
  it. Both need the owner's decision, and the second needs root.
- **Correctness must not depend on wall time.** Every node uses sim time, and mission timeouts
  (Phase 4) are counted in sim time. A throttled run then takes longer, but gives the same result.
- **Every run logs RTF and the power limit.** `phase0_gate.sh` does it now; the Phase 5 batch
  runner must store both with each result, so a throttled run can be found afterwards.

### Finding 3: a late subscriber makes a sensor catch up

`scripts/late_subscriber_check.sh` starts Gazebo without the ROS bridge, waits 20 s with no
subscriber on the robot's sensors, then subscribes. Configured periods: IMU 5 ms, camera 33 ms.

```text
robot spawned at 04:22:20; nothing subscribes to its sensors for 20 s
[first subscriber on /imu, configured period 5 ms]
/imu stamp deltas [ms]: 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0
[first subscriber on /camera/image_raw, configured period 33 ms; RTF measured meanwhile]
/camera/image_raw stamp deltas [ms]: 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0
messages    : 6009 in a 8 s window
window RTF  : 0.843
instant RTF : min 0.011  median 1.000  mean 0.939  max 1.052
```

The first subscriber gets a message every 1 ms (one per physics step) instead of every 5 ms or
33 ms, until the sensor has caught up with its update schedule. The real-time factor dips
meanwhile (instant minimum 0.011). This is why the bridge runs with `lazy: false`. It subscribes
from the start, so the sensors never fall behind: in run 2 the camera stamps reached a reliable
subscriber 32–34 ms apart (check 3c).

A second check during run 2's measurement window reproduced the 1 ms spacing. There, the
`ign topic` command-line tool crashed with an assertion as it exited; the stamps it printed before
that are complete:

<details><summary>Raw output of the second late-subscriber check (04:38:50)</summary>

```text
robot spawned at 04:38:50; nothing subscribes to its sensors for 20 s
[first subscriber on /imu, configured period 5 ms]
/imu stamp deltas [ms]: 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0
[first subscriber on /camera/image_raw, configured period 33 ms; RTF measured meanwhile]
ign-transport-topic: pthread_mutex_lock.c:94: ___pthread_mutex_lock: Assertion `mutex->__data.__owner == 0' failed.
timeout: the monitored command dumped core
/camera/image_raw stamp deltas [ms]: 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0 1.0
scripts/late_subscriber_check.sh: line 17: 29823 Aborted                 timeout 20 ign topic -e -t "$1" -n "$2"
     29824 Done                    | awk -v t="$1" '
    /^header \{/ {inh=1} inh && /^  stamp \{/ {ins=1; s=0; ns=0}
    ins && /sec:/ && !/nsec/ {s=$2} ins && /nsec:/ {ns=$2}
    ins && /^  \}/ {x=s+ns/1e9; if (p!="") d=d sprintf(" %.1f", (x-p)*1000); p=x; ins=0; inh=0}
    END {print t " stamp deltas [ms]:" d}'
messages    : 5864 in a 8 s window
window RTF  : 0.821
instant RTF : min 0.011  median 1.000  mean 0.926  max 1.032
```

</details>

## Reproduce

Every command runs through `scripts/shell.sh`, which gives a clean, isolated environment.

```bash
# Terminal 1: the simulation (headless)
scripts/shell.sh ros2 launch nightcount_sim sim.launch.py headless:=true

# Terminal 2: the six checks; raw output and the TF graph go to the directory given
scripts/shell.sh scripts/phase0_gate.sh /tmp/phase0_gate 2>&1 | tee /tmp/phase0_gate.log
```

Other measurements in this document:

```bash
scripts/shell.sh scripts/late_subscriber_check.sh          # finding 3 (starts its own Gazebo)
scripts/shell.sh python3 scripts/measure_rtf.py --duration 60 --series 5   # RTF of a running sim
python3 scripts/power_limit_probe.py 8 90                  # finding 2: 8 cores at 100 % for 90 s
python3 scripts/sensor_offsets.py                          # known issue 1
```

For the GUI, drop `headless:=true`. To render the GUI on the NVIDIA GPU, prefix the launch with
`env __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia`.

## Known issues carried forward

**1. TF and Gazebo disagree on sensor heights.** TF comes from the upstream URDF, the simulated
sensors from the upstream SDF, and ROBOTIS' two files do not match. Positions relative to
`base_footprint`, computed from both files:

```text
$ python3 scripts/sensor_offsets.py
sensor   TF frame                   TF (URDF) x y z          Gazebo (SDF) x y z       dz [m]
lidar    base_scan                  -0.064 +0.000 +0.132     -0.064 +0.000 +0.121     +0.011
camera   camera_rgb_optical_frame   +0.076 +0.000 +0.103     +0.076 +0.000 +0.093     +0.010
imu      imu_link                   +0.000 +0.000 +0.078     +0.000 +0.000 +0.000     +0.078
```

x and y agree; the lidar and camera are about 1 cm higher in TF than in the simulation. That
does not matter for 2D navigation, but it does matter for Phase 3, where detections are
transformed from the camera frame to the map frame and compared with ground truth. Fix it
before the Phase 3 range measurements, by moving the SDF sensors to the URDF positions or the
other way round.

**2. `turtlebot3_gazebo` pulls in Gazebo Classic.** The package depends on
`ros-humble-gazebo-ros-pkgs`, but nightcount uses only its URDF and four STL meshes from
`turtlebot3_common`. A Docker image built with rosdep (Phase 6) would install Gazebo Classic as
well. Options for Phase 6: vendor the URDF and the four meshes, or accept the larger image.

**3. LiDAR range is 0.12–3.5 m.** This is the LDS-01 value in the model. Wide or long warehouse
aisles may give slam_toolbox few features within range. Check during Phase 1 mapping.

**4. No wheel torque or acceleration limits.** Classic's limits were not ported; the Fortress
DiffDrive follows any commanded velocity. Velocity and acceleration limits go into the Nav2
controller and velocity smoother in Phase 1.

**5. Best-effort subscribers lose camera frames.** See
[finding 1](#finding-1-best-effort-subscribers-lose-camera-frames). Decided on 2026-12-30:
perception subscribes reliable (option 1), and the environment stays as it is. The ROS 2 preset
for sensor data, `SensorDataQoS` in rclcpp and `qos_profile_sensor_data` in rclpy, is best
effort and would bring the loss back. `ros2 topic hz` keeps under-reporting the camera rate;
measure delivery with `scripts/topic_rate_probe.py --reliability reliable`.

**6. Sustained load lowers the CPU package power limit.** See
[finding 2](#finding-2-the-laptop-throttles-sustained-load). Experiments run headless, every run
logs its RTF and the power limit, and every timeout counts sim time. Whether `thermald` or the
firmware lowers the limit is still open; finding out needs root.

**7. OpenCV cannot decode QR codes on this machine; pyzbar can.** Ubuntu 22.04's
`python3-opencv` (4.5.4+dfsg-9ubuntu4) is built without the QUIRC library: `cv2.QRCodeDetector`
finds where a QR code is, but returns an empty string and prints a warning. QR decoding
therefore uses pyzbar (`python3-pyzbar` 0.1.8 with `libzbar0` 0.23.92), and test codes are made
with `python3-qrcode` 7.3.1; the user installed these three on 2026-12-31 for Phases 2 and 3.
ArUco (`cv2.aruco`) is in the same OpenCV build. The perception package and the Docker image
(Phase 6) must declare pyzbar and zbar as dependencies.

```text
$ scripts/shell.sh python3 -   # encode SKU-TEST-0001 with qrcode, decode with pyzbar and cv2
Library QUIRC is not linked. No decoding is performed. Take it to the OpenCV repository.
cv2 4.5.4
QUIRC in build info: no line mentions QUIRC
pyzbar decode: [('QRCODE', 'SKU-TEST-0001')]
cv2 detectAndDecode: data='', located=True
cv2.aruco available: True
```
