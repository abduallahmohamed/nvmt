# 0.4 How the Book Is Built

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 0, Introduction. Printed page 4.  
Web page: <https://abduallahmohamed.com/nvmt/ch00-introduction/how-the-book-is-built/>

> **Key Idea**
>
> Three parts: build a measurement you can trust, turn it into a system that copes with motion, delay, cold starts and deployment, then turn the tools on the book itself. Sensors come first because a wrong sensor model cannot be repaired downstream.

The book runs in three parts, and the order is the argument.

The first part builds the measurement. It starts at the inertial sensor and what it actually does as opposed to what its datasheet says (chapter 1), turns raw output into a signal you can trust while the device is in use rather than on a bench (chapter 2), works through what to do when the signal is corrupted rather than merely noisy (chapter 3), builds the attitude filter that every later filter in this book extends (chapter 4), takes the satellite signal apart (chapter 5), and ends with a working outdoor tracker and the metrics that tell you whether it is any good (chapter 6).

The second part turns that into a system. It asks what should drive the state forward between fixes and answers it with hand-written motion models (chapter 7), then shows how a learned model enters instead as a measurement, gated like any other, rather than as a replacement for the thing doing the driving (chapter 8); it asks those same models what the platform is about to do next, over a horizon no data covers, and how much of that answer a filter can use (chapter 9); it folds the upstream pipeline into the filter, so that the calibration and the motion model’s parameters become states rather than steps (chapter 10); it keeps measurements attached to the times they describe, even when they arrive late (chapter 11); it confronts the problem of where the whole thing starts from before it knows anything (chapter 12); and it deals with measuring a system that is already in other people’s hands, where truth is not available and the population is invisible (chapter 13).

The third part turns the tools on the book itself. It builds a specialized agent for this project and measures whether specialization is worth anything (chapter 14), then puts an actor on every stage of the improvement cycle, some of them agents and some of them a script or a person, and reports what that does and does not buy (chapter 15). Chapter 16 closes by arguing where the work is going.

The sensors-first order is the oldest decision in the book and the one most likely to surprise you. The reason is not that filters are unimportant, it is that a measurement model which does not describe the sensor you actually have cannot be repaired further down the chain, and this book demonstrates that rather than asserting it (chapter 1, chapter 12). Three things have to be right and they fail differently: the measurement model, the process model that drives the state between measurements, and the estimator that combines them. Only the last of the three is where the mathematics looks impressive. So the Kalman filter, when it arrives, arrives late and arrives needed.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How the Book Is Built", Section 0.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch00-introduction/how-the-book-is-built/

```bibtex
@incollection{mohamed2026nvmt-0-4-how-the-book-is-built,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How the Book Is Built}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {0},
  pages     = {4},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch00-introduction/how-the-book-is-built/}
}
```

## For AI agents

- What this is: Section 0.4 of Chapter 0, Introduction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch00-introduction/how-the-book-is-built/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch00-introduction/how-the-book-is-built/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
