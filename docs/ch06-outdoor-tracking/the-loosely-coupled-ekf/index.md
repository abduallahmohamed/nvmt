# 6.2 The Loosely-Coupled EKF

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 212 to 217.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-loosely-coupled-ekf/>

> **Key Idea**
>
> The tracker is the attitude filter with more states: position, velocity and the accelerometer bias join attitude and gyroscope bias. The inertial sensors push the state forward between fixes; each satellite fix pulls the position back. Only the models are new.

The estimator this chapter needs is the one chapter 4 already built. The Kalman filter, its predict and correct recursion (eqs. (4.10) to (4.11)), the extended form that linearizes a nonlinear model, and the error-state bookkeeping that keeps a quaternion valid, are all established there and are not re-derived here. Section 4.2.4 closed with the observation that this same filter takes more states by simply carrying them; the promise was that the tracking chapter would add position and velocity to exactly this filter. This section is that addition. Everything below is the tracking-specific *increment*: the larger state, the inertial process model that drives it, and the satellite measurement model that corrects it.

**The tracking state.** The attitude filter carried the orientation error and the gyroscope bias, six numbers. An outdoor tracker carries those and adds the position, the velocity, and the accelerometer bias, for a state of fifteen degrees of freedom,

$$
\boldsymbol{x} = \big[\,\boldsymbol{p}^{\mathrm{n}};\;\; \boldsymbol{v}^{\mathrm{n}};\;\; \boldsymbol{q};\;\; \boldsymbol{b}_g;\;\; \boldsymbol{b}_a\,\big], \tag{6.1}
$$

the position and velocity resolved in a local navigation frame (section 1.2; the choice of *which* local frame is the subject of section 6.4), the attitude $\boldsymbol{q}$ carried exactly as in chapter 4, and the two inertial biases the calibration and conditioning chapters spent so long characterizing. Following the multiplicative form of eq. (4.12), the filter does not estimate this state directly. It keeps a nominal state that it propagates through the true nonlinear dynamics, and lets the Kalman filter estimate a fifteen-element *error* about it (the three-component attitude error replaces the four-component quaternion, so the error carries one fewer component than the nominal state, which has sixteen numbers for the same fifteen degrees of freedom),

$$
\delta\boldsymbol{x} = \big[\,\delta\boldsymbol{p};\;\; \delta\boldsymbol{v};\;\; \delta\boldsymbol{\theta};\;\; \delta\boldsymbol{b}_g;\;\; \delta\boldsymbol{b}_a\,\big] \in \mathbb{R}^{15}, \tag{6.2}
$$

with the attitude error $\delta\boldsymbol{\theta}$ the same body-frame rotation-vector correction eq. (4.12) used, reset into the nominal quaternion after each update. This is the *error-state* or indirect EKF, and it is the production standard for inertial navigation [80, 110] for the same reason it was standard for attitude: the error is small, its dynamics are nearly linear even when the state is not, and the position and velocity errors compose additively while the attitude error composes multiplicatively, each in the way that keeps its covariance well-behaved. This fifteen-state filter is the chapter’s baseline tracker. A barometer can add a sixteenth state for the vertical channel (section 6.8); it is optional, and every result outside that section is the fifteen-state baseline.

**The process model.** Between satellite fixes the filter runs on the inertial sensors alone. The nominal position, velocity, and attitude evolve by the strapdown equations, which simply say that velocity is the integral of specific force rotated into the navigation frame and corrected for gravity, and position is the integral of velocity,

$$
\begin{gathered} \dot{\boldsymbol{p}}^{\mathrm{n}} = \boldsymbol{v}^{\mathrm{n}}, \\ \dot{\boldsymbol{v}}^{\mathrm{n}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\boldsymbol{q})\big(\tilde{\boldsymbol{f}} - \boldsymbol{b}_a\big) + \boldsymbol{g}^{\mathrm{n}}, \\ \dot{\boldsymbol{q}} = \tfrac{1}{2}\,\boldsymbol{q}\otimes\big(0,\; \tilde{\boldsymbol{\omega}} - \boldsymbol{b}_g\big), \end{gathered} \tag{6.3}
$$

with the biases modeled as random walks as in chapter 4. The attitude kinematics here are exactly eq. (4.3); the new content is the top two equations, which turn the accelerometer into motion. Note what the accelerometer measures: specific force (eq. (1.2)), which is acceleration minus gravity, so recovering acceleration means first rotating the measurement into the navigation frame with the current attitude and then adding gravity back. This is why a tracker cannot be built without an attitude estimate underneath it: a one-degree attitude error tips the gravity vector by one degree, leaking a fraction of a $g$ into the horizontal acceleration, which double-integrates into a position error that grows as time squared for a tilt error held constant over the interval. A tilt that is itself drifting at the gyroscope’s bias rate grows the position error cubically instead, and section 1.5 derives both laws. The attitude filter of chapter 4 is not a separate subsystem; it is load-bearing structure directly under the position track.

At the basic level this chapter works at, the process model neglects the Earth’s rotation and the transport rate that a long-range mechanization would carry. That approximation is part of the local-frame choice analyzed in section 6.4. The full strapdown mechanization that keeps those terms extends eq. (6.3) with the Earth-rotation and transport-rate corrections and a position-dependent gravity model; this book stops at the local-frame form above and [110] carries the complete mechanization. The error-state transition matrix $\boldsymbol{F}$ and the process-noise covariance $\boldsymbol{Q}$ follow from linearizing eq. (6.3) about the nominal state in the standard way [80, 110]: the attitude-error block is the $\delta\boldsymbol{\theta}$ dynamics chapter 4 already derived, the velocity-error block couples to the attitude error through the rotated specific force $-\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}[\tilde{\boldsymbol{f}} - \boldsymbol{b}_a]_{\times}\delta\boldsymbol{\theta}$ and to the accelerometer-bias error through $-\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\delta\boldsymbol{b}_a$, and the position-error block is just $\dot{\delta\boldsymbol{p}} = \delta\boldsymbol{v}$. The entries of $\boldsymbol{Q}$ are seeded from the same Allan analysis of section 1.7.2 and budget table 1.2 that fed the attitude filter, with one honest adjustment. The accelerometer process noise is set well above the sensor’s own random walk, by more than an order of magnitude, and that is not a fudge; it is the purpose of process noise, which models the error in the *motion model*, not just the noise in the sensor. Between fixes the model neglects real dynamics, the attitude error leaking into velocity, the Earth-rotation and transport terms dropped above, higher-order integration error, and $\boldsymbol{Q}$ has to cover all of it. Set it too low and the filter grows over-confident, and as section 6.6 shows, an over-confident filter can reject the very fixes that would correct it. The gyroscope channel stays close to its Allan budget; the accelerometer channel is deliberately larger. The noise budget of chapter 1 still seeds the filter, a starting point the motion model’s own error then widens.

**The measurement model.** When a satellite fix arrives, it measures the position of the antenna. In the loosely-coupled architecture the fix is already a position and velocity solution, so the measurement model is nearly linear: the reported position equals the filter’s position plus the offset from the inertial sensor to the antenna, the *lever arm*, rotated into the navigation frame,

$$
\boldsymbol{z} = \boldsymbol{p}^{\mathrm{n}}_{\text{GPS}} = \boldsymbol{p}^{\mathrm{n}} + \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\boldsymbol{q})\,\boldsymbol{l}^{\mathrm{b}} + \boldsymbol{n}_{\text{GPS}}, \tag{6.4}
$$

where $\boldsymbol{l}^{\mathrm{b}}$ is the fixed lever arm from the inertial sensor to the antenna phase center and $\boldsymbol{n}_{\text{GPS}}$ is the fix noise. The lever arm matters more than it looks: on a vehicle it can be a meter or more, and because it is rotated by the current attitude, a moving platform that turns sweeps the antenna around the inertial sensor, so ignoring the lever arm injects a heading-dependent position error of exactly its length. The measurement Jacobian $\boldsymbol{H}$ therefore picks off the position error and, through the rotated lever arm, a small coupling to the attitude error; for a co-located sensor and antenna it reduces to selecting $\delta\boldsymbol{p}$. If the receiver’s velocity solution is fused as well, the same lever arm adds a rotational term $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\big([\tilde{\boldsymbol{\omega}} - \boldsymbol{b}_g]_{\times}\,\boldsymbol{l}^{\mathrm{b}}\big)$ to the velocity measurement, the speed the antenna picks up relative to the sensor as the platform rotates; the shipped tracker assumes a co-located antenna and drops this term, exact when the lever arm is small. The measurement covariance $\boldsymbol{R}$ is not a fixed guess either. A modern receiver reports a per-fix accuracy estimate, and the error statistics of section 5.7 say how far to trust it and, importantly, that the true error distribution is not Gaussian, a point that returns when we model $\boldsymbol{R}$ honestly (section 6.7), judge the track (section 6.6), and bound it (section 6.10). The conditioning modules are also designed to hand the filter more than a clean signal: a per-fix GNSS quality flag (section 5.8) that inflates $\boldsymbol{R}$ or skips a flagged epoch outright, and an IMU health flag (section 3.7) that makes the filter coast on prediction until the inertial stream recovers. Consuming those flags, rather than blindly trusting every sample, is what chapters 3 and 5 built them for. The real pedestrian run in this chapter reads neither flag: it takes $\boldsymbol{R}$ from the receiver’s own reported accuracy and keeps only three-dimensional fixes. Given the state, the models, and $\boldsymbol{Q}$ and $\boldsymbol{R}$, the predict and correct recursion is eqs. (4.10) to (4.11) unchanged. We do not re-derive the Kalman filter; we feed it a larger state. What does change is the cadence: on a real segment the prediction runs many times between one fix and the next, so the two steps of the recursion are not two halves of a cycle but a dense stream punctuated by a sparse one (fig. 6.2). Almost everything this chapter worries about lives in the gaps.

![Timeline of the tracker on a real segment: many high-rate inertial prediction steps between each sparse satellite correction, with the fifteen-degree-of-freedom state annotated](../img/06_predict_update_timing.svg)

**Figure 6.2.** Predicting fast, correcting slow. On a real outdoor segment the inertial prediction runs many times between each satellite correction; the fix, when it arrives, arrests the inertial drift that has accumulated since the last one. The fifteen-degree-of-freedom state (eq. (6.1)) is annotated. Source: `book/figures/06_predict_update_timing.py`.

> **Code Pointer: The loosely-coupled tracker in `nvmt`**
>
> The tracker is the attitude filter of chapter 4 with the state of eq. (6.1) and the models eqs. (6.3) and (6.4), an extension rather than a new filter. It consumes the conditioned inertial and satellite streams from chapters 3 and 5 and reports the track plus its covariance. Fixed seed, tested against the synthetic ground truth of the simulation engine, and benchmarked on real data in section 6.11.

## 6.2.1 What the Fix Can and Cannot See

> **Key Idea**
>
> A position fix sees only position. Every other state is learned through how it bends the track, so what the filter can learn depends on the motion: at rest or in a straight line, tilt and bias blur together; turns pull them apart.

The satellite fix measures position and nothing else. Every other state in eq. (6.1) is learned only through the couplings of eq. (6.3), so a state is observable, in the sense section 1.5 gave the word, only if some motion makes its effect on the position track different from every other state’s. The accelerometer bias is the sharpest case. The filter never measures acceleration, so how does it learn one? Only through velocity: a wrong bias makes the predicted velocity drift away from what successive fixes imply, and the filter reads the bias out of that drift. The trouble is that the bias is not the only thing that makes velocity drift. Written out, the velocity-error block above is

$$
\dot{\delta\boldsymbol{v}} = -\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\Big([\tilde{\boldsymbol{f}} - \boldsymbol{b}_a]_{\times}\,\delta\boldsymbol{\theta} + \delta\boldsymbol{b}_a\Big), \tag{6.5}
$$

and the fixes see only the bracket, the attitude error seen through the specific force plus the bias error. What the filter can pull apart depends on how that bracket changes over time, which is to say on the motion.

At rest the specific force is gravity alone, one $g$ pointing up. Crossed with that vertical specific force, the attitude error keeps only its two tilt angles, and each one becomes a horizontal velocity drift of $g$ times the angle, exactly what a horizontal bias of the same size produces: one milliradian of tilt and one milli-$g$ of bias push velocity identically (section 1.5). So each horizontal component of the accelerometer bias is seen only in sum with one tilt angle, and which share of a correction goes to which is decided by the filter’s prior, not by the data [346]. The component of the bias along gravity has no tilt partner, drives the vertical velocity alone, and is observed whenever height is. The gyroscope bias about the two horizontal axes is observed too, through the attitude drift it causes: a tilt that keeps growing turns the paired velocity error from a ramp into a curve, and the fixes can see that change of shape. Heading, and with it the gyroscope bias about the vertical, drops out of the bracket altogether. This model has dropped the Earth’s rotation, so for it a still device carries no heading signal; a real one carries a weak signal through the horizontal Earth rate, below a consumer gyroscope’s own bias (eq. (12.3)). The position fixes cannot see the vertical gyroscope bias at rest, but a device that knows it is still reads that bias directly from its gyroscope (section 2.3.3); this filter carries no such stillness constraint. Moving in a straight line at constant velocity changes none of this, because neither the specific force nor the attitude changes: speed is not excitation. Even a steady acceleration without rotation changes only *which* combinations are visible, not how many [261].

A turn is what separates them. The body rotates, and the bias rotates with it, while the tilt error, fixed in the navigation frame, does not. After a quarter turn the horizontal bias component that was paired with one tilt angle is paired with the other, and the two pairings together pin down both. This is the in-filter version of the rest-across-orientations rung of the calibration ladder in section 2.3.3: there the device was set down in several attitudes, here the motion does the re-orienting. The horizontal acceleration of a turn, or of a change of speed, also brings heading into the bracket, perpendicular to that acceleration, so heading becomes observable and the vertical gyroscope bias with it; heading is observed only under horizontal acceleration [111]. Sustained maneuvering makes every error in eq. (6.2) observable [131]. Those analyses were done for aircraft; what carries over to a pedestrian is the mechanism, and table 6.1 applies it motion class by motion class. The same shape, a state that converges under an exciting trajectory and wanders under a benign one, is drawn for an augmented state in fig. 10.6, and section 10.5.1 states the general rule.

**Table 6.1.** What position fixes can observe in the fifteen-state tracker, by motion class. First-order analysis of eq. (6.5) for a level platform with a co-located antenna, three-dimensional position fixes, and the Earth’s rotation neglected, as in eq. (6.3). “Paired” means seen only in sum with the entry it is paired with, the split set by the prior. The last row needs the speed to *change*; a steady straight acceleration held throughout only swaps which combinations are paired, and then even the vertical bias pairs with the pitch-like tilt.

| Motion | Tilt | Horizontal accelerometer bias | Vertical accelerometer bias | Heading |
| --- | --- | --- | --- | --- |
| At rest | paired with the bias | paired with the tilt | observable | not by this model |
| Straight, constant speed | paired with the bias | paired with the tilt | observable | not by this model |
| Turning, constant speed | observable | observable | observable | observable |
| A change of speed, straight (e.g. starting from rest) | pitch observable, roll paired | along-track observable, cross-track paired | observable | observable |

Three practical rules follow. Do not expect the filter to learn the horizontal accelerometer bias on a still or straight trajectory. Seed it instead from the calibration of chapter 2 with an honest prior, because on such a trajectory the prior is what decides the split, and the bias random walk in $\boldsymbol{Q}$ re-widens that prior on every straight stretch between turns. And never read a converged-looking bias from a benign segment as a calibration result: its covariance shrinks only to a floor set by the two priors, a band that shrinks on information belonging partly to another state, the trap section 10.5 works through for the lever arm. A zero-velocity update does not rescue it either, since pinning velocity at rest is the same information the fixes already give at rest.

## References

[80] Jay A. Farrell. *Aided Navigation: GPS with High Rate Sensors*. McGraw-Hill, New York, 2008. ISBN 978-0-07-149329-1.

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[131] S. Hong, M. H. Lee, H.-H. Chun, S.-H. Kwon, and J. L. Speyer. Observability of error states in GPS/INS integration. *IEEE Transactions on Vehicular Technology*, 54(2):731–743, 2005. doi: [10.1109/TVT.2004.841540](https://doi.org/10.1109/TVT.2004.841540).

[261] I. Rhee, M. F. Abdel-Hafez, and J. L. Speyer. Observability of an integrated GPS/INS during maneuvers. *IEEE Transactions on Aerospace and Electronic Systems*, 40(2):526–535, 2004. doi: [10.1109/TAES.2004.1310002](https://doi.org/10.1109/TAES.2004.1310002).

[346] Yuanxin Wu, Hongliang Zhang, Meiping Wu, Xiaoping Hu, and Dewen Hu. Observability of strapdown INS alignment: A global perspective. *IEEE Transactions on Aerospace and Electronic Systems*, 48(1):78–102, 2012. doi: [10.1109/TAES.2012.6129622](https://doi.org/10.1109/TAES.2012.6129622).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Loosely-Coupled EKF", Section 6.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-loosely-coupled-ekf/

```bibtex
@incollection{mohamed2026nvmt-6-2-the-loosely-coupled-ekf,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Loosely-Coupled EKF}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {212--217},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-loosely-coupled-ekf/}
}
```

## For AI agents

- What this is: Section 6.2 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-loosely-coupled-ekf/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-loosely-coupled-ekf/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
