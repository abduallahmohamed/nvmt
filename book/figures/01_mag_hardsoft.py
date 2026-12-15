"""Figure: magnetometer field-magnitude wander, raw vs calibrated over a real
walk (fig:mag-hardsoft), REAL DATA.

Single wide panel: the norm of the field vector, $\\lVert m\\rVert$, normalized
to its own mean, over a real pedestrian walk. RAW wanders ~10% (std/mean) as the
device rotates through the hard/soft-iron distortion; after the ellipsoid
calibration the norm collapses to a flat line (<0.1%), which is exactly the WMM
norm-check the chapter argues for: a clean magnetometer's field magnitude must
be constant regardless of orientation.

(The 3D before/after point-cloud geometry is carried by fig:mag-ellipsoid; a
3D scatter here was dropped as illegible + redundant per imu-mems, 2026-07-06.)

Data: REAL ULISS S1/TEST_02 (Fu 2023, Etalab Open License 2.0), a real
pedestrian walk. Raw + factory-calibrated field-magnitude time series from
`01_mag_calibration_uliss_S1_TEST_02_real.npz`; the std/mean summary numbers
(raw, factory, and our own blind ellipsoid fit) from
`01_mag_ellipsoid_uliss_real.npz`, both produced by
`book/code/01_mag_calibration.py`.

MANDATORY CAVEAT (agent-system/memory/_shared.md ULISS-mag-units note):
ULISS raw/calibrated magnetometer units are NOT verified to be physical uT --
the norm is shown NORMALIZED to its own mean, so only the RELATIVE wander (not
an absolute field claim) is read off. Never labeled uT.

Run:  python3 figures/01_mag_hardsoft.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

ELLIPSOID_NPZ = DATA / "01_mag_ellipsoid_uliss_real.npz"
TIMESERIES_NPZ = DATA / "01_mag_calibration_uliss_S1_TEST_02_real.npz"


def compute():
    ze = np.load(ELLIPSOID_NPZ, allow_pickle=True)
    zt = np.load(TIMESERIES_NPZ, allow_pickle=True)
    # panel compares raw vs. the Xsens FACTORY calibration (both real, both
    # continuous in time; confirmed FACTORY by matching its std/mean against
    # norm_factory_std_over_mean_pct). Our own blind ellipsoid fit exists only
    # as a decimated untimed cloud (fig:mag-ellipsoid) so its number is quoted
    # in the annotation, not drawn as a trace.
    norm_raw = np.linalg.norm(zt["mag_raw"], axis=1)
    norm_factory = np.linalg.norm(zt["mag_corrected"], axis=1)
    return {
        "t_s": zt["t"],
        "norm_raw_native": norm_raw / norm_raw.mean(),
        "norm_factory_native": norm_factory / norm_factory.mean(),
        "norm_raw_std_pct": float(ze["norm_raw_std_over_mean_pct"]),
        "norm_ours_std_pct": float(ze["norm_ours_std_over_mean_pct"]),
        "norm_factory_std_pct": float(ze["norm_factory_std_over_mean_pct"]),
        "units_caveat": str(zt["units_caveat"]), "cite_key": str(zt["cite_key"]),
        # R4.18 span. The three std percentages and the two drawn traces come
        # from DIFFERENT populations, which is exactly the confusion R4.18 is
        # for, so the span says so. Bare `str` (require_span isinstance check).
        "span": (
            "DERIVED, REAL, and TWO POPULATIONS that must not be conflated. The "
            "two DRAWN traces are the continuous ULISS S1_TEST_02 time series "
            "(%d samples), raw and Xsens FACTORY-corrected, each normalised by "
            "its OWN mean so the panel compares stability rather than absolute "
            "scale. The three quoted std-over-mean percentages come instead "
            "from `01_mag_ellipsoid_uliss_real.npz`, whose cloud is DECIMATED "
            "and UNTIMED -- in particular `norm_ours_std_pct`, our own blind "
            "ellipsoid fit, has NO trace on this figure at all and is quoted in "
            "the annotation only. Units caveat carried from the parent: %s "
            "Time-series parent span: %s Ellipsoid parent span: %s"
            % (int(np.asarray(zt["t"]).size), str(zt["units_caveat"]),
               (str(zt["span"]) if "span" in zt.files else "parent records no span"), (str(ze["span"]) if "span" in ze.files else "parent records no span"))),
    }


d = cache("01_mag_hardsoft_fig", compute)

t = d["t_s"]
raw = d["norm_raw_native"]
fac = d["norm_factory_native"]

# Single wide, short band -- the chapter includes at \linewidth. The whole
# figure argues ONE thing: raw swings, calibrated is flat.
f, ax = fig(figsize=(5.5, 2.55))

# reference: a perfect magnetometer holds |m| exactly at its mean (=1 here).
ax.axhline(1.0, color=NEUTRAL_GRAY, lw=0.7, ls=(0, (5, 4)), alpha=0.7, zorder=1)

# raw: the wandering one -- muted gray, thin, the supporting cast.
ax.plot(t, raw, lw=0.55, color="0.60", alpha=0.9, zorder=2)
# calibrated: the hero -- amber, a little heavier, reads as a flat line here.
ax.plot(t, fac, lw=1.1, color=WARM_PALETTE[3], zorder=4)

ax.set_xlabel("time (s)")
ax.set_ylabel(r"$\lVert m\rVert$ / (own mean)")
ax.set_xlim(t.min(), t.max())
ax.set_ylim(0.70, 1.24)
ax.margins(x=0)

# ---- direct labels, placed by hand in clear space (no legend to decode) ----
# raw: point at the largest excursion (the peak near the end of the walk);
# single-line label alone in the empty top band, well left of the peak.
ipk = int(np.argmax(raw))
ax.annotate(
    r"raw $\lVert m\rVert$ swings $\pm10\%$ as the device rotates",
    xy=(t[ipk], raw[ipk]), xycoords="data",
    xytext=(160, 1.205), textcoords="data",
    fontsize=6.8, color=NEUTRAL_GRAY, ha="center", va="center",
    arrowprops=dict(arrowstyle="-", color="0.6", lw=0.5,
                    connectionstyle="arc3,rad=0.0",
                    relpos=(0.77, 0.0), shrinkA=1, shrinkB=0.5))
# calibrated: label in the big empty lower-left zone (raw sits above 1.0 there,
# leaving it clear), with a short gray leader UP to the flat amber line -- also
# balances the composition (that corner would otherwise be empty).
ax.annotate(
    r"ellipsoid-calibrated:" "\n" r"$\lVert m\rVert$ flat to $<0.1\%$" "\n"
    r"(the WMM norm check)",
    xy=(48, 1.0), xycoords="data",
    xytext=(48, 0.885), textcoords="data",
    fontsize=6.8, color=WARM_PALETTE[3], ha="center", va="top", fontweight="bold",
    arrowprops=dict(arrowstyle="-", color=NEUTRAL_GRAY, lw=0.5,
                    connectionstyle="arc3,rad=0.0"))

# ---- callout zoom inset: prove the calibrated line is genuinely flat -------
# (at the main scale it's indistinguishable from the axhline; the inset shows
#  it is actually flat to <0.1%, not just overplotted.) Top-left band, sitting
#  ABOVE the raw early trace (which stays below y=1.08 for t<90) and clear of
#  the raw peak (top-right) and both direct labels.
# horizontal-only grid (DESIGN.md 4). The x-grid's vertical rules ran straight
# through the inset title above -- three of them, struck across the words at
# printed size (Vista gate 2026-09-17). On a norm-vs-time trace the value is
# read off the y axis; the vertical rules carried nothing and are removed
# rather than masked.
ax.grid(False)
ax.grid(axis="y", alpha=0.30, lw=0.4)

axin = ax.inset_axes([0.05, 0.72, 0.31, 0.22])
axin.axhline(1.0, color=NEUTRAL_GRAY, lw=0.6, ls=(0, (5, 4)), alpha=0.7)
axin.plot(t, fac, lw=0.8, color=WARM_PALETTE[3])
axin.set_xlim(t.min(), t.max())
axin.set_ylim(0.995, 1.005)
# ticks on the RIGHT so their labels don't collide with the main y-axis;
# only the band extremes labelled, data stays near the mid (mean) line.
axin.yaxis.tick_right()
# band extent moved into the TITLE, tick labels dropped: the right-side
# "+0.5%" label printed into the raw annotation beside the inset (Vista
# 2026-08-26 cross-axes strike)
axin.set_yticks([])
axin.set_xticks([])
axin.tick_params(length=2, pad=1)
axin.set_title(r"calibrated, magnified ($\pm0.5\%$ band)", fontsize=6.2,
               color=WARM_PALETTE[3], pad=1.5)
for s in axin.spines.values():
    s.set_edgecolor(NEUTRAL_GRAY)
    s.set_linewidth(0.4)

# ---- std/mean provenance + units caveat, tucked in the low-left clear zone --
ax.text(
    0.015, 0.045,
    f"std/mean: raw {d['norm_raw_std_pct']:.1f}\\%, factory {d['norm_factory_std_pct']:.3f}\\%, "
    f"our blind fit {d['norm_ours_std_pct']:.3f}\\%\n"
    "units not verified $\\mu$T, relative wander only",
    transform=ax.transAxes, fontsize=6.2, va="bottom", ha="left", color=NEUTRAL_GRAY,
    bbox=dict(fc="white", ec="none", alpha=0.92, pad=1.0))

save(f, "01_mag_hardsoft")

write_prov(
    "01_mag_hardsoft",
    script="book/figures/01_mag_hardsoft.py",
    data_source={
        "kind": "real",
        "dataset": "ULISS Pedestrian Inertial Navigation Dataset, track S1/TEST_02",
        "version": "Fu 2023", "license": "Etalab Open License 2.0",
        "cite_key": d["cite_key"],
        "cached_arrays": [
            "book/figures/data/01_mag_calibration_uliss_S1_TEST_02_real.npz",
            "book/figures/data/01_mag_ellipsoid_uliss_real.npz",
        ],
        "generator": "book/code/01_mag_calibration.py",
        "units_caveat": d["units_caveat"],
    },
    seed=None,
    params={
        "norm_raw_std_over_mean_pct": d["norm_raw_std_pct"],
        "norm_ours_std_over_mean_pct": d["norm_ours_std_pct"],
        "norm_factory_std_over_mean_pct": d["norm_factory_std_pct"],
    },
)
