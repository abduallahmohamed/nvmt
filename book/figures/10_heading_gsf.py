"""Figure: a heading belief that is genuinely multimodal (fig:cs-heading-gsf),
sec:cs-attitude.

ANALYTIC, not data and not a simulation. There is no corpus behind this figure
and there is no seed: it evaluates a mixture whose parameters are STIPULATED
here, in the script, to teach the SHAPE of the idea the chapter signposts. The
same provenance kind as fig:pa-dp-cost -- `kind = "analytic"` -- because
calling stipulated illustration parameters "synthetic data" would imply a
generator that could have produced other numbers, and these could not.

THE OVERLAY IS THE ARGUMENT, and the spec requires it to be a genuine moment
match rather than an eyeballed curve. It is computed from the mixture's own
weights, means and variances and ASSERTED against a numerical integration of
the drawn mixture, to 1e-6.

WHY A LINEAR HEADING AXIS IS LEGITIMATE HERE: heading is circular, and a moment
match on a circular quantity is not a linear one. The drawn mixture's entire
mass sits inside one turn with no wrap, so the linear match is exact for what
is drawn. The script asserts the no-wrap condition rather than assuming it.

NOTHING HERE IMPLIES THE BOOK IMPLEMENTS A GAUSSIAN-SUM FILTER. The panel says
signposted, the caption says signposted, and no update equation appears.

Run:  python3 book/figures/10_heading_gsf.py
"""
import numpy as np

from plotstyle import (fig, save, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX, tint)
from provenance import write_prov

NAME = "10_heading_gsf"
SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]

# --- the stipulated mixture (illustration parameters, not measurements) ------
MU = np.array([-70.0, 80.0])          # deg, two hypotheses a walker could hold
SD = np.array([18.0, 22.0])           # deg
W0 = np.array([0.55, 0.45])           # at boot: the evidence supports both
W1 = np.array([0.93, 0.07])           # after evidence: one hypothesis survives

X = np.linspace(-180.0, 180.0, 2401)


def mixture(w):
    comps = np.array([wi * np.exp(-0.5 * ((X - m) / s) ** 2) / (s * np.sqrt(2 * np.pi))
                      for wi, m, s in zip(w, MU, SD)])
    return comps, comps.sum(axis=0)


def moment_match(w):
    """Mean and standard deviation of the mixture, in closed form."""
    m = float(np.sum(w * MU))
    v = float(np.sum(w * (SD ** 2 + MU ** 2)) - m ** 2)
    return m, np.sqrt(v)


# --- asserts: the overlay is a real moment match, and nothing wraps ----------
assert np.isclose(W0.sum(), 1.0) and np.isclose(W1.sum(), 1.0)
assert (MU - 4 * SD > -180).all() and (MU + 4 * SD < 180).all(), "mixture wraps"
XCHK = np.linspace(-900.0, 900.0, 360001)   # dense AND wide: the check must be
for w in (W0, W1):                          # limited by neither the drawing
                                            # grid nor the truncated tails
    dens = sum(wi * np.exp(-0.5 * ((XCHK - m) / s) ** 2) / (s * np.sqrt(2 * np.pi))
               for wi, m, s in zip(w, MU, SD))
    m_num = float(np.trapezoid(XCHK * dens, XCHK))
    v_num = float(np.trapezoid((XCHK ** 2) * dens, XCHK)) - m_num ** 2
    m_cf, s_cf = moment_match(w)
    assert abs(m_num - m_cf) < 1e-6, (m_num, m_cf)
    assert abs(np.sqrt(v_num) - s_cf) < 1e-6, (np.sqrt(v_num), s_cf)

f, axes = fig(1, 2, figsize=(5.0, 2.55), sharey=True,
              gridspec_kw={"wspace": 0.14, "left": 0.075, "right": 0.985,
                           "top": 0.855, "bottom": 0.185})

PANELS = [(W0, "before evidence arrives", "(a)"),
          (W1, "after evidence arrives", "(b)")]
YMAX = 0.0
for w, _, _ in PANELS:
    YMAX = max(YMAX, mixture(w)[1].max())
YMAX *= 1.92

for ax, (w, title, tag) in zip(axes, PANELS):
    comps, dens = mixture(w)
    mu_fit, sd_fit = moment_match(w)
    gauss = np.exp(-0.5 * ((X - mu_fit) / sd_fit) ** 2) / (sd_fit * np.sqrt(2 * np.pi))

    ax.fill_between(X, 0, dens, color=tint(SLATE, 0.86), lw=0, zorder=2)
    ax.plot(X, dens, color=SLATE, lw=1.5, zorder=4)
    for c in comps:
        ax.plot(X, c, color=tint(SLATE, 0.45), lw=0.7, ls=(0, (2.4, 1.6)), zorder=3)
    ax.plot(X, gauss, color=CORAL, lw=1.4, ls=(0, (4.5, 1.8)), zorder=5)
    ax.plot([mu_fit, mu_fit], [0, YMAX * 0.50], color=CORAL, lw=0.8,
            ls=":", zorder=5)

    for wi, m in zip(w, MU):
        ax.text(m, np.interp(m, X, dens) + YMAX * 0.045, f"{wi:.0%}".replace("%", "\\%"),
                fontsize=6.4, color=SLATE, ha="center", va="bottom", zorder=6)

    ax.set_xlim(-180, 180)
    ax.set_ylim(0, YMAX)
    ax.set_xticks([-180, -90, 0, 90, 180])
    ax.set_yticks([])
    ax.tick_params(labelsize=6.8)
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("heading hypothesis (deg)", fontsize=7.4)
    ax.text(0.0, 1.03, "%s %s" % (tag, title), transform=ax.transAxes,
            fontsize=7.0, color=INK, ha="left", va="bottom")

axes[0].set_ylabel("belief", fontsize=7.4, labelpad=6)

mu0, sd0 = moment_match(W0)
axes[0].annotate("the fitted mean sits at $%.0f^\\circ$,\nwhere no hypothesis has weight"
                 % mu0,
                 xy=(mu0, YMAX * 0.30), xytext=(-176, YMAX * 0.735),
                 fontsize=6.4, color=INK, ha="left", va="top", linespacing=1.4,
                 bbox=WBOX, zorder=8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=tint(CORAL, 0.25),
                                 connectionstyle="arc3,rad=-0.25"))
mu1, sd1 = moment_match(W1)
surv = int(np.argmax(W1))
# the honest reading of panel (b): collapse moves the fit onto the surviving
# hypothesis but does NOT make it that hypothesis, and the figure says by how
# much. Both numbers come from the moment match, not from the eye.
assert sd1 > 2.0 * SD[surv], (sd1, SD[surv])
axes[1].text(176, YMAX * 0.995,
             "as one hypothesis takes the weight the\n"
             "fit follows it, and the %.0f\\%% left behind still\n"
             "more than doubles its spread: $%.0f^\\circ$ against $%.0f^\\circ$"
             % (100 * W1[1 - surv], sd1, SD[surv]),
             fontsize=6.2, color=NEUTRAL_GRAY, ha="right", va="top",
             linespacing=1.4, zorder=8, bbox=WBOX)

axes[0].text(176, YMAX * 0.995,
             "coral: the single Gaussian a filter\n"
             "would carry instead of the bank,\n"
             "signposted here and not built",
             fontsize=6.2, color=tint(CORAL, 0.15), ha="right", va="top",
             linespacing=1.4, zorder=8, bbox=WBOX)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "analytic",
        "generator": "a two-component Gaussian mixture over heading, stipulated "
                     "in the script to teach the shape the section signposts, "
                     "plus its closed-form moment match",
        "formula": "p(h) = sum_i w_i N(h; mu_i, sd_i^2); "
                   "mu_fit = sum_i w_i mu_i; "
                   "var_fit = sum_i w_i (sd_i^2 + mu_i^2) - mu_fit^2",
        "dataset": "none: analytic, no corpus (disclosed in the caption)",
        "version": f"book/figures/{NAME}.py",
        "license": "n/a",
        "cached_array": None,
        "note": "ILLUSTRATION PARAMETERS, NOT MEASUREMENTS: the weights, means "
                "and spreads are chosen to show the shape, and no accuracy, "
                "convergence or method claim is made from them. The coral "
                "overlay is the closed-form moment match of the drawn mixture, "
                "ASSERTED at draw time against a numerical integration of the "
                "same curve to 1e-6, because that overlay IS the argument. "
                "Heading is circular; the drawn mixture's mass lies inside one "
                "turn (asserted: every component is 4 sigma clear of the "
                "wrap), so the linear moment match is exact for what is drawn. "
                "Nothing in the drawing implies this book implements a "
                "Gaussian-sum filter.",
    },
    seed=None,
    params={
        "component_means_deg": MU.tolist(),
        "component_sd_deg": SD.tolist(),
        "weights_at_boot": W0.tolist(),
        "weights_after_evidence": W1.tolist(),
        "moment_match_at_boot_deg": list(moment_match(W0)),
        "moment_match_after_evidence_deg": list(moment_match(W1)),
    },
)
