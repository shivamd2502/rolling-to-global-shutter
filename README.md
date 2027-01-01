# Rolling shutter → global shutter

Turn a **rolling-shutter** video (e.g. from a USB digital microscope) into the video a **global-shutter** camera would have recorded, so that lengths and shapes of moving objects can be measured correctly.

The full write-up (maths, calibration, code walkthrough, results) is in [`blog/index.html`](blog/index.html), with its Markdown source in [`blog/post.md`](blog/post.md).

| | |
|---|---|
| Problem | Rows are exposed one after another over a readout time *T*. A feature moving with speed *v* (px/s) is stretched by *k = 1 / (1 − vT/H)* (*H* = rows). |
| Correction | measure speed *vₘ* from the video, *f = 1 + vₘT/H*, resample rows `r = r₀ + (y − r₀)·f` (plus sideways shear for motion along the rows). |
| Calibration | fit `R = s(1 + (T/H)·vₘ)` on runs of a known-length target moving up **and** down; `T = H·slope/intercept`. |
| Result (simulated 640×360, 30 fps, T = 24 ms) | length error up to **±19 %** → **< 0.05 %**; T recovered as 24.00 ± 0.01 ms. |

## Layout

```
rsgs/            the library: model (formulas), simulate, estimate (phase correlation), correct, calibrate, measure, metrics, video
scripts/         01 fetch open-licensed images · 02 experiments · 03 render videos · 04 figures · 05 build the blog
tests/           unit tests for the maths and the whole chain
data/external/   open-licensed photos/animations from Wikimedia Commons  (credits: ATTRIBUTION.md)
data/videos/     test videos per scene: global_shutter / rolling_shutter / corrected / comparison (.mp4)
results/         results.json, csv tables, figures/, example frames/
blog/            post.template.md → post.md → index.html (standalone page, maths pre-rendered)
```

## Reproduce

```bash
pip install -r requirements.txt pytest
python -m pytest tests
python scripts/01_fetch_assets.py     # downloads the CC images (rate-limited, polite)
python scripts/02_experiments.py      # calibration + speed sweep + sensitivity + variable speed -> results/
python scripts/03_videos.py           # test videos -> data/videos/
python scripts/04_figures.py          # figures -> results/figures/
python scripts/05_build_blog.py       # fills numbers/code into the post; then:
cd blog/tools && npm install && node build.mjs
```

## Use it on your own video

```python
import cv2
from rsgs import frame_shifts, speed_per_frame, correct_frame

frames = [...]                      # list of BGR or grey frames, consecutive
fps, T = 30.0, 0.024                # T: readout time from the calibration (see the post, section 5)
v = speed_per_frame(frame_shifts(frames), fps)        # (n, 2): vx, vy in px/s, measured from the video itself
fixed = [correct_frame(f, v[k, 1], T, vx_measured=v[k, 0])[0] for k, f in enumerate(frames)]
```

The readout direction is assumed to run along the image rows (top to bottom). Rotate the frames first if your sensor reads the other way.

## Honest limits

The test videos are **simulated** with the same row-timing model the correction uses, so they verify the software chain (speed estimation, calibration fit, resampling, measurement), not the physics of any particular sensor. Real cameras add lens distortion, non-constant row timing and noise; always calibrate on recordings from your own camera. See section 9 of the post.

## Licences

Code: MIT. Images from Wikimedia Commons keep their own licences (CC0, CC BY, CC BY-SA), listed with authors in [`data/external/ATTRIBUTION.md`](data/external/ATTRIBUTION.md). No data or source code from any employer is used.
