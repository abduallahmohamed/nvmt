"""What is switched on, how healthy it is, and the record a device may send home."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .errors import NvmtError


@dataclass
class System:
    """One row per stage, in the order data flows: (stage, on?, setting, book code, chapter)."""
    rows: list

    def __str__(self):
        w = max(len(r[0]) for r in self.rows)
        return "\n".join(f"{n:<{w}}  {'ON ' if on else 'off'}  {what}   [{code}, ch. {ch}]"
                         for n, on, what, code, ch in self.rows)


def describe(tr) -> System:
    from .points import FixTracker
    if isinstance(tr, FixTracker):
        return System([
            ("platform", True, tr.platform, "nvmt.platforms", 7),
            ("fusion", True, f"position_only: fixes and the motion model {tr.kind!r}, no IMU",
             "sim.motion, sim.imm", 7),
            ("late data", tr.late_data == "rewind", tr.late_data, "timing.core rules", 11),
            ("forecast", True, "the same motion model", "sim.motion", 9)])
    c, m, tn = tr.conditioning, tr.mag, tr.tuning
    cleaning = [] if c is None else (
        [c.spikes] * (c.spikes != "none") + [f"notch {c.notch_hz} Hz"] * (c.vibration == "notch")
        + ["clipping"] * c.clipping)
    if tr.windows is None:
        aids = "none"
    else:
        aids = "wheel speed" if tr.wheel is not None else f"GPS gaps: {tr.gap_aid}"
    rows = [
        ("platform", True, tr.platform + "; every value: nvmt platforms", "nvmt.platforms", 7),
        ("gyro bias at stillness", tr.gyro_bias == "still", "found while lying still, then tracked",
         "sim.tracker", 2),
        ("magnetometer offset", m is not None,
         "no magnetometer" if m is None else
         ("online, unused until settled" if tr.hard_iron else f"fixed at {tuple(m.hard_iron)}"),
         "02_mag_online_calibration.py", 2),
        ("magnetometer gate", m is not None and tr.mag_gate, "disturbed readings are left out",
         "nvmt.tracker", 2),
        ("conditioning", c is not None,
         (", ".join(cleaning) or "nothing selected") + f"; {c.delay_samples}+ samples late"
         if c else "raw samples go straight in", "sim.conditioning", 3)]
    if tr.orient is not None:
        return System(rows + [("attitude", True, f"{tr.orient.kind}, {9 if m is not None else 6} axes",
                               "sim.attitude", 4),
                              ("fusion", False, "no GPS in this setup: attitude only", "sim.tracker", 6)])
    kind = tr.plat["forecast_model"] if tr.forecast == "auto" else tr.forecast
    return System(rows + [
        ("attitude", True, "carried inside the fusion filter", "sim.tracker", 4),
        ("satellite cleaning", False, "runs when you call add_satellites",
         "sim.gnss_conditioning", 5),
        ("fusion", True, "loose: IMU + GPS fixes (raw ranges: fusion tight)", "sim.tracker", 6),
        ("barometer", tr.baro is not None, "steadies the height", "sim.baro", 6),
        ("zero velocity", tr.use_still, "speed held at zero while really still",
         "nvmt.engine, not in the book's tracker", 6),
        ("motion aids", aids != "none", aids, "sim.tracker windows", 8),
        ("forecast", True, f"{kind}, on request: predict(seconds)", "prediction.core", 9),
        ("late data", tn.history_s > 0 and tr.late_data == "rewind",
         f"rewinds up to {tn.history_s:g} s" if tr.late_data == "rewind" else tr.late_data,
         "timing.core rules", 11),
        ("start heading", tr.start_heading != "unknown", tr.start_heading, "sim.tracker", 12),
        ("health", True, "health(); session_record() " + ("ready" if tr._record is not None else
                                                          "needs record=True"), "sim.telemetry", 13),
    ])


def health(tr) -> dict:
    s = tr.engine.state if tr.engine is not None else None
    dts = np.array(tr._dts) if len(tr._dts) else np.array([np.nan])
    out = {"status": tr.state.status, "flags_now": list(tr._now_flags()),
           "flag_counts": tr.flag_counts,
           "imu_rate_hz": None if tr._imu_lost else float(1.0 / np.median(dts)),
           "imu_silent_s": tr.imu_silent_s,
           "started_still": tr._align_still}
    if tr.status == "orienting":
        out.update(heading_drift_deg=float(np.degrees(tr.orient.drift_std)),
                   heading_std_deg=float(np.degrees(tr._north_std())),
                   gyro_bias_dps=[float(x) for x in np.degrees(tr._bias + tr.orient.b)])
    if tr._record is not None and tr.gps is not None:
        resolved = _resolved_fixes(tr)
        applied = sum(d.applied for d in resolved)
        out["gps_counts"] = dict(offered=len(tr._record_fix), applied=applied,
                                 rejected=len(resolved) - applied,
                                 pending=len(tr._record_fix) - len(resolved))
    if s is not None:
        out.update(
            gps_age_s=None if s.fix_used_t is None else float(s.t - s.fix_used_t),
            last_fix_surprise=s.nis,                     # 3 is typical; above the gate is refused
            heading_std_deg=float(np.degrees(s.stated_heading_std())),
            horizontal_std_m=float(np.sqrt(max(s.P[0, 0] + s.P[1, 1], 0.0))),
            gyro_bias_dps=[float(x) for x in np.degrees(s.x[3])],
            accel_bias_ms2=[float(x) for x in s.x[4]],
            stored_steps=len(tr.engine.steps))
    return out


def _resolved_fixes(tr):
    """In receipt order. Queues can still drain, expire or survive an IMU restart."""
    from .engine import GPS
    pending = {f.decision for f in tr._early}
    if tr.engine is not None:
        pending.update(o.payload.source.decision for o in tr.engine.pending if o.sensor_id == GPS)
    return [d for d in tr._record_fix if d not in pending]


def _coast_mask(t, fixes):
    """Chapter 13 uses two offered fix intervals of grace, on the IMU sample clock.

    Duplicate and out-of-record stamps cannot establish the receiver's cadence.
    Use a one-second nominal interval if there are too few distinct timestamps.
    """
    if not fixes:
        return np.ones(len(t), bool)
    offered = np.unique([d.t for d in fixes if d.t is not None and t[0] <= d.t <= t[-1]])
    grace = 2.0 * (np.median(np.diff(offered)) if len(offered) > 1 else 1.0)
    applied = np.sort([d.t for d in fixes if d.applied])
    # The first correction starts a new interval. Before it, time runs from
    # the beginning of the session, even if the device uses Unix timestamps.
    last = np.r_[t[0], applied][np.searchsorted(applied, t, side="right")]
    return t - last > grace


def session_record(tr) -> dict:
    from sim import telemetry as TEL
    if tr._record is None:
        raise NvmtError("Make the tracker with record=True to get a session record. It keeps "
                        "every IMU sample in memory, so do not leave it on for days.")
    if len(tr._record) < 10:
        raise NvmtError("Too few samples for a session record.")
    t = np.array([r[0] for r in tr._record])
    s = tr.engine.state if tr.engine is not None else None
    if s is not None and s.fix_used_t is None:
        s = None  # no position update has constrained the inertial biases
    fixes = _resolved_fixes(tr)
    mag = np.array([r[3] for r in tr._record])
    nominal = tr.imu.rate_hz
    rec = TEL.build_session_record(TEL.SessionInputs(
        gyr=np.array([r[1] for r in tr._record]), acc=np.array([r[2] for r in tr._record]),
        mag=mag, configured_fs=nominal,
        n_expected_samples=1 + round((t[-1] - t[0]) * nominal),
        fs=(len(t) - 1) / (t[-1] - t[0]),
        gyro_bias_dps=None if s is None else np.degrees(s.x[3]),
        accel_bias_mg=None if s is None else s.x[4] / 9.80665e-3,
        hard_iron_uT=None if tr.hard_iron is None else tr.hard_iron.offset,
        coast_mask=None if tr.gps is None else _coast_mask(t, fixes),
        posfix_accepted=np.array([d.applied for d in fixes], bool)))
    out = {k: v for k, v in rec.to_dict().items() if v is not None}
    if not np.isfinite(mag).all():
        out.pop("magnorm_gate_rate", None)
        out.pop("xc_magnorm_vs_dip_disagree", None)
    return out


def compare_sessions(old, new, fields=None, min_sessions: int = 30) -> list:
    """Did something change between two groups of session records (a new version, another
    season)? For each field: the medians, their 95 % ranges and a verdict. The statistics are
    the book's `sim.telemetry.fleet_report`.

    old, new   lists of what `Tracker.session_record()` returned
    Returns dicts with field, old, new, old_range, new_range and verdict: "changed" (the ranges do
    not touch), "no change seen", or "too few sessions": below `min_sessions` nothing is said,
    because a number over a few devices is a number about a few people."""
    from types import SimpleNamespace

    from sim.telemetry import fleet_report
    old, new = list(old), list(new)
    if fields is None:
        fields = sorted({k for rec in old + new for k, v in rec.items()
                         if isinstance(v, (int, float)) and not isinstance(v, bool)})
    out = []
    for name in fields:
        a, b = ([*fleet_report([SimpleNamespace(values=r) for r in g], name, min_group=min_sessions), None][0]
                for g in (old, new))
        if a is None or b is None or a.suppressed or b.suppressed:
            out.append(dict(field=name, old=None, new=None, old_range=None, new_range=None,
                            verdict="too few sessions"))
            continue
        apart = a.p50_ci[1] < b.p50_ci[0] or b.p50_ci[1] < a.p50_ci[0]
        out.append(dict(field=name, old=a.p50, new=b.p50, old_range=a.p50_ci, new_range=b.p50_ci,
                        verdict="changed" if apart else "no change seen"))
    return out
