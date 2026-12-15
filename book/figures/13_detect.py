"""Figure: which gates fire on a known failure, and which of them a fleet could run.

VISUALIZE-ONLY. Reads `book/figures/data/13_loop_detect.npz` and computes nothing
the cache publishes. Two derivations are made at draw time, both of them applying
a THRESHOLD THE CACHE ITSELF PUBLISHES to an ARRAY THE CACHE ITSELF PUBLISHES,
and both cross-checked against the cache's own fired counts before anything is
drawn: which starts each gate fires on, and how many of those never settled.

WHAT IT ARGUES (one thing): the interesting result of a detect stage is not that
something fired. Every gate here fires on every one of the 34 failing starts.
What separates them is everything ELSE they drag in, and whether a device could
compute them at all.

  (a) THE BATTERY, ordered by what a gate is worth rather than by how loudly it
      fires -- which puts the bars in increasing length going down, and that IS
      the argument. All four non-control gates catch all 34 never-settling
      starts; the truth-free three add 4 more, the truth-fed one adds 30, and the
      control adds 254 because it is built to fire on everything.
  (b) WHY THE TRUTH-FREE ONE WORKS, on the field the section's own prose names:
      the fraction of offered position fixes the estimator refused. The two
      populations do not overlap near the gate -- 0.000 against 0.838 on the
      published medians -- and the four starts above the line that settled anyway
      are drawn, not hidden.

⚠ REDUNDANCY IS DRAWN EXACTLY AS FAR AS THE CACHE ASSERTS IT, AND NO FURTHER.
The cache asserts ONE identity: `posfix_reject_rate` is exactly
mean(nis > gate_chi2), checked on every start by
`headline__n_starts_where_reject_equals_nis_threshold` = n_starts. Those two rows
are bracketed as one statistic. The COASTING gate fires on the same 38 starts on
this fleet, and that is an EMPIRICAL COINCIDENCE on this population rather than
an identity -- the cache does not claim it, `gate__coasting__separated_by` lists
fix_rejection as something coasting is separated BY, and a figure that bracketed
all three would be asserting an algebraic fact nobody has proved. So it is
labelled as what it is: the same set, here.

⚠ A FIRED-ON-A-SETTLED-START IS NOT LABELLED A FALSE ALARM anywhere on this
page. A start that coasted through most of its session and still settled is a
start the gate was right to flag; "false" is a judgement about intent that this
cache cannot support. The panels say "starts that did settle", which is what is
measured.

⚠ POPULATION CAVEAT, ON THE FIGURE: this fleet is DERIVED. The estimator output
is real and the population is not a field population, so nothing here supports a
claim about real users. The cache says so and the caption proposal repeats it.

LAYOUT PLAN (canvas 5.5 x 3.45 in, page scale 1.0 at \\linewidth):
  row 0, 2.00 in : (a) five gate rows. A left gutter inside the axes carries the
        gate's rule on line one and its role on line two, so the right side is
        free for the count. Each bar is split: the 34 never-settling starts in
        coral at the left, the remainder in light gray. A bracket ties the two
        rows the cache asserts are one statistic.
  row 1, 1.15 in : (b) two strips, settled above never-settled, with a
        deterministic rank stagger (never a random jitter), the gate as a coral
        rule, and both published medians marked.
  Z-ORDER: grid under everything; bars and dots over it; brackets and labels on
  top. Both panels checked with `assert_axes_clear_of_text`.

Run:  python3 book/figures/13_detect.py
"""
import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text)
from provenance import write_prov

import hashlib
import matplotlib.pyplot as plt

NAME = "13_detect"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_loop_detect.npz", allow_pickle=True)

N_STARTS = int(z["headline__n_starts"])
N_CELLS = int(z["headline__n_cells"])
N_SEEDS = int(z["headline__n_seeds"])
N_NEVER = int(z["headline__n_starts_never_settled"])
N_GATES = int(z["headline__n_gates"])
N_NON_CONTROL = int(z["headline__n_gates_non_control"])
N_FIRED = int(z["headline__n_gates_fired"])
N_FIRED_INDEP = int(z["headline__n_gates_fired_independent"])
N_FIRED_TRUTHFREE = int(z["headline__n_gates_fired_truth_free"])
CACHE_COMMIT = str(z["git_commit"])
SEEDS = np.asarray(z["seed"], int)

SETTLED = np.asarray(z["start_settled"], bool)
FIELD = {
    "coasting": np.asarray(z["start_coast_fraction"], float),
    "fix_rejection": np.asarray(z["start_posfix_reject_rate"], float),
    "nis_position": np.asarray(z["start_nis_median"], float),
    "nees_transient": np.asarray(z["start_nees_pos_vel_at_t0"], float),
}
G = {g: {k: z[f"gate__{g}__{k}"] for k in
         ("fired_n", "evaluated_n", "undefined_n", "fire_rate", "needs_truth",
          "is_control", "separability", "threshold")}
     for g in [str(v) for v in z["gate_names"]]}

SEP_SETTLING = float(z["sep__posfix_reject_rate__median_settling"])
SEP_NEVER = float(z["sep__posfix_reject_rate__median_never_settling"])
IDENTITY_N = int(z["headline__n_starts_where_reject_equals_nis_threshold"])

# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
assert int((~SETTLED).sum()) == N_NEVER, ((~SETTLED).sum(), N_NEVER)
assert len(SETTLED) == N_STARTS == N_CELLS * N_SEEDS
assert IDENTITY_N == N_STARTS, (
    "the cache no longer asserts fix_rejection == nis_position on every start, "
    "so panel (a)'s redundancy bracket has lost its warrant")
assert bool(G["session_length"]["is_control"]) and \
       int(G["session_length"]["fired_n"]) == N_STARTS, (
    "the control no longer fires on every start; it is the yardstick the other "
    "rows are read against and the panel says so")
assert bool(G["nees_transient"]["needs_truth"]), (
    "the truth-fed row is the reason this figure has a truth-free column")
assert not any(bool(G[g]["needs_truth"]) for g in
               ("coasting", "fix_rejection", "nis_position"))
assert all(int(G[g]["undefined_n"]) == 0 for g in G), (
    "a gate now has undefined starts; undefined is not non-firing and the bars "
    "would be measuring different denominators")
assert N_FIRED == N_NON_CONTROL == 4 and N_FIRED_INDEP == 3 \
    and N_FIRED_TRUTHFREE == 3

# DERIVATION: the cache's OWN threshold applied to the cache's OWN array, then
# checked against the cache's OWN count. If a future emission changes the sense
# of a gate (>= rather than >, or a two-sided rule), these counts stop matching
# and the script fails instead of drawing a set it invented.
FIRES = {g: FIELD[g] > float(G[g]["threshold"]) for g in FIELD}
for g, m in FIRES.items():
    assert int(m.sum()) == int(G[g]["fired_n"]), (
        g, int(m.sum()), int(G[g]["fired_n"]))
CAUGHT = {g: int((m & ~SETTLED).sum()) for g, m in FIRES.items()}
EXTRA = {g: int((m & SETTLED).sum()) for g, m in FIRES.items()}
assert all(CAUGHT[g] == N_NEVER for g in CAUGHT), (
    "a gate now misses one of the never-settling starts, so panel (a)'s coral "
    "segment is no longer the same length in every row and its single label is "
    "no longer true: relabel per row", CAUGHT)
# the coasting gate's set equality with the redundant pair is EMPIRICAL, and the
# label on the page says so; asserted here only so the label cannot go stale.
COAST_SAME_SET = bool(np.array_equal(FIRES["coasting"], FIRES["fix_rejection"]))
assert COAST_SAME_SET, (
    "coasting no longer fires on the same starts as the rejection gate; the "
    "panel's 'the same set, here' label must change with it")

ROWS = [
    ("coasting", r"coasting fraction $> %.1f$" % float(G["coasting"]["threshold"]),
     "truth-free", False),
    ("fix_rejection",
     r"fix-rejection rate $> %.1f$" % float(G["fix_rejection"]["threshold"]),
     "truth-free", True),
    ("nis_position",
     r"median position NIS $> %.2f$" % float(G["nis_position"]["threshold"]),
     "truth-free", True),
    ("nees_transient",
     r"NEES at first sample $> %.2f$" % float(G["nees_transient"]["threshold"]),
     "needs ground truth", False),
    ("session_length",
     r"session longer than %.0f s" % float(G["session_length"]["threshold"]),
     "control, fires by construction", False),
]
assert [r[0] for r in ROWS] == sorted([r[0] for r in ROWS],
                                      key=lambda g: int(G[g]["fired_n"])), (
    "the rows are ordered by what a gate is worth, and on this cache that "
    "happens to be non-decreasing in fired_n; if a re-emission breaks that, the "
    "increasing-bar-length reading in the docstring is no longer free")

# ── FIGURE ───────────────────────────────────────────────────────────────────
f = plt.figure(figsize=(5.5, 3.72))
gs = f.add_gridspec(2, 1, height_ratios=[2.00, 1.42], left=0.012, right=0.988,
                    top=0.958, bottom=0.105, hspace=0.40)
ax_a = f.add_subplot(gs[0, 0])
ax_b = f.add_subplot(gs[1, 0])

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")
NOTE = dict(fontsize=6.7, color=NEUTRAL_GRAY, linespacing=1.44)
GUT = -190.0          # left gutter, in start units, INSIDE the axes

# ── (a) the battery ──────────────────────────────────────────────────────────
ax_a.set_xlim(GUT, 440)
ax_a.set_ylim(len(ROWS) - 0.35, -1.62)
for i, (g, rule, role, _) in enumerate(ROWS):
    n = int(G[g]["fired_n"])
    ax_a.barh(i, N_NEVER, height=0.46, color=CORAL, zorder=5, linewidth=0)
    ax_a.barh(i, n - N_NEVER, left=N_NEVER, height=0.46,
              color=tint(NEUTRAL_GRAY, 0.72), zorder=4, linewidth=0)
    # THE GUTTER IS SIZED FROM THE LONGEST LABEL, MEASURED. The first draft
    # gave it 1.06 in for a 1.62 in label and every bar ran over its own name.
    ax_a.text(GUT + 4, i - 0.15, rule, fontsize=6.8, color=INK, va="center",
              ha="left")
    ax_a.text(GUT + 4, i + 0.19, role, fontsize=6.3, color=NEUTRAL_GRAY,
              va="center", ha="left", style="italic")
    ax_a.text(n + 5, i, "%d" % n, fontsize=7.0, color=INK, va="center",
              ha="left")

ax_a.set_yticks([])
ax_a.set_xticks([0, 100, 200, 288])
ax_a.set_xticklabels(["0", "100", "200", "288"], fontsize=7.4)
ax_a.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_a.set_xlabel("starts the gate fires on, of %d" % N_STARTS, fontsize=7.8)
ax_a.minorticks_off()
ax_a.grid(False)
for sp in ("left", "bottom"):
    ax_a.spines[sp].set_visible(False)

# the redundancy bracket, on the two rows the cache ASSERTS are one statistic
BX = 320.0
i0, i1 = 1, 2
ax_a.plot([BX - 5, BX, BX, BX - 5], [i0, i0, i1, i1], color=NEUTRAL_GRAY,
          lw=0.7, zorder=6)
ax_a.text(BX + 8, (i0 + i1) / 2.0,
          "one statistic under\ntwo names, asserted\non all %d starts" % N_STARTS,
          fontsize=6.4, color=NEUTRAL_GRAY, va="center", ha="left",
          linespacing=1.36)
# the coasting row's set equality is EMPIRICAL, so it is stated beside its own
# row and in its own words rather than swept into the bracket above.
ax_a.text(62, 0, "the same %d starts as the\ntwo rows below, on this fleet"
          % int(G["coasting"]["fired_n"]),
          fontsize=6.4, color=NEUTRAL_GRAY, va="center", ha="left",
          linespacing=1.36)

# the coral segment is named ONCE, above the first bar it appears in
ax_a.annotate("the %d starts that never settled:\nevery gate here catches "
              "all of them" % N_NEVER,
              xy=(N_NEVER / 2.0, -0.27), xytext=(128, -0.86),
              fontsize=6.7, color=CORAL, ha="left", va="center",
              linespacing=1.44,
              arrowprops=dict(arrowstyle="-", lw=0.7, color=CORAL,
                              connectionstyle="arc3,rad=0.16"))
ax_a.text(GUT + 4, -1.06,
          r"%d gates over %d starts; %d are not a control." "\n"
          r"All %d fire; %d of them need no ground truth."
          % (N_GATES, N_STARTS, N_NON_CONTROL, N_FIRED, N_FIRED_TRUTHFREE),
          fontsize=6.7, color=NEUTRAL_GRAY, va="center", ha="left",
          linespacing=1.44)
ax_a.text(0.0, 1.045, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# ── (b) the separation ───────────────────────────────────────────────────────
THR = float(G["fix_rejection"]["threshold"])
ax_b.set_xlim(-0.30, 1.10)
ax_b.set_ylim(-0.80, 2.34)
# THE GATE IS A SEGMENT, NOT AN axvline, and that is the fix for a defect rather
# than a preference: a full-height rule crosses whatever note the panel carries,
# and breaking a threshold rule around a label reads as a different line style.
# Sized to the two dot rows, which is the only span it has anything to say about.
ax_b.plot([THR, THR], [-0.42, 1.42], color=CORAL, lw=1.0, ls=(0, (4, 2)),
          alpha=0.9, zorder=2)

# DETERMINISTIC stagger by sorted rank, never a random jitter: the same cache
# must give the same picture on every render.
for row, mask, col in ((1, SETTLED, tint(SLATE, 0.30)),
                       (0, ~SETTLED, CORAL)):
    v = FIELD["fix_rejection"][mask]
    order = np.argsort(v, kind="stable")
    off = np.empty(len(v))
    off[order] = (np.arange(len(v)) % 3 - 1) * 0.115
    ax_b.plot(v, row + off, "o", ms=2.6, color=col, mew=0, alpha=0.75, zorder=5)

for row, med, lab in ((1, SEP_SETTLING, "settled (%d)" % int(SETTLED.sum())),
                      (0, SEP_NEVER, "never settled (%d)" % N_NEVER)):
    ax_b.plot([med, med], [row - 0.27, row + 0.27], color=INK, lw=1.4, zorder=7)
    ax_b.text(-0.035, row, lab, fontsize=7.0, color=INK, va="center", ha="right")
    # ⚠ ANCHORED TO ITS OWN TICK, not floated above the row. At +0.40 the
    # settled row's label sat nearer two stray dots than the median mark it
    # names, so the nearest ink to a label was not its own subject. A label
    # belongs closer to what it names than to anything else on the panel.
    ax_b.text(med + 0.020, row + 0.30, "median %.3f" % med, fontsize=6.4,
              color=INK, va="center", ha="left")

ax_b.set_yticks([])
ax_b.set_xticks([0.0, 0.25, 0.5, 0.75, 1.0])
ax_b.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_b.set_xlabel("fraction of the offered position fixes the estimator refused",
                fontsize=7.8)
ax_b.minorticks_off()
ax_b.grid(False)
for sp in ("left",):
    ax_b.spines[sp].set_visible(False)

ax_b.text(THR, -0.56, "the gate, at %.1f" % THR, fontsize=6.7,
          color=CORAL, va="center", ha="center")
# THE NOTE SITS OVER THE DOTS IT IS ABOUT, not in the far corner: a note about
# four specific starts belongs adjacent to them, and a leader that has to cross
# the panel means the note is in the wrong place.
_hi = FIELD["fix_rejection"][SETTLED & FIRES["fix_rejection"]]
ax_b.annotate("%d of the %d starts that settled sit above the gate:\n"
              "they coasted through most of a session and recovered"
              % (EXTRA["fix_rejection"], int(SETTLED.sum())),
              xy=(float(np.median(_hi)), 1.10), xytext=(1.08, 2.02),
              fontsize=6.7, color=NEUTRAL_GRAY, va="center", ha="right",
              linespacing=1.44,
              arrowprops=dict(arrowstyle="-", lw=0.7, color=NEUTRAL_GRAY,
                              shrinkA=1.0, shrinkB=1.0,
                              connectionstyle="arc3,rad=0.0"))
ax_b.text(0.0, 1.10, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

# ⚠ NO GRIDLINE AT 288. Measured at 320 dpi, the 100 and 200 rules do NOT show
# through the bar fills -- the z-order is right and the fill is opaque over them.
# What IS ambiguous is 288: the control bar ENDS there, so the rule is coincident
# with the bar's own right edge and reads as a line drawn over the fill. The tick
# label carries the value; the rule adds nothing and creates the ambiguity.
grid_around(ax_a, [100, 200], axis="x", merge_pt=7)
grid_around(ax_b, [0.25, 0.75, 1.0], axis="x", merge_pt=7)
for _ax, _n in ((ax_a, "detect (a)"), (ax_b, "detect (b)")):
    assert_grid_clear_of_text(_ax, name=_n)

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
CAPTION_PROPOSAL = (
    r"A battery of gates run over the %d starts of \cref{sec:cs-wrong}'s "
    r"initial-condition sweep (%d cells $\times$ %d seeds), the way telemetry "
    r"runs over a fleet. \textbf{(a)} Every one of the four non-control gates "
    r"fires on all %d starts that never settled, so what separates them is what "
    r"else they bring: the three truth-free rules add %d more starts, the "
    r"first-output full-PV NEES adds %d, and the deliberate non-signal at the bottom adds "
    r"%d because it is built to fire on everything. The middle two rows are one "
    r"statistic under two names, since the rejection rate is exactly the fraction of "
    r"innovations past the tracker's own chi-squared gate, asserted on all %d "
    r"starts, and counting both as evidence is how a monitor talks itself into "
    r"confidence. The row that fires and needs ground truth is the one a device "
    r"cannot run at all. It uses the full six-by-six position-velocity covariance "
    r"marginal at the same output epoch; this gate count is not a calibration verdict. "
    r"\textbf{(b)} The truth-free field the section names, "
    r"the fraction of offered position fixes the estimator refused, drawn per "
    r"start. The two populations separate at %.3f against %.3f on the published "
    r"medians, and the %d starts above the gate that settled anyway are drawn "
    r"rather than hidden, because they coasted through most of a session and "
    r"recovered. This fleet is derived rather than observed: the estimator runs "
    r"are real, the population is not a field population, and no claim about "
    r"real users rests on it."
    % (N_STARTS, N_CELLS, N_SEEDS, N_NEVER, EXTRA["fix_rejection"],
       EXTRA["nees_transient"], int(G["session_length"]["fired_n"]) - N_NEVER,
       N_STARTS,
       SEP_SETTLING, SEP_NEVER, EXTRA["fix_rejection"]))

ALT_TEXT_PROPOSAL = (
    "Two panels. The upper panel is a ladder of five horizontal bars, one per "
    "gate, on an axis counting starts out of two hundred and eighty-eight. Each "
    "bar begins with a coral segment thirty-four starts long, the starts that "
    "never settled, and continues in gray for whatever else the gate fired on. "
    "Reading down, the bars get longer: coasting fraction over zero point five, "
    "fix-rejection rate over zero point five and median position NIS over seven "
    "point eight one all reach thirty-eight and are marked truth-free, with the "
    "middle two bracketed as one statistic under two names; NEES at the first "
    "sample over twelve point five nine reaches sixty-four and is marked as "
    "needing ground truth; session longer than sixty seconds reaches all two "
    "hundred and eighty-eight and is marked a control that fires by "
    "construction. The lower panel plots every start as a dot on an axis of the "
    "fraction of offered fixes the estimator refused, in two rows: the two "
    "hundred and fifty-four that settled, whose dots pile up at zero with a "
    "median of zero, and the thirty-four that never settled, whose dots all lie "
    "beyond zero point five with a median of zero point eight three eight. A "
    "dashed coral rule marks the gate at zero point five, and four dots from the "
    "settled row sit to the right of it.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "derived",
        "dataset": "the 288 real estimator runs of the Ch10 wrong-start sweep "
                   "(36 cells x 8 seeds, 180 s each, baseline arm), each "
                   "reduced to one 51-field telemetry SessionRecord. The "
                   "estimator output is real; the POPULATION is not a field "
                   "population and no claim about real users rests on it.",
        "version": "book/code/ch13/loop/detect.py::fleet_from_sweep, upstream "
                   "book/code/ch10/10_init_sweep.py",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_loop_detect.npz",
        "cache_prov": "book/figures/data/13_loop_detect.prov.json",
        "cache_sha256": hashlib.sha256((DATA / "13_loop_detect.npz").read_bytes()).hexdigest(),
        "diagnostic_refresh_scope": "First-output six-state error and full 6x6 position-velocity covariance marginal at the same epoch. Truth-fed and unavailable on a device. The diagnostic vector changed; every gate count, firing set and truth-free telemetry value drawn here is unchanged. No formal calibration inference from a gate count.",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "gate_names, gate__<g>__{fired_n,evaluated_n,undefined_n,"
                     "fire_rate,needs_truth,is_control,separability,threshold}, "
                     "start_settled, start_coast_fraction, "
                     "start_posfix_reject_rate, start_nis_median, "
                     "start_nees_pos_vel_at_t0, "
                     "sep__posfix_reject_rate__median_{settling,never_settling}, "
                     "headline__n_starts, headline__n_cells, headline__n_seeds, "
                     "headline__n_starts_never_settled, headline__n_gates, "
                     "headline__n_gates_non_control, headline__n_gates_fired, "
                     "headline__n_gates_fired_independent, "
                     "headline__n_gates_fired_truth_free, "
                     "headline__n_starts_where_reject_equals_nis_threshold",
        "note": (
            "REDUNDANCY IS DRAWN EXACTLY AS FAR AS THE CACHE ASSERTS IT. The "
            "bracket ties fix_rejection to nis_position, which the cache proves "
            "identical on all %d starts via "
            "`headline__n_starts_where_reject_equals_nis_threshold`. The "
            "COASTING gate fires on the same 38 starts here, and that is an "
            "empirical property of this population rather than an identity -- "
            "the cache does not claim it and `gate__coasting__separated_by` "
            "names fix_rejection as something coasting is separated BY -- so "
            "its label reads 'fires on the same set, here' and an assert keeps "
            "that label from going stale. "
            "NO CELL ON THIS PAGE IS CALLED A FALSE ALARM. A start that coasted "
            "through most of its session and still settled is a start the gate "
            "was right to flag; the panels say 'starts that did settle', which "
            "is what is measured. "
            "THE FIRING SETS ARE DERIVED BY APPLYING EACH GATE'S OWN PUBLISHED "
            "THRESHOLD TO ITS OWN PUBLISHED ARRAY, and every derived count is "
            "checked against the cache's `fired_n` before anything is drawn, so "
            "a re-emission that changes a gate's sense breaks the script rather "
            "than the drawing. "
            "ROW ORDER IS BY WHAT A GATE IS WORTH, not by fire count; on this "
            "cache the two orders coincide, and an assert says so, because the "
            "'bars get longer as the gate means less' reading is only free "
            "while they do." % N_STARTS),
    },
    seed=[int(s) for s in SEEDS],
    params={
        "n_starts": N_STARTS, "n_cells": N_CELLS, "n_seeds": N_SEEDS,
        "n_starts_never_settled": N_NEVER,
        "gates_drawn": [r[0] for r in ROWS],
        "fired_n": {g: int(G[g]["fired_n"]) for g in G},
        "never_settling_caught": CAUGHT,
        "settled_starts_also_fired": EXTRA,
        "thresholds": {g: float(G[g]["threshold"]) for g in G},
        "needs_truth": {g: bool(G[g]["needs_truth"]) for g in G},
        "separability": {g: str(G[g]["separability"]) for g in G},
        "headline_gate_counts": {
            "n_gates": N_GATES, "n_non_control": N_NON_CONTROL,
            "n_fired": N_FIRED, "n_fired_independent": N_FIRED_INDEP,
            "n_fired_truth_free": N_FIRED_TRUTHFREE},
        "separation_posfix_reject_rate": {
            "median_settling": SEP_SETTLING,
            "median_never_settling": SEP_NEVER},
        "coasting_fires_on_same_set_as_rejection_here": COAST_SAME_SET,
        "derivations_on_this_page": [
            "each gate's firing SET, from its own published threshold applied "
            "to its own published per-start array, cross-checked against the "
            "cache's published fired_n",
            "the split of each firing set into never-settling and settled "
            "starts, using the published start_settled flag",
        ],
        "asserts": [
            "the never-settling count equals headline__n_starts_never_settled",
            "n_starts equals cells x seeds",
            "the reject/NIS identity still holds on every start, or the "
            "redundancy bracket loses its warrant",
            "the control still fires on every start",
            "the NEES row still needs truth and the other three still do not",
            "no gate has undefined starts (undefined is not non-firing)",
            "every derived firing count equals the cache's own fired_n",
            "every gate still catches all 34 never-settling starts, which is "
            "what makes one label for the coral segment true",
            "coasting still fires on the rejection gate's exact set, so the "
            "'same set, here' label cannot go stale",
            "the row order is still non-decreasing in fired_n",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
