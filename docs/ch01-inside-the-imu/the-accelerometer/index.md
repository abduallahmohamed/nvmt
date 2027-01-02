# 1.3 The Accelerometer

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 10 to 21.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-accelerometer/>

> **Key Idea**
>
> An accelerometer is a spring-held mass that senses specific force, so gravity is always in its signal. Its errors split into repeatable ones that calibration removes and random noise that can only be measured, and temperature moves the repeatable ones.

## 1.3.1 How It Actually Works: Microelectromechanical Systems (MEMS) Proof-Mass Physics

Picture a tiny mass on a spring inside a box. Shake the box and the mass lags, stretching the spring; measure how far the spring stretches and you have measured the box’s acceleration. That is the whole idea of an accelerometer, and a MEMS (micro-electro-mechanical systems) accelerometer is exactly this, etched into silicon at a scale of micrometers. The “proof mass” is a suspended silicon structure, tethered by thin flexures that act as springs. Interdigitated fingers on the mass form one plate of a set of capacitors; fixed fingers form the other. When the mass deflects, the gaps change, the differential capacitance changes, and on-chip electronics convert that picofarad-scale change into a digital reading (fig. 1.4). Some accelerometers sense the flexure strain piezoresistively instead, but the capacitive design dominates consumer and industrial parts.

The spring is not incidental, and fig. 1.4 follows it through. Because the mass hangs on a real flexure, the whole structure is a resonator. The stiffness decides how much displacement you get per unit acceleration, it fixes a mechanical resonance, and the part reports acceleration faithfully only well below that resonance. Bandwidth is therefore settled by mechanics before any filter sees the signal, which is why choosing an output rate is a separate question from it (section 1.8.6).

![A capacitive MEMS accelerometer measures acceleration by sensing how far a spring-tethered proof mass deflects.](../img/01_accel_proofmass.svg)

**Figure 1.4.** A capacitive MEMS accelerometer measures acceleration by sensing how far a spring-tethered proof mass deflects. **(a)** The structure, with the differential capacitor gaps and the steady-state force balance labelled in place; a single sensitive axis is shown, and a three-axis part stacks three such structures on orthogonal axes. **(b)** The same device as a lumped second-order system, in which the damper $b$ is the gas squeezed between the plates. This is where the spring earns its keep: the flexure stiffness, through $\omega_0$, is what sets the sensitivity. **(c)** The consequence, and the reason usable bandwidth always sits below resonance. Panel (c) is a schematic of the canonical second-order response on unlabelled logarithmic axes, drawn for its shape rather than as a measurement: the peak stands a factor $Q$ above the flat level, where $Q$ is the quality factor the damping sets, and it carries no numbers on its axes, as recorded in the provenance sidecar. Figure 1.9 draws the same lumped vocabulary twice over. Source: `book/figures/01_accel_proofmass.py`.

Here is the first thing that trips up everyone. An accelerometer does not measure acceleration. It measures *specific force*: the net non-gravitational force per unit mass. In free fall the proof mass and its frame accelerate together, the spring relaxes, and the reading is zero even though the device is accelerating at $g$. Sitting still on a table, the reading is $9.81\,\mathrm{m/s^2}$ pointing *up*, because the table pushes the frame up against gravity. The clean way to write it: let $\boldsymbol{a}$ be the true acceleration of the device in an *inertial frame*, a frame whose axes neither accelerate nor rotate with respect to the rest of the universe (in practice, the non-rotating Earth-centered frame of section 5.2.4), and let $\boldsymbol{g}$ be the gravity vector. The sensed specific force is

$$
\boldsymbol{f} = \boldsymbol{a} - \boldsymbol{g}, \tag{1.2}
$$

expressed in the sensor’s body axes [111]. Referenced to the rotating Earth instead of to an inertial frame, the same split subtracts gravity proper, which adds the centrifugal term of the Earth’s rotation to the gravitational attraction. The two subtrahends differ by at most about $0.034\,\mathrm{m/s^2}$, a third of a percent of $g$, which is below anything this book measures, so we use them interchangeably.

Physics has its own name for the same vector, and it is worth carrying both. The quantity in eq. (1.2) is the device’s *proper acceleration*: its acceleration measured relative to a frame that is falling freely alongside it. The $\boldsymbol{a}$ in that equation is the *coordinate acceleration*, the ordinary kinematic acceleration you would get by differentiating position twice in the inertial frame of eq. (1.2), and it is the quantity every motion model in this book propagates. Those models propagate it in the local-frame form of eq. (6.3), which neglects the Earth’s rotation and the transport rate, so the correspondence is a local one and not an exact identity. Read in words, eq. (1.2) says that proper acceleration is coordinate acceleration minus gravity. Engineers say specific force because it names what the spring inside the part is reacting to. Physicists say proper acceleration because it names what a freely falling observer would see [222]. They are two names for one measurement, and neither of them is $\boldsymbol{a}$.

To recover the acceleration you actually want, the kind you integrate for velocity, you must know the device’s orientation so you can subtract gravity. That single fact is why an accelerometer alone cannot give you position, and why attitude (from the gyroscope) and acceleration are inseparable in inertial navigation. We keep the mechanization itself for eq. (6.3), where the tracker is built. Here it is enough to internalize that gravity is always in the signal, and for pedestrian motion it is several times larger than the motion itself.

> **Definition: Specific force, or proper acceleration**
>
> An accelerometer measures *specific force*, the net non-gravitational force per unit mass: $\boldsymbol{f}=\boldsymbol{a}-\boldsymbol{g}$ in body axes. Physics calls it *proper acceleration*, acceleration relative to a freely falling frame; $\boldsymbol{a}$ is the *coordinate acceleration*, whose double integral is position. Gravity is always in the raw signal: a still device reads about $9.81\,\mathrm{m/s^2}$ pointing up, a falling one reads zero. Later chapters say specific force and inherit this sign convention.

> **Field Note: $g$ or $\mathrm{m/s^2}$?**
>
> Datasheets report in standard gravity, $1\,g = 9.80665\,\mathrm{m/s^2}$ by definition, and quote noise and bias in its sub-units ($1\,\mathrm{mg}=9.81\times10^{-3}\,\mathrm{m/s^2}$, $1\,\mu\mathrm{g}=9.81\times10^{-6}\,\mathrm{m/s^2}$); integration wants SI. Use SI internally, convert once at the driver, and never carry a raw least-significant-bit (“LSB”) count past the point where its sensitivity is known. This book quotes small errors in $\mu\mathrm{g}$, large signals in SI.

## 1.3.2 Reading the Accelerometer: At Rest, In Motion, In Free Fall

Three poses you can produce with your own hand turn eq. (1.2) from an equation into a reflex (fig. 1.6). In all three the device is in the FRD body frame of section 1.2: $x$ forward, $y$ right, $z$ down.

**At rest on a level table.** The true acceleration is zero, so $\boldsymbol{f}=\boldsymbol{a}-\boldsymbol{g}=-\boldsymbol{g}$. With the device level, its $z$ (Down) axis points along gravity, so in body axes $\boldsymbol{g}^{\mathrm{b}}=(0,0,+g)$ and the reading is

$$
\boldsymbol{f}^{\mathrm{b}} = (0,\,0,\,-g), \qquad g\approx 9.81\,\mathrm{m/s^2}. \tag{1.3}
$$

By eq. (1.3) the vertical channel reads $-g$, not $+g$. The minus sign is the whole point of specific force: the table pushes the case *up*, the sensed force points up, and up is $-z$ in FRD (fig. 1.5). Proper acceleration says the same thing in one line. Relative to a frame falling freely past the table, a device held still on the table is accelerating *upward* at $g$, because the table is what does the accelerating; that upward $g$ is the proper acceleration, and $(0,0,-g)$ is how it prints on FRD axes. Equivalently, whichever body axis physically points up, opposing gravity, reads $+g$; the axis pointing down reads $-g$; the two horizontal axes read zero. This is the same convention the six-position calibration uses (section 1.3.4), and it is the fastest sanity check there is: a level, still, healthy accelerometer reads $-9.81$ on Down and about zero on the other two. Anything else is a bias, a tilt, or a wiring swap.

![Level device at rest: gravity down, table normal up, sensed specific force up, Down axis reads -g](../img/01_accel_ontable.svg)

**Figure 1.5.** An accelerometer at rest on a level table. Gravity pulls the case down, the table pushes it up, and the sensed specific force points *up* at $1\,g$. In the FRD body frame that up-pointing reading is $\boldsymbol{f}^{\mathrm{b}}=(0,0,-g)$: the Down axis reads $-9.81\,\mathrm{m/s^2}$ and the two horizontal axes read zero. Source: `book/figures/01_accel_ontable.py`.

**Push it forward, then pull it back.** Hold the device level and slide it straight forward along $+x$, then bring it back to rest. The vertical channel sits at $-g$ the entire time, unmoved by the horizontal motion. The forward channel tells the story of the stroke. Accelerating forward makes $a_x>0$, so $f_x>0$; decelerating to a stop flips $a_x<0$, so $f_x<0$. The push is therefore a positive-then-negative doublet on $x$, and the return stroke is its mirror, negative-then-positive, because pulling back is acceleration along $-x$ followed by a decelerating stop. The area under $f_x$ over the whole out-and-back is zero, which is exactly why raw specific force cannot be integrated blindly into position: the device ends where it started, but only if the two doublets cancel perfectly, and any bias breaks that cancellation and leaks straight into velocity.

**Drop it: free fall.** Let the device fall freely. Now the case and the proof mass accelerate together at $\boldsymbol{a}=\boldsymbol{g}$, the flexures relax, and

$$
\boldsymbol{f}^{\mathrm{b}} = \boldsymbol{a}-\boldsymbol{g} = \boldsymbol{0}. \tag{1.4}
$$

By eq. (1.4) every axis reads approximately zero for the duration of the fall, then spikes hard on impact. A falling accelerometer reads weightless, which is the cleanest possible demonstration that the instrument measures specific force and not acceleration: it is accelerating at a full $g$ and reporting nothing. In the other language, its proper acceleration is zero because it is at rest with respect to the very frame proper acceleration is measured against, while its coordinate acceleration is $g$. The two poses bracket the idea: still on the table, proper acceleration $g$ upward and coordinate acceleration zero; in free fall, proper acceleration zero and coordinate acceleration $g$ downward. Free-fall detection in phones and drives is exactly this near-zero-norm trigger.

![Three-panel accel specific-force time series: at rest, hand forward-then-back doublets, free fall to zero then impact](../img/01_accel_signals.svg)

**Figure 1.6.** The accelerometer’s specific force through three poses (FRD body axes). *At rest*, Down holds at $-g$ and the horizontals at zero. *Hand forward then back*, Down stays at $-g$ while the forward axis writes a positive-then-negative doublet for the push and its mirror for the return, whose areas cancel. *Free fall*, all three axes fall to about zero until an impact spike of about $8g$. The round-trip velocity integral is not exactly zero but a noise walk of about $1.6\times10^{-3}\,\mathrm{m/s}$, a reminder that raw specific force cannot be integrated blindly. Illustrative synthetic signals (injected motion profiles passed through white noise at the MTi-7’s published density), not a recorded log. Source: `book/figures/01_accel_signals.py`.

## 1.3.3 What Goes Wrong: Bias, Scale Factor, Nonlinearity, Cross-Axis, Temperature

> **Key Idea**
>
> A real accelerometer adds bias, scale error, axis misalignment, and noise to the specific force. Bias does the most damage, because it integrates twice into position, and temperature moves every repeatable term.

A real accelerometer does not report the specific force $\boldsymbol{f}$ of eq. (1.2). It reports a corrupted version of it, and the corruptions fall into a small, fixed set. Write the three-axis measurement $\tilde{\boldsymbol{f}}$ as

$$
\tilde{\boldsymbol{f}} = \boldsymbol{S}_a\,\boldsymbol{M}_a\,\boldsymbol{f} + \boldsymbol{b}_a + \boldsymbol{n}_a, \tag{1.5}
$$

where $\boldsymbol{S}_a$ is a diagonal scale-factor matrix, $\boldsymbol{M}_a$ captures axis misalignment and cross-axis coupling, $\boldsymbol{b}_a$ is the bias, and $\boldsymbol{n}_a$ is random noise. Each term has a physical cause and a datasheet number.

**Bias.** The reading is nonzero when the true specific force along an axis is zero. Bias splits into a *turn-on* part, constant within one power cycle but changing each time you boot the device, and an *in-run* part that slowly wanders while running (the bias-instability process we formalize in section 1.7.1). The magnitude spans a wide range by grade. A consumer-grade part can leave a zero-$g$ offset of a couple of tenths of a $\mathrm{m/s^2}$; integrate that uncorrected for ten seconds and velocity is already off by a few $\mathrm{m/s}$. A good industrial part holds its in-run bias hundreds of times tighter. Bias is the single most damaging accelerometer error, because it integrates twice into a position error that grows as $t^2$ (section 1.5 budgets that growth against the gyroscope’s).

> **Example: Zero-$g$ offset by grade**
>
> The consumer BMI270 bounds its zero-$g$ offset at $\pm 20\,\mathrm{mg}$ [38], or $\pm 0.2\,\mathrm{m/s^2}$: uncorrected for ten seconds, velocity is off by $2\,\mathrm{m/s}$. The bound is over-lifetime (section 13.9). The industrial MTi-7 holds in-run bias stability near $40\,\mu\mathrm{g}$ [349], five hundred times smaller, though one bounds where the zero sits, the other how far it wanders.

**Scale factor.** A true $1\,\mathrm{m/s^2}$ produces a reading of $(1+s)\,\mathrm{m/s^2}$. The error $s$ is quoted in parts per million or percent; consumer parts are around $0.1$–$1\%$. Scale-factor error is proportional to the signal, so it is invisible at rest and only bites during high-acceleration events.

**Nonlinearity.** The proof-mass response is not perfectly linear across the full range, so the scale factor itself drifts with amplitude. Quoted as a percent of full scale, it matters mainly near the range limits and during impacts.

**Cross-axis (misalignment) coupling.** The three sensitive axes are never perfectly orthogonal and never perfectly aligned with the package. A fraction of the $x$-acceleration leaks into the $y$ and $z$ readings; the off-diagonal entries of $\boldsymbol{M}_a$, typically well under $1\%$, capture this. It masquerades as a correlated bias when the device is tilted, which is exactly the pedestrian case. It is worth separating two misalignments that get conflated. The first is *intra-triad non-orthogonality*: the sensor’s own $x$, $y$, $z$ elements are not exactly mutually perpendicular, an artifact of the die and package that $\boldsymbol{M}_a$ captures and the multi-position calibration below recovers. The second is *chip-to-body misalignment*: the whole sensor triad is rotated relative to the platform axes you actually navigate in, whether that is the vehicle centerline, the drone frame, or the foot. That second rotation is a *boresight* between two rigid frames. Gravity-based calibration cannot see it. It is recovered instead at the system level against a known body reference (section 1.8.2). Confuse the two and you will “calibrate” forever and still read a heading that is a few degrees off.

**Temperature.** Silicon stiffness and reference voltages drift with temperature, so both bias and scale factor move as the part heats up. This happens during the first minutes after power-on and again with the environment. A consumer part’s temperature coefficient of offset (TCO) is large enough that an ordinary warm-up, cold start to warm pocket, shifts the bias by a meaningful fraction of its whole turn-on offset, from heat alone with no motion at all. Self-heating gives a characteristic warm-up transient in the first few minutes of any log (fig. 1.7). This is why serious calibrations are temperature-tabled, and why the grade discussion later measures how far a frozen bench calibration drifts once the temperature moves (fig. 1.22).

> **Example: Putting a number on it**
>
> The BMI270 accelerometer temperature coefficient of offset is about $\pm 0.25\,\mathrm{mg/K}$ [38], so a $20\,\mathrm{K}$ swing is a $5\,\mathrm{mg}$ bias shift: a quarter of the $\pm 20\,\mathrm{mg}$ that part’s datasheet allows its zero-$g$ offset across the whole service life, temperature included, spent by one warm-up.

![Sensor bias drifts with die temperature. Heating and cooling sweeps do not retrace the same path: they close a hysteresis loop about the mean temperature coefficient of offset, and a warm-up transient dominates the first minutes after power-on.](../img/01_bias_vs_temp.svg)

**Figure 1.7.** Sensor bias drifts with die temperature. Heating and cooling sweeps do not retrace the same path: they close a hysteresis loop about the mean temperature coefficient of offset, and a warm-up transient dominates the first minutes after power-on. Calibrating at one temperature, on one sweep direction, does not fix another. Synthetic chamber-cycle and warm-up model, not measured data. Source: `book/figures/01_bias_vs_temp.py`.

The important split, which we return to in section 1.7.3: bias, scale factor, nonlinearity, and misalignment are *deterministic*. They are repeatable, so calibration removes most of them. The noise term $\boldsymbol{n}_a$ is *stochastic*. You cannot calibrate it away, only characterize it (section 1.7.2) and hand its magnitude to a filter.

## 1.3.4 Manual Calibration: The Multi-Position Method

You do not need a rate table or an optical bench to calibrate an accelerometer. You already own a perfect reference: gravity. Anywhere on Earth its magnitude is known and locally constant, so in *any* static orientation the corrected specific force must have magnitude $g$. That single constraint pins down every deterministic term in eq. (1.5).

We start deliberately with the simplest, by-hand version of calibration, because its whole value is intuition: you can see exactly which pose exposes which parameter and watch gravity do the work. It is not the last word. Production systems fold calibration into the estimator itself, treating bias and scale as slowly varying states the filter tracks online, and the temperature-tabling and continuous re-estimation this section motivates are taken up properly once we have the state-estimation machinery in later chapters. Learn the manual method first; the automated one is the same physics with a filter wrapped around it.

**The six-position method.** Rest the device motionless on each of its six faces. In a static pose the true acceleration is zero, so the specific force is exactly $-\boldsymbol{g}$: the axis pointing up against gravity should read $+g$, the axis pointing down $-g$, the other two zero. Reading one axis $k$ in its up and down poses gives two measurements $r_k^{+}$ and $r_k^{-}$, and the per-axis bias and scale fall straight out:

$$
b_{a,k} = \frac{r_k^{+} + r_k^{-}}{2}, \qquad 1 + s_k = \frac{r_k^{+} - r_k^{-}}{2\,g}. \tag{1.6}
$$

The bias is the midpoint of the two readings, where the sensor sits when its true input is zero; the scale is the half-span divided by the reference $g$. Six poses, three axes, three biases and three scale factors: most of the deterministic error, recovered from a flat table and a patient hand. Figure 1.8 lays the six poses out side by side, one axis up, one down and two flat in each, so you can see which pose exposes which parameter.

**Recovering the misalignment.** The six axis-aligned faces cannot see $\boldsymbol{M}_a$, because with an axis pointing straight up no gravity leaks into the other two channels to reveal the coupling. Add tilted poses. A misaligned axis reads a component of gravity that a perfectly orthogonal one would not, so the off-axis readings in a tilted pose are exactly the off-diagonal entries of $\boldsymbol{M}_a$ at work. In practice one drops the face-by-face algebra and fits everything at once. Collect $N$ arbitrary static orientations, write the corrected estimate $\hat{\boldsymbol{f}}_i = (\boldsymbol{S}_a\boldsymbol{M}_a)^{-1}(\tilde{\boldsymbol{f}}_i - \boldsymbol{b}_a)$, and choose the nine parameters (three bias, three scale, three misalignment terms of the upper-triangular $\boldsymbol{S}_a\boldsymbol{M}_a$) that make every corrected vector land on the gravity sphere:

$$
\min_{\boldsymbol{S}_a,\,\boldsymbol{M}_a,\,\boldsymbol{b}_a}\; \sum_{i=1}^{N}\Big(\big\lVert (\boldsymbol{S}_a\boldsymbol{M}_a)^{-1}(\tilde{\boldsymbol{f}}_i-\boldsymbol{b}_a)\big\rVert - g\Big)^2. \tag{1.7}
$$

This is a small nonlinear least-squares problem, solved in a few Levenberg–Marquardt iterations (remark 1.1). It needs no fixture: tumble the device slowly through a couple of dozen rest positions, let an automatic static detector pick the still intervals, and solve. That equipment-free recipe is the one Madgwick documented in his sensor-calibration notes [201] and that Tedaldi and colleagues made robust with a parameterless static detector [315]. Note what eq. (1.7) recovers and what it does not. It fixes the sensor triad in its *own* frame, but the gravity constraint is rotation-invariant, so it says nothing about the chip-to-body boresight of section 1.3.3. That still needs a known platform reference.

![The six-position calibration. Resting the device on each face puts one axis at +g, one at -g, and two at zero, which by eq. (1.6) gives bias and scale per axis; extra tilted poses expose the misalignment.](../img/01_accel_sixpos.svg)

**Figure 1.8.** The six-position calibration. Resting the device on each face puts one axis at $+g$, one at $-g$, and two at zero, which by eq. (1.6) gives bias and scale per axis; extra tilted poses expose the misalignment. Gravity is the reference, so no lab equipment is required; on this synthetic run the recovered bias lands within $1.8\%$ of the injected value and the fitted scale-and-misalignment matrix matches the injected one to a Gram-matrix error of about $5\times10^{-4}$. Source: `book/figures/01_accel_sixpos.py`.

**Remark 1.1 (Runnable).** The six-position closed form and the full multi-position least-squares fit ship as the fixed-seed script `book/code/01_accel_calibration`, validated against injected ground truth so the recovered bias, scale, and misalignment can be checked against the values that generated the data.

**Why one calibration is not enough: temperature.** The parameters in eqs. (1.6) and (1.7) are not constants of the device. They are constants of the device *at the temperature you calibrated*. Silicon stiffness, the capacitive gap geometry, and the reference voltages all move with temperature, so the bias shifts (the temperature coefficient of offset from section 1.3.3), the scale factor breathes by tens to hundreds of ppm per kelvin, and even the white-noise density creeps up at temperature extremes. A calibration taken at a bench $25\,^\circ\mathrm{C}$ is simply wrong for the same device running warm in a pocket or cold on a winter handlebar. The warm-up transient means it is even wrong against itself for the first few minutes after power-on (fig. 1.7).

Production systems handle this three ways, in increasing order of cost. The cheapest is to re-run the static bias step at every boot (section 1.7.3). The next is to log die temperature and apply a fitted linear coefficient $\boldsymbol{b}_a(T)=\boldsymbol{b}_a(T_0)+\boldsymbol{k}_b\,(T-T_0)$ online. The most thorough, for parts that must hold accuracy across a wide range, is to sweep the sensor through a thermal chamber and store a full lookup table of bias and scale versus temperature. The grade comparison later (fig. 1.22) shows exactly how a frozen bench calibration decays once the temperature moves, and how much worse a consumer part fares than a high-grade one.

> **Rule of thumb**
>
> A calibration has a temperature stamp. A system that ignores it re-earns the error it thought it removed.

## 1.3.5 The Accelerometer Datasheet

Datasheets bury the four numbers you need under a hundred you do not. For the accelerometer, hunt for these.

**Full-scale range.** The maximum specific force before clipping, in $g$. Pedestrian motion rarely exceeds $\pm 4g$, but a phone dropped on a desk hits tens of $g$ for a millisecond and will saturate a $\pm 2g$ setting, corrupting the step that follows. Pick range for your worst transient, not your average.

**Noise density.** The spectral density of the white noise, in $\mu\mathrm{g}/\sqrt{\mathrm{Hz}}$. This is the number that sets how much random jitter appears once you fix a bandwidth: the root-mean-square (RMS) noise is (noise density) $\times \sqrt{\text{bandwidth}}$. A consumer accelerometer’s density runs a couple of times higher than an industrial part’s, so at a $100\,\mathrm{Hz}$ output bandwidth a consumer part jitters at a milli-$g$ or so RMS. Noise density, not the raw RMS, is the portable number, because it lets you predict the noise at whatever bandwidth you end up running.

**In-run bias stability.** The floor of the slow bias wander, quoted in $\mu\mathrm{g}$ for an accelerometer. It is the minimum of the Allan-deviation curve (section 1.7.2). This is the bias error you are stuck with even after a perfect calibration, because it changes while you run.

**Bandwidth / output data rate.** The analog bandwidth and the digital output rate are different things. A part can stream $200\,\mathrm{Hz}$ samples through a $50\,\mathrm{Hz}$ analog filter: you get $200$ numbers a second but only $50\,\mathrm{Hz}$ of real signal, and anything above the filter is attenuated. Match the bandwidth to your motion (pedestrian step dynamics live below $\sim 10\,\mathrm{Hz}$) and be aware of aliasing if the two are mismatched.

Two habits save real debugging time. First, “typical” means typical. A noise-density spec is usually a median part at $25\,^\circ\mathrm{C}$, not a guaranteed maximum, and the tails are wider than you expect across a production run. Second, the bias-stability number assumes the temperature-controlled test the manufacturer ran, so your device in the field will do worse.

> **Example: Two datasheets, side by side**
>
> The consumer Bosch BMI270 accelerometer has a noise density of $160\,\mu\mathrm{g}/\sqrt{\mathrm{Hz}}$ [38], so over a $100\,\mathrm{Hz}$ bandwidth it jitters at $160\times\sqrt{100}=1.6\,\mathrm{mg}$ RMS. The industrial Xsens MTi-7 of our pedestrian dataset, ULISS (Ubiquitous Localization with Inertial Sensors and Satellites) [93], is quieter: $70\,\mu\mathrm{g}/\sqrt{\mathrm{Hz}}$, with $40\,\mu\mathrm{g}$ in-run bias stability [349].

## References

[38] Bosch Sensortec GmbH. BMI270: 6-axis, smart, low-power inertial measurement unit for high-performance applications — datasheet. Document BST-BMI270-DS000-08, revision 1.6, March 2026. URL <https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf>.

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[201] Sebastian O. H. Madgwick. Automated calibration of an accelerometers, magnetometers and gyroscopes — a feasibility study. Technical report, x-io Technologies, 2011. URL <https://www.semanticscholar.org/paper/20e33f4649c94e7b4673cc78bf66ee2c26c91e46>. Internal report, University of Bristol / x-io Technologies.

[222] Martín Monteiro, Cecilia Cabeza, and Arturo C. Martí. Acceleration measurements using smartphone sensors: Dealing with the equivalence principle. *Revista Brasileira de Ensino de Física*, 37(1):1303, 2015. doi: [10.1590/S1806-11173711639](https://doi.org/10.1590/S1806-11173711639). Open access; preprint [arXiv:1406.3867](https://arxiv.org/abs/1406.3867).

[315] David Tedaldi, Alberto Pretto, and Emanuele Menegatti. A robust and easy to implement method for IMU calibration without external equipments. In *2014 IEEE International Conference on Robotics and Automation (ICRA)*, pages 3042–3049, 2014. doi: [10.1109/ICRA.2014.6907297](https://doi.org/10.1109/ICRA.2014.6907297).

[349] Xsens Technologies B.V. (Movella). MTi-7 GNSS/INS: Product specification leaflet. Product leaflet, Movella, May 2023. URL <https://www.xsens.com/hubfs/Downloads/Leaflets/MTi-7.pdf>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Accelerometer", Section 1.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-accelerometer/

```bibtex
@incollection{mohamed2026nvmt-1-3-the-accelerometer,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Accelerometer}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {10--21},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-accelerometer/}
}
```

## For AI agents

- What this is: Section 1.3 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-accelerometer/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-accelerometer/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
