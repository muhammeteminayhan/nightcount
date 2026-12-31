"""
Count marker sightings read from in front of their plate and from behind it.

    python3 scripts/marker_back_reads.py <sightings.jsonl[.gz]> <scans.jsonl[.gz]> <scenario dir>

A plate faces the aisle: truth.db's marker_yaw is +-pi/2, so its normal n lies along +-y. A
sighting is read from behind when the camera stood behind the plate: n * (y_robot - y_plate)
< 0, with the robot's pose from the survey's scan log at the nearest stamp (the camera is
within 7 cm of the robot's centre). A printed plate has nothing on its back, so reads from
behind are a flaw of the scene (docs/03-perception.md section 7.1), fixed in the scene
generator for Phase 5. Also counted: reads from in front whose detected normal (map_normal,
turned towards the camera) points away from the camera, a pose flip of the small square.
"""
import bisect
from collections import defaultdict
import gzip
import json
import math
import os
import sqlite3
import statistics
import sys


def read(path):
    with (gzip.open if path.endswith('.gz') else open)(path, 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]


def plates(scenario_dir):
    """Marker id -> (address, y of the plate, n: the plate's normal along y)."""
    db = sqlite3.connect(os.path.join(scenario_dir, 'truth.db'))
    return {str(m): (a, y, math.copysign(1.0, math.sin(yaw))) for a, m, y, yaw in db.execute(
        'SELECT address, marker_id, marker_y, marker_yaw FROM locations')}


def count(sightings, scans, plates, until=math.inf):
    """Return (distances per (side, floor level), flipped normals per floor level)."""
    stamps = [r['t'] for r in scans]
    reads, flipped = defaultdict(list), defaultdict(int)
    for s in sightings:
        if s['kind'] != 'aruco' or s.get('map') is None or s['value'] not in plates:
            continue
        if s['stamp'] > until:
            continue
        address, y_plate, n = plates[s['value']]
        i = min(bisect.bisect(stamps, s['stamp']), len(stamps) - 1)
        pose = min(scans[max(i - 1, 0)], scans[i], key=lambda r: abs(r['t'] - s['stamp']))['pose']
        side = 'front' if n * (pose[1] - y_plate) > 0 else 'behind'
        floor = address.endswith('-01')
        reads[side, floor].append(s['distance'])
        if side == 'front' and n * s['map_normal'][1] < 0:
            flipped[floor] += 1
    return reads, flipped


def report(reads, flipped):
    lines = []
    for side in ('front', 'behind'):
        for floor in (True, False):
            d = reads[side, floor]
            where = 'floor-level plates' if floor else 'beam plates'
            line = f'read from {side:6s} of {where:18s}: {len(d):5d}'
            if d:
                line += f'  (distance min {min(d):.2f} m, median {statistics.median(d):.2f} m)'
            if side == 'front':
                line += f'; detected normal flipped in {flipped[floor]}'
            lines.append(line)
    return '\n'.join(lines)


if __name__ == '__main__':
    print(report(*count(read(sys.argv[1]), read(sys.argv[2])[1:], plates(sys.argv[3]))))
