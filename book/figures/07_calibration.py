"""Figure: why a learned covariance cannot be handed straight to a filter
(fig:mm-calibration), sec:mm-uncertainty.

VISUALIZE-ONLY. Both panels read `book/figures/data/07_window_autocorr.npz`.
Nothing is transcribed: every value below is pulled from the cache at draw time
(the FIGREQ's inline lag-1 figures are one emission behind the committed cache,
so the cache wins).

PANEL (a), load-bearing: the empirical autocorrelation of successive per-window
errors, for BOTH strides on one axis and never pooled -- the 1 s NON-OVERLAPPING
sequence (`nonoverlap_rho_raw`, N = 1015) and the 0.1 s TRAINING stride
(`trainstride_rho_raw`, N = 10152). The two sequences have different N and
therefore different independence bands (1.96/sqrt(N)), so BOTH bands are shaded,
each in its own series colour; one band across two curves would be wrong.
Neither sequence enters its band inside the 30 lags computed -- the cache says
so with a boolean (`*_decay_within_max_lag` = False, `decay_lag` = None), so no
decay lag is drawn or implied. The variance-inflation sweep over bandwidth
L = 5/10/20 is printed as a small table rather than a single factor, because
the sweep is the honest form of that number.

The anchor model publishes this same diagnostic on its own data (liu2020tlio,
its Fig. 5); that precedent is why the autocorrelation leads. The curve is ours.

PANEL (b), secondary: quantile coverage of the model's own predicted sigma,
RAW ONLY (`reliability_expected` / `reliability_observed`), against the
diagonal. There is no recalibrated curve in any committed cache and none is
invented here.

The per-pocket correlation inset the FIGREQ marks optional is NOT drawn: with
the inflation table in panel (a) it would crowd, and two of the five pockets
are flagged insufficient_data.

Run:  python3 book/figures/07_calibration.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint, scaffold)
from provenance import write_prov

NPZ = DATA / "07_window_autocorr.npz"
z = np.load(NPZ, allow_pickle=True)

NON, TRAIN = WARM_PALETTE[1], WARM_PALETTE[0]      # coral = deployed stride, slate = training

rho_non = np.asarray(z["nonoverlap_rho_raw"], float)
rho_trn = np.asarray(z["trainstride_rho_raw"], float)
band_non = float(z["nonoverlap_noise_band"])
band_trn = float(z["trainstride_noise_band"])
stride_non = float(z["nonoverlap_stride_s"])
stride_trn = float(z["trainstride_stride_s"])
lags = np.arange(rho_non.size)

# the cache states whether either sequence decays; never read it off the render
decayed = bool(z["nonoverlap_decay_within_max_lag"]) or bool(z["trainstride_decay_within_max_lag"])
assert not decayed, "a sequence now decays inside max_lag -- the annotation must change"

FACT = [(L, float(z[f"nonoverlap_factor_L{L}"]), float(z[f"trainstride_factor_L{L}"]))
        for L in (5, 10, 20)]

expct = np.asarray(z["reliability_expected"], float)
obsvd = np.asarray(z["reliability_observed"], float)

f, (axa, axb) = fig(1, 2, figsize=(5.15, 2.55),
                    gridspec_kw={"width_ratios": [1.5, 1.0], "wspace": 0.36,
                                 "left": 0.085, "right": 0.985,
                                 "top": 0.955, "bottom": 0.175})

# ── (a) autocorrelation ──────────────────────────────────────────────────────
# wider band first, narrower ON TOP, so both remain visible: different N,
# different band, and the reader can see that they differ
for b, col in ((band_non, NON), (band_trn, TRAIN)):
    axa.axhspan(-b, b, color=tint(col, 0.74), zorder=0 if b == band_non else 1, lw=0)
axa.axhline(0.0, **scaffold(lw=0.6, ls="-", alpha=0.45))

axa.plot(lags, rho_trn, "-", color=TRAIN, lw=1.5, alpha=0.9, zorder=4)
axa.plot(lags, rho_non, "-", color=NON, lw=2.3, zorder=5, solid_capstyle="round")

axa.set_xlim(0, lags[-1])
axa.set_ylim(-0.085, 1.10)
axa.set_xlabel("lag (windows)", fontsize=8.4)
axa.set_ylabel("error autocorrelation", fontsize=8.4)
axa.tick_params(labelsize=7.4)
axa.grid(False)
axa.grid(axis="y", alpha=0.20, lw=0.35)

# direct labels on each curve, in its own colour, at the plateau end
# both curves are flat and well separated over the last few lags, so each label
# sits in that gap, right-anchored and clear of every stroke
axa.text(lags[-1] - 0.4, 0.835, rf"{stride_trn:g}\,s stride" "\n(training)",
         color=TRAIN, fontsize=6.6, ha="right", va="center", linespacing=1.35)
axa.text(lags[-1] - 0.4, 0.500, rf"{stride_non:g}\,s stride" "\n(no overlap)",
         color=NON, fontsize=6.6, ha="right", va="center", linespacing=1.35)

# THE integrated note: the takeaway AND the inflation sweep in one panel-width
# block, parked in the empty strip between the coral plateau and the bands.
# The sweep is printed as a RANGE over bandwidth, never as a single factor.
n5, n10, n20 = [v for _, v, _ in FACT]
t5, t10, t20 = [v for _, _, v in FACT]
# opaque (not the 0.9-alpha WBOX): the y = 0.2 gridline ran through line 3, and a
# translucent backing still shows the rule. Inset off the spine by ~4pt.
axa.text(1.05, 0.195,
         "neither curve reaches its independence\n"
         f"band inside the {lags[-1]} lags computed: the effective\n"
         f"sample size falls {n5:.1f} to {n20:.1f} times at the "
         rf"{stride_non:g}\,s stride," "\n"
         f"{t5:.1f} to {t20:.1f} at the training stride "
         r"($L = 5$ to $20$)",
         fontsize=6.1, color=NEUTRAL_GRAY, ha="left", va="center",
         linespacing=1.42, zorder=9,
         bbox=dict(facecolor="white", alpha=1.0, edgecolor="none",
                   boxstyle="round,pad=0.30"))

axa.text(0.0, 1.005, "(a)", transform=axa.transAxes, fontsize=7.4,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# ── (b) coverage of the model's own predicted sigma ──────────────────────────
axb.plot([0, 1], [0, 1], **scaffold(lw=0.9, ls="--", alpha=0.6))
axb.plot(expct, obsvd, "-", color=NON, lw=2.3, zorder=5, solid_capstyle="round")
axb.fill_between(expct, obsvd, expct, color=tint(NON, 0.86), zorder=1, lw=0)

axb.set_xlim(0, 1.0)
axb.set_ylim(0, 1.0)
axb.set_aspect("equal", adjustable="box")
axb.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
axb.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
axb.set_xlabel("nominal level", fontsize=8.4)
axb.set_ylabel("measured coverage", fontsize=8.4)
axb.tick_params(labelsize=7.4)
axb.grid(False)

axb.text(0.50, 0.565, "calibrated would sit here", color=NEUTRAL_GRAY, fontsize=6.5,
         rotation=45, rotation_mode="anchor", ha="center", va="center",
         linespacing=1.3)
i90 = int(np.argmin(np.abs(expct - 0.90)))
axb.annotate(rf"{obsvd[i90] * 100:.0f}\,\% of the time,"
             "\n" + rf"not {expct[i90] * 100:.0f}",
             xy=(expct[i90], obsvd[i90] - 0.02), xytext=(0.505, 0.085),
             fontsize=6.5, color=NON, ha="left", va="center", bbox=WBOX,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=NON,
                             connectionstyle="arc3,rad=-0.25"))

axb.text(0.0, 1.005, "(b)", transform=axb.transAxes, fontsize=7.4,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

save(f, "07_calibration")

write_prov(
    "07_calibration",
    script="book/figures/07_calibration.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023), subject-disjoint TEST split (S2 tracks), "
                   "truth clipped to the inertial record (R4.16(i))",
        "version": "book/code/07_learned_model.py -> 07_window_autocorr.npz",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_window_autocorr.npz",
        "cache_key": "(a) nonoverlap_rho_raw / trainstride_rho_raw, "
                     "*_noise_band, *_stride_s, *_decay_within_max_lag, "
                     "*_factor_L{5,10,20}; (b) reliability_expected / "
                     "reliability_observed",
        "note": "Panel (a) draws BOTH strides separately with their OWN "
                "independence bands (N = 1015 and N = 10152 give different "
                "bands); neither sequence enters its band inside 30 lags, which "
                "the cache states as a boolean, so no decay lag is drawn. The "
                "inflation factor is shown as the L = 5/10/20 sweep, never as a "
                "single number. Panel (b) is the RAW predicted-sigma coverage "
                "only: no recalibrated curve exists in any committed cache. "
                "liu2020tlio's Fig. 5 is the precedent for leading with (a); the "
                "curve is ours. " + str(z["span"]),
    },
    seed=int(z["seeds"][int(z["median_seed_by_test_p50"])]),
    params={
        "model_seed": int(z["median_seed_by_test_p50"]),
        "max_lag": int(lags[-1]),
        "nonoverlap": {"stride_s": stride_non, "n_windows": 1015,
                       "lag1_rho_raw": float(rho_non[1]),
                       "plateau_raw": float(z["nonoverlap_plateau_raw"]),
                       "noise_band": band_non,
                       "decay_within_max_lag": bool(z["nonoverlap_decay_within_max_lag"])},
        "trainstride": {"stride_s": stride_trn, "n_windows": 10152,
                        "lag1_rho_raw": float(rho_trn[1]),
                        "plateau_raw": float(z["trainstride_plateau_raw"]),
                        "noise_band": band_trn,
                        "decay_within_max_lag": bool(z["trainstride_decay_within_max_lag"])},
        "variance_inflation_by_bandwidth": {str(L): {"nonoverlap": n, "trainstride": t}
                                            for L, n, t in FACT},
        "coverage_at_nominal_0p90": float(obsvd[i90]),
        "overconfidence_factor": float(z["overconfidence_factor"]),
    },
)
