# 4.1 The Attitude Problem: From Calibrated Signals to Orientation

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 141 to 145.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/the-attitude-problem/>

> **Key Idea**
>
> Attitude is the full orientation of the device: heading plus two tilt angles. No single sensor gives it cleanly. The gyroscope is smooth but drifts; gravity and the magnetic field are absolute but noisy, so a filter blends them.

*Attitude* is the orientation of the body frame relative to the navigation frame, the rotation $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ that section 1.2 defined and that carries a body-frame vector into the navigation frame. Knowing it is what lets you take a measurement born in the sensor’s own axes and say what it means in the world: which way is north, how steep is the slope, where does forward point. Attitude is a strict superset of heading. Heading is one number, the rotation about the vertical axis; attitude is the full three-degree-of-freedom orientation, heading plus the two tilt angles, roll and pitch.

No single sensor hands you clean attitude, which is the whole reason a filter exists. Each of the three sensors is strong exactly where the others are weak. The gyroscope measures angular rate, and integrating it gives a smooth short-term orientation, but the bias and noise of section 1.4.3 make that integral drift without bound (section 1.5): trustworthy over seconds, useless over minutes. The accelerometer measures specific force, which at rest is the gravity direction, and gravity fixes roll and pitch absolutely, but it says nothing about heading and is corrupted the instant the device accelerates (section 1.3.2). The magnetometer measures the field, whose horizontal part points at magnetic north and fixes heading (section 1.6.3), but it is noisy and, indoors, routinely swamped by disturbance (section 1.6.6). The gyroscope is good in the short term and bad in the long term; the accelerometer and magnetometer are noisy in the short term but absolute in the long term. An attitude filter is the machine that blends them so each covers the other’s weakness. Before the filter, though, there is a simpler question with a clean answer, and it is the right place to start: if you had every sensor direction at one instant, what is the best orientation? That is Wahba’s problem, and the filter is what you build once the answer has to arrive over time.

## 4.1.1 The Wahba Problem: Attitude from a Set of Vector Pairs

> **Key Idea**
>
> Attitude is always measured against directions you already know, such as gravity and magnetic north. One known direction fixes the tilt; a second, non-parallel one fixes the heading too. Solving for the best rotation at one instant is Wahba’s problem.

Strip the problem to its core. At one instant you measure several directions in the body frame, the gravity direction from the accelerometer and the field direction from the magnetometer, and you know what each of those directions *should* be in the navigation frame: gravity points down, the field points north and dips by the local inclination (section 1.6.3). Each sensor gives a pair, a known reference vector $\mathring{\boldsymbol{r}}_i$ in the navigation frame and its measured counterpart $\boldsymbol{v}_i$ in the body frame, and the attitude is the single rotation that best carries the references onto the measurements. Written as a weighted least-squares fit, this is *Wahba’s problem* [328]: find the rotation $\boldsymbol{R} = \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}$ minimizing

$$
\mathcal{L}(\boldsymbol{R}) = \tfrac{1}{2}\sum_i a_i \,\big\lVert \boldsymbol{v}_i - \boldsymbol{R}\,\mathring{\boldsymbol{r}}_i \big\rVert^2, \tag{4.1}
$$

where the weight $a_i$ is how much you trust sensor $i$, its inverse noise, the same logic the filters will put in $\boldsymbol{R}$. This is the static, batch answer: given the vectors at one instant, it is the best orientation, full stop.

Equation (4.1) has two classic closed-form solutions, and both name ideas the rest of the chapter reuses. The *rotation-matrix* route expands the objective into a trace, $\mathcal{L} = \mathrm{const} - \mathrm{tr}(\boldsymbol{R}\,\boldsymbol{B}^{\!\top})$ with the attitude profile matrix $\boldsymbol{B} = \sum_i a_i \,\boldsymbol{v}_i \mathring{\boldsymbol{r}}_i^{\!\top}$, so minimizing the residual means maximizing $\mathrm{tr}(\boldsymbol{R}\boldsymbol{B}^{\!\top})$ over valid rotations. The singular value decomposition (SVD) $\boldsymbol{B} = \boldsymbol{U}\boldsymbol{S}\boldsymbol{V}^{\!\top}$ then gives the answer directly, $\boldsymbol{R} = \boldsymbol{U}\,\mathrm{diag}(1,1,\det\boldsymbol{U}\det\boldsymbol{V})\,\boldsymbol{V}^{\!\top}$ [209], the most numerically robust solver. The *quaternion* route rewrites the same objective as a quadratic form in the unit quaternion, $\mathcal{L} \propto -\,\boldsymbol{q}^{\!\top} \boldsymbol{K}\, \boldsymbol{q}$ with a symmetric $4\times4$ matrix $\boldsymbol{K}$ built from $\boldsymbol{B}$ (Davenport’s K-matrix), whose largest eigenvector is the optimal attitude [211]; QUEST is the fast way to that eigenvector without a full decomposition [297]. Same problem, two representations, a preview of the choice the next subsection settles.

The deepest lesson of eq. (4.1) is not the solver, it is the *reference vector*. Attitude is not observable in a vacuum; it is only ever a rotation relative to *known* directions. A sensor earns its place in the estimate by measuring, in the body frame, a direction whose navigation-frame value you already know. That is why gravity and the geomagnetic field are the workhorses: both are directions the physics hands you for free, nearly everywhere. It also fixes the degree-of-freedom budget exactly. One reference vector pins only two of the three rotational degrees of freedom, because a rotation *about* that vector leaves it unmoved, so gravity alone fixes roll and pitch and says nothing about heading. A second, non-parallel reference removes the ambiguity, which is precisely what the magnetometer’s field direction buys. Two non-parallel vectors fix all three degrees of freedom; a third only adds redundancy. The entire 6DOF-versus-9DOF question of section 4.3 is this counting argument.

Two vectors also give the cheapest solver, and it has a name we reuse. TRIAD, the algorithm Black published in 1964 [34], builds an orthonormal frame from the two references and the two measurements and reads the rotation between them straight off. It is not optimal: it trusts one vector completely and uses the second only to resolve the leftover freedom [297], but it needs no iteration and no eigenvector, so it is the natural way to *initialize* a filter from the first clean accelerometer-and-magnetometer sample, the cold-start move of section 4.4.

So why not solve eq. (4.1) at every instant and be done? Because the vectors are noisy and, worse, not always valid: the accelerometer reads gravity only when it is not accelerating, the magnetometer reads the true field only when it is not disturbed. The batch answer also throws away two things a moving system has, the *gyroscope*, which measures how the orientation changes between instants, and the *time history*, which lets a clean measurement now fix a corrupted one later. The rest of this chapter is what you build when the vectors arrive over time with a gyroscope between them. This one static problem seeds three threads at once: how many reference vectors an application needs, how to start a filter cold, and how to run one continuously. Wahba’s static solution is the seed; the filter is the recursion.

## 4.1.2 Representing Rotation: Rotation Matrix, Quaternion, Euler

> **Key Idea**
>
> Rotation matrices are redundant and Euler angles break near certain orientations. The unit quaternion, four numbers with no singularity, is the working attitude state. Watch its one quirk: a quaternion and its negative name the same rotation.

Before we can filter an orientation we have to store one, and the choice of representation is not cosmetic. It decides whether the filter is numerically stable, whether it has singularities, and how expensive each update is.

The *rotation matrix*, the direction-cosine matrix $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ of section 1.2, is the representation we have used so far. It is unambiguous and composes by matrix multiplication, but it is redundant: nine numbers carry three degrees of freedom under six orthonormality constraints, and numerical integration drifts it off that constraint surface, so it needs constant re-orthonormalization to stay a valid rotation. *Euler angles*, the roll, pitch, and yaw everyone first reaches for, use the minimal three numbers and read intuitively, but they carry two flaws that disqualify them as a filter state. First, at certain orientations two axes align and a degree of freedom vanishes, the singularity called *gimbal lock*, and near it the angle rates blow up, so a filter can diverge for no reason other than pointing straight up. Second, three angles mean nothing without their rotation order, and there are twelve conventions, so composing or comparing angles from two sources silently corrupts the result unless the orders match. Euler angles are fine for a human-readable display and poor for a filter state.

The representation this book uses for every attitude state is the *unit quaternion*.

> **Definition: The unit quaternion**
>
> A quaternion $\boldsymbol{q} = (q_w,\,q_x,\,q_y,\,q_z)$ has one real part $q_w$ and three imaginary parts. A *unit* quaternion, $\lVert\boldsymbol{q}\rVert = 1$, represents a 3D rotation: by angle $\phi$ about unit axis $\boldsymbol{u}$ it is $\boldsymbol{q} = \big(\cos\tfrac{\phi}{2},\; \boldsymbol{u}\sin\tfrac{\phi}{2}\big)$. Written bold, it is still not a vector: rotations compose by the Hamilton product, $\boldsymbol{q}_2 \otimes \boldsymbol{q}_1$, not by addition, and the inverse is the conjugate $\boldsymbol{q}^{*} = (q_w,\,-q_x,\,-q_y,\,-q_z)$. Here $\boldsymbol{q}$ rotates a body vector into the navigation frame, the twin of $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$.

The unit quaternion has no singularity anywhere, uses four numbers to Euler’s three (a small price), and rotates a vector cheaply. A body-frame vector $\boldsymbol{v}^{\mathrm{b}}$ maps to the navigation frame by sandwiching it between the quaternion and its conjugate,

$$
\begin{pmatrix} 0 \\ \boldsymbol{v}^{\mathrm{n}} \end{pmatrix} = \boldsymbol{q} \otimes \begin{pmatrix} 0 \\ \boldsymbol{v}^{\mathrm{b}} \end{pmatrix} \otimes \boldsymbol{q}^{*}, \tag{4.2}
$$

which is exactly $\boldsymbol{v}^{\mathrm{n}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\boldsymbol{v}^{\mathrm{b}}$ written in quaternion form; fig. 4.1 draws the body-to-navigation rotation $\boldsymbol{q}$ names, which is the quantity the attitude filter estimates. The one discipline a quaternion demands is that it stay unit norm, and keeping it there is a single division, far cheaper than re-orthonormalizing a matrix. That property, a singularity-free three-parameter rotation stored without drift in four cheap numbers, is why quaternions are the working representation of essentially every modern attitude filter, and the one this chapter commits to.

![The body frame (FRD) rotated relative to the North-East-Down (NED) navigation frame; the rotation between them, written as the quaternion q, is the quantity the attitude filter estimates](../img/03_attitude_problem.svg)

**Figure 4.1.** The attitude problem in one picture. The device carries a body frame (FRD) that is rotated relative to the North-East-Down (NED) navigation frame. The rotation between them, written here as the unit quaternion $\boldsymbol{q}$ (equivalently the direction-cosine matrix $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ of section 1.2), is exactly the quantity an attitude filter estimates from the calibrated sensors. The arc is drawn body to nav to match $\boldsymbol{q}$; the same rotation seen actively carries the navigation axes onto the body axes, the two views being one quaternion. Source: `book/figures/03_attitude_problem.py`.

One quirk is worth internalizing before it bites you: the quaternion *double-covers* rotation. The quaternion $\boldsymbol{q}$ and its negation $-\boldsymbol{q}$ name the identical rotation, since turning by $\phi$ about $\boldsymbol{u}$ and by $2\pi-\phi$ about $-\boldsymbol{u}$ end in the same place. Nothing is wrong with that, but code that treats the four numbers as an ordinary point will trip: interpolating between $\boldsymbol{q}$ and $-\boldsymbol{q}$ swings the long way around, averaging a batch that straddles both signs collapses toward zero, and a filter innovation formed as a raw quaternion difference can flip sign for no physical reason. The fix is a convention held everywhere, keep each quaternion in one hemisphere (force $q_w \geq 0$, or take the sign nearest the previous estimate), so the representation is single-valued in practice. The error-state extended Kalman filter (EKF) of section 4.2.4 sidesteps the problem entirely: it never subtracts quaternions, working instead in the small three-vector error $\delta\boldsymbol{\theta}$ where the double cover cannot reach.

**The planar shortcut: yaw only.** Not every platform needs all three degrees of freedom. A ground vehicle on reasonably flat roads has small roll and pitch that gravity already observes; what it must track is *heading*, one angle in the horizontal plane. Collapsing the attitude to a single yaw is not a loss there, it is a gift: a scalar heading has no gimbal lock to hit, there being only one axis, it composes by ordinary addition, and it costs almost nothing to propagate and store. For automotive and wheeled-robot tracking the planar, heading-only state is often the right model, with roll and pitch fixed at zero or supplied by a cheap accelerometer tilt estimate. The full quaternion machinery of this chapter is what you reach for when the platform genuinely moves in three dimensions, a drone, a handheld, a foot; the later motion-tracking chapters use the planar reduction where the vehicle domain allows it.

> **Field Note: Hamilton or JPL: pick one and label it**
>
> *Hamilton* (used here, by most robotics stacks, and by the datasets we benchmark on) and *JPL* (common in aerospace) differ in the sign of the imaginary product and in which way the quaternion rotates. Mixing them silently flips rotation signs, like NED versus ENU in section 1.2: the filter just turns the wrong way. State it once, scalar-first Hamilton with $\boldsymbol{q}$ rotating body to navigation, and hold it everywhere.

## 4.1.3 What Each Calibrated Sensor Contributes

With a representation fixed, take stock of the raw materials, now that chapter 2 has calibrated them. Each sensor contributes a different piece of the orientation, and the filter’s job is to combine the pieces.

The *gyroscope* contributes the change in orientation. Its calibrated angular rate, integrated through the quaternion kinematics of the next section, propagates the attitude forward smoothly and at high rate. What it cannot do is stand still: the residual bias that survives calibration integrates into a heading that walks away (section 1.5), so the gyroscope needs an absolute reference to lean against.

The *accelerometer* contributes that reference for tilt. When the device is not accelerating hard, its specific force is dominated by gravity (section 1.3.2), so the measured direction of $-\tilde{\boldsymbol{f}}$ is the local down direction seen in the body frame. Down fixes roll and pitch absolutely. It fixes nothing about heading, because rotating about the vertical axis leaves the gravity direction unchanged, and it is trustworthy only while linear acceleration is small, since the filter cannot tell gravity from a sustained maneuver in a single sample.

The *magnetometer* contributes the heading reference the accelerometer lacks. Its calibrated horizontal field points at magnetic north (section 1.6.3), which pins the one degree of freedom gravity leaves free. The cost is exposure: indoors the field is routinely disturbed (section 1.6.6), so the heading reference is the one that must be watched and, when it goes bad, gated. Designing that gate is the subject of section 4.6.

The thesis that organizes the entire method survey follows from this inventory. The gyroscope is accurate in the short term and drifts in the long term; the accelerometer and magnetometer are noisy in the short term but absolute in the long term. An attitude filter is therefore a *complementary* blend across time: trust the gyroscope at high frequency, trust the accelerometer and magnetometer at low frequency, and hand off between them at the crossover. Every method in section 4.2 is a different formalization of that one sentence.

## References

[34] Harold D. Black. A passive system for determining the attitude of a satellite. *AIAA Journal*, 2(7):1350–1351, 1964. doi: [10.2514/3.2555](https://doi.org/10.2514/3.2555).

[209] F. Landis Markley. Attitude determination using vector observations and the singular value decomposition. *The Journal of the Astronautical Sciences*, 36(3):245–258, 1988. URL <https://www.semanticscholar.org/paper/d7410150f1905914e966613be2f025b947d70bd2>.

[211] F. Landis Markley and Daniele Mortari. Quaternion attitude estimation using vector observations. *The Journal of the Astronautical Sciences*, 48(2–3):359–380, 2000. doi: [10.1007/BF03546284](https://doi.org/10.1007/BF03546284).

[297] Malcolm D. Shuster and S. D. Oh. Three-axis attitude determination from vector observations. *Journal of Guidance and Control*, 4(1):70–77, 1981. doi: [10.2514/3.19717](https://doi.org/10.2514/3.19717).

[328] Grace Wahba. A least squares estimate of satellite attitude. *SIAM Review*, 7(3):409, 1965. doi: [10.1137/1007077](https://doi.org/10.1137/1007077).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Attitude Problem: From Calibrated Signals to Orientation", Section 4.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/the-attitude-problem/

```bibtex
@incollection{mohamed2026nvmt-4-1-the-attitude-problem,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Attitude Problem: From Calibrated Signals to Orientation}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {141--145},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/the-attitude-problem/}
}
```

## For AI agents

- What this is: Section 4.1 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/the-attitude-problem/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/the-attitude-problem/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
