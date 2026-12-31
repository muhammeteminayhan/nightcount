"""Tests for codes.py on synthetic images: label textures warped into a pinhole camera's view."""
import math

import cv2
import numpy as np
import pytest
import qrcode

from nightcount_perception.codes import (aruco_dictionary, find_codes, locate, MARKER_PLATE,
                                         order_corners, QR_PLATE, qr_modules)

WIDTH, HEIGHT, HFOV = 1280, 960, 1.085595     # a mast camera (nightcount_sim/mast.py)
F = WIDTH / 2 / math.tan(HFOV / 2)
K = np.array([[F, 0, WIDTH / 2], [0, F, HEIGHT / 2], [0, 0, 1]])


def marker_texture(marker_id, cell=40):
    canvas = np.full((8 * cell, 8 * cell), 255, np.uint8)
    canvas[cell:7 * cell, cell:7 * cell] = cv2.aruco.drawMarker(aruco_dictionary(), marker_id,
                                                                6 * cell)
    return canvas


def qr_texture(text):
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10,
                         border=4)
    code.add_data(text)
    code.make(fit=True)
    return np.array(code.make_image(fill_color='black', back_color='white').convert('L'))


def plate_rotation(yaw):
    """Plate axes (x right, y up, z out of the face) in the optical frame, turned by yaw."""
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, 0, -s], [0, -1, 0], [-s, 0, -c]])


def draw(image, texture, plate, centre, yaw=0.0):
    """Warp a plate's texture into the image, its centre at `centre` in the optical frame."""
    h, w = texture.shape
    to_plate = np.array([[plate / w, 0, -plate / 2], [0, -plate / h, plate / 2], [0, 0, 1]])
    rotation = plate_rotation(yaw)
    homography = K @ np.column_stack([rotation[:, 0], rotation[:, 1], centre]) @ to_plate
    mask = cv2.warpPerspective(np.full_like(texture, 255), homography, (WIDTH, HEIGHT))
    warped = cv2.warpPerspective(texture, homography, (WIDTH, HEIGHT))
    image[mask > 127] = warped[mask > 127]
    return image


def background():
    return np.full((HEIGHT, WIDTH), 110, np.uint8)


def test_order_corners_starts_top_left_and_runs_clockwise():
    square = [(10, 10), (20, 10), (20, 20), (10, 20)]
    shuffled = [square[2], square[0], square[3], square[1]]
    assert order_corners(shuffled).tolist() == [list(map(float, p)) for p in square]


def test_qr_modules_of_a_sku():
    assert qr_modules('SKU-0017') == 21


def test_marker_head_on():
    image = draw(background(), marker_texture(12), MARKER_PLATE, np.array([0.0, 0.0, 1.3]))
    codes = find_codes(image, aruco_dictionary())
    assert [(c.kind, c.value) for c in codes] == [('aruco', '12')]
    seen = locate(codes[0], K)
    assert np.allclose(seen.position, [0, 0, 1.3], atol=0.01)
    assert seen.angle < math.radians(2)
    assert seen.px_per_unit == pytest.approx(F * 0.0125 / 1.3, rel=0.05)
    assert seen.score == 1.0


@pytest.mark.parametrize('yaw_deg', [0, 30, -45])
def test_qr_label_turned(yaw_deg):
    centre = np.array([0.2, -0.1, 1.3])
    image = draw(background(), qr_texture('SKU-0017'), QR_PLATE, centre, math.radians(yaw_deg))
    codes = find_codes(image, aruco_dictionary())
    assert [(c.kind, c.value) for c in codes] == [('qr', 'SKU-0017')]
    seen = locate(codes[0], K)
    assert np.allclose(seen.position, centre, atol=0.02)
    line_of_sight = centre / np.linalg.norm(centre)
    true_angle = math.acos(abs(plate_rotation(math.radians(yaw_deg))[:, 2] @ line_of_sight))
    assert math.degrees(seen.angle) == pytest.approx(math.degrees(true_angle), abs=3)


def test_marker_and_label_in_one_image():
    image = draw(background(), marker_texture(21), MARKER_PLATE, np.array([0.0, 0.25, 1.25]))
    image = draw(image, qr_texture('SKU-0036'), QR_PLATE, np.array([0.0, -0.24, 1.28]))
    codes = sorted(find_codes(image, aruco_dictionary()), key=lambda c: c.kind)
    assert [(c.kind, c.value) for c in codes] == [('aruco', '21'), ('qr', 'SKU-0036')]
    marker, label = (locate(c, K) for c in codes)
    assert marker.position[1] > label.position[1]   # optical y points down: marker is lower
