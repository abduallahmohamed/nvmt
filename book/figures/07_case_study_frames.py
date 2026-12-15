"""fig:mm-case-study, redrawn on the promoted RW3 caches (three heading framings).

Neighbour of the PINNED 07_case_study.py (which reads the test-calibrated
07_case_study.npz and is left untouched). VISUALIZE-ONLY:
  * panel (a), the 120 s placement map, reads 07_case_study_valcal.npz: the
    published run objects, validation-calibrated. Those tracks exist ONLY under
    the reference-course framing, so every fused track is drawn TINTED and the
    inset is titled "upper bound (truth)"; the coast excursion (no increments,
    identical in every framing) stays the panel's hero.
  * panel (b), the sweep, reads 07_case_study_frames.npz cell for cell
    (<frame>__<arm>__p50_m__per_placement and __median), as small multiples in
    the table's column order: gyro-carried course and tracker course at full
    weight (deployable), reference course tinted and titled "upper bound
    (truth)" (RW3-R12: refcourse is never the hero). Dots, not bars, because the
    axis is logarithmic (same reasoning as the pinned script). The median over
    placements is the fifth group, set apart by a rule: it is the only summary
    the experiment supports.
Same visual language as fig:mp-outage (09p_system_outage.py).

Run:  python3 book/figures/07_case_study_frames.py
"""
import hashlib
import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, tint)
from provenance import write_prov

NAME = "07_case_study_frames"
NPZ_MAP = DATA / "07_case_study_valcal.npz"
NPZ_FR = DATA / "07_case_study_frames.npz"
z = np.load(NPZ_MAP, allow_pickle=True)
fr = np.load(NPZ_FR, allow_pickle=True)

t = np.asarray(z["fig_t_s"], float)
ref = np.asarray(z["fig_ref_xy_m"], float)
mask = np.asarray(z["fig_outage_mask"], bool)
T0, T1 = float(z["fig_outage_t0_s"]), float(z["fig_outage_t1_s"])
WINDOWS = np.asarray(z["fig_sweep_outage_windows_s"], float)
W0, W1 = (float(v) for v in z["fig_recommended_window_s"])
win = (t >= W0) & (t <= W1)

# arm colour language kept from the pinned figure
ARMS = [  # (frames token, map key, legend label, colour)
    ("coast", "fig_coast_xy_m", "coast", WARM_PALETTE[1]),
    ("cv", "fig_cv_xy_m", "constant velocity", WARM_PALETTE[0]),
    ("learned_recal", "fig_learned_recal_xy_m", "learned, recalibrated", WARM_PALETTE[2]),
    ("learned_raw", "fig_learned_raw_xy_m", "learned, raw", WARM_PALETTE[3]),
]
FRAMES = [  # (token, title, subtitle, muted) -- table column order Gyro, Trk., Ref.
    ("gyroframe", "gyro-carried course", "deployable", False),
    ("trackercourse", "tracker course", "deployable", False),
    ("refcourse", "reference course", "upper bound (truth)", True),
]
STARTS = np.asarray(fr["sweep_starts_s"], float)

# --- consistency asserts: the two caches describe the same experiment --------
assert np.allclose(STARTS, np.asarray(z["sweep_starts_s"], float))
assert str(fr["route_track"]) == str(z["route_track"])
SWEEP = json.loads(str(z["sweep_json"]))
for tok, skey in (("coast", "coast_p50_m"), ("cv", "cv_p50_m"),
                  ("learned_recal", "recal_p50_m"), ("learned_raw", "raw_p50_m")):
    a = np.asarray(fr[f"refcourse__{tok}__p50_m__per_placement"], float)
    assert np.allclose(a, [r[skey] for r in SWEEP], rtol=1e-9), tok  # map run == ref column
for fm, *_ in FRAMES:  # coast has no increments: identical in every framing
    assert np.allclose(fr[f"{fm}__coast__p50_m__per_placement"],
                       fr["refcourse__coast__p50_m__per_placement"])

FS_K, FS_L, FS_T = 6.5, 7.0, 7.0

f = plt.figure(figsize=(3.76, 5.25))
gs = GridSpec(2, 3, figure=f, height_ratios=[2.75, 1.3], hspace=0.43, wspace=0.12,
              left=0.15, right=0.985, top=0.985, bottom=0.075)
axm = f.add_subplot(gs[0, :])
AXB = [f.add_subplot(gs[1, i]) for i in range(3)]
for a in AXB[1:]:
    a.sharey(AXB[0])


# ══════════ (a) the 120 s placement (reference-course runs) ═════════════════
def draw_map(ax, zoom, context=True):
    if context:
        ax.plot(ref[win, 0], ref[win, 1], "-", color=NEUTRAL_GRAY, lw=1.4,
                alpha=0.38, solid_capstyle="round", zorder=2)
    ax.plot(ref[mask, 0], ref[mask, 1], "-", color=NEUTRAL_GRAY, lw=2.8,
            alpha=0.55, solid_capstyle="round", zorder=3)
    for i, (_, key, _, col) in enumerate(ARMS):
        c = col if i == 0 else tint(col, 0.45)   # fused runs = refcourse: tinted
        xy = np.asarray(z[key], float)
        if context:
            ax.plot(xy[win, 0], xy[win, 1], "-", color=c, lw=0.6, alpha=0.45,
                    zorder=4, dashes=(3.0, 2.0))
        ax.plot(xy[mask, 0], xy[mask, 1], "-", color=c,
                lw=(1.6 if zoom else 1.4) if i else 1.8, alpha=0.95, zorder=5 if i else 6)
        ax.plot(xy[mask][-1, 0], xy[mask][-1, 1], "o", color=c,
                ms=3.8 if zoom else 3.2, zorder=6)
    ax.plot(ref[mask][0, 0], ref[mask][0, 1], "o", color=INK, ms=3.8, zorder=7)
    ax.set_aspect("equal")
    ax.grid(False)


draw_map(axm, zoom=False)
axm.tick_params(labelsize=FS_K, length=2.2, pad=1.5)
axm.set_xlabel("local frame, x (m)", fontsize=FS_L, labelpad=1.5)
axm.set_ylabel("local frame, y (m)", fontsize=FS_L, labelpad=1.5)
for sp in ("top", "right"):
    axm.spines[sp].set_visible(False)
for w0, w1 in WINDOWS:
    if abs(w0 - T0) < 1e-6:
        continue
    seg = (t >= w0) & (t <= w1)
    axm.plot(ref[seg, 0], ref[seg, 1], "-", color=NEUTRAL_GRAY, lw=2.4,
             alpha=0.22, solid_capstyle="round", zorder=1)

axi = inset_axes(axm, width="40%", height="50%", loc="upper right", borderpad=0.25)
draw_map(axi, zoom=True, context=False)
sx = np.concatenate([np.asarray(z[k], float)[mask, 0] for _, k, _, _ in ARMS[1:]]
                    + [ref[mask, 0]])
sy = np.concatenate([np.asarray(z[k], float)[mask, 1] for _, k, _, _ in ARMS[1:]]
                    + [ref[mask, 1]])
px, py = 0.10 * (np.ptp(sx) + 1), 0.10 * (np.ptp(sy) + 1)
axi.set_xlim(sx.min() - px, sx.max() + px)
axi.set_ylim(sy.min() - py, sy.max() + py)
axi.set_xticks([]); axi.set_yticks([])
axi.set_facecolor("white")
for sp in axi.spines.values():
    sp.set_visible(True); sp.set_color(NEUTRAL_GRAY); sp.set_linewidth(0.5)
axi.text(0.5, 1.03, "fused runs, reference course:\nupper bound (truth)",
         transform=axi.transAxes, fontsize=FS_K, color=NEUTRAL_GRAY,
         ha="center", va="bottom", linespacing=1.15)

cmask = np.asarray(z["fig_coast_xy_m"], float)[mask]
axm.annotate("the coast leaves the route;\nthe fused runs stay near it",
             xy=tuple(cmask[int(0.52 * len(cmask))]),
             xytext=(0.03, 0.36), textcoords="axes fraction",
             fontsize=FS_K, color=WARM_PALETTE[1], ha="left", va="center",
             linespacing=1.3,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=WARM_PALETTE[1],
                             connectionstyle="arc3,rad=-0.22"))
axm.text(0.03, 0.05,
         rf"masked {T0:.0f}--{T1:.0f}\,s bold; drawn {W0:.0f}--{W1:.0f}\,s;" "\n"
         "pale segments: the other placements",
         transform=axm.transAxes, fontsize=FS_K, color=NEUTRAL_GRAY,
         ha="left", va="bottom", linespacing=1.3, zorder=9,
         bbox=dict(facecolor="white", alpha=1.0, edgecolor="none",
                   boxstyle="round,pad=0.25"))
axm.text(-0.13, 1.0, "(a)", transform=axm.transAxes, fontsize=FS_K,
         color=NEUTRAL_GRAY, ha="left", va="top")

# ══════════ (b) the sweep under three heading framings ═══════════════════════
XG = np.array([0.0, 1.0, 2.0, 3.0, 4.35])     # four placements | median
W = 0.19
for ax, (fm, title, sub, muted) in zip(AXB, FRAMES):
    vals = np.array([list(fr[f"{fm}__{tok}__p50_m__per_placement"]) +
                     [float(fr[f"{fm}__{tok}__p50_m__median"])] for tok, *_ in ARMS])
    for gi in range(len(XG)):
        ax.plot(XG[gi] + (np.arange(4) - 1.5) * W, vals[:, gi], "-",
                color=NEUTRAL_GRAY, lw=0.6, alpha=0.28 if not muted else 0.15, zorder=2)
    for j, (tok, _, _, col) in enumerate(ARMS):
        c = tint(col, 0.5) if (muted and j) else (tint(col, 0.35) if muted else col)
        ax.plot(XG + (j - 1.5) * W, vals[j], ls="none", marker="o", ms=3.4,
                mfc=tint(c, 0.25), mec=c, mew=0.9, zorder=5)
    ax.axvline(3.68, color=NEUTRAL_GRAY, lw=0.5, alpha=0.5, zorder=1)
    ax.set_yscale("log")
    ax.set_ylim(4.0, 140)
    ax.set_xlim(-0.55, 4.9)
    ax.set_xticks(XG)
    ax.set_xticklabels(["60", "120", "180", "240", "med."], fontsize=FS_K)
    ax.tick_params(axis="x", length=0, pad=2)
    ax.xaxis.set_minor_locator(plt.NullLocator())
    ax.tick_params(axis="y", labelsize=FS_K, length=2.2, pad=1.5)
    ax.grid(False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.text(0.0, 1.105, title, transform=ax.transAxes, fontsize=FS_T,
            color=INK if not muted else NEUTRAL_GRAY, ha="left", va="bottom")
    ax.text(0.0, 1.015, sub, transform=ax.transAxes, fontsize=FS_K,
            color=NEUTRAL_GRAY, style="italic" if muted else "normal",
            ha="left", va="bottom")
for a in AXB[1:]:
    plt.setp(a.get_yticklabels(), visible=False)
AXB[0].set_yticks([5, 10, 20, 50, 100])
AXB[0].set_yticklabels(["5", "10", "20", "50", "100"])
AXB[0].yaxis.set_minor_locator(plt.NullLocator())
AXB[0].set_ylabel("median error over\nthe outage (m)", fontsize=FS_L, labelpad=2)
AXB[1].set_xlabel("outage starts at (s), then median over the four",
                  fontsize=FS_K, labelpad=2, color=NEUTRAL_GRAY)
AXB[0].text(-0.45, 1.36, "(b)", transform=AXB[0].transAxes, fontsize=FS_K,
            color=NEUTRAL_GRAY, ha="left", va="top")

handles = [plt.Line2D([], [], ls="none", marker="o", ms=3.4, mfc=tint(c, 0.25),
                      mec=c, mew=0.9) for *_, c in ARMS]
f.legend(handles, [lbl for _, _, lbl, _ in ARMS], loc="lower center",
         bbox_to_anchor=(0.5, 1.25), bbox_transform=AXB[1].transAxes, ncol=4, fontsize=FS_K, frameon=False,
         handlelength=0.8, handletextpad=0.3, columnspacing=0.9)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS (Fu 2023) route S2/TEST_06, held-out subject S2, against "
                   "the independent foot reference",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_arrays": {
            "book/figures/data/07_case_study_valcal.npz":
                hashlib.sha256(NPZ_MAP.read_bytes()).hexdigest(),
            "book/figures/data/07_case_study_frames.npz":
                hashlib.sha256(NPZ_FR.read_bytes()).hexdigest(),
        },
        "producer_provenance": ["book/figures/data/07_case_study_valcal.prov.json",
                                "book/figures/data/07_case_study_frames.prov.json"],
        "cache_keys": "valcal: fig_t_s, fig_ref_xy_m, fig_{coast,cv,learned_recal,"
                      "learned_raw}_xy_m, fig_outage_mask, fig_outage_t0_s/t1_s, "
                      "fig_recommended_window_s, fig_sweep_outage_windows_s, sweep_json; "
                      "frames: {gyroframe,trackercourse,refcourse}__{coast,cv,"
                      "learned_recal,learned_raw}__p50_m__{per_placement,median}",
        "note": "Neighbour of the pinned 07_case_study.py. Panel (a) tracks exist "
                "only under the reference-course framing (truth-derived), so the "
                "fused tracks are tinted and labelled upper bound; the coast is "
                "framing-independent. Panel (b) is tab:mm-case-study drawn: three "
                "framings as small multiples, gyro and tracker deployable at full "
                "weight, reference tinted. Script asserts the refcourse column "
                "equals valcal sweep_json and coast is identical in every framing. "
                "Validation recalibration factor recal_factor_val = %.6f." %
                float(fr["recal_factor_val"]),
    },
    seed=int(fr["model_seed"]),
    params={
        "drawn_placement_s": [T0, T1], "drawn_span_s": [W0, W1],
        "sweep_starts_s": STARTS.tolist(), "outage_s": float(fr["outage_s"]),
        "medians_m": {fm: {tok: float(fr[f"{fm}__{tok}__p50_m__median"])
                           for tok, *_ in ARMS} for fm, *_ in FRAMES},
        "gyro_yaw_sign": float(fr["gyro_yaw_sign"]),
    },
)
