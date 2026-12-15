"""Figure: the boot window trades commitment time for a better commitment
(fig:cs-batch-window), sec:cs-batch.

VISUALIZE-ONLY, from Cody's committed `10_boot_window.npz` (REAL ULISS
S1/TEST_01, the first 20 s: 20 NAV-PVT fixes and 1000 inertial samples,
solved by `sim/smoother.py` with the window PINNED to the start of the record).

SPEC DEVIATION, reported: the spec asks for two stacked TIMELINES with the
recursive arm's uncertainty shrinking sample by sample. The cache ships no
per-sample sigma series for either arm -- what it ships is the pair of sigmas
AT THE WINDOW'S END (the recursion's, and the batch's handover) plus a
per-direction information ratio. So panel (a) draws the commitment TRADE from
those scalars and panel (b) draws what the window actually bought, direction by
direction. Requested from the cache owner if the literal drawing is wanted:
reported position and heading sigma against time for the recursive arm over the
window.

THE HONEST TAKEAWAY IS A TRADE AND THE NUMBERS INSIST ON IT (spec constraint:
"do NOT draw the batch arm as uniformly better"). Waiting the whole 20 s buys
4.6 % in position sigma and 21.6 % in heading sigma (73 to 57 deg, neither of them
a usable heading) over the recursion that has been running the entire time. The figure prints both percentages rather than
the ratio's flattering direction, and the recursive arm's row says what it has
that the batch arm does not: an estimate you could have used at any point in
those 20 s.

THE COVARIANCE AFTER THE HANDOFF IS THE BATCH'S, not a hand-drawn tighter
ellipse (spec constraint), and the relationship is asserted from the cache's own
ratio keys rather than drawn by eye.

CACHE FLAG (Cody / Kalman), not drawn here because the basin test is not one of
this figure's panels, but it will be quoted by prose: `uliss_basin_verdict`
reads "ONE BASIN: the heading initializations all converge to the same
minimum", while `uliss_basin_costs` = [0.746, 0.989, 1.199, 1.053] are four
DIFFERENT converged costs and `uliss_basin_n_within_5pct` = 1 says only one of
the four is within 5 % of the best -- itself. Those numbers say the four
initializations land in four different minima that happen to be rankable by
cost, which is not "the same minimum". Same family as the two stale
`07_can_control` strings this run: a narrative string that outlived its arrays.

Run:  python3 book/figures/10_batch_window.py
"""
import numpy as np

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

NAME = "10_batch_window"
z = np.load(DATA / "10_boot_window.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]


def S(k):
    return float(z[k])


W = S("uliss_window_s")
NFIX = int(S("uliss_n_fixes_in_window"))
POS_B, POS_R = S("uliss_handover_sigma_pos_m"), S("uliss_filter_sigma_pos_m_at_window_end")
HDG_B, HDG_R = (S("uliss_handover_sigma_heading_deg"),
                S("uliss_filter_sigma_heading_deg_at_window_end"))
THRESH = S("uliss_unobserved_ratio_threshold")

# state directions, in the cache's own order, with print names
DIRS = [("pos_N", "position N"), ("pos_E", "position E"), ("pos_D", "position D"),
        ("vel_N", "velocity N"), ("vel_E", "velocity E"), ("vel_D", "velocity D"),
        # SENSOR axes: the error state is body-frame, and z is 24 deg from vertical at the
        # window's end, so no row here is "heading"
        ("att_x", "attitude x"), ("att_y", "attitude y"), ("heading", "attitude z"),
        ("bg_x", "gyro bias x"), ("bg_y", "gyro bias y"), ("bg_z", "gyro bias z"),
        ("ba_x", "accel bias x"), ("ba_y", "accel bias y"), ("ba_z", "accel bias z"),
        ("clk_b", "clock bias"), ("clk_d", "clock drift")]
RATIO = {k: S(f"uliss_info_ratio__{k}") for k, _ in DIRS}

# --- asserts: every shape this figure asserts, against the cache -------------
# (1) the batch is tighter, and the trade is not a rout. POSITION: only modestly tighter.
# HEADING: the old bound here (ratio above 0.85) encoded the sensor's z axis, not heading.
# Its values: 0.907 with the August smoother, 0.875 with the smoother fixed 2026-09-12 (so
# the bound still passed), 0.784 about the vertical. A ratio was also the wrong test. What
# the panel claims is that the wait does not deliver a heading, so test that: the handed-over
# sigma must stay above the 10 deg error at which the chapter's sweep calls a heading settled.
assert 0.85 < S("uliss_handover_over_filter_pos_sigma_x") < 1.0
assert S("uliss_handover_over_filter_heading_sigma_x") < 1.0
assert HDG_B > 10.0, "the window now delivers a usable heading: the caption's claim is dead"
# (2) no direction was left unobserved on this window, and the clock states are
#     untouched by construction (they are excluded from the count).
assert int(S("uliss_n_directions_unobserved")) == 0
assert int(S("uliss_n_clock_directions_excluded")) == 2
assert np.isclose(RATIO["clk_b"], 1.0) and np.isclose(RATIO["clk_d"], 1.0)
# (3) the second over-confidence mechanism did not fire, so nothing here may be
#     drawn as a tighter sigma the window did not earn.
assert int(S("uliss_manufactured_certainty_detected")) == 0

f = plt.figure(figsize=(5.15, 4.30))
gs = f.add_gridspec(2, 1, height_ratios=[1.0, 1.78], hspace=0.50,
                    left=0.225, right=0.975, top=0.905, bottom=0.105)
axt, axr = f.add_subplot(gs[0]), f.add_subplot(gs[1])

# ── (a) what each arm has at the moment it commits ───────────────────────────
axt.axvspan(0, W, color=tint(NEUTRAL_GRAY, 0.955), lw=0, zorder=0)
for xf in np.linspace(W / NFIX, W, NFIX):
    axt.plot([xf, xf], [1.62, 1.74], "-", color=tint(SLATE, 0.55), lw=0.7, zorder=2)
axt.text(W / 2.0, 1.86, "%d satellite fixes and %d inertial samples arrive"
         % (NFIX, 1000), ha="center", va="bottom", fontsize=6.4, color=NEUTRAL_GRAY)

# recursive arm: usable from the first sample, refined all the way across
axt.add_patch(plt.Rectangle((0, 0.78), W, 0.34, facecolor=tint(TEAL, 0.84),
                            edgecolor=tint(TEAL, 0.30), lw=0.8, zorder=3))
axt.text(W / 2.0, 0.95, "an estimate from the first sample, refined at every fix",
         ha="center", va="center", fontsize=6.4, color=INK, zorder=5)
axt.plot([W], [0.95], "o", color=TEAL, ms=5.0, zorder=6)
axt.text(W + 0.55, 0.95, "$\\sigma_{\\mathrm{pos}}=%.3f$\\,m\n$\\sigma_{\\psi}=%.1f^\\circ$"
         % (POS_R, HDG_R), ha="left", va="center", fontsize=6.4, color=TEAL,
         linespacing=1.35, zorder=6)
axt.text(-0.55, 0.95, "recursive", ha="right", va="center", fontsize=6.8, color=INK)

# batch arm: nothing to hand anyone until the window closes
axt.add_patch(plt.Rectangle((0, 0.16), W, 0.34, facecolor="white",
                            edgecolor=tint(CORAL, 0.35), lw=0.8, ls="--", zorder=3))
axt.text(W / 2.0, 0.33, "collecting: no estimate to hand anyone yet",
         ha="center", va="center", fontsize=6.4, color=NEUTRAL_GRAY, zorder=5)
axt.plot([W], [0.33], "o", color=CORAL, ms=5.0, zorder=6)
axt.text(W + 0.55, 0.33, "$\\sigma_{\\mathrm{pos}}=%.3f$\\,m\n$\\sigma_{\\psi}=%.1f^\\circ$"
         % (POS_B, HDG_B), ha="left", va="center", fontsize=6.4, color=CORAL,
         linespacing=1.35, zorder=6)
axt.text(-0.55, 0.33, "batch over\nthe window", ha="right", va="center",
         fontsize=6.8, color=INK, linespacing=1.3)

axt.set_xlim(-0.6, W + 5.4)
axt.set_ylim(-0.05, 2.55)
axt.set_yticks([])
axt.set_xticks([0, 5, 10, 15, 20])
axt.tick_params(axis="x", labelsize=6.8, length=0)
axt.set_xlabel("time from power-on (s)", fontsize=7.4, labelpad=1.5)
for sp in axt.spines.values():
    sp.set_visible(False)
axt.grid(False)
axt.text(0.0, 1.16, "(a)", transform=axt.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# THE one annotation: the trade, in the direction that does not flatter it
axt.text(W / 2.0, 2.50,
         "waiting the whole window buys %.1f\\,\\%% in position $\\sigma$ and "
         "%.1f\\,\\%% in heading $\\sigma$"
         % (100 * (1 - POS_B / POS_R), 100 * (1 - HDG_B / HDG_R)),
         ha="center", va="top", fontsize=6.6, color=INK, zorder=8)

# ── (b) what the window measured, direction by direction ────────────────────
order = sorted(DIRS, key=lambda d: RATIO[d[0]])
ys = np.arange(len(order))
for y, (k, lab) in zip(ys, order):
    r = RATIO[k]
    weak = r < THRESH
    col = CORAL if weak else SLATE
    axr.plot([1.0, max(r, 1.0)], [y, y], "-", color=tint(col, 0.62), lw=2.4,
             solid_capstyle="butt", zorder=3)
    axr.plot([max(r, 1.0)], [y], "o", color=col, ms=3.6, zorder=4)
    # THE ROW NAME CARRIES THE COLOUR TOO. Vista asked for the 1.05 threshold
    # to be KEYED; the two rows below it are the only place it applies, so
    # setting THEIR names in coral keys the colour by position and by label at
    # once, and adds no furniture. (The rule itself is still not drawn -- see
    # the note under the axvline.)
    axr.text(-0.02, y, lab, transform=axr.get_yaxis_transform(), ha="right",
             va="center", fontsize=6.3, color=CORAL if weak else INK)

axr.axvline(1.0, color=NEUTRAL_GRAY, lw=0.8, zorder=2)
# NO RULE AT THE 1.05 THRESHOLD. On this seven-decade axis 1.05 sits 0.021
# decades from the 1.0 reference, which is 0.76 pt on the page: a second rule
# there reads as one thick line and keys nothing. The threshold is already
# encoded in the MARK COLOUR (coral where r < THRESH), so the footer keys the
# colour instead of drawing a line the reader cannot resolve.
axr.set_xscale("log")
axr.set_xlim(0.55, 3.0e7)
axr.set_ylim(-3.55, len(order) - 0.35)
axr.set_yticks([])
axr.tick_params(axis="x", labelsize=6.8)
axr.tick_params(axis="x", which="minor", length=0)
axr.set_xlabel("information the window added: prior variance $\\div$ solved "
               "variance (log scale)", fontsize=7.4)
for sp in ("left", "right", "top"):
    axr.spines[sp].set_visible(False)
axr.grid(False)
axr.grid(axis="x", alpha=0.18, lw=0.35)
# THE FOOTER GETS A RESERVED STRIP, and the grid does not enter it (Vista's
# WBOX class). Its white bbox was masking correctly -- no decade line showed
# through the type -- but a three-line block that stops short of both panel
# edges leaves a stub at the left and a floating fragment at the right of every
# rule it crosses, and THAT is the scruff. Removing the rules outright in the
# rows below the last bar is a decision a reader can see; biting eight holes in
# them is not. The x grid stays everywhere the BARS are, because on a
# seven-decade ladder with no printed values the decades are the only way to
# read one.
axr.add_patch(Rectangle((0.0, 0.0), 1.0, 0.172, transform=axr.transAxes,
                        facecolor="white", edgecolor="none", zorder=2.5))
axr.text(0.0, 1.02, "(b)", transform=axr.transAxes, fontsize=7.2,
         color=NEUTRAL_GRAY, ha="left", va="bottom")

# ONE text block under the rows: the axis note and the clock caveat fought for
# the same strip of air when they were placed separately, and the note had
# already been moved off the longest bar once.
axr.text(1.22, -3.35,
         "$1.0$ means the window added nothing there; coral marks a ratio at or "
         "below the $%.2f$\nunobserved threshold. Only the two clock states sit "
         "there, and they are excluded from\nthat count: these fixes are the "
         "receiver's own solution, so nothing measures its clock." % THRESH,
         ha="left", va="bottom", fontsize=6.2, color=NEUTRAL_GRAY,
         linespacing=1.4, zorder=8, bbox=WBOX)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS S1/TEST_01 (Etalab 2.0), the first 20 s of the record "
                   "as cached in 06_uliss_track_real.npz: 20 NAV-PVT fixes and "
                   "1000 inertial samples at 50 Hz",
        "version": "book/code/ch10/10_boot_window.py -> 10_boot_window.npz "
                   "(sim/smoother.py, window pinned to the start of the record)",
        "license": "Etalab Open License 2.0 (ULISS); nvmt code MIT",
        "cached_array": "book/figures/data/10_boot_window.npz",
        "cache_key": "uliss_handover_sigma_{pos_m,heading_deg}, "
                     "uliss_filter_sigma_{pos_m,heading_deg}_at_window_end, "
                     "uliss_handover_over_filter_{pos,heading}_sigma_x, "
                     "uliss_info_ratio__*, uliss_window_s, uliss_n_fixes_in_window, "
                     "uliss_n_directions_unobserved, uliss_manufactured_certainty_detected",
        "note": "SPEC DEVIATION, flagged to the section owner: the requested "
                "per-sample uncertainty timelines have no arrays in this cache, "
                "which ships the two arms' sigmas AT THE WINDOW'S END plus a "
                "per-direction information ratio. Panel (a) is therefore the "
                "commitment TRADE from those scalars and panel (b) is what the "
                "window measured. THE TRADE IS DRAWN IN THE DIRECTION THAT DOES "
                "NOT FLATTER THE BATCH ARM, as the spec requires: the whole 20 s "
                "wait buys %.1f %% in position sigma and %.1f %% in heading sigma "
                "(about the vertical) over a recursion that has been running the entire time. The "
                "handover covariance is the BATCH's, taken from the cache, and "
                "the relationship to the recursion's is asserted from the cache's "
                "own ratio keys. `manufactured_certainty_detected` is 0, so no "
                "sigma here is drawn tighter than the window earned. CACHE FLAG "
                "(not drawn, but prose will quote it): `uliss_basin_verdict` "
                "says the heading initializations 'all converge to the same "
                "minimum' while `uliss_basin_costs` holds four different "
                "converged costs and `uliss_basin_n_within_5pct` = 1 says only "
                "the best is within 5 %% of itself. "
                % (100 * (1 - POS_B / POS_R), 100 * (1 - HDG_B / HDG_R)) + str(z["span"]),
    },
    seed=None,
    params={
        "window_s": W,
        "n_fixes_in_window": NFIX,
        "sigma_pos_m": {"recursive_at_window_end": POS_R, "batch_handover": POS_B},
        "sigma_heading_deg": {"recursive_at_window_end": HDG_R, "batch_handover": HDG_B},
        "handover_over_filter_x": {
            "pos": S("uliss_handover_over_filter_pos_sigma_x"),
            "heading": S("uliss_handover_over_filter_heading_sigma_x")},
        "info_ratio": RATIO,
        "unobserved_ratio_threshold": THRESH,
        "n_directions_unobserved": int(S("uliss_n_directions_unobserved")),
        "n_clock_directions_excluded": int(S("uliss_n_clock_directions_excluded")),
        "manufactured_certainty_detected": int(S("uliss_manufactured_certainty_detected")),
        "basin_string_flagged_stale": "uliss_basin_verdict",
    },
)
