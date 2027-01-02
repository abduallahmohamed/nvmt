# 10.9 Practical Realities of Raw-Measurement Fusion

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 436 to 437.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/>

> **Key Idea**
>
> Most receivers do not expose raw measurements, so check first; if yours does not, the state-scope axis is still open. Raw fusion tightens timing, makes ephemeris age matter, and costs compute: two clock states are cheap, the fully-augmented state is not.

**First, find out whether you can do this at all.** Every equation in this chapter’s half on the interface axis assumes the receiver will hand over per-satellite measurements, and most consumer receivers will not. The finished position solution is the product. The measurements behind it are an implementation detail the vendor is under no obligation to expose. On dedicated modules, raw-measurement output tends to be a product-tier feature. It is present on the variants aimed at surveying and timing, and absent on the cheaper parts that are otherwise identical to use. On handsets, the platform has exposed a raw-measurement interface since 2016, which is what makes smartphone raw-measurement work possible at all. But what is exposed still varies by device, so confirm rather than assume that you can get the carrier-phase measurements section 10.8 wants [102].

Know one detail of that platform interface before you budget the work. What it exposes is not a pseudorange. It is a set of receiver-clock and signal-timing fields from which a pseudorange has to be reconstructed [102]. You have to work out which constellation’s time base each measurement is on and how to handle the receiver’s clock discontinuities. That is a real piece of engineering rather than a field read. Section 10.2 described the alternative architecture of differencing the clock away rather than modeling it. It is popular on this platform for exactly this reason.

> **Practice note**
>
> Check raw-measurement availability on your actual target hardware before you model anything. It is a single afternoon’s work and it decides the architecture. If the answer is no, the interface axis is closed. Do not abandon this chapter; skip to section 10.5. The state-scope axis is entirely open to a filter fed a finished position.

**Time synchronization gets stricter.** Section 6.9 established the stream discipline for a loosely-coupled tracker. The reasoning carries over, but the tolerance tightens. A satellite measurement mis-associated with an inertial epoch produces a position error proportional to how fast you were moving during the offset. A tightly-coupled filter corrects on individual range measurements whose whole value is sub-meter geometry. So a timing error that a loose filter would absorb into an already-coarse position becomes a systematic range bias here.

Two epochs matter and they are different. One is the instant the measurement describes, which is a receiver-clock quantity. The other is the instant your system recorded it, which is a host quantity. Confusing them is one of the more common ways a tightly-coupled prototype ends up worse than the loose filter it replaced. Section 10.5 makes the offset a state, which is the principled answer. Measuring it once and hard-coding it is the pragmatic one. Know which of the two you have chosen.

**Ephemeris goes stale, and the geometry goes with it.** Section 10.2 treated satellite positions as an input. In operation, that input expires. A broadcast ephemeris is valid for a couple of hours. Using one past its window degrades the computed satellite position, which corrupts the line-of-sight geometry that every measurement row is built from. The failure is quiet. The residuals grow, and the gate of section 10.4 starts rejecting satellites that are behaving perfectly well. The symptom looks like a bad sky rather than a bookkeeping problem.

Two operational consequences follow. A system that has been cold for a long time has no usable ephemeris and must collect one, which is the same acquisition cost section 5.5 described. And a system that runs for a long time needs a refresh strategy. When a tightly-coupled filter mysteriously degrades over hours, the ephemeris is the first thing to check.

**What the filter itself costs.** The interface decides whether you can build this. The state dimension decides what it costs to run, and you can do that arithmetic before committing to a design. Two quantities scale differently, and it matters which one limits you. Storing the covariance grows with the square of the state dimension. Propagating it grows with the cube, because propagation multiplies matrices of that size.

Apply that to the chapter’s own numbers. Chapter 6’s filter carries fifteen error states. Adding the receiver clock’s two takes it to seventeen. That is roughly thirty percent more covariance entries and about forty-five percent more propagation arithmetic, a modest price for the whole capability on the interface axis. Now take the fully-augmented state of section 10.5 to the thirty-one that fig. 10.5 counts out block by block. Against the original fifteen that is more than four times the covariance entries and nearly nine times the propagation cost. So the step onto the highest rung of the state-scope axis costs far more than the step along the interface axis. If you have budgeted for one, do not assume you have budgeted for the other.

In absolute terms the memory is usually the lesser worry. A thirty-state covariance in double precision is on the order of seven kilobytes, which almost any target can find. The cube is what hurts. Propagation happens at the inertial rate rather than at the fix rate, so this term scales with how often the filter runs rather than with how often satellites arrive. On a microcontroller this, and not the storage, is what sets whether the design fits.

The measurement update has a different shape, and the loose filter has nothing like it. A loosely-coupled tracker performs one small update per fix. A tightly coupled one performs a scalar update per satellite, each costing on the order of the square of the state dimension. So its update cost scales with satellites in view. Multi-constellation reception is where this matters: tracking thirty satellites rather than eight is nearly four times the update work per epoch. And the constellations that give tight coupling its advantage in a poor sky are exactly what raises that number.

The lesson is not to micro-optimize the linear algebra. It is that the cheapest state is the one you did not add. For every entry in table 10.2 that your platform’s motion cannot observe, you pay the square in memory and the cube in propagation to hold a number the filter cannot determine. That is a bad trade at any state count, and it is how a coupled filter becomes slow and wrong at the same time. These are the costs of the filter; section 8.3 covers the cost of the learned motion model it carries.

## References

[102] GNSS Raw Measurements Task Force. Using GNSS raw measurements on Android devices: Towards better location performance in mass market applications. White paper, European GNSS Agency (GSA), Luxembourg, 2017. Publications Office of the European Union. ISBN 978-92-9206-033-6, catalogue number TS-07-17-174-EN-N. <https://doi.org/10.2878/449581>

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Practical Realities of Raw-Measurement Fusion", Section 10.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/

```bibtex
@incollection{mohamed2026nvmt-10-9-practical-realities-of-raw-measurement-fusion,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Practical Realities of Raw-Measurement Fusion}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {436--437},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/}
}
```

## For AI agents

- What this is: Section 10.9 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
