"""
The suite's figures that docs/05-reconcile.md quotes and that no single file holds: totals and
ranges over the ten nights, from score_suite's summary.json, the perception diagnostics, and
the nights' own survey.json and run.txt.

    python3 results/phase5/suite/numbers.py results/phase5/suite results/phase5
"""
import json
import os
import re
import sys

suite, results = sys.argv[1], sys.argv[2]
with open(os.path.join(suite, 'summary.json')) as f:
    summary = json.load(f)
nights = summary['per_night']


def span(values):
    return f'{min(values)} to {max(values)}'


print(f"nights: {len(nights)}: {', '.join(n['night'] for _, n in sorted(nights.items()))}")
print(f"coverage: {span([n['coverage'] for n in nights.values()])}")
print(f"tour sim time [s]: {span([n['sim_time_s'] for n in nights.values()])}")
print(f"tour wall time [s]: {span([n['wall_time_s'] for n in nights.values()])}")
print(f"RTF: {span([n['rtf'] for n in nights.values()])}")
surveys = {s: json.load(open(os.path.join(results, n['night'], 'survey.json')))
           for s, n in nights.items()}
print('goals reached per night: ' + span(
    [sum(g['outcome'] == 'reached' for g in v['goals']) for v in surveys.values()])
    + f" of {span([len(v['goals']) for v in surveys.values()])}")
print(f"scans logged: {span([v['scans_logged'] for v in surveys.values()])}; "
      f"dropped: {span([v['scans_dropped'] for v in surveys.values()])}")
print(f"lost goal responses: {sum(v['lost_goal_responses'] for v in surveys.values())}")
pl1, foreign = [], []
for n in nights.values():
    with open(os.path.join(results, n['night'], 'run.txt')) as f:
        text = f.read()
    pl1 += [int(w) for w in re.findall(r'(?:start|end): PL1 (\d+) W', text)]
    foreign += [int(c) for c in re.findall(r'foreign Gazebo samples during the run: (\d+)', text)]
print(f"PL1 at night start and end [W]: {span(pl1)}; foreign Gazebo samples: {sum(foreign)}")
qr, aruco = [], []
for s in sorted(nights):
    with open(os.path.join(suite, f'{s}-perception.json')) as f:
        night = json.load(f)['passes'][s]
    qr.append(night['qr'])
    aruco.append(night['aruco'])
total = {k: sum(q[k] for q in qr) for k in ('visible', 'hidden', 'counted', 'matched')}
print(f"pallets (perception diagnostic, all nights): {total['visible']} visible, "
      f"{total['matched']} counted right of {total['counted']} counted; "
      f"{total['hidden']} hidden; per night recall {span([q['recall'] for q in qr])}, "
      f"precision {span([q['precision'] for q in qr])}")
print(f"markers per night: read {span([a['matched'] for a in aruco])} of 90, "
      f"counts {span([a['counted'] for a in aruco])}, precision "
      f"{span([a['precision'] for a in aruco])}")
statuses = {}
for s in sorted(nights):
    with open(os.path.join(suite, f'{s}-findings.json')) as f:
        for loc in json.load(f)['locations'].values():
            statuses[loc['status']] = statuses.get(loc['status'], 0) + 1
print(f'location statuses over the nights: {dict(sorted(statuses.items()))}')
