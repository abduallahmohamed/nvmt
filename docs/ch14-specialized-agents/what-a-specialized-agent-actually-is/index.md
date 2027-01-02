# 14.2 What a Specialized Agent Actually Is

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 593 to 597.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-a-specialized-agent-actually-is/>

> **Key Idea**
>
> A specialized agent is a general model wrapped in files: role instructions, a domain corpus, tools, memory, and gates. Files can be reviewed, and fixed once for everybody. Context loaded on every call is paid for on every call, so keep it small.

Almost everything useful about a specialized agent comes from its parts being files rather than habits. A habit lives in the person who has it. A file can be read by somebody who was not there, reviewed in a diff, corrected once for everybody, and pointed at when the agent gets something wrong. When a convention changes, you change one file and every future session has the new convention. That is the whole idea, and it is much less exciting than the word “agent” suggests.

Five parts recur in the vendor guidance surveyed for this chapter, and in the system that produced this book.

**Role instructions** say who the agent is, what it is authoritative about, what it may and may not touch, and what shape its output takes.

The **domain corpus** is the pointer that makes your field’s own documents the authority: the notation file, the style guide, the conventions, the rulings, the book.

**Tools** are what the agent can actually do. A tool is a permission boundary before it is a capability, so the tools an agent does not have are as much a design decision as the tools it has.

**Memory** is whatever survives the end of the session. It is the only possible remedy for the last of the five failure modes.

**Gates** are the checks that run on the output whether or not the agent agrees with them.

Figure 14.1 draws those five parts around one model block. Two details in it matter most. First, the gates are outside the agent. An agent that can decide its own output passes has a preference, not a gate. Second, memory is the only part drawn crossing the session boundary. Everything else is re-assembled from files at the start of each session, which is why the files have to exist.

![The anatomy of a specialized agent: a general model wrapped by role instructions, a domain corpus, tools, memory that crosses the session boundary, and gates that act on its output from outside](../img/12_anatomy.svg)

**Figure 14.1.** What specialization consists of: one general model plus five artifacts, each of them a file. The artifacts are written once and paid for on every task, in context, which is why they need a budget. Two placements in the drawing are claims. Memory is the only part that crosses the session boundary, so it is the one remedy for the cost that a better model does not remove. The gates sit outside the agent, because a check the agent controls is not a check. This is an illustration, not a measurement, and no cache stands behind it. Source: `book/figures/12_anatomy.py`.

> **Definition: Specialized agent**
>
> A **specialized agent** is a general model wrapped in named, versioned artifacts that carry a specific field’s conventions: role instructions, a domain corpus, a scoped tool set, memory that survives the session, and gates outside the agent that check its output.
>
> Its *artifacts* make it specialized, not its autonomy. Running unattended for an hour does not make an agent specialized, and answering one question does not make it less so. Those are independent axes. This chapter varies only the first. The second is the subject of chapter 15.

One distinction inside this set of parts decides the costs and failures that follow. Some artifacts are **always-on context**: they are read into the model at the start of every session, whether or not the task needs them. Others are **looked up**: they sit on disk, cost nothing until something triggers them, and are read on demand. The two fail in opposite ways. Always-on context is limited in size, and it can go out of date unnoticed, because nothing forces a reader to re-check it. Looked-up knowledge is effectively unlimited, but it can be missed, because something has to decide to go and get it.

The vendors document that split and attach numbers to it. Take one widely used scheme at the time of writing. An on-demand capability’s metadata costs on the order of a hundred tokens and is always loaded. Its instruction body is capped in the low thousands of tokens and loads only when triggered. Its bundled files cost nothing until something opens them [14, 364].

The same vendor’s documentation is blunt about loading too much: a bloated always-on instruction file makes the model *ignore* the instructions in it [15]. The documented target is under two hundred lines per file, because, it says, longer files consume more context and reduce adherence [16]. Most people expect the opposite. Handing the agent your entire book is the failure, not the goal. Give it the book’s index, the project’s rules, and a way to reach the rest when it needs to.

So the cost model is simple to state and easy to get wrong. You write the specialization once and pay for it on every task. Every token of always-on context is billed on every call, whether the task needed it or not. The size of that context is therefore a design constraint, not an accounting detail.

This is not theoretical. While building the harness, the program that runs this chapter’s comparison, we measured a single non-interactive call. It carried more than twenty-four thousand tokens of always-on context before the task text was even added. None of it belonged to this project. It was one developer’s accumulated local configuration, loaded automatically from a home directory. Two isolation flags removed it, and the same call went to a few hundred tokens, a factor of nearly ninety. The cost matters less than the cause: nobody had chosen any of that context, and nobody would have noticed it.

> **Tip**
>
> One person, one repository, no team of agents? Build two files and stop. A short conventions file holding what an outsider could not guess: frames, units, notation, licence policy. A memory file where corrections go when you make them. That removes most of the last failure mode for an afternoon’s work; add the rest only when you have measured a reason to.

The vendors’ agreement is evidence that this is engineering practice rather than fashion. One vendor publishes a catalogue of composition patterns and argues, in its own words, for adding complexity only when it demonstrably improves outcomes [284]. It follows that with guidance on treating context as a finite budget to be curated rather than filled [257], and then ships an architecture for packaging expertise as on-demand files [364]. Another publishes a practitioner guide built on three components: model, tools, and instructions. Its general recommendation is, in its own words, to maximize a single agent’s capabilities first. It also observes that customers typically achieve greater success with an incremental approach [234]. The same vendors’ working documentation repeats the advice for people at a keyboard [15].

They disagree about naming almost everything and agree about the order of work. Start with one agent and better instructions, and add structure only when a named failure forces you to. This chapter adopts the shared structure and none of the product names, so it stays readable when the names change.

Why not fine-tune a model on the project instead? Because what you are teaching changes weekly and is not knowledge. A convention is a decision. It gets revised in a code review, and the revision has to apply in the next session, not after the next training run. Editing a file takes a minute and can be reviewed in a diff. A fine-tune is a build, with its own versioning, its own evaluation, and its own way of going out of date unnoticed. In some domains, adapting the weights is the right answer. A project’s house conventions are not one of them, for the same reason you do not recompile a program to change its configuration.

## 14.2.1 What Survives the Session

> **Key Idea**
>
> Memory is the one part that fixes the fifth failure mode. Its mechanisms differ in when they load. Memory files grow, and they go out of date without failing loudly, so trimming and re-checking them is part of the work.

Memory gets its own section because it fixes the failure mode the other four parts cannot, and because it is the part people build worst. Four distinct mechanisms are in common use, and they differ in when they load:

**Always-loaded project instructions** are read at the start of every session in a directory tree. Use them for the handful of facts that are true of every task: what this repository is, what the conventions are, where the authoritative documents live. They are also the most abused mechanism, because everything looks important enough to add and nothing ever gets removed.

**Path-scoped rules** load only when the session touches files under a given path. A convention that applies to figures then costs nothing on a task about citations.

**On-demand capabilities** keep a one-line description loaded and the body on disk. Having fifty of them available costs fifty descriptions.

**Isolated sub-agent contexts** do not add to the session. Each sub-agent runs in its own context window with its own instructions, tool access, and permissions, and returns only the result. A long investigation then does not clutter the context that has to survive it [17].

Alongside these sits a directory the agent writes for itself, the only mechanism whose contents the agent chooses. Its index is loaded at the start of every conversation, and its individual entries are read on demand [16].

The research is older than the products. One earlier system treated a model’s context as the fast tier of a memory hierarchy, with the model itself moving data between that tier and external storage. It was demonstrated well before any of this was a product feature [236]. Current guidance on compaction and structured note-taking is recognizably the same idea, better implemented [257].

This book’s own memory is `agent-system/memory/`. Each agent has a file it reads at the start of a run and appends to at the close. One shared board carries a single current row per agent, with that agent’s last action and its next action. A fresh instance of any role can therefore resume from disk rather than from a conversation. A shared glossary carries the canonical definition of every term that has to mean the same thing in two chapters. A protocol file states the contract as a short start list and a short close-out list. This is the part that makes it work:

```text
NEXT ACTION is a contract: the next session trusts it. Keep it accurate + specific.
If blocked, still close out: record the blocker as your NEXT ACTION + notify Maestro.
```

Memory files have two limits. First, they grow, and a memory file nobody can afford to read has stopped being memory. Every mechanism above uses the same context budget, so the protocol has to treat compaction and archiving as real work. This repository has had to split its shared glossary into four files and move superseded entries into an archive, to keep the start-of-run read affordable.

The second limit is more serious. A memory entry that goes out of date does not fail loudly. It becomes a confident falsehood that the next session trusts precisely because it is written down. A stale conventions file has the same problem, but a stale memory entry is harder to catch, because nobody re-derives a note.

## 14.2.2 The Corpus Is an Instruction Channel

> **Key Idea**
>
> Anything an agent reads can instruct it. A better prompt does not protect you. A hard limit, set in the tool list, does: it bounds what the agent can reach even when it is fooled.

Any document an agent reads can give it instructions. This is the one place in this book where the agent, not the estimator, is the thing under attack. A datasheet, a dataset README, a downloaded paper, and a pull request description are all text that somebody else wrote. A model has no reliable way to separate the text it was given as data from the text it was given as instructions. Exploiting this is called indirect prompt injection, and it was demonstrated against real deployed applications rather than in the abstract [107]. Prompting does not solve it; design does. The published mitigations that hold up put a hard limit on what the agent is permitted to do, so that a successful injection still cannot reach anything that matters [30].

This is why a tool list is a security decision, and why the gates belong outside. An agent that can read a corpus and write nothing can be misled. An agent with the same read access and a credential can be used. The vendors say the same thing in their own documentation: use packaged capabilities only from sources you trust, because the risk is data exfiltration. One 2026 survey of the agent-skills literature reports that recent empirical analyses find vulnerabilities in a substantial minority of community-contributed capability packages [352].

> **Warning: Your own repository is now somebody else’s supply chain**
>
> This chapter’s files are public, so another team’s agent will read them, as it will read anything you publish. If you accept a contributed instruction file, rule, or packaged capability, you accept whatever it tells your agent to do. Reading the code diff is not reading the instructions. Your agent will be fooled sometimes. The tool list, not the prompt, sets what it may do then.

## References

[14] Anthropic. Agent skills. Claude Platform documentation, 2026. URL <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>. Living document; accessed 2026-08-22.

[15] Anthropic. Best practices for Claude Code. Claude Code documentation, 2026. URL <https://code.claude.com/docs/en/best-practices>. Living document; accessed 2026-08-22.

[16] Anthropic. How Claude remembers your project. Claude Code documentation, 2026. URL <https://code.claude.com/docs/en/memory>. Living document; accessed 2026-08-22.

[17] Anthropic. Create custom subagents. Claude Code documentation, 2026. URL <https://code.claude.com/docs/en/sub-agents>. Living document; accessed 2026-08-22.

[30] Luca Beurer-Kellner, Beat Buesser, Ana-Maria Creţu, Edoardo Debenedetti, Daniel Dobos, Daniel Fabian, Marc Fischer, David Froelicher, Kathrin Grosse, Daniel Naeff, Ezinwanne Ozoani, Andrew Paverd, Florian Tramèr, and Václav Volhejn. Design patterns for securing LLM agents against prompt injections. arXiv preprint [arXiv:2506.08837](https://arxiv.org/abs/2506.08837), 2025. v3, 27 June 2025.

[107] Kai Greshake, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. Not what you’ve signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. In *Proc. 16th ACM Workshop on Artificial Intelligence and Security (AISec ’23)*, pages 79–90, 2023. doi: [10.1145/3605764.3623985](https://doi.org/10.1145/3605764.3623985). Preprint [arXiv:2302.12173](https://arxiv.org/abs/2302.12173).

[234] OpenAI. A practical guide to building agents. OpenAI business guides and resources, 34 pp., 2025. URL <https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf>. No date printed in the document; published 17 April 2025. Accessed 2026-08-22.

[236] Charles Packer, Sarah Wooders, Kevin Lin, Vivian Fang, Shishir G. Patil, Ion Stoica, and Joseph E. Gonzalez. MemGPT: Towards LLMs as operating systems. arXiv preprint [arXiv:2310.08560](https://arxiv.org/abs/2310.08560), 2023. v2, 12 February 2024.

[257] Prithvi Rajasekaran, Ethan Dixon, Carly Ryan, and Jeremy Hadfield. Effective context engineering for AI agents. Anthropic Engineering Blog, September 2025. URL <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>. Published 29 September 2025; accessed 2026-08-22.

[284] Erik Schluntz and Barry Zhang. Building effective agents. Anthropic Engineering Blog, December 2024. URL <https://www.anthropic.com/engineering/building-effective-agents>. Published 19 December 2024; accessed 2026-08-22.

[352] Renjun Xu and Yang Yan. Agent skills for large language models: Architecture, acquisition, security, and the path forward. arXiv preprint [arXiv:2602.12430](https://arxiv.org/abs/2602.12430), 2026. v4, 2 June 2026. Accepted by the Agent Skills ’26 Workshop at the ACM Conference on AI and Agentic Systems 2026.

[364] Barry Zhang, Keith Lazuka, and Mahesh Murag. Equipping agents for the real world with agent skills. Anthropic Engineering Blog, October 2025. URL <https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills>. Published 16 October 2025; accessed 2026-08-22.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What a Specialized Agent Actually Is", Section 14.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-a-specialized-agent-actually-is/

```bibtex
@incollection{mohamed2026nvmt-14-2-what-a-specialized-agent-actually-is,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What a Specialized Agent Actually Is}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {593--597},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-a-specialized-agent-actually-is/}
}
```

## For AI agents

- What this is: Section 14.2 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-a-specialized-agent-actually-is/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/what-a-specialized-agent-actually-is/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
