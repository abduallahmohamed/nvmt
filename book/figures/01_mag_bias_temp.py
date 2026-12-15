"""Figure: magnetometer temperature drift -- OFFSET (hard-iron-equiv, uT) and
SENSITIVITY (soft-iron-equiv, %) both drift with die temperature AND retrace a
heating/cooling HYSTERESIS loop; consumer-grade is far wider than high-grade
(fig:mag-bias-temp).

Data: SYNTHETIC (documented model, not measured). This script REPLOTS the
committed cache `book/figures/data/01_mag_bias_temp.npz` (coder-expert /
`sim` engine: the same validated die-lag + tanh(dT/dt) hysteresis model as
the inertial thermal figures -- imu_model.generate_axis_noise +
scenarios.chamber_cycle_curve -- run through one heat-then-cool chamber round
trip, heat/cool legs split by the sign of dT/dt and binned per axis, for a
consumer and a high-grade config). Magnitudes are modeling choices grounded
only in the chapter's qualitative "a few tenths of a percent per kelvin"
sensitivity + a small uT/K offset; NO magnetometer-datasheet number is
claimed (no commercial-safe real thermal-cycle mag dataset exists). No
recompute here -- caption/prov disclose "synthetic".

Mirrors fig:bias-vs-temp / fig:gyro-bias-temp's two-panel reveal, once per
quantity (offset, sensitivity), on a representative axis (x). The mean-TCO
swing dwarfs the heat-vs-cool loop (~2-5% of the swing), so a raw plot hides
the loop:

  top row  (a,b) RAW vs T: offset / sensitivity, both grades, with the fitted
      mean-TCO trend. Heating and cooling coincide at this scale -- the honest
      picture of the magnitude, and it sets up the bottom row. The message
      here is that a cold-bench sphere fit goes STALE as the die warms
      (consumer drifts ~4x more than high-grade).
  bottom row (c,d) the SAME data with the mean-TCO line removed, opening the
      heating != cooling hysteresis loop. Grades are offset vertically (labeled)
      so the loops don't overlap; both share one residual scale so the CONSUMER
      loop reads directly WIDER than the tight high-grade band. Direction arrows
      + a T_ref caliper + per-grade loop widths (from the cache, not the drawn
      lines) make the loop quantitative.

Data plot (not a physics-convention assertion) -> no imu-mems sign-off needed.

Run:  python3 figures/01_mag_bias_temp.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def smooth(y, w=5):
    """Centered moving average (edge-padded): shows the smooth model branch
    under per-bin bias-instability wander. QUANTITATIVE loop widths come from
    the cache, not these lines -- smoothing is presentation only."""
    pad = w // 2
    return np.convolve(np.pad(y, pad, mode="edge"), np.ones(w) / w, mode="valid")


NPZ = DATA / "01_mag_bias_temp.npz"
z = np.load(NPZ, allow_pickle=True)
T = z["T_centers"]
T_REF = float(z["T_ref_C"])
AX = 0  # representative axis x (matches the case-study convention)

CONSUMER = WARM_PALETTE[1]   # coral -- the "problem" grade
HIGHGRADE = WARM_PALETTE[2]  # teal  -- the "good"/tight grade
GRADES = [("consumer", CONSUMER), ("highgrade", HIGHGRADE)]
GLABEL = {"consumer": "consumer", "highgrade": "high-grade"}


def leg(grade, quant, unit, leg_name):
    return z[f"{grade}_{quant}_{leg_name}_{unit}"][:, AX]


def fit_line(grade, quant, unit):
    sl = float(z[f"{grade}_{quant}_fit_slope_{unit}_per_K"][AX])
    ic = float(z[f"{grade}_{quant}_fit_intercept_{unit}"][AX])
    return sl, ic


f, axes = plt.subplots(2, 2, figsize=(6.2, 5.900), sharex=True,
                       gridspec_kw=dict(height_ratios=[1.0, 1.05],
                                        hspace=0.16, wspace=0.24))
(aoff, asens), (roff, rsens) = axes

# quantity -> (unit key, raw axis, resid axis, y-unit label, slope fmt)
QUANTS = [
    ("offset", "uT", aoff, roff, r"$\mu$T", "{:+.3f}"),
    ("sens", "pct", asens, rsens, r"\%", "{:+.2f}"),
]

# ================================================== TOP ROW: raw vs T + mean TCO
for quant, unit, araw, _, ylab, sfmt in QUANTS:
    for grade, col in GRADES:
        sl, ic = fit_line(grade, quant, unit)
        h = leg(grade, quant, unit, "heat")
        c = leg(grade, quant, unit, "cool")
        araw.plot(T, sl * T + ic, "-", lw=1.2, color=col, zorder=2)
        araw.plot(T, h, "o", ms=2.0, color=col, alpha=0.8, zorder=3)
        araw.plot(T, c, "o", ms=2.0, mfc="white", mec=col, mew=0.5,
                  alpha=0.9, zorder=3)
        # direct end-of-line label: grade + fitted TCO slope, stacked on two
        # lines (narrow -> stays inside the panel) and HUNG below the line end
        # (va top) so it clears the top gridline and the panel tag's row
        araw.annotate(rf"{GLABEL[grade]}" "\n" rf"{sfmt.format(sl)} {ylab}/K",
                      xy=(T[-1], sl * T[-1] + ic), xytext=(4, -2),
                      textcoords="offset points", fontsize=7.2, color=col,
                      va="top", ha="left")
    araw.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
    # ⚠ sharex=True: the EFFECTIVE xlim for all four panels is the bottom row's
    # (+34 headroom), set below -- a set_xlim here is silently overridden.
    # +34 fits both the two-line top-row end labels (ink clears (b)'s rotated
    # ylabel by ~9 pt) and the bottom row's VALUE-ONLY width labels.

# headroom above the rising consumer line so its end label clears the top spine
aoff.set_ylim(-2.45, 2.75)
asens.set_ylim(-11.8, 13.2)
aoff.set_ylabel(r"offset (hard-iron), $\mu$T")
asens.set_ylabel(r"sensitivity error (soft-iron), \%")
aoff.text(0.03, 0.94, r"\textbf{(a)} offset drifts with $T$",
          transform=aoff.transAxes, va="top", ha="left", fontsize=7.6)
asens.text(0.03, 0.94, r"\textbf{(b)} sensitivity drifts with $T$",
           transform=asens.transAxes, va="top", ha="left", fontsize=7.6)
# note in the clear upper-left band (the lines run negative at low T, so the
# top-left is empty there), below the panel tag -- off every trace
aoff.text(0.03, 0.83, "heating $\\bullet$ / cooling $\\circ$\ncoincide at this scale",
          transform=aoff.transAxes, va="top", ha="left", fontsize=7.2,
          color=NEUTRAL_GRAY)

# ============================================ BOTTOM ROW: residual = loop opens
# vertical offsets (labeled) so the two grades' loops don't overlap; one shared
# residual scale per panel so consumer reads directly WIDER than high-grade.
OFF = {  # (consumer_baseline, highgrade_baseline) per quantity
    "offset": (0.115, -0.105),
    "sens": (0.30, -0.145),
}
YLIM = {"offset": (-0.205, 0.315), "sens": (-0.27, 0.62)}

for quant, unit, _, ares, ylab, _ in QUANTS:
    cb, hb = OFF[quant]
    base = {"consumer": cb, "highgrade": hb}
    for grade, col in GRADES:
        sl, ic = fit_line(grade, quant, unit)
        fit = sl * T + ic
        rh = smooth(leg(grade, quant, unit, "heat") - fit) + base[grade]
        rc = smooth(leg(grade, quant, unit, "cool") - fit) + base[grade]
        ares.plot([T[0], T[-1]], [base[grade], base[grade]], color=col,
                  lw=0.5, ls=(0, (4, 3)), alpha=0.45, zorder=1)
        ares.plot(T, rh, "-", lw=1.4, color=col, zorder=3)
        ares.plot(T, rc, "--", lw=1.4, color=col, zorder=3)
        # T_ref loop-width caliper -- CONSUMER only (the high-grade gap is too
        # tight for a legible double-arrow; its width is in the label instead)
        if grade == "consumer":
            ir = int(np.argmin(np.abs(T - T_REF)))
            ares.annotate("", xy=(T_REF, rh[ir]), xytext=(T_REF, rc[ir]),
                          arrowprops=dict(arrowstyle="<->", color=NEUTRAL_GRAY, lw=0.7))
        # per-grade loop width from the cache (not the drawn lines). VALUE-ONLY
        # end labels: "consumer: 0.172 µT" was ~75 pt into a 41 pt headroom and
        # ran under panel (d)'s rotated ylabel (Vista 2026-08-26). Grade stays
        # bound by color, named on the top row's labels in the same ink.
        p50 = float(z[f"{grade}_{quant}_loop_p50_{unit}"][AX])
        wtxt = (rf"{p50:.2f} {ylab}" if unit == "pct"
                else rf"{p50:.3f} {ylab}")
        ares.annotate(wtxt, xy=(T[-1], base[grade]), xytext=(5, 0),
                      textcoords="offset points", fontsize=7.2, color=col,
                      va="center", ha="left")
        # direction arrows on the CONSUMER loop (the wide, legible one)
        if grade == "consumer":
            ia, ib = 9, 20
            ares.annotate("", xy=(T[ia + 3], rh[ia + 3]), xytext=(T[ia], rh[ia]),
                          arrowprops=dict(arrowstyle="-|>", color=col, lw=1.0))
            ares.annotate("", xy=(T[ib - 3], rc[ib - 3]), xytext=(T[ib], rc[ib]),
                          arrowprops=dict(arrowstyle="-|>", color=col, lw=1.0))
    ares.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
    ares.set_xlim(T[0] - 1, T[-1] + 34)
    ares.set_ylim(*YLIM[quant])
    ares.set_yticks([])
    ares.set_xlabel(r"die temperature $T$ ($^\circ$C)")

roff.set_ylabel("offset residual\n(mean TCO removed)", fontsize=7.5)
rsens.set_ylabel("sensitivity residual\n(mean TCO removed)", fontsize=7.5)
roff.text(0.03, 0.955, r"\textbf{(c)} offset hysteresis: heat $\neq$ cool",
          transform=roff.transAxes, va="top", ha="left", fontsize=7.4)
rsens.text(0.03, 0.955, r"\textbf{(d)} sensitivity hysteresis: heat $\neq$ cool",
           transform=rsens.transAxes, va="top", ha="left", fontsize=7.4)

# T_ref tick + heat/cool linestyle legend (grade is carried by color + labels)
for ares in (roff, rsens):
    ares.text(T_REF + 1.5, YLIM["offset"][0] if ares is roff else YLIM["sens"][0],
              r"$T_\mathrm{ref}$", fontsize=7.2, color=NEUTRAL_GRAY,
              va="bottom", ha="left")
# heat/cool linestyle legend in the clear inter-grade band of (c) (between the
# consumer loop above and the high-grade loop below); grade stays encoded by color
roff.legend(handles=[Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="-", label="heating"),
                     Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="--", label="cooling")],
            loc="center left", fontsize=7.2, framealpha=0.9, borderaxespad=0.0,
            handlelength=1.6, bbox_to_anchor=(0.02, 0.30))

f.text(0.5, 0.005, "synthetic model (documented, not measured)",
       fontsize=7.2, color=NEUTRAL_GRAY, va="bottom", ha="center")

# tight_layout is not compatible with the yticks-cleared residual axes; the
# gridspec spacing is already set, so silence the benign warning.
import warnings
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    f.tight_layout(rect=(0, 0.02, 1, 1))
save(f, "01_mag_bias_temp")

write_prov(
    "01_mag_bias_temp",
    script="book/figures/01_mag_bias_temp.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code (sim.imu_model.generate_axis_noise + "
                     "sim.scenarios.chamber_cycle_curve, one heat-then-cool "
                     "chamber round trip; heat/cool legs split by np.gradient(T) "
                     "sign, binned per axis; offset=hard-iron-equiv uT, "
                     "sensitivity=soft-iron-equiv %)",
        "config": "consumer + high-grade thermal configs (die-lag + tanh(dT/dt) "
                  "hysteresis, same engine as the inertial thermal figures)",
        "cached_array": "book/figures/data/01_mag_bias_temp.npz",
        "note": str(z["provenance"]) + " -- axis x representative; loop is a few "
                "percent of the mean-TCO swing, so bottom row removes the fitted "
                "mean-TCO line to reveal the heat/cool hysteresis. NO magnetometer-"
                "datasheet number claimed; magnitudes are modeling choices grounded "
                "in the chapter's qualitative 'a few tenths of a percent per kelvin'. "
                "No commercial-safe real thermal-cycle mag dataset exists.",
    },
    seed=int(z["seed"]),
    params={
        "axis": "x", "T_ref_C": T_REF,
        "T_range_C": [float(T[0]), float(T[-1])],
        "consumer_offset_tco_uT_per_K": float(z["consumer_offset_fit_slope_uT_per_K"][AX]),
        "highgrade_offset_tco_uT_per_K": float(z["highgrade_offset_fit_slope_uT_per_K"][AX]),
        "consumer_sens_tco_pct_per_K": float(z["consumer_sens_fit_slope_pct_per_K"][AX]),
        "highgrade_sens_tco_pct_per_K": float(z["highgrade_sens_fit_slope_pct_per_K"][AX]),
        "consumer_offset_loop_p50_uT": float(z["consumer_offset_loop_p50_uT"][AX]),
        "highgrade_offset_loop_p50_uT": float(z["highgrade_offset_loop_p50_uT"][AX]),
        "consumer_sens_loop_p50_pct": float(z["consumer_sens_loop_p50_pct"][AX]),
        "highgrade_sens_loop_p50_pct": float(z["highgrade_sens_loop_p50_pct"][AX]),
    },
)
