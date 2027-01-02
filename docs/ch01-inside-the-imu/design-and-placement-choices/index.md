# 1.8 Design and Placement Choices

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 52 to 66.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/design-and-placement-choices/>

> **Key Idea**
>
> Around the chip, the choices that matter are grade, which buys unaided drift time; mount and board layout, which decide what reaches the sensor; temperature, which moves every calibration; and output rate and timestamps, which decide whether a filter can trust the samples.

## 1.8.1 Grade and Cost: Consumer, Industrial, Tactical, Navigation

IMUs are sold in grades, and the grade is essentially a statement about gyro bias instability, the term that ultimately bounds unaided heading. The conventional tiers span five orders of magnitude or more in that one number [110] (table 1.3). Consumer parts, the kind in every phone, sit at the top with bias instabilities of tens to hundreds of $^\circ/\mathrm{h}$ and cost a few dollars. Navigation-grade units, the kind in an airliner, sit at the bottom below $0.01\,^\circ/\mathrm{h}$ and cost as much as a car. The industrial-grade module in our pedestrian anchor sits in the middle: at a few $^\circ/\mathrm{h}$ it is markedly better than a raw phone IMU, at a module price of a few hundred dollars.

**Table 1.3.** IMU grades, indexed by gyroscope bias instability, with representative accelerometer bias and use cases. Order-of-magnitude bands after [110]; exact boundaries vary by author. Cost is indicative unit price, not a quote. Here AHRS denotes an attitude and heading reference system.

| Grade | Gyro bias instab. | Accel bias | Typical use | Cost |
| --- | --- | --- | --- | --- |
| Consumer | $10$–$1000\,^\circ/\mathrm{h}$ | $1$–$10\,\mathrm{mg}$ | phones, wearables | \$1–10 |
| Industrial | $1$–$10\,^\circ/\mathrm{h}$ | $50$–$500\,\mu\mathrm{g}$ | drones, robots, AHRS | \$10$^2$–10$^3$ |
| Tactical | $0.1$–$1\,^\circ/\mathrm{h}$ | $10$–$50\,\mu\mathrm{g}$ | guided systems, survey | \$10$^3$–10$^4$ |
| Navigation | $<0.01\,^\circ/\mathrm{h}$ | $<10\,\mu\mathrm{g}$ | aircraft, submarines | $>$\$10$^4$ |

The design lesson is that grade buys you *unaided* drift time, and nothing else. If your system has frequent absolute fixes, whether GNSS outdoors or map and step constraints for a pedestrian, a consumer IMU aided well beats an expensive IMU aided badly, because the aiding bounds the drift the cheap sensor would otherwise accumulate. For a phone-app pedestrian-dead-reckoning (PDR) product the IMU is fixed for you, whatever the phone ships. For a dedicated wearable, a good industrial part is the usual sweet spot. What the grade axis cannot tell you is what the chosen part becomes once it is soldered into a product and shipped, which is a production question rather than a selection one (chapter 13). Here the point is only that the grade axis is a drift-time-versus-dollars curve.

> **Rule of thumb**
>
> Spend on grade only in proportion to how long you must coast without an absolute fix. Aiding, not silicon, is what bounds drift.

Grade buys more than a lower bias-instability floor; it also buys thermal stability, and that is easy to overlook. A frozen bench calibration is only valid near the temperature it was taken at, and the cheaper the part, the faster that validity decays as the die heats or cools. Figure 1.22 freezes one calibration at a $25\,^\circ\mathrm{C}$ bench, then drives a consumer-grade and a high-grade part through a full heating-and-cooling cycle and plots the residual bias each frozen calibration leaves behind. The high-grade trace nearly retraces itself; the consumer part opens a *hysteresis loop*, reading a different bias at the same temperature depending on whether it is warming or cooling. The loop is thin on the main panel’s shared scale, about $0.19\,\mathrm{mg}$ between the heating and cooling legs at mid-sweep, so the figure’s lower panel draws the signed heating-minus-cooling gap on its own magnified scale. The gap is systematic: at the reference temperature the consumer gap is about $3.8\times$ the high-grade gap, and the largest consumer gap is roughly $15\times$ the largest high-grade gap. So the drift budget of table 1.3 is not the whole story: spending on grade also tightens how far a one-time calibration wanders with temperature, though it never removes the temperature stamp entirely.

![A frozen bench calibration under a full temperature cycle, consumer-grade versus high-grade. Panel (a) shows the residual bias each frozen calibration leaves behind.](../img/01_case_study_thermal.svg)

**Figure 1.22.** A frozen bench calibration under a full temperature cycle, consumer-grade versus high-grade. Panel (a) shows the residual bias each frozen calibration leaves behind. The high-grade part nearly retraces itself heating and cooling; the consumer part does not retrace itself, reading a different bias at the same temperature depending on direction, a hysteresis gap of about $0.19\,\mathrm{mg}$ between the legs at mid-sweep, $3.8\times$ the high-grade gap at the $25\,^\circ\mathrm{C}$ reference. Panel (b) makes that separation directly visible: the signed heating-minus-cooling gap per grade, drawn on its own magnified scale against a zero line, so the loop’s width is readable instead of compressed into panel (a)’s shared axis. Synthetic data (documented model, not measured): no commercial-safe real thermal-cycle dataset for a consumer-grade IMU was available, so both traces come from a documented hysteresis model. The consumer trace uses the BMI270 datasheet temperature coefficient cited earlier; the high-grade coefficient is a modeling choice, set to about one twenty-fifth of it, because no published value was found. The heating/cooling asymmetry is grounded in measured behavior reported by [154, 270]. Source: `book/figures/01_case_study_thermal.py`.

> **Code Pointer: Run the thermal-grade comparison**
>
> The heating-and-cooling experiment ships as the fixed-seed script `book/code/01_case_study_thermal.py`. It drives both grade configurations through one chamber round trip, splits residual bias into heating and cooling legs, and reports the median and P90 of the heating-versus-cooling gap per grade. The data is synthetic (a documented model, not a measured device); every number it prints and every caption built from it says so.

## 1.8.2 Where to Mount the IMU

Where you put the IMU changes what it measures, sometimes more than which IMU you buy. Two physical effects dominate. First, *lever-arm*: an IMU mounted a distance $\boldsymbol{r}$ from the body’s center of rotation senses an extra centripetal and tangential acceleration, $\boldsymbol{\omega}\times(\boldsymbol{\omega}\times\boldsymbol{r})+\dot{\boldsymbol{\omega}}\times \boldsymbol{r}$, that has nothing to do with the body’s translation. On a swinging arm this is not small. Second, *orientation misalignment*: however you clip the device on, its axes are rotated relative to the body you care about, and that unknown rotation folds straight into heading unless you estimate it.

The lever-arm expression is a rigid-body result, and a person is not a rigid body. It assumes one body, one angular rate $\boldsymbol{\omega}$ shared by every point on it, and a fixed offset $\boldsymbol{r}$ from a single center of rotation. A car or a drone is exactly that body, which is why the vehicle case below is a correction you can measure once and subtract. A walking person is instead a chain of segments, foot, shank, thigh, torso, and arm, hinged at joints, each with its own angular rate and each moving relative to the others. The formula still holds one segment at a time, with that segment’s own $\boldsymbol{\omega}$ and center of rotation, but it says nothing about the motion between segments, which reaches the sensor as real acceleration with no rigid-body model behind it: a wrist unit sees shoulder, elbow, and wrist rotation compounded, and a phone in a pocket adds fabric slip and thigh flexion on top of the leg’s swing. So the carry positions below are not lever arms you can compensate. For a foot, pocket, or wrist mount, treat the expression as an order-of-magnitude estimate of the swing term; what you can actually subtract is a rigid mount’s constant $\boldsymbol{r}$.

For pedestrian carry the placement choice is really a choice of signal character.

- **Foot.** Richest step signal and, crucially, a moment of true zero velocity at each stance phase, the basis of zero-velocity updates that reset velocity drift at every step. Best accuracy, worst ergonomics; used in dedicated wearables.
- **Pocket / waist.** Near the body center, so lever-arm is modest and the step signature is clean. The default for phone-based PDR.
- **Wrist.** Large lever-arm from arm swing dominates the accelerometer; the step signal is buried under the swing, and step detection has to work harder.
- **Chest / head.** Stable orientation, weak step impulse; good for attitude, poor for step counting.

Vehicles and drones move the problem from ergonomics to geometry. On a car or a drone you are not choosing a carry position, you are bolting the IMU into a rigid body and you must answer two questions precisely: where is it relative to the point you are navigating, and how are its axes rotated relative to the platform’s. *Lever-arm* is now a hard number: an automotive IMU mounted in the trunk but reporting motion about the rear axle, or a drone IMU offset from the center of mass, senses the centripetal and tangential terms $\boldsymbol{\omega}\times(\boldsymbol{\omega}\times\boldsymbol{r})+\dot{\boldsymbol{\omega}}\times\boldsymbol{r}$ on every turn, and unlike a swinging arm this offset is constant, so you can and must measure $\boldsymbol{r}$ once and compensate it. *Frame alignment* is the chip-to-body boresight of section 1.3.3: the sensor’s axes must be expressed in the vehicle body frame (forward-right-down for a car, the flight-control frame for a drone) before any of it means anything, and a small mounting rotation folds directly into heading and into the gravity direction the accelerometer sees. Two rules that save real integration time: mount the sensor as close to the center of rotation as the mechanical design allows so the lever-arm terms stay small, and recover the boresight during a system-level alignment (drive/fly a known trajectory, or level the platform on a known reference) rather than trusting the computer-aided-design (CAD) drawing. The gravity-based calibration of section 1.3.4 cannot supply this rotation; only a known body-frame reference can.

The raw accelerometer-norm step signature differs visibly across these mounts (fig. 1.23), and that difference propagates all the way to the step detector the PDR chapter builds. Choose the mount for the signal your algorithm needs: foot for drift resets, waist for clean steps. Then, whatever you choose, either fix the device rigidly or estimate its misalignment, because a device that shifts in a pocket changes both its lever-arm and its axes mid-walk.

![The same walk, sensed at three carry positions. Foot mounts give a sharp, periodic step impulse; wrist mounts bury it under arm-swing lever-arm acceleration. Placement decides how hard step detection has to work.](../img/01_placement_steps.svg)

**Figure 1.23.** The same walk, sensed at three carry positions. Foot mounts give a sharp, periodic step impulse; wrist mounts bury it under arm-swing lever-arm acceleration. Placement decides how hard step detection has to work. Illustrative synthetic data: no commercial-safe multi-mount pedestrian dataset was available, so the three carry positions are modeled (footstrike and lever-arm signatures) and passed through the MTi-7’s published noise figures rather than recorded from one real device. Source: `book/figures/01_placement_steps.py`.

## 1.8.3 Placing the Sensor on the Board: Electromagnetic Interference (EMI) and Coexistence

Choosing the mounting point on the platform is only half of placement. The other half is where the sensor sits on the circuit board, among neighbors that generate exactly the fields and vibrations it is trying to measure. Practitioners call this a coexistence analysis, and the magnetometer is its first casualty. Earth’s field is tens of microtesla. The field from a current-carrying trace, a speaker’s voice coil, a haptic motor, or a display’s backlight driver can be larger, and it lives right there on the same board. The failure mode is not steady, it is transient. When a display panel switches on or off, or a speaker plays a bass note, the current step induces a magnetic step at the sensor, and a heading that was fine a moment ago jumps by degrees. You cannot calibrate this out, because it is $\boldsymbol{d}(t)$, not hard-iron. You can only place the magnetometer as far as possible from the high-current offenders (speaker, display connector, battery and charger traces, antenna feed), keep those traces routed away from it, and, where the geometry is unavoidable, gate the magnetometer against the known switching events.

> **Common errors**
>
> A heading that jumps by degrees the instant the screen turns on or a bass note plays is almost never a filter bug. It is a board-coexistence problem: a switching current inducing a magnetic step at the magnetometer. No amount of tuning fixes it downstream; it has to be gated or laid out away.

The accelerometer and gyroscope, the physical inertial pair and the “IMU” proper, fail to a different neighbor: mechanical energy. Any structure-borne vibration in their band is indistinguishable from real motion, and the gyroscope’s $g$-sensitivity (section 1.4.3) turns board vibration into phantom rotation. Mount the IMU on the *stiffest* part of the assembly, near a mounting boss or a screw, over a supported region of the printed circuit board (PCB), not out on a cantilevered edge or a flexible tab, so that speaker cones, cooling fans, and the board’s own resonances couple into it as little as possible. The two sensors thus pull in opposite directions on the layout. The magnetometer wants distance from the electrical noisemakers; the IMU wants rigidity and distance from the mechanical ones; and a good board plan respects both.

**A worked coexistence example.** Take a realistic wearable or handheld: a processor, a display, a speaker, a microphone, a radio, a battery, and the sensor cluster, all within a few centimeters. Figure 1.24 draws one such board with the answer already applied: the noisy parts gathered into a single keep-out zone at one end, the magnetometer out in the far quiet corner with its clearance called out, and the IMU over a mounting boss. Walk the interference sources and their fixes.

- **Display.** Backlight and panel-refresh currents; on/off and brightness-change transients hit the magnetometer. *Mitigate:* distance, ground-plane shielding under the sensor, and gate the magnetometer on display state changes.
- **Speaker / haptics.** Large time-varying coil current and mechanical vibration; corrupts both magnetometer (field) and gyro (vibration). *Mitigate:* maximize separation, add a mu-metal shield can on the speaker, mount the IMU on stiff substrate away from the speaker.
- **Processor / power supply.** Switching regulators inject broadband electrical noise and self-heat the board. *Mitigate:* local decoupling, keep switching nodes away from the sensor, and account for the thermal load below.
- **Microphone / radio.** Generally low field impact, but the radio’s transmit bursts draw current spikes that show on the magnetometer and can couple into sensor supply rails. *Mitigate:* clean supply decoupling and timing awareness.

The common thread across all four fixes is three tools: *placement* (distance and rigidity), *shielding* (ground planes and shield cans), and *timing* (gate or time-stamp sensor reads against known noisy events). None of them is a filter. All of them happen before a filter ever sees the data, which is exactly why they belong in the sensor chapter.

![On-board coexistence. The magnetometer is placed far from the speaker, display, and power traces (whose switching transients induce heading glitches, inset); the IMU sits over a stiff, supported region away from vibration sources.](../img/01_board_placement.svg)

**Figure 1.24.** On-board coexistence. The magnetometer is placed far from the speaker, display, and power traces (whose switching transients induce heading glitches, inset); the IMU sits over a stiff, supported region away from vibration sources. Placement, shielding, and timing are the three levers. Source: `book/figures/01_board_placement.py`.

> **Warning: Placement can make the signal unrecoverable**
>
> An IMU on a flexing or vibrating substrate, or a magnetometer beside the battery, display, speaker, haptic motor, or a high-current trace, can take on noise or bias larger than the true motion. Once the disturbance dominates, no filter can recover the signal: the information was destroyed before the sample formed (chapter 3). Fix placement in layout, before any of it reaches software.

## 1.8.4 Substrate, Packaging, and Board Flex

The sensor’s own mounting mechanics change its numbers, not just its exposure to neighbors. A MEMS die measures micrometer-scale deflections, so any stress that reaches the die reads as signal. Three mechanisms matter. *Package stress*: the plastic or land-grid-array (LGA) package is soldered to the PCB, and the mismatch in thermal expansion between silicon, package, and board strains the die as temperature changes. This is a large part of why the bias temperature coefficient exists at all, and why the same silicon reads a different bias in two different packages. *Board flex*: if the PCB bends, whether from a pressed button, a squeezed enclosure, or a warped assembly, that bend transmits through the solder joints into the die and shifts the reading, so a sensor near a flexing edge will show bias steps that look like motion. *Substrate compliance*: mounting the board on a soft, resonant substrate lets external vibration reach the die amplified at the substrate’s resonance. The mitigations are mechanical, not algorithmic: place the sensor away from board-bending zones and connectors, use a stiff local substrate or a stiffener under the sensor, keep the solder-mask and copper symmetric around the part to balance stress, and where accuracy demands it, choose a package characterized for low stress sensitivity. The lesson mirrors the temperature one: a noise budget measured on an evaluation board is a floor, and the production enclosure can only make it worse, so budget margin for the mechanics you cannot see on a bench. That floor keeps moving after the product ships, too, since every board revision is a new set of these mechanics and the stress a package holds relaxes over years; section 13.8 and section 13.9 are where the book measures both across a fleet.

## 1.8.5 The Device Thermal Profile in Operation

A device is not isothermal, and it is not at a steady temperature either. From a cold power-on it self-heats: the processor, radio, display, and charger dump watts into a small enclosure, and the sensor die climbs ten degrees or more over the first minutes, then wanders up and down for the rest of the session as the workload changes with each burst of compute, radio transmit, screen-on, or charge cycle. Every one of those temperature moves drags the deterministic errors with it. The accelerometer bias and scale slide along their temperature coefficients (section 1.3.4), and the gyroscope bias, the term that dominates attitude drift, wanders even more (fig. 1.12). The practical shape of a session is therefore a warm-up transient (largest bias drift, worst in the first few minutes, exactly when a user expects the product to just work) followed by slower load-driven excursions. Figure 1.25 draws that shape for a modeled session, die temperature on top and, underneath it, the gyro and accelerometer biases the temperature drags along with it. The shaded interval is the exception. It is not a load at all, and it gets its own treatment once the internal story is told.

![A session’s thermal profile. Self-heating drives a warm-up transient (worst in the first minutes) and load-driven excursions thereafter (top); the IMU bias tracks it through the temperature coefficient (bottom), which is why a one-temperature calibration...](../img/01_thermal_profile.svg)

**Figure 1.25.** A session’s thermal profile. Self-heating drives a warm-up transient (worst in the first minutes) and load-driven excursions thereafter (top); the IMU bias tracks it through the temperature coefficient (bottom), which is why a one-temperature calibration decays in use. The marked events are (1) the first compute burst, (2) a radio-transmit burst, and (3) screen-on, each a load step that nudges die temperature and hence bias. The shaded interval is not one of them: it is an external heat load, sun falling on the case and then shade, and because the device did nothing to cause it, no power-state heuristic would have predicted it. It is also the session’s largest excursion after warm-up, adding about $432\,^\circ/\mathrm{h}$ of gyro bias against at most $270\,^\circ/\mathrm{h}$ for any internal event. Illustrative synthetic session (a modeled warm-up curve, the marked load events, and one modeled external heat load); no real device-thermal log was available, so the temperature trace is generated, not measured. Source: `book/figures/01_thermal_profile.py`.

Self-heating is not the only thermal input once the device is worn. The moment a wrist or pocket unit is put on, the wearer’s body becomes a second heat source: skin runs roughly $33$ to $37\,^\circ\mathrm{C}$, usually well above the surrounding air. The sensor die then sits in a slow transient, drifting toward body temperature over minutes, and in a standing gradient, warm on the body-facing side and cooler on the side exposed to the air. Both act through the same coefficients as processor heat: the transient walks the bias and scale along their temperature curves, and a gradient across the package can bend the response non-uniformly across the die, so the three axes need not drift together. For a pedestrian product the “at rest, warmed up” state you characterized on a bench is not the state on a wrist in cold air against a warm body, so a calibration frozen at bench temperature is already stale the instant the device is put on.

The environment supplies a third set of transients, and they are not the smallest of the three. Sunlight falling on a watch face, or on a phone parked on a dashboard, heats the case from outside on a schedule the processor has no say in, and stepping into shade reverses it. Driving a tree-lined street chops that input into a train of steps, so the die ramps up and down over seconds to a minute instead of settling anywhere. The same thing happens from the cold side: leaving a warm car for winter air, pulling a phone out of a pocket, setting a device down on a cold surface. What makes these worse than self-heating is not the size of the swing but its speed and its one-sidedness. Heat arriving through one face of the case builds the same standing gradient across the die that body contact does, and a fast external step drives a larger instantaneous gradient than the slow internal ramp does, so the three axes drift apart rather than together. Figure 1.25 carries one of these on top of the session’s internal loads: a shaded interval where the case sits in sun, then returns to shade. It is the largest single bias excursion in the session after the warm-up itself, and nothing the device did caused it. The practical consequence is the one the figure makes twice over: bias follows temperature, so what matters is not the one temperature you calibrated at but the range and the rate of change the device actually meets in the field.

This is where the temperature-calibration thread of this chapter pays off. Three habits handle it. First, log die temperature alongside every sample, so the errors are at least *observable*. Second, apply the temperature model you built, a fitted coefficient or a lookup table (section 1.3.4), online against that logged temperature. Third, re-estimate the gyro bias continuously rather than trusting the boot-time value, since the warm-up alone invalidates it.

> **In production**
>
> A system that treats calibration as a one-time, one-temperature event will watch its heading quietly degrade every time the processor heats the board, and blame the filter. Log temperature, model against it, and re-estimate bias online.

## 1.8.6 Choosing the Output Data Rate

> **Key Idea**
>
> The output rate must follow the fastest motion and the vibration the platform rides on. Too low, and energy above the band folds back as believable but false motion; too high, and power, compute, and data grow for nothing.

Every IMU driver forces you to pick one number before you see a single sample: the output data rate (ODR), the sample-per-second rate the chip streams. Set it too low and you miss, or worse corrupt, the motion you are paid to track. Set it too high and you burn power, compute, and storage you did not need. The right value is not folklore. It follows from the motion, and this section shows how to derive it from the one thing you usually know at design time: roughly how fast the platform can move.

**ODR is not bandwidth.** The first trap is treating the ODR as if it were the signal bandwidth. It is not. The ODR is how often the chip hands you a number; the *bandwidth* is how much real signal survives the sensor’s internal analog and digital low-pass (anti-alias) filter before that number is formed. A part can stream a $200\,\mathrm{Hz}$ ODR through a $50\,\mathrm{Hz}$ filter: you get two hundred numbers a second, but only $50\,\mathrm{Hz}$ of genuine motion, and everything above the filter cutoff is attenuated. The governing constraint is Nyquist. To represent a signal whose highest frequency of interest is $f_\mathrm{max}$ without ambiguity, the sample rate $f_s$ (the ODR) must satisfy

$$
f_s > 2\,f_\mathrm{max}, \qquad\text{equivalently}\qquad f_N \equiv \tfrac{1}{2}f_s > f_\mathrm{max}, \tag{1.20}
$$

where $f_N$ is the Nyquist frequency. Two consequences most people get wrong. First, ODR alone guarantees nothing: if the anti-alias filter’s cutoff sits above $f_N$, or if the filter is a gentle single pole that has barely rolled off by $f_N$, high-frequency energy still reaches the sampler and corrupts the band you care about. You must set the filter, not just the rate. Second, satisfying eq. (1.20) for your *signal* does not protect you from energy *above* it: any real content past $f_N$ that the filter fails to remove does not simply vanish.

**The motion artifacts of a wrong ODR.** What happens to that unfiltered high-frequency energy is *aliasing*, and it is the reason a wrong ODR is dangerous rather than merely lossy. A tone at frequency $f > f_N$ is not attenuated by undersampling; it is *folded* back into the band at

$$
f_\mathrm{alias} = \big|\,f - f_s\,\mathrm{round}(f/f_s)\,\big|, \tag{1.21}
$$

which for a single tone between $f_N$ and $f_s$ lands at $f_s - f$. A $95\,\mathrm{Hz}$ motor or propeller vibration sampled at $f_s = 100\,\mathrm{Hz}$ reappears at $5\,\mathrm{Hz}$, squarely inside the pedestrian step band, and it arrives *indistinguishable* from real $5\,\mathrm{Hz}$ motion (fig. 1.28). No downstream filter can undo it, because the information that it was a $95\,\mathrm{Hz}$ vibration was destroyed at the instant of sampling. A step detector then counts phantom steps; an attitude filter integrates a rotation that never happened. Two related artifacts compound it. *Intra-sample motion*: at too low an ODR the sharp impulse of a footfall or a pothole strike falls between samples and is smeared or missed, so the very event your algorithm keys on is under-resolved. *Sample jitter*: if samples do not arrive at a truly uniform $1/f_s$ spacing (bus contention, a busy host), the effective time base wobbles, which both blurs the spectrum and injects integration error, a problem we return to in section 1.8.7. The headline: the cost of the wrong ODR is not a slightly noisier signal, it is a *believable but false* signal.

**Match the ODR to the dynamics.** The recipe is always the same three steps: estimate the fastest motion the platform actually produces, turn that into a required bandwidth $f_\mathrm{max}$, then set $f_s$ comfortably above $2f_\mathrm{max}$, in practice $5$–$10\times f_\mathrm{max}$, both to place the anti-alias rolloff well clear of the band and to resolve sharp impulses. The right multiple depends entirely on the platform.

*Pedestrian and human motion.* Walking is slow but not as slow as its pace suggests. The step cadence itself is only about $1.5$–$2.5\,\mathrm{Hz}$ [199], but the accelerometer waveform is sharply non-sinusoidal, each foot strike a near-impulse, so its energy spreads into harmonics out to roughly $10$–$15\,\mathrm{Hz}$, as the measured walking spectrum in fig. 1.27 makes plain, and the impact transients inject brief bursts higher still. That is why $f_\mathrm{max}\sim 10\text{--}15\,\mathrm{Hz}$ for pedestrians and why typical PDR products run the IMU on the order of $50$–$100\,\mathrm{Hz}$: enough to clear Nyquist for the harmonics and to resolve the strike. Research-grade pedestrian rigs go higher still; our pedestrian anchor streams its IMU at $200\,\mathrm{Hz}$ [93], to keep per-step integration error small and to over-resolve the impact for zero-velocity detection. The measured accelerometer spectrum of real walking, with the step band and a candidate Nyquist line marked, is the left panel of fig. 1.27.

*Vehicles.* A car’s own trajectory dynamics are gentle, but the platform is a vibration machine: road texture, engine and driveline orders, and suspension resonances inject energy from a few hertz up into the hundreds. The trajectory you want to track may sit below $20\,\mathrm{Hz}$, yet the *hazard* you must guard against lives far above it, and that is precisely the aliasing trap: undersample and engine vibration folds down onto your motion band and masquerades as maneuvering. Automotive and robotics IMUs therefore run faster, on the order of $100$–$200\,\mathrm{Hz}$ and often more, paired with a bandwidth set to pass the vehicle dynamics while attenuating the vibration lines before Nyquist. Our automotive anchor logs its IMU at $100\,\mathrm{Hz}$ [283]. The vehicle spectrum is the right panel of fig. 1.27; note how much energy sits above the pedestrian band.

*Drones and aerial platforms.* Here vibration is the dominant hazard by a wide margin. Propellers and motors spin at hundreds of hertz, and their blade-pass tones are strong, narrowband, and sit exactly where a naive ODR will alias them straight into the attitude-control band. The standard answer is threefold: a high ODR (drone flight controllers commonly sample in the high hundreds of hertz to low kilohertz), mechanical isolation (soft-mounting the IMU to physically attenuate the vibration before it reaches the die), and aggressive, often notch, filtering tuned to the motor frequency. High ODR alone is not enough: without isolation and filtering you simply sample the vibration more faithfully.

The unifying rule for any platform not in the table: name the fastest thing that moves (the fastest *event*, not the average speed), add the vibration sources it rides on, take $f_\mathrm{max}$ as the higher of the two, and set the ODR and the anti-alias bandwidth around it.

**The cost of a high ODR.** If a high ODR were free, you would always max it out. It is not. Every doubling of the ODR roughly doubles three budgets that matter most on the wearable and embedded targets this book cares about. *Power*: the sensor’s analog front end and the host’s wake-and-read cycle both scale with rate, and on a coin-cell or phone battery the IMU is an always-on load. *Compute*: every sample is a filter update, a rotation, a step-detector evaluation. *Data volume*: a six-axis IMU logged at $200\,\mathrm{Hz}$ with two bytes per channel is $2400\,\mathrm{B/s}$, about $200\,\mathrm{MB}$ per day per device, which a fleet turns into a storage and bandwidth line item. Figure 1.26 sketches the tradeoff.

![The ODR tradeoff. Power, compute, and data volume climb with the rate, while the useful signal margin saturates once the ODR clears twice the motion band. The sweet spot is the lowest ODR that still clears Nyquist with headroom for your platform.](../img/01_odr_power.svg)

**Figure 1.26.** The ODR tradeoff. Power, compute, and data volume climb with the rate, while the useful signal margin saturates once the ODR clears twice the motion band. The sweet spot is the lowest ODR that still clears Nyquist with headroom for your platform. Source: `book/figures/01_odr_power.py`.

> **Rule of thumb**
>
> Pick the *lowest* ODR that clears Nyquist for your motion with margin, not the highest the part offers. Every doubling roughly doubles power, compute, and data volume.

Table 1.4 collects the guidance. Read it as a starting point to be confirmed against your own measured spectrum, not a substitute for measuring it. The one habit worth more than any table is to log a few minutes of representative motion at the highest ODR the part allows, compute its power spectral density (PSD), and *see* where your energy and your vibration hazards actually sit before you commit a rate.

**Table 1.4.** Output-data-rate selection guidance by platform. “Dominant motion band” is the frequency range of the signal you want; “vibration hazard” is the out-of-band energy that will alias if undersampled and underfiltered. Recommended ODR is a typical starting range, not a hard rule; confirm against a measured PSD (fig. 1.27). Pedestrian band anchored in real ULISS data [93, 199].

| Platform | Dominant motion band | Vibration hazard | Recommended ODR | Anti-alias note |
| --- | --- | --- | --- | --- |
| Pedestrian (handheld / waist) | cadence $1.5$–$2.5\,\mathrm{Hz}$, harmonics to $\sim10$–$15\,\mathrm{Hz}$ | foot-strike impact bursts, hand tremor | $50$–$100\,\mathrm{Hz}$ | filter $\sim$half ODR; resolve the strike |
| Foot-mounted (ZUPT) | same, plus sharp stance/impact edges | heel-strike shock | $100$–$200\,\mathrm{Hz}$ | higher ODR over-resolves impact for zero-velocity detection |
| Vehicle / robot | trajectory $<20\,\mathrm{Hz}$ | engine/driveline orders, road, suspension (up to $100\mathrm{s}\,\mathrm{Hz}$) | $100$–$200\,\mathrm{Hz}$+ | set bandwidth to pass dynamics, reject vibration lines before $f_N$ |
| Drone / aerial | attitude loop tens of $\mathrm{Hz}$ | propeller/motor blade-pass tones (hundreds of $\mathrm{Hz}$) | high $100\mathrm{s}\,\mathrm{Hz}$–$\mathrm{kHz}$ | high ODR + mechanical isolation + motor-tuned notch |

![Where the energy lives. Left: the accelerometer spectrum of real walking concentrates in a low motion band (cadence peak plus harmonics), with ample room below Nyquist even at a modest ODR.](../img/01_psd_walk_drive.svg)

**Figure 1.27.** Where the energy lives. Left: the accelerometer spectrum of real walking concentrates in a low motion band (cadence peak plus harmonics), with ample room below Nyquist even at a modest ODR. Right: a vehicle carries substantial energy *above* its trajectory band, from engine and road vibration, the content that aliases into your signal if the ODR and anti-alias filter are set too low. The left (walking) panel is real measured ULISS MTi-7 data [93]; the right (driving) panel is a representative synthetic vehicle spectrum with documented vibration lines, designed to illustrate band occupancy rather than measured vehicle amplitudes. Source: `book/figures/01_psd_walk_drive.py`.

**Remark 1.4 (Runnable).** The walking-vs-driving spectra ship as the fixed-seed script `book/code/01_psd_walk_drive`, which computes the accelerometer PSD from a real ULISS pedestrian segment (and a real or clearly-labeled representative vehicle segment) so you can locate your own motion band and Nyquist line before choosing an ODR.

![Aliasing in one picture. A 95 Hz vibration sampled at 100 Hz (top) is read by the sampler as a 5 Hz wave; in the spectrum (bottom) its energy folds across the Nyquist line to f_s-f=5 Hz, landing inside the pedestrian motion band and becoming impossible to...](../img/01_aliasing_demo.svg)

**Figure 1.28.** Aliasing in one picture. A $95\,\mathrm{Hz}$ vibration sampled at $100\,\mathrm{Hz}$ (top) is read by the sampler as a $5\,\mathrm{Hz}$ wave; in the spectrum (bottom) its energy folds across the Nyquist line to $f_s-f=5\,\mathrm{Hz}$, landing inside the pedestrian motion band and becoming impossible to remove afterward. Source: `book/figures/01_aliasing_demo.py`.

**Remark 1.5 (Runnable).** The fold in eq. (1.21) is made concrete by the fixed-seed script `book/code/01_aliasing_demo`, which samples a chosen high-frequency tone below Nyquist and shows the low-frequency ghost it produces in both time and frequency.

## 1.8.7 Sampling Rate, Synchronization, and Timestamping

A fusion system does not combine measurements. It combines measurements *and the times they were taken*. Get the times wrong and the best filter in the world fuses lies. Three failures recur.

*Rate.* The IMU must be sampled fast enough to catch the motion without aliasing. Pedestrian dynamics live below $\sim 10\,\mathrm{Hz}$, but you sample well above that, often $200\,\mathrm{Hz}$, both to resolve the sharp impact of a footfall and to keep the integration error per step small. Undersampling folds high-frequency vibration down into your signal band, where no filter can remove it. How to pick that rate against your platform’s motion, and why the ODR is not the same as the sensor bandwidth, is the subject of section 1.8.6.

*Clock offset and rate skew.* The IMU clock and the GNSS clock can use different oscillators. A clock offset is a difference in their time readings; rate skew is a difference in how fast they run, which makes that offset accumulate over time. Temperature changes can also change the rate mismatch. A $20\,\mathrm{ms}$ misalignment between a $200\,\mathrm{Hz}$ IMU and a $5\,\mathrm{Hz}$ GNSS fix means the filter attributes a position fix to the wrong four IMU samples. At a walking $1.4\,\mathrm{m/s}$ that is a $3\,\mathrm{cm}$ built-in error, and far worse in a vehicle. Express every sample epoch on a common clock, either by shared hardware timing or by a calibrated mapping from each sensor clock.

*Jitter and latency.* Even with a common clock, a sample’s timestamp is often the moment the host *received* it, not the moment it was *measured*, and the gap between those varies with bus load. The fix is to timestamp at the sensor (hardware timestamping, or a sync pulse) whenever the platform allows, and to measure the residual offset rather than assume it is zero. How to detect a sync error is a production skill in its own right: cross-correlate a shared motion event, such as a sharp turn seen by both gyro and GNSS course, and read the lag.

> **Practice note**
>
> Never trust two sensors’ timestamps to agree until you have measured the offset and checked how it changes over time. This is the groundwork the GNSS chapter and every fusion chapter after it silently depend on. Section 11.1 separates clock alignment from delivery latency and explains how delayed observations retain their original measurement epoch.

## References

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[154] Hak Ju Kim and Hyoung Kyoon Jung. Temperature hysteresis calibration method of MEMS accelerometer. *Sensors*, 25(19):6131, 2025. doi: [10.3390/s25196131](https://doi.org/10.3390/s25196131).

[199] Hamish G. MacDougall and Steven T. Moore. Marching to the beat of the same drummer: The spontaneous tempo of human locomotion. *Journal of Applied Physiology*, 99(3):1164–1173, 2005. doi: [10.1152/japplphysiol.00138.2005](https://doi.org/10.1152/japplphysiol.00138.2005).

[270] Giuseppe Ruzza, Luigi Guerriero, Paola Revellino, and Francesco M. Guadagno. A low-cost chamber prototype for automatic thermal analysis of MEMS IMU sensors in tilt measurements perspective. *Sensors*, 19(12):2705, 2019. doi: [10.3390/s19122705](https://doi.org/10.3390/s19122705).

[283] Harald Schäfer, Eder Santana, Andrew Haden, and Riccardo Biasini. A commute in data: The comma2k19 dataset. [arXiv:1812.05752](https://arxiv.org/abs/1812.05752), 2018.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Design and Placement Choices", Section 1.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/design-and-placement-choices/

```bibtex
@incollection{mohamed2026nvmt-1-8-design-and-placement-choices,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Design and Placement Choices}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {52--66},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/design-and-placement-choices/}
}
```

## For AI agents

- What this is: Section 1.8 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/design-and-placement-choices/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/design-and-placement-choices/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
