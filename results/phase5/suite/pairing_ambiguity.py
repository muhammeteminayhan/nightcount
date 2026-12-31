"""
Post-hoc: were the wrong `misplaced` findings the ones whose SKU had more than one candidate?

    python3 results/phase5/suite/pairing_ambiguity.py results/phase5/suite

Written after the suite was scored, to explain its errors; not part of the frozen
reconciliation or of the experiment written before the suite (docs/05-reconcile.md section 1).
For each `misplaced` finding: how many shortages of its SKU the night's findings hold (its own
source, other `missing`, other `misplaced`) and how many surpluses (its own target, other
`extra`, other `misplaced`). More than one of either means the pairing had a choice to make.
"""
from collections import Counter
import json
import os
import sys

suite = sys.argv[1]
with open(os.path.join(suite, 'summary.json')) as f:
    nights = sorted(json.load(f)['per_night'])
rows = []
for night in nights:
    with open(os.path.join(suite, f'{night}-findings.json')) as f:
        findings = json.load(f)['findings']
    with open(os.path.join(suite, f'{night}-score.json')) as f:
        wrong = {(e['address'], e['sku'], e['target']) for e in json.load(f)['false_positives']
                 if e['kind'] == 'misplaced'}
    short = Counter(f['sku'] for f in findings if f['kind'] in ('missing', 'misplaced'))
    surplus = Counter(f['sku'] for f in findings if f['kind'] in ('extra', 'misplaced'))
    for f in findings:
        if f['kind'] == 'misplaced':
            choice = short[f['sku']] > 1 or surplus[f['sku']] > 1
            rows.append((night, f, short[f['sku']], surplus[f['sku']], choice,
                         (f['address'], f['sku'], f['target']) in wrong))
for night, f, n_short, n_surplus, choice, is_wrong in rows:
    print(f"{night} misplaced {f['address']} -> {f['target']} {f['sku']}: {n_short} shortages, "
          f"{n_surplus} surpluses of the SKU; {'a choice' if choice else 'no choice'}; "
          f"{'wrong' if is_wrong else 'right'}")
print(f'{len(rows)} misplaced findings; {sum(r[4] for r in rows)} had a choice; '
      f'{sum(r[5] for r in rows)} wrong; {sum(r[4] and r[5] for r in rows)} wrong with a choice; '
      f'{sum(r[5] and not r[4] for r in rows)} wrong without one')
