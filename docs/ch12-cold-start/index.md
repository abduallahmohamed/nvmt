# Chapter 12. Cold Start: The Art of the First Estimate

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 475 to 528.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/>

How to start tracking with no known position or heading. Covers position priors from networks and earth models, why a still consumer device cannot find north, aligning while moving, and why an over-confident first guess is worse than an honest one.

[PDF, 54 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch12-cold-start.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch10) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · A precise Doppler estimate near zero speed does not establish heading. The tracker requires sufficient horizontal speed and checks whether the platform can infer heading from course. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

Every recursive estimator in this book has leaned on a number it did not produce. The attitude filter of chapter 4, the loosely coupled tracker of chapter 6 and the tightly coupled filter of chapter 10 all open their recursion with a state and a covariance that were handed to them from outside. The recursion improves that pair. It cannot conjure it.

You have already met the symptom three times without meeting the problem. A satellite receiver needs time to find its first fix (section 5.5). An attitude filter seeded from a guess spends its first seconds visibly swinging into place (section 4.4). A position tracker locks its position at once and is unsure of its heading until the platform moves, and on a hand-held sensor it can then be sure of a wrong one (section 6.5). Three chapters, three transients, one underlying question that none of them asked out loud: where does the first estimate come from, and how good is it?

Everybody has felt the receiver version of this. You come out of a building, open a map, and the marker sits half a block away or drifts for the first minute of the walk. The device is not broken and the algorithm is not wrong. It is starting, and starting is a phase with its own physics. This chapter takes that phase seriously for the whole state rather than for the receiver alone, because the same thing is happening to position, to velocity, to the biases, and above all to heading.

The chapter’s position is that cold start is a separate estimation problem with its own tools. It gets a batch solve over the seconds a product already spends booting, radio signals the rest of the book never touches, and priors carried over from before the device was switched on. It has exactly one deliverable: an initial state, an honest covariance for it, and a statement of how precisely the system may claim to know where it is.

Two results are promised up front and measured at the end of the chapter (section 12.10). The first is what a good start buys. A good starting heading settles sooner in simulation. A good starting position bought nothing on six real walks: a start that honestly admits it may be two kilometres out reaches the same accuracy. The second is that a confidently wrong start costs more than no initial condition at all, which is the half that decides how this machinery should be built. A filter cannot tell those two apart at the moment it starts, since the signals that separate them take time to accumulate, and that single fact shapes every recommendation here. Reading those signals is section 12.8’s subject.

Scope, so the boundaries are visible before the first section rather than after the last. Section 6.5 closes by naming three things it deliberately did not do: acquire position with no prior at all, converge when the satellites are unavailable, and shorten the heading barrier on purpose instead of waiting for a turn. Those three promises are this chapter. The voice that briefed this book called cold start an art, and that is fair as far as it goes. It is an art with an engineering deliverable, and the deliverable is checkable.

## Sections

- [12.1 Every Filter Starts Somewhere](every-filter-starts-somewhere/index.md), p. 476
- [12.2 How Started Is Started? Precision Tiers](how-started-is-started-precision-tiers/index.md), p. 479
- [12.3 Starting the Attitude: One Vector Short of an Orientation](starting-the-attitude/index.md), p. 485
- [12.4 The Boot Window: Solve the Whole Thing Once, Then Recurse](the-boot-window/index.md), p. 490
- [12.5 Signals This Book Has Not Used Yet](signals-this-book-has-not-used-yet/index.md), p. 497
- [12.6 Priors, History, and Making the Next Start Warm](priors-history-and-making-the-next-start-warm/index.md), p. 504
- [12.7 The Pedestrian Case: Standing Still Is the Hard Start](the-pedestrian-case/index.md), p. 508
- [12.8 When the Cold Start Is Wrong](when-the-cold-start-is-wrong/index.md), p. 509
- [12.9 Designing for Cold Start](designing-for-cold-start/index.md), p. 517
- [12.10 Case Study: Three Starts, Two Routes](case-study/index.md), p. 519
- [12.11 Takeaways](takeaways/index.md), p. 524

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Cold Start: The Art of the First Estimate", Chapter 12 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/

```bibtex
@incollection{mohamed2026nvmt-cold-start,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Cold Start: The Art of the First Estimate}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {475--528},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/}
}
```

## For AI agents

- What this is: The opening page of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
