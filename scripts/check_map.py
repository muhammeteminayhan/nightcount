#!/usr/bin/env python3
"""Compare a SLAM map with the warehouse layout it was built in.

    scripts/shell.sh python3 scripts/check_map.py maps/example_warehouse.yaml

At the LiDAR's height the only structure is the walls and the rack uprights (beams are
higher), so every occupied map cell should lie on one of them. Reports:
  - occupied cells: distance to the nearest upright or wall face, as a distribution;
  - uprights: how many have an occupied cell within 0.1 m of their outline.
A map that closed a loop one bay (2.7 m) off would still put uprights onto uprights in the
middle of a rack, but not at the rack ends or the walls: cells far from any structure.
"""
import argparse
import os
import sys

import numpy as np
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'nightcount_sim'))
from nightcount_sim.warehouse import build, load_layout  # noqa: E402


def read_map(path):
    with open(path) as f:
        meta = yaml.safe_load(f)
    image_path = os.path.join(os.path.dirname(path), meta['image'])
    with open(image_path, 'rb') as f:
        assert f.readline().strip() == b'P5'
        line = f.readline()
        while line.startswith(b'#'):
            line = f.readline()
        cols, rows = map(int, line.split())
        int(f.readline())
        image = np.frombuffer(f.read(), dtype=np.uint8).reshape(rows, cols)
    occ = (255 - image.astype(float)) / 255.0  # negate: 0
    occupied = np.flipud(occ > meta['occupied_thresh'])  # row 0 = south
    res, (ox, oy, _) = meta['resolution'], meta['origin']
    jj, ii = np.nonzero(occupied)
    return np.column_stack([ox + (ii + 0.5) * res, oy + (jj + 0.5) * res]), meta


def structures(warehouse):
    """Rectangles the LiDAR can hit: every upright, and the four walls."""
    spec = warehouse.layout['rack']
    u = spec['upright_size']
    rects = [(w.x_min, w.y_min, w.x_max, w.y_max) for w in warehouse.walls]
    uprights = []
    for rack in warehouse.racks:
        fp = rack.footprint
        for i in range(spec['bays'] + 1):
            x = fp.x_min + i * spec['bay_pitch']
            for y in (fp.y_min, fp.y_max - u):
                uprights.append((x, y, x + u, y + u))
    return rects + uprights, uprights


def distance_to_rects(points, rects):
    """Euclidean distance from each point to the nearest rectangle (0 inside one)."""
    best = np.full(len(points), np.inf)
    for x0, y0, x1, y1 in rects:
        dx = np.maximum(np.maximum(x0 - points[:, 0], 0), points[:, 0] - x1)
        dy = np.maximum(np.maximum(y0 - points[:, 1], 0), points[:, 1] - y1)
        best = np.minimum(best, np.hypot(dx, dy))
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('map_yaml')
    parser.add_argument('--layout', default=os.path.join(
        os.path.dirname(__file__), '..', 'src', 'nightcount_sim', 'config',
        'warehouse_layout.yaml'))
    args = parser.parse_args()

    cells, meta = read_map(args.map_yaml)
    rects, uprights = structures(build(load_layout(args.layout)))
    d = distance_to_rects(cells, rects)
    print(f'map {args.map_yaml}: resolution {meta["resolution"]} m, origin {meta["origin"]}')
    print(f'occupied cells: {len(cells)}')
    for limit in (0.025, 0.05, 0.10, 0.20, 0.50):
        print(f'  within {limit:5.3f} m of an upright or wall: {np.mean(d <= limit):7.2%}')
    print(f'  distance to structure: median {np.median(d):.3f} m, p99 {np.quantile(d, 0.99):.3f}'
          f' m, max {d.max():.3f} m')
    far = cells[d > 0.20]
    if len(far):
        print(f'  cells more than 0.20 m from any structure: {len(far)}, e.g. '
              + ', '.join(f'({x:.2f}, {y:.2f})' for x, y in far[:8]))
    seen = sum(np.any(distance_to_rects(cells, [r]) <= 0.10) for r in uprights)
    print(f'uprights with an occupied cell within 0.10 m: {seen} / {len(uprights)}')


if __name__ == '__main__':
    main()
