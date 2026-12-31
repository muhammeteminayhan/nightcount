"""
Read location markers and pallet labels in the mast cameras' images, and place them in the map.

    ros2 run nightcount_perception label_detector --ros-args -p use_sim_time:=true \
        -p out_dir:=log/run -p target_frame:=map

For every code read in a frame: its value, its pose in the camera's optical frame (codes.py),
its position and face normal in target_frame (tf2, at the image's stamp), a 0-1 score, and a
crop of the image around it. Each sighting is published as a vision_msgs/Detection3D on
/detections (class_id: aruco or qr, id: the value) and, with out_dir set, appended to
out_dir/sightings.jsonl with its crop in out_dir/crops/; "map" holds the position in
target_frame, which "frame" names.

An image callback never waits for tf2: waiting there held up the very callbacks that bring the
transforms in, and most sightings went unplaced. A sighting waits in a queue instead until its
transform has arrived; if none has GIVE_UP seconds (sim time) after its stamp, it is logged with
"map": null and not published. It cannot be placed, but it is not lost either.
"""
from collections import deque
import json
import os
import re

import cv2
from geometry_msgs.msg import Pose
import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo, Image
from tf2_ros import Buffer, TransformListener
from vision_msgs.msg import Detection3D, Detection3DArray, ObjectHypothesisWithPose

from nightcount_perception.codes import aruco_dictionary, find_codes, locate

CROP_MARGIN = 0.6   # of the code's size in pixels, on every side
GIVE_UP = 2.0       # s of sim time to wait for a sighting's transform


def rotation_matrix(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def crop_name(stamp, camera, code):
    """
    Name a sighting's crop file: stamp, camera, code, and where the code is in the image.

    The pixel centre keeps two labels of one SKU in the same frame apart.
    """
    u, v = code.corners.mean(axis=0).round().astype(int)
    value = re.sub(r'[^A-Za-z0-9-]', '_', code.value)
    return f'{stamp.sec}.{stamp.nanosec:09d}_{camera}_{code.kind}_{value}_{u}x{v}.jpg'


class LabelDetector(Node):

    def __init__(self):
        super().__init__('label_detector')
        cameras = self.declare_parameter(
            'cameras', ['mast_camera_1', 'mast_camera_2', 'mast_camera_3']).value
        self.target = self.declare_parameter('target_frame', 'map').value
        self.out_dir = self.declare_parameter('out_dir', '').value
        self.dictionary = aruco_dictionary(self.declare_parameter(
            'dictionary', 'DICT_4X4_100').value)
        self.tf = Buffer(node=self)
        self.listener = TransformListener(self.tf, self)
        self.pending = deque()   # (frame, stamp, optical position, optical normal, record, side)
        self.create_timer(0.1, self.place_pending)
        self.publisher = self.create_publisher(Detection3DArray, 'detections', 10)
        self.intrinsics, self.subscriptions_ = {}, []
        for camera in cameras:
            self.subscriptions_.append(self.create_subscription(
                CameraInfo, f'{camera}/camera_info', self._info(camera), 1))
            self.subscriptions_.append(self.create_subscription(
                Image, f'{camera}/image_raw', self._image(camera), 2))
        self.log = None
        if self.out_dir:
            os.makedirs(os.path.join(self.out_dir, 'crops'), exist_ok=True)
            self.log = open(os.path.join(self.out_dir, 'sightings.jsonl'), 'a')
        self.frames = self.sightings = self.unplaced = 0
        self.get_logger().info(f'reading {", ".join(cameras)} into {self.target}, '
                               f'log: {self.out_dir or "none"}')

    def _info(self, camera):
        def callback(msg):
            self.intrinsics[camera] = (np.array(msg.k).reshape(3, 3), np.array(msg.d))
        return callback

    def _image(self, camera):
        def callback(msg):
            if camera in self.intrinsics:
                self.process(camera, msg)
        return callback

    def process(self, camera, msg):
        rgb = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        self.frames += 1
        for code in find_codes(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), self.dictionary):
            seen = locate(code, *self.intrinsics[camera])
            if seen is None:
                continue
            record = {
                'stamp': round(stamp, 3), 'camera': camera, 'kind': code.kind,
                'value': code.value, 'corners': code.corners.round(1).tolist(),
                'optical': seen.position.round(4).tolist(), 'frame': self.target,
                'map': None, 'map_normal': None,
                'distance': round(seen.distance, 3), 'angle_deg': round(np.degrees(seen.angle), 1),
                'px_per_unit': round(seen.px_per_unit, 2),
                'reprojection_px': round(seen.reprojection, 2), 'score': round(seen.score, 3),
                'crop': self.save_crop(rgb, code, crop_name(msg.header.stamp, camera, code))}
            self.sightings += 1
            self.pending.append((msg.header.frame_id, msg.header.stamp, seen.position,
                                 seen.normal, record, code.side))
        self.place_pending()

    def place_pending(self, give_up_all=False):
        """Place every queued sighting whose transform has arrived; log the ones too late."""
        now, waiting = self.get_clock().now(), deque()
        out = Detection3DArray()
        out.header.stamp, out.header.frame_id = now.to_msg(), self.target
        while self.pending:
            frame, stamp, point, normal, record, side = item = self.pending.popleft()
            when = Time.from_msg(stamp)
            if self.tf.can_transform(self.target, frame, when):
                t = self.tf.lookup_transform(self.target, frame, when)
                rotation = rotation_matrix(t.transform.rotation)
                shift = t.transform.translation
                position = rotation @ point + [shift.x, shift.y, shift.z]
                record['map'] = position.round(4).tolist()
                record['map_normal'] = (rotation @ normal).round(3).tolist()
                out.detections.append(self.detection(out.header, record, position, side))
                out.detections[-1].header.stamp = stamp   # the image's, not the array's
            elif give_up_all or now - when > Duration(seconds=GIVE_UP):
                self.unplaced += 1
                if not give_up_all:   # at shutdown the logger has no context left
                    self.get_logger().warn(f'no transform from {frame} at {record["stamp"]} s',
                                           throttle_duration_sec=10)
            else:
                waiting.append(item)
                continue
            if self.log:
                self.log.write(json.dumps(record) + '\n')
        self.pending = waiting
        if self.log:
            self.log.flush()
        if out.detections:
            self.publisher.publish(out)

    def save_crop(self, rgb, code, name):
        if not self.out_dir:
            return None
        lo, hi = code.corners.min(axis=0), code.corners.max(axis=0)
        margin = CROP_MARGIN * (hi - lo).max()
        (x0, y0), (x1, y1) = (np.maximum(lo - margin, 0).astype(int),
                              np.minimum(hi + margin, rgb.shape[1::-1]).astype(int))
        cv2.imwrite(os.path.join(self.out_dir, 'crops', name),
                    cv2.cvtColor(rgb[y0:y1, x0:x1], cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        return f'crops/{name}'

    @staticmethod
    def detection(header, record, position, side):
        d = Detection3D()
        d.header.frame_id, d.header.stamp, d.id = header.frame_id, header.stamp, record['value']
        hypothesis = ObjectHypothesisWithPose()
        hypothesis.hypothesis.class_id = record['kind']
        hypothesis.hypothesis.score = record['score']
        pose = Pose()
        pose.position.x, pose.position.y, pose.position.z = (float(v) for v in position)
        hypothesis.pose.pose = pose
        d.results.append(hypothesis)
        d.bbox.center = pose
        d.bbox.size.y = d.bbox.size.z = side
        return d


def main(args=None):
    rclpy.init(args=args)
    node = LabelDetector()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.place_pending(give_up_all=True)
        # After Ctrl-C the logger's context is gone: print instead.
        print(f'label_detector: {node.frames} frames, {node.sightings} sightings, '
              f'{node.unplaced} without a transform', flush=True)
        if node.log:
            node.log.close()
        node.destroy_node()
        rclpy.try_shutdown()
