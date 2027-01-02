# Chapter 15. The Self-Improving Loop: An Actor on Every Stage, a Human on Top

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 640 to 687.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/>

How to let agents propose improvements to a tracker while a fixed test decides what ships. Follows five candidate repairs for one real fault. Four cured it, and none passed the release gate.

[PDF, 48 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch15-the-self-improving-loop.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · A candidate recovered failed starts but failed the 60-second regression check. A second candidate that changed nothing failed the recovery and tail-improvement checks. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

> **Key Idea**
>
> A self-improving loop is a proposer, an automatic scorer and a gate. Agents make better proposers, not better scorers, and the scorer decides whether any of it works. A person stays on top, and nothing in this chapter shipped.

You have built the system in the sensor and tracking chapters of this book, and you have improved it perhaps forty times. Every improvement ran the same cycle by hand. Something in the telemetry looked wrong. You formed a hypothesis about why. You changed a parameter, a model or a threshold. You re-ran the corpus, read the result, and decided whether to keep the change. That cycle is the subject of chapter 13. This chapter assumes you know its stages well enough that naming one is enough.

Chapter 14 made one step of that cycle cheaper. It put an agent that knows your conventions next to you while you diagnosed a problem, and it measured what the conventions were worth. The agent still answered a question you asked, and you still carried every file from one stage to the next. This chapter asks what happens to the cycle itself when something else does the carrying.

The answer is narrower than the phrase self-improving usually promises. A self-improving loop is three things: a proposer, an automatic scorer, and a gate. The proposer suggests changes. The scorer says whether a change is better, without a person in the way. The gate decides what happens to a change that scores well.

An agent is a new kind of proposer, and a good one. It is not a new kind of scorer, and the scorer decides whether any of this works. The teams whose systems have made this arrangement pay say so themselves. One of the most capable published systems describes its reach in terms of the scorer, not the proposer: it can be applied to any problem whose solution can be described as an algorithm and automatically verified [105]. Read that as a limit, because it is one.

The good news is that you have built a scorer alongside the tracker, which is why this chapter belongs in this book and not in a book about agents. The scorer is the percentile and long-tail discipline of section 6.6 and the consistency statistics. It is the assessment battery of section 8.6.2 and the report discipline of section 8.6.4. It is the initial-condition sweep of chapter 12, and the telemetry and holdout levels of chapter 13. A loop is exactly as good as that scorer, and no better.

So the claim here is not that a system improves itself while you sleep. This chapter will not use the word autonomous about anything it built, because both the arrangement it describes and the arrangement it ran have a person on top. That person steers, corrects, and holds the authorities that were never delegated.

The engineering form of that arrangement is an authority ladder, ordered by how expensive a change is to undo. The top rung is the one where a change reaches a user, and it stays with the person (section 15.3). Keeping it there says nothing about what the loop is capable of. It says who answers for the result.

Here is how it comes out. Five candidate repairs were eventually proposed for the failure this chapter works on. They came from two different methods: two from a loop of agents and three from a numerical tuner fifty years older. A single agent working alone reached one of the loop’s two again and nothing new. Four of the five cured the failure they were aimed at. The fifth made it nearly universal: it took a sweep with eight bad starts to seventy-one.

None of the five cleared the bar, which had been written down and hashed before this comparison produced its first candidate. One of the five repeats the repair the previous chapter shipped by hand, and it failed too. Nothing in this chapter shipped. What you get in return is the only kind of confidence worth having here: the scorer in this loop was demonstrably able to say no.

A later re-evaluation recomputed one diagnostic from the full position–velocity covariance, which section 15.9 explains. All five still fail under the original thresholds. It revisited the existing candidates and left the original searches and decisions intact.

None of this is new. Long before anything could write code, this book’s own field was building systems that propose a change to themselves, score it automatically, and keep it if the score improves. The literature that built them also worked out the ways they fool themselves. The chapter starts there.

## Sections

- [15.1 Self-Improving Systems Predate Agents](self-improving-systems-predate-agents/index.md), p. 642
- [15.2 The Loop, Stage by Stage](the-loop-stage-by-stage/index.md), p. 644
- [15.3 Who Is Allowed to Change What](who-is-allowed-to-change-what/index.md), p. 648
- [15.4 Proposals in Parallel, and How They Are Triaged](proposals-in-parallel-and-how-they-are-triaged/index.md), p. 652
- [15.5 How a Loop Fools Itself](how-a-loop-fools-itself/index.md), p. 655
- [15.6 What the Loop Actually Produced](what-the-loop-actually-produced/index.md), p. 660
- [15.7 Three Ways to Get the Same Work Done](three-ways-to-get-the-same-work-done/index.md), p. 668
- [15.8 What the Loop Does Not Fix](what-the-loop-does-not-fix/index.md), p. 673
- [15.9 Case Study: The Same Failure, Run by the Loop](case-study/index.md), p. 675
- [15.10 Takeaways](takeaways/index.md), p. 685

## References

[105] Google DeepMind. AlphaEvolve: A Gemini-powered coding agent for designing advanced algorithms. Google DeepMind blog, May 2025. URL <https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/>. Published 14 May 2025; accessed 2026-08-25. Companion white paper linked from the post.

[All 380 references of the book](../references/index.md)

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "The Self-Improving Loop: An Actor on Every Stage, a Human on Top", Chapter 15 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/

```bibtex
@incollection{mohamed2026nvmt-the-self-improving-loop,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Self-Improving Loop: An Actor on Every Stage, a Human on Top}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {640--687},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/}
}
```

## For AI agents

- What this is: The opening page of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
