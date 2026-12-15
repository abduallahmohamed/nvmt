"""Figure: gyroscope zero-rate bias vs. die temperature -- the HEATING/COOLING
hysteresis loop and one-minute heading consequence (fig:gyro-bias-temp).

Data: SYNTHETIC (documented model, not measured). This script REPLOTS
coder-expert's committed cache
`book/figures/data/01_bias_temp_hysteresis_gyro.npz`
(`book/code/01_bias_temp_hysteresis.py`: one heat-then-cool chamber cycle
through `sim/configs/thermal_hysteresis_consumer.yaml`, gyro TCO_G anchored to
0.015 deg/s/K \\cite{bosch2026bmi270}; heat/cool legs split by the sign of
dT/dt and binned per axis). No recompute here. Consumer grade. Companion to
fig:bias-vs-temp; same two-panel construction:

  (a) zero-rate bias vs T, three axes, with the fitted mean-TCO line. The
      swing over a warm-up dwarfs the in-run bias-instability floor, which is
      why a boot-time bias estimate goes stale and the gyro dominates
      attitude drift. Inset: absolute heading error after one minute at each
      fixed temperature, derived from the x-axis fitted bias.
  (b) the SAME data with the mean-TCO line removed, opening the heating vs
      cooling hysteresis loop (heat != cool). Residual traces are smoothed
      and vertically offset; labeled median/maximum loop widths come from
      the unsmoothed cache. No scale-factor curve is plotted.

Run:  python3 figures/01_gyro_bias_temp.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, context
from provenance import write_prov
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def smooth(y, w=5):
    """Centered moving average (edge-padded): reveals the smooth model loop
    under per-bin bias-instability wander. Quantitative loop widths come from
    the cache, not these lines -- smoothing is presentation only."""
    pad = w // 2
    return np.convolve(np.pad(y, pad, mode="edge"), np.ones(w) / w, mode="valid")


NPZ = DATA / "01_bias_temp_hysteresis_gyro.npz"
z = np.load(NPZ, allow_pickle=True)
T = z["T_centers"]
T_REF = float(z["T_ref_C"])
heat = z["bias_heat_dph"]
cool = z["bias_cool_dph"]
slope = z["fit_slope_dph_per_K"]
icept = z["fit_intercept_dph"]
p50 = z["loop_width_p50_dph"]
pmax = z["loop_width_max_dph"]
Tg = z["T_grid_C"]
scale_ppm = z["scale_err_ppm"]

COL = [WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]]  # x/y/z slate/teal/amber
AXN = ["x", "y", "z"]

f, (fa, fb) = plt.subplots(2, 1, figsize=(5.3, 5.9),
                           gridspec_kw=dict(height_ratios=[1.0, 1.05]))

# ------------------------------------------------ (a) bias vs T + mean-TCO line
# The three axes share nearly the same TCO (~+50 deg/h/K), so their lines
# coincide -- one collective label, and the per-axis story is carried by (b).
fa.grid(False); fa.grid(axis="y")                 # horizontal-only, light
for k in range(3):
    fit = slope[k] * T + icept[k]
    fa.plot(T, fit, "-", lw=1.1, color=COL[k], alpha=0.9, zorder=2)
    fa.plot(T, heat[:, k], "o", ms=2.2, color=COL[k], alpha=0.8, zorder=3)
    fa.plot(T, cool[:, k], "o", ms=2.2, mfc="white", mec=COL[k], mew=0.5,
            alpha=0.9, zorder=3)
fa.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fa.text(T_REF + 1.5, -2300, r"$T_\mathrm{ref}$", fontsize=6.7, color=NEUTRAL_GRAY)
fa.set_xlim(T[0] - 1, T[-1] + 22)
fa.set_ylim(-2500, 2500)
fa.set_ylabel(r"zero-rate bias ($^\circ$/h)")
fa.annotate(r"all 3 axes: TCO $\approx +50^\circ$/h/K"
            "\n" r"($\bullet$ heating, $\circ$ cooling: coincide here)",
            xy=(T[-1], slope[0] * T[-1] + icept[0]), xytext=(3, -2),
            textcoords="offset points", fontsize=6.7, color=NEUTRAL_GRAY,
            va="top", ha="left")
fa.text(0.02, 0.05, "(a)", transform=fa.transAxes, va="bottom", ha="left",
        fontsize=9, fontweight="bold")

# ONE inset (Vista: one max): the downstream consequence -- heading error
# accumulated after 1 min at each fixed temperature from the x-axis fitted
# bias. Parked below the rising bias line. Cached scale-factor arrays are
# producer metadata and are not plotted in either panel.
axins = fa.inset_axes([0.60, 0.135, 0.34, 0.33])
drift_1min_deg = np.abs(slope[0] * Tg + icept[0]) * (60.0 / 3600.0)
axins.plot(Tg, drift_1min_deg, **context(COL[0], lw=1.2))
axins.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.6, ls=":")
axins.grid(False)
axins.set_xlabel(r"$T$ ($^\circ$C)", fontsize=6.7, labelpad=1)
axins.set_ylabel(r"$|\Delta\psi|$ ($^\circ$)", fontsize=6.7)
axins.tick_params(labelsize=6.7)
axins.set_title(r"heading error after 1 min", fontsize=6.7, color=NEUTRAL_GRAY,
                bbox=dict(fc="white", ec="none", pad=1.5))

# ------------------------------------- (b) residual opens the hysteresis loop
fb.grid(False)
OFF = [1.35, 0.0, -1.35]
scl = 1.0 / 260.0   # dph -> offset units (so a ~130 dph max loop reads ~0.5)
RH, RC = {}, {}
for k in range(3):
    fit = slope[k] * T + icept[k]
    rh = smooth(heat[:, k] - fit) * scl + OFF[k]
    rc = smooth(cool[:, k] - fit) * scl + OFF[k]
    RH[k], RC[k] = rh, rc
    fb.plot([T[0], T[-1]], [OFF[k], OFF[k]], color=COL[k], lw=0.6,
            ls=(0, (4, 3)), alpha=0.5, zorder=1)
    fb.plot(T, rh, "-", lw=1.4, color=COL[k], zorder=3)
    fb.plot(T, rc, "--", lw=1.4, color=COL[k], zorder=3)
    ir = int(np.argmin(np.abs(T - T_REF)))
    fb.annotate("", xy=(T_REF, rh[ir]), xytext=(T_REF, rc[ir]),
                arrowprops=dict(arrowstyle="<->", color=NEUTRAL_GRAY, lw=0.8))
    fb.annotate(rf"$\mathbf{{{AXN[k]}}}$: loop {p50[k]:.0f}$^\circ$/h (max {pmax[k]:.0f})",
                xy=(T[-1], OFF[k]), xytext=(5, 0), textcoords="offset points",
                fontsize=6.7, color=COL[k], va="center", ha="left")
# direction arrows on the widest loop (y, middle -- p50 122 dph)
ky = 1
rhy, rcy = RH[ky], RC[ky]
ia, ib = 8, 21
fb.annotate("", xy=(T[ia + 3], rhy[ia + 3]), xytext=(T[ia], rhy[ia]),
            arrowprops=dict(arrowstyle="-|>", color=COL[ky], lw=1.1))
fb.annotate("", xy=(T[ib - 3], rcy[ib - 3]), xytext=(T[ib], rcy[ib]),
            arrowprops=dict(arrowstyle="-|>", color=COL[ky], lw=1.1))
# heating (solid, lower branch) label BELOW the y-loop; cooling (dashed, upper
# branch) label ABOVE it -- parked in the flat mid-gap toward the ends (shifted
# off the central loop bump + a clear 2-3pt further off their branch) so neither
# label grazes the teal trace.
fb.text(T[6], OFF[ky] - 0.80, "heating", fontsize=6.7, color=COL[ky],
        ha="center", va="center")
fb.text(T[23], OFF[ky] + 0.80, "cooling", fontsize=6.7, color=COL[ky],
        ha="center", va="center")

fb.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fb.text(T_REF + 1.5, OFF[0] + 0.55, r"$T_\mathrm{ref}$", fontsize=6.8,
        color=NEUTRAL_GRAY, va="bottom")
fb.set_xlim(T[0] - 1, T[-1] + 26)
fb.set_ylim(-2.35, 2.6)
fb.set_yticks([])
fb.set_xlabel(r"die temperature $T$ ($^\circ$C)")
fb.set_ylabel("bias residual, mean TCO removed\n(axes offset for clarity)", fontsize=8)
fb.text(0.015, 0.965, "(b)", transform=fb.transAxes, va="top", ha="left",
        fontsize=9, fontweight="bold")
fb.legend(handles=[Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="-", label="heating sweep"),
                   Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="--", label="cooling sweep")],
          loc="lower left", fontsize=6.7, framealpha=0.9, borderaxespad=0.4)
fb.text(0.985, 0.03, "synthetic model (documented, not measured)",
        transform=fb.transAxes, fontsize=6.7, color=NEUTRAL_GRAY,
        va="bottom", ha="right")

f.tight_layout(h_pad=1.2)
save(f, "01_gyro_bias_temp")

write_prov(
    "01_gyro_bias_temp",
    script="book/figures/01_gyro_bias_temp.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_bias_temp_hysteresis.py "
                     "(sim.scenarios.chamber_cycle_curve + temperature_sweep, "
                     "heat/cool legs split by np.gradient(T) sign, binned per axis)",
        "config": "book/code/sim/configs/thermal_hysteresis_consumer.yaml",
        "cached_array": "book/figures/data/01_bias_temp_hysteresis_gyro.npz",
        "note": str(z["provenance"]) + " -- consumer grade; gyro TCO_G anchored "
                "to 0.015 deg/s/K (bosch2026bmi270); bias loop is ~1-3% of the TCO "
                "swing, so panel (b) removes the fitted mean-TCO line to reveal it. "
                "Panel (a) inset shows absolute heading error after one minute "
                "at each fixed temperature, derived from the x-axis fitted bias. "
                "Panel (b) residual traces are smoothed and vertically offset; "
                "median/maximum loop-width labels use the unsmoothed cache. "
                "Cached injected scale coefficients are metadata, not plotted.",
    },
    seed=int(z["seed"]),
    params={
        "grade": str(z["grade"]), "T_ref_C": T_REF,
        "T_range_C": [float(T[0]), float(T[-1])],
        "fit_slope_dph_per_K": slope.tolist(),
        "injected_bias_tco_dph_per_K": z["injected_bias_tco_dph_per_K"].tolist(),
        "loop_width_p50_dph": p50.tolist(), "loop_width_max_dph": pmax.tolist(),
        "injected_scale_tco_ppm_per_K": z["injected_scale_tco_ppm_per_K"].tolist(),
    },
)
