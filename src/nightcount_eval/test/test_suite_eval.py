"""Tests for pooling a suite: which night counts, and how scores add up."""
import json

from nightcount_eval.discrepancy_eval import prf
from nightcount_eval.suite_eval import nights, pool


def night(folder, completed, coverage=True):
    folder.mkdir(parents=True)
    (folder / 'survey.json').write_text(json.dumps({'completed': completed}))
    if coverage:
        (folder / 'coverage.json').write_text('{}')


def test_the_first_completed_night_of_each_scenario_counts(tmp_path):
    results, scenarios = tmp_path / 'results', tmp_path / 'scenarios'
    for name in ('s101', 's102'):
        (scenarios / name).mkdir(parents=True)
        (scenarios / name / 'truth.db').write_text('')
    night(results / 's101-20261231-090000', completed=False)        # failed: kept, not used
    night(results / 's101-20261231-100000', completed=True)
    night(results / 's101-20261231-110000', completed=True)         # never run again
    night(results / 's102-20261231-120000', completed=True, coverage=False)
    night(results / 'smoke-20261231-130000', completed=True)        # no such scenario
    chosen = nights(str(results), str(scenarios))
    assert chosen == {'s101': str(results / 's101-20261231-100000')}


def test_pooling_sums_the_counts_and_keeps_the_spread():
    def one(tp, fp, fn):
        kinds = {k: prf(0, 0, 0) for k in ('missing', 'extra', 'wrong_sku')}
        kinds['misplaced'] = prf(tp, fp, fn)
        return {'per_kind': kinds, 'overall': prf(tp, fp, fn),
                'recall_where_covered': {'found': tp, 'of': tp + fn},
                'located': {'located': tp, 'of': tp + fn}, 'traps': {'held': 2, 'sprung': 0},
                'low_confidence': {'findings': fp, 'tp': 0}}
    pooled = pool([one(8, 0, 0), one(6, 2, 2)])
    assert pooled['overall'] == prf(14, 2, 2) and pooled['per_kind']['misplaced'] == prf(14, 2, 2)
    assert pooled['spread_over_nights']['recall'] == [0.75, 1.0]
    assert pooled['traps'] == {'held': 4, 'sprung': 0}
    assert pooled['low_confidence'] == {'findings': 2, 'tp': 0}
