"""Figure: the information that separates the two sides of a street
(fig:cs-visibility), sec:cs-sidestreet.

VISUALIZE-ONLY. Every satellite position, every visibility boolean and every
geometry parameter is read from the committed cache
`book/figures/data/10_visibility.npz` (Cody, ruled by CH10-R3). Nothing here
decides which satellite is blocked.

REDUNDANCY GUARD, and it is the reason this figure has the form it has (Nova's
in-file spec): Ch5's fig:gnss-canyon-asymmetry ALREADY draws the street in
cross-section with two candidate pavements. Ch5 ILLUSTRATES the geometry; this
figure COMPUTES it. So there is no street here, in elevation or in plan -- two
sky plots and a disagreement strip, and the caption crefs Ch5 for the picture.

ONE DISPLAY-SIDE COMPUTATION, disclosed: the shaded facade mask. The cache
ships the mask RULE as a string (`mask_rule`) and the per-satellite verdicts,
but not the mask boundary as a curve, and without the boundary a reader cannot
see WHY a satellite is blocked. So the script evaluates the cache's own
published rule on an azimuth grid to draw the boundary, and then ASSERTS that
the same evaluation reproduces all sixteen cached booleans (8 satellites x 2
candidates) exactly. If the emitter ever changes the rule, this script fails
instead of drawing a boundary that disagrees with the marks.

SYNTHETIC, and the caption must say so: the constellation is Cody's Walker
24/6/2 sky at one epoch, not a real almanac.

THE G01/G14 FLAG IS DISCHARGED. In the first emission those two satellites sat
at the SAME sky position to 5e-5 deg of azimuth, which is one line of sight and
not a near miss, so this figure had to draw them as a single marker carrying
both names. The cache owner re-chose the epoch: the re-emission publishes
`min_pair_separation_deg` (7.00 deg here) and its span records that t = 450 s
is "the first at which no two visible satellites share a line of sight". The
grouping code below is KEPT, because it is what would catch a regression, but
on this cache it produces eight groups of one and the drawing has eight marks.

Run:  python3 book/figures/10_visibility.py
"""
import numpy as np

from plotstyle import fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "10_visibility"
z = np.load(DATA / f"{NAME}.npz", allow_pickle=True)

SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

az = np.asarray(z["sat_az_deg"], float)
el = np.asarray(z["sat_el_deg"], float)
sid = [str(s) for s in z["sat_id"]]
vis = {"a": np.asarray(z["visible_side_a"], bool),
       "b": np.asarray(z["visible_side_b"], bool)}
STREET_AZ = float(z["street_azimuth_deg"])
W = float(z["street_width_m"])
H = float(z["facade_height_m"])
OFF = {"a": float(z["candidate_offset_a_m"]), "b": float(z["candidate_offset_b_m"])}
N_DISAGREE = int(z["n_disagree"])


def mask_elevation_deg(az_deg, offset_m):
    """The cache's own `mask_rule`, evaluated: the minimum elevation a line of
    sight at this azimuth needs to clear the facade its ground track heads
    toward. d = W/2 - offset toward the +sin side, W/2 + offset toward the -sin
    side."""
    s = np.sin(np.radians(az_deg - STREET_AZ))
    d = np.where(s >= 0.0, W / 2.0 - offset_m, W / 2.0 + offset_m)
    return np.degrees(np.arctan2(H * np.abs(s), np.maximum(d, 1e-9)))


# --- the assert that makes the drawn boundary trustworthy --------------------
for side, off in OFF.items():
    recomputed = el >= mask_elevation_deg(az, off)
    assert np.array_equal(recomputed, vis[side]), (side, recomputed, vis[side])
assert int(np.sum(vis["a"] ^ vis["b"])) == N_DISAGREE

# satellites at the same line of sight are ONE marker carrying both names
GROUP_TOL_DEG = 0.05
groups, used = [], np.zeros(len(az), bool)
for i in range(len(az)):
    if used[i]:
        continue
    same = np.where((np.abs(az - az[i]) < GROUP_TOL_DEG)
                    & (np.abs(el - el[i]) < GROUP_TOL_DEG))[0]
    used[same] = True
    groups.append(list(same))

AZG = np.linspace(0, 360, 721)

# WHICH LABELS HANG INWARD. Screen radius is (90 - el)/90 with the zenith at the
# centre, so a mark near the rim has no room outside it, and of two marks on the
# same bearing the inner one must go inward or its name lands on the outer one.
RFRAC = (90.0 - el) / 90.0
PX, PY = RFRAC * np.sin(np.radians(az)), RFRAC * np.cos(np.radians(az))
INWARD = RFRAC > 0.80
for i in range(len(az)):
    for j in range(len(az)):
        if i != j and RFRAC[j] > RFRAC[i] and \
                np.hypot(PX[i] - PX[j], PY[i] - PY[j]) < 0.13:
            INWARD[i] = True

f, axes = plt.subplots(1, 2, figsize=(5.15, 3.30),
                       subplot_kw={"projection": "polar"})
f.subplots_adjust(left=0.035, right=0.965, top=0.845, bottom=0.345, wspace=0.30)

SIDE_LABEL = {"a": "candidate on the west pavement",
              "b": "candidate on the east pavement"}

for ax, side in zip(axes, ("a", "b")):
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)          # azimuth clockwise from north
    ax.set_rlim(90, 0)                  # zenith at the centre, horizon at rim
    ax.set_rticks([30, 60])
    ax.set_yticklabels([])
    ax.set_xticks(np.radians([0, 90, 180, 270]))
    ax.set_xticklabels(["N", "E", "S", "W"], fontsize=6.6, color=NEUTRAL_GRAY)
    ax.tick_params(pad=0.5)
    ax.grid(color=NEUTRAL_GRAY, alpha=0.22, lw=0.35)
    ax.spines["polar"].set_color(NEUTRAL_GRAY)
    ax.spines["polar"].set_linewidth(0.6)

    # the sky this candidate can see: everything ABOVE the facade mask. The
    # lens runs along the street (where the mask is zero) and bulges toward the
    # FAR facade, so it flips side between the two panels -- which is the whole
    # figure in one shape.
    m = mask_elevation_deg(AZG, OFF[side])
    ax.fill_between(np.radians(AZG), np.full_like(m, 90.0), m,
                    color=tint(TEAL, 0.90), lw=0, zorder=1)
    ax.plot(np.radians(AZG), m, color=tint(TEAL, 0.45), lw=0.7, zorder=2)

    for grp in groups:
        i = grp[0]
        seen = bool(vis[side][i])
        disagrees = bool(vis["a"][i] ^ vis["b"][i])
        col = TEAL if seen else CORAL
        ax.plot([np.radians(az[i])], [el[i]], marker="o" if seen else "x",
                ms=4.6 if seen else 4.2, mew=1.3,
                color=col if seen else tint(CORAL, 0.25),
                mfc=col if seen else "none", zorder=6)
        name = "/".join(sid[j] for j in grp)
        # Clear label lanes in axes coordinates, with short leaders to the
        # unchanged satellite positions. Each panel has a different lens.
        label_xy = {"G13": (0.31, 0.64), "G02": (0.80, 0.68),
                    "G01": (0.33, 0.28), "G14": (0.72, 0.13),
                    "G17": (0.57, 0.35), "G24": (0.31, 0.45),
                    "G05": (0.83, 0.45), "G10": (0.17, 0.46)}
        if side == "b":
            label_xy.update(G13=(0.17, 0.70), G02=(0.70, 0.66),
                            G01=(0.62, 0.28), G14=(0.67, 0.13),
                            G17=(0.66, 0.42), G24=(0.40, 0.61))
        ax.annotate(name, xy=(np.radians(az[i]), el[i]),
                    xytext=label_xy[sid[i]], textcoords="axes fraction",
                    fontsize=6.4, zorder=7, ha="center", va="center",
                    color=INK if disagrees else NEUTRAL_GRAY,
                    fontweight="bold" if disagrees else "normal",
                    arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY,
                                    lw=0.4, shrinkA=3.0, shrinkB=3.0))

    # pad 13 -> 19: the polar "N" tick label sits above the ring and printed
    # INTO the title's second word ("...the west pavement" struck through at
    # its "the"; Vista 2026-08-26)
    ax.set_title(SIDE_LABEL[side], fontsize=7.0, color=INK, pad=19.0)

# encoding key + the disagreement strip: the quantity the method rests on
disagree = [sid[i] for i in range(len(sid)) if vis["a"][i] ^ vis["b"][i]]
f.text(0.5, 0.205,
       r"\textbf{they disagree about %d of %d satellites: %s}"
       % (N_DISAGREE, len(sid), ", ".join(disagree)),
       ha="center", va="center", fontsize=7.2, color=INK)
f.text(0.5, 0.128,
       "filled $=$ visible \\quad $\\times$ $=$ blocked by a facade "
       "\\quad tinted $=$ the sky this candidate can see",
       ha="center", va="center", fontsize=6.5, color=NEUTRAL_GRAY)
f.text(0.5, 0.055,
       r"%g\,m facades %g\,m apart, candidates $\pm$%g\,m from the centreline;"
       "\n"
       r"blocked unless $\tan\varepsilon \geq h\,|\sin(\alpha - "
       r"\alpha_{\mathrm{street}})|/d$" % (H, W, abs(OFF["b"])),
       ha="center", va="center", fontsize=6.4, color=NEUTRAL_GRAY)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.gnss_constellation Walker 24/6/2 at 48.85 N 2.35 E, "
                     "one reception epoch, analytic two-facade elevation mask",
        "dataset": "no corpus: synthetic sky, synthetic canyon "
                   "(disclosed in the caption)",
        "version": "book/code/ch10 -> 10_visibility.npz",
        "license": "n/a (generated)",
        "cached_array": f"book/figures/data/{NAME}.npz",
        "cache_key": "sat_az_deg, sat_el_deg, sat_id, visible_side_a, "
                     "visible_side_b, n_disagree, street_azimuth_deg, "
                     "street_width_m, facade_height_m, candidate_offset_{a,b}_m, "
                     "mask_rule",
        "note": "Two candidate positions differing ONLY in which pavement they "
                "stand on, evaluating one satellite set at one epoch under the "
                "cache's own mask rule. GEOMETRY ONLY: no 3-D building model, no "
                "reflections, no position estimate is drawn snapping to a side. "
                "The shaded mask boundary is this script's evaluation of the "
                "cache's published `mask_rule` on an azimuth grid, ASSERTED to "
                "reproduce all 16 cached booleans exactly -- a display transform "
                "of a published definition, never a second computation of the "
                "physics. The G01/G14 shared-line-of-sight FLAG is DISCHARGED: "
                "the owner re-chose the epoch and the cache now publishes "
                "min_pair_separation_deg = %.2f deg, so all %d satellites are "
                "separate marks. The grouping code is kept as a regression "
                "guard. " % (float(z["min_pair_separation_deg"]), len(sid))
                + str(z["span"]),
    },
    seed=None,
    params={
        "street_azimuth_deg": STREET_AZ,
        "street_width_m": W,
        "facade_height_m": H,
        "candidate_offsets_m": [OFF["a"], OFF["b"]],
        "n_satellites": len(sid),
        "n_visible_side_a": int(z["n_visible_side_a"]),
        "n_visible_side_b": int(z["n_visible_side_b"]),
        "n_disagree": N_DISAGREE,
        "disagreeing_satellites": disagree,
        "mask_rule": str(z["mask_rule"]),
        "coincident_satellite_groups": [[sid[j] for j in g]
                                        for g in groups if len(g) > 1],
    },
)
