# 13.2 Stages of a Rollout, and What Each One Can Tell You

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 533 to 534.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/>

> **Key Idea**
>
> A rollout is a sequence of ever larger populations, each less like you and each giving you less to see. The richest data comes from the least typical users, so the instrument you need at the end must be built at the start.

Nothing about a rollout is a single event. It is a sequence of populations, each one larger and less like you than the last, and each one giving you less to look at. The reason to think about the sequence explicitly is that the instrument you will need at the end has to be built at the beginning, and by the time you need it the data you would have used to design it is out of reach.

Four stages are worth separating, and table 13.1 is the summary a team can argue over. The staging is this book’s framing; the shape around it is not. Case studies of deployed machine-learning systems report that the workflow is non-linear and loops back on itself repeatedly rather than running once end to end [9]. *Bench and lab* gives you total observability on a device you can instrument to any depth, including truth, and tells you about the system rather than about anybody’s use of it. *In-house alpha* gives you real use by real people who happen to work for you, with every log you care to keep. *Closed beta* gives you outside users who have agreed to detailed logging, so you get partial richness on a population that is at least not employed by you. *General availability* gives you the population, and takes away everything else: no truth, no raw stream, and only the fields your telemetry schema already defines.

**The asymmetry nobody plans around.** Read that list again in the other direction. The stages with the richest data have the least representative users, and the stage with the most representative users has the poorest data. Employees hold the device differently because they know what it does. They live near the office, so they share a climate, a magnetic environment, and a satellite-visibility profile. They carry newer hardware, because that is what gets handed out internally, which means the alpha fleet is systematically younger than the shipped fleet in exactly the sense section 13.9 cares about. And they update constantly, so an alpha population is nearly always running a build the field is not. A clean alpha result is evidence about alpha users. It is worth having and it is not worth generalizing, and the mistake is not believing the number, it is forgetting the population it belongs to.

**Shadow mode.** There is one technique that recovers part of what general availability took away, and it is worth naming precisely because teams reinvent it under five different names. Run the new version of the estimator alongside the shipped one, on the same inputs, on real devices, with its output recorded and discarded rather than used. You then compare the two versions against each other instead of against a truth neither of them has. This is established industry practice rather than a published result: the automotive form of it, running a candidate build in the background of a production vehicle purely to log what it would have decided, is documented in the patent literature [116], and it is prior art for the practice and its vocabulary, not evidence that the practice works.

What it buys is genuine and specific: a change measured on the real population, at real scale, before it affects a single user, which is the only way to see the tail of a distribution you do not control. The machinery for running such a comparison honestly, and the long list of ways a large-scale online comparison misleads the people reading it, are well documented in the controlled-experiment literature and transfer directly [161]. What it costs is compute, memory and power on a device that has none to spare, plus the standing complexity of two estimators in one binary and the discipline to keep the shadow one from ever touching an output.

Its blind spot is the one you must say out loud, because a shadow comparison is seductive. *Agreement is not correctness.* Two versions that share an assumption, a coordinate convention, a calibration seed or a sensor model will agree beautifully while both being wrong, and the shadow result will look like a clean pass. A shadow comparison can tell you a change is behaving differently. It cannot tell you which of the two is right, and if you need that, you need one of the stages above or the collection loop of section 13.7.

**What a full log buys while you still have one.** At the stages where you can record everything, record the things that make a failure *reproducible* rather than merely visible. Keep the raw inputs and observation values with their uncertainty, acquisition and arrival timestamps mapped into a common clock, input and observation interval endpoints, and uniquely identified candidate events, including those a state-dependent gate rejected. Preserve the initial state and covariance, configuration and calibration changes, mode switches and resets, and the build identity. The estimator’s innovations, gate decisions and output epochs then let the replay be checked against what happened in the field. Sections 11.3 and 11.4 supply the event-order and history contract; replay recomputes state-dependent decisions from that record.

Complete inputs make a session reproducible only with a specified execution contract. Fix event ordering, random seeds where used, and the numerical environment, then check output agreement under a declared tolerance; bitwise equality needs its own verification. A support ticket can then become a regression test. Such a capture is available only at the stages where somebody has agreed to share the raw data.

> **Code Pointer**
>
> **Replay, and reduce to what may leave.** `book/code/sim/telemetry.py` turns a recorded session into one privacy-safe record, deterministically; `book/code/ch11/11_telemetry_session.py` runs it on one real trial and prints the byte cost. `InstrumentedMEKF` in `book/code/ch11/11_notruth_metrics.py` recovers the innovation and consistency statistic, with a test proving its state stream bit-identical to the shipped filter.

**The transition is the hard part.** Every question you will want at general availability has to exist in the schema before you get there, because you cannot backfill a measurement you did not take. That sentence is the whole reason this section precedes the telemetry section instead of following it. The practical consequence is a bias worth adopting: during beta, spend the schema budget on cheap, general-purpose fields rather than precise, specific ones. A coarse histogram of a quantity you are not yet curious about will answer a question you have not had yet. A perfectly chosen scalar answers the question you already knew you had, which you were going to answer anyway from the logs you still have.

**Table 13.1.** What each rollout stage can and cannot tell you. Read the second and fifth columns together: observability falls as the population becomes representative, which is why the instrument for the last row has to be designed during the second and third. Costs are stated as kinds rather than magnitudes, because this book has no fleet and a plausible number here would be an invention.

| **Stage** | **Data you can get** | **Questions it answers** | **What it cannot answer** | **Cost and risk** |
| --- | --- | --- | --- | --- |
| Bench and lab | Everything, including truth and instrumentation the product does not ship | Does the system meet its specification under conditions you chose | Anything about how people use it | Engineering time; the risk is believing a controlled result generalizes |
| In-house alpha | Full raw logs, filter internals, build and configuration identity | Does it work in real use; can a failure be reproduced and replayed | What the population does, since the users are employees | Cheap in data terms; the risk is a systematically young, informed, local fleet |
| Closed beta | Detailed logs under explicit consent, from outside users | Which failures survive contact with people who did not build it | Rare conditions, because the population is still small | Storage, battery, consent management; the risk is a self-selected population |
| General availability | Only the telemetry schema you defined earlier (section 13.3), aggregated on the device | How common a condition is; whether a segment moved; whether a revision differs | Why one session went wrong, and anything you did not think to measure | Bytes, battery, and the permanent maintenance cost of every field; the risk is discovering a missing field too late to add it |

## References

[9] Saleema Amershi, Andrew Begel, Christian Bird, Robert DeLine, Harald Gall, Ece Kamar, Nachiappan Nagappan, Besmira Nushi, and Thomas Zimmermann. Software engineering for machine learning: A case study. In *2019 IEEE/ACM 41st International Conference on Software Engineering: Software Engineering in Practice (ICSE-SEIP)*, pages 291–300. IEEE, 2019. doi: [10.1109/ICSE-SEIP.2019.00042](https://doi.org/10.1109/ICSE-SEIP.2019.00042).

[116] Magnus Gyllenhammar, Carl Zandén, Majid Khorsand Vakilzadeh, and Mina Alibeigi. Vehicle software shadow mode testing. United States patent US 12,182,010 B2, assignee Zenseact AB, 2024. URL <https://patents.google.com/patent/US12182010B2/en>. Application US 17/705,623 filed 2022-03-28, priority 2021-04-23, published as US 2022/0342804 A1 on 2022-10-27, granted 2024-12-31.

[161] Ron Kohavi, Alex Deng, Brian Frasca, Toby Walker, Ya Xu, and Nils Pohlmann. Online controlled experiments at large scale. In *Proceedings of the 19th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, pages 1168–1176. ACM, 2013. doi: [10.1145/2487575.2488217](https://doi.org/10.1145/2487575.2488217).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Stages of a Rollout, and What Each One Can Tell You", Section 13.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/

```bibtex
@incollection{mohamed2026nvmt-13-2-stages-of-a-rollout-and-what-each-one-can-tell-you,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Stages of a Rollout, and What Each One Can Tell You}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {533--534},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/}
}
```

## For AI agents

- What this is: Section 13.2 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
