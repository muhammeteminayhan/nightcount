"""Tests for the scenario databases: contents, and identical files for identical inventories."""
import hashlib
import os
import sqlite3

import pytest
import yaml

from nightcount_eval.inventory_db import dump, write_erp, write_truth
from nightcount_eval.scenario import generate

ROOT = os.environ.get('NIGHTCOUNT_ROOT', os.path.join(os.path.dirname(__file__), '..', '..', '..'))
LAYOUT = os.path.join(ROOT, 'src', 'nightcount_sim', 'config', 'warehouse_layout.yaml')
SPEC = {'catalog': {'skus': 40}, 'stock': {'fill': 0.6, 'pallets': [1, 3]},
        'discrepancies': {'missing': 2, 'extra': 2, 'wrong_sku': 2, 'misplaced': 2,
                          'occluded': 2}}


@pytest.fixture(scope='module')
def inventory():
    with open(LAYOUT) as f:
        return generate(yaml.safe_load(f), SPEC, seed=5)


def fake_poses(inventory):
    return {'markers': {loc.address: (0.0, 0.0, float(loc.marker_id), 0.0)
                        for loc in inventory.locations},
            'pallets': {p.pallet_id: (float(p.slot), 0.0, 0.0, 0.0) for p in inventory.pallets},
            'occluders': [(f'O{i}', a, s, 0.0, 0.0, 0.5, 1.2, 0.8, 1.0)
                          for i, (a, s) in enumerate(inventory.hidden, start=1)]}


def write_both(directory, inventory):
    write_erp(str(directory / 'erp.db'), inventory)
    write_truth(str(directory / 'truth.db'), inventory, {'seed': 5}, fake_poses(inventory))
    return [str(directory / name) for name in ('erp.db', 'truth.db')]


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def test_erp_holds_the_stock(tmp_path, inventory):
    erp, _ = write_both(tmp_path, inventory)
    db = sqlite3.connect(erp)
    rows = db.execute('SELECT address, sku, quantity FROM stock').fetchall()
    assert {(a, s): q for a, s, q in rows} == inventory.erp
    assert db.execute('SELECT COUNT(*) FROM locations').fetchone()[0] == 90
    orphans = db.execute('SELECT COUNT(*) FROM stock WHERE address NOT IN '
                         '(SELECT address FROM locations) OR sku NOT IN (SELECT sku FROM skus)')
    assert orphans.fetchone()[0] == 0


def test_truth_marks_hidden_pallets(tmp_path, inventory):
    _, truth = write_both(tmp_path, inventory)
    db = sqlite3.connect(truth)
    hidden = db.execute('SELECT address, slot FROM pallets WHERE visible = 0 ORDER BY address')
    assert hidden.fetchall() == sorted(inventory.hidden)
    assert db.execute('SELECT COUNT(*) FROM pallets').fetchone()[0] == len(inventory.pallets)
    kinds = db.execute('SELECT kind, COUNT(*) FROM discrepancies GROUP BY kind').fetchall()
    assert dict(kinds) == SPEC['discrepancies']
    occluders = db.execute('SELECT hides_address, hides_slot FROM occluders ORDER BY 1')
    assert occluders.fetchall() == sorted(inventory.hidden)


def test_same_inventory_same_files(tmp_path, inventory):
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    first, second = write_both(tmp_path / 'a', inventory), write_both(tmp_path / 'b', inventory)
    assert [dump(p) for p in first] == [dump(p) for p in second]
    assert [sha256(p) for p in first] == [sha256(p) for p in second]


def test_writing_again_replaces_the_file(tmp_path, inventory):
    first = [sha256(p) for p in write_both(tmp_path, inventory)]
    assert [sha256(p) for p in write_both(tmp_path, inventory)] == first
