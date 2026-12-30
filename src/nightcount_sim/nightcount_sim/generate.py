"""
Generate the warehouse world and layout map from the layout file.

    ros2 run nightcount_sim generate_warehouse            # rewrite the generated files
    ros2 run nightcount_sim generate_warehouse --check    # exit 1 if they are out of date

The outputs are committed, so the map built in Phase 1 always belongs to a known world.
Paths default to the source tree under $NIGHTCOUNT_ROOT, never to the install space.
"""
import argparse
import os
import sys

from nightcount_sim.layout_map import map_yaml, pgm_bytes, rasterize
from nightcount_sim.warehouse import build, load_layout
from nightcount_sim.world_sdf import world_sdf

RESOLUTION = 0.05  # [m], the same as the SLAM map and the costmaps


def outputs(layout_path, name):
    """Return {relative path: bytes} for every generated file."""
    warehouse = build(load_layout(layout_path))
    image, origin = rasterize(warehouse, RESOLUTION)
    return {
        f'worlds/{name}.sdf': world_sdf(warehouse, name).encode(),
        f'maps/{name}_layout_map.pgm': pgm_bytes(image),
        f'maps/{name}_layout_map.yaml':
            map_yaml(f'{name}_layout_map.pgm', RESOLUTION, origin).encode(),
    }


def main(argv=None):
    root = os.path.join(os.environ.get('NIGHTCOUNT_ROOT', '.'), 'src', 'nightcount_sim')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--package-dir', default=root,
                        help='nightcount_sim source directory (default: %(default)s)')
    parser.add_argument('--name', default='warehouse')
    parser.add_argument('--check', action='store_true',
                        help='compare with the files on disk instead of writing them')
    args = parser.parse_args(argv)

    layout = os.path.join(args.package_dir, 'config', f'{args.name}_layout.yaml')
    stale = []
    for rel, data in outputs(layout, args.name).items():
        path = os.path.join(args.package_dir, rel)
        if args.check:
            on_disk = open(path, 'rb').read() if os.path.exists(path) else None
            status = 'ok' if on_disk == data else 'OUT OF DATE'
            if on_disk != data:
                stale.append(rel)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(data)
            status = 'written'
        print(f'{status:12} {path} ({len(data)} bytes)')
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main())
