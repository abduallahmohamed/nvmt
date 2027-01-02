# 6.9 When the Stream Misbehaves: Outages, Dropouts, and Late Fixes

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 240 to 243.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/when-the-stream-misbehaves/>

> **Key Idea**
>
> Real streams have gaps, late samples and clipped samples. Coast honestly through a satellite gap and let the uncertainty grow; treat a lost or clipped inertial sample as the harder failure; and fuse a late fix at the time it describes, not when it arrives.

A tracker that works on a clean recording is not yet a tracker that ships. Real streams have gaps, arrive late, and sometimes are not processed in real time at all. This section introduces the failure modes a production system meets and the basic handling for each, and it forward-refs the deeper treatments to come; the point is to prepare the reader, not to solve every case here. The one-home discipline holds throughout. Section 4.8 already built the estimator-side mechanics of a missing, late, or clipped sample: coasting on prediction, driving the step from timestamps, fusing sensors at their own rates. Section 3.5 already built signal-level saturation detection. Neither is re-taught here. What is new is what each does to a position and velocity track.

**A missing fix, and a sequence of them.** A single missing satellite fix is a non-event, exactly as a missing attitude reference was for the attitude filter (section 4.8): the predict step needs only the inertial stream, so the filter predicts and does not correct, coasting until the next fix arrives. What changes for a position tracker is the cost of coasting. An attitude filter coasting through a magnetometer gap loses heading only linearly, a degree or two of gentle gyroscope drift, while its tilt stays bounded because the accelerometer never stops correcting it. A position filter coasting through a satellite outage loses position as time squared (section 6.1), because the inertial error double-integrates. A sequence of missing fixes, the outage window under a bridge or in a tunnel, is where this bites. The track drifts away, and, crucially, the covariance grows to match, so the filter knows it is lost: its reported uncertainty balloons. That growing covariance is the healthy behavior. The failure is a filter whose covariance stays tight through an outage, because when the fixes return it rejects the very fix that would end the outage, the gate death-spiral of section 6.7. When fixes do return, the position snaps back within a second or two, and on the real route the track is back on its no-outage path within about ten seconds. Heading can lag behind position, the same barrier the cold start hit (section 6.5), because the fix observes position directly and heading only through turns. The covariance collapses channel by channel as each re-settles. How far the track drifts during the outage depends on the sensor grade and is bounded only by the physics of section 6.10. On the real pedestrian route a thirty-second outage drifts the position by a median of about a hundred and forty-five meters, growing sharply the longer the receiver stays dark. That is far more than the unaided-integration budget section 1.5 works out for a part of this grade, and the reason is the starting condition rather than the physics: those laws assume a coast that begins from a perfectly known state, while this one begins from whatever attitude and velocity error the filter happened to be holding when the fixes stopped. A standing tilt of about two degrees, an unremarkable attitude error for a carried pedestrian device, is on its own enough to account for a drift of this size.

Whether that coast is worth having depends on what it is compared with. The simplest rival needs no inertial sensor: carry the last fix on at the speed and course the receiver reported with it. Table 6.3 runs both over the same gaps. On foot the simple rule wins, 16 meters against 145 on the gaps above and 19 against 42 over six walks, where the tracker is the better of the two in 22 of 108 gaps. On a car started from the satellite course it is the other way round, 51 meters against 152, and the tracker is better on 20 of 22 drives. That start is what makes the difference: the same tracker started facing north misses by 403 meters, worse than holding the speed. So choose by platform. On foot, with the heading of a hand-held sensor unknown, hold the last speed and course through a gap like this one. On a vehicle, take the heading from the satellite course while the fixes last, then coast on the inertial sensors.

**Table 6.3.** Thirty seconds without satellite fixes: horizontal error at the end of the gap, in meters, lower is better, for the tracker and for the last reported speed and course held. Each cell is the median, then the ninetieth percentile. Gaps of one walk overlap, so they are not independent trials; the car reference is a pseudo-truth. Source: `book/code/06_outage_gating.py`.

| Gaps | Count | Tracker | Hold last speed |
| --- | --: | --- | --- |
| The walk of this chapter | 20 | 145 / 566 | 16 / 58 |
| Six walks | 108 | 42 / 155 | 19 / 44 |
| Cars, satellite-course start | 22 | 51 / 113 | 152 / 346 |

The coast shape, error and reported uncertainty rising together and then snapping back when the fixes return, is what fig. 6.9 shows on a shorter representative window. The operational job here is to coast honestly, flag the outage, and absorb the re-acquisition step.

![Coasting through an outage. Across a fifteen-second satellite-outage window masked into the real route, the position error grows roughly as time squared while the receiver is dark, reaching about forty-five meters, and the reported one-sigma envelope grows...](../img/06_outage.svg)

**Figure 6.9.** Coasting through an outage. Across a fifteen-second satellite-outage window masked into the real route, the position error grows roughly as time squared while the receiver is dark, reaching about forty-five meters, and the reported one-sigma envelope grows with it to about twenty-five meters, so the filter’s uncertainty stays honest about the drift itself. When fixes return the track snaps back in a re-acquisition step, and within about ten seconds the track is back on the path it follows with no outage at all. The error that then climbs past the reported uncertainty is also present without the outage: it belongs to this stretch of the route, not to the coast. A covariance that failed to grow during the outage would reject the returning fix. Real pedestrian data. Source: `book/figures/06_outage.py`.

**Late samples, and a dropped or clipped inertial stream.** The step size $\Delta t$ must come from the samples’ timestamps, never from an assumed rate (section 4.8); the stakes are simply higher for a position tracker, because $\Delta t$ enters twice through the double integration, so a wrong step injects a position error that grows quadratically rather than linearly. There is also an asymmetry worth internalizing: a dropped inertial sample is worse than a dropped fix. A missing fix costs a correction, but a missing inertial sample costs the prediction itself, because the inertial stream is the process model. When the fix stream stops the filter still propagates; when the inertial stream stops the filter has nothing to propagate on, so it must hold the last state and inflate the covariance quickly, and a long inertial gap is a harder failure than a long satellite gap. Size that timeout tighter. Finally, a saturated inertial sample is the one that does lasting damage. A hard footstrike clips a low-range accelerometer and a fast turn clips a low-range gyroscope, and section 3.5 showed how to detect the rail on the raw signal. A clipped accelerometer sample reads systematically too small, so integrating it biases velocity and then position low, and because it double-integrates, even a brief clip during a dynamic moment leaves a lasting position offset. The tracker’s defense is to treat a flagged sample as missing and coast, not to fuse it: the health flag section 3.7 raises is there to tell the filter to skip a railed sample, because a clipped sample fused as if it were real is worse than no sample at all. That is the loop the conditioning chapter opened, and a deployed tracker has to close it.

**Batching and out-of-sequence measurements.** Real-time and batch systems both face an ordering problem. Samples from different sensors travel through different acquisition, processing, and transport paths, so arrival order need not match measurement-time order [80, 110]. A fix can arrive after the filter has propagated beyond its timestamp, even when both sensors sample regularly. Fusing that fix as if it described the current state forms a residual between different physical epochs. This is the out-of-sequence measurement (OOSM) problem [25, 26]. A slower sampling rate alone does not cause it: the issue is which epoch the observation describes relative to the state being corrected.

A short reorder buffer buys time for arrivals and processes them in measurement-time order, at the cost of delaying the estimate it publishes. This works only for arrivals inside its waiting budget; sorting a batch cannot repair an earlier state already processed outside that batch. For a fix that still arrives late, rewind to a checkpoint before its timestamp, insert the fix, and replay all later propagations and measurement updates with their covariance and gates. Alternatively, a retrodiction method can transfer the old observation’s information into the current estimate using retained cross-time uncertainty [25]. Separate saved means and covariance matrices at the two times are insufficient: their error cross-covariance, or equivalent retained information, is what connects the correction to the present. The event bookkeeping belongs to section 11.4; keeping historical states explicitly and retaining an editable recent trajectory are developed in sections 11.5 and 11.6.

Queues need an explicit overflow and out-of-history policy in either deployment. Record dropped events and preserve the surviving timestamps, so an inertial gap is visible to the predictor rather than silently filled with the nominal step size. Choosing what to retain also chooses which evidence the estimator will have; section 11.7 connects that choice to the history and compute budget.

> **Practice note**
>
> Timestamp acquisition on a common time base and process events in measurement-time order. If an observation describes a state already passed, use a declared replay or historical-update method, or drop it with a recorded reason. Recompute affected corrections and covariance when replaying, and make both the queue policy and the age of the published estimate explicit.

## References

[25] Yaakov Bar-Shalom. Update with out-of-sequence measurements in tracking: Exact solution. *IEEE Transactions on Aerospace and Electronic Systems*, 38(3):769–777, 2002. doi: [10.1109/TAES.2002.1039398](https://doi.org/10.1109/TAES.2002.1039398).

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[80] Jay A. Farrell. *Aided Navigation: GPS with High Rate Sensors*. McGraw-Hill, New York, 2008. ISBN 978-0-07-149329-1.

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "When the Stream Misbehaves: Outages, Dropouts, and Late Fixes", Section 6.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/when-the-stream-misbehaves/

```bibtex
@incollection{mohamed2026nvmt-6-9-when-the-stream-misbehaves,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{When the Stream Misbehaves: Outages, Dropouts, and Late Fixes}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {240--243},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/when-the-stream-misbehaves/}
}
```

## For AI agents

- What this is: Section 6.9 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/when-the-stream-misbehaves/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/when-the-stream-misbehaves/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
