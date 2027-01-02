# 4.4 Cold Start: Initializing the Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 157 to 159.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/cold-start/>

> **Key Idea**
>
> Do not start a filter from a guess. Compute the first orientation directly from one still, clean sample of gravity and field, set its uncertainty to match how much you trust it, and seed the gyroscope bias from the stored calibration.

Every filter in section 4.2 needs a starting orientation, and the lazy choice, start from the identity and let the correction pull you to the truth, only looks free when the device happens to boot level and already pointed north. Count on that and you will be wrong the first time a unit powers on tilted in a pocket or facing any other direction: begun far from the true attitude, the filter spends seconds visibly converging (fig. 4.4), its heading swinging in from wherever the guess put it, and an aided system, a pedestrian who has already taken three steps or a car already turning, does not have those seconds to give. The first orientation should be a good estimate, not a guess.

![Two initializations on the same real trial: a filter deliberately seeded 120 degrees off starts about 74 degrees from the analytically seeded filter and washes out to within 5 degrees of it in 2.46 seconds, while the analytic two-vector-initialized filter holds a median error near three degrees against optical truth from the first sample](../img/03_coldstart.svg)

**Figure 4.4.** Cold start, two initializations on one real trial. The flat curve is the analytically seeded filter’s attitude error versus OptiTrack ground truth; the decaying curve is the angle between the wrongly seeded filter’s estimate and the analytically seeded one’s. Because the benchmark trials happen to begin level and near a common heading, an identity guess is coincidentally good here and makes a poor stand-in for real ignorance; so one filter is *deliberately* seeded with a $120^\circ$ rotation error about a tilted axis, given an honest loose prior (attitude standard deviation $90^\circ$), as the no-prior-knowledge case. Because that loose prior lets the very first measurement update fire immediately and pull the estimate partway in, the plotted angle opens at about $74^\circ$ rather than the full $120^\circ$; from there, because its covariance admits it does not know, it washes out to within $5^\circ$ of the analytically seeded filter in $2.46\,\mathrm{s}$. The analytic two-vector filter (TRIAD/Wahba, section 4.1.1) needs no convergence at all: it opens on target and holds a median error of $2.94^\circ$ (worst $4.6^\circ$) from the very first sample. Initialize analytically, and start uncertain. Source: `book/figures/03_coldstart.py`.

**Initialize analytically from the first clean sample.** The tool is already on the table. Section 4.1.1 showed that two non-parallel reference vectors fix a full orientation, and at rest the accelerometer supplies one (gravity) and the magnetometer the other (the field). Feed the first clean accelerometer-and-magnetometer pair to the two-vector solver, TRIAD or the quaternion form of eq. (4.1), and it returns a complete initial quaternion $\hat{\boldsymbol{q}}_0$ in closed form, with no iteration and no convergence wait. This is the cold-start payoff of the Wahba opening: the same vector-pair problem that defined attitude now seeds the recursion that tracks it. On one benchmark recording the analytic seed lands $4.6^\circ$ from optical truth at the very first sample, which is the largest error of the run, and the filter then holds a median of $2.94^\circ$, so the filter opens essentially on target with nothing to converge. A two-vector solver returns the right orientation only once its reference frame and handedness match the filter’s exactly. The one requirement on the data is that the first sample be clean, the device near still so the accelerometer reads gravity and the field undisturbed so the magnetometer reads north; if it is not, wait for a sample that is, usually a fraction of a second away.

> **Field Note: A frame mismatch costs a debugging day**
>
> Our first implementation resolved the field into a north-east-down frame while the filter tracked east-north-up, and the analytic heading came out consistently and confidently wrong until the two conventions were reconciled. Same class of bug as the axis-frame mismatch of section 1.2 and the Hamilton-versus-JPL trap.

**Set the initial covariance to match your trust in the seed.** For a Kalman filter the seed comes with a second choice, the initial covariance $\boldsymbol{P}_0$, and it should encode how far to trust $\hat{\boldsymbol{q}}_0$. Gravity pins roll and pitch tightly, so their initial variance is small; heading is only as good as the field was clean at that instant, so its initial variance is larger, and larger still indoors. The rule worth carrying away is that a cold start must start uncertain: the filter’s initial confidence has to match its actual knowledge, no more. Seed a filter with a deliberately wrong orientation and the point becomes visible. Give it an honest, loose attitude prior, a standard deviation of $90^\circ$, and the wrong seed closes to within $5^\circ$ of the analytic run in $2.46\,\mathrm{s}$, because the filter knows it does not know and weights the first measurements accordingly. Give the same wrong seed an over-confident tight prior and the filter trusts a guess it has no right to trust and has to be dragged off a value it is defending. The error runs the other way too: set $\boldsymbol{P}_0$ too large over a genuinely analytic seed and the filter throws away the good orientation you worked to compute. Match the prior to how the seed was obtained, tight for an analytic two-vector solution from a clean sample, loose for anything guessed.

**Warm-start the gyroscope bias too.** The attitude is not the only state that needs a seed. The gyroscope-bias state starts best not at zero but at the last value the device knew. Section 2.2.12 persisted a device’s calibration across power cycles and section 2.3.6 tabled the bias against temperature; at boot, read the stored bias for the current die temperature and start the filter’s bias state there. A warm-started bias settles in a handful of samples where a cold zero drifts through the whole warm-up transient first (section 4.7). The stored calibration and the analytic attitude together open the filter near the truth on both counts.

**When there is no magnetometer, or no clean field.** Sometimes the second reference vector is missing: a 6DOF system carries no magnetometer, or the only field at power-on is a disturbed indoor one. Then gravity fixes roll and pitch but heading is genuinely unobservable at the start, and no solver can invent it. The honest move is to initialize heading to an arbitrary value, often zero, record that the heading origin is undefined, and let a later absolute reference set it, a GNSS course, a known landmark, or a clean field once outdoors. Flag the estimate as heading-relative until then, so nothing downstream mistakes an arbitrary origin for a measured one. This is the attitude face of the cold-start problem the book returns to for position.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Cold Start: Initializing the Filter", Section 4.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/cold-start/

```bibtex
@incollection{mohamed2026nvmt-4-4-cold-start,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Cold Start: Initializing the Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {157--159},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/cold-start/}
}
```

## For AI agents

- What this is: Section 4.4 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/cold-start/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/cold-start/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
