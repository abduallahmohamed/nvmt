# 6.12 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 249 to 250.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/takeaways/>

This chapter turned the attitude estimate of chapter 4 into a moving position track by fusing the inertial sensors with a satellite receiver in a loosely-coupled extended Kalman filter. The estimator is not new: it is the error-state EKF of section 4.2.4, extended with position, velocity, and accelerometer-bias states, driven by an inertial process model and corrected by the satellite fix. The fix observes those states only as fast as the motion allows: at rest or in a straight line it sees the accelerometer bias along gravity but each horizontal component only in sum with a tilt angle. A change of speed separates only the along-track pair and exposes heading; it takes turns to separate both pairs. Between fixes, IMU preintegration summarizes the inertial motion into a delta-velocity and delta-position increment that runs at the fix rate and stays correctable under a changing bias, an efficiency and a bridge to later fusion rather than a requirement. The fusion frame is a real choice: fuse in an Earth-centered frame, or anchor a local tangent frame and reconstruct geodetic output, knowing that single-precision storage of latitude and longitude silently quantizes position at the decimeter level and that a tangent frame must be re-anchored as it leaves its anchor, while a double-precision round trip loses nothing. Cold start is the first barrier, the transient while the full state converges from large uncertainty, distinct from the receiver’s time to first fix and from the deep cold-start problem of chapter 12. The track is judged by metrics that do not lie: percentiles rather than a mean, along-track and cross-track and vertical rather than a scalar, and Mahalanobis and NEES consistency because an over-confident covariance is a bug. Running the tracker on a real stream means modeling the measurement noise from the receiver’s own reported accuracy and inflating it for the non-Gaussian tail, gating outliers on the Mahalanobis distance against a chi-square threshold, and handling the gaps a production system meets: satellite outages that force honest coasting, dropped or saturated inertial samples, and out-of-sequence fixes in both real-time and batch pipelines. Chapter 11 develops the timestamp, replay, and retained-history policies that make those late fixes usable. An optional barometer adds one state to the fifteen, a slowly drifting height-datum offset that the satellite fixes observe, and fuses its height through a row carrying minus one on the Down position; it gives the vertical channel a reference of its own, buys no horizontal accuracy, and leaves the fifteen-state baseline as the default. The case study of section 6.11 runs this tracker end to end on a real outdoor route and shows what it earns and what it does not: scored against an independent reference the tracker holds a few-meter median, which a simple filter on the satellite fixes alone matches while the fixes are steady, and the covariance diagnostics expose an over-confidence that accuracy alone misses. The inertial sensors pay when fixes are sparse or missing and the heading is known, as on a car started from its satellite course. Its one dramatic failure, an over-confident gate starving the filter of the very fixes that would correct it, is caught by the consistency metrics rather than by luck, and it returns when the fixes are thinned. And the chapter was honest about its ceiling: satellite outages, non-Gaussian error, and the loose architecture cap the accuracy in exactly the hard environments where tracking matters, which is what the better motion models of chapters 7 and 8, the tightly-coupled fusion of chapter 10, and the deep cold start of chapter 12 exist to address. The chapter’s deliverable is the loosely-coupled tracker in the book’s package, the grounding on which the rest of the tracking work is built.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 6.12 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/takeaways/

```bibtex
@incollection{mohamed2026nvmt-6-12-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {249--250},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/takeaways/}
}
```

## For AI agents

- What this is: Section 6.12 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
