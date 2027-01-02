# 10.1 The Coupling Plane: Two Questions, Three Landmarks

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 394 to 397.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-coupling-plane/>

> **Key Idea**
>
> Tightly coupled hides two separate choices: how much one filter estimates, and where the satellite data enters it. The three named designs are points in that plane, not rungs of a ladder. Each suits its own setup, and none wins everywhere.

The first question is how much of the system one filter estimates. This chapter leads with it because it is the one most often skipped.

Picture the answer as a ladder with three rungs. On the lowest rung, the navigation state itself is split across separate estimators: attitude solved in one place, position in another, and calibration somewhere upstream. Each hands the next a number without its uncertainty, as though the number were exact. On the middle rung, one filter estimates the whole inertial navigation state jointly: position, velocity, attitude, and both inertial biases, in a single state with a single covariance. The calibration and the motion model still sit outside it. On the highest rung, the filter also carries the parameters of its own measurement chain: the sensor calibration, the mounting geometry, the inter-sensor time offsets, the receiver clock, and the motion model’s own parameters. To place any system on this axis, ask how far up its own pipeline the one filter reaches.

It is easy to misjudge where this book already stands. Chapter 6 did not leave you on the lowest rung. Its tracker has estimated position, velocity, attitude, and the inertial biases jointly since section 6.2, in a single error-state filter (eq. (6.1)). Its attitude filter is not a separate subsystem feeding a position filter. The book has been on the middle rung for three chapters. The stages that remain separate are *upstream*: the calibration of chapter 2, the conditioning of chapter 3, and the motion model of chapters 7 and 8. All of them still sit outside the filter and hand it numbers without uncertainties. Folding them in is the step this chapter offers.

Common usage mixes this question up with the next one. When practitioners say a system is tightly coupled, they usually mean that it uses raw satellite measurements, which is the second question entirely. Others mean that everything lives in one state, which is this one. Both usages are current, and they are not the same claim, so this chapter keeps them apart on purpose.

**Three archetypes, and they are points in a plane.** With both questions on the table, the architectures worth naming can be placed rather than ranked. The *tight measurement-level* archetype sits far along the interface axis. Raw pseudoranges and Doppler measurements feed the filter, and sections 10.2 to 10.4 construct it. The *unified full-state self-calibrating* archetype sits far along the state-scope axis. The upstream pipeline is folded into the filter, and section 10.5 covers it. The *loose* archetype sits near the origin of both axes. It fuses a finished position into a filter that estimates only what it must. That is chapter 6’s system, and it remains a legitimate destination, not just a starting point.

Because the two axes are independent, those three do not lie on a line, and they cannot be put in order. A loosely-coupled fully-augmented filter and a tightly-coupled minimal one are both ordinary, shippable designs, and neither is a partial version of the other. That is why fig. 10.1 draws a plane and not a spectrum.

![Coupling is two decisions, not one. The vertical axis asks how far up its own pipeline a single filter reaches. The horizontal axis asks where the satellite data enters.](../img/09_spectrum.svg)

**Figure 10.1.** Coupling is two decisions, not one. The vertical axis asks how far up its own pipeline a single filter reaches. The horizontal axis asks where the satellite data enters. The three architectures this chapter names are points in the resulting plane, not rungs of a ladder. A system can be loosely coupled and fully augmented, or tightly coupled and minimal, and neither is a partial version of the other. The tracker of chapter 6 already sits on the middle rung of the vertical axis. Deep coupling is marked as the edge of the map: this book names it and builds nothing at it. Source: `book/figures/09_spectrum.py`.

> **Field Note: Separable subsystems can be deployed separately**
>
> The case for staying low on the state-scope axis is about where code runs, not simplicity. A modest attitude filter can run on a low-power, always-on part of the chip while the application processor sleeps, and still feed other features. One large filter runs where its heaviest block runs, at the rate its fastest block demands. Separate teams can also own, version, and replace separate subsystems.

**The verdict on this axis.** Add a state only when two conditions hold together. First, the motion the platform actually performs must excite the parameter, meaning that it must make the parameter’s effect visible in the measurements. Otherwise the filter is estimating a number from nothing, and the estimate will drift somewhere plausible and wrong. Section 10.5 makes this precise. Second, the deployment must tolerate one large filter. That is a question about power budgets, compute islands, and team boundaries rather than about estimation.

There are exactly two good reasons to stay low on this axis, and the rest of the chapter keeps returning to them. The first is the cost of tuning and debugging. A coupled state cannot be tuned one component at a time, and a fault in it can surface anywhere; section 10.6 takes this up in full. The second is deployment separability: separate parts on separate compute islands and power budgets. No amount of estimator skill recovers that once the filter is one block. A team that chooses loose coupling for either reason has made an engineering decision, not a mistake.

That is also the position the chapter takes overall. There is no best architecture in this plane, only architectures matched to a receiver, an environment, a power budget, and a team. Separating the two questions lets you make two deliberate choices instead of one fashionable one.

The second question is where the satellite data enters at all. Unlike the first, it is often decided for you by hardware before you write a line of filter code.

Three points on that axis matter. At the first, the receiver solves for its own position and the filter fuses the answer. That is loose coupling. Chapter 6 built it, and section 6.1 already defined it against its alternative. At the second, the receiver hands over the per-satellite pseudoranges and Doppler measurements it formed on the way to that answer, and the filter does the combining itself. That is tight coupling on this axis, and the next three sections construct it. At the third, the fusion reaches inside the receiver to the signal-tracking loops themselves.

> **Definition: Deep, or ultra-tight, coupling**
>
> A *deeply coupled* system fuses at the correlator level, below the point where a pseudorange exists. The navigation solution is fed back to steer the receiver’s own signal-tracking loops. The channels then aid one another through the filter instead of each tracking its satellite independently. The inertial estimate absorbs the platform’s dynamics, so the loops can be made much narrower than a standalone receiver could afford [110].

Deeper is not simply better. Deep coupling buys robustness in weak signal, under jamming, and under high dynamics. It does not buy everyday accuracy in a city. The errors this chapter spends most of its pages on, multipath and non-line-of-sight reception, are not what deep coupling is for. It also requires a receiver you can open, which in practice means a software-defined or purpose-built one. This book names deep coupling and builds nothing at it.

**Where the interface axis is worth paying for.** The verdict depends on the environment, and there is real measurement behind it. One study drove the same antenna through three parts of one city. It compared a tightly-coupled filter built on a mass-market receiver against a commercial loosely-coupled unit and a standalone receiver [78]. Its open-sky zone is the most instructive of the three, because neither architecture simply wins there. Measured northward, the loosely-coupled unit was better centered, with less than half the mean error of the tight one. In that same component the tightly-coupled filter was far steadier, with roughly a quarter of the loose unit’s spread about its own average. One was closer on average; the other was more consistent. Which you would rather have is a question about your application, not about coupling.

Once the sky closes at all, the ambiguity goes away. Along a tree-lined avenue the tightly-coupled filter held close to twice the accuracy of the loose one. In the urban canyon it kept a similar factor, while the errors themselves grew several times larger. The standalone receiver is the one that falls apart there: its spread passed ten meters in the east component, where the tight filter stayed near two. So tight coupling is not a general accuracy upgrade. It is insurance against a degraded sky, and in a clear sky you pay for that insurance without using it.

The second half of the verdict is less well known. Once a system is tightly coupled in a hard environment, the quality of the inertial sensor largely stops being the limiting factor. A recent study of raw-measurement fusion on consumer handsets substituted an idealized inertial sensor into its urban-canyon runs. The result improved by under seven percent [176]. The limit had moved to the satellite measurements themselves. Remember this before specifying a more expensive inertial part to fix a city problem. Past a certain point the gains are in how the satellite data is weighted, gated, and modeled, which is the subject of section 10.4.

**And the axes really are independent.** If your receiver will not give you raw measurements, and most will not, the interface axis is closed to you. The rest of this chapter is not. A filter can still estimate the mounting geometry, the time offset, the sensor calibration, and the motion model’s own parameters inside the tracking state. All of that works perfectly well against a receiver that only ever hands you a finished position. A loosely-coupled, fully-augmented filter is a coherent and common design, and on a one-dimensional ladder it would have no place.

## References

[78] Gianluca Falco, Marco Pini, and Gianluca Marucco. Loose and tight GNSS/INS integrations: Comparison of performance assessed in real urban scenarios. *Sensors*, 17(2):255, 2017. doi: [10.3390/s17020255](https://doi.org/10.3390/s17020255).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[176] Dong-Kyeong Lee, Demoz Gebre-Egziabher, and Dennis M. Akos. Robust Android GNSS positioning using single-differenced tightly coupled GNSS/INS EKF. *NAVIGATION: Journal of the Institute of Navigation*, 73(1):navi.748, 2026. doi: [10.33012/navi.748](https://doi.org/10.33012/navi.748).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Coupling Plane: Two Questions, Three Landmarks", Section 10.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-coupling-plane/

```bibtex
@incollection{mohamed2026nvmt-10-1-the-coupling-plane,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Coupling Plane: Two Questions, Three Landmarks}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {394--397},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-coupling-plane/}
}
```

## For AI agents

- What this is: Section 10.1 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-coupling-plane/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-coupling-plane/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
