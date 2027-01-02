# Chapter 13. Production Assessment: What the Field Tells You

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 529 to 589.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/>

How to judge a tracker in the field without ground truth. Covers health signals, small privacy-preserving telemetry records, detecting drift in the data, changing hardware, sensor ageing, and the difference between detecting a failure and ranking how bad it is.

[PDF, 61 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch13-production-assessment.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch11) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · Applying uncertainty scales from another vehicle reduced median coverage during gaps from 100% to 75.7% in 14 mounted phone windows. Validate on the intended installation. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

In the preceding chapters this book has measured its own work under conditions it arranged. The corpora were chosen, the reference trajectories were installed, and the devices belonged to us. Every headline number so far is true given all three. Shipping ends all three on the same day, for every user at once.

Start with what that costs, measured rather than asserted. Take the attitude filter this book built and hold everything fixed: same code, same gains, same error metric. Across twenty-three clean recordings its median session error is $1.67^\circ$. Across the four recordings made while a magnet sat in the room the device was moving through, the same filter reads $5.89^\circ$. No parameter changed and nothing broke. The environment changed.

The next comparison is the one worth carrying into the chapter, because it runs against the intuition most engineers bring. Five recordings have a magnet stuck directly to the device, which sounds like the worse insult. The same filter reads a median of $3.1^\circ$ on those, against $5.9^\circ$ for the magnet that merely shared the room. That is a pattern and not a law. Five sessions against four cannot settle it (a rank test gives $p = 0.19$), and the two closest attached magnets read $6.3^\circ$ and $6.1^\circ$. There is still a reason to expect it. A disturbance that rides along with the device is close to a constant offset in the device’s own frame, and an estimator absorbs part of a constant. A disturbance that sits in the world is a field the device travels through, and there is nothing constant about it. The insult you would have thought to test for may be the one your system already half handles.

Neither recording is exotic. They are the measured stand-in for something every shipping team eventually reads in a support ticket: a customer kept the device in a metal case, or in a pocket beside a phone, or clipped to a dashboard mount with a speaker behind it. You did not imagine that placement, so your corpus does not contain it, so your benchmark never saw it, and the first evidence you get is a complaint you cannot reproduce.

Two instruments are available for that problem and they are separated by a wall. The first is the *log*: the raw sensor stream, the filter’s internals, everything, rich enough to reproduce a failure exactly. You can have it from devices you own and from users who have consented, which is a small and unrepresentative population. The second is *telemetry*: a handful of numbers per session, computed on the device, thin enough to be defensible at any scale. You can have it from everyone. The wall between them is privacy, and it does not move. Most of this chapter is serious engineering with the thin instrument.

Four things then move underneath you, and they are the chapter’s four middle sections. Ship a feature and the population shifts, so every baseline you compared against is describing different users. Let time pass and the dataset stops representing anybody. Ship a hardware revision and the sensor’s numbers change underneath an unchanged estimator. Leave a device in service and the sensor ages. Only the first of those is something you did on purpose.

The deliverable is therefore not a report. It is a loop: ship, measure through the narrow pipe, find the gap between what your corpus covered and what the field is doing, collect against the gap, version the dataset, change the system, ship again. Every section here is one stage of that loop, and the sections that are not stages describe the two things that arrive whether or not you ship anything.

With this chapter the system is complete and it is instrumented, which finishes the largest part of the book. Everything after it asks a different question: whether a loop like this one can be closed by the system itself, with the engineer steering rather than turning the crank. The next two chapters take it up: chapter 14 builds a specialized agent and measures whether specialization is worth anything, and chapter 15 puts an actor on every stage of the loop.

## Sections

- [13.1 The System You Shipped Is Not the System You Measured](the-system-you-shipped-is-not-the-system-you-measured/index.md), p. 530
- [13.2 Stages of a Rollout, and What Each One Can Tell You](stages-of-a-rollout-and-what-each-one-can-tell-you/index.md), p. 533
- [13.3 Telemetry: Serious Measurement Through a Narrow Pipe](telemetry/index.md), p. 535
- [13.4 Measuring People Without Watching Them](measuring-people-without-watching-them/index.md), p. 544
- [13.5 Per-Sensor Health at Fleet Scale](per-sensor-health-at-fleet-scale/index.md), p. 549
- [13.6 The Ground Moves: Shift, Bias, and Feedback](the-ground-moves/index.md), p. 552
- [13.7 Datasets That Chase the Field](datasets-that-chase-the-field/index.md), p. 561
- [13.8 Every Hardware Revision Is a New Sensor](every-hardware-revision-is-a-new-sensor/index.md), p. 567
- [13.9 Sensors Age](sensors-age/index.md), p. 571
- [13.10 Running the Loop: Triage, Ownership, and Release Gates](running-the-loop/index.md), p. 576
- [13.11 Case Study: Reading a Fleet That Was Never Instrumented](case-study/index.md), p. 579
- [13.12 Takeaways](takeaways/index.md), p. 584

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Production Assessment: What the Field Tells You", Chapter 13 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/

```bibtex
@incollection{mohamed2026nvmt-production-assessment,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Production Assessment: What the Field Tells You}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {529--589},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/}
}
```

## For AI agents

- What this is: The opening page of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
