"""
List the scans in which one slot was in view, and how coverage judged each.

    scripts/shell.sh python3 scripts/slot_views.py <scans.jsonl[.gz]> <address> <slot>

Uses nightcount_mission.view itself, one scan at a time, so the verdicts are the coverage
report's: seen, blocked or unchecked (empty camera-side LiDAR face). For each scan it prints
the robot's pose and its yaw rate since the previous scan.
"""
import math
import os
import sys

import yaml

from nightcount_mission import view

log, address, slot = sys.argv[1], sys.argv[2], int(sys.argv[3])
header, records = view.read_log(log)
root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
with open(os.path.join(root, 'src/nightcount_sim/config/warehouse_layout.yaml')) as f:
    place = [p for p in view.slots(yaml.safe_load(f)) if p[:2] == (address, slot)]
if not place:
    sys.exit(f'no slot {address}/{slot}')
counts = {'seen': 0, 'blocked': 0, 'unchecked': 0}
for prev, rec in zip([None] + records[:-1], records):
    seen, blocked, unchecked, _ = view.views([rec], header, place)
    verdict = ('seen' if seen[0] else 'blocked' if blocked[0] else
               'unchecked' if unchecked[0] else None)
    if verdict is None:
        continue
    counts[verdict] += 1
    rate = 0.0
    if prev is not None and rec['t'] > prev['t']:
        turn = rec['pose'][2] - prev['pose'][2]
        rate = abs(math.atan2(math.sin(turn), math.cos(turn))) / (rec['t'] - prev['t'])
    print(f"t {rec['t']:8.1f}  pose {rec['pose']}  yaw rate {rate:4.2f} rad/s  {verdict}")
print(f'{address} slot {slot}: in view in {sum(counts.values())} scans: {counts}')
