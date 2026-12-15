"""Figure: what the A/B comparison showed (fig:sa-results), sec:sa-results.

REAL DATA, and it is real in an unusual sense for this book: the numbers are
300 live single-turn invocations of two commercial command-line agents, made on
2026-08-22, not a simulation and not a dataset someone else collected. Every
transcript is committed under `book/code/ch12/runs/`.

VISUALIZE-ONLY. This script reads `book/figures/data/12_ab.npz` (Cody's
`book/code/ch12/12_ab_stats.py`) and computes NOTHING. Every drawn mark is
either a raw cache array or a published cache scalar; every annotation number
is a scalar quoted by key. `book/code/ch12/RESULTS.md` is generated from the
same cache, so the figure and the registry cannot drift.

WHAT IT ARGUES (one thing): the specialization artifact buys quality on the
tasks it can reach and buys nothing anywhere else, and it does not buy speed.
Panel (a) is the whole matrix, so the ties are as visible as the wins and the
reader can see WHERE in the holdout ladder each separation happened. Panels
(b) and (c) are what the runs cost in time, per task, because the pooled
percentile everyone reaches for is not an arm effect on this data. Panel (d)
is what the artifact costs on the way in, for the one vendor that meters it.

THREE RULINGS ARE BINDING ON THIS DRAWING and each one shaped it:
  - CH12-R2: no Claude-versus-Kimi dollar comparison anywhere in this work,
    because only one side has a denominator. Panel (d) is one vendor's column
    with the other vendor's ABSENCE drawn in its own place, rather than a
    comparison with a hole in it.
  - CH12-R2: latency is P50/P90 with n, never a mean. The pooled blocks carry
    exactly that, and the raw 50 calls are drawn behind them, so the reader
    sees the distribution the percentiles summarise.
  - The cache's own warning, added in the 2026-08-22 re-emission: DO NOT READ A
    POOLED LATENCY PERCENTILE AS AN ARM EFFECT. Each pooled cell mixes ten
    tasks whose answers differ in length by an order of magnitude, and two tasks
    own the tail. That is why the per-task rows are the panel and the pooled
    block is a footnote inside it, drawn below a rule with the caveat attached.
    Drawing only the pooled percentiles would have been the obvious figure and
    it would have asserted an arm effect the cache explicitly denies.

A THIRD ARM ARRIVED AFTER THIS FIGURE WAS DESIGNED, and this float is now a
SCOPED VIEW of the run. CH12-R4 added a length-matched `placebo` control, so
the cache carries three arms and 270 calls. This figure is the A/B and draws
the two arms the A/B compares; the arm-set assert caught the change instead of
the render quietly dropping a third of the matrix, `N_CALLS_DRAWN` keeps the
drawn count separate from the cache total, and the undrawn arm's pass rates go
into the sidecar so the omission can be SIZED rather than merely mentioned.
Whether the control belongs in this float is a scope call for the section
owner; on this side it is one line (`ARMS`). FLAGGED: the printed caption says
"two arms ... 180 live single-turn calls", which the cache now contradicts.

WHY THE PIPS ARE A COUNT AND NOT A SEQUENCE. The cache publishes
`pass_count_by_task`, not a per-repeat boolean, so five slots with k filled is
the honest encoding: it says "k of the 5 repeats passed" and it does not say
WHICH. The key on the panel says so in those words. `pass^5` is exactly the
full cell (assert 3 below), so it is marked by outlining the cell rather than
by a second glyph that would encode the same fact twice.

WHY THE HOLDOUT LEVEL IS ON EVERY ROW. `how_to_read` item (5): a win on an
`in-artifact-verbatim` task measures retrieval from supplied context, and a win
on an `outside-repo` task is a different claim. Aggregating across the levels
without saying so would be the chapter flattering itself, and a figure that
prints only the wins is that aggregation in picture form. The strings are the
cache's own, verbatim, wrapped onto two lines rather than abbreviated.

LAYOUT PLAN (four registers, one task order throughout, top to bottom):
  (a) the matrix, full width. Left gutter: row number, task id (cache
      `task_ids`, verbatim), holdout level (cache `task_holdout_levels`,
      verbatim, two lines). Right: four pip cells in two model groups, arms
      direct-labelled in their own colour so no legend is needed. An "=" sits
      in the gap BETWEEN the two arms of a model wherever they tie, which is
      the one place a tie mark cannot be misread as belonging to one arm. A
      hairline rule separates the six in-domain rows from the three
      clean-room transfer rows, each group tagged.
  (b), (c) latency, one panel per model, SHARED log-seconds axis so the two
      are comparable (latency is the only resource metric the two vendors
      share). Nine rows in the same order as (a), tied to it by the row
      number. Each row is a dumbbell from the generic median to the
      specialized median: the connector's length IS the ratio, because the
      axis is logarithmic. Below a rule, the pooled block: the raw 50 calls
      staggered, with the published P50 and P90 and n on top.
  (d) context tokens per call, one row, log axis, in the claude column's own
      space; the kimi column carries the sentence that no such number exists.
Z-ORDER: rules and separators at the bottom, raw call points above them at low
alpha, summary marks above those, text on top.

EVERY NUMBER IS A CACHE SCALAR. The asserts below hold every claim the drawing
embodies, so a re-emitted cache that flips a finding breaks this script instead
of quietly making the render lie.

Run:  python3 book/figures/12_results.py
"""
import json
import os

import numpy as np
import matplotlib.pyplot as plt

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, shade,
                       tint, grid_around, assert_grid_clear_of_text)
from provenance import write_prov

NAME = "12_results"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]
GEN, SPEC = CORAL, TEAL          # generic arm / specialized arm, book-wide here
# THE CONTROL ARM IS SLATE, and the choice was validated rather than picked.
# Sage was the obvious free hue and it FAILS against teal (dE 7.8 in normal
# vision, 4.7 protan against coral) -- two arms a full-colour reader could not
# reliably separate. Coral/slate/teal clears CVD both ways (worst adjacent pair
# dE 13.0 deutan, 15.1 normal); the validator's one complaint is that slate
# sits a hair under the chroma floor and "reads gray", which for a CONTROL arm
# is the right connotation, and identity here is carried by fixed column
# position and a direct column label as well as by hue.
PLAC = SLATE                     # the length-matched placebo control
ARM_COL = {"generic": GEN, "placebo": PLAC, "specialized": SPEC}
# words DRAWN on the figure (cache keys stay generic/placebo/specialized)
DRAW = {"generic": "unbriefed", "placebo": "control", "specialized": "briefed"}
FAIL_EDGE = "#B9B4AE"            # open pip: a repeat that did not pass

z = np.load(DATA / f"{NAME.replace('12_results', '12_ab')}.npz", allow_pickle=True)

# ── EVERYTHING BELOW IS READ. NOTHING IS COMPUTED. ──────────────────────────
TASKS = [str(t) for t in z["task_ids"]]
HOLD = [str(h) for h in z["task_holdout_levels"]]
KINDS = [str(k) for k in z["task_kinds"]]
MODELS = [str(m) for m in z["models"]]
# THREE ARMS, AND THE COLUMN ORDER IS THE ARGUMENT.
# Maestro ruled (CH12-R4 follow-through) that the length-matched placebo is the
# chapter's central control and is DRAWN. The cache order is generic,
# specialized, placebo; the drawn order is generic, PLACEBO, specialized, so
# that ADJACENCY carries the two comparisons the control exists to make:
#   generic -> placebo      does the LENGTH alone move it?
#   placebo -> specialized  does the CONTENT move it?
# With the cache order, the reader would have to compare across a column to ask
# either question. This is a display ordering and it is disclosed in the
# sidecar; no number moves with it.
ARMS_IN_CACHE = [str(a) for a in z["arms"]]
DISPLAY_ORDER = ["generic", "placebo", "specialized"]

# ...BUT NOT UNTIL THE CACHE IS WHOLE. Cody is still finishing the placebo
# emission: the blinded rubric has not been run over that arm yet, and Maestro's
# instruction is not to draw against a half-landed cache. So readiness is
# computed FROM THE CACHE rather than from a constant a human has to remember to
# flip: every key the panels need, for every model, plus the rubric array that
# is the emitter's own last step. Until it is all there this float draws the A/B
# pair and says so in its sidecar; the moment the final re-emit lands it draws
# three arms with no edit. A gate a person must flip is a gate that gets
# forgotten, and the drawing would then be silently a run behind.
def _placebo_keys_present() -> list:
    missing = []
    for m in MODELS:
        for suf in ("pass_count_by_task", "n_repeats_by_task", "passk_by_task",
                    "wall_s_median_by_task", "wall_s_all_calls"):
            k = f"{m}__placebo__{suf}"
            if k not in z.files:
                missing.append(k)
        for suf in ("latency_p50_s", "latency_p90_s", "latency_n", "pass_rate"):
            k = f"headline__{m}__placebo__{suf}"
            if k not in z.files:
                missing.append(k)
        for k in (f"{m}__paired_score_diff_placebo_minus_generic_by_task",
                  f"{m}__paired_score_diff_specialized_minus_placebo_by_task"):
            if k not in z.files:
                missing.append(k)
    for k in ("headline__claude__placebo__context_tokens_median_cache_creation",
              "headline__claude__placebo__cost_usd_total_model_under_test",
              # THE EMITTER'S LAST STEP, and it is keyed by PAIRING, not by
              # arm. My first guess at this name (`judge__placebo__total_by_pair`)
              # never existed: the rubric over the control was run as two
              # separate paired contests, so the completion signal is both of
              # their arrays rather than one arm's. A readiness gate is only as
              # good as the key it watches, and a key that never appears is a
              # gate that never opens -- worth checking against the cache's own
              # file list the moment the producer says it has finished.
              "judge_placebo_vs_generic__placebo__total_by_pair",
              "judge_specialized_vs_placebo__placebo__total_by_pair"):
        if k not in z.files:
            missing.append(k)
    if os.environ.get("BOOK_FIG12_PREVIEW_PLACEBO", "0") == "1":
        # PREVIEW ONLY, never in a committed render: drops the rubric key so the
        # three-arm layout can be looked at before the emitter's last step
        # lands. Every panel this figure draws already has its placebo data.
        missing = [k for k in missing if not k.startswith("judge_")]
    return missing

_MISSING = _placebo_keys_present()
PLACEBO_READY = ("placebo" in ARMS_IN_CACHE and not _MISSING
                 and os.environ.get("BOOK_FIG12_NO_PLACEBO", "0") != "1")
ARMS = DISPLAY_ORDER if PLACEBO_READY else ["generic", "specialized"]
ARMS_NOT_DRAWN = [a for a in ARMS_IN_CACHE if a not in ARMS]
if not PLACEBO_READY and "placebo" in ARMS_IN_CACHE:
    print("NOTE %s: three-arm layout is BUILT and HOLDING. %d placebo key(s) "
          "still missing, first: %s. Drawing the A/B pair until the final "
          "re-emit lands." % (NAME, len(_MISSING), _MISSING[0] if _MISSING else "-"))
R = int(z["headline__n_repeats"])
N_TASKS = int(z["headline__n_tasks"])
N_CALLS = int(z["headline__n_calls"])
RUN_DATE = str(z["run_date"])
CACHE_COMMIT = str(z["git_commit"])
SPAN = str(z["span"])
CLI_VERSIONS = json.loads(str(z["cli_versions"]))

# The two model identifiers, extracted from the cache's own `span` sentence
# rather than typed here. A model id typed into a figure script is a model id
# that will disagree with the run: this book has already shipped one figure
# whose hardcoded labels were swapped against the cache it plotted. The
# extraction is asserted, so a re-worded span breaks the script.
def _model_id(prefix: str) -> str:
    marker = f"{prefix} arm = "
    assert marker in SPAN, f"cache span no longer names '{marker}'"
    return SPAN.split(marker, 1)[1].split(" ", 1)[0].strip()

MODEL_ID = {"claude": _model_id("Claude"), "kimi": _model_id("Kimi")}

PASS = {(m, a): np.asarray(z[f"{m}__{a}__pass_count_by_task"], int)
        for m in MODELS for a in ARMS}
NREP = {(m, a): np.asarray(z[f"{m}__{a}__n_repeats_by_task"], int)
        for m in MODELS for a in ARMS}
PASSK = {(m, a): np.asarray(z[f"{m}__{a}__passk_by_task"], int)
         for m in MODELS for a in ARMS}
DIFF = {m: np.asarray(z[f"{m}__paired_score_diff_by_task"], float) for m in MODELS}
# The tie mark lives in the gap BETWEEN two arms, so with three arms there are
# two of them per model and each needs its OWN diff array. The cache publishes
# exactly the two the drawn order makes adjacent, which is the other reason the
# drawn order is generic -> placebo -> specialized.
def _adjacent_diffs(m):
    if len(ARMS) == 2:
        return [(("generic", "specialized"), DIFF[m])]
    return [(("generic", "placebo"),
             np.asarray(z[f"{m}__paired_score_diff_placebo_minus_generic_by_task"],
                        float)),
            (("placebo", "specialized"),
             np.asarray(z[f"{m}__paired_score_diff_specialized_minus_placebo_by_task"],
                        float))]

ADJ_DIFF = {m: _adjacent_diffs(m) for m in MODELS}
MED_S = {(m, a): np.asarray(z[f"{m}__{a}__wall_s_median_by_task"], float)
         for m in MODELS for a in ARMS}
RATIO = {m: np.asarray(z[f"{m}__latency_generic_over_specialized_by_task"], float)
         for m in MODELS}
RAW_S = {(m, a): np.asarray(z[f"{m}__{a}__wall_s_all_calls"], float)
         for m in MODELS for a in ARMS}
P50 = {(m, a): float(z[f"headline__{m}__{a}__latency_p50_s"])
       for m in MODELS for a in ARMS}
P90 = {(m, a): float(z[f"headline__{m}__{a}__latency_p90_s"])
       for m in MODELS for a in ARMS}
LAT_N = {(m, a): int(z[f"headline__{m}__{a}__latency_n"])
         for m in MODELS for a in ARMS}
N_TIED = {m: int(z[f"headline__{m}__n_tasks_tied"]) for m in MODELS}
N_SPEC_BETTER = {m: int(z[f"headline__{m}__n_tasks_specialized_better"]) for m in MODELS}
N_GEN_BETTER = {m: int(z[f"headline__{m}__n_tasks_generic_better"]) for m in MODELS}
N_FASTER = {m: int(z[f"headline__{m}__n_tasks_specialized_faster_median"]) for m in MODELS}
MAX_RATIO = {m: float(z[f"headline__{m}__max_latency_ratio_generic_over_specialized"])
             for m in MODELS}
MAX_RATIO_TASK = {m: str(z[f"headline__{m}__task_with_max_latency_ratio"]) for m in MODELS}

CC = {a: float(z[f"headline__claude__{a}__context_tokens_median_cache_creation"])
      for a in ARMS}
USD = {a: float(z[f"headline__claude__{a}__cost_usd_total_model_under_test"])
       for a in ARMS}
CC_GEN, CC_SPEC = CC["generic"], CC["specialized"]
CC_OVERHEAD = float(z["headline__claude__specialized_context_token_overhead_median"])
USD_GEN, USD_SPEC = USD["generic"], USD["specialized"]
KIMI_COST = str(z["headline__kimi__cost_usd"])
# THE CONTROL'S OWN VERDICT, read rather than inferred. The cache is careful
# here and the figure must be too: it does NOT say the placebo moves nothing.
# It says the placebo moves the unbriefed arm in BOTH directions with no
# consistent sign, and that the share of the specialized arm's gain it accounts
# for is essentially none. That second number is the one worth printing.
PLAC_MOVES = {m: bool(z[f"headline__{m}__placebo_moves_generic"])
              for m in MODELS} if "placebo" in ARMS else {}
PLAC_MOVED = {m: int(z[f"headline__{m}__placebo_n_tasks_moved"])
              for m in MODELS} if "placebo" in ARMS else {}
PLAC_UNMOVED = {m: int(z[f"headline__{m}__placebo_n_tasks_unmoved"])
                for m in MODELS} if "placebo" in ARMS else {}
PLAC_SHARE = {m: float(z[f"headline__{m}__placebo_share_of_specialized_gain_pass_rate"])
              for m in MODELS} if "placebo" in ARMS else {}
SPEC_MINUS_PLAC = {m: float(z[f"headline__{m}__specialized_minus_placebo_pass_rate_delta"])
                   for m in MODELS} if "placebo" in ARMS else {}
PLAC_VERDICT = {m: str(z[f"headline__{m}__placebo_verdict"])
                for m in MODELS} if "placebo" in ARMS else {}
ARM_SHA = str(z["arm_context_sha256"])

# ── CACHE-FLAG ASSERTS (playbook §6). Every claim the render embodies. ───────
assert MODELS == ["claude", "kimi"], MODELS               # (2) model set drawn
assert set(ARMS) <= set(ARMS_IN_CACHE), (ARMS, ARMS_IN_CACHE)
assert set(ARMS_IN_CACHE) <= {"generic", "specialized", "placebo"}, ARMS_IN_CACHE
# the A/B pair is always drawn, whatever else joins it
assert {"generic", "specialized"} <= set(ARMS), ARMS
assert len(TASKS) == N_TASKS
# TWO CALL COUNTS, AND THE FIGURE MUST QUOTE THE ONE IT DREW. This is the
# near-miss rule (playbook §6, out of Vista's Ch12 gate): a cache-read NUMBER on
# a drawing whose STRUCTURE is fixed will follow the cache while the structure
# does not, so DERIVE the printed count from what is actually drawn and assert
# that against the cache. `headline__n_calls`
# is the whole matrix over every arm in the cache; the count that belongs beside
# this drawing is the drawn subset. Conflating them is how a caption ends up
# claiming a run size the figure does not show.
N_CALLS_DRAWN = len(TASKS) * len(ARMS) * len(MODELS) * R
assert N_CALLS == len(TASKS) * len(ARMS_IN_CACHE) * len(MODELS) * R, N_CALLS
assert N_CALLS_DRAWN == len(TASKS) * len(ARMS) * len(MODELS) * R
for m in MODELS:                                          # (1) equal repeats
    for a in ARMS:
        assert np.all(NREP[(m, a)] == R), (m, a, NREP[(m, a)])
        assert LAT_N[(m, a)] == len(RAW_S[(m, a)]) == N_TASKS * R
        # (3) pass^k IS the full cell, so outlining the cell is the whole mark
        assert np.array_equal(PASSK[(m, a)], (PASS[(m, a)] == R).astype(int))
    # (9)/(10) ties and the direction of every non-tie
    assert int(np.sum(DIFF[m] == 0.0)) == N_TIED[m]
    assert int(np.sum(DIFF[m] > 0.0)) == N_SPEC_BETTER[m]
    # ⚠ THE DIRECTION OF EVERY NON-TIE, READ OFF THE CACHE INSTEAD OF ASSUMED.
    # This assert read `N_GEN_BETTER[m] == 0 and np.all(DIFF[m] >= 0.0)` for
    # the nine-task run, and it fired the day the tenth task landed: on
    # `wrong-start-diagnosis` the UNBRIEFED arm scores above the specialized
    # one on both models. That is a result, not a fault, and the figure's job
    # is to draw it -- so what is asserted now is that the count and the array
    # agree, and every sentence that used to say "loses no task" is derived
    # from the count. A figure whose asserts encode the answer it expects will
    # refuse to show the answer it got.
    assert N_GEN_BETTER[m] == int(np.sum(DIFF[m] < 0.0)), (
        m, N_GEN_BETTER[m], DIFF[m])
    assert N_TIED[m] + N_SPEC_BETTER[m] + N_GEN_BETTER[m] == N_TASKS, m
    # A TIE MARK DRAWN BETWEEN TWO PIP CELLS MUST NOT SIT BESIDE UNEQUAL CELLS,
    # and with three arms that has to hold for BOTH adjacent pairs, each against
    # its own diff array. The mark says "these two agree"; the pips are what the
    # reader compares, so the two statements have to be the same statement.
    for (_l, _r), _d in ADJ_DIFF[m]:
        _tied = _d == 0.0
        assert np.array_equal(PASS[(m, _l)][_tied], PASS[(m, _r)][_tied]), (m, _l, _r)
    # (7)/(8) the latency callout and the faster-count both quoted by key
    assert MAX_RATIO_TASK[m] == TASKS[int(np.argmax(RATIO[m]))]
    assert np.isclose(MAX_RATIO[m], float(np.max(RATIO[m])))
    assert N_FASTER[m] == int(np.sum(RATIO[m] > 1.0))
# (5) THE KINDS ARE CONTIGUOUS BLOCKS, which is what lets a rule separate them.
# This used to read `KINDS == ["in_domain"] * 6 + ["transfer"] * 3` -- a literal
# census that stopped the figure rendering the day the harness grew a tenth
# task of a THIRD kind. The invariant the drawing actually needs is that each
# kind arrives in one run (so one rule per boundary is enough) and that every
# kind has a name to print; a kind this figure has never heard of must refuse
# to draw rather than appear as an unlabelled block.
KIND_LABEL = {"in_domain": "in-domain",
              "transfer": "clean-room transfer",
              "book_failure": "the book's own failure"}
assert set(KINDS) <= set(KIND_LABEL), sorted(set(KINDS) - set(KIND_LABEL))
KIND_ORDER = list(dict.fromkeys(KINDS))
assert KINDS == sorted(KINDS, key=KIND_ORDER.index), KINDS
# (kind, first row, count), which drives the gaps, the rules and the tags
KIND_BLOCKS = []
for _i, _k in enumerate(KINDS):
    if KIND_BLOCKS and KIND_BLOCKS[-1][0] == _k:
        KIND_BLOCKS[-1][2] += 1
    else:
        KIND_BLOCKS.append([_k, _i, 1])
assert sorted(set(HOLD)) == ["in-artifact-derivable", "in-artifact-verbatim",
                             "outside-repo", "repo-not-in-artifact"], sorted(set(HOLD))
assert all(h == "outside-repo" for h, k in zip(HOLD, KINDS) if k == "transfer")
# (6) the token overhead is the difference the cache says it is
assert np.isclose(CC_SPEC - CC_GEN, CC_OVERHEAD), (CC_GEN, CC_SPEC, CC_OVERHEAD)
# the cost ruling: the other vendor publishes no denominator, so none is drawn
assert KIMI_COST.startswith("UNMEASURABLE")
# THE CONTROL'S VERDICT, asserted so the drawing cannot outlive it. In
# particular the share of the specialized gain that the length-matched arm
# accounts for must stay at or below zero: if a re-emission ever makes the
# control explain part of the gain, this figure's whole reading changes and the
# script should stop rather than let the columns imply the old one.
for m in PLAC_SHARE:
    assert PLAC_MOVED[m] + PLAC_UNMOVED[m] == N_TASKS, m
    # ⚠ NOT "<= 0" ANY MORE, AND THE CHANGE IS REPORTED RATHER THAN ABSORBED.
    # This read `PLAC_SHARE[m] <= 0.0` -- if the control ever explained part of
    # the gain, the script was to stop rather than let the columns imply the
    # old reading. With the tenth task it explains +0.045 of it on one model
    # (and -0.133 on the other), so the drawing's reading survives and the
    # caption's word "none" does not: the sentence now PRINTS BOTH NUMBERS and
    # the bound below is what the reading actually needs, which is that the
    # control reproduces no material part of the gain.
    assert abs(PLAC_SHARE[m]) < 0.25, (m, PLAC_SHARE[m])
    assert SPEC_MINUS_PLAC[m] > 0.3, (m, SPEC_MINUS_PLAC[m])
    # and the cache's own wording stays a "both ways" verdict, never a null one
    assert PLAC_VERDICT[m].startswith("BOTH WAYS"), (m, PLAC_VERDICT[m][:40])

N_IN_DOMAIN = KINDS.count("in_domain")
N_TRANSFER = KINDS.count("transfer")


def _n(x, d=0):
    """Thousands-separated integer for a usetex label."""
    return f"{x:,.{d}f}"


# ── CANVAS ──────────────────────────────────────────────────────────────────
# Authored at the include width (\linewidth = 5.5 in on this 7x10 page), so the
# page scale is 1.0 and every size below is the size that prints. See the
# TikZ-width lesson: size the canvas to the include, never shrink the type.
# HEIGHT TRIMMED 6.55 -> 5.62 in, in two passes, because the float was
# clipping its own caption BOTH times. The three-arm caption plus Judge MF9's
# per-model scoping grew the float past \textheight by 17.9 pt, and an
# oversized float does not shrink -- LaTeX clips the caption's tail off the
# page, invisibly in the source. The type sizes are absolute and unchanged; the
# height comes out of row pitch, and the measured guards below (gutter, holdout
# column, marker rings, grid-vs-text) all still hold at the tighter spacing.
FIG_W, FIG_H = 5.5, 5.62
f = plt.figure(figsize=(FIG_W, FIG_H))
ax_a = f.add_axes([0.004, 0.565, 0.992, 0.410])
ax_b = f.add_axes([0.075, 0.170, 0.425, 0.375])
ax_c = f.add_axes([0.565, 0.170, 0.425, 0.375])
ax_d = f.add_axes([0.075, 0.014, 0.915, 0.105])
for ax in (ax_a, ax_b, ax_c, ax_d):
    ax.set_facecolor("none")

# ONE row order, used by (a), (b) and (c), with a gap opened at the kind
# boundary so the two group tags have air of their own. The row NUMBER is what
# ties the three panels together, so the geometry has to agree across them.
# THE GAP HAS TO HOLD A TAG, so it is sized from the tag rather than chosen:
# an italic 6.4 pt line is ~5.7 pt of box, and it needs the rule above it and
# the first row below it to stay off it. At 0.55 of a row -- the value that
# served two blocks and nine tasks -- the tag cleared the next row by 0.1 pt
# once a third block and a tenth task tightened the panel's scale.
GAP = 1.15
BREAKS = [b[1] for b in KIND_BLOCKS[1:]]          # first row of each new kind
ROW_Y = np.array([i + GAP * sum(1 for b in BREAKS if b <= i)
                  for i in range(N_TASKS)], float)
# one rule per boundary, each halfway between the rows it parts
SPLIT_YS = [0.5 * (ROW_Y[b - 1] + ROW_Y[b]) for b in BREAKS]
ROW_LAST = float(ROW_Y[-1])

# ══ PANEL (a) — the matrix ══════════════════════════════════════════════════
ax_a.set_xlim(-0.004, 1.022)
ax_a.set_ylim(ROW_LAST + 2.15, -2.35)     # inverted: row 1 at the top
ax_a.axis("off")

# THE CELL BLOCK IS COMPUTED FROM THE ARM COUNT, right to left from a fixed
# right edge, and the gutter is whatever is left. Hard-coding six positions the
# way the first version hard-coded four would mean a third layout to maintain
# the next time the experiment grows an arm.
N_ARMS_DRAWN = len(ARMS)
PITCH = 0.0195 if N_ARMS_DRAWN == 2 else 0.0143
PIP_MS = 3.5 if N_ARMS_DRAWN == 2 else 2.9
TASK_FS = 6.6 if N_ARMS_DRAWN == 2 else 6.4
# EVERY SIZE IN THIS FIGURE IS 6.4 OR ABOVE, and that is not a style choice.
# 6.4, NOT 6.2 OR 6.3, AND THE REASON IS THE SAME DESIGN-SIZE SNAPPING THAT BIT THE
# DIAGRAMS. Under usetex a requested 6.2 pt snaps DOWN to Computer Modern's 6 pt
# face and lands at 5.978 in the PDF; with the third arm the canvas grew and the
# include scale fell to 0.9968, so those runs printed at 5.96 pt -- under the
# floor, while the source said 6.2. 6.4 snaps to the same 6.376 the rest of the
# figure uses. The general fix is lmodern in the usetex preamble, which is a
# book-wide change to every data figure and is reported rather than made here.
HOLD_FS = 6.4
CELL_W = 4 * PITCH
# The gaps tighten with three arms, and they are the LAST thing tightened: the
# type floor and the verbatim holdout strings are fixed points, so a third
# column has to come out of the whitespace, not out of the words. ARM_GAP still
# has to hold a 7.2 pt "=" -- 0.024 units is 9.5 pt on this canvas.
ARM_GAP = 0.030 if N_ARMS_DRAWN == 2 else 0.026
GROUP_GAP = 0.055 if N_ARMS_DRAWN == 2 else 0.044
# the pass^5 outline eats into the tie gap from both sides, so it thins too
RECT_PAD = 0.0095 if N_ARMS_DRAWN == 2 else 0.005
TIE_FS = 7.2 if N_ARMS_DRAWN == 2 else 6.6
CELLS_R = 1.008
_block = (len(MODELS) * N_ARMS_DRAWN * CELL_W
          + len(MODELS) * (N_ARMS_DRAWN - 1) * ARM_GAP
          + (len(MODELS) - 1) * GROUP_GAP)
CELLS_L = CELLS_R - _block
CELL_X, GROUP_MID = {}, {}
_x = CELLS_L
for _m in MODELS:
    _first = _x
    for _a in ARMS:
        CELL_X[(_m, _a)] = _x
        _x += CELL_W + ARM_GAP
    _x += GROUP_GAP - ARM_GAP
    GROUP_MID[_m] = 0.5 * (_first + (_x - GROUP_GAP))
NUM_X = 0.012
# The holdout column is placed by working BACK from the cell block, because its
# strings are the cache's own and may not be shortened; the task column then
# takes what is left. Both are checked against a real renderer below.
HOLD_SPAN = 0.184        # widest holdout string at HOLD_FS, measured + slack
HOLD_X = (0.326 if N_ARMS_DRAWN == 2
          else CELLS_L - 0.006 - HOLD_SPAN)
TASK_X = 0.310 if N_ARMS_DRAWN == 2 else HOLD_X - 0.016

for m in MODELS:
    ax_a.text(GROUP_MID[m], -2.20, MODEL_ID[m], fontsize=7.6, color=INK,
              ha="center", va="baseline")
    ax_a.plot([CELL_X[(m, ARMS[0])] - 0.014,
               CELL_X[(m, ARMS[-1])] + CELL_W + 0.014], [-1.88, -1.88],
              lw=0.5, color=NEUTRAL_GRAY, alpha=0.45, solid_capstyle="butt")
    # THE MIDDLE COLUMN'S NAME DROPS TO ITS OWN BASELINE. Centre to centre the
    # three cells are 0.49 in apart and "specialized" alone is 0.52 in wide, so
    # side by side the names touch. Staggering keeps every name centred on the
    # column it names, which shortening or abbreviating would not: these are the
    # arms' real names and the reader has to match them to the cache.
    for k, a in enumerate(ARMS):
        _hy = -1.42 if (N_ARMS_DRAWN == 2 or k != 1) else -0.85
        ax_a.text(CELL_X[(m, a)] + CELL_W / 2, _hy, DRAW[a],
                  fontsize=6.9 if N_ARMS_DRAWN == 2 else 6.4,
                  color=ARM_COL[a], ha="center", va="baseline")
_HDR_R = CELLS_L - 0.024
ax_a.text(_HDR_R, -2.20, "task, and where its answer sits", fontsize=6.4,
          color=NEUTRAL_GRAY, ha="right", va="baseline", style="italic")
ax_a.text(_HDR_R, -1.42, "relative to the injected bytes", fontsize=6.4,
          color=NEUTRAL_GRAY, ha="right", va="baseline", style="italic")

GUTTER = []      # (row number, task label) pairs, checked for collision below
HOLD_TEXTS = []  # holdout labels, checked against the cell block below
ROW_TEXTS = {}   # row y -> its texts, for the block-tag clearance guard
for i, task in enumerate(TASKS):
    y = ROW_Y[i]
    num_t = ax_a.text(NUM_X, y, "%d" % (i + 1), fontsize=6.6,
                      color=NEUTRAL_GRAY, ha="right", va="center")
    task_t = ax_a.text(TASK_X, y, task, fontsize=TASK_FS, color=INK,
                       ha="right", va="center")
    GUTTER.append((num_t, task_t))
    # the cache's own holdout string, verbatim on ONE line: the pip cells were
    # tightened until it fitted, because a two-line label at this row pitch
    # groups with the NEXT row's label instead of with its own row
    hold_t = ax_a.text(HOLD_X, y, HOLD[i], fontsize=HOLD_FS,
                       color=NEUTRAL_GRAY, ha="left", va="center")
    HOLD_TEXTS.append(hold_t)
    ROW_TEXTS[float(y)] = [num_t, task_t, hold_t]

    for m in MODELS:
        for a in ARMS:
            col = ARM_COL[a]
            k = int(PASS[(m, a)][i])
            x0 = CELL_X[(m, a)]
            if PASSK[(m, a)][i]:      # pass^R == the full cell (asserted above)
                ax_a.add_patch(plt.Rectangle(
                    (x0 - RECT_PAD, y - 0.35), CELL_W + 2 * RECT_PAD, 0.70,
                    facecolor=tint(col, 0.93), edgecolor=tint(col, 0.52),
                    lw=0.45, zorder=1, joinstyle="round"))
            for j in range(R):
                filled = j < k
                ax_a.plot([x0 + j * PITCH], [y], marker="o", ms=PIP_MS,
                          mfc=col if filled else "none",
                          mec=col if filled else FAIL_EDGE,
                          mew=0.0 if filled else 0.55, zorder=3)
        # one tie mark per ADJACENT pair, each in its own gap
        for (_l, _r), _d in ADJ_DIFF[m]:
            if _d[i] == 0.0:
                mid = 0.5 * (CELL_X[(m, _l)] + CELL_W + CELL_X[(m, _r)])
                ax_a.text(mid, y, "=", fontsize=TIE_FS, color=NEUTRAL_GRAY,
                          ha="center", va="center", zorder=4)

# ONE RULE PER KIND BOUNDARY, and one italic tag above each block. The tag
# sits in the gap the row geometry opened for it, so a block added tomorrow is
# announced by the same code that announces the two that were here first.
for _y in SPLIT_YS:
    ax_a.plot([NUM_X - 0.014, 1.008], [_y, _y], lw=0.5,
              color=NEUTRAL_GRAY, alpha=0.40, zorder=0, solid_capstyle="butt")
# the tag for a block that FOLLOWS a rule goes just under that rule; the first
# block has no rule above it, so it sits the same distance above its own first
# row. Placed at the block's row minus 0.80 for all of them, every tag after
# the first landed exactly on its own rule -- 0.80 and 0.775 are the same line.
KIND_TAGS = []
for _j, (_k, _first, _n_in) in enumerate(KIND_BLOCKS):
    # CENTRED IN ITS OWN GAP, not offset by a constant from the rule: the gap
    # is the only clear air on the row, and centring is the one placement that
    # splits it evenly however the scale moves
    # 0.40 of a row below its rule: the gap has to hold the rule's clearance
    # ABOVE the tag and the first row's clearance BELOW it, and the row label
    # is 6.6 pt against the tag's 6.4, so the halves are not equal. Centring
    # it looked right and measured -0.67 pt.
    _ty = (ROW_Y[_first] - 0.80 if _j == 0 else SPLIT_YS[_j - 1] + 0.40)
    KIND_TAGS.append((_j, ROW_Y[_first], ax_a.text(
        NUM_X - 0.012, _ty, "%s (%d)" % (KIND_LABEL[_k], _n_in), fontsize=6.4,
        color=NEUTRAL_GRAY, ha="left", va="center", style="italic")))

# THE ONE ROW THE SPECIALIZED ARM LOSES, NAMED ON THE PANEL (Vista, addendum
# 5). It is the only outright loss in the matrix and the only notable fact
# without a note, while smaller ones carry one -- and a reader who spots it
# unremarked has to wonder whether the figure noticed. Derived, and derived
# TWICE OVER: the tag fires when exactly one row runs the unbriefed arm's way,
# and its wording then says on WHICH models it does. An offline rescore
# (CH12-R7) turned that row from a loss on both models into a loss on one, and
# a fixed sentence would have kept asserting both; the earlier condition was
# `on BOTH models`, which dropped the tag entirely and left the panel's most
# conspicuous row unremarked again. It sits in the block gap above its row,
# which is the only clear air on that side of the panel, so it is drawn only
# where a gap exists -- and the measured guard below holds it clear of the rule,
# of the row, and of the block tag sharing its line.
LOSS_ROWS = [i for i in range(N_TASKS)
             if any(DIFF[m][i] < 0.0 for m in MODELS)]
LOSS_MODELS = ([m for m in MODELS if DIFF[m][LOSS_ROWS[0]] < 0.0]
               if len(LOSS_ROWS) == 1 else [])
LOSS_TAG = None
if (len(LOSS_ROWS) == 1
        and all(N_GEN_BETTER[m] == len([1 for r in LOSS_ROWS
                                        if DIFF[m][r] < 0.0])
                for m in MODELS)):
    _lr = LOSS_ROWS[0]
    _blk = [j for j, (_k, _f, _n_in) in enumerate(KIND_BLOCKS) if _f == _lr]
    if _blk and _blk[0] > 0:
        # "outscores" NAMES THE MEASURE. The cells are pass counts and the
        # loss is on mean check score: where the two arms tie at a count, only
        # the score separates them. A tag that said "loses" would send a reader
        # looking for it in the pips and not find it.
        # AND THE MODEL IS NAMED WHEN IT IS NOT EVERY MODEL. "the only row the
        # unbriefed arm outscores it" is a claim about the whole row; on one
        # model out of two it is a claim about half of it, and the half is
        # exactly what a reader comparing the two groups needs.
        _lt = "the only row the unbriefed arm outscores it"
        if len(LOSS_MODELS) < len(MODELS):
            _lt += ", on %s" % ", ".join(MODEL_ID[m] for m in LOSS_MODELS)
        LOSS_TAG = ax_a.text(
            1.008, SPLIT_YS[_blk[0] - 1] + 0.40, _lt, fontsize=6.4,
            color=NEUTRAL_GRAY, ha="right", va="center")

# the key: what a cell means, in the words the cache uses
ax_a.text(NUM_X - 0.012, ROW_LAST + 1.07,
          r"Each cell: how many of the %d repeats passed every named check, "
          r"as a count and not an order." % R,
          fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="center")
# TWO KEY LINES, NOT THREE. Both facts still have to be here -- the outline
# means pass^R, and the "=" changed meaning when a column landed between the
# two arms, so it can only mark ADJACENT columns now -- but the float was
# clipping its own caption, and a key earns its height by being short.
ax_a.text(NUM_X - 0.012, ROW_LAST + 1.73,
          r"Outlined cell $=$ pass$^{%d}$. ``$=$'' marks a tie on mean check "
          r"score between neighbouring columns." % R,
          fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="center")
ax_a.text(0.0, -2.44, "(a)", fontsize=8.0, color=INK, ha="left", va="baseline")

# ══ PANELS (b), (c) — latency per task, one panel per model ═════════════════
# MARKER NESTING, and the numbers are derived from the ring they have to leave
# rather than picked. Each mark sits on top of the one before it and carries a
# white edge, so the one underneath survives only as a ring of
#     (r_outer - r_inner) - mew/2
# wide. At the old 0.6 pt size step and 0.5 pt edge that ring was 0.05 pt, which
# is nothing: on the one row where three arms agree to 0.07 s (kimi task 2,
# 6.40 / 6.43 / 6.47) the middle arm vanished completely and the outer one kept
# a crescent. A step of 1.0 pt with a 0.3 pt edge leaves 0.35 pt of every arm
# visible even when all three are exactly coincident, and the assert at the foot
# of this script checks it on all 18 rows rather than on the one I noticed.
# ...and they shrink WITH the row pitch. Marker sizes are absolute while the
# pitch is not, so the two passes of height-trimming left 5.0 pt discs in an
# 8.5 pt row: still correctly nested, but visually dominating the row they sit
# in. Re-derived at a 0.30 pt ring and a 0.28 pt edge, which needs only a
# 0.9 pt diameter step, so the outer mark comes down to 4.4 pt.
MARK_RING_PT = 0.30
MARK_MEW = 0.28
MARK_MS = [4.4, 3.5, 2.6]
MARKS = []       # (axes, x, y, arm, ms, draw index) for the sweep below
POOL_LABELS = []  # (axes, text, strip y, raw values) for the clearance sweep

LAT_LO, LAT_HI = 2.0, 420.0
# the header sits 0.45 of a row above its rule, not 0.35: a tenth task and a
# third block stretch this panel's content by 8 %, every constant here is in
# ROW units, and at the new scale 0.35 put the rule 0.1 pt inside the text
SEP_Y, POOL_HEAD_Y = ROW_LAST + 1.05, ROW_LAST + 1.50
# one pooled strip per drawn arm, each with its label above it
# ⚠ THE POOLED BLOCK IS SET IN ROW UNITS AND THE ROW UNIT SHRANK TWICE -- once
# when the canvas was trimmed 13 % to stop the float clipping its caption, once
# when a tenth task and a third block stretched the content. Neither move
# touched these constants and both moved the gray header into the first arm's
# percentile line: 0.14 pt of overlap when Vista measured it, 1.6 pt after the
# gap widened. The block now starts a full row below the header.
POOL_STEP = 1.30 if N_ARMS_DRAWN == 2 else 1.42
POOL_Y = {a: ROW_LAST + 3.32 + k * POOL_STEP for k, a in enumerate(ARMS)}
POOL_LABEL_Y = {a: POOL_Y[a] - (0.55 if N_ARMS_DRAWN == 2 else 0.74) for a in ARMS}
LAT_BOTTOM = POOL_Y[ARMS[-1]] + 0.85

for ax, m, tag in ((ax_b, "claude", "(b)"), (ax_c, "kimi", "(c)")):
    ax.set_xscale("log")
    ax.set_xlim(LAT_LO, LAT_HI)
    ax.set_ylim(LAT_BOTTOM, -2.65)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color(NEUTRAL_GRAY)
    ax.spines["bottom"].set_alpha(0.5)
    ax.set_xticks([3, 10, 30, 100, 300])
    ax.set_xticklabels(["3", "10", "30", "100", "300"], fontsize=6.8)
    ax.tick_params(axis="x", length=2.0, width=0.5, pad=1.6, colors=NEUTRAL_GRAY)
    ax.grid(False)
    ytr = ax.get_yaxis_transform()

    ax.text(0.0, 1.0, tag, transform=ax.transAxes, fontsize=8.0, color=INK,
            ha="left", va="bottom")
    ax.text(1.0, 1.0, MODEL_ID[m], transform=ax.transAxes, fontsize=7.2,
            color=INK, ha="right", va="bottom")

    # nine task rows, one dumbbell each. On a log axis the connector's LENGTH
    # is the ratio, so the panel carries direction and magnitude at once.
    for i in range(N_TASKS):
        y = ROW_Y[i]
        vals = {a: float(MED_S[(m, a)][i]) for a in ARMS}
        ax.text(-0.055, y, "%d" % (i + 1), transform=ytr, fontsize=6.6,
                color=NEUTRAL_GRAY, ha="right", va="center")
        # the connector spans the arms, so its LENGTH is still the spread and
        # on a log axis that spread is still a ratio
        ax.plot([min(vals.values()), max(vals.values())], [y, y], lw=0.9,
                color=NEUTRAL_GRAY, alpha=0.45, solid_capstyle="round",
                zorder=2)
        # SIZE AND STACKING NOW AGREE, and the hero is the one on top.
        # Task 2's arms agree to a hair on both models (2.53 vs 2.58 s;
        # 6.40 vs 6.47), so the pair is effectively coincident and SOMETHING
        # has to survive being overdrawn. The first version put the larger teal
        # mark UNDERNEATH the smaller coral one: the row then read as a coral
        # dot with a green rim -- as the generic arm alone -- and the size
        # hierarchy contradicted the z-order. Now the marks DESCEND in size
        # from generic outward to specialized and ASCEND in z-order, each upper
        # one carrying a thin white edge, so a coincident pair reads as
        # concentric rings with the specialized arm at the core. That is a
        # result, "the arms are the same here", and the panel's spec requires
        # overlapping arms to be DRAWN as overlapping.
        _stack = [a for a in ("generic", "placebo", "specialized") if a in ARMS]
        for k, a in enumerate(_stack):
            ax.plot([vals[a]], [y], marker="o", ms=MARK_MS[k],
                    mfc=ARM_COL[a], mec="none" if k == 0 else "white",
                    mew=0.0 if k == 0 else MARK_MEW, zorder=4 + k)
            MARKS.append((ax, vals[a], y, a, MARK_MS[k], k))
    for _y in SPLIT_YS:
        ax.plot([LAT_LO, LAT_HI], [_y, _y], lw=0.5, color=NEUTRAL_GRAY,
                alpha=0.40, zorder=0)

    # the pooled block, below a rule of its own
    ax.plot([-0.075, 1.0], [SEP_Y, SEP_Y], transform=ytr, lw=0.5,
            color=NEUTRAL_GRAY, alpha=0.55, clip_on=False, zorder=1)
    ax.text(LAT_LO * 1.03, POOL_HEAD_Y,
            r"pooled, all %d calls: %d task lengths mixed"
            % (N_TASKS * R, N_TASKS),
            fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="center",
            style="italic")
    for a in ARMS:
        col = ARM_COL[a]
        y = POOL_Y[a]
        raw = RAW_S[(m, a)]
        order = np.argsort(raw)
        yy = np.full(len(raw), y, float)
        yy[order] += (np.arange(len(raw)) % 3 - 1) * 0.135
        ax.plot(raw, yy, ls="none", marker="o", ms=1.7, mfc=col, mec="none",
                alpha=0.34, zorder=2)
        ax.plot([P50[(m, a)], P90[(m, a)]], [y, y], lw=1.5, color=col,
                alpha=0.85, solid_capstyle="butt", zorder=4)
        ax.plot([P50[(m, a)]], [y], marker="D", ms=3.4, mfc=col, mec="white",
                mew=0.5, zorder=5)
        ax.plot([P90[(m, a)], P90[(m, a)]], [y - 0.24, y + 0.24], lw=1.0,
                color=shade(col, 0.25), zorder=5)
        # "gene." reads as the noun; "gen." does not. Four characters was a
        # slice, which is how the wrong abbreviation got there.
        _short = {"generic": "unbr.", "placebo": "ctrl.",
                  "specialized": "briefed"}[a]
        ax.text(-0.055, y, _short, transform=ytr, fontsize=6.4,
                color=shade(col, 0.15), ha="right", va="center")
        POOL_LABELS.append((ax, ax.text(
            LAT_LO * 1.03, POOL_LABEL_Y[a],
            r"P50 %.1f s, P90 %.1f s, $n=%d$"
            % (P50[(m, a)], P90[(m, a)], LAT_N[(m, a)]),
            fontsize=6.4, color=shade(col, 0.22), ha="left", va="center"),
            y, raw))

    ax.set_xlabel("wall-clock latency (s, log scale)", fontsize=7.2,
                  color=INK, labelpad=1.5)

# one element note per panel, above the rows, both quoting scalars
# HEAD_Y1/HEAD_Y2: 0.92 of a row apart, because the two lines are 6.4 pt
# text in boxes 5.7 pt tall and the row unit is now ~7.3 pt -- at the old
# 0.60 they overlapped by 1.3 pt, which no guard was looking for until the
# clearance check learned about other labels.
HEAD_Y1, HEAD_Y2 = -2.25, -1.33
ax_b.text(-0.075, HEAD_Y1, r"rows 1--%d: median latency per task," % N_TASKS,
          transform=ax_b.get_yaxis_transform(), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="left", va="center")
ax_b.text(-0.075, HEAD_Y2, " to ".join(DRAW[a] for a in ARMS),
          transform=ax_b.get_yaxis_transform(), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="left", va="center")
ax_c.text(-0.075, HEAD_Y1, r"briefed is the faster median on",
          transform=ax_c.get_yaxis_transform(), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="left", va="center")
ax_c.text(-0.075, HEAD_Y2, r"%d of %d tasks here, %d of %d in (b)"
          % (N_FASTER["kimi"], N_TASKS, N_FASTER["claude"], N_TASKS),
          transform=ax_c.get_yaxis_transform(), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="left", va="center")

# THE GRID GOES LAST, AFTER EVERY TEXT IN THESE PANELS EXISTS. It used to be
# drawn at the end of the per-panel loop, which is before the two header notes
# and the task-6 callout are placed -- so those were struck while the pooled
# block, which the loop had already drawn, came out clean. The call cannot move
# earlier again without failing the assert at the foot of this script.
# the tail, named: one task owns it, which is why the pooled row is a footnote
ROW_MAX = int(np.argmax(RATIO["kimi"]))
ax_c.text(34.0, ROW_Y[ROW_MAX] - 3.95, r"task %d alone:" % (ROW_MAX + 1),
          fontsize=6.4, color=INK, ha="left", va="center", zorder=8)
ax_c.annotate(
    r"%.1f s vs %.1f s (%.1f$\times$)"
    % (MED_S[("kimi", "generic")][ROW_MAX],
       MED_S[("kimi", "specialized")][ROW_MAX], MAX_RATIO["kimi"]),
    xy=(MED_S[("kimi", "generic")][ROW_MAX], ROW_Y[ROW_MAX]),
    xytext=(34.0, ROW_Y[ROW_MAX] - 3.03), fontsize=6.4, color=INK,
    ha="left", va="center", zorder=8,
    arrowprops=dict(arrowstyle="-", lw=0.5, color=NEUTRAL_GRAY,
                    connectionstyle="arc3,rad=-0.30"))

# ══ PANEL (d) — what the artifact costs on the way in (one vendor only) ═════
ax_d.set_xscale("log")
ax_d.set_xlim(700.0, 26000.0)
ax_d.set_ylim(2.55 if N_ARMS_DRAWN == 2 else 3.55, -1.55)
ax_d.set_yticks([])
ax_d.set_xticks([])
ax_d.set_xticks([], minor=True)          # a log axis keeps its MINOR ticks
ax_d.tick_params(which="both", length=0)
for sp in ax_d.spines.values():
    sp.set_visible(False)
ax_d.grid(False)
ax_d.text(0.0, 1.0, "(d)", transform=ax_d.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")
ax_d.plot([min(CC.values()), max(CC.values())], [0, 0], lw=1.0,
          color=NEUTRAL_GRAY, alpha=0.45, solid_capstyle="round", zorder=2)
# THE PLACEBO LABEL GOES BELOW THE LINE, and it has to: the control is
# length-matched, so its context count sits within 20 per cent of the
# specialized arm's and the two labels collide on a log axis by construction.
# Alternating sides is the only placement that keeps both readable AND keeps
# each label centred on its own mark.
CC_LABEL = {}
for _a in ARMS:
    ax_d.plot([CC[_a]], [0], marker="o", ms=4.2, mfc=ARM_COL[_a], mec="white",
              mew=0.5, zorder=4)
    _ly = 0.74 if _a == "placebo" else -0.78
    CC_LABEL[_a] = ax_d.text(CC[_a], _ly, _n(CC[_a]), fontsize=6.6,
                             color=shade(ARM_COL[_a], 0.15), ha="center",
                             va="center")
ax_d.text(725.0, -0.30, "context tokens", fontsize=6.4, color=NEUTRAL_GRAY,
          ha="left", va="center")
ax_d.text(725.0, 0.32, "per call (median)", fontsize=6.4, color=NEUTRAL_GRAY,
          ha="left", va="center")
# The overhead annotation sits under the SPECIALIZED end rather than at the
# midpoint once there are three marks: at the midpoint it lands on the placebo
# dot, and a number centred on the wrong arm is worse than a number placed off
# centre. With two arms the midpoint is empty and it stays there.
# ...and the overhead note moves off the midpoint and LEFT-ALIGNS once the
# placebo label is below the line, because centred it runs into that label's
# left edge. It is still under the span it describes.
if N_ARMS_DRAWN == 2:
    ax_d.text(np.sqrt(CC_GEN * CC_SPEC), 0.80,
              r"$+%s$ tokens of context per call, measured" % _n(CC_OVERHEAD),
              fontsize=6.6, color=INK, ha="center", va="center")
else:
    # SHORTENED, not just moved. The full phrase is 2.1 in wide and the placebo
    # label now sits below the line at the far right, so any centred or
    # left-aligned version of it runs into that label. The axis label already
    # says "context tokens per call (median)", so the note only has to carry the
    # delta; the sentence survives in full in the caption.
    # NAME THE PAIR AND THE UNIT. "+12,058 measured" says neither which two
    # arms it is the difference of nor what is being counted, on a row that now
    # carries three marks.
    # ⚠ AND DO NOT WRITE IT AS AN EQUATION (Vista, addendum 5). Written
    # "specialized - generic = +12,058" it invites the reader to subtract the
    # two endpoint LABELS, 13,967 and 1,910, and get 12,057 -- because the
    # unbriefed median is 1,909.5 and the labels are rounded. The published
    # scalar is 12,057.5 and the cache defines it as "the difference of the two
    # arms' median cache_creation_input_tokens", so the note states that
    # quantity and names its pair instead of asserting an arithmetic identity
    # between two rounded numbers. (Vista read the key as a median of
    # per-call differences; the cache's own definition says otherwise, and the
    # wording follows the cache.)
    # ...and the UNIT is dropped: it is on the row's own label ("context
    # tokens per call (median)"), and repeating it here left the note 3 pt from
    # the control's token count, on the same line, so the two read as one
    # string. Guarded below -- an overlap check would not have said a word,
    # because they do not overlap.
    D_NOTE = ax_d.text(CC_GEN * 1.15, 0.74,
                       # the NUMBER stays in text mode: inside math, LaTeX
                       # reads the comma as punctuation and opens a thin space
                       # after it -- "+12, 058"
                       r"unbriefed to briefed: $+$%s" % _n(CC_OVERHEAD),
                       fontsize=6.6, color=INK, ha="left", va="center")
# THREE ARMS DO NOT FIT ON ONE LINE. At two arms the spend sentence is 3.1 in;
# at three it is 5.4 in on a 5.5 in canvas and takes the whole figure out with
# it via the tight bbox. The break is authored rather than left to chance.
# NO DOLLAR GLYPH, and that is a type-floor fix rather than a style one. LaTeX
# takes "\$" from a symbol font whose design sizes snap the same way the text
# faces do, so in a 6.4 pt run the three dollar signs came out at 5.978 -- the
# only sub-floor ink left in this figure, sitting beside digits set at 6.376.
# Naming the currency in words puts every glyph in the same font at the same
# size, and reads at least as well in a figure.
_spend = r"%s only, in US dollars: %s" % (
    MODEL_ID["claude"], ", ".join(r"%.2f %s" % (USD[a], DRAW[a]) for a in ARMS))
_basis = r"for the same %d calls each (model under test)." % (N_TASKS * R)
_cost_lines = ([_spend + " " + _basis] if N_ARMS_DRAWN == 2
               else [_spend + ",", _basis])
for _k, _line in enumerate(_cost_lines):
    ax_d.text(725.0, (1.62 if N_ARMS_DRAWN == 2 else 1.95) + 0.62 * _k, _line,
              fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="center")
ax_d.text(725.0, 2.24 if N_ARMS_DRAWN == 2 else 3.19,
          r"The other CLI publishes no token count and no cost, so no "
          r"cross-vendor cost comparison exists.",
          fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="center")

# ── (d)'s NOTE CLEARS THE NUMBER ON ITS OWN LINE, MEASURED ─────────────────
# The note and the control's token count share a line by construction: the
# control is length-matched, so its label has to sit below the row.
if N_ARMS_DRAWN > 2:
    f.canvas.draw()
    _rd = f.canvas.get_renderer()
    _gap_d = ((CC_LABEL["placebo"].get_window_extent(_rd).x0
               - D_NOTE.get_window_extent(_rd).x1) * 72.0 / f.dpi)
    assert _gap_d >= 4.0, (
        "(d)'s overhead note is %.2f pt from the control's token count on the "
        "same line; shorten the note (the unit is on the row label)." % _gap_d)

# ── THE GUTTER IS MEASURED, NOT EYEBALLED ───────────────────────────────────
# The longest task id is within a few points of the row number at this width,
# and the pair READ AS ONE WORD in the built page while looking fine in the
# figure-level render. Measuring the real extents is the only check that sees
# it, so it runs on every build and fails the script rather than the reader.
f.canvas.draw()
_r = f.canvas.get_renderer()
_min_gap_pt = min(
    (t.get_window_extent(_r).x0 - n.get_window_extent(_r).x1) * 72.0 / f.dpi
    for n, t in GUTTER)
assert _min_gap_pt >= 4.0, (
    "row number and task label are %.2f pt apart in panel (a); move NUM_X or "
    "drop the task font until this clears 4 pt" % _min_gap_pt)
# ...and the SECOND gutter boundary, which the three-arm layout made tight: the
# holdout strings are the cache's own and may not be abbreviated, so if they
# reach the cell block the CELLS have to move, not the words.
_cells_l_px = ax_a.transData.transform((CELLS_L, 0))[0]
_hold_gap_pt = min((_cells_l_px - t.get_window_extent(_r).x1)
                   for t in HOLD_TEXTS) * 72.0 / f.dpi
assert _hold_gap_pt >= 3.0, (
    "a holdout label reaches within %.2f pt of the pip cells; widen the gutter "
    "by tightening ARM_GAP/GROUP_GAP or PITCH, never by shortening the cache's "
    "own strings" % _hold_gap_pt)

# ── EACH BLOCK TAG SITS IN CLEAR AIR, MEASURED ──────────────────────────────
# The kind tags live INSIDE the gap the row geometry opens at each boundary,
# between the rule above them and the block's first row below. Both neighbours
# move when the task set changes -- a third block and a tenth task took this
# from comfortable to 0.1 pt without a line of code changing -- so the gap is
# measured, in the two directions that can close it.
for _j, _first_y, _tag in KIND_TAGS:
    _tb = _tag.get_window_extent(_r)
    _row_top = min(t.get_window_extent(_r).y1
                   for t in ROW_TEXTS[float(_first_y)])
    assert (_tb.y0 - _row_top) * 72.0 / f.dpi >= 1.0, (
        "the %r tag sits %.2f pt above its block's first row" %
        (_tag.get_text(), (_tb.y0 - _row_top) * 72.0 / f.dpi))
    if _j:
        _rule_y = ax_a.transData.transform((0.0, SPLIT_YS[_j - 1]))[1]
        assert (_rule_y - _tb.y1) * 72.0 / f.dpi >= 0.6, (
            "the %r tag touches the rule above it" % _tag.get_text())

# ...AND THE LOSS TAG SHARES A LINE WITH ONE OF THEM BY CONSTRUCTION, so the
# horizontal gap between the two gets its own measured floor. Two unrelated
# labels a few points apart on one line read as one label, and no overlap check
# will ever say so. The tag's wording is derived from the data and grew by a
# model id when a rescore made the loss one-sided; this is what stops the next
# such growth from closing the gap in silence.
if LOSS_TAG is not None:
    _ltb = LOSS_TAG.get_window_extent(_r)
    # it shares the block tag's line, so it inherits the same rule above it --
    # and it is the one of the two whose length the cache controls.
    _lr_y = ax_a.transData.transform((0.0, SPLIT_YS[-1]))[1]
    assert (_lr_y - _ltb.y1) * 72.0 / f.dpi >= 0.6, (
        "the loss tag touches the rule above it")
    assert _ltb.x1 <= f.get_window_extent(_r).x1, (
        "the loss tag runs off the canvas; it is derived from the cache and "
        "grew by a model id once already")
    for _j, _first_y, _tag in KIND_TAGS:
        _tb = _tag.get_window_extent(_r)
        if _tb.y0 < _ltb.y1 and _ltb.y0 < _tb.y1:      # same line
            _gap_pt = (_ltb.x0 - _tb.x1) * 72.0 / f.dpi
            assert _gap_pt >= 8.0, (
                "the loss tag %r sits %.2f pt from the block tag %r on the "
                "same line; the floor is 8 pt, below which two unrelated "
                "labels read as one" % (LOSS_TAG.get_text(), _gap_pt,
                                        _tag.get_text()))

# ── THE POOLED LABELS CLEAR THEIR OWN STRIPS, MEASURED ──────────────────────
# Compressing the canvas to fit the float shortened every row pitch, and the
# first thing it cost was the gap between each pooled label and the strip of
# raw calls above it -- a pair no existing guard watched. Height that is bought
# back by squeezing has to be checked against every clearance it squeezes.
f.canvas.draw()
_r0 = f.canvas.get_renderer()
for _ax, _t, _sy, _raw in POOL_LABELS:
    _bb = _t.get_window_extent(_r0)
    _strip_hi = _ax.transData.transform((LAT_LO, _sy - 0.135))[1]
    _strip_lo = _ax.transData.transform((LAT_LO, _sy + 0.135))[1]
    _gap = (min(abs(_bb.y0 - max(_strip_lo, _strip_hi)),
                abs(min(_strip_lo, _strip_hi) - _bb.y1)) * 72.0 / f.dpi)
    assert _gap >= 1.3, (
        "a pooled P50/P90 label is %.2f pt from its own strip of calls; the "
        "floor is 1.3 pt. Raise POOL_STEP or the label offset." % _gap)

# ── EVERY ARM VISIBLE ON EVERY ROW, MEASURED ────────────────────────────────
# A row that shows two marks where there are three is exactly the defect the
# panel's spec exists to prevent ("overlapping arms are DRAWN as overlapping"),
# and it appeared on one row out of eighteen -- which is why this is a sweep and
# not a look.
f.canvas.draw()
for _ax in (ax_b, ax_c):
    _rows = {}
    for (_a, _x, _y, _arm, _ms, _k) in MARKS:
        if _a is _ax:
            _rows.setdefault(_y, []).append((_x, _arm, _ms, _k))
    for _y, _ms_list in _rows.items():
        for (_xi, _ai, _msi, _ki) in _ms_list:
            for (_xj, _aj, _msj, _kj) in _ms_list:
                if _kj <= _ki:
                    continue          # only marks drawn LATER can occlude
                _dx = abs(_ax.transData.transform((_xi, _y))[0]
                          - _ax.transData.transform((_xj, _y))[0]) * 72.0 / f.dpi
                _exposed = _dx + _msi / 2.0 - (_msj / 2.0 + MARK_MEW / 2.0)
                assert _exposed >= MARK_RING_PT - 1e-9, (
                    "%s: the %s arm has only %.3f pt of visible ink under the "
                    "%s arm on a row where they differ by %.3f pt; widen "
                    "MARK_MS's step or narrow MARK_MEW"
                    % (_ax.get_label() or "a latency panel", _ai, _exposed,
                       _aj, _dx))

for _ax, _nm in ((ax_b, "panel (b)"), (ax_c, "panel (c)")):
    grid_around(_ax, [3, 10, 30, 100, 300], axis="x")
    assert_grid_clear_of_text(_ax, name=_nm)

save(f, NAME)

# ── CAPTION + ALT TEXT PROPOSALS ────────────────────────────────────────────
# The float's caption is a declared SLOT (Edith's fill rule at the figure site):
# it is replaced, in the change that lands the render, by a caption written FROM
# THE DRAWING and the cache sidecar, naming the exact model identifiers, the run
# date, the harness version, n per task per arm, and the grader kind. NEO OWNS
# THE CAPTION. These are proposals, and they live HERE and in the sidecar rather
# than in a run report, because a proposal an owner cannot open is a proposal
# that gets paraphrased.
# ── PER-MODEL FACTS, DERIVED, because a fold inherits its source's scope ────
# Judge MF9 caught two clauses that reached print through a fold of these
# proposals: "the unbriefed arm's cells are full on four rows and empty on
# five" is true of claude and FALSE of kimi (cold-start-diagnosis is 3/5 there,
# a PART-FILLED row that "4 + 5 = 9" quietly denies), and "one where every arm
# fails" is true of nvmt-cache-contract on claude ONLY -- on kimi the
# specialized arm takes it 4/5. Neo scoped both in print and routed them back
# here, which is the right call: a proposal that keeps the error re-introduces
# it at the next fold. THEY ARE NOW COUNTED FROM THE CACHE rather than written
# down, so a sentence true of one model can no longer be printed of both.
GEN_FULL = {m: int(np.sum(PASS[(m, "generic")] == R)) for m in MODELS}
GEN_PART = {m: int(np.sum((PASS[(m, "generic")] > 0)
                          & (PASS[(m, "generic")] < R))) for m in MODELS}
GEN_EMPTY = {m: int(np.sum(PASS[(m, "generic")] == 0)) for m in MODELS}
ALL_FAIL = {m: [TASKS[i] for i in range(N_TASKS)
                if all(PASS[(m, a)][i] == 0 for a in ARMS)] for m in MODELS}
for m in MODELS:
    assert GEN_FULL[m] + GEN_PART[m] + GEN_EMPTY[m] == N_TASKS, m

_W = {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
      6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven",
      12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen"}


def _counts_phrase(m):
    """"full on four rows and empty on five", with the partial row NAMED when
    there is one -- which is the clause MF9 found asserting its own absence."""
    bits = ["full on %s" % _W[GEN_FULL[m]]]
    if GEN_PART[m]:
        bits.append("part-filled on %s" % _W[GEN_PART[m]])
    bits.append("empty on %s" % _W[GEN_EMPTY[m]])
    return ", ".join(bits[:-1]) + " and " + bits[-1]


_af = [m for m in MODELS if ALL_FAIL[m]]
# WHAT THE SPECIALIZED ARM LOSES, IN WORDS, FROM THE COUNT. Through nine
# tasks this was the fixed phrase "loses no task to the unbriefed arm on
# either model". The tenth task takes it away on both models, and the ruling
# for this chapter is that the weaker honest number is the one printed -- so
# the clause is built from `n_tasks_generic_better` and names the task, which
# is the fact a reader needs in order to go and look at the row.
_GB_TASKS = sorted({TASKS[i] for m in MODELS
                    for i in range(N_TASKS) if DIFF[m][i] < 0.0})
if max(N_GEN_BETTER.values()) == 0:
    _LOSS_CLAUSE = "loses no task to the unbriefed arm on either model"
elif len(_GB_TASKS) == 1 and all(N_GEN_BETTER[m] == 1 for m in MODELS):
    _LOSS_CLAUSE = (r"loses exactly one task to the unbriefed arm, "
                    r"\texttt{%s}, on both models" % _GB_TASKS[0])
else:
    _LOSS_CLAUSE = (r"loses %s to the unbriefed arm (%s)"
                    % (" and ".join("%d task%s on \\texttt{%s}"
                                    % (N_GEN_BETTER[m],
                                       "" if N_GEN_BETTER[m] == 1 else "s",
                                       MODEL_ID[m]) for m in MODELS),
                       ", ".join(r"\texttt{%s}" % t for t in _GB_TASKS)))

_TIE_CLAUSE = ""
if len(_af) == 1:
    _TIE_CLAUSE = (r", and on \texttt{%s} one of those ties is a row where "
                   r"every arm fails" % MODEL_ID[_af[0]])
elif len(_af) > 1:
    _TIE_CLAUSE = (r", and on every model one of those ties is a row where "
                   r"every arm fails")

# THE PROPOSAL IS PARAMETRIC, because the arm count is. It says "two arms" and
# 180 while the control is held back and "three arms" and 270 the moment it is
# drawn, so the caption Neo folds can never describe a different figure from
# the one on the page. That is the exact defect this proposal already caused
# once, on fig:sa-judge, by describing a layout I had since changed.
_ARM_PHRASE = ("the two arms of the A/B" if N_ARMS_DRAWN == 2
               else "the two arms of the A/B and the length-matched control")
# ⚠ "ACCOUNTS FOR NONE OF THE GAIN" WAS A FIXED PHRASE AND IS NOW A DERIVED
# ONE. Through nine tasks the control's share of the specialized gain was at or
# below zero on both models, so "none" was exact. With the tenth it is -0.133
# on one model and +0.045 on the other, and +0.045 is not none. The clause is
# built from the sign of the two shares; the two numbers are printed either
# way, and the cache's own BOTH WAYS verdict is asserted above.
_SHARE_CLAUSE = (
    r"it accounts for none of the briefed arm's gain in pass rate "
    r"(%.3f and %.3f of it)" if max(PLAC_SHARE.values()) <= 0.0 else
    r"it reproduces %.3f and %.3f of the briefed arm's gain in pass rate")
_CONTROL_SENTENCES = "" if N_ARMS_DRAWN == 2 else (
    (r"The middle column in each group is that control: an artifact matched to "
     r"the real one for length but carrying none of its conventions, and it is "
     r"placed between the two arms so that adjacency asks the two questions it "
     r"exists to answer---whether the length alone moves the arm, and whether "
     r"the content does. It moves the unbriefed arm in both directions without "
     r"a consistent sign, on %d tasks of %d with \texttt{%s} and %d with "
     r"\texttt{%s}, and " + _SHARE_CLAUSE + r", while the briefed arm "
     r"stands %.2f and %.2f above the control. ")
    % (PLAC_MOVED["claude"], N_TASKS, MODEL_ID["claude"], PLAC_MOVED["kimi"],
       MODEL_ID["kimi"], PLAC_SHARE["claude"], PLAC_SHARE["kimi"],
       SPEC_MINUS_PLAC["claude"], SPEC_MINUS_PLAC["kimi"]))

# the faster-median count is per model, and it is only "on each model" while
# the two agree -- named separately the moment they do not
_FASTER_CLAUSE = (
    r"on only %d of %d on each model" % (N_FASTER[MODELS[0]], N_TASKS)
    if len({N_FASTER[m] for m in MODELS}) == 1 else
    r"on %s" % " and ".join(r"%d of %d with \texttt{%s}"
                            % (N_FASTER[m], N_TASKS, MODEL_ID[m])
                            for m in MODELS))

CAPTION_PROPOSAL = (
    r"%s tasks, %s, two models, %s repeats each: %d "
    r"live single-turn calls made on %s. (a) The whole matrix, in the task "
    r"order of "
    r"\cref{tab:sa-tasks}, with each task's holdout level beside it. The "
    r"briefed arm %s, and "
    r"separates from it on %d of %d with \texttt{%s} and %d of %d with "
    r"\texttt{%s}; the remaining rows tie%s. %sEvery drawn "
    r"grade is mechanical---checks run offline against the committed "
    r"transcripts, with no model access---and a filled cell counts repeats, "
    r"not order. (b), (c) What the runs cost in time. Per task the briefed "
    r"arm is the faster median %s, so the pooled "
    r"percentiles below the rule are a summary of %d very different answer "
    r"lengths and not an arm effect; the case study on both models and the licence task on the second own the tail. "
    r"(d) What the artifact costs on the way in, for the one vendor that "
    r"meters it. Data: \texttt{book/figures/data/12\_ab.npz}, emitted by "
    r"\texttt{book/code/ch12/12\_ab\_stats.py}. "
    r"Source: \texttt{book/figures/12\_results.py}."
    % (_W[N_TASKS].capitalize(), _ARM_PHRASE, _W[R], N_CALLS_DRAWN, RUN_DATE,
       _LOSS_CLAUSE,
       N_SPEC_BETTER["claude"], N_TASKS, MODEL_ID["claude"],
       N_SPEC_BETTER["kimi"], N_TASKS, MODEL_ID["kimi"], _TIE_CLAUSE,
       _CONTROL_SENTENCES, _FASTER_CLAUSE, N_TASKS)
)
_ALT_CELLS = ("Four cells per row show, for each of two models and each of two "
              "arms, how many of five repeats passed every mechanical check."
              if N_ARMS_DRAWN == 2 else
              "Six cells per row show, for each of two models and each of "
              "three arms, how many of five repeats passed every mechanical "
              "check. The middle arm in each group is a control artifact "
              "matched to the real one for length but carrying none of its "
              "conventions, and its cells track the unbriefed arm's far more "
              "closely than the briefed arm's.")
# ── ALT TEXT: EVERY NUMBER IN WORDS, AND EVERY WORD FROM THE CACHE ──────────
# House style spells numbers out here, which is exactly how a stale count
# survives a re-emission: "nine-row matrix" and "all forty-five calls" read as
# prose, not as data, and nothing checks them. They are generated now.
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven",
         "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
         "eighty", "ninety"]


def _words(n):
    """An integer in English words, for the alt text only."""
    n = int(n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else "-" + _ONES[n % 10])
    if n < 1000:
        return (_ONES[n // 100] + " hundred"
                + ("" if n % 100 == 0 else " " + _words(n % 100)))
    if n < 2000 and n % 100 == 0:      # "nineteen hundred", not "one thousand
        return _words(n // 100) + " hundred"                    # nine hundred"
    return (_words(n // 1000) + " thousand"
            + ("" if n % 1000 == 0 else " " + _words(n % 1000)))


def _about(n, sig=2):
    """`n` rounded to `sig` significant figures, in words -- for a token count
    the alt text introduces with "about"."""
    from math import floor, log10
    q = 10 ** max(0, int(floor(log10(abs(n)))) - sig + 1)
    return _words(int(round(n / q)) * q)


# the alt text needs the kind as a NOUN PHRASE, not as the panel's tag: the
# tag "the book's own failure" reads as "one the book's own failure task" when
# a count is put in front of it
KIND_NOUN = {"in_domain": ("in-domain task", "in-domain tasks"),
             "transfer": ("clean-room transfer task",
                          "clean-room transfer tasks"),
             "book_failure": ("task drawn from the book's own failure",
                              "tasks drawn from the book's own failure")}
assert set(KINDS) <= set(KIND_NOUN), sorted(set(KINDS) - set(KIND_NOUN))
_BLOCK_BITS = ["%s %s" % (_words(n_in), KIND_NOUN[k][0 if n_in == 1 else 1])
               for k, _first, n_in in KIND_BLOCKS]
_BLOCK_PHRASE = (_BLOCK_BITS[0] if len(_BLOCK_BITS) == 1 else
                 ", ".join(_BLOCK_BITS[:-1]) + " and " + _BLOCK_BITS[-1])
_FASTER_ALT = (
    "%s of the %s on each model" % (_words(N_FASTER[MODELS[0]]), _words(N_TASKS))
    if len({N_FASTER[m] for m in MODELS}) == 1 else
    " and ".join("%s of the %s on the %s model"
                 % (_words(N_FASTER[m]), _words(N_TASKS),
                    "first" if j == 0 else "second")
                 for j, m in enumerate(MODELS)))

ALT_TEXT_PROPOSAL = (
    "Four panels. Panel (a) is a %s-row matrix of the task set, each row "
    "labelled with its task identifier and with where its answer sits "
    "relative to the bytes handed to the briefed arm. " % _words(N_TASKS)
    + _ALT_CELLS +
    " The briefed cells are full or nearly full on most rows; the "
    "unbriefed cells are %s for %s and %s for %s. An equals sign "
    "between two adjacent cells marks where those two neighbouring arms tie. "
    "Rules divide the rows into %s"
    % (_counts_phrase(MODELS[0]), MODEL_ID[MODELS[0]],
       _counts_phrase(MODELS[1]), MODEL_ID[MODELS[1]], _BLOCK_PHRASE) +
    ", and the transfer rows separate the arms as sharply as the "
    "in-domain rows do. Panels (b) and (c) put wall-clock latency on a shared "
    "logarithmic axis, one panel per model. %s rows match panel (a)'s "
    "order, each a short bar spanning that task's arm medians; the bars point "
    "both ways, and the briefed arm is faster on %s. Below a rule, the "
    "pooled distribution of all %s calls per "
    "arm is drawn with its published median and ninetieth percentile, and one "
    "task on the second model reaches %s seconds where its briefed "
    "arm takes %s. Panel (d) is a single row on a logarithmic token axis "
    "showing the median context tokens per call, rising from about %s "
    "for the unbriefed arm to about %s for the "
    "briefed one"
    % (_words(N_TASKS).capitalize(), _FASTER_ALT, _words(N_TASKS * R),
       _words(round(MED_S[(MODELS[1], "generic")][ROW_MAX])),
       _words(round(MED_S[(MODELS[1], "specialized")][ROW_MAX])),
       _about(CC["generic"]), _about(CC["specialized"])) +
    ("." if N_ARMS_DRAWN == 2 else
     ", with the length-matched control sitting just below the briefed "
     "arm at about %s, which is what makes it a "
     "length match." % _about(CC["placebo"])) +
    " Only one of the two vendors publishes token counts at all.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "%d live single-turn CLI invocations of two commercial "
                   "coding agents (%s, %s), run %s. Not a simulation and not a "
                   "third-party dataset: every transcript is committed under "
                   "book/code/ch12/runs/."
                   % (N_CALLS_DRAWN, MODEL_ID["claude"], MODEL_ID["kimi"],
                      RUN_DATE),
        "version": "CLI versions %s; specialization artifact sha256 %s "
                   "(book/code/ch12/arms/specialized/AGENTS.md)"
                   % (json.dumps(CLI_VERSIONS), ARM_SHA),
        "license": "MIT (this book's own repository: harness, task set and "
                   "transcripts all ship under it)",
        "cached_array": "book/figures/data/12_ab.npz",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "task_ids, task_holdout_levels, task_kinds, "
                     "<model>__<arm>__pass_count_by_task, ..._n_repeats_by_task, "
                     "..._passk_by_task, <model>__paired_score_diff_by_task, "
                     "<model>__<arm>__wall_s_median_by_task, "
                     "<model>__latency_generic_over_specialized_by_task, "
                     "<model>__<arm>__wall_s_all_calls, "
                     "headline__<model>__<arm>__latency_p50_s/_p90_s/_n, "
                     "headline__<model>__n_tasks_tied/_specialized_better/"
                     "_generic_better/_specialized_faster_median, "
                     "headline__<model>__max_latency_ratio_generic_over_"
                     "specialized, headline__<model>__task_with_max_latency_ratio, "
                     "headline__claude__<arm>__context_tokens_median_cache_"
                     "creation, headline__claude__specialized_context_token_"
                     "overhead_median, headline__claude__<arm>__cost_usd_total_"
                     "model_under_test, headline__kimi__cost_usd",
        "note": "VISUALIZE-ONLY: this script reads the cache and computes "
                "nothing. THREE RULINGS SHAPED THE DRAWING. (i) CH12-R2 bans "
                "any Claude-versus-Kimi dollar comparison, because only one "
                "side has a denominator; panel (d) therefore draws ONE "
                "vendor's tokens and states the other's absence in words "
                "(headline__kimi__cost_usd = UNMEASURABLE) instead of drawing "
                "a comparison with a hole in it. (ii) CH12-R2 requires "
                "latency as P50/P90 with n, never a mean; the pooled blocks "
                "carry exactly that with the raw " + str(N_TASKS * R)
                + " calls behind them. "
                "(iii) THE CACHE'S OWN WARNING, added in the 2026-08-22 "
                "re-emission: a pooled latency percentile is NOT an arm "
                "effect here, because each pooled cell mixes "
                + str(N_TASKS) + " tasks whose "
                "answers differ in length by an order of magnitude and two "
                "tasks own the tail. The obvious figure -- two pooled bars "
                "per model -- would have asserted the effect the cache "
                "denies, so the per-task rows are the panel and the pooled "
                "block sits below a rule with the caveat attached. "
                "PIPS ARE A COUNT, NOT A SEQUENCE: the cache publishes "
                "pass_count_by_task and no per-repeat boolean, and the panel "
                "key says so in those words. pass^R is exactly the full cell "
                "(asserted), so it is marked by outlining rather than by a "
                "second glyph encoding the same fact twice. THE MODEL "
                "IDENTIFIERS ARE EXTRACTED FROM THE CACHE'S OWN span "
                "sentence, not typed here, and the extraction is asserted -- "
                "this book has already shipped one figure whose hardcoded "
                "labels were swapped against the cache it plotted.",
    },
    seed=None,
    params={
        "n_tasks": N_TASKS, "n_repeats": R,
        "n_calls_in_cache_all_arms": N_CALLS, "n_calls_drawn": N_CALLS_DRAWN,
        "run_date": RUN_DATE,
        "model_ids": MODEL_ID,
        "cli_versions": CLI_VERSIONS,
        "arm_context_sha256": ARM_SHA,
        "tasks_in_drawn_order": TASKS,
        "holdout_levels_in_drawn_order": HOLD,
        "task_kinds_in_drawn_order": KINDS,
        "n_tasks_specialized_better": N_SPEC_BETTER,
        "n_tasks_tied": N_TIED,
        "n_tasks_generic_better": N_GEN_BETTER,
        "n_tasks_specialized_faster_median": N_FASTER,
        "max_latency_ratio_generic_over_specialized": MAX_RATIO,
        "task_with_max_latency_ratio": MAX_RATIO_TASK,
        "latency_p50_s": {f"{m}__{a}": P50[(m, a)] for m in MODELS for a in ARMS},
        "latency_p90_s": {f"{m}__{a}": P90[(m, a)] for m in MODELS for a in ARMS},
        "latency_n": {f"{m}__{a}": LAT_N[(m, a)] for m in MODELS for a in ARMS},
        "context_tokens_median_cache_creation": {"generic": CC_GEN,
                                                 "specialized": CC_SPEC},
        "specialized_context_token_overhead_median": CC_OVERHEAD,
        "cost_usd_total_model_under_test_claude": {"generic": USD_GEN,
                                                   "specialized": USD_SPEC},
        "kimi_cost_usd": KIMI_COST,
        "arms_in_cache": ARMS_IN_CACHE,
        "arms_drawn": ARMS,
        "arms_NOT_drawn": ARMS_NOT_DRAWN,
        "arms_not_drawn_pass_rate": {
            a: float(z[f"headline__{m}__{a}__pass_rate"])
            for a in ARMS_NOT_DRAWN for m in MODELS
            if f"headline__{m}__{a}__pass_rate" in z.files},
        "placebo_ready": PLACEBO_READY,
        "placebo_keys_still_missing": _MISSING,
        "display_order_reason": "generic -> placebo -> specialized, which is "
                                "NOT the cache's order. Adjacency is the "
                                "argument: generic|placebo asks whether the "
                                "LENGTH alone moves the arm, placebo|"
                                "specialized asks whether the CONTENT does, "
                                "and the cache publishes a paired diff array "
                                "for exactly those two pairs. Display "
                                "ordering only; no number moves with it.",
        "placebo_n_tasks_moved": PLAC_MOVED,
        "placebo_share_of_specialized_gain_pass_rate": PLAC_SHARE,
        "specialized_minus_placebo_pass_rate_delta": SPEC_MINUS_PLAC,
        "placebo_verdict_quoted": PLAC_VERDICT,
        "arm_colours": {"generic": "coral", "placebo": "slate", 
                        "specialized": "teal"},
        "arm_colour_validation": "coral/slate/teal passes CVD both ways "
                                 "(worst adjacent dE 13.0 deutan, 15.1 "
                                 "normal). Sage was the obvious free hue and "
                                 "FAILS against teal (dE 7.8 normal, 4.7 "
                                 "protan against coral). Slate sits a hair "
                                 "under the chroma floor and 'reads gray', "
                                 "which is the right connotation for a "
                                 "control, and identity is carried by fixed "
                                 "column position and a direct column label "
                                 "as well as by hue.",
        "scope_note": "ALL THREE ARMS ARE DRAWN, and the scope question this "
                      "field used to carry is CLOSED. The cache gained a third "
                      "arm (CH12-R4's length-matched placebo control) after "
                      "the figure was designed; the arm-set assert caught it "
                      "rather than the render silently dropping a third of the "
                      "matrix, and Neo and Maestro both ruled it IN as the "
                      "chapter's central control. It is the middle column of "
                      "each model group so that adjacency asks the two "
                      "questions it exists to answer. The caption is written "
                      "for the three-arm render and its count (%d calls) "
                      "matches `n_calls_drawn`. Nothing here is routed to "
                      "anybody." % N_CALLS_DRAWN,
        "no_seed_reason": "nothing here is sampled. The pooled strips are the "
                          "raw calls with a DETERMINISTIC three-level stagger "
                          "by sorted rank, not a random jitter, so the render "
                          "is reproducible without a seed to disclose.",
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
        "include_width": r"\linewidth (canvas authored at 5.5 in = the include "
                         r"width on this 7x10 page, so the page scale is 1.0 "
                         r"and the smallest type prints at the size authored, "
                         r"6.4 pt). FIT CALL, flagged: the figure site's stub "
                         r"carried 0.94\linewidth.",
    },
)
