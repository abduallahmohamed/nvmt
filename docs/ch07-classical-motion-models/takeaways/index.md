# 7.5 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 7, Classical Motion Models. Printed pages 276 to 278.  
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/takeaways/>

This chapter changed what drives the state forward. An inertial sensor can propagate the state, as it did in chapter 6, or it can be read as evidence that some other model turns into motion, and choosing the second forces you to name the model that runs the prediction step in its place. Every tracker in this book already had such a model; naming it is what makes it improvable. The classical catalogue is short enough to know by heart: constant velocity, the Gauss-Markov acceleration family whose correlation time is the single dial between constant acceleration and constant velocity, the coordinated turn with its quiet singularity on straight lines, and the platform models that encode what a car, a differential-drive robot, a quadrotor, or a walking person can physically do. Read each model’s process noise as its confession of what it left out, because $\boldsymbol{Q}$ is covering the model’s error and not just the sensor’s. Measured over the same windows and fed the same state a deployed filter would actually supply, those models bunch within five centimetres of one another on real walking, and the clean hierarchy a truth-fed version of the same experiment produced came from what each model was handed rather than from the models themselves: decide what every baseline is allowed to see before you read a comparison table. Selection follows from that. Start at constant velocity, escalate only when the innovation sequence turns correlated rather than merely large, prefer a genuine platform constraint over a higher-order generic model because a constraint subtracts error while extra states add capacity the same measurements have to pay for, and before adding a state, name the motion that will make it observable. When no single model can cover the sequence, hard switching and the interacting multiple model filter are the two mechanisms, and both carry the cost that model comparisons rarely charge, which is the mode estimate itself. The cheapest robustness in the chapter is not a model at all: it is the wheel speed, steering angle, or rotor command the platform already publishes about itself. On the road data behind this chapter the wheel speed’s advantage over a coasting inertial stream grows with the coast, from almost nothing at five seconds to nearly a factor of three at thirty with the inertial heading and 1.6 with the steering angle, but the reason to reach for it is sturdier than one segment of one car: it is a velocity that does not inherit the filter’s own errors, and that is worth most exactly when the state handed to it is bad, where it is worth roughly a factor of five. Take it subject to three questions (is it available and honestly timestamped, is its error independent of the inertial error, and is it a measurement or merely a command), with the non-holonomic constraint the cheapest of all because it needs no sensor, useful in long gaps and in need of care on hills. The ceiling is the obvious one: a hand-written model can only encode what somebody was able to write down, and no motion model of any kind anchors a track, it only decides how slowly the estimate walks away while nothing is correcting it. Fitting the parts of real motion nobody wrote down is where chapter 8 takes over. That chapter also carries the worked example these two share: section 8.8 runs a constant-velocity model from this catalogue and a learned one through the same masked satellite outage on the same real record, which is where the models above are finally scored end to end rather than one window at a time. The deliverable is the swappable motion module in the book’s package: every model here behind one interface, so the tracker of chapter 6 can be re-run with any of them and every comparison in these two chapters is reproducible rather than anecdotal.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 7.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/takeaways/

```bibtex
@incollection{mohamed2026nvmt-7-5-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {276--278},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/takeaways/}
}
```

## For AI agents

- What this is: Section 7.5 of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
