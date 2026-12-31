"""
Of the pallets in slots this run reported `view blocked`, which did perception read anyway?

    scripts/shell.sh python3 results/phase4/s001-20261231-072209/blocked_slots_read.py

A pallet read in a slot the coverage report calls blocked shows the 2D line-of-sight check
being more careful than it needs to be (docs/04-mission.md §4.2). Reads come from
perception.json (2.5 m rule): every visible pallet not listed as missed was read and counted.
"""
import json
import os
import sqlite3

here = os.path.dirname(os.path.abspath(__file__))
root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
with open(os.path.join(here, 'coverage.json')) as f:
    coverage = json.load(f)
with open(os.path.join(here, 'perception.json')) as f:
    qr = next(iter(json.load(f)['passes'].values()))['qr']
truth = sqlite3.connect(os.path.join(root, 'generated/scenarios/s001/truth.db'))
blocked = {(a, int(k)) for a, loc in coverage['locations'].items()
           for k, s in loc['slots'].items() if s['reason'] == 'view blocked'}
print(f'slots reported view blocked: {len(blocked)}')
for pallet, address, slot, visible in truth.execute(
        'SELECT pallet_id, address, slot, visible FROM pallets ORDER BY address, slot'):
    if (address, slot) in blocked:
        state = ('hidden (behind an occluder in truth), not read' if not visible else
                 'missed' if pallet in qr['missed'] else 'read and counted')
        print(f'  {address} slot {slot}: {pallet}, {state}')
