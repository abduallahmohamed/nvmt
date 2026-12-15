"""Figure: the motion manifold, measured (fig:mm-manifold), sec:mm-manifold.
The chapter's thesis figure.

VISUALIZE-ONLY. Every value is read from the ONE committed cache
`book/figures/data/07_speed_distribution.npz` (R4.6) at draw time.

WHAT IS AND IS NOT DRAWN. The FIGREQ's original overlay -- the constant-velocity
baseline's per-window error on these same axes -- CANNOT be drawn and is not
approximated here (Neo's fill correction, R4.20(ii)): this cache holds
distributions only, and the only per-window CV error lives in 07_baselines on a
DIFFERENT windowing (17,923 strided windows here against 1,775 non-overlapping
there). Merging them would imply a correspondence that does not exist. The error
story is carried by fig:mm-pockets instead, which is what the prose now says.

AXES. The cache carries per-window SPEED (`speed_ms`, net displacement over a
centred 1 s window, R4.15) and per-window HEADING CHANGE (`heading_change_deg`).
There is no per-window speed-CHANGE array for this corpus, so the x axis is
speed, and the narrowness of the distribution in x is what carries "speed barely
changes". The caption was corrected to match; nothing is outstanding here.

POPULATIONS ARE KEPT STRAIGHT (NeoG's sign-off). The x marginal and its P50/P90
run over ALL windows, because speed is defined everywhere. The y marginal and
its +-P90 band run over WALKING windows ONLY, because heading change is
undefined below `still_speed_ms` -- an annotation and the histogram under it
must share one census. The label on the blob is the JOINT share of windows that
are both walking and inside that band, counted directly rather than inferred
from an x-axis-only fraction.

Heading change is UNDEFINED below `still_speed_ms` (no displacement, no
bearing) and the cache labels the stationary value NOISE. That strip is greyed
and named rather than quietly plotted as if it meant something.

Run:  python3 book/figures/07_manifold.py
"""
import hashlib
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint, scaffold)
from provenance import write_prov

NPZ = DATA / "07_speed_distribution.npz"
z = np.load(NPZ, allow_pickle=True)

speed = np.asarray(z["speed_ms"], float)
head = np.asarray(z["heading_change_deg"], float)
walking = np.asarray(z["walking_mask"], bool)
STILL = float(z["still_speed_ms"])
WIN_S = float(z["window_s"])

SLATE, CORAL, AMBER = WARM_PALETTE[0], WARM_PALETTE[1], WARM_PALETTE[3]
hw90 = float(np.percentile(np.abs(head[walking]), 90))   # walking-only, by definition
DENSITY = LinearSegmentedColormap.from_list(
    "bookslate", ["#FFFFFF", tint(SLATE, 0.72), tint(SLATE, 0.30), SLATE, "#22375A"])

XLIM = (0.0, 1.90)
YLIM = (-180.0, 180.0)

f = plt.figure(figsize=(5.72, 4.85))
gs = f.add_gridspec(2, 2, width_ratios=[4.1, 1.0], height_ratios=[1.0, 4.1],
                    wspace=0.055, hspace=0.055,
                    left=0.095, right=0.905, top=0.965, bottom=0.29)
ax = f.add_subplot(gs[1, 0])
axt = f.add_subplot(gs[0, 0], sharex=ax)
axr = f.add_subplot(gs[1, 1], sharey=ax)
axc = f.add_subplot(gs[0, 1])

# ── the joint density ────────────────────────────────────────────────────────
hb = ax.hexbin(speed, head, gridsize=(46, 34), extent=(*XLIM, *YLIM),
               cmap=DENSITY, norm=LogNorm(vmin=1, vmax=None), mincnt=1,
               linewidths=0.0, zorder=2)

# the strip where heading change has no meaning, named rather than hidden
ax.axvspan(XLIM[0], STILL, color="#F2F2F2", zorder=3, lw=0)
ax.axvline(STILL, **scaffold(lw=0.7, ls="-", alpha=0.5, zorder=4))

ax.set_xlim(*XLIM)
ax.set_ylim(*YLIM)
ax.set_yticks([-180, -90, 0, 90, 180])
ax.set_xlabel(rf"per-window speed (m/s, over {WIN_S:g}\,s)", fontsize=8.5)
ax.set_ylabel("per-window heading change (deg)", fontsize=8.5)
ax.tick_params(labelsize=7.5)
ax.grid(False)

# ── direct labels: the core and the tail (no legend to decode) ───────────────
# The label on the BLOB has to be a JOINT fact. `walking_frac` is an x-axis-only
# quantity (speed >= 0.8 m/s) and printing it here would read as the blob's
# share, so the share of windows inside BOTH the walking cut and the +-P90
# heading band is counted directly.
core_mask = walking & (np.abs(head) <= hw90)
CORE_FRAC = float(np.mean(core_mask))
# Labels below the density leave the full cell population visible.
f.text(.095,.16,rf"core: {CORE_FRAC*100:.0f}\,\% of all windows (walking and within the heading band)",
       fontsize=6.6,color=SLATE,ha="left",va="top")
f.text(.095,.115,"tail: starts, stops, turns and transitions",fontsize=6.6,color=CORAL,ha="left",va="top")
f.text(.095,.07,rf"no displacement below {STILL:g}\,m/s: heading change is undefined",
       fontsize=6.3,color=NEUTRAL_GRAY,ha="left",va="top")

# ── marginals: slim, same hue, percentile marks carrying the numbers ─────────
axt.hist(speed, bins=np.linspace(*XLIM, 90), color=tint(SLATE, 0.42), lw=0)
axt.set_ylim(0, None)
axt.axis("off")
for q, lbl in ((50, "P50"), (90, "P90")):
    v = float(np.percentile(speed, q))
    axt.axvline(v, **scaffold(lw=0.7, ls=":", alpha=0.8))
    # Four-point side clearance keeps digits away from the percentile rule.
    axt.annotate(rf"{lbl} {v:.2f}", xy=(v, axt.get_ylim()[1] * 0.98),
                 xytext=(-4 if q == 50 else 4, 0), textcoords="offset points",
                 fontsize=6.2, color=NEUTRAL_GRAY,
                 ha="right" if q == 50 else "left", va="top")
# parked over the LOW bars on the left, where it masks nothing
axt.text(0.17, axt.get_ylim()[1] * 0.78,
         rf"max {np.max(speed):.2f}\,m/s, no running in this corpus",
         fontsize=6.2, color=NEUTRAL_GRAY, ha="left", va="center")

# WALKING WINDOWS ONLY, so the histogram and its +-P90 marks share ONE
# population: heading change is undefined below still_speed_ms, and drawing all
# windows here while marking a walking-only percentile would mix two censuses.
axr.hist(head[walking], bins=np.linspace(*YLIM, 72), orientation="horizontal",
         color=tint(SLATE, 0.42), lw=0)
axr.set_xlim(0, None)
axr.axis("off")
# the +-P90 marks stay in the MARGINAL only: carrying them across the joint
# panel would need a white-backed label that deletes a swath of the density
for sgn in (+1, -1):
    axr.axhline(sgn * hw90, **scaffold(lw=0.7, ls=":", alpha=0.8))
f.text(.095,.025,rf"heading marginal: walking windows only; $\pm{hw90:.0f}^\circ$ holds 90\,\% of them",
       fontsize=6.2,color=NEUTRAL_GRAY,ha="left",va="top")

# ── density key in the otherwise empty corner cell ───────────────────────────
axc.axis("off")
cb = f.colorbar(hb, ax=axc, orientation="horizontal", fraction=0.42, pad=0.02,
                aspect=11)
cb.set_label("windows per cell", fontsize=6.2, labelpad=1.5)
cb.ax.tick_params(labelsize=6.2, length=1.8, pad=1.2)
cb.outline.set_visible(False)

save(f, "07_manifold")

write_prov(
    "07_manifold",
    script="book/figures/07_manifold.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "07_speed_distribution.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "dataset": "ULISS (Fu 2023), all 6 tracks / 2 subjects, truth clipped to "
                   "the inertial record (R4.16(i))",
        "version": "book/code/07_motion_baselines.py -> 07_speed_distribution.npz",
        "license": "Etalab Open License 2.0 (doi 10.57745/ZCBIIB)",
        "cached_array": "book/figures/data/07_speed_distribution.npz",
        "cache_key": "speed_ms, heading_change_deg, walking_mask, still_speed_ms, "
                     "window_s",
        "note": "Joint distribution ONLY. The CV per-window error overlay the "
                "original FIGREQ asked for is NOT drawn and NOT approximated: it "
                "lives on a different windowing (17,923 strided windows here vs "
                "1,775 non-overlapping in 07_baselines) and merging them would "
                "imply a correspondence that does not exist (R4.20(ii)). No "
                "CMU-synthesized panel is added, so no 'real motion, modeled "
                "sensor' disclosure is owed. Heading change is undefined below "
                "still_speed_ms and that strip is greyed and named. x is per-window "
                "SPEED (R4.15 net displacement), not speed change -- no speed-change "
                "array exists for this corpus, and the caption was corrected to "
                "match. Populations: the x marginal is over ALL windows, the y "
                "marginal and its +-P90 band over WALKING windows only, and the "
                "blob label is the JOINT share of both cuts, counted directly. " + str(z["span"]),
    },
    seed=None,
    params={
        "n_windows": int(speed.size),
        "window_s": WIN_S,
        "still_speed_ms": STILL,
        "speed_p50_p90_p99_max_ms": [float(z["speed_p50"]), float(z["speed_p90"]),
                                     float(z["speed_p99"]), float(z["speed_max"])],
        "walking_frac_x_axis_only": float(np.mean(walking)),
        "core_joint_frac_walking_and_within_p90_band": CORE_FRAC,
        "heading_band_deg": hw90,
        "abs_heading_change_walking_p50_p90_p99_deg": [
            float(z["abs_heading_change_walking_p50"]),
            float(z["abs_heading_change_walking_p90"]),
            float(z["abs_heading_change_walking_p99"])],
        "hexbin_gridsize": [46, 34],
        "density_norm": "log (counts per hex cell)",
    },
)
