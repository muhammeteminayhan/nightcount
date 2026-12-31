"""
Which storage locations the mast cameras saw, worked out from the survey's scan log.

    ros2 run nightcount_mission coverage_report log/x/scans.jsonl --survey survey.json \
        --out coverage.json

Each logged scan comes with the robot's pose, which gives where each mast camera was and where
it looked. A slot (one pallet place of a location) counts as seen in that instant when the
place of its label is wholly in a camera's image, no farther than the counting range (2.5 m,
docs/03-perception.md §7.2), at an angle a label reads at, and the LiDAR finds nothing in the
aisle between the robot and the rack front in that direction. A slot is covered when it was
seen in at least MIN_VIEWS scans; a location is surveyed when all its slots are. What
perception read plays no part: an empty slot is covered when the cameras saw where its label
would be, so that "nothing there" can later be told from "not looked at".

The LiDAR scans one plane, 0.13 m above the floor. Anything crossing it is taken to hide all
three levels behind it: right for a forklift, too careful for a 1 m stack of empty pallets,
whose upper levels a camera could see. Too careful on purpose: a slot wrongly reported not
surveyed costs coverage, one wrongly reported surveyed would turn a hidden pallet into a
missing one.

Gazebo's GPU LiDAR renders its 360 deg scan as four 90 deg faces, and under load a face can
come back with no return at all (Phase 4 smoke test: 20 of 350 scans in an aisle, where the
rack front is never farther than 1.8 m). A scan whose face on the cameras' side is empty says
nothing about the view, so it counts neither as seen nor as blocked, but as unchecked.
"""
import argparse
import gzip
import json
import math
import os
import sys

from ament_index_python.packages import get_package_share_directory
import numpy as np

from nightcount_sim.mast import CAMERAS, HEIGHT, LENS_Y, POLE_X, WIDTH
from nightcount_sim.scene import Geometry, QR_SIZE
from nightcount_sim.warehouse import build
import yaml

HFOV = 1.085595             # rad: the TurtleBot3 camera's, which the mast cameras copy
MAX_DISTANCE = 2.5          # m: the counting range
MAX_ANGLE = math.radians(60)  # a QR label reads at 60 deg up to 1.5 m (docs/03, §1)
MIN_VIEWS = 3               # scans in which a slot must be seen
CLEARANCE = 0.15            # m: a LiDAR return this much short of the rack front is an obstacle
BEAMS = 1                   # beams either side of the label's bearing that must be clear
CAMERA_FACE = (math.pi / 4, 3 * math.pi / 4)   # the LiDAR face on the cameras' side, from +x


def slots(layout):
    """Every slot: (address, slot, label x, y, z, facing yaw, rack front y)."""
    warehouse = build(layout)
    g, rack = Geometry(warehouse), layout['rack']
    out = []
    for r in warehouse.racks:
        _, front, _ = g.frame(r.name)
        for bay in range(1, rack['bays'] + 1):
            for level in range(1, len(rack['beam_heights']) + 2):
                for slot in range(1, rack['slots'] + 1):
                    x, y, z, yaw = g.pallet_boxes(r.name, bay, level, slot)[1]
                    out.append((f'{r.name}{bay:02d}-{level:02d}', slot, x, y, z, yaw, front))
    return out


def camera_face(header):
    """Return the indices of the beams in the LiDAR face on the cameras' side."""
    a0, step = header['angle_min'], header['angle_increment']
    return [i for i in range(header['ranges'])
            if CAMERA_FACE[0] <= (a0 + i * step) % (2 * math.pi) < CAMERA_FACE[1]]


def views(records, header, places):
    """
    Count the scans in which each slot was in view: seen clearly, blocked, or unchecked.

    Return (seen, blocked, unchecked, stamps of the scans with an empty camera-side face).
    """
    p = np.array([s[2:] for s in places], float)          # x, y, z, yaw, front
    seen, blocked, unchecked = (np.zeros(len(p), int) for _ in range(3))
    face, empty = camera_face(header), []
    half_w = math.tan(HFOV / 2)
    half_h = half_w * HEIGHT / WIDTH
    sx, sy = header['scan_offset']
    a0, step, n = header['angle_min'], header['angle_increment'], header['ranges']
    facing = np.stack([np.cos(p[:, 3]), np.sin(p[:, 3])], axis=1)
    for rec in records:
        x, y, th = rec['pose']
        c, s = math.cos(th), math.sin(th)
        look, along = np.array([-s, c]), np.array([c, s])   # cameras look to the left
        lx, ly = x + c * sx - s * sy, y + s * sx + c * sy     # LiDAR origin
        ranges = np.asarray(rec['cm'], float) / 100.0
        in_view = np.zeros(len(p), bool)
        for _, cz in CAMERAS:
            cam = np.array([x + c * POLE_X - s * LENS_Y, y + s * POLE_X + c * LENS_Y])
            d = p[:, :2] - cam
            depth, lateral, vertical = d @ look, d @ along, p[:, 2] - cz
            dist = np.sqrt(depth ** 2 + lateral ** 2 + vertical ** 2)
            cos_angle = -(d * facing).sum(axis=1) / np.maximum(dist, 1e-9)
            in_view |= ((depth > 0) & (np.abs(lateral) + QR_SIZE / 2 <= depth * half_w)
                        & (np.abs(vertical) + QR_SIZE / 2 <= depth * half_h)
                        & (dist <= MAX_DISTANCE) & (cos_angle >= math.cos(MAX_ANGLE)))
        if not ranges[face].any():   # the face was not rendered: no word on the view
            empty.append(rec['t'])
            unchecked += in_view
            continue
        for i in np.flatnonzero(in_view):
            bearing = math.atan2(p[i, 1] - ly, p[i, 0] - lx)
            sin_b = math.sin(bearing)
            to_front = (p[i, 4] - ly) / sin_b if abs(sin_b) > 1e-6 else math.inf
            k = round(((bearing - th - a0) % (2 * math.pi)) / step)   # the beam towards it
            beams = ranges[[(k + j) % n for j in range(-BEAMS, BEAMS + 1)]]
            if np.any((beams > 0) & (beams < to_front - CLEARANCE)):
                blocked[i] += 1
            else:
                seen[i] += 1
    return seen, blocked, unchecked, empty


def reason(seen, blocked, unchecked):
    """Why a slot is not covered, or None when it is."""
    if seen >= MIN_VIEWS:
        return None
    if seen + blocked + unchecked < MIN_VIEWS:
        return 'not in view'
    return 'view blocked' if blocked >= unchecked else 'view unchecked: LiDAR face empty'


def coverage(records, header, layout):
    """
    Return (locations, stamps of the scans left unchecked).

    locations: per address, surveyed or not, with each slot's counts and the reason it is not
    covered.
    """
    places = slots(layout)
    seen, blocked, unchecked, empty = views(records, header, places)
    locations = {}
    for (address, slot, *_), v, b, u in zip(places, seen, blocked, unchecked):
        loc = locations.setdefault(address, {'slots': {}})
        loc['slots'][slot] = {'covered': bool(v >= MIN_VIEWS), 'seen': int(v),
                              'blocked': int(b), 'unchecked': int(u), 'reason': reason(v, b, u)}
    for loc in locations.values():
        loc['surveyed'] = all(s['covered'] for s in loc['slots'].values())
    return locations, empty


def read_log(path):
    """Return (header, records) of a survey scan log (JSONL, or gzipped JSONL if .gz)."""
    header, records = None, []
    with (gzip.open(path, 'rt') if path.endswith('.gz') else open(path)) as f:
        for line in f:
            item = json.loads(line)
            if 'header' in item:
                header = item['header']
            else:
                records.append(item)
    if header is None:
        raise ValueError(f'{path}: no header line')
    return header, records


def stretches(stamps, records):
    """Group the unchecked scans' stamps into runs of consecutive scans: [[first, last, n]]."""
    order = {r['t']: i for i, r in enumerate(records)}
    out = []
    for t in stamps:
        if out and order[t] == order[out[-1][1]] + 1:
            out[-1][1:] = [t, out[-1][2] + 1]
        else:
            out.append([t, t, 1])
    return out


def summarize(locations):
    surveyed = sorted(a for a, loc in locations.items() if loc['surveyed'])
    slots = [s for loc in locations.values() for s in loc['slots'].values()]
    racks = sorted({a[0] for a in locations})
    return {
        'locations': len(locations), 'surveyed': len(surveyed),
        'coverage': round(len(surveyed) / len(locations), 4),
        'slots': len(slots), 'slots_covered': sum(s['covered'] for s in slots),
        'by_rack': {r: f"{sum(locations[a]['surveyed'] for a in locations if a[0] == r)}/"
                       f"{sum(a[0] == r for a in locations)}" for r in racks},
        'not_surveyed': [
            {'address': a, 'slots': {k: s['reason'] for k, s in loc['slots'].items()
                                     if not s['covered']}}
            for a, loc in sorted(locations.items()) if not loc['surveyed']]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('log', help="survey's scan log (JSONL)")
    parser.add_argument('--survey', help="survey's JSON, to include its runs in the report")
    parser.add_argument('--layout', default=os.path.join(
        get_package_share_directory('nightcount_sim'), 'config', 'warehouse_layout.yaml'))
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    header, records = read_log(args.log)
    with open(args.layout) as f:
        layout = yaml.safe_load(f)
    locations, empty = coverage(records, header, layout)
    report = {'parameters': {'max_distance_m': MAX_DISTANCE, 'max_angle_deg': 60,
                             'min_views': MIN_VIEWS, 'clearance_m': CLEARANCE, 'beams': BEAMS},
              'scans': len(records), 'scans_unchecked': stretches(empty, records),
              'summary': summarize(locations), 'locations': locations}
    if args.survey:
        with open(args.survey) as f:
            report['runs'] = json.load(f)['runs']
    s = report['summary']
    print(f"coverage: {s['surveyed']}/{s['locations']} locations surveyed ({s['coverage']:.1%}), "
          f"{s['slots_covered']}/{s['slots']} slots, from {len(records)} scans "
          f"({len(empty)} with no LiDAR return on the cameras' side, left unchecked); by rack "
          f"{s['by_rack']}; not surveyed: "
          + (', '.join(f"{n['address']} {n['slots']}" for n in s['not_surveyed']) or 'none'))
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(report, f, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
