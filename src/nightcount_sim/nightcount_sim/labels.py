"""
Label textures, as PNG bytes: ArUco markers for location addresses, QR codes for pallet SKUs.

Each texture covers its whole label plate, quiet zone included: one white cell around an
ArUco marker, four white modules around a QR code. In Gazebo Fortress (ogre2) a texture on the
+x face of a thin box shows unmirrored and upright to a camera looking at that face; the scene
writer turns each label's +x axis towards the aisle.
"""
import io

import cv2
import numpy as np
import qrcode

ARUCO_DICTIONARY = 'DICT_4X4_100'  # 4x4 bits: the largest cells for a given label size
CELL_PX = 40


def aruco_dictionary():
    return cv2.aruco.Dictionary_get(getattr(cv2.aruco, ARUCO_DICTIONARY))


def aruco_png(marker_id):
    """Return the PNG of one ArUco marker with a one-cell white quiet zone (8 x 8 cells)."""
    if not 0 <= marker_id < 100:
        raise ValueError(f'{ARUCO_DICTIONARY} has ids 0-99, not {marker_id}')
    marker = cv2.aruco.drawMarker(aruco_dictionary(), marker_id, 6 * CELL_PX)
    canvas = np.full((8 * CELL_PX, 8 * CELL_PX), 255, np.uint8)
    canvas[CELL_PX:7 * CELL_PX, CELL_PX:7 * CELL_PX] = marker
    ok, data = cv2.imencode('.png', canvas)
    if not ok:
        raise RuntimeError(f'could not encode marker {marker_id}')
    return data.tobytes()


def qr_png(text):
    """Return the PNG of a QR code for text, with the standard four-module quiet zone."""
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10,
                         border=4)
    code.add_data(text)
    code.make(fit=True)
    buffer = io.BytesIO()
    code.make_image(fill_color='black', back_color='white').save(buffer, format='PNG')
    return buffer.getvalue()
