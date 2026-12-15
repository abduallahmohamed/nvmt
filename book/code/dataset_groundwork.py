"""Cross-chapter DATA GROUNDWORK: turn the two real datasets that Ch4 (vehicle
vibration) and Ch6 (outdoor loose EKF) will need into small, committed derived
caches under book/figures/data/, so figures/examples + the test suite reproduce
OFFLINE without re-downloading the raw archives.

Two caches, each the loader's own output for one representative record:

  06_uliss_gnss_fixes_real.npz   ULISS S1/TEST_01 NAV-PVT fixes (the loosely-
      coupled EKF measurement + its R: lat/lon/height, velNED, hAcc/vAcc/sAcc),
      time-aligned to the IMU. Requires the extracted ULISS tree at $ULISS_ROOT
      (the ~26 MB Etalab-2.0 archive; see sim/loaders/uliss.py for the fetch).

  04_comma2k19_vehicle_seg_real.npz   one comma2k19 highway segment's 9-axis IMU
      (real road/engine vibration on the accelerometer, ~100 Hz), u-blox GNSS
      fixes, and the tightly-coupled INS/GNSS/vision pose pseudo-truth (ECEF).
      Auto-fetched (MIT) via the Hugging Face demo parquet; raw NEVER committed.

Run once (this session, with the real data present); the small .npz land in git so
a fresh clone / CI never needs the raw multi-GB datasets. Each cache gets a
.prov.json sidecar (dataset + license + provenance), matching the book's
figure-provenance convention. Missing raw data => that cache is skipped with a
message, never fabricated.

    ULISS_ROOT=/path/to/Geoloc_ds022023 python3 book/code/dataset_groundwork.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim.cache import DATA_DIR, require_span  # noqa: E402
from sim.loaders import load_uliss_track, load_comma2k19_segment  # noqa: E402
from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_S, GNSS_FIX_LATENCY_NOTE  # noqa: E402
from sim.loaders.comma2k19 import DEFAULT_SEGMENT     # noqa: E402
from sim.schema import DatasetNotFoundError           # noqa: E402


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parent),
            text=True).strip()
    except Exception:
        return "unknown"


def _write(name: str, arrays: dict, prov: dict, compress: bool = False):
    npz = DATA_DIR / f"{name}.npz"
        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(name, arrays)
    (np.savez_compressed if compress else np.savez)(npz, **arrays)
    prov["git_commit"] = _git_commit()
    prov["cached_arrays"] = f"book/figures/data/{name}.npz"
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps(prov, indent=2))
    print(f"wrote {npz}  ({npz.stat().st_size/1e3:.0f} kB)")


def build_uliss_gnss():
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        print("SKIP 06_uliss_gnss_fixes_real: set ULISS_ROOT to the extracted "
              "Geoloc_ds022023 dir (Etalab-2.0). See sim/loaders/uliss.py.")
        return
    trk = load_uliss_track(root, "S1", "TEST_01")
    g = trk["gnss"]
    if g is None:
        print("SKIP 06_uliss_gnss_fixes_real: no gnss.ubx in S1/TEST_01.")
        return
    arrays = {k: g[k] for k in (
        "t_s", "t_gps_s", "lat_deg", "lon_deg", "height_m", "height_msl_m",
        "vel_ned_ms", "gspeed_ms", "hacc_m", "vacc_m", "sacc_ms",
        "head_mot_deg", "head_acc_deg", "fix_type", "num_sv", "pdop")}
    arrays["n_navpvt"] = np.int64(g["meta"]["n_navpvt"])
    arrays["rxm_rawx_count"] = np.int64(g["message_counts"].get("RXM-RAWX", 0))
    arrays["message_counts_json"] = json.dumps(g["message_counts"])
    arrays["span"] = (
        "ULISS (Fu et al. 2023, Etalab-2.0), ONE record: subject S1, TEST_01, "
        "raw_measurement/gnss.ubx. ALL 349 NAV-PVT messages the file contains, in file order, "
        "spanning 348.0 s on the receiver's own clock. NOT filtered to valid fixes: 330 are 3D, "
        "6 are 2D and 13 carry no fix at all (num_sv falls to 0), so any accuracy statistic taken "
        "over the full 349 mixes in epochs the receiver never solved -- mask on fix_type == 3 "
        "first. Over those 330, hAcc is 1.28 m median and 9.19 m P90. The file's 1746 RXM-RAWX "
        "raw-observable messages are COUNTED (rxm_rawx_count) and deliberately NOT parsed here; "
        "they belong to the tightly-coupled chapter. kind: real, one subject, one walk -- nothing "
        "here supports a claim about a population of users or receivers.")
    _write("06_uliss_gnss_fixes_real", arrays, {
        "purpose": "Ch6 loosely-coupled EKF GNSS measurement (position/velocity + R)",
        "script": "book/code/dataset_groundwork.py",
        "data_source": {
            "kind": "real", "dataset": "ULISS Pedestrian Inertial Navigation Dataset",
            "record": "S1/TEST_01 raw_measurement/gnss.ubx",
            "citation": "Fu et al. 2023, DOI 10.57745/ZCBIIB",
            "license": "Etalab Open License 2.0",
            "parsed": "u-blox NAV-PVT (position/velocity/accuracy @~1Hz)",
            "units": "deg, m, m/s; hAcc/vAcc/sAcc = 1-sigma accuracy estimates",
            "enumerated_only": "RXM-RAWX raw observables (tight coupling, later chapter)",
        },
        "record_facts": {"n_navpvt": int(g["meta"]["n_navpvt"]),
                         "message_counts": g["message_counts"],
                         "utc0": list(g["meta"]["utc0"]) if g["meta"]["utc0"] else None},
    })


def build_uliss_track(subject="S1", test="TEST_01", name="06_uliss_track_real",
                      purpose="Ch6 loosely-coupled tracker benchmark "
                              "(pedestrian PRIMARY, CH6-R5)"):
    """Cache one full ULISS track a tracker can run on: decimated IMU (50 Hz), GNSS
    fixes already converted to a local NED frame anchored at the first 3D fix (with
    real hAcc/vAcc/sAcc = R), and the independent foot-mounted reference trajectory.
    Requires ULISS_ROOT.

    ONE builder, called once per route the book runs a filter over: Ch6's S1/TEST_01
    and Ch7's held-out-subject case-study route. The battery cache
    (`07_uliss_tracks_real`) deliberately carries no GNSS -- the model never sees a
    fix -- so a filter-level case study on the TEST subject needs its own route cache
    built by this same path, not a second convention."""
    import numpy as np
    from sim import tracker as T
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        print(f"SKIP {name}: set ULISS_ROOT to the extracted Geoloc_ds022023 dir.")
        return
    trk = load_uliss_track(root, subject, test)
    imu, g, gt = trk["imu"], trk["gnss"], trk["ground_truth"]
    dec = 4                                             # 200 Hz -> 50 Hz
    v3 = g["fix_type"] >= 3
    lat0 = float(g["lat_deg"][v3][0]); lon0 = float(g["lon_deg"][v3][0]); h0 = float(g["height_m"][v3][0])
    ned = T.geodetic_to_ned(g["lat_deg"], g["lon_deg"], g["height_m"], lat0, lon0, h0)
    keep = (g["fix_type"] >= 3) & (g["t_s"] >= 0)
    arrays = {
        "imu_t_s": imu.t[::dec], "imu_accel_ms2": imu.accel[::dec], "imu_gyro_rads": imu.gyro[::dec],
        "imu_fs_hz": np.float64(imu.fs_hz / dec),
        "gnss_t_s": g["t_s"][keep], "gnss_pos_ned_m": ned[keep],
        "gnss_pos_std_m": np.stack([np.maximum(g["hacc_m"][keep], 1.0),
                                    np.maximum(g["hacc_m"][keep], 1.0),
                                    np.maximum(g["vacc_m"][keep], 2.0)], axis=1),
        "gnss_vel_ned_ms": g["vel_ned_ms"][keep],
        "gnss_vel_std_ms": np.maximum(g["sacc_ms"][keep], 0.3),
        "anchor_lat_lon_h": np.array([lat0, lon0, h0]),
    }
    if gt is not None and "trajectory" in gt:
        tr = gt["trajectory"]
        fd = max(1, int(round(len(tr["t"]) / (tr["t"][-1] - tr["t"][0]) / 10.0)))  # -> ~10 Hz
        arrays["foot_t_s"] = tr["t"][::fd]
        arrays["foot_x_m"] = tr["pos_x"][::fd]; arrays["foot_y_m"] = tr["pos_y"][::fd]
    arrays["track"] = f"{subject}/{test}"
    arrays["span"] = (
        f"ULISS {subject}/{test}, the WHOLE record: inertial decimated to 50 Hz, every "
        "3-D NAV-PVT fix with a non-negative timestamp, and the foot reference at "
        "~10 Hz on its own native span (it can outrun the inertial record, so consumers "
        "clip to the overlap). One track, one subject -- a filter-level demonstration, "
        "never a population claim.")
    arrays["definitions"] = json.dumps({
        "gnss": "NAV-PVT 3-D fixes only, in a local NED frame anchored at the first 3-D "
                "fix. pos_std comes from the receiver's own hAcc/vAcc and vel_std from "
                "sAcc, floored at 1/2/0.3 m -- the receiver's accuracy, not a tuned "
                "constant",
        "imu": "decimated 200 -> 50 Hz by plain subsampling, because this cache feeds a "
               "Ch6-style tracker that consumes it sample-by-sample as Ch6 did. Anything "
               "that WINDOWS the inertial stream (the learned model) must instead read "
               "07_uliss_tracks_real at the 200 Hz source rate and filter at the point "
               "of use -- subsampling without an anti-alias filter aliases real walking "
               "content above the new Nyquist",
        "truth": "foot-mounted reference, independent of the fused GNSS; its own planar "
                 "frame, aligned at evaluation time",
    })
    _write(name, arrays, {
        "purpose": purpose,
        "script": "book/code/dataset_groundwork.py",
        "data_source": {
            "kind": "real", "dataset": "ULISS", "record": f"{subject}/{test}",
            "citation": "Fu et al. 2023, DOI 10.57745/ZCBIIB", "license": "Etalab Open License 2.0",
            "imu": "MTi-7 @200Hz decimated to 50Hz (accel m/s^2, gyro rad/s; sensor z reads +g, "
                   "see _shared.md accel-sign fieldnote -- benchmark handles the frame)",
            "gnss": "NAV-PVT 3D fixes -> local NED (anchored at first 3D fix); pos_std = hAcc/vAcc, "
                    "vel_std = sAcc",
            "truth": "foot-mounted reference trajectory (independent of the fused GNSS), its own "
                     "planar frame -- aligned to NED at eval time",
        },
        "record_facts": {"n_imu": int(len(imu.t[::dec])), "n_gnss": int(keep.sum()),
                         "anchor": [lat0, lon0, h0]},
    })


ULISS_TRACKS = (("S1", "TEST_01"), ("S1", "TEST_02"), ("S1", "TEST_03"),
                ("S2", "TEST_04"), ("S2", "TEST_05"), ("S2", "TEST_06"))


def build_uliss_all_tracks():
    """Cache ALL SIX ULISS tracks (2 subjects x 3 walks) for Ch7's motion-model
    battery: the IMU at its FULL SOURCE RATE plus the foot-mounted reference
    trajectory at ~10 Hz, per track.

    Ch6 needed one track; the motion-model battery needs several, because a scale
    ratio from a single walk is not a measurement (`sec:mm-assessment` reports the
    ratio per track and its spread).

    The IMU is cached at 200 Hz, NOT pre-decimated, for two reasons that are both
    correctness rather than convenience. Decimating without an anti-alias filter
    folds everything above the new Nyquist back into the band (`sec:imu-odr`), and a
    walking accelerometer has real content up to and past 25 Hz -- so a stored 50 Hz
    stream produced by plain subsampling is already corrupted, and every model
    trained on it inherits the corruption. And the input-rate ablation of the model
    spec needs {20, 50, 100, 200} Hz from ONE source, filtered per rate. The loader
    (`sim.metrics.load_uliss_battery_tracks`) low-passes and decimates at the point
    of use, which is the same convert-at-use discipline the ULISS axis flip follows.

    Arrays are float32: the truth trajectory is metres at centimetre resolution and
    the IMU is a consumer MEMS part, so the seventh significant figure carries no
    information. Requires ULISS_ROOT; the committed .npz is what a fresh clone
    reproduces from."""
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        print("SKIP 07_uliss_tracks_real: set ULISS_ROOT to the extracted Geoloc_ds022023 dir.")
        return
    arrays, facts = {}, {}
    for subj, test in ULISS_TRACKS:
        key = f"{subj}_{test}"
        try:
            trk = load_uliss_track(root, subj, test)
        except Exception as e:                            # a missing track is stated, never faked
            print(f"  {key}: SKIPPED ({type(e).__name__}: {e})")
            continue
        imu, gt = trk["imu"], trk["ground_truth"]
        if gt is None or "trajectory" not in gt:
            print(f"  {key}: SKIPPED (no reference trajectory)")
            continue
        tr = gt["trajectory"]
        fd = max(1, int(round(len(tr["t"]) / (tr["t"][-1] - tr["t"][0]) / 10.0)))   # -> ~10 Hz
        arrays[f"{key}__imu_t_s"] = imu.t.astype(np.float32)
        arrays[f"{key}__imu_accel_ms2"] = imu.accel.astype(np.float32)
        arrays[f"{key}__imu_gyro_rads"] = imu.gyro.astype(np.float32)
        arrays[f"{key}__imu_fs_hz"] = np.float32(imu.fs_hz)
        arrays[f"{key}__foot_t_s"] = tr["t"][::fd].astype(np.float32)
        arrays[f"{key}__foot_x_m"] = tr["pos_x"][::fd].astype(np.float32)
        arrays[f"{key}__foot_y_m"] = tr["pos_y"][::fd].astype(np.float32)
        path = float(np.hypot(np.diff(tr["pos_x"]), np.diff(tr["pos_y"])).sum())
        facts[key] = {"n_imu": int(len(imu.t)), "imu_fs_hz": round(float(imu.fs_hz), 2),
                      "imu_duration_s": float(imu.t[-1]),
                      "n_foot": int(len(tr["t"][::fd])), "path_len_m": round(path, 1)}
        print(f"  {key}: {facts[key]['imu_duration_s']:6.1f} s IMU, "
              f"{path:6.1f} m walked")
    if not arrays:
        print("SKIP 07_uliss_tracks_real: no track loaded.")
        return
    arrays["track_keys"] = np.array(sorted(facts.keys()))
    arrays["span"] = ("ULISS all 6 tracks (2 subjects x 3 walks), FULL records as loaded: "
                      "inertial at its 200 Hz source rate and the foot reference at ~10 Hz, "
                      "each on its own native span. Consumers clip to the overlap via "
                      "sim.metrics.load_uliss_battery_tracks (R4.16/R4.18) -- the foot "
                      "reference outruns the inertial record by up to 144 s, nearly all of "
                      "it pre-walk standstill")
    arrays["definitions"] = json.dumps({
        "imu_rate": "SOURCE rate ~200 Hz, deliberately NOT pre-decimated. Decimation "
                    "without an anti-alias filter aliases real walking content above the "
                    "new Nyquist, so the low-pass and the decimation both happen at the "
                    "point of use (sim.metrics.antialias_decimate)",
        "truth": "FOOT-mounted reference, so instantaneous speed is bimodal (stance ~0, "
                 "swing to ~4 m/s); body speed needs at least one gait cycle",
        "dtype": "float32 -- the reference is centimetre-resolution metres and the IMU is a "
                 "consumer MEMS part",
    })
    _write("07_uliss_tracks_real", arrays, compress=True, prov={
        "purpose": "Ch7 motion-model assessment battery (sec:mm-assessment): all six "
                   "ULISS tracks, so the scale ratio is per-track and the pocket table "
                   "pools more than one walk",
        "script": "book/code/dataset_groundwork.py",
        "data_source": {
            "kind": "real", "dataset": "ULISS", "records": sorted(facts.keys()),
            "citation": "Fu et al. 2023, DOI 10.57745/ZCBIIB",
            "license": "Etalab Open License 2.0",
            "imu": "MTi-7 handheld at its SOURCE rate ~200 Hz, float32, NOT decimated "
                   "(accel m/s^2, gyro rad/s; sensor z reads +g -- see _shared.md "
                   "accel-sign fieldnote). Decimation without an anti-alias filter aliases "
                   "real walking content above the new Nyquist, so the low-pass and the "
                   "decimation both happen at the point of use in "
                   "sim.metrics.load_uliss_battery_tracks",
            "truth": "foot-mounted reference trajectory decimated to ~10 Hz, in its own "
                     "planar frame. NOTE it is a FOOT trajectory: instantaneous speed is "
                     "bimodal (stance ~0, swing to ~4 m/s), so body speed must be taken "
                     "over at least one gait cycle",
        },
        "record_facts": facts,
    })


def build_comma2k19_segment():
    try:
        seg = load_comma2k19_segment()   # default 9-axis highway segment, auto-fetch
    except DatasetNotFoundError as e:
        print(f"SKIP 04_comma2k19_vehicle_seg_real (offline / not cached): {e}")
        return
    imu, gnss, pose = seg["imu"], seg["gnss"], seg["pose"]
    arrays = {
        "imu_t_s": imu.t, "imu_accel_ms2": imu.accel, "imu_gyro_rads": imu.gyro,
        "imu_fs_hz": np.float64(imu.fs_hz),
        "gnss_t_s": gnss["t_s"], "gnss_lat_deg": gnss["lat_deg"],
        "gnss_lon_deg": gnss["lon_deg"], "gnss_alt_m": gnss["alt_m"],
        "gnss_speed_ms": gnss["speed_ms"], "gnss_bearing_deg": gnss["bearing_deg"],
        "gnss_unix_time_ms": gnss["unix_time_ms"],
        "gnss_t_arrival_s": gnss["t_arrival_s"], "gnss_fix_latency_s": np.float64(GNSS_FIX_LATENCY_S),
        "pose_t_s": pose["t_s"], "pose_pos_ecef_m": pose["pos_ecef_m"],
        "pose_vel_ecef_ms": pose["vel_ecef_ms"], "pose_quat_wxyz": pose["quat_wxyz"],
        "segment_id": seg["meta"]["segment_id"],
    }
    if imu.mag is not None:
        arrays["imu_mag_uT"] = imu.mag
    arrays["span"] = (
        "comma2k19 (Schafer et al. 2018, MIT), ONE segment: "
        f"{seg['meta']['segment_id']} -- a single ~60 s highway chunk, not a route and not a "
        "sample of the dataset. Everything that segment carries, at native rates and UNDECIMATED: "
        f"{len(imu.t)} IMU samples at {float(imu.fs_hz):.2f} Hz (accel m/s^2, gyro rad/s, and "
        "magnetometer in physical uT despite the dataset README's '(T)' label), "
        f"{len(gnss['t_s'])} GNSS epochs and {len(pose['t_s'])} processed-pose samples. "
        "The pose stream is comma2k19's own GNSS/vision PSEUDO-TRUTH, not RTK, so it is a "
        "reference of roughly the same order as the thing it references and must not be treated "
        "as ground truth. kind: real, one segment, one vehicle, one driver.")
    _write("04_comma2k19_vehicle_seg_real", arrays, {
        "purpose": "Ch4 vehicle vibration (accelerometer) + Ch6 car GNSS secondary",
        "script": "book/code/dataset_groundwork.py",
        "data_source": {
            "kind": "real", "dataset": "comma2k19", "segment": seg["meta"]["segment_id"],
            "citation": "Schafer et al. 2018, arXiv:1812.05752", "license": "MIT",
            "units": "accel m/s^2, gyro rad/s, mag uT (physical, NOT Tesla); "
                     "GNSS deg/m, speed m/s, bearing deg; pose ECEF m, m/s, unit quat",
            "gnss_field_order": "live_gnss_ublox = [lat, lon, speed, utc_ms, alt, bearing], "
                                "verified 2026-07-27 against global_pose + the README tree; "
                                "gnss_alt_m before that date wrongly held column 2 (the speed)",
            "frame": "device frame (FRD); z reads ~-g at level",
            "pseudo_truth": "pose = tightly-coupled INS/GNSS/vision (comma Laika); "
                            "NOT independent survey-grade truth",
            "gnss_fix_time": GNSS_FIX_LATENCY_NOTE,
        },
        "record_facts": {"n_imu": int(len(imu)), "fs_hz": float(imu.fs_hz),
                         "n_gnss": int(len(gnss["t_s"])),
                         "has_mag": imu.mag is not None},
    })


# The demo segment with real steering activity (|steering| up to 194 deg and speed
# from 3.9 to 22.3 m/s), chosen by id so it survives a re-ordered parquet. The
# book's DEFAULT comma2k19 segment is a flat highway hold, which is the right
# vibration anchor for Ch4 and useless for a control-input figure.
CAN_SEGMENT = "b0c9d2329ad1606b|2018-07-29--11-17-20/4"


def build_comma2k19_can():
    """Cache the vehicle-bus channels of one turning comma2k19 segment for Ch7's
    control-input material (`sec:mm-control`, `fig:mm-control`): wheel speed,
    steering angle, the IMU on the same clock, and the pose pseudo-truth the
    wheel-speed scale error is measured against."""
    try:
        seg = load_comma2k19_segment(CAN_SEGMENT)
    except DatasetNotFoundError as e:
        print(f"SKIP 07_comma2k19_can_real (offline / not cached): {e}")
        return
    can, imu, pose, gnss = seg["can"], seg["imu"], seg["pose"], seg["gnss"]
    if not can:
        print(f"SKIP 07_comma2k19_can_real: segment {CAN_SEGMENT} carries no CAN.")
        return
    arrays = {
        "can_t_s": can["t_s"], "can_speed_ms": can["speed_ms"],
        "can_wheel_t_s": can["wheel_t_s"], "can_wheel_speed_ms": can["wheel_speed_ms"],
        "can_steering_t_s": can["steering_t_s"],
        "can_steering_angle_deg": can["steering_angle_deg"],
        "can_fs_hz": np.float64(can["fs_hz"]),
        "imu_t_s": imu.t, "imu_accel_ms2": imu.accel, "imu_gyro_rads": imu.gyro,
        "imu_fs_hz": np.float64(imu.fs_hz),
        "pose_t_s": pose["t_s"], "pose_pos_ecef_m": pose["pos_ecef_m"],
        "pose_vel_ecef_ms": pose["vel_ecef_ms"], "pose_quat_wxyz": pose["quat_wxyz"],
        # The receiver's own live fixes. Cached alongside the bus because the two Ch7
        # figures on this segment need a FAIR initial state -- one an onboard filter
        # could actually hold -- and the only honest source of position and heading
        # here is the receiver, never the vision-aided pose.
        "gnss_t_s": gnss["t_s"], "gnss_lat_deg": gnss["lat_deg"],
        "gnss_lon_deg": gnss["lon_deg"], "gnss_alt_m": gnss["alt_m"],
        "gnss_speed_ms": gnss["speed_ms"], "gnss_bearing_deg": gnss["bearing_deg"],
        "gnss_t_arrival_s": gnss["t_arrival_s"], "gnss_fix_latency_s": np.float64(GNSS_FIX_LATENCY_S),
        "segment_id": seg["meta"]["segment_id"],
        "wheel_order": np.array(can["wheel_order"]),
        "span": (f"comma2k19 segment {CAN_SEGMENT}, the FULL ~60 s segment; chosen for real "
                 "steering activity (the book's default segment is a flat highway hold)"),
        "definitions": json.dumps({
            "units": "wheel_speed m/s [FL, FR, RL, RR], speed m/s (= the wheel mean, NOT "
                     "independent), steering_angle deg POSITIVE = LEFT turn",
            "raw_faithful": "no unit conversion in the loader; deg->rad happens at the "
                            "point of use in the bicycle model",
            "gnss": "u-blox LIVE position fixes as logged: geodetic lat/lon/alt plus a "
                    "scalar speed and a bearing (deg clockwise from North). The stream "
                    "carries NO per-fix accuracy, so the R a filter uses is assigned at "
                    "the point of use (sim.tracker.COMMA_FIX_STD_M), not here",
            "gnss_t_s": GNSS_FIX_LATENCY_NOTE,
            "pose_vs_gnss": "pose is comma's tightly-coupled INS/GNSS/vision solution and "
                            "is the reference; gnss is the raw receiver stream and is an "
                            "INPUT. They are not two independent truths",
        }),
    }
    _write("07_comma2k19_can_real", arrays, {
        "purpose": "Ch7 control-input material (sec:mm-control, fig:mm-control): real "
                   "wheel speed + steering angle as a vehicle's measured motion inputs",
        "script": "book/code/dataset_groundwork.py",
        "data_source": {
            "kind": "real", "dataset": "comma2k19", "segment": CAN_SEGMENT,
            "citation": "Schafer et al. 2018, arXiv:1812.05752", "license": "MIT",
            "units": "wheel_speed m/s [front_left, front_right, rear_left, rear_right], "
                     "speed m/s (= the wheel mean, NOT an independent signal), "
                     "steering_angle deg positive-left, accel m/s^2, gyro rad/s",
            "verification": "field order and semantics verified 2026-07-27 by loading: "
                            "(v_right - v_left) regressed on the FRD yaw rate over all 22 "
                            "demo segments gives -1.596 m = the vehicle track width, which "
                            "fixes the left/right assignment and the yaw-rate sign",
            "pseudo_truth": "pose = tightly-coupled INS/GNSS/vision (comma Laika); NOT "
                            "independent survey-grade truth",
            "gnss_fix_time": GNSS_FIX_LATENCY_NOTE,
        },
        "record_facts": {
            "n_can": int(can["t_s"].size), "can_fs_hz": round(float(can["fs_hz"]), 2),
            "n_imu": int(len(imu)), "imu_fs_hz": round(float(imu.fs_hz), 2),
            "speed_min_ms": round(float(can["speed_ms"].min()), 2),
            "speed_max_ms": round(float(can["speed_ms"].max()), 2),
            "abs_steering_max_deg": round(float(np.abs(can["steering_angle_deg"]).max()), 1),
        },
    })


def build_comma2k19_can_pooled():
    """Extract the differential-odometry and steering regression samples from ALL
    demo segments, plus each segment's wheel-versus-pose speed ratio.

    The fits themselves live in `sim.motion` and run in
    `book/code/07_control_inputs.py`; this only pulls the samples out of the raw
    parquet so the fit reproduces offline. Samples are already masked to where the
    signal lives (turning for the differential fit, real steering for the bicycle
    fit) and the mask parameters are recorded in the provenance, so the numbers
    cannot be quietly re-derived under a different mask."""
    from sim.loaders.comma2k19 import (fetch_comma2k19_demo, _read_parquet_rows,
                                       _can_channels)
    try:
        path = fetch_comma2k19_demo(0)
    except DatasetNotFoundError as e:
        print(f"SKIP 07_comma2k19_can_pooled (offline / not cached): {e}")
        return
    rows = _read_parquet_rows(path)
    MIN_YAW, MIN_SPEED, MIN_STEER = 0.05, 3.0, 10.0
    yaw_a, diff_a, sp_a, st_a, yaw_steer = [], [], [], [], []
    sp_all, st_all, yaw_all, steer_seg_idx = [], [], [], []
    seg_ids, seg_ratio, seg_speed_lo, seg_speed_hi, seg_steer_max = [], [], [], [], []
    for row in rows:
        log = row["log"]
        at = np.asarray(log["processed_log__IMU__accelerometer__t"], float).ravel()
        can = _can_channels(log, float(at[0]))
        if not can:
            continue
        gt = np.asarray(log["processed_log__IMU__gyro__t"], float).ravel() - float(at[0])
        gv = np.atleast_2d(np.asarray(log["processed_log__IMU__gyro__value"], float))
        if gv.shape[0] != gt.size and gv.shape[1] == gt.size:
            gv = gv.T

        def onto_gyro(t_src, v_src):
            o = np.argsort(t_src, kind="stable")
            t_src, v_src = t_src[o], np.asarray(v_src)[o]
            keep = np.concatenate(([True], np.diff(t_src) > 0))
            return np.interp(gt, t_src[keep], v_src[keep])

        ws = np.stack([onto_gyro(can["wheel_t_s"], can["wheel_speed_ms"][:, c])
                       for c in range(4)], axis=1)
        speed = onto_gyro(can["t_s"], can["speed_ms"])
        steer = onto_gyro(can["steering_t_s"], can["steering_angle_deg"])
        yaw = gv[:, 2]                                  # FRD: +z is Down
        right = 0.5 * (ws[:, 1] + ws[:, 3])
        left = 0.5 * (ws[:, 0] + ws[:, 2])
        m_turn = (np.abs(yaw) > MIN_YAW) & (speed > MIN_SPEED)
        m_steer = (np.abs(steer) > MIN_STEER) & (speed > 2.0)
        yaw_a.append(yaw[m_turn]); diff_a.append((right - left)[m_turn])
        sp_a.append(speed[m_steer]); st_a.append(steer[m_steer])
        yaw_steer.append(yaw[m_steer])
        steer_seg_idx.append(np.full(int(m_steer.sum()), len(seg_ids), dtype=np.int32))
        # An UNMASKED decimated sample as well, so the regression-dilution pitfall in
        # sec:mm-control-vehicle is reproducible from the cache rather than only
        # asserted: fitting the same relation on everything is the wrong answer the
        # prose quotes, and a wrong answer has to be re-derivable too.
        d = slice(None, None, 10)
        sp_all.append(speed[d]); st_all.append(steer[d]); yaw_all.append(yaw[d])
        # wheel-versus-pose speed ratio: the vehicle's own odometry against the
        # tightly-coupled pose, the cleanest scale error in the book
        pt = np.asarray(log["global_pose__frame_times"], float).ravel() - float(at[0])
        pv = np.atleast_2d(np.asarray(log["global_pose__frame_velocities"], float))
        sp_pose = np.linalg.norm(pv, axis=1)
        can_on_pose = np.interp(pt, can["t_s"], can["speed_ms"])
        moving = sp_pose > 1.0
        # every CAN-bearing segment gets a row, so `steer_segment_index` above indexes
        # `segment_ids` by construction; a segment with too little motion to support a
        # speed ratio records NaN rather than being dropped and shifting the indices
        seg_ids.append(row["segment_id"])
        seg_ratio.append(float(np.median(can_on_pose[moving] / sp_pose[moving]))
                         if moving.sum() > 50 else np.nan)
        seg_speed_lo.append(float(can["speed_ms"].min()))
        seg_speed_hi.append(float(can["speed_ms"].max()))
        seg_steer_max.append(float(np.abs(can["steering_angle_deg"]).max()))
    if not seg_ids:
        print("SKIP 07_comma2k19_can_pooled: no CAN-bearing segment found.")
        return
    _write("07_comma2k19_can_pooled", {
        "turn_yaw_rate_rads": np.concatenate(yaw_a),
        "turn_wheel_diff_ms": np.concatenate(diff_a),
        "steer_speed_ms": np.concatenate(sp_a),
        "steer_angle_deg": np.concatenate(st_a),
        "steer_yaw_rate_rads": np.concatenate(yaw_steer),
        "steer_segment_index": np.concatenate(steer_seg_idx),
        "all_speed_ms": np.concatenate(sp_all),
        "all_steer_angle_deg": np.concatenate(st_all),
        "all_yaw_rate_rads": np.concatenate(yaw_all),
        "all_decimation": np.int64(10),
        "segment_ids": np.array(seg_ids),
        "segment_wheel_pose_ratio": np.array(seg_ratio),
        "segment_speed_min_ms": np.array(seg_speed_lo),
        "segment_speed_max_ms": np.array(seg_speed_hi),
        "segment_abs_steer_max_deg": np.array(seg_steer_max),
        "mask_min_yaw_rads": np.float64(MIN_YAW),
        "mask_min_speed_ms": np.float64(MIN_SPEED),
        "mask_min_steer_deg": np.float64(MIN_STEER),
        "span": ("comma2k19 demo parquet, ALL CAN-bearing segments; the regression samples "
                 "are already MASKED to where each fit's signal lives (masks recorded in "
                 "mask_* keys), plus an UNMASKED decimated sample so the dilution trap is "
                 "reproducible"),
        "definitions": json.dumps({
            "turn_samples": "|yaw| > mask_min_yaw_rads AND speed > mask_min_speed_ms",
            "steer_samples": "|steering| > mask_min_steer_deg AND speed > 2 m/s",
            "all_samples": "UNMASKED, decimated by all_decimation -- the wrong answer, "
                           "cached on purpose",
            "resampling": "CAN channels linearly resampled onto the gyro timestamps",
        }),
    }, {
        "purpose": "Ch7 sec:mm-control-vehicle: differential-odometry track-width fit, "
                   "bicycle steering-ratio fit, and the per-segment wheel-versus-pose "
                   "speed ratio (the book's cleanest scale error)",
        "script": "book/code/dataset_groundwork.py (extraction); fits in "
                  "sim.motion.fit_track_width / fit_steering_ratio, run by "
                  "book/code/07_control_inputs.py",
        "data_source": {
            "kind": "real", "dataset": "comma2k19 demo parquet, all CAN-bearing segments",
            "citation": "Schafer et al. 2018, arXiv:1812.05752", "license": "MIT",
            "vehicle": "Toyota RAV4 (dongle b0c9d2329ad1606b); published track width "
                       "~1.57 m, wheelbase 2.660 m",
            "masks": f"turning fit: |yaw| > {MIN_YAW} rad/s and speed > {MIN_SPEED} m/s; "
                     f"steering fit: |steering| > {MIN_STEER} deg and speed > 2 m/s. The "
                     "steering mask is load-bearing, not cosmetic -- see the dilution "
                     "pitfall in sec:mm-control-vehicle",
            "resampling": "CAN channels linearly resampled onto the gyro timestamps",
        },
        "record_facts": {"n_segments": len(seg_ids),
                         "n_turn_samples": int(np.concatenate(yaw_a).size),
                         "n_steer_samples": int(np.concatenate(st_a).size),
                         "n_unmasked_samples": int(np.concatenate(st_all).size)},
    })


# The Ch7 case-study route, chosen BEFORE any outage was run and on span alone.
# The chapter quotes ONE model (CH7-R4.22), trained on subject S1 and tested on
# subject S2, so the case study has to run over a route belonging to S2. Of S2's
# three walks the sweep needs the longest: four 60 s outages placed at 60/120/180/
# 240 s reach t = 300 s, and only TEST_06's foot reference (-4.9 to 407.1 s) covers
# all four with margin (TEST_04 ends at 323.2 s, TEST_05 at 371.7 s). Fix quality is
# comparable across the three (median hAcc 0.4-0.8 m, 1 Hz, no gap over 1 s), so this
# is a coverage choice and not a selection on the result.
CASE_ROUTE = ("S2", "TEST_06")


# The remaining four ULISS tracks as tracker-runnable routes. These exist so the
# assessment battery's constant-velocity baseline can be fed the TRACKER's own
# velocity at each window start instead of the truth trajectory. That distinction is
# not cosmetic: a truth-fed CV baseline scores 0.127 m at P50 against 0.294 m when
# fairly fed, and it posts an impossible 0.000 m error while standing still, because
# a backward difference of truth is near zero at rest. A baseline's information diet
# is part of its definition. S1/TEST_01 and S2/TEST_06 already have route caches
# (`06_uliss_track_real` and `07_uliss_route_real`), so only four are built here.
# Names are LITERAL, not f-strings. A computed cache name cannot be grepped, which
# means a reader (and the discipline gate) cannot tell what this file emits without
# executing it -- and the gate is right to refuse a cache whose name it cannot trace.
FAIR_BASELINE_ROUTES = (
    ("S1", "TEST_02", "07_route_S1_T02_real"),
    ("S1", "TEST_03", "07_route_S1_T03_real"),
    ("S2", "TEST_04", "07_route_S2_T04_real"),
    ("S2", "TEST_05", "07_route_S2_T05_real"),
)
_FAIR_PURPOSE = ("Ch7 fair-baseline battery (sec:mm-assessment): a per-track route so "
                 "the constant-velocity rung can be fed the tracker's OWN velocity "
                 "instead of the truth trajectory")


def build_uliss_fair_baseline_routes():
    """One tracker-runnable route cache per remaining ULISS track, so every track in
    the battery can supply a filter-estimated velocity rather than a truth-derived
    one."""
    build_uliss_track("S1", "TEST_02", name="07_route_S1_T02_real", purpose=_FAIR_PURPOSE)
    build_uliss_track("S1", "TEST_03", name="07_route_S1_T03_real", purpose=_FAIR_PURPOSE)
    build_uliss_track("S2", "TEST_04", name="07_route_S2_T04_real", purpose=_FAIR_PURPOSE)
    build_uliss_track("S2", "TEST_05", name="07_route_S2_T05_real", purpose=_FAIR_PURPOSE)


# ---------------------------------------------------------------------------
# Ch9 motion prediction: the multi-segment CAR cache (protocol
# agent-system/briefs/2026-09-17-motion-prediction-protocol.md, MP-R8 item 2).
# ---------------------------------------------------------------------------
# One cache, every CAN-bearing segment of demo shard 0, prepared the way the ULISS
# route caches are prepared so the two corpora enter the same code paths: inertial
# decimated to 50 Hz through `sim.metrics.antialias_decimate` (the shared path, never
# a slice), GNSS fixes as logged, and comma's own pose as the reference.
#
# ⚠ THE REASON THIS CACHE CARRIES PER-SEGMENT STREAM RATES AS DATA (Sable, 2026-09-17,
#   measured from the parquet, not read off the README). The demo shard holds TWO
#   LOGGING CONFIGURATIONS and they do not mix:
#     * 17 segments, drives 2018-07-27 .. 2018-07-30: accelerometer 100.21 Hz, gyro
#       NATIVE 10.02 Hz (the loader interpolates it up onto the accelerometer grid),
#       NO magnetometer, GNSS 5 or 10 Hz.
#     * 5 segments, drives 2018-07-31 and 2018-08-01: accelerometer AND gyro both
#       104.36 Hz native, magnetometer at 10 Hz, GNSS 5 Hz.
#   A gyro logged at 10 Hz and interpolated to 100 Hz is not a 100 Hz gyro, and any
#   split that puts one configuration on each side is measuring the configuration.
#   `config_group` and the `*_native_hz` keys exist so a consumer can SEE that and
#   re-cut, instead of discovering it in a result. Nothing here chooses a split.
SEG_TARGET_FS_HZ = 50.0


def _seg_token(segment_id: str) -> str:
    """`b0c9d2329ad1606b|2018-07-29--11-17-20/4` -> `D20180729_111720_S04`.

    A readable, npz-safe key prefix following `07_uliss_tracks_real`'s
    `S1_TEST_01__field` convention. `segment_ids` and `segment_tokens` ship in the
    same order, so the mapping is reversible without parsing anything.
    """
    drive, seg = segment_id.split("/")
    stamp = drive.split("|")[1]
    date, time_ = stamp.split("--")
    return f"D{date.replace('-', '')}_{time_.replace('-', '')}_S{int(seg):02d}"


def build_comma2k19_routes():
    """Every CAN-bearing demo segment, tracker-ready, for the Ch9 car case study."""
    from sim.loaders.comma2k19 import (fetch_comma2k19_demo, _read_parquet_rows,
                                       load_comma2k19_segment)
    from sim.metrics import antialias_decimate
    try:
        path = fetch_comma2k19_demo(0)
    except DatasetNotFoundError as e:
        print(f"SKIP 09p_comma2k19_routes_real (offline / not cached): {e}")
        return
    # ONE parse for the whole shard; `load_comma2k19_segment` re-parses per segment
    # because that is its contract, but the native-rate probe must not double it.
    rows_by_id = {r["segment_id"]: r for r in _read_parquet_rows(path)}
    ids = sorted(rows_by_id)

    arrays, tokens, drives, groups = {}, [], [], []
    n_imu_total = 0
    for sid in ids:
        seg = load_comma2k19_segment(sid, parquet_path=path)
        imu, gnss, pose = seg["imu"], seg["gnss"], seg["pose"]
        tok = _seg_token(sid)
        # NATIVE rates, measured from the parquet's own timestamps BEFORE the loader
        # resamples gyro onto the accelerometer grid -- which is the whole point.
        row = rows_by_id[sid]

        def native(chan):
            ts = row["log"].get(chan + "__t")
            if ts is None:
                return float("nan")
            u = np.unique(np.asarray(ts, float).ravel())
            return float(1.0 / np.median(np.diff(u))) if u.size > 2 else float("nan")

        a_hz = native("processed_log__IMU__accelerometer")
        g_hz = native("processed_log__IMU__gyro")
        m_hz = native("processed_log__IMU__magnetometer")
        n_hz = native("processed_log__GNSS__live_gnss_ublox")
        group = "hi_rate_gyro" if g_hz > 50 else "lo_rate_gyro"

        acc, q = antialias_decimate(imu.accel, float(imu.fs_hz), SEG_TARGET_FS_HZ)
        gyr, _ = antialias_decimate(imu.gyro, float(imu.fs_hz), SEG_TARGET_FS_HZ)
        t = np.asarray(imu.t, float)[::q][: len(acc)]
        acc, gyr = acc[: len(t)], gyr[: len(t)]

        arrays.update({
            f"{tok}__imu_t_s": t,
            f"{tok}__imu_accel_ms2": acc,
            f"{tok}__imu_gyro_rads": gyr,
            f"{tok}__imu_fs_hz": np.float64(float(imu.fs_hz) / q),
            f"{tok}__gnss_t_s": np.asarray(gnss["t_s"], float),
            f"{tok}__gnss_t_arrival_s": np.asarray(gnss["t_arrival_s"], float),
            f"{tok}__gnss_lat_deg": np.asarray(gnss["lat_deg"], float),
            f"{tok}__gnss_lon_deg": np.asarray(gnss["lon_deg"], float),
            f"{tok}__gnss_alt_m": np.asarray(gnss["alt_m"], float),
            f"{tok}__gnss_speed_ms": np.asarray(gnss["speed_ms"], float),
            f"{tok}__gnss_bearing_deg": np.asarray(gnss["bearing_deg"], float),
            f"{tok}__pose_t_s": np.asarray(pose["t_s"], float),
            f"{tok}__pose_pos_ecef_m": np.asarray(pose["pos_ecef_m"], float),
            f"{tok}__pose_vel_ecef_ms": np.asarray(pose["vel_ecef_ms"], float),
            f"{tok}__pose_quat_wxyz": np.asarray(pose["quat_wxyz"], float),
            f"{tok}__accel_native_hz": np.float64(a_hz),
            f"{tok}__gyro_native_hz": np.float64(g_hz),
            f"{tok}__mag_native_hz": np.float64(m_hz),
            f"{tok}__gnss_native_hz": np.float64(n_hz),
            f"{tok}__config_group": group,
            f"{tok}__drive_id": sid.split("/")[0],
            f"{tok}__segment_id": sid,
        })
        tokens.append(tok)
        drives.append(sid.split("/")[0])
        groups.append(group)
        n_imu_total += len(t)
        print(f"  {sid:52s} -> {tok}  {len(t)} imu @ {float(imu.fs_hz)/q:.2f} Hz, "
              f"gyro native {g_hz:6.2f} Hz, {group}")

    uniq_drives = sorted(set(drives))
    n_hi = groups.count("hi_rate_gyro")
    arrays.update({
        "segment_ids": np.array(ids),
        "segment_tokens": np.array(tokens),
        "segment_drive_ids": np.array(drives),
        "segment_config_group": np.array(groups),
        "drive_ids": np.array(uniq_drives),
        "n_segments": np.int64(len(ids)),
        "n_drives": np.int64(len(uniq_drives)),
        "n_segments_hi_rate_gyro": np.int64(n_hi),
        "n_segments_lo_rate_gyro": np.int64(len(ids) - n_hi),
        "target_fs_hz": np.float64(SEG_TARGET_FS_HZ),
        "license": "MIT",
        "cite_key": "comma2k19",
        "truth_grade": (
            "PSEUDO-TRUTH. `pose` is comma2k19's own tightly-coupled INS/GNSS/vision "
            "solution, which used the same GNSS stream a dropout experiment masks. It is "
            "a reference of roughly the same order as the thing it references, NOT survey "
            "truth, so NEES is not available on this corpus and consistency must be read "
            "through truth-free statistics (MP-R10 B3)."),
        "gnss_fix_latency_s": np.float64(GNSS_FIX_LATENCY_S),
        "span": (
            f"comma2k19 (Schafer et al. 2018, MIT), demo parquet SHARD 0 ONLY: all "
            f"{len(ids)} CAN-bearing segments, spanning {len(uniq_drives)} drives of ONE "
            "vehicle and ONE driver on California highways, each segment ~60 s. Shards 1 "
            "and 2 of the demo set are NOT read. Inertial DECIMATED to "
            f"{SEG_TARGET_FS_HZ:.0f} Hz through sim.metrics.antialias_decimate (the shared "
            "path, never a slice), GNSS fixes exactly as logged, and comma's own pose as "
            f"the reference. {n_imu_total} inertial samples in total. THE SHARD HOLDS TWO "
            f"LOGGING CONFIGURATIONS: {len(ids) - n_hi} segments (drives 2018-07-27 to "
            f"2018-07-30) log the gyro at ~10 Hz natively with no magnetometer, and {n_hi} "
            "segments (2018-07-31, 2018-08-01) log accelerometer and gyro together at "
            "~104 Hz with a magnetometer. The two do not mix and no split is chosen here. "
            "kind: real, one vehicle, one driver, no held-out subject available."),
        "definitions": json.dumps({
            "decimation": "sim.metrics.antialias_decimate, zero-phase FIR, factor 2 on "
                          "every segment; the ULISS route caches are prepared the same way "
                          "so both corpora enter the same code paths",
            "gyro_native_hz": "the rate the gyro was LOGGED at, measured from the parquet's "
                              "own unique timestamps BEFORE sim.loaders.comma2k19 "
                              "interpolates it onto the accelerometer grid. A 10 Hz gyro "
                              "interpolated to 100 Hz is not a 100 Hz gyro, and this key is "
                              "what lets a consumer see that",
            "config_group": "hi_rate_gyro when gyro_native_hz > 50, else lo_rate_gyro. A "
                            "property of the recording configuration, never a split",
            "frame": "device frame, book FRD; z reads about -g at level, no sign flip "
                     "(unlike ULISS, which needs the FLU->FRD flip)",
            "units": "accel m/s^2, gyro rad/s, GNSS deg/m with speed m/s and bearing deg "
                     "clockwise from North, pose ECEF m and m/s with unit quaternions",
            "gnss_accuracy": "the live u-blox stream carries NO per-fix accuracy, so the R "
                             "a filter uses is assigned at the point of use "
                             "(sim.tracker.COMMA_FIX_STD_M), not here",
            "gnss_t_s": GNSS_FIX_LATENCY_NOTE,
            "no_can": "CAN is deliberately absent; 07_comma2k19_can_real and "
                      "07_comma2k19_can_pooled already own it and a second copy would be a "
                      "second writer",
            "time_zero": "every stream is zeroed at its own segment's accelerometer start, "
                         "by the loader; segments share no clock with each other",
        }),
        "how_to_read": (
            "THE TWO CONFIG GROUPS ARE NOT INTERCHANGEABLE INPUT. A drive-level split that "
            "puts lo_rate_gyro on one side and hi_rate_gyro on the other measures the "
            "logging configuration and not generalisation, and the chronological drive "
            "ordering does exactly that: the 17 earliest segments are all lo_rate and the 5 "
            "latest are all hi_rate. Check segment_config_group against any proposed split "
            "before using it. This cache chooses no split; it makes the confound visible. "
            "SECOND CONSEQUENCE, and it bites a windowing loop rather than a result: the two "
            "groups decimate to DIFFERENT rates, 50.10 Hz and 52.18 Hz, because their native "
            "accelerometer rates are 100.21 and 104.36 Hz and the factor is 2 on both. A "
            "window length derived from one nominal rate therefore spans 0.998 s on one group "
            "and 0.958 s on the other, a 4 percent difference in what the model is shown. Read "
            "each segment's own imu_fs_hz; do not assume the target rate was hit exactly."),
    })
    _write("09p_comma2k19_routes_real", arrays, {
        "purpose": "Ch9 motion prediction (sec:mp-case-study): the multi-segment CAR "
                   "corpus for ego-motion forecasting and the dropout case study",
        # span in the SIDECAR as well as the cache: `ch11/datacard.from_prov` reports
        # span_source='cache' when only the npz carries it, and the R4.18 audit counts
        # the two separately. Same text, one source, written once above.
        "span": arrays["span"],
        "how_to_read": arrays["how_to_read"],
        "script": "book/code/dataset_groundwork.py::build_comma2k19_routes",
        "protocol": "agent-system/briefs/2026-09-17-motion-prediction-protocol.md",
        "data_source": {
            "kind": "real", "dataset": "comma2k19",
            "citation": "Schafer, Santana, Haden, Biasini 2018, arXiv:1812.05752",
            "license": "MIT",
            "license_verified": "structured field: HfApi().repo_info('commaai/comma2k19', "
                                "repo_type='dataset').cardData['license'] == 'mit', "
                                "checked 2026-09-17; never README prose",
            "fetch_url": "https://huggingface.co/datasets/commaai/comma2k19 "
                         "-> data/demo-00000-of-00003.parquet",
            "fetch_date": "2026-09-17",
            "fetch_approved_by": "MAESTRO RULING MP-R8 item 2 (shard 0 only, ~81 MB)",
            "raw_bytes": 81244000,
            "raw_location": "huggingface_hub cache, OUTSIDE the repository; never committed",
            "shards_read": ["data/demo-00000-of-00003.parquet"],
            "shards_not_read": ["data/demo-00001-of-00003.parquet",
                                "data/demo-00002-of-00003.parquet"],
            "segments": ids,
            "drives": uniq_drives,
            "truth_grade": "pseudo-truth (comma INS/GNSS/vision pose); NOT survey-grade",
            "gnss_fix_time": GNSS_FIX_LATENCY_NOTE,
            "gnss_fix_latency_calibration_shards": "all three demo parquets (64 segments), "
                                                   "read by book/code/comma2k19_timing_audit.py; "
                                                   "this cache itself reads shard 0 only",
        },
        "record_facts": {
            "n_segments": len(ids), "n_drives": len(uniq_drives),
            "n_segments_hi_rate_gyro": n_hi,
            "n_segments_lo_rate_gyro": len(ids) - n_hi,
            "target_fs_hz": SEG_TARGET_FS_HZ,
            "n_inertial_samples": int(n_imu_total),
        },
        "measured_finding": (
            "The demo shard holds two logging configurations and the chronological drive "
            "order separates them perfectly: gyro native 10.02 Hz with no magnetometer on "
            "the 17 segments of 2018-07-27..2018-07-30, and 104.36 Hz with a magnetometer "
            "on the 5 segments of 2018-07-31..2018-08-01. Measured from the parquet "
            "timestamps this run. Any drive-level split must be checked against "
            "segment_config_group."),
    }, compress=True)


def main():
    build_uliss_gnss()
    build_uliss_track()
    build_uliss_track(*CASE_ROUTE, name="07_uliss_route_real",
                      purpose="Ch7 case-study outage route (sec:mm-case-study): the "
                              "HELD-OUT subject's longest walk, so the filter-level "
                              "head-to-head runs on a subject the model never saw")
    build_uliss_all_tracks()
    build_uliss_fair_baseline_routes()
    build_comma2k19_segment()
    build_comma2k19_can()
    build_comma2k19_can_pooled()
    build_comma2k19_routes()
    print("Done.")


if __name__ == "__main__":
    main()
