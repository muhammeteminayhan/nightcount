"""Spike: write an ArUco marker and a QR code as PNG textures with a white quiet zone."""
import sys

import cv2
import numpy as np
import qrcode

out = sys.argv[1]
dictionary = cv2.aruco.Dictionary_get(cv2.aruco.DICT_4X4_100)
cell = 40
marker = cv2.aruco.drawMarker(dictionary, 7, 6 * cell)        # 4x4 bits + black border = 6 cells
canvas = np.full((8 * cell, 8 * cell), 255, np.uint8)         # 1 white cell around it
canvas[cell:7 * cell, cell:7 * cell] = marker
cv2.imwrite(f'{out}/aruco_7.png', canvas)

qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
qr.add_data('SKU-0042')
qr.make(fit=True)
qr.make_image(fill_color='black', back_color='white').save(f'{out}/qr_sku_0042.png')
print(canvas.shape, 'qr version', qr.version)
