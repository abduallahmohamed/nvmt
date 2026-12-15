#!/usr/bin/env python3
"""Ch1 sec:accel-signals -- "Reading the Accelerometer: At Rest, In Motion,
In Free Fall". Cached arrays behind the 3-panel fig:accel-signals.

DATA: SYNTHETIC/DIDACTIC. The three specific-force time series are injected
motion profiles (the point of the figure is the SHAPE of f, not a recorded
log), passed through a clean MTi-7-class white-noise floor so the reader sees
what a good sensor would actually stream. Disclose "synthetic" in the caption
(imu-mems-expert already did -- see fig:accel-signals). No real data claimed.

FRAME + SIGN CONVENTION (must match Ivy's eq:accel-atrest / eq:accel-freefall
exactly): NED nav frame, FRD body frame (x forward, y right, z DOWN). The
sensor reports specific force f = a - g.
  (a) AT REST, level: a = 0 so f = -g. With the device level, gravity in body
      axes is g^b = (0,0,+g), hence f^b = (0,0,-g): the Down (z) axis reads
      -9.81 m/s^2, the two horizontals read ~0.  (eq:accel-atrest)
  (b) HAND FORWARD-THEN-BACK, level: z holds at -g throughout; the level move
      has no gravity component on x, so f_x = a_x is exactly the hand's
      horizontal acceleration. A forward push is accelerate-then-decelerate =
      a positive-then-negative doublet on x; the return stroke is its mirror
      (negative-then-positive). Because each stroke starts and ends at rest,
      the velocity change over the whole out-and-back is zero, i.e.
      INT f_x dt ~ 0 -- verified below. That is exactly why raw specific force
      cannot be integrated blindly into position: any bias breaks the
      cancellation and leaks straight into velocity.
  (c) FREE FALL: a = g so f = 0 on all axes (weightless), then a sharp impact
      spike at landing before settling back to -g on Down.  (eq:accel-freefall)

Note: this script does NOT use scenarios.static_log's default g_ref (which is
+g on the vertical axis, a different convention used by the calibration
scenarios); it builds f_true directly with Ivy's FRD signs and calls
imu_model.apply_measurement_model, the engine's core primitive, so the Down
axis reads -9.81 exactly per eq:accel-atrest.

Run:
    python3 book/code/01_accel_signals.py
    NVMT_FAST=1 python3 book/code/01_accel_signals.py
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
G = units.G0                        # 9.80665 m/s^2

# MTi-7 accelerometer white-noise density (Xsens MTi-7 leaflet, already
# cite-verified in the chapter as \cite{xsens2023mti7}: 70 ug/sqrt(Hz)). No
# bias/scale/misalignment/TCO here -- the figure is about the signal SHAPE, so
# only the realistic noise floor is injected on top of the clean profiles.
ND_ACCEL_UG = 70.0


def _clean_params():
    accel = AxisParams(noise_density=units.ug_to_ms2([ND_ACCEL_UG] * 3))
    gyro = AxisParams()  # unused here (no rotation), left at zero
    return IMUErrorParams(accel=accel, gyro=gyro)


def _measure(f_true, seed):
    """Pass a noiseless (N,3) FRD specific-force trajectory through the MTi-7
    noise floor. w_true is zero (no rotation in any of these poses)."""
    params = _clean_params()
    n = f_true.shape[0]
    accel, _gyro, _comps = apply_measurement_model(
        f_true, np.zeros((n, 3)), params, FS_HZ, seed)
    return accel


def _half_sine_doublet(n, amp):
    """One full sine period over n samples: a positive-then-negative doublet
    of peak `amp`. INT over the window is exactly 0 (a full sine period), so a
    stroke built from it starts and ends at rest (zero net velocity change)."""
    phase = 2.0 * np.pi * np.arange(n) / n
    return amp * np.sin(phase)


def _rest_panel():
    """(a) At rest, level, on a table. f^b = (0,0,-g) + noise."""
    dur = 1.2 if FAST else 2.0
    n = int(round(dur * FS_HZ))
    f_true = np.tile([0.0, 0.0, -G], (n, 1))
    accel = _measure(f_true, SEED)
    t = np.arange(n) / FS_HZ
    return t, f_true, accel


def _hand_panel():
    """(b) Hand forward-then-back. z held at -g; x = a positive-then-negative
    doublet (push) then its mirror (return); y ~ 0. Returns the phase-boundary
    times so the figure can lightly shade push/return, plus the true and
    measured INT f_x dt (the ~0 out-and-back cancellation)."""
    a_peak = 2.5                       # m/s^2, a brisk but human hand push
    rest_s = 0.4
    stroke_s = (0.6 if FAST else 0.9)  # each stroke (push / return)
    pause_s = 0.3                      # brief stop between out and back

    n_rest = int(round(rest_s * FS_HZ))
    n_stroke = int(round(stroke_s * FS_HZ))
    n_pause = int(round(pause_s * FS_HZ))

    # forward push: +/- doublet; return: -/+ doublet (mirror).
    push = _half_sine_doublet(n_stroke, +a_peak)
    ret = _half_sine_doublet(n_stroke, -a_peak)
    ax = np.concatenate([
        np.zeros(n_rest), push, np.zeros(n_pause), ret, np.zeros(n_rest),
    ])
    n = ax.shape[0]
    f_true = np.zeros((n, 3))
    f_true[:, 0] = ax               # forward channel carries the stroke
    f_true[:, 2] = -G               # Down holds at -g throughout the level move

    accel = _measure(f_true, SEED + 1)
    t = np.arange(n) / FS_HZ
    dt = 1.0 / FS_HZ

    # Out-and-back velocity change: INT f_x dt over the whole record. On the
    # noiseless truth this is exactly 0 (each stroke is a full sine period);
    # the measured integral carries only the residual noise walk.
    fx_int_true = float(np.trapezoid(f_true[:, 0], dx=dt))
    fx_int_meas = float(np.trapezoid(accel[:, 0], dx=dt))

    # phase boundaries (seconds): [rest, push, pause, return, rest]
    b = np.cumsum([0, n_rest, n_stroke, n_pause, n_stroke, n_rest]) / FS_HZ
    phases = np.array([
        [b[1], b[2]],   # push  (forward doublet)
        [b[3], b[4]],   # return(mirror doublet)
    ])
    return t, f_true, accel, fx_int_true, fx_int_meas, phases


def _freefall_panel():
    """(c) Free fall then impact. f = 0 on all axes during the drop (weightless),
    a sharp damped impact spike at landing, then settle to -g on Down."""
    held_s = 0.15                      # held at rest before release
    fall_s = 0.5 if FAST else 0.7      # the drop (f ~ 0)
    settle_s = 0.35                    # after landing, ringing down to -g

    n_held = int(round(held_s * FS_HZ))
    n_fall = int(round(fall_s * FS_HZ))
    n_settle = int(round(settle_s * FS_HZ))

    # Impact = a hard, briefly-ringing spike. Physically, landing decelerates
    # the case upward, so the sensed specific force spikes strongly and rings
    # before settling to the at-rest -g. Modeled as a damped cosine on Down
    # (peak ~ several g) with a smaller fraction bleeding onto the horizontals
    # (a real contact is never perfectly axial). Illustrative amplitudes.
    t_settle = np.arange(n_settle) / FS_HZ
    ring_hz = 90.0
    tau = 0.02
    envelope = np.exp(-t_settle / tau)
    spike = -7.0 * G * envelope * np.cos(2.0 * np.pi * ring_hz * t_settle)

    fz = np.concatenate([
        np.full(n_held, -G),           # held: -g
        np.zeros(n_fall),              # free fall: 0
        -G + spike,                    # impact ring settling to -g
    ])
    fx = np.concatenate([
        np.zeros(n_held), np.zeros(n_fall), 0.2 * spike,
    ])
    fy = np.concatenate([
        np.zeros(n_held), np.zeros(n_fall), -0.15 * spike,
    ])
    f_true = np.column_stack([fx, fy, fz])

    accel = _measure(f_true, SEED + 2)
    t = np.arange(f_true.shape[0]) / FS_HZ
    impact_t = (n_held + n_fall) / FS_HZ

    # weightlessness check: |f| during the fall window (exclude the boundary
    # samples) should sit near 0.
    fall_slice = slice(n_held + 2, n_held + n_fall - 2)
    fall_norm = np.linalg.norm(accel[fall_slice], axis=1)
    return t, f_true, accel, float(impact_t), float(fall_norm.mean()), float(fall_norm.max())


def compute():
    rest_t, rest_f, rest_a = _rest_panel()
    hand_t, hand_f, hand_a, fx_int_true, fx_int_meas, hand_phases = _hand_panel()
    ff_t, ff_f, ff_a, impact_t, fall_norm_mean, fall_norm_max = _freefall_panel()

    return {
        # R4.18 span (Ivy, 2026-08-26). THREE SEPARATE synthetic records, not one log,
        # each with its own seed; only the white-noise floor is injected, which is the
        # fact that stops these panels being read as an error-model demonstration.
        "span": (f"SYNTHETIC/didactic, THREE INDEPENDENT records at {FS_HZ:.0f} Hz, "
                 f"every sample of each included: (a) at rest {len(rest_t)} samples "
                 f"seed {SEED}, (b) hand out-and-back {len(hand_t)} samples seed "
                 f"{SEED + 1}, (c) free fall and impact {len(ff_t)} samples seed "
                 f"{SEED + 2}. They are NOT one continuous recording and must not be "
                 f"concatenated. Injected FRD motion profiles carry ONLY the MTi-7 "
                 f"white-noise floor ({ND_ACCEL_UG:.0f} ug/sqrt(Hz)); no bias, scale, "
                 f"misalignment or temperature term is injected, so these panels show "
                 f"signal SHAPE and are not evidence about the error model. "
                 f"EXCLUSION, the one place samples are dropped: "
                 f"freefall_fall_norm_mean/max are computed over the fall window with "
                 f"2 boundary samples trimmed at each end, so the release and landing "
                 f"transitions do not contaminate the weightlessness check. "
                 + (f"FAST SMOKE ARM (shortened rest/stroke/fall); NOT the published "
                    f"run." if FAST else
                    f"FULL arm; this is the published run.")),
        "provenance": np.array(
            "synthetic/didactic (injected FRD motion profiles + MTi-7 70 ug/sqrt(Hz) "
            "white noise; NOT a recorded log) -- see 01_accel_signals.py docstring"),
        "fs_hz": np.array(FS_HZ),
        "g": np.array(G),
        "noise_density_ug_sqrthz": np.array(ND_ACCEL_UG),
        "seed": np.array(SEED),
        # (a) at rest
        "rest_t": rest_t, "rest_accel": rest_a, "rest_f_true": rest_f,
        # (b) hand forward-then-back
        "hand_t": hand_t, "hand_accel": hand_a, "hand_f_true": hand_f,
        "hand_phases": hand_phases,             # (2,2) [push],[return] start/end seconds
        "hand_fx_integral_true": np.array(fx_int_true),
        "hand_fx_integral_measured": np.array(fx_int_meas),
        # (c) free fall + impact
        "freefall_t": ff_t, "freefall_accel": ff_a, "freefall_f_true": ff_f,
        "freefall_impact_t": np.array(impact_t),
        "freefall_fall_norm_mean": np.array(fall_norm_mean),
        "freefall_fall_norm_max": np.array(fall_norm_max),
    }


def main():
    print(f"=== 01_accel_signals (FAST={FAST}) ===")
    name = "01_accel_signals" + ("_fast" if FAST else "")
    d = cache.cache(name, compute)

    # (a) at-rest sanity: Down axis reads -g, horizontals ~0.
    rest_mean = d["rest_accel"].mean(axis=0)
    print("\n-- (a) at rest, level --")
    print(f"  mean reading (m/s^2): x={rest_mean[0]:+.4f} y={rest_mean[1]:+.4f} "
          f"z={rest_mean[2]:+.4f}  (eq:accel-atrest expects 0, 0, -{G:.2f})")

    # (b) hand out-and-back: INT f_x dt ~ 0.
    it = float(d["hand_fx_integral_true"])
    im = float(d["hand_fx_integral_measured"])
    peak_fx = float(np.max(np.abs(d["hand_f_true"][:, 0])))
    print("\n-- (b) hand forward-then-back --")
    print(f"  peak |f_x| in the stroke: {peak_fx:.2f} m/s^2")
    print(f"  INT f_x dt over the out-and-back: true={it:+.3e} m/s, "
          f"measured={im:+.3e} m/s")
    print(f"  --> velocity change ~ 0 (out-and-back cancels; a bias would break "
          f"this -- motivates 'do not blindly integrate specific force').")

    # (c) free fall: near-weightless during the drop, hard spike at impact.
    fn_mean = float(d["freefall_fall_norm_mean"])
    fn_max = float(d["freefall_fall_norm_max"])
    ff_peak = float(np.max(np.abs(d["freefall_accel"])))
    print("\n-- (c) free fall + impact --")
    print(f"  |f| during the fall: mean={fn_mean:.3f} m/s^2, max={fn_max:.3f} m/s^2 "
          f"(eq:accel-freefall expects ~0)")
    print(f"  peak |accel| at impact: {ff_peak:.1f} m/s^2 ({ff_peak / G:.1f} g)")

    print("\nDone.")


if __name__ == "__main__":
    main()
