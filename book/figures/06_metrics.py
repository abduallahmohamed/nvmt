"""Figure: judging a track honestly (fig:ot-metrics), sec:ot-metrics.

VISUALIZE-ONLY. Reads Cody's committed cache `06_metrics.npz`. Two panels,
each disclosed as real or synthetic:

(a) REAL route: independent-foot-reference horizontal error CDF and cached
P50/P90/P99. No mean inferred from the decimated plotting arrays.
(b) SYNTHETIC exact truth: ensemble NEES using the full posterior 6x6
position/velocity marginal. The nominal pointwise chi-square band and the
full-grid time summary are descriptive; correlated epochs do not establish
global consistency or independent coverage trials.

Run:  python3 figures/06_metrics.py
"""
import hashlib
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "06_metrics"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)

cdf_e, cdf = z["cdf_err_m"], z["cdf"]
p50, p90, p99 = float(z["cdf_p50"]), float(z["cdf_p90"]), float(z["cdf_p99"])
nt, ns = z["nees_t_s"], z["nees_series"]
dof, lo, hi = int(z["nees_dof"]), float(z["nees_lo"]), float(z["nees_hi"])
# use the ENSEMBLE-mean scalar for the annotation, NOT the decimated plotting
# series' own mean (the run-length-mismatch trap); NIS scalars are per-panel:
# real-route NIS on (a), synthetic NIS on (b) -- never mix them across panels.
ens_mean = float(z["nees_ens_mean"])
nis_syn = float(z["nis_mean"])

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

f, (axC, axN) = plt.subplots(1, 2, figsize=(5.25, 3.05),
                             gridspec_kw={"wspace": 0.36, "bottom": 0.31})

# ============ (a) position-error CDF, REAL route ============
axC.plot(cdf_e, cdf, color=SLATE, lw=1.8)
axC.fill_between(cdf_e, 0, cdf, color=SLATE, alpha=0.08, lw=0)
# percentile markers: dot on the curve + drop line to the axis
for x, y, lab, col in [(p50, 0.50, r"P50 %.1f\,m" % p50, TEAL),
                       (p90, 0.90, r"P90 %.1f\,m" % p90, AMBER),
                       (p99, 0.99, r"tail %.1f\,m" % p99, CORAL)]:
    axC.plot([x, x], [0, y], color=col, ls=":", lw=1.0)
    axC.plot([x], [y], "o", color=col, ms=6, mec=INK, mew=0.5, zorder=5)
    axC.annotate(lab, xy=(x, y), xytext=(x + 1.5, y - 0.035),
                 fontsize=7, color=col, ha="left", va="center")
axC.set_xlim(0, cdf_e.max() * 1.02)
axC.set_ylim(0, 1.02)
axC.set_xlabel("horizontal position error (m)")
axC.set_ylabel("cumulative fraction")
axC.set_title("(a) Real-route accuracy",
              fontsize=9, loc="left")
for s in ("right", "top"):
    axC.spines[s].set_visible(False)

# ============ (b) NEES consistency, SYNTHETIC ============
axN.fill_between([nt.min(), nt.max()], lo, hi, color=TEAL, alpha=0.16, lw=0,
                 label=r"nominal 95\% pointwise band")
axN.axhline(lo, color=TEAL, lw=0.8, ls="--")
axN.axhline(hi, color=TEAL, lw=0.8, ls="--")
axN.plot(nt, ns, color=CORAL, lw=1.0, alpha=0.9)
in_band = float(z["nees_ens_in_band_fraction"]) * 100
axN.axhline(ens_mean, color=INK, lw=1.2)
axN.text(0.03, 0.96, "time mean %.2f" % ens_mean,
         transform=axN.transAxes, fontsize=7, color=INK, ha="left", va="top")
f.text(0.52, 0.01,
       r"Full $6\times6$ position/velocity covariance; %d independent runs." % int(z["nees_n_runs"])
       + "\n" + r"%.1f\%% of %s warm epochs within the pointwise band." % (in_band, format(int(z["nees_n_scored_epochs_per_run"]), ","))
       + "\n" + "Correlated time samples: descriptive, no global consistency verdict.",
       ha="center", va="bottom", fontsize=6.8, color=NEUTRAL_GRAY, linespacing=1.45)
axN.set_xlim(nt.min(), nt.max())
axN.set_ylim(min(float(ns.min()), lo) - 0.4, max(float(ns.max()), hi) + 1.6)
axN.set_xlabel("time (s)")
axN.set_ylabel("NEES")
axN.set_title("(b) Synthetic, exact truth",
              fontsize=9, loc="left")
axN.legend(loc="upper left", bbox_to_anchor=(0, 0.91), fontsize=6.8, frameon=False, framealpha=0.9,
           edgecolor="none", facecolor="white")
for s in ("right", "top"):
    axN.spines[s].set_visible(False)

axC.grid(False)
axN.grid(False)
save(f, NAME)

write_prov(
    NAME, script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real+synthetic",
        "dataset": "(a) ULISS S1/TEST_01 versus independent foot reference; (b) synthetic exact truth",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "cache_sha256": hashlib.sha256((DATA / f"{NAME}.npz").read_bytes()).hexdigest(),
        "producer_provenance": f"book/figures/data/{NAME}.prov.json",
        "license": "Etalab 2.0 (real); MIT (synthetic code)",
        "note": "2026-09-12 full posterior 6x6 NEES repair. Scalar annotations use full-grid producer keys; plotting arrays are decimated. No CDF mean reconstructed. Pointwise nominal band does not imply a global consistency verdict.",
    }, seed=None,
    params={
        **{k: z[k].item() for k in z.files if k.startswith("nees_") and z[k].ndim == 0},
        "cdf_p50_m": p50, "cdf_p90_m": p90, "cdf_p99_m": p99,
        "cdf_nis_mean": float(z["cdf_nis_mean"]), "nis_mean_syn": nis_syn,
        "caption_proposal": "Accuracy and uncertainty answer different questions. Left: the ULISS S1/TEST_01 horizontal-error CDF against the independent foot reference, with cached P50, P90 and P99. Right: synthetic ensemble NEES using the full posterior six-dimensional position/velocity covariance and exact injected truth, across 25 independent seeds. The nominal 95%% pointwise ensemble band is [%.2f, %.2f]; the full-grid time mean is %.3f and %.1f%% of warm epochs lie within the band. Epochs are correlated, so these are descriptive time summaries, not a global consistency guarantee. Curves are decimated for display; scalar annotations use the full scored grid." % (lo, hi, ens_mean, in_band),
        "alt_text_proposal": "Two panels separate real-route horizontal-error percentiles from a synthetic full-covariance ensemble NEES trace. The time mean lies inside the nominal pointwise band, while a substantial fraction of correlated epochs lies below it; the figure does not declare global consistency.",
    },
)
