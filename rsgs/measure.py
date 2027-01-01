"""Measure the distance between the cross bars of the bar target in one frame (sub-pixel)."""
from __future__ import annotations

import numpy as np


def bar_centres(gray: np.ndarray, x0: int | None = None, x1: int | None = None, thr: float | None = None,
                valid_rows: tuple[int, int] | None = None) -> np.ndarray:
    """Sub-pixel row positions of the dark cross bars, from the column-averaged intensity profile."""
    g = gray.astype(np.float64)
    W = g.shape[1]
    x0 = W // 2 - 120 if x0 is None else x0
    x1 = W // 2 + 120 if x1 is None else x1
    p = g[:, x0:x1].mean(1)
    thr = (p.min() + np.percentile(p, 60)) / 2 if thr is None else thr
    dark = p < thr
    centres, i, n = [], 0, len(p)
    lo, hi = valid_rows if valid_rows else (0, n - 1)
    while i < n:
        if dark[i]:
            j = i
            while j + 1 < n and dark[j + 1]:
                j += 1
            a, b = max(i - 2, 0), min(j + 3, n)
            w = np.clip(thr - p[a:b], 0, None)
            if w.sum() > 0 and i > 2 and j < n - 3 and lo <= i and j <= hi:   # skip bars cut by the border
                centres.append((np.arange(a, b) * w).sum() / w.sum())
            i = j + 1
        else:
            i += 1
    return np.asarray(centres)


def mean_gap_px(gray: np.ndarray, **kw) -> float:
    c = bar_centres(gray, **kw)
    return float(np.mean(np.diff(c))) if len(c) >= 3 else float("nan")
