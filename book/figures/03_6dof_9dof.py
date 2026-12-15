"""Figure: what the magnetometer buys (fig:af-6dof-9dof), sec:af-6dof-9dof.

Data: REAL BROAD `20_undisturbed_slow_combined_360s` (Laidig 2021, CC-BY-4.0)
vs OptiTrack truth, heading error start-anchored. Computed + cached by
coder-expert (`book/code/03_...`); this script only REPLOTS
`book/figures/data/03_6dof_9dof.npz`, no recompute. No injection.

Single takeaway: without the magnetometer, heading is the unobserved degree of
freedom and walks off without bound; the magnetometer observes it and holds it
bounded. The 6DOF (gyro + accelerometer) heading drifts across the trial
(P50 8.4, P90 12.7, max 13.8 deg) while the 9DOF (with the magnetometer) heading
stays bounded (P50 0.9, P90 2.2, max 2.8 deg). Roll and pitch stay bounded for
both (gravity observes them); heading is the difference the magnetometer makes.

Run:  python3 figures/03_6dof_9dof.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov

NPZ = DATA / "03_6dof_9dof.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t_s"]
h6 = z["hd_6d_deg"]
h9 = z["hd_9d_deg"]
C6 = WARM_PALETTE[1]     # coral = 6DOF (drifts)
C9 = WARM_PALETTE[2]     # teal  = 9DOF (bounded)
WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none", boxstyle="round,pad=0.2")

p6 = (float(z["hd_6d_p50"]), float(z["hd_6d_p90"]))
p9 = (float(z["hd_9d_p50"]), float(z["hd_9d_p90"]))

f, ax = fig(figsize=(5.6, 3.5))
ax.plot(t, h6, "-", lw=1.2, color=C6)
ax.plot(t, h9, "-", lw=1.3, color=C9)

ax.set_xlim(0, t.max())
ax.set_ylim(0, 15.2)
ax.set_xlabel("time (s)")
ax.set_ylabel(r"heading error (deg)")

# direct trace labels in clear space (6DOF drifts up-right, 9DOF flat-low)
ax.text(0.5, 1.23,
        rf"6DOF (gyro $+$ accel): heading drifts" "\n"
        rf"P50 {p6[0]:.1f}$^\circ$, P90 {p6[1]:.1f}$^\circ$",
        transform=ax.transAxes, color=C6, fontsize=7.0, ha="center", va="center", bbox=None)
ax.text(0.5, 1.08,
        rf"9DOF ($+$ magnetometer): bounded  (P50 {p9[0]:.1f}$^\circ$, P90 {p9[1]:.1f}$^\circ$)",
        transform=ax.transAxes, color=C9, fontsize=7.0, ha="center", va="center", bbox=None)

ax.text(0.015, 1.40,
        "without the magnetometer, heading is unobservable and walks off; with it, bounded",
        transform=ax.transAxes, fontsize=6.8, va="top", ha="left",
        color=NEUTRAL_GRAY, bbox=None)
ax.text(0.015, -0.35,
        "(roll and pitch stay bounded for both; heading is the DOF the magnetometer observes)",
        transform=ax.transAxes, fontsize=6.0, va="bottom", ha="left",
        color=NEUTRAL_GRAY, bbox=None)

save(f, "03_6dof_9dof")

write_prov(
    "03_6dof_9dof",
    script="book/figures/03_6dof_9dof.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD 20_undisturbed_slow_combined_360s (Laidig 2021) vs OptiTrack",
        "version": "github.com/dlaidig/broad @ data_mat; VQF-6D vs VQF-9D heading error",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/03_6dof_9dof.npz",
        "note": "REAL BROAD heading error vs OptiTrack, start-anchored so 6DOF gyro "
                "yaw drift accumulates from zero. VQF-6D (gyro+accel) heading drifts "
                "(P50 8.4/P90 12.7/max 13.8 deg); VQF-9D (+mag) bounded "
                "(0.9/2.2/2.8). No injection. " + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260713,
    params={
        "trial": str(z["trial"]),
        "hd_6d_p50_p90_max": [float(z["hd_6d_p50"]), float(z["hd_6d_p90"]), float(z["hd_6d_max"])],
        "hd_9d_p50_p90_max": [float(z["hd_9d_p50"]), float(z["hd_9d_p90"]), float(z["hd_9d_max"])],
    },
)
