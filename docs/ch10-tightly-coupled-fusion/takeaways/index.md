# 10.12 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 446 to 449.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/takeaways/>

Coupling is two decisions and not one, and the single most useful thing in this chapter is keeping them apart. How much the one filter estimates is a question about state scope. The answers run from a tracker fed by an upstream pipeline, through the unified inertial navigation state this book has carried since chapter 6, to a fully-augmented filter. That filter also holds its own calibration, its mounting geometry, its time offsets, and its motion model’s parameters. Where the satellite data enters is a separate question entirely. Its answers run from a finished position solution, through raw pseudoranges and Doppler measurements, to the correlator level, which this book names and does not build. The three architectures worth knowing are points in the plane those questions span, not rungs on a ladder. Take a position on each decision, but do not name one best architecture. There are only points matched to a receiver, an environment, a power budget, and a team.

The mechanics are a smaller change than the architecture suggests. Fusing raw measurements means one scalar residual per satellite instead of one position per epoch. The state grows by the receiver’s clock bias and drift. The measurement rows are built from the line-of-sight geometry, with the clock carried in metres so those rows are unitless and the covariance is readable. The Kalman recursion does not change, and the inertial process model is the one chapter 6 already built. The clock’s own process noise is a constant-velocity model on time with one extra term for the oscillator’s phase noise.

That buys what the book has been promising since section 6.10. Below four satellites a standalone solution does not exist and the loose filter receives nothing, while the tight filter still tightens the estimate along every direction it can see. The usual explanation of this is wrong. Four is the price of solving from scratch each epoch. A filter propagates its clock instead of re-solving it, so the fourth constraint is already there. This is complementary to the motion models of chapters 7 and 8 rather than a substitute for them. They decide how slowly the estimate decays while nothing corrects it, and this chapter decides how much of the little that arrives can be used.

Per-satellite fusion also judges each satellite separately. A bad reflection can be rejected on its own statistic while the rest of the epoch still corrects the filter. That is impossible once the receiver has blended everything into three numbers. Weight each satellite by what the receiver already tells you about it, and treat rejection as the second line of defence rather than the first. The loose filter could only inflate its noise to handle the correlated part of the satellite error. Here that error has two real remedies: give it a Gauss-Markov state of its own, or difference it away. Neither is free, and both are better than pretending the error is white. Which one you choose depends on whether you want the nuisance parameter’s value or only its consequences.

On the other axis, folding the upstream pipeline into the state makes the system self-calibrating, and the governing constraint is observability. An added state earns its place only if the platform’s motion excites it. The lever arm shows why in a form you can derive. Its column and the position column are the same measurement row written in two frames, so nothing but a change of attitude can tell them apart.

The motion model’s scale becomes an estimated parameter for a reason that no amount of training data removes: a deployed model always meets a distribution it under-represents. Its column is the predicted displacement itself, which is why it cannot be estimated at rest. Its outage policy depends on the remaining displacement evidence and its assumed drift. In the synthetic constant-scale comparison, suppressing process-noise growth limits uncertainty but does not produce a smaller reopening jump, and zero process noise gives the smallest final error. The uncertainty and the realized correction answer different questions.

You pay for that power in tuning. Bring a coupled state up in stages, not all at once, with the consistency statistics inside their band at every stage. Schedule each block’s updates on the timescale that block actually lives on. Use a partial or consider update rather than the tempting shortcut of zeroing a gain row, which quietly makes the filter over-confident. A fault in a coupled state can surface anywhere, so the logging that localizes it has to be built before it is needed.

None of that commits you to the extended Kalman filter, which is a solver and not a law. Two questions order the alternatives: how much of the past the estimate still holds, and how often the model is re-linearized. With matched information, prior and linearization, the one-epoch corner reduces algebraically to the filter update; the code checks numerical agreement at a stated tolerance. A useful comparison therefore separates iteration, retained evidence and output age.

In this chapter’s full synthetic run the windows’ finalized estimates improve both median and tail, the tail mainly by revising the first seconds, with only a small further median gain from batch. That result does not make batch an accuracy ceiling, and it does not turn descriptive covariance scores into a calibration ranking. Try iteration and a modest window, then measure their benefit and cost on the intended workload. The shared-desktop timings here do not settle that budget, and on a small fixed budget the plain filter can still be the right answer.

Beyond the code-level fusion this chapter builds, carrier phase is the next precision rung, and its integer ambiguity is named here rather than resolved. Before any of this matters, check whether your receiver exposes raw measurements at all. That single fact decides whether the interface axis is open to you, while the state-scope axis stays open regardless. Time synchronization, ephemeris freshness, and the cubic cost of a larger state decide whether the design ships.

With this chapter the book has assembled the measurement and state architecture of a tracker. Choose among the parts rather than building all of them. The tests against a scenario with exact truth support the chapter’s claims, within limits.

Using the satellites a partial sky still offers is worth a factor of seven in the median against a filter that waits for four, over forty noise realisations of one drive, and anything from no gain to sixty on a single one. The tight filter denied exactly those measurements lands within about three per cent of the loose one in the median. So the gain belongs to the measurements rather than to the interface, the clock states, or the gate. In open sky the tight and loose architectures are indistinguishable. A per-satellite gate keeps the epoch and catches the fault, while the loose filter’s real failure turns out to be accepting the contaminated fix rather than discarding it. And an augmented state converges only under a motion that excites it: a constant turn collapses the lever arm’s uncertainty while its error grows by about a third.

The position-error diagnostic uses each arm’s full position covariance marginal. Both final segment medians exceed the nominal Gaussian reference, with loose about 2.87 times tight, but correlated-time summaries do not establish a global calibration verdict. The arms received different satellite evidence, so the gap does not rank architectures by intrinsic calibration. Every one of those results is reported against its own control and segment by segment, because pooling would have hidden where the differences lie.

This architecture is not a complete solution. A tightly-coupled self-calibrating filter removes part of section 6.10’s limit and leaves the rest standing. It cannot invent signal in a full outage. It can only drift more slowly on its inertial and model-based prediction. It inherits whatever its motion model learned and whatever that model’s training distribution omitted. It costs real and continuing engineering effort to keep tuned, and a modular system that someone can actually debug beats a coupled one that nobody can.

Past this chapter lie deep coupling, which this book names and does not build, and mapping and loop closure, which are a larger problem than this one and not an extension of it. The next chapter deals with measurements that arrive late (chapter 11). Cold start from genuinely nothing follows in chapter 12, and chapter 13 takes up everything that happens after deployment. The deliverable is the tightly-coupled, self-calibrating tracker in the book’s package. It is the evolution of chapter 6’s baseline and the motion module of chapter 8, together with the staged recipe for tuning it. Ship the simplest point in the plane that meets your requirement, and know why you did not ship the others.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 10.12 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/takeaways/

```bibtex
@incollection{mohamed2026nvmt-10-12-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {446--449},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/takeaways/}
}
```

## For AI agents

- What this is: Section 10.12 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
