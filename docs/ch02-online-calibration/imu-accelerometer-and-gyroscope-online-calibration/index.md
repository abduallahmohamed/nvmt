# 2.3 IMU (Accelerometer and Gyroscope) Online Calibration

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed pages 93 to 102.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/>

> **Key Idea**
>
> The gyroscope and accelerometer calibrate online by the same detect, estimate, gate recipe. At rest the true rate is zero and the specific force has the length of gravity, two free constraints. A full attitude filter does better; these standalone methods are cheaper.

The inertial sensors calibrate online by the same recipe the magnetometer did: find a moment when a known constraint holds, estimate the term that has drifted, and gate out everything that does not fit. Only the constraint changes. The magnetometer leaned on a known field magnitude, so corrected samples had to land on the sphere of radius $F$. The gyroscope leans on a known zero: at rest the true rate is exactly zero. The accelerometer leans on a known magnitude of its own: at rest the specific force has length $g$. Two sensors, the same detect-estimate-gate shape as section 2.2, driven by two different pieces of physics you get for free whenever the device holds still.

One framing note before the methods. In a full system, gyroscope and accelerometer bias are usually estimated inside a 3DOF orientation filter that fuses all three sensors at once. That filter is the attitude-filters chapter’s subject (chapter 4), and it calibrates better than anything below, because it has more constraints to work with at the same time. Here we keep the per-sensor view and give the standalone method each sensor admits on its own. It is cheaper, it is easy to reason about, and it is what you fall back on when you cannot afford the full filter or do not need it for that particular sensor. The section closes by saying when each choice wins.

## 2.3.1 Gyroscope: Bias from a Stand-Still Moment

> **Key Idea**
>
> At rest a gyroscope reads only its bias plus noise. Detect still moments automatically, take a median rather than a mean, stop averaging at the Allan floor, and carry the estimate through motion with a cheap tracker.

The gyroscope has the friendliest online-calibration problem of the three. At rest the true angular rate is zero, so by eq. (1.9) the reading is nothing but bias plus noise, $\tilde{\boldsymbol{\omega}} = \boldsymbol{b}_g + \boldsymbol{n}_g$. Catch the device holding still and you are looking straight at the bias: average away the noise and subtract. That is the whole method, and it is the gyroscope’s version of the magnetometer’s known-magnitude trick. Where the magnetometer assumed a known field length, the gyroscope assumes a known zero rate.

This is not a new fact. It is exactly the boot-time static bias step of section 1.7.3, where you held the device still for a few seconds and took the mean as the turn-on bias. What online calibration adds is to stop treating that as a one-time boot ritual and run it opportunistically whenever the device happens to be still, with three upgrades that make an unattended version trustworthy: automatic detection of the still moments, a robust estimator that survives a stray motion sample, and a stop rule that knows when averaging longer stops helping. The rest of this subsection is those three upgrades.

Two pieces make it work: deciding when the device is still, and estimating the bias once it is.

**Detecting stand-still.** Two families of detector, and you use whichever you can get. The first reads the platform state. A robot docked on its charger, a phone face-down on a nightstand, a wearable set down on a table: when the system already knows the device is parked, it can trust a stillness window without inspecting the signal at all. The second reads the signal, and the literature offers a handful of standard tests over a short sliding window [300]. The accelerometer moving-variance test (MV) watches for a quiet accelerometer; the acceleration-magnitude test (MAG) checks that $\lVert\tilde{\boldsymbol{f}}\rVert$ sits at $g$; the angular-rate energy test (ARED) watches the gyroscope alone; and the SHOE test combines accelerometer and gyroscope evidence. Each is a windowed statistic over a window $\mathcal{W}$, compared to a threshold $\gamma$:

$$
\begin{gathered} T_\mathrm{MV} = \tfrac{1}{|\mathcal{W}|}\sum_{i\in\mathcal{W}} \big\lVert\tilde{\boldsymbol{f}}_i - \bar{\boldsymbol{f}}\big\rVert^2, \\ T_\mathrm{MAG} = \tfrac{1}{|\mathcal{W}|}\sum_{i\in\mathcal{W}} \big(\lVert\tilde{\boldsymbol{f}}_i\rVert - g\big)^2, \\ T_\mathrm{ARED} = \tfrac{1}{|\mathcal{W}|}\sum_{i\in\mathcal{W}}\lVert\tilde{\boldsymbol{\omega}}_i\rVert^2, \end{gathered}
$$

and SHOE is the generalized-likelihood-ratio combination of the accelerometer and gyroscope terms; the window is declared still when the statistic falls below $\gamma$. For level walking the gyroscope-based tests, ARED and SHOE, tend to win, because the gyroscope carries the most reliable stillness information through a footfall, and SHOE is the most robust across gait types. A fixed threshold is the weak point: what reads as still during a slow walk reads as motion during a run or a stair climb, so a single cutoff mistunes across regimes. Context-adaptive thresholds and learned detectors, including recurrent models such as long short-term memory (LSTM) networks trained to flag the stance phase across motion types, are the modern fix [327].

**Estimating the bias.** Over a confirmed still window, the bias estimate is a robust average of the samples: a moving average, or better a median. The two are the classic pair of estimators, and it is worth naming what each optimizes. The mean minimizes the squared error over the window, the $L_2$ fit; the median minimizes the absolute error, the $L_1$ fit. The $L_1$ estimator is what buys the robustness, because a handful of intruding motion samples cannot drag it past the bulk of the still ones, whereas the same intruders pull the mean in proportion to their size. It is the same robustness logic as the disturbance gate of section 2.2.6: keep the contaminated samples from moving the estimate. The window length is dynamic, but not unboundedly so. Averaging longer cuts the white-noise part of the error like $1/\sqrt{N}$, but only down to the sensor’s bias-instability floor, the minimum of the Allan-deviation curve (chapter 1, [71]). Average past that and you gain nothing: the rate random walk that re-grows the error at long averaging times, the $+1/2$ slope of the Allan curve, takes over, and the estimate drifts rather than tightens. So the right window is the one that reaches the Allan floor, not the longest one you can get. The moment motion resumes you freeze the estimate and wait for the next still window: longer and more confident when still, up to the floor, short and cautious otherwise, and gate the rest (fig. 2.4).

![Estimating gyroscope bias from a stand-still record, on real stationary IMU data decimated to one sample per sim!10 s of a 57 h log, so every window length below is a sample count, not a duration.](../img/02_gyro_stillness.svg)

**Figure 2.4.** Estimating gyroscope bias from a stand-still record, on real stationary IMU data decimated to one sample per $\sim\!10\,\mathrm{s}$ of a $57\,\mathrm{h}$ log, so every window length below is a sample count, not a duration. (a) When the device is still the reading is its bias, so averaging over more samples tightens the estimate as the $\pm$ standard error of the mean (SEM) shrinks like $1/\sqrt{N}$ toward the bias-instability floor; the recovered per-axis bias is $6099$, $1376$, and $3339\,\mathrm{deg/h}$. (b) Robustness to a disturbance inside the window: a controlled injected knock on $18$ of $600$ samples, a $3\%$ contamination fraction in a window spanning about $1.7\,\mathrm{h}$, pulls the mean far off ($5409\,\mathrm{deg/h}$ error) while the median barely moves ($55\,\mathrm{deg/h}$), so prefer the median. (c) The bias drifts as the die warms over the record, at $-10$, $-34$, and $-36\,\mathrm{deg/h}$ per $^\circ\mathrm{C}$, so a bias frozen at one temperature goes stale; re-estimate as the die heats. Source: `book/figures/02_gyro_stillness.py`.

**Between still windows.** A still moment gives a fresh reading of the bias, but the device is not still most of the time, and the bias keeps drifting while it moves. So carry the estimate forward with a recursive tracker rather than freezing the last still value. The gyroscope bias is not an arbitrary walk: it is the slow, correlated process the Allan curve of chapter 1 measured, a first-order Gauss-Markov bias-instability term with a rate-random-walk component [110]. Model it as such, seed the process noise from the Allan rate-random-walk coefficient [71], and update the estimate with a cheap exponential or recursive-least-squares step so it tracks the drift between windows instead of going stale mid-motion. Shoe-mounted zero-velocity systems implement the same idea with a full filter [88]. Each new still window then arrives as a high-quality measurement that resets the tracker, and the tracker carries it forward until the next one.

**Or let the attitude filter do it.** The stand-still method needs the device to actually hold still. A 3DOF orientation filter does not. A complementary or Kalman attitude filter fuses the accelerometer and magnetometer against the gyroscope continuously, and the correction it applies on every update, the innovation between where the gyroscope says the device points and where gravity and the field say it points, is itself an estimate of what the gyroscope got wrong. Feed that innovation into a bias state and the filter tracks the gyroscope bias online, in motion, with no rest window at all [203]. This is the concrete mechanism behind the claim that the full filter calibrates better: it keeps the accelerometer and magnetometer as standing references, so it never has to wait for the device to stop. Building that filter is the attitude-filters chapter’s job (chapter 4); here it is the black box, and this is what it is doing to the gyroscope bias inside.

**On a real static log.** Run the method on a long stationary recording from a consumer-grade chip whose measured bias-instability floor lands in the industrial band (graded in section 1.9). The stand-still detector, a rolling gyro standard deviation held below the median-plus-three-MAD level, where MAD is the median absolute deviation, accepts almost every window, and the estimator reads the bias off directly. As the averaging window grows, both the moving-average and median estimates converge within a $\pm\sigma/\sqrt{N}$ envelope toward the sensor’s bias-instability floor, the flicker limit the Allan curve of chapter 1 measured on this same log.

> **Result: Gyro bias off a static log**
>
> TUM VI `imu-static` [287]: the detector accepts $99.6\%$ of samples. Per-axis bias $[1.694,\,0.382,\,0.928]\,\mathrm{deg/s}$, that is $[6099,\,1376,\,3339]\,\mathrm{deg/h}$, large as consumer parts go. Residual rate after subtraction, non-naive: P50 $328$, P90 $549$, max $1051\,\mathrm{deg/h}$.

Why the median and not the mean: inject a controlled handling knock into the still record and the mean estimate is dragged far off while the median barely moves. The robust average earns its place. Temperature closes the loop with section 2.3.4: across the real warm-up in the record the bias slides with die temperature, which is why a single boot-time number goes stale as the die warms.

> **Result: Knock and warm-up**
>
> Knock of $[34,\,-23,\,29]\,\mathrm{deg/s}$ on $18$ of $600$ samples: mean dragged by $5409\,\mathrm{deg/h}$, median only $55\,\mathrm{deg/h}$. Across a $30.9$ to $40.6\,^\circ\mathrm{C}$ rise the bias slides $[-10,\,-34,\,-36]\,\mathrm{deg/h}$ per degree, a range of $[165,\,302,\,330]\,\mathrm{deg/h}$ over the sweep.

## 2.3.2 Accelerometer: Scale and Bias from the Gravity Magnitude

> **Key Idea**
>
> At rest the accelerometer cannot know which way gravity points, but it knows its length. Fitting scale and bias so every rest sample has that length works like the magnetometer sphere fit, and is equally blind to a rotation of the sensor axes.

The accelerometer is the harder case, and it is worth being honest about why. The gyroscope’s constraint is a known vector, zero, so one still moment pins the whole bias. The accelerometer’s constraint at rest is a known force, gravity, but you do not know which way it points, because you do not know the device’s orientation. You cannot predict the gravity *direction* to compare against. What you do know is its *magnitude*. At rest the specific force has length $g$ no matter how the device is tilted (eq. (1.3)), and that is exactly the accelerometer’s analog of the magnetometer’s $\lVert\boldsymbol{m}\rVert = F$.

The classic way to calibrate an accelerometer is deliberate. The six-position, or multi-position, static calibration of section 1.3.4 rests the device on each face and on a few tilted poses and fits scale, bias, and misalignment against the known gravity magnitude at every pose [110]. The online magnitude fit is that same idea made opportunistic. Rather than ask for deliberate poses, it harvests the rest intervals that occur naturally in ordinary motion, a device set down, a pause between strides, and fits against the same $\lVert\boldsymbol{f}\rVert = g$ constraint from whatever orientations those rest moments happen to span.

That single fact hands the accelerometer the whole machinery of section 2.2. Collect rest samples across many orientations, the ordinary tumbling a device sees over a day in a bag or on a wrist, and fit the scale and bias of the accelerometer model (eq. (1.5)) so that every corrected sample has length $g$. It is the same magnitude-consistency objective as eq. (2.2), with $g$ in place of $F$ and the accelerometer’s scale and bias in place of the soft- and hard-iron terms: the corrected magnitude $\lVert(\boldsymbol{S}_a\boldsymbol{M}_a)^{-1}(\tilde{\boldsymbol{f}} - \boldsymbol{b}_a)\rVert$ should equal $g$ at every rest orientation, and the fit that makes it so recovers the scale factors and the bias (fig. 2.5).

**On real data.** Start with why motion is needed. On a single-orientation static log the mean specific-force magnitude reads well above $g$. One orientation is enough to see that something is off, but it cannot split scale from bias: a single direction constrains only one combination of the two. So that error cannot be calibrated away from a static log at all. With the device in one pose and never rotating there is nothing for the fit to separate, which is the lesson itself: the accelerometer, like the magnetometer, needs motion. That is what many orientations buy.

> **Result: One pose: an error you cannot split**
>
> Same TUM VI `imu-static` log: mean specific-force magnitude $10.568\,\mathrm{m/s^2}$, about $+7.77\%$ above $g$, a scale near $0.928$. One pose exposes it; it cannot split it into scale and bias.

Fitting a diagonal scale and bias to the $\lVert\boldsymbol{f}\rVert = g$ constraint across a multi-orientation rest sequence recovers both. On an already well-calibrated reference unit the fit correctly returns almost no correction, and the magnitude residual is nearly identical before and after. Be honest about that floor: it is quasi-static dynamic acceleration in the rest windows, not calibration error, so there is nothing left to remove. To show the fit works when there *is* something to remove, inject a known diagonal scale and bias: the fit recovers both and pulls the residual back down to that floor.

> **Result: Gravity-magnitude fit, slow rotation**
>
> BROAD slow-rotation trials [172]. Clean unit: scale within about $1\%$ of unity, bias under $0.02\,\mathrm{m/s^2}$, residual P50 $0.12$, P90 $0.25\,\mathrm{m/s^2}$. Injected scale $[1.08,\,0.94,\,1.03]$, bias $[0.15,\,-0.10,\,0.20]\,\mathrm{m/s^2}$: recovered to better than $0.6\%$ and $0.02\,\mathrm{m/s^2}$; residual from P50 $0.13$, P90 $0.31$, max $1.14$ to P50 $0.12$, P90 $0.25$, max $0.35\,\mathrm{m/s^2}$.

![Recovering accelerometer scale and bias from the constraint lVertfrVert = g across orientations, the accelerometer analog of the magnetometer’s lVertmrVert = F fit.](../img/02_accel_magnitude.svg)

**Figure 2.5.** Recovering accelerometer scale and bias from the constraint $\lVert\boldsymbol{f}\rVert = g$ across orientations, the accelerometer analog of the magnetometer’s $\lVert\boldsymbol{m}\rVert = F$ fit. (a) On real slow-rotation data the accelerometer is already well calibrated: the specific-force magnitude before and after the fit is nearly identical (P50 $0.12$, P90 $0.25\,\mathrm{m/s^2}$), and the residual spread is the quasi-static dynamic-acceleration floor, not a calibration error. A single orientation reads $10.57\,\mathrm{m/s^2}$, $+7.8\%$ above $g$, a real magnitude error one pose exposes but cannot split into scale versus bias; many orientations can. (b) To show the fit recovers a known error, a controlled injected diagonal scale $[1.08,\,0.94,\,1.03]$ and bias are added: the magnitude swings away from $g$ before the fit and flattens back onto it after, recovering the injected scale to better than $0.6\%$ and bias to $0.02\,\mathrm{m/s^2}$ and pulling the residual from P50 $0.13$, P90 $0.31$, max $1.14$ to P50 $0.12$, P90 $0.25$, max $0.35\,\mathrm{m/s^2}$. Source: `book/figures/02_accel_magnitude.py`.

The magnitude constraint has one structural blind spot, and it is the doorway to everything more sophisticated. Because $\lVert\boldsymbol{f}\rVert = g$ is rotation-invariant, a rigid rotation of the sensor triad relative to the device body leaves every corrected magnitude unchanged, so the fit recovers scale and bias but never the triad-to-body misalignment, the boresight of chapter 1. Recovering that alignment, and doing better than the bare fit under noise, is exactly what the richer methods add, each by bringing in information the magnitude alone does not carry.

Three upgrades sit on the ladder above the plain fit. First, precision: under noise the magnitude fit minimizes an algebraic residual, not the true geometric distance to the sphere, the same bias the magnetometer’s linear fit carried, and fitting a full ellipsoid with a maximum-likelihood refinement is the principled correction [90]. Second, coupling: IMU-TK runs a parameterless static detector to find the rest intervals, calibrates the accelerometer there against the gravity magnitude, and then uses the now-calibrated accelerometer as an attitude reference to calibrate the gyroscope over the motions between those rest intervals [315]. The accelerometer disciplines the gyroscope, one sensor calibrating the other, which is the idea the next section turns into a full duality. Third, a known pose: when the platform can guarantee an orientation, the gravity direction it fixes recovers the very alignment the magnitude fit is blind to.

> **Practice note**
>
> A *known* pose is a gift. A robot docked in its cradle or a phone flat on a table gives a known gravity *direction*, not just its magnitude, which recovers the axis alignment the tumbling fit leaves blind and pins the gyro bias at the same time. Treat docked, charging, and flat-on-a-surface moments as calibration opportunities, not idle time.

## 2.3.3 What Each Condition Buys You

The inertial methods form a short observability ladder, worth seeing in one place, because each condition unlocks exactly one more thing. A moment of *stillness* gives the gyroscope bias: the reading at rest is the bias. *Rest across many orientations* gives the accelerometer scale and bias from the gravity-magnitude constraint, but not the triad-to-body alignment, which the rotation-invariant magnitude cannot see. A *known pose* adds the gravity direction, which recovers that alignment. And *rotation with a synchronized gyroscope* unlocks the most, the gyroscope-magnetometer duality of section 2.4, which co-calibrates both sensors from how the field moves. More motion and more references buy more observed parameters. That is the whole ladder, and it tells you which calibration a given operating condition can actually support.

## 2.3.4 Temperature: Adapt to the Rate, Not Just the Value

Both biases move with temperature. The offset temperature coefficient of section 1.8.5 drags the gyroscope and accelerometer bias as the die heats, and the heating and cooling curves do not retrace, closing the hysteresis loop of chapter 1. For an online estimator this is not a static offset to subtract once. It is a moving target, and how fast it moves depends on how fast the temperature is slewing. A calibrator tuned for a thermally settled device lags badly during a fast warm-up or a sudden chill, which is exactly when the bias is moving fastest and when a stale correction hurts most. The right response is to let the estimator’s behavior depend on temperature: adapt faster while the die temperature is changing quickly, and settle down once it stabilizes. A bias update is also worth stamping with the temperature it was taken at, so a later reading at a very different temperature is not trusted as if nothing had changed.

> **Field Note: Watch the thermal transient**
>
> Adapt to the temperature *rate*, not just the temperature: shorten the window while the die is slewing, slow back down once it stabilizes, and tag each estimate with its temperature. The worst bias errors of a device’s day are often the first minutes after power-on, when it is warming fastest.

## 2.3.5 Is the Estimate Any Good?

The magnetometer had a self-consistency check (section 2.2.10); the inertial sensors have their own, and the pieces are scattered through the methods above, so gather them. Three signals say whether an inertial bias estimate can be trusted. First, the post-subtraction residual: with the bias removed, the residual should sit at the sensor’s Allan white-noise floor (chapter 1) and no higher, so a residual variance above that floor means the window was contaminated by motion or the estimate is wrong, exactly the residual rate reported in section 2.3.1. Second, in motion: when a 3DOF attitude filter carries the bias, its innovation should be white, because a filter whose corrections show a persistent trend still has an uncalibrated bias it has not absorbed, so innovation whiteness is the in-motion health check. Third, temperature staleness: a bias stamped at a die temperature far from the current one is suspect on its face, because the offset moved with the die since it was taken (section 2.3.4). Report the residual the book’s way, P50, P90, and the long tail, never a bare mean.

## 2.3.6 Initialization: Seed and Temperature Table

An inertial calibrator starts the way the magnetometer one did (section 2.2.12): from the device’s own last-known-good calibration, persisted across power cycles and reloaded at boot, because a warm start converges far faster than rediscovering the bias from a cold zero. The inertial sensors add a richer seed. Because the bias is a repeatable function of die temperature (section 1.8.5; figs. 1.7 and 1.12), you can calibrate it against temperature once, store the curve as a lookup table, and at boot read off the bias for the current die temperature instead of assuming zero. That temperature-tabled value warm-starts the recursive tracker at the right point on the curve, so the first minutes after power-on, the worst of the thermal transient, begin from a good estimate rather than a stale one. Chapter 1 already recommended tabling the rest bias against temperature (section 1.7.3); this is where that table earns its keep.

## 2.3.7 Compute and Memory: What Each Method Costs

The inertial methods sort by cost the same way the magnetometer’s did (section 2.2.9), and the same production logic applies: the cheapest method that meets the need usually wins on-device. Table 2.2 lays them out. A stand-still moving average is almost free but needs the device to actually stop; a running median is more robust but costs a sorted window; a recursive Gauss-Markov tracker runs in constant time per sample and carries the estimate through motion. Deferring to the attitude filter costs nothing extra when the filter is already running, but it presupposes one. And the coupled methods, IMU-TK and the duality of section 2.4, recover the most but need a batch solve and a second synchronized sensor.

**Table 2.2.** Where each inertial online-calibration method sits on the accuracy-versus-cost trade, the inertial companion to table 2.1. Qualitative characteristics, not benchmarked numbers. “Rest” means a stand-still interval, “motion” means rotation, and “2nd sensor” means a second synchronized sensor beyond the one being calibrated.

| Method | Accuracy | Compute | Memory | Rest? | Motion? | 2nd sensor? |
| --- | --- | --- | --- | --- | --- | --- |
| Stand-still average | Good; non-robust $L_2$ | Low | Ring buffer $O(N)$ | Yes | No | No |
| Running median | Robust $L_1$ | Higher, sort | Sorted window | Yes | No | No |
| Recursive GM tracker | Tracks drift | $O(1)$/sample | Fixed, tiny | Seeds it | No | No |
| Defer to filter | Best | Shares filter | Shares filter | No | Either | accel+mag |
| IMU-TK (coupled) | High; adds gyro | Batch | Full log | Yes | Yes | accel |
| Gyro-mag duality | High; both sensors | Factor graph | Window / incr. | No | Yes | gyro |

The value proposition is the one the magnetometer section made. These standalone methods do not beat the full 3DOF attitude filter, which fuses all three sensors and calibrates each better because it solves them together against more constraints at once. What they buy is that they are cheap and self-contained. Under compute contention, or when you do not need a full orientation filter for a particular sensor, a stand-still gyroscope update or a gravity-magnitude accelerometer fit delivers most of the benefit for a fraction of the cost. Reach for the filter when you have it; reach for these when you do not. The one method that sits between them, coupling two sensors without a full filter, is the gyroscope-magnetometer duality, and it is the subject of the next section.

## References

[71] Naser El-Sheimy, Haiying Hou, and Xiaoji Niu. Analysis and modeling of inertial sensors using Allan variance. *IEEE Transactions on Instrumentation and Measurement*, 57(1):140–149, 2008. doi: [10.1109/TIM.2007.908635](https://doi.org/10.1109/TIM.2007.908635).

[88] Eric Foxlin. Pedestrian tracking with shoe-mounted inertial sensors. *IEEE Computer Graphics and Applications*, 25(6):38–46, 2005. doi: [10.1109/MCG.2005.140](https://doi.org/10.1109/MCG.2005.140).

[90] Iuri Frosio, Federico Pedersini, and N. Alberto Borghese. Autocalibration of MEMS accelerometers. *IEEE Transactions on Instrumentation and Measurement*, 58(6):2034–2041, 2009. doi: [10.1109/TIM.2008.2006137](https://doi.org/10.1109/TIM.2008.2006137).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[203] Robert Mahony, Tarek Hamel, and Jean-Michel Pflimlin. Nonlinear complementary filters on the special orthogonal group. *IEEE Transactions on Automatic Control*, 53(5):1203–1218, 2008. doi: [10.1109/TAC.2008.923738](https://doi.org/10.1109/TAC.2008.923738).

[287] David Schubert, Thore Goll, Nikolaus Demmel, Vladyslav Usenko, Jörg Stückler, and Daniel Cremers. The TUM VI benchmark for evaluating visual-inertial odometry. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1680–1687, 2018. doi: [10.1109/IROS.2018.8593419](https://doi.org/10.1109/IROS.2018.8593419).

[300] Isaac Skog, Peter Händel, John-Olof Nilsson, and Jouni Rantakokko. Zero-velocity detection—an algorithm evaluation. *IEEE Transactions on Biomedical Engineering*, 57(11):2657–2666, 2010. doi: [10.1109/TBME.2010.2060723](https://doi.org/10.1109/TBME.2010.2060723).

[315] David Tedaldi, Alberto Pretto, and Emanuele Menegatti. A robust and easy to implement method for IMU calibration without external equipments. In *2014 IEEE International Conference on Robotics and Automation (ICRA)*, pages 3042–3049, 2014. doi: [10.1109/ICRA.2014.6907297](https://doi.org/10.1109/ICRA.2014.6907297).

[327] Brandon Wagstaff, Valentin Peretroukhin, and Jonathan Kelly. Robust data-driven zero-velocity detection for foot-mounted inertial navigation. *IEEE Sensors Journal*, 20(2):957–967, 2020. doi: [10.1109/JSEN.2019.2944412](https://doi.org/10.1109/JSEN.2019.2944412). Preprint: [arXiv:1910.00529](https://arxiv.org/abs/1910.00529).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "IMU (Accelerometer and Gyroscope) Online Calibration", Section 2.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/

```bibtex
@incollection{mohamed2026nvmt-2-3-imu-accelerometer-and-gyroscope-online-calibration,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{IMU (Accelerometer and Gyroscope) Online Calibration}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {93--102},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/}
}
```

## For AI agents

- What this is: Section 2.3 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
