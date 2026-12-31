"""
Reconcile what was counted against what the ERP lists, location by location (Phase 5).

Presence needs one count; absence needs coverage (docs/05-reconcile.md section 1.3):
- a counted pallet is there, whether its slot was covered or not;
- a shortage of a SKU at a location is claimed only for the units that the location's
  uncovered slots without a count could not hold; what they could hold stays unconfirmed.
Within a location, a claimed shortage and a surplus pair up as wrong_sku; what is left is
missing or extra. Across locations, a missing and an extra of one SKU pair up as misplaced,
nearest first: a QR label holds only its SKU, so a pallet that moved and a real missing beside
a real extra of the same SKU look the same.
"""
from collections import Counter
from dataclasses import dataclass, field
import math

KINDS = ('missing', 'extra', 'wrong_sku', 'misplaced')


@dataclass(frozen=True)
class Count:
    """One counted pallet: a dedup cluster of QR sightings, placed in a location by volume."""

    sku: str
    address: str
    slot: int
    confidence: float = 1.0                     # that a pallet of this SKU stands there
    evidence: dict = field(default_factory=dict, compare=False, hash=False)


@dataclass
class Finding:
    """One difference between the ERP and what the robot found."""

    kind: str
    address: str            # the location the ERP is wrong about (misplaced: its address)
    sku: str                # the SKU the ERP lists there (extra: the SKU found)
    confidence: float
    found_sku: str = None   # wrong_sku: the SKU found instead
    target: str = None      # misplaced: the location it was found in
    count: Count = None     # the count behind what was found (extra, wrong_sku, misplaced)


def diff_location(address, expected, counts, covered, slots, absent_confidence=1.0):
    """
    Return (findings, unconfirmed) for one location.

    expected: SKU -> quantity the ERP lists; counts: the Counts placed in this location;
    covered: slot -> True when coverage saw the slot; absent_confidence: how sure the robot is
    that it would have counted a pallet standing in a covered slot of this location.
    unconfirmed: units the ERP lists that were neither counted nor claimed missing.
    """
    counted = Counter(c.sku for c in counts)
    holding = {c.slot for c in counts}
    room = sum(1 for s in range(1, slots + 1) if not covered.get(s, False) and s not in holding)
    short, unconfirmed = [], 0
    for sku in sorted(expected):
        gap = max(0, expected[sku] - counted[sku])
        held = min(gap, room)
        room, unconfirmed = room - held, unconfirmed + held
        short += [sku] * (gap - held)
    surplus = []
    for sku in sorted(counted):
        mine = sorted((c for c in counts if c.sku == sku), key=lambda c: (c.confidence, c.slot))
        surplus += mine[:max(0, counted[sku] - expected.get(sku, 0))]   # the doubtful ones
    findings = []
    for sku, count in zip(short, surplus):
        findings.append(Finding('wrong_sku', address, sku,
                                min(absent_confidence, count.confidence),
                                found_sku=count.sku, count=count))
    for sku in short[len(surplus):]:
        findings.append(Finding('missing', address, sku, absent_confidence))
    for count in surplus[len(short):]:
        findings.append(Finding('extra', address, count.sku, count.confidence, count=count))
    return findings, unconfirmed


def pair_misplaced(findings, centres):
    """Pair a missing and an extra of one SKU in two locations as misplaced, nearest first."""
    missing = [f for f in findings if f.kind == 'missing']
    extra = [f for f in findings if f.kind == 'extra']
    pairs = sorted((math.dist(centres[m.address], centres[e.address]), m.address, e.address, i, j)
                   for i, m in enumerate(missing) for j, e in enumerate(extra) if m.sku == e.sku)
    used_m, used_e, moved = set(), set(), []
    for _, _, _, i, j in pairs:
        if i not in used_m and j not in used_e:
            used_m.add(i)
            used_e.add(j)
            m, e = missing[i], extra[j]
            moved.append(Finding('misplaced', m.address, m.sku,
                                 min(m.confidence, e.confidence), target=e.address,
                                 count=e.count))
    rest = [f for f in findings if f.kind not in ('missing', 'extra')]
    rest += [f for i, f in enumerate(missing) if i not in used_m]
    rest += [f for j, f in enumerate(extra) if j not in used_e]
    return sorted(rest + moved, key=lambda f: (f.address, f.kind, f.sku, f.target or ''))


def reconcile(expected, counts, coverage, slots, centres, absent_confidence):
    """
    Return (findings, locations) for a whole warehouse.

    expected: address -> {SKU: quantity}; counts: Counts (address None: outside every
    location, left out); coverage: address -> (surveyed, {slot: covered}); centres: address ->
    centre (x, y, z); absent_confidence: address -> value. locations: address -> status
    (match, discrepancy, not_surveyed), what the ERP lists, what was counted, unconfirmed units.
    """
    by_address = {}
    for c in counts:
        if c.address is not None:
            by_address.setdefault(c.address, []).append(c)
    findings, locations = [], {}
    for address in sorted(coverage):
        surveyed, covered = coverage[address]
        mine = by_address.get(address, [])
        found, unconfirmed = diff_location(address, expected.get(address, {}), mine, covered,
                                           slots, absent_confidence.get(address, 1.0))
        findings += found
        locations[address] = {
            'status': 'not_surveyed' if not surveyed else 'discrepancy' if found else 'match',
            'expected': dict(sorted(expected.get(address, {}).items())),
            'counted': dict(sorted(Counter(c.sku for c in mine).items())),
            'unconfirmed': unconfirmed}
    return pair_misplaced(findings, centres), locations
