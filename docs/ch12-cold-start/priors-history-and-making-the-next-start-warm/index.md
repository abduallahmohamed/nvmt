# 12.6 Priors, History, and Making the Next Start Warm

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 504 to 507.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/priors-history-and-making-the-next-start-warm/>

> **Key Idea**
>
> What this device knew, what this user does, what the population does: three priors, one rule. Each is a distribution whose width grows with age, can be killed by a cheap test, and is judged on its tail rather than its average.

Everything in this section is one idea at three ranges. What *this device* knew when it shut down. What *this user* usually does. What *the population* does. All three are priors in the strict sense, all three are informative, and all three fail the same way, which is why they belong in one section rather than three.

The nearest range is the cheapest and the most reliable, and most products already have most of it without noticing. A device that shut down cleanly knows where it was, holds a calibration it spent the last session earning (section 2.2.12, section 2.3.6), and may hold assistance data (section 12.5.1). Writing those to storage costs a few hundred bytes and reading them back costs nothing worth measuring. The only genuinely interesting question about the shutdown record is how long it stays true, and that question is the same for all three ranges.

Section 5.5 gave the words cold, warm and hot a precise receiver meaning: which of the ephemeris, almanac and time the *receiver* already holds (table 5.3). Practitioners also use them about the whole system, and this book does so once, here, with the generalization stated rather than assumed.

> **Definition: Warm and hot starts, said of a system**
>
> A system **cold start** begins with no usable prior of any kind. A system **warm start** begins with information that is stale, coarse, or both: a last-known position, a persisted calibration, an aged assistance record. A system **hot start** begins with information good enough to claim a precision tier immediately (section 12.2).

The receiver sense is a special case of the system sense and not a synonym for it. A receiver can be hot while the system is cold, holding current ephemeris and fixing in seconds while nothing has yet told the tracker which way the device is pointing. Where the receiver sense is meant, this book says receiver.

The middle range is the user. Devices do not power on uniformly over the surface of the Earth. They power on at home, at a workplace, in one of a handful of car parks, and a device that has learned that short list holds a prior with real mass in a few small regions, which is a far stronger statement than “somewhere in this city”. The same idea has been built for the neighbouring question of predicting where a trip will *end* from a history of that driver’s trips [168], and the machinery is the same: a distribution over places, learned from that person’s own history, updated as evidence arrives.

The widest range is the population: the places where devices in general start, mined from many histories rather than one. It is fair to ask whether the assumption underneath that is justified, and here the literature is unusually helpful. Studies of large-scale mobile records report that human location sequences leave far more room for prediction than intuition suggests [304], with a headline figure that later work has contested on methodological grounds [136]. Two scope statements have to travel with that, and this book prints no number from either paper for exactly this reason. The sequences are sequences of *cell towers*, so the result says a great deal about which neighbourhood and nothing about which side of which street. And what it establishes is a *ceiling*: an upper bound, derived from the entropy of those sequences, on how well any predictor could do, rather than an accuracy any predictor achieved. What it licenses is the claim that history is informative. It does not license a tight prior, and the pipeline that mines one is engineering practice rather than a published result.

Whatever the range, the object has to be a distribution. A hot-start area is a probability mass with a spatial extent, not a coordinate, and it enters the estimator through section 12.5.2 with a covariance like anything else. A prior asserted as a point is the failure mode of this entire section, and it is worth saying bluntly why: from inside the filter, a point prior with no covariance is indistinguishable from a measurement of infinite quality. Nothing downstream can tell that it was a guess. There is a second shape worth naming, because it appears the moment a user prior is honest. Three places a device usually starts from is not a Gaussian, and pretending otherwise puts the mean of the prior in a car park nobody has ever started in. The honest options are to take one mode with its own covariance, to inflate a single Gaussian until it genuinely covers all of them, or to carry a weighted bank of hypotheses until evidence collapses it, which is the heading argument of section 12.3 appearing in a different state.

A map is a prior too, and where it applies it is the strongest one available, because it rules out most of the plane. Devices travel on roads and pavements rather than through the interiors of buildings or across rivers. The standard machinery for exploiting that matches a *sequence* of positions onto a road network with a hidden Markov model [231], and the word sequence is why it does not arrive intact at $t=0$: there is no sequence yet. What survives at the first estimate is the weaker and still useful form, which is to reweight the prior by where a device can plausibly be. That will not resolve the side of a street (section 12.2.1), and it will happily delete half of a prior’s mass, which at power-on is a good trade.

Staleness is the parameter that governs all of it, and it deserves a rule rather than an anecdote. The covariance of a stored prior grows with the elapsed time since the record was written, and it grows at a rate set by how fast the carrier could plausibly have moved. A phone that rebooted a minute ago is where it was. A phone that has been off for eight hours may be anywhere within eight hours of travel, and a device that ships in a box may be on another continent. So the staleness policy is a function of elapsed time and plausible speed, not a fixed timeout, and a system that stores a position without storing when it was stored has already lost the ability to have the policy at all.

There is also a cheap test that can kill a stale prior outright, and it costs one radio scan. If the device can still hear a beacon it heard at shutdown, the stored position survives contact with reality. If nothing it hears now overlaps with what it heard then, the stored position is dead no matter how recent it is. Note carefully which direction that test runs, because this is a trap the book has met before. A test like this rules things out. It does not rule anything in. Hearing a familiar beacon set means you may be where you were, or you may be in another branch of the same chain of shops or in another vehicle of the same fleet, and the honest response to a passed test is to keep the prior at its existing width rather than to tighten it.

The cost of all of this lives in the tail, which is why the chapter reports percentiles rather than averages. A prior that is right most of the time and wrong occasionally does not improve the experience in proportion to how often it is right. When it is right it saves a few seconds. When it is wrong it is confidently wrong, which section 12.8 shows costs far more than having had no prior at all. So a history prior is judged on its tail: the distribution of time-to-tier across sessions, including the sessions where the prior sent the filter to the wrong place. A prior that improves the median and ruins the ninetieth percentile is a bad prior, and an average improvement is exactly the statistic that hides it. The design consequence is a preference that runs against instinct: prefer a wide honest prior to a narrow probable one, because a wide prior costs seconds and a narrow wrong one costs the session.

> **Warning: The confidently wrong prior**
>
> A hot-start prior shipped as a coordinate is easy (a table of start places, a nearest-match lookup) and fails silently, worst when most confident: a tight covariance in the wrong place stops the measurements that would fix it from being believed (section 6.7). Keep it honest: a covariance from how it was derived, a timestamp that widens it with age, and a cheap observation that can kill it before it reaches the filter.

Mining hot-start areas from a population means holding location histories, which is a different kind of engineering problem with a different kind of accountability, and this chapter designs none of it. Chapter 13 owns the machinery and the bar it has to clear. Two constraints from there are binding on the words used here. Location traces are exceptionally identifying, so this book does not describe them as anonymized, because that is a claim the data does not support. And the straight answer to the reasonable objection that mining where users start is surveillance with a navigation accent is that the value is real and so is the exposure, and the engineer who wants the first is responsible for the second.

> **Practice note**
>
> The shutdown record is the cheapest cold-start improvement here, and the most often missing. Write it at shutdown and periodically: last position with covariance and time, calibration state (section 2.2.12, section 2.3.6), assistance with its validity window, and enough of the radio environment for the kill test. Each record carries its own timestamp; they age at different rates.

The services that make the next start warm have to be running during this one, which is the argument section 12.3 makes for always-on calibration, seen from the other end of the session.

## References

[136] Edin Lind Ikanovic and Anders Mollgaard. An alternative approach to the limits of predictability in human mobility. *EPJ Data Science*, 6(1):12, 2017. doi: [10.1140/epjds/s13688-017-0107-7](https://doi.org/10.1140/epjds/s13688-017-0107-7).

[168] John Krumm and Eric Horvitz. Predestination: Inferring destinations from partial trajectories. In *UbiComp 2006: Ubiquitous Computing*, volume 4206 of *Lecture Notes in Computer Science*, pages 243–260. Springer, 2006. doi: [10.1007/11853565_15](https://doi.org/10.1007/11853565_15).

[231] Paul Newson and John Krumm. Hidden Markov map matching through noise and sparseness. In *Proceedings of the 17th ACM SIGSPATIAL International Conference on Advances in Geographic Information Systems*, pages 336–343. ACM, 2009. doi: [10.1145/1653771.1653818](https://doi.org/10.1145/1653771.1653818).

[304] Chaoming Song, Zehui Qu, Nicholas Blumm, and Albert-László Barabási. Limits of predictability in human mobility. *Science*, 327(5968):1018–1021, 2010. doi: [10.1126/science.1177170](https://doi.org/10.1126/science.1177170).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Priors, History, and Making the Next Start Warm", Section 12.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/priors-history-and-making-the-next-start-warm/

```bibtex
@incollection{mohamed2026nvmt-12-6-priors-history-and-making-the-next-start-warm,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Priors, History, and Making the Next Start Warm}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {504--507},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/priors-history-and-making-the-next-start-warm/}
}
```

## For AI agents

- What this is: Section 12.6 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/priors-history-and-making-the-next-start-warm/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/priors-history-and-making-the-next-start-warm/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
