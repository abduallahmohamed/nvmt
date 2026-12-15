"""fig:ot-gating — the outlier gate on a real route (sec:ot-measurement-practice).

VISUALIZE-only: reads the committed REAL cache book/figures/data/06_gating.npz
(Sable), the per-fix Mahalanobis distance of every satellite fix over the ULISS
pedestrian route against the chi-square gate.

Main panel: each fix placed by its horizontal Mahalanobis distance d^2 (log y)
over route time, against the two-degree-of-freedom chi-square gate (99th
percentile at 9.21). Only three fixes exceed it (a short multipath cluster near
t = 45 s); they report a clean horizontal accuracy (~1.3 m) yet sit far from the
prediction. The worst self-flagged fix, reported at 453 m, is drawn separately:
its innovation is 331 m but its Mahalanobis distance is only 0.53 (its huge
reported covariance R shrinks d^2), so it would PASS the gate on its own — and
the shipping tracker drops it upstream anyway on its fix-type flag. The three
defenses are distinct: the quality flag, the modeled R, and this gate.

Side panel: d^2 versus reported horizontal accuracy — the correlation is only 0.14, so
the receiver's own accuracy flag barely predicts which fixes the gate rejects.

All annotated numbers are read from cache scalars. Run: python3 figures/06_gating.py
"""
import hashlib
import numpy as np
from plotstyle import (fig, save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX,
                       leader, tint)

NAME = "06_gating"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

z = np.load(DATA / "06_gating.npz", allow_pickle=True)
t = z["fix_t_s"]
d2 = z["d2_horiz"]
hacc = z["hacc_m"]
over = z["over_2dof99"].astype(bool)
GATE = float(z["gate_2dof_99"])           # 9.21
corr = float(z["corr_d2h_hacc"])          # 0.14
n_over = int(z["n_over_2dof99"])          # 3
# the worst self-flagged fix (counterfactual d^2; dropped upstream by fix-type flag)
o_t = float(z["outlier453_t_s"])
o_d2 = float(z["outlier453_d2_horiz"])
o_innov = float(z["outlier453_innov_m"])
o_hacc = float(z["outlier453_hacc_m"])

kept = ~over
f, ax = fig(figsize=(6.6, 4.5))
ax.set_position([.10,.36,.59,.48])

# gate line + rejected region tint (above the gate)
ax.axhspan(GATE, 1e3, color=tint(CORAL, 0.90), zorder=0)
ax.axhline(GATE, color=NEUTRAL_GRAY, lw=1.0, ls="--", zorder=2)

# population of kept fixes (recessive scaffold), then the 3 rejected (hero)
ax.scatter(t[kept], d2[kept], s=13, color=NEUTRAL_GRAY, alpha=0.45,
           edgecolors="none", zorder=3)
ax.scatter(t[over], d2[over], s=42, color=CORAL, edgecolors="white",
           linewidths=0.7, zorder=6)
# the 453 m self-flagged fix (separate; would pass, dropped upstream)
ax.scatter([o_t], [o_d2], s=60, marker="D", color=AMBER, edgecolors="white",
           linewidths=0.7, zorder=6)

ax.set_yscale("log")
ax.set_ylim(min(d2[d2 > 0].min(), o_d2) * .70, 60)
ax.set_xlim(-8, t.max() + 8)
ax.set_xlabel("route time (s)")
ax.set_ylabel("horizontal Mahalanobis distance $d^2$")
ax.grid(False)
ax.grid(True, axis="y")

# gate label (right end, above the line, clear of the cluster and the inset)
ax.annotate(rf"$\chi^2_2$ gate (99\%) $= {GATE:.2f}$", xy=(t.max(), GATE * 1.45),
            color=NEUTRAL_GRAY, fontsize=7.3, ha="right", va="bottom")

# rejected annotation (top, left of the inset)
ax.annotate("%d over the line near %d s, none rejected\n(reported accuracy $\\approx$1.3 m)"
            % (n_over, round(t[over].mean())),
            xy=(t[over].max(), d2[over].max()),
            xytext=(0.02, 1.045), textcoords="axes fraction", color=CORAL, fontsize=7.3,
            ha="left", va="bottom", arrowprops=leader(CORAL, rad=0.25))

# 453 m fix annotation (bottom, clear band)
ax.annotate("self-flagged 453 m fix:\ninnovation %d m but $d^2=%.2f$ (huge $R$)\n$\\Rightarrow$ would pass; dropped upstream"
            % (round(o_innov), o_d2),
            xy=(o_t, o_d2), xytext=(.0, -.29), textcoords="axes fraction", color=AMBER, fontsize=7.3,
            ha="left", va="top")

# ---- inset: d^2 vs reported accuracy (weak correlation) --------------------
axi = f.add_axes([.80,.36,.185,.48])
axi.set_facecolor("white")
axi.set_zorder(8)
axi.patch.set_alpha(1.0)
axi.scatter(hacc[kept], d2[kept], s=7, color=NEUTRAL_GRAY, alpha=0.45,
            edgecolors="none")
axi.scatter(hacc[over], d2[over], s=16, color=CORAL, edgecolors="white",
            linewidths=0.4)
axi.set_yscale("log")
axi.set_xscale("log")
axi.set_xlabel("reported accuracy (m)", fontsize=7.3, labelpad=1)
axi.set_ylabel("$d^2$", fontsize=7.3, labelpad=1)
axi.tick_params(labelsize=7.3)
axi.grid(False)
for s in axi.spines.values():
    s.set_edgecolor(NEUTRAL_GRAY)
    s.set_linewidth(0.5)
axi.spines["top"].set_visible(True)
axi.spines["right"].set_visible(True)
axi.set_title("accuracy vs. $d^2$\n$r=%.2f$ (weak)" % corr,
              fontsize=7.3, color=NEUTRAL_GRAY, pad=2)

save(f, NAME)

from provenance import write_prov
write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "06_gating.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "note": "REAL ULISS pedestrian route (06_gating.npz, Sable). 328 fixes that "
                "reached the filter, per-fix horizontal Mahalanobis distance d^2 vs "
                "route time (log y) against the 2-dof chi-square 99% gate (9.21). Only "
                "3 consecutive fixes exceed it (~45 s; the run rejected none; reported accuracy ~1.3 m "
                "yet ~6 m off). The worst self-flagged fix (453 m) is plotted "
                "separately: innovation 331 m but d^2=0.53 (huge reported R) so it "
                "would PASS the gate; the shipping tracker drops it upstream on its "
                "fix-type flag (fix_type=2, 3 sats) — three distinct defenses. Side panel: "
                "d^2 vs reported accuracy, correlation only 0.14 (weak). All numbers "
                "from cache scalars. Owes motion-tracking (Tracer) sign-off "
                "(Kalman co-review on the gate/consistency).",
        "cache": "book/figures/data/06_gating.npz",
    },
    seed=None,
    params={"gate_2dof_99": GATE, "n_over_2dof99": n_over,
            "corr_d2h_hacc": corr,
            "outlier453": {"t_s": o_t, "d2": o_d2, "innov_m": o_innov, "hacc_m": o_hacc}},
)
