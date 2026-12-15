#!/usr/bin/env python3
"""DERIVATION of `sim.loaders.comma2k19.GNSS_FIX_LATENCY_S` (writes nothing; RW2-R6/R7).

The comma2k19 GNSS fix-vs-pose timing offset.

For every segment in the three comma2k19 demo parquets (MIT, Schafer et al. 2018) this
compares each u-blox fix (`live_gnss_ublox`) with comma's global_pose pseudo-truth
under two time bases:
  RECEIVE  the log `__t` of the fix message (the ARRIVAL stamp; read from the raw log
           here, so this derivation is independent of the loader's correction);
  EPOCH    the fix's own UTC time tag (column 3), carried onto the log clock through the
           pose's constant log->GPS mapping (global_pose frame_gps_times - frame_times).
It reports the receive latency (receive minus epoch), per-segment along-track error vs
speed regressions (a TIMING offset grows with speed; a lever arm does not), and the
pooled lag scan. GPS-UTC leap seconds = 18 (valid for the 2018 drives).

Run:  python3 book/code/comma2k19_timing_audit.py      (fetches the demo parquets, ~250 MB)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import tracker as T                                        # noqa: E402
from sim.loaders.comma2k19 import fetch_comma2k19_demo, _read_parquet_rows   # noqa: E402

LEAP_S = 18.0
GPS_UNIX_OFFSET_S = 315964800.0
MIN_SPEED = 2.0            # below this the travel direction is undefined
LAGS = (0.0, 0.05, 0.0765, 0.1, 0.15, 0.2)


def segment(log):
    pt = np.asarray(log["global_pose__frame_times"], float)
    pg = np.asarray(log["global_pose__frame_gps_times"], float)
    P = np.asarray(log["global_pose__frame_positions"], float)
    V = np.asarray(log["global_pose__frame_velocities"], float)
    ut = np.asarray(log["processed_log__GNSS__live_gnss_ublox__t"], float)
    uv = np.atleast_2d(np.asarray(log["processed_log__GNSS__live_gnss_ublox__value"], float))
    d = pg[:, 1] - pt                                   # constant log->GPS-tow mapping
    tow_fix = uv[:, 3] / 1000.0 - GPS_UNIX_OFFSET_S + LEAP_S - pg[0, 0] * 604800.0
    epoch_on_log = tow_fix - d.mean()
    lat0, lon0, h0 = uv[0, 0], uv[0, 1], uv[0, 4]
    g = T.geodetic_to_ned(uv[:, 0], uv[:, 1], uv[:, 4], lat0, lon0, h0)
    C = T._ecef_to_ned_rotation(lat0, lon0)
    pn = (P - T.geodetic_to_ecef(lat0, lon0, h0)) @ C.T
    vn = V @ C.T

    def comp(tq):
        ref = np.stack([np.interp(tq, pt, pn[:, i]) for i in range(2)], 1)
        v = np.stack([np.interp(tq, pt, vn[:, i]) for i in range(2)], 1)
        sp = np.linalg.norm(v, axis=1)
        f = v / np.maximum(sp, 1e-9)[:, None]
        r = np.stack([-f[:, 1], f[:, 0]], 1)
        e = g[:, :2] - ref
        return (e * f).sum(1), (e * r).sum(1), sp

    ok = (ut > pt[0] + 0.3) & (ut < pt[-1] - 0.3)
    aR, cR, sp = comp(ut)
    aE, cE, _ = comp(epoch_on_log)
    m = ok & (sp > MIN_SPEED)
    return dict(d_std=float(d.std()), latency=(ut + d.mean() - tow_fix)[ok],
                sp=sp[m], aR=aR[m], aE=aE[m], cR=cR[m], cE=cE[m])


def load_segments(paths=None):
    """{segment_id: per-segment arrays} over the three demo parquets (or `paths`)."""
    rows = []
    for p in (paths or [fetch_comma2k19_demo(fi) for fi in range(3)]):
        rows += _read_parquet_rows(p)
    segs = {}
    for r in rows:
        try:
            s = segment(r["log"])
        except KeyError:
            continue
        if s["sp"].size >= 20:
            segs[r["segment_id"]] = s
    return segs


def estimate_latency(segs):
    """Least-squares lag (through the origin) that zeroes the pooled along-track
    fix-minus-pose error on the RECEIVE axis: the published GNSS_FIX_LATENCY_S."""
    X = np.concatenate([s["sp"] for s in segs.values()])
    Y = np.concatenate([s["aR"] for s in segs.values()])
    return float(-(X * Y).sum() / (X * X).sum())


SPEED_SPAN_MIN_MS = 8.0    # a segment enters the per-segment intercept fit only above this speed span


def audit_counts(segs):
    """(n_segments, n_fixes, n_segments_intercept_fit): the populations behind the pooled lag
    and behind the per-segment along = a + b*v intercept fits (speed span > SPEED_SPAN_MIN_MS)."""
    n_fix = int(sum(s["sp"].size for s in segs.values()))
    n_int = int(sum(np.ptp(s["sp"]) > SPEED_SPAN_MIN_MS for s in segs.values()))
    return len(segs), n_fix, n_int


def main():
    rows = []
    for fi in range(3):
        rows += _read_parquet_rows(fetch_comma2k19_demo(fi))
    segs = {}
    for r in rows:
        try:
            s = segment(r["log"])
        except KeyError:
            continue
        if s["sp"].size >= 20:
            segs[r["segment_id"]] = s
    print(f"segments used: {len(segs)}")
    lat_means = np.array([s["latency"].mean() for s in segs.values()])
    print(f"receive latency per segment: mean {lat_means.mean():.3f} s, sd {lat_means.std():.3f}, "
          f"range {lat_means.min():.3f}..{lat_means.max():.3f}; max log->GPS mapping sd "
          f"{max(s['d_std'] for s in segs.values()):.1e} s")
    print("per-segment along = a + b*v, segments with a speed span over 8 m/s:")
    for k, s in segs.items():
        if np.ptp(s["sp"]) > SPEED_SPAN_MIN_MS:
            b, a = np.polyfit(s["sp"], s["aR"], 1)
            be, ae = np.polyfit(s["sp"], s["aE"], 1)
            print(f"  {k:44s} RECEIVE b {b:+.3f} s a {a:+.2f} m | EPOCH b {be:+.3f} s a {ae:+.2f} m")
    X = np.concatenate([s["sp"] for s in segs.values()])
    for lbl, key in (("RECEIVE", "aR"), ("EPOCH", "aE")):
        Y = np.concatenate([s[key] for s in segs.values()])
        b, a = np.polyfit(X, Y, 1)
        print(f"POOLED {lbl}: along = {a:+.2f} m + ({b:+.4f} s) * v, resid sd "
              f"{(Y - a - b * X).std():.2f} m, n = {X.size}")
    Y = np.concatenate([s["aR"] for s in segs.values()])
    print("lag scan on RECEIVE (fix treated as valid lag seconds before receipt):")
    for lag in LAGS:
        y = Y + lag * X
        print(f"  lag {lag:.4f} s: mean along {y.mean():+.2f} m, rms {np.sqrt((y ** 2).mean()):.2f} m")
    best = estimate_latency(segs)
    print("audit_counts (segments, fixes, intercept-fit segments):", audit_counts(segs))
    print(f"least-squares lag (through origin): {best:.6f} s -> published "
          f"GNSS_FIX_LATENCY_S = {round(best, 4)} s over {len(segs)} segments, {X.size} fixes")
    cr = np.concatenate([s["cR"] for s in segs.values()])
    ce = np.concatenate([s["cE"] for s in segs.values()])
    print(f"cross-track sd RECEIVE {cr.std():.3f} m vs EPOCH {ce.std():.3f} m (timing-insensitive)")


if __name__ == "__main__":
    main()
