# 16.3 From Hand-Tailoring to Data-Driven

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed page 692.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/from-hand-tailoring-to-data-driven/>

> **Key Idea**
>
> Systems are moving from hand-set parameters to fitted ones, but that does not prove fitted ones are better. In this book a fairly fed classical baseline won, and a tuner discarded a prior worth keeping. What goes data-driven first is the judgement of the model.

The move towards data is real, and this book is evidence for it. Parameters that were once set by hand are now fitted. Models that were written are now learned. Tuning that was done by a person with a notebook is now an automatic search that does not get tired (section 15.1, section 15.9). The history in that chapter shows that this began longer ago than the current vocabulary suggests.

The move does not prove that the data-driven choice is better. On this book’s own corpus, with the same inputs and framing, the well-tuned classical baseline beat the learned model overall (section 8.2). The automatic tuner in chapter 15 gives two more warnings. One arm, or version, of it could choose the filter’s initial uncertainty. It chose a value far larger than the radius the source had declared, which in effect told the filter to forget its prior. A different arm was given wider limits to search. Its configuration took a sweep with a handful of bad starts and made the failure nearly universal. It did so confidently, at the best cost in its own arm. A method that optimizes a proxy, a stand-in for what you want, will do exactly that.

That floor and the first of these failures point in opposite directions. The floor guards against a prior that is too *tight*, since an over-confident start disables the correction that would fix it. The tuner discarded a prior that was better than what replaced it. Both follow from one principle: what the source declared is evidence. A system is in trouble when it treats that evidence as certain or as worthless.

So the useful claim is narrower. What goes data-driven first is not the model but the *judgement* of the model. The corpus, the metric, the holdout level and the gate have the most effect. A practitioner can build them this quarter without anybody’s permission (chapter 13). A team that fits its parameters but is careless about evaluation has automated the easy half and kept the hard one. A team with a real corpus and a real gate can worry less about where its candidates come from, because it can tell which ones are good.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "From Hand-Tailoring to Data-Driven", Section 16.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/from-hand-tailoring-to-data-driven/

```bibtex
@incollection{mohamed2026nvmt-16-3-from-hand-tailoring-to-data-driven,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{From Hand-Tailoring to Data-Driven}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {692},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/from-hand-tailoring-to-data-driven/}
}
```

## For AI agents

- What this is: Section 16.3 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/from-hand-tailoring-to-data-driven/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/from-hand-tailoring-to-data-driven/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
