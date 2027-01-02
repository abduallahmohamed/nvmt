# 14.3 The Construction, Shown

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 598 to 601.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-construction-shown/>

> **Key Idea**
>
> Each file an agent works from should prevent a failure you can name. Five do that here: a role file, the pointer to the hard-truth documents, a memory rule, a check the agent cannot overrule, and the generated context file this chapter measures.

This section shows five artifacts, quoted from this repository. Each was chosen because it prevents a failure mode that section 14.1 named. They are the parts that carry the *field*: the conventions, the notation contract, the pointers that make the project’s own documents authoritative, the memory protocol, and the checks. The parts that only make the system run are left out, however much work they were. Table 14.1 lists the full set, including the artifacts not quoted here. Two of its columns decide their cost: when each one is read, and how often it changes.

**Table 14.1.** The artifacts this project ships: what each one carries, whether it is read every time or looked up on demand, how often it changes, and which of the five failure modes of section 14.1 it exists to prevent. The two middle columns are the cost model. An always-on artifact is billed on every call whether or not the task needs it, so those rows have to stay short. Five of these eight are quoted in the running text; the table is the complete set.

| **Artifact** | **What it carries** | **When read** | **Changes** | **Prevents** |
| --- | --- | --- | --- | --- |
| Project instructions at the repository root | Scope, layout, where the authoritative documents live, how work happens | Always on, every session | Rarely | Convention inversion, no project memory |
| One role file per agent | One role’s authority, boundaries, tool list, output contract | When that role is invoked | Per role change | Jargon collision, notation drift |
| The notation file | Every symbol macro in the book | Looked up, and quoted into any task that writes mathematics | When a symbol is added | Notation drift |
| The chapter playbook | The per-chapter recipe, and every defect class the project has banked | At the start of any chapter task | When a defect class is banked | Convention inversion, plausible but ungrounded |
| The shared glossary and rulings | Canonical term definitions, conventions, and every arbitrated decision | At the start of every run | Every wave | Jargon collision, no project memory |
| Per-agent memory | What one role has learned, dated, with its open questions | Start and close of that role’s run | Every run | No project memory |
| The gate scripts | The mechanical checks, one per banked defect class | At every build, outside the agent | When a new class is mechanized | Notation drift, convention inversion, plausible but ungrounded |
| The injected context file for this chapter’s comparison | A generated slice of the notation file, the style guide, and the shared glossary and rulings | Every call in the specialized arm | Rebuilt from source | All five, and it is this chapter’s independent variable |

The first artifact is a role file. Every agent on this book is defined by one markdown file, which opens with a block of metadata that the runtime reads first. Here is the head of the file for the role that owns the estimation mathematics, quoted from the 2026-08-22 revision of `.claude/agents/sensor-fusion-expert.md`:

```text
name: sensor-fusion-expert
[...]
tools: Read, Write, Edit, Grep, Glob, WebSearch, WebFetch
model: opus
```

The elided line describes when to invoke this role. The third line matters most here, for what it omits. This agent cannot run anything. It has no shell, so it cannot execute a script, regenerate a figure, or run a gate. It has to hand each of those to another role. Nobody forgot to lift that limit: a tool list is a permission boundary, and this boundary was designed. The same file states it in prose further down:

```text
- **DON'T:** edit `book/refs.bib`, `plotstyle.py`,
  `book/preamble.tex`, or another domain's chapter body
  (review = flag, not rewrite); invent citations; run code
  (no Bash).
```

**What this buys, in failure modes:** it prevents jargon collision and notation drift, by making one role authoritative for one vocabulary. It also prevents one kind of damage that the five modes do not cover. The clause *review = flag, not rewrite* keeps a reviewer from silently rewriting a peer’s section into its own style. That is how a project acquires two conventions for one thing and then discovers the split three chapters later.

The second artifact is the pointer that makes the field’s own documents authoritative. It is four lines long, and nothing else in the system gives more benefit for its size:

```text
## Hard truth (read before acting)
`book/notation.tex` · `book/STYLEGUIDE.md` · `book/refs.bib`.
Use notation macros only (`\state,\Kgain,\Pcov,
  \pred{},\upd{},\est{}`). Deviation = defect.
```

**What this buys:** it prevents notation drift, directly and completely. It also answers the question behind this chapter: how do agents learn from books and style guides? They do not. A named file is declared authoritative, and it is read, or quoted, at the moment it is needed. The verb is *retrieve*, not *learn*, and the difference is practical. Learning would put the knowledge in the model, where it cannot be corrected without retraining. Retrieval leaves it in a file you can fix in thirty seconds, and every future session will read the fixed version.

The third artifact is a memory entry from one round of work that changed a later one. This book’s shared glossary carries a rule learned from three separate leakage incidents in the chapters on motion models. It now governs the comparison two sections from here:

```text
[...] before reading ANY head-to-head verdict, verify BOTH
arms ate the same information. A defect in the arm you
expect to LOSE is invisible for the same reason a baseline
defect is. For an agent A/B this means: identical task
statement, identical tools and repo access, identical
turn/time budget, and the ONLY difference is the
specialization artifact [...]
```

**What this buys:** it fixes the missing project memory. An agent that has since ended wrote that entry, in a chapter about learned motion models, about a defect in a completely different experiment. It is quoted here because it is the reason this chapter’s protocol looks the way it does. A rule known only to the one who learned it ends with that session. This one survived because somebody wrote it in the file that everybody reads first.

The fourth artifact is a check the agent does not control. The three above are instructions, and an instruction is only advice. A model can be persuaded, can lose track at the end of a long context, or can decide that this particular case is the exception. The vendors’ own documentation says the same: instruction files are treated as context rather than as enforced configuration. Blocking an action regardless of what the model decides requires a hook, a script the tool runs automatically [15, 16]. A script cannot be persuaded:

```text
# Em-dash gate: NO rendered em-dash anywhere in chapter
# text.
   bash scripts/check-emdash.sh [chapter.tex ...]
[...]
>> EM-DASH GATE FAIL: replace each with a comma, a colon,
   or a full stop
```

**What this buys:** a script can act against any of the modes, but only for the narrow thing it checks. If you do not write books, this is the idea in the chapter that transfers best. The vendors’ own practice guidance reaches it independently: it advises giving the agent a check it can run, and contrasts advisory instructions with deterministic hooks [15].

Each time you issue the same correction twice, ask whether it can be a script instead of a sentence. The reason is not that agents are unreliable. A check that runs on every build does not depend on somebody remembering to apply it. This project’s checks now compare notation macros against the glossary, acronym expansions against the front matter, and floats against the prose that refers to them. They also check that figures are up to date with the caches, the saved results, that they draw from. And they find prose that a multi-line comment silently swallowed. Every one of those exists because the same defect appeared more than once. Every one was cheaper to write than the review passes it replaced.

The fifth artifact is the one this chapter measures. The comparison in section 14.4 injects a single context file into one arm, meaning one of the configurations compared, and nothing into the other. A committed script generates that file from the book’s own sources, so it cannot drift away from the manuscript it claims to summarize. It opens like this:

```text
# Project instructions: The Field Guide to Non-Visual
# Motion Tracking
You are writing LaTeX for this book. Use the project's
notation macros ONLY.
NEVER hand-roll notation (no bare \mathbf, \bm, \hat, \top).
[...]
## book/notation.tex (verbatim)
```

It continues with the notation file itself, then the hard rules from the style guide, a term sheet of canonical definitions, the dataset licence policy, and the package conventions. **What this buys:** this file is the independent variable, so what it buys is what the next three sections measure. Two of its properties are design decisions. It is generated, so a change to the manuscript changes the arm. It also has a size budget, because it is billed on every call in the arm that carries it. And if it is allowed to grow, the word *specialized* stops naming one thing.

> **Code Pointer**
>
> `book/code/ch12/`: the harness driving both command-line tools, the tasks and reference answers, every mechanical check, every raw transcript, and the script that generates the injected artifact, under the book’s open-source licence with `.claude/agents/` and `agent-system/`. Only re-running the model calls needs a network and a paid account. Re-scoring, checks, and figures run offline. The build never calls a model.

These files are versioned artifacts, and a result holds for the version that produced it, just as section 13.7.4 established for datasets. The numbers in this chapter depend on four versions: a model identifier, a tool version, a specific revision of the injected context file, and a revision of the harness itself. The first three are printed beside the numbers. The fourth is a commit hash, so it is recorded in the run’s own committed cache, beside the numbers it produced. Treat a specialization artifact as you would treat a dataset version.

> **Warning: The artifact that lies**
>
> A stale conventions file is worse than none. Without it, the agent hedges and is wrong as often as any unbriefed reader. With it, the agent is wrong confidently, uniformly, and at speed. The sign is consistent, well-formatted work, wrong in one way that repeats across a week’s output. Change the file in the same commit as the convention, or it spreads a decision you already reversed.

Not all of this transfers. Some parts transfer directly: the shape of a role file, the idea of a hard-truth pointer, the memory protocol, and above all the practice of turning a repeated correction into a script. Some parts are specific to writing a technical book with a team of agents. If you build a specialized agent for firmware or data engineering, you would keep the structure and throw away most of the contents. One part cannot be copied at all: the conventions file. Its value is exactly the set of decisions your project has made that an outsider could not guess, so nobody can write it for you. That file is what you have to deliver. Everything else in this section supports it.

## References

[15] Anthropic. Best practices for Claude Code. Claude Code documentation, 2026. URL <https://code.claude.com/docs/en/best-practices>. Living document; accessed 2026-08-22.

[16] Anthropic. How Claude remembers your project. Claude Code documentation, 2026. URL <https://code.claude.com/docs/en/memory>. Living document; accessed 2026-08-22.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Construction, Shown", Section 14.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-construction-shown/

```bibtex
@incollection{mohamed2026nvmt-14-3-the-construction-shown,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Construction, Shown}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {598--601},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-construction-shown/}
}
```

## For AI agents

- What this is: Section 14.3 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-construction-shown/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/the-construction-shown/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
