# 4.9 Compute and Memory Budget

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed page 173.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/compute-and-memory-budget/>

> **Key Idea**
>
> Cost rises with accuracy: the simplest filters fit the smallest chips, the window methods need real processors. Pick the lightest method that meets the accuracy the application needs.

Accuracy is one axis of the choice; cost is the other, and on the wearable and embedded targets this book cares about, cost usually decides. The methods sort cleanly, and the sort is the inverse of the accuracy ranking, which is the whole point. The complementary and gradient-descent filters carry a fixed tiny state, a quaternion (plus a bias for the complementary filter), update it in a bounded handful of operations per sample, and run on the smallest microcontroller. The EKF adds a covariance matrix and the matrix multiplications of its predict and update, still comfortably on-device but no longer free. The sliding-window smoother stores a window of samples and solves an optimization over it, the heaviest of the recursive family, wanting a capable processor or a tolerance for latency. The preintegration filter runs its optimizer at keyframe rate while covering every high-rate sample, trading a fixed per-keyframe cost for the coverage.

**Table 4.3.** Where each attitude filter sits on the accuracy-versus-cost trade, the cost companion to the accuracy table table 4.1. Qualitative characteristics; the measured accuracy is in table 4.1, not repeated here. “State” is what the filter carries between samples; “needs mag?” marks whether heading requires the magnetometer (all can run 6DOF for tilt only).

| Method | Compute | Memory | State | Needs mag? |
| --- | --- | --- | --- | --- |
| Complementary (Mahony) | Very low, per sample | Fixed, tiny | Quaternion $+$ bias | For heading |
| Gradient descent (Madgwick) | Very low, per sample | Fixed, tiny | Quaternion | For heading |
| Extended Kalman filter | Low–medium, matrices | Fixed, $+$ covariance | Quaternion $+$ bias $+$ $\boldsymbol{P}$ | For heading |
| Sliding-window smoother | High, windowed solve | Window of samples | Trajectory over window | For heading |
| Preintegration filter | Keyframe-rate solve | Keyframes $+$ factors | Keyframe states $+$ factors | For heading |

This is the book’s recurring theme in its attitude instance: the heavier method is not automatically the right one (section 2.2.9). A complementary filter that fits the microcontroller and runs every sample beats an EKF that has to drop to half rate to fit, because the rate and the reliability matter more than the last degree. Choose the lightest method that meets the accuracy the application actually needs, read off table 4.1, not the most accurate one the literature offers.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Compute and Memory Budget", Section 4.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/compute-and-memory-budget/

```bibtex
@incollection{mohamed2026nvmt-4-9-compute-and-memory-budget,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Compute and Memory Budget}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {173},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/compute-and-memory-budget/}
}
```

## For AI agents

- What this is: Section 4.9 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/compute-and-memory-budget/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/compute-and-memory-budget/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
