# 6.1 From Attitude to a Moving Track

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed page 211.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-attitude-to-a-moving-track/>

> **Key Idea**
>
> Inertial sensors are fast and self-contained but drift without bound; a satellite fix is slow and noisy but does not drift. A filter that leans on the first between fixes and on the second to stop the drift gets a smooth, anchored track.

The attitude filter of chapter 4 tracked a rotation: three degrees of freedom, bounded, with an absolute reference (gravity, and the field) always in view. Position tracking is a harder problem in three specific ways. Position is unbounded, so there is no equivalent of gravity that pins it. The only absolute reference, the satellite fix, is intermittent and noisy rather than continuous. And the quantity the inertial sensors give you is two integrations away from position, not one, so their error grows as time squared rather than linearly. An attitude filter that coasts through a few seconds of magnetic disturbance loses a degree or two. A position filter that coasts through a few seconds of satellite outage can lose tens of meters.

What makes the fusion work is that the two sensors fail in opposite ways. The inertial stream is fast, self-contained, and available everywhere, but it drifts without bound. The satellite fix is slow and noisy and disappears in the wrong places, but it does not drift: its error today is the same as its error tomorrow. Put differently, the inertial sensors are excellent over short horizons and hopeless over long ones, and the satellite receiver is the reverse. A filter that leans on the inertial sensors between fixes and on the fix to arrest the inertial drift gets the best of both, a track that is smooth and high-rate like the inertial stream and anchored and drift-free like the satellite.

> **Definition: Loosely coupled versus tightly coupled**
>
> A GNSS/INS fusion is *loosely coupled* when it fuses the receiver’s computed position and velocity *solution*, a black-box measurement of where the antenna is. It is *tightly coupled* when it fuses the raw satellite observables, the pseudoranges and Doppler measurements, before the receiver solves for position. This chapter builds the simpler loose form; its price is that a computed fix needs at least four satellites, so with two or three in view a loose filter gets nothing while a tight one uses what it sees [78, 110].

The tightly-coupled evolution is the subject of chapter 10; here the architecture stays loose. The loosely-coupled architecture has three parts, and the rest of the chapter is those three parts in detail. A *prediction* step runs at the inertial rate, propagating the position, velocity, and attitude forward on the inertial measurements and growing the uncertainty. A *correction* step fires whenever a satellite fix arrives, pulling the predicted position back toward the measured one and shrinking the uncertainty. And between them sits the extended Kalman filter of chapter 4, extended with position and velocity states, doing the optimal, uncertainty-weighted blend. Figure 6.1 is those three parts as one diagram, and it is worth a look now, because every later section of this chapter is an expansion of one of its blocks. The inputs are the conditioned signals the two sensor chapters produce: this chapter consumes them, it does not re-derive the conditioning.

![Block diagram of the loosely-coupled tracker: the conditioned inertial stream drives a high-rate prediction step, the sparse satellite fix drives a correction step, and an extended Kalman filter between them produces a single position and velocity track](../img/06_architecture.svg)

**Figure 6.1.** The loosely-coupled tracker. The conditioned inertial signal (chapter 3) drives a high-rate prediction; the conditioned satellite fix (chapter 5) drives a sparse correction; the extended Kalman filter of chapter 4, extended with position and velocity, blends them. A tightly-coupled filter (inset) would instead fuse the raw satellite observables directly, the evolution taken up in chapter 10. Source: `book/figures/06_architecture.py`.

## References

[78] Gianluca Falco, Marco Pini, and Gianluca Marucco. Loose and tight GNSS/INS integrations: Comparison of performance assessed in real urban scenarios. *Sensors*, 17(2):255, 2017. doi: [10.3390/s17020255](https://doi.org/10.3390/s17020255).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "From Attitude to a Moving Track", Section 6.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-attitude-to-a-moving-track/

```bibtex
@incollection{mohamed2026nvmt-6-1-from-attitude-to-a-moving-track,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{From Attitude to a Moving Track}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {211},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-attitude-to-a-moving-track/}
}
```

## For AI agents

- What this is: Section 6.1 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-attitude-to-a-moving-track/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-attitude-to-a-moving-track/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
