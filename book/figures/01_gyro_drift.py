"""Figure: naive gyro-integration heading drift (fig:gyro-drift).

Data: (a) SYNTHETIC = sim.scenarios.static_log with documented injected bias
+ ARW, fixed seed (book/code/01_noise_budget.py) -- large, clearly
separable bias/ARW terms make the bias-vs-ARW crossover point legible.
(b) REAL ANCHOR = TUM VI `imu-static` (Schubert et al. 2018, CC BY 4.0),
naive integration after a 60s boot-time bias estimate -- the small residual
bias that's left over still walks the heading away.
Do NOT use ULISS here (it has no long static run) -- per the chapter's own
FIGURE-REQUEST instruction.

Run:  python3 figures/01_gyro_drift.py
"""
import numpy as np
from plotstyle import fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY
from provenance import write_prov

SLATE, _, TEAL, _, _ = WARM_PALETTE

SYN_NPZ = DATA / "01_gyro_drift.npz"
REAL_NPZ = DATA / "01_gyro_drift_tumvi_real.npz"


def compute():
    zs = np.load(SYN_NPZ, allow_pickle=True)
    zr = np.load(REAL_NPZ, allow_pickle=True)
    # Analytic crossover: bias_trend(t) = b*t (linear), arw_envelope(t) =
    # a*sqrt(t) (both deterministic by construction) -- solve b*t = a*sqrt(t)
    # for t = (a/b)^2 directly, rather than reading off the sparse sample
    # grid (dt ~1.2s here is already coarser than the analytic crossover).
    t_end = float(zs["t_s"][-1])
    b_slope = float(zs["bias_trend_deg"][-1]) / t_end
    a_slope = float(zs["arw_envelope_deg"][-1]) / np.sqrt(t_end)
    t_cross = (a_slope / b_slope) ** 2 if b_slope > 0 else float("nan")
    return {
        "syn_t_s": zs["t_s"], "syn_heading_deg": zs["heading_error_deg"],
        "syn_bias_deg": zs["bias_trend_deg"], "syn_arw_deg": zs["arw_envelope_deg"],
        "syn_seed": int(zs["seed"]), "syn_t_cross_s": t_cross,
        "real_t_s": zr["t_s"], "real_heading_deg": zr["heading_error_deg"],
        "real_bias_deg": zr["bias_trend_deg"],
        "real_residual_bias_dps": float(zr["residual_bias_dps"]),
        "real_boot_cal_s": float(zr["boot_cal_s"]),
        # R4.18 span. TWO populations that share a panel pair and must never be
        # pooled. The synthetic parent carries its own span and it is quoted;
        # the REAL parent (`01_gyro_drift_tumvi_real.npz`) carries none, so its
        # population is stated here from its own recorded `source`, `axis`,
        # `boot_cal_s` and `residual_bias_dps` rather than from memory. Bare
        # `str` on purpose: a 0-d ndarray fails `sim.cache.require_span`.
        "span": (
            "DERIVED, TWO separate records drawn side by side and never pooled. "
            "SYNTHETIC panel, parent `01_gyro_drift.npz`, whose span is: "
            + str(zs["span"]) + " REAL panel, parent "
            "`01_gyro_drift_tumvi_real.npz`, which records no span of its own: "
            "%s, AXIS %d only, heading integrated after a %.0f s boot "
            "calibration leaving a residual bias of %.6f deg/s, the whole "
            "record as cached rather than a clip. The crossover time this cache "
            "adds is computed ANALYTICALLY from the two envelopes, not read off "
            "the sample grid, whose spacing is already coarser than it."
            % (str(zr["source"]), int(zr["axis"]),
               float(zr["boot_cal_s"]), float(zr["residual_bias_dps"]))),
    }


d = cache("01_gyro_drift_fig", compute)  # NOTE: distinct name from the coder-expert
                                          # source cache 01_gyro_drift.npz it reads from

f, (axL, axR) = fig(1, 2, figsize=(5.985, 3.000))

axL.plot(d["syn_t_s"], d["syn_heading_deg"], lw=1.6, color=SLATE,
          label="integrated heading")
axL.plot(d["syn_t_s"], d["syn_bias_deg"], lw=1.2, ls="--", color=NEUTRAL_GRAY,
          label=r"bias trend $b_g t$")
axL.fill_between(d["syn_t_s"], -d["syn_arw_deg"], d["syn_arw_deg"], alpha=0.25, lw=0,
                  color=TEAL, label=r"$\pm$ARW$\sqrt{t}$ envelope")
axL.set_xlabel("time (s)"); axL.set_ylabel("heading error ($^\\circ$)")
axL.text(0.95, 0.94, "(a)", transform=axL.transAxes, fontsize=9, fontweight="bold", ha="right")
# Reserve a key lane above each data rectangle; all traces remain continuous.
axL.legend(loc="lower left", bbox_to_anchor=(0, 1.035),
           borderaxespad=0, fontsize=6.5, frameon=False)
# The ARW envelope is sub-0.1 deg here (barely visible at this scale) because
# the injected TURN-ON bias (300 deg/h, an UNcalibrated device) is so large
# it overtakes the sqrt(t) white-noise walk almost immediately -- report the
# actual crossover time honestly rather than drawing an invisible line at it.
axL.text(0.97, 0.05,
          f"bias overtakes ARW at $t\\approx{d['syn_t_cross_s']*1e3:.1f}\\,\\mathrm{{ms}}$"
          "\n(before any real sample;\nan uncalibrated bias\ndominates instantly)",
          transform=axL.transAxes, ha="right", va="bottom", fontsize=6.3,
          bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))

axR.plot(d["real_t_s"], d["real_heading_deg"], lw=1.6, color=SLATE,
          label="integrated heading")
axR.plot(d["real_t_s"], d["real_bias_deg"], lw=1.2, ls="--", color=NEUTRAL_GRAY,
          label="bias trend (post boot-cal)")
axR.set_xlabel("time (s)"); axR.set_ylabel("heading error ($^\\circ$)")
axR.text(0.95, 0.94, "(b)", transform=axR.transAxes, fontsize=9, fontweight="bold", ha="right")
axR.legend(loc="lower left", bbox_to_anchor=(0, 1.035),
           borderaxespad=0, fontsize=6.5, frameon=False)
axR.text(0.95, 0.80, f"residual bias\n{d['real_residual_bias_dps']*3600:.2f}$^\\circ$/h",
          transform=axR.transAxes, fontsize=6.5, color=NEUTRAL_GRAY, ha="right", va="top")

f.tight_layout()
save(f, "01_gyro_drift")

write_prov(
    "01_gyro_drift",
    script="book/figures/01_gyro_drift.py",
    data_source={
        "kind": "synthetic+real",
        "synthetic": {
            "generator": "sim.scenarios.static_log via book/code/01_noise_budget.py",
            "config": "book/code/sim/configs/noise_budget.yaml",
            "cached_array": "book/figures/data/01_gyro_drift.npz",
        },
        "real": {
            "dataset": "TUM VI imu-static", "version": "Schubert et al. 2018, IROS",
            "license": "CC BY 4.0", "cite_key": "schubert2018tumvi",
            "cached_array": "book/figures/data/01_gyro_drift_tumvi_real.npz",
            "generator": "book/code/01_noise_budget.py",
        },
    },
    seed=d["syn_seed"],
    params={
        "axis": 0, "syn_t_cross_s": d["syn_t_cross_s"],
        "real_boot_cal_s": d["real_boot_cal_s"],
        "real_residual_bias_dps": d["real_residual_bias_dps"],
    },
)
