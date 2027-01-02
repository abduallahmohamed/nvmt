# 0.1 What This Book Is, and What It Is Not

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 0, Introduction. Printed page 1.  
Web page: <https://abduallahmohamed.com/nvmt/ch00-introduction/what-this-book-is-and-what-it-is-not/>

> **Key Idea**
>
> A field guide to tracking motion and position without a camera, built from the sensor outward, written for production, with code you can run. It is not an estimation textbook or a survey, and it states its limits up front.

This is a field guide to building systems that track motion and position without a camera. It works from the sensor outward: what the part actually does, what its signal is worth, what you can recover when the signal goes bad, and only then what to compute with it. It builds one system across its length rather than surveying many, and it ships the code that runs that system, so the numbers it measures came out of something you can run yourself.

It is written for production rather than for the bench. Failure modes, compute and power budgets, cold starts, degraded environments and the business of measuring a system once it is in other people’s hands are treated as the subject rather than as an appendix to it.

What it is not is the more useful list.

It is not a textbook on estimation theory. The estimation here is the estimation this problem needs, built where the problem needs it and no earlier, and a reader wanting the general theory should go to one of the books named later in this chapter.

It is not a survey. Where the field offers several ways to do something, this book takes a position, says what the position costs, and keeps the alternatives in view without pretending to be neutral about them.

It is not about visual or visual-inertial methods. Cameras are excellent and this book does not use them, which is a deliberate scope rather than an oversight. Plenty of devices have no camera, or have one that is in a pocket, or cannot afford the power the camera would take.

It is not a paper reproduction exercise, and it will not hand you a tuned system for your device. What it can hand you is the reasoning, the measurements and the code, and those are the parts that transfer.

One more thing belongs here rather than at the back. This book is honest about what it could not do, and the list is specific: there is no fleet of real users behind its production chapters, some phenomena had no commercially usable public data and are demonstrated on disclosed stand-ins, and several neighbouring techniques are signposted rather than developed. All of it is enumerated, with the places the book admits each one, in section 16.5. It is worth knowing that now rather than discovering it late.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What This Book Is, and What It Is Not", Section 0.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch00-introduction/what-this-book-is-and-what-it-is-not/

```bibtex
@incollection{mohamed2026nvmt-0-1-what-this-book-is-and-what-it-is-not,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What This Book Is, and What It Is Not}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {0},
  pages     = {1},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch00-introduction/what-this-book-is-and-what-it-is-not/}
}
```

## For AI agents

- What this is: Section 0.1 of Chapter 0, Introduction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch00-introduction/what-this-book-is-and-what-it-is-not/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch00-introduction/what-this-book-is-and-what-it-is-not/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
