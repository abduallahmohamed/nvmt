# 8.9 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 346 to 349.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/takeaways/>

This chapter fit a motion model to data and then spent most of its length measuring what that model is worth. A learned motion model maps a window of conditioned inertial samples to a displacement and an uncertainty. The decisions that move the result are not architectural. The frame the window is expressed in, its length, its sample rate, and the scaling of its inputs matter more than the choice between a convolutional stack, a recurrent model, and a small network on hand-built features. What limits that choice in practice is the device, its processor, its runtime, and its budget, together with the list of motions the product has to support.

Real motion sits close to constant velocity most of the time, which is why the headline numbers in this literature are so easy to reach. An aggregate error number on motion data is dominated by the part of the problem nobody needed help with. Any value of a fitted model would lie in the long tail: starts and stops, turns, stairs, the pocket-to-hand transition, and the platform-specific quirks nobody thought to write down. Define that tail computably, as the upper quantiles of the error a linear extrapolation makes on each window, and not by examples.

On the device, energy per inference and the peak activation working set decide whether a model ships, not the parameter count. A convolutional stack is the case to watch, because its weights are small while its scratch buffer is not.

Model the output as a Gaussian unless several peaks are genuinely needed. A filter takes a mean and a covariance, and anything richer has to be collapsed into those before it can be fused. Then do not trust that covariance yet. A network’s reported variance is a fitted quantity like any other, and it is typically over-confident. Its errors are also correlated across successive windows, so a filter that assumes independence silently double-counts them. Acceptance therefore requires filter-level accuracy and uncertainty checks with their assumptions stated, not merely a scalar returning to a nominal band.

The assessment battery is this chapter’s main result, and it produces a report, not a number. The report covers drift while standing still, separated into hallucinated path length and net departure. It covers scale error, as a ratio with its spread and without a confidence interval the data cannot support. It covers speed pockets named by their bin edges, behaviour under degraded input, and window length. Underneath all of it is one scoring call in which every model sees exactly the state a deployed tracker would have handed it.

That last rule matters more than it may seem. Four striking readings are available on this corpus: a clean hierarchy across the classical catalogue, a learned model’s win in the tail, a reversal between subjects, and a case for shipping an over-confident covariance. In these two chapters each of the four is a statement about what one arm was allowed to see.

Integration is then straightforward. The model’s increment enters the filter of chapter 6 as a gated measurement. A cloned state lets the increment be fused against the window it actually covers and not against a single instant. A fallback ladder names in advance what drives the state as each input degrades, down to constant velocity and then to holding position with an honestly growing covariance. The code in this chapter treats the frame supplied with each increment as fixed; implementing an uncertain anchor requires the matching frame function and Jacobian.

In the four-placement outage study, constant velocity has the lower median across placements under every heading source tried. The learned model wins one placement under each, and coasting wins another. How far either increment pulls the track back depends on where the heading comes from, and the run framed by the reference course is a bound on that, never the result. A variance scale fitted on the walker who trained the model corrected only a small part of the over-confidence the held-out walker showed. So calibration has to be measured on data that resembles the deployment, and checked again inside the whole tracker, where it failed even on the walk it was fitted on (section 9.8). The separate perfect-increment sweep improves at every tested covariance. Because its increments are exact while the filter assumes noise, it gives no chi-square verdict on calibration.

The limit is the one section 6.10 predicted. A better motion model buys time, not position. It slows the drift while nothing is correcting the track, it does not anchor the track, and it inherits every bias in the distribution it was fit on. On this corpus the well-tuned classical baseline holds. That is not a failure of the approach; it is what section 8.2 said to expect.

The next step is to fold these states, including the scale this chapter could only measure, into one filter alongside the raw satellite observables. That is chapter 10. The code for this chapter is the swappable `motion` module in the book’s package: the classical models of chapter 7, the learned model, the assessment battery, and the integrated tracker with its fallback ladder, behind one interface.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 8.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/takeaways/

```bibtex
@incollection{mohamed2026nvmt-8-9-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {346--349},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/takeaways/}
}
```

## For AI agents

- What this is: Section 8.9 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
