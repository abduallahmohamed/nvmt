# 1.9 Case Study: First Contact with a Real IMU Log

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 67 to 71.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/case-study/>

> **Key Idea**
>
> Handed an unknown log, ask four questions in order: what frame it is in, how noisy it really is, whether it is calibrated and healthy, and what it can be trusted for. A real log answers each, including two problems its label hides.

You are handed a log. Somewhere upstream an IMU sat still for a while and streamed its samples to a file, and now the file is yours: a few columns of numbers and, if you are lucky, a part number you only half trust. Before a single sample reaches a filter, four questions have to be answered, and this chapter has quietly taught all four. What frame and sign convention is this in? How noisy is the sensor, really? Is it calibrated, and is it healthy? And given all that, what would you actually trust it for? We work those four questions end to end on one real log, the same purpose-built stationary sequence the noise budget used (section 1.7.4), and let the real data answer.

![Real TUM VI imu-static accelerometer at rest: the up-pointing axis (z) reads +10.47 m/s^2 (+g) while the horizontals read -1.42 and -0.39, so the log is in the sensor’s own frame (not FRD); the 10.57 magnitude runs 7.8 percent above g and the nonzero horizontals imply an 8 degree tilt](../img/01_first_contact_atrest.svg)

**Figure 1.29.** The first thing a real log tells you: its sign convention, and read honestly, that it is not yet calibrated. The at-rest accelerometer means of a real stationary recording, the TUM VI `imu-static` sequence [287]. The up-pointing axis reads about $+10.47\,\mathrm{m/s^2}$ ($+g$), not the $-g$ our FRD convention puts on the Down axis (eq. (1.3)), so this log lives in the sensor’s own output frame and must be rotated into FRD before use. Two more findings fall out of the same three numbers: the magnitude $\lVert\bar{\boldsymbol{f}}\rVert\approx 10.57\,\mathrm{m/s^2}$ runs about $7.8\%$ above $g$, so the raw scale factor is uncalibrated, and the horizontals are not zero ($-1.42$ and $-0.39\,\mathrm{m/s^2}$), so the device sat about $8^\circ$ off level. Real measured data (per-axis means read from the log by `book/code/01_first_contact_atrest`); any time trace shown is the decimated-raw preview segment, the dense few-second window pending the raw file. Source: `book/figures/01_first_contact_atrest.py`.

**What you are given.** A real stationary recording: timestamps, three gyroscope channels, three accelerometer channels, a temperature column, sampled near $200\,\mathrm{Hz}$ for tens of hours, with the device sitting still throughout. This is the TUM VI `imu-static` sequence [287], recorded specifically for noise characterization. Treat the sensor itself as unknown: the job is to make the log tell you what it is.

**Step 1: find its frame and sign convention.** Do this first, before trusting any value. Take the at-rest segment and look at the accelerometer’s per-axis mean. On this log the vertical axis reads about $+10.47\,\mathrm{m/s^2}$ while the two horizontal axes sit at about $-1.42$ and $-0.39\,\mathrm{m/s^2}$ (fig. 1.29). That large positive vertical component settles the frame immediately: this log reads $+g$ on its *up*-pointing axis, which is *not* the $-g$-on-Down our FRD convention gives for a level device (eq. (1.3)). Nothing is wrong. The recording simply lives in the sensor’s own output frame, with its vertical axis pointing up, exactly the sign check flagged in section 1.7.4: datasets do not adopt your convention, so confirm which axis reads $+g$ and rotate into FRD before anything downstream assumes it. The gyroscope is not silent at rest either. Its at-rest mean is not zero but the turn-on bias (eq. (1.9)), the offset you must subtract before integrating a single degree. Two smaller oddities sit in the same three accelerometer numbers, already flagged on the figure, the vertical reading a little above $g$ and the horizontals not quite zero, but those are calibration and pose questions rather than frame questions, so hold them for Step 3. Get both signs and both offsets settled here, because a flipped axis silently corrupts an entire trajectory and never announces itself.

**Step 2: how noisy is it, really?** Now run the Allan variance (eq. (1.19)) on the static log and read the slopes (fig. 1.21). The white-noise and random-walk terms, the gyroscope’s angle random walk, the accelerometer’s velocity random walk, and the rate random walk of the long-$\tau$ tail, are the ones table 1.2 cross-checks against published values, and their three-axis medians land within about one to fourteen percent of the numbers the dataset’s own authors reported from a completely different pipeline (single axes scatter more widely, the accelerometer random walk most of all). For those terms this is a genuine independent validation, not a number read off the box. The bias-instability floor is a separate story. Read straight off the flicker floor at the bottom of the Allan curve, it is a real recovered number for each sensor, but the dataset publishes no bias-instability figure to check it against, so it stands as the sensor’s own measured floor rather than a cross-validated result. Together these are the sensor’s true noise budget, earned rather than assumed.

> **Result: Recovered noise, real log**
>
> Median of the three axes. Gyroscope: angle random walk about $0.27\,^\circ/\sqrt{\mathrm{h}}$, rate random walk roughly $30\,^\circ/\mathrm{h}/\sqrt{\mathrm{h}}$, bias-instability floor near $4\,^\circ/\mathrm{h}$ ($4.0$ to $8.1$ by axis; the $x$ axis drawn in fig. 1.21 reads $0.32$ and $8.1$). Accelerometer: velocity random walk about $0.081\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$, floor near $44\,\mu\mathrm{g}$ ($36$ to $51$ by axis). Only the random-walk terms have published counterparts to check against.

**Step 3: is it calibrated and healthy?** A static log supports exactly one end-to-end calibration check, and it is worth doing every time: the gravity-magnitude sanity check. At rest the accelerometer sees only gravity, so the magnitude of its mean vector should come out to $g\approx 9.81\,\mathrm{m/s^2}$. On this log it does not. The three means combine to $\lVert\bar{\boldsymbol{f}}\rVert\approx 10.57\,\mathrm{m/s^2}$, about $7.8\%$ high. That is not a passing check, it is a finding: a raw log reading $8\%$ hot on a quantity you know exactly means the scale factor is uncalibrated, and you must correct it before you trust any magnitude the device reports. This is a more honest first-contact outcome than a clean pass, and it is exactly why the check earns its place, catching an uncalibrated scale in a single line.

The same three numbers reveal a second thing. The horizontal axes are not the clean zeros a level device would show; one reads $-1.42\,\mathrm{m/s^2}$, about $14\%$ of $g$, so the gravity vector points about $8^\circ$ off the up axis. The device was not level during this “static” log, and a rest recording rarely is. If you skip this and treat the whole at-rest mean as bias, that $8^\circ$ of tilt leaks straight into your bias estimate and poisons it. Account for the pose first, level the frame or estimate the tilt from the gravity direction, and only then read the residual as turn-on bias, which you subtract along with the gyro bias from Step 1. What a single still pose *cannot* do is separate bias, scale factor, and misalignment cleanly; that needs the multiple orientations of the six-position method (section 1.3.4), and a log of a motionless device simply does not contain them. Finally, notice the temperature column. It is not decoration: the bias you just measured is stamped to whatever temperature the device was at, and it will move as the part heats (fig. 1.22). Log temperature alongside the IMU so a later stage can model that drift out.

**Step 4: the verdict.** Classify the sensor by the numbers you just recovered, not by the label on the box. A median bias instability near $4\,^\circ/\mathrm{h}$ (no axis above about $8$) and an ARW around $0.27\,^\circ/\sqrt{\mathrm{h}}$ put this device’s stochastic floor in the industrial band of table 1.3, better than a raw phone part and well short of a tactical unit. Read the grade off that floor alone and you would call it industrial. The honest classification is a consumer-grade chip whose measured bias-instability floor lands in the industrial band, though its turn-on bias is consumer-scale. It is not an industrial part; grade depends on which number you read, which is why a single label on the box misleads. Unaided, that heading budget holds for tens of seconds to a minute or two before the drift we watched accumulate in section 1.5 dominates. So the honest verdict is a conditional one. This is a fine high-rate backbone for an *aided* system. There an absolute reference such as GNSS or a map constraint bounds the position drift between fixes, and a zero-velocity update bounds velocity in between. Heading is the harder case: a position fix sees a heading error only while the platform turns or changes speed (section 6.2.1), so on a steady straight run heading still needs a magnetometer or another second reference. Either way, this chip is not a standalone attitude source you can trust unattended for minutes. Two caveats belong next to that grade, the kind a careful practitioner writes into the log’s notes: this raw recording’s scale factor runs about $8\%$ high and wants calibration before any magnitude is believed, and its “static” pose sat some $8^\circ$ off level, a tilt to remove before the at-rest mean is read as bias. Neither moves the noise-grade verdict, since the Allan slopes are read from *differences*, so a constant offset or tilt drops out and an $8\%$ scale error moves the accelerometer terms by only that $8\%$, but both are corrections the log needs before it is trusted. The state-estimation chapter is where this exact budget becomes a filter’s process- and measurement-noise covariance and the bounding actually happens. First contact ends not with a single accuracy number but with a sensor you understand well enough to hand to an estimator.

> **Code Pointer: Reproduce the first-contact workflow**
>
> The Allan read-off and the real cross-check of table 1.2 come from the committed script `book/code/01_noise_budget`, run on the cached analysis of the real TUM VI `imu-static` log; the at-rest means of Step 1 come from `book/code/01_first_contact_atrest`. Every real number here is a transcribed output of one of the two.

## References

[287] David Schubert, Thore Goll, Nikolaus Demmel, Vladyslav Usenko, Jörg Stückler, and Daniel Cremers. The TUM VI benchmark for evaluating visual-inertial odometry. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1680–1687, 2018. doi: [10.1109/IROS.2018.8593419](https://doi.org/10.1109/IROS.2018.8593419).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: First Contact with a Real IMU Log", Section 1.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/case-study/

```bibtex
@incollection{mohamed2026nvmt-1-9-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: First Contact with a Real IMU Log}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {67--71},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/case-study/}
}
```

## For AI agents

- What this is: Section 1.9 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
