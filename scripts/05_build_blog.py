"""Fill blog/post.template.md with the numbers and code from the repo -> blog/post.md, then render blog/index.html."""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rsgs import scale_factor

R = json.loads((ROOT / "results" / "results.json").read_text())
sweep = R["speed_sweep"]
H, PPM, T = 360, 40.0, 0.024
fmt = lambda x, d=1: f"{x:.{d}f}"
sgn = lambda x, d=1: f"{x:+.{d}f}"
by = {r["speed_mm_s"]: r for r in sweep}

vals = {
    "T_FIT": fmt(R["calibration"]["fit_T_ms"], 2), "T_SE": fmt(R["calibration"]["T_se_ms"], 2),
    "S_FIT": fmt(R["calibration"]["scale_at_zero"], 4), "S_TRUE": fmt(R["calibration"]["expected_scale"], 4),
    "R2": fmt(R["calibration"]["r2"], 5),
    "ERR_DOWN_60": fmt(by[60]["err_rs_pct"]), "ERR_UP_60": f"−{abs(by[-60]['err_rs_pct']):.1f}",
    "ERR_MAX_RS": fmt(max(abs(r["err_rs_pct"]) for r in sweep)),
    "ERR_MAX_CO": fmt(max(0.05, round(max(abs(r["err_corrected_pct"]) for r in sweep) + 0.004, 2)), 2),
    "RMS_CONST": fmt(R["variable_speed"]["rms_constant"]), "RMS_PER": fmt(R["variable_speed"]["rms_per_frame"], 2),
}
sens_T = dict((round(a, 2), b) for a, b in R["sensitivity_T"]); sens_v = dict((round(a, 2), b) for a, b in R["sensitivity_v"])
vals["SENS_T25"] = fmt((abs(sens_T[0.25]) + abs(sens_T[-0.25])) / 2)
vals["SENS_V10"] = fmt((abs(sens_v[0.1]) + abs(sens_v[-0.1])) / 2)

rows = []
for v in (-60, -40, -20, -10, 10, 20, 40, 60):
    a = v * PPM * T / H
    k = float(scale_factor(v * PPM, T, H))
    rows.append(f"| {v:+d} | {a:+.3f} | {k:.3f} | {100 * (k - 1):+.1f} % |".replace("-", "−"))
vals["TABLE_SCALE"] = "\n".join(rows)
rows = []
for r in sweep:
    rows.append(f"| {r['speed_mm_s']:+d} | {r['gap_rs_mm']:.3f} | {r['err_rs_pct']:+.1f} % | {r['gap_corrected_mm']:.3f} | {r['err_corrected_pct']:+.2f} % | {r['ssim_rs']:.2f} → {r['ssim_corrected']:.2f} |".replace("-", "−"))
vals["TABLE_SWEEP"] = "\n".join(rows)
for tag, f in (("CORRECT", "correct.py"), ("ESTIMATE", "estimate.py"), ("MODEL", "model.py"), ("SIMULATE", "simulate.py"), ("CALIBRATE", "calibrate.py")):
    src = (ROOT / "rsgs" / f).read_text(encoding="utf-8")
    src = re.sub(r'^"""[\s\S]*?"""\n', "", src.lstrip()).replace("from __future__ import annotations\n\n", "").strip()
    vals["CODE_" + tag] = src

t = (ROOT / "blog" / "post.template.md").read_text(encoding="utf-8")
def sub(m):
    return vals[m.group(1)]
out = re.sub(r"\{\{([A-Z0-9_]+)\}\}", sub, t)
missing = re.findall(r"\{\{[A-Z0-9_]+\}\}", out)
assert not missing, missing
(ROOT / "blog" / "post.md").write_text(out, encoding="utf-8")
print("post.md written;", len(out.split()), "words")
