"""Tight fusion: raw satellite ranges straight into the filter (the book's Chapter 10 code).

Why: a normal fix needs four satellites. With one to three in view this still helps.

HOW FAR TO TRUST IT: shown only on the book's SIMULATED city drive. No real receiver log
has been run through it here. Whole recordings only, not live, no rewinding of late data.
Use `Tracker` unless you have raw ranges and gaps with a few satellites in view."""
from __future__ import annotations

from typing import Optional

import numpy as np

from sim.pvt import bancroft
from sim.tight import (CHI2_1DOF_999, RawEpoch, SatObs, TightlyCoupledEKF,
                       initialize_from_first_epochs)
from sim.tracker import _ecef_to_ned_rotation, ecef_to_geodetic, ned_to_geodetic, rotmat

from .errors import ConfigError, DataError
from .files import Track
from .guard import MOST, number
from .platforms import resolve
from .sensors import IMU, three
from .tracker import angles_deg


def run_tight(imu: IMU, imu_data: dict, raw: dict, platform="car", lever_arm_m=(0, 0, 0),
              tuning: Optional[dict] = None, smoother: str = "none", lag_s: float = 15.0) -> Track:
    """Track a recording from raw satellite ranges.

    imu        describes the IMU; imu_data: {"t": s, "gyro": (n, 3), "accel": (n, 3)}
    raw        one row per satellite per instant, as arrays:
               t           s, IMU clock, the same value for all satellites of one instant
               sat         satellite number
               sat_pos     (m, 3) m, Earth-fixed, when the signal left, turned for the
                           Earth's rotation during the flight
               sat_vel     (m, 3) m/s, Earth-fixed
               pseudorange m, corrected for satellite clock and atmosphere
               range_rate  m/s, corrected for satellite clock drift
               pr_std, rr_std   1-sigma errors, m and m/s (optional: 5 and 0.5, assumed)
    tuning     fields of `sim.tight.TightlyCoupledEKF`, SI units
    smoother   "none", "fixed_lag" (uses lag_s more seconds) or "batch"; then there is one row
               per satellite instant instead of one per IMU sample
    Offline initialization uses the first 0.5 s of acceleration to estimate tilt.
    The first instant needs at least five satellites and some movement to start heading."""
    need = ("t", "sat", "sat_pos", "sat_vel", "pseudorange", "range_rate")
    missing = [k for k in need if raw.get(k) is None]
    if missing:
        raise DataError(f"raw is missing: {', '.join(missing)}.")
    r = {k: np.asarray(raw[k], float) for k in (*need, "pr_std", "rr_std") if raw.get(k) is not None}
    m = r["t"].size
    for key, v in r.items():
        shape = (m, 3) if key in ("sat_pos", "sat_vel") else (m,)
        if v.shape != shape:
            raise DataError(f"Expected {key} with shape {shape}, received {v.shape}.")
    r.setdefault("pr_std", np.full(m, 5.0))
    r.setdefault("rr_std", np.full(m, 0.5))
    counts = {}
    # the same door as live: no broken rows, and one satellite counts once at one instant
    if not m:
        raise DataError("No satellite observations.")
    whole = np.all([np.isfinite(v.reshape(m, -1)).all(1) for v in r.values()], axis=0)
    whole &= (r["pr_std"] > 0) & (r["rr_std"] > 0)
    if np.any(whole & (r["sat"] != np.trunc(r["sat"]))):
        raise DataError("Satellite IDs must be integers.")
    _, first = np.unique(np.c_[r["t"], r["sat"]][whole], axis=0, return_index=True)
    once = np.zeros(m, bool)
    once[np.flatnonzero(whole)[first]] = True
    for name, bad in (("sat_invalid", ~whole), ("sat_duplicate", whole & ~once)):
        if bad.any():
            counts[name] = int(bad.sum())
    r = {k: v[whole & once] for k, v in r.items()}
    pr_std, rr_std = r["pr_std"], r["rr_std"]
    t = np.asarray(imu_data["t"], float)
    gyr, acc = imu.gyro_si(imu_data["gyro"]), imu.accel_si(imu_data["accel"])
    whole = np.isfinite(t) & (np.abs(gyr).max(1) <= MOST["gyro"]) & (np.abs(acc).max(1) <= MOST["accel"])
    if not whole.all():
        counts["imu_invalid_sample"] = int((~whole).sum())
        t, gyr, acc = t[whole], gyr[whole], acc[whole]
    if not len(t) or (np.diff(t) <= 0).any():
        raise DataError("IMU times must increase.")
    times = np.unique(r["t"])
    times = times[(times >= t[0]) & (times <= t[-1])]
    while len(times) and (r["t"] == times[0]).sum() < 5:
        times = times[1:]
    if not len(times):
        raise DataError("No instant inside the IMU recording has five satellites.")
    first = r["t"] == times[0]
    roots = bancroft(r["sat_pos"][first], r["pseudorange"][first])
    if not roots:
        raise DataError("The first instant gives no position: check satellite positions and ranges.")
    here = min(roots, key=lambda x: abs(x["radius_m"] - 6.371e6))["x"][:3]
    origin = tuple(float(x) for x in ecef_to_geodetic(here))
    C = _ecef_to_ned_rotation(origin[0], origin[1])
    pos, vel = (r["sat_pos"] - here) @ C.T, r["sat_vel"] @ C.T
    order = np.argsort(r["t"], kind="stable")
    lo, hi = np.searchsorted(r["t"][order], times), np.searchsorted(r["t"][order], times, "right")
    epochs = [RawEpoch(float(tk), [SatObs(int(r["sat"][j]), pos[j], float(r["pseudorange"][j]),
                                          float(pr_std[j]), vel[j], float(r["range_rate"][j]),
                                          float(rr_std[j])) for j in order[a:b]])
              for tk, a, b in zip(times, lo, hi)]
    keep = t >= times[0]
    t, gyr, acc = t[keep], gyr[keep], acc[keep]
    if not len(t):
        raise DataError("The IMU recording ends before the first usable satellite instant.")
    try:
        init = initialize_from_first_epochs(epochs, acc[:max(1, int((t < t[0] + 0.5).sum()))].mean(0))
    except ValueError as e:
        raise DataError(str(e)) from e
    ekf = make_filter(imu, platform, lever_arm_m, {**init["P0"], **(tuning or {})})
    # the ranges place the ANTENNA; the filter carries the IMU
    start = init["run_kwargs"]
    start["p0"] = start["p0"] - rotmat(start["q0"]) @ ekf.lever_arm
    # The solved state is the state AT the first instant. `TightlyCoupledEKF.run` takes one step
    # before its first row, as long as the next one; two rows at the first instant make that step
    # zero, and the step to the first IMU sample as long as it really is.
    run = [np.r_[times[0], times[0], t], gyr[[0, 0, *range(len(t))]], acc[[0, 0, *range(len(t))]]]
    if smoother != "none":
        from .smooth import smooth
        return smooth(ekf, *run, dict(epochs=epochs[1:]), init["run_kwargs"], ekf.P0(), origin, smoother,
                      lag_s, counts)
    res = ekf.run(*run, epochs[1:], **init["run_kwargs"])
    for k in ("pos", "vel", "quat", "P_diag"):
        setattr(res, k, getattr(res, k)[2:])
    ang = np.array([angles_deg(q) for q in res.quat])
    lat, lon, alt = ned_to_geodetic(res.pos, *origin)
    seen = times[np.maximum(np.searchsorted(times, t, "right") - 1, 0)]
    nan = np.full(len(t), np.nan)
    return Track(t, np.full(len(t), "tracking"), lat, lon, alt, res.pos, res.vel,
                 np.sqrt(np.maximum(res.P_diag[:, :3], 0)), ang[:, 0], ang[:, 1], ang[:, 2], nan,
                 t - seen, counts, origin)


def make_filter(imu: IMU, platform, lever_arm_m, tuning) -> TightlyCoupledEKF:
    """The filter `run_tight` uses; `nvmt check` builds it too, to find wrong settings."""
    cfg = imu.filter_noise(resolve(platform)[1])
    cfg.update(gate_chi2_1dof=CHI2_1DOF_999,
               lever_arm=imu._C @ np.array(three(lever_arm_m, "lever_arm_m")))
    for k, v in (tuning or {}).items():
        if not isinstance(v, bool) and v is not None and np.ndim(v) == 0 and number(v) is None:
            raise ConfigError(f"tuning.{k} must be a number, got {v!r}.")
    try:
        return TightlyCoupledEKF(**{**cfg, **(tuning or {})})
    except TypeError as e:
        raise ConfigError(f"tuning: {e}") from e
