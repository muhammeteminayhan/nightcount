#!/usr/bin/env python3
"""
Save one frame of each mast camera and list the codes read in it.

    scripts/shell.sh python3 scripts/grab_mast_frames.py <out dir> [truth.db]

With the simulation running (sim.launch.py mast:=true). Skips two frames for the renderer to
settle, then saves the next frame of every camera as <out dir>/<camera>.jpg, with what OpenCV's
ArUco detector and zbar read in it. Given a truth.db, also names the location of each marker.
"""
import os
import sqlite3
import sys
import time

import cv2
import numpy as np
import rclpy
from sensor_msgs.msg import Image

from check_scene_labels import read, SETTLE
from nightcount_sim.mast import CAMERAS


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    address = {}
    if len(sys.argv) > 2:
        db = sqlite3.connect(sys.argv[2])
        address = {str(m): a for m, a in db.execute('SELECT marker_id, address FROM locations')}
    rclpy.init()
    node = rclpy.create_node('grab_mast_frames')
    count, frames = {name: 0 for name, _ in CAMERAS}, {}

    def keep(name):
        def callback(msg):
            count[name] += 1
            if count[name] == SETTLE + 1:
                frames[name] = (msg.header.frame_id, msg.width, msg.height, np.frombuffer(
                    msg.data, np.uint8).reshape(msg.height, msg.width, 3).copy())
        return callback
    subs = [node.create_subscription(Image, f'/{name}/image_raw', keep(name), 1)  # noqa: F841
            for name, _ in CAMERAS]
    end = time.monotonic() + 60
    while len(frames) < len(CAMERAS) and time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.5)
    node.destroy_node()
    rclpy.shutdown()
    for name, height in CAMERAS:
        if name not in frames:
            print(f'{name}: no frame within 60 s')
            continue
        frame_id, width, rows, rgb = frames[name]
        codes = [f'marker {v} ({address.get(v, "?")})' if k == 'aruco' else f'QR {v}'
                 for k, v, _ in sorted(read(rgb), key=lambda c: (c[0], c[2][0]))]
        cv2.imwrite(os.path.join(out, f'{name}.jpg'),
                    cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), (width // 2, rows // 2)),
                    [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(f'{name} ({height} m, frame {frame_id}, {width} x {rows}): read {len(codes)}: '
              f'{", ".join(codes) or "nothing"}')
    return 0 if len(frames) == len(CAMERAS) else 1


if __name__ == '__main__':
    sys.exit(main())
