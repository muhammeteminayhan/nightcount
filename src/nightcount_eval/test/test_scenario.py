"""Tests for the scenario inventory: determinism, and an answer key for every difference."""
import os

import pytest
import yaml

from nightcount_eval.scenario import generate, KINDS, locations, stock

ROOT = os.environ.get('NIGHTCOUNT_ROOT', os.path.join(os.path.dirname(__file__), '..', '..', '..'))
LAYOUT = os.path.join(ROOT, 'src', 'nightcount_sim', 'config', 'warehouse_layout.yaml')
SPEC = {'catalog': {'skus': 40}, 'stock': {'fill': 0.6, 'pallets': [1, 3]},
        'discrepancies': {'missing': 3, 'extra': 2, 'wrong_sku': 2, 'misplaced': 2,
                          'occluded': 2}}


@pytest.fixture(scope='module')
def layout():
    with open(LAYOUT) as f:
        return yaml.safe_load(f)


def expected_deltas(inventory):
    """(address, sku) -> world minus ERP quantity, as the answer key says it should be."""
    deltas = {}
    for d in inventory.discrepancies:
        if d.kind in ('missing', 'wrong_sku', 'misplaced'):
            deltas[(d.address, d.sku)] = deltas.get((d.address, d.sku), 0) - 1
        new = next((p for p in inventory.pallets if p.pallet_id == d.pallet_id), None)
        if d.kind in ('extra', 'wrong_sku', 'misplaced'):
            deltas[(new.address, new.sku)] = deltas.get((new.address, new.sku), 0) + 1
    return deltas


def test_locations_cover_the_layout(layout):
    locs = locations(layout)
    assert len(locs) == 6 * 5 * 3
    assert [loc.marker_id for loc in locs] == list(range(len(locs)))
    assert len({loc.address for loc in locs}) == len(locs)
    assert locs[0].address == 'A01-01' and locs[-1].address == 'F05-03'


def test_same_seed_same_inventory(layout):
    assert generate(layout, SPEC, seed=7) == generate(layout, SPEC, seed=7)
    assert generate(layout, SPEC, seed=7) != generate(layout, SPEC, seed=8)


@pytest.mark.parametrize('seed', range(1, 11))
def test_every_difference_is_in_the_answer_key(layout, seed):
    inventory = generate(layout, SPEC, seed)
    world = stock(inventory.pallets)
    actual = {key: world.get(key, 0) - inventory.erp.get(key, 0)
              for key in set(world) | set(inventory.erp)}
    actual = {key: delta for key, delta in actual.items() if delta}
    assert actual == expected_deltas(inventory)
    counts = {kind: sum(d.kind == kind for d in inventory.discrepancies) for kind in KINDS}
    assert counts == SPEC['discrepancies']


@pytest.mark.parametrize('seed', range(1, 11))
def test_occluded_pallets_stand_on_the_floor_and_are_listed(layout, seed):
    inventory = generate(layout, SPEC, seed)
    level = {loc.address: loc.level for loc in inventory.locations}
    world = {(p.address, p.slot): p for p in inventory.pallets}
    assert len(inventory.hidden) == 2
    for address, slot in inventory.hidden:
        assert level[address] == 1
        pallet = world[(address, slot)]
        assert inventory.erp[(address, pallet.sku)] >= 1


def test_each_location_has_at_most_one_discrepancy(layout):
    inventory = generate(layout, SPEC, seed=3)
    touched = [d.address for d in inventory.discrepancies]
    stands = {p.pallet_id: p.address for p in inventory.pallets}
    touched += [stands[d.pallet_id] for d in inventory.discrepancies if d.kind == 'misplaced']
    assert len(touched) == len(set(touched))


def test_too_many_discrepancies_are_refused(layout):
    spec = dict(SPEC, discrepancies={'missing': 1000})
    with pytest.raises(ValueError, match='not enough pallets'):
        generate(layout, spec, seed=1)


@pytest.mark.parametrize('seed', range(1, 11))
def test_answer_key_names_the_pallet(layout, seed):
    inventory = generate(layout, SPEC, seed)
    world = {p.pallet_id: p for p in inventory.pallets}
    for d in inventory.discrepancies:
        assert d.detail.startswith(d.pallet_id)
        assert (d.pallet_id in world) == (d.kind != 'missing')
        if d.kind == 'wrong_sku':
            assert world[d.pallet_id].sku != d.sku and world[d.pallet_id].address == d.address
        if d.kind == 'misplaced':
            assert world[d.pallet_id].address != d.address and world[d.pallet_id].sku == d.sku
