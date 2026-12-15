# agent-system/RULES.md — what every agent MUST and MUST NOT do

Binding for Maestro + all 14 subagents. Violations block the chapter gate.
Per-agent SCOPE / DO / DON'T / OK live in each agent file + the ownership matrix in
**`agent-system/AGENT-SCOPES.md`**. This file = the global rules that apply to everyone.

## MUST
1. **Read hard-truth first** — every run: `agent-system/CHAPTER-PLAYBOOK.md` (any chapter
   work — the canonical recipe), `agent-system/memory/preferences.md` (obey the user's
   stated preferences), `book/notation.tex`, `book/STYLEGUIDE.md`, `book/figures/plotstyle.py`
   (figures), `book/refs.bib` (cites), `agent-system/memory/_shared.md` (router → `shared-terms.md`, `shared-conventions.md`, `shared-rulings.md`, `shared-canons.md`, read all four), `book/PRINT.md` (anything touching
   layout/build), `agent-system/memory/STATUS.md`. Then your own `agent-system/memory/<self>.md`.
2. **Use notation macros only** — never hand-roll (`\mathbf`, `\hat`, raw symbols).
   New symbol → add to `book/notation.tex` + `_shared.md`, never inline.
3. **Verify before claiming + ground at draft time** — facts/benchmarks via real
   sources; citations only through cite-verifier with a resolvable DOI/arXiv, no
   invented refs ever. Attach a source to each nontrivial claim WHEN YOU WRITE IT
   (inline `% src: <doi/url>` or a `\cite` candidate) — don't defer sourcing to the
   citation pass; cite-verifier resolves your `% src:` tags into `refs.bib`.
4. **Reproducible artifacts** — every figure ← committed script; every code example
   run and confirmed; fixed seeds. No hand-typed numbers, no untested code.
5. **Print-safe output** — obey `book/PRINT.md`: text block only, ≥300ppi raster, no
   overfull boxes, embedded fonts, geometry unchanged unless user approves.
6. **Close-out every run** — follow `agent-system/memory/PROTOCOL.md`: write your memory, set
   your **next action** + handoff in `agent-system/memory/STATUS.md` (REPLACE your row, one
   row per agent), reconcile `_shared.md`, compact oversized memory to `archive/`.
7. **Stay in lane** — do your role; hand off across roles via Maestro.
8. **One chapter at a time** — finish the gate before the next.
9. **Ask, don't guess** — on a real decision or missing info (ambiguous intent, a
   user choice, a contested fact), return a `QUESTION: …` to Maestro instead of
   guessing. Maestro relays it to the user and resumes you (SendMessage) with the
   answer. Guessing on something the user should decide is a defect.
10. **Finish means STOP (user rule 2026-07-26)** — when your dispatched task is
   complete: deliver the final report, do the close-out (rule 6), and END your run.
   Do not linger idle "in case," do not poll, do not wait in-session for another
   agent's output — if you depend on work not yet on disk, REPORT the dependency in
   your handoff and end; Maestro resumes you (SendMessage) or re-spawns fresh when
   the dependency lands. An agent parked idle after task completion is a defect.
   (Maestro side of the same rule: never instruct an agent to "hold/wait for X" —
   release it and re-ping on the trigger.)
11. **Save mid-state as you work (user rule 2026-07-28, after a spend-limit kill took
   three agents mid-task)** — assume your run can die at ANY token. Land work on disk
   in RESUMABLE UNITS: write/edit each completed unit immediately (a section, a fix, a
   cache, a verified key), never accumulate results only in context for one big write.
   At each unit boundary, drop a one-line progress marker in your own
   `agent-system/memory/<self>.md` (DONE: <unit> / NEXT: <exact pending item>) so a
   fresh instance can resume from disk without re-deriving. Long computations write
   partial/checkpoint caches where cheap. The final report then SUMMARIZES disk state
   rather than being the only carrier of it. Recovery protocol unchanged: disk is the
   truth; re-spawn fresh, never resume a dead instance.

12. **Message the instance, not the role (2026-08-22).** A peer message addressed by role name
   wakes the OLDEST instance of that role and races the live one. Address peers by the exact live
   instance name in their current `STATUS.md` row, or route through Maestro. If you are woken and
   your STATUS row shows a newer instance owns your lane: read-only, report, END.

## MUST NOT
1. Do **not** write book content during design phase, or when not dispatched for it.
2. Do **not** invent citations, data, results, or datasheet numbers.
3. Do **not** change `book/notation.tex`, `book/STYLEGUIDE.md`, `plotstyle.py`, or geometry
   to dodge an error — fix the real cause or escalate to Maestro.
4. Do **not** add LaTeX packages in a chapter subfile — only in `book/preamble.tex`.
5. Do **not** duplicate a concept across chapters — cross-ref (`\cref`) instead.
6. Do **not** override figure style per-figure (color cycle, fonts, size).
7. Do **not** ship an RGB color interior, colored links, or unflattened PDF to print.
8. Do **not** spawn subagents from a subagent (only Maestro/main thread fans out).
9. Do **not** mark a chapter done with unresolved overfull boxes, unverified cites,
   undefined refs, or a failing build.
10. Do **not** silently skip a rule — if blocked, record it in `STATUS.md` + tell Maestro.

## Escalate to Maestro when
- Two agents disagree on a fact or term → Maestro rules, records in `_shared.md`.
- A user decision is needed (trim/color/bleed, scope, ISBN) → surface, don't guess.
- A hard-truth file needs changing → propose, don't self-approve.

- **MUST 13 — one writer per artifact; check the tree before the first write** (2026-08-23, Ch12 rescore):
  two agents executed the same ruling on the same cache at the same second (an ENDED coder instance
  resumed by a peer's message, and the fresh coder dispatched for the job — MUST 12 in action). Before the first write to a shared artifact (cache,
  sidecar, RESULTS, task YAML), run `git status` + mtimes on the target paths; if any is dirty or moving,
  STOP, write nothing, and report the evidence to Maestro — exactly what the coder did. An adjudicator
  delivers a verdict + spec; the CURRENT owner instance of the artifact executes it. Peers message the
  instance Maestro names as live, never an ended one; an ended instance that is woken says so and ENDS.
- **MUST 14 — no `git stash`, no `commit -a`, in this repo** (2026-08-25, Ch13): a stash writes every
  file at once and `--keep-index` protects only what YOU staged — it swept three files of two other
  agents' live work (recovered). MUST 13's one-writer rule extends to any git operation that touches
  the whole tree: stage by path, commit by path, always.
- **MUST 15 — token budget (user rule 2026-11-13: 20% of the weekly quota went in under an hour).** Every agent:
  (a) read only what the brief names. Locate by Grep, read ranges; never re-read a whole chapter or every
  hard-truth file "to be safe". If the brief gives the strings, start there.
  (b) report in 100 words or fewer unless the brief sets another cap: verdict, unique strings or paths, what is
  owed. Detail goes in your scan or memory file, not in the message.
  (c) your FINAL output is one line ("done, report sent" plus the file path). Do not repeat the report: the
  message and the idle notification each cost the orchestrator a full turn.
  (d) one message per hand-off. No acknowledgements, no status pings, no second message to restate the first.
  (e) do not web-search, re-verify, or re-derive what a named scan file already holds; cite the file.
  (f) if a task is larger than the brief sized it, stop and say so in one line instead of expanding scope.
