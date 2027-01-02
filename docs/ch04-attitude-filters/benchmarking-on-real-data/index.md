# 4.5 Benchmarking on Real Data: A Method Bake-Off

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 160 to 164.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/benchmarking-on-real-data/>

> **Key Idea**
>
> Run every filter on real recordings against camera-measured truth, and judge by the median, the 90th percentile and the worst trial, never the average alone. A simple filter can look acceptable at the median yet lose lock entirely during hard acceleration.

A survey ranks nothing. To choose a method you need to see the methods run against real ground truth, so this section is a bake-off: every filter from section 4.2 against optical motion-capture truth on the same real recordings, ranked by accuracy. We report error the way this book always does, never as a bare mean. Following the benchmark’s own convention, the orientation error is decomposed into a *heading* part (error about the vertical axis) and an *inclination* part (error about the horizontal axes), because a filter can be excellent at tilt and poor at heading, and a single number hides exactly the failure that matters. We report the median (P50), the P90, and the worst trial (max) of each, across trials, because a method that fails only on the hardest trials fails precisely where it is hidden by an average.

![Percentile ladder of attitude error across trials for each method: a P50 dot, a bar from P50 to P90, and a maximum-error tick, with heading and inclination separated on log axes](../img/03_benchmark.svg)

**Figure 4.5.** The method bake-off by percentile, not a single number. For each filter against optical truth, the dot marks the median (P50) error across trials, the bar runs to the P90, and the tick marks the worst trial (max), with heading and inclination shown separately on a log axis. The median ranks the filters; the worst-trial tick, where a method actually fails or diverges, is what a bare mean would hide, and the complementary filter’s runs to many times the others’, the signature of its divergence on the fast-motion trials. Real BROAD recordings, not simulation: thirteen undisturbed trials of rotation, translation, and combined motion against optical truth [172]. Source: `book/figures/03_benchmark.py`.

A bake-off on clean recordings usually reads as a tidy ranking, and this one does not, which is the most useful thing about it. The classic filters, tuned to sensible gains, hold the median error to a few degrees. But one of them, the complementary filter, *diverges* on the hardest trials, the ones with fast, sustained linear acceleration, and loses orientation lock entirely. The cause is not magnetic disturbance; the field on these trials is clean, and the magnetic failure mode is the next section’s subject. The cause is motion. Sustained acceleration corrupts the accelerometer’s gravity reference, exactly the fragility section 4.1.3 flagged, and a filter that keeps trusting that reference through a hard maneuver is pulled off its tilt and can cascade into a full loss of lock. The modern reference filter survives the same trials because it detects when the device is accelerating and down-weights the accelerometer then, the same stop-trusting-a-reference-when-it-goes-bad logic section 4.6 applies to the magnetometer, here applied to the accelerometer under motion. This is the non-naive-metrics argument in its sharpest form: a filter can post a median of a few degrees and still be unshippable because it fails on a fraction of real trials, and only the P90 and the worst-trial columns of table 4.1, drawn as the bar and the tick of fig. 4.5, reveal it. A bare mean is worse than useless on a diverging method, because it is dominated by the very trials where the filter broke.

Every number in this section comes from real recorded motion, not from simulation: a consumer nine-axis unit, magnetometer in physical microtesla, moved through a fixed indoor capture volume and recorded against optical marker-based ground truth [172], the same real dataset chapter 2 used. The motion is not pure rotation either. The thirteen undisturbed trials scored here are three slow rotations, two fast rotations, two slow translations, two fast translations, and four combined sequences (two slow, two fast) that rotate and translate at once, so the unit is genuinely carried about and the accelerometer sees the device’s own linear acceleration on top of gravity. That is what makes the tail columns worth reading: the fast-translation trials are where a filter loses its gravity reference, and a pure-rotation benchmark would never show it.

We adopt the benchmark’s own error metric, which splits total orientation error into heading and inclination, and run our own complementary (Mahony) and gradient-descent (Madgwick) filters at tuned gains, cross-checked against an established open-source library [96], our own multiplicative EKF of section 4.2.4, and the modern tuning-free filter [171] from its own reference implementation [170].

> **Result: The tuning-free filter against its published numbers**
>
> On BROAD’s thirteen scored undisturbed trials the tuning-free filter averages $1.07^\circ$ total error, below its own published 9D results: $1.74^\circ$ over all twenty-three undisturbed trials, $2.11^\circ$ over all thirty-nine [171, 172]. A different metric and subset can produce such a gap; the regime, low single digits, matches.

In total error (heading and inclination combined, unless marked as heading; table 4.1 splits the two), the tuned gradient-descent filter averages a usable $3.13^\circ$, education-grade but real. The complementary filter tells the cautionary story: it averages $20.21^\circ$, dragged there by divergence on the fast-motion trials, where its integral bias term winds up against the sustained accelerometer error a hard maneuver creates. Its median is a far more flattering $6.10^\circ$, and only its worst trials, up to $68.9^\circ$, pull the mean so high; the gradient-descent filter, carrying no bias integrator to wind up, degrades gracefully instead. The distance between that complementary median and that mean is the signature of a filter that does not merely degrade, it breaks. Our own multiplicative EKF has the best median of the classical methods ($1.03^\circ$ in heading), behind only the tuning-free filter; yet its worst trial, $9.4^\circ$ in heading, shows that even a principled filter carries a tail on the hardest motions, a tail that only the modern filter’s accelerometer motion-gating removes. Our from-scratch complementary and gradient-descent implementations reproduce the library runs closely, $3.13^\circ$ for both gradient-descent filters and the same complementary divergence ($20.21^\circ$ ours, $20.78^\circ$ the library’s), the cheapest check that our own code is honest. Tuning is part of the result too: the classic gains were tuned on a small subset, and a second, revised gradient-descent implementation [347] at its vendor defaults averages $7.15^\circ$ with a worst trial of $29.6^\circ$. The median alone would rank the diverging and the default-tuned filters as fine; the tail is where they are not.

> **Field Note: The magnetometer Jacobian is where implementations quietly break**
>
> One transpose in the field Jacobian, $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ where the code meant $\boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}$, leaves a filter running, converging, and quietly wrong. Our gradient-descent filter ran that way until this slip was caught. Check every measurement Jacobian against a numerical difference before trusting the output.

**Table 4.1.** Attitude-error bake-off on real motion-capture data (BROAD [172], against OptiTrack truth, undisturbed-field trials), every filter in its **9DOF** configuration (table 4.2 gives 6DOF), reported non-naively: heading and inclination error separated, with the median (P50), the P90, and the worst trial (max) across trials. The state-of-the-art column is the tuning-free reference filter [171]. The complementary row ($\dagger$) does not merely degrade on the fast-motion trials, it *diverges*: its median is a few degrees while its P90 and max are roughly seven to thirteen times that, the exact behavior a bare mean would hide. The complementary and gradient-descent rows are our own implementations at tuned gains, cross-checked against library runs [96, 347], VQF from its own reference implementation [170], not each algorithm’s best case; the EKF row is the chapter’s own multiplicative EKF. Every number is produced by the committed harness `book/code/03_attitude_benchmark` on thirteen of BROAD’s twenty-three undisturbed trials, named individually in the run’s provenance record. The accuracy axis of the accuracy-versus-cost trade; the cost axis is table 4.3. No number is typed by hand.

| Method | Heading error (deg): P50 | Heading error (deg): P90 | Heading error (deg): max | Inclination error (deg): P50 | Inclination error (deg): P90 | Inclination error (deg): max |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| Complementary (Mahony)$^{\dagger}$ | 4.90 | 56.17 | 65.7 | 3.11 | 21.87 | 23.1 |
| Gradient descent (Madgwick) | 1.82 | 4.16 | 5.1 | 2.21 | 4.23 | 4.6 |
| EKF (this chapter) | 1.03 | 6.08 | 9.4 | 1.30 | 5.02 | 9.5 |
| State of the art (VQF) | 0.76 | 1.72 | 2.0 | 0.39 | 0.91 | 1.0 |

Every row so far ran in the 9DOF configuration. The 6DOF-versus-9DOF choice of section 4.3 has a benchmark face too, and it splits cleanly by axis. Run the same filters with the magnetometer removed and their *inclination median* barely changes, because gravity still fixes roll and pitch in both configurations; table 4.2 shows every filter’s 6DOF inclination median landing within a fraction of a degree of its 9DOF median, and the tuning-free filter matching its 9DOF inclination to the digit across all three percentiles ($0.39^\circ$, $0.91^\circ$, $1.0^\circ$), the cleanest possible proof that the magnetometer adds nothing to tilt because gravity already had it. The complementary and EKF inclination do climb several degrees at the P90 and worst trial without the magnetometer, but that is divergence on the hardest trials, where a filter losing orientation lock loses tilt along with heading, not gravity failing to fix roll and pitch. Heading is the opposite story. With no second reference vector, 6DOF heading is unobservable (section 4.1.1) and drifts at the gyroscope’s residual-bias rate, so reporting a P50 for it would mislead: the error is not bounded, it grows. We report the honest quantity instead, the heading *drift rate* in degrees per minute, the slope at which an unaided 6DOF heading walks away. That number, not a percentile, is what a 6DOF design lives with, and the magnetometer is what buys it back.

**Table 4.2.** The 6DOF (no-magnetometer) configuration of each filter on the same real trials, the companion to the 9DOF table 4.1. Inclination (roll and pitch) is reported as before, P50/P90/max across trials; its *median* is essentially unchanged from 9DOF because gravity fixes tilt in both, while the P90 and worst-trial tails climb on the fast-motion trials where the diverging filters lose lock. Heading is *unobservable* without a second reference vector (section 4.1.1), so it is reported honestly as a drift rate in degrees per minute (the median across trials of each trial’s absolute slope), not a bounded percentile that would hide the growth. The magnetometer is what turns that drift into the bounded 9DOF heading of table 4.1. Percentiles are over per-trial RMSEs, matching table 4.1; numbers from `book/code/03_attitude_benchmark` on the same undisturbed trials. No number is typed by hand.

| Method (6DOF) | Inclination error (deg): P50 | Inclination error (deg): P90 | Inclination error (deg): max | Heading drift: (deg/min) |
| --- | :-: | :-: | :-: | :-: |
| Complementary (Mahony) | 2.83 | 28.02 | 34.4 | 143.4 |
| Gradient descent (Madgwick) | 2.12 | 4.58 | 5.0 | 6.5 |
| EKF (this chapter) | 1.56 | 8.17 | 21.8 | 30.9 |
| State of the art (VQF) | 0.39 | 0.91 | 1.0 | 1.7 |

The reading is the same lesson section 4.3 argued, now measured: 6DOF costs almost nothing in tilt and everything in heading. One row bucks the trend, and it is worth a sentence: the tuning-free filter’s rest-detection holds its 6DOF heading drift roughly an order of magnitude below the diverging classic filters, a reminder that a good motion-gate (sections 4.6 and 4.8) buys back some of what the missing magnetometer took.

A second row bucks it the other way, and it carries the chapter’s sharpest caution. Our multiplicative EKF, which has the best 9DOF median of the classical filters, drifts the 6DOF heading at $30.9$ degrees per minute (table 4.2), several times faster than the far simpler gradient-descent filter. That is not an implementation slip but the classic unobservable-subspace pathology of the EKF: the covariance weighting that gives it the best classical median in 9DOF becomes a liability where heading is unobservable. With no measurement to constrain yaw, the yaw-error variance grows without bound and inflates the tilt-to-yaw cross-covariance with it, so the Kalman gain of eq. (4.11), which weights every correction by $\boldsymbol{P}^{-}$, routes a slice of each accelerometer tilt correction into a spurious yaw correction. The filter’s own optimal machinery manufactures the drift, while the bias-less gradient filter, carrying no covariance to grow, simply integrates the gyroscope and drifts slower. This is the other face of the ill-posed-motion warning of section 4.8: there the covariance refuses to shrink, here it grows without bound, both in a direction nothing observes. A production 6DOF EKF constrains the covariance in the unobservable heading direction.

Either way the headline holds: a 6DOF system is a fine tilt sensor and a poor compass, which is exactly why it is the right choice when heading comes from elsewhere, a GNSS course or a wheel-odometry heading, and the wrong one when the magnetometer is the only absolute yaw reference you have.

## References

[96] Mario Garcia. AHRS: Attitude and heading reference systems (python library). Software library, version 0.4.0, MIT license, 2025. URL <https://github.com/Mayitzin/ahrs>.

[170] Daniel Laidig. VQF: A versatile quaternion-based filter for IMU orientation estimation (software). Software library, version 2.1.2, MIT license, 2026. URL <https://github.com/dlaidig/vqf>.

[171] Daniel Laidig and Thomas Seel. VQF: Highly accurate IMU orientation estimation with bias estimation and magnetic disturbance rejection. *Information Fusion*, 91:187–204, 2023. doi: [10.1016/j.inffus.2022.10.014](https://doi.org/10.1016/j.inffus.2022.10.014). Preprint: [arXiv:2203.17024](https://arxiv.org/abs/2203.17024).

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[347] x-io Technologies. Fusion: AHRS sensor fusion algorithm (imufusion python package). Software library, version 1.3.0, MIT license, 2026. URL <https://github.com/xioTechnologies/Fusion>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Benchmarking on Real Data: A Method Bake-Off", Section 4.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/benchmarking-on-real-data/

```bibtex
@incollection{mohamed2026nvmt-4-5-benchmarking-on-real-data,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Benchmarking on Real Data: A Method Bake-Off}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {160--164},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/benchmarking-on-real-data/}
}
```

## For AI agents

- What this is: Section 4.5 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/benchmarking-on-real-data/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/benchmarking-on-real-data/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
