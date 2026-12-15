"""Synthesize an inertial measurement stream from a CAPTURED rigid-body
trajectory -- "real motion, modeled sensor".

This is the hybrid half of the book's data story. `scenarios.py` invents the
motion AND the sensor; the loaders in `loaders/` read a real sensor on real
motion. This module sits between them: the kinematics are a real person's,
recorded optically (CMU mocap, `loaders/cmu_mocap.py`), and only the SENSOR
is modeled, using the same `imu_model.apply_measurement_model` (eq:accel-model
/ eq:gyro-model) every synthetic scenario uses, with a fixed seed.

WHY IT EXISTS. The cleared, commercial-safe inertial corpus for Ch7 covers
about four people, one carry mode each, and contains no running at all. CMU
mocap covers 34 subjects and 789 locomotion trials including running, and its
terms permit commercial use. So the MOTION diversity the chapter's thesis
needs is available even though the matching inertial recordings are not.

SCOPE -- BINDING (MAESTRO RULING CH7-R4.2). Permitted uses: the
motion-DISTRIBUTION figure and the speed-pocket / model-capacity ABLATIONS,
i.e. claims about the motion. Forbidden uses: uncertainty-calibration
numbers and the case study, where the sensor's own error statistics ARE the
subject. Not a training backbone for the case-study model. Every figure
built from this discloses "real motion, modeled sensor" IN THE CAPTION.

THE HONEST LIMITS, all of which follow from the method rather than from
tuning:
  * Acceleration is a SECOND derivative of a 120 Hz optical position, so it
    has to be smoothed to be usable. The Savitzky-Golay differentiator below
    has a documented half-power point (`truth['accel_bandwidth_hz']`);
    heel-strike transients above it are attenuated, which is exactly the band
    a real accelerometer sees most sharply. The synthesized accelerometer is
    therefore SMOOTHER than a real one at the same mount.
  * The mount is rigid to the pelvis. There is no fabric damping, no pocket
    slop, no hand tremor, and no soft-tissue coupling.
  * Capture-volume trials are short (seconds to tens of seconds), so nothing
    here supports a long-horizon drift claim.
  * There is no magnetic environment at all: `mag` is None.
"""
from typing import Optional

import numpy as np

from . import units
from .imu_model import IMUErrorParams, apply_measurement_model
from .schema import IMUSample

# Gravity REACTION vector in the ENU-style Z-up world frame the mocap loader
# returns: a level, still device reads +g on its vertical axis, matching
# `scenarios.G_REF_DEFAULT` so the two generators agree on sign.
G_REF_ENU = np.array([0.0, 0.0, units.G0])

DISCLOSURE = "real motion (optical capture), modeled sensor -- not a measured IMU"


def _savgol_derivatives(x: np.ndarray, dt: float, window: int, polyorder: int):
    """Position, velocity and acceleration from one Savitzky-Golay fit, so all
    three come from the SAME smoothing rather than three different ones."""
    from scipy.signal import savgol_filter
    kw = dict(window_length=window, polyorder=polyorder, axis=0, mode="interp")
    p = savgol_filter(x, **kw)
    v = savgol_filter(x, deriv=1, delta=dt, **kw)
    a = savgol_filter(x, deriv=2, delta=dt, **kw)
    return p, v, a


def _savgol_bandwidth_hz(window: int, polyorder: int, fs_hz: float) -> float:
    """Half-power (-3 dB) frequency of the smoother actually used, measured
    from its impulse response rather than quoted from a rule of thumb."""
    from scipy.signal import savgol_coeffs, freqz
    c = savgol_coeffs(window, polyorder)
    w, h = freqz(c, worN=4096, fs=fs_hz)
    mag = np.abs(h)
    below = np.where(mag < mag[0] / np.sqrt(2.0))[0]
    return float(w[below[0]]) if below.size else float(fs_hz / 2.0)


def body_rates_from_quaternions(quat_xyzw: np.ndarray, dt: float) -> np.ndarray:
    """Body-frame angular rate from a sequence of orientations, using the exact
    constant-rate increment between consecutive samples (the rotation-vector of
    R_k^T R_{k+1} over dt) rather than a component-wise difference of angles."""
    from scipy.spatial.transform import Rotation
    R = Rotation.from_quat(quat_xyzw)
    rel = (R[:-1].inv() * R[1:]).as_rotvec() / dt        # (n-1,3), at interval midpoints
    w = np.empty((quat_xyzw.shape[0], 3))
    w[1:-1] = 0.5 * (rel[:-1] + rel[1:])                 # centred on each sample
    w[0], w[-1] = rel[0], rel[-1]
    return w


def imu_from_pose(t_s: np.ndarray, pos_world_m: np.ndarray, quat_xyzw: np.ndarray, *,
                  params: Optional[IMUErrorParams] = None, seed: int = 20260727,
                  smooth_window_s: float = 0.075, polyorder: int = 3,
                  g_ref: Optional[np.ndarray] = None,
                  source: str = "captured trajectory",
                  extra_meta: Optional[dict] = None) -> IMUSample:
    """Turn a captured pose history into an `IMUSample`.

    `pos_world_m` (n,3) and `quat_xyzw` (n,4, body -> world) must be on the
    uniform time grid `t_s`. With `params=None` the returned sample is the
    NOISELESS specific force and angular rate (useful for checking the
    kinematics); with `params` set, `imu_model.apply_measurement_model` adds
    the full bias / bias-instability / random-walk / noise stack under `seed`.

    `truth` carries the smoothed position, velocity, world acceleration, the
    noiseless body-frame specific force and rate, the smoother's parameters
    and its measured bandwidth, and the disclosure string -- everything a
    downstream script needs to state what it is looking at.
    """
    t = np.asarray(t_s, float).ravel()
    pos = np.asarray(pos_world_m, float)
    quat = np.asarray(quat_xyzw, float)
    n = t.size
    assert pos.shape == (n, 3) and quat.shape == (n, 4)
    dt_all = np.diff(t)
    dt = float(np.median(dt_all))
    if np.ptp(dt_all) > 1e-6 * max(dt, 1e-9) * 10:
        raise ValueError("imu_from_pose needs a uniform time grid; resample first")
    fs_hz = 1.0 / dt
    g_ref = G_REF_ENU if g_ref is None else np.asarray(g_ref, float)

    window = int(round(smooth_window_s / dt))
    window = max(polyorder + 2, window + (window + 1) % 2)      # odd, > polyorder
    if window >= n:
        window = n - 1 if (n - 1) % 2 == 1 else n - 2
    if window <= polyorder:
        raise ValueError(f"track too short ({n} samples) to differentiate with "
                         f"polyorder {polyorder}")

    p_s, vel, acc = _savgol_derivatives(pos, dt, window, polyorder)
    bw_hz = _savgol_bandwidth_hz(window, polyorder, fs_hz)

    from scipy.spatial.transform import Rotation
    R = Rotation.from_quat(quat)
    # specific force = world acceleration + gravity reaction, rotated into body axes
    f_world = acc + g_ref
    f_body = R.inv().apply(f_world)
    w_body = body_rates_from_quaternions(quat, dt)

    if params is None:
        accel, gyro, comps = f_body, w_body, None
    else:
        accel, gyro, comps = apply_measurement_model(f_body, w_body, params, fs_hz, seed)

    truth = {
        "pos_world_m": p_s, "vel_world_ms": vel, "accel_world_ms2": acc,
        "f_body_true_ms2": f_body, "omega_body_true_rads": w_body,
        "quat_xyzw": quat, "g_ref": g_ref.copy(),
        "smooth_window_samples": int(window), "smooth_window_s": float(window * dt),
        "savgol_polyorder": int(polyorder), "accel_bandwidth_hz": bw_hz,
        "seed": int(seed), "synthetic_sensor": True, "real_motion": True,
        "disclosure": DISCLOSURE,
    }
    if comps is not None:
        truth["accel_bias_total"] = comps["accel"]["total"]
        truth["gyro_bias_total"] = comps["gyro"]["total"]
    meta = {
        "scenario": "imu_from_pose", "source": source,
        "kind": "hybrid: real motion, modeled sensor",
        "disclosure": DISCLOSURE,
        "units": "accel m/s^2 (specific force, +g on the vertical axis at rest), gyro rad/s",
        "frame": "body axes of the captured segment; world is ENU-style Z-up",
        "sensor_model": "sim.imu_model.apply_measurement_model" if params else "none (noiseless truth)",
        "accel_bandwidth_hz": bw_hz,
    }
    meta.update(extra_meta or {})
    return IMUSample(t=t - t[0], accel=accel, gyro=gyro, mag=None, fs_hz=fs_hz,
                     truth=truth, meta=meta)


def cmu_synth_imu(subject: int, trial: int, *, params: Optional[IMUErrorParams] = None,
                  seed: int = 20260727, smooth_window_s: float = 0.075,
                  cache_dir=None, **kw) -> IMUSample:
    """Load one CMU trial and synthesize the IMU it never carried.

    The seed is derived from `seed`, subject and trial, so each trial gets its
    own noise realization while the whole set stays reproducible from one
    number.
    """
    from .loaders.cmu_mocap import load_cmu_trial
    d = load_cmu_trial(subject, trial, cache_dir=cache_dir)
    trial_seed = int(seed) + 1000 * int(subject) + int(trial)
    s = imu_from_pose(
        d["t_s"], d["pos_enu_m"], d["quat_xyzw"], params=params, seed=trial_seed,
        smooth_window_s=smooth_window_s,
        source=f"CMU mocap subject {int(subject):02d} trial {int(trial):02d}",
        extra_meta={"license": d["meta"]["license"], "cite_key": d["meta"]["cite_key"],
                    "cmu_subject": int(subject), "cmu_trial": int(trial),
                    "heading_alignment_deg": d["heading_alignment_deg"],
                    "role": "manifold distribution + speed/capacity ablations ONLY "
                            "(CH7-R4.2); never uncertainty numbers or the case study"},
        **kw)
    s.truth["mocap_speed_ms"] = d["speed_ms"]
    s.truth["mocap_pos_enu_m"] = d["pos_enu_m"]
    return s


def _selftest():
    from .loaders.cmu_mocap import load_cmu_trial
    from .schema import DatasetNotFoundError
    try:
        d = load_cmu_trial(7, 1)
    except DatasetNotFoundError as e:
        print("mocap_imu selftest SKIPPED (CMU trial not cached):", e.path)
        return
    s = imu_from_pose(d["t_s"], d["pos_enu_m"], d["quat_xyzw"])   # noiseless
    anorm = np.linalg.norm(s.accel, axis=1)
    assert 7.0 < np.median(anorm) < 13.0, np.median(anorm)     # dominated by gravity
    # a still start (if any) must read close to +g on the vertical axis in body frame
    vert = s.truth["f_body_true_ms2"]
    assert abs(np.median(np.linalg.norm(vert, axis=1)) - units.G0) < 3.0
    # gyro must be a plausible pelvis rate, not a numerical explosion
    assert np.percentile(np.linalg.norm(s.gyro, axis=1), 99) < 10.0
    # round-trip: integrating the synthesized world acceleration reproduces the
    # captured displacement (checks the sign/frame convention end to end)
    dt = 1.0 / s.fs_hz
    v = np.cumsum(s.truth["accel_world_ms2"], axis=0) * dt + s.truth["vel_world_ms"][0]
    p = np.cumsum(v, axis=0) * dt + s.truth["pos_world_m"][0]
    err = np.linalg.norm(p[-1] - s.truth["pos_world_m"][-1])
    span = np.linalg.norm(s.truth["pos_world_m"][-1] - s.truth["pos_world_m"][0])
    assert err < max(0.15 * span, 0.2), (err, span)
    print(f"mocap_imu selftest OK: n={len(s)} fs={s.fs_hz:.1f} Hz "
          f"median|a|={np.median(anorm):.2f} m/s^2 "
          f"gyro p99={np.percentile(np.linalg.norm(s.gyro, axis=1), 99):.2f} rad/s "
          f"accel bandwidth {s.truth['accel_bandwidth_hz']:.1f} Hz "
          f"re-integration error {err:.3f} m over {span:.2f} m")


if __name__ == "__main__":
    _selftest()
