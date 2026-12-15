"""Figure: accelerometer scale+bias from the constraint ||a||=g
(fig:oc-accel-magnitude), the sec:oc-accel-online example -- the accel analog
of the magnetometer ||m||=F sphere fit.

Data: REAL BROAD undisturbed slow-rotation accel (m/s^2, CC-BY-4.0),
quasi-static samples (low angular rate + low jerk) so ||a||~=g across many
orientations. Computed + cached by coder-expert
(`book/code/02_imu_online_calibration.py`); this script only REPLOTS
`book/figures/data/02_accel_magnitude.npz`, no recompute.

Two panels:
 (a) REAL data, honestly. BROAD's slow-rotation accel is ALREADY well
     calibrated: ||a|| before vs after the scale+bias fit barely changes
     (P90 0.25 -> 0.25 m/s^2), and the residual spread is the quasi-static
     dynamic-acceleration floor, not a calibration error. The motivation is
     shown as a reference: a SINGLE orientation (TUM VI imu-static) reads
     ||a|| = 10.57 m/s^2, +7.8% above g -- a real, large magnitude error that
     one pose exposes but cannot decompose into scale vs bias. Many
     orientations can.
 (b) KNOWN-TARGET validation. Because BROAD is already clean, a CONTROLLED
     INJECTED diagonal scale [1.08,0.94,1.03] and bias [0.15,-0.10,0.20] m/s^2
     is added so the fit has something to recover (disclosed in the caption).
     ||a|| swings widely before (the injected error tilts the accel sphere
     into an ellipsoid), then flattens back onto g after the fit, which
     recovers the injected scale to <0.6% and bias to <0.02 m/s^2.

Run:  python3 figures/02_accel_magnitude.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "02_accel_magnitude.npz"
z = np.load(NPZ, allow_pickle=True)

g = float(z["g_ms2"])
norm_before = z["norm_before_ms2"]
norm_after = z["norm_after_ms2"]
nd_before = z["norm_dist_before_ms2"]
nd_after = z["norm_dist_after_ms2"]
tumvi_mean = float(z["tumvi_norm_mean_ms2"])
tumvi_pct = float(z["tumvi_norm_err_pct"])
scale_true = z["scale_true"]
scale_rec_err = z["scale_rec_err_pct"]
bias_rec_err = z["bias_rec_err_ms2"]
resd_bp90 = float(z["resd_before_p90"])
resd_ap90 = float(z["resd_after_p90"])
res_bp90 = float(z["res_before_p90"])
res_ap90 = float(z["res_after_p90"])

RAW = NEUTRAL_GRAY
AFTER = WARM_PALETTE[2]     # teal = corrected / on the sphere
ERRC = WARM_PALETTE[1]      # coral = the error / problem
MOT = WARM_PALETTE[3]       # amber = the single-orientation motivation
WBOX = dict(facecolor="white", alpha=0.88, edgecolor="none", boxstyle="round,pad=0.2")

n = len(norm_after)
idx = np.arange(n)

f, (axa, axb) = fig(2, 1, figsize=(5.6, 6.1),
                    gridspec_kw={"hspace": 1.0, "left": 0.115, "right": 0.88,
                                 "top": 0.945, "bottom": 0.095})

# ── (a) real data: already calibrated + single-orientation motivation ────
axa.axhline(g, color=INK, lw=1.0, ls="--", zorder=4)
axa.axhline(tumvi_mean, color=MOT, lw=1.1, ls=(0, (4, 2)), zorder=4)
axa.scatter(idx, norm_before, s=2.2, c=RAW, alpha=0.35, edgecolors="none",
            rasterized=True, zorder=2)
axa.scatter(idx, norm_after, s=2.2, c=AFTER, alpha=0.5, edgecolors="none",
            rasterized=True, zorder=3)
axa.text(n * 1.02, g, rf"$g={g:.2f}$", color=INK, fontsize=6.8,
         ha="left", va="center")
# TUM VI motivation parked in the clear band between the data cloud (~10.1) and
# the amber line (10.57), so the long text never overflows the panel
axa.text(n * 0.5, 10.35,
         rf"one orientation (TUM VI): $\|f\|={tumvi_mean:.2f}$ m/s$^2$, "
         rf"$+{tumvi_pct:.1f}\%$" "\n"
         r"a real error, but one pose can't split scale from bias",
         color=MOT, fontsize=6.3, ha="center", va="center", linespacing=1.1,
         bbox=None)
axa.set_ylim(9.35, 10.78)
axa.set_xlim(0, n)
axa.set_ylabel(r"$\|f\|$ (m/s$^2$)")
axa.set_xlabel("quasi-static sample (across orientations)", fontsize=8)
axa.text(0.015, -0.45,
         rf"real BROAD: before $\approx$ after, overlaid (P90 {res_bp90:.2f}$\to${res_ap90:.2f}), "
         "already calibrated;" "\n"
         "residual is the quasi-static dynamic-accel floor, not cal error",
         transform=axa.transAxes, fontsize=6.3, va="bottom", ha="left",
         color=NEUTRAL_GRAY, bbox=None)
axa.text(0.015, 1.05, r"(a) on real slow-rotation data the accel is already calibrated",
         transform=axa.transAxes, fontsize=7.4, va="top", ha="left",
         color=NEUTRAL_GRAY, bbox=None)

# ── (b) known-target: inject a scale+bias, recover it ────────────────────
axb.axhline(g, color=INK, lw=1.0, ls="--", zorder=4)
axb.scatter(idx, nd_before, s=2.2, c=ERRC, alpha=0.4, edgecolors="none",
            rasterized=True, zorder=2, label="before fit (injected error)")
axb.scatter(idx, nd_after, s=2.2, c=AFTER, alpha=0.6, edgecolors="none",
            rasterized=True, zorder=3, label="after fit (recovered)")
axb.text(n * 1.02, g, rf"$g={g:.2f}$", color=INK, fontsize=6.8,
         ha="left", va="center")
axb.set_ylim(8.4, 10.9)
axb.set_xlim(0, n)
axb.set_ylabel(r"$\|f\|$ (m/s$^2$)")
axb.set_xlabel("quasi-static sample (across orientations)", fontsize=8)
leg = axb.legend(loc="lower left", bbox_to_anchor=(0, 1.035), ncol=2, fontsize=6.3, frameon=False, markerscale=2.4,
                 handletextpad=0.3, borderpad=0.4, labelspacing=0.3)
for lh in leg.legend_handles:
    lh.set_alpha(1.0)
axb.text(0.985, -0.45,
         rf"injected scale [1.08,\,0.94,\,1.03], bias recovered to" "\n"
         rf"$<0.6\%$ scale, $<0.02$ m/s$^2$ bias (P90 {resd_bp90:.2f}$\to${resd_ap90:.2f})",
         transform=axb.transAxes, fontsize=6.3, va="bottom", ha="right",
         color=INK, bbox=None)
axb.text(0.015, 1.21,
         r"(b) inject a known scale$+$bias, and $\|f\|=g$ recovers it",
         transform=axb.transAxes, fontsize=7.4, va="top", ha="left",
         color=NEUTRAL_GRAY, bbox=None)

save(f, "02_accel_magnitude")

write_prov(
    "02_accel_magnitude",
    script="book/figures/02_accel_magnitude.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD undisturbed slow-rotation accel (Laidig 2021) + TUM VI "
                   "imu-static (Schubert 2018) for the single-orientation motivation",
        "version": "github.com/dlaidig/broad @ data_mat; TUM VI Ch1 preview",
        "license": "CC-BY-4.0 (both)",
        "cached_array": "book/figures/data/02_accel_magnitude.npz",
        "note": "Panel (a) REAL BROAD quasi-static ||a||~=g, already well "
                "calibrated (before~=after, P90 0.25->0.25) -- residual is the "
                "dynamic-accel floor, not cal error; the +7.77% is the real TUM "
                "VI single-orientation magnitude error (undecomposable from one "
                "pose). Panel (b) KNOWN-TARGET: a CONTROLLED INJECTED diagonal "
                "scale [1.08,0.94,1.03] + bias [0.15,-0.10,0.20] m/s^2 is added "
                "so the fit has something to recover (disclosed in the caption); "
                "recovered to <0.6% scale, <0.02 m/s^2 bias. " + str(z["provenance"]),
    },
    seed=int(z["seed"]),
    params={
        "g_ms2": g,
        "tumvi_single_orientation_mean_ms2": tumvi_mean,
        "tumvi_err_pct": tumvi_pct,
        "injected_scale_true": [float(v) for v in scale_true],
        "injected_bias_true_ms2": [float(v) for v in z["bias_true_ms2"]],
        "scale_rec_err_pct": [float(v) for v in scale_rec_err],
        "bias_rec_err_ms2": [float(v) for v in bias_rec_err],
        "real_resid_p90_before_after": [res_bp90, res_ap90],
        "known_target_resid_p90_before_after": [resd_bp90, resd_ap90],
    },
)
