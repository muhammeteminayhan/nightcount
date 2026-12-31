"""
Navigator against fake Nav2 action servers: every outcome, without a simulator.

The fake publishes /clock at ten times real time, starting at 1000 s so that a duration
measured from an unset clock would show; it also broadcasts map -> base_footprint and serves
the two actions the Navigator uses. Each test sets how the fake planner and navigator act.
It runs on its own ROS domain, away from a simulation that may be running on domain 31.
"""
import math
import threading
import time

from geometry_msgs.msg import PoseStamped, TransformStamped
from nav2_msgs.action import ComputePathToPose, NavigateToPose
import pytest
import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.time import Time
from rosgraph_msgs.msg import Clock
import tf2_ros

from nightcount_mission.navigator import Navigator, yaw_of
from nightcount_mission.outcome import (
    FAILED, REACHED, REJECTED, STOPPED_SHORT, TIMEOUT, UNREACHABLE)

TEST_DOMAIN_ID = 97
TICK_S, SIM_STEP_NS = 0.01, 100_000_000   # 0.1 s of sim time every 10 ms of wall time


class FakeNav2(Node):

    def __init__(self):
        super().__init__('fake_nav2')
        group = ReentrantCallbackGroup()
        self.sim_ns = 1000 * 10**9
        self.reset()
        self.clock_pub = self.create_publisher(Clock, '/clock', 10)
        self.tf = tf2_ros.TransformBroadcaster(self)
        self.create_timer(TICK_S, self.tick, callback_group=group)
        self.servers = [
            ActionServer(self, ComputePathToPose, 'compute_path_to_pose', self.plan,
                         callback_group=group),
            ActionServer(self, NavigateToPose, 'navigate_to_pose', self.navigate,
                         goal_callback=self.accept, callback_group=group,
                         cancel_callback=lambda _: CancelResponse.ACCEPT)]

    def reset(self):
        self.pose = [0.0, 0.0, 0.0]
        self.plans = []        # planner answers in order, True = a path; then always a path
        self.mode = 'reach'    # navigator: reach, short, abort, hang or reject
        self.nav_goals, self.canceled = 0, False

    def tick(self):
        self.sim_ns += SIM_STEP_NS
        stamp = Time(nanoseconds=self.sim_ns).to_msg()
        self.clock_pub.publish(Clock(clock=stamp))
        t = TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = stamp, 'map', 'base_footprint'
        x, y, yaw = self.pose
        t.transform.translation.x, t.transform.translation.y = x, y
        t.transform.rotation.z, t.transform.rotation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self.tf.sendTransform(t)

    def wait_sim(self, seconds):
        end = self.sim_ns + seconds * 1e9
        while self.sim_ns < end:
            time.sleep(TICK_S / 2)

    def plan(self, goal_handle):
        result = ComputePathToPose.Result()
        if not (self.plans.pop(0) if self.plans else True):
            goal_handle.abort()
            return result
        start = PoseStamped()
        start.pose.position.x, start.pose.position.y = self.pose[0], self.pose[1]
        result.path.poses = [start, goal_handle.request.goal]
        goal_handle.succeed()
        return result

    def accept(self, _request):
        return GoalResponse.REJECT if self.mode == 'reject' else GoalResponse.ACCEPT

    def navigate(self, goal_handle):
        self.nav_goals += 1
        p = goal_handle.request.pose.pose
        goal_handle.publish_feedback(NavigateToPose.Feedback(number_of_recoveries=2))
        self.wait_sim(5.0)     # driving takes 5 s of sim time
        if self.mode == 'hang':
            while not goal_handle.is_cancel_requested and rclpy.ok():
                time.sleep(TICK_S)
            self.canceled = True
            goal_handle.canceled()
        elif self.mode == 'abort':
            goal_handle.abort()
        else:
            short = 0.5 if self.mode == 'short' else 0.0
            self.pose = [p.position.x - short, p.position.y, yaw_of(p.orientation)]
            # A real robot is at the goal over time before Nav2 reports success, and its
            # transforms say so. Do not teleport and report in the same tick.
            self.wait_sim(0.3)
            goal_handle.succeed()
        return NavigateToPose.Result()


@pytest.fixture(scope='module')
def ros():
    rclpy.init(domain_id=TEST_DOMAIN_ID)
    fake = FakeNav2()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(fake)
    spinner = threading.Thread(target=executor.spin, daemon=True)
    spinner.start()
    node = Node('navigator_test', parameter_overrides=[Parameter('use_sim_time', value=True)])
    navigator = Navigator(node)
    navigator.wait_for_servers(timeout_s=20.0)
    yield fake, navigator
    executor.shutdown()
    spinner.join(timeout=5.0)   # no fake callback may run while the nodes are destroyed
    node.destroy_node()
    fake.destroy_node()
    rclpy.shutdown()


@pytest.fixture
def nav(ros):
    fake, navigator = ros
    fake.reset()
    # The reset moves the fake robot at once; let the navigator's clock and transforms
    # catch up before the test, as they would have for a robot standing still.
    settled = fake.sim_ns + 3 * SIM_STEP_NS
    while navigator.sim_now().nanoseconds < settled:
        rclpy.spin_once(navigator.node, timeout_sec=0.05)
    return ros


def test_reached(nav):
    fake, navigator = nav
    result = navigator.go('a', 3.0, 4.0, 1.0)
    assert result.outcome == REACHED, result.reason
    assert result.planned_length_m == pytest.approx(5.0)
    assert result.recoveries == 2
    # 5 s of driving; a clock read before the first /clock would add the 1000 s
    assert 5.0 <= result.sim_time_s < 10.0
    assert result.budget_s == pytest.approx(170.0)


def test_no_path_is_unreachable_and_never_sent(nav):
    fake, navigator = nav
    fake.plans = [False]
    result = navigator.go('b', 3.0, 4.0, 0.0)
    assert result.outcome == UNREACHABLE, result.reason
    assert fake.nav_goals == 0
    assert result.position_error_m == pytest.approx(5.0)


def test_abort_without_a_path_afterwards_is_unreachable(nav):
    fake, navigator = nav
    fake.mode, fake.plans = 'abort', [True, False]
    assert navigator.go('c', 3.0, 4.0, 0.0).outcome == UNREACHABLE


def test_abort_with_a_path_afterwards_is_failed(nav):
    fake, navigator = nav
    fake.mode = 'abort'
    assert navigator.go('d', 3.0, 4.0, 0.0).outcome == FAILED


def test_success_short_of_the_goal_is_stopped_short(nav):
    fake, navigator = nav
    fake.mode = 'short'
    result = navigator.go('e', 3.0, 4.0, 0.0)
    assert result.outcome == STOPPED_SHORT, result.reason
    assert result.position_error_m == pytest.approx(0.5, abs=0.01)


def test_budget_exceeded_cancels_the_goal(nav):
    fake, navigator = nav
    fake.mode = 'hang'
    result = navigator.go('f', 3.0, 4.0, 0.0, budget_s=8.0)
    assert result.outcome == TIMEOUT, result.reason
    assert fake.canceled
    assert 8.0 <= result.sim_time_s < 12.0


def test_rejected(nav):
    fake, navigator = nav
    fake.mode = 'reject'
    assert navigator.go('g', 3.0, 4.0, 0.0).outcome == REJECTED
