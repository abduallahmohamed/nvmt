# 16.2 The Habits That Outlast the Chapters

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed page 691.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/the-habits-that-outlast-the-chapters/>

> **Key Idea**
>
> A few habits apply beyond these sensors: report a distribution, not a bare mean; feed both arms the same information; say what a number is true given; know whether a statistic can acquit; set the bar before the run.

These habits are not deep. Each took this book a chapter to learn properly, and each still applies to a problem with no motion in it.

**Report a distribution, never a bare mean.** A single error number hides the shape of the errors, and that shape is what your users experience (section 6.6). Report percentiles and the tail every time.

**Feed both arms of a comparison the same information, and audit the one you expect to lose.** A result is worth only what the comparison held fixed. Defects hide in the arm nobody checks, because everybody thinks they know its answer. If that arm is too strong, it hides a real finding. If it is too weak, it creates a false one (section 14.4).

**Say what a number is true given.** State the population, the span, the configuration and the level of the holdout. The level says what was held out, such as a session or a person. Put it in words; do not leave it implied by a filename (section 13.7.5). Nearly every wrong claim this book had to correct in its own chapters had correct arithmetic and an unstated condition.

**Know whether your statistic can acquit or only convict.** Some checks can show that something is wrong but can never show that it is fine (section 13.6). A careful team can easily mislead itself by using such a check as evidence that all is well. The fix is to name the quantity so that the name says which of the two it can do.

**Set the bar before the run, and let something outside the proposer score it.** A threshold chosen after seeing the result is not a threshold (section 15.5). Chapter 15 shows that this habit is the expensive one, and the one that pays.

One more habit is the cheapest in the book, even if you do not build trackers. When you have to issue the same correction twice, try to make it a script, not a sentence (chapter 14). An instruction is only advice. A check is not.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Habits That Outlast the Chapters", Section 16.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/the-habits-that-outlast-the-chapters/

```bibtex
@incollection{mohamed2026nvmt-16-2-the-habits-that-outlast-the-chapters,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Habits That Outlast the Chapters}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {691},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/the-habits-that-outlast-the-chapters/}
}
```

## For AI agents

- What this is: Section 16.2 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/the-habits-that-outlast-the-chapters/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/the-habits-that-outlast-the-chapters/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
