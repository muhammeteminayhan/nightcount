"""Label spike: detect in each saved frame, and measure the marker plate's white quiet zone."""
import cv2
import numpy as np
from pyzbar.pyzbar import decode

d = cv2.aruco.Dictionary_get(cv2.aruco.DICT_4X4_100)
frames = {name: cv2.cvtColor(cv2.imread(name), cv2.COLOR_BGR2GRAY)
          for name in ('spike.png', 'spike_amb.png', 'spike_rel.png')}
corners, ids, _ = cv2.aruco.detectMarkers(frames['spike_amb.png'], d)
quad = corners[0].reshape(4, 2)                    # the 6 x 6 cell marker, in spike_amb.png
centre = quad.mean(axis=0)
plate = (quad - centre) * 8 / 6 + centre           # with the one-cell quiet zone: 8 x 8 cells
inner, outer = (np.zeros_like(frames['spike.png']) for _ in range(2))
cv2.fillConvexPoly(outer, plate.round().astype(np.int32), 1)
cv2.fillConvexPoly(inner, quad.round().astype(np.int32), 1)
ring = (outer == 1) & (inner == 0)                 # the quiet zone, the same pixels in every frame
for name, gray in frames.items():
    found, ids, rejected = cv2.aruco.detectMarkers(gray, d)
    print(f'{name}: aruco ids {None if ids is None else ids.ravel().tolist()}, '
          f'qr {[c.data.decode() for c in decode(gray)]}; quiet zone median '
          f'{np.median(gray[ring]):.0f} ({ring.sum()} px), background (top-left 20 x 20) '
          f'{gray[:20, :20].mean():.0f}')
mirrored = cv2.flip(frames['spike_amb.png'], 1)
_, ids, _ = cv2.aruco.detectMarkers(mirrored, d)
print(f'spike_amb.png mirrored left to right: aruco ids {None if ids is None else ids.ravel().tolist()}')
