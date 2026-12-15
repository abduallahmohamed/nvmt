# CHAPTER-PLAYBOOK.md — how EVERY chapter is built (canonical, binding)

Distilled from Chapter 1. Every agent reads this at the start of any chapter and obeys it.
It consolidates the scattered dated rules in `agent-system/memory/preferences.md` into one
repeatable recipe. When this file and a dated preference conflict, the newer dated preference
wins and this file gets updated. Maestro owns + updates this file.

Roster + call-names: `agent-system/memory/ROSTER.md`. Live state: `agent-system/memory/STATUS.md`.

---

## 1. Book identity (never drifts)
- Title: **The Field Guide to Non-Visual Motion Tracking: Sensors, Algorithms, and Working Code.**
- A practical, production-focused **field guide**, sensors-first. Not a dry textbook.
- Audience: working engineer + grad student + maker, **engineer-led** — optimize for the
  practitioner, keep rigor in asides/appendices.
- Depth: **balanced** — intuition → one concrete worked case → full derivation. Slow down where
  it matters. Prereqs assumed: linear algebra + probability.
- Domains, in priority: wearables/phone **PDR** + **automotive**; drone tertiary.

## 2. Voice & readability (hard)
- Problem-first, direct, quantified, minimal hedging (author voice, `book/WRITING-STYLE.md`).
- **Em-dash discipline**: use sparingly. Prefer commas, periods, or restructured/short sentences.
  No paragraph carries three em-dashes. Read it back — is it comfortable? De-crowd clauses.
- **Prose hygiene**: dataset names (ULISS/TUM VI/comma2k19) and sensor part numbers
  (MTi-7/BMI270/MPU-class) do NOT belong in flowing narrative. Main text stays general
  ("a consumer-grade part", "the industrial module in our pedestrian anchor"). Specifics go in a
  callout or the worked-example section. Tables + figure captions are exempt (they carry provenance).

## 3. Chapter structure (every chapter)
- Section rhythm: intuition → formalism → worked example → takeaway.
- **Required worked-EXAMPLE / case-study section** near the end (before Takeaways): pick ONE
  dataset, prove/demonstrate the chapter's core concept end-to-end. This is where dataset + sensor
  specifics live. Wrap it in an `examplebox`. EXEMPTION (ruled 2026-07-29): when a split
  produces a chapter PAIR sharing one experimental arc, the shared case study lives in the
  second chapter and the first carries real-data worked material inline plus a Takeaways
  `\cref` to the pair's case study (applied: 07-classical → 08's case study).
- **Runnable code only** — no formal exercises / solution sets.
- Scope is modular/open-ended; `book/OUTLINE.md` is a living roadmap, not a fixed contract.

## 4. Callout + note vocabulary (defined in `book/preamble.tex`, use these EXACT names)
**BINDING since 2026-12-14 (user green light): `agent-system/LAYERED-SIDECAR-RULES.md`
supersedes the colors and placement below.** Seven box types incl. `keyidea` + `resultbox`;
side-column layout (`\booklayouttheme{sidecar}`); side notes are second-read, <= ~70 words,
longer content is narrative; checked by `scripts/check_layered_boxes.py`.
Break up dense prose; punctuate, don't carpet.
- 5 semantic callouts (envs, breakable): `definitionbox` (slate), `fieldnote` (amber),
  `examplebox` (teal), `warningbox` (coral), `codepointer` (sage).
- Keyword notes (cmds, lighter): `\notebox[tone]{Keyword}{body}` + `\practicenote` `\tip`
  `\ruleofthumb` (amber), `\commonerrors` `\pitfall` (coral), `\inproduction` (teal).
- Docs of usage: `book/STYLEGUIDE.md`.

## 5. Design system (full-color book)
- Interior **FULL COLOR CMYK**, trim **7×10**, MIT/commercial-safe throughout.
- **Warm palette** — ONE palette for callouts + figures + links: ink `#2B2B2B`, slate-blue
  `#4A6FA5`, amber `#E9A23B`, teal `#2A9D8F`, coral `#E76F51`, sage `#6A9A5B`, gray `#474747`.
- **Colored links** (hyperref): cref=slate, cite=teal, url=sage. Print-safe (gs strips annotations).
- **Layout theme is swappable** via one switch in `preamble.tex` (like figure `BOOK_THEME`).
  Chapters use only generic semantic macros so a theme swap re-renders with zero chapter edits.

## 6. Figures (hard)
- **Fig is a visualization ART DIRECTOR, not a plotting macro.** Figures must be editorial,
  composed, publication-grade — a single clear takeaway, direct labels + annotation as the craft,
  deliberate aspect/whitespace/hierarchy, chartjunk removed. No raw matplotlib defaults. Fig loads
  the `dataviz` skill and runs on opus.
- **Division of labor: Fig VISUALIZES, specialists COMPUTE.** The numbers/raw arrays come from the
  domain experts + Sable + Cody, emitted as cached arrays/CSVs under `book/figures/data/`. Fig's
  script READS a cache; it never computes physics, invents, eyeballs, or hardcodes a number. If data
  is missing/wrong, Fig requests it from the owning agent (via Maestro), not fabricates it.
- **Plan → draw → verify (not render-then-glance).** Fig writes a layout plan (elements, bounding
  boxes, z-order, label anchors) BEFORE coding; handles OCCLUSION/z-order as a HARD RULE on 3D/iso
  figures (surfaces occlude, break lines at crossings, no arrow slicing through a plane); then reads
  its own render adversarially (full + a zoomed crop of the busiest region) against a scored rubric —
  intent/physics-match · line-hygiene+occlusion · label-placement · composition · legibility/fit —
  and writes the per-dimension verdict. Never plot blind, never ship on a vibe.
- **A LAYOUT PLAN IS A CLAIM ABOUT THE DRAWING, not a statement of intent** (added 2026-09-17, Vista's
  Ch9 data gate). The plan and docstring at the top of a figure script are what the next editor reads
  FIRST, so **any drawing change obliges a plan change in the SAME edit**, and a reviewer DIFFS PLAN
  AGAINST CODE instead of reading the plan as a description of what was meant. Stale plans hit several
  scripts in one chapter, and one survived FOUR review passes while still promising direct endpoint
  labels and no legend on a figure that has a legend, quoting a row range the code had changed, and
  never mentioning an inset the code draws. A plan describing a REJECTED alternative is worse than no
  plan: one script's plan still specified a bracket that a body comment twenty lines down records as
  tried and abandoned, so the true account of the drawing sat below the false one. Same family as
  COMMENTS-ARE-TEXT in §11: a stale plan is the most-copied text in a figure script.
- **Domain sign-off for correctness figures.** Any figure asserting a physical/math fact (frames,
  axis/sign conventions, vector relationships, mechanisms) is signed off by the OWNING domain expert
  that the drawing matches the convention — Fig + Vista are not sole judges of physics (both missed a
  gravity≠Down error on ned-frame). Maestro routes such figures for domain sign-off after Fig, before/with Vista.
- **Prefer REAL data.** Synthetic only as a labeled fallback, disclosed IN THE CAPTION (the reader
  never sees FIGURES.md / prov.json). Assessor blocks otherwise.
- **Provenance mandatory**: every figure emits `book/figures/out/<name>.prov.json` (script, data
  source + version + license + cache path or synthetic+params, seed, git commit) + a `FIGURES.md`
  row. style-guardian blocks any figure without it.
- No floating/overlapping text; legible at printed width; no in-plot title (the `\caption` carries
  it); CVD-safe + CMYK-safe warm palette. Global palette/type only; per-figure composition is where
  the design latitude lives (not style drift).
- **PLACEMENT — a figure lives where its concept is FIRST taught, never clustered at the chapter end
  (HARD, binding 2026-07-13 after a Ch2 defect).** A figure that ILLUSTRATES A CONCEPT is placed, and
  first-`\cref`'d, in the section that teaches that concept, so it is in view as the reader meets the
  idea. Do NOT park concept figures in the terminal case-study section. **Data-source ≠ placement:** a
  figure may draw on the case-study dataset yet still belong inline at its concept — the caption names
  the dataset (captions are prose-hygiene-EXEMPT), while the body prose stays general. Only a figure
  genuinely ABOUT the end-to-end case study (the full worked pipeline/result) belongs in the case-study
  section. Each `figure` env: pick the tightest float spec that keeps it on the concept's page/spread
  (`[t]`/`[h]` over `[tbp]` when a bottom/next-page drift would separate it from the concept), and every
  figure carries a `\cref` AT the concept site, not only a downstream back-reference. Enforced at three
  points: (1) the SKELETON assigns each figure-request to its concept section, not a default dump in the
  case study (editor); (2) Maestro's figure dispatch names the TARGET concept section for each figure,
  never "for the case study" by default; (3) the build gate verifies each figure lands within ~1 page of
  the FIRST prose discussing its concept and that a concept-site `\cref` exists — "near some `\cref`" is
  NOT sufficient (latex-builder). This subsumes the older "figures near referencing text" preference.
- **Sibling-sweep rule (added 2026-07-29, VistaC9 — third instance of a fix applied
  to one figure while siblings in the SAME WAVE shipped the same defect):** when a
  craft fix is reasoned out in one figure script (type floor, spine inset, WBOX),
  the fixer sweeps every sibling in the wave for the same pattern before closing —
  mechanical, same-wave, no exceptions. Companion facts: measure on-page type from
  the EMITTED PDF page width, never figsize (bbox_inches="tight" moves natural
  width both directions); footer-vs-caption dedup test = read both aloud back to
  back, any sentence surviving twice comes out of the footer.
- **Anticipatory-caption revert note (added 2026-07-29, Kalman's move, Fig's
  recommendation):** a caption written in ANTICIPATION of a figure change carries an
  in-file note saying what it REVERTS to if the change does not arrive — closes the
  window between a ruling and a drawing so the interim state cannot ship as a
  caption-vs-drawing defect. Corollary from the same round: when a caption makes N
  claims off one cache, the drawing script asserts N conditions — one "data exists"
  check does not protect the sentences.
- **Illustrations too:** Fig also draws concept illustrations (people, hands, devices, vehicles,
  scenes) as reproducible palette-matched vector line-art, via a reusable TikZ illustration KIT under
  `book/figures/` so the cast stays consistent book-wide. Use a drawing where a plot/schematic can't.
- **Vista (viz-reviewer) sees every figure** after Fig, before the style gate; Fig applies the fixes.
- Fig + viz-reviewer both run on **opus** (visual/design judgment).

- **A-correction-is-a-claim rule (added 2026-07-29, the wave's capstone — third
  variation, each tighter):** a fix is a NEW claim and earns the same scrutiny as the
  claim it replaces; the moment of highest risk is the sentence you are rewriting
  (the repaired "confidently wrong for both generics" was itself refuted — CV's d²
  2.51 sits inside the 95% ellipse; the true story was crosswise: wide-but-honest vs
  close-but-overconfident). Grouping words ("both", "the two", "three of four") are
  claims and get checked against the data. Reuse the book's OWN thresholds (Ch6's
  95/99 gate) rather than inventing a local convention — one-concept-one-home applies
  to statistics too.
- **Decompose-before-theorizing rule (added 2026-07-29, four refuted bulk stories):**
  before theorizing about a difference between two groups, DECOMPOSE it — with n=2
  groups, a spread is an OUTLIER HYPOTHESIS until tested within-group. Three of this
  wave's defects were artifacts of how the data was CUT, not what it said (binning
  artifact, clock artifact, one-outlier "spread"). And when a ruling constrains how a
  cached quantity may be described, put the refuted readings in the cache's own
  how_to_read — three times this wave an artifact-guard beat a prose-guard.
- **Class-vs-instance rule (added 2026-07-29, the S3 float mixup):** a plausible match
  is NOT an identification — a routed finding that names a defect CLASS ("float
  drift") can fit your candidate perfectly and still mean a different site. When the
  instance is not named, wait for it or hand BOTH readings back; never fix the one you
  can see and close the item. (Executed wrong, reverted byte-identical, re-executed
  right — the revert discipline is part of the rule.)
- **Counting-is-a-claim rule (added 2026-07-29, TracerG's leak-by-elimination catch):**
  dropping a banned verdict is NOT enough if the surrounding structure lets the reader
  derive it — "three of the four finish outside" asserts the fourth's containment by
  elimination; "the only one not convicted" does the same. Enumerate what is
  established and say NOTHING about the rest: no count, no "the only", no "the rest".
  RE-PUBLISH corollary (2026-07-29, CodyG's r-sweep catch): when a series is
  re-published, every DERIVED sentence moves with it — counts and superlatives
  included ("only sigma 0.30 beat it" became TWO sigmas). A count claim names no
  number, so it survives a numeric audit untouched; the sweep after a re-publish
  greps derived CLAIMS, not just retired scalars.
- **Assert-by-omission rule (added 2026-07-29, the dual-role panel-b catch; also in
  Fig's rubric):** in any before/after or A/B figure pair, list what the AFTER panel
  DROPPED and ask whether dropping it makes a claim — a figure with nothing wrong on
  the page can still assert a falsehood by what is missing (panel (b) without the
  satellite fix asserted the model replaces the fix).
- **Replace-no-op rule (added 2026-07-29, the stale prov note):** a string-replace
  whose target matches nothing is a FAILED ASSERTION, not a no-op — it silently
  returns the input and the editor then reports a fix that never happened. Verify
  every replace against the ARTIFACT it produces (for provenance: re-run the emitter
  and grep the emitted sidecar — the script is not the deliverable). And a grep for
  stale claims needs CONTEXT: correct documentation of a retraction quotes the
  retracted words.
- **Denominator-direction reflex (added 2026-07-29, the 1.6σ-vs-1.6σ catch):** when a
  caption prints a ratio, interrogate the DENOMINATOR'S DIRECTION, not just its value —
  two rungs printed the same bound (1.6σ) with true distances 1.58 and 3.56, because
  the bound is tight along one error's major axis and loose across the other's minor.
  The number was real, cached, and mechanically verified; it measured a different
  quantity than the sentence claimed. Companion default (CodyG): when a ruling
  constrains how a cached quantity may be DESCRIBED, encode the constraint in the
  artifact itself (docstring + test-gated algebra) — a prose guard protects one
  sentence; an artifact guard protects every future consumer.
- **One-sided-test rule (added 2026-07-29, the 0.90σ containment catch):** a bound
  that only rules things OUT cannot rule anything IN — |e|/σ_major above 1 convicts,
  below 1 proves nothing. Name the quantity so it declares its own sidedness ("widest
  1σ axis"), and let annotations say "not convicted", never "fits inside", until a
  genuinely two-sided statistic exists.
- **Ratio-key rule (2026-07-29, refined same day):** a ratio's DEFINITION must state
  the KIND of both operands. Same-kind ratios may carry interpretive names; MIXED-KIND
  ratios (span/path, net/path, level/change) are legitimate ONLY with the mixing
  declared in `definitions` — undeclared, they get quoted downstream as evidence FOR
  their name and never re-derived (the frozen-position retraction). Also assert the
  operands' STATISTIC matches (a mean over a median inside one ratio biases it
  unknowably on skew). Any key whose name states a one-directional conclusion carries
  the sentence saying what the other direction would mean. Cheap decisive test at the
  figure gate: draw the underlying curves on one axis.
- **Caption-vs-DRAWING gate (added 2026-07-29, distinct from caption-vs-cache; four
  instances in one Vista round):** a caption can match the CACHE perfectly and still
  describe a figure nobody drew ("the shaded minute" when weight encodes it; "never
  warns you" when two gaps are visible). Cheap check: the out/<fig>.prov.json sidecar
  + the figure script's own in-panel annotation strings. Owners: writer at caption
  time, Vista at gate. And FIGREQ SPEC comments carry the same wrong words — every
  caption fix sweeps caption + alt text + prose + SPEC, or the spec re-seeds it.
- **Kind-draw + assert rules for figures (added 2026-07-29, Fig's Ch7 fold pass):**
  (1) a panel that draws ONE window/placement of a swept quantity is a KIND-DRAW
  hazard — draw the SWEEP (median + band + population strip) and let a single window
  be an inset, never the panel; (2) figure scripts carry CACHE-FLAG ASSERTS for every
  claim the render embodies (win-lists empty, monotonicity, shares agreeing…) so a
  regenerated cache that flips a finding BREAKS the script instead of quietly making
  the render lie; (3) a retracted figure-flag is marked RETRACTED with an assert in
  its place, never deleted.

- **Existing-float audit (added 2026-07-29, Edith's S2 catch — two floats existed with
  ZERO crefs and one carried a compliance comment while sitting 1.5pp off-site):** when
  laying figure sites, audit the floats ALREADY on disk first — those are the ones
  nobody re-checks; a placement comment asserting compliance is not placement.
  Multi-panel corollary: a figure drawing MORE than one concept belongs after the
  LAST concept it draws, not the first. Seam corollary: when a placement fix and a
  co-drafting seam want the same gap, move the ASIDES, not the hinge.

- **SET-assert, not count-assert, on every category a figure's geometry is keyed to** (Fig, Ch12,
  2026-08-22): `tasks × arms × models × repeats == n_calls` PASSED after a third arm landed (270 re-multiplied
  cleanly) and the two-lane diagram kept drawing two of three arms in silence — a two-arm drawing of a
  three-arm run asserts that two arms were run. Every figure script asserts the exact SET of categories it
  draws (`set(cache.arms) == {…}`), declares what it draws, keeps `n_drawn` separate from the cache total, and
  publishes the undrawn members' headline numbers in its sidecar so an omission can be sized.
- **A figure script ALWAYS renders; no "deliberately pending" gate state** (Maestro ruling, Ch12): when a
  panel's spec cannot yet be satisfied (cache incomplete), the panel draws ITSELF, labelled with the keys it
  waits for, and fills in when they land — never a missing PDF (turns the freshness gate red for everyone),
  never a silently dropped constraint (looks finished). Read a cache's `how_to_read` definitions against its
  values before marking anything: "worse" had two thresholds; marking every positive delta would have put 9
  marks under a caption saying 0.
- **After any float move: move the SMALLER side of the pair, and check the line after `\end{figure}`**
  (Neo, Ch12): a float placed above its cref paragraph was fixed by moving the 20-line prose, not the 113-line
  float block (three orphaned float bodies came from the opposite choice); the move exposed `\end{figure}`
  followed by prose with NO blank line — valid LaTeX, the paragraph silently continues whatever preceded the
  float. Gate candidate for `check-swallowed-prose`: `\end{figure|table}` directly followed by a prose line.
- **A sidecar BOOLEAN never announces its own staleness** (Neo, Ch12): `…_are_one_task_one_model = True`
  survived a re-emit whose own task list grew to two; a number breaks when a denominator moves, a flag reads
  exactly like one that was re-derived and held. Every boolean in `params` is DERIVED at write time from the
  arrays beside it (never a literal), and a fold checks every CLAIM in a proposal, not just its numbers.
- **Derive every printed count from the DRAWN structure, then assert it against the cache** (Vista, Ch12):
  a cache-read number on a hard-coded structure follows the cache while the structure does not — the harness
  diagram briefly printed "270 calls" beside two lanes (9×2×5×2 = 180). `n = len(lanes) × tasks × models ×
  repeats`, then `assert n == cache.n_calls`; never print the cache scalar next to a hand-drawn category set.

- **Delta gates re-raster the WHOLE figure and diff against the previous render + font table** (Vista, Ch12):
  three times in one chapter a fix opened a hole elsewhere (halo erased an arm; header collided with a label;
  an autoscaled axis dropped its requested ticks and the whole "worse" half-plane — matplotlib does not warn
  when a requested tick falls outside the limits). Fig asserts every requested tick lies inside the final
  limits; Vista diffs mathtext-run counts (4→3 = a missing `10²`).
- **Audit, then wire: a check that fires on one figure is a gate; one that fires on sixty is a report**
  (Fig, Ch12): `assert_ticks_in_view` fired on exactly one of 114 → wired into `save()` for all; the
  furniture-through-text invariant fires on 60 → stays opt-in until a dedicated sweep. Also banked: one
  repair silently disarmed another — a data artist added AFTER `set_xticks` re-runs autoscale and discards
  the tick-driven expansion; the only trace was a font table one mathtext run short.
- **Specify a check by its INVARIANT, not its example** (Vista, Ch12): `assert_grid_clear_of_text` was
  written for gridlines and the class moved one step sideways on the next figure — tick marks, spines and
  `axvline` rules through text. The invariant is "no axes furniture ink inside any Text bbox"; name it that way.
- **Third catch of the same visual class → propose the ASSERT, not the fix** (Vista, Ch12): the grid-through-
  text sweep gap recurred six waves while a per-figure helper was re-applied by hand; it ended the moment
  `plotstyle.assert_grid_clear_of_text()` became a render-measured failure. A helper can be called wrongly;
  an assert on the output cannot be satisfied wrongly. Same for any class a reviewer logs three times.

- **An anticipatory caption is re-read AGAINST the drawing, not merely re-read** (Neo, Ch12): a caption
  written before the render said the control was the THIRD column; it was the MIDDLE one. The revert rule
  covered whether the arm appeared, not where it sat. At fold time, check every positional/structural word
  in the caption (column, lane, left/right, panel letter, count) against the sidecar's `arms_drawn` /
  `lanes_left_to_right` / `n_drawn` fields; a fold inherits its source's scope, so prefer sidecar proposals
  that are DERIVED from the cache at draw time over hand-corrected text.

- **"Float too large" is CONTENT LOSS, not a cosmetic warning — hard build gate** (Tex, Ch12, 2026-08-22):
  a `[t]` figure whose image + caption exceeds `\textheight` silently clips the caption's tail (last
  sentence, Data:/Source: lines) out of the PDF; no placement token fixes it. Twice in one chapter, both
  caught only by pdftotext. `build.sh` now FAILS on any `Float too large by` line. Budget: caption lines
  ≈ 11 pt each; a caption that grows at a gate re-checks the float's fit; figures authored near the type
  floor recover height by compacting canvas whitespace, never by scaling.
  Order: STRUCTURE first (a key said in two lines not three, a sentence printed three times, a gap wider
  than it needs), canvas second. After ANY canvas resize re-check everything ABSOLUTE — marker sizes, line
  widths, pads, type — a guard on the relationship between marks cannot see that both are too big for the row.

## 7. Data, code, metrics
- **Commercial-safe licenses ONLY** (book is for sale). Never cite an NC dataset (KITTI/RoNIN) as a
  data source. Verify license authoritatively (gh api / stated repo license), not README prose.
- Canonical datasets: pedestrian=**ULISS** (Etalab), car=**comma2k19** (MIT), drone=**Blackbird**
  (MIT), IMU calibration/Allan=**TUM VI** (CC-BY). Prefer pedestrian + car.
- Code is a **first-class MIT open-source package** (`nvmt`, import `sim`): clean, importable,
  documented, deterministic (fixed seeds), tested. No throwaway scripts, no absolute paths.
- Real data cached small under `book/figures/data/` (the committed origin); raw fetched via loaders,
  never committed. `pip install pygeomag py7zr` + JAX/SciPy present.
- **Non-naive metrics**: report P50/P90/median/mean/long-tail, and evolve solutions into harsher
  environments. Never a bare mean.

- **Mid-state saves (RULES.md MUST #11, user rule 2026-07-28):** every agent lands work
  on disk in resumable units as it goes + drops DONE/NEXT markers in its memory at unit
  boundaries; Maestro keeps the 15-min WIP-commit cadence so those units reach git. A
  run dying at any token must cost approximately nothing.
- **Selection-by-one-arm rule (added 2026-07-28, tail-split near-miss):** when a
  selection is defined BY one arm of a comparison (e.g. the tail = that arm's own
  worst-error quantile), that arm is handicapped on its own selection by construction
  (regression to the mean). Select on something EXOGENOUS, or run BOTH selection
  directions and read the asymmetry. Same family as "which windows does each row
  cover," one level up: the question is not which windows but WHAT CHOSE THEM.
- **Gate-rejection rule (added 2026-07-28, f-string cache-name incident):** when a
  gate rejects your code TWICE, the second rejection is evidence about the code, not
  the gate — the fix is to satisfy the gate's intent (make cache names LITERAL in
  source), not to loosen it again. A computed cache name is a real reproducibility
  defect: neither a reader nor the gate can tell what a file emits without executing
  it. Every cache also needs a repo emitter — an ad-hoc command line is not provenance.
- **Shape-search rule (added 2026-07-28, second truth-fed-baseline instance; Cody's
  words):** a defect found in one code path is a HYPOTHESIS about every other path
  that shares its shape — run the search before closing the ticket. "I fixed it where
  I found it" is not closure. Corollary: a baseline defect outranks a model defect of
  equal size — it changes which side WINS, and nobody audits the thing they expect to
  lose.
- **Kwargs-audit rule (added 2026-07-28):** a helper that forwards options via
  `**kwargs` HIDES the choice you are auditing — a truth-fed default survived a fix
  that looked complete because two callers passed options through. When auditing a
  setting, grep the CALLERS, not the API. Companion: SWEEP a correction before
  applying it — an angle fitted to positions is not an angle in the velocities (the
  9-14° "fatal" frame offset was a rigid fit absorbing shape mismatch; the fit
  RESIDUAL was the tell).
- **Oracle-diet-test rule (added 2026-07-28):** a test that passes only under the
  oracle diet is DOCUMENTING THE LEAK (e.g. `|CV scale−1|<0.01` was a property of
  differentiating truth, not of the model) — rewrite it to pin the fair contract,
  never loosen it. Companion check: identical numbers under different model names =
  a collapse defect (the zero-acceleration incident); read the TABLE, not just code.
- **Same-diet rule (added 2026-07-28; the sharper, final form of oracle-baseline after
  THREE leakage instances — truth-fed CV rung, truth-fed CV battery, truth-fed
  LEARNED-arm frame yaw):** before reading any head-to-head verdict, verify BOTH ARMS
  of the comparison eat the same information diet — not just the baseline. A defect in
  the arm you expect to LOSE is invisible for the same reason a baseline defect is:
  nobody audits it. A too-strong arm hides a real finding exactly as well as a
  too-weak one fabricates a fake one. Check what each arm was fed, state it in the
  prose, and when a verdict flips on the diet, the diet WAS the result.
- **Reviewer hand-off rule (added 2026-07-28, Kalman+Neo3 joint proposal after 3 Ch7
  instances of reviewer-sourced defects — the consult is another AUTHOR, not an oracle):**
  when a reviewer hands an author a number, an invariant, or a closed form, the message
  carries the derivation or the regime that makes it true; the author RE-DERIVES before
  it enters prose; anything not derivable in-message is labelled PROVISIONAL and stays
  out of the text. Same shape as caption-vs-cache: the claim travels with its
  provenance. (Settled tally: FOUR Ch7 instances — wrong invariant in a requested fix;
  asymptote quoted without its regime; coincidence passed as identity; inconsistent
  raw-vs-de-meaned pairing — two the reviewer's, two the author's. NONE was an attention
  failure: every one was settled by working the algebra, not by re-reading. A gate built
  on re-derivation catches this class; a gate built on care does not.)
  RECEIVING END, added 2026-09-17: §12.aa item 10 states the same rule for ROUTING traffic
  (dispatches, confirmations, relayed audit findings), after three instances in one day.
- **Cache SPAN rule (added 2026-07-28, Ch7 span-mismatch incident):** every cache records
  the SPAN/subset it was scored on (a key in the cache + prov.json), same discipline as
  data-source kind. Two internally-consistent caches scored on different spans describe
  different corpora and nothing looks broken — the defect surfaces only as reader
  confusion. Gate check: any two numbers printed side-by-side share a span.
- **Span NUMERALS rule (added 2026-09-17, Sable's Ch9 release audit; amends the SPAN rule
  directly above):** a span string that is PRESENT, WELL WRITTEN and NUMERICALLY WRONG
  passes every check the rule above generates, because those check the field's TYPE and
  never its CONTENT. Two horizon sidecars, the derived cache AND its parent, both said
  1015 / 359 / 300 dense forecasts per arm while every count key and every array in both
  read 1000 / 329 / 275; the wrong numerals appear in no array in either cache. The
  parent is the worse of the two, because the derived cache inherits its authority from
  it, so a fix that touches only the derived sidecar leaves the defect intact. RULE:
  every integer inside a span string either equals a key in the same cache or is
  explicitly marked as not a count; the cache gate extracts the integers and enforces
  it; and an auditor reads the NUMERALS against the arrays rather than confirming that
  the field exists. THE LESSON IS ABOUT THE ENFORCER RATHER THAN THE AUTHOR: this rule
  had been enforced as a presence check across six chapters, and the numerals inside a
  span are a claim of exactly the kind it was written to protect. A rule you enforce
  mechanically is a rule you stop reading.
- **Record-keyed window rule (added 2026-09-17, the `book/code/prediction` pooled-window
  leak; Cody2, MP-R18 item 10):** a POOLED window set across records is a silent
  CROSS-RECORD LEAK whenever every record starts its clock at zero, because the window
  START TIMES COLLIDE and a model can be scored against a different record's window at
  the same nominal time. Nothing looks broken: the pool is internally consistent, every
  shape matches, and the scores stay plausible. It was found by inspection, not by a
  failing test. CONFIRMED SEVERITY, and it is worth stating exactly because the obvious
  reading overshoots: on the validation drive at `h_short = 2.0 s`, median final
  displacement error under a tracker-fed diet, the primary arm (frozen pedestrian
  backbone plus car head) read 17.9 m under the leak and 22.223 m once fixed, against a
  hold floor of 19.537 m. So the leak flipped that arm from BEATING the hold baseline to
  losing to it. It did NOT flip the floor VERDICT: that floor also requires landing
  within 1.25x the classical baseline (cv P50 1.225 m), which the arm misses by an order
  of magnitude at both values, so it FAILED either way. Read that as the MORE dangerous
  shape rather than the less. A leak that corrupts a comparison without moving the
  headline verdict is the one nobody goes looking for, because every summary still says
  what it said. Provenance: `09p_horizon.car_floor` plus each head's `.run.json`, and
  the phase-2 note §7. RULE: windows are keyed by
  `(record id, start)`, NEVER by start alone; a detection test asserts that no two
  windows from different records share a key; and evaluation loaders assert per-record
  uniqueness BEFORE scoring, not after a number looks wrong. Same family as the Cache
  SPAN rule above, one level down: an artifact that cannot say which record a row came
  from cannot be audited, and in both cases the tell is that nothing looks broken.

- **Reader-facing attribution rule (added 2026-07-29, the mobilegvio licence catch):**
  a CC-BY dataset that produces a RENDERED artifact or printed number owes a
  reader-facing \cite — a % comment does not discharge attribution. The test is "does
  it render", not "is it mentioned"; attribution is WORK-level (a Ch1 cite covers later
  chapters), and datasets that render nothing get NO orphan entry. When asking which
  dataset a number came from, check the PROV SIDECAR, never the loader's intent — an
  env-var-dependent fallback is a licence obligation that appears silently (banned;
  primaries raise, never demote).
- **Error-vs-sigma key rule (added 2026-07-29, Kalman's gate after THREE instances in
  one chapter — zoo `err/σ_major`, per-regime `|e|/‖σ‖`, a reviewer's
  difference-of-magnitudes):** any cache key pairing an error with a sigma is either
  PER-AXIS or a full Mahalanobis distance — never norm-over-norm or any other collapse
  of the covariance to one number before comparison. Collapsing discards direction and
  yields a bound, not a distance: it can convict and never acquit, and it understates
  exactly when error concentrates on the thin axis. Checkable at EMIT time from key
  names (emitter-level check owed — coder-expert retrospective item (a) family).
- **Representation-sweep corollary (added 2026-07-29, Neo's MF1 lesson — fixed a
  convention mismatch in prose, left the identical mismatch in the figure caption
  two hundred lines away, same spread):** a defect found in ONE representation of a
  quantity is a hypothesis about EVERY representation of it — prose, caption, alt
  text, FIGREQ, comment block. The shape-search rule applied across representations,
  not just code paths; a region fix-pass sweeps the quantity's other homes before
  reporting done.
- **Whole-sentence re-read rule (added 2026-07-29, JudgeR2's catch — the cheapest
  edit of a five-item pass, a pure rewording, was the only one that reached the
  reader and it reached them broken):** a prose edit is re-read as a WHOLE SENTENCE
  after landing, never verified as a diff line — a line-scoped replacement leaves
  the previous line's tail dangling and the diff makes that look correct.
- **Convention-fix sweep rule (added 2026-07-29, same gate):** when a convention/
  denominator fix lands in a caption or comment, grep every PRINT SITE of the same
  numbers before closing — the caption is the copy that gets re-read; the prose is
  the copy the reader carries forward from the previous sentence.
  COMMENTS-ARE-TEXT rule (2026-07-29, JudgeR6 — three provenance comments written
  BY the fix-pass asserted false things while every printed statement was correct;
  one inverted a direction word, one inherited the judge's own mischaracterization
  verbatim): re-derive every ratio, DIRECTION WORD (under/over/clears), and
  cross-site pointer inside a comment exactly as if it printed — the next pass
  trusts comments without re-deriving. And a judge's must-fix states its DIAGNOSIS
  at the same evidentiary standard as the fix, because the fixer copies the
  characterization verbatim into the permanent record. Guards carry an expiry and
  are DELETED on resolution, never accumulated.
  QUANTITY-SCOPE rule (2026-07-29, JudgeR5 — the CH8-R5 fix-pass updated a summary
  sentence and stopped at the paragraph break; the next paragraph quoted v1
  magnitudes): a re-publish fix-pass is scoped by the QUANTITY, not by a site list.
  Grep the whole chapter for every value of the moved series + every ratio derived
  from them, then DIFF THE TOUCHED RANGES AGAINST THAT GREP — anything in the grep
  and outside the diff is unreviewed by construction. Corollary: a supersession
  note does not fence a stale value two lines below it — a fence covers what it
  ENCLOSES, and "FINAL canon" in a comment outranks prose for the next reader.
  THREE-SWEEP taxonomy (2026-07-29, Neo's fourth-site catch — a Ch7-facing recap
  carried the dead coincidence in WORDS): retirement needs three different sweeps —
  (1) stale NUMBERS: grep the values (mechanical); (2) stale RELATIONSHIPS between
  correct numbers: grep the OPERATION (ratios, comparisons); (3) stale PARAPHRASES:
  grep the CLAIM's words ("break-even", "in band", "stops hurting"). A qualitative
  echo of a retired quantitative claim is still that claim; only sweep (1) is
  mechanical.
- **Ratio-population rule (added 2026-07-29, JudgeR3's own-miss — he verified a
  caption's division executed correctly and never asked whether it meant anything):**
  before blessing any printed ratio, name the POPULATION of the numerator and of the
  denominator out loud; two numbers with no shared denominator have a computable
  ratio and no interpretable one. Extends the ratio-key rule from operand KINDS to
  operand BASES. Corollary: a prior PASS on a clause is not evidence once the rule
  it was judged under changes — re-judge, never inherit. And the WRITER of a new
  ban owes the sweep at ban time: banning an operation is what makes its prior
  instances findable (grep the OPERATION, not the values — stale relationships
  between correct numbers don't show up in a value grep).
- **Falsifier-attached rule (added 2026-07-29, Kalman's gate — four mechanisms this
  arc arrived as explanations with nothing to run, each cost rounds; the one carrying
  its own falsifying test died in a single run and exposed an estimator defect):** a
  reviewer proposing a MECHANISM attaches, in the same message, the test that would
  falsify it. Attaching the test does not make the reviewer right; it makes being
  wrong cheap. Composes with the reviewer hand-off rule (derivation for CLAIMS,
  falsifier for MECHANISMS); neither replaces the other.

- **Identity-level rule (added 2026-07-29, Fig's near-miss: hypot of two P50s matched
  the horizontal P50 within 0.001 m by coincidence):** assert an identity at the LEVEL
  it holds (per-sample series, not percentile rows — percentiles don't add in
  quadrature); a near-miss coincidence that would pass the wrong-level check is more
  dangerous than a clean failure. State in the sidecar why the check is absent where
  it doesn't apply.
- **Convention-tell rule (added 2026-07-29, Fig's refusal, reusable form):** the tell
  for "request it from the owner, don't derive it in a consumer script" is that the
  missing quantity needs a CONVENTION (heading source, signed-vs-absolute, a floor),
  not just arithmetic. Conventions live in the cache's definitions, decided by the
  data owner, signed by the section owner.

- **Read every run-blocked paragraph assuming the WORST outcome of the pending run** (Neo, Ch13): a
  sentence that only works under one outcome was written for a hoped-for result. The fill pass re-applies
  the same test. Companion: a trailing `%` on a prose line eats the inter-word space (`right.% NOTE` renders
  "right.The"), builds clean, and the swallowed-prose gate passes it — markers go on their OWN line or
  after `\` — mechanical check in shared-conventions (Cody wiring).
- **A placeholder must be a bracketed SLOT, never a plausible word** (Neo, Ch12): "a handful of initial
  conditions" was a placeholder written before the keys were read; its FILL-PENDING comment got discharged
  and the word stayed — a hedge reads as a style choice the moment its marker is gone. Put `[FILL: …]` in the
  rendered text so the swallowed-prose/placeholder sweep catches it; an expiry that nothing checks is a note,
  not a guard.
- **A claim can join two individually-true, correctly-cited findings across DIFFERENT populations, and no
  value sweep, cite check or style gate can see the join** (Judge, Ch12 F1): "the consistency statistic
  cannot see it" cited a Ch10 arm that varied the HEADING prior, against a failure over-confident in
  POSITION — refuted by the packet printed 45 lines below. At every claim that leans on a cited finding,
  check the finding's population IS the claim's population. Companion signature (six times in one chapter):
  the failure is at the SUMMARIZING word (most / two-thirds / only / the one model) while every measurement
  under it is exact — sweep the summarizing words against their keys as their own pass.
- **A republication must DELETE derived caches, or the render never sees it** (Ivy/cavecrew, Ch1):
  `plotstyle.cache()` short-circuits on an existing derived npz — the canonical cache was republished, the
  figure re-ran, and the PDF still drew the stale field. Every deliberate republication enumerates and
  deletes the derived caches downstream of it (grep the figure scripts for `cache(` reading the artifact).
- **A cache old enough to predate a gate has never been tested against it** (Cody, Ch13/Ch1): the ellipsoid
  npz sat in the tree passing every gate by never running — a forced refresh is the only test. And the
  artifact answers the audit question itself: caches record `arm` (fast/full), `wmm_epoch`, `n_samples`,
  `seed` — a cache that records which arm produced it cannot be mistaken for the full run. R4.18's
  mechanism, not a checklist item.
- **A number survives a re-fill when its twin did not move** (Judge, Ch12, 2026-08-22): a printed PAIR
  "0.400 and 0.567" rode through four gates because 0.400 was bit-identical in v1 and v3 while 0.567 was the
  retired six-task value (cache: 0.4889). When a re-emission moves ANY member of a printed pair/list/count,
  re-derive EVERY member from its key — an unchanged neighbour is camouflage, not corroboration. Corollary:
  when a re-score moves a task between the separating and tied sets, sweep every sentence that COUNTS or
  SUBSETS those sets ("one task more", "the single task that differs", "three findings", "every mode has at
  least two"). Chapters miscount their own enumerations far more often than they miscompute; a value sweep
  cannot find those — the drafter re-counts every enumeration by hand at the last pass.
- **When a box quotes a single run, every number in it comes from THAT run's record** (Neo, Ch12): a
  case-study examplebox printed the per-task MEDIAN latency (9.3 s) beside the r3 transcript it quoted
  (10.9 s); its twin 4.3 s was r3-exact AND equal to its own median, so every sweep stopped. The aggregate
  is the right number in the wrong scope — `% KEY:` inside a single-run box names the run id, not the
  headline key.
- **A mechanical check on an A/B must accept the ARTIFACT'S OWN VOCABULARY** (Sable, Ch12 task 10): the
  briefed arm wrote the correct repair in the book's verbs (seed / initialize / `\Pcov_0`) and a check written
  in generic English (size / match / set) scored it as a loss — the grader penalised the arm for the very
  thing the experiment measures. Gold/regex authors read the specialization artifact's term list before
  writing checks; a check with zero true positives on its only real sample is demoted to an observation;
  a check that fails both arms equally on a prompt ambiguity is kept and the prompt defect is printed.
- **A defect found in one code path is a hypothesis about every path sharing its shape** (Cody/Sable,
  Ch12 task 10): a prompt-anchored regex window that crossed a label line was fixed in the one alternative
  being rewritten; the same shape existed in seven windows, and one of them credited an answer proposing the
  BANNED repair because its validation line mentioned the correct one. After any grader fix, grep the
  grader for the shape, and add the gate that names the shape (`test_no_prompt_anchored_window_can_cross_a_label_line`).
- **Audit symmetry: a check that DAMAGES the chapter gets the same transcript audit as one that flatters it**
  (Neo/Maestro, Ch12): two flattering regexes were re-scored today; when the briefed arm then LOST on the
  same check shape, the loss was held for the same adjudication by the same person on the same evidence.
  The direction a defect points is not evidence about whether it is a defect; a team that only audits its
  wins is measuring its own preferences. Also: a universal ("every disagreement runs the same way")
  survives a refill only if somebody re-counts it, and the refill most likely to break it is the one that
  adds rows of a NEW KIND.
- **Distribution plots use a SIGNED component; a magnitude is never fitted with a Gaussian** (user, RW2 2026-09-22):
  |error| of a Gaussian error is Rayleigh-like and cannot be negative, so a Gaussian overlay on a magnitude
  histogram is wrong by construction. Every distribution adjective printed (skewed, heavy-tailed, multimodal)
  must have a measured key behind it (skew, excess kurtosis, frac beyond 3 robust sigma); P99/P50 ratios are
  undefined on a signed axis. A one-signed multipath skew lives in the RANGE domain; position inherits the tail,
  not the sign (the clock column absorbs the common part).
- **Onboarding a GNSS fix stream: audit the timestamp before any number prints** (Sable, RW2-R6/R7): comma2k19
  fixes were logged at ARRIVAL (0.17 s late) and the loader had used that stamp; the symptom was an along-track
  error proportional to speed that read as scatter for five chapters. Gate: regress along-track error on speed
  (intercept ~0 => timing, not lever arm), lag-scan against the reference, apply ONE loader constant disclosed as
  calibrated, keep the raw stamp as a key, and let every consumer inherit (never subtract twice). Every chapter
  that prints a number from that stream carries a one-sentence disclosure pointing at the single home (Ch10).
- **A symptom quoted from BEFORE a fix needs its own frozen key** (Judge/Sable, RW2 S5): a live key moves when
  the fix lands, so "3.8 m at 33 m/s" must sit on prefix_* keys recomputed from the preserved raw stamps, not
  on the key that now reads the post-fix value.
- **A table row's condition must PRINT, not live in a comment** (Ivy fresh-eyes, RW2): the observability table
  said "observable" for a straight speed change; the "from rest" condition was only in a % comment, so the
  printed row contradicted the prose 30 lines up. The fresh-eyes lens (§11) catches this class; per-chapter
  gates did not.
- **Emitter text never restates a number; it names the key** (Cody, RW2): a definitions string hard-coding
  "1.3 m" went stale silently when the value moved to 1.60 m.
- **Name the UNIT, not just the denominator** (Neo/Fig, Ch12): "5 of 36" (cells) and "34 of 288" (starts)
  were both right and the noun joining them was wrong — no value sweep can see a wrong noun. Define every
  unit where its first count appears (a cell is an initial condition; a start is one cell at one seed) and
  say which unit each count is in. Corollary: "all the failures are X" is a claim about the non-members too —
  check whether all the X fail before printing the pattern sentence.

## 8. Citations + literature (hard)
- **LITERATURE SCAN FIRST (proactive, not reactive) — added 2026-07-13.** Before drafting a section,
  the owning domain expert runs a WebSearch/WebFetch pass over the topic (plus any paper/URL the user
  named) to (1) VERIFY the section's technical claims against current real sources, and (2) EXPAND —
  find additional methods/algorithms/recent framings the voice note + the expert's memory missed. The
  expert returns a short lit-synthesis (key sources + proposed additions) and folds accepted ones in.
  Writing only from memory + the voice note is a DEFECT: the book must be current and defensible.
  (Trigger case: MAGYC / arXiv 2412.09690, a 2024 gyro-aided mag-cal method directly on-topic, was
  absent until the user named it — Cici verifies handed keys but does not DISCOVER literature; that
  discovery is the domain expert's job, up front.) Maestro surfaces the proposal at the section
  boundary so the user can weigh what to add.
- Every prior-work claim AND every datasheet number → `\cite` to a verified `book/refs.bib` entry
  (DOI/arXiv/ISBN). Datasheet specs get a real `@misc`/`@manual` entry (not just a `% src:`).
- Cici (cite-verifier) verifies each: real source AND that it supports the SPECIFIC claim (check
  scope, not just that the DOI resolves — see the macdougall lesson). Unverifiable → rephrase/remove.
  Cici is the INTEGRITY gate (are the cites real + on-scope), NOT the discovery step above.
- **Never put a literal `@` inside a `%` comment in refs.bib** (BibTeX mis-parses it → build break).
- **A number that survives from a lit scan into a draft has been COPIED, not re-verified** (Ch12,
  2026-08-22: three flagship scan numbers wrong in three different ways — retitled paper moved 85→83,
  a ">60 %" that INVERTED the paper's own "<50 %", a survey's restated 26.1 % with no denominator —
  every one caught only by the person who fetched the source). HARD STEP: the drafter reads Cici's
  refs.bib entry TRAILERS for every key BEFORE the first `\cite`, and quotes the trailer's safe
  sentence, not the scan's. Cici lands keys BEFORE drafting starts (parallel with the skeleton), so
  the trailers exist when the drafter needs them.

## 9. Per-chapter pipeline (Maestro runs, delegating to named agents)
1. Transcribe `inbox/` → intent. Stay **interactive**: relay expert questions, checkpoint at section
   boundaries, keep the user in the loop while writing.
2. **Edith** (editor): section skeleton + STORM brief + the worked-example slot.
3. Lead domain expert **runs a literature scan (§8) first**, then drafts from the brief
   (Ivy/Nova/Kalman/Tracer/Neo) with `% src:` at draft time. Scan VERIFIES + EXPANDS; never memory-only.
4. **Sable** (simulation): datasets + real-data loaders + sim engine. **Cody** (coder): runnable
   scripts on real data, fixed seeds, tests green.
5. **Fig**: figures from real data + provenance. **Vista**: visual review → route fixes to Fig.
6. **Cici**: citations. Peer domain experts sanity-check correctness.
7. **Styla** (style-guardian): normalize (notation macros, voice, cross-refs, provenance gate).
   **Judge** (assessor): score vs `agent-system/RUBRIC.md` — needs strong marks every dimension;
   BLOCK routes must-fixes back to the owning agent by name.
8. **CROSS-CHAPTER CONSISTENCY GATE (§11)** — runs whenever a chapter (or a major section batch)
   lands, BEFORE the user sees it, not only when the user complains. Two parallel READ-ONLY
   reviews diffing the new content against every existing chapter, merged by Maestro into one
   severity-ordered fix list for the owning expert.
9. **Tex** (latex-builder): build; user reviews the PDF in the browser (auto-reloading tab).
10. Maestro: **auto-commit the milestone** (sole author, normal commit msg, Co-Authored-By trailer),
   update `OUTLINE.md` + memories. Archive the processed inbox note.

## 10. Workflow rules
- **Maestro delegates ALL book-file work** to the owning agent (per ROSTER); Maestro only
  orchestrates, arbitrates, records rulings in `_shared.md`, and maintains memory/STATUS.
- **Every spawned agent gets its name** (ROSTER) so the user can track + address it.
- **Auto-commit** at milestones without asking (sole author).
- Assessor honesty patterns to pre-empt: synthetic data disclosed in-caption; "validation" tables
  footnote which rows are expected to be loose; a blanket agreement claim must name its own
  daggered exception.
- **Caption-vs-cache kind check (added 2026-07-14, Ch6 BLOCK):** for EVERY figure, verify the
  caption's real/synthetic claim against the committed cache's `data_source` kind in prov.json —
  never against the chapter's overall reputation. A synthetic figure slipped in as "real" is
  easiest to miss in a chapter that is meticulous everywhere else (four gates passed one). Owners:
  Fig at draw time, Vista + Styla + Judge at gate time, writer at caption time.
- **Comment-swallowed-prose check (added 2026-07-14, Ch5 BLOCK):** a multi-line `% src:` block can
  silently eat the first clause of the sentence that resumes after it (the author kept typing
  prose on the comment's last physical line) — valid LaTeX, invisible to build/cite gates, broken
  grammar in the PDF. Mechanical check (style-guardian, every gate): after every multi-line `%`
  block, the next VISIBLE prose token must begin a complete sentence (capital letter + subject).
- **Co-drafting / duplicate-writer discipline (added 2026-07-27, Ch7 two-Tracer/two-Neo
  collision — BINDING):** when a chapter file has more than one writer, (1) Edit tool ONLY,
  never Write the whole file; (2) section ownership named in the dispatch, one owner per
  `\section`; (3) every writer marks each completed section with a `% DRAFTED (<agent>, <date>)`
  comment, and an agent's FIRST action before writing any section is to check for that marker in
  its own sections — if present, STOP and report to Maestro instead of writing; (4) a re-spawned
  role's superseded instance is live routing (peer mail revives it): Maestro either tells it
  explicitly "superseded — on any wake, forward to Maestro and END" or does not re-spawn until
  true termination; (5) acronym/notation/glossary rows get a single named owner per row at
  dispatch (duplicate rows fail the parity gate); (6) on any collision flag, Maestro ratifies a
  section split within minutes — never let two instances keep moving. (7) ARTIFACTS TOO, not just
  files (2nd instance, same day: a 950 MB dataset pulled+extracted by a non-owner while its owner
  ran a no-disk streaming loader — cost 3 GB on a 14 GB-free machine): before a wave goes live,
  every artifact that will be WRITTEN or FETCHED (files, downloads, caches, extractions) gets
  exactly one named owner in the dispatches, and any shared task list is reconciled against the
  agent board — a task list running beside the board is a second ownership registry and WILL fork.
  Raw pulls stay in ~/.cache/nvmt/<dataset>/ as archives; extract only if the owner's loader
  cannot stream, and delete the extraction after caching.
- **Abbreviation first-use check (added 2026-07-15, user-caught in the 187pp review — BINDING):**
  NO abbreviation/acronym appears undefined. Every one is expanded at its FIRST book-wide use as
  "full term (ABBR)" (chapters may re-expand at their own first use for dip-in readers). A
  front-matter ACRONYMS list (twin of the Notation glossary, same same-change + parity-gate
  discipline via `scripts/check-acronyms.sh`) carries every abbreviation in the book. Writers
  expand at first use; style-guardian gates mechanically every chapter (new acronym ⇒ first-use
  expansion + Acronyms row in the SAME change); Judge spot-checks. SI units (Hz, m, s, dB) exempt.
- **BOOKGRAPH navigation-first (added 2026-08-14, user directive — token economy):** the book has
  a generated navigation graph: `agent-system/graph/GRAPH.md` (digest: every section with
  file:line-range + inbound-cref counts + nav summary) and `bash scripts/graph.sh
  where|inbound|outline|cites|deps` for queries. Regenerated by `scripts/build-graph.py` (wired
  into `build.sh`, advisory). PROTOCOL: an agent needing to LOCATE content (where does concept X
  live, who crefs my section, which sections cite key K, what's in chapter N) queries the graph
  FIRST and then Reads ONLY the returned line-range — never read a whole chapter to find one
  section. HARD LIMIT (user ruling 2026-08-14, quality non-negotiable): the graph + summaries are
  NAVIGATION ONLY. Any agent WRITING or GATING content MUST read the actual source lines of every
  section it touches or judges; nobody authors, reviews, or scores from a summary. Summary cache
  `agent-system/graph/summaries.json` is hash-keyed per section: editing a section auto-invalidates
  its summary, and the owner of a content change refreshes the stale summary in the SAME change
  (same-change discipline as notation/acronym parity; staleness is a warning, not a build failure).

## 11. Cross-chapter consistency (hard) — added 2026-07-13 after the Ch1↔Ch2 pass
Per-chapter gates examine a chapter in ISOLATION; every defect class below sailed through
PASS 7/7 until the user caught it. So when a chapter (or major section batch) lands, Maestro
runs this gate as pipeline step §9.8 — proactively, before user review.

**The gate = two parallel READ-ONLY reviews, distinct lenses, then one owner fix-pass:**
- `editor` (structural lens): redundancy vs all existing chapters (one-concept-one-home,
  RULES #5 — recall-by-`\cref`, never re-teach), cross-ref gaps BOTH directions, sibling-section
  parity, flow/transitions, stale frames.
- A **fresh-eyes domain peer** (an expert who did NOT write these chapters): contradictions,
  claim/number drift, math verification, overclaims, depth gaps a practitioner would feel.
  Fresh eyes are the point — the author and the author-adjacent gates share the author's blind
  spots (the Ch1-"industrial" vs Ch2-"consumer-grade" contradiction survived four gates).
Maestro merges both into ONE severity-ordered list (must/should/polish, every item file:line),
rules on conflicts, and dispatches the owning expert once. Then Styla + (if math touched) the
peer re-check + Judge re-gate + build.

**Defect classes this gate exists to catch (check each explicitly):**
1. **Re-teaching** — new chapter re-derives/re-defines what an earlier chapter owns. Fix: open
   with "Recall from `\cref{...}`", keep only the NEW increment. A restated equation is labeled
   as a restatement of the original, not silently re-numbered.
2. **Factual contradiction** — the same device/dataset/number characterized differently across
   chapters. Prevention: any VERDICT about a shared dataset/device (grade, key numbers, license,
   quirks) gets ONE canonical wording registered in `_shared.md`; later chapters quote it.
3. **Stale frames** — accretion (voice-note-by-voice-note growth) leaves the chapter's cold-open,
   Takeaways, and header comments describing an older shape of the chapter ("placeholder" language
   for sections that now exist; a Takeaways that omits a whole section). RULE: whenever sections
   are ADDED to a chapter, the same pass MUST re-read and update its frame (open + Takeaways +
   header comment). The frame is part of the diff, always.
4. **Missing back-refs** — older chapters should gain forward-`\cref`s into the new chapter where
   they promise "later" ("kept honest online", "covered in a later chapter"). Sweep earlier
   chapters for now-resolvable promises; cross-refs are BIDIRECTIONAL.
5. **Sibling-section parity** — parallel treatments (per-sensor, per-method sections) must mirror
   the same arc (model → methods+equations → costs → detection → init, or whatever arc the first
   sibling established). The later sibling may be leaner where the shared concept is genuinely
   covered (`\cref`, don't clone), but every BEAT must exist or be explicitly N/A.
6. **Placement drift after growth** — added prose pushes floats away from their concept; re-run
   the §6 concept-proximity check after any prose-growth revision, and reposition floats in the
   SOURCE (a float can't sit inside a tcolorbox — place it immediately before the box if the
   `\cref` lives inside one).

- **Amended-ruling dependent-claim sweep (added 2026-07-28, Ch7):** an amended ruling
  falsifies prose it does not NAME — when any ruling is amended, grep the chapter for
  claims DEPENDENT on the old version, not just the sites the amendment lists.
  (Instances: the R4.16 span amendment also killed a battery-table cell; the R4.11
  clock amendment also killed the case study's "clocks offset by days" line — both
  found only by the dependent-claim grep.) Run at §11 and at every fix-pass close.

- **Confirmed-frame audit rule (added 2026-07-29, Edith's Takeaways gaps):** a frame
  written BEFORE its evidence, whose evidence then AGREES with it, gets sharpened by
  importing the confirming numbers and skipping the qualifying ones — nobody audits
  a frame that came true. Check a confirmed frame against the findings that did NOT
  flatter it (the attribution CONCLUSION, not just its number; the asymmetry that
  qualifies the thesis). Corollary: intent checklists inside frames are claims too —
  a checklist misdescribing the evidence is how a wrong claim enters via someone
  drafting FROM the checklist.

- **A skeleton greps every label it names against `\label{}` on disk before hand-over** (Edith, Ch13): a
  label derived from a FILENAME was wrong (Ch2's label is shorter than its slug), and a skeleton comment
  told the drafter to `\cref` a chapter that does not exist yet — a comment is the most-copied text in a
  skeleton and must obey the forward-reference rule the skeleton teaches. One grep at skeleton close.
- **A cross-chapter `\cref` is a claim that the cited result varies the SAME KNOB** (Neo/Judge, Ch12 F1):
  check the independent variable at the far site, not just the finding — Ch10's consistency arm varied the
  heading prior while the citing claim was about position over-confidence; the citation documented a
  neighbouring blindness. The same-diet rule applied to a citation instead of an arm.

## 12. Reader-experience gates (hard) — added 2026-07-19 retrospective
- **UNSTATED CONDITIONING (added 2026-07-28, R4.23 — the general form of four Ch7
  instances):** a printed number that is TRUE given something the reader is not told —
  a baseline that consumed truth, a negative result conditioned on an unstated warm-up,
  a headline drawn from the best of N placements, a reversal resting on 15 windows.
  Gate check (Judge + fresh-eyes reviewer): for every headline number ask "true given
  WHAT?" and verify the conditioning is stated within reading distance of the number
  (count, span, placement, what the baseline saw). The instances differ; the class is
  one question. Instance #5, the only SIGN-FLIPPING one (2026-07-28): "held out" with
  its LEVEL unstated — track vs session vs subject vs site. On a few-subject corpus,
  subject-level is the only holdout that means anything for a human-motion model; a
  same-subject different-track holdout memorizes the gait and reverses verdicts. Every
  "held out" in prose or a cache span states its level.
- **EDIT-MECHANICS SWALLOWED PROSE, both directions (added 2026-09-17, Tracer's Ch9 catch):** the
  comment-swallowed-prose class (§9, "Comment-swallowed-prose check") has TWO distinct root causes
  and both still render the identical symptom (a `%` line whose text ends with a prose fragment that
  continues, or should have continued, on the next rendered line). (1) COMMENT APPENDED TO PROSE: a
  provenance comment typed onto the END of a live prose line, eating that line's own continuation —
  the original five instances this rule was written for. (2) PROSE APPENDED TO COMMENT, the new
  shape: an Edit whose `old_string` ends MID-LINE, so the untouched REMAINDER of that source line (a
  live prose fragment) gets silently re-attached to the last line of the `new_string`, which happens
  to be a comment — the fragment is never touched or inspected, it moves because of where the cut
  ended, and it now renders as nothing (commented out) while the paragraph below begins mid-sentence.
  Both shapes are already covered by the mechanical gate (`check-swallowed-prose.sh` Pattern 1: any
  comment line with body content immediately followed by a lowercase-starting live line; Pattern 2:
  a trailing `%`-plus-comment glued to the end of a prose line with no space). The PREVENTION is
  editing discipline, not a new regex: **a provenance comment starts its own line, AND an edit whose
  replacement ends in a comment must end its `old_string` at a line break** — check the character
  immediately after the last character of `old_string` before writing, every time the replacement's
  last line is a comment; if it is not a line break, the remainder of the cut line is about to be
  silently commented out.
Producer gates verify what agents were TOLD to produce; a paying reader notices classes nobody
was told about. Both instances this arc were user-caught: undefined abbreviations (27 defects,
GPS/INS/PDR never expanded) and figure beauty ("competent, not beautiful"). The rule:
1. When the user catches a defect CLASS, the fix is threefold: fix the instances, build a
   MECHANICAL gate for the class (check-acronyms.sh; DESIGN.md + Vista's beauty dimensions), and
   bank the pattern here. Never just fix the instance.
2. Mechanize every check that can be mechanized — the acronym script out-caught the careful
   manual audit on its first run. Machine markers (\notrow/\acrow) are designed into every
   reference system from day one.
3. Periodically (each Part boundary or user review), run a deliberate READER'S-EYE pass over the
   built PDF asking only: what would a reader notice that no gate checks? (Candidates known but
   unbuilt: index coverage, cross-page figure/table balance, worked-example difficulty ramp.)
4. **GATE FOR ABSENCES, because every gate we own checks PRESENCES** (Judge, Ch9, 2026-09-17). Five
   gates passed that chapter and all five check that something present is correct: figures against
   captions, cites against `refs.bib`, numbers against keys, arms against rosters. All five surviving
   defects were ABSENCES: a missing key, a missing axis of a two-axis diagnostic, a missing rung scope,
   a missing corpus `\cite`, and a missing build. A presence check cannot see any of them, by
   construction, which is why they cleared every gate rather than slipping past a tired one.
   ADD TO THE ASSESSOR CHECKLIST, as a pass of its own: for each result paragraph, name what it does
   NOT print and why; for each corpus that supplies a number, a `\cite`; and for the build, the
   figures' `used on input line` numbers must match the source, since a stale inclusion is a freshness
   defect no page count reveals.

---
Hard-truth files every agent still reads first: `book/notation.tex`, `book/STYLEGUIDE.md`,
`book/figures/plotstyle.py`, `book/refs.bib`, `agent-system/memory/_shared.md` (router → `shared-terms.md`, `shared-conventions.md`, `shared-rulings.md`, `shared-canons.md`, read all four),
`agent-system/memory/preferences.md`, and this playbook.

### 12.x FRONT-MATTER PARITY (user directive 2026-08-22, hard)
A wave is not closed until `book/notation.tex` + `book/chapters/00-notation.tex` (symbol glossary) +
`book/chapters/00-acronyms.tex` + `_shared.md` Terms carry a row for EVERY new symbol, abbreviation and
canonical term the wave introduced. Spelling an abbreviation out everywhere to avoid adding its row is a
defect, not a workaround. Styla runs the pass (ADD-only on hard-truth files; existing rows are proposals);
Tex's build validates; Judge reports the parity counts (notation N/N, acronyms N/N) in every verdict.

### 7.x STALE-CLAIM SWEEP (Judge 2026-08-22b, hard)
A stale-VALUE sweep is not a stale-CLAIM sweep. After ANY cache re-emission, the fill owner re-reads, in the
same pass, every SCOPE WORD in the section AND its Takeaways/cold-open copy: every / all / none / never /
only / always / together / the first / the largest / the smallest. A quantifier carries no number, so a
number-keyed sweep passes straight over it; the summary paragraph is where quantifiers outlive the numbers
they were written beside. Mechanical aid: `grep -n -i -E "\b(every|all|none|never|only|always|together)\b"`
over the section's line range, each hit checked against the cache's per-population/per-arm arrays.

- SUMMARIES JSON HYGIENE (2026-08-22): summary text must contain NO raw double quotes (use single quotes);
  a no-shell Edit cannot validate JSON, and one unescaped quote silently reports the whole graph missing.

- SENTENCE RE-READ AFTER RE-EMISSION (Nova 2026-08-22h): a cache re-emission that moves NO number can still
  falsify WORDS (an epoch chosen differently, a pair no longer coincident). After any re-emission the fill
  owner re-reads every SENTENCE that describes the drawing or the data (caption, alt text, in-file comment,
  summary), not just every key that indexes it. Same shape as the stale-claim sweep, one artifact over.

### 12.y EM-DASH GATE (2026-08-22, hard)
`scripts/check-emdash.sh` (Cody) fails the build on any rendered em-dash (`---` or unicode) outside `%`
comments. Re-fills and republishes leaked 27 + 3 + 9 in one day after a zero-violation gate; a
per-wave Styla sweep is not a gate. Writers fix at the site (comma / period / colon / parentheses);
the user's standing preference is "cut em-dashes hard".

### 12.z RENDER FRESHNESS (Edith 2026-08-22d, hard)
A source fix is not a render. `scripts/check-figure-freshness.sh` (Cody) fails the build when a figure
script (or a cache it reads) is newer than its `out/` PDF. Caught: `11_case_study.py` re-keyed to the
EKF arm while the shipped PDF still drew the VQF-graded values beside an EKF-graded caption.

- A CLAIM-NARROWING EDIT IS ITSELF A NEW CLAIM (Judge 2026-08-22c): when a false universal is replaced by a
  count, enumerate the count's COMPLEMENT against the array too, and test any biconditional ("precisely",
  "only because", "exactly the three") in BOTH directions. Reviewers audit the number in the new sentence
  and skip the quantifier that replaced the old one. Corollary (Judge 08-22c addendum): narrowing TO a
  citation, a page, or a measurement is safe; narrowing to a COUNT or a BICONDITIONAL over a population
  creates a fresh obligation nobody audits unless the complement is enumerated in the same edit.

- KEY COMMENTS AT PARAGRAPH BOUNDARIES (builder 2026-08-22): a `% KEY:` / provenance comment inserted
  MID-paragraph swallows the next prose line on a careless Edit (the gate caught two in one pass). Place
  provenance comments after the paragraph's last sentence, never between sentences.

### 12.aa Final-review evidence discipline (banked 2026-09-12)

Consolidates the 2026-08-25/26 candidate bank preserved in
`memory/archive/maestro-2026-09-12-pre-compaction.md` and the
08-26i final-review closeout. Existing correction-is-a-claim, same-population,
sibling-sweep and printed-type rules still apply; these are their operational checks.

1. **Name the artifact version and completion signal.** A cache claim names its
   version/hash and exact keys. File presence is not completion: an owner must
   declare an emission complete before downstream work consumes it. A partial
   artifact must identify itself. Re-read the live artifact before acting on a hold
   or an old diagnosis. Retire expired guards after the producer invariant replaces them.
2. **Derive verdicts and prove both outcomes are reachable.** Compute verdict text
   from authoritative arrays; test positive and negative branches. Guards assert
   enduring invariants rather than the current defect. An accepted approximation
   names and checks the condition under which its justification expires.
3. **Verify the comparison, including unchanged values.** Read full-precision keys,
   not console formatting. Verify both arms, their versions and the same row/span
   before combining numbers. An unchanged-at-printed-precision verdict needs the
   same derivation as a changed one. Report tails alongside favorable medians.
4. **Formatting is evidence-bearing.** Fixed decimals can create false equality;
   choose a representation that preserves the contrast being taught. Use named
   formatting fields for multiple values. A key name does not establish a frame,
   unit, population or experimental arm; read its definition.
5. **Sweep all consumers of a changed claim.** Check emitter, provenance proposals,
   registry, caption, alt text, body, frame and verification notes. Remove the
   superseded assertion at its original site; an elsewhere retraction does not
   discharge it. A guard against one number cannot strand its sibling. Record the
   actual patterns/population inspected rather than promising 'every site swept'.
6. **Keep verification distinct from mutation.** Establish the baseline before
   changing it, then compare the result. Reproducibility checks must remove declared
   outputs and require their recreation; seeding a run with the outputs it is meant
   to reproduce is not a test. Audit writer call sites as well as existing artifacts.
   A cache-key diff cannot establish that every write path enforced a gate.
7. **A resumed search must reconstruct the same search.** Validate checkpoints,
   random-generator state and the complete decision history, or refuse the resume.
   Use stable process-independent seeds. Never promote an early partial population
   into a final result while the full experiment is running.
8. **A chart compares what the eye puts together.** A note cannot repair a reference
   line drawn for the wrong population. Separate incompatible populations spatially
   or draw the correct reference. Audit claims made by coincident marks and omitted
   series as carefully as printed digits. Recheck actual emitted font sizes after
   inclusion, including tick-label settings, and distinguish short legend swatches
   from axis-spanning rules before applying global line transformations.
9. **A repaired sentence creates a new claim.** Re-read its replacement enumeration,
   scope and antecedents, including comments and verification annotations. A decline
   is closed only when the owner's replacement is true. A grep is evidence only for
   the population its patterns can actually find.
10. **A handed claim is re-derived before it is acted on** (added 2026-09-17, three
   instances in one day, each caught only by opening the artifact the claim was about).
   A `% DRAFTED` marker was flagged as running ahead of the ruling board when the ruling
   already existed; a *confirmed* pass/fail reading was refuted by its own source table,
   because that floor carried two criteria and only one of them moved; and an audit
   scope of two sidecars was relayed as one, where the unrelayed half was the parent
   whose authority the other inherits. None of the three was carelessness. Each was a
   claim that travelled without the derivation that made it true. THE RECEIVER
   re-derives every handed claim against the artifact before acting on it, **including,
   and especially, a confirmation that matches what the receiver had already guessed**,
   which is the one least likely to be checked because it arrives feeling like closure.
   THE SENDER quotes the artifact rather than a reading of it. This is the §7 reviewer
   hand-off rule observed from the receiving end, and it applies to routing traffic, not
   only to drafts.
11. **When a must-fix is "this result is missing", the fix is the EMITTER publishing the key** (Judge,
   Ch9, 2026-09-17). A gate note saying "I found no rendered result" is an instruction to print
   something, and the nearest number is always in a report. In the instance that produced this rule the
   quantity existed only in a phase-1 report table, so the fix pass took it from there and imported with
   it a different diet, a different population, a single rung, and half of a two-axis result. ORDER: the
   emitter publishes the key, then the prose quotes the SIDECAR. Never the prose quoting the run.
   Otherwise the one paragraph a chapter added to satisfy a reviewer is the one paragraph in it with no
   provenance. Sharpest corollary of the banked relay rule: **a chapter that documents its report and
   its sidecar disagreeing, and then prints from the report, has refuted itself in its own header.**

Source history remains in `memory/archive/maestro-2026-09-12-pre-compaction.md`
(2026-08-25/26 entries) and
`memory/archive/LEDGER-2026-09-12-pre-timing.md`; no numerical or experimental
verdict from that historical record is re-published by this consolidation.

### 12.ab Annotation clearance and complete placed-figure coverage (2026-09-13)

User examples Figures1.9,1.15,1.21,1.23 exposed a repeated defect that earlier
font/provenance checks missed: labels occupy drawing/data space, opaque boxes hide
marks, and leaders have ambiguous or false destinations. A clean compile is not a
visual verdict.

- Reserve annotation/legend lanes before drawing. Preserve data and scientific
  geometry; do not fix collisions by masking traces, shrinking below print-size
  limits, or silently clipping extrema. A white box is not proof of clearance.
- Check every callout against the actual mark it names. Leaders must end at the
  intended curve, point, uncertainty band or component, not nearby empty space.
  Keep panel titles/subtitles and inset explanations in separate clear bands.
- Inspect full placed pages and enlarged busy regions. Font-size, source-hash and
  reference gates remain necessary but cannot substitute for seeing the figure.
  Grid/label contact is judged by readability; actual data occlusion is a defect.
- Keep caption, alt/fallback, drawing labels and provenance descriptions aligned
  with the displayed axes, populations and traces. A valid cached series omitted
  by the renderer is a rendering defect; never fabricate data to match a caption.
- For final-book review, create an inventory of EVERY placed figure, with label,
  actual physical/printed page, source and artifact identity. Verify page mapping
  against the PDF itself; stale aux files are not evidence. The release coverage
  table must contain every inventory label exactly once, with a current verdict
  and viewable evidence. Missing/unreviewed entries or unresolved material FIXes
  block final visual sign-off. Prior unchanged artifacts may retain an explicitly
  identified review; changed drawings require independent recheck and fresh page fit.
- When a user supplies examples, diagnose the common mechanism and search the
  remaining inventory for it. Do not treat examples as the complete scope or
  merely patch those instances. Bank the fix pattern and record actual coverage.
- **BUDGET ZOOM OVER BREADTH (Vista, 2026-09-17, distilled from five passes in one
  day).** Every defect that survived longest that day was invisible at figure zoom.
  Each was found only by a 600 dpi crop of the PLACED page, or by reading the in-plot
  note and the caption aloud back to back: an arrowhead stopping one head-length short
  of the mark it named, the same sentence printed twice in an in-plot note and a
  caption four lines apart, a gridline passing through a glyph, and a two-word orphan
  created by a shared-style fix. So a placed-figure pass takes 600 dpi crops of EVERY
  annotated region rather than covering more figures at lower magnification. A
  full-page look answers whether the figure FITS; only the crop answers whether the
  annotation is TRUE. The duplicate-sentence catch is the second instance of §6's
  read-aloud dedup test, so that test is now a standing step on any figure carrying
  both an in-plot note and a caption.
- **AFTER ANY SHARED-STYLE CHANGE, RE-READ EVERY NODE CARRYING THAT STYLE (Fig, same
  day).** A style edit is a multi-site edit, so this is the sibling-sweep rule applied
  to style nodes instead of to scripts. One of the day's surviving defects was a
  two-word orphan the shared-style fix created at a node nobody had a reason to open.
  The fixer enumerates the nodes on the changed style and reads each one before
  closing, rather than reading only the node that motivated the change.
- **MOVE THE CEILING INSTEAD OF MASKING THE COLLISION (from `07_gvio_dropout`); this
  is the preferred form of the white-box fix.** When a note overlaps a rule or a trace,
  re-solve the axis limits so the overlap cannot occur, rather than covering it. The
  first bullet of this section already says a white box is not proof of clearance;
  this names what to do instead. Masking leaves shrapnel that clears every gate,
  because the render looks clean at figure zoom and only the placed-page crop shows
  the seam.

Current evidence: briefs/2026-09-13-complete-figure-pass.md and the three Vista
coverage reports under memory/scans/2026-09-13-vista-*. All scientific cache
changes remain under the separate data/provenance protocol.

### Title/heading rename rule (banked 2026-09-19, review wave)
A chapter title is not only a heading. Any diagram that labels chapters (e.g. `09_system.py`) is a
second home for every title. On a title change: grep `book/figures/*.py` and `out/*.prov.json` for the
old string, delete the derived cache, re-render, fresh sidecar. Owner: Fig. Gate: Styla greps figure
PDF text for retired titles.

### Sweep the summaries (banked 2026-09-19, three instances)
When a claim is GRADED at its teaching site (e.g. heading observability vs Earth rate), sweep every
SUMMARY surface for the ungraded form: Takeaways, cold open, section-summary JSON, INTENT blocks,
captions. Compression discards qualifiers first. Gate: grep the banned absolute across the chapter
AND its summaries after every graded edit. Positional words about floats ("figure above") are
pagination claims: always `\cref`.

### Float move: check the destination sentence (banked 2026-09-19)
When a float is relocated to an earlier `\cref` site, re-read that sentence against the CURRENT
drawing. A cref written before the figure grew a feature enumerates what the figure showed then;
moving the float under it turns a harmless omission into a visible one. Owner: chapter author,
same change as the move.

### Exponents in PDFs: read the rendered page (banked 2026-09-22)
WebFetch text extraction turned AN-602's fourth root into "square root ... / 4". Any radical,
exponent, or subscript that a chapter prints is verified from the page IMAGE (rasterize and look),
never from extracted text. Owner: cite-verifier; record "read as image" in the refs.bib trailer.

### One instance per artifact; a message wakes the old name (banked 2026-09-22)
A SendMessage to a stale agent name resumes that older instance. Two Sable instances then wrote
the same new cache within two minutes. Rules: (1) approved new artifacts get an owner INSTANCE
name in the ruling, and only Maestro relays key requests to it; (2) an agent that finds itself
asked for an artifact it has no memory of reads STATUS + shared-rulings for the owner before
writing; (3) per-wave instance names (`<agent>-<wave>`), never the bare role name.

### Blanket figure sign-offs expire (banked 2026-09-22)
"All N figures signed" is false the moment one row changes. FIGURES.md rows carry a per-row dated
sign-off; a domain reviewer who cannot see the PDF says so and confines the verdict to numbers,
physics, and disclosure. Per-row review of Ch4 found 5 FIX among 6 "signed" rows (unsupported
ringing claim, samples called spikes, wrong mechanism blamed).

### Figures never print a chapter number (banked 2026-09-22, RW2-R15)
A chapter reorder renumbers every `\cref` for free but leaves "(Ch.\,3)" baked into a TikZ
node or a matplotlib annotation. Rule: figure text names a role or a home ("attitude filter",
"online calibration"), never a number. Gate: grep rendered strings in book/figures/*.py for
`Ch\.?\s*\d|Chapter\s*\d` (node/annotate/text calls; docstrings and prov notes are exempt but
tidied). Prose side: a chapter that moves EARLIER also needs a sweep for bare "already",
"so far", "to here", count words ("both", "two chapters") and the other chapter's key nouns
without a cref; string greps miss a "both" whose list grew from two to three.

### Domain sign-off is on the RENDER, not the source strings (banked 2026-09-23)
Correct labels in the wrong block, or a between-item gap tighter than a wrapped line's gap, make a
figure misdescribe the system while every string is right. The owning expert opens the rendered
PDF (the Read tool shows it even without a shell) and signs what a reader will group; a
string-only sign-off is withdrawn on first render. A role label is a claim about what the code
does: route it through the owner BEFORE rendering, and check block placement against the code
branch the label describes.
