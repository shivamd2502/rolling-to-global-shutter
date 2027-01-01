"""Emulate a global shutter: resample each rolling-shutter frame so that all rows show the same instant."""
from __future__ import annotations

import cv2
import numpy as np

from .model import correction_factor, readout_shear_px_per_row


def correct_frame(img: np.ndarray, vy_measured: float, T: float, vx_measured: float = 0.0,
                  ref_row: float | None = None):
    """Return (corrected image, valid mask).

    vy_measured / vx_measured  speeds measured from the video (px/s), + = towards higher rows / columns
    T                          readout time (s)
    ref_row                    the row whose capture time is the 'global' instant (default: the middle row)

    Global-shutter row y is taken from rolling row  r = r0 + (y - r0) * f,  f = 1 + vy*T/H,
    and shifted along x by  vx*T/H * (r - r0)  to undo the shear.  Rows that fall outside the frame are
    marked invalid (there is no data for them).
    """
    H, W = img.shape[:2]
    r0 = (H - 1) / 2 if ref_row is None else ref_row
    f = float(correction_factor(vy_measured, T, H))
    y = np.arange(H, dtype=np.float32)
    src_r = (r0 + (y - r0) * f).astype(np.float32)
    shear = readout_shear_px_per_row(vx_measured, T, H)
    map_y = src_r[:, None].repeat(W, 1)
    map_x = np.arange(W, dtype=np.float32)[None, :] + (shear * (src_r - r0)).astype(np.float32)[:, None]
    out = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    valid = (map_y >= 0) & (map_y <= H - 1) & (map_x >= 0) & (map_x <= W - 1)
    return out, valid
