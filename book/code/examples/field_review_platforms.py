"""Platform replays. Run from book/code after pip install pyulog==1.4.0.

    python examples/field_review_platforms.py --root /tmp/nvmt-field --fetch

Omit --fetch to reuse local files. PX4 Flight Review (CC BY 4.0),
https://logs.px4.io/browse . Carlevaris-Bianco, Ushani and Eustice,
University of Michigan North Campus Long-Term Vision and Lidar Dataset,
IJRR 2016, https://robots.engin.umich.edu/nclt/ . No logs redistributed.

Hardware integration only. No independent truth. The first 300 s of
NCLT compare Garmin-based tracking to a second receiver, with no antenna
lever correction. The drone and boat labels come from PX4 Flight Review.
Both boats remain below 2 m/s, so these logs do not test course alignment.
All four runs withhold GPS between 40 and 60 s after the first IMU row.
Compare with the same fixes in FixTracker and with holding the last position.
The robot's first outage begins before its receiver reports a reliable
course. Repeat it 100 and 200 s later in separate replays for context.
"""
import argparse
import hashlib
import json
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nvmt
from sim.tracker import geodetic_to_ned

NCLT = "2012-01-08_sen.tar.gz"
FILES = {
    NCLT: "13a0d43bd41402a38bbedf7d59e4ebf37bb304f535fdae3e69828dac0f12414c",
    "60f0a65f-fea3-46cc-b8db-23ac20adb24c.ulg": "91687f6888721f46a9507788a2d47f0ee8f2027c00e4556120003edece869f2b",
    "e84b87ab-2f59-477b-ab75-c3d04d42779b.ulg": "5463a4f802cca6e1fdc9dca12068adeb344105e5ed728bbf941d9cfedb6760d1",
    "a322fc06-7dc1-4329-8b18-561cb54aa415.ulg": "e87183a322382e4c53491f46019562e6c3f7adb8a1e91193ab3e0a472f415167",
}


def source(root, name, fetch):
    path = root / name
    if fetch and not path.exists():
        root.mkdir(exist_ok=True, parents=True)
        base = ("https://s3.us-east-2.amazonaws.com/nclt.perl.engin.umich.edu/sensor_data/"
                if name == NCLT else "https://cdn.logs.px4.io/")
        with urllib.request.urlopen(base + name, timeout=90) as resp:
            data = resp.read(125_000_001)
        if hashlib.sha256(data).hexdigest() != FILES[name]:
            raise ValueError(f"Unexpected file from {base}{name}")
        with path.open("xb") as out:
            out.write(data)
        if name != NCLT:
            time.sleep(6)
    if hashlib.sha256(path.read_bytes()).hexdigest() != FILES[name]:
        raise ValueError(f"Unexpected content in {path}")
    return path


def take(stream, k):
    return {name: v[k] for name, v in stream.items()}


def px4(path):
    from pyulog import ULog
    log = ULog(str(path))
    data = log.get_dataset("sensor_combined").data
    if np.any(data["accelerometer_timestamp_relative"]):
        raise ValueError("This example requires synchronized IMU channels")
    imu = dict(t=data["timestamp"] * 1e-6,
               accel=np.column_stack([data[f"accelerometer_m_s2[{i}]"] for i in range(3)]),
               gyro=np.column_stack([data[f"gyro_rad[{i}]"] for i in range(3)]))
    g = log.get_dataset("vehicle_gps_position").data
    # Older logs have zero sample stamps. Their receiver delay is unknown.
    sample = g["timestamp_sample"]
    sample_ok = bool(np.all(sample > 0))
    gps = dict(t=(sample if sample_ok else g["timestamp"]) * 1e-6,
               arrival=g["timestamp"] * 1e-6, lat=g["latitude_deg"], lon=g["longitude_deg"],
               alt=g["altitude_ellipsoid_m"], h_acc=g["eph"], v_acc=g["epv"],
               speed_acc=g["s_variance_m_s"],
               vel_ned=np.column_stack([g[f"vel_{x}_m_s"] for x in "ned"]))
    gps = take(gps, (g["fix_type"] >= 3) & (g["vel_ned_valid"] > 0))
    streams = dict(imu=imu, gps=gps)
    drone = log.initial_parameters["SYS_AUTOSTART"] == 4014
    if drone:
        p = log.get_dataset("vehicle_air_data").data
        streams["baro"] = dict(t=p["timestamp_sample"] * 1e-6, arrival=p["timestamp"] * 1e-6,
                               value=p["baro_pressure_pa"] / 100)
    return ("drone_gps_baro" if drone else "boat_gps"), streams, gps, dict(
        reference="withheld PX4 GPS", gps_sample_time_present=sample_ok,
        max_speed_ms=float(g["vel_m_s"].max()))


def robot(path):
    # Read a bounded prefix of each stream directly from the archive.
    with tarfile.open(path, "r:gz") as archive:
        def read(name, rows):
            with archive.extractfile("2012-01-08/" + name + ".csv") as f:
                return np.loadtxt(f, delimiter=",", max_rows=rows)
        g, a, w, ref = read("gps", 5000), read("ms25", 20000), read("wheels", 18000), read("gps_rtk", 3000)
    zero = a[0, 0]
    for x in (g, w, ref, a):
        x[:, 0] = (x[:, 0] - zero) * 1e-6
        if x[-1, 0] < 300:
            raise ValueError("CSV prefix too short")

    # Garmin typically sends matching 2D and 3D messages. Use the 3D fix only.
    def fixes(x):
        f = x[(x[:, 1] == 3) & (x[:, 0] <= 300)]
        return dict(t=f[:, 0], lat=np.degrees(f[:, 3]), lon=np.degrees(f[:, 4]), alt=f[:, 5])

    a, w = a[a[:, 0] <= 300], w[w[:, 0] <= 300]
    gps = fixes(g)
    use = g[(g[:, 1] == 3) & (g[:, 0] <= 300)]
    gps.update(speed=use[:, 7], course=use[:, 6])
    streams = dict(imu=dict(t=a[:, 0], accel=a[:, 4:7], gyro=a[:, 7:10]), gps=gps,
                   wheel=dict(t=w[:, 0], wheel=w[:, 1:3].mean(axis=1)))
    return "robot_gps_wheels", streams, fixes(ref), dict(
        reference="separate NovAtel receiver, 3D fix mode (no guarantee of RTK lock)")


def gps_only(cfg, g, when):
    """Run the default constant-velocity model at exactly the scored IMU instants."""
    tracker = nvmt.FixTracker(cfg.parts["gps"], platform=cfg.options["platform"])
    receipt = g.get("arrival", g["t"])
    order = np.argsort(receipt, kind="stable")
    j = 0
    xyz = []
    for t in when:
        while j < len(order) and receipt[order[j]] <= t:
            row = order[j]
            tracker.advance(receipt[row])
            tracker.add_gps(**{k: x[row] for k, x in g.items() if k != "arrival"})
            j += 1
        tracker.advance(t)
        if tracker.status == "waiting_gps":
            raise ValueError("GPS baseline not initialized")
        xyz.append(tracker.at(t)[0])
    return np.array(xyz), tracker.origin


def pair(track, ref, ix, k, cfg, gps):
    if not k.any() or not track.located[ix[k]].all():
        raise ValueError("Missing track at a scored timestamp")
    i = ix[k]
    cv, origin = gps_only(cfg, gps, track.time[i])

    def error(p, origin):
        target = geodetic_to_ned(ref["lat"][k], ref["lon"][k], ref["alt"][k], *origin)
        e = np.linalg.norm((p - target)[:, :2], axis=1)
        if not np.isfinite(e).all():
            raise ValueError("Non-finite horizontal disagreement")
        return dict(p50=round(float(np.median(e)), 3), p90=round(float(np.percentile(e, 90)), 3))

    return dict(comparisons=len(i), horizontal_disagreement_m=error(track.position_ned[i], track.origin),
                gps_only_disagreement_m=error(cv, origin))


def replay(setup, streams, ref, offset=40):
    # Both PX4 and NCLT body coordinates are forward-right-down.
    cfg = nvmt.Config.setup(setup, imu={"axes": "FRD"})
    start = streams["imu"]["t"][0] + offset
    stop = start + 20
    g = streams["gps"]
    retained = (g["t"] < start) | (g["t"] >= stop)
    cut = dict(streams, gps=take(g, retained))
    track = nvmt.run(cfg, **cut)
    t = ref["t"]
    # Last state known at the reference timestamp. No post-outage interpolation.
    ix = np.searchsorted(track.time, t, side="right") - 1
    k = (t >= start) & (t < stop) & (ix >= 0) & (t <= track.time[-1])
    gap = pair(track, ref, ix, k, cfg, cut["gps"])
    observed = None
    if setup == "robot_gps_wheels" and offset == 40:
        # Score after warm-up and exclude the first 2 s of GPS recovery.
        fresh = (t >= 5) & ((t < start) | (t >= stop + 2)) & (t <= track.time[-1])
        fresh &= track.gps_age_s[ix] <= 1.5
        observed = pair(track, ref, ix, fresh, cfg, cut["gps"])
    target = geodetic_to_ned(ref["lat"][k], ref["lon"][k], ref["alt"][k], *track.origin)
    last = np.flatnonzero((g["t"] < start) & (g.get("arrival", g["t"]) < start))[-1]
    held = geodetic_to_ned(g["lat"][last], g["lon"][last], g["alt"][last], *track.origin)
    still = np.linalg.norm((held - target)[:, :2], axis=1)
    if not np.isfinite(still).all():
        raise ValueError("Non-finite horizontal disagreement")
    return dict(setup=setup, duration_s=round(float(np.ptp(streams["imu"]["t"])), 2),
                gap_start_s=offset, heading_std_at_gap_deg=round(float(track.heading_std_deg[np.searchsorted(track.time, start) - 1]), 2),
                input_rows={k: len(v["t"]) for k, v in cut.items()}, output_rows=len(track.time),
                withheld=int((~retained).sum()), flags=track.flag_counts,
                held_last_fix_p90_m=round(float(np.percentile(still, 90)), 3),
                observed=observed, **gap)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--file", choices=FILES)
    args = p.parse_args()
    results = dict(version=nvmt.__version__, gap_s=[40, 60],
                   notes="Reference disagreement only, no independent truth. Same GPS input for FixTracker "
                   "and the full setup. Compare at the last IMU sample at or before each reference time. "
                   "NCLT observed fixes have GPS age <=1.5 s outside the gap, first 5 s and 2 s recovery. "
                   "Additional robot gaps are exploratory reruns on the same segment. "
                   "PX4 boat labels are from the log metadata. Neither boat reached the 2 m/s course threshold.",
                   attribution="PX4 Flight Review (CC BY 4.0), Michigan NCLT (Carlevaris-Bianco et al. 2016)",
                   records={})
    pkg = Path(nvmt.__file__).parent
    paths = [Path(__file__)] + [pkg / f"{n}.py" for n in ("files", "tracker", "engine", "points", "windows")]
    results["sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    for name in FILES:
        if args.file and name != args.file:
            continue
        path = source(args.root, name, args.fetch)
        setup, streams, reference, details = robot(path) if name == NCLT else px4(path)
        results["records"][name] = dict(**details, **replay(setup, streams, reference))
        if name == NCLT:
            results["records"][name]["additional_gaps"] = [
                replay(setup, streams, reference, offset) for offset in (140, 240)]
        print(name, results["records"][name], file=sys.stderr, flush=True)
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
