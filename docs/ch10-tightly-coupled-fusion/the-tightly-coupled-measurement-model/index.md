# 10.2 The Tightly-Coupled Measurement Model

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 398 to 403.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/>

> **Key Idea**
>
> A tight filter stops solving for position. It predicts each satellite’s pseudorange and Doppler from its own estimate, so each satellite gives one scalar residual. The receiver clock becomes two new states, carried in metres, with noise read off the oscillator’s Allan curve.

Equation (6.4) handed the loosely-coupled filter a position and asked it to compare that against its own prediction. The receiver had already done the hard part. It had decided which satellites to believe, solved for its own clock, and reduced everything it knew to three numbers. A tightly-coupled filter asks for the epoch before that reduction.

What arrives instead is a list, one entry per satellite the receiver is tracking. Each entry carries a pseudorange, a Doppler measurement, a carrier-to-noise density ratio, and an identifier for the satellite it came from. The navigation data arrives separately and far more slowly, and you need it to work out where that satellite was when it transmitted. Chapter 5 built every one of those quantities. What is new here is what the filter does with them.

**The pseudorange becomes a prediction.** Start with eq. (5.1). In chapter 5 that equation was something to *solve*: count the unknowns, gather at least four satellites, iterate (section 5.2.3). In a filter it is something to *predict*. The filter already holds an estimate of where it is and of what its clock is doing. So for any satellite whose position it can compute, it can say what the pseudorange ought to be. It subtracts that from what the receiver actually measured and hands the difference to the correction step, exactly as section 4.2.4 set it out. The Kalman recursion does not change. What changes is that a single satellite now produces a single scalar residual, where before the entire epoch produced one position [110].

**Doppler is the second observable, and it is easy to undervalue.** A moving receiver sees each satellite’s carrier shifted in frequency, and that shift measures how fast the range to that satellite is changing. So a Doppler residual constrains velocity along the line of sight, and the rate at which the receiver’s clock is running fast or slow [110]. It says nothing directly about position. That difference matters when the sky is poor. The pseudoranges degrade through multipath and non-line-of-sight reception long before the Doppler measurements do, because a reflected path corrupts a range far more readily than it corrupts a rate of change. A tightly-coupled filter in a hard environment often ends up trusting the Doppler measurements more than the ranges they came with.

![What a tightly-coupled filter measures against. Each satellite contributes one scalar pseudorange. Its prediction is the geometric range from the filter’s current position estimate to the satellite’s computed position, plus the receiver’s clock term.](../img/09_measurement.svg)

**Figure 10.2.** What a tightly-coupled filter measures against. Each satellite contributes one scalar pseudorange. Its prediction is the geometric range from the filter’s current position estimate to the satellite’s computed position, plus the receiver’s clock term. The unit vector along that range is the line of sight of eq. (10.1). It is the only geometry the measurement row needs: the annotated vector is what becomes a row of the Jacobian in eq. (10.4). Compare eq. (6.4), where the receiver had already reduced all of this to three numbers. Source: `book/figures/09_measurement.py`.

**Both residuals hang on one piece of geometry.** That geometry is the unit vector pointing from the receiver to the satellite, the line of sight. Section 5.2.3 built it for the snapshot fix (eq. (5.2)). It is restated here because the filter relinearizes it about its own estimate every epoch:

$$
\mathring{\boldsymbol{u}}^{\mathrm{e}}_k \;=\; \frac{\boldsymbol{p}^{\mathrm{e}}_k - \hat{\boldsymbol{p}}^{\mathrm{e}}} {\bigl\lVert \boldsymbol{p}^{\mathrm{e}}_k - \hat{\boldsymbol{p}}^{\mathrm{e}} \bigr\rVert} , \tag{10.1}
$$

built from the satellite position $\boldsymbol{p}^{\mathrm{e}}_k$ that the navigation data gives us and the filter’s own current position estimate. Figure 10.2 draws the whole arrangement. Because the geometry depends on the estimate, this is a nonlinear measurement.

One frame error deserves a warning, because it produces a track that looks plausible and is quietly wrong. Satellite positions and eq. (5.1) live in the Earth-centered Earth-fixed frame (section 5.2.4). This book’s tracker runs in a local North-East-Down tangent frame anchored at a reference point (section 6.4). The line of sight therefore has to be rotated before it can meet the state, $\mathring{\boldsymbol{u}}^{\mathrm{n}}_k = \boldsymbol{C}_{\mathrm{e}}^{\mathrm{n}}\,\mathring{\boldsymbol{u}}^{\mathrm{e}}_k$. Skipping that rotation does not produce an obvious failure. It produces a filter that is subtly wrong, in a direction that changes as you drive across the map.

> **Field Note: The Sagnac correction, or why the satellite is not where the data says**
>
> The navigation data gives a satellite’s position at the instant it transmitted. The signal then flies for something like seventy milliseconds, and the Earth-fixed frame keeps rotating. So that position sits in the *transmission* epoch’s frame, not in the receiver’s *reception* epoch’s frame. The Sagnac correction fixes this. It is far too large to sit inside a meter-level error budget [110]; section 5.2.4 separated the two frames.

> **Field Note: Where the satellite positions come from**
>
> The filter does not compute the orbits behind eq. (10.1); it reads them. The broadcast message carries orbital parameters per satellite, valid for a couple of hours. The correction services of section 5.4 deliver the same more accurately. Treat the ephemeris as an *input*, like a calibration constant. Is there one for every tracked satellite? How old is it? What happens when it goes stale (section 10.9)?

Equation (10.1) is the geometry that every row of the measurement Jacobian is built from. The rest of this section assembles those rows and shows what the receiver’s own clock contributes to them.

**Two new states, carried in metres.** Equation (5.1) named the receiver clock bias $c\,\delta t$, and a filter that predicts a pseudorange has to predict that term too. It is not a nuisance to be eliminated. It is a state. It is two states, in fact: the bias itself and the rate at which it is changing, since a quartz oscillator does not sit at a fixed offset but runs steadily fast or slow. So the fifteen error states of eq. (6.2) become seventeen,

$$
\delta\boldsymbol{x} = \big[\,\delta\boldsymbol{p};\;\; \delta\boldsymbol{v};\;\; \delta\boldsymbol{\theta};\;\; \delta\boldsymbol{b}_g;\;\; \delta\boldsymbol{b}_a;\;\; \deltab_{\mathrm{clk}};\;\; \deltad_{\mathrm{clk}}\,\big] \in \mathbb{R}^{17}, \tag{10.2}
$$

where $b_{\mathrm{clk}}$ is the clock bias and $d_{\mathrm{clk}}$ the clock drift.

Both are scaled by the speed of light, so they are carried in metres and metres per second rather than in seconds. The choice is presentational, but it has practical consequences. The measurement is a range, so a clock state already in range units makes the corresponding entry of the measurement matrix exactly one, with no unit conversion buried in it. It also puts the clock block of $\boldsymbol{P}$ on the same scale as the position block. A human can then read a covariance dump, and the numbers do not span twenty orders of magnitude. A clock bias of thirty metres and a position uncertainty of three metres can be compared at a glance. A clock bias of $10^{-7}$ seconds cannot.

Two states is the count for one constellation. A receiver tracking several needs more, because each constellation keeps its own system time (chapter 5) and the receiver’s offset against each is a separate unknown. The usual arrangement is one bias state per constellation with a single shared drift. The offsets differ, but the oscillator running fast or slow is one physical thing [47]. So the state grows by one per constellation rather than by two.

**The clock’s process model, from the oscillator’s own noise curve.** The bias integrates the drift, and both are driven by noise, so the clock block propagates as a two-state integrator: $\dot{b_{\mathrm{clk}}} = d_{\mathrm{clk}} + w_b$ and $\dot{d_{\mathrm{clk}}} = w_d$. The two driving noises are not the same physical effect. One is the oscillator’s short-term frequency noise, which perturbs the phase directly. The other is the slow random walk of its frequency, which makes a clock’s error grow faster than linearly over minutes. Writing $S_b$ and $S_d$ for their power spectral densities, integrating over a step $\Delta t$ gives

$$
\boldsymbol{Q}_{\mathrm{clk}} = \begin{bmatrix} S_b\,\Delta t + S_d\,\dfrac{\Delta t^{3}}{3} & S_d\,\dfrac{\Delta t^{2}}{2} \\[2ex] S_d\,\dfrac{\Delta t^{2}}{2} & S_d\,\Delta t \end{bmatrix}, \tag{10.3}
$$

Driven by $S_d$ alone, this is exactly the constant-velocity process noise of eq. (7.1), for exactly the same reason: a level-and-rate pair with white noise on the rate. The clock is a constant-velocity model running on time instead of on distance. The one term with no kinematic counterpart is $S_b\,\Delta t$ in the top-left corner, a white disturbance applied directly to the level. A constant-velocity position model has nothing there, because position is not disturbed on its own; it moves only as velocity carries it. A clock’s phase is disturbed directly, and that corner is where the oscillator’s own phase noise enters.

$S_b$ and $S_d$ come from the oscillator’s Allan curve, read exactly the way section 1.7.2 read the gyroscope’s. A clock has the same kind of noise-identification plot as an inertial sensor. A white-frequency region falls off with averaging time, a random-walk region rises again, and the two densities in eq. (10.3) are read off those two regions. Write $h_0$ and $h_{-2}$ for the coefficients those regions define. The standard two-state model then takes $S_b = c^2 h_0 / 2$ and $S_d = 2\pi^2 c^2 h_{-2}$, where the factors of $c^2$ carry the clock into the metres of eq. (10.2) [44]. So you already know how to characterize a clock: it is the Allan analysis of chapter 1 applied to a different device. The practical consequence is large. An inexpensive temperature-compensated crystal oscillator and a good oven-controlled one differ enormously in $S_d$, and section 10.3 shows where you pay for that difference.

**Assembling the row.** Everything is now in place. Take satellite $k$, with its line-of-sight direction rotated into the navigation frame as $\mathring{\boldsymbol{u}}^{\mathrm{n}}_k$. A pseudorange gets shorter as the antenna moves toward the satellite and longer as the clock bias grows, and the antenna is not at the inertial sensor but at the end of the lever arm $\boldsymbol{l}^{\mathrm{b}}$ that eq. (6.4) already introduced, so an attitude error swings it. Those three facts are the entire row. Write $\boldsymbol{h}_k$ for that row, as a column vector so that $\boldsymbol{h}_k^{\!\top}$ is the row itself, and reserve $\boldsymbol{H}$ for the stacked matrix when a whole epoch is assembled at once:

$$
\boldsymbol{h}_k^{\!\top} = \Big[\; {-}\bigl(\mathring{\boldsymbol{u}}^{\mathrm{n}}_k\bigr)^{\!\top} \;\Big|\; \boldsymbol{0}^{\!\top} \;\Big|\; \bigl(\mathring{\boldsymbol{u}}^{\mathrm{n}}_k\bigr)^{\!\top} \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\hat{\boldsymbol{q}})\,[\boldsymbol{l}^{\mathrm{b}}]_{\times} \;\Big|\; \boldsymbol{0}^{\!\top} \;\Big|\; \boldsymbol{0}^{\!\top} \;\Big|\; 1 \;\Big|\; 0 \;\Big], \tag{10.4}
$$

in the state order of eq. (10.2). The attitude block follows from the local error convention this book has used since eq. (4.12). Perturbing the attitude moves the antenna by $-\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}[\boldsymbol{l}^{\mathrm{b}}]_{\times}\delta\boldsymbol{\theta}$, and the pseudorange sees the component of that along the line of sight. If the antenna sits essentially on top of the inertial sensor, the term vanishes and the row reduces to a direction and a one. Most implementations start from that version. On a vehicle with a roof antenna and a sensor in the cabin the term does not vanish, and section 10.5 takes the lever arm further still.

The Doppler row is the same geometry one derivative up. A pseudorange rate responds to velocity along the line of sight and to the clock drift. So its row carries $-\bigl(\mathring{\boldsymbol{u}}^{\mathrm{n}}_k\bigr)^{\!\top}$ in the velocity block and a one in the $d_{\mathrm{clk}}$ column. Two smaller terms exist, and you should know you have dropped them. The line of sight itself rotates as the satellite moves. And a rotating platform sweeps the antenna around the inertial sensor at a rate that depends on the lever arm. Chapter 6 already dropped the second of those for a co-located antenna, and this chapter keeps that assumption.

**One satellite at a time.** With the rows built, you can apply them in two ways. You can stack the whole epoch into one matrix and apply it in a single update. Or you can apply the satellites one after another, each as a scalar update using its own row from eq. (10.4). The two are algebraically equivalent when the measurement noise is uncorrelated between satellites and the rows are all evaluated at the same linearization point. Both conditions matter. The first hides a detail that is easy to get wrong in code: each satellite’s residual has to be taken against the state as the earlier satellites have already left it, not against the state the epoch began with. Omit that and the two forms disagree by metres.

The second condition is a genuine difference rather than a bug. A filter that relinearizes each satellite against the already-updated state is not computing the batch update, and you should not describe the two as identical. You should not worry about it either. Measured at satellite geometry, the two differ by well under a millimetre even when the linearization point is off by a hundred metres.

The sequential form is usually preferred anyway, for two reasons. First, each update divides by a scalar, so it never forms or inverts a matrix whose size depends on how many satellites happen to be visible. Second, each satellite arrives at the filter as its own small, independently testable event, which is precisely what section 10.4 needs. The equivalence still depends on uncorrelated noise, and that condition fails as soon as measurements are differenced against each other.

Processing in sequence has one consequence you should know in advance. Each update moves the state, so a satellite is tested against a state that the earlier ones have already shifted. Rejection decisions therefore depend on the order in which the satellites are processed. This is rare, but its consequence is not proportional to its frequency. Running one drive with twenty-four random orderings of each epoch’s satellites changed the accept-and-reject decisions at a single epoch out of six hundred. Section 10.4 takes this up where it does damage, which is under a fault rather than in ordinary operation.

One way of thinking is useful well beyond this paragraph. Measurements *add*, and what they add is information. Each satellite contributes its own rank-one term, and those terms simply accumulate regardless of order or grouping. The covariance is the inverse of that accumulation, and the inversion is where the prior mixes everything together. So a statement that sounds naturally additive is almost always a statement about information. Carry it over to the covariance unchanged and a correct claim becomes a wrong one. Section 10.3 is built on exactly this distinction.

> **Code Pointer: The tightly-coupled tracker in `nvmt`**
>
> `book/code/sim/tight.py` is the loosely-coupled filter of chapter 6 plus the clock states of eq. (10.2) and one row per satellite from eq. (10.4), applied as scalar Joseph-form updates. `tests/test_tight.py` checks each block of the row against a numerical derivative. It also checks sequential against stacked updates: they are equal with the linearization point held, and different without.

> **Field Note: Differencing the clock away instead of estimating it**
>
> Subtract one satellite’s pseudorange from another’s in the same epoch and the common receiver clock term cancels. This between-satellite single differencing suits a phone, whose clock jumps when it re-synchronizes against the network. That is hard for a clock model and easy for a difference. But the differences share a reference satellite, so the measurement covariance is no longer diagonal and the one-at-a-time update of eq. (10.4) is lost.

## References

[44] Robert Grover Brown and Patrick Y. C. Hwang. *Introduction to Random Signals and Applied Kalman Filtering with MATLAB Exercises*. John Wiley & Sons, Hoboken, NJ, 4 edition, 2012. ISBN 978-0-470-60969-9.

[47] Shaozu Cao, Xiuyuan Lu, and Shaojie Shen. GVINS: Tightly coupled GNSS–visual–inertial fusion for smooth and consistent state estimation. *IEEE Transactions on Robotics*, 38(4):2004–2021, 2022. doi: [10.1109/TRO.2021.3133730](https://doi.org/10.1109/TRO.2021.3133730). Preprint [arXiv:2103.07899](https://arxiv.org/abs/2103.07899).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Tightly-Coupled Measurement Model", Section 10.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/

```bibtex
@incollection{mohamed2026nvmt-10-2-the-tightly-coupled-measurement-model,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Tightly-Coupled Measurement Model}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {398--403},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/}
}
```

## For AI agents

- What this is: Section 10.2 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
