"""Scenes that slide past the camera. The bar target is generated here (no licence issues, exactly known lengths)."""
from __future__ import annotations

import cv2
import numpy as np


def bar_target(length_px: int, width_px: int = 640, ppm: float = 40.0, pitch_mm: float = 2.0,
               bar_mm: float = 0.3, seed: int = 3) -> np.ndarray:
    """A long strip with dark cross bars every `pitch_mm` (true spacing known exactly) on a speckled
    background. Bars have random darkness and random dots sit between them (outside the central column
    band used for measuring), so the pattern is not periodic and the speed estimator cannot be fooled.
    Motion is along the rows (vertical) axis. Returns uint8 (length_px, width_px)."""
    rng = np.random.default_rng(seed)
    bg = rng.normal(0, 1, (length_px // 4 + 1, width_px // 4 + 1)).astype(np.float32)
    bg = cv2.resize(bg, (width_px, length_px), interpolation=cv2.INTER_CUBIC)
    bg = cv2.GaussianBlur(bg, (0, 0), 2.0)
    img = np.clip(170 + 40 * bg / (bg.std() + 1e-6), 0, 255)
    pitch = pitch_mm * ppm
    half = bar_mm * ppm / 2
    ys = np.arange(length_px, dtype=np.float32)
    k = np.round((ys - pitch / 2) / pitch)
    dist = np.abs(ys - (k * pitch + pitch / 2))
    dark = 25 + 45 * rng.random(int(k.max()) + 2)                       # each bar has its own darkness
    cover = np.clip(half - dist + 0.5, 0, 1)[:, None]
    img = img * (1 - cover) + dark[k.astype(int)][:, None] * cover
    cx_lo = np.r_[np.arange(40, 180), np.arange(460, 600)]
    for i in range(int(length_px / pitch)):
        cy = (i + 1) * pitch                                           # midway between two bars
        cv2.circle(img, (int(rng.choice(cx_lo)), int(cy)), int(ppm * (0.3 + 0.6 * rng.random())), 40, -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)


def mirror_tile(photo: np.ndarray, width_px: int, length_px: int) -> np.ndarray:
    """Scale a photo to `width_px` and tile it vertically with alternate mirroring (seamless) to `length_px`."""
    h, w = photo.shape[:2]
    p = cv2.resize(photo, (width_px, int(round(h * width_px / w))), interpolation=cv2.INTER_AREA)
    tiles, total, flip = [], 0, False
    while total < length_px:
        tiles.append(p[::-1] if flip else p)
        total += p.shape[0]
        flip = not flip
    return np.vstack(tiles)[:length_px]


def mirror_tile_x(photo: np.ndarray, height_px: int, length_px: int) -> np.ndarray:
    """Like :func:`mirror_tile` but tiles along x (for motion along the rows)."""
    t = np.ascontiguousarray(photo.transpose((1, 0, 2))) if photo.ndim == 3 else photo.T.copy()
    tiled = mirror_tile(t, height_px, length_px)
    return np.ascontiguousarray(tiled.transpose((1, 0, 2))) if tiled.ndim == 3 else tiled.T.copy()
