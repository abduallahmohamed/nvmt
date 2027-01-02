"""Tight fusion: raw satellite ranges straight into the filter (the book's Chapter 10 code).

Why: a normal fix needs four satellites. With one to three in view this still helps.

HOW FAR TO TRUST IT: developed on the book's SIMULATED city drive.
Whole recordings only, not live, no rewinding of late data.
Use `Tracker` unless you have raw ranges and gaps with a few satellites in view."""
from __future__ import annotations

from typing import Optional

import numpy as np

from sim.pvt import bancroft
from sim.tight import (CHI2_1DOF_999, RawEpoch, SatObs, TightlyCoupledEKF,
                       initialize_from_first_epochs)
from sim.tracker import (_ecef_to_ned_rotation, ecef_to_geodetic, init_attitude_ned,
                         ned_to_geodetic, rotmat)

from .engine import tilt_heading_cov
from .errors import ConfigError, DataError
from .files import Track
from .guard import MOST, number
from .platforms import resolve
from .sensors import IMU, three
from .tracker import UNKNOWN_HEADING_STD, Tuning, angles_deg


class _TightFilter(TightlyCoupledEKF):
    """The initial heading prior is about local Down, expressed in body axes."""
    initial_quat = None

    def P0(self):
        P = super().P0()
        if self.initial_quat is not None:
            P[6:9, 6:9] = tilt_heading_cov(self.initial_quat, np.sqrt(self.P0_att),
                                            np.sqrt(self.P0_heading))
        return P


def _sat_rows(raw):
    """Return fields, input-order masks and first valid rows sorted by (time, satellite)."""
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
    # the same door as live: no broken rows, and one satellite counts once at one instant
    if not m:
        raise DataError("No satellite observations.")
    whole = np.all([np.isfinite(v.reshape(m, -1)).all(1) for v in r.values()], axis=0)
    whole &= (r["pr_std"] > 0) & (r["rr_std"] > 0)
    fractional = np.flatnonzero(whole & (r["sat"] != np.trunc(r["sat"])))
    if fractional.size:
        raise DataError(f"Satellite IDs must be integers. Check data row {fractional[0] + 1}.")
    # unique returns the first occurrence of each key in sorted key order.
    # Keep that order for the initial solve as well as every later update.
    _, first = np.unique(np.c_[r["t"], r["sat"]][whole], axis=0, return_index=True)
    order = np.flatnonzero(whole)[first]
    once = np.zeros(m, bool)
    once[order] = True
    return r, whole, once, order


def _code_support(stamps, epochs, used=None):
    """Count codes after initialization, including timestamps with only invalid rows."""
    offered = np.array([len(ep.sats) for ep in epochs[1:]], int)
    accepted = np.zeros(len(stamps), int)
    slots = np.searchsorted(stamps, [ep.t for ep in epochs[1:]])
    accepted[slots] = offered if used is None else used
    codes, counts = np.unique(accepted, return_counts=True)
    # Bound each run of weak epochs by stronger ones or the recording edges.
    bounds = np.flatnonzero(np.r_[True, accepted >= 4, True])
    return dict(initial_codes=len(epochs[0].sats), codes_offered=int(offered.sum()),
                codes_accepted=int(accepted.sum()), codes_rejected=int(offered.sum() - accepted.sum()),
                epochs_by_accepted_codes={str(n): int(k) for n, k in zip(codes, counts)},
                epochs_below_four_accepted=int((accepted < 4).sum()),
                longest_run_below_four_accepted=int(np.diff(bounds).max() - 1))


def _lever_start(start, gravity, sweep, platform, velocity_var):
    """Remove antenna sweep from Doppler before interpreting vehicle course."""
    antenna = start["v0"]
    north, east = antenna[:2]
    course = np.arctan2(east, north)
    # In a level frame aligned with vehicle heading, the horizontal antenna
    # velocity is (forward speed + a, b). Its norm is independent of heading.
    a, b, _ = rotmat(init_attitude_ned(gravity)) @ sweep
    along = np.sqrt(max(0., north**2 + east**2 - b**2))
    sigma3 = 3 * np.sqrt(velocity_var)
    # Both signs of the square root are possible if the sweep is sufficiently
    # far backwards. Do not infer course from an ambiguous or weak solution.
    observed = bool(platform["course_heading"] and along > sigma3 and along + a > sigma3
                    and along - a > max(platform["course_min_ms"], sigma3))
    if observed:
        yaw = course - np.arctan2(b, along)
        # Local slope of yaw with respect to transverse antenna velocity.
        variance = max(velocity_var / along**2, np.radians(1.)**2)
    else:
        # Choose the unknown yaw that minimizes horizontal translation. A
        # rotating antenna on a stationary mount should not create motion.
        yaw = course - np.arctan2(b, a) if np.hypot(a, b) and np.hypot(north, east) else 0.
        variance = UNKNOWN_HEADING_STD ** 2
    start["q0"] = init_attitude_ned(gravity, heading_rad=yaw)
    start["v0"] = antenna - rotmat(start["q0"]) @ sweep
    return observed, variance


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
    tuning     fields of `sim.tight.TightlyCoupledEKF`, SI units. By default
               the filter gates all codes at an epoch against the same prior.
               Set sequential=True to update one satellite at a time.
               Requesting include_doppler_lever_rate selects sequential updates
               with relinearization. The first available gyro sample at or
               after the initial fix also corrects the initial IMU velocity
               for antenna rotation. Incompatible modes are rejected.
    smoother   "none", "fixed_lag" (uses lag_s more seconds) or "batch"; then there is one row
               per satellite instant instead of one per IMU sample
    The first valid row for each (time, satellite ID) wins. All solves process
    those rows in ascending time and satellite ID order. A satellite instant
    between IMU samples splits the step using the same interval-end reading
    on each side. The unsmoothed output keeps the original IMU timestamps.
    Offline initialization uses the first 0.5 s of acceleration to estimate tilt.
    Position needs five valid satellites. Doppler initializes device heading
    only when the platform assumes that Forward follows travel (course_heading)
    and horizontal speed exceeds both course_min_ms and three times the solved
    per-axis velocity standard deviation. Otherwise yaw starts arbitrary with
    unknown heading uncertainty. Vertical motion alone gives no course.

    tight_diagnostics measures time_to_first_fix_s from the first valid IMU
    sample and tilt_lookahead_s from the initial fix to the last sample used for
    tilt. initial_speed_ms is horizontal IMU speed. With lever rate enabled,
    ambiguous forward speeds or weak along-track Doppler leave heading
    unknown, with nominal yaw chosen to minimize horizontal translation.
    heading_observed refers to
    initialization only. Epoch totals count
    distinct finite timestamps. epochs_partial counts epochs with one to three
    valid satellites after startup, including any later rejected by the filter.
    initial_codes counts the satellites used to initialize. codes_offered,
    codes_accepted and codes_rejected count valid, distinct pseudoranges after
    initialization within the IMU span. epochs_by_accepted_codes is a histogram
    with string keys. epochs_below_four_accepted and longest_run_below_four_accepted
    count epochs, including zero accepted at an all-invalid or all-rejected
    timestamp. Missing timestamps are never inferred.
    The smoother uses all valid observations without the filter's outlier gate.
    """
    r, whole, once, order = _sat_rows(raw)
    receipts = np.unique(r["t"][np.isfinite(r["t"])])
    counts = {}
    for name, bad in (("sat_invalid", ~whole), ("sat_duplicate", whole & ~once)):
        if bad.any():
            counts[name] = int(bad.sum())
    r = {k: v[order] for k, v in r.items()}
    pr_std, rr_std = r["pr_std"], r["rr_std"]
    t = np.asarray(imu_data["t"], float)
    gyr, acc = imu.gyro_si(imu_data["gyro"]), imu.accel_si(imu_data["accel"])
    whole = np.isfinite(t) & (np.abs(gyr).max(1) <= MOST["gyro"]) & (np.abs(acc).max(1) <= MOST["accel"])
    if not whole.all():
        counts["imu_invalid_sample"] = int((~whole).sum())
        t, gyr, acc = t[whole], gyr[whole], acc[whole]
    if not len(t) or (np.diff(t) <= 0).any():
        raise DataError("IMU times must increase.")
    times_all, sizes = np.unique(r["t"], return_counts=True)
    inside = (times_all >= t[0]) & (times_all <= t[-1])
    usable = np.flatnonzero(inside & (sizes >= 5))
    if not len(usable):
        raise DataError("No instant inside the IMU recording has five satellites.")
    times = times_all[inside & (times_all >= times_all[usable[0]])]
    in_span = receipts[(receipts >= t[0]) & (receipts <= t[-1])]
    before = int(np.sum(in_span < times[0]))
    diagnostics = dict(time_to_first_fix_s=float(times[0] - t[0]),
                       epochs_outside_imu=len(receipts) - len(in_span),
                       epochs_before_start=before,
                       epochs_invalid=len(in_span) - before - len(times),
                       epochs_partial=int(np.sum(inside & (times_all > times[0]) & (sizes < 4))))
    first = r["t"] == times[0]
    roots = bancroft(r["sat_pos"][first], r["pseudorange"][first])
    if not roots:
        raise DataError("The first instant gives no position: check satellite positions and ranges.")
    here = min(roots, key=lambda x: abs(x["radius_m"] - 6.371e6))["x"][:3]
    origin = tuple(float(x) for x in ecef_to_geodetic(here))
    C = _ecef_to_ned_rotation(origin[0], origin[1])
    pos, vel = (r["sat_pos"] - here) @ C.T, r["sat_vel"] @ C.T
    lo, hi = np.searchsorted(r["t"], times), np.searchsorted(r["t"], times, "right")
    epochs = [RawEpoch(float(tk), [SatObs(int(r["sat"][j]), pos[j], float(r["pseudorange"][j]),
                                          float(pr_std[j]), vel[j], float(r["range_rate"][j]),
                                          float(rr_std[j])) for j in range(a, b)])
              for tk, a, b in zip(times, lo, hi)]
    keep = t >= times[0]
    t, gyr, acc = t[keep], gyr[keep], acc[keep]
    if not len(t):
        raise DataError("The IMU recording ends before the first usable satellite instant.")
    n_tilt = max(1, int(np.searchsorted(t, t[0] + 0.5)))
    gravity = acc[:n_tilt].mean(0)
    diagnostics["tilt_lookahead_s"] = float(t[n_tilt - 1] - times[0])
    try:
        init = initialize_from_first_epochs(epochs, gravity)
    except ValueError as e:
        raise DataError(str(e)) from e
    # Tiny reported Doppler errors can make drift at rest look significant.
    # Apply the platform's motion threshold independently of that precision.
    _, plat = resolve(platform)
    start = init["run_kwargs"]
    ekf = make_filter(imu, platform, lever_arm_m, {**init["P0"], **(tuning or {})}, smoother)
    speed = float(np.hypot(*start["v0"][:2]))
    threshold = max(plat["course_min_ms"], 3.0 * np.sqrt(init["P0"]["P0_vel"]))
    observed = bool(plat["course_heading"] and speed > threshold)
    heading_var = init["P0"]["P0_heading"]
    sweep = np.cross(gyr[0], ekf.lever_arm) if ekf.include_doppler_lever_rate else None
    if sweep is not None and np.any(sweep):
        observed, heading_var = _lever_start(start, gravity, sweep, plat, init["P0"]["P0_vel"])
        speed = float(np.hypot(*start["v0"][:2]))
    elif not observed:
        start["q0"] = init_attitude_ned(gravity)
        heading_var = UNKNOWN_HEADING_STD ** 2
    if "P0_heading" not in (tuning or {}):
        ekf.P0_heading = heading_var
    diagnostics.update(heading_observed=observed, initial_speed_ms=speed)
    # the ranges place the ANTENNA; the filter carries the IMU
    ekf.initial_quat = start["q0"]
    start["p0"] = start["p0"] - rotmat(start["q0"]) @ ekf.lever_arm
    # The solved state is the state AT the first instant. `TightlyCoupledEKF.run` takes one step
    # before its first row, as long as the next one; two rows at the first instant make that step
    # zero, and the step to the first IMU sample as long as it really is.
    run = [np.r_[times[0], times[0], t], gyr[[0, 0, *range(len(t))]], acc[[0, 0, *range(len(t))]]]
    sources = ("imu", "sat")
    post_start = in_span[before + 1:]
    if smoother != "none":
        from .smooth import smooth
        result = smooth(ekf, *run, dict(epochs=epochs[1:]), init["run_kwargs"], ekf.P0(), origin, smoother,
                        lag_s, counts, {"initialization": sources, "smoother": sources})
        diagnostics.update(_code_support(post_start, epochs))
        result.tight_diagnostics = dict(diagnostics, epochs_applied=len(times), epochs_rejected=0)
        return result
    from .smooth import _split_imu
    # Include the already aligned initial epoch even in an initialization-only
    # recording. Only later epochs supply updates to the filter.
    run = _split_imu(*run, epochs)
    res = ekf.run(*run, epochs[1:], **init["run_kwargs"])
    # Drop inserted steps and both startup rows, even when t[0] equals the fix.
    native = np.searchsorted(run[0], t, side="right") - 1
    for k in ("pos", "vel", "quat", "P_diag"):
        setattr(res, k, getattr(res, k)[native])
    ang = np.array([angles_deg(q) for q in res.quat])
    lat, lon, alt = ned_to_geodetic(res.pos, *origin)
    applied = np.r_[times[0], res.epoch_t[res.epoch_n_used > 0]]
    diagnostics.update(_code_support(post_start, epochs, res.epoch_n_used))
    diagnostics.update(epochs_applied=len(applied), epochs_rejected=len(times) - len(applied))
    ages = t - applied[np.searchsorted(applied, t, "right") - 1]
    status = np.where(ages > Tuning.coast_after_s, "coasting", "tracking")
    nan = np.full(len(t), np.nan)
    return Track(t, status, lat, lon, alt, res.pos, res.vel,
                 np.sqrt(np.maximum(res.P_diag[:, :3], 0)), ang[:, 0], ang[:, 1], ang[:, 2], nan,
                 ages, counts, origin, pass_sensors={
                     "initialization": sources,
                     "filter": sources if len(applied) > 1 else ("imu",)}, tight_diagnostics=diagnostics)


def make_filter(imu: IMU, platform, lever_arm_m, tuning, smoother="none") -> TightlyCoupledEKF:
    """The filter `run_tight` uses; `nvmt check` builds it too, to find wrong settings."""
    cfg = imu.filter_noise(resolve(platform)[1])
    # Only the relinearized sequential path supplies angular velocity to
    # range_rate_row. Preserve that path for callers requesting lever rate.
    options = tuning or {}
    lever_rate = options.get("include_doppler_lever_rate", False)
    if lever_rate and (smoother != "none" or not all(options.get(k, True) for k in
                                                    ("sequential", "relinearize_each", "use_doppler"))):
        raise ConfigError("include_doppler_lever_rate requires sequential=True, relinearize_each=True, "
                          "use_doppler=True and smoother: none.")
    cfg.update(gate_chi2_1dof=CHI2_1DOF_999, sequential=lever_rate,
               lever_arm=imu._C @ np.array(three(lever_arm_m, "lever_arm_m")))
    for k, v in (tuning or {}).items():
        if not isinstance(v, bool) and v is not None and np.ndim(v) == 0 and number(v) is None:
            raise ConfigError(f"tuning.{k} must be a number, got {v!r}.")
    try:
        return _TightFilter(**{**cfg, **(tuning or {})})
    except TypeError as e:
        raise ConfigError(f"tuning: {e}") from e
