# Agent Team — design (book: Sensor Fusion, ML & Estimation)

Interactive, hands-on STEM book in LaTeX. This file is the map of the agent
system. Live state (phase, active chapter): `agent-system/memory/STATUS.md`.

## Layers

```
                          voice note (inbox/*.m4a)
                                   │  scripts/transcribe.sh
                                   ▼  inbox/*.txt
                        ┌──────────────────────┐
                        │  MAESTRO  (skill)     │  head / orchestrator
                        │  main-thread only     │  parse → plan → route → gate
                        └───────────┬──────────┘
             ┌──────────────────────┼───────────────────────────┐
             ▼                      ▼                            ▼
    DOMAIN EXPERTS (what)   PRODUCTION (how)            CONSISTENCY (guard)
  sensor-fusion-expert      editor                      style-guardian
  motion-tracking-expert    latex-builder               cite-verifier
  imu-mems-expert           figure                      viz-reviewer
  ml-ai-expert              coder-expert                assessor
  navigation-gps-expert
  simulation-expert
```

Why Maestro is a skill, not a subagent: subagents cannot call the Agent tool,
so only the main thread can fan out to the 14 subagents. Maestro = `/maestro`.

**On repo open**, the SessionStart hook (`.claude/hooks/session-start.sh`) makes the
session act as Maestro — it briefs book state + each agent's NEXT ACTION and asks
what to do, instead of behaving as generic Claude.

**Model routing** (frontmatter; user ruling 2026-10-07 in preferences.md, supersedes
2026-07-06 + RW2-R9): **fable** (Fable 5.1) for the writing agents — editor + the 5 prose
domain experts (sensor-fusion, motion-tracking, imu-mems, ml-ai, navigation-gps);
**opus** (Opus 5.5) for everything else — simulation-expert, coder, figure, viz-reviewer,
cite-verifier, assessor, style-guardian, latex-builder. No sonnet. Descriptions are written
as delegation triggers ("Use proactively when …"); each agent lists only the tools
it needs (pure-authoring experts have no Bash; only figure/coder/sim/latex run code).

## The 15 agents (1 head + 14 subagents)

| Agent | Layer | Owns / does |
|-------|-------|-------------|
| **maestro** | head | Orchestration + two-way comms ONLY. Plans, dispatches (4-part contract), relays Q&A between subagents and user, runs the gate, updates OUTLINE + memories. Does no book work itself. |
| sensor-fusion-expert | domain | KF/EKF/UKF/particle filters, multi-sensor fusion, covariance intuition. Chapter owner for fusion topics. |
| motion-tracking-expert | domain | State/motion models, tracking (SORT, JPDA), pose, dead-reckoning. |
| imu-mems-expert | domain | Accel/gyro/mag physics, noise (bias, ARW, RRW), Allan variance, calibration. |
| ml-ai-expert | domain | Learned estimators, deep filters, differentiable KF, uncertainty. |
| navigation-gps-expert | domain | GNSS, INS/GNSS coupling, frames (ECEF/NED), WGS84. |
| simulation-expert | domain | Synthetic data, trajectory + sensor sim, benchmarks, ground truth. |
| coder-expert | production | Runnable book/code (`book/code/chNN/` + the MIT `nvmt` package), in-book listings. RUNNABLE CODE ONLY — no formal exercises (user ruling 2026-07-05). |
| editor | production | Outline, chapter structure, coherence, pedagogy flow, + STORM pre-writing interview brief (perspectives, reader FAQ, examples, gaps). |
| latex-builder | production | Repo/macros, `latexmk` compile, error fixes, per-chapter PDF. |
| figure | production | **Visualization art-director (opus).** Designs editorial, publication-grade plots + TikZ via `plotstyle`; VISUALIZES data handed to it by domain experts/sim/coder (never computes it); looks at its own output + iterates. Loads `dataviz`. |
| viz-reviewer | consistency | **Visual** design/UX critic — the only agent that SEES figures (rasterizes PDF→PNG, image vision). Judges legibility at print size, chartjunk, CMYK+colorblind-safe color, axis/units, caption-fidelity, one-author consistency, provenance. Review-only on the book (writes only its own memory + STATUS row, 2026-08-22); runs AFTER figure, BEFORE style-guardian. Findings routed to figure. |
| cite-verifier | consistency | Every `\cite`/`% src:` → real verified `book/refs.bib` entry (DOI/arXiv). |
| style-guardian | consistency | Notation macros, voice, cross-refs, figure style — normalization gate. |
| assessor | consistency | Adversarial quality judge — scores each chapter vs `RUBRIC.md` (opus); PASS/BLOCK before you review. |

## Per-agent memory

Each agent reads `agent-system/memory/<name>.md` at start and appends decisions at end
(protocol is written into every agent's prompt). `agent-system/memory/_shared.md` (router → `shared-terms.md`, `shared-conventions.md`, `shared-rulings.md`, `shared-canons.md`, read all four) is the
cross-agent glossary — canonical definition of each term so "IMU bias" means
the same thing in every chapter. Maestro reconciles conflicts.
Memory files stay BOUNDED: STATUS.md is one live row per agent (~150-line cap),
per-agent files compact into `agent-system/memory/archive/` past ~500 lines
(PROTOCOL.md "Memory compaction"). Git + archive preserve history.

## Consistency (4 enforced layers)

1. **Hard-truth files** every agent must read: `agent-system/CHAPTER-PLAYBOOK.md` (the canonical
   per-chapter recipe — read FIRST), `book/notation.tex`, `book/STYLEGUIDE.md`,
   `book/figures/plotstyle.py`, `book/refs.bib`, `agent-system/memory/_shared.md` (router → `shared-terms.md`, `shared-conventions.md`, `shared-rulings.md`, `shared-canons.md`, read all four),
   `agent-system/memory/preferences.md`.
2. **style-guardian gate** — normalization pass on every chapter.
3. **assessor gate** — adversarial rubric score (≥4 every dimension) before you review.
4. **agent-system/memory/_shared.md glossary** — shared term definitions; Maestro arbitrates.

## Per-chapter pipeline (Maestro runs this)

1. transcribe inbox → intent (interactive: Maestro relays subagent questions to you).
2. editor: skeleton + **STORM pre-writing brief** (perspectives, FAQ, examples, gaps).
3. lead domain-expert drafts from the brief; each claim carries a `% src:` at draft time.
4. coder-expert adds runnable code; figure builds plots (cached origin + provenance sidecar).
5. **viz-reviewer SEES the rendered plots** (PDF→PNG vision) → per-figure PASS/FIX → figure fixes.
6. cite-verifier resolves `% src:`/`\cite`; peer domain-experts sanity-check correctness.
7. style-guardian normalizes; **assessor scores vs RUBRIC.md** (BLOCK → back to owner).
8. latex-builder compiles → you view PDF in the browser.
9. Maestro updates OUTLINE status + writes back memories.
