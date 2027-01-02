"""Read recordings, run the tracker over them, and write the track."""
from __future__ import annotations

import csv
import datetime as _dt
import difflib
import heapq
import json
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union
from xml.sax.saxutils import escape

import numpy as np

from sim.tracker import ned_to_geodetic

from .clocks import synchronize
from .errors import ConfigError, DataError, DataWarning
from .guard import MAX_JUMP_S
from .points import FixTracker
from .tracker import State, Tracker, angles_deg

PathLike = Union[str, Path]
_TIME_UNIT = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9}

# names accepted for each column when the config does not say
ALIASES = {
    "time": ("t", "time", "time_s", "timestamp", "t_s", "seconds"),
    "gyro": (("gx", "gy", "gz"), ("gyro_x", "gyro_y", "gyro_z"), ("wx", "wy", "wz")),
    "accel": (("ax", "ay", "az"), ("accel_x", "accel_y", "accel_z"), ("acc_x", "acc_y", "acc_z")),
    "xyz": (("mx", "my", "mz"), ("mag_x", "mag_y", "mag_z"), ("x", "y", "z")),
    "vel_ned": (("vn", "ve", "vd"), ("vel_n", "vel_e", "vel_d")),
    "lat": ("lat", "latitude", "lat_deg"), "lon": ("lon", "lng", "longitude", "lon_deg"),
    "alt": ("alt", "altitude", "height", "alt_m"),
    "h_acc": ("h_acc", "hacc", "horizontal_accuracy", "horizontalaccuracy"),
    "v_acc": ("v_acc", "vacc", "vertical_accuracy", "verticalaccuracy"),
    "speed": ("speed", "speed_ms"), "course": ("course", "bearing", "heading_of_motion"),
    "speed_acc": ("speed_acc", "sacc", "speed_accuracy", "speedaccuracy"),
    "arrival": ("t_arrival", "arrival"),
    "value": ("pressure", "pressure_hpa", "pressure_pa", "baro", "height_m", "value"),
    "wheel": ("speed", "wheel_speed", "speed_ms"),
    "angle": ("angle", "steering", "steering_angle", "steering_angle_deg"),
    "sat": ("sat", "satellite", "prn", "svid"),
    "sat_pos": (("sat_x", "sat_y", "sat_z"),), "sat_vel": (("sat_vx", "sat_vy", "sat_vz"),),
    "pseudorange": ("pseudorange", "pseudorange_m"), "range_rate": ("range_rate", "range_rate_ms"),
    "pr_std": ("pr_std", "pseudorange_std"), "rr_std": ("rr_std", "range_rate_std"),
}
_NEEDS = {"imu": ("time", "gyro", "accel"), "gps": ("time", "lat", "lon"),
          "mag": ("time", "xyz"), "baro": ("time", "value"), "wheel": ("time", "wheel"),
          "steering": ("time", "angle"),
          "sat": ("time", "sat", "sat_pos", "sat_vel", "pseudorange", "range_rate")}
_MAY = {**{k: ("arrival",) for k in ("baro", "mag", "wheel", "steering")},
        "sat": ("pr_std", "rr_std"),
        "gps": ("alt", "h_acc", "v_acc", "speed", "course", "speed_acc", "vel_ned", "arrival")}


def read_table(path: PathLike) -> dict:
    """A CSV with a header row to {lower-case column name: array}. Cells that are not
    numbers become NaN."""
    path = Path(path)
    if not path.exists():
        raise DataError(f"File not found: {path}")
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.reader(line for line in f if line.strip() and not line.startswith("#"))
        try:
            head = [h.strip().lower() for h in next(rows)]
        except StopIteration:
            raise DataError(f"{path.name} is empty.") from None
        body = list(rows)
    if all(_number(h) == _number(h) for h in head):
        raise DataError(f"{path.name} has no header row. The first line must name the columns, "
                        "for example: t,gx,gy,gz,ax,ay,az")
    n = len(head)
    data = np.full((len(body), n), np.nan)
    for i, r in enumerate(body):
        if len(r) != n:
            raise DataError(f"{path.name}: data row {i + 1} has {len(r)} columns, the header "
                            f"has {n}.")
        try:
            data[i] = r
        except ValueError:
            data[i] = [_number(c) for c in r]
    return {h: data[:, j] for j, h in enumerate(head)}


def _number(x):
    try:
        return float(x)
    except ValueError:
        return float("nan")


def read_sensor(kind: str, path: PathLike, columns: Optional[dict] = None) -> dict:
    """One sensor file to arrays. kind: imu, gps, mag, baro, wheel, steering or sat. `columns`
    names your columns, for example {"time": "stamp", "time_unit": "ms", "gyro": ["wx", "wy",
    "wz"]}. The names found without it are listed by `nvmt formats`. Columns that are not used
    are named in a `nvmt.DataWarning`. The optional clock and arrival_clock
    mappings use matched events in seconds after unit conversion. Pass the
    resulting arrays directly to run or check. After converting to lists or
    serializing the corrected timestamps, omit those mappings on reload."""
    if kind not in _NEEDS:
        raise ConfigError(f"sensor {kind!r} is not known. Use one of: {', '.join(_NEEDS)}.")
    table = read_table(path)
    name = Path(path).name
    columns = dict(columns or {})
    clocks = {k: columns.pop(k) for k in ("clock", "arrival_clock") if k in columns}
    unit = columns.pop("time_unit", "s")
    if unit not in _TIME_UNIT:
        raise ConfigError(f"time_unit={unit!r}. Use one of: {', '.join(_TIME_UNIT)}.")
    wanted = _NEEDS[kind] + _MAY.get(kind, ())
    for k in columns:
        if k not in wanted:
            raise ConfigError(f"columns for {kind}: {k!r} is not known. Use: "
                              f"{', '.join(wanted)}, time_unit.")

    used = set()

    def pick(key):
        given = columns.get(key)
        options = ALIASES[key] if given is None else (given if isinstance(given, str)
                                                      else tuple(given),)
        for o in options:
            parts = (o,) if isinstance(o, str) else o
            cols = [table.get(str(p).lower()) for p in parts]
            if all(c is not None for c in cols):
                used.update(str(p).lower() for p in parts)
                return cols[0] if isinstance(o, str) else np.stack(cols, axis=1)
        if given is not None or key in _NEEDS[kind]:
            raise DataError(f"{name} has no column for {key} ({given or 'tried ' + str(options)}). "
                            f"It has: {', '.join(table)}. Name yours under files.{kind} in the "
                            "config.")
        return None

    out = {k: pick(k) for k in wanted}
    spare = [c for c in table if c not in used]
    if spare:
        missing = [k for k in _MAY.get(kind, ()) if out[k] is None]
        hint = f" Not found: {', '.join(missing)}." if missing else ""
        near = [(c, difflib.get_close_matches(c, _names(missing), 1)) for c in spare]
        hint += "".join(f" Is {c!r} your {n[0]!r}?" for c, n in near if n)
        warnings.warn(f"{name}: columns not used: {', '.join(spare)}.{hint} Name them under "
                      f"files.{kind} in the config if they matter.", DataWarning, stacklevel=2)
    out["t"] = out.pop("time") * _TIME_UNIT[unit]
    if out.get("arrival") is not None:
        out["arrival"] = out["arrival"] * _TIME_UNIT[unit]
    if not len(out["t"]):
        raise DataError(f"{name} has a header but no data.")
    return synchronize(out, clocks)


def _names(keys):
    """Every column name accepted for these keys."""
    out = []
    for k in keys:
        for o in ALIASES[k]:
            out += [o] if isinstance(o, str) else list(o)
    return out


# --------------------------------------------------------------------------
# the track
# --------------------------------------------------------------------------
@dataclass
class Track:
    """The result of `nvmt.run`: one row per output instant, as it would have been known
    live at that instant for streaming setups. Offline smoothers, whole-record
    conditioning and tight fusion initialization use future samples.

    Arrays (n rows): time s, status, lat, lon deg, alt m, position_ned m, velocity_ned m/s,
    position_std_m (1 sigma along each axis), roll_deg, pitch_deg, heading_deg, heading_std_deg, gps_age_s. Values
    are NaN before the first fix. `flag_counts` says how often each warning was raised.
    heading_drift_deg is there without GPS only: see `State`.

    pass_sensors maps each pass to the direct measurement sources it used.
    Loose smoothing inherits the filter's start and its choice of GPS fixes.
    Other sensors can affect that choice without entering the smoother.
    For a smoothed loose result, tracker is the original forward filter.
    tight_diagnostics reports initialization and epoch counts for run_tight.
    """
    time: np.ndarray
    status: np.ndarray
    lat: np.ndarray
    lon: np.ndarray
    alt: np.ndarray
    position_ned: np.ndarray
    velocity_ned: np.ndarray
    position_std_m: np.ndarray
    roll_deg: np.ndarray
    pitch_deg: np.ndarray
    heading_deg: np.ndarray
    heading_std_deg: np.ndarray
    gps_age_s: np.ndarray
    flag_counts: dict = field(default_factory=dict)
    origin: Optional[tuple] = None
    tracker: Optional[Union[Tracker, FixTracker]] = field(default=None, repr=False)
    heading_drift_deg: Optional[np.ndarray] = None
    pass_sensors: dict[str, tuple[str, ...]] = field(default_factory=dict)
    tight_diagnostics: dict = field(default_factory=dict)

    def __len__(self):
        return len(self.time)

    @property
    def located(self):
        """True where the track has a position."""
        return np.isfinite(self.lat)

    @property
    def speed(self):
        return np.hypot(self.velocity_ned[:, 0], self.velocity_ned[:, 1])

    @property
    def course_deg(self):
        c = np.degrees(np.arctan2(self.velocity_ned[:, 1], self.velocity_ned[:, 0])) % 360
        return np.where(self.speed >= 0.3, c, np.nan)

    def to_csv(self, path: PathLike) -> Path:
        """One row per instant, units in the column names."""
        cols = [("t_s", self.time, "%.6f"), ("status", self.status, "%s"),
                ("lat_deg", self.lat, "%.8f"), ("lon_deg", self.lon, "%.8f"),
                ("alt_m", self.alt, "%.3f")]
        for i, a in enumerate("ned"):
            cols.append((f"pos_{a}_m", self.position_ned[:, i], "%.3f"))
        for i, a in enumerate("ned"):
            cols.append((f"vel_{a}_ms", self.velocity_ned[:, i], "%.3f"))
        cols += [("speed_ms", self.speed, "%.3f"), ("course_deg", self.course_deg, "%.1f"),
                 ("roll_deg", self.roll_deg, "%.2f"), ("pitch_deg", self.pitch_deg, "%.2f"),
                 ("heading_deg", self.heading_deg, "%.2f"),
                 ("heading_std_deg", self.heading_std_deg, "%.2f")]
        for i, a in enumerate("ned"):
            cols.append((f"std_{a}_m", self.position_std_m[:, i], "%.3f"))
        cols.append(("gps_age_s", self.gps_age_s, "%.3f"))
        if self.status[-1] == "orienting":               # attitude only: no empty columns
            keep = ("t_s", "status", "roll_deg", "pitch_deg", "heading_deg", "heading_std_deg")
            cols = [c for c in cols if c[0] in keep]
            cols.append(("heading_drift_deg", self.heading_drift_deg, "%.2f"))
        path = Path(path)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([c[0] for c in cols])
            for row in zip(*(c[1] for c in cols)):
                w.writerow(["" if not isinstance(v, str) and v != v else fmt % v
                            for v, (_, _, fmt) in zip(row, cols)])
        return path

    def _points(self, every_s):
        idx = np.flatnonzero(self.located)
        if not len(idx):
            raise DataError("The track has no positions: no GPS fix was used. See summary().")
        keep, last = [], -np.inf
        for i in idx:
            if self.time[i] - last >= every_s - 1e-6:
                keep.append(i)
                last = self.time[i]
        return keep

    def to_gpx(self, path: PathLike, every_s: float = 1.0) -> Path:
        """For map programs. Times are written only if yours are seconds since 1970."""
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<gpx version="1.1" creator="nvmt" xmlns="http://www.topografix.com/GPX/1/1">',
               "<trk><name>nvmt</name><trkseg>"]
        for i in self._points(every_s):
            when = ""
            if self.time[i] > 1e9:
                u = _dt.datetime.fromtimestamp(self.time[i], _dt.timezone.utc)
                when = f"<time>{escape(u.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3])}Z</time>"
            out.append(f'<trkpt lat="{self.lat[i]:.8f}" lon="{self.lon[i]:.8f}">'
                       f"<ele>{self.alt[i]:.2f}</ele>{when}</trkpt>")
        out.append("</trkseg></trk></gpx>")
        path = Path(path)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        return path

    def to_geojson(self, path: PathLike, every_s: float = 1.0) -> Path:
        """One line, for web maps and GIS programs."""
        k = self._points(every_s)
        pts = [[round(float(self.lon[i]), 8), round(float(self.lat[i]), 8),
                round(float(self.alt[i]), 2)] for i in k]
        path = Path(path)
        path.write_text(json.dumps({"type": "Feature", "properties": {
            "source": "nvmt", "start_s": float(self.time[k[0]]), "end_s": float(self.time[k[-1]])},
            "geometry": {"type": "LineString", "coordinates": pts}}), encoding="utf-8")
        return path

    def plot(self, path: Optional[PathLike] = None):
        """Map, speed and uncertainty. Saves to `path`, or returns the matplotlib figure."""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        fig = Figure(figsize=(10, 5), layout="constrained")
        FigureCanvasAgg(fig)
        # the times of your files, unless they count from 1970
        t, label = self.time, "Time (s, as in your files)"
        if self.time[0] > 1e8:
            t, label = self.time - self.time[0], "Time since the start (s)"
        if self.status[-1] == "orienting":
            return self._plot_attitude(fig, t, label, path)
        self._points(0.0)
        grid = fig.add_gridspec(2, 2, width_ratios=[1.2, 1])
        ax = fig.add_subplot(grid[:, 0])
        e, n = self.position_ned[:, 1], self.position_ned[:, 0]
        coast = self.status == "coasting"
        ax.plot(e, n, color="#1f5f8b", lw=1.4, label="track")
        if coast.any():
            ax.plot(np.where(coast, e, np.nan), np.where(coast, n, np.nan), color="#d1495b",
                    lw=2, label="no GPS")
        ax.set(xlabel="East (m)", ylabel="North (m)", title="Track")
        ax.set_aspect("equal", "datalim")
        ax.legend(frameon=False)
        a1 = fig.add_subplot(grid[0, 1])
        a1.plot(t, self.speed, color="#1f5f8b", lw=1)
        a1.set(ylabel="Speed (m/s)", title="Speed")
        a2 = fig.add_subplot(grid[1, 1], sharex=a1)
        a2.plot(t, np.hypot(self.position_std_m[:, 0], self.position_std_m[:, 1]),
                color="#d1495b", lw=1)
        a2.set(xlabel=label, ylabel="Position error, 1 sigma (m)", title="Stated uncertainty")
        if path is None:
            return fig
        fig.savefig(path, dpi=150)
        return Path(path)

    def _plot_attitude(self, fig, t, label, path):
        ax = fig.subplots(3, 1, sharex=True)
        for a, y, name in zip(ax, (self.roll_deg, self.pitch_deg, self.heading_deg),
                              ("Roll (deg)", "Pitch (deg)", "Heading (deg)")):
            jump = np.r_[False, np.abs(np.diff(y)) > 180]
            a.plot(t, np.where(jump, np.nan, y), color="#1f5f8b", lw=1)
            a.set(ylabel=name)
        ax[0].set(title="Attitude")
        ax[2].set(xlabel=label)
        if path is None:
            return fig
        fig.savefig(path, dpi=150)
        return Path(path)

    def summary(self) -> str:
        """A few lines in plain words."""
        dt = np.diff(self.time, append=self.time[-1])
        lines = [f"{self.time[-1] - self.time[0]:.1f} s, {len(self)} rows"]
        for name, sensors in self.pass_sensors.items():
            lines.append(f"  {name} sensors: {', '.join(sensors) or 'none'}")
        if self.tight_diagnostics:
            d = self.tight_diagnostics
            heading = "Doppler course" if d["heading_observed"] else "unknown"
            lines.append(f"first fix after {d['time_to_first_fix_s']:.3f} s, "
                         f"tilt lookahead {d['tilt_lookahead_s']:.3f} s, initial heading {heading}")
            lines.append(f"satellite epochs: {d['epochs_applied']} applied, {d['epochs_rejected']} rejected, "
                         f"{d['epochs_invalid']} invalid, {d['epochs_before_start']} before startup, "
                         f"{d['epochs_outside_imu']} outside IMU times")
        for s in dict.fromkeys(self.status):
            lines.append(f"  {s:<12} {dt[self.status == s].sum():8.1f} s")
        ok = self.located
        if ok.any():
            p = self.position_ned[ok][:, :2]
            h = np.hypot(*self.position_std_m[ok][:, :2].T)
            step = np.nansum(self.speed[ok] * dt[ok])
            lines += [f"distance {step:.0f} m, end is {np.linalg.norm(p[-1] - p[0]):.0f} m "
                      "from the start",
                      f"stated position error (1 sigma): median {np.median(h):.1f} m, "
                      f"worst {h.max():.1f} m"]
            std = self.heading_std_deg[-1]
            if not np.isfinite(std):
                lines.append("heading error unavailable" if self.tight_diagnostics else "device heading: needs an IMU")
            elif std > 100:
                lines.append("device heading: unknown")
            else:
                lines.append(f"device heading error at the end (1 sigma): {std:.0f} deg")
        elif self.status[-1] == "orienting":
            north = self.heading_std_deg[-1] < 100
            lines.append("attitude only (no GPS in this setup)")
            lines.append(f"heading counts from {'North' if north else 'the start, North is not known'}; error now "
                         f"(1 sigma): {self.heading_drift_deg[-1]:.0f} deg")
        else:
            lines.append("no position: no GPS fix was used")
        if self.flag_counts:
            lines.append("flags: " + ", ".join(f"{k} x{v}" for k, v in self.flag_counts.items()))
        return "\n".join(lines)


class _Recorder:
    def __init__(self):
        self.rows, self.status = [], []

    def take(self, tr):
        nan = float("nan")
        s = tr.engine.state if tr.engine is not None else None
        if isinstance(tr, FixTracker):
            if not tr.past:
                self.rows.append((tr.now, *([nan] * 15)))
            else:
                p, v, std, _ = tr.at(tr.now)
                self.rows.append((tr.now, *p, *v, *std, *([nan] * 4), tr.now - tr.past[-1][0], nan))
        elif tr.status == "orienting":
            x = tr.state
            self.rows.append((x.time, *([nan] * 9), x.roll_deg, x.pitch_deg, x.heading_deg,
                              x.heading_std_deg, nan, x.heading_drift_deg))
        elif s is None:
            self.rows.append((tr._t, *([nan] * 15)))
        else:
            ang = (*angles_deg(s.x[2]), np.degrees(s.stated_heading_std()))
            if tr.status in ("tracking", "coasting"):
                P = s.P
                self.rows.append((s.t, *s.x[0], *s.x[1], *np.sqrt([P[0, 0], P[1, 1], P[2, 2]]),
                                  *ang, nan if s.fix_used_t is None else s.t - s.fix_used_t, nan))
            else:
                self.rows.append((s.t, *([nan] * 9), *ang, nan, nan))
        self.status.append(tr.status)

    def track(self, tr) -> Track:
        if not self.rows:
            raise DataError("No usable samples.")
        a = np.array(self.rows, float)
        n = len(a)
        lat = lon = alt = np.full(n, np.nan)
        if tr.origin is not None:
            lat, lon, alt = ned_to_geodetic(a[:, 1:4], *tr.origin)
        return Track(a[:, 0], np.array(self.status), lat, lon, alt, a[:, 1:4], a[:, 4:7],
                     a[:, 7:10], a[:, 10], a[:, 11], a[:, 12], a[:, 13], a[:, 14],
                     tr.flag_counts, tr.origin, tr, a[:, 15], {"filter": tr._filter_sensors()})


ORDER = {"gps": 0, "baro": 1, "mag": 2, "wheel": 3, "steering": 4, "imu": 5}


def feed(tracker, streams: dict, each=None, live_hz: Optional[float] = None):
    """Play sensor arrays into a tracker in the order a live device would deliver them:
    by arrival time when supplied, else by measurement time. `each` is called with the
    tracker after every PROCESSED sample (a cleaning stage holds some back for a while).

    live_hz: without an IMU, call `each` at this steady rate on the clock of arrival instead of at
    the fixes, so every row holds only what had arrived by its own time, between fixes and in
    gaps too. With an IMU it does nothing: the samples are the clock."""

    def events(kind, d):
        t = d["arrival"] if d.get("arrival") is not None else d["t"]
        finite = np.isfinite(t)
        if d.get("arrival") is not None and (np.shape(t) != np.shape(d["t"]) or not finite.all()):
            raise DataError(f"{kind} needs one finite arrival timestamp per measurement.")
        # NaN has no heap ordering. Route broken stamps through the tracker's
        # input checks once, without advancing the clock or emitting a row.
        if not finite.all():
            for i in np.flatnonzero(~finite):
                call[kind](i)
        idx = range(len(t)) if kind == "imu" else np.argsort(t, kind="stable")
        return ((float(t[i]), ORDER[kind], int(i), kind) for i in idx if finite[i])

    call = {}
    g = streams.get("gps")
    if g is not None:
        col = {k: g.get(k) for k in ("alt", "h_acc", "v_acc", "speed", "course", "speed_acc",
                                     "vel_ned")}
        col = {k: v for k, v in col.items() if v is not None}
        call["gps"] = lambda i: tracker.add_gps(g["t"][i], g["lat"][i], g["lon"][i],
                                                **{k: v[i] for k, v in col.items()})
    for kind, key, name in (("mag", "xyz", "add_mag"), ("baro", "value", "add_baro"),
                            ("wheel", "wheel", "add_wheel_speed"), ("steering", "angle", "add_steering")):
        d = streams.get(kind)
        if d is not None:
            call[kind] = lambda i, d=d, key=key, fn=getattr(tracker, name): fn(d["t"][i], d[key][i])
    imu = streams.get("imu")
    if imu is not None:
        call["imu"] = lambda i: tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    tracker.on_sample = each
    steady = imu is None and each is not None and live_hz is not None
    receipt_clock = imu is None and (
        tracker.gps.delay_s > 0 or any(d is not None and d.get("arrival") is not None
                                      for d in streams.values()))
    first, k, end = None, 0, None                    # the steady rows are at first + k / live_hz

    def show_until(t):
        """The steady rows before time t, from what has arrived so far."""
        nonlocal k
        if first is None or t > tracker.now + MAX_JUMP_S:        # not running yet, or another clock
            return
        k = max(k, int(np.ceil((tracker.now - first) * live_hz - 1e-6)))
        while first + k / live_hz < t - 1e-6:
            tracker.advance(first + k / live_hz)
            each(tracker)
            k += 1

    try:
        for now, _, i, kind in heapq.merge(*(events(k, d) for k, d in streams.items() if d is not None)):
            if steady:
                # Deadlines are on the arrival clock. Backdating a stale fix
                # leaks future data and truncates the output during a long delay.
                show_until(now)
            if steady or receipt_clock:
                # Age every control at receipt, independently of the output grid.
                if ((tracker.now is None and kind == "gps")
                        or (tracker.now is not None and now <= tracker.now + MAX_JUMP_S)):
                    tracker.advance(now)
            elif imu is None and each is not None and tracker.now is not None:
                # by the time of measurement: fixes that all come late are no gap
                meant = (streams[kind]["t"][i] if kind == "gps" else now) - tracker.gps.delay_s
                while tracker.now + 1.5 < meant <= tracker.now + MAX_JUMP_S:     # show it coasting
                    tracker.advance(tracker.now + 1.0)
                    each(tracker)
            call[kind](i)
            if steady and tracker.now is not None:
                first = max(tracker.now, now) if first is None else first
                end = now if end is None else max(end, now)
            elif imu is None and each is not None and kind == "gps" and tracker.now is not None:
                each(tracker)
        if steady and first is not None:             # the rest, and a last row at the last arrival
            show_until(end)
            if end <= tracker.now + MAX_JUMP_S:
                tracker.advance(end)
            each(tracker)
        tracker.finish()
    finally:
        tracker.on_sample = None


def _load_stream(kind, src, cfg):
    """Apply the file mapping once and require a rectangular stream for replay."""
    columns = cfg.columns(kind)
    try:
        d = synchronize(src, columns) if isinstance(src, dict) else read_sensor(kind, src, columns)
        out = dict(d)
        if kind == "sat" and out.get("arrival") is not None:
            raise DataError("sat uses measurement times only. Remove arrival from the raw satellite arrays.")
        for name in (*_NEEDS[kind], *_MAY.get(kind, ())):
            key = "t" if name == "time" else name
            if d.get(key) is None:
                if name in _NEEDS[kind]:
                    raise DataError(f"{kind} is missing {key}.")
                continue
            x = np.asarray(d[key], float)
            n = x.size if key == "t" else len(out["t"])
            shape = (n, 3) if isinstance(ALIASES[name][0], tuple) else (n,)
            if x.shape != shape:
                raise DataError(f"{kind} needs {key} with shape {shape}, received {x.shape}.")
            if key == "arrival" and not np.isfinite(x).all():
                row = np.flatnonzero(~np.isfinite(x))[0] + 1
                raise DataError(f"{kind} needs one finite arrival timestamp per measurement. Check data row {row}.")
            out[key] = x
        return out
    except (ConfigError, DataError):
        raise
    except (TypeError, ValueError, OverflowError) as exc:
        raise DataError(f"{kind} needs numeric arrays: {exc}") from exc


def _recording(cfg, tracker, given, load=_load_stream):
    """Use the same sensor requirements, units and clocks in run and check."""
    streams = {}
    for kind, src in given.items():
        if src is None:
            continue
        have = (cfg.fusion == "tight" if kind == "sat" else kind == "imu" if tracker is None else
                getattr(tracker, kind, None) is not None)
        if not have:
            why = ("raw satellite ranges need stages.fusion: tight." if kind == "sat" else
                   "fusion tight accepts only imu and sat files." if tracker is None else
                   "the setup is position_only: it uses no IMU." if kind == "imu" else
                   f"the config has no '{kind}:' section. Add one; '{kind}: {{}}' takes every default.")
            raise ConfigError(f"You gave a {kind} file, but {why}")
        streams[kind] = load(kind, src, cfg)
    needs = ("imu", "sat") if tracker is None else ("gps",) if isinstance(tracker, FixTracker) else ("imu",)
    for key in needs:
        if key not in streams:
            what = "fusion tight needs" if tracker is None else "run() needs at least"
            raise ConfigError(f"{what} {key}=...")
    return streams


def run(config=None, imu=None, gps=None, mag=None, baro=None, wheel=None, steering=None, sat=None,
        output_hz: Optional[float] = None) -> Track:
    """Track a recording.

    config     path of a YAML file, the name of a ready setup (`nvmt.setups()`), a dict with the
               same content as a file, a `Config`, or a ready `Tracker` or `FixTracker`
    imu, gps, mag, baro, wheel, steering, sat   CSV paths, or dicts of arrays as `read_sensor`
               returns. sat: raw satellite ranges, for `fusion: tight`
    output_hz  rows per second (None: one per IMU sample, or per fix without an IMU). With an IMU
               these are picked from its samples. Without one they are made at a steady rate, also
               between fixes and in gaps, each from the fixes that had arrived by then.
               Explicit arrival times and gps.delay_s both apply receipt deadlines,
               including per-fix output. Tight fusion requires output_hz=None.

    A sensor file whose section is missing from the config is an error, not ignored."""
    from .config import Config
    if isinstance(config, (Tracker, FixTracker)):
        cfg, tracker = Config({}), config
    else:
        cfg = config if isinstance(config, Config) else Config.load(config or {})
        tracker = None if cfg.fusion == "tight" else cfg.tracker(_file=True)
    if output_hz is not None and not (np.isfinite(output_hz) and output_hz > 0):
        raise ConfigError("output_hz must be above zero.")
    given = dict(imu=imu, gps=gps, mag=mag, baro=baro, wheel=wheel, steering=steering, sat=sat)
    streams = _recording(cfg, tracker, given)
    if tracker is None:
        if output_hz is not None:
            raise ConfigError("fusion tight uses native epochs. Leave out output_hz.")
        return _run_tight(cfg, streams)
    cond = getattr(cfg, "whole", None)
    if cond is not None:
        from .stages import condition_recording
        d, dev = streams["imu"], tracker.imu
        g, a = condition_recording(cond, np.asarray(d["t"], float), np.asarray(d["gyro"], float),
                                   np.asarray(d["accel"], float))
        streams["imu"] = {"t": d["t"], "gyro": g, "accel": a}
        tracker.counts[f"vibration_{cond.vibration}"] = len(a)
    rec = _Recorder()
    smoother = cfg.smoother if isinstance(tracker, Tracker) else "none"
    if smoother != "none" and ({"wheel", "mag", "baro"} & streams.keys() or tracker.gap_aid != "none"):
        warnings.warn("Loose smoothing rebuilds the path from IMU and GPS. Other sensors and motion aids "
                      "can change which fixes the filter accepts. They supply no measurements to the "
                      "smoother.", DataWarning, stacklevel=2)
    kept = []
    nxt = [-np.inf]

    def each(tr):
        if smoother != "none":
            kept.append(tr._recent[-1])
            return
        now = tr._t
        if output_hz is None or "imu" not in streams:    # without an IMU `feed` makes the rate
            rec.take(tr)
        elif now >= nxt[0] - 1e-9:
            rec.take(tr)
            nxt[0] += 1.0 / output_hz
            if not nxt[0] > now:                         # the first row, or after a gap
                nxt[0] = now + 1.0 / output_hz
    feed(tracker, streams, each, live_hz=output_hz)
    if smoother == "none":
        return rec.track(tracker)
    from .smooth import smooth_loose
    if tracker.started is None:
        raise DataError("Nothing to smooth: the track never started, because no GPS fix was used. "
                        f"Flags: {tracker.flag_counts}.")
    return smooth_loose(tracker, tuple(np.array(c) for c in zip(*kept)), smoother,
                        tracker.tuning.smoother_lag_s)


def _run_tight(cfg, streams):
    from .tight import run_tight
    sat = dict(streams["sat"])
    lever = cfg.parts["gps"].lever_arm_m if "gps" in cfg.parts else (0, 0, 0)
    return run_tight(cfg.imu, streams["imu"], {k: v for k, v in sat.items() if v is not None},
                     platform=cfg.options["platform"], lever_arm_m=lever, tuning=cfg.tight_tuning(),
                     smoother=cfg.smoother, lag_s=(cfg.data.get("tuning") or {}).get("smoother_lag_s", 15.0))
