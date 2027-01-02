# 16.5 What Is Still Unsolved

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed page 694.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/what-is-still-unsolved/>

> **Key Idea**
>
> The book did not settle everything: no fleet of real users, no multi-year aging record, some phenomena shown on disclosed stand-ins, real-time-kinematic positioning left undeveloped, no activity and carry-mode classifier, and a holdout that version control cannot provide.

These are the things this book knows it did not settle, each with the place where the book says so.

There is no fleet of real users behind any of this. Every population-scale number in the production chapter was measured on a public corpus used as a stand-in, taken from the literature, injected into a real recording, or disclosed as synthetic (chapter 13). Nothing here tells you what your users will do.

Aging has a similar gap. No multi-year corpus, and no dataset of repeated calibrations across a device’s service life, exists under a licence this book can use (section 13.9). The best measured evidence it could reach spans years, but those units were switched off for almost all of that time. They show aging in storage more than aging in service.

Several phenomena in this book have no commercially usable public data at all. Their demonstrations use disclosed synthetic models or stand-ins, and the caption names the substitution (chapter 1, chapter 3). In those cases the mechanism is real and the numbers are illustrative.

Real-time-kinematic positioning, a satellite method that reaches centimetres, is pointed to but not developed anywhere in this book (chapter 10). If you need centimetres, you need another source.

A real deployment needs a classifier for the user’s activity and for how the device is carried. This book names it as a dependency and does not build it (chapter 7). An uncomfortable amount of the motion-model material depends on it.

The last gap is a holdout that version control cannot provide. Fixing a repository at a state before an answer existed limits what a system could have read. It cannot limit what the system already knew. You can check that one specific answer was withheld. You cannot claim the same for the general kind of answer, however comfortable that claim would be (section 15.8).

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What Is Still Unsolved", Section 16.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/what-is-still-unsolved/

```bibtex
@incollection{mohamed2026nvmt-16-5-what-is-still-unsolved,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What Is Still Unsolved}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {694},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/what-is-still-unsolved/}
}
```

## For AI agents

- What this is: Section 16.5 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/what-is-still-unsolved/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/what-is-still-unsolved/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
