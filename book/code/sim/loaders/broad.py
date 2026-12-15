"""BROAD -- Berlin Robust Orientation estimation Assessment Dataset
(Laidig, Caruso, Cereatti, Seel 2021), TU Berlin. DOI 10.3390/data6070072.
CC-BY-4.0 (verified `gh api repos/dlaidig/broad/license` -> cc-by-4.0;
example code dual MIT/CC-BY-4.0). Cite as `laidig2021broad` (book/refs.bib).

The book's Ch2 magnetometer online-calibration real anchor. A myon aktos-t
9-axis IMU (accel/gyro/mag) recorded at TU Berlin against OptiTrack optical
ground truth. Unlike ULISS, BROAD's magnetometer is already in physical
microtesla, so NO unit conversion is needed -- the fields map straight onto
the common `IMUSample` schema.

Each trial `.mat` (from `data_mat/`) carries, self-documented in its own
`info` string field (the units are stated there verbatim, not assumed):
  imu_gyr        (N,3) rad/s   -> IMUSample.gyro
  imu_acc        (N,3) m/s^2   -> IMUSample.accel
  imu_mag        (N,3) uT      -> IMUSample.mag   (already physical, no scale)
  opt_quat       (N,4) unit quaternion, SCALAR-FIRST (w,x,y,z), wrt an ENU
                 reference frame (optical attitude truth) -- stored in
                 .truth as both the raw (w,x,y,z) array and a scipy
                 scalar-last (x,y,z,w) copy ready for scipy Rotation.
  opt_pos        (N,3) m       -> .truth["opt_pos_m"]
  movement       (N,) bool     -> IMUSample.static_mask is its logical NOT
                 (movement==True marks the samples BROAD says to score;
                 outside it the optical quaternion can be NaN).
  sampling_rate  scalar Hz (285.714... = 2000/7; the paper rounds to 286.3)

Site: TU Berlin, ~52.512 N, 13.327 E (used for the WMM Berlin reference in
`sim.wmm.berlin_field`). Recording epoch ~2021.35.

Fetch: each trial is a ~3-10 MB `.mat` on GitHub raw. `fetch_broad_trial`
downloads on demand into a local cache (default `~/.cache/nvmt/broad`,
override `NVMT_BROAD_DIR`) -- the raw files are NOT committed to the repo
(only the small DERIVED arrays a figure needs are cached under
book/figures/data/). We deliberately read the `.mat` (via scipy.io.loadmat)
rather than the `.hdf5` twin, so h5py is not a dependency.
"""
import os
import urllib.request
from pathlib import Path
from typing import Optional, Union

import numpy as np

from ..schema import IMUSample, DatasetNotFoundError

# All 39 BROAD trials (the `data_mat/` file stems, without the `.mat`).
# Indexed by the short name too, so a script can say "attached_magnet_5cm".
TRIALS = [
    "01_undisturbed_slow_rotation_A", "02_undisturbed_slow_rotation_B",
    "03_undisturbed_slow_rotation_C", "04_undisturbed_slow_rotation_with_breaks_A",
    "05_undisturbed_slow_rotation_with_breaks_B", "06_undisturbed_fast_rotation_A",
    "07_undisturbed_fast_rotation_B", "08_undisturbed_fast_rotation_with_breaks_A",
    "09_undisturbed_fast_rotation_with_breaks_B", "10_undisturbed_slow_translation_A",
    "11_undisturbed_slow_translation_B", "12_undisturbed_slow_translation_C",
    "13_undisturbed_slow_translation_with_breaks_A", "14_undisturbed_slow_translation_with_breaks_B",
    "15_undisturbed_fast_translation_A", "16_undisturbed_fast_translation_B",
    "17_undisturbed_fast_translation_with_breaks_A", "18_undisturbed_fast_translation_with_breaks_B",
    "19_undisturbed_slow_combined_240s", "20_undisturbed_slow_combined_360s",
    "21_undisturbed_fast_combined", "22_undisturbed_fast_combined_240s",
    "23_undisturbed_fast_combined_360s", "24_disturbed_tapping_A", "25_disturbed_tapping_B",
    "26_disturbed_phone_vibration_A", "27_disturbed_phone_vibration_B",
    "28_disturbed_stationary_magnet_A", "29_disturbed_stationary_magnet_B",
    "30_disturbed_stationary_magnet_C", "31_disturbed_stationary_magnet_D",
    "32_disturbed_attached_magnet_1cm", "33_disturbed_attached_magnet_2cm",
    "34_disturbed_attached_magnet_3cm", "35_disturbed_attached_magnet_4cm",
    "36_disturbed_attached_magnet_5cm", "37_disturbed_office_A", "38_disturbed_office_B",
    "39_disturbed_mixed",
]

# Recording site (for the WMM Berlin reference cross-check).
BERLIN_LAT_DEG = 52.512
BERLIN_LON_DEG = 13.327
BROAD_EPOCH_DECIMAL_YEAR = 2021.35

_RAW_BASE = "https://raw.githubusercontent.com/dlaidig/broad/master/data_mat"

FETCH_INSTRUCTIONS = """\
BROAD trial not found in the local cache and could not be fetched.
BROAD is CC-BY-4.0 (Laidig et al. 2021, doi:10.3390/data6070072). Each
trial is a ~3-10 MB .mat file. Fetch one by name, e.g.:

    from sim.loaders import fetch_broad_trial
    path = fetch_broad_trial("36_disturbed_attached_magnet_5cm")

or download manually into the cache dir (default ~/.cache/nvmt/broad,
override with NVMT_BROAD_DIR):

    curl -L -o 36_disturbed_attached_magnet_5cm.mat \\
        https://raw.githubusercontent.com/dlaidig/broad/master/data_mat/36_disturbed_attached_magnet_5cm.mat
"""


def broad_cache_dir() -> Path:
    """Local cache directory for downloaded raw BROAD .mat files.
    Override with the NVMT_BROAD_DIR env var. Never committed to the repo."""
    d = os.environ.get("NVMT_BROAD_DIR")
    p = Path(d) if d else Path.home() / ".cache" / "nvmt" / "broad"
    p.mkdir(parents=True, exist_ok=True)
    return p


def resolve_trial_name(name: str) -> str:
    """Accept a full stem ('36_disturbed_attached_magnet_5cm'), a bare index
    ('36'), or a suffix ('attached_magnet_5cm') and return the full stem."""
    name = str(name)
    if name in TRIALS:
        return name
    # numeric index prefix (e.g. "36" or "5")
    for t in TRIALS:
        if t.split("_", 1)[0] == name.zfill(2):
            return t
    # unique suffix match (e.g. "attached_magnet_5cm")
    hits = [t for t in TRIALS if t.endswith(name) or name in t]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        raise ValueError(f"Ambiguous BROAD trial '{name}': matches {hits}")
    raise ValueError(f"Unknown BROAD trial '{name}'. Known stems:\n  " + "\n  ".join(TRIALS))


def fetch_broad_trial(name: str, cache_dir: Optional[Union[str, Path]] = None,
                      timeout_s: float = 60.0) -> Path:
    """Return a local path to a BROAD trial `.mat`, downloading it into the
    cache on first use. `name` may be a full stem, index, or suffix (see
    `resolve_trial_name`). Small (~3-10 MB), CC-BY-4.0, so auto-fetch is fine;
    the raw file is cached locally, never committed."""
    stem = resolve_trial_name(name)
    cdir = Path(cache_dir) if cache_dir else broad_cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    path = cdir / f"{stem}.mat"
    if path.exists() and path.stat().st_size > 0:
        return path
    url = f"{_RAW_BASE}/{stem}.mat"
    tmp = path.with_suffix(".mat.part")
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as r, open(tmp, "wb") as f:
            f.write(r.read())
        tmp.replace(path)
    except Exception as e:  # network unavailable / offline build
        if tmp.exists():
            tmp.unlink()
        raise DatasetNotFoundError(path, FETCH_INSTRUCTIONS) from e
    return path


def load_broad_trial(name_or_path: Union[str, Path],
                     cache_dir: Optional[Union[str, Path]] = None,
                     movement_only: bool = False,
                     auto_fetch: bool = True) -> IMUSample:
    """Load one BROAD trial as an `IMUSample`.

    `name_or_path` is either a direct path to a `.mat` file, or a trial name
    (full stem / index / suffix) resolved against the local cache (fetched on
    demand if `auto_fetch`). If `movement_only`, the sample is sliced to the
    contiguous movement span BROAD marks for error scoring.

    The magnetometer is already in microtesla -- no conversion. Optical
    attitude truth (opt_quat) and position (opt_pos) travel in `.truth`.
    """
    from scipy.io import loadmat

    p = Path(name_or_path)
    if p.suffix == ".mat" or p.exists():
        if not p.exists():
            raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
        path = p
        stem = p.stem
    else:
        stem = resolve_trial_name(str(name_or_path))
        cdir = Path(cache_dir) if cache_dir else broad_cache_dir()
        path = cdir / f"{stem}.mat"
        if not path.exists():
            if auto_fetch:
                path = fetch_broad_trial(stem, cache_dir=cache_dir)
            else:
                raise DatasetNotFoundError(path, FETCH_INSTRUCTIONS)

    d = loadmat(path)
    gyro = np.asarray(d["imu_gyr"], dtype=float)     # rad/s
    accel = np.asarray(d["imu_acc"], dtype=float)    # m/s^2
    mag = np.asarray(d["imu_mag"], dtype=float)      # uT (already physical)
    quat_wxyz = np.asarray(d["opt_quat"], dtype=float)   # scalar-first (w,x,y,z), wrt ENU
    opt_pos = np.asarray(d["opt_pos"], dtype=float)      # m
    movement = np.asarray(d["movement"], dtype=float).ravel().astype(bool)
    fs_hz = float(np.asarray(d["sampling_rate"]).ravel()[0])
    info = str(np.asarray(d["info"]).ravel()[0]) if "info" in d else ""

    n = accel.shape[0]
    t = np.arange(n) / fs_hz

    # scipy Rotation wants scalar-LAST (x,y,z,w); BROAD stores scalar-first.
    quat_xyzw = quat_wxyz[:, [1, 2, 3, 0]]

    sample = IMUSample(
        t=t, accel=accel, gyro=gyro, mag=mag, fs_hz=fs_hz,
        static_mask=~movement,   # True where BROAD is NOT in the movement phase
        truth={
            "opt_quat_wxyz": quat_wxyz,        # optical attitude truth (scalar-first, ENU)
            "opt_quat_xyzw": quat_xyzw,        # same, scipy scalar-last
            "opt_pos_m": opt_pos,
            "movement": movement,
        },
        meta={
            "source": f"BROAD {stem} (Laidig et al. 2021)",
            "license": "CC-BY-4.0",
            "cite_key": "laidig2021broad",
            "sensor": "myon aktos-t (9-axis)",
            "trial": stem,
            "site_lat_deg": BERLIN_LAT_DEG, "site_lon_deg": BERLIN_LON_DEG,
            "epoch_decimal_year": BROAD_EPOCH_DECIMAL_YEAR,
            "units": "gyro rad/s, accel m/s^2, mag uT (all physical, no conversion)",
            "quat_convention": "opt_quat is scalar-first (w,x,y,z) wrt ENU; "
                               "truth['opt_quat_xyzw'] is scipy scalar-last",
            "info": info,
        },
    )
    if movement_only:
        idx = np.where(movement)[0]
        i0, i1 = int(idx[0]), int(idx[-1]) + 1
        sample = sample.slice(i0, i1)
    return sample


def _selftest():
    """Fetch (or reuse) one small rotation trial and check the schema mapping.
    Skips gracefully with a message if the file can't be fetched (offline)."""
    try:
        s = load_broad_trial("01_undisturbed_slow_rotation_A")
    except DatasetNotFoundError as e:
        print("broad selftest SKIPPED (offline / not cached):", e.path)
        return
    assert s.mag is not None and s.mag.shape == (len(s), 3)
    assert s.accel.shape == (len(s), 3) and s.gyro.shape == (len(s), 3)
    assert abs(s.fs_hz - 2000.0 / 7.0) < 1e-3, s.fs_hz
    mnorm = np.linalg.norm(s.mag, axis=1)
    anorm = np.linalg.norm(s.accel, axis=1)
    assert 30.0 < np.median(mnorm) < 60.0, np.median(mnorm)   # Earth-field scale (uT)
    assert 9.0 < np.median(anorm) < 11.0, np.median(anorm)    # ~1 g (m/s^2)
    q = s.truth["opt_quat_xyzw"]
    fin = np.isfinite(q).all(axis=1)
    assert abs(np.linalg.norm(q[fin], axis=1).mean() - 1.0) < 1e-3   # unit quats
    print(f"broad selftest OK: {s.meta['trial']}  n={len(s)}  fs={s.fs_hz:.4f} Hz  "
          f"median |mag|={np.median(mnorm):.2f} uT  median |acc|={np.median(anorm):.2f} m/s^2")


if __name__ == "__main__":
    _selftest()
