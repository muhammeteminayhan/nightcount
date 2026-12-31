"""Tests for the label textures: every marker and every SKU label decodes to what it encodes."""
import cv2
import numpy as np
import pytest
from pyzbar.pyzbar import decode

from nightcount_sim.labels import aruco_dictionary, aruco_png, CELL_PX, qr_png


def image(png):
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)


def test_every_location_marker_decodes_to_its_id():
    for marker_id in range(100):
        _, ids, _ = cv2.aruco.detectMarkers(image(aruco_png(marker_id)), aruco_dictionary())
        assert ids is not None and ids.ravel().tolist() == [marker_id]


def test_marker_has_a_white_quiet_zone_of_one_cell():
    gray = image(aruco_png(7))
    assert gray.shape == (8 * CELL_PX, 8 * CELL_PX)
    border = np.concatenate([gray[:CELL_PX].ravel(), gray[-CELL_PX:].ravel(),
                             gray[:, :CELL_PX].ravel(), gray[:, -CELL_PX:].ravel()])
    assert border.min() == 255


def test_marker_ids_outside_the_dictionary_are_refused():
    with pytest.raises(ValueError):
        aruco_png(100)


def test_every_sku_label_decodes_to_its_sku():
    for i in range(1, 41):
        sku = f'SKU-{i:04d}'
        assert [code.data.decode() for code in decode(image(qr_png(sku)))] == [sku]


def test_labels_are_the_same_bytes_every_time():
    assert aruco_png(42) == aruco_png(42)
    assert qr_png('SKU-0042') == qr_png('SKU-0042')
