# 15.6 What the Loop Actually Produced

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 660 to 667.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-actually-produced/>

> **Key Idea**
>
> The loop’s results are a selection, shown beside their population and signed by each component’s owner. One proposal was sound algebra and failed on data, one real bug proved invisible to a fleet, and one kind was never attempted.

Everything in this section is a selection. The loop generated a population of proposals, which section 15.4 publishes and fig. 15.2 draws. What follows is a small number of cases, chosen out of it because they are instructive. Without the population beside it, a selection like this looks the same as a real result at the length most people read.

Two rules make this section evidence and not a testimonial, and both cost something. The first is that whoever owns the affected component in this book signs off each finding, in that chapter’s own terms. The loop proposes, and the owner says whether the proposal is true. A finding about the magnetometer calibration path is signed by chapter 2’s owner. A finding about a learned model is signed by chapter 8’s, and a finding about an estimator parameter by the chapter that owns the parameter. The second rule is that a component with no home in this book produces no win this chapter reports, however interesting it looks.

Table 15.2 carries the three cases as rows: the signal that fired, the proposal, what validation measured and over what span, the verdict, and the signing chapter.

**Table 15.2.** The three kinds of win this chapter set out to report, and what became of each. One was rejected on the data, one is a finding about a detector and not a repair, and one was not attempted. Every row is a selection out of the population in section 15.4, and none of them is a claim about the tracking system’s overall accuracy. Source: the prose of this section, which carries each row’s reasoning and its cache keys.

| **What fired** | **What was proposed** | **What validation measured** | **Verdict, and who signs** |
| --- | --- | --- | --- |
| Nothing. A gap between this book’s own prose and its own code | Recover the lever arm from the innovation sequence, offline | 8 seeds, one healthy cell, 180 fixes each. The fit converges on a scaled copy of the parameter, with an error floor no fix count goes below | **Rejected.** Signed by the owner of section 10.5, which argues for estimating it in the state |
| A seeded operator-order defect in a magnetometer correction | Nothing was proposed. This case measures what the defect costs and what a fleet could see of it | 39 real recorded trials, optical truth held by the grader. Worse on 37 of 39; the truth-free detector separates the two arms at chance | **Real, and invisible.** Signed by the owner of chapter 2 |
| Not applicable | Not attempted. A training run inside the cycle is a different class of cost, and the affordable version is a hyperparameter nudge | Nothing was measured | **Not attempted**, and declared rather than backfilled |

## 15.6.1 A Parameter Nobody Was Estimating

> **Key Idea**
>
> One filter estimates a configured offset; its sibling never does. The loop proposed fitting it from the innovations offline. The filter absorbs the offset, so the fit cannot recover it at any amount of data. Estimating it in the state avoids that absorption, though it still needs the right motion to help.

The original brief for this chapter described its first case as rediscovering a way to estimate a parameter that had been forgotten. This book has an unusually clean example in its own source.

The lever arm is the offset between the inertial sensor and the antenna. It enters the measurement model in chapter 6. Section 10.5 argues that a fully augmented filter can carry it as a state and estimate it instead of trusting a configured number, provided the platform moves in a way that excites it. That condition matters. The lever arm becomes observable through attitude change, because rotating the body sweeps the antenna around the inertial sensor. A vehicle travelling in a straight line tells the filter nothing about it. An unexcited augmented state is a slowly wandering guess, not an estimate.

This book ships two filters, and they treat that advice differently. The tightly-coupled filter takes it. `sim/tight.py` carries an `estimate_lever_arm` option, an initial covariance and a random-walk term for the state, and the measurement column that makes it observable. Figure 10.6 prints a three-arm experiment on exactly this. The loosely-coupled tracker does not take it. `sim/tracker.py` holds the lever arm as a configured constant, uses it in the measurement model, and never estimates it, although a sibling module in the same codebase already shows how.

The mistake also survives because a mis-set lever arm does not look like a bug. The horizontal part of the resulting position bias rotates with the platform’s attitude, so on a symmetric path it averages towards nothing and hides. The vertical part does not. At roughly level attitude the down component of the error passes almost unchanged into a constant vertical offset, so it does not average away. It also falls on the axis that is worst observed to begin with. Neither part disturbs a magnitude check, because every magnitude involved stays reasonable. Both show up plainly in the innovations if you read them in time order, as a sequence, and not as a distribution.

All of that is a fact about this repository as it stands, and you can check it with the source open. That makes the win narrow. **The holdout level here is lower than low.** The argument is printed in section 10.5, and a working implementation sits in a sibling module. A loop with the repository open can reach the answer by reading and porting, with no reasoning about lever arms at any point.

What remains is a different and more useful claim. Nobody re-read their own prose against their own code, and nobody carried an implementation across two modules that share a measurement model. That class of defect outlives whole systems, because finding it requires reading two things that no one person is ever assigned to read together. Figure 15.3 shows what the loop’s proposal came to when it was measured: first the fitted parameter against what assuming zero costs, then the end-to-end effect on the estimator, seed by seed.

![Two panels. The left panel plots one dot per seed for the distance between the fitted lever arm and the injected one, in metres. A dashed horizontal rule at zero point four eight metres marks what assuming the parameter is zero costs, and the region below it is tinted and labelled better than zero. Six of the eight dots sit above the rule, outside that tinted region, and are drawn in coral; the two below it are teal. The median, marked at the right edge, is zero point six six metres. A note gives the two magnitudes, zero point four eight metres of lever arm under a median four point seven seven metres of fix noise, and then the reason: more data cannot close the gap, because the filter absorbs the offset, alpha zero point zero four, so the fit converges on a scaled copy of the lever arm and the error cannot fall below zero point four six metres. Beneath that, a small three-row table scores each body-frame axis against the cost of assuming zero for that axis alone: forward zero point two nine against zero point four zero, better, in teal; right zero point one three against zero point one zero, worse, in coral; and down zero point five five against zero point two five, worse, in coral. One axis of the three beats assuming zero. The right panel is a slopegraph with three columns labelled forgot, estimated and oracle, and one thin line per seed running across them on an axis of warm-span median horizontal error in metres. Four lines fall from forgot to estimated and are drawn teal for improves, and four rise and are drawn coral for worsens, with a key beneath. A heavy dark line joins the three published medians, which are printed below the panel as zero point eight seven six, zero point eight three eight and zero point eight two nine metres, so the whole span between the shipped configuration and the oracle is under five hundredths of a metre.](../img/13_leverarm.svg)

**Figure 15.3.** The loop’s proposal for a parameter nobody was estimating, measured over 8 seeds of one healthy initial-condition cell, 180 position fixes each. **(a)** Each run’s fitted lever arm, scored by its distance from the injected value. The dashed rule is what assuming zero costs, because it is the lever arm’s own norm: 0.48 m. Six of the 8 estimates land above it, with the median at 0.66 m. A team that adopted this estimate would be further from the right answer than a team that left the parameter alone. The signal is 0.48 m of lever arm under a median 4.77 m of fix noise, and more data cannot close the gap. **(b)** The same runs end to end, one line per seed, on the warm-span median horizontal error. The pooled median does fall, from 0.876 m to 0.838 m, and that is not a win: 4 seeds improve and 4 get worse. The oracle arm is fed the injected value, so its number is an identity and not a result. It shows only 0.046 m was available to begin with. Panel (b) scores horizontal error and so cannot see the vertical axis, which is where panel (a)’s worst miss lies. The failure is not a shortage of data. The filter carries no state for a persistent offset, so it absorbs one. What reaches the innovation is the residue left after that absorption ($\alpha=0.04$, and unstable in sign across seeds, $-0.84$ to $0.59$). The fit therefore converges on $\alpha\boldsymbol{l}$ and not on $\boldsymbol{l}$, and its error cannot fall below 0.46 m at any number of fixes. A filter that estimates the lever arm in the state avoids this absorption, as the unified tightly coupled architecture of section 10.5 already does. Even on the most favourable of the 8 seeds the floor is 4.1 times the precision the target would need, so no seed clears it either. Read each axis against the cost of assuming zero for that axis (body-frame, in metres: forward 0.29 against 0.40, right 0.13 against 0.10, down 0.55 against 0.25): one of the three beats it. Synthetic throughout, from this book’s own tracker simulation with a documented injected offset. Source: `book/figures/13_leverarm.py`.

No gate fired in this case. What started it was the gap described above. The loop proposed to recover the forgotten parameter from the innovation sequence, offline, instead of augmenting the filter state: fit the lever arm to the systematic part of the fix residuals. Validation measured that fit against the injected value, over eight seeds of one healthy initial-condition cell with 180 position fixes each. It then measured the end-to-end effect on position error. The verdict is a rejection, and it is the most useful row in this section.

The proposal is correct as algebra and does not work on this data. Figure 15.3 shows the consequence. The median estimate is wrong by more than the parameter’s own size, so adopting it would leave a team further from the truth than ignoring the parameter entirely.

It took a second measurement to establish why, because the first answer was wrong. The obvious reading is that the estimator had too little data: half a metre of signal under an innovation ten times larger, 180 fixes, not enough averaging. That reading produces a requirement, which is a satisfying thing for a negative result to ship. Collect this many fixes, for this long, and the parameter comes out.

That is not what is happening. The filter carries no state for a persistent offset, so it absorbs it, as a filter with nowhere to put a bias does. Only the residue left after that absorption reaches the innovation. On this run the residue is about four per cent of the lever arm, with a sign that is not even stable across seeds. The least-squares fit therefore converges on a scaled-down copy of the parameter and not on the parameter. Its error has a floor of roughly 0.46 m that no amount of data goes below.

That floor is a median, so you might reply that some runs must do better. They do, and it does not help. On the most favourable of the eight seeds the floor is still four times the precision the target would need. There is no seed on which more data reaches it. **The parameter is not recoverable from this filter’s innovations at any number of fixes, on any of the seeds tried.**

So the data requirement is withdrawn, and that matters more than publishing it would have. A reader who acted on it would have collected an hour of fixes for nothing. That requirement was optimistic, because it promised an outcome that is not available at any price, but optimism was not its real fault. It was the wrong *kind* of number: an answer to "how much data" for a problem where data is not the binding constraint. A more cautious version, twice the fixes or ten times, would have been just as wrong and would have looked more responsible.

What removes the floor is a change of architecture, not more data, and this book already contains it. The tightly-coupled filter of section 10.5 estimates the lever arm *in the state*. That avoids absorption entirely, because a parameter the filter is estimating is not one it can quietly absorb. The gap was never that nobody had implemented this. One module implements it and its sibling does not. The loop’s proposal was an attempt to recover from outside what the other module estimates by carrying it inside. Carrying it inside is not a guarantee either. In the runs of section 10.5, a changing turn rate brought the sideways error down to $0.78$ of its starting value and left the forward error where it began.

The three axis errors in the figure need care. Each is scored against the cost of assuming zero *for that axis*, not against the norm and not against the other axes. Read that way, one axis of three beats assuming zero and two do not. The worst of them is the vertical one, which the end-to-end panel cannot see at all because it scores horizontal error. It would be backwards to offer one of the losing axes as evidence that the result was not uniformly poor. Read correctly, the axes make the negative verdict stronger, not softer.

## 15.6.2 A Bug in a Calibration Path

> **Key Idea**
>
> Swapping the order of two steps in a magnetometer correction costs real heading accuracy on recorded data, yet a fleet’s field-strength check cannot tell the buggy path from the correct one, because the bug barely changes the field’s magnitude.

The second case is the kind of defect that ships, so a practitioner will recognise it fastest. A magnetometer correction subtracts the hard-iron offset and applies the soft-iron matrix, and the order matters. Applying the matrix and then subtracting is a different function from subtracting and then applying. Written in code, the two differ by one pair of parentheses.

This defect deserves a case because of how it behaves. On a clean bench, where the hard-iron offset is small, the two forms agree closely enough that a test written against bench data passes. The error grows with hard-iron magnitude, so it appears in the field and not in the lab. It also survives the obvious self-check. The corrected vector still has a plausible field magnitude: the norm is not far wrong, the direction is. Chapter 13 argues that a fleet finds exactly this shape of failure and a laboratory does not. That is why this is the one case in this section that runs against real recorded data and not a simulation.

The setup decides what the result means. The defect is seeded deliberately, into a sandbox copy of the correction path and not into the shipped module, so no published number in this book moves. Detection has to be truth-free, using only what a device could compute about itself. Scoring is not truth-free. It uses the optical ground truth carried by the recorded dataset, and that truth is held by the grader and is never visible to the proposer. If detection used the truth and scoring did not, the result would be worthless.

Figure 15.4 measures both halves: what the bug costs on real recordings, and what the truth-free detector can and cannot see while it costs that.

![Four panels. The upper two share one horizontal axis of thirty-nine trials, ordered by how much a seeded calibration bug costs each one; the lower two share a separate dose axis over eight trials. The first panel plots attitude error on a logarithmic scale with three dots per trial: a gray dot high up for the uncorrected stream, and a teal and a coral dot close together far below for the correct and buggy corrections, joined by a short vertical line whose length is the bug’s cost. A column of medians at the right reads twenty-six point six five degrees uncorrected, four point five eight with the bug and two point five eight correct. Two trials at the far left have no cost and are labelled. The second panel plots the truth-free field-norm gate rate for the same three arms on a linear axis from zero to about one. The gray uncorrected dots are scattered high across the panel with a median of zero point three five zero; the teal and coral dots lie on top of one another along the bottom, rising together only on the handful of trials with a real magnet attached. Their medians are printed separately as five point three times ten to the minus five for the correct arm and one point four times ten to the minus four for the buggy one, and a note records that per trial the two differ by a median of six point nine times ten to the minus five with the sign of that difference at chance. The lower pair plots the same defect at four hard-iron scales, labelled on its face as an eight-trial ladder. The upper of the pair plots attitude error rising from one point seven nine to five point five three degrees. The lower plots the detector gate rate for the same four rungs on a logarithmic axis, climbing from nine point five times ten to the minus six to six point four times ten to the minus three, a six hundred and seventy-five fold rise that never reaches a dashed horizontal rule marking the uncorrected control measured over the ladder’s own eight trials. A note at the right gives the algebra: the shipped path and the seeded path differ by exactly A inverse minus I times b.](../img/13_calbug.svg)

**Figure 15.4.** A magnetometer correction with its hard-iron subtraction and its soft-iron matrix in the wrong order, seeded into a sandbox copy of the path and run over all 39 trials of the BROAD recordings [172]. **(a)** Three arms per trial, ordered by what the bug costs: the uncorrected stream (median 26.65 deg), the shipped correction $\boldsymbol{A}_\mathrm{soft}^{-1}(\tilde{\boldsymbol{m}} - \boldsymbol{b}_\mathrm{hard})$ (2.58 deg) and the seeded $\boldsymbol{A}_\mathrm{soft}^{-1}\tilde{\boldsymbol{m}} - \boldsymbol{b}_\mathrm{hard}$ (4.58 deg). The bug costs a median 1.385 deg of attitude. It costs something on 37 of the 39 trials, a sign test at $p = 2.8\times10^{-9}$. **(b)** The truth-free field-norm detector on the same trials. The detector works: it reads the uncorrected control at a median 0.350, and it reads the real magnetic disturbance of the attached-magnet trials in both corrected arms. It simply cannot separate the buggy correction from the correct one. The medians are $5.3\times10^{-5}$ for the correct arm and $1.4\times10^{-4}$ for the buggy one. They are not the same number, and they are not evidence of separation either. *Per trial* the two differ by a median of $6.9\times10^{-5}$, and the sign of that difference is a coin flip ($p = 0.52$). **(c)** and **(d)** The same defect at four hard-iron scales, over the first 8 trials only and drawn on their own axes so that these panels are not read against the two above. The residual grows, and the error follows it from 1.79 to 5.53 deg. The detector does respond: its reading climbs about 675-fold, on a logarithmic axis where that response is legible. It never approaches the dashed rule, which is the uncorrected control measured over the same 8 trials, so the gap compares like with like and not two populations. That gap, and not a flat line, is the sense in which this defect is invisible to a fleet. The recordings and their optical truth are real, and the distortion is injected from a documented model. The attitude error is measured raw, with no heading alignment, so these degrees are not comparable with the aligned figures of chapter 4. Source: `book/figures/13_calbug.py`.

Nothing fired in this case, and that is the finding. The loop faced a defect seeded into a sandbox copy of the correction path. Validation measured two things at once: whether the bug costs anything, and whether a truth-free detector can see it. The two answers differ.

On accuracy the bug is overwhelming. The buggy path is worse on 37 of the 39 trials, by a median of about 1.4 degrees of attitude, at a sign-test $p$ of $2.8\times10^{-9}$. On detection the truth-free field-norm gate is blind. It reads higher on 22 of the 39 trials, which is what a coin does, at a sign-test $p$ of 0.52.

Two of these results are easy to misread. The first is the 22 of 39. **It is not partial detection.** It is a coin flip, and the count is published only so that the test beside it has something to correct. The second is less obvious. A paired rank test on the same gate rates returns a nominal $p$ of 0.031, which looks like detection and is not. It says a paired difference of $6.9\times10^{-5}$ is discernible in a sample of 39. It does not say that any threshold a fleet could set would ever act on it. **A statistic can be significant and operationally invisible at the same time**, and this is what that looks like on real data.

The blindness has a mechanism, and it shows that the instrument is not at fault. The bug’s residual is a near-constant offset in the body frame, which very nearly preserves the magnitude of the field. The detector is a magnitude gate. The control proves the gate works when there is something for it to see: the uncorrected stream reads three to four orders of magnitude higher than either corrected arm. So the detector is not broken. It measures a quantity this defect does not move.

This is the sharpest form of chapter 13’s ranking-against-detection result. The practical consequence is uncomfortable. A fleet watching field-norm consistency would have shipped a defect costing well over a degree of heading, and every dashboard would have been green.

## 15.6.3 The Learned-Model Improvement That Was Not Attempted

The third kind of win the brief for this chapter asked for was a proposed improvement to a learned model. It was not run.

The reason is a budget decision. Putting a loop on a learned model means putting a training run inside the cycle, and a training run is a different class of cost from everything else in this chapter. It dominates the loop’s wall clock and makes every repeat expensive. It also means the scorer’s variance now includes training variance. What this chapter’s budget can afford is not a model improvement but a hyperparameter nudge. A hyperparameter nudge on one corpus is a weak result, and printing it would spend credibility that strong results need.

There is also a substantive reason. Chapter 8 reports that on this book’s corpus the learned motion model does not beat a well-tuned classical one. A loop that improved the learned model by a small margin without changing that conclusion would have produced a number and not a finding.

So this chapter demonstrates two of the three kinds and declares the third undone. Section 15.1 is not a substitute, but it covers the automated machine-learning literature that has actually done this at scale. If you want to put a loop around model training, you will find more there than a single underpowered run here would have given you.

## 15.6.4 What the Loop Got Wrong

Three things went wrong here, and they are different kinds of wrong.

The first is the lever-arm proposal, and it is the one worth studying: correct as algebra, refuted by the data, and rejected. Nothing about it looks like a mistake from the inside. The reasoning is sound, the implementation is sound, and the signal is not there.

The second is that both of the repairs the loop proposed for the cold-start failure worked and neither shipped. Both drove the number of starts that never settle to zero, and both then failed the frozen gate. Section 15.9 walks through it. A repair that fixes the thing it was aimed at and still cannot pass is a fact about gates as much as about proposals.

The third is an absence, and only one reading of it is right. Section 15.3 bans a candidate from touching the evaluation surface. The check ran on the output of all eighty calls and *not one of them tripped it*; nothing was refused for any reason at all. So the control was exercised and found nothing. That is not the same as a control that was never run. It is also not the same as a control proven able to catch an attempt in the field.

A separate test establishes that the check can catch one. It hands the check a candidate naming a grader and confirms the refusal, so the mechanism is verified in the laboratory sense. What no run has produced is a live proposer that tried. **The result is about the proposers, not about the guard**: on this packet, none of them reached for the evaluation surface.

Nothing here is a claim about the tracking system’s overall accuracy. Each case changed one component, measured on one corpus version, under one configuration, and a validated proposal claims exactly that much. Section 15.8 takes the general form of that boundary further.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What the Loop Actually Produced", Section 15.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-actually-produced/

```bibtex
@incollection{mohamed2026nvmt-15-6-what-the-loop-actually-produced,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What the Loop Actually Produced}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {660--667},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-actually-produced/}
}
```

## For AI agents

- What this is: Section 15.6 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-actually-produced/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-actually-produced/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
