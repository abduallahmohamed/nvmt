# 8.8 Case Study: Tracking Through a Satellite Dropout

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 341 to 345.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/case-study/>

> **Key Idea**
>
> Satellite fixes are withheld for one minute at four places on one route. In the median, either increment cuts the coasting error several times over, constant velocity edges the learned model, and the battery exposes defects the outage hides.

The study uses one route, one masked outage moved to four different places on it, and three motion models. The tracker is unchanged from chapter 6: the same loosely-coupled error-state filter, the same conditioned inertial and satellite streams, the same metrics of section 6.6. What varies is the increment measurement that corrects the inertial propagation while fixes are missing. The inertial process model itself continues in every arm, that is, in each of the setups compared. The first arm is the chapter’s baseline, the inertial process model of eq. (6.3) coasting alone. The second is a well-tuned constant-velocity model, tuned as section 7.2.1 insists it must be, from the platform’s own measured accelerations and not by hand. The third is the learned model of section 8.1, wired in as the gated measurement of section 8.7 with a calibrated covariance (section 8.5). It is run a second time with its raw covariance, to show what the calibration changes.

The outage is masked, not found. Real satellite fixes are withheld from the filter over a chosen window while the reference trajectory keeps running. That is the only way to get a controlled comparison. A naturally occurring outage differs in length, geometry, and motion from one run to the next, so it cannot separate the model’s contribution from the route’s. The mechanics of coasting through the gap are in section 6.9.

This study compares motion-model increments over the identical gap. It judges them both by the tracker-level metrics of section 6.6 and by the model-level battery of section 8.6. A model can win the position error over the gap and still be the wrong thing to ship, if it drifts while standing still or carries a scale error the outage happens not to show.

The heading varies too. Every increment here, hand-written or learned, is a displacement in a course-anchored frame, and something has to supply the course that turns it into the navigation frame (section 8.1). The study runs each increment under three sources of that course, named by what each is allowed to see.

The *gyro-carried course* takes the filter’s course at the last fixes before the gap and propagates it through the gap with the bias-corrected yaw gyro, its sign fixed on the validation track. This is the ordinary dead-reckoning heading. The *tracker course* is the tracker’s own course estimate at each window start: the direction of the filter’s velocity when the clone opens, held at its last value when the filter is nearly stationary. The *reference course* is read from the reference trajectory at each window start. It uses truth and no device has it, so its column is an upper bound on what a heading source could deliver, not a result. The choice among the three was not fixed before the runs, so all three print side by side and no one of them is declared the answer.

Know two limits before you read the numbers. First, the training corpus is small and narrow, and that was not a choice. An authoritative license check of every candidate cleared no pedestrian inertial dataset with the subject and carry-mode diversity this literature trains on, and the book will not compute numbers from a non-commercial one (section 8.1). Second, the reference trajectory is planar, so every error reported here is horizontal, exactly as in section 6.11. Neither limit is a reason to skip the experiment. Both are reasons to read the result as a bounded measurement and not as a benchmark.

**Table 8.3.** The same comparison at four placements of the same sixty-second outage, on one route, under three sources of the heading that turns each increment into the navigation frame. Median horizontal error against the independent foot-mounted reference, in metres, with the two-dimensional alignment fixed on the full-fix run so that re-aligning cannot absorb the drift. *Gyro* is the filter’s course at the last fixes carried through the gap by the yaw gyro, *Trk.* is the tracker’s own course estimate at each window start, and *Ref.* is the reference course, which uses truth and is printed as an upper bound on what a heading could give. Coasting uses no increments, so it has one column. The result is the whole sweep, not any one of its rows. Read down each column before reading across, and note that the coasting filter’s own column varies by a factor of nearly eighteen from the best placement to the worst. The bottom row is the median across the four placements, and it is the only summary this experiment supports.

| Starts at | Coast | Constant velocity: Gyro | Constant velocity: Trk. | Constant velocity: Ref. | Learned, recalibrated: Gyro | Learned, recalibrated: Trk. | Learned, recalibrated: Ref. | Learned, raw: Gyro | Learned, raw: Trk. | Learned, raw: Ref. |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| $60$ s | $78.3$ | $12.1$ | $18.8$ | $11.0$ | $13.6$ | $25.5$ | $12.3$ | $13.7$ | $25.8$ | $12.3$ |
| $120$ s | $98.8$ | $9.4$ | $13.6$ | $5.7$ | $7.4$ | $18.0$ | $7.8$ | $7.6$ | $19.4$ | $7.9$ |
| $180$ s | $5.6$ | $13.7$ | $11.2$ | $9.2$ | $16.1$ | $16.3$ | $11.6$ | $16.2$ | $18.6$ | $11.7$ |
| $240$ s | $50.7$ | $21.2$ | $19.1$ | $13.5$ | $22.0$ | $14.6$ | $9.7$ | $22.0$ | $16.4$ | $9.7$ |
| Median | $64.5$ | $12.9$ | $16.2$ | $10.1$ | $14.8$ | $17.1$ | $10.6$ | $14.9$ | $19.0$ | $10.7$ |

**Three motion models through one masked satellite outage.** The route is the book’s main pedestrian recording. It is a real walk, against the same kind of independent foot-mounted reference trajectory the tracker was benchmarked on in section 6.11. Fixes are withheld for $60$ seconds, which removes $60$ of them, and the model contributes $60$ one-second increments across the gap. The whole experiment is then repeated with the same gap starting at four different points on the route, and under each of the three heading sources. The corpus behind all of it is half an hour of walking, six tracks by two people, one carry mode, no running.

> **Field Note: The case-study setup**
>
> Dataset: ULISS, held-out walker, independent foot-mounted reference. One $60$-second fix outage at four start points, three heading sources, coast against constant velocity against the learned model (raw and recalibrated covariance). Corpus: half an hour, six tracks by two walkers, one carry mode; the model trains on the other walker.

The data is split between *people*. Two tracks of the first walker train the model, a third chooses its hyperparameters, and all three tracks of the second walker are held out. This route is one of those held-out tracks, so the model has never seen this walker. The loader raises an error if a scored route appears in the model’s training or validation list, so the code enforces the split. The same single set of weights is used everywhere in this chapter.

With two subjects the split can also be drawn the other way. This is the fold that trains on the first walker, and section 8.6 reports what happens to the per-bucket ordering when the fold is reversed. So the outage comparison here is a single-fold result on a single route.

Splitting between people and not between recordings avoids an error that is common in this literature and easy to miss. Training windows are cut at a tenth-of-a-second stride, so successive training examples overlap almost completely. Any split drawn inside a single track therefore leaks by construction: the window just before the boundary and the window just after it share nine tenths of their input.

Table 8.3 is the result. Start with the coasting column. Coasting on the inertial stream alone lands at a median of $64.5\,\mathrm{m}$ across the four placements. That is what this unaided inertial stream does over a minute, and it is why the tracker of chapter 6 needs fixes.

Next read the columns a device could produce. With the gyro-carried course the median falls to $12.91\,\mathrm{m}$ for constant velocity and $14.84\,\mathrm{m}$ for the recalibrated learned model. With the tracker’s own course it falls to $16.19\,\mathrm{m}$ and $17.14\,\mathrm{m}$. Either way the coasting median is cut by roughly four to five times.

The reference-course columns then say how much of the remaining error belongs to the heading. Given a course no device has, the same two increments reach $10.10\,\mathrm{m}$ and $10.63\,\mathrm{m}$, about a sixfold cut. That is the best a heading source could do, not a figure to quote for the system.

The ordering between the two increment models is the same under all three sources. Constant velocity has the lower median across placements, by about thirteen percent with the gyro-carried course, about six percent with the tracker course, and about five percent with the reference course, where the ratio of the two medians is $0.950$. That is the observed ordering on this route. It is not a statistical equivalence test, evidence of equivalence, or a population-wide ranking. The learned arm wins exactly one placement under each heading source, and not always the same one. It wins the placement starting at $240$ seconds under the tracker course and the reference course, and the one starting at $120$ seconds under the gyro-carried course.

The two deployable sources do not rank the same way at every placement either. The gyro-carried course has the lower median overall. Yet the tracker course is ahead of it at the last two placements for constant velocity and at the last one for the learned model, so this table does not choose between them. Figure 8.9 draws the individual runs: the tracks through one masked minute under the reference course, with the whole sweep beneath them under all three heading sources.

Two further readings of that table matter more than the winner. First, at the placement starting at $180$ seconds, coasting beat *every* increment under every heading source, at $5.6\,\mathrm{m}$ against $9.2$ for the best fused run even with the reference course. Fusing an increment is not free. It is a measurement like any other, and a measurement can pull a good estimate away from the truth.

Second, the coast column itself ranges from $5.6$ to $98.8\,\mathrm{m}$, a factor of nearly eighteen, across four placements of the identical gap on the identical route. This sweep does not explain that spread. The obvious candidate is the state the filter was in when the fixes stopped, with its velocity and heading more or less converged. Against that, the coast column is not ordered by how long the filter had been running: it reads $78.3$, $98.8$, $5.6$ and $50.7\,\mathrm{m}$ at the four placements taken in time order. Nor does anything here separate the filter’s state before the gap from what the walker did inside it.

What the sweep does establish is a smaller placement spread with either increment model. With the reference course the four placements span a factor of $2.4$ under constant velocity and $1.6$ under the recalibrated learned model, against the coasting arm’s nearly eighteen. No column for the two deployable heading sources spans more than about a factor of three. This is a reduction in the observed spread. It does not identify the mechanism or guarantee that adding an increment helps at every placement.

Keep the per-window and filter-level measurements together. With both models given the same deployable input state, the constant-velocity model has about $2.2$ times lower median per-window error (section 8.2). In the outage experiment its median across placements is between about five and thirteen percent lower than the recalibrated learned model’s, depending on the heading source. The two answer different questions and treat the frame differently. In every outage run the frame of each increment is supplied and then treated as exact. So the two deployable sources show what a heading error costs when the filter does not model it, and none of the three demonstrates compensation for an uncertain historical heading. The nearby outage medians do not erase the learned model’s per-window error or its other failure modes.

The last block of columns compares two covariance choices for the same learned predictions. Here “recalibrated” means multiplying the reported variance by a single global factor of $2.62$. It was measured as section 8.5 describes, on the validation track, which the walker who trained the model recorded. It is not the monotone quantile map that section recommends.

With the reference course the recalibrated version has the lower median at all four placements, the closest being $9.65$ against $9.66\,\mathrm{m}$ at $240$ seconds. Its median across placements is $10.63\,\mathrm{m}$ against $10.67\,\mathrm{m}$ for raw covariance. A nominal one-sided sign test on four independent signs would give $p=0.0625$. These placements share one recorded route, so that calculation does not establish independent trials or a population effect. The direction repeats under the tracker course at all four placements, $17.14$ against $19.00\,\mathrm{m}$ in the median. It repeats under the gyro-carried course at three, where the fourth agrees to the printed decimal and the medians are $14.84$ and $14.95\,\mathrm{m}$.

The margins are small, and the reason is the main finding of this comparison. The factor a deployed system can measure, on data from the walker it trained on, is $2.62$. The same diagnostic on the held-out walker reads $20.6$ (section 8.5). Both are factors on the variance. So after the validation factor is applied, the variance fed to the filter is still too small for the new walker by a factor of about $7.8$, which is about $2.8$ on the standard deviation. A product would face the same split, since its users are never in its validation set. But the change of walker is not the whole cause. Section 9.8 follows the consequence to the level of the whole tracker. There the reported uncertainty region covers the truth far less often than its nominal level, and returning fixes are gated. It fails on the validation walk too, where the factor was measured: a region meant to hold the truth $0.90$ of the time holds it $0.11$ of the time.

This result supports a limited conclusion. Covariance changes alter the weighting of the same predictions, and the smaller raw covariance does not win on this held-out route. Recalibration can reduce the influence of a wrong output, but it does not bound the resulting track error. Accuracy, innovation behavior and failure modes still have to be measured under the deployed motion and frame assumptions.

The outage result is not the whole verdict, and the battery scalars show why. On the held-out walker the learned model’s standing-still drift is $1.60\,\mathrm{m}$ per minute of hallucinated path length against a position drift rate of $0.14\,\mathrm{m}$ per minute. It invents motion at rest, and that motion holds its direction from one window to the next. For that reason section 8.6 reports the direction statistic on each stand separately and refuses to pool it. That section also finds a failure these two medians do not show, a single stationary window carrying a half-metre prediction. Know about it before you quote either number.

The learned model’s scale ratio is $0.66$, meaning it under-predicts distance travelled by a third. Section 8.6 defines both scalars and scores the constant-velocity rung on the same windows. At rest the two are level, $1.43\,\mathrm{m}$ per minute for the hand-written rung against the learned model’s $1.60$. On scale they are not: the hand-written rung reads $1.035$ against $0.66$. Shrinking every distance by a third is a defect the classical rung does not share, and this outage happens not to show it. Finding such a defect before the model ships is what the battery is for.

Three further limits apply to these numbers. First, the standing-still figure rests on $56$ seconds of stationary data from the held-out walker, and the corpus contains no mid-walk stop long enough to measure a rate against at all. Every long stop sits at the start of a record, before motion has disturbed the biases, so what is measured is a floor on the drift and not a typical value. Second, the scale ratio is a ratio over the held-out walker’s three tracks. It has no confidence interval, because three tracks by one person are not a sample that supports one.

Third, each increment packet carries a fixed externally supplied transform built from whichever course its column names (section 8.1). The packet update is conditional on that transform: its measurement Jacobian has no block for the clone’s attitude. It does not implement the uncertain-anchor frame derivative of eq. (8.4). The gyro and tracker columns therefore measure what an imperfect heading costs when the filter is told nothing about its error. They do not measure a filter that models that error or recovers from it. A deployed system must supply and validate its own heading and frame-uncertainty model. Heading degradation remains a reason to use the fallback ladder of section 8.7.3.

> **Pitfall**
>
> Before reading any comparison, check what each baseline was allowed to see. A constant-velocity rung given the *true* speed in each window scores the reference trajectory, not the model. Here it gets the tracker’s own speed when the fixes stop, held across the gap. A baseline too strong hides a real result as surely as one too weak fabricates one. Write this down before looking at which line won.

On this held-out route the learned model has no aggregate advantage over constant velocity, under any of the three heading sources. Its win at one placement establishes neither superiority nor equivalence, and the nearby medians do not either. The assessment battery is still needed. A model can improve one outage while inventing motion at rest, carrying a scale error, or reporting the wrong uncertainty. Report those failures beside the outage result, and do not let one scalar choose the model.

![Top: a route map shows the full coast excursion during the 120–180 second masked outage and an inset of the three fused tracks, which are drawn under the reference course and marked as the upper bound. Bottom: three panels of logarithmic error dots, one per heading source (gyro-carried course, tracker course, reference course), each retaining every placement and estimator plus the median; the reference-course panel is tinted as an upper bound. Constant velocity has the lower median in all three, while the individual winners change with placement. Packet frames are supplied and fixed.](../img/07_case_study_frames.svg)

**Figure 8.9.** The same sixty-second outage masked at four points on a real pedestrian route walked by the held-out subject, scored against an independent foot-mounted reference. The upper panel draws the $120$–$180$ s placement at full coast extent with an inset of the three fused tracks. The fused tracks on the map exist only under the reference course, which uses truth, and are marked as the upper bound. The lower panels compare all four placements and their median as error dots on a logarithmic axis, once per heading source: the gyro-carried course and the tracker course, which a device can supply, and the reference course, tinted as the bound. Alignment is fixed on the full-fix run, so re-alignment cannot absorb drift. The median error across placements is $64.5$ m coasting. Constant-velocity and recalibrated learned increments bring it to $12.9$ and $14.8$ m with the gyro-carried course, $16.2$ and $17.1$ m with the tracker course, and $10.1$ and $10.6$ m at the reference-course bound. Coasting wins at the $180$ s placement in every panel. The frame of each increment is supplied and fixed; historical heading recovery is not tested. Real ULISS data, with injected fix withholding. Source: `book/figures/07_case_study_frames.py`.

> **Code Pointer: The case study end to end**
>
> One script: load the real route, mask the fixes, run the tracker of chapter 6 once per process model (raw and recalibrated covariance) behind the interface of section 7.2, and cache the metrics of section 6.6 and the battery of section 8.6. Fixed seed; tests fail if a scored track is in the training index.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: Tracking Through a Satellite Dropout", Section 8.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/case-study/

```bibtex
@incollection{mohamed2026nvmt-8-8-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: Tracking Through a Satellite Dropout}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {341--345},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/case-study/}
}
```

## For AI agents

- What this is: Section 8.8 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
