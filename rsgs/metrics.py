from __future__ import annotations

import cv2
import numpy as np


def rmse(a, b, mask=None) -> float:
    d = (a.astype(np.float64) - b.astype(np.float64)) ** 2
    if mask is not None:
        m = mask if d.ndim == 2 else mask[..., None]
        d = d[np.broadcast_to(m, d.shape)]
    return float(np.sqrt(d.mean()))


def ssim(a, b, mask=None) -> float:
    """Mean SSIM (Gaussian 11x11 window, sigma 1.5) on the grey image; optionally only where mask is True."""
    def g(x):
        return (x if x.ndim == 2 else cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)).astype(np.float64)
    a, b = g(a), g(b)
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)
    mu_a, mu_b = blur(a), blur(b)
    saa, sbb, sab = blur(a * a) - mu_a ** 2, blur(b * b) - mu_b ** 2, blur(a * b) - mu_a * mu_b
    s = ((2 * mu_a * mu_b + C1) * (2 * sab + C2)) / ((mu_a ** 2 + mu_b ** 2 + C1) * (saa + sbb + C2))
    if mask is not None:
        m = cv2.erode(mask.astype(np.uint8), np.ones((11, 11), np.uint8)).astype(bool)
        s = s[m]
    return float(s.mean())
