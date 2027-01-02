# Chapter 7. Classical Motion Models: What Drives the State Between Fixes

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Online PDF pages 251 to 278.
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/>

Classical models of how people and vehicles move: constant velocity, constant acceleration, coordinated turn, the bicycle model, and switching between models. Shows on real data when each one helps and when it misleads the filter.

[PDF, 28 chapter pages + supplement](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch07-classical-motion-models.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · In 14 paired vehicle windows the median gap P90 fell from 986.53 m with a deliberately mismatched forward axis to 52.83 m after fitting the mounting rotation. The worst mounted window still reached 497.60 m. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. When a wheel or steering reading arrives late, its age should depend on the instant of arrival. In the bicycle test a 0.6-second delay reproduced the on-time endpoint after replay. A 3.4-second delay exceeded the three-second history at all three output rates. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

The tracker of chapter 6 used the inertial stream in exactly one way: to drive the state forward. Every accelerometer and gyroscope sample went into the process model and was integrated, first naively and then as the preintegrated increment of section 6.3, and the satellite fix arrived only to correct the result. That is one of two jobs an inertial sensor can hold. It can be the thing that propagates the state, or it can be read as a sensor whose output is evidence about how the platform is moving, evidence that some other model turns into motion. The distinction sounds academic while the fixes keep arriving. It stops being academic the moment they stop.

When the receiver goes dark under a bridge, in a tunnel, in a stairwell, or because the power budget duty-cycled it off, the process model is the only thing left holding the track together, and its quality alone decides how far the estimate walks away. Section 6.9 measured that walk. It also found that on foot the simplest model of all, holding the last speed and course, walks away far less than integrating the inertial stream, 16 meters against 145 after thirty seconds. And section 6.10 was blunt that better signal processing cannot fix it. This chapter and the one after it attack the same ceiling from the other side. They leave the loosely-coupled architecture exactly as chapter 6 built it and replace the weakest part of it, the assumption that double-integrated inertial data is the best available description of how a person, a car, or a drone actually moves.

This chapter is the hand-written half of that replacement, and it runs in four movements. First the reframe the whole subject rests on: the same inertial sensor can sit on either side of a filter, and choosing the far side forces you to name a motion model. Then the classical catalogue, from constant velocity through the jerk and turn families to the platform models that encode what a car, a two-wheeled robot, a quadrotor, or a walking person can physically do, each with its assumption, its transition, its costs, and the conditions under which it is the right choice. Then the selection problem, including what to do when no single model covers the sequence. And finally the inputs, a word that names whatever enters the prediction port, which from the catalogue on is mostly the platform’s own signals rather than the inertial stream: the commands and odometry it already publishes about itself, the cheapest robustness in the book. Section 7.1 pins that meaning down before the catalogue starts. Chapter 8 then takes the same problem to data.

Two measured results frame it, and neither is what a catalogue chapter usually promises. The first is that the catalogue is narrower than it looks. Fed the same information a deployed filter would actually hand them, the input-free kinematic models land within about five centimetres of one another on real pedestrian walking, and the clean hierarchy this book first measured between them turned out to be a statement about what each model was fed rather than about the models themselves. The second is that the gains are not where this chapter went looking for them. Reading the signals the platform already broadcasts about its own motion (a wheel speed on a vehicle bus, a steering angle, a rotor command) pulls away from a coasting inertial stream the longer the coast runs, from almost no advantage over a few seconds to nearly a factor of three over thirty for the wheel speed with the inertial heading (a factor of 1.6 when the heading comes from the steering angle), on the road data behind these pages. But that is the smaller half of what it is for. The larger half is insurance: a velocity that does not inherit the filter’s own errors, and that is worth most exactly when the state handed to the model is bad. Encoding something true about the platform, such as the fact that a car cannot slide sideways, is the other half of it, and it is cheaper still because it needs no sensor at all.

## Sections

- [7.1 The Inertial Sensor Wears Two Hats](the-inertial-sensor-wears-two-hats/index.md), p. 252
- [7.2 The Classical Motion Models](the-classical-motion-models/index.md), p. 256
- [7.3 Choosing, Blending, and Switching Between Models](choosing-blending-and-switching-between-models/index.md), p. 267
- [7.4 When the Inertial Stream Is Not Enough: Control Inputs](when-the-inertial-stream-is-not-enough/index.md), p. 271
- [7.5 Takeaways](takeaways/index.md), p. 276

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Classical Motion Models: What Drives the State Between Fixes", Chapter 7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/

```bibtex
@incollection{mohamed2026nvmt-classical-motion-models,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Classical Motion Models: What Drives the State Between Fixes}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {251--278},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/}
}
```

## For AI agents

- What this is: The opening page of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
