"""The maths of a rolling shutter, in one place.

Notation (all speeds are in the *image*, in pixels per second):
    H   number of rows read out along the motion axis
    T   readout time: time between reading the first and the last row (seconds)
    v   TRUE speed of a feature along the rows axis.  v > 0: moving in the same direction as the readout
        (towards higher row numbers, "down"); v < 0: moving against it.
    vm  speed MEASURED from the rolling-shutter video (shift between frames x fps)

Row r is read at t_r = t_0 + (r / H) * T.  A feature at row y0 (at t_0) moving with speed v is therefore
seen on the row r that satisfies  r = y0 + v * (r / H) * T,  i.e.  r = y0 / (1 - v*T/H).
"""
from __future__ import annotations

import numpy as np


def scale_factor(v, T, H):
    """Apparent length / true length of an object moving with TRUE speed v along the readout axis."""
    return 1.0 / (1.0 - np.asarray(v, float) * T / H)


def measured_speed(v, T, H):
    """Speed you would measure from consecutive rolling-shutter frames when the true speed is v."""
    v = np.asarray(v, float)
    return v / (1.0 - v * T / H)


def true_speed(vm, T, H):
    """Inverse of :func:`measured_speed`: recover the true speed from the measured one."""
    vm = np.asarray(vm, float)
    return vm / (1.0 + vm * T / H)


def correction_factor(vm, T, H):
    """f such that  L_true = L_measured / f  (and a global-shutter row y is read from rolling row y*f)."""
    return 1.0 + np.asarray(vm, float) * T / H


def readout_shear_px_per_row(vx, T, H):
    """Motion ALONG the rows (x) makes each next row appear shifted by vx*T/H pixels: a shear."""
    return vx * T / H


def blur_px(v, exposure_s):
    """Motion blur length in pixels for exposure time `exposure_s` (independent of rolling vs global shutter)."""
    return abs(v) * exposure_s
