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

"counted" and "precision" take every count. A run in one aisle also reads, correctly, labels
of other racks (through gaps in the racks, or while turning); "counted_in_racks" and
"precision_in_racks" leave out counts that lie over another rack (its locations seen from
above: markers sit on beam faces, between two levels' spaces). --max-distance leaves out
sightings farther from the camera than that, before counting.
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


def rack_of(position, locs):
    """Rack whose locations, seen from above (x and y only), hold the position, or None."""
    for loc in locs:
        if loc.x[0] <= position[0] <= loc.x[1] and loc.y[0] <= position[1] <= loc.y[1]:
            return loc.address[0]
    return None


def ratio(a, b):
    return round(a / b, 4) if b else None


def score(sightings, pallets, markers, addresses, locs, tolerance, racks, max_distance=None):
    placed = [s for s in sightings if s.get('map') is not None]
    report = {'sightings': len(sightings), 'unplaced': len(sightings) - len(placed)}
    if max_distance is not None:
        near = [s for s in placed if s['distance'] <= max_distance]
        report['beyond_max_distance'] = len(placed) - len(near)
        placed = near
    for kind, items in (('qr', pallets), ('aruco', markers)):
        mine = [s for s in placed if s['kind'] == kind]
        visible = [t for t in items if t['visible']]
        read = [t for t in items if any(s['value'] == t['value'] and
                                        math.dist(s['map'], t['position']) <= MATCH
                                        for s in mine)]
        counts = cluster(mine, tolerance)
        matched = match(counts, visible)
        found = {id(c) for c, _, _ in matched}
        rack = {id(c): rack_of(c.centre, locs) for c in counts}
        ours = [c for c in counts if rack[id(c)] is None or rack[id(c)] in racks]
        report[kind] = {
            'sightings': len(mine), 'visible': len(visible),
            'read': sum(t['visible'] for t in read), 'read_recall': ratio(
                sum(t['visible'] for t in read), len(visible)),
            'hidden': len(items) - len(visible),
            'hidden_read': [t['id'] for t in read if not t['visible']],
            'counted': len(counts), 'matched': len(matched),
            'recall': ratio(len(matched), len(visible)),
            'precision': ratio(len(matched), len(counts)),
            'counted_in_racks': len(ours), 'precision_in_racks': ratio(len(matched), len(ours)),
            'other_racks': len(counts) - len(ours),
            'position_error_m': spread([d for _, _, d in matched]),
            'missed': sorted(set(t['id'] for t in visible) - {t['id'] for _, t, _ in matched}),
            'extra': [{'value': c.value, 'centre': [round(v, 3) for v in c.centre],
                       'rack': rack[id(c)], 'sightings': len(c.members),
                       'distance_m': spread([m['distance'] for m in c.members])}
                      for c in counts if id(c) not in found]}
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
    parser.add_argument('--max-distance', type=float,
                        help='leave out sightings farther than this from the camera [m]')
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
              'max_distance_m': args.max_distance, 'match_m': MATCH,
              'passes': {name: score(s, pallets, markers, addresses, locs, args.tolerance,
                                     set(args.racks), args.max_distance)
                         for name, s in runs.items()}}
    for name, r in result['passes'].items():
        q, a = r['qr'], r['aruco']
        print(f"{name}: pallets {q['matched']}/{q['visible']} counted right (recall "
              f"{q['recall']}; {q['counted_in_racks']} counts in racks {' '.join(args.racks)}, "
              f"precision {q['precision_in_racks']}; {q['other_racks']} in other racks); "
              f"markers {a['matched']}/{a['visible']} ({a['counted_in_racks']} counts in "
              f"racks, {a['other_racks']} in others); address right by volume "
              f"{r['association']['by_volume']['accuracy']}, by nearest marker "
              f"{r['association']['by_nearest_marker']['accuracy']}")
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(result, f, indent=1)
    return 0
