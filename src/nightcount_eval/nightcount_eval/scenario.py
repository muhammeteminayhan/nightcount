"""
Inventory of a scenario: what the ERP believes, what the world holds, and how they differ.

A scenario file (scenarios/*.yaml) gives a seed, the SKU catalog size, how full the ERP says
the warehouse is, and how many discrepancies of each kind to inject. Everything follows from
the seed: the same file always gives the same ERP stock, the same pallets in the world and the
same answer key.

Terms. A location is one level of one bay of one rack, addressed like A03-02 (rack A, bay 3,
level 2; level 1 is the floor). It has slots for `slots` pallets, numbered from west to east.
The ERP knows quantities per location and SKU, not slots. One pallet is one unit.
"""
from collections import Counter
from dataclasses import dataclass, field
import random

KINDS = ('missing', 'extra', 'wrong_sku', 'misplaced', 'occluded')


@dataclass(frozen=True)
class Location:
    """One level of one bay, and the id of the ArUco marker that labels it."""

    address: str
    rack: str
    bay: int
    level: int
    marker_id: int


@dataclass(frozen=True)
class Pallet:
    """One pallet in the world: one unit of one SKU in one slot of a location."""

    pallet_id: str
    address: str
    slot: int
    sku: str


@dataclass(frozen=True)
class Discrepancy:
    """One injected difference between the ERP and the world: an entry of the answer key."""

    kind: str
    address: str     # the location the ERP is wrong about (misplaced: where the ERP has it)
    sku: str         # the SKU the ERP lists there (extra: the SKU that stands there)
    pallet_id: str   # joins truth.db's pallets: where it stands, what it holds, if it is seen
    detail: str      # what differs, in words


@dataclass
class Inventory:
    """A scenario's ERP stock, its pallets in the world and the differences between them."""

    locations: list
    erp: dict                    # (address, sku) -> quantity
    pallets: list                # Pallet, as they stand in the world
    discrepancies: list          # Discrepancy, the answer key
    hidden: list = field(default_factory=list)  # (address, slot) behind an occluder
    catalog: list = field(default_factory=list)  # every SKU of the scenario


def address(rack, bay, level):
    """Return a location's address, such as A03-02."""
    return f'{rack}{bay:02d}-{level:02d}'


def locations(layout):
    """Every location of the layout, sorted by address; marker ids follow that order."""
    racks = sorted(name for row in layout['rows'] for name in row)
    levels = 1 + len(layout['rack']['beam_heights'])
    keys = [(r, b, lv) for r in racks for b in range(1, layout['rack']['bays'] + 1)
            for lv in range(1, levels + 1)]
    return [Location(address(r, b, lv), r, b, lv, i) for i, (r, b, lv) in enumerate(keys)]


def stock(pallets):
    """Quantity per (address, sku) of a list of pallets."""
    return dict(Counter((p.address, p.sku) for p in pallets))


def generate(layout, spec, seed):
    """Build the Inventory of a scenario spec (the YAML's catalog, stock and discrepancies)."""
    rng = random.Random(seed)
    locs = locations(layout)
    slots = layout['rack']['slots']
    skus = [f'SKU-{i:04d}' for i in range(1, spec['catalog']['skus'] + 1)]
    low, high = spec['stock']['pallets']
    world, ids = [], iter(f'P{i:04d}' for i in range(1, 10000))
    for loc in locs:
        if rng.random() < spec['stock']['fill']:
            sku = rng.choice(skus)
            for slot in sorted(rng.sample(range(1, slots + 1), rng.randint(low, high))):
                world.append(Pallet(next(ids), loc.address, slot, sku))
    erp = stock(world)

    used, found, hidden = set(), [], []      # used: addresses touched by a discrepancy
    occupied = {p.address for p in world}
    floor = {loc.address for loc in locs if loc.level == 1}

    def pick_pallet(where=None):
        choices = [p for p in world
                   if p.address not in used and (where is None or p.address in where)]
        if not choices:
            raise ValueError('not enough pallets left for the discrepancies asked for')
        pallet = rng.choice(choices)
        used.add(pallet.address)
        return pallet

    def pick_empty():
        choices = [loc.address for loc in locs if loc.address not in occupied | used]
        if not choices:
            raise ValueError('not enough empty locations left for the discrepancies asked for')
        target = rng.choice(choices)
        used.add(target)
        return target

    for kind in KINDS:
        for _ in range(spec['discrepancies'].get(kind, 0)):
            if kind == 'missing':
                p = pick_pallet()
                world.remove(p)
                found.append(Discrepancy(kind, p.address, p.sku, p.pallet_id,
                                         f'{p.pallet_id} is not there'))
            elif kind == 'extra':
                target = pick_empty()
                p = Pallet(next(ids), target, rng.randint(1, slots), rng.choice(skus))
                world.append(p)
                found.append(Discrepancy(kind, target, p.sku, p.pallet_id,
                                         f'{p.pallet_id} is not in the ERP'))
            elif kind == 'wrong_sku':
                p = pick_pallet()
                there = {q.sku for q in world if q.address == p.address}
                other = rng.choice([s for s in skus if s not in there])
                world[world.index(p)] = Pallet(p.pallet_id, p.address, p.slot, other)
                found.append(Discrepancy(kind, p.address, p.sku, p.pallet_id,
                                         f'{p.pallet_id} holds {other} instead'))
            elif kind == 'misplaced':
                p = pick_pallet()
                target = pick_empty()
                world[world.index(p)] = Pallet(p.pallet_id, target, p.slot, p.sku)
                found.append(Discrepancy(kind, p.address, p.sku, p.pallet_id,
                                         f'{p.pallet_id} stands in {target} instead'))
            elif kind == 'occluded':
                p = pick_pallet(where=floor)
                hidden.append((p.address, p.slot))
                found.append(Discrepancy(kind, p.address, p.sku, p.pallet_id,
                                         f'{p.pallet_id} is there but hidden from the aisle'))
    return Inventory(locs, erp, world, found, hidden, skus)
