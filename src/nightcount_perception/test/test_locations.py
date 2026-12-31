"""Tests for locations.py against the repository's warehouse layout."""
import os

from nightcount_sim.scene import Geometry
from nightcount_sim.warehouse import build, load_layout
import pytest

from nightcount_perception.locations import (address, by_nearest_marker, by_volume, locations)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
LAYOUT = os.path.join(ROOT, 'src', 'nightcount_sim', 'config', 'warehouse_layout.yaml')
LABEL_HEIGHT = 0.544   # label centre above the pallet's support (scene.py: base + half load)
LABEL_SETBACK = 0.033  # label centre behind the rack face (pallet setback + half the plate)


@pytest.fixture(scope='module')
def layout():
    return load_layout(LAYOUT)


def label_position(geometry, rack, bay, level, slot):
    _, front, n = geometry.frame(rack)
    return (geometry.slot_x(rack, bay, slot), front - n * LABEL_SETBACK,
            geometry.support_z(level) + LABEL_HEIGHT)


def test_one_location_per_address(layout):
    found = locations(layout)
    assert len(found) == 6 * 5 * 3
    assert len({loc.address for loc in found}) == len(found)


def test_every_label_falls_in_its_own_location_and_slot(layout):
    geometry = Geometry(build(layout))
    locs = locations(layout)
    for rack in 'ABCDEF':
        for bay in range(1, 6):
            for level in range(1, 4):
                for slot in range(1, 4):
                    p = label_position(geometry, rack, bay, level, slot)
                    assert by_volume(p, locs) == (address(rack, bay, level), slot), (p, slot)


def test_a_point_in_the_aisle_middle_has_no_location(layout):
    assert by_volume((8.3, -4.9, 0.5), locations(layout)) is None   # aisle 1 centre line


def test_reach_into_the_aisle(layout):
    geometry = Geometry(build(layout))
    _, front, n = geometry.frame('B')
    x = geometry.slot_x('B', 3, 2)
    assert by_volume((x, front + n * 0.25, 0.5), locations(layout))[0] == 'B03-01'
    assert by_volume((x, front + n * 0.35, 0.5), locations(layout)) is None


def test_nearest_marker():
    markers = {'B03-01': (8.3, -3.65, 0.055), 'B03-02': (8.3, -3.63, 1.14)}
    assert by_nearest_marker((8.0, -3.6, 0.544), markers)[0] == 'B03-01'
    assert by_nearest_marker((8.0, -3.6, 0.544), {}) is None
