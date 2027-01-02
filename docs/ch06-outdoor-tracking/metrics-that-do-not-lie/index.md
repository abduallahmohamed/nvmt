# 6.6 Metrics That Do Not Lie

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 225 to 228.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/metrics-that-do-not-lie/>

> **Key Idea**
>
> One average error hides the most. Report the error as percentiles, split it into horizontal, vertical, along-track and cross-track, and check whether the filter’s own uncertainty is honest, because a track can be accurate and still over-confident.

Ask a tracker how accurate it is and the naive answer is a single number, the average position error, and that single number is close to useless. It hides the tail, where the failures live; it hides the difference between horizontal and vertical error, which are not comparable; and it says nothing about whether the track’s reported uncertainty can be trusted. A field guide has to report accuracy the way the field actually does, so this section defines the metrics the case study then uses, in three groups.

**Distribution, not a mean.** Position error is a distribution, and it is a skewed one with a long tail, so it is summarized by percentiles, never by a bare mean. The median, the fiftieth percentile, is the typical error; the ninetieth percentile is where the everyday worst case lives; and the tail beyond that is where the track occasionally falls apart, which is exactly the part a mean smooths away. This is not a book convention invented for the occasion, it is standard satellite navigation practice, which has its own names for the same idea: the circular error probable is the radius containing half the horizontal errors, the fiftieth percentile of radial error, and the ninety-fifth-percentile radius, sometimes written R95, is the common accuracy specification [322]. The reason the field settled on percentiles is precisely that the error distribution is not Gaussian (section 5.7); a standard deviation only summarizes a distribution honestly if the distribution is well-behaved, and satellite position error, with its multipath-driven heavy tail, is not. Report the median, the ninetieth or ninety-fifth percentile, and the tail, and match the convention to the audience: R95 is P95, not P90, so name which one a number is.

**Accuracy has structure.** A scalar position error also hides the geometry of the error, and the geometry is where the diagnosis lives. Horizontal and vertical error should be reported separately, because satellite geometry makes vertical error systematically larger, and because a height that confuses the ellipsoid with mean sea level (chapter 5) is a systematic vertical bias, not a filter error. For a moving track the horizontal error itself splits usefully into *along-track* and *cross-track* components, the error along the direction of travel and perpendicular to it, because they mean different things: cross-track error is what puts a vehicle in the wrong lane, while along-track error is what makes it think it reached a turn early or late. Two tracks with the same average error can be completely different systems, one wandering across its lane and one lagging along its path, and only the decomposition tells them apart.

**The vertical channel is not simply the worse one.** It is tempting to assume the vertical channel is uniformly worse than the horizontal, and the raw satellite geometry does start it out that way: every visible satellite sits above the horizon, never below it, so the vertical dilution of precision is structurally larger than the horizontal (section 5.7), and a receiver’s raw vertical accuracy commonly runs one and a half to three times its horizontal [110]. But fusion pushes the other way. The dominant inertial error, a small attitude tilt, leaks gravity into the *horizontal* channel, not the vertical (eq. (6.3)): a tilt tips the one-$g$ gravity vector into the horizontal specific force, which double-integrates into horizontal position at a rate set by whether that tilt is held constant or is itself drifting (section 1.5 gives both laws), while the vertical velocity error is decoupled from tilt to first order. The horizontal channel therefore carries an inertial burden the vertical escapes, and after fusion the two can come out comparable rather than the vertical being worse, as the synthetic benchmark (section 6.11) shows. The way to actually improve the vertical channel is a sensor the baseline tracker does not carry, a barometric altimeter, whose pressure-derived height is independent of satellite geometry; section 6.8 adds it as an optional sixteenth state. One vertical trap is bookkeeping, not noise: the satellite height is ellipsoidal (sections 5.2.4 and 6.4), and reporting it against a mean-sea-level map without the geoid undulation is a systematic vertical bias no filter tuning removes.

**Consistency.** The filter reports not just a track but a covariance, a claim about how uncertain the track is, and that claim can be checked.

> **Definition: Mahalanobis distance and filter consistency**
>
> The *Mahalanobis distance* of a measurement from its prediction is the innovation scaled by its own predicted covariance, $d^2 = \boldsymbol{\nu}^{\!\top} \boldsymbol{S}^{-1}\boldsymbol{\nu}$, with $\boldsymbol{S} = \boldsymbol{H}\boldsymbol{P}^{-}\boldsymbol{H}^{\!\top} + \boldsymbol{R}$ from eq. (4.11). The *normalized innovation squared* (NIS) is this form per observation; it needs no truth and runs online. The *normalized estimation error squared* (NEES) applies it to the state error against ground truth, offline [26].

Both measure the discrepancy in units of the filter’s own claimed uncertainty. For a zero-mean Gaussian innovation with correctly specified, nonsingular covariance, the NIS is chi-square distributed with degrees of freedom equal to the innovation dimension. Persistent excesses can indicate underestimated uncertainty, a biased measurement, or a model mismatch. An average NIS is a separate statistic: for independent innovations satisfying those assumptions, their sum has a chi-square law with the degrees of freedom added, and the average’s bounds divide the sum’s bounds by the number of observations. A time average of correlated innovations does not acquire those bounds merely by counting samples. Underestimated covariance is a bug as real as a wrong position, because every downstream consumer of the track trusts that covariance. A single threshold exceedance is not proof of that defect; the consistency check concerns whether exceedances occur more often than its assumptions allow. These estimators ship in the book’s metrics module (`book/code/sim/metrics.py`) alongside the percentile summaries.

The Mahalanobis distance does double duty. As a consistency metric it audits the filter after the fact, which is this section’s concern. As a gate it protects the filter during the run, rejecting a fix whose distance from the prediction is implausibly large before that fix can corrupt the track. Both uses rest on the same per-observation chi-square model under the assumptions above. The gate is the same idea the attitude filter used to reject a disturbed magnetometer (section 4.6), applied now to a satellite fix rather than to a magnetometer reference, and section 6.7 makes it concrete with the threshold and a worked outlier. Consistency has two directions on one axis: a filter can be over-confident, its covariance too tight, which is the dangerous error, or conservative, its covariance too loose, which is safe but wastes information. On the synthetic ensemble of the case study, using the full six-by-six position–velocity covariance, the time-averaged NEES sits inside its nominal pointwise band while a sizable share of epochs fall outside it, most of them below. These are descriptions of one ensemble’s time history, not a global consistency verdict: successive epochs are correlated, and an in-band time average can hide excursions.

> **Result: Consistency on the synthetic ensemble**
>
> Full six-by-six position–velocity covariance: the time average of the ensemble-mean NEES is $5.27$. On the full warm time grid, $70.1$ percent of the ensemble means lie inside the nominal pointwise band, $28.3$ percent below it, and $1.6$ percent above it.

The innovation statistics are separate diagnostics; their values do not change when the state-error calculation retains its missing cross-covariances. The dangerous direction is over-confidence, a too-tight covariance that can make a filter reject the very measurements that would correct it, as the case study will show. One honest caveat on the consistency checks, and it applies to only one of the two. A strict NEES test wants exact ground truth, because it scores the state error itself against a reference. Synthetic data supplies exactly that, so the book teaches the strict test there; on a real route a NEES is only as trustworthy as the reference, so it is meaningful where the reference is independent of the receiver under test and higher grade, and merely indicative otherwise. NIS carries no such caveat. It compares an innovation against the covariance the filter itself predicted for that innovation, and both come from inside the filter, so it runs on any route, online, with no reference at all. That asymmetry is worth remembering past this chapter: NEES is an evaluation instrument, while NIS is one of the few honest health checks a deployed system can keep running in the field (chapter 13). The accuracy percentiles run on every real route, the split the case study follows. Figure 6.6 is that split drawn once: an error distribution summarized by its percentiles on a real route beside a consistency statistic against its band on synthetic truth. Read the two panels as one instrument. The left one says how wrong the track was and the right one says whether the filter knew, and a track can pass either alone.

![Two panels: the cumulative distribution of position error on a real route, and the synthetic ensemble-mean position–velocity NEES computed with full covariance against a nominal pointwise band; its time average is 5.27 and 70.1 percent of the full warm-grid values are in band, without implying global consistency](../img/06_metrics.svg)

**Figure 6.6.** Judging a track honestly. Left: the position-error distribution on a real route, summarized by median, ninetieth percentile, and tail rather than a mean. Right: synthetic position–velocity NEES computed from the full six-by-six covariance against exact truth, averaged across $25$ runs at each epoch. The time average is $5.27$, inside the nominal pointwise band $[4.72,7.43]$, but only $70.1$ percent of the full warm-grid values lie inside that band. Time samples are correlated, so neither summary establishes global consistency. Source: `book/figures/06_metrics.py`.

## References

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[322] Frank van Diggelen. GNSS accuracy: Lies, damn lies, and statistics. *GPS World*, 18(1):26–32, 2007.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Metrics That Do Not Lie", Section 6.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/metrics-that-do-not-lie/

```bibtex
@incollection{mohamed2026nvmt-6-6-metrics-that-do-not-lie,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Metrics That Do Not Lie}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {225--228},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/metrics-that-do-not-lie/}
}
```

## For AI agents

- What this is: Section 6.6 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/metrics-that-do-not-lie/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/metrics-that-do-not-lie/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
