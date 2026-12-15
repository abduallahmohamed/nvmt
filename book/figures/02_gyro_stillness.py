"""Figure: gyroscope bias from a stand-still moment (fig:oc-gyro-stillness),
the sec:oc-gyro-online example.

Data: REAL TUM VI imu-static (Schubert 2018, CC-BY-4.0), the decimated Ch1
preview cache. When the device is still, true rate = 0, so the gyro reading
IS the bias. Computed + cached by coder-expert
(`book/code/02_imu_online_calibration.py`); this script only REPLOTS
`book/figures/data/02_gyro_stillness.npz`, no recompute.

Three panels, one takeaway each:
 (a) CONVERGENCE — the cumulative-average bias estimate settles over the
     averaging window (log window length), the ±SEM envelope shrinking ~1/sqrt(N)
     until the bias-instability floor. Per-axis recovered bias 6099/1376/3339
     deg/h (a large, real consumer-grade offset).
 (b) ROBUSTNESS — mean vs median when scattered outliers contaminates the
     window. HONESTY: CONTROLLED INJECTED scattered outliers ([34,-23,29] deg/s on 18 of
     600 samples) is added to the real still data so the contrast is visible;
     the caption discloses it. The mean is pulled far off (5409 deg/h error);
     the median barely moves (55 deg/h) -- use the median.
 (c) TEMPERATURE — the recovered bias drifts as the die warms over the still
     period (real temp 30.9->40.6 C), slopes ~[-10,-34,-36] deg/h/C. A bias
     frozen at one temperature goes stale as the die heats, motivating a
     temperature-aware (online / tabled) bias. Real warm-up, one direction.

Run:  python3 figures/02_gyro_stillness.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "02_gyro_stillness.npz"
z = np.load(NPZ, allow_pickle=True)

# book per-axis triad: x=slate, y=teal, z=amber
CX, CY, CZ = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]
AXC = [CX, CY, CZ]
AXN = ["x", "y", "z"]
WBOX = dict(facecolor="white", alpha=0.85, edgecolor="none", boxstyle="round,pad=0.15")

conv_idx = z["conv_idx"]
cum = z["cum_mean_dph"]                       # (M,3)
sem = z["sem_dph"]                            # (M,3)
bias_dph = z["bias_mean_dph"]                 # [6099,1376,3339]
bias_dps = z["bias_mean_dps"]
med_dist = z["robust_est_median_dist_dps"]    # ~true
mean_dist = z["robust_est_mean_dist_dps"]     # pulled off
err_mean = float(z["robust_err_mean_dph"])
err_med = float(z["robust_err_median_dph"])
n_dist = int(z["robust_n_dist"])
wlen = int(z["robust_wlen"])
Tbin = z["temp_bin_C"]
bias_vs_T = z["bias_vs_T_dph"]                # (24,3)
slope = z["temp_slope_dph_per_C"]

f = plt.figure(figsize=(5.6, 5.8))
gs = f.add_gridspec(2, 2, height_ratios=[1.0, 1.02], hspace=0.76, wspace=0.34,
                    left=0.115, right=0.965, top=0.945, bottom=0.085)

# ── (a) convergence over the averaging window ────────────────────────────
axa = f.add_subplot(gs[0, :])
for k in range(3):
    axa.fill_between(conv_idx, cum[:, k] - sem[:, k], cum[:, k] + sem[:, k],
                     color=AXC[k], alpha=0.18, lw=0)
    axa.plot(conv_idx, cum[:, k], "-", lw=1.4, color=AXC[k])
    axa.text(conv_idx[-1] * 1.02, bias_dph[k],
             rf"$b_{AXN[k]}\!=\!{bias_dph[k]:,.0f}$",
             color=AXC[k], fontsize=7.0, ha="left", va="center")
axa.set_xscale("log")
axa.set_xlim(1, conv_idx[-1] * 1.5)
axa.set_ylim(0, 6900)
axa.set_xlabel("averaging window length (samples)")
axa.set_ylabel(r"bias estimate ($^\circ$/h)")
axa.text(0.015, 0.955,
         "(a) averaging a stand-still: the bias estimate settles as the window grows",
         transform=axa.transAxes, fontsize=7.4, va="top", ha="left",
         color=NEUTRAL_GRAY, bbox=WBOX)
axa.text(0.015, -0.42,
         r"$\pm$SEM shrinks $\sim\!1/\sqrt{N}$ (average longer $=$ tighter)"
         "\n" r"down to the bias-instability floor",
         transform=axa.transAxes, fontsize=6.6, va="bottom", ha="left",
         color=NEUTRAL_GRAY, bbox=WBOX)

# ── (b) robustness: mean vs median under scattered outliers ───────────────────
axb = f.add_subplot(gs[1, 0])
ypos = [2, 1, 0]
for k, y in zip(range(3), ypos):
    # displacement line true -> mean
    axb.plot([bias_dps[k], mean_dist[k]], [y, y], "-", color=WARM_PALETTE[1],
             lw=0.8, alpha=0.6, zorder=1)
    axb.plot(bias_dps[k], y, "|", color=NEUTRAL_GRAY, ms=11, mew=1.6, zorder=3)
    axb.plot(med_dist[k], y, "o", color=WARM_PALETTE[2], ms=5.5, zorder=4)
    axb.plot(mean_dist[k], y, "o", color=WARM_PALETTE[1], ms=5.5, zorder=4)
    axb.text(-0.58, y, AXN[k], color=INK, fontsize=8, ha="left", va="center")
axb.axvline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.4)
axb.set_xlim(-0.62, 3.05)
axb.set_ylim(-0.6, 2.75)
axb.set_yticks([])
axb.set_xlabel(r"bias estimate ($^\circ$/s)")
axb.text(0.5, 1.025, "(b) scattered outliers pull the mean",
         transform=axb.transAxes, fontsize=7.4, va="bottom", ha="center",
         color=NEUTRAL_GRAY)
# compact key in the clear upper-left (x-row markers sit at x>=1.7, right side)
h_true = plt.Line2D([], [], marker="|", ls="", color=NEUTRAL_GRAY, ms=9, mew=1.6,
                    label="true bias")
h_med = plt.Line2D([], [], marker="o", ls="", color=WARM_PALETTE[2], ms=5,
                   label="median (robust)")
h_mean = plt.Line2D([], [], marker="o", ls="", color=WARM_PALETTE[1], ms=5,
                    label="mean (pulled)")
axb.legend(handles=[h_true, h_med, h_mean], loc="upper left", fontsize=6.2,
           framealpha=0.9, handletextpad=0.3, borderpad=0.4, labelspacing=0.3)
# aggregate error callout, bottom-left clear of every row's markers
axb.text(0.03, 0.05,
         rf"outliers: {n_dist}/{wlen} samples in the window" "\n"
         rf"mean err {err_mean:,.0f}\,$^\circ$/h vs median {err_med:.0f}\,$^\circ$/h",
         transform=axb.transAxes, fontsize=6.2, ha="left", va="bottom",
         color=INK, bbox=WBOX)

# ── (c) temperature drift (deviation from each axis's mean) ───────────────
axc = f.add_subplot(gs[1, 1])
Tmid = np.nanmean(Tbin)
for k in range(3):
    dev = bias_vs_T[:, k] - np.nanmean(bias_vs_T[:, k])
    dev_fit = slope[k] * (Tbin - Tmid)               # clean trend over noisy bins
    axc.plot(Tbin, dev, "-", lw=0.8, color=AXC[k], alpha=0.4)   # real binned
    axc.plot(Tbin, dev_fit, "-", lw=1.5, color=AXC[k])          # fitted slope
    axc.annotate(
             rf"${slope[k]:.0f}$", xy=(Tbin[-1], dev_fit[-1]),
             xytext=(Tbin[-1] + 0.55, dev_fit[-1] + [0, 13, -14][k]),
             color=AXC[k], fontsize=6.8, ha="left", va="center",
             arrowprops=dict(arrowstyle="-", color=AXC[k], lw=0.6))
axc.axhline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.4)
axc.set_xlim(Tbin[0] - 0.3, Tbin[-1] + 1.7)
axc.set_xlabel(r"die temperature ($^\circ$C)")
axc.set_ylabel(r"bias change from its mean ($^\circ$/h)", fontsize=8)
axc.text(0.5, 1.025, r"(c) bias drifts as the die warms ($^\circ$/h per $^\circ$C)",
         transform=axc.transAxes, fontsize=7.4, va="bottom", ha="center",
         color=NEUTRAL_GRAY)
axc.text(0.04, 0.05,
         "a bias frozen cold\ngoes stale as it heats",
         transform=axc.transAxes, fontsize=6.3, va="bottom", ha="left",
         color=NEUTRAL_GRAY, bbox=WBOX)

save(f, "02_gyro_stillness")

write_prov(
    "02_gyro_stillness",
    script="book/figures/02_gyro_stillness.py",
    data_source={
        "kind": "real+injected",
        "dataset": "TUM VI imu-static (Schubert 2018)",
        "version": "decimated Ch1 preview 01_noise_budget_tumvi_real.npz",
        "license": "CC-BY-4.0",
        "cached_array": "book/figures/data/02_gyro_stillness.npz",
        "note": "REAL TUM VI stationary gyro (reading = bias when still). "
                "Panel (b) ROBUSTNESS uses CONTROLLED INJECTED scattered outliers "
                "([34,-23,29] deg/s on 18 of 600 samples) added to the real "
                "still data to expose the mean-vs-median contrast (mean err "
                f"{err_mean:.0f} vs median {err_med:.0f} deg/h) -- disclosed in "
                "the caption. Panels (a) convergence + (c) temperature drift "
                "(30.9->40.6 C, real) use the real data as-is. "
                + str(z["span"]),
    },
    seed=int(z["seed"]),
    params={
        "bias_recovered_dph": [float(v) for v in bias_dph],
        "robust_err_mean_dph": err_mean,
        "robust_err_median_dph": err_med,
        "injected_knock_dps": [float(v) for v in z["robust_bump_dps"]],
        "injected_n_of_window": [n_dist, wlen],
        "temp_slope_dph_per_C": [float(v) for v in slope],
        "temp_span_C": [float(v) for v in z["temp_span_C"]],
    },
)
