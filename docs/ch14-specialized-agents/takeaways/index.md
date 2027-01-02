# 14.9 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 632 to 639.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/takeaways/>

The expensive part of using a general assistant on a specialized problem is not the wrong answer (section 14.1). It is explaining your project again in every session. An unbriefed system fails inside a specific project in five ways. Four of them improve as models improve: jargon collisions, inverted conventions, hand-made notation, and plausible-sounding claims that do not survive checking. The fifth, no memory between sessions, does not. It is not a property of the model. It belongs to a system where nothing was written down. That is the reason to build now rather than to wait.

Specialization is a set of files, not a longer prompt (section 14.2): role instructions, a pointer to the field’s own authoritative documents, a scoped tool set, memory, and gates outside the agent. The parts differ in what they cost and when they are read, and you design around that difference. An always-on artifact is billed on every call whether the task needs it or not, so keep those short and let everything else wait until something asks for it. Do not hand the agent the whole book. Give it the book’s index and the project’s rules.

Two parts matter more than their size suggests. Memory (section 14.2.1) is the only part that crosses the session boundary, so it is the only possible answer to the fifth failure mode. The four mechanisms in common use differ mainly in when they load. The tool list matters because any document an agent reads can give it instructions (section 14.2.2). Datasheets, dataset descriptions, downloaded papers, and contributed rule files are all text somebody else wrote, and a model cannot reliably tell data from instructions. So assume it can be fooled, and limit what it is permitted to do in the tool list rather than in the prompt.

The artifacts worth copying are the ones that carry the field (section 14.3): the conventions, the notation contract, the pointer that makes your own documents authoritative, and the memory protocol. If you do not write books, the idea that transfers best is also the cheapest. When the same correction has to be issued twice, try to make it a script rather than a sentence. An instruction is advisory and a check is not. The checks this project runs on itself cover notation, acronyms, figure freshness, orphan floats and swallowed prose. Each was cheaper to write than the review passes it replaced.

A comparison is worth exactly what it holds fixed (section 14.4): the same task text, model, budget, and repeats, with one difference. Audit the arm you expect to lose, because that is the one nobody checks. In this chapter the unbriefed arm was found reading the book’s own instructions through a directory the tool had walked up, before a single graded run. That would have reversed the result while looking perfectly healthy. When you read somebody else’s comparison, ask three questions. Where is the baseline’s prompt? Who graded it, and from which model family? How many runs were there, and what was the spread?

The comparison came out mostly, and not entirely, one way (section 14.5). Across ten tasks, two models and five repeats each, the briefed arm scored higher on four tasks on one model and seven on the other. It tied on most of the rest, *and lost the case-study task on one model*. Three things belong with that result.

**The evidence is thin.** Ten tasks is not much, and one opposing row costs the design most of its resolution. On the model that has one, none of the three tests reaches the conventional threshold. On the other, all three land at the smallest value the design could have returned, which reports the size of the design as much as the size of the effect.

**The holdout levels matter more than the totals.** Where the artifact supplied a convention and the task needed it somewhere the project has never been, the briefed arm applied it on both models, and the unbriefed arm managed it in none of twenty attempts. On the one task that depended on a rule the artifact does not contain, the two arms were indistinguishable.

**The cost is real.** On the vendor whose tool reports it, the briefed arm cost about three times as much per call, because it carries its conventions on every one.

Reading the transcripts gave four findings that should outlast the numbers.

Both of the ties this chapter predicted in writing came true. A third task, written down beforehand as a strong discriminator, tied as well: the unit conversion turned out to be published knowledge rather than a project rule.

Two of the graders in the main task set turned out to be scoring phrasing rather than knowledge. Correcting them cost the result two wins and a significance threshold. A third was left alone although it was failing the briefed arm on every run.

A pooled latency figure that appeared to favour the briefed arm turned out to take its slowest calls from two tasks, and without them the two models disagree. Remember that when any pooled percentile in this book looks like a finding.

On one task the briefed arm produced the most convention-fluent answer in the matrix. The blinded judge, reading it against the unbriefed arm’s answer, scored it eight or nine out of nine on every repeat. It failed every mechanical run, because it called a function that does not exist. The artifact had named that function without ever giving its shape. That is why this chapter prefers a grader that runs over a grader that reads.

Every rubric figure in this chapter comes from one grading pass per pair, by a model judge from the other family. No human scored the same blinded pairs (section 14.4), so the rubric figures rest on cross-family blinding alone. Weigh them accordingly.

The case study shows the limit of specialization (section 14.8). Asked to diagnose a real cold start that never recovers, both arms named the same cause, gave the same mechanism, and proposed the same repair, which then cured every failing start in the simulated re-run. On both models the arms differ by exactly one repeat, in opposite directions. On the first model the briefed arm loses because of a single answer of ten, which named a defensible coupled state rather than the one this book spent a chapter on. Specialization buys the project’s conventions. Where the prompt already carries the evidence, it buys nothing this design can detect.

The loss is smaller than it first looked, because the check that produced it was audited after the fact. A loss can be a measurement error as easily as a win can, and it is far less likely to be checked.

A development history is a consultant, not a mask (section 14.6). It supports a checklist of the objections a specific engineer has actually raised, each traceable to a commit, a ruling, or a written rule. Consult it for judgment calls rather than for facts. The published evidence is mixed. An identity label buys nothing measurable. A designed procedure can buy something real. Assigned personas import stereotypes into reasoning. Even the best-evidenced simulation of a person is measured on survey attitudes rather than on engineering judgment. And a licence grants rights to the code, not to modelling the author.

The gain comes from content, not length (section 14.7). A third arm was given a document of the same length and shape on an unrelated subject. It scored like the unbriefed one on both models, while using that document’s own vocabulary in twenty-seven of a hundred answers. The agents read it, followed it, and got nothing for it.

Specialization removes one class of error and none of the others (section 14.7). The agent does not become correct, it becomes conventional, and its remaining mistakes are harder to catch because they look right. A stale artifact is worse than no artifact: it applies a decision you already reversed, at speed, to every task, and reports success each time.

Specialization also does not always pay. The vendors’ own guidance says to add complexity only when it demonstrably improves outcomes. It warns that teams spend months on elaborate architectures that better prompting of a single agent would have matched. If your problem does not have polluted context, parallel subtasks, or genuinely distinct tool sets, a short conventions file is all you need, and the machinery around it is optional.

Two things in this chapter are meant to outlive it: the list of ways an unbriefed system fails inside a specific project, and the design of an honest comparison. Every model identifier and every number is a snapshot of one week. This chapter measured an assistant answering bounded questions whose answers were already known and written down. Whether such a system can be trusted to run the pipeline itself, choosing the work, making the change, and judging whether the change helped, is a different question. Its failures are more troubling, and it is the subject of chapter 15.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 14.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/takeaways/

```bibtex
@incollection{mohamed2026nvmt-14-9-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {632--639},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/takeaways/}
}
```

## For AI agents

- What this is: Section 14.9 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
