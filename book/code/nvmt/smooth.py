"""Smoothing a whole recording: each row may also use what came after it (Chapter 10). The
solver is the book's `sim.smoother.FixedLagSmoother`. Never the live answer."""
from __future__ import annotations

import numpy as np

from sim.heading import heading_variance
from sim.smoother import FixedLagSmoother
from sim.tight import TightlyCoupledEKF
from sim.tracker import ned_to_geodetic

from .errors import ConfigError, DataError
from .files import Track
from .tracker import UNKNOWN_HEADING_STD, angles_deg

BATCH_LIMIT = 120                    # measurements: the work grows with the fourth power


def smooth(cfg, t, gyr, acc, measurements, start, P0, origin, kind, lag_s, flags=None):
    """A `Track` with one row per measurement. `start`: q0, p0, v0, ... of the state at t[0]."""
    n = len(next(iter(measurements.values())))
    if kind == "batch" and n > BATCH_LIMIT:
        raise ConfigError(f"smoother batch solves everything at once: at most {BATCH_LIMIT} GPS readings, "
                          f"this recording has {n}. Use fixed_lag, or cut or thin the recording.")
    if not n:
        raise DataError("Nothing to smooth: no GPS reading after the start.")
    args = {"epochs": [], **measurements, **start}
    r = FixedLagSmoother(cfg, window_s=None if kind == "batch" else lag_s).run(
        t, gyr, acc, P0=P0, **args)
    ang = np.array([angles_deg(q) for q in r.sm_quat])
    std = np.sqrt([max(heading_variance(P, q), 0.0) for P, q in zip(r.sm_P_att, r.sm_quat)])
    lat, lon, alt = ned_to_geodetic(r.sm_pos, *origin)
    return Track(r.sm_t, np.full(len(r.sm_t), "smoothed"), lat, lon, alt, r.sm_pos, r.sm_vel,
                 np.sqrt(np.maximum(r.sm_P_diag[:, :3], 0)), ang[:, 0], ang[:, 1], ang[:, 2],
                 np.degrees(np.minimum(std, UNKNOWN_HEADING_STD)), np.zeros(len(r.sm_t)), flags or {}, origin)


def smooth_loose(tr, track, imu, fixes, kind, lag_s):
    """Smooth a recording the live `Tracker` has just gone through. `imu`: (t, gyro, accel) as
    the filter saw them. The live run gives the start, and decides which fixes are outliers."""
    s = tr.started
    if tr.flag_counts.get("restarted_after_imu_gap"):
        raise DataError("The smoother cannot bridge a long hole in the IMU data: cut the recording there.")
    f = tr.ekf
    cfg = TightlyCoupledEKF(gyro_arw=f.gyro_arw, accel_vrw=f.accel_vrw, gyro_bias_rw=f.gyro_bias_rw,
                            accel_bias_rw=f.accel_bias_rw, lever_arm=f.lever_arm)
    t, gyr, acc = imu
    keep = t > s.t
    t, gyr, acc = t[keep], gyr[keep], acc[keep]
    if not len(t):
        raise DataError("Nothing to smooth: the first GPS fix came with the last IMU sample.")
    good, level_t = [], s.level_t
    for x in sorted(fixes, key=lambda x: x.t):
        if s.t < x.t <= t[-1]:
            i = min(np.searchsorted(track.time, x.t), len(track) - 1)
            off = np.abs(x.pos_ned - track.position_ned[i]) / np.hypot(x.pos_std, track.position_std_m[i])
            if tr.tuning.gate_chi2 is None or (off @ off) < tr.tuning.gate_chi2:
                x, level_t = tr.engine.weight_course(x, level_t)
                good.append(x)
    P0 = cfg.P0()
    P0[:15, :15] = s.P[:15, :15] + 1e-9 * np.eye(15)
    p, v, q, bg, ba, _ = s.x
    ix = [0, 0, *range(len(t))]
    return smooth(cfg, np.r_[s.t, s.t, t], gyr[ix], acc[ix], dict(fixes=good),
                  dict(q0=q, p0=p, v0=v, bg0=bg, ba0=ba), P0, tr.origin, kind, lag_s, tr.flag_counts)
