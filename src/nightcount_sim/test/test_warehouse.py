"""Tests for the warehouse generator: geometry from the layout, and committed outputs."""
import os

import pytest

from nightcount_sim.generate import main, outputs
from nightcount_sim.layout_map import FREE, OCCUPIED, rasterize
from nightcount_sim.warehouse import build, load_layout

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT = os.path.join(PACKAGE_DIR, 'config', 'warehouse_layout.yaml')


@pytest.fixture(scope='module')
def warehouse():
    return build(load_layout(LAYOUT))


def test_aisles_have_the_layout_width(warehouse):
    width = warehouse.layout['aisle_width']
    assert [round(a.size[1], 6) for a in warehouse.aisles] == [width] * 3


def test_dock_is_the_origin(warehouse):
    dock_aisle = warehouse.aisles[warehouse.layout['dock_aisle'] - 1]
    assert dock_aisle.center[1] == pytest.approx(0.0)
    # Mid west cross-aisle: halfway between the west wall and the rack ends.
    assert (warehouse.inner.x_min + dock_aisle.x_min) / 2 == pytest.approx(0.0)


def test_racks_do_not_overlap_and_face_an_aisle(warehouse):
    racks = warehouse.racks
    for south, north in zip(racks, racks[1:]):
        assert south.footprint.y_max < north.footprint.y_min
    assert [r.facing for r in racks] == ['north', 'south', 'north', 'south', 'north', 'south']


def test_layout_map_marks_racks_not_aisles(warehouse):
    image, (ox, oy) = rasterize(warehouse, 0.05)
    rows = image.shape[0]

    def cell(x, y):
        return image[rows - 1 - int((y - oy) / 0.05), int((x - ox) / 0.05)]

    assert cell(0.0, 0.0) == FREE                        # the dock
    assert cell(8.3, -4.9) == FREE                       # middle of aisle 1
    assert cell(*warehouse.racks[0].footprint.center) == OCCUPIED  # inside rack A
    assert cell(warehouse.inner.x_min - 0.1, 0.0) == OCCUPIED      # west wall


def test_generation_is_deterministic():
    assert outputs(LAYOUT, 'warehouse') == outputs(LAYOUT, 'warehouse')


def test_committed_outputs_are_up_to_date():
    assert main(['--check', '--package-dir', PACKAGE_DIR]) == 0
