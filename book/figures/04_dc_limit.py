"""fig:sc-dc-limit — why a disturbance at DC is inseparable (sec:sc-dc-limit).

DATA-FREE conceptual schematic (no cache): a frequency axis (DC at left) for both
inertial sensors, showing that near DC the signal the estimator needs and the
disturbance occupy the SAME band, so no linear filter can separate them;
separability returns only away from DC.

  (a) ACCELEROMETER: the gravity / tilt reference lives at and just above DC
      (shaded band). A sustained acceleration lands in the same band
      (inseparable). A brief transient sits at higher frequency, outside the band
      (separable by a low-pass). High-passing to kill the disturbance would remove
      the reference too.
  (b) GYROSCOPE: the same trap at DC as well. The bias band near DC is shared by
      slow drift AND a genuine slow rotation AND the bias being tracked; faster
      rotations stay usable. High-passing erases real slow rotation too.

Warm palette: teal = signal/reference, coral = disturbance, gray = axis/cutoff.
Conceptual only — the caption says "schematic". imu-mems (Ivy) signs off the
physics after render. Run: python3 figures/04_dc_limit.py
"""
import numpy as np
from plotstyle import (save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, leader, tint)
import matplotlib.pyplot as plt

NAME = "04_dc_limit"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

x = np.linspace(0, 10, 600)
CUT = 2.6                                   # low-pass cutoff (band edge)
# opaque annotation box that fully masks any curve beneath (Vista FIX, 2026-07-25)
OWBOX = dict(facecolor="white", alpha=1.0, edgecolor="none", boxstyle="round,pad=0.25")


def lump(center, width, height):
    return height * np.exp(-((x - center) / width) ** 2)


def clip0(y, eps=1e-3):
    """NaN-out near-zero tails so matplotlib BREAKS the line instead of drawing
    a flat stroke across the empty rest of the axis (Vista FIX, 2026-09-22:
    a coral/teal hairline was running along y=0 from x=3 to 10)."""
    y = np.asarray(y, float).copy()
    y[y < eps] = np.nan
    return y


f, (axA, axB) = plt.subplots(2, 1, figsize=(6.6, 5.1), sharex=True,
                             gridspec_kw=dict(hspace=0.78))


def frame(ax, band_label):
    # shaded near-DC band (NEUTRAL, Vista FIX 2026-09-22: was teal -- the band is
    # shared ground where signal AND disturbance both live, not the signal colour)
    # + cutoff edge
    ax.axvspan(0, CUT, color=tint(NEUTRAL_GRAY, 0.86), zorder=0)
    ax.axvline(CUT, color=NEUTRAL_GRAY, lw=0.9, ls="--", zorder=2)
    ax.set_ylim(0, 1.40)
    ax.set_xlim(-0.1, 10)
    ax.set_yticks([])
    ax.set_xticks([])   # schematic frequency axis: no numbers, so no implied Hz
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.text(CUT + 0.15, 1.12, "band\nedge", color=NEUTRAL_GRAY, fontsize=6.6,
            ha="left", va="top")
    ax.text(CUT * 0.5, 1.36, band_label, color=INK, fontsize=7.4,
            ha="center", va="top", fontweight="bold")


shade_teal = tuple(0.55 * np.array(plt.matplotlib.colors.to_rgb(TEAL)))

# ===== (a) accelerometer =====
frame(axA, "gravity / tilt band")
ref = lump(0.35, 1.05, 1.0)               # gravity/tilt reference (teal, signal)
sust = lump(0.75, 1.25, 0.78)             # sustained accel disturbance (coral)
tran = lump(6.6, 1.5, 0.62)               # brief transient (coral, separable)
axA.fill_between(x, clip0(ref), color=tint(TEAL, 0.45), zorder=3, lw=0)
axA.plot(x, clip0(ref), color=TEAL, lw=2.0, zorder=5)
axA.plot(x, clip0(sust), color=CORAL, lw=1.8, zorder=6)
axA.plot(x, clip0(tran), color=CORAL, lw=1.8, zorder=5)
axA.fill_between(x, clip0(tran), color=tint(CORAL, 0.6), zorder=2, lw=0)
axA.set_ylabel("(a) accelerometer", fontsize=8.5, color=INK)

# label ABOVE the lump, short drop-down leader: beside the lump it sat in the
# corridor every other leader to the DC band must cross (Vista 2026-08-26).
axA.annotate("gravity / tilt reference", xy=(0.45, 0.84), xytext=(0.15, 1.04),
             color=shade_teal, fontsize=7.0, ha="left", va="bottom",
             arrowprops=leader(shade_teal, rad=0.15))
axA.annotate("sustained acceleration:\nsame band $\\Rightarrow$ inseparable",
             xy=(1.3, sust[np.argmin(np.abs(x - 1.3))]), xytext=(3.3, 0.80),
             color=CORAL, fontsize=7.0, ha="left", va="center",
             arrowprops=leader(CORAL, rad=-0.25))
axA.annotate("brief transient:\noutside the band $\\Rightarrow$ separable\n(a low-pass rejects it)",
             xy=(6.6, 0.62), xytext=(4.9, 1.30), color=CORAL, fontsize=7.0,
             ha="left", va="top", arrowprops=leader(CORAL, rad=0.2))
axA.annotate("high-pass here\nremoves the reference too", xy=(0.5, 0.0),
             xytext=(0.02, -0.33), textcoords="axes fraction", color=INK, fontsize=6.8, ha="left", va="bottom",
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6), zorder=12)

# ===== (b) gyroscope =====
frame(axB, "bias band")
bias = lump(0.35, 1.0, 0.92)              # bias + bias-instability (coral, disturbance)
drift = lump(0.7, 1.1, 0.72)             # slow drift disturbance (coral)
slowrot = lump(1.5, 0.85, 0.6)           # slow TRUE rotation (teal signal, trapped)
fastrot = lump(6.6, 1.5, 0.72)           # fast rotation (teal, usable)
axB.fill_between(x, clip0(bias), color=tint(CORAL, 0.45), zorder=3, lw=0)
axB.plot(x, clip0(bias), color=CORAL, lw=2.0, zorder=5)
axB.plot(x, clip0(drift), color=CORAL, lw=1.8, zorder=6)
axB.plot(x, clip0(slowrot), color=TEAL, lw=1.8, ls=(0, (4, 2)), zorder=6)
axB.plot(x, clip0(fastrot), color=TEAL, lw=2.0, zorder=5)
axB.fill_between(x, clip0(fastrot), color=tint(TEAL, 0.6), zorder=2, lw=0)
axB.set_ylabel("(b) gyroscope", fontsize=8.5, color=INK)
axB.set_xlabel("frequency $\\longrightarrow$ (DC at left)")

# two coral curves, two labels, one arrow each (Vista FIX 2026-09-22: one arrow
# for two curves only ever hit the drift curve, leaving the filled bias lump
# unlabelled).
axB.annotate("bias", xy=(0.45, bias[np.argmin(np.abs(x - 0.45))]),
             xytext=(0.15, 1.04), color=CORAL, fontsize=7.0, ha="left",
             va="bottom", arrowprops=leader(CORAL, rad=0.15))
axB.annotate("slow drift\n(looks like bias)", xy=(0.9, drift[np.argmin(np.abs(x - 0.9))]),
             xytext=(3.0, 0.66), color=CORAL, fontsize=7.0, ha="left", va="center",
             arrowprops=leader(CORAL, rad=0.22))
axB.annotate("slow true rotation:\nalso trapped", xy=(1.6, 0.50),
             xytext=(3.1, 0.30), color=shade_teal, fontsize=7.0, ha="left",
             va="center", arrowprops=leader(shade_teal, rad=-0.22))
axB.annotate("fast rotation:\nusable", xy=(6.6, 0.72), xytext=(5.2, 1.30),
             color=shade_teal, fontsize=7.0, ha="left", va="top",
             arrowprops=leader(shade_teal, rad=0.2))
axB.annotate("high-pass erases\nreal slow rotation too", xy=(1.3, 0.0),
             xytext=(0.02, -0.33), textcoords="axes fraction", color=INK, fontsize=6.8, ha="left", va="bottom",
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6), zorder=12)

# (No bottom takeaway banner — it duplicated the caption; the caption carries the
#  "co-band at DC" takeaway. Vista beauty-gate FIX, 2026-07-25.)

save(f, NAME)

from provenance import write_prov
write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "DATA-FREE conceptual schematic (illustration/matplotlib, no cache, "
                "no measured data). Frequency axis (DC at left) for both inertial "
                "sensors. (a) accelerometer: gravity/tilt reference band at DC (teal) "
                "shared by a sustained acceleration (coral, inseparable); a brief "
                "transient (coral) outside the band is separable by a low-pass. (b) "
                "gyroscope: bias band at DC (coral, disturbance) shared by slow drift (coral) AND a "
                "slow true rotation (teal dashed, trapped); fast rotation (teal) "
                "outside is usable. Band edge marked; annotations note that "
                "high-passing removes the reference/real slow rotation too. Shared "
                "takeaway: at DC signal and disturbance share a band -> no linear "
                "filter separates them. Warm palette (teal signal, coral disturbance, "
                "gray axis/cutoff). Concept/physics figure -> imu-mems (Ivy) sign-off.",
    },
    seed=None,
    params={"cutoff_freq_arb": CUT, "note": "schematic, arbitrary frequency units",
            "style_source": "book/figures/plotstyle.py"},
)
