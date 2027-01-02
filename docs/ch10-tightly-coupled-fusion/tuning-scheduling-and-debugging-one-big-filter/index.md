# 10.6 Tuning, Scheduling, and Debugging One Big Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 420 to 423.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/>

> **Key Idea**
>
> One filter cannot be tuned one block at a time. Bring it up in stages, correct each block only when its evidence arrives, and log per-block innovations so a fault can be found. Tuning cost and deployment separability are the good reasons to stay loose.

A modular pipeline is tuned one component at a time. The calibration stage is validated against its own reference before anything downstream trusts it. The attitude filter is checked against its own truth. Only then does the tracker use either. The whole book has followed this discipline, and it has a practical payoff: when a number comes out wrong, there is a small number of places it can have come from.

A single coupled state cannot be decomposed that way. Every process-noise parameter interacts with every other through the covariance. So an under-sized $\boldsymbol{Q}$ on one block does not show up as an error in that block. It shows up as a bias somewhere else entirely, wherever the correlation happens to route it. Tuning is genuinely harder, and it gets harder faster than the state grows, because you are tuning not a list of parameters but their interactions. Two things are true at once. A fully-augmented filter is harder to tune than the modular system it replaces, and once it is tuned it is better than that system. Anyone selling you only the second half has not shipped one.

## 10.6.1 Bring it up in stages, not at the end

The method that works is to avoid facing the whole problem at once. Bring the filter up in the order the book itself was written. Start with the inertial core of eq. (6.1), with every augmented state frozen at its nominal value and zero variance. Tune it until the consistency statistics of section 6.6 sit inside their band. Then release the clock states of section 10.2 and re-check. Then release one augmented calibration block, and re-check. Release one block at a time, and only when the consistency statistics are inside their band.

This works for the same reason the modular pipeline was easy in the first place. A frozen state with zero variance cannot absorb a correction. So at every stage the filter you are tuning is only as large as the states you have released, and a fault has only that many places to hide. Release everything at once, and the first consistency failure tells you only that something in thirty states is wrong, which does not help you.

> **Practice note**
>
> Bring a coupled filter up one block at a time, with the consistency metric inside its band at every stage. A filter tuned only at the end is a filter nobody can debug later, including you. Keep the staged configurations in version control: they are your bisection points, the known-good configurations to search between, for the rest of the system’s life.

## 10.6.2 One filter does not mean one update rate

The blocks of a large state live on genuinely different timescales. Treating them as though they did not is wasteful and, in one specific way, harmful. Attitude and velocity move at inertial rate. The inertial biases wander over minutes. Mounting geometry does not change at all between services. The receiver clock bias is the fastest-moving augmented state in the filter, and it can step discontinuously when the receiver steers its own oscillator. The clock drift beneath it is slow and smooth. A motion model’s scale is a per-deployment constant. Table 10.2 collects the blocks against their timescale and, more usefully, against the evidence that observes each one.

**Table 10.2.** The state blocks of a fully-augmented tightly-coupled filter, against the timescale on which each actually changes and the evidence that makes each observable. The last column is the scheduling specification: correct a block when the evidence that observes it has arrived, and not otherwise. No rates are given in hertz, because they are properties of the platform and the receiver rather than of the architecture. The ordering, however, holds everywhere. A block whose observing evidence is absent on your platform does not belong in your state at all (section 10.5).

| State block | Changes over | Observed by | Scheduling |
| --- | --- | --- | --- |
| Position, velocity, attitude | the inertial interval | every measurement the filter receives | propagate and correct every step |
| Gyroscope and accelerometer bias | minutes, as a random walk | sustained motion that separates bias from the signal it corrupts (section 6.2.1) | correct every step; expect slow convergence |
| Receiver clock bias | the fix interval, and steps when the receiver steers its clock | pseudorange, directly | correct on every epoch that carries a pseudorange |
| Receiver clock drift | minutes, smoothly | Doppler, and the clock bias over several epochs | correct on Doppler; propagate otherwise |
| Inertial-to-antenna lever arm | not at all between services | changing angular velocity, per eq. (10.5) | release only on a platform that rotates; freeze otherwise |
| Inertial-to-GNSS time offset | slowly, with temperature and load | motion dynamic enough that a timing error shows as a position error | correct opportunistically; freeze when the platform is benign |
| Magnetometer calibration | minutes to hours, with the environment | rotation through varied attitudes (section 2.3.3) | correct when the rotation ladder is satisfied |
| Motion-model scale | once per deployment | absolute position evidence while moving, per eq. (10.6) | correct with usable displacement evidence; suppress process-noise growth when unsupported |

Section 4.8 covered the multi-rate problem on the sensor side. There, measurements from different sensors supply observations at different epochs, and the filter corrects each at its measurement epoch. Arrival time and delayed insertion are developed in sections 11.1 and 11.4. What is new here is the same idea applied to the *state*. Not every block needs correcting on every update, and some blocks should not be corrected at all under some conditions. Figure 10.7 puts one second of that schedule on a timeline.

![One filter does not mean one update rate. Over a single second, the blocks of one large state are corrected on entirely different schedules. The navigation states are corrected on every step.](../img/09_schedule.svg)

**Figure 10.7.** One filter does not mean one update rate. Over a single second, the blocks of one large state are corrected on entirely different schedules. The navigation states are corrected on every step. The clock states are corrected whenever the measurement that observes them arrives. The calibration and mounting blocks are corrected rarely or not at all, depending on whether the platform is doing anything that makes them observable. The schedule is the last column of table 10.2 drawn in time. No rates are marked, because they belong to the platform and the receiver rather than to the architecture; what transfers is the ordering. Source: `book/figures/09_schedule.py`.

Two common beliefs about this are wrong. First, skipping a block’s correction does not simply save its share of the arithmetic. The expensive part of a large filter is the covariance propagation, which is cubic in the state dimension and does not go away when you decline to update a state. Second, you may not skip a state’s update by zeroing its rows in the gain and leaving everything else alone. The filter then received information it did not credit to the state, and it will report a covariance smaller than its actual error.

The correct way is Schmidt’s consider formulation. The state’s uncertainty contributes to the innovation covariance and is therefore accounted for, while the state itself is never corrected. The useful modern generalization sits between the two extremes. Apply a *fraction* of the update to a block, and choose the fraction by how well the block is observed. That recovers a full update at one end and the consider filter at the other [42]. This is a different control from the process-noise suppression in section 10.5.2. One changes how a measurement corrects the state; the other changes how much uncertainty propagation adds. A partial update permits a controlled mean correction. Neither policy guarantees that the realized correction moves toward truth.

> **Warning: Freezing a state is not the same as ignoring it**
>
> Skipping a poorly-observed state’s part of the correction looks harmless. But the update used the measurement as though every state could absorb it, so the covariance ends smaller than the true error. That is the quiet over-confidence section 6.6 catches. Freeze a state properly: zero variance, or a consider state whose uncertainty still inflates the innovation covariance. The consistency statistic tells you which one you built.

## 10.6.3 Building in the ability to debug it

The warning at the end of section 10.5 was that a fault in a coupled state can surface anywhere. Nothing removes that property. So add enough logging that a fault can be located in spite of it, and add it before the fault happens.

Three logs are worth their storage. The first is a per-block innovation monitor: the normalized innovation of each measurement type, kept separately rather than pooled. It localizes a fault to the measurement that sees it. A pseudorange channel drifting out of band while the motion-model channel stays in band is a different bug from both channels drifting together. The second is a per-block covariance trace. It shows which states are actually converging, and it is the fastest way to catch a state that has quietly stopped being observable and started growing. The third is the norms of the gain’s rows, which show where each correction is being routed. That is how you catch the scale state of eq. (10.6) absorbing an error that belongs to the accelerometer bias.

With those in place you can bisect even one large filter. Freeze every block but one and see whether the fault survives; the staged bring-up configurations are already the bisection points. This is slower than debugging a modular pipeline, and not by a small factor. That cost is real and permanent, and it is one of the two good reasons to stay loose that section 10.1 named. The other is deployment separability, which no amount of instrumentation recovers, because one large filter runs where its heaviest block runs. Choose the architecture your platform and your team can keep tuned, not the one that reads best in a paper.

## References

[42] Kevin M. Brink. Partial-update Schmidt–Kalman filter. *Journal of Guidance, Control, and Dynamics*, 40(9):2214–2228, 2017. doi: [10.2514/1.G002808](https://doi.org/10.2514/1.G002808). See also the published correction, doi:10.2514/1.G002808.c1, J. Guid. Control Dyn. 43(11):2191, 2020.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Tuning, Scheduling, and Debugging One Big Filter", Section 10.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/

```bibtex
@incollection{mohamed2026nvmt-10-6-tuning-scheduling-and-debugging-one-big-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Tuning, Scheduling, and Debugging One Big Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {420--423},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/}
}
```

## For AI agents

- What this is: Section 10.6 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
