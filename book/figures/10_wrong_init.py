"""Figure: being wrong versus being wrong and certain (fig:cs-wrong-init),
sec:cs-wrong.

VISUALIZE-ONLY. Every number is a cell of Cody's committed sweep
`book/figures/data/10_init_sweep.npz`. Nothing is computed here.

Panels(a)/(b) retain the prior-position/trust grid and the matched gate-off
mechanism intervention. Panel(c) is a separate fixed 90-degree heading-error
experiment with eight independent seeds, full posterior6x6 position-velocity
marginal NEES at each output epoch, and 6001 epochs on inclusive[0,60]s.
Its nominal95% ensemble band applies pointwise under a matched Gaussian model.
The temporal medians are descriptive, not whole-arm consistency verdicts.
All three curves exceed the upper reference. At60s the over-confident curve
is below the lower reference and the under-confident curve is above the upper;
last-above timestamps do not establish absence of earlier re-entry.
Correlations and a shared rise do not identify a causal mechanism.

Layout: grid and mechanism panels unchanged. In panel(c), faint traces carry
shape, staggered short rules carry cached temporal medians, a bracket marks a
shared above-reference interval, with clear space above the highest trace for
its descriptive label. Current endpoint scalars and correlations are recorded
in provenance; no NIS band is drawn here.

NON-MONOTONICITY IS DISCLOSED, not smoothed: the street cell (30 m prior) ends
up worse than the city cell (2000 m prior). The cache says why -- what matters
is when P grows past the gate threshold, not how wrong the prior was -- and the
panel says so in four words rather than hiding an out-of-order pair.

SYNTHETIC ARM: 8 seeds of sim.tracker.simulate_tracker_scenario with exact
injected truth, every cell on the same seed set, so cells differ only in their
initial condition. Disclosed in the caption.

Run:  python3 book/figures/10_wrong_init.py
"""
import hashlib
import numpy as np

from matplotlib.patches import Rectangle

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov

NAME = "10_wrong_init"
z = np.load(DATA / "10_init_sweep.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]
# WBOX is 0.9 alpha, which is right over data (the mark stays faintly readable)
# and wrong over a gridline behind 6.6 pt type, where the surviving 10 % reads
# as a rule struck through the word. Opaque copy for labels that sit on the grid.
WBOX_SOLID = dict(WBOX, alpha=1.0)


def S(key):
    return float(z[key])


TIERS = [("truth", "exact"), ("lane", "lane"), ("side_of_street", "side of street"),
         ("street", "street"), ("city", "city")]
TRUST = [("honest", "honest"), ("underconfident", "under-confident"),
         ("overconfident", "over-confident")]

warm = np.array([[S(f"gridB__{t}_{u}__warm_p50_m_median") for u, _ in TRUST]
                 for t, _ in TIERS])
never = np.array([[S(f"gridB__{t}_{u}__n_never_settled") for u, _ in TRUST]
                  for t, _ in TIERS])
nseeds = int(S("gridB__truth_honest__n_seeds"))
radius = [S(f"gridB__{t}_honest__tier_radius_m") for t, _ in TIERS]

# --- asserts: the shapes this figure asserts, checked against the cache ------
FAIL = never > 0
# (1) every failing cell is in the over-confident column ...
assert not FAIL[:, [0, 1]].any(), FAIL
# (2) ... and only at the two coarsest prior errors.
assert FAIL[:, 2].tolist() == [False, False, False, True, True], FAIL
# (3) the chapter's count of never-settling cells is over the WHOLE sweep, and
#     this panel shows two of them; the other three are gridC's.
assert int(S("headline__n_cells_with_a_never_settling_seed")) == 5
# (4) the non-monotone pair the panel discloses is really there.
assert warm[3, 2] > warm[4, 2]

TRUST_TRACE = [("honest", "honest", SLATE),
               ("overconfident", "over-confident", CORAL),
               ("underconfident", "under-confident", AMBER)]
NEES = {k: (np.asarray(z[f"fig_nees_t_s__{k}"], float),
            np.asarray(z[f"fig_nees_ens__{k}"], float)) for k, _, _ in TRUST_TRACE}
CHI_LO, CHI_HI = S("nees_chi2_lo"), S("nees_chi2_hi")
# the band really is a chi-square interval, and this pins the dof the cache
# never states: chi2(6 x 8 seeds) / 8 reproduces both bounds.
from scipy.stats import chi2 as _chi2          # noqa: E402
_dof, _n = 6, nseeds
assert np.isclose(_chi2.ppf(0.025, _dof * _n) / _n, CHI_LO, atol=5e-3)
assert np.isclose(_chi2.ppf(0.975, _dof * _n) / _n, CHI_HI, atol=5e-3)
# Cached time medians are descriptive; comparisons do not certify an arm.
_meds = {k: S(f"nees_ens_median_transient__{k}") for k, _, _ in TRUST_TRACE}
_ends = {k: S(f"nees_ens_final_transient__{k}") for k, _, _ in TRUST_TRACE}
assert CHI_LO <= _meds["honest"] <= CHI_HI, _meds
assert CHI_LO <= _meds["overconfident"] <= CHI_HI, _meds
assert _meds["underconfident"] > CHI_HI, _meds

MECH = [("mech_street_overconfident", "street prior,\nover-confident"),
        ("mech_city_overconfident", "city prior,\nover-confident"),
        ("mech_h180_city_overconfident", "city prior $+$ $180^\\circ$ heading,\nover-confident")]
on = np.array([S(f"headline__{k}_gate_on__warm_p50_m") for k, _ in MECH])
off = np.array([S(f"headline__{k}_gate_off__warm_p50_m") for k, _ in MECH])
assert (on > 1000 * off).all(), (on, off)

# THE COMMON-MODE WINDOW IS A PLACEMENT, NOT A PRINTED STATISTIC. The three
# arms all sit above the band over one long stretch of the transient, and the
# bracket in (c) marks it -- but its edges are set by the phase of the 1 Hz
# sawtooth, so no number is printed for them (same reason the panel compares
# transient MEDIANS and not final samples). Computed here so the bracket tracks
# the arrays if the cache is re-emitted, and ASSERTED so the word "all three"
# on the page is checked rather than eyeballed.
_tt0 = np.asarray(z["fig_nees_t_s__honest"], float)
_stack = np.array([NEES[k][1] for k, _, _ in TRUST_TRACE])
_all_above = _stack.min(axis=0) > CHI_HI
_runs, _s = [], None
for _i, _a in enumerate(_all_above):
    if _a and _s is None:
        _s = _i
    if not _a and _s is not None:
        _runs.append((_s, _i - 1))
        _s = None
if _s is not None:
    _runs.append((_s, len(_all_above) - 1))
_cm_a, _cm_b = max(_runs, key=lambda r: r[1] - r[0])
CM_T0, CM_T1 = _tt0[_cm_a], _tt0[_cm_b]
assert (_stack[:, _cm_a:_cm_b + 1] > CHI_HI).all()
assert CM_T1 - CM_T0 > 10.0, (CM_T0, CM_T1)
# ... AND THE EXCEPTION, WHICH THE FIRST VERSION OF THIS LABEL DID NOT SAY.
# "all three rise and return together" was half true and half false: they rise
# together, but only two come back. The cache publishes each arm's LAST sample
# above the band, and the under-confident arm's is the window's own last sample
# -- it is CENSORED, still outside when the record stops. Read the three, and
# assert the shape the label states so the sentence is checked, not eyeballed.
_last_above = {k: S(f"nees_excursion__{k}__last_above_band_s")
               for k, _, _ in TRUST_TRACE}
_t_end = float(_tt0[-1])
UC_LAST_ABOVE = _last_above["underconfident"]
# the under-confident arm is still out at the last sample (censored) ...
assert abs(UC_LAST_ABOVE - _t_end) < 0.05, (UC_LAST_ABOVE, _t_end)
# ... and the other two last exceed the upper reference before the end.
# The over-confident endpoint is below the LOWER reference, not inside the band.
assert _last_above["honest"] < _t_end - 1.0, _last_above
assert _last_above["overconfident"] < _t_end - 1.0, _last_above

# HEIGHT IS THE BINDING CONSTRAINT ON THIS ONE. At a 5.95 in canvas the float
# rendered 396 pt tall and overflowed its page by 41.7 pt against a 16-line
# caption (Judge MF3). The canvas WIDTH is what sets type size on the page, so
# every pt of this reduction comes out of vertical air -- panel spacing, the
# grid's row pitch, and a three-line footer in (a) that is now two -- and no
# glyph in the figure gets smaller.
f, (axg, axm, axc) = fig(3, 1, figsize=(5.0, 5.02),
                         gridspec_kw={"height_ratios": [2.05, 1.20, 1.32],
                                      "hspace": 0.40,
                                      "left": 0.215, "right": 0.975,
                                      "top": 0.925, "bottom": 0.078})

# ── (a) the grid: prior error x how confident the prior claims to be ─────────
axg.set_xlim(-0.5, len(TRUST) - 0.5)
axg.set_ylim(len(TIERS) - 0.5, -0.5)
axg.set_xticks(range(len(TRUST)))
axg.set_xticklabels([lab for _, lab in TRUST], fontsize=7.0, color=INK)
axg.set_yticks(range(len(TIERS)))
axg.set_yticklabels(["%s (%g\\,m)" % (lab, r) for (_, lab), r in zip(TIERS, radius)],
                    fontsize=6.8, color=INK)
axg.tick_params(which="both", length=0, pad=3.0)
axg.minorticks_off()
axg.xaxis.set_ticks_position("top")
axg.xaxis.set_label_position("top")
for sp in axg.spines.values():
    sp.set_visible(False)
axg.grid(False)

for i in range(len(TIERS)):
    for j in range(len(TRUST)):
        bad = FAIL[i, j]
        face = tint(CORAL, 0.70) if bad else tint(TEAL, 0.90)
        axg.add_patch(Rectangle((j - 0.46, i - 0.43), 0.92, 0.86,
                                facecolor=face, edgecolor="none", zorder=1))
        v = warm[i, j]
        txt = (f"{v/1000:.0f}\\,km" if v >= 1000 else
               (f"{v:.0f}\\,m" if v >= 10 else f"{v:.2f}\\,m"))
        axg.text(j, i - (0.13 if bad else 0.0), txt, ha="center", va="center",
                 zorder=3, fontsize=8.2 if bad else 7.0,
                 color=INK if bad else NEUTRAL_GRAY)
        if bad:
            axg.text(j, i + 0.20,
                     "%d of %d seeds never settled" % (never[i, j], nseeds),
                     ha="center", va="center", fontsize=6.2, color=CORAL, zorder=3)

axg.set_ylabel("prior position error", fontsize=7.6, labelpad=44)
axg.text(0.5, 1.125, "how confident $\\mathbf{P}_0$ claims to be",
         transform=axg.transAxes, ha="center", va="bottom", fontsize=7.6,
         color=INK)
axg.text(1.0, -0.050,
         "cells: warm-span median error over %d seeds. The street row is worse than the\n"
         "city row because what matters is when $\\mathbf{P}$ grows past the gate, not "
         "how wrong the prior was."
         % nseeds,
         transform=axg.transAxes, fontsize=6.4, color=NEUTRAL_GRAY,
         ha="right", va="top", linespacing=1.4)

# ── (b) the mechanism: the same cells with the gate disabled ─────────────────
ypos = np.arange(len(MECH))[::-1]
for y, v_on, v_off, (_, lab) in zip(ypos, on, off, MECH):
    axm.plot([v_off, v_on], [y, y], "-", color=tint(NEUTRAL_GRAY, 0.72),
             lw=1.0, zorder=1, solid_capstyle="round")
    axm.plot([v_off], [y], "o", color=TEAL, ms=4.6, zorder=4)
    axm.plot([v_on], [y], "o", color=CORAL, ms=4.6, zorder=4)
    # zorder 2: over the grid, UNDER the two dots -- at zorder 6 the white bbox
    # sliced the top off every "gate off" marker.
    axm.text(0.45, y + 0.26, lab.replace("\n", " "), fontsize=6.4, color=INK,
             ha="left", va="bottom", bbox=WBOX, zorder=2)
axm.set_xscale("log")
axm.set_xlim(0.40, 6.0e5)
axm.set_ylim(-2.60, len(MECH) + 0.15)
axm.set_yticks([])
axm.tick_params(axis="x", which="minor", length=0)
axm.tick_params(axis="x", labelsize=6.8)
axm.set_xlabel("warm-span median horizontal error (m, log scale)", fontsize=7.4)
axm.grid(False)
axm.grid(axis="x", alpha=0.20, lw=0.35)
axm.spines["left"].set_visible(False)
# left-anchored, not centred: centred on the first teal dot its white bbox
# reached back over the panel tag and erased the top of "(b)".
# ... and their bbox is FULLY opaque, not WBOX's 0.9: at 0.9 the decade
# gridline behind each header showed through the type as a 10 % ghost, which at
# 6.6 pt reads as a stroke through the word (Vista).
axm.text(off[0], len(MECH) - 0.08, "gate off", color=TEAL, fontsize=6.6,
         ha="left", va="bottom", bbox=WBOX_SOLID, zorder=6)
axm.text(on[0], len(MECH) - 0.08, "gate on", color=CORAL, fontsize=6.6,
         ha="center", va="bottom", bbox=WBOX_SOLID, zorder=6)

axg.text(0.0, 1.125, "(a)", transform=axg.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
axm.text(0.0, 1.02, "(b)", transform=axm.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom", zorder=9)

# THE one annotation, on the panel that carries the mechanism
# y = -2.30, not -2.50: at -2.50 the white bbox's bottom pad reached the axes
# floor and ERASED a 3 in run of the x spine, which is a stroke the reader needs.
axm.text(5.6e5, -2.30,
         "an over-confident prior does not fail by being wrong:\n"
         "it rejects the fixes that would have corrected it",
         fontsize=6.6, color=INK, ha="right", va="bottom", linespacing=1.45,
         bbox=WBOX, zorder=6)

# ── (c) the consistency arm: does the reported covariance match the error? ───
# The three traces very nearly coincide and sawtooth with every fix, so the
# TRACES carry the shape (context tier) and each arm's transient MEDIAN carries
# the comparison (hero tier). Trying to tell three coincident sawtooths apart by
# colour would have been a legend pretending to be a reading.
axc.axhspan(CHI_LO, CHI_HI, color=tint(NEUTRAL_GRAY, 0.92), lw=0, zorder=0)
for key, lab, col in TRUST_TRACE:
    tt, vv = NEES[key]
    axc.plot(tt, vv, "-", color=tint(col, 0.55), lw=0.7, alpha=0.85, zorder=3)
# the three medians sit within 2.7 of one another, so per-bar labels stack on
# top of each other and per-bar labels at the right edge grew the canvas past
# the include width. The bars go where the traces are lowest and the three
# numbers are read out once, in the note.
# ... and they are staggered along x, because honest (7.6) and over-confident
# (7.3) differ by 0.3 on a 42-unit axis -- 0.6 pt on the page -- so drawn at the
# same x they merge into one bar and the panel silently shows two arms, not
# three.
for _i, (key, lab, col) in enumerate(TRUST_TRACE):
    _x0 = 1.0 + 5.6 * _i
    axc.plot([_x0, _x0 + 4.6], [_meds[key]] * 2, "-", color=col, lw=2.0,
             zorder=6, solid_capstyle="round")

axc.set_xlim(0, 60)
# HEADROOM IS THE ANNOTATION'S ROOM, not empty acreage: the traces top out at
# 39.3, and everything above that is the common-mode bracket and the two key
# lines. Nothing here sits on data -- the envelope is under 20 for t < 40 s,
# which is what puts both key lines at x < 41 s.
axc.set_ylim(0, 60)
axc.set_yticks([0, 10, 20, 30, 40, 50])
axc.set_xlabel("time from power-on (s)", fontsize=7.4)
axc.set_ylabel("PV ensemble NEES", fontsize=7.4)
axc.tick_params(labelsize=6.8)
axc.tick_params(which="minor", length=0)
axc.grid(False)
axc.text(0.0, 1.03, "(c)", transform=axc.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
# Nominal pointwise band label stays clear of the traces and median rules.
_bl = axc.text(8.0, 16.2,
               "nominal band: %.1f--%.1f" % (CHI_LO, CHI_HI),
               fontsize=6.2, color=NEUTRAL_GRAY, ha="left", va="bottom",
               zorder=8)
# the leader drops from the label's RIGHT end, not its left: dropped on the left
# it ran into the three median bars (which occupy t = 1-16.8 at y = 7.3-10.1) and
# stopped there, pointing at a bar instead of at the band. From t = 23.5 down to
# t = 20.5 the column is empty (envelope under 8.5) all the way to the band's own
# top edge, so the leader lands on the thing it names.
axc.annotate("", xy=(20.5, CHI_HI + 0.30), xytext=(23.5, 15.9),
             arrowprops=dict(arrowstyle="-", lw=0.6, color=NEUTRAL_GRAY,
                             connectionstyle="arc3,rad=0.22"), zorder=7)
f.canvas.draw()
# it has to STOP before the traces climb into its own row: they first reach
# y = 14 at about t = 28 s, and the label is interpolated from cache scalars, so
# a re-emission could lengthen it with nobody editing this file.
_bl_x1 = _bl.get_window_extent().transformed(axc.transData.inverted()).x1
assert _bl_x1 < 27.5, ("the band label now reaches the rising traces", _bl_x1)
# Shared excursion placement follows plotted data; endpoint wording is censored.
_cm_y = 51.0
axc.plot([CM_T0, CM_T1], [_cm_y] * 2, "-", color=NEUTRAL_GRAY, lw=0.7,
         zorder=7, solid_capstyle="butt")
for _e in (CM_T0, CM_T1):
    axc.plot([_e, _e], [_cm_y - 1.4, _cm_y], "-", color=NEUTRAL_GRAY, lw=0.7,
             zorder=7)
_cm_txt = axc.text(59.4, _cm_y + 1.4,
                   "shared rise; under-confident exceeds the upper reference at %.0f\\,s" % UC_LAST_ABOVE,
                   fontsize=6.2, color=INK, ha="right", va="bottom", zorder=8)
# THIS LABEL IS THE WIDEST STROKE IN THE FIGURE, so it is MEASURED rather than
# trusted. Right-anchored at 59.4 it reaches left by its own width, and the
# canvas here is on a tight bbox: a string one word longer would push past the
# spine and grow the emitted page, which shrinks EVERY glyph in the figure to
# buy those words. The number in it comes from the cache, so a re-emission can
# lengthen it without anyone editing this file -- hence an assert and not a
# comment. Fails loudly instead of silently costing type size.
f.canvas.draw()
_cm_x0 = _cm_txt.get_window_extent().transformed(axc.transData.inverted()).x0
assert _cm_x0 > 1.2, ("the common-mode label now reaches the y spine; shorten "
                      "it rather than letting it grow the canvas", _cm_x0)
# THE ENCODING, in one gray line instead of three. What the old three-line note
# said about the traces, the bars and which median leaves the band is the
# caption's own text almost word for word; a footer keys what is ON the page.
axc.text(1.0, 37.0, "bars: temporal medians, no whole-arm verdict",
         fontsize=6.2, color=NEUTRAL_GRAY, ha="left", va="center", zorder=8,
         bbox=WBOX)
# THE COLOUR KEY, and it is the only way this panel can carry one. The three
# medians differ by 2.8 on a 42-unit axis, so a direct label per bar cannot be
# separated vertically, and laid out along x the three names need 26 of the 27
# x-units that are clear of the traces. So the names are set as three COLOURED
# runs on one line, measured off the renderer rather than estimated, which keys
# the bars AND the traces in one row of type and adds no furniture.
f.canvas.draw()
_kx = 1.0
for _j, (key, lab, col) in enumerate(TRUST_TRACE):
    _s = "%s %.1f" % (lab, _meds[key]) + ("," if _j < len(TRUST_TRACE) - 1 else "")
    _t = axc.text(_kx, 30.5, _s, fontsize=6.2, color=col, ha="left",
                  va="center", zorder=9, bbox=WBOX)
    f.canvas.draw()
    _kx = _t.get_window_extent().transformed(axc.transData.inverted()).x1 + 0.9

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.tracker.simulate_tracker_scenario, 8 seeds "
                     "(20260822..20260829), 180 s each, exact injected truth; "
                     "every cell on the SAME seed set",
        "dataset": "no corpus: the synthetic arm of the 10_init_sweep grid "
                   "(disclosed in the caption)",
        "version": "book/code/ch10/10_init_sweep.py -> 10_init_sweep.npz",
        "license": "n/a (generated)",
        "cached_array": "book/figures/data/10_init_sweep.npz",
        "cache_sha256": hashlib.sha256((DATA / "10_init_sweep.npz").read_bytes()).hexdigest(),
        "producer_provenance": "book/figures/data/10_init_sweep.prov.json",
        "cache_key": "gridB__{tier}_{trust}__warm_p50_m_median, "
                     "gridB__{tier}_{trust}__n_never_settled, "
                     "gridB__{tier}_honest__tier_radius_m, "
                     "headline__mech_{cell}_gate_{on,off}__warm_p50_m, "
                     "headline__n_cells_with_a_never_settling_seed",
        "note": "Prior-position/trust grid and matched gate-off intervention unchanged. Panel(c) is the separate fixed 90-degree heading-initialization experiment, full posterior6x6 PV marginal NEES over eight independent seeds at each output epoch. Named transient medians are descriptive correlated-time summaries; no whole-arm consistency verdict or causal attribution from correlations. Accuracy, settling and mechanism-control arrays unchanged in the 2026-09-12 diagnostic repair. " + str(z["span"]),
    },
    seed="20260822..20260829 (8 seeds, cache-side)",
    params={
        "nees_definition": str(z["nees_definition"]),
        "nees_excursion_interpretation": str(z["nees_excursion_cause"]),
        "nees_excursion_last_above_s": _last_above,
        "caption_panel_c_proposal": "Panel(c) is a separate synthetic fixed 90-degree heading-initialization experiment: full posterior six-dimensional position-velocity ensemble NEES across eight independent seeds, on 6001 epochs over 0–60s. The nominal 95%% pointwise reference is [%.2f,%.2f]. Temporal medians are %.2f,%.2f,%.2f for honest, over-confident and under-confident priors; these descriptive correlated-time summaries have no asserted chi-square law or whole-arm consistency verdict. All curves cross the upper reference; at60s over-confident lies below the lower reference and under-confident above the upper. A shared rise or transient correlations do not identify a cause." % (CHI_LO,CHI_HI,_meds["honest"],_meds["overconfident"],_meds["underconfident"]),
        "alt_panel_c_proposal": "Three full position-velocity ensemble NEES traces exceed a nominal pointwise band during the first minute. Staggered marks show descriptive temporal medians; the final over-confident value falls below the lower reference, while under-confident remains above the upper reference at the displayed endpoint.",
        "tiers_m": {t: r for (t, _), r in zip(TIERS, radius)},
        "trust_levels": [t for t, _ in TRUST],
        "warm_p50_m_median": {f"{t}_{u}": float(warm[i, j])
                              for i, (t, _) in enumerate(TIERS)
                              for j, (u, _) in enumerate(TRUST)},
        "n_never_settled": {f"{t}_{u}": int(never[i, j])
                            for i, (t, _) in enumerate(TIERS)
                            for j, (u, _) in enumerate(TRUST)},
        "n_seeds": nseeds,
        "gate_on_warm_p50_m": on.tolist(),
        "gate_off_warm_p50_m": off.tolist(),
        "gate_cells": [k for k, _ in MECH],
        "n_cells_with_a_never_settling_seed": int(
            S("headline__n_cells_with_a_never_settling_seed")),
        "n_cells_total": int(S("headline__n_cells_total")),
        "transient_rejection_frac_overconfident_median":
            S("headline__transient_rejection_frac_overconfident_median"),
        "transient_rejection_frac_honest_median":
            S("headline__transient_rejection_frac_honest_median"),
        "nees_chi2_band": [CHI_LO, CHI_HI],
        "nees_band_dof_inferred": 6,
        "nees_ens_median_transient_drawn": _meds,
        "nees_ens_final_transient_NOT_drawn": _ends,
        "nees_ens_at_t0": {k: S(f"nees_ens_at_t0__{k}") for k, _, _ in TRUST_TRACE},
        # A PLACEMENT, NOT A PUBLISHED STATISTIC. The bracket in (c) spans the
        # longest run over which ALL THREE arms sit above the band; the edges
        # are set by the phase of the 1 Hz sawtooth, so they are recorded here
        # and never printed on the page.
        "common_mode_bracket_s_NOT_PRINTED": [float(CM_T0), float(CM_T1)],
        "rendered_pt_at_linewidth": [397.49, 345.56],
        "folded_figure_label": "fig:cs-convergence (Maestro ruling 2026-08-22: "
                               "drawn as panel (c) here, no new float)",
    },
)
