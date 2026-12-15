"""fig:pa-aging -- aging read off the calibrator, not off the Allan curve
(sec:pa-aging).

VISUALIZE-ONLY. Reads `book/figures/data/11_aging_lifetime.npz` and
`book/figures/data/11_aging_noise_floor.npz` (Sable/Cody, `book/code/ch11/
11_aging.py`, seeds 20260822 / 20260824). REAL CARRIER + DISCLOSED-SYNTHETIC
INJECTION: the carrier is TUM VI `imu-static` (Schubert et al. 2018, CC-BY-4.0),
a real stationary MEMS log whose noise is measured; the lifetime bias walk is
injected, bounded by the BMI270's published over-lifetime offsets. No number
here is a measurement of real aging, and the in-figure tag plus the caption both
say so.

WHAT IT ARGUES (one thing): the statistic Ch. 1 taught cannot see service-life
aging at all, the monitor Ch. 2 already ships sees it exactly, and a rising
noise floor is a separate and much rarer alarm.

THE HONESTY PROBLEM THIS FIGURE HAS TO SOLVE, and it is the whole design
constraint. Two of the three comparisons in the cache are IDENTITIES, not
measurements:
  * aged-vs-clean Allan curves agree to 9.0e-10 relative because an overlapping
    Allan deviation differences a constant away exactly;
  * the stillness-gated estimate recovers the injected bias to 6.3e-10 mg
    because adding a constant to a still-window mean moves the mean by that
    constant, and the carrier is stationary.
Ivy routed both to the cache owner for a `how_to_read` entry saying so, and it
LANDED WHILE THIS FIGURE WAS BEING DRAWN (the flag is discharged, not open). Its
wording ratifies the design independently, which is the useful part: it says the
injection number's "only quotable form pairs it with `allan_segment_rel_spread_*`
... the contrast is the result; this number alone is the definition of the
estimator", and of the recovery error, "do not print it as an accuracy claim for
the calibrator". Panel (a) prints the pair, never the injection number alone;
panel (b) says in words that the read-back is arithmetic and not skill. Drawing
either as "no detectable effect" or as "the estimator is accurate" would launder
arithmetic into evidence. So every panel that shows an identity SAYS it is an
identity on the page, and the two panels that carry real measured content --
the epoch-to-epoch spread in (a) and the whole of (c) -- are the ones given
annotation weight, which is exactly the cache's own "WHAT IS ACTUALLY MEASURED
HERE" list.

CAPTION-VS-DATA FLAG RAISED TO IVY (drawn honestly, not drawn around). The
provisional caption says "the four epochs' Allan curves coincide, and they must,
since differencing removes a constant offset exactly". Two different claims are
fused there and only one is true. AGED-VS-CLEAN coincide, exactly, by that
argument. The FOUR EPOCHS do NOT coincide: they are four different hours of the
same stationary log and the cache measures them 5.1 % apart at the median tau
and 121 % apart at tau = 900 s. The band in panel (a) is that disagreement, and
it is the panel's only measured content, so the figure cannot claim the epochs
lie on top of each other. Proposed caption wording is in the report.

LAYOUT PLAN (two instruments, one per column -- that is the composition, and it
is the section's own argument):
  LEFT COLUMN = the Allan instrument.
    (a) log-log Allan deviation, deg/h. Four clean epoch curves under a
        min-max band; the four injected curves dotted on top of them. Clear
        space is BOTTOM-LEFT (the curve descends from 201 deg/h at tau = 5 ms to
        a ~8 deg/h floor) and TOP-RIGHT above the floor, so the identity note
        takes the bottom-left and the band note takes the top-right with a
        leader down onto the band's widest point.
    (c) the rare flag: a horizontal lollipop of the relative change in the
        white-noise term under four treatments. Row labels on the left, value
        labels at the dots, a zero rule. This is the one panel that is a
        computed contrast rather than an identity.
  RIGHT COLUMN = the calibrator instrument, ONE panel (b) in two stacked axes
    sharing an epoch x-axis, because a milligravity and a degree-per-second
    cannot share a y-axis and this book does not draw dual axes. Four points per
    axis and NO connecting line: the epoch schedule is a modelling choice and a
    fitted trend would assert physics the cache does not have.
  Z-ORDER: band (1) < clean curves (3) < injected curves (5) < annotations (8).

CORRECTNESS CONSTRAINTS FROM THE SPEC, and how each is discharged:
  1. Disclosed-synthetic on a real carrier -- in-figure tag + caption.
  2. Bias and scale are the aging quantities; the noise-floor panel is labelled
     a rare hermeticity FLAG, never the normal aging mode.
  3. NO COHORTS, no fleet, no per-cohort n. One device, four one-hour epochs,
     and the x-axis says "epoch" and names them.
  4. No fitted degradation trend: four points, no connector.
  5. The accelerometer carrier is uncalibrated raw output, so panel (b) plots
     DIFFERENCES only and the axis says "change in estimated bias".

DOMAIN SIGN-OFF OWED: Ivy -- that the two identity notes are worded the way they
wants them, that the noise-floor panel reads as a flag and not as an aging mode,
and the caption flag above.

Run:  python3 figures/11_aging.py
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpecFromSubplotSpec

from plotstyle import (DATA, save, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX,
                       leader, tint)
from provenance import write_prov
from sim import units

NAME = "11_aging"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

zL = np.load(DATA / "11_aging_lifetime.npz", allow_pickle=True)
zN = np.load(DATA / "11_aging_noise_floor.npz", allow_pickle=True)

# ── CACHE-FLAG ASSERTS (the spec names all three). A regenerated cache that
# flips any of these breaks the SCRIPT rather than quietly reversing the
# argument on the page.
REL_AGING = float(zN["arw_rel_change_under_aging"])
REL_NOISE_X2 = float(zN["arw_rel_change_under_noise_x2"])
INJ_CHANGE_MAX = float(zL["allan_injection_rel_change_max"])
SPREAD_P50 = float(zL["allan_segment_rel_spread_p50"])
SPREAD_MAX = float(zL["allan_segment_rel_spread_max"])
assert REL_AGING < 1e-6, \
    "a lifetime bias now MOVES the white-noise term; panel (c)'s contrast is gone"
assert REL_NOISE_X2 > 0.5, \
    "a doubled noise floor no longer moves the white-noise term; (c) no longer earns the flag claim"
assert INJ_CHANGE_MAX < 0.1 * SPREAD_P50, \
    "the injection now moves the Allan curve comparably to the epoch spread; (a) no longer shows blindness"

# my own additions: the two identities, and the walk staying inside the bound
INJ_A = np.asarray(zL["injected_accel_bias_mg"])        # (4 epochs, 3 axes)
EST_A = np.asarray(zL["estimated_accel_bias_mg"])
INJ_G = np.asarray(zL["injected_gyro_bias_dps"])
EST_G = np.asarray(zL["estimated_gyro_bias_dps"])
OFF_A_LIFE = float(zL["datasheet_off_a_life_mg"])       # +/-20 mg
OMEGA_OL = float(zL["datasheet_omega_ol_dps"])          # +/-0.5 deg/s
assert np.allclose(INJ_A, EST_A, atol=1e-6) and np.allclose(INJ_G, EST_G, atol=1e-9), \
    "estimate and injection no longer coincide; the identity note on panel (b) would be false"
assert np.abs(INJ_A).max() < OFF_A_LIFE and np.abs(INJ_G).max() < OMEGA_OL, \
    "the injected walk now leaves the published lifetime bound; (b)'s 'inside the bound' reading is gone"
assert np.allclose(INJ_A[0], 0.0) and np.allclose(INJ_G[0], 0.0), \
    "the factory epoch is no longer the zero reference; the 'change in estimated bias' axis label is wrong"

EPOCHS = [str(s) for s in np.asarray(zL["epochs"])]
EPOCH_TICK = {"factory": "factory", "production": "production",
              "year1": "year 1", "year2": "year 2"}
TAU = np.asarray(zL["tau_s"])
CLEAN = units.radps_to_dph(np.asarray(zL["sigma_gyro_clean_rad_s"]))   # (4, 56) deg/h
AGED = units.radps_to_dph(np.asarray(zL["sigma_gyro_aged_rad_s"]))
SEG_H = float(zL["segment_hours"])
ERR_A_MAX = float(zL["bias_recovery_err_accel_mg_max"])
ERR_G_MAX = float(zL["bias_recovery_err_gyro_dps_max"])
INJ_A_MAX = float(zL["injected_accel_bias_mg_max_abs"])
INJ_G_MAX = float(zL["injected_gyro_bias_dps_max_abs"])

FACTORS = np.asarray(zN["noise_rise_factors"])
ARW_NOISY = np.asarray(zN["arw_noisy_rad_s"])
ARW_BASE = float(zN["arw_base_rad_s"])
GYRO_RMS = float(zN["gyro_rms_dps_carrier"])

# the tau at which the epoch band is widest -- READ from the data, never guessed
SPREAD = (CLEAN.max(0) - CLEAN.min(0)) / CLEAN.mean(0)
TAU_WIDEST = float(TAU[int(np.argmax(SPREAD))])

FS = 6.9        # base annotation size; nothing on this canvas goes below 6.4 pt
LBL = 7.3
TAG = 7.6

f = plt.figure(figsize=(5.35, 4.20))
outer = f.add_gridspec(1, 2, width_ratios=[1.06, 0.94], wspace=0.40,
                       left=0.092, right=0.988, bottom=0.125, top=0.958)
gsL = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[0],
                              height_ratios=[1.0, 0.68], hspace=0.62)
gsR = GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[1],
                              height_ratios=[1.0, 1.0], hspace=0.15)
axA = f.add_subplot(gsL[0])      # (a) the blind instrument
axC = f.add_subplot(gsL[1])      # (c) the rare flag
axB1 = f.add_subplot(gsR[0])     # (b) accelerometer
axB2 = f.add_subplot(gsR[1], sharex=axB1)   # (b) gyroscope


def hgrid(ax):
    """Horizontal-only hairline grid; scienceplots draws both axes by default."""
    ax.grid(False)
    ax.grid(axis="y", zorder=0)


# ══ (a) THE BLIND INSTRUMENT ════════════════════════════════════════════════
# EVERY annotation here is placed against a MEASURED clear zone, not by eye. The
# curve descends from 201 deg/h at tau = 5 ms to a ~8 deg/h floor, so in axes
# fractions the clear regions are the wedge BELOW-LEFT of the curve and the strip
# ABOVE the floor to the right of it. The y-floor is set to 1.6 rather than the
# data minimum precisely to open the lower wedge wide enough for a four-line note.
axA.fill_between(TAU, CLEAN.min(0), CLEAN.max(0), color=tint(SLATE, 0.78),
                 lw=0, zorder=1)
for i in range(CLEAN.shape[0]):
    axA.loglog(TAU, CLEAN[i], color=SLATE, lw=0.7, alpha=0.55, zorder=3)
    # the dash is OPEN (1 on, 3.2 off) so the slate curve underneath reads
    # between the dots: a closed dash simply erases the arm it is meant to
    # coincide with, and "they coincide" is the panel's whole claim.
    axA.loglog(TAU, AGED[i], color=CORAL, lw=1.15, ls=(0, (1.0, 3.2)),
               dash_capstyle="round", zorder=5)
axA.set_xlim(TAU[0] * 0.75, TAU[-1] * 1.45)
axA.set_ylim(1.2, 460)
axA.set_xlabel(r"averaging time $\tau$ (s)", fontsize=LBL)
axA.set_ylabel(r"Allan deviation $\sigma_A(\tau)$ ($^\circ$/h)", fontsize=LBL)
axA.tick_params(labelsize=6.4)
axA.grid(False)
axA.text(0.028, 0.945, "(a)", transform=axA.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top")

# DIRECT LABELS, no legend box: each note NAMES its own arm and carries that
# arm's content, so the key and the argument are the same object.
# MEASURED ON THE RENDER, not from figsize -- and the first estimate was wrong,
# which is the point of measuring. Panel (a) emits 115 pt tall, not the 144 pt
# the gridspec arithmetic suggested, so four lines at 6.7 pt is 0.30 of the
# panel and the note's top landed ON the plateau. The floor was dropped from
# 1.6 to 1.2 deg/h to open the wedge: the curve now sits at y-fraction 0.37
# where the note ends at 0.33.
axA.text(0.020, 0.025,
         "dotted: the same four epochs\n"
         "with the lifetime bias injected.\n"
         rf"it moves the curve by $<10^{{-9}}$:"
         "\narithmetic, not a null result",
         transform=axA.transAxes, fontsize=6.7, color=NEUTRAL_GRAY, va="bottom",
         ha="left", linespacing=1.30, zorder=8)

axA.annotate("band: four one-hour epochs\n"
             rf"of the same still log, {SPREAD_P50 * 100:.0f}\% apart"
             "\n" rf"(median) and {SPREAD_MAX * 100:.0f}\% at $\tau={TAU_WIDEST:.0f}$ s,"
             "\nwhere only four clusters fit."
             "\nreal aging must clear it",
             xy=(TAU_WIDEST, float(CLEAN.max(0)[np.argmin(np.abs(TAU - TAU_WIDEST))])),
             xytext=(0.335, 0.960), textcoords="axes fraction",
             fontsize=FS, color=NEUTRAL_GRAY, linespacing=1.30,
             ha="left", va="top", zorder=8,
             arrowprops=leader(NEUTRAL_GRAY, rad=0.24, shrinkB=0))

# ══ (c) THE RARE FLAG ═══════════════════════════════════════════════════════
# rows, worst at the top: three injected noise-floor rises, then the full
# lifetime bias. The untouched carrier IS the zero reference and is not a row.
rows, vals, cols = [], [], []
for k in range(len(FACTORS) - 1, 0, -1):
    rows.append(rf"floor $\times{FACTORS[k]:g}$")
    vals.append(float(ARW_NOISY[k]) / ARW_BASE - 1.0)
    cols.append(CORAL)
rows.append(rf"bias at $\pm{OMEGA_OL:g}^\circ$/s")
vals.append(REL_AGING)
# COLOUR IN (c) ENCODES THE RESPONSE, NOT THE TREATMENT -- coral where the
# instrument moves, gray where it does not. The first draft used slate for the
# bias row, which flatly CONTRADICTED panel (a), where coral is the injected
# lifetime bias and slate is the untouched log. Two panels of one figure cannot
# assign opposite colours to the same injection. Slate is now absent from (c)
# entirely, so no reading carries across wrongly.
cols.append(NEUTRAL_GRAY)
ys = np.arange(len(rows))[::-1]

# the ZERO RULE is this panel's only vertical, so the left SPINE goes: xlim
# starts at -0.05 and the spine sat 6.2 pt to the left of the rule, drawing
# the same reference twice (Vista's "double rule"). The row labels hang
# outside the axes, so nothing needs the spine to sit against.
axC.spines["left"].set_visible(False)
axC.axvline(0.0, color=NEUTRAL_GRAY, lw=0.8, alpha=0.55, zorder=2)
for y, v, c in zip(ys, vals, cols):
    axC.plot([0, max(v, 0)], [y, y], color=c, lw=1.7, alpha=0.5,
             solid_capstyle="butt", zorder=4)
    axC.plot([v], [y], marker="o", ms=4.4, color=c, zorder=6)
    axC.plot([0], [y], marker="|", ms=4.0, mew=0.9, color=c, alpha=0.6, zorder=5)
    big = v > 0.01
    axC.annotate(rf"$+{v * 100:.0f}\%$" if big else "nothing measurable",
                 (max(v, 0), y), xytext=(4.6, 0), textcoords="offset points",
                 fontsize=FS, color=c if big else NEUTRAL_GRAY,
                 va="center", ha="left", zorder=7)
# ROW LABELS AS Y TICKS, but SHORT ones. Two rounds of putting them inside the
# panel failed for the same reason each time: a label above its own stem eats
# the only strip the required FLAG phrase can sit in, and the phrase then
# collides with whichever row it lands beside. The bbox objection that drove
# them inside was real but mis-scoped -- it is the LENGTH that overhangs, not
# the position, and "floor x2" costs 36 pt against the 34 pt panel (a)'s own
# y-label already spends. Short ticks buy back the entire panel interior.
axC.set_yticks(ys)
axC.set_yticklabels(rows, fontsize=6.6)
axC.tick_params(axis="y", length=0, pad=2.0)
# headroom above the top row is deliberate: it is the only clear strip wide
# enough for the two-line FLAG label, which Ivy's spec requires on the page.
axC.set_ylim(-0.62, len(rows) + 1.58)
axC.set_xlim(-0.05, 1.42)
axC.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
axC.set_xticklabels([r"0\%", r"25\%", r"50\%", r"75\%", r"100\%"], fontsize=6.4)
axC.set_xlabel(r"change in the white-noise term $\sigma_A(1\,\mathrm{s})$",
               fontsize=LBL)
axC.grid(False)
# The tag stays TOP-LEFT like its siblings -- a panel tag that moves corner to
# corner across a figure is its own defect. The bottom-left is not empty either
# (the zero-length bar's value text lives there), so the fix was to re-break the
# flag phrase into three shorter lines that start at x-fraction 0.26, and to buy
# the third line's headroom from the y-limit rather than from the tag.
# x-fraction 0.055, not 0.020. x = 0 sits at fraction 0.034 on this axis, so at
# 0.020 the tag straddled its own zero rule -- and because the tag carries a
# white bbox at zorder 9 it was CUTTING the rule, leaving the stub above it
# reading as a stray tick (Vista logged both, and they are one defect). At 0.055
# the tag clears the rule by 3.8 pt and the rule is unbroken from floor to top.
axC.text(0.055, 0.975, "(c)", transform=axC.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top", bbox=WBOX, zorder=9)
# The FLAG phrase Ivy's spec requires on the page, in the headroom strip opened
# above the top row. Three earlier positions each collided with a row label or a
# value label; the fix was not a fourth position but MAKING a clear zone.
axC.text(0.985, 0.985,
         "a rising noise floor is a rare\nhermeticity flag, not the\nnormal aging mode",
         transform=axC.transAxes, fontsize=FS, color=NEUTRAL_GRAY,
         ha="right", va="top", linespacing=1.30)
axC.text(-0.001, -0.001,
         "", transform=axC.transAxes, fontsize=FS)

# ══ (b) THE MATCHED INSTRUMENT ══════════════════════════════════════════════
AXIS_COL = [SLATE, CORAL, TEAL]
AXIS_NAME = ["axis x", "axis y", "axis z"]
xs = np.arange(len(EPOCHS))
DODGE = np.array([-0.135, 0.0, 0.135])


def bias_panel(ax, inj, est, bound, ylab, bound_txt, txt_y, txt_va):
    ax.axhspan(-bound, bound, color=tint(AMBER, 0.92), lw=0, zorder=1)
    for s in (-bound, bound):
        ax.axhline(s, color=AMBER, lw=0.85, ls=(0, (4.0, 2.4)), alpha=0.9,
                   zorder=2)
    ax.axhline(0.0, color=NEUTRAL_GRAY, lw=0.7, alpha=0.42, zorder=2)
    for j in range(3):
        # open ring = what was injected, filled dot = what the estimate read
        # back. The two coincide to 6e-10, so one marker must sit INSIDE the
        # other; two separate series would just overplot and say nothing.
        # DODGE, disclosed: on the gyroscope the x and y axes walk within
        # 0.008 deg/s of each other and their rings overplot into a blot that
        # reads as a drawing error. A categorical dodge moves nothing but the
        # marker's x, and the epoch is a category, not a measured abscissa.
        xd = xs + DODGE[j]
        ax.plot(xd, inj[:, j], ls="none", marker="o", ms=4.7, mfc="white",
                mec=AXIS_COL[j], mew=1.1, zorder=5)
        ax.plot(xd, est[:, j], ls="none", marker="o", ms=1.8,
                color=AXIS_COL[j], zorder=6)
    ax.set_ylim(-bound * 1.32, bound * 1.32)
    ax.set_xlim(-0.45, len(EPOCHS) - 0.32)
    ax.set_ylabel(ylab, fontsize=LBL)
    ax.tick_params(labelsize=6.4)
    # NO y GRID ON THE BIAS PANELS, and the reason is that it was never
    # visible as a grid. The tinted bound band is opaque and covers everything
    # inside +-bound, so every gridline the reader might have used is hidden
    # under it; what survives is whatever ticks fall OUTSIDE the band -- two
    # orphan rules at +-0.6 on the gyroscope and none at all on the
    # accelerometer, whose +-20 gridlines hide under the amber bound dashes.
    # Two strokes in one panel of a matched pair and zero in the other is not a
    # grid, it is scruff.
    ax.grid(False)
    ax.text(0.982, txt_y, bound_txt, transform=ax.transAxes, fontsize=6.4,
            color=AMBER, ha="right", va=txt_va, zorder=8)


bias_panel(axB1, INJ_A, EST_A, OFF_A_LIFE,
           "change in estimated\naccelerometer bias (mg)",
           rf"over-lifetime bound $\pm{OFF_A_LIFE:g}$ mg", 0.862, "top")
bias_panel(axB2, INJ_G, EST_G, OMEGA_OL,
           "change in estimated\ngyroscope bias ($^\\circ$/s)",
           rf"$\pm{OMEGA_OL:g}^\circ$/s", 0.955, "top")

# direct axis labels at the year-2 end, placed INSIDE the panel (a label hung
# off the right edge grows the tight bbox, and on this canvas that costs type
# size everywhere else)
for j in range(3):
    axB1.annotate(AXIS_NAME[j], (xs[-1] + DODGE[j], INJ_A[-1, j]), xytext=(-7.0, 0),
                  textcoords="offset points", fontsize=6.4, color=AXIS_COL[j],
                  va="center", ha="right", zorder=8)

axB1.set_xticks(xs)
axB2.set_xticks(xs)
axB2.set_xticklabels([EPOCH_TICK[e] for e in EPOCHS], fontsize=6.4)
axB2.set_xlabel("lifetime epoch", fontsize=LBL, labelpad=1.5)
for _ax in (axB1, axB2):
    _ax.tick_params(axis="x", which="minor", length=0)
axC.tick_params(axis="y", which="minor", length=0)
# ...and x too: (c) is the figure's only LINEAR axis, so it was the only
# panel drawing minor ticks, which reads as a stray rather than a system.
axC.tick_params(axis="x", which="minor", length=0)
plt.setp(axB1.get_xticklabels(), visible=False)
# ONE (b), TWO AXES. The caption reads "(b), the two stacked axes on the
# right", but a reader scanning tags met (a), (b), (c) over four panels. Both
# right panels now carry the SAME letter with the sensor beside it, so the
# pairing is stated by the tags themselves.
axB1.text(0.030, 0.945, "(b) accelerometer", transform=axB1.transAxes,
          fontsize=TAG, color=INK, fontweight="bold", va="top")
# "(b, continued)": two identical "(b)" tags read as a typo (Vista 2026-08-26
# panel-label class); the continuation word is what makes the pairing legible.
axB2.text(0.030, 0.945, "(b, continued) gyroscope", transform=axB2.transAxes,
          fontsize=TAG, color=INK, fontweight="bold", va="top")

# the marker key, inside axB1's clear lower-left corner (the walk runs up and
# right from a zero factory epoch, so that corner is empty by construction)
axB1.plot([], [], ls="none", marker="o", ms=4.7, mfc="white", mec=NEUTRAL_GRAY,
          mew=1.1, label="injected")
axB1.plot([], [], ls="none", marker="o", ms=1.8, color=NEUTRAL_GRAY,
          label="read back by the calibrator")
axB1.legend(loc="lower left", fontsize=6.4, handlelength=0.9, borderpad=0.1,
            labelspacing=0.24, handletextpad=0.35,
            bbox_to_anchor=(-0.012, 0.145))

# the second IDENTITY note, in axB2's measured clear corner: the gyro walk is
# one-signed and runs DOWN to the right, so the lower-left is empty.
axB2.text(0.022, 0.165,
          "read-back is exact by\narithmetic, not a claim\nabout estimator skill",
          transform=axB2.transAxes, fontsize=FS, color=NEUTRAL_GRAY,
          va="bottom", ha="left", linespacing=1.30, zorder=8)

# ── the honesty tag. One line, deliberately NOT a restatement of the caption's
# disclosure paragraph: it names the sample size and the injected half, which is
# what a reader needs while looking at the drawing.
f.text(0.988, 0.006,
       "one device, four one-hour slices of a real stationary log; the aging is "
       "injected and datasheet-bounded, not measured",
       fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="bottom", style="italic")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real carrier + disclosed-synthetic injection",
        "dataset": "TUM VI imu-static (Schubert et al. 2018)",
        "license": "CC-BY-4.0",
        "cached_arrays": ["book/figures/data/11_aging_lifetime.npz",
                          "book/figures/data/11_aging_noise_floor.npz"],
        "upstream_script": "book/code/ch11/11_aging.py",
        "upstream_seeds": [20260822, 20260824],
        "injection_bounds": "Bosch BMI270 BST-BMI270-DS000: Off_A,life +/-20 mg, "
                            "Omega_oL +/-0.5 dps",
        "note":
            "TWO OF THE THREE COMPARISONS IN THIS CACHE ARE IDENTITIES AND THE "
            "FIGURE SAYS SO ON THE PAGE. (i) aged-vs-clean Allan curves agree to "
            "9.0e-10 relative because an overlapping Allan deviation differences a "
            "constant away exactly; (ii) the stillness-gated estimate recovers the "
            "injected bias to 6.3e-10 mg / 4.3e-12 dps because adding a constant to "
            "a still-window mean moves the mean by that constant on a stationary "
            "carrier. Neither is evidence of anything, and drawing either as 'no "
            "detectable effect' or as 'the estimator is accurate' would launder "
            "arithmetic into a measurement, so panel (a) carries the identity in "
            "words and panel (b) carries it under the column. The MEASURED content "
            "is the epoch-to-epoch spread in (a) (5.1 % median, 121 % at tau = 900 s "
            "-- four different hours of the same still log) and the whole of (c), "
            "which is a computed contrast -- and that is verbatim the list in the cache's "
            "own `how_to_read['WHAT IS ACTUALLY MEASURED HERE']`, which Sable landed "
            "while this figure was being drawn (Ivy's routed flag is DISCHARGED, not "
            "open). That entry ratifies the design independently: the injection number's "
            "'only quotable form pairs it with allan_segment_rel_spread_*', which is what "
            "panel (a) prints, and of the recovery error 'do not print it as an accuracy "
            "claim for the calibrator', which is what panel (b) says in words. "
            "CAPTION-VS-DATA FLAG RAISED TO IVY: the "
            "provisional caption's 'the four epochs' Allan curves coincide, and they "
            "must, since differencing removes a constant offset exactly' fuses two "
            "claims and only one holds -- AGED-VS-CLEAN coincide exactly, the FOUR "
            "EPOCHS do not, and their disagreement is the panel's only measured "
            "content. Drawn honestly (the band IS that disagreement) and flagged "
            "rather than drawn around. NO COHORTS, no fleet, no per-cohort n: one "
            "device, four one-hour epochs, and the four epochs are drawn as four "
            "POINTS WITH NO CONNECTOR because the epoch schedule is a modelling "
            "choice and a fitted trend would assert physics the cache does not have. "
            "Panel (b) plots DIFFERENCES only and its axis says so, because TUM VI's "
            "accelerometer is uncalibrated raw output (stationary |a| about 10.6 "
            "m/s^2, not g) and no absolute value may be read off. Gyro Allan "
            "deviation converted rad/s -> deg/h via sim.units.radps_to_dph, the "
            "book-wide Allan unit since fig:allan-deviation; a unit conversion is a "
            "display transform and is disclosed here. COMPOSITION: two instruments, "
            "one per column -- left is the Allan instrument (blind to the bias in "
            "(a), sensitive to the noise floor in (c)), right is the calibrator the "
            "device already runs, in two stacked axes because mg and deg/s cannot "
            "share a y-axis and this book does not draw dual axes.",
    },
    seed=None,
    params={
        "cache_flag_asserts": [
            "arw_rel_change_under_aging < 1e-6",
            "arw_rel_change_under_noise_x2 > 0.5",
            "allan_injection_rel_change_max < 0.1 * allan_segment_rel_spread_p50",
            "injected == estimated (both sensors, all epochs, all axes)",
            "max |injected| < the published lifetime bound",
            "the factory epoch is exactly zero (the 'change in' axis label)",
        ],
        "epochs": EPOCHS,
        "segment_hours": SEG_H,
        "allan_segment_rel_spread_p50": SPREAD_P50,
        "allan_segment_rel_spread_max": SPREAD_MAX,
        "tau_of_widest_epoch_spread_s": TAU_WIDEST,
        "allan_injection_rel_change_max": INJ_CHANGE_MAX,
        "bias_recovery_err_accel_mg_max": ERR_A_MAX,
        "bias_recovery_err_gyro_dps_max": ERR_G_MAX,
        "injected_accel_bias_mg_max_abs": INJ_A_MAX,
        "injected_gyro_bias_dps_max_abs": INJ_G_MAX,
        "datasheet_off_a_life_mg": OFF_A_LIFE,
        "datasheet_omega_ol_dps": OMEGA_OL,
        "noise_rise_factors_drawn": [float(v) for v in FACTORS[1:]],
        "noise_rel_changes_drawn": [float(ARW_NOISY[k]) / ARW_BASE - 1.0
                                    for k in range(1, len(FACTORS))],
        "arw_rel_change_under_aging": REL_AGING,
        "gyro_rms_dps_carrier": GYRO_RMS,
    },
)
