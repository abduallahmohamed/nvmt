"""Work out sensor settings from a recording. Uses the book's fits."""
from __future__ import annotations

import numpy as np

from sim import units as U
from sim.allan import overlapping_allan_deviation
from sim.pipeline import estimate_hard_iron

from .errors import DataError
from .sensors import IMU, _ACCEL
from .stages import OnlineHardIron


def _vectors(values, name):
    try:
        x = np.asarray(values, float)
    except (TypeError, ValueError) as exc:
        raise DataError(f"{name} needs numeric samples with three axes.") from exc
    if x.ndim != 2 or x.shape[1] != 3:
        raise DataError(f"{name} needs three columns, one per axis.")
    return x


def _timed(t, values, name):
    x = _vectors(values, name)
    try:
        t = np.asarray(t, float)
    except (TypeError, ValueError) as exc:
        raise DataError("Calibration times must be numbers in seconds.") from exc
    if t.shape != (len(x),):
        raise DataError(f"{name} needs one timestamp per sample.")
    ok = np.isfinite(t) & np.isfinite(x).all(1)
    if np.any(np.diff(t[ok]) <= 0):
        raise DataError("Calibration timestamps must increase strictly.")
    return t[ok], x[ok], ok


def _size_fit(points, size, C0, b0, pairs):
    """Least squares for (C, b) with |C (x - b)| = size for every point: `full_lsq_fit` of the
    book's 01_accel_calibration.py and `ellipsoid_fit` of 01_mag_calibration.py (scripts that
    cannot be imported after an install), with the derivative written out. `pairs` are the
    free entries of C; `tests/test_nvmt_files.py` holds it to the originals."""
    from scipy.optimize import least_squares

    def unpack(x):
        C = np.zeros((3, 3))
        for v, cells in zip(x, pairs):
            for i, j in cells:
                C[i, j] = v
        return C, x[len(pairs):]

    def miss(x):
        C, b = unpack(x)
        return np.linalg.norm((points - b) @ C.T, axis=1) - size

    def slope(x):
        C, b = unpack(x)
        d = points - b
        y = d @ C.T
        u = y / np.linalg.norm(y, axis=1)[:, None]
        cols = [sum(u[:, i] * d[:, j] for i, j in cells) for cells in pairs]
        return np.c_[np.stack(cols, 1), -u @ C]

    x0 = np.r_[[C0[cells[0]] for cells in pairs], b0]
    sol = least_squares(miss, x0, jac=slope, method="lm", xtol=1e-14, ftol=1e-14, max_nfev=2000)
    return (*unpack(sol.x), sol.fun)


def calibrate_accel(t, accel, gyro=None, imu: IMU = IMU(), fit: str = "full", pose_s: float = 2.0) -> dict:
    """Accelerometer offset, scale and misalignment from a recording in which the device was laid
    still on each of its six faces (more poses are better), at least `pose_s` seconds each.

    t in s; accel (n, 3) in your unit and axes; gyro helps to find the still stretches.
    fit "six_position": offset and scale; "full": misalignment too, needs nine poses or more
    and falls back to six_position with fewer. Returns accel_offset, accel_matrix (for `IMU`),
    poses, residual_mg (how well every pose then feels 1 g) and fit (what was used)."""
    from .options import choice
    choice("calibrate accel --fit", fit)
    t, a, ok = _timed(t, accel, "Accelerometer")
    # Fit in raw sensor units, independent of any previous calibration.
    g = U.G0 / _ACCEL[imu.accel_unit]
    if not np.isfinite(pose_s) or pose_s <= 0:
        raise DataError("The still pose duration must be positive.")
    if len(t) < 100:
        raise DataError("Accelerometer calibration needs more samples.")
    w = None
    if gyro is not None:
        w = _vectors(gyro, "Gyro")
        if len(w) != len(ok):
            raise DataError("Supply one gyro reading per accelerometer sample.")
        w = imu.gyro_si(w[ok])
    poses, start = [], None
    step = max(1, int(round(0.25 / np.median(np.diff(t)))))
    for i in range(0, len(t) - step, step):
        b = slice(i, i + step)
        still = a[b].std(0).max() < 0.02 * g and (w is None or np.abs(w[b]).max() < np.radians(5))
        if still and start is not None and np.linalg.norm(a[b].mean(0) - a[start:i].mean(0)) > 0.05 * g:
            poses += [a[start:i].mean(0)] * int(t[i] - t[start] >= pose_s)
            start = i
        if still and start is None:
            start = i
        if not still and start is not None:
            poses += [a[start:i].mean(0)] * int(t[i] - t[start] >= pose_s)
            start = None
    if start is not None and t[-1] - t[start] >= pose_s:
        poses.append(a[start:].mean(0))
    p = np.array(poses).reshape(-1, 3)
    offset, size = np.zeros(3), np.ones(3)
    for k in range(3):                                    # closed form of 01_accel_calibration.py
        up, down = p[p[:, k] > 0.9 * g, k], p[p[:, k] < -0.9 * g, k]
        if not len(up) or not len(down):
            raise DataError(f"Found {len(p)} still poses, but none with the sensor's {'xyz'[k]} axis pointing "
                            f"{'up' if not len(up) else 'down'}. Lay the device on each of its six faces, "
                            f"{pose_s:g} s each, and hold it still.")
        offset[k], size[k] = (up.mean() + down.mean()) / 2, (up.mean() - down.mean()) / (2 * g)
    C, used = np.diag(1 / size), "six_position"
    if fit == "full" and len(p) >= 9:
        cells = [[(0, 0)], [(1, 0)], [(1, 1)], [(2, 0)], [(2, 1)], [(2, 2)]]
        C, offset, _ = _size_fit(p, g, C, offset, cells)
        used = "full"
    left = np.linalg.norm((p - offset) @ C.T, axis=1) - g
    return {"accel_offset": [float(x) for x in offset], "accel_matrix": C.tolist(), "poses": len(p),
            "residual_mg": float(1000 * np.sqrt(np.mean(left ** 2)) / g), "fit": used}


def calibrate_mag(xyz, fit: str = "sphere") -> dict:
    """Hard iron from samples taken while turning the device through every direction.

    fit "ellipsoid" also finds soft_iron, a 3x3 correction. xyz: (n, 3) in your unit and axes.
    Returns hard_iron (your unit), field (the size of the field, your unit), residual_percent (how round the corrected data is; below 3 is
    good) and coverage (how much of the sphere you turned through; must reach 0.005)."""
    from .options import choice
    choice("calibrate mag --fit", fit)
    m = _vectors(xyz, "Magnetometer")
    m = m[np.isfinite(m).all(1)]
    if len(m) < 50:
        raise DataError("Magnetometer calibration needs at least 50 samples.")
    if not np.any(m):
        raise DataError("The device was not turned enough. All magnetic samples are zero.")
    b, F = estimate_hard_iron(m)
    size = np.linalg.norm(m - b, axis=1)
    c = m - m.mean(0)
    cover = float(np.linalg.eigvalsh(c.T @ c / len(m))[0] / np.mean((m ** 2).sum(1)))
    if cover < OnlineHardIron.COVERAGE_MIN:
        raise DataError(f"The device was not turned enough (coverage {cover:.4f}, need "
                        f"{OnlineHardIron.COVERAGE_MIN}). Record again: turn it slowly so that "
                        "every side points up once, for about 30 s, away from metal.")
    out = {"hard_iron": [float(x) for x in b], "field": F, "coverage": cover,
           "residual_percent": float(100 * np.std(size) / F)}
    if fit == "ellipsoid":
        cells = [[(0, 0)], [(0, 1), (1, 0)], [(0, 2), (2, 0)], [(1, 1)], [(1, 2), (2, 1)], [(2, 2)]]
        C, b, left = _size_fit(m, F, np.eye(3), np.asarray(b, float), cells)
        out.update(hard_iron=[float(x) for x in b], soft_iron=C.tolist(),
                   residual_percent=float(100 * np.std(left) / F))
    return out


def calibrate_gyro(t, gyro, imu: IMU) -> dict:
    """Offset and noise of the gyro from a recording made lying perfectly still: ten seconds
    at least, a few minutes for a good noise value.

    Returns gyro_bias_dps (mean reading per sensor axis, deg/s), gyro_noise (deg/s per
    sqrt(Hz), the value for `imu.gyro_noise`) and hours, the length used."""
    t, g, _ = _timed(t, gyro, "Gyro")
    if len(t) < 500 or t[-1] - t[0] < 10:
        raise DataError("Gyro calibration needs at least 10 s lying still; a few minutes is better.")
    dps = np.degrees(g * {"rad/s": 1.0, "deg/s": np.pi / 180}[imu.gyro_unit])
    if np.percentile(np.abs(dps - np.median(dps, 0)), 95) > 3.0:
        raise DataError("The device moved. Lay it on a table, do not touch it, and record again.")
    if not np.any(np.ptp(dps, axis=0)):
        raise DataError("The gyro readings are constant. Check the data and record again to measure noise.")
    dt = float(np.median(np.diff(t)))
    noise = []
    for i in range(3):
        tau, sig = overlapping_allan_deviation(np.radians(dps[:, i]), dt)[:2]
        # white noise is read where the averaging time is 1 s
        noise.append(float(U.radps_to_dps(np.interp(1.0, tau, sig))))
    return {"gyro_bias_dps": [float(x) for x in dps.mean(0)], "gyro_noise": max(noise),
            "hours": float((t[-1] - t[0]) / 3600)}
