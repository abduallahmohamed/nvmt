# 2.2 Magnetometer Online Calibration

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed pages 76 to 92.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/magnetometer-online-calibration/>

> **Key Idea**
>
> Online magnetometer calibration chases the drifting hard-iron offset, leaves soft-iron at its factory value, and refuses to learn from passing disturbances. Every method drives corrected samples onto a sphere of known or fitted radius; they differ in cost and in blind spots.

The magnetometer is where online calibration matters most and where the tools are clearest, so it goes first and in full. We start from the offline sphere fit you already know, show why it fails in the field, then build the online story on top of it: the model, what to fix once and what to track forever, how to tell a real bias from a passing disturbance, the algorithms that do the tracking, and how to know whether any of it worked.

## 2.2.1 Recap: The Offline Sphere Fit

Recall the offline method from section 1.6.5. The measurement model (eq. (1.14)) says the raw reading is the Earth field warped by a soft-iron matrix $\boldsymbol{A}_\mathrm{soft}$, shifted by a hard-iron offset $\boldsymbol{b}_\mathrm{hard}$, plus a time-varying environmental term $\boldsymbol{d}(t)$ and sensor noise. Together the two calibratable terms map the true field sphere onto an ellipsoid: hard-iron slides its center off the origin, soft-iron tilts and stretches it (section 1.6.4). So you rotate the device through every orientation you can reach, fit a general quadric to the sample cloud, and read the distortion straight off its geometry (fig. 1.20). The correction (eq. (1.18)) inverts both terms and lands every sample back on a sphere of radius $F = \lVert\boldsymbol{m}_\mathrm{E}\rVert$, the local field strength.

That method rests on one assumption, and it is the assumption the field breaks. You had to rotate the device freely, through a full sphere of orientations, and you had to do it away from clutter so that the only distortions present were the ones rigidly attached to the device. Take either away and the fit either fails or, worse, succeeds at fitting the wrong thing.

## 2.2.2 The Field Problem: You Cannot Ask the World to Rotate in Place

> **Key Idea**
>
> In the field the device turns only the way its job demands, so it rarely covers a full sphere, and its surroundings add fields that are not part of the sensor. A fit on thin coverage looks confident and is wrong.

The figure-eight is a laboratory move. In the field the platform rotates the way its job demands, not the way calibration wants. A wrist rolls through a narrow band of orientations as the arm swings. A car yaws freely but almost never pitches or rolls more than a few degrees, so its magnetometer sees a thin horizontal ring of the sphere and nothing above or below it. An aircraft banks, but a fixed-wing platform still spends most of its life near level. The motion you actually get is partial, biased toward one or two axes, and spread out over minutes rather than delivered in a tidy ten-second sweep.

Partial coverage is not a minor inconvenience. Fitting an ellipsoid needs samples spread across its whole surface to pin down nine parameters. Feed the fit a thin ring and the problem is under-determined along the directions you never visited. The solver does not refuse. It returns an ellipsoid, often with a small residual, because a low-dimensional slice of samples can be fit tightly by many different ellipsoids. The one it picks is confident and wrong, and it will be wrong precisely along the axes your platform rarely turns through, which are the axes you most need it to get right.

> **Warning: The confident, wrong fit**
>
> A fit on partial rotation does not fail loudly. It returns a clean ellipsoid with a small residual: the residual of the one it chose, not the spread of the family it could not rule out. Never read that residual as proof of coverage. Check the coverage itself, and treat any axis the platform rarely turns through as unobserved until proven otherwise.

The second failure is contamination. The bench was chosen to be clean. The field is not. The platform carries its own motors, speakers, current-carrying traces, and steel, and it drives them through ferrous structure in the world: rebar in a floor, a steel doorframe, a passing vehicle. All of that lands in the $\boldsymbol{d}(t)$ term, which is not part of the calibration and must not be fit as if it were. An offline fit assumes $\boldsymbol{d}(t)$ is absent. Online, it never is. These two problems, partial coverage and live contamination, are the entire reason online calibration exists and the two things every method below has to survive.

## 2.2.3 The Measurement Model: Soft-Iron, Hard-Iron, and Bias

Everything online calibration does is bookkeeping on the same model. It is chapter 1’s eq. (1.14), restated here with the online reading in mind:

$$
\tilde{\boldsymbol{m}} = \boldsymbol{A}_\mathrm{soft}\,\boldsymbol{m}_\mathrm{E} + \boldsymbol{b}_\mathrm{hard} + \boldsymbol{d}(t) + \boldsymbol{n}_m . \tag{2.1}
$$

Read left to right, the sample is the true field $\boldsymbol{m}_\mathrm{E}$ passed through a fixed multiplicative distortion $\boldsymbol{A}_\mathrm{soft}$, shifted by an additive offset $\boldsymbol{b}_\mathrm{hard}$, then corrupted by a time-varying environmental field $\boldsymbol{d}(t)$ and white noise $\boldsymbol{n}_m$. Calibration inverts the first two terms and only the first two. It solves for $\boldsymbol{A}_\mathrm{soft}$ and $\boldsymbol{b}_\mathrm{hard}$ so that (eq. (1.18)) recovers $\hat{\boldsymbol{m}}_\mathrm{E}$. The disturbance $\boldsymbol{d}(t)$ is not solvable, because it is not a fixed property of the device. The whole art of online calibration is estimating the two terms that are fixed in the body frame while refusing to absorb the one that is not.

> **Definition: The three magnetic error terms, read for online calibration**
>
> From section 1.6.4: **hard-iron** $\boldsymbol{b}_\mathrm{hard}$ (additive, body-fixed) *drifts* in the field, so online calibration tracks it. **Soft-iron** $\boldsymbol{A}_\mathrm{soft}$ (multiplicative, body-fixed) is stable, so it is fixed once at the station. The **transient disturbance** $\boldsymbol{d}(t)$ (environmental, time-varying) is not attached to the device, so it is detected and rejected, never calibrated.

The distinction that matters for the rest of the chapter is between the first two terms and the third. The first two are body-fixed: rotate the device and they rotate with it, so they leave a signature that is consistent across orientations and can be pinned down. The third is not attached to anything, so it comes and goes as the device moves through the world, and any attempt to fit it produces a calibration that is wrong the moment the device leaves the spot where it was fit.

## 2.2.4 Station Calibration: Fixing Soft-Iron Once, Offline

Soft-iron is the stable term, so a well-run production line fixes it once, at a station, with equipment the field cannot offer. The tool is a set of Helmholtz coils: two or three orthogonal coil pairs that generate a known, uniform magnetic field vector in a working volume large enough to hold the device. That is the key word, vector. The figure-eight sphere fit of section 1.6.5 only ever knew the field’s *magnitude* $F$; it recovered the ellipsoid from the constraint that every corrected sample has length $F$. A coil gives you the full field *direction* as well, and you can rotate the device on a fixture to known orientations inside it. With the reference vector known in both magnitude and direction, the soft-iron matrix becomes directly observable: you compare the warped reading against the field you know you applied and solve for the distortion that maps one to the other, without needing to reconstruct the sphere from magnitude alone.

That is exactly what the field cannot give you. Outside the coil you almost never know Earth’s field direction at your location and instant well enough to use it as a reference, only its magnitude from a model. So the term that is cleanest to measure at the station, soft-iron, is the awkward one to touch in the field, and the term that drifts in the field, hard-iron, is a plain additive offset that the magnitude constraint alone can pin down. The division of labor writes itself.

> **Field Note: Most products only ever touch hard-iron online**
>
> A shipped device inherits its soft-iron matrix from a one-time station calibration (or, on lower-cost parts, the vendor’s factory trim) and never re-estimates it: the rigid assembly does not change. Online it tracks the hard-iron offset only. Field estimation of the full soft-iron is possible, covered below, but rare. Fix soft-iron once, chase hard-iron forever.

## 2.2.5 Online Calibration: Tracking the Hard-Iron Bias That Drifts

Online, the target is the hard-iron offset. It is the term that changes after the device ships: a re-mount next to new steel, a magnetized screw driven in during assembly, a case swap, the slow temperature drift of section 1.6.4 that moves the offset as the die warms. It is also the friendliest term to estimate from partial motion, because a pure additive offset shifts the sphere’s center without changing its shape, and the center can be found from a modest spread of orientations where the full ellipsoid could not. An online tracker started from a zero seed comes within $1\,\mu\mathrm{T}$ of the true offset in under ten seconds and stays there, correcting a magnitude that wandered by tens of percent onto a flat one (fig. 2.1).

Two operating modes follow, and the choice between them is one of the first design decisions in a magnetometer pipeline.

*Joint mode* estimates soft-iron and hard-iron together, online, from field motion. It assumes nothing from the factory and adapts the full ellipsoid as the device runs. It is the more general option and the right one when there is no station step, or when the soft-iron environment genuinely changes in service, for example a device that is regularly re-mounted into different metal enclosures. The cost is that it needs richer rotation to stay well-determined, exactly the coverage the field is reluctant to supply, and it has more parameters to get wrong.

*Hard-iron-only mode* trusts the station’s soft-iron matrix and tracks the additive offset alone. It is cheaper, better-conditioned on thin motion, and far more common. You freeze $\boldsymbol{A}_\mathrm{soft}$ at its factory value and let the online estimator move only $\boldsymbol{b}_\mathrm{hard}$. Most wearable and automotive pipelines live here. The two modes share the same objective, differing only in how many unknowns they let move, which is the subject of the next two subsections.

![Online hard-iron calibration converging on a real rotation trial. Real BROAD [172] fast-rotation data with a controlled injected hard-iron offset (15, -10, 8) muT, since the clean sensor’s native 0.14 muT is too small to watch converge.](../img/02_online_convergence.svg)

**Figure 2.1.** Online hard-iron calibration converging on a real rotation trial. Real BROAD [172] fast-rotation data with a controlled injected hard-iron offset $(15,\,-10,\,8)\,\mu\mathrm{T}$, since the clean sensor’s native $0.14\,\mu\mathrm{T}$ is too small to watch converge. (a) From a zero seed the three bias components first come within $1\,\mu\mathrm{T}$ of the injected target at $5.39\,\mathrm{s}$ and stay within it after about $8\,\mathrm{s}$. (b) With the bias removed, the corrected magnitude is flat at the fitted radius $44.2\,\mu\mathrm{T}$, about $5.6\,\mu\mathrm{T}$ below the WMM Berlin reference: a building distorts the field inside it, so a self-consistent indoor calibration need not match the outdoor model. Source: `book/figures/02_online_convergence.py`.

## 2.2.6 Calibratable Bias vs. Transient Disturbance

> **Key Idea**
>
> A hard-iron bias rides with the device and stays constant in its own axes; a disturbance is fixed in the world. Magnitude and inclination checks tell them apart, so once the estimate has settled, gate every sample before learning from it.

This is the distinction the chapter has to nail, because getting it wrong is the single most common way an online magnetometer calibrator destroys itself. Both a hard-iron bias and a transient disturbance add a field the sensor was not supposed to see. The difference is not in the reading at any one instant. It is in how the added field behaves as the device moves.

A hard-iron bias is body-fixed. It is glued to the device, so when the device rotates the bias rotates with it, and it stays the same constant vector in the sensor’s own axes. That is exactly the signature the calibration is built to catch: a fixed offset in the body frame, consistent across every orientation, which slides the sphere’s center by the same amount no matter how you turn. It is real, it is yours, and you should absorb it.

A transient disturbance is not attached to the device. A passing motor, a steel doorframe, a magnet sitting on a nearby desk: these are fixed in the *world*, not in the body. As the device moves through space the disturbance it sees changes with position, and even when the device only rotates, an external source does not rotate with it, so the added field does not hold a constant value in the body frame. It breaks the two invariants a clean field obeys. The magnitude no longer holds at $F$, and the inclination angle between the field and gravity no longer holds at its local value. A body-fixed bias preserves both invariants after correction; a transient breaks them. That is the tell.

The failure mode is absorbing the second as if it were the first. Fold a passing disturbance into $\boldsymbol{b}_\mathrm{hard}$ and the calibration is now tuned to something that is already gone. This is why online calibration is never just a fit. It is a fit *plus* a gate that decides which samples are clean enough to learn from, using the same magnitude and inclination checks. Both flavors show up directly on real data (fig. 2.2), and the case study (section 2.5) works them through end to end: a magnet rigidly attached to the device, which the calibrator correctly absorbs as a hard-iron offset, and a magnet fixed in the environment, whose disturbed samples it must detect and reject. They also show that the gate needs a settled estimate, because it tests each sample against that estimate.

> **Warning: A transient absorbed is a bias corrupted**
>
> Absorb a passing motor or a steel doorframe into $\boldsymbol{b}_\mathrm{hard}$ and a transient becomes a permanent error: every clean reading afterward is pushed off by the disturbance you should have ignored. Once the estimate has settled, gate before you learn. From then on, a sample that fails the magnitude or inclination check is evidence about the environment, not the sensor, and must never move the calibration.

![A body-fixed bias is calibratable; a transient disturbance must be rejected. The same gated online calibrator on two real BROAD disturbance trials.](../img/02_bias_vs_transient.svg)

**Figure 2.2.** A body-fixed bias is calibratable; a transient disturbance must be rejected. The same gated online calibrator on two real BROAD disturbance trials. Left: a magnet rigidly attached to the sensor adds a constant body-fixed hard-iron offset, which the calibrator absorbs. Right: a magnet fixed in the environment adds a position-dependent transient that no single bias can remove, so the gate rejects the samples it disturbs. The top row plots the gate’s decision variable, the signed field-norm residual $\lVert\tilde{\boldsymbol{m}} - \hat{\boldsymbol{b}}_\mathrm{hard}\rVert - \hat{F}$ at each sample: the gate keeps a sample when the residual is within $5\,\mu\mathrm{T}$ of zero (gray band) and rejects it otherwise (crosses). The shaded window at the start is the seed phase, where the gate is held off until the estimate settles: $10.5\,\mathrm{s}$ on the left, $21.0\,\mathrm{s}$ on the right. After it, the gate rejects $3.5\%$ of samples on the left, all just outside the band, and $3.2\%$ on the right, most of them in the last few seconds, where the residual passes $30\,\mu\mathrm{T}$. The bottom row checks the recovered inclination against the WMM Berlin dip of $68^\circ$. Note the long tail there too: the transient’s median dip still looks reasonable, but rare excursions go below $-57^\circ$, exactly why a bare mean misleads. Source: `book/figures/02_bias_vs_transient.py`.

## 2.2.7 Calibration as an Optimization Problem

> **Key Idea**
>
> Calibration chooses the parameters that put every corrected sample on the sphere of the local field strength. If that strength is unknown, the overall scale cannot be pinned: you can center and reshape the sphere, but not certify its size.

Every method in the zoo below solves the same problem: choose the calibration parameters that make the corrected samples as consistent as the physics demands. The physics is the invariant from section 1.6.2: a clean field has constant magnitude $F$ under any rotation. So the natural objective is to drive every corrected sample onto the sphere of radius $F$. Writing the corrected sample from eq. (1.18), the inverse of the online model eq. (2.1) with $\boldsymbol{d}(t)$ and $\boldsymbol{n}_m$ set aside, as $\hat{\boldsymbol{m}}_{\mathrm{E},i} = \boldsymbol{A}_\mathrm{soft}^{-1}(\tilde{\boldsymbol{m}}_i - \boldsymbol{b}_\mathrm{hard})$, the calibration minimizes the residual of that constraint over a set of samples $\{\tilde{\boldsymbol{m}}_i\}$:

$$
\mathcal{L}(\boldsymbol{A}_\mathrm{soft}, \boldsymbol{b}_\mathrm{hard}) = \sum_i \Big( \big\lVert \boldsymbol{A}_\mathrm{soft}^{-1} (\tilde{\boldsymbol{m}}_i - \boldsymbol{b}_\mathrm{hard}) \big\rVert - F \Big)^2 . \tag{2.2}
$$

Each term is the squared distance between a corrected sample’s length and the field strength it should have. When every corrected sample lies on the sphere the objective is zero, and the calibration that achieves it is the one you want. The reference $F$ can come from a geomagnetic model when you know your location, or, when you do not, from the samples themselves as the fitted sphere’s own radius. That distinction is the subject of section 2.2.11.

One assumption hides in eq. (2.2): that you know $F$. Often you do not. Without a geo-reference, inside a local magnetic anomaly, or on a part whose scale factor is itself uncalibrated, the field strength the corrected samples should match is unknown a priori. Then $F$ becomes a free parameter, estimated jointly with the bias and shape, and that is not free. The constant-magnitude constraint is blind to overall scale: if $(\boldsymbol{A}_\mathrm{soft}, \boldsymbol{b}_\mathrm{hard}, F)$ fits the samples, so does $(c\,\boldsymbol{A}_\mathrm{soft}, \boldsymbol{b}_\mathrm{hard}, F/c)$ for any $c>0$, because the correction scales the sample by $\boldsymbol{A}_\mathrm{soft}^{-1}$, so inflating $\boldsymbol{A}_\mathrm{soft}$ by $c$ shrinks every corrected sample by $1/c$ and the target radius must shrink to match, leaving the constraint satisfied identically. The only observable combination is the product $\boldsymbol{A}_\mathrm{soft}^{-1}/F$. A fit with $F$ unknown therefore recovers the sphere’s center and the ellipsoid’s shape only up to that gauge, an unknown overall scale that self-consistency alone cannot pin down. The costs follow: one more parameter, worse conditioning, and a fit that can settle onto the wrong radius when partial rotation already under-constrains it. You can still remove distortion and center the sphere. You just cannot certify its absolute size, which is exactly the absolute-versus-self-consistent split section 2.2.11 draws.

The two operating modes are just two choices of which unknowns in eq. (2.2) are free. Joint mode lets both $\boldsymbol{A}_\mathrm{soft}$ and $\boldsymbol{b}_\mathrm{hard}$ move. Hard-iron-only mode freezes $\boldsymbol{A}_\mathrm{soft}$ at its station value and minimizes over $\boldsymbol{b}_\mathrm{hard}$ alone, which turns a nine-parameter ellipsoid fit into a three-parameter search for a sphere’s center. The objective is the same. What changes from one algorithm to the next is how they minimize it: whether in closed form or by iteration, over a stored batch or one sample at a time, and how they keep a disturbed sample from ever entering the sum.

## 2.2.8 The Algorithm Zoo: Least Squares to Kalman-Style Bias Tracking

> **Key Idea**
>
> Six methods need no orientation: five read the field magnitude, one reads how the field moves against a gyroscope. Two more use the field direction, so they need an attitude estimate, and in return they see alignment and heading errors.

The literature on magnetometer calibration is large, but the methods sort into two classes by the information they use. Six are *attitude-independent*, needing no orientation estimate to run: the first five minimize eq. (2.2) from the field magnitude, and the sixth reads the field’s derivative against a gyroscope, the bridge to section 2.4. The last two are *orientation-needing*: they use the field direction, so they require an attitude estimate, and in return they recover the alignment and heading errors the magnitude methods cannot see. A couple of equations for each of the first six shows the actual form, not just the name. Throughout, abbreviate the hard-iron offset $\boldsymbol{b}_\mathrm{hard}$ as $\boldsymbol{b}$, and take the hard-iron-only mode for concreteness; the joint soft-plus-hard case follows the same recipe with more parameters.

**Linear least squares (closed-form fit).** Expand the sphere constraint $\lVert\tilde{\boldsymbol{m}}_i - \boldsymbol{b}\rVert^2 = r^2$ into a form that is linear in the unknowns,

$$
\lVert\tilde{\boldsymbol{m}}_i\rVert^2 = 2\,\tilde{\boldsymbol{m}}_i^{\!\top}\boldsymbol{b} + \rho, \qquad \rho = r^2 - \lVert\boldsymbol{b}\rVert^2,
$$

and stack every sample into one system solved in a single factorization,

$$
\begin{gathered} \hat{\boldsymbol{\theta}} = \Big(\textstyle\sum_i \boldsymbol{u}_i\boldsymbol{u}_i^{\!\top}\Big)^{-1}\sum_i \boldsymbol{u}_i\,y_i, \\ \boldsymbol{u}_i = \begin{bmatrix} 2\,\tilde{\boldsymbol{m}}_i \\ 1 \end{bmatrix},\quad y_i = \lVert\tilde{\boldsymbol{m}}_i\rVert^2, \end{gathered}
$$

with $\boldsymbol{\theta} = (\boldsymbol{b}^{\!\top},\ \rho)^{\!\top}$; the bias reads straight off $\hat{\boldsymbol{\theta}}$ and the radius from $r = \sqrt{\rho + \lVert\boldsymbol{b}\rVert^2}$. The full ellipsoid (soft-iron) case applies the same trick to the ten quadric monomials of $\tilde{\boldsymbol{m}}_i$ [217, 326], and an attitude-independent bias-only variant is [8]. Fast and non-iterative, but it minimizes an algebraic residual rather than the true geometric distance, so it is slightly biased under noise. *Reach for it* for a fast answer, or a seed for a better method.

**Gradient descent and iterative refinement.** Minimize the geometric objective eq. (2.2) directly. With $r_i = \lVert\tilde{\boldsymbol{m}}_i - \boldsymbol{b}\rVert$ its gradient is

$$
\nabla_{\boldsymbol{b}}\mathcal{L} = -2\sum_i\Big(1 - \frac{F}{r_i}\Big)\big(\tilde{\boldsymbol{m}}_i - \boldsymbol{b}\big),
$$

and the estimate steps downhill from the closed-form seed,

$$
\boldsymbol{b}^{(k+1)} = \boldsymbol{b}^{(k)} - \eta\,\nabla_{\boldsymbol{b}}\mathcal{L}\big(\boldsymbol{b}^{(k)}\big),
$$

with step size $\eta$ [69, 326]. Iterating removes the algebraic bias and handles the full soft-plus-hard problem, at the cost of several passes and a decent seed. *Reach for it* when accuracy beats a single-shot solve.

**Batch.** Batch calibration restricts the sums to a sliding window $\mathcal{W}$ of recent samples and re-solves periodically,

$$
\hat{\boldsymbol{\theta}}_{\mathcal{W}} = \Big(\textstyle\sum_{i\in\mathcal{W}} \boldsymbol{u}_i\boldsymbol{u}_i^{\!\top}\Big)^{-1}\sum_{i\in\mathcal{W}} \boldsymbol{u}_i\,y_i,
$$

recomputed each time the window has gathered enough new orientations [259]. The window is what buys back the coverage the field withholds a sample at a time. *Reach for it* when the platform visits enough orientations eventually, not quickly.

**Recursive least squares (RLS).** RLS updates that same solution one sample at a time, never storing the window, with a forgetting factor $\lambda\in(0,1]$,

$$
\boldsymbol{K}_k = \frac{\boldsymbol{P}_{k-1}\boldsymbol{u}_k}{\lambda + \boldsymbol{u}_k^{\!\top}\boldsymbol{P}_{k-1}\boldsymbol{u}_k}, \qquad \hat{\boldsymbol{\theta}}_k = \hat{\boldsymbol{\theta}}_{k-1} + \boldsymbol{K}_k\big(y_k - \boldsymbol{u}_k^{\!\top}\hat{\boldsymbol{\theta}}_{k-1}\big),
$$

$$
\boldsymbol{P}_k = \tfrac{1}{\lambda}\big(\boldsymbol{P}_{k-1} - \boldsymbol{K}_k\,\boldsymbol{u}_k^{\!\top}\boldsymbol{P}_{k-1}\big).
$$

A smaller $\lambda$ forgets old samples faster, tracking drift at the price of more noise. *Reach for it* on-device when you want a continuously updated fit for almost no memory.

**Kalman filter on the field magnitude.** The most principled recursive option treats the bias as a slowly varying state and uses the field magnitude, the sphere’s diameter, as the measurement, so it never needs the device’s orientation [61]. With a random-walk bias model the predict step carries the estimate and inflates its covariance,

$$
\hat{\boldsymbol{b}}^{-}_k = \hat{\boldsymbol{b}}^{+}_{k-1}, \qquad \boldsymbol{P}^{-}_k = \boldsymbol{P}^{+}_{k-1} + \boldsymbol{Q},
$$

and the update folds the magnitude residual in through the gain,

$$
\begin{gathered} \boldsymbol{K}_k = \boldsymbol{P}^{-}_k\boldsymbol{H}_k^{\!\top}\big(\boldsymbol{H}_k\boldsymbol{P}^{-}_k\boldsymbol{H}_k^{\!\top} + \boldsymbol{R}\big)^{-1}, \\ \hat{\boldsymbol{b}}^{+}_k = \hat{\boldsymbol{b}}^{-}_k + \boldsymbol{K}_k\big(z_k - h(\hat{\boldsymbol{b}}^{-}_k)\big), \end{gathered}
$$

where the scalar measurement $z_k = \lVert\tilde{\boldsymbol{m}}_k\rVert^2$ and its model $h$ use only the magnitude, not the direction. Because $h$ is nonlinear in the bias through the squared norm, this is an extended Kalman filter: $\boldsymbol{H}_k = \partial h/\partial\boldsymbol{b}$ evaluated at the prediction is the linearization, not a fixed linear measurement matrix. That attitude independence is the whole point: the diameter constraint alone drives the bias. *Reach for it* on-device when you want the recursive tracker to weigh each sample by its noise and to carry an honest uncertainty.

**Angular-rate-aided (gyro-coupled).** The five methods above all read the same information, the field magnitude. The last reads something different: how the field vector *moves*. If a co-located gyroscope measures the rotation, the field’s time derivative must match that rotation, $\dot{\tilde{\boldsymbol{m}}} = -\tilde{\boldsymbol{\omega}}\times\tilde{\boldsymbol{m}}$, and any mismatch is bias, in the magnetometer or in the gyroscope. Because this ties field motion to measured rotation rather than to a known magnitude, it recovers more from less: the soft- and hard-iron together with the gyroscope bias, jointly, with no known field magnitude $F$ and no absolute attitude, from limited rotation. The price is a dependency the other five do not carry, a co-located, time-synchronized gyroscope. *Reach for it* when a synced gyroscope is available and you want to co-calibrate both sensors at once, especially when the field magnitude is unknown or the platform barely rotates. This is the bridge to the duality of section 2.4.

**Vector matching against a reference field (needs orientation).** The six methods above all avoid the field *direction*, which is what keeps them attitude-independent. Give that independence up and you gain a lot. With an attitude estimate and a geo-reference, rotate the World Magnetic Model’s field vector into the body frame and fit the calibration so the corrected measurement matches that full *vector*, not just its length [162]. Matching the direction recovers exactly what every magnitude method is blind to: the magnetometer-to-body alignment and the whole-field rotation, the heading offset. The cost is two dependencies the magnitude methods do not have, an attitude source and a geo-reference for the field vector (section 2.2.11). *Reach for it* when heading accuracy matters and you can supply both.

**In-filter bias estimation (needs orientation).** The standard production pattern does not calibrate the magnetometer beside the orientation estimator; it calibrates it *inside* one. Augment the attitude filter’s state with the hard-iron bias, and the filter’s own prediction of where the field should point makes the bias observable, so it converges as part of fusion, with no separate calibration step at all. This is where a great deal of shipped magnetometer calibration actually lives. The filter that carries it, and the reason the augmented state is observable, is built in the attitude-filters chapter (chapter 4); here it is enough to place it in the zoo as the orientation-needing method a full system usually reaches for. *Reach for it* when an orientation filter is already running, which on most products it is.

> **Field Note: The filter is a tool here, not the subject**
>
> The magnitude Kalman filter is written down so you can implement it. Why the gain balances the process model against measurement noise, and in what sense the estimate is optimal, is the attitude-filters chapter’s job (chapter 4). Here it tracks one slowly drifting quantity, the hard-iron bias; take the predict-correct form as given.

> **Code Pointer**
>
> `book/code/02_mag_online_calibration.py` runs these families on the same real rotation log and reports their recovered bias, residual, and cost, so the accuracy and compute differences below are measured rather than asserted. Fixed seed, part of the `nvmt` package.

## 2.2.9 Compute and Memory: What Each Algorithm Costs

Accuracy is only half of an algorithm choice. The other half is what it costs to run where it has to run, and for a magnetometer calibrator that is usually a small microcontroller with a fixed power budget and no room to store minutes of samples. The five magnitude-based approaches sort cleanly by cost, and the cost, not the accuracy, is what usually decides the pick. The sixth, gyro-coupled, approach is a joint co-calibration whose cost and payoff are the subject of section 2.4; it appears in table 2.1 for comparison.

The closed-form fit is cheap per solve but needs the whole batch of samples in memory at once, so its memory grows with the window and it produces an answer only when the window is full. The iterative refinement carries the same batch and multiplies the compute by the number of passes. Batch methods inherit both costs and add the latency of waiting for coverage to accumulate. The two recursive methods are the outliers: they carry a fixed, tiny state, the current bias and a small covariance, update it in a bounded amount of work per sample, and never store history. On a wearable that cannot afford to buffer a minute of magnetometer samples or run an ellipsoid fit every second, that bounded per-sample cost is the whole reason the recursive methods exist.

**Table 2.1.** Where each online magnetometer-calibration approach sits on the accuracy-versus-cost trade. Accuracy assumes adequate rotation coverage; the recursive methods’ accuracy builds up over time as they settle. “Needs orientation” marks whether the method requires an external attitude estimate to run. The six magnitude-and-derivative methods read No (the angular-rate-aided one instead needs a co-located synchronized gyroscope, section 2.4); the last two read Yes, trading the attitude dependency for the alignment and heading errors the others cannot see. Measured comparison on real data: `book/code/02_mag_online_calibration.py` (section 2.5).

| Approach | Accuracy | Compute | Memory | Needs orientation? |
| --- | --- | --- | --- | --- |
| Linear least squares | Good; algebraic bias | Low, one solve | Full batch | No |
| Gradient / iterative | High | Medium, $k$ passes | Full batch | No |
| Batch (windowed) | High | Medium, plus wait | Full window | No |
| Recursive least squares | Builds over time | Very low per sample | Fixed, tiny | No |
| Kalman (magnitude) | Builds over time; weighs noise | Low per sample | Fixed, $+$ cov. | No |
| Angular-rate-aided | Soft+hard+gyro bias | Medium, joint | Window / incr. | No |
| Vector matching | High; adds alignment | Medium | Batch / recursive | Yes: attitude, geo-ref |
| In-filter (augmented) | Best; fused | Shares filter | Shares filter | Yes: attitude |

This is the book’s recurring theme in miniature: the heavier method is not automatically the right one. A batch ellipsoid fit is more accurate on a full sphere of samples, but if the platform never delivers that sphere quickly and the compute budget cannot hold the batch, the cheap recursive methods that adapt continuously beat it in the only setting that matters, the one running on the device.

The last column splits the zoo into two honest classes. The magnitude-and-derivative methods, the top six, read *No*: they work from the field magnitude, or from its derivative against a gyroscope, both attitude-independent quantities, so none needs to know which way the device points in order to run. That independence is cheap and worth protecting, and for most on-device pipelines it is the right trade. But it comes at a price the table’s last two rows pay to avoid. Because the magnitude is invariant to any rotation of the whole field, no magnitude method can recover the magnetometer-to-body alignment or the absolute heading offset. The orientation-needing methods, the last two rows, read *Yes*: they use the field direction, so they must be handed the device’s attitude, and vector matching also needs a geo-reference for the field vector (section 2.2.11). In return they recover exactly the alignment and heading errors the magnitude class is blind to. The choice is not accuracy versus cost so much as which errors you need gone: a self-contained calibrator that ignores heading, or an attitude-coupled one that fixes it.

> **Field Note: Why a compass needs the orientation-needing methods**
>
> A tilt-compensated compass *consumes* orientation: accelerometer roll and pitch project the field onto the horizontal, then declination corrects to true north (section 1.6.3). A residual hard-iron becomes a heading bias (fig. 1.17), and the whole-field rotation magnitude methods cannot see *is* a compass bias. So phone compasses pair the figure-eight magnitude fit with IMU fusion.

The orientation dependence otherwise shows up not in the calibration itself but in checking whether it worked, which is the next subsection.

## 2.2.10 Is It Actually Calibrated? Inclination Variation as the Self-Consistency Signal

> **Key Idea**
>
> With no external reference, watch the recovered inclination as the device turns. A clean, calibrated field holds the same dip in every orientation; residual distortion makes it wander and a disturbance makes it jump. Report its spread, not its mean.

Suppose the calibrator has run and handed you a corrected field. How do you know it is any good, with no external reference to check it against? Section 1.6.6 already gave the static version of the answer: at any instant the corrected magnitude should equal the calibrated field strength, and the inclination, the dip angle between the field and gravity, should match its known local value. This section’s increment is to watch those checks *across rotation*, not just at one instant, because how the inclination moves as the device turns exposes errors a single static reading misses. The two geomagnetic angles were both introduced in section 1.6.3. *Declination*, the horizontal angle between magnetic and true north, matters for heading but says nothing about calibration quality. *Inclination*, the dip angle the field makes with the local horizontal, is the useful one, because it is a fixed geometric fact of the field at your position, independent of which way the device points (fig. 2.3; its steepening toward the poles is the same geometry behind the heading collapse of fig. 1.17).

![Magnetic inclination, the dip angle I, is the angle between Earth’s field and the local horizontal.](../img/02_inclination.svg)

**Figure 2.3.** Magnetic inclination, the dip angle $I$, is the angle between Earth’s field and the local horizontal. *Left*: the dip is measured from the horizontal, which is perpendicular to the down (gravity) vector the accelerometer supplies, so the field makes $90^\circ - I$ with down; in the northern hemisphere the field points down and toward magnetic north, into the ground. *Right*: the dip steepens with latitude, from about $0^\circ$ at the equator through ${\sim}68^\circ$ at mid-latitudes to $90^\circ$ at the pole. Because $I$ is fixed at a location, a clean magnetometer holds it constant through every rotation, so a wandering recovered inclination reads directly as residual distortion or disturbance. Source: `book/figures/02_inclination.py`.

That fixity is the health signal. A clean, well-calibrated field dips by the same angle no matter how you rotate the device, because rotation only re-expresses a fixed vector in moving axes and never changes the angle between that vector and gravity. So track the recovered inclination as the device turns. A well-calibrated, undisturbed sensor holds it nearly constant. A residual hard-iron or soft-iron error makes the recovered inclination wander *with orientation*, because the uncorrected distortion tilts the field differently depending on which way the device faces. A transient disturbance makes it jump. The *variation* of the recovered inclination across a rotation is therefore one of the strongest self-consistency signals available with no reference at all, and it catches errors the magnitude check of section 1.6.4 can miss. A soft-iron distortion that happens to preserve the field magnitude at some orientations still tilts the vector, so the norm looks fine while the inclination gives the error away.

Report that variation the way the book reports every quality metric, not as a bare mean. Take the recovered inclination over a rotation, and summarize the spread of its deviation from the local value: the median (P50) tells you the typical error, the P90 tells you the routine worst case, and the long tail tells you whether a disturbance is hiding in a few orientations that the average would wash out. A calibration that looks fine at the median and blows out at the P90 is a calibration that fails exactly where you cannot afford it.

> **Field Note: Inclination needs a down vector**
>
> Measuring dip needs to know which way is down: the accelerometer’s tilt, or the black-box 3DOF attitude filter. Take the angle between the corrected field and gravity, subtract it from a right angle, and trust it only while the device is not accelerating hard. An inclination check is only as good as the down vector feeding it.

## 2.2.11 With and Without a Geo-Reference: WMM or Blind

> **Key Idea**
>
> Knowing your location lets the World Magnetic Model supply an absolute field strength and dip, which exposes a tidy sphere of the wrong size. Without it you can prove self-consistency, not correctness. Dense cities degrade both the field and the position fix.

Everything above depends on one question: do you know where you are? Whether the reference $F$ and the local inclination are numbers you can look up or quantities you can only infer from the samples changes what the calibration can recover.

*With a geo-reference*, the device knows its latitude and longitude, from a satellite fix or a coarse network location, and feeds them to the World Magnetic Model (section 1.6.5). The model returns the expected total intensity $F$, the declination, and the inclination for that place and date. Now the calibration has an absolute target. It can check the corrected magnitude against a known $F$, not just against its own average, and it can check the recovered inclination against a known dip, not just against its own constancy. This catches the one error self-consistency cannot: a calibration that folds a real constant disturbance into the bias and produces a tidy sphere of the *wrong radius* looks perfectly self-consistent, and only the absolute $F$ exposes it (section 1.6.5).

*Without a geo-reference*, the calibration goes blind. It has only internal self-consistency: the corrected magnitude should be constant, and the recovered inclination should be constant, across rotation. That is enough to detect and remove distortion, a sphere that is off-center or warped shows up as a magnitude or inclination that varies with orientation, and the calibration can flatten it. But blind calibration cannot fix an absolute offset it cannot see. It can make the field self-consistent at the wrong scale, because any constant scaling of $F$ still satisfies "constant magnitude," and it cannot recover true heading, because declination is an absolute reference the samples do not contain. Blind, you can prove the field is internally consistent. You cannot prove it is correct. That gap is exactly what a geo-reference closes, and it is why a device with even a coarse position fix calibrates its magnetometer to a standard the fully blind device cannot reach.

A geo-reference is not a fixed guarantee either, because its usefulness depends on where you are. The World Magnetic Model predicts the *undisturbed* Earth field. What the sensor actually sits in is that field plus whatever the local infrastructure does to it, and infrastructure varies enormously. In open rural country the local field is close to the model, so the reference is trustworthy and calibration is easiest: check the corrected magnitude and dip against the WMM and believe the answer. In the suburbs, occasional structures and vehicles perturb the field, and the reference holds most of the time. Move into a dense urban core and the assumption frays. Steel framing, reinforced concrete, underground transit, and heavy power distribution warp the field by amounts that rival Earth’s own, and they do it differently on every block (section 1.6.6, [4]). An urban canyon or a dense downtown is the hard case, and it is doubly hard: the same structures that distort the field also block and reflect satellite signals, so the position fix that indexes the WMM degrades at exactly the place where the field itself is least like the model. Both the reference and the coordinate you look it up with get worse together.

The practical rule tracks the environment. The cleaner the surroundings, the more you can trust the absolute WMM magnitude and dip, and the more you can pin down, including the absolute scale and heading that self-consistency alone cannot recover. The harsher the surroundings, the less the absolute reference means, and the more you fall back on internal self-consistency, constant norm and constant inclination through rotation, plus tighter disturbance gating to keep the local distortion out of the fit. Calibration does not get uniformly harder in a city. It gets harder to *anchor absolutely*, while the self-consistency machinery that removes distortion keeps working. Knowing which regime you are in is half of trusting the result.

## 2.2.12 Initialization: Starting Parameters and Noise Setup

> **Key Idea**
>
> Start from the device’s last saved calibration, or identity and zero. Two noise settings then govern behavior: how much to trust each sample, and how fast the bias may move. Too fast chases disturbances; too slow lags real drift.

A recursive calibrator has to start somewhere, and the two starting choices, the initial parameters and the initial noise settings, decide how it behaves for its first minutes and how it responds to drift forever after.

The parameters are the easy part. Seed the soft-iron matrix from the station calibration if you have one, or from the identity if you do not, and seed the hard-iron bias at zero. A zero-bias, identity-soft start is the honest default: it says "assume the factory got it right and let the data correct me."

The better seed, when you have it, is the device’s own last calibration, persisted across power cycles and reloaded at boot. A given unit’s hard-iron and soft-iron change slowly, so its last-known-good calibration is close to the truth the next time it starts, and a warm start from it converges in a handful of samples instead of running briefly on a bad calibration through a cold-start transient. Persist the parameters whenever the calibrator is confident, version them, and reload them on the next run.

That last-known-good calibration is also the entry point to a longer story. A device’s calibration does not hold still over its service life. Mechanical settling, magnet aging, repeated thermal cycling, and re-mountings all move the hard-iron, and more slowly the soft-iron, over months and years. The online calibrator is really tracking a slowly aging target, and the persisted calibration is the running record of where that target has drifted to. Treating that drift as something to monitor over a device’s lifetime, rather than rediscover from scratch every boot, is a production concern, and chapter 13 is where the book takes it up: the persisted calibration turns out to be the instrument that measures aging across a whole fleet (section 13.9). Here it is enough that the natural warm start and the aging it hints at are the same object.

The noise settings are the part that takes judgment, and they come in two numbers. The measurement noise says how much you trust each incoming sample, and it traces straight back to the sensor noise budget of chapter 1: a noisier magnetometer gets a larger measurement noise, so the estimator leans less on any single reading. The process noise says how fast you let the bias itself move between samples. Set it small and the estimator treats the bias as nearly fixed, so it settles smoothly and rejects fluctuations but lags a real, slow drift. Set it large and the estimator adapts quickly to genuine drift but also chases disturbances it should have ignored, which is the corruption of section 2.2.6 arriving through the back door of a too-eager adapt rate. The right value balances the two. The machinery for setting it properly, tuning a process and measurement model against each other, is the attitude-filters chapter’s subject (chapter 4); here the point is only that the two knobs exist and what each one trades.

> **Practice note**
>
> Sane defaults: identity soft-iron (or the station value), zero hard-iron, a measurement noise matched to the datasheet magnetometer noise density, and a process noise small enough that the bias takes seconds to minutes to move, not milliseconds. Then tune the process noise against the drift you observe: if the calibration lags a slow bias walk, raise it; if it twitches at every doorframe, lower it and lean on the disturbance gate.

## References

[4] Muhammad Haris Afzal, Valérie Renaudin, and Gerard Lachapelle. Magnetic field based heading estimation for pedestrian navigation environments. In *2011 International Conference on Indoor Positioning and Indoor Navigation (IPIN)*, pages 1–10, 2011. doi: [10.1109/IPIN.2011.6071947](https://doi.org/10.1109/IPIN.2011.6071947).

[8] Roberto Alonso and Malcolm D. Shuster. TWOSTEP: A fast robust algorithm for attitude-independent magnetometer-bias determination. *The Journal of the Astronautical Sciences*, 50(4):433–451, 2002. doi: [10.1007/BF03546247](https://doi.org/10.1007/BF03546247).

[61] John L. Crassidis, Kok-Lam Lai, and Richard R. Harman. Real-time attitude-independent three-axis magnetometer calibration. *Journal of Guidance, Control, and Dynamics*, 28(1):115–120, 2005. doi: [10.2514/1.6278](https://doi.org/10.2514/1.6278).

[69] Eric Dorveaux, David Vissière, Alain-Pierre Martin, and Nicolas Petit. Iterative calibration method for inertial and magnetic sensors. In *Proceedings of the 48th IEEE Conference on Decision and Control (CDC) held jointly with the 2009 28th Chinese Control Conference*, pages 8296–8303, 2009. doi: [10.1109/CDC.2009.5399503](https://doi.org/10.1109/CDC.2009.5399503).

[162] Manon Kok and Thomas B. Schön. Magnetometer calibration using inertial sensors. *IEEE Sensors Journal*, 16(14):5679–5689, 2016. doi: [10.1109/JSEN.2016.2569160](https://doi.org/10.1109/JSEN.2016.2569160). Preprint: [arXiv:1601.05257](https://arxiv.org/abs/1601.05257).

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[217] José M. G. Merayo, Peter Brauer, Fritz Primdahl, Jørgen R. Petersen, and Otto V. Nielsen. Scalar calibration of vector magnetometers. *Measurement Science and Technology*, 11(2):120–132, 2000. doi: [10.1088/0957-0233/11/2/304](https://doi.org/10.1088/0957-0233/11/2/304).

[259] Valérie Renaudin, Muhammad Haris Afzal, and Gerard Lachapelle. Complete triaxis magnetometer calibration in the magnetic domain. *Journal of Sensors*, 2010:967245, 2010. doi: [10.1155/2010/967245](https://doi.org/10.1155/2010/967245).

[326] J. F. Vasconcelos, G. Elkaim, C. Silvestre, P. Oliveira, and B. Cardeira. Geometric approach to strapdown magnetometer calibration in sensor frame. *IEEE Transactions on Aerospace and Electronic Systems*, 47(2):1293–1306, 2011. doi: [10.1109/TAES.2011.5751259](https://doi.org/10.1109/TAES.2011.5751259).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Magnetometer Online Calibration", Section 2.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/magnetometer-online-calibration/

```bibtex
@incollection{mohamed2026nvmt-2-2-magnetometer-online-calibration,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Magnetometer Online Calibration}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {76--92},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/magnetometer-online-calibration/}
}
```

## For AI agents

- What this is: Section 2.2 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/magnetometer-online-calibration/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/magnetometer-online-calibration/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
