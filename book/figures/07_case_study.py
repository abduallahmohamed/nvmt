"""Figure: the same sixty-second outage, masked at four points on one real
pedestrian route (fig:mm-case-study), sec:mm-case-study.

VISUALIZE-ONLY. Every track and every bar is read from the committed cache
`book/figures/data/07_case_study.npz`. The `fig_*_xy_m` series are the SAME run
objects the table was scored from, published rather than recomputed, so a drawn
track cannot disagree with the number beside it. Route S2/TEST_06, a walk by the
HELD-OUT subject, against the independent foot reference, with the 2-D alignment
fixed on the full-fix run so re-alignment cannot absorb the drift.

THE SWEEP IS THE ARTIFACT (R4.21(i)-FINAL), so panel (b) is the whole four-point
sweep drawn cell for cell from `sweep_json`, and panel (a) is one named
placement -- the 120 s window, marked in the cache by `fig_outage_t0_s`.

THE DRAWN SPAN is the cache's own `fig_recommended_window_s`, not the outage
alone: it carries 20 s of lead-in before the fixes stop and 40 s of lead-out
after they return, so the reader sees the divergence AND the re-acquisition
rather than four tracks that begin apart for no visible reason.

SCALE, decided deliberately and labelled rather than clipped, per the cache's
`figure_scale_warning`. The coast run reaches `fig_coast_max_err_m` inside the
outage while the three fused runs stay near ten metres, so on shared axes the
coast flattens the others into one line -- a property of the data, not of the
plot. The main map keeps the FULL extent so the excursion is shown at its real
size, and an inset re-draws the same span at the survivors' own scale. Neither
is silently cropped.

FOUR SERIES, NOT THREE: the raw-covariance run stays in both panels. It loses to the recalibrated arm at
all four placements, which is the disclosed result, and dropping it would be the
cherry-pick the prose refuses. The two anti-complacency placements are marked:
at 180 s the coast run is the lowest in its group, and at 240 s the
learned-recalibrated run is.

PANEL (b) IS A DOT PLOT, NOT A BAR CHART, because its axis is logarithmic. A bar
encodes its value in its LENGTH, and on a log axis that length is a logarithm --
the 78.3 m coast bar read about twice the 11.3 m one when it is 6.9 times it. A
dot encodes position only, which is what a log axis carries honestly, and the
hairline joining a placement's four dots makes the two INVERTED profiles the
shape the eye catches.

Run:  python3 book/figures/07_case_study.py
"""
import hashlib
import json

import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.axes_grid1.inset_locator import inset_axes, mark_inset

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint, scaffold)
from provenance import write_prov

NPZ = DATA / "07_case_study.npz"
z = np.load(NPZ, allow_pickle=True)

t = np.asarray(z["fig_t_s"], float)
ref = np.asarray(z["fig_ref_xy_m"], float)
mask = np.asarray(z["fig_outage_mask"], bool)
T0, T1 = float(z["fig_outage_t0_s"]), float(z["fig_outage_t1_s"])
WINDOWS = np.asarray(z["fig_sweep_outage_windows_s"], float)
W0, W1 = (float(v) for v in z["fig_recommended_window_s"])
win = (t >= W0) & (t <= W1)                 # the span the cache recommends drawing

# coast = coral (the failure), CV = slate, learned recal = teal, learned raw = amber
RUNS = [
    ("fig_coast_xy_m", "inertial coast", "coast_p50_m", WARM_PALETTE[1]),
    ("fig_cv_xy_m", "constant velocity", "cv_p50_m", WARM_PALETTE[0]),
    ("fig_learned_recal_xy_m", "learned, recalibrated", "recal_p50_m", WARM_PALETTE[2]),
    ("fig_learned_raw_xy_m", "learned, raw", "raw_p50_m", WARM_PALETTE[3]),
]
SWEEP = json.loads(str(z["sweep_json"]))

f, (axm, axb) = fig(2, 1, figsize=(5.15, 5.05),
                    gridspec_kw={"height_ratios": [1.55, 1.0], "hspace": 0.30,
                                 "left": 0.105, "right": 0.985,
                                 "top": 0.975, "bottom": 0.085})

# ══════════ (a) one placement, at full extent, with the survivors inset ══════
def draw_map(ax, zoom, context=True):
    # the reference over the drawn span, with the masked minute picked out
    if context:
        ax.plot(ref[win, 0], ref[win, 1], "-", color=NEUTRAL_GRAY, lw=1.5,
                alpha=0.38, solid_capstyle="round", zorder=2)
    ax.plot(ref[mask, 0], ref[mask, 1], "-", color=NEUTRAL_GRAY, lw=3.0,
            alpha=0.55, solid_capstyle="round", zorder=3)
    for key, _, _, col in RUNS:
        xy = np.asarray(z[key], float)
        if context:
            # lead-in and lead-out: thin AND dashed, so the fix-fed stretches read
            # as context. Dashed specifically because the coast run's re-acquisition
            # is one long straight chord back to the route: solid, it read as a
            # stray stroke; dashed, it reads as the jump it is.
            ax.plot(xy[win, 0], xy[win, 1], "-", color=col, lw=0.7, alpha=0.45,
                    zorder=4, dashes=(3.0, 2.0))
        # the outage itself: the only stretch the process model drives
        ax.plot(xy[mask, 0], xy[mask, 1], "-", color=col, lw=1.9 if zoom else 1.6,
                alpha=0.95, zorder=5)
        ax.plot(xy[mask][-1, 0], xy[mask][-1, 1], "o", color=col,
                ms=4.4 if zoom else 3.6, zorder=6)
    ax.plot(ref[mask][0, 0], ref[mask][0, 1], "o", color=INK, ms=4.2, zorder=7)
    ax.set_aspect("equal")
    ax.grid(False)


draw_map(axm, zoom=False)
axm.tick_params(labelsize=7.2)
# NOT "East/North": this frame is FITTED (align_trajectory_2d onto the foot
# reference, then held fixed), so it is a local metric frame with no compass
# meaning. The comma2k19 maps say North/East because THEIR cache publishes a
# `frame` key declaring local NED; this cache publishes none, and Ch6's ULISS
# map (06_benchmark) labels the same quantity the same way.
axm.set_xlabel("local frame, x (m)", fontsize=8.4)
axm.set_ylabel("local frame, y (m)", fontsize=8.4)
axm.text(0.0, 1.005, "(a)", transform=axm.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# the other three placements, marked on the route they were masked from
for w0, w1 in WINDOWS:
    if abs(w0 - T0) < 1e-6:
        continue
    seg = (t >= w0) & (t <= w1)
    axm.plot(ref[seg, 0], ref[seg, 1], "-", color=NEUTRAL_GRAY, lw=2.6,
             alpha=0.22, solid_capstyle="round", zorder=1)

# the survivors, at their own scale
axi = inset_axes(axm, width="40%", height="46%", loc="upper right",
                 borderpad=0.30)
draw_map(axi, zoom=True, context=False)
sx = np.concatenate([np.asarray(z[k], float)[mask, 0]
                     for k, _, _, _ in RUNS[1:]] + [ref[mask, 0]])
sy = np.concatenate([np.asarray(z[k], float)[mask, 1]
                     for k, _, _, _ in RUNS[1:]] + [ref[mask, 1]])
px, py = 0.10 * (np.ptp(sx) + 1), 0.10 * (np.ptp(sy) + 1)
axi.set_xlim(sx.min() - px, sx.max() + px)
axi.set_ylim(sy.min() - py, sy.max() + py)
axi.set_xticks([]); axi.set_yticks([])
axi.set_facecolor("white")
for sp in axi.spines.values():
    sp.set_visible(True)
    sp.set_color(NEUTRAL_GRAY)
    sp.set_linewidth(0.5)
axi.text(0.5, 1.02, "the three fused runs inside the outage, at their own scale",
         transform=axi.transAxes, fontsize=6.2, color=NEUTRAL_GRAY,
         ha="center", va="bottom")

cmask = np.asarray(z["fig_coast_xy_m"], float)[mask]
axm.annotate("the coast run leaves the route;\nthe three fused runs stay nearby",
             xy=tuple(cmask[int(0.52 * len(cmask))]),
             xytext=(0.035, 0.315), textcoords="axes fraction",
             fontsize=6.4, color=WARM_PALETTE[1], ha="left", va="center",
             linespacing=1.4,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=WARM_PALETTE[1],
                             connectionstyle="arc3,rad=-0.22"))
# Inset off BOTH spines, the way the calibration block was: the ticks point
# inward here, so a block set flush at the corner has its descenders threaded
# through the x-tick stubs and its left edge against the y ones. ~7pt of white
# on the left, ~8pt under the last line, plus an opaque backing.
axm.text(0.032, 0.052,
         rf"drawn {W0:.0f}--{W1:.0f}\,s: masked minute bold," "\n"
         "lead-in and re-acquisition thin and dashed;" "\n"
         "other placements are the pale segments",
         transform=axm.transAxes, fontsize=6.3, color=NEUTRAL_GRAY,
         ha="left", va="bottom", linespacing=1.4, zorder=9,
         bbox=dict(facecolor="white", alpha=1.0, edgecolor="none",
                   boxstyle="round,pad=0.30"))

# ══════════ (b) the sweep: the artifact, cell for cell from sweep_json ═══════
starts = [r["start_s"] for r in SWEEP]
xpos = np.arange(len(SWEEP), dtype=float)
W = 0.20
MARKED = {(2, 0), (3, 2)}          # (group index, arm index) -- see the carets below

# DOTS, not bars, because the axis is logarithmic: a bar encodes its value in its
# LENGTH, and on a log axis that length is a logarithm, so the 78.3 m coast bar
# read about twice the 11.3 m one when it is 6.9 times it. A dot encodes position
# only, which is what a log axis can carry honestly. The four dots of one
# placement are joined by a hairline, so each group reads as one profile -- and
# the two placements whose profile INVERTS are the panel's point.
allv = np.array([[r[skey] for _, _, skey, _ in RUNS] for r in SWEEP], float)
for gi in range(len(SWEEP)):
    axb.plot(xpos[gi] + (np.arange(4) - 1.5) * W, allv[gi], "-",
             color=NEUTRAL_GRAY, lw=0.7, alpha=0.30, zorder=2)

for j, (key, label, skey, col) in enumerate(RUNS):
    vals = allv[:, j]
    off = (j - 1.5) * W
    axb.plot(xpos + off, vals, ls="none", marker="o", ms=5.2,
             mfc=tint(col, 0.20), mec=col, mew=1.1, zorder=5)
    for gi, (xv, v) in enumerate(zip(xpos + off, vals)):
        below = (gi, j) in MARKED          # the caret owns the space above
        # opaque backing: the within-group hairline runs behind the labels
        axb.text(xv, v * (0.82 if below else 1.16), f"{v:.1f}", ha="center",
                 va="top" if below else "bottom", fontsize=6.2, color=col,
                 zorder=6, bbox=dict(facecolor="white", alpha=1.0,
                                     edgecolor="none", pad=0.6))

axb.set_yscale("log")
axb.set_ylim(3.0, 520)
axb.set_xticks(xpos)
axb.set_xticklabels([rf"masked at {s:.0f}\,s" for s in starts], fontsize=7.4)
axb.set_ylabel(r"median error over the outage" "\n" r"(m, log scale)", fontsize=8.4)
axb.tick_params(axis="y", labelsize=7.2)
axb.tick_params(axis="x", length=0)
# NO y grid. On a log axis the rules ARE the round numbers, and the uniform 1.16x
# label offset put four of the sixteen values astride one (78.3 on the 100 rule;
# 7.1, 8.4, 9.2 on the 10 rule) -- my own "never place a label at a round number
# on a gridded axis", re-broken. Nudging those four would break the uniform
# offset and stack 7.1 on 8.4, which are only 13pt apart in x. The rules are what
# goes: every dot already prints its own value, so the grid survives deletion
# without losing information (DESIGN sec.4), and the log axis keeps its ticks.
axb.grid(False)
axb.text(0.0, 1.005, "(b)", transform=axb.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# four series over four groups is the encoding-key case DESIGN.md allows: one
# frameless row at the top, and no label ever lands on a mark
handles = [plt.Line2D([], [], ls="none", marker="o", ms=5.2,
                      mfc=tint(c, 0.20), mec=c, mew=1.1)
           for _, _, _, c in RUNS]
axb.legend(handles, [lbl for _, lbl, _, _ in RUNS], loc="upper center",
           bbox_to_anchor=(0.5, 1.03), ncol=4, fontsize=6.2,
           handlelength=1.1, handleheight=0.85, columnspacing=1.4,
           handletextpad=0.4)

# the two anti-complacency placements, marked ON their own mark with a caret so
# nothing has to be led across the panel
i180 = starts.index(180.0)
i240 = starts.index(240.0)
assert {(i180, 0), (i240, 2)} == MARKED, "the marked cells moved -- fix MARKED"
for gi, bi, col in ((i180, 0, WARM_PALETTE[1]), (i240, 2, WARM_PALETTE[2])):
    xv = xpos[gi] + (bi - 1.5) * W
    yv = SWEEP[gi][RUNS[bi][2]]
    axb.plot(xv, yv * 1.45, marker="v", color=col, ms=4.0, zorder=8)
axb.text(0.5, 0.865,
         r"$\blacktriangledown$ two placements break the ordering: coasting wins at "
         + f"{starts[i180]:.0f}" + r"\,s, the learned run at "
         + f"{starts[i240]:.0f}" + r"\,s." "\n"
         "One placement is one draw: coasting alone spans "
         + f"{float(z['sweep_coast_p50_min_m']):.1f}" + r"--"
         + f"{float(z['sweep_coast_p50_max_m']):.1f}" + r"\,m across the four "
         + f"({float(z['sweep_coast_spread_ratio']):.1f}" + r"$\times$).",
         transform=axb.transAxes, fontsize=6.2, color=NEUTRAL_GRAY,
         ha="center", va="center")

save(f, "07_case_study")

write_prov(
    "07_case_study",
    script="book/figures/07_case_study.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023) route S2/TEST_06, a walk by the HELD-OUT "
                   "subject, against the independent foot reference",
        "version": "book/code/07_case_study.py -> 07_case_study.npz (v3, the "
                   "2026-09-12 clone-mean conditioning and covariance-reset repair; "
                   "existing held-out checkpoint, no retraining)",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_case_study.npz",
        "cache_sha256": hashlib.sha256(NPZ.read_bytes()).hexdigest(),
        "producer_provenance": "book/figures/data/07_case_study.prov.json",
        "cache_key": "fig_t_s, fig_ref_xy_m, fig_{coast,cv,learned_recal,"
                     "learned_raw}_xy_m, fig_outage_mask, fig_outage_t0_s/t1_s, "
                     "fig_sweep_outage_windows_s, sweep_json",
        "note": "The drawn tracks ARE the scored run objects, published rather "
                "than recomputed, so a track cannot disagree with its bar. The "
                "outage is MASKED rather than naturally occurring. Alignment is "
                "fixed once on the full-fix run. Panel (a) draws the 120 s "
                "placement (named in-figure); panel (b) is the whole sweep, cell "
                "for cell from sweep_json, because the sweep is the artifact. "
                "The coast excursion is shown at full extent and the three fused "
                "runs are inset at their own scale, so nothing is silently "
                "clipped. The raw-sigma arm stays on both panels. Axes are the "
                "cache's local metric frame, labelled x/y to match Ch6's track "
                "map rather than asserting a compass frame. " + str(z["span"]),
    },
    seed=int(z["model_seed"]),
    params={
        "caption_proposal": "One held-out ULISS S2/TEST_06 walk, four masked 60-second outages, and four estimators against the independent foot reference. The map shows the 120-second placement at full coast extent, with a zoom of the three fused runs; the lower panel shows each outage P50 on a logarithmic axis. Constant velocity has the lower median across the four outage P50 values (%.2f m versus %.2f m for recalibrated learned increments); learning wins only at the 240-second placement, and coasting wins at 180 seconds. Raw covariance loses to recalibrated covariance in all four placements. This is a repaired filter comparison using the existing held-out checkpoint, not a new training result. Prepared packet frames are treated as fixed external inputs." % (float(z["sweep_cv_p50_median_m"]), float(z["sweep_recal_p50_median_m"])),
        "alt_text_proposal": "A route map shows a large coast excursion and nearby fused tracks. Four groups of logarithmic error dots retain every outage placement and estimator. Constant velocity beats the learned median across placements; individual winners change with placement.",
        "conditioning_scope": "Historical clone mean and both right-error covariance resets repaired; fixed external packet C_w_n, not the uncertain estimated-anchor model.",
        **{k: z[k].item() for k in z.files if k.startswith("sweep_") and z[k].ndim == 0 and z[k].dtype.kind in "fiu"},
        "route_track": str(z["route_track"]),
        "route_is_held_out": bool(z["route_is_held_out"]),
        "drawn_placement_s": [T0, T1],
        "drawn_span_s": [W0, W1],
        "coast_max_err_m": float(z["fig_coast_max_err_m"]),
        "sweep_starts_s": [float(s) for s in starts],
        "outage_s": float(z["outage_s"]),
        "n_fixes_masked": int(z["n_fixes_masked"]),
        "sweep": SWEEP,
        "sweep_coast_wins_count": int(z["sweep_coast_wins_count"]),
        "sweep_learned_beats_cv_count": int(z["sweep_learned_beats_cv_count"]),
        "sweep_coast_spread_ratio": float(z["sweep_coast_spread_ratio"]),
        "sweep_raw_vs_recal_sign_test_p": float(z["sweep_raw_vs_recal_sign_test_p"]),
    },
)
