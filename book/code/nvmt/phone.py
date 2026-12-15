"""Load recordings made with the phone app "Sensor Logger"."""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path
from typing import Union

import numpy as np

from .errors import DataError

_XYZ = ("x", "y", "z")


def load_sensor_logger(path: Union[str, Path]) -> dict:
    """A Sensor Logger export (the .zip, or the folder it unpacks to) as arrays for `run`.

    Files it looks for, by name: Gyroscope.csv (needed), Accelerometer.csv and Gravity.csv or
    TotalAcceleration.csv (needed), Location.csv, Magnetometer.csv, Barometer.csv, Metadata.csv.
    Columns: `time` in every file (ns since 1970); x, y, z for the motion sensors and the
    magnetometer; latitude, longitude, altitude, horizontalAccuracy, verticalAccuracy, speed,
    bearing, speedAccuracy in Location; pressure (hPa) in Barometer.

    Returns {"imu": ..., "gps": ..., "mag": ..., "baro": ..., "notes": [...]}, with sensors
    that were not recorded left out. Use with the phone preset:

        rec = nvmt.load_sensor_logger("walk.zip")
        notes = rec.pop("notes")
        track = nvmt.run({"imu": {"preset": "phone"}, "gps": {}}, imu=rec["imu"], gps=rec["gps"])

    IMPORTANT: this loader was written from the app's published documentation and tested on
    files built to that documentation, NOT on a real recording. Look at `notes`, and run
    `nvmt check`, before you trust the result.

    What it does: columns are found by name; times are the `time` column (ns since 1970),
    moved to seconds; acceleration including gravity is Accelerometer + Gravity, or
    TotalAcceleration when Gravity is missing; on iOS the sign of those is turned round
    unless Metadata says the recording was standardised; negative speed or bearing means
    "not known". The accelerometer is interpolated to the gyroscope's times."""
    path = Path(path)
    tables = _read_all(path)
    notes = []
    meta = tables.get("metadata", {})
    ios = _is_ios(meta)
    if ios is None:
        notes.append("Metadata does not say iOS or Android: assumed Android signs. If "
                     "`nvmt check` finds gravity pointing the wrong way, that is why.")
    standard = str(meta.get("standardisation", meta.get("standardization", [""]))[0]).lower() == "true"
    sign = -1.0 if ios and not standard else 1.0

    gyro = _xyz(tables, "gyroscope")
    if gyro is None:
        raise DataError(f"{path.name} has no Gyroscope.csv. Switch the gyroscope on in Sensor "
                        "Logger and record again.")
    acc, grav = _xyz(tables, "accelerometer"), _xyz(tables, "gravity")
    total = _xyz(tables, "totalacceleration")
    if acc is not None and grav is not None:
        t_a = acc[0]
        a = acc[1] + _at(t_a, *grav)
        notes.append("accelerometer = Accelerometer + Gravity")
    elif total is not None:
        t_a, a = total
        notes.append("accelerometer = TotalAcceleration")
    else:
        raise DataError(f"{path.name} needs Accelerometer.csv and Gravity.csv, or "
                        "TotalAcceleration.csv. Switch them on in Sensor Logger.")
    if sign < 0:
        notes.append("iOS recording without standardisation: accelerometer sign turned round")
    t_g, g = gyro
    inside = (t_g >= t_a[0]) & (t_g <= t_a[-1])
    if not inside.any():
        raise DataError("Gyroscope and accelerometer times do not overlap.")
    t_g, g = t_g[inside], g[inside]
    out = {"imu": {"t": t_g, "gyro": g, "accel": sign * _at(t_g, t_a, a)}}

    loc = tables.get("location")
    if loc and {"latitude", "longitude"} <= set(loc):
        known = lambda k: np.where(_num(loc[k]) >= 0, _num(loc[k]), np.nan) if k in loc else None  # noqa: E731
        d = {"t": _time(loc, "Location"), "lat": _num(loc["latitude"]), "lon": _num(loc["longitude"]),
             "alt": _num(loc["altitude"]) if "altitude" in loc else None,
             "h_acc": known("horizontalaccuracy"), "v_acc": known("verticalaccuracy"),
             "speed": known("speed"), "course": known("bearing"), "speed_acc": known("speedaccuracy")}
        out["gps"] = {k: v for k, v in d.items() if v is not None}
    else:
        notes.append("no Location.csv: there will be no position")
    mag = _xyz(tables, "magnetometer")
    if mag is not None:
        out["mag"] = {"t": mag[0], "xyz": mag[1]}
    baro = tables.get("barometer")
    if baro and "pressure" in baro:
        out["baro"] = {"t": _time(baro, "Barometer"), "value": _num(baro["pressure"])}
    out["notes"] = notes
    return out


def _read_all(path):
    if not path.exists():
        raise DataError(f"File not found: {path}")
    if path.is_dir():
        files = {p.name: p.read_text(encoding="utf-8-sig") for p in path.rglob("*.csv")}
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            files = {n.rsplit("/", 1)[-1]: z.read(n).decode("utf-8-sig")
                     for n in z.namelist() if n.lower().endswith(".csv")}
    else:
        raise DataError(f"{path.name} is neither a folder nor a zip file.")
    out = {}
    for name, text in files.items():
        rows = [r for r in csv.reader(io.StringIO(text)) if r]
        if len(rows) < 2:
            continue
        head = [h.strip().lower() for h in rows[0]]
        if name.lower() == "metadata.csv" and any(len(r) != len(head) for r in rows[1:]):
            # a comma inside a value moved the columns: search the whole row instead
            out["metadata"] = {"platform": [" ".join(rows[1])],
                               "standardisation": [str("true" in [c.strip().lower() for c in rows[1]])]}
            continue
        out[name[:-4].lower()] = {h: [r[i] if i < len(r) else "" for r in rows[1:]]
                                  for i, h in enumerate(head)}
    if not out:
        raise DataError(f"{path.name} holds no CSV files with data. In Sensor Logger, export "
                        "as CSV.")
    return out


def _is_ios(meta):
    text = " ".join(str(v[0]) for k, v in meta.items() if v and ("platform" in k or "device" in k)).lower()
    if "ios" in text or "iphone" in text or "ipad" in text:
        return True
    return False if "android" in text else None


def _num(values):
    out = np.empty(len(values))
    for i, v in enumerate(values):
        try:
            out[i] = float(v)
        except ValueError:
            out[i] = np.nan
    return out


def _time(table, name):
    if "time" not in table:
        raise DataError(f"{name}.csv has no 'time' column; it has: {', '.join(table)}.")
    ns = table["time"]
    try:                                        # whole nanoseconds lose digits as floats
        return np.array([int(v) // 10**9 + (int(v) % 10**9) * 1e-9 for v in ns])
    except ValueError:
        return _num(ns) * 1e-9


def _xyz(tables, name):
    t = tables.get(name)
    if not t:
        return None
    if not set(_XYZ) <= set(t):
        raise DataError(f"{name}.csv needs columns x, y, z; it has: {', '.join(t)}.")
    time, xyz = _time(t, name), np.stack([_num(t[c]) for c in _XYZ], axis=1)
    ok = np.isfinite(time) & np.isfinite(xyz).all(axis=1)
    time, keep = np.unique(time[ok], return_index=True)
    if not len(time):
        raise DataError(f"{name}.csv has no usable rows.")
    return time, xyz[ok][keep]


def _at(t, t_src, xyz):
    return np.stack([np.interp(t, t_src, xyz[:, i]) for i in range(3)], axis=1)
