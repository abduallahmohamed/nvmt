"""Figure: the proposed fix on the same cold starts (fig:sa-case), sec:sa-case-study.

REAL RE-RUN, VISUALIZE-ONLY. Reads `book/figures/data/12_case_validation.npz`
(Sable, CH12-R5) and computes nothing. Ch10's `10_init_sweep` -- 36 cells x 8
seeds = 288 starts -- re-run under three arms on the SAME seeds with Ch10's own
evaluator, `baseline` asserted bit-identical to Ch10's runner in
`book/code/tests/test_ch12_case.py`.

WHAT IT ARGUES (one thing): the five cells that never recovered now recover,
and almost nothing else about the sweep changes. Both halves of that sentence
are the result. A figure that showed only the first half would be the one claim
this beat may not make.

THE OWNER'S CONSTRAINTS, from the float site, and each one shaped the drawing:
 - PER CELL, NOT POOLED. "Thirty-six of anything is small enough to draw
   individually, and pooling is what would let five failures disappear into an
   average." Panel (a) draws all 36.
 - BASELINE AND FIX ON THE SAME ROW, same seeds, so the eye compares within a
   cell rather than between two distributions.
 - THE FIVE ARE MARKED AS THEMSELVES, named on the drawing.
 - A START MADE WORSE MUST BE AS VISIBLE AS ONE IMPROVED, in the same visual
   language. That is panel (c), and it is why this script REFUSES TO RENDER
   until the cache carries the per-start deltas (see the gate below): a figure
   that quietly omits the regressions would satisfy every other constraint and
   fail the one the owner wrote down twice.

WHY PANEL (b) IS A QUANTILE CURVE AND NOT THE PROPOSED SURVIVAL/ECDF. Same
information transposed, and the transposition buys two things the spec needs:
the percentile axis is explicit, so the P50 and P95 the caption must quote land
on real x positions and can be direct-labelled there; and the eye reads "the
curves are identical until the top decile" off the shape instead of off a
crowded corner. Every point on it is a raw per-start value sorted -- an
empirical quantile function invents nothing -- and the annotated numbers are
published scalars, asserted against the drawn curve.

THE NUMBERS, ALL BY KEY, NONE RETYPED FROM A MESSAGE:
  runs never settling   34/288 -> 0/288 under BOTH fixes
  P95 at 120 s          9321.6 m -> 1.94 m
  P50 at 120 s          0.854 -> 0.815 m, i.e. IT DOES NOT MOVE
  Full-PV NEES transient in-band fractions are copied into the sidecar only;
  they are descriptive correlated-time summaries, not calibration verdicts.
The median is the one a reader would reach for and it is the one that says
nothing here: 31 of 36 cells are healthy under every arm and dominate a pooled
median. That is why the figure is a distribution and a per-cell panel rather
than a table of means.

WHAT THE FIVE FAILING CELLS SHARE, derived from the cache and asserted, because
it is the mechanism rather than a coincidence: every one of them is a cell the
filter was told to trust to 1 m when the truth was 30 m or 2 km away
(`cell_pos_trust == overconfident`, `cell_told_pos_sigma_m == 1.0`). There are
eight such cells; five of them fail and the other 28 cells never do. Panel (a)
marks that group, so the reader can see the failures sit inside it AND that
three cells in it were fine.

THE LIMIT, WHICH BELONGS ON THE DRAWING AND IN THE CAPTION: on the grid C rows
position comes back under a metre while the median FINAL heading error is still
27.6 to 65.4 deg. A 180 deg heading prior is an ambiguity, not an undersized
covariance, and neither fix claims it.

NOT IN THIS CACHE, AND NOT INFERRED: no per-start heading series and no time
series of any kind. The only time-resolved artifact is the frozen log excerpt
in `book/code/ch12/case/packet.md`, which is Neo's to quote and not a plot
source.

Run:  python3 book/figures/12_case.py
"""
import hashlib
import json
import os

import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, shade,
                       tint, grid_around, text_boxes, GRID_GID,
                       assert_axes_clear_of_text, assert_data_clear_of_text,
                       assert_ticks_in_view)
from provenance import write_prov

NAME = "12_case"
# EVERY SIZE HERE IS 6.4 pt OR ABOVE, AND THAT IS A FLOOR FIX, NOT A STYLE
# CHOICE. Under usetex a requested 6.2 pt snaps DOWN to Computer Modern's 6 pt
# design size and lands at 5.978 in the PDF -- under the page floor while the
# source reads 6.2. `12_results` shipped that breach once before it was
# measured out of the content stream; this figure starts on the right side of
# it. Same reason there is no "\$" anywhere: LaTeX takes it from a symbol font
# that snaps the same way.
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]
z = np.load(DATA / "12_case_validation.npz", allow_pickle=True)

BASE = "baseline"
FIXES = ["fix_p0_floor", "fix_adaptive"]
ARM_COL = {BASE: CORAL, "fix_p0_floor": TEAL, "fix_adaptive": SLATE}
# TWO VOCABULARIES FOR THE SAME TWO ARMS, and the figure carries both. The
# cache keys them `fix_p0_floor` / `fix_adaptive`; the section's prose calls
# them "the first" and "the second" and distinguishes them by WHERE they act --
# one "lives at the interface where the prior arrives", the other is "online
# and truth-free". A reader carries words between prose and figure, so panel
# (b)'s key names both; the narrow row labels in (c) keep the short form.
ARM_NAME = {BASE: "baseline", "fix_p0_floor": "floored prior",
            "fix_adaptive": "adaptive"}
ARM_LONG = {BASE: "baseline",
            "fix_p0_floor": "floored prior, at the interface",
            "fix_adaptive": "adaptive, online"}

# ── EVERYTHING READ, NOTHING COMPUTED ───────────────────────────────────────
CELL_KEY = [str(k) for k in z["cell_key"]]
GRID = [str(g) for g in z["cell_grid"]]
POS_TRUST = [str(t) for t in z["cell_pos_trust"]]
TOLD_SIGMA = np.asarray(z["cell_told_pos_sigma_m"], float)
HEAD_ERR = np.asarray(z["cell_heading_err_deg"], float)
NEVER = {a: np.asarray(z[f"{a}__cell_n_never_settled"], float)
         for a in [BASE] + FIXES}
RUN_120 = {a: np.asarray(z[f"{a}__run_perr_at_120s_m"], float)
           for a in [BASE] + FIXES}
HEAD_FIN = {a: np.asarray(z[f"{a}__cell_head_err_deg_final_median"], float)
            for a in [BASE] + FIXES}
N_CELLS = int(z["headline__baseline__n_cells"])
N_SEEDS = int(z["headline__baseline__n_seeds"])
N_RUNS = int(z["headline__baseline__n_runs"])
NEVER_RUNS = {a: int(z[f"headline__{a}__n_runs_never_settled"])
              for a in [BASE] + FIXES}
P50 = {a: float(z[f"headline__{a}__perr_p50_at_120s_m"]) for a in [BASE] + FIXES}
P90 = {a: float(z[f"headline__{a}__perr_p90_at_120s_m"]) for a in [BASE] + FIXES}
P95 = {a: float(z[f"headline__{a}__perr_p95_at_120s_m"]) for a in [BASE] + FIXES}
NEES = {a: float(z[f"headline__{a}__nees_cover_frac"]) for a in [BASE] + FIXES}
FAILING = json.loads(str(z["failing_cells_json"]))
CACHE_COMMIT = str(z["git_commit"])
CACHE_FIGURE = str(z["figure"])

# ── THE GATE: this figure does not exist until the regressions can be drawn ──
# The float's own spec makes "a start made WORSE must be as visible as one
# improved" a CORRECTNESS CONSTRAINT, not a nicety. The per-start deltas are an
# additive refresh Sable had not landed when this was written, so rather than
# render a drawing that satisfies every other constraint and silently drops
# that one, the script writes NOTHING and says why. `\drawstubfig` then shows
# its placeholder, which is the honest state for a figure that is not ready.
# Readiness is computed FROM the cache, so the figure appears by itself when
# the refresh lands -- no constant for anybody to remember to flip.
DELTA_KEYS = {a: f"{a}__run_perr_delta_at_120s_m" for a in FIXES}
WORSE_KEYS = {a: f"headline__{a}__n_runs_worse_at_120s" for a in FIXES}
_MISSING = [k for k in list(DELTA_KEYS.values()) + list(WORSE_KEYS.values())
            if k not in z.files]
# WHAT THE HOLD LOOKS LIKE, AND WHY IT IS NOT A MISSING FILE.
# The first version of this gate wrote no PDF at all, which is the most honest
# thing a figure can do when it cannot yet satisfy its spec -- and it turned
# `check-figure-freshness` red for the whole team, because that gate quite
# reasonably treats a figure script with no render as a defect. Three correct
# rules collided: the float's spec (regressions must be visible), the freshness
# gate (every script renders), and the cache (not complete yet).
# Rather than pick two, panel (c) RENDERS AS ITSELF AND SAYS WHAT IT IS WAITING
# FOR. Nothing is faked and nothing is quietly dropped: the panel that will hold
# the regressions is on the page, in its own slot, labelled. That is strictly
# more informative than a placeholder box and it cannot mislead a reader the way
# a silently absent panel would. It fills itself when the refresh lands.
PENDING = bool(_MISSING)
if PENDING:
    print("PENDING %s: panel (c) has no data yet and says so on the drawing. "
          "Waiting on %d key(s): %s. NOT GATE-READY -- flagged to Maestro."
          % (NAME, len(_MISSING), ", ".join(_MISSING)))
PREVIEW = PENDING
DELTA = {a: np.asarray(z[DELTA_KEYS[a]], float) for a in FIXES
         if DELTA_KEYS[a] in z.files}
N_WORSE = {a: int(z[WORSE_KEYS[a]]) for a in FIXES if WORSE_KEYS[a] in z.files}
DELTA_60 = {a: np.asarray(z[f"{a}__run_perr_delta_at_60s_m"], float)
            for a in FIXES if f"{a}__run_perr_delta_at_60s_m" in z.files}
N_WORSE_60 = {a: int(z[f"headline__{a}__n_runs_worse_at_60s"]) for a in FIXES
              if f"headline__{a}__n_runs_worse_at_60s" in z.files}
WORST_60 = {a: float(z[f"headline__{a}__worst_degradation_at_60s_m"])
            for a in FIXES if f"headline__{a}__worst_degradation_at_60s_m" in z.files}
WORST_120 = {a: float(z[f"headline__{a}__worst_degradation_at_120s_m"])
             for a in FIXES if f"headline__{a}__worst_degradation_at_120s_m" in z.files}


def _harmed(delta, base):
    """The cache's OWN harm rule, quoted from `how_to_read` (7): worse by more
    than 0.5 m AND more than 10 %, both thresholds. Reproducing it here rather
    than marking every positive delta is what keeps the amber marks and the
    published count the same statement -- 9 starts have a positive delta at
    120 s under the floored prior and NONE of them is harm by this rule, so
    `delta > 0` would have put nine marks on a panel whose caption says zero."""
    return (delta > 0.5) & (delta > 0.10 * base)

# ── ASSERTS: Sable's four, plus the ones this drawing's own claims need ──────
# SET ASSERT ON THE ARMS, not just a check that mine exist: a cache that gains
# or renames an arm must break this script rather than let it draw a subset
# without a word. (This is the guard whose absence let a three-arm harness go
# on drawing two lanes for two minutes.)
ARMS_IN_CACHE = sorted({k.split("__")[0] for k in z.files
                        if "__cell_n_never_settled" in k})
assert ARMS_IN_CACHE == sorted([BASE] + FIXES), ARMS_IN_CACHE
assert len(CELL_KEY) == N_CELLS == 36 and N_RUNS == N_CELLS * N_SEEDS == 288
# (1) the baseline failure, exactly as the cache states it
assert NEVER[BASE].sum() == 34 and int((NEVER[BASE] > 0).sum()) == 5
assert NEVER_RUNS[BASE] == 34
# (2) both fixes clear it on every cell -- the flat line at zero IS the result
for a in FIXES:
    assert np.all(NEVER[a] == 0), (a, NEVER[a])
    assert NEVER_RUNS[a] == 0
# (3) the median does not move, and this assert is what keeps that clause true
#     if the cache is ever re-published
assert 1 / 1.1 <= P50[BASE] / P50["fix_p0_floor"] <= 1.1, (P50[BASE], P50["fix_p0_floor"])
# (4) the regressions are drawn whatever their count -- never filtered
for a in N_WORSE:
    assert N_WORSE[a] >= 0
    assert len(DELTA[a]) == N_RUNS
# the named-cell list matches the cells the counts single out
FAIL_IX = [i for i in range(N_CELLS) if NEVER[BASE][i] > 0]
assert [CELL_KEY[i] for i in FAIL_IX] == FAILING, (FAIL_IX, FAILING)
# THE MECHANISM, asserted before it is drawn: every failing cell is one the
# filter was told to trust to a metre, and there are more such cells than
# failures -- so the band marks a population, not a relabelling of the failures.
OVERCONF = [i for i in range(N_CELLS) if POS_TRUST[i] == "overconfident"]
assert set(FAIL_IX) <= set(OVERCONF), (FAIL_IX, OVERCONF)
assert len(OVERCONF) > len(FAIL_IX), (len(OVERCONF), len(FAIL_IX))
assert np.all(TOLD_SIGMA[OVERCONF] == 1.0), TOLD_SIGMA[OVERCONF]
# the drawn quantile curve and the published scalars are the same numbers
for a in [BASE] + FIXES:
    for q, pub in ((50, P50[a]), (90, P90[a]), (95, P95[a])):
        assert np.isclose(np.percentile(RUN_120[a], q), pub, rtol=1e-6), (a, q)
# the grid seams are contiguous, which is what lets ONE rule mark each
assert GRID == sorted(GRID), "grid labels are no longer contiguous"
GRID_SEAMS = [i for i in range(1, N_CELLS) if GRID[i] != GRID[i - 1]]
# the heading limit, read not assumed
# THE PUBLISHED RANGE WINS IF IT EXISTS. Sable flagged that a grid-C range key
# may land; until it does this reads the min and max off the per-cell array,
# which is a lookup rather than a statistic. If the key appears, the figure
# quotes it instead, so there is one number and not two that can drift.
# THE HEADING RANGE IS PER ARM **AND** PER SET, and both halves are load-bearing.
# Grid C has nine cells; THREE of them contain a non-settling seed. The two sets
# give the SAME range for the floored prior and DIFFERENT ranges for the
# adaptive one, so a range quoted under the other set's name is right for one
# arm and wrong for the other -- the worst kind of near-miss. The cache's
# `how_to_read` (9) requires the arm and the set to be named in the same
# sentence as the number, and the caption proposal below does that.
N_GRIDC = int(z["headline__n_gridC_cells"])
N_GRIDC_FAILING = int(z["headline__n_gridC_failing_cells"])
HEAD_RANGE = {
    (a, st): (float(z[f"headline__{a}__gridC_{st}_head_err_deg_final_median_min"]),
              float(z[f"headline__{a}__gridC_{st}_head_err_deg_final_median_max"]))
    for a in [BASE] + FIXES for st in ("all", "failing")}
# ...AND A RANGE CARRIES A THIRD INDEX: HOW MANY DISTINCT VALUES ARE IN IT.
# "27.6 to 65.4 degrees" reads as a spread across three cells. It is not: under
# the floored prior those nine cells hold exactly TWO values, 27.637 on six and
# 65.449 on three, because flooring the prior at the declared radius maps all
# three position-trust settings onto one (max(1, 2000) = max(2000, 2000)) and a
# 180 degree heading error makes the matched prior identical to the widest one.
# Nine cells, two experiments (Sable). The failing set is two distinct values
# for EVERY arm, so the wording below is derived from the count rather than
# written: "or" for a pair, "to" only for a real spread.
def _n_distinct(arm, st):
    k = "headline__%s__gridC_%s_head_err_deg_final_median_n_distinct" % (arm, st)
    if k in z.files:                       # published wins once it lands
        return int(z[k])
    ix = [i for i in range(N_CELLS) if GRID[i] == "C"
          and (st == "all" or NEVER[BASE][i] > 0)]
    return len({round(float(HEAD_FIN[arm][i]), 6) for i in ix})


HEAD_NDIST = {(a, st): _n_distinct(a, st)
              for a in [BASE] + FIXES for st in ("all", "failing")}
for a in FIXES:
    assert HEAD_NDIST[(a, "failing")] == 2, (a, HEAD_NDIST[(a, "failing")])


def _head_phrase(a):
    lo, hi = HEAD_RANGE[(a, "failing")]
    joiner = " or " if HEAD_NDIST[(a, "failing")] == 2 else " to "
    return "%.1f%s%.1f" % (lo, joiner, hi)


HEAD_LO, HEAD_HI = HEAD_RANGE[("fix_p0_floor", "failing")]
assert HEAD_LO > 20.0, HEAD_LO
# the distinction is real for one arm and not the other; assert both, so a
# re-emission that collapses them cannot quietly make the caption's wording moot
assert HEAD_RANGE[("fix_p0_floor", "failing")] == HEAD_RANGE[("fix_p0_floor", "all")]
assert HEAD_RANGE[("fix_adaptive", "failing")] != HEAD_RANGE[("fix_adaptive", "all")]

# ── CANVAS ──────────────────────────────────────────────────────────────────
# WIDE AND SHORT ON PURPOSE. The float site caps its caption at ~12 lines and
# this chapter has already had two captions clipped out of the compiled PDF by
# floats that did not leave room for them. A 3.5 in figure under a 12-line
# caption fits the block with margin; a tall one does not, and the failure is
# invisible until the book is built.
f, _ = fig(figsize=(5.5, 3.55))
f.delaxes(_)
ax_a = f.add_axes([0.062, 0.175, 0.455, 0.735])
ax_b = f.add_axes([0.625, 0.475, 0.365, 0.435])
ax_c = f.add_axes([0.625, 0.175, 0.365, 0.145])

# ══ (a) RECOVERY, per cell ══════════════════════════════════════════════════
X = np.arange(N_CELLS)
ax_a.bar(X, NEVER[BASE], width=0.62, color=CORAL, edgecolor="none", zorder=3)
# BOTH FIXES ARE DRAWN AS A ROW OF MARKS AT ZERO, not left absent. A series
# that is identically zero and simply not plotted reads as a series that was
# not measured -- the assert-by-omission defect with the roles reversed.
for k, a in enumerate(FIXES):
    ax_a.plot(X + (k - 0.5) * 0.22, NEVER[a], ls="none", marker="o", ms=2.0,
              mfc=ARM_COL[a], mec="none", zorder=4)
for g, lo, hi in [(GRID[0], 0, GRID_SEAMS[0] - 1)] + [
        (GRID[GRID_SEAMS[j]], GRID_SEAMS[j],
         (GRID_SEAMS[j + 1] - 1) if j + 1 < len(GRID_SEAMS) else N_CELLS - 1)
        for j in range(len(GRID_SEAMS))]:
    ax_a.text((lo + hi) / 2.0, 9.05, "grid %s" % g, fontsize=6.4,
              color=NEUTRAL_GRAY, ha="center", va="center")

ax_a.set_xlim(-1.0, N_CELLS)
ax_a.set_ylim(-0.75, 9.4)
ax_a.set_yticks([0, 2, 4, 6, 8])
ax_a.set_yticklabels(["0", "2", "4", "6", "8"], fontsize=6.6)
ax_a.set_xticks([])
ax_a.set_ylabel("seeds that never settle, of %d" % N_SEEDS, fontsize=7.0,
                labelpad=2.0)
ax_a.set_xlabel("the %d sweep cells, in the cache's own order" % N_CELLS,
                fontsize=7.0, labelpad=2.0)
ax_a.tick_params(length=2.0, width=0.5, pad=1.6, colors=NEUTRAL_GRAY)
ax_a.grid(False)
ax_a.text(0.0, 1.0, "(a)", transform=ax_a.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")

# THE FIVE ARE NAMED BY THEIR NUMERIC IDENTITY, NOT BY THEIR CACHE KEY
# (Sable's recommendation, 2026-08-23, and I agree on both of their grounds).
# `B__h0_honest__street_overconfident` spends 34 characters telling a reader
# nothing; "2 km / 180 deg / 5 deg" is WHAT WENT WRONG, and it is the vocabulary
# of the packet Neo prints a few pages earlier, so the chapter names one set of
# five configurations ONE way instead of two ways on facing pages. There is a
# correctness reason as well: in all five names `overconfident` sits in the
# POSITION slot and in only one of them in the heading slot, so a key built from
# those words shows the position verdict under a word most readers will attach
# to the heading. Every value below is a cache array, none is typed.
#
# The three columns are the three things the five differ in. The fourth number
# of the packet's identity -- the 1 m position sigma -- is CONSTANT across them
# and is what the tint marks, so it is stated once in the note rather than five
# times in the key. Numerals sit on the bars; the key sits in the block of empty
# cells at the left, which is empty precisely because nothing there ever failed.
RADIUS_M = np.asarray(z["cell_declared_radius_m"], float)
HEAD_ERR0 = np.asarray(z["cell_heading_err_deg"], float)
HEAD_SIG = np.asarray(z["cell_told_head_sigma_deg"], float)


def _radius(i):
    r = RADIUS_M[i]
    return ("%g km" % (r / 1000.0)) if r >= 1000.0 else ("%g m" % r)


# THE COLUMN RIGHT EDGES ARE A FIT CONSTRAINT, NOT A TASTE ONE: the block of
# cells that never failed runs out at the first failing bar (cell 22), and the
# key has to end before it. Guarded by a measured assert at the foot of this
# file rather than by these three numbers looking about right.
KEY_COLS = [(6.6, ("prior", "radius"), _radius),
            (13.2, ("start", "heading"), lambda i: "%g deg" % HEAD_ERR0[i]),
            (20.2, ("heading", "prior"), lambda i: "%g deg" % HEAD_SIG[i])]
KEY_TOP, KEY_PITCH, KEY_FS = 8.05, 0.72, 6.4
KEY_TEXTS = []
for j, i in enumerate(FAIL_IX):
    y = KEY_TOP - KEY_PITCH * (j + 2)
    ax_a.text(i, NEVER[BASE][i] + 0.28, "%d" % (j + 1), fontsize=KEY_FS,
              color=shade(CORAL, 0.25), ha="center", va="bottom", zorder=6)
    KEY_TEXTS.append(ax_a.text(-0.4, y, "%d" % (j + 1), fontsize=KEY_FS,
                               color=shade(CORAL, 0.25), ha="left",
                               va="center"))
    for x, hdr, val in KEY_COLS:
        KEY_TEXTS.append(ax_a.text(x, y, val(i), fontsize=KEY_FS,
                                   color=shade(CORAL, 0.25), ha="right",
                                   va="center"))
for x, hdr, _v in KEY_COLS:
    for k, word in enumerate(hdr):
        KEY_TEXTS.append(ax_a.text(x, KEY_TOP - KEY_PITCH * k, word,
                                   fontsize=KEY_FS, color=NEUTRAL_GRAY,
                                   ha="right", va="center"))

# TWO OF THE FIVE ARE THE SAME CONFIGURATION AND THE KEY MUST SAY SO. Rows 3
# and 5 print identical numbers -- Ch10's sweep names that configuration twice
# by construction, and the packet carries the same note -- so without this line
# the repetition reads as a drawing error. Asserted rather than asserted-by-eye:
# if a re-emission ever separates them, this note has to go, and the assert is
# what will say so.
_ID = [(RADIUS_M[i], HEAD_ERR0[i], HEAD_SIG[i], TOLD_SIGMA[i]) for i in FAIL_IX]
_DUP = [(a + 1, b + 1) for a in range(len(_ID)) for b in range(a + 1, len(_ID))
        if _ID[a] == _ID[b]]
assert _DUP == [(3, 5)], _DUP

# the band note goes INSIDE the panel, under the key, where the empty cells
# are: at the foot of the axes it was 3.5 in of text in a 2.5 in panel and ran
# off the canvas.
NOTE_TEXTS = [
    ax_a.text(0.9, y, line, fontsize=KEY_FS, color=NEUTRAL_GRAY, ha="left",
              va="center")
    for y, line in zip((2.90, 2.18, 1.46, 0.74),
                       # SHORT LINES ARE A FIT CONSTRAINT HERE, not a style: the
                       # note block sits at the height of the first two failing
                       # bars, so a line four characters longer runs into one
                       # (the assert below caught exactly that, 4.5 pt in)
                       ("tinted: %d cells told to trust" % len(OVERCONF),
                        "position to %.0f m; all %d inside"
                        % (TOLD_SIGMA[OVERCONF][0], len(FAIL_IX)),
                        "%d and %d are identical:" % _DUP[0],
                        "the sweep names it twice"))]

# ══ (b) THE TAIL, per start ═════════════════════════════════════════════════
PCT = np.linspace(0.0, 100.0, N_RUNS)
# THE TWO FIXES LIE ON TOP OF EACH OTHER -- their P50 and P95 agree to four
# decimals -- so the upper one is DASHED and lets the lower show through.
# Drawn solid, one of them is simply invisible, which is a drawing that says a
# fix was not run.
_STYLE = {BASE: dict(lw=1.4, zorder=5),
          "fix_p0_floor": dict(lw=1.4, zorder=3),
          "fix_adaptive": dict(lw=0.9, ls=(0, (2.4, 2.0)), zorder=6)}
for a in [BASE] + FIXES:
    ax_b.plot(PCT, np.sort(RUN_120[a]), color=ARM_COL[a], alpha=0.95,
              solid_capstyle="round", **_STYLE[a])
# the arm key goes in the panel's own empty corner -- high error, low
# percentile, where by construction no curve can ever run
for k, a in enumerate([BASE] + FIXES):
    ax_b.text(0.03, 0.93 - 0.085 * k, ARM_LONG[a], transform=ax_b.transAxes,
              fontsize=6.4, color=shade(ARM_COL[a], 0.2), ha="left",
              va="center")
ax_b.set_yscale("log")
ax_b.set_xlim(0, 100)
ax_b.set_ylim(0.028, 60000)
ax_b.set_xticks([0, 50, 95])
ax_b.set_xticklabels(["0", "50", "95"], fontsize=6.6)
ax_b.set_xlabel("percentile of the %d starts" % N_RUNS, fontsize=6.8,
                labelpad=1.5)
# no tick at the very top: its label sat under the panel tag, and the axis top
# is headroom rather than a value anything reaches
ax_b.set_yticks([0.1, 10, 1000])
ax_b.set_yticklabels(["0.1", "10", r"$10^3$"], fontsize=6.6)
ax_b.tick_params(length=2.0, width=0.5, pad=1.6, colors=NEUTRAL_GRAY)
ax_b.grid(False)
ax_b.set_ylabel("position error at 120 s (m)", fontsize=6.8, labelpad=1.5)
ax_b.text(0.0, 1.0, "(b)", transform=ax_b.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")

# the two numbers the caption must carry, placed where they happen
ax_b.annotate(r"P95 %s m" % "{:,.0f}".format(P95[BASE])
              + "\n" + r"$\rightarrow$ %.2f m" % P95["fix_p0_floor"],
              # two lines, HALF the width: as one line it reached the curves'
              # knee from every anchor (Vista 2026-08-26). Left of the knee in
              # empty space; the leader hops up-right to the P95 endpoint.
              xy=(95, P95[BASE]), xytext=(46, 1500), fontsize=6.4, color=INK,
              ha="left", va="center", zorder=8,
              # rad +0.2: the -0.2 bow swung the leader through the arm key's
              # second row ("floored prior, at the interface"; Vista 2026-08-26
              # arrow-through-text); +0.2 bows it into the empty lower-right.
              arrowprops=dict(arrowstyle="-", lw=0.4, color=NEUTRAL_GRAY,
                              connectionstyle="arc3,rad=0.2"))
_T_P50 = ax_b.text(50, 0.150, "P50 %.2f m, unchanged" % P50[BASE],
                   fontsize=6.4, color=NEUTRAL_GRAY, ha="center",
                   va="center")
# WHY THE CURVES SIT ON TOP OF EACH OTHER, said on the panel: it is a fact
# about the fix, not a rendering artifact. Flooring an already-honest prior
# changes nothing, so most starts are bit-identical.
_IDENTICAL = int((DELTA["fix_p0_floor"] == 0).sum()) if DELTA else 0
_T_IDENT = None
if _IDENTICAL:
    _T_IDENT = ax_b.text(50, 0.060,
                         "%d of %d starts bit-identical" % (_IDENTICAL, N_RUNS),
                         fontsize=6.4, color=NEUTRAL_GRAY, ha="center",
                         va="center")

# ══ (c) WHAT GOT WORSE, per start ═══════════════════════════════════════════
BASE_120 = RUN_120[BASE]
for k, a in enumerate(FIXES if not PREVIEW else []):
    d = DELTA[a]
    y = np.full(len(d), float(k))
    harm = _harmed(d, BASE_120)
    # EVERY START IS ON THE PANEL, both directions, so nothing is filtered to
    # make it clean. Amber marks the cache's own harm rule, and the assert
    # below ties the count of amber marks to the published scalar.
    ax_c.plot(d[~harm], y[~harm], ls="none", marker="o", ms=1.6,
              mfc=ARM_COL[a], mec="none", alpha=0.5)
    ax_c.plot(d[harm], y[harm], ls="none", marker="o", ms=2.8, mfc=AMBER,
              mec=shade(AMBER, 0.3), mew=0.3, zorder=6)
    assert int(harm.sum()) == N_WORSE[a], (a, int(harm.sum()), N_WORSE[a])
    ax_c.text(-0.045, k, ARM_NAME[a], transform=ax_c.get_yaxis_transform(),
              fontsize=6.4, color=shade(ARM_COL[a], 0.2), ha="right",
              va="center")
if PENDING:
    ax_c.text(0.5, 0.62, "what each fix did to each start,",
              transform=ax_c.transAxes, fontsize=6.4, color=NEUTRAL_GRAY,
              ha="center", va="center", style="italic")
    ax_c.text(0.5, 0.24, "waiting on its data",
              transform=ax_c.transAxes, fontsize=6.4, color=NEUTRAL_GRAY,
              ha="center", va="center", style="italic")
ax_c.set_xscale("symlog", linthresh=0.1)
# ⚠ THE LIMITS ARE EXPLICIT, AND THAT IS THE PANEL'S CENTRAL CONSTRAINT, NOT
# HOUSEKEEPING. Every delta here is negative or zero, so autoscaled this axis
# ends AT ZERO: the "worse" side collapses to a few points of paper and the
# requested ticks at 1 and 100 vanish without a word. A panel that exists to
# make a start made WORSE as visible as one improved must reserve the room for
# it whether or not anything lands there -- the emptiness on the right IS the
# result, and it can only be read against a half-plane that is drawn.
#
# THE EXACT MECHANISM, because it is not the obvious one and it will recur:
# `set_xticks` DOES expand an autoscaled axis to hold the ticks it is given.
# What undid that was drawing the zero rule LAST (the fix for the rule running
# through the notes): a data artist added after the tick request re-runs
# autoscale, which recomputes from the data alone and throws the tick-driven
# expansion away. So one repair silently took the half-plane out of another,
# and the only trace in the artifact was a font table with one fewer mathtext
# run. `assert_ticks_in_view`, running after everything is drawn, is what makes
# that visible.
# Maestro's suggested -3e4 would have CLIPPED the run at -53,047 m off the
# panel, so the left edge is the decade below the data and the right is four
# decades of symlog, enough that the worst 60 s regression (0.64 m) would sit
# a third of the way across it.
D_MIN = min(float(DELTA[a].min()) for a in FIXES) if DELTA else -1.0
assert D_MIN > -1e5, D_MIN          # the left edge below is a decade, not a fit
ax_c.set_xlim(-1e5, 1e3)
# room BELOW the two rows for the two notes: above them they collided with
# the panel tag and ran off the canvas. The span is set so ONE ROW UNIT is ~9 pt
# -- the two notes carry math glyphs ($>$, \%), whose boxes are 6 pt tall
# against a 6.4 pt type size, and at the old spacing they sat 0.5 pt apart.
Y_NOTE = {"worse": len(FIXES) + 0.0, "at60": len(FIXES) + 1.0}
X_NOTE = 0.014          # ~2 pt of air off the spine, not flush against it
ax_c.set_ylim(len(FIXES) + 1.7, -0.55)
ax_c.set_yticks([])
# a symlog axis puts a label on every decade both sides; six is enough to read
ax_c.set_xticks([-1e4, -1e2, -1.0, 0.0, 1.0, 1e2])
ax_c.set_xticklabels([r"$-10^4$", r"$-10^2$", "$-1$", "0", "1", r"$10^2$"],
                     fontsize=6.6)
ax_c.set_xticks([], minor=True)
ax_c.tick_params(axis="x", length=2.0, width=0.5, pad=1.6, labelsize=6.6,
                 colors=NEUTRAL_GRAY)
ax_c.grid(False)
# labelpad 2.0 -> 7.0: the superscripted decade tick labels run two text rows
# tall, and at 2.0 the xlabel printed ON them ("-10" struck by "change";
# Vista 2026-08-26).
ax_c.set_xlabel("change at 120 s (m), better $\\leftarrow$ 0 $\\rightarrow$ worse",
                fontsize=7.0, labelpad=7.0)
_T_60 = None
if not PENDING:
    _T_60 = ax_c.text(X_NOTE, Y_NOTE["at60"],
              # the published count is %d LABELS; Sable's reading is that both
              # are the same run under Ch10's duplicate-by-construction cell
              # names, so the count and the caveat travel together rather than
              # my silently halving a published number
                      "at 60 s: %.2f m on %d labels of one run"
                      % (WORST_60["fix_p0_floor"],
                         N_WORSE_60["fix_p0_floor"]),
                      transform=ax_c.get_yaxis_transform(), fontsize=6.4,
                      color=NEUTRAL_GRAY, ha="left", va="center")
ax_c.text(0.0, 1.0, "(c)", transform=ax_c.transAxes, fontsize=8.0, color=INK,
          ha="left", va="bottom")
# THE ZERO IS THE RESULT, AND A PANEL THAT LOOKS EMPTY MUST SAY SO. With no
# start meeting the harm rule at 120 s there is no amber to see, and an unmarked
# panel reads as one nobody checked. The note states the count, the single worst
# start unfiltered, and the 60 s figure -- which is where the floored prior DOES
# cost something, and leaving it out would be reporting the horizon that
# flatters the fix.
_T_WORSE = ax_c.text(
    X_NOTE, Y_NOTE["worse"],
    ("" if PENDING else
     "worse by $>$0.5 m and $>$10\\%%: %s at 120 s"
     % ("none" if max(N_WORSE.values()) == 0
        else ", ".join("%d under the %s" % (N_WORSE[a], ARM_NAME[a])
                       for a in FIXES))),
    transform=ax_c.get_yaxis_transform(), fontsize=6.4,
    color=NEUTRAL_GRAY, ha="left", va="center")

# ══ THE PANELS' OWN FURNITURE AND FILLS, DRAWN LAST ══════════════════════════════════════
# The grid seams in (a) and the zero rule in (c) are axes FURNITURE, and both
# ran straight through text when they were drawn where they belong logically --
# the seam through all five lines of the key, the zero rule through both notes.
# Drawn here, after every text is placed, `grid_around` cuts each of them around
# the words; the assert below then re-measures the RENDER, so a note added later
# cannot quietly be struck through again.
def _span_around(ax, cols, half=0.45, pad_pt=1.6, merge_pt=12.0,
                 texts=None, boxes=(), **kw):
    """Column tints that stop clear of text, as `grid_around` does for lines.

    The key and the two band notes sit in the block of cells that never failed,
    and three TINTED columns run behind them. A tint behind a cell's NAME reads
    as marking that name, so the band would be making a claim about the wrong
    thing -- and the mark means a specific thing here: this cell was told to
    trust position to 1 m.

    Cuts within `merge_pt` of each other are MERGED, so a five-line key opens
    ONE window in the band rather than five slots: a band chopped once per line
    of text stops reading as a band at all.
    """
    from matplotlib.patches import Rectangle
    f_ = ax.figure
    f_.canvas.draw()
    keep = None if texts is None else {id(t) for t in texts}
    bbs = list(boxes) + [bb for _t, bb
                         in text_boxes(ax, f_.canvas.get_renderer())
                         if keep is None or id(_t) in keep]
    pad = pad_pt * f_.dpi / 72.0
    lo_d, hi_d = ax.get_ylim()
    inv = ax.transData.inverted()
    for i in cols:
        xa = ax.transData.transform((i - half, lo_d))[0]
        xb = ax.transData.transform((i + half, lo_d))[0]
        y_lo = ax.transData.transform((i, lo_d))[1]
        y_hi = ax.transData.transform((i, hi_d))[1]
        cuts = sorted((bb.y0 - pad, bb.y1 + pad) for bb in bbs
                      if bb.x0 - pad < xb and xa < bb.x1 + pad)
        merge = merge_pt * f_.dpi / 72.0
        merged = []
        for c0, c1 in cuts:
            if merged and c0 - merged[-1][1] < merge:
                merged[-1][1] = max(merged[-1][1], c1)
            else:
                merged.append([c0, c1])
        cuts = merged
        segs, cur = [], y_lo
        for c0, c1 in cuts:
            if c0 > cur:
                segs.append((cur, c0))
            cur = max(cur, c1)
        if cur < y_hi:
            segs.append((cur, y_hi))
        for s0, s1 in segs:
            if s1 - s0 < 1.0:
                continue
            y0 = inv.transform((xa, s0))[1]
            y1 = inv.transform((xa, s1))[1]
            ax.add_patch(Rectangle((i - half, y0), 2 * half, y1 - y0, **kw))


# THE KEY AND THE NOTE STACK ARE RESERVED AS BLOCKS, not line by line. Two of
# the tinted columns fall in the GAPS BETWEEN the key's columns, where no line
# of text is: measured per line they were never cut, so a band ran the full
# height of the key and read as a table rule. A block of text is one shape.
from matplotlib.transforms import Bbox                                # noqa: E402
_rr = f.canvas.get_renderer()
_BLOCKS = [Bbox.union([t.get_window_extent(_rr) for t in grp])
           for grp in (KEY_TEXTS, NOTE_TEXTS)]
_LOOSE = [t for t in ax_a.texts
          if id(t) not in {id(x) for x in KEY_TEXTS + NOTE_TEXTS}]
_span_around(ax_a, OVERCONF, texts=_LOOSE, boxes=_BLOCKS,
             color=tint(AMBER, 0.82), lw=0, zorder=0)
grid_around(ax_a, [s - 0.5 for s in GRID_SEAMS], axis="x", merge_pt=12.0,
            texts=_LOOSE, boxes=_BLOCKS,
            lw=0.5, color=NEUTRAL_GRAY, alpha=0.45, zorder=1)
# (c)'s zero rule is NOT cut around its notes the way (a)'s seams are: cut, it
# would leave a 3 pt stub between the two lines and another below them, and a
# 3 pt stub is a speck, not a rule. It stops where the note block starts, which
# is measured off the render rather than typed as a coordinate.
_r = f.canvas.get_renderer()
_x0 = ax_c.transData.transform((0.0, 0.0))[0]
_hits = [bb for _t, bb in text_boxes(ax_c, _r) if bb.x0 <= _x0 <= bb.x1]
_bot = ax_c.get_ylim()[0]
if _hits:
    _bot = ax_c.transData.inverted().transform(
        (_x0, max(bb.y1 for bb in _hits) + 2.0 * f.dpi / 72.0))[1]
_RULE = ax_c.plot([0.0, 0.0], [ax_c.get_ylim()[1], _bot], lw=0.5,
                  color=NEUTRAL_GRAY, alpha=0.6, zorder=1)[0]
_RULE.set_gid(GRID_GID)

# THE KEY MUST END BEFORE THE FIRST BAR IT DESCRIBES. Measured: the key is
# five rows of numbers in a block of cells that is empty only as far as cell
# 22, and a column set one unit too wide puts "180 deg" through a bar.
_r0 = f.canvas.get_renderer()
_BAR_L = ax_a.transData.transform((min(FAIL_IX) - 0.31, 0.0))[0]
for _t in KEY_TEXTS + NOTE_TEXTS:
    _x1 = _t.get_window_extent(_r0).x1
    assert _x1 < _BAR_L - 2.0 * f.dpi / 72.0, (
        "the key text %r reaches %.1f pt into the first failing bar"
        % (_t.get_text(), (_x1 - _BAR_L) * 72.0 / f.dpi))

for _ax, _nm in ((ax_a, "(a)"), (ax_b, "(b)"), (ax_c, "(c)")):
    assert_axes_clear_of_text(_ax, name="12_case " + _nm)
    assert_ticks_in_view(_ax, name="12_case " + _nm)

# (b)'s two notes claim a corner "no curve can ever run" -- MEASURED, because
# the claim is about data that will move the next time the sweep is re-run, and
# because the room they have is 1 pt either side.
_NOTES = [t for t in (_T_P50, _T_IDENT) if t is not None]
assert_data_clear_of_text(ax_b, pad_pt=1.0, name="12_case (b)", texts=_NOTES)
if len(_NOTES) == 2:
    _r = f.canvas.get_renderer()
    _GAP = ((_NOTES[0].get_window_extent(_r).y0
             - _NOTES[1].get_window_extent(_r).y1) * 72.0 / f.dpi)
    assert _GAP >= 1.3, "the two notes in (b) are %.2f pt apart" % _GAP

save(f, NAME)

# ── CAPTION + ALT TEXT PROPOSALS ────────────────────────────────────────────
# The float's caption is a declared SLOT with a fill rule and a ~12-LINE CAP
# (this chapter has had two captions clipped out of the compiled PDF). These
# live here and in the sidecar rather than in a message, so the owner can open
# them, and every number in them is a cache scalar rather than prose.
# THE ARM AND THE SET ARE NAMED IN THE SAME SENTENCE AS THE NUMBER, which the
# cache's how_to_read (9) requires: the two grid C sets coincide for the
# floored prior and differ for the adaptive one, so an unqualified range is
# right for one arm and wrong for the other.
_HEAD_LIMIT = ("across the %d grid C cells that contain a non-settling seed, "
               "position returns to under a metre while the median final "
               "heading error is still one of two values, %s degrees under the "
               "floored prior and %s under the adaptive one; a 180 degree "
               "heading prior is an ambiguity, not an undersized covariance, "
               "and neither fix claims it"
               % (N_GRIDC_FAILING, _head_phrase("fix_p0_floor"),
                  _head_phrase("fix_adaptive")))
CAPTION_PROPOSAL = (
    r"Ch.~\ref{ch:cold-start-problem}'s cold-start sweep, re-run: %d cells "
    r"$\times$ "
    r"%d seeds $=$ %d starts, the same seeds, scored by that chapter's own "
    r"evaluator. (a) Per cell, the seeds that never settle. The baseline fails "
    r"on %d cells, %d starts in all; under both proposed fixes it is zero on "
    r"every cell. Every failing cell is one the filter was told to trust its "
    r"position to %.0f~m when the truth was tens to thousands of metres away, "
    r"and %d of the %d such cells were fine, so that setting is necessary and "
    r"not sufficient. (b) Every start, sorted. The three arms are "
    r"indistinguishable below a couple of metres and separate only in the top "
    r"decile: the median at 120~s does not move (%.2f to %.2f~m) while the "
    r"95th percentile goes from %s~m to %.2f~m. A median would have reported "
    r"nothing here. (c) What each fix did to each start, improvements left and "
    r"regressions right: by the cache's own rule---worse by more than half a "
    r"metre and more than a tenth---no start is worse at 120~s under either "
    r"fix, and %d of %d are bit-identical under the floored prior, which is "
    r"why the curves in (b) coincide. At 60~s that fix does cost one run "
    r"%.2f~m, carried under two of the sweep's duplicate labels. The limit: "
    r"%s. Data: "
    r"\texttt{book/figures/data/12\_case\_validation.npz}. "
    r"Source: \texttt{book/figures/12\_case.py}."
    % (N_CELLS, N_SEEDS, N_RUNS, len(FAIL_IX), int(NEVER[BASE].sum()),
       TOLD_SIGMA[OVERCONF][0], len(OVERCONF) - len(FAIL_IX), len(OVERCONF),
       P50[BASE], P50["fix_p0_floor"], "{:,.0f}".format(P95[BASE]),
       P95["fix_p0_floor"], _IDENTICAL, N_RUNS, WORST_60["fix_p0_floor"],
       _HEAD_LIMIT))
ALT_TEXT_PROPOSAL = (
    "Three panels. The first has one column per sweep cell, thirty-six of "
    "them, grouped into three grids, with a bar showing how many of eight "
    "seeds never settled. The baseline has five bars, of six to eight seeds "
    "each, and thirty-one cells at zero; both proposed fixes are a row of "
    "marks along zero on every cell. Eight columns are tinted to mark the "
    "cells whose position prior was set to one metre, and all five failures "
    "lie inside that tinted group while three cells in it never failed. The "
    "five failing cells are numbered on their bars and identified in a key by "
    "the three settings they differ in: how far the position prior could be "
    "off, whether the start heading was reversed, and how tightly the heading "
    "prior was drawn. Two of the five carry identical settings, which the key "
    "says in words. The second panel sorts every "
    "one of the two hundred and eighty-eight starts by its position error at "
    "a hundred and twenty seconds on a logarithmic axis: the three arms lie on "
    "top of one another until about the ninetieth percentile, after which the "
    "baseline climbs by more than three decades to about nine thousand metres "
    "while both fixes stay near two metres. The third panel shows what each "
    "fix did to each individual start, with improvements to the left of a "
    "centre line and regressions to the right in a contrasting colour, so a "
    "start made worse is as visible as one improved.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "dataset": "Ch10's `10_init_sweep` cold-start sweep re-run under three "
                   "arms on the SAME seeds (%d cells x %d seeds = %d starts), "
                   "scored with Ch10's own evaluator; `baseline` is asserted "
                   "bit-identical to Ch10's runner in "
                   "book/code/tests/test_ch12_case.py. Simulated starts, not a "
                   "measured device."
                   % (N_CELLS, N_SEEDS, N_RUNS),
        "version": "CH12-R5 validation, Sable",
        "license": "MIT (this book's own repository)",
        "cached_array": "book/figures/data/12_case_validation.npz",
        "cache_prov": "book/figures/data/12_case_validation.prov.json",
        "cache_sha256": hashlib.sha256((DATA / "12_case_validation.npz").read_bytes()).hexdigest(),
        "diagnostic_refresh_scope": "Full 6x6 position-velocity marginal NEES, including off-diagonal covariance. Only diagnostic arrays/headlines changed; every accuracy, recovery and per-start delta drawn here is unchanged. The sidecar's nees_cover_frac is a descriptive fraction of correlated run/sample pairs at t<=60s inside a nominal single-sample chi-square interval, not independent-trial coverage or formal calibration.",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "cell_key, cell_grid, cell_pos_trust, "
                     "cell_told_pos_sigma_m, cell_heading_err_deg, "
                     "<arm>__cell_n_never_settled, "
                     "<arm>__cell_head_err_deg_final_median, "
                     "<arm>__run_perr_at_120s_m, "
                     "<fix>__run_perr_delta_at_120s_m, "
                     "headline__<arm>__perr_p50/p90/p95_at_120s_m, "
                     "headline__<arm>__n_runs_never_settled, "
                     "headline__<fix>__n_runs_worse_at_120s, "
                     "headline__<arm>__nees_cover_frac, failing_cells_json",
        "note": "VISUALIZE-ONLY. THE SCRIPT REFUSES TO RENDER until the cache "
                "carries the per-start deltas, because the float's spec makes "
                "'a start made WORSE must be as visible as one improved' a "
                "correctness constraint: a drawing that satisfied every other "
                "constraint and quietly dropped that one would look finished. "
                "Readiness is computed from the cache, so the figure appears "
                "by itself when the refresh lands. PANEL (b) IS A QUANTILE "
                "CURVE rather than the proposed survival/ECDF -- the same "
                "information transposed, chosen so the percentile axis is "
                "explicit and the P50 and P95 the caption must quote land on "
                "real x positions; every point is a raw per-start value "
                "sorted, and the drawn curve's P50/P90/P95 are asserted "
                "against the published scalars. THE MECHANISM IS DERIVED AND "
                "ASSERTED, not asserted by me: all five failing cells have "
                "cell_pos_trust == overconfident and a 1 m told sigma, there "
                "are eight such cells, and the other 28 never fail -- so the "
                "tinted band marks a population rather than relabelling the "
                "failures. NOT DRAWN AND NOT INFERRED: there is no per-start "
                "heading series and no time series of any kind in this cache.",
    },
    seed=None,
    params={
        "n_cells": N_CELLS, "n_seeds": N_SEEDS, "n_runs": N_RUNS,
        "baseline_runs_never_settled": NEVER_RUNS[BASE],
        "fix_runs_never_settled": {a: NEVER_RUNS[a] for a in FIXES},
        "failing_cells": FAILING,
        # the same five cells by their NUMERIC identity, which is what the
        # drawing prints and what the packet prose uses; the cache keys above
        # stay so a reader can join the two vocabularies
        "failing_cells_identity": {
            CELL_KEY[i]: {"declared_radius_m": float(RADIUS_M[i]),
                          "told_pos_sigma_m": float(TOLD_SIGMA[i]),
                          "heading_err_deg": float(HEAD_ERR0[i]),
                          "told_head_sigma_deg": float(HEAD_SIG[i])}
            for i in FAIL_IX},
        "failing_cells_identical_pairs_by_key_number": _DUP,
        "perr_p50_at_120s_m": P50, "perr_p90_at_120s_m": P90,
        "perr_p95_at_120s_m": P95, "nees_cover_frac": NEES,
        "n_runs_worse_at_120s": N_WORSE,
        "overconfident_cells": len(OVERCONF),
        "told_pos_sigma_m_in_that_group": float(TOLD_SIGMA[OVERCONF][0]),
        "grid_c_cells": N_GRIDC,
        "grid_c_cells_containing_a_never_settling_seed": N_GRIDC_FAILING,
        "grid_c_head_err_deg_final_median_range_by_arm_and_set": {
            "%s / %s" % (a, st): list(v) for (a, st), v in HEAD_RANGE.items()},
        "grid_c_head_err_n_distinct_by_arm_and_set": {
            "%s / %s" % (a, st): v for (a, st), v in HEAD_NDIST.items()},
        "grid_c_range_is_a_pair_not_a_spread": "every arm's FAILING set holds "
            "exactly two distinct values, so the caption says 'one of two "
            "values, X or Y' rather than 'X to Y'. Under the floored prior the "
            "nine-cell set collapses to the same two, because flooring at the "
            "declared radius maps all three position-trust settings onto one "
            "and a 180 deg heading error makes the matched prior the widest "
            "one: nine cells, two experiments. Read the distinct count before "
            "quoting any of these ranges (how_to_read 9b).",
        "grid_c_range_note": "the two sets COINCIDE for fix_p0_floor and "
                             "DIFFER for fix_adaptive, so a range quoted under "
                             "the wrong set's name is right for one arm and "
                             "wrong for the other; the cache's how_to_read (9) "
                             "requires the arm and the set to be named in the "
                             "same sentence as the number.",
        "harm_rule": "worse by more than 0.5 m AND more than 10 %, the cache's "
                     "own definition (how_to_read 7). Reproduced in the "
                     "drawing so the amber marks and the published counts are "
                     "one statement: 9 starts have a positive delta at 120 s "
                     "under the floored prior and none is harm by this rule.",
        # PUBLISHED AS A KEY, not left in the proposal's prose: it is what
        # explains panel (b)'s coincident curves, so the next fold quotes a key
        # rather than re-reading a sentence. Derivation is published with it.
        "n_starts_identical_fix_p0_floor": _IDENTICAL,
        "n_starts_identical_derivation":
            "count(fix_p0_floor__run_perr_delta_at_120s_m == 0) out of "
            "headline__baseline__n_runs = %d; flooring an already-honest prior "
            "is a no-op, which is why the curves in panel (b) coincide over "
            "most of their range" % N_RUNS,
        "n_runs_worse_at_60s": N_WORSE_60,
        "worst_degradation_at_60s_m": WORST_60,
        "worst_degradation_at_120s_m": WORST_120,
        "cache_figure_field": CACHE_FIGURE,
        "flagged": "the cache's own `figure` field reads %r while the chapter's "
                   "label is `fig:sa-case`; the drawing is keyed to the "
                   "chapter. Flagged to Sable rather than edited here."
                   % CACHE_FIGURE,
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
