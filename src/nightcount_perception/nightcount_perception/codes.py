"""
Read location markers (ArUco) and pallet labels (QR) in an image, and locate each one.

A code's four corners in the image and its printed size give its pose in the camera's optical
frame (cv2.solvePnP with IPPE, made for planar targets). The sizes come from the
label specification the warehouse prints to; nightcount_sim/labels.py and scene.py print it:
a location marker plate of 0.10 m holds a 6-cell marker inside one white cell of quiet zone,
a pallet label plate of 0.15 m holds a QR code (error correction M) inside four white modules.
"""
from dataclasses import dataclass
from functools import lru_cache
import math

import cv2
import numpy as np
from pyzbar.pyzbar import decode, ZBarSymbol
import qrcode

ARUCO_DICTIONARY = 'DICT_4X4_100'
MARKER_PLATE, MARKER_CELLS, MARKER_QUIET = 0.10, 6, 1     # m, cells across, quiet cells a side
QR_PLATE, QR_QUIET = 0.15, 4                              # m, quiet modules a side
# The fewest pixels per marker cell / per QR module at which the robot camera still read a
# code (docs/03-perception.md, from results/phase3/range-20261231-051142).
MIN_PX_PER_UNIT = {'aruco': 3.0, 'qr': 1.8}


@dataclass
class Code:
    kind: str             # 'aruco' or 'qr'
    value: str            # marker id, or the QR code's text
    corners: np.ndarray   # 4 x 2 pixels: top left, top right, bottom right, bottom left
    side: float           # m, side of the code itself, quiet zone excluded
    units: int            # cells or modules along a side


@dataclass
class Sighting:
    code: Code
    position: np.ndarray  # m, centre of the code in the camera's optical frame
    normal: np.ndarray    # unit vector out of the code's face, optical frame
    distance: float       # m
    angle: float          # rad, between the face normal and the line of sight
    px_per_unit: float    # pixels per cell or module along the code's shortest side
    reprojection: float   # px, RMS distance of the corners from the fitted pose's
    score: float          # 0-1, px_per_unit against the read threshold


def aruco_dictionary(name=ARUCO_DICTIONARY):
    return cv2.aruco.Dictionary_get(getattr(cv2.aruco, name))


@lru_cache(maxsize=None)
def qr_modules(text):
    """Modules across the QR code that labels.py prints for this text."""
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    code.add_data(text)
    code.make(fit=True)
    return code.modules_count


def order_corners(points):
    """Four image points (y down) sorted clockwise from the top left."""
    p = np.asarray(points, np.float64).reshape(4, 2)
    centre = p.mean(axis=0)
    p = p[np.argsort(np.arctan2(p[:, 1] - centre[1], p[:, 0] - centre[0]))]
    return np.roll(p, -int(np.argmin(p.sum(axis=1))), axis=0)


def find_codes(gray, dictionary):
    """Every ArUco marker and QR code read in a grayscale image."""
    found = []
    parameters = cv2.aruco.DetectorParameters_create()
    parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    corners, ids, _ = cv2.aruco.detectMarkers(gray, dictionary, parameters=parameters)
    marker_side = MARKER_PLATE * MARKER_CELLS / (MARKER_CELLS + 2 * MARKER_QUIET)
    for c, i in zip(corners, [] if ids is None else ids.ravel()):
        found.append(Code('aruco', str(int(i)), order_corners(c), marker_side, MARKER_CELLS))
    for symbol in decode(gray, symbols=[ZBarSymbol.QRCODE]):
        points = np.array([(p.x, p.y) for p in symbol.polygon], np.float32)
        if len(points) != 4:   # zbar outlines a distorted code with more points
            points = cv2.boxPoints(cv2.minAreaRect(points))
        text = symbol.data.decode()
        modules = qr_modules(text)
        found.append(Code('qr', text, order_corners(points),
                          QR_PLATE * modules / (modules + 2 * QR_QUIET), modules))
    return found


def square(side):
    """
    Return a square's corners in its own frame (x right, y down, z into its face).

    They come in order_corners' order. This frame coincides with the optical frame of a camera
    that looks straight at the code. In OpenCV 4.5.4, IPPE_SQUARE's frame (y up) is turned by
    exactly pi about x in that view, and the solver then returned the identity rotation, its
    corners 60 px off (test_codes.py).
    """
    h = side / 2
    return np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], np.float64)


def locate(code, camera_matrix, distortion=None):
    """Return the code's pose in the optical frame, or None if solvePnP finds none."""
    distortion = np.zeros(5) if distortion is None else np.asarray(distortion, np.float64)
    corners = code.corners.astype(np.float64)
    ok, rvec, tvec = cv2.solvePnP(square(code.side), corners, camera_matrix, distortion,
                                  flags=cv2.SOLVEPNP_IPPE)
    if not ok:
        return None
    rotation, _ = cv2.Rodrigues(rvec)
    position, normal = tvec.ravel(), -rotation[:, 2]
    distance = float(np.linalg.norm(position))
    angle = math.acos(min(1.0, abs(float(normal @ position)) / distance))
    projected, _ = cv2.projectPoints(square(code.side), rvec, tvec, camera_matrix, distortion)
    reprojection = float(np.sqrt(np.mean(np.sum((projected.reshape(4, 2) - corners) ** 2, 1))))
    sides = np.linalg.norm(corners - np.roll(corners, -1, axis=0), axis=1)
    px_per_unit = float(sides.min()) / code.units
    score = min(1.0, px_per_unit / (2 * MIN_PX_PER_UNIT[code.kind]))
    return Sighting(code, position, normal, distance, angle, px_per_unit, reprojection, score)
