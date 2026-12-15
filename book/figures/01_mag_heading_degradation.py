"""Figure: magnetometer HEADING degrades toward the poles because the
horizontal field collapses (fig:mag-heading-degradation).

Data: REAL WMM model values (NOT synthetic). This script REPLOTS the
committed cache `book/figures/data/01_mag_heading_degradation.npz`, produced
by reading the official NOAA/NCEI WMM2025-2030 coefficients live through
`sim.wmm.field_at()` (pygeomag, MIT) over a sweep of geographic latitude
0..88 deg at fixed longitude -122.3 deg (Seattle meridian), altitude 0,
date 2026-07-07. No recompute here. Every number is the World Magnetic
Model's, not a measurement -- caption/prov say "WMM model values".

The single takeaway: a magnetometer's heading lives ENTIRELY in the
horizontal field component B_H = F cos I (eq:mag-horizontal). As dip I -> 90
at the magnetic poles, cos I -> 0, so B_H collapses and heading becomes
unusable, while the vertical component B_V carries no azimuth information.

Two stacked panels sharing the dip (inclination) x-axis so cause aligns
over consequence:

  (a) the horizontal field FRACTION B_H/F = cos I, falling from ~0.99 near
      the equator (dip small) to ~0.02 near the pole (dip ~89). Filled area
      = "the sliver of the field a compass has to work with," shrinking
      toward the pole. Seattle (dip 69) sits at ~1/3 -- already degraded.
  (b) the heading-uncertainty amplification 1/(F cos I), normalized to its
      equatorial best (=1x), rising to ~25x near the pole -- log-y so the
      blow-up reads. A small horizontal error in a small B_H is a large
      angular error: the practical statement of panel (a).

Both panels mark the Seattle operating point and share a Seattle dip guide.
The declination inset (true-vs-magnetic north) offered in the dispatch is
deliberately SKIPPED: declination is orthogonal to the pole-collapse story
and would dilute the single takeaway (D is still in the cache for prov).

CORRECTNESS figure (asserts B_H = F cos I and the 1/(F cos I) amplification
from real WMM values) -> flagged for imu-mems (Ivy) domain sign-off.

Run:  python3 figures/01_mag_heading_degradation.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, INK, NEUTRAL_GRAY
from provenance import write_prov
import matplotlib.pyplot as plt

NPZ = DATA / "01_mag_heading_degradation.npz"
z = np.load(NPZ, allow_pickle=True)

I = z["inclination_deg"]          # magnetic dip, the physical driver
cosI = z["B_H_over_F"]            # = cos I, horizontal field fraction
proxy = z["heading_uncertainty_proxy"]   # 1/(F cos I), normalized to equator

# Seattle operating point (scalars in the cache)
S_I = float(z["seattle_inclination_deg"])
S_cosI = float(z["seattle_B_H_over_F"])
S_proxy = float(z["seattle_heading_uncertainty_proxy"])
S_lat = float(z["seattle_lat_deg"])

SLATE = WARM_PALETTE[0]
CORAL = WARM_PALETTE[1]

# pole "danger zone": where the horizontal fraction has fallen below 0.2
I_DANGER = float(np.degrees(np.arccos(0.20)))   # ~78.5 deg

f, (fa, fb) = plt.subplots(2, 1, figsize=(5.3, 5.5), sharex=True,
                           gridspec_kw=dict(height_ratios=[1.0, 1.0]))

# ============================================ (a) horizontal field fraction
fa.axvspan(I_DANGER, 90, color=CORAL, alpha=0.06, zorder=0)
fa.fill_between(I, 0, cosI, color=SLATE, alpha=0.12, zorder=1)
fa.plot(I, cosI, "-", lw=1.7, color=SLATE, zorder=3)

# Seattle marker + callout (centered in the clear band above the marker, with
# a short leader down to it; kept clear of the right edge and the curve)
fa.plot([S_I], [S_cosI], "o", ms=5.5, color=INK, zorder=5)
fa.annotate(rf"Seattle, dip {S_I:.0f}$^\circ$" "\n"
            r"$B_H/F\approx 1/3$ of $|m|$",
            xy=(S_I, S_cosI), xytext=(S_I, 0.61),
            fontsize=6.6, color=INK, va="bottom", ha="center",
            arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6))

# direct curve label
# the ylabel already names the curve ("horizontal field fraction B_H/F"), so
# the on-curve label carries only the RELATION, "= cos I": the full
# "B_H/F = cos I" was long enough that its rotated left end rode ONTO the
# curve (Vista 2026-08-26 label-struck class). Short + clear of the trace.
fa.text(40, 0.925, r"$=\cos I$", fontsize=8.5, color=SLATE,
        rotation=-24, rotation_mode="anchor", va="center", ha="center")

# endpoint context labels
fa.text(11, 0.44, "equator:\nfull horizontal\nfield (best heading)",
        fontsize=6.4, color=NEUTRAL_GRAY, va="center", ha="left")
# high in the EMPTY upper-right with a straight leader down the right edge:
# at (84.5, 0.30) the falling curve grazed the note's top (Vista 2026-08-26).
fa.annotate("toward the pole:\n$B_H\\to 0$", xy=(88, 0.02),
            xytext=(87.5, 0.52), fontsize=6.4, color=CORAL,
            va="center", ha="right",
            arrowprops=dict(arrowstyle="-|>", color=CORAL, lw=0.9))

fa.set_ylim(0, 1.03)
fa.set_ylabel(r"horizontal field fraction $B_H/F$")
fa.text(0.015, 0.055, r"\textbf{(a)} the compass's usable field collapses",
        transform=fa.transAxes, va="bottom", ha="left", fontsize=8.0)

# ============================================ (b) heading-uncertainty blow-up
fb.plot(I, proxy, "-", lw=1.7, color=CORAL, zorder=3)
fb.set_yscale("log")

fb.plot([S_I], [S_proxy], "o", ms=5.5, color=INK, zorder=5)
fb.annotate(rf"Seattle: $\times{S_proxy:.1f}$",
            xy=(S_I, S_proxy), xytext=(S_I - 5, S_proxy * 2.9),
            fontsize=6.6, color=INK, va="center", ha="right",
            arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.6))

# pole blow-up label directly on the curve's peak endpoint (small offset,
# no long leader -- a parallel arrow read as a spurious second data line)
i_pole = int(np.argmax(I))
fb.annotate(rf"$\times{proxy[i_pole]:.0f}$ near the pole" "\n" r"(heading unusable)",
            xy=(I[i_pole], proxy[i_pole]), xytext=(-5, 7),
            textcoords="offset points",
            fontsize=6.6, color=CORAL, va="bottom", ha="right")

fb.text(15, 4.4, r"amplification $\propto \dfrac{1}{F\cos I}$",
        fontsize=8.0, color=NEUTRAL_GRAY, va="center", ha="left")

fb.set_ylim(0.9, 40)
fb.set_yticks([1, 2, 5, 10, 20])
fb.set_yticklabels([r"$1\times$", r"$2\times$", r"$5\times$", r"$10\times$", r"$20\times$"])
fb.set_ylabel("heading-error amplification")
fb.set_xlabel(r"magnetic dip (inclination) $I$ (deg)")
fb.text(0.015, 0.93, r"\textbf{(b)} so a small horizontal field magnifies error",
        transform=fb.transAxes, va="top", ha="left", fontsize=8.0)

# shared Seattle dip guide through both panels
for ax in (fa, fb):
    ax.axvline(S_I, color=NEUTRAL_GRAY, lw=0.7, ls=":", zorder=2)
fa.set_xlim(8, 90)

# disclosure in the open mid-left band, above the near-flat low part of the
# curve (curve stays below ~1.3 out to dip ~55) and below the amplification label
fb.text(10.5, 2.05, "real WMM2025 model values (Seattle meridian)",
        fontsize=6.2, color=NEUTRAL_GRAY, va="center", ha="left")

f.tight_layout(h_pad=1.0)
save(f, "01_mag_heading_degradation")

write_prov(
    "01_mag_heading_degradation",
    script="book/figures/01_mag_heading_degradation.py",
    data_source={
        "kind": "real",
        "dataset": "World Magnetic Model WMM2025-2030 (NOAA/NCEI)",
        "version": "WMM2025 coefficients via pygeomag v1.x",
        "license": "US Government work (public domain); pygeomag MIT",
        "cached_array": "book/figures/data/01_mag_heading_degradation.npz",
        "note": str(z["provenance"]) + " -- REAL WMM model values, not "
                "synthetic. Sweep of geographic latitude 0..88 deg at fixed "
                "longitude -122.3 deg (Seattle meridian), altitude 0, date "
                "2026-07-07. Panel (a) plots B_H/F = cos I (eq:mag-horizontal); "
                "panel (b) the heading-uncertainty proxy 1/(F cos I) normalized "
                "to its equatorial best. Declination (in cache) intentionally "
                "not drawn (orthogonal to the pole-collapse story).",
    },
    seed=None,   # deterministic WMM lookup, no RNG
    params={
        "sweep_lon_deg": float(z["sweep_lon_deg"]),
        "alt_km": float(z["alt_km"]),
        "ref_date": str(z["ref_date"]),
        "seattle_lat_deg": S_lat,
        "seattle_inclination_deg": S_I,
        "seattle_B_H_over_F": S_cosI,
        "seattle_F_uT": float(z["seattle_F_uT"]),
        "seattle_declination_deg": float(z["seattle_declination_deg"]),
        "seattle_heading_uncertainty_proxy": S_proxy,
        "proxy_norm_ref_B_H_uT": float(z["proxy_norm_ref_B_H_uT"]),
        "dip_range_deg": [float(I.min()), float(I.max())],
        "B_H_over_F_range": [float(cosI.min()), float(cosI.max())],
        "proxy_range": [float(proxy.min()), float(proxy.max())],
    },
)
