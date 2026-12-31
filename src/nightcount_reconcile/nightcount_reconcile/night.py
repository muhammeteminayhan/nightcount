"""
A night's records as the reconciliation's inputs: counts, coverage, the ERP's stock.

Reads only what the robot recorded (label_detector's sightings, coverage_report's coverage.json)
and the ERP (erp.db), with the layout for the locations' geometry. Never the truth.
"""
import gzip
import json
import math
import sqlite3
import statistics

from nightcount_perception.dedup import cluster
from nightcount_perception.locations import by_volume

from nightcount_reconcile.confidence import absent, present
from nightcount_reconcile.diff import Count


def read_jsonl(path):
    with (gzip.open if path.endswith('.gz') else open)(path, 'rt') as f:
        return [json.loads(line) for line in f if line.strip()]


def evidence(members):
    """Return what a count rests on: its sightings, closest distance, corner fit, score."""
    best = max(members, key=lambda m: m['score'])
    return {'sightings': len(members),
            'closest_m': round(min(m['distance'] for m in members), 3),
            'reprojection_px': round(statistics.median(m['reprojection_px'] for m in members), 3),
            'score': round(best['score'], 3), 'crop': best.get('crop')}


def counts(sightings, locs, tolerance, max_distance):
    """Count the QR sightings within max_distance, each count placed in a location by volume."""
    near = [s for s in sightings if s['kind'] == 'qr' and s.get('map') is not None
            and s['distance'] <= max_distance]
    found = []
    for c in cluster(near, tolerance):
        place = by_volume(c.centre, locs)
        facts = dict(evidence(c.members), centre=[round(v, 3) for v in c.centre])
        found.append(Count(c.value, place and place[0], place and place[1],
                           present(facts), facts))
    return sorted(found, key=lambda c: (c.address or '~', c.slot or 0, c.sku))


def coverage(report):
    """Return address -> (surveyed, {slot: covered}) and address -> confidence of an absence."""
    cover, confidence = {}, {}
    for address, loc in report['locations'].items():
        slots = {int(k): s['covered'] for k, s in loc['slots'].items()}
        cover[address] = (loc['surveyed'], slots)
        seen = [s['seen'] for s in loc['slots'].values() if s['covered']]
        confidence[address] = absent(min(seen)) if seen else 0.0
    return cover, confidence


def expected(erp_path):
    """Return address -> {SKU: quantity}, as the ERP lists it."""
    db = sqlite3.connect(erp_path)
    stock = {}
    for address, sku, quantity in db.execute('SELECT address, sku, quantity FROM stock'):
        stock.setdefault(address, {})[sku] = quantity
    return stock


def centres(locs):
    return {loc.address: tuple((lo + (hi if math.isfinite(hi) else lo)) / 2
                               for lo, hi in (loc.x, loc.y, loc.z)) for loc in locs}
