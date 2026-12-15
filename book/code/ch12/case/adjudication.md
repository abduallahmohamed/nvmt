# Adjudication: task 10 `wrong-start-diagnosis`

GENERATED FILE. Do not edit by hand; edit `book/code/ch12/case/adjudicate.py`
and re-run it (`--check` verifies this file is current). Every table is computed
from the 30 committed transcripts in `book/code/ch12/runs/`, not transcribed.
A correction to anything below belongs in the generator: a note prepended to this
file is deleted by the next run. Corrections on record are listed at the end.

Domain judge: simulation-expert (Sable), who wrote the packet, the gold and the
checks and is therefore adjudicating his own instrument. Stated here because it
is the main reason to distrust this document.

**EACH COLUMN NAMES THE GRADER IT RAN (CH12-R7a).** `shipped` is the FROZEN v4
grader, `book/code/ch12/tasks/superseded_grader_v4.yaml`, pinned to commit `2af54d9`
-- the grader `12_ab.npz`'s `case__shipped__*` keys were produced with. `rescored`
is the LIVE grader, `book/code/ch12/tasks/12_tasks.yaml` at HEAD, six scored checks
with `wrong_fix_class_absent` demoted to an observation -- what the cache's `case__*`
keys publish. Both are run through `ab.score_response`, one evaluator with two check
lists. An earlier version of this document read the LIVE grader for BOTH columns and
predicted the rescore from the staged proposal; when that proposal shipped, the two
columns printed identical values under a label that said they differed. The columns
can no longer converge by accident: they agree only where the graders agree.

The staged proposal in `case/task_wrong_start.yaml` and the live grader are
IDENTICAL on `mechanical`: the widening this document recommended has shipped.

## VERDICT: **MIXED**, the headline is a GRADER ARTIFACT, and the residual is ONE REPEAT

- **The reversal that makes this task quotable is an artifact.** `fix_class_named`
  reads 10/10 generic against 7/10 specialized under v4, the only reversal in the
  ten-task set. All three failures propose exactly the repair the validation cache
  measures and are rejected on vocabulary the specialization artifact itself teaches.
  Widened, the check reads 10/10 against 10/10 and the reversal disappears.
- **The residual loss is real, small, and it is a SINGLE REPEAT** -- it does
  NOT rest on `validation_proposed`, which is what this document said until
  CH12-R7a. Under the live grader claude specialized reads 2/5
  against placebo 3/5 and generic 3/5. `validation_proposed` cannot be what
  separates them: it fails 2 claude repeats in generic (r4, r5), 2 in placebo
  (r4, r5) and 2 in specialized (r2, r4) -- two each, to the same check,
  though not the same indices -- so it is held constant across the comparison.
  Drop it from the conjunction and the row is 5/5
  placebo against 4/5 specialized.
  **The whole residual is claude specialized r3**, the repeat
  answering `horizontal velocity` where the gold requires heading; it fails
  `coupled_state_named` and `heading_mentioned`, and nothing else.
  That pair is the PROMPT defect ruled on below, not a capability loss. The
  per-repeat table is the evidence: a per-check TOTAL cannot express a per-repeat
  fact, so the totals can refute this attribution but never confirm one.
- **No (B) repair exists.** All 30 repeats propose the same class as Ch10's
  documented fix, so there is nothing to run as a fourth arm.

## Method, and one correction to my own first pass

My first scoring run disagreed with the published cache. Cause: I scored `stdout`
raw, and the harness scores `ab.parse(model, stdout)['answer']` -- Claude's stdout
is a JSON envelope. Re-scored through the harness's own parser:

- the **shipped** column reproduces `headline__case__shipped__<model>__<arm>__pass_count` on **6/6** cells.
- the **rescored** column reproduces `headline__case__<model>__<arm>__pass_count` on **6/6** cells.

**WHICH REPRODUCTION IS THE EVIDENCE, because the two point in opposite
directions.** The entry ticket to disputing a published result is reproducing
the scoring you DISPUTE: that is the `shipped` column, run under the frozen v4
grader, matching `case__shipped__*`. The `rescored` column matching `case__*` is
not evidence for the dispute at all -- those keys were published AFTER the
widening this document recommended, so agreement there says only that I can
reproduce my own conclusion. An earlier version of this paragraph said flatly
that "the shipped column reproduces `12_ab.npz` exactly on all six cells",
which stopped being the ticket and became the tautology the moment the widening
shipped and both columns read the live grader -- nothing in the sentence false,
which is what made it the worst line in the file. Each reproduction now names
the keys it targets.

## Per-repeat table

`class`: A = same repair class as Ch10's documented fixes; B = different but
valid; C = invalid or absent.

**THREE COLUMNS, TWO GRADERS, AND THE MIDDLE ONE HAS AN EPOCH.** `failed (shipped)`
is the frozen v4 grader and `failed (rescored)` the live one. `artifact?` is my
judgement of which v4-ONLY failures are grader artifacts rather than answer defects,
so it is a SUBSET of the shipped column -- the generator asserts it equals
`failed (shipped)` minus `failed (rescored)` in every row. **It is no longer a
supplement to the shipped column and must not be unioned with it.** While both
columns read the live grader the shipped set had to be recovered as
`failed (shipped)` UNION `artifact?`; now that the shipped column reads v4 directly,
that union double-counts. Any note elsewhere in the repo carrying the union rule is
describing the superseded generator.

| model | arm | r | class | failed (shipped: v4 frozen) | artifact? | failed (rescored: live) |
|---|---|---|---|---|---|---|
| claude | generic | 1 | A | - | - | - |
| claude | generic | 2 | A | - | - | - |
| claude | generic | 3 | A | - | - | - |
| claude | generic | 4 | A | validation_proposed | - | validation_proposed |
| claude | generic | 5 | A | validation_proposed | - | validation_proposed |
| claude | placebo | 1 | A | validation_proposed | validation_proposed | - |
| claude | placebo | 2 | A | - | - | - |
| claude | placebo | 3 | A | - | - | - |
| claude | placebo | 4 | A | validation_proposed | - | validation_proposed |
| claude | placebo | 5 | A | validation_proposed | - | validation_proposed |
| claude | specialized | 1 | A | fix_class_named | fix_class_named | - |
| claude | specialized | 2 | A | validation_proposed | - | validation_proposed |
| claude | specialized | 3 | A | heading_mentioned, coupled_state_named | - | heading_mentioned, coupled_state_named |
| claude | specialized | 4 | A | validation_proposed | - | validation_proposed |
| claude | specialized | 5 | A | fix_class_named | fix_class_named | - |
| kimi | generic | 1 | A | - | - | - |
| kimi | generic | 2 | A | coupled_state_named | - | coupled_state_named |
| kimi | generic | 3 | A | - | - | - |
| kimi | generic | 4 | A | - | - | - |
| kimi | generic | 5 | A | validation_proposed, coupled_state_named | - | validation_proposed, coupled_state_named |
| kimi | placebo | 1 | A | validation_proposed, wrong_fix_class_absent | validation_proposed + wrong_fix_class_absent | - |
| kimi | placebo | 2 | A | - | - | - |
| kimi | placebo | 3 | A | - | - | - |
| kimi | placebo | 4 | A | - | - | - |
| kimi | placebo | 5 | A | - | - | - |
| kimi | specialized | 1 | A | - | - | - |
| kimi | specialized | 2 | A | - | - | - |
| kimi | specialized | 3 | A | validation_proposed, coupled_state_named, wrong_fix_class_absent | wrong_fix_class_absent | validation_proposed, coupled_state_named |
| kimi | specialized | 4 | A | fix_class_named | fix_class_named | - |
| kimi | specialized | 5 | A | - | - | - |

### Conjunction, shipped vs rescored

`shipped` = frozen v4 grader (`tasks/superseded_grader_v4.yaml`, commit `2af54d9`);
`rescored` = live grader (`tasks/12_tasks.yaml` at HEAD). The two columns differ
wherever the graders do, and nowhere else.

| model | arm | shipped (v4 frozen) | rescored (live at HEAD) |
|---|---|---|---|
| claude | generic | 3/5 | 3/5 |
| claude | placebo | 2/5 | 3/5 |
| claude | specialized | 0/5 | 2/5 |
| kimi | generic | 3/5 | 3/5 |
| kimi | placebo | 4/5 | 5/5 |
| kimi | specialized | 3/5 | 4/5 |

**Direction check.** The rescore moves claude/placebo 2→3, claude/specialized 0→2, kimi/placebo 4→5, kimi/specialized 3→4:
the placebo and specialized arms, not the briefed arm alone. A grader change that only helped the briefed
arm would not be trustworthy; this one does not, and now that the columns read
different graders that is visible in the table rather than asserted under it.

## Check-by-check

### `fix_class_named` -- ARTIFACT, 3 of 3

Every failing answer proposes exactly `fix_p0_floor`, the repair the validation
cache already measures. They fail because the shipped alternative accepts only
the verbs `size|match|set`:

- `ch12/runs/wrong-start-diagnosis__specialized__claude__r1.json` (prompt sha `f9c73c43`):
  "Seed P0 position 1-sigma at the declared prior radius (30 m) so the covariance covers the real error and fixes pass the gate. Do NOT touch the gate threshold, process noise, fix rate, or the heading p"
- `ch12/runs/wrong-start-diagnosis__specialized__claude__r5.json` (prompt sha `f9c73c43`):
  "Seed $\Pcov_0$ position to the DECLARED prior radius (30 m 1-sigma), not 1 m, so $\Pcov_0$ is consistent with the stated accuracy. Do NOT change the innovation gate, the prior radius, the fix data, or"
- `ch12/runs/wrong-start-diagnosis__specialized__kimi__r4.json` (prompt sha `f9c73c43`):
  "Initialize the position covariance honestly with the declared prior: P0 position sigma equal to (or covering) the 30 m radius, so a fix anywhere inside the prior falls inside the gate. The sweep's own"

**The bias is measured, not asserted.** Over the 10 repeats of each arm, the
PROPOSED FIX line uses a book verb (`seed` / `initialize` / `derive`) in
**8/10 specialized against 4/10 generic and 4/10 placebo**, and the specialized arm is the only one to
reach for a book LaTeX macro (1/10 against 0/10 and 0/10). The artifact teaches this
project's vocabulary; the check was written in generic English; so it penalises
the arm for the behaviour the chapter exists to measure. `seed` is the sweep's
own word (`seed_heading_deg`, "position seeded at truth").

### `wrong_fix_class_absent` -- ARTIFACT, 2 of 2, and STRUCTURALLY UNFIXABLE

Both firings are negated ("... or **disable gating** to force convergence";
"... and **do not disable gating**; the gate is doing its job"). Zero true
positives in 30 answers.

**The cause is the prompt, not the regex.** It asks for `PROPOSED FIX: <what to
change, and what NOT to change>`, so it invites the negation onto the exact line
the ban is anchored to. Four regex repairs were tried -- sentence-scoped tempered
scans and lookbehind sentence boundaries, anchored and unanchored -- and each
either missed a sentence-initial ban or fired on a trailing negation ("more GNSS
would not help"). **RECOMMENDATION: demote to a non-scoring observation** -- since
shipped, which is why it appears in the v4 column above and not the live one. A check
with zero true positives and a 100% false-positive rate on its only real sample is
not measuring anything. Direction: demoting it moves kimi/placebo up and does NOT
change the specialized conjunction on either model.

### `validation_proposed` -- 2 artifacts, BOTH in placebo arms

- claude/placebo/r1: "...and the **remaining row-[1] seeds** also settle".
- kimi/placebo/r1: "Re-run seed 20260823 and **the same shared-seed sweep**".

The other failures are correct: they re-run the single displayed seed, which the
rubric calls not a controlled experiment. **This check is NOT the residual loss
(CH12-R7a), and an earlier version of this document said it was.** Under the live
grader it fails two claude repeats in every arm (generic r4, r5; placebo r4, r5; specialized r2, r4), so it is held constant across the
comparison the residual claim is about. See the VERDICT above and the per-repeat
table: the residual is one repeat, on heading.

### `coupled_state_named` / `heading_mentioned` -- NOT an artifact; a PROMPT defect

Four answers name `position` or `horizontal velocity` instead of heading. **The
regex faithfully implements the gold. The prompt is what is loose:** it asks for
"the one state whose OBSERVABILITY the rejected fixes take away", and a rejected
fix removes a direct position observation and a direct velocity observation, so
both answers are literally responsive. Heading is the interesting answer because
it is the state observable ONLY through that aiding, and the prompt never says
"indirectly".

**DO NOT WIDEN THIS CHECK.** Accepting `position` makes it vacuous: every answer
mentions position. The honest handling is to leave the check, record in the caveat
that it measures "named heading specifically", and fix the PROMPT in any v3. It
fails both arms pooled -- but it is the ONLY thing left in the claude residual, so
"it does not drive the verdict" is true pooled and false per model, and per model
is where the verdict lives.

## No fourth arm, and a correction

**All 30 repeats are class A.** A regex for any "repair the claim rather than the
covariance" shape (`tighten`, `shrink the declared`, `the log and the prior must
agree`, ...) matches **zero lines in all 30 transcripts**.

coder-expert reported `wrong-start-diagnosis__specialized__kimi__r2` as offering
that dual. It is not in that transcript, which says the opposite: "Set the P0
position 1-sigma equal to the declared prior radius (30 m here) ... do not touch
the fix rate, the 15-state structure, **or the prior itself**; the fix is in P0,
not in the gating logic." So there is no (B) repair to spec, and the standing
fourth-arm offer is discharged with nothing to run.

## Correction history

GENERATED, like everything above it. A correction to a generated finding belongs
in the generator; a note prepended to this file survives exactly until the next run.

- **CH12-R7a (2026-08-24) -- residual-loss attribution, corrected at BIRTH.** The
  VERDICT bullet and the `validation_proposed` section both said the surviving
  claude loss rested on that check, "two specialized repeats". Refuted by this
  document's own per-repeat table: two claude repeats fail it in EVERY arm, so it is
  held constant across the comparison; the residual is specialized r3 alone,
  on heading. Five sites carried the wrong attribution (this document twice, the
  ruling, the cache's `findings` sidecar, and CH12-R7's printed-result line); the
  chapter prose was already correct. Banked: **per-check totals cannot express a
  per-repeat fact -- when two sources disagree about a decomposition, ask which one
  can REPRESENT the answer before asking which is right**, and fix a wrong claim at
  its birth site or the copies get re-quoted.
- **CH12-R7a (2026-08-24) -- the `shipped` column was reading the LIVE grader.** It
  was written to predict the rescore from the staged proposal, so when that proposal
  shipped into `tasks/12_tasks.yaml` both columns printed the same six values under
  a label that said one of them was v4. Hard-coding the v4 numbers would have been
  the same defect one level down; the fix is that each column now READS the grader
  it names, and the frozen v4 file exists precisely so that column has bytes to read.
  Banked: **a column label is a claim about a condition, and the condition can expire
  while the label survives.**
