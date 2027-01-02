# Chapter 10. Tightly-Coupled Fusion: One Filter, All the States

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 393 to 449.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/>

How to fuse raw satellite measurements with inertial data in one filter, so that even one or two visible satellites still help. Covers receiver clock states, observability, integrity checks, and smoothing over a window of time.

[PDF, 57 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch10-tightly-coupled-fusion.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · Real GPS L1 replays now cover stationary and moving starts, rejected updates and intervals with at most three satellites. Across seven moving starts, median P90 was 3.14 m and the worst was 56.28 m. An experimental clock correction helped the worst phone but hurt the other six. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

By the end of chapter 8 the book had a working system, and it was a system made of parts. Calibration runs as its own stage (chapter 2), conditioning as another (chapter 3), and the motion model as a third (chapters 7 and 8). The tracker uses what they produce, along with a satellite fix the receiver has already solved (chapter 6). Each part was designed, tuned, and debugged on its own, which is why the book could build them one at a time. The tracker itself was never split into stages. It has estimated position, velocity, attitude, and the inertial biases jointly in one state since section 6.2. The chain of separate stages is everything upstream of it.

This chapter folds that chain into the filter. A tightly-coupled system estimates everything in one state, and that means considerably more than fusing raw satellite signals. The motion model’s parameters, the sensor calibration, the mounting geometry, the time offsets, the receiver’s own clock, and the position all live in the same state vector. The same update corrects them all, so evidence about any one of them improves the estimate of all of them. That is the ambition, and it is the last architectural step the book takes.

The phrase “tightly coupled” covers two questions that are constantly confused. The first, and the one this chapter leads with, is how much the single filter estimates. It can estimate only the inertial-navigation state the book already carries, or it can also absorb the calibration and motion-model parameters that earlier chapters left to separate stages. The second question is where the satellite data enters the fusion. It can enter as the finished position solution, as the raw pseudoranges and Doppler measurements before the receiver has solved, or deep inside the receiver’s own tracking loops. The two questions are independent, and this chapter takes a position on each.

A third question comes up once the filter is built. The Kalman filter is a choice, not a law, and a large literature solves this same problem with smoothers and factor graphs instead. Section 10.7 arranges that family along a single axis and says where each point on it is worth using.

The chapter makes two promises. The first is that the unified filter genuinely removes part of the limit described in section 6.10. It keeps estimating through a partial outage. It judges each satellite on its own statistic instead of accepting or discarding a whole epoch. It models the correlated satellite error that the loose filter could only handle by inflating its noise. And it estimates the motion-model scale that chapter 8 could only measure. The second is that all of this costs something real. Raw measurements are unavailable on most consumer receivers. One large coupled state is markedly harder to tune and to debug than a stack of separable parts. Separable parts also have a deployment advantage that one large filter cannot match. So the chapter ends without naming a winner: there is no best architecture here, only architectures matched to a setup. Section 10.10 lays out the whole system built across this book at once. By then you should be able to make that match deliberately rather than by fashion.

## Sections

- [10.1 The Coupling Plane: Two Questions, Three Landmarks](the-coupling-plane/index.md), p. 394
- [10.2 The Tightly-Coupled Measurement Model](the-tightly-coupled-measurement-model/index.md), p. 398
- [10.3 Fusing Through Partial Visibility](fusing-through-partial-visibility/index.md), p. 404
- [10.4 Per-Satellite Integrity and Correlated Errors](per-satellite-integrity-and-correlated-errors/index.md), p. 407
- [10.5 One State for Everything: The Self-Calibrating Filter](one-state-for-everything/index.md), p. 412
- [10.6 Tuning, Scheduling, and Debugging One Big Filter](tuning-scheduling-and-debugging-one-big-filter/index.md), p. 420
- [10.7 The Same Filter, Many Estimators](the-same-filter-many-estimators/index.md), p. 424
- [10.8 A Glimpse of Carrier Phase](a-glimpse-of-carrier-phase/index.md), p. 434
- [10.9 Practical Realities of Raw-Measurement Fusion](practical-realities-of-raw-measurement-fusion/index.md), p. 436
- [10.10 The Complete System, from Raw Sensor to Here](the-complete-system-from-raw-sensor-to-here/index.md), p. 438
- [10.11 Case Study: Tight Versus Loose on Raw Measurements](case-study/index.md), p. 441
- [10.12 Takeaways](takeaways/index.md), p. 446

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Tightly-Coupled Fusion: One Filter, All the States", Chapter 10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/

```bibtex
@incollection{mohamed2026nvmt-tightly-coupled-fusion,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Tightly-Coupled Fusion: One Filter, All the States}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {393--449},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/}
}
```

## For AI agents

- What this is: The opening page of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
