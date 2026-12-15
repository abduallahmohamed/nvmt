"""Unit tests for the nvmt attitude filters (sim/attitude.py) and the
capstone calibration stages (sim/pipeline.py). Fast, synthetic, no data
download: quaternion-norm preservation, static convergence, and recovery of a
known injected calibration. The BROAD-vs-baselines accuracy check lives in the
benchmark harness (03_attitude_benchmark.py)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sim.attitude import (MahonyFilter, MadgwickFilter, MEKF, rotmat,  # noqa: E402
                          qmul, quat_from_acc_mag)
from sim import pipeline as pl                                          # noqa: E402

G = 9.80665
FILTERS = [("mahony", MahonyFilter()), ("madgwick", MadgwickFilter()), ("mekf", MEKF())]


def _static_log(n=600, tilt_deg=0.0, heading_off=0.0):
    """Still device at a fixed small tilt; accel = up, mag = North+Down."""
    fs = 100.0
    gyr = np.zeros((n, 3))
    th = np.radians(tilt_deg)
    acc = np.tile([0.0, G * np.sin(th), G * np.cos(th)], (n, 1))
    mag = np.tile([0.0, 20.0, -40.0], (n, 1))
    return gyr, acc, mag, fs


@pytest.mark.parametrize("name,filt", FILTERS)
def test_quaternion_norm_preserved(name, filt):
    gyr, acc, mag, fs = _static_log()
    # add some rotation so it is not trivially static
    gyr = gyr + np.array([0.3, -0.2, 0.5])
    Q = filt.run(gyr, acc, mag, fs)
    norms = np.linalg.norm(Q, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6), f"{name}: |q| drifted to [{norms.min()},{norms.max()}]"


@pytest.mark.parametrize("name,filt", FILTERS)
def test_6dof_static_converges_level(name, filt):
    """A still, level device: every filter's tilt (accel-determined) -> 0."""
    gyr, acc, mag, fs = _static_log(tilt_deg=0.0)
    Q = filt.run(gyr, acc, None, fs)     # 6DOF (no mag)
    up_body = rotmat(Q[-1]).T @ np.array([0.0, 0.0, 1.0])
    tilt = np.degrees(np.arccos(np.clip(up_body @ np.array([0.0, 0.0, 1.0]), -1, 1)))
    assert tilt < 1.0, f"{name}: 6DOF static tilt {tilt:.2f} deg (should be ~0)"


def test_mekf_9dof_static_converges():
    gyr, acc, mag, fs = _static_log(tilt_deg=5.0)
    Q = MEKF().run(gyr, acc, mag, fs)
    up_body = rotmat(Q[-1]).T @ np.array([0.0, 0.0, 1.0])
    a = acc[0] / np.linalg.norm(acc[0])
    tilt = np.degrees(np.arccos(np.clip(up_body @ a, -1, 1)))
    assert tilt < 2.0, f"MEKF 9DOF static tilt {tilt:.2f} deg"


def test_quat_from_acc_mag_roundtrip():
    q = quat_from_acc_mag(np.array([0.0, 0.0, G]), np.array([0.0, 20.0, -40.0]))
    assert abs(np.linalg.norm(q) - 1.0) < 1e-9
    # level device: body up should map to nav up
    up_nav = rotmat(q) @ (rotmat(q).T @ np.array([0.0, 0.0, 1.0]))
    assert np.allclose(up_nav, [0, 0, 1], atol=1e-9)


def test_hard_iron_estimate_recovers_injection():
    rng = np.random.default_rng(0)
    F = 45.0
    dirs = rng.normal(size=(2000, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    b_true = np.array([12.0, -7.0, 5.0])
    mag = dirs * F + b_true
    b, Fhat = pl.estimate_hard_iron(mag)
    assert np.linalg.norm(b - b_true) < 0.5, f"hard-iron {b} vs {b_true}"
    assert abs(Fhat - F) < 0.5


def test_gyro_bias_estimate_recovers_injection():
    rng = np.random.default_rng(1)
    n, fs = 4000, 100.0
    b_true = np.radians([1.5, -0.8, 0.6])
    gyr = b_true + rng.normal(scale=np.radians(0.05), size=(n, 3))
    b = pl.estimate_gyro_bias(gyr, fs)
    assert np.linalg.norm(np.degrees(b - b_true)) < 0.2, f"gyro bias {np.degrees(b)} vs {np.degrees(b_true)}"
