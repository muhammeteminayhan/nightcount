#!/usr/bin/env python3
"""
Explain each false positive and false negative of a scored suite (Phase 5 diagnostics).

    scripts/shell.sh python3 scripts/explain_errors.py results/phase5/suite \
        --results results/phase5 --scenarios generated/scenarios

For each night in score_suite's summary.json and each error its score lists: the finding or
the injected discrepancy; what the reconciliation recorded at the locations involved (status,
ERP, counted, unconfirmed) and every finding it made there; what stands there in truth.db
(slot:SKU, pallet, hidden or not); and how coverage saw each slot (C covered or - not, seen,
blocked, unchecked, reason). Reads the answer key: for scored suites only.
"""
import argparse
import json
import os
import sqlite3


def load(path):
    with open(path) as f:
        return json.load(f)


def truth(scenario_dir):
    """Return address -> its pallets as text, and pallet -> the discrepancy's detail."""
    db = sqlite3.connect(os.path.join(scenario_dir, 'truth.db'))
    here = {}
    for pallet, address, slot, sku, visible in db.execute(
            'SELECT pallet_id, address, slot, sku, visible FROM pallets ORDER BY address, slot'):
        hidden = '' if visible else ', hidden'
        here.setdefault(address, []).append(f'{slot}:{sku} ({pallet}{hidden})')
    detail = dict(db.execute('SELECT pallet_id, detail FROM discrepancies'))
    return here, detail


def at(address, findings, here, coverage):
    loc = findings['locations'].get(address, {})
    slots = coverage['locations'].get(address, {}).get('slots', {})
    seen = '; '.join(
        f"{k}:{'C' if s['covered'] else '-'} seen {s['seen']} blocked {s['blocked']} "
        f"unchecked {s['unchecked']}" + (f" ({s['reason']})" if s['reason'] else '')
        for k, s in sorted(slots.items()))
    lines = [f"    {address}: {loc.get('status')}; ERP {loc.get('expected')}; counted "
             f"{loc.get('counted')}; unconfirmed {loc.get('unconfirmed')}",
             f"      truth: {', '.join(here.get(address, [])) or 'empty'}",
             f'      coverage: {seen}']
    for f in findings['findings']:
        if address in (f['address'], f.get('target')):
            c = f.get('count') or {}
            ev = c.get('evidence', c)
            lines.append(
                f"      finding: {f['kind']} {f['address']} {f['sku']} found {f['found_sku']} "
                f"target {f['target']} confidence {f['confidence']}"
                + (f"; count slot {c.get('slot')}, {ev.get('sightings')} sightings, closest "
                   f"{ev.get('closest_m')} m, {ev.get('reprojection_px')} px, centre "
                   f"{ev.get('centre')}" if c else ''))
    return lines


def explain(suite_dir, results_dir, scenarios_dir):
    summary = load(os.path.join(suite_dir, 'summary.json'))
    out = []
    for scenario, night in sorted(summary['per_night'].items()):
        score = load(os.path.join(suite_dir, f'{scenario}-score.json'))
        findings = load(os.path.join(suite_dir, f'{scenario}-findings.json'))
        coverage = load(os.path.join(results_dir, night['night'], 'coverage.json'))
        here, detail = truth(os.path.join(scenarios_dir, scenario))
        fps, fns = score['false_positives'], score['false_negatives']
        out.append(f"{scenario} ({night['night']}): {len(fps)} FP, {len(fns)} FN")
        for e in fps:
            out.append(f"  FP {e['kind']} {e['address']} {e['sku']} found {e['found_sku']} "
                       f"target {e['target']} confidence {e['confidence']}")
            for a in sorted({e['address'], e['target']} - {None}):
                out += at(a, findings, here, coverage)
        for e in fns:
            kind, address, sku = e['key'][:3]
            out.append(f"  FN {kind} {address} {sku}, pallet {e['pallet']} "
                       f"({detail.get(e['pallet'])}); covered {e['covered']}")
            stands = e['key'][3] if kind == 'misplaced' else None
            for a in sorted({address, stands} - {None}):
                out += at(a, findings, here, coverage)
    return '\n'.join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('suite', help="score_suite's output folder")
    parser.add_argument('--results', required=True, help='the folder of the night folders')
    parser.add_argument('--scenarios', required=True)
    args = parser.parse_args()
    print(explain(args.suite, args.results, args.scenarios))


if __name__ == '__main__':
    main()
