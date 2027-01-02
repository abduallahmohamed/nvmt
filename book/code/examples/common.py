"""Shared by the examples: the sample recordings, and the error against their references."""
from pathlib import Path

import numpy as np

import nvmt
try:                     # in the book's code folder
    from sim.tracker import align_trajectory_2d, geodetic_to_ned
except ImportError:      # with `pip install nvmt`
    from nvmt._sim.tracker import align_trajectory_2d, geodetic_to_ned

DATA = Path(__file__).resolve().parent / "data"
SETUP = {"platform": "person", "imu": {"preset": "industrial", "axes": "FLU", "rate_hz": 50},
         "gps": {}}


def load(name):
    """(imu, gps, reference) arrays of "uliss_walk" or "uliss_walk2"."""
    ref = np.loadtxt(DATA / f"{name}_reference.csv", delimiter=",", skiprows=1)
    return (nvmt.read_sensor("imu", DATA / f"{name}_imu.csv"),
            nvmt.read_sensor("gps", DATA / f"{name}_gps.csv"), ref)


def take(d, keep):
    """The rows of a sensor dict where `keep` is true."""
    return {k: v[keep] for k, v in d.items() if v is not None}


def route(track, ref, origin=None):
    """The track's North, East at the reference times, from its own start or from another track's `origin`."""
    ok = track.located
    p = track.position_ned[ok] if origin in (None, track.origin) else geodetic_to_ned(
        track.lat[ok], track.lon[ok], track.alt[ok], *origin)
    return np.stack([np.interp(ref[:, 0], track.time[ok], p[:, i]) for i in (0, 1)], axis=1)


def real_and_stated(e, track, ref, k):
    """(real, stated) horizontal error at the reference times `k`, both root mean square, so that they can be compared."""
    i = np.searchsorted(track.time, ref[k, 0] + 1e-6, "right") - 1
    return float(np.sqrt(np.mean(e[k] ** 2))), float(np.sqrt(np.mean(np.sum(track.position_std_m[i, :2] ** 2, axis=1))))


def errors(track, ref, align_on=None):
    """Horizontal error in metres at every reference time. The reference has its own flat
    frame, so it is first turned and shifted onto the track (or onto `align_on`)."""
    est = route(track, ref, None if align_on is None else align_on.origin)
    return np.linalg.norm(est - align_trajectory_2d(
        ref[:, 1:], est if align_on is None else route(align_on, ref)), axis=1)


def p50_p90(e):
    return "%6.2f /%6.2f" % tuple(np.percentile(e, [50, 90]))


def load_drive():
    """dict(imu, gps, wheel, steering) and the reference (t, lat, lon, alt) of the sample drive."""
    files = {k: nvmt.read_sensor(k, DATA / f"comma_drive_{k}.csv") for k in ("imu", "gps", "wheel", "steering")}
    return files, np.loadtxt(DATA / "comma_drive_reference.csv", delimiter=",", skiprows=1)


def drive_errors(track, ref, start=0.0, end=np.inf):
    """Horizontal error in metres at the reference times between `start` and `end`."""
    true = geodetic_to_ned(ref[:, 1], ref[:, 2], ref[:, 3], *track.origin)[:, :2]
    ok = (ref[:, 0] >= max(start, track.time[track.located][0])) & (ref[:, 0] <= end)
    return np.linalg.norm(route(track, ref)[ok] - true[ok], axis=1)


def load_turning():
    """(imu, mag, reference) of the sample attitude recording; reference columns: t, roll,
    pitch, heading in degrees."""
    return (nvmt.read_sensor("imu", DATA / "broad_turning_imu.csv"),
            nvmt.read_sensor("mag", DATA / "broad_turning_mag.csv"),
            np.loadtxt(DATA / "broad_turning_reference.csv", delimiter=",", skiprows=1))


def _rotations(roll, pitch, heading):
    """(n, 3, 3) device to North-East-Down, from degrees."""
    r, p, h = (np.radians(x) for x in (roll, pitch, heading))
    c, s = np.cos, np.sin
    return np.stack([np.c_[c(p) * c(h), s(r) * s(p) * c(h) - c(r) * s(h), c(r) * s(p) * c(h) + s(r) * s(h)],
                     np.c_[c(p) * s(h), s(r) * s(p) * s(h) + c(r) * c(h), c(r) * s(p) * s(h) - s(r) * c(h)],
                     np.c_[-s(p), s(r) * c(p), c(r) * c(p)]], axis=1)


def attitude_errors(track, ref, start=0.0):
    """(heading error, tilt error) in degrees from `start` on. The cameras count heading from
    their own North, so one constant difference is taken out, as the book does."""
    ref = ref[ref[:, 0] >= max(start, track.time[np.isfinite(track.roll_deg)][0])]
    i = np.minimum(np.searchsorted(track.time, ref[:, 0] - 1e-6), len(track) - 1)
    D = _rotations(track.roll_deg[i], track.pitch_deg[i], track.heading_deg[i]) @ _rotations(
        *ref[:, 1:].T).transpose(0, 2, 1)
    turn = np.arctan2(D[:, 1, 0] - D[:, 0, 1], D[:, 0, 0] + D[:, 1, 1])
    turn = turn - np.angle(np.mean(np.exp(1j * turn)))
    tilt = np.degrees(np.arccos(np.clip(D[:, 2, 2], -1, 1)))
    return np.abs(np.degrees((turn + np.pi) % (2 * np.pi) - np.pi)), tilt
