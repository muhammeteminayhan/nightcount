"""Tests for the scenario scene: where labels, pallets and occluders stand in the warehouse."""
from collections import namedtuple
import math
import os
import xml.etree.ElementTree as ET

import pytest

from nightcount_sim.scene import (BLOCKER, Geometry, MARKER_SIZE, OCCLUDER, OCCLUDER_GAP,
                                  PALLET, scene_sdf)
from nightcount_sim.warehouse import build, load_layout

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT = os.path.join(PACKAGE_DIR, 'config', 'warehouse_layout.yaml')
LIDAR_PLANE = 0.12   # m above the floor: the lowest the robot's 2D LiDAR scans
Location = namedtuple('Location', 'address rack bay level marker_id')
Pallet = namedtuple('Pallet', 'pallet_id address slot sku')


@pytest.fixture(scope='module')
def warehouse():
    return build(load_layout(LAYOUT))


@pytest.fixture(scope='module')
def locations(warehouse):
    rack = warehouse.layout['rack']
    names = [(r.name, b, v) for r in warehouse.racks for b in range(1, rack['bays'] + 1)
             for v in range(1, len(rack['beam_heights']) + 2)]
    return [Location(f'{r}{b:02d}-{v:02d}', r, b, v, i) for i, (r, b, v) in enumerate(names)]


def test_markers_face_the_aisle_from_the_rack_front(warehouse, locations):
    g = Geometry(warehouse)
    for loc in locations:
        _, front, n = g.frame(loc.rack)
        x, y, z, yaw = g.marker_pose(loc)
        assert yaw == pytest.approx(n * math.pi / 2)
        assert 0 <= n * (front - y) < 0.03, loc.address    # on the front, not in the aisle
        assert x == pytest.approx(g.slot_x(loc.rack, loc.bay, 2))
        if loc.level == 1:
            assert z + MARKER_SIZE / 2 < LIDAR_PLANE, loc.address


def test_pallets_fit_their_bay_and_level(warehouse, locations):
    g, rack = Geometry(warehouse), warehouse.layout['rack']
    for loc in locations:
        fp = g.racks[loc.rack].footprint
        west = fp.x_min + (loc.bay - 1) * rack['bay_pitch'] + rack['upright_size']
        for slot in range(1, rack['slots'] + 1):
            (x, y, z0, _), label = g.pallet_boxes(loc.rack, loc.bay, loc.level, slot)
            assert west < x - PALLET['width'] / 2 and x + PALLET['width'] / 2 < west + (
                rack['bay_pitch'] - rack['upright_size'])
            assert fp.y_min < y - PALLET['depth'] / 2 and y + PALLET['depth'] / 2 < fp.y_max
            if loc.level <= len(rack['beam_heights']):
                beam_underside = rack['beam_heights'][loc.level - 1] - rack['beam_section'][1]
                assert z0 + PALLET['base'] + PALLET['load'] < beam_underside
        xs = [g.pallet_boxes(loc.rack, loc.bay, loc.level, s)[0][0] for s in (1, 2, 3)]
        assert min(b - a for a, b in zip(xs, xs[1:])) > PALLET['width']   # no overlap


def test_occluder_stands_in_the_aisle_and_leaves_room_to_pass(warehouse):
    g = Geometry(warehouse)
    for rack in warehouse.racks:
        _, front, n = g.frame(rack.name)
        x, y, z, _ = g.occluder_pose(rack.name, 1, 1)
        near, far = y - n * OCCLUDER[1] / 2, y + n * OCCLUDER[1] / 2
        assert n * (near - front) == pytest.approx(OCCLUDER_GAP)
        aisle = [a for a in warehouse.aisles if a.y_min <= far <= a.y_max]
        assert aisle and aisle[0].size[1] - OCCLUDER[1] - OCCLUDER_GAP > 1.5


def test_scene_sdf_is_well_formed_and_repeatable(warehouse, locations):
    pallets = [Pallet('P0001', 'A01-01', 1, 'SKU-0001'), Pallet('P0002', 'B02-02', 3, 'SKU-0002')]
    hidden = [('A01-01', 1)]
    first = scene_sdf(warehouse, locations, pallets, hidden)
    assert first == scene_sdf(warehouse, locations, pallets, hidden)
    models, poses, textures = first
    root = ET.fromstring(f'<world>{models}</world>')
    assert len(root.findall('model')) == 1 + len(pallets) + len(hidden)
    assert sorted(poses['pallets']) == ['P0001', 'P0002'] and len(poses['occluders']) == 1
    assert sum(kind == 'aruco' for kind, _ in textures.values()) == len(locations)
    assert {v for kind, v in textures.values() if kind == 'qr'} == {'SKU-0001', 'SKU-0002'}


def test_blocker_closes_its_aisle_and_changes_nothing_else(warehouse, locations):
    pallets = [Pallet('P0001', 'C03-01', 2, 'SKU-0001')]
    plain = scene_sdf(warehouse, locations, pallets, [])
    models, poses, _ = scene_sdf(warehouse, locations, pallets, [],
                                 [{'name': 'forklift', 'aisle': 2, 'bay': 3}])
    assert models.startswith(plain[0]) and 'blocker_forklift' in models[len(plain[0]):]
    assert 'blockers' not in plain[1]
    (b,) = poses['blockers']
    aisle = warehouse.aisles[1]
    gap = (aisle.size[1] - b['size'][1]) / 2
    assert gap == pytest.approx(BLOCKER['gap']) and gap < 0.24   # robot radius in Nav2
    assert b['centre'][:2] == pytest.approx([Geometry(warehouse).slot_x('C', 3, 2), 0.0])
