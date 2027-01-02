# Chapter 4. Attitude Filters: Turning Calibrated Signals into Orientation

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Online PDF pages 140 to 179.
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/>

How to estimate orientation from gyroscope, accelerometer and magnetometer. Covers complementary and gradient-descent filters (Mahony and Madgwick), a multiplicative extended Kalman filter, starting from an unknown heading, and a benchmark against optical motion capture.

[PDF, 40 chapter pages + supplement](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch04-attitude-filters.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · Re-expressing the same BROAD 31 motion in different body axes changed heading RMSE from 1.58° to 2.50°. An experimental change to gradient normalization gave 2.20° in both frames. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. Online compass calibration settled on 28 of 39 BROAD recordings. The other 11 never covered enough orientations. A long recording of motion in one direction can still leave the compass offset unknown. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

Three chapters of groundwork buy one thing: signals you can trust. Chapter 1 placed the sensors and characterized what they measure and how they lie. Chapter 2 kept them honest in the field, and chapter 3 cleaned the stream before any estimator touched it. Along the way calibration and conditioning both leaned on a three-degrees-of-freedom (3DOF) attitude filter as a black box, a component assumed to exist whenever a method needed to know which way the device was pointing. This chapter opens that box. With a placed, calibrated IMU, and optionally a magnetometer, orientation is the first estimate every tracking system needs, the foundation that dead reckoning, inertial navigation system (INS)/GNSS fusion, and pedestrian tracking are all built on top of. The plan is a full one. We start from the static answer, Wahba’s problem of finding the one rotation that best fits a set of reference-and-measurement vector pairs, and let it fix a representation for rotation and the degree-of-freedom budget that decides everything after. We then establish the shared predict-correct structure every attitude filter instantiates and build the method landscape from the cheapest complementary filter through the gradient-descent filter to a full Kalman filter derived from first principles, and on to sliding-window and IMU preintegration methods. We settle the 6DOF-versus-9DOF question, cold-start a filter from that first vector pair, benchmark the methods on real data against optical ground truth, design for magnetic disturbance and temperature, run it through the practical realities of dropouts, delays, and multi-rate streams, budget the compute, and close by assembling the calibration of chapter 2 and the filters of this chapter into one configurable pipeline you can run end to end. The Kalman filter this chapter builds is also the seed the motion-tracking chapter grows into a full position and velocity estimator.

## Sections

- [4.1 The Attitude Problem: From Calibrated Signals to Orientation](the-attitude-problem/index.md), p. 141
- [4.2 Building an Attitude Filter: The Method Landscape](building-an-attitude-filter/index.md), p. 146
- [4.3 6DOF vs 9DOF: What the Magnetometer Buys and Costs](6dof-vs-9dof/index.md), p. 156
- [4.4 Cold Start: Initializing the Filter](cold-start/index.md), p. 157
- [4.5 Benchmarking on Real Data: A Method Bake-Off](benchmarking-on-real-data/index.md), p. 160
- [4.6 Designing for Magnetic Disturbance Rejection](designing-for-magnetic-disturbance-rejection/index.md), p. 165
- [4.7 Temperature and the Filter](temperature-and-the-filter/index.md), p. 167
- [4.8 Operating the Filter: Dropouts, Delays, and Degenerate Motion](operating-the-filter/index.md), p. 169
- [4.9 Compute and Memory Budget](compute-and-memory-budget/index.md), p. 173
- [4.10 Capstone: The Configurable Attitude Pipeline](capstone/index.md), p. 174
- [4.11 Case Study: The Full Pipeline End-to-End on Real Data](case-study/index.md), p. 176
- [4.12 Takeaways and What’s Next](takeaways-and-whats-next/index.md), p. 178

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Attitude Filters: Turning Calibrated Signals into Orientation", Chapter 4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/

```bibtex
@incollection{mohamed2026nvmt-attitude-filters,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Attitude Filters: Turning Calibrated Signals into Orientation}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {140--179},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/}
}
```

## For AI agents

- What this is: The opening page of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
