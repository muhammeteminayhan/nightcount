"""Render chosen range poses and save their first frame, with what the detectors read."""
import sqlite3
import sys

import cv2

sys.path.insert(0, '/home/eminayhan/nightcount/scripts')
from check_scene_labels import camera_model, project, read, render  # noqa: E402
from measure_label_range import poses, robot_camera, targets  # noqa: E402

G = '/tmp/claude-1000/s/733787895314/scratchpad/gen/s001'
OUT = '/tmp/claude-1000/s/733787895314/scratchpad/range/look'
want = [(0, 0.75, 75), (0, 1.0, 75), (0, 0.5, 75), (0, 1.25, 60), (1, 1.0, 45), (1, 1.5, 0)]
db = sqlite3.connect(f'{G}/truth.db')
tg = targets(db, 'A05-01', 2)
jobs = []
for ti, r, th in want:
    pose = next(p for rr, tt, p in poses(tg[ti]) if (rr, tt) == (r, th))
    jobs.append((tg[ti], r, th, pose))
xml, spec = robot_camera()


def on_frame(i, rgb):
    t, r, th, pose = jobs[i]
    centre = project(pose, t[3], spec['width'], spec['height'], spec['hfov'])
    found = read(rgb)
    print(t[0], r, th, 'centre', centre.round(1), 'read', [(k, v, c.round(1)) for k, v, c in found])
    cv2.imwrite(f'{OUT}/{t[1]}_{r}_{th}.png', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))


render(G, [camera_model(i, j[3], xml, 2) for i, j in enumerate(jobs)], f'{OUT}/gazebo.log', 1,
       on_frame)
