# 7.2 The Classical Motion Models

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 7, Classical Motion Models. Printed pages 256 to 266.  
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-classical-motion-models/>

> **Key Idea**
>
> The models run from the simplest guess to ones that know what a car, robot, drone, or walker can do; each noise term admits what its model leaves out. On walking they score alike; in a car’s turn they separate, and accuracy is not honesty.

This section is the catalogue. Each model gets the same four beats, in the same order, so they can be compared rather than admired: the physical assumption, the state and its discrete-time transition, what the process noise is really absorbing, and where the model earns its place or fails. The models are presented in increasing order of how much they claim to know about the platform, which is also increasing order of how badly they fail when that claim is wrong.

One reading frame carries through all of them. A motion model’s process noise is not a tuning nuisance. It is the model’s own confession of what it left out. A constant-velocity model does not claim that acceleration is zero. It claims that acceleration is unmodelled, zero-mean, and bounded by a stated variance, which is a far weaker and far more defensible claim. Read every $\boldsymbol{Q}$ below as that confession, and the catalogue stops looking like a list of formulas.

## 7.2.1 Constant Velocity

The constant-velocity (CV) model assumes the platform keeps doing what it is doing. The state holds position and velocity, $\boldsymbol{x} = [\boldsymbol{p}^{\!\top}\ \boldsymbol{v}^{\!\top}]^{\!\top}$, the transition moves position by velocity times the interval, and acceleration is not modelled at all. It enters as noise:

$$
\boldsymbol{x}_{k+1} = \begin{bmatrix} \boldsymbol{I} & \Delta t\,\boldsymbol{I} \\ \boldsymbol{0} & \boldsymbol{I} \end{bmatrix} \boldsymbol{x}_k + \boldsymbol{w}_k, \qquad \boldsymbol{Q}_k = q_a \begin{bmatrix} \tfrac{1}{3}\Delta t^{3}\boldsymbol{I} & \tfrac{1}{2}\Delta t^{2}\boldsymbol{I} \\[2pt] \tfrac{1}{2}\Delta t^{2}\boldsymbol{I} & \Delta t\,\boldsymbol{I} \end{bmatrix}, \tag{7.1}
$$

where $q_a$ is the acceleration noise density in $\mathrm{m^2/s^3}$ and the block structure follows from integrating a continuous white acceleration over the interval [26].

> **Pitfall**
>
> Keep the off-diagonal blocks: position and velocity errors from the same interval are correlated, and dropping them misjudges how fast position uncertainty grows.

What $q_a$ encodes is the manoeuvre the model refuses to predict. Choosing it is therefore a physical statement about the platform, not a knob to turn until the plot looks nice: a pedestrian’s horizontal acceleration rarely leaves a fraction of $g$, a road vehicle in traffic occupies a wider band, and a quadrotor in aggressive flight leaves both far behind. Set $q_a$ from the motion you expect, then let the consistency checks of section 6.6 tell you whether you were honest.

CV is the default in tracking, and it is better at describing real motion than its simplicity suggests. That is not an accident of the mathematics. It is a fact about platforms, and section 8.2 makes the measured case for it. For now the practical consequence is enough: any alternative model in these two chapters, learned or hand-written, owes its keep against a well-tuned CV baseline, not against a badly-tuned one.

## 7.2.2 Constant Acceleration and the Jerk Family

> **Key Idea**
>
> Acceleration in the state follows a manoeuvre instead of lagging through it. The family is one continuum on one dial, the length of a typical manoeuvre. The price comes in quiet stretches: a noisier estimate, and faster uncertainty growth when fixes stop.

Raise the order and acceleration joins the state. The constant-acceleration (CA) model carries $\boldsymbol{x} = [\boldsymbol{p}^{\!\top}\ \boldsymbol{v}^{\!\top}\ \boldsymbol{a}^{\!\top}]^{\!\top}$ and drives the acceleration with noise instead of assuming it away, which is the white-noise-jerk model: jerk, the derivative of acceleration, is the unmodelled quantity. Between the two extremes sits the more useful formulation, in which acceleration is a first-order Gauss-Markov process with a correlation time $\tau$,

$$
\dot{\boldsymbol{a}}(t) = -\frac{1}{\tau}\,\boldsymbol{a}(t) + \boldsymbol{w}(t), \qquad \boldsymbol{a}_{k+1} = e^{-\Delta t/\tau}\,\boldsymbol{a}_k + \boldsymbol{w}_k, \tag{7.2}
$$

the model introduced by Singer for manned manoeuvring targets [299]. Read $\tau$ as the length of a typical manoeuvre. It is a single dial with the rest of the family at its ends: as $\tau \to \infty$ the acceleration stops decaying and performs a random walk, which is CA; as $\tau \to 0$ the acceleration decorrelates from one sample to the next and integrates to the CV model of eq. (7.1), provided the right quantity is held fixed as $\tau$ shrinks. That quantity is not the acceleration variance, and getting it wrong is how this limit is usually mis-stated. Write $q_w$ for the density of the driving noise $\boldsymbol{w}$, so that the stationary variance of the Gauss-Markov acceleration is $\sigma_a^2 = q_w\tau/2$. What the *velocity* sees is an equivalent white acceleration of density $q_a = 2\sigma_a^2\tau$, and that $q_a$ is exactly the process-noise density eq. (7.1) is tuned with. The limit that lands on CV therefore holds the *product* $2\sigma_a^2\tau$ fixed, which requires $\sigma_a^2$ to grow like $1/\tau$: a white acceleration of finite density has unbounded instantaneous variance. Hold the acceleration variance fixed instead and $q_a$ vanishes linearly with $\tau$, leaving not a constant-velocity model but a constant-velocity model with no process noise at all, a filter that believes the velocity never changes. The identity is worth carrying for its own sake, because it converts a Singer tuning into a CV tuning: a typical manoeuvre duration and amplitude give $\tau$ and $\sigma_a^2$, and their product gives the $q_a$ the simpler model wants. The catalogue is a continuum, not a set of rival camps, and knowing that saves arguing about which member is correct when the real question is what $\tau$ is on your platform.

The tradeoff is uncomfortable and rarely stated plainly. A higher-order model tracks a manoeuvre the lower-order one lags through, and it pays for that during the far longer stretches when nothing is happening: three extra states, one per axis, have to be estimated from the same measurements, so the estimate is noisier, the settling after a correction is slower, and the position uncertainty grows faster during an outage because a random-walking acceleration integrates twice. The literature’s model comparisons are usually run on manoeuvre-rich trajectories, which is exactly the regime that flatters the higher-order model [184].

> **Field Note: Process noise is where the honesty lives**
>
> A well-tuned constant-velocity model beats a badly-tuned constant-acceleration model more often than published comparisons imply, since they tune the model under test harder than the baseline. Tune the simple one first: the fix is often a better $q_a$, not a bigger state that costs observability (section 7.3).

## 7.2.3 Coordinated Turn

Vehicles do not manoeuvre isotropically. They hold a speed and change heading, which is a much sharper prior than "acceleration wanders". The coordinated-turn (CT) model encodes it by promoting the turn rate $\omega$ to a state, and in two dimensions with Cartesian velocity the transition is

$$
\begin{aligned} \boldsymbol{p}_{k+1} &= \boldsymbol{p}_k + \frac{1}{\omega_k} \begin{bmatrix} \sin\omega_k\Delta t & -(1-\cos\omega_k\Delta t) \\ 1-\cos\omega_k\Delta t & \sin\omega_k\Delta t \end{bmatrix} \boldsymbol{v}_k, \\ \boldsymbol{v}_{k+1} &= \begin{bmatrix} \cos\omega_k\Delta t & -\sin\omega_k\Delta t \\ \sin\omega_k\Delta t & \cos\omega_k\Delta t \end{bmatrix} \boldsymbol{v}_k, \qquad \omega_{k+1} = \omega_k + w_{\omega,k}, \end{aligned} \tag{7.3}
$$

so speed is preserved by construction and the only thing wandering is the turn rate [184]. For a car or a fixed-wing aircraft this is the difference between a filter that cuts every corner and one that follows it.

The catch is visible in eq. (7.3): $\omega$ sits in a denominator. Straight-line motion, which is most motion, drives $\omega \to 0$ and the position update to $0/0$. The limits are well-behaved, $\sin(\omega\Delta t)/\omega \to \Delta t$ and $(1-\cos\omega\Delta t)/\omega \to 0$, so the fix is either a series expansion below a threshold or an explicit switch to eq. (7.1). Implement one of them deliberately.

> **Warning: The turn-rate singularity fails quietly**
>
> Near zero turn rate, floating point rarely throws. It returns a plausible position and a quietly wrong covariance, and the gate of section 6.7 starts rejecting good fixes on long straights. Test at exactly zero turn rate.

## 7.2.4 Road Vehicles: the Kinematic Bicycle

> **Key Idea**
>
> A car cannot move sideways, so a model that knows it removes a direction of error for free. The bicycle model turns speed and steering into turn rate. It breaks when the tyres slide, yet still detects that moment.

A car is the first platform in this catalogue whose model encodes a physical impossibility rather than a tendency. A wheeled vehicle cannot move sideways, and that non-holonomic constraint is information the kinematic models above simply throw away. Collapsing the two axles onto a single track gives the kinematic bicycle model, referenced here at the rear axle,

$$
\dot{x} = v\cos\psi, \qquad \dot{y} = v\sin\psi, \qquad \dot{\psi} = \frac{v}{L}\tan\delta, \tag{7.4}
$$

with heading $\psi$, wheelbase $L$, steering angle $\delta$, and the input $\boldsymbol{u} = (v, \delta)$ taken from the vehicle’s own wheel-speed and steering sensors [164]. Two properties make this the workhorse of vehicle state estimation. The heading rate falls out of geometry rather than being estimated, and the lateral velocity is structurally zero, so a whole degree of freedom of error is removed instead of being tuned away.

The model is a low-speed, low-lateral-acceleration approximation, and it is worth knowing which way it breaks. It assumes the wheels roll without slipping, so it degrades as tyre forces approach their limit, in hard cornering, on loose or wet surfaces, and under aggressive manoeuvring where a dynamic model that carries slip angles is the honest choice [250]. The limit has been quantified, and it is worth carrying in its own terms rather than as an adjective: the kinematic model stops producing feasible trajectories once lateral acceleration exceeds about half of what the tyres can deliver, $a_y \le 0.5\,\mu g$ with $\mu$ the tyre-road friction coefficient. The threshold is a property of the *surface*, not of the model.

> **Example: Where the bicycle model stops on dry and wet roads**
>
> Dry asphalt is usually quoted at $\mu = 0.7$ to $0.9$, so the limit there is a bit under half a $g$. A wet or icy road lowers it in proportion, just when a driver is most likely to ask for lateral acceleration.

That names what $\boldsymbol{Q}$ is absorbing here: the sideslip the no-slip assumption denies, a quantity that is genuinely negligible in ordinary driving and grows without bound as the tyres approach their limit. A process noise tuned on a motorway is describing a different car from the one cornering hard on a wet road.

Beyond that limit is where the model’s most widespread deployment probably does its work, and it uses the model the other way round: not to predict the car, but to detect the moment the car stops behaving like one. The logic is the innovation test of section 6.7 in another costume: a prediction, a measurement, and a gate on their difference.

Electronic stability control (ESC), fitted to nearly every new light vehicle built for the United States since September 2011, is that test running in production with the single-track model as the prediction. It reads the steering angle and the wheel speeds, which are this section’s $\boldsymbol{u}$, and forms the yaw rate the driver asked for with the steady-state form [255, Section 8.2.3],

$$
\dot{\psi}_{\mathrm{ref}} = \frac{v\,\delta}{L\,\bigl(1 + (v/v_{\mathrm{ch}})^{2}\bigr)},
$$

with $v_{\mathrm{ch}}$ a calibrated characteristic speed, so the reference falls below the kinematic rate of eq. (7.4) as speed rises. A gyroscope supplies the measurement, the actual yaw rate. When the residual, measured minus reference, exceeds a threshold, the tyres are slipping, and ESC brakes one wheel to drive it back: the inside rear when the measured magnitude falls short (understeer), the outside front when it overshoots (oversteer). It also bounds the estimated sideslip.

The reference itself needs a ceiling. No yaw rate above $\mu g / v$ is achievable and $\mu$ is unknown, so ESC clips the reference at $|a_y|/v$ plus a margin, since a car already delivering $|a_y|$ has at least that much grip. A lateral accelerometer supplies $|a_y|$, and because it reads specific force (eq. (1.2)), a banked road leaks gravity into that reading [106, 189, 255]. So ESC idles in ordinary driving and acts near the limit of grip, which lies past $0.5\,\mu g$: a model wrong beyond a limit still tells you the limit was crossed. The system shipped in 1995 and became standard on a compact car after a 1997 rollover in a magazine’s evasive-manoeuvre test [186, 228, 255, 264, 324, 325].

The constraint pays even when no steering signal is available, which is the part practitioners usually miss. Simply telling the filter that lateral and vertical velocity in the vehicle body frame are zero, and treating those as measurements with a small covariance, aids an inertial navigation system enough to bound errors that would otherwise grow unchecked [68]. The lateral half is the safer one. The vertical half is wrong by the slope of the road and by any tilt in the mounting (section 7.4.3).

> **Practice note**
>
> First check what the platform already knows. The no-sideways assertion is free, sensorless, and independent of every inertial error, so try it before a more elaborate estimator. A bus wheel speed comes next, worth far more against a bad filter state than a good one (section 7.4).

## 7.2.5 Two-Wheeled and Differential-Drive Robots

The differential-drive robot is the cleanest teaching case in the catalogue because the input is unambiguous and the failure mode is a single physical effect. Two independently driven wheels of radius $r$ on a track of width $b$ give the unicycle form directly:

$$
v_k = \frac{r}{2}\left(\omega_{R,k} + \omega_{L,k}\right), \qquad \dot{\psi}_k = \frac{r}{b}\left(\omega_{L,k} - \omega_{R,k}\right), \tag{7.5}
$$

with wheel rates $\omega_R$ and $\omega_L$ read from encoders, feeding the same kinematics as eq. (7.4) [317]. The order of the difference is fixed by the book’s frames rather than by taste: with the navigation frame North-East-Down, yaw is positive to the right (section 1.4.2), so a faster *right* wheel turns the robot left and must produce a *negative* yaw rate.

> **Pitfall**
>
> Much mobile-robotics literature uses a $z$-up frame, yaw positive left, and writes $\omega_R - \omega_L$; mixing the conventions is a sign error that survives every unit check.

The heading comes from a difference of two similar numbers, which is the structural weakness: a small relative error between the wheels integrates directly into heading, and heading error integrates into position.

Wheel slip is the dominant real-world error, and it is worse than noise because it is not zero-mean, which makes it precisely the thing $\boldsymbol{Q}$ cannot absorb. A slipping wheel reports motion that did not happen, always in the same direction.

> **Field Note: Calibrate the wheels, do not read them off the drawing**
>
> Unequal effective wheel radii and an imprecise track width bias every estimate repeatably, so calibrate them on a closed-path test, not from the drawing [37].

Odometry is trustworthy over short distances and needs an absolute reference over long ones, which is the same lesson the rest of this book keeps arriving at from different directions.

## 7.2.6 Quadrotors

A quadrotor is nearly a double integrator whose only actuation is a thrust along one body axis plus the attitude that points it. In the book’s frames, with the navigation frame North-East-Down and the body frame Forward-Right-Down (section 1.2), thrust of magnitude $T$ acts along the negative body $z$ axis and the translational dynamics are

$$
\dot{\boldsymbol{p}}^{\mathrm{n}} = \boldsymbol{v}^{\mathrm{n}}, \qquad \dot{\boldsymbol{v}}^{\mathrm{n}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\,\boldsymbol{f}^{\mathrm{b}} + \boldsymbol{g}^{\mathrm{n}}, \qquad \boldsymbol{f}^{\mathrm{b}} = -\frac{T}{m}\,\boldsymbol{e}_3 - \frac{1}{m}\boldsymbol{K}\boldsymbol{v}^{\mathrm{b}}, \tag{7.6}
$$

where $\boldsymbol{f}^{\mathrm{b}}$ is the specific force the accelerometer actually measures, $\boldsymbol{g}^{\mathrm{n}} = (0,0,+g)$, and $\boldsymbol{K}$ collects the first-order rotor-drag coefficients [204].

Equation (7.6) carries a consequence that corrects a claim this section would otherwise have made. Because thrust has no horizontal body component, the horizontal entries of $\boldsymbol{f}^{\mathrm{b}}$ are, to first order, proportional to the horizontal body velocity through $\boldsymbol{K}$. The accelerometer is therefore not blind to velocity on a multirotor: rotor drag makes horizontal velocity partially observable from inertial data alone, and estimators built on exactly this effect recover velocity and tilt without any external reference [311, 312]. The honest statement is not that an unaided quadrotor cannot dead-reckon. It is that its observability depends on an aerodynamic coefficient that varies with airspeed, propeller condition, and battery state, so the model is only as good as that coefficient and degrades in exactly the aggressive flight where it is needed most. So $\boldsymbol{Q}$ here is absorbing the drift of that coefficient away from whatever value was assumed, plus the unmodelled aerodynamics the first-order drag term leaves out. Both scale with airspeed, which means a process noise that is honest in a hover is optimistic in fast forward flight.

## 7.2.7 Pedestrians: Step-Based Models

> **Key Idea**
>
> A step model counts steps, gives each a length, and moves along the heading, so error grows with distance, not time. Counting is easy; step length depends on the person; heading, which comes from the attitude filter, carries most of the error.

Pedestrian dead reckoning (PDR) deserves its place here as a motion model rather than as a positioning system. Walking is periodic, and that periodicity supplies something no vehicle model has: a natural quantum of motion. Rather than integrating acceleration, a step-based model detects each step, assigns it a length, and advances position along the current heading,

$$
\boldsymbol{p}_{k+1} = \boldsymbol{p}_k + \ell_k \begin{bmatrix} \cos\psi_k \\ \sin\psi_k \end{bmatrix}, \qquad \ell_k = K\sqrt[4]{a_{\max,k} - a_{\min,k}}, \tag{7.7}
$$

in the horizontal plane of the navigation frame, where the step-length relation shown is the widely-used empirical form based on the range of vertical acceleration within the step, with $K$ a constant that later practice calibrates per subject [157, 339]. The structural advantage is decisive: error grows per step, which is to say per unit distance, rather than quadratically in time as double integration does. The structural disadvantage is equally clear. Position accuracy is now hostage to heading, because a step of the right length in the wrong direction is a full-length error.

The three components fail in different ways and are best treated as three separate problems.

*Step detection* is the easy one, and the literature has converged.

> **Result: Step detection in a published comparison**
>
> Across many subjects and placements, simple methods are hard to beat: thresholding the standard deviation of acceleration magnitude to detect walking, and windowed peak detection to count, give step-count errors of a few percent when tuned [39]. That is a count error on tuned walking data, not a distance error.

*Step length* is the hard one, and it is where the honest practitioner spends time. Empirical relations like eq. (7.7) are fitted, not derived, so their constants are subject-specific and their accuracy degrades away from the walking speed they were fitted at, badly at both unusually slow and unusually fast gaits [130]. This is the first appearance of a theme that section 8.6 turns into a measurement discipline: models of human motion are speed-dependent, and evaluating them at one speed tells you very little about another.

Two families of step-length relation are in use and they are worth telling apart, because a practitioner will meet both. Equation (7.7) belongs to the family driven by the acceleration signal within the step. The other is linear in cadence, taking step length as an affine function of step frequency with coefficients fitted per subject [146], which is attractive because cadence is the most reliably measured quantity in the entire pipeline: it survives a badly-scaled accelerometer and a mediocre carry position, both of which corrupt an acceleration range. Neither family dominates the other in practice, and both are dominated by the same term. Step length varies by tens of percent between people, so obtaining the per-subject constant matters more than choosing between the relations, and the pedestrian-localization literature surveys the relations and the calibration problem side by side for that reason [123].

Read this model’s $\boldsymbol{Q}$ in that light, because it is the one place in the catalogue where the honest answer is that process noise cannot do the job alone. What it has to absorb is dominated by step-length error, and an uncalibrated per-subject constant is not the zero-mean nuisance a process noise is built for: it is a systematic scale error pushing every step the same way. A variance can widen the envelope around that, but it cannot centre it. Section 8.6 therefore reports scale separately from spread rather than letting one number stand for both.

*Heading* is where the errors actually come from, and it is not this chapter’s to solve. It belongs to the attitude filter of chapter 4, with all the magnetic-disturbance caveats of chapter 2 attached.

Foot-mounted installations are a special case worth naming because they change the arithmetic entirely. A sensor on the foot is stationary once per stride, and that known-zero velocity can be fed to the filter as a measurement, which bounds velocity error instead of letting it accumulate. The mechanics belong to the zero-velocity work already cited in sections 2.3.1 and 6.10; what matters here is the modelling consequence. Rest is not a nuisance regime to be survived. It is the most informative moment in the whole gait cycle, and a motion model that cannot recognize it is discarding its best measurement. Section 8.6 turns that observation into a metric.

> **Practice note**
>
> Over a fraction of a stride a foot’s displacement measures gait phase, not travel. On one walk, sweeping the span that *differences* a foot-mounted reference velocity from a quarter second to two seconds moves the same constant-velocity baseline threefold at the ninetieth percentile. Read velocity from the tracker and the span stops being a knob. Report the span that builds labels and reference states (section 8.6).

## 7.2.8 What the Catalogue Actually Scores

> **Key Idea**
>
> On walking the simple models score about the same, constant velocity first by a hair. Rankings can depend on what the models were fed, so fix that first. When the platform does what a model forbids, the models separate, and accuracy proves distinct from honesty.

A catalogue invites a ranking, so here is one, measured rather than argued. Table 7.1 runs the input-free kinematic rungs of this section (constant velocity, constant acceleration, three tunings of the Gauss-Markov family, and inertial dead reckoning) over the same $1775$ one-second windows of the book’s pedestrian corpus, each one predicting the next second of displacement from the same starting state. The platform models are absent for a reason worth naming: the bicycle, differential-drive, and quadrotor rungs all need a control input the pedestrian corpus does not publish, the step-based model advances on detected steps rather than on a fixed one-second window, and the coordinated turn is scored on the car segment of fig. 7.2, where its distinguishing state is visible, and in the model bank of section 7.3.2, where it turns out not to be. The result is not the ordering most readers would guess, including the one this book guessed: the models bunch.

> **Result: Six models within five centimetres**
>
> All six real models land between $0.31$ and $0.36\,\mathrm{m}$ at the median, a five-centimetre spread. Constant velocity leads too narrowly to build on. Only predicting no motion stands apart, at $1.30\,\mathrm{m}$: the cost of having no model.

Why they bunch is the useful part, and it took a corrected experiment to see it: every rung in table 7.1 starts from the tracker’s own velocity estimate, not from one differenced off the reference trajectory.

> **Warning: A ranking can be an artifact of what the models were fed**
>
> Fed starting states from the reference trajectory, constant velocity scored about $0.10\,\mathrm{m}$ and constant acceleration about $1.62$, more than fifteen to one. That hierarchy was an artifact: the velocity was differenced from the reference over a full stride, which no deployed filter has, while the acceleration was differenced over a fraction of a stride and measured gait phase (section 7.2.7). Fed the tracker’s smooth, causal velocity, the hierarchy disappears.

Two readings survive that correction, and they are the ones worth carrying. First, on near-constant-velocity walking the extra states genuinely buy nothing: they cost a little accuracy and a lot of state, which is the argument for starting at constant velocity that section 7.3.1 makes on other grounds. Second, and more important for anyone about to run a comparison of their own, the ranking of a model catalogue can be an artifact of what the models were fed. Decide that before you read the column.

The bunching is a property of the motion, not of the models. Figure 7.2 runs the same catalogue over six seconds of a real car through a sustained turn, and there the rungs separate by tens of metres, because what a model assumes only shows when the platform does something the assumption forbids. The figure carries a second finding that the table cannot: a model can be wrong about the motion and wrong about how wrong it is, and those are independent failures.

> **Result: Accurate is not the same as honest: the car in a turn**
>
> Under the gate of section 6.7, constant velocity and the coordinated turn land inside the $95\%$ ellipse; Gauss-Markov and the bicycle land outside the $99\%$ one. The best-tracking and worst-tracking rungs on this one six-second horizon are both refuted, so accuracy does not order calibration. The coordinated turn’s containment is no pass: a two-dimensional one-sigma ellipse holds only $39\%$ of the probability.

The covariance failure is the harder one to catch, because the covariance is the only instrument a filter has for noticing that its model has left the road, and a model that is accurate today and over-confident about it is the one that will hurt you on the day it stops being accurate.

![A motion model is an assumption about what happens next, and the assumption is visible.](../img/07_classical_zoo.svg)

**Figure 7.2.** A motion model is an assumption about what happens next, and the assumption is visible. One measured car segment through a sustained turn, propagated open-loop over a six-second horizon by constant velocity, the Gauss-Markov acceleration model, the coordinated-turn model, and the kinematic bicycle model, each with its own growing one-sigma envelope. The model that reads the car’s own steering and wheel speed stays with the path; the generic ones leave it. The envelopes are the second reading, and it is the harsher one, because it does not rank the models the way the paths do. Scored in Mahalanobis distance against each model’s own final envelope, the four rungs end at $1.6$ (constant velocity), $5.3$ (Gauss-Markov), $3.9$ (bicycle), and $0.96$ (coordinated turn). Judged by the gate this book already uses (section 6.7), constant velocity and the coordinated turn fall inside the $95\%$ ellipse while the Gauss-Markov and bicycle rungs fall outside the $99\%$ one. So neither ranking predicts the other: the model that tracked the road best and the model that wandered furthest are both among those confidently wrong about their own error, while constant velocity misses the path by a wide margin and says so, and the bicycle misses by little and claims to have missed by less. Being accurate and being honest about your accuracy are separate properties, and this figure separates them. Read the coordinated turn’s containment carefully rather than as a pass, since a two-dimensional one-sigma ellipse holds only $39\%$ of the probability, so landing inside it is an ordinary draw rather than evidence of a calibrated envelope. All four start from the tracker’s own state rather than from the reference, $1.60\,\mathrm{m}$ away at the horizon start, and that offset is the floor beneath every error drawn. The reference is the dataset’s vision-aided pose, a pseudo-truth rather than a survey-grade one. Source: `book/figures/07_classical_zoo.py`.

**Table 7.1.** The input-free kinematic rungs over the same windows, fed the same thing. One-second predictions on the book’s pedestrian corpus, six tracks by two walkers, $1775$ non-overlapping windows, with each model given the tracker’s own velocity estimate at the window start rather than a difference of the reference trajectory. The section’s platform models are not scored here: each needs a control input a pedestrian corpus does not publish, and the step-based model advances on detected steps rather than on a fixed window. The standing-still column is the *hallucinated path length*, the rate at which a model invents displacement, measured over the $193$ windows in which the reference says the platform was not moving; it is one of two standing-still scalars that must be read together, and section 8.6.2 defines both, along with the scale ratio in the last column (predicted distance over true distance, pooled across tracks). That section scores these same rungs on a narrower span, so check which span a number comes from before setting one against another. The first row is not a competitor: it is what happens when the model predicts nothing, and it is here because it is the only rung with a structural guarantee at rest.

| Model | P50 (m) | P90 (m) | Still drift (m/min) | Scale ratio |
| --- | --: | --: | --: | --: |
| Predict nothing | $1.30$ | $1.52$ | $0.00$ | – |
| Constant velocity | $0.31$ | $0.93$ | $5.94$ | $1.048$ |
| Gauss-Markov, $\tau = 0.5\,\mathrm{s}$ | $0.33$ | $0.95$ | $5.94$ | $1.058$ |
| Gauss-Markov, $\tau = 2\,\mathrm{s}$ | $0.33$ | $0.98$ | $6.15$ | $1.064$ |
| Constant acceleration | $0.34$ | $1.00$ | $6.31$ | $1.068$ |
| Gauss-Markov, $\tau = 10\,\mathrm{s}$ | $0.34$ | $1.00$ | $6.27$ | $1.067$ |
| Inertial dead reckoning | $0.36$ | $1.08$ | $6.72$ | $1.098$ |

> **Code Pointer**
>
> Every model here ships behind one interface in `book/code/sim/motion.py`: predict step, Jacobian, process-noise builder. The tracker of chapter 6 takes one as a constructor argument, so swapping models is one line and sections 7.3 and 8.6 are reproducible.

## References

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[37] J. Borenstein and Liqiang Feng. Measurement and correction of systematic odometry errors in mobile robots. *IEEE Transactions on Robotics and Automation*, 12(6):869–880, 1996. doi: [10.1109/70.544770](https://doi.org/10.1109/70.544770).

[39] Agata Brajdic and Robert Harle. Walk detection and step counting on unconstrained smartphones. In *Proceedings of the 2013 ACM International Joint Conference on Pervasive and Ubiquitous Computing (UbiComp ’13)*, pages 225–234, 2013. doi: [10.1145/2493432.2493449](https://doi.org/10.1145/2493432.2493449).

[68] G. Dissanayake, S. Sukkarieh, E. Nebot, and H. Durrant-Whyte. The aiding of a low-cost strapdown inertial measurement unit using vehicle model constraints for land vehicle applications. *IEEE Transactions on Robotics and Automation*, 17(5):731–747, 2001. doi: [10.1109/70.964672](https://doi.org/10.1109/70.964672).

[106] Johannes Graber. Driving stability controller with coefficient of friction dependent limitation of the reference yaw rate. US Patent 5,671,143, assigned to ITT Automotive Europe GmbH; filed 7 June 1995, granted 23 September 1997, 1997. URL <https://patents.google.com/patent/US5671143>.

[123] Robert Harle. A survey of indoor inertial positioning systems for pedestrians. *IEEE Communications Surveys & Tutorials*, 15(3):1281–1293, 2013. doi: [10.1109/SURV.2012.121912.00075](https://doi.org/10.1109/SURV.2012.121912.00075).

[130] Ngoc-Huynh Ho, Phuc Truong, and Gu-Min Jeong. Step-detection and adaptive step-length estimation for pedestrian dead-reckoning at various walking speeds using a smartphone. *Sensors*, 16(9):1423, 2016. doi: [10.3390/s16091423](https://doi.org/10.3390/s16091423).

[146] A. R. Jiménez, F. Seco, C. Prieto, and J. Guevara. A comparison of pedestrian dead-reckoning algorithms using a low-cost MEMS IMU. In *2009 IEEE International Symposium on Intelligent Signal Processing (WISP)*, pages 37–42, 2009. doi: [10.1109/WISP.2009.5286542](https://doi.org/10.1109/WISP.2009.5286542).

[157] Itzik Klein. Pedestrian inertial navigation: An overview of model and data-driven approaches. *Results in Engineering*, 25:104077, 2025. doi: [10.1016/j.rineng.2025.104077](https://doi.org/10.1016/j.rineng.2025.104077). Preprint [arXiv:2407.21676](https://arxiv.org/abs/2407.21676).

[164] Jason Kong, Mark Pfeiffer, Georg Schildbach, and Francesco Borrelli. Kinematic and dynamic vehicle models for autonomous driving control design. In *2015 IEEE Intelligent Vehicles Symposium (IV)*, pages 1094–1099, 2015. doi: [10.1109/IVS.2015.7225830](https://doi.org/10.1109/IVS.2015.7225830).

[184] X. Rong Li and V. P. Jilkov. Survey of maneuvering target tracking. part I: Dynamic models. *IEEE Transactions on Aerospace and Electronic Systems*, 39(4):1333–1364, 2003. doi: [10.1109/TAES.2003.1261132](https://doi.org/10.1109/TAES.2003.1261132).

[186] E. K. Liebemann, K. Meder, J. Schuh, and G. Nenninger. Safety and performance enhancement: The Bosch electronic stability control (ESP). SAE Technical Paper 2004-21-0060, SAE International, 2004. URL <https://saemobilus.sae.org/content/2004-21-0060/>. Convergence International Congress & Exposition on Transportation Electronics, Detroit, MI.

[189] William Chin-Woei Lin, Youssef Ahmed Ghoneim, David Michael Sidlosky, Hsien Heng Chen, and Yuen-Kwok Chin. Vehicle yaw rate control with yaw rate command limiting. US Patent 6,175,790 B1, assigned to General Motors Corporation; filed 24 August 1998, granted 16 January 2001, 2001. URL <https://patents.google.com/patent/US6175790>.

[204] Robert Mahony, Vijay Kumar, and Peter Corke. Multirotor aerial vehicles: Modeling, estimation, and control of quadrotor. *IEEE Robotics & Automation Magazine*, 19(3):20–32, 2012. doi: [10.1109/MRA.2012.2206474](https://doi.org/10.1109/MRA.2012.2206474).

[228] National Highway Traffic Safety Administration. Federal motor vehicle safety standards; electronic stability control systems; controls and displays. Final rule, Federal Register 72(66):17236–17322, 6 April 2007, Docket No. NHTSA-2007-27662, 2007. URL <https://www.federalregister.gov/documents/2007/04/06/07-1649/federal-motor-vehicle-safety-standards-electronic-stability-control-systems-controls-and-displays>.

[250] Philip Polack, Florent Altché, Brigitte d’Andréa Novel, and Arnaud de La Fortelle. The kinematic bicycle model: A consistent model for planning feasible trajectories for autonomous vehicles? In *2017 IEEE Intelligent Vehicles Symposium (IV)*, pages 812–818, 2017. doi: [10.1109/IVS.2017.7995816](https://doi.org/10.1109/IVS.2017.7995816).

[255] Rajesh Rajamani. *Vehicle Dynamics and Control*. Mechanical Engineering Series. Springer, New York, 2 edition, 2012. doi: [10.1007/978-1-4614-1433-9](https://doi.org/10.1007/978-1-4614-1433-9).

[264] Robert Bosch GmbH. Staying on track: Milestones from 25 years of ESP at Bosch. Bosch press release 10752, 19 May 2020, 2020. URL <https://www.bosch-presse.de/pressportal/us/en/press-release-10752.html>.

[299] Robert A. Singer. Estimating optimal tracking filter performance for manned maneuvering targets. *IEEE Transactions on Aerospace and Electronic Systems*, AES-6(4):473–483, 1970. doi: [10.1109/TAES.1970.310128](https://doi.org/10.1109/TAES.1970.310128).

[311] James Svacha, Kartik Mohta, Michael Watterson, Giuseppe Loianno, and Vijay Kumar. Inertial velocity and attitude estimation for quadrotors. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1–9, 2018. doi: [10.1109/IROS.2018.8593616](https://doi.org/10.1109/IROS.2018.8593616).

[312] James Svacha, Giuseppe Loianno, and Vijay Kumar. Inertial yaw-independent velocity and attitude estimation for high-speed quadrotor flight. *IEEE Robotics and Automation Letters*, 4(2):1109–1116, 2019. doi: [10.1109/LRA.2019.2894220](https://doi.org/10.1109/LRA.2019.2894220).

[317] Sebastian Thrun, Wolfram Burgard, and Dieter Fox. *Probabilistic Robotics*. Intelligent Robotics and Autonomous Agents. MIT Press, Cambridge, MA, 2005. ISBN 978-0-262-20162-9.

[324] Anton T. van Zanten. Bosch ESP systems: 5 years of experience. SAE Technical Paper 2000-01-1633, SAE International, 2000. <https://doi.org/10.4271/2000-01-1633>

[325] Anton T. van Zanten, Rainer Erhardt, and Georg Pfaff. VDC, the vehicle dynamics control system of Bosch. SAE Technical Paper 950759, SAE International, 1995. <https://doi.org/10.4271/950759>

[339] Harvey Weinberg. Using the ADXL202 in pedometer and personal navigation applications. Analog Devices Application Note AN-602, Rev. 0, 2002. URL <https://www.analog.com/media/en/technical-documentation/application-notes/513772624an602.pdf>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Classical Motion Models", Section 7.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-classical-motion-models/

```bibtex
@incollection{mohamed2026nvmt-7-2-the-classical-motion-models,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Classical Motion Models}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {256--266},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-classical-motion-models/}
}
```

## For AI agents

- What this is: Section 7.2 of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-classical-motion-models/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-classical-motion-models/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
