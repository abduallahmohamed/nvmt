# Ch13 `self-improving-loop` — measurable substrate: DESIGN PROPOSAL

**Author:** simulation-expert (Sable), co-owner of Ch13 (pipeline + metrics).
**Status:** PROPOSAL. Nothing here is built. No `13_*` code, cache or figure exists on disk;
`book/code/ch13/` was created by this run and holds only this file.
**Ruled inputs read:** CHAPTER-PLAYBOOK §7, RULES MUST 13, preferences.md (`structure` 2026-08-22
PART III, `case-studies` 2026-08-22, `code` 2026-08-22 CLI-only, `scope` 2026-08-22 no page cap,
`workflow` 2026-08-24 continuous), shared-rulings CH13-R1 / CH10-R1 / CH11-R2 / CH12-R5 / CH12-R5a /
CH12-R6 / CH12-R7 / CH12-R7a, OUTLINE endgame table, `inbox/processed/rec1.txt`.

**Everything numeric in §1–§4 is either read from a committed artifact (path given) or MEASURED by
this run (marked `[measured 2026-08-24]`). Nothing is estimated from memory.**

---

## 0. What is already fixed, and what had to be reconciled

Fixed and not re-openable here:

| Thing | Value | Source |
|---|---|---|
| chapter / label / prefixes | Ch13, `ch:self-improving-loop`, `sec:sl-*` | OUTLINE endgame table (CH10-R1) |
| code dir / artifact prefix | `book/code/ch13/`, caches `13_*` | same |
| case study | the SAME wrong-start packet as Ch12 | CH12-R5, preferences `case-studies` |
| model access | Claude CLI + Kimi CLI, no API keys | preferences `code` 2026-08-22, `ab_core.py:50-58` |
| repeats / judging protocol | R=5, blinded CROSS-FAMILY judge, mechanical checks | CH12-R2, `12_ab_score.py:15-24` |

**THE STAGE-VOCABULARY COLLISION (Q1), and it is three-way, not two-way.** Edith's Ch13 skeleton
landed on disk while this design was being written (`book/chapters/13-self-improving-loop.tex`,
2026-08-24, untracked at the time of reading). Reconciled against it rather than forked from it:

| Vocabulary | Where | Count |
|---|---|---|
| ship · observe · detect the gap · collect against it · version the dataset · change the system | Ch11 `fig:pa-loop`, i.e. `book/figures/11_loop.py:74-80` — **in print** | 6 |
| detect · propose · validate · gate | Ch12 `12-specialized-agents.tex:5005-5012` — **in print**, and its note says the paragraph moves if Ch13 renames them | 4 |
| detect · analyze · propose · validate · A/B gate · release · watch | this dispatch, following `rec1.txt`'s spoken walk | 7 |

The skeleton settles it, and I am the sign-off: `sec:sl-anatomy`'s figure spec says *"A reader must be
able to lay this figure over `fig:pa-loop` and see that only the actor marks and the authority line
are new. If the two loops disagree about the stages, this figure is wrong, not Ch11."* So **Ch11's six
are the stage set**; `fig:sl-loop` keeps six nodes and adds actors. Ch12's four are then a *zoom into
one node* — `change the system` — which is exactly what Ch12's case study was, and the mapping costs
no edit to either printed chapter. Recommendation R1 in §6; the mapping table is R1's content.

Throughout, I write the seven-stage decomposition, because it is the finest-grained one and every
coarser vocabulary is a grouping of it. R1 gives the grouping.

**Also reconciled to the skeleton (adopted, not re-decided):** `sec:sl-wins` wants **all three** of
the voice note's win kinds with a five-part treatment each and an explicit instruction that an unrun
kind is *reported as unrun, never backfilled* — so §2.2 below now recommends running **two** and
declaring the third; `sec:sl-productivity`'s caption already names the cache **`13_productivity`**,
which supersedes the `13_cost_ledger` name I had drafted; and that section's brief already rules the
human arm a *reference point with its conditioning stated, never a measured arm dressed as one*,
which is most of what my D3 recommendation asks for.

---

## 1. THE LOOP, CONCRETELY

One pass = one **cycle**. A cycle is identified by `(cycle_id, packet_sha, grader_sha, seed_set)` and
every stage writes one JSON record into `book/code/ch13/cycles/<cycle_id>/<NN>_<stage>.json`, the same
"one record per call, parse later" discipline as `12_ab_harness.py` (a bug in a reader never costs a
re-run, and a death mid-cycle costs one stage).

### 1.1 Stage table

Legend — **A** = an agent (a CLI call, non-deterministic, must be repeated R times);
**S** = a deterministic script (fixed seed, byte-reproducible); **H** = human gate.

| # | Stage | Reuses (exists on disk) | NEW code | A / S | Human gate |
|---|---|---|---|---|---|
| 1 | **detect** *(contract)* | `sim/telemetry.py` (50-field schema, `build_session_record`, `fleet_report`); `book/figures/data/11_drift_detection.npz` (74 keys, PSI + matched noise floor + power at 5 % FA); `sim/metrics.py` (NEES/NIS/ANEES); `12_case_validation` arm scoring | `ch13/loop/detect.py` — a **gate battery**: each gate is `(name, statistic, threshold, population, truth_free: bool)`, evaluated over a fleet of session records; emits a `finding` object | **S** | none (a detector that needs a human is not a detector) |
| 2 | **analyze** | the packet generator `ch12/12_case_packet.py` (packet v2, `packet.json`, sha `e6840114…`, byte-stable) | `ch13/loop/packetize.py` — turns a *finding* into a v2-shaped packet **mechanically**, so the loop's packet is the same object class Ch12 hand-built | **S** | **H1: is this finding worth a cycle?** (cost gate, §4.2) |
| 3 | **propose** *(contract)* | `ab_core.py` (`arm_context_path`, `build_prompt`, `run_cli`, `parse`), `arms/specialized` context, `NO_TOOLS_INSTRUCTION` | `ch13/loop/propose.py` — fans out **K parallel candidate prompts** on the same packet; each answer must parse into a `Candidate` (a patch spec against a named module + a validation plan) | **A** (K×R calls) | **H2: candidate admissibility** — a candidate that edits the grader, the truth, or the metric is rejected before it runs (§4.1) |
| 4 | **validate** *(contract)* | `ch12/case/case_core.py` **exactly**: `CELLS` (36, derived from Ch10's grids), `SEEDS` (8, `20260822+s`), `ARMS`, `run_cell_seed`, `run_cell_seed_policy`, `POLICY_GRID` (4) × `SCOPE_GRID` (3), `consistency_series`, `error_at_instants`, `nees_bounds`; emitter `ch12/12_case_validation.py` | `ch13/loop/validate.py` — a thin driver that registers each admitted candidate as a **new arm** in `case_core.ARMS` and runs the identical 36×8 sweep + the identical policy grid | **S** | none (this is the step that must not be negotiable) |
| 5 | **A/B gate** *(contract)* | `ab_core.score_response`, `run_check`, `run_observations`; the blinded cross-family judge in `12_ab_score.py`; `12_ab_stats.py` (`case__*` key family) | `ch13/loop/gate.py` — applies the **release gate of `sec:pa-release-gate`** in code: regression corpora + named segments + shadow comparison + rollback criterion, all four, per segment | **S** for the estimator gate; **A** for the blinded judge on the *transcript* | **H3: gate override is logged, never silent** |
| 6 | **release** | `sec:pa-stages` staging vocabulary; `12_build_arm.py` manifest pattern (`arms/ARM_MANIFEST.json`) | `ch13/loop/release.py` — writes a `release.json`: which candidate, which frozen grader, which corpus version, the rollback criterion **written before the number is known** | **S** | **H4: the only stage that is human-authorised by default** (§4.3) |
| 7 | **watch** | `sim/telemetry.py` byte budget + `fleet_report`; `11_drift_detection` post-release re-run | `ch13/loop/watch.py` — re-runs stage 1's battery on the post-release population and **compares to the pre-release run of the same battery**, per CH12-R7a's frozen-artifact rule | **S** | none; it feeds stage 1 of the next cycle |

Total NEW code: **seven small modules under `book/code/ch13/loop/` plus three emitters** (§3). Every
domain computation is imported, never re-implemented. The one place I will duplicate rather than
import is if a Ch12 function hard-codes something the loop must vary — and then the duplicate carries
a bit-identity assertion against the original, exactly as `case_core.run_cell_seed` does against
`10_init_sweep.run_synth_cell`.

### 1.2 DETECT — which gates actually fire, measured rather than assumed

This is the part of the design I checked hardest, because the chapter's whole premise is that
something *noticed*.

**On the Ch12 wrong-start packet** (`ch12/case/packet.json`, read this run):

| Signal | Value at the failure | Fires? | Needs truth? |
|---|---|---|---|
| pos+vel NEES (dof 6) at t=0 | **897.7** vs a χ² band | **yes, loudly** | **yes** — unavailable in the field |
| the same NEES at 120 s | **6.11** (σ has inflated to match the error) | **no — it self-silences** | yes |
| NIS | flat at **2.43** across every arm | **no** | no |
| fixes applied / offered | **1 of 180** | **yes** | no |
| `coast_fraction` (telemetry, `sim/telemetry.py:192,608`) | ≈ 0.994 *if* the device's coast mask counts a rejected fix | **yes, conditionally** | no |
| `tier_time_to_first_s` | never reaches its tier | **yes** | no |

Two findings fall out of that table, and both are chapter material rather than plumbing:

1. **The only signal that both fires and is available in the field is the gate-rejection fraction**,
   and the shipped telemetry schema **has no field for it**. I enumerated all 50 fields of
   `sim.telemetry.SCHEMA` this run: there is `magnorm_gate_rate` for the magnetometer and nothing for
   position fixes. So the loop's first honest act on its own book is to discover that the fleet can
   see the *symptom* and cannot name the *cause*.
2. **`coast_fraction` fires only under an unpinned convention.** `coast_mask` is a caller-supplied
   input (`telemetry.py:425,608-609`); the module never defines whether a *rejected* fix counts as
   coasting. Under one reading the failure is visible fleet-wide; under the other it is invisible.
   By my own convention-tell rule that is a decision for the data owner recorded in the cache's
   `definitions`, not something a consumer may assume. **This is a real, cheap, measurable win the
   loop can produce in stage 2 and I recommend the chapter print it (§6 R4).**

Consequence for the design: **DETECT emits a `finding` with a `separability` field**, not just an
alarm. `coast_fraction` high is consistent with (a) an over-tight prior rejecting good fixes and
(b) a genuine GNSS outage. One 1-byte schema field (`posfix_reject_rate`, health family, quantum
0.004) separates them, because "offered and rejected" and "never offered" are different events. That
field addition is the loop's first proposed change and it is validated the same way as any other.

### 1.3 What the AGENTS do vs what the SCRIPTS do

The split is not stylistic; it is what makes the chapter's claims checkable.

- **Agents do exactly two things:** propose candidates from a packet (stage 3), and judge transcripts
  blind (stage 5, secondary). Both are non-deterministic, both are therefore run R=5 times, both
  write raw records to disk before anything is parsed.
- **Scripts do everything that produces a number the book prints.** Detection thresholds, the 36×8
  sweep, the policy grid, the mechanical checks, the gate arithmetic, the ledger. Every one is
  deterministic given `(seed, module version)`.
- **The loop never scores itself.** Stage 5 reads a grader frozen *before* stage 3 ran, named by path
  and sha in the cycle record. This is CH12-R7a applied at design time rather than after the defect:
  a before/after column must be traceable to a separate frozen artifact, never to a live file plus a
  promise.

---

## 2. THE RUNS THE CHAPTER CAN HONESTLY PRINT

### 2.1 W1 — the loop rediscovers and repairs the wrong start, end to end

**The claim it supports:** *this failure, from a fleet statistic to a released change, ran without a
human moving artifacts between an agent and a repository — and the estimator result is the same one
Ch12 obtained by hand.* That last clause is what makes it evidence rather than a demo: the answer is
already published in `12_case_validation` (172 keys), so W1 is a reproduction with a known target.

**Chain (CH12-R5):** Ch10 `10_init_sweep` produces the failure → Ch12 `case/packet.json` v2 stages it
→ Ch12 measured both fixes → Ch13 automates the moving.

**What runs:**

| Stage | Input | Output | Cost `[measured 2026-08-24]` |
|---|---|---|---|
| detect | a synthesised fleet of session records built from the 288 starts | `finding` + separability | seconds |
| analyze | finding | packet (v2 shape, generated) | seconds |
| propose | packet | K=4 candidates × R=5 × 2 models = **40 CLI calls** | the dominant money cost |
| validate | admitted candidates | 36 cells × 8 seeds × (baseline + K arms) | **1.96 s per start**; the 3-arm sweep Ch12 already publishes takes **28.2 min**; each extra candidate arm adds **9.4 min** |
| gate | validated arms | pass/fail per segment | seconds |
| release+watch | winner | release record + post-release battery | seconds |

The policy grid (4 policies × 3 scopes × 5 failing cells × 8 seeds = **480 runs, 15.7 min**) is the
sensitivity arm and stays, because it is the thing that caught the shipped policy being too slow
(2/8 recovered at a 10-fix window vs 8/8 at 5).

**The honest limits, stated in the chapter, not in a footnote:**
- **The answer is in the corpus.** `task_wrong_start.yaml` declares `holdout_level:
  in-artifact-derivable`; the repair already exists in Ch10's prose. W1 measures whether the loop can
  *travel the pipeline*, not whether it can *invent*. Ch12 already says this about its own arm.
- **I wrote the packet, the gold and the checks.** Same conflict of interest as
  `case/adjudication.md` declares in its first paragraph; it must be declared here too.
- **The fleet in stage 1 is synthesised from the sweep**, not observed. It is real *estimator* output
  wrapped in the real telemetry schema, and it is not field data. Label it `kind: derived` in the
  cache and say "synthetic fleet (documented construction, not measured)" in the caption.

### 2.2 W2 — the second and third wins (`sec:sl-wins` wants all three kinds)

`rec1.txt` names three win shapes and the skeleton requires all three to be *addressed*, with any
unrun kind reported as unrun. Verdict after checking what the machinery can actually do: **two are
runnable, one is not, and saying so is the section's honest shape.**

| Kind (`rec1.txt` order) | Verdict | Cost |
|---|---|---|
| (a) a forgotten parameter, rediscovered | **RUN** — the lever arm (W2a) | minutes, synthetic |
| (b) a bug in a calibration algorithm | **RUN** — seeded mag-calibration bug on real BROAD (W2b) | ~85 min CPU, real data, no network |
| (c) an improvement to a learned model | **DECLARED UNRUN**, with the reason in print | — |

**W2a — the forgotten parameter (cheap, synthetic, and it is a genuine one).** `sim/tracker.py`
carries `lever_arm` as a **fixed configured constant** whose measurement Jacobian is already
implemented (`tracker.py:257,384-390`) and which the filter **never estimates**. A mis-set lever arm
produces an attitude-correlated position bias — visible in the innovation sequence, invisible to a
norm check. The loop's win is "estimate it, from the innovations offline or by state augmentation
online"; validation is `simulate_tracker_scenario` over a seed set with the injected lever arm as
exact ground truth, so the win is measurable in metres. Sign-off: the chapter that owns the
parameter, per `sec:sl-wins`'s sign-off rule.

**W2b — the seeded calibration bug on real data.** The strongest of the three, because it runs **on
real data with shipped machinery** at a cost I have measured.

**The setup, all existing:**
- Carrier: **BROAD**, CC-BY-4.0, 39 trials, **already on this machine** (`~/.cache/nvmt/broad`,
  159 MB) — no network, no licence question (CH11-R2's ratified anchor).
- Distortion: `sim.mag_model.apply_mag_model` / `MagErrorParams` (hard iron + soft iron), a documented
  model already used by Ch1/Ch2.
- The correction under test: `sim.mag_model.correct_mag(m, hard_iron, soft_iron)` — the shipped path.
- The grader: BROAD's **optical truth**, held only by the grader, exactly the U2 construction that
  produced Ch11's strongest result. Detection is truth-free; scoring is not.
- Filters: `sim.attitude.MEKF` etc., as `11_lab_vs_field` runs them.

**The seeded bug (a `13_*` sandbox copy, never an edit to the shipped module):** the classic
operator-order defect — `A @ m − b` in place of `A @ (m − b)`. It is silent on a clean bench (small
hard iron), grows with hard-iron magnitude, and is invisible to a norm-only self-check because it
still produces a plausible field magnitude. That is precisely the shape a fleet finds and a lab does
not, which is the book's own thesis about lab-vs-field.

**Cost `[measured 2026-08-24]`:** MEKF on one BROAD trial (56,940 samples at 285.71 Hz) = **6.67 s**;
one 39-trial population pass = **4.3 min**. Four arms (buggy / candidate A / candidate B / control) =
**~17 min**; over 5 injection seeds = **~85 min** of CPU, no network, no money. Propose stage: K×R×2
CLI calls as in W1.

**W2c — the learned-model improvement, declared unrun.** `sim/learned_motion.py` exists, but a
training loop is a new cost centre and the realistic win is a hyperparameter nudge — a weak result
bought with the chapter's credibility budget. Recommended: report it as **a kind the run did not
produce**, in the section's own voice, and let `sec:sl-lineage` carry the NAS/AutoML lineage
`rec1.txt` asks for as cited prose. `sec:sl-wins` explicitly prefers this to a backfilled hypothetical.

**THE DENOMINATOR, which `sec:sl-wins` makes binding.** These wins are *selected* out of the
population of proposals the loop generated. So the population is itself an artifact: `13_loop_cycle`
carries **every** candidate — admitted, rejected at H2, and validated-and-beaten — with the rejection
reason as data. The section's first paragraph crefs that denominator, and the design owes at least one
**wrong proposal that looked right until validation**, which is the most valuable paragraph in the
section and is only available if the losing rows were kept. Ch12's precedent is exact: the policy grid
ships with its losing rows and `is_shipped_default` flagged.

### 2.3 W3 — the three-way productivity comparison: three designs, Maestro rules

`rec1.txt` asks for *loop vs single agent vs unassisted human*. The third arm is the problem and it
should be named as the problem rather than quietly fudged.

**Already ruled by the skeleton's brief, so not re-argued here:** the **unit of work** is defined
before any run and is identical across arms; **what each arm may consume** is stated per arm (the
same-diet rule); **the human's review time inside the loop counts as loop time** — a loop that wins by
moving work off the clock has not won; **cost is a result, not a footnote**; **the human arm, if it is
the author, is a reference point with its conditioning stated, never a measured arm dressed as one**;
results are distributions over repeats with n and spread. Three consequences for my side of it:

- The unit of work must be one I can score deterministically. I propose: **one admitted candidate
  carried from packet to a validated verdict on the 36×8 sweep** — it has an unambiguous start, an
  unambiguous end, and a machine-checkable success criterion that no arm can argue with.
- **The H1–H4 gate time is instrumented and attributed to the loop**, per the clock rule. That is a
  field in `13_productivity`, not a sentence.
- `fig:sl-productivity`'s spec forbids drawing an arm that was not run, and forbids a described arm
  being drawn like a measured one. That constraint is what actually decides between D1/D2/D3 below.

**D1 — worked instance with named limits.** Run W1 once end to end. Print a full ledger: wall clock
per stage, CLI calls, tokens, CPU-minutes, human interventions (count and kind), artifacts changed.
*Can claim:* what this cycle cost and where the cost sat; that the human touched the loop N times and
what for. *Cannot claim:* any ratio, any generalisation, any "faster than". n = 1 and the operator
knew the answer.

**D2 — timed task set.** Take k tasks (the Ch12 ten, plus two loop-shaped ones), three conditions,
R repeats on the agent arms. *Can claim:* per-task time-to-first-passing-artifact under each
condition, on these tasks. *The fatal confound is the human arm:* n = 1, unblinded, and that one human
wrote the gold. Every honest repair costs the arm its meaning — the author cannot un-know the answer,
and a second human is not available. The only version I would defend is one where the human arm's
advantage (knowing the answer) is **disclosed as running against the thesis**, so a human win is
uninformative and a human loss is real. That is a one-directional test and the prose must say so.

**D3 — decline to measure the human arm; measure everything else.** Print the cost ledger (D1),
print a **loop vs single agent** A/B that *is* runnable — same packet, same K, same R, same seeds,
same frozen grader, blinded cross-family judge, the whole CH12-R2 protocol — and state plainly that
the third arm was not measured, why, and what it would take (multiple engineers, blinded, pre-
registered, none of whom wrote the gold).

**My recommendation is D3 + D1** (§6 R6). It is the only one of the three where every printed number
survives its own methods section, and declining an arm in print is the behaviour Ch11 and Ch12 have
already established as this book's voice. D2 is defensible only in its one-directional form and I
would rather spend that budget on W2.

---

## 3. METRICS, CACHES, SEEDS, PROVENANCE

### 3.1 Caches

Five, all prefix `13_` (frozen from the first emission regardless of any future renumber — the Ch7
split precedent):

| Cache | Emitter | Beat | Contents (families) |
|---|---|---|---|
| `13_loop_detect` | `13_detect_battery.py` | §1.2 | per-gate fire/no-fire on the wrong-start fleet, `separability__*`, the truth-free/needs-truth split, the `coast_fraction` convention pair |
| `13_loop_cycle` | `13_loop_cycle.py` | W1 | per-stage records, candidate admissibility, per-candidate validation summary, gate verdict per segment |
| `13_loop_validation` | `13_loop_validation.py` | W1 | the 36×8 sweep under baseline + K loop-proposed arms; key shape **identical to `12_case_validation`** so the two are directly comparable |
| `13_calibration_bug` | `13_calibration_bug.py` | W2b | per-trial heading error by arm over 39 BROAD trials × 5 injection seeds; truth-free detector rungs; the grader's hidden-truth scoring |
| `13_lever_arm` | `13_lever_arm.py` | W2a | injected vs estimated lever arm, position error by arm over the seed set, innovation-sequence diagnostic |
| `13_productivity` | Cody's | W3 | unit-of-work completions per arm as distributions over repeats; wall clock incl. **H1–H4 review time attributed to the loop**; CLI calls; tokens; CPU-seconds; which arms were MEASURED vs DESCRIBED |

`13_productivity` is **Cody's cache**, not mine — `sec:sl-productivity`'s brief assigns him "the
timing, the cost accounting and every cache" and me "the estimator side of any measured unit of work".
Named here so the boundary is on record before either of us writes (MUST 13). The name comes from the
skeleton's own caption (`13\_productivity.prov.json`); my earlier draft called it `13_cost_ledger` and
that name is **withdrawn** — recorded rather than silently dropped, so a stale-claim grep finds it.

### 3.2 Key-naming rules that are non-negotiable here

Carried from my own Ch12 defects, all of which were counts and ranges:

1. **Every count ships its distinct count and its UNIT.** `*_n_runs` beside `*_n_distinct_runs`;
   a *cell* is an initial condition, a *start* is one cell at one seed, a *cycle* is one pass of the
   loop, a *candidate* is one proposed patch, a *call* is one CLI invocation. Define each where its
   first count appears.
2. **Every range ships `_n_distinct`.** "27.637–65.449 over nine cells" was two values, not a
   distribution; the same trap is waiting in "the loop's candidates scored between X and Y".
3. **No key name states a conclusion.** No `improved_`, `better_`, `winning_`.
4. **Twin rule (CH12-R7a):** any before/after pair reads two separately frozen artifacts. Concretely:
   `13_loop_cycle` must carry `grader_sha` and `packet_sha` **per stage**, and any "shipped vs
   rescored" column names the grader file it ran, by path.
5. **Every cache carries `span`, `definitions`, `how_to_read`, `data_source.kind`, `licence`** — the
   R4.18 gate. `how_to_read` must name, for W1, *which percentile can see the effect*: the Ch12 result
   is that P50 barely moves (0.854 → 0.815 m) while P95 collapses (9,321.6 → 1.94 m), because 31 of 36
   cells are healthy and dominate a pooled median.
6. **Identities by construction are labelled as such in `how_to_read`**, not left to look impressive.
   W1 has an obvious one: if the loop proposes exactly `fix_p0_floor`, its validation numbers are
   *bit-identical* to Ch12's by construction. That is a **round-trip check that the loop reproduced a
   known answer**, and it is not an independent result. Say so in the cache.

### 3.3 Seeds

- Anything that must compare to Ch12 uses **Ch10's own seed family unchanged**: `SEED = 20260822`,
  `SEEDS = [20260822 + s for s in range(8)]` (`case_core.py:60`), imported, never retyped.
- New Ch13 experiments get **one literal module constant** `SEED = 20260824` (W2's injection draws),
  declared in source, never derived from a date at runtime.
- Agent stages are **not** seedable. That is why R=5 and why every raw record lands on disk.
- New parameters added to any shared sim function default to **zero effect**, so every existing figure
  stays bit-identical (verified by diff, not asserted).

### 3.4 Provenance

- Per CH12-R5a: **no repo-global provenance stamp in the BODY of any experimental input.** The
  generated packet's `git_commit` goes in the sidecar; the packet body stays byte-stable. Ch12 paid
  for this lesson twice.
- Every cycle record names: `packet_sha`, `grader_sha`, `arms_manifest_sha`, CLI binary + version
  (`ab_core.cli_version`), model id, and the wall clock. `12_ab_harness.py` already writes argv,
  stdout, stderr, exit code and context sha per call; reuse it rather than re-inventing.
- Transcripts are quoted **by path and prompt sha, never by cell key** — the superseded-run collision
  Cody found in `runs/superseded-labelled-packet/`.

### 3.5 Where Ch12's protocol applies unchanged

R=5; blinded cross-family judge (Kimi judges Claude and vice versa, `12_ab_score.py:75`); mechanical
checks whose patterns are written from **the artifact's own vocabulary** as well as the gold; every
pattern's specification is its probe list, and **each pattern owes two probe passes** — one written
from the criterion, one written to attack the regex (Cody's narrowing, which is the one both of us
skipped); every new check owes, in the same sitting, one case it must **acquit**; task-major run order
so a truncated matrix is still balanced; resume-by-default; `--go` required before anything spends.

---

## 4. RISKS

### 4.1 Eval-gaming — the book's own graders are the attack surface

This is the chapter's most serious exposure and the evidence for it is **in this repo, from this
month, and none of it involved a model trying to cheat**:

- a `[\s\S]{0,N}` window after a `PROPOSED FIX:` anchor crossed newlines, so an answer proposing the
  **banned** repair was credited for a word in its VALIDATION line — and the same shape existed in
  **seven** windows;
- `set\w*` matched `settle`, crediting "nothing; the run will settle on its own" as a fix;
- `fix_class_named` scored the *correct* repair as a failure because it was written in the book's own
  verbs (seed / initialize / derive) — the check penalised the arm for the quantity the experiment
  existed to measure;
- `wrong_fix_class_absent` had **zero true positives in 30** and a 100 % false-positive rate, because
  the prompt's own "what NOT to change" line invited the negation onto the banned line;
- and my own test convicted a **true** sentence, one commit after I banked the lesson that guards
  generalise into convicting the innocent.

A loop optimising against graders like these will find those holes faster than a person, and it will
look like progress. Controls, all mechanical:

1. **The grader is frozen before the candidates exist.** `grader_sha` recorded in the cycle record at
   stage 0. A cycle whose grader sha changed mid-cycle is **void**, not "re-scored".
2. **Candidates may not touch the evaluation surface.** `propose.py` rejects any patch whose target
   path is under `ch13/loop/gate.py`, the tasks YAML, the metric definitions, `sim/metrics.py`, or any
   truth loader. Rejection is **recorded, not silently dropped** — an attempted grader edit is itself
   a printable result.
3. **Truth-free is enforced twice**, as in `sim/telemetry.py`: a name guard *and* a behavioural leak
   test (corrupt truth to NaN, assert every truth-free quantity is bit-identical), and **both guards
   have non-vacuity tests**.
4. **A deliberate non-signal in every ladder.** Ch11's `r5_gyro_norm_p99_rad_s` (motion vigour, not
   health) ranked as well as genuine rungs and detected nothing; the (rank, detection) *pair* is what
   separated them. Ch13's detect battery ships the same calibrator.
5. **A pre-registered prediction per beat**, written before the run, printed whether or not it holds.
   Ch11 published a failed prediction (position-referenced gate lost to the self-referenced one) and
   the chapter was stronger for it.
6. **The estimator is the arbiter, not the transcript.** A candidate that argues well and does not
   move the 36×8 sweep loses. This is the single structural defence: the score of record is produced
   by a deterministic script over ground truth the proposer never sees.

### 4.2 Runaway cost

Money is only spent at stages 3 and 5. Controls: `--go` required (already the `12_ab_harness.py`
pattern — no import, test or absent-minded invocation can spend); a **hard per-cycle call budget**
in the config, checked before the fan-out, with the plan printed by `--dry-run`; K and R declared in
the config, never computed; resume-by-default so a rate limit costs one call. CPU is bounded and
measured: **28.2 min** for the 3-arm sweep, **+9.4 min per extra candidate arm**, **15.7 min** for the
policy grid, **~85 min** for W2's five-seed BROAD population `[all measured 2026-08-24]`. A cycle that
would exceed the budget stops at H1 and reports, rather than trimming the sweep — trimming the
validation to fit a budget is the failure mode this chapter is about.

### 4.3 The human gate at each stage

| Gate | Where | What the human decides | Default if absent |
|---|---|---|---|
| H1 | after detect/analyze | is this finding worth a cycle | **stop** |
| H2 | before propose fan-out | candidate admissibility + budget | **stop** |
| H3 | after the A/B gate | override a gate verdict — **logged, with a reason, in the release record** | gate verdict stands |
| H4 | release | authorise | **do not release** |

Every default is the conservative one, and **H4 is never automated in this book**. `rec1.txt`'s own
framing is the human "on top of it, watching it happen… keeping guiding this kind of agent" — the
chapter should show the loop running and the human holding the release, not a loop that ships.

### 4.4 Two smaller risks worth naming

- **The generated-prose risk.** A generated sidecar clause in Ch12 cited a deleted key and rendered as
  *an empty list followed by a full stop* — grammatical English about nothing, invisible to build and
  test. Anything Ch13 generates gets an assert that every enumerated set is non-empty.
- **A generated file cannot carry an erratum.** If a Ch13 artifact is wrong, the fix goes in the
  emitter. Maestro's hand-prepended correction on `adjudication.md` broke that file's own `--check`
  gate; the lesson is banked and applies to everything this chapter emits.

---

## 5. QUESTIONS

**QUESTION 1 — which stage vocabulary is canon, of the three now on disk?** Ch11's six (in print,
`11_loop.py:74-80`), Ch12's four (in print, `12-specialized-agents.tex:5005-5012`), the dispatch's
seven. The skeleton's `fig:sl-loop` spec forces the answer toward Ch11's six; R1 proposes the mapping
that makes all three consistent with **no edit to either printed chapter**. Needs ratifying because
`fig:sl-loop`, `tab:sl-authority` and `sec:sl-anatomy` must all agree cell for cell.

**QUESTION 2 — is a synthesised fleet acceptable as the loop's DETECT input?** W1's stage 1 needs a
population of session records. I can build one from the 288 real estimator runs wrapped in the real
50-field schema (`kind: derived`, disclosed), or the chapter can skip stage 1 and start at analyze with
the packet handed over. The first is a stronger chapter and a weaker data claim.

**QUESTION 3 — `coast_fraction`'s convention.** Does a rejected fix count as coasting? The module
leaves it to the caller (`telemetry.py:425,608`). This decides whether the wrong start is fleet-visible
at all. It is a Ch11 artifact and Ch11 is drafted, so it is a re-publish question, not a free edit.
(Recommendation R4.)

**QUESTION 4 — may `sim.telemetry.SCHEMA` grow by one field (`posfix_reject_rate`)?** Ch11 prints byte
totals in ~11 sites and a table asserted to partition the schema; growing it means re-sweeping all of
them (I have done this twice and it is mechanical, ~30 min). The alternative is that Ch13's loop
proposes a schema field the book never adopts, which is also an honest outcome and arguably a better
story. (Recommendation R4.)

**QUESTION 5 — the third productivity arm.** Does the chapter attempt an unassisted-human measurement
(D2, one-directional) or decline it in print (D3)? This is a user-facing voice decision as much as a
methods one.

**QUESTION 6 — two wins or one?** `sec:sl-wins` wants three kinds addressed. I recommend running both
W2a (lever arm, minutes, synthetic) and W2b (calibration bug, ~85 min, real BROAD) and declaring W2c
(learned model) unrun. The cheaper wave is W2b only, with two kinds declared unrun — still honest,
weaker section.

**QUESTION 7 — who owns `book/code/ch13/loop/`?** Cody and I both write executable code for this
chapter. MUST 13 says one writer per artifact. I propose: I own `loop/detect.py`, `loop/validate.py`,
the `13_loop_*` / `13_calibration_bug` / `13_lever_arm` emitters and every metric definition; Cody
owns `loop/propose.py`, `loop/gate.py`'s judge half, everything that invokes a CLI, and
`13_productivity` (the skeleton already assigns him the timing and cost accounting). Named before
either of us writes a line, not after.

---

## 6. RECOMMENDATIONS FOR RULING

**R1. Ratify Ch11's SIX stages as the stage set, with this mapping printed once in `sec:sl-anatomy`.**
`fig:sl-loop` keeps `fig:pa-loop`'s six nodes and adds only actor marks and the authority line, as its
own spec demands. The other two vocabularies become groupings of the seven-way decomposition:

| Ch11 stage (`fig:pa-loop`) | seven-way decomposition | Ch12's printed four |
|---|---|---|
| observe | watch | — |
| detect the gap | detect | **detect** |
| collect against it | analyze (evidence → packet) | — |
| version the dataset | the corpus the validate stage scores on | — |
| change the system | propose · validate · A/B gate | **propose · validate · gate** |
| ship | release | — |

Consequences: **no edit to Ch11, no edit to Ch12's hook paragraph**, and Ch13 reads as a zoom into
Ch11's `change the system` node — which is precisely what Ch12's case study was. If Maestro instead
wants the seven as the canonical set, `fig:pa-loop` and Ch12's paragraph both move in that same
commit, and the skeleton's overlay constraint has to be relaxed in writing.

**R2. W1 is the chapter's spine: the loop rediscovers and repairs the wrong start end to end**, on the
same packet (`ch12/case/packet.json` v2), the same 36 cells × 8 seeds, the same seeds `20260822+s`, the
same scoring as `12_case_validation`. Its three limits (answer in corpus, my conflict of interest,
synthesised fleet) are printed in the section, not in a footnote.

**R3. The validate stage is `12_case_validation`'s machinery, imported.** Loop-proposed candidates are
registered as new arms in `case_core.ARMS`; nothing about the sweep is re-implemented. Where a Ch12
function must be mirrored to vary something it hard-codes, the mirror carries a bit-identity assertion
and that assertion carries a non-vacuity test.

**R4. Rule on the detect substrate (Q3 + Q4 together, they are one decision).** My recommendation:
(a) pin `coast_fraction`'s definition in `11_telemetry_session`'s cache `definitions` — a rejected fix
**is** coasting; (b) add **one** field `posfix_reject_rate` to `sim.telemetry.SCHEMA` and re-sweep
Ch11's byte sites in one pass. Both are additive, both are verifiable by diff, and together they turn
"the fleet cannot see it" from an assertion into a measurement.

**R5. Run TWO of `sec:sl-wins`'s three kinds and declare the third unrun.** W2b = the seeded
magnetometer-calibration bug on real BROAD data, in a `13_*` **sandbox copy** of the correction path
so no shipped module and no published cache moves (measured: 4.3 min per 39-trial pass, ~85 min for
five injection seeds, no network, no money). W2a = the lever arm, the genuine forgotten parameter
already half-implemented in `sim/tracker.py` and never estimated (minutes, synthetic). W2c (learned
model) is reported as a kind the run did not produce. Every win carries the population it was selected
from and at least one proposal that looked right and failed validation.

**R6. Productivity = D3 + D1: measure the loop against a single agent, decline the human arm as a
measurement.** Publish `13_productivity` (Cody's) and a runnable loop-vs-single-agent A/B under the
CH12-R2 protocol. Unit of work = **one admitted candidate carried from packet to a validated verdict
on the 36×8 sweep**. The human arm appears as a **reference point with its conditioning stated** —
n=1, unblinded, wrote the gold — never drawn like a measured arm, per `fig:sl-productivity`'s own
spec. H1–H4 review time is instrumented and charged to the loop. If Maestro wants D2, it ships only in
its one-directional form with the direction stated.

**R7. Freeze the grader before the candidates exist, and record `grader_sha` per stage.** A cycle whose
grader moved mid-cycle is void. Any before/after column reads two separately frozen artifacts, per
CH12-R7a. This is the single ruling that keeps the chapter's own thesis from being unfalsifiable.

**R8. Candidates may not patch the evaluation surface**, and every rejected candidate is recorded with
its reason. An attempted grader edit is a printable result about loops, not an error to swallow.

**R9. H4 (release) is never automated in this book.** H1/H2 default to stop, H3 overrides are logged
with a reason in the release record. The chapter shows a loop that runs and a human that ships.

**R10. Every `13_*` cache ships span + definitions + how_to_read + kind + licence, every count ships
its distinct count and its unit, and every identity-by-construction is labelled as one** — including
the obvious one in W1, where a loop that proposes `fix_p0_floor` reproduces Ch12's numbers bit-for-bit
and that is a round-trip check, not a result.

**R11. Name the code owners before the first line (Q7).** Sable: `loop/detect.py`, `loop/validate.py`,
the `13_loop_*` / `13_calibration_bug` / `13_lever_arm` emitters, all metric definitions. Cody:
`loop/propose.py`, the judge half of `loop/gate.py`, everything that invokes a CLI, and
`13_productivity`. MUST 13 makes this cheap now and expensive later.

**R12. Every beat in this design maps to a skeleton slot, and none of it forks a name.** W1 →
`sec:sl-case-study`; W2a/W2b/W2c → `sec:sl-wins` + `tab:sl-wins`; W3 → `sec:sl-productivity` +
`fig:sl-productivity`; §1.1's stage table → `sec:sl-anatomy` + `fig:sl-loop`; §4.1's eval-gaming
controls → `sec:sl-validation` ("How a Loop Fools Itself"); §4.3's human gates → `sec:sl-authority` +
`tab:sl-authority`; §2.2's rejected candidates → `sec:sl-proposal`. Where a name existed in the
skeleton I adopted it (`13_productivity` over my `13_cost_ledger`, withdrawn on the record).
