"""
Recompute this smoke run's coverage of the occluded bay as it came out before the dropout rule.

    scripts/shell.sh python3 results/phase4/smoke-s001-20261231-064343/without_dropout_rule.py

Before a40f7ef every scan took part in the line-of-sight check, also the 20 whose camera-side
LiDAR face was empty. Here every beam counts as the camera face, which turns the rule off
(each scan of this run has returns somewhere).
"""
import gzip
import json
import os
import sys

import yaml

from nightcount_mission import view

here = os.path.dirname(os.path.abspath(__file__))
with gzip.open(os.path.join(here, 'scans.jsonl.gz'), 'rt') as f:
    lines = f.read().splitlines()
header = json.loads(lines[0])['header']
records = [json.loads(line) for line in lines[1:]]
root = os.environ.get('NIGHTCOUNT_ROOT', os.getcwd())
with open(os.path.join(root, 'src/nightcount_sim/config/warehouse_layout.yaml')) as f:
    layout = yaml.safe_load(f)
for rule in ('with', 'without'):
    if rule == 'without':
        view.camera_face = lambda header: list(range(header['ranges']))
    locations, empty = view.coverage(records, header, layout)
    print(f'{rule} the dropout rule: {len(empty)} scans unchecked; D02-01 slot 3 (behind O2):',
          locations['D02-01']['slots'][3])
sys.exit(0)
