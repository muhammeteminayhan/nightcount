"""Spike: save one image from /label_cam and run ArUco and QR detection on it."""
import sys

import cv2
from pyzbar.pyzbar import decode
import numpy as np
import rclpy
from sensor_msgs.msg import Image

rclpy.init()
node = rclpy.create_node('spike_grab')
frames = []
node.create_subscription(Image, '/label_cam', frames.append, 1)
while len(frames) < 3 and rclpy.ok():   # skip the first frames, rendering may still settle
    rclpy.spin_once(node, timeout_sec=1.0)
msg = frames[-1]
rgb = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)
gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
cv2.imwrite(sys.argv[1], cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
_, ids, rejected = cv2.aruco.detectMarkers(gray, cv2.aruco.Dictionary_get(cv2.aruco.DICT_4X4_100))
print('encoding', msg.encoding, msg.width, msg.height)
print('aruco ids:', None if ids is None else ids.ravel().tolist(), 'rejected:', len(rejected))
print('aruco ids, mirrored image:', (lambda r: None if r[1] is None else r[1].ravel().tolist())(
    cv2.aruco.detectMarkers(cv2.flip(gray, 1), cv2.aruco.Dictionary_get(cv2.aruco.DICT_4X4_100))))
print('qr:', [d.data for d in decode(gray)], 'mirrored:', [d.data for d in decode(cv2.flip(gray, 1))])
