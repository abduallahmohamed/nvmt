"""Figure: cold-start initialization (fig:af-coldstart), sec:af-... .

Data: REAL BROAD `01_undisturbed_slow_rotation_A` (Laidig 2021, CC-BY-4.0),
nvmt MEKF cold start vs OptiTrack. Computed + cached by coder-expert; this
script only REPLOTS `book/figures/data/03_coldstart.npz`, no recompute.

DISCLOSURE (caption layer): the "cold" filter is initialized with a
DELIBERATELY WRONG attitude (120 deg off) as a stand-in for having no prior
knowledge, because on this trial an identity init happens to be coincidentally
good. The 120 deg init starts ~74 deg from the analytic TRIAD estimate.

Single takeaway: initialize analytically, and start uncertain (a large initial
covariance P0). Two curves vs time:
 - the deliberately-wrong cold init's disagreement from the estimate washes out
   from ~74 deg to under 5 deg in 2.46 s once the filter (with a correct large
   P0) trusts the measurements;
 - the analytic TRIAD-init error against optical truth is flat and low from
   t=0 (P50 2.94 deg, max 4.6 deg): the analytic init is genuinely good
   immediately, so you never pay the transient.

Run:  python3 figures/03_coldstart.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov

NPZ = DATA / "03_coldstart.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t_s"]
dis = z["init_disagreement_deg"]         # cold (120-wrong) init vs estimate
tri = z["err_triad_vs_truth_deg"]        # analytic TRIAD init vs OptiTrack truth
t_conv = float(z["converge_5deg_s"])
cold0 = float(z["cold_init_disagreement_deg"])
tri_p50 = float(z["triad_err_p50_deg"])
tri_max = float(np.nanmax(tri))

COLD = WARM_PALETTE[1]     # coral = the deliberately-wrong cold init (the cost)
TRIAD = WARM_PALETTE[2]    # teal  = analytic init, good from t=0
WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none", boxstyle="round,pad=0.2")

f, ax = fig(figsize=(5.5, 3.0))
ax.plot(t, dis, "-", lw=1.4, color=COLD, zorder=4)
ax.plot(t, tri, "-", lw=1.4, color=TRIAD, zorder=5)

# convergence marker
ax.axvline(t_conv, color=NEUTRAL_GRAY, lw=0.9, ls="--", zorder=2)
ax.axhline(5, color=NEUTRAL_GRAY, lw=0.6, ls=":", alpha=0.7, zorder=1)

ax.set_xlim(0, t.max())
ax.set_ylim(0, cold0 * 1.12)
ax.set_xlabel("time since start (s)")
ax.set_ylabel(r"angle (deg)")

# cold-init curve label (on the decaying part, upper area)
ax.annotate("deliberately-wrong 120$^\\circ$ init\n" r"(stand-in for no prior)",
            xy=(t[np.argmin(np.abs(t - 1.15))], dis[np.argmin(np.abs(t - 1.15))]), xytext=(4.6, 0.72 * cold0),
            fontsize=6.6, color=COLD, ha="center", va="center",
            arrowprops=dict(arrowstyle="->", color=COLD, lw=0.7))
# convergence callout
ax.text(t_conv + 0.4, 0.40 * cold0,
        rf"within $5^\circ$ of the analytic run" "\n" rf"in {t_conv:.2f}\,s",
        fontsize=6.6, color=NEUTRAL_GRAY, ha="left", va="center", bbox=None)
# triad flat-from-t0 label (near the low flat line, with a leader down)
ax.annotate("analytic TRIAD init: good from $t=0$\n"
            rf"(P50 {tri_p50:.1f}$^\circ$, max {tri_max:.1f}$^\circ$)",
            xy=(13.5, tri[np.argmin(np.abs(t - 13.5))]), xytext=(11.0, 0.30 * cold0),
            fontsize=6.6, color=TRIAD, ha="center", va="center",
            arrowprops=dict(arrowstyle="->", color=TRIAD, lw=0.7))

ax.text(0.985, 1.20,
        "initialize analytically, and start uncertain (large $P_0$):\n"
        rf"even a $120^\circ$-wrong init washes out in {t_conv:.2f}\,s",
        transform=ax.transAxes, fontsize=6.8, ha="right", va="top",
        color=INK, bbox=None)

save(f, "03_coldstart")

write_prov(
    "03_coldstart",
    script="book/figures/03_coldstart.py",
    data_source={
        "kind": "real+injected",
        "dataset": "BROAD 01_undisturbed_slow_rotation_A (Laidig 2021) vs OptiTrack",
        "version": "nvmt MEKF cold-start; harness 03_coldstart",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/03_coldstart.npz",
        "note": "REAL BROAD MEKF cold start. The 'cold' filter is DISCLOSED-INJECTED "
                "with a DELIBERATELY WRONG 120 deg initial attitude (cold_init_quat) "
                "as a stand-in for no prior knowledge (identity is coincidentally good "
                f"on this trial). Its disagreement from the estimate starts {cold0:.1f} "
                f"deg and washes out to <5 deg in {t_conv:.2f} s given a correct large "
                f"P0. The analytic TRIAD-init error vs OptiTrack truth is flat from t=0 "
                f"(P50 {tri_p50:.2f}, max {tri_max:.2f} deg) -- the analytic init is "
                "genuinely good immediately. " + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260713,
    params={
        "trial": str(z["trial"]),
        "cold_init_disagreement_deg": cold0,
        "converge_5deg_s": t_conv,
        "triad_err_p50_deg": tri_p50, "triad_err_max_deg": tri_max,
        "cold_init_quat": [float(v) for v in z["cold_init_quat"]],
    },
)
