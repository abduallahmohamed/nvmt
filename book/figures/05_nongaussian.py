"""Figure: where the skew lives, and where the tail goes (fig:gnss-nongaussian),
sec:gnss-errors.  Redesign 2026-09-22 per Maestro RW2-R5 (user-chosen design).

VISUALIZE-ONLY. Reads Sable's signed cache `05_nongaussian_signed.npz` (FULL arm) or
`05_nongaussian_signed_fast.npz` (FAST arm, `FIG_ARM=fast`, rendered to a scratch
dir so the book's out/ PDF is always the FULL arm). No number is computed here;
every printed value is a cache scalar, rounded half-up.  The old magnitude cache
`05_nongaussian.npz` has been RETIRED (git-rm'd by Cody, not just unread by this
script); this figure reads only the two signed caches named above.

ONE takeaway: the skew is a RANGE-domain fact; position inherits the heavy tail,
with either sign.  Both panels are DISCLOSED SYNTHETIC (simulated urban canyon,
seed 20260714), tagged in-figure.

LAYOUT PLAN (a claim about the drawing; keep in sync with the code below)
  Canvas 5.8 x 2.7 in, two axes side by side, bare (a)/(b) tags top-left,
  one SYNTHETIC tag top-right of the figure.  No legend: every series is
  direct-labelled.
  (a) per-satellite RANGE error, linear density.  x from -33 m to 106 m.
      Hero = coral-tint histogram (harsh_range_hist).  Scaffold = gray dashed
      Gaussian with the cache mean/std, direct label "Gaussian, same mean and
      std" on its empty negative-side flank with a short leader.
      P50 and P99 labels share the top row, P90 one row lower.  Thin gray
      rule at 0 = true range, drawn over the bars (zorder 3) up to its label.  P50/P90/P99 as dotted verticals (P50 teal,
      P90 amber, P99 coral) with horizontal labels at the top rows; P90 label
      sits left of its line, P99 right, P50 right, so no two labels share
      space.  One takeaway annotation (coral) above the shelf: a reflected path
      only lengthens the range (Nova's NLOS-exact wording), with the frac_positive
      share; leader to the shelf.
      x label carries the sign convention (+ = longer than true).
  (b) signed horizontal POSITION error (strip axis), LOG density so the tail
      is visible.  x from -960 m to 960 m (histogram support is +-881 m).
      Hero = slate-tint histogram (zero bins masked).  Scaffold = gray dashed
      Gaussian with the cache mean/std (a parabola on log axes), direct label
      in the empty left tail region with a leader to its left flank (same four-
      line wording as (a)).  No zero rule in (b): it read as a stray stick
      above the peak; the 0 tick carries the origin.  Light coral shading beyond median +- 3 robust sigma,
      both sides (the tail keeps no sign).  One takeaway annotation (coral)
      with frac_beyond_3_robust_sigma vs the Gaussian 0.27 % and the excess
      kurtosis.  Observed extremes (min/max scalars, outside the histogram
      support) as small gray edge notes, text 80 m in from the spine (clear of both the arrowhead and the 3-sigma rules) so each
      arrow shows a shaft to the axis limit, at 72 %
      of the axes height where no bar reaches.  SYNTHETIC tag is figure-level,
      top right, covering both panels.
      x label carries the sign convention (+ = away from the visible sky).
  The real open-sky scale strip was NOT drawn (Fig's call under RW2-R5): at
  +-960 m a 0.15 m spread is sub-pixel, so it would carry only text; the
  caption owns the scale remark.

CACHE-FLAG ASSERTS guard every claim the render embodies (range skew positive
and frac_positive above one half; position frac_positive near one half; tail
fraction above the Gaussian's; excess kurtosis clearly positive).

Run:  python3 book/figures/05_nongaussian.py            (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/05_nongaussian.py (FAST arm -> scratch)
"""
import hashlib
import os
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import plotstyle
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX, tint
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "05_nongaussian"
ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
CACHE = "05_nongaussian_signed" + ("_fast" if ARM == "fast" else "")
if ARM == "fast":        # smoke render: never overwrite the book's FULL-arm PDF
    plotstyle.OUT = Path(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
z = np.load(DATA / f"{CACHE}.npz", allow_pickle=True)
SLATE, CORAL, TEAL, AMBER = WARM_PALETTE[:4]
FS = 7.8          # on-page >= 6.2 pt at 0.9 linewidth of a 5.5 in text block


def f_(k):
    return float(z[k])


def r(x, nd=0):
    """Round half-up (never banker's, never truncate)."""
    q = Decimal(1).scaleb(-nd)
    return str(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP))


def gauss(x, m, s):
    return np.exp(-0.5 * ((x - m) / s) ** 2) / (s * np.sqrt(2 * np.pi))


# ---- cache-flag asserts: the drawing's claims ------------------------------
assert f_("harsh_range_skew") > 0.5, "range skew no longer clearly positive"
assert f_("harsh_range_frac_positive") > 0.6, "range no longer mostly long"
assert abs(f_("harsh_signed_frac_positive") - 0.5) < 0.05, "position sign not balanced"
assert f_("harsh_signed_kurtosis_excess") > 2.0, "position tail no longer heavy"
assert f_("harsh_signed_frac_beyond_3_robust_sigma") > 3 * f_("gaussian_frac_beyond_3_sigma")
assert "RANGE" in str(z["harsh_skew_physical"]) and str(z["harsh_skew_physical"]).startswith("NO")
assert str(z["harsh_component"]) == "strip_axis_away_from_visible_sky_positive"

fig, (axA, axB) = plt.subplots(1, 2, figsize=(5.8, 2.7),
                               gridspec_kw={"wspace": 0.30, "width_ratios": [1, 1.12]})

# ============================ (a) range domain ===============================
bc, h = z["harsh_range_bin_ctr"], z["harsh_range_hist"]
m_a, s_a = f_("harsh_range_mean"), f_("harsh_range_std")
XA = (-33.0, 106.0)
axA.bar(bc, h, width=(bc[1] - bc[0]) * 0.92, color=tint(CORAL, 0.45), lw=0, zorder=2)
xx = np.linspace(*XA, 500)
axA.plot(xx, gauss(xx, m_a, s_a), color=NEUTRAL_GRAY, lw=1.0, ls="--", zorder=3)
ytop = h.max() * 1.30
axA.set_xlim(*XA)
axA.set_ylim(0, ytop)
# zero rule drawn OVER the bars and up to the label, so "true range" names it (Vista)
axA.plot([0, 0], [0, ytop * 0.87], color=NEUTRAL_GRAY, lw=0.8, alpha=0.9, zorder=3)
axA.text(-1.5, ytop * 0.985, "true\nrange", ha="right", va="top", fontsize=FS - 0.6,
         color=NEUTRAL_GRAY, linespacing=1.0)
axA.set_xlabel(r"range error (m), $+$ = longer than true", fontsize=FS)
axA.set_ylabel("probability density", fontsize=FS)
axA.set_yticks([])
axA.grid(False)
axA.tick_params(labelsize=FS)

# Gaussian direct label on its empty negative flank
xg = -21.0
axA.annotate("Gaussian,\nsame\nmean\nand std", xy=(xg, gauss(xg, m_a, s_a)),
             xytext=(-32.0, ytop * 0.30), fontsize=FS - 0.6, color=NEUTRAL_GRAY,
             ha="left", va="bottom", linespacing=1.0,
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.5,
                             shrinkA=1, shrinkB=1.5))

# percentiles: dotted verticals, horizontal labels in the top rows
pa = [("P50", f_("harsh_range_p50"), 1, TEAL, "left", 0.90),
      ("P90", f_("harsh_range_p90"), 0, AMBER, "right", 0.76),
      ("P99", f_("harsh_range_p99"), 0, CORAL, "left", 0.90)]
for lab, x, nd, c, ha, yf in pa:
    axA.plot([x, x], [0, ytop * (yf + 0.02)], color=c, ls=":", lw=1.0, zorder=4)
    dx = 1.6 if ha == "left" else -1.6
    axA.text(x + dx, ytop * (yf + 0.02), r"%s %s\,m" % (lab, r(x, nd)), ha=ha,
             va="top", fontsize=FS - 0.4, color=c, bbox=WBOX)

# ONE takeaway: the shelf of reflected paths, all on the long side
axA.annotate(r"a reflected path" "\n" r"only lengthens" "\n" r"the range:" "\n" r"%s\,\%% long"
             % r(100 * f_("harsh_range_frac_positive")),
             xy=(40, np.interp(40, bc, h) * 1.08), xytext=(35.5, ytop * 0.24),
             fontsize=FS - 0.3, color=CORAL, ha="center", va="bottom",
             linespacing=1.1, bbox=WBOX,
             arrowprops=dict(arrowstyle="->", color=CORAL, lw=0.7, shrinkA=0,
                             shrinkB=1, connectionstyle="arc3,rad=0.0"))

# ============================ (b) position domain ============================
bcb, hb = z["harsh_bin_ctr_signed"], z["harsh_hist_signed"]
m_b, s_b = f_("harsh_signed_mean"), f_("harsh_signed_std")
med, rs = f_("harsh_signed_p50"), f_("harsh_signed_robust_sigma")
XB = (-960.0, 960.0)
nz = hb > 0
axB.bar(bcb[nz], hb[nz], width=(bcb[1] - bcb[0]) * 0.92, color=tint(SLATE, 0.45),
        lw=0, zorder=2)
axB.set_yscale("log")
YB = (hb[nz].min() * 0.45, hb.max() * 40.0)
axB.set_ylim(*YB)
axB.set_xlim(*XB)
xx = np.linspace(*XB, 800)
g = gauss(xx, m_b, s_b)
keep = g > YB[0]
axB.plot(xx[keep], g[keep], color=NEUTRAL_GRAY, lw=1.0, ls="--", zorder=3)
for side in (-1, 1):
    lo = med + side * 3 * rs
    hi = XB[1] if side > 0 else XB[0]
    axB.axvspan(min(lo, hi), max(lo, hi), color=tint(CORAL, 0.92), lw=0, zorder=0)
    axB.axvline(lo, color=CORAL, lw=0.7, ls=":", zorder=1)
axB.text(med + 3 * rs + 15, YB[1] / 1.4, r"$+3\sigma_{\mathrm{rob}}$", ha="left",
         va="top", fontsize=FS - 0.6, color=CORAL)
axB.text(med - 3 * rs - 15, YB[1] / 1.4, r"$-3\sigma_{\mathrm{rob}}$", ha="right",
         va="top", fontsize=FS - 0.6, color=CORAL)
axB.set_xlabel(r"position error (m), $+$ = away from visible sky", fontsize=FS)
axB.set_ylabel("density (log scale)", fontsize=FS)
axB.set_yticks([])
axB.minorticks_off()
axB.grid(False)
axB.tick_params(labelsize=FS)
axB.set_xticks([-800, -400, 0, 400, 800])

# Gaussian direct label on its right shoulder
xg = -430.0
axB.annotate("Gaussian,\nsame\nmean\nand std", xy=(xg, gauss(xg, m_b, s_b)),
             xytext=(-940, YB[0] * 14), fontsize=FS - 0.6, color=NEUTRAL_GRAY,
             ha="left", va="bottom", linespacing=1.0,
             arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.5,
                             shrinkA=1, shrinkB=1.5))

# ONE takeaway: tail fraction vs Gaussian, and the kurtosis
axB.text(0, YB[1] / 1.4,
         r"%s\,\%% beyond $3\sigma_{\mathrm{rob}}$" "\n" r"(Gaussian %s\,\%%)" "\n"
         r"excess kurtosis %s"
         % (r(100 * f_("harsh_signed_frac_beyond_3_robust_sigma"), 1),
            r(100 * f_("gaussian_frac_beyond_3_sigma"), 2),
            r(f_("harsh_signed_kurtosis_excess"), 1)),
         ha="center", va="top", fontsize=FS - 0.3, color=CORAL, linespacing=1.15,
         bbox=WBOX, zorder=6)

# observed extremes lie outside the histogram support: edge notes
ye = 0.72                     # axes fraction, clear of every bar
axB.annotate(r"min" "\n" r"$%s$\,m" % r(f_("harsh_signed_min")), xy=(XB[0], ye),
             xytext=(XB[0] + 80, ye), xycoords=axB.get_xaxis_transform(),
             textcoords=axB.get_xaxis_transform(), fontsize=FS - 0.6, color=NEUTRAL_GRAY,
             ha="left", va="center", linespacing=1.0,
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.5, shrinkA=0,
                             shrinkB=0))
axB.annotate(r"max" "\n" r"$+%s$\,m" % r(f_("harsh_signed_max")), xy=(XB[1], ye),
             xytext=(XB[1] - 80, ye), xycoords=axB.get_xaxis_transform(),
             textcoords=axB.get_xaxis_transform(), fontsize=FS - 0.6, color=NEUTRAL_GRAY,
             ha="right", va="center", linespacing=1.0,
             arrowprops=dict(arrowstyle="->", color=NEUTRAL_GRAY, lw=0.5, shrinkA=0,
                             shrinkB=0))

# panel tags + disclosure
for ax, tag in ((axA, "(a)"), (axB, "(b)")):
    ax.text(-0.02, 1.03, r"\textbf{%s}" % tag, transform=ax.transAxes, ha="left",
            va="bottom", fontsize=FS + 0.4, color=INK)
axA.text(0.10, 1.03, "one satellite's range", transform=axA.transAxes, ha="left",
         va="bottom", fontsize=FS, color=NEUTRAL_GRAY)
axB.text(0.09, 1.03, "the position fix", transform=axB.transAxes, ha="left",
         va="bottom", fontsize=FS, color=NEUTRAL_GRAY)
fig.text(0.99, 0.995, r"\textbf{SYNTHETIC} urban canyon, both panels", ha="right",
         va="top", fontsize=FS, color=CORAL)

fig.subplots_adjust(left=0.045, right=0.985, top=0.84, bottom=0.16)
save(fig, NAME)

if ARM == "full":
    write_prov(
        NAME,
        script=f"book/figures/{NAME}.py",
        data_source={
            "cache_sha256": hashlib.sha256((DATA / f"{CACHE}.npz").read_bytes()).hexdigest(),
            "kind": "synthetic",
            "dataset": "DISCLOSED-SYNTHETIC urban canyon, sim.gnss_conditioning "
                       "urban_canyon scenario (both panels)",
            "version": "Sable book/code/05_nongaussian_signed_data.py (RW2-R3/R5 re-emission)",
            "license": "MIT (synthetic, nvmt)",
            "cached_array": f"book/figures/data/{CACHE}.npz",
            "note": "RW2-R5 redesign. (a) per-satellite RANGE error (clock removed), "
                    "+ = longer than true: one-signed multipath shelf, skew %s, %s%% "
                    "positive, P50 %s / P90 %s / P99 %s m, Gaussian with the cache "
                    "mean/std overlaid. (b) SIGNED horizontal position error on the "
                    "visible-sky strip axis, + = away from the visible sky, log density: "
                    "sign balanced (%s%% positive) but heavy-tailed, excess kurtosis %s, "
                    "%s%% beyond 3 robust sigma vs %s%% Gaussian; extremes %s / %s m "
                    "noted at the axis edges. Real open-sky scale strip NOT drawn (sub-"
                    "pixel at this scale). SYNTHETIC tag in-figure. -> Nova sign-off."
                    % (r(f_("harsh_range_skew"), 2), r(100 * f_("harsh_range_frac_positive")),
                       r(f_("harsh_range_p50"), 1), r(f_("harsh_range_p90")),
                       r(f_("harsh_range_p99")),
                       r(100 * f_("harsh_signed_frac_positive")),
                       r(f_("harsh_signed_kurtosis_excess"), 1),
                       r(100 * f_("harsh_signed_frac_beyond_3_robust_sigma"), 1),
                       r(100 * f_("gaussian_frac_beyond_3_sigma"), 2),
                       r(f_("harsh_signed_min")), r(f_("harsh_signed_max"))),
        },
        seed=int(z["seed"]),
        params={
            "arm": ARM,
            "open_sky_strip_drawn": False,
            "panels": ["(a) harsh_range_* linear density", "(b) harsh_*_signed log density"],
            "printed": {
                "range_p50_m": r(f_("harsh_range_p50"), 1),
                "range_p90_m": r(f_("harsh_range_p90")),
                "range_p99_m": r(f_("harsh_range_p99")),
                "range_pct_positive": r(100 * f_("harsh_range_frac_positive")),
                "pos_pct_beyond_3_robust_sigma": r(100 * f_("harsh_signed_frac_beyond_3_robust_sigma"), 1),
                "gauss_pct_beyond_3_sigma": r(100 * f_("gaussian_frac_beyond_3_sigma"), 2),
                "pos_kurtosis_excess": r(f_("harsh_signed_kurtosis_excess"), 1),
                "pos_min_m": r(f_("harsh_signed_min")),
                "pos_max_m": r(f_("harsh_signed_max")),
            },
            "sign_convention": {"a": "+ = measured range longer than true (clock removed)",
                                "b": "+ = fix displaced away from the visible-sky strip centre"},
        },
    )
