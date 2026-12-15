"""Figure: a correct algorithm that does not work here, and the reason it cannot.

VISUALIZE-ONLY. Reads `book/figures/data/13_lever_arm.npz` and computes nothing
the cache publishes. Two counts are taken over published per-run arrays and are
visible on the page as the thing they count; everything else is a cache scalar.

WHAT IT ARGUES (one thing): the loop's proposal -- recover the forgotten lever
arm from the innovation sequence the filter already logs -- is right as algebra
and loses to leaving the parameter at zero, and the reason is ABSORPTION: the
filter has no state for a persistent offset, so it swallows one, and the
innovation the fit reads carries only the residue. The deliverable is therefore
an ARCHITECTURAL fix (estimate the lever arm in the state) and not a bigger
dataset.

⚠ THIS FIGURE USED TO SHIP A REQUIREMENT -- 4,059 fixes, 1.13 h at 1 Hz -- as
the useful output of the failure. The cache RETRACTED it: that number assumed a
noise-limited estimator and the estimator is absorption-limited, so the error
has a floor no fix count goes below. It is off the page deliberately. See the
sidecar's `thesis_change_2026-08-25`.

  (a) THE PARAMETER. Each run's estimate is scored by its distance from the
      injected lever arm, against the one number that decides the verdict: the
      lever arm's own norm, 0.48 m, which is exactly what assuming zero costs.
      Six of the eight estimates are further from the truth than zero is. The
      panel then says why more data does not help -- the absorption fraction
      and the error floor it implies -- and scores each body-frame axis against
      the cost of assuming zero FOR THAT AXIS, which is the only comparison the
      cache permits. One axis of three beats it, not two.
  (b) THE USER. The same eight runs end to end, under the three filter
      configurations, on Ch10's own warm-span median horizontal error. This
      panel exists to stop the one misreading the cache warns about in capitals:
      the pooled median does improve, and it is not a win. Drawn per run, four
      seeds get better and four get worse, and the ORACLE -- fed the injected
      value, so its number is an identity and not a result -- shows there was
      0.046 m to win against an error floor near 0.83 m.

⚠ TWO THINGS THE CACHE PUBLISHES AND THIS FIGURE DELIBERATELY DOES NOT DRAW,
each recorded here with its reason rather than silently omitted:

  `headline__captured_fraction` (0.816). The cache: "DO NOT READ ... AS A WIN.
  The fraction is large because the denominator is tiny." A figure that printed
  0.82 beside a negative verdict would be asking the caption to argue the reader
  out of the number. Panel (b) draws the two metres it is a ratio of instead.

  `est_predicted_sigma_l_m` (0.229 m) IS NOT ON PANEL (a) IN ANY FORM, and the
  reason is a units trap rather than a policy. It is a PER-AXIS one-sigma
  precision; panel (a)'s axis is the norm of a three-vector error, and for
  per-axis sigma s the expected norm is about 1.6 s, not s. A horizontal rule at
  0.23 on a norm axis would invite the reader to conclude the fit missed its own
  precision by 2.9x when the honest factor is nearer 1.8; a text line naming it
  "per axis" was tried and did not fit the panel without landing on a datum. It
  is in this sidecar and in the proposed caption, where the sentence has room to
  say which quantity it is about.

  `est_stacked_rotation_condition_number` is 1.0 on every run and is NOT drawn
  at all: the cache says in capitals that it is 1.0 BY CONSTRUCTION (a stack of
  rotation matrices has A^T A = m I) and is not a health signal. It is asserted
  here so that the reason it is missing from the page is recorded in code.

LAYOUT PLAN (canvas 5.5 x 2.75 in, page scale 1.0 at \\linewidth):
  (a) left 0.55 : eight run dots on a metres axis; a coral scaffold rule at the
      lever arm's own norm with the region ABOVE it tinted, so "worse than
      assuming zero" is a place on the panel rather than a sentence; the median
      as a short bar; the requirement note in a top band opened for it; the
      per-axis medians in the clear band below all eight dots.
  (b) right 0.45: a three-column slopegraph, one thin line per seed, the three
      published medians as heavy dots with direct labels. Column names under the
      axis; no legend.
  Z-ORDER: tint band at the bottom, scaffold rules above it, run lines above
  those, medians and labels on top.

Run:  python3 book/figures/13_leverarm.py
"""
import re as _re
import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text,
                       words_for_number)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_leverarm"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_lever_arm.npz", allow_pickle=True)

SEEDS = np.asarray(z["seeds"], int)
N_RUNS = int(z["headline__n_runs"])
TRUE_L = np.asarray(z["true_lever_arm_m"], float)
TRUE_NORM = float(z["true_lever_arm_norm_m"])
EST_ERR = np.asarray(z["est_lever_arm_err_m"], float)
EST_ERR_MED = float(z["headline__est_lever_arm_err_m_median"])
EST_ERR_MAX = float(z["headline__est_lever_arm_err_m_max"])
# ⚠ BODY-FRAME FRD, NOT NED. The cache used to publish these under
# north/east/down beside a body-frame truth and now publishes them under their
# real names; the figure printed the wrong frame for as long as the cache did.
# Kalman caught it. The names are read from the cache's own key spelling.
AX_NAMES = ("forward", "right", "down")
ERR_AX = tuple(float(z[f"headline__est_err_body_{a}_m_median"]) for a in AX_NAMES)
BEATS_AX = tuple(bool(z[f"headline__est_beats_zero_body_{a}"]) for a in AX_NAMES)
# each axis is judged against the cost of assuming zero FOR THAT AXIS, which is
# that axis's own truth component -- never against the norm and never against
# another axis. The cache calls that comparison the mistake, in capitals.
TRUE_AX = tuple(abs(float(v)) for v in np.asarray(z["true_lever_arm_m"], float))
assert len(TRUE_AX) == 3
# the published verdict and the comparison the panel draws must agree, or the
# panel is drawing a different claim from the one the cache publishes.
for _n, _e, _t, _b in zip(AX_NAMES, ERR_AX, TRUE_AX, BEATS_AX):
    assert (_e < _t) == _b, (_n, _e, _t, _b)
N_AX_BEAT = sum(BEATS_AX)
assert N_AX_BEAT == 1, BEATS_AX   # "ONE axis of three beats assuming zero"

SNR = float(z["headline__snr_lever_over_innov"])
INNOV = float(z["headline__est_innov_norm_median_m"])
SIGMA_L = float(z["headline__est_predicted_sigma_l_m"])
# ⚠ THE REQUIREMENT THIS FIGURE USED TO SHIP IS RETRACTED BY THE CACHE. It
# published 4,059 fixes / 1.13 h at 1 Hz to reach ten per cent, computed as
# sigma/sqrt(m) on the assumption the estimator was NOISE-limited. It is not:
# the filter has no state for a persistent offset and ABSORBS it, so the
# innovation is a post-absorption residual, the fit converges to alpha*l rather
# than l, and the error has a FLOOR that no number of fixes goes below. The
# keys below replace the two requirement keys, which are still in the cache and
# are deliberately NOT read here. MORE DATA CANNOT FIX THIS.
ALPHA = float(z["headline__absorption_alpha_median"])
ALPHA_MIN = float(z["headline__absorption_alpha_min"])
ALPHA_MAX = float(z["headline__absorption_alpha_max"])
ALPHA_UNSTABLE = bool(z["headline__absorption_alpha_sign_unstable"])
FLOOR = float(z["headline__absorption_floor_m"])
# the floor is a PER-SEED quantity and the median alone invites "maybe a luckier
# seed clears it". The cache now answers that directly, so the caption answers
# it too rather than leaving the reader to wonder.
FLOOR_MIN = float(z["headline__absorption_floor_min_m"])
FLOOR_MAX = float(z["headline__absorption_floor_max_m"])
BEST_SEED_OVER_TARGET = float(z["headline__best_seed_floor_over_target_x"])
TEN_PCT_ANY_SEED = bool(z["headline__ten_pct_reachable_on_any_seed"])
assert not TEN_PCT_ANY_SEED, "reachable on some seed -- REDRAW, do not re-render"
assert BEST_SEED_OVER_TARGET > 1.0, BEST_SEED_OVER_TARGET
TEN_PCT_REACHABLE = bool(z["headline__ten_pct_reachable_at_any_fix_count"])
# the tripwire is the INVARIANT, not the value: if a later re-emission finds the
# requirement reachable after all, this figure's whole thesis changes and it
# must not silently keep printing "more data cannot fix this".
assert not TEN_PCT_REACHABLE, "requirement is reachable again -- REDRAW, do not re-render"
assert ALPHA_UNSTABLE and ALPHA_MIN < 0.0 < ALPHA_MAX, (ALPHA_MIN, ALPHA_MAX)
JOINT_COND = float(z["headline__est_joint_condition_number_max"])
N_USED = np.asarray(z["est_n_fixes_used"], int)

ARMS = ("forgot", "estimated", "oracle")
WARM = {a: np.asarray(z[f"{a}__warm_p50_m"], float) for a in ARMS}
WARM_MED = {a: float(z[f"headline__{a}__warm_p50_m_median"]) for a in ARMS}
AVAILABLE = float(z["headline__available_improvement_m"])
CAPTURED = float(z["headline__captured_improvement_m"])
CAPTURED_FRAC = float(z["headline__captured_fraction"])       # sidecar only
VERDICT = str(z["headline__verdict"])
CACHE_COMMIT = str(z["git_commit"])

# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
# THE VERDICT IS THE FIGURE. If a re-emitted cache ever flips it, this script
# must stop rather than re-render a panel whose tinted region now means nothing.
assert not bool(z["headline__est_beats_assuming_zero"]), (
    "est_beats_assuming_zero is now True -- the whole composition of panel (a) "
    "rests on the estimate LOSING to zero; redesign, do not re-render")
assert "NOT A WIN" in VERDICT, VERDICT
assert len(EST_ERR) == len(SEEDS) == N_RUNS == 8
assert int(z["headline__n_distinct_runs"]) == N_RUNS
# the median drawn is the published one (a cross-check, not a computation)
assert abs(float(np.median(EST_ERR)) - EST_ERR_MED) < 1e-9
assert abs(float(np.linalg.norm(TRUE_L)) - TRUE_NORM) < 1e-9
# DIRECTIONS on the end-to-end medians, not the values they happen to have --
# BUT THE TWO HALVES OF THAT CHAIN ARE NOT THE SAME KIND OF CLAIM, and writing
# them as one `a < b < c` said they were (Sable, sign-off 2026-08-25).
# STRUCTURAL: knowing the true lever arm cannot end up worse than ignoring it.
# That is the direction the figure's argument rests on and it is a law here.
assert WARM_MED["oracle"] <= WARM_MED["forgot"], WARM_MED
# ⚠ A CANARY, NOT A GATE. This was a hard `assert` on `estimated < forgot`, and
# that middle term is SEED-CONTINGENT: the estimate is worse than zero in
# PARAMETER space -- the figure's whole verdict -- so nothing guarantees which
# side of `forgot` it lands on end to end, and it clears `forgot` by 0.038 m,
# 82 % of a gap that is itself 0.046 m. A hard stop there would refuse to draw
# an HONEST RESULT and would block the very re-emission this figure is waiting
# on. Only the STRUCTURAL leg is asserted; the contingent one is recorded and
# printed, so a flip is visible without being fatal (the ordering-canary ruling).
ESTIMATED_BETWEEN = (WARM_MED["oracle"] <= WARM_MED["estimated"]
                     <= WARM_MED["forgot"])
if not ESTIMATED_BETWEEN:
    print("NOTE: the estimated arm has moved outside [oracle, forgot] end to "
          "end (%r). This is ALLOWED -- it is seed-contingent -- but panel (b)'s "
          "ordering and the caption's 'does fall' clause must be re-read."
          % (WARM_MED,))
assert AVAILABLE > 0 and CAPTURED > 0
assert AVAILABLE < 0.1 * WARM_MED["forgot"], (
    "the available improvement is no longer small against the error floor, "
    "which is the reason panel (b) exists")
# 1.0 BY CONSTRUCTION, so the reason it is not on the page lives in code
assert np.allclose(np.asarray(z["est_stacked_rotation_condition_number"], float),
                   1.0, atol=1e-9)
assert len(set(N_USED.tolist())) == 1, N_USED   # one fix count behind the requirement
N_FIX_PER_RUN = int(N_USED[0])

# COUNTS DERIVED FROM PUBLISHED PER-RUN ARRAYS, each of them a thing the panel
# draws, so a reader can check the count by looking at the dots.
N_WORSE_THAN_ZERO = int((EST_ERR > TRUE_NORM).sum())
N_E2E_BETTER = int((WARM["estimated"] < WARM["forgot"]).sum())
N_E2E_WORSE = int((WARM["estimated"] > WARM["forgot"]).sum())
assert N_E2E_BETTER + N_E2E_WORSE == N_RUNS, "a seed tied end to end"

X = np.arange(1, N_RUNS + 1)

# ── FIGURE ───────────────────────────────────────────────────────────────────
f = plt.figure(figsize=(5.5, 2.78))
gs = f.add_gridspec(1, 2, width_ratios=[0.555, 0.445], left=0.088, right=0.988,
                    top=0.955, bottom=0.145, wspace=0.30)
ax_a = f.add_subplot(gs[0, 0])
ax_b = f.add_subplot(gs[0, 1])

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")
NOTE = dict(fontsize=6.7, color=NEUTRAL_GRAY, linespacing=1.44)

# ── (a) the parameter ────────────────────────────────────────────────────────
ax_a.set_xlim(0.35, N_RUNS + 0.65)
ax_a.set_ylim(0.0, 1.86)
# THE TINT GOES UNDER THE RULE, NOT OVER IT, and that is a composition call as
# much as a semantic one: the region worth marking is the SMALL one (two runs),
# the note needs the top band on white to stay legible, and a pale wash over
# three-quarters of a panel is the heaviest thing on it.
ax_a.axhspan(0.0, TRUE_NORM, color=tint(TEAL, 0.92), zorder=0)
ax_a.plot([0.35, N_RUNS + 0.65], [TRUE_NORM] * 2, color=CORAL, lw=1.0,
          ls=(0, (4, 2)), alpha=0.9, zorder=2)
# NO STEMS. They were drawn first and cost the panel its only clear horizontal
# band -- eight thin verticals cross every row, so the rule's own label had
# nowhere to sit that was not on a line. Dots against a tinted decision region
# and a horizontal grid read the values perfectly well without them.
# ⚠ COLOURED BY SIDE OF THE RULE, because the panel was asking the eye for a
# count it cannot make. Seed 1 is 0.4913 against a rule at 0.4822: at print that
# dot is BISECTED by the rule, so "six of the eight are above it" was
# unverifiable on the page even though it is true in the data. Position alone
# cannot carry a count at 0.6 pt. Colour can, and it is the SAME semantic the
# panel already uses in its two rule labels and in panel (b): teal better, coral
# worse. A FIGURE MAY NOT ASK THE EYE FOR A COUNT THE EYE CANNOT MAKE.
_WORSE = EST_ERR > TRUE_NORM
assert int(_WORSE.sum()) == N_WORSE_THAN_ZERO
ax_a.plot(X[_WORSE], EST_ERR[_WORSE], "o", ms=4.8, color=CORAL, mew=0, zorder=6)
ax_a.plot(X[~_WORSE], EST_ERR[~_WORSE], "o", ms=4.8, color=TEAL, mew=0, zorder=6)
ax_a.plot([N_RUNS + 0.15, N_RUNS + 0.62], [EST_ERR_MED] * 2, color=INK,
          lw=1.5, solid_capstyle="butt", zorder=6)

ax_a.set_xticks(X)
ax_a.set_xticklabels([str(i) for i in X], fontsize=7.2)
ax_a.set_xlabel("the eight seeds of the sweep", fontsize=7.8)
ax_a.set_ylabel(r"distance from the true lever arm (m)", fontsize=8.2)
ax_a.set_yticks([0.0, 0.5, 1.0, 1.5])
ax_a.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_a.grid(False)

ax_a.text(0.60, TRUE_NORM + 0.045,
          r"assuming zero costs %.2f m" % TRUE_NORM,
          color=CORAL, fontsize=6.7, va="bottom", ha="left")
# the second half of the rule's meaning goes BELOW the rule rather than beside
# the first half: two labels sharing one line need the panel's whole width, and
# this panel does not have it.
RULE_LABEL = ax_a.text(N_RUNS + 0.55, TRUE_NORM - 0.045,
          "below it, better than zero",
          color=TEAL, fontsize=6.7, va="top", ha="right")
ax_a.text(N_RUNS + 0.55, EST_ERR_MED + 0.055, f"median {EST_ERR_MED:.2f}",
          color=INK, fontsize=6.6, va="bottom", ha="right")

# LINE LENGTHS ARE MEASURED AGAINST THE PANEL, not judged by eye: this axes is
# about 2.7 in wide and a 6.7 pt serif character is about 0.042 in, so a line
# over ~60 characters silently runs into the neighbouring panel. The first draft
# did exactly that.
# Five-line annotation lane above every seed point; no point is punctuation.
ax_a.text(0.018, 0.985,
          "%d of %d estimates are further from truth than zero;\n"
          "median miss %.2f m against %.2f m of fix noise.\n"
          r"True arm %.2f m; filter absorbs offset ($\alpha=%.2f$)."
          "\nFit tends to " r"$\alpha\vec{l}$: \textbf{more data cannot close}"
          "\n" r"\textbf{the error below %.2f m.}"
          % (N_WORSE_THAN_ZERO, N_RUNS, EST_ERR_MED, INNOV, TRUE_NORM,
             ALPHA, FLOOR),
          transform=ax_a.transAxes, ha="left", va="top", **NOTE)

# THE PER-AXIS BLOCK IS A TABLE, NOT A SENTENCE, and that is a correctness
# choice. The prose version read "the misses concentrate on Down" -- which
# invites the reader to compare one axis against another, the exact comparison
# the cache names as the mistake. Each axis is only ever judged against ITS OWN
# cost of assuming zero, so each row carries its own truth and its own verdict,
# and the count that matters (ONE of three, not two) is then structural rather
# than asserted.
# THE BAND IS MEASURED, NOT GUESSED. Two earlier placements failed -- one put
# "down" underneath the axes on the tick marks, one put the header through the
# rule's own label -- because both picked a y by eye. The clear band is bounded
# above by whatever the rule label actually occupies and below by the axes
# floor, so ask the renderer for it and divide what is left.
f.canvas.draw()
_inv = ax_a.transAxes.inverted()
_rl = RULE_LABEL.get_window_extent(renderer=f.canvas.get_renderer())
_band_top = _inv.transform((0.0, _rl.y0))[1] - 0.048    # clearance below label
_band_bot = 0.035
_gap = (_band_top - _band_bot) / 3.0
assert _gap > 0.030, ("no room for the per-axis block", _band_top, _gap)
_AXY = _band_top
AXIS_NOTE = ax_a.text(0.018, _AXY, "each axis against its own cost of zero:",
                      transform=ax_a.transAxes, ha="left", va="bottom", **NOTE)
_ROW = dict(fontsize=6.7, linespacing=1.44)
for _i, (_n, _e, _t, _b) in enumerate(zip(AX_NAMES, ERR_AX, TRUE_AX, BEATS_AX)):
    _y = _AXY - _gap * (_i + 1)
    ax_a.text(0.030, _y, _n, transform=ax_a.transAxes, ha="left",
              va="bottom", color=NEUTRAL_GRAY, **_ROW)
    ax_a.text(0.315, _y, r"%.2f vs %.2f" % (_e, _t), transform=ax_a.transAxes,
              ha="left", va="bottom", color=NEUTRAL_GRAY, **_ROW)
    ax_a.text(0.600, _y, "better" if _b else "worse", transform=ax_a.transAxes,
              ha="left", va="bottom", color=(TEAL if _b else CORAL), **_ROW)
ax_a.text(-0.115, 1.015, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# ── (b) the user ─────────────────────────────────────────────────────────────
XB = {"forgot": 0.0, "estimated": 1.0, "oracle": 2.0}
for i in range(N_RUNS):
    ys = [WARM[a][i] for a in ARMS]
    better = WARM["estimated"][i] < WARM["forgot"][i]
    ax_b.plot([XB[a] for a in ARMS], ys, "-",
              color=tint(TEAL if better else CORAL, 0.55), lw=0.9, zorder=3)
    ax_b.plot([XB[a] for a in ARMS], ys, "o", ms=2.2,
              color=tint(TEAL if better else CORAL, 0.35), mew=0, zorder=4)
for a in ARMS:
    ax_b.plot([XB[a]], [WARM_MED[a]], "o", ms=5.4, color=INK, mew=0, zorder=7)
ax_b.plot([XB[a] for a in ARMS], [WARM_MED[a] for a in ARMS], "-", color=INK,
          lw=1.6, zorder=6, solid_capstyle="round")

ax_b.set_xlim(-0.52, 2.62)
ax_b.set_ylim(0.455, 1.98)
ax_b.set_xticks([XB[a] for a in ARMS])
ax_b.set_xticklabels(["forgot\n(shipped)", "estimated\n(proposed)",
                      "oracle\n(the ceiling)"], fontsize=6.9, linespacing=1.35)
ax_b.set_yticks([0.8, 1.0, 1.2, 1.4])
ax_b.tick_params(labelsize=7.4, direction="out", length=2.2)
ax_b.set_ylabel("horizontal error, P50 (m)", fontsize=8.2)
ax_b.grid(False)

# ⚠ NO WHITE BOXES. The three median labels carried alpha=0.92 white bboxes and
# ERASED the seed lines behind them -- Ch12's "white halo deleting the arm",
# recurring here. A label that has to erase data to be legible is a label in the
# wrong place, so the values and the key move to a band OPENED below every seed
# line (lowest datum 0.729), where nothing has to be erased at all.
for _a in ARMS:
    ax_b.text(XB[_a], 0.620, "%.3f" % WARM_MED[_a], color=INK, fontsize=6.6,
              va="center", ha="center")
# THE KEY THE PANEL NEVER HAD: teal-vs-coral has encoded improved-vs-worse since
# the first draft with nothing on the page to say so. Slope already carries it,
# so this is redundant encoding made legible rather than colour doing the work.
for _x, _lab, _col in ((-0.35, "improves", TEAL), (0.72, "worsens", CORAL)):
    ax_b.plot([_x], [0.505], "o", ms=3.4, color=tint(_col, 0.35), mew=0)
    ax_b.text(_x + 0.09, 0.505, _lab, color=_col, fontsize=6.5,
              va="center", ha="left")

ax_b.text(0.018, 0.985,
          "one line per seed: %d fall (improve)\n"
          "and %d rise. The heavy line joins the\n"
          "published medians. Even the oracle,\n"
          "fed the injected value, buys %.3f m\n"
          "of a %.3f m error."
          % (N_E2E_BETTER, N_E2E_WORSE, AVAILABLE, WARM_MED["forgot"]),
          transform=ax_b.transAxes, ha="left", va="top", **NOTE)
ax_b.text(-0.185, 1.015, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

grid_around(ax_a, [0.0, 0.5, 1.0, 1.5], axis="y", merge_pt=7)
grid_around(ax_b, [0.8, 1.0, 1.2, 1.4], axis="y", merge_pt=7)
for _ax, _n in ((ax_a, "leverarm (a)"), (ax_b, "leverarm (b)")):
    assert_grid_clear_of_text(_ax, name=_n)
# THE BOTTOM NOTE SHARES A HORIZONTAL BAND WITH THE TWO LOWEST RUN DOTS, so the
# claim that it sits in clear air is measured rather than assumed. The shared
# `assert_data_clear_of_text` is the wrong instrument HERE and it is worth
# saying why: it boxes each CONSECUTIVE PAIR of a series' vertices, which is
# right for a polyline and wrong for a marker-only series, where the box between
# dot 6 and dot 7 spans ground no ink ever covers. So this panel measures the
# MARKERS themselves, which is the ink that actually exists.
f.canvas.draw()
_r = f.canvas.get_renderer()
_bb = AXIS_NOTE.get_window_extent(_r)
_pad = 2.0 * f.dpi / 72.0
_mr = 0.5 * 4.8 * f.dpi / 72.0            # marker radius, display px
for _xx, _yy in zip(X, EST_ERR):
    _px, _py = ax_a.transData.transform((_xx, _yy))
    assert not (_bb.x0 - _pad - _mr < _px < _bb.x1 + _pad + _mr
                and _bb.y0 - _pad - _mr < _py < _bb.y1 + _pad + _mr), (
        "the per-axis note has grown into run %d's dot; shorten it or move it"
        % _xx)

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
# ⚠⚠ NAMED SLOTS, NOT POSITIONAL. This caption printed "from the 0 fixes it was
# given is 180.00 m per axis": the last two positional arguments were TRANSPOSED,
# so sigma (0.229) was formatted with %d and the fix count (180) with "%.2f m per
# axis". Both numbers are absurd and BOTH LOOK LIKE NUMBERS, which is why nothing
# downstream would have caught them -- Neo takes this field verbatim. A
# seventeen-argument positional tuple has seventeen chances to transpose and no
# way to notice; a named mapping cannot swap two values that have different
# names. Kalman found it; the format is the fix, not the correction.
_CAP = {
    "n_runs": N_RUNS,
    "n_fixes": N_FIX_PER_RUN,
    "true_norm": TRUE_NORM,
    "n_worse_word": "Six" if N_WORSE_THAN_ZERO == 6 else str(N_WORSE_THAN_ZERO),
    "est_err_med": EST_ERR_MED,
    "innov": INNOV,
    "warm_forgot": WARM_MED["forgot"],
    "warm_estimated": WARM_MED["estimated"],
    "n_better": N_E2E_BETTER,
    "n_worse": N_E2E_WORSE,
    "available": AVAILABLE,
    "sigma_l": SIGMA_L,
    "alpha": ALPHA,
    "alpha_min": ALPHA_MIN,
    "alpha_max": ALPHA_MAX,
    "floor": FLOOR,
    "n_ax_beat_word": words_for_number(N_AX_BEAT),
    "best_seed_x": BEST_SEED_OVER_TARGET,
    "ax_rows": ", ".join(
        "%s %.2f against %.2f" % (n, e, t)
        for n, e, t in zip(AX_NAMES, ERR_AX, TRUE_AX)),
}
# the two that transposed, asserted apart by their own magnitudes: a per-axis
# precision in metres and a count of fixes cannot be confused if either is
# checked, and a swap makes both fail at once.
assert 0.0 < _CAP["sigma_l"] < 5.0, _CAP["sigma_l"]
assert _CAP["n_fixes"] >= 10 and float(_CAP["n_fixes"]).is_integer(), _CAP["n_fixes"]

CAPTION_PROPOSAL = (
    r"The loop's proposal for a parameter nobody was estimating, measured over "
    r"%(n_runs)d seeds of one healthy initial-condition cell, %(n_fixes)d "
    r"position fixes each. "
    r"\textbf{(a)} Each run's fitted lever arm, scored by its distance from the "
    r"injected value. The dashed rule is what assuming zero costs, because it is "
    r"the lever arm's own norm: %(true_norm).2f m. %(n_worse_word)s of the "
    r"%(n_runs)d estimates land above it, the median at %(est_err_med).2f m, so "
    r"a team that adopted this estimate would be further from the right answer "
    r"than a team that left the parameter alone: %(true_norm).2f m of lever arm "
    r"under a median %(innov).2f m of fix noise, and more data cannot close it. "
    r"\textbf{(b)} The same runs end to end, one line per seed, "
    r"on the warm-span median horizontal error. The pooled median does fall, "
    r"from %(warm_forgot).3f m to %(warm_estimated).3f m, and that is not a win: "
    r"%(n_better)d seeds improve and %(n_worse)d get worse, and the oracle arm, "
    r"fed the injected value so its number is an identity rather than a result, "
    r"shows only %(available).3f m was available to begin with. That panel "
    r"scores horizontal error and so cannot see the vertical axis, which is "
    r"where panel (a)'s worst miss lies. The failure is "
    r"not underpowering, and this is the part worth carrying away: the filter "
    r"carries no state for a persistent offset, so it absorbs one, and what "
    r"reaches the innovation is the residue left after that absorption "
    r"($\alpha=%(alpha).2f$, and unstable in sign across seeds, "
    r"%(alpha_min).2f to %(alpha_max).2f). The fit therefore converges on "
    r"$\alpha\vect{l}$ rather than $\vect{l}$, and its error cannot fall below "
    r"%(floor).2f m at any number of fixes. More data does not buy this one; a "
    r"filter that estimates the lever arm in the state does, which is what the "
    r"unified tightly coupled architecture of \cref{sec:tc-unified} already "
    r"does. Even on the most favourable of the %(n_runs)d seeds the floor is "
    r"%(best_seed_x).1f times the precision the target would need, so no seed "
    r"clears it either. Read the axes "
    r"individually and each against the cost of assuming zero for that axis "
    r"(body-frame, in metres: %(ax_rows)s): "
    r"%(n_ax_beat_word)s of the three beats it. "
    r"Synthetic throughout, from this book's own tracker simulation with a "
    r"documented injected offset."
    % _CAP)

ALT_TEXT_PROPOSAL = (
    "Two panels. The left panel plots one dot per seed for the distance between "
    "the fitted lever arm and the injected one, in metres. A dashed horizontal "
    "rule at zero point four eight metres marks what assuming the parameter is "
    "zero costs, and the region BELOW it is tinted and labelled better than "
    "zero. Six of the eight dots sit ABOVE the rule, outside that tinted region, "
    "and are drawn in coral; the two below it are teal. The median, marked at "
    "the right edge, is zero point six six metres. A note gives the two "
    "magnitudes, zero point four eight metres of lever arm under a median four "
    "point seven seven metres of fix noise, and then the reason: more data "
    "cannot close the gap, because the filter absorbs the offset, alpha zero "
    "point zero four, so the fit converges on a scaled copy of the lever arm "
    "and the error cannot fall below zero point four six metres. Beneath that, "
    "a small three-row table scores each body-frame axis against the cost of "
    "assuming zero for that axis alone: forward zero point two nine against "
    "zero point four zero, better, in teal; right zero point one three against "
    "zero point one zero, worse, in coral; and down zero point five five "
    "against zero point two five, worse, in coral. One axis of the three "
    "beats assuming zero. The right panel is a slopegraph with three columns "
    "labelled forgot, estimated and oracle, and one thin line per seed running "
    "across them on an axis of warm-span median horizontal error in metres. Four "
    "lines fall from forgot to estimated and are drawn teal for improves, and "
    "four rise and are drawn coral for worsens, with a key beneath. A heavy dark "
    "line joins the three published medians, which are printed below the panel "
    "as zero point eight seven six, zero point eight three eight and zero point "
    "eight two nine metres, so the whole span between the shipped configuration "
    "and the oracle is under five hundredths of a metre.")

# THE ALT TEXT SPELLS ITS NUMBERS IN WORDS, which cannot be formatted from the
# cache the way the caption's slots are, so every value it spells is pinned
# here. If a re-emission moves any of them the alt text is STALE and must be
# rewritten rather than re-rendered -- this is the same failure mode as the
# retracted requirement, caught mechanically instead of by a reviewer.
_ALT_PINS = [
    ("floor", FLOOR, 0.46), ("alpha", ALPHA, 0.04),
    ("true_norm", TRUE_NORM, 0.48), ("innov", INNOV, 4.77),
    ("est_err_med", EST_ERR_MED, 0.66),
    ("forward", ERR_AX[0], 0.29), ("forward_truth", TRUE_AX[0], 0.40),
    ("right", ERR_AX[1], 0.13), ("right_truth", TRUE_AX[1], 0.10),
    ("down", ERR_AX[2], 0.55), ("down_truth", TRUE_AX[2], 0.25),
]
for _k, _v, _pin in _ALT_PINS:
    assert round(float(_v), 2) == _pin, (_k, _v, _pin, "alt text is stale")
assert N_AX_BEAT == 1, "alt text says one axis of three beats zero"

_NUMBERED_REF = _re.compile(r"\b(?:Chapter|Chapters|Section|Sections|Ch\.?)\s*\d+",
                            _re.IGNORECASE)
for _name, _txt in (("caption", CAPTION_PROPOSAL), ("alt text", ALT_TEXT_PROPOSAL)):
    _hit = _NUMBERED_REF.search(_txt)
    assert _hit is None, (
        "%s hard-codes %r. Cross-references are emitted as \\cref{...} so "
        "renumbering cannot silently invalidate them; the alt text spells the "
        "section's NAME instead." % (_name, _hit.group(0) if _hit else ""))


write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "dataset": "8 runs of Ch10 cell A__h0_honest__truth_honest (a healthy "
                   "cell, chosen so the lever arm is not confounded with the "
                   "wrong-start failure), Ch10's own seeds 20260822..20260829, "
                   "180 s each, three filter configurations per seed",
        "version": "book/code/ch13/13_lever_arm.py via "
                   "sim.tracker.simulate_tracker_scenario",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_lever_arm.npz",
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "seeds, true_lever_arm_m, true_lever_arm_norm_m, "
                     "est_lever_arm_err_m, est_n_fixes_used, "
                     "{forgot,estimated,oracle}__warm_p50_m, "
                     "headline__est_lever_arm_err_m_median/_max, "
                     "headline__est_err_body_{forward,right,down}_m_median, "
                     "headline__est_beats_zero_body_{forward,right,down}, "
                     "headline__snr_lever_over_innov, "
                     "headline__est_innov_norm_median_m, "
                     "headline__est_predicted_sigma_l_m, "
                     "headline__absorption_alpha_median/_min/_max, "
                     "headline__absorption_alpha_sign_unstable, "
                     "headline__absorption_floor_m, "
                     "headline__ten_pct_reachable_at_any_fix_count, "
                     "headline__{forgot,estimated,oracle}__warm_p50_m_median, "
                     "headline__available_improvement_m, "
                     "headline__captured_improvement_m, "
                     "headline__est_beats_assuming_zero, headline__verdict",
        "note": (
            "THREE PUBLISHED NUMBERS ARE DELIBERATELY OFF THE PAGE. "
            "(1) `headline__captured_fraction` = %.3f. The cache forbids "
            "reading it as a win -- the fraction is large because the "
            "denominator is tiny -- so panel (b) draws the two metres it is a "
            "ratio of (%.3f m available, %.3f m captured) and never the ratio. "
            "(2) `est_predicted_sigma_l_m` = %.4f m is printed as TEXT and "
            "named PER AXIS rather than drawn as a rule on panel (a), because "
            "that axis is the norm of a three-vector error: for per-axis sigma "
            "s the expected norm is about 1.6 s, so a rule at 0.23 on a norm "
            "axis would read as a 2.9x miss when the honest factor is nearer "
            "1.8. A units trap, not a policy. (3) "
            "`est_stacked_rotation_condition_number` is 1.0 on every run BY "
            "CONSTRUCTION (a stack of rotation matrices has A^T A = m I) and "
            "the cache says in capitals that it is not a health signal; it is "
            "asserted in the script so the reason for its absence lives in "
            "code. The informative conditioning number, the joint "
            "lever-arm-versus-NED-bias one, has a maximum of %.2f over the "
            "eight runs and is recorded here rather than drawn. "
            "⚠ VISTA GATE FIXES (2026-08-25): (1) the panel-(a) dots are now COLOURED BY SIDE OF THE RULE. The sidecar claimed the 6-of-8 count was 'a count of the dots above the drawn rule', and it was not checkable: seed 1 is 0.4913 against a rule at 0.4822, which is 0.6 pt at print, so that dot is bisected by the rule. A figure may not ask the eye for a count the eye cannot make; hue carries it now, in the same teal-better/coral-worse semantic the rule labels and panel (b) already use. (2) the three median labels in (b) LOST their alpha=0.92 white bboxes, which were erasing the seed lines behind them, and moved with the new improved/worse KEY into a band opened below every seed line (lowest datum 0.729) where nothing has to be erased. (3) THE ALT TEXT WAS INVERTED AGAINST THE DRAWING and is rewritten: it promised stems that are not drawn and put the tint ABOVE the rule with the dots INSIDE it, when the tint is BELOW and the six dots sit outside it. The drawing changed and the alt text did not follow; Neo's chapter copy at 13-self-improving-loop.tex:1582 moves in the same change. THE ORACLE IS DRAWN AND LABELLED AS A CEILING, never as a "
            "candidate: it is fed the injected value, so its error is an "
            "identity by construction, and the column exists only to bound how "
            "much improvement was available at all."
            % (CAPTURED_FRAC, AVAILABLE, CAPTURED, SIGMA_L, JOINT_COND)),
    },
    seed=[int(s) for s in SEEDS],
    params={
        "verdict": VERDICT,
        "estimated_between_oracle_and_forgot": ESTIMATED_BETWEEN,
        "kalman_open_checks_DISCHARGED_2026-08-25": [
            "MUST-4 (frame mislabel), CLOSED. Panel (a)'s per-axis note printed "
            "the components as north/east/down when they are BODY-FRD. Sable's "
            "re-emission publishes them under headline__est_err_body_* and the "
            "figure now reads those keys and prints forward/right/down. The "
            "names are no longer typed anywhere they could drift from the "
            "cache's own spelling.",
            "MUST-4 follow-on, CLOSED and LARGER THAN THE RENAME. The note also "
            "said 'the misses concentrate on Down', which invites comparing one "
            "axis against another -- the comparison the cache names as the "
            "mistake, in capitals. The note is now a three-row table scoring "
            "each axis against the cost of assuming zero FOR THAT AXIS, so the "
            "finding (ONE of three beats zero, not two) is structural.",
            "SHOULD-(a) (horizontal-only), CLOSED in the caption: panel (b) "
            "scores warm-span median HORIZONTAL error and structurally cannot "
            "see the vertical third that panel (a) scores, and the caption now "
            "says so at the point it reports panel (b)'s medians.",
        ],
        "thesis_change_2026-08-25": (
            "THE FIGURE'S DELIVERABLE CHANGED, not just its labels. It shipped "
            "a REQUIREMENT (4,059 fixes, 1.13 h at 1 Hz to reach ten per cent) "
            "as the useful output of a negative result. The re-emitted cache "
            "RETRACTS that number: it was computed as sigma/sqrt(m) assuming "
            "the estimator was noise-limited, and the absorption test shows it "
            "is not -- the filter has no state for a persistent offset, absorbs "
            "it, and the innovation carries only the residue "
            "(alpha = %.3f, sign-unstable from %.3f to %.3f). The error has a "
            "FLOOR of %.3f m and ten per cent is unreachable at any fix count. "
            "The figure's deliverable is now the absorption itself and the "
            "architectural fix it implies (estimate the lever arm IN THE STATE, "
            "as tightly coupled integration does), which is a filter change and "
            "not a data-collection campaign. The retracted number is recorded "
            "here and in the script and is deliberately absent from the page: a "
            "reader who acted on it would have collected an hour of fixes for "
            "nothing. Prose that still quotes it must change with this figure."
            % (ALPHA, ALPHA_MIN, ALPHA_MAX, FLOOR)),
        "est_beats_assuming_zero": False,
        "true_lever_arm_m": [float(v) for v in TRUE_L],
        "true_lever_arm_norm_m": TRUE_NORM,
        "est_err_m_per_run": [float(v) for v in EST_ERR],
        "est_err_m_median": EST_ERR_MED,
        "est_err_m_max": EST_ERR_MAX,
        "est_err_per_axis_median_m_BODY_FRD": dict(zip(AX_NAMES, ERR_AX)),
        "true_lever_arm_per_axis_abs_m_BODY_FRD": dict(zip(AX_NAMES, TRUE_AX)),
        "beats_zero_per_axis": dict(zip(AX_NAMES, BEATS_AX)),
        "n_axes_beating_zero": N_AX_BEAT,
        "snr_lever_over_innov": SNR,
        "innov_norm_median_m": INNOV,
        "predicted_sigma_l_m_per_axis": SIGMA_L,
        "fixes_per_run": N_FIX_PER_RUN,
        "absorption_alpha_median": ALPHA,
        "absorption_alpha_range": [ALPHA_MIN, ALPHA_MAX],
        "absorption_alpha_sign_unstable": ALPHA_UNSTABLE,
        "absorption_floor_m": FLOOR,
        "ten_pct_reachable_at_any_fix_count": TEN_PCT_REACHABLE,
        "RETRACTED_not_read_by_this_figure": [
            "headline__fixes_needed_for_10pct",
            "headline__hours_needed_for_10pct_at_1hz",
        ],
        "warm_p50_medians_m": {k: round(v, 6) for k, v in WARM_MED.items()},
        "available_improvement_m": AVAILABLE,
        "captured_improvement_m": CAPTURED,
        "captured_fraction_withheld_from_page": CAPTURED_FRAC,
        "joint_condition_number_max": JOINT_COND,
        "derivations_on_this_page": [
            "the count of estimates further from the truth than zero is (%d of "
            "%d). ⚠ IT IS NOT COUNTABLE FROM POSITION ALONE and no longer "
            "claims to be: seed 1 sits 0.4913 against a rule at 0.4822, which "
            "is 0.6 pt at print, so that dot is bisected by the rule. The dots "
            "are now COLOURED by side of the rule, so the count is readable "
            "from hue rather than from a gap the page cannot resolve"
            % (N_WORSE_THAN_ZERO, N_RUNS),
            "the end-to-end split (%d seeds improve, %d get worse), which is a "
            "count of the lines falling and rising in panel (b)"
            % (N_E2E_BETTER, N_E2E_WORSE),
        ],
        "asserts": [
            "est_beats_assuming_zero is False and the verdict string still says "
            "NOT A WIN, or the figure refuses to draw",
            "the drawn median equals headline__est_lever_arm_err_m_median",
            "the drawn rule equals the norm of the published true lever arm",
            "oracle <= forgot on the end-to-end medians -- the STRUCTURAL leg "
            "only. The middle term (estimated) is seed-contingent and is now a "
            "printed CANARY rather than an assert: a hard stop there would "
            "refuse to draw an honest result and would block a re-emission "
            "(Kalman SHOULD-(b), ordering-canary ruling)",
            "the available improvement is under a tenth of the error floor, "
            "which is the reason panel (b) exists",
            "the stacked-rotation condition number is 1.0 on every run "
            "(recorded, not drawn)",
            "every run used the same number of fixes, so the eight per-run "
            "errors and absorption floors are comparable with one another "
            "(this justification previously named the RETRACTED fix-count "
            "requirement; the check survives, its reason did not)",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
