"""Figure: how far ahead a roll-out is worth anything (fig:mp-horizon),
sec:mp-classical of the motion-prediction chapter.

REAL DATA. Reads the committed cache `book/figures/data/09p_horizon.npz`
(tracker-fed arms, MP-R17 reseed) and the derived bulk/tail cache
`09p_horizon_error.npz`. This script VISUALISES: every number on the page is a
cache scalar read by key. Nothing is recomputed, re-percentiled off a plotted
series, or eyeballed.

WHAT IT ARGUES. One question, asked four ways down each column, on the four
rungs of the horizon ladder:
  row 1  how far off was it            (displacement error, P50 with the P90 tail)
  row 2  what did it claim             (the arm's own reported sigma)
  row 3  was the claim honest          (radial coverage against its nominal level)
  row 4  how much harder is the tail   (per-metre degradation on the heading cut)
Rows 1 and 2 are read SIDE BY SIDE and never overlaid, per the chapter's figure
request as revised 2026-09-17d (MP-R9 item 3): an error curve and a sigma curve
sharing one axis invites the reader's eye to do the norm-over-norm division the
retired cache key did. Numerator and denominator are printed; their ratio is not.

THE HEADLINE THE DRAWING MUST NOT HIDE (MP-R18 item 2). On the pedestrian
corpus the tracker-fed constant-velocity roll-out BEATS the learned head at 1, 2
and 5 s; the head wins only at 0.5 s. Both arms are drawn at hero weight and
direct-labelled, and the one hand-placed annotation on the figure marks exactly
that crossing. A losing arm stays in print.

TWO ARMS ARE NOT PLOTTED, AND BOTH OMISSIONS ARE DELIBERATE:
  * `oracle_*` (MP-R17, restated by the request block): the truth-seeded twins
    are an ALTERNATIVE DIET, not a baseline. A second family of curves on one
    axis is an invitation to read them as an upper bound, which MP-R18 item 1
    shows is false on the pedestrian corpus anyway. The gap is a stated number
    in the prose, not a line here.
  * `stationary`: its error column is IDENTICAL to `hold` BY CONSTRUCTION (the
    cache's own how_to_read says so), so drawing it in row 1 would be two lines
    at the same coordinates. See the flag below, which is about rows 2 and 3.

⚠ `hold` IS DROPPED FROM ROWS 2 AND 3, AND THIS IS A CORRECTNESS CHOICE.
Its reported variance is the literal unit sentinel [1.0, 1.0] per axis at EVERY
horizon in BOTH corpora, with `diet: none` and `state_source: none` -- it is not
a modelled claim, it is a placeholder. Drawing a flat 1 m sigma in row 2 would
assert that the floor arm claims one metre of uncertainty at every horizon, and
row 3's coverage against that sentinel is an artefact of the placeholder rather
than a calibration finding. The script ASSERTS the sentinel rather than trusting
this comment. Row 1 keeps `hold`, where it is exactly what it says it is: the
floor a predictor must clear.
MP-R20 SETTLED THE COMPANION QUESTION: `stationary` IS now drawn in the sigma
and coverage rows, which is where it is the informative zero-motion arm. It
claims the smallest sigma of any arm on the page and then covers 0.05 of its own
90 percent ellipse on the pedestrian corpus and 0.00 on the car, which is the
cache's own "accuracy and calibration are separate failures" illustration
arriving on the page. `hold` stays out of those rows and stays alone in row 1.

ROW 4 TAKES BOTH ZERO-MOTION ARMS AS ITS REFERENCE, and that is arithmetic
rather than preference: the per-metre normaliser IS hold's error, and
stationary's error IS hold's error, so BOTH arms have a per-metre degradation of
identically 1.000 in both corpora. The script asserts it. Drawing either as a
flat series would lay a meaningless line exactly on top of the scaffold, so the
reference rule is labelled with both names instead. This is the one place the
MP-R20 wording ("add it to the per-metre tail row") is not followed literally,
and the reason is on the page rather than in a comment.

NO CROSS-CORPUS READING IS POSSIBLE BY CONSTRUCTION. The two columns carry
different populations, different truth grades and different units of difficulty
(arm_denotes, and the tail cache's three_populations note). They therefore get
INDEPENDENT y scales and are never bridged by a shared axis, a shared legend
entry or a connecting annotation. The carshift corpus is not plotted at all; it
is disclosed in the caption.

LAYOUT PLAN (elements / z-order / label anchors). ⚠ THIS BLOCK IS PART OF THE
FIGURE: a drawing change obliges a plan change in the same edit. It went stale
four times on this chapter before that was written down, and a plan that
promises a layout the code does not draw is worse than no plan, because the next
editor trusts it.

  2 columns x 4 rows. Column = corpus, row = question. Column headers sit in
  FIGURE space above the axes, not in the axes title slot, so they cannot
  collide with the row titles, which are left-aligned just above column 0's
  panel and name the row for both columns.

  IDENTITY IS CARRIED BY ONE FRAMELESS KEY, not by endpoint labels. Seven arms
  over four rows could not be direct-labelled: the classical rungs converge,
  which is itself the finding, so the labels collided exactly where the data is
  most interesting. DESIGN.md 3's escape applies. The key is three balanced rows
  of three at the foot of the figure (four columns orphaned CV alone on a third
  row) and it names the P90 encoding as its ninth entry.

  EVERY ARM CARRIES THREE CHANNELS: hue, dash and marker. Hue alone failed
  grayscale and colour-vision deficiency with five solid series. Marker size is
  one value (MS) everywhere, and z-order is 4 + (2.4 - lw), so a thin series is
  always drawn ABOVE a thick one and can never be buried under it.

  x: the horizon ladder on a log axis so the four rungs are not crushed at the
  left; ticks are the rung values. Row 4 spans only the two rungs the tail cache
  scores (2 s and 5 s).

  row 1  log y, ticks from the shared 1-2-5 ladder (on any panel spanning more
         than 2 decades only the decades are labelled, Vista3). On the PEDESTRIAN panel the
         floor is forced to 0.10 to reserve a clear strip under the whole bundle
         for the single hand-placed annotation, which therefore needs no leader:
         a leader to the head's 1 s point crossed three neighbouring curves. The
         floor was 0.16 until the per-arm markers were added, whose footprint is
         wider than the line the strip was originally measured against.
  row 2  log y, same ladder. `hold` is absent (unit-sentinel covariance).
  row 3  LINEAR, -0.055 to 1.12. The floor is below zero on purpose so the car's
         stationary coverage of exactly 0.000 reads as a value and not as the
         x-spine. Ticks 0 / 0.5 / 0.9; the nominal level is a dashed scaffold
         rule labelled once, on the pedestrian column only.
  row 3, CAR ONLY: five arms live inside a 0.015-wide band near 1.0, which is
         1.3 %% of the panel height, and z-order plus styles were not enough to
         separate them. That band is shaded on the panel and MAGNIFIED in an
         inset at axes-fraction [0.16, 0.13, 0.80, 0.42], parked in the panel's
         lower half, which is empty apart from stationary's row of zeros.
  row 4  log y about a reference at 1, ticks fixed at 0.6/1/2/4. BOTH zero-motion
         arms are absent as series and named ON the reference rule instead:
         their per-metre degradation is identically 1.000 because each one IS
         the per-metre normaliser.

  z-order: scaffold rules and the shaded band below the data; the inset above
  the panel it sits in; no label is placed over a curve anywhere.

  PRINT BUDGET, because this float has been resized three times: nothing is
  authored below 6.2 pt, the footer is TWO lines (at 6.2 pt the one-line form
  became the tight-bbox driver and pushed the include scale back under the
  floor), and the canvas is sized so the graphic plus its caption fit the text
  block as ONE box -- a caption edit by its owner can overflow this float.

Run:  python3 book/figures/09p_horizon.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/09p_horizon.py  (FAST caches -> scratch dir)
"""
import hashlib
import os
import tempfile
from pathlib import Path

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedFormatter, NullLocator

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       hero, context, scaffold)
from provenance import write_prov
import plotstyle

NAME = "09p_horizon"
ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
_SUF = "_fast" if ARM == "fast" else ""
if ARM == "fast":        # smoke render: never overwrite the book PDF or its sidecar
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
CACHE = DATA / f"09p_horizon{_SUF}.npz"
TAIL_CACHE = DATA / f"09p_horizon_error{_SUF}.npz"

d = np.load(CACHE, allow_pickle=True)
e = np.load(TAIL_CACHE, allow_pickle=True)

HK = ["0p5", "1p0", "2p0", "5p0"]
HS = np.array([0.5, 1.0, 2.0, 5.0])
assert np.allclose(np.asarray(d["horizons_s"], dtype=float), HS), "ladder moved"

SLATE, CORAL, TEAL, AMBER, SAGE = (WARM_PALETTE[0], WARM_PALETTE[1],
                                   WARM_PALETTE[2], WARM_PALETTE[3],
                                   WARM_PALETTE[4])

# One colour per arm, held across all four rows so the column reads as one
# system. The two learned arms share ONE hue and separate by dash, because they
# are the same family (arm_denotes) -- a new hue would invent a new category.
ARM_STYLE = {
    "hold":                     dict(color=NEUTRAL_GRAY, ls=(0, (5, 3)), lw=1.1,
                                     mk="", label="hold (error row)"),
    "stationary":               dict(color=NEUTRAL_GRAY, ls="-", lw=1.1,
                                     mk="P", label="stationary (claim rows)"),
    "cv":                       dict(color=CORAL,  ls="-", lw=2.3,
                                     mk="o", label="CV"),
    "ca":                       dict(color=SLATE,  ls=(0, (4, 1.6)), lw=1.2,
                                     mk="s", label="CA"),
    "singer":                   dict(color=SAGE,   ls=(0, (1, 1.5)), lw=1.4,
                                     mk="^", label="Singer"),
    "ct":                       dict(color=AMBER,  ls=(0, (5, 1.4, 1, 1.4)), lw=1.2,
                                     mk="D", label="turn"),
    "learned_head":             dict(color=TEAL,   ls="-", lw=2.3,
                                     mk="v", label="learned head"),
    "learned_head_carbackbone": dict(color=TEAL,   ls=(0, (4, 2)), lw=1.4,
                                     mk="x", label="learned head, car backbone"),
}
MS = 2.8                      # one marker size for every arm, every row
COV_ZOOM = (0.855, 1.012)     # the car coverage crowd, magnified in an inset

# TWO ROSTERS, because the two zero-motion arms are informative in different
# rows (MP-R20). `hold` is the FLOOR and belongs in the error row; `stationary`
# has the identical error column by construction, so it would be a second line
# at the same coordinates there -- but it is the arm that actually CLAIMS a
# covariance for zero motion, so it is the one that belongs in the claim rows,
# where `hold` only ever had a unit sentinel.
PED_ERROR_ARMS = ["hold", "cv", "ca", "singer", "ct", "learned_head"]
CAR_ERROR_ARMS = PED_ERROR_ARMS + ["learned_head_carbackbone"]
PED_CLAIM_ARMS = ["stationary", "cv", "ca", "singer", "ct", "learned_head"]
CAR_CLAIM_ARMS = PED_CLAIM_ARMS + ["learned_head_carbackbone"]
KEY_ARMS = ["hold", "stationary", "cv", "ca", "singer", "ct",
            "learned_head", "learned_head_carbackbone"]
COLUMNS = [("ped", "pedestrian", PED_ERROR_ARMS, PED_CLAIM_ARMS),
           ("car", "car", CAR_ERROR_ARMS, CAR_CLAIM_ARMS)]


_LADDER = [0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]


def _ladder_ticks(ax):
    """A 1-2-5 y ladder. matplotlib's log locator gave the pedestrian error
    panel a single labelled tick across 0.16-7 m while the car panel labelled
    four decades, so the two columns could not be read at the same effort."""
    lo, hi = ax.get_ylim()
    t = [v for v in _LADDER if lo <= v <= hi]
    ax.set_yticks(t)
    # Vista3: on a panel spanning more than ~2 decades the full 1-2-5 labels stack
    # into each other (100/50, 10/5, 1/0.5 ...). There, only DECADES are labelled;
    # 2 and 5 stay as unlabelled ticks so the ladder still reads.
    decade = lambda v: np.isclose(np.log10(v), np.round(np.log10(v)))
    wide = np.log10(hi / lo) > 2.0
    ax.yaxis.set_major_formatter(FixedFormatter(
        [("%g" % v) if (not wide or decade(v)) else "" for v in t]))
    ax.yaxis.set_minor_locator(NullLocator())


def sc(key):
    """One cache scalar, by key. The only way a number reaches this figure."""
    return float(d[key])


def series(corpus, arm, kind):
    return np.array([sc(f"{corpus}_{arm}__{kind}") for _ in [0]] ) if False else \
        np.array([sc(f"{corpus}_{arm}__{kind.format(h=h)}") for h in HK])


# ---------------------------------------------------------------- assertions
# One per caption claim, plus the two that justify what is NOT drawn.
ped_cv = series("ped", "cv", "fde_h{h}s__p50_m")
ped_head = series("ped", "learned_head", "fde_h{h}s__p50_m")
# CAPTION-CLAIM asserts bind on the FULL arm. The FAST smoke caches (a small
# sample) have never carried these claims (checked 2026-09-22 against the caches
# before and after the RW2-R7 re-emit: identical, and failing), so the fast arm
# renders with a warning instead. Structural identities below bind on BOTH arms.
def claim(ok, msg):
    if ARM == "full":
        assert ok, msg
    elif not ok:
        print(f"WARNING ({ARM} arm, smoke only): caption claim not carried: {msg}")


claim(ped_head[0] < ped_cv[0], "caption: the head wins at 0.5 s")
claim(np.all(ped_cv[1:] < ped_head[1:]), "caption: CV beats the head at 1, 2 and 5 s")

for corpus in ("ped", "car"):
    v = np.array([d[f"{corpus}_hold__envelope_h{h}s__var_per_axis"] for h in HK])
    assert np.allclose(v, 1.0), (
        f"{corpus}_hold's reported variance is no longer the unit sentinel this "
        "script drops from the claim and coverage rows -- re-read arm_denotes")

car_classical = np.array([series("car", a, "fde_h{h}s__p50_m")
                          for a in ("cv", "ca", "singer", "ct")])
car_learned = np.array([series("car", a, "fde_h{h}s__p50_m")
                        for a in ("learned_head", "learned_head_carbackbone")])
claim(np.all(car_classical.max(axis=0) < car_learned.min(axis=0)),
      "caption: on the car every classical rung beats both learned arms at every rung")

for corpus, _, arms, _c in COLUMNS:                 # one population per corpus
    ns = {int(d[f"{corpus}_{a}__fde_h1p0s__n"]) for a in arms}
    assert len(ns) == 1, f"{corpus}: arms are scored on different populations {ns}"
N_PED = int(d["ped_cv__fde_h1p0s__n"])
N_CAR = int(d["car_cv__fde_h1p0s__n"])

for corpus in ("ped", "car"):
    # justifies keeping `stationary` OUT of the error row: identical by construction
    for h in HK:
        assert (sc(f"{corpus}_stationary__fde_h{h}s__p50_m")
                == sc(f"{corpus}_hold__fde_h{h}s__p50_m")), (
            f"{corpus}: stationary's error column is no longer identical to hold's, "
            "so it now belongs in the error row too")
    # and justifies how row 4 treats it: its per-metre degradation is the
    # reference itself, because its error IS hold's and hold's error IS the
    # per-metre normaliser. Drawn as a named reference, not as a flat series.
    for h in ("2p0", "5p0"):
        assert np.isclose(
            float(e[f"tail_cut_by__heading__{corpus}_stationary__h{h}s"
                    "__degradation_per_m_x"]), 1.0), (
            f"{corpus}: stationary's per-metre tail degradation is no longer "
            "identically 1, so row 4 must plot it as a series")

TAIL_DECILE = float(e["tail_decile"])
for corpus in ("ped", "car"):                        # row 4's reference is exact
    for h in ("2p0", "5p0"):
        assert np.isclose(
            float(e[f"tail_cut_by__heading__{corpus}_hold__h{h}s__degradation_per_m_x"]),
            1.0), "hold's per-metre degradation is the reference and must be 1"

# ------------------------------------------------------------------- drawing
# SIZE IS A PRINT CONSTRAINT, not a preference: 5.5 in is one \linewidth at this
# book's measure, so the figure renders at scale 1 and its 6.6 pt type stays
# 6.6 pt on the page. An earlier 7.1 in draft scaled to 0.82 and put every label
# under the 6 pt floor. NOTHING here is authored below 6.2 pt, which keeps
# every class clear of the floor at the 0.96 include this float needs.
# HEIGHT is the other print constraint: at 6.75 in the
# float overflowed the text block by 61 pt once its caption was set, so the
# canvas is 6.15 in and the caption was cut to eight lines.
f, AX = fig(4, 2, figsize=(5.5, 5.74),
            gridspec_kw=dict(height_ratios=[1.30, 1.0, 1.0, 1.0],
                             hspace=0.38, wspace=0.34))

COL_HEADER = []
ROW_TITLE = ["how far off it was",
             "what it claimed",
             "was the claim honest",
             "how much harder the turning tail is"]

# ONE key for eight panels. Seven arms across four rows cannot be direct-labelled
# at the right endpoint without collision -- the classical rungs converge, which
# is itself the finding -- so DESIGN.md 3's escape applies: an ENCODING KEY,
# frameless, stated once, with the ink ramp still carrying hero versus context.
key_handles, key_labels = [], []
for arm in KEY_ARMS:
    st = ARM_STYLE[arm]
    key_handles.append(Line2D([], [], color=st["color"], ls=st["ls"],
                              lw=st["lw"], solid_capstyle="round"))
    key_labels.append(st["label"].replace("\n", " "))
key_handles.append(Line2D([], [], color=NEUTRAL_GRAY, ls=(0, (1, 1.6)), lw=0.7))
key_labels.append("P90 (the tail), row 1")

for col, (corpus, corpus_name, arms, claim_arms) in enumerate(COLUMNS):
    a_err, a_sig, a_cov, a_tail = (AX[0][col], AX[1][col], AX[2][col], AX[3][col])
    n = N_PED if corpus == "ped" else N_CAR

    # --- row 1: the error, P50 solid with the P90 tail as a thin companion ---
    for arm in arms:
        st = ARM_STYLE[arm]
        p50 = series(corpus, arm, "fde_h{h}s__p50_m")
        p90 = series(corpus, arm, "fde_h{h}s__p90_m")
        a_err.plot(HS, p50, color=st["color"], ls=st["ls"], lw=st["lw"],
                   marker=st["mk"], ms=MS, solid_capstyle="round",
                   zorder=4 + (2.4 - st["lw"]))
        a_err.plot(HS, p90, color=st["color"], ls=(0, (1, 1.6)), lw=0.7,
                   alpha=0.7, zorder=3)
    a_err.set_yscale("log")
    if col == 0:
        # open a clear strip UNDER the whole bundle so the one annotation can
        # sit directly beneath the crossing it describes with NO leader. A
        # leader to the head's 1 s point crossed three neighbouring curves,
        # because that point sits inside the dense classical bundle. Floor is
        # 0.10, not 0.16: at 0.16 the per-arm markers added for the CVD fix
        # landed in the strip at the 1 s rung.
        a_err.set_ylim(0.10, a_err.get_ylim()[1])
    _ladder_ticks(a_err)
    a_err.set_ylabel("displacement\nerror (m)", fontsize=7.0, linespacing=1.25)

    # --- row 2: what each arm claimed, never on row 1's axis -----------------
    for arm in claim_arms:
        st = ARM_STYLE[arm]
        a_sig.plot(HS, series(corpus, arm, "sigma_mean_h{h}s__m"),
                   color=st["color"], ls=st["ls"], lw=max(st["lw"] * 0.8, 1.0),
                   marker=st["mk"], ms=MS, zorder=4 + (2.4 - st["lw"]))
    a_sig.set_yscale("log")
    _ladder_ticks(a_sig)
    a_sig.set_ylabel("reported\n$\\sigma$ (m)", fontsize=7.0, linespacing=1.25)

    # --- row 3: coverage against its nominal level ---------------------------
    a_cov.axhline(0.90, **scaffold(lw=0.9, ls="--", alpha=0.9))
    if col == 0:      # one scaffold label per figure, on the clear column
        a_cov.annotate("nominal", xy=(0.44, 0.90), xytext=(0, 2.4),
                       textcoords="offset points", fontsize=6.2,
                       color=NEUTRAL_GRAY, ha="left", va="bottom")
    for arm in claim_arms:
        st = ARM_STYLE[arm]
        a_cov.plot(HS, series(corpus, arm, "coverage_radial_2dof_h{h}s__at90"),
                   color=st["color"], ls=st["ls"], lw=max(st["lw"] * 0.8, 1.0),
                   marker=st["mk"], ms=MS, zorder=4 + (2.4 - st["lw"]))
    a_cov.set_ylim(-0.055, 1.12)
    if corpus == "car":
        # FIVE arms live inside a 0.015-wide band here (ca 0.985-1.000, ct
        # 0.994-0.997, car backbone 1.000), which is 1.3 %% of the panel height:
        # distinct dashes and markers were not enough and `ca` stayed buried
        # (Vista gate). The band gets its own zoom, parked in the lower half of
        # the panel, which is empty apart from stationary's row of zeros.
        a_cov.axhspan(COV_ZOOM[0], COV_ZOOM[1], color=NEUTRAL_GRAY, alpha=0.09,
                      lw=0, zorder=1)
        axz = a_cov.inset_axes([0.16, 0.13, 0.80, 0.42])
        axz.axhline(0.90, color=NEUTRAL_GRAY, lw=0.6, ls="--", alpha=0.85,
                    zorder=1)
        for arm in claim_arms:
            st = ARM_STYLE[arm]
            axz.plot(HS, series(corpus, arm,
                                "coverage_radial_2dof_h{h}s__at90"),
                     color=st["color"], ls=st["ls"],
                     lw=max(st["lw"] * 0.8, 1.0), marker=st["mk"], ms=MS,
                     zorder=4 + (2.4 - st["lw"]))
        axz.set_xscale("log")
        axz.set_xlim(0.42, 6.0)
        axz.set_ylim(*COV_ZOOM)
        axz.set_xticks([])
        axz.set_yticks([0.9, 1.0])
        axz.yaxis.set_major_formatter(FixedFormatter(["0.9", "1"]))
        axz.tick_params(labelsize=6.2, length=1.6, pad=1.2)
        axz.grid(False)
        for sp in axz.spines.values():
            sp.set_edgecolor(NEUTRAL_GRAY)
            sp.set_linewidth(0.4)
        axz.set_title("the shaded band, magnified", fontsize=6.2,
                      color=NEUTRAL_GRAY, pad=1.6)
    a_cov.set_yticks([0, 0.5, 0.9])
    a_cov.set_yticklabels(["0", "0.5", "0.9"])
    a_cov.set_ylabel("inside its own\n90\\,\\% ellipse", fontsize=7.0,
                     linespacing=1.25)

    # --- row 4: the turning tail, per metre travelled ------------------------
    a_tail.axhline(1.0, **scaffold(lw=0.9, ls="--", alpha=0.9))
    if col == 0:      # ped is the column with clear air under the reference
        a_tail.annotate("hold and stationary, by construction", xy=(1.78, 1.0),
                        xytext=(0, -3.0), textcoords="offset points",
                        fontsize=6.2, color=NEUTRAL_GRAY, ha="left", va="top")
    for arm in claim_arms:
        if arm == "stationary":
            continue        # identically 1 (asserted): it IS the reference line
        st = ARM_STYLE[arm]
        vals = [float(e[f"tail_cut_by__heading__{corpus}_{arm}__h{h}s"
                       "__degradation_per_m_x"]) for h in ("2p0", "5p0")]
        a_tail.plot([2.0, 5.0], vals, color=st["color"], ls=st["ls"],
                    lw=max(st["lw"] * 0.8, 1.0), marker=st["mk"], ms=MS,
                    zorder=4 + (2.4 - st["lw"]))
    a_tail.set_yscale("log")
    a_tail.set_yticks([0.6, 1, 2, 4])
    a_tail.yaxis.set_major_formatter(FixedFormatter(["0.6", "1", "2", "4"]))
    a_tail.yaxis.set_minor_locator(NullLocator())
    a_tail.set_ylim(0.55, 4.6)
    a_tail.set_ylabel("tail $\\div$ bulk,\nper metre", fontsize=7.0,
                      linespacing=1.25)
    a_tail.set_xlabel("horizon (s)", fontsize=7.4)

    for ax in (a_err, a_sig, a_cov, a_tail):
        ax.set_xscale("log")
        ax.set_xticks(HS)
        ax.xaxis.set_major_formatter(FixedFormatter(["0.5", "1", "2", "5"]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.tick_params(labelsize=6.6)
        ax.grid(False)
        ax.grid(axis="y", alpha=0.18, lw=0.35)
        ax.set_xlim(0.42, 6.0)
    a_tail.set_xlim(1.75, 5.9)
    a_tail.set_xticks([2.0, 5.0])
    a_tail.xaxis.set_major_formatter(FixedFormatter(["2", "5"]))

    COL_HEADER.append((corpus_name, n))

for r, t in enumerate(ROW_TITLE):
    AX[r][0].text(0.0, 1.045, t, transform=AX[r][0].transAxes, fontsize=7.2,
                  color=INK, ha="left", va="bottom", fontweight="bold")
# column headers live ABOVE the row titles, in figure space, so the two label
# systems cannot collide in the axes title slot (they did at first draft)
for col, (corpus_name, n) in enumerate(COL_HEADER):
    x = AX[0][col].get_position().x0 + AX[0][col].get_position().width / 2
    f.text(x, 0.982, f"{corpus_name}\\quad{{\\footnotesize $n={n}$}}",
           fontsize=8.4, color=INK, ha="center", va="bottom")

# the ONE hand-placed annotation: the headline reversal, on the panel that shows it
AX[0][0].text(0.035, 0.030,
              "median: the head wins at half a second,\nand loses at every rung after",
              transform=AX[0][0].transAxes, fontsize=6.3, color=INK,
              ha="left", va="bottom", zorder=9, linespacing=1.3)

f.legend(key_handles, key_labels, loc="lower center", ncol=3, frameon=False,
         fontsize=6.4, handlelength=2.1, columnspacing=1.5, handletextpad=0.5,
         bbox_to_anchor=(0.5, 0.030))
f.text(0.5, 0.004,
       "the reference is not exact truth in either corpus;\n"
       "the columns are different populations and no number crosses between them",
       linespacing=1.3,
       fontsize=6.2, color=NEUTRAL_GRAY, ha="center", va="bottom")
f.subplots_adjust(top=0.928, bottom=0.190, left=0.128, right=0.985)

save(f, NAME)

if ARM == "full":
  write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "note": "REAL. Reads the committed caches book/figures/data/09p_horizon.npz "
                "(tracker-fed bare arms after the MP-R17 reseed) and "
                "09p_horizon_error.npz (derived bulk/tail split on the heading "
                "cut). Pedestrian corpus ULISS, car corpus comma2k19; the "
                "carshift corpus is NOT plotted and is disclosed in the caption. "
                "Every plotted value is a cache scalar read by key; no quantity "
                "is recomputed here. Arms drawn: hold, cv, ca, singer, ct, "
                "learned_head, plus learned_head_carbackbone on the car column. "
                "oracle_* arms are NOT drawn (MP-R17/R18: an alternative diet, "
                "stated as a number in prose). stationary is not drawn in row 1 "
                "because its error column is identical to hold's by construction. "
                "hold is dropped from rows 2, 3 and 4: its reported variance is "
                "the literal unit sentinel (asserted in the script) rather than a "
                "modelled claim, and its per-metre tail degradation is 1.000 by "
                "construction because it IS the per-metre normaliser.",
        "cache": "book/figures/data/09p_horizon.npz",
        "cache_sha256": hashlib.sha256(Path(CACHE).read_bytes()).hexdigest(),
        "tail_cache": "book/figures/data/09p_horizon_error.npz",
        "tail_cache_sha256": hashlib.sha256(Path(TAIL_CACHE).read_bytes()).hexdigest(),
        "head_checkpoints": str(d["ped_head_checkpoints"]) if "ped_head_checkpoints" in d.files else str(d["car__head_checkpoints"]),
    },
    seed=None,
    params={
        "horizons_s": HS.tolist(),
        "rows": ROW_TITLE,
        "n_forecasts": {"pedestrian": N_PED, "car": N_CAR},
        "tail_decile": TAIL_DECILE,
        "headline": "pedestrian: the learned head wins at 0.5 s only; tracker-fed "
                    "CV beats it at 1, 2 and 5 s (MP-R18 item 2). Asserted.",
        "not_drawn": ["oracle_* (alternative diet, MP-R17/R18)",
                      "carshift corpus (disclosed in caption only)",
                      "stationary in row 1 (error identical to hold by "
                      "construction; asserted)",
                      "hold in rows 2/3/4 (unit-sentinel covariance, asserted)",
                      "stationary in row 4 (per-metre degradation identically "
                      "1.000, asserted: its error IS hold's and hold's error IS "
                      "the per-metre normaliser, so it is the reference line "
                      "rather than a series, and the reference is labelled with "
                      "both arm names)"],
        "mp_r20": "stationary ADDED to the sigma and coverage rows, which is where "
                  "it is the informative zero-motion arm: it claims the smallest "
                  "sigma of any arm and covers 0.05 (pedestrian) and 0.00 (car) of "
                  "its own 90 percent ellipse. hold remains excluded from those "
                  "rows and remains alone in the error row. The row split itself "
                  "was upheld.",
        "no_cross_corpus_axis": True,
    },
)
