"""Unit tests for the navigation outcome rules."""
import math

import pytest

from nightcount_mission.outcome import (
    angle_difference, CANCELED, classify, FAILED, pose_errors, REACHED, REJECTED,
    STOPPED_SHORT, TIMEOUT, Tolerance, UNREACHABLE)

TOL = Tolerance(xy=0.2, yaw=0.2)


def test_angle_difference_wraps():
    assert angle_difference(math.pi - 0.1, -math.pi + 0.1) == pytest.approx(-0.2)
    assert angle_difference(0.1, -0.1) == pytest.approx(0.2)


def test_pose_errors():
    position, yaw = pose_errors([1.0, 2.0, 0.0], [1.3, 2.4, -0.5])
    assert position == pytest.approx(0.5)
    assert yaw == pytest.approx(0.5)


def test_success_within_tolerance_is_reached():
    assert classify('succeeded', 0.1, 0.1, None, TOL)[0] == REACHED


def test_success_far_from_the_goal_is_not_swallowed():
    # Nav2 can report success at the end of a path that does not end at the goal, e.g.
    # with a planner tolerance that plans to the nearest free cell.
    outcome, reason = classify('succeeded', 0.45, 0.0, None, TOL)
    assert outcome == STOPPED_SHORT
    assert '0.45 m' in reason


def test_abort_without_path_is_unreachable():
    assert classify('aborted', 2.0, 0.3, False, TOL)[0] == UNREACHABLE


def test_abort_with_a_path_is_a_failure_not_unreachable():
    assert classify('aborted', 2.0, 0.3, True, TOL)[0] == FAILED


def test_canceled_and_unknown_status():
    assert classify('canceled', 1.0, 0.0, None, TOL)[0] == CANCELED
    assert classify('unknown', 1.0, 0.0, None, TOL)[0] == FAILED


def test_statuses_decided_before_or_instead_of_a_result():
    assert classify('no_path', 3.0, 0.0, None, TOL)[0] == UNREACHABLE
    assert classify('rejected', 3.0, 0.0, None, TOL)[0] == REJECTED
    assert classify('timeout', 1.0, 0.0, None, TOL)[0] == TIMEOUT
