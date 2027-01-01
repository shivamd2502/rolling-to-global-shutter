"""Make all figures for the blog from results/results.json and the rendered frames."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

from rsgs import blur_px, render_frames, scale_factor
from rsgs.measure import bar_centres
from rsgs.targets import bar_target

RES, FIG = ROOT / "results", ROOT / "results" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
R = json.loads((RES / "results.json").read_text())
H, W, FPS, PPM, T = 360, 640, 30.0, 40.0, 0.024
C_GS, C_RS, C_CO, C_INK, C_GRID = "#0f766e", "#d97706", "#1d4ed8", "#1e293b", "#e2e8f0"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#94a3b8", "axes.labelcolor": C_INK,
                     "xtick.color": C_INK, "ytick.color": C_INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": C_GRID, "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white"})


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=150)
    plt.close(fig)
    print("saved", name)


# 1 ---- timing diagram ---------------------------------------------------------------------------------------------
def fig_timing():
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
    e, Tt, Hn = 0.6, 3.0, 10          # exposure, readout, rows (arbitrary units for the sketch)
    for a, rolling in zip(ax, (False, True)):
        a.set_xlim(-0.3, 5.3); a.set_ylim(Hn + 0.3, -0.7); a.grid(False)
        for r in range(Hn):
            t0 = r / Hn * Tt if rolling else 0.0
            a.add_patch(Rectangle((t0, r), e, 0.82, color=C_RS if rolling else C_GS, alpha=0.85, lw=0))
        a.set_xlabel("time")
        a.set_title("Rolling shutter: row r is exposed at  t₀ + (r/H)·T" if rolling else "Global shutter: every row exposed at the same time", fontsize=10.5, color=C_INK)
    ax[0].set_ylabel("sensor row  (0 = first row read)")
    # a moving object drawn on the rolling panel
    a = ax[1]
    y0, v = 1.0, 1.6                      # rows per time unit (moving down)
    tt = np.linspace(0, 4.6, 50)
    a.plot(tt, y0 + 0.41 + v * tt, color=C_CO, lw=2, label="true position of an object point")
    # where it is seen: intersection with the exposure stripe (t = r T / H)
    r_seen = y0 / (1 - v * Tt / Hn)
    a.plot([r_seen / Hn * Tt + e / 2], [r_seen + 0.41], "o", color="black", zorder=5)
    a.annotate("the row being read when the\nobject passes is row r′ > y₀", (r_seen / Hn * Tt + e / 2, r_seen + 0.41), (2.6, 2.6),
               arrowprops=dict(arrowstyle="->", color="black"), fontsize=9.5, color="black")
    a.plot([0], [y0 + 0.41], "o", color=C_CO); a.text(0.1, y0 - 0.35, "y₀ (at t₀)", color=C_CO, fontsize=10)
    a.legend(loc="lower right", frameon=False, fontsize=9)
    save(fig, "fig_timing")


# 2 ---- scale vs speed (theory + simulation) -------------------------------------------------------------------------
def fig_scale():
    fig, ax = plt.subplots(figsize=(6.6, 4.3))
    v = np.linspace(-80, 80, 200)
    for Tm, c, ls in ((10e-3, "#94a3b8", "--"), (24e-3, C_RS, "-"), (33e-3, "#b45309", ":")):
        ax.plot(v, 100 * (scale_factor(v * PPM, Tm, H) - 1), color=c, ls=ls, lw=2, label=f"T = {Tm*1e3:.0f} ms" + ("  (simulated camera)" if Tm == 24e-3 else ""))
    sw = R["speed_sweep"]
    ax.plot([r["speed_mm_s"] for r in sw], [100 * (r["gap_rs_mm"] / 2.0 - 1) for r in sw], "o", color=C_RS, ms=6, mfc="white", mew=2, label="measured on rendered video")
    ax.axhline(0, color="#64748b", lw=1)
    ax.set_xlabel("object speed along the readout (mm/s);  + = with the readout")
    ax.set_ylabel("apparent length error (%)")
    ax.set_title("Lengths are wrong by  1/(1 − vT/H) − 1", fontsize=11, color=C_INK)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    save(fig, "fig_scale_vs_speed")


# 3 ---- calibration fit ---------------------------------------------------------------------------------------------
def fig_calibration():
    c = R["calibration"]; pts = np.array(c["points"])
    vm, Rr = pts[:, 1], pts[:, 2]
    s = c["scale_at_zero"]; slope = s * c["fit_T_ms"] / 1e3 / H
    fig, ax = plt.subplots(figsize=(6.6, 4.3))
    xx = np.linspace(vm.min() * 1.05, vm.max() * 1.05, 10)
    ax.plot(xx, s + slope * xx, color=C_CO, lw=2, label=f"fit:  R = {s:.4f}·(1 + vₘ·T/H)\n        T = {c['fit_T_ms']:.2f} ± {c['T_se_ms']:.2f} ms")
    ax.plot(vm, Rr, "o", color=C_RS, ms=7, mfc="white", mew=2, label="9 calibration runs (up and down)")
    ax.plot([0], [s], "s", color=C_CO, ms=7); ax.annotate(f"height at vₘ = 0:  s = {s:.4f}\n(px/mm assumed 2.5 % too high)", (0, s), (500, 0.88), arrowprops=dict(arrowstyle="->"), fontsize=9.5)
    ax.set_xlabel("measured speed vₘ from the video (px/s)"); ax.set_ylabel("R = measured gap / true gap")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    save(fig, "fig_calibration")


# 4 ---- length error & SSIM before / after ---------------------------------------------------------------------------
def fig_error():
    sw = R["speed_sweep"]; v = [r["speed_mm_s"] for r in sw]
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.0))
    ax[0].plot(v, [r["err_rs_pct"] for r in sw], "o-", color=C_RS, lw=2, label="rolling shutter, raw")
    ax[0].plot(v, [r["err_corrected_pct"] for r in sw], "o-", color=C_CO, lw=2, label="after correction")
    ax[0].axhline(0, color="#64748b", lw=1); ax[0].set_xlabel("speed (mm/s)"); ax[0].set_ylabel("error of the 2 mm bar spacing (%)")
    ax[0].legend(frameon=False, fontsize=9.5); ax[0].set_title("Length error", fontsize=11)
    ax[1].plot(v, [r["ssim_rs"] for r in sw], "o-", color=C_RS, lw=2, label="rolling shutter, raw")
    ax[1].plot(v, [r["ssim_corrected"] for r in sw], "o-", color=C_CO, lw=2, label="after correction")
    ax[1].set_ylim(0, 1.02); ax[1].set_xlabel("speed (mm/s)"); ax[1].set_ylabel("SSIM vs the global-shutter frame")
    ax[1].legend(frameon=False, fontsize=9.5, loc="center right"); ax[1].set_title("Image similarity to ground truth", fontsize=11)
    save(fig, "fig_error_vs_speed")


# 5 ---- sensitivity --------------------------------------------------------------------------------------------------
def fig_sensitivity():
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.9))
    a = np.array(R["sensitivity_T"]); b = np.array(R["sensitivity_v"])
    ax[0].plot(100 * a[:, 0], a[:, 1], color=C_CO, lw=2); ax[0].axhline(0, color="#64748b", lw=1); ax[0].axvline(0, color="#64748b", lw=1)
    ax[0].set_xlabel("error in the readout time T used for correction (%)"); ax[0].set_ylabel("remaining length error (%)")
    ax[0].set_title("If T is wrong (speed 50 mm/s)", fontsize=11)
    ax[1].plot(100 * b[:, 0], b[:, 1], color=C_CO, lw=2); ax[1].axhline(0, color="#64748b", lw=1); ax[1].axvline(0, color="#64748b", lw=1)
    ax[1].set_xlabel("error in the measured speed (%)"); ax[1].set_title("If the speed estimate is wrong", fontsize=11)
    save(fig, "fig_sensitivity")


# 6 ---- variable speed -----------------------------------------------------------------------------------------------
def fig_variable():
    d = R["variable_speed"]; t = np.array(d["t"])
    fig, ax = plt.subplots(2, 1, figsize=(7.6, 5.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.5]})
    ax[0].plot(t, d["speed_mm_s"], color=C_GS, lw=2); ax[0].set_ylabel("measured speed\n(mm/s)")
    ax[1].plot(t, d["err_uncorrected_pct"], color=C_RS, lw=2, label=f"no correction (RMS {d['rms_uncorrected']:.1f} %)")
    ax[1].plot(t, d["err_constant_factor_pct"], color="#7c3aed", lw=2, label=f"one constant factor (RMS {d['rms_constant']:.1f} %)")
    ax[1].plot(t, d["err_per_frame_pct"], color=C_CO, lw=2, label=f"per-frame factor (RMS {d['rms_per_frame']:.2f} %)")
    ax[1].axhline(0, color="#64748b", lw=1); ax[1].set_xlabel("time (s)"); ax[1].set_ylabel("length error (%)"); ax[1].set_ylim(-8, 34); ax[1].legend(frameon=False, fontsize=9, loc="upper center", ncol=1)
    save(fig, "fig_variable_speed")


# 7 ---- frame comparison panels --------------------------------------------------------------------------------------
def fig_frames(name, title, out, crop=None):
    ims = [cv2.imread(str(RES / "frames" / f"{name}_{t}.png")) for t in ("gs", "rs", "co")]
    gs, rs, co = [cv2.cvtColor(i, cv2.COLOR_BGR2RGB) for i in ims]
    def diff(a):
        return np.clip(np.abs(a.astype(int) - gs.astype(int)).mean(2) * 2.0, 0, 255).astype(np.uint8)
    fig, ax = plt.subplots(2, 3, figsize=(11, 5.4), gridspec_kw={"height_ratios": [1, 1]})
    for a, im, t, c in zip(ax[0], (gs, rs, co), ("Global shutter\n(ground truth)", "Rolling shutter", "Rolling shutter, corrected"), (C_GS, C_RS, C_CO)):
        a.imshow(im); a.set_title(t, fontsize=10.5, color=c); a.axis("off"); a.grid(False)
    ax[1][0].axis("off")
    for a, im, t in ((ax[1][1], rs, "difference to ground truth"), (ax[1][2], co, "difference to ground truth")):
        a.imshow(diff(im), cmap="magma", vmin=0, vmax=160); a.set_title(t, fontsize=10, color=C_INK); a.axis("off"); a.grid(False)
    ax[1][0].text(0.5, 0.5, title, ha="center", va="center", fontsize=11, color=C_INK, wrap=True, transform=ax[1][0].transAxes)
    fig.tight_layout()
    save(fig, out)


# 8 ---- shutter speed does not fix rolling shutter -----------------------------------------------------------------
def fig_exposure():
    pano = bar_target(16000, W, PPM)
    v = 50.0
    exps = [0.0002, 0.0005, 0.001, 0.002, 0.004, 0.008, 0.016]
    err, blur = [], []
    for e in exps:
        fr = render_frames(pano, H, W, FPS, 8, T, lambda t: v * PPM * t, mode="rolling", exposure=e, noise=0.0)
        g = [np.mean(np.diff(bar_centres(f, valid_rows=(6, H - 7)))) / PPM for f in fr[2:-2]]
        err.append(100 * (np.nanmean(g) / 2.0 - 1)); blur.append(blur_px(v * PPM, e))
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.semilogx([e * 1e3 for e in exps], err, "o-", color=C_RS, lw=2, label="rolling-shutter length error (%)")
    ax.set_xlabel("exposure time (ms)"); ax.set_ylabel("length error (%)", color=C_RS); ax.set_ylim(0, 22)
    ax.set_xticks([0.2, 0.5, 1, 2, 5, 10, 16]); ax.set_xticklabels(["0.2", "0.5", "1", "2", "5", "10", "16"]); ax.minorticks_off()
    ax2 = ax.twinx(); ax2.grid(False); ax2.spines["right"].set_visible(True)
    ax2.semilogx([e * 1e3 for e in exps], blur, "s--", color=C_GS, lw=2, label="motion blur (px)")
    ax2.set_ylabel("motion blur (px)", color=C_GS)
    ax.set_title("Exposure changes the blur, not the rolling-shutter stretch", fontsize=10.5)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=9, loc="center left")
    save(fig, "fig_exposure_vs_rolling")
    return dict(zip([e * 1e3 for e in exps], zip(err, blur)))


# 9 ---- pipeline -----------------------------------------------------------------------------------------------------
def fig_pipeline():
    fig, ax = plt.subplots(figsize=(12.6, 2.8)); ax.axis("off"); ax.set_xlim(0, 12.2); ax.set_ylim(0, 2.7); ax.grid(False)
    boxes = [("Rolling-shutter\nframes  k−1, k, k+1", C_RS), ("Phase correlation\nshift (dx, dy) per frame", "#475569"),
             ("Measured speed\nvₘ = shift × fps", "#475569"), ("Factor\nf = 1 + vₘ·T/H", C_CO), ("Resample rows\nr = r₀ + (y − r₀)·f", C_CO),
             ("Global-shutter\nframe", C_GS)]
    w, gap = 1.75, 0.3
    for i, (t, c) in enumerate(boxes):
        x = 0.1 + i * (w + gap)
        ax.add_patch(Rectangle((x, 0.8), w, 1.2, fc="white", ec=c, lw=2.2))
        ax.text(x + w / 2, 1.4, t, ha="center", va="center", fontsize=8.5, color=C_INK)
        if i < len(boxes) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.03, 1.4), (x + w + gap - 0.03, 1.4), arrowstyle="-|>", mutation_scale=12, color="#64748b"))
    ax.text(6.1, 0.3, "T (readout time) comes from a one-off calibration; H = number of rows", ha="center", fontsize=9.5, color="#475569")
    save(fig, "fig_pipeline")


# 10 ---- cover image (2 x 2) ------------------------------------------------------------------------------------------
def fig_cover():
    F = RES / "frames"
    gs, rs, co = (cv2.imread(str(F / f"circuit_board_moving_down_{t}.png")) for t in ("gs", "rs", "co"))
    diff = np.clip(np.abs(co.astype(int) - gs.astype(int)).mean(2) * 2.5, 0, 255).astype(np.uint8)
    diff[co.max(axis=(1, 2)) == 0] = 0                       # rows without data are not errors
    diff = cv2.applyColorMap(diff, cv2.COLORMAP_MAGMA)
    def panel(img, text, colour):
        img = cv2.resize(img, (640, 360), interpolation=cv2.INTER_AREA)
        cv2.rectangle(img, (0, 0), (640, 46), (255, 255, 255), -1)
        cv2.putText(img, text, (14, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.95, colour, 2, cv2.LINE_AA)
        return img
    tl = panel(gs, "Global shutter (truth)", (85, 110, 15)); tr = panel(rs, "Rolling shutter", (10, 110, 215))
    bl = panel(co, "Corrected", (215, 80, 30)); br = panel(diff, "Error after correction", (40, 40, 40))
    sheet = np.vstack([np.hstack([tl, tr]), np.hstack([bl, br])])
    cv2.imwrite(str(FIG / "cover.png"), sheet)
    print("saved cover")


if __name__ == "__main__":
    fig_cover(); fig_timing(); fig_scale(); fig_calibration(); fig_error(); fig_sensitivity(); fig_variable(); fig_pipeline()
    fig_frames("bars_moving_down", "Bar target, moving down at 50 mm/s.\nBars look 15 % too far apart;\ncorrection restores 2.00 mm spacing.\nBlack = rows with no data.", "fig_frames_bars")
    fig_frames("circuit_board_moving_up", "Circuit board (CC0 photo) moving up at 40 mm/s:\nthe scene is squeezed; corrected frame matches\nthe global-shutter frame.", "fig_frames_board")
    fig_frames("circuit_board_sideways", "Motion along the rows (120 mm/s):\nevery row is shifted a little more than the\nprevious one, so verticals lean (shear).", "fig_frames_shear")
    ex = fig_exposure()
    (RES / "exposure_sweep.json").write_text(json.dumps(ex, indent=2))
