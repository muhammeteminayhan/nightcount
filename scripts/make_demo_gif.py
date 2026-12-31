#!/usr/bin/env python3
"""
Make the README's demo GIF: the robot moves east along an aisle and the mast cameras' frames
show what label_detector's reader finds in them (ArUco location labels and QR pallet labels).

With the simulation running headless on a scenario's world (scripts/shell.sh):
    ros2 launch nightcount_sim sim.launch.py headless:=true world:=<scenario>/world.sdf
    python3 scripts/make_demo_gif.py <scenario dir> assets/demo.gif [--aisle 1] [--bays 3]

The robot is placed by Gazebo's set_pose service at each step (no navigation), so the frames do
not depend on Nav2. Codes are read on the full 1280x960 frames with codes.find_codes, as in
label_detector; addresses come from the scenario's ERP (marker id -> address).
"""
import argparse
import os
import sqlite3
import subprocess
import time

import cv2
from nightcount_mission.coverage import aisle_racks
from nightcount_perception.codes import aruco_dictionary, find_codes
from nightcount_sim.warehouse import build, load_layout
import numpy as np
from PIL import Image as PILImage
import rclpy
from rclpy.node import Node
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Image

CAMERAS = ('mast_camera_3', 'mast_camera_2', 'mast_camera_1')   # top to bottom: levels 3, 2, 1
ARUCO, QR = (224, 125, 37), (48, 114, 244)                      # BGR: #257de0, #f47230
TILE = (360, 270)


class Frames(Node):
    def __init__(self):
        super().__init__('demo_frames')
        self.images, self.now = {}, 0.0
        self.create_subscription(Clock, '/clock', self.on_clock, 10)
        for name in CAMERAS:
            self.create_subscription(Image, f'/{name}/image_raw', self.on_image(name), 2)

    def on_clock(self, msg):
        self.now = msg.clock.sec + msg.clock.nanosec * 1e-9

    def on_image(self, name):
        def callback(msg):
            rgb = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)
            self.images[name] = (msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9,
                                 cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        return callback

    def fresh(self, after, timeout=60.0):
        """Return one frame per camera, each stamped after `after` (sim time)."""
        end = time.time() + timeout
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.05)
            if all(self.images.get(c, (-1,))[0] > after for c in CAMERAS):
                return [self.images[c][1] for c in CAMERAS]
        raise RuntimeError(f'no fresh frames after sim time {after}')


def set_pose(x, y):
    request = f'name: "waffle_pi", position: {{x: {x}, y: {y}, z: 0.01}}, orientation: {{w: 1}}'
    subprocess.run(['ign', 'service', '-s', '/world/warehouse/set_pose', '--reqtype',
                    'ignition.msgs.Pose', '--reptype', 'ignition.msgs.Boolean', '--timeout',
                    '5000', '--req', request], check=True, capture_output=True)


def annotate(frame, addresses, dictionary, level):
    scale = TILE[0] / frame.shape[1]
    tile = cv2.resize(frame, TILE, interpolation=cv2.INTER_AREA)
    for code in find_codes(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), dictionary):
        colour = ARUCO if code.kind == 'aruco' else QR
        text = addresses.get(code.value, code.value) if code.kind == 'aruco' else code.value
        corners = (code.corners * scale).astype(np.int32)
        cv2.polylines(tile, [corners], True, colour, 2, cv2.LINE_AA)
        x, y = corners[:, 0].min(), corners[:, 1].min() - 6
        (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        cv2.rectangle(tile, (x - 2, y - h - 4), (x + w + 2, y + 3), colour, -1)
        cv2.putText(tile, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1,
                    cv2.LINE_AA)
    cv2.putText(tile, f'level {level} camera', (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (255, 255, 255), 1, cv2.LINE_AA)
    return tile


def floor_plan(warehouse, x, y, height, seen_rack, width=250):
    """A top view of the warehouse with the robot, as tall as the camera column."""
    inner = warehouse.inner
    scale = min((width - 30) / (inner.x_max - inner.x_min),
                (height - 40) / (inner.y_max - inner.y_min))
    top = height - 30 - (inner.y_max - inner.y_min) * scale   # plan at the top
    plan = np.full((height, width, 3), 255, np.uint8)

    def px(wx, wy):
        return int(20 + (wx - inner.x_min) * scale), int(height - top - (wy - inner.y_min) * scale)
    cv2.rectangle(plan, px(inner.x_min, inner.y_min), px(inner.x_max, inner.y_max),
                  (153, 153, 153), 1)
    for rack in warehouse.racks:
        r = rack.footprint
        cv2.rectangle(plan, px(r.x_min, r.y_min), px(r.x_max, r.y_max), (210, 210, 210), -1)
        left, mid = px(r.x_min, (r.y_min + r.y_max) / 2)
        cv2.putText(plan, rack.name, (left - 14, mid + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                    (102, 102, 102), 1, cv2.LINE_AA)
    cv2.arrowedLine(plan, px(x, y), px(x + 1.5, y), (25, 25, 25), 2, cv2.LINE_AA,
                    tipLength=0.45)
    cv2.circle(plan, px(x, y), 5, (25, 25, 25), -1, cv2.LINE_AA)
    _, bottom = px(inner.x_min, inner.y_min)
    lines = [(None, 'Robot driving east in aisle 1;'), (None, 'its mast cameras look left,'),
             (None, f'at rack {seen_rack}, one per level.'), (None, ''),
             (ARUCO, 'location label (ArUco):'), (None, '   its address'),
             (QR, 'pallet label (QR):'), (None, '   its SKU')]
    for i, (colour, text) in enumerate(lines):
        ty = bottom + 40 + 22 * i
        if colour:
            cv2.rectangle(plan, (20, ty - 10), (32, ty + 2), colour, -1)
        cv2.putText(plan, text, (40 if colour else 20, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (25, 25, 25), 1, cv2.LINE_AA)
    return plan


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('scenario')
    p.add_argument('out')
    p.add_argument('--aisle', type=int, default=1)
    p.add_argument('--bays', type=int, default=3, help='bays of the aisle to drive past')
    p.add_argument('--step', type=float, default=0.12, help='m between frames')
    p.add_argument('--layout', default=os.path.join(
        os.environ.get('NIGHTCOUNT_ROOT', '.'), 'src', 'nightcount_sim', 'config',
        'warehouse_layout.yaml'))
    a = p.parse_args()
    layout = load_layout(a.layout)
    warehouse = build(layout)
    aisle = warehouse.aisles[a.aisle - 1]
    south, north = aisle_racks(warehouse, aisle)
    y = (aisle.y_min + aisle.y_max) / 2
    x_end = aisle.x_min + a.bays * layout['rack']['bay_pitch']
    db = sqlite3.connect(os.path.join(a.scenario, 'erp.db'))
    addresses = {str(m): ad for ad, m in db.execute('SELECT address, marker_id FROM locations')}
    dictionary = aruco_dictionary()
    rclpy.init()
    node = Frames()
    frames = []
    for x in np.arange(aisle.x_min - 0.6, x_end, a.step):
        set_pose(round(float(x), 3), round(y, 3))
        node.fresh(after=node.now + 0.05)          # let the move reach the renderer
        tiles = node.fresh(after=node.now + 0.05)
        column = np.vstack([annotate(t, addresses, dictionary, 3 - i)
                            for i, t in enumerate(tiles)])
        frame = np.hstack([floor_plan(warehouse, x, y, column.shape[0], north.name), column])
        frames.append(PILImage.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
        print(f'x {x:.2f} m: frame {len(frames)}', flush=True)
    frames[len(frames) // 2].save(os.path.splitext(a.out)[0] + '.png')   # a still, to check
    palette = frames[len(frames) // 2].quantize(colors=128, method=PILImage.MEDIANCUT)
    frames = [f.quantize(palette=palette, dither=0) for f in frames]   # 0: no dithering
    frames[0].save(a.out, save_all=True, append_images=frames[1:], duration=110, loop=0,
                   optimize=True)
    print(f'{a.out}: {len(frames)} frames, {os.path.getsize(a.out) / 1e6:.1f} MB, rack '
          f'{north.name} on the left, driving east')
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
