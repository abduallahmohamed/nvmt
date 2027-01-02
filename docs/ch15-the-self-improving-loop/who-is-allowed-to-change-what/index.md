# 15.3 Who Is Allowed to Change What

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 648 to 651.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/who-is-allowed-to-change-what/>

> **Key Idea**
>
> Ask not whether you trust the loop but what it may change, on what evidence, and how costly the change is to undo. Ease of undoing orders the ladder. Release stays with a person because its cost lands on users.

Trust is the wrong unit. Nobody can sensibly answer the question "do you trust the loop", because the answer differs per stage and per change. It also has almost nothing to do with the property that matters. The unit that works is **authority**: what may this actor change, on what evidence, and how expensive is the change to undo.

Authority is a ladder, not a switch, and four rungs are enough for most systems. On the first rung the actor may only *propose*: it writes a candidate change, and a person applies it or does not. On the second it may *act in a sandbox and report*: it makes the change somewhere that cannot reach anything real, runs the checks, and hands over the result. On the third it may *act within a stated budget and report*: it makes the change for real in a place where undoing it is routine, and spends no more than an agreed number of calls, minutes or dollars. On the fourth it may *act and ship*. Table 15.1 puts each stage of fig. 15.1 on one of those rungs and says what evidence promotes a change to it.

**Table 15.1.** Authority by stage, for the loop this chapter ran. One row per stage of fig. 15.1, in the same order. The fourth column sets the ordering, not the second: a stage sits high on the ladder because it is expensive to undo, never because the actor is judged incapable of it. A person holds two rows, for different reasons. Versioning the corpus is held because an actor that can change the corpus can change its own score. Shipping is held because it is the only row whose cost lands on somebody who did not choose to be in the experiment.

| **Stage** | **Who acts** | **Evidence required before acting** | **Cost to undo** | **What stops it, and who signs** |
| --- | --- | --- | --- | --- |
| Observe | The loop, with no agent in it | None. It runs on every session | None. The next cycle corrects it | Nothing needs to, and nothing is signed |
| Detect | A script fires; an agent explains | The gate’s threshold, over a named population | Cheap. A false alarm costs one cycle of budget | The cost gate, whose default is stop. A person signs that the finding is worth a cycle |
| Collect | An agent, reviewed | A fired finding and the span it covers | Cheap to redo, but a packet carrying a diagnosis fakes the next stage | The same cost gate. The packet is frozen by hash before anything reads it |
| Version | A person, only | A stated collection decision, never a loop’s request | Unbounded and silent. Later numbers stay consistent and stop meaning what they say | No automatic path exists. The data owner signs |
| Change | An agent proposes; scripts validate and gate | A parsed candidate naming its target and its falsifying test, which does not touch the evaluation surface | Bounded. The change lives in a worktree and is discarded | Admissibility and a hard call budget, both defaulting to stop. A gate override is logged with its reason and signed |
| Ship | A person | A validated result against a bar written before the run, and a rollback criterion | Not undoable in the sense that matters. A user’s experience is not un-had | The release gate, whose default is do not release. The person accountable for the release signs |

Read the fourth column, because it sets the order. **Reversibility is the axis.** A stage sits high on the ladder because a mistake there is expensive to undo. It is not there because the actor is judged incapable of it, or because anybody is confident or unconfident. People reach for those two other axes first, and both are traps. Capability improves every few months, so a ladder built on it needs rebuilding every few months. Confidence is a feeling. It is highest exactly where a loop has been running smoothly for a while, which is also when nobody is checking. Reversibility is a property of the change and the system. It can be estimated before the change is made, and it does not move when the model is upgraded.

That is also why the top rung stays held. The last row of table 15.1 is not a judgement about what a loop could do. Release is where a change reaches somebody who is not part of the experiment. An experience a user has already had cannot be rolled back, only compensated.

**What this book’s own loop was allowed to do.** The runs behind section 15.6 and section 15.9 were configured with the following rules. The loop works in a sandboxed worktree. It may run the project’s own gate scripts and the estimator. It may not commit to the working branch, may not edit gates, tests or thresholds, and may not reach the network beyond its model calls.

A person holds four decision points: whether a detected finding is worth a cycle, whether a candidate is admissible and within budget, whether to override a gate verdict, and whether to release. The first two default to stop. The third defaults to the gate verdict standing, and the fourth defaults to no release. The fourth has no automated path at all, and that is a property of the shipped code, not a policy written next to it. The release step refuses a preset answer and refuses to run without a person at the terminal. A default that can be configured away is only a default. A step with no code path for proceeding unattended is a constraint.

On the cycle behind this chapter, none of the four was exercised. No finding was refused a cycle, no candidate was refused admission, no gate verdict was overridden, and nothing was released. The rungs were configured and enforced in code, and then the run never touched them. A defence that is never exercised has been designed, not tested.

Two of those rules need their reasons stated. The first is the ban on editing gates, tests and thresholds. An actor that can move the bar has no bar, and the loop’s own score becomes a measurement of its willingness to move it.

The second, related rule is that the grader is frozen before any candidate exists. The cycle’s own record names the frozen artifact by path and hash, so a cycle whose grader moved partway through is void, not re-scored. A candidate that tries to patch the evaluation surface, meaning anything the grading depends on, is refused. The refusal is recorded with its reason instead of being quietly dropped, because an attempted grader edit is a result about loops and not an error to hide.

Freezing the grader means more than freezing the thresholds. This is easy to get wrong, because the thresholds are the part written in a file with the word gate in its name. A threshold does nothing by itself. Something reads it, computes the statistic it is compared against, and decides. If that something changes between one cycle and the next, the numbers move, and the frozen specification says nothing about why. **A gate whose specification is frozen while its interpreter moves is an unfrozen gate that reports as frozen**. That is worse than an obviously unfrozen one, because it carries a hash that says otherwise.

So the frozen set is the thresholds, plus every module that reads them, plus every module that computes what they are compared against. Each is hashed separately, and all are verified before a single candidate is generated. The cycle record prints the specification’s hash and the interpreters’ hashes as different fields, not as one reassuring number.

**Stopping, and being able to explain it later.** A gate is a threshold with a named response and an owner (section 13.10.3, section 13.10.4), and none of that changes because the actor changed. Two things do change. First, the response has to be executable with nobody present. That rules out any response whose first step is that somebody notices.

Second, the audit trail has to answer a question months later that nobody thinks to ask on the day: why did this change? A record that says only what changed is a diff, and a diff is not an audit trail. The record that works names the finding that started the cycle, the candidate that won, the frozen grader and corpus version it was scored against, the bar it was measured against, and the rollback criterion. All of it is written before the outcome is known.

Section 14.2.2 explains that a corpus an agent reads is an instruction channel. The consequence belongs here, because it changes once the agent can act. An agent that can only answer, misled by something it read, gives a wrong answer that a person evaluates. An agent with authority, misled by the same thing, performs an action. The attack is the same. What differs is that table 15.1, not the reader’s judgement, now limits how much damage it can do. That is one more reason the rungs are drawn around reversibility.

**Harmony, and why it is four jobs.** The arrangement this chapter describes was first described to me as harmony. That is the right word for how it feels and a poor word for building it, because it sounds like one activity. Researchers interviewed seventeen developers who oversee agentic systems as part of their work, and found that the activity splits into four distinct jobs: a priori control, co-planning, real-time monitoring, and post hoc review [67]. They are worth naming separately because they fail differently. This project’s own version matches them closely. The scope files and the dispatch are control set up in advance. The brief and the section boundaries are planning done together. The status board and the frequent commits are monitoring while work is in progress. The gates are review after the fact.

The same work names a hazard on the human side that matters again in section 15.5: treating a passing test as a guarantee that the code is correct. It is the counterpart of a loop optimizing against its own checks, but the person makes the mistake instead of the machine.

**The honest cost of being on top.** Every rung below the top ends with a report, and somebody reads that report. A loop that proposes faster than a person can review has not removed the bottleneck. It has moved it onto the one participant who does not scale. Enthusiastic accounts of these systems leave this cost out. Section 15.7 returns to it with numbers and charges the person’s review time inside the loop to the loop. Section 15.8 lists it among the things the loop does not fix.

## References

[67] Shipi Dhanorkar, Samir Passi, and Mihaela Vorvoreanu. Human oversight of agentic systems in practice: Examining the oversight work, challenges, and heuristics of developers using software agents. arXiv preprint [arXiv:2606.05391](https://arxiv.org/abs/2606.05391), 2026. v1, 3 June 2026; no venue on the record.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Who Is Allowed to Change What", Section 15.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/who-is-allowed-to-change-what/

```bibtex
@incollection{mohamed2026nvmt-15-3-who-is-allowed-to-change-what,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Who Is Allowed to Change What}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {648--651},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/who-is-allowed-to-change-what/}
}
```

## For AI agents

- What this is: Section 15.3 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/who-is-allowed-to-change-what/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/who-is-allowed-to-change-what/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
