"""fig:sc-clip-experiments — how clipping destroys information, and how each
recovery strategy degrades (sec:sc-clipping).

VISUALIZE-only: reads the committed, DOCUMENTED-SYNTHETIC cache
book/figures/data/04_clipping_recovery.npz (Sable) — an over-range injected onto
a real BROAD-15 inertial trace so the true peak is known (a consumer part logged
here does not flat-top on its own; the synthetic over-range is disclosed in the
caption + prov). NOTE the label/script are sc-clip-experiments / 04_clip_experiments
but the cache file is 04_clipping_recovery.npz (no 04_clip_experiments.npz exists).

Three panels (Ivy's spec):
  (a) INFORMATION DESTRUCTION — velocity deficit vs clip depth (monotone): the
      deeper the rail cuts the true peak, the more velocity a downstream
      integrator permanently loses.
  (b) RECONSTRUCTION LIMIT — reconstruction residual vs saturated-gap length,
      with the ~98 ms knee past which the gap is unrecoverable (flagged, not
      reconstructed).
  (c) POST-CLIP VELOCITY — integrating through the ~49 ms event under four
      strategies against truth: two-sided spline reconstruction is the dependable
      best (~0.24 m/s short), leave-railed a lower bound (~0.37), blanking to zero
      the worst (~0.92); a one-sided forward extrapolation lands close here
      (~0.07) but is UNRELIABLE (drawn dashed). The step is permanent.

All numbers are read from cache SCALARS (perm_verr_*), never re-derived from the
decimated plot series. Run: python3 figures/04_clip_experiments.py
"""
import numpy as np
from plotstyle import (fig, save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY,
                       hero, context, scaffold, leader, WBOX, tint)
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def hgrid(ax):
    """Horizontal-only recessive grid (scienceplots 'grid' turns on both)."""
    ax.grid(False)
    ax.grid(True, axis="y")

NAME = "04_clip_experiments"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

z = np.load(DATA / "04_clipping_recovery.npz", allow_pickle=True)

# ---- panel data ------------------------------------------------------------
depth_x = z["depth_clip_depth_ms2"]          # true peak above rail (m/s^2)
depth_y = z["depth_velocity_deficit_ms"]     # permanent velocity deficit (m/s)
gap_x = z["gap_duration_ms"]                 # saturated-gap length (ms)
gap_y = z["gap_recon_residual_ms"]           # reconstruction residual (m/s)
gap_bad = z["gap_unrecoverable"].astype(bool)
KNEE = float(z["gap_max_reconstructable_ms"])  # 98 ms

t = z["t_s"]
v_true = z["v_true"]
v_rail = z["v_leave_railed"]
v_blank = z["v_blank"]
v_recon = z["v_reconstruct"]
v_extrap = z["v_naive_extrap"]
rail_mask = z["rail_mask"].astype(bool)
# permanent velocity errors (cache scalars — one number, never re-derived)
e_recon = float(z["perm_verr_reconstruct_ms"])
e_rail = float(z["perm_verr_leave_railed_ms"])
e_blank = float(z["perm_verr_blank_ms"])
e_extrap = float(z["perm_verr_naive_extrap_ms"])

# clip-event window (for shading panel c), from the rail mask
ci = np.where(rail_mask)[0]
tw0, tw1 = t[ci[0]], t[ci[-1]]

f, (axA, axB, axC) = plt.subplots(
    1, 3, figsize=(6.846, 2.700), gridspec_kw=dict(width_ratios=[1.0, 1.0, 1.45], wspace=0.42))

# ===== (a) velocity deficit vs clip depth ==================================
axA.plot(depth_x, depth_y, "-o", color=CORAL, lw=1.8, ms=4.5,
         mfc=CORAL, mec="white", mew=0.6, zorder=5)
axA.set_xlabel("clip depth (m/s$^2$ above rail)")
axA.set_ylabel("permanent velocity\ndeficit (m/s)")
axA.set_ylim(0, depth_y.max() * 1.18)
hgrid(axA)
axA.annotate("deeper clip,\nmore lost", xy=(depth_x[-1], depth_y[-1]),
             xytext=(depth_x[0] + 0.5, depth_y.max() * 1.06),
             color=NEUTRAL_GRAY, fontsize=7.5, ha="left", va="top",
             arrowprops=leader(NEUTRAL_GRAY, rad=-0.25))
axA.text(0.5, -0.30, "(a) information destroyed", transform=axA.transAxes,
         ha="center", va="top", fontsize=8, color=INK)

# ===== (b) reconstruction residual vs saturated-gap length =================
ok = ~gap_bad
axB.axvspan(KNEE, gap_x.max() * 1.15, color=tint(CORAL, 0.88), zorder=0)
axB.plot(gap_x[ok], gap_y[ok], "-o", color=TEAL, lw=1.8, ms=4.6,
         mfc=TEAL, mec="white", mew=0.6, zorder=5)
axB.plot(gap_x[gap_bad], gap_y[gap_bad], "x", color=CORAL, ms=6, mew=1.6, zorder=5)
axB.axvline(KNEE, color=NEUTRAL_GRAY, lw=0.9, ls="--", zorder=2)
axB.set_xscale("log")
axB.set_xticks([20, 50, 100, 200])
axB.set_xticklabels(["20", "50", "100", "200"])
axB.set_xlabel("saturated-gap length (ms)")
axB.set_ylabel("reconstruction\nresidual (m/s)")
axB.set_ylim(0, gap_y.max() * 1.18)
hgrid(axB)
axB.text(gap_x[ok][0] * 0.98, gap_y[ok][-1] + 0.30, "recovered",
         color=TEAL, fontsize=7.2, ha="left", va="bottom")
axB.annotate("past $\\approx$%d ms:\nflag, don't recover" % round(KNEE),
             xy=(KNEE, gap_y.max() * 0.42),
             xytext=(gap_x[ok][0] * 0.95, gap_y.max() * 1.10),
             color=CORAL, fontsize=7.5, ha="left", va="top",
             arrowprops=leader(CORAL, rad=-0.25))
axB.text(0.5, -0.30, "(b) reconstruction limit", transform=axB.transAxes,
         ha="center", va="top", fontsize=8, color=INK)

# ===== (c) post-clip integrated velocity, four strategies vs truth =========
axC.axvspan(tw0, tw1, color=tint(SLATE, 0.85), zorder=0)
axC.plot(t, v_true, color=INK, lw=1.5, zorder=4)
axC.plot(t, v_blank, color=CORAL, lw=1.4, alpha=0.9, zorder=3)
axC.plot(t, v_rail, color=AMBER, lw=1.4, alpha=0.9, zorder=3)
axC.plot(t, v_extrap, color=SAGE, lw=1.4, ls=(0, (4, 2)), alpha=0.95, zorder=3)
axC.plot(t, v_recon, **hero(TEAL, lw=2.2))
axC.set_xlabel("time (s)")
axC.set_ylabel("integrated velocity (m/s)")
axC.set_xlim(t.min(), t.max() * 1.03)
axC.set_ylim(0, max(v_extrap.max(), v_true.max(), v_recon.max()) * 1.90)
hgrid(axC)
# Reserve the upper band for the key; the clip tag sits below it, above the trace.
axC.annotate("clip", xy=(0.5 * (tw0 + tw1), axC.get_ylim()[1] * 0.58),
             color=NEUTRAL_GRAY, fontsize=7, ha="center", va="top")

# compact ordered key in the clear upper-left (5 close-valued lines: the
# allowed legend exception; the final deficit IS the point, so it carries it)
handles = [
    Line2D([], [], color=INK, lw=1.5, label="true"),
    Line2D([], [], color=TEAL, lw=2.2, label=r"reconstruct  $-%.2f$  best" % e_recon),
    Line2D([], [], color=AMBER, lw=1.4, label=r"leave-railed  $-%.2f$" % e_rail),
    Line2D([], [], color=SAGE, lw=1.4, ls=(0, (4, 2)),
           label=r"forward-extrap  $+%.2f$  unreliable" % e_extrap),
    Line2D([], [], color=CORAL, lw=1.4, label=r"blank  $-%.2f$  worst" % e_blank),
]
leg = axC.legend(handles=handles, loc="upper left", fontsize=7,
                 handlelength=1.5, labelspacing=0.32, borderpad=0.4,
                 frameon=True, facecolor="white", framealpha=1,
                 edgecolor="none", title="final velocity error (m/s)")
leg.get_title().set_fontsize(7.0)
leg.get_title().set_color(NEUTRAL_GRAY)
axC.text(0.5, -0.30, "(c) recovery strategies integrated through the event",
         transform=axC.transAxes, ha="center", va="top", fontsize=8, color=INK)

save(f, NAME)

from provenance import write_prov
write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "note": "DOCUMENTED-SYNTHETIC over-range injected onto a REAL BROAD-15 "
                "inertial carrier (trial 15_undisturbed_fast_translation_A) so the "
                "true peak is known; a consumer part logged here does not flat-top on "
                "its own (disclosed in caption). Cache: 04_clipping_recovery.npz "
                "(Sable). Three panels: (a) velocity deficit vs clip depth (monotone); "
                "(b) reconstruction residual vs saturated-gap length, 98 ms knee past "
                "which unrecoverable/flagged; (c) integrated velocity through a ~49 ms "
                "event under 4 strategies vs truth — reconstruct 0.24 m/s (best) < "
                "leave-railed 0.37 < blank 0.92 (worst); forward-extrap 0.07 lands "
                "close HERE but is unreliable (drawn dashed). Annotation numbers read "
                "from cache scalars perm_verr_*. Owes imu-mems (Ivy) sign-off.",
        "cache": "book/figures/data/04_clipping_recovery.npz",
    },
    seed=None,
    params={"knee_ms": KNEE,
            "perm_verr_ms": {"reconstruct": e_recon, "leave_railed": e_rail,
                             "blank": e_blank, "naive_extrap": e_extrap},
            "clip_event_window_s": [round(float(tw0), 3), round(float(tw1), 3)]},
)
