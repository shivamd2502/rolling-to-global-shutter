import numpy as np
from rsgs import (correct_frame, correction_factor, fit_readout, frame_shifts, measured_speed, render_frames,
                  scale_factor, speed_per_frame, true_speed)
from rsgs.measure import mean_gap_px
from rsgs.targets import bar_target

H, W, FPS, T, PPM = 360, 640, 30.0, 0.024, 40.0


def test_formulas_are_consistent():
    v = np.array([-3000.0, -500, 0, 800, 2500])
    vm = measured_speed(v, T, H)
    assert np.allclose(true_speed(vm, T, H), v)
    # a length measured on the rolling image, divided by f, is the true length
    assert np.allclose(scale_factor(v, T, H) * 1.0, correction_factor(vm, T, H))


def test_simulated_scale_matches_theory():
    pano = bar_target(9000, W, PPM)
    v = 1800.0   # px/s
    fr = render_frames(pano, H, W, FPS, 12, T, lambda t: v * t, mode="rolling", exposure=0.0002)
    gap_px = np.nanmean([mean_gap_px(f) for f in fr])
    assert abs(gap_px / (2 * PPM) - scale_factor(v, T, H)) < 0.004


def test_correction_restores_length_and_speed_estimate():
    pano = bar_target(9000, W, PPM)
    v = -2200.0
    fr = render_frames(pano, H, W, FPS, 14, T, lambda t: v * t, mode="rolling", exposure=0.0002)
    vm = speed_per_frame(frame_shifts(fr), FPS)[:, 1]
    assert abs(np.median(vm) - measured_speed(v, T, H)) < 15
    img, valid = correct_frame(fr[6], vm[6], T)
    assert abs(mean_gap_px(img, valid_rows=(5, H - 6)) / (2 * PPM) - 1) < 0.004


def test_fit_recovers_readout_time():
    v = np.linspace(-3000, 3000, 9)
    R = 1.02 * (1 + (T / H) * v) + np.random.default_rng(0).normal(0, 1e-3, v.size)
    fit = fit_readout(v, R, H)
    assert abs(fit.T - T) < 0.002 and abs(fit.scale - 1.02) < 0.003
