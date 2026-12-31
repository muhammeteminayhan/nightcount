"""
Score a night's findings against the scenario's answer key (Phase 5, docs/05-reconcile.md 1.4).

    ros2 run nightcount_eval score_reconcile FINDINGS_JSON --scenario generated/scenarios/s101 \
        --coverage NIGHT_DIR/coverage.json [--out NIGHT_DIR/score.json]

A finding matches an injected discrepancy when the kind and its keys agree (missing, extra:
address and SKU; wrong_sku: also the SKU the pallet holds; misplaced: also where it stands),
one to one. TP: a finding that matches; FP: one that matches nothing; FN: an injected
discrepancy, not occluded, that nothing matches. An occluded trap is sprung when a finding
claims its pallet absent. Recall is also given over the discrepancies whose locations were
wholly covered, and a discrepancy is located when a finding names one of its addresses.
"""
import argparse
from collections import Counter
import json
import os
import sqlite3

KINDS = ('missing', 'extra', 'wrong_sku', 'misplaced')


def answer_key(scenario_dir):
    """Injected discrepancies with their keys, from truth.db."""
    db = sqlite3.connect(os.path.join(scenario_dir, 'truth.db'))
    pallets = {p: (a, s) for p, a, s in db.execute('SELECT pallet_id, address, sku FROM pallets')}
    key = []
    for kind, address, sku, pallet in db.execute(
            'SELECT kind, address, sku, pallet_id FROM discrepancies ORDER BY id'):
        stands, holds = pallets.get(pallet, (address, None))   # a missing pallet is gone
        k = {'missing': (kind, address, sku), 'extra': (kind, address, sku),
             'wrong_sku': (kind, address, sku, holds), 'misplaced': (kind, address, sku, stands),
             'occluded': (kind, address, sku)}[kind]
        key.append({'kind': kind, 'pallet': pallet, 'key': k,
                    'addresses': sorted({address, stands})})
    return key


def finding_key(f):
    return {'wrong_sku': (f['kind'], f['address'], f['sku'], f['found_sku']),
            'misplaced': (f['kind'], f['address'], f['sku'], f['target'])}.get(
        f['kind'], (f['kind'], f['address'], f['sku']))


def ratio(a, b):
    return round(a / b, 4) if b else None


def prf(tp, fp, fn):
    return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': ratio(tp, tp + fp),
            'recall': ratio(tp, tp + fn), 'f1': ratio(2 * tp, 2 * tp + fp + fn)}


def score(findings, key, surveyed):
    """Return the score of one night; surveyed: address -> bool (coverage.json)."""
    injected = [d for d in key if d['kind'] != 'occluded']
    waiting = {}
    for i, d in enumerate(injected):
        waiting.setdefault(d['key'], []).append(i)
    matched, match = set(), []
    for f in findings:
        queue = waiting.get(finding_key(f))
        match.append(bool(queue))
        if queue:
            matched.add(queue.pop(0))
    tp = Counter(f['kind'] for f, m in zip(findings, match) if m)
    fp = Counter(f['kind'] for f, m in zip(findings, match) if not m)
    fn = Counter(d['kind'] for i, d in enumerate(injected) if i not in matched)
    covered = {i for i, d in enumerate(injected)
               if all(surveyed.get(a, False) for a in d['addresses'])}
    traps = []
    for d in key:
        if d['kind'] == 'occluded':
            _, address, sku = d['key']
            sprung = any(f['kind'] in ('missing', 'wrong_sku', 'misplaced') and
                         f['address'] == address and f['sku'] == sku for f in findings)
            traps.append({'pallet': d['pallet'], 'address': address, 'sprung': sprung})
    named = {a for f in findings for a in (f['address'], f.get('target')) if a}
    low = [m for f, m in zip(findings, match) if f['low_confidence']]
    return {
        'per_kind': {k: prf(tp[k], fp[k], fn[k]) for k in KINDS},
        'overall': prf(sum(tp.values()), sum(fp.values()), sum(fn.values())),
        'recall_where_covered': {'found': len(covered & matched), 'of': len(covered),
                                 'recall': ratio(len(covered & matched), len(covered))},
        'located': {'located': sum(any(a in named for a in d['addresses']) for d in injected),
                    'of': len(injected)},
        'traps': {'held': sum(not t['sprung'] for t in traps),
                  'sprung': sum(t['sprung'] for t in traps), 'each': traps},
        'low_confidence': {'findings': len(low), 'tp': sum(low)},
        'false_positives': [{k: f[k] for k in ('kind', 'address', 'sku', 'found_sku', 'target',
                                               'confidence')}
                            for f, m in zip(findings, match) if not m],
        'false_negatives': [{'kind': d['kind'], 'pallet': d['pallet'], 'key': list(d['key']),
                             'covered': i in covered}
                            for i, d in enumerate(injected) if i not in matched]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('findings', help="the reconciliation's findings.json")
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--coverage', required=True, help="the night's coverage.json")
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    with open(args.findings) as f:
        findings = json.load(f)['findings']
    with open(args.coverage) as f:
        surveyed = {a: loc['surveyed'] for a, loc in json.load(f)['locations'].items()}
    result = dict(score(findings, answer_key(args.scenario), surveyed),
                  findings=args.findings, scenario=args.scenario)
    o, t = result['overall'], result['traps']
    print(f"score: TP {o['tp']}, FP {o['fp']}, FN {o['fn']}; precision {o['precision']}, "
          f"recall {o['recall']}, F1 {o['f1']}; traps held {t['held']}, sprung {t['sprung']}")
    for k, v in result['per_kind'].items():
        print(f"  {k:9s} TP {v['tp']} FP {v['fp']} FN {v['fn']}")
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(result, f, indent=1)
    return 0
