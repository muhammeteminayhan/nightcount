"""
What the confidence of a finding could rest on, measured on the development nights only.

    scripts/shell.sh python3 results/phase5/dev/confidence_inputs.py

Development data: Phase 4's gate runs of s001 and s001_blocked (docs/05-reconcile.md section
1.1); the suite is not read. For every count (QR sightings within 2.5 m, dedup at 0.3 m):
its sightings, closest distance, median reprojection error and best score, split by whether
the truth has a pallet of that SKU within 0.4 m. For every covered slot holding a visible
pallet: how often coverage saw the slot, split by whether that pallet was counted.
"""
import json
import math
import os
import sqlite3
import statistics

from nightcount_perception.dedup import cluster
from nightcount_perception.locations import locations
import yaml

from nightcount_reconcile.night import evidence, read_jsonl

root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
NIGHTS = {'s001': 'results/phase4/s001-20261231-072209',
          's001_blocked': 'results/phase4/s001_blocked-20261231-080859'}
with open(os.path.join(root, 'src/nightcount_sim/config/warehouse_layout.yaml')) as f:
    locs = locations(yaml.safe_load(f))


def spread(values):
    v = sorted(values)
    if not v:
        return 'none'
    q = [v[min(len(v) - 1, int(p * len(v)))] for p in (0.0, 0.1, 0.5, 0.9)]
    return f'n {len(v)}: min {q[0]}, 10% {q[1]}, median {q[2]}, 90% {q[3]}, max {v[-1]}'


for name, night in NIGHTS.items():
    truth = sqlite3.connect(os.path.join(root, 'generated/scenarios', name, 'truth.db'))
    pallets = list(truth.execute('SELECT pallet_id, address, slot, sku, visible, label_x, '
                                 'label_y, label_z FROM pallets'))
    sightings = [s for s in read_jsonl(os.path.join(root, night, 'sightings.jsonl.gz'))
                 if s['kind'] == 'qr' and s.get('map') and s['distance'] <= 2.5]
    counted = {}
    facts = {True: [], False: []}
    for c in cluster(sightings, 0.3):
        e = evidence(c.members)
        near = [p for p in pallets if p[3] == c.value and math.dist(p[5:8], c.centre) <= 0.4]
        facts[bool(near)].append(e)
        for p in near:
            counted[p[0]] = True
    print(f'== {name}: {len(facts[True])} counts with a pallet there, {len(facts[False])} without')
    for real in (True, False):
        for key in ('sightings', 'closest_m', 'reprojection_px', 'score'):
            print(f'  {"real" if real else "false"} counts, {key}: '
                  f'{spread([e[key] for e in facts[real]])}')
    with open(os.path.join(root, night, 'coverage.json')) as f:
        cover = json.load(f)['locations']
    seen = {True: [], False: []}
    for pid, address, slot, sku, visible, *_ in pallets:
        s = cover[address]['slots'][str(slot)]
        if visible and s['covered']:
            seen[pid in counted].append(s['seen'])
    print(f'  covered slots with a visible pallet, seen when counted: {spread(seen[True])}')
    print(f'  covered slots with a visible pallet, seen when not counted: {spread(seen[False])}')
    free = [s['seen'] for loc in cover.values() for s in loc['slots'].values() if s['covered']]
    print(f'  all covered slots, seen: {spread(free)}')
    print(f'  median seen over all covered slots: {statistics.median(free)}')
