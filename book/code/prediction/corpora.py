"""ONE way in to each corpus, for every `09p_*` emitter (`ch:motion-prediction`).

Five emitters need the same three things from two corpora: the inertial stream and
its fixes, a tracker run over them, and the truth the result is scored against. A
second copy of any of those is a second definition of the experiment, so they live
here and every emitter calls them.

THE PIN, AND WHY THIS FILE EXISTS AT ALL (MP-R14)
-------------------------------------------------
`sim/tracker.py` is hash-pinned: `ch13/cycles/*/06_gate_full_marginal_v2.json` stores
its SHA256 in a verified manifest, and `ch12/case/evaluation_cache.identity()` folds
the same hash into the key of 1582 committed scores. So the protocol's instruction to
"extend `run_comma2k19_cache` with `increments=`" cannot be followed literally. Every
helper that would have gone there lives here instead, and every piece of `sim.tracker`
it needs is imported BY NAME, so a removal upstream fails at import rather than
halfway through a filter run.

THE DIET, IN ONE PLACE (MP-R17)
-------------------------------
A BARE arm token is a TRACKER-FED arm: its anchor state comes from the Chapter 8
integrated tracker's posterior on the same record, run with all fixes present, with
the velocity taken from the run and NO acceleration passed, so
`sim.metrics.tracker_state_source` takes its own backward difference. An `oracle_`
arm is the same rung seeded from a backward difference of the REFERENCE, which no
deployed filter holds. `tracker_anchor` and `reference_anchor` are the two functions
that make that distinction, and they are the only two.

THE CAR TIMEBASE, MEASURED RATHER THAN ASSUMED
----------------------------------------------
`09p_comma2k19_routes_real` publishes `imu_fs_hz` from the MEDIAN sample spacing, and
on the 17 low-rate segments that is not the rate the samples actually arrive at: 27 %
of the decimated timestamps are spaced at roughly half the median, so 3307 samples
cover 60.0 s (an effective 55.1 Hz) while the published median rate is 50.10 Hz. The
five high-rate segments are clean (0 % short-spaced, 52.18 Hz throughout).

`make_windows` indexes by SAMPLE and converts with one nominal rate, and
`track_attitude` integrates the gyro at `1/fs`, so both quietly assume a uniform grid.
Feeding them the raw car timestamps would make a "1.0 s" low-rate window span about
0.91 s of wall time, and the window's own frame would be integrated on the wrong step.
So the WINDOW layer regrids each segment onto a uniform grid at its own published
rate, by linear interpolation of the already anti-alias-decimated stream, and says so.
The TRACKER layer does not: the filter consumes the raw timestamps, because it takes
`dt` from them sample by sample and is correct on an irregular grid. Loaders stay
raw-faithful; the conversion happens at the point of use and this docstring is the
record of which layer converts.
"""
import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from sim import learned_motion as L
from sim import metrics as MET
# Imported BY NAME: if any of these leaves `sim.tracker`, this module fails at
# import instead of halfway through a run.
from sim.tracker import (COMMA_CAR_CFG, COMMA_FIX_STD_M, GpsFix, comma2k19_fixes,
                         ecef_to_geodetic, geodetic_to_ned, init_attitude_ned)
from sim.cache import DATA_DIR

from . import core as C
from .tracker_ext import PriorInjectingEKF

# --------------------------------------------------------------------------
# pedestrian (ULISS)
# --------------------------------------------------------------------------

# The battery cache carries the inertial stream and the foot reference but NO GNSS,
# so a tracker-fed arm needs the per-route caches as well. Both are committed.
PED_TRACKS_CACHE = "07_uliss_tracks_real"
PED_ROUTE_CACHE = {
    "S1_TEST_02": "07_route_S1_T02_real",
    "S1_TEST_03": "07_route_S1_T03_real",
    "S2_TEST_04": "07_route_S2_T04_real",
    "S2_TEST_05": "07_route_S2_T05_real",
    "S2_TEST_06": "07_uliss_route_real",     # the Chapter 8 case study's own route
}
# ULISS is logged FLU; the book is FRD. `sim.learned_motion.ULISS_FRAME_SIGN` is the
# same triple and is imported rather than retyped.
ULISS_FLIP = np.asarray(L.ULISS_FRAME_SIGN, float)

_CASE_STUDY_PY = Path(__file__).resolve().parents[1] / "07_case_study.py"


def ped_cfg() -> dict:
    """The Chapter 8 case study's own tracker configuration, READ from its script.

    Not retyped. `07_case_study.CFG` is the loose-gate, higher-Q tuning Chapter 6
    measured ULISS needs, and a second literal copy of it here would be free to drift
    from the run every pedestrian number in Chapter 8 was produced by. The module name
    starts with a digit, so it is loaded by path; importing it executes only constants
    and a hash of three files.
    """
    spec = importlib.util.spec_from_file_location("_ch8_case_study", _CASE_STUDY_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.CFG)


@dataclass
class Record:
    """One scorable record from either corpus, in book-FRD, on one clock.

    `t_s`/`accel_ms2`/`gyro_rads` are the inertial stream as the filter eats it, on
    the source's OWN timestamps. `truth_t_s`/`truth_pos_m` are the reference, which
    is a foot-mounted solution on the pedestrian side and comma's own vision-aided
    INS/GNSS pose on the car side -- neither is survey truth, and `truth_grade` says
    which one this is in the words the cache publishes.
    """
    label: str
    corpus: str
    t_s: np.ndarray
    accel_ms2: np.ndarray
    gyro_rads: np.ndarray
    fixes: list
    truth_t_s: np.ndarray
    truth_pos_m: np.ndarray
    imu_fs_hz: float
    truth_grade: str
    q0: np.ndarray
    extra: dict = field(default_factory=dict)

    @property
    def truth_dt_s(self) -> float:
        return float(np.median(np.diff(self.truth_t_s)))

    def overlap_s(self):
        """The epochs where inertial data, fixes and reference all exist. Every
        placement grid is computed from THIS rather than from a literal: the foot
        reference starts at 44.4, 40.9, 39.6, 39.6 and -4.9 s on the five ULISS
        routes, so a hardcoded grid would score one route outside its own truth."""
        lo = max(float(self.t_s[0]), float(self.truth_t_s[0]),
                 float(self.fixes[0].t))
        hi = min(float(self.t_s[-1]), float(self.truth_t_s[-1]),
                 float(self.fixes[-1].t))
        return lo, hi


def load_ped_record(track: str) -> Record:
    """A held-out ULISS route: inertial stream, real NAV-PVT fixes and foot
    reference, with the FLU->FRD flip applied exactly where `07_case_study` applies
    it."""
    name = PED_ROUTE_CACHE.get(track)
    if name is None:
        raise KeyError(f"{track} has no route cache; known: "
                       f"{sorted(PED_ROUTE_CACHE)}")
    path = Path(DATA_DIR) / f"{name}.npz"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; it is a committed prepared "
                                "ULISS route cache")
    z = np.load(path, allow_pickle=True)
    t = np.asarray(z["imu_t_s"], float)
    acc = np.asarray(z["imu_accel_ms2"], float) * ULISS_FLIP
    gyr = np.asarray(z["imu_gyro_rads"], float) * ULISS_FLIP
    fixes = [GpsFix(t=float(z["gnss_t_s"][k]), pos_ned=z["gnss_pos_ned_m"][k],
                    pos_std=z["gnss_pos_std_m"][k],
                    vel_ned=z["gnss_vel_ned_ms"][k],
                    vel_std=np.full(3, float(z["gnss_vel_std_ms"][k])))
             for k in range(len(z["gnss_t_s"]))]
    foot = np.stack([np.asarray(z["foot_x_m"], float),
                     np.asarray(z["foot_y_m"], float)], axis=1)
    return Record(
        label=track, corpus="ped", t_s=t, accel_ms2=acc, gyro_rads=gyr, fixes=fixes,
        truth_t_s=np.asarray(z["foot_t_s"], float), truth_pos_m=foot,
        imu_fs_hz=float(z["imu_fs_hz"]),
        truth_grade="2-D foot-mounted reference solution, INDEPENDENT of the "
                    "filter's inputs but NOT survey truth: no NEES is claimed on "
                    "this corpus",
        q0=init_attitude_ned(acc[0]),
        extra={"route_cache": name, "n_fixes": len(fixes)})


def ped_tracks_for_windows(tracks: Sequence[str]) -> dict:
    """The battery-cache view `make_windows` and the Chapter 8 normaliser expect."""
    return MET.load_uliss_battery_tracks(
        Path(DATA_DIR) / f"{PED_TRACKS_CACHE}.npz", clip_to_imu=True,
        target_fs_hz=L.INPUT_FS_HZ, tracks=tuple(tracks))


# --------------------------------------------------------------------------
# car (comma2k19)
# --------------------------------------------------------------------------

CAR_CACHE = "09p_comma2k19_routes_real"
CAR_FRAME_SIGN = (1.0, 1.0, 1.0)        # already book FRD; no flip, unlike ULISS


def load_car_cache():
    """The committed comma2k19 multi-segment cache, REFUSED if it predates RW2-R7.

    comma2k19 logs each GNSS fix at its ARRIVAL. Since RW2-R7 the LOADER
    (`sim/loaders/comma2k19.py`) shifts `gnss_t_s` back by `GNSS_FIX_LATENCY_S`
    exactly once and the cache publishes the constant it used as
    `gnss_fix_latency_s`. This package consumes `gnss_t_s` as a validity time and
    NEVER subtracts the latency again. A cache without the key, or with a
    different constant, was built by a different loader and would silently score
    every tracker-fed car arm against arrival-stamped fixes, so it is refused.
    """
    from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_S
    path = Path(DATA_DIR) / f"{CAR_CACHE}.npz"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing; it is the committed prepared comma2k19 "
            "multi-segment cache (simulation-expert owns its emitter)")
    z = np.load(path, allow_pickle=True)
    if "gnss_fix_latency_s" not in z.files:
        raise RuntimeError(
            f"{path.name} carries no gnss_fix_latency_s: it predates RW2-R7 and its "
            "gnss_t_s are ARRIVAL stamps. Re-emit it through the current loader.")
    lat = float(z["gnss_fix_latency_s"])
    if abs(lat - GNSS_FIX_LATENCY_S) > 1e-12:
        raise RuntimeError(
            f"{path.name} applied a fix latency of {lat} s but the loader's constant "
            f"is {GNSS_FIX_LATENCY_S} s; one of them is stale")
    return z


def car_fix_time_disclosure(z=None) -> dict:
    """What every sidecar that renders a car number says about fix timing (RW2-R7).

    One function so the sentence cannot drift between five artifacts. The note is
    the LOADER's own `GNSS_FIX_LATENCY_NOTE`, quoted, not paraphrased, and the
    constant is read from the cache the numbers were computed from.
    """
    from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_NOTE
    z = load_car_cache() if z is None else z
    return {
        "gnss_fix_latency_s": float(z["gnss_fix_latency_s"]),
        "gnss_fix_latency_note": GNSS_FIX_LATENCY_NOTE,
        "applied_where": "once, in sim/loaders/comma2k19.py, before "
                         f"{CAR_CACHE}.npz was written; prediction/ consumes gnss_t_s "
                         "as the fix validity time and does NOT subtract it again",
        "ruling": "RW2-R7 (2026-09-22)",
    }


def car_tokens_for_drives(z, drives: Sequence[str],
                          config_group: str = "lo_rate_gyro") -> list:
    """Segment tokens belonging to the named DRIVES, restricted to one logging
    configuration.

    Both filters matter and MP-R16 is the reason. The split is by drive, because
    segments from one drive are minutes apart on the same road with the same traffic
    and the same calibration; and it is inside ONE configuration, because the
    chronological drive split separated the two logging configurations perfectly and
    therefore measured the hardware rather than generalisation.
    """
    tok = np.asarray(z["segment_tokens"], dtype=object).astype(str)
    drv = np.asarray(z["segment_drive_ids"], dtype=object).astype(str)
    grp = np.asarray(z["segment_config_group"], dtype=object).astype(str)
    want = set(str(d) for d in drives)
    sel = [i for i in range(tok.size)
           if drv[i] in want and (config_group is None or grp[i] == config_group)]
    return [str(tok[i]) for i in sel]


def car_tokens_in_group(z, config_group: str) -> list:
    tok = np.asarray(z["segment_tokens"], dtype=object).astype(str)
    grp = np.asarray(z["segment_config_group"], dtype=object).astype(str)
    return [str(tok[i]) for i in range(tok.size) if grp[i] == config_group]


def load_car_record(z, token: str) -> Record:
    """One comma2k19 segment as a `Record`, with the reference pose lowered into the
    same local tangent plane the fixes define.

    The anchor is the first FIX's geodetic position, exactly as
    `sim.tracker.run_comma2k19_cache` does it, so this record and every Chapter 7 car
    figure describe the car in the same frame.
    """
    def k(name):
        return z[f"{token}__{name}"]

    t = np.asarray(k("imu_t_s"), float)
    acc = np.asarray(k("imu_accel_ms2"), float)      # already book FRD
    gyr = np.asarray(k("imu_gyro_rads"), float)
    fixes, anchor = comma2k19_fixes(k("gnss_lat_deg"), k("gnss_lon_deg"),
                                    k("gnss_alt_m"), k("gnss_speed_ms"),
                                    k("gnss_bearing_deg"), k("gnss_t_s"))
    lat, lon, h = ecef_to_geodetic(np.asarray(k("pose_pos_ecef_m"), float))
    pose_ned = geodetic_to_ned(lat, lon, h, *anchor)
    # heading from the receiver's own first bearing, never from the reference pose
    q0 = init_attitude_ned(acc[0],
                           heading_rad=np.radians(float(k("gnss_bearing_deg")[0])))
    return Record(
        label=token, corpus="car", t_s=t, accel_ms2=acc, gyro_rads=gyr, fixes=fixes,
        truth_t_s=np.asarray(k("pose_t_s"), float),
        truth_pos_m=np.asarray(pose_ned, float)[:, :2],
        imu_fs_hz=float(k("imu_fs_hz")),
        truth_grade="PSEUDO-TRUTH: comma2k19's own vision-aided INS/GNSS pose, "
                    "which used the very satellite stream a dropout masks. Neither "
                    "NEES nor any independence claim is available on this corpus",
        q0=q0,
        extra={"segment_id": str(k("segment_id")),
               "drive_id": str(k("drive_id")),
               "config_group": str(k("config_group")),
               "anchor_lat_lon_h": np.asarray(anchor, float),
               "gnss_native_hz": float(k("gnss_native_hz")),
               "gyro_native_hz": float(k("gyro_native_hz")),
               "n_fixes": len(fixes)})


def timebase_report(rec: Record) -> dict:
    """What the sample clock ACTUALLY did, as keys rather than as an assumption.

    `imu_fs_hz` in the prepared caches is the MEDIAN spacing. On comma2k19's low-rate
    group the median and the mean disagree by 10 %, because 27 % of the decimated
    timestamps are short-spaced, and every sample-indexed window length inherits that
    disagreement. Publishing both is what lets a reader see it.
    """
    d = np.diff(np.asarray(rec.t_s, float))
    med = float(np.median(d))
    return {
        "imu_dt_median_s": med,
        "imu_dt_mean_s": float(np.mean(d)),
        "imu_fs_median_hz": 1.0 / med,
        "imu_fs_effective_hz": float((rec.t_s.size - 1)
                                     / (rec.t_s[-1] - rec.t_s[0])),
        "imu_frac_samples_short_spaced": float(np.mean(d < 0.9 * med)),
        "imu_n_samples": int(rec.t_s.size),
    }


def regrid_uniform(rec: Record, fs_hz: Optional[float] = None) -> dict:
    """The WINDOW layer's view: the same stream on a uniform grid at `fs_hz`.

    `make_windows` cuts by sample index and converts with one nominal rate, and
    `track_attitude` integrates the gyro at `1/fs`; both are correct only on a
    uniform grid. This interpolates the already anti-alias-decimated stream onto one,
    which is a resample of a filtered signal and is disclosed as such. It is NOT
    applied to the filter's input: the EKF takes `dt` from consecutive timestamps and
    is correct without it.
    """
    fs = float(rec.imu_fs_hz if fs_hz is None else fs_hz)
    t0, t1 = float(rec.t_s[0]), float(rec.t_s[-1])
    grid = t0 + np.arange(int(np.floor((t1 - t0) * fs)) + 1) / fs
    grid = grid[grid <= t1 + 1e-12]
    acc = np.stack([np.interp(grid, rec.t_s, rec.accel_ms2[:, c])
                    for c in range(3)], axis=1)
    gyr = np.stack([np.interp(grid, rec.t_s, rec.gyro_rads[:, c])
                    for c in range(3)], axis=1)
    return {"t_s": np.asarray(rec.truth_t_s, float),
            "pos_m": np.asarray(rec.truth_pos_m, float),
            "imu_t_s": grid, "accel_ms2": acc, "gyro_rads": gyr,
            "imu_fs_hz": fs}


def windows_for_records(records: Sequence[Record], *, stride_s: float,
                        fs_hz: Optional[float] = None,
                        frame_sign=None):
    """`(WindowSet, tracks)` over a set of records that share one sample rate.

    The `tracks` mapping is returned because `head.forecast_targets` needs exactly
    the view the windows were cut from; rebuilding it at the call site is how the
    inputs and the targets end up describing two slightly different streams.

    Records are grouped by the caller, never here: MP-R16 fixes the window length in
    SAMPLES at each configuration's own decimated rate, so mixing two rates in one
    call would silently give one group windows of the wrong duration. `window_s` is
    set to the EXACT duration `L` samples span at that rate, so the forecast anchor
    (`t_start + window_s`) lands on a real sample rather than between two.
    """
    if not records:
        raise ValueError("no records to window")
    fs = float(fs_hz if fs_hz is not None else records[0].imu_fs_hz)
    sign = (np.asarray(L.ULISS_FRAME_SIGN, float) if frame_sign is None
            else np.asarray(frame_sign, float))
    n_samples = int(round(L.WINDOW_S * fs))
    window_s = n_samples / fs
    tracks = {}
    for rec in records:
        if abs(rec.imu_fs_hz - fs) > 1e-6 and fs_hz is None:
            raise ValueError(
                f"{rec.label} runs at {rec.imu_fs_hz:.4f} Hz but the window set is "
                f"being cut at {fs:.4f} Hz; group records by configuration first "
                "(MP-R16: window length is in samples at each group's own rate)")
        tracks[rec.label] = (regrid_uniform(rec, fs) if rec.corpus == "car"
                             else _ped_track_view(rec))
    ws = L.make_windows(tracks, window_s=window_s, stride_s=stride_s,
                        frame_sign=sign, nominal_fs_hz=fs)
    return ws, tracks


def car_token_split(z, split):
    """The drive-level car split, resolved to SEGMENT TOKENS inside the homogeneous
    low-rate group (MP-R16).

    Two levels of the same split, and both are needed: the drive level is what makes
    it a holdout, and the token level is what the window guards and the loaders index
    by. Returning one object built from the other means they cannot disagree.
    """
    from .head import Split
    train = car_tokens_for_drives(z, split.train)
    val = car_tokens_for_drives(z, split.val)
    test = car_tokens_for_drives(z, split.test)
    overlap = (set(train) & set(val)) | (set(train) & set(test)) | (set(val) & set(test))
    if overlap:
        raise ValueError(f"the car split resolves to overlapping segments {sorted(overlap)}")
    if not (train and val and test):
        raise ValueError(f"the car split resolved to empty partitions: "
                         f"{len(train)}/{len(val)}/{len(test)} segments")
    return Split(train=tuple(train), val=tuple(val), test=tuple(test),
                 level=split.level, provisional=split.provisional,
                 source=split.source + " (resolved to lo_rate_gyro segment tokens)")


_PED_TRACK_VIEW_CACHE = {}


def _ped_track_view(rec: Record) -> dict:
    """The battery-cache view of a pedestrian route, which is what the Chapter 8
    backbone was trained on. Read from the battery cache rather than rebuilt from the
    route cache, so the head sees exactly the stream Chapter 8's windows were cut
    from."""
    if rec.label not in _PED_TRACK_VIEW_CACHE:
        _PED_TRACK_VIEW_CACHE.update(ped_tracks_for_windows((rec.label,)))
    return _PED_TRACK_VIEW_CACHE[rec.label]


# --------------------------------------------------------------------------
# the tracker run, and the two anchors
# --------------------------------------------------------------------------

def run_tracker(rec: Record, cfg: dict, *, fixes: Optional[list] = None,
                prior_hook=None, increments=None, retain_pv: bool = True):
    """The Chapter 8 integrated tracker over one record.

    `PriorInjectingEKF` with `prior_hook=None` is `LooselyCoupledEKF` bit for bit
    (pinned by a test on both the plain and the cloning arms), so every arm of every
    Chapter 9 emitter goes through this one call and the no-forecast arm is not a
    different code path from the forecast arms.
    """
    use = sorted(rec.fixes if fixes is None else fixes, key=lambda f: f.t)
    if not use:
        raise ValueError(f"{rec.label}: a tracker run needs at least one fix to "
                         "initialise position and velocity from")
    ekf = PriorInjectingEKF(**cfg)
    return ekf.run(rec.t_s, rec.gyro_rads, rec.accel_ms2, use, q0=rec.q0,
                   p0=use[0].pos_ned, v0=use[0].vel_ned, increments=increments,
                   retain_pv_covariance=retain_pv, prior_hook=prior_hook)


TRACKER_DIET = ("Ch8 integrated tracker posterior on the same record, all fixes "
                "present: velocity from the run, NO acceleration passed, so "
                "sim.metrics.tracker_state_source takes its own backward difference "
                "(MP-R17). This is the state a deployed system holds")
REFERENCE_DIET = ("backward difference of the REFERENCE (ORACLE): no deployed filter "
                  "holds the reference's velocity, and handing it to a kinematic "
                  "rung flatters that rung by more than most model choices are worth")


def tracker_anchor(res, *, label: str = TRACKER_DIET, back_s: float = 1.0):
    """The FAIR anchor (MP-R17): a real filter's posterior at the anchor time.

    Position and velocity variances come from the filter's own `P_diag`, and the
    position/velocity CROSS block from `P_pv` when the run retained it. The cross
    block is what makes `disp_anchor_cross_m2` the real hazard block of
    `sec:mp-prior` rather than a row of zeros; omitting it is an approximation that
    understates the hazard, so it is passed whenever it exists.

    No acceleration is passed, deliberately. `tracker_state_source` then takes a
    backward difference of the tracker's own velocity, which is what a deployed
    filter can do; passing the reference's acceleration would reintroduce exactly the
    diet leak MP-R17 exists to close.
    """
    pv = None
    if getattr(res, "P_pv", None) is not None:
        pv = np.asarray(res.P_pv, float)[:, 0:2, 3:5]
    return C.anchor_from_arrays(
        np.asarray(res.t, float), np.asarray(res.vel, float)[:, :2],
        acc_ms2=None,
        pos_var=np.asarray(res.P_diag, float)[:, 0:2],
        vel_var=np.asarray(res.P_diag, float)[:, 3:5],
        pos_vel_cov=pv, back_s=back_s, label=label)


def reference_anchor(rec: Record, *, label: str = REFERENCE_DIET,
                     pos_var: float = 1.0, vel_var: float = 0.04,
                     back_s: float = 1.0):
    """The ORACLE anchor: the reference's own differentiated velocity, with a stated
    constant uncertainty because a reference publishes none. It is a DIET, never a
    baseline; whether it bounds the tracker-fed twin from ABOVE is measured per corpus
    and printed, because on a foot-mounted reference it does not (MP-R17, MP-R18)."""
    t = np.asarray(rec.truth_t_s, float)
    pos = np.asarray(rec.truth_pos_m, float)[:, :2]
    dt = float(np.median(np.diff(t)))
    vel = np.gradient(pos, dt, axis=0)
    return C.anchor_from_arrays(
        t, vel, acc_ms2=None,
        pos_var=np.full((t.size, 2), float(pos_var)),
        vel_var=np.full((t.size, 2), float(vel_var)),
        back_s=back_s, label=label)


def tracker_velocity_for_tuning(res) -> tuple:
    """`(vel_2d, dt)` on the tracker's own grid, for `core.tune_rung_q`.

    MP-R17 freezes every rung's process noise on the VALIDATION record, and a rung
    tuned on the tracker's velocity while being SEEDED from the tracker's velocity is
    one diet rather than two. The oracle twins tune on the reference for the same
    reason.
    """
    t = np.asarray(res.t, float)
    return np.asarray(res.vel, float)[:, :2], float(np.median(np.diff(t)))


def reference_velocity_for_tuning(rec: Record) -> tuple:
    t = np.asarray(rec.truth_t_s, float)
    dt = float(np.median(np.diff(t)))
    return np.gradient(np.asarray(rec.truth_pos_m, float)[:, :2], dt, axis=0), dt


__all__ = [
    "CAR_CACHE", "CAR_FRAME_SIGN", "COMMA_CAR_CFG", "COMMA_FIX_STD_M",
    "PED_ROUTE_CACHE", "PED_TRACKS_CACHE", "REFERENCE_DIET", "Record",
    "TRACKER_DIET", "car_fix_time_disclosure", "car_token_split",
    "car_tokens_for_drives", "car_tokens_in_group",
    "load_car_cache", "load_car_record", "load_ped_record", "ped_cfg",
    "ped_tracks_for_windows", "reference_anchor", "reference_velocity_for_tuning",
    "regrid_uniform", "run_tracker", "timebase_report", "tracker_anchor",
    "tracker_velocity_for_tuning", "windows_for_records",
]
