"""Tests for the tour runner's helpers that need no ROS graph."""
from builtin_interfaces.msg import Time as TimeMsg
from nav_msgs.msg import Odometry

from nightcount_mission.tour import nearest_by_stamp, summarize


def odom(sec, nanosec=0):
    msg = Odometry()
    msg.header.stamp = TimeMsg(sec=sec, nanosec=nanosec)
    return msg


def test_nearest_by_stamp_picks_the_closest_and_reports_the_gap():
    msgs = [odom(10), odom(10, 33_000_000), odom(10, 66_000_000)]
    best, gap = nearest_by_stamp(msgs, 10_040_000_000)
    assert best is msgs[1]
    assert abs(gap - 0.007) < 1e-9


def test_summarize_counts_only_complete_laps_without_failure():
    results = [{'lap': 1, 'outcome': 'reached'}, {'lap': 1, 'outcome': 'reached'},
               {'lap': 2, 'outcome': 'reached'}, {'lap': 2, 'outcome': 'unreachable'},
               {'lap': 3, 'outcome': 'reached'}]  # lap 3 was cut short
    summary = summarize(results, laps=3, waypoints=2, samples=[])
    assert summary['laps_without_failure'] == [1]
    assert summary['outcomes']['unreachable'] == 1
    assert summary['localization_error_while_driving']['samples'] == 0
