"""Measure the speed of the scene from the (rolling-shutter) video itself."""
from __future__ import annotations

import cv2
import numpy as np


def _gray(f):
    g = f if f.ndim == 2 else cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    return g.astype(np.float32)


def frame_shifts(frames) -> np.ndarray:
    """(dx, dy) shift in pixels between consecutive frames, by phase correlation.
    Result has shape (n-1, 2); dy > 0 means the content moved towards higher rows ("down")."""
    win = None
    out = []
    prev = _gray(frames[0])
    for f in frames[1:]:
        cur = _gray(f)
        if win is None:
            win = cv2.createHanningWindow((cur.shape[1], cur.shape[0]), cv2.CV_32F)
        (dx, dy), _ = cv2.phaseCorrelate(prev, cur, win)
        out.append((dx, dy))
        prev = cur
    return np.asarray(out)


def speed_per_frame(shifts: np.ndarray, fps: float) -> np.ndarray:
    """Per-frame velocity (vx, vy) in px/s for each of the n frames, from the n-1 shifts.
    Frame k uses the average of the shift before it and the shift after it."""
    v = shifts * fps
    n = len(v) + 1
    out = np.empty((n, 2))
    out[0], out[-1] = v[0], v[-1]
    out[1:-1] = 0.5 * (v[:-1] + v[1:])
    return out
