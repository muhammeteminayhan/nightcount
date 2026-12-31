"""
Reconcile one night against the ERP: per location a status, and the findings with confidence.

    ros2 run nightcount_reconcile reconcile NIGHT_DIR --erp generated/scenarios/s101/erp.db \
        [--tolerance 0.3] [--max-distance 2.5] [--out NIGHT_DIR/findings.json]

NIGHT_DIR holds what a night recorded: sightings.jsonl(.gz) from label_detector and
coverage.json from coverage_report. The ERP is the only other input (with the layout for the
locations' geometry); the truth is never read. The rules: docs/05-reconcile.md section 1.3.
"""
import argparse
from collections import Counter
import json
import os
import subprocess

from ament_index_python.packages import get_package_share_directory
from nightcount_perception.locations import locations
import yaml

from nightcount_reconcile import confidence, night
from nightcount_reconcile.diff import reconcile


def git_revision():
    here = os.path.dirname(os.path.abspath(__file__))
    run = lambda *a: subprocess.run(['git', *a], cwd=here, capture_output=True, text=True)  # noqa
    commit = run('rev-parse', 'HEAD').stdout.strip() or None
    return {'commit': commit, 'tracked_changes': run('diff', '--quiet', 'HEAD').returncode != 0}


def find(night_dir, name):
    for path in (os.path.join(night_dir, name), os.path.join(night_dir, name + '.gz')):
        if os.path.exists(path):
            return path
    raise SystemExit(f'no {name} in {night_dir}')


def run(night_dir, erp, layout, tolerance, max_distance):
    """Return the reconciliation of one night as a dict, ready for findings.json."""
    with open(layout) as f:
        locs = locations(yaml.safe_load(f))
    counts = night.counts(night.read_jsonl(find(night_dir, 'sightings.jsonl')), locs,
                          tolerance, max_distance)
    with open(find(night_dir, 'coverage.json')) as f:
        cover, absent = night.coverage(json.load(f))
    findings, places = reconcile(night.expected(erp), counts, cover,
                                 locs[0].slots, night.centres(locs), absent)
    rows = [{'kind': f.kind, 'address': f.address, 'sku': f.sku, 'found_sku': f.found_sku,
             'target': f.target, 'confidence': f.confidence,
             'low_confidence': f.confidence < confidence.LOW,
             'count': f.count and dict(f.count.evidence, slot=f.count.slot)}
            for f in findings]
    unplaced = [dict(c.evidence, sku=c.sku) for c in counts if c.address is None]
    return {
        'git': git_revision(), 'night': night_dir, 'erp': erp,
        'parameters': {'tolerance_m': tolerance, 'max_distance_m': max_distance,
                       'confidence': {k: getattr(confidence, k) for k in (
                           'FULL_SIGHTINGS', 'GOOD_FIT_PX', 'FULL_SEEN', 'LOW')}},
        'summary': {'counts': len(counts), 'unplaced_counts': len(unplaced),
                    'findings': len(rows), 'by_kind': dict(sorted(Counter(
                        r['kind'] for r in rows).items())),
                    'low_confidence': sum(r['low_confidence'] for r in rows),
                    'locations': dict(sorted(Counter(
                        p['status'] for p in places.values()).items()))},
        'findings': rows, 'unplaced': unplaced, 'locations': places}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('night', help='directory with sightings.jsonl(.gz) and coverage.json')
    parser.add_argument('--erp', required=True, help="the scenario's erp.db")
    parser.add_argument('--tolerance', type=float, default=0.3)
    parser.add_argument('--max-distance', type=float, default=2.5)
    parser.add_argument('--layout', default=os.path.join(
        get_package_share_directory('nightcount_sim'), 'config', 'warehouse_layout.yaml'))
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    result = run(args.night, args.erp, args.layout, args.tolerance, args.max_distance)
    s = result['summary']
    print(f"reconcile: {s['counts']} counts ({s['unplaced_counts']} outside every location); "
          f"{s['findings']} findings {s['by_kind']}, {s['low_confidence']} low confidence; "
          f"locations {s['locations']}")
    for r in result['findings']:
        extra = r['found_sku'] and f" found {r['found_sku']}" or r['target'] and \
            f" found in {r['target']}" or ''
        print(f"  {r['kind']:9s} {r['address']} {r['sku']}{extra}  confidence {r['confidence']}")
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(result, f, indent=1)
    return 0
