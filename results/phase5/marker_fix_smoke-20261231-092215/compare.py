"""
Reads from behind a marker plate, before and after the plates got a blank back, on one route.

    python3 results/phase5/marker_fix_smoke-20261231-092215/compare.py

After: this smoke run, aisle1_east of s001 with the fixed plates. Before: Phase 4's gate run 1
(results/phase4/s001-20261231-072209), up to the moment it first reached the east end of aisle
1, which is the same route: from the dock to aisle 1 and along it to the east. Both use s001's
truth.db, whose marker poses the fix left unchanged (generated/scenarios/s001).
"""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.normpath(os.path.join(here, '..', '..', '..'))
sys.path.insert(0, os.path.join(root, 'scripts'))
from marker_back_reads import count, plates, read, report  # noqa: E402

truth = plates(os.path.join(root, 'generated', 'scenarios', 's001'))
run1 = os.path.join(root, 'results', 'phase4', 's001-20261231-072209')
scans = read(os.path.join(run1, 'scans.jsonl.gz'))[1:]
east_end = next(r['t'] for r in scans if r['pose'][0] > 16.3 and r['pose'][1] < -4.0)
print(f'before the fix: Phase 4 run 1 up to t {east_end} s (east end of aisle 1 first reached)')
print(report(*count(read(os.path.join(run1, 'sightings.jsonl.gz')), scans, truth, east_end)))
print('after the fix: this smoke run, aisle1_east')
print(report(*count(read(os.path.join(here, 'sightings.jsonl.gz')),
                    read(os.path.join(here, 'scans.jsonl.gz'))[1:], truth)))
