"""fig:pa-dp-cost -- the measurement cost of privacy, drawn (sec:pa-privacy).

ANALYTIC. This figure has NO corpus, NO seed and NO dataset licence: it is a
closed form, the one the chapter's own definitionbox derives, evaluated on a
grid. Neo's spec is explicit that the caption must say "computed from the closed
form of the mechanism defined in the text" and must NOT call it synthetic data,
because a mislabel in the one chapter that cannot afford one is worse here than
anywhere else in the book.

THE COMPUTE-VS-VISUALIZE BOUNDARY, stated because it looks like an exception and
is not. Fig does not compute physics and does not invent numbers. What is
evaluated here is an algebraic identity the chapter derives in print, line by
line, in `sec:pa-privacy`'s definitionbox, and Neo's spec assigns the emission
to the figure's own emitter for exactly that reason. Every symbol below appears
in that box; nothing is modelled, fitted or assumed.

MECHANISM (identical to the definitionbox, by construction -- a figure of a
different mechanism from the text is the caption-versus-drawing defect class):
randomized response with truth probability gamma.
    eps   = ln((1 + gamma) / (1 - gamma))     <=>   gamma = tanh(eps / 2)
    q     = (1 - gamma)/2 + gamma * p          (the reported yes-rate)
    Var   = q(1 - q) / (n gamma^2)             (the debiased estimator)
    SE    = sqrt(q(1 - q) / n) / gamma         (what both panels draw)

SCOPE NOTE RAISED TO MAESTRO: the dispatch asked for "the randomized-response
AND Laplace cases". The in-file spec, which is Neo's and is binding, defines
only randomized response, and its first correctness constraint forbids drawing a
mechanism the text does not define. `sec:pa-privacy` defines no Laplace
mechanism and no sensitivity for one, so a Laplace curve would have to invent
both. Drawn to the spec; flagged rather than silently narrowed.

WHAT IT ARGUES (one thing): the price of a privacy guarantee is arithmetic you
can do before anyone writes code, so the question "what precision does the
decision need" is answerable in advance.

LAYOUT PLAN. Two panels, one row, SHARED Y. The shared scale is the deliberate
choice here and it is the opposite of the call made on fig:pa-hardware: both
panels plot the SAME quantity (the standard error of one estimator), so a shared
axis lets the 2-point decision threshold sit at ONE height across the figure and
lets a reader carry a value from one panel to the other. On fig:pa-hardware the
two panels plot a degree and a degree per second, and sharing there would have
invited a comparison that means nothing.
  (a) SE against the privacy parameter at three population sizes. Every curve
      crosses the threshold inside the drawn range, which is what makes the
      shaded region informative rather than decorative.
  (b) SE against population at the definitionbox's own fair coin, eps = ln 3,
      with the two consequences the prose asks a reader to memorise drawn
      rather than asserted: the crossing population, and the 4x-for-half law.
  The unanswerable region is a SHADE, computed as {SE > effect_size} and never
  drawn by hand.

DOMAIN SIGN-OFF OWED: Neo -- the p_true choice (0.10, and SE is nearly
insensitive to it, which the prov records), the three drawn population sizes,
and the Laplace scope note above.

Run:  python3 figures/11_dp_cost.py
"""
import numpy as np
import matplotlib.pyplot as plt

from plotstyle import (save, cache, WARM_PALETTE, INK, NEUTRAL_GRAY, tint,
                       leader)
from provenance import write_prov

NAME = "11_dp_cost"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE

P_TRUE = 0.10          # a plausible fallback-rung rate; see the note below
EFFECT = 0.02          # the decision the PROSE prices: two percentage points
EPS_LN3 = float(np.log(3.0))
N_DRAWN = (1e3, 1e4, 1e5)


def gamma_of(eps):
    """Truth probability that buys eps, i.e. eps = ln((1+g)/(1-g)) inverted."""
    return np.tanh(eps / 2.0)


def se_of(eps, n, p=P_TRUE):
    """Standard error of the debiased rate estimator, from the definitionbox."""
    g = gamma_of(eps)
    q = (1.0 - g) / 2.0 + g * p
    return np.sqrt(q * (1.0 - q) / n) / g


def compute():
    # 200 x 200, not 400 x 400. The 2-D grid exists only to carry the four
    # monotonicity/scaling asserts, which are exactly as strong at 200, and the
    # drawn curves are evaluated from se_of() on the 1-D grids. At 400 the npz
    # is 1.29 MB of perfectly re-derivable arithmetic in a git repo; at 200 it
    # is 320 kB. A cache earns its size by being expensive to recompute, and
    # this one is not.
    eps_grid = np.geomspace(0.10, 5.0, 200)
    n_grid = np.geomspace(1e2, 1e7, 200)
    se_grid = se_of(eps_grid[:, None], n_grid[None, :])
    return {
        "eps_grid": eps_grid,
        "n_grid": n_grid,
        "se_grid": se_grid,
        "p_true": np.array(P_TRUE),
        "effect_size": np.array(EFFECT),
        "gamma_at_ln3": np.array(gamma_of(EPS_LN3)),
        "span": np.array(
            "ANALYTIC, no corpus and no seed. The closed form of the randomized-"
            "response mechanism defined in sec:pa-privacy's definitionbox, "
            "evaluated on a 200x200 grid: eps in [0.10, 5.0] and n in [1e2, 1e7], "
            "both geometric. p_true = 0.10 is a plausible fallback-rung rate and "
            "the standard error is nearly insensitive to it, because q(1-q) is "
            "pinned near 1/4 for every gamma a useful guarantee allows."),
        "definitions": np.array(
            '{"se": "sqrt(q(1-q)/n)/gamma, the standard error of the debiased '
            'rate estimator", "gamma": "tanh(eps/2), the probability the device '
            'reports the truth", "effect_size": "0.02, the two-percentage-point '
            'effect the prose prices; the shaded region is exactly {SE > this}"}'),
    }


d = cache(NAME, compute)
EPS = np.asarray(d["eps_grid"])
NGR = np.asarray(d["n_grid"])
SE = np.asarray(d["se_grid"])
P_TRUE = float(d["p_true"])
EFFECT = float(d["effect_size"])

# ── ASSERTS, one per claim the render embodies (the spec names all four).
assert abs(float(d["gamma_at_ln3"]) - 0.5) < 1e-12, \
    "gamma at eps = ln 3 is no longer the definitionbox's fair coin; the drawing " \
    "and the text would be describing different mechanisms"
for j in range(SE.shape[1]):
    assert np.all(np.diff(SE[:, j]) < 0), \
        "the standard error is no longer monotone decreasing in eps"
for i in range(SE.shape[0]):
    assert np.all(np.diff(SE[i, :]) < 0), \
        "the standard error is no longer monotone decreasing in n"
root_n = SE * np.sqrt(NGR)[None, :]
assert np.allclose(root_n, root_n[:, :1], rtol=1e-10), \
    "SE no longer scales as 1/sqrt(n) at fixed eps; panel (b)'s stated law is gone"

# the crossing population at the fair coin, SOLVED from the closed form rather
# than read off the plotted curve (a decimated series must never source a number)
g3 = gamma_of(EPS_LN3)
q3 = (1.0 - g3) / 2.0 + g3 * P_TRUE
N_CROSS = q3 * (1.0 - q3) / (g3 ** 2 * EFFECT ** 2)
assert abs(se_of(EPS_LN3, N_CROSS) - EFFECT) < 1e-12, "the crossing solve is wrong"

FS = 6.9
LBL = 7.3
TAG = 7.6

f = plt.figure(figsize=(4.88, 2.72))
gs = f.add_gridspec(1, 2, wspace=0.09, left=0.105, right=0.988,
                    bottom=0.165, top=0.905)
axE = f.add_subplot(gs[0, 0])
axN = f.add_subplot(gs[0, 1], sharey=axE)

YLIM = (2.0e-4, 1.05)
for ax in (axE, axN):
    # the unanswerable region: COMPUTED as {SE > effect_size}, never drawn by
    # hand, which is what makes it a result rather than a decoration
    ax.axhspan(EFFECT, YLIM[1], color=tint(CORAL, 0.90), lw=0, zorder=1)
    ax.axhline(EFFECT, color=CORAL, lw=0.9, ls=(0, (4.0, 2.4)), alpha=0.9,
               zorder=2)
    ax.set_yscale("log")
    ax.set_xscale("log")
    ax.set_ylim(*YLIM)
    ax.tick_params(labelsize=6.5)
    ax.grid(False)

# ══ (a) SE against the privacy parameter ════════════════════════════════════
LABELS = [r"$n=10^{3}$", r"$n=10^{4}$", r"$n=10^{5}$"]
COLS = [SLATE, TEAL, SAGE]
for n, lab, c in zip(N_DRAWN, LABELS, COLS):
    y = se_of(EPS, n)
    axE.plot(EPS, y, color=c, lw=1.5, solid_capstyle="round", zorder=6)
    # Direct labels at the right end, BELOW each curve. Above, the n = 1e3
    # label landed exactly on the coral threshold rule -- and a label struck by
    # the one reference line the panel is about is the worst place it could be.
    # Below, the vertical gap to the next curve is half a decade, which is
    # 24 pt on this panel and more than one line needs.
    axE.annotate(lab, (EPS[-1], y[-1]), xytext=(-2.0, -4.5),
                 textcoords="offset points", fontsize=6.6, color=c,
                 ha="right", va="top", zorder=8)
axE.axvline(EPS_LN3, color=NEUTRAL_GRAY, lw=0.8, ls=(0, (2.2, 2.0)), alpha=0.6,
            zorder=3)
# ANCHORED IN AXES FRACTION AND RIGHT-ALIGNED. In data coordinates on a log
# axis this ran off the panel and clipped the "3" out of "ln 3" -- a label that
# loses its own number is worse than no label.
axE.annotate("the definition's\nfair coin, "
             rf"$\varepsilon=\ln 3$",
             xy=(EPS_LN3, 3.4e-4), xytext=(0.985, 0.020),
             textcoords="axes fraction",
             fontsize=6.6, color=NEUTRAL_GRAY, ha="right", va="bottom",
             linespacing=1.30, zorder=8,
             arrowprops=leader(NEUTRAL_GRAY, rad=0.0, lw=0.6))
axE.set_xlabel(r"privacy parameter $\varepsilon$ \quad "
               r"{\footnotesize(tighter guarantee $\leftarrow$)}", fontsize=LBL)
axE.set_ylabel("standard error of the recovered rate", fontsize=LBL)
axE.set_xlim(EPS[0], EPS[-1] * 1.02)
axE.text(0.030, 0.955, "(a)", transform=axE.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top")
# The shaded region's label sits IN the shaded region, top-right, where all
# three curves have already dropped below the threshold -- measured: at
# x-fraction 0.48 the highest curve is at y-fraction 0.63 and this note stops at
# 0.79. Left of that it would be struck by the n = 1e3 curve.
axE.text(0.985, 0.955,
         "above this line the\n"
         rf"noise exceeds the"
         "\n" rf"{EFFECT * 100:.0f}-point effect:"
         "\n" rf"SE $= {EFFECT:.2f}$",
         transform=axE.transAxes, fontsize=FS, color=NEUTRAL_GRAY, va="top",
         ha="right", linespacing=1.30, zorder=8)

# ══ (b) SE against population, at the fair coin ═════════════════════════════
y3 = se_of(EPS_LN3, NGR)
axN.plot(NGR, y3, color=SLATE, lw=1.7, solid_capstyle="round", zorder=6)
axN.plot([N_CROSS], [EFFECT], marker="o", ms=4.4, color=CORAL, zorder=8)
# The note lives INSIDE the shaded region, which is semantically right as well
# as geometrically clear: it describes the populations for which the question is
# unanswerable, and the shade IS that condition.
axN.annotate(rf"below about {N_CROSS:,.0f} devices"
             "\nthe question is not\nanswerable at this size",
             xy=(N_CROSS, EFFECT), xytext=(0.150, 0.935),
             textcoords="axes fraction",
             fontsize=FS, color=NEUTRAL_GRAY, ha="left", va="top",
             linespacing=1.30, zorder=8,
             arrowprops=leader(NEUTRAL_GRAY, rad=-0.22))

# the 4x-for-half law, DRAWN rather than asserted: two marked populations whose
# errors differ by exactly two, with the ratio stated between them
N1 = 2.0e5
N2 = 4.0 * N1
S1, S2 = se_of(EPS_LN3, N1), se_of(EPS_LN3, N2)
assert abs(S1 / S2 - 2.0) < 1e-12, "the 4x-for-half law no longer holds as drawn"
axN.plot([N1, N2], [S1, S2], ls="none", marker="o", ms=3.2, mfc="white",
         mec=SLATE, mew=1.0, zorder=8)
axN.annotate("", xy=(N2, S2), xytext=(N1, S1), zorder=7,
             arrowprops=dict(arrowstyle="->", lw=0.7, color=NEUTRAL_GRAY,
                             connectionstyle="arc3,rad=-0.30"))
# ABOVE the two marks, in the wedge between the curve and the threshold rule --
# the only pocket in (b) that is clear of both.
axN.text(np.sqrt(N1 * N2), S1 * 2.7,
         r"$4\times$ the population," "\n" r"half the error",
         fontsize=6.6, color=NEUTRAL_GRAY, ha="center", va="bottom",
         linespacing=1.30, zorder=8)
axN.set_xlabel(r"devices reporting, $n$ \quad "
               rf"{{\footnotesize(at $\varepsilon=\ln 3$)}}", fontsize=LBL)
axN.set_xlim(NGR[0], NGR[-1])
axN.tick_params(axis="y", labelleft=False)
axN.text(0.030, 0.955, "(b)", transform=axN.transAxes, fontsize=TAG, color=INK,
         fontweight="bold", va="top")

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "analytic",
        "dataset": None,
        "license": None,
        "cached_arrays": ["book/figures/data/11_dp_cost.npz"],
        "generator": "the closed form of sec:pa-privacy's randomized-response "
                     "definitionbox, evaluated on a 200x200 geometric grid by "
                     "this script's own compute()",
        "formula": "gamma = tanh(eps/2); q = (1-gamma)/2 + gamma*p; "
                   "SE = sqrt(q(1-q)/n)/gamma",
        "note":
            "NOT MEASURED AND NOT SYNTHETIC DATA, and the distinction is the whole "
            "provenance question on this figure: there is no corpus, no seed and no "
            "dataset licence, because the drawing is an algebraic identity the chapter "
            "derives in print evaluated on a grid. Neo's spec is explicit that calling "
            "it synthetic data would be a mislabel in the one chapter that cannot "
            "afford one, and the caption says 'computed from the closed form of the "
            "mechanism defined in the text'. THE MECHANISM DRAWN IS THE MECHANISM THE "
            "TEXT DEFINES, symbol for symbol -- randomized response with truth "
            "probability gamma -- because a figure of a different mechanism from its "
            "own definitionbox is the caption-versus-drawing defect class. SCOPE NOTE "
            "RAISED TO MAESTRO: the dispatch asked for 'the randomized-response AND "
            "Laplace cases'; the in-file spec, which is Neo's and binding, defines only "
            "randomized response, and sec:pa-privacy defines no Laplace mechanism and "
            "no sensitivity for one, so a Laplace curve would have to invent both. "
            "Drawn to the spec and flagged rather than silently narrowed. SHARED Y IS "
            "THE DELIBERATE CHOICE and it is the opposite of the call on "
            "fig:pa-hardware: both panels here plot the SAME quantity, the standard "
            "error of one estimator, so a shared axis puts the two-point decision "
            "threshold at ONE height across the figure; on fig:pa-hardware the panels "
            "plot a degree and a degree per second and sharing would have invited a "
            "meaningless comparison. THE UNANSWERABLE REGION IS COMPUTED as "
            "{SE > effect_size}, never drawn by hand, which is what makes it a result. "
            "The crossing population in (b) is SOLVED from the closed form "
            "(n* = q(1-q)/(gamma^2 eps_eff^2), checked to 1e-12 against se_of) rather "
            "than read off the plotted curve, per the standing rule that a decimated "
            "series never sources a printed number. p_true = 0.10 is a plausible "
            "fallback-rung rate and the standard error is nearly insensitive to it, "
            "because q(1-q) is pinned near 1/4 for every gamma a useful guarantee "
            "allows; the choice is recorded here rather than implied to the reader. "
            "The 4x-for-half law in (b) is DRAWN as two marked populations whose "
            "errors differ by exactly two, and asserted to 1e-12, rather than stated "
            "in a sentence the reader has to take on trust.",
    },
    seed=None,
    params={
        "asserts": [
            "gamma(ln 3) == 0.5 to 1e-12  [pins the drawing to the box's fair coin]",
            "SE strictly decreasing in eps at every drawn n",
            "SE strictly decreasing in n at every drawn eps",
            "SE * sqrt(n) constant in n at fixed eps  [the 1/sqrt(n) law]",
            "the shaded region is exactly {SE > effect_size}, computed",
            "SE(n) / SE(4n) == 2 to 1e-12  [the law drawn in panel (b)]",
            "the crossing solve reproduces se_of(ln 3, n*) == effect_size to 1e-12",
        ],
        "p_true": P_TRUE,
        "effect_size": EFFECT,
        "eps_ln3": EPS_LN3,
        "gamma_at_ln3": float(d["gamma_at_ln3"]),
        "populations_drawn_panel_a": list(N_DRAWN),
        "eps_fixed_panel_b": EPS_LN3,
        "crossing_population_at_ln3": float(N_CROSS),
        "eps_grid": [float(EPS[0]), float(EPS[-1]), int(EPS.size)],
        "n_grid": [float(NGR[0]), float(NGR[-1]), int(NGR.size)],
    },
)
