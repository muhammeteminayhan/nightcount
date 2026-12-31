"""
Gather what a night's report shows, from the files a night and its reconciliation write.

Inputs: the night folder (survey.json, coverage.json, sightings.jsonl[.gz]), the
reconciliation's findings.json, and the ERP (erp.db), whose locations table maps each address
label (ArUco marker id) to its address. Never the truth.
"""
import gzip
import json
import os
import sqlite3

KINDS = {'missing': 'Missing', 'extra': 'Not in the ERP', 'wrong_sku': 'Wrong SKU',
         'misplaced': 'Misplaced'}


def load_json(path):
    with open(path) as f:
        return json.load(f)


def read_jsonl(path):
    if not os.path.exists(path) and os.path.exists(path + '.gz'):
        path += '.gz'
    with (gzip.open if path.endswith('.gz') else open)(path, 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]


def marker_addresses(erp_path):
    """Return marker id (as the detector writes it) -> address, from the ERP's locations."""
    db = sqlite3.connect(erp_path)
    return {str(m): a for a, m in db.execute('SELECT address, marker_id FROM locations')}


def label_views(sightings, addresses, max_distance):
    """Return address -> its label's best view: {'crop', 'sightings', 'closest_m'}."""
    views = {}
    for s in sightings:
        address = addresses.get(s['value']) if s['kind'] == 'aruco' else None
        if address is None or s.get('map') is None or s['distance'] > max_distance:
            continue
        v = views.setdefault(address, {'sightings': 0, 'score': -1.0})
        v['sightings'] += 1
        v['closest_m'] = round(min(v.get('closest_m', s['distance']), s['distance']), 2)
        if s['score'] > v['score']:
            v['score'], v['crop'] = s['score'], s.get('crop')
    return views


def evidence(finding, views):
    """Return the photo behind a finding: the count it rests on, or the location's label."""
    count = finding.get('count')
    if count:
        where = finding.get('target') or finding['address']
        return {'crop': count.get('crop'), 'what': f"pallet label, {where} slot {count['slot']}",
                'sightings': count['sightings'], 'closest_m': count['closest_m']}
    view = views.get(finding['address'])
    if view:
        return {'crop': view.get('crop'), 'what': f"label of {finding['address']}, looked at",
                'sightings': view['sightings'], 'closest_m': view['closest_m']}
    return None


def stock_text(stock):
    return ', '.join(f'{n} x {sku}' for sku, n in sorted(stock.items())) or 'empty'


def night(night_dir, findings_path, erp_path):
    """Return the report's content for one night as a dict."""
    findings = load_json(findings_path)
    coverage = load_json(os.path.join(night_dir, 'coverage.json'))
    survey = load_json(os.path.join(night_dir, 'survey.json'))
    max_distance = findings['parameters']['max_distance_m']
    views = label_views(read_jsonl(os.path.join(night_dir, 'sightings.jsonl')),
                        marker_addresses(erp_path), max_distance)
    locations = findings['locations']
    rows = []
    for f in findings['findings']:
        loc = locations[f['address']]
        row = dict(f, kind_text=KINDS[f['kind']], expected=stock_text(loc['expected']),
                   counted=stock_text(loc['counted']), evidence=evidence(f, views))
        if f.get('target'):
            target = locations[f['target']]
            row.update(target_expected=stock_text(target['expected']),
                       target_counted=stock_text(target['counted']))
        rows.append(row)
    rows.sort(key=lambda r: (r['low_confidence'], r['address'], r['sku']))
    not_surveyed = []
    for address, loc in sorted(locations.items()):
        if loc['status'] != 'not_surveyed':
            continue
        slots = coverage['locations'][address]['slots']
        not_surveyed.append({
            'address': address, 'expected': stock_text(loc['expected']),
            'counted': stock_text(loc['counted']), 'unconfirmed': loc['unconfirmed'],
            'slots': {k: s['reason'] for k, s in sorted(slots.items()) if not s['covered']}})
    s, c = findings['summary'], coverage['summary']
    return {
        'night': os.path.basename(os.path.normpath(night_dir)),
        'started': survey.get('started'), 'finished': survey.get('finished'),
        'completed': survey.get('completed'), 'git': findings.get('git'),
        'summary': {'locations': c['locations'], 'surveyed': c['surveyed'],
                    'coverage': c['coverage'], 'slots': c['slots'],
                    'slots_covered': c['slots_covered'], 'pallets_counted': s['counts'],
                    'unplaced_counts': s['unplaced_counts'], 'findings': s['findings'],
                    'by_kind': s['by_kind'], 'low_confidence': s['low_confidence'],
                    'statuses': s['locations']},
        'status': {a: loc['status'] for a, loc in locations.items()},
        'rows': rows, 'not_surveyed': not_surveyed, 'unplaced': findings['unplaced'],
        'parameters': findings['parameters']}
