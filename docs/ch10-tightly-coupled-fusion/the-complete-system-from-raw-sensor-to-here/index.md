# 10.10 The Complete System, from Raw Sensor to Here

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 438 to 440.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/>

> **Key Idea**
>
> Every block a production tracker needs now exists in the book. That does not mean you should build it all: an open-sky product, a wearable, a city vehicle, and an indoor walker each pick a different point in the plane.

Every chapter of this book has handed the next one something, and here you can see the whole chain at once. This section walks it quickly, without re-teaching anything, because the shape of the chain tells you which parts of it you actually need.

It starts with a sensor and where it sits. Chapter 1 established what an inertial measurement unit really reports and the frames that report is expressed in. It also showed how much of the final error is decided by placement before any algorithm runs. Chapter 2 estimated the sensor’s systematic errors, hard-iron and soft-iron and the bias terms, and turned a raw part into a characterized one. Chapter 3 dealt with what the environment does to the signal after all that: the taps, the vibration and the mechanical stress. It produced health flags alongside cleaned signals, so downstream stages know when not to trust the input. Those three chapters are the sensor pipeline, and everything after them assumes it.

Chapter 4 built the estimator itself, from the Wahba problem through the Kalman filter to the error-state form the rest of the book uses, and delivered orientation. Chapter 5 brought in the absolute reference. It covered what a satellite signal is, what a pseudorange means, how environments corrupt it, and a conditioning module for the observables. Chapter 6 put those together into a working outdoor tracker. It is loosely coupled, and it carries position, velocity, attitude and the inertial biases in one state. It insisted on honest metrics and consistency rather than a headline error. That tracker is the system most products actually need.

That tracker could not survive without satellites. Chapters 7 and 8 addressed this with a motion model that predicts displacement from inertial data alone. It came first from hand-written kinematics and then from a learned model, with its uncertainty calibrated and its failure modes measured. This chapter then folded the remaining pipeline into the filter. On one axis are the raw satellite observables. On the other are the calibration, the mounting geometry and the motion model’s own parameters. Figure 10.8 is that whole chain on one page.

![The complete system, chapter by chapter. The data path runs from a placed sensor through calibration and conditioning into the estimator, with the satellite chain entering alongside it. Every block carries the chapter that builds it.](../img/09_system.svg)

**Figure 10.8.** The complete system, chapter by chapter. The data path runs from a placed sensor through calibration and conditioning into the estimator, with the satellite chain entering alongside it. Every block carries the chapter that builds it. The outlined region is what this chapter folds into one state: the navigation states the tracker already carried, the receiver clock, and the calibration, mounting geometry, time offsets and motion-model parameters that used to arrive as finished numbers. The blocks outside that outline have not been eliminated; they are the parts a single filter does not absorb. You do not have to build all of it, as the paragraphs that follow explain. Source: `book/figures/09_system.py`.

**Which blocks you actually need.** You do not have to build the whole system. Use it to see which blocks your own setup can omit. A product that lives in open sky needs the sensor pipeline, an attitude filter, and chapter 6’s loosely-coupled tracker. It would spend its engineering budget better on a good multi-constellation antenna than on anything in this chapter. A low-power wearable needs the attitude filter on its own always-on island and a motion model that runs cheaply. It is a poor candidate for one large coupled state whatever its accuracy. A vehicle system working in a city is where this chapter earns its cost. It needs raw measurements if the receiver exposes them, per-satellite integrity, and the correlated-error handling that the city makes necessary. A pedestrian system indoors needs the motion model most of all and the satellite half barely at all.

None of those is a reduced version of some ideal. Each is a different point in the plane of section 10.1, chosen deliberately.

**And what is still missing.** The next operational step is attaching observations to the times they describe when delivery is delayed. Chapter 11 develops that across replay, historical states and smoothing windows.

Beyond timing, nothing in this book builds a map. An estimator can also carry landmarks, recognize a place it has been before, and close the loop back onto its own past trajectory. That is a larger problem than this one, with data association at its centre, and it is a field in its own right rather than an extension of this chapter. Section 10.7 went as far as this book goes in that direction: it keeps and revises past states, and it stops at the point where the map begins.

Cold start has been treated as already solved here. Starting from genuinely nothing, with no position, no attitude, and no almanac, is its own problem and the subject of chapter 12. And nothing in this book has yet addressed what happens after deployment, when the system meets users and environments nobody tested. Measuring and monitoring a system once real people are carrying it is chapter 13. The self-improving systems built on top of that measurement are the last part of the book. The system is complete as a tracker. It is not yet a product.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Complete System, from Raw Sensor to Here", Section 10.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/

```bibtex
@incollection{mohamed2026nvmt-10-10-the-complete-system-from-raw-sensor-to-here,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Complete System, from Raw Sensor to Here}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {438--440},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/}
}
```

## For AI agents

- What this is: Section 10.10 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
