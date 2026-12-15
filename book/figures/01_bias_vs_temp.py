"""Figure: accelerometer bias vs. die temperature -- the HEATING/COOLING
hysteresis loop (fig:bias-vs-temp).

Data: SYNTHETIC (documented model, not measured). This script REPLOTS
coder-expert's committed cache
`book/figures/data/01_bias_temp_hysteresis_accel.npz`
(`book/code/01_bias_temp_hysteresis.py`: one heat-then-cool chamber cycle
through `sim/configs/thermal_hysteresis_consumer.yaml`, BMI270-anchored
TCO +/-0.25 mg/K \\cite{bosch2026bmi270}, swept at zero true specific force
so the output is pure bias(t); split into heating/cooling legs by the sign
of dT/dt and binned per axis). No recompute here. Consumer grade.

The design problem this figure has to solve: the loop is real but small.
The bias swings ~17 mg over the -10..60 C range (TCO ~0.25 mg/K), while the
heating-vs-cooling loop is only ~0.15-0.9 mg wide, ~1% of the swing. Plotted
raw, the two branches sit on top of each other and the loop vanishes. So:

  (a) bias vs T, all three axes, with the fitted mean-TCO line. Heating and
      cooling points overlap at this scale -- that IS the honest picture of
      the magnitude, and it sets up (b).
  (b) the SAME data with the mean-TCO line removed (residual), which opens
      the hysteresis loop: heating and cooling no longer retrace. Direction
      arrows show the loop circulation; the gap at T_ref is annotated with
      the per-axis loop width. Axes are offset vertically for legibility.

Inset in (a): the fast self-heating warm-up transient over the first 5 min
after power-on (bias dragged by TCO as the die warms 20 -> ~43 C).

Run:  python3 figures/01_bias_vs_temp.py
"""
import numpy as np
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov
import matplotlib.pyplot as plt


def smooth(y, w=5):
    """Centered moving average (edge-padded) -- reveals the smooth model loop
    under the per-bin bias-instability wander. The QUANTITATIVE loop widths in
    the annotations come from the cache (computed on the binned data), not from
    these smoothed lines, so smoothing is presentation only."""
    pad = w // 2
    return np.convolve(np.pad(y, pad, mode="edge"), np.ones(w) / w, mode="valid")

NPZ = DATA / "01_bias_temp_hysteresis_accel.npz"
z = np.load(NPZ, allow_pickle=True)
T = z["T_centers"]
T_REF = float(z["T_ref_C"])
heat = z["bias_heat_mg"]          # (30,3)
cool = z["bias_cool_mg"]
slope = z["fit_slope_mg_per_K"]   # (3,)
icept = z["fit_intercept_mg"]
p50 = z["loop_width_p50_mg"]
pmax = z["loop_width_max_mg"]

# x/y/z triad -> slate / teal / amber (chapter-wide per-axis convention).
COL = [WARM_PALETTE[0], WARM_PALETTE[2], WARM_PALETTE[3]]
AXN = ["x", "y", "z"]

f, (fa, fb) = plt.subplots(2, 1, figsize=(5.3, 5.9),
                           gridspec_kw=dict(height_ratios=[1.0, 1.05]))

# ------------------------------------------------ (a) bias vs T + mean-TCO line
for k in range(3):
    fit = slope[k] * T + icept[k]
    fa.plot(T, fit, "-", lw=1.3, color=COL[k], zorder=2)
    fa.plot(T, heat[:, k], "o", ms=2.4, color=COL[k], alpha=0.85, zorder=3)
    fa.plot(T, cool[:, k], "o", ms=2.4, mfc="white", mec=COL[k], mew=0.6,
            alpha=0.95, zorder=3)
    # direct end-of-line axis label + fitted TCO
    fa.annotate(rf"$\mathbf{{{AXN[k]}}}$: {slope[k]:+.2f} mg/K",
                xy=(T[-1], slope[k] * T[-1] + icept[k]), xytext=(4, 0),
                textcoords="offset points", fontsize=6.6, color=COL[k],
                va="center", ha="left")
fa.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fa.set_xlim(T[0] - 1, T[-1] + 20)
fa.set_ylim(-9.6, 10.4)
fa.set_ylabel("accelerometer bias (mg)")
# centered in the clear bottom band (all three lines converge near bias 0 at
# mid-T, so the low band is empty here); the old left placement let its right
# end run into the descending y (teal) line.
fa.text(0.40, 0.05, r"\textbf{(a)} bias drifts with die temperature",
        transform=fa.transAxes, va="bottom", ha="center", fontsize=8.2)
fa.text(0.29, 0.93,
        "heating $\\bullet$ and cooling $\\circ$ overlap\nat this scale (fit = mean TCO)",
        transform=fa.transAxes, va="top", ha="left", fontsize=6.5,
        color=NEUTRAL_GRAY)

# inset: warm-up transient (self-heating), axis x. Sits in the clear right
# wedge between the diverging x/z (up) and y (down) branches.
# ⚠ NO tick labels, NO axis titles on the inset (Vista 2026-08-26): the box
# fits the wedge, but its y-label landed on the descending y branch (read as
# "bias x (m" with the trace through the rest) and its tick rows floated on
# the main panel's data. The wedge holds the BOX only. The inset's message is
# qualitative -- self-heating exists, this big -- so the furniture comes off
# and the ENDPOINT VALUES, read from the cache at draw time, carry the scale.
axins = fa.inset_axes([0.58, 0.30, 0.36, 0.40])
tw = z["t_warm_s"]; Tw = z["T_warm_C"]; bw = z["bias_warm_mg"][:, 0]
axins.plot(tw, bw, lw=0.8, color=COL[0])
axins2 = axins.twinx()
axins2.spines["right"].set_visible(True)   # twin axis keeps its own right spine
axins2.plot(tw, Tw, lw=1.1, color=NEUTRAL_GRAY, ls="--")
for _a in (axins, axins2):
    _a.set_xticks([]); _a.set_yticks([])
    _a.tick_params(length=0)
_wmin = 60.0 if tw[-1] >= 60.0 else 1.0   # s -> min when the record is minutes
_wm = tw[-1] / _wmin
axins.set_ylim(min(bw) - (max(bw)-min(bw))*1.7, max(bw)*1.08)
axins2.set_ylim(min(Tw) - (max(Tw)-min(Tw))*1.7, max(Tw)*1.04)
axins.text(0.05, 0.46, ("warm-up, first %.0f min" % _wm) if _wmin == 60.0
           else "warm-up, first %.0f s" % tw[-1],
           transform=axins.transAxes, fontsize=6.5, color=NEUTRAL_GRAY,
           va="top", ha="left", zorder=6)
# Reserve the lower inset strip for values; both curves stay above all text.
axins.text(0.05, 0.29, rf"bias $x$: {bw[0]:+.1f}$\to${bw[-1]:+.1f} mg",
           transform=axins.transAxes, fontsize=6.6, color=COL[0],
           va="top", ha="left", zorder=6)
axins.text(0.05, 0.12, rf"die $T$: {Tw[0]:.0f}$\to${Tw[-1]:.0f}$^\circ$C",
           transform=axins.transAxes, fontsize=6.6, color=NEUTRAL_GRAY,
           va="top", ha="left", zorder=6)

# ------------------------------------- (b) residual opens the hysteresis loop
OFF = [1.35, 0.0, -1.35]     # vertical offset per axis (labeled), mg
RH, RC = {}, {}
for k in range(3):
    fit = slope[k] * T + icept[k]
    rh = smooth(heat[:, k] - fit) + OFF[k]
    rc = smooth(cool[:, k] - fit) + OFF[k]
    RH[k], RC[k] = rh, rc
    fb.plot([T[0], T[-1]], [OFF[k], OFF[k]], color=COL[k], lw=0.6,
            ls=(0, (4, 3)), alpha=0.5, zorder=1)
    fb.plot(T, rh, "-", lw=1.4, color=COL[k], zorder=3)
    fb.plot(T, rc, "--", lw=1.4, color=COL[k], zorder=3)
    # loop-width caliper at T_ref
    ir = int(np.argmin(np.abs(T - T_REF)))
    fb.annotate("", xy=(T_REF, rh[ir]), xytext=(T_REF, rc[ir]),
                arrowprops=dict(arrowstyle="<->", color=NEUTRAL_GRAY, lw=0.8))
    fb.annotate(rf"$\mathbf{{{AXN[k]}}}$: loop {p50[k]:.2f} mg (max {pmax[k]:.2f})",
                xy=(T[-1], OFF[k]), xytext=(5, 0), textcoords="offset points",
                fontsize=6.5, color=COL[k], va="center", ha="left")
# direction arrows on the widest loop (z, bottom): heating traversed left->right
# (rising T), cooling right->left (falling T) -- the loop circulation.
kz = 2
rhz, rcz = RH[kz], RC[kz]
ia, ib = 8, 21
fb.annotate("", xy=(T[ia + 3], rhz[ia + 3]), xytext=(T[ia], rhz[ia]),
            arrowprops=dict(arrowstyle="-|>", color=COL[kz], lw=1.1))
fb.annotate("", xy=(T[ib - 3], rcz[ib - 3]), xytext=(T[ib], rcz[ib]),
            arrowprops=dict(arrowstyle="-|>", color=COL[kz], lw=1.1))
# heating (solid, upper branch) label ABOVE the z-loop; cooling (dashed, lower
# branch) label BELOW it -- both nudged a clear 2-3pt off their branch (up from
# 0.72/0.70) so neither label descender touches the trace.
fb.text(T[ia + 1], OFF[kz] + 0.85, "heating", fontsize=6.5, color=COL[kz],
        ha="center", va="center")
fb.text(T[ib - 1], OFF[kz] - 0.88, "cooling", fontsize=6.5, color=COL[kz],
        ha="center", va="center")

fb.axvline(T_REF, color=NEUTRAL_GRAY, lw=0.7, ls=":")
fb.text(T_REF + 1.5, OFF[1] + 0.62, r"$T_\mathrm{ref}$", fontsize=6.8,
        color=NEUTRAL_GRAY, va="bottom")
fb.set_xlim(T[0] - 1, T[-1] + 24)
fb.set_ylim(-2.6, 2.55)
fb.set_yticks([])
fb.set_xlabel(r"die temperature $T$ ($^\circ$C)")
fb.set_ylabel("bias residual, mean TCO removed\n(axes offset for clarity)", fontsize=8)
fb.text(0.015, 0.955,
        r"\textbf{(b)} remove the mean TCO and the branches split:"
        "\nheating $\\neq$ cooling (a hysteresis loop)",
        transform=fb.transAxes, va="top", ha="left", fontsize=7.4)
# legend: solid=heating dashed=cooling (linestyle, not color)
from matplotlib.lines import Line2D
fb.legend(handles=[Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="-", label="heating sweep"),
                   Line2D([0], [0], color=NEUTRAL_GRAY, lw=1.3, ls="--", label="cooling sweep")],
          loc="lower left", fontsize=6.5, framealpha=0.9, borderaxespad=0.4)
fb.text(0.985, 0.03, "synthetic (not measured)",
        transform=fb.transAxes, fontsize=6.5, color=NEUTRAL_GRAY,
        va="bottom", ha="right")

# the warm-up inset's twin axis is not tight_layout-compatible; the explicit
# inset geometry is already hand-placed, so silence the benign warning.
import warnings
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    f.tight_layout(h_pad=1.2)
save(f, "01_bias_vs_temp")

write_prov(
    "01_bias_vs_temp",
    script="book/figures/01_bias_vs_temp.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/code/01_bias_temp_hysteresis.py "
                     "(sim.scenarios.chamber_cycle_curve + temperature_sweep, "
                     "heat/cool legs split by np.gradient(T) sign, binned per axis)",
        "config": "book/code/sim/configs/thermal_hysteresis_consumer.yaml",
        "cached_array": "book/figures/data/01_bias_temp_hysteresis_accel.npz",
        "note": str(z["provenance"]) + " -- consumer grade; BMI270-anchored "
                "bias TCO +/-0.25 mg/K (bosch2026bmi270); swept at zero specific "
                "force so output is pure bias(t); loop is ~1% of the TCO swing, so "
                "panel (b) removes the fitted mean-TCO line to reveal it. Warm-up "
                "inset = sim self-heating transient (20 -> ~43 C over 5 min).",
    },
    seed=int(z["seed"]),
    params={
        "grade": str(z["grade"]), "T_ref_C": T_REF,
        "T_range_C": [float(T[0]), float(T[-1])],
        "fit_slope_mg_per_K": slope.tolist(),
        "injected_bias_tco_mg_per_K": z["injected_bias_tco_mg_per_K"].tolist(),
        "loop_width_p50_mg": p50.tolist(), "loop_width_max_mg": pmax.tolist(),
    },
)
