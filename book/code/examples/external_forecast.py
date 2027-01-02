"""Forecast on two PedROAM routes and two participants outside model development.

Use the same two recording ZIPs, in the same order, as pedestrian_review.py.
PYTHONPATH=. python examples/external_forecast.py light.zip harsh.zip
"""
import json
import sys
import zipfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import nvmt
import forecast_review as F
import pedestrian_review as P


def supported(times, endpoints):
    """Reject predictions spanning missing reference rows at any endpoint."""
    ix = np.searchsorted(times, endpoints)
    if np.any(ix == 0) or np.any(ix >= len(times)):
        return False
    return bool(np.all(times[ix] - times[ix - 1] < 1.2))


def evaluate(job):
    import torch
    torch.set_num_threads(1)
    name, path, subject = job
    imu, gps, truth = P.read(path, subject)
    # Reconstruct only the acceleration stream without lookahead. Sensor
    # Logger normally interpolates both ends of each accelerometer interval.
    with zipfile.ZipFile(path) as z:
        def rows(key):
            with z.open(f"phones/{subject}/sensorlogger/{key}.csv") as f:
                if f.readline().strip() != b"time,seconds_elapsed,z,y,x":
                    raise ValueError("Unexpected columns")
                return np.loadtxt(f, delimiter=",", usecols=(0, 4, 3, 2))
        acc, gyro = rows("TotalAcceleration"), rows("Gyroscope")
    ta, i = np.unique(acc[:, 0] / 1e9, return_index=True)
    tg, j = np.unique(gyro[:, 0] / 1e9, return_index=True)
    inside = (tg >= ta[0]) & (tg <= ta[-1])
    np.testing.assert_allclose(tg[inside] - tg[inside][0], imu["t"], atol=1e-6, rtol=0)
    imu["accel"] = acc[i[np.searchsorted(ta, tg[inside], "right") - 1], 1:]
    tr = nvmt.Config.setup("walk_gps").tracker()
    epochs, forecasts = [], {m: [] for m in F.MODELS}
    target, skipped = 30., 0

    def launch(tracker):
        nonlocal target, skipped
        if tracker.engine is None or tracker.engine.state.t < target:
            return
        now = tracker.engine.state.t
        target += 5.
        if not supported(truth[:, 0], now + F.HORIZONS):
            skipped += 1
            return
        for model, pos in F.predict_all(tracker).items():
            forecasts[model].append(pos)
        epochs.append(now)

    F.feed(tr, dict(imu=imu, gps=gps), each=launch)
    ref = P.B.geodetic_to_ned(*truth[:, 1:].T, *tr.origin)[:, :2]
    return name, dict(n=len(epochs), skipped_reference=skipped, epochs_s=epochs,
                      errors=F.score(truth[:, 0], ref, epochs, forecasts))


if __name__ == "__main__":
    light, harsh = sys.argv[1:]
    jobs = [(f"{session}/{subject}", path, subject) for session, path in
            (("0422-AM2-2026", light), ("0423-PM-2026", harsh)) for subject in ("P02", "P04")]
    with ProcessPoolExecutor(max_workers=2) as pool:
        routes = dict(pool.map(evaluate, jobs))
    summary = {m: {str(h): float(np.median([r["errors"][m][str(h)]["p90_m"] for r in routes.values()]))
                   for h in F.HORIZONS} for m in F.MODELS}
    data = dict(version=nvmt.__version__, head_sha256=F.digest(F.HEAD), routes=routes,
                median_route_p90_m=summary, source="PedROAM, https://github.com/IPNL-POLYU/PedROAM-Dataset",
                notes="System location and phone IMU. Interpolated board positions, no lever-arm correction. "
                "Continuous replay. No accelerometer lookahead. Timestamped samples assumed available immediately.")
    Path(__file__).with_name("results").joinpath("external-forecast.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(summary)
