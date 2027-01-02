# 14.6 Personas: A Development History as a Consultant

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 619 to 621.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/personas/>

> **Key Idea**
>
> This section is an idea and an artifact, not a measurement. A persona is a checklist of one engineer’s recurring objections, each traceable to something on disk, which an agent consults rather than imitates. It remembers past mistakes; it does not know facts.

Nothing in this section was measured. No third arm was run for it, and no number anywhere in this chapter comes from what follows. Do not let the measured results around it lend it their authority.

The evidence for the idea is ordinary experience rather than a study. A development history is a record of how a specific engineer solved problems in a specific field. Commits, review comments, design notes, rulings, and post-mortems carry judgment that no general corpus contains. They are about this system, and they were written by somebody who paid for being wrong about it. The mistakes are the valuable part. A general model can tell you what a holdout is. Only the history knows that this project once reversed a verdict because a holdout was split at the wrong level, and that the person who found it now asks about the level before reading the number. Put that into a form an agent can consult, and you have a reviewer with a memory of your own project’s mistakes.

A persona is a *consultant* the agent queries, not a *mask* the agent wears. Querying a checklist of recurring objections is useful, and you can inspect it. Imitating a named person’s voice is a different and worse idea. It produces text that sounds like somebody’s judgment without being it. The more convincing the imitation, the harder it is for a reader to discount it as a machine’s opinion.

> **Definition: Persona**
>
> A **persona** is a distillation of a specific engineer’s development history, consulted by an agent for judgment calls: the recurring objections that person actually raised, each one traceable to a commit, a review, or a written rule.
>
> A role file (section 14.2) says what the agent does and what it may touch. A persona says how a particular engineer decided, and why. It is a consultant rather than a mask: it is queried for objections, not worn as a voice.

The published evidence on personas is mixed.

A large study of persona prompts found that adding an identity to a system prompt does not improve performance, across one hundred and sixty-two roles, more than two thousand factual questions, and four model families [375].

A separate line of work found that a carefully designed role-play *prompt*, as opposed to a role *label*, measurably lifted zero-shot reasoning. It took one arithmetic-reasoning benchmark from 53.5 to 63.8 per cent with one model [163].

A third found that assigning personas surfaces stereotyped reasoning across a wide range of datasets and assigned identities [115].

The strongest evidence that a person can be simulated faithfully also shows its limit. Agents built from a two-hour interview reproduced their subject’s answers on held-out items of a standard social survey. They reached 83 per cent of that subject’s own two-week test-retest consistency, against 74 per cent for agents built from demographics alone [239].

Read together, those four say something specific. Calling the agent by somebody’s name buys nothing. Giving it a well-designed procedure to follow can buy something real. Attaching an identity to it carries a documented risk of importing stereotypes into the reasoning. And the best-evidenced simulation of a person is measured on survey attitudes, not on engineering judgment, so nothing in that literature supports a claim about reproducing how an engineer decides. What it does support is the modest version that this section builds: a checklist of recurring objections, each traceable to something on disk.

The persona below is built from one person’s history in one repository: the author’s own, in this book’s repository, from files that are part of the work itself. No other person’s history was used. That is a scope decision rather than a legal conclusion.

The obvious next step is to mine a public repository, and that is less clearly acceptable than it looks. An open-source licence grants rights to the *code*. It says nothing about modelling the *author*. Commit names and addresses are personal data, in the same sense section 13.4 used for users, and there is an established research-ethics literature on exactly this case [103]. So this chapter followed a rule: build from artifacts and written rules, attribute where you quote, and ask anyone you intend to model by name. The last clause is why there is only one persona in this section.

Here are eight recurring objections, drawn from this repository’s own preference file, playbook, rules, and commit history. Each one names its source, so you can check it.

1. **Never a bare mean.** Report the median, the ninetieth percentile, the count, and the tail. *Provenance:* a standing preference filed 2026-07-05; it governs every metric in this book.
2. **Say what the number is conditioned on, beside the number.** A true number that depends on something the reader was not told is the project’s most common defect class. *Provenance:* the chapter playbook’s reader-experience rules, recorded after a run of separate instances inside a single chapter.
3. **Every holdout states its level.** Track, session, subject, or site. *Provenance:* the same rule set. It is the one instance in that family that reversed a verdict’s sign rather than merely weakening it.
4. **Both arms of a comparison get the same inputs.** Audit the arm you expect to lose first. *Provenance:* recorded after three leakage incidents in the motion-model chapters, and quoted in section 14.3.
5. **Verify a licence from the licence, not from a README.** Commercially unusable data is unusable however good it is. *Provenance:* a standing preference filed 2026-07-05, and a dataset that was cleared and later downgraded when its terms turned out to be unverifiable.
6. **When a defect class is caught, mechanize it.** Fix the instance, build the check, and record the pattern. *Provenance:* the reader-experience rules, and a commit that wired a check for comment-swallowed prose into the build. The same defect had appeared four times in one chapter and built cleanly every time.
7. **A figure lives where its concept is first taught.** *Provenance:* a preference made binding on 2026-07-13 after two figures in one chapter drifted to the chapter’s end because their only reference was in the case study.
8. **Ask, do not guess, when the decision belongs to the author.** *Provenance:* the project’s own rules file, where it is a numbered obligation rather than a suggestion.

Here is one consultation, walked through by hand, as an illustration and not as evidence. The first plan for this chapter’s results section was a single headline: one number for how much better the briefed arm did across the task set. Put that plan to the checklist and four of its eight items object immediately. The first asks what the distribution is, since one number over a handful of tasks is only an average. The second asks what the number is conditioned on. That brings in the model identifiers, the tool versions, the date, and the repeat count, which belong beside it. The third asks what kind of holdout each task is. That put a holdout level on every row, instead of leaving the set an unstated mixture. The sixth asks whether any of the graders can be a script. That moved most of the task set onto mechanical checks and away from anybody’s opinion.

The consultation does not produce a score. It produces a different results section: the one you have just read, which reports per task with its spread and names in advance the tasks where the arms are expected to tie. That is what a persona is for. It does not know anything. It remembers what this project has already been wrong about, and it asks the questions those mistakes taught somebody to ask. Does an agent consulting that checklist produce better work than an agent without it? This chapter does not answer that. Measuring it properly would need its own arm, its own fairness argument, and a budget nobody has spent.

> **Warning: A persona reproduces its source, including the parts that were wrong**
>
> Consent first: a licence covers the code, not its author, and a public history does not make the author a subject. The hazard people miss is that a persona copies one moment in time, blind spots as confidently as good judgment. It is worse than the stale artifact of section 14.3: a file looks like a file, a persona like advice. Use it for judgment calls, never for facts.

## References

[103] Nicolas E. Gold and Jens Krinke. Ethics in the mining of software repositories. *Empirical Software Engineering*, 27(1):17, 2022. doi: [10.1007/s10664-021-10057-7](https://doi.org/10.1007/s10664-021-10057-7).

[115] Shashank Gupta, Vaishnavi Shrivastava, Ameet Deshpande, Ashwin Kalyan, Peter Clark, Ashish Sabharwal, and Tushar Khot. Bias runs deep: Implicit reasoning biases in persona-assigned LLMs. In *Proc. 12th International Conference on Learning Representations (ICLR)*, 2024. Preprint [arXiv:2311.04892](https://arxiv.org/abs/2311.04892).

[163] Aobo Kong, Shiwan Zhao, Hao Chen, Qicheng Li, Yong Qin, Ruiqi Sun, Xin Zhou, Enzhi Wang, and Xiaohang Dong. Better zero-shot reasoning with role-play prompting. In *Proc. 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)*, pages 4099–4113, 2024. doi: [10.18653/v1/2024.naacl-long.228](https://doi.org/10.18653/v1/2024.naacl-long.228). Preprint [arXiv:2308.07702](https://arxiv.org/abs/2308.07702).

[239] Joon Sung Park, Carolyn Q. Zou, Jonne Kamphorst, Niles Egan, Aaron Shaw, Benjamin Mako Hill, Carrie Cai, Meredith Ringel Morris, Percy Liang, Robb Willer, and Michael S. Bernstein. LLM agents grounded in self-reports enable general-purpose simulation of individuals. arXiv preprint [arXiv:2411.10109](https://arxiv.org/abs/2411.10109), 2024. v3, 28 June 2026. Originally circulated as “Generative Agent Simulations of 1,000 People” (v1, 15 November 2024); the title and results cited here are v3’s.

[375] Mingqian Zheng, Jiaxin Pei, Lajanugen Logeswaran, Moontae Lee, and David Jurgens. When “A helpful assistant” is not really helpful: Personas in system prompts do not improve performances of large language models. In *Findings of the Association for Computational Linguistics: EMNLP 2024*, pages 15126–15154, 2024. doi: [10.18653/v1/2024.findings-emnlp.888](https://doi.org/10.18653/v1/2024.findings-emnlp.888). Preprint [arXiv:2311.10054](https://arxiv.org/abs/2311.10054).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Personas: A Development History as a Consultant", Section 14.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/personas/

```bibtex
@incollection{mohamed2026nvmt-14-6-personas,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Personas: A Development History as a Consultant}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {619--621},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/personas/}
}
```

## For AI agents

- What this is: Section 14.6 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/personas/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/personas/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
