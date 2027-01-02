# Chapter 8. Learned Motion Models: From the Inertial Window to a Trusted Increment

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 279 to 349.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/>

How to learn a motion model from inertial data, give it an honest uncertainty, and use it inside a filter. Compares a small network with a well-tuned constant-velocity model on the same inputs, and covers calibration, window length and what happens when GPS is lost.

[PDF, 71 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch08-learned-motion-models.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

Chapter 7 wrote its motion models down by hand. Each model in that catalogue states one thing somebody knew about the platform: velocity persists, acceleration decays with a correlation time, a car does not slide sideways, a walker advances one step at a time. Those models are cheap to evaluate, easy to inspect, and, measured on the same footing, remarkably close to one another. None of them can encode the parts of real motion that nobody thought to write down. Examples are the way a particular gait loads a particular pocket, the signature of a stairwell, and the difference between a phone in a hand and the same phone swinging in a bag. That part is not noise and it is not small. A fitted model is made for exactly this: structure that is plain in the data and missing from every equation.

So this chapter fits one. A learned motion model takes a short window of conditioned inertial samples and reports how far the platform moved over that window, with an uncertainty attached. The tracker of chapter 6 then uses the answer as it uses any other measurement.

Building one properly is most of the work, and most of that work is not the architecture. It is four other things. The first is the input design: which frame the window is expressed in, how long it is, and how fast it is sampled. The second is the output form: deterministic, Gaussian, or a mixture, and which of those a filter can actually use. The third is the energy and memory budget, which decides whether the model ships at all. The fourth, and the most important, is the uncertainty. A network’s reported variance is not an uncertainty until somebody has calibrated it and then checked the integrated track’s accuracy and uncertainty under the stated model assumptions.

Then the chapter measures the model, and that measurement is its main result. It is not one error number but a battery, a fixed set of tests. They cover drift while standing still, scale error as a ratio, error per speed range, behaviour when the input degrades, the effect of window length, and the split rules that keep a held-out subject unseen. Every comparison here comes out of a single scoring call, with both models fed the same state a deployed tracker would give them. The most common way this literature flatters a model is to hand it something the deployed system would never have.

Here is the result on this book’s corpus. Fed fairly and framed identically, a well-tuned constant-velocity model beats this learned model overall on both folds of the data. (A fold is one way of dividing the subjects into training and held-out sets.) It also wins in every adequately populated speed pocket, a range of speeds scored on its own, on both folds. On the fold this chapter uses to split off the long tail, the rare and difficult motions, constant velocity leads in the bulk and in the tail, under both of the two ways of drawing that split. Folds and tail cuts are separate axes, so read each verdict for the one it names.

The second result is at the filter level: a masked sixty-second satellite outage, on one held-out route and one fold. There the two models are close in median error. Constant velocity is lower, and which of the two wins changes with the placement of the outage. With a heading the device itself can supply, both reduce the median error of coasting, which means integrating the inertial data with no fix, by roughly four to five times.

That is not a disappointing result. It is what section 8.2 argues you should expect. Real motion sits close to constant velocity most of the time. Half an hour of handheld walking by two people contains almost nothing else, and a model fit on part of that should not be expected to beat the two-line equation that already describes the bulk. Whatever a learned model is worth could lie in the long tail, and the long tail is precisely what a small commercially-licensable corpus does not contain.

Two things follow, and they frame the rest of the chapter. First, the published results that do show large gains come from corpora with the diversity this one lacks: many subjects, carry modes, and speeds. They are cited here as evidence of what the approach reaches when the data is there, not as numbers this book reproduces.

Second, the local evidence concerns behavior across selected outage placements, and it includes both improvements and a failure. When the fixes stop, a process model is the only thing between a track and a free-running integrator. The coasting filter’s error over an identical outage changes by nearly a factor of eighteen across four placements of that same gap on one route. The method is the same in all four runs; only the gap’s place on the route differs. Either increment model narrows that spread to a factor of about three or less, whichever heading it is given. Even so, coasting wins at one of the placements.

Two further findings go with that one. How good the result is depends on where the heading comes from, so the case study prints it under three sources and labels the one that uses truth as a bound. And a calibration factor fitted on one walker did not carry over to the next. Choosing a model therefore includes checking its failures, calibrating its uncertainty on data that resembles the deployment, and defining the order of fallbacks to use when its own input disappears.

## Sections

- [8.1 Learned Motion Models with the Inertial Stream as Input](learned-motion-models-with-the-inertial-stream-as-input/index.md), p. 281
- [8.2 The Manifold Is Simple; the Long Tail Is Not](the-manifold-is-simple-the-long-tail-is-not/index.md), p. 292
- [8.3 Running It on the Device](running-it-on-the-device/index.md), p. 298
- [8.4 What the Model Outputs: Deterministic, Gaussian, Mixture, Generative](what-the-model-outputs/index.md), p. 301
- [8.5 Trusting the Uncertainty](trusting-the-uncertainty/index.md), p. 304
- [8.6 Assessing a Motion Model Honestly](assessing-a-motion-model-honestly/index.md), p. 314
- [8.7 Putting the Learned Model in the Filter](putting-the-learned-model-in-the-filter/index.md), p. 330
- [8.8 Case Study: Tracking Through a Satellite Dropout](case-study/index.md), p. 341
- [8.9 Takeaways](takeaways/index.md), p. 346

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Learned Motion Models: From the Inertial Window to a Trusted Increment", Chapter 8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/

```bibtex
@incollection{mohamed2026nvmt-learned-motion-models,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Learned Motion Models: From the Inertial Window to a Trusted Increment}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {279--349},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/}
}
```

## For AI agents

- What this is: The opening page of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
