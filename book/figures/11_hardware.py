"""fig:pa-hardware -- one defect, two instruments, and only one of them sees it
(sec:pa-hardware-versions).

VISUALIZE-ONLY. Reads `book/figures/data/11_aging_hw_revision.npz` (Sable/Cody,
`book/code/ch11/11_aging.py`, seed 20260823). REAL TRIALS + DISCLOSED-SYNTHETIC
INJECTION: eight undisturbed BROAD trials (Laidig et al. 2021, CC-BY-4.0) run
TWICE through the book's own MEKF with the same gains, rev A as recorded and
rev B with a constant per-axis offset added, the offset's magnitude being the
BMI270's published supply-rejection figures at 50 mV of in-band ripple. The
trials and the session spread are measured; the offset is injected.

WHAT IT ARGUES (one thing): a hardware revision that no accuracy dashboard can
see is plainly visible in a per-sensor health scalar the fleet already reports.

FORM: a PAIRED SLOPEGRAPH, twice. The design constraint is that n is 8 and the
two arms are the SAME eight trials, so the pairing is the strongest fact in the
cache and any form that hides it (two box plots, two histograms, two bars of
means) throws away the evidence. A slopegraph shows every pair, its direction,
and the overlap or the gap, at n = 8 which is exactly the size the form suits.

THE TWO PANELS ARE DELIBERATELY NOT ON A SHARED SCALE and share nothing but the
population: one is a degree of attitude error, the other a degree per second of
gyroscope bias. They are two instruments reading one defect, which is the
section's sentence, not two views of one quantity.

CACHE HYGIENE -- `row_still_accel_mg` IS NOT DRAWN, AND THAT IS DELIBERATE. It
is identically 0.000 on all eight rev-A rows and identically 13.856 on all eight
rev-B rows, which is sqrt(3) x 8.0 mg: it is the norm of the injected offset
itself, not a per-session measurement, and it carries no information about any
session. Ivy's spec chose the gyroscope scalar for panel (b), which is the right
choice. Flagged to the cache owner: a key that is constant within an arm reads
like a measurement to the next consumer.

CORRECTNESS CONSTRAINTS FROM THE SPEC, and how each is discharged:
  1. The caption discloses real trials + an injected constant offset at the
     published rejection figure; the in-figure tag says the same in one line.
  2. Panel (b) does NOT quote the perfect separation score as an operating
     point. The cache's own note explains why (n = 8 per arm, and a random-sign
     offset inflates a NORM almost by construction), and that caveat is on the
     page, not only in the prov.
  3. NOTHING is labelled a noise floor. A supply-ripple offset moves the OFFSET;
     a rising noise floor is the rare hermeticity signature of sec:pa-aging and
     appears nowhere here.
  4. No overstatement: the note says the effect is small against the spread it
     has to beat, and the caption carries the fleet-scale consequence.
  5. The mechanism chain is drawn as LABELS across the top, never as invented
     traces -- this book has no bench capture of a rail.

DOMAIN SIGN-OFF OWED: Ivy -- the caveat wording on (b), the mechanism chain's
three steps, and that nothing here reads as a noise floor.

Run:  python3 figures/11_hardware.py
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from plotstyle import DATA, save, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, tint
from provenance import write_prov

NAME = "11_hardware"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

z = np.load(DATA / "11_aging_hw_revision.npz", allow_pickle=True)

rev = np.asarray([str(r) for r in z["row_rev"]])
rmse = np.asarray(z["row_rmse_deg"], dtype=float)
still = np.asarray(z["row_still_gyro_dps"], dtype=float)
A, B = rev == "A", rev == "B"

# ── CACHE-FLAG ASSERTS. The spec names the first two and is explicit that a
# regenerated cache flipping either must BREAK the render rather than quietly
# draw a picture arguing the opposite.
assert bool(z["claim_accuracy_fails_to_separate"]), \
    "the accuracy statistic now SEPARATES the revisions; panel (a)'s whole claim is reversed"
assert bool(z["claim_health_separates"]), \
    "the health scalar no longer separates the revisions; panel (b)'s whole claim is gone"
# and my own, for the two things the DRAWING asserts that those flags do not
assert still[A].max() < still[B].min(), \
    "the two health arms now overlap; the drawn 'no overlap' note would be false"
assert rmse[A].min() < rmse[B].max() and rmse[B].min() < rmse[A].max(), \
    "the accuracy arms no longer overlap; the drawn overlap is the panel's evidence"

EFFECT = float(z["rev_effect_on_rmse_deg"])
SPREAD = float(z["session_spread_rmse_deg"])
EFF_OVER = float(z["effect_over_spread"])
MEAN_A = float(z["mean_rmse_revA_deg"])
MEAN_B = float(z["mean_rmse_revB_deg"])
H_A = float(z["mean_still_gyro_revA_dps"])
H_B = float(z["mean_still_gyro_revB_dps"])
PSRR_A = float(z["psrr_accel_mg_per_50mv"])
PSRR_G = float(z["psrr_gyro_dps_per_50mv"])
N_PAIR = int(A.sum())
assert N_PAIR == int(B.sum()) == 8, "the arms are no longer 8 paired trials"

FS = 6.9
LBL = 7.3
TAG = 7.6

f = plt.figure(figsize=(5.02, 3.24))
gs = f.add_gridspec(1, 2, wspace=0.40, left=0.105, right=0.988,
                    bottom=0.115, top=0.845)
axA = f.add_subplot(gs[0, 0])
axB = f.add_subplot(gs[0, 1])


def slopegraph(ax, ya, yb, ylab, ylim, ticklabels):
    """Eight paired trials, drawn as pairs. The pairing is the strongest fact in
    this cache -- the two arms are the SAME eight recordings -- so any form that
    replaces the pairs with two summaries (boxes, bars, histograms) discards the
    evidence the figure exists to show."""
    for i in range(len(ya)):
        ax.plot([0, 1], [ya[i], yb[i]], color=NEUTRAL_GRAY, lw=0.65, alpha=0.45,
                zorder=3)
    ax.plot(np.zeros_like(ya), ya, ls="none", marker="o", ms=4.0, mfc="white",
            mec=SLATE, mew=1.15, zorder=6)
    ax.plot(np.ones_like(yb), yb, ls="none", marker="o", ms=4.0, color=CORAL,
            zorder=6)
    ax.set_xlim(-0.44, 1.44)
    ax.set_ylim(*ylim)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(ticklabels, fontsize=6.5)
    ax.tick_params(axis="y", labelsize=6.5)
    ax.tick_params(axis="x", length=0, pad=3.0)
    ax.set_ylabel(ylab, fontsize=LBL)
    ax.grid(False)
    ax.grid(axis="y", zorder=0)


def note_zone(ax, y0):
    """Reserve the rows above `y0` (axes fraction) for a note, and keep the y
    grid OUT of them.

    A white bbox on the note itself was already masking correctly -- no gridline
    ever showed through the type -- but a four-line block is about 85 % of a
    narrow panel wide, so each rule it crossed came out as a stub at the left
    spine and a floating fragment at the right edge. That is Vista's finding
    read the other way round: the defect is not ink ON the text, it is the
    SHRAPNEL either side of it. A full-width reservation removes the whole rule
    in those rows instead of biting a hole in it, which is a decision a reader
    can see; the grid then stops cleanly above the data and starts again below.
    Below the markers in z, so a stray point would still draw over it.
    """
    ax.add_patch(Rectangle((0.0, y0), 1.0, 1.0 - y0, transform=ax.transAxes,
                           facecolor="white", edgecolor="none", zorder=5.5))


REVLBL = ["rev A\nas recorded", "rev B\n$+$ ripple offset"]

# ══ (a) THE ACCURACY INSTRUMENT ═════════════════════════════════════════════
# The band is the MEASURED session-to-session spread of the same filter over all
# 39 trials of the corpus. Its WIDTH is the measured number; its CENTRE is a
# placement choice (the rev-A mean), and the in-panel label says which is which,
# because a band whose centre reads as measured would be a quiet fabrication.
axA.axhspan(MEAN_A - SPREAD, MEAN_A + SPREAD, color=tint(NEUTRAL_GRAY, 0.90),
            lw=0, zorder=1)
slopegraph(axA, rmse[A], rmse[B], "per-session attitude RMSE (deg)",
           (0.0, 16.5), REVLBL)
axA.text(1.42, MEAN_A + SPREAD, r"measured session-to-session spread,"
         "\n" rf"$\pm1\sigma$ over the corpus' 39 trials",
         fontsize=6.5, color=NEUTRAL_GRAY, ha="right", va="bottom", zorder=7,
         bbox=WBOX)
note_zone(axA, 0.665)
axA.text(0.028, 0.965, "(a)", transform=axA.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top", zorder=7)
axA.text(0.055, 0.905,
         rf"the revision costs {EFFECT:.2f}$^\circ$ on the mean"
         "\n" rf"({MEAN_A:.2f} to {MEAN_B:.2f}), which is {EFF_OVER:.2f} of the"
         "\nspread it has to beat. the arms\noverlap; nothing is visible here.",
         transform=axA.transAxes, fontsize=FS, color=NEUTRAL_GRAY, va="top",
         ha="left", linespacing=1.30, zorder=7)

# ══ (b) THE HEALTH INSTRUMENT ═══════════════════════════════════════════════
slopegraph(axB, still[A], still[B],
           "still-window gyroscope bias,\nnorm over the session (deg/s)",
           (0.0, 1.72), REVLBL)
note_zone(axB, 0.645)
axB.text(0.028, 0.965, "(b)", transform=axB.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top", zorder=7)
# THE CAVEAT IS ON THE PAGE, not only in the prov. The cache's own note is
# explicit that the perfect separation score is not an achievable operating
# point, so the panel states the separation and refuses the score.
axB.text(0.055, 0.905,
         rf"the same sessions, {H_A:.2f} to {H_B:.2f} deg/s,"
         "\nand no pair overlaps. but n is 8 per\narm and a random-sign offset inflates"
         "\na norm: separation, not a threshold.",
         transform=axB.transAxes, fontsize=FS, color=NEUTRAL_GRAY, va="top",
         ha="left", linespacing=1.30, zorder=7)

# ══ the mechanism chain, as LABELS across the top ═══════════════════════════
# This book has no bench capture of a rail, so the chain is stated, never mimed
# as three time-aligned traces. Each step is a claim the chapter's own prose or
# the cited datasheet already carries.
# ONE centred line, not three positioned fragments: the first draft placed each
# step at its own x and the last one ran 7 pt off the canvas, which on a tight
# bbox shrinks every glyph in the figure. Let TeX set the spacing.
#
# WIDTH RULE CORRECTED BY MEASUREMENT (worth keeping): the banked estimate of
# 0.45 em per character UNDERSTATES this serif by about a quarter. Measured off
# the render, a line of this text sets at 0.57 em per character, so the budget
# for a full-width header on a 5.02 in canvas is about 94 characters at 6.7 pt,
# not the 120 the old rule allows. Both header lines are sized to that.
f.text(0.5, 0.962,
       r"new load on the rail \; $\rightarrow$ \; in-band ripple \; "
       rf"$\rightarrow$ \; a constant offset, {PSRR_A:.0f} mg and {PSRR_G:.1f} deg/s "
       r"per 50 mV",
       fontsize=6.7, color=NEUTRAL_GRAY, ha="center", va="center")
f.text(0.5, 0.902,
       rf"{N_PAIR} real trials run twice through the same filter; the rail offset is "
       "injected, not measured",
       fontsize=6.5, color=NEUTRAL_GRAY, ha="center", va="center", style="italic")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real trials + disclosed-synthetic injection",
        "dataset": "BROAD (Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021)",
        "license": "CC-BY-4.0",
        "cached_arrays": ["book/figures/data/11_aging_hw_revision.npz"],
        "upstream_script": "book/code/ch11/11_aging.py",
        "upstream_seed": 20260823,
        "injection": "a constant per-axis offset of 8.0 mg (accel) and 0.4 deg/s "
                     "(gyro), the BMI270 published supply-rejection figures at "
                     "50 mV of in-band ripple; sign drawn per axis per device, "
                     "because the datasheet publishes a magnitude and not a sign",
        "note":
            "PAIRED SLOPEGRAPH, TWICE, and the form is forced by the data rather than "
            "chosen: n is 8 and the two arms are the SAME eight recordings run twice "
            "through the same filter, so the pairing is the strongest fact in the cache "
            "and every form that replaces the pairs with two summaries (boxes, bars, "
            "histograms of means) discards the evidence the figure exists to show. The "
            "two panels are deliberately NOT on a shared scale and share nothing but "
            "the population: one is a degree of attitude error and the other a degree "
            "per second of gyroscope bias, two instruments reading one defect. THE BAND "
            "IN (a) IS HALF MEASURED AND THE PANEL SAYS WHICH HALF: its WIDTH is the "
            "measured 2.98 deg session-to-session spread of the same filter over the "
            "corpus' 39 trials, its CENTRE is a placement choice (the rev-A mean), and "
            "a band whose centre read as measured would be a quiet fabrication. PANEL "
            "(b) REFUSES THE PERFECT SEPARATION SCORE, per the spec and the cache's own "
            "caveat: n is 8 per arm and a random-sign offset inflates a NORM almost by "
            "construction, so the panel states that no pair overlaps and explicitly "
            "tells the reader to read separation rather than a shippable threshold. The "
            "AUC of 1.0 is in this sidecar and nowhere on the page. NOTHING IS LABELLED "
            "A NOISE FLOOR anywhere in the drawing: a supply-ripple offset moves the "
            "OFFSET, and a rising noise floor is the rare hermeticity signature that "
            "belongs to sec:pa-aging (CH11-R2). The mechanism chain is drawn as three "
            "LABELS across the top, never as three time-aligned traces, because this "
            "book has no bench capture of a rail and inventing one would assert a "
            "causal chain nobody measured. CACHE FLAG RAISED TO SABLE/IVY: "
            "`row_still_accel_mg` is identically 0.000 on all eight rev-A rows and "
            "identically 13.856 on all eight rev-B rows, which is sqrt(3) x 8.0 mg -- "
            "it is the NORM OF THE INJECTED OFFSET, not a per-session measurement, and "
            "it carries no information about any session. It is not drawn. A key that "
            "is constant within an arm reads like a measurement to the next consumer "
            "and wants a `how_to_read` entry saying it is not one; the gyroscope scalar "
            "the spec chose for (b) does vary per session and is the right instrument.",
    },
    seed=None,
    params={
        "cache_flag_asserts": [
            "claim_accuracy_fails_to_separate == True",
            "claim_health_separates == True",
            "max(health, rev A) < min(health, rev B)  [the drawn 'no pair overlaps']",
            "the accuracy arms still overlap in both directions",
            "8 paired trials per arm",
        ],
        "n_pairs": N_PAIR,
        "rev_effect_on_rmse_deg": EFFECT,
        "session_spread_rmse_deg": SPREAD,
        "effect_over_spread": EFF_OVER,
        "mean_rmse_revA_deg": MEAN_A,
        "mean_rmse_revB_deg": MEAN_B,
        "mean_still_gyro_revA_dps": H_A,
        "mean_still_gyro_revB_dps": H_B,
        "auc_accuracy": float(z["auc_accuracy"]),
        "auc_health_still_gyro_NOT_PRINTED": float(z["auc_health_still_gyro"]),
        "psrr_accel_mg_per_50mv": PSRR_A,
        "psrr_gyro_dps_per_50mv": PSRR_G,
        "keys_deliberately_not_drawn": {
            "row_still_accel_mg": "constant within each arm (0.000 / 13.856 = "
                                  "sqrt(3) x 8 mg); it is the injected offset's "
                                  "norm, not a session measurement",
            "auc_health_still_gyro": "1.0; the spec forbids quoting it as an "
                                     "achievable operating point at n = 8",
        },
    },
)
