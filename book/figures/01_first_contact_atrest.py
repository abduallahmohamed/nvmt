"""Figure: first contact with a real IMU log -- the at-rest accelerometer
means (fig:first-contact-atrest), the sec:imu-case-study opener.

Data: REAL, not synthetic. TUM VI `imu-static` (Schubert et al. 2018,
CC BY 4.0), the same purpose-built stationary log the noise budget uses.
Numbers are per-axis at-rest means read from the log by coder-expert
(`book/code/01_first_contact_atrest.py` -> `01_first_contact_atrest.npz`,
via `sim.loaders.tumvi`). This script only REPLOTS the committed cache; no
recompute, no physics, no fabricated value. The raw 4.8 GB .npy is absent
this env, so the cached segment is the committed decimated-raw PREVIEW
(~10 s sample spacing); the per-axis MEANS are exact regardless (median
=~ mean over 20585 genuine raw samples), and the means are the whole
message, so this figure LEADS with them and draws no time trace (a
10 s-spaced preview trace would add noise without carrying the finding --
the caption keeps the preview provenance honest).

The single takeaway: the first thing a real log tells you is its sign
convention. The up-pointing axis (z) reads +10.47 m/s^2 = +g -- the
OPPOSITE sign from the book's FRD convention, where a level device reads
-g on its Down axis (eq:accel-atrest). Two more findings fall out of the
same three numbers, annotated in place: the vector magnitude 10.57 m/s^2
runs +7.8% above g (scale uncalibrated), and the nonzero horizontals imply
the device sat ~8 deg off level.

Design: a horizontal lollipop panel. Rows z / y / x are the signed
per-axis means (triad colors slate/teal/amber, the book-wide x/y/z
convention); a separated bottom row is the derived vector magnitude
||mean|| (diamond marker, ink -- a distinct shape because it is a
magnitude, not a signed component). Vertical reference lines at 0, +g,
and -g anchor the sign argument: z lands ON +g while the -g line (where
FRD would put the Down axis at rest) sits empty at the far left, so the
"this is not FRD" point is spatial, not just captioned. Coral is reserved
for the three finding callouts (attention), not for data.

Run:  python3 figures/01_first_contact_atrest.py
"""
import numpy as np
from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK
from provenance import write_prov

NPZ = DATA / "01_first_contact_atrest.npz"

z = np.load(NPZ, allow_pickle=True)
mean = z["mean_accel_ms2"].astype(float)          # [x, y, z] m/s^2
mx, my, mz = mean
norm = float(z["gravity_magnitude_ms2"])          # ||mean||
g_ref = float(z["g_ref_ms2"])                      # 9.80665
err_pct = float(z["gravity_magnitude_error_pct"])  # +7.76
tilt_deg = float(z["tilt_from_up_axis_deg"])       # 7.98
plus_axis = str(z["plus_g_axis_label"])            # "z"
seg_source = str(z["segment_source"])

# triad colors (book-wide x/y/z convention)
C_X, C_Y, C_Z = WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]  # slate/teal/amber
CORAL = WARM_PALETTE[1]   # attention -- findings only, never data
REFGRAY = NEUTRAL_GRAY

# ── row layout ───────────────────────────────────────────────────────────────
Y_Z, Y_Y, Y_X = 3.4, 2.6, 1.8     # signed per-axis means (z hero on top)
Y_NORM = 0.6                        # derived magnitude, separated below

f, ax = fig(figsize=(5.5, 3.900))

# reference lines: 0, +g, -g. Line labels sit ON each line in an empty band,
# with a white bbox so the dash never strikes through the glyph.
ax.axvline(0.0, color=REFGRAY, lw=0.8, zorder=1)
_bbox = dict(boxstyle="round,pad=0.12", fc="white", ec="none")
for xg, tag, ylab in ((g_ref, r"$+g$", 2.1), (-g_ref, r"$-g$", 1.55)):
    ax.axvline(xg, color=REFGRAY, lw=0.9, ls=(0, (5, 3)), zorder=1)
    ax.text(xg, ylab, tag, color=REFGRAY, fontsize=9, ha="center", va="center",
            bbox=_bbox, zorder=4)

# faint band marking the scale excess (+g line out to ||mean||)
ax.axvspan(g_ref, norm, color=CORAL, alpha=0.10, zorder=0)


def lolli(y, val, color, big=False):
    ax.plot([0, val], [y, y], color=color, lw=2.4 if big else 2.0,
            solid_capstyle="round", zorder=2)
    ax.plot([val], [y], marker="o", ms=9 if big else 7.5, color=color,
            markeredgecolor="white", markeredgewidth=0.8, zorder=3)


lolli(Y_Z, mz, C_Z, big=True)     # z hero
lolli(Y_Y, my, C_Y)
lolli(Y_X, mx, C_X)

# derived magnitude: distinct diamond, ink
ax.plot([0, norm], [Y_NORM, Y_NORM], color=INK, lw=1.6, zorder=2)
ax.plot([norm], [Y_NORM], marker="D", ms=7.5, color=INK,
        markeredgecolor="white", markeredgewidth=0.8, zorder=3)

# value labels at the markers
ax.text(mz + 0.35, Y_Z, r"$+10.47$", color=C_Z, fontsize=8.5, va="center", ha="left")
ax.text(my - 0.35, Y_Y, r"$-0.39$", color=C_Y, fontsize=8.5, va="center", ha="right")
ax.text(mx - 0.35, Y_X, r"$-1.42$", color=C_X, fontsize=8.5, va="center", ha="right")
ax.text(norm + 0.35, Y_NORM, r"$10.57$", color=INK, fontsize=8.5, va="center", ha="left")

# ── annotation 1: the sign discovery (z reads +g on the up-axis) ─────────────
ax.annotate(
    "z reads $+10.47 = +g$ on the up-axis:\n"
    "this log is \\textbf{not} FRD (FRD reads $-g$ on Down)",
    xy=(mz, Y_Z), xycoords="data",
    xytext=(0.6, 4.02), textcoords="data",
    color=CORAL, fontsize=8, ha="left", va="bottom",
    arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.9,
                    connectionstyle="arc3,rad=-0.15", shrinkA=2, shrinkB=6))

# ── annotation 2: nonzero horizontals -> tilt ────────────────────────────────
ax.annotate(
    "horizontals $\\neq 0$\n$\\Rightarrow$ tilted $\\approx 8^\\circ$ off level",
    xy=(mx, Y_X), xycoords="data",
    xytext=(-7.4, 1.15), textcoords="data",
    color=CORAL, fontsize=8, ha="center", va="center",
    arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.8,
                    connectionstyle="arc3,rad=0.2", shrinkA=2, shrinkB=6))
ax.annotate("", xy=(my, Y_Y), xycoords="data", xytext=(-5.4, 1.28),
            textcoords="data",
            arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.8,
                            connectionstyle="arc3,rad=-0.25", shrinkA=2, shrinkB=6))

# ── annotation 3: magnitude +7.8% above g -> uncalibrated scale ──────────────
# caliper between +g and ||mean|| just above the magnitude row, with a single
# callout above it (so the finding reads as one unit, not split across the plot)
yb = Y_NORM + 0.30
ax.annotate("", xy=(g_ref, yb), xytext=(norm, yb),
            arrowprops=dict(arrowstyle="<->", color=CORAL, lw=0.9))
ax.text(12.7, 1.28,
        r"$\lVert\bar{f}\rVert$ runs $+7.8\%$ above $g$:" "\n"
        "scale uncalibrated ($\\approx 8\\%$ hot)",
        color=CORAL, fontsize=8, ha="right", va="center")
ax.annotate("", xy=((g_ref + norm) / 2.0, yb + 0.02), xytext=(10.6, 1.16),
            arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.8,
                            connectionstyle="arc3,rad=0.2"))

# ── explainer: what the -g reference means here (empty mid-left clear zone) ───
ax.text(-6.0, 3.05,
        "FRD convention:\na level device reads\n$-g$ on its Down axis",
        color=REFGRAY, fontsize=7.5, ha="center", va="center")

# ── axes cosmetics ───────────────────────────────────────────────────────────
ax.set_yticks([Y_NORM, Y_X, Y_Y, Y_Z])
ax.set_yticklabels([r"$\lVert\bar{f}\rVert$", r"$x$", r"$y$", r"$z$"],
                   fontsize=11)
ax.set_ylim(-0.55, 4.7)
ax.set_xlim(-11.6, 12.9)
ax.set_xlabel(r"at-rest accelerometer mean (m/s$^2$)")

ax.grid(False)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
# kill orphan ticks on the hidden spines (scienceplots enables all-side minors)
ax.tick_params(which="both", left=False, top=False, right=False)
ax.tick_params(axis="y", length=0)

# honesty tag: the means are taken over the whole static log (no trace is
# drawn -- the decimated preview would add noise without carrying the finding)
ax.text(0.995, 0.01,
        "real TUM VI \\texttt{imu-static}: means over the full %.0f h static log"
        % (float(z["mean_window_s"]) / 3600.0),
        transform=ax.transAxes, fontsize=6.5, color=REFGRAY,
        ha="right", va="bottom",
        bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"))

f.tight_layout()
save(f, "01_first_contact_atrest")

write_prov(
    "01_first_contact_atrest",
    script="book/figures/01_first_contact_atrest.py",
    data_source={
        "kind": "real",
        "dataset": "TUM VI imu-static (Schubert et al. 2018)",
        "version": "TUM VI benchmark, imu-static sequence",
        "license": "CC BY 4.0",
        "cite_key": str(z["cite_key"]),
        "cached_array": "book/figures/data/01_first_contact_atrest.npz",
        "generator": "book/code/01_first_contact_atrest.py "
                     "(sim.loaders.tumvi; per-axis at-rest means from the real log)",
        "note": str(z["provenance"]) + " -- segment_source: " + seg_source
                + ". Figure leads with the exact per-axis means; no time trace "
                  "drawn (the only available segment is the decimated-raw preview, "
                  "~10 s spacing; the means are exact and are the message).",
    },
    seed=None,  # real data, no RNG
    params={
        "mean_x_ms2": round(mx, 4), "mean_y_ms2": round(my, 4),
        "mean_z_ms2": round(mz, 4),
        "norm_ms2": round(norm, 4), "g_ref_ms2": g_ref,
        "gravity_magnitude_error_pct": round(err_pct, 3),
        "tilt_from_up_axis_deg": round(tilt_deg, 3),
        "plus_g_axis": plus_axis,
    },
)
