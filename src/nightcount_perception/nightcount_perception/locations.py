"""
Storage locations, and two ways to give a pallet label an address (CLAUDE.md, hard problem 2).

The location master data comes from the warehouse layout (nightcount_sim's
config/warehouse_layout.yaml), the file the world was built from; in a real warehouse it would
come from the racking drawings. It holds no stock, so it tells nothing about what to find.

- by_volume: the location whose space holds the label: between its bay's uprights, from its
  level's support (floor or beam top) to the underside of the next beam (open above the top
  level), and from the back of the rack to `reach` in front of its face.
- by_nearest_marker: the location whose marker, where the robot saw it, is nearest the label.
  It needs no layout, only what the robot saw.
"""
from dataclasses import dataclass
import math

from nightcount_sim.scene import Geometry
from nightcount_sim.warehouse import build

REACH = 0.3   # m in front of a rack's face that still belongs to its locations


def address(rack, bay, level):
    return f'{rack}{bay:02d}-{level:02d}'


@dataclass(frozen=True)
class Location:
    address: str
    x: tuple       # (min, max) in the map frame [m]
    y: tuple
    z: tuple
    slots: int     # pallet places side by side, numbered from x min

    def contains(self, p):
        return all(lo <= v <= hi for v, (lo, hi) in zip(p, (self.x, self.y, self.z)))

    def slot(self, x):
        width = (self.x[1] - self.x[0]) / self.slots
        return min(self.slots, max(1, int((x - self.x[0]) // width) + 1))


def locations(layout, reach=REACH):
    """Every storage location of a layout (a dict, as warehouse_layout.yaml holds it)."""
    warehouse = build(layout)
    geometry = Geometry(warehouse)
    rack = layout['rack']
    beams, beam_height = rack['beam_heights'], rack['beam_section'][1]
    found = []
    for r in warehouse.racks:
        _, front, n = geometry.frame(r.name)
        back = r.footprint.y_min if n > 0 else r.footprint.y_max
        y = tuple(sorted((back, front + n * reach)))
        for bay in range(1, rack['bays'] + 1):
            start = r.footprint.x_min + (bay - 1) * rack['bay_pitch'] + rack['upright_size']
            x = (start, start + rack['bay_pitch'] - rack['upright_size'])
            for level in range(1, len(beams) + 2):
                top = beams[level - 1] - beam_height if level <= len(beams) else math.inf
                found.append(Location(address(r.name, bay, level), x, y,
                                      (geometry.support_z(level), top), rack['slots']))
    return found


def by_volume(position, locations):
    """(address, slot) of the location whose space holds the position, or None."""
    for location in locations:
        if location.contains(position):
            return location.address, location.slot(position[0])
    return None


def by_nearest_marker(position, markers):
    """(address, distance) of the nearest marker, markers: address -> map position; or None."""
    if not markers:
        return None
    nearest = min(markers, key=lambda a: math.dist(position, markers[a]))
    return nearest, math.dist(position, markers[nearest])
