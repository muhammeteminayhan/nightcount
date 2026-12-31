"""Tests for the location-by-location reconciliation: presence needs a count, absence coverage."""
from nightcount_reconcile.diff import Count, diff_location, Finding, pair_misplaced, reconcile

ALL = {1: True, 2: True, 3: True}


def kinds(findings):
    return sorted((f.kind, f.address, f.sku, f.found_sku, f.target) for f in findings)


def test_what_the_erp_lists_counted_in_covered_slots_is_a_match():
    counts = [Count('S1', 'A01-01', 1), Count('S1', 'A01-01', 2)]
    assert diff_location('A01-01', {'S1': 2}, counts, ALL, 3) == ([], 0)


def test_a_shortage_is_claimed_only_where_coverage_rules_the_pallet_out():
    counts = [Count('S1', 'A01-01', 1)]
    found, unconfirmed = diff_location('A01-01', {'S1': 2}, counts, ALL, 3)
    assert kinds(found) == [('missing', 'A01-01', 'S1', None, None)] and unconfirmed == 0
    hidden = {1: True, 2: True, 3: False}   # the missing pallet could stand in slot 3
    assert diff_location('A01-01', {'S1': 2}, counts, hidden, 3) == ([], 1)


def test_an_occluded_pallet_is_not_claimed_missing():
    behind = {1: False, 2: True, 3: True}   # an occluder hides slot 1, where the pallet is
    assert diff_location('B01-01', {'S3': 1}, [], behind, 3) == ([], 1)


def test_a_counted_pallet_is_there_whatever_the_coverage():
    counts = [Count('S9', 'C02-03', 2)]
    found, _ = diff_location('C02-03', {}, counts, {1: False, 2: False, 3: False}, 3)
    assert kinds(found) == [('extra', 'C02-03', 'S9', None, None)]


def test_a_shortage_and_a_surplus_in_one_location_are_a_wrong_sku():
    counts = [Count('S1', 'A05-01', 1), Count('S7', 'A05-01', 2)]
    found, _ = diff_location('A05-01', {'S1': 2}, counts, ALL, 3, absent_confidence=0.8)
    assert kinds(found) == [('wrong_sku', 'A05-01', 'S1', 'S7', None)]
    assert found[0].confidence == 0.8 and found[0].count == counts[1]


def test_the_surplus_of_a_split_pallet_is_its_doubtful_count():
    sure, doubtful = Count('S1', 'A01-01', 1, 0.9), Count('S1', 'A01-01', 1, 0.2)
    found, _ = diff_location('A01-01', {'S1': 1}, [sure, doubtful], ALL, 3)
    assert kinds(found) == [('extra', 'A01-01', 'S1', None, None)]
    assert found[0].count is doubtful and found[0].confidence == 0.2


def test_a_missing_and_an_extra_of_one_sku_pair_as_misplaced_nearest_first():
    centres = {'F03-02': (0, 0, 0), 'D04-03': (5, 0, 0), 'A01-01': (9, 0, 0)}
    findings = [Finding('missing', 'F03-02', 'S3', 0.9),
                Finding('extra', 'A01-01', 'S3', 0.7), Finding('extra', 'D04-03', 'S3', 0.6)]
    paired = pair_misplaced(findings, centres)
    assert kinds(paired) == [('extra', 'A01-01', 'S3', None, None),
                             ('misplaced', 'F03-02', 'S3', None, 'D04-03')]
    assert [f.confidence for f in paired if f.kind == 'misplaced'] == [0.6]


def test_reconcile_gives_every_location_a_status():
    expected = {'A01-01': {'S1': 1}, 'A01-02': {'S2': 1}}
    counts = [Count('S1', 'A01-01', 2), Count('S5', None, None)]   # one outside every location
    coverage = {'A01-01': (True, ALL), 'A01-02': (True, ALL),
                'A01-03': (False, {1: True, 2: True, 3: False})}
    centres = {a: (i, 0, 0) for i, a in enumerate(coverage)}
    findings, locations = reconcile(expected, counts, coverage, 3, centres, {})
    assert kinds(findings) == [('missing', 'A01-02', 'S2', None, None)]
    assert {a: v['status'] for a, v in locations.items()} == {
        'A01-01': 'match', 'A01-02': 'discrepancy', 'A01-03': 'not_surveyed'}
