"""nvmt attitude filters -- the 3DOF orientation estimators Ch3 derives, in
the book's own package (book/chapters/03-attitude-filters.tex).

Conventions, held book-wide (sec:af-representations): unit quaternions,
**Hamilton, scalar-first** (q_w, q_x, q_y, q_z), with q rotating a BODY vector
into the NAVIGATION frame (q is the twin of C^n_b). We use an ENU navigation
frame throughout so estimates compare directly to BROAD's OptiTrack ENU truth.
The accelerometer's specific force at rest points up (+z_ENU); the reference
"gravity" direction is therefore [0,0,1].

Three filters, matching the chapter's derivations:
  - `MahonyFilter`   -- explicit complementary filter on SO(3) (sec:af-complementary)
  - `MadgwickFilter` -- gradient-descent MARG filter (sec:af-madgwick)
  - `MEKF`           -- error-state / multiplicative EKF (sec:af-ekf), 6-state
                        [attitude-error; gyro-bias], Q/R seeded from the Ch1
                        Allan noise budget.

MEKF error convention: chapter and code AGREE. The chapter's
eq:mekf-errorstate and this module both use the LOCAL (body-frame,
right-multiplicative) error, q = q_hat (x) dq(dtheta) with
dq(dtheta) ~ (1, dtheta/2) -- the multiplicative error-state refinement
(Markley 2003; Crassidis et al. 2007 survey) the chapter derives. Note the
attribution the chapter itself makes: Sabatini (2006), also cited there, is
the DIRECT form that keeps the full quaternion in the state, not this one.
(Local vs global is the classic silent MEKF convention bug, so it is stated
explicitly here: this code is NOT the left/global form q = dq (x) q_hat.)

Every filter exposes `run(gyr, acc, mag, fs)` (mag optional -> 6DOF) returning
an (N,4) scalar-first quaternion array in the ENU navigation frame.
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np


# --------------------------------------------------------------------------
# quaternion helpers (Hamilton, scalar-first)
# --------------------------------------------------------------------------
def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw*bw - ax*bx - ay*by - az*bz,
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
    ])


def qconj(q):
    return np.array([q[0], -q[1], -q[2], -q[3]])


def qnorm(q):
    return q / np.linalg.norm(q)


def rotmat(q):
    """C^n_b: rotation matrix that maps a BODY vector to the NAV frame."""
    w, x, y, z = q
    return np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - w*z),     2*(x*z + w*y)],
        [2*(x*y + w*z),     1 - 2*(x*x + z*z), 2*(y*z - w*x)],
        [2*(x*z - w*y),     2*(y*z + w*x),     1 - 2*(x*x + y*y)],
    ])


def rotate_nav_to_body(q, v):
    """C^b_n v = C^n_b(q)^T v -- express a nav-frame vector in the body frame."""
    return rotmat(q).T @ v


def dq_from_omega(omega, dt):
    """Body-frame incremental rotation quaternion for angular rate omega over dt
    (exact exponential map). Right-multiplied onto q_hat for q_dot=1/2 q (x) w."""
    theta = np.linalg.norm(omega) * dt
    if theta < 1e-12:
        return np.array([1.0, 0.5*omega[0]*dt, 0.5*omega[1]*dt, 0.5*omega[2]*dt])
    axis = omega / np.linalg.norm(omega)
    return np.array([np.cos(theta/2), *(axis * np.sin(theta/2))])


def _skew(v):
    return np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])


def quat_from_acc_mag(acc, mag):
    """Initial orientation (body->nav ENU) from one accel+mag sample (TRIAD).
    z_nav = up (gravity), y_nav (North) = the horizontal field direction,
    x_nav (East) = y x z. The horizontal field is put on +y (North) to MATCH
    the filters' magnetometer reference (b_ref = [0, b_horiz, b_vert] in ENU);
    BROAD's own `quatFromAccMag` instead puts it on +x, a 90-degree heading
    convention that is harmless once a constant heading offset is aligned out
    (as the benchmark does) but makes this analytic init look 90 degrees wrong
    as a filter seed if left unmatched. Returns a scalar-first quaternion."""
    z = acc / np.linalg.norm(acc)          # body 'up' (specific force at rest)
    y = np.cross(np.cross(z, mag), z)      # North = horizontal field direction
    y = y / np.linalg.norm(y)
    x = np.cross(y, z)                      # East = North x Up
    R = np.column_stack([x, y, z])
    return _quat_from_rotmat(R)


def _quat_from_rotmat(R):
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s; x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s; x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s; x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s; z = 0.25 * s
    return qnorm(np.array([w, x, y, z]))


G_REF_ENU = np.array([0.0, 0.0, 1.0])   # accel specific force at rest points up
G_MAG = 9.80665                          # gravity magnitude (m/s^2)


def _acc_trusted(acc, gate_frac):
    """Accelerometer-as-gravity gate: trust the accel reference only when its
    magnitude is within `gate_frac` of g (a large |a| means linear
    acceleration, so the accel is NOT gravity). gate_frac=None disables it.
    The filter-level twin of Ch2's disturbance gate -- reject the reference
    when it is untrustworthy and coast on the gyro."""
    if gate_frac is None:
        return True
    return abs(np.linalg.norm(acc) - G_MAG) < gate_frac * G_MAG


def _init_state(acc, mag):
    if mag is not None:
        return quat_from_acc_mag(acc, mag)
    # 6DOF: level the accel, arbitrary heading
    z = acc / np.linalg.norm(acc)
    x0 = np.array([1.0, 0.0, 0.0])
    x = x0 - z * (z @ x0); x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    return _quat_from_rotmat(np.column_stack([x, y, z]))


# --------------------------------------------------------------------------
# Mahony explicit complementary filter (sec:af-complementary)
# --------------------------------------------------------------------------
@dataclass
class MahonyFilter:
    kp: float = 1.0
    ki: float = 0.3
    acc_gate: Optional[float] = None

    def run(self, gyr, acc, mag, fs):
        n = len(gyr); dt = 1.0 / fs
        q = _init_state(acc[0], None if mag is None else mag[0])
        b = np.zeros(3)
        Q = np.zeros((n, 4))
        for i in range(n):
            e = np.zeros(3)
            an = np.linalg.norm(acc[i])
            if an > 1e-6 and _acc_trusted(acc[i], self.acc_gate):
                v_g = rotate_nav_to_body(q, G_REF_ENU)          # predicted up in body
                e += np.cross(acc[i] / an, v_g)
            if mag is not None and np.linalg.norm(mag[i]) > 1e-6:
                m = mag[i] / np.linalg.norm(mag[i])
                h = rotmat(q) @ m                               # field in nav
                b_ref = np.array([0.0, np.hypot(h[0], h[1]), h[2]])  # flatten East -> North/Up
                v_m = rotate_nav_to_body(q, b_ref / np.linalg.norm(b_ref))
                e += np.cross(m, v_m)
            b = b - self.ki * e * dt
            omega = gyr[i] - b + self.kp * e
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            Q[i] = q
        return Q


# --------------------------------------------------------------------------
# Madgwick gradient-descent MARG filter (sec:af-madgwick)
# --------------------------------------------------------------------------
@dataclass
class MadgwickFilter:
    """Gradient-descent MARG filter (sec:af-madgwick). NO gyro-bias state: the
    chapter's optional -b_hat_g bias term in eq:madgwick-update is omitted here
    (the Mahony and MEKF variants carry gyro-bias states; this one does not)."""
    beta: float = 0.08
    acc_gate: Optional[float] = None

    def run(self, gyr, acc, mag, fs):
        n = len(gyr); dt = 1.0 / fs
        q = _init_state(acc[0], None if mag is None else mag[0])
        Q = np.zeros((n, 4))
        for i in range(n):
            qdot = 0.5 * qmul(q, np.array([0.0, *gyr[i]]))
            an = np.linalg.norm(acc[i])
            if an > 1e-6 and _acc_trusted(acc[i], self.acc_gate):
                a = acc[i] / an
                if mag is not None and np.linalg.norm(mag[i]) > 1e-6:
                    grad = _madgwick_grad_marg(q, a, mag[i] / np.linalg.norm(mag[i]))
                else:
                    grad = _madgwick_grad_imu(q, a)
                ng = np.linalg.norm(grad)
                if ng > 1e-12:
                    qdot = qdot - self.beta * grad / ng
            q = qnorm(q + qdot * dt)
            Q[i] = q
        return Q


def _madgwick_grad_imu(q, a):
    w, x, y, z = q
    # objective f = R^T(q)[0,0,1] - a   (predicted up in body minus measured)
    f = np.array([2*(x*z - w*y) - a[0],
                  2*(w*x + y*z) - a[1],
                  2*(0.5 - x*x - y*y) - a[2]])
    J = np.array([[-2*y,  2*z, -2*w, 2*x],
                  [ 2*x,  2*w,  2*z, 2*y],
                  [ 0.0, -4*x, -4*y, 0.0]])
    return J.T @ f


def _madgwick_grad_marg(q, a, m):
    w, x, y, z = q
    # reference field, East component flattened (ENU: East=0, North=bx, Up=bz)
    h = rotmat(q) @ m                       # measured field expressed in nav
    bx = np.hypot(h[0], h[1]); bz = h[2]
    # accel objective/Jacobian: predicted body up = R^T(q)[0,0,1] minus measured
    f_g = np.array([2*(x*z - w*y) - a[0],
                    2*(w*x + y*z) - a[1],
                    2*(0.5 - x*x - y*y) - a[2]])
    J_g = np.array([[-2*y,  2*z, -2*w, 2*x],
                    [ 2*x,  2*w,  2*z, 2*y],
                    [ 0.0, -4*x, -4*y, 0.0]])
    # mag objective: predicted body field = R^T(q) [0, bx, bz] minus measured
    f_m = np.array([
        2*bx*(x*y + w*z) + 2*bz*(x*z - w*y) - m[0],
        bx*(1 - 2*(x*x + z*z)) + 2*bz*(y*z + w*x) - m[1],
        2*bx*(y*z - w*x) + bz*(1 - 2*(x*x + y*y)) - m[2],
    ])
    J_m = np.array([
        [ 2*bx*z - 2*bz*y,  2*bx*y + 2*bz*z,  2*bx*x - 2*bz*w,  2*bx*w + 2*bz*x],
        [ 2*bz*x,          -4*bx*x + 2*bz*w,  2*bz*z,          -4*bx*z + 2*bz*y],
        [-2*bx*x,          -2*bx*w - 4*bz*x,  2*bx*z - 4*bz*y,  2*bx*y],
    ])
    return J_g.T @ f_g + J_m.T @ f_m


# --------------------------------------------------------------------------
# Error-state / multiplicative EKF (sec:af-ekf)
# --------------------------------------------------------------------------
@dataclass
class MEKF:
    """6-state MEKF: error = [attitude-error (3); gyro-bias (3)].
    Q/R seeded from the Ch1 Allan noise budget (SI): `gyro_arw` (rad/s/sqrt(Hz)),
    `gyro_bias_rw` (rad/s^2/sqrt(Hz)), `acc_noise` (m/s^2), `mag_noise` (uT).

    6DOF (no-magnetometer) HEADING PATHOLOGY -- deliberately left in (sec:af-6dof-9dof
    teaches it): with no mag, the yaw error is unobservable, so its covariance grows
    without bound (process noise in, nothing to shrink it). That inflates the
    tilt<->yaw cross-covariance, and each accelerometer (tilt) update then leaks a
    spurious correction into yaw through the gain K = P H^T S^-1. The result is that
    this EKF's 6DOF heading DRIFTS FASTER than a bias-less gradient filter that simply
    integrates the gyro: measured ~30.9 deg/min on BROAD vs the ~6 deg/min pure-gyro
    floor (Madgwick-6D ~6.5). It is the classic "EKF in an unobservable subspace"
    behaviour, NOT a bug. The standard remedy is to constrain/cap the covariance in
    the unobservable heading direction (in the harness that collapses the drift to
    ~9.5 deg/min); this naive path does NOT cap it, on purpose, so the pathology is
    visible. In 9DOF the magnetometer makes yaw observable and the effect vanishes."""
    gyro_arw: float = 8.7e-5            # ~0.3 deg/sqrt(h) in rad/s/sqrt(Hz)
    gyro_bias_rw: float = 1.0e-6        # bias random walk (rad/s^2/sqrt(Hz))
    acc_noise: float = 0.5              # accel unit-vector meas noise (rad-equiv)
    mag_noise: float = 0.5              # mag unit-vector meas noise (rad-equiv)
    P0_att: float = (10.0 * np.pi/180)**2
    P0_bias: float = (2.0 * np.pi/180)**2
    acc_gate: Optional[float] = None
    mag_gate: Optional[float] = None       # reject mag update if |norm - F_ref| > mag_gate
    mag_F_ref: Optional[float] = None       # expected field magnitude (uT); default = running median
    q_init: Optional[np.ndarray] = None     # override the TRIAD init (e.g. identity for cold-start)

    def run(self, gyr, acc, mag, fs):
        n = len(gyr); dt = 1.0 / fs
        q = (qnorm(np.asarray(self.q_init, float)) if self.q_init is not None
             else _init_state(acc[0], None if mag is None else mag[0]))
        b = np.zeros(3)
        P = np.diag([self.P0_att]*3 + [self.P0_bias]*3)
        # continuous PSD -> discrete process-noise covariance
        q_att = self.gyro_arw**2 * dt
        q_bias = self.gyro_bias_rw**2 * dt
        Q = np.diag([q_att]*3 + [q_bias]*3)
        Ra = self.acc_noise**2
        Rm = self.mag_noise**2
        F_ref = self.mag_F_ref
        if self.mag_gate is not None and F_ref is None and mag is not None:
            F_ref = float(np.median(np.linalg.norm(mag, axis=1)))
        out = np.zeros((n, 4))
        gated = np.zeros(n, dtype=bool)      # samples where the mag update was rejected
        for i in range(n):
            # ---- predict ----
            omega = gyr[i] - b
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            F = np.eye(6)
            F[0:3, 0:3] = np.eye(3) - _skew(omega) * dt    # local-error attitude
            F[0:3, 3:6] = -np.eye(3) * dt                  # bias feeds attitude error
            P = F @ P @ F.T + Q
            # ---- update: accel then mag as vector measurements ----
            an = np.linalg.norm(acc[i])
            if an > 1e-6 and _acc_trusted(acc[i], self.acc_gate):
                P, dq_corr, db = self._update(q, P, acc[i]/an, G_REF_ENU, Ra)
                q = qnorm(qmul(q, dq_corr)); b = b + db
            mnorm = np.linalg.norm(mag[i]) if mag is not None else 0.0
            mag_ok = mnorm > 1e-6
            if mag_ok and self.mag_gate is not None:
                # Ch2's field-norm consistency gate at the filter level: reject
                # the mag update when the field magnitude says it is disturbed.
                if abs(mnorm - F_ref) > self.mag_gate:
                    mag_ok = False; gated[i] = True
            if mag_ok:
                m = mag[i] / mnorm
                h = rotmat(q) @ m
                b_ref = np.array([0.0, np.hypot(h[0], h[1]), h[2]])
                P, dq_corr, db = self._update(q, P, m, b_ref/np.linalg.norm(b_ref), Rm)
                q = qnorm(qmul(q, dq_corr)); b = b + db
            out[i] = q
        self.gated_mask_ = gated
        return out

    @staticmethod
    def _update(q, P, z_body, r_nav, Rscalar):
        """One 3-vector measurement update (local-error MEKF). Returns updated
        P, the attitude-correction quaternion, and the bias correction."""
        h = rotate_nav_to_body(q, r_nav)          # predicted body measurement
        H = np.zeros((3, 6))
        H[:, 0:3] = _skew(h)                       # d h / d(attitude error)
        R = np.eye(3) * Rscalar
        S = H @ P @ H.T + R
        K = P @ H.T @ np.linalg.inv(S)
        innov = z_body - h
        dx = K @ innov
        P = (np.eye(6) - K @ H) @ P
        dtheta = dx[0:3]; db = dx[3:6]
        dq_corr = np.array([1.0, 0.5*dtheta[0], 0.5*dtheta[1], 0.5*dtheta[2]])
        return P, dq_corr, db


def run_filter(name, gyr, acc, mag, fs, **params):
    """Dispatch by name: 'mahony' | 'madgwick' | 'mekf'."""
    name = name.lower()
    if name == "mahony":
        return MahonyFilter(**params).run(gyr, acc, mag, fs)
    if name == "madgwick":
        return MadgwickFilter(**params).run(gyr, acc, mag, fs)
    if name == "mekf":
        return MEKF(**params).run(gyr, acc, mag, fs)
    raise ValueError(f"unknown filter '{name}'")
