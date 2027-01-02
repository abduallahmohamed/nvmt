"""Find wrong settings before they cost you a day.

It only says OK when a mistake WOULD have shown. When the recording cannot tell, it says NOT
CHECKED and why. What it can never see: `nvmt.reference.LIMITS`.

Each test compares the data with physics, not with another setting: gravity is 9.8 m/s^2;
when the device turns, the gyro and the direction of gravity must agree; GPS positions must
move the way GPS speed says; turning or stopping must happen at the same time in both."""
from __future__ import annotations

import itertools
import re
import warnings
from dataclasses import dataclass, field

import numpy as np

from sim import units as U
from sim.conditioning import detect_rail
from sim.tracker import geodetic_to_ned
from timing.core import EPS

from .config import Config
from .errors import ConfigError, DataError, DataWarning
from .files import _load_stream, _recording
from .guard import MAX_JUMP_S, MOST, SAME_S, on_earth
from .platforms import resolve

ORDER = {"error": 0, "warning": 1, "ok": 2, "not checked": 3}


@dataclass
class Report:
    """Findings as (level, test, text). `ok` is False if there is any error."""
    findings: list = field(default_factory=list)

    def add(self, level, name, text):
        if level == "ok" and re.search(r"\bnan\b", text):      # a test that came to no number
            level, text = "not checked", "this recording gives no usable number for it."
        self.findings.append((level, name, text))

    @property
    def ok(self) -> bool:
        return not any(f[0] == "error" for f in self.findings)

    def names(self, level) -> list:
        """Names of the tests that ended at this level: "error", "warning", "ok", "not checked"."""
        return [n for lv, n, _ in self.findings if lv == level]

    def __str__(self):
        rows = sorted(self.findings, key=lambda f: ORDER[f[0]])
        return "\n".join(f"{lv.upper():<12}{name}: {text}" for lv, name, text in rows)


def _load(rep, kind, src, cfg):
    """Arrays from a path or a dict; columns that were not used become a warning."""
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always", DataWarning)
        d = _load_stream(kind, src, cfg)
    for w in seen:
        rep.add("warning", f"{kind} columns", str(w.message))
    return d


def check(config=None, imu=None, gps=None, mag=None, baro=None, wheel=None, steering=None, sat=None) -> Report:
    """Check CSV files or arrays using the same setup, columns and clocks as run.

    Use GPS without an IMU for position_only, or IMU and sat for tight fusion.
    Row numbers count data rows from one, before sorting by arrival or measurement.
    Motion helps distinguish units and axes. Record stops and turns, and tip a
    hand-held device through all its axes before walking for a minute.
    """
    rep = Report()
    given = dict(imu=imu, gps=gps, mag=mag, baro=baro, wheel=wheel, steering=steering, sat=sat)
    try:
        cfg = config if isinstance(config, Config) else Config.load(config or {})
        if cfg.fusion == "tight":
            cfg.test()
            tracker = None
        else:
            tracker = cfg.tracker(_file=True)
        streams = _recording(cfg, tracker, given, lambda *args: _load(rep, *args))
    except (ConfigError, DataError) as e:
        rep.add("error", "setup" if isinstance(e, ConfigError) else "input", str(e))
        return rep
    _, plat = resolve(cfg.options["platform"])
    f = streams.get("gps")
    if cfg.fusion == "position_only":
        masks = _position_deadlines(rep, streams, tracker)
        masks["gps"] = _gps_rows(rep, f, tracker.gps, None, masks.get("gps", True))
        _gps(rep, None, None, None, f, tracker.gps.delay_s, plat, False, masks["gps"])
        _controls(rep, streams, cfg, None, masks)
        return rep
    d = streams["imu"]
    g, a = cfg.imu.gyro_si(d["gyro"]), cfg.imu.accel_si(d["accel"])
    good = (np.isfinite(d["t"]) & (np.abs(g).max(1) <= MOST["gyro"]) & (np.abs(a).max(1) <= MOST["accel"]))
    _rows(rep, "warning", "imu values", ~good, "invalid time or sensor reading, skipped")
    t = _times(rep, np.where(good, d["t"], np.nan), cfg.imu.rate_hz, strict="sat" in streams)
    t, keep = np.unique(t[good], return_index=True)
    rows = np.flatnonzero(good)[keep]
    g, a = g[rows], a[rows]
    if "sat" in streams:
        _satellites(rep, streams["sat"], t, d, rows, cfg)
    else:
        masks = _loose_deadlines(rep, streams, tracker, t)
        if f is not None:
            masks["gps"] = _gps_rows(rep, f, tracker.gps, t, masks.get("gps", True))
        _controls(rep, streams, cfg, t, masks)
    if len(t) < 50:
        level = "not checked" if len(t) and "sat" in streams else "error"
        rep.add(level, "imu values", "Fewer than 50 usable samples.")
        return rep
    # Motion checks interpolate onto a regular grid. Never span a foreign epoch.
    if (np.diff(t) > MAX_JUMP_S).any():
        row = rows[np.flatnonzero(np.diff(t) > MAX_JUMP_S)[0] + 1] + 1
        rep.add("error", "imu clock", f"gap over an hour at data row {row}. Check the clock or split the recording.")
        return rep
    scale_ok = _gravity_size(rep, a, cfg.imu)
    _clipping(rep, g, a, cfg.imu)
    if scale_ok:
        _turning(rep, t, g, a, cfg.imu)
        _gravity_direction(rep, t, a)
        if plat["no_sideslip"] and t[-1] - t[0] >= 5:
            # Gravity cannot test yaw, but it can expose a near-vertical
            # Forward axis even when the GPS stream has no course field.
            up = np.median(a, axis=0)
            norm = np.linalg.norm(up)
            if .8 * U.G0 < norm < 1.2 * U.G0 and abs(up[0]) > np.sin(np.pi / 3) * norm:
                rep.add("warning", "vehicle forward axis",
                        "Forward points more than 60 degrees above or below level. A dashboard phone's "
                        "top edge may point up instead of along the road. Set imu.axes to the measured "
                        "device-to-vehicle rotation before relying on GPS outages.")
    else:
        rep.add("not checked", "gyro unit and axes", "correct the accelerometer first.")
    if f is not None:
        _gps(rep, t, g, a, f, tracker.gps.delay_s, plat, scale_ok, masks["gps"])
    elif "sat" not in streams:
        rep.add("not checked", "mount", "a mount turned about the vertical shows only against GPS.")
    if mag is not None:
        _mag(rep, streams["mag"], t, cfg, masks.get("mag", True))
    if baro is not None:
        _baro(rep, streams["baro"], t, cfg, masks.get("baro", True))
    return rep


def _rows(rep, level, name, mask, why):
    idx = np.flatnonzero(mask)
    if idx.size:
        rep.add(level, name, f"{why} ({idx.size} affected, first at data row {idx[0] + 1}).")


def _position_deadlines(rep, streams, tracker):
    """Position-only replay advances to each receipt, starting at the first GPS receipt."""
    delay = tracker.gps.delay_s
    if not delay and all(d.get("arrival") is None for d in streams.values()):
        return {}

    def receipts(d):
        return d["t"] if d.get("arrival") is None else d["arrival"]

    first = receipts(streams["gps"])
    start = np.min(first[np.isfinite(first)], initial=np.inf)
    masks = {}
    for name, d in streams.items():
        now = receipts(d)
        measured = d["t"] - (delay if name == "gps" else 0.)
        # Tracker._when uses a 50 ms tolerance without an IMU clock.
        late = measured < now - .05
        if tracker.late_data == "ignore_delay":
            measured = np.where(late, now, measured)
        lag = tracker.wheel.lag_s if name == "wheel" else 0.
        margin = 0. if name == "gps" else SAME_S
        stale = measured - lag < now - tracker.tuning.history_s - margin
        if tracker.late_data == "drop":
            stale |= late
        stale &= np.isfinite(measured) & (now >= start)
        _rows(rep, "warning", name + " deadline", stale,
              "too late for replay, check arrival times, delays and the late-data policy")
        masks[name] = ~stale
    return masks


def _loose_deadlines(rep, streams, tracker, t):
    """Check receipt deadlines against the IMU clock, without predicting filter gates."""
    masks = {}
    if not len(t):
        return masks
    for name in ("gps", "wheel", "mag", "baro"):
        d = streams.get(name)
        if d is None:
            continue
        delay = tracker.gps.delay_s if name == "gps" else 0.
        lag = tracker.wheel.lag_s if name == "wheel" else 0.
        if d.get("arrival") is None and not delay and lag <= tracker.tuning.history_s:
            continue
        receipt = d["t"] if d.get("arrival") is None else d["arrival"]
        # feed() delivers other sensors before an IMU sample with the same stamp.
        count = np.searchsorted(t, receipt, side="left")
        now = t[np.maximum(0, count - 1)]
        measured = d["t"] - delay
        late = (count > 0) & (measured < now - .05)
        orient = name == "mag" and tracker.orient is not None
        if not orient and tracker.late_data != "rewind" and late.any():
            # Tracker._when allows at least two recent IMU periods of jitter.
            j, inverse = np.unique(count[late] - 1, return_inverse=True)
            dt = np.diff(t)
            n = tracker._dts.maxlen
            steps = np.array([np.median(dt[max(0, i-n):i]) if i else 0. for i in j])
            late[late] = measured[late] < now[late] - np.maximum(.05, 2 * steps[inverse])
            if tracker.late_data == "ignore_delay":
                measured = np.where(late, now, measured)
        # The wheel checks raw IMU time. Other tracking updates can rewind from
        # the most recent processed IMU sample, which cleaning may hold back.
        clock = now
        if name != "wheel" and tracker.conditioner is not None:
            c = tracker.conditioning
            emitted = (count - c.delay_samples) // c.block * c.block
            clock = np.where(emitted > 0, t[np.maximum(0, emitted - 1)], now)
        if orient:
            # Tracker.add_mag uses a separate freshness limit without GPS.
            stale = measured < clock - .2
        else:
            stale = measured - lag < clock - tracker.tuning.history_s - EPS
            if tracker.late_data == "drop":
                stale |= late
        stale &= np.isfinite(measured) & (count > 0)
        _rows(rep, "warning", name + " deadline", stale,
              "over 0.2 s late for attitude tracking, check arrival times" if orient else
              "too late for replay, check arrival times, delays and the late-data policy")
        masks[name] = ~stale
    return masks


def _timestamps(rep, name, data, stamp, good, reference):
    """Check source order and return the usable rows after removing duplicate receipts."""
    valid = np.flatnonzero(np.isfinite(stamp))
    back = valid[1:][np.diff(stamp[valid]) < 0]
    arrival = data.get("arrival") if name != "sat" else None
    if back.size and name == "sat":
        rep.add("warning", "sat time order", f"unordered satellite rows at data row {back[0] + 1}. "
                "Replay groups observations by measurement time. Split the file if the clock reset.")
    elif back.size:
        reset = (arrival is None) & (stamp[back] <= stamp[valid[0]])
        for level, rows in (("error", back[reset]), ("warning", back[~reset])):
            if rows.size:
                rep.add(level, name + " time order", f"time goes backwards at data row {rows[0] + 1}. "
                        "Check for late data or split the recording at a clock reset.")
    if arrival is not None:
        _rows(rep, "error", name + " arrival", arrival > stamp + MAX_JUMP_S,
              "arrival more than an hour late, check files." + name + ".arrival_clock")
        _rows(rep, "error", name + " arrival", arrival < stamp - 1e-6,
              "arrival precedes measurement, check files." + name + ".arrival_clock")
    if name != "sat":
        # Receipt order determines which copy is used. Keep source indices for reporting.
        i = np.flatnonzero(good)
        if arrival is not None:
            i = i[np.argsort(arrival[i], kind="stable")]
        order = i[np.argsort(stamp[i], kind="stable")]
        dup = np.zeros(len(stamp), bool)
        dup[order[1:][np.diff(stamp[order]) <= SAME_S]] = True
        _rows(rep, "warning", name + " duplicate", dup, "repeated measurement time")
        good = good & ~dup
    if reference is None or not len(reference) or not valid.size:
        return good
    lo, hi = reference[0], reference[-1]
    x = stamp[valid]
    # A common start at zero can hide a second stream running in milliseconds.
    if hi > lo and np.ptp(x) > 500 * (hi - lo):
        _rows(rep, "error", name + " time unit", (stamp < lo) | (stamp > hi),
              f"time span exceeds the reference by over 500 times, check files.{name}.time_unit (s, ms, us, ns)")
    return good


def _controls(rep, streams, cfg, imu_time, masks):
    if cfg.motion_model != "bicycle" and "wheel" not in streams:
        return
    f = streams.get("gps")
    tg = np.array([]) if f is None else np.where(masks["gps"], f["t"] - cfg.parts["gps"].delay_s, np.nan)
    ref = np.sort(tg[np.isfinite(tg)]) if imu_time is None else imu_time
    for kind in ("wheel", "steering"):
        if kind not in streams:
            if cfg.motion_model == "bicycle":
                rep.add("warning", kind, f"no {kind} samples supplied, the bicycle model assumes zero.")
            continue
        d, sensor = streams[kind], cfg.parts[kind]
        if kind == "wheel":
            factor = 1 / 3.6 if sensor.unit == "km/h" else 1.0
            x = d["wheel"] * factor * sensor.scale
            valid = np.abs(d["wheel"]) <= MOST["speed"] / (factor if imu_time is None else 1)
            stamp = d["t"] - sensor.lag_s
        else:
            x = d["angle"] * sensor.to_rad / sensor.ratio
            valid = np.abs(d["angle"]) <= MOST["angle"] / abs(sensor.to_rad)
            stamp = d["t"]
            _rows(rep, "error", "steering unit", valid & (np.abs(x) >= np.pi / 2),
                  "road wheel angle reaches 90 degrees, check steering.unit (deg or rad) and ratio")
        valid &= np.isfinite(stamp) & np.isfinite(x)
        _rows(rep, "warning", kind + " values", ~valid, "invalid time or reading")
        valid &= masks.get(kind, True)
        valid = _timestamps(rep, kind, d, d["t"], valid, ref)
        if not valid.any():
            rep.add("error", kind + " values", "no usable samples.")
            continue
        if len(ref) and (stamp[valid].min() > ref[-1] or stamp[valid].max() < ref[0]):
            rep.add("error", kind + " clock", "no overlap with the recording, check the clock and time unit.")
            continue
        if kind + " unit" not in rep.names("error"):
            _control_unit(rep, kind, sensor, stamp, x, valid, f, tg)


def _control_unit(rep, kind, sensor, stamp, x, valid, f, tg):
    """Compare with moving GPS fixes. Only call a unit wrong if the other unit fits."""
    name = kind + " unit"
    speed = course = None
    if f is not None and f.get("vel_ned") is not None:
        north, east = f["vel_ned"][:, :2].T
        speed, course = np.hypot(north, east), np.arctan2(east, north)
    elif f is not None:
        speed = f.get("speed")
        if f.get("course") is not None:
            course = np.where(f["course"] >= 0, np.radians(f["course"]), np.nan)
    if speed is not None and (kind == "wheel" or course is not None):
        i = np.flatnonzero(np.isfinite(tg) & np.isfinite(speed) & (speed > 1)
                           & on_earth(f["lat"], f["lon"]))
        i = i[np.unique(tg[i], return_index=True)[1]]
        times, expected = tg[i], speed[i]
        if kind == "steering":
            # Invert the bicycle's yaw rate to get road angle from course and speed.
            delta = np.angle(np.exp(1j * np.diff(course[i])))
            dt = np.diff(times)
            times = times[:-1] + dt / 2
            expected = np.arctan2(delta * sensor.wheelbase_m, dt * (expected[1:] + expected[:-1]) / 2)
            expected[(dt > 2) | (np.abs(delta) < np.radians(2))] = np.nan
        keep = np.flatnonzero(valid)
        keep = keep[np.argsort(stamp[keep], kind="stable")]
        sample = np.interp(times, stamp[keep], x[keep], left=np.nan, right=np.nan)
        good = np.isfinite(sample) & np.isfinite(expected)
        if good.sum() >= 3:
            ratio = np.abs(sample[good] / expected[good])
            factor, other = {"m/s": (3.6, "km/h"), "km/h": (1/3.6, "m/s"),
                             "rad": (180/np.pi, "deg"), "deg": (np.pi/180, "rad")}[sensor.unit]
            match = np.abs(ratio / factor - 1) < 0.25
            if match.mean() >= 0.8:
                t = times[good][match][0]
                row = keep[np.argmin(np.abs(stamp[keep] - t))] + 1
                rep.add("error", name, f"GPS suggests {kind}.unit: {other} near data row {row}. "
                        "Also check the scale or steering ratio.")
                return
            if (np.abs(ratio - 1) < 0.25).mean() >= 0.8:
                rep.add("ok", name, f"magnitude agrees with GPS in {sensor.unit}.")
                return
    rep.add("not checked", name, "too little consistent GPS motion to distinguish units.")


def _satellites(rep, data, t, imu, rows, cfg):
    from .tight import _sat_rows, run_tight
    try:
        r, whole, once, order = _sat_rows(data)
    except DataError as e:
        rep.add("error", "sat values", str(e))
        return
    stamp = r["t"]
    _timestamps(rep, "sat", data, stamp, whole, t)
    _rows(rep, "warning", "sat values", ~whole, "nonfinite field or nonpositive standard deviation")
    _rows(rep, "warning", "sat duplicate", whole & ~once, "duplicate satellite ID at the same time")
    # ECEF coordinates in kilometres and ranges in seconds are common receiver exports.
    radius = np.linalg.norm(r["sat_pos"], axis=1)
    suspect = ((radius < 6e6) | (radius > 1e8) | (r["pseudorange"] < 1e5)
               | (r["pseudorange"] > 1e9) | (np.abs(r["range_rate"]) > 1e5)
               | (np.linalg.norm(r["sat_vel"], axis=1) > 1e5))
    _rows(rep, "error", "sat units", once & suspect,
          "implausible GNSS scale, use Earth-fixed positions and ranges in m, velocities and rates in m/s")
    if not len(t):
        return
    inside = once & (stamp >= t[0]) & (stamp <= t[-1])
    times, counts = np.unique(stamp[inside], return_counts=True)
    if not len(times):
        rep.add("error", "sat clock", "no usable satellite readings inside the IMU recording.")
        return
    if not (counts >= 5).any():
        rep.add("error", "sat geometry", "no instant inside the IMU recording has five distinct satellites.")
        return
    start = times[counts >= 5][0]
    if cfg.smoother != "none":
        from .smooth import BATCH_LIMIT
        later = int(np.sum(times > start))
        if not later:
            rep.add("error", "sat smoother", "no usable satellite epoch after initialization. "
                    "Supply another epoch or use smoother: none.")
        elif cfg.smoother == "batch" and later > BATCH_LIMIT:
            rep.add("error", "sat smoother", f"batch accepts at most {BATCH_LIMIT} epochs after "
                    f"initialization, found {later}. Use fixed_lag.")
    first = order[stamp[order] == start]
    if suspect[first].any():
        return
    # Use replay's own position and velocity solves at the first eligible epoch.
    i = np.searchsorted(t, start)
    keep = slice(max(0, i - 1), np.searchsorted(t, t[i] + 0.5))
    initial = dict(t=t[keep], gyro=imu["gyro"][rows[keep]], accel=imu["accel"][rows[keep]])
    try:
        run_tight(cfg.imu, initial, {k: v[first] for k, v in r.items()}, platform=cfg.options["platform"],
                  tuning=cfg.tight_tuning())
    except (ValueError, np.linalg.LinAlgError) as e:
        rep.add("error", "sat geometry", f"at data row {first.min() + 1}: {e}")
        return
    rep.add("ok", "sat geometry", f"initial fix at {start:g} s with {len(first)} distinct satellites.")


def _aux_rows(rep, name, d, t, eligible, valid):
    """Exclude invalid or expired samples before selecting duplicates or testing units."""
    stamp = d["t"]
    valid &= np.isfinite(stamp)
    _rows(rep, "warning", name + " values", ~valid, "invalid time or out-of-range reading")
    usable = _timestamps(rep, name, d, stamp, valid & eligible, t)
    if not usable.any():
        rep.add("error", name + " values", "no usable readings.")
    elif not np.any(usable & (stamp >= t[0]) & (stamp <= t[-1])):
        rep.add("error", f"{name} clock", "no reading falls inside the IMU recording. Put both on one clock.")
    return usable


def _mag(rep, d, t, cfg, eligible):
    m = cfg.parts["mag"]
    size = np.linalg.norm(m.field_frd(d["xyz"], cfg.imu), axis=1)
    ok = _aux_rows(rep, "mag", d, t, eligible, (size >= 1e-6) & (size <= MOST["field"]))
    size = size[ok]
    if not len(size):
        return
    mid, spread = float(np.median(size)), float(np.subtract(*np.percentile(size, [95, 5])))
    if m.unit == "relative":
        rep.add("not checked", "mag unit", "unit relative: the size of the field says nothing.")
    elif not 20 < mid < 70:
        near = [u for u, k in (("uT", 1.0), ("nT", 1e-3), ("gauss", 100.0), ("mG", 0.1))
                if 25 < mid / {"uT": 1.0, "nT": 1e-3, "gauss": 100.0, "mG": 0.1}[m.unit] * k < 65 and u != m.unit]
        rep.add("error" if near else "warning", "mag unit", f"the typical field is {mid:.3g} micro-tesla; the "
                "Earth's is 25 to 65. " + (f"Set mag.unit: {near[0]}." if near else
                                           "A large offset (hard iron) does this too: nvmt calibrate mag."))
    elif spread > 0.3 * mid:
        rep.add("warning", "mag calibration", f"the size of the field changes by {spread:.0f} micro-tesla while "
                "moving. Calibrate it (nvmt calibrate mag) or set stages.mag_calibration: online.")
    else:
        rep.add("ok", "mag size", f"{mid:.0f} micro-tesla, changing by {spread:.0f}")
    rep.add("not checked", "mag axes", "axes swapped between compass and IMU are not looked for.")


def _baro(rep, d, t, cfg, eligible):
    b = cfg.parts["baro"]
    x = d["value"]
    if b.unit == "m":
        if _aux_rows(rep, "baro", d, t, eligible, np.abs(x) <= MOST["height"]).any():
            rep.add("not checked", "baro unit", "unit m: a plausible height cannot establish the unit.")
        return
    pa = x * (100.0 if b.unit == "hPa" else 1.0)
    ok = _aux_rows(rep, "baro", d, t, eligible, (30000 < pa) & (pa < 110000))
    if ok.any():
        rep.add("ok", "baro unit", f"{np.median(pa[ok]) / 100:.0f} hPa")
        return
    # A wrong unit can invalidate every reading. Retain that diagnosis when
    # there are on-time, finite samples to support it.
    candidates = x[eligible & np.isfinite(d["t"]) & np.isfinite(x)]
    if not len(candidates):
        return
    mid = float(np.median(candidates))
    other = "Pa" if b.unit == "hPa" else "hPa"
    if 30000 < mid * (1.0 if b.unit == "hPa" else 100.0) < 110000:
        rep.add("error", "baro unit", f"the typical reading is {mid:.5g}: that is {other}. Set baro.unit: {other}.")
    else:
        rep.add("error", "baro unit", f"the typical reading is {mid:.5g}, which is no air pressure in hPa or Pa.")


def _times(rep, t, rate, strict=False):
    rows = np.flatnonzero(np.isfinite(t))
    dt = np.diff(t[rows])
    back, same = int((dt < 0).sum()), int((dt == 0).sum())
    if back:
        i = int(np.flatnonzero(dt < 0)[0])
        rep.add("error", "imu time order", f"time goes backwards {back} times, first at data row "
                f"{rows[i + 1] + 1}. Sort the file by time, or split it where the device restarted.")
    if same:
        row = rows[np.flatnonzero(dt == 0)[0] + 1] + 1
        rep.add("error" if strict else "warning", "imu repeated times",
                f"{same} repeated times, first at data row {row}. Check timestamp precision.")
    step = float(np.median(dt[dt > 0])) if (dt > 0).any() else 0.0
    if step <= 0:
        rep.add("error", "imu rate", "The time column does not increase.")
        return t
    for unit, k in (("ms", 1e3), ("us", 1e6), ("ns", 1e9)):
        if 0.2 < step * rate / k < 5.0:
            rep.add("error", "imu time unit", f"samples are {step:g} apart, which fits {rate:g} Hz "
                    f"only if the times are in {unit}. Set files.imu.time_unit: {unit}.")
            return t / k
    hz = 1.0 / step
    if not 0.8 < hz / rate < 1.25:
        rep.add("warning", "imu rate", f"the data runs at {hz:.1f} Hz, the config says {rate:g}. "
                "The tracker uses the real times, so this only matters if it surprises you.")
    else:
        rep.add("ok", "imu rate", f"{hz:.1f} Hz")
    if hz < 20:
        rep.add("warning", "imu too slow", f"{hz:.1f} Hz misses much of the movement of a person "
                "or a light robot. 50 Hz or more is better.")
    gaps = dt[dt > max(5 * step, 0.1)]
    if len(gaps):
        rep.add("warning", "imu gaps", f"{len(gaps)} gaps, the longest {gaps.max():.2f} s.")
    return t


def _gravity_size(rep, a, imu):
    size = float(np.median(np.linalg.norm(a, axis=1)))
    name = "accel unit"
    if 8.8 < size < 10.8:
        rep.add("ok", name, f"feels {size:.2f} m/s^2, gravity is 9.81")
        return True
    raw = size / {"m/s^2": 1.0, "g": U.G0, "mg": U.G0 * 1e-3}[imu.accel_unit]
    for unit, one_g in (("m/s^2", U.G0), ("g", 1.0), ("mg", 1000.0)):
        if unit != imu.accel_unit and 0.85 < raw / one_g < 1.15:
            rep.add("error", name, f"the typical reading is {raw:.3g}, which is gravity in {unit}, "
                    f"not {imu.accel_unit}. Set imu.accel_unit: {unit}.")
            return False
    if size < 3.0:
        rep.add("error", name, f"the typical reading is only {size:.2f} m/s^2: gravity seems to have "
                "been removed. Use the raw accelerometer, or add the gravity signal back.")
    else:
        rep.add("error", name, f"the typical reading is {size:.2f} m/s^2, gravity should give 9.81. "
                "Check accel_unit and the sensor's range setting.")
    return False


def _clipping(rep, g, a, imu):
    for name, x, full, unit, k in (("gyro clipping", g, imu.gyro_range_rads, "deg/s", np.degrees(1)),
                                   ("accel clipping", a, imu.accel_range_ms2, "g", 1 / U.G0)):
        if full is None:
            rep.add("not checked", name, "no range given in the config")
            continue
        top = np.abs(x).max()
        # only rows near the limit can clip: skip the slow search when there are none
        n = int(detect_rail(x, full).any(1).sum()) if top >= 0.995 * full else 0
        if top > 1.02 * full:
            rep.add("warning", name, f"a reading of {top * k:.0f} {unit} is above the range of "
                    f"{full * k:.0f} {unit}: the range or the unit in the config is wrong.")
        elif n:
            rep.add("warning", name, f"{n} samples sit at the limit of {full * k:.0f} {unit}. The "
                    "track will be less certain there; set a larger range on the sensor.")
        else:
            rep.add("ok", name, f"largest reading {top * k:.0f} of {full * k:.0f} {unit}")


def _rotations(w):
    """Rotation matrices for (n, 3) small turns."""
    th = np.linalg.norm(w, axis=1)
    x, y, z = (w / np.maximum(th, 1e-12)[:, None]).T
    o = np.zeros_like(x)
    K = np.array([[o, -z, y], [z, o, -x], [-y, x, o]]).transpose(2, 0, 1)
    return np.eye(3) + np.sin(th)[:, None, None] * K + (1 - np.cos(th))[:, None, None] * K @ K


def _disagreement(g, a, fs):
    """(n windows, m samples, 3) -> typical angle (deg) between "up" in the first and the
    last second of each window, after the gyro has undone the turn between them."""
    n, m, _ = g.shape
    k = m // 3
    R = np.tile(np.eye(3), (n, 1, 1))
    first = last = 0.0
    for j in range(m):
        R = R @ _rotations(g[:, j] / fs)
        up = np.einsum("nij,nj->ni", R, a[:, j])
        if j < k:
            first = first + up
        elif j >= m - k:
            last = last + up
    n1, n2 = np.linalg.norm(first, axis=1), np.linalg.norm(last, axis=1)
    felt = (n1 > 0.3 * U.G0 * k) & (n2 > 0.3 * U.G0 * k)      # windows in which gravity was there
    if not felt.any():
        return float("nan")
    c = (first * last).sum(1)[felt] / n1[felt] / n2[felt]
    return float(np.median(np.degrees(np.arccos(np.clip(c, -1, 1)))))


def _turning(rep, t, g, a, imu):
    """Gravity does not turn. So the accelerometer's "up", with the turn the gyro saw taken
    out, must point the same way a few seconds later. Tried as given and with every mistake
    in unit, axis order and sign; the windows with the most turning decide."""
    win, fs = 3.0, min(50.0, 1.0 / float(np.median(np.diff(t))))
    starts = np.arange(t[0], t[-1] - win, win / 2)
    m = int(win * fs)
    if len(starts) < 5 or m < 30:
        rep.add("not checked", "gyro unit", "the recording is too short or too slow.")
        return
    at = starts[:, None] + np.arange(m) / fs
    G = np.stack([np.interp(at, t, g[:, j]) for j in range(3)], 2)
    A = np.stack([np.interp(at, t, a[:, j]) for j in range(3)], 2)
    top = np.argsort(-np.linalg.norm(np.cumsum(G, 1), axis=2).max(1))[:60]
    G, A = G[top], A[top]
    dps = float(U.dps_to_radps(1.0))
    as_is = _disagreement(G, A, fs)
    if not np.isfinite(as_is):
        rep.add("not checked", "gyro unit and axes", "the accelerometer feels no gravity while the device turns.")
        return
    tried = sorted((_disagreement(G[:, :, list(p)] * s, A, fs), p, s)
                   for p in itertools.permutations(range(3)) for s in itertools.product((1, -1), repeat=3))
    best = tried[0]
    if as_is > 8.0 and _disagreement(G * dps, A, fs) < 0.6 * best[0]:
        rep.add("error", "gyro unit", "the gyro turns about 57 times more than gravity shows: the "
                "data is in deg/s. Set imu.gyro_unit: deg/s.")
        return
    fast = np.degrees(np.percentile(np.linalg.norm(g, axis=1), 99))
    moving = np.percentile(np.abs(np.linalg.norm(a, axis=1) - np.median(np.linalg.norm(a, axis=1))), 90)
    if imu.gyro_unit == "deg/s" and ((fast < 5.0 and moving > 0.5)
                                     or _disagreement(G / dps, A, fs) < 0.8 * as_is):
        rep.add("error", "gyro unit", f"the gyro hardly turns ({fast:.1f} deg/s at most) while the "
                "accelerometer shows movement: the data is probably in rad/s. Set "
                "imu.gyro_unit: rad/s.")
        return
    # Could this recording have shown a mistake? Only if every wrong setting does clearly worse.
    wrong = [x[0] for x in tried if (x[1], x[2]) != ((0, 1, 2), (1, 1, 1))]
    wrong += [_disagreement(G * k, A, fs) for k in (0.0, dps, 1 / dps)]
    if as_is < 1.3 * best[0] + 0.1 and min(wrong) < max(1.3 * as_is, as_is + 0.5):
        rep.add("not checked", "gyro unit and axes", "gravity cannot tell here: the device hardly tips, so a "
                "wrong unit, order or sign would fit as well. Tip it through all directions for ten seconds "
                "before you mount it, and check again.")
        return
    ratio, gap = as_is / max(best[0], 1e-6), as_is - best[0]
    if ratio > 1.3 and gap > 0.5 and best[0] < 8.0:
        how = ", ".join(("-" if s < 0 else "") + "FRD"[p] for p, s in zip(best[1], best[2]))
        rep.add("error" if ratio > 1.6 else "warning", "gyro axes",
                f"the gyro and the accelerometer disagree about which way the device turns ({as_is:.1f} "
                f"deg off, {best[0]:.1f} deg if the gyro's Forward, Right, Down were ({how})). One of the "
                "two sensors has axes swapped or a sign flipped. If all three signs are negative, the "
                "axes of both are a mirror image. Correct `axes` or the driver.")
    else:
        rep.add("ok", "gyro unit and axes", f"turns agree with gravity within {as_is:.1f} deg")


def _gravity_direction(rep, t, a):
    # the tracker levels itself on the first second, or, if that is no good, on the third
    for late in (0.0, 2.0):
        part = a[(t >= t[0] + late) & (t <= t[0] + late + 1.0)]
        f = part.mean(0) if len(part) else np.zeros(3)
        size = float(np.linalg.norm(f))
        if 0.3 * U.G0 < size < 3.0 * U.G0:
            break
        if late:
            rep.add("error", "gravity direction", f"the accelerometer averages {size:.2f} m/s^2 at the start instead "
                    "of 9.8, and the tracker needs gravity there to find down. Cut that part off.")
            return
        rep.add("warning", "gravity at the start", f"in the first second the accelerometer averages {size:.2f} m/s^2 "
                "instead of 9.8. The tracker starts late. Cut that part off.")
    f = f / size
    tilt = np.degrees(np.arccos(np.clip(-f[2], -1, 1)))
    if tilt > 120:
        rep.add("warning", "gravity direction", f"at the start the device appears upside down "
                f"({tilt:.0f} deg from level). If it was not, the axes setting is wrong, or the "
                "accelerometer reads -1 g on the axis that points up (then set accel_sign: -1).")
    else:
        rep.add("ok", "gravity direction", f"at the start the device is {tilt:.0f} deg from level")


def _gps_rows(rep, f, gps, t, eligible):
    """Use the same first valid receipt in GPS diagnostics and control comparisons."""
    accuracy = f.get("h_acc")
    if accuracy is None:
        accuracy = np.full(len(f["t"]), gps.position_std_m)
    accuracy = np.where(np.isfinite(accuracy) & (accuracy > 0), accuracy, gps.position_std_m)
    poor = accuracy > gps.max_horizontal_accuracy_m
    _rows(rep, "warning", "gps accuracy", poor, "horizontal error exceeds gps.max_horizontal_accuracy_m")
    tg, lat, lon = f["t"] - gps.delay_s, f["lat"], f["lon"]
    ok = np.isfinite(tg) & np.isfinite(lat) & np.isfinite(lon)
    _rows(rep, "warning", "gps values", ~ok, "invalid time, latitude or longitude")
    off = ok & ~on_earth(lat, lon)
    _rows(rep, "error", "gps lat lon", off, "latitude beyond 90 or longitude beyond 360 degrees")
    return _timestamps(rep, "gps", f, tg, ok & eligible & ~poor & ~off, t)


def _gps(rep, t, g, a, f, delay, plat, scale_ok, ok):
    tg, lat, lon = f["t"] - delay, f["lat"], f["lon"]
    if "gps lat lon" in rep.names("error"):
        return
    if not ok.any() or (t is not None and ok.sum() < 2):
        rep.add("error", "gps values", "Too few usable fixes.")
        return
    if t is None:
        rep.add("not checked", "gps clock", "no IMU reference for a clock offset.")
        rep.add("ok", "gps values", f"{ok.sum()} finite fixes within latitude and longitude bounds.")
    if (np.abs(lat[ok]) + np.abs(lon[ok]) < 1e-6).any():
        rep.add("warning", "gps values", "some fixes are at lat 0, lon 0: the receiver had no fix. "
                "Remove those rows.")
    if t is not None:
        inside = (tg[ok] >= t[0]) & (tg[ok] <= t[-1])
        if not inside.any():
            rep.add("error", "gps clock", f"no fix falls inside the IMU recording. IMU runs from {t[0]:.1f}"
                    f" to {t[-1]:.1f} s, GPS from {tg[ok][0]:.1f} to {tg[ok][-1]:.1f} s. Put both on one "
                    "clock (is one counted from 1970 and the other from the start?).")
            return
        if inside.mean() < 0.5:
            rep.add("warning", "gps clock", f"only {100 * inside.mean():.0f}% of the fixes fall inside the "
                    "IMU recording.")
    vel = f.get("vel_ned")
    if vel is None and f.get("speed") is not None and f.get("course") is not None:
        sp, c = np.asarray(f["speed"], float), np.radians(np.asarray(f["course"], float))
        bad = (sp < 0) | (c < 0)
        vel = np.stack([sp * np.cos(c), sp * np.sin(c)], 1)
        vel[bad] = np.nan
    if vel is None:
        rep.add("not checked", "gps lat lon", "fixes carry no speed and course, so swapped lat and lon "
                "can only be seen when they leave the valid range.")
        if t is None:
            return
        rep.add("not checked", "gps clock", "fixes carry no speed and course, so a small clock shift "
                "cannot be seen. The time ranges do overlap.")
        rep.add("not checked", "mount", "fixes carry no speed and course to compare the IMU with.")
        return
    vel = np.asarray(vel, float)[:, :2]
    i = np.flatnonzero(ok)
    i = i[np.unique(tg[i], return_index=True)[1]]
    tg, lat, lon, vel = tg[i], lat[i], lon[i], vel[i]
    if t is None and len(tg) >= 4:
        # Without an IMU a common time scale can still be checked against GPS velocity.
        p = geodetic_to_ned(lat, lon, np.zeros_like(lat), lat[0], lon[0], 0.0)
        dist = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1)
        step = np.linalg.norm((vel[1:] + vel[:-1]) / 2, axis=1) * np.diff(tg)
        moving = np.isfinite(step) & (dist > 5) & (step > 0)
        if moving.sum() >= 3:
            ratio = step[moving] / dist[moving]
            for unit, factor in (("ms", 1e3), ("us", 1e6), ("ns", 1e9)):
                fits = np.abs(ratio / factor - 1) < 0.3
                if fits.mean() >= 0.8:
                    row = i[1:][moving][fits][0] + 1
                    rep.add("error", "gps time unit", f"motion near data row {row} fits times in {unit}. "
                            f"Check files.gps.time_unit and GPS speed in m/s.")
                    return
    _lat_lon(rep, tg, lat, lon, vel)
    if t is None:
        return
    if not scale_ok:
        rep.add("not checked", "gps clock", "correct the accelerometer first.")
        rep.add("not checked", "mount", "correct the accelerometer first.")
        return
    fine = np.isfinite(vel).all(1)
    if (fine & (tg >= t[0]) & (tg <= t[-1])).sum() < 2:
        for name in ("gps clock", "mount"):
            rep.add("not checked", name, "too few overlapping velocity readings.")
        return
    _clock(rep, t, g, a, tg[fine], vel[fine], plat)
    _mount(rep, t, g, a, tg[fine], vel[fine], plat)


def _lat_lon(rep, tg, lat, lon, vel):
    """Compare the way the positions move with the reported velocity, over stretches long enough
    for the movement to stand out from the error of a fix."""
    fine = np.isfinite(vel).all(1)
    tg, lat, lon, vel = tg[fine], lat[fine], lon[fine], vel[fine]
    travel = np.vstack([np.zeros(2), np.cumsum((vel[1:] + vel[:-1]) / 2 * np.diff(tg)[:, None], 0)]) \
        if len(tg) > 1 else np.zeros((0, 2))
    verdict = None
    for span in (1.0, 2.0, 5.0, 10.0, 20.0, 40.0):        # until the movement stands out
        j = np.searchsorted(tg, tg + span - 1e-6)
        i = np.flatnonzero(j < len(tg))
        i = i[tg[j[i]] - tg[i] < span + 5.0]
        want = travel[j[i]] - travel[i]
        use = np.linalg.norm(want, axis=1) > 3.0
        if use.sum() < 10:
            continue
        i, want = i[use], want[use]

        def miss(la, lo):
            p = geodetic_to_ned(la, lo, 0 * la, la[0], lo[0], 0.0)[:, :2]
            return float(np.median(np.linalg.norm(p[j[i]] - p[i] - want, axis=1)))

        size = float(np.median(np.linalg.norm(want, axis=1)))
        as_is = miss(lat, lon)
        swapped = miss(lon, lat) if np.abs(lon).max() <= 90 else np.inf
        if as_is <= 0.5 * size:
            rep.add("ok", "gps lat lon", "positions move the way speed and course say")
            return
        verdict = verdict or swapped < 0.5 * as_is
    if verdict is None:
        rep.add("not checked", "gps lat lon", "too little movement to compare position with speed.")
    elif verdict:
        rep.add("error", "gps lat lon", "positions move at right angles to the reported course, and fit "
                "when lat and lon are exchanged: the two columns are swapped.")
    else:
        rep.add("warning", "gps lat lon", "positions do not move the way the reported speed and course "
                "say. Check the units of speed (m/s) and course (deg clockwise from North).")


def _turn_rates(t, g, a, tg, vel, least):
    """(grid, gyro turn rate about the vertical, GPS course rate), rad/s, on a 0.1 s grid and
    smoothed alike over 2 s; the course is NaN where the speed is below `least`."""
    step = float(np.median(np.diff(t)))
    down = -_smooth(a, 2.0 / step)
    down /= np.linalg.norm(down, axis=1)[:, None]
    grid = np.arange(max(t[0], tg[0]), min(t[-1], tg[-1]), 0.1)
    mine = np.interp(grid, t, _smooth((g * down).sum(1)[:, None], 2.0 / step)[:, 0])
    ok = np.hypot(vel[:, 0], vel[:, 1]) > least
    if ok.sum() < 5:
        return grid, mine, np.full(len(grid), np.nan)
    course = np.interp(grid, tg[ok], np.unwrap(np.arctan2(vel[ok, 1], vel[ok, 0])))
    # 2 s differences: the same smoothing as the gyro's running mean
    rate = np.full(len(grid), np.nan)
    rate[10:-10] = (course[20:] - course[:-20]) / 2.0
    near = np.abs(grid[:, None] - tg[ok][None, :]).min(1) if len(grid) * ok.sum() < 5e6 else np.interp(
        grid, tg, np.where(ok, 0.0, 9.0))
    rate[_smooth((near > 1.0).astype(float)[:, None], 31)[:, 0] > 0] = np.nan
    return grid, mine, rate


def _best_lag(grid, mine, theirs, lags, few=100):
    score = []
    for lag in lags:
        y = np.interp(grid + lag, grid, theirs, left=np.nan, right=np.nan)
        m = np.isfinite(y) & np.isfinite(mine)
        score.append(np.corrcoef(mine[m], y[m])[0, 1] if m.sum() > few and y[m].std() > 1e-9
                     and mine[m].std() > 1e-9 else -1.0)
    score = np.array(score)
    k = int(score.argmax())
    return k, float(score[k])


def _clock(rep, t, g, a, tg, vel, plat):
    """Slide GPS against the IMU and see where they agree best."""
    if len(tg) < 20:
        rep.add("not checked", "gps clock", "too few fixes with speed and course.")
        return
    speed = np.hypot(vel[:, 0], vel[:, 1])
    why = []
    vehicle = plat["course_heading"] or np.median(speed) > 4.0
    # receivers smooth the speed and course of a walker: on six real walks they are best matched
    # 0.8 to 1.8 s late, so only a larger shift counts there
    limit, centre = (0.7, 0.0) if vehicle else (2.5, 1.25)
    if not vehicle:
        lags = np.arange(-30, 30.1, 0.25)
        grid = np.arange(t[0] + 0.5, t[-1] - 0.5, 0.25)
        size = np.linalg.norm(a, axis=1)
        c1, c2 = np.cumsum(np.r_[0, size]), np.cumsum(np.r_[0, size ** 2])
        lo, hi = np.searchsorted(t, grid - 0.5), np.searchsorted(t, grid + 0.5)
        n = np.maximum(hi - lo, 1)
        var = (c2[hi] - c2[lo]) / n - ((c1[hi] - c1[lo]) / n) ** 2
        mine = np.log(np.maximum(np.sqrt(np.maximum(var, 0)), 0.02))
        if (speed > 0.7).mean() < 0.05 or (speed < 0.3).mean() < 0.05:
            why.append("there are no clear starts and stops")
        else:
            score = []
            for lag in lags:
                y = np.interp(grid, tg - lag, np.minimum(speed, 1.0), left=np.nan, right=np.nan)
                m = np.isfinite(y)
                score.append(np.corrcoef(mine[m], y[m])[0, 1] if m.sum() > 100 and y[m].std() > 0 else -1.0)
            k = int(np.argmax(score))
            if score[k] > 0.7:
                _say_clock(rep, lags, k, "starts and stops", limit, centre)
                return
            why.append(f"starts and stops do not match well enough (agreement {score[k]:.2f})")
    grid, mine, theirs = _turn_rates(t, g, a, tg, vel, max(0.5, plat["course_min_ms"] / 3))
    if not np.isfinite(theirs).any() or np.degrees(np.nanstd(mine)) < 0.7:
        why.append("it hardly turns")
    else:
        lags = np.arange(-10, 10.05, 0.1)
        k, best = _best_lag(grid, mine, theirs, lags)
        if best > 0.8:
            _say_clock(rep, lags, k, "turns", limit, centre)
            return
        why.append(f"turns in IMU and GPS do not match (agreement {best:.2f})")
    rep.add("not checked", "gps clock", "a small clock shift cannot be seen: " + "; ".join(why) + ". The time "
            "ranges do overlap. Record some turns, and stops of 20 s, and check again.")


def _say_clock(rep, lags, k, what, limit, centre):
    late = lags[k] - centre
    if abs(late) > limit:
        edge = " or more" if k in (0, len(lags) - 1) else ""
        rep.add("error", "gps clock", f"{what} show up {abs(late):.1f} s{edge} "
                f"{'late' if late > 0 else 'early'} in GPS. Put both on one clock"
                + (f", or set gps.delay_s: {late:.1f}." if late > 0 else "."))
    else:
        rep.add("ok", "gps clock", f"{what} line up within {limit:g} s (a smaller shift would not "
                "be noticed here)")


def _mount(rep, t, g, a, tg, vel, plat):
    """On a vehicle the IMU cannot turn by itself. So the gyro's turn rate must be the course's,
    and speeding up and cornering must push along the IMU's Forward and Right axes."""
    name = "mount"
    if not plat["course_heading"] and (len(tg) == 0 or np.median(np.hypot(*vel.T)) < 4.0):
        hint = ("a device in the hand may point anywhere, so a mount turned about the vertical cannot be seen. If "
                "this is a vehicle, set platform: car, or course_heading: true, and check again.")
        rep.add("not checked", name, hint)
        return
    if len(tg) < 20:
        rep.add("not checked", name, "too few fixes with speed and course.")
        return
    grid, mine, theirs = _turn_rates(t, g, a, tg, vel, max(0.5, plat["course_min_ms"] / 3))
    lags = np.arange(-3, 3.05, 0.1)
    k = {s: _best_lag(grid, s * mine, theirs, lags) for s in (1, -1)}
    sign = max(k, key=lambda q: k[q][1])
    lag, agree = lags[k[sign][0]], k[sign][1]
    course = np.interp(grid + lag, grid, theirs, left=np.nan, right=np.nan)
    m = np.isfinite(course) & np.isfinite(mine)
    if m.sum() < 100 or np.degrees(course[m].std()) < 1.0 or agree < 0.7:
        rep.add("not checked", name, "it does not turn enough, or too fast for this GPS, to compare the gyro with "
                f"the course (agreement {max(agree, 0):.2f}).")
        return
    ratio = float(mine[m] @ course[m] / (course[m] @ course[m]))
    if ratio < 0:
        rep.add("error", "gyro unit and axes", "the gyro turns the opposite way to the GPS course: an axis or a "
                "sign is wrong, or the device is mounted upside down. Correct imu.axes.")
        return
    for unit, low, high in (("deg/s", 25, 120), ("rad/s", 1 / 120, 1 / 25)):
        if low < ratio < high:
            rep.add("error", "gyro unit", f"the gyro says {ratio:.3g} times the turning that the GPS course shows: "
                    f"the data is in {unit}. Set imu.gyro_unit: {unit}.")
            return
    if agree < 0.9 and not 0.75 < ratio < 1.33:          # a noisy course makes the ratio small
        rep.add("not checked", name, f"this GPS course is too rough to compare the gyro with (agreement {agree:.2f}).")
        return
    if not 0.75 < ratio < 1.33:
        rep.add("error", "gyro unit and axes", f"the gyro says {ratio:.2f} times the turning that the GPS course "
                "shows. The Down axis is wrong, or the gyro's scale is.")
        return
    rep.add("ok", "gyro turn rate", f"{ratio:.2f} times the turning of the GPS course")
    if "vehicle forward axis" in rep.names("warning"):
        rep.add("not checked", name, "correct the near-vertical Forward axis before checking yaw.")
        return
    # pushes: along the path from GPS speed, across it from speed times turn rate
    speed = np.interp(grid + lag, tg, np.hypot(*vel.T))
    along = np.gradient(_smooth(speed[:, None], 20)[:, 0], 0.1)
    across = speed * mine
    step = float(np.median(np.diff(t)))
    up = _smooth(a, 20.0 / step)                         # slow part: gravity, as the device sees it
    d = -up / np.linalg.norm(up, axis=1)[:, None]
    fwd = np.array([1.0, 0, 0]) - d * d[:, :1]
    horizontal = np.linalg.norm(fwd, axis=1)
    if (horizontal < 1e-9).any():
        rep.add("not checked", name, "a vertical Forward axis has no horizontal direction.")
        return
    fwd /= horizontal[:, None]
    right = np.cross(d, fwd)
    push = _smooth(a, 2.0 / step)
    push = push - d * (push * d).sum(1)[:, None]
    seen = np.interp(grid, t, (push * fwd).sum(1)) + 1j * np.interp(grid, t, (push * right).sum(1))
    real = along + 1j * across
    m = np.isfinite(real) & (grid > grid[0] + 3) & (grid < grid[-1] - 3)
    if m.sum() > 100:
        seen, real = seen[m] - seen[m].mean(), real[m] - real[m].mean()
        strong = float(np.sqrt(np.mean(np.abs(real) ** 2)))
        c = np.vdot(real, seen) / np.vdot(real, real)
        agree = abs(np.vdot(real, seen)) / np.sqrt(np.vdot(real, real).real * np.vdot(seen, seen).real)
    if m.sum() <= 100 or strong < 0.1 or agree < 0.5:
        rep.add("not checked", name, "it does not speed up, slow down or corner enough to show where the IMU's "
                "Forward axis points. A mount turned about the vertical would go unseen.")
        return
    off = float(np.degrees(np.angle(c)))                 # where the push appears, from Forward to Right
    if abs(off) > 25.0:
        rep.add("error", name, f"speeding up pushes {abs(off):.0f} deg to the {'right' if off > 0 else 'left'} of the "
                "IMU's Forward axis. The IMU is mounted turned about the vertical, or the axes matrix is transposed "
                "(nvmt formats shows how to write it). Correct imu.axes.")
    else:
        rep.add("ok", name, f"the IMU's Forward axis points along the vehicle within about {max(abs(off), 10):.0f} deg")


def _smooth(x, n):
    n = max(1, int(round(n)))
    c = np.vstack([np.zeros(x.shape[1]), np.cumsum(x, 0)])
    i = np.arange(len(x))
    lo, hi = np.maximum(i - n // 2, 0), np.minimum(i + n // 2 + 1, len(x))
    return (c[hi] - c[lo]) / (hi - lo)[:, None]
