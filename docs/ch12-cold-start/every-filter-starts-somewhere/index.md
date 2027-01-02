# 12.1 Every Filter Starts Somewhere

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 476 to 478.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/every-filter-starts-somewhere/>

> **Key Idea**
>
> A filter improves a belief but cannot create the first one. Cold start is hard where the system is unobservable, so every method either waits for informative motion or imports outside information. The deliverable is an initial state, an honest covariance, and a precision tier.

A recursive estimator is a machine for improving a belief. Section 4.2.4 wrote the two halves of that machine, a prediction that moves the belief forward and an update that folds in a measurement, and every filter since has been a variation on them. Both halves take a belief as input. Neither manufactures one. Ask what the tracker of chapter 6 needs before its first prediction and the answer is the whole shopping list of eq. (6.1): a position, a velocity, an orientation, a gyroscope bias, an accelerometer bias, and a covariance that says how wrong each of them might be. Most of those fifteen numbers are cheap. The three that describe orientation, and one of those three in particular, are the reason this chapter exists.

Here is the sentence that organizes everything that follows. *A cold start is hard exactly where the system is unobservable.* A state that the incoming measurements constrain will be corrected within a few updates no matter how badly it was seeded, because information about it keeps arriving. A state that the incoming measurements do not constrain will hold whatever error it was given, for as long as the motion stays uninformative, because no information about it arrives at all. Position under a working satellite receiver is the first kind. Heading on a device that is standing still, or walking in a straight line, is the second: nothing in a sequence of position fixes says which way the device is pointing until the direction of travel changes [131]. Every method in this chapter does one of two things about that. It either waits for motion that makes a state observable, or it imports information from outside the filter to stand in for the motion. Read the rest of the chapter with that fork in mind and the catalogue stops looking like a catalogue.

The covariance deserves the same seriousness as the state, and it usually does not get it. $\boldsymbol{P}_0$ is not a tuning knob, it is a claim: the assertion that the initial error is drawn from a particular distribution. There are three ways to make that claim and the chapter meets all three repeatedly. An *honest* $\boldsymbol{P}_0$ matches the error actually present, and the filter converges at the rate the evidence allows. An *over-confident* $\boldsymbol{P}_0$ understates the error, and this is the chapter’s headline failure, because a filter that is certain in the wrong place gives disagreeing measurements very little weight and can reject them outright at the gate (section 6.7). An *under-confident* $\boldsymbol{P}_0$ overstates the error and costs only time. When you do not know, the third is the correct default: a wide prior is embarrassing for a few seconds, while a narrow wrong one can be embarrassing for the whole session.

The classical tracking literature has a better answer than a guessed diagonal, and it is worth carrying into an inertial system, where the habit of typing round numbers into $\boldsymbol{P}_0$ is entrenched [26]. Given one position measurement, *one-point* initialization takes the position from the measurement and its covariance from the measurement model, then supplies a velocity prior from what the platform can physically do, so that a pedestrian’s velocity prior is a few metres per second wide and a vehicle’s is tens. Given two, *two-point differencing* takes both from the measurements. For a position and velocity pair with fix covariance $\boldsymbol{R}$ and a spacing $T$ between the two fixes,

$$
\hat{\boldsymbol{x}}_0 = \begin{bmatrix} \boldsymbol{z}_k \\[2pt] (\boldsymbol{z}_k - \boldsymbol{z}_{k-1})/T \end{bmatrix}, \qquad \boldsymbol{P}_0 = \begin{bmatrix} \boldsymbol{R} & \boldsymbol{R}/T \\[2pt] \boldsymbol{R}/T & 2\boldsymbol{R}/T^{2} \end{bmatrix} . \tag{12.1}
$$

Two things in eq. (12.1) are worth stealing. The first is that every entry came from the measurement model, so the claim is defensible rather than chosen. The second is the off-diagonal block, which is the part people drop: the initial position error and the initial velocity error are built from the same measurement noise, so they are correlated, and a filter told they are independent starts out believing something false about its own error.

The phrase “cold start” names four different problems in this book, and keeping them apart is most of the discipline of this chapter.

> **Definition: Four cold starts, four homes**
>
> - **Receiver time to first fix**   acquiring signals and downloading what the receiver needs before any position, in cold, warm and hot modes (section 5.5).
> - **Attitude cold start**   orientation converging from an uninformed seed, and the two-vector initialization that removes it (section 4.4).
> - **Full-state filter cold start**   a whole navigation state settling from large uncertainty; position is fast, heading is the barrier (section 6.5).
> - **Deep initial-state acquisition**   producing a good initial state and an honest covariance at power-on. This chapter.
>
> The first three are transients; the fourth decides how expensive they are (fig. 12.1).

![Three cold-start clocks running at once on one boot timeline: the receiver acquiring its first fix, the attitude filter converging, and the tracker’s reported position and heading uncertainty](../img/10_anatomy.svg)

**Figure 12.1.** The anatomy of a cold start: several clocks run at once, and a system is only as started as its slowest lane. The receiver is waiting for signal structure it must acquire (section 5.5); the attitude filter is waiting for a clean gravity sample (section 4.4); and the tracker’s own reported position and heading uncertainty are two separate clocks, not one, which is why they are drawn as two lanes. Position settles once a fix arrives to settle it, heading waits for motion that makes it observable at all (section 6.5). Each lane carries what it is waiting *on* rather than how long it takes, and the axis deliberately has no time scale: this is a schematic, and a schematic with numbers on it would be inventing measurements. Two things it does not claim. The lanes overlap by construction, so nothing here says one stage begins where another ends. And rows three and four are the filter’s own *reported* uncertainty, which is a different quantity from its error. The position error sits at the fix accuracy from the first fix onward and has no transient to decay, so none is drawn. Source: `book/figures/10_anatomy.py`.

It is fair to ask why the recursive filter cannot simply solve this for itself. Three reasons, and each one points at a later section. There is nothing to update at the beginning, because an update is a correction to a prior and at power-on there is no prior that came from data. The linearization has no operating point, because the Jacobians of an extended filter are evaluated at a state estimate, and a state estimate far from the truth linearizes the problem in the wrong place. And a filter that starts uninformative asks the first few measurements to do work that a whole window of measurements could do better and jointly, which is the argument section 12.4 cashes in.

The asymmetry between the two ways to be wrong is the reason this chapter recommends what it recommends. An uninformative start is slow, visible and self-correcting. A confident start in the wrong place can be none of those things, and the failure is quiet: the estimate is wrong, the covariance says it is not, and the mechanism that would have fixed it is the mechanism that gets switched off. Section 12.8 takes that apart and pairs each failure shape with the signal that detects it. It is enough here to notice that the two errors are not two points on one scale, and that the machinery which fixes one does not fix the other.

So the deliverable of a cold start is a pair and a label. The pair is an initial state and a covariance that can be defended, $(\hat{\boldsymbol{x}}_0, \boldsymbol{P}_0)$. The label is how precisely the system may claim to know where it is, which is the subject of the next section, because a start is not good or bad in the abstract. It is good enough, or not good enough, for something a product wants to do (section 12.2).

## References

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[131] S. Hong, M. H. Lee, H.-H. Chun, S.-H. Kwon, and J. L. Speyer. Observability of error states in GPS/INS integration. *IEEE Transactions on Vehicular Technology*, 54(2):731–743, 2005. doi: [10.1109/TVT.2004.841540](https://doi.org/10.1109/TVT.2004.841540).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Every Filter Starts Somewhere", Section 12.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/every-filter-starts-somewhere/

```bibtex
@incollection{mohamed2026nvmt-12-1-every-filter-starts-somewhere,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Every Filter Starts Somewhere}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {476--478},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/every-filter-starts-somewhere/}
}
```

## For AI agents

- What this is: Section 12.1 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/every-filter-starts-somewhere/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/every-filter-starts-somewhere/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
