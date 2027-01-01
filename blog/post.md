---
title: From Rolling Shutter to Global Shutter: Making a USB Microscope Measure Moving Things Correctly
date: 2027-01-01
description: A rolling-shutter camera reads its image row by row, so anything that moves is stretched, squeezed or sheared. This post derives the maths, shows how to calibrate the sensor's readout time, and turns a rolling-shutter video into the video a global-shutter camera would have recorded, with code, test videos and numbers.
tags: [Computer Vision, Camera, Metrology, OpenCV]
---

## TL;DR

<div class="callout">

- A **rolling-shutter** sensor exposes its rows one after another, taking a *readout time* $T$ (from a few milliseconds to a few tens of milliseconds for small CMOS cameras). Anything that moves during that time is drawn with the wrong **length** (along the readout direction) or the wrong **shape** (sheared, if it moves along the rows).
- For an object with true speed $v$ (pixels per second), lengths along the readout direction are scaled by $k = 1/(1 - vT/H)$, where $H$ is the number of rows. In my test setup that is **+19.0% to −13.8%** at 60 mm/s. A shorter exposure does **not** fix it.
- $T$ is the only unknown. It can be measured from videos of an object of known length moving **up and down** at a few speeds; a straight-line fit gives $T$ and the scale error together. On my simulated camera: $T$ = **24.00 ± 0.01 ms** (true value 24 ms).
- Correction needs no extra hardware: measure the speed from consecutive frames by phase correlation, then resample each frame's rows by $f = 1 + v_m T/H$. After correction the length error fell from up to **19.0%** to **under 0.05%** across ±60 mm/s.
- When the speed changes from frame to frame, the factor must be computed **per frame**: RMS error 4.4% with one constant factor, **0.06%** per frame.
- Code, test videos, calibration data and every figure are in the repository linked at the end.

</div>

## 1. The problem: a moving object that measures wrong

Imagine a small part sliding past a USB digital microscope on a slow conveyor. You want to measure a distance on it, say the spacing between two features, to a tolerance of a few percent. You record a video, grab a sharp frame, and count pixels. The number is **wrong**, and it is wrong in a *consistent* way: always too long when the part travels one way, always too short when it travels the other, and the error grows with speed.

The cause is not blur and not lens distortion. It is the way the sensor is read out. The photographs below are ordinary examples of the same effect at large scale.

<div class="grid3">
<figure><img src="../data/external/real_propeller.jpg" alt="Aircraft propeller whose blades appear bent"><figcaption>A spinning propeller photographed with a phone: the blades are straight in reality. Photo: Dicklyon, <a href="https://commons.wikimedia.org/wiki/File:Propellor_with_rolling-shutter_artifact.jpg">Wikimedia Commons</a>, CC BY-SA 4.0 (resized).</figcaption></figure>
<figure><img src="../data/external/real_road_sign.jpg" alt="Road sign pole leaning because of rolling shutter"><figcaption>A vertical sign pole that leans, shot from a moving car. Photo: HendrixHammer, <a href="https://commons.wikimedia.org/wiki/File:Rolling-shutter_effect_on_road_sign.jpg">Wikimedia Commons</a>, CC BY-SA 4.0 (resized).</figcaption></figure>
<figure><img src="../data/external/real_globe_still.jpg" alt="Logo globe photographed still"><figcaption>The same object photographed with the camera still… Photo: Bautsch, <a href="https://commons.wikimedia.org/wiki/File:Rolling_Shutter_Globe_still.png">Wikimedia Commons</a>, CC BY-SA 3.0 (re-encoded).</figcaption></figure>
</div>
<div class="grid3">
<figure><img src="../data/external/real_globe_moved.jpg" alt="Logo globe photographed while moving, visibly sheared"><figcaption>…and while moving: the shape is sheared. Photo: Bautsch, <a href="https://commons.wikimedia.org/wiki/File:Rolling_Shutter_Globe_moved.png">Wikimedia Commons</a>, CC0 (re-encoded).</figcaption></figure>
<figure class="span2"><img src="../data/external/global_vs_rolling.gif" alt="Animation comparing a global and a rolling shutter"><figcaption>Global versus rolling shutter filming the same moving scene. Animation: Jacopo Bertolotti, <a href="https://commons.wikimedia.org/wiki/File:Slow_Global_Shutter_vs_Slow_Rolling_Shutter.gif">Wikimedia Commons</a>, CC0.</figcaption></figure>
</div>

In photography this is an aesthetic curiosity. In **measurement** it is a systematic error of 10–20 % that no amount of averaging removes, because it has the same sign every time. The rest of this post is about removing it properly: where it comes from, how large it is, how to calibrate the one unknown number, and how to correct the video in software so that it looks as if it had been recorded with a **global shutter**.

*A note on the numbers.* I use a typical USB-microscope-like camera throughout: 640 × 360 frames at 30 fps and 40 pixels per millimetre (a 9 mm field of view), with a readout time $T = 24$ ms. These are illustrative values; your camera will differ, and the calibration in section 5 is how you find out.

## 2. Two ways to read a sensor

A **global shutter** starts and stops the exposure of *all* pixels at the same instant. The frame is a true snapshot.

A **rolling shutter** (the usual case for cheap CMOS sensors) starts the exposure of the first row, then the next row a moment later, and so on down the sensor. Each row is exposed for the same duration, but the exposure windows are staggered. The time between the first row and the last row being read is the **readout time** $T$.

<figure><img src="../results/figures/fig_timing.png" alt="Timing diagram: global shutter exposes all rows at once, rolling shutter staggers the rows and an object moving down is seen on a later row"><figcaption>Rows versus time. With a global shutter (left) all rows share one exposure window. With a rolling shutter (right) the windows form a staircase, so a moving object is caught on a different row than where it started.</figcaption></figure>

If nothing moves, it does not matter. If the object moves, then the lower rows of the image show the scene a little **later** than the upper rows, and the object has moved on in between. That is the whole effect. Two quantities describe it:

- $H$, the number of rows read along the direction of readout, and
- $T$, the time to read all of them. Their ratio $t_\text{row} = T/H$ is the **line time**: how long one row takes. For my example $t_\text{row} = 24\,\text{ms}/360 = 66.7\,\mu\text{s}$.

A useful way to think about it: **the distortion is set by how many pixels the object moves during one line time**, $v\,t_\text{row}$. At 50 mm/s my object moves 2000 px/s, which is $2000 \times 66.7\,\mu\text{s} = 0.13$ px per row. That sounds tiny, but it accumulates over 360 rows into a 15 % length error.

## 3. It is not motion blur (and exposure time does not fix it)

Two different things happen to a moving object:

| | Motion blur | Rolling-shutter distortion |
|---|---|---|
| Cause | object moves **during one row's exposure** $e$ | object moves **between rows being exposed** |
| Size | $b = \lvert v \rvert\, e$ pixels | $\approx v\,T/H$ as a fraction of the length |
| Effect | edges are smeared | lengths stretched/squeezed; shapes sheared |
| Fixed by shorter exposure? | **yes** | **no** |

The experiment below renders the same scene at the same speed (50 mm/s) with exposures from 0.2 ms to 16 ms. Blur grows linearly with the exposure; the rolling-shutter length error does not move at all.

<figure><img src="../results/figures/fig_exposure_vs_rolling.png" alt="Length error stays at 15 percent while motion blur grows with exposure time"><figcaption>Length error (orange, left axis) stays at about 15.4 % for every exposure; motion blur (green, right axis) grows with it. A faster shutter is still worth having for sharp edges, but it cannot remove this error.</figcaption></figure>

This matters in practice: a common reaction to "my moving measurements are off" is to buy more light and shorten the exposure. That sharpens the edges, and the systematic length error stays exactly where it was.

## 4. The maths

### 4.1 Notation

| Symbol | Meaning |
|---|---|
| $H$ | number of rows read out along the motion axis |
| $T$ | readout time: time from reading the first row to the last (s) |
| $r$ | row index, $0 \ldots H-1$ |
| $v$ | **true** speed of a feature in the image along the rows axis (px/s). $v > 0$: moving in the *same* direction as the readout (towards higher $r$), $v < 0$: against it |
| $v_m$ | speed **measured** from the rolling-shutter video (shift between frames × fps) |
| $L,\ L_m$ | true length and the length measured in the rolling-shutter image |

### 4.2 When is each row taken?

Rows are read evenly over the readout time, so if row 0 is read at time $t_0 = 0$ then row $r$ is read at

$$ t_r = \frac{r}{H}\,T. \tag{1} $$

### 4.3 Where does a moving point appear?

Take one point on the object. At time $0$ it is on row $y_0$; it moves with speed $v$, so at time $t$ it is on row $y_0 + v t$. The sensor records it on row $r$ if that row is being read **exactly when the point is there**:

$$ r = y_0 + v\,t_r = y_0 + v\,\frac{r}{H}T . \tag{2} $$

Collect the terms in $r$:

$$ r\left(1 - \frac{vT}{H}\right) = y_0 \quad\Longrightarrow\quad r = \frac{y_0}{1 - vT/H}. \tag{3} $$

So every row coordinate is multiplied by the same factor, and therefore so is every **length** along the motion axis: two points $\Delta y$ apart appear $\Delta r$ apart with

$$ \boxed{\;k = \frac{\Delta r}{\Delta y} = \frac{1}{1 - vT/H}\;}. \tag{4} $$

Read this off:

- moving **with** the readout ($v > 0$): $k > 1$, objects look **longer**;
- moving **against** it ($v < 0$): $k < 1$, objects look **shorter**;
- for small $vT/H$, $k \approx 1 + vT/H$: the error is roughly "pixels moved per row, times the number of rows";
- lengths **across** the motion (along a row) are untouched, because one row is read in one go.

Worked example with my setup ($H = 360$, $T = 24$ ms, 40 px/mm): at $v = +50$ mm/s $= 2000$ px/s, $vT/H = 2000 \times 0.024 / 360 = 0.1333$ and $k = 1/(1 - 0.1333) = 1.154$: a **+15.4 %** error. At $v = -50$ mm/s, $k = 1/(1 + 0.1333) = 0.882$: **−11.8 %**. The rendered videos agree to the digit (figure below).

<figure><img src="../results/figures/fig_scale_vs_speed.png" alt="Apparent length error versus speed: theory curves for three readout times and simulated measurements on top of the 24 ms curve"><figcaption>Equation (4) for three readout times (lines) and the length error measured on rendered rolling-shutter video at 24 ms (circles).</figcaption></figure>

| Speed (mm/s) | $vT/H$ | $k$ | Length error |
|---|---|---|---|
| −60 | −0.160 | 0.862 | −13.8 % |
| −40 | −0.107 | 0.904 | −9.6 % |
| −20 | −0.053 | 0.949 | −5.1 % |
| −10 | −0.027 | 0.974 | −2.6 % |
| +10 | +0.027 | 1.027 | +2.7 % |
| +20 | +0.053 | 1.056 | +5.6 % |
| +40 | +0.107 | 1.119 | +11.9 % |
| +60 | +0.160 | 1.190 | +19.0 % |

**How slow is "slow enough"?** To keep the error below $\varepsilon$ you need $\lvert v \rvert \le \varepsilon H / T$. For $\varepsilon = 0.5\,\%$ that is $0.005 \times 360 / 0.024 = 75$ px/s, about **1.9 mm/s** here. Any conveyor faster than a crawl needs correction.

### 4.4 The speed you measure is distorted too

You do not know the true speed $v$. You only see the video, and the video is itself distorted. A feature sits on row $r_n = k\,(y_0 + v\,n\,\Delta t)$ in frame $n$, so it moves $k\,v\,\Delta t$ rows per frame, and the speed you measure from frame to frame is

$$ v_m = k\,v = \frac{v}{1 - vT/H}. \tag{5} $$

Invert it. Starting from (5), $v = v_m (1 - vT/H)$, so $v\,(1 + v_m T/H) = v_m$:

$$ v = \frac{v_m}{1 + v_m T/H}. \tag{6} $$

Put (6) into $1 - vT/H$ and simplify: $1 - vT/H = 1/(1 + v_m T/H)$. Hence, in terms of measured quantities only,

$$ \boxed{\;k = 1 + \frac{v_m T}{H}, \qquad L = \frac{L_m}{1 + v_m T/H}\;}. \tag{7} $$

That is the entire length correction: **measure the speed from the video, multiply by $T/H$, add one, divide.** No knowledge of the true speed is needed. (At $v = 50$ mm/s the video shows $v_m = 2308$ px/s = 57.7 mm/s. My rendered video measures 57.6 mm/s.)

### 4.5 Motion along the rows: shear

If the object moves **along** a row (horizontally, with speed $v_x$), the lengths along the motion do not change, but each row is taken a little later than the one above, so each row is shifted a bit more than the previous one. Vertical edges lean (they are **sheared**) by

$$ \frac{\Delta x}{\Delta r} = v_x\,\frac{T}{H} \quad\text{pixels per row.} \tag{8} $$

This is the leaning sign pole and the sheared globe in the photos. Note the practical consequence: a distance between two points on the **same row** is captured at one instant, so it is exact. If the only thing you measure is a distance along the row direction, mounting the camera so that the motion runs along the rows makes that measurement immune to rolling-shutter stretching. Points on different rows pick up a sideways offset from the shear (8), so other distances need the correction.

### 4.6 The full correction: resample the rows

Choose a reference row $r_0$ whose capture time is the instant you want the whole frame to represent. A global-shutter frame $G$ at that instant and the rolling-shutter frame $I$ are related by the motion that happened between the two capture times. Row $r$ of $I$ was captured $(r - r_0)T/H$ after the reference instant; in that time a feature moved by $v\,(r - r_0)T/H$ rows and $v_x\,(r - r_0)T/H$ columns:

$$ I(r, x) = G\!\left(r - v\,\tfrac{(r - r_0)T}{H},\; x - v_x\,\tfrac{(r - r_0)T}{H}\right). \tag{9} $$

To build $G$ at row $y$, solve $y = r - v(r-r_0)T/H$ for $r$. With (6) this gives

$$ r = r_0 + (y - r_0)\,f,\qquad f = 1 + \frac{v_m T}{H}, \qquad x_\text{src} = x + v_x\,\frac{(r - r_0)\,T}{H}, \tag{10} $$

and

$$ G(y, x) = I\big(r_0 + (y - r_0)f,\; x_\text{src}\big). $$

In words: **to make global-shutter row $y$, read rolling-shutter row $r_0 + (y-r_0)f$, shifted sideways by the shear**. Rows whose source falls outside the frame have no data and are marked invalid (the black bands in the pictures). Choosing $r_0$ in the middle of the frame splits those missing rows between top and bottom; choosing $r_0 = 0$ (the first row) puts them all at one end.

*Two subtleties.* To first order the sideways speed $v_x$ is measured without distortion (a feature moves $v_x\Delta t$ columns between two frames, on the same row), so it can be used directly in (10). And $f$ uses the speed **of that frame**, not an average. If the speed changes, so does the distortion.

### 4.7 What the model assumes

1. Rows are read at a constant rate (true for most sensors; check the datasheet or calibrate).
2. The whole visible object moves rigidly at one speed (no rotation, no strong perspective or depth change).
3. The speed is roughly constant **within** one frame time $T$ (it may change from frame to frame).
4. The readout direction is the image rows axis you assumed (a camera rotated by 90° swaps the roles of the two formulas above).
5. $T$ is known. That is the next section.

## 5. Finding $T$: calibration

$T$ depends on the sensor and the camera mode (resolution, frame rate, binning), so it has to be found for *your* mode. Datasheets rarely give it.

**Idea.** From (7), the ratio of a measured length to the true length is $R = L_m/L = 1 + v_m T/H$, a straight line in the measured speed. If you also have the wrong pixels-per-millimetre scale, the whole line is multiplied by the scale error $s$:

$$ R = s\left(1 + \frac{T}{H}\,v_m\right) = s + \frac{s\,T}{H}\,v_m . \tag{11} $$

A straight-line fit of $R$ against $v_m$ gives an intercept $s$ (height at zero speed: 1 if your scale is right) and a slope $s\,T/H$. Hence

$$ \boxed{\;T = \frac{H\cdot\text{slope}}{\text{intercept}}\;}. \tag{12} $$

(If you forget to divide by the intercept and your scale is 2.5 % off, your $T$ is 2.5 % off. I made exactly that mistake while writing the code for this post, and the simulation exposed it: the fit returned 23.4 ms for a true 24 ms.)

**Recipe.**

1. Make a target with features at a **known spacing** (a printed ruler, a bar chart, a grid of lines, a part whose dimensions you trust).
2. Record it moving **up and down** (both directions) at 5–9 different speeds, including almost zero. The speeds need not be controlled or exact, because $v_m$ is measured from the video.
3. For each recording: measure the mean feature spacing in many frames (sub-pixel edge or centroid), divide by the true spacing to get $R$; measure $v_m$ by phase correlation.
4. Fit the line, read off $T$ with (12) and $s$ as the intercept.

**Why both directions?** With one direction only, all points lie on one side of the $v_m = 0$ axis, and a tilt (larger $T$) is almost indistinguishable from a shift (different scale). Points on both sides pin down the intercept independently of the slope, so $T$ and the scale come out separately.

I rendered 9 runs (−60 … +60 mm/s) with a 2 % speed ripple and deliberately told the analysis the wrong scale (41 instead of 40 px/mm):

<figure><img src="../results/figures/fig_calibration.png" alt="Calibration: ratio of measured to true bar spacing versus measured speed with a straight-line fit"><figcaption>Calibration fit. The line recovers both the readout time and the 2.44 % scale error that I planted.</figcaption></figure>

| | Fit | Truth |
|---|---|---|
| Readout time $T$ | **24.00 ± 0.01 ms** | 24.0 ms |
| Scale at zero speed $s$ | **0.9756** | 0.9756 (= 40/41) |
| $R^2$ of the line | 1.00000 | |

Real data are noisier than this. Use more runs, make sure the speed is **smooth** (stops and jerks confuse the speed estimator), start and stop outside the field of view, and repeat the calibration after anything that changes the mode (resolution, fps, exposure mode) or the optics (height or zoom changes px/mm, which shows up in $s$).

## 6. Correcting a video, step by step

<figure><img src="../results/figures/fig_pipeline.png" alt="Pipeline: frames, phase correlation shift, measured speed, factor f, row resampling, global-shutter frame"><figcaption>The correction pipeline. Only $T$ must be known beforehand.</figcaption></figure>

1. **Measure the shift** between neighbouring frames by *phase correlation* (`cv2.phaseCorrelate`): it finds the translation that best aligns two images, to a fraction of a pixel, and works on any textured scene.
2. **Convert to a speed per frame**: $v_m = \text{shift} \times \text{fps}$, averaged over the shift before and after each frame.
3. **Compute the factor** $f = 1 + v_m T/H$ for that frame.
4. **Resample the rows** with (10) using `cv2.remap`, including the sideways shear if there is horizontal motion, and mark the rows that have no source as invalid.
5. Measure on the corrected frame, and ignore the invalid rows.

The whole correction is one short function, `correct_frame` in [`rsgs/correct.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/correct.py). The speed estimate is `frame_shifts` and `speed_per_frame` in [`rsgs/estimate.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/estimate.py). The repository has the complete, tested code.

### What it looks like

The three panels are the **ground truth** (what a global-shutter camera would have recorded), the **rolling-shutter** video, and the **corrected** video, for the same motion. Press play; the overlay on the bar-target videos measures the spacing of the bars in the current frame (true spacing: 2.00 mm).

<figure class="video"><video controls muted loop playsinline preload="metadata" src="../data/videos/bars_moving_down/comparison.mp4"></video><figcaption>Bar target moving <b>with</b> the readout at 50 mm/s. The rolling-shutter spacing reads about 2.31 mm (+15 %); the corrected spacing reads 2.00 mm.</figcaption></figure>

<figure class="video"><video controls muted loop playsinline preload="metadata" src="../data/videos/bars_moving_up/comparison.mp4"></video><figcaption>The same target moving <b>against</b> the readout: now the spacing is too short (about 1.76 mm, −12 %), and the correction fixes it with the opposite sign automatically.</figcaption></figure>

<figure><img src="../results/figures/fig_frames_bars.png" alt="Still frames of the bar target: ground truth, rolling shutter, corrected, and difference images"><figcaption>One frame of the bar target. The difference image (bottom right) is almost black after correction. The bright bands at the top and bottom are rows for which no data exist.</figcaption></figure>

The same thing on a real photograph of a circuit board (CC0, Wikimedia Commons), which is a much more realistic texture than my bars:

<figure class="video"><video controls muted loop playsinline preload="metadata" src="../data/videos/circuit_board_moving_down/comparison.mp4"></video><figcaption>Circuit-board photo sliding past the camera at 50 mm/s. Rolling shutter stretches the board vertically; the correction restores it. Scene: "Close-up of a VHS Player Circuit Board", DiscoA340, CC0, Wikimedia Commons (resized).</figcaption></figure>

<figure><img src="../results/figures/fig_frames_board.png" alt="Circuit board moving up: ground truth, squeezed rolling shutter frame, corrected frame"><figcaption>Circuit board moving against the readout (−40 mm/s): the rolling-shutter frame is squeezed; the corrected frame matches the ground truth.</figcaption></figure>

### Motion along the rows: shear

<figure class="video"><video controls muted loop playsinline preload="metadata" src="../data/videos/circuit_board_sideways/comparison.mp4"></video><figcaption>Sideways motion at 120 mm/s. Each row is shifted slightly more than the one above it, so round things turn into ovals and verticals lean. Applying (10) with the measured $v_x$ shears them back.</figcaption></figure>

<figure><img src="../results/figures/fig_frames_shear.png" alt="Sideways motion: the rolling shutter frame is sheared, the corrected frame is upright"><figcaption>Shear: the discs and slots lean in the rolling-shutter frame and are upright again after correction. The slanted black edges are columns that the shift moved outside the frame.</figcaption></figure>

## 7. How well does it work?

I measured the mean bar spacing (true: 2.00 mm) on independent test clips that were **not** used for calibration, at 12 speeds in both directions, using only the calibrated $T$ and the speed estimated from the rolling-shutter video itself.

| Speed (mm/s) | Raw spacing (mm) | Raw error | Corrected spacing (mm) | Corrected error | SSIM raw → corrected |
|---|---|---|---|---|---|
| −60 | 1.724 | −13.8 % | 2.000 | +0.00 % | 0.13 → 0.99 |
| −50 | 1.764 | −11.8 % | 2.000 | −0.01 % | 0.15 → 0.99 |
| −40 | 1.807 | −9.6 % | 2.000 | −0.01 % | 0.17 → 0.99 |
| −30 | 1.852 | −7.4 % | 2.000 | −0.02 % | 0.20 → 0.99 |
| −20 | 1.899 | −5.1 % | 2.000 | −0.00 % | 0.29 → 0.99 |
| −10 | 1.948 | −2.6 % | 1.999 | −0.03 % | 0.56 → 0.99 |
| +10 | 2.055 | +2.7 % | 2.000 | +0.01 % | 0.60 → 0.99 |
| +20 | 2.113 | +5.6 % | 2.000 | −0.02 % | 0.31 → 0.99 |
| +30 | 2.174 | +8.7 % | 2.000 | +0.00 % | 0.23 → 0.99 |
| +40 | 2.239 | +11.9 % | 2.000 | +0.00 % | 0.19 → 0.99 |
| +50 | 2.308 | +15.4 % | 2.000 | −0.02 % | 0.18 → 0.99 |
| +60 | 2.381 | +19.0 % | 2.000 | −0.00 % | 0.16 → 0.99 |

<figure><img src="../results/figures/fig_error_vs_speed.png" alt="Length error and SSIM before and after the correction versus speed"><figcaption>Left: the length error is a smooth function of speed before correction and essentially zero after. Right: similarity to the true global-shutter frame (SSIM) jumps from about 0.15–0.6 to about 0.99.</figcaption></figure>

*Honest caveat.* The simulator and the correction share the same row-timing model. What this experiment verifies is the **whole software chain** (speed estimation from distorted images, the calibration regression, the resampling, and the measurement), not the physics. The physics is the standard, well-documented behaviour of CMOS row readout, and the real photographs above show it. Real cameras add lens distortion, non-constant row timing, noise, vibration and imperfect targets, so expect a residual error larger than the near-zero figures above (this is why the calibration must use real recordings of a known length).

### When the speed changes

Hand-moved or jittery setups do not move at a constant speed, and the distortion changes with the speed. In this test the speed swings between 20 and 60 mm/s with a period of 1.2 s:

<figure class="video"><video controls muted loop playsinline preload="metadata" src="../data/videos/bars_changing_speed/comparison.mp4"></video><figcaption>Speed changing continuously. The raw spacing oscillates with the speed; the corrected spacing stays at 2.00 mm.</figcaption></figure>

<figure><img src="../results/figures/fig_variable_speed.png" alt="Speed profile and length error over time for no correction, one constant factor, and a per-frame factor"><figcaption>One constant factor (purple) removes only the average distortion. The per-frame factor (blue) follows the speed and leaves about 0.06 % RMS error.</figcaption></figure>

### What if the calibration or the speed estimate is off?

<figure><img src="../results/figures/fig_sensitivity.png" alt="Remaining length error versus error in T and versus error in measured speed"><figcaption>The remaining error grows linearly with the error in $T$ or in the measured speed.</figcaption></figure>

The correction removes a fraction of the error equal to how well you know $T$ and $v_m$: a 25 % error in $T$ leaves about 3.3 % length error at 50 mm/s (instead of 15 %), a 10 % error in the speed leaves about 1.3 %. So a calibration good to a few percent turns a 15 % error into well under 1 %.

## 8. The code

All the code is open on GitHub: **[github.com/shivamd2502/rolling-to-global-shutter](https://github.com/shivamd2502/rolling-to-global-shutter)**. It is a small Python package (`rsgs`: *rolling shutter → global shutter*), and each file maps onto a section of this post.

| File | What it does | Section |
|---|---|---|
| [`rsgs/model.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/model.py) | the formulas: scale factor, measured and true speed, correction factor, shear, blur | 4 |
| [`rsgs/simulate.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/simulate.py) | renders a global-shutter or rolling-shutter camera looking at a moving scene, with motion blur and noise | 2–3 |
| [`rsgs/estimate.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/estimate.py) | speed per frame from the video, by phase correlation | 6 |
| [`rsgs/correct.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/correct.py) | the row resampling that emulates a global shutter, and the valid-pixel mask | 4.6, 6 |
| [`rsgs/calibrate.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/calibrate.py) | the straight-line fit that gives the readout time and the scale error | 5 |
| [`rsgs/measure.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/measure.py), [`rsgs/metrics.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/metrics.py) | sub-pixel bar spacing; SSIM and RMSE against the ground truth | 7 |
| [`rsgs/targets.py`](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/rsgs/targets.py) | the measurement target and the tiling of the circuit-board photo | 6 |
| [`scripts/`](https://github.com/shivamd2502/rolling-to-global-shutter/tree/main/scripts) | the experiments, the video rendering and the figures behind this post | 5–7 |
| [`tests/`](https://github.com/shivamd2502/rolling-to-global-shutter/tree/main/tests) | unit tests for the formulas and for the whole measurement chain | all |

The repository also holds every test video (`data/videos/`), the figures, the numeric results, and the credits for the third-party images. The [README](https://github.com/shivamd2502/rolling-to-global-shutter/blob/main/README.md) explains how to reproduce everything and how to run the correction on your own video.

## 9. Where it breaks

- **Speed changes inside one frame time.** The model takes one speed per frame. If the speed varies a lot within 24 ms (jerks, vibration), a residual error remains.
- **Not a rigid translation.** Rotation, strongly varying depth, or several objects moving at different speeds each need their own correction; one global factor is wrong for all of them.
- **Motion blur and rolling shutter together.** The blur remains after correction. Use a short exposure *and* the correction.
- **No texture.** Phase correlation needs some texture or edges; a blank or perfectly periodic scene makes the speed estimate ambiguous (my bar target deliberately has random dots and random bar contrast for this reason).
- **Non-linear readout or lens distortion.** Some sensors read in two interleaved halves or pause between rows; the straight-line model of (1) is then only approximate. The calibration residuals will show it.
- **Dropped frames.** The shift between frames becomes twice as large and the speed estimate is wrong. Use timestamps, not the frame index, for the fps.
- **A reference frame with missing rows.** The corrected frame has no data for some rows at one edge. Choose the reference row so that the region you measure stays inside.

## 10. Alternatives to correcting in software

1. **Use a real global-shutter camera.** The cleanest fix when the budget allows.
2. **Strobe the light.** If the scene is dark except for a pulsed LED, you can turn a rolling shutter into a global one **optically**: pick an exposure $e$ longer than $T$. All rows are then open simultaneously during a window of length $e - T$; fire a flash of duration $\tau \le e - T$ inside that window. Every row sees the same instant and the motion blur is only $\lvert v \rvert\tau$. With $T = 24$ ms and $e = 33$ ms (the longest possible at 30 fps) that leaves a 9 ms window. Ambient light must be low, or it smears the result.
3. **Orient the camera so the motion runs along the rows.** Then distances measured along a single row are unaffected (section 4.5); only shear appears between rows.
4. **Slow down.** Error ∝ speed, so halving the speed halves the error.
5. **Read fewer rows / faster mode.** The effect depends on the line time $T/H$. A faster sensor mode (lower line time) helps; simply cropping rows often reduces $T$ and $H$ together, so check by calibrating both modes instead of assuming.

## 11. Cheat sheet

| Question | Answer |
|---|---|
| How big is the error? | $k - 1 \approx v\,T/H = v \cdot t_\text{row}$ (pixels moved per row × rows) |
| Which sign? | $+$ moving with the readout (longer), $-$ against it (shorter) |
| Does a shorter exposure help? | No. It only reduces blur, $b = \lvert v \rvert e$ |
| Corrected length | $L = L_m\,/\,(1 + v_m T/H)$, $v_m$ measured from the video |
| Corrected frame | row $r_0 + (y - r_0)f$, $f = 1 + v_m T/H$; shift sideways by $v_x (r - r_0) T/H$ |
| How to get $T$ | fit $R = s(1 + v_m T/H)$ on runs up **and** down; $T = H \cdot \text{slope}/\text{intercept}$ |
| Speed changes? | use one factor **per frame** |
| Best fix | global-shutter sensor, or a flash inside the common exposure window $e - T$ |

## 12. Files, licences and credits

- **Repository:** [github.com/shivamd2502/rolling-to-global-shutter](https://github.com/shivamd2502/rolling-to-global-shutter): code (MIT), test videos, figures, data and this post.
- **Code:** MIT licence, in the `rsgs/` package and `scripts/` on GitHub.
- **Generated data:** all test videos (`data/videos/<scene>/{global_shutter,rolling_shutter,corrected,comparison}.mp4`), frames and figures are produced by the scripts above from the synthetic target and the CC0 circuit-board photo.
- **Third-party images** (Wikimedia Commons; authors and licences in `data/external/ATTRIBUTION.md`): propeller photo (Dicklyon, CC BY-SA 4.0), road sign (HendrixHammer, CC BY-SA 4.0), globe pair (Bautsch, CC BY-SA 3.0 / CC0), global-vs-rolling animation (Jacopo Bertolotti, CC0), circuit board (DiscoA340, CC0). Some are resized or re-encoded copies.
- **No proprietary data:** nothing in this project comes from an employer's hardware, footage or source code. The scenes are synthetic or openly licensed.

*Further reading:* the Wikipedia article on **Rolling shutter**, and the OpenCV documentation for `phaseCorrelate` and `remap`.
