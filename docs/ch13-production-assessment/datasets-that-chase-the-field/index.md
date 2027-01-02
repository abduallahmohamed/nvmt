# 13.7 Datasets That Chase the Field

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 561 to 566.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/datasets-that-chase-the-field/>

> **Key Idea**
>
> A dataset is a sample of a world that keeps moving. Compare what the corpus measured with what telemetry sees, collect the gap on purpose, version every set, and record at collection time the labels the holdout will later need.

Every team tells a version of the same story. The first dataset was hard to collect, it was carefully built, and it was genuinely good. Benchmarks on it looked healthy. Then the product shipped, and within a few months the support queue was full of failures the benchmark had never once produced. Nothing about the dataset got worse. The world it was a sample of moved, and it was never a sample of the world users actually live in. This is the most consistently reported failure mode in applied machine-learning practice, and it compounds because its symptoms surface far downstream from its cause [279].

**Name the gap precisely, because “the dataset was not representative” is not actionable.** The gap is between the distribution of conditions your *corpus measured* and the distribution of conditions your *telemetry sees*. Both are now measurable, which is the entire reason the previous sections came first: the corpus side you have always had, and the field side is the population of truth-free statistics arriving from devices you do not own. Neither side needs a reference trajectory to compare, because both are distributions of the same computable quantity. Figure 13.5 draws the comparison for one condition, and the shape it shows is the usual one: the corpus covers the bulk with room to spare, and the field has mass in a region the corpus never sampled at all.

![The gap between the thirteen-trial evaluation corpus and the wider field, each dot one magnetic-disturbance recording, with a collected trial per magnet dose showing how far the boundary moves and how much inside it stays uncovered](../img/11_gap.svg)

**Figure 13.5.** The gap the loop exists to close, on one condition a real fleet could actually report: the fraction of a session the measured field magnitude sat more than five microtesla from that session’s own median. Each dot is one recording of the magnetic-disturbance corpus [172], and the corpus is a *subset* of the field rather than a second population, so there is one row and the shade of a dot carries membership. In panel (a) not one trial of the thirteen-trial evaluation set this book benchmarked on exceeds $0.000217$, while the twenty-six recordings outside it reach $0.286$, some $1322$ times further out. Panel (b) adds one collected trial per magnet dose: the boundary moves out to the furthest condition, and the region inside it is still not covered: twenty-one of those twenty-six recordings are not in the corpus, eight of them past the old boundary. **This is a laboratory corpus standing in for a fleet**, so what it measures is a *lower bound* on a real corpus-to-field gap and never an estimate of one. Source: `book/figures/11_gap.py`.

## 13.7.1 The Collection Loop

Closing the gap is a procedure, not a set of good habits, and it has five steps in a fixed order. Teams that skip a step almost always skip the second one.

*One: a telemetry signal becomes a hypothesis about a condition.* A segment of the fleet is worse on some truth-free statistic. That is not yet a finding, it is a question, and the question is what physical condition those devices are in that the others are not. Segment on everything you recorded (section 13.6) until the segmentation stops explaining the difference, and what is left is the hypothesis.

*Two: the hypothesis becomes a collection plan with a stated size.* This is the step teams skip, and skipping it is why so much collected data answers nothing. Before anyone records anything, write down what condition you are trying to sample, how many samples of it you need for the comparison you intend to make, what reference you will have, and which existing subset it will be compared against. A plan without a number is a shopping trip.

*Three: the collection produces samples with truth.* This is where the money goes, and it is the only step that cannot be done at scale, which is exactly why the previous two steps decide whether it is worth doing.

*Four: the samples enter a new version of the dataset,* with the change recorded. Not appended silently. A version.

*Five: everything conditioned on the old version gets re-scored or re-labelled.* Every number in every report is conditioned on a dataset version, and a number carried across a version boundary without saying so is the quietest lie in the whole loop.

## 13.7.2 Collect the Tails, and Keep the Weights

The instinct to collect uniformly is wrong, and it is wrong for a reason worth stating plainly: you already have the bulk. Another thousand ordinary sessions will improve nothing, because ordinary sessions were never the problem. What you lack is the tail, and the tail is where the complaints come from (section 8.6.3).

The arithmetic is unforgiving here, and it is the strongest argument for deliberate collection. If a condition occurs in one session in ten thousand, unguided collection reaches it at a rate that makes statistical statements about it effectively unreachable, and no amount of patience fixes that: you have to go and find the condition on purpose [84]. The mature version of this discipline lives in vehicle safety assessment, where scenarios are mined from field data and then deliberately re-sampled, rather than waited for [263].

So over-sample. And then **keep the weights**, because an over-sampled corpus reported without its sampling weights is not a better measurement, it is a new lie. If a condition is a hundred times more frequent in your corpus than in the field, then an unweighted average over your corpus is an estimate of a population that does not exist. The rule is mechanical: the sampling weight travels with the corpus, in the same file, and every statistic states which population it describes. Report the field-weighted number when you want to know how the fleet is doing, and the unweighted per-condition number when you want to know how the system handles that condition. They answer different questions, and printing one while naming the other is how a dashboard justifies a decision it cannot support.

## 13.7.3 What Counts as Truth Outside a Laboratory

Collection needs a reference, and outside a laboratory the reference is a ladder rather than a fact. Each rung costs less and knows less, and the honest move is to say which rung a number came from.

At the top is a *surveyed environment*: known points, measured once at high accuracy, that a device is walked or driven past. The error at a checkpoint is exact and everything between checkpoints is interpolation, which is a real limitation and a well-studied one [212]. This is the arrangement the indoor-positioning evaluation standard is built around [138], and it is why that community reports the third quartile rather than a mean [251].

Next is an *independent higher-grade device* carried alongside the one under test. It gives you truth everywhere rather than at points, its error is a bounded fraction of the error you are measuring rather than zero, and its mounting relative to the device under test is a new source of error you now own.

Below that is *opportunistic proxy truth*, and it is worth naming because industry uses it. Find episodes in field telemetry where the device was demonstrably stationary, take the estimate’s central value across each episode as an estimated reference, and build an error distribution from the spread around it. The practice is documented in the patent literature [226]. It is prior art for the technique, not evidence that the technique is accurate, and its weakness is exactly the one this chapter keeps returning to: it is a self-consistency measurement wearing the clothes of an accuracy measurement, and a device that is confidently and consistently wrong looks excellent under it.

At the bottom is *no truth at all*, which is where most of your fleet lives permanently and is what the rest of this chapter is for.

## 13.7.4 Versioning, and What Retirement Means

A dataset version is part of every number you report, in exactly the way a cache’s span is part of every statistic computed from it. Two evaluations on differently composed sets are two different measurements, however identical the code that produced them.

That is easy to agree with and easy to underestimate, so here it is measured. This book’s own attitude evaluation set exists in two versions. Version one is the thirteen clean trials the headline filter comparison was built on. The harness behind section 4.5 also scored nine disturbed ones, which that section does not print, so this is a narrower evaluation set and not an untested condition. Version two is the full population of thirty-nine, clean and disturbed. Nothing else changed: same filter, same gains, same error metric, same code. The median per-session error of this book’s own filter reads $1.59^\circ$ on version one and $3.13^\circ$ on version two, a shift of $1.54^\circ$, which is very nearly a doubling of the headline number with no engineering having occurred at all.

The tail moved the other way, and understanding why is worth more than the headline. The ninetieth percentile reads $9.66^\circ$ on version one and $7.48^\circ$ on version two, while the worst single trial barely moved ($11.62^\circ$ against $11.76^\circ$). The tail did not improve. On thirteen values the ninetieth percentile is an interpolation between the second and third worst trials ($10.80^\circ$ and $5.09^\circ$), so version one’s tail statistic was set by two clean trials; on thirty-nine values the same percentile sits well inside the distribution. The statistic changed meaning when the population changed size. Anyone reading a dashboard would have seen *median worse, tail better* and gone looking for the change that caused it, and there was no change. State the version and the population size beside every percentile, always.

**Retire from the leaderboard, never from the regression suite.** When a version is superseded, it comes off the leaderboard, because comparing today’s system against a number computed on a corpus nobody uses any more is meaningless. It stays in the regression suite forever, because the old corpus encodes capabilities the system used to have, and dropping it is how a system silently forgets. This is worth being strict about in the tooling, with three states rather than two: *active*, on the leaderboard; *retired from the leaderboard*, off it but still scored on every build; and *withdrawn*, out of both, which removes a capability from your regression coverage and therefore requires a written reason. A version is keyed on its content, so a set that changes is a new version and not an edit. The same discipline applies to anything else a number depends on: section 14.8 keeps a superseded evaluation run beside the current one rather than deleting it, on the ground that the difference between two runs is itself a measurement.

Document it the way the field has learned to. A dataset ships with a record of its motivation, composition, collection process and intended uses [99], and the operational twin of that record carries the lifecycle: versions, what changed, what it superseded, and its retirement state [252].

> **Code Pointer**
>
> **Data cards and a manifest, generated rather than written.** `book/code/ch11/datacard.py` defines the card and the three lifecycle states; `book/code/ch11/11_data_card.py` walks every provenance sidecar and emits a manifest (hash, population, source kind, licence, state), printing missing fields as gaps. The version-bump numbers above are manifest keys, not hand-typed.

**The audit, run on this book.** Writing the manifest generator made it cheap to point it at this book’s own artifacts, so we did, and then we kept doing it, which mattered more than the first result. Where somebody was actively sweeping, the population gap closed to zero; where nobody was, the licence and source-kind gaps grew, not because anything regressed but because new artifacts arrive faster than provenance is backfilled into old ones. A provenance counter is a measure of attention, and it decays wherever attention moves elsewhere. Every one of those caches looked fine, because a missing licence or population statement produces no error and no visibly wrong value: it produces a number that is correct about a corpus nobody can name. Run the audit before you need it, and keep running it, because the first run is a measurement and the tenth is a control.

> **Result: Provenance counters on this book’s caches**
>
> Of 114 committed caches, 63 record their population in the sidecar and 51 in the cache only; none records it nowhere (an earlier run over 81 found 30). Seventy-four record no licence, against 43 before, and 21 no source kind, against 16. Two artifacts are skipped by name, one the manifest’s own.

## 13.7.5 The Holdout Level Is Decided at Collection Time

Section 8.6.3 shows that a holdout’s *level* decides what a result means: a test set that holds out a route and not a person lets the model already know the walker’s gait, and the verdict reverses when the split is drawn between people. Holding out a track, a session, a subject or a site are four different experiments. That is an evaluation rule, and here is its collection-side consequence, which is the part evaluation cannot fix later.

You must record enough structure *while collecting* to make the split you will eventually need. Which person. Which device. Which site. Which session. Which hardware revision. If those labels are not captured at collection time, no amount of later care reconstructs them, and the corpus is permanently limited to the weakest holdout its labels support. This is the one form of technical debt in the whole loop that cannot be repaid, because the information was never written down.

**The use case nobody imagined is a class, not an anecdote.** Every team has the story: a customer kept the device inside a metal case, somebody mounted it beside a speaker, a user ran the product for eleven hours when the longest session ever recorded in the lab was forty minutes. You cannot enumerate them in advance, but the class is *detectable* even though its members are not predictable. You will not guess the metal case; you will see a segment of the fleet whose field-magnitude statistic sits where your corpus has no mass at all, and that is enough to start step one of the loop. So ship fields that describe the environment and not only the outcome, and report distributions rather than thresholds, because a threshold can only tell you about conditions you already thought of. The measured version of the metal case is in section 13.11, where a real magnet at a stated distance from a real device produces a measurable effect: the story frames the class, and the measurement carries the claim.

**Licensing and consent are two different constraints.** Anything you *cite* carries a licence, and for work that will be sold, the non-commercial datasets that dominate academic benchmarking are simply unavailable, which narrows the field far more than newcomers expect. Anything you *collect* carries consent, which is a different question with a different answer: what the participant agreed to, for how long, for what purpose, and whether that agreement survives the data being used to train something. Neither constraint is satisfied by the other, and a corpus that clears one and not the other is unusable in the way that hurts most, which is late.

## References

[84] Shuo Feng, Haowei Sun, Xintao Yan, Haojie Zhu, Zhengxia Zou, Shengyin Shen, and Henry X. Liu. Dense reinforcement learning for safety validation of autonomous vehicles. *Nature*, 615(7953):620–627, 2023. doi: [10.1038/s41586-023-05732-2](https://doi.org/10.1038/s41586-023-05732-2).

[99] Timnit Gebru, Jamie Morgenstern, Briana Vecchione, Jennifer Wortman Vaughan, Hanna Wallach, Hal Daumé III, and Kate Crawford. Datasheets for datasets. *Communications of the ACM*, 64(12):86–92, 2021. doi: [10.1145/3458723](https://doi.org/10.1145/3458723).

[138] ISO/IEC. ISO/IEC 18305:2016 — information technology — real time locating systems — test and evaluation of localization and tracking systems. International Standard, 1st edition, ISO/IEC JTC 1/SC 31, 2016. URL <https://www.iso.org/standard/62090.html>.

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[212] Carlos Martinez de la Osa, Grigorios G. Anagnostopoulos, Mauricio Togneri, Michel Deriaz, and Dimitri Konstantas. Positioning evaluation and ground truth definition for real life use cases. In *2016 International Conference on Indoor Positioning and Indoor Navigation (IPIN)*, pages 1–7. IEEE, 2016. doi: [10.1109/IPIN.2016.7743650](https://doi.org/10.1109/IPIN.2016.7743650).

[226] Abhishek Mukherji, Huy Phuong Tran, Rong Peng, and Santosh Ghanshyam Pandey. Benchmarking and measurement of location accuracy using crowdsourced data. United States patent US 10,499,197 B1, assignee Cisco Technology, Inc., 2019. URL <https://patents.google.com/patent/US10499197B1/en>. Filed 2018-11-06, priority 2018-11-06, granted 2019-12-03.

[251] Francesco Potortì, Joaquín Torres-Sospedra, Darwin Quezada-Gaibor, Antonio Ramón Jiménez, Fernando Seco, et al. Off-line evaluation of indoor positioning systems in different scenarios: The experiences from IPIN 2020 competition. *IEEE Sensors Journal*, 22(6):5011–5054, 2022. doi: [10.1109/JSEN.2021.3083149](https://doi.org/10.1109/JSEN.2021.3083149).

[252] Mahima Pushkarna, Andrew Zaldivar, and Oddur Kjartansson. Data cards: Purposeful and transparent dataset documentation for responsible AI. In *2022 ACM Conference on Fairness, Accountability, and Transparency (FAccT ’22)*, pages 1776–1826. ACM, 2022. doi: [10.1145/3531146.3533231](https://doi.org/10.1145/3531146.3533231).

[263] Stefan Riedmaier, Thomas Ponn, Dieter Ludwig, Bernhard Schick, and Frank Diermeyer. Survey on scenario-based safety assessment of automated vehicles. *IEEE Access*, 8:87456–87477, 2020. doi: [10.1109/ACCESS.2020.2993730](https://doi.org/10.1109/ACCESS.2020.2993730).

[279] Nithya Sambasivan, Shivani Kapania, Hannah Highfill, Diana Akrong, Praveen Paritosh, and Lora M. Aroyo. “everyone wants to do the model work, not the data work”: Data cascades in high-stakes AI. In *Proceedings of the 2021 CHI Conference on Human Factors in Computing Systems*, pages 1–15. ACM, 2021. doi: [10.1145/3411764.3445518](https://doi.org/10.1145/3411764.3445518).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Datasets That Chase the Field", Section 13.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/datasets-that-chase-the-field/

```bibtex
@incollection{mohamed2026nvmt-13-7-datasets-that-chase-the-field,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Datasets That Chase the Field}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {561--566},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/datasets-that-chase-the-field/}
}
```

## For AI agents

- What this is: Section 13.7 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/datasets-that-chase-the-field/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/datasets-that-chase-the-field/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
