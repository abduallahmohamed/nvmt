# 16.4 From Inspecting Code to Judging Behaviour

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed page 693.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/from-inspecting-code-to-judging-behaviour/>

> **Key Idea**
>
> Review is moving from reading code to judging behaviour against a specification, and every gate in this book already works that way. Build three things in order: the specification, the bar frozen before any candidate, and the grader. A wrong specification still goes unnoticed.

For most of the history of this work, people reviewed the code change. You read it and decided whether it was right, and your judgement was the gate. That works only for as many lines as a competent person can hold in mind, and it has been falling short for years. What is new is how fast changes arrive for review. That speed made an old problem obvious.

The replacement is to judge the system’s behaviour against a specification. This is not new here: every gate in this book already works this way. The acceptance test for a learned motion model does not inspect the network. It checks the integrated track’s accuracy and uncertainty, with the model assumptions stated (section 8.5). The release decision is not a code review. It is a gate on measured behaviour in the field, read separately for each segment (section 13.10). Neither was written because of Part III. Watching what a filter does tells you more about whether it works than inspecting its internals. That was already true when people proposed the changes.

Part III changed the balance. When proposals were expensive, the gate could be informal, because the proposer’s own care did most of the work. When proposals are cheap, only the gate keeps a large number of confident but wrong changes out of the repository. The gate is now the bottleneck, and what used to be optional has become the product.

So three things are worth building, in this order. The **specification** says what the system is for and what would count as worse. The **bar** says how much worse is disqualifying, and it is frozen before any candidate exists. The **grader** decides without asking the person who wants a yes (section 15.5). The order matters, because a bar set after the result only describes the result.

Chapter 15 tested this on the book’s own work. A gate written and hashed in advance rejected the repair that the chapter before it had already shipped by hand. A real bar earns its cost on the day it disagrees with you.

A deeper problem remains: the specification itself can be wrong. Conformance then improves and every instrument reports success while the product gets worse (section 15.8). A gate certifies conformance. Nothing in this arrangement certifies that you asked for the right thing.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "From Inspecting Code to Judging Behaviour", Section 16.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/from-inspecting-code-to-judging-behaviour/

```bibtex
@incollection{mohamed2026nvmt-16-4-from-inspecting-code-to-judging-behaviour,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{From Inspecting Code to Judging Behaviour}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {693},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/from-inspecting-code-to-judging-behaviour/}
}
```

## For AI agents

- What this is: Section 16.4 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/from-inspecting-code-to-judging-behaviour/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/from-inspecting-code-to-judging-behaviour/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
