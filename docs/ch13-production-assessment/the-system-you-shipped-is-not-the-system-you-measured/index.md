# 13.1 The System You Shipped Is Not the System You Measured

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 530 to 532.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/>

> **Key Idea**
>
> Production takes away truth, raw data and control, and gives back one thing: scale. The job is to design thin, truth-free observations that a very large fleet can turn into answers.

Production takes three things away, and it is worth being precise about what each one was buying, because the replacements are different in each case.

The first is *truth*. Every accuracy number in this book so far exists because something in the room knew the answer independently: an optical tracker, a surveyed marker, a receiver of a better grade than the one under test. Nobody in the field is carrying that. This is the loss that sounds fatal and is not, and section 13.3 is the argument for why.

The second is *raw data*. Even where a signal exists on the device, you may not be allowed to move it. A trajectory is close to an identifier, so the legal, ethical and engineering answer converge on the same instruction: do not collect one. Section 13.4 takes that seriously rather than treating it as a compliance chore, because the constraint decides the schema and the schema decides which questions you will ever be able to ask.

The third is *control*, and it is the one teams underestimate. In a corpus you decide what happens. In the field, users decide, and they decide at a scale that guarantees somebody will do the thing you believed impossible. A deployed system is coupled to a world that changes for reasons of its own, and that coupling, not the algorithm, is where the ongoing cost lives [288].

Against those three losses there is exactly one compensating asset, and the whole chapter is about spending it well: *scale*. A curated corpus is deep and narrow. A fleet is shallow and extraordinarily wide. Ten thousand sessions of six numbers each will tell you things that fifty perfectly instrumented sessions cannot, because the fifty do not contain the tail and the ten thousand do. The question that organizes production assessment is therefore not how to recover the measurement you lost. It is which questions a very large sample of very thin observations can answer, and how to design the thin observation so that the answer survives.

That reframing has a practical consequence immediately. Watching the accuracy series is not monitoring, partly because in the field there is no accuracy series to watch, and mostly because a system can fail in ways an outcome metric never registers [40]. What you monitor instead is the input distribution, the estimator’s own internal statistics, and the health of each sensor. All three exist already, in earlier chapters, for other reasons.

Figure 13.1 draws the arrangement those pieces make, and it is worth walking once before the detail arrives. You *ship*, in stages, because each stage answers a different class of question (section 13.2). You *observe* through telemetry, which is the book’s own truth-free checks aggregated over a population (section 13.3), across a privacy boundary that shapes what the observation can be (section 13.4) and with per-sensor health as its most diagnostic layer (section 13.5). You *detect the gap*, which means separating a real regression from the four ways the ground moves on its own (section 13.6). You *collect against the gap* and version what you collect (section 13.7). You *change the system* and ship again, and the week-to-week discipline that keeps the cycle honest is section 13.10. Two arrows enter the loop from outside it: a hardware revision changes the sensor underneath you (section 13.8), and the sensor ages whether or not anyone ships anything (section 13.9). Neither is a stage, because neither waits for your release calendar.

![The production assessment loop as one picture, each stage labelled with the section that owns it, a hardware revision and an aging sensor entering from below, and the privacy boundary separating the device from what may leave it](../img/11_loop.svg)

**Figure 13.1.** The chapter as one picture. Each stage carries the section that owns it, and the two stages that are not stages at all enter from below: a hardware revision (section 13.8) and an aging sensor (section 13.9) arrive whether or not you ship anything. The dashed line is the privacy boundary. Below it is the device; above it is what you are allowed to hold. Your release crosses it inward and an aggregate statistic crosses it outward, never a trace (section 13.4); the consented captures of the early stages (section 13.2) are a separate instrument and not part of this loop. The tracked system is one block because its internals are fig. 10.8’s subject, not this one’s. Nothing here closes itself: every return to *ship* is a change somebody decided to make. Source: `book/figures/11_loop.py` (illustration; no corpus).

One promise gets landed here before anything else. Section 10.10 closed the tracker by naming, honestly, what the book had not yet built, and the last item was everything that happens after deployment, when the system meets users and environments nobody tested. That gap is this chapter. The tracker was complete as a tracker and it was not yet a product, and the difference between those two words is an instrument.

A caution to carry through, because it is the failure mode this chapter is most likely to produce in a careful reader. Every statistic here is computable without truth, and none of them measures correctness. They measure self-consistency, which is a different property. A filter that knows it is struggling shows up in all of them. A filter that is confidently wrong shows up in none, and section 12.8 is the single-session portrait of exactly that failure. Where each family is blind is stated where each family is introduced, and the case study at the end of the chapter measures how much the signal is actually worth rather than asserting it.

## References

[40] Eric Breck, Shanqing Cai, Eric Nielsen, Michael Salib, and D. Sculley. The ML test score: A rubric for ML production readiness and technical debt reduction. In *2017 IEEE International Conference on Big Data (Big Data)*, pages 1123–1132. IEEE, 2017. doi: [10.1109/BigData.2017.8258038](https://doi.org/10.1109/BigData.2017.8258038).

[288] D. Sculley, Gary Holt, Daniel Golovin, Eugene Davydov, Todd Phillips, Dietmar Ebner, Vinay Chaudhary, Michael Young, Jean-François Crespo, and Dan Dennison. Hidden technical debt in machine learning systems. In *Advances in Neural Information Processing Systems 28 (NIPS 2015)*, 2015. URL <https://papers.nips.cc/paper_files/paper/2015/hash/86df7dcfd896fcaf2674f757a2463eba-Abstract.html>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The System You Shipped Is Not the System You Measured", Section 13.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/

```bibtex
@incollection{mohamed2026nvmt-13-1-the-system-you-shipped-is-not-the-system-you-measured,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The System You Shipped Is Not the System You Measured}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {530--532},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/}
}
```

## For AI agents

- What this is: Section 13.1 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
