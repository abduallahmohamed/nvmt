"""comma2k19 (Schafer, Santana, Haden, Biasini 2018), comma.ai. MIT license
(verified `gh api repos/commaai/comma2k19/license` -> MIT). arXiv:1812.05752,
cite as `comma2k19` (book/refs.bib). 33 h of California I-280 highway commutes
on a comma EON: a road-facing camera + phone GPS + raw u-blox GNSS + a 9-axis
IMU, plus full CAN. The book's REAL vehicle-vibration anchor (Ch4, road/engine
vibration on a consumer accelerometer) and its car GNSS secondary (Ch6 loose EKF).

We read the Hugging Face mirror's demo parquet (`commaai/comma2k19`, split
`demo`), where each row is one ~1-minute segment carrying the segment's whole
`processed_log`: IMU, GNSS, CAN, and a globally-referenced pose. The full 100 GB
`raw_data/Chunk_*.zip` are NOT fetched; one 81 MB demo parquet holds 22 real
segments, cached by huggingface_hub locally and NEVER committed to the repo (only
small derived arrays a figure/test needs land under book/figures/data/).

On-disk facts confirmed by LOADING the demo parquet (not README prose), 2026-07-14:
  processed_log__IMU__accelerometer  (N,3) m/s^2, ~100 Hz. Device frame; the
      z-axis reads about -g at the level (gravity along +z), consistent with the
      book's FRD Down-axis convention (`sec:imu-frames`). Real road+engine
      vibration rides on top (per-axis std ~0.5-0.6 m/s^2, spectral content to
      ~15 Hz, bandlimited by the ~100 Hz ODR).
  processed_log__IMU__gyro           (N,3) rad/s. In the later evening drives it
      streams at ~100 Hz aligned with the accelerometer; in some daytime segments
      only ~10 Hz (with paired-duplicate timestamps). We resample gyro (and mag,
      when present) onto the accelerometer's own timestamp grid.
  processed_log__IMU__magnetometer   (N,3) MICROTESLA already (|m| ~ 48-70 uT,
      Earth-field + vehicle hard-iron scale), ~10 Hz, present only in some
      segments. NOTE: the dataset README labels the magnetic field "Tesla", but
      the mirror's values are physical uT (a Tesla reading would be ~5e-5) -- so
      NO 1e6 scaling is applied. Absent-mag segments load with mag=None.
  processed_log__GNSS__live_gnss_ublox (N,6) @5 Hz: columns
      [lat_deg, lon_deg, speed_ms, utc_time_ms, alt_m, bearing_deg].
      VERIFIED 2026-07-27 against the segment's own global_pose (col 2 tracks
      pose speed to a median 0.01 m/s; col 4 correlates 0.9993 with the
      pose-derived geodetic altitude; col 5 correlates 0.9997 with the
      pose-derived bearing) and against the dataset README's field tree. An
      EARLIER version of this loader read col 2 as the altitude, which is the
      SPEED -- fixed; the timestamp is in milliseconds here, though the README
      labels it seconds.
      FIX TIME (MAESTRO RULING RW2-R7, 2026-09-22): the log `__t` of a fix is its
      ARRIVAL time, not its validity time. `gnss['t_s']` is therefore arrival minus
      GNSS_FIX_LATENCY_S (0.0765 s), calibrated against the comma pose, pooled over
      64 segments (book/code/comma2k19_timing_audit.py). The uncorrected arrival
      stamp is kept as `gnss['t_arrival_s']`.
  processed_log__CAN__speed          (N,1) m/s, ~88 Hz. The vehicle-bus speed.
      NOT an independent signal: it equals the mean of the four wheel speeds to
      within 0.028 m/s (quantization) on every demo segment, so never present
      the two as separate sources.
  processed_log__CAN__wheel_speed    (N,4) m/s, ~88 Hz, [front_left,
      front_right, rear_left, rear_right]. The left/right assignment is
      VERIFIED physically, not taken from the README: regressing
      (v_right - v_left) on the FRD yaw rate over all 22 demo segments gives a
      slope of -1.596 m (corr -0.980), which is the vehicle's track width
      (published ~1.57 m), with the sign a right turn demands when +z is Down.
      Wheel odometry reads 0.8-1.2 % LOW against the global_pose speed on every
      segment -- a real measured scale error, not noise.
  processed_log__CAN__steering_angle (N,1) degrees, ~88 Hz, POSITIVE = LEFT
      turn (corr -0.94 against the FRD yaw rate). A bicycle model
      yaw = (v/L) tan(steer/ratio) reproduces the measured yaw rate at corr
      0.999 on the high-steering segments with ratio*L = 46.6 m.
  processed_log__CAN__radar          (N,7) [forward distance m, left distance m,
      relative speed m/s, nan, nan, CAN address, new_track flag]. Interleaved
      tracks, so the raw row rate is not a per-track rate.
  global_pose (@~20 Hz): frame_positions/velocities are ECEF (m, m/s),
      frame_orientations are unit quaternions, frame_gps_times are [week, tow_s].
      This is comma's tightly-coupled INS/GNSS/vision pose -- a PSEUDO-truth
      (uses strictly more information than a loose IMU+GPS EKF), disclosed as such,
      NOT independent survey-grade truth.

All of the IMU, GNSS and pose streams share one monotonic log clock (the `__t`
fields, seconds); this loader zeroes every stream at the segment's accelerometer
start so they line up for fusion.
"""
from pathlib import Path
from typing import Optional, Union

import numpy as np

from ..schema import IMUSample, DatasetNotFoundError

HF_REPO = "commaai/comma2k19"
DEMO_FILES = [f"data/demo-0000{k}-of-00003.parquet" for k in range(3)]

# Default worked segment: a later evening drive whose gyro + accel both stream at
# ~100 Hz AND that carries a magnetometer -- the richest full-9-axis example. Chosen
# by id (not row index) so it stays stable if the parquet is ever re-ordered.
DEFAULT_SEGMENT = "b0c9d2329ad1606b|2018-07-31--20-50-28/13"

# GNSS fix latency (MAESTRO RULING RW2-R7, user choice R2, 2026-09-22). A fix's log `__t` is
# when the message ARRIVED; the position is valid earlier. This constant is the least-squares
# lag that zeroes the mean along-track fix-minus-pose error, CALIBRATED AGAINST THE COMMA
# POSE (a pseudo-truth), POOLED OVER 64 SEGMENTS (all three demo parquets, 27349 fixes).
# Derivation: book/code/comma2k19_timing_audit.py; pinned by tests/test_comma2k19_timing.py.
# The fix's own UTC tag is NOT used: on the pose's GPS axis it overcorrects by ~0.10 s.
GNSS_FIX_LATENCY_S = 0.0765
# Populations behind the calibration, published with it (pinned by the same test):
AUDIT_N_SEGMENTS = 64                  # segments with >= 20 usable fixes, all three demo parquets
AUDIT_N_FIXES = 27349                  # fixes above 2 m/s pooled into the lag
AUDIT_N_SEGMENTS_INTERCEPT_FIT = 26    # segments with a speed span > 8 m/s (along = a + b*v fits)
GNSS_FIX_LATENCY_NOTE = ("gnss_t_s = log arrival time - 0.0765 s (GNSS_FIX_LATENCY_S), calibrated "
                         "against the comma pose, pooled over 64 segments; derivation "
                         "book/code/comma2k19_timing_audit.py (MAESTRO RULING RW2-R7). The "
                         "uncorrected arrival stamp is gnss_t_arrival_s.")

FETCH_INSTRUCTIONS = """\
comma2k19 demo parquet not found in the local cache and could not be fetched.
comma2k19 is MIT-licensed (Schafer et al. 2018, arXiv:1812.05752). The demo
parquet is ~81 MB and holds 22 one-minute segments. Fetch it with:

    from sim.loaders import fetch_comma2k19_demo
    path = fetch_comma2k19_demo()          # huggingface_hub, cached locally

or manually (huggingface-cli / a browser) from the Hugging Face dataset
`commaai/comma2k19`, file `data/demo-00000-of-00003.parquet`, and pass its
local path to load_comma2k19_segment(parquet_path=...).
"""


def fetch_comma2k19_demo(file_index: int = 0) -> Path:
    """Return a local path to one comma2k19 demo parquet, downloading it via
    huggingface_hub on first use (cached under the HF cache, NEVER committed).
    Raises DatasetNotFoundError with instructions if the fetch fails (offline)."""
    try:
        from huggingface_hub import hf_hub_download
    except ImportError as e:
        raise DatasetNotFoundError("huggingface_hub", FETCH_INSTRUCTIONS) from e
    try:
        p = hf_hub_download(HF_REPO, DEMO_FILES[file_index], repo_type="dataset")
    except Exception as e:  # offline / repo unreachable
        raise DatasetNotFoundError(DEMO_FILES[file_index], FETCH_INSTRUCTIONS) from e
    return Path(p)


def _read_parquet_rows(path: Path):
    import pyarrow.parquet as pq
    return pq.read_table(path).to_pylist()


def comma2k19_segment_ids(parquet_path: Optional[Union[str, Path]] = None,
                          file_index: int = 0) -> list:
    """List the segment ids present in a demo parquet (in file order)."""
    path = Path(parquet_path) if parquet_path else fetch_comma2k19_demo(file_index)
    return [r["segment_id"] for r in _read_parquet_rows(path)]


def _resample_to(t_src: np.ndarray, vals: np.ndarray, t_dst: np.ndarray) -> np.ndarray:
    """Linearly resample columns of `vals` (n_src, k) sampled at `t_src` onto the
    destination grid `t_dst`. Sorts + de-duplicates the source timestamps first
    (some comma segments log paired-duplicate gyro timestamps), which np.interp
    needs to be strictly increasing."""
    t_src = np.asarray(t_src, float).ravel()
    vals = np.atleast_2d(vals)
    if vals.shape[0] != t_src.shape[0] and vals.shape[1] == t_src.shape[0]:
        vals = vals.T
    order = np.argsort(t_src, kind="stable")
    t_src, vals = t_src[order], vals[order]
    keep = np.concatenate(([True], np.diff(t_src) > 0))
    t_src, vals = t_src[keep], vals[keep]
    out = np.empty((t_dst.shape[0], vals.shape[1]))
    for c in range(vals.shape[1]):
        out[:, c] = np.interp(t_dst, t_src, vals[:, c])
    return out


def _finite_channel(t: np.ndarray, v: np.ndarray):
    """Return (t, v) for a processed_log channel, or (None, None) if it is empty
    or entirely non-finite (some segments carry no magnetometer)."""
    if t is None or v is None:
        return None, None
    t = np.asarray(t, float).ravel()
    v = np.atleast_2d(np.asarray(v, float))
    if v.shape[0] == 1 and v.shape[1] != 1:
        v = v  # single row, keep 2d
    if t.shape[0] < 2 or not np.isfinite(v).any():
        return None, None
    return t, v


def _pick_row(segment, parquet_path, file_index, auto_fetch):
    """Resolve (parquet path, parquet row, row index) for a segment selector: a
    segment id string, an int row index, or None for `DEFAULT_SEGMENT`."""
    if parquet_path:
        path = Path(parquet_path)
        if not path.exists():
            raise DatasetNotFoundError(path, FETCH_INSTRUCTIONS)
    elif auto_fetch:
        path = fetch_comma2k19_demo(file_index)
    else:
        raise DatasetNotFoundError("comma2k19 demo parquet", FETCH_INSTRUCTIONS)

    rows = _read_parquet_rows(path)
    ids = [r["segment_id"] for r in rows]
    if segment is None:
        idx = ids.index(DEFAULT_SEGMENT) if DEFAULT_SEGMENT in ids else 0
    elif isinstance(segment, int):
        idx = segment
    else:
        if segment not in ids:
            raise ValueError(f"segment '{segment}' not in this parquet. Present:\n  "
                             + "\n  ".join(ids))
        idx = ids.index(segment)
    return path, rows[idx], idx


def _can_channels(log, t0: float) -> dict:
    """The vehicle-bus channels of one segment's processed_log, on the log clock
    zeroed at `t0` (the segment's accelerometer start, so CAN, IMU, GNSS and pose
    share one origin). Units and semantics are those verified in the module
    docstring; `speed_ms` is the mean of `wheel_speed_ms`, not a second source."""
    def ch(name):
        t = log.get(name + "__t")
        v = log.get(name + "__value")
        if t is None or v is None:
            return None, None
        t = np.asarray(t, float).ravel()
        v = np.atleast_2d(np.asarray(v, float))
        if v.shape[0] != t.shape[0] and v.shape[1] == t.shape[0]:
            v = v.T
        return t, v

    st, sv = ch("processed_log__CAN__speed")
    wt, wv = ch("processed_log__CAN__wheel_speed")
    at, av = ch("processed_log__CAN__steering_angle")
    rt, rv = ch("processed_log__CAN__radar")
    if st is None or wt is None or at is None:
        return {}
    # speed / wheel_speed / steering_angle share one bus clock but the steering
    # message can arrive one frame more or less often, so each keeps its own time.
    out = {
        "t_s": st - t0,
        "speed_ms": sv[:, 0],
        "wheel_t_s": wt - t0,
        "wheel_speed_ms": wv,
        "steering_t_s": at - t0,
        "steering_angle_deg": av[:, 0],
        "fs_hz": float(1.0 / np.median(np.diff(np.sort(st)))),
        "wheel_order": ("front_left", "front_right", "rear_left", "rear_right"),
        "units": "speed m/s, wheel_speed m/s, steering_angle deg (positive = left turn)",
        "note": "speed_ms == mean(wheel_speed_ms) to within 0.03 m/s (it IS the wheel "
                "mean, not an independent signal); wheel odometry reads 0.8-1.2 % low "
                "against global_pose speed.",
    }
    if rt is not None:
        out["radar_t_s"] = rt - t0
        out["radar"] = rv
        out["radar_columns"] = ("fwd_dist_m", "left_dist_m", "rel_speed_ms",
                               "nan", "nan", "can_address", "new_track")
    return out


def load_comma2k19_can(segment: Union[str, int, None] = None,
                       parquet_path: Optional[Union[str, Path]] = None,
                       file_index: int = 0,
                       auto_fetch: bool = True) -> dict:
    """The CAN channels of one segment only (no IMU/pose resampling), for the
    control-input material: wheel speed and steering angle as a vehicle's
    measured motion inputs. Times are zeroed at the accelerometer start so they
    line up with `load_comma2k19_segment`'s streams."""
    _, row, _ = _pick_row(segment, parquet_path, file_index, auto_fetch)
    log = row["log"]
    t0 = float(np.asarray(log["processed_log__IMU__accelerometer__t"], float).ravel()[0])
    can = _can_channels(log, t0)
    if not can:
        raise ValueError(f"segment '{row['segment_id']}' carries no CAN channels")
    can["segment_id"] = row["segment_id"]
    return can


def load_comma2k19_segment(segment: Union[str, int, None] = None,
                           parquet_path: Optional[Union[str, Path]] = None,
                           file_index: int = 0,
                           auto_fetch: bool = True) -> dict:
    """Load one comma2k19 segment. Returns a dict:

      imu   -- IMUSample (accel + gyro [+ mag when present], on the accelerometer's
               ~100 Hz grid; SI units, device frame per the module docstring)
      gnss  -- {'t_s','t_arrival_s','lat_deg','lon_deg','alt_m','speed_ms','bearing_deg',
               'unix_time_ms','raw_value'} @~5 Hz (u-blox live position fixes;
               times zeroed to the segment start; t_s = arrival - GNSS_FIX_LATENCY_S)
      can   -- {'t_s','speed_ms','wheel_speed_ms','steering_angle_deg', ...} @~88 Hz
               (vehicle-bus channels on their own clock; see `load_comma2k19_can`)
      pose  -- {'t_s','pos_ecef_m','vel_ecef_ms','quat_wxyz','gps_week','gps_tow_s'}
               comma's tightly-coupled INS/GNSS/vision PSEUDO-truth (@~20 Hz)
      meta  -- source / license / provenance / segment_id

    `segment` selects the row: a segment id string, an int row index, or None for
    the default full-9-axis highway segment. `parquet_path` uses a local file;
    otherwise the demo parquet is fetched (and cached) when `auto_fetch`.
    """
    path, row, idx = _pick_row(segment, parquet_path, file_index, auto_fetch)
    log = row["log"]

    def ch(name):
        return log.get(name + "__t"), log.get(name + "__value")

    at, av = ch("processed_log__IMU__accelerometer")
    accel_t = np.asarray(at, float).ravel()
    accel = np.atleast_2d(np.asarray(av, float))
    t0 = accel_t[0]
    t = accel_t - t0

    gt, gv = ch("processed_log__IMU__gyro")
    gyro = _resample_to(np.asarray(gt, float).ravel(), np.asarray(gv, float), accel_t)

    mt, mv = _finite_channel(*ch("processed_log__IMU__magnetometer"))
    mag = None if mt is None else _resample_to(mt, mv, accel_t)   # already microtesla

    fs_hz = float(1.0 / np.median(np.diff(accel_t)))
    imu = IMUSample(
        t=t, accel=accel, gyro=gyro, mag=mag, fs_hz=fs_hz,
        meta={
            "source": f"comma2k19 {row['segment_id']} (Schafer et al. 2018)",
            "license": "MIT", "cite_key": "comma2k19",
            "sensor": "comma EON (phone-class 9-axis IMU + u-blox GNSS)",
            "segment_id": row["segment_id"],
            "frame": "device frame (Sable: FRD); z reads ~-g at level (gravity +z Down), "
                     "consistent with book FRD sec:imu-frames",
            "units": "accel m/s^2, gyro rad/s, mag uT (already physical, NOT Tesla)",
            "note": "gyro (+ mag when present) linearly resampled onto the accelerometer's "
                    "~100 Hz timestamps; real road/engine vibration on the accelerometer.",
        },
    )

    ubt, ubv = ch("processed_log__GNSS__live_gnss_ublox")
    ub = np.atleast_2d(np.asarray(ubv, float))
    ubt = np.asarray(ubt, float).ravel()
    # Column order VERIFIED against global_pose + the README tree (module docstring):
    # [lat, lon, speed, utc_ms, alt, bearing]. Column 2 is the SPEED, not the altitude.
    gnss = {
        "t_s": ubt - t0 - GNSS_FIX_LATENCY_S,        # validity time (RW2-R7)
        "t_arrival_s": ubt - t0,                      # log arrival stamp, uncorrected
        "lat_deg": ub[:, 0], "lon_deg": ub[:, 1], "speed_ms": ub[:, 2],
        "unix_time_ms": ub[:, 3], "alt_m": ub[:, 4], "bearing_deg": ub[:, 5],
        "raw_value": ub,
    }

    pos = np.atleast_2d(np.asarray(log["global_pose__frame_positions"], float))
    vel = np.atleast_2d(np.asarray(log["global_pose__frame_velocities"], float))
    quat = np.atleast_2d(np.asarray(log["global_pose__frame_orientations"], float))
    pgps = np.atleast_2d(np.asarray(log["global_pose__frame_gps_times"], float))
    ptimes = np.asarray(log["global_pose__frame_times"], float).ravel()
    pose = {
        "t_s": ptimes - t0,
        "pos_ecef_m": pos, "vel_ecef_ms": vel, "quat_wxyz": quat,
        "gps_week": pgps[:, 0], "gps_tow_s": pgps[:, 1],
        "note": "tightly-coupled INS/GNSS/vision pose (PSEUDO-truth, comma Laika); "
                "NOT independent survey-grade truth.",
    }

    return {
        "imu": imu, "gnss": gnss, "pose": pose, "can": _can_channels(log, t0),
        "meta": {"segment_id": row["segment_id"], "license": "MIT",
                 "cite_key": "comma2k19", "parquet": str(path), "row_index": idx},
    }


def _selftest():
    """Fetch (or reuse) the demo parquet and check the schema mapping on the
    default 9-axis segment. Skips gracefully if offline."""
    try:
        seg = load_comma2k19_segment()
    except DatasetNotFoundError as e:
        print("comma2k19 selftest SKIPPED (offline / not cached):", e)
        return
    imu = seg["imu"]
    assert imu.accel.shape == (len(imu), 3) and imu.gyro.shape == (len(imu), 3)
    anorm = np.linalg.norm(imu.accel, axis=1)
    assert 9.0 < np.median(anorm) < 11.0, np.median(anorm)      # ~1 g
    if imu.mag is not None:
        mnorm = np.linalg.norm(imu.mag, axis=1)
        assert 30.0 < np.median(mnorm) < 90.0, np.median(mnorm)  # uT (NOT Tesla)
    g = seg["gnss"]
    assert 30 < g["lat_deg"].mean() < 40 and -125 < g["lon_deg"].mean() < -120  # CA I-280
    # Column order: speed against the pose truth, bearing in a compass range, and an
    # altitude that is an altitude (the pre-2026-07-27 bug put the speed here).
    sp_pose = np.linalg.norm(seg["pose"]["vel_ecef_ms"], axis=1)
    assert abs(np.median(g["speed_ms"]) - np.median(sp_pose)) < 1.0
    assert 0.0 <= np.nanmin(g["bearing_deg"]) and np.nanmax(g["bearing_deg"]) <= 360.0
    assert -100 < np.median(g["alt_m"]) < 4000
    can = seg["can"]
    assert can["wheel_speed_ms"].shape[1] == 4
    assert abs(can["speed_ms"] - can["wheel_speed_ms"].mean(axis=1)).max() < 0.05
    print(f"comma2k19 selftest OK: {seg['meta']['segment_id']}  n={len(imu)}  "
          f"fs={imu.fs_hz:.1f} Hz  |a| med={np.median(anorm):.2f} m/s^2  "
          f"mag={'uT '+format(np.median(np.linalg.norm(imu.mag,axis=1)),'.1f') if imu.mag is not None else 'none'}  "
          f"gnss n={len(g['t_s'])}")


if __name__ == "__main__":
    _selftest()
