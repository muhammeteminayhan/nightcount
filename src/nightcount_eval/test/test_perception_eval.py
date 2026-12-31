"""Tests for perception_eval.py with sightings made up from a generated scenario's truth."""
import json
import os
import random

from nightcount_perception.locations import locations
import pytest
import yaml

from nightcount_eval.generate_scenario import write_scenario
from nightcount_eval.perception_eval import main, read_truth, score

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
LAYOUT_DIR = os.path.join(ROOT, 'src', 'nightcount_sim', 'config')


@pytest.fixture(scope='module')
def scenario(tmp_path_factory):
    out = tmp_path_factory.mktemp('s001')
    write_scenario(os.path.join(ROOT, 'scenarios', 's001.yaml'), LAYOUT_DIR, str(out))
    return str(out)


@pytest.fixture(scope='module')
def locs():
    with open(os.path.join(LAYOUT_DIR, 'warehouse_layout.yaml')) as f:
        return locations(yaml.safe_load(f))


def made_up(items, kind, rng, shift=(0.0, 0.0, 0.0), n=5, noise=0.02, distance=1.3):
    return [{'kind': kind, 'value': t['value'], 'score': 1.0, 'distance': distance,
             'map': [p + s + rng.gauss(0, noise) for p, s in zip(t['position'], shift)]}
            for t in items if t['visible'] for _ in range(n)]


def test_sightings_at_every_visible_label_score_fully(scenario, locs):
    pallets, markers, addresses = read_truth(scenario, {'A', 'B'})
    rng = random.Random(1)
    r = score(made_up(pallets, 'qr', rng) + made_up(markers, 'aruco', rng),
              pallets, markers, addresses, locs, 0.3, {'A', 'B'})
    assert r['qr']['recall'] == r['qr']['precision'] == r['qr']['read_recall'] == 1.0
    assert r['aruco']['recall'] == r['aruco']['precision'] == 1.0
    assert r['aruco']['visible'] == 30
    assert r['association']['by_volume']['accuracy'] == 1.0
    assert r['qr']['hidden'] == 1 and r['qr']['hidden_read'] == []   # s001: O1 hides one


def test_two_passes_count_each_pallet_once(scenario, tmp_path):
    pallets, markers, _ = read_truth(scenario, {'A', 'B'})
    rng = random.Random(2)
    skipped = next(t for t in pallets if t['visible'])
    kept = [t for t in pallets if t is not skipped]
    for name, shift in (('pass1', (0, 0, 0)), ('pass2', (0.08, -0.05, 0.0))):
        os.makedirs(tmp_path / name)
        with open(tmp_path / name / 'sightings.jsonl', 'w') as f:
            for s in made_up(kept, 'qr', rng, shift) + made_up(markers, 'aruco', rng, shift):
                f.write(json.dumps(s) + '\n')
    out = tmp_path / 'perception.json'
    assert main([str(tmp_path / 'pass1'), str(tmp_path / 'pass2'), '--scenario', scenario,
                 '--racks', 'A', 'B', '--layout', os.path.join(LAYOUT_DIR,
                                                               'warehouse_layout.yaml'),
                 '--out', str(out)]) == 0
    with open(out) as f:
        passes = json.load(f)['passes']
    assert passes['pass1']['qr']['counted'] == passes['all']['qr']['counted']
    visible = passes['all']['qr']['visible']
    assert passes['all']['qr']['matched'] == visible - 1
    assert passes['all']['qr']['missed'] == [skipped['id']]


def test_other_racks_and_far_sightings(scenario, locs):
    pallets, markers, addresses = read_truth(scenario, {'A', 'B'})
    others, _, _ = read_truth(scenario, {'D'})
    rng = random.Random(3)
    near = made_up(pallets, 'qr', rng) + made_up(markers, 'aruco', rng)
    far = made_up(others[:3], 'qr', rng, distance=6.2)   # rack D, seen from aisle 1
    r = score(near + far, pallets, markers, addresses, locs, 0.3, {'A', 'B'})
    assert r['qr']['other_racks'] == 3 and r['qr']['precision_in_racks'] == 1.0
    assert r['qr']['precision'] < 1.0
    r = score(near + far, pallets, markers, addresses, locs, 0.3, {'A', 'B'}, max_distance=2.5)
    assert r['beyond_max_distance'] == 15 and r['qr']['precision'] == 1.0
