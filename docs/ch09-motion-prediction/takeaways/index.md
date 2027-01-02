# 9.9 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 391 to 392.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/takeaways/>

A forecast describes an interval nothing has seen (section 9.1). It is usable only with a horizon, a deadline and an honest uncertainty, and that uncertainty grows faster than linearly with the horizon (section 9.2). The average of two possible futures is a place nobody goes.

Choose a family by what the device can feed it, not by a leaderboard (section 9.3). With only its own motion, a device has the classical roll-out and a sequence model. On foot the roll-out had the lower median error at every horizon but the shortest, and the trained network the smaller maximum at most of them. In the car the network was not usable (section 9.3.9).

Fuse a forecast only to the extent that it was computed from something the filter has not already used (section 9.5). The covariance update never looks at the measurement, so a forecast built from the filter’s own posterior buys confidence with no data. The accuracy table can even improve, and only a consistency statistic sees the problem. Keep a switch-off policy driven by signals that need no truth (section 9.6). A message from another agent can bring new information, along with delay and errors you cannot inspect. That part is argued here, not measured (section 9.7).

The case study ran the complete tracker through satellite outages (section 9.8):

- **On foot the gain comes from the gyro’s course.** A simple rule, the last speed turned by the gyro, was at least as good as the learned system on these walks. Under the tracker’s own course the learned increment did no better at sixty seconds than holding the last velocity. The reference course is a bound no device has. With one walker, these are observations and not a ranking.
- **The forecast adds almost nothing** at the longer outages, because it offers evidence the filter already holds. It helps consistently at one shorter length only, as a sign over a few recordings of one walker.
- **A route offers evidence the filter does not hold.** On foot at sixty seconds the upper bound on it is large under the gyro-carried and reference courses and almost absent under the tracker course. No route a device could really have was measured.
- **In the car, wheel speed is what matters** and the forecast changes little. On drives logged in another configuration the complete tracker was worse than the coast along track at outages up to twenty seconds.
- **The tracker became confident and wrong**, and it rejected good fixes when they returned. Its calibration failed even on the walk it was measured on.

A predictor does not add observations. A prior is worth what the baseline is already missing.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 9.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/takeaways/

```bibtex
@incollection{mohamed2026nvmt-9-9-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {391--392},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/takeaways/}
}
```

## For AI agents

- What this is: Section 9.9 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
