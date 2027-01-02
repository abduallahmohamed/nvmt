# 14.1 The Assistant That Has Not Read Your Field

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 591 to 592.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-assistant-that-has-not-read-your-field/>

> **Key Idea**
>
> A general assistant knows the field but not your project’s written conventions. Its failures fall into five modes. A longer prompt re-pays the cost every session; a better model eases the first four modes and never the fifth, the memory lost between sessions.

A general-purpose assistant arrives knowing a lot about everything and nothing about your project. It has read a great deal about Kalman filters. It has not read which sign convention this repository uses, which symbol is already taken, or which of two similarly named statistics needs truth. Nor does it know which of the datasets you are considering is disqualified before the technical discussion starts. Those are not facts about navigation. They are facts about your project. They are written down somewhere inside it, and the assistant has not been shown them.

So the failures below are not things the model does not know. They are things the model was never told. Each one fails in a characteristic way that you can score, and the rest of the chapter depends on that.

1. **Jargon collision.** A term is broad in the literature and narrow here. This book uses a handful of words in a deliberately restricted sense. A general answer uses the broad sense every time, so it is correct about the field and wrong about your system.
2. **Convention inversion.** This covers frames, signs, axis order, units, and above all direction words. Is height the negative of a coordinate or the coordinate itself? Is below a band the safe direction or the dangerous one? Is positive steering left? An unbriefed answer can only guess. Unlike a wrong equation, an inverted convention reads as fluent and correct until you act on it.
3. **Notation drift.** The output uses hand-made symbols where the project has a macro, or quietly re-uses a symbol for a second quantity. It compiles and looks like mathematics, but it is unusable until a human corrects it.
4. **Plausible but ungrounded.** A method, a threshold, or a reference sounds exactly like something in the literature and does not survive being checked. This mode has the worst cost ratio in technical writing: it takes seconds to produce and a real verification pass to refute.
5. **No project memory.** The correction you made yesterday is gone. The convention you established in the first session has to be established again in the second, the tenth, and the hundredth. Nothing carries between sessions except what somebody wrote to a file.

Everybody tries two responses first, and neither fixes this. The first is a longer prompt. Pasting the conventions at the top of each session does work, but you still pay the same cost, by hand, in every session. The pasted text also goes out of date silently, because nobody versions it.

The second is waiting for a better model. Better models genuinely reduce the first four modes. They collide less on jargon, hedge more honestly about conventions they were not given, make up fewer symbols, and invent less. They do nothing about the fifth, because the fifth is not a property of the model. It belongs to a system with no memory. No amount of capability inside a session changes what survives the end of one.

That is why this chapter is about building rather than waiting. It is also why the chapter should outlast the models it tested. Every model identifier here is dated and confined to the tables, the captions, and the two sections that report the runs. Those models will be obsolete within a year of this book reaching you. The five modes will not. They describe what happens when a capable general system meets a specific project’s written conventions for the first time, and that happens again every time either side is replaced.

There is no public evaluation for this. Benchmarks exist for coding agents, for tool use, for retrieval, and for general reasoning. None of them covers whether an assistant follows a particular engineering project’s conventions in inertial and satellite navigation. The nearest published work evaluates frontier models on production engineering questions. It finds them competent at basic temporal and structural reasoning, while they struggle with abstract reasoning, formal modelling, and context-sensitive engineering logic [125]. Its domain is industrial automation, not navigation. So this chapter has to measure its claim rather than cite it, and the measurement must be designed to a high standard. Section 14.4 gives that design. Read it more sceptically than any other part of the chapter.

The making of this book shows the cost of repeating yourself. The author’s standing preferences are kept in a dated file, `agent-system/memory/preferences.md`. An entry filed 2026-07-05, under the heading for voice, says in the author’s own words to cut em-dashes hard, because they are overused and read unnatural. Without the file, that preference would have been restated to every agent, in every session of every chapter, for months. With it, the preference was stated once and read at the start of every run since.

Stating it once was still not enough. Agents kept adding text that was correct in its own context. On one day in August the manuscript went from no em-dashes to thirty-nine rendered ones, across three separate re-fills. The durable fix was not a better sentence in the preferences file. It was `scripts/check-emdash.sh`, a check that fails the build. Between the July preference and the August check, the model each agent ran on was changed more than once, as the same file records. The cost did not go away.

## References

[125] Rene Heesch, Sebastian Eilermann, Alexander Windmann, Alexander Diedrich, Philipp Rosenthal, and Oliver Niggemann. Evaluating large language models for real-world engineering tasks. arXiv preprint [arXiv:2505.13484](https://arxiv.org/abs/2505.13484), 2025. v1, 12 May 2025.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Assistant That Has Not Read Your Field", Section 14.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-assistant-that-has-not-read-your-field/

```bibtex
@incollection{mohamed2026nvmt-14-1-the-assistant-that-has-not-read-your-field,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Assistant That Has Not Read Your Field}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {591--592},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-assistant-that-has-not-read-your-field/}
}
```

## For AI agents

- What this is: Section 14.1 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-assistant-that-has-not-read-your-field/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-assistant-that-has-not-read-your-field/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
