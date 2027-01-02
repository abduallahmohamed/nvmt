# 10.3 Fusing Through Partial Visibility

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 404 to 406.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/fusing-through-partial-visibility/>

> **Key Idea**
>
> A filter does not need four satellites, because it carries the clock and position forward instead of re-solving them. Two or three satellites tighten the estimate along their lines of sight only. The rest still drifts, and a wrong prior correlation creates false confidence.

Section 6.10 named three structural limits, and the third was the architecture itself. A loosely-coupled filter needs a computed position, and a computed position needs four satellites. So the moment the sky closes to three, the filter gets nothing at all. This section removes that limit. It is worth being precise about *why* it can be removed, because the usual explanation is wrong in a way that matters.

**Four is a property of the snapshot, not of the update.** The count comes from eq. (5.1): three position unknowns plus a receiver clock offset make four unknowns, so four equations. This is a hard floor because a standalone receiver re-solves the clock from scratch at every epoch, having deliberately forgotten what it knew a second ago. A filter does not forget. It carries the clock as a state with its own dynamics and propagates it forward. When the epoch arrives, the fourth constraint has already been supplied, partly by the clock model and partly by the inertial prediction [110]. The satellites do not have to supply it again. Four is the price of having no memory, and a filter has memory.

This also corrects a slogan the field repeats too easily, that a tightly-coupled filter “only needs one satellite”. One satellite is genuinely useful, but on its own it says very little. A single pseudorange residual responds to the combination $\delta(c\,\delta t) - (\mathring{\boldsymbol{u}}^{\mathrm{n}})^{\!\top}\,\delta\boldsymbol{p}$, and to nothing else. The filter cannot tell from that one number whether it moved along the line of sight or whether its clock drifted. Two things separate those explanations, and neither is instantaneous. The clock error is common to every satellite in the epoch, while the position error projects differently onto each one. And the two quantities evolve under different dynamics from epoch to epoch. So a lone satellite is not a fix. It is a constraint that pays off over time, and how quickly depends on how well the clock is modeled.

**What two or three satellites actually buy.** Write the measurement information a set of $m$ pseudoranges adds to the position block. It is $\textstyle\sum_k \sigma_k^{-2}\,\mathring{\boldsymbol{u}}_k \mathring{\boldsymbol{u}}_k^{\!\top}$, a sum of $m$ rank-one terms, so it has rank at most $\min(m,3)$. Each satellite contributes information along its own line of sight and along no other direction. That is the exact meaning of “partial visibility still helps”. Two satellites in a narrow strip of sky add information along two directions and strictly nothing along the third.

One refinement matters for reading the figure. A pseudorange constrains not position alone but position and clock together, as the single-satellite argument showed. So the direction that nothing constrains is in general not a pure position direction. It is a position direction combined with a particular amount of clock error. It is invisible precisely because the clock can absorb a shift along it. In the epoch drawn in fig. 10.3, a meter along that direction comes with about twenty-eight centimeters of clock bias. That is why the unconstrained direction has to be found in the position-and-clock space rather than read off the lines of sight alone. Figure 10.3 draws that epoch against what the loosely-coupled filter gets from it.

![A partial constellation is a partial update. Left: an epoch with two satellites visible. Each pseudorange adds information along its own line of sight.](../img/09_partial.svg)

**Figure 10.3.** A partial constellation is a partial update. Left: an epoch with two satellites visible. Each pseudorange adds information along its own line of sight. The filter’s horizontal uncertainty shrinks by a factor of four along the direction the pair pins down, and only by a factor of 1.07 along the direction they cannot see. That second improvement is not a measurement. No combination of these two pseudoranges can observe that direction. The estimate along it tightened only because the filter’s prior already correlated it with what was measured. Right: on the same epoch the loosely-coupled filter of chapter 6 has no computed position to fuse, because a standalone solution needs four satellites, so its uncertainty only grows. That is this epoch below four satellites, not a claim that it never produces a fix. Both panels are the filter’s own covariance on one epoch of a synthetic drive. Source: `book/figures/09_partial.py`.

What happens to the estimate itself depends on the prior. If the filter’s prior treated the unconstrained direction as independent of the constrained ones, the estimate along it would come out of the update untouched. But an inertial filter’s prior is not like that. The mechanization builds up correlations between position, velocity and attitude. So the unconstrained direction is generally coupled to the ones the satellites do constrain, and it improves too, indirectly, through that coupling. Tight coupling in a bad sky therefore buys slightly more than the simple geometric picture suggests.

Do not read that extra improvement as free information. No satellite measured the unconstrained direction. It improved because the prior asserts that the two directions are related, and the improvement is exactly as trustworthy as that assertion. A filter whose covariance claims a coupling the platform does not actually have will still shrink the unconstrained variance when the update lands, and nothing has earned that confidence.

The effect is not small. Assert a correlation of nine tenths between two directions that are in truth unrelated, and measure one of them precisely. The filter then reports a variance along the other more than five times smaller than the truth. That is worse than forgoing the improvement altogether, because an over-confident covariance is precisely what stops the gate of section 10.4 from firing when it should.

So coupling propagates good and bad information alike. It is the path by which two satellites help a third direction, and equally the path by which one bad satellite degrades directions it never touched. A prior correlation that is simply wrong does something worse than either, because it creates confidence out of nothing. All three are the same mechanism, which is why section 10.4 comes next.

**What it does not buy.** Partial visibility slows the drift; it does not stop it. Along the directions no satellite constrains, the estimate is still running on the inertial prediction alone. It drifts exactly as section 6.10 described, and the covariance along those directions still grows. A filter in a narrow canyon with two satellites is in a better position than a loose filter with none, and it is still losing accuracy. The satellite count and the motion model are two different answers to the same outage, and they work together. Chapters 7 and 8 decide how slowly the estimate degrades while nothing corrects it. This section decides how much of the little that arrives can be used.

One practical consequence follows. The clock state is what stands in for the missing fourth constraint. So how long a partial constellation stays useful is set by how fast the clock’s own uncertainty grows, and that is a property of the oscillator in the receiver rather than of the sky. A better clock buys a longer useful partial outage. It is the one place in this chapter where the fix for a satellite problem is a component choice.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Fusing Through Partial Visibility", Section 10.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/fusing-through-partial-visibility/

```bibtex
@incollection{mohamed2026nvmt-10-3-fusing-through-partial-visibility,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Fusing Through Partial Visibility}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {404--406},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/fusing-through-partial-visibility/}
}
```

## For AI agents

- What this is: Section 10.3 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/fusing-through-partial-visibility/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/fusing-through-partial-visibility/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
