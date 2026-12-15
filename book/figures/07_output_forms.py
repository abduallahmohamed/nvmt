"""Figure: the same ambiguous motion instant under four output forms
(fig:mm-output-forms), sec:mm-output.

ILLUSTRATION, not measured data -- disclosed in the caption and tagged in the
figure. There is no cache behind it and there should not be: the object being
drawn is the SHAPE of four output distributions, which is a definition rather
than a measurement. The only randomness is the sample cloud in panel (d), drawn
from the mixture that panel (c) states, under the fixed seed recorded below.

THE INSTANT, chosen so the four forms actually differ: a walker reaches a corner
having approached along one corridor, and the next window's displacement is
genuinely bimodal -- left or right, not the average of the two. That is what
makes a point estimate wrong rather than merely imprecise: a model trained with
a squared-error loss on a bimodal target predicts the mean of the modes, which
here is straight into the wall.

WHAT EACH PANEL SAYS, in the order the section argues them: (a) a point, so the
fusion must assume a covariance; (b) a mean with a predicted covariance, so the
filter can weight the update -- the rung this book builds on, and the one drawn
with the hero weight; (c) a two-component mixture, which a unimodal filter must
collapse or branch; (d) a sample cloud, which a filter cannot consume directly.

LAYOUT PLAN: four equal panels on one shared geometry (same corridor scaffold,
same corner, same axes), so only the representation changes across the row.
Scaffold is gray and recessive; the model's output is teal in every panel; the
form name sits above each panel and the consequence for the filter below it, so
no label ever lands on a mark.

Run:  python3 book/figures/07_output_forms.py
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Polygon

from plotstyle import fig, save, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov

SEED = 20260728
TEAL, CORAL = WARM_PALETTE[2], WARM_PALETTE[1]

# ── the instant, as geometry (an illustration defines its own figure) ────────
CORNER = np.array([0.0, 0.0])
LEFT = np.array([-0.92, 0.42])          # displacement if the walker turns left
RIGHT = np.array([0.92, 0.42])          # ...and if it turns right
W_LEFT, W_RIGHT = 0.55, 0.45            # the mixture weights panel (c) states
MEAN = W_LEFT * LEFT + W_RIGHT * RIGHT  # what a squared-error loss returns
COV_WIDE = np.array([[0.20, 0.0], [0.0, 0.045]])    # the unimodal fit's spread
COV_MODE = np.array([[0.055, 0.012], [0.012, 0.030]])

f, axes = fig(1, 4, figsize=(5.25, 1.95),
              gridspec_kw={"wspace": 0.10, "left": 0.012, "right": 0.988,
                           "top": 0.78, "bottom": 0.215})

PANELS = [
    ("point", "the fusion must\nassume a covariance"),
    ("Gaussian", "the filter can\nweight the update"),
    ("mixture", "a unimodal filter must\ncollapse it or branch"),
    ("samples", "cannot be consumed\ndirectly"),
]


def scaffold_corridor(ax):
    """The shared setting: the corridor walked so far and the two it opens onto."""
    for end in (LEFT, RIGHT):
        ax.add_patch(Polygon(
            [CORNER + (0, -0.02), CORNER + end * 1.45 + (0, 0.20),
             CORNER + end * 1.45 - (0, 0.20)],
            closed=True, facecolor="#EBEBEB", edgecolor="none", zorder=0))
    ax.plot([0, 0], [-1.22, -0.03], "-", color=NEUTRAL_GRAY, lw=1.5, alpha=0.45,
            solid_capstyle="round", zorder=1)
    ax.plot(*CORNER, "o", color=NEUTRAL_GRAY, ms=3.4, alpha=0.7, zorder=2)
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.35, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")


def ellipse(ax, mu, cov, color, alpha, lw, nsig=2.0, zorder=4):
    vals, vecs = np.linalg.eigh(cov)
    order = vals.argsort()[::-1]
    vals, vecs = vals[order], vecs[:, order]
    ang = np.degrees(np.arctan2(vecs[1, 0], vecs[0, 0]))
    w, h = 2 * nsig * np.sqrt(vals)
    ax.add_patch(Ellipse(mu, w, h, angle=ang, facecolor=tint(color, 0.80),
                         edgecolor=color, lw=lw, alpha=alpha, zorder=zorder))


for k, (ax, (form, consequence)) in enumerate(zip(axes, PANELS)):
    scaffold_corridor(ax)
    hero = (k == 1)                       # the rung the book builds on

    if k == 0:                            # a point, and it is the WRONG point
        ax.annotate("", xy=MEAN, xytext=CORNER,
                    arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.6,
                                    shrinkA=1, shrinkB=0))
        ax.plot(*MEAN, "o", color=TEAL, ms=6.0, zorder=5)

    elif k == 1:                          # a mean with a covariance it predicts
        ellipse(ax, MEAN, COV_WIDE, TEAL, 0.95, 1.4)
        ax.annotate("", xy=MEAN, xytext=CORNER,
                    arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.9,
                                    shrinkA=1, shrinkB=0))
        ax.plot(*MEAN, "o", color=TEAL, ms=6.4, zorder=5)

    elif k == 2:                          # two weighted components
        for mu, w in ((LEFT, W_LEFT), (RIGHT, W_RIGHT)):
            ellipse(ax, mu, COV_MODE, TEAL, 0.45 + 0.75 * w, 0.8 + 1.4 * w)
            ax.plot(*mu, "o", color=TEAL, ms=3.2 + 4.0 * w, zorder=5)
            ax.text(mu[0], mu[1] + 0.49, rf"${w:.2f}$", color=TEAL, fontsize=6.4,
                    ha="center", va="bottom", zorder=6)

    else:                                 # a cloud drawn from that same mixture
        rng = np.random.default_rng(SEED)
        pick = rng.random(160) < W_LEFT
        pts = np.where(pick[:, None],
                       rng.multivariate_normal(LEFT, COV_MODE, 160),
                       rng.multivariate_normal(RIGHT, COV_MODE, 160))
        ax.plot(pts[:, 0], pts[:, 1], ".", color=TEAL, ms=2.2, alpha=0.55,
                mew=0, zorder=4, clip_on=False)

    ax.text(0.5, 1.02, form, transform=ax.transAxes, fontsize=8.0,
            fontweight="bold" if hero else "normal",
            color=TEAL if hero else INK, ha="center", va="bottom")
    ax.text(0.5, -0.015, consequence, transform=ax.transAxes, fontsize=6.5,
            color=TEAL if hero else NEUTRAL_GRAY, ha="center", va="top",
            linespacing=1.4)
    ax.text(0.02, 1.23, f"({'abcd'[k]})", transform=ax.transAxes, fontsize=7.0,
            color=NEUTRAL_GRAY, ha="left", va="bottom")

# the one takeaway annotation, on the panel that earns it: the point estimate
# lands where the walker cannot go
axes[0].annotate("the mean of\ntwo turns is\nnot a turn",
                 xy=(MEAN[0] - 0.13, MEAN[1] - 0.03), xytext=(-0.80, -0.72),
                 fontsize=6.3, color=CORAL, ha="center", va="center",
                 linespacing=1.4,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=CORAL,
                                 connectionstyle="arc3,rad=0.28"))
f.text(0.988, 0.008, "illustration, not measured data", fontsize=6.2,
       color=NEUTRAL_GRAY, ha="right", va="bottom", style="italic")

save(f, "07_output_forms")

write_prov(
    "07_output_forms",
    script="book/figures/07_output_forms.py",
    data_source={
        "kind": "illustration",
        "generator": "book/figures/07_output_forms.py (geometry defined in-script)",
        "note": "ILLUSTRATION, no cache and no measured data -- disclosed in the "
                "caption and tagged in the figure. The object drawn is the SHAPE "
                "of four output distributions at one deliberately ambiguous "
                "instant (a corner, where the next window's displacement is "
                "bimodal). Panel (a)'s point sits at the weighted mean of the two "
                "modes, which is what a squared-error loss returns on a bimodal "
                "target. Panel (d)'s cloud is sampled from the same mixture panel "
                "(c) states, under the fixed seed recorded here. Warm palette; "
                "the Gaussian rung carries the hero weight because it is the one "
                "the book builds on.",
    },
    seed=SEED,
    params={
        "corner": CORNER.tolist(),
        "mode_displacements_m": {"left": LEFT.tolist(), "right": RIGHT.tolist()},
        "mixture_weights": {"left": W_LEFT, "right": W_RIGHT},
        "point_estimate": MEAN.tolist(),
        "cov_unimodal": COV_WIDE.tolist(),
        "cov_per_mode": COV_MODE.tolist(),
        "n_samples_panel_d": 160,
        "ellipse_nsigma": 2.0,
    },
)
