from types import SimpleNamespace

import pytest

from nightcount_mission.navigator import GOAL_ATTEMPTS, Navigator, NoAnswer


class FakeFuture:

    def __init__(self, value):
        self.value = value

    def result(self):
        return self.value


class FakeClient:
    _action_name = 'fake_action'

    def __init__(self):
        self.sent = 0

    def send_goal_async(self, goal, **kwargs):
        self.sent += 1
        return FakeFuture(f'handle {self.sent}')


def navigator(lost):
    """Return a Navigator (no ROS) whose first `lost` goal responses never arrive."""
    nav = Navigator.__new__(Navigator)
    logger = SimpleNamespace(warn=lambda message: None)
    nav.node, nav.lost_goal_responses = SimpleNamespace(get_logger=lambda: logger), 0
    waits = []

    def spin_until(future, deadline=None, wall_timeout_s=None):
        waits.append(wall_timeout_s)
        if len(waits) <= lost:
            raise NoAnswer('no answer')
        return True

    nav.spin_until = spin_until
    return nav


def test_a_goal_whose_response_was_lost_is_sent_again():
    nav, client = navigator(lost=1), FakeClient()
    assert nav.send_goal(client, 'goal') == 'handle 2'
    assert client.sent == 2 and nav.lost_goal_responses == 1


def test_a_server_that_never_answers_is_still_an_error():
    nav, client = navigator(lost=GOAL_ATTEMPTS), FakeClient()
    with pytest.raises(NoAnswer):
        nav.send_goal(client, 'goal')
    assert client.sent == GOAL_ATTEMPTS == nav.lost_goal_responses
