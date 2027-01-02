# 4.8 Operating the Filter: Dropouts, Delays, and Degenerate Motion

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 169 to 172.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/operating-the-filter/>

> **Key Idea**
>
> Real streams arrive late, missing, clipped or at mixed rates. The predict-correct loop absorbs most of this: skip the bad sample, keep predicting on the gyroscope, and take time from timestamps. Track the down direction well, because heading depends on it.

A filter that works on a clean recording is not yet a filter that works. The predict-correct structure of section 4.2.1 is unusually forgiving of the messes a real sensor stream throws at it, but only if you handle them deliberately. This section is the operational layer, what to do when a sample is late, missing, clipped, or uninformative.

**A missing sample is a non-event, if you let it be.** Sensors drop samples. A bus glitches, a buffer overflows, a driver stalls, and the reading you expected never arrives. The predict-correct split makes this a non-event: the *predict* step needs only the gyroscope, so when a correction sample goes missing the filter simply predicts and does not correct, coasting on the gyroscope until the next good sample resumes the correction. Nothing special is required; the recursion already does the right thing. What you add is bookkeeping, a timeout that declares a sensor failed if its samples stop for too long and a health flag downstream can read. It is the same per-sample flag the conditioning stage raises over a corrupted stretch (section 3.7), and the filter’s answer to either is to coast. The one real question is how long coasting stays acceptable, and chapter 1 already answered it: the gyroscope drifts at its bias-instability and angle-random-walk rate (section 1.5), so a device that must hold heading to a degree needs a correction before the drift budget of that degree runs out. Measured, the grace is real: through a thirty-second magnetometer gap injected into a real trial a well-calibrated filter’s heading coasts from about a degree to a median of $3.7^\circ$ and a worst case near $6^\circ$, then re-converges within four seconds of the field returning, while tilt holds throughout (worst $1.3^\circ$) because the accelerometer never stopped (fig. 4.7). Coasting is free for a moment and expensive for a minute.

> **Field Note: How long can you coast?**
>
> Without corrections, heading error grows roughly as bias times elapsed time plus angle random walk times its square root (eq. (1.11)). Over a few seconds an industrial gyro loses a fraction of a degree; a consumer part can lose several. Size the dropout timeout against the accuracy you owe, not a round number.

**Timestamps drive time, not sample counts.** The predict step integrates over an interval $\Delta t$, and that interval must come from the samples’ *timestamps*, never from an assumed rate. Real streams jitter: a nominal $100\,\mathrm{Hz}$ IMU delivers samples $9$ to $11\,\mathrm{ms}$ apart, later still under load, and integrating each as if it were exactly $10\,\mathrm{ms}$ injects an error proportional to the jitter. Worse, samples can arrive out of order across sensors that travel different paths to the fusion node, introduced for the position tracker in section 6.9 and handled in full in chapter 11. Delivery jitter does not change an acquisition interval whose timestamps remain correct. Drive every $\Delta t$ from a common clock (section 1.8.7), buffer briefly and process in timestamp order, and treat a sample whose timestamp predates the current estimate as either a small rewind-and-replay or, if that is too costly, a drop. A filter fed the wrong $\Delta t$ is wrong in a way no tuning fixes.

**Multi-rate fusion is the structure’s quiet superpower.** The most common real configuration is multi-rate: the IMU streams at $100$ or $200\,\mathrm{Hz}$, the magnetometer at $50\,\mathrm{Hz}$ or slower, GNSS at a few hertz, each on its own schedule. You do not need to resample anything. The predict-correct structure handles it natively: propagate using the fast IMU stream, and apply each other sensor’s *correct* step at its measurement epoch, with that sensor’s own measurement noise $\boldsymbol{R}$. If the epoch falls between inertial ticks, integrate to it under a declared input model, correct, and integrate the remaining interval. This does not require interpolating the reference measurements or waiting for every sensor to align. An observation that arrives after the filter has passed its epoch instead needs the delayed-update handling of sections 11.3 and 11.4. This is one of the real reasons the recursive form won, fusing sensors at wildly different rates is not a special case bolted on, it is what the update step already does, one sensor at a time. And it costs little: heading is a slow state, so even a thirty-times-slower magnetometer barely costs accuracy, the median heading error rising from half a degree to about one and the worst case staying near three (fig. 4.7). That is the real reason production runs the magnetometer slow and the gyroscope fast: the fast sensor carries the information rate, the slow one only anchors it, and anchoring tolerates a leisurely schedule. In implementation this needs no special case at all, the filter skips any non-finite measurement, so marking a missing or intentionally dropped magnetometer sample as `NaN` is the whole mechanism, the same one line of behaviour serving a dropout and a decimated feed alike.

> **Practice note**
>
> Predict at the highest rate you have, usually the gyroscope; give every other sensor its own correct step at its observation’s epoch, with its own $\boldsymbol{R}$. Arrival triggers processing; the measurement timestamp chooses the state. Do not resample, and do not wait for sensors to align. Interpolating a reference helps only for a sensor slow relative to its motion, and is a refinement, not a requirement.

![Two panels. (a) Heading error versus time across a 30-second magnetometer-dropout window: the estimate coasts on the gyroscope through the gap to a median of a few degrees and re-converges within four seconds when corrections resume, while a thin tilt-error trace stays flat near a degree. (b) Heading error versus magnetometer rate: decimating the magnetometer to a thirtieth of the IMU rate raises the median heading error from half a degree to about one and the worst case to near three](../img/03_practical.svg)

**Figure 4.7.** The predict-correct structure under messy real streams. *(a)* Through a thirty-second window with the magnetometer withheld (real trial otherwise), the filter coasts on the gyroscope: heading error rises to a median of $3.71^\circ$ and a worst case of $5.89^\circ$ across the gap (about $1.06^\circ$ with the magnetometer on), then re-converges within $3.9\,\mathrm{s}$ once corrections resume. The thin tilt-error trace stays low through the gap, worst $1.32^\circ$, because the accelerometer never stopped, so the dropout costs heading and leaves tilt untouched. The coast is modest because a well-calibrated gyro coasts gracefully, resilience rather than a blowout. *(b)* Running the magnetometer asynchronously at a fraction of the IMU rate barely costs accuracy, heading P50 rising only $0.50^\circ \to 0.76^\circ \to 1.11^\circ$ and the worst case staying near three degrees ($2.43^\circ \to 2.46^\circ \to 3.24^\circ$) as the field is decimated from full rate to a sixth and then a thirtieth, because heading is a slow state. This is why production runs the magnetometer slow and the gyroscope fast. Real BROAD data [172]; the withheld window in (a) and the decimation in (b) are the only injected elements. Source: `book/figures/03_practical.py`.

**Saturation: a clipped sample is a lie, drop it.** Under violent motion a gyroscope or accelerometer hits its full-scale range and *clips*: the reading rails at the maximum and stops tracking the true motion (section 1.3.5). A magnetometer saturates near a strong field the same way. A clipped sample is not a noisy measurement, it is a wrong one, and feeding it to the filter corrupts the state. Detect it, a reading sitting exactly at the rail value is the tell, and when you see it, do not update from that sample: predict through it and wait for the sensor to come back into range. A short clip can often be reconstructed upstream at the conditioning stage before it ever reaches the filter (section 3.5); dropping and coasting is the filter’s complement to that repair, for clips too long to reconstruct, and the conditioning stage’s rail flag (section 3.7) is what tells the filter which samples those are. Recovery is then a warm re-start, the filter re-converges from wherever the clipped interval left it, and the cost of that re-convergence is exactly the cold-start transient of section 4.4, shorter because the state is only somewhat wrong rather than unknown. If a violent event clips long enough that the coast budget is blown, re-initialize from the first clean sample as a full cold start.

**Some motion carries no information.** A filter can stop converging not because it is broken but because the motion is not exciting the states it needs to estimate. A device held perfectly still in 6DOF has no way to observe a slow yaw drift, there is no rotation to reveal it; a platform rotating steadily about the gravity axis leaves the gravity direction unmoved, so the accelerometer sees nothing new and any error along that axis persists. This is the observability lesson of section 2.4 at the filter level: estimation needs excitation, and a gyroscope bias or a hard-iron offset becomes observable only when the motion moves the field or the gravity vector across the body frame. The practical tell is in the covariance: if $\boldsymbol{P}$ stops shrinking in some direction, that direction is unobservable under the current motion, and no amount of waiting fixes it, only a maneuver that excites it will. Do not mistake an unexcited state for a converged one.

**Configure the signal chain upstream.** A fusion filter is only as good as the samples handed to it, and the pre-fusion signal chain that chapter 3 built is part of the filter’s correctness, not a separate concern. Set the anti-alias and vibration low-pass filters on the accelerometer and gyroscope correctly, before the fusion step, exactly as section 1.8.6 laid out, so aliased vibration never reaches the estimator as phantom motion. And avoid the classic footgun below.

> **Warning: Never high-pass the accelerometer in an attitude pipeline**
>
> High-passing the accelerometer to “remove the DC offset” is the DC trap of section 3.4.1: that DC component *is* gravity. The correct step loses its tilt reference (section 4.1.1) and the filter coasts on the gyroscope forever with nothing to bound its drift. Low-pass the accelerometer to reject vibration, never high-pass it.

**The down direction is a first-class output, and it sets heading.** Name it explicitly: the filter’s estimate of *down*, the gravity direction in the body frame, is not a byproduct, it is a tracked quantity in its own right, and its quality feeds heading directly. Recall from section 1.6.3 that a magnetometer heading is trustworthy only when the field is tilt-compensated, projected onto the horizontal plane, and that plane is defined by the estimated down direction. So an error in the tracked down leaks straight into heading: tilt the assumed horizontal by an angle and the projected field rotates with it, and because the field dips by the local inclination $I$, a given down-error is amplified into heading error by roughly $\tan I$, the same dip geometry sections 1.6.3 and 2.2.10 used. At the steep mid-latitude dips where $\tan I$ is large, a degree of tilt error can become a couple of degrees of heading error. The lesson is that heading accuracy is bounded by tilt accuracy, so the accelerometer’s job in a 9DOF filter is double: it fixes tilt *and*, through tilt, it conditions the magnetometer’s heading. Track down well and heading follows; track it poorly and the cleanest magnetometer in the world cannot save the heading.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Operating the Filter: Dropouts, Delays, and Degenerate Motion", Section 4.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/operating-the-filter/

```bibtex
@incollection{mohamed2026nvmt-4-8-operating-the-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Operating the Filter: Dropouts, Delays, and Degenerate Motion}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {169--172},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/operating-the-filter/}
}
```

## For AI agents

- What this is: Section 4.8 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/operating-the-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/operating-the-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
