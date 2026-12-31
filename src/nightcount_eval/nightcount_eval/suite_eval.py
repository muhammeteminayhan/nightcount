"""
Score the Phase 5 suite: every night reconciled and scored, then pooled (docs/05-reconcile.md).

    ros2 run nightcount_eval score_suite results/phase5 --scenarios generated/scenarios \
        --out results/phase5/suite

A night folder is <scenario>-<YYYYmmdd-HHMMSS> for a scenario under --scenarios. The night
that counts for a scenario is the first, by time, whose survey completed and whose coverage was
written (section 1.2). Each is reconciled (nightcount_reconcile, frozen) and scored
(score_reconcile): <scenario>-findings.json and <scenario>-score.json in --out. Pooled over the
nights (section 1.4): summary.json, and the same as tables in summary.md. The two tradeoff
curves (section 1.5), everything else frozen: sweep_tolerance.json (dedup tolerance) and
sweep_confidence.json (a confidence threshold below which findings are dropped).
"""
import argparse
import json
import os
import re

from ament_index_python.packages import get_package_share_directory
from nightcount_reconcile import reconcile_night

from nightcount_eval.discrepancy_eval import answer_key, KINDS, prf, score

TOLERANCES = (0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2)
THRESHOLDS = tuple(round(0.05 * i, 2) for i in range(21))
FROZEN_TOLERANCE, MAX_DISTANCE = 0.3, 2.5


def load(path):
    with open(path) as f:
        return json.load(f)


def nights(results_dir, scenarios_dir):
    """Scenario -> the folder of its night that counts."""
    chosen = {}
    for name in sorted(os.listdir(results_dir)):   # by scenario, then by time
        match = re.fullmatch(r'(.+)-\d{8}-\d{6}', name)
        folder = os.path.join(results_dir, name)
        if not match or not os.path.exists(os.path.join(folder, 'coverage.json')) or \
                not os.path.exists(os.path.join(scenarios_dir, match.group(1), 'truth.db')):
            continue
        try:
            completed = load(os.path.join(folder, 'survey.json')).get('completed')
        except (OSError, ValueError):
            continue
        if completed:
            chosen.setdefault(match.group(1), folder)
    return chosen


def pool(scores):
    """Pool per-night scores: sums of TP, FP, FN, and the spread of the overall values."""
    total = lambda part, k: sum(s[part][k] for s in scores)   # noqa: E731
    per_kind = {k: prf(*(sum(s['per_kind'][k][x] for s in scores) for x in ('tp', 'fp', 'fn')))
                for k in KINDS}
    overall = prf(*(total('overall', x) for x in ('tp', 'fp', 'fn')))
    spread = {m: [min(v), max(v)] for m in ('precision', 'recall', 'f1')
              if (v := [s['overall'][m] for s in scores if s['overall'][m] is not None])}
    found, of = total('recall_where_covered', 'found'), total('recall_where_covered', 'of')
    return {'nights': len(scores), 'per_kind': per_kind, 'overall': overall,
            'spread_over_nights': spread,
            'recall_where_covered': {'found': found, 'of': of,
                                     'recall': round(found / of, 4) if of else None},
            'located': {k: total('located', k) for k in ('located', 'of')},
            'traps': {k: total('traps', k) for k in ('held', 'sprung')},
            'low_confidence': {k: total('low_confidence', k) for k in ('findings', 'tp')}}


def cell(value):
    return '-' if value is None else str(value)


def table(summary):
    """Return summary.json's numbers as markdown tables."""
    head = '| | TP | FP | FN | Precision | Recall | F1 |\n|---|---|---|---|---|---|---|'
    rows = [f"| {name} | " + ' | '.join(cell(m[k]) for k in (
        'tp', 'fp', 'fn', 'precision', 'recall', 'f1')) + ' |'
        for name, m in (*summary['per_kind'].items(), ('all', summary['overall']))]
    spread = ', '.join(f'{m} {lo} to {hi}' for m, (lo, hi) in
                       summary['spread_over_nights'].items())
    rc, loc, tr, lc = (summary[k] for k in ('recall_where_covered', 'located', 'traps',
                                            'low_confidence'))
    nights = ['| Scenario | Night | Coverage | Sim time [s] | Wall time [s] | RTF | TP | FP | FN '
              '| Traps sprung |', '|---|---|---|---|---|---|---|---|---|---|']
    nights += [f"| {s} | {n['night']} | {n['coverage']} | {n['sim_time_s']} | "
               f"{n['wall_time_s']} | {n['rtf']} | {n['overall']['tp']} | {n['overall']['fp']} "
               f"| {n['overall']['fn']} | {n['traps']['sprung']} |"
               for s, n in sorted(summary['per_night'].items())]
    return '\n'.join([
        f"# Discrepancies found, {summary['nights']} nights pooled",
        '', f"Made by score_suite from summary.json (dedup tolerance {summary['tolerance_m']} m,"
        f" sightings within {summary['max_distance_m']} m).", '', head, *rows, '',
        f'Spread over the nights: {spread}.', '',
        f"- Occluded traps: {tr['held']} held, {tr['sprung']} sprung.",
        f"- Recall over discrepancies whose locations were wholly covered: {rc['found']} of "
        f"{rc['of']} ({cell(rc['recall'])}).",
        f"- Discrepancies located (a finding names one of their addresses): {loc['located']} "
        f"of {loc['of']}.",
        f"- Low-confidence findings: {lc['findings']}, of which {lc['tp']} true.", '',
        *nights, ''])


class Suite:
    """The counted nights of a suite, reconciled at any tolerance and scored."""

    def __init__(self, results_dir, scenarios_dir, layout):
        self.nights, self.layout = nights(results_dir, scenarios_dir), layout
        self.keys = {s: answer_key(os.path.join(scenarios_dir, s)) for s in self.nights}
        self.erp = {s: os.path.join(scenarios_dir, s, 'erp.db') for s in self.nights}
        self.surveyed = {s: {a: loc['surveyed'] for a, loc in load(
            os.path.join(d, 'coverage.json'))['locations'].items()}
            for s, d in self.nights.items()}

    def reconcile(self, scenario, tolerance=FROZEN_TOLERANCE):
        return reconcile_night.run(self.nights[scenario], self.erp[scenario], self.layout,
                                   tolerance, MAX_DISTANCE)

    def score(self, scenario, findings, threshold=0.0):
        kept = [f for f in findings if f['confidence'] >= threshold]
        return score(kept, self.keys[scenario], self.surveyed[scenario])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('results', help='the folder of the night folders, results/phase5')
    parser.add_argument('--scenarios', required=True, help='generated/scenarios')
    parser.add_argument('--out', required=True)
    parser.add_argument('--layout', default=os.path.join(
        get_package_share_directory('nightcount_sim'), 'config', 'warehouse_layout.yaml'))
    args = parser.parse_args(argv)
    suite = Suite(args.results, args.scenarios, args.layout)
    os.makedirs(args.out, exist_ok=True)
    frozen, scores, per_night = {}, [], {}
    for scenario, folder in sorted(suite.nights.items()):
        frozen[scenario] = suite.reconcile(scenario)
        result = suite.score(scenario, frozen[scenario]['findings'])
        scores.append(result)
        for name, data in (('findings', frozen[scenario]), ('score', result)):
            with open(os.path.join(args.out, f'{scenario}-{name}.json'), 'w') as f:
                json.dump(data, f, indent=1)
        survey = load(os.path.join(folder, 'survey.json'))
        per_night[scenario] = {
            'night': os.path.relpath(folder, args.results), 'overall': result['overall'],
            'traps': {k: result['traps'][k] for k in ('held', 'sprung')},
            'coverage': load(os.path.join(folder, 'coverage.json'))['summary']['coverage'],
            'sim_time_s': survey['sim_time_s'], 'wall_time_s': survey['wall_time_s'],
            'rtf': survey['rtf'], 'git': frozen[scenario]['git']}
        o = result['overall']
        print(f"{scenario}: TP {o['tp']} FP {o['fp']} FN {o['fn']}, traps sprung "
              f"{result['traps']['sprung']}, coverage {per_night[scenario]['coverage']}")
    summary = dict(pool(scores), per_night=per_night, tolerance_m=FROZEN_TOLERANCE,
                   max_distance_m=MAX_DISTANCE)
    sweep_t = {str(t): pool([suite.score(s, suite.reconcile(s, t)['findings'])
                             for s in sorted(suite.nights)]) for t in TOLERANCES}
    sweep_c = {str(t): pool([suite.score(s, frozen[s]['findings'], t)
                             for s in sorted(suite.nights)]) for t in THRESHOLDS}
    for name, data in (('summary.json', summary), ('sweep_tolerance.json', sweep_t),
                       ('sweep_confidence.json', sweep_c)):
        with open(os.path.join(args.out, name), 'w') as f:
            json.dump(data, f, indent=1)
    with open(os.path.join(args.out, 'summary.md'), 'w') as f:
        f.write(table(summary))
    o = summary['overall']
    print(f"suite: {summary['nights']} nights; TP {o['tp']} FP {o['fp']} FN {o['fn']}; "
          f"precision {o['precision']}, recall {o['recall']}, F1 {o['f1']}")
    return 0
