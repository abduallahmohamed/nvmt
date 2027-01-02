"""Stationary starts on GSDC 2021 using the local subset in sim.loaders.gsdc.

From book/code run
    python examples/stationary_review.py > examples/results/stationary-review.json

Use --root for another data directory. Only derived statistics are published.
"""
import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import field_review_gsdc as field
import nvmt
from sim.loaders import gsdc
from sim.schema import IMUSample


def select(t, speed, earliest, end):
    """First five consecutive slow solves followed by sustained driving within 40 s."""
    def consecutive(i, n):
        return i + n <= len(t) and np.all(np.diff(t[i:i+n]) <= 1.5)

    moving = [j for j in np.flatnonzero(speed > 3)
              if consecutive(j, 3) and np.all(speed[j:j+3] > 3)]
    for i in np.flatnonzero((t >= earliest) & (t + field.LENGTH <= end) & (speed <= .5)):
        if consecutive(i, 5) and np.all(speed[i:i+5] <= .5):
            for j in moving:
                if t[i+4] < t[j] <= t[i] + 40:
                    return float(t[i]), float(t[j])
    raise field.Unavailable("No qualifying stationary start followed by motion")


def prepare(imu, raw, receiver):
    t, speed = field.doppler(raw, receiver)
    begin = max(t[0], imu.t[0])
    stop = begin + field.CAL
    start, move = select(t, speed, stop, min(t[-1], imu.t[-1]))
    prior = (t >= begin) & (t < stop)
    if prior.sum() < 60:
        raise field.Unavailable("Fewer than 60 Doppler solves during alignment")
    use = (imu.t >= begin) & (imu.t < stop)
    fit = gsdc.estimate_device_to_frd(
        IMUSample(imu.t[use], imu.accel[use], imu.gyro[use], fs_hz=imu.fs_hz),
        t[prior], np.column_stack((speed[prior], np.zeros((prior.sum(), 2)))))
    rotation = fit["R_dev_to_frd"].T
    use = (imu.t >= start - .1) & (imu.t <= start + field.LENGTH)
    stream = dict(t=imu.t[use], accel=imu.accel[use] @ rotation, gyro=imu.gyro[use] @ rotation)
    rows = (raw["t"] >= start) & (raw["t"] <= start + field.LENGTH)
    return start, move, float(fit["corr_forward"]), stream, {k: v[rows] for k, v in raw.items()}


def score(tracks, truth, zero, start, move):
    """Horizontal SPAN error and moving course agreement at common reference epochs."""
    times = truth["t_gps_s"] - zero
    ok = (times >= start) & (times <= start + field.LENGTH) & np.isfinite(truth["ecef_m"]).all(1)
    for track in tracks.values():
        ok &= (times >= track.time[0]) & (times <= track.time[-1])
    if not ok.any():
        raise field.Unavailable("No common reference epochs")
    i = np.flatnonzero(ok)
    t, v = times[i], truth["speed_ms"][i]
    rotation = gsdc.ned_rotation(truth["lat_deg"][i[0]], truth["lon_deg"][i[0]])
    moving = (t >= move) & (v > 3)
    masks = dict(rest=(t < move) & (v <= .5), moving=moving, loss=(t >= move) & (t < move + 20))
    result = {}
    for name, track in tracks.items():
        xyz = gsdc.llh_to_ecef(track.lat, track.lon, track.alt)
        estimate = np.column_stack([np.interp(t, track.time, x) for x in xyz.T])
        error = np.linalg.norm(((estimate - truth["ecef_m"][i]) @ rotation.T)[:, :2], axis=1)
        scores = {k: field.metrics(error[m]) if m.any() else None for k, m in masks.items()}
        course = truth["course_deg"][i]
        good = moving & np.isfinite(course) & (course >= 0) & (course <= 360)
        yaw = np.interp(t, track.time, np.unwrap(track.heading_deg, period=360))
        diff = np.abs((yaw[good] - course[good] + 180) % 360 - 180)
        result[name] = dict(horizontal_m=scores, moving_course_deg=field.metrics(diff) if len(diff) else None)
    return dict(epochs={k: int(m.sum()) for k, m in masks.items()}, course_epochs=int(good.sum()),
                first_span_speed_ms=float(v[0]), errors=result)


def evaluate(ref, root):
    source = gsdc.load_gsdc_imu(root, ref)
    imu = field.continuous(source)
    zero = source.meta["t0_gps_s"]
    raw, receiver = field.observations(gsdc.load_gsdc_derived(root, ref), zero)
    start, move, corr, stream, obs = prepare(imu, raw, receiver)
    # Reuse the field experiment's half-open 20 s mask, starting at departure.
    reduced = field.restrict(obs, move - 20, 0)
    row = dict(start_gps_s=zero + start, movement_after_s=move - start, mount_correlation=corr,
               withheld_epochs=len(np.unique(obs["t"])) - len(np.unique(reduced["t"])),
               bias_columns=source.meta["bias_columns_present"], diagnostics={})
    tracks = {}
    for name, measurements in (("all_l1", obs), ("loss_20s", reduced)):
        try:
            tr = nvmt.run_tight(nvmt.IMU.preset("phone", axes="FRD"), stream, measurements)
        except nvmt.DataError as exc:
            return dict(row, failed=str(exc), failed_replay=name)
        row["diagnostics"][name] = tr.tight_diagnostics
        tracks[name] = tr
    return dict(row, **score(tracks, gsdc.load_gsdc_truth(root, ref), zero, start, move))


def trial(job):
    ref, root = job
    print(ref.key, file=sys.stderr, flush=True)
    try:
        return ref.key, evaluate(ref, root)
    except field.Unavailable as exc:
        return ref.key, dict(excluded=str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=2) as pool:
        records = dict(pool.map(trial, [(r, args.root) for r in gsdc.SUBSET]))
    code = Path(nvmt.__file__).parents[1]
    files = [Path(__file__), Path(field.__file__), Path(gsdc.__file__), code / "nvmt/tight.py", code / "sim/tight.py"]
    report = dict(version=nvmt.__version__, attribution=gsdc.ATTRIBUTION, records=records,
                  sha256={str(p.relative_to(code)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    report["protocol"] = (
        "GSDC 2021 previously studied trips. Phones on one vehicle share a trip. Longest continuous IMU "
        "interval with gaps up to 100 ms. Fit mounting on its first 120 s of overlap with GPS L1 Doppler. "
        "Select the first later 60 s window starting with five Doppler speeds at most 0.5 m/s followed "
        "within 40 s by three above 3 m/s. Adjacent solves within each run are at most 1.5 s apart. "
        "Movement begins at the first fast solve. Drop all observations for 20 s from that instant in "
        "the paired simulation, after baseline-based corrections. This models missing updates, not RF loss. "
        "First fix time is measured from a cropped IMU stream with up to 0.1 s lead, not receiver acquisition. "
        "Heading observed refers to initialization. Offline interpolated ECEF positions are scored against "
        "independent SPAN on common epochs. Rest uses pre-departure SPAN speeds at most 0.5 m/s. Moving "
        "uses later speeds above 3 m/s. Loss covers the same 20 s in both runs and overlaps moving. "
        "Course agreement is absolute wrapped heading minus SPAN course during motion, not direct yaw truth.")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
