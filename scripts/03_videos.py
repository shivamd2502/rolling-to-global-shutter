"""Render the test videos: ground truth (global shutter), rolling shutter, corrected, and a side-by-side comparison."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from rsgs import correct_frame, frame_shifts, render_frames, speed_per_frame
from rsgs.measure import bar_centres
from rsgs.targets import bar_target, mirror_tile, mirror_tile_x
from rsgs.video import label2, write_mp4

VID, RES = ROOT / "data" / "videos", ROOT / "results"
FR = RES / "frames"
H, W, FPS, PPM, T_TRUE = 360, 640, 30.0, 40.0, 0.024
EXPOSURE, NOISE, N = 0.0005, 1.5, 60
T_EST = json.loads((RES / "results.json").read_text())["calibration"]["fit_T_ms"] / 1e3     # from the calibration runs
PHOTO = cv2.imread(str(ROOT / "data" / "external" / "pcb_scene.jpg"))


def gap_text(img):
    c = bar_centres(img, valid_rows=(6, H - 7))
    return f"bar gap {np.mean(np.diff(c)) / PPM:.2f} mm (true 2.00)" if len(c) >= 3 else "bar gap: n/a"


def scenario(name, pano, vy_mm_s=0.0, vx_mm_s=0.0, s_of_t=None, show_gap=False, title="", x_off=None):
    s = s_of_t or (lambda t, v=vy_mm_s * PPM: v * t)
    sx = (lambda t, v=vx_mm_s * PPM: v * t) if vx_mm_s else None
    kw = dict(exposure=EXPOSURE, noise=NOISE, seed=11, sx_of_t=sx, x_off=x_off)
    gs = render_frames(pano, H, W, FPS, N, T_TRUE, s, mode="global", **kw)
    rs = render_frames(pano, H, W, FPS, N, T_TRUE, s, mode="rolling", **kw)
    sh = frame_shifts(rs)
    v = speed_per_frame(sh, FPS)                      # (n, 2): vx, vy in px/s, measured from the rolling video only
    co, valid = [], []
    for k, f in enumerate(rs):
        c, m = correct_frame(f, v[k, 1], T_EST, vx_measured=v[k, 0])
        co.append(c); valid.append(m)
    d = VID / name
    for tag, frames in (("global_shutter", gs), ("rolling_shutter", rs), ("corrected", co)):
        write_mp4(d / f"{tag}.mp4", frames, FPS)
    pw, ph = 426, 240
    half = lambda im: cv2.resize(im, (pw, ph), interpolation=cv2.INTER_AREA)
    comp = []
    for k in range(N):
        tit = [("Global shutter (truth)", gs[k]), ("Rolling shutter", rs[k]), ("Rolling shutter, corrected", co[k])]
        panels = [label2(half(im), t, gap_text(im) if show_gap else "") for t, im in tit]
        sp = f"measured speed {v[k, 1] / PPM:+.0f} mm/s" if not vx_mm_s else f"measured speed {v[k, 0] / PPM:+.0f} mm/s (along rows)"
        bar = np.full((34, pw * 3, 3), 245, np.uint8)
        cv2.putText(bar, f"{title}  |  readout T = {T_EST * 1e3:.1f} ms  |  {sp}", (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (60, 60, 60), 1, cv2.LINE_AA)
        comp.append(np.vstack([np.hstack(panels), bar]))
    write_mp4(d / "comparison.mp4", comp, FPS)
    FR.mkdir(parents=True, exist_ok=True)
    k = N // 2
    for tag, im in (("gs", gs[k]), ("rs", rs[k]), ("co", co[k])):
        cv2.imwrite(str(FR / f"{name}_{tag}.png"), im)
    print("done", name, f"(median measured speed {np.median(v[:, 1]) / PPM:+.1f} mm/s along motion)")


def main(only=None):
    bars = bar_target(14000, W, PPM)
    pcb_y = mirror_tile(PHOTO, W, 14000)
    pcb_x = mirror_tile_x(PHOTO, H + 40, 14000)
    run = lambda n: only is None or n in only
    if run("bars_moving_down"): scenario("bars_moving_down", bars, vy_mm_s=50, show_gap=True, title="Bar target, moving with the readout")
    if run("bars_moving_up"): scenario("bars_moving_up", bars, vy_mm_s=-50, show_gap=True, title="Bar target, moving against the readout")
    w = 2 * np.pi / 1.2
    if run("bars_changing_speed"): scenario("bars_changing_speed", bars, s_of_t=lambda t: 40 * PPM * (t + 0.5 * (1 - np.cos(w * t)) / w), show_gap=True,
             title="Bar target, speed changing 20-60 mm/s")
    if run("circuit_board_moving_down"): scenario("circuit_board_moving_down", pcb_y, vy_mm_s=50, title="Circuit board (CC0 photo), moving down")
    if run("circuit_board_moving_up"): scenario("circuit_board_moving_up", pcb_y, vy_mm_s=-40, title="Circuit board (CC0 photo), moving up")
    if run("circuit_board_sideways"): scenario("circuit_board_sideways", pcb_x, vx_mm_s=120, x_off=pcb_x.shape[1] - W - 2500, title="Circuit board, moving sideways, along the rows (shear)")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
