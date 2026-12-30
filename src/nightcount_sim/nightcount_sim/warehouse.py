"""
Static warehouse geometry: walls and rack frames, computed from a layout file.

The layout file (config/warehouse_layout.yaml) gives the aisle width, the rack dimensions and
the rack rows from south to north. This module turns it into world-frame rectangles, with the
robot's dock at the origin. The Gazebo world and the Nav2 layout map are both written from
these rectangles, so the two cannot disagree.
"""
from dataclasses import dataclass

import yaml


@dataclass(frozen=True)
class Rect:
    """Axis-aligned rectangle in the world frame [m]."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def center(self):
        return ((self.x_min + self.x_max) / 2, (self.y_min + self.y_max) / 2)

    @property
    def size(self):
        return (self.x_max - self.x_min, self.y_max - self.y_min)


@dataclass(frozen=True)
class Rack:
    """One rack: its footprint and the side its bays open to."""

    name: str
    footprint: Rect
    facing: str  # 'north' or 'south': the aisle side, where markers and pallets will go


@dataclass(frozen=True)
class Warehouse:
    layout: dict
    inner: Rect        # floor inside the walls
    racks: tuple       # Rack, south to north
    aisles: tuple      # Rect of each aisle between rack fronts, south to north
    walls: tuple       # Rect of the four walls


def load_layout(path):
    with open(path) as f:
        return yaml.safe_load(f)


def _facing(row_index, rack_index, rows):
    """Return the aisle side of a rack: first rack of a row faces south, last faces north."""
    has_south_aisle = row_index > 0 and rack_index == 0
    has_north_aisle = row_index < len(rows) - 1 and rack_index == len(rows[row_index]) - 1
    if has_south_aisle == has_north_aisle:
        raise ValueError(f'rack {rows[row_index][rack_index]} must border exactly one aisle')
    return 'south' if has_south_aisle else 'north'


def build(layout):
    """Compute walls, racks and aisles in the world frame, with the dock at the origin."""
    rack, wall = layout['rack'], layout['wall']
    rows = layout['rows']
    # Rack length runs from the outer face of the first upright to that of the last one.
    length = rack['bays'] * rack['bay_pitch'] + rack['upright_size']

    # Building frame first: origin at the south-west corner of the floor inside the walls.
    x0 = layout['cross_aisle_width']
    y = wall['clearance']
    racks, aisles = [], []
    for i, row in enumerate(rows):
        if i > 0:
            aisles.append((y, y + layout['aisle_width']))
            y += layout['aisle_width']
        for j, name in enumerate(row):
            if j > 0:
                y += rack['flue']
            racks.append((name, x0, y, x0 + length, y + rack['depth'], _facing(i, j, rows)))
            y += rack['depth']
    inner_x, inner_y = x0 + length + layout['cross_aisle_width'], y + wall['clearance']

    # Shift so that the dock, mid west cross-aisle and in line with dock_aisle, is the origin.
    dock_y0, dock_y1 = aisles[layout['dock_aisle'] - 1]
    dx, dy = -layout['cross_aisle_width'] / 2, -(dock_y0 + dock_y1) / 2

    def shifted(x_min, y_min, x_max, y_max):
        return Rect(round(x_min + dx, 6), round(y_min + dy, 6),
                    round(x_max + dx, 6), round(y_max + dy, 6))

    inner = shifted(0.0, 0.0, inner_x, inner_y)
    t = wall['thickness']
    walls = (
        shifted(-t, -t, inner_x + t, 0.0),             # south
        shifted(-t, inner_y, inner_x + t, inner_y + t),  # north
        shifted(-t, 0.0, 0.0, inner_y),                # west
        shifted(inner_x, 0.0, inner_x + t, inner_y),   # east
    )
    return Warehouse(
        layout=layout,
        inner=inner,
        racks=tuple(Rack(n, shifted(a, b, c, d), f) for n, a, b, c, d, f in racks),
        aisles=tuple(shifted(x0, y0, x0 + length, y1) for y0, y1 in aisles),
        walls=walls,
    )
