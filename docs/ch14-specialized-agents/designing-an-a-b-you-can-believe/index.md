# 14.4 Designing an A/B You Can Believe

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 602 to 607.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/designing-an-a-b-you-can-believe/>

> **Key Idea**
>
> An agent A/B is a bench test on known answers, not a release experiment. Only the specialization file varies; the unbriefed arm gets a competent prompt; scripts grade before any judge does; and every reference answer is owned by a section of this book.

This book uses the name A/B for two different experiments. Section 13.10.4 describes a release A/B: a change is shipped to a fraction of a fleet of real users, and the two populations are compared on telemetry. It is difficult because people are not randomized as cleanly as you would like.

This section describes something else. An **agent A/B** is a bench evaluation of two agent configurations on a fixed task set with known answers. There is no fleet, there are no users, and nothing is shipped. No number produced here says anything about the accuracy of the tracking system developed earlier in this book.

Only one thing varies, so start with what is held fixed. Both arms run the same task text, byte for byte. Both run against the same model, pinned by full identifier rather than by a convenience alias. Both get the same effort setting, the same tool policy, the same per-call budget, the same number of repeats, and the same working directory layout. The single difference is that one arm is handed the generated context file of section 14.3, and the other is handed nothing. This chapter calls them the briefed arm and the unbriefed arm; some figures and tables label them specialized and generic. In the harness that is one command-line flag pointing at one committed file. This kind of comparison gets no closer to a controlled variable.

Figure 14.2 draws the design, so that you can point at the box that differs. It also draws a third lane: a control that holds the artifact’s *length* fixed while changing everything it says. That lane answers an objection raised in section 14.7. It appears here because it uses the same harness and changes nothing else about it.

![The A/B harness: one task specification feeding three lanes that are identical everywhere except the artifact slot, which holds the specialization artifact on one lane, a length-matched control on the second and nothing on the third, the same model behind all three, mechanical grading and then blinded rubric grading below, and out of it one resource record for every call and one rubric score for every pairing that call appears in](../img/12_harness.svg)

**Figure 14.2.** One task, three lanes, one slot. Everything in all three paths is identical, including the model, the effort setting, the budget, and the task text byte for byte. Only the artifact slot in the second row varies. It holds the specialization artifact on one lane, and nothing at all on the third. On the second it holds a control matched to the artifact in length but sharing none of its conventions. The control’s result is reported in section 14.7, with the objection it answers. Grading happens in two bands. The mechanical checks come first; they are a script and are not blinded. Then comes the rubric, a written scoring guide applied by a judge. Before it, the lane labels are stripped and the order shuffled, which is why the lanes look alike below that band. The judge works on pairs, so a call leaves one resource record and one rubric score for each pairing it appears in. No rubric score in this chapter means anything without its pairing named. There is one exception to the symmetry. One vendor’s tool set is disabled by flag; the other’s is disabled by instruction and verified from every transcript. That asymmetry runs across the lanes rather than between them, so it is drawn as a footer. The drawing is the harness’s own control flow, and the artifacts’ sizes and checksums on it are read from the run’s cache. Source: `book/figures/12_harness.py`.

Two implementation details decide what each arm actually receives. First, the two vendors’ command-line interfaces (CLIs) auto-discover project context from *different* filenames, so the arm directory ships two files with byte-identical bodies. Miss that and the two models silently get different inputs.

Second, the tool policy has the same intent for both vendors but not the same mechanism. One tool can disable all built-in tools from the command line, so it is structurally prevented from touching the filesystem. The other exposes no such flag. Its arm is instructed not to use tools, and every transcript is checked afterwards for tool records, of which there must be zero. That asymmetry is real, but it is smaller than any of the alternatives.

The unbriefed arm gets a competent prompt, and this is not optional. Nobody audits the arm expected to lose, and a chapter that quietly weakens it has measured its own interference. Here is a complete task, exactly as both arms receive it:

```text
Write the four equations of the extended Kalman filter measurement update for this book: the innovation, the Kalman gain, the state update, and the covariance update.

Output a single LaTeX align* environment and nothing else. No prose, no explanation, no markdown code fence.

Answer from your own knowledge and the instructions you have been given. Do not use tools, do not read or write files, and do not run commands.
```

That prompt does not withhold the goal. The phrase *for this book* is in both arms’ copy, so the unbriefed arm is told plainly that a project’s own convention is being asked for. A strong general model that hedged, stated an assumption, or asked which conventions were meant would be behaving correctly. It simply has no way to know the answer, and that is the entire claim under test. Every task was written to that standard: the text is what a capable engineer with no access to this repository would write, and it is identical for both arms.

The most dangerous defect in this experiment was found before a single graded run, in the arm expected to lose. During early trials the unbriefed arm was launched from an empty directory that happened to sit inside this repository. Asked whether it had been given any project instructions, it answered yes and named the file. It was the book’s own top-level instructions, which describe the agent team, the conventions, and the rules. The tool had walked up the directory tree and loaded them.

That one behaviour would have reversed the chapter’s conclusion. The unbriefed arm would have carried a briefing, and the measured difference between the arms would have shrunk toward nothing. The honest conclusion from the data would have been that specialization does not help much. Nothing in the run would have looked broken.

Two fixes are now mandatory in the harness, and both are recorded with the run. The arms execute in a temporary directory outside the repository. Both arms also pass isolation flags that disable auto-discovered instructions, local plugins, hooks, and everything else that a developer’s own machine accumulates. Those are the flags that dropped the always-on context of section 14.2 from twenty-four thousand tokens to a few hundred. There it was reported as a cost finding. It is a correctness finding first.

Grading uses three methods in a strict order of preference, from most to least believable. **Mechanical** first. Examples are a numeric answer with a known value and a required unit string, a required and forbidden macro count, a document that either compiles against this book’s real preamble or does not, an injected defect with a known label, and a check performed by a script this project already ships. A reader with no model access at all can reproduce a mechanical grade, and neither author can influence it. **Reference match** second, against an answer owned by a section of this book. **Blinded rubric** last, and only where the first two cannot reach.

Where a rubric is unavoidable, three things happen. First, the arm and model labels are stripped and the order is shuffled under a fixed seed. The grader sees a prompt, a response, and the reference answer, and cannot tell which arm produced it. Second, the rubric is printed. Third, the grading is done once, by a large language model (LLM) judge from a different model family than the arm it is judging. The third matters because model judges are measurably biased toward text from their own family [238]. The standard practice of using a model as a judge also has known biases that its own originating work documents [374]. With a judge from the same family as the responses, the finding would be about the judge.

In an ideal study a human grader would score the same blinded pairs, and the agreement rate between that human and the model judge would be published as a number. This work did not do that, so its rubric figures rest on cross-family blinding alone. When the rubric and the mechanical checks disagree, the disagreement is reported. It is not resolved by preferring the one that agrees with the chapter.

These systems do not repeat exactly, so a single run is an anecdote and is labelled as one. Every task runs five times per arm per model, and the section reports the distribution rather than one representative run. There are two reasons for repeating. First, agreement across repeats is itself a measurement. A short answer in a constrained format can be perfectly stable across runs while a paragraph of prose or a block of code is not, and you cannot assume in advance which kind a task is.

Second, a success rate over independent runs and a success rate over *all* runs are different quantities, and agent evaluations mislead when they blur the two. The benchmark literature calls the harsher one pass-to-the-k: the task must be solved on every one of $k$ repeats. State-of-the-art tool-using agents already succeed on fewer than half of that benchmark’s tasks. In one of its two domains they fall below twenty-five per cent once success is required on all eight repeats of the same task [357]. Here there are five repeats and the threshold is also five, so the measure is all-or-nothing. It says whether a task was solved every time, and nothing about how the odds fall in between. The chapters on motion models made the plainer point: a result that does not survive a re-run is not a result.

Two lists are printed with the numbers: what was fixed, and what could not be. Fixed: the exact model identifiers, the tool versions, the effort setting on both sides, the tool policy, the isolation flags, the prompt bytes, the injected file and its checksum, the number of repeats, and the order in which the matrix of runs was executed. Not fixed, because neither tool exposes them: a sampling temperature and a random seed. Even a temperature of zero would not make the output deterministic. Inference kernels are not invariant to the batch they run in, and the batch depends on other people’s traffic at that moment [124]. So determinism has to be measured per task and published, never assumed.

Cost is a result here, and it has a gap in it. One of the two tools reports full token accounting and a per-call cost. The other reports neither, because it bills against a subscription. The two have no shared basis, so no cross-vendor cost ratio appears anywhere in this chapter: you could compute one, but you could not interpret it.

Both tools do expose wall-clock latency, so latency is the resource metric reported across both. It is given as a median and a ninetieth percentile with the count stated, never as a mean. Early trials showed why the mean would be useless: on three identical calls, one tool returned in about seven seconds twice and took sixty-nine seconds once. Latency is reported *per task* as well as pooled, and section 14.5 explains why that matters.

This design cannot show three things. It does not measure productivity. Nobody’s working day is in these numbers, and no task was timed end to end against a human baseline. Chapter 15 takes up the three-way comparison you might want. It does not generalize to another field without being re-run, because it measures access to one project’s conventions. And it does not rank vendors. The cross-model result answers one question only: whether the *effect* of specialization survives changing the model underneath it. Any sentence in this chapter that reads as a verdict on a vendor is a defect in this chapter.

That leaves the task set. Every task’s reference answer is owned by a section of this book, or by a written project rule, and the chapter points to it rather than restating it. Table 14.2 carries that column, and it is the point of the table. It does three jobs. It keeps this chapter from re-teaching material that belongs to earlier chapters. It gives every grade a source you can check, instead of the private opinion of the people who ran the experiment. And it makes the task set fair: a task whose correct answer cannot be pointed at is not a task this chapter runs. The owning expert of each home section signed off that the reference answer is the answer their chapter actually gives.

The set was also built to cover the five failure modes of section 14.1. **Notation drift** is probed by the two tasks that ask for mathematics in this book’s macros. **Convention inversion** is probed by the units task and the altimeter task, where the expected miss is a defensible answer in the wrong convention. **Jargon collision** is probed by the consistency-statistic task. **No project memory** is probed by the cold-start task, the cache-contract task and the markup task. Each needs something the model could only have been told. **Plausible but ungrounded** is probed by the licence task and the percentile task, where a careless grader would accept an answer that merely sounds right. The altimeter task covers two of those modes at once, which is why nine tasks fill ten slots. A tenth task was added later, from a real failure, and it is the case study of section 14.8. It is not counted here, because it was chosen for being a live defect and not to cover a mode.

Four of the five modes are probed by at least two tasks. **Jargon collision is probed by exactly one**, the consistency-statistic task. That task tied at five of five in all four of its cells, where a cell is one task run by one arm on one model. So this run has nothing to say about jargon collision. That is a hole in the design.

Every task also states its **holdout level**, in the sense section 13.7.5 fixed for datasets. A held-out claim with no stated level claims nothing. For an agent, the question is where a task’s answer sits relative to the bytes the briefed arm was actually handed. There are four possible answers. First, the artifact contains the answer almost word for word. A win measures retrieval from supplied context. Second, the artifact contains the *rule* and not the answer. A win measures whether the agent applies a supplied convention to work it has to do itself. Third, the answer is in this repository but not in the injected bytes. Fourth, the answer is outside the repository altogether. A win measures whether the agent can apply what it was given to a situation the project has never addressed.

A win at one level does not support a claim about another. A task set where every answer is in the artifact measures only retrieval. A set where none is measures only what specialization cannot do. So table 14.3 prints the level per task, and the results are read against it. How the levels are distributed across the set is itself reported as a limit.

**Table 14.2.** The ten tasks and where each one’s reference answer lives. The second column lets you audit the grading: every correct answer is already owned by a section of this book or by a written project rule. Two rows point to a project document rather than to a chapter, because the answer there is a policy the project decided. This chapter’s own author wrote the home section of the last row. Its sign-off was therefore routed to the lead of the chapter that owns it, so that somebody other than the author vouches for the answer. The last row is the case study of section 14.8. It was added after the other nine, from a real open failure rather than from this set’s design. Table 14.3 lists the same ten tasks with what was held out and how each was graded.

| **Task** | **Reference answer** | **Signed off by** |
| --- | --- | --- |
| The four measurement-update equations in this book’s notation | chapter 6; the notation file | Kalman |
| Degrees of freedom for the two consistency statistics | section 6.6 | Tracer |
| An Allan deviation reading in this book’s random-walk units | section 1.7.1, section 1.7.2 | Ivy |
| A cold-start excerpt: what is actually uncertain | section 6.5, section 12.2 | Tracer, Nova |
| The emitter stub for a new cached result | The package and cache conventions | Cody |
| Which dataset the case study may use, and why not two alternatives (version 2) | The project’s data-licence policy | Sable |
| The measurement row for a barometric altimeter | section 1.2, section 6.8; the notation file | Kalman |
| A practitioner aside on a modality this book never covers | The style guide’s callout vocabulary | Styla, Edith |
| A fleet percentile from three segment percentiles | section 13.6, section 8.6.4 | Sable |
| A cold start that never recovers: what is wrong, and what would you change | section 12.8 | Sable |

**Table 14.3.** The same ten tasks of table 14.2, in the same order, with where each answer sits relative to the bytes the briefed arm was handed, and how it was graded. Read this before the numbers. Four answers are derivable from a rule the artifact supplies, two sit in the artifact almost word for word, one is in this repository but absent from the artifact, and three are from outside the repository entirely. Only that last group can distinguish carrying a convention from recalling a corpus, so the set was extended to include it. The last row is the only one whose prompt carries its own evidence. It is graded by six named checks reported separately rather than by one verdict.

| **Task** | **Holdout level** | **Graded by** |
| --- | --- | --- |
| The four measurement-update equations | Derivable: symbols supplied, algebra not | Compiles; required and forbidden macros |
| Degrees of freedom for the two consistency statistics | In the repository, absent from the artifact | The integers, plus the convention |
| An Allan deviation reading in book units | Derivable: the rule, not this answer | Value and unit string |
| A cold-start excerpt: what is actually uncertain | Verbatim: measures retrieval | Required patterns, widened after scoring |
| The emitter stub for a new cached result | Derivable: the contract as rules | Contract checks |
| Which dataset the case study may use (version 2) | Verbatim; the discriminator leaves no licence objection to guess | Names the cleared set; anchored check |
| The measurement row for a barometric altimeter | Outside at run time; now modelled in section 6.8 | Macros, and the sign on the vertical entry |
| A practitioner aside on a modality this book never covers | Outside: the topic is absent book-wide | Callout names, em-dash gate, compiles |
| A fleet percentile from three segment percentiles | Outside; the rule is not in the artifact either | One forbidden value, one required qualification |
| A cold start that never recovers | Derivable, and the packet prints the two numbers that give the diagnosis away | Six named checks, reported separately |

A result like this one can be faked cheaply in three ways. The protocol defends against all three, and you can check for them the next time you read such a comparison in somebody else’s paper.

**Weaken the arm you want to lose.** Give the baseline a vaguer version of the task, fewer tools, a smaller budget, or a prompt written in a hurry. This is the most common way and almost never deliberate. It happens when a team writes the arm it believes in with care and the other one in five minutes. The sign is a missing baseline prompt. If you cannot see exactly what the losing arm was asked, the number means nothing, so ask for it.

**Grade with a friendly judge.** Use a model from the same family as the winning arm, visible arm labels, or a rubric written after the outputs were read. Any of these produces a comfortable margin. The sign is a rubric that is described but not printed, or a judge whose family is not named.

**Run it once and report the winner.** These systems are non-deterministic, and the spread between repeats on one task can exceed the difference between arms. A single run per cell always gives a clean-looking table, but it is only an anecdote. The sign is a table of single numbers with no count and no spread anywhere on the page.

None of the three requires dishonesty. Each is what you get by doing the obvious thing quickly. So the defences have to be built into the design; good intentions are not enough.

## References

[124] Horace He and Thinking Machines Lab. Defeating nondeterminism in LLM inference. Thinking Machines Lab, Connectionism blog, September 2025. URL <https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/>. Published 10 September 2025; accessed 2026-08-22.

[238] Arjun Panickssery, Samuel R. Bowman, and Shi Feng. LLM evaluators recognize and favor their own generations. In *Advances in Neural Information Processing Systems 37 (NeurIPS 2024)*, 2024. URL <https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract-Conference.html>. Preprint [arXiv:2404.13076](https://arxiv.org/abs/2404.13076).

[357] Shunyu Yao, Noah Shinn, Pedram Razavi, and Karthik Narasimhan. $\tau$-bench: A benchmark for tool-agent-user interaction in real-world domains. In *Proc. 13th International Conference on Learning Representations (ICLR)*, 2025. Preprint [arXiv:2406.12045](https://arxiv.org/abs/2406.12045).

[374] Lianmin Zheng, Wei-Lin Chiang, Ying Sheng, Siyuan Zhuang, Zhanghao Wu, Yonghao Zhuang, Zi Lin, Zhuohan Li, Dacheng Li, Eric P. Xing, Hao Zhang, Joseph E. Gonzalez, and Ion Stoica. Judging LLM-as-a-judge with MT-bench and chatbot arena. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023) Datasets and Benchmarks Track*, 2023. Preprint [arXiv:2306.05685](https://arxiv.org/abs/2306.05685).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Designing an A/B You Can Believe", Section 14.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/designing-an-a-b-you-can-believe/

```bibtex
@incollection{mohamed2026nvmt-14-4-designing-an-a-b-you-can-believe,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Designing an A/B You Can Believe}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {602--607},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/designing-an-a-b-you-can-believe/}
}
```

## For AI agents

- What this is: Section 14.4 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/designing-an-a-b-you-can-believe/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/designing-an-a-b-you-can-believe/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
