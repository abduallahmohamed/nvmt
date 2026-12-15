"""Figure: magnetometer ellipsoid-fit calibration, before/after (fig:mag-ellipsoid).

Data: SYNTHETIC injected-truth demo (per Maestro dispatch: use synthetic
here since ULISS magnetometer units are NOT verified to be physical uT --
`agent-system/memory/_shared.md` ULISS-mag-units caveat -- so a clean
WMM-radius demo needs a source with a known, documented field strength).
Cached by coder-expert: `book/code/01_mag_calibration.py`,
`sim.mag_model.magnetometer_rotation`, hard/soft-iron injected per
`book/code/sim/configs/mag_calibration.yaml`, F_uT read LIVE from
`sim.wmm.seattle_field()` (never hardcoded), seed 20260705.

DESIGN (2026-07-07 redesign): two side-by-side 3D scatter cubes made the
distortion invisible at print size -- both raw and calibrated read as similar
round blobs even though the injected hard-iron offset is 19.7 uT (37% of
F=52.6) and the soft-iron warp is a 1.35 axis ratio. Same lesson as
fig:mag-hardsoft (whose 3D panel was dropped as illegible). So this figure now
shows the (m_x, m_y) PLANE of the 3-D field sphere as two matched 2-D panels,
where the two distortions are unmistakable:
  (a) RAW: an OFF-CENTER, ELONGATED ellipse (hard-iron pushes the cloud off the
      origin; soft-iron warps the circle into an ellipse), shown against the
      dashed origin-centered target circle |m|=F, with the hard-iron offset
      drawn as an arrow from the origin to the cloud center.
  (b) CALIBRATED: the same samples mapped by eq:mag-cal, now a CENTERED disk
      sitting on the target circle |m|=F.
The cloud OUTLINE ellipse in (a) is the exact bounding ellipse of the projected
raw points (center = per-axis midrange, semi-axes = per-axis half-range) -- a
visualization aid drawn from the ACTUAL cached points, not a separate numeric
claim (the real hard/soft-iron fit is in book/code/01_mag_calibration.py). No
recompute, no data change: identical cache, identical injected truth.

Run:  python3 figures/01_mag_ellipsoid.py
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Circle
from matplotlib.ticker import MaxNLocator
from plotstyle import save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

NPZ = DATA / "01_mag_ellipsoid.npz"


def compute():
    z = np.load(NPZ, allow_pickle=True)
    raw = z["mag_raw"]
    # Exact bounding ellipse of the projected raw cloud in each plane, from the
    # ACTUAL points: center = midrange, semi-axis = half-range per axis (the
    # soft-iron off-diagonals are ~0.05, so the ellipse is near axis-aligned and
    # this traces the cloud rim). Visualization aid only.
    lo, hi = raw.min(0), raw.max(0)
    center = 0.5 * (hi + lo)
    semi = 0.5 * (hi - lo)
    return {
        "mag_raw": raw, "mag_corrected": z["mag_corrected"],
        "hard_iron_true": z["hard_iron_true"], "hard_iron_hat": z["hard_iron_hat"],
        "F_uT": float(z["F_uT"]),
        "cloud_center": center, "cloud_semi": semi,
        "hard_iron_err_uT": float(np.linalg.norm(z["hard_iron_hat"] - z["hard_iron_true"])),
        # R4.18 span. Bare `str` on purpose (require_span isinstance check).
        "span": (
            "DERIVED from `01_mag_ellipsoid.npz`, carrying its raw and "
            "corrected magnetometer clouds WHOLE -- all %d samples, no clip and "
            "no subsampling -- plus the hard-iron truth and estimate. The "
            "`cloud_center`/`cloud_semi` pair added here is NOT a fit: it is the "
            "exact midrange and half-range of the ACTUAL projected points, a "
            "drawing aid for the rim of the cloud, and must not be read as an "
            "estimated ellipsoid. Field strength F = %.5f uT is the parent's. "
            "Parent span: %s"
            % (int(raw.shape[0]), float(z["F_uT"]), (str(z["span"]) if "span" in z.files else "parent records no span"))),
    }


d = cache("01_mag_ellipsoid_fig2d", compute)

F = d["F_uT"]
raw, cor = d["mag_raw"], d["mag_corrected"]
cx, cy = d["cloud_center"][0], d["cloud_center"][1]
ax_, ay_ = d["cloud_semi"][0], d["cloud_semi"][1]

# symmetric square limits covering the raw cloud rim with a little margin
LIM = float(np.ceil((max(abs(cx) + ax_, abs(cy) + ay_) + 6) / 10.0) * 10.0)

f, (axL, axR) = plt.subplots(1, 2, figsize=(6.456, 3.650))

RAWc = WARM_PALETTE[0]      # slate
CALc = WARM_PALETTE[2]      # teal
OFFc = WARM_PALETTE[1]      # coral (hard-iron arrow)


def frame(ax, title_lines, title_col):
    ax.set_aspect("equal")
    ax.set_xlim(-LIM, LIM); ax.set_ylim(-LIM, LIM)
    ax.axhline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.5, zorder=1)
    ax.axvline(0, color=NEUTRAL_GRAY, lw=0.5, alpha=0.5, zorder=1)
    ax.set_xlabel(r"$m_x$ ($\mu$T)")
    ax.set_ylabel(r"$m_y$ ($\mu$T)")
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.tick_params(labelsize=7)
    ax.text(0.035, 0.97, title_lines, transform=ax.transAxes, va="top", ha="left",
            fontsize=7.6, color=title_col, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.82))


# ---------------------------------------------------------------- (a) raw
axL.add_patch(Circle((0, 0), F, fill=False, ls=(0, (5, 4)), lw=1.0,
                     ec=NEUTRAL_GRAY, alpha=0.8, zorder=2))
axL.scatter(raw[:, 0], raw[:, 1], s=2.5, alpha=0.22, color=RAWc, zorder=3, lw=0)
axL.add_patch(Ellipse((cx, cy), 2 * ax_, 2 * ay_, fill=False, lw=1.7,
                      ec=RAWc, zorder=5))
# hard-iron offset arrow: origin -> cloud center
axL.annotate("", xy=(cx, cy), xytext=(0, 0),
             arrowprops=dict(arrowstyle="-|>", color=OFFc, lw=1.8,
                             shrinkA=0, shrinkB=0), zorder=6)
axL.plot(cx, cy, "o", ms=3.2, color=OFFc, zorder=7)
# label parked in the clear lower-left corner (outside the cloud), leader to arrow
axL.annotate("hard-iron\noffset", xy=(cx * 0.5, cy * 0.5),
             xytext=(-0.82 * LIM, -0.74 * LIM), fontsize=7.2, color=OFFc,
             ha="left", va="center",
             arrowprops=dict(arrowstyle="-", color=OFFc, lw=0.7))
# soft-iron warp callout on the ellipse rim (long axis, +x side)
axL.annotate("soft-iron warp\n(circle $\\to$ ellipse)", xy=(cx + ax_ * 0.8, cy + ay_ * 0.6),
             xytext=(0.20 * LIM, 0.83 * LIM), fontsize=7.2, color=RAWc,
             ha="left", va="center",
             arrowprops=dict(arrowstyle="-", color=RAWc, lw=0.7))
frame(axL, "(a) raw", RAWc)

# ---------------------------------------------------------------- (b) calibrated
axR.add_patch(Circle((0, 0), F, fill=False, ls=(0, (5, 4)), lw=1.0,
                     ec=NEUTRAL_GRAY, alpha=0.8, zorder=2,
                     label=r"target $|\mathbf{m}|=F$"))
axR.scatter(cor[:, 0], cor[:, 1], s=2.5, alpha=0.26, color=CALc, zorder=3, lw=0)
# origin marker with a white halo so it reads through the dense centered cloud
axR.plot(0, 0, "+", ms=9, mew=2.6, color="white", zorder=6)
axR.plot(0, 0, "+", ms=8, mew=1.3, color=NEUTRAL_GRAY, zorder=7)
# label in the clear lower-left corner, short leader to the disc rim
axR.annotate(f"centered on\n$|\\mathbf{{m}}|=F={F:.0f}\\,\\mu$T",
             xy=(-0.62 * F, -0.62 * F),
             xytext=(-0.94 * LIM, -0.74 * LIM), fontsize=7.2, color=CALc,
             ha="left", va="center",
             arrowprops=dict(arrowstyle="-", color=CALc, lw=0.7))
frame(axR, "(b) calibrated", CALc)

# one shared key for the dashed target circle, top-center between panels
f.legend(handles=[plt.Line2D([0], [0], ls=(0, (5, 4)), lw=1.0, color=NEUTRAL_GRAY,
                             label=r"dashed: target circle $|\mathbf{m}|=F$ (origin-centered)")],
         loc="lower center", bbox_to_anchor=(0.5, -0.02), frameon=False, fontsize=7)
f.text(0.5, 0.995, r"$(m_x,m_y)$ plane of the 3-D field sphere",
       ha="center", va="top", fontsize=6.8, color=NEUTRAL_GRAY)

f.tight_layout(rect=(0, 0.05, 1, 0.97))
save(f, "01_mag_ellipsoid")

write_prov(
    "01_mag_ellipsoid",
    script="book/figures/01_mag_ellipsoid.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.mag_model.magnetometer_rotation via book/code/01_mag_calibration.py",
        "config": "book/code/sim/configs/mag_calibration.yaml",
        "cached_array": "book/figures/data/01_mag_ellipsoid.npz",
        "note": "F_uT read live from sim.wmm.seattle_field() at run time, never "
                "hardcoded. 2-D (m_x,m_y)-plane projection of the 3-D field sphere; "
                "raw cloud outline ellipse = exact bounding ellipse of the projected "
                "cached points (center=midrange, semi-axes=half-range per axis). "
                "Injected distortion UNCHANGED from prior version: hard-iron 19.7 uT "
                "(~37% of F), soft-iron axis ratio ~1.35 -- only the visualization "
                "changed (3D cubes -> 2D projection) to make both distortions legible.",
    },
    seed=20260705,
    params={"F_uT": F, "hard_iron_err_uT": d["hard_iron_err_uT"],
            "hard_iron_offset_uT": float(np.linalg.norm(d["hard_iron_true"])),
            "cloud_center_xy_uT": [float(cx), float(cy)],
            "cloud_semi_xy_uT": [float(ax_), float(ay_)]},
)
