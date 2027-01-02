"""Offline raw GPS field check, from book/code: python examples/field_review_gsdc.py > /tmp/gsdc.json

Use the book's local GSDC-2021 subset (sim.loaders.gsdc.fetch_gsdc_subset).
Use explicit --root to choose the data location. See sim/loaders/gsdc.py for data terms and citation.
The SPAN reference is a separate receiver on the same vehicle. Each phone
is a repeated measurement, not another independent drive. This is an
offline integration check on previously studied data, not a holdout.

Use GPS L1 alone to match the tracker's one receiver clock. The loader
uses the competition baseline for Earth rotation and elevation, never
the reference. A restricted replay removes observations AFTER those
corrections, so this is a measurement ablation, not real satellite loss.
The all-signal competition baseline is context, not an equal-input test.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nvmt
from sim.loaders import gsdc
from sim.schema import IMUSample

CAL, LENGTH = 120, 60


class Unavailable(ValueError):
    """A trace does not meet the predetermined inclusion rules."""


def continuous(imu):
    if imu is None:
        raise Unavailable("No IMU")
    # Stable timestamp ordering and first sample for ties.
    t, ix = np.unique(imu.t, return_index=True)
    runs = np.split(np.arange(len(t)), np.flatnonzero(np.diff(t) > .1) + 1)
    j = max(runs, key=lambda r: t[r[-1]] - t[r[0]])
    if t[j[-1]] - t[j[0]] < CAL + LENGTH:
        raise Unavailable("No 180 s continuous IMU interval")
    return IMUSample(t[j], imu.accel[ix[j]], imu.gyro[ix[j]], fs_hz=imu.fs_hz)


def observations(d, zero):
    if d["meta"]["receiver_reference"] != "baseline":
        raise Unavailable("GNSS geometry must not use truth")
    i = d["epoch_index"]
    fields = dict(t=d["t_gps_s"][i] - zero, sat=d["svid"],
                  sat_pos=d["sat_pos_ecef_rx_m"], sat_vel=d["sat_vel_ecef_ms"],
                  pseudorange=d["corrected_pr_m"],
                  range_rate=d["range_rate_ms"] + d["sat_clk_drift_ms"],
                  pr_std=np.maximum(d["pr_unc_m"], 1.), rr_std=d["range_rate_unc_ms"])
    ok = (d["signal_type"] == "GPS_L1") & (d["elev_deg"] >= 5) & (fields["rr_std"] > 0)
    for v in fields.values():
        ok &= np.isfinite(v.reshape(len(i), -1)).all(axis=1)
    return {k: v[ok] for k, v in fields.items()}, d["ref_ecef_m"][i[ok]]


def doppler(raw, receiver):
    """Solve receiver ECEF velocity and clock drift using phone observations."""
    t, count = np.unique(raw["t"], return_counts=True)
    # Sort once because input rows can arrive out of order.
    order = np.argsort(raw["t"], kind="stable")
    rows = []
    for time, j in zip(t, np.split(order, np.cumsum(count)[:-1])):
        if len(j) < 5:
            continue
        delta = raw["sat_pos"][j] - receiver[j]
        u = delta / np.linalg.norm(delta, axis=1)[:, None]
        a = np.column_stack((-u, np.ones(len(j))))
        b = raw["range_rate"][j] - (u * raw["sat_vel"][j]).sum(axis=1)
        w = 1 / raw["rr_std"][j]
        x, _, rank, _ = np.linalg.lstsq(a * w[:, None], b * w, rcond=None)
        if rank == 4 and np.linalg.norm(x[:3]) < 60:
            rows.append((time, np.linalg.norm(x[:3])))
    if not rows:
        raise Unavailable("No eligible Doppler solution")
    return np.array(rows).T


def prepare(imu, raw, receiver):
    t, speed = doppler(raw, receiver)
    begin = max(t[0], imu.t[0])
    stop = begin + CAL
    before = (t >= begin) & (t < stop)
    if before.sum() < 60:
        raise Unavailable("Fewer than 60 Doppler epochs during alignment")
    cal = (imu.t >= begin) & (imu.t < stop)
    # Mounting needs only speed magnitude. Use a surrogate vector (speed, 0, 0).
    v = np.zeros((before.sum(), 3))
    v[:, 0] = speed[before]
    fit = gsdc.estimate_device_to_frd(
        IMUSample(imu.t[cal], imu.accel[cal], imu.gyro[cal], fs_hz=imu.fs_hz), t[before], v)
    start = t[(t >= stop) & (speed > 3) & (t + LENGTH <= min(t[-1], imu.t[-1]))]
    if not len(start):
        raise Unavailable("No moving start with 60 s remaining")
    start = start[0]
    rows = (raw["t"] >= start) & (raw["t"] <= start + LENGTH)
    use = (imu.t >= start - .1) & (imu.t <= start + LENGTH)
    rotation = fit["R_dev_to_frd"].T
    stream = dict(t=imu.t[use], accel=imu.accel[use] @ rotation, gyro=imu.gyro[use] @ rotation)
    return start, float(fit["corr_forward"]), stream, {k: v[rows] for k, v in raw.items()}


def restrict(raw, start, limit):
    """Keep at most limit lowest-code-sigma satellites in the central 20 s."""
    t = raw["t"]
    keep = (t < start + 20) | (t >= start + 40)
    for epoch in np.unique(t[~keep]):
        j = np.flatnonzero(t == epoch)
        keep[j[np.argsort(raw["pr_std"][j], kind="stable")[:limit]]] = True
    return {k: v[keep] for k, v in raw.items()}


def metrics(error):
    p50, p90 = np.percentile(error, [50, 90])
    return dict(p50=round(float(p50), 3), p90=round(float(p90), 3),
                max=round(float(error.max()), 3))


def score(tracks, truth, baseline, zero, start):
    common, j, k = np.intersect1d(truth["t_gps_s"], baseline["t_gps_s"], return_indices=True)
    time = common - zero
    use = (time >= start) & (time <= start + LENGTH)
    for tr in tracks.values():
        use &= (time >= tr.time[0]) & (time <= tr.time[-1])
    time, j, k = time[use], j[use], k[use]
    middle = (time >= start + 20) & (time < start + 40)
    if len(time) < 50 or middle.sum() < 15:
        raise Unavailable("Insufficient common reference epochs")
    rot = gsdc.ned_rotation(truth["lat_deg"][j[0]], truth["lon_deg"][j[0]])
    positions = {"competition_wls": baseline["ecef_m"][k]}
    for name, tr in tracks.items():
        xyz = gsdc.llh_to_ecef(tr.lat, tr.lon, tr.alt)
        positions[name] = np.column_stack([np.interp(time, tr.time, x) for x in xyz.T])
    errors = {name: np.linalg.norm(((p - truth["ecef_m"][j]) @ rot.T)[:, :2], axis=1)
              for name, p in positions.items()}
    return dict(epochs=len(time), middle_epochs=int(middle.sum()),
                whole={name: metrics(e) for name, e in errors.items()},
                middle={name: metrics(e[middle]) for name, e in errors.items()})


def evaluate(ref, root=None):
    source = gsdc.load_gsdc_imu(root, ref)
    imu = continuous(source)
    zero = source.meta["t0_gps_s"]
    base = gsdc.load_gsdc_baseline(root, ref)
    if base is None:
        raise Unavailable("No competition baseline")
    raw, receiver = observations(gsdc.load_gsdc_derived(root, ref), zero)
    start, corr, stream, obs = prepare(imu, raw, receiver)
    tracks = {}
    for name, measurements in (("all_l1", obs), ("three", restrict(obs, start, 3)),
                               ("none", restrict(obs, start, 0))):
        tracks[name] = nvmt.run_tight(nvmt.IMU.preset("phone", axes="FRD"), stream, measurements)
    truth = gsdc.load_gsdc_truth(root, ref)
    return dict(start_gps_s=float(zero + start), mount_correlation=corr,
                diagnostics={n: getattr(t, 'tight_diagnostics', {}) for n, t in tracks.items()},
                bias_columns=source.meta["bias_columns_present"], rows=len(obs["t"]),
                **score(tracks, truth, base, zero, start))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--trace", choices=[r.key for r in gsdc.SUBSET])
    args = parser.parse_args()
    result = dict(version=nvmt.__version__, attribution=gsdc.ATTRIBUTION,
                  units="horizontal metres", records={})
    result["protocol"] = (
        "Longest continuous IMU interval, 100 ms maximum gap. Use 120 s of overlapping "
        "Doppler speed to align the mount, then the first moving start above 3 m/s with "
        "five or more GPS L1 observations and a 60 s window. Compare interpolated ECEF "
        "positions at common SPAN and competition WLS timestamps. During seconds 20 to "
        "40 retain all L1, up to three lowest reported code sigmas, or none. The loader "
        "uses competition baseline positions for elevation and Earth rotation before thinning. "
        "This is an offline measurement ablation on known traces, not an independent holdout.")
    result["sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in [Path(__file__), Path(gsdc.__file__),
                                  Path(nvmt.__file__).parent / "tight.py"]}
    sim_tight = Path(gsdc.__file__).parents[1] / "tight.py"
    result["sha256"]["sim/tight.py"] = hashlib.sha256(sim_tight.read_bytes()).hexdigest()
    for ref in gsdc.SUBSET:
        if args.trace and args.trace != ref.key:
            continue
        print(ref.key, file=sys.stderr, flush=True)
        try:
            row = evaluate(ref, args.root)
        except Unavailable as exc:
            row = dict(excluded=str(exc))
        except nvmt.DataError as exc:
            row = dict(failed=str(exc))
        result["records"][ref.key] = row
        print(row, file=sys.stderr, flush=True)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
