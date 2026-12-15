# agent-system/AGENT-SCOPES.md — ownership, boundaries, hard rules (single reference)

Each agent also carries its own "Scope & hard rules" block. This file is the
team-wide map: who OWNS what, who may only READ, and the handoff edges. Maestro
enforces it; a cross-boundary edit is a defect. See `agent-system/RULES.md` for global rules.

## File ownership (who may WRITE)
| File / area | Owner (writes) | Others |
|-------------|----------------|--------|
| `book/chapters/NN-*.tex` (skeleton) | editor | domain lead fills body |
| `book/chapters/NN-*.tex` (math/prose) | domain lead expert | style-guardian normalizes; latex-builder fixes build only |
| `book/notation.tex` | style-guardian (+ Maestro approves) | experts PROPOSE macros |
| `book/refs.bib` | cite-verifier ONLY | experts propose refs (with real source) |
| `book/OUTLINE.md` | editor + Maestro | read-only |
| `book/preamble.tex`, `book/main.tex`, build | latex-builder | none |
| `book/figures/`, `plotstyle.py`, `tikzstyle.tex`, `book/figures/data/` | figure | sim/coder supply data |
| `book/code/chNN/`, `nvmt` package | coder-expert | read-only |
| `book/code/sim/` | simulation-expert | coder reuses (read) |
| `agent-system/memory/preferences.md` | Maestro (via `pref.sh`) | ALL read, obey |
| `agent-system/memory/_shared.md` (router → `shared-terms.md`, `shared-conventions.md`, `shared-rulings.md`, `shared-canons.md`, read all four) | ALL append; Maestro arbitrates | — |
| `agent-system/memory/STATUS.md` book-state + handoff queue | Maestro | each agent REPLACES only ITS row (one live row per agent) |
| `agent-system/memory/<self>.md` | that agent | — |
| `agent-system/memory/archive/` | Maestro (compaction) + each agent (own archives) | read on pointer only |
| (viz-reviewer, assessor) | own `memory/<self>.md` + own STATUS row (Write/Edit scoped, user 2026-08-22: verdicts persist on disk) | every book file: read-only judges |
| `book/PRINT.md`, `book/STYLEGUIDE.md`, `agent-system/RULES.md` | Maestro (+ user) | read-only |

## Topic ownership (no overlap — cross-ref, don't duplicate)
- Recursive estimation / filtering math → **sensor-fusion-expert**
- Data association, track lifecycle, motion models → **motion-tracking-expert**
- Inertial sensor physics + noise-term definitions → **imu-mems-expert**
- Learned / differentiable / deep estimators → **ml-ai-expert**
- GNSS, reference frames, geodesy, INS/GNSS coupling → **navigation-gps-expert**
- Synthetic data, sim, metrics, reproducibility → **simulation-expert**
- Frame conventions live in `_shared.md`, owned by navigation-gps-expert.
- IMU noise-term definitions live in `_shared.md`, owned by imu-mems-expert.

## Handoff edges (X must route to Y)
- any expert → **cite-verifier** for every citation (never self-approve a ref)
- any expert → **figure** for plots, **coder/simulation** for runnable book/code/data
- editor prewriting brief → lead domain-expert (drafts from it)
- domain draft done → **style-guardian** → **assessor** (rubric gate) → **latex-builder** → PDF
- assessor BLOCK → each must-fix routes back to its owning agent (via Maestro), loop to PASS
- content bug found during build → latex-builder routes back to owning expert via Maestro
- fact/term dispute between two agents → **Maestro** rules, records in `_shared.md`
- user decision (trim/color/bleed, scope, ISBN, preference) → **Maestro** asks user

## Universal hard rules (every agent)
DO: read hard-truth + `preferences.md` first; use notation macros; keep artifacts
reproducible; close-out with NEXT ACTION (PROTOCOL.md).
DON'T: edit outside your owned files; invent citations/data/results; change
`book/notation.tex`/`plotstyle.py`/geometry to dodge an error; duplicate a concept;
spawn subagents (only Maestro fans out); mark done with unresolved overfull /
unverified cites / failing build.
OK: propose changes to files you don't own (to the owner via Maestro); ask Maestro
when blocked or when a decision is the user's.
