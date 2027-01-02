# Chapter 11. Multirate Fusion: When Measurements Arrive Late

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Online PDF pages 450 to 474.
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/>

How to fuse sensors that run at different rates and report late. Covers measurement time against arrival time, rewinding and replaying the filter, keeping a history, and what correct timing does and does not improve.

[PDF, 25 chapter pages + supplement](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch11-multirate-fusion-and-delayed-measurements.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · Both smoothers split IMU intervals at correction times. Loose smoothing uses the final GPS decisions after replay and stops at a position reset. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. Clock drift and delivery delay require separate checks. Use matching physical events to align clocks, then use measurement time for fusion and arrival time for the history limit. At 1, 10 and 100 Hz the revised tracker rejected the same expired bicycle controls. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

An accurate position fix arrives, the tracker accepts it, and the vehicle jumps backward. Nothing was wrong with the satellite measurement. It described the vehicle before the turn; the filter compared it with the vehicle after the turn. The correction was calculated carefully and applied to the wrong physical time.

The book has already met each piece of this failure. Section 6.9 introduced late fixes, section 10.6.2 separated the schedules inside a large filter, and section 10.7 compared machines that retain different amounts of history. This chapter connects those pieces into a temporal contract: which time an observation describes, which history permits its correction, and what the system promises to publish while that history is still changing. The same contract applies to a satellite fix, a slow pressure reading, and a learned displacement whose computation finishes after its input window closes.

The governing question is short: when did this measurement happen? Answering it determines whether to update now, reconstruct the present from a corrected past, or correct a past state that the estimator deliberately kept.

## Sections

- [11.1 Different Rates, Different Clocks, Different Problems](different-rates-different-clocks-different-problems/index.md), p. 450
- [11.2 The Residual Belongs to a Time](the-residual-belongs-to-a-time/index.md), p. 453
- [11.3 Put Every Event on the Same Timeline](put-every-event-on-the-same-timeline/index.md), p. 454
- [11.4 Rewind, Correct, and Replay](rewind-correct-and-replay/index.md), p. 456
- [11.5 Keep a Historical State: Stochastic Cloning](keep-a-historical-state/index.md), p. 459
- [11.6 Keep the Recent Trajectory Editable](keep-the-recent-trajectory-editable/index.md), p. 461
- [11.7 How Much History Can the System Afford?](how-much-history-can-the-system-afford/index.md), p. 464
- [11.8 Choose the Method by Its Contract](choose-the-method-by-its-contract/index.md), p. 465
- [11.9 Case Study: The Same Walk, Different Arrival Times](case-study/index.md), p. 467
- [11.10 Takeaways](takeaways/index.md), p. 473

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Multirate Fusion: When Measurements Arrive Late", Chapter 11 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/

```bibtex
@incollection{mohamed2026nvmt-multirate-fusion-and-delayed-measurements,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Multirate Fusion: When Measurements Arrive Late}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {450--474},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/}
}
```

## For AI agents

- What this is: The opening page of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
