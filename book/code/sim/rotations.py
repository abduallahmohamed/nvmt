"""Small rotation-kinematics helpers built on scipy.spatial.transform.Rotation.

Convention (fixed for the whole sim package): `R` is the body-to-world
rotation, i.e. for a vector v_b expressed in body axes, its world-frame
representation is `R.apply(v_b)`; conversely a world-frame vector v_w seen
in body axes is `R.inv().apply(v_w)`.
"""
import numpy as np
from scipy.spatial.transform import Rotation


def constant_rate_transition(R_i: Rotation, R_ip1: Rotation, rate_rad_s: float):
    """Exact constant-body-rate rotation from pose `R_i` to pose `R_ip1`.

    Returns (omega_body (3,), duration_s) such that, defining
    R(t) = R_i * Rotation.from_rotvec(omega_body * t), R(0) = R_i and
    R(duration_s) = R_ip1 exactly (up to floating point), with a CONSTANT
    true angular rate `omega_body` in body axes throughout the segment --
    the ground truth a gyro-calibration self-cal path should recover.
    rate_rad_s > 0 sets the (constant) rotation speed; the sign/axis of
    omega_body follows the shortest rotation from R_i to R_ip1.
    """
    dR = R_i.inv() * R_ip1
    rotvec = dR.as_rotvec()
    angle = np.linalg.norm(rotvec)
    if angle < 1e-9:
        return np.zeros(3), 0.0
    duration = angle / rate_rad_s
    omega_body = rotvec / duration
    return omega_body, duration


def orientation_at(R_i: Rotation, omega_body: np.ndarray, t) -> Rotation:
    """R(t) = R_i * Rotation.from_rotvec(omega_body * t). `t` scalar or (N,)."""
    t = np.atleast_1d(np.asarray(t, dtype=float))
    return R_i * Rotation.from_rotvec(np.outer(t, omega_body))


def rotation_to_align(a: np.ndarray, b: np.ndarray) -> Rotation:
    """A rotation R with R.apply(a) ~= b (a, b unit-normalized internally)."""
    a = np.asarray(a, dtype=float); a = a / np.linalg.norm(a)
    b = np.asarray(b, dtype=float); b = b / np.linalg.norm(b)
    R, _ = Rotation.align_vectors([b], [a])
    return R


def random_orientations(n: int, seed: int) -> Rotation:
    return Rotation.random(n, random_state=np.random.RandomState(seed))


def random_unit_vectors(n: int, seed: int) -> np.ndarray:
    """n random unit vectors, uniform on the sphere (fixed seed)."""
    rng = np.random.RandomState(seed)
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)
