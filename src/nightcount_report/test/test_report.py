"""Tests for the night report, on a small made-up night (no simulation needed)."""
import json
import sqlite3

from nightcount_report import data, night_report, render, warehouse_map

COUNT = {'slot': 2, 'sightings': 9, 'closest_m': 1.3, 'crop': 'crops/1.0_cam_qr_S7.jpg'}
FINDINGS = [
    {'kind': 'wrong_sku', 'address': 'A01-01', 'sku': 'S1', 'found_sku': 'S7', 'target': None,
     'confidence': 1.0, 'low_confidence': False, 'count': COUNT},
    {'kind': 'missing', 'address': 'A02-01', 'sku': 'S2', 'found_sku': None, 'target': None,
     'confidence': 0.3, 'low_confidence': True},
    {'kind': 'misplaced', 'address': 'B01-02', 'sku': 'S3', 'found_sku': None,
     'target': 'B02-02', 'confidence': 1.0, 'low_confidence': False, 'count': COUNT},
]
LOCATIONS = {
    'A01-01': ('discrepancy', {'S1': 1}, {'S7': 1}, 0),
    'A02-01': ('discrepancy', {'S2': 2}, {'S2': 1}, 0),
    'B01-02': ('discrepancy', {'S3': 1}, {}, 0),
    'B02-02': ('match', {}, {'S3': 1}, 0),
    'B02-01': ('not_surveyed', {'S4': 2}, {'S4': 1}, 1),
}


def make_night(tmp_path):
    night = tmp_path / 'night'
    (night / 'perception' / 'crops').mkdir(parents=True)
    (night / 'perception' / 'crops' / '1.0_cam_qr_S7.jpg').write_bytes(b'\xff\xd8jpeg')
    locs = {a: {'status': s, 'expected': e, 'counted': c, 'unconfirmed': u}
            for a, (s, e, c, u) in LOCATIONS.items()}
    findings = {'findings': FINDINGS, 'locations': locs, 'unplaced': [],
                'git': {'commit': 'abcdef0123'},
                'parameters': {'max_distance_m': 2.5, 'confidence': {'LOW': 0.5}},
                'summary': {'counts': 3, 'unplaced_counts': 0, 'findings': 3, 'low_confidence': 1,
                            'by_kind': {'wrong_sku': 1, 'missing': 1, 'misplaced': 1},
                            'locations': {'discrepancy': 3, 'match': 1, 'not_surveyed': 1}}}
    slots = {a: {'slots': {'1': {'covered': True}, '2': {'covered': s != 'not_surveyed',
                                                         'reason': 'view blocked'}}}
             for a, (s, *_) in LOCATIONS.items()}
    coverage = {'locations': slots, 'summary': {'locations': 5, 'surveyed': 4, 'coverage': 0.8,
                                                'slots': 10, 'slots_covered': 9}}
    survey = {'started': '2026-12-31T11:50:00+03:00', 'finished': '2026-12-31T12:17:00+03:00',
              'completed': True}
    for name, content in (('findings.json', findings), ('coverage.json', coverage),
                          ('survey.json', survey)):
        (night / name).write_text(json.dumps(content))
    sighting = {'kind': 'aruco', 'value': '1', 'map': [0, 0, 0], 'distance': 1.1, 'score': 0.5,
                'crop': 'crops/2.0_cam_aruco_1.jpg'}
    far = dict(sighting, distance=4.0)
    (night / 'sightings.jsonl').write_text(json.dumps(sighting) + '\n' + json.dumps(far) + '\n')
    erp = tmp_path / 'erp.db'
    db = sqlite3.connect(erp)
    db.execute('CREATE TABLE locations (address TEXT, marker_id INTEGER)')
    db.executemany('INSERT INTO locations VALUES (?, ?)', [('A01-01', 0), ('A02-01', 1)])
    db.commit()
    return night, erp


def test_the_report_model_keeps_every_finding_and_the_coverage_gap(tmp_path):
    night, erp = make_night(tmp_path)
    r = data.night(str(night), str(night / 'findings.json'), str(erp))
    assert [x['address'] for x in r['rows']] == ['A01-01', 'B01-02', 'A02-01']  # low last
    assert r['rows'][1]['target_expected'] == 'empty' and r['rows'][1]['target_counted'] == \
        '1 x S3'
    assert r['not_surveyed'] == [{'address': 'B02-01', 'expected': '2 x S4',
                                  'counted': '1 x S4', 'unconfirmed': 1,
                                  'slots': {'2': 'view blocked'}}]
    # a shortage's photo is its location's label, from the sightings within reach only
    assert r['rows'][2]['evidence'] == {'crop': 'crops/2.0_cam_aruco_1.jpg',
                                        'what': 'label of A02-01, looked at',
                                        'sightings': 1, 'closest_m': 1.1}


def test_the_page_shows_each_section_and_embeds_its_pictures(tmp_path):
    night, erp = make_night(tmp_path)
    night_report.main([str(night), '--erp', str(erp)])
    page = (night / 'report.html').read_text()
    for text in ('Differences (2)', 'Low confidence: check before acting (1)',
                 'Not surveyed (1 locations)', 'S7 found where the ERP holds S1',
                 'found at <b>B02-02</b>', 'slot 2: view blocked', '80%', 'abcdef0'):
        assert text in page, text
    assert page.count('data:image/jpeg;base64,') == 2    # the label crop is not kept here
    assert 'photo not kept' in page and page.count('data:image/png;base64,') == 1


def test_the_map_is_a_png_and_the_page_survives_missing_crops(tmp_path):
    night, erp = make_night(tmp_path)
    r = data.night(str(night), str(night / 'findings.json'), str(erp))
    png = warehouse_map.draw(r['status'], r['rows'], aisles=(('A', 'B'),))
    assert png[:8] == b'\x89PNG\r\n\x1a\n'
    assert 'photo not kept' in render.html(r, png, crops_dir=None)
