"""Figure: dead reckoning with and without the platform's own signals
(fig:mm-control), sec:mm-control.

VISUALIZE-ONLY. Everything is read from the committed cache
`book/figures/data/07_can_control.npz`: real comma2k19 segment
b0c9d2329ad1606b|2018-07-29--11-17-20/4 (named by id, never by row index --
R4.9), in the shared local NED frame `fig_frame`, the same frame and the same
segment as fig:mm-classical-zoo. All three arms start from ONE state, the aided
filter's own estimate at `fig_dr_start_s`, after which no fix reaches any of
them, and none is ever shown the pose.

THREE ARMS, NOT TWO, because the cache says the two-arm comparison cannot answer
the question it raises (`fig_arms`): inertial only; the kinematic bicycle driven
by the bus's speed AND steering; and bus speed with inertial heading. The third
isolates WHICH CHANNEL of the control input is carrying the result.

RE-RENDERED 2026-09-22 against Cody's RW2-R7 re-emit (fix-to-pose timing fixed at
source). THIS PLAN CARRIES NO METRE OR RATIO VALUES ANY MORE: the 2026-08-22
version quoted 90 / 47 / 17 m, 2.4 %, 3.96x and a "steering gap in the WRONG
direction", and every one of them went stale under the re-emit while the code
kept reading the right keys. The drawing prints only cache values; the sidecar
records them.

WHAT THE DRAWING ASSERTS (each is a live assert below, not a description):
  * the spread OPENS with the coast: the 30 s inertial/odogyro gap is more than
    twice the 5 s spread (the annotation prints both, read from the cache's own
    summary scalars, asserted against the arrays);
  * at the longest coast the order is inertial > bicycle > odogyro, and the
    drawn placement's final errors follow the same order;
  * bus speed with inertial heading beats inertial alone at EVERY coast swept.
  * (Tracer's re-based caption, RW2-R8) the full ordering odogyro < bicycle <
    inertial holds at five of six coasts with 10 s the named exception, and the
    30 s inertial and odogyro bands are disjoint.
  NOT asserted any more, because the re-emitted arrays refute it: "BOTH bus-driven
  arms beat inertial at every coast". The bicycle arm's median is ABOVE inertial's
  at some coasts (derived below as BIKE_LOSES_AT, published in the sidecar and
  flagged to the caption's owner). The drawing shows it; no annotation hides it.

WHICH CHANNEL PAYS: the bicycle and speed-plus-gyro arms share the bus speed and
differ ONLY in the heading source, so their gap is the steering channel. Its
size and direction at each coast are in the sidecar (which_channel_*); the two
direct labels carry the structure and the ratio is left to the caption's owner.

INSURANCE (settled vs unsettled start) is a separate claim on a separate axis,
carried by the caption from the startq keys; the sidecar records them.

ONE CACHE STRING IS STALE against the value it describes and is NOT quoted
here: `definitions["fig_bias_estimate_effect_x"]` hardcodes "0.052" while the
emitted key differs (value recorded in the sidecar). Flagged to the cache owner.
(The older stale `headline` string is gone from the re-emitted cache.)

Run:  python3 book/figures/07_control_input.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/07_control_input.py  (FAST cache -> scratch dir)
"""
import os
import tempfile
from pathlib import Path

import hashlib

import numpy as np
import plotstyle

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov

ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
if ARM == "fast":        # smoke render: never overwrite the book PDF or its sidecar
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
NPZ = DATA / ("07_can_control" + ("_fast" if ARM == "fast" else "") + ".npz")
z = np.load(NPZ, allow_pickle=True)

ref = np.asarray(z["fig_ref_ned_xy_m"], float)

ARMS = [
    ("inertial", "inertial alone", WARM_PALETTE[3]),          # amber, as in the diagrams
    ("bicycle", "bus speed\n$+$ steering", WARM_PALETTE[0]),  # slate
    ("odogyro", "bus speed\n$+$ inertial heading", WARM_PALETTE[2]),   # teal
]

cs = np.asarray(z["growth_coast_s"], float)
npl = np.asarray(z["growth_n_placements"], int)
P50 = {k: np.asarray(z[f"growth_{k}_p50_m"], float) for k, _, _ in ARMS}
FIN = {k: float(z[f"fig_{k}_final_err_m"]) for k, _, _ in ARMS}

# ── asserts: every shape this figure asserts, checked against the cache ──────
spread_short = max(v[0] for v in P50.values()) / min(v[0] for v in P50.values())
gap_long = P50["inertial"][-1] / P50["odogyro"][-1]


def claim(ok, msg):
    """Claim asserts bind on the FULL arm; the fast smoke cache only warns."""
    if ARM == "full":
        assert ok, msg
    elif not ok:
        print(f"WARNING ({ARM} arm, smoke only): {msg}")


# (1) the annotation's claim: the gap OPENS with the coast. (Was "indistinguish-
#     able at 5 s", spread < 1.05; the RW2-R7 re-emit puts it at the cache's own
#     shortest-coast scalar, so the printed claim is now the opening, not a tie.)
claim(gap_long > 2.0 * spread_short, "the gap no longer opens with the coast")
# (2) ordered inertial > bicycle > odogyro at the longest coast ...
claim(P50["inertial"][-1] > P50["bicycle"][-1] > P50["odogyro"][-1], "30 s order moved")
# (3) ... and the drawn placement's final errors follow the same order.
claim(FIN["inertial"] > FIN["bicycle"] > FIN["odogyro"], "drawn-placement order moved")
# (4) speed with inertial heading beats inertial alone at EVERY coast swept.
claim(all(P50["inertial"][_j] > P50["odogyro"][_j] for _j in range(len(cs))),
      "odogyro no longer beats inertial at every coast")
# (4b) the bicycle arm: DERIVED, not asserted. Where it loses to inertial is a
#      finding the caption must match; it is published in the sidecar.
BIKE_LOSES_AT = [float(cs[_j]) for _j in range(len(cs))
                 if not P50["inertial"][_j] > P50["bicycle"][_j]]
# (6) THE CAPTION'S CLAIMS as re-based by Tracer on the RW2-R7 re-emit (RW2-R8),
#     each derived from keys: the full ordering odogyro < bicycle < inertial holds
#     at five of six coasts with 10 s the named exception, and the 30 s bands are
#     disjoint (inertial's lowest placement above odogyro's highest).
ORDER_FAILS_AT = [float(cs[_j]) for _j in range(len(cs))
                  if not P50["odogyro"][_j] < P50["bicycle"][_j] < P50["inertial"][_j]]
claim(ORDER_FAILS_AT == [10.0] and len(cs) == 6,
      "caption: the ordering holds at five of six coasts, 10 s excepted (now %s)"
      % ORDER_FAILS_AT)
BANDS_DISJOINT_30 = (float(np.asarray(z["growth_inertial_min_m"], float)[-1])
                     > float(np.asarray(z["growth_odogyro_max_m"], float)[-1]))
claim(BANDS_DISJOINT_30, "caption: the 30 s inertial and odogyro bands are disjoint")
# (5) the published ratio scalars agree with the arrays they summarize.
assert np.isclose(gap_long, float(z["growth_inertial_over_odogyro_longest_x"]))
assert np.isclose(spread_short, float(z["growth_inertial_over_odogyro_shortest_x"]))

f, (axm, axe) = fig(1, 2, figsize=(5.05, 3.30),
                    gridspec_kw={"width_ratios": [1.0, 1.45], "wspace": 0.42,
                                 "left": 0.095, "right": 0.775,
                                 "top": 0.955, "bottom": 0.135})

# ── (a) the tracks, in the shared NED frame (East right, North up) ───────────
axm.plot(ref[:, 1], ref[:, 0], "-", color=NEUTRAL_GRAY, lw=2.0, alpha=0.45,
         solid_capstyle="round", zorder=2)
for key, _, col in ARMS:
    xy = np.asarray(z[f"fig_{key}_ned_xy_m"], float)
    axm.plot(xy[:, 1], xy[:, 0], "-", color=col, lw=1.5, alpha=0.95, zorder=4)
    axm.plot(xy[-1, 1], xy[-1, 0], "o", color=col, ms=4.2, zorder=6)
axm.plot(ref[0, 1], ref[0, 0], "o", color=NEUTRAL_GRAY, ms=4.6, zorder=6)

# adjustable="datalim" keeps the axes BOX at its allocated size (a shrunk box
# would float the (a) tag half a panel below the (b) tag) and pads the data
# range instead, which is where the two labels go.
axm.set_aspect("equal", adjustable="datalim")
axm.set_xlim(float(min(np.asarray(z[f"fig_{k}_ned_xy_m"], float)[:, 1].min()
                       for k, _, _ in ARMS)) - 9.0,
             float(ref[:, 1].max()) + 9.0)
axm.set_xlabel("East (m)", fontsize=8.4)
axm.set_ylabel("North (m)", fontsize=8.4)
axm.tick_params(labelsize=7.2)
axm.grid(False)
axm.text(0.0, 1.005, "(a)", transform=axm.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")
# Two SHORT labels instead of one wide corner note: the wide one was struck by
# the up-leg of the hairpin once the arms spread. "reference" is now a direct
# label on the gray track's own free end, in the track's own colour.
axm.annotate("fixes\nstop here", xy=(ref[0, 1] - 1.5, ref[0, 0] + 3.0),
             xytext=(0.995, 0.995), textcoords="axes fraction", fontsize=6.4,
             color=NEUTRAL_GRAY, ha="right", va="top", linespacing=1.35,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=NEUTRAL_GRAY,
                             connectionstyle="arc3,rad=-0.30"))
axm.text(ref[-1, 1] + 7.0, ref[-1, 0] + 3.0, "reference", fontsize=6.4,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# ── (b) one draw is not the result: final error against coast LENGTH ─────────
# Duration is held fixed within a row and the START slides, which is the only
# comparison the cache permits (`definitions["growth"]`): compare ACROSS a row,
# never down a column of different durations.
# The spread is drawn as DODGED WHISKERS, not as three filled bands: opaque
# min-to-max fills stack in draw order and the last one erases the ones under
# it (the amber arm's spread vanished entirely behind the other two). A whisker
# per arm per coast length occludes nothing. The +-0.7 s dodge is a display
# offset on six discrete coast lengths whose true values are the x ticks.
# WHISKER AND MEDIAN DODGE TOGETHER (Vista). Dodging only the whiskers left
# every whisker floating beside a median that stayed on the tick, so nothing
# said which spread belonged to which arm -- and at the 5 s coast the caret sat
# a full 0.7 s away from the marker it discloses. The dodge is now applied to
# the marker, the connecting line and the whisker alike: one rigid display
# offset per arm on six DISCRETE coast lengths whose true values are the x
# ticks, disclosed in the key. Nothing a reader compares moves relative to
# anything else, because every arm shifts by a constant.
DODGE = {"inertial": -0.7, "bicycle": 0.0, "odogyro": +0.7}
# Any whisker foot below YFLOOR (an earlier cache had one at 0.10 m, a decade
# below every other mark) is clipped to the axis floor and CARETED, never
# silently dropped, and the key names the value. None falls below it after the
# RW2-R7 re-emit, so no caret is drawn; the mechanism stays for the next one.
YFLOOR = 0.95
below = []
for key, label, col in ARMS:
    lo = np.asarray(z[f"growth_{key}_min_m"], float)
    hi = np.asarray(z[f"growth_{key}_max_m"], float)
    x = cs + DODGE[key]          # marker, line and whisker share one offset
    for xi, lv in zip(x, lo):
        if lv < YFLOOR:
            below.append((key, float(xi), lv, col))
    axe.vlines(x, np.maximum(lo, YFLOOR * 1.03), hi, color=tint(col, 0.58),
               lw=0.9, zorder=2)
    # inertial drawn ON TOP: at the 10 s coast its median is the caption's named
    # exception and the bicycle marker half-covered it (Vista3)
    axe.plot(x, P50[key], "-", color=col, lw=1.9, zorder=5.5 if key == "inertial" else 4,
             solid_capstyle="round", marker="o", ms=3.4)
for _, xi, _, col in below:
    axe.plot([xi], [YFLOOR * 1.03], marker="v", ms=2.8, color=tint(col, 0.35),
             zorder=3, clip_on=False)

axe.set_yscale("log")
axe.set_xlim(cs[0] - 2.0, cs[-1] + 2.0)
# the ceiling is fixed at 100 m; assert every whisker top fits under it
assert max(float(np.max(z[f"growth_{k}_max_m"])) for k, _, _ in ARMS) < 100.0
axe.set_ylim(YFLOOR, 100)
# plain 1-2-5 labels, the same convention as the Ch9 log panels (Vista3), not 10^n
from matplotlib.ticker import FixedFormatter, NullLocator
_YT = [1, 2, 5, 10, 20, 50, 100]
axe.set_yticks(_YT)
axe.yaxis.set_major_formatter(FixedFormatter([("%g" % v) for v in _YT]))
axe.yaxis.set_minor_locator(NullLocator())
axe.set_xticks(cs)
axe.set_xticklabels([f"{v:g}" for v in cs], fontsize=7.2)
axe.set_xlabel("coast length (s)", fontsize=8.4)
axe.set_ylabel("final error (m, log scale)", fontsize=8.4)
axe.tick_params(axis="y", labelsize=7.2)
axe.grid(False)
axe.grid(axis="y", alpha=0.20, lw=0.35)
axe.text(0.0, 1.005, "(b)", transform=axe.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# right-edge direct labels, nudged apart so two never touch
ENDS = {k: float(P50[k][-1]) for k, _, _ in ARMS}
order = sorted(ARMS, key=lambda a: ENDS[a[0]])
place, last = {}, -1e9
for key, _, _ in order:
    y = max(ENDS[key], last * 1.75 if last > 0 else ENDS[key])
    place[key], last = y, y
for key, label, col in ARMS:
    axe.text(cs[-1] + 2.6, place[key], label, color=col, fontsize=6.6,
             ha="left", va="center", linespacing=1.3)

# population strip: how many placements each coast length is a median over
tr = axe.get_xaxis_transform()
# the row name goes at the strip's RIGHT END: ha="right" at cs[0]-2.4 put the
# word in the gutter UNDER PANEL (a), where it read as (a)'s (Vista 2026-08-26
# cross-axes escape). At the right end it reads as the row's own unit.
axe.text(cs[-1] + 2.4, -0.155, "placements", transform=tr, ha="left", va="center",
         fontsize=6.2, color=NEUTRAL_GRAY)
for xv, nv in zip(cs, npl):
    axe.text(xv, -0.155, str(int(nv)), transform=tr, ha="center", va="center",
             fontsize=6.4, color=NEUTRAL_GRAY)

# THE one annotation: the gap OPENS with the coast. Both numbers are read from
# the cache's own summary scalars (asserted against the arrays above), and it
# sits in the wedge the fan leaves empty above the short-coast end.
axe.text(0.035, 0.985,
         r"the gap opens with the coast:" "\n"
         + f"{(spread_short - 1) * 100:.1f}" + r"\,\% apart at $5$\,s, "
         + f"{gap_long:.2f}" + r"$\times$ at $30$\,s",   # 2 d.p.: ONE number with the caption
         transform=axe.transAxes, fontsize=6.4, color=INK,
         ha="left", va="top", linespacing=1.45, bbox=WBOX, zorder=8)

# three short lines, never one long one: right-anchored at the panel edge, a
# single line of this length runs out of panel (b) and into panel (a).
KEY = ("whiskers: min to max\n"
       r"arms dodged $\pm0.7$\,s")
if below:
    KEY += ("\n" + r"$\blacktriangledown$ "
            + ", ".join(f"{k} {v:.2f}" + r"\,m at " + f"{xi - DODGE[k]:g}" + r"\,s"
                        for k, xi, v, _ in below))
axe.text(0.985, 0.025, KEY, transform=axe.transAxes, fontsize=6.0,
         color=NEUTRAL_GRAY, ha="right", va="bottom", linespacing=1.35, zorder=8)

save(f, "07_control_input")

if ARM == "full":
  write_prov(
    "07_control_input",
    script="book/figures/07_control_input.py",
    data_source={
        "kind": "real",
        "dataset": "comma2k19 segment b0c9d2329ad1606b|2018-07-29--11-17-20/4 "
                   "(R4.9: named by id; never the flat-highway default segment)",
        "version": "book/code/07_control_inputs.py -> 07_can_control.npz "
                   "(REPUBLISHED 2026-08-22; heading-axis + levelling fix)",
        "license": "MIT (comma2k19)",
        "cached_array": "book/figures/data/07_can_control.npz",
        "cache_sha256": hashlib.sha256(NPZ.read_bytes()).hexdigest(),
        "cache_key": "growth_coast_s, growth_n_placements, "
                     "growth_{inertial,bicycle,odogyro}_{p50,min,max}_m, "
                     "growth_inertial_over_odogyro_{shortest,longest}_x, "
                     "fig_ref_ned_xy_m, fig_{inertial,bicycle,odogyro}_ned_xy_m, "
                     "fig_{...}_final_err_m, fig_{...}_p50_err_m, fig_frame",
        "note": "Three dead-reckoning arms from ONE state (the aided filter's own "
                "estimate at the coast start) and one evaluator, with no fix "
                "reaching any arm afterwards and none ever shown the pose. The "
                "reference is the dataset's vision-aided PSEUDO-truth, so the "
                "figure is read as gaps between arms rather than as absolute "
                "error. The bus's published speed IS the mean of the wheel speeds "
                "(R4.10), so it is not a second independent source, and steering "
                "angle is a COMMAND rather than a measurement of what the vehicle "
                "did. Same segment and same NED frame as fig:mm-classical-zoo. "
                "RE-RENDERED on the RW2-R7 re-emit (2026-09-22): the arms are "
                f"{(spread_short - 1) * 100:.1f} % apart at the shortest coast and "
                f"{gap_long:.2f}x apart (inertial over odogyro) at the longest. "
                "The bicycle arm's median is NOT below inertial's at coast(s) "
                f"{BIKE_LOSES_AT} s (derived; flagged to the caption owner). ONE "
                "CACHE STRING IS STALE and NOT quoted here: the definition of "
                "fig_bias_estimate_effect_x hardcodes 0.052 against an emitted "
                f"{float(z['fig_bias_estimate_effect_x']):.4f}. " + str(z["span"]),
    },
    seed=None,
    params={
        "segment_id": str(z["fig_segment_id"]),
        "frame": str(z["fig_frame"]),
        "coast_start_s": float(z["fig_dr_start_s"]),
        "coast_s": float(z["fig_dr_coast_s"]),
        "initial_heading_deg": float(z["fig_initial_heading_deg"]),
        "distance_over_segment_m": float(z["fig_distance_m"]),
        "drawn_placement_arms": {
            k: {"p50_err_m": float(z[f"fig_{k}_p50_err_m"]), "final_err_m": FIN[k]}
            for k, _, _ in ARMS},
        "growth_coast_s": cs.tolist(),
        "growth_n_placements": npl.tolist(),
        "growth_p50_m": {k: P50[k].tolist() for k, _, _ in ARMS},
        "growth_min_max_m": {k: [np.asarray(z[f"growth_{k}_min_m"], float).tolist(),
                                 np.asarray(z[f"growth_{k}_max_m"], float).tolist()]
                             for k, _, _ in ARMS},
        "annotated_spread_shortest_coast_x": spread_short,
        "annotated_gap_longest_coast_x": gap_long,
        "which_channel_steering_gap_at_30s_x":
            float(P50["bicycle"][-1] / P50["odogyro"][-1]),
        "which_channel_bicycle_over_odogyro_p50_x_by_coast":
            (P50["bicycle"] / P50["odogyro"]).tolist(),
        "bicycle_not_below_inertial_at_coast_s": BIKE_LOSES_AT,
        "ordering_odogyro_bicycle_inertial_fails_at_coast_s": ORDER_FAILS_AT,
        "bands_disjoint_at_longest_coast": {
            "inertial_min_m": float(np.asarray(z["growth_inertial_min_m"], float)[-1]),
            "odogyro_max_m": float(np.asarray(z["growth_odogyro_max_m"], float)[-1]),
            "disjoint": bool(BANDS_DISJOINT_30)},
        "drawn_placement_final_err_m": {k: FIN[k] for k, _, _ in ARMS},
        "drawn_coast_p50_err_m": {k: float(z[f"fig_{k}_p50_err_m"]) for k, _, _ in ARMS},
        "startq_settled_vs_unsettled_inertial_p50_m": [
            float(z["startq_settled_inertial_p50_m"]),
            float(z["startq_unsettled_inertial_p50_m"])],
        "startq_n": [int(z["startq_settled_n"]), int(z["startq_unsettled_n"])],
        "startq_unsettled_over_settled_p50_x": {
            k: float(z[f"startq_{k}_unsettled_over_settled_p50_x"])
            for k, _, _ in ARMS},
        "bias_estimate_effect_x_p50_min_max": [
            float(z["bias_estimate_effect_x_p50"]),
            float(z["bias_estimate_effect_x_min"]),
            float(z["bias_estimate_effect_x_max"])],
        "bias_estimate_helps_count_of_n": [int(z["bias_estimate_helps_count"]),
                                           int(z["bias_estimate_n_placements"])],
        "steering_ratio_fitted": float(z["steering_ratio_fitted"]),
        "cache_strings_flagged_stale": ["definitions.fig_bias_estimate_effect_x"],
    },
)
