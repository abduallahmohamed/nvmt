"""Figure: gyroscope rate-table calibration, measured vs. commanded rate
(fig:gyro-ratecal).

Data: SYNTHETIC. coder-expert's cached `01_gyro_ratecal.npz` only stores
the FITTED scale/misalignment summary at a single commanded rate
(60 deg/s per axis, matching a real rate-table single-speed test --
see `book/code/01_gyro_calibration.py::rate_table_calibration`), not a
per-sample sweep (documented open question in coder-expert's memory: no
raw multi-rate trace was cached). To draw "measured-vs-commanded, slope =
scale" this script extends the EXACT SAME engine/config/seed
(`sim.scenarios.known_rate_rotation`, `book/code/sim/configs/
gyro_calibration.yaml`, seed 20260705) to a small SWEEP of commanded
rates on axis $x$ -- same model, more points, so the slope is visible.
Not a new/fabricated model: identical scenario function + config + seed
convention as the committed calibration script.

Run:  python3 figures/01_gyro_ratecal.py
"""
import numpy as np
from plotstyle import (fig, save, cache, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK,
                       hero, scaffold, WBOX)
from provenance import write_prov
from sim import units
from sim.config import imu_params_from_yaml
from sim import scenarios

CONFIG = "gyro_calibration.yaml"
SEED = 20260705
RATES_DPS = np.array([10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0])
AXIS = (1.0, 0.0, 0.0)
FS_HZ = 200.0
N_TURNS = 1.0


def compute():
    params = imu_params_from_yaml(CONFIG)
    measured_dps = np.zeros_like(RATES_DPS)
    for i, rate in enumerate(RATES_DPS):
        s = scenarios.known_rate_rotation(params, fs_hz=FS_HZ, seed=SEED + 900 + i,
                                            axis=AXIS, rate_dps=float(rate), n_turns=N_TURNS)
        i0, i1 = s.truth["spin_slice"]
        b_hat_local = s.gyro[:i0].mean(axis=0)
        w_meas = s.gyro[i0:i1].mean(axis=0) - b_hat_local
        measured_dps[i] = units.radps_to_dps(w_meas[0])
    slope, intercept = np.polyfit(RATES_DPS, measured_dps, 1)

    summary = np.load(DATA / "01_gyro_ratecal.npz", allow_pickle=True)
    return {
        "commanded_dps": RATES_DPS, "measured_dps": measured_dps,
        "fit_slope": float(slope), "fit_intercept": float(intercept),
        "scale_injected": summary["scale_injected"], "scale_rate_table": summary["scale_rate_table"],
        "closure_scale_pct": summary["closure_scale_pct"],
        "misalign_rate_table": summary["misalign_rate_table"],
        # R4.18 span. This cache is NOT a pure selection: the rate sweep is RUN
        # here, so its own population is stated first and the parent's span
        # covers only the four summary arrays copied second-hand.
        # Bare `str` on purpose (require_span isinstance check).
        "span": (
            "SYNTHETIC, and RUN HERE rather than selected: a %d-point rate "
            "sweep over %g to %g deg/s about the body axis %s, one "
            "`known_rate_rotation` scenario per commanded rate at %g Hz with "
            "%g turns each, seeds %d+900+i so every rate is its own draw, "
            "config `%s`. Each point is the mean measured rate over that run's "
            "own `spin_slice`, minus a bias estimated from the samples BEFORE "
            "the slice -- so the sweep is self-calibrating and no external bias "
            "is assumed. The `scale_*`, `closure_scale_pct` and "
            "`misalign_rate_table` arrays are NOT from this sweep: they are "
            "copied from `01_gyro_ratecal.npz`, whose span is: %s"
            % (len(RATES_DPS), float(min(RATES_DPS)), float(max(RATES_DPS)),
               tuple(float(v) for v in AXIS), FS_HZ, N_TURNS, SEED, str(CONFIG),
               (str(summary["span"]) if "span" in summary.files else "parent records no span"))),
    }


d = cache("01_gyro_ratecal_fig", compute)

SLATE = WARM_PALETTE[0]
cmd, meas = d["commanded_dps"], d["measured_dps"]
fit_line = d["fit_slope"] * cmd + d["fit_intercept"]
s_hat = d["fit_slope"] - 1.0
s_inj = d["scale_injected"][0]

f, ax = fig(figsize=(4.9, 3.5))
ax.grid(False)
ax.grid(axis="y")                                   # horizontal-only, light

# ideal (slope 1) = light gray scaffold; the fit = the slate hero it sits under
ax.plot(cmd, cmd, **scaffold(color=NEUTRAL_GRAY, lw=1.0))
ax.plot(cmd, fit_line, **hero(SLATE, lw=1.9))
ax.plot(cmd, meas, "o", ms=4.5, color=SLATE, zorder=7)

ax.set_xlim(0, 106)
ax.set_ylim(0, 116)                                 # headroom for the fit label
ax.set_xlabel(r"commanded rate $\omega_\mathrm{cmd}$ ($^\circ$/s)")
ax.set_ylabel(r"measured rate, bias-removed ($^\circ$/s)")

# direct labels ON the two lines (no legend): fit above the right end (in the
# headroom, clear of the top), ideal below the diagonal in the lower-right
ax.text(100, 107, rf"fit: slope $1+s = {d['fit_slope']:.4f}$",
        color=SLATE, fontsize=7.4, ha="right", va="bottom")
ax.text(78, 67, "ideal: slope 1", color=NEUTRAL_GRAY, fontsize=7.0,
        ha="center", va="top")

# the ONE takeaway number, borderless white backing (not a framed stat box);
# closure-check + cross-axis leakage demoted to the caption (flagged to Ivy)
ax.text(0.97, 0.07,
        rf"recovered scale $s = {s_hat*100:+.2f}\%$" "\n"
        rf"matches injected ${s_inj*100:+.2f}\%$",
        transform=ax.transAxes, ha="right", va="bottom", fontsize=7.2,
        color=INK, bbox=WBOX)

save(f, "01_gyro_ratecal")

write_prov(
    "01_gyro_ratecal",
    script="book/figures/01_gyro_ratecal.py",
    data_source={
        "kind": "synthetic",
        "generator": "sim.scenarios.known_rate_rotation (rate sweep, extends "
                       "book/code/01_gyro_calibration.py's single-rate rate-table path)",
        "config": "book/code/sim/configs/gyro_calibration.yaml",
        "cached_summary": "book/figures/data/01_gyro_ratecal.npz (coder-expert, single-rate fit)",
    },
    seed=SEED,
    params={
        "commanded_rates_dps": RATES_DPS.tolist(), "axis": "x", "n_turns": N_TURNS, "fs_hz": FS_HZ,
        "recovered_scale_pct": float(s_hat * 100), "injected_scale_pct": float(s_inj * 100),
    },
)
