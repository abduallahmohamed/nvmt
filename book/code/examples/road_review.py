"""External uncertainty stress test on GSDC 2021. See sim.loaders.gsdc for data access.

PYTHONPATH=. python examples/road_review.py
"""
import json
from pathlib import Path

import numpy as np
import nvmt
from sim.loaders import gsdc as G
from sim.tracker import geodetic_to_ned

# Frozen before testing. This deliberately tests transfer of a comma2k19 fit
# to a different device, outside the recommended use of PositionCalibration.
TRANSFER = nvmt.PositionCalibration(.4917957371707026, .49410577308646275, 30.)


def statistics(error, sigma, scaled, mask):
    if not mask.any():
        return {"n": 0}
    e = error[mask]
    radius = np.linalg.norm(e, axis=1)
    return dict(n=int(mask.sum()), p90_m=float(np.percentile(radius, 90)), max_m=float(radius.max()),
                raw_coverage=float(np.mean(np.abs(e) <= 1.96 * sigma[mask])),
                transfer_coverage=float(np.mean(np.abs(e) <= 1.96 * scaled[mask])))


def evaluate(key):
    sensor = G.load_gsdc_imu(None, key)
    if sensor is None:
        return {"excluded": "no IMU"}
    fixes = G.load_gsdc_baseline(None, key)
    t, ix = np.unique(sensor.t, return_index=True)
    runs = np.split(np.arange(len(t)), np.flatnonzero(np.diff(t) > .1) + 1)
    run = max(runs, key=lambda x: t[x[-1]] - t[x[0]])
    ft = fixes["t_gps_s"] - sensor.meta["t0_gps_s"]
    lo, hi = max(ft.min(), t[run[0]]), min(ft.max(), t[run[-1]])
    if hi - lo < 180:
        return {"excluded": "less than 180 seconds of continuous overlap"}
    from field_review_gsdc import observations, doppler
    from sim.schema import IMUSample
    raw, receiver = observations(G.load_gsdc_derived(None, key), sensor.meta["t0_gps_s"])
    td, speed = doppler(raw, receiver)
    mask = (td >= lo) & (td < lo + 120)
    j = (t >= lo) & (t < lo + 120)
    speed_vector = np.zeros((mask.sum(), 3))
    speed_vector[:, 0] = speed[mask]
    fit = G.estimate_device_to_frd(IMUSample(t[j], sensor.accel[ix[j]], sensor.gyro[ix[j]], fs_hz=sensor.fs_hz),
                                   td[mask], speed_vector)
    truth = G.load_gsdc_truth(None, key)
    rows = []
    for start in np.linspace(lo, hi - 60, 3):
        # Fixed handset convention, no alignment to truth, native IMU rate.
        j = (t >= start) & (t <= start + 60)
        imu = dict(t=t[j] - start, gyro=sensor.gyro[ix[j]], accel=sensor.accel[ix[j]])
        keep = (ft >= start) & (ft <= start + 60) & ((ft < start + 20) | (ft > start + 50))
        gps = dict(t=ft[keep] - start, lat=fixes["lat_deg"][keep], lon=fixes["lon_deg"][keep],
                   alt=fixes["height_ellipsoid_m"][keep])
        for label, axes in (("phone", "phone"), ("mounted", fit["R_dev_to_frd"].tolist())):
            if label == "mounted" and start < lo + 120:
                continue
            tr = nvmt.run(nvmt.Config.setup("car_gps", imu={"axes": axes}), imu=imu, gps=gps)
            when = truth["t_gps_s"] - sensor.meta["t0_gps_s"] - start
            which = np.flatnonzero((when >= 0) & (when <= 60))
            sample = np.searchsorted(tr.time, when[which], side="right") - 1
            ok = (sample >= 0) & tr.located[sample] & (when[which] - tr.time[sample] <= .1)
            window = dict(axes=label, start_s=float(start), total=len(which), located=int(ok.sum()))
            rows.append(window)
            if not ok.any():
                continue
            q, k = which[ok], sample[ok]
            gt = geodetic_to_ned(truth["lat_deg"][q], truth["lon_deg"][q], truth["height_ellipsoid_m"][q],
                                 *tr.origin)[:, :2]
            dt = when[q] - tr.time[k]
            err = tr.position_ned[k, :2] + dt[:, None] * tr.velocity_ned[k, :2] - gt
            sigma = tr.position_std_m[k, :2]
            scaled = TRANSFER.position_std_m(tr)[k, :2]
            window["heading_known_at_gap"] = bool(tr.heading_std_deg[np.searchsorted(tr.time, 20.) - 1] <= 45)
            window["gap"] = statistics(err, sigma, scaled, (when[q] >= 20) & (when[q] <= 50))
            window["fresh"] = statistics(err, sigma, scaled, tr.gps_age_s[k] + dt <= 1.5)
    return {"windows": rows, "mount_correlation": float(fit["corr_forward"])}


def main():
    trials = {ref.key: evaluate(ref) for ref in G.SUBSET}
    report = dict(version=nvmt.__version__, traces=trials, transfer=vars(TRANSFER),
                  notes="GSDC 2021, baseline WLS fixes plus phone IMU vs SPAN. First, middle and last minute of "
                  "longest continuous overlap. The mounted follow-up uses only post-alignment windows after fitting on the first 120 s of GPS Doppler. Fixes withheld over seconds 20 through 50. Axis coverage at "
                  "1.96 reported sigma, at truth epochs. Different phones can share a trip. No tuning on these data.")
    out = Path(__file__).with_name("results") / "road-review.json"
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
