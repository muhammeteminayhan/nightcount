# nightcount: the whole stack (Gazebo Fortress, Nav2, perception, reconciliation, report) on
# ROS 2 Humble / Ubuntu 22.04. Sensors render offscreen with Mesa, so no GPU is needed.
FROM ros:humble-ros-base-jammy

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /nightcount

# Dependencies first, from the package manifests only, so that a code change does not
# reinstall them.
COPY src/nightcount_bringup/package.xml src/nightcount_bringup/
COPY src/nightcount_eval/package.xml src/nightcount_eval/
COPY src/nightcount_mission/package.xml src/nightcount_mission/
COPY src/nightcount_nav/package.xml src/nightcount_nav/
COPY src/nightcount_perception/package.xml src/nightcount_perception/
COPY src/nightcount_reconcile/package.xml src/nightcount_reconcile/
COPY src/nightcount_report/package.xml src/nightcount_report/
COPY src/nightcount_sim/package.xml src/nightcount_sim/
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-colcon-common-extensions \
      libegl1 libegl-mesa0 libgl1-mesa-dri \
 && rosdep update --rosdistro humble \
 && rosdep install --from-paths src --ignore-src -y --rosdistro humble \
 && rm -rf /var/lib/apt/lists/*

COPY . .
# scripts/shell.sh starts from an empty environment and sources scripts/env.sh (ROS_DOMAIN_ID,
# ROS_LOCALHOST_ONLY, IGN_PARTITION), as every terminal in this project does.
RUN scripts/shell.sh colcon build --event-handlers console_direct-

ENTRYPOINT ["scripts/shell.sh"]
# Gazebo headless with the robot in the warehouse, and Nav2 with AMCL on the saved map. The
# wrapper exits when Nav2's bringup aborts, so that docker compose starts it again.
CMD ["scripts/nav_up.sh"]
