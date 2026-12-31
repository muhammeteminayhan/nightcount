"""
Send one goal to Nav2 and return what happened as a GoalResult; never swallow a failure.

A goal that cannot be reached is a result (outcome `unreachable`, `failed`, `timeout`, ...),
returned to the caller with a reason. A missing action server, transform or clock is an
infrastructure error and raises: that is not a fact about the warehouse.

Goal budgets count sim time (the node runs with use_sim_time), so a slow simulation under
the laptop's power limit stretches wall time but never changes an outcome. Wall-time limits
are only backstops against servers or a simulation that stopped answering.
"""
import math
import time

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import ComputePathToPose, NavigateToPose
import rclpy
from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.time import Time
import tf2_ros

from nightcount_mission.outcome import classify, GoalResult, pose_errors, Tolerance

STATUS = {GoalStatus.STATUS_SUCCEEDED: 'succeeded', GoalStatus.STATUS_ABORTED: 'aborted',
          GoalStatus.STATUS_CANCELED: 'canceled'}
SERVER_TIMEOUT_S = 60.0   # wall time for a server to answer one request
MIN_RTF = 0.05            # a simulation slower than this counts as stalled
GOAL_RESPONSE_TIMEOUT_S = 15.0   # wall time for an action server to accept or reject a goal
GOAL_ATTEMPTS = 4                # sends of one goal before a lost answer is an error


class NoAnswer(RuntimeError):
    """A server did not answer within the wall-time backstop."""


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Navigator:
    """Goal-by-goal access to Nav2 for a node that uses sim time."""

    def __init__(self, node, tolerance=Tolerance(), frame='map', base='base_footprint'):
        self.node, self.tolerance, self.frame, self.base = node, tolerance, frame, base
        self.nav = ActionClient(node, NavigateToPose, 'navigate_to_pose')
        self.planner = ActionClient(node, ComputePathToPose, 'compute_path_to_pose')
        self.tf = tf2_ros.Buffer()
        self.tf_listener = tf2_ros.TransformListener(self.tf, node)
        self.recoveries = 0
        self.lost_goal_responses = 0

    def sim_now(self):
        return self.node.get_clock().now()

    def spin_until(self, future, deadline=None, wall_timeout_s=SERVER_TIMEOUT_S):
        """Spin until the future is done; return False if the sim-time deadline passes first."""
        wall_end = time.monotonic() + wall_timeout_s
        while not future.done():
            if deadline is not None and self.sim_now() >= deadline:
                return False
            if time.monotonic() > wall_end:
                raise NoAnswer(f'no answer within {wall_timeout_s:.0f} s of wall time')
            rclpy.spin_until_future_complete(self.node, future, timeout_sec=0.1)
        return True

    def send_goal(self, client, goal, **kwargs):
        """
        Send a goal and return its handle; send it again if the server's answer was lost.

        Fast DDS in Humble can drop an action server's goal response when the server has not
        yet discovered the client's reader for it ("Failed to send goal response ... (timeout):
        client will not receive response" in the server's log), and the client never hears
        back. Seen once, at the first goal of a Phase 4 gate run.
        """
        for attempt in range(1, GOAL_ATTEMPTS + 1):
            future = client.send_goal_async(goal, **kwargs)
            try:
                self.spin_until(future, wall_timeout_s=GOAL_RESPONSE_TIMEOUT_S)
                return future.result()
            except NoAnswer:
                self.lost_goal_responses += 1
                self.node.get_logger().warn(
                    f'{client._action_name}: no goal response within '
                    f'{GOAL_RESPONSE_TIMEOUT_S:.0f} s of wall time (send {attempt} of '
                    f'{GOAL_ATTEMPTS})')
        raise NoAnswer(f'{client._action_name}: no goal response after {GOAL_ATTEMPTS} sends')

    def wait_for_servers(self, timeout_s=60.0):
        """Wait (wall time, at startup) for the action servers, /clock and localization."""
        for client in (self.nav, self.planner):
            if not client.wait_for_server(timeout_sec=timeout_s):
                raise RuntimeError(f'action server {client._action_name} not available')
        # wait_for_server does not spin the node. Until the node has processed a /clock
        # message its sim time reads 0, and a duration measured from then would include
        # the whole simulation so far.
        end = time.monotonic() + timeout_s
        while self.sim_now().nanoseconds == 0:
            if time.monotonic() > end:
                raise RuntimeError('no /clock message: is the simulation running?')
            rclpy.spin_once(self.node, timeout_sec=0.1)
        # Without map -> base_footprint the planner cannot find the start pose, and the
        # first goal would be reported unreachable for a reason that is not the warehouse.
        self.robot_pose(timeout_s=timeout_s)

    def robot_pose(self, at=None, timeout_s=2.0):
        """
        Return [x, y, yaw] of the base in the map frame, as the robot believes (TF).

        at: a sim time; waits for transforms stamped at or after it, so that the pose cannot
        lag behind the event it is read for. Default: the latest transform.
        """
        stamp = Time() if at is None else at
        end = time.monotonic() + timeout_s
        while not self.tf.can_transform(self.frame, self.base, stamp):
            if time.monotonic() > end:
                raise RuntimeError(f'no transform {self.frame} -> {self.base}')
            rclpy.spin_once(self.node, timeout_sec=0.05)
        t = self.tf.lookup_transform(self.frame, self.base, stamp).transform
        return [t.translation.x, t.translation.y, yaw_of(t.rotation)]

    def pose_msg(self, x, y, yaw):
        msg = PoseStamped()
        msg.header.frame_id = self.frame
        msg.header.stamp = self.sim_now().to_msg()
        msg.pose.position.x, msg.pose.position.y = float(x), float(y)
        msg.pose.orientation.z, msg.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        return msg

    def plan_length(self, goal):
        """Ask the planner for a path from the robot's pose to goal; return its length or None."""
        request = ComputePathToPose.Goal(goal=self.pose_msg(*goal), use_start=False)
        handle = self.send_goal(self.planner, request)
        if not handle.accepted:
            return None
        result_future = handle.get_result_async()
        self.spin_until(result_future)
        result = result_future.result()
        points = [(p.pose.position.x, p.pose.position.y) for p in result.result.path.poses]
        if result.status != GoalStatus.STATUS_SUCCEEDED or len(points) < 2:
            return None
        return sum(math.dist(a, b) for a, b in zip(points, points[1:]))

    def on_feedback(self, feedback_msg):
        self.recoveries = feedback_msg.feedback.number_of_recoveries

    def drive(self, goal, budget):
        """Send the goal to navigate_to_pose; return how it ended, as a status for classify."""
        handle = self.send_goal(self.nav, NavigateToPose.Goal(pose=self.pose_msg(*goal)),
                                feedback_callback=self.on_feedback)
        if not handle.accepted:
            return 'rejected'
        result_future = handle.get_result_async()
        deadline = self.sim_now() + Duration(seconds=budget)
        if not self.spin_until(result_future, deadline, wall_timeout_s=budget / MIN_RTF):
            self.spin_until(handle.cancel_goal_async())
            self.spin_until(result_future)
            return 'timeout'
        status = result_future.result().status
        return STATUS.get(status, f'status {status}')

    def go(self, name, x, y, yaw, budget_s=None):
        """Navigate to (x, y, yaw) in the map frame and return a GoalResult."""
        goal = [float(x), float(y), float(yaw)]
        start_sim, start_wall = self.sim_now(), time.monotonic()
        self.recoveries = 0
        length, budget = self.plan_length(goal), None
        if length is None:
            status = 'no_path'
        else:
            # Generous: Nav2 should finish, by success or by an abort after its recoveries,
            # well within it. Only a navigator that hangs runs into it.
            budget = budget_s if budget_s is not None else 120.0 + length / 0.1
            status = self.drive(goal, budget)
        pose = self.robot_pose(at=self.sim_now())
        position_error, yaw_error = pose_errors(goal, pose)
        path_now = self.plan_length(goal) is not None if status == 'aborted' else None
        outcome, reason = classify(status, position_error, yaw_error, path_now, self.tolerance)
        return GoalResult(
            name=name, outcome=outcome, reason=reason, goal=goal,
            final_pose=[round(v, 4) for v in pose],
            position_error_m=round(position_error, 4), yaw_error_rad=round(yaw_error, 4),
            planned_length_m=None if length is None else round(length, 3),
            budget_s=budget, recoveries=self.recoveries,
            sim_time_s=round((self.sim_now() - start_sim).nanoseconds * 1e-9, 3),
            wall_time_s=round(time.monotonic() - start_wall, 3))
