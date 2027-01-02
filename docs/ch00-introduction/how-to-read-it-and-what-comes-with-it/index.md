# 0.5 How to Read It, and What Comes With It

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 0, Introduction. Printed page 5.  
Web page: <https://abduallahmohamed.com/nvmt/ch00-introduction/how-to-read-it-and-what-comes-with-it/>

> **Key Idea**
>
> Read straight through or dip in; every chapter names what it assumes. Key ideas and definitions sit in the main text, the other boxes are for a second pass, and the notation guide, the acronym list and open-source code come with the book.

Two ways to read this. Straight through is how it was written, and through the chapters that build the system each one consumes what the one before it produced, so the tracker you have at the end of a chapter is the one the next chapter starts from. Dipping in also works, because every chapter names what it assumes and points at where that was built, and because the chapters that carry the most weight for everything after them are few. If you read only three things before jumping around, read the sensor chapter (chapter 1), the attitude filter (chapter 4) and the metrics that decide whether any of it is working (section 6.6).

Inside those chapters the rhythm is the same each time: the intuition first, then the formalism, then a worked example on real recordings wherever the data exists and on a documented simulation where it does not, always labelled which, then what to take away. Code runs alongside all of it.

Two front-matter sections are worth knowing about before you need them, because nobody finds them by accident: the notation guide and the list of acronyms, both just before this chapter. Every symbol macro the book defines is in the first, and every abbreviation it uses is in the second. In the body, titled boxes mark the things worth slowing down for: a key idea, a definition, a worked example, a measured result, a practitioner’s aside, a hazard, and a pointer to code you can run. Key ideas and definitions sit in the main text and belong to the first read; the other boxes are tagged for a second pass, and the reading guide at the front of the book explains each kind.

The code is not a companion to this book, it is part of it. It ships as an open-source Python package, `nvmt`, under a permissive licence, with the datasets it uses chosen so that you are allowed to use them too. Every figure in the book regenerates from it, and every number the book measures for itself came out of it. The book also quotes measurements from the literature, and those are cited where they appear.

Enough of the apparatus. The first thing to understand is the sensor at the bottom of all of it, and what it is really telling you (chapter 1).

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How to Read It, and What Comes With It", Section 0.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch00-introduction/how-to-read-it-and-what-comes-with-it/

```bibtex
@incollection{mohamed2026nvmt-0-5-how-to-read-it-and-what-comes-with-it,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How to Read It, and What Comes With It}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {0},
  pages     = {5},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch00-introduction/how-to-read-it-and-what-comes-with-it/}
}
```

## For AI agents

- What this is: Section 0.5 of Chapter 0, Introduction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch00-introduction/how-to-read-it-and-what-comes-with-it/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch00-introduction/how-to-read-it-and-what-comes-with-it/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
