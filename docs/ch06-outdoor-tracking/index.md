# Chapter 6. Outdoor Tracking: Fusing IMU and GPS

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Online PDF pages 210 to 250.
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/>

How to build an outdoor tracker that fuses inertial sensors with GPS using an error-state extended Kalman filter. Covers IMU preintegration, local and geodetic frames, cold start, outlier gating, barometric height, GPS outages, and a benchmark on a real pedestrian recording.

[PDF, 41 chapter pages + supplement](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch06-outdoor-tracking.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · On four Hong Kong phone recordings, adding IMU data reduced gap P90 on one. The phone location service may already use inertial measurements. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. On six walks with continuous GPS, median per-walk P90 horizontal error was 4.34 m for the tracker and 4.33 m for GPS alone. For the 42 car segments with 30-second gaps it was 15.92 m and 110.52 m respectively. The chapter’s RMS comparison uses a different measure. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

This is the first tracking chapter. Everything before it built pieces: a conditioned inertial signal (chapter 3), an attitude estimate from the inertial sensors (chapter 4), and a conditioned satellite fix (chapter 5). None of those alone answers the question a tracking system exists to answer, which is *where am I now*. The inertial sensors know how the device is moving from millisecond to millisecond but have no idea where it started and drift away from the truth within seconds. The satellite receiver knows the absolute position but only every so often, with meters of noise, and not at all under a bridge. Fusing the two is the whole game, and this chapter plays the basic version of it: a loosely-coupled extended Kalman filter that turns a high-rate inertial stream and a sparse satellite fix into a single outdoor position and velocity track. One optional extension, a barometer, then gives the vertical channel a height reference of its own.

Two promises frame the chapter, and both are kept honestly. The first is that this tracker works, and the chapter says where. On foot, with steady satellite fixes, its position only matches a simple filter on those fixes alone: over six real walks the median root-mean-square error is 2.82 meters for the tracker and 2.80 for the simple filter. It earns its place when fixes are sparse or missing. On a car started from the satellite course, with one fix every ten seconds, it holds 3.0 meters against 14.9 and is the better of the two on 63 of 64 drives. It also carries an attitude, which a position filter does not have. The second is that it is not enough. Even with the calibrated (chapter 2), conditioned (chapter 3), temperature-compensated signals the book has spent five chapters earning, and even with the preintegrated motion model this chapter introduces, a loosely-coupled tracker has a ceiling it cannot break. Naming that ceiling precisely is what motivates the rest of the book. This chapter is the grounding, not the destination.

## Sections

- [6.1 From Attitude to a Moving Track](from-attitude-to-a-moving-track/index.md), p. 211
- [6.2 The Loosely-Coupled EKF](the-loosely-coupled-ekf/index.md), p. 212
- [6.3 From Double Integration to IMU Preintegration](from-double-integration-to-imu-preintegration/index.md), p. 218
- [6.4 Where Do You Fuse? Geodetic versus Local NED](where-do-you-fuse-geodetic-versus-local-ned/index.md), p. 220
- [6.5 Cold Start: The First Barrier](cold-start/index.md), p. 223
- [6.6 Metrics That Do Not Lie](metrics-that-do-not-lie/index.md), p. 225
- [6.7 Trusting the Fix: Modeling Its Noise and Rejecting Outliers](trusting-the-fix/index.md), p. 229
- [6.8 Barometric Height: A Second Aid for the Vertical Channel](barometric-height/index.md), p. 234
- [6.9 When the Stream Misbehaves: Outages, Dropouts, and Late Fixes](when-the-stream-misbehaves/index.md), p. 240
- [6.10 The Honest Ceiling of Loosely-Coupled Tracking](the-honest-ceiling-of-loosely-coupled-tracking/index.md), p. 244
- [6.11 Case Study: Benchmarking the Outdoor Tracker](case-study/index.md), p. 245
- [6.12 Takeaways](takeaways/index.md), p. 249

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Outdoor Tracking: Fusing IMU and GPS", Chapter 6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/

```bibtex
@incollection{mohamed2026nvmt-outdoor-tracking,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Outdoor Tracking: Fusing IMU and GPS}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {210--250},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/}
}
```

## For AI agents

- What this is: The opening page of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
