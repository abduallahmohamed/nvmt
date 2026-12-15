"""Earable IMU-Based Indoor Positioning dataset (2026). Zenodo record
20594004, DOI 10.5281/zenodo.20594004. **CC-BY-4.0**, verified from the
Zenodo API's own structured license field (`metadata.license.id ==
"cc-by-4.0"`), not README prose. Cite as `earable2026` (book/refs.bib).

The book's carry-mode + slow-walking supplement to ULISS (Ch7). It is the
only cleared set that records FIVE mount points simultaneously on one
walker, and the only one with a labelled stop-and-go condition:

    im948_a / im948_b     two im948 9-axis modules, one per ear
    dot_a   / dot_b       two Xsens DOT modules, one per ear
    iphone                iPhone 13 Pro in a trouser POCKET (5 trials only)

**EVALUATION ONLY** (MAESTRO RULING CH7-R4.3): never a training source, so
the train/test split stays trivially clean.

Ground truth is a 6-DOF RTAB-Map pose (position + quaternion) whose
timestamps are QUANTISED TO INTEGER SECONDS in this exported product, with
about 4 rows sharing each integer second (and some seconds missing
entirely). This loader therefore does NOT invent sub-second truth times: it
returns the raw rows plus a per-second CENTROID series (`sec_t_s`,
`sec_pos_m`), which is what the book's speed statistics use -- the centroid
of the rows inside second k estimates the position at the centre of that
second, so consecutive centroids give a 1 Hz displacement with no
sub-second assumption beyond "the rows inside a second are spread across
it". A `sec_gap_after` flag marks where a second is missing so nothing is
differenced across a hole.

UNITS -- every one of these was settled by loading the files and
cross-checking, because the column names are not all truthful:

  im948   `acc_*_mps2`        m/s^2 (gravity included; median |a| ~9.6)
          `free_acc_*_mps2`   m/s^2, gravity removed
          `angular_vel_*_dps` **degrees/s**, as labelled -> converted to rad/s
          `mag_*_au`          ARBITRARY units (|m| ~ 61), NOT microtesla
  Xsens   `acc_*_mps2`        m/s^2 (verified against the file's own dv/dt)
   DOT    `angular_vel_*_dps` **radians/s -- the `_dps` suffix is WRONG**
                              (verified against the file's own delta
                              quaternion: |omega|/(dq-rate) = 1.0001, and
                              against the im948 on the same head: 1.40 vs
                              1.31 rad/s p90 on the same trial)
          `mag_*_au`          ARBITRARY units (|m| ~ 1.1), NOT microtesla
  iPhone  `un_acc_*`          TOTAL acceleration in **g** (median 0.997)
          `acc_*`             USER acceleration in **m/s^2** -- the two
                              accelerometer column sets in the SAME FILE are
                              in DIFFERENT units (verified: high-passed
                              un_acc over acc = 0.107 ~ 1/9.81)
          `gyro_*`            rad/s;  `mag_*`  microtesla (|m| ~ 47)

Because neither ear magnetometer is in physical microtesla, `IMUSample.mag`
is left None for those mounts (the raw counts travel in `.truth`/`.meta`
instead) -- the book never plots an uncalibrated magnetometer as microtesla.

There is NO participant/subject field anywhere in the exported product and
no README, so this loader makes no subject claim: treat the whole set as
effectively one operator until the paper says otherwise.

Layout (the extracted `Exported data` directory, pointed at by
`EARABLE_ROOT` or the local cache):

    Exported data/Ground-truth/<trial>.csv       #timestamp,x,y,z,qx,qy,qz,qw
    Exported data/IMU/<device>/<trial>.csv       60 Hz, shared Timestamp grid
    Exported data/iPhone IMU/<trial>.csv         ~67 Hz, own clock
"""
import os
import re
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Union

import numpy as np

from ..schema import IMUSample, DatasetNotFoundError

ZENODO_RECORD_ID = "20594004"
ZENODO_DOI = "10.5281/zenodo.20594004"
LICENSE = "CC-BY-4.0"
CITE_KEY = "earable2026"
EXPORTED_ZIP = "Exported data.zip"
G0 = 9.80665                    # standard gravity, for the iPhone's g-unit column

# mount key -> (subdirectory, gyro unit scale to rad/s, description)
MOUNTS: Dict[str, dict] = {
    "im948_a": {"dir": "IMU/IMU_im948_V3_11_63_8D_CA_4A_BE_B9", "gyro_to_rads": np.pi / 180.0,
                "sensor": "im948 9-axis, ear", "mag": "arbitrary units"},
    "im948_b": {"dir": "IMU/IMU_im948_V3_11_CB_F6_46_C4_64_4F", "gyro_to_rads": np.pi / 180.0,
                "sensor": "im948 9-axis, other ear", "mag": "arbitrary units"},
    "dot_a":   {"dir": "IMU/XsensDOT_Xsens_DOT_D422CD00652E", "gyro_to_rads": 1.0,
                "sensor": "Xsens DOT, ear", "mag": "arbitrary units"},
    "dot_b":   {"dir": "IMU/XsensDOT_Xsens_DOT_D422CD0068D5", "gyro_to_rads": 1.0,
                "sensor": "Xsens DOT, other ear", "mag": "arbitrary units"},
    "iphone":  {"dir": "iPhone IMU", "gyro_to_rads": 1.0,
                "sensor": "iPhone 13 Pro, trouser pocket", "mag": "microtesla"},
}

FETCH_INSTRUCTIONS = f"""\
Earable dataset not found. It is CC-BY-4.0 (Zenodo {ZENODO_DOI}); the
'{EXPORTED_ZIP}' product is ~126 MB:

    from sim.loaders import fetch_earable_exported
    root = fetch_earable_exported()          # -> <cache>/Exported data

or manually:

    curl -L -o "{EXPORTED_ZIP}" \\
      "https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/{EXPORTED_ZIP}/content"
    unzip "{EXPORTED_ZIP}"

then set EARABLE_ROOT to the extracted 'Exported data' directory (or pass
it as `root_dir`). Cache dir defaults to ~/.cache/nvmt/earable
(override NVMT_EARABLE_DIR).
"""


def earable_cache_dir() -> Path:
    d = os.environ.get("NVMT_EARABLE_DIR")
    p = Path(d) if d else Path.home() / ".cache" / "nvmt" / "earable"
    p.mkdir(parents=True, exist_ok=True)
    return p


def earable_root(root_dir: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the 'Exported data' directory: explicit argument, then
    $EARABLE_ROOT, then the local cache."""
    for cand in (root_dir, os.environ.get("EARABLE_ROOT"),
                 earable_cache_dir() / "Exported data"):
        if not cand:
            continue
        p = Path(cand)
        if (p / "Ground-truth").is_dir():
            return p
        if (p / "Exported data" / "Ground-truth").is_dir():
            return p / "Exported data"
    raise DatasetNotFoundError(root_dir or "$EARABLE_ROOT", FETCH_INSTRUCTIONS)


def fetch_earable_exported(cache_dir: Optional[Union[str, Path]] = None,
                           timeout_s: float = 600.0) -> Path:
    """Download + extract the ~126 MB `Exported data.zip` into the local
    cache (never the repo) and return the extracted directory."""
    cdir = Path(cache_dir) if cache_dir else earable_cache_dir()
    out = cdir / "Exported data"
    if (out / "Ground-truth").is_dir():
        return out
    url = (f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
           f"/files/{urllib.parse.quote(EXPORTED_ZIP)}/content")
    zpath = cdir / EXPORTED_ZIP
    try:
        if not zpath.exists() or zpath.stat().st_size == 0:
            with urllib.request.urlopen(url, timeout=timeout_s) as r, open(zpath, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(cdir)
    except Exception as e:
        raise DatasetNotFoundError(out, FETCH_INSTRUCTIONS) from e
    return out


# --------------------------------------------------------------------------
# trial names + conditions
# --------------------------------------------------------------------------
def normalize_trial(name: str) -> str:
    """Canonical key for a trial across directories. The exported product is
    inconsistent: the ground-truth folder writes `direct_all` where the IMU
    folders write `direction_all`, capitalisation varies ('Circle' vs
    'circle'), and the repetition index is 2 or 3 digits."""
    s = str(name).lower()
    if s.endswith(".csv"):
        s = s[:-4]

    s = s.replace("_direct_", "_direction_")
    s = re.sub(r"_(\d+)$", lambda m: "_" + m.group(1).zfill(3), s)
    return s


def parse_trial_conditions(name: str) -> dict:
    """Conditions ARE the filename in this dataset. Tokens (verbatim, no
    interpretation invented): path shape, head-motion flag, a `GT` flag whose
    meaning the exported product never documents, stop-and-go flag, speed
    label, direction, repetition."""
    s = normalize_trial(name)
    shape = s.split("_", 1)[0]
    def tok(pat, default=None):
        m = re.search(pat, s)
        return m.group(1) if m else default
    return {
        "trial": s,
        "shape": shape,                                   # circle|rectangular|straight|long
        "head_motion": tok(r"head_(no|yes|all)"),
        "gt_flag": tok(r"gt_(no|yes|all)"),               # undocumented in the product
        "stop_and_go": tok(r"stop(no|yes)"),              # None on the 'long' trials
        "speed": tok(r"speed_(normal|fast|all)"),
        "direction": tok(r"direction_(clock|counterclock|return|all)"),
        "rep": tok(r"_(\d{3})$"),
    }


def earable_trials(root_dir: Optional[Union[str, Path]] = None,
                   mount: str = "dot_a", require_truth: bool = True) -> List[dict]:
    """List the trials available for one mount, with their parsed conditions."""
    root = earable_root(root_dir)
    mdir = root / MOUNTS[mount]["dir"]
    truth = {normalize_trial(p.name): p for p in (root / "Ground-truth").glob("*.csv")}
    out = []
    for p in sorted(mdir.glob("*.csv")):
        key = normalize_trial(p.name)
        if require_truth and key not in truth:
            continue
        c = parse_trial_conditions(p.name)
        c["imu_path"] = p
        c["truth_path"] = truth.get(key)
        out.append(c)
    return out


# --------------------------------------------------------------------------
# readers
# --------------------------------------------------------------------------
def _read_csv_named(path: Path):
    with open(path, encoding="utf-8-sig") as fh:
        hdr = fh.readline().strip().split(",")
    a = np.genfromtxt(path, delimiter=",", skip_header=1, encoding="utf-8-sig")
    a = np.atleast_2d(a)
    return {c: i for i, c in enumerate(hdr)}, a


def load_earable_ground_truth(path: Union[str, Path]) -> dict:
    """Parse one RTAB-Map ground-truth CSV (`#timestamp,x,y,z,qx,qy,qz,qw`).

    Returns the raw rows AND the per-second centroid series the book's
    statistics use:
      t_int_s (N,)   the integer-second stamps as recorded (NOT sub-second)
      pos_m (N,3), quat_xyzw (N,4)
      sec_t_s (M,)   one entry per DISTINCT second (centre-of-second estimate)
      sec_pos_m (M,3), sec_n (M,)  centroid position + rows that formed it
      sec_gap_after (M,) bool  True where the next second is missing
      duration_s, n_seconds_missing
    """
    a = np.atleast_2d(np.genfromtxt(str(path), delimiter=",", comments="#"))
    t = a[:, 0]
    pos = a[:, 1:4]
    quat = a[:, 4:8]
    secs, idx, counts = np.unique(t, return_inverse=True, return_counts=True)
    cen = np.zeros((secs.size, 3))
    for k in range(3):
        cen[:, k] = np.bincount(idx, weights=pos[:, k], minlength=secs.size) / counts
    gap_after = np.zeros(secs.size, bool)
    gap_after[:-1] = np.diff(secs) > 1
    return {
        "t_int_s": t, "pos_m": pos, "quat_xyzw": quat,
        "sec_t_s": secs, "sec_pos_m": cen, "sec_n": counts, "sec_gap_after": gap_after,
        "duration_s": float(t[-1] - t[0]),
        "n_seconds_missing": int((secs[-1] - secs[0] + 1) - secs.size),
        "quantisation": "timestamps are integer seconds in this exported product; "
                        "sec_* is the per-second centroid (centre-of-second estimate)",
        "source": "RTAB-Map 6-DOF pose",
    }


def load_earable_trial(trial: str, mount: str = "dot_a",
                       root_dir: Optional[Union[str, Path]] = None,
                       with_truth: bool = True) -> dict:
    """Load one Earable trial at one mount point.

    Returns {"imu": IMUSample, "truth": dict|None, "conditions": dict, "meta": dict}.
    Gyro is converted to rad/s per the VERIFIED per-device unit (see the
    module docstring); accelerometer is m/s^2 including gravity for every
    mount, so the same downstream code works across mounts. NaN rows (rare,
    median 0.1 %, from radio dropouts) are left in place and counted in
    `meta['nan_fraction']` rather than silently interpolated.
    """
    if mount not in MOUNTS:
        raise ValueError(f"unknown mount '{mount}'; known: {sorted(MOUNTS)}")
    root = earable_root(root_dir)
    key = normalize_trial(trial)
    mdir = root / MOUNTS[mount]["dir"]
    hit = next((p for p in mdir.glob("*.csv") if normalize_trial(p.name) == key), None)
    if hit is None:
        raise DatasetNotFoundError(mdir / f"{trial}.csv", FETCH_INSTRUCTIONS)
    ci, a = _read_csv_named(hit)
    spec = MOUNTS[mount]

    if mount == "iphone":
        t = a[:, ci["seconds_elapsed"]]
        # un_acc_* is the TOTAL acceleration but in g (verified) -> m/s^2
        accel = np.stack([a[:, ci[f"un_acc_{c}"]] for c in "xyz"], axis=1) * G0
        gyro = np.stack([a[:, ci[f"un_gyro_{c}"]] for c in "xyz"], axis=1)
        mag = np.stack([a[:, ci[f"mag_{c}"]] for c in "xyz"], axis=1)      # microtesla
        user_accel = np.stack([a[:, ci[f"acc_{c}"]] for c in "xyz"], axis=1)   # already m/s^2
        extra = {"user_accel_ms2": user_accel}
        mag_out, mag_note = mag, "microtesla (physical)"
    else:
        t = a[:, 0] - a[0, 0]
        accel = np.stack([a[:, ci[f"acc_{c}_mps2"]] for c in "xyz"], axis=1)
        gyro = np.stack([a[:, ci[f"angular_vel_{c}_dps"]] for c in "xyz"], axis=1) \
            * spec["gyro_to_rads"]
        mag_counts = np.stack([a[:, ci[f"mag_{c}_au"]] for c in "xyz"], axis=1)
        extra = {"mag_arbitrary_units": mag_counts}
        if "free_acc_x_mps2" in ci:
            extra["free_accel_ms2"] = np.stack(
                [a[:, ci[f"free_acc_{c}_mps2"]] for c in "xyz"], axis=1)
        if "dv_x_mps" in ci:
            extra["delta_v_ms"] = np.stack([a[:, ci[f"dv_{c}_mps"]] for c in "xyz"], axis=1)
            extra["delta_q_wxyz"] = np.stack(
                [a[:, ci[f"dq_{c}"]] for c in ("w", "x", "y", "z")], axis=1)
        if "quaternion_w" in ci:
            extra["quat_wxyz"] = np.stack(
                [a[:, ci[f"quaternion_{c}"]] for c in ("w", "x", "y", "z")], axis=1)
        mag_out, mag_note = None, "arbitrary units (NOT microtesla) -> truth['mag_arbitrary_units']"

    dt = np.diff(t)
    fs = float(1.0 / np.median(dt)) if dt.size else 0.0
    nan_frac = float(np.isnan(accel).any(axis=1).mean())
    imu = IMUSample(
        t=t, accel=accel, gyro=gyro, mag=mag_out, fs_hz=fs,
        truth=extra,
        meta={"source": f"Earable {key} [{mount}]", "license": LICENSE,
              "cite_key": CITE_KEY, "sensor": spec["sensor"], "mount": mount,
              "units": f"accel m/s^2 (gravity included), gyro rad/s, mag {mag_note}",
              "gyro_source_unit": ("deg/s (label correct)" if spec["gyro_to_rads"] != 1.0
                                   else "rad/s (the file's `_dps` label is wrong)"
                                   if mount != "iphone" else "rad/s"),
              "nan_fraction": nan_frac,
              "role": "EVALUATION ONLY (CH7-R4.3) -- never a training source"},
    )
    truth = None
    if with_truth:
        tp = next((p for p in (root / "Ground-truth").glob("*.csv")
                   if normalize_trial(p.name) == key), None)
        if tp is not None:
            truth = load_earable_ground_truth(tp)
    return {"imu": imu, "truth": truth, "conditions": parse_trial_conditions(hit.name),
            "meta": {"license": LICENSE, "cite_key": CITE_KEY, "doi": ZENODO_DOI,
                     "mount": mount, "trial": key,
                     "subjects": "not stated anywhere in the exported product; "
                                 "treat as one operator"}}


def earable_second_speed(truth: dict) -> dict:
    """1 Hz speed from the per-second truth centroids, gap-aware.

    Consecutive centroids are one second apart by construction, so
    speed = |centroid(k+1) - centroid(k)| / 1 s with NO sub-second
    assumption beyond the rows inside a second being spread across it.
    Segments spanning a missing second are dropped, not interpolated.
    Returns t_s (mid-interval), speed_ms, horizontal speed, and the
    dropped-interval count.
    """
    s, p, gap = truth["sec_t_s"], truth["sec_pos_m"], truth["sec_gap_after"]
    ok = ~gap[:-1]
    d = np.diff(p, axis=0)[ok]
    dt = np.diff(s)[ok]
    return {"t_s": (s[:-1][ok] + 0.5 * dt), "dt_s": dt,
            "speed_ms": np.linalg.norm(d, axis=1) / dt,
            "speed_horiz_ms": np.linalg.norm(d[:, :2], axis=1) / dt,
            "n_dropped_intervals": int((~ok).sum())}


def _selftest():
    try:
        root = earable_root()
    except DatasetNotFoundError as e:
        print("earable selftest SKIPPED (not present):", e.path)
        return
    trials = earable_trials(root_dir=root, mount="dot_a")
    assert len(trials) >= 30, len(trials)
    d = load_earable_trial(trials[0]["trial"], mount="dot_a", root_dir=root)
    imu, truth = d["imu"], d["truth"]
    anorm = np.linalg.norm(imu.accel, axis=1)
    assert 8.5 < np.nanmedian(anorm) < 11.0, np.nanmedian(anorm)
    assert 55.0 < imu.fs_hz < 65.0, imu.fs_hz
    # the two devices on the same head must agree on |omega| once units are fixed
    a = load_earable_trial(trials[0]["trial"], "dot_a", root)["imu"]
    b = load_earable_trial(trials[0]["trial"], "im948_a", root)["imu"]
    pa = np.nanpercentile(np.linalg.norm(a.gyro, axis=1), 90)
    pb = np.nanpercentile(np.linalg.norm(b.gyro, axis=1), 90)
    assert abs(pa - pb) / max(pa, pb) < 0.25, (pa, pb)
    sp = earable_second_speed(truth)
    assert 0.1 < np.median(sp["speed_ms"]) < 2.0, np.median(sp["speed_ms"])
    print(f"earable selftest OK: {len(trials)} trials; {d['conditions']['trial']} "
          f"n={len(imu)} fs={imu.fs_hz:.2f} Hz median|a|={np.nanmedian(anorm):.2f} m/s^2; "
          f"|omega|p90 dot_a={pa:.3f} im948_a={pb:.3f} rad/s; "
          f"truth {truth['duration_s']:.0f} s, {truth['n_seconds_missing']} s missing, "
          f"median speed {np.median(sp['speed_ms']):.2f} m/s")


if __name__ == "__main__":
    _selftest()
