# 1.7 Assessing a Sensor Before You Trust It

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 47 to 51.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/>

> **Key Idea**
>
> Every random sensor error is one of a few noise types, and the Allan variance tells them apart from one still recording. Calibration removes the repeatable errors; the random ones can only be measured and handed to the filter as its noise numbers.

## 1.7.1 Noise Taxonomy: White Noise, Bias Instability, Random Walks

We have now met the same handful of noise processes three times, under sensor-specific names. Here we fix one vocabulary and one set of units for the whole book. These are the canonical definitions the rest of the chapters inherit. Every stochastic IMU error is one of a small number of power-law noise processes, distinguished by how their effect grows with averaging time, which is exactly what the Allan variance (section 1.7.2) measures.

- **White noise (ARW / VRW).** Uncorrelated sample-to-sample noise, flat in frequency. Its natural units are a *noise density*: $\mu\mathrm{g}/ \sqrt{\mathrm{Hz}}$ for accelerometers, $^\circ/\mathrm{s}/\sqrt{\mathrm{Hz}}$ for gyroscopes. When integrated once, it produces a random walk in the integrated quantity: *angle random walk* (ARW, $^\circ/\sqrt{\mathrm{h}}$) for a gyroscope’s heading, *velocity random walk* (VRW, $(\mathrm{m/s})/ \sqrt{\mathrm{h}}$) for an accelerometer’s velocity. ARW/VRW and noise density are the same physical quantity in different units.
- **Bias instability.** The slow, correlated wander of the bias, a flicker-noise ($1/f$) process. It is the *floor* of the Allan-deviation curve and the practical limit on how well a constant-bias calibration can ever hold. Units: $\mu\mathrm{g}$ (accel), $^\circ/\mathrm{h}$ (gyro). This is what a datasheet’s “in-run bias stability” reports.
- **Rate/acceleration random walk (RRW).** The bias itself performs a random walk, so error re-grows at long averaging times. Units: $^\circ/\mathrm{h}/ \sqrt{\mathrm{h}}$ (gyro) and $(\mathrm{m/s^2})/\sqrt{\mathrm{h}}$ (accel; the same quantity is sometimes written $\mu\mathrm{g}\,\sqrt{\mathrm{Hz}}$).
- **Constant / turn-on bias.** A fixed offset per power cycle. Deterministic within a run; removable by a per-boot calibration. Units: $\mu\mathrm{g}$, $^\circ/\mathrm{h}$.
- **Deterministic errors.** Scale factor (ppm or %), misalignment / cross-axis (% or mrad), nonlinearity (% of full scale), and temperature coefficients ($\mathrm{mg/K}$, $^\circ/\mathrm{h}/\mathrm{K}$). Repeatable, hence calibratable.

The one distinction that governs every design decision: deterministic errors are *removed* by calibration, while stochastic errors are only *characterized*, and their magnitudes become the noise numbers a filter needs. You cannot subtract a random walk. You can only tell the filter how big it is.

## 1.7.2 Allan Variance: Reading the Curve

> **Key Idea**
>
> Average a still recording over longer and longer windows and watch how its spread changes. Each noise type falls, flattens, or rises with its own slope on a log-log plot, so one plot names them all.

A single standard-deviation number cannot tell white noise apart from a slow bias drift. Both inflate the variance, but they hurt a navigation system completely differently. The Allan variance separates them by asking a smarter question: how does the signal’s variability change as you average over longer and longer windows? White noise averages away as you widen the window; a slow drift does not. Plot the answer against window length and each noise process announces itself with its own slope. That is the whole reason Allan variance, borrowed from atomic-clock characterization [7], became the standard tool for inertial sensors [71, 135].

The recipe is mechanical. Record a long static log, ideally several hours, with the device dead still so the true rate is zero and everything you see is error. Split it into bins of length $\tau$. Average each bin to get a sequence of bin means $\bar{y}_i(\tau)$. The Allan variance is half the mean-squared difference between *successive* bin means,

$$
\sigma_A^2(\tau) = \frac{1}{2}\,\operatorname{\mathbb{E}}\!\big[(\bar{y}_{i+1}(\tau)-\bar{y}_i(\tau))^2\big], \tag{1.19}
$$

and the Allan deviation is $\sigma_A(\tau)=\sqrt{\sigma_A^2(\tau)}$. Sweep $\tau$ from the sample interval up to a large fraction of the log length and plot $\sigma_A(\tau)$ against $\tau$ on log–log axes. The differencing is the key: it makes the statistic sensitive to how much the signal *changed* between adjacent windows, so a slow drift, which changes a lot between long windows, stops averaging away and turns the curve back upward.

The payoff is that each noise process is a straight line of known slope on that plot, so you read the coefficients straight off (fig. 1.21):

- **Slope $-1/2$** (falling): white noise. Read ARW/VRW at $\tau=1\,\mathrm{s}$; the value of $\sigma_A$ there is the random-walk coefficient.
- **Slope $0$** (flat minimum): bias instability. The height of the Allan-deviation floor is the bias-instability magnitude (up to a known constant factor $\approx 0.664$).
- **Slope $+1/2$** (rising): rate/acceleration random walk, read off the rising tail at long $\tau$.

So one plot, from one static log, hands you three of the four stochastic numbers your filter will need, with units, and specific to *your* device rather than the datasheet’s median part. That is the diagnosis. The next two subsections turn it into a budget.

![The flagship diagnostic: on log–log axes the Allan deviation of a static IMU log (real TUM VI gyro x, with a synthetic injected-truth run for comparison) falls at slope -1/2 (white-noise ARW/VRW), flattens at its minimum (bias instability), and rises at slope...](../img/01_allan_deviation.svg)

**Figure 1.21.** The flagship diagnostic: on log–log axes the Allan deviation of a static IMU log (real TUM VI gyro $x$, with a synthetic injected-truth run for comparison) falls at slope $-1/2$ (white-noise ARW/VRW), flattens at its minimum (bias instability), and rises at slope $+1/2$ (random walk). Read each coefficient off its region. Source: `book/figures/01_allan_deviation.py`.

## 1.7.3 Calibration in Practice: Static, Six-Position, and Field Calibration

Calibration removes the deterministic errors of eq. (1.5) and eq. (1.10). Three procedures cover almost every practical need, in increasing order of effort.

**Static bias calibration (seconds).** Hold the device still and average. For the gyroscope the true rate is zero, so the mean of a few seconds of samples per axis *is* the turn-on bias $\boldsymbol{b}_g$; subtract it. This is the single highest-value five seconds in any inertial system, and every serious product does it at boot. It does not touch bias instability, which keeps wandering after you subtract, but it kills the constant offset that would otherwise dominate the linear drift of section 1.5.

**Six-position accelerometer calibration (minutes).** Rest the device on each of its six faces in turn; in each pose exactly one axis reads $\pm g$ and the others zero, which gives bias and scale per axis (eq. (1.6)), and adding tilted poses recovers the misalignment matrix $\boldsymbol{M}_a$ (eq. (1.7)). This is the accelerometer’s multi-position method, developed in full in section 1.3.4; a flat table and careful hands remove most of the deterministic accelerometer error.

**Field / ellipsoid calibration (magnetometer, and gyro scale).** The magnetometer exploits the constant-magnitude constraint: rotate through many orientations, fit an ellipsoid, take its center as the hard-iron offset and its shape as the soft-iron distortion, and map it back to a sphere (section 1.6.5 and eq. (1.18)), then confirm the sphere’s radius against the World Magnetic Model. Gyroscope scale factor needs a known rotation: a rate table, an accelerometer-aided self-calibration, or integrating a full manual $360^\circ$ turn and checking it closes (section 1.4.4).

The rule that saves grief: *calibration is not a noise reducer.* It removes the repeatable part. Whatever the Allan variance shows as bias instability, ARW, and RRW survives every calibration you can run, which is precisely why we characterize those separately and hand them to the filter rather than trying to remove them. And because the deterministic terms drift with temperature, a calibration is only valid near the temperature it was taken at (fig. 1.7). Production systems that care re-run the static bias step often and table the rest against temperature, which is the online calibration of sections 2.3.1 and 2.3.6.

## 1.7.4 A Worked Assessment: From Raw Log to Noise Budget

Now we put the method together end to end. The goal of this subsection is a single deliverable: a table of noise numbers, with units, that the state-estimation chapter imports directly as its filter’s $\boldsymbol{Q}$ and $\boldsymbol{R}$ seed values. We use two anchors, and it is worth being precise about why each is here.

The *primary teaching anchor* is a synthetic IMU generator with injected ground-truth noise (a fixed-seed simulation; remark 1.3). Synthetic data is not a shortcut. It is the only way to *verify* the assessment, because only here do we know the true ARW, bias instability, and RRW that produced the log, so we can confirm the Allan read-off recovers them. The *real-data anchor* is the TUM VI benchmark [287], which ships a dedicated stationary sequence (`imu-static`) recorded specifically for noise characterization: long, truly still, with reference noise-density and random-walk numbers published by its authors, plus a six-degree-of-freedom excitation sequence (`imu-calib`) for bias and scale-factor calibration. Note the division of labor with our pedestrian anchor. The ULISS dataset [93] we use for placement, sampling, and the MTi-7 datasheet example (table 1.1) is a *dynamic* walking log with no long static segment, so it cannot support an Allan-variance run. We therefore characterize noise on purpose-built static data and carry the *method*, not a borrowed number, into the pedestrian pipeline. Nothing here is invented: the reference column is a published or injected ground-truth value, and the measured column is produced by the committed analysis script.

**Step 1: expectation from the datasheet.** Before touching the log, write down what the MTi-7 should do (table 1.1). These are the numbers we hunted for in section 1.3.5, plus the unit conversions from section 1.7.1. They set expectations: if the measured Allan curve disagrees with these by a large factor, suspect the setup (vibration, a moving platform, too short a log) before believing the sensor is exceptional.

**Table 1.1.** Xsens MTi-7 published specification, the sensor in the ULISS anchor dataset [93]. Gyro ARW is the noise density in navigation units ($0.003\times 60$); accel VRW likewise ($70\,\mu\mathrm{g}/\sqrt{\mathrm{Hz}} \to (m/s)/\sqrt{h}$). Values from the Xsens MTi-7 product leaflet [349].

| Quantity | Gyroscope | Accelerometer |
| --- | --- | --- |
| Noise density | $0.003\,^\circ/\mathrm{s}/\sqrt{\mathrm{Hz}}$ | $70\,\mu\mathrm{g}/\sqrt{\mathrm{Hz}}$ |
| Random walk (ARW/VRW) | $0.18\,^\circ/\sqrt{\mathrm{h}}$ | $0.041\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$ |
| In-run bias stability | $6\,^\circ/\mathrm{h}$ | $40\,\mu\mathrm{g}$ |

**Step 2: calibrate the deterministic part.** From a stationary segment, average per axis to get the turn-on gyro bias and subtract it (section 1.7.3). The gravity-vector sanity check comes free here: at rest the accelerometer sees only gravity, so its mean reading has magnitude $g\approx 9.81\,\mathrm{m/s^2}$ along whichever axis points up. In this log that is the vertical axis, so the mean reads $[0,0,+g]^{\!\top}$; whatever residual remains after removing that known gravity vector is the accelerometer turn-on bias plus a tilt error, and the analysis script reports it (remark 1.3). Note the sign. That mean is not the $[0,0,-g]^{\!\top}$ our FRD convention gives a level device (eq. (1.3)), and nothing is broken: the log uses the sensor’s own output frame, with its vertical axis pointing up.

> **Field Note: Check the sign before you trust the data**
>
> Datasets and parts do not adopt your sign convention for you. Before feeding any accelerometer into a filter that assumes FRD, confirm which axis reads $+g$ at rest, the sign the six-position method assumes (section 1.3.4), and flip the frame if it disagrees. Skipping that one-line correction silently corrupts an entire trajectory.

**Step 3: characterize the stochastic part.** Run the Allan variance (eq. (1.19)) on the same static segment for each axis and read off ARW/VRW at $\tau=1\,\mathrm{s}$, the bias-instability floor at the curve’s minimum, and RRW from the rising tail (fig. 1.21). These are the numbers no calibration can remove.

**Step 4: assemble the budget.** Collect the results into table 1.2. The measured column is transcribed from the committed script’s output; the datasheet column from table 1.1 sits beside it as a sanity check. This table is the chapter’s product. The state-estimation chapter reads the white-noise densities into the process-noise covariance $\boldsymbol{Q}$ that drives the inertial prediction, and reads the residual biases and measurement noise into the measurement-noise covariance $\boldsymbol{R}$, but it does so with numbers earned from this device, not guessed.

**Table 1.2.** The chapter’s deliverable: a noise budget produced by `book/code/01_noise_budget`. Primary anchor is the synthetic generator, where the *injected* column is the known ground truth and the *recovered* column is the Allan read-off. Each cell is the median over the three axes (the turn-on rows are medians of magnitudes). The white-noise terms (ARW/VRW) and the gyroscope’s turn-on bias should agree closely, and their sub-1% match is what validates the method. The two bias-instability rows agree only loosely (gyro $6.0\to4.4\,^\circ/\mathrm{h}$, accel $40\to28\,\mu\mathrm{g}$) by design, not by error: reading bias instability off the Allan-deviation floor is inherently approximate, folding in the $\approx0.664$ scaling constant and the mismatch between true flicker ($1/f$) noise and the 3-pole Gauss–Markov model used to synthesize it (see `_shared.md`), so those rows are expected to be looser than the white-noise terms. The same script reports the real-data cross-check on TUM VI `imu-static` [287] against its published reference numbers. The state-estimation chapter consumes the recovered values as $\boldsymbol{Q}$/$\boldsymbol{R}$ seeds. Every value here is produced by that script and transcribed from the tables it writes; none is estimated, rounded from memory, or invented.

| Term | Symbol | Injected (truth) | Recovered (Allan) |
| --- | --- | --- | --- |
| Gyro ARW | $\mathrm{ARW}$ | $0.18\,^\circ/\sqrt{\mathrm{h}}$ | $0.181\,^\circ/\sqrt{\mathrm{h}}$ |
| Gyro bias instability | – | $6.0\,^\circ/\mathrm{h}$ | $4.4\,^\circ/\mathrm{h}$ |
| Gyro turn-on bias | $\boldsymbol{b}_g$ | $200\,^\circ/\mathrm{h}$ | $200.3\,^\circ/\mathrm{h}$ |
| Accel VRW | $\mathrm{VRW}$ | $0.041\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$ | $0.041\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$ |
| Accel bias instability | – | $40\,\mu\mathrm{g}$ | $28\,\mu\mathrm{g}$ |
| Accel turn-on bias | $\boldsymbol{b}_a$ | $80\,\mu\mathrm{g}$ | $442\,\mu\mathrm{g}$ $^{\dagger}$ |
| *Real cross-check: TUM VI `imu-static`* |  | *Published ref.* | *Recovered* |
| Gyro ARW | $\mathrm{ARW}$ | $0.275\,^\circ/\sqrt{\mathrm{h}}$ | $0.272\,^\circ/\sqrt{\mathrm{h}}$ |
| Gyro RRW | $\mathrm{RRW}$ | $27.2\,^\circ/\mathrm{h}/\sqrt{\mathrm{h}}$ | $29.8\,^\circ/\mathrm{h}/\sqrt{\mathrm{h}}$ |
| Accel VRW | $\mathrm{VRW}$ | $0.084\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$ | $0.081\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$ |
| Accel RRW | $\mathrm{RRW}$ | $0.0052\,(\mathrm{m/s^2})/\sqrt{\mathrm{h}}$ | $0.0059\,(\mathrm{m/s^2})/\sqrt{\mathrm{h}}$ |

$^{\dagger}$ The single-pose residual conflates turn-on bias with misalignment leakage (injected bias $80\,\mu\mathrm{g}$); the multi-position fit of remark 1.1 separates the two cleanly.

**Remark 1.3 (Reproducibility).** Every number in the measured column is produced by the committed, fixed-seed script `book/code/01_noise_budget`, which also generates the cached data behind figs. 1.14 and 1.21. Each is transcribed from the tables that script writes.

## References

[7] David W. Allan. Statistics of atomic frequency standards. *Proceedings of the IEEE*, 54(2):221–230, 1966. doi: [10.1109/PROC.1966.4634](https://doi.org/10.1109/PROC.1966.4634).

[71] Naser El-Sheimy, Haiying Hou, and Xiaoji Niu. Analysis and modeling of inertial sensors using Allan variance. *IEEE Transactions on Instrumentation and Measurement*, 57(1):140–149, 2008. doi: [10.1109/TIM.2007.908635](https://doi.org/10.1109/TIM.2007.908635).

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[135] IEEE. IEEE standard specification format guide and test procedure for single-axis interferometric fiber optic gyros. IEEE Std 952-1997 (approved 16 Sep 1997), 1998. <https://doi.org/10.1109/IEEESTD.1998.86153>

[287] David Schubert, Thore Goll, Nikolaus Demmel, Vladyslav Usenko, Jörg Stückler, and Daniel Cremers. The TUM VI benchmark for evaluating visual-inertial odometry. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1680–1687, 2018. doi: [10.1109/IROS.2018.8593419](https://doi.org/10.1109/IROS.2018.8593419).

[349] Xsens Technologies B.V. (Movella). MTi-7 GNSS/INS: Product specification leaflet. Product leaflet, Movella, May 2023. URL <https://www.xsens.com/hubfs/Downloads/Leaflets/MTi-7.pdf>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Assessing a Sensor Before You Trust It", Section 1.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/

```bibtex
@incollection{mohamed2026nvmt-1-7-assessing-a-sensor-before-you-trust-it,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Assessing a Sensor Before You Trust It}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {47--51},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/}
}
```

## For AI agents

- What this is: Section 1.7 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
