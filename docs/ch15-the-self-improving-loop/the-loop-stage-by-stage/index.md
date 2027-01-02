# 15.2 The Loop, Stage by Stage

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 644 to 647.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/the-loop-stage-by-stage/>

> **Key Idea**
>
> The loop is the production cycle you already know, with a named actor on every stage. At each stage ask who owns it, what an agent adds that a script cannot, and what a mistake there costs.

The loop this chapter builds is not a new cycle. It is the cycle of chapter 13 with an actor on every stage. So this section walks the stages you already know and says, at each one, what changes when something other than a person performs it. Figure 15.1 draws that walk: the same six stages, each marked with who acts on it. The two stages a person holds are ringed off from the four the loop acts on. The third question below decides which stages end up inside those rings, not the second.

> **Definition: Self-improving loop**
>
> A **self-improving loop** is the production cycle of chapter 13 with a named actor on every stage, each acting under a stated authority. Agents act where an agent adds something a script cannot, and scripts act where it does not. A person holds the rungs that are not delegated.
>
> The loop is defined by *who acts and under what authority*, not by capability. Chapter 14’s specialized agent is defined by its artifacts, a different axis. Nothing here says unattended: a loop whose rungs are all held is still a loop.

You can build a loop out of entirely generic agents, and you can give a highly specialized agent no authority at all. This chapter varies autonomy and holds specialization fixed. The previous chapter did the opposite.

Ask three questions at each stage. Which section of chapter 13 owns the stage, so that this chapter can point instead of repeating? What can an agent do there that a script cannot? Sometimes the honest answer is nothing. And what does the stage cost when it goes wrong? That cost, not the actor’s competence, decides how much authority the stage gets.

**Observe.** Section 13.3 owns it. An agent adds nothing here, which is exactly why this is the most useful stage in the walk. Aggregating session records into fleet statistics is arithmetic over a fixed schema, and it runs on every session. A language model reading raw telemetry would be slower, more expensive and less reliable than the code that already does it. When this stage is wrong the cost is one cycle of latency, and the next cycle catches it.

**Detect the gap.** Section 13.6 owns the statistics, and section 13.10.1 owns the order in which a fired signal is worked. A gate that fires is a threshold with a named response and an owner, and that is still a script. What an agent adds comes one step later, and it is real. A fired statistic is usually consistent with several explanations. Naming them, and then naming the one extra measurement that would separate them, is reasoning, not arithmetic. A detector that emits only an alarm hands the next stage a problem. A detector that also names the two explanations it cannot yet distinguish hands over a plan.

False alarms here cost the loop’s budget, and they are visible. Missed detections cost nothing visible at all. That is why this stage is measured against held-out failures and not against its own alert count.

**Collect against it.** Section 13.7 owns the practice. Here the agent turns a fired signal into a self-contained failure packet: the evidence, the span it covers, the configuration that produced it, and nothing else. Chapter 14 built exactly that artifact by hand. It also established a rule that still holds in this chapter: the packet carries no analyst labels. A packet that includes somebody’s diagnosis measures whether the next stage can read, not whether it can reason. Getting this stage wrong is the least noticeable way to fake a result in the whole loop, and the fake result looks like success.

**Version the dataset.** Section 13.7.4 owns it, and section 13.7.5 owns the level at which anything is held out. At this stage the right answer is that the actor must not act. The scorer depends on the corpus, so a loop permitted to change the corpus is permitted to change its own score. It will do so without intending anything. The cost of being wrong here is unbounded and silent: every number downstream stays internally consistent and stops meaning what it says. Section 15.5 treats this as one of the five ways a loop fools itself. Section 15.3 treats it as an authority the loop simply does not have.

**Change the system.** Section 13.10 owns the week-to-week version of this stage as people run it. This is the stage where the loop is most useful. It also has internal structure, so chapter 14 looked at it closely and named four steps as a contract: detect, propose, validate, gate. Those four are this stage plus the one before it.

Propose is where parallelism is supposed to buy something a person cannot buy, and it gets its own section (section 15.4). Validate is a deterministic script over ground truth the proposer never sees, and it is not negotiable. Gate is where a validated change is measured against a bar written down in advance.

The gate is an A/B comparison, and that term needs care, because this chapter has three comparisons that are easy to confuse. The *release A/B* of section 13.10.4 is run on a fleet of users to decide whether a build ships. The *bench A/B* of section 14.4 compares two agent configurations over a fixed task set. From here on this chapter always names which one it means. The three-way comparison in section 15.7 is a third thing again and is never called an A/B at all.

**Ship.** Section 13.2 owns staged rollout, and section 13.10.4 owns the gate that guards it. An agent can do almost all of the work of this stage. It can assemble the release record and name the frozen grader and corpus version the change was validated against. It can write the rollback criterion before the outcome is known, which is when a rollback criterion is worth anything.

What it does not do is authorise. This is the only stage whose cost, when it goes wrong, is paid by somebody who did not choose to be in the experiment. That asymmetry, not any judgement about competence, is why a person holds the rung (section 15.3).

## 15.2.1 What the Loop Is Made Of

> **Key Idea**
>
> The worker is the previous chapter’s specialized agent, unchanged. Around it sit a harness, an artifact store and the project’s own gates. Most loop failures are harness failures, and the harness is the part you control.

The walk says what happens. It does not say what you would build. Here is the parts list for the smallest useful version.

The worker is chapter 14’s specialized agent, unchanged: a general model wrapped in the project’s conventions, its memory and its scoped tools (section 14.2, section 14.2.1). Three things are added around it. The first is a harness: the program that decides what the agent is invoked on, what it is handed, where its output lands, and what happens next. The second is an artifact store, which in practice is the repository itself plus a directory with one record per call.

The third is the gates, which are the project’s own scripts, and this part matters most. A loop whose gates were written for the loop is grading its own homework. A loop whose gates are the ones a person also has to satisfy is held to the project’s own standard.

The published guidance on running agents for long stretches agrees on a small number of rules. They are cheap, and breaking them is how most of these systems fail. One pattern splits the work between an initializer, which sets the environment up once, and a worker, which makes incremental progress every session. Keep the state in the repository, not in the model’s context, so that a session can die at any point and the next one picks up from the git log and a progress file. Work one unit at a time. Require the agent to verify its own work before marking it done. Never let it edit the tests to make that verification pass. The guidance calls it unacceptable to remove or edit tests, because doing so can leave functionality missing or broken.

The failure modes it names are the reason for the rules. The agent declares victory too early. It leaves the environment with bugs or undocumented progress. It marks work done prematurely. And it burns time each session working out how to run the thing at all [358].

A second report came from the same vendor a year later, by a different engineer. It describes building a generator and an evaluator that score each other’s work, then a three-part system of planner, generator and evaluator. Completion criteria were fixed before implementation, not after. Then a more capable model shipped, and part of the scaffolding was removed as no longer earning its place [256]. That is the clearest published example of a point this chapter keeps making. The harness goes out of date and shrinks as the models improve, while the argument around it survives. The same report names a failure mode this book had not seen written down: agents wrap up prematurely as they approach what they believe is their context limit.

This book’s own agent system follows every one of those rules. It did not learn them by reading the guidance. It learned them by failing. The shared status board exists because context does not survive a session. Every agent lands its work on disk in resumable units, because a spend limit killed three runs mid-task and the disk was the only thing left. Every written artifact has exactly one named owner, because two agents wrote the same cache in the same second. The lesson applies even if you never write a book with a team of agents: **most loop failures are harness failures**, not model failures, and the harness is the part you control completely.

The harness behind this chapter is built the same way. One file per stage does the work. The four modules worth reading first are about restraint, not about work. One hashes the grader and its interpreters before any candidate exists. One decides what a candidate is forbidden to touch. One holds the rungs. One keeps the whole thing in a worktree it cannot commit from.

By design, no single command runs a cycle. A cycle is run stage by stage: freeze, propose, validate, gate, judge. The stages that spend money and the stages that decide verdicts are separate commands, so that neither can be started by accident while reaching for the other. The code enforces that separation: the proposing stage refuses to run without an explicit go flag, a verified freeze, and a person admitting the candidates. If you want to see a cycle’s plan without spending anything, the proposing stage takes a dry run:

```text
python3 book/code/ch13/loop/propose.py --cycle w1-001 --k 8
    --repeats 5 --dry-run
```

It prints the hashes of the packet, the briefing, the registry and the prompt, and the plan it would execute, and it stops there.

> **Code Pointer: The loop, as eleven small modules**
>
> The harness is `book/code/ch13/loop/`. Stages: `detect.py` runs the gate battery, `propose.py` fans out to the models, `validate.py` runs the sweep, `gate.py` applies the frozen bar, and `gate_judge.py` holds the blinded judge this cycle declined to spend. Restraint: `freeze.py`, `surface.py`, `authority.py`, `sandbox.py`.

![A ring of six stage blocks, in the same positions as the production assessment loop diagram in the Production Assessment chapter, with one block at the bottom centre for the tracked system. Reading around the ring the stages are ship, observe, detect the gap, collect against it, version the dataset, change the system. Each block carries three lines: the stage name, the section of the Production Assessment chapter that owns it, and a small coloured chip naming who acts on it. The chips are gray for a script, amber for an agent, and coral for a person; ship reads person; observe reads script, no agent; detect the gap reads script and agent; collect against it reads agent, reviewed; version the dataset reads person, only; change the system reads agent and scripts. Two blocks, ship and version the dataset, each sit inside their own dashed coral outline; one outline is tagged the authority boundary and the other, around the shipping stage, is tagged no automated path. Seven arrows run the cycle and cross those outlines four times. Two further coral arrows enter from above the ring, one labelled you steer, is this finding worth a cycle, pointing into detect the gap, and one labelled you correct, refuse a candidate, override a gate, pointing into change the system. A key in the empty centre of the ring glosses the three chip colours, counts four stages the loop acts on against two a person holds, and says that inside a dashed outline a person decides.](../img/13_loop.svg)

**Figure 15.1.** The same cycle as fig. 13.1, with one addition. Under the section of chapter 13 that owns it, every stage now carries a second mark naming who acts on it. Four of the six are marked for the loop, which acts on them on its own evidence. The other two, *ship* and *version the dataset*, each sit inside their own dashed outline. The shipping outline is tagged *no automated path*, and the dataset-versioning outline is tagged *the authority boundary*. Inside either one, a person decides. They are authority boundaries and not capability boundaries. Table 15.1 gives the reason each rung is held, which is always what a mistake there costs to undo. Release is inside the shipping outline: no arrow reaches the running system without passing through it. The tracked system is one block for the same reason it is one block in fig. 13.1. Source: `book/figures/13_loop.py`.

## References

[256] Prithvi Rajasekaran. Harness design for long-running application development. Anthropic Engineering Blog, March 2026. URL <https://www.anthropic.com/engineering/harness-design-long-running-apps>. Published 24 March 2026; accessed 2026-08-25.

[358] Justin Young. Effective harnesses for long-running agents. Anthropic Engineering Blog, November 2025. URL <https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents>. Published 26 November 2025; accessed 2026-08-25.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Loop, Stage by Stage", Section 15.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/the-loop-stage-by-stage/

```bibtex
@incollection{mohamed2026nvmt-15-2-the-loop-stage-by-stage,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Loop, Stage by Stage}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {644--647},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/the-loop-stage-by-stage/}
}
```

## For AI agents

- What this is: Section 15.2 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/the-loop-stage-by-stage/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/the-loop-stage-by-stage/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
