"""PedROAM external walking evaluation. Download the recording ZIPs from
https://github.com/IPNL-POLYU/PedROAM-Dataset for 0422-AM2-2026 and 0423-PM-2026.
Run PYTHONPATH=. python examples/pedestrian_review.py light.zip harsh.zip
No source files or coordinates are redistributed.
"""
import csv
import io
import json
import sys
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import nvmt
import benchmark as B


def read(path, subject):
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        for name in ("TotalAcceleration", "Gyroscope", "Location", "Metadata"):
            fn = name + ".csv"
            Path(tmp, fn).write_bytes(z.read(f"phones/{subject}/sensorlogger/{fn}"))
        streams = nvmt.load_sensor_logger(tmp)
        gt = csv.DictReader(io.StringIO(z.read(f"reference/{subject}/trajectory-gt.csv").decode("utf-8-sig")))
        truth = np.array([[float(row[k]) for k in ("observation_utc_seconds", "gt_latitude", "gt_longitude",
                                                    "gt_height")] for row in gt if row["gt_valid"].lower() == "true"])
    imu, gps = streams["imu"], streams["gps"]
    start = imu["t"][0]
    for x in (imu, gps):
        x["t"] -= start
    truth[:, 0] -= start
    return imu, gps, truth


def metrics(error, std, mask):
    e, s = error[mask], std[mask]
    if not len(e) or not np.isfinite(e).all() or not np.isfinite(s).all():
        raise ValueError("Missing or invalid score")
    r = np.linalg.norm(e, axis=1)
    return dict(n=len(e), p50_m=float(np.median(r)), p90_m=float(np.percentile(r, 90)),
                max_m=float(r.max()), coverage=float(np.mean(np.abs(e) <= 1.96 * s)))


def gap(t):
    return (t % 120 >= 60) & (t % 120 < 90)


def run(job):
    label, path, subject = job
    imu, gps, truth = read(path, subject)
    t = truth[:, 0]
    gps = {k: v[~gap(gps["t"])] for k, v in gps.items()}
    tracks = dict(walk=nvmt.run("walk_gps", imu=imu, gps=gps),
                  location_only=nvmt.run(B.gps_only("walk_gps"), gps=gps, output_hz=20))
    if not all(x.located.any() for x in tracks.values()):
        return label, {"failed_start": True}
    ok = B.common(tracks.values(), t) & np.isfinite(truth).all(1)
    result = {"valid_reference_rows": len(t), "scored": int(ok.sum())}
    for name, tr in tracks.items():
        ref = B.geodetic_to_ned(*truth[:, 1:].T, *tr.origin)[:, :2]
        p, s = B.known_at(tr, t)
        result[name] = dict(first_position_s=float(tr.time[tr.located][0]),
                            missing=metrics(p - ref, s, ok & gap(t)),
                            available=metrics(p - ref, s, ok & ~gap(t)))
    return label, result


if __name__ == "__main__":
    light, harsh = sys.argv[1:]
    jobs = [(f"{session}/{subject}", path, subject) for session, path in
            (("0422-AM2-2026", light), ("0423-PM-2026", harsh)) for subject in ("P02", "P04")]
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(run, jobs))
    report = dict(version=nvmt.__version__, sessions=results,
                  source="PedROAM, https://github.com/IPNL-POLYU/PedROAM-Dataset",
                  notes="Pixel 10 Pro system Location, not raw GNSS. Back-mounted board truth with no lever-arm "
                  "correction. Withhold [60,90) seconds every 120 s. Coverage is per axis at 1.96 sigma. "
                  "Offline IMU interpolation. The two participants share each route.")
    (B.OUT.parent / "pedestrian-review.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
