"""TUM Visual-Inertial Dataset (TU Munich, Schubert et al. 2018, IROS) --
`imu-static` (long stationary log, purpose-built for Allan-variance/noise-
density estimation) and `imu-calib` (rapid 6-DOF excitation) sequences.

License: CC BY 4.0 (verified on the official page, cvg.cit.tum.de/data/
datasets/visual-inertial-dataset); accompanying tooling BSD-2-Clause.
Cite as `schubert2018tumvi` (book/refs.bib). Commercial-safe.

Real on-disk formats (confirmed 2026-07-05 by fetching the actual files,
not just the dataset-page prose):

  imu-static  -- a SINGLE ~4.8 GB float64 .npy file,
      "https://cdn2.vision.in.tum.de/tumvi/imu_static/dataset-calib-imu-static2.npy"
      md5 a1c62269c620a77b7c4b902887a26f54, shape (79964381, 8), columns
      [t_seconds, gx, gy, gz (rad/s), ax, ay, az (m/s^2), temperature_C],
      t starting at 0, dt ~ 0.005016 s (~199.4 Hz actual, not exactly 200).
      NOT bundled in the book repo (too large) -- point users at the URL;
      this loader reads a local copy (or a local byte-range prefix of it).

  imu-calib   -- EuRoC-style per-sequence archive (dataset-calib-imuN_512_16
      .tar, N=1..4), extract just:
        mav0/imu0/data.csv   -- "#timestamp [ns], w_RS_S_{x,y,z} [rad s^-1],
                                 a_RS_S_{x,y,z} [m s^-2]"
        mav0/mocap0/data.csv -- motion-capture pose ground truth (position +
                                 quaternion), optional, not required for cal.
        dso/imu_config.yaml  -- the AUTHORS' OWN published Allan-derived
                                 noise numbers for this IMU unit (both raw
                                 and "inflated for Kalibr" versions) -- use
                                 these as the real-anchor reference numbers.
"""
from pathlib import Path
from typing import Optional, Union
import numpy as np
import yaml

from ..schema import IMUSample, DatasetNotFoundError

STATIC_URL = "https://cdn2.vision.in.tum.de/tumvi/imu_static/dataset-calib-imu-static2.npy"
STATIC_MD5 = "a1c62269c620a77b7c4b902887a26f54"
STATIC_SIZE_BYTES = 5_117_720_464

STATIC_INSTRUCTIONS = f"""\
TUM VI 'imu-static' not found locally. Fetch it (CC BY 4.0, ~4.8 GB, DO NOT
commit it to the book repo -- keep it in a local data cache directory):

    curl -L -o dataset-calib-imu-static2.npy {STATIC_URL}
    # verify: md5 {STATIC_MD5}

The file is a single 111-hour stationary log; for a quicker/partial fetch
(e.g. the first ~20 hours, plenty for Allan variance out to ~1e4 s tau),
use an HTTP range request instead of the full file:

    curl -L -r 0-1999999999 -o dataset-calib-imu-static2_prefix.npy {STATIC_URL}

Then call load_tumvi_imu_static(path, max_samples=...) (max_samples limits
how much of a full/local file is read into memory; a byte-range prefix is
NOT a valid standalone .npy -- read it with `load_tumvi_imu_static_prefix()`
instead, which parses the header once and reads raw float64 rows directly).
"""

IMU_CALIB_URL_TMPL = ("https://cdn2.vision.in.tum.de/tumvi/exported/euroc/512_16/"
                      "dataset-calib-imu{n}_512_16.tar")
IMU_CALIB_INSTRUCTIONS = """\
TUM VI 'imu-calib' sequence not found locally. Fetch ONE of the four
calibration sequences (CC BY 4.0, ~600 MB each, EuRoC/DSO tar layout) and
extract just the IMU (+ optional mocap) CSVs, e.g.:

    curl -L -o dataset-calib-imu1_512_16.tar \\
        https://cdn2.vision.in.tum.de/tumvi/exported/euroc/512_16/dataset-calib-imu1_512_16.tar
    tar -xf dataset-calib-imu1_512_16.tar \\
        dataset-calib-imu1_512_16/mav0/imu0/data.csv \\
        dataset-calib-imu1_512_16/mav0/mocap0/data.csv \\
        dataset-calib-imu1_512_16/dso/imu_config.yaml

Then pass the extracted sequence's directory to load_tumvi_imu_calib().
"""


def _npy_header_offset(f) -> tuple:
    """Parse a .npy header, return (data_offset_bytes, shape, dtype_str)."""
    magic = f.read(6)
    assert magic == b"\x93NUMPY", "not a .npy file"
    major, minor = f.read(1), f.read(1)
    major = major[0]
    if major == 1:
        hlen = int.from_bytes(f.read(2), "little")
        header = f.read(hlen)
        offset = 10 + hlen
    else:
        hlen = int.from_bytes(f.read(4), "little")
        header = f.read(hlen)
        offset = 12 + hlen
    d = eval(header.decode("latin1"))  # numpy's own header format (trusted local file)
    return offset, d["shape"], d["descr"]


def load_tumvi_imu_static(npy_path: Union[str, Path], max_samples: Optional[int] = None
                          ) -> IMUSample:
    """Load the full (or a bounded prefix of the) TUM VI imu-static log.
    `max_samples` caps how many rows are materialized in memory (the full
    file is ~80M rows / 4.8 GB) -- use it, Allan variance at large tau
    does not need the entire 111-hour log. Works on either the complete
    .npy file OR a valid byte-range PREFIX saved with `dd`/`curl -r` as
    long as it starts at byte 0 (the header + N complete rows)."""
    npy_path = Path(npy_path)
    if not npy_path.exists():
        raise DatasetNotFoundError(npy_path, STATIC_INSTRUCTIONS)

    with open(npy_path, "rb") as f:
        offset, shape, descr = _npy_header_offset(f)
        assert descr == "<f8" and shape[1] == 8, f"unexpected TUM VI static format {descr} {shape}"
        f.seek(0, 2)
        file_size = f.tell()
        n_rows_available = (file_size - offset) // (8 * 8)
        n = shape[0] if max_samples is None else min(max_samples, shape[0])
        n = min(n, n_rows_available)
        f.seek(offset)
        arr = np.frombuffer(f.read(n * 8 * 8), dtype="<f8").reshape(n, 8)

    t = arr[:, 0].copy()
    gyro = arr[:, 1:4].copy()
    accel = arr[:, 4:7].copy()
    temp = arr[:, 7].copy()
    fs_hz = float(1.0 / np.median(np.diff(t)))
    return IMUSample(
        t=t - t[0], accel=accel, gyro=gyro, temperature_C=temp, fs_hz=fs_hz,
        static_mask=np.ones(n, dtype=bool),
        meta={"source": "TUM VI imu-static (Schubert et al. 2018)",
              "license": "CC BY 4.0", "cite_key": "schubert2018tumvi",
              "file": str(npy_path), "n_loaded": n, "n_total_in_file": int(shape[0]),
              "n_total_hours": shape[0] / fs_hz / 3600.0},
    )


def load_tumvi_imu_calib(sequence_dir: Union[str, Path]) -> dict:
    """Load one `dataset-calib-imuN_512_16` sequence directory (after
    extracting at least `mav0/imu0/data.csv`; `mav0/mocap0/data.csv` and
    `dso/imu_config.yaml` are used if present). Returns dict with keys
    'imu' (IMUSample), 'mocap' (dict of arrays or None), 'reference_noise'
    (the authors' own published Allan-derived numbers, or None).
    """
    seq_dir = Path(sequence_dir)
    imu_csv = seq_dir / "mav0" / "imu0" / "data.csv"
    if not imu_csv.exists():
        raise DatasetNotFoundError(imu_csv, IMU_CALIB_INSTRUCTIONS)

    data = np.genfromtxt(imu_csv, delimiter=",", skip_header=1)
    t_ns = data[:, 0]
    gyro = data[:, 1:4]
    accel = data[:, 4:7]
    t = (t_ns - t_ns[0]) * 1e-9
    fs_hz = float(1.0 / np.median(np.diff(t)))
    imu = IMUSample(
        t=t, accel=accel, gyro=gyro, fs_hz=fs_hz,
        meta={"source": "TUM VI imu-calib (Schubert et al. 2018)",
              "license": "CC BY 4.0", "cite_key": "schubert2018tumvi",
              "file": str(imu_csv)},
    )

    mocap = None
    mocap_csv = seq_dir / "mav0" / "mocap0" / "data.csv"
    if mocap_csv.exists():
        m = np.genfromtxt(mocap_csv, delimiter=",", skip_header=1)
        mocap = {"t": (m[:, 0] - t_ns[0]) * 1e-9, "position": m[:, 1:4], "quat_wxyz": m[:, 4:8]}

    reference_noise = None
    cfg_path = seq_dir / "dso" / "imu_config.yaml"
    if cfg_path.exists():
        with open(cfg_path) as f:
            reference_noise = yaml.safe_load(f)
        reference_noise["_provenance"] = ("TUM VI authors' own Allan-variance fit on "
                                           "dataset-calib-imu-static2.bag (full range); "
                                           "see dso/imu_config.yaml comments for the "
                                           "un-inflated vs Kalibr-inflated values.")

    return {"imu": imu, "mocap": mocap, "reference_noise": reference_noise}
