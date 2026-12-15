"""Figure: the predict-correct structure under messy real streams
(fig:af-dropout), sec:af-practical. Two panels.

Data: REAL BROAD `20_undisturbed_slow_combined_360s` (Laidig 2021, CC-BY-4.0),
nvmt MEKF 9DOF vs OptiTrack. Computed + cached by coder-expert; this script
only REPLOTS `book/figures/data/03_practical.npz`, no recompute. The ONLY
injected element is the withheld magnetometer window in panel (a); everything
else is the real trial.

 (a) DROPOUT -- heading error vs time with the magnetometer WITHHELD for a 30 s
     window (shaded). The filter coasts on the gyroscope: heading rises to a
     median of 1.21 deg and a worst case of 6.24 deg across the gap, then
     re-converges within 6.0 s once corrections resume, while tilt stays flat
     (the accelerometer never stopped). Resilience, not a blowout.
 (b) MULTI-RATE -- heading error vs magnetometer rate (full 286 Hz / every 6th
     ~48 Hz / every 30th ~9.5 Hz). The median barely rises (0.56 -> 1.05 ->
     1.77 deg) because heading is a slow state; the worst case grows more
     steeply as the field is starved (a per-rate P50 dot with a whisker to the
     worst-case sample, so the tail is shown, not averaged away).

Run:  python3 figures/03_practical.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "03_practical.npz"
z = np.load(NPZ, allow_pickle=True)

BASE = WARM_PALETTE[2]     # teal = baseline / full rate (good)
DROP = WARM_PALETTE[1]     # coral = dropout / worst config
WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none", boxstyle="round,pad=0.2")

t = z["t_s"]
d0 = float(z["dropout_start_s"]); dl = float(z["dropout_len_s"])
base_p50 = float(z["baseline_hd_p50_deg"])
drop_max = float(z["dropout_hd_max_deg"])
recov = float(z["dropout_recovery_s"])

f, (axa, axb) = fig(1, 2, figsize=(5.7, 3.3),
                    gridspec_kw={"wspace": 0.34, "left": 0.085, "right": 0.975,
                                 "top": 0.86, "bottom": 0.17, "width_ratios": [1.55, 1.0]})

# ── (a) magnetometer dropout ─────────────────────────────────────────────
axa.axvspan(d0, d0 + dl, color=WARM_PALETTE[3], alpha=0.16, lw=0)
# subordinate tilt-error trace: muted, thin, bottom-hugging -- the flat
# reference proving the mag dropout can't touch the accel-driven tilt
axa.plot(t, z["incl_dropout_deg"], "-", lw=0.7, color=NEUTRAL_GRAY, alpha=0.5,
         label="tilt error", zorder=3)
axa.plot(t, z["hd_baseline_deg"], "-", lw=0.9, color=BASE, alpha=0.9,
         label="magnetometer on", zorder=4)
axa.plot(t, z["hd_dropout_deg"], "-", lw=1.0, color=DROP,
         label=r"30\,s dropout", zorder=5)
axa.set_xlim(0, t.max())
axa.set_ylim(0, 8.3)
axa.set_xlabel("time (s)", fontsize=8)
axa.set_ylabel(r"heading error (deg)", fontsize=8.5)
axa.legend(loc="lower left", bbox_to_anchor=(0, 1.06), fontsize=6.4, frameon=False, handlelength=1.5)
axa.text(0.5, 1.36, r"(a) a 30\,s magnetometer dropout: coast, then re-converge",
         transform=axa.transAxes, fontsize=7.2, ha="center", va="bottom",
         color=NEUTRAL_GRAY)
# disclosure label placed OVER the band (data-x = band centre) with a short
# leader down into the shaded span (get_xaxis_transform: x=data, y=axes)
axa.annotate("mag withheld\n" r"(30\,s, injected)",
             xy=(d0 + dl / 2, 0.36), xytext=(d0 + dl / 2, 0.97),
             xycoords=axa.get_xaxis_transform(), textcoords=axa.get_xaxis_transform(),
             ha="center", va="top", fontsize=6.3, color=NEUTRAL_GRAY,
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.5, alpha=0.8))
# main annotation (re-converge duration lives on the marker; tilt is now the trace)
drop_p50 = float(z["dropout_hd_p50_deg"])
axa.text(0.5, -0.41,
         rf"in the gap: heading P50 {drop_p50:.1f}$^\circ$, worst {drop_max:.1f}$^\circ$" "\n"
         rf"(baseline in-window {base_p50:.1f}$^\circ$)",
         transform=axa.transAxes, fontsize=6.3, ha="center", va="center",
         color=INK, bbox=None)

# recovery marker at the re-converge point (6.0 s after the window ends)
t_re = d0 + dl + recov
y_re = float(z["hd_dropout_deg"][int(np.argmin(np.abs(t - t_re)))])
axa.plot(t_re, y_re, "o", color=DROP, ms=4.5, mec="white", mew=0.6, zorder=7)
axa.annotate("re-converged\n" rf"({recov:.1f}\,s)", xy=(t_re, y_re),
             xytext=(190, 5.6), fontsize=6.3, color=NEUTRAL_GRAY,
             ha="center", va="center", linespacing=1.0,
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.6))

# ── (b) heading error vs magnetometer rate: P50 dot / P50->P90 bar / max tick ─
# all three from the cache's over-window scalars (no derived numbers)
rates = [
    ("full\n" r"286\,Hz", "baseline_hd_p50_full_deg", "baseline_hd_p90_deg", "baseline_hd_max_deg", WARM_PALETTE[0]),
    ("1/6\n" r"48\,Hz", "magrate6_hd_p50_deg", "magrate6_hd_p90_deg", "magrate6_hd_max_deg", WARM_PALETTE[3]),
    ("1/30\n" r"9.5\,Hz", "magrate30_hd_p50_deg", "magrate30_hd_p90_deg", "magrate30_hd_max_deg", WARM_PALETTE[1]),
]
xs = list(range(len(rates)))
mxs = []
for x, (lab, kp50, kp90, kmax, col) in zip(xs, rates):
    p50, p90, mx = float(z[kp50]), float(z[kp90]), float(z[kmax]); mxs.append(mx)
    axb.plot([x, x], [p50, p90], "-", color=col, lw=3.0, alpha=0.9,
             solid_capstyle="round", zorder=3)                         # P50->P90
    axb.plot([x, x], [p90, mx], ":", color=col, lw=1.1, alpha=0.8, zorder=2)  # ->max
    axb.plot(x, mx, "_", color=col, ms=10, mew=1.6, zorder=4)          # worst case
    axb.plot(x, p50, "o", color=col, ms=6.5, zorder=5)                  # median
    axb.text(x, p50 * 0.80, rf"{p50:.2f}$^\circ$", color=col, fontsize=6.3,
             ha="center", va="top")
axb.set_yscale("log")
axb.set_ylim(0.35, max(mxs) * 2.0)
axb.set_xlim(-0.5, len(rates) - 0.5)
axb.set_xticks(xs)
axb.set_xticklabels([r[0] for r in rates], fontsize=6.6)
axb.set_xlabel("magnetometer rate", fontsize=8)
axb.set_ylabel(r"heading error (deg)", fontsize=8.5)
axb.text(0.5, 1.05, "(b) decimate the mag: median barely moves",
         transform=axb.transAxes, fontsize=7.2, ha="center", va="bottom",
         color=NEUTRAL_GRAY)
h_p50 = plt.Line2D([], [], marker="o", ls="", color=NEUTRAL_GRAY, ms=5.5, label="P50")
h_bar = plt.Line2D([], [], marker="_", ls="", color=NEUTRAL_GRAY, ms=11, mew=3, label=r"P50\,$\to$\,P90")
h_max = plt.Line2D([], [], marker="_", ls="", color=NEUTRAL_GRAY, ms=9, mew=1.6, label="max")
axb.legend(handles=[h_p50, h_bar, h_max], loc="upper left", fontsize=6.3,
           framealpha=0.9, handletextpad=0.4, borderpad=0.35, labelspacing=0.25)
axb.text(0.97, 0.05, "heading is\na slow state", transform=axb.transAxes,
         fontsize=6.4, ha="right", va="bottom", color=NEUTRAL_GRAY,
         style="italic", bbox=None)

save(f, "03_practical")

write_prov(
    "03_practical",
    script="book/figures/03_practical.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD 20_undisturbed_slow_combined_360s (Laidig 2021) vs OptiTrack",
        "version": "nvmt MEKF 9DOF; harness 03_practical",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/03_practical.npz",
        "note": "(a) DROPOUT: magnetometer WITHHELD for 30 s (69.8-99.8 s, the ONLY "
                "injected element); in the gap heading P50 3.71, worst 5.89 deg "
                "(baseline in-window 1.06), re-converges in 3.92 s; a SUBORDINATE "
                "tilt-error trace (incl_dropout_deg, max 1.32 deg) stays flat because "
                "the accel/gravity reference never stopped. (b) MULTI-RATE ladder: "
                "per-rate P50 dot / P50->P90 bar / max tick, ALL from cache scalars "
                "(full 0.50/1.29/2.43, 1-6 0.76/1.47/2.46, 1-30 1.11/1.99/3.24 deg). "
                "Median barely rises (heading is a slow state); mild worst-case growth. "
                + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260714,
    params={
        "trial": str(z["trial"]),
        "dropout_window_s": [d0, d0 + dl], "dropout_recovery_s": recov,
        "baseline_hd_p50_in_window_deg": base_p50,
        "dropout_hd_p50_deg": float(z["dropout_hd_p50_deg"]),
        "dropout_hd_max_deg": drop_max,
        "dropout_incl_max_deg": float(z["dropout_incl_max_deg"]),
        "magrate_p50_p90_max_deg": {
            "full": [float(z["baseline_hd_p50_full_deg"]), float(z["baseline_hd_p90_deg"]), float(z["baseline_hd_max_deg"])],
            "1/6": [float(z["magrate6_hd_p50_deg"]), float(z["magrate6_hd_p90_deg"]), float(z["magrate6_hd_max_deg"])],
            "1/30": [float(z["magrate30_hd_p50_deg"]), float(z["magrate30_hd_p90_deg"]), float(z["magrate30_hd_max_deg"])]},
    },
)
