"""Reproduce BROAD 31 without refitting. Run from book/code with the trial cached.

    PYTHONPATH=. python examples/attitude_review.py
"""
import importlib
import json

import numpy as np
import benchmark as B
import nvmt
from sim import attitude as A

TRIAL = "31_disturbed_stationary_magnet_D"
FLIP = np.array([1., -1., -1.])
HALF_TURN = np.array([0., 1., 0., 0.])


def madgwick_from(q0, gyro, accel, mag, fs_hz, beta, *, tangent):
    """Chapter update with an explicit initial quaternion and one experimental switch.

    The ambient gradient can have a radial component along q. Normalizing
    before discarding it changes the length of the angular correction.
    """
    q = q0.copy()
    path = np.empty((len(gyro), 4))
    dt = 1. / fs_hz
    for i, (omega, a, m) in enumerate(zip(gyro, accel, mag, strict=True)):
        qdot = .5 * A.qmul(q, np.array([0., *omega]))
        an, mn = np.linalg.norm(a), np.linalg.norm(m)
        if an > 1e-6:
            grad = (A._madgwick_grad_marg(q, a / an, m / mn) if mn > 1e-6
                    else A._madgwick_grad_imu(q, a / an))
            if tangent:
                grad = grad - q * (q @ grad)
            norm = np.linalg.norm(grad)
            if norm > 1e-12:
                qdot -= beta * grad / norm
        q = A.qnorm(q + qdot * dt)
        path[i] = q
    return path


def matched_frames(gyro, accel, mag, fs_hz, beta, *, tangent):
    """Use the same physical starting attitude in both body frames."""
    q0 = A._init_state(accel[0], mag[0])
    original = madgwick_from(q0, gyro, accel, mag, fs_hz, beta, tangent=tangent)
    frd = madgwick_from(A.qmul(q0, HALF_TURN), gyro * FLIP, accel * FLIP, mag * FLIP,
                        fs_hz, beta, tangent=tangent)
    # Undo the half-turn by right multiplication with its conjugate.
    restored = frd[:, [1, 0, 3, 2]] * np.array([1., -1., -1., 1.])
    # q and -q encode the same rotation.
    distance = np.minimum(np.linalg.norm(original - restored, axis=1),
                          np.linalg.norm(original + restored, axis=1))
    return original, restored, float(distance.max())


def optical_errors(book, s, q):
    _, h, tilt, valid = book.broad_errors_deg(q, s.truth["opt_quat_wxyz"], s.truth["movement"].astype(bool))
    return dict(heading=book._rmse(h[valid]), tilt=book._rmse(tilt[valid]), n=int(valid.sum()))


def review():
    book = importlib.import_module("03_attitude_benchmark")
    s = B.load_broad_trial(TRIAL, auto_fetch=False)
    t = np.arange(len(s.gyro)) / s.fs_hz
    imu = dict(t=t, gyro=s.gyro, accel=s.accel)
    mag = dict(t=t, xyz=s.mag)
    with np.load(B.DATA / "03_benchmark.npz") as z:
        beta = float(z["nvmt_madgwick_beta_star"])
    out = dict(trial=TRIAL, beta=beta, version=nvmt.__version__, streaming={}, chapter={})
    middle = s.gyro.copy()
    middle[1:] = .5 * (s.gyro[:-1] + s.gyro[1:])
    for name, g in (("sample", s.gyro), ("midpoint", middle)):
        q = book.run_nvmt_madgwick(g, s.accel, s.mag, s.fs_hz, beta)
        out["chapter"][name] = optical_errors(book, s, q)
    # Rotate the body axes then restore them before scoring.
    for name, g in (("frd_sample", s.gyro), ("frd_midpoint", middle)):
        q = book.run_nvmt_madgwick(g * FLIP, s.accel * FLIP, s.mag * FLIP, s.fs_hz, beta)
        out["chapter"][name] = optical_errors(book, s, book._qmul(q, HALF_TURN))
    out["matched_initialization"] = {}
    for name, tangent in (("chapter", False), ("tangent", True)):
        original, restored, distance = matched_frames(s.gyro, s.accel, s.mag, s.fs_hz, beta, tangent=tangent)
        out["matched_initialization"][name] = dict(
            sample=optical_errors(book, s, original), frd_sample=optical_errors(book, s, restored),
            max_quaternion_distance_mod_sign=distance)
    out["notes"] = ("Heading and tilt are RMSE in degrees on BROAD movement samples. "
                    "Matched initialization uses sample gyro and the same physical starting attitude. "
                    "Maximum quaternion distance covers the whole trial, accounting for equivalent signs. "
                    "The tangent projection is an experiment only. Both shipped estimators are unchanged.")
    for bias in ("still", "none"):
        for gate in (True, False):
            stages = dict(mag_calibration="fixed", gyro_bias=bias, mag_gate=gate)
            tr = nvmt.run(nvmt.Config.setup("orientation_9axis", stages=stages), imu=imu, mag=mag)
            h, tilt, _ = B.attitude_errors(tr, s)
            out["streaming"][f"{bias}, gate={gate}"] = dict(
                heading=book._rmse(h), tilt=book._rmse(tilt), n=len(h), counts=tr.flag_counts)
    return out


if __name__ == "__main__":
    result = review()
    print(result)
    (B.OUT.parent / "attitude-review.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
