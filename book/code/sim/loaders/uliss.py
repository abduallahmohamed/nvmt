"""ULISS Pedestrian Inertial Navigation Dataset (Fu 2023, GEOLOC lab,
Univ. Gustave Eiffel), DOI 10.57745/ZCBIIB. Etalab Open License 2.0
(~CC-BY 2.0 equivalent, commercial-safe with attribution). Cite as
`fu2023uliss` (book/refs.bib). Handheld Xsens MTi-7 IMU+mag @200Hz
(mag @100Hz), barometer, GNSS NAV-PVT fixes @~1Hz (RXM-RAWX raw
observables @~5Hz), foot-mounted reference trajectory.
6 tracks (S1/TEST_01..03, S2/TEST_04..06) -- real pedestrian PDR anchor,
and the book's magnetometer/WMM-norm placement example.

Real on-disk layout (confirmed 2026-07-05 by extracting the actual
archive, not just the README):

    <root>/Geoloc_ds022023/S{1,2}/TEST_0{n}/
        raw_measurement/{acceleration,rotation,magnetic,pressure,temperature}.csv
            columns: tow, nano [, x, y, z | p | t]   (accel m/s^2, gyro rad/s,
            mag in the sensor's native units -- calibrate via Mag_Calib below
            before trusting magnitude; accel/rotation ~200 Hz, magnetic
            ~100 Hz, pressure ~50 Hz, temperature ~1 Hz -- NOT sample-aligned
            across channels, this loader resamples gyro/mag/temperature onto
            the accelerometer's own timestamp grid via linear interpolation)
        raw_measurement/gnss.ubx                      (raw u-blox binary: NAV-PVT position/
            velocity fixes @~1Hz parsed by load_uliss_gnss; RXM-RAWX raw observables
            @~5Hz enumerated only -- tight coupling is a later chapter)
        Mag_Calib/{Ainv.mat, Bias.mat}                 (factory mag calibration)
        ground_truth/{gt_trajectory.csv, stride_instants.csv}  (foot-mounted reference)

Fetch instructions (Etalab-2.0, ~26 MB total, small enough to keep local):
    curl -L -o Geoloc_ds022023.7z \\
        "https://entrepot.recherche.data.gouv.fr/api/access/datafile/163262"
    # md5 58f6ec6c40cc9feaf3b43d8bdea14184
    python3 -c "import py7zr; py7zr.SevenZipFile('Geoloc_ds022023.7z').extractall('.')"
    # then extract the nested S1.7z / S2.7z the same way
"""
from pathlib import Path
from typing import Optional, Union
import numpy as np

from ..schema import IMUSample, DatasetNotFoundError
from . import ubx

FETCH_INSTRUCTIONS = """\
ULISS track not found locally. Fetch the ~26 MB archive (Etalab Open
License 2.0, DOI 10.57745/ZCBIIB) and extract it (nested 7z archives
need py7zr: `pip install py7zr`):

    curl -L -o Geoloc_ds022023.7z \\
        "https://entrepot.recherche.data.gouv.fr/api/access/datafile/163262"
    python3 -c "
import py7zr
py7zr.SevenZipFile('Geoloc_ds022023.7z').extractall('extracted')
py7zr.SevenZipFile('extracted/Geoloc_ds022023/S1.7z').extractall('extracted/Geoloc_ds022023')
py7zr.SevenZipFile('extracted/Geoloc_ds022023/S2.7z').extractall('extracted/Geoloc_ds022023')
"

Then pass the extracted 'Geoloc_ds022023' directory as `root_dir` to
load_uliss_track(root_dir, subject='S1', test='TEST_01').
"""


def _read_csv(path: Path) -> np.ndarray:
    return np.genfromtxt(path, delimiter=",", skip_header=1)


def _tow(arr: np.ndarray) -> np.ndarray:
    """tow (int seconds) + nano (ns) -> continuous GPS seconds-of-week."""
    return arr[:, 0] + arr[:, 1] * 1e-9


def load_uliss_gnss(ubx_path: Union[str, Path],
                    imu_gps_tow_start_s: Optional[float] = None) -> dict:
    """Parse a ULISS `gnss.ubx` into loosely-coupled GNSS fixes.

    Decodes the NAV-PVT messages (~1 Hz u-blox position/velocity solutions) into
    SI arrays, and enumerates the rest of the message mix (RXM-RAWX raw observables,
    NAV-SAT, NAV-DOP, ...) as counts only -- the raw observables belong to the later
    tight-coupling chapter. Returns a dict:

      t_gps_s      (N,)  GPS time of week, seconds
      t_s          (N,)  time aligned to the IMU start (== t_gps_s - imu_gps_tow_start_s),
                         present only when `imu_gps_tow_start_s` is given
      lat_deg, lon_deg   (N,)  WGS84 position
      height_m           (N,)  height above the WGS84 ellipsoid, metres
      height_msl_m       (N,)  height above mean sea level (geoid), metres
      vel_ned_ms   (N,3) velocity in local NED, m/s
      gspeed_ms    (N,)  2-D ground speed, m/s
      hacc_m, vacc_m     (N,)  horizontal / vertical position accuracy (1-sigma), m
      sacc_ms            (N,)  speed accuracy (1-sigma), m/s
      head_mot_deg, head_acc_deg  (N,)  heading of motion + its accuracy, degrees
      fix_type     (N,)  u-blox fix code (0 no-fix, 2 2D, 3 3D)
      num_sv       (N,)  satellites used
      pdop         (N,)  position dilution of precision
      message_counts     dict  the whole UBX message mix (RXM-RAWX etc.)
      meta               source / license / provenance

    hAcc/vAcc/sAcc are exactly the per-fix measurement noise a loose EKF wires into
    its R; fix_type/num_sv/pdop drive the outlier gate. No-fix epochs are kept.
    """
    p = Path(ubx_path)
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    data = p.read_bytes()
    fixes = ubx.parse_nav_pvt(data)
    counts = ubx.count_messages(data)
    out = dict(fixes)
    utc0 = out.pop("utc0", None)
    if imu_gps_tow_start_s is not None:
        out["t_s"] = out["t_gps_s"] - float(imu_gps_tow_start_s)
    out["message_counts"] = counts
    out["meta"] = {
        "source": "ULISS gnss.ubx NAV-PVT (Fu 2023)",
        "license": "Etalab Open License 2.0", "cite_key": "fu2023uliss",
        "receiver": "u-blox (Xsens MTi-7 host log)", "utc0": utc0,
        "n_navpvt": int(out["fix_type"].shape[0]),
        "note": "NAV-PVT decoded (loose-EKF measurement + hAcc/vAcc/sAcc = R). "
                "RXM-RAWX raw observables present but enumerated only (tight coupling later).",
    }
    return out


def load_uliss_track(root_dir: Union[str, Path], subject: str = "S1",
                      test: str = "TEST_01") -> dict:
    """Load one ULISS track. Returns a dict:
      imu        -- IMUSample (accel + gyro + mag + temperature_C, all
                     resampled onto the accelerometer's native timestamps)
      gnss       -- NAV-PVT position/velocity fixes from gnss.ubx (see
                     `load_uliss_gnss`), time-aligned to the IMU start; None if
                     the .ubx is absent. The loosely-coupled EKF measurement + R.
      pressure   -- {'t':, 'p':} raw, native ~50 Hz grid (not resampled)
      mag_calib  -- {'Ainv': (3,3), 'Bias': (3,1)} factory magnetometer cal
      ground_truth -- {'trajectory': {'t','pos_x','pos_y'}, 'stride_instants': {...}}
      meta       -- source/license/track metadata
    """
    test_dir = Path(root_dir) / subject / test
    raw = test_dir / "raw_measurement"
    accel_csv = raw / "acceleration.csv"
    if not accel_csv.exists():
        raise DatasetNotFoundError(accel_csv, FETCH_INSTRUCTIONS)

    accel_raw = _read_csv(accel_csv)
    gyro_raw = _read_csv(raw / "rotation.csv")
    mag_raw = _read_csv(raw / "magnetic.csv")
    temp_raw = _read_csv(raw / "temperature.csv")

    t_accel = _tow(accel_raw)
    t0 = t_accel[0]
    t_accel = t_accel - t0
    accel = accel_raw[:, 2:5]

    def _resample(raw_arr, ncols):
        t_src = _tow(raw_arr) - t0
        vals = raw_arr[:, 2:2 + ncols]
        out = np.empty((t_accel.shape[0], ncols))
        for c in range(ncols):
            out[:, c] = np.interp(t_accel, t_src, vals[:, c])
        return out

    gyro = _resample(gyro_raw, 3)
    mag = _resample(mag_raw, 3)
    temp = _resample(temp_raw, 1)[:, 0]

    fs_hz = float(1.0 / np.median(np.diff(t_accel)))
    imu = IMUSample(
        t=t_accel, accel=accel, gyro=gyro, mag=mag, temperature_C=temp, fs_hz=fs_hz,
        meta={"source": f"ULISS {subject}/{test} (Fu 2023)", "license": "Etalab Open License 2.0",
              "cite_key": "fu2023uliss", "sensor": "Xsens MTi-7", "gps_tow_start_s": float(t0),
              "note": "gyro/mag/temperature linearly resampled onto the accelerometer's "
                      "native ~200Hz timestamps; mag is RAW (native units), apply mag_calib "
                      "or your own ellipsoid fit before trusting magnitude."},
    )

    pressure = None
    p_path = raw / "pressure.csv"
    if p_path.exists():
        p_raw = _read_csv(p_path)
        pressure = {"t": _tow(p_raw) - t0, "p": p_raw[:, 2]}

    mag_calib = None
    calib_dir = test_dir / "Mag_Calib"
    if (calib_dir / "Ainv.mat").exists():
        from scipy.io import loadmat
        mag_calib = {
            "Ainv": loadmat(calib_dir / "Ainv.mat")["Ainv"],
            "Bias": loadmat(calib_dir / "Bias.mat")["Bias"].ravel(),
        }

    ground_truth = None
    gt_dir = test_dir / "ground_truth"
    if (gt_dir / "gt_trajectory.csv").exists():
        # Both ground-truth CSVs carry a leading UNNAMED pandas index column:
        # gt_trajectory is `,tow,pos_x,pos_y` and stride_instants is
        # `,stride_time,length`, so the payload starts at column 1 in each.
        traj = np.genfromtxt(gt_dir / "gt_trajectory.csv", delimiter=",", skip_header=1)
        ground_truth = {"trajectory": {"t": traj[:, 1] - t0, "pos_x": traj[:, 2], "pos_y": traj[:, 3]}}
        stride_path = gt_dir / "stride_instants.csv"
        if stride_path.exists():
            s = np.genfromtxt(stride_path, delimiter=",", skip_header=1)
            ground_truth["stride_instants"] = {"t": s[:, 1] - t0, "length_m": s[:, 2]}

    gnss = None
    ubx_path = raw / "gnss.ubx"
    if ubx_path.exists():
        gnss = load_uliss_gnss(ubx_path, imu_gps_tow_start_s=float(t0))

    return {
        "imu": imu, "gnss": gnss, "pressure": pressure, "mag_calib": mag_calib,
        "ground_truth": ground_truth,
        "meta": {"subject": subject, "test": test, "license": "Etalab Open License 2.0",
                 "cite_key": "fu2023uliss", "root_dir": str(root_dir)},
    }
