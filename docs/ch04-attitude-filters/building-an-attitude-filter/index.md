# 4.2 Building an Attitude Filter: The Method Landscape

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 146 to 155.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/building-an-attitude-filter/>

> **Key Idea**
>
> Every attitude filter predicts with the gyroscope and corrects toward gravity and the field. The five methods differ only in how they weigh that correction, from a fixed blend to a full Kalman filter and window optimizers: one ladder from cheapest to most accurate.

Every attitude filter solves the same problem in the same shape. It predicts the orientation forward with the gyroscope, then corrects it toward what gravity and the field say, and the methods differ only in how they compute that correction and how, or whether, they carry an explicit uncertainty. We establish that shared structure once, then take the methods in rising order of sophistication. Each one gets the same treatment: the intuition, then the actual equations (the form, not just a name), then a one-line rule for when to reach for it. The methods are the complementary filter, the gradient-descent filter, the Kalman filter, the sliding-window smoother, and the preintegration filter. They are not five rival tribes; they are five points on one continuum from cheapest-and-simplest to most-accurate-and-heaviest.

## 4.2.1 The Shared Predict–Correct Structure

> **Key Idea**
>
> Predict by integrating the gyroscope; correct by comparing where gravity and the field should point with where the sensors say they point. Correct too hard and noise leaks in; too gently and drift leaks in. The gravity reference holds while the device is not accelerating.

Start with the gyroscope alone. Its calibrated rate $\boldsymbol{\omega} = \tilde{\boldsymbol{\omega}} - \hat{\boldsymbol{b}}_g$ (the reading minus the bias estimate) drives the quaternion kinematics

$$
\dot{\boldsymbol{q}} = \tfrac{1}{2}\,\boldsymbol{q} \otimes \begin{pmatrix} 0 \\ \boldsymbol{\omega}^{\mathrm{b}} \end{pmatrix}, \tag{4.3}
$$

which says the attitude changes at half the rate quaternion, sandwiched onto the current orientation. This is the same body-rate relation as the direction-cosine kinematics $\dot{\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\,[\boldsymbol{\omega}]_{\times}$ that section 2.4 used, written for the quaternion. Integrating eq. (4.3) one sample forward is the *predict* step: it carries the orientation cleanly for a moment and slowly wrong forever, because the residual bias and noise accumulate exactly as section 1.5 warned.

The *correct* step pulls the predicted orientation back toward the absolute references. Both references work the same way. A known navigation-frame direction, gravity $\mathring{\boldsymbol{g}}^{\mathrm{n}}$ for the accelerometer and the horizontal field $\mathring{\boldsymbol{m}}^{\mathrm{n}}$ for the magnetometer, has a predicted body-frame direction $\boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\hat{\boldsymbol{q}})\,\mathring{\boldsymbol{r}}^{\mathrm{n}}$, the quaternion rotation of eq. (4.2) computed from the current attitude estimate, and a measured body-frame direction from the sensor: for gravity the negated normalized specific force $-\tilde{\boldsymbol{f}}/\lVert\tilde{\boldsymbol{f}}\rVert$, which points *down* at rest because the sensed force points up (section 1.3.2), and for the field the calibrated normalized magnetometer. The down sign is a convention held throughout the chapter; an implementation that references the up-pointing specific force instead must simply do so consistently end to end. When the two disagree, the mismatch is an orientation error, and the correction rotates the estimate to shrink it. Two references are all the correction needs, and that is the counting argument of section 4.1.1 arriving in the filter: gravity and the field are non-parallel, and two non-parallel directions known in both frames determine an orientation completely. Gravity pins roll and pitch, the field pins the heading gravity leaves free, and TRIAD reads the rotation straight off that one pair of vectors [34]. A third reference buys redundancy against noise, not a new degree of freedom.

Predict with the gyroscope, correct with gravity and the field: that is every filter below. One condition rides along with the gravity half, and it is easy to lose because the sensor never announces it. An accelerometer senses gravity plus whatever linear acceleration the device itself undergoes, so the negated specific force is the down direction only while that external acceleration is small against $g$ (section 1.3.2). At rest, or in steady motion, the reference is sound. Through a hard maneuver it is not, because the direction the sensor reports is tilted away from down by the device’s own acceleration, and a filter that keeps trusting it is corrected toward a vertical that does not exist. Every method below inherits that condition, which is why deciding when the accelerometer has stopped being a gravity reference, and standing it down for as long as that lasts, is a design problem in its own right. Section 4.6 builds that detector, one reference over from the magnetic one, and section 4.5 measures what it costs a filter that never asks.

What the methods disagree about is how much to trust the correction. Push too hard and the noisy references inject their jitter into the attitude; push too gently and the gyroscope drift leaks through. The correction must balance two error sources, gyroscope drift on one side and reference noise on the other, and the ways of striking that balance are what separate a fixed-gain blend from a full recursive estimator.

**Just enough recursive estimation.** The most principled way to strike the balance is to stop treating the state as a single number and start treating it as a *belief*: a best estimate together with an explicit uncertainty. This is the idea behind the Kalman filter, the estimator this book deferred through three chapters so it could arrive after the sensors that feed it, and this chapter builds it in full in section 4.2.4. It is worth seeing the shape now, because it motivates everything past the two simplest methods. Carry two things, a state estimate and a covariance $\boldsymbol{P}$ that says how uncertain that estimate is. The *predict* step propagates both: it moves the estimate forward with the gyroscope and, because the gyroscope adds noise, it *grows* the covariance by a process-noise term $\boldsymbol{Q}$. The *correct* step folds in a reference measurement weighted by how its noise $\boldsymbol{R}$ compares to the current state uncertainty: when the state is uncertain and the measurement is clean the correction leans on the measurement, and when the state is already confident and the measurement is noisy it barely moves. The weight that makes this trade optimally is the Kalman gain. The two covariances are not free parameters plucked from air. They are the noise budget of chapter 1: $\boldsymbol{Q}$ comes from the gyroscope’s angle random walk and bias instability read off the Allan curve (section 1.7.2 and table 1.2), and $\boldsymbol{R}$ from the accelerometer and magnetometer measurement noise. The sensor characterization of the first chapter was building the inputs this filter consumes. Figure 4.2 draws the loop.

![The predict-correct loop: the gyroscope drives predict (propagate attitude, grow uncertainty), the accelerometer and magnetometer drive correct (pull toward the gravity and field references), with the gyro-drift vs reference-noise trade annotated at the correction](../img/03_predict_correct.svg)

**Figure 4.2.** The shared structure of every attitude filter. The gyroscope drives the *predict* step (propagate the orientation and, in a Kalman filter, grow the uncertainty $\boldsymbol{P}$ by the process noise $\boldsymbol{Q}$); the accelerometer and magnetometer drive the *correct* step (pull the prediction toward the gravity and field references, weighted by their noise $\boldsymbol{R}$ against the state uncertainty). The methods of section 4.2 differ only in how they compute and weight the correction. Source: `book/figures/03_predict_correct.py`.

## 4.2.2 Complementary and Nonlinear Complementary Filters (Mahony)

The simplest way to blend the sensors is a frequency split. The gyroscope is trustworthy at high frequency, so high-pass it; the accelerometer and magnetometer are trustworthy at low frequency, so low-pass them; add the two. That is a *complementary filter*, named because the two filters sum to one at every frequency, so nothing is double-counted and nothing is lost [128].

The property is easiest to see in the first-order scalar form. Written as a recursion on a single tilt angle $\theta$, with gyroscope rate $\omega_k$ and the accelerometer’s own tilt reading $\theta_{a,k}$, the filter is

$$
\theta_k = \alpha\big(\theta_{k-1} + \omega_k\,\Delta t\big) + (1-\alpha)\,\theta_{a,k}, \tag{4.4}
$$

a first-order recursive difference equation: autoregressive in its own past output, with both sensor inputs entering directly at the current sample. The two input coefficients in eq. (4.4), $\alpha$ on the integrated gyroscope and $1-\alpha$ on the accelerometer, sum to one, and that sum is the complementary property rather than a tuning accident. Take the gyroscope to measure the derivative of the same angle and the two branches become a high-pass on the gyroscope and a low-pass on the accelerometer that add to exactly unity at every frequency, so a steady tilt both sensors agree on passes through untouched and $\alpha$ is the one knob, setting the crossover.

Done naively on Euler angles, one blend per axis exactly as eq. (4.4) does it, the filter works but inherits gimbal lock. The *nonlinear complementary filter* of Mahony and colleagues does it directly on the rotation, with no singularity and, as a bonus, an estimate of the gyroscope bias [203].

The mechanism is a feedback loop. From the current estimate $\hat{\boldsymbol{q}}$, predict where each reference direction should point in the body frame, $\hat{\boldsymbol{v}}_i = \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\hat{\boldsymbol{q}})\,\mathring{\boldsymbol{r}}_i^{\mathrm{n}}$, and compare it to the measured direction $\boldsymbol{v}_i$ (the measured gravity direction $-\tilde{\boldsymbol{f}}/\lVert\tilde{\boldsymbol{f}}\rVert$ for gravity, the calibrated normalized magnetometer for the field, in the sign convention section 4.2.1 fixed). The rotational mismatch between measured and predicted is captured by their cross product, summed over the references,

$$
\boldsymbol{e} = \sum_i k_i \,\big(\boldsymbol{v}_i \times \hat{\boldsymbol{v}}_i\big), \tag{4.5}
$$

where $k_i$ weights each reference. This error (eq. (4.5)) is fed back two ways. It nudges the rate used to propagate the attitude, and, integrated, it drives the bias estimate,

$$
\dot{\hat{\boldsymbol{q}}} = \tfrac{1}{2}\,\hat{\boldsymbol{q}} \otimes \begin{pmatrix} 0 \\ \tilde{\boldsymbol{\omega}} - \hat{\boldsymbol{b}}_g + k_P\,\boldsymbol{e} \end{pmatrix}, \qquad \dot{\hat{\boldsymbol{b}}}_g = -\,k_I\,\boldsymbol{e}, \tag{4.6}
$$

a proportional-plus-integral correction. The proportional term $k_P\boldsymbol{e}$ pulls the attitude toward the references; the integral term $-k_I\boldsymbol{e}$ learns the constant part of the error, which is exactly the gyroscope bias. That bias mechanism is worth recognizing. Section 2.3.1 reached the gyroscope bias a different way, from stillness, but pointed to an in-filter alternative that needs no rest window; this integrator is that alternative, written out. The filter keeps the accelerometer and magnetometer as standing references and reads the gyroscope bias off the correction it has to apply, in motion, whether or not the device ever holds still.

*Reach for it* when compute is tight and robustness matters more than the last fraction of a degree. Two gains to tune, no matrices, a fixed tiny state, and it runs on the smallest microcontroller. It is the sensible default for a wearable, and the baseline every heavier method has to beat.

## 4.2.3 Gradient-Descent Filters (Madgwick)

The gradient-descent filter poses the correction as an optimization. At each sample, ask: which small change to the orientation would best reconcile it with the measured gravity and field? Write the disagreement as a cost. For the accelerometer, the orientation $\hat{\boldsymbol{q}}$ predicts a body-frame gravity direction, and the measured direction is $\mathring{\boldsymbol{g}}^{\mathrm{b}}_{\text{meas}} = -\tilde{\boldsymbol{f}}/\lVert\tilde{\boldsymbol{f}}\rVert$; their difference is a residual $\boldsymbol{f}_g(\hat{\boldsymbol{q}})$, and the magnetometer adds a matching field residual $\boldsymbol{f}_m(\hat{\boldsymbol{q}})$. The correction steps the orientation down the gradient of the stacked residual,

$$
\nabla \mathcal{L} = \boldsymbol{J}^{\!\top} \boldsymbol{f}, \qquad \boldsymbol{f} = \begin{bmatrix} \boldsymbol{f}_g \\ \boldsymbol{f}_m \end{bmatrix}, \tag{4.7}
$$

with $\boldsymbol{J}$ the Jacobian of the residual with respect to the quaternion. The filter then fuses the gyroscope integration with a single step down that gradient (eq. (4.7)),

$$
\dot{\hat{\boldsymbol{q}}} = \underbrace{\tfrac{1}{2}\,\hat{\boldsymbol{q}} \otimes \begin{pmatrix} 0 \\ \tilde{\boldsymbol{\omega}} \end{pmatrix}}_{\text{gyro prediction}} \;-\; \beta\,\frac{\nabla\mathcal{L}}{\lVert\nabla\mathcal{L}\rVert}, \tag{4.8}
$$

where the gain $\beta$ sets the crossover, tied to the gyroscope’s noise: a larger $\beta$ trusts the references more, a smaller one trusts the gyroscope more. Madgwick’s full form optionally adds a drift-compensation term that estimates and subtracts a gyroscope bias, like the complementary filter’s integrator; the plain filter written here, which our benchmark and most deployments use, carries no bias state [202]. This is one step of gradient descent per sample, the same tool section 2.2.8 used to fit the magnetometer, applied now to a different objective: there the unknown was the hard-iron offset, here it is the orientation. The machinery is identical, which is why we do not re-derive gradient descent.

*Reach for it* when you want cheap, quaternion-native, and popular. Its accuracy per unit of compute is excellent, open-source reference implementations are everywhere, and it is the filter behind a large fraction of shipping wearables. It carries no covariance, so like the complementary filter it cannot report how uncertain it is, which is the gap the Kalman filter fills.

## 4.2.4 Extended Kalman Filter

> **Key Idea**
>
> A Kalman filter carries an estimate and its uncertainty, and weights each correction by how the two compare. Attitude is nonlinear, so it linearizes; and because a quaternion has four numbers but three freedoms, it estimates a small three-number error instead.

The two filters so far (eqs. (4.6) and (4.8)) correct with a fixed gain. That is cheap and it works, but it leaves information on the table: it cannot weight a clean sample more than a noisy one, cannot report its own uncertainty, and cannot cleanly carry extra states. The Kalman filter fixes all three by carrying a belief, an estimate and its covariance, and updating both optimally. This is the estimator the book has deferred through three chapters, and here we build it from first principles.

**The linear Kalman filter.** Suppose the state $\boldsymbol{x}$ evolves linearly and is observed linearly through noisy measurements,

$$
\boldsymbol{x}_k = \boldsymbol{F}\,\boldsymbol{x}_{k-1} + \boldsymbol{w}_k, \qquad \boldsymbol{z}_k = \boldsymbol{H}\,\boldsymbol{x}_k + \boldsymbol{v}_k, \tag{4.9}
$$

with process noise $\boldsymbol{w}_k$ of covariance $\boldsymbol{Q}$ and measurement noise $\boldsymbol{v}_k$ of covariance $\boldsymbol{R}$, both zero-mean. The filter carries the estimate $\hat{\boldsymbol{x}}$ and its covariance $\boldsymbol{P}$, and alternates two steps. The *predict* step pushes the belief through the dynamics and grows the uncertainty by the process noise,

$$
\hat{\boldsymbol{x}}^{-}_k = \boldsymbol{F}\,\hat{\boldsymbol{x}}^{+}_{k-1}, \qquad \boldsymbol{P}^{-}_k = \boldsymbol{F}\,\boldsymbol{P}^{+}_{k-1}\boldsymbol{F}^{\!\top} + \boldsymbol{Q}. \tag{4.10}
$$

The *correct* step compares the actual measurement to the one the prediction expects, the *innovation* $\boldsymbol{\nu}_k$, and moves the estimate a fraction of the way, the fraction set by the Kalman gain $\boldsymbol{K}_k$,

$$
\begin{gathered} \boldsymbol{\nu}_k = \boldsymbol{z}_k - \boldsymbol{H}\,\hat{\boldsymbol{x}}^{-}_k, \\ \boldsymbol{K}_k = \boldsymbol{P}^{-}_k\boldsymbol{H}^{\!\top}\big(\boldsymbol{H}\boldsymbol{P}^{-}_k\boldsymbol{H}^{\!\top} + \boldsymbol{R}\big)^{-1}, \\ \hat{\boldsymbol{x}}^{+}_k = \hat{\boldsymbol{x}}^{-}_k + \boldsymbol{K}_k\,\boldsymbol{\nu}_k, \end{gathered} \tag{4.11}
$$

and the correction also shrinks the covariance, $\boldsymbol{P}^{+}_k = (\boldsymbol{I} - \boldsymbol{K}_k\boldsymbol{H})\boldsymbol{P}^{-}_k$. The gain is the whole point. Read it: when the state is uncertain ($\boldsymbol{P}^{-}$ large) or the measurement is clean ($\boldsymbol{R}$ small), the gain is large and the filter trusts the measurement; when the state is already confident or the measurement is noisy, the gain is small and the filter trusts its prediction. The Kalman gain is the optimal, uncertainty-weighted version of the fixed blend the complementary filter did by hand. That is the entire filter, and everything else in recursive estimation is a variation on eqs. (4.10) to (4.11).

**The extended Kalman filter.** Attitude is not linear, unlike the model eq. (4.9) assumed. The quaternion kinematics eq. (4.3) and the reference measurements $\mathring{\boldsymbol{r}}^{\mathrm{b}} = \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\boldsymbol{q})\,\mathring{\boldsymbol{r}}^{\mathrm{n}}$ are both nonlinear in the state. That is not a penalty for choosing quaternions. Write the same two relations in Euler angles and the nonlinearity is still there, in plain sight: the rotation that carries a reference vector into the body frame fills with sines and cosines of roll, pitch, and yaw, and the kinematics that turn body rates into Euler-angle rates carry tangents that blow up at the gimbal-lock attitudes of section 4.1.2. The rotation itself is the nonlinearity, so no choice of state removes it. What changes with the choice is only how a method copes: the nonlinear complementary filter above corrects directly on the rotation and needs no linear model anywhere, while a Kalman filter, whose optimality argument rests on the linear model eq. (4.9), has to manufacture one. The *extended* Kalman filter handles this by linearizing: it propagates the estimate through the true nonlinear functions $\boldsymbol{f}(\cdot)$ and $\boldsymbol{h}(\cdot)$, but propagates the covariance through their Jacobians, $\boldsymbol{F} = \partial\boldsymbol{f}/\partial\boldsymbol{x}$ and $\boldsymbol{H} = \partial\boldsymbol{h}/\partial\boldsymbol{x}$ evaluated at the current estimate. The predict and update equations are otherwise eqs. (4.10) and (4.11) unchanged, with the linear maps replaced by these Jacobians and the innovation computed against the true nonlinear prediction $\boldsymbol{\nu}_k = \boldsymbol{z}_k - \boldsymbol{h}(\hat{\boldsymbol{x}}^{-}_k)$. This is the same linearize-at-the-prediction move section 2.2.8 used for the magnitude-tracking magnetometer filter, now carrying a full attitude state.

**Why attitude needs the multiplicative form.** There is a trap in applying the EKF naively to a quaternion. A Kalman filter adds its correction to the state, $\hat{\boldsymbol{x}}^{+} = \hat{\boldsymbol{x}}^{-} + \boldsymbol{K}\boldsymbol{\nu}$, but adding a correction to a unit quaternion breaks its unit norm, and worse, a four-component quaternion carries only three degrees of freedom, so a $4\times 4$ attitude covariance is singular by construction. The fix is the *error-state* or *multiplicative* EKF (MEKF), and it is the standard way attitude is filtered [62, 210]. Keep the full orientation in a *nominal* quaternion $\hat{\boldsymbol{q}}$ that is always unit norm, and let the Kalman filter estimate not the quaternion itself but a small three-component attitude *error* $\delta\boldsymbol{\theta}$, a body-frame rotation-vector correction that composes onto the nominal on the right,

$$
\boldsymbol{q} = \hat{\boldsymbol{q}} \otimes \delta\boldsymbol{q}(\delta\boldsymbol{\theta}), \qquad \delta\boldsymbol{q}(\delta\boldsymbol{\theta}) \approx \big(1,\; \tfrac{1}{2}\delta\boldsymbol{\theta}\big). \tag{4.12}
$$

This is the *local* error convention, the error rotation lives in the body frame, which keeps the measurement Jacobians clean and is the form the shipped code uses. The error state is three-dimensional, so its covariance is full-rank and never singular. The filter estimates $\delta\boldsymbol{\theta}$ from the innovation, applies it to the nominal quaternion on the right, and then *resets* $\delta\boldsymbol{\theta}$ to zero, folding the correction into $\hat{\boldsymbol{q}}$ where the unit-norm constraint is enforced exactly; the covariance carries across this reset unchanged, which is exact to first order in the small error angle. The state the MEKF actually tracks for the attitude problem is the error rotation plus the gyroscope bias, $\boldsymbol{x} = [\,\delta\boldsymbol{\theta};\; \delta\boldsymbol{b}_g\,] \in \mathbb{R}^6$: the accelerometer and magnetometer supply the innovation that corrects the attitude, and the correction the filter has to apply is itself the evidence that updates the bias. A quaternion EKF that carries a gyroscope-bias state like this is the standard tool for wearable and human-motion orientation tracking, where Sabatini set an early template [271] in the direct form that keeps the full quaternion in the state; the multiplicative error-state refinement used here is the later standard [62, 210]. Either form is the concrete answer to the promise chapter 2 made when it treated the attitude filter and its Kalman machinery as a black box.

The process noise $\boldsymbol{Q}$ on this state is not guessed. The $\delta\boldsymbol{\theta}$ block (eq. (4.12)) is driven by the gyroscope’s angle random walk and the bias block by its bias instability and rate random walk, the exact quantities the Allan analysis of section 1.7.2 measured and table 1.2 tabulated. The measurement noise $\boldsymbol{R}$ is the accelerometer and magnetometer noise from the same budget. The noise budget of chapter 1 was never an academic exercise; it is literally the $\boldsymbol{Q}$ and $\boldsymbol{R}$ this filter runs on.

*Reach for it* when you want honest uncertainty, per-sample noise weighting, a clean bias state, and the ability to add more states later (the motion-tracking chapter will add position and velocity to exactly this filter). The cost is the matrix work of the covariance update and the care the error-state bookkeeping demands. It is the workhorse of production attitude estimation.

## 4.2.5 Sliding-Window and Batch Optimization

A Kalman filter makes one pass forward and never looks back: once a sample is folded in, the estimate at that instant is fixed. A *sliding-window* smoother relaxes that. Instead of a single filtered orientation it solves for a short *trajectory* of orientations at once, $\{\boldsymbol{q}_k\}$ over the last $N$ samples, so a measurement arriving now can revise an estimate from a moment ago.

The window is one least-squares problem with exactly two kinds of constraint. A *motion* constraint links each consecutive pair: the gyroscope, integrated across the step, says how much the orientation should have turned, so the residual is the mismatch between that measured turn and the actual change of state,

$$
\boldsymbol{r}^{\text{gyro}}_k = \mathrm{Log}\!\Big(\Delta\boldsymbol{q}_k^{*}\otimes\boldsymbol{q}_k^{*}\otimes\boldsymbol{q}_{k+1}\Big), \qquad \Delta\boldsymbol{q}_k = \delta\boldsymbol{q}\big((\tilde{\boldsymbol{\omega}}_k-\hat{\boldsymbol{b}}_g)\Delta t\big), \tag{4.13}
$$

where $\Delta\boldsymbol{q}_k$ is the small rotation the bias-corrected gyroscope integrates over the interval and $\mathrm{Log}$ maps the leftover quaternion error to a 3-vector. A *reference* constraint ties each orientation to gravity and the field, the Wahba residual of eq. (4.1) evaluated at that pose, $\boldsymbol{r}^{\text{ref}}_k = \sum_i a_i(\boldsymbol{v}_{i,k} - \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\boldsymbol{q}_k)\,\mathring{\boldsymbol{r}}_i)$. The smoother minimizes the total, each residual weighted by the inverse of its noise,

$$
\min_{\{\boldsymbol{q}_k\}}\; \sum_k \big\lVert \boldsymbol{r}^{\text{gyro}}_k \big\rVert^2_{\boldsymbol{Q}^{-1}} + \sum_k \big\lVert \boldsymbol{r}^{\text{ref}}_k \big\rVert^2_{\boldsymbol{R}^{-1}}, \tag{4.14}
$$

by Gauss-Newton on the quaternion manifold, re-solved each time the window slides forward. Fixing the window to a bounded length gives a *fixed-lag smoother*, constant cost per step at the price of a little latency: the estimate for a given instant keeps improving until it falls off the back of the window, then freezes. The gyroscope factors chain the poses together, the reference factors pin them to the world, and the solver balances the whole chain at once, which is why a clean gravity reading can retroactively straighten a stretch where the accelerometer was briefly fooled by motion.

This is the same machinery section 2.4 used, where the gyroscope-magnetometer duality residual was stacked over a window and solved as a factor graph. There the unknowns were calibration parameters; here they are the orientation trajectory (eq. (4.14)). The graph structure itself, how the window is bounded when it slides, and how it is solved incrementally rather than from scratch each step, are taken up for the tightly-coupled problem in section 10.7; the formulation above, the residuals and the objective, is complete as it stands.

*Reach for it* when a window of latency is acceptable and you want the extra accuracy of letting future evidence revise the past. It is the most accurate of the recursive family and the natural bridge to the tightly-coupled fusion of chapter 10, at a compute cost above the EKF.

## 4.2.6 Kalman Filter with IMU Preintegration

The most sophisticated method sharpens the sliding window for high rates. The gyroscope factors of eq. (4.13) chain *every* sample, but an optimizer that also fuses slower sensors, a camera or GNSS, wants to run at those sensors’ rate, at *keyframes* spaced many gyroscope samples apart. Re-integrating all the intervening samples each time the optimizer re-linearizes the trajectory is wasted work, and *preintegration* does that integration once and reuses it.

**The preintegrated factor.** Combine all the inertial samples between two keyframes $i$ and $j$ into a single relative-rotation increment,

$$
\Delta\boldsymbol{q}_{ij} = \bigotimes_{k=i}^{j-1} \delta\boldsymbol{q}\big(\,(\tilde{\boldsymbol{\omega}}_k - \hat{\boldsymbol{b}}_g)\,\Delta t\,\big), \tag{4.15}
$$

a product of the small per-sample rotations, computed once from the raw gyroscope. The optimizer then treats $\Delta\boldsymbol{q}_{ij}$ as one relative-orientation factor between the two keyframe poses, a single residual $\mathrm{Log}(\Delta\boldsymbol{q}_{ij}^{*}\otimes\boldsymbol{q}_i^{*}\otimes\boldsymbol{q}_j)$ in place of the whole chain of per-sample gyroscope residuals [87]. The window then solves at keyframe rate while still using every high-rate sample.

**The bias-correction trick.** There is a catch that makes the naive version useless: eq. (4.15) was integrated with a *particular* bias estimate $\hat{\boldsymbol{b}}_g$, and the optimizer keeps updating that bias as it runs. Re-integrating the whole interval every time the bias nudges would throw the saving away. The fix, and it is the heart of preintegration, is to carry the increment’s *sensitivity* to the bias, the Jacobian $\boldsymbol{J} = \partial\Delta\boldsymbol{q}_{ij}/ \partial\boldsymbol{b}_g$, alongside the increment itself. A later bias correction $\delta\boldsymbol{b}_g$ then adjusts the stored factor to first order without touching a single raw sample,

$$
\Delta\boldsymbol{q}_{ij}(\hat{\boldsymbol{b}}_g + \delta\boldsymbol{b}_g) \approx \Delta\boldsymbol{q}_{ij}(\hat{\boldsymbol{b}}_g)\otimes\delta\boldsymbol{q}(\boldsymbol{J}\,\delta\boldsymbol{b}_g), \tag{4.16}
$$

one quaternion multiply. Reuse is local: eq. (4.16) is a first-order correction around the bias used for integration. When the bias change exceeds that approximation’s validity range, re-integrate the retained samples at the revised bias. This is what lets preintegration coexist with online bias estimation; section 11.4 explains the same limitation when a delayed correction revises a previously integrated interval.

**Noise, and where the factor slots in.** The same forward pass that builds eq. (4.15) propagates the gyroscope white noise into a covariance $\boldsymbol{\Sigma}_{ij}$ for the increment, which becomes the factor’s weight, its $\boldsymbol{R}$ in the sliding-window objective of eq. (4.14). The preintegrated factor is a drop-in replacement for the per-sample gyroscope chain: same objective, same solver, far fewer factors. One scope note: this is the attitude-only slice, a delta-*rotation* between keyframes. Preintegrating the accelerometer into delta-velocity and delta-position increments follows the identical recipe, carried out in section 6.3 where a tracker first needs position from the inertial stream. The full strapdown mechanization for long-range inertial navigation, which additionally carries the Earth-rate and transport-rate terms that a local-frame treatment can drop, is a standard reference subject rather than a chapter of this book [110]; section 6.2 is where those terms would enter and says which of them it neglects and why. Here the rotation increment is the whole story.

*Reach for it* in high-rate systems and tight coupling with other sensors, especially visual-inertial ones, where re-linearization cost dominates. For a standalone 3DOF attitude problem it is more machinery than the job needs; its payoff appears when the attitude factor joins a larger graph, which is why it sits at the top of the ladder and returns in the fusion chapters.

## References

[34] Harold D. Black. A passive system for determining the attitude of a satellite. *AIAA Journal*, 2(7):1350–1351, 1964. doi: [10.2514/3.2555](https://doi.org/10.2514/3.2555).

[62] John L. Crassidis, F. Landis Markley, and Yang Cheng. Survey of nonlinear attitude estimation methods. *Journal of Guidance, Control, and Dynamics*, 30(1):12–28, 2007. doi: [10.2514/1.22452](https://doi.org/10.2514/1.22452).

[87] Christian Forster, Luca Carlone, Frank Dellaert, and Davide Scaramuzza. On-manifold preintegration for real-time visual-inertial odometry. *IEEE Transactions on Robotics*, 33(1):1–21, 2017. doi: [10.1109/TRO.2016.2597321](https://doi.org/10.1109/TRO.2016.2597321). Preprint: [arXiv:1512.02363](https://arxiv.org/abs/1512.02363).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[128] Walter T. Higgins, Jr. A comparison of complementary and Kalman filtering. *IEEE Transactions on Aerospace and Electronic Systems*, AES-11(3):321–325, 1975. doi: [10.1109/TAES.1975.308081](https://doi.org/10.1109/TAES.1975.308081).

[202] Sebastian O. H. Madgwick, Andrew J. L. Harrison, and Ravi Vaidyanathan. Estimation of IMU and MARG orientation using a gradient descent algorithm. In *2011 IEEE International Conference on Rehabilitation Robotics (ICORR)*, pages 1–7, 2011. doi: [10.1109/ICORR.2011.5975346](https://doi.org/10.1109/ICORR.2011.5975346).

[203] Robert Mahony, Tarek Hamel, and Jean-Michel Pflimlin. Nonlinear complementary filters on the special orthogonal group. *IEEE Transactions on Automatic Control*, 53(5):1203–1218, 2008. doi: [10.1109/TAC.2008.923738](https://doi.org/10.1109/TAC.2008.923738).

[210] F. Landis Markley. Attitude error representations for Kalman filtering. *Journal of Guidance, Control, and Dynamics*, 26(2):311–317, 2003. doi: [10.2514/2.5048](https://doi.org/10.2514/2.5048).

[271] Angelo M. Sabatini. Quaternion-based extended Kalman filter for determining orientation by inertial and magnetic sensing. *IEEE Transactions on Biomedical Engineering*, 53(7):1346–1356, 2006. doi: [10.1109/TBME.2006.875664](https://doi.org/10.1109/TBME.2006.875664).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Building an Attitude Filter: The Method Landscape", Section 4.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/building-an-attitude-filter/

```bibtex
@incollection{mohamed2026nvmt-4-2-building-an-attitude-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Building an Attitude Filter: The Method Landscape}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {146--155},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/building-an-attitude-filter/}
}
```

## For AI agents

- What this is: Section 4.2 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/building-an-attitude-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/building-an-attitude-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
