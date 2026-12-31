"""Placement error of every sighting against the truth, by distance from the camera.

Run from the repository root after generating the scenario:
    python3 results/phase3/gate-20261231-054711/error_by_distance.py
Error: distance in the map from a sighting to the nearest truth label (pallet) or marker that
has the same value, in any rack. It reads the sightings the gate saved here.
"""
import collections
import gzip
import json
import math
import os
import sqlite3
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
BINS = [(0.0, 1.5), (1.5, 2.5), (2.5, 4.0), (4.0, 8.0), (8.0, math.inf)]

db = sqlite3.connect('generated/scenarios/s001/truth.db')
truth = collections.defaultdict(list)
for sku, *p in db.execute('SELECT sku, label_x, label_y, label_z FROM pallets'):
    truth['qr', sku].append(p)
for marker, *p in db.execute('SELECT marker_id, marker_x, marker_y, marker_z FROM locations'):
    truth['aruco', str(marker)].append(p)

rows = []
for n in (1, 2):
    with gzip.open(os.path.join(HERE, f'pass{n}_sightings.jsonl.gz'), 'rt') as f:
        rows += [json.loads(line) for line in f]
print(f'{len(rows)} sightings, {sum(r["map"] is None for r in rows)} without a map position')
print('kind   distance [m]   sightings   error median   error p95   error max   share > 0.15 m'
      '   px per cell/module median')
for kind in ('aruco', 'qr'):
    for lo, hi in BINS:
        band = [r for r in rows if r['kind'] == kind and r['map'] is not None
                and lo < r['distance'] <= hi]
        if not band:
            continue
        errors = sorted(min(math.dist(r['map'], p) for p in truth[kind, r['value']]) for r in band)
        pixels = statistics.median(r['px_per_unit'] for r in band)
        p95 = errors[min(len(errors) - 1, int(0.95 * len(errors)))]
        far = sum(e > 0.15 for e in errors) / len(errors)
        print(f'{kind:6} {lo:4.1f} - {hi:<5.1f}   {len(errors):9d}   '
              f'{statistics.median(errors):12.3f}'
              f'   {p95:9.3f}   {errors[-1]:9.3f}   {far:14.3f}   {pixels:25.1f}')
