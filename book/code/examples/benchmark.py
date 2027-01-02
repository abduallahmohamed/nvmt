"""How good is each setup on real recordings? Writes examples/results/benchmark.json.

    python examples/benchmark.py            # all of it, about 15 minutes
    python examples/benchmark.py --quick    # a part, printed only

It needs the book's data folder (book/figures/data), and for the attitude part the BROAD files
that the book's Chapter 4 downloads; a part whose data is missing is left out and named.

Rules: every setup runs as shipped, with only the sensor's axes and data sheet changed.
Nothing was tuned on these numbers; `notes` in the result names the recordings that earlier
tuning DID see. Errors are percentiles over time, lower is better.

Every estimator of a scenario is scored at the same instants, and at each instant only with what it
knew by then: the last row at or before it, carried on with that row's own velocity. GPS alone is
nvmt's constant-velocity Kalman filter (fusion: position_only), which predicts from the last fix.

How sure it says it is, is always shown with the SAME statistic as the real error: real_rms and
stated_rms. nees is the mean of squared error over stated variance: 2 is ideal, above is too sure."""
import argparse
import datetime
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml

import nvmt
from sim.heading import walk_interval_s
from sim.loaders.broad import TRIALS, broad_cache_dir, load_broad_trial
from nvmt.options import OPTIONS
from sim.tracker import align_trajectory_2d, ecef_to_geodetic, geodetic_to_ned, ned_to_geodetic

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "figures" / "data"
OUT = HERE / "results" / "benchmark.json"
WALKS = {"S1/TEST_01": "06_uliss_track_real", "S1/TEST_02": "07_route_S1_T02_real",
         "S1/TEST_03": "07_route_S1_T03_real", "S2/TEST_04": "07_route_S2_T04_real",
         "S2/TEST_05": "07_route_S2_T05_real", "S2/TEST_06": "07_uliss_route_real"}
XSENS = {"imu": {"preset": "industrial", "axes": "FLU"}}
GAP_AID = next(o for o in OPTIONS if o.setting == "stages.gap_aid")
GPS_ONLY = "no IMU, constant velocity"
ROWS_HZ = 100                       # rows of the GPS-only track, so that none is older than 10 ms
CAR_GAP = (20.0, 50.0)
SPARSE_S, SPARSE_FROM_S = 10.0, 10.0   # the car with one fix in every 10 s, scored from 10 s after the start
HELD_OUT_SHARDS = (1, 2)            # the demo files of comma2k19 that hold the 42 former holdout segments
SEEN = {
    "walks": "seen during development", "walk_gaps": "seen during development", "cars": "seen during development",
    "cars_held_out": "Original 0.5.0 holdout now used for regression.",
    "orientation": "seen during development", "barometer": "seen during development"}
WALK_GAPS_S = (30, 60)
WALK_GAP_FIRST_S, WALK_GAP_BETWEEN_S = 20.0, 30.0
NOTES = {
    "schema": "3, since nvmt 0.5.0: real_rms, stated_rms and nees everywhere a stated error is given; in the summary "
        "error_at_end_rms and stated_at_end_rms replace the median stated_at_end; cars get fix_10s; cars_held_out, data_seen. "
        "Before, a median stated error stood beside an RMS or a P90 of the real one, which cannot be compared. "
        "2, since 2027-01-01. Old keys keep their place, but these values changed meaning. (1) GPS only was drawn "
        "with straight lines to the NEXT fix, so it knew the future in gaps and between fixes; now each estimator uses "
        "only what had arrived by each instant. (2) stated_at_end was read up to half a second early, and for GPS only "
        "AFTER the first fix behind the gap; now every estimator is read at the last instant of the gap. (3) All "
        "estimators of a scenario are scored at the same instants, from when the last of them has a position. (4) The "
        "barometer part was joined with lines between rows 1 s apart; it is now read like the rest. New: error_at_end, "
        "walk_gaps, GPS only on the thinned walks, walks_one_reference, same_instants_as_online, worse_than_gps_only, "
        "code (what this was run with), schema.",
    "stated and real": "real_rms and stated_rms: root mean square over the same instants of the real horizontal error and of the "
        "stated one (both axes together). nees: mean over time of (north error / its stated sigma)^2 + (east error / its "
        "stated sigma)^2; 2 is ideal, above 2 too sure, below too cautious. Medians over recordings in the summary; only "
        "error_at_end_rms and stated_at_end_rms are root mean squares over the gaps, so one bad gap dominates them.",
    "cars_held_out": "All 42 one-minute segments (13 drives) of the demo files 1 and 2 of comma2k19, scored like the other cars. "
        "NOT fully untouched: the project opened these files once in 2026-09, to set one number of the loader, the 0.0765 s "
        "by which GPS fixes arrive late. Same car, same driver, same area as the 22 development segments. Now used for regression.",
    "walk_gaps": "GPS removed for 30 or 60 s, the first time 20 s after walking starts, then again 30 s after each gap, as "
        "often as it fits before walking ends. Fixed beforehand, not chosen by result. Gaps of one walk share one run, "
        "so they are not independent. One reference for all estimators: the foot route laid once on ALL the raw fixes. "
        "Errors include what GPS itself was off before the gap. The learned model was trained on S1/TEST_01 and "
        "TEST_02 and its variance chosen on S1/TEST_03: only the three S2 walks are new to it.",
    "worse_than_gps_only": "Recordings where the setup has a larger error than GPS only, same fixes, same instants. "
        "Walks with GPS: by walks_one_reference. p50, p90, end (median error at the end of the gaps): any amount, so about half is a tie. clearly: P50 or P90 "
        "worse by more than 10 % and 0.1 m.",
    "changed after seeing results": "Four faults were found by running these recordings and then fixed at the cause; no "
        "number was fitted: an attitude uncertainty that blew up under fast turning (S1/TEST_01), gap-aid windows that "
        "bent an unknown heading (S1/TEST_01), wheel speed losing the ends of each second (07 drive), and the turn of "
        "a step taken from its last sample instead of the mean of both ends (BROAD 21, thinned). A fifth, the heading "
        "believed before anything had moved, was found in simulation and changed drive D20180727_060357_S04 most.",
    "walks": "Against a separate foot-mounted route (2-D, about 0.1 % of the distance), turned and shifted onto "
             "each track once; walks_one_reference: laid once on the raw fixes instead, the same for all. Walking part only. S1/TEST_01 and S2/TEST_06 were used in the book to choose the "
             "filter noise; S1/TEST_03 to choose GAP_AID_VARIANCE; the learned model was trained on S1/TEST_01 and "
             "TEST_02.",
    "cars": "Against comma2k19's own fused pose, which used the same GPS: not survey truth. One car, one driver. "
            "Gap: GPS removed from 20 s to 50 s; the last 10 s have GPS again. fix_10s: only the first fix "
            "of every 10 s, scored from 10 s after the start. The 04 and 07 caches are two of the "
            "22 drives at their full 100 Hz. The book chose the car's filter noise on the 04 drive, and wheel scale "
            "and lag on other drives of this car. Wheel speed exists here for ONE drive only.",
    "orientation": "Against optical truth, during BROAD's own movement phase. The constant difference between the "
                   "optical frame and magnetic North is taken out, as the book does. 9 axes online: from the moment "
                   "the compass offset has settled (settled_s after the start; null: it never did). The book's "
                   "filters were tuned on 01, 06, 15, 19, 21 and 10.",
    "barometer": "NO height truth exists for this walk. Shown: horizontal error, which must not change, and how "
                 "much the height moves from second to second. Whether the height is right is unknown.",
}


def pct(e, q=(50, 90, 99)):
    return {f"p{a}": round(float(np.percentile(e, a)), 3) for a in q}


def score(d, std):
    """Errors over time of one estimator. d: North and East error, std: its stated 1 sigma on each axis."""
    return {**pct(np.linalg.norm(d, axis=1)), "real_rms": round(float(np.sqrt(np.mean(np.sum(d ** 2, 1)))), 3),
            "stated_rms": round(float(np.sqrt(np.mean(np.sum(std ** 2, 1)))), 3),
            "nees": round(float(np.mean(np.sum((d / std) ** 2, 1))), 3)}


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


def known_at(track, t):
    """(North and East, their stated 1 sigma) at times t as known live: from the last row at or
    before t, moved on with its own velocity. NaN before the first position. No later row is used."""
    k = np.flatnonzero(track.located)
    i = np.searchsorted(track.time[k], np.asarray(t, float) + 1e-6, "right") - 1
    row = k[np.maximum(i, 0)]
    p = track.position_ned[row, :2] + track.velocity_ned[row, :2] * (t - track.time[row])[:, None]
    return np.where(i[:, None] < 0, np.nan, p), np.where(i[:, None] < 0, np.nan, track.position_std_m[row, :2])


def common(tracks, t):
    """True at the times where every track is running: the only ones that are scored."""
    return ((t >= max(x.time[x.located][0] for x in tracks)) & (t <= min(x.time[-1] for x in tracks)))


def reference(foot, gps, origin):
    """The foot route as North and East about `origin`, laid once on all the raw fixes."""
    t, xy = foot[:, 0], foot[:, 1:]
    k = (gps["t"] >= t[0]) & (gps["t"] <= t[-1])
    fixes = geodetic_to_ned(gps["lat"], gps["lon"], gps["alt"], *origin)[k, :2]
    here = np.stack([np.interp(gps["t"][k], t, xy[:, i]) for i in (0, 1)], 1)
    moved = align_trajectory_2d(here, fixes)
    a, b = here - here.mean(0), moved - moved.mean(0)           # the same turn and shift for every foot sample
    turn = np.arctan2(np.sum(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]), np.sum(a * b))
    c, s = np.cos(turn), np.sin(turn)
    return (xy - here.mean(0)) @ np.array([[c, s], [-s, c]]) + moved.mean(0)


def walk_errors(tracks, foot, gps):
    """{label: scores while walking}, each track with its own placing of the reference, and the
    same with one reference for all."""
    t = foot[:, 0]
    k = common(tracks.values(), t)
    a, b = walk_interval_s(t, foot[:, 1:])
    on = (t[k] >= a) & (t[k] <= b)
    own, one = {}, {}
    for label, track in tracks.items():
        est, std = known_at(track, t[k])
        held = known_at(track, np.clip(t, t[k][0], t[k][-1]))[0]    # he stands before and after: hold the ends
        own[label] = score((est - align_trajectory_2d(foot[:, 1:], held)[k])[on], std[on])
        one[label] = score((est - reference(foot, gps, track.origin)[k])[on], std[on])
    return own, one


def gps_only(setup):
    return nvmt.Config.setup(setup, stages={"fusion": "position_only"})


def walks(names):
    return walk_scores(names)[0]


def walk_scores(names):
    """The same rows twice: each track with its own placing of the reference, and one for all."""
    out, same = {}, {}
    for n in names:
        imu, gps, foot = walk(WALKS[n])
        keep = (gps["t"] % 10) < 3                          # 25 Hz, GPS 3 s in every 10 s, 0.7 s late
        thin = {k: v[keep] for k, v in gps.items()}
        thin["arrival"] = thin["t"] + 0.7
        out[n], same[n] = {}, {}
        for setup, i, g, base in (("walk_gps", imu, gps, GPS_ONLY),
                                  ("low_power", {k: v[::2] for k, v in imu.items()}, thin, GPS_ONLY + ", thinned")):
            own, one = walk_errors({setup: nvmt.run(nvmt.Config.setup(setup, **XSENS), imu=i, gps=g),
                                    base: nvmt.run(gps_only("walk_gps"), gps=g, output_hz=ROWS_HZ)}, foot, gps)
            for label in own:
                out[n][label], same[n][label] = own[label], one[label]
    return out, same


def gap_starts(foot, gap_s, last_s):
    """Where the gaps of one walk begin: see notes, walk_gaps."""
    a, b = walk_interval_s(foot[:, 0], foot[:, 1:])
    return np.arange(a + WALK_GAP_FIRST_S, min(b, last_s) - gap_s, gap_s + WALK_GAP_BETWEEN_S)


def hold_options():
    """The choices of stages.gap_aid that hold the speed, as this nvmt names them."""
    return [v for v in GAP_AID.values if v.startswith("hold")]


def gap_scores(tracks, refs, t, ends):
    """{label: {errors inside the gaps, and error and stated 1 sigma at each gap's last instant}}.
    refs: {label: reference at t}, ends: {label: reference at ends[0]}, so all share the instants."""
    out = {}
    when, ref_end = ends
    for label, track in tracks.items():
        est, sigma = known_at(track, t)
        p, std = known_at(track, when)
        out[label] = {**score(est - refs[label], sigma), "error_at_end": np.linalg.norm(p - ref_end[label], axis=1).round(1).tolist(),
                      "stated_at_end": np.hypot(*std.T).round(1).tolist()}
    return out


def walk_gaps(names, gaps_s=WALK_GAPS_S):
    out = {}
    for gap in gaps_s:
        rows = out[f"{gap}_s"] = {}
        for n in names:
            imu, gps, foot = walk(WALKS[n])
            starts = gap_starts(foot, gap, min(imu["t"][-1], gps["t"][-1]))
            inside = lambda t: np.any([(t > s) & (t <= s + gap) for s in starts], axis=0)   # noqa: E731
            cut = {k: v[~inside(gps["t"])] for k, v in gps.items()}
            aids = ["learned"] + hold_options() + ([] if GAP_AID.default == "none" else ["none"])
            stages = {"walk_gps": {}, **{f"gap_aid: {v}": {"gap_aid": v} for v in aids}}
            tracks = {k: nvmt.run(nvmt.Config.setup("walk_gps", **XSENS, stages=v), imu=imu, gps=cut)
                      for k, v in stages.items()}
            tracks[GPS_ONLY] = nvmt.run(gps_only("walk_gps"), gps=cut, output_hz=ROWS_HZ)
            t = foot[:, 0]
            k = inside(t) & common(tracks.values(), t)
            ref = {x: reference(foot, gps, tr.origin) for x, tr in tracks.items()}
            ends = starts + gap
            rows[n] = {"gap_starts_s": starts.round(2).tolist(),
                       **gap_scores(tracks, {x: r[k] for x, r in ref.items()}, t[k], (ends, {
                           x: np.stack([np.interp(ends, t, r[:, i]) for i in (0, 1)], 1) for x, r in ref.items()}))}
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


def held_out_drives():
    """{name: arrays} of the drives in the other two demo files, made like the 22 in the book's data
    folder (dataset_groundwork.build_comma2k19_routes). Empty if the files are not on this computer:
    sim.loaders.comma2k19.fetch_comma2k19_demo(1) and (2) download them, 150 MB."""
    try:
        from huggingface_hub import try_to_load_from_cache
        from sim.loaders import comma2k19 as C
        from sim.metrics import antialias_decimate
    except ImportError:
        return {}
    paths = [try_to_load_from_cache(C.HF_REPO, C.DEMO_FILES[i], repo_type="dataset") for i in HELD_OUT_SHARDS]
    if not all(isinstance(p, str) for p in paths):
        return {}
    out, read = {}, C._read_parquet_rows
    for path in paths:
        rows = read(Path(path))
        C._read_parquet_rows = lambda _, rows=rows: rows           # parse each file once, not once a drive
        try:
            for sid in sorted(r["segment_id"] for r in rows):
                s = C.load_comma2k19_segment(sid, parquet_path=path)
                imu, g, pose = s["imu"], s["gnss"], s["pose"]
                accel, q = antialias_decimate(imu.accel, float(imu.fs_hz), 50.0)
                gyro, _ = antialias_decimate(imu.gyro, float(imu.fs_hz), 50.0)
                t = np.asarray(imu.t, float)[::q][:len(accel)]
                day, clock = sid.split("/")[0].split("|")[1].split("--")
                name = f"D{day.replace('-', '')}_{clock.replace('-', '')}_S{int(sid.split('/')[1]):02d}"
                out[name] = {"imu_t_s": t, "imu_gyro_rads": gyro[:len(t)], "imu_accel_ms2": accel[:len(t)],
                             "pose_t_s": np.asarray(pose["t_s"], float), "pose_pos_ecef_m": np.asarray(pose["pos_ecef_m"], float),
                             **{f"gnss_{k}": np.asarray(g[k], float) for k in (
                                 "t_s", "lat_deg", "lon_deg", "alt_m", "speed_ms", "bearing_deg")}}
        finally:
            C._read_parquet_rows = read
    return out


def drive_reference(z, origin):
    return geodetic_to_ned(*ecef_to_geodetic(z["pose_pos_ecef_m"]), *origin)[:, :2]


def car_streams(z):
    return ({"t": z["imu_t_s"], "gyro": z["imu_gyro_rads"], "accel": z["imu_accel_ms2"]},
            {"t": z["gnss_t_s"], "lat": z["gnss_lat_deg"], "lon": z["gnss_lon_deg"], "alt": z["gnss_alt_m"],
             "speed": z["gnss_speed_ms"], "course": z["gnss_bearing_deg"]})


def cars(names, every=None):
    out, every = {}, drives() if every is None else every
    for n in names or every:
        z = every[n]
        imu, gps = car_streams(z)
        lo, hi = CAR_GAP
        keep = (gps["t"] < lo) | (gps["t"] > hi)
        cut = {k: v[keep] for k, v in gps.items()}
        first = np.r_[True, np.diff(np.floor((gps["t"] - gps["t"][0] + 1e-3) / SPARSE_S)) > 0]
        few = {k: v[first] for k, v in gps.items()}
        runs = {"car_gps": (nvmt.Config.setup("car_gps"), dict(imu=imu)),
                GPS_ONLY: (gps_only("car_gps"), dict(output_hz=ROWS_HZ))}
        if "can_t_s" in z:
            wheel = {"t": z["can_t_s"], "wheel": z["can_speed_ms"]}
            runs["car_gps_wheels"] = (nvmt.Config.setup("car_gps_wheels"), dict(imu=imu, wheel=wheel))
        full, gap, sparse = ({x: nvmt.run(cfg, gps=g, **more) for x, (cfg, more) in runs.items()} for g in (gps, cut, few))
        t, end = z["pose_t_s"], np.array([hi])
        begin = max(imu["t"][0], gps["t"][0], t[0]) + SPARSE_FROM_S
        rare = common(sparse.values(), t) & (t >= begin) & (t <= gps["t"][-1])
        on, off = common(full.values(), t), common(gap.values(), t) & (t >= lo) & (t <= hi)
        ref = {x: drive_reference(z, tr.origin) for x, tr in gap.items()}
        scores = gap_scores(gap, {x: p[off] for x, p in ref.items()}, t[off], (end, {
            x: np.stack([np.interp(end, t, p[:, i]) for i in (0, 1)], 1) for x, p in ref.items()}))

        def over(tr, k):
            est, std = known_at(tr, t[k])
            return score(est - drive_reference(z, tr.origin)[k], std)
        out[n] = {x: {"gps": over(full[x], on),
                      "gap_30s": {k: v[0] if isinstance(v, list) else v for k, v in scores[x].items()},
                      "fix_10s": over(sparse[x], rare)} for x in runs}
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


def attitude_scores(h, tilt, std):
    rest = lambda e: {"max": round(float(e.max()), 1), "rmse": round(float(np.sqrt(np.mean(e ** 2))), 2)}  # noqa: E731
    return {"heading": {**pct(h, (50, 90)), **rest(h)}, "tilt": {**pct(tilt, (50, 90)), **rest(tilt)},
            "inside_2_sigma": round(float(np.mean(h < 2 * std)), 2)}


def orientation(trials, filters=("madgwick",)):
    out = {}
    for trial in trials:
        s = load_broad_trial(trial, auto_fetch=False)
        t = np.arange(len(s.gyro)) / s.fs_hz
        imu, mag = {"t": t, "gyro": s.gyro, "accel": s.accel}, {"t": t, "xyz": s.mag}
        row, scored = {}, {}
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
                row[label].update(attitude_scores(h, tilt, std))
                scored[label] = tr
            online = scored.get("9 axes, online" + tag)
            if online is not None:                          # it starts later than the others: compare from there
                since = online.tracker.hard_iron.settled_at + 1.0
                row["same_instants_as_online" + tag] = {
                    x: attitude_scores(*attitude_errors(tr, s, since)) for x, tr in scored.items()}
                scored = {}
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
    runs = {setup: nvmt.run(nvmt.Config.setup(setup, **XSENS), imu=imu, gps=gps, **more)
            for setup, more in (("walk_gps", {}), ("walk_gps_baro", {"baro": baro}))}
    own, _ = walk_errors(runs, foot, gps)
    t = np.arange(0.0, imu["t"][-1])
    t = t[common(runs.values(), t)]                                 # once a second, the same for both
    out = {}
    for setup, tr in runs.items():
        i = np.flatnonzero(tr.located)
        i = i[np.searchsorted(tr.time[i], t + 1e-6, "right") - 1]
        out[setup] = {"horizontal": {k: own[setup][k] for k in ("p50", "p90", "p99")},
                      "height_change_per_s_rms_m": round(float(np.sqrt(np.mean(np.diff(tr.alt[i]) ** 2))), 3),
                      "stated_height_error_rms_m": round(float(np.sqrt(np.mean(tr.position_std_m[i, 2] ** 2))), 2)}
    return out


CAR_GROUPS = {"cars": "cars", "cars_held_out": "cars held out"}
CAR_CASES = ("gps", "gap_30s", "fix_10s")


def cached_trials():
    have = {p.stem for p in broad_cache_dir().glob("*.mat")}
    return [t for t in TRIALS if t in have]


def summary(r):
    """Medians over the recordings of each group: what the docs table shows."""
    out = {}
    mid = lambda xs: round(float(np.median(xs)), 2)                              # noqa: E731
    root = lambda xs: round(float(np.sqrt(np.mean(np.square(xs)))), 2)           # noqa: E731
    scores = ("p50", "p90", "p99", "real_rms", "stated_rms", "nees")
    for setup in ("walk_gps", "low_power", GPS_ONLY, GPS_ONLY + ", thinned"):
        rows = [x[setup] for x in r.get("walks", {}).values()]
        if rows:
            out[f"walks, {setup}"] = {"n": len(rows), **{k: mid([x[k] for x in rows]) for k in scores},
                                      "worst_p90": max(x["p90"] for x in rows)}
    for part, group in CAR_GROUPS.items():
        for setup in ("car_gps", GPS_ONLY, "car_gps_wheels"):
            for case in CAR_CASES:
                names = [k for k in r.get(part, {}) if "cache" not in k or setup == "car_gps_wheels"]
                rows = [r[part][k][setup][case] for k in names if setup in r[part][k]]
                if rows:
                    out[f"{group}, {setup}, {case}"] = {
                        "n": len(rows), **{k: mid([x[k] for x in rows]) for k in scores},
                        **({f"{k}_rms": root([x[k] for x in rows]) for k in ("error_at_end", "stated_at_end")}
                           if case == "gap_30s" else {}), "worst_p90": max(x["p90"] for x in rows)}
    for gap, recs in r.get("walk_gaps", {}).items():
        for setup in [k for k in next(iter(recs.values())) if k != "gap_starts_s"]:
            rows = [x[setup] for x in recs.values()]
            end, std = (np.concatenate([x[k] for x in rows]) for k in ("error_at_end", "stated_at_end"))
            out[f"walks, {setup}, gap_{gap}"] = {
                "n": len(rows), "gaps": len(end), **{k: mid([x[k] for x in rows]) for k in scores},
                "error_at_end_p50": mid(end), "error_at_end_p90": round(float(np.percentile(end, 90)), 2),
                "error_at_end_rms": root(end), "stated_at_end_rms": root(std), "worst_p90": max(x["p90"] for x in rows)}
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


def worse_than_gps_only(r):
    """{scenario, setup: in how many recordings it loses to GPS alone}: see notes."""
    pairs = {}

    def add(name, mine, base):
        pairs.setdefault(name, []).append((mine, base))
    for x in r.get("walks_one_reference", {}).values():
        for setup, base in (("walk_gps", GPS_ONLY), ("low_power", GPS_ONLY + ", thinned")):
            add(f"walks, {setup}", x[setup], x[base])
    for part, group in CAR_GROUPS.items():
        for name, x in r.get(part, {}).items():
            for setup in x:
                if setup != GPS_ONLY and ("cache" not in name or setup == "car_gps_wheels"):
                    for case in x[setup]:
                        add(f"{group}, {setup}, {case}", x[setup][case], x[GPS_ONLY][case])
    for gap, recs in r.get("walk_gaps", {}).items():
        for x in recs.values():
            for setup in x:
                if setup not in (GPS_ONLY, "gap_starts_s"):
                    add(f"walks, {setup}, gap_{gap}", x[setup], x[GPS_ONLY])
    out = {}
    for name, ab in pairs.items():
        out[name] = {"of": len(ab), **{q: sum(a[q] > b[q] for a, b in ab) for q in ("p50", "p90")}}
        if "error_at_end" in ab[0][0]:
            out[name]["end"] = sum(bool(np.median(a["error_at_end"]) > np.median(b["error_at_end"])) for a, b in ab)
        out[name]["clearly"] = sum(any(a[q] > 1.1 * b[q] + 0.1 for q in ("p50", "p90")) for a, b in ab)
    return out


def code_state():
    """What the numbers were made with: the commit, and the sha256 of every nvmt source and setup. Of a
    setup its settings count, not `about`: that text quotes these numbers, so it is written after them."""
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    root = Path(nvmt.__file__).parent
    files = sorted([*root.glob("*.py"), *root.glob("setup_files/*.yaml"), Path(__file__).resolve()])

    def content(f):
        if f.suffix != ".yaml":
            return f.read_bytes()
        return json.dumps({k: v for k, v in yaml.safe_load(f.read_text(encoding="utf-8")).items() if k != "about"}).encode()
    sha = {f.name: hashlib.sha256(content(f)).hexdigest() for f in files}
    changed = git("diff", "--name-only", "HEAD", "--", str(root))
    changed = None if changed is None else [Path(x).name for x in changed.splitlines()]
    return {"git_commit": git("rev-parse", "HEAD"), "nvmt_files_changed_since_commit": changed,
            "engine_sha256": sha["engine.py"], "sha256": sha}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quick", action="store_true", help="a few recordings, printed only")
    a = p.parse_args(argv)
    code = code_state()
    r = {"made_by": "examples/benchmark.py", "nvmt": nvmt.__version__, "date": str(datetime.date.today()),
         "python": platform.python_version(), "units": "m, deg, s", "schema": 3, "data_seen": SEEN, "code": code, "notes": NOTES, "left_out": []}
    if DATA.is_dir():
        r["walks"], r["walks_one_reference"] = walk_scores(["S2/TEST_06"] if a.quick else WALKS)
        r["walk_gaps"] = walk_gaps(["S2/TEST_06"] if a.quick else WALKS)
        if not hold_options():
            r["left_out"].append("walk_gaps: this nvmt has no gap_aid that holds the speed")
        r["cars"] = cars(["07 cache, 100 Hz, wheels"] if a.quick else None)
        if not a.quick:
            held = held_out_drives()
            if held:
                r["cars_held_out"] = cars(held, held)
            else:
                r["left_out"].append("cars_held_out: the comma2k19 demo files 1 and 2 are not here")
            r["barometer"] = barometer()
    else:
        r["left_out"].append("walks, walk_gaps, cars, barometer: the book's data folder is not here")
    trials = [t for t in cached_trials() if not a.quick or t[:2] in ("21",)]
    if not a.quick and set(trials) != set(TRIALS):
        r["left_out"].append(f"orientation: {len(TRIALS)-len(trials)} BROAD trials unavailable")
    if trials and DATA.is_dir():
        r["orientation"] = orientation(trials)
    else:
        r["left_out"].append("orientation: no BROAD files in " + str(broad_cache_dir()))
    r["summary"], r["worse_than_gps_only"] = summary(r), worse_than_gps_only(r)
    if code_state()["sha256"] != code["sha256"]:
        r["left_out"].append("NOT VALID: nvmt was edited while this ran; run it again")
    for k, v in r["summary"].items():
        print(f"{k:<46}", "  ".join(f"{a} {b}" for a, b in v.items()))
    for k, v in r["worse_than_gps_only"].items():
        print(f"worse than GPS only: {k:<40}", "  ".join(f"{a} {b}" for a, b in v.items()))
    for x in r["left_out"]:
        print("left out:", x)
    if not a.quick and r["left_out"]:
        raise SystemExit("Incomplete run. Kept the published benchmark unchanged.")
    if not a.quick:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
        print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
