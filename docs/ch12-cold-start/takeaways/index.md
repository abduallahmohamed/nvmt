# 12.11 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 524 to 528.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/takeaways/>

Every recursive estimator in this book starts from a pair it did not compute, and this chapter treated that pair as its own estimation problem. The deliverable is an initial state, a covariance that can be defended, and a statement of how precisely the system may claim to know where it is. The organizing fact underneath every method here is that a cold start is hard exactly where the system is unobservable, which is why the chapter spends so much of its length on one angle (section 12.1).

Started is not a binary. It is a named tier, the tier is a requirement set by what the product does with the answer, and time to tier is how the requirement is measured, with the covariance condition included so that a system has to be right and know it (section 12.2). The side of the street earns its own place on that ladder because it is a geometry problem rather than a noise problem: in a canyon the surviving signals run along the street, so the across-street direction is the starved one, and comparing which satellites are visible against which ought to be is the principled way in (section 12.2.1).

Gravity leaves heading free. It is unobservable rather than merely unknown, so waiting does not help, and an accelerometer-only start must declare its heading relative and say so downstream. The two magnetometer-free routes to an absolute heading are both decided by things other than the algorithm: gyrocompassing by the sensor grade, in-motion alignment by the speed. The magnetometer is the practical answer and it is conditional, which is the real argument for keeping the online calibrators running so the next start has something it can trust. When the heading evidence is genuinely multimodal, the book signposts a weighted bank of hypotheses rather than fitting one Gaussian over the top of it (section 12.3).

A boot window is an asset rather than dead time. Solve the window once with everything in it, then recurse, and hand the recursion the marginal covariance rather than only the state. The covariance is also where this method can lie: a window whose motion did not observe a direction produces a confident answer for that direction only because somebody regularized the problem to make it solvable (section 12.4).

At power-on you are allowed to be opportunistic, and the sources split by mechanism rather than by brand, since a database lookup and a time-of-flight range from the same radio sit at different tiers (section 12.5). Assisted satellite data is not one of those sources: it shortens the wait for a fix and supplies no independent position (section 12.5.1). Whatever the source, it enters the estimator through one interface, as a mean with a covariance, gated like any other measurement, and never as a coordinate assigned to the state (section 12.5.2).

History is the cheapest source of all and the easiest to misuse. A prior is a distribution with a staleness clock, its cost lives in the tail rather than in the median, and a prior that is right most of the time can be worse than none on the occasions it is wrong (section 12.6).

The pedestrian case is where this chapter’s methods are weakest at the same moment. A standing start defeats both magnetometer-free heading sources at once and leans on the magnetometer indoors, where it is least trustworthy, so the honest summary is that you buy position from outside and wait for motion to buy a direction of travel, which is not yet the device’s heading (section 12.7).

A confidently wrong start is worse than no start, because it disables the correction path instead of slowing it. Four failure shapes cover nearly all of it, each with a detection signal that needs no truth, and the gate rejection rate during the transient is the single most useful of them for a running system, which the chapter’s own sweep argues by counter-example, since the innovation statistic a monitor usually watches changed little across the heading-prior trust levels, and the separate full-covariance diagnostic had the largest temporal median under the widest heading prior. That median’s position relative to a pointwise reference band is descriptive, not a whole-arm consistency verdict; the curves and the quantity being scored matter too. Re-initialization is the recovery lever, and it is a policy with hysteresis and a budget rather than a reflex, because every re-init is visible to the user (section 12.8). Around all of it sits the engineering contract: a boot budget that is a product decision, a tier declared honestly rather than faked, and degraded modes that say what they know (section 12.9).

Section 12.10 measures both halves of the chapter’s claim on one route pair with one filter, varying only the initial condition, and the answer splits by route. A confidently wrong start cost a metre or two in the median on both of them, and on one of the two that median was hiding a divergence: a warm-span ninetieth percentile of twenty-five kilometres, a last sample thirty-seven kilometres from the reference, and the tier never reached at all. The other route reached it, more than two minutes in. A pair of medians reports none of that, which is this chapter’s own warning about tails (section 12.6) arriving on its own measurement. Reaching the tier is not proof either, since on other walks the same start reached it and then left. The count of refused fixes is the signal that held on every walk: it stops within the first minute when the run recovers and keeps climbing when it does not. The good position start bought nothing that an honest two-kilometre start did not also reach. Neither could buy heading, since the heading they began from was the accelerometer-only seed, measured seventy degrees out on the one route where it can be checked. On the synthetic grid, where exact truth exists, the same over-confidence about position rejects roughly a third or more of the first minute’s fixes wherever the prior is also thirty metres or more wrong, and leaves five of thirty-six cells holding a seed that never settles, every one of them over-confident about position, and not one of them merely wide.

Which leaves the question this chapter cannot answer from a benchmark. A system that starts well in the hands of the person who built it is not the same as a system that starts well across a population of users, devices and places, over a service life. Chapter 13 is about that difference.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 12.11 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/takeaways/

```bibtex
@incollection{mohamed2026nvmt-12-11-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {524--528},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/takeaways/}
}
```

## For AI agents

- What this is: Section 12.11 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
