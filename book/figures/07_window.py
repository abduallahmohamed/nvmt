"""Figure: error against window length for the constant-velocity baseline
(fig:mm-window), sec:mm-assessment.

VISUALIZE-ONLY. Every number is read from the committed cache
`book/figures/data/07_baselines.npz` at draw time -- nothing is transcribed.
Keys: curve_windows_s, curve_{slow,fast}_p50_m (FAIR: each model fed the
velocity a real filter would hold at the window start), curve_{slow,fast}_n,
curve_speed_split_ms, and the ORACLE twins curve_oracle_{slow,fast}_p50_m
(the same models fed a state differenced from the reference trajectory).

The split is NOT a pocket pair: `sim.metrics.window_length_curve` splits MOVING
windows at curve_speed_split_ms, so the two curves are unions of pockets and
are labelled by the SPLIT (R4.12 as corrected at the 2026-07-28 fill).

What the panel argues: fed fairly, there is no interior optimum. The slower
curve rises monotonically end to end (`curve_fair_is_monotone_slow` is checked
at draw time rather than eyeballed) and from 1 s upward it sits above the
faster one at every length. The deep short-window optimum belongs to the
ORACLE run alone -- same models, same targets, different state -- which is why
the dashed pair is on the same axes rather than in a separate panel.
Below 1 s the fair ordering inverts, so no "the curves never cross" claim is
made; the faster curve's 1.2x bump at 0.5 s is drawn, not smoothed, and not
annotated as an optimum (19 windows at its 1 s point).

Every point's n is printed in the strip under the axis, and a count below THIN
drops out of its series colour into amber. That is an encoding, so the strip
carries its own key; what a thin count MEANS is the caption's to say.

Run:  python3 book/figures/07_window.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov

NPZ = DATA / "07_baselines.npz"
z = np.load(NPZ, allow_pickle=True)

x = np.asarray(z["curve_windows_s"], float)
slow_p50 = np.asarray(z["curve_slow_p50_m"], float)
fast_p50 = np.asarray(z["curve_fast_p50_m"], float)
slow_n = np.asarray(z["curve_slow_n"], int)
fast_n = np.asarray(z["curve_fast_n"], int)
osl_p50 = np.asarray(z["curve_oracle_slow_p50_m"], float)
ofa_p50 = np.asarray(z["curve_oracle_fast_p50_m"], float)
SPLIT = float(z["curve_speed_split_ms"])

# Check the shape flags the cache publishes rather than reading them off the render.
assert bool(z["curve_fair_is_monotone_slow"]), "fair slower curve is no longer monotone"
assert not bool(z["curve_oracle_is_monotone_slow"]), "oracle slower curve is now monotone"

SLOW, FAST = WARM_PALETTE[1], WARM_PALETTE[0]      # coral = slower, slate = faster

f, ax = fig(figsize=(4.42, 3.32),
            gridspec_kw={"left": 0.115, "right": 0.775, "top": 0.965, "bottom": 0.315})

# ORACLE twins first (behind): same hues, desaturated + dashed = same models,
# different information diet.
for y, col in ((osl_p50, SLOW), (ofa_p50, FAST)):
    ax.plot(x, y, "--", color=tint(col, 0.52), lw=1.15, zorder=2,
            marker="o", ms=2.8, mfc="white", mew=0.8, dash_capstyle="round")

# FAIR curves: the primary pair.
ax.plot(x, slow_p50, "-", color=SLOW, lw=2.4, marker="o", ms=5.0, zorder=6,
        solid_capstyle="round")
ax.plot(x, fast_p50, "-", color=FAST, lw=1.6, marker="s", ms=4.2, zorder=5,
        alpha=0.9, solid_capstyle="round")

ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(0.42, 9.6)
ax.set_ylim(0.030, 13.5)
ax.set_xticks(x)
ax.set_xticklabels([f"{v:g}" for v in x], fontsize=7.8)
ax.set_yticks([0.05, 0.1, 0.5, 1, 5, 10])
ax.set_yticklabels(["0.05", "0.1", "0.5", "1", "5", "10"], fontsize=7.8)
ax.minorticks_off()
ax.set_xlabel("window length (s)", fontsize=8.6)
ax.set_ylabel("median error (m, log scale)", fontsize=8.6)
ax.grid(False)
ax.grid(axis="y", alpha=0.22, lw=0.35)

# ── direct labels at the right endpoints, in each line's own colour ──────────
ax.text(x[-1] * 1.10, slow_p50[-1] * 1.22, "moving, below\n" + rf"{SPLIT:g}\,m/s",
        color=SLOW, fontsize=7.4, va="center", ha="left", linespacing=1.3)
ax.text(x[-1] * 1.10, fast_p50[-1] * 0.80, rf"{SPLIT:g}\,m/s" + "\nand above",
        color=FAST, fontsize=7.4, va="center", ha="left", linespacing=1.3)
ax.text(x[-1] * 1.10, np.sqrt(osl_p50[-1] * ofa_p50[-1]),
        "the same two models\nfed the reference\ntrajectory",
        color=NEUTRAL_GRAY, fontsize=6.8, va="center", ha="left", linespacing=1.35)
# bracket tying the two dashed ends to that one label
ax.plot([x[-1] * 1.045] * 2, [ofa_p50[-1], osl_p50[-1]], "-",
        color=NEUTRAL_GRAY, lw=0.6, alpha=0.7, clip_on=False, zorder=4)

# ── THE one takeaway annotation: the short-window optimum is the diet ────────
imin = int(np.argmin(osl_p50))
jmin = int(np.argmin(ofa_p50))
ax.annotate("the only interior optimum here\nbelongs to the truth-fed run",
            xy=(x[jmin] * 1.005, ofa_p50[jmin] * 0.94), xytext=(1.075, 0.0435),
            fontsize=6.8, color=NEUTRAL_GRAY, ha="left", va="center", bbox=WBOX,
            arrowprops=dict(arrowstyle="->", lw=0.7, color=NEUTRAL_GRAY,
                            connectionstyle="arc3,rad=0.0", shrinkA=1.5))

# ── population strip under the axis: every point's n, nothing hidden ─────────
# The strip sits BELOW the axis title, not beside it: at the first draft's
# height the title's baseline band interleaved with the first row's counts.
THIN = 20            # ONE constant: the strip's amber and the strip's key
tr = ax.get_xaxis_transform()
for row, (nn, col, name) in enumerate(((slow_n, SLOW, rf"below {SPLIT:g}\,m/s"),
                                       (fast_n, FAST, rf"{SPLIT:g}\,m/s and above"))):
    yy = -0.245 - 0.078 * row
    ax.text(0.40, yy, rf"$n$, {name}", transform=tr, ha="right", va="center",
            fontsize=6.5, color=col)
    for xv, nv in zip(x, nn):
        ax.text(xv, yy, str(int(nv)), transform=tr, ha="center", va="center",
                fontsize=6.6, color=col if nv >= THIN else WARM_PALETTE[3])

# The strip drops a count out of its series colour into amber below THIN, which
# is an encoding, so it gets a key: unexplained colour is the reader's problem,
# not the drawing's. Set on the same right-hand anchor as the curve labels above
# and centred between the two rows, so it keys the strip rather than one row.
# What the thinness MEANS is the caption's (the 1 s point is 19 windows).
ax.text(x[-1] * 1.10, -0.284, rf"amber: $n < {THIN}$", transform=tr,
        ha="left", va="center", fontsize=6.5, color=WARM_PALETTE[3])

save(f, "07_window")

write_prov(
    "07_window",
    script="book/figures/07_window.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023), track S1_TEST_01 alone (the track the baseline "
                   "was tuned on); truth clipped to the inertial record (R4.16(i))",
        "version": "book/code/07_motion_baselines.py -> 07_baselines.npz",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_baselines.npz",
        "cache_key": "curve_windows_s, curve_{slow,fast}_p50_m, curve_{slow,fast}_n, "
                     "curve_oracle_{slow,fast}_p50_m, curve_speed_split_ms, "
                     "curve_fair_is_monotone_slow, curve_oracle_is_monotone_slow",
        "note": "FAIR = each model fed the Ch6 tracker velocity at window start; "
                "ORACLE = the same models fed a state differenced from the reference "
                "trajectory, drawn dashed as the labelled contrast. The split is "
                "sim.metrics.window_length_curve's MOVING-window split at 1.4 m/s, "
                "a union of pockets rather than a pocket pair. One track, so no "
                "cross-subject or population claim is implied. Speed = net "
                "displacement over the window (R4.15). " + str(z["span"]),
    },
    seed=None,
    params={
        "windows_s": x.tolist(),
        "fair_slow_p50_m": slow_p50.tolist(), "fair_fast_p50_m": fast_p50.tolist(),
        "oracle_slow_p50_m": osl_p50.tolist(), "oracle_fast_p50_m": ofa_p50.tolist(),
        "slow_n": slow_n.tolist(), "fast_n": fast_n.tolist(),
        "speed_split_ms": SPLIT,
        "population_strip_thin_n": THIN,
        "oracle_interior_min_at_s": float(x[imin]),
        "oracle_dip_factor_slow_x": float(osl_p50[0] / osl_p50[imin]),
        "oracle_dip_factor_fast_x": float(ofa_p50[0] / ofa_p50[int(np.argmin(ofa_p50))]),
        "fair_slow_is_monotone": bool(z["curve_fair_is_monotone_slow"]),
    },
)
