"""How good is each setup on real recordings? Writes examples/results/benchmark.json.

    python examples/benchmark.py            # all of it, about 5 minutes
    python examples/benchmark.py --quick    # a part, printed only

It needs the book's data folder (book/figures/data), and for the attitude part the BROAD files
that the book's Chapter 4 downloads; a part whose data is missing is left out and named.

Rules: every setup runs as shipped, with only the sensor's axes and data sheet changed.
Nothing was tuned on these numbers; `notes` in the result names the recordings that earlier
tuning DID see. Errors are percentiles over time, lower is better."""
import argparse
import datetime
import json
import platform
import sys
from pathlib import Path

import numpy as np

import nvmt
from nvmt.tracker import angles_deg
from sim.heading import walk_interval_s
from sim.loaders.broad import TRIALS, broad_cache_dir, load_broad_trial
from sim.tracker import align_trajectory_2d, ecef_to_geodetic, geodetic_to_ned, ned_to_geodetic

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "figures" / "data"
OUT = HERE / "results" / "benchmark.json"
WALKS = {"S1/TEST_01": "06_uliss_track_real", "S1/TEST_02": "07_route_S1_T02_real",
         "S1/TEST_03": "07_route_S1_T03_real", "S2/TEST_04": "07_route_S2_T04_real",
         "S2/TEST_05": "07_route_S2_T05_real", "S2/TEST_06": "07_uliss_route_real"}
XSENS = {"imu": {"preset": "industrial", "axes": "FLU"}}
NOTES = {
    "changed after seeing results": "Four faults were found by running these recordings and then fixed at the cause; no "
        "number was fitted: an attitude uncertainty that blew up under fast turning (S1/TEST_01), gap-aid windows that "
        "bent an unknown heading (S1/TEST_01), wheel speed losing the ends of each second (07 drive), and the turn of "
        "a step taken from its last sample instead of the mean of both ends (BROAD 21, thinned). A fifth, the heading "
        "believed before anything had moved, was found in simulation and changed drive D20180727_060357_S04 most.",
    "walks": "Against a separate foot-mounted route (2-D, about 0.1 % of the distance), turned and shifted onto "
             "the track once. Walking part only. S1/TEST_01 and S2/TEST_06 were used in the book to choose the "
             "filter noise; S1/TEST_03 to choose GAP_AID_VARIANCE; the learned model was trained on S1/TEST_01 and "
             "TEST_02.",
    "cars": "Against comma2k19's own fused pose, which used the same GPS: not survey truth. One car, one driver. "
            "Gap: GPS removed from 20 s to 50 s; the last 10 s have GPS again. The 04 and 07 caches are two of the "
            "22 drives at their full 100 Hz. The book chose the car's filter noise on the 04 drive, and wheel scale "
            "and lag on other drives of this car. Wheel speed exists here for ONE drive only.",
    "orientation": "Against optical truth, during BROAD's own movement phase. The constant difference between the "
                   "optical frame and magnetic North is taken out, as the book does. 9 axes online: from the moment "
                   "the compass offset has settled (settled_s after the start; null: it never did). The book's "
                   "filters were tuned on 01, 06, 15, 19, 21 (and 10, not here).",
    "barometer": "NO height truth exists for this walk. Shown: horizontal error, which must not change, and how "
                 "much the height moves from second to second. Whether the height is right is unknown.",
}


def pct(e, q=(50, 90, 99)):
    return {f"p{a}": round(float(np.percentile(e, a)), 3) for a in q}


# ------------------------------------------------------------------------------- walks
def walk(name):
    """(imu, gps, foot (t, x, y)) of one ULISS cache."""
    z = np.load(DATA / f"{name}.npz", allow_pickle=True)
    lat, lon, alt = ned_to_geodetic(z["gnss_pos_ned_m"], *z["anchor_lat_lon_h"])
    s = z["gnss_pos_std_m"]
    return ({"t": z["imu_t_s"], "gyro": z["imu_gyro_rads"], "accel": z["imu_accel_ms2"]},
            {"t": z["gnss_t_s"], "lat": lat, "lon": lon, "alt": alt, "h_acc": s[:, 0], "v_acc": s[:, 2],
             "speed_acc": z["gnss_vel_std_ms"], "vel_ned": z["gnss_vel_ned_ms"]},
            np.c_[z["foot_t_s"], z["foot_x_m"], z["foot_y_m"]])


def at(track, t):
    ok = track.located
    return np.stack([np.interp(t, track.time[ok], track.position_ned[ok, i]) for i in (0, 1)], 1)


def walk_error(track, foot):
    est = at(track, foot[:, 0])
    e = np.linalg.norm(est - align_trajectory_2d(foot[:, 1:], est), axis=1)
    a, b = walk_interval_s(foot[:, 0], foot[:, 1:])
    return e[(foot[:, 0] >= a) & (foot[:, 0] <= b)]


def walks(names):
    out = {}
    for n in names:
        imu, gps, foot = walk(WALKS[n])
        out[n] = {}
        for setup, change in (("walk_gps", {}), ("low_power", {})):
            c = nvmt.Config.setup(setup, **XSENS, **change)
            i, g = imu, gps
            if setup == "low_power":                        # 25 Hz, GPS 3 s in every 10 s, 0.7 s late
                i = {k: v[::2] for k, v in imu.items()}
                keep = (gps["t"] % 10) < 3
                g = {k: v[keep] for k, v in gps.items()}
                g["arrival"] = g["t"] + 0.7
            out[n][setup] = pct(walk_error(nvmt.run(c, imu=i, gps=g), foot))
        c = nvmt.Config.setup("walk_gps", stages={"fusion": "position_only"})
        out[n]["no IMU, constant velocity"] = pct(walk_error(nvmt.run(c, gps=gps, output_hz=10), foot))
    return out


# -------------------------------------------------------------------------------- cars
def drives():
    """{name: arrays} of every comma2k19 drive in the book's data folder."""
    z = np.load(DATA / "09p_comma2k19_routes_real.npz", allow_pickle=True)
    out = {str(k): {f: z[f"{k}__{f}"] for f in (
        "imu_t_s", "imu_gyro_rads", "imu_accel_ms2", "gnss_t_s", "gnss_lat_deg", "gnss_lon_deg",
        "gnss_alt_m", "gnss_speed_ms", "gnss_bearing_deg", "pose_t_s", "pose_pos_ecef_m")}
        for k in z["segment_tokens"]}
    out["04 cache, 100 Hz"] = dict(np.load(DATA / "04_comma2k19_vehicle_seg_real.npz", allow_pickle=True))
    out["07 cache, 100 Hz, wheels"] = dict(np.load(DATA / "07_comma2k19_can_real.npz", allow_pickle=True))
    return out


def drive_error(track, z, lo=0.0, hi=np.inf):
    p = geodetic_to_ned(*ecef_to_geodetic(z["pose_pos_ecef_m"]), *track.origin)
    t = z["pose_t_s"]
    k = (t >= max(lo, track.time[track.located][0])) & (t <= hi)
    return np.linalg.norm(at(track, t[k]) - p[k, :2], axis=1)


def car_streams(z):
    return ({"t": z["imu_t_s"], "gyro": z["imu_gyro_rads"], "accel": z["imu_accel_ms2"]},
            {"t": z["gnss_t_s"], "lat": z["gnss_lat_deg"], "lon": z["gnss_lon_deg"], "alt": z["gnss_alt_m"],
             "speed": z["gnss_speed_ms"], "course": z["gnss_bearing_deg"]})


def cars(names):
    out, every = {}, drives()
    for n in names or every:
        z = every[n]
        imu, gps = car_streams(z)
        keep = (gps["t"] < 20) | (gps["t"] > 50)
        cut = {k: v[keep] for k, v in gps.items()}
        runs = {"car_gps": (nvmt.Config.setup("car_gps"), dict(imu=imu)),
                "no IMU, constant velocity": (nvmt.Config.setup("car_gps", stages={"fusion": "position_only"}),
                                              dict(output_hz=10))}
        if "can_t_s" in z:
            wheel = {"t": z["can_t_s"], "wheel": z["can_speed_ms"]}
            runs["car_gps_wheels"] = (nvmt.Config.setup("car_gps_wheels"), dict(imu=imu, wheel=wheel))
        out[n] = {}
        for label, (cfg, more) in runs.items():
            tr = nvmt.run(cfg, gps=cut, **more)
            i = min(np.searchsorted(tr.time, 49.5), len(tr) - 1)
            out[n][label] = {"gps": pct(drive_error(nvmt.run(cfg, gps=gps, **more), z)),
                             "gap_30s": {**pct(drive_error(tr, z, 20, 50)),
                                         "stated_at_end": round(float(np.hypot(*tr.position_std_m[i, :2])), 1)}}
    return out


# ------------------------------------------------------------------------- orientation
BOOK_SETS = {"undisturbed": ("01", "02", "03", "06", "07", "10", "11", "15", "16", "19", "20", "21", "22"),
             "disturbed": ("28", "29", "30", "31", "32", "34", "36", "37", "39")}


def book_rmse(trial, method):
    """The book's printed benchmark for this recording: total, heading, tilt RMSE, deg; or None."""
    z = np.load(DATA / "03_benchmark.npz", allow_pickle=True)
    for kind, ids in BOOK_SETS.items():
        if trial[:2] in ids:
            return {k: round(float(z[f"{method}__{kind}__per_trial_{f}_rmse"][ids.index(trial[:2])]), 2)
                    for k, f in (("heading", "heading"), ("tilt", "incl"))}
    return None


def attitude_errors(track, s, settled=0.0):
    """(heading error, tilt error) in deg at the scored samples, split as BROAD does."""
    from sim.attitude import rotmat
    q, move = s.truth["opt_quat_wxyz"], np.asarray(s.truth["movement"], bool)
    t = np.arange(len(q)) / s.fs_hz
    k = np.flatnonzero(move & np.isfinite(q).all(1) & (t >= max(settled, track.time[0])) & (t <= track.time[-1]))
    k = k[np.isfinite(track.heading_deg[np.minimum(np.searchsorted(track.time, t[k]), len(track) - 1)])]
    to_ned, body = np.array([[0.0, 1, 0], [1, 0, 0], [0, 0, -1]]), np.diag([1.0, -1, -1])
    i = np.minimum(np.searchsorted(track.time, t[k] - 1e-9), len(track) - 1)
    r, p, h = (np.radians(x[i]) for x in (track.roll_deg, track.pitch_deg, track.heading_deg))
    c, sn = np.cos, np.sin
    est = np.empty((len(k), 3, 3))
    est[:, 0] = np.c_[c(p) * c(h), sn(r) * sn(p) * c(h) - c(r) * sn(h), c(r) * sn(p) * c(h) + sn(r) * sn(h)]
    est[:, 1] = np.c_[c(p) * sn(h), sn(r) * sn(p) * sn(h) + c(r) * c(h), c(r) * sn(p) * sn(h) - sn(r) * c(h)]
    est[:, 2] = np.c_[-sn(p), sn(r) * c(p), c(r) * c(p)]
    true = np.stack([to_ned @ rotmat(x) @ body for x in q[k]])
    D = est @ true.transpose(0, 2, 1)
    turn = np.arctan2(D[:, 1, 0] - D[:, 0, 1], D[:, 0, 0] + D[:, 1, 1])
    turn = turn - np.angle(np.mean(np.exp(1j * turn)))
    tilt = np.degrees(np.arccos(np.clip(D[:, 2, 2], -1, 1)))
    std = track.heading_drift_deg[i]
    return np.abs(np.degrees((turn + np.pi) % (2 * np.pi) - np.pi)), tilt, std


def orientation(trials, filters=("madgwick",)):
    out = {}
    for trial in trials:
        s = load_broad_trial(trial, auto_fetch=False)
        t = np.arange(len(s.gyro)) / s.fs_hz
        imu, mag = {"t": t, "gyro": s.gyro, "accel": s.accel}, {"t": t, "xyz": s.mag}
        row = {}
        for f in filters:
            tag = "" if f == "madgwick" else f" {f}"
            for label, setup, stages, m in (
                    ("9 axes, fixed" + tag, "orientation_9axis", {"mag_calibration": "fixed"}, mag),
                    ("9 axes, online" + tag, "orientation_9axis", {}, mag),
                    ("6 axes" + tag, "orientation_6axis", {}, None)):
                c = nvmt.Config.setup(setup, stages={**stages, "attitude": f})
                tr = nvmt.run(c, imu=imu, mag=m)
                online = tr.tracker.hard_iron
                row[label] = {}
                if online is not None:
                    at_s = online.settled_at
                    row[label]["settled_s"] = None if at_s is None else round(float(at_s), 1)
                    if at_s is None:
                        continue
                h, tilt, std = attitude_errors(tr, s, 0.0 if online is None else online.settled_at + 1.0)
                row[label].update(
                    heading={**pct(h, (50, 90)), "max": round(float(h.max()), 1), "rmse": round(float(np.sqrt(np.mean(h ** 2))), 2)},
                    tilt={**pct(tilt, (50, 90)), "max": round(float(tilt.max()), 1),
                          "rmse": round(float(np.sqrt(np.mean(tilt ** 2))), 2)},
                    inside_2_sigma=round(float(np.mean(h < 2 * std)), 2))
        row["book, 9 axes, Madgwick, RMSE"] = book_rmse(trial, "Gradient_Madgwick")
        row["book, 6 axes, Madgwick, RMSE"] = book_rmse(trial, "Gradient_Madgwick_6D")
        row["book, 9 axes, VQF, RMSE"] = book_rmse(trial, "VQF")
        row["disturbed"] = "disturbed" in trial and "undisturbed" not in trial
        out[trial] = row
    return out


# --------------------------------------------------------------------------- barometer
def barometer():
    imu, gps, foot = walk(WALKS["S1/TEST_01"])
    z = np.load(DATA / "06_baro_real.npz", allow_pickle=True)
    baro = {"t": z["t_s"], "value": z["pressure_pa"] / 100.0}
    out = {}
    for setup, more in (("walk_gps", {}), ("walk_gps_baro", {"baro": baro})):
        tr = nvmt.run(nvmt.Config.setup(setup, **XSENS), imu=imu, gps=gps, output_hz=1, **more)
        ok = tr.located
        out[setup] = {"horizontal": pct(walk_error(tr, foot)),
                      "height_change_per_s_rms_m": round(float(np.sqrt(np.mean(np.diff(tr.alt[ok]) ** 2))), 3),
                      "stated_height_error_m": round(float(np.median(tr.position_std_m[ok, 2])), 2)}
    return out


def cached_trials():
    have = {p.stem for p in broad_cache_dir().glob("*.mat")}
    return [t for t in TRIALS if t in have]


def summary(r):
    """Medians over the recordings of each group: what the docs table shows."""
    out = {}
    mid = lambda xs: round(float(np.median(xs)), 2)                              # noqa: E731
    for setup in ("walk_gps", "low_power", "no IMU, constant velocity"):
        rows = [x[setup] for x in r.get("walks", {}).values()]
        if rows:
            out[f"walks, {setup}"] = {"n": len(rows), **{k: mid([x[k] for x in rows]) for k in rows[0]},
                                      "worst_p90": max(x["p90"] for x in rows)}
    for setup in ("car_gps", "no IMU, constant velocity", "car_gps_wheels"):
        for case in ("gps", "gap_30s"):
            names = [k for k in r.get("cars", {}) if "cache" not in k or setup == "car_gps_wheels"]
            rows = [r["cars"][k][setup][case] for k in names if setup in r["cars"][k]]
            if rows:
                out[f"cars, {setup}, {case}"] = {"n": len(rows), **{k: mid([x[k] for x in rows]) for k in (
                    "p50", "p90", "p99")}, "worst_p90": max(x["p90"] for x in rows)}
    for bad in (False, True):
        for label in ("9 axes, fixed", "9 axes, online", "6 axes"):
            rows = [x[label] for x in r.get("orientation", {}).values() if x["disturbed"] == bad and label in x]
            done = [x for x in rows if "tilt" in x]
            if done:
                out[f"orientation, {label}, {'disturbed' if bad else 'undisturbed'}"] = {
                    "n": len(done), "of": len(rows),
                    **{f"{a}_{q}": mid([x[a][q] for x in done]) for a in ("heading", "tilt") for q in ("p50", "p90")},
                    "heading_max": max(x["heading"]["max"] for x in done)}
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quick", action="store_true", help="a few recordings, printed only")
    a = p.parse_args(argv)
    r = {"made_by": "examples/benchmark.py", "nvmt": nvmt.__version__, "date": str(datetime.date.today()),
         "python": platform.python_version(), "units": "m, deg, s", "notes": NOTES, "left_out": []}
    if DATA.is_dir():
        r["walks"] = walks(["S2/TEST_06"] if a.quick else WALKS)
        r["cars"] = cars(["07 cache, 100 Hz, wheels"] if a.quick else None)
        if not a.quick:
            r["barometer"] = barometer()
    else:
        r["left_out"].append("walks, cars, barometer: the book's data folder is not here")
    trials = [t for t in cached_trials() if not a.quick or t[:2] in ("21",)]
    if trials and DATA.is_dir():
        r["orientation"] = orientation(trials)
    else:
        r["left_out"].append("orientation: no BROAD files in " + str(broad_cache_dir()))
    r["summary"] = summary(r)
    for k, v in r["summary"].items():
        print(f"{k:<46}", "  ".join(f"{a} {b}" for a, b in v.items()))
    for x in r["left_out"]:
        print("left out:", x)
    if not a.quick:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
        print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
