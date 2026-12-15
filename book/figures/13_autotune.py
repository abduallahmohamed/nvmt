"""Figure: a classical auto-tuner searched, and the gate said no to all of it.

VISUALIZE-ONLY. Reads `book/figures/data/13_autotune.npz` and computes nothing the
cache publishes. Panel (b) shows the ten best widened-arm evaluations by cost;
panel (c) shows all 30. Both read the per-evaluation arrays; every scalar annotated on the page is a
published key, and the three derivations used for emphasis are each cross-checked
against the cache's own `readout__*` values before anything is drawn.

WHAT IT ARGUES (one thing): THE SCORE OF RECORD IS THE GATE, NOT THE COST. Five
candidates for one defect -- two from the loop, three from the tuner, four
genuinely different repairs -- all fail a gate frozen before any of them existed.
And the reason searching harder would not have helped is that the objective can
barely see the thing that matters.

⚠⚠ THE DISPATCH BRIEF AND THIS CACHE DISAGREE ABOUT THE FIGURE'S THESIS, and the
cache wins. The brief called the story "their refuted pre-registration". The cache's
`headline__prereg_confirmed` is TRUE: the PRE-REGISTRATION -- "both/all tuner
winners will FAIL the gate on the no-regression rungs" -- was CONFIRMED, on all
three winners. A DIFFERENT and EARLIER prediction, that the process-noise arm
could not repair the defect at all, is the one that was REFUTED, and it lives in
`autotune_objective.py` rather than in this cache's prereg keys. Drawing "the
tuner won and refuted the prediction" would have inverted the chapter's finding.
Flagged to Maestro; this figure draws the cache's own capitalised headline.

FOUR BEATS:
  (a) THE GATE. Five candidates, 21 gates each, 0 passed. Ordered by how much of
      the gate they failed, which puts the loop's better candidate at the top and
      the widened tuner arm -- 20 of 21 -- at the bottom. Only the top row
      reproduces Ch12's fix, and it still fails.
  (b) THE OBJECTIVE IS NEARLY BLIND: cost against error for the ten best
      evaluations by cost, on linear axes. The objective spans 0.102 per cent
      while the error spans 260.7 per cent, and the point the optimizer CHOSE is
      the worst of them at 6.577 m against 1.824 m for nine coincident near-ties.
  (c) All 30 widened-arm rows against `gyro_arw`: ten evaluations report one cost
      while that parameter spans 5.22e5x.
  (d) THE BOX, as two separate claims that must not borrow each other's evidence.
      `box_was_binding` is TRUE -- the widened winner sits outside the narrow
      bounds on two axes -- and `box_was_harmful` is FALSE, because the point
      beyond the box is worse on everything and is the only candidate to fail
      G1_recovery.

⚠⚠ CH13-R6 IS BINDING AND IS OBEYED STRUCTURALLY, NOT BY CARE: cross-arm COSTS
are never comparable, because `with_p0` varies `P0_pos`, which enters S -- the NIS
cost's own normaliser -- giving that arm an ability to move the cost the others
structurally lack (Spearman(log P0_pos, cost) = -0.874). So NO COST AXIS ON THIS
PAGE CARRIES MORE THAN ONE ARM: (b) and (c) are the widened arm alone, and the
script asserts that the rows it plots come from exactly one arm. The narrow/wide
cost comparison the cache does permit is NOT used here either -- it is legal for a
specific reason that does not generalise, and this figure has no need of it.
`with_p0`'s `cost_improvement` is NaN with a published `withheld_reason`; no
improvement is drawn for ANY arm, so the withholding has nothing to hide behind.

LAYOUT PLAN (canvas 5.5 in wide, page scale ~1.0 at \\linewidth):
  row 0, full width : (a) five gate rows, bars of failed-gates-of-21, direct row
        labels in a left gutter sized from the longest label.
  row 1, split      : (b) ten best, cost vs error, linear axes |
                     (c) all 30, gyro_arw vs cost, log x.
        In (b), nine coincident near-ties share one mark with the count named.
        In (c), ten equal-cost evaluations retain their distinct parameter
        positions rather than collapsing to one mark.
  row 2, full width : (d) four parameters, box position in the NARROW box's
        frame, narrow winner against widened winner, with 1.0 drawn as the wall.
  Z-ORDER: scaffold rules under, context dots over, hero marks and labels on top.

Run:  python3 book/figures/13_autotune.py
"""
import hashlib
import json

import numpy as np

from plotstyle import (save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       tint, grid_around, assert_grid_clear_of_text)
from provenance import write_prov

import matplotlib.pyplot as plt

NAME = "13_autotune"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

z = np.load(DATA / "13_autotune.npz", allow_pickle=True)

# ── THE TWO-WRITER TRIPWIRE ──────────────────────────────────────────────────
# The cache's own `data_source.two_writer_hazard` says `13_autotune.py` writes
# this same path at the end of a search, and a run without `--no-emit` would
# replace it with a SEARCH-ONLY view carrying no gate verdicts. That view would
# still load, still have 90 evaluations, and still draw panels (b), (c) and (d)
# perfectly -- only panel (a), the headline, would vanish. So the presence of the
# gate is asserted first, before anything else is read.
assert "gate_verdicts" in z.files and "gate_candidate_names" in z.files, (
    "no gate verdicts in this cache: it is the search-only view the cache's own "
    "two_writer_hazard warns about, not the authoritative emission. Refusing to "
    "draw -- panel (a) is the figure's headline and the rest would render fine "
    "without it, which is exactly what makes this silent")

GATE_NAMES = [str(s) for s in z["gate_candidate_names"]]
GATE_VERDICTS = [str(s) for s in z["gate_verdicts"]]
N_GATED = int(z["headline__n_candidates_gated"])
N_PASSED = int(z["headline__n_candidates_passed"])
N_FAILED = int(z["headline__n_candidates_failed"])

ARMS = [str(a) for a in z["arm_names"]]
EV_ARM = np.array([str(a) for a in z["eval_arm"]])
EV_COST = np.asarray(z["eval_cost"], float)
EV_P95 = np.asarray(z["eval_perr_p95_at_120s_m"], float)
EV_PARAMS = [json.loads(s) for s in z["eval_params_json"]]

PREREG = str(z["headline__prereg_prediction"])
PREREG_CONFIRMED = bool(z["headline__prereg_confirmed"])
PREREG_N_WINNERS = int(z["headline__prereg_n_tuner_winners"])
PREREG_N_FAILED = int(z["headline__prereg_n_failed"])

FLAT = json.loads(str(z["readout__cost_flatness_vs_error_spread_json"]))
BLIND = json.loads(str(z["readout__cost_blind_to_a_parameter_json"]))
BINDING = json.loads(str(z["readout__box_was_binding_json"]))
HARMFUL = json.loads(str(z["readout__box_was_harmful_json"]))
COST_SPREAD = float(z["readout__cost_spread_frac_top10"])
P95_SPREAD = float(z["readout__perr_p95_spread_frac_top10"])
BLIND_PARAM = str(z["readout__cost_blind_parameter"])
BLIND_SPAN = float(z["readout__cost_blind_span_x"])
BLIND_N = int(z["readout__cost_blind_n_sharing"])

NARROW_POS = json.loads(str(z["headline__process_only__best_box_position_json"]))
WIDE_POS_IN_NARROW = json.loads(
    str(z["headline__process_only_wide__best_box_position_in_narrow_json"]))
OUTSIDE = json.loads(str(z["headline__process_only_wide__params_outside_the_narrow_box"]))
WALL_THR = float(z["headline__process_only__n_params_at_wall_threshold"])
N_HOLDOUT = int(z["headline__n_holdout_starts"])
WITHHELD = str(z["headline__with_p0__cost_improvement_withheld_reason"])
CACHE_COMMIT = str(z["git_commit"])
SEED = int(z["seed"])

# ── CACHE-FLAG ASSERTS ───────────────────────────────────────────────────────
assert len(GATE_NAMES) == len(GATE_VERDICTS) == N_GATED == 5
assert N_PASSED == 0 and N_FAILED == N_GATED, (N_PASSED, N_FAILED)
assert all(v == "FAIL" for v in GATE_VERDICTS), (
    "a candidate now passes the gate; panel (a)'s single-colour bar and the "
    "figure's whole argument change with it -- redesign, do not re-render")
# THE PREREGISTRATION WAS CONFIRMED, NOT REFUTED. Asserted because the dispatch
# brief said the opposite, and a later reader will meet the brief before the cache.
assert PREREG_CONFIRMED and PREREG_N_FAILED == PREREG_N_WINNERS == 3
assert bool(z["readout__box_was_binding"]) and not bool(z["readout__box_was_harmful"]), (
    "the box readout has flipped; (d) draws these as two SEPARATE claims and "
    "its note names each one")
assert bool(z["comparability_narrow_vs_wide_is_legal"])
assert not bool(z["headline__with_p0__cost_improvement_is_interpretable"])
assert np.isnan(float(z["headline__with_p0__cost_improvement"]))

# ── THE ARM PANELS (b)+(c): ONE ARM, ASSERTED ────────────────────────────────
# CH13-R6 obeyed structurally. This mask is the only source of rows for both
# cost-axis panels, and the assert makes a second arm impossible rather than
# merely unintended.
WIDE = EV_ARM == "process_only_wide"
assert len(set(EV_ARM[WIDE].tolist())) == 1, "the cost panels have gained a second arm"
W_COST, W_P95 = EV_COST[WIDE], EV_P95[WIDE]
W_GYRO = np.array([p[BLIND_PARAM] for p in EV_PARAMS])[WIDE]
assert len(W_COST) == int(z["headline__process_only_wide__n_evals"]) == 30

# derivations for EMPHASIS only, each checked against the cache's own readout
top = np.argsort(W_COST)[:int(FLAT["n_top"])]
assert abs((W_COST[top].max() - W_COST[top].min()) / W_COST[top].min()
           - COST_SPREAD) < 1e-9
assert abs((W_P95[top].max() - W_P95[top].min()) / W_P95[top].min()
           - P95_SPREAD) < 1e-9
CHOSEN = int(np.argmin(W_COST))
assert abs(W_P95[CHOSEN] - W_P95[top].max()) < 1e-9, (
    "the chosen point is no longer the WORST of the near-ties on error, which is "
    "the sharpest thing this figure says")
TIE = np.round(W_COST, 4) == round(BLIND["cost"], 4)
assert int(TIE.sum()) == BLIND_N
assert abs(W_GYRO[TIE].max() / W_GYRO[TIE].min() - BLIND_SPAN) < 1.0
assert len(set(np.round(W_P95[TIE], 3).tolist())) == 1, (
    "the tie cluster no longer shares one error value; it is drawn as ONE mark "
    "with a count and that is only honest while they coincide")
TIE_P95 = float(W_P95[TIE][0])

ROWS = [(n, int(z[f"gate__{n}__n_gates_failed"]), int(z[f"gate__{n}__n_gates_evaluated"]),
         bool(z[f"gate__{n}__reproduces_ch12_fix"])) for n in GATE_NAMES]
ROWS.sort(key=lambda r: r[1])
N_GATES_EVAL = ROWS[0][2]
assert all(r[2] == N_GATES_EVAL for r in ROWS), "candidates were gated on different gate counts"
LABEL = {
    # SIZED TO THE GUTTER, MEASURED: at 6.8 pt these must stay under ~31
    # characters or the bars overrun their own row labels, which is what the
    # first render did on the two longest.
    "loop__floor_source=max_of_both": "loop candidate, max-of-both",
    "loop__floor_source=declared_radius": "loop candidate, declared-radius",
    "tuner__with_p0": "tuner, process noise and $P_0$",
    "tuner__process_only": "tuner, process noise",
    "tuner__process_only_wide": "tuner, process noise, wide box",
}
assert set(LABEL) == set(GATE_NAMES), (set(GATE_NAMES) - set(LABEL))

# ── FIGURE ───────────────────────────────────────────────────────────────────
f = plt.figure(figsize=(5.5, 4.86))
gs = f.add_gridspec(3, 2, height_ratios=[1.30, 1.60, 1.08],
                    left=0.085, right=0.986, top=0.972, bottom=0.075,
                    hspace=0.62, wspace=0.30)
ax_a = f.add_subplot(gs[0, :])
ax_b = f.add_subplot(gs[1, 0])
ax_c = f.add_subplot(gs[1, 1])
ax_d = f.add_subplot(gs[2, :])

TAG = dict(fontsize=8.0, color=INK, fontweight="bold")
NOTE = dict(fontsize=6.6, color=NEUTRAL_GRAY, linespacing=1.44)

# ── (a) the gate ─────────────────────────────────────────────────────────────
GUT = -13.2
ax_a.set_xlim(GUT, 25.4)
ax_a.set_ylim(len(ROWS) + 1.45, -0.72)
for i, (name, nf, nev, repro) in enumerate(ROWS):
    ax_a.barh(i, nf, height=0.5, color=CORAL, zorder=5, linewidth=0)
    ax_a.barh(i, nev - nf, left=nf, height=0.5, color=tint(NEUTRAL_GRAY, 0.80),
              zorder=4, linewidth=0)
    ax_a.text(GUT + 0.35, i, LABEL[name], fontsize=6.8, color=INK,
              va="center", ha="left")
    ax_a.text(nev + 0.5, i, "%d of %d" % (nf, nev), fontsize=6.8, color=INK,
              va="center", ha="left")
ax_a.set_yticks([])
ax_a.set_xticks([0, 5, 10, 15, 20])
ax_a.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_a.set_xlabel("gates failed, of %d, on %d held-out starts none of them was tuned on"
                % (N_GATES_EVAL, N_HOLDOUT), fontsize=7.4)
ax_a.grid(False)
for sp in ("left", "bottom"):
    ax_a.spines[sp].set_visible(False)
ax_a.minorticks_off()
# THE "FOUR GENUINELY DIFFERENT REPAIRS" COUNT IS DERIVED, NOT TYPED. The cache
# states it in prose and publishes no key for it, so it is parsed from the
# candidate names: the two loop rows are one repair under two floor choices, so
# five candidates carry four distinct mechanisms.
N_REPAIRS = len({n.split("__floor_source=")[0] for n in GATE_NAMES})
assert N_REPAIRS < N_GATED, "no two candidates share a repair any more"
ax_a.text(GUT + 0.35, len(ROWS) + 0.72,
          "%d candidates for one defect, %d genuinely different repairs, "
          r"%d passed." "\n"
          r"Only the top row reproduces the previous chapter's fix; it fails "
          "%d of %d."
          % (N_GATED, N_REPAIRS, N_PASSED, ROWS[0][1], N_GATES_EVAL),
          fontsize=6.8, color=NEUTRAL_GRAY, va="center", ha="left",
          linespacing=1.44)
ax_a.text(-0.062, 1.04, "(a)", transform=ax_a.transAxes, va="bottom", **TAG)

# OTHER: every widened-arm row that is neither the chosen point nor a tie member.
# Defined once and used by panel (c), which draws the whole arm.
OTHER = ~TIE
OTHER[CHOSEN] = False

# ── (b) the decision region: the ten best by cost ───────────────────────────
# A SCATTER OVER THE WHOLE ARM WOULD BE A LIE OF LAYOUT, not of data: 25 of the
# 30 costs lie inside 0.23 per cent of each other, so on any axis wide enough to
# hold the worst evaluation they collapse to one vertical line and the panel
# reads as "no information" rather than as "the objective cannot separate these".
# So this panel is the READOUT'S OWN POPULATION -- the ten best by cost -- at the
# resolution the decision was actually made at. Panel (c) carries the whole arm.
T_COST, T_P95 = W_COST[top], W_P95[top]
N_TIED_IN_TOP = int(np.sum(np.round(T_COST, 4) == round(BLIND["cost"], 4)))
ax_b.plot([T_COST.max()], [TIE_P95], "o", ms=6.4, color=TEAL, mew=0, zorder=6)
ax_b.plot([W_COST[CHOSEN]], [W_P95[CHOSEN]], "o", ms=6.4, color=CORAL, mew=0,
          zorder=7)
BR_Y, BR_X = 7.15, 4.4302
ax_b.annotate("", xy=(W_COST[CHOSEN], BR_Y), xytext=(T_COST.max(), BR_Y),
              arrowprops=dict(arrowstyle="<->", lw=0.7, color=NEUTRAL_GRAY,
                              shrinkA=0, shrinkB=0))
ax_b.text((W_COST[CHOSEN] + T_COST.max()) / 2, BR_Y + 0.30,
          r"cost: %.3f\%%" % (100 * COST_SPREAD), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="center", va="bottom")
ax_b.annotate("", xy=(BR_X, W_P95[CHOSEN]), xytext=(BR_X, TIE_P95),
              arrowprops=dict(arrowstyle="<->", lw=0.7, color=NEUTRAL_GRAY,
                              shrinkA=0, shrinkB=0))
ax_b.text(BR_X - 0.00012, (W_P95[CHOSEN] + TIE_P95) / 2,
          r"error: %.0f\%%" % (100 * P95_SPREAD), fontsize=6.4,
          color=NEUTRAL_GRAY, ha="right", va="center", rotation=90)
ax_b.set_xlim(4.4247, 4.4319)
ax_b.set_ylim(0.9, 8.3)
ax_b.set_xticks([4.425, 4.427, 4.429])
ax_b.set_xticklabels(["4.425", "4.427", "4.429"], fontsize=7.2)
ax_b.set_yticks([2, 4, 6])
ax_b.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_b.set_xlabel("cost (the objective), ten best evaluations", fontsize=7.4)
ax_b.set_ylabel("position error, P95 (m)", fontsize=7.8)
ax_b.grid(False)
ax_b.minorticks_off()
ax_b.text(W_COST[CHOSEN] + 0.00055, W_P95[CHOSEN] - 1.25, "the one\nit chose",
          fontsize=6.4, color=CORAL, ha="left", va="center", linespacing=1.36)
# ⚠ THE OFFSET IS A CLEARANCE, NOT A NUDGE. At -0.00012 on an axis this narrow
# the label's final glyph and the teal disc cleared each other by 0.09 pt AND
# ARE THE SAME TEAL, so they fused into one shape and the disc's true extent
# became unreadable. Same-coloured text and mark need MORE separation than
# contrasting ones, not the same, because there is no edge between them.
_TIE_DX = 0.00042
ax_b.text(T_COST.max() - _TIE_DX, TIE_P95, "%s of these ten,\none mark: same\ncost, same error"
          % ("nine" if N_TIED_IN_TOP == 9 else str(N_TIED_IN_TOP)),
          fontsize=6.4, color=TEAL, ha="right", va="center", linespacing=1.36)
ax_b.text(-0.20, 1.06, "(b)", transform=ax_b.transAxes, va="bottom", **TAG)

# ── (c) the same rows against the parameter the cost cannot see ──────────────
ax_c.plot(W_GYRO[OTHER], W_COST[OTHER], "o", ms=3.0, color=tint(SLATE, 0.55),
          mew=0, zorder=3)
ax_c.plot([W_GYRO[CHOSEN]], [W_COST[CHOSEN]], "o", ms=5.0, color=CORAL, mew=0,
          zorder=6)
ax_c.plot(W_GYRO[TIE], W_COST[TIE], "o", ms=4.4, color=TEAL, mew=0, zorder=7)
ax_c.set_xscale("log")
ax_c.set_xlim(1.2e-6, 1.4e2)
ax_c.set_ylim(4.34, 7.06)
ax_c.set_xticks([1e-5, 1e-2, 1e1])
ax_c.set_yticks([4.5, 5.5, 6.5])
ax_c.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_c.set_xlabel(r"\texttt{%s}" % BLIND_PARAM.replace("_", r"\_"), fontsize=7.6)
ax_c.set_ylabel("cost (the objective)", fontsize=7.8)
ax_c.grid(False)
ax_c.minorticks_off()
ax_c.annotate("%d evaluations, one cost,\n"
              r"\texttt{%s} across $5.2\times10^{5}$"
              % (BLIND_N, BLIND_PARAM.replace("_", r"\_")),
              xy=(W_GYRO[TIE].min(), W_COST[TIE][0]), xytext=(2.6e-6, 5.15),
              fontsize=6.4, color=TEAL, ha="left", va="center", linespacing=1.36,
              arrowprops=dict(arrowstyle="-", lw=0.7, color=TEAL,
                              connectionstyle="arc3,rad=-0.18"))
ax_c.text(-0.22, 1.06, "(c)", transform=ax_c.transAxes, va="bottom", **TAG)

# ── (d) the box: binding, and not harmful ────────────────────────────────────
PARAMS = ["gyro_arw", "gyro_bias_rw", "accel_vrw", "accel_bias_rw"]
yy = np.arange(len(PARAMS))
ax_d.axvline(1.0, color=AMBER, lw=1.0, ls=(0, (4, 2)), alpha=0.95, zorder=2)
ax_d.axvspan(1.0, 2.05, color=tint(AMBER, 0.92), zorder=0)
for i, p in enumerate(PARAMS):
    a, b = NARROW_POS[p], WIDE_POS_IN_NARROW[p]
    ax_d.plot([a, b], [i, i], "-", color=tint(NEUTRAL_GRAY, 0.62), lw=0.9, zorder=3)
    ax_d.plot([a], [i], "o", ms=4.4, color=TEAL, mew=0, zorder=6)
    ax_d.plot([b], [i], "o", ms=4.4, color=CORAL, mew=0, zorder=6)
ax_d.set_yticks(yy)
ax_d.set_yticklabels([r"\texttt{%s}" % p.replace("_", r"\_") for p in PARAMS],
                     fontsize=6.8)
ax_d.set_ylim(len(PARAMS) - 0.45, -0.85)
ax_d.set_xlim(-0.06, 2.05)
ax_d.set_xticks([0.0, 0.5, 1.0, 1.5, 2.0])
ax_d.tick_params(labelsize=7.2, direction="out", length=2.2)
ax_d.set_xlabel("position in the NARROW box, as a fraction of its log range",
                fontsize=7.4)
ax_d.grid(False)
ax_d.minorticks_off()
ax_d.text(1.03, -0.55, "outside the narrow box", fontsize=6.4, color=AMBER,
          va="center", ha="left")
ax_d.text(0.985, -0.55, "the wall", fontsize=6.4, color=AMBER, va="center",
          ha="right")
ax_d.text(-0.02, -0.55, "narrow winner", fontsize=6.4, color=TEAL, va="center",
          ha="left")
ax_d.text(0.44, -0.55, "widened winner", fontsize=6.4, color=CORAL, va="center",
          ha="left")
# THE BOUNDARY CAVEAT, which must survive into the drawing: the narrow winner did
# not merely approach its box, it sat on the wall.
_AV = NARROW_POS["accel_vrw"]
# LEFT-ANCHORED INTO THE EMPTY BAND BETWEEN TWO ROWS. Right-anchored at the wall
# it ran off the panel and through the y spine: a 45-character note needs 2.1 in
# and there is only 2.0 in to the left of x = 0.86.
ax_d.annotate("the narrow winner sat on its wall here, %.4f" % _AV,
              xy=(_AV, PARAMS.index("accel_vrw") + 0.20),
              xytext=(0.02, PARAMS.index("accel_vrw") + 0.60),
              fontsize=6.4, color=TEAL, ha="left", va="center",
              arrowprops=dict(arrowstyle="-", lw=0.7, color=TEAL,
                              connectionstyle="arc3,rad=0.0"))
ax_d.text(-0.062, 1.10, "(d)", transform=ax_d.transAxes, va="bottom", **TAG)

grid_around(ax_a, [5, 10, 15, 20], axis="x", merge_pt=7)
grid_around(ax_b, [1, 10, 100, 1000, 10000], axis="y", merge_pt=7)
grid_around(ax_c, [4.5, 5.5, 6.5], axis="y", merge_pt=7)
grid_around(ax_d, [0.5, 1.5, 2.0], axis="x", merge_pt=7)
for _ax, _n in ((ax_a, "autotune (a)"), (ax_b, "autotune (b)"),
                (ax_c, "autotune (c)"), (ax_d, "autotune (d)")):
    assert_grid_clear_of_text(_ax, name=_n)

# THE SAME-COLOUR CLEARANCE, MEASURED. `assert_grid_clear_of_text` sees furniture
# only, and the mark that fused with this label is DATA. Measured in display
# space against the disc's own drawn radius, with a floor set where two shapes of
# the SAME hue stop reading as one: a contrasting pair survives 1.5 pt, this one
# did not survive 0.09.
f.canvas.draw()
_r = f.canvas.get_renderer()
for _t in ax_b.texts:
    if "one mark" not in _t.get_text():
        continue
    _bb = _t.get_window_extent(_r)
    _px, _py = ax_b.transData.transform((T_COST.max(), TIE_P95))
    _rad = 0.5 * 6.4 * f.dpi / 72.0            # the tie disc's drawn radius
    _gap = (_px - _rad) - _bb.x1
    assert _gap >= 3.0 * f.dpi / 72.0, (
        "the tie label and the tie disc are %.2f pt apart and the same teal; "
        "at 0.09 pt they fused into one shape. Widen _TIE_DX."
        % (_gap * 72.0 / f.dpi))

save(f, NAME)

# ── caption + alt text, offered to the section owner ─────────────────────────
CAPTION_PROPOSAL = (
    r"A classical Bayesian-optimization auto-tuner run against the same defect "
    r"the loop attacked, over three search arms and %d evaluations each. "
    r"\textbf{(a)} The score of record is the gate, not the cost: %d candidates "
    r"were carried to a frozen gate on %d held-out starts none of them was tuned "
    r"against, and %d passed. %d of the five are genuinely different repairs, "
    r"and the one that reproduces \cref{ch:specialized-agents}'s fix still fails "
    r"%d of the %d rungs. \textbf{(b)} The widened arm's %d best evaluations "
    r"by cost: the objective spans %.3f\%% while "
    r"the position error it exists to reduce spans %.0f\%%, and the point the "
    r"optimizer chose is the worst of them, at %.2f m against %.2f m for the "
    r"%d coincident evaluations represented by the teal mark. \textbf{(c)} "
    r"All %d evaluations of the widened arm: the %d evaluations sharing one "
    r"cost span a factor of "
    r"$5.2\times10^{5}$ in \texttt{gyro\_arw}: across six orders of magnitude the "
    r"objective cannot see that parameter at all. \textbf{(d)} The widened box "
    r"was binding, on two axes, and it was not harmful: the point beyond it is "
    r"worse on everything that matters and is the only candidate to fail the "
    r"recovery rung. Costs are never compared across arms in this figure, "
    r"because one arm varies a parameter that enters the cost's own normaliser. "
    r"Synthetic throughout, from this book's own tracker simulation. "
    r"The search history and winner selection are the original records; "
    r"gate results reevaluate those existing winners with full-marginal "
    r"position-velocity NEES under the original thresholds. No search was rerun."
    % (int(z["headline__process_only_wide__n_evals"]), N_GATED, N_HOLDOUT,
       N_PASSED, N_REPAIRS, ROWS[0][1], N_GATES_EVAL, len(top),
       100 * COST_SPREAD, 100 * P95_SPREAD, W_P95[CHOSEN], TIE_P95,
       N_TIED_IN_TOP, len(W_COST), BLIND_N))

ALT_TEXT_PROPOSAL = (
    "Four panels. The first is a ladder of five horizontal bars, one per "
    "candidate repair, on an axis counting failed gates out of twenty-one; every "
    "bar is coral because every candidate failed, and they run from five failed "
    "for the loop's max-of-both candidate, which is marked as reproducing the "
    "previous chapter's fix, down to twenty of twenty-one for the tuner's "
    "widened-box arm. A line beneath reads five candidates for one defect, four "
    "genuinely different repairs, zero passed. The second panel plots the "
    f"widened arm's {len(top)} best evaluations by cost as cost against position error on a "
    "linear vertical axis; a single coral dot marks the point the optimizer "
    f"chose, high on the error axis, and a single teal dot marks {N_TIED_IN_TOP} evaluations "
    "that share both a cost and an error far below it. The third panel plots all "
    f"{len(W_COST)} widened-arm rows against the gyro angle-random-walk parameter on a "
    f"logarithmic horizontal axis, where {BLIND_N} teal points lie in a "
    "perfectly flat row at one cost while the parameter spans more than five "
    "orders of magnitude. The fourth panel has one row per parameter and shows "
    "the narrow winner in teal against the widened winner in coral, measured as "
    "a fraction of the narrow box's log range, with a dashed amber wall at one "
    "and a tinted region beyond it; two of the four widened positions sit inside "
    "that region.")

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "dataset": "three Bayesian-optimization arms over the Ch10 wrong-start "
                   "sweep; objective population 36 cells x 2 seeds = 72 starts "
                   "per evaluation, 30 evaluations per arm; held-out population "
                   "36 cells x the remaining 6 seeds = 216 starts, used ONLY "
                   "for the gate and never for optimisation",
        "version": "book/code/ch13/13_autotune.py (plain GP + EI), objective in "
                   "autotune_objective.py, gate in graders/gate_spec_v1.yaml "
                   "frozen before any candidate existed",
        "license": "MIT (this repository's own code)",
        "cached_array": "book/figures/data/13_autotune.npz",
        "cache_prov": "book/figures/data/13_autotune.prov.json",
        "cache_sha256": hashlib.sha256((DATA / "13_autotune.npz").read_bytes()).hexdigest(),
        "evaluation_version": str(z["evaluation_version"]),
        "historical_search_note": str(z["historical_search_note"]),
        "cache_git_commit_drawn_from": CACHE_COMMIT,
        "cache_key": "gate_candidate_names, gate_verdicts, gate__<cand>__"
                     "{n_gates_failed,n_gates_evaluated,reproduces_ch12_fix}, "
                     "eval_{arm,cost,perr_p95_at_120s_m,params_json}, "
                     "headline__n_candidates_{gated,passed,failed}, "
                     "headline__prereg_{prediction,confirmed,n_tuner_winners,n_failed}, "
                     "readout__{cost_flatness_vs_error_spread_json,"
                     "cost_blind_to_a_parameter_json,box_was_binding_json,"
                     "box_was_harmful_json,cost_spread_frac_top10,"
                     "perr_p95_spread_frac_top10,cost_blind_parameter,"
                     "cost_blind_span_x,cost_blind_n_sharing}, "
                     "headline__process_only__best_box_position_json, "
                     "headline__process_only_wide__best_box_position_in_narrow_json, "
                     "headline__n_holdout_starts, comparability_narrow_vs_wide_is_legal",
        "note": (
            "⚠⚠ THE DISPATCH BRIEF AND THIS CACHE DISAGREED ABOUT THE FIGURE'S "
            "THESIS AND THE CACHE WON. The brief described the story as the "
            "owner's REFUTED pre-registration. `headline__prereg_confirmed` is "
            "TRUE: the pre-registration -- all tuner winners will FAIL the gate "
            "-- was CONFIRMED on all three winners. The REFUTED prediction is a "
            "different and earlier one, that the process-noise arm could not "
            "repair the defect at all, and it lives in autotune_objective.py "
            "rather than in this cache's prereg keys. Drawing the brief's "
            "version would have inverted the chapter's finding, so this figure "
            "draws the cache's own capitalised headline (THE SCORE OF RECORD IS "
            "THE GATE, NOT THE COST) and the mismatch is flagged to Maestro. "
            "⚠⚠ CH13-R6 IS OBEYED STRUCTURALLY, NOT BY CARE. No cost axis on "
            "this page carries more than one arm: panels (b) and (c) are the "
            "widened arm alone and an assert makes a second arm impossible. The "
            "narrow/wide cost comparison the cache DOES permit is not used "
            "either, because it is legal for a specific reason that does not "
            "generalise and this figure has no need of it. NO IMPROVEMENT IS "
            "DRAWN FOR ANY ARM, so `with_p0`'s NaN `cost_improvement` has "
            "nothing to hide behind; its published withheld_reason is: %s "
            "PANEL (b) uses the %d best evaluations by cost on linear axes; "
            "%d coincident near-ties share one teal mark with their count named. "
            "PANEL (c) uses all %d widened-arm rows on a logarithmic parameter "
            "axis; its %d equal-cost evaluations retain their distinct parameter "
            "positions. Asserts verify the tie counts and common error. "
            "THE SHARPEST FACT ON THE PAGE IS DERIVED AND ASSERTED: the point "
            "the optimizer chose is the WORST of the near-ties on error "
            "(%.3f m against %.3f m). If a re-emission breaks that, the script "
            "stops rather than keeping the annotation." % (WITHHELD,
                                                           len(top), N_TIED_IN_TOP,
                                                           len(W_COST), BLIND_N,
                                                           float(W_P95[CHOSEN]),
                                                           TIE_P95)),
    },
    seed=SEED,
    params={
        "gate_rows_drawn": [{"candidate": n, "verdict": "FAIL", "n_failed": nf,
                             "n_evaluated": nev, "reproduces_ch12_fix": rp}
                            for n, nf, nev, rp in ROWS],
        "n_candidates_gated": N_GATED, "n_passed": N_PASSED,
        "n_distinct_repairs_derived": N_REPAIRS,
        "prereg_prediction": PREREG, "prereg_confirmed": PREREG_CONFIRMED,
        "prereg_n_tuner_winners": PREREG_N_WINNERS,
        "arms_in_cache": ARMS,
        "arms_on_a_cost_axis": ["process_only_wide"],
        "cost_spread_frac_top10": COST_SPREAD,
        "perr_p95_spread_frac_top10": P95_SPREAD,
        "chosen_point_p95_m": float(W_P95[CHOSEN]),
        "tie_cluster_p95_m": TIE_P95,
        "tie_cluster_n": BLIND_N,
        "panel_b_n_evaluations": len(top),
        "panel_b_n_coincident": N_TIED_IN_TOP,
        "panel_b_axes": {"x": ax_b.get_xscale(), "y": ax_b.get_yscale()},
        "panel_c_n_evaluations": len(W_COST),
        "cost_blind_parameter": BLIND_PARAM,
        "cost_blind_span_x": BLIND_SPAN,
        "box_was_binding": True, "box_was_harmful": False,
        "params_outside_the_narrow_box": OUTSIDE,
        "wall_threshold": WALL_THR,
        "with_p0_cost_improvement_withheld_reason": WITHHELD,
        "derivations_on_this_page": [
            "the top-ten-by-cost subset of the widened arm, whose cost and error "
            "spreads are each checked against the cache's published "
            "readout__*_spread_frac_top10 before drawing",
            "the tie cluster (rows sharing the published blind cost), checked "
            "against readout__cost_blind_n_sharing and _span_x",
            "that the chosen point is the worst of the near-ties on error, "
            "asserted rather than asserted-in-prose",
        ],
        "asserts": [
            "gate verdicts are present at all, or the figure refuses to draw "
            "(the cache's own two_writer_hazard: a search-only overwrite would "
            "render panels b, c and d perfectly and silently drop the headline)",
            "all five candidates still FAIL and none passes",
            "the pre-registration is still CONFIRMED on all three tuner winners",
            "box_was_binding True and box_was_harmful False, as separate keys",
            "with_p0's cost improvement is still NaN and not interpretable",
            "the rows on both cost axes come from exactly ONE arm (CH13-R6)",
            "every candidate was gated on the same number of gates",
            "the tie cluster still shares a single error value, which is what "
            "makes drawing it as one mark honest",
            "the chosen point is still the worst of the near-ties on error",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
