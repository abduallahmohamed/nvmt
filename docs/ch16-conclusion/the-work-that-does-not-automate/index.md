# 16.6 The Work That Does Not Automate

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed page 695.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/the-work-that-does-not-automate/>

> **Key Idea**
>
> The engineer’s job becomes writing the specification, setting the bar and building the grader, and none of that works without understanding the sensors underneath. Accountability for what reaches a user stays with a person.

The engineer’s job after these changes is not smaller. It is different, and it is more exposed.

The tracker engineer writes the specification, sets the bar, and builds the grader. The loop proposes changes. The gate, frozen first, decides.

None of those three things can be written without understanding the physics underneath. That is what the sensor and tracking chapters were for. If you cannot characterize a system’s sensors, you will specify the wrong quantity and get exactly what you asked for. If you do not know which statistic can convict and which can only fail to acquit, you will freeze a threshold on a number that cannot support it (section 13.6). If you do not know what good looks like in the tail, and not only in the middle, you cannot build a grader for a tracker. A specification looks like paperwork, but it is a claim about physics. Every mistake in this book that mattered was a mistake about the physics that the paperwork then made permanent.

One thing does not change: accountability cannot be delegated. A regression can reach a person who never asked to be in your experiment, and a human being must answer for it. That is why the decision to release a change to users stays with a person, no matter how good the proposer gets (section 15.3). This is not a judgement about a machine’s competence. It is about who answers for the result.

So go and measure something. The device is on somebody’s wrist, in their pocket, or bolted to a vehicle that is not going where the model says. It is producing numbers right now that nobody has looked at carefully. Everything in this book started there, and the next thing worth knowing is probably in that data already.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Work That Does Not Automate", Section 16.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/the-work-that-does-not-automate/

```bibtex
@incollection{mohamed2026nvmt-16-6-the-work-that-does-not-automate,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Work That Does Not Automate}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {695},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/the-work-that-does-not-automate/}
}
```

## For AI agents

- What this is: Section 16.6 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/the-work-that-does-not-automate/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/the-work-that-does-not-automate/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
