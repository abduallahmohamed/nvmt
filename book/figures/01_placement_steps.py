"""Figure: same walk, three carry positions -- step-signature degradation
(fig:placement-steps).

Data: SYNTHETIC. ULISS (the book's real pedestrian anchor) is a
handheld/texting-mode-only dataset with NO multi-mount (foot/waist/wrist)
trials, and no commercial-safe multi-mount pedestrian IMU dataset was
identified this session (SHL has 4 body positions but no loader is built
yet -- see agent-system/memory/simulation-expert.md). Per the chapter's own
FIGURE-REQUEST fallback instruction ("synthesize documented swing/lever-arm
signals with a fixed seed. Do NOT fabricate"), this script builds a
DOCUMENTED, explicitly-labeled synthetic true-motion model: a periodic
footstrike impulse train at the real cadence anchor (~2 Hz, macdougall2005cadence
/ fig:psd-walk-drive), mechanically low-pass-filtered by an increasing
amount from foot -> waist -> wrist (the body damps high-frequency impact
sharpness), with an added low-frequency arm-swing term at the wrist. The
resulting TRUE specific force is then run through the book's REAL,
already-validated sensor noise model (`sim.imu_model.apply_measurement_model`,
MTi-7 noise density/bias-instability, xsens2023mti7) -- only the underlying
motion is illustrative, the sensor noise is the same documented engine used
everywhere else in the book.

Run:  python3 figures/01_placement_steps.py
"""
import numpy as np
from plotstyle import fig, save, cache, WARM_PALETTE, DATA
from provenance import write_prov
from sim import units
from sim.imu_model import AxisParams, IMUErrorParams, apply_measurement_model

SEED = 20260705
FS_HZ = 200.0
DURATION_S = 8.0
CADENCE_HZ = 2.0          # macdougall2005cadence anchor, matches fig:psd-walk-drive
IMPULSE_HALF_WIDTH_S = {"foot": 0.012, "waist": 0.045, "wrist": 0.085}
IMPULSE_PEAK_G = {"foot": 2.2, "waist": 0.9, "wrist": 0.35}
ARM_SWING_HZ = 1.0
ARM_SWING_PEAK_G = 0.55   # dominates the wrist trace, burying the step signature


def _footstrike_train(t, half_width_s, peak_g, cadence_hz):
    """Periodic half-sine-ish impulses (Gaussian pulses) at `cadence_hz`,
    mechanically blurred by `half_width_s` (a stand-in for the body's
    own low-pass transfer function between the foot impact and the sensor)."""
    phase = (t * cadence_hz) % 1.0
    dt_to_nearest = np.minimum(phase, 1.0 - phase) / cadence_hz
    return peak_g * units.G0 * np.exp(-0.5 * (dt_to_nearest / half_width_s) ** 2)


def compute():
    t = np.arange(int(DURATION_S * FS_HZ)) / FS_HZ
    traces_true = {}
    for pos in ("foot", "waist", "wrist"):
        vertical = units.G0 + _footstrike_train(t, IMPULSE_HALF_WIDTH_S[pos],
                                                  IMPULSE_PEAK_G[pos], CADENCE_HZ)
        if pos == "wrist":
            vertical = vertical + ARM_SWING_PEAK_G * units.G0 * np.sin(2 * np.pi * ARM_SWING_HZ * t)
        traces_true[pos] = vertical

    # run each through the SAME real MTi-7 noise model (noise_budget.yaml
    # baseline: 70 ug/sqrt(Hz) ND, 40 ug bias instability -- xsens2023mti7)
    accel_params = AxisParams(noise_density=units.ug_to_ms2(np.full(3, 70.0)),
                                bias_instability=units.ug_to_ms2(np.full(3, 40.0)),
                                bias_instability_tau_s=100.0)
    gyro_params = AxisParams(noise_density=units.dps_to_radps(np.full(3, 0.003)),
                               bias_instability=units.dph_to_radps(np.full(3, 6.0)))
    params = IMUErrorParams(accel=accel_params, gyro=gyro_params)

    out = {}
    for i, pos in enumerate(("foot", "waist", "wrist")):
        f_true = np.zeros((len(t), 3)); f_true[:, 2] = traces_true[pos]
        w_true = np.zeros((len(t), 3))
        accel, gyro, _ = apply_measurement_model(f_true, w_true, params, FS_HZ, SEED + i)
        out[f"accel_norm_{pos}"] = np.linalg.norm(accel, axis=1) / units.G0
    out["t_s"] = t
    # R4.18 span. Bare `str` on purpose (require_span isinstance check).
    out["span"] = (
        "SYNTHETIC, THREE mount positions generated separately and never "
        "pooled -- foot, waist and wrist -- each one run of %g s at %g Hz "
        "(%d samples per position), seed %d. The vertical truth is a modelled "
        "foot-strike impulse train at a %g Hz cadence with a per-position peak "
        "and half-width; the WRIST trace additionally carries a %g Hz arm-swing "
        "term at %g g, which is the whole point of that panel. All three are "
        "then passed through the SAME real MTi-7 noise model (70 ug/sqrt(Hz) "
        "noise density, 40 ug bias instability, tau 100 s), so any difference "
        "between the positions is the motion model and never the sensor model. "
        "The truth is a MODEL of gait, not a recording of one."
        % (DURATION_S, FS_HZ, int(DURATION_S * FS_HZ), SEED, CADENCE_HZ,
           ARM_SWING_HZ, ARM_SWING_PEAK_G))
    return out


d = dict(np.load(DATA / "01_placement_steps.npz", allow_pickle=True))

f, ax = fig(figsize=(4.8, 3.2))
f.subplots_adjust(right=0.78)
# foot/waist/wrist -> slate-blue/teal/amber (same x/y/z-triad convention as
# fig:bias-vs-temp/fig:accel-sixpos, reused here for a 3-way carry-position split)
colors = {"foot": WARM_PALETTE[0], "waist": WARM_PALETTE[2], "wrist": WARM_PALETTE[3]}
offsets = {"foot": 4.0, "waist": 2.0, "wrist": 0.0}
for pos in ("foot", "waist", "wrist"):
    ax.plot(d["t_s"], d[f"accel_norm_{pos}"] + offsets[pos], lw=0.9, color=colors[pos],
              label=f"{pos}-mounted")
    ax.axhline(1.0 + offsets[pos], color="0.8", lw=0.6, ls=":")

ax.set_xlabel("time (s)")
ax.set_ylabel(r"$\Vert f\Vert / g$ (traces offset for clarity)")
# A dedicated right annotation lane keeps every footstrike visible.
ax.set_xlim(float(d["t_s"][0]) - 0.10, float(d["t_s"][-1]) + 0.10)
ax.grid(False)
for pos in ("foot", "waist", "wrist"):
    ax.annotate(f"{pos}-mounted", xy=(1, 1.0 + offsets[pos]),
                xycoords=("axes fraction", "data"), xytext=(9, 0),
                textcoords="offset points", ha="left", va="center",
                fontsize=7, color=colors[pos], annotation_clip=False)
ax.set_yticks([])
save(f, "01_placement_steps")

write_prov(
    "01_placement_steps",
    script="book/figures/01_placement_steps.py",
    data_source={
        "kind": "synthetic",
        "generator": "book/figures/01_placement_steps.py::_footstrike_train "
                       "(illustrative true-motion model, NOT a real multi-mount dataset) "
                       "+ sim.imu_model.apply_measurement_model (real MTi-7 noise engine)",
        "note": "No commercial-safe real multi-mount pedestrian IMU dataset was "
                 "loaded this session (ULISS is handheld-only; SHL has 4 body "
                 "positions but no loader built yet -- see "
                 "agent-system/memory/simulation-expert.md). Flagged to Maestro/"
                 "simulation-expert as an open item.",
        "config": "book/code/sim/configs/noise_budget.yaml baseline (xsens2023mti7 "
                    "noise density / bias instability)",
    },
    seed=SEED,
    params={
        "cadence_hz": CADENCE_HZ, "fs_hz": FS_HZ, "duration_s": DURATION_S,
        "impulse_half_width_s": IMPULSE_HALF_WIDTH_S, "impulse_peak_g": IMPULSE_PEAK_G,
        "arm_swing_hz": ARM_SWING_HZ, "arm_swing_peak_g": ARM_SWING_PEAK_G,
    },
)
