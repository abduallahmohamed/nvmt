"""Figure: the gap the loop exists to close (fig:pa-gap), sec:pa-datasets.

VISUALIZE-ONLY, from the committed `11_notruth_metrics.npz` (BROAD, Laidig
2021, CC BY 4.0, all 39 trials) and `11_dataset_manifest.npz`.

THE CONDITION ON THE X AXIS is the position-free field-magnitude gate rate per
trial (`rung__r3_magnorm_gate_rate_selfref`): the fraction of a session the
measured field magnitude sat more than 5 uT from that session's own median.
Truth-free, position-free, and a field a real fleet could actually report.

THE CORPUS IS THE EVALUATION SET, READ FROM THE MANIFEST, NOT INFERRED. The
spec defines "corpus" as the thirteen trials of `broad-attitude-eval@v1-lab-
subset`. That membership is now emitted (`v1_trials` / `v2_trials`, with a
`how_to_read` stating the subset relation), so the selector is a set
membership test and not a proxy: an earlier draft of this figure had to stand
in the 23 undisturbed trials because the manifest published only the SHA-256
OF the sorted trial-name list and never the list. A hash verifies membership;
it cannot enumerate it. Both are now published and the figure uses the list.

TWO CONSTRAINTS THAT SHAPED THE DRAWING:
 * ONE ROW, NOT TWO DISTRIBUTIONS. The corpus is a SUBSET of the field, so
   drawing them as two separate distributions would plot 13 trials twice and
   invite a reader to compare a set with its own superset. Every trial appears
   exactly once and its colour says which set it belongs to.
 * THE GAP MUST NOT CLOSE. Panel (b) adds one trial per magnet dose -- the five
   the collection actually contains -- and the drawing marks the twenty-one
   field trials that remain uncovered. A drawing that closed the gap would
   promise what the section explicitly denies.

THE X AXIS IS BROKEN, AND THE BREAK IS THE FIGURE'S WHOLE POINT. The corpus
tops out at 2.17e-4 and the field reaches 2.86e-1: on a linear axis the entire
corpus lives inside the first 0.08 % of the span and "the corpus stops here" is
a rule sitting on the y axis. So x is LOG from 1e-5 up, with exact zero given
its own slot to the left of a drawn axis break -- seventeen trials sit at
exactly zero and a log axis has no coordinate for them. Positions are computed
in a screen-space coordinate u(x) and the decade ticks are labelled with the
values they carry, so nothing about the scale is implicit.

NO KERNEL DENSITY ANYWHERE: n is 13 and 39, and a smooth density over 39 points
draws a shape the data does not support. Stacked dots, one per trial, dodged
upward only when two would overlap ON THE PAGE (the separation test is in
points, not in data units).

TWO THINGS THE AXIS FLOOR DID TO THE DATA, both invisible at page size and
both obvious at 600 dpi. The `science` style points its x ticks INWARD, so at
the old 0.9 baseline a 3 pt major tick reached past the bottom of a 3.6 pt
marker and the lowest row of dots was struck through by its own axis; the row
now sits at 1.8 and clears the longest tick by more than a marker radius. And
the panel was mostly air: the tallest column is the seventeen trials at exactly
zero, and everything above it was empty across the whole width, so the y limit
is sized to the stack plus the reading block (24.6 -> 20.2) and the canvas
height comes down with it. THE CANVAS WIDTH IS UNTOUCHED, which is the only
thing that sets type size on the page: 6.38 pt min at the chapter's 0.92 fit
call, before and after.

HONESTY LABEL, MANDATORY IN THE CAPTION: this is a LABORATORY corpus standing
in for a fleet. The "field" distribution is the same corpus with its staged
disturbances included, so it is a LOWER BOUND on a real corpus-to-field gap and
never an estimate of one.

Run:  python3 book/figures/11_gap.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX)
from provenance import write_prov

NAME = "11_gap"
z = np.load(DATA / "11_notruth_metrics.npz", allow_pickle=True)
man = np.load(DATA / "11_dataset_manifest.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

TRIALS = [str(t) for t in z["trials"]]
DISTURBED = np.asarray(z["trial_is_disturbed"], bool)
RATE = np.asarray(z["rung__r3_magnorm_gate_rate_selfref"], float)

V1 = set(str(t) for t in man["v1_trials"])          # the evaluation set itself
CORPUS = np.array([t in V1 for t in TRIALS])        # membership, not a proxy
DOSE = np.array(["attached_magnet" in t for t in TRIALS])   # one per dose
N_FIELD, N_CORPUS = int(man["v2_n_trials"]), int(man["v1_n_trials"])

# --- asserts -----------------------------------------------------------------
# (0) the manifest's list resolves against this cache's trial names, and the
#     v2 set IS this cache's population (a silent name mismatch would give an
#     empty corpus and a figure that still drew)
assert V1 <= set(TRIALS) and set(str(t) for t in man["v2_trials"]) == set(TRIALS)
# (1) the corpus is a strict subset of the field set
assert 0 < CORPUS.sum() < len(RATE)
# (2) the two n's come from the manifest, never from a spec comment
assert int(CORPUS.sum()) == N_CORPUS and len(RATE) == N_FIELD
# (2b) the manifest's own card describes v1 as the LAB subset -- check it
assert not DISTURBED[CORPUS].any(), "v1 is not all-undisturbed in this cache"
# (3) the field's maximum strictly exceeds the corpus's -- "mass where the
#     corpus has none", which is the caption's claim
assert RATE[~CORPUS].max() > RATE[CORPUS].max()
# (4) after the dose collection, the uncovered region is still non-empty
COVERED_B = CORPUS | DOSE
assert (~COVERED_B).sum() > 0, "panel (b) would close the gap"
assert int(DOSE.sum()) == 5, int(DOSE.sum())
# (5) the doses are all OUTSIDE the corpus, else (b) adds nothing
assert not CORPUS[DOSE].any()

CORPUS_MAX = float(RATE[CORPUS].max())
FIELD_MAX = float(RATE.max())
N_OUTSIDE = int((~CORPUS).sum())
N_UNCOVERED_B = int((~COVERED_B).sum())
N_ZERO = int((RATE == 0.0).sum())

# --- the broken axis, in screen-space coordinates ---------------------------
# u = 0            -> exactly zero (its own slot, left of the drawn break)
# u = GAP + log10(x/LT) for x >= LT: plain decades, nothing compressed
LT, GAP = 1e-5, 0.55
U_BREAK = 0.275
XLIM = (-0.20, 5.24)


def u(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.0, 0.0, GAP + np.log10(np.maximum(x, 1e-300) / LT))


assert RATE[RATE > 0].min() >= LT, "a non-zero rate falls below the break"

# --- a Wilkinson-style stacked dot plot: one dot per trial, never a density --
# The dodge test is in POINTS ON THE PAGE, so two trials share a column only
# when their markers would actually collide at print size.
FIGW, LEFT, RIGHT = 5.25, 0.055, 0.985
MS = 3.6                                     # marker diameter, points
AXW_PT = (RIGHT - LEFT) * FIGW * 72.0
DOTD = (MS + 0.5) * (XLIM[1] - XLIM[0]) / AXW_PT      # marker pitch, in u
# YMAX WAS 24.6 AND THE PANEL WAS MOSTLY AIR (Vista): the tallest column is the
# 17 trials at exactly zero, and everything above it was empty across the whole
# width. 20.2 sizes the axis to the stack plus the reading block, and the canvas
# HEIGHT comes down with it -- the width, which is what sets type size on the
# page, is untouched.
YMAX = 20.2
# BASELINE 1.8, NOT 0.9. The 'science' style points its x ticks INWARD, and at a
# 0.9 baseline the major tick (3 pt) reached past the bottom of a 3.6 pt marker,
# so the lowest row of dots was struck through by its own axis (Vista). The dot
# row now clears the longest tick by more than a marker radius.
BASELINE = 1.8


def stack(order_first):
    """Rows for every trial: (index, u, row). `order_first` is placed at the
    bottom of a tied column so membership reads as blocks, not speckle."""
    U = u(RATE)
    idx = np.lexsort((~order_first, U))       # by u, corpus-first within ties
    rows, placed = {}, []                     # placed: list of (u, row)
    for i in idx:
        k = 0
        while any(abs(pu - U[i]) < DOTD and pr == k for pu, pr in placed):
            k += 1
        placed.append((U[i], k))
        rows[i] = (U[i], k)
    return rows


ROWS = stack(CORPUS)
N_STACK_MAX = max(k for _, k in ROWS.values()) + 1

f, axes = fig(2, 1, figsize=(FIGW, 3.70), sharex=True,
              gridspec_kw={"hspace": 0.30, "left": LEFT, "right": RIGHT,
                           "top": 0.930, "bottom": 0.100})

# NO SHADED "uncovered" ZONE. In panel (a) the corpus maximum is 0.0002, so a
# span from there to the axis end tints the WHOLE panel and destroys the
# figure-ground; and in panel (b) a span beyond the furthest dose would imply
# that everything below it is covered, when coverage there is full of holes.
# A rule and a label say the true thing in both cases.
PANELS = [
    ("(a) the corpus you benchmarked on, against the field it stands in for",
     CORPUS, CORPUS_MAX, None, 10.5,
     "the corpus stops here"),
    ("(b) after collecting one trial per magnet dose",
     COVERED_B, FIELD_MAX, DOSE, 11.0,
     "the furthest condition now sampled,\nbut not everything below it"),
]

for ax, (title, covered, boundary, added, blab_y, blab) in zip(axes, PANELS):
    for i, (ux, k) in ROWS.items():
        inset = bool(covered[i])
        newly = bool(added is not None and added[i])
        col = TEAL if inset else CORAL
        ax.plot([ux], [k + BASELINE], "o", ms=MS, zorder=4,
                color=col, mfc=("white" if newly else col),
                mew=1.1 if newly else 0.0)
    ax.set_xlim(*XLIM)
    ax.set_ylim(0, YMAX)
    ax.set_yticks([])
    ax.grid(False)
    for sp in ("left", "right", "top"):
        ax.spines[sp].set_visible(False)
    ax.text(0.0, 1.015, title, transform=ax.transAxes, fontsize=7.2, color=INK,
            ha="left", va="bottom")

    # the boundary rule, stopped below the annotation band it would otherwise
    # cross, with its label on whichever side of the rule has room
    # zorder 1.5: UNDER the stems and the dots, not just under the dots. At 3 it
    # sat above the stems, and the trial that DEFINES the boundary is plotted at
    # exactly this x -- so the rule ran up to the edge of its own marker and a
    # dot centred on the line could read as past it (Vista). Beneath everything,
    # the marker is whole and unambiguously AT the value the rule marks.
    ax.plot([u(boundary)] * 2, [0, blab_y - 0.4], color=CORAL, lw=0.9,
            ls=(0, (3, 2)), zorder=1.5)
    _right = u(boundary) > 0.62 * XLIM[1]
    ax.text(u(boundary) + (-0.07 if _right else 0.07), blab_y, blab,
            fontsize=6.4, color=CORAL, linespacing=1.35,
            ha=("right" if _right else "left"), va="bottom", zorder=6)

    # the drawn axis break: exact zero is a SLOT, not a coordinate
    tb = ax.get_xaxis_transform()
    ax.plot([U_BREAK - 0.055, U_BREAK + 0.055], [0, 0], color="white", lw=2.2,
            transform=tb, clip_on=False, zorder=9)
    for dx in (-0.030, 0.030):
        ax.plot([U_BREAK + dx - 0.045, U_BREAK + dx + 0.045],
                [-0.017, 0.017], color=NEUTRAL_GRAY, lw=0.7,
                transform=tb, clip_on=False, zorder=10)

# --- ticks: decades, labelled with the values they carry ---------------------
DEC = [1e-5, 1e-4, 1e-3, 1e-2, 1e-1]
axes[1].set_xticks([0.0] + [float(u(d)) for d in DEC])
axes[1].set_xticklabels(["0"] + ["$10^{%d}$" % int(round(np.log10(d)))
                                 for d in DEC])
axes[1].set_xticks([float(u(m * d)) for d in DEC for m in range(2, 10)
                    if m * d <= XLIM[1]], minor=True)
axes[1].tick_params(axis="x", which="minor", length=1.6, color=NEUTRAL_GRAY)
axes[1].tick_params(axis="x", labelsize=6.8)
axes[1].set_xlabel("fraction of the session the field magnitude sat more than "
                   "$5\\,\\mu$T from its own median (log scale)",
                   fontsize=7.4)

# --- readings ----------------------------------------------------------------
axes[0].text(1.60, 19.9,
             "%d corpus trials, none above %.6f.\n"
             "The other %d reach %.3f: %.0f$\\times$ further out."
             % (N_CORPUS, CORPUS_MAX, N_OUTSIDE, FIELD_MAX,
                FIELD_MAX / CORPUS_MAX),
             fontsize=6.5, color=INK, ha="left", va="top", linespacing=1.45,
             bbox=WBOX, zorder=8)
# THE KEY NOW DEMONSTRATES ITSELF. Set entirely in gray, it NAMED two colours
# without showing either, so a reader had to hold "teal" and "coral" as words
# and match them to marks by memory -- the one thing a key exists to remove.
# Each colour word is now drawn IN its colour, laid out by measuring the run
# before it off the renderer rather than by guessing at spacing.
f.canvas.draw()
# the inter-clause gap is MEASURED off a reference glyph, not written as a
# "\quad": a spacing macro contributes nothing to a Text's window extent, so the
# run after it started exactly where the previous one ended and the two clauses
# ran together ("corpuscoral"). Measure an em, then advance by it.
_ref = axes[0].text(0, -99, "M", fontsize=6.4)
f.canvas.draw()
_em = _ref.get_window_extent().transformed(axes[0].transData.inverted()).width
_ref.remove()
_kx, _ky = 1.60, 14.2
for _run, _col, _gap in ((r"teal", TEAL, 0.0),
                         (r": in the %d-trial evaluation corpus" % N_CORPUS,
                          NEUTRAL_GRAY, 0.0),
                         (r"coral", CORAL, 1.6 * _em),
                         (r": outside it", NEUTRAL_GRAY, 0.0)):
    _t = axes[0].text(_kx + _gap, _ky, _run, fontsize=6.4, color=_col,
                      ha="left", va="center", zorder=8)
    f.canvas.draw()
    _kx = _t.get_window_extent().transformed(axes[0].transData.inverted()).x1
axes[0].text(0.13, 8.5, "%d trials at exactly 0" % N_ZERO, fontsize=6.2,
             color=NEUTRAL_GRAY, ha="left", va="center", zorder=8)

axes[1].text(1.15, 19.9,
             "Five doses (hollow) move the boundary to %.3f.\n"
             "%d of the %d trials outside the corpus are still outside it."
             % (FIELD_MAX, N_UNCOVERED_B, N_OUTSIDE),
             fontsize=6.5, color=INK, ha="left", va="top", linespacing=1.45,
             bbox=WBOX, zorder=8)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "BROAD magnetic-disturbance attitude corpus (Laidig 2021, "
                   "CC BY 4.0), all %d trials; the drawn corpus is the %d-trial "
                   "evaluation set broad-attitude-eval@v1-lab-subset"
                   % (N_FIELD, N_CORPUS),
        "version": "book/code/ch11 -> 11_notruth_metrics.npz, 11_dataset_manifest.npz",
        "license": "CC BY 4.0 (BROAD); nvmt code MIT",
        "cached_array": "book/figures/data/11_notruth_metrics.npz",
        "cache_key": "trials, trial_is_disturbed, "
                     "rung__r3_magnorm_gate_rate_selfref; membership from "
                     "11_dataset_manifest.npz v1_trials / v2_trials",
        "note": "A LABORATORY CORPUS STANDING IN FOR A FLEET: the 'field' "
                "distribution is the same corpus with its staged disturbances "
                "included, so it is a LOWER BOUND on a real corpus-to-field gap "
                "and never an estimate of one. THE CORPUS IS THE EVALUATION "
                "SET, BY MEMBERSHIP: v1_trials / v2_trials are now emitted, so "
                "the selector is a set test rather than the undisturbed-trial "
                "proxy an earlier draft had to use while the manifest published "
                "only the SHA-256 OF the sorted name list and never the list "
                "(that request is DISCHARGED). ONE ROW, NOT TWO DISTRIBUTIONS, "
                "because the corpus is a SUBSET of the field and drawing both "
                "would plot %d trials twice. NO KERNEL DENSITY: n is %d and %d, "
                "so it is one stacked dot per trial, dodged only when two "
                "markers would collide in POINTS on the page. BROKEN LOG X: the "
                "corpus tops out at %.6f and the field reaches %.3f, so a linear "
                "axis puts the whole corpus inside the first 0.08%% of the span; "
                "x is log from 1e-5 with exact zero in its own slot left of a "
                "drawn break, because %d trials sit at exactly zero and a log "
                "axis has no coordinate for them. THE GAP DOES NOT CLOSE in "
                "panel (b): five magnet doses move the boundary and %d field "
                "trials remain uncovered, asserted at draw time."
                % (N_CORPUS, N_CORPUS, N_FIELD, CORPUS_MAX, FIELD_MAX, N_ZERO,
                   N_UNCOVERED_B),
    },
    seed=None,
    params={
        "condition_key": "rung__r3_magnorm_gate_rate_selfref",
        "n_field": N_FIELD,
        "n_corpus": N_CORPUS,
        "corpus_definition_drawn": str(man["v1_key"]),
        "v1_key": str(man["v1_key"]),
        "v2_key": str(man["v2_key"]),
        "v1_n_trials": int(man["v1_n_trials"]),
        "v2_n_trials": int(man["v2_n_trials"]),
        "corpus_trials": sorted(V1),
        "corpus_max_rate": CORPUS_MAX,
        "field_max_rate": FIELD_MAX,
        "field_over_corpus_max_x": FIELD_MAX / CORPUS_MAX,
        "n_outside_corpus": N_OUTSIDE,
        "n_rate_exactly_zero": N_ZERO,
        "dose_trials": [t for t, d in zip(TRIALS, DOSE) if d],
        "n_uncovered_after_dose_collection": N_UNCOVERED_B,
        "uncovered_after_dose_collection": [t for t, c in zip(TRIALS, COVERED_B)
                                            if not c],
        "x_axis": "broken: exact 0 in its own slot, then log10 from 1e-5",
        "max_stack_height": int(N_STACK_MAX),
        "marker_pitch_pt": MS + 0.5,
    },
)
