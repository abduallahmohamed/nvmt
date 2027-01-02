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


def _split_imu(t, gyr, acc, observations):
    """End a propagation step exactly at each measurement used by the solver.

    As in Engine._advance, the IMU reading at t[i] covers (t[i-1], t[i]].
    Each part of a split interval uses that same reading. Preserve the
    repeated start time that gives the solver its zero-duration first step.
    """
    times = np.unique([o.t for o in observations])
    if times[0] < t[0] or times[-1] > t[-1]:
        raise DataError("Smoother measurements must lie inside the IMU recording.")
    ends = np.searchsorted(t, times)
    split = t[ends] != times
    if not split.any():
        return t, gyr, acc
    i = ends[split]
    return (np.insert(t, i, times[split]), np.insert(gyr, i, gyr[i], axis=0),
            np.insert(acc, i, acc[i], axis=0))


def smooth(cfg, t, gyr, acc, measurements, start, P0, origin, kind, lag_s, flags, pass_sensors):
    """A `Track` with one row per measurement. `start`: q0, p0, v0, ... of the state at t[0]."""
    observations = next(iter(measurements.values()))
    n = len(observations)
    if kind == "batch" and n > BATCH_LIMIT:
        raise ConfigError(f"smoother batch solves everything at once: at most {BATCH_LIMIT} GPS readings, "
                          f"this recording has {n}. Use fixed_lag, or cut or thin the recording.")
    if not n:
        raise DataError("Nothing to smooth: no GPS reading after the start.")
    t, gyr, acc = _split_imu(t, gyr, acc, observations)
    args = {"epochs": [], **measurements, **start}
    r = FixedLagSmoother(cfg, window_s=None if kind == "batch" else lag_s).run(
        t, gyr, acc, P0=P0, **args)
    # The solver includes its initial prior node. A distinct correction at
    # that very instant gets its own factor, but only one output row.
    first = 1 if r.sm_t[0] == r.sm_t[1] else 0
    times, quats, positions = r.sm_t[first:], r.sm_quat[first:], r.sm_pos[first:]
    ang = np.array([angles_deg(q) for q in quats])
    std = np.sqrt([max(heading_variance(P, q), 0.0) for P, q in zip(r.sm_P_att[first:], quats)])
    lat, lon, alt = ned_to_geodetic(positions, *origin)
    return Track(times, np.full(len(times), "smoothed"), lat, lon, alt, positions, r.sm_vel[first:],
                 np.sqrt(np.maximum(r.sm_P_diag[first:, :3], 0)), ang[:, 0], ang[:, 1], ang[:, 2],
                 np.degrees(np.minimum(std, UNKNOWN_HEADING_STD)), np.zeros(len(times)), flags, origin,
                 pass_sensors=pass_sensors)


def smooth_loose(tr, imu, kind, lag_s):
    """Smooth a recording the live `Tracker` has just gone through. `imu`: (t, gyro, accel) as
    the filter saw them. The live run gives the start, and decides which fixes are outliers."""
    s = tr.started
    if tr.flag_counts.get("restarted_after_imu_gap"):
        raise DataError("The smoother cannot bridge a long hole in the IMU data: cut the recording there.")
    if tr.flag_counts.get("position_reset_to_gps"):
        reset = tr.engine.state.flags["position_reset_to_gps"]
        raise DataError(f"The smoother cannot bridge a GPS position reset at {reset:.6f} s. "
                        "Split the recording at the reset or use smoother: none.")
    f = tr.ekf
    cfg = TightlyCoupledEKF(gyro_arw=f.gyro_arw, accel_vrw=f.accel_vrw, gyro_bias_rw=f.gyro_bias_rw,
                            accel_bias_rw=f.accel_bias_rw, lever_arm=f.lever_arm)
    t, gyr, acc = imu
    keep = t > s.t
    t, gyr, acc = t[keep], gyr[keep], acc[keep]
    if not len(t):
        raise DataError("Nothing to smooth: the first GPS fix came with the last IMU sample.")
    good, level_t = [], s.level_t
    # Streaming rows are frozen at publication. They may predate a late fix
    # or a rewind that changed a gating decision. Use the final decisions.
    for raw in sorted(tr.seen, key=lambda x: x.t):
        if raw.decision.applied and not raw.decision.initializes and s.t <= raw.t <= t[-1]:
            x, level_t = tr.engine.weight_course(tr._ned(raw), level_t)
            good.append(x)
    P0 = cfg.P0()
    P0[:15, :15] = s.P[:15, :15] + 1e-9 * np.eye(15)
    p, v, q, bg, ba, _ = s.x
    ix = [0, 0, *range(len(t))]
    result = smooth(cfg, np.r_[s.t, s.t, t], gyr[ix], acc[ix], dict(fixes=good),
                    dict(q0=q, p0=p, v0=v, bg0=bg, ba0=ba), P0, tr.origin, kind, lag_s, tr.flag_counts,
                    {"filter": tr._filter_sensors(), "smoother": ("imu", "gps")})
    result.tracker = tr
    if good[0].t > s.t:
        result.gps_age_s[0] = np.nan if s.fix_used_t is None else s.t - s.fix_used_t
    return result
