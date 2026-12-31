"""
Score perception runs against a scenario's ground truth (the Phase 3 gate).

    ros2 run nightcount_eval evaluate_perception --scenario generated/scenarios/s001 \
        --racks A B --out results/x/perception.json PASS_DIR [PASS_DIR ...]

Each PASS_DIR holds a sightings.jsonl from label_detector. Every pass is scored alone, and all
of them together: a pallet seen on two passes must still count once. For the given racks:
- labels: visible pallet labels read at least once within MATCH of where the label is;
- pallets: label_detector's sightings counted by dedup.cluster, each count matched one-to-one
  to a truth pallet of its SKU within MATCH, nearest first: recall, precision, position error;
- association: matched counts given the right address by volume and by nearest marker;
- markers: location markers counted the same way.
The robot learns a marker's address from the ERP (erp.db), never from the truth.
"""
import argparse
import json
import math
import os
import sqlite3
import statistics

from ament_index_python.packages import get_package_share_directory
from nightcount_perception.dedup import cluster, TOLERANCE
from nightcount_perception.locations import by_nearest_marker, by_volume, locations
import yaml

MATCH = 0.4   # m, under half the 0.87 m between neighbouring slots' labels


def read_sightings(pass_dir):
    with open(os.path.join(pass_dir, 'sightings.jsonl')) as f:
        return [json.loads(line) for line in f if line.strip()]


def read_truth(scenario_dir, racks):
    db = sqlite3.connect(os.path.join(scenario_dir, 'truth.db'))
    rack_of = lambda address: address[0] in racks   # noqa: E731
    pallets = [{'id': i, 'address': a, 'slot': s, 'value': sku, 'visible': bool(v),
                'position': (x, y, z)}
               for i, a, s, sku, v, x, y, z in db.execute(
                   'SELECT pallet_id, address, slot, sku, visible, label_x, label_y, label_z '
                   'FROM pallets ORDER BY pallet_id') if rack_of(a)]
    markers = [{'id': a, 'address': a, 'value': str(m), 'visible': True, 'position': (x, y, z)}
               for a, m, x, y, z in db.execute(
                   'SELECT address, marker_id, marker_x, marker_y, marker_z FROM locations '
                   'ORDER BY address') if rack_of(a)]
    erp = sqlite3.connect(os.path.join(scenario_dir, 'erp.db'))
    addresses = {str(m): a for a, m in erp.execute('SELECT address, marker_id FROM locations')}
    return pallets, markers, addresses


def match(clusters, items):
    """One-to-one (cluster, item, distance) of one value within MATCH, nearest first."""
    pairs = sorted((math.dist(c.centre, t['position']), i, j)
                   for i, c in enumerate(clusters) for j, t in enumerate(items)
                   if c.value == t['value'] and math.dist(c.centre, t['position']) <= MATCH)
    used_c, used_t, matched = set(), set(), []
    for d, i, j in pairs:
        if i not in used_c and j not in used_t:
            used_c.add(i)
            used_t.add(j)
            matched.append((clusters[i], items[j], d))
    return matched


def spread(values):
    return {'mean': round(statistics.fmean(values), 4), 'max': round(max(values), 4)} \
        if values else None


def ratio(a, b):
    return round(a / b, 4) if b else None


def score(sightings, pallets, markers, addresses, locs, tolerance):
    placed = [s for s in sightings if s.get('map') is not None]
    report = {'sightings': len(sightings), 'unplaced': len(sightings) - len(placed)}
    for kind, items in (('qr', pallets), ('aruco', markers)):
        mine = [s for s in placed if s['kind'] == kind]
        visible = [t for t in items if t['visible']]
        read = [t for t in items if any(s['value'] == t['value'] and
                                        math.dist(s['map'], t['position']) <= MATCH
                                        for s in mine)]
        counts = cluster(mine, tolerance)
        matched = match(counts, visible)
        found = {id(c) for c, _, _ in matched}
        report[kind] = {
            'sightings': len(mine), 'visible': len(visible),
            'read': sum(t['visible'] for t in read), 'read_recall': ratio(
                sum(t['visible'] for t in read), len(visible)),
            'hidden': len(items) - len(visible),
            'hidden_read': [t['id'] for t in read if not t['visible']],
            'counted': len(counts), 'matched': len(matched),
            'recall': ratio(len(matched), len(visible)),
            'precision': ratio(len(matched), len(counts)),
            'position_error_m': spread([d for _, _, d in matched]),
            'missed': sorted(set(t['id'] for t in visible) - {t['id'] for _, t, _ in matched}),
            'extra': [{'value': c.value, 'centre': [round(v, 3) for v in c.centre],
                       'sightings': len(c.members)} for c in counts if id(c) not in found]}
        if kind == 'aruco':
            seen_markers = {addresses[c.value]: c.centre for c in counts if c.value in addresses}
    tally, wrong = {'by_volume': [0, 0], 'by_nearest_marker': [0, 0]}, []
    for c, t, _ in match(cluster([s for s in placed if s['kind'] == 'qr'], tolerance),
                         [t for t in pallets if t['visible']]):
        volume = by_volume(c.centre, locs)
        nearest = by_nearest_marker(c.centre, seen_markers)
        for name, got in (('by_volume', volume), ('by_nearest_marker', nearest)):
            right = got is not None and got[0] == t['address']
            tally[name][0] += right
            tally[name][1] += 1
            if not right:
                wrong.append({'pallet': t['id'], 'truth': t['address'], 'method': name,
                              'got': got and got[0]})
    report['association'] = {name: {'right': r, 'of': n, 'accuracy': ratio(r, n)}
                             for name, (r, n) in tally.items()}
    report['association']['wrong'] = wrong
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('passes', nargs='+', help='directories with a sightings.jsonl')
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--racks', nargs='+', required=True)
    parser.add_argument('--tolerance', type=float, default=TOLERANCE)
    parser.add_argument('--layout', default=os.path.join(
        get_package_share_directory('nightcount_sim'), 'config', 'warehouse_layout.yaml'))
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    pallets, markers, addresses = read_truth(args.scenario, set(args.racks))
    with open(args.layout) as f:
        locs = locations(yaml.safe_load(f))
    runs = {os.path.basename(os.path.normpath(p)): read_sightings(p) for p in args.passes}
    if len(runs) > 1:
        runs['all'] = [s for sightings in list(runs.values()) for s in sightings]
    result = {'scenario': args.scenario, 'racks': args.racks, 'tolerance_m': args.tolerance,
              'match_m': MATCH, 'passes': {name: score(s, pallets, markers, addresses, locs,
                                                       args.tolerance)
                                           for name, s in runs.items()}}
    for name, r in result['passes'].items():
        print(f"{name}: pallets {r['qr']['matched']}/{r['qr']['visible']} counted right "
              f"(recall {r['qr']['recall']}, precision {r['qr']['precision']}, "
              f"{r['qr']['counted']} counts); markers {r['aruco']['matched']}/"
              f"{r['aruco']['visible']}; address by volume {r['association']['by_volume']}, "
              f"by nearest marker {r['association']['by_nearest_marker']}")
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(result, f, indent=1)
    return 0
