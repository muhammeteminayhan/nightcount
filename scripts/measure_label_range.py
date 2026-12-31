#!/usr/bin/env python3
"""
Measure from how far, and at what angle, the robot's camera reads a marker and a pallet label.

    scripts/shell.sh python3 scripts/measure_label_range.py generated/scenarios/s001 \
        --out results/phase3/range-<time> [--address A05-01 --slot 2] [--size 1640x1232]

The camera is the robot's: its <camera> element from model.sdf (lens, image size, noise),
optionally with another image size. It stands level at the label's height, aimed at the
label's centre, at distance r and angle theta off the label's normal, along the aisle. Only
poses inside the aisle are used: at most MAX_DEPTH from the label's rack, so long distances
exist only at steep angles, as they do in the warehouse. Each pose gives FRAMES frames (the
camera's noise differs per frame); a frame is a read when the detector returns the label's
code within TOLERANCE_PX of the image centre. Writes range.json and prints read rates.
"""
import argparse
import json
import math
import os
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
from nightcount_sim.scene import MARKER_SIZE, QR_SIZE
import qrcode

from check_scene_labels import camera_model, project, read, refuse_if_simulating, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_SDF = os.path.join(ROOT, 'src', 'nightcount_sim', 'models',
                         'turtlebot3_waffle_pi_fortress', 'model.sdf')
DISTANCES = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
ANGLES = (0, 15, 30, 45, 60, 75)
MAX_DEPTH = 2.4              # m from the label's rack: the aisle is 2.5 m wide
FRAMES = 10
TOLERANCE_PX = 10
RATE = 2                     # Hz per camera
BUDGET = 80e6                # bytes of image per second through the bridge, per Gazebo run


def robot_camera(size=None):
    """The robot camera's <camera> element, with another image size if given; and its numbers."""
    camera = ET.parse(MODEL_SDF).getroot().find(".//sensor[@name='camera']/camera")
    if size:
        camera.find('image/width').text, camera.find('image/height').text = map(str, size)
    spec = {'width': int(camera.find('image/width').text),
            'height': int(camera.find('image/height').text),
            'hfov': float(camera.find('horizontal_fov').text),
            'noise_stddev': float(camera.find('noise/stddev').text)}
    return ET.tostring(camera, encoding='unicode'), spec


def targets(db, address, slot):
    """The location's marker and the label of the pallet in slot: name, kind, code, pose, size."""
    mid, *marker = db.execute('SELECT marker_id, marker_x, marker_y, marker_z, marker_yaw '
                              'FROM locations WHERE address = ?', (address,)).fetchone()
    sku, *label = db.execute('SELECT sku, label_x, label_y, label_z, label_yaw FROM pallets '
                             'WHERE address = ? AND slot = ?', (address, slot)).fetchone()
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    code.add_data(sku)
    code.make(fit=True)                    # as labels.qr_png makes it
    return [(f'marker {mid} ({address})', 'aruco', str(mid), marker, MARKER_SIZE, 8),
            (f'label {sku} ({address} slot {slot})', 'qr', sku, label, QR_SIZE,
             code.modules_count + 8)]


def poses(target):
    """(r, theta, camera pose) for every distance and angle that keeps the camera in the aisle."""
    x, y, z, yaw = target[3]
    along = -1.0 if x > 8.3 else 1.0          # towards the longer part of the aisle, in x
    out = []
    for r in DISTANCES:
        for theta in ANGLES:
            t = math.radians(theta)
            if r * math.cos(t) > MAX_DEPTH:
                continue
            cx = x + r * math.cos(t) * math.cos(yaw) + along * r * math.sin(t)
            cy = y + r * math.cos(t) * math.sin(yaw)
            out.append((r, theta, (cx, cy, z, math.atan2(y - cy, x - cx))))
    return out


def measure(scenario_dir, camera_xml, spec, jobs, log_dir):
    """Render every job, in runs that keep the bridge's load under BUDGET; one row per job."""
    per_run = max(1, int(BUDGET / (spec['width'] * spec['height'] * 3 * RATE)))
    f = spec['width'] / 2 / math.tan(spec['hfov'] / 2)
    rows = []
    for start in range(0, len(jobs), per_run):
        batch = jobs[start:start + per_run]
        hits = [[] for _ in batch]

        def on_frame(i, rgb, batch=batch, hits=hits):
            target, _, _, pose = batch[i]
            centre = project(pose, target[3], spec['width'], spec['height'], spec['hfov'])
            found = read(rgb)
            hits[i].append(any((k, v) == (target[1], target[2]) and
                               np.linalg.norm(c - centre) <= TOLERANCE_PX for k, v, c in found))
        render(scenario_dir, [camera_model(i, job[3], camera_xml, RATE)
                              for i, job in enumerate(batch)],
               os.path.join(log_dir, f'gazebo_{spec["width"]}x{spec["height"]}_{start}.log'),
               FRAMES, on_frame)
        for (target, r, theta, pose), h in zip(batch, hits):
            rows.append({'target': target[0], 'r': r, 'theta_deg': theta,
                         'camera_pose': [round(v, 4) for v in pose], 'frames': len(h),
                         'reads': sum(h),
                         'px_per_cell': round(target[4] / target[5] * f
                                              * math.cos(math.radians(theta)) / r, 2)})
        print(f'  {spec["width"]}x{spec["height"]}: {len(rows)} of {len(jobs)} poses', flush=True)
    return rows


def table(rows, target):
    """Read rate per distance (rows) and angle (columns) for one target."""
    cells = {(row['r'], row['theta_deg']): row for row in rows if row['target'] == target}
    lines = [f'  {target}: reads of {FRAMES} frames, px per cell in brackets',
             '  r [m]  ' + ''.join(f'{a:>13}°' for a in ANGLES)]
    for r in DISTANCES:
        row = [cells.get((r, a)) for a in ANGLES]
        lines.append(f'  {r:5.2f}  ' + ''.join(
            f"{c['reads']:>6}/{c['frames']} ({c['px_per_cell']:4.1f})" if c else f'{"-":>14}'
            for c in row))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument('scenario_dir')
    parser.add_argument('--out', required=True, help='directory for range.json')
    parser.add_argument('--address', default='A05-01')
    parser.add_argument('--slot', type=int, default=2)
    parser.add_argument('--size', action='append', default=[],
                        help='image size WxH instead of the robot camera\'s; repeat for more')
    args = parser.parse_args()
    if os.environ.get('NIGHTCOUNT_ENV') != '1':
        raise SystemExit('run inside scripts/shell.sh')
    refuse_if_simulating()
    db = sqlite3.connect(os.path.join(args.scenario_dir, 'truth.db'))
    jobs = [(t, r, theta, pose) for t in targets(db, args.address, args.slot)
            for r, theta, pose in poses(t)]
    os.makedirs(os.path.join(args.out, 'logs'), exist_ok=True)
    with open(os.path.join(args.scenario_dir, 'manifest.json')) as f:
        manifest = json.load(f)
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    result = {'commit': commit, 'scenario': manifest['scenario'], 'seed': manifest['seed'],
              'scenario_sha256': manifest['scenario_sha256'], 'frames_per_pose': FRAMES,
              'max_depth_m': MAX_DEPTH, 'tolerance_px': TOLERANCE_PX, 'runs': []}
    sizes = [tuple(map(int, s.split('x'))) for s in args.size] or [None]
    for size in sizes:
        camera_xml, spec = robot_camera(size)
        rows = measure(args.scenario_dir, camera_xml, spec, jobs, os.path.join(args.out, 'logs'))
        result['runs'].append({'camera': spec, 'poses': rows})
        print(f"camera {spec['width']} x {spec['height']}, hfov {spec['hfov']} rad, "
              f"noise {spec['noise_stddev']}")
        for target in dict.fromkeys(row['target'] for row in rows):
            print(table(rows, target))
    with open(os.path.join(args.out, 'range.json'), 'w') as f:
        json.dump(result, f, indent=1)
        f.write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
