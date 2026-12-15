"""Real recordings for the nvmt tests, from the book's committed caches."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
DATA = CODE.parent / "figures" / "data"

from sim import tracker as T                                # noqa: E402
from sim.heading import walk_interval_s                     # noqa: E402

PERSON = {"platform": "person", "imu": {"preset": "industrial", "axes": "FLU", "rate_hz": 50},
          "gps": {}}
CAR = {"platform": "car", "imu": {"preset": "phone", "axes": "FRD"}, "gps": {"position_std_m": 5.0}}
WALKS = ("06_uliss_track_real", "07_uliss_route_real")
CARS = ("04_comma2k19_vehicle_seg_real", "07_comma2k19_can_real")


@lru_cache(None)
def walk(name):
    """(cache, imu, gps) in the units of the recording; GPS as latitude and longitude."""
    z = dict(np.load(DATA / f"{name}.npz", allow_pickle=True))
    lat, lon, alt = T.ned_to_geodetic(z["gnss_pos_ned_m"], *z["anchor_lat_lon_h"])
    s = z["gnss_pos_std_m"]
    return (z, {"t": z["imu_t_s"], "gyro": z["imu_gyro_rads"], "accel": z["imu_accel_ms2"]},
            {"t": z["gnss_t_s"], "lat": lat, "lon": lon, "alt": alt, "h_acc": s[:, 0], "v_acc": s[:, 2],
             "speed_acc": z["gnss_vel_std_ms"], "vel_ned": z["gnss_vel_ned_ms"]})


@lru_cache(None)
def car(name):
    z = dict(np.load(DATA / f"{name}.npz", allow_pickle=True))
    return (z, {"t": z["imu_t_s"], "gyro": z["imu_gyro_rads"], "accel": z["imu_accel_ms2"]},
            {"t": z["gnss_t_s"], "lat": z["gnss_lat_deg"], "lon": z["gnss_lon_deg"],
             "alt": z["gnss_alt_m"], "speed": z["gnss_speed_ms"], "course": z["gnss_bearing_deg"]})


def rows(d, keep):
    return {k: v[keep] for k, v in d.items()}


def foot(z):
    return z["foot_t_s"], np.c_[z["foot_x_m"], z["foot_y_m"]]


def at(tr, t):
    ok = tr.located
    return np.stack([np.interp(t, tr.time[ok], tr.position_ned[ok, i]) for i in (0, 1)], 1)


def walk_error(z, tr, on=None):
    """Horizontal error at the foot samples, aligned as `sim.tracker.evaluate_uliss_route`
    does (or placed on the track `on`), and the masks walking, standing."""
    t, xy = foot(z)
    est = at(tr, t)
    e = np.linalg.norm(est - T.align_trajectory_2d(xy, est if on is None else at(on, t)), axis=1)
    a, b = walk_interval_s(t, xy)
    return t, e, (t >= a) & (t <= b), (t < a) & (t > 10.0)


def car_error(z, tr, lo=0.0, hi=np.inf):
    """Horizontal error against the data set's own fused pose (not survey truth)."""
    p = T.geodetic_to_ned(*T.ecef_to_geodetic(z["pose_pos_ecef_m"]), *tr.origin)
    t = z["pose_t_s"]
    k = (t >= max(lo, tr.time[tr.located][0])) & (t <= hi)
    return np.linalg.norm(at(tr, t[k]) - p[k, :2], axis=1)


def pct(e):
    return np.percentile(e, [50, 90, 99])
