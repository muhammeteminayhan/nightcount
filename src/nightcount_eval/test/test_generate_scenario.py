"""Tests for generate_scenario: the same scenario file gives the same files, in any process."""
import json
import os
import subprocess
import sys

import yaml

ROOT = os.environ.get('NIGHTCOUNT_ROOT', os.path.join(os.path.dirname(__file__), '..', '..', '..'))
LAYOUT_DIR = os.path.join(ROOT, 'src', 'nightcount_sim', 'config')
SCENARIO = {'name': 'test', 'seed': 3, 'layout': 'warehouse', 'catalog': {'skus': 20},
            'stock': {'fill': 0.5, 'pallets': [1, 3]},
            'discrepancies': {'missing': 1, 'extra': 1, 'wrong_sku': 1, 'misplaced': 1,
                              'occluded': 2}}


def generate(tmp_path, out, hash_seed, **changes):
    scenario = tmp_path / f'{out}.yaml'
    scenario.write_text(yaml.safe_dump(dict(SCENARIO, **changes)))
    env = dict(os.environ, PYTHONHASHSEED=str(hash_seed))   # set and dict order must not matter
    subprocess.run([sys.executable, '-m', 'nightcount_eval.generate_scenario', str(scenario),
                    '--out', str(tmp_path / out), '--layout-dir', LAYOUT_DIR],
                   check=True, env=env, capture_output=True)
    with open(tmp_path / out / 'manifest.json') as f:
        return json.load(f)


def test_same_scenario_gives_identical_files_in_separate_processes(tmp_path):
    first, second = generate(tmp_path, 'a', 1), generate(tmp_path, 'b', 2)
    assert first == second
    for name in first['files']:
        assert (tmp_path / 'a' / name).read_bytes() == (tmp_path / 'b' / name).read_bytes()


def test_manifest_counts_the_scenario(tmp_path):
    manifest = generate(tmp_path, 'a', 0)
    assert manifest['counts']['discrepancies'] == SCENARIO['discrepancies']
    assert manifest['counts']['occluders'] == 2
    assert manifest['counts']['locations'] == 90
    assert {'world.sdf', 'erp.db', 'truth.db'} <= set(manifest['files'])


def test_another_seed_gives_another_world(tmp_path):
    first, other = generate(tmp_path, 'a', 0), generate(tmp_path, 'b', 0, seed=4)
    assert first['files']['world.sdf'] != other['files']['world.sdf']
    assert first['database_dumps'] != other['database_dumps']
