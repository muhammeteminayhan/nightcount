"""Where the sightings from beyond 2.5 m come from: rack, level, and which way the code faced.

Run from the repository root:
    python3 results/phase3/gate-20261231-054711/far_sightings.py
A marker's rack and level follow from its id (15 per rack, 3 per bay). Rack C's markers face
north, toward aisle 2; a normal pointing south (negative y) means the robot, in aisle 1, saw the
plate from behind.
"""
import collections
import gzip
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))

for n in (1, 2):
    with gzip.open(os.path.join(HERE, f'pass{n}_sightings.jsonl.gz'), 'rt') as f:
        far = [r for r in map(json.loads, f) if r['distance'] > 2.5]
    groups = collections.defaultdict(list)
    for r in far:
        if r['kind'] == 'aruco':
            rack, level = 'ABCDEF'[int(r['value']) // 15], int(r['value']) % 3 + 1
            groups[f'marker, rack {rack}, level {level}'].append(r)
        else:
            groups['QR label'].append(r)
    print(f'pass {n}: {len(far)} sightings from beyond 2.5 m')
    for name, rows in sorted(groups.items()):
        south = sum(r['map_normal'][1] < 0 for r in rows) / len(rows)
        print(f'  {name:24} {len(rows):4d}   normal pointing south: {south:.2f}   '
              f'distance median {statistics.median(r["distance"] for r in rows):.2f} m')
