"""
Compare a Phase 4 gate run's coverage with the expectation written before the runs.

    python3 scripts/phase4_expected.py results/phase4/<run>/coverage.json s001|s001_blocked

The expected locations not surveyed are those of docs/04-mission.md §6, committed in e574f36
before any gate run: the bays behind the occluders in both scenarios, and bay 3 of racks C and
D, behind the forklift, in s001_blocked. Prints both sets and their differences; exits 1 if
they differ.
"""
import json
import sys

OCCLUDED = {f'{bay}-{level:02d}' for bay in ('B01', 'D02') for level in (1, 2, 3)}
BLOCKED = {f'{bay}-{level:02d}' for bay in ('C03', 'D03') for level in (1, 2, 3)}
EXPECTED = {'s001': OCCLUDED, 's001_blocked': OCCLUDED | BLOCKED}

with open(sys.argv[1]) as f:
    report = json.load(f)
expected = EXPECTED[sys.argv[2]]
summary = report['summary']
found = {n['address']: n['slots'] for n in summary['not_surveyed']}
print(f"surveyed {summary['surveyed']}/{summary['locations']}; expected "
      f"{summary['locations'] - len(expected)}/{summary['locations']}")
for address in sorted(set(found) | expected):
    mark = ('as expected' if address in expected and address in found else
            'NOT EXPECTED' if address in found else 'EXPECTED BUT SURVEYED')
    print(f'  {address}: {found.get(address, "surveyed")}  {mark}')
print('scans unchecked (LiDAR face empty):', sum(s[2] for s in report['scans_unchecked']),
      'in', len(report['scans_unchecked']), 'stretches')
sys.exit(0 if set(found) == expected else 1)
