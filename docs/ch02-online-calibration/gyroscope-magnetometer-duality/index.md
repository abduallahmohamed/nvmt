# 2.4 Gyroscope–Magnetometer Duality

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed pages 103 to 106.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/gyroscope-magnetometer-duality/>

> **Key Idea**
>
> Earth’s field is fixed in the world, so the gyroscope predicts how the magnetometer reading should move as the device turns. Any mismatch is bias, so one fit calibrates both sensors, with no known field strength, though gyroscope bias is the harder term.

Everything so far has calibrated one sensor at a time. There is a constraint that couples two of them, and it is strong enough to calibrate both at once. The idea is a picture. Earth’s field is fixed in the world, so when the device rotates that one fixed vector sweeps across the body axes, and the gyroscope measures exactly how the device turned. The gyroscope therefore predicts how the magnetometer’s reading should move. If the field the magnetometer reports moves differently than the gyroscope says it should, the difference is not physics. It is bias, in one sensor or the other, and the size and shape of the mismatch say which.

Make that precise. A world-fixed field written in the body frame is $\boldsymbol{m}^{\mathrm{b}} = \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}\boldsymbol{m}_\mathrm{E}^{\mathrm{n}}$, and $\boldsymbol{m}_\mathrm{E}^{\mathrm{n}}$ does not change, so $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\boldsymbol{m}^{\mathrm{b}}$ is constant in time. Differentiate it, using the kinematic fact that a body-frame rotation matrix evolves as $\dot{\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}[\boldsymbol{\omega}]_\times$ with $[\boldsymbol{\omega}]_\times$ the skew-symmetric matrix of the body rate:

$$
\begin{gathered} \frac{d}{dt}\big(\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\boldsymbol{m}^{\mathrm{b}}\big) = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\big([\boldsymbol{\omega}]_\times\boldsymbol{m}^{\mathrm{b}} + \dot{\boldsymbol{m}}^{\mathrm{b}}\big) = \boldsymbol{0} \\ \Longrightarrow\quad \dot{\boldsymbol{m}}^{\mathrm{b}} = -\,\boldsymbol{\omega}\times\boldsymbol{m}^{\mathrm{b}}. \end{gathered} \tag{2.3}
$$

The field’s rate of change in the body frame is just its cross product with the measured rotation. On real data the two sides track to a per-axis correlation of $0.99$, so the identity is not a convenience, it is what a clean gyroscope and a clean magnetometer actually obey.

Now put the calibrations in. The corrected field is $\hat{\boldsymbol{m}} = \boldsymbol{A}_\mathrm{soft}^{-1}(\tilde{\boldsymbol{m}} - \boldsymbol{b}_\mathrm{hard})$ and the corrected rate is $\boldsymbol{\omega} = \tilde{\boldsymbol{\omega}} - \boldsymbol{b}_g$. Substituting both into eq. (2.3) gives a single residual,

$$
\boldsymbol{r} = \dot{\hat{\boldsymbol{m}}} + (\tilde{\boldsymbol{\omega}} - \boldsymbol{b}_g)\times\hat{\boldsymbol{m}}, \tag{2.4}
$$

that carries the soft-iron matrix, the hard-iron offset, and the gyroscope bias all at once. A perfectly calibrated pair drives $\boldsymbol{r}$ to zero at every instant, so minimizing $\sum_i\lVert\boldsymbol{r}_i\rVert^2$ over $\{\boldsymbol{A}_\mathrm{soft}, \boldsymbol{b}_\mathrm{hard}, \boldsymbol{b}_g\}$ recovers both sensors’ calibrations from one optimization.

This buys what the magnitude fit could not. The magnitude constraint of section 2.2 is blind to a rotation of the whole field, so it can never recover an absolute heading, and it needs a full sphere of orientations to pin the ellipsoid. The derivative constraint ties field motion to measured rotation, so even limited rotation, with no known field magnitude $F$, still identifies the hard-iron and the soft-iron’s ellipsoid shape, up to the isotropic scale, together with the gyroscope bias. The payoff can be large: in their reported autonomous underwater vehicle (AUV) field trials, where a heading error compounds into position drift, the coupled calibration cut a navigation error from about ten percent of distance traveled to half a percent [265]. The angular-rate idea is older than its recent factor-graph framing, going back to an earlier adaptive estimator that used the angular rate to correct three-axis magnetometer bias, a predecessor to the factor-graph approach [319], and an offline maximum-likelihood cousin fits the ellipsoid and the magnetometer-to-IMU misalignment together [162].

Two ways to solve it. A batch factor graph stacks every residual and solves once, the accurate, offline choice. An incremental factor graph adds factors as the data streams and updates the estimate online, the on-device choice. Either way, the coupling of eq. (2.4) is the physics and the solver is a tool; the recursive Kalman machinery is built in the attitude-filters chapter (chapter 4), the batch and incremental factor-graph formulations are compared against filtering in section 10.7, and this section stops at the constraint that makes the joint calibration possible.

The coupling asks for things in return. The gyroscope and magnetometer must be time-synchronized, because the constraint compares their signals instant by instant. It needs the field’s derivative, and numerical differentiation amplifies noise, so it wants a good signal-to-noise ratio and light smoothing, a Savitzky–Golay derivative rather than a raw difference. It needs some rotation: pure translation leaves the field still in the body frame and identifies nothing. It assumes the gyroscope bias holds roughly constant over the fitting window. And it still cannot see absolute heading without a geo-reference, because a world-field rotation is invisible to a body-frame constraint. That is the duality’s version of the accelerometer’s blind spot: the gravity-magnitude fit could not see the triad-to-body alignment, and the duality cannot see the absolute heading, each a rotation its own constraint is invariant to. One more caveat comes from the data itself: the two unknowns are not equally observable. The hard-iron offset is strongly identified, while the gyroscope bias is the harder parameter, leaving the larger residual, which matches what the coupled-calibration literature reports [265].

![Gyroscope–magnetometer duality. For a world-constant field the body-frame field derivative and the gyroscope obey dotm = - omega×m.](../img/02_gyromag_duality.svg)

**Figure 2.6.** Gyroscope–magnetometer duality. For a world-constant field the body-frame field derivative and the gyroscope obey $\dot{\boldsymbol{m}} = -\,\boldsymbol{\omega}\times\boldsymbol{m}$. On a real rotation trial (top), the measured magnetometer derivative and the gyroscope prediction coincide (a), at a residual P50 of $20\,\mu\mathrm{T/s}$, the magnetometer-derivative noise floor; a controlled injected hard-iron of $[15,\,-10,\,8]\,\mu\mathrm{T}$ and gyroscope bias of $[20,\,-16,\,12]\,\mathrm{deg/s}$, on a sensor whose native biases are near zero, split them (b), at residual P50 $101\,\mu\mathrm{T/s}$. The gyroscope bias is deliberately exaggerated, about forty times a realistic consumer turn-on offset, so it is visible in one short trial; a realistic bias sits near the observability floor and needs a much longer window. Fitting both biases jointly from the single log (bottom) recovers the hard-iron tightly (c), to $0.25\,\mu\mathrm{T}$, strongly observable, and the gyroscope bias only approximately (d), to about $4.3\,\mathrm{deg/s}$ of truth, the harder, less-observable parameter, pulling the duality residual back down about fivefold, $101\to20\,\mu\mathrm{T/s}$. Source: `book/figures/02_gyromag_duality.py`.

**Co-calibrating on one rotation.** On a real rotation trial the duality identity holds tightly (fig. 2.6): the measured field derivative and $-\tilde{\boldsymbol{\omega}}\times\tilde{\boldsymbol{m}}$ agree closely, and the clean-pair residual sits at the magnetometer-derivative noise floor. To test the joint fit, inject a controlled hard-iron and a gyroscope bias, the latter deliberately exaggerated so its effect is visible in one short trial, and the residual jumps. Solving eq. (2.4) jointly recovers the hard-iron tightly and the gyroscope bias only approximately, and pulls the residual back down about fivefold, essentially to the clean-pair floor.

> **Result: Co-calibrating a gyroscope and magnetometer on one rotation**
>
> Clean pair: per-axis correlation $0.99$, residual P50 $19.6$, P90 $35.7\,\mu\mathrm{T/s}$. Injected hard-iron $[15,\,-10,\,8]\,\mu\mathrm{T}$ and gyroscope bias $[20,\,-16,\,12]\,\mathrm{deg/s}$ (about forty times a realistic consumer turn-on offset): P50 $100.9$, P90 $149.3\,\mu\mathrm{T/s}$. Joint fit: hard-iron within $0.25\,\mu\mathrm{T}$, gyroscope bias within $4.32\,\mathrm{deg/s}$, residual P50 $19.5$, P90 $35.4\,\mu\mathrm{T/s}$.

Two honest notes on the recovery errors. They are *absolute*: the calibrated estimate against the known injected truth, not an injected-minus-clean difference. That difference would look even better, but it is a shift-equivariance identity of the objective and therefore circular, worth reporting only as a separateness check that the hard-iron and the gyroscope bias do not alias into each other. And the soft-iron matrix was held at the identity. Its *overall scale*, the isotropic part, is degenerate in the duality: an isotropic soft-iron just rescales the field, an unobservable gauge, the same gauge freedom as the unknown-$F$ magnitude fit of section 2.2.7. The anisotropic part is partially observable, because the cross product with the rotation does not commute with a non-isotropic distortion, but the demonstration leaves the full soft-iron out and recovers the two terms the duality cleanly isolates.

## References

[162] Manon Kok and Thomas B. Schön. Magnetometer calibration using inertial sensors. *IEEE Sensors Journal*, 16(14):5679–5689, 2016. doi: [10.1109/JSEN.2016.2569160](https://doi.org/10.1109/JSEN.2016.2569160). Preprint: [arXiv:1601.05257](https://arxiv.org/abs/1601.05257).

[265] Sebastián Rodríguez-Martínez and Giancarlo Troni. Full magnetometer and gyroscope bias estimation using angular rates: Theory and experimental evaluation of a factor graph-based approach. *IEEE Journal of Oceanic Engineering*, 50(3):1606–1615, 2025. doi: [10.1109/JOE.2024.3523701](https://doi.org/10.1109/JOE.2024.3523701). Preprint: [arXiv:2412.09690](https://arxiv.org/abs/2412.09690) (2024).

[319] Giancarlo Troni and Louis L. Whitcomb. Adaptive estimation of measurement bias in three-dimensional field sensors with angular rate sensors: Theory and comparative experimental evaluation. In *Robotics: Science and Systems IX*, 2013. doi: [10.15607/RSS.2013.IX.050](https://doi.org/10.15607/RSS.2013.IX.050).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Gyroscope–Magnetometer Duality", Section 2.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/gyroscope-magnetometer-duality/

```bibtex
@incollection{mohamed2026nvmt-2-4-gyroscope-magnetometer-duality,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Gyroscope–Magnetometer Duality}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {103--106},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/gyroscope-magnetometer-duality/}
}
```

## For AI agents

- What this is: Section 2.4 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/gyroscope-magnetometer-duality/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/gyroscope-magnetometer-duality/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
