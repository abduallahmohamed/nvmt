"""fig:tc-partial -- a partial constellation is a partial update (sec:tc-partial).

VISUALIZE-ONLY. Reads `book/figures/data/09_partial_visibility.npz` (Cody's
tight/loose result cache over Sable's SYNTHETIC `tc_urban_drive` scenario, seed
20260729). No number here is computed, eyeballed or transcribed: every printed
quantity is either a cached scalar or a projection of a cached matrix onto a
cached direction, using the cache's own published definition.

THE EPOCH: t = 420 s (`headline__ellipse_epoch_index` = 420), the first epoch
after the 60 s total outage, with exactly two satellites visible and both used
by the tight filter.

WHICH ELLIPSE PAIR -- ruled, and the flag that produced the ruling is now
CLOSED. The cache carries two pairs:
  * `ellipse_P_before/after_2x2` -- WHAT THE FILTER DID at that epoch.
  * `panel_prior/posterior_3x3`  -- a separate (north, east, clock)
    demonstration built so a panel can draw a case in which "unchanged across
    the lines of sight" is literally true.
The FIGREQ asked for the second. When this figure was first drawn the
demonstration did NOT deliver that property: its prior was diag(7156.2, 7156.2,
954.4), isotropic in the horizontal but not in the clock, and the invisible
combination is the null direction of [-u | 1], which MIXES position and clock
(0.279 m of clock per metre). A direction survives an update untouched only when
the prior is a multiple of the identity over the whole space that direction
lives in, so the "unconstrained" direction tightened 84.6 -> 67.5 m.
RESOLVED 2026-07-29: CodyC9 re-emitted the panel prior isotropic over all three
elements, `panel_null_direction_sigma_before_over_after_x` is now exactly
1.000000, and 113 other keys are bit-identical. NovaC9 ruled that the CAPTURED
pair still ships here, so NOTHING in this figure redraws -- panel (a) stands as
first drawn, and the constant below stays where it is.

THE NUANCE ANYONE SWITCHING PAIRS MUST KNOW (CodyC9's, and it is the reason their
fix published two keys rather than one): the exact invariance belongs to the
COMBINATION in (north, east, clock), not to the horizontal ellipse a top-down
panel can draw. Marginalising the clock away is not the same as restricting to
the combination, so the drawn horizontal direction still tightens by
`panel_drawn_horizontal_sigma_before_over_after_x` = 1.0381, about four per
cent. A caption reading "exactly unchanged" beside an ellipse that visibly
tightens would be a caption-versus-drawing defect seeded BY the fix. Nova's
"essentially unchanged" is the supported wording. There is no purely horizontal
direction that is exactly preserved while the clock is a free state, and that is
a fact about the physics rather than about the construction.

Drawing the captured pair also keeps both panels on ONE filter at ONE epoch,
which is what makes them comparable, and feeds the paragraph after the figure on
what a coupled prior changes.

WHAT IT ARGUES (one thing): two satellites are a partial covariance update, not
a failed one -- and the same two satellites buy the position-level interface
nothing at all.

LAYOUT PLAN
  (a) tight, +/-110 m in East/North. Prior ellipse (gray, dashed, scaffold) and
      posterior (slate, hero, tinted). Two teal arrows from the centre along the
      cached line-of-sight AZIMUTHS, receiver -> satellite (Nova's constraint),
      each labelled with its own pseudorange sigma, since the two differ by 3x
      and that is why the tightening is not symmetric. Two direct labels with
      leaders carry the whole argument: how much the plane tightened in the
      directions the two lines of sight constrain, and how little in the
      direction they leave open.
  (b) loose, +/-330 m, SAME epoch. Growth rings at three cached times since the
      last standalone fix, the captured epoch bold. The same two satellites are
      drawn, dashed and gray and named as visible-but-unusable, so the panel
      does not assert that the loose filter is blind. The tight posterior is
      redrawn INSIDE this panel at THIS panel's scale, which is the only honest
      way to compare two panels that cannot share one. A closing note gives the
      epoch at which four satellites return and this filter is corrected again
      -- the FIGREQ's assert-by-omission check, discharged on the panel.

ASSERTS (cache flags, not eyeballed shapes): the drawn epoch really has two
satellites and both are used; the drawn direction really is unconstrained (the
cache's max row residual is ~0); the loose sigma really grows across the drawn
rings; the tight posterior really is smaller than the loose one.

Warm palette roles (chapter-wide): slate = the tight filter, teal = the
satellite side, gray = the loose arm and all scaffold.

SYNTHETIC data -- the caption must disclose it (playbook section 6).
DOMAIN SIGN-OFF OWED: Nova on the line-of-sight directions and the
unconstrained direction; Kalman on the covariance reading.

Run:  python3 figures/09_partial.py
"""
import hashlib
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse

from plotstyle import DATA, save, WARM_PALETTE, INK, NEUTRAL_GRAY, WBOX, leader, tint
from provenance import write_prov

NAME = "09_partial"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE
z = np.load(DATA / "09_partial_visibility.npz", allow_pickle=True)

# ── the captured epoch ───────────────────────────────────────────────────────
EPOCH_I = int(z["headline__ellipse_epoch_index"])
EPOCH_T = float(z["headline__ellipse_epoch_t_s"])
N_SATS = int(z["headline__ellipse_n_sats"])
assert int(z["epoch_n_visible"][EPOCH_I]) == N_SATS, "drawn epoch's satellite count moved"
assert int(z["epoch_n_used_tight"][EPOCH_I]) == N_SATS, "tight filter did not use both"

P_before = np.asarray(z["ellipse_P_before_2x2"])   # (north, east) order
P_after = np.asarray(z["ellipse_P_after_2x2"])
P_loose = np.asarray(z["ellipse_P_loose_2x2"])

az_los = np.asarray(z["ellipse_los_azimuth_deg"])          # deg, from north
sig_pr = np.asarray(z["ellipse_sigma_pr_m"])
w_ne = np.asarray(z["ellipse_unconstrained_dir_ne"])       # unit, (north, east)
CLOCK_PER_M = float(z["headline__least_constrained_clock_component_m_per_m"])

# the direction really is unconstrained: a shift along it reproduces every
# pseudorange exactly if the clock absorbs its share (cache's own residual).
assert float(z["headline__least_constrained_max_row_residual"]) < 1e-9, \
    "the 'unconstrained' direction is no longer unconstrained in this cache"

# printed scalars, all cached
MINOR_B = float(z["headline__ellipse_minor_before_m"])
MINOR_A = float(z["headline__ellipse_minor_after_m"])
MINOR_X = float(z["headline__ellipse_minor_axis_shrink_x"])
OPEN_B = float(z["headline__least_constrained_sigma_before_m"])
OPEN_A = float(z["headline__least_constrained_sigma_after_m"])
OPEN_X = OPEN_B / OPEN_A          # sigma ratio; the cache publishes the VARIANCE
assert abs(OPEN_X ** 2 - float(z["headline__least_constrained_var_before_over_after_x"])) < 1e-6

# ── the loose arm: growth since the last standalone fix ──────────────────────
t_ep = np.asarray(z["epoch_t_s"])
seg_t0, seg_med = np.asarray(z["seg_t0_s"]), np.asarray(z["seg_n_sats_median"])
# last segment start whose median satellite count could still yield a fix
LAST_FIX_T = float(seg_t0[np.where(seg_med >= 4)[0][seg_t0[seg_med >= 4] < EPOCH_T][-1]]) \
    if np.any((seg_med >= 4) & (seg_t0 < EPOCH_T)) else 0.0
SKY_CLOSED_T = float(seg_t0[seg_med < 4][0])              # first sub-four segment
REOPEN_T = float(seg_t0[(seg_med >= 4) & (seg_t0 > EPOCH_T)][0])
REOPEN_I = int(np.argmin(np.abs(t_ep - REOPEN_T)))
REOPEN_SIG = float(np.hypot(z["loose_sigma_n_m"][REOPEN_I], z["loose_sigma_e_m"][REOPEN_I]) / np.sqrt(2))

RING_T = [360.0, EPOCH_T]
RING_I = [int(np.argmin(np.abs(t_ep - t))) for t in RING_T]
ring_sig = [(float(z["loose_sigma_n_m"][i]), float(z["loose_sigma_e_m"][i])) for i in RING_I]
assert all(ring_sig[k][0] < ring_sig[k + 1][0] for k in range(len(ring_sig) - 1)), \
    "the loose arm no longer grows monotonically across the drawn rings"
assert np.sqrt(np.linalg.eigvalsh(P_after).max()) < np.sqrt(np.linalg.eigvalsh(P_loose).max()), \
    "the tight posterior is no longer smaller than the loose one"


# ── helpers ──────────────────────────────────────────────────────────────────
def to_en(P):
    """(north, east) covariance -> (east, north), the plotting order."""
    return P[::-1, ::-1]


def ellipse_geom(P):
    """1-sigma semi-axes (a >= b) and the major-axis angle in PLOT degrees."""
    lam, vec = np.linalg.eigh(to_en(P))
    order = np.argsort(lam)[::-1]
    lam, vec = lam[order], vec[:, order]
    return np.sqrt(lam[0]), np.sqrt(lam[1]), np.degrees(np.arctan2(vec[1, 0], vec[0, 0]))


def add_ellipse(ax, P, **kw):
    a, b, ang = ellipse_geom(P)
    ax.add_patch(Ellipse((0, 0), 2 * a, 2 * b, angle=ang, **kw))
    return a, b, ang


def az_to_en(az_deg):
    """azimuth from north, toward east -> a unit (east, north) plot vector."""
    r = np.radians(az_deg)
    return np.array([np.sin(r), np.cos(r)])


f, (axA, axB) = plt.subplots(1, 2, figsize=(5.40, 3.05),
                             gridspec_kw=dict(wspace=0.26, left=0.095, right=0.995,
                                              bottom=0.140, top=0.985))

for ax in (axA, axB):
    ax.set_aspect("equal")
    ax.grid(False)
    ax.axhline(0, color=NEUTRAL_GRAY, lw=0.4, alpha=0.22, zorder=0)
    ax.axvline(0, color=NEUTRAL_GRAY, lw=0.4, alpha=0.22, zorder=0)
    ax.tick_params(labelsize=6.6)

FS = 6.7                    # smallest type; authored 5.40 in -> ~6.3 pt on the page
open_az = float(np.degrees(np.arctan2(w_ne[1], w_ne[0])))
open_dir = az_to_en(open_az)          # the direction two satellites cannot see
minor_dir = az_to_en(open_az - 90.0)  # across it, where the information lands

# ═════ (a) the tight filter ══════════════════════════════════════════════════
LIM_A = 126.0
axA.set(xlim=(-LIM_A, LIM_A), ylim=(-LIM_A, LIM_A),
        xticks=[-100, -50, 0, 50, 100], yticks=[-100, -50, 0, 50, 100])
axA.set_xlabel("east (m)", fontsize=7.4)
axA.set_ylabel("north (m)", fontsize=7.4)

add_ellipse(axA, P_before, facecolor="none", edgecolor=NEUTRAL_GRAY, lw=0.9,
            ls=(0, (4, 2.4)), alpha=0.85, zorder=2)
a_post, b_post, ang_post = add_ellipse(
    axA, P_after, facecolor=tint(SLATE, 0.86), edgecolor=SLATE, lw=2.0, zorder=4)

# the two lines of sight, receiver -> satellite (Nova's sign constraint). Kept
# SHORT: they read as directions through the waist, and a long arrow lands in the
# only clear space the two numeric labels have.
LOS_LEN = 58.0
for k, az in enumerate(az_los):
    e = az_to_en(az)
    axA.annotate("", xy=tuple(e * LOS_LEN), xytext=(0, 0), zorder=6,
                 arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.15,
                                 shrinkA=0, shrinkB=0, mutation_scale=7.5))
    # An arrow into the LOWER half runs at the numeric note that lives in the
    # bottom-right, so its label goes hard left instead of at the tip.
    if e[1] < 0:
        lp, ha = e * (LOS_LEN * 0.75) + np.array([-26.0, 0.0]), "right"
    else:
        lp, ha = e * (LOS_LEN + 10), ("left" if e[0] > 0 else "right")
    axA.text(lp[0], lp[1], f"sat {k + 1}", color=TEAL, fontsize=FS, zorder=7,
             ha=ha, va="center")

# top left: the direction they leave open, led to the shared WNW tip
axA.annotate(f"the direction they leave open:\n"
             f"{OPEN_B:.1f} $\\to$ {OPEN_A:.1f} m ({OPEN_X:.2f}$\\times$)",
             xy=tuple(-open_dir * OPEN_B * 1.02), xytext=(-116, 118),
             color=INK, fontsize=FS, ha="left", va="top", zorder=8,
             arrowprops=leader(NEUTRAL_GRAY, rad=0.22))

# bottom right: where the information actually landed, led to the thin ESE flank
# wrapped short and raised so its y-band stays clear of the gray corner note:
# right-aligned at 122 it must not reach left past the corner note's right edge.
axA.annotate(f"where the lines of\nsight add information:\n"
             f"{MINOR_B:.1f} $\\to$ {MINOR_A:.1f} m ({MINOR_X:.1f}$\\times$)",
             xy=tuple(open_dir * 45 - minor_dir * b_post), xytext=(122, -58),
             color=SLATE, fontsize=FS, ha="right", va="top", zorder=8,
             arrowprops=leader(SLATE, rad=0.24))

axA.text(122, 122, "(a)", fontsize=7.6, color=INK, ha="right", va="top")
axA.text(-116, -118, f"prior (dashed) $\\to$ posterior\n"
                     f"$t = {EPOCH_T:.0f}$ s, {N_SATS} satellites visible",
         fontsize=FS, color=NEUTRAL_GRAY, ha="left", va="bottom", zorder=8)

# ═════ (b) the loose filter, same epoch ══════════════════════════════════════
# The panel is square but NOT centred on the ellipse: the closing note needs a
# band BELOW the outer circle (anything past |y| = 292 is guaranteed clear of
# it), and the matching band above would otherwise sit empty.
# The bottom band must clear the outer circle (|y| > 292 is guaranteed free of
# it) AND hold the four-line closing note; at LIM_B = 400 the fourth line, added
# for SableC9's constellation qualifier, pushed the block into the arc.
LIM_B, TOP_B = 430.0, 335.0
BOT_B = TOP_B - 2 * LIM_B
axB.set(xlim=(-LIM_B, LIM_B), ylim=(BOT_B, TOP_B),
        xticks=[-300, -150, 0, 150, 300], yticks=[-300, -150, 0, 150, 300])
axB.set_xlabel("east (m)", fontsize=7.4)
axB.set_ylabel("north (m)", fontsize=7.4, labelpad=1.5)

# the same two satellites: visible, and unusable at a position-level interface.
# All of panel (b) is UNFILLED -- the first version filled the outer ring and
# swallowed both the inner rings and these two lines.
for az in az_los:
    e = az_to_en(az)
    axB.plot([0, e[0] * 320], [0, e[1] * 320], color=NEUTRAL_GRAY, lw=0.8,
             ls=(0, (1.4, 2.2)), alpha=0.7, zorder=2)

for k, ((sn, se), t) in enumerate(zip(ring_sig, RING_T)):
    last = k == len(RING_T) - 1
    axB.add_patch(Ellipse((0, 0), 2 * se, 2 * sn, angle=0, facecolor="none",
                          edgecolor=NEUTRAL_GRAY, lw=1.5 if last else 0.7,
                          ls="-",
                          alpha=1.0 if last else 0.55, zorder=3))
    axB.text(0, sn + 12, f"$t = {t:.0f}$ s", fontsize=6.8, color=NEUTRAL_GRAY,
             ha="center", va="bottom", zorder=6)

# the tight posterior at THIS panel's scale -- the only honest way to compare two
# panels that cannot share one axis range. Labelled by ADJACENCY, no leader.
add_ellipse(axB, P_after, facecolor=SLATE, edgecolor=SLATE, lw=1.4, zorder=6)
# short enough to sit in the clear annulus between the inner ring and the outer
# circle: any longer label placed here crosses one or the other.
# Struck by the t = 420 circle where it sat. A WBOX here was WORSE -- it punched
# a hole in the circle, which is the same collision one layer down. Instead the
# label is SHORTENED to two nine-character lines so it fits the clear annulus
# between the two rings with ~25 units of margin either side, and it needs no box
# and no leader: the ellipse is the only slate object in the panel, so colour
# alone identifies it.
axB.text(25, -125, "panel (a)\nposterior", color=SLATE, fontsize=FS,
         ha="left", va="top", zorder=9)

axB.text(LIM_B - 12, TOP_B - 8, "(b)", fontsize=7.6, color=INK, ha="right", va="top")
# SableC9's constraint (d): a satellite COUNT taken from this synthetic
# scenario must name the constellation it came from, because a real
# multi-constellation receiver sees more. Carried here, once, for both panels.
axB.text(LIM_B - 12, BOT_B + 12, bbox=WBOX, s=f"the same {N_SATS} satellites are visible (dotted);\n"
                    f"a standalone fix needs four, and four\n"
                    f"return at $t = {REOPEN_T:.0f}$ s. Counts are for this\n"
                    f"idealized constellation.",
         fontsize=FS, color=NEUTRAL_GRAY, ha="right", va="bottom", zorder=8)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "cache": "book/figures/data/09_partial_visibility.npz",
        "cache_prov": "book/figures/data/09_partial_visibility.prov.json",
        "cache_sha256": hashlib.sha256((DATA / "09_partial_visibility.npz").read_bytes()).hexdigest(),
        "diagnostic_refresh_scope": "The released full-position NEES refresh changes no ellipse, direction, or accuracy array drawn here. This figure does not draw NEES or assert calibration.",
        "generator": "sim.gnss_scenario scenario 'tc_urban_drive' (Sable) + the tight/loose "
                     "tracker comparison (Cody, book/code/09_partial_visibility.py)",
        "note": "SYNTHETIC -- the caption must disclose it, and per SableC9's "
                "constraint (d) every satellite COUNT drawn from this scenario names "
                "the constellation it came from (an idealized Walker set; a real "
                "multi-constellation receiver sees more). Drawn epoch t = 420 s, two "
                "satellites visible and both used. Panel (a) draws "
                "`ellipse_P_before/after_2x2`, WHAT THE FILTER DID -- NovaC9's ruling, "
                "and the pair every headline scalar describes. FLAG RAISED HERE AND NOW "
                "CLOSED: the cache's `panel_prior/posterior_3x3` demonstration, "
                "documented as built so this figure could draw a case in which "
                "'unchanged across the lines of sight' is literally true, did not "
                "deliver that property as first emitted (prior diag(7156.2, 7156.2, "
                "954.4) is isotropic in the horizontal but not in the clock, and the "
                "invisible combination is the null direction of [-u | 1], which mixes "
                "position and clock at 0.279 m per metre, so the direction tightened "
                "84.6 -> 67.5 m). CodyC9 re-emitted the prior isotropic over all three "
                "elements on 2026-07-29; "
                "`panel_null_direction_sigma_before_over_after_x` is now exactly "
                "1.000000 and 113 other keys are bit-identical, so nothing in this "
                "figure redraws. THE NUANCE THAT SURVIVES THE FIX, and it is the "
                "reason their re-emit published two keys: the exact invariance belongs "
                "to the COMBINATION in (north, east, clock), not to the horizontal "
                "ellipse a top-down panel can draw. The drawn horizontal direction "
                "still tightens by `panel_drawn_horizontal_sigma_before_over_after_x` "
                "= 1.0381, so a caption reading 'exactly unchanged' beside a visibly "
                "tightening ellipse would be a caption-versus-drawing defect seeded BY "
                "the fix; 'essentially unchanged' is the supported wording. No purely "
                "horizontal direction is exactly preserved while the clock is a free "
                "state. Every printed number is a cached scalar; the ellipse "
                "orientations come from eigendecomposing the cached matrices. NO HDOP "
                "LABEL ANYWHERE (SableC9 constraint (c): DOP is infinite below four "
                "satellites, which is correct rather than a bug), and the "
                "`los_info_ratio_*` keys are NOT used or annotated here (constraints "
                "(a)/(b): that ratio assumes a known clock, while these ellipses are "
                "filter covariances that carry the clock, so pairing them in one panel "
                "would be a caption-versus-cache mismatch). Panel (b) keeps the two "
                "satellites on the page (dotted) and names the epoch at which four "
                "return, discharging the FIGREQ's assert-by-omission check both ways.",
    },
    seed=int(z["seed"]) if "seed" in z.files else 20260729,
    params={
        "epoch_index": EPOCH_I, "epoch_t_s": EPOCH_T, "n_satellites": N_SATS,
        "ellipse_pair_drawn": "ellipse_P_before_2x2 / ellipse_P_after_2x2 (captured)",
        "ellipse_pair_rejected": "panel_prior_3x3 / panel_posterior_3x3 (see note)",
        "minor_axis_m": [MINOR_B, MINOR_A], "minor_axis_shrink_x": MINOR_X,
        "unconstrained_sigma_m": [OPEN_B, OPEN_A], "unconstrained_sigma_ratio_x": OPEN_X,
        "unconstrained_clock_component_m_per_m": CLOCK_PER_M,
        "los_azimuths_deg": az_los.tolist(), "pseudorange_sigma_m": sig_pr.tolist(),
        "loose_growth_rings_t_s": RING_T,
        "loose_growth_rings_sigma_ne_m": [list(r) for r in ring_sig],
        "sky_closed_t_s": SKY_CLOSED_T, "reopen_t_s": REOPEN_T,
        "panel_limits_m": [LIM_A, LIM_B],
    },
)
