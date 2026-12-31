"""Tests for scoring findings against the answer key (docs/05-reconcile.md section 1.4)."""
import sqlite3

from nightcount_eval.discrepancy_eval import answer_key, score

KEY = [
    {'kind': 'missing', 'pallet': 'P1', 'key': ('missing', 'C04-03', 'S11'),
     'addresses': ['C04-03']},
    {'kind': 'wrong_sku', 'pallet': 'P2', 'key': ('wrong_sku', 'A05-01', 'S36', 'S17'),
     'addresses': ['A05-01']},
    {'kind': 'misplaced', 'pallet': 'P3', 'key': ('misplaced', 'F03-02', 'S3', 'D04-03'),
     'addresses': ['D04-03', 'F03-02']},
    {'kind': 'occluded', 'pallet': 'P4', 'key': ('occluded', 'B01-01', 'S3'),
     'addresses': ['B01-01']},
]
ALL_SURVEYED = {a: True for a in ('C04-03', 'A05-01', 'F03-02', 'D04-03', 'B01-01')}


def finding(kind, address, sku, found_sku=None, target=None, confidence=1.0):
    return {'kind': kind, 'address': address, 'sku': sku, 'found_sku': found_sku,
            'target': target, 'confidence': confidence, 'low_confidence': confidence < 0.5}


def test_every_discrepancy_found_and_nothing_else():
    findings = [finding('missing', 'C04-03', 'S11'), finding('wrong_sku', 'A05-01', 'S36', 'S17'),
                finding('misplaced', 'F03-02', 'S3', target='D04-03')]
    result = score(findings, KEY, ALL_SURVEYED)
    assert result['overall'] == {'tp': 3, 'fp': 0, 'fn': 0, 'precision': 1.0, 'recall': 1.0,
                                 'f1': 1.0}
    assert result['traps']['held'] == 1 and result['located'] == {'located': 3, 'of': 3}


def test_a_moved_pallet_reported_as_missing_and_extra_is_two_fps_and_one_fn():
    findings = [finding('missing', 'C04-03', 'S11'), finding('wrong_sku', 'A05-01', 'S36', 'S17'),
                finding('missing', 'F03-02', 'S3'), finding('extra', 'D04-03', 'S3')]
    result = score(findings, KEY, ALL_SURVEYED)
    assert result['per_kind']['misplaced'] == {'tp': 0, 'fp': 0, 'fn': 1, 'precision': None,
                                               'recall': 0.0, 'f1': 0.0}
    assert result['per_kind']['missing']['fp'] == 1 and result['per_kind']['extra']['fp'] == 1
    assert result['located']['located'] == 3   # the worker is still sent to both places


def test_claiming_the_hidden_pallet_missing_springs_the_trap():
    findings = [finding('missing', 'B01-01', 'S3', confidence=0.3)]
    result = score(findings, KEY, ALL_SURVEYED)
    assert result['traps']['sprung'] == 1 and result['overall']['fp'] == 1
    assert result['low_confidence'] == {'findings': 1, 'tp': 0}


def test_recall_where_covered_leaves_out_what_was_not_looked_at():
    surveyed = dict(ALL_SURVEYED, **{'C04-03': False})
    result = score([finding('wrong_sku', 'A05-01', 'S36', 'S17')], KEY, surveyed)
    assert result['overall']['recall'] == round(1 / 3, 4)
    assert result['recall_where_covered'] == {'found': 1, 'of': 2, 'recall': 0.5}
    assert [d['covered'] for d in result['false_negatives']] == [False, True]


def test_the_answer_key_reads_a_missing_pallet_that_is_not_in_the_world(tmp_path):
    db = sqlite3.connect(tmp_path / 'truth.db')
    db.executescript("""
        CREATE TABLE pallets (pallet_id TEXT, address TEXT, sku TEXT);
        CREATE TABLE discrepancies (id INTEGER, kind TEXT, address TEXT, sku TEXT,
                                    pallet_id TEXT);
        INSERT INTO pallets VALUES ('P2', 'D04-03', 'S3');
        INSERT INTO discrepancies VALUES (1, 'missing', 'C04-03', 'S11', 'P1'),
                                         (2, 'misplaced', 'F03-02', 'S3', 'P2');""")
    db.commit()
    assert [(d['key'], d['addresses']) for d in answer_key(tmp_path)] == [
        (('missing', 'C04-03', 'S11'), ['C04-03']),
        (('misplaced', 'F03-02', 'S3', 'D04-03'), ['D04-03', 'F03-02'])]


def test_a_finding_matches_one_discrepancy_only():
    findings = [finding('missing', 'C04-03', 'S11'), finding('missing', 'C04-03', 'S11')]
    result = score(findings, KEY, ALL_SURVEYED)
    assert result['per_kind']['missing'] == {'tp': 1, 'fp': 1, 'fn': 0, 'precision': 0.5,
                                             'recall': 1.0, 'f1': round(2 / 3, 4)}
