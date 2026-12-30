"""
Outcomes of one navigation goal, decided from what Nav2 reports.

Humble's NavigateToPose result is empty: there is no error code to say why a goal failed.
The reason is put together here from the action status, a planner query made after the
attempt, and the robot's final pose. This module has no ROS dependency, so the rules can be
unit-tested on their own.
"""
from dataclasses import asdict, dataclass
import math

REACHED = 'reached'
UNREACHABLE = 'unreachable'      # no path to the goal: before starting, or after giving up
FAILED = 'failed'                # Nav2 gave up although a path exists (stuck, controller)
STOPPED_SHORT = 'stopped_short'  # Nav2 reported success, but the robot is not at the goal
TIMEOUT = 'timeout'              # the sim-time budget ran out and the goal was canceled
REJECTED = 'rejected'            # the action server refused the goal
CANCELED = 'canceled'            # canceled by someone else
OUTCOMES = (REACHED, UNREACHABLE, FAILED, STOPPED_SHORT, TIMEOUT, REJECTED, CANCELED)


@dataclass(frozen=True)
class Tolerance:
    """
    How close the robot must end to the goal for `reached`, checked after it stops.

    Slightly looser than the controller's goal checker (0.15 m / 0.15 rad), which judges
    the moment before the robot has come to rest.
    """

    xy: float = 0.2    # [m]
    yaw: float = 0.2   # [rad]


@dataclass
class GoalResult:
    name: str
    outcome: str
    reason: str
    goal: list                # [x, y, yaw] in the map frame
    final_pose: list = None   # [x, y, yaw]: where the robot believes it is (TF, not truth)
    position_error_m: float = None
    yaw_error_rad: float = None
    planned_length_m: float = None
    budget_s: float = None    # sim-time budget for Nav2 to finish the goal
    recoveries: int = 0
    sim_time_s: float = 0.0
    wall_time_s: float = 0.0

    @property
    def ok(self):
        return self.outcome == REACHED

    def to_dict(self):
        return asdict(self)


def angle_difference(a, b):
    """Return a - b wrapped to [-pi, pi]."""
    return math.atan2(math.sin(a - b), math.cos(a - b))


def pose_errors(goal, pose):
    """Return (position error [m], absolute yaw error [rad]) of pose against goal."""
    return (math.hypot(pose[0] - goal[0], pose[1] - goal[1]),
            abs(angle_difference(pose[2], goal[2])))


def classify(status, position_error, yaw_error, path_exists_now, tolerance):
    """
    Return (outcome, reason) for how a goal ended.

    status: 'no_path' (the planner found none before starting), 'rejected', 'timeout' (the
    budget ran out and the goal was canceled), or the action's final status: 'succeeded',
    'aborted' or 'canceled'. path_exists_now: whether the planner finds a path from the
    final pose to the goal; asked only after an abort.
    """
    where = f'{position_error:.2f} m and {yaw_error:.2f} rad from the goal'
    if status == 'no_path':
        return UNREACHABLE, f'the planner finds no path from the start pose; {where}'
    if status == 'rejected':
        return REJECTED, 'navigate_to_pose rejected the goal'
    if status == 'timeout':
        return TIMEOUT, f'no result within the sim-time budget, goal canceled; stopped {where}'
    if status == 'succeeded':
        if position_error <= tolerance.xy and yaw_error <= tolerance.yaw:
            return REACHED, f'stopped {where}'
        return STOPPED_SHORT, f'Nav2 succeeded, but the robot stopped {where}'
    if status == 'aborted':
        if path_exists_now:
            return FAILED, f'Nav2 aborted although the planner finds a path; stopped {where}'
        return UNREACHABLE, f'Nav2 aborted and the planner finds no path; stopped {where}'
    if status == 'canceled':
        return CANCELED, f'goal canceled; stopped {where}'
    return FAILED, f'unexpected action status {status!r}; stopped {where}'
