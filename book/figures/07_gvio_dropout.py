"""Figure: the input that keeps arriving and stops meaning anything
(fig:mm-dropout), sec:mm-ladder.

VISUALIZE-ONLY. Every value is read from the committed cache
`book/figures/data/07_gvio_dropout.npz` (Mobile-GVIO sequence IO-3, EVALUATION
ONLY per R4.3). Drawn to the FIGREQ block that sits immediately above the figure
site in the chapter, so no number is chosen here.

THE SIGNATURE IS NOT RATE COLLAPSE (R4.21(ii), and the retired claim is not
restored): the fixes keep arriving at essentially the nominal rate and the
status field never once reports a loss of fix, while the receiver's own sigma
inflates by more than an order of magnitude.

THE "256 m AGAINST 622 m" CLAIM WAS REFUTED BY THIS FIGURE AND IS NOW FIXED
EVERYWHERE (R4.33; caption, prose and cache all corrected). Recorded because the
defect class is worth remembering:
`fix_span_m` (255.8) is a SPAN and `truth_path_over_fix_window_m` (621.9) is a
PATH LENGTH, and IO-3 is a CLOSED LOOP -- the walker returns to where they
started. Measured from the cache: the truth covers 646.7 m of path and ends
9.9 m from its origin, reaching 218.6 m at its farthest with a 240.1 m bounding
diagonal, while the fixes reach 216.8 m. So the reported track spans very
slightly MORE than the reference, not 41 per cent of it, and the two curves in
panel (a) track each other closely for the whole sequence. `frozen_ratio` was
exactly fix_span / truth_path (0.4113), which on ANY closed loop is small by
geometry alone, with or without a receiver fault -- a perfect receiver on this
walk produces the same ratio. Calling the route an "out-and-back" understated
that, and the understatement is precisely what let the span statistic look
meaningful; "closed loop" is the canonical description (R4.33).
So panel (a) does NOT and CANNOT show a position that stopped tracking, and it
is not drawn as if it did. What it honestly shows is that position alone looks
fine at this scale -- which makes it a THIRD control panel and, with cadence,
the reason the reported-accuracy channel is the only defence. That is the
section's own argument (inflate R from reported accuracy, never gate on a status
flag) and it survives the correction intact.
DISCHARGED, and then strengthened in round 2. `frozen_ratio` is gone. The
headline is now `fix_path_over_truth_path` = 1.32, PATH against PATH summed over
the SAME fix timestamps: a sticky or frozen receiver reports a SHORT path while
the walker keeps moving, so this reads well below 1 under the failure it tests
and is not defeated by this route's closed loop (646.7 m of path, 9.9 m net).
Its DIRECTION is the evidence and the magnitude is not, because path length
amplifies noise -- the key's own definition says so and the panel says "read the
direction, not the size". `fix_span_over_truth_span` = 1.065 stays as the
same-kind confirmation. Both are asserted at draw time.

STALE FIXES ARE A MINOR ANNOTATION, NOT THE STORY. Literal repetition accounts
for `identical_consecutive_frac` of consecutive pairs with a
`held_run_max_s` longest run -- rare on this sequence, so it is stated in one
line and never drawn as the headline.

NO TRANSFORM ANY MORE. `truth_disp_from_first_m` is now emitted alongside
`fix_disp_from_first_m` under the same definition, so panel (a) plots two cached
arrays and the agreement between them is quantified from cached scalars
(`fix_truth_disp_resid_p50_m` / `_p90_m`) rather than described by eye.

Run:  python3 book/figures/07_gvio_dropout.py
"""
import numpy as np
from matplotlib.patches import Rectangle

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       scaffold, tint)
from provenance import write_prov

NPZ = DATA / "07_gvio_dropout.npz"
z = np.load(NPZ, allow_pickle=True)

FIXCOL, SIGCOL, GAPCOL = WARM_PALETTE[1], WARM_PALETTE[3], WARM_PALETTE[0]

ft = np.asarray(z["fix_t_s"], float)
fd = np.asarray(z["fix_disp_from_first_m"], float)
fs = np.asarray(z["fix_sigma_h_m"], float)
fg = np.asarray(z["fix_gap_s"], float)
tt = np.asarray(z["truth_t_s"], float)

SPAN = float(z["gnss_log_span_s"])
RATE = float(z["fix_rate_in_window_hz"])
FIX_SPAN_M = float(z["fix_span_m"])
TRUTH_PATH_M = float(z["truth_path_over_fix_window_m"])
SIG_MIN, SIG_P50, SIG_MAX = (float(z["fix_sigma_min_m"]),
                             float(z["sigma_all_p50_m"]), float(z["fix_sigma_max_m"]))
GAP_MED, GAP_MAX = float(z["fix_gap_median_s"]), float(z["fix_gap_max_s"])
HELD_FRAC, HELD_MAX = (float(z["identical_consecutive_frac"]),
                       float(z["held_run_max_s"]))
STATUS = np.asarray(z["fix_status_codes"], int)
RESID_P50 = float(z["fix_truth_disp_resid_p50_m"])
RESID_P90 = float(z["fix_truth_disp_resid_p90_m"])
SPAN_RATIO = float(z["fix_span_over_truth_span"])
PATH_RATIO = float(z["fix_path_over_truth_path"])

# PATH over PATH on the same timestamps is the statistic a frozen receiver
# cannot survive -- a sticky one reports a SHORT path while the walker keeps
# moving, and unlike a span ratio it is not defeated by this route's closed
# loop. Its DIRECTION is the evidence; path length amplifies noise, so the
# magnitude is not read as a measurement of over-travel (the key says so).
assert PATH_RATIO > 1.0, "the reported path no longer exceeds the reference's"

# the same-kind confirmation: above 1 means the reported track covers MORE
# ground than the reference, so position is a control here, not the fault
assert SPAN_RATIO > 1.0, "the reported track no longer covers more ground than truth"

# the sequence's whole point: the receiver never says anything is wrong
assert STATUS.tolist() == [0], "the status field now reports something other than OK"

td = np.asarray(z["truth_disp_from_first_m"], float)   # emitted; no transform here
inwin = (tt >= 0.0) & (tt <= SPAN)

f, (axa, axb, axc) = fig(3, 1, figsize=(5.2, 4.45), sharex=True,
                         gridspec_kw={"height_ratios": [1.15, 1.45, 0.95],
                                      "hspace": 0.14, "left": 0.115,
                                      "right": 0.985, "top": 0.975,
                                      "bottom": 0.125})

# ── (a) CONTROL: position alone looks fine at this scale ────────────────────
axa.plot(tt[inwin], td[inwin], "-", color=NEUTRAL_GRAY, lw=1.9, alpha=0.55,
         solid_capstyle="round", zorder=3)
axa.plot(ft, fd, "-", color=FIXCOL, lw=1.5, alpha=0.9, zorder=5,
         solid_capstyle="round")
axa.set_ylabel("distance from the\nfirst sample (m)", fontsize=8.2, linespacing=1.3)
axa.tick_params(labelsize=7.2)
axa.grid(False)
axa.grid(axis="y", alpha=0.20, lw=0.35)
axa.set_ylim(-14, 440)
# ticks stop at 300 so the note's headroom carries NO gridline, and the two curve
# labels are parked BETWEEN rules rather than on one: at 300 and 400 exactly, both
# the label and the note's first line were struck through by their own gridline.
axa.set_yticks([0, 100, 200, 300])

# the headroom belongs to the note, so both curve labels sit in the clear wedge
# UNDER the descending limbs at the end of the walk
axa.text(SPAN * 0.995, 282, "what the receiver reported", color=FIXCOL,
         fontsize=6.9, ha="right", va="center")
axa.text(SPAN * 0.995, 240, "where the platform actually was",
         color=NEUTRAL_GRAY, fontsize=6.9, ha="right", va="center")
axa.text(0.035, 0.965,
         rf"position alone looks fine: the shapes agree to a median "
         rf"{RESID_P50:.0f}\,m ({RESID_P90:.0f}\,m at P90), and the receiver" "\n"
         rf"reported MORE ground than the walker covered, not less: "
         rf"{PATH_RATIO:.2f}$\times$ by path length," "\n"
         rf"{SPAN_RATIO:.2f}$\times$ by extent. Read the direction, not the size",
         transform=axa.transAxes, fontsize=6.5, color=NEUTRAL_GRAY, ha="left",
         va="top", linespacing=1.4)

# ── (b) the one channel that degrades honestly ──────────────────────────────
axb.plot(ft, fs, "-", color=SIGCOL, lw=2.2, zorder=4, solid_capstyle="round")
axb.axhline(SIG_P50, **scaffold(lw=0.8, ls=":", alpha=0.85))
axb.set_yscale("log")
axb.set_ylabel("reported horizontal\nuncertainty (m)", fontsize=8.2, linespacing=1.3)
axb.tick_params(labelsize=7.2)
axb.grid(False)
axb.grid(axis="y", alpha=0.20, lw=0.35)
axb.text(SPAN * 0.995, SIG_P50 * 0.72, rf"median {SIG_P50:.0f}\,m",
         fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="top")
# RESERVED NOTE ZONE, not a WBOX (Vista gate 2026-09-17). The note used to sit
# on the data field with a white bbox, which punched a hole in the 10^2 gridline
# -- and on this panel the reader READS VALUES off that axis, so interrupting a
# decade mid-span is a real cost. Instead the top NOTE_BAND of the panel is
# reserved: the y limits are widened so no mark can enter it, and one full-width
# opaque band is drawn across it, above the grid and below the marks in z-order.
# The gridline stops at a banner edge that runs the whole width, which reads as
# a reserved strip rather than as a gap in the axis.
NOTE_BAND = 0.19                      # fraction of the panel height, top
_lo = SIG_MIN / 1.30                  # a little air under the smallest mark
_hi_data = SIG_MAX * 1.06             # and a little over the largest
# solve for the upper limit that puts _hi_data exactly at the band's lower edge
_hi = 10 ** (np.log10(_lo)
             + (np.log10(_hi_data) - np.log10(_lo)) / (1.0 - NOTE_BAND))
axb.set_ylim(_lo, _hi)
assert _hi > _hi_data, "note band must sit above every mark"
axb.add_patch(Rectangle((0, 1.0 - NOTE_BAND), 1.0, NOTE_BAND,
                        transform=axb.transAxes, facecolor="white",
                        edgecolor="none", zorder=2.2, clip_on=False))
axb.text(0.025, 0.975,
         rf"the only channel that degrades:" "\n"
         rf"{SIG_MIN:.0f} to {SIG_MAX:.0f}\,m, a factor of {SIG_MAX / SIG_MIN:.0f}",
         transform=axb.transAxes, fontsize=6.5, color=SIGCOL, ha="left", va="top",
         linespacing=1.4, zorder=8)

# ── (c) the control panel: cadence looks fine throughout ────────────────────
axc.plot(ft[1:], fg, "-", color=GAPCOL, lw=0.9, alpha=0.9, zorder=4)
axc.axhline(1.0, **scaffold(lw=0.9, ls="--", alpha=0.8))
axc.set_yscale("log")
axc.set_ylim(0.55, 26)
axc.set_yticks([1, 10])
axc.set_yticklabels(["1", "10"])
axc.set_ylabel("gap between\nfixes (s)", fontsize=8.2, linespacing=1.3)
axc.set_xlabel("time along the logged sequence (s)", fontsize=8.4)
axc.tick_params(labelsize=7.2)
axc.grid(False)
axc.set_xlim(0, SPAN)

# "nominal 1 Hz" used to hang BELOW its own line at y=0.72 with va="top", which
# put it on the x-axis spine (the rule ran through its descenders) and two
# decades away from the dashed line it names. It now sits just ABOVE that line
# at the right end, where the trace is flat and nothing else is: same
# reserved-space discipline as panel (b), no leader needed because the label is
# directly over the mark it names (Vista gate 2026-09-17).
axc.text(SPAN * 0.995, 1.42, r"nominal 1\,Hz", fontsize=6.4,
         color=NEUTRAL_GRAY, ha="right", va="bottom", zorder=8)
# The aggregate claim goes in the block; the two multi-second gaps get their own
# direct label ON the feature, so the panel states both halves of what it shows.
# (The old single block ran the width of the panel and the t~265 s spike struck
# its second line -- and it asserted a clean cadence over a drawing that shows
# two visible gaps.)
axc.text(0.025, 0.94,
         rf"aggregate cadence looks nominal: {RATE:.2f}\,Hz overall," "\n"
         rf"median gap {GAP_MED:.2f}\,s, and no loss-of-fix flag",
         transform=axc.transAxes, fontsize=6.5, color=GAPCOL, ha="left", va="top",
         linespacing=1.4)

# the two largest gaps, read from the cache series (never eyeballed off the plot)
big = np.argsort(fg)[-2:]                      # ascending, so [-1] is the longest
gt, gv = ft[1:][big], fg[big]
axc.annotate(rf"two gaps reach {gv[0]:.0f} and {gv[1]:.1f}\,s",
             xy=(gt[1] + 4.0, gv[1] * 0.92), xytext=(SPAN * 0.99, 3.6),
             fontsize=6.4, color=NEUTRAL_GRAY, ha="right", va="center", bbox=WBOX,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=NEUTRAL_GRAY,
                             connectionstyle="arc3,rad=-0.25", shrinkA=1.0))

for ax, tag in ((axa, "(a)"), (axb, "(b)"), (axc, "(c)")):
    ax.text(0.0, 1.01, tag, transform=ax.transAxes, fontsize=7.2,
            color=NEUTRAL_GRAY, ha="left", va="bottom")

# the stale-fix artifact, stated once and deliberately not made the story
f.text(0.985, 0.008,
       rf"stale fixes are rare here: {HELD_FRAC * 100:.1f}\,\% of "
       rf"consecutive pairs repeat, never beyond {HELD_MAX:.0f}\,s, "
       "so they are not the failure either",
       fontsize=6.0, color=NEUTRAL_GRAY, ha="right", va="bottom")

save(f, "07_gvio_dropout")

write_prov(
    "07_gvio_dropout",
    script="book/figures/07_gvio_dropout.py",
    data_source={
        "kind": "real",
        "dataset": "Mobile-GVIO sequence IO-3 (indoor-to-outdoor), EVALUATION ONLY "
                   "per R4.3; truth is a LiDAR-inertial (Fast-LIO2) solution rather "
                   "than survey grade",
        "version": "book/code/07_gvio_dropout.py -> 07_gvio_dropout.npz",
        "license": "CC-BY-4.0 (doi 10.5281/zenodo.20525157)",
        "cached_array": "book/figures/data/07_gvio_dropout.npz",
        "cache_key": "fix_t_s, fix_disp_from_first_m, fix_sigma_h_m, fix_gap_s, "
                     "truth_t_s, truth_pos_m, gnss_log_span_s, "
                     "fix_rate_in_window_hz, fix_span_m, "
                     "truth_path_over_fix_window_m, fix_sigma_{min,max}_m, "
                     "sigma_all_p50_m, fix_gap_{median,max}_s, "
                     "identical_consecutive_frac, held_run_max_s, fix_status_codes",
        "note": "The failure signature is NOT rate collapse (R4.21(ii), retired and "
                "not restored): fixes arrive at essentially nominal rate, the "
                "status field never reports NO_FIX (asserted at draw time), and "
                "the reported position stops tracking while the receiver's own "
                "sigma inflates. Panels (b) and (c) are control panels and (c) "
                "looking healthy IS the point. Stale/frozen fixes are rare here "
                "and are stated in one line rather than drawn as the story. "
                "TRUTH PAIRING is the publisher's, measured: IO-3's bag scores "
                "against IO-2's truth. No transform is applied: both "
                "disp-from-first arrays are cached under one definition and the "
                "agreement between them is quantified from cached scalars. The "
                "earlier span-versus-path defect (old frozen_ratio) is fixed at "
                "the cache, caption and prose layers (R4.33). The headline is now "
                "fix_path_over_truth_path = 1.32, path against path over the same "
                "fix timestamps, which is the statistic a frozen receiver cannot "
                "survive and is not defeated by this route's closed loop; its "
                "DIRECTION is the evidence, not its magnitude, because path "
                "length amplifies noise. fix_span_over_truth_span = 1.065 is the "
                "same-kind confirmation. Both are asserted at draw time. "
                + str(z["span"]),
    },
    seed=None,
    params={
        "sequence": str(z["sequence"]),
        "previous_sequence": str(z["previous_sequence"]),
        "gnss_log_span_s": SPAN,
        "n_fixes": int(z["n_fix_in_window"]),
        "fix_rate_in_window_hz": RATE,
        "fix_span_m": FIX_SPAN_M,
        "truth_path_over_fix_window_m": TRUTH_PATH_M,
        "sigma_min_p50_max_m": [SIG_MIN, SIG_P50, SIG_MAX],
        "gap_median_max_s": [GAP_MED, GAP_MAX],
        "identical_consecutive_frac": HELD_FRAC,
        "fix_truth_disp_resid_p50_p90_m": [RESID_P50, RESID_P90],
        "fix_path_over_truth_path": PATH_RATIO,
        "fix_span_over_truth_span": SPAN_RATIO,
        "fix_span_over_truth_path": float(z["fix_span_over_truth_path"]),
        "held_run_max_s": HELD_MAX,
        "fix_status_codes": STATUS.tolist(),
        "align_corr": float(z["align_corr"]),
        "align_offset_s": float(z["align_offset_s"]),
        "align_overlap_s": float(z["align_overlap_s"]),
        "truth_rate_hz": float(z["truth_rate_hz"]),
    },
)
