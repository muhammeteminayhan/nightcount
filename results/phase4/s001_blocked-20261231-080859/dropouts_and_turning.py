"""
Do the empty LiDAR faces come while the robot turns? And when was the extra marker seen?

    python3 results/phase4/s001_blocked-20261231-080859/dropouts_and_turning.py

Yaw rate between consecutive logged scans (5 Hz), from the poses in scans.jsonl.gz; a scan is
a dropout when its camera-side face (45..135 deg) has no return. Counted twice: over all scans,
and over the scans taken inside an aisle (between the rack ends, within 1 m of the centre
line), where the face always has a rack front within reach (the fewest returns seen there
otherwise was 21, docs/04-mission.md section 4.3), so an empty face cannot be open space.
Then the extra marker sighting (perception.json, aruco.extra) is looked up in
sightings.jsonl.gz and set beside the nearest scan's pose and yaw rate.
"""
import gzip
import json
import math
import os

here = os.path.dirname(os.path.abspath(__file__))
with gzip.open(os.path.join(here, 'scans.jsonl.gz'), 'rt') as f:
    lines = f.read().splitlines()
header = json.loads(lines[0])['header']
scans = [json.loads(line) for line in lines[1:]]
face = [i for i in range(header['ranges'])
        if 45 <= math.degrees(header['angle_min'] + i * header['angle_increment']) % 360 < 135]
rows = []
for a, b in zip(scans, scans[1:]):
    dt = b['t'] - a['t']
    turn = math.atan2(math.sin(b['pose'][2] - a['pose'][2]), math.cos(b['pose'][2] - a['pose'][2]))
    rows.append((b['t'], abs(turn) / dt if dt > 0 else 0.0, not any(b['cm'][i] for i in face)))
in_aisle = {b['t'] for b in scans[1:] if 1.5 <= b['pose'][0] <= 15.1
            and min(abs(b['pose'][1] - y) for y in (-4.9, 0.0, 4.9)) <= 1.0}
aisle_rows = [r for r in rows if r[0] in in_aisle]
for name, subset in (('all scans', rows), ('inside an aisle', aisle_rows)):
    print(name)
    for lo, hi in ((0.0, 0.05), (0.05, 0.2), (0.2, 0.5), (0.5, 10.0)):
        band = [r for r in subset if lo <= r[1] < hi]
        n = sum(r[2] for r in band)
        print(f'  yaw rate {lo:4.2f}-{hi:5.2f} rad/s: {len(band):5d} scans, {n:4d} dropouts '
              f'({n / len(band):.1%})' if band else f'  yaw rate {lo}-{hi}: no scans')

with open(os.path.join(here, 'perception.json')) as f:
    extra = next(iter(json.load(f)['passes'].values()))['aruco']['extra']
with gzip.open(os.path.join(here, 'sightings.jsonl.gz'), 'rt') as f:
    sightings = [json.loads(line) for line in f]
for e in extra:
    near = [s for s in sightings if s['kind'] == 'aruco' and s['value'] == e['value']
            and math.dist(s['map'][:2], e['centre'][:2]) < 0.05]
    for s in near:
        t = s['stamp']
        scan = min(scans, key=lambda r: abs(r['t'] - t))
        rate = min(rows, key=lambda r: abs(r[0] - t))[1]
        print(f"extra marker {e['value']}: seen at t {t:.3f} by {s['camera']} at "
              f"{s['distance']} m, {s['angle_deg']} deg, reprojection {s['reprojection_px']} px, "
              f"placed at {s['map']}; robot at t {scan['t']}: pose {scan['pose']}, "
              f"yaw rate {rate:.2f} rad/s")
