"""
Write the warehouse layout as a map_server occupancy map (PGM + YAML).

Nav2's costmaps use this map, not the SLAM map. At the LiDAR's height a pallet rack is
mostly empty space between uprights, so a SLAM map shows a rack as a row of dots and a
planner would happily drive through an empty bay, under the beams. Here walls and whole rack
footprints are occupied: what the facility's racking plan says, not what the LiDAR sees.
AMCL keeps localizing against the SLAM map, which matches the scans.
"""
import numpy as np

OCCUPIED, FREE = 0, 254   # PGM values; map_server reads dark as occupied (negate: 0)


def rasterize(warehouse, resolution=0.05):
    """Return (image, origin): image[row, col] with row 0 at the top (north)."""
    outer = (min(w.x_min for w in warehouse.walls), min(w.y_min for w in warehouse.walls),
             max(w.x_max for w in warehouse.walls), max(w.y_max for w in warehouse.walls))
    cols = int(round((outer[2] - outer[0]) / resolution))
    rows = int(round((outer[3] - outer[1]) / resolution))
    # Cell centres; a cell is occupied when its centre lies in a wall or a rack footprint.
    x = outer[0] + (np.arange(cols) + 0.5) * resolution
    y = outer[1] + (np.arange(rows) + 0.5) * resolution
    xx, yy = np.meshgrid(x, y)
    occupied = np.zeros_like(xx, dtype=bool)
    for r in list(warehouse.walls) + [rack.footprint for rack in warehouse.racks]:
        occupied |= (xx >= r.x_min) & (xx <= r.x_max) & (yy >= r.y_min) & (yy <= r.y_max)
    image = np.where(occupied, OCCUPIED, FREE).astype(np.uint8)
    return np.flipud(image), (outer[0], outer[1])


def pgm_bytes(image):
    rows, cols = image.shape
    return f'P5\n{cols} {rows}\n255\n'.encode() + image.tobytes()


def map_yaml(image_name, resolution, origin):
    return (
        '# GENERATED from config/warehouse_layout.yaml by nightcount_sim/generate.py.\n'
        '# Walls and rack footprints from the layout, for the Nav2 costmaps (not for AMCL).\n'
        f'image: {image_name}\n'
        'mode: trinary\n'
        f'resolution: {resolution}\n'
        f'origin: [{origin[0]}, {origin[1]}, 0.0]\n'
        'negate: 0\n'
        'occupied_thresh: 0.65\n'
        'free_thresh: 0.25\n'
    )
