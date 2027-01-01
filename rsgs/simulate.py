"""Render a moving scene as a global-shutter or rolling-shutter camera would record it."""
from __future__ import annotations

from typing import Callable

import cv2
import numpy as np


def render_frames(pano: np.ndarray, H: int, W: int, fps: float, n_frames: int, T: float,
                  s_of_t: Callable[[np.ndarray], np.ndarray], mode: str = "rolling",
                  exposure: float = 0.0005, ref_row: float | None = None,
                  sx_of_t: Callable[[np.ndarray], np.ndarray] | None = None,
                  noise: float = 0.0, seed: int = 0, y_off: float | None = None,
                  x_off: float | None = None) -> list[np.ndarray]:
    """Simulate a camera looking at a scene that slides along the rows axis.

    pano     scene image, (Hp, Wp[, 3]) uint8, large enough to cover the motion
    s_of_t   position of the scene (pixels, + = moving towards higher rows) as a function of time (s)
    mode     'rolling': row r is exposed at  t_frame + (r/H)*T
             'global' : every row is exposed at the reference time  t_frame + (ref_row/H)*T
    exposure exposure time per row (s); motion blur is simulated by averaging sub-samples
    """
    assert mode in ("rolling", "global")
    ref_row = (H - 1) / 2 if ref_row is None else ref_row
    rows = np.arange(H, dtype=np.float64)
    Hp, Wp = pano.shape[:2]
    # pick offsets so that the whole motion stays inside the panorama
    t_all = np.arange(n_frames) / fps
    s_all = s_of_t(np.concatenate([t_all, t_all + T + exposure]))
    if y_off is None:
        y_off = (Hp - H) / 2 - (s_all.max() + s_all.min()) / 2
    if x_off is None:
        x_off = (Wp - W) / 2
    lo, hi = y_off - s_all.max(), y_off + H - s_all.min()
    assert lo >= 0 and hi <= Hp, f"panorama too short: need rows {lo:.0f}..{hi:.0f} of {Hp}"
    xs = (np.arange(W, dtype=np.float32) + x_off)[None, :].repeat(H, 0)
    rng = np.random.default_rng(seed)
    v_max = np.abs(np.gradient(s_all[:n_frames], 1 / fps)).max() if n_frames > 2 else 0.0
    n_sub = int(max(1, np.ceil(v_max * exposure * 2)))      # ~0.5 px per sub-step
    frames = []
    for k in range(n_frames):
        t0 = k / fps
        acc = np.zeros((H, W) + pano.shape[2:], np.float32)
        for j in range(n_sub):
            dt = (j + 0.5) / n_sub * exposure
            t_row = t0 + (rows / H) * T if mode == "rolling" else np.full(H, t0 + ref_row / H * T)
            ys = (rows + y_off - s_of_t(t_row + dt)).astype(np.float32)[:, None].repeat(W, 1)
            xm = xs if sx_of_t is None else xs - sx_of_t(t_row + dt).astype(np.float32)[:, None]
            acc += cv2.remap(pano, xm, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        img = acc / n_sub
        if noise > 0:
            img = img + rng.normal(0, noise, img.shape).astype(np.float32)
        frames.append(np.clip(img, 0, 255).astype(np.uint8))
    return frames
