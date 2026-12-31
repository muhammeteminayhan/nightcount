"""
Generate a scenario: the Gazebo world, the ground-truth database and the mock ERP database.

    ros2 run nightcount_eval generate_scenario scenarios/s001.yaml
    ros2 run nightcount_eval generate_scenario scenarios/s001.yaml --out /tmp/s001

The output directory (default: generated/scenarios/<name>/ under $NIGHTCOUNT_ROOT) gets
world.sdf, its label textures in textures/, truth.db, erp.db and manifest.json, which lists
every file's SHA-256 and a SHA-256 of each database's SQL dump. Everything follows from the
scenario file and the layout it names: the same inputs give byte-identical outputs.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

from nightcount_eval.inventory_db import dump, write_erp, write_truth
from nightcount_eval.scenario import generate, KINDS
from nightcount_sim.labels import aruco_png, qr_png
from nightcount_sim.scene import LIGHTING, scene_sdf
from nightcount_sim.warehouse import build
from nightcount_sim.world_sdf import world_sdf
import yaml

OUTPUTS = ('world.sdf', 'truth.db', 'erp.db', 'manifest.json')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def write_scenario(scenario_path, layout_dir, out_dir):
    """Generate one scenario into out_dir; return its manifest."""
    scenario_bytes = read(scenario_path)
    spec = yaml.safe_load(scenario_bytes)
    unknown = set(spec['discrepancies']) - set(KINDS)
    if unknown:
        raise ValueError(f'unknown discrepancy kinds: {sorted(unknown)}')
    layout_path = os.path.join(layout_dir, f"{spec['layout']}_layout.yaml")
    layout_bytes = read(layout_path)
    layout = yaml.safe_load(layout_bytes)
    inventory = generate(layout, spec, spec['seed'])
    warehouse = build(layout)
    models, poses, textures = scene_sdf(warehouse, inventory.locations, inventory.pallets,
                                        inventory.hidden, spec.get('blockers', ()))
    generated_by = (f"  GENERATED from scenario {spec['name']} (seed {spec['seed']}) by\n"
                    '  nightcount_eval/generate_scenario.py. Do not edit by hand.\n')
    world = world_sdf(warehouse, 'warehouse', generated_by, LIGHTING, models)

    os.makedirs(out_dir, exist_ok=True)
    for name in OUTPUTS:              # only what this tool writes; nothing else is removed
        if os.path.exists(os.path.join(out_dir, name)):
            os.remove(os.path.join(out_dir, name))
    shutil.rmtree(os.path.join(out_dir, 'textures'), ignore_errors=True)
    os.makedirs(os.path.join(out_dir, 'textures'))
    files = {'world.sdf': world.encode()}
    for path, (kind, value) in textures.items():
        files[path] = aruco_png(value) if kind == 'aruco' else qr_png(value)
    for path, data in files.items():
        with open(os.path.join(out_dir, path), 'wb') as f:
            f.write(data)
    meta = {'scenario': spec['name'], 'seed': spec['seed'],
            'scenario_sha256': sha256(scenario_bytes), 'layout': spec['layout'],
            'layout_sha256': sha256(layout_bytes)}
    write_erp(os.path.join(out_dir, 'erp.db'), inventory)
    write_truth(os.path.join(out_dir, 'truth.db'), inventory, meta, poses)

    manifest = dict(meta, counts={
        'locations': len(inventory.locations), 'pallets_in_world': len(inventory.pallets),
        'pallets_in_erp': sum(inventory.erp.values()),
        'discrepancies': {k: sum(d.kind == k for d in inventory.discrepancies) for k in KINDS},
        'occluders': len(poses['occluders']), 'textures': len(textures)})
    if 'blockers' in poses:   # only then: earlier scenarios keep their manifests
        manifest['blockers'] = poses['blockers']
    names = sorted(files) + ['erp.db', 'truth.db']
    manifest['files'] = {n: sha256(read(os.path.join(out_dir, n))) for n in names}
    manifest['database_dumps'] = {n: sha256(dump(os.path.join(out_dir, n)).encode())
                                  for n in ('erp.db', 'truth.db')}
    with open(os.path.join(out_dir, 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write('\n')
    return manifest


def main(argv=None):
    root = os.environ.get('NIGHTCOUNT_ROOT', '.')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('scenario', help='scenario file, e.g. scenarios/s001.yaml')
    parser.add_argument('--out', help='output directory (default: generated/scenarios/<name>)')
    parser.add_argument('--layout-dir', help='directory of <layout>_layout.yaml files '
                        "(default: nightcount_sim's installed config/)")
    args = parser.parse_args(argv)
    if args.layout_dir is None:
        from ament_index_python.packages import get_package_share_directory
        args.layout_dir = os.path.join(get_package_share_directory('nightcount_sim'), 'config')
    with open(args.scenario) as f:
        name = yaml.safe_load(f)['name']
    out = args.out or os.path.join(root, 'generated', 'scenarios', name)
    manifest = write_scenario(args.scenario, args.layout_dir, out)
    print(f"{name}: seed {manifest['seed']}, {manifest['counts']['pallets_in_world']} pallets in "
          f"the world, {manifest['counts']['pallets_in_erp']} in the ERP, "
          f"discrepancies {manifest['counts']['discrepancies']}")
    print(f'written to {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
