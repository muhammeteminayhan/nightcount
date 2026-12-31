"""
Count scans whose LiDAR side faces came back empty inside an aisle.

    python3 lidar_dropouts.py scans.jsonl.gz > lidar_dropouts.txt

Gazebo's GPU LiDAR renders 360 deg as four 90 deg faces: front (315..45 deg from the robot's
+x), left (45..135), back (135..225) and right (225..315). Inside an aisle a rack front is
never farther than 1.8 m to either side, so a side face with no return at all there is a
rendering dropout, not an empty view. "Inside an aisle": x between 1.6 and 15.0 m and within
1 m of an aisle's centre line (y -4.9, 0, 4.9), from the Phase 1 layout.
"""
import gzip
import json
import math
import sys

AISLES_Y, X_RANGE = (-4.9, 0.0, 4.9), (1.6, 15.0)
FACES = {'left': (45, 135), 'right': (225, 315)}

with gzip.open(sys.argv[1], 'rt') as f:
    lines = f.read().splitlines()
header = json.loads(lines[0])['header']
records = [json.loads(line) for line in lines[1:]]


def face(name):
    lo, hi = FACES[name]
    return [i for i in range(header['ranges'])
            if lo <= math.degrees(header['angle_min'] + i * header['angle_increment']) % 360 < hi]


faces = {name: face(name) for name in FACES}
inside = [r for r in records if X_RANGE[0] < r['pose'][0] < X_RANGE[1]
          and min(abs(r['pose'][1] - y) for y in AISLES_Y) < 1.0]
print(f'scans: {len(records)}, inside an aisle: {len(inside)}')
for name, idx in faces.items():
    returns = sorted(sum(1 for i in idx if r['cm'][i]) for r in inside)
    empty = [r['t'] for r in inside if not any(r['cm'][i] for i in idx)]
    print(f'{name} face: {len(empty)} scans with no return; fewest returns in the others: '
          f'{[n for n in returns if n][:5]}')
both = [r['t'] for r in inside if not any(r['cm'][i] for idx in faces.values() for i in idx)]
print(f'both side faces empty: {len(both)} scans, at sim time {both[0] if both else "-"} .. '
      f'{both[-1] if both else "-"} s')
