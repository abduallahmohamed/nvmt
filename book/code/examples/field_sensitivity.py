"""Exploratory pressure and initial heading ablations on one PX4 quadrotor.

From book/code, install pyulog==1.4.0 and run

    python examples/field_sensitivity.py --root /tmp/nvmt-field --fetch

Omit --fetch to use a cached log. Source is PX4 Flight Review (CC BY 4.0),
https://logs.px4.io/plot_app?log=60f0a65f-fea3-46cc-b8db-23ac20adb24c .
Withheld fixes measure disagreement with this receiver. They do not establish
absolute accuracy. The separate full-log pressure check never feeds the filter.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

import field_review_platforms as platforms
import nvmt
from sim.baro import pressure_to_height_m

LOG = "60f0a65f-fea3-46cc-b8db-23ac20adb24c.ulg"
SETUP = "drone_gps_baro"


def inputs(streams, start, stop, pressure):
    """Crop by measurement time. Preserve original delayed receipt stamps."""
    imu, gps, baro = (streams[key] for key in ("imu", "gps", "baro"))
    cut = dict(imu=platforms.take(imu, imu["t"] < stop),
               gps=platforms.take(gps, gps["t"] < start))
    t = baro["t"]
    if pressure != "none":
        mask = {"all": t < stop, "before_only": t < start,
                "gap_only": (t >= start) & (t < stop)}[pressure]
        cut["baro"] = platforms.take(baro, mask)
    return cut


def pressure_check(streams, noise_m):
    """Compare relative heights offline. A constant datum offset cancels."""
    gps, baro = streams["gps"], streams["baro"]
    t0 = streams["imu"]["t"][0]
    bt = baro["t"]
    if not np.all(np.diff(bt) > 0) or not np.all(np.diff(gps["t"]) > 0):
        raise ValueError("Expected strictly increasing timestamps")
    # Do not bridge pressure dropouts or extrapolate beyond the log.
    j = np.searchsorted(bt, gps["t"]).clip(1, len(bt) - 1)
    k = ((gps["t"] >= bt[0]) & (gps["t"] <= bt[-1]) & (bt[j] - bt[j - 1] <= 1))
    if not k.any():
        raise ValueError("No paired pressure and GPS samples")
    t = gps["t"][k] - t0
    z = pressure_to_height_m(np.asarray(baro["value"], float) * 100)
    delta = np.interp(gps["t"][k], bt, z) - gps["alt"][k]
    change = delta - delta[0]
    sigma = np.asarray(gps["v_acc"][k], float)
    if not np.all(np.isfinite(change) & np.isfinite(sigma) & (sigma > 0)):
        raise ValueError("Invalid height or vertical accuracy")
    limit = 3 * np.sqrt(sigma[0]**2 + sigma**2 + 2 * noise_m**2)
    high = np.flatnonzero(np.abs(change) > limit)
    spans = []
    for run in np.split(high, np.flatnonzero((np.diff(high) > 1) | (np.diff(t[high]) > 1)) + 1):
        if len(run) and t[run[-1]] - t[run[0]] >= 5:
            spans.append([round(float(t[i]), 3) for i in (run[0], run[-1])])
    peak = np.argmax(np.abs(change))
    return dict(method="Full log, offline only. Interpolate ISA pressure height at GPS measurement "
                "times, subtract GPS ellipsoid height, then subtract the first paired difference. "
                "Flag absolute changes exceeding three times the quadrature sum of first and "
                "current GPS vertical accuracy and two pressure noise terms for at least 5 s "
                "with no sample gap over 1 s. This heuristic ignores time correlation.",
                pairs=len(t), pressure_noise_m=noise_m,
                peak_abs_change_m=round(float(abs(change[peak])), 3),
                peak_time_s=round(float(t[peak]), 3), flagged_intervals_s=spans,
                warning=("Persistent vertical disagreement. Check pressure exposure, datum drift, "
                         "timing and receiver quality before relying on altitude aiding. Neither "
                         "sensor identifies the cause on its own." if spans else None))


def replay(streams, offset):
    start = streams["imu"]["t"][0] + offset
    stop = start + 20
    ref = streams["gps"]
    k = (ref["t"] >= start) & (ref["t"] < stop)
    cases = [(h, p) for h in ("auto", "unknown") for p in ("all", "none")]
    if offset == 40:
        cases.extend([("auto", "before_only"), ("auto", "gap_only")])
    results = []
    baseline = stamps = None
    for heading, pressure in cases:
        cut = inputs(streams, start, stop, pressure)
        cfg = nvmt.Config.setup(SETUP, imu={"axes": "FRD"}, stages={"start_heading": heading})
        track = nvmt.run(cfg, **cut)
        ix = np.searchsorted(track.time, ref["t"], side="right") - 1
        if (ix[k] < 0).any() or (ref["t"][k] > track.time[-1]).any():
            raise ValueError("Missing IMU coverage")
        score = platforms.pair(track, ref, ix, k, cfg, cut["gps"])
        cv = score["gps_only_disagreement_m"]
        if baseline is None:
            baseline, stamps = cv, track.time[ix[k]]
        elif cv != baseline or not np.array_equal(stamps, track.time[ix[k]]):
            raise ValueError("Inconsistent GPS baseline or scoring times")
        i = np.searchsorted(track.time, start) - 1
        results.append(dict(start_heading=heading, pressure=pressure,
                            heading_std_at_gap_deg=round(float(track.heading_std_deg[i]), 2),
                            horizontal_disagreement_m=score["horizontal_disagreement_m"]))
        print(offset, heading, pressure, results[-1]["horizontal_disagreement_m"], file=sys.stderr, flush=True)
    return dict(gap_s=[offset, offset + 20], comparisons=int(k.sum()),
                gps_only_disagreement_m=baseline, cases=results)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    path = platforms.source(args.root, LOG, args.fetch)
    setup, streams, _, _ = platforms.px4(path)
    if setup != SETUP:
        raise ValueError("Expected quadrotor with pressure")
    pkg = Path(nvmt.__file__).parent
    files = [Path(__file__), Path(platforms.__file__), path]
    files.extend(pkg / f"{name}.py" for name in ("files", "tracker", "engine", "points", "windows"))
    report = dict(version=nvmt.__version__, setup=setup, attribution="PX4 Flight Review (CC BY 4.0)",
                  sha256={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
                  notes="Exploratory repeats on one quadrotor log. Times in seconds from first IMU. "
                  "Each replay starts from the beginning. Withhold GPS by measurement time from "
                  "gap start through the end of replay. Score horizontal disagreement with those "
                  "fixes at the last IMU sample at or before each fix. FixTracker uses identical "
                  "retained GPS and scoring times. Pressure modes use measurement times. No "
                  "independent truth and no default tuning recommendations from this flight.",
                  replays=[replay(streams, offset) for offset in (40, 80, 140)],
                  pressure_check=pressure_check(streams, nvmt.Config.setup(SETUP).parts["baro"].noise_m))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
