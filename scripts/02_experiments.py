"""All experiments for the blog. Writes videos to data/videos, numbers to results/*.csv|json.

Camera model used everywhere (a typical USB digital microscope):
    640 x 360 frames, 30 fps, readout time T = 24 ms, 40 px/mm  (field of view along the motion = 9 mm)
The TRUE readout time is hidden from the algorithms: calibration has to find it from the videos.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np

from rsgs import (correct_frame, correction_factor, fit_readout, frame_shifts, measured_speed, render_frames,
                  scale_factor, speed_per_frame, true_speed)
from rsgs.measure import bar_centres
from rsgs.metrics import rmse, ssim
from rsgs.targets import bar_target, mirror_tile
from rsgs.video import side_by_side, write_mp4
VID, RES = ROOT / "data" / "videos", ROOT / "results"
H, W, FPS, PPM = 360, 640, 30.0, 40.0
T_TRUE = 0.024
PITCH_MM = 2.0
PPM_ASSUMED = 41.0            # the px/mm the user *thinks* the optics have (2.5 % off): shows up as the intercept
EXPOSURE = 0.0005             # 0.5 ms: blur is small, so the rolling-shutter effect is isolated
NOISE = 1.5
N = 40                        # frames per clip (1.33 s)


def gap_mm(gray, valid=None, ppm=PPM_ASSUMED):
    c = bar_centres(gray, valid_rows=valid)
    return float(np.mean(np.diff(c))) / ppm if len(c) >= 3 else float("nan")


def clip(pano, v_mm_s, mode="rolling", n=N, s_of_t=None, seed=0, **kw):
    s = s_of_t or (lambda t, v=v_mm_s * PPM: v * t)
    return render_frames(pano, H, W, FPS, n, T_TRUE, s, mode=mode, exposure=EXPOSURE, noise=NOISE, seed=seed, **kw)


def main():
    RES.mkdir(exist_ok=True)
    pano = bar_target(16000, W, PPM, pitch_mm=PITCH_MM)
    out = {}

    # ---- 1. calibration runs: up and down passes at several speeds, slight speed jitter --------------------
    speeds = [-60, -45, -30, -15, 0, 15, 30, 45, 60]
    rng = np.random.default_rng(7)
    cal = []
    for v in speeds:
        # jitter: the conveyor / hand is not perfectly steady (2 % speed ripple)
        ripple = lambda t, v=v * PPM, ph=rng.uniform(0, 6.28): v * (t + 0.02 * np.sin(2 * np.pi * 1.3 * t + ph) / (2 * np.pi * 1.3))
        fr = clip(pano, v, s_of_t=ripple, seed=int(abs(v)))
        vm = float(np.median(speed_per_frame(frame_shifts(fr), FPS)[:, 1]))
        gaps = [gap_mm(f, (6, H - 7)) for f in fr[2:-2]]
        cal.append((v, vm, float(np.nanmean(gaps)) / PITCH_MM))
    cal = np.array(cal)
    fit = fit_readout(cal[:, 1], cal[:, 2], H)
    out["calibration"] = {"true_T_ms": T_TRUE * 1e3, "fit_T_ms": fit.T * 1e3, "T_se_ms": fit.T_se * 1e3,
                          "scale_at_zero": fit.scale, "expected_scale": PPM / PPM_ASSUMED, "r2": fit.r2,
                          "points": cal.tolist()}
    T_EST = fit.T
    print(f"calibration: T = {fit.T*1e3:.2f} +/- {fit.T_se*1e3:.2f} ms (true {T_TRUE*1e3:.1f}); scale {fit.scale:.4f} (expected {PPM/PPM_ASSUMED:.4f}); R2 {fit.r2:.5f}")
    SCALE = fit.scale                                   # fold the scale into the length measurement afterwards

    # ---- 2. independent test runs: length error before / after correction ------------------------------------
    rows = []
    for v in [-60, -50, -40, -30, -20, -10, 10, 20, 30, 40, 50, 60]:
        gs = clip(pano, v, mode="global", seed=1)
        rs = clip(pano, v, mode="rolling", seed=1)
        vm = speed_per_frame(frame_shifts(rs), FPS)
        g_gs, g_rs, g_co, s_rs, s_co, r_rs, r_co = [], [], [], [], [], [], []
        for k in range(3, N - 3):
            co, valid = correct_frame(rs[k], vm[k, 1], T_EST)
            rows_ok = np.where(valid[:, 0])[0]
            vr = (int(rows_ok.min()) + 6, int(rows_ok.max()) - 6)
            g_gs.append(gap_mm(gs[k], vr)); g_rs.append(gap_mm(rs[k], vr)); g_co.append(gap_mm(co, vr))
            s_rs.append(ssim(rs[k], gs[k], valid)); s_co.append(ssim(co, gs[k], valid))
            r_rs.append(rmse(rs[k], gs[k], valid)); r_co.append(rmse(co, gs[k], valid))
        f = lambda a: float(np.nanmean(a))
        rows.append(dict(speed_mm_s=v, v_px_s=v * PPM, vm_px_s=float(np.median(vm[:, 1])),
                         theory_scale=float(scale_factor(v * PPM, T_TRUE, H)),
                         gap_gs_mm=f(g_gs) / SCALE, gap_rs_mm=f(g_rs) / SCALE, gap_corrected_mm=f(g_co) / SCALE,
                         err_rs_pct=100 * (f(g_rs) / SCALE / PITCH_MM - 1), err_corrected_pct=100 * (f(g_co) / SCALE / PITCH_MM - 1),
                         ssim_rs=f(s_rs), ssim_corrected=f(s_co), rmse_rs=f(r_rs), rmse_corrected=f(r_co)))
        print(f"v={v:4d} mm/s  gap: RS {rows[-1]['gap_rs_mm']:.3f}  corrected {rows[-1]['gap_corrected_mm']:.3f} (true {PITCH_MM})  "
              f"err {rows[-1]['err_rs_pct']:+.1f}% -> {rows[-1]['err_corrected_pct']:+.2f}%   SSIM {rows[-1]['ssim_rs']:.3f} -> {rows[-1]['ssim_corrected']:.3f}")
    with open(RES / "length_error_vs_speed.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    out["speed_sweep"] = rows

    # ---- 3. sensitivity: what if the readout time (or the speed) is wrong? ------------------------------------
    v = 50
    gs = clip(pano, v, mode="global", seed=2)
    rs = clip(pano, v, mode="rolling", seed=2)
    vm = speed_per_frame(frame_shifts(rs), FPS)[:, 1]
    sens = []
    for e in np.linspace(-0.5, 0.5, 21):
        errs = []
        for k in range(3, N - 3):
            co, valid = correct_frame(rs[k], vm[k], T_EST * (1 + e))
            ro = np.where(valid[:, 0])[0]
            errs.append(gap_mm(co, (int(ro.min()) + 6, int(ro.max()) - 6)) / SCALE / PITCH_MM - 1)
        sens.append((float(e), 100 * float(np.nanmean(errs))))
    out["sensitivity_T"] = sens
    sens_v = []
    for e in np.linspace(-0.2, 0.2, 21):
        errs = []
        for k in range(3, N - 3):
            co, valid = correct_frame(rs[k], vm[k] * (1 + e), T_EST)
            ro = np.where(valid[:, 0])[0]
            errs.append(gap_mm(co, (int(ro.min()) + 6, int(ro.max()) - 6)) / SCALE / PITCH_MM - 1)
        sens_v.append((float(e), 100 * float(np.nanmean(errs))))
    out["sensitivity_v"] = sens_v

    # ---- 4. speed that changes from frame to frame: per-frame factor vs one constant factor -----------------------
    v0, A, P = 40.0, 0.5, 1.2                       # mm/s, relative amplitude, period (s)
    w = 2 * np.pi / P
    s_var = lambda t: v0 * PPM * (t + A * (1 - np.cos(w * t)) / w)          # integral of v0 (1 + A sin(w t))
    n2 = 72
    rs2 = render_frames(pano, H, W, FPS, n2, T_TRUE, s_var, mode="rolling", exposure=EXPOSURE, noise=NOISE, seed=5)
    gs2 = render_frames(pano, H, W, FPS, n2, T_TRUE, s_var, mode="global", exposure=EXPOSURE, noise=NOISE, seed=5)
    vm2 = speed_per_frame(frame_shifts(rs2), FPS)[:, 1]
    vbar = float(np.mean(vm2))
    t_axis, e_raw, e_const, e_per = [], [], [], []
    for k in range(3, n2 - 3):
        t_axis.append(k / FPS)
        for lst, vv in ((e_const, vbar), (e_per, vm2[k])):
            co, valid = correct_frame(rs2[k], vv, T_EST)
            ro = np.where(valid[:, 0])[0]
            lst.append(100 * (gap_mm(co, (int(ro.min()) + 6, int(ro.max()) - 6)) / SCALE / PITCH_MM - 1))
        e_raw.append(100 * (gap_mm(rs2[k], (6, H - 7)) / SCALE / PITCH_MM - 1))
    out["variable_speed"] = {"t": t_axis, "speed_mm_s": [float(x / PPM) for x in vm2[3:n2 - 3]],
                             "err_uncorrected_pct": e_raw, "err_constant_factor_pct": e_const, "err_per_frame_pct": e_per,
                             "rms_uncorrected": float(np.sqrt(np.mean(np.square(e_raw)))),
                             "rms_constant": float(np.sqrt(np.mean(np.square(e_const)))),
                             "rms_per_frame": float(np.sqrt(np.mean(np.square(e_per))))}
    print("variable speed RMS length error: uncorrected %.2f%%  constant factor %.2f%%  per-frame %.2f%%" %
          (out["variable_speed"]["rms_uncorrected"], out["variable_speed"]["rms_constant"], out["variable_speed"]["rms_per_frame"]))
    (RES / "results.json").write_text(json.dumps(out, indent=2))
    return pano, T_EST, SCALE


if __name__ == "__main__":
    main()
