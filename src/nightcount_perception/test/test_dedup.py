"""Tests for dedup.py with synthetic sightings."""
import random

from nightcount_perception.dedup import cluster


def sightings(value, centre, n, noise, rng, shift=(0.0, 0.0, 0.0)):
    return [{'value': value, 'score': rng.random(),
             'map': [c + s + rng.gauss(0, noise) for c, s in zip(centre, shift)]}
            for _ in range(n)]


def test_one_pallet_seen_on_two_passes_counts_once():
    rng = random.Random(1)
    first = sightings('SKU-0036', (8.3, -3.6, 0.54), 30, 0.03, rng)
    second = sightings('SKU-0036', (8.3, -3.6, 0.54), 30, 0.03, rng, shift=(0.08, 0.05, 0))
    found = cluster(first + second, tolerance=0.3)
    assert len(found) == 1 and len(found[0].members) == 60


def test_two_pallets_of_one_sku_side_by_side():
    rng = random.Random(2)
    both = (sightings('SKU-0037', (8.3, -3.6, 1.74), 30, 0.03, rng)
            + sightings('SKU-0037', (9.167, -3.6, 1.74), 30, 0.03, rng))
    rng.shuffle(both)
    assert len(cluster(both, tolerance=0.3)) == 2
    assert len(cluster(both, tolerance=1.0)) == 1   # too large a tolerance merges them


def test_different_values_never_merge():
    rng = random.Random(3)
    found = cluster(sightings('SKU-0001', (1, 1, 1), 5, 0.01, rng)
                    + sightings('SKU-0002', (1, 1, 1), 5, 0.01, rng))
    assert sorted(c.value for c in found) == ['SKU-0001', 'SKU-0002']


def test_greedy_order_is_repaired_by_merging():
    # Two sightings 0.4 m apart start two clusters; one between them pulls their centres within
    # the tolerance, and the merge step joins them.
    points = [(0.0, 0, 0), (0.4, 0, 0), (0.2, 0, 0), (0.2, 0, 0)]
    found = cluster([{'value': 'v', 'score': 0, 'map': p} for p in points], tolerance=0.3)
    assert len(found) == 1


def test_best_sighting_and_unlocated_ones():
    found = cluster([{'value': 'v', 'score': 0.2, 'map': (0, 0, 0)},
                     {'value': 'v', 'score': 0.9, 'map': (0.01, 0, 0)},
                     {'value': 'v', 'score': 1.0, 'map': None}])
    assert len(found) == 1 and found[0].best['score'] == 0.9
