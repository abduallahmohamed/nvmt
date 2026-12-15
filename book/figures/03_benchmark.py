"""Figure: the attitude-filter bake-off as a distribution (fig:af-benchmark),
sec:af-benchmark.

Data: REAL BROAD (Laidig 2021, CC-BY-4.0) vs OptiTrack truth, undisturbed
subset. Computed + cached by coder-expert (`book/code/03_attitude_benchmark`);
this script only REPLOTS `book/figures/data/03_benchmark.npz`, no recompute.

Presentation is non-naive (no mean): for each method, per error class
(heading, inclination), the MEDIAN (P50), the P90, and the worst trial (max)
across trials. Drawn as a P50-dot / P50->P90 bar / max-marker ladder on a log
error axis so the RANKING (medians cluster low) and the TAIL (where a method
diverges) are both visible in one read. The complementary (Mahony) row is the
story: its median is competitive while its P90 and max run off the chart, the
exact behavior a bare mean hides.

DATA NOTE: the cache carries per-sample arrays only for TOTAL error
(`*_samples_deg`); heading and inclination are available as the P50/P90/max
quantiles (real, from the harness). This ladder plots those quantiles per
class, which honestly separates heading vs inclination and shows the tail; a
literal per-sample CDF split by class would need heading/incl sample arrays
from coder-expert.

Run:  python3 figures/03_benchmark.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "03_benchmark.npz"
z = np.load(NPZ, allow_pickle=True)

CLS = "undisturbed"
# rows best -> worst by heading P50 (VQF, EKF, Madgwick, Mahony); label + color
METHODS = [
    ("VQF", "State of the art (VQF)", WARM_PALETTE[0], ""),           # slate = SOTA ref
    ("EKF-thischapter", "EKF (this chapter)", WARM_PALETTE[2], ""),    # teal = ours
    ("Gradient-Madgwick", "Gradient descent (Madgwick)", WARM_PALETTE[3], ""),  # amber
    ("Complementary-Mahony", "Complementary (Mahony)", WARM_PALETTE[1], r"$^{\dagger}$"),  # coral = diverges
]


def stat(method, cls, kind, s):
    return float(z[f"{method.replace('-', '_')}__{cls}__{kind}_{s}"])


WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none", boxstyle="round,pad=0.2")
XLO, XHI = 0.3, 110

f, (axh, axi) = fig(2, 1, figsize=(5.6, 4.4),
                    gridspec_kw={"hspace": 0.30, "left": 0.32, "right": 0.965,
                                 "top": 0.90, "bottom": 0.11})


def draw_panel(ax, kind, title):
    yr = list(range(len(METHODS)))[::-1]        # top row = first method (best)
    for (mk, name, col, dag), y in zip(METHODS, yr):
        # P50/P90 = over-trials percentiles (per-trial error, then percentile),
        # matching tab:af-benchmark's over-trials semantics; max tick = worst-trial
        # RMSE. All three are over-trials, NOT pooled per-sample. (Kalman sign-off)
        p50 = stat(mk, CLS, kind, "p50_over_trials")
        p90 = stat(mk, CLS, kind, "p90_over_trials")
        mx = stat(mk, CLS, kind, "max_over_trials")
        # P50 -> P90 body
        ax.plot([p50, p90], [y, y], "-", color=col, lw=3.2, solid_capstyle="round",
                alpha=0.9, zorder=2)
        # dotted whisker P90 -> max (the tail), then max marker
        ax.plot([p90, mx], [y, y], ":", color=col, lw=1.1, alpha=0.8, zorder=1)
        ax.plot(p50, y, "o", color=col, ms=6.5, zorder=3)             # median
        ax.plot(mx, y, "|", color=col, ms=10, mew=1.6, zorder=3)      # worst trial
        # method label at left (outside)
        ax.text(-0.02, y, name + dag, transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=7.4,
                color=INK if not dag else col)
    ax.set_xscale("log")
    ax.set_xlim(XLO, XHI)
    ax.set_ylim(-0.6, len(METHODS) - 0.4)
    ax.set_yticks([])
    ax.set_xlabel(rf"{title} error (deg, log scale)", fontsize=8.5)
    ax.tick_params(axis="x", labelsize=7.5)


draw_panel(axh, "heading", "heading")
draw_panel(axi, "incl", "inclination")

# legend (P50 / P90 / max glyphs) once, in the heading panel's clear upper-right
h_p50 = plt.Line2D([], [], marker="o", ls="", color=NEUTRAL_GRAY, ms=6, label="P50 (median)")
h_bar = plt.Line2D([], [], marker="_", ls="", color=NEUTRAL_GRAY, ms=12, mew=3,
                   label=r"P50\,$\to$\,P90")
h_max = plt.Line2D([], [], marker="|", ls="", color=NEUTRAL_GRAY, ms=10, mew=1.6,
                   label="max (worst trial)")
# legend in the empty upper-right (the fast top rows don't reach large error)
axh.legend(handles=[h_p50, h_bar, h_max], loc="upper right", fontsize=6.4,
           framealpha=0.9, handletextpad=0.4, borderpad=0.4, labelspacing=0.3, ncol=1)

# annotate the Mahony tail (the takeaway), parked in the clear gap above its row
mah_max = stat("Complementary-Mahony", CLS, "heading", "max_over_trials")
axh.annotate(r"worst trial $\sim\!66^\circ$ (diverges)",
             xy=(mah_max, 0.0), xytext=(22, 0.52),
             fontsize=6.6, color=WARM_PALETTE[1], ha="center", va="center",
             arrowprops=dict(arrowstyle="->", color=WARM_PALETTE[1], lw=0.7,
                             connectionstyle="arc3,rad=0.2", shrinkB=0), bbox=WBOX)

axh.text(0.5, 1.13, "the median ranks them; the tail exposes them",
         transform=axh.transAxes, fontsize=8.2, ha="center", va="bottom",
         color=NEUTRAL_GRAY, fontweight="bold")

save(f, "03_benchmark")

write_prov(
    "03_benchmark",
    script="book/figures/03_benchmark.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD (Laidig 2021) vs OptiTrack truth, undisturbed subset",
        "version": "github.com/dlaidig/broad; harness book/code/03_attitude_benchmark",
        "license": "CC-BY-4.0 (data); baselines VQF 2.1.2 / ahrs 0.4.0 / imufusion 1.3.0 (MIT)",
        "cached_array": "book/figures/data/03_benchmark.npz",
        "note": "Per-method ladder (dot=P50, bar=P50->P90, tick=worst-trial RMSE), "
                "ALL over-trials (per-trial error then percentile: *_p50_over_trials/"
                "*_p90_over_trials/*_max_over_trials), matching tab:af-benchmark. "
                "Heading and inclination separated, undisturbed BROAD subset (n=13). "
                "Non-naive (no mean). Complementary (Mahony) diverges: heading "
                "over-trials P50 4.90, P90 56.17, worst-trial 65.7 deg. "
                + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260713,
    params={
        "class": CLS, "n_trials": int(z["n_undisturbed"]),
        "methods": [m[0] for m in METHODS],
        "heading_p50_p90_max_over_trials": {m[0]: [stat(m[0], CLS, "heading", s)
            for s in ("p50_over_trials", "p90_over_trials", "max_over_trials")] for m in METHODS},
        "incl_p50_p90_max_over_trials": {m[0]: [stat(m[0], CLS, "incl", s)
            for s in ("p50_over_trials", "p90_over_trials", "max_over_trials")] for m in METHODS},
    },
)
