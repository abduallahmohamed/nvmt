"""Figure: a seeded calibration-path bug the fleet's own detector cannot see.

VISUALIZE-ONLY. Reads `book/figures/data/13_calibration_bug.npz` and computes
NOTHING that the cache publishes. Every printed number is a cache scalar; the
only derivations here are COUNTS over published per-trial arrays (stated below,
each cross-checked against the cache's own published count) and one median taken
purely as an ASSERT.

WHAT IT ARGUES (one thing): the bug is real and the truth-free detector is blind
to it -- and the blindness is a property of THIS defect, not of a broken
instrument, because the same detector fires loudly on the uncorrected control.

⚠⚠ THE CAPTION AND EVERY LABEL ON THIS PAGE OBEY THE CACHE'S CAPITALISED
INSTRUCTION: `headline__n_trials_where_detector_separates` = 22 of 39 IS NOT
PARTIAL DETECTION, it is a coin flip (sign test p = 0.52), and the cache
publishes the count "only so that the test beside it has something to correct".
SO THE COUNT IS NOT DRAWN, NOT LABELLED AND NOT PROPOSED FOR THE CAPTION. What
the page carries instead is the sign test and the median absolute difference in
gate rate, which are what the cache says to read.

THE NOMINAL WILCOXON p ON THE GATE RATE (0.031) IS DELIBERATELY NOT ON THE PAGE
EITHER, and that is a judgement worth recording rather than hiding. The cache
calls it "a trap rather than a result": it says a paired difference of 6.9e-5 is
detectable in a sample of 39, not that any fleet threshold could act on it. A
reader meeting "p = 0.03" beside "the detector is blind" would have to be talked
out of the obvious reading, and a figure is a bad place to conduct that argument.
It is recorded in this sidecar and offered to the caption owner instead.

THREE BEATS, TOP TO BOTTOM:
  (a) THE COST. All 39 BROAD trials, ordered by what the bug costs them, with
      three arms per trial. The correction is worth about twenty-four degrees
      (uncorrected median 26.65 against correct 2.58); the bug hands 1.385 of
      them back. The two trials where the bug is not worse sit at the left end,
      where the ordering puts them, and are labelled rather than smoothed away.
  (b) THE DETECTOR, on the same trials in the same order. The two corrected arms
      lie on top of each other -- including on the attached-magnet trials, where
      both correctly read a real disturbance up around 0.2 to 0.29, which is what
      makes this panel evidence rather than an empty axis. The uncorrected
      control sits far above almost everywhere: the instrument works.
      ⚠ THE TWO CORRECTED ARMS GET TWO MEDIANS, NEVER ONE SHARED VALUE (data
      owner's instruction, 2026-08-25, and the reason is a defect they found in their
      own emitter: a `%.4f` console format printed 5.32e-5 and 1.41e-4 as the
      same `0.0001`, manufacturing an identity between two numbers 2.65x apart,
      and that false pair reached the cache's own `how_to_read`). This panel had
      the same defect in VISUAL form -- it named no number at all and said the
      arms were drawn one inside the other, which reads as a claim that they
      COINCIDE. It now prints both medians. And because two medians on a page
      invite a subtraction, the note says "PER TRIAL": the published
      `detector_gate_rate_delta_abs_median` is the median of the per-trial
      |differences| (6.93e-5), while the difference of the two medians is
      8.76e-5. Two medians and a median difference are different quantities and
      the figure names which one it prints.
  (c)+(d) THE DOSE, AS A PAIR SHARING ONE DOSE AXIS. Four hard-iron scales:
      (c) the error climbing 1.79 -> 5.53 deg, and (d) the SAME ladder as the
      detector sees it, on a LOG axis, against the uncorrected control drawn as
      a rule. The detector is not flat -- it climbs 675-fold -- and it never
      approaches the control. That GAP is the claim, and a log axis is the only
      place four rungs spanning 675x read as a response rather than as four
      numbers a reader has to divide.
      ⚠ THIS BEAT ONCE SAID "never leaves the fourth decimal", WHICH WAS A
      STATEMENT ABOUT MY OWN PRINT FORMAT AND NOT ABOUT THE DATA. At `%.4f` the
      four rungs read 0.0000 / 0.0000 / 0.0001 / 0.0064; they are actually
      9.5e-6, 1.8e-5, 6.1e-5 and 6.4e-3, so two distinct non-zero values were
      shown as "0.0000" and a 675x ladder was shown as constant. Caught by
      applying the data owner's own same-day finding about a `%.4f` console
      format to my own panel. Printing the true values was the minimum fix; the
      log sub-panel is the right one, because the SHAPE is the claim.
      ⚠ THE POPULATIONS ARE NAMED ON THE PANELS THEMSELVES: (c) is tagged as an
      8-trial ladder and (d)'s rule is the control over the LADDER'S OWN trials,
      tagged as such, so the ratio beside it is like for like. Separating the
      ladder onto its own axes is a stronger guard against a cross-population
      reading than a note asking for one -- and drawing the rule at the ladder's
      own control is stronger still, because A RULE IS A COMPARISON THE EYE
      MAKES AUTOMATICALLY: the population it sits at IS the default reading.
      An earlier version drew panel (b)'s 39-trial median here and merely NAMED
      the mismatch; the data owner overruled that, on the argument that a ratio
      does not require its denominator on the page. Its value is not printed and
      0.350 stays the single control VALUE, in panel (b).

⚠ POPULATION SPLIT, AND IT IS A TRAP THE PANELS ARE BUILT AROUND: panels (a) and
(b) are the 39-trial population; panel (c) is the DOSE ladder, which the cache
says is "a separate, smaller span: the first 8 trials only". So panel (c)'s rung
at zero (1.788 deg) is NOT comparable with panel (a)'s 39-trial medians, and the
panel says so on its face. The script ASSERTS the identity that proves both
halves of that sentence: rung zero equals the median of the CORRECT arm over the
first eight trials, to 1e-9. That single check confirms `dose_zero_is_identity`
and the eight-trial population at once.

`trial_is_disturbed` IS STILL NOT READ BY THIS FIGURE, and the reason is now
design rather than distrust. The field was once True on all 39 trials -- the
producer tested `"disturbed" in t` and "undisturbed" contains it -- and this
script carried a tripwire assert until the fix landed (Sable, cache commit
a1779d6, which also added `n_trials_disturbed` / `n_trials_undisturbed`). The
field is correct now: 16 disturbed, 23 undisturbed, agreeing with a split derived
independently from the trial names on all 39, and with the `span` sentence that
disagreed with it for the field's whole life. The assert below is the standing
version -- it holds the SPLIT rather than the defect, so it keeps saying
something after the bug it was born from is gone. The figure still does not split
by disturbance, because these panels argue about a seeded defect and its detector
and a second population cut would be a different figure.

LAYOUT PLAN (canvas 5.5 in wide so the page scale at \\linewidth is 1.0):
  row 0, full width, 1.95 in : (a) log-y error, 39 columns, three arms, a
        right-hand MEDIAN COLUMN outside the data (short colour ticks + direct
        labels) so no horizontal rule crosses 39 columns of dots.
  row 1, full width, 1.35 in : (b) linear gate rate on the SAME x order.
  row 2, split 0.62 / 0.38   : the dose PAIR (c) error and (d) detector, two
        stacked sub-panels sharing one dose axis, beside a soft tinted note
        carrying the algebra that axis rests on.
  Z-ORDER: connectors under dots; gray control under the two corrected arms;
  labels on top. Panel notes are placed in measured clear bands, and every panel
  is checked with `assert_axes_clear_of_text`.

Run:  python3 book/figures/13_calbug.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_calbug"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_calibration_bug.npz", allow_pickle=True)

TRIALS = [str(t) for t in z["trials"]]
N_TRIALS = int(z["headline__n_trials"])

ERR = {a: np.asarray(z[f"{a}__err_p50_deg"], float)
       for a in ("correct", "buggy", "uncorrected")}
GATE = {a: np.asarray(z[f"{a}__gate_rate"], float)
        for a in ("correct", "buggy", "uncorrected")}
ERR_MED = {a: float(z[f"headline__{a}__err_p50_deg_median"])
           for a in ("correct", "buggy", "uncorrected")}
GATE_MED = {a: float(z[f"headline__{a}__gate_rate_median"])
            for a in ("correct", "buggy", "uncorrected")}

DELTA_MED = float(z["headline__err_delta_p50_deg_median"])
N_WORSE = int(z["headline__n_trials_where_bug_is_worse"])
ACC_SIGN_P = float(z["headline__accuracy_sign_test_p"])
DET_SIGN_P = float(z["headline__detector_sign_test_p"])
DET_ABS_MED = float(z["headline__detector_gate_rate_delta_abs_median"])


def _sci_tex(v: float, sig: int = 2) -> str:
    """`6.926886...e-05` -> `$6.9\\times10^{-5}$`, rounded half-up.

    WRITTEN BECAUSE THIS NUMBER WAS TYPED TWICE, ONCE ON THE PANEL AND ONCE IN
    THE CAPTION PROPOSAL. It was right on the cache it was typed against, and it
    would have stayed right-looking through a re-emit that moved it, because a
    literal does not fail -- it just stops matching the array beside it. The
    cache that feeds this figure has a re-emit pending (Sable, 2026-08-25), so
    the two sites now format the SAME scalar and the panel, the caption and the
    sidecar cannot disagree.

    ZERO IS RETURNED AS `$0$`, NOT AS `$0.0\\times10^{0}$`. Found by running this
    helper over its edges rather than reading it: the `v == 0` branch guarded
    against the `log10(0)` exception and then fell through to the mantissa
    format, which renders zero in scientific notation -- true, and wrong-looking
    on a page. Not a remote case either, which is why it is fixed rather than
    noted: 20 of the 39 per-trial gate-rate deltas are ALREADY exactly 0, so the
    median this formats sits one re-emit away from 0. A near-miss is a case.
    """
    from decimal import Decimal, ROUND_HALF_UP
    # COERCE FIRST. `repr()` of a NumPy 2 scalar is `np.float64(9.5e-06)`, which
    # Decimal cannot parse -- so this raised the moment the helper was reused on
    # a value straight out of an array instead of one already cast with float().
    # A helper that only ever saw pre-cast inputs had a latent break in it.
    v = float(v)
    if v == 0:
        return r"$0$"
    e = int(__import__("math").floor(__import__("math").log10(abs(v))))
    m = float(Decimal(repr(v / 10 ** e)).quantize(Decimal("1." + "0" * (sig - 1)),
                                                  rounding=ROUND_HALF_UP))
    if abs(m) >= 10:                      # rounding carried, e.g. 9.96 -> 10.0
        m, e = m / 10.0, e + 1
    return r"$%s\times10^{%d}$" % (("%%.%df" % (sig - 1)) % m, e)


DET_ABS_MED_TEX = _sci_tex(DET_ABS_MED)
DET_ABS_MAX = float(z["headline__detector_gate_rate_delta_abs_max"])
DET_WILCOXON_P = float(z["headline__detector_wilcoxon_p"])   # sidecar only
ACC_WILCOXON_P = float(z["headline__accuracy_wilcoxon_p"])

DOSE_X = np.asarray(z["dose_predicted_residual_norm_uT"], float)
DOSE_Y = np.asarray(z["dose_buggy_err_p50_deg"], float)
DOSE_G = np.asarray(z["dose_buggy_gate_rate"], float)
DOSE_SCALES = np.asarray(z["dose_scales"], float)
DOSE_N = int(z["dose_n_trials"])

RESID = np.asarray(z["predicted_residual_uT"], float)
RESID_MEAS = np.asarray(z["measured_residual_uT"], float)
RESID_NORM = float(z["predicted_residual_norm_uT"])
CACHE_COMMIT = str(z["git_commit"])
SEED = int(z["seed"])

# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
# Each asserts the INVARIANT the drawing rests on, never the value it happens to
# have (the lesson that cost three renders in Ch12).
assert bool(z["residual_algebra_matches"]), (
    "residual_algebra_matches is False: the cache's own first check says no "
    "other number in it means anything, so this figure refuses to draw")
assert np.allclose(RESID, RESID_MEAS, atol=1e-9)
assert bool(z["headline__accuracy_cost_is_real"]), "the accuracy half of the headline is gone"
assert not bool(z["headline__detector_separates_better_than_chance"]), (
    "the detector now separates better than chance -- this figure's whole "
    "argument has changed and the panels must be redesigned, not re-rendered")
assert bool(z["dose_is_monotone"]), "the dose ladder is no longer monotone"
assert bool(z["dose_zero_is_identity"])
assert len(TRIALS) == N_TRIALS == 39 - 0, (len(TRIALS), N_TRIALS)
assert int(z["dose_n_distinct"]) == len(DOSE_SCALES) == 4
# DIRECTIONS, not values: the control must sit above the bug, and the bug above
# the shipped path, or the three-arm reading on panel (a) is not what is drawn.
assert ERR_MED["uncorrected"] > ERR_MED["buggy"] > ERR_MED["correct"]
assert GATE_MED["uncorrected"] > 100 * max(GATE_MED["buggy"], GATE_MED["correct"])
# THE DOSE LADDER'S POPULATION AND ITS ZERO RUNG, checked in one line: at
# hard-iron scale 0 the buggy path IS the correct path, so rung zero must equal
# the CORRECT arm's median over the ladder's own first DOSE_N trials. This is a
# median taken as a CHECK; it is never printed.
assert abs(DOSE_Y[0] - float(np.median(ERR["correct"][:DOSE_N]))) < 1e-9, (
    DOSE_Y[0], float(np.median(ERR["correct"][:DOSE_N])))
assert DOSE_SCALES[0] == 0.0 and DOSE_X[0] == 0.0

# THE LADDER'S OWN CONTROL, so the ratio drawn beside it is like-for-like.
# Comparing an 8-trial rung to the 39-trial control median is a cross-population
# comparison -- the exact defect this cache's own how_to_read warns about -- and
# naming the mismatch in a label is not a licence to keep making it (data owner's
# ruling, 2026-08-25). The subset convention is not guessed: the assert above
# already proves the ladder is the FIRST `DOSE_N` trials, because rung zero
# equals the correct arm's median over exactly that slice.
assert DOSE_N == 8, ("the ladder's subset size moved; the [:DOSE_N] slice below "
                     "and the assert above both depend on it", DOSE_N)
# PREFER THE OWNER'S KEY IF ONE IS EVER EMITTED, derive otherwise, and check them
# against each other when both exist. He has added `dose_control_gate_rate_median`
# and `dose_top_rung_below_own_control_x` to the emitter SOURCE but deliberately
# did not re-emit a correct cache to own two derived numbers, so this figure
# derives them today and will pick up theirs the moment a legitimate emission lands.
DOSE_CONTROL = float(np.median(GATE["uncorrected"][:DOSE_N]))
if "dose_control_gate_rate_median" in z.files:
    assert abs(DOSE_CONTROL - float(z["dose_control_gate_rate_median"])) < 1e-12, (
        "the emitted ladder control disagrees with the documented derivation")
    DOSE_CONTROL = float(z["dose_control_gate_rate_median"])
DOSE_BELOW_OWN_CONTROL_X = DOSE_CONTROL / DOSE_G[-1]
if "dose_top_rung_below_own_control_x" in z.files:
    assert abs(DOSE_BELOW_OWN_CONTROL_X
               - float(z["dose_top_rung_below_own_control_x"])) < 1e-9

# COUNTS DERIVED FROM THE PUBLISHED PER-TRIAL ARRAYS, each cross-checked against
# the cache's own published count so the derivation cannot drift from it.
DELTA = ERR["buggy"] - ERR["correct"]
assert int((DELTA > 0).sum()) == N_WORSE, ((DELTA > 0).sum(), N_WORSE)
N_NOT_WORSE = int((DELTA <= 0).sum())
assert N_NOT_WORSE == N_TRIALS - N_WORSE

# THE SUCCESSOR TO THIS FIGURE'S TRIPWIRE, and the change of shape is the point.
# The retired version asserted the DEFECT (`trial_is_disturbed` all-True), so it
# was designed to fail the moment the field was repaired -- correct as a
# scheduling device, worthless afterwards. This one asserts the INVARIANT the
# repaired field has to satisfy, so it goes on saying something forever.
#
# Three derivations of one split, which is what makes it a check rather than a
# restatement: the emitted BOOLEAN, the two emitted COUNTS, and a split derived
# here from the trial NAMES. The original bug was a name parser that agreed with
# neither the counts nor the `span` sentence one line away from it, and any of
# these three legs would have caught it. A second parser is not redundancy when
# the first parser is the thing that failed.
DISTURBED = np.asarray(z["trial_is_disturbed"], bool)
N_DISTURBED = int(z["n_trials_disturbed"])
N_UNDISTURBED = int(z["n_trials_undisturbed"])
assert N_DISTURBED + N_UNDISTURBED == N_TRIALS, (N_DISTURBED, N_UNDISTURBED)
assert int(DISTURBED.sum()) == N_DISTURBED, (int(DISTURBED.sum()), N_DISTURBED)
assert int((~DISTURBED).sum()) == N_UNDISTURBED
assert np.array_equal(DISTURBED, np.array(["undisturbed" not in t for t in TRIALS])), (
    "the disturbed flag disagrees with the trial names it is derived from. The "
    "field carried exactly this defect once (`\"disturbed\" in t` matches "
    "\"undisturbed\"), so treat a failure here as an upstream parser bug and "
    "flag it rather than working around it")
# and the `span` sentence, which is the surface that disagreed with the field for
# the whole of the field's broken life without anything noticing
assert "%d undisturbed + %d disturbed" % (N_UNDISTURBED, N_DISTURBED) in str(z["span"]), (
    "the span sentence and the disturbed counts have drifted apart again")

ORDER = np.argsort(DELTA, kind="stable")          # ordered by what the bug costs
X = np.arange(N_TRIALS)

# ── FIGURE ───────────────────────────────────────────────────────────────────
# HEIGHT IS A HARD CONSTRAINT, NOT A PREFERENCE: the four-panel version failed
# the chapter's float-size gate by 43.8 pt with its caption. The 44 pt comes out
# of LAYOUT, not out of a uniform downscale -- the smallest type on this page is
# already 6.13 pt at the include scale, so shrinking the canvas would push it
# under the 6 pt floor. The dose pair gives up the most because four points and
# a rule need far less height than 39 dumbbell columns do.
f = plt.figure(figsize=(5.5, 4.88))
gs = f.add_gridspec(
    3, 2, height_ratios=[1.72, 1.14, 1.52], width_ratios=[0.615, 0.385],
    left=0.093, right=0.985, top=0.980, bottom=0.076, hspace=0.34, wspace=0.06)
ax_a = f.add_subplot(gs[0, :])
ax_b = f.add_subplot(gs[1, :])
# THE DOSE LADDER IS A PAIR OF STACKED SUB-PANELS SHARING ONE DOSE AXIS (data
# owner's call, 2026-08-25). Four printed gate readings were the minimum honest
# fix after the `%.4f` catch; they were not the best presentation, because THE
# SHAPE IS THE CLAIM and a reader cannot see a 675x rise in four numbers they
# have to divide. A log axis makes the response legible AS a response. It also
# does something a note cannot: it physically separates the 8-trial ladder from
# the 39-trial panels above, which is a stronger guard against the
# cross-population comparison than asking a reader not to make one.
# hspace opened from 0.16: panel (c)'s rotated ylabel reaches to its own axes
# bottom, which put it beside panel (d)'s tag in the same column of figure
# space. A tag and a neighbouring panel's ylabel live in DIFFERENT axes, so
# `assert_axes_clear_of_text` cannot see the pair -- the separation has to be
# built into the layout.
gs_c = gs[2, 0].subgridspec(2, 1, height_ratios=[1.0, 1.0], hspace=0.34)
ax_c = f.add_subplot(gs_c[0, 0])
ax_d = f.add_subplot(gs_c[1, 0], sharex=ax_c)
ax_n = f.add_subplot(gs[2, 1]); ax_n.axis("off")

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")
NOTE = dict(fontsize=6.8, color=NEUTRAL_GRAY, linespacing=1.42)

# ── (a) what the bug costs ───────────────────────────────────────────────────
ec, eb, eu = (ERR["correct"][ORDER], ERR["buggy"][ORDER], ERR["uncorrected"][ORDER])
ax_a.vlines(X, ec, eb, color=tint(CORAL, 0.55), lw=1.0, zorder=2)
ax_a.plot(X, eu, "o", ms=2.6, color=NEUTRAL_GRAY, alpha=0.55, mew=0, zorder=3)
ax_a.plot(X, ec, "o", ms=3.1, color=TEAL, mew=0, zorder=5)
ax_a.plot(X, eb, "o", ms=3.4, color=CORAL, mew=0, zorder=6)
ax_a.set_yscale("log")
# LIMITS SIZED FROM WHAT HAS TO LIVE IN THE MARGINS, not from the data's own
# range: the top decade is opened for the panel note and the median column's
# header, the bottom for the left-end bracket. Both bands are then measured.
ax_a.set_ylim(0.36, 430)
ax_a.set_xlim(-1.4, N_TRIALS + 12.5)
ax_a.set_ylabel(r"attitude error (deg)", fontsize=8.4)
ax_a.set_xticks([])
ax_a.set_yticks([1, 3, 10, 30, 100])
ax_a.set_yticklabels(["1", "3", "10", "30", "100"], fontsize=7.4)
ax_a.minorticks_off()
ax_a.grid(False)
ax_a.spines["bottom"].set_visible(False)

# THE MEDIAN COLUMN, outside the data, so no horizontal rule has to cross 39
# columns of dots. ONE LINE PER LABEL: the correct and buggy medians are 0.25 of
# a decade apart, which is 12 pt on this panel, and a two-line label is 19 pt --
# a label height is a spacing constraint and it is measured, not eyeballed.
XT0, XT1, XL = N_TRIALS + 0.4, N_TRIALS + 1.5, N_TRIALS + 2.0
for arm, col, name in (("uncorrected", NEUTRAL_GRAY, "no correction"),
                       ("buggy", CORAL, "with the bug"),
                       ("correct", TEAL, "correct")):
    y = ERR_MED[arm]
    ax_a.plot([XT0, XT1], [y, y], color=col, lw=1.4, solid_capstyle="butt",
              zorder=7, clip_on=False)
    ax_a.text(XL, y, f"{name} {y:.2f}", color=col, fontsize=6.6,
              va="center", ha="left")
# the column header sits ABOVE its own top label rather than on the note's
# line: two unrelated phrases 3 pt apart on one line read as one phrase, and no
# overlap check will ever say so.
ax_a.text(XT0, 62, "medians (deg)", color=INK, fontsize=6.6, va="center",
          ha="left", style="italic")

# the left end of the ordering, bracketed rather than pointed at with a leader
ax_a.plot([-0.45, 1.45], [0.50, 0.50], color=NEUTRAL_GRAY, lw=0.7,
          solid_capstyle="butt", zorder=4)
for _x in (-0.45, 1.45):
    ax_a.plot([_x, _x], [0.50, 0.585], color=NEUTRAL_GRAY, lw=0.7, zorder=4)
ax_a.text(2.1, 0.50, f"the {N_NOT_WORSE} trials where the bug is not worse",
          fontsize=6.6, color=NEUTRAL_GRAY, ha="left", va="center")

ax_a.text(0.012, 0.985,
          f"the bug costs a median {DELTA_MED:.3f} deg, and costs something on "
          f"{N_WORSE} of {N_TRIALS} trials\n"
          r"(sign test $p = 2.8\times10^{-9}$)",
          transform=ax_a.transAxes, ha="left", va="top", **NOTE)
ax_a.text(-0.088, 1.02, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# ── (b) what the detector reads ──────────────────────────────────────────────
gc, gb, gu = (GATE["correct"][ORDER], GATE["buggy"][ORDER], GATE["uncorrected"][ORDER])
ax_b.plot(X, gu, "o", ms=2.6, color=NEUTRAL_GRAY, alpha=0.55, mew=0, zorder=3)
ax_b.plot(X, gc, "o", ms=3.6, color=TEAL, mew=0, zorder=5)
ax_b.plot(X, gb, "o", ms=2.0, color=CORAL, mew=0, zorder=6)
ax_b.set_ylim(-0.04, 1.16)
ax_b.set_xlim(-1.4, N_TRIALS + 12.5)
ax_b.set_ylabel("truth-free\ngate rate", fontsize=8.4)
ax_b.set_xlabel(r"the %d BROAD trials, ordered by what the bug costs them (panel a)"
                % N_TRIALS, fontsize=7.6)
ax_b.set_xticks([])
ax_b.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8])
ax_b.tick_params(labelsize=7.4)
ax_b.grid(False)
ax_b.spines["bottom"].set_visible(False)

ax_b.plot([XT0, XT1], [GATE_MED["uncorrected"]] * 2, color=NEUTRAL_GRAY, lw=1.4,
          solid_capstyle="butt", zorder=7, clip_on=False)
ax_b.text(XL, GATE_MED["uncorrected"], "no correction %.3f" % GATE_MED["uncorrected"],
          color=NEUTRAL_GRAY, fontsize=6.6, va="center", ha="left")
# NO TICK FOR THE CORRECTED PAIR, deliberately. Panel (a)'s margin ticks each
# mark ONE distinguishable position; here the two medians are 5.3e-5 and 1.4e-4,
# which are the same pixel on a 0-to-1.16 axis, so a single tick would appear to
# belong to whichever label it happened to sit beside -- it did, and it read as
# the buggy arm's. The asymmetry with the control's tick is the honest one: the
# control's median IS a place on this axis and these two are not.
# TWO MEDIANS, NEVER ONE SHARED VALUE (Sable, data owner, 2026-08-25). This
# label used to name no number at all, which read as a claim that the two arms
# COINCIDE -- and that is the same false identity their emitter's `%.4f` print
# manufactured between 5.32e-5 and 1.41e-4, arriving one level down as a picture
# instead of a number. They differ by 2.65x and the panel now says so.
# ⚠⚠ TWO text() CALLS, ONE PER ARM, IN THE ARM'S OWN COLOUR. These were emitted
# as ONE two-line text in TEAL, so "with the bug" printed in the CORRECT arm's
# colour while panel (a) 20 mm above printed the same phrase in coral. THAT IS
# THE BANNED SHARED-VALUE IDENTITY IN ITS VISUAL FORM: I split the NUMBERS to
# obey the retraction and then fused the two arms again in the ink. Same defect
# class as the panel's original no-number version, one layer further in.
# A per-arm quantity is drawn in the arm's colour, always, including in a label.
for _y, _arm, _col in ((0.185, "correct", TEAL), (0.030, "with the bug", CORAL)):
    _key = "correct" if _arm == "correct" else "buggy"
    ax_b.text(XL, _y, "%s %s" % (_arm, _sci_tex(GATE_MED[_key])),
              color=_col, fontsize=6.6, va="center", ha="left")

# ⚠ "PER TRIAL" IS LOAD-BEARING NOW THAT BOTH MEDIANS ARE ON THE PAGE, and it
# was ambiguous before. `detector_gate_rate_delta_abs_median` is the median of
# the per-trial |differences| (6.93e-5); the DIFFERENCE OF THE TWO MEDIANS is
# 8.76e-5. A reader who subtracts the two labels above and expects the number
# below would find an 8.8-vs-6.9 mismatch and conclude the figure is wrong.
# Two medians and a median difference are different quantities, so the figure
# names which one it is printing rather than leaving the arithmetic inviting.
# Two-line header stays above the highest visible gray control point.
ax_b.text(0.012, 0.985,
          "buggy lies inside correct: median per-trial difference " + DET_ABS_MED_TEX
          + ";\n" + r"its sign is a coin flip ($p = %.2f$)." % DET_SIGN_P,
          transform=ax_b.transAxes, ha="left", va="top", **NOTE)
ax_b.text(-0.088, 1.02, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

# ── (c) the dose ladder: what the bug costs ──────────────────────────────────
ax_c.plot(DOSE_X, DOSE_Y, "-o", color=CORAL, lw=1.9, ms=4.2, mew=0, zorder=6,
          solid_capstyle="round")
for xx, yy in zip(DOSE_X, DOSE_Y):
    ax_c.annotate(f"{yy:.2f}", (xx, yy), textcoords="offset points",
                  xytext=(-1.5, 5.5), fontsize=6.6, color=CORAL, ha="center")
ax_c.set_xlim(-0.58, 4.02)
ax_c.set_ylim(0.9, 7.6)
ax_c.set_yticks([2, 4, 6])
ax_c.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_c.tick_params(axis="x", labelbottom=False)
ax_c.set_ylabel("error (deg)", fontsize=8.0)
ax_c.grid(False)
ax_c.text(0.035, 0.96,
          r"%d-trial ladder (a and b are %d)" % (DOSE_N, N_TRIALS),
          transform=ax_c.transAxes, ha="left", va="top", **NOTE)
ax_c.text(-0.145, 1.03, "(c)", transform=ax_c.transAxes, va="bottom", **TAG)

# ── (d) the same ladder, as the DETECTOR sees it ─────────────────────────────
# LOG AXIS, because the claim is the SHAPE. On a linear axis these four rungs
# are four points on the floor; the response only becomes visible as a response
# against a decade grid. The control is drawn as a scaffold rule so the gap is
# a distance on the page rather than a ratio the reader has to compute -- and it
# is LABELLED WITH ITS OWN CENSUS, because it is panel (b)'s 39-trial median
# sitting on an 8-trial panel. Naming the census beats hiding the comparison.
ax_d.plot(DOSE_X, DOSE_G, "-o", color=SLATE, lw=1.9, ms=4.2, mew=0, zorder=6,
          solid_capstyle="round")
ax_d.set_yscale("log")
ax_d.set_ylim(3.2e-6, 6.0)
ax_d.set_xlim(-0.58, 4.02)
# THE RULE SITS AT THE LADDER'S OWN CONTROL, not at panel (b)'s. A rule is a
# comparison the eye makes automatically, so drawing panel (b)'s 39-trial median
# here would make the cross-population comparison the reader's default reading.
# ITS VALUE IS NOT PRINTED: a ratio does not require its denominator on the page
# (the owner's argument, and it dissolves my objection that a second control
# number would fight panel (b)'s 0.350). The number lives in the sidecar.
ax_d.axhline(DOSE_CONTROL, color=NEUTRAL_GRAY, lw=0.9, ls=(0, (4, 2)),
             alpha=0.9, zorder=2)
ax_d.set_xticks(list(DOSE_X))
ax_d.set_xticklabels([f"{v:.2f}" for v in DOSE_X], fontsize=7.2)
ax_d.set_yticks([1e-5, 1e-3, 1e-1])
ax_d.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_d.minorticks_off()
ax_d.set_xlabel(r"residual left by the bug, $\|(A^{-1}-I)b\|$ ($\mu$T)", fontsize=7.8)
ax_d.set_ylabel("detector\ngate rate", fontsize=8.0)
ax_d.grid(False)

ax_d.annotate(_sci_tex(DOSE_G[0]), (DOSE_X[0], DOSE_G[0]),
              textcoords="offset points", xytext=(2, 6.0), fontsize=6.4,
              color=SLATE, ha="left", va="bottom")
# ⚠ BELOW THE POINT, NOT ABOVE IT. Set above, this number's SUPERSCRIPT was
# struck through by the dashed control rule -- and because that rule is
# deliberately unlabelled, a number touching it reads AS its label, which
# inverts the caption's "never approaches the dashed rule". The note-vs-rule
# collision two lines down was fixed earlier and this number was never
# re-checked: CHECK WHAT THE REPAIR COST, every time.
ax_d.annotate(_sci_tex(DOSE_G[-1]), (DOSE_X[-1], DOSE_G[-1]),
              textcoords="offset points", xytext=(-3, -7.0), fontsize=6.4,
              color=SLATE, ha="right", va="top")
# THE CONTROL RULE OWNS THE TOP OF THIS PANEL and the note owns the band between
# the rule and the curve. They were both parked at the top in the first draft and
# printed straight through each other.
ax_d.text(4.02, DOSE_CONTROL * 1.9,
          r"the ladder's own control, its %d trials" % DOSE_N,
          fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="bottom")
# NO RATIO PRINTED. The rule already IS the comparison -- that is the whole
# argument for drawing it -- so printing "59x" beside it states in text what the
# reader can read off the page, which is the thing a rule was chosen to avoid.
# My own banked principle ("a reference drawn as a rule beats a ratio printed as
# text: same information, no arithmetic") applies to my own panel, and the data
# owner asked for no ratio twice. The number lives in the sidecar.
ax_d.text(0.035, 0.60,
          "rises %.0f-fold and never reaches it" % (DOSE_G[-1] / DOSE_G[0]),
          transform=ax_d.transAxes, ha="left", va="top", **NOTE)
ax_d.text(-0.145, 1.03, "(d)", transform=ax_d.transAxes, va="bottom", **TAG)

# ── the algebra the dose axis rests on ───────────────────────────────────────
ax_n.set_xlim(0, 1); ax_n.set_ylim(0, 1)
ax_n.add_patch(plt.Rectangle(
    (0.055, 0.055), 0.93, 0.90, transform=ax_n.transAxes,
    facecolor=tint(NEUTRAL_GRAY, 0.93), edgecolor="none", zorder=0))
ax_n.text(0.105, 0.885,
          "One pair of parentheses.\n"
          r"Shipped: $A^{-1}(m-b)$." "\n"
          r"Seeded: $A^{-1}m-b$." "\n"
          r"They differ by exactly $(A^{-1}-I)\,b$," "\n"
          r"here $%.2f$ $\mu$T, and the measured" "\n"
          r"difference matches that algebra." "\n\n"
          r"Rung zero is the first %s trials only," "\n"
          r"where the two paths are identical:" "\n"
          r"not comparable with (a)'s medians."
          % (RESID_NORM, DOSE_N),
          transform=ax_n.transAxes, ha="left", va="top",
          fontsize=6.7, color=NEUTRAL_GRAY, linespacing=1.44)

# GRID LAST, AND CUT AROUND EVERY LABEL. The right-hand median column and the
# panel notes both sit inside the data limits, so a plain `grid(axis="y")` runs
# straight through them -- the exact defect `grid_around` exists to kill.
# ⚠ THE MARGIN COLUMN IS EXCLUDED FROM THE GRID AS ONE BLOCK. Cut label by
# label, each rule resumed in the gap to the RIGHT of its own label and left a
# short stub floating at the panel edge -- foreign ink again, just a small piece
# of it. The gridlines belong to the DATA span; the median column is annotation,
# so the whole column is handed to `boxes` and the rules simply end where the
# data does.
def _margin_box(ax):
    lo, hi = ax.get_ylim()
    x0 = ax.transData.transform((XT0 - 0.6, min(lo, hi)))[0]
    x1 = ax.transData.transform((ax.get_xlim()[1], min(lo, hi)))[0]
    y0 = ax.transData.transform((XT0, min(lo, hi)))[1]
    y1 = ax.transData.transform((XT0, max(lo, hi)))[1]
    from matplotlib.transforms import Bbox
    return Bbox([[x0, min(y0, y1)], [x1, max(y0, y1)]])


grid_around(ax_a, [1, 3, 10, 30, 100], axis="y", merge_pt=7,
            boxes=(_margin_box(ax_a),))
grid_around(ax_b, [0.0, 0.2, 0.4, 0.6, 0.8], axis="y", merge_pt=7,
            boxes=(_margin_box(ax_b),))
grid_around(ax_c, [2, 4, 6], axis="y", merge_pt=7)

for _ax, _n in ((ax_a, "calbug (a)"), (ax_b, "calbug (b)"), (ax_c, "calbug (c)")):
    assert_grid_clear_of_text(_ax, name=_n)

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
CAPTION_PROPOSAL = (
    r"A magnetometer correction with its hard-iron subtraction and its soft-iron "
    r"matrix in the wrong order, seeded into a sandbox copy of the path and run "
    r"over all %d trials of the BROAD recordings~\cite{laidig2021broad}. "
    r"\textbf{(a)} Three arms per trial, ordered by what the bug costs: the "
    r"uncorrected stream (median %.2f deg), the shipped correction "
    r"$\mat{A}_\mathrm{soft}^{-1}(\tilde{\vect{m}} - \vect{b}_\mathrm{hard})$ "
    r"(%.2f deg) and the seeded "
    r"$\mat{A}_\mathrm{soft}^{-1}\tilde{\vect{m}} - \vect{b}_\mathrm{hard}$ "
    r"(%.2f deg). The bug costs a median "
    r"%.3f deg of attitude and costs something on %d of the %d trials, a sign "
    r"test at $p = 2.8\times10^{-9}$. \textbf{(b)} The truth-free field-norm "
    r"detector on the same trials. It is not asleep: it reads the uncorrected "
    r"control at a median %.3f and reads the real magnetic disturbance of the "
    r"attached-magnet trials in both corrected arms. It simply cannot separate "
    r"the buggy correction from the correct one. Their medians are %s and %s, "
    r"which are not the same number and are not evidence of separation either: "
    r"\emph{per trial} the two differ by a median of %s, and the sign of that "
    r"difference is a coin flip ($p = %.2f$). "
    r"\textbf{(c)} and \textbf{(d)} The same defect at four hard-iron scales, "
    r"over the first %d trials only and drawn on their own axes so the ladder is "
    r"not read against the panels above: the residual grows, the error follows it "
    r"from %.2f to %.2f deg, and the detector does respond, its reading climbing "
    r"about %.0f-fold, on a logarithmic axis where that response is legible as a "
    r"response. It never approaches the dashed rule, which is the uncorrected control "
    r"measured over the ladder's own %d trials, so the gap the eye reads is like for "
    r"like rather than a comparison across two populations. That gap, rather than a flat line, "
    r"is the sense in which this defect is invisible to a fleet. The recordings and their optical truth are real and the "
    r"distortion is injected from a documented model. The attitude error is "
    r"measured raw, with no heading alignment, so these degrees are not "
    r"comparable with the aligned figures of \cref{ch:attitude-filters}."
    % (N_TRIALS, ERR_MED["uncorrected"], ERR_MED["correct"], ERR_MED["buggy"],
       DELTA_MED, N_WORSE, N_TRIALS, GATE_MED["uncorrected"],
       _sci_tex(GATE_MED["correct"]), _sci_tex(GATE_MED["buggy"]),
       DET_ABS_MED_TEX, DET_SIGN_P,
       DOSE_N, DOSE_Y[0], DOSE_Y[-1],
       DOSE_G[-1] / DOSE_G[0], DOSE_N))

ALT_TEXT_PROPOSAL = (
    "Four panels. The upper two share one horizontal axis of thirty-nine trials, "
    "ordered by how much a seeded calibration bug costs each one; the lower two "
    "share a separate dose axis over eight trials. The first panel "
    "plots attitude error on a logarithmic scale with three dots per trial: a "
    "gray dot high up for the uncorrected stream, and a teal and a coral dot "
    "close together far below for the correct and buggy corrections, joined by a "
    "short vertical line whose length is the bug's cost. A column of medians at "
    "the right reads twenty-six point six five degrees uncorrected, four point "
    "five eight with the bug and two point five eight correct. Two trials at the "
    "far left have no cost and are labelled. The second panel plots the "
    "truth-free field-norm gate rate for the same three arms on a linear axis "
    "from zero to about one. The gray uncorrected dots are scattered high "
    "across the panel with a median of zero point three five zero; the teal and "
    "coral dots lie on top of one another along the bottom, rising together only "
    "on the handful of trials with a real magnet attached. Their medians are "
    "printed separately as five point three times ten to the minus five for the "
    "correct arm and one point four times ten to the minus four for the buggy "
    "one, and a note records that per trial the two differ by a median of six "
    "point nine times ten to the minus five with the sign of that difference at "
    "chance. The lower pair plots the same defect at four hard-iron scales, "
    "labelled on its face as an eight-trial ladder. The upper of the pair plots attitude "
    "error rising from one point seven nine to five point five three degrees. "
    "The lower plots the detector gate rate for the same four rungs on a "
    "logarithmic axis, climbing from nine point five times ten to the minus six "
    "to six point four times ten to the minus three, a six hundred and "
    "seventy-five fold rise that never reaches a dashed horizontal rule marking "
    "the uncorrected control measured over the ladder's own eight trials. A "
    "note at the right gives the algebra: the shipped path and the seeded path "
    "differ by exactly A inverse minus I times b.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real-carrier-synthetic-insult",
        "dataset": "BROAD (Laidig et al. 2021), all 39 trials; optical "
                   "quaternion truth held by the grader only",
        "version": "book/code/ch13/13_calibration_bug.py",
        "license": "CC-BY-4.0 (BROAD); MIT for this repository's own code",
        "cached_array": "book/figures/data/13_calibration_bug.npz",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "trials, {correct,buggy,uncorrected}__{err_p50_deg,gate_rate}, "
                     "headline__{correct,buggy,uncorrected}__{err_p50_deg,gate_rate}_median, "
                     "headline__err_delta_p50_deg_median, headline__n_trials, "
                     "headline__n_trials_where_bug_is_worse, "
                     "headline__accuracy_sign_test_p, headline__detector_sign_test_p, "
                     "headline__detector_gate_rate_delta_abs_median/_max, "
                     "headline__detector_separates_better_than_chance, "
                     "dose_scales, dose_predicted_residual_norm_uT, "
                     "dose_buggy_err_p50_deg, dose_buggy_gate_rate, dose_n_trials, "
                     "predicted_residual_uT, measured_residual_uT, "
                     "residual_algebra_matches, dose_is_monotone, dose_zero_is_identity",
        "note": (
            "⚠⚠ THE 22-OF-39 COUNT IS NOT ON THIS PAGE AND MUST NOT REACH THE "
            "CAPTION. The cache's how_to_read forbids reading "
            "`headline__n_trials_where_detector_separates` as partial detection "
            "in capitals: it is chance (sign test p = 0.5224) and is published "
            "only so the test beside it has something to correct. The panel and "
            "the proposed caption carry the sign test and the median absolute "
            "gate-rate difference instead. "
            "THE NOMINAL WILCOXON p ON THE GATE RATE (%.4f) IS DELIBERATELY "
            "WITHHELD FROM THE PAGE: the cache calls it a trap, because it says "
            "a paired difference of %.1e is detectable in a sample of 39, not "
            "that a fleet threshold could act on it. Offered here for the "
            "caption owner rather than drawn. The accuracy Wilcoxon is %.2e and "
            "is not withheld for any reason but space. "
            "POPULATION SPLIT DRAWN ON THE FACE OF THE FIGURE: panels (a) and "
            "(b) are the 39-trial population, panel (c) is the dose ladder's "
            "own %d-trial span, and the two are NOT comparable. The script "
            "asserts the identity that proves it -- rung zero equals the median "
            "of the CORRECT arm over the ladder's first %d trials, to 1e-9 -- "
            "which confirms `dose_zero_is_identity` and the population in one "
            "check. "
            "UPSTREAM DEFECT FOUND HERE AND NOW CLOSED: `trial_is_disturbed` "
            "was emitted True on all 39 trials, because the producer tested "
            "`\"disturbed\" in t` and \"undisturbed\" contains that substring, "
            "while the cache's own span sentence said 23 + 16 one line away. "
            "Fixed upstream at cache commit a1779d6, which also added "
            "`n_trials_disturbed` and `n_trials_undisturbed`. Verified here "
            "key-by-key against the pre-fix cache: 52 shared keys, 2 added, 0 "
            "removed, and ONLY `git_commit` and `trial_is_disturbed` moved -- "
            "zero numeric keys changed, so this render is unaffected and no "
            "published number moves. The field now reads %d disturbed / %d "
            "undisturbed and agrees with a split derived independently from the "
            "trial names on all 39. THE TRIPWIRE THAT SCHEDULED THIS IS RETIRED "
            "AND REPLACED RATHER THAN DELETED: the old assert held the DEFECT "
            "and was built to fail once the field was repaired; the standing one "
            "holds the SPLIT, cross-checking the boolean, the two counts, a "
            "name-derived split and the span sentence, so it goes on saying "
            "something now that the bug is gone. The figure still does not split "
            "by disturbance -- these panels argue about a seeded defect and its "
            "detector, and a second population cut is a different figure. "
            "TWO MEDIANS FOR THE CORRECTED PAIR, NEVER ONE SHARED VALUE "
            "(data owner, 2026-08-25). His emitter's `%%.4f` console format "
            "printed correct 5.321e-5 and buggy 1.409e-4 as the same `0.0001` "
            "and that false pair reached the published `how_to_read`; a "
            "fixed-decimal print format manufactured an identity between two "
            "numbers 2.65x apart. THIS PANEL CARRIED THE SAME DEFECT AS A "
            "PICTURE: it named no number and said the arms are drawn one inside "
            "the other, which reads as a claim that they coincide. Both medians "
            "are now printed (%s and %s) and no shared value appears anywhere. "
            "⚠ AND THE NOTE NOW SAYS 'PER TRIAL', which is load-bearing once "
            "two medians are on the page: "
            "`detector_gate_rate_delta_abs_median` is the median of the "
            "per-trial absolute differences (6.93e-5), whereas the DIFFERENCE "
            "OF THE TWO MEDIANS is 8.76e-5 -- a reader who subtracted the two "
            "printed labels and expected the printed difference would find an "
            "8.8-vs-6.9 mismatch and conclude the figure was wrong. THE "
            "CORRECTED PAIR ALSO LOST ITS MARGIN TICK: panel (a)'s ticks each "
            "mark one distinguishable position, but 5.3e-5 and 1.4e-4 are the "
            "same pixel on a 0-to-1.16 axis, so a single tick appeared to "
            "belong to whichever label sat beside it (it read as the buggy "
            "arm's). The asymmetry with the control's tick is the honest one. "
            "A RE-EMIT OF THIS CACHE IS PENDING at the time of this render "
            "(the owner is correcting `how_to_read`'s false pair); it is "
            "TEXT-ONLY, nothing this figure reads changes, and the figure will "
            "be re-rendered to re-stamp `cache_git_commit_drawn_from`. "
            "THE DOSE LADDER IS NOW A PAIR, (c) error and (d) detector, sharing one dose axis, on the data owner's call: four printed gate readings were the minimum honest fix after the format catch, but THE SHAPE IS THE CLAIM and a 675x rise across four rungs is not legible as four numbers a reader has to divide. (d) is LOG-SCALED and carries the uncorrected control as a rule, so the gap is a distance on the page rather than a ratio to compute, and the argument sharpens from 'the detector is blind' to 'the detector responds to dose and never approaches what a threshold could act on'. ⚠ THE POPULATIONS ARE NAMED ON THE PANELS THEMSELVES rather than in a note: (c) is tagged an 8-trial ladder and (d)'s rule is the control over the LADDER'S OWN trials, tagged as such. Putting the ladder on its own axes is a stronger guard than asking a reader not to compare. THE RULE IN (d) IS THE LADDER'S OWN CONTROL, NOT PANEL (b)'s, AND THAT REVERSES AN EARLIER CHOICE OF MINE. I had drawn panel (b)'s 39-trial median and merely NAMED the mismatch in the label, reasoning that a second control value would fight panel (b)'s published 0.350. The data owner overruled it and the argument is decisive: A RATIO DOES NOT REQUIRE ITS DENOMINATOR ON THE PAGE. The rule now sits at the control median over the ladder's own trials and NEITHER its value NOR the ratio is printed: the rule IS the comparison, which is the whole argument for drawing one, so printing the ratio beside it would state in text what the reader can read off the page. 0.350 stays the single control VALUE on the page, in panel (b) where it belongs. Both ratios are in params.dose_control_decision. ⚠ TWO OWNER RULINGS CROSSED HERE and the resolution is recorded because neither is simply discarded: they first ruled USE THE LIKE-FOR-LIKE CONTROL AND PRINT 59x, then on seeing the redesign ruled USE THE SUB-PANEL AND PRINT NO RATIO, adding that the first answer was right for the question as posed and the redesign changed the question. The drawn state honours the binding constraint of each -- like-for-like arithmetic from the first, no printed ratio from the second -- and drops only the part each made redundant in the other. Both ratios support the identical claim, so the correct one was free -- and naming a cross-population comparison in a label is not a licence to keep making it. A RULE IS A COMPARISON THE EYE MAKES AUTOMATICALLY, so the population it is drawn at IS the reader's default reading. Numbers and both ratios in params.dose_control_decision. The owner added `dose_control_gate_rate_median` and `dose_top_rung_below_own_control_x` to the emitter SOURCE without re-emitting a correct cache; this script prefers those keys if they ever appear, derives them otherwise, and asserts the two agree when both exist. THE ERROR METRIC IS RAW, NOT HEADING-ALIGNED, on the cache's "
            "instruction, so the degrees here are NOT comparable with Ch3's or "
            "Ch11's aligned numbers; the proposed caption says so."
            % (DET_WILCOXON_P, DET_ABS_MED, ACC_WILCOXON_P, DOSE_N, DOSE_N,
               N_DISTURBED, N_UNDISTURBED,
               _sci_tex(GATE_MED["correct"]), _sci_tex(GATE_MED["buggy"]))),
    },
    seed=SEED,
    params={
        "trial_order": "ascending buggy minus correct error; the two "
                       "non-positive trials land at the left end and are labelled",
        "arms_drawn": ["uncorrected (control)", "correct (shipped)", "buggy (seeded)"],
        "err_medians_deg": {k: round(v, 4) for k, v in ERR_MED.items()},
        "gate_medians": {k: float(f"{v:.6g}") for k, v in GATE_MED.items()},
        "err_delta_p50_deg_median": DELTA_MED,
        "n_trials_where_bug_is_worse": N_WORSE,
        "n_trials_where_bug_is_not_worse": N_NOT_WORSE,
        "accuracy_sign_test_p": ACC_SIGN_P,
        "detector_sign_test_p": DET_SIGN_P,
        "detector_gate_rate_delta_abs_median": DET_ABS_MED,
        "detector_gate_rate_delta_abs_max": DET_ABS_MAX,
        "detector_wilcoxon_p_withheld_from_page": DET_WILCOXON_P,
        "dose_residual_norm_uT": [float(v) for v in DOSE_X],
        "dose_err_p50_deg": [float(v) for v in DOSE_Y],
        "dose_gate_rate": [float(v) for v in DOSE_G],
        "dose_n_trials": DOSE_N,
        "dose_control_decision": {
            "rule_drawn_at": DOSE_CONTROL,
            "basis": "median of uncorrected__gate_rate over the ladder's "
                     "own first %d trials" % DOSE_N,
            "top_rung_below_own_control_x": DOSE_BELOW_OWN_CONTROL_X,
            "top_rung_below_39_trial_control_x":
                GATE_MED["uncorrected"] / DOSE_G[-1],
            "value_printed_on_page": False,
            "why": "a ratio does not require its denominator on the page; "
                   "0.350 stays the single control value, in panel (b)",
        },
        "predicted_residual_uT": [float(v) for v in RESID],
        "derivations_on_this_page": [
            "the count of trials where the bug is NOT worse (2), taken over the "
            "published per-trial arrays and cross-checked against the cache's "
            "own headline__n_trials_where_bug_is_worse",
            "the trial ORDER, which is a sort of a published per-trial "
            "difference and carries no new quantity",
        ],
        "asserts": [
            "residual_algebra_matches is True, or the figure refuses to draw",
            "predicted and measured residual agree to 1e-9",
            "accuracy_cost_is_real is True",
            "detector_separates_better_than_chance is False (the argument)",
            "dose_is_monotone and dose_zero_is_identity are True",
            "uncorrected > buggy > correct on the error medians (a direction)",
            "the uncorrected gate median exceeds both corrected ones by 100x",
            "dose rung zero equals the median of the CORRECT arm over the "
            "ladder's first 8 trials to 1e-9",
            "the derived worse-count equals headline__n_trials_where_bug_is_worse",
            "the disturbed split agrees FOUR ways: the emitted boolean, the two "
            "emitted counts, a split derived here from the trial names, and the "
            "span sentence (the surface that disagreed with the field for the "
            "whole of the field's broken life without anything noticing)",
        ],
        "flags_to_cache_owner": [
            "CLOSED 2026-08-25 at cache commit a1779d6: trial_is_disturbed was "
            "all-True on 39 trials (substring bug -- \"undisturbed\" contains "
            "\"disturbed\"). Nothing published depended on it and no number "
            "moved; verified key-by-key against the pre-fix cache (52 shared, 2 "
            "added, 0 removed, only git_commit and the flag itself changed).",
        ],
        "disturbed_split": {"disturbed": N_DISTURBED,
                            "undisturbed": N_UNDISTURBED,
                            "read_by_this_figure": False},
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
