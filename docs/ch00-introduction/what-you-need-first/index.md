# 0.3 What You Need First

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 0, Introduction. Printed page 3.  
Web page: <https://abduallahmohamed.com/nvmt/ch00-introduction/what-you-need-first/>

> **Key Idea**
>
> Four things are assumed: working linear algebra and probability, the idea of a Kalman filter, comfort with Python, and some time around real sensors or satellite positioning. The last one no book can supply.

Four things are assumed, and each one is assumed for a reason worth stating.

**Linear algebra and probability, at working level.** Matrices, least squares, covariance, conditional probability. Not measure theory. If the phrase covariance matrix makes you reach for a reference rather than a pen, start there first; every estimator in this book is written in that language and none of it is explained.

**The idea of a Kalman filter.** The idea, not the derivation. You should know that such a thing exists, roughly what it is for, and why anybody bothers. The full construction is built from first principles where the book first needs it (chapter 4), so arriving without the derivation costs you nothing, while arriving without the concept means meeting it under load. For the concept and a great deal more, the standard references are Bar-Shalom, Särkkä, and the estimation chapters of Thrun and colleagues [26, 280, 317].

**Python.** All of the code is Python, and it is meant to be run rather than admired. You do not need to be expert; you do need to be comfortable installing a package, reading a stack trace, and changing a parameter to see what happens.

**Some time around real sensors or satellite positioning.** This is the prerequisite that cannot be read into existence, and the book leans on it more than the others. It assumes you have watched a signal misbehave, or seen a position jump across a street, and that you already suspect a datasheet of optimism. No book supplies that, including this one. What books can do is cover the ground the experience would have taught you alongside it, and for that the standard treatments are Groves for inertial and satellite navigation together, and Kaplan and Hegarty or Misra and Enge for satellite positioning on its own [110, 153, 219].

That is the whole reading list, deliberately. Learning materials for all of this are everywhere, taste in them differs enormously, and a reader acquires what they are missing in their own way and at their own speed. The names above are starting points offered once, not a syllabus.

## References

[26] Yaakov Bar-Shalom, X. Rong Li, and Thiagalingam Kirubarajan. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*. John Wiley & Sons, New York, 2001. ISBN 978-0-471-41655-5. doi: [10.1002/0471221279](https://doi.org/10.1002/0471221279).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[219] Pratap Misra and Per Enge. *Global Positioning System: Signals, Measurements, and Performance*. Ganga-Jamuna Press, Lincoln, MA, revised 2nd edition, 2011. ISBN 978-0-9709544-2-8.

[280] Simo Särkkä. *Bayesian Filtering and Smoothing*. Cambridge University Press, 2013. ISBN 978-1-107-03065-7. doi: [10.1017/CBO9781139344203](https://doi.org/10.1017/CBO9781139344203).

[317] Sebastian Thrun, Wolfram Burgard, and Dieter Fox. *Probabilistic Robotics*. Intelligent Robotics and Autonomous Agents. MIT Press, Cambridge, MA, 2005. ISBN 978-0-262-20162-9.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What You Need First", Section 0.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch00-introduction/what-you-need-first/

```bibtex
@incollection{mohamed2026nvmt-0-3-what-you-need-first,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What You Need First}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {0},
  pages     = {3},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch00-introduction/what-you-need-first/}
}
```

## For AI agents

- What this is: Section 0.3 of Chapter 0, Introduction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch00-introduction/what-you-need-first/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch00-introduction/what-you-need-first/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
