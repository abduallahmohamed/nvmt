"""fig:tc-case-study -- tight against loose on one raw-measurement stream
(sec:tc-case-study, the chapter's end-to-end worked result).

VISUALIZE-ONLY. Reads `book/figures/data/09_partial_visibility.npz` (Cody's
tight/loose comparison over Sable's SYNTHETIC `tc_urban_drive` scenario, seed
20260729). SYNTHETIC with exact injected truth -- the caption must disclose it,
and does.

SAME DIET, WHICH IS THE POINT (playbook section 7). Both arms consume the SAME
epochs of the SAME run: the loose arm through the position solution computed
from those epochs, the tight arm through the per-satellite pseudoranges behind
it. The cache scores every per-segment row on the SAME instants for all arms
(its own `span` says so), so the comparison is between architectures rather than
between diets.

THE THIRD ARM: DELIBERATELY ABSENT, THEN RULED IN. Kept as a record rather than
deleted, because the reasoning on both sides is the useful part.
  ABSENT (first drawing): the cache's own how_to_read forbids the reading a
  three-arm panel invites -- "do not quote a loose-vs-tight gap as evidence
  about sub-four measurements: it contains the gate, the clock state and the
  interface as well" -- so this was drawn as the ARCHITECTURE comparison only.
  CORRECTED (FigC9b): the claim that the sub-four effect "stays with
  fig:tc-partial" was false. That figure draws the covariance geometry of ONE
  epoch and carries no control arm, so NO figure in the chapter drew
  `tight_four_plus`, and the section's strongest published result was prose-only.
  RULED IN (KalmanC9, ruling (a), 2026-07-29): the third arm is DRAWN. His
  decisive argument was not that the result deserves a picture but that a
  TWO-ARM figure actively steers the reader into the misattribution the cache
  forbids -- the ban was on reading a loose-vs-tight GAP as sub-four evidence,
  and the control arm is precisely what makes that unnecessary. The banned
  inference is RESCOPED, not dropped: the two comparisons now on the page are
  tight against loose (architecture, at an equal diet) and tight against the
  control (diet, at an equal architecture), and neither is the forbidden one.

THE ALONG/CROSS SPLIT WAS REQUESTED, NOT DERIVED, AND HAS LANDED. The FIGREQ
and the caption both require metrics "along-track and cross-track separately",
and sec:ot-metrics defines those as track-RELATIVE. No cache carried the
decomposition when this figure was first drawn, and deriving it here would have
meant inventing a direction-of-travel convention and a speed floor -- choices
belonging to the metric's owner, not to a figure script. CodyC9 emitted the keys
with all three conventions recorded in the cache's own definitions; panels (b)
and (c) now draw them. The ladders come from the (5,) full-inertial-rate keys,
never from the (600,) plotting decimation, and the rotation is asserted per
sample rather than on the percentile rows.

WHAT IT ARGUES (one thing): the two architectures are indistinguishable under an
open sky and separate by an order of magnitude as the sky closes -- while the full position-NEES panel reports a separate descriptive diagnostic.

LAYOUT PLAN
  (a) the whole 600 s run on a log error axis. Per arm, the horizontal error
      solid and the filter's OWN reported horizontal one-sigma dashed in the
      same hue, so the question "does the reported uncertainty follow the real
      error" is answerable by eye. The scenario's own visibility segments are
      shaded and named with their satellite counts, so the reader sees the sky
      closing rather than being told about it.
  (b) the metrics ladder, per segment, reusing the house benchmark encoding
      (P50 dot, P50-to-P90 bar, max tick) so it reads like fig:af-benchmark and
      fig:ot-benchmark. Log axis, both arms per segment, direct row labels.

Warm palette roles (chapter-wide): slate = the tight filter, gray = the loose
arm, coral = the stretch where no standalone solution exists, ink = notes.

DOMAIN SIGN-OFF OWED: Kalman (same-diet claim, the consistency reading).

Run:  python3 figures/09_case_study.py
"""
import hashlib
import numpy as np
import matplotlib.pyplot as plt

from plotstyle import DATA, save, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, leader, tint
from provenance import write_prov

NAME = "09_case_study"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE
z = np.load(DATA / "09_partial_visibility.npz", allow_pickle=True)

t = np.asarray(z["epoch_t_s"])
err_t, err_l = np.asarray(z["err_tight_m"]), np.asarray(z["err_loose_m"])
sig_t = np.hypot(np.asarray(z["tight_sigma_n_m"]), np.asarray(z["tight_sigma_e_m"]))
sig_l = np.hypot(np.asarray(z["loose_sigma_n_m"]), np.asarray(z["loose_sigma_e_m"]))
err_c = np.asarray(z["err_tight_four_plus_m"])       # the sub-four CONTROL
seg_t0, seg_t1 = np.asarray(z["seg_t0_s"]), np.asarray(z["seg_t1_s"])
seg_pol, seg_n = np.asarray(z["seg_policy"]), np.asarray(z["seg_n_sats_median"])
n_vis = np.asarray(z["epoch_n_visible"])

P50_T, P90_T, MAX_T = (np.asarray(z[f"tight_{k}_m"]) for k in ("p50", "p90", "max"))
P50_L, P90_L, MAX_L = (np.asarray(z[f"loose_{k}_m"]) for k in ("p50", "p90", "max"))

# The along/cross split, landed by CodyC9 on request. LADDERS come from the (5,)
# keys, computed at FULL inertial rate over each segment; the (600,) series are
# the 1 Hz plotting decimation of the same arrays and must NEVER build a ladder
# (the cache's own `along_cross_ladder_span` says so).
LAD = {(arm, comp): tuple(np.asarray(z[f"{arm}_{comp}_{q}_m"]) for q in ("p50", "p90", "max"))
       for arm in ("tight", "loose") for comp in ("along", "cross")}
SER = {(arm, comp): np.asarray(z[f"err_{arm}_{comp}_m"])
       for arm in ("tight", "loose") for comp in ("along", "cross")}
# The per-segment consistency statistic, added on KalmanC9's ruling. His caption
# quotes the `headline__*_by_segment` forms, so those are the ones read here.
CONS = {arm: np.asarray(z[f"headline__consistency_{arm}_by_segment"])
        for arm in ("tight", "loose")}
CONS_REF = float(z["headline__chi2_3dof_median_reference"])
for _a in ("tight", "loose"):
    assert np.allclose(CONS[_a], np.asarray(z[f"consistency_{_a}"])), \
        f"the {_a} arm's headline consistency row no longer matches its own series"
# the three things the caption asserts, checked against the cache before drawing
assert CONS["tight"][0] < CONS_REF and CONS["loose"][0] < CONS_REF, \
    "the first-segment medians no longer lie below the nominal reference"
assert CONS["tight"][-1] > CONS_REF and CONS["loose"][-1] > CONS_REF, \
    "the final-segment medians no longer lie above the nominal reference"
assert (CONS["loose"][1:] > CONS["tight"][1:]).all(), \
    "the loose diagnostic median is no longer larger after the first segment"

N_EXCLUDED = int(z["headline__track_split_n_samples_excluded_by_floor"])
CH6_AGREE = float(z["headline__along_cross_agreement_with_ch6_p50_m"])

# The rotation itself, checked PER SAMPLE. Percentiles do not add in quadrature,
# so this identity belongs on the series and nowhere near the ladder rows.
for _arm, _h in (("tight", err_t), ("loose", err_l)):
    assert np.allclose(np.hypot(SER[(_arm, "along")], SER[(_arm, "cross")]), _h, atol=1e-9), \
        f"the {_arm} arm's along/cross split no longer reconstructs its horizontal error"
assert CH6_AGREE < 1e-9, "the track-relative heading no longer agrees with Ch6's canon"
assert N_EXCLUDED == 0, \
    "the speed floor now excludes samples; the figure must state the surviving population"

OPEN_T = float(z["headline__open_sky_tight_p50_m"])
OPEN_L = float(z["headline__open_sky_loose_p50_m"])
TWO_T = float(z["headline__two_sat_tight_p50_m"])
TWO_L = float(z["headline__two_sat_loose_p50_m"])

# the shape the figure asserts, checked against the cache rather than the render
assert abs(P50_T[0] - OPEN_T) < 1e-6 and abs(P50_L[0] - OPEN_L) < 1e-6, \
    "the open-sky segment is no longer the segment the headline keys describe"
assert P50_T[0] / P50_L[0] > 0.9, "the two arms no longer agree under an open sky"
assert (P50_L[1:4] > P50_T[1:4]).all(), \
    "the loose arm no longer loses through every degraded segment"
assert np.all(np.diff(seg_t0) > 0) and len(seg_t0) == 5, "the segment grid moved"

# THE CONTROL ARM (KalmanC9's ruling (a), 2026-07-29). Two facts carry the
# drawing and both are asserted, not eyeballed:
#  (i) before the sky first closes the control IS the tight filter -- they differ
#      only in whether sub-four epochs are used and there are none, so the
#      agreement is BY CONSTRUCTION and exact. That is what lets tight be painted
#      over it without hiding anything the reader is owed.
#  (ii) at the last instant inside a sub-four window it has joined the loose arm,
#      which is the attribution the whole third trace exists to make.
FIRST_SUB4_T = float(seg_t0[seg_n < 4][0])   # the sky's first close, from the cache
_pre = t < FIRST_SUB4_T
assert np.array_equal(err_c[_pre], err_t[_pre]), \
    "the control no longer equals the tight arm before the first sub-four epoch; " \
    "the by-construction overlap the caption asserts is gone"
LAST_SUB4_T = float(z["headline__last_sub_four_instant_s"])
AT_T = float(z["headline__at_last_sub_four_instant_tight_m"])
AT_C = float(z["headline__at_last_sub_four_instant_tight_four_plus_m"])
AT_L = float(z["headline__at_last_sub_four_instant_loose_m"])
assert AT_C > 5 * AT_T and abs(AT_C / AT_L - 1.0) < 0.05, \
    "the control no longer diverges from tight and joins loose at the last sub-four instant"

SEG_LABEL = {"all": "open sky", "canyon": "canyon", "outage": "outage"}

# FIT REPAIR (Fig, 2026-07-29). The six-line footer below used to overrun the
# canvas, and with savefig.bbox="tight" an overrunning text grows the bbox: the
# emitted PDF was 420.1 pt wide against a 376 pt include (0.95\linewidth), so
# everything scaled to 0.895 and the 6.15-6.4 pt type landed at 5.5-5.7 pt on
# the page, under the 6 pt floor. The footer is now two lines that fit inside
# the canvas, and the figure is shorter by the four lines that went.
# HEIGHT REPAIR (Fig, 2026-08-22): the float overran its page by 8.34 pt at
# 09:3581 -- the book's last remaining float warning -- against a caption that is
# the section owner's and is not mine to shorten. So the pt come out of the
# CANVAS: 4.52 -> 4.36 in, and hspace 0.52 -> 0.40 so the two panel rows keep
# their proportions rather than absorbing the whole cut. THE WIDTH IS UNTOUCHED,
# and width is the only thing that sets type size on the page: body min type is
# 6.42 pt before and after. Nothing in the footer was cut -- it is Kalman's short
# form plus Sable's constraint (d), it is already wrapped to its minimum four
# lines at 6.4 pt on this measure, and re-wrapping it saves no line.
f = plt.figure(figsize=(5.15, 4.36))
gs = f.add_gridspec(2, 3, height_ratios=[1.0, 0.92], hspace=0.40, wspace=0.10,
                    width_ratios=[1.0, 1.0, 0.72],
                    left=0.175, right=0.975, bottom=0.258, top=0.962)
axA = f.add_subplot(gs[0, :])
axB = f.add_subplot(gs[1, 0])                 # along-track
axC = f.add_subplot(gs[1, 1], sharey=axB)     # cross-track, SAME x limits as (b)
axD = f.add_subplot(gs[1, 2], sharey=axB)     # consistency -- a DIFFERENT quantity
FS = 6.8

# ═════ (a) the run ══════════════════════════════════════════════════════════
for k in range(len(seg_t0)):
    if seg_pol[k] != "all":
        axA.axvspan(seg_t0[k], seg_t1[k], color=tint(CORAL, 0.93 if seg_pol[k] == "canyon" else 0.86),
                    lw=0, zorder=0)
# Reported sigma is DOTTED, not dashed: the control arm now needs dashed, and a
# figure cannot spend one line style on two meanings.
axA.plot(t, sig_l, color=NEUTRAL_GRAY, lw=0.9, ls=(0, (1.2, 1.8)), alpha=0.9, zorder=3)
axA.plot(t, sig_t, color=SLATE, lw=0.9, ls=(0, (1.2, 1.8)), alpha=0.9, zorder=4)
axA.plot(t, err_l, color=NEUTRAL_GRAY, lw=1.35, zorder=5)
# The control sits BETWEEN loose and tight in z, and is dashed. It coincides with
# something everywhere by construction -- tight until the sky closes, loose after
# -- so a solid line would simply erase whichever arm it is sitting on. Dashed,
# it rides visibly on top and the line beneath still reads. Painted under tight,
# it is invisible before the first sub-four epoch, where the two are identical to
# the last bit, and emerges exactly where the sky closes.
axA.plot(t, err_c, color=SAGE, lw=1.4, ls=(0, (3.4, 3.0)), zorder=5.5)
axA.plot(t, err_t, color=SLATE, lw=1.9, zorder=6)
axA.set_yscale("log")
axA.set_xlim(0, 600)
# headroom for the segment labels: at 4.5e3 the "canyon, 2 sats" label hung down
# into the loose arm's 1302 m peak.
axA.set_ylim(0.25, 8.0e3)
axA.set_xticks([0, 120, 240, 360, 480, 600])
axA.grid(False)
axA.tick_params(labelsize=6.4)
axA.set_xlabel("time (s)", fontsize=7.3)
axA.set_ylabel("horizontal error (m)", fontsize=7.3)

for k in range(len(seg_t0)):
    axA.text(0.5 * (seg_t0[k] + seg_t1[k]), 6.0e3,
             f"{SEG_LABEL[str(seg_pol[k])]}\n{int(seg_n[k])} sat" + ("s" if seg_n[k] != 1 else ""),
             fontsize=6.3, color=NEUTRAL_GRAY, ha="center", va="top", zorder=8)

# INSIDE the axes: at x = 612 these sat outside xlim and grew the tight bbox,
# which scaled the whole figure below the 6 pt type floor on the page.
# MOVED (Fig, 2026-07-29) out of the 480-600 s tail, where the two arms cross
# each other repeatedly at about 2 m and a label above the tangle cannot say
# which curve it names. They now sit at the end of the three-satellite canyon,
# the first place the arms are cleanly separated (about 34 m against 121 m),
# each in the clear band on its own side of its own curve.
# Each label names the ARM, i.e. the solid error curve AND its own dashed sigma
# together, so it is parked in the clear band OUTSIDE that pair rather than
# between the two -- at 9.5 m the "tight" label sat directly on its own dashed
# sigma line, which is the label-on-a-line ban.
# A KEY, replacing the direct labels this figure used to carry, and the swap is
# forced rather than stylistic. Direct labels need their curve to be locally
# unambiguous, and the control coincides with SOMETHING everywhere by
# construction -- so the old "loose" label at t = 352 now sits on two lines at
# once, and the old note read "dashed: reported sigma" when dashed is now the
# control. Four entries, hand-built, frameless, in the clear band above the
# open-sky traces and left of the canyon shading.
_KEY = [("tight", SLATE, "-", 1.9),
        ("control (sub-four denied)", SAGE, (0, (3.4, 3.0)), 1.4),
        ("loose", NEUTRAL_GRAY, "-", 1.35),
        ("reported $1\\sigma$ (tight, loose)", NEUTRAL_GRAY, (0, (1.2, 1.8)), 0.9)]
# "each arm" would have been a THIRD claim the drawing does not make: the
# control's sigma is not plotted, because a sixth line in the densest band buys
# nothing the control's ERROR does not already say. The key names what is drawn.
for _i, (_lab, _col, _ls, _lw) in enumerate(_KEY):
    _y = 0.72 - _i * 0.076
    axA.plot([0.035, 0.088], [_y, _y], transform=axA.transAxes, color=_col,
             ls=_ls, lw=_lw, zorder=9, clip_on=False)
    axA.text(0.100, _y, _lab, transform=axA.transAxes, fontsize=FS, color=INK,
             ha="left", va="center", zorder=9)

# top-left: the bottom-right corner is where the "tight" series label lands.
axA.text(0.030, 0.952, "(a)", transform=axA.transAxes, fontsize=7.6, color=INK,
         ha="left", va="top")

# ═════ (b)/(c) the split, small multiples on ONE shared scale ═══════════════
# Two ladders, not one, because the caption promises along-track and cross-track
# SEPARATELY -- and on a SHARED x scale, because a per-panel scale would hide the
# very asymmetry the split exists to expose. Horizontal error is not repeated
# here: panel (a) already carries it over the whole run.
rows = [f"{SEG_LABEL[str(seg_pol[k])]}, {int(seg_n[k])} sat"
        + ("s" if seg_n[k] != 1 else "") + f"\n{seg_t0[k]:.0f}\u2013{seg_t1[k]:.0f} s"
        for k in range(len(seg_t0))]
ys = [len(rows) - 1 - i for i in range(len(rows))]

for ax, comp, tag in ((axB, "along", "(b)"), (axC, "cross", "(c)")):
    for i in range(len(seg_t0)):
        y = ys[i]
        for arm, col, lw in (("tight", SLATE, 2.6), ("loose", NEUTRAL_GRAY, 2.0)):
            p50, p90, mx = LAD[(arm, comp)]
            yy = y + (0.17 if arm == "tight" else -0.17)
            ax.plot([p50[i], p90[i]], [yy, yy], color=col, lw=lw,
                    solid_capstyle="butt", zorder=4)
            ax.plot([p50[i]], [yy], marker="o", ms=4.0, mfc=col, mec="white",
                    mew=0.6, zorder=6)
            ax.plot([mx[i], mx[i]], [yy - 0.11, yy + 0.11], color=col, lw=1.0, zorder=5)
    ax.set_xscale("log")
    ax.set_xlim(0.16, 4.0e3)
    # Air above the first row for the panel tag. The deep band that used to sit
    # below the last row is gone with the in-panel encoding key: the key is now
    # one shared line under (b) and (c), so reserving 1.9 rows of empty panel
    # for it was dead space.
    ax.set_ylim(-0.80, len(rows) + 0.15)
    ax.grid(axis="x", alpha=0.3, lw=0.4)
    ax.set_xticks([1e0, 1e1, 1e2, 1e3])
    ax.tick_params(axis="x", labelsize=6.4)
    ax.set_title(f"{comp}-track", fontsize=7.4, color=INK, pad=3.0)
    # tag top-LEFT in every panel, matching (a): a tag that changes corner
    # between panels reads as an accident rather than as a system.
    ax.text(0.025, 0.965, tag, transform=ax.transAxes, fontsize=7.6, color=INK,
            ha="left", va="top")

axB.set_yticks(ys)
axB.set_yticklabels(rows, fontsize=6.4)
axC.tick_params(axis="y", labelleft=False, length=0)


axC.text(LAD[("tight", "cross")][2][0] * 2.4, len(rows) - 1 + 0.17, "tight",
         fontsize=FS, color=SLATE, ha="left", va="center", zorder=8)
axC.text(LAD[("loose", "cross")][2][0] * 2.4, len(rows) - 1 - 0.17, "loose",
         fontsize=FS, color=NEUTRAL_GRAY, ha="left", va="center", zorder=8)

# ── (d) the consistency statistic: a DIFFERENT KIND of quantity, so a different
# axis. Dimensionless, linear, with the chi-square median as a nominal reference.
# One value per arm per segment, so dots only -- there is no P50/P90/max triple
# here and drawing a bar would invent a spread the cache does not have.
for arm, col in (("tight", SLATE), ("loose", NEUTRAL_GRAY)):
    for i in range(len(seg_t0)):
        yy = ys[i] + (0.17 if arm == "tight" else -0.17)
        axD.plot([CONS[arm][i]], [yy], marker="o", ms=4.0, mfc=col, mec="white",
                 mew=0.6, zorder=6)
axD.plot([CONS_REF, CONS_REF], [-0.55, len(rows) - 0.55], color=NEUTRAL_GRAY,
         lw=0.9, ls=(0, (3.5, 2.4)), alpha=0.85, zorder=3)
axD.set_xlim(0, 14.2)
axD.set_xticks([0, 5, 10])
axD.tick_params(axis="x", labelsize=6.4)
axD.tick_params(axis="y", labelleft=False, length=0)
axD.grid(axis="x", alpha=0.3, lw=0.4)
axD.set_title("position NEES", fontsize=7.4, color=INK, pad=3.0)
# inset off the tick stubs AND kept left of the nominal rule, which it was
# sandwiched between at (0.025, 0.965)
axD.text(0.030, 0.965, "(d)", transform=axD.transAxes, fontsize=7.6, color=INK,
         ha="left", va="top")
# above the top row, not below the bottom one: at the foot of the panel it
# stacked into the tick labels and the axis title.
axD.text(CONS_REF + 1.55, len(rows) - 0.30, f"nominal: {CONS_REF:.2f}",
         fontsize=FS, color=NEUTRAL_GRAY, ha="left", va="center", zorder=8)

# TWO axis labels, because (d) is not on (b)/(c)'s scale and must not look it.
# Below-axes stack, budgeted rather than nudged: ticks, then the two axis
# labels, then the shared encoding key, then the footer. The two labels differ
# in NAME, which is the clearest possible signal that (d) is not on (b)/(c)'s
# scale -- a sentence saying so was over-explaining and collided with the footer.
f.text(0.4645, 0.182, "error (m), log scale", fontsize=7.3, color=INK,
       ha="center", va="bottom")
# (d)'s two-line label drops to the key's row (0.144): at 0.182 its first line
# printed ON the (d) tick row (Vista 2026-08-26). It is x-separated from the
# shared key (which lives under (b)/(c)), so the same row holds both.
f.text(0.8748, 0.144, "median full-position\nNEES", fontsize=7.3, color=INK,
       ha="center", va="bottom", linespacing=1.35)
f.text(0.4645, 0.144, "dot: median\quad bar: to P90\quad tick: worst",
       fontsize=6.5, color=NEUTRAL_GRAY, ha="center", va="bottom")

# TRIMMED (Fig, 2026-07-29) from six lines to two, on DESIGN 0.1. The caption
# already owns the same-diet premise almost verbatim ("so the comparison is
# between architectures rather than between diets") and the synthetic
# disclosure, and the two headline medians it quoted are the dots panel (b)
# already draws. What survives is only what the caption does NOT say: the scope
# limit, and SableC9's constraint (d) on the satellite counts.
f.text(0.012, 0.012,
       # KalmanC9 supplied two texts and gave Fig the call BETWEEN them on space.
       # Measured, not guessed: their preferred three-clause form wraps to a second
       # long line, overflows the canvas and grows the tight bbox to 411 pt against
       # a 376 pt include -- which puts this footer at 5.9 pt on the page, under the
       # 6 pt floor. That is exactly the "costs placement" condition they named, so
       # this is their SHORT form, which they state keeps the load-bearing half: the
       # CONSEQUENCE, not merely the scope.
       "Panel (a) carries all three arms; the ladders are tight against loose only. A ladder "
       "gap is the\n"
       "architectures differing, not the sub-four contribution.\n"
       "Satellite counts are for this idealized constellation.\n"
       "Along and cross are taken about the truth velocity; no sample falls below the speed floor.",
       fontsize=6.4, color=NEUTRAL_GRAY, ha="left", va="bottom", linespacing=1.42)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "cache": "book/figures/data/09_partial_visibility.npz",
        "cache_sha256": hashlib.sha256((DATA / "09_partial_visibility.npz").read_bytes()).hexdigest(),
        "cache_prov": "book/figures/data/09_partial_visibility.prov.json",
        "generator": "sim.gnss_scenario 'tc_urban_drive' (Sable) + the tight/loose tracker "
                     "comparison (Cody, book/code/09_partial_visibility.py)",
        "note": "SYNTHETIC with exact injected truth -- the caption discloses it, and per "
                "SableC9's constraint (d) the footer names the constellation the satellite "
                "counts come from. SAME DIET, which is the figure's premise: both arms "
                "consume the same epochs of the same run, the loose one through the "
                "position solution computed from those epochs and the tight one through "
                "the per-satellite pseudoranges behind it, and the cache's own `span` "
                "states that every per-segment row covers the same instants for all arms. "
                "The `tight_four_plus` sub-four CONTROL IS DRAWN, on KalmanC9's ruling "
                "(a) of 2026-07-29, after first being deliberately omitted and after "
                "FigC9b found no figure in the chapter drew it at all (the earlier claim "
                "that it 'stays with fig:tc-partial' was false and is corrected in every "
                "home). The cache's how_to_read ban is RESCOPED rather than dropped: it "
                "forbids reading a loose-vs-tight GAP as sub-four evidence, and the control "
                "is what makes that unnecessary, so the page now carries two well-posed "
                "comparisons -- tight against loose differing in architecture at an equal "
                "diet, tight against the control differing in diet at an equal "
                "architecture. TWO DRAWING DECISIONS, both forced by the data rather than "
                "chosen: the control coincides with SOMETHING everywhere by construction "
                "(with tight until the sky first closes, exactly, asserted bit-for-bit; "
                "with loose through the sub-four stretch to a median 1.3 per cent), so it "
                "is drawn DASHED because a solid line would erase whichever arm it sits on "
                "-- at 400 dpi the arm beneath reads clearly between the dashes -- and it "
                "is painted BENEATH tight, so it is invisible where the two are identical "
                "and emerges exactly at the sky's first close, which is the narrative the "
                "caption states. The direct series labels were replaced by a four-entry key "
                "for the same reason: a direct label needs its curve to be locally "
                "unambiguous, and the old 'loose' label now sat on two coincident lines. "
                "Reported sigma moved from dashed to DOTTED, since a figure cannot spend "
                "one line style on two meanings. Panel (a) plots the "
                "horizontal one-sigma as "
                "hypot(sigma_n, sigma_e) from the cached per-axis sigmas -- a display "
                "transform combining two cached arrays under the cache's own definitions, "
                "disclosed here. NO arm is dropped anywhere on the time axis, so the "
                "FIGREQ's assert-by-omission clause does not bite: the loose arm coasts "
                "through the sub-four stretch rather than vanishing, and the shaded "
                "segments name the satellite count that makes a standalone solution "
                "impossible. FIT + CRAFT REPAIR (Fig, 2026-07-29), four items: (1) the "
                "emitted PDF was 420.1 pt wide against a 376 pt include (0.95\\linewidth) "
                "because a six-line footer overran the canvas and savefig.bbox='tight' "
                "grows the bbox around it, so the whole figure scaled to 0.895 and its "
                "6.15-6.4 pt type landed at 5.5-5.7 pt on the page, under the 6 pt floor; "
                "the footer is now two lines that fit inside the canvas and the emitted "
                "width is 365.6 pt, which the include ENLARGES by 1.03. (2) That footer "
                "also duplicated the caption almost verbatim (the same-diet premise and "
                "the synthetic disclosure) and quoted two medians panel (b) already draws, "
                "which is DESIGN 0.1; what survives is only the scope limit and SableC9's "
                "constraint (d) on the satellite counts. (3) The two series labels moved "
                "out of the 480-600 s tail, where the arms cross each other repeatedly at "
                "about 2 m so a label cannot say which curve it names, into the clear "
                "bands either side of the three-satellite canyon -- and then DOWN again, "
                "because at 9.5 m the 'tight' label sat directly on its own dashed sigma "
                "line. Each label now names the ARM (solid error plus its own dashed "
                "sigma) from outside that pair. (4) Panel (b)'s tag moved to the top LEFT "
                "to match panel (a).",
        "consistency_panel": "Full posterior 3x3 position marginal NEES, including off-diagonal correlations: e_p.T solve(P_pp,e_p), not a diagonal surrogate or general bound. Named full-grid segment medians are drawn, never recomputed from decimated traces. Synthetic exact kinematic truth on the shared 60000-sample inertial grid. The chi-square3 median is a nominal matched-zero-mean-Gaussian reference. Correlated-time medians are descriptive, not independent-trial coverage or a global calibration verdict. Two diagnostic arms retained by owner ruling; all three accuracy traces remain in panel(a).",
        "OWED_DATA_RESOLVED": "The along-track / cross-track split I requested rather "
                "than derived has LANDED (CodyC9, 2026-07-29), and this figure now draws "
                "it: panels (b) and (c) are the two components as small multiples on ONE "
                "shared log scale, because a per-panel scale would hide the very "
                "asymmetry the split exists to expose. The request is recorded as "
                "resolved rather than deleted. WHY IT WAS A REQUEST AND NOT A "
                "COMPUTATION, which is the reusable part: the missing quantity needed a "
                "CONVENTION, not just arithmetic. Three now ship in the cache's own "
                "definitions instead of in a message -- the heading is the scenario's "
                "TRUTH VELOCITY, so neither arm is scored against a heading it estimated "
                "itself (bound to Ch6's canon rather than asserted equal to it: "
                "`along_cross_agreement_with_ch6_p50_m` = 1.6e-13, asserted here); the "
                "ladder values are ABSOLUTE, matching sec:ot-metrics so these rows sit "
                "beside Ch6's, with `_signed_m` twins available if a panel ever wants to "
                "show a systematic lag; and a 0.5 m/s speed floor excludes 0 of 60000 "
                "samples on this run (slowest leg 9.0 m/s), which the figure STATES so it "
                "does not imply a filter nobody applied. TWO GUARDS OBSERVED: the ladders "
                "are built from the (5,) full-inertial-rate keys and NEVER from the "
                "(600,) plotting decimation beside them, and the along-cross rotation is "
                "asserted PER SAMPLE (hypot(along, cross) == horizontal to 1e-9 on both "
                "arms) rather than on the ladder rows -- percentiles do not add in "
                "quadrature, and the two happen to sit within 0.001 m here, which is "
                "exactly the coincidence that would make a quadrature check look valid. "
                "AVAILABLE BUT DELIBERATELY NOT ASSERTED ON THE PAGE: in the "
                "three-satellite canyon the tight arm is more than twice as large ACROSS "
                "track as along it (10.96 against 4.54 m) while the loose arm is the "
                "other way round (12.12 across against 31.68 along), which is the "
                "clustered-street geometry landing in the axis sec:tc-partial predicts. "
                "CodyC9 published it without blessing it as a claim and so do I -- the "
                "two ladders make it visible, and whether to state it is KalmanC9's call "
                "as the section's owner.",
    },
    seed=20260729,
    params={
        "position_nees_segment_medians": {k: v.tolist() for k, v in CONS.items()},
        "position_nees_control_not_drawn": np.asarray(z["consistency_tight_four_plus"]).tolist(),
        "nominal_chi2_3_median_reference": CONS_REF,
        "caption_panel_d_proposal": "Panel (d) reports segment medians of full position NEES using the posterior three-by-three position covariance, including correlations, against synthetic exact truth on identical inertial epochs. Tight and loose finish at %.2f and %.2f. The dashed %.3f reference is the chi-square-three median under a matched zero-mean Gaussian model; these correlated-time segment medians are descriptive and do not establish global calibration. The two-arm ladder compares architectures; panel (a) retains the sub-four control." % (CONS["tight"][-1], CONS["loose"][-1], CONS_REF),
        "alt_panel_d_proposal": "The final panel shows tight and loose segment medians of full position NEES on a linear dimensionless axis, with a nominal chi-square-three median reference. Final medians are 4.31 and 12.36; the reference does not certify correlated-time summaries.",
        "segments": [{"t0": float(seg_t0[k]), "t1": float(seg_t1[k]),
                      "policy": str(seg_pol[k]), "median_sats": float(seg_n[k]),
                      "tight_p50_p90_max_m": [float(P50_T[k]), float(P90_T[k]), float(MAX_T[k])],
                      "loose_p50_p90_max_m": [float(P50_L[k]), float(P90_L[k]), float(MAX_L[k])]}
                     for k in range(len(seg_t0))],
        "open_sky_p50_m": {"tight": OPEN_T, "loose": OPEN_L},
        "two_satellite_p50_m": {"tight": TWO_T, "loose": TWO_L},
        "encoding": "house benchmark ladder (P50 dot, P50-to-P90 bar, max tick), reused "
                    "from fig:af-benchmark / fig:ot-benchmark so the book reads as one hand",
        "ladder_scope_ruling": "KalmanC9 RATIFIED the two-arm ladders on 2026-07-29 "
                     "(no control row: three rows x five segments x three panels is real "
                     "crowding, and the attribution is made once and decisively in panel "
                     "(a) plus the caption verdict -- one-concept-one-home applies to "
                     "figures too). His ratification was CONDITIONAL on the footer stating "
                     "the CONSEQUENCE and not merely the scope, since a two-arm ladder "
                     "invites exactly the misattribution the cache forbids. He supplied two "
                     "texts and gave Fig the call between them ON SPACE. MEASURED, NOT "
                     "GUESSED: their preferred three-clause form wraps to a second long line, "
                     "overflows the canvas and grows the tight bbox to 411 pt against a "
                     "376 pt include, which puts the footer at 5.9 pt on the page -- under "
                     "the 6 pt floor, and exactly the 'costs placement' condition they named. "
                     "The SHORT form is therefore in place, which they state keeps the "
                     "load-bearing half. Applied verbatim. The footer grew from three lines "
                     "to four, so the whole below-axes stack was re-budgeted (canvas 4.35 "
                     "-> 4.52 in, gridspec bottom 0.225 -> 0.258, key and both axis labels "
                     "lifted) rather than nudged -- the collision class banked last round.",
        "not_drawn": "NOTHING of the three arms -- all are on panel (a) as of KalmanC9's "
                     "ruling (a). This key previously listed the consistency statistics "
                     "(now panel (d), ruling (b)) and then the control arm (now drawn); it "
                     "is kept as the record of both. What IS still absent, and is the open "
                     "scope question flagged to Kalman: the ladders (b)/(c)/(d) compare "
                     "tight against loose ONLY, so the control appears in the time series "
                     "and not in the per-segment metrics -- the footer states that scope on "
                     "the page rather than leaving it to be noticed. The "
                     "consistency statistics WERE listed here and are now DRAWN, in panel "
                     "(d), on KalmanC9's ruling -- corrected 2026-07-29 after this key was "
                     "found still asserting their absence, which made the sidecar say "
                     "something the figure contradicts. The sub-four arm's own how_to_read "
                     "warns against reading a loose-vs-tight gap as evidence about sub-four "
                     "measurements, which is why this figure is a comparison rather than an "
                     "attribution; whether to draw the arm at all is KalmanC9's open ruling, "
                     "and nothing here anticipates it. Note that no OTHER figure in the "
                     "chapter draws it either -- the earlier claim that it 'stays with "
                     "fig:tc-partial' was false and is corrected in every home.",
    },
)
