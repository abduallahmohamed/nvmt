# 6.7 Trusting the Fix: Modeling Its Noise and Rejecting Outliers

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 229 to 233.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/trusting-the-fix/>

> **Key Idea**
>
> Build the fix’s noise from the receiver’s own reported accuracy, then widen it, because multipath fools that report. A gate on the Mahalanobis distance rejects the fixes the receiver wrongly trusts. The two defenses cover different failures.

The measurement model of eq. (6.4) wrapped the fix noise in a covariance $\boldsymbol{R}$ and moved on. Two practical questions decide whether a loosely-coupled tracker survives real satellite data rather than a clean recording: where $\boldsymbol{R}$ actually comes from, and what the filter does with a fix that $\boldsymbol{R}$ cannot explain. Chapter 5 established the error physics behind both; this section is what the tracker does about them.

**Building the measurement covariance from the reported accuracy.** A modern receiver does not report only a position. It reports, per fix, an estimate of its own accuracy: a horizontal figure, a vertical figure, and a speed figure (the log fields `hAcc`, `vAcc`, and `sAcc`). Each reported figure is a one-sigma standard deviation in meters, so the correct starting point is to build $\boldsymbol{R}$ from their squares fix by fix, a diagonal covariance carrying the horizontal accuracy squared on the two horizontal axes, the vertical accuracy squared on the vertical axis, and, if the velocity solution is fused, the speed accuracy squared on the velocity axes. A per-fix $\boldsymbol{R}$ makes the filter trust a fix taken under good geometry more than one taken in a canyon, automatically, with no hand tuning.

The catch is that the reported accuracy is optimistic in exactly the conditions that matter. It is computed from the satellite geometry and the signal strengths the receiver sees, and it does not know about the multipath and non-line-of-sight reception that bias a fix without widening its reported accuracy (section 5.7). A diagonal $\boldsymbol{R}$ read straight off the reported horizontal accuracy therefore under-states the true error in the heavy tail. The practical answer is empirical inflation: scale the reported variances by a factor calibrated against a route with truth, or hold them to a floor, so $\boldsymbol{R}$ covers the tail the receiver does not report. This is the honest-noise lesson of section 6.2 applied to the measurement. Too small an $\boldsymbol{R}$ makes the filter over-trust a biased fix, the same disease as too small a $\boldsymbol{Q}$.

> **Rule of thumb**
>
> The reported accuracy is a floor, not a truth. It tells you the best the geometry allows, not the worst that multipath delivers. Build $\boldsymbol{R}$ from it, then inflate for the tail, and never let a small reported accuracy talk the filter into trusting a fix the environment says is fragile.

One assumption inside $\boldsymbol{R}$ deserves to be named, because the basic tracker quietly breaks it. The Kalman filter treats measurement noise as white, independent from one fix to the next. Satellite error is not white: residual ionospheric, atmospheric, and multipath errors persist over seconds to minutes, so consecutive fixes share a slowly varying bias [110]. A filter fed a run of correlated, biased fixes as if they were independent grows over-confident, averaging down a bias that never actually averages out. The rigorous remedies, augmenting the state with a correlated-error term or differencing consecutive fixes to whiten them, are the subject of section 10.4, and neither of them needs raw satellite measurements: a filter fusing finished fixes can carry a correlated-error state for the fix itself. They are deferred for depth, not for architecture. The basic tracker’s defensible shortcut is to inflate $\boldsymbol{R}$ and to thin the fix rate so consecutive measurements are less correlated. Inflate first, and thin with care. On this chapter’s own walk, thinned to one fix every five or ten seconds, two of six runs lose the track by tens of kilometers or more, because the gate refuses good fixes (section 6.11). Replay your own data at the thinned rate, with the gate on, before you ship it. Name the assumption so you know when it fails.

**The Mahalanobis gate, made concrete.** Modeling $\boldsymbol{R}$ handles the fixes the receiver knows are uncertain. It does nothing for a fix the receiver wrongly believes is good, a multipath reflection reported with a confident small accuracy. Catching those is the job of the gate. Recall the Mahalanobis distance $d^2 = \boldsymbol{\nu}^{\!\top}\boldsymbol{S}^{-1}\boldsymbol{\nu}$ from section 6.6, the innovation scaled by its own predicted covariance $\boldsymbol{S} = \boldsymbol{H}\boldsymbol{P}^{-}\boldsymbol{H}^{\!\top} + \boldsymbol{R}$. Before fusing a fix, compute $d^2$; if it exceeds a threshold, reject the fix as an outlier and let the filter coast rather than corrupt the track. The threshold is a quantile of the chi-square distribution with degrees of freedom equal to the measurement dimension when the measurement’s components are unconstrained, two for a horizontal position fix and three for a full three-dimensional one [26]. When a constraint ties the components together, that count is the rank of $\boldsymbol{H}$ rather than the dimension of $\boldsymbol{z}$: a normalized direction measurement carries one degree of freedom fewer than it has components, and section 13.6 shows what a band set at the nominal count costs. For two degrees of freedom the ninety-fifth percentile is $5.99$ and the ninety-ninth is $9.21$; for three, they are $7.81$ and $11.34$. Choosing the threshold is choosing a false-reject rate: a ninety-ninth-percentile gate throws away a good fix about one time in a hundred and rejects most genuine outliers.

The interplay between $\boldsymbol{R}$ and the gate is the whole lesson, and a real route makes it concrete (fig. 6.7). Across every receiver epoch of the pedestrian route the receiver’s own reported horizontal accuracy runs from a median near a meter to a worst case of several hundred meters, and the numbers are worth following through the gate one kind at a time. One kind of bad fix flags itself: a fix that reports a huge accuracy has an enormous $\boldsymbol{R}$, so its $d^2$ is small because $\boldsymbol{R}$ dominates the denominator, and it sails through the gate. That is correct, because the receiver told the truth and $\boldsymbol{R}$ has already de-weighted it almost to nothing; the gate never needed to catch it. The other kind lies: a fix that reports a small accuracy but sits several meters off from an undetected reflection has a small $\boldsymbol{R}$ and an innovation the prediction cannot explain, so its $d^2$ climbs past the chi-square gate and is rejected. That second kind is what the gate is for. Modeling $\boldsymbol{R}$ and gating are complementary defenses. The reported accuracy neutralizes the fixes the receiver knows are bad; the gate neutralizes the fixes the receiver wrongly thinks are good. A tracker that leans on only one of them is exposed to the other. The one way to break both at once is to let the covariance go over-confident, which shrinks the gate and the filter’s honesty together, the failure the case study ends on (section 6.11).

On the real pedestrian route, running every fix through the gate turns up two lessons, on top of a defense that acts before the gate at all. First, follow the worst self-flagged fix. It is a two-dimensional fix from only three satellites, so the receiver’s own fix-type flag, not the quality flag of section 5.8, excludes it upstream, before the filter ever fuses it, which is the first line of defense. Even had it slipped past that flag, the noise model would have absorbed it: its innovation from the prediction is hundreds of meters, yet its Mahalanobis distance is far under the two-degree-of-freedom gate, and its enormous $\boldsymbol{R}$ leaves the gain so small it would shift the track by under a meter. The receiver told the truth, and $\boldsymbol{R}$ neutralizes it regardless. Second, and more telling: only three fixes exceed the gate line, and the reported accuracy barely predicts which (fig. 6.7). The three fixes over the line report a clean accuracy no worse than a typical fix, yet sit about six meters from the prediction. They are three consecutive fixes, one event 45 seconds into the record, while the person stood still and the sensor was being turned fast, and the record cannot say whether the fixes or the prediction were wrong; it shows only that the receiver’s accuracy flag gave no warning. The benchmark run, with its gate loosened to $100$, fused all three. The division of labor has three layers: the fix-type flag drops the fixes the receiver marks unusable, modeling $\boldsymbol{R}$ de-weights the ones it marks merely uncertain, and the gate exists for the ones it wrongly thinks are good.

> **Result: Fix quality and the gate on a real route**
>
> Reported horizontal accuracy over all $349$ receiver epochs, $19$ of them without a three-dimensional fix: median $1.33\,\mathrm{m}$, ninetieth percentile $13.0\,\mathrm{m}$, worst $453\,\mathrm{m}$. That worst fix has a $331\,\mathrm{m}$ innovation but $d^2 = 0.53$, under the gate at $9.21$. Of the $328$ fixes processed (median $1.28$, ninetieth percentile $9.2\,\mathrm{m}$), three exceed it; the run rejected none. Reported accuracy and $d^2$ correlate at only $0.14$. Caches `06_uliss_gnss_fixes_real.npz`, `06_gating.npz`.

![The outlier gate on a real route. Each of the route’s satellite fixes is placed by its Mahalanobis distance d^2 from the filter’s prediction against the chi-square gate (two degrees of freedom, ninety-ninth percentile at 9.21).](../img/06_gating.svg)

**Figure 6.7.** The outlier gate on a real route. Each of the route’s satellite fixes is placed by its Mahalanobis distance $d^2$ from the filter’s prediction against the chi-square gate (two degrees of freedom, ninety-ninth percentile at $9.21$). Only three fixes exceed it, and they are not the ones the receiver flags: the worst self-flagged fix, reported at $453\,\mathrm{m}$, would pass the gate on its own because its large reported accuracy gives it a large $\boldsymbol{R}$ and a small $d^2$ (and the shipping tracker drops it upstream anyway on the receiver’s fix-type flag), while the three fixes over the line report a clean accuracy yet disagree with the prediction. Reported accuracy barely predicts $d^2$ (correlation $0.14$), which is why the noise model and the gate are complementary rather than redundant. Real pedestrian data. Source: `book/figures/06_gating.py`.

## References

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Trusting the Fix: Modeling Its Noise and Rejecting Outliers", Section 6.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/trusting-the-fix/

```bibtex
@incollection{mohamed2026nvmt-6-7-trusting-the-fix,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Trusting the Fix: Modeling Its Noise and Rejecting Outliers}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {229--233},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/trusting-the-fix/}
}
```

## For AI agents

- What this is: Section 6.7 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/trusting-the-fix/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/trusting-the-fix/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
