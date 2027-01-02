# Chapter 9. Motion Prediction: Asking What Happens Next

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Online PDF pages 350 to 392.
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/>

How to forecast where something will be, how to score a forecast, and when one is safe to feed back into a tracker. Surveys classical, graph, multimodal and language-based predictors, and measures what a forecast adds to a complete tracker during GPS outages.

[PDF, 43 chapter pages + supplement](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch09-motion-prediction.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · Across 1,171 matched launches on external phone recordings, median recording P90 at five seconds was 17.09 m for constant velocity and 17.14 m for learned prediction. These distances include the initial position error. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. On six walks the median per-walk P90 error during 60-second GPS gaps was 18.55 m holding speed and turning with the gyro, against 23.83 m with learned motion. These figures measure the whole gap. An endpoint error measures only the final instant. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

A tracker walks into a station concourse and the satellite fixes stop. Nothing else about the system changes. The inertial samples keep arriving and the filter keeps propagating eq. (6.3) forward. The uncertainty it reports starts to grow, because the covariance recursion of section 6.2 has nothing arriving to shrink it. Meanwhile three consumers above the filter want to know where the platform will be a second from now: the display, the gate and the power manager. Each has its own deadline. Every estimator this book has built so far answers a question about the past. None has been asked about a time that has not happened.

Five words carry most of this chapter. The *horizon* is how far ahead a forecast reaches, in seconds. The *gate* is the filter’s test that accepts or rejects an incoming measurement, according to how far it lies from what the filter expected. To *coast* is to run the filter on inertial data alone while the fixes are missing. An *arm* is one of the methods compared in an experiment. The *course* is the direction of travel over the ground.

The chapter’s claim is this. A predictor is not a better tracker. It is a *prior* that a tracker can consume: a statement about the state, with an uncertainty attached. It is worth its cost only when that uncertainty is honest enough for the filter to decide how much of it to believe (section 9.5). The opposite case matters just as much. A forecast that is confidently wrong is worse than none, because it passes the gate for the same reason a good measurement does.

Two results show what to expect. The first scores forecasts alone, on this book’s pedestrian recordings, from the state a deployed tracker actually holds. A two-line constant-velocity roll-out, which simply carries the present velocity forward, has the lower median error than a trained network at every horizon except the shortest (section 9.3.9). The second fuses the network’s forecast into the complete tracker of chapter 8 through a satellite outage, at the weight an honest fusion rule allows. The forecast adds almost nothing, because it offers the filter evidence the filter already holds (section 9.8).

What would add something is information from outside the device, such as a route, and this chapter can only bound that. So the question is whether what a predictor offers is new, and whether its uncertainty is honest enough to fuse. Accuracy alone does not settle it.

The chapter goes in this order: what a forecast is, which kinds exist and what each one needs, what happened on this book’s recordings, how to let a forecast into the filter safely, and what it added to the complete tracker.

## Sections

- [9.1 Three Things Called Prediction, and Why You Want the Third](three-things-called-prediction/index.md), p. 351
- [9.2 What a Predictor Owes: Horizon, Form, and Score](what-a-predictor-owes/index.md), p. 353
- [9.3 How the Field Predicts Motion](how-the-field-predicts-motion/index.md), p. 358
- [9.4 What the Device Can Feed, and What It Can Afford](what-the-device-can-feed-and-what-it-can-afford/index.md), p. 373
- [9.5 Prediction as a Prior Inside the Filter](prediction-as-a-prior-inside-the-filter/index.md), p. 376
- [9.6 When Prediction Is Useless, and When It Is Harmful](when-prediction-is-useless-and-when-it-is-harmful/index.md), p. 380
- [9.7 Shared Intent: What Connectivity Buys](shared-intent/index.md), p. 382
- [9.8 Case Study: What the Predictor Adds to the Complete Tracker](case-study/index.md), p. 384
- [9.9 Takeaways](takeaways/index.md), p. 391

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Motion Prediction: Asking What Happens Next", Chapter 9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/

```bibtex
@incollection{mohamed2026nvmt-motion-prediction,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Motion Prediction: Asking What Happens Next}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {350--392},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/}
}
```

## For AI agents

- What this is: The opening page of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
