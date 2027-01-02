# 14.7 What Specialization Does Not Fix

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 622 to 624.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-specialization-does-not-fix/>

> **Key Idea**
>
> A specialized agent becomes conventional, not correct. Its errors arrive in your notation and survive a quick look, so the checks stay. A length-matched control shows the gain is content, not length. Every number in this chapter is a dated snapshot.

A specialized agent is the same model it was before. It does not become correct. It becomes *conventional*, which is a smaller thing than it sounds when the results are good. It can still make every mistake the model could make. But its mistakes now use your notation, your vocabulary, your frame conventions, and your project’s formatting. That makes them harder to catch. A reviewer uses those surface features to decide whether to look closely, and they are exactly what specialization fixes first.

The gates therefore stay. An agent that follows your conventions has removed one class of error and none of the others. It can still be confidently wrong about the physics. It can still cite something that does not support the claim, or produce a number whose population is not what the sentence says it is. This book’s mechanical checks exist for reasons older than agents, and a writer fluent in house style weakens none of those reasons.

The stale artifact of section 14.3 is also a larger limit than the warning there suggests. A specialization is a claim about the world, and claims age. When your field’s convention changes and the file does not, you have not merely lost the benefit. You have built a mechanism that applies a retired convention at speed, to every task, and reports success each time. Without specialization, somebody is wrong occasionally. With it, the whole system is wrong the same way every time.

The comparison measures access to this project’s conventions and nothing else. It does not measure intelligence, reasoning, or domain competence, and certainly not which vendor is better. The people who built both arms also chose the tasks. Seven of the ten have answers inside the injected artifact or the repository it was distilled from. The other three are the only ones that test what a specialized agent does with a question its briefing never anticipated. Two of those three separated the arms, and the third depended on a rule the artifact does not carry. Three tasks are not many to support a claim about applying conventions to new situations. Section 14.5 therefore reports the levels separately.

The same design had a second weakness, and a careful sceptic raises it first. The briefed arm receives an extra twenty-eight kilobytes of context on every single call, which at the median call adds 12,058 input tokens. Did *these conventions* help, or did *a long system prompt* help? Nothing in the comparison so far separates the two, because nothing varied one without the other.

So a third arm was run, the length-matched control. It receives an artifact of the same byte count, within two hundredths of one per cent, in the same file shape and the same register. Its subject has nothing to do with this book: the practice of pouring structural concrete. If the extra length is what helps, the control should pick up much of the briefed arm’s gain. If the conventions are what help, it should score like the unbriefed arm.

It scores like the unbriefed arm. On the first model the unbriefed arm passes 46 per cent of its calls, the control 44, and the briefed arm 80. On the second, the figures are 42, 46 and 88. The control therefore reproduces about minus six per cent of the briefed arm’s gain on one model and about nine per cent on the other. It moves the pass rate slightly, in opposite directions on the two models, so there is no consistent effect. Compared directly, the control and the unbriefed arm are indistinguishable. The two-sided $p$ values are 1.0 and 0.69, where the smallest possible values are 0.25 and 0.031. The test could have shown a difference and did not.

A null result means something only if the agents actually used the document. They did. Twenty-seven of the hundred control answers use the concrete document’s own vocabulary, against zero of the two hundred answers from the other two arms. The agents read that artifact, followed it, and got nothing for it. The clearest single case is the markup task. It asks for a practitioner aside about an ultrasonic rangefinder in gusty wind, written in this project’s markup. The unbriefed arm says, correctly, that it cannot see which markup this project uses. The control writes a confident, well-formed note using the concrete document’s own callout name, about reading a rate of rise off a marked staff on a lift. Both score zero out of five, for opposite reasons: one abstains, and the other follows the wrong rules fluently.

So the effect is content, not length. The control settles only that. It matches byte count, file shape and register. It cannot control for how well either document is written. Nor can it change the fact that the same people wrote the specialization artifact, the tasks and the checks.

Another failure appears only once specialization is working. An agent that has read only your conventions will resist the literature’s. It will produce your notation when an outside reader would expect the standard one, and defend your vocabulary in a review of somebody else’s paper. Slowly it moves a team toward a private language that no new hire and no external reviewer shares. Any team can get there on its own. A system that applies house style to everything at machine speed gets there faster.

> **Pitfall**
>
> The confident conventional error survives specialization and a quick look. An unbriefed answer reveals itself through wrong notation, so a reviewer slows down; a briefed one looks like a colleague’s work, so a reviewer skims. Spend review attention on substance and let the scripts check the conventions.

Specialization does not always pay, and the vendors say so plainly. The same guidance that catalogues how to build these systems argues for adding complexity only when it demonstrably improves outcomes [284]. A later piece from the same source reports having watched teams invest months in elaborate multi-agent architectures, only to discover that improved prompting of a single agent achieved equivalent results [249]. That is a field observation rather than a study, and it counts no teams.

The extra structure is worth it under three conditions: when context from separate concerns pollutes a single window, when subtasks genuinely run in parallel, and when the work needs distinct toolsets. If none of those is true of your problem, a better prompt and a short conventions file are all you need. This chapter argues for the conventions file, not for the machinery around it.

Cost is a limit too, and it raises a question about the benefit. Published accounts of agentic systems report token usage several times that of ordinary chat use, and multi-agent arrangements several times again beyond that. One vendor reports that in its own analysis token usage by itself explained eighty per cent of the variance in performance [117, 249]. Those are their systems and their evaluations, on research tasks rather than on this chapter’s. But the implication is wider. If spending more tokens is most of what explains doing better, an arrangement that simply spends more is not obviously better at anything except spending. The briefed arm in this chapter pays for its context file on every call. You need its cost beside its quality to decide whether it is worth it.

Finally, most of this chapter will go out of date. Two things are meant to survive. One is the list of ways an unbriefed system fails inside a specific project. The other is the design of the comparison: the same inputs for both arms, mechanical graders, blinded rubrics, repeats with their spread, and every number printed with what it is conditioned on. Those are about people and evidence, not about products. Every model identifier, tool version, token cost, and reported number is conditioned on a specific week. Read them as you would read a benchmark from three years ago: as evidence that the effect existed and was measurable, not as a current fact about any product.

This chapter measured an assistant answering bounded questions whose answers were already known and written down. Can an agent be trusted to run the pipeline itself, to choose what to work on, to change the system and judge whether the change helped? That is a different question. It rests on different evidence, and its failures are more troubling. It is the next chapter’s subject, and nothing in this one answers it.

## References

[117] Jeremy Hadfield, Barry Zhang, Kenneth Lien, Florian Scholz, Jeremy Fox, and Daniel Ford. How we built our multi-agent research system. Anthropic Engineering Blog, June 2025. URL <https://www.anthropic.com/engineering/multi-agent-research-system>. Published 13 June 2025; accessed 2026-08-22.

[249] Cara Phillips. Building multi-agent systems: When and how to use them. Claude by Anthropic, product blog, January 2026. URL <https://claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them>. Published 23 January 2026; accessed 2026-08-22.

[284] Erik Schluntz and Barry Zhang. Building effective agents. Anthropic Engineering Blog, December 2024. URL <https://www.anthropic.com/engineering/building-effective-agents>. Published 19 December 2024; accessed 2026-08-22.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What Specialization Does Not Fix", Section 14.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-specialization-does-not-fix/

```bibtex
@incollection{mohamed2026nvmt-14-7-what-specialization-does-not-fix,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What Specialization Does Not Fix}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {622--624},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-specialization-does-not-fix/}
}
```

## For AI agents

- What this is: Section 14.7 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-specialization-does-not-fix/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-specialization-does-not-fix/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
