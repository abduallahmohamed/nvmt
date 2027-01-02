# 9.8 Case Study: What the Predictor Adds to the Complete Tracker

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 384 to 390.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/case-study/>

> **Key Idea**
>
> On foot, the gain through an outage comes from the course the gyro carries. A simple rule that holds the last speed and turns with the gyro is at least as good as the learned system on these walks. A re-issued forecast on top, fused at the weight an honest rule allows, adds almost nothing. A route offers what the inertial stream lacks.

What does a forecast add to a tracker that already works? This section runs four setups on the same satellite outages. It starts from the inertial coast of chapter 6, moves to the complete tracker of chapter 8, and then adds the predictor. The last setup is an ideal route.

## The ladder

The four setups form a ladder, and each setup is a rung. This is a ladder of experiments, not the fallback ladder of section 8.7.3.

- **Coast.** The tracker of chapter 6 with the fixes masked. The inertial stream drives the state and nothing corrects it. This is the same arm as the coast-alone column of table 8.3, over different outage placements.
- **System.** The complete tracker: the same filter, with the learned increment of section 8.7 entering through the gap. The increment’s covariance is scaled by a factor measured on a validation recording.
- **System plus forecast.** The learned forecast of section 9.3.9 added on top. It enters as an absolute-position pseudo-measurement (section 9.5), alongside the learned increment and not through it. Each predicted position offered to the filter, one per forecast horizon, with its covariance, is called a *packet*.
- **Route.** The system given the reference path as a cross-track constraint, one that limits sideways error only. It is an upper bound on what a route can buy, not something a device can have.

The coast is easy to beat, so three simpler arms run on the same outages. The first holds the velocity of the last fix. The second is the system with a constant speed in place of the learned increment, under the tracker’s own course. The third holds the speed of the last fix and turns it with the yaw gyro. It has no filter and no learned model. It uses only what is known when the outage starts, which is the last fix and the tracker’s gyro bias, and then the gyro.

A forecast issued at the start of a gap reaches five seconds ahead and no further. So the forecast rung re-issues every five seconds through the gap.

A re-issued forecast starts from a posterior that has already absorbed the increments, and it shares its backbone with them. Fusing it as an independent measurement would count the same evidence twice (section 9.5). So the forecast rung uses *covariance intersection* [147]. This fusion rule assumes nothing about the correlation and inflates the whole covariance, so it is conservative by design.

## Three courses for one increment

The learned increment is a displacement in a frame aligned with the direction of travel. The filter needs it in the navigation frame, so something has to supply a course. That choice was not fixed before the runs, and it moves the result more than any rung above the system does. So all three choices print side by side, and none is declared the result.

- **Gyro-carried course.** The course of the filter’s velocity just before the outage, carried through the gap by the yaw gyro, with the gyro’s sign fitted on a validation recording.
- **Tracker course.** The course of the filter’s own velocity estimate when each increment’s window opens.
- **Reference course.** The course of the reference trajectory itself. No device has it. It is an upper bound on what a perfect heading would buy.

## The conditions

A sixty-second outage on foot is a building passage, an arcade or a station concourse. Outages of ten, thirty and one hundred and twenty seconds are run beside it. Each is placed at many points along each held-out route. At sixty seconds there are $45$ placements, of which eight do not overlap.

Two limits apply to every pedestrian number below. First, the three held-out pedestrian recordings are one walker, with the device carried one way. So each pedestrian verdict is a sign counted over three recordings, and no magnitude is claimed. Second, the outages are made by masking good fixes, so the fixes return at full quality. A real outage degrades at its edges, so the jump at reacquisition is a lower bound on a clean return.

## What each rung adds, on foot

**Table 9.8.** The ladder on the pedestrian recordings, sixty-second outages, under the three courses. Each cell is the statistic named in its row over the $45$ placements, pooled across three recordings of one walker. Errors are in metres against the two-dimensional foot-mounted reference. Cross-track error is the side-of-the-street question. The reference-course columns use the truth and are an upper bound. Coverage is the share of gap samples inside the filter’s own nominal $0.90$ region. The jump is a lower bound on a clean return of the fixes. Jitter is defined in section 9.2. The lower block sets the same system beside simpler arms on the same $45$ placements. Its last column counts the placements on which an arm ends closer to the reference than the system under the gyro-carried course.

| Error at gap end | P50 | P90 | Closer, of 45 |
| --- | --: | --: | --: |
| Coast | 134.6 | 395.7 | 0 |
| Hold the last velocity | 56.2 | 93.9 | 12 |
| System, constant speed, tracker course | 56.6 | 120.4 | 8 |
| System, learned increment, tracker course | 57.9 | 94.2 | 4 |
| System, learned increment, gyro course | 24.7 | 43.8 |  |
| Hold the last speed, turn with the gyro | 11.6 | 25.9 | 43 |
| The same rule from the tracker’s own state | 15.3 | 45.5 | 33 |

**The gain comes from the gyro’s course.** In table 9.8, compare the coast column with any system column first. The learned increment takes the median cross-track error at the end of a sixty-second outage from $68.0\,\mathrm{m}$ to between $8.3$ and $28.2\,\mathrm{m}$, depending on who supplies the course. Under the tracker’s own course it is lower on all three recordings.

The coast is a weak comparison, so read the lower block next. In total error, the system under the tracker’s own course ends at a median of $57.9\,\mathrm{m}$. Holding the last velocity ends at $56.2$, and a constant speed in the same filter at $56.6$. Under that course, at the median, the learned increment buys nothing over either. Under the gyro-carried course the system ends at $24.7$.

**A simple rule with the gyro is at least as good.** Holding the last speed and turning with the gyro ends at $11.6\,\mathrm{m}$, and it is closer than the system under the gyro-carried course on $43$ of the $45$ placements. Part of that margin is a better starting speed, the one the receiver reports. Started from the tracker’s own state, as the system is, the rule ends at $15.3$ and is closer on $33$ of $45$. Its ninetieth percentile is then level with the system’s.

The learned model does better on the three walks it was fitted or validated on: $12.6\,\mathrm{m}$ at the median against the rule’s $17.4$, over $29$ placements.

**The course sets how much.** Compare the three system columns next. The reference course is the bound, and the gyro-carried course gives up less of it than the tracker’s own course does. With one walker that ordering is an observation and not a ranking of the two deployable courses.

**The forecast adds almost nothing.** Compare each system column with the forecast column of the same course. They agree to within about a metre in every error row. The reason is in the fusion. The rule’s weight sat at its bound of $0.95$ on every packet, which is the least weight it may give the forecast. The forecast shares its backbone and its evidence with the increments, and a rule that respects that leaves it almost nothing to add.

Fused instead as an independent measurement, the same re-issued forecast reads $25.1\,\mathrm{m}$ across track under the tracker course, against the system’s $28.2$, while the coverage halves from $0.041$ to $0.021$. That lower median was bought by counting the evidence twice.

**The system is far too confident.** This finding, in the coverage row, was not looked for. The system’s covariance was scaled by a factor measured on a validation recording of a different walker. On this walker, the region that should hold the truth nine times in ten holds it about once in twenty, under every course.

The cost comes when the fixes return, because the filter rejects good ones. Over the $45$ overlapping placements it rejects $169$, $405$ and $99$ returning fixes under the gyro-carried, tracker and reference courses. The coast, with no learned term, stays conservative and rejects none. The change of walker cannot be the whole cause. On the validation walk itself, where the factor was measured, the same region holds the truth for $0.11$ of the gap samples under the tracker course, over ten placements. A filter that is confident and wrong rejects the fixes that would correct it.

## How long can the fixes be gone

![Median total error at gap end against outage length on foot. The rule that holds the last speed and turns with the gyro is lowest, the learned system under the gyro’s course is next, and the coast and the arms that do not use the gyro’s course rise far above both](../img/09p_system_outage.svg)

**Figure 9.10.** How long the fixes can be gone, on foot. Total error at the end of the outage against its length, median over placements. The two heavy lines take their course from the gyro. The coast leaves the panel after sixty seconds. Placements are pooled across three recordings of one walker, scored against a foot-mounted reference. Source: `book/figures/09p_system_outage.py`.

Figure 9.10 shows the median total error. The rule that holds the last speed and turns with the gyro is the lowest line at all four lengths.

Across track, the system’s three values below are in the order gyro-carried, tracker and reference course.

At ten seconds there is little to win: the coast is at $3.1\,\mathrm{m}$ and the system at $1.8$, $2.8$ and $1.3$. By thirty seconds the coast is at $18.8$ against $7.2$, $15.2$ and $3.2$. By one hundred and twenty seconds the coast has reached $476\,\mathrm{m}$, while the system holds $21.4$, $73.5$ and $20.5$. Across track, the system under the tracker course is ahead of the coast on all three recordings at all four lengths. In total error that fails at ten seconds, where it ends at $6.8\,\mathrm{m}$ against the coast’s $5.5$ and is worse on all three recordings.

The forecast helps most consistently at thirty seconds, the one length at which it lowers each recording’s own median under every course. Even there the pooled median under the gyro-carried course does not improve: it goes from $7.15$ to $7.18$. At the other lengths the count is two or three recordings of three. At one hundred and twenty seconds under the tracker course, the median with the forecast is the higher of the two.

## The car, where the platform already measures its speed

In a car the complete tracker is a different object. Chapter 8 has no learned increment for this platform. The system rung is the filter plus the vehicle’s own wheel speed, which enters where the increment did and so needs the same course. A phone in a car has no wheel speed. That arm is fed a constant speed instead, held from the start of the outage.

Everything here is freeway driving on six held-out one-minute segments from two drives of one vehicle, with outages of thirty seconds at most. At most one placement per outage length turns through forty-five degrees or more, so turning cannot be tested. The reference is pseudo-truth computed from the satellite stream the outage masks.

Along track, wheel speed is what matters. At thirty seconds the median along-track error at gap end is $25.8\,\mathrm{m}$ for the coast. For the system it is $9.4$, $16.5$ and $6.9$ under the gyro-carried, tracker and reference courses. The phone in a car reads $53.2$. At ten seconds the outage is too short to show it: $2.5$ for the coast, $2.4$ to $2.5$ for the system.

Across track the course decides everything. At thirty seconds the system reads $10.7$ and $28.1$ under the gyro-carried and tracker courses against the coast’s $6.3$, and $0.9$ under the reference course. A measured speed pointed slightly wrong is worse sideways than no speed at all.

The forecast changes little. It lowers the along-track median on one of six segments at ten seconds and on five of six at thirty, where the three medians become $9.0$, $15.9$ and $6.6$.

The system does not transfer well. On later drives logged in a different sensor configuration it is worse than the coast along track at outages up to twenty seconds, $4.3\,\mathrm{m}$ against $1.9$ at ten. At thirty seconds it is ahead, on ten placements only.

On the main car segments the system is overconfident too. At ten seconds its coverage at the nominal $0.90$ is $0.69$ where the coast’s is $0.99$. At thirty seconds under the tracker course, $630$ returning fixes are rejected.

## What a navigation session knows

A route gives an origin, a destination and a line on a map. It does not give the lane, the side of the street, the speed, or a promise that the user follows it. So the filter uses it only to limit sideways error.

No route a device could really have was measured for this book. What was run is the reference path itself, offered once a second. It leaks what no navigation session has: the exact path, guaranteed adherence and the exact place of every turn. Every number from it is an upper bound.

On foot at sixty seconds the route takes the median cross-track error from $13.0\,\mathrm{m}$ to $2.9$ under the gyro-carried course and from $8.3$ to $1.9$ under the reference course. It is lower on all three recordings in both. Under the tracker’s own course it does almost nothing, $27.5$ against $28.2$. There, in the median outage, the gate rejected $17.8\,\%$ of the route constraints. That is measured; why the accepted ones did not help is not. In the car at thirty seconds under the tracker course it takes the cross-track error from $28.1\,\mathrm{m}$ to $0.4$.

## What it adds, what it drops, and what to ship

The forecast offers the complete tracker evidence it already holds, and adds almost nothing. The route offers what no inertial stream contains. On foot at sixty seconds the bound on it is a large step under the gyro-carried and reference courses and almost none under the tracker course. In the car, at thirty seconds, it is large under the tracker course.

**What the forecast adds.** On foot, it lowers the median cross-track error on every recording under every course at thirty seconds only. That is a sign counted over one walker, and at sixty seconds the medians move by about a metre or less. In the car, it lowers the along-track median on five of six segments at thirty seconds and on one of six at ten.

**What it costs.** It costs little, because the backbone already runs for the increments. The forecast head adds $3152$ of the model’s $46004$ parameters, and $3072$ multiply-accumulates to about $2.1$ million per pass.

**What it can break.** It brings a new failure: a packet the filter applied, with a stated uncertainty that the reference later contradicts. On foot that is a mean of $0.84$, $0.88$ and $0.80$ of applied packets under the gyro-carried, tracker and reference courses.

**What to ship.** On foot, carry the outage with the last speed turned by the gyro. Add the learned increment only if it beats that rule on walks it was not fitted on, which it did not do here. Leave out the forecast port. In a vehicle, use wheel speed wherever it is offered. Spend the next effort on the course, then on a covariance that stays honest through the whole outage, then on a route. The evidence supports them in that order.

> **Code Pointer**
>
> The ladder is `book/code/09p_system_outage.py`, with cache `09p_system_outage` and test `book/code/tests/test_09p_system_outage.py`; the arm definitions live in `book/code/prediction/`. Not printed here: six ways of wiring a single forecast issued at the start of the gap, against the coast, in `book/code/09p_case_study.py`, cache `09p_case_study`.

## References

[147] Simon J. Julier and Jeffrey K. Uhlmann. A non-divergent estimation algorithm in the presence of unknown correlations. In *Proceedings of the 1997 American Control Conference*, volume 4, pages 2369–2373, 1997. doi: [10.1109/ACC.1997.609105](https://doi.org/10.1109/ACC.1997.609105).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: What the Predictor Adds to the Complete Tracker", Section 9.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/case-study/

```bibtex
@incollection{mohamed2026nvmt-9-8-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: What the Predictor Adds to the Complete Tracker}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {384--390},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/case-study/}
}
```

## For AI agents

- What this is: Section 9.8 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
