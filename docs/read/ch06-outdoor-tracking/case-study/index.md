# 6.11 Case Study: Benchmarking the Outdoor Tracker

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 244 to 246.  
Web page: <https://abduallahmohamed.com/nvmt/read/ch06-outdoor-tracking/case-study/>

> **Key Idea**
>
> The tracker runs end to end on a real walk, scored against an independent reference, and on synthetic runs with exact truth. It holds a few-meter median on the walk; the covariance checks find limits that accuracy alone would miss.

Everything in this chapter comes together on one real outdoor route: the loosely-coupled tracker, running on a real synchronized inertial and satellite stream, judged by the metrics of section 6.6. The benchmark reports three things, in the order a practitioner cares about them. It reports the cold start, how long the filter’s reported uncertainty, heading above all, takes to come down. It reports the runtime position accuracy as a distribution, the median, the ninetieth percentile, and the tail, never a mean, decomposed into along-track and cross-track horizontal error and, where the reference supports it, separate vertical error. And it reports filter consistency, the Mahalanobis and NEES statistics against their chi-square bounds, because a track is only as trustworthy as its covariance.

The anchor route is pedestrian, the book’s default modality, with an independent foot-mounted reference trajectory that does not share the satellite receiver being fused, which is the property the consistency metrics need. A second route on a vehicle checks that the same tracker and the same metrics carry to a different modality and a harsher dynamic range; its reference is itself derived from the satellite signal, so it is a pseudo-truth, good for cross-checking accuracy but not for a strict consistency test. The strictest consistency test, against exactly known truth, is therefore anchored on the simulation engine’s synthetic data, where the injected truth is exact, and the real routes carry the accuracy and cold-start results. This is the same synthetic-for-injected-truth, real-for-anchor split the book has used since its first chapter. The pedestrian result is drawn in fig. 6.10, track against reference beside the percentile ladder decomposed along and across track, which is the whole chapter in one run.

> **Result: The benchmark in numbers**
>
> Pedestrian, horizontal, after the first ten seconds, standing included: median $5.76$, ninetieth percentile $21.20$, tail $39.85$ m over $249$ m; along and cross track $4.13$ and $3.57$ m; NIS $0.76$. Synthetic, exact truth: median $1.24$ m (ninetieth percentile $1.91$, tail $2.58$); NIS $2.46$. Car, pseudo-truth: median $2.61$ m, ninetieth percentile $4.29$ m.

## The Loosely-Coupled Tracker on a Real Outdoor Route

The pedestrian anchor is a handheld walking dataset with an independent foot-mounted reference trajectory (ULISS). On it position is anchored at the first fix, so its error starts at the satellite accuracy floor rather than converging to it, while the reported heading uncertainty comes down to its steady value only after walking starts, nearly two minutes into the record (fig. 6.5); the horizontal position error then holds a median of 5.76 meters, a ninetieth percentile of 21.20 meters, and a ninety-ninth percentile of 39.85 meters, over a 249-meter walk; the horizontal error splits into 4.13 meters along track and 3.57 meters cross track. These are medians against independent, meters-grade foot-truth, after the reference track, recorded in its own planar frame, is fitted onto the estimate by one rotation and one shift, so a constant offset is not counted; they are scored over the record after its first ten seconds, and that span includes the time the person stood before and after the walk. Scored over the walking alone, the same error has a median of 6.15 meters, a ninetieth percentile of 25.67 and a ninety-ninth of 41.01. The three whole-record figures are a different and harder quantity than the open-sky raw-GNSS floor of chapter 5, not a sign that fusion made things worse. All of those figures are horizontal: the foot-mounted reference is a two-dimensional track, so the vertical channel cannot be scored on this route. That is the common case in practice, since independent pedestrian references are usually planar, and it is one reason the vertical error a system actually cares about is so often the least measured.

The filter’s innovation consistency on this real route runs conservative, its normalized innovation squared at 0.76, well under the expected level, because the measurement covariance is widened to cover the non-Gaussian satellite tail and the process noise and gate are loosened for the reasons the cold-start transient and the outage exposed. On synthetic data, where the injected truth is exact and a strict consistency test is meaningful, the same tracker holds a median of 1.24 meters (ninetieth percentile 1.91, tail 2.58). The full-covariance position–velocity NEES has an ensemble-curve time mean of $5.27$, inside the nominal pointwise $[4.72,\,7.43]$ band. Yet $29.9$ percent of the warm-grid ensemble values lie outside it, as section 6.6 details. An in-band time mean is not a global consistency guarantee. The synthetic-run NIS average remains $2.46$; its nominal independent-sample band is $[2.89,\,3.11]$, so this comparison is also conditional on the innovation model and its independence assumptions. Neither diagnostic changes the separately measured accuracy percentiles.

The synthetic run’s exact three-dimensional truth also scores the vertical channel the foot-truth cannot: its vertical error holds a median of 0.52 meters and a ninetieth percentile of 1.23, comparable to the horizontal error per axis, about 0.52 meters along track and 0.59 across, rather than worse, with an honest one-dimensional covariance, the normalized estimation error squared at 0.60 sitting below the expected value of one. That comparability is not luck: the simulator applies a one-and-a-half-times vertical measurement penalty, but the horizontal axes carry the tilt-to-velocity coupling error the vertical channel lacks (section 6.6), and the two roughly cancel, so the vertical penalty is a matter of satellite geometry and aiding, not a law every run reproduces. The 1.24-meter horizontal median quoted above is a two-axis norm, not the per-axis figure this compares to.

On the synthetic runs, leaving a large uncalibrated bias in the inertial stream across a twelve-second satellite outage eight seconds after start worsens the ninetieth-percentile error inside that outage from 27.3 to 48.0 meters, a factor of 1.8. That is the shape of what calibration and conditioning buy, most when the satellite is gone.

A vehicle route (comma2k19), against a vision-aided pseudo-truth reference, reports a median of 2.61 meters and a ninetieth percentile of 4.29 meters, a cross-modality accuracy check rather than a strict consistency test. Its logs stamp each satellite fix at arrival rather than at validity, so the loader moves every fix back by one constant calibrated against the reference pose before fusing it (section 11.1). One note from the real data: the pedestrian log reads $+g$ on its own up axis at rest, a different frame from this book’s, so the loader keeps the raw log faithful to its source and the tracker flips it into the book’s frame at the point of use, the convert-at-use discipline the sign check section 1.7.4 was built for. Full provenance and the exact per-run numbers live in the benchmark script’s cache and the figure’s sidecar.

![The estimated track overlaid on the reference trajectory for a real outdoor route, beside a ladder of the median, ninetieth-percentile, and tail position error decomposed into along-track and cross-track components](../img/06_benchmark.svg)

**Figure 6.10.** The tracker end to end on a real outdoor route. The estimated track (against the independent reference trajectory) and the honest metrics ladder: median, ninetieth percentile, and tail position error, decomposed along and across track. This is the whole chapter in one run, the loosely-coupled tracker on real data, reported without a bare mean in sight. Real pedestrian data; numbers match the benchmark cache. Source: `book/figures/06_benchmark.py`.

**The over-confident gate can starve the filter.** Building this benchmark surfaced, in its most dramatic form, the failure the consistency metrics exist to catch. An early version ran the Mahalanobis gate (section 6.7) with a tight threshold against an over-confident covariance, and on the real pedestrian route the track diverged. The mechanism is a feedback loop: an over-confident covariance makes the gate too small, so it rejects perfectly good satellite fixes as outliers, so the filter coasts uncorrected on the inertial sensors, so its error grows while its covariance stays falsely tight, which shrinks the gate further. The fix was not a cleverer gate but an honest covariance: loosening the process noise until the predicted uncertainty matched the real error reopened the gate and let the fixes back in. An over-confident filter does not merely misreport its uncertainty, it can starve itself of the very measurements that would correct it.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: Benchmarking the Outdoor Tracker", Section 6.11 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/read/ch06-outdoor-tracking/case-study/

```bibtex
@incollection{mohamed2026nvmt-6-11-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: Benchmarking the Outdoor Tracker}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {244--246},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  url       = {https://abduallahmohamed.com/nvmt/read/ch06-outdoor-tracking/case-study/}
}
```

## For AI agents

- What this is: Section 6.11 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/read/ch06-outdoor-tracking/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/read/ch06-outdoor-tracking/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
