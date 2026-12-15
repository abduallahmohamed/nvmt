"""Figure: magnetic-disturbance rejection at the filter level
(fig:af-disturbance), sec:af-disturbance.

Data: REAL BROAD `28_disturbed_stationary_magnet_A` (Laidig 2021, CC-BY-4.0),
a magnet fixed in the environment. The tuning-free reference filter (VQF)'s
built-in magnetic-disturbance rejection ON (default) vs OFF. Computed + cached
by coder-expert; this script only REPLOTS
`book/figures/data/03_disturbance_rejection.npz`, no recompute. No injection.

Single takeaway: detect the broken field-norm / inclination invariants, stop
trusting the magnetometer, and coast on the gyroscope through the event -- the
heading tail roughly halves. With rejection OFF the disturbance swings heading
(P50 2.77, worst 10.5 deg); with rejection ON it holds (1.53, 4.9 deg). This is
the CLEAR, purpose-built version; the case study (fig:af-case-study) shows the
gentler modest end of the same idea. The field norm (right axis) departing from
its reference marks the disturbance; the shaded bands are where the filter
flagged it and gated the magnetometer.

Run:  python3 figures/03_disturbance_rejection.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov

NPZ = DATA / "03_disturbance_rejection.npz"
z = np.load(NPZ, allow_pickle=True)

t = z["t_s"]
h_off = z["hd_off_deg"]
h_on = z["hd_on_deg"]
fnorm = z["field_norm_uT"]
F_ref = float(z["F_ref_uT"])
det = z["mag_dist_detected"].astype(bool)
OFF = WARM_PALETTE[1]     # coral = rejection off (worse)
ON = WARM_PALETTE[2]      # teal  = rejection on
BAND = WARM_PALETTE[3]    # amber = detected-disturbance band
WBOX = dict(facecolor="white", alpha=0.96, edgecolor="none", boxstyle="round,pad=0.25")

off_p50, off_max = float(z["hd_off_p50"]), float(z["hd_off_max"])
on_p50, on_max = float(z["hd_on_p50"]), float(z["hd_on_max"])
det_frac = float(z["dist_detected_frac"])

f, ax = fig(figsize=(5.6, 3.8))
YMAX = 11.6

# field norm on a twin axis (context: where the magnet event is)
ax2 = ax.twinx()
ax2.spines["right"].set_visible(True)   # twin axis keeps its own right spine
ax2.plot(t, fnorm, "-", lw=0.7, color=NEUTRAL_GRAY, alpha=0.4)
ax2.axhline(F_ref, color=NEUTRAL_GRAY, lw=0.7, ls="--", alpha=0.7)
ax2.set_ylim(12, 86)
ax2.set_ylabel(r"field norm ($\mu$T)", fontsize=8, color=NEUTRAL_GRAY)
ax2.tick_params(axis="y", labelsize=7, colors=NEUTRAL_GRAY)
# 5 uT below the rule, not 2: the field-norm trace rides back at ~F_ref after
# the event and struck the label (Vista 2026-08-26).
ax2.text(0.99, 1.035, rf"$F_\mathrm{{ref}}={F_ref:.0f}$",
         transform=ax2.transAxes, fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="bottom")

# shaded bands where the filter flagged the disturbance (mag gated)
ax.fill_between(t, 0, YMAX, where=det, color=BAND, alpha=0.22, lw=0, zorder=1)

ax.plot(t, h_off, "-", lw=0.9, color=OFF, alpha=0.9, zorder=5)
ax.plot(t, h_on, "-", lw=1.3, color=ON, zorder=6)
ax.set_xlim(0, t.max())
ax.set_ylim(0, YMAX)
ax.set_zorder(ax2.get_zorder() + 1)
ax.patch.set_visible(False)
ax.set_xlabel("time (s)")
ax.set_ylabel(r"heading error (deg)")

# direct labels, re-anchored into the CLEAR MIDDLE band (t~85) so their left
# edges clear the sharp coral peak + field-norm spike at the first event (t~35);
# opaque white backing so no trace shows through (DESIGN.md label-hygiene)
ax.text(0.0, 1.23,
        r"rejection OFF: disturbance swings heading",
        transform=ax.transAxes, color=OFF, fontsize=6.9, ha="left", va="center", bbox=None, zorder=7)
ax.text(0.0, 1.10,
        r"rejection ON: detect $+$ coast on the gyro, heading holds",
        transform=ax.transAxes, color=ON, fontsize=6.9, ha="left", va="center", bbox=None, zorder=7)
ax.text(0.0, -0.42,
        rf"disturbance detected, mag gated" "\n" rf"({det_frac*100:.0f}\% of samples)",
        transform=ax.transAxes, color=BAND, fontsize=6.6, ha="left", va="center", bbox=None, zorder=7)

# takeaway parked in the clear upper-right (both traces are low there)
ax.text(1.0, -0.32,
        rf"the tail halves:" "\n"
        rf"worst {off_max:.1f}$^\circ\!\to${on_max:.1f}$^\circ$" "\n"
        rf"median {off_p50:.1f}$^\circ\!\to${on_p50:.1f}$^\circ$",
        transform=ax.transAxes, fontsize=6.6, va="top", ha="right",
        color=INK, bbox=None)

ax2.grid(False)
save(f, "03_disturbance_rejection")

write_prov(
    "03_disturbance_rejection",
    script="book/figures/03_disturbance_rejection.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD 28_disturbed_stationary_magnet_A (Laidig 2021) vs OptiTrack",
        "version": "github.com/dlaidig/broad; VQF-9D magDistRejection ON vs OFF",
        "license": "CC-BY-4.0",
        "trial": str(z["trial"]),
        "cached_array": "book/figures/data/03_disturbance_rejection.npz",
        "note": "REAL BROAD stationary-magnet disturbance trial. VQF-9D built-in "
                "magnetic-disturbance rejection ON vs OFF. ON P50 1.53/max 4.9 deg "
                "(5% of samples flagged/gated); OFF P50 2.77/max 10.5 deg. Field norm "
                f"departs from F_ref {F_ref:.0f} uT during the event; shaded bands = "
                "where the filter detected the disturbance and gated the mag. No "
                "injection. " + str(z["provenance"]),
    },
    seed=int(z["seed"]) if str(z["seed"]).isdigit() else 20260713,
    params={
        "trial": str(z["trial"]),
        "hd_on_p50_max": [on_p50, on_max], "hd_off_p50_max": [off_p50, off_max],
        "F_ref_uT": F_ref, "dist_detected_frac": det_frac,
    },
)
