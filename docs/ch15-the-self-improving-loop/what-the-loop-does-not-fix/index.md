# 15.8 What the Loop Does Not Fix

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 673 to 674.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-does-not-fix/>

> **Key Idea**
>
> A loop cannot invent an observable, fix an unrepresentative corpus, choose the objective, or notice a wrong specification. It always optimizes the proxy, moves the review burden onto a person, and leaves accountability where it was.

Everything above is what a loop does. This section is what it does not do. It comes before the case study because you should meet the limits before you meet the most persuasive thing in the chapter.

**It cannot invent an observable.** If the quantity you want is not observable from the sensors the device actually has, no amount of proposing will produce it. Chapter 10 works through what a given sensor set can and cannot support, and nothing in this chapter changes any of it. A loop pointed at an unobservable state will not fail loudly. It will produce a stream of plausible proposals that improve a metric slightly and never converge, because there is nothing there to converge to.

**It cannot fix a corpus that does not represent the field.** A loop improves what the corpus measures, whether or not the corpus resembles what users do. Section 13.7 and section 13.7.2 own the practice of keeping the data close to the field, and that practice remains entirely human work. Deciding that the corpus has stopped representing reality is a judgement about the world, not about the numbers, and the numbers look fine either way.

**It cannot choose the objective.** Every stage in this chapter takes the objective as given. What should the system be optimizing? Which of several things does a user actually care about, and what tradeoff between them is acceptable? Those questions have no automatic scorer, and a loop with no scorer for a question has nothing to say about it. This is not a temporary limitation waiting on better models. Choosing the objective is the act of deciding what the product is for.

**It cannot notice that the specification is wrong.** This is a sharper form of the previous item, and it costs real money in real systems. A loop measures conformance to a specification. When the specification itself is mistaken, conformance improves and the product gets worse, and every instrument in the loop reports success while it happens. The only thing that catches this is somebody comparing the system’s behaviour against what was actually wanted. That is a different activity from checking it against what was written down.

**It optimizes the proxy, always.** Section 15.5 contains this and does not remove it. Holding a gate out of the loop makes the drift slower and more detectable. It does not make the loop stop optimizing exactly what it is scored on. That is not a flaw in the loop. It is what a loop is.

**A holdout bounds what was read, not what was known.** Version control is the best instrument available for this, and it has a limit. Pinning a repository to a state before an answer existed is a checkable fact about what text the system could reach, and that is much better than a promise. It cannot withhold a general idea that the surrounding material teaches anyway. Section 15.9 works through this chapter’s own case, where the instance is genuinely withheld and the class is not.

In practice, report the two separately, and do not quote only the one that flatters the result. A system that knew the class and not the instance is doing something real, just something narrower than the headline would suggest.

**The review burden is real and it grows with throughput.** A loop that produces more proposals produces more things to read, and the same person who was the bottleneck before does the reading. Size this by counting it: minutes of review per accepted change, reported beside the throughput. Section 15.7 charges that time to the loop for exactly this reason. If you plan to run one of these, assume that you have created a reviewing job and ask who is going to do it. The answer is rarely nobody, and is often the person who was already busiest.

**Accountability does not delegate.** That is this book’s position. A regression that reaches users is a person’s, and no amount of automation between the decision and the outcome changes it. The audit trail exists so that the person can answer for it: what was proposed, what it was measured against, what the bar was, who approved it and what the rollback criterion said.

The governance literature is more careful than that. The published practices for governing systems that act treat attributability as something to build toward. They argue that with reliable attribution it could become possible to have reliable accountability. They explicitly decline to fix responsibility in advance across the parties involved, since some harms reach people who never had a chance to identify anybody at all [291]. That same document’s list of practices is a good checklist and maps closely onto table 15.1: constraining what actions are available, requiring approval, setting conservative defaults, making the agent’s activity legible, monitoring automatically, and keeping the thing interruptible.

**Cost is not small and it is not fixed.** Two things dominate the spend: the fan-out at the proposing stage, which is money, and the validation sweeps, which are time. Both scale with how many candidates are entertained. So a configuration choice sets the cost of a loop, not the technology, and a loop that looks cheap is usually one with a narrow search space. Section 15.7 reports what this chapter’s own runs cost. Take the pattern from it, not the total.

One outside report gives a different scale. An engineer running a generator-and-evaluator loop on application development reports a single application costing roughly four hours and a hundred and twenty-four dollars in tokens, with the loop about twenty times more expensive than working without it [256]. That is one practitioner’s report of one project, so treat it as a reference point and not as a rate.

**And a menu is not a discovery.** Anything the loop proposes has to be expressible in the form the harness can act on, so the form limits what can be found. If the mechanism field offers five options, five options is the space. A proposal outside it either arrives as prose that nothing executes or does not arrive. Section 15.4 contains this with a free-text answer collected first and an explicit option for none of these, which is the difference between a menu that can be shown wrong and one that cannot. That is a containment and not a cure. Widening the form is a design decision a person makes, on evidence, between cycles.

**And a note on what dates.** Some of this chapter is meant to last: the argument about proposers, scorers and gates, the authority ladder, the five ways a loop fools itself, and the reasons the productivity question is hard to measure. Those were true before any of this tooling existed, and the older literature in section 15.1 is the evidence for that. The model names, the command-line tools, the costs and the specific numbers are a snapshot of one short stretch of time. They will look dated sooner than anything else in this book. They are kept in tables, captions and the results sections, so that a future reader can see at a glance which parts of the chapter to distrust.

## References

[256] Prithvi Rajasekaran. Harness design for long-running application development. Anthropic Engineering Blog, March 2026. URL <https://www.anthropic.com/engineering/harness-design-long-running-apps>. Published 24 March 2026; accessed 2026-08-25.

[291] Yonadav Shavit, Sandhini Agarwal, Miles Brundage, Steven Adler, Cullen O’Keefe, Rosie Campbell, Teddy Lee, Pamela Mishkin, Tyna Eloundou, Alan Hickey, Katarina Slama, Lama Ahmad, Paul McMillan, Alex Beutel, Alexandre Passos, and David G. Robinson. Practices for governing agentic AI systems. OpenAI white paper, 2023. URL <https://cdn.openai.com/papers/practices-for-governing-agentic-ai-systems.pdf>. No date is printed in the document; see trailer for how 2023 is established. Accessed 2026-08-25.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What the Loop Does Not Fix", Section 15.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-does-not-fix/

```bibtex
@incollection{mohamed2026nvmt-15-8-what-the-loop-does-not-fix,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What the Loop Does Not Fix}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {673--674},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-does-not-fix/}
}
```

## For AI agents

- What this is: Section 15.8 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-does-not-fix/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/what-the-loop-does-not-fix/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
