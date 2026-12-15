"""Figure: preintegration over a satellite gap (fig:ot-preintegration),
sec:ot-preint.

VISUALIZE-ONLY. Reads Cody's committed cache `06_preintegration.npz` -- a
DOCUMENTED-SYNTHETIC scenario (`sim.tracker.simulate_tracker_scenario`, exact
injected truth) over a real-length 15 s gap, chosen deliberately so the
"same-trajectory" claim can be checked against EXACT truth (a real outage has no
ground-truth trajectory to compare against sample-by-sample). No numbers computed
here. Synthetic is disclosed in-figure + caption per the house rule.

The honest point (matching the chapter's "preintegration is an efficiency, not a
requirement" fieldnote): across the gap the naive per-sample double integration
and the preintegrated increment trace the EXACT SAME trajectory -- the 16 preint
points lie on the 1501-sample double-integration path (verified 0.0 m offset at
the fix times) -- and both drift equally from truth. Preintegration does not
reduce the drift; it summarizes the fast stream into one increment per fix
interval (correctable later through the bias Jacobian). So:

(a) map: truth vs the shared double-int / preint path, drift annotated.
(b) drift vs time across the 15 s gap, the drift both forms share.

Run:  python3 figures/06_preintegration.py
"""
import hashlib
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "06_preintegration"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)
t = z["t_s"]
di = z["double_int_xy"]
pi = z["preint_xy"]
pt = z["preint_t_s"]
tr = z["truth_xy"]
perr = z["double_int_perr"]

SLATE, CORAL, TEAL = WARM_PALETTE[0], WARM_PALETTE[1], WARM_PALETTE[2]
drift_final = float(perr[-1])

f, (axM, axD) = plt.subplots(1, 2, figsize=(6.4, 3.1),
                             gridspec_kw={"width_ratios": [1.32, 1.0], "wspace": 0.34})

# ============ (a) map: truth vs shared double-int/preint path ============
axM.plot(tr[:, 0], tr[:, 1], color=NEUTRAL_GRAY, lw=1.4, ls="--", label="truth")
axM.plot(di[:, 0], di[:, 1], color=CORAL, lw=1.8, label="double integration (1501 steps)")
axM.plot(pi[:, 0], pi[:, 1], "o", color=TEAL, ms=6, mec=INK, mew=0.5,
         label="preintegration (16 increments)", zorder=5)
# common start + drift caliper at the end
axM.plot(*di[0], "s", color=INK, ms=5, zorder=6)
# ha="center" at x=di[0]-1 put the note's left edge THROUGH the spine and
# onto the y-tick row ("40common start" -- Vista 2026-08-26). Anchor left,
# nudged right + up, so the whole note lives inside the panel.
axM.annotate("common start\n(last fix)", xy=di[0], xytext=(di[0, 0] + 3, di[0, 1] + 10),
             fontsize=7.5, color=INK, ha="left", va="bottom",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.7))
axM.annotate("", xy=di[-1], xytext=tr[-1],
             arrowprops=dict(arrowstyle="<->", color=WARM_PALETTE[3], lw=1.1))
axM.text(0.5 * (di[-1, 0] + tr[-1, 0]) + 1.5, 0.5 * (di[-1, 1] + tr[-1, 1]),
         r"drift" "\n" r"$%.0f$\,m" % drift_final, fontsize=8, color=WARM_PALETTE[3],
         ha="left", va="center")
axM.set_xlabel("East (m)")
axM.set_ylabel("North (m)")
axM.set_aspect("equal", adjustable="datalim")
axM.set_title(r"\textbf{(a)} same trajectory, different rate", fontsize=9, loc="left")
axM.legend(loc="upper left", fontsize=7, frameon=True, framealpha=0.9,
           edgecolor="none", facecolor="white")
# legible synthetic disclosure (the exact truth is what makes the comparison meaningful)
axM.text(0.98, 0.03, "disclosed-synthetic: exact-truth\nscenario (real-length gap)",
         transform=axM.transAxes, ha="right", va="bottom", fontsize=6.6,
         color=NEUTRAL_GRAY, style="italic")
for s in ("right", "top"):
    axM.spines[s].set_visible(False)

# ============ (b) drift vs time across the gap ============
axD.plot(t, perr, color=CORAL, lw=1.8)
axD.fill_between(t, 0, perr, color=CORAL, alpha=0.08, lw=0)
axD.plot(pt, np.interp(pt, t, perr), "o", color=TEAL, ms=5, mec=INK, mew=0.5, zorder=5)
axD.annotate((r"drift over the $15$\,s gap: $%.0f$\,m," % drift_final) + "\n"
             + r"the \emph{same} for both forms",
             xy=(t[-1], perr[-1]), xytext=(0.6, drift_final * 0.93),
             fontsize=7.5, color=INK, ha="left", va="top",
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.7))
axD.text(0.0, -0.31,
         r"preintegration reaches it at the" "\n" r"\textbf{fix rate}",
         transform=axD.transAxes, ha="left", va="top", fontsize=7, color=NEUTRAL_GRAY)
axD.set_xlabel("time into gap (s)")
axD.set_ylabel("position drift vs.\\ truth (m)")
axD.set_xlim(-0.35, float(t.max()) + 0.35)
axD.set_ylim(-0.025 * drift_final, drift_final * 1.12)
axD.set_title(r"\textbf{(b)} drift is identical", fontsize=9, loc="left")
for s in ("right", "top"):
    axD.spines[s].set_visible(False)

f.set_size_inches(6.4, 3.7)
f.subplots_adjust(bottom=.30)
save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "06_preintegration.npz").read_bytes()).hexdigest(),
        "kind": "synthetic",
        "dataset": "DOCUMENTED-SYNTHETIC scenario (sim.tracker.simulate_tracker_scenario, exact injected truth) over a real-length 15 s gap; double-integration vs preintegration",
        "version": "coder-expert 06_ot_figures.py compute_preintegration / sim.tracker",
        "license": "nvmt code MIT (synthetic)",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "SYNTHETIC exact-truth scenario (disclosed in-figure + caption; "
                "supersedes the earlier real-mislabeled prov). The scenario is "
                "synthetic BY DESIGN so the 'same trajectory' claim can be checked "
                "against EXACT injected truth over a real-length 15 s gap (a real "
                "outage has no per-sample ground truth). Naive per-sample double "
                "integration (1501 steps) and the preintegrated increment (16, one "
                "per fix interval) trace the EXACT SAME path (0.0 m offset at fix "
                "times, verified) and drift equally from truth (%.0f m). "
                "Preintegration does not reduce drift; it summarizes the fast stream "
                "at the fix rate and stays correctable under a later bias update "
                "(eq:ot-preint-bias) -- an efficiency, not extra accuracy (matches "
                "the chapter fieldnote). VISUALIZE-only. -> motion-tracking (Tracer) "
                "sign-off." % drift_final,
    },
    seed=None,
    params={"drift_final_m": drift_final, "n_double_int": int(len(t)),
            "n_preint": int(len(pt)), "gap_s": float(t.max())},
)
