from types import SimpleNamespace

import numpy as np

from nightcount_perception.codes import Code
from nightcount_perception.label_detector import crop_name


def test_two_labels_of_one_sku_in_a_frame_get_two_crops():
    stamp = SimpleNamespace(sec=61, nanosec=200000000)
    square = np.array([[0, 0], [40, 0], [40, 40], [0, 40]], float)
    left = Code('qr', 'SKU-0012', square + [100, 300], 0.1086, 21)
    right = Code('qr', 'SKU-0012', square + [900, 300], 0.1086, 21)
    names = {crop_name(stamp, 'mast_camera_2', c) for c in (left, right)}
    assert names == {'61.200000000_mast_camera_2_qr_SKU-0012_120x320.jpg',
                     '61.200000000_mast_camera_2_qr_SKU-0012_920x320.jpg'}
