# 1.4 The Gyroscope

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 22 to 29.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-gyroscope/>

> **Key Idea**
>
> A gyroscope vibrates a tiny mass and senses the sideways Coriolis push when the device turns, so it reports rotation rate, not angle. Held still it reads its bias, not zero, and that bias, wandering with time and temperature, is what makes heading drift.

## 1.4.1 How It Actually Works: Coriolis-Effect MEMS Sensing

A MEMS gyroscope has no spinning wheel. It has a mass driven to vibrate back and forth at a fixed frequency, and it exploits the Coriolis effect: in a rotating frame, a mass moving with velocity $\boldsymbol{v}$ feels a sideways force proportional to the rotation rate. Rotating with respect to what, though, is the question that decides what the sensor actually reports. The rotation is rotation with respect to an *inertial* frame, the one introduced in section 1.3.1, whose axes stay fixed against the distant universe and do not turn with the room, the vehicle, or the Earth [111]. Formally the Coriolis acceleration is

$$
\boldsymbol{a}_\mathrm{cor} = -2\,\boldsymbol{\omega}\times\boldsymbol{v}, \tag{1.8}
$$

where $\boldsymbol{\omega}$ is the angular rate we want to measure and $\boldsymbol{v}$ is the drive velocity of the vibrating mass. The device forces $\boldsymbol{v}$ along a known “drive” axis at a known frequency; any rotation $\boldsymbol{\omega}$ about the sensitive axis then pushes the mass along an orthogonal “sense” axis, and a second set of capacitive combs picks up that tiny orthogonal motion (fig. 1.9). Because the drive motion is a known sinusoid, the sense signal can be demodulated at the drive frequency, which pulls the measurement out of low-frequency noise. The demodulated sense amplitude is proportional to $\boldsymbol{\omega}$: a rate gyro, in $^\circ/\mathrm{s}$ or $\mathrm{rad/s}$.

![A MEMS rate gyroscope vibrates a proof mass and demodulates the rotation-induced deflection at the drive frequency into a rate output. (a) The drive, sense and rate axes are orthogonal by construction, since z× x=y.](../img/01_gyro_coriolis.svg)

**Figure 1.9.** A MEMS rate gyroscope vibrates a proof mass and demodulates the rotation-induced deflection at the drive frequency into a rate output. **(a)** The drive, sense and rate axes are orthogonal by construction, since $z\times x=y$. **(b)** *One* proof mass carries *two* orthogonal suspensions, so an accelerometer (fig. 1.4) is the one-mode case and a rate gyroscope the two-mode case. The Coriolis arrow marks the sense *axis* rather than a fixed direction, since the drive velocity alternates and the response alternates with it. **(c)** Each suspension has its own resonance, and the vibration path the panel names is the $g$-sensitivity of section 1.4.3. Panel (c) is a schematic of the canonical second-order response, drawn for shape and ordering rather than measurement; it carries no numbers on its axes, as the provenance sidecar records. Source: `book/figures/01_gyro_coriolis.py`.

This drive-and-sense architecture has a signature weakness: the sense channel also responds to real linear acceleration and to vibration at the drive frequency, because both can move the same mass exactly as eq. (1.8) describes, rotation or not. That coupling is the $g$-sensitivity we meet below, and it is why a gyroscope’s worst behavior often shows up not when it rotates but when it is shaken.

## 1.4.2 Reading the Gyroscope: Still, Rotating, and Drifting

Where the accelerometer always had gravity as a reference, the gyroscope has none it can resolve. Earth’s own rotation is a reference in principle, and section 1.5 shows why a part of this grade cannot use it. A still gyroscope does not read zero. It reads its bias. That one difference sets up everything the sensor does well and badly, and you can feel all of it by hand in three motions, in the same FRD body frame of section 1.2: $x$ forward, $y$ right, $z$ down.

**Hold it still.** With the device motionless the true rate is zero, so by eq. (1.10) the reading is whatever survives when $\boldsymbol{\omega}=\boldsymbol{0}$: the bias plus noise,

$$
\tilde{\boldsymbol{\omega}} = \boldsymbol{b}_g + \boldsymbol{n}_g \qquad (\text{device at rest}), \tag{1.9}
$$

with a small extra constant from the $g$-sensitivity term, because the $1\,g$ of specific force is present even at rest (section 1.4.3). There is no external reference to check this against, the way the accelerometer’s $-g$ on the Down axis checks itself. Whatever nonzero value each axis holds while the device sits still *is* the bias you will be fighting, and it is exactly the number a boot-time calibration measures and subtracts (section 1.4.4).

**Rotate about each axis.** Turn the device and the sign of the reading follows the right-hand rule of section 1.2 exactly. Point the right thumb along a positive body axis, and the fingers curl in the direction of a positive rate. Worked through the three FRD axes, this recovers the familiar roll, pitch, and yaw senses (fig. 1.10):

- **Roll** about $+x$ (forward): drop the right side, carrying $+y$ toward $+z$, and the $x$ channel reads $+\omega_x$.
- **Pitch** about $+y$ (right): raise the nose, carrying $+x$ toward $-z$, and the $y$ channel reads $+\omega_y$.
- **Yaw** about $+z$ (down): turn the nose to the right, carrying $+x$ toward $+y$, and the $z$ channel reads $+\omega_z$.

Each channel reports a rate, not an angle. Hold a steady turn and the reading sits at a constant nonzero value for as long as the motion lasts, then drops back to the bias of eq. (1.9) the instant you stop. This is the mirror image of the accelerometer doublet in section 1.3.2. A push registers as an acceleration and then a deceleration; a steady turn registers as a flat rate step that holds for the whole rotation.

![Right-hand rotation about each FRD body axis: roll (+x), pitch (+y), yaw (+z), each reading a positive rate](../img/01_gyro_rotation.svg)

**Figure 1.10.** The sign of a gyroscope reading follows the right-hand rule. With the right thumb along a positive body axis, the fingers curl in the positive-rate direction: rolling the right side down (about $+x$), pitching the nose up (about $+y$), and yawing the nose to the right (about $+z$) each produce a positive rate on that axis. Source: `book/figures/01_gyro_rotation.py`.

> **Field Note: Check the sign of a turn**
>
> The sign that bites is yaw. In this book’s $z$-down NED/FRD convention a right turn (clockwise seen from above) is a *positive* rate about Down; in a $z$-up ENU stack the same turn reads *negative*. Nothing warns you: the filter runs and heading turns the wrong way. Yaw the device once in a known direction and watch which way $\omega_z$ moves before you trust an integrated angle.

**Rotate it, then hold still and watch it drift.** Attitude is the integral of rate, $\theta(t)=\int_0^t\omega\,dt$, so the last motion is the one that shows why the gyroscope is both useful and dangerous. Rotate the device through a known angle, say a quarter turn in yaw, and the integrated $z$ angle ramps up and settles at $90^\circ$: the gyroscope has measured the rotation cleanly. Now hold the device dead still. The true rate is zero, but eq. (1.9) says the reading is the bias, and integrating a constant bias produces an angle that climbs linearly forever, $\Delta\theta=b_g\,t$, even though nothing is moving. Watch long enough and the white noise adds its own $\sqrt{t}$ wander on top. That is the whole drift story in one gesture: a gyroscope reads rotation faithfully in the moment, then bleeds that reading away through its bias the instant you stop feeding it real motion. Figure 1.11 puts all three motions on one time axis, the rate above and the angle it integrates to below, so the honest quarter turn and the dishonest ramp that follows it can be read against each other. We put numbers on both effects, and on which one dominates over what timescale, in section 1.5.

![Two-panel gyro signal: rate (still-at-bias, +90 deg/s yaw step, still) and integrated angle (ramp to 90 deg then linear bias drift)](../img/01_gyro_signals.svg)

**Figure 1.11.** The gyroscope through three motions (FRD body axes). *Still*, every axis holds at its bias, not zero. *A single-axis yaw* appears as a clean positive rate step on the Down axis (top), integrating to the true $90^\circ$ rotation (bottom). *Still again*, the true rate is zero but the integrated angle keeps climbing, linearly from the bias and as $\sqrt{t}$ from white noise: the drift the rest of the chapter fights. Illustrative synthetic signals (an injected motion profile passed through a noise model at the published gyro density), not a recorded log. Source: `book/figures/01_gyro_signals.py`.

## 1.4.3 What Goes Wrong: Bias Drift, Angle Random Walk, Rate Random Walk

> **Key Idea**
>
> Gyroscope errors are named by how they grow: white noise becomes angle random walk, slow bias wander sets the bias-instability floor, and the bias itself random-walks over long times. Shaking and temperature add more on top.

The gyroscope obeys the same measurement-model shape as the accelerometer,

$$
\tilde{\boldsymbol{\omega}} = \boldsymbol{S}_g\,\boldsymbol{M}_g\,\boldsymbol{\omega} + \boldsymbol{b}_g + \boldsymbol{\Gamma}_g\,\boldsymbol{f} + \boldsymbol{n}_g, \tag{1.10}
$$

with scale factor $\boldsymbol{S}_g$, misalignment $\boldsymbol{M}_g$, bias $\boldsymbol{b}_g$, and white noise $\boldsymbol{n}_g$, plus one new term, $\boldsymbol{\Gamma}_g\,\boldsymbol{f}$, the $g$-sensitivity that couples specific force into the rate reading. The stochastic structure of $\boldsymbol{b}_g$ and $\boldsymbol{n}_g$ is where a gyroscope lives or dies, so we name each process precisely. These definitions are the canonical ones the rest of the book uses (section 1.7.1).

**Angle random walk (ARW).** The gyroscope’s white output noise. Integrate white rate noise to get angle and the angle performs a random walk whose standard deviation grows as $\sqrt{t}$. ARW is the coefficient of that growth, quoted in $^\circ/\sqrt{\mathrm{h}}$. It is the same physical quantity as the noise density, just in navigation units, and it converts by a factor of $60$: a good MEMS gyro’s few thousandths of a degree per second per root-hertz becomes a couple of tenths of a degree per root-hour of ARW. ARW sets how fast heading uncertainty accumulates in the short term.

**Bias instability.** The floor of the slow, correlated bias wander, the minimum of the Allan-deviation curve, quoted in $^\circ/\mathrm{h}$. This is *not* a constant offset you can subtract once. It drifts on timescales of seconds to minutes and is the term that dominates heading error over the medium term. A good industrial gyro holds this floor to a few $^\circ/\mathrm{h}$; the bound a consumer part puts on where its zero may sit across its service life is hundreds of times larger. Those are two different quantities, and the gap between them is still the practical reason phones cannot dead-reckon heading for long without help.

> **Example: Gyro numbers by grade**
>
> The industrial MTi-7 gyro’s noise density, $0.003\,^\circ/\mathrm{s}/\sqrt{\mathrm{Hz}}$ [349], converts to $0.003\times 60 = 0.18\,^\circ/\sqrt{\mathrm{h}}$ of ARW; its bias stability is near $6\,^\circ/\mathrm{h}$. The consumer BMI270 bounds its zero-rate offset at $\pm 0.5\,^\circ/\mathrm{s}$, or $\pm 1800\,^\circ/\mathrm{h}$ [38], an over-lifetime bound three hundred times that in-run floor, though the two are different quantities.

**Rate random walk (RRW).** A slower process still: the bias itself performs a random walk, so beyond the bias-instability timescale the error grows again, quoted in $^\circ/\mathrm{h}/\sqrt{\mathrm{h}}$. RRW is often left in the noise on a short log but shows up on Allan curves that run to long averaging times.

**Scale factor and misalignment.** As with the accelerometer: a true rate reads as $(1+s)$ times itself, and non-orthogonal axes leak rotation between channels. Both are deterministic and calibratable. Scale-factor error matters most during fast turns, where it produces a heading error proportional to the angle turned.

**$g$-sensitivity (acceleration sensitivity).** Linear acceleration bleeds into the rate output through $\boldsymbol{\Gamma}_g$, quoted in $^\circ/\mathrm{s}$ per $g$ (or $^\circ/\mathrm{h}$ per $g$). For a pedestrian this is not a corner case: every footfall is a burst of specific force, and a gyroscope with poor $g$-sensitivity turns that burst into a spurious rotation. It is one reason foot-mounted and pocket-carried IMUs behave differently (section 1.8.2).

**Temperature.** Everything above moves with temperature, and the gyroscope is worse off than the accelerometer because it has no free absolute reference to lean on. A MEMS gyro’s zero-rate bias and scale factor both depend on the drive-mode resonance and the Coriolis pick-off gain, and both shift as the die heats. A consumer gyro’s zero-rate temperature drift over an ordinary warm-up runs to more than a hundred times a good in-run bias-instability floor, moving underneath you during the first minutes of every session and again whenever the workload changes. This is the concrete reason unaided gyro attitude “goes all over the place”: the term that dominates heading drift is itself wandering with temperature, so a bias you measured at boot is stale a few degrees later. It is also why serious systems temperature-table the gyro parameters and re-estimate the bias continuously rather than once (fig. 1.12 and section 1.4.4), and it is the effect the grade comparison later measures head to head across two grades (fig. 1.22).

> **Example: Putting a number on it**
>
> The BMI270 gyroscope specifies a zero-rate bias temperature drift ($\mathrm{TCO}_G$) of order $0.015\,^\circ/\mathrm{s}/\mathrm{K}$ [38]. Over a $20\,\mathrm{K}$ warm-up that is $0.3\,^\circ/\mathrm{s}$, i.e. $1080\,^\circ/\mathrm{h}$, nearly two hundred times the industrial part’s $6\,^\circ/\mathrm{h}$ in-run floor.

![Gyroscope zero-rate bias changes with die temperature in this synthetic chamber cycle. (a) Heating and cooling bias estimates for three axes lie close to their fitted mean temperature-coefficient lines.](../img/01_gyro_bias_temp.svg)

**Figure 1.12.** Gyroscope zero-rate bias changes with die temperature in this synthetic chamber cycle. (a) Heating and cooling bias estimates for three axes lie close to their fitted mean temperature-coefficient lines. The inset shows the magnitude of heading error accumulated in one minute if the fitted $x$-axis bias is held at each temperature. (b) Subtracting each axis’s fitted line reveals the heating–cooling hysteresis; the residual traces are smoothed and vertically offset for clarity. Labels report median and maximum loop widths from the unsmoothed bias bins. A boot-time bias estimate therefore need not remain valid as temperature changes. Values are synthetic (a documented model, not measured). Source: `book/figures/01_gyro_bias_temp.py`.

## 1.4.4 Manual Calibration: Rate-Table and Self-Calibration

The gyroscope splits its calibration the same way its errors split. The bias and the stochastic terms come from holding still. The scale factor and misalignment need a known *motion*. There is no gravity-like free reference for angular rate, which is what makes the gyroscope the harder of the two to calibrate well.

As with the accelerometer, we start with the by-hand version for the intuition it buys, not because it is what ships. Recovering the bias, scale, and misalignment yourself makes it plain which motion exposes which parameter and why the missing free reference stings. It is not the last word. In production these same terms become slowly varying states the estimator tracks online, re-estimated against temperature and corrected continuously once we have the state-estimation machinery of later chapters. Learn the manual procedure first; the automated one wraps a filter around the identical physics.

**Bias and stochastic terms (hold still).** A long stationary log has true rate zero, so its per-axis mean is the turn-on bias $\boldsymbol{b}_g$ (subtract it), and its Allan variance gives ARW, bias instability, and RRW (section 1.7.2). This is the same static step the accelerometer shares, and it is the one every product runs at boot.

**Scale and misalignment (rotate at a known rate).** Mount the sensor on a *rate table* or a repeatable robot arm and command a precise angular rate $\omega_\mathrm{ref}$ about each axis in turn. The scale factor is the ratio of measured to commanded rate, $1+s_k = \bar{\tilde\omega}_k / \omega_\mathrm{ref}$. The rate that appears on the *other* two axes during that single-axis rotation is the misalignment leakage, i.e. the off-diagonal entries of $\boldsymbol{M}_g$. Figure 1.13 plots that measurement as a line, one point per commanded rate, which makes the scale factor a slope fitted across a sweep rather than a ratio read off a single rate. If you lack a rate table, a cruder but genuinely useful check is to rotate the device by a *known angle*, exactly one full turn, and integrate: $\int\tilde\omega\,dt$ should come out to $360^\circ$, and the fractional shortfall is the scale error. It closes the loop on the one number that fast turns punish most.

**Self-calibration without a rate table.** You can often skip the table entirely by borrowing the accelerometer you just calibrated. Between two static poses the gyro, integrated, predicts how the gravity direction should rotate in the body frame; the accelerometer measures where gravity actually ended up. Forcing those to agree across many pose-to-pose rotations is a nonlinear least-squares problem whose solution is the gyro scale, misalignment, and bias, with no external reference beyond gravity and a consistent motion sequence. This accelerometer-aided self-calibration is the gyro half of the equipment-free procedure of Tedaldi and colleagues [315], and it is what makes remark 1.2 runnable on a device you can simply pick up and tumble.

**Remark 1.2 (Runnable).** Both calibration paths, rate-table and accelerometer-aided self-calibration, ship as the fixed-seed script `book/code/01_gyro_calibration`, validated against injected ground truth so the recovered scale, misalignment, and bias can be checked against the values that generated the data.

![Gyroscope scale and misalignment from a known rotation.](../img/01_gyro_ratecal.svg)

**Figure 1.13.** Gyroscope scale and misalignment from a known rotation. Commanding a precise rate about one axis makes the measured-vs-commanded slope the scale factor and the leakage onto the other axes the misalignment; a full-turn integration check needs no rate table at all. On a companion synthetic run the full-turn integral misses $360^\circ$ by $0.8$ to $1.5\%$ per axis, which is the injected scale error recovered to within $0.02$ points, and the recovered cross-axis leakage is a few milliradians (mean about $3.6$, up to $4.8\,\mathrm{mrad}$). Source: `book/figures/01_gyro_ratecal.py`.

## References

[38] Bosch Sensortec GmbH. BMI270: 6-axis, smart, low-power inertial measurement unit for high-performance applications — datasheet. Document BST-BMI270-DS000-08, revision 1.6, March 2026. URL <https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf>.

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[315] David Tedaldi, Alberto Pretto, and Emanuele Menegatti. A robust and easy to implement method for IMU calibration without external equipments. In *2014 IEEE International Conference on Robotics and Automation (ICRA)*, pages 3042–3049, 2014. doi: [10.1109/ICRA.2014.6907297](https://doi.org/10.1109/ICRA.2014.6907297).

[349] Xsens Technologies B.V. (Movella). MTi-7 GNSS/INS: Product specification leaflet. Product leaflet, Movella, May 2023. URL <https://www.xsens.com/hubfs/Downloads/Leaflets/MTi-7.pdf>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Gyroscope", Section 1.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-gyroscope/

```bibtex
@incollection{mohamed2026nvmt-1-4-the-gyroscope,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Gyroscope}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {22--29},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-gyroscope/}
}
```

## For AI agents

- What this is: Section 1.4 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-gyroscope/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-gyroscope/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
