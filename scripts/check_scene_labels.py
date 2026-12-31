#!/usr/bin/env python3
"""
Check that a scenario's labels can be read, and are where truth.db says they are.

    scripts/shell.sh python3 scripts/check_scene_labels.py generated/scenarios/s001 B01-01 A02-02

For each location given, a test camera stands in the aisle DISTANCE in front of the middle of
the bay, level, halfway up between its marker and its pallets' labels. Gazebo renders the
scenario's world with these cameras, headless; one frame of each comes through ros_gz_bridge.
OpenCV's ArUco detector and zbar read the frame, and every code read must match a label of
truth.db whose pose projects within TOLERANCE_PX of it. The location passes when its marker
and every pallet label in sight are read, and no label behind an occluder is.

This checks the world, not the robot: the camera is a fixture (1920 x 1080, 1.6 rad wide).
Phase 3 measures what the robot's own camera reads.
"""
import argparse
import math
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np
from pyzbar.pyzbar import decode
import rclpy
from sensor_msgs.msg import Image

from nightcount_sim.labels import aruco_dictionary

DISTANCE = 1.25              # m in front of the rack: the middle of a 2.5 m aisle
WIDTH, HEIGHT, HFOV = 1920, 1080, 1.6
TOLERANCE_PX = 25            # about 3 cm at 1.25 m
SETTLE = 2                   # frames the renderer takes to settle; the frames after them count
FIXTURE = (f'<camera><horizontal_fov>{HFOV}</horizontal_fov><image><width>{WIDTH}</width>'
           f'<height>{HEIGHT}</height><format>R8G8B8</format></image>'
           '<clip><near>0.03</near><far>30</far></clip></camera>')
CAMERA = """    <model name="check_camera_{i}"><static>true</static><pose>{pose}</pose>
      <link name="link"><sensor name="camera" type="camera"><always_on>true</always_on>
        <update_rate>{rate}</update_rate><topic>check_camera_{i}</topic>
        {camera}</sensor></link></model>
"""


def camera_model(i, pose, camera=FIXTURE, rate=2):
    """SDF of a static camera at pose (x, y, z, yaw), publishing on /check_camera_<i>."""
    return CAMERA.format(i=i, rate=rate, camera=camera,
                         pose=' '.join(f'{v:.4f}' for v in (*pose[:3], 0, 0, pose[3])))


def labels(db):
    """Every label of the world: (kind, value, name, address, centre, visible)."""
    rows = [('aruco', str(m), f'marker {m}', a, (x, y, z), 1) for a, m, x, y, z in db.execute(
        'SELECT address, marker_id, marker_x, marker_y, marker_z FROM locations')]
    return rows + [('qr', s, f'{p} {s}', a, (x, y, z), v) for p, s, a, x, y, z, v in db.execute(
        'SELECT pallet_id, sku, address, label_x, label_y, label_z, visible FROM pallets')]


def camera_for(db, address):
    """Pose (x, y, z, yaw) of the test camera facing a location."""
    row = db.execute('SELECT marker_x, marker_y, marker_z, marker_yaw FROM locations '
                     'WHERE address = ?', (address,)).fetchone()
    if row is None:
        raise SystemExit(f'no location {address} in truth.db')
    x, y, z, yaw = row
    tops = [r[0] for r in db.execute('SELECT label_z FROM pallets WHERE address = ?', (address,))]
    return (x + DISTANCE * math.cos(yaw), y + DISTANCE * math.sin(yaw),
            (z + max(tops, default=z + 0.5)) / 2, yaw + math.pi)


def project(camera, point, width=WIDTH, height=HEIGHT, hfov=HFOV):
    """Pixel (u, v) of a point in a level camera at (x, y, z, yaw); None behind the camera."""
    x, y, z, yaw = camera
    rx, ry, rz = point[0] - x, point[1] - y, point[2] - z
    depth = rx * math.cos(yaw) + ry * math.sin(yaw)
    if depth <= 0.05:
        return None
    left, f = -rx * math.sin(yaw) + ry * math.cos(yaw), width / 2 / math.tan(hfov / 2)
    return np.array([width / 2 - f * left / depth, height / 2 - f * rz / depth])


def occluded(camera, point, boxes):
    """Whether the straight line from the camera to the point passes through one of the boxes."""
    for centre, size in boxes:
        t0, t1 = 0.0, 1.0
        for a in range(3):
            d, lo, hi = point[a] - camera[a], centre[a] - size[a] / 2, centre[a] + size[a] / 2
            if abs(d) < 1e-9:
                t0, t1 = (t0, t1) if lo <= camera[a] <= hi else (1.0, 0.0)
                continue
            s0, s1 = sorted(((lo - camera[a]) / d, (hi - camera[a]) / d))
            t0, t1 = max(t0, s0), min(t1, s1)
        if t0 <= t1:
            return True
    return False


def read(rgb):
    """Codes in an image: (kind, value, pixel centre)."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    corners, ids, _ = cv2.aruco.detectMarkers(gray, aruco_dictionary())
    found = [('aruco', str(i), c.reshape(4, 2).mean(axis=0))
             for c, i in zip(corners, [] if ids is None else ids.ravel())]
    return found + [('qr', c.data.decode(),
                     np.array([c.rect.left + c.rect.width / 2, c.rect.top + c.rect.height / 2]))
                    for c in decode(gray)]


def grab(topics, frames, on_frame, timeout_s):
    """Call on_frame(index, rgb) with `frames` frames of each image topic, after SETTLE frames."""
    rclpy.init()
    node = rclpy.create_node('check_scene_labels')
    count = dict.fromkeys(range(len(topics)), 0)

    def keep(i):
        def callback(msg):
            count[i] += 1
            if SETTLE < count[i] <= SETTLE + frames:
                on_frame(i, np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3))
        return callback
    subs = [node.create_subscription(Image, t, keep(i), 1)  # noqa: F841
            for i, t in enumerate(topics)]
    end = time.monotonic() + timeout_s
    while min(count.values()) < SETTLE + frames and time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.5)
    node.destroy_node()
    rclpy.shutdown()
    if min(count.values()) < SETTLE + frames:
        raise SystemExit(f'frames within {timeout_s} s wall: {count}')


def refuse_if_simulating():
    """Stop when a simulator runs already: its own or another project's, by executable."""
    ps = subprocess.run(['ps', '-eo', 'pid,comm,args'], capture_output=True, text=True)
    sims = [line for line in ps.stdout.splitlines()[1:] if line.split()[1] == 'gzserver' or (
        line.split()[1].startswith('ruby') and ('ign gazebo' in line or 'gz sim' in line))]
    if sims:
        raise SystemExit('a simulator is running; not starting another:\n' + '\n'.join(sims))


def stop(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    except ProcessLookupError:
        pass


def render(scenario_dir, models, log_path, frames, on_frame, timeout_s=240):
    """Run the scenario's world with camera models added, headless; pass their frames on."""
    with open(os.path.join(scenario_dir, 'world.sdf')) as f:
        head, tail = f.read().rsplit('</world>', 1)
    topics = [f'/check_camera_{i}' for i in range(len(models))]
    with tempfile.TemporaryDirectory() as tmp, open(log_path, 'w') as log:
        # Texture paths are relative to the world file's directory.
        os.symlink(os.path.abspath(os.path.join(scenario_dir, 'textures')),
                   os.path.join(tmp, 'textures'))
        with open(os.path.join(tmp, 'check.sdf'), 'w') as f:
            f.write(head + ''.join(models) + '</world>' + tail)
        procs = [subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                  start_new_session=True) for command in (
            ['ign', 'gazebo', '-s', '-r', '--headless-rendering', '-v', '2',
             os.path.join(tmp, 'check.sdf')],
            ['ros2', 'run', 'ros_gz_bridge', 'parameter_bridge',
             *(f'{t}@sensor_msgs/msg/Image[ignition.msgs.Image' for t in topics)])]
        try:
            grab(topics, frames, on_frame, timeout_s)
        finally:
            for proc in procs:
                stop(proc)


def check(address, camera, rgb, everything, boxes, image_path):
    """Print what one camera read against truth.db; return the failures."""
    found = read(rgb)
    in_view = [(label, px) for label in everything
               for px in [project(camera, label[4])]
               if px is not None and 0 <= px[0] < WIDTH and 0 <= px[1] < HEIGHT]
    failures, matched = [], {}                     # matched: index in in_view -> pixel error
    for kind, value, centre in found:
        error, i = min(((float(np.linalg.norm(centre - px)), i)
                        for i, ((k, v, *_), px) in enumerate(in_view) if (k, v) == (kind, value)),
                       default=(math.inf, None))
        if error > TOLERANCE_PX:
            failures.append(f'read {kind} {value} at {centre.round()}: no such label there')
        else:
            matched[i] = error
    print(f'{address}: camera at ({camera[0]:.3f}, {camera[1]:.3f}, {camera[2]:.3f}), '
          f'yaw {camera[3]:.3f}')
    targets = [label for label in everything if label[3] == address]
    shown = [i for i, (label, _) in enumerate(in_view) if label[3] == address]
    if len(shown) != len(targets):
        failures.append(f'{len(targets) - len(shown)} labels of {address} out of the view')
    for i in shown:
        (kind, value, name, _, centre, visible), _ = in_view[i]
        blocked = occluded(camera, centre, boxes)
        state = f'read, {matched[i]:.1f} px from its truth pose' if i in matched else 'not read'
        print(f'  {name:<16} truth visible={visible}, line of sight '
              f'{"blocked" if blocked else "clear"}: {state}')
        if (i in matched) == blocked:
            failures.append(f'{name}: {state}, line of sight {"blocked" if blocked else "clear"}')
        if not visible and not blocked:
            failures.append(f'{name}: truth.db says hidden, but this camera has a clear line')
    others = [i for i in matched if in_view[i][0][3] != address]
    print(f'  also read {len(others)} labels of other locations, where truth.db puts them')
    for failure in failures:
        print(f'  FAIL {failure}')
    image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    for i in shown:
        cv2.circle(image, tuple(int(v) for v in in_view[i][1]), TOLERANCE_PX, (255, 160, 0), 2)
    for kind, value, centre in found:
        cv2.putText(image, value, (int(centre[0]) - 50, int(centre[1]) - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 160, 0), 2)
    cv2.imwrite(image_path, cv2.resize(image, (WIDTH // 2, HEIGHT // 2)),
                [cv2.IMWRITE_JPEG_QUALITY, 85])
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument('scenario_dir')
    parser.add_argument('addresses', nargs='+', help='locations to look at, e.g. B01-01')
    parser.add_argument('--out', required=True, help='directory for gazebo.log and the frames')
    args = parser.parse_args()
    if os.environ.get('NIGHTCOUNT_ENV') != '1':
        raise SystemExit('run inside scripts/shell.sh')
    refuse_if_simulating()
    db = sqlite3.connect(os.path.join(args.scenario_dir, 'truth.db'))
    everything = labels(db)
    boxes = [((x, y, z), (sx, sy, sz)) for x, y, z, sx, sy, sz in db.execute(
        'SELECT x, y, z, size_x, size_y, size_z FROM occluders')]
    cameras = [camera_for(db, a) for a in args.addresses]
    os.makedirs(args.out, exist_ok=True)
    started = time.monotonic()
    latest = {}
    render(args.scenario_dir, [camera_model(i, c) for i, c in enumerate(cameras)],
           os.path.join(args.out, 'gazebo.log'), 1, latest.__setitem__)
    frames = [latest[i] for i in range(len(cameras))]
    print(f'{len(frames)} frames in {time.monotonic() - started:.1f} s wall')
    failures = [f for a, c, rgb in zip(args.addresses, cameras, frames)
                for f in check(a, c, rgb, everything, boxes, os.path.join(args.out, f'{a}.jpg'))]
    print(f'{len(args.addresses)} locations checked, {len(failures)} failures')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
