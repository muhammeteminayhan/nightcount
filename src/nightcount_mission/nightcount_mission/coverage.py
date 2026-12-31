"""
Coverage plan: the runs that bring every storage location in front of the mast cameras.

The mast cameras look to the robot's left (nightcount_sim/mast.py). Driving east along an
aisle they see the rack on its north side, driving west the rack on its south side, so every
aisle is driven twice, once each way, on its centre line from one cross aisle to the other.
That is the simplest plan that sees everything (CLAUDE.md, Phase 4: "start simple").

A run is a list of waypoints: the start in one cross aisle, one at each bay boundary, and the
end in the other cross aisle. The executor drives it waypoint by waypoint, so it knows how far
it got; when the aisle is blocked, it can finish the run from the other end. Whether a
location was actually seen is not decided here, but later, from where the cameras were.
"""
from dataclasses import dataclass
import math

from nightcount_sim.warehouse import build

EAST, WEST = 0.0, math.pi
# A step along an aisle counts as blocked when the planner's path is longer than this times
# the straight line, plus the slack: a way round through another aisle is at least two aisle
# spacings (2 x 4.9 m) longer, while a path down a clear aisle bends by centimetres.
DETOUR_FACTOR, DETOUR_SLACK = 1.5, 1.0   # [-], [m]


def is_detour(planned, direct):
    """Whether a planned path of length planned [m] is a way round, not the aisle itself."""
    return planned > DETOUR_FACTOR * direct + DETOUR_SLACK


@dataclass(frozen=True)
class Run:
    name: str          # e.g. 'aisle1_east'
    aisle: int         # 1-based, from the south
    rack: str          # the rack the cameras face on this run
    heading: float     # yaw while driving [rad]: EAST or WEST
    waypoints: tuple   # ((x, y), ...) in driving order, in the map frame

    def pose(self, i):
        """Waypoint i as a goal (x, y, yaw): facing the way the run drives."""
        return (*self.waypoints[i], self.heading)


def cross_aisles(warehouse):
    """Return the x of the west and east cross aisles' centre lines."""
    width = warehouse.layout['cross_aisle_width']
    x_min = min(r.footprint.x_min for r in warehouse.racks)
    x_max = max(r.footprint.x_max for r in warehouse.racks)
    return x_min - width / 2, x_max + width / 2


def aisle_racks(warehouse, aisle):
    """Return (rack on the south side, rack on the north side) of an aisle (a Rect)."""
    south = [r for r in warehouse.racks
             if r.facing == 'north' and math.isclose(r.footprint.y_max, aisle.y_min)]
    north = [r for r in warehouse.racks
             if r.facing == 'south' and math.isclose(r.footprint.y_min, aisle.y_max)]
    if len(south) != 1 or len(north) != 1:
        raise ValueError(f'aisle {aisle} must have one rack facing it on each side')
    return south[0], north[0]


def plan(layout):
    """
    Every run of a night tour, in driving order.

    Aisles from south to north; in each, east first (north rack), then back west (south
    rack). The tour ends in the west cross aisle, where the dock is.
    """
    warehouse = build(layout)
    rack = layout['rack']
    west, east = cross_aisles(warehouse)
    runs = []
    for number, aisle in enumerate(warehouse.aisles, start=1):
        south, north = aisle_racks(warehouse, aisle)
        y = (aisle.y_min + aisle.y_max) / 2
        x0 = aisle.x_min
        boundaries = [x0 + i * rack['bay_pitch'] + rack['upright_size'] / 2
                      for i in range(rack['bays'] + 1)]
        xs = [west, *boundaries, east]
        runs.append(Run(f'aisle{number}_east', number, north.name, EAST,
                        tuple((x, y) for x in xs)))
        runs.append(Run(f'aisle{number}_west', number, south.name, WEST,
                        tuple((x, y) for x in reversed(xs))))
    return runs
