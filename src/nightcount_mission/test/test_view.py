import math
import os

from ament_index_python.packages import get_package_share_directory
import pytest
import yaml

from nightcount_mission.view import coverage, MIN_VIEWS, summarize

STEP = 6.28 / 359   # the TurtleBot3 LiDAR's: 360 beams from 0 to 6.28 rad
HEADER = {'scan_frame': 'base_scan', 'scan_offset': [-0.064, 0.0], 'angle_min': 0.0,
          'angle_increment': STEP, 'ranges': 360}


@pytest.fixture(scope='module')
def layout():
    path = os.path.join(get_package_share_directory('nightcount_sim'), 'config',
                        'warehouse_layout.yaml')
    with open(path) as f:
        return yaml.safe_load(f)


def scan(x, y, heading, aisle=(-1.25, 1.25)):
    """Return a scan [cm] in a clear aisle: each beam ends on a rack front, if within 3.5 m."""
    ly = y - 0.064 * math.sin(heading)   # the LiDAR sits 0.064 m behind base_footprint
    cm = []
    for i in range(360):
        s = math.sin(heading + i * STEP)
        d = ((aisle[1] if s > 0 else aisle[0]) - ly) / s if abs(s) > 1e-6 else math.inf
        cm.append(round(d * 100) if d <= 3.5 else 0)
    return cm


def drive(x0, x1, y, heading, obstacle=lambda x: False, dropout=lambda x: False):
    """Return scans every 0.044 m (5 Hz at 0.22 m/s) down aisle 2."""
    n = int(abs(x1 - x0) / 0.044)
    out = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        cm = [50] * 360 if obstacle(x) else scan(x, y, heading)   # obstacle: 0.5 m all round
        if dropout(x):                                            # both side faces empty
            cm = [0 if 45 <= j < 135 or 225 <= j < 315 else c for j, c in enumerate(cm)]
        out.append({'t': round(i * 0.2, 1), 'pose': [x, y, heading], 'cm': cm})
    return out


def test_east_down_aisle_2_covers_rack_d_and_nothing_else(layout):
    locations, empty = coverage(drive(0.0, 16.6, 0.0, 0.0), HEADER, layout)
    assert {a[0] for a, loc in locations.items() if loc['surveyed']} == {'D'}
    assert summarize(locations)['by_rack']['D'] == '15/15' and empty == []
    assert locations['C01-01']['slots'][1]['reason'] == 'not in view'


def test_west_down_aisle_2_covers_rack_c(layout):
    locations, _ = coverage(drive(16.6, 0.0, 0.0, math.pi), HEADER, layout)
    assert {a[0] for a, loc in locations.items() if loc['surveyed']} == {'C'}


def test_an_obstacle_in_front_of_a_bay_leaves_that_bay_not_surveyed(layout):
    scans = drive(0.0, 16.6, 0.0, 0.0, obstacle=lambda x: 7.2 <= x <= 9.4)
    locations, _ = coverage(scans, HEADER, layout)
    for level in (1, 2, 3):
        middle = locations[f'D03-{level:02d}']['slots'][2]
        assert not middle['covered'] and middle['reason'] == 'view blocked'
        assert locations[f'D03-{level:02d}']['slots'][1]['covered']   # seen past its edge
    assert locations['D02-01']['surveyed'] and locations['D04-01']['surveyed']
    assert [n['address'] for n in summarize(locations)['not_surveyed']
            if n['address'][0] == 'D'] == ['D03-01', 'D03-02', 'D03-03']


def test_scans_with_an_empty_camera_face_count_neither_as_seen_nor_as_blocked(layout):
    scans = drive(0.0, 16.6, 0.0, 0.0, dropout=lambda x: 6.0 <= x <= 10.5)
    locations, empty = coverage(scans, HEADER, layout)
    for slot in (1, 2, 3):
        s = locations['D03-02']['slots'][slot]
        assert s['seen'] == s['blocked'] == 0 and s['unchecked'] >= MIN_VIEWS
        assert s['reason'] == 'view unchecked: LiDAR face empty'
    assert len(empty) == sum(6.0 <= s['pose'][0] <= 10.5 for s in scans)
