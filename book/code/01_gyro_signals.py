#!/usr/bin/env python3
"""Ch1 sec:gyro-signals -- "Reading the Gyroscope: Still, Rotating, and
Drifting". Cached arrays behind the 2-panel fig:gyro-signals.

DATA: SYNTHETIC/DIDACTIC. One continuous angular-rate time series is an
injected motion profile (the point of the figure is the SHAPE of the rate and
its integral, not a recorded log), passed through a realistic industrial-MEMS
gyro noise model so the reader sees what a good sensor would actually stream.
Disclose "synthetic" in the caption (imu-mems-expert already did -- see
fig:gyro-signals). No real data claimed.

FRAME + SIGN CONVENTION (must match Ivy's eq:gyro-atrest / sec:gyro-signals
exactly): NED nav frame, FRD body frame (x forward/roll, y right/pitch, z
down/yaw), right-hand rule. A gyroscope reports RATE, and a still gyroscope
does NOT read zero -- it reads its bias (eq:gyro-atrest).

The record is one continuous log through three motions:
  (i)  STILL (~3 s): true rate is zero on every axis, so each axis reads its
       own NONZERO bias plus white noise. This is the "still != zero" beat --
       whatever value an axis holds while motionless IS the bias.
  (ii) +90 deg/s YAW about +z (~1 s): a clean positive rate STEP on the Down
       axis (correct right-hand-rule sign for a right turn in z-down FRD);
       x and y stay at their bias.
  (iii) STILL again (long, ~40 s): true rate back to zero, every axis back at
       its bias. This long tail is what integrates into drift.

Plus an INTEGRATED-ANGLE channel from the z axis, theta_z(t) = INT w_z dt:
  - during the yaw it ramps up and settles at the true 90 deg (a clean
    measurement of the rotation),
  - during the final hold the true rate is zero but the bias keeps the angle
    climbing linearly, Delta theta = b_g * t (drift from nothing moving),
  - a +/- ARW*sqrt(t) envelope band marks the white-noise contribution on top
    of that bias ramp (ARW = noise_density * 60, in deg/sqrt(h); equivalently
    sigma_theta(t[s]) = noise_density[deg/s/sqrt(Hz)] * sqrt(t[s])).

Noise model (industrial-MEMS class, per Ivy's DATA-REQUEST): white-noise
density ~0.003 deg/s/sqrt(Hz) and in-run bias stability ~6 deg/h (both MTi-7-
class, already cite-verified in the chapter as \\cite{xsens2023mti7}), PLUS a
deliberately LARGER per-axis turn-on bias (consumer zero-rate-offset class,
order +/-0.5 deg/s, cf. \\cite{bosch2026bmi270}) so the still segments sit at a
clearly nonzero, visibly separated rate -- that is the didactic point of the
figure. No boot calibration is applied here: this is the raw sensor output that
MOTIVATES calibration (sec:gyro-manual-cal), so the turn-on bias is precisely
what drives the visible tail drift.

Reuses the sim engine only (imu_model.apply_measurement_model); no new sensor
modeling.

Run:
    python3 book/code/01_gyro_signals.py
    NVMT_FAST=1 python3 book/code/01_gyro_signals.py
"""
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import units, cache  # noqa: E402
from sim.imu_model import AxisParams, IMUErrorParams, apply_measurement_model  # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FIGDATA.mkdir(parents=True, exist_ok=True)
FAST = os.environ.get("NVMT_FAST", "0") == "1"

SEED = 20260706
FS_HZ = 200.0                       # ULISS/MTi-7-class output data rate

# --- industrial-MEMS gyro error terms (per the DATA-REQUEST) ----------------
ND_GYRO_DPS = 0.003                 # white-noise density, deg/s/sqrt(Hz) (MTi-7)
IN_RUN_BIAS_DPH = 6.0               # in-run bias stability, deg/h (MTi-7)
# Larger per-axis turn-on bias (deg/s), distinct per axis so the still segments
# read three clearly separated NONZERO flat lines. Consumer zero-rate-offset
# class (order +/-0.5 dps). The z value drives the integrated-angle tail drift.
TURN_ON_BIAS_DPS = np.array([0.40, -0.60, 0.50])

YAW_RATE_DPS = 90.0                 # the single-axis rotation: +90 deg/s about +z

# ARW (deg/sqrt(h)) = noise density (deg/s/sqrt(Hz)) * 60. Equivalently the
# integrated-angle white-noise std is sigma_theta(t[s]) = ND[deg/s/sqrt(Hz)] *
# sqrt(t[s]) (the factor-60 sqrt(s)<->sqrt(h) algebra cancels), used for the
# envelope band below.
ARW_DEG_SQRTH = ND_GYRO_DPS * units.SQRT_S_PER_SQRT_H


def _gyro_params():
    """Gyro-only IMUErrorParams: turn-on bias + in-run bias-instability +
    white noise, industrial-MEMS class. No scale/misalignment/RRW/g-sensitivity
    so the rate SHAPE and the bias-driven drift read clean (RRW left at zero so
    the tail is exactly the linear bias ramp + ARW walk of eq:gyro-atrest)."""
    gyro = AxisParams(
        bias=TURN_ON_BIAS_DPS * np.pi / 180.0,                 # deg/s -> rad/s
        noise_density=units.dps_to_radps([ND_GYRO_DPS] * 3),   # deg/s/sqrt(Hz) -> rad/s/sqrt(Hz)
        bias_instability=units.dph_to_radps([IN_RUN_BIAS_DPH] * 3),  # deg/h -> rad/s
    )
    accel = AxisParams()  # unused (no g-sensitivity requested)
    return IMUErrorParams(accel=accel, gyro=gyro)


def _cumtrapz(y, dt):
    """Cumulative trapezoidal integral of y (1-D), starting at 0 -- same length
    as y. Used to integrate rate (deg/s) into angle (deg)."""
    out = np.zeros_like(y, dtype=float)
    out[1:] = np.cumsum(0.5 * (y[1:] + y[:-1]) * dt)
    return out


def compute():
    still1_s = 2.0 if FAST else 3.0
    yaw_s = 1.0
    still2_s = 8.0 if FAST else 40.0

    n1 = int(round(still1_s * FS_HZ))
    ny = int(round(yaw_s * FS_HZ))
    n2 = int(round(still2_s * FS_HZ))
    n = n1 + ny + n2
    t = np.arange(n) / FS_HZ
    dt = 1.0 / FS_HZ

    # --- true (noiseless) body rate: zero, then +90 dps yaw on z, then zero ---
    w_true = np.zeros((n, 3))
    w_true[n1:n1 + ny, 2] = units.dps_to_radps(YAW_RATE_DPS)
    f_true = np.zeros((n, 3))  # g-sensitivity is zero here, so f_true is unused

    params = _gyro_params()
    _accel, gyro, _comps = apply_measurement_model(f_true, w_true, params, FS_HZ, SEED)

    rate_dps = units.radps_to_dps(gyro)                 # (n,3) measured rate
    rate_true_dps = units.radps_to_dps(w_true)          # (n,3) injected truth

    # --- integrated z angle: measured (realized) and true --------------------
    angle_z_meas_deg = _cumtrapz(rate_dps[:, 2], dt)
    angle_z_true_deg = _cumtrapz(rate_true_dps[:, 2], dt)

    # Deterministic EXPECTED integrated angle = integral of (true rate + the
    # constant turn-on bias); the in-run bias-instability and white noise are
    # zero-mean, so this is the mean the +/- ARW*sqrt(t) band is centred on.
    turn_on_z = TURN_ON_BIAS_DPS[2]
    angle_z_mean_deg = angle_z_true_deg + turn_on_z * t

    # White-noise (ARW) envelope half-width: sigma_theta(t) = ND * sqrt(t).
    arw_sigma_deg = ND_GYRO_DPS * np.sqrt(t)
    angle_env_hi_deg = angle_z_mean_deg + arw_sigma_deg
    angle_env_lo_deg = angle_z_mean_deg - arw_sigma_deg

    # --- reported numbers ----------------------------------------------------
    still1 = slice(0, n1)
    # measured mean rate on the yaw plateau, excluding the 2 boundary samples
    yaw_core = slice(n1 + 2, n1 + ny - 2)
    tail = slice(n1 + ny, n)

    still_bias_dps = rate_dps[still1].mean(axis=0)          # "reads bias, not zero"
    yaw_step_dps = float(rate_dps[yaw_core, 2].mean())       # ~ +90
    # total integrated drift accumulated over the still TAIL alone
    tail_drift_deg = float(angle_z_meas_deg[-1] - angle_z_meas_deg[n1 + ny - 1])
    arw_env_end_deg = float(arw_sigma_deg[-1])

    return {
        # R4.18 span (Ivy, 2026-08-26). ONE continuous record in three phases, and the
        # three headline numbers are each read over a DIFFERENT slice of it, which is
        # the fact a reader needs in order to reproduce any of them.
        "span": (f"SYNTHETIC/didactic, ONE continuous record of {n} samples at "
                 f"{FS_HZ:.0f} Hz (seed {SEED}), in three phases: still "
                 f"{still1_s:.0f} s, a +{YAW_RATE_DPS:.0f} deg/s yaw about +z for "
                 f"{yaw_s:.0f} s, then still {still2_s:.0f} s. Nothing is discarded, "
                 f"but each headline number is read over its OWN slice: "
                 f"still_bias_dps is the mean over the FIRST still phase only "
                 f"({n1} samples); yaw_step_dps is the mean over the yaw plateau with "
                 f"2 boundary samples trimmed at each end ({ny - 4} samples), so the "
                 f"ramp in and out does not drag the plateau; and the tail drift is "
                 f"accumulated over the SECOND still phase alone ({n2} samples), not "
                 f"over the whole record. Injected error terms are an "
                 f"industrial-MEMS gyro model ({ND_GYRO_DPS} deg/s/sqrt(Hz) white, "
                 f"{IN_RUN_BIAS_DPH} deg/h in-run bias) with a deliberately "
                 f"consumer-scale per-axis turn-on bias so the still phases sit "
                 f"visibly off zero; the turn-on values are distinct per axis and are "
                 f"published in this cache as injected truth. "
                 + (f"FAST SMOKE ARM: {still2_s:.0f} s tail; NOT the published run, "
                    f"and the tail drift scales with tail length so it is not "
                    f"comparable to the full arm's." if FAST else
                    f"FULL arm: {still2_s:.0f} s tail; this is the published run.")),
        "provenance": np.array(
            "synthetic/didactic (injected FRD rate profile: still / +90 dps yaw about "
            "+z / still, passed through industrial-MEMS gyro noise -- 0.003 deg/s/sqrt(Hz) "
            "white, 6 deg/h in-run bias, +/-0.5 dps-class turn-on bias; NOT a recorded "
            "log) -- see 01_gyro_signals.py docstring"),
        "seed": np.array(SEED),
        "fs_hz": np.array(FS_HZ),
        "noise_density_dps_sqrthz": np.array(ND_GYRO_DPS),
        "in_run_bias_dph": np.array(IN_RUN_BIAS_DPH),
        "arw_deg_sqrth": np.array(ARW_DEG_SQRTH),
        "turn_on_bias_dps": TURN_ON_BIAS_DPS.copy(),
        "yaw_rate_dps": np.array(YAW_RATE_DPS),
        # phase boundaries (seconds): [still1 | yaw | still2]
        "t_still1_end": np.array(n1 / FS_HZ),
        "t_yaw_end": np.array((n1 + ny) / FS_HZ),
        "t_end": np.array(n / FS_HZ),
        # --- RATE channel (top panel) ---
        "t": t,
        "rate_dps": rate_dps,               # (n,3) measured
        "rate_true_dps": rate_true_dps,     # (n,3) injected truth
        # --- INTEGRATED-ANGLE channel + envelope (bottom panel) ---
        "angle_z_meas_deg": angle_z_meas_deg,   # realized integral of measured rate
        "angle_z_true_deg": angle_z_true_deg,   # integral of true rate (0 -> 90 -> 90)
        "angle_z_mean_deg": angle_z_mean_deg,   # deterministic expectation (ramp + bias ramp)
        "arw_sigma_deg": arw_sigma_deg,         # ND*sqrt(t) envelope half-width
        "angle_env_hi_deg": angle_env_hi_deg,
        "angle_env_lo_deg": angle_env_lo_deg,
        # --- headline numbers ---
        "still_bias_dps": still_bias_dps,
        "yaw_step_dps": np.array(yaw_step_dps),
        "tail_drift_deg": np.array(tail_drift_deg),
        "arw_envelope_end_deg": np.array(arw_env_end_deg),
    }


def main():
    print(f"=== 01_gyro_signals (FAST={FAST}) ===")
    name = "01_gyro_signals" + ("_fast" if FAST else "")
    d = cache.cache(name, compute)

    sb = d["still_bias_dps"]
    to = d["turn_on_bias_dps"]
    print("\n-- (i) still: reads BIAS, not zero --")
    print(f"  measured still-phase bias (deg/s): x={sb[0]:+.4f} y={sb[1]:+.4f} z={sb[2]:+.4f}")
    print(f"  injected turn-on bias   (deg/s): x={to[0]:+.4f} y={to[1]:+.4f} z={to[2]:+.4f}")

    print("\n-- (ii) +90 deg/s yaw about +z --")
    print(f"  measured yaw plateau rate on z: {float(d['yaw_step_dps']):+.3f} deg/s "
          f"(commanded +{float(d['yaw_rate_dps']):.0f})")

    print("\n-- (iii) still tail: true rate 0, angle still drifts --")
    tail_s = float(d["t_end"]) - float(d["t_yaw_end"])
    print(f"  tail duration: {tail_s:.1f} s")
    print(f"  total integrated z drift over the tail: {float(d['tail_drift_deg']):+.3f} deg "
          f"(expected ~ b_g*t = {float(to[2]) * tail_s:+.3f} deg from the z turn-on bias)")
    print(f"  ARW envelope half-width at the end: +/-{float(d['arw_envelope_end_deg']):.4f} deg "
          f"(ND*sqrt(t), ARW={float(d['arw_deg_sqrth']):.3f} deg/sqrt(h))")
    print(f"  measured integrated z angle at end: {float(d['angle_z_meas_deg'][-1]):+.3f} deg "
          f"(true rotation was {float(d['angle_z_true_deg'][-1]):.1f} deg)")

    print("\nDone.")


if __name__ == "__main__":
    main()
