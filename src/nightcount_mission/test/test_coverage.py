import math
import os

from ament_index_python.packages import get_package_share_directory
import yaml

from nightcount_mission.coverage import EAST, is_detour, plan, WEST


def layout():
    path = os.path.join(get_package_share_directory('nightcount_sim'), 'config',
                        'warehouse_layout.yaml')
    with open(path) as f:
        return yaml.safe_load(f)


def test_every_rack_face_is_driven_once_with_the_cameras_towards_it():
    runs = plan(layout())
    assert [(r.name, r.rack) for r in runs] == [
        ('aisle1_east', 'B'), ('aisle1_west', 'A'), ('aisle2_east', 'D'),
        ('aisle2_west', 'C'), ('aisle3_east', 'F'), ('aisle3_west', 'E')]
    for r in runs:   # left-facing cameras: east sees the north rack, west the south rack
        assert r.heading == (EAST if r.rack in 'BDF' else WEST)


def test_runs_go_from_cross_aisle_to_cross_aisle_through_every_bay_boundary():
    runs = plan(layout())
    for r in runs:
        xs = [x for x, _ in r.waypoints]
        assert len(xs) == 8 and len({y for _, y in r.waypoints}) == 1
        assert xs == sorted(xs, reverse=r.heading == WEST)
        assert math.isclose(min(xs), 0.0, abs_tol=1e-9) and math.isclose(max(xs), 16.6)
        assert r.pose(1)[2] == r.heading
    assert [r.waypoints[0][1] for r in runs[::2]] == [-4.9, 0.0, 4.9]


def test_a_way_round_through_the_next_aisle_is_a_detour_and_a_bend_is_not():
    step = 2.7                                         # one bay along the aisle
    assert not is_detour(step + 0.05, step)            # a clear aisle: the path bends a little
    assert is_detour(step + 2 * 4.9, step)             # round through the next aisle
    assert not is_detour(30.0, 30.0)                   # a long transit straight on
