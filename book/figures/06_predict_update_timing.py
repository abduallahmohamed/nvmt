"""Figure: predicting fast, correcting slow (fig:ot-timing), sec:ot-ekf.

VISUALIZE-ONLY. Reads Cody's committed cache `06_predict_update_timing.npz`
(the loosely-coupled tracker on a real ULISS outdoor segment): high-rate inertial
prediction steps between sparse satellite corrections. No numbers computed here.

Two stacked panels sharing the time axis (a small-multiple, so there is ONE axis
meaning per panel -- no dual-scale): the top is the inertial-prediction comb at
~50 Hz (600 steps over 12 s); the bottom is the satellite corrections at 1 Hz
(12 fixes), each drawn as a stem whose height is that fix's real innovation
magnitude (the correction the fix applies). The single takeaway is the rate
contrast: about fifty predictions between each correction. The 15-DOF state that
every prediction carries is annotated.

Run:  python3 figures/06_predict_update_timing.py
"""
import hashlib
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "06_predict_update_timing"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)

imu_t = z["imu_t_s"]
fix_t = z["fix_t_s"]
innov = z["fix_innov_m"]
imu_fs = float(z["imu_fs_hz"])
gps_fs = float(z["gps_fs_hz"])
ratio = int(round(imu_fs / gps_fs))

SLATE, CORAL, TEAL = WARM_PALETTE[0], WARM_PALETTE[1], WARM_PALETTE[2]

f, (axU, axL) = plt.subplots(
    2, 1, figsize=(5.6, 3.0), sharex=True,
    gridspec_kw={"height_ratios": [1.0, 1.8], "hspace": 1.0})

# ---- top: inertial-prediction comb (rate, no y-value) ----
axU.vlines(imu_t, 0, 1, color=SLATE, lw=0.6, alpha=0.85)
axU.set_ylim(0, 1.42)
axU.set_yticks([])
axU.grid(False)
for s in ("left", "right", "top"):
    axU.spines[s].set_visible(False)
axU.spines["bottom"].set_visible(False)
axU.tick_params(axis="x", length=0)
axU.text(0.0, 1.22, r"\textbf{inertial prediction} $\;\approx\!50$\,Hz "
         r"(%d steps over 12\,s)" % len(imu_t),
         transform=axU.get_yaxis_transform(),
         ha="left", va="center", fontsize=9, color=SLATE)

# bracket INSIDE the block (white) over one inter-fix interval: ~ratio predictions
i0, i1 = fix_t[5], fix_t[6]
axU.annotate("", xy=(i1, 0.46), xytext=(i0, 0.46),
             arrowprops=dict(arrowstyle="<->", color="white", lw=1.1))
axU.text((i0 + i1) / 2, 0.74, r"$\approx\!%d$ here" % ratio,
         ha="center", va="center", fontsize=8, color="white")

# ---- bottom: satellite corrections as innovation stems (1 Hz) ----
markerline, stemlines, baseline = axL.stem(fix_t, innov, basefmt=" ")
plt.setp(stemlines, color=CORAL, lw=1.6)
plt.setp(markerline, color=CORAL, markersize=6, markeredgecolor=INK, markeredgewidth=0.5)
axL.set_ylim(0, max(innov) * 1.45)
axL.set_ylabel("fix innovation (m)", fontsize=9)
axL.set_xlabel("time (s)", fontsize=9)
axL.set_xlim(0, float(z["window_s"]))
for s in ("right", "top"):
    axL.spines[s].set_visible(False)
axL.text(0.02, 0.93, r"\textbf{satellite correction} $\;%g$\,Hz (%d fixes)"
         % (gps_fs, len(fix_t)), transform=axL.transAxes,
         ha="left", va="top", fontsize=9, color=CORAL)

# 15-DOF state annotation, parked in the clear upper-right of the lower panel
axL.text(1.0, 1.38,
         r"every step carries the 15-DOF state"
         "\n" r"$[\,\mathbf{p};\mathbf{v};\mathbf{q};\mathbf{b}_g;\mathbf{b}_a\,]$",
         transform=axL.transAxes, ha="right", va="bottom", fontsize=8, color=INK)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "06_predict_update_timing.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "dataset": "ULISS (Fu 2023) real outdoor segment; loosely-coupled tracker (sim/tracker.py)",
        "version": "coder-expert 06_ot_figures.py / sim.tracker",
        "license": "Etalab Open License 2.0 (ULISS data); nvmt code MIT",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "note": "Multi-rate timeline: inertial prediction comb at ~50 Hz (600 steps "
                "over 12 s) vs satellite corrections at 1 Hz (12 fixes), each stem "
                "height = that fix's real innovation magnitude (~1.2-1.5 m). Rate "
                "ratio ~50 predictions per fix. 15-DOF state annotated. Two stacked "
                "panels share the time axis (one axis-meaning each). VISUALIZE-only "
                "from Cody's cache. -> motion-tracking (Tracer) sign-off.",
    },
    seed=None,
    params={"imu_fs_hz": imu_fs, "gps_fs_hz": gps_fs, "ratio": ratio,
            "n_predict": int(len(imu_t)), "n_fix": int(len(fix_t))},
)
