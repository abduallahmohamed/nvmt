"""nvmt loosely-coupled outdoor tracker -- the error-state INS/GNSS EKF Ch6 builds
(book/chapters/06-outdoor-tracking.tex).

This is NOT a new estimator: it is the error-state MEKF of Ch3 (`sim.attitude.MEKF`,
sec:af-ekf) extended from a 6-state attitude filter to a 15-state position tracker,
exactly as sec:ot-ekf promises. The quaternion algebra (Hamilton, scalar-first, q
mapping BODY->NAV) is shared with `sim.attitude`; only the frame differs.

Frame (sec:imu-frames, book canon): a local **NED** tangent frame anchored at the
track start. Position/velocity are NED metres; gravity is g^n = (0,0,+g) (Down
positive); a level device's specific force is (0,0,-g) (Ch1 eq:accel-atrest). The
attitude q is C^n_b. This is the book's `\\navframe`; the Ch3 attitude filters run in
ENU to match BROAD's optical truth, so the tracker carries its own NED attitude init.

State (eq:ot-state): x = [p^n; v^n; q; b_g; b_a] (16 numbers, q is 4).
Error state (eq:ot-errorstate): dx = [dp; dv; dtheta; db_g; db_a] in R^15, with the
same local (body, right-multiplicative) attitude error dtheta the MEKF uses, reset
into q after each update.

Process model (eq:ot-process, strapdown, Earth-rotation + transport-rate neglected at
this basic level -- deferred to the strapdown chapter):
    p_dot = v
    v_dot = C^n_b(q) (f~ - b_a) + g^n
    q_dot = 1/2 q (x) (0, w~ - b_g)
Measurement model (eq:ot-measurement): a GPS fix measures antenna position
    z = p^n + C^n_b(q) l^b + n_gps
with l^b the lever arm (sensor->antenna). Velocity fixes (NAV-PVT velNED) are fused
too when present -- their coupling to the attitude error is what makes heading
observable once the platform moves. Q comes from the Ch1 Allan budget; R comes from
the receiver's per-fix accuracy (hAcc/vAcc/sAcc, Ch5). A Mahalanobis gate rejects
outlier fixes (sec:ot-metrics).
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

from .attitude import qmul, qnorm, rotmat, dq_from_omega, _skew, _quat_from_rotmat

G = 9.80665
G_NED = np.array([0.0, 0.0, G])            # gravity in NED (Down positive)

# WGS84
WGS84_A = 6378137.0                          # semi-major axis (m)
WGS84_F = 1.0 / 298.257223563               # flattening
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)        # first eccentricity squared


# --------------------------------------------------------------------------
# WGS84 frame conversions (the transform chain sec:ot-frames analyses; the frame
# DEFINITIONS live in Ch5, this is the code). Kept in float64 by default -- the
# frames-precision study feeds float32 through the SAME code to show the pitfall.
# --------------------------------------------------------------------------
def geodetic_to_ecef(lat_deg, lon_deg, h_m):
    lat = np.radians(np.asarray(lat_deg, float))
    lon = np.radians(np.asarray(lon_deg, float))
    h = np.asarray(h_m, float)
    sin_lat, cos_lat = np.sin(lat), np.cos(lat)
    N = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sin_lat**2)
    x = (N + h) * cos_lat * np.cos(lon)
    y = (N + h) * cos_lat * np.sin(lon)
    z = (N * (1.0 - WGS84_E2) + h) * sin_lat
    return np.stack([x, y, z], axis=-1)


def ecef_to_geodetic(xyz):
    """ECEF -> (lat_deg, lon_deg, h_m), Bowring's closed-form iteration."""
    xyz = np.asarray(xyz, float)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    lon = np.arctan2(y, x)
    p = np.hypot(x, y)
    b = WGS84_A * (1.0 - WGS84_F)
    theta = np.arctan2(z * WGS84_A, p * b)
    ep2 = WGS84_E2 / (1.0 - WGS84_E2)
    lat = np.arctan2(z + ep2 * b * np.sin(theta)**3,
                     p - WGS84_E2 * WGS84_A * np.cos(theta)**3)
    N = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat)**2)
    h = p / np.cos(lat) - N
    return np.degrees(lat), np.degrees(lon), h


def _ecef_to_ned_rotation(lat0_deg, lon0_deg):
    """C^n_e: rotate an ECEF vector into the local NED frame at the anchor."""
    lat = np.radians(lat0_deg); lon = np.radians(lon0_deg)
    sl, cl = np.sin(lat), np.cos(lat)
    so, co = np.sin(lon), np.cos(lon)
    return np.array([[-sl*co, -sl*so,  cl],
                     [-so,     co,     0.0],
                     [-cl*co, -cl*so, -sl]])


def geodetic_to_ned(lat_deg, lon_deg, h_m, anchor_lat, anchor_lon, anchor_h):
    """Geodetic -> local NED metres relative to a geodetic anchor."""
    p_ecef = geodetic_to_ecef(lat_deg, lon_deg, h_m)
    a_ecef = geodetic_to_ecef(anchor_lat, anchor_lon, anchor_h)
    Cne = _ecef_to_ned_rotation(anchor_lat, anchor_lon)
    return (p_ecef - a_ecef) @ Cne.T


def ned_to_geodetic(ned, anchor_lat, anchor_lon, anchor_h):
    """Local NED metres -> geodetic (lat_deg, lon_deg, h_m), inverse of the above."""
    Cne = _ecef_to_ned_rotation(anchor_lat, anchor_lon)
    a_ecef = geodetic_to_ecef(anchor_lat, anchor_lon, anchor_h)
    p_ecef = np.asarray(ned, float) @ Cne + a_ecef      # C^e_n = Cne^T, so ned @ Cne
    return ecef_to_geodetic(p_ecef)


# --------------------------------------------------------------------------
# NED attitude initialization (tilt from gravity, heading from the field)
# --------------------------------------------------------------------------
def init_attitude_ned(acc, mag=None, heading_rad=0.0):
    """Initial q (C^n_b, NED) from one sample. Down in body is the gravity
    direction -acc/|acc| (specific force at rest is -g). Heading comes from the
    tilt-compensated magnetic field when `mag` is given, else from `heading_rad`."""
    d_b = -np.asarray(acc, float)
    d_b = d_b / np.linalg.norm(d_b)                     # Down axis, in body
    if mag is not None:
        m = np.asarray(mag, float)
        n_b = m - (m @ d_b) * d_b                       # horizontal field = magnetic North
        n_b = n_b / np.linalg.norm(n_b)
    else:
        # level frame with an arbitrary/paired heading about Down
        ref = np.array([1.0, 0.0, 0.0])
        n_b = ref - (ref @ d_b) * d_b
        n_b = n_b / np.linalg.norm(n_b)
    e_b = np.cross(d_b, n_b)                            # East = Down x North (NED)
    Cbn = np.column_stack([n_b, e_b, d_b])             # nav axes expressed in body
    Cnb = Cbn.T                                         # body -> nav
    q = _quat_from_rotmat(Cnb)
    if mag is None and heading_rad:
        # Rotate the arbitrary-heading init about the NAV Down axis by the requested
        # heading. This is a LEFT-multiply (q_D (x) q), not a right-multiply: q maps
        # BODY->NAV, so right-multiplying by a z-quaternion rotates about the BODY z
        # axis, which coincides with nav Down only for a LEVEL device. On a tilted
        # first sample the right-multiply both mis-sets the yaw (26.6 deg out at
        # roll/pitch = 30/60) and DESTROYS the levelling this function just computed
        # -- the returned attitude no longer reproduces the measured gravity vector.
        # Down is the rotation axis, so the left-multiply leaves roll/pitch (and hence
        # C^b_n g^n = -f) exactly invariant and changes yaw by exactly `heading_rad`.
        # Gated by tests/test_tracker.py::test_heading_knob_rotates_about_nav_down.
        c, s = np.cos(heading_rad/2), np.sin(heading_rad/2)
        q = qnorm(qmul(np.array([c, 0.0, 0.0, s]), q))
    return q


# --------------------------------------------------------------------------
# IMU preintegration -- the delta-velocity / delta-position factor (eq:ot-preint),
# the accelerometer twin of Ch3's rotation factor, with first-order bias Jacobians
# (eq:ot-preint-bias) so a later bias update adjusts the increment without re-summing.
# --------------------------------------------------------------------------
@dataclass
class Preintegrated:
    dq: np.ndarray            # relative rotation increment (body i -> body j)
    dv: np.ndarray            # delta-velocity (in frame i), gravity excluded
    dp: np.ndarray            # delta-position (in frame i), gravity excluded
    dt_total: float
    ddv_dba: np.ndarray       # d dv / d b_a   (3x3)
    ddp_dba: np.ndarray       # d dp / d b_a   (3x3)


def preintegrate(gyr, acc, dt, bg, ba):
    """Preintegrate one inter-fix interval. Accumulates dq, dv, dp in the frame at
    the START of the interval, with gravity held OUT (added analytically at the
    endpoints), plus the accelerometer-bias Jacobians. Follows eq:ot-preint."""
    gyr = np.asarray(gyr, float); acc = np.asarray(acc, float)
    bg = np.asarray(bg, float); ba = np.asarray(ba, float)
    dq = np.array([1.0, 0.0, 0.0, 0.0])
    dv = np.zeros(3); dp = np.zeros(3)
    ddv_dba = np.zeros((3, 3)); ddp_dba = np.zeros((3, 3))
    for k in range(len(gyr)):
        R = rotmat(dq)                                  # rotation from frame k to frame i
        f = acc[k] - ba
        dp = dp + dv * dt + 0.5 * R @ f * dt * dt
        ddp_dba = ddp_dba + ddv_dba * dt - 0.5 * R * dt * dt
        dv = dv + R @ f * dt
        ddv_dba = ddv_dba - R * dt
        dq = qnorm(qmul(dq, dq_from_omega(gyr[k] - bg, dt)))
    return Preintegrated(dq=dq, dv=dv, dp=dp, dt_total=len(gyr) * dt,
                         ddv_dba=ddv_dba, ddp_dba=ddp_dba)


# --------------------------------------------------------------------------
# The loosely-coupled error-state EKF (sec:ot-ekf)
# --------------------------------------------------------------------------
# state-error block indices
_IP, _IV, _ITH, _IBG, _IBA = slice(0, 3), slice(3, 6), slice(6, 9), slice(9, 12), slice(12, 15)


@dataclass
class GpsFix:
    t: float                              # time (s), same clock as the IMU
    pos_ned: np.ndarray                   # (3,) position measurement in NED (m)
    pos_std: np.ndarray                   # (3,) 1-sigma position accuracy (m) -> R
    vel_ned: Optional[np.ndarray] = None  # (3,) velocity measurement (m/s), optional
    vel_std: Optional[np.ndarray] = None  # (3,) 1-sigma velocity accuracy (m/s)


@dataclass
class WindowIncrement:
    """One window displacement measurement for the cloning path: the increment `z_m`
    expressed in the window-anchored frame `C_w_n`, its calibrated covariance `R_m`
    (`R_mm` in `eq:mm-clone-innov`), and the window's endpoints. C_w_n is a FIXED
    externally supplied transform, not an estimated function of clone attitude.
    Results are conditional on that supplied frame. The filter maintains its stored
    historical attitude only for matching joint error-coordinate resets; this
    packet observation has zero historical-attitude derivative."""
    t_start: float
    t_end: float
    z_m: np.ndarray
    R_m: np.ndarray
    C_w_n: np.ndarray
    gate_chi2: Optional[float] = None


@dataclass
class TrackResult:
    t: np.ndarray                         # (N,) IMU time
    pos: np.ndarray                       # (N,3) NED position
    vel: np.ndarray                       # (N,3) NED velocity
    quat: np.ndarray                      # (N,4) scalar-first, body->NED
    bias_g: np.ndarray                    # (N,3) gyro bias
    bias_a: np.ndarray                    # (N,3) accel bias
    P_diag: np.ndarray                    # (N,15) covariance diagonal
    fix_t: np.ndarray                     # (M,) time of each processed fix
    nis: np.ndarray                       # (M,) normalized innovation squared (position, 3-dof)
    fix_innov_m: np.ndarray               # (M,) position-innovation norm (drift the fix corrects)
    fix_rejected: np.ndarray              # (M,) bool, Mahalanobis-gated fixes
    # per-fix logging hook (sec:ot-measurement-practice, fig:ot-gating): the raw
    # position innovation vector and its covariance S, so any-degree-of-freedom
    # Mahalanobis distance (e.g. the horizontal 2-dof d^2 the gating figure draws)
    # is derivable from the SINGLE source that computes S, plus the position shift
    # the fix actually applied to the track (near zero for a huge-R self-flagged fix).
    fix_innov: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))   # (M,3) NED innovation (m)
    fix_S: np.ndarray = field(default_factory=lambda: np.zeros((0, 3, 3)))    # (M,3,3) innovation covariance
    fix_dpos_m: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))  # (M,3) applied position correction
    # cloning path (sec:mm-integration): per-increment innovation + Mahalanobis d^2,
    # and how many increments were applied versus gated
    inc_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    inc_innov: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    inc_d2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    inc_applied: int = 0
    inc_rejected: int = 0
    # Optional full [position, velocity] marginal, at the same posterior epoch
    # as pos/vel/P_diag. None by default avoids an N x 6 x 6 allocation.
    P_pv: Optional[np.ndarray] = None


@dataclass
class LooselyCoupledEKF:
    """15-state error-state INS/GNSS EKF. Q from the Ch1 Allan budget (SI densities),
    R from the receiver's per-fix accuracy. `lever_arm` is the body-frame sensor->
    antenna offset l^b (eq:ot-measurement). `gate_chi2` rejects an outlier fix whose
    Mahalanobis distance exceeds the threshold (None disables)."""
    # Historical process-noise tuning on the synthetic scenario. Its statistical
    # consistency must be evaluated using the full covariance, not presumed from
    # these parameter values. The accel term is deliberately larger than the
    # raw Allan VRW because it must also absorb the unmodeled attitude->velocity
    # coupling of a consumer-grade IMU between fixes (a small tilt error leaks a
    # fraction of g into horizontal acceleration). An honest Q, not a hand-wave.
    gyro_arw: float = 3.0e-4             # gyro white noise density (rad/s/sqrt Hz)
    accel_vrw: float = 0.08             # accel white noise density (m/s^2/sqrt Hz)
    gyro_bias_rw: float = 5.0e-6        # gyro bias random walk (rad/s^2/sqrt Hz)
    accel_bias_rw: float = 3.0e-3       # accel bias random walk (m/s^3/sqrt Hz)
    lever_arm: np.ndarray = field(default_factory=lambda: np.zeros(3))
    gate_chi2: Optional[float] = 16.27   # chi2(3, 0.999) position outlier gate
    # initial covariance (cold-start ignorance is set large by the caller)
    P0_pos: float = 25.0
    P0_vel: float = 25.0
    P0_att: float = (10.0 * np.pi / 180) ** 2
    P0_heading: float = (60.0 * np.pi / 180) ** 2
    P0_bg: float = (2.0 * np.pi / 180) ** 2
    P0_ba: float = 0.25

    def run(self, t, gyr, acc, fixes, q0, p0=None, v0=None, bg0=None, ba0=None,
            increments=None, retain_pv_covariance=False):
        """`increments` optionally feeds learned (or any) window displacement
        measurements through stochastic cloning (`sec:mm-integration`). Each entry is
        a `WindowIncrement`. The bookkeeping the cloning needs is small but must be
        right: at the window start the live covariance is snapshotted as the clone and
        the cross-covariance is initialised to it; every propagation step advances the
        cross-covariance by F (the clone itself does not move); every intervening
        measurement update multiplies it by the same (I - KH); and at the window end
        the increment is applied against the pair. Dropping any of those steps turns
        the cross-covariance into zero, which is the over-confidence failure this
        machinery exists to avoid."""
        t = np.asarray(t, float)
        gyr = np.asarray(gyr, float); acc = np.asarray(acc, float)
        n = len(t)
        q = qnorm(np.asarray(q0, float))
        p = np.zeros(3) if p0 is None else np.asarray(p0, float).copy()
        v = np.zeros(3) if v0 is None else np.asarray(v0, float).copy()
        bg = np.zeros(3) if bg0 is None else np.asarray(bg0, float).copy()
        ba = np.zeros(3) if ba0 is None else np.asarray(ba0, float).copy()
        P = np.diag([self.P0_pos]*3 + [self.P0_vel]*3
                    + [self.P0_att, self.P0_att, self.P0_heading]
                    + [self.P0_bg]*3 + [self.P0_ba]*3).astype(float)

        fixes = sorted(fixes, key=lambda f: f.t)
        fi = 0
        incs = sorted(increments or [], key=lambda w: w.t_start)
        ii = 0
        clone = None          # (p_i, P_clone, P_cross, increment) while a window is open
        inc_innov = []; inc_d2 = []; inc_t = []; inc_applied = 0; inc_rejected = 0
        pos = np.zeros((n, 3)); vel = np.zeros((n, 3)); quat = np.zeros((n, 4))
        bgs = np.zeros((n, 3)); bas = np.zeros((n, 3)); Pdiag = np.zeros((n, 15))
        Ppv = np.empty((n, 6, 6)) if retain_pv_covariance else None
        fix_t = []; nis_list = []; innov_list = []; rejected = []
        innov_vec_list = []; S_list = []; dpos_list = []

        for i in range(n):
            dt = t[i] - t[i-1] if i > 0 else (t[1] - t[0] if n > 1 else 0.01)
            # ---- nominal propagation (strapdown) ----
            omega = gyr[i] - bg
            R = rotmat(q)
            a_nav = R @ (acc[i] - ba) + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            # ---- error-state covariance propagation ----
            F = np.eye(15)
            F[_IP, _IV] = np.eye(3) * dt
            F[_IV, _ITH] = -R @ _skew(acc[i] - ba) * dt
            F[_IV, _IBA] = -R * dt
            F[_ITH, _ITH] = np.eye(3) - _skew(omega) * dt
            F[_ITH, _IBG] = -np.eye(3) * dt
            Q = np.zeros((15, 15))
            Q[_IV, _IV] = np.eye(3) * self.accel_vrw**2 * dt
            Q[_ITH, _ITH] = np.eye(3) * self.gyro_arw**2 * dt
            Q[_IBG, _IBG] = np.eye(3) * self.gyro_bias_rw**2 * dt
            Q[_IBA, _IBA] = np.eye(3) * self.accel_bias_rw**2 * dt
            P = F @ P @ F.T + Q
            if clone is not None:
                clone[2] = F @ clone[2]           # cross-covariance advances by F only
            # ---- GPS updates whose timestamp has arrived ----
            while fi < len(fixes) and fixes[fi].t <= t[i] + 1e-9:
                fix = fixes[fi]; fi += 1
                p_before = p.copy()
                p, v, q, bg, ba, P, d2, innm, rej, innv, Sm = self._update(fix, p, v, q, bg, ba, P, clone)
                fix_t.append(fix.t); nis_list.append(d2)
                innov_list.append(innm); rejected.append(rej)
                innov_vec_list.append(innv); S_list.append(Sm); dpos_list.append(p - p_before)
            # ---- close an open window and apply its increment ----
            if clone is not None and t[i] >= clone[3].t_end:
                p_i, P_clone, P_cross, inc, C_b_n_i = clone
                # Historical nominal attitude is maintained with its error chart.
                # This packet's fixed supplied C_w_n has zero attitude derivative;
                # the uncertain-anchor analytical helper is a different model.
                dx, P_new, innov, S, d2 = cloned_increment_update(
                    p, p_i, P, P_cross, P_clone, inc.C_w_n, inc.z_m, inc.R_m,
                    C_b_n_i)
                inc_innov.append(innov); inc_d2.append(d2); inc_t.append(float(t[i]))
                if inc.gate_chi2 is None or d2 <= inc.gate_chi2:
                    p = p + dx[_IP]; v = v + dx[_IV]
                    q = qnorm(qmul(q, np.concatenate([[1.0], 0.5 * dx[_ITH]])))
                    bg = bg + dx[_IBG]; ba = ba + dx[_IBA]
                    P = _reset_current_covariance(P_new, dx)
                    inc_applied += 1
                else:
                    inc_rejected += 1
                clone = None
            # ---- open a clone if a window starts here ----
            # AFTER the close above, in the SAME step: back-to-back windows share an
            # instant, and if the opening check runs first a closing step can never
            # also be an opening step, so every window after the first starts one
            # sample late and its predicted displacement is short by one sample. One
            # sample in a hundred is a percent of the window, which lands straight in
            # the increment residual (`sim/tight.py` carries the same ordering and the
            # same comment; there it biased a scale state by twenty sigma).
            if clone is None and incs:
                # skip any window whose end has already passed (nothing to measure)
                while ii < len(incs) and incs[ii].t_end <= t[i]:
                    ii += 1
                if ii < len(incs) and incs[ii].t_start <= t[i]:
                    clone = [p.copy(), P.copy(), P.copy(), incs[ii], rotmat(q)]
                    ii += 1
            pos[i] = p; vel[i] = v; quat[i] = q; bgs[i] = bg; bas[i] = ba
            Pdiag[i] = np.diag(P)
            if Ppv is not None:
                Ppv[i] = P[:6, :6].copy()

        return TrackResult(
            t=t, pos=pos, vel=vel, quat=quat, bias_g=bgs, bias_a=bas, P_diag=Pdiag,
            fix_t=np.array(fix_t), nis=np.array(nis_list), fix_innov_m=np.array(innov_list),
            fix_rejected=np.array(rejected, dtype=bool),
            fix_innov=np.array(innov_vec_list).reshape(-1, 3),
            fix_S=np.array(S_list).reshape(-1, 3, 3),
            fix_dpos_m=np.array(dpos_list).reshape(-1, 3),
            inc_t=np.array(inc_t),
            inc_innov=(np.array(inc_innov).reshape(-1, 3) if inc_innov
                       else np.zeros((0, 3))),
            inc_d2=np.array(inc_d2), inc_applied=inc_applied,
            inc_rejected=inc_rejected, P_pv=Ppv)

    def _update(self, fix, p, v, q, bg, ba, P, clone=None):
        R = rotmat(q)
        # position measurement (+ lever arm), eq:ot-measurement
        h = p + R @ self.lever_arm
        H = np.zeros((3, 15)); H[:, _IP] = np.eye(3)
        if np.any(self.lever_arm):
            H[:, _ITH] = -R @ _skew(self.lever_arm)
        Rm = np.diag(np.asarray(fix.pos_std, float)**2)
        innov = np.asarray(fix.pos_ned, float) - h
        S = H @ P @ H.T + Rm
        d2 = float(innov @ np.linalg.solve(S, innov))
        innov_norm = float(np.linalg.norm(innov))
        rejected = self.gate_chi2 is not None and d2 > self.gate_chi2
        if not rejected:
            p, v, q, bg, ba, P = self._apply(H, S, innov, p, v, q, bg, ba, P, clone)
            # optional velocity update (NAV-PVT velNED); makes heading observable
            if fix.vel_ned is not None:
                Hv = np.zeros((3, 15)); Hv[:, _IV] = np.eye(3)
                vstd = np.asarray(fix.vel_std, float) if fix.vel_std is not None else np.full(3, 0.3)
                Sv = Hv @ P @ Hv.T + np.diag(vstd**2)
                innov_v = np.asarray(fix.vel_ned, float) - v
                p, v, q, bg, ba, P = self._apply(Hv, Sv, innov_v, p, v, q, bg, ba, P, clone)
        return p, v, q, bg, ba, P, d2, innov_norm, rejected, innov.copy(), S.copy()

    @staticmethod
    def _apply(H, S, innov, p, v, q, bg, ba, P, clone=None):
        """Correct both live and stored historical means with pre-update joint gains.

        Open clones also retain all covariance blocks in the injected right-error
        charts. The ordinary no-clone arithmetic is preserved in this scoped fix.
        """
        if clone is not None:
            dx, dc, P, cross, past = _joint_current_observation(
                P, clone[2], clone[1], H, S, innov)
            clone[1], clone[2] = past, cross
            P = _inject_clone_and_reset(P, clone, dx, dc)
        else:
            # Preserve the historical no-clone path exactly in this scoped fix.
            Kt = np.linalg.inv(S)
            K = P @ H.T @ Kt
            dx = K @ innov
            P = (np.eye(15) - K @ H) @ P
            P = 0.5 * (P + P.T)
        p = p + dx[_IP]; v = v + dx[_IV]
        dth = dx[_ITH]
        q = qnorm(qmul(q, np.array([1.0, 0.5*dth[0], 0.5*dth[1], 0.5*dth[2]])))
        bg = bg + dx[_IBG]; ba = ba + dx[_IBA]
        return p, v, q, bg, ba, P


def _attitude_reset(dx):
    G = np.eye(len(dx))
    G[_ITH, _ITH] -= 0.5 * _skew(dx[_ITH])
    return G


def _reset_current_covariance(P, dx):
    G = _attitude_reset(dx)
    out = G @ P @ G.T
    return 0.5 * (out + out.T)


def _joint_current_observation(P, cross, past, H, S, innovation, R=None):
    """Condition [current,past] in its existing error coordinates; no injection.

    Exact clone birth can be singular. Only innovation covariance S is solved.
    Both gains use the SAME prior cross block. Supplied R avoids subtraction when
    the caller has it; legacy call signatures reconstruct R=S-H P H.T without a
    noise floor. Returns both corrections and all three posterior blocks.
    """
    n = len(P)
    joint = np.block([[P, cross], [cross.T, past]])
    Hj = np.c_[H, np.zeros((H.shape[0], n))]
    gain = np.linalg.solve(S, Hj @ joint).T
    delta = gain @ innovation
    noise = S-H @ P @ H.T if R is None else R
    A = np.eye(2*n)-gain @ Hj
    cov = A @ joint @ A.T+gain @ noise @ gain.T
    cov = 0.5*(cov+cov.T)
    return delta[:n], delta[n:], cov[:n,:n], cov[:n,n:], cov[n:,n:]


def _inject_clone_and_reset(P, clone, dx, dc):
    """Inject stored historical position/attitude and reset BOTH joint charts.

    Historical velocity/bias means are not stored and cannot be advertised as a
    replay checkpoint. Current nominal injection remains the caller's job.
    """
    clone[0] = clone[0] + dc[_IP]
    clone[4] = clone[4] @ rotmat(qnorm(np.r_[1., 0.5*dc[_ITH]]))
    Gj, Gc = _attitude_reset(dx), _attitude_reset(dc)
    clone[1] = Gc @ clone[1] @ Gc.T
    clone[1] = 0.5*(clone[1]+clone[1].T)
    clone[2] = Gj @ clone[2] @ Gc.T
    out = Gj @ P @ Gj.T
    return 0.5*(out+out.T)


# --------------------------------------------------------------------------
# along-track / cross-track error decomposition (sec:ot-metrics)
# --------------------------------------------------------------------------
def align_trajectory_2d(src_xy, dst_xy):
    """Rigid 2D alignment (rotation + translation, no scale) of `src_xy` onto
    `dst_xy` by Umeyama/Procrustes least squares. Returns the aligned source.
    Used to bring an independent reference (e.g. ULISS's foot-mounted trajectory,
    recorded in its own planar frame) into the tracker's NED frame before scoring,
    the standard way to evaluate against a reference in a different frame."""
    src = np.asarray(src_xy, float)[:, :2]
    dst = np.asarray(dst_xy, float)[:, :2]
    mu_s, mu_d = src.mean(0), dst.mean(0)
    S = (dst - mu_d).T @ (src - mu_s)
    U, _, Vt = np.linalg.svd(S)
    D = np.diag([1.0, np.linalg.det(U @ Vt)])
    R = U @ D @ Vt
    return (src - mu_s) @ R.T + mu_d


# ULISS pedestrian route: the SINGLE source of the real-route benchmark numbers, so the
# benchmark script (06_benchmark) and the metrics figure (06_metrics) agree to the digit.
# Consumer handheld data needs a looser gate + larger process noise than the synthetic
# default (an over-tight gate death-spirals on a drifting handheld IMU), and ULISS's MTi-7
# reads +g on its UP axis (z-up sensor frame) vs the tracker's FRD, so accel+gyro flip y,z.
ULISS_FLU_TO_FRD = np.array([1.0, -1.0, -1.0])
ULISS_REAL_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1.0e-3,
                      accel_bias_rw=5.0e-3, gyro_bias_rw=2.0e-5)
ULISS_WARM_S = 10.0                     # skip the cold-start settle before scoring


def run_route_cache(npz_path, cfg=None, increments=None):
    """Run the loosely-coupled tracker over one cached ULISS route, from the cache
    straight to a `TrackResult`.

    Four scripts now need a filter run over a route cache -- the case study, the fair
    baseline battery, the tail split, and the benchmark -- and each of them was
    repeating the same four steps: load, flip FLU to FRD, build the fix list, seed
    from the first fix. Repeating it is how the flip goes missing in one of them.
    Returns the arrays alongside the result because callers need the same time base.
    """
    z = np.load(npz_path, allow_pickle=True)
    t = np.asarray(z["imu_t_s"], float)
    acc = np.asarray(z["imu_accel_ms2"], float) * ULISS_FLU_TO_FRD
    gyr = np.asarray(z["imu_gyro_rads"], float) * ULISS_FLU_TO_FRD
    fixes = [GpsFix(t=float(z["gnss_t_s"][k]), pos_ned=z["gnss_pos_ned_m"][k],
                    pos_std=z["gnss_pos_std_m"][k], vel_ned=z["gnss_vel_ned_ms"][k],
                    vel_std=np.full(3, float(z["gnss_vel_std_ms"][k])))
             for k in range(len(z["gnss_t_s"]))]
    res = LooselyCoupledEKF(**(cfg or ULISS_REAL_CFG)).run(
        t, gyr, acc, fixes, q0=init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned, increments=increments)
    return {"t": t, "accel": acc, "gyro": gyr, "fixes": fixes, "res": res, "npz": z}


# comma2k19 car segment: the SINGLE source of the vehicle-side fair state, so the
# control-input figure and the model-zoo figure share one frame, one anchor, one filter
# run and one initial state. Two scripts each building their own would be two frames.
# The u-blox live fixes in this dataset carry no per-fix accuracy, so R is assigned
# here, once, from the open-sky consumer-receiver figures of Ch5 -- a stated tuning
# choice rather than a per-script invention.
COMMA_FIX_STD_M = np.array([5.0, 5.0, 10.0])
COMMA_FIX_VEL_STD_MS = 0.5
# A phone-class IMU on a windscreen mount at highway speed: the same shape of tuning
# ULISS needed and for the same reason (the raw Allan densities do not cover the
# unmodelled tilt-to-horizontal-acceleration leak), refitted for a vehicle.
COMMA_CAR_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1.0e-3,
                     accel_bias_rw=3.0e-3, gyro_bias_rw=5.0e-6)
COMMA_FIG_DT_S = 0.02                   # the shared plotting grid both Ch7 car figures use


def comma2k19_fixes(lat_deg, lon_deg, alt_m, speed_ms, bearing_deg, t_s, anchor=None):
    """Build the tracker's fix list from the segment's u-blox live position stream.

    The receiver reports a scalar speed and a bearing rather than a velocity vector,
    so the NED velocity is reconstructed here: bearing is degrees clockwise from
    North, which is the book's `\\navframe` convention already, and the vertical
    channel is left at zero because the stream carries no vertical rate.
    Returns `(fixes, anchor)`; the anchor is the first fix's geodetic position and
    defines the local tangent plane every consumer of this segment shares.
    """
    lat = np.asarray(lat_deg, float); lon = np.asarray(lon_deg, float)
    alt = np.asarray(alt_m, float); spd = np.asarray(speed_ms, float)
    brg = np.radians(np.asarray(bearing_deg, float)); t = np.asarray(t_s, float)
    if anchor is None:
        anchor = (float(lat[0]), float(lon[0]), float(alt[0]))
    ned = geodetic_to_ned(lat, lon, alt, *anchor)
    vel = np.stack([spd * np.cos(brg), spd * np.sin(brg), np.zeros_like(spd)], axis=1)
    fixes = [GpsFix(t=float(t[k]), pos_ned=ned[k], pos_std=COMMA_FIX_STD_M.copy(),
                    vel_ned=vel[k], vel_std=np.full(3, COMMA_FIX_VEL_STD_MS))
             for k in range(t.size)]
    return fixes, anchor


def run_comma2k19_cache(npz_path, cfg=None):
    """Run the loosely-coupled tracker over the cached comma2k19 segment and return
    everything a figure needs in ONE local frame.

    This is the vehicle twin of `run_route_cache`, and it exists for the same reason:
    `fig:mm-control` and `fig:mm-classical-zoo` draw the same 60 s of driving, and the
    only way two figures cannot contradict each other about where the car was is for
    both to read one anchor, one filter run and one reference conversion.

    The returned `pose_ned_m` is the dataset's tightly-coupled vision-aided pose --
    a PSEUDO-truth, not a survey-grade reference -- lowered into the same tangent
    plane. Nothing in `res` has seen it.
    """
    z = np.load(npz_path, allow_pickle=True)
    t = np.asarray(z["imu_t_s"], float)
    acc = np.asarray(z["imu_accel_ms2"], float)      # already book FRD (z reads -g level)
    gyr = np.asarray(z["imu_gyro_rads"], float)
    fixes, anchor = comma2k19_fixes(z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"],
                                    z["gnss_speed_ms"], z["gnss_bearing_deg"], z["gnss_t_s"])
    # heading from the receiver's own first bearing, never from the reference pose:
    # gravity fixes roll and pitch, and a car's yaw has to come from somewhere fair
    q0 = init_attitude_ned(acc[0], heading_rad=np.radians(float(z["gnss_bearing_deg"][0])))
    res = LooselyCoupledEKF(**(cfg or COMMA_CAR_CFG)).run(
        t, gyr, acc, fixes, q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    lat, lon, h = ecef_to_geodetic(np.asarray(z["pose_pos_ecef_m"], float))
    pose_ned = geodetic_to_ned(lat, lon, h, *anchor)
    # The figure grid lives here rather than in either script, so the two figures
    # cannot end up on grids that differ by one sample at the end.
    can_t = np.asarray(z["can_t_s"], float)
    grid = np.arange(can_t[0], can_t[-1], COMMA_FIG_DT_S)
    pose_t = np.asarray(z["pose_t_s"], float)
    pose_on_grid = np.stack([np.interp(grid, pose_t, pose_ned[:, i]) for i in range(2)],
                            axis=1)
    return {"t": t, "accel": acc, "gyro": gyr, "fixes": fixes, "res": res,
            "anchor_lat_lon_h": np.array(anchor, float), "q0": q0,
            "pose_t_s": pose_t, "pose_ned_m": pose_ned,
            "grid_t_s": grid, "pose_ned_on_grid_m": pose_on_grid,
            "npz": z}


def dead_reckon_odometry_gyro(t, gyro, q0, bias_g, p0, psi0, speed_ms):
    """Dead-reckon from an odometry SPEED and an inertial HEADING -- the arrangement
    almost every production vehicle actually ships, and the third arm of
    `fig:mm-control`.

    The speed comes from the platform (`speed_ms` is one value per sample of `t`), the
    heading from integrating the gyro's nav-frame yaw rate off the attitude the filter
    held when the fixes stopped. Nothing here touches the accelerometer, which is why
    it does not inherit the tilt-error growth that kills a full inertial coast.
    Returns the (n,2) horizontal track and the (n,) heading.
    """
    t = np.asarray(t, float); gyro = np.asarray(gyro, float)
    spd = np.asarray(speed_ms, float)
    q = qnorm(np.asarray(q0, float).copy()); bg = np.asarray(bias_g, float)
    psi = np.empty(t.size); psi[0] = float(psi0)
    for i in range(1, t.size):
        dt = t[i] - t[i - 1]
        w = gyro[i] - bg
        psi[i] = psi[i - 1] + (rotmat(q) @ w)[2] * dt
        q = qnorm(qmul(q, dq_from_omega(w, dt)))
    step = np.diff(t, prepend=t[0])
    xy = np.empty((t.size, 2))
    xy[0] = np.asarray(p0, float)[:2]
    xy[1:, 0] = p0[0] + np.cumsum(spd[:-1] * np.cos(psi[:-1]) * step[1:])
    xy[1:, 1] = p0[1] + np.cumsum(spd[:-1] * np.sin(psi[:-1]) * step[1:])
    return xy, psi


def evaluate_uliss_route(imu_t, accel, gyro, gnss_t, gnss_pos_ned, gnss_pos_std,
                         gnss_vel_ned, gnss_vel_std, foot_t, foot_xy):
    """Run the loosely-coupled tracker on the ULISS pedestrian route and score it against
    the INDEPENDENT foot-mounted reference (rigidly aligned into NED). Returns everything
    both the benchmark and the metrics figure need, computed ONE way: the estimated and
    aligned-truth horizontal tracks, the per-foot-sample horizontal error and its
    along/cross split, the warm mask, the walk length, the position-innovation NIS, and
    the P50/P90/P99 error percentiles over the warm span. Single source => one number set."""
    a = np.asarray(accel, float) * ULISS_FLU_TO_FRD
    w = np.asarray(gyro, float) * ULISS_FLU_TO_FRD
    fixes = [GpsFix(t=float(gnss_t[k]), pos_ned=gnss_pos_ned[k], pos_std=gnss_pos_std[k],
                    vel_ned=gnss_vel_ned[k], vel_std=np.full(3, gnss_vel_std[k]))
             for k in range(len(gnss_t))]
    res = LooselyCoupledEKF(**ULISS_REAL_CFG).run(
        imu_t, w, a, fixes, q0=init_attitude_ned(a[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    est_at = np.stack([np.interp(foot_t, imu_t, res.pos[:, 0]),
                       np.interp(foot_t, imu_t, res.pos[:, 1])], axis=1)
    foot_aligned = align_trajectory_2d(foot_xy, est_at)
    perr = np.linalg.norm(est_at - foot_aligned, axis=1)
    along, cross = along_cross_track(est_at, foot_aligned)
    warm = foot_t > ULISS_WARM_S
    return {
        "res": res, "foot_t": foot_t, "est_xy": est_at, "truth_xy": foot_aligned,
        "perr": perr, "along": along, "cross": cross, "warm": warm,
        "track_len_m": float(np.sum(np.linalg.norm(np.diff(foot_aligned, axis=0), axis=1))),
        "nis_mean": float(res.nis.mean()), "n_fixes": len(fixes),
        "fix_rejected": int(res.fix_rejected.sum()),
        "p50": float(np.percentile(perr[warm], 50)),
        "p90": float(np.percentile(perr[warm], 90)),
        "p99": float(np.percentile(perr[warm], 99)),
        "along_p50": float(np.percentile(along[warm], 50)),
        "cross_p50": float(np.percentile(cross[warm], 50)),
    }


def along_cross_track(est_xy, truth_xy):
    """Decompose horizontal error into along-track and cross-track magnitudes,
    using the truth's direction of travel. Returns (along, cross) arrays (m)."""
    est_xy = np.asarray(est_xy, float)[:, :2]
    truth_xy = np.asarray(truth_xy, float)[:, :2]
    d = np.gradient(truth_xy, axis=0)
    nrm = np.linalg.norm(d, axis=1, keepdims=True)
    heading = np.divide(d, nrm, out=np.tile([1.0, 0.0], (len(d), 1)), where=nrm > 1e-9)
    err = est_xy - truth_xy
    along = np.abs(np.sum(err * heading, axis=1))
    cross_dir = np.stack([-heading[:, 1], heading[:, 0]], axis=1)
    cross = np.abs(np.sum(err * cross_dir, axis=1))
    return along, cross


# --------------------------------------------------------------------------
# synthetic tracker scenario (position + GPS truth) -- NOT in scenarios.py, which
# is attitude/calibration-only. Fixed seed; exact injected truth for NEES.
# --------------------------------------------------------------------------
def _quat_ypr(yaw, pitch, roll):
    """Scalar-first quaternion (body->NED) from a ZYX yaw-pitch-roll triple."""
    cy, sy = np.cos(yaw/2), np.sin(yaw/2)
    cp, sp = np.cos(pitch/2), np.sin(pitch/2)
    cr, sr = np.cos(roll/2), np.sin(roll/2)
    return qnorm(np.array([cr*cp*cy + sr*sp*sy, sr*cp*cy - cr*sp*sy,
                           cr*sp*cy + sr*cp*sy, cr*cp*sy - sr*sp*cy]))


def simulate_tracker_scenario(duration_s=120.0, imu_fs=100.0, gps_fs=1.0, seed=0,
                              gyro_bias=(0.5e-2, -0.3e-2, 0.4e-2),
                              accel_bias=(0.03, -0.02, 0.05),
                              gps_pos_std=3.0, gps_vel_std=0.2,
                              accel_noise=0.03, gyro_noise=1e-3,
                              gps_gap=None):
    """A winding walk at driving/walking speed with heading sweeps, gentle pitch/roll
    oscillation, and speed variation, generating: IMU (gyro+accel in body, with
    injected biases+noise), GPS position+velocity fixes (noisy), and the exact NED
    truth (pos/vel/quat/biases). The tilt + speed excitation makes all inertial biases
    observable; the resulting covariance consistency is an experimental question,
    not a property guaranteed by this excitation.
    `gps_gap=(t0,t1)` withholds fixes over an interval (a satellite outage)."""
    rng = np.random.default_rng(seed)
    n = int(duration_s * imu_fs)
    dt = 1.0 / imu_fs
    t = np.arange(n) * dt
    speed = 3.0 + 1.0 * np.sin(2 * np.pi * t / 40.0)
    yaw = 0.5 * np.sin(2 * np.pi * t / 50.0)
    pitch = 0.15 * np.sin(2 * np.pi * t / 23.0)
    roll = 0.15 * np.sin(2 * np.pi * t / 17.0)
    vx = speed * np.cos(yaw); vy = speed * np.sin(yaw); vz = 0.3 * np.sin(2 * np.pi * t / 30.0)
    vel = np.stack([vx, vy, vz], axis=1)
    pos = np.cumsum(vel, axis=0) * dt
    acc_nav = np.gradient(vel, dt, axis=0)
    quat = np.array([_quat_ypr(yaw[i], pitch[i], roll[i]) for i in range(n)])
    omega = np.zeros((n, 3))
    for i in range(1, n):
        dqq = qmul(np.array([quat[i-1][0], -quat[i-1][1], -quat[i-1][2], -quat[i-1][3]]), quat[i])
        omega[i] = 2.0 * dqq[1:] / dt
    omega[0] = omega[1]
    bg = np.array(gyro_bias, float); ba = np.array(accel_bias, float)
    gyr = np.zeros((n, 3)); acc = np.zeros((n, 3))
    for i in range(n):
        R = rotmat(quat[i])
        f_nav = acc_nav[i] - G_NED
        acc[i] = R.T @ f_nav + ba + rng.normal(0, accel_noise, 3)
        gyr[i] = omega[i] + bg + rng.normal(0, gyro_noise, 3)
    fixes = []
    step = int(imu_fs / gps_fs)
    for i in range(0, n, step):
        if gps_gap is not None and gps_gap[0] <= t[i] <= gps_gap[1]:
            continue
        fixes.append(GpsFix(
            t=t[i],
            pos_ned=pos[i] + rng.normal(0, gps_pos_std, 3),
            pos_std=np.array([gps_pos_std, gps_pos_std, gps_pos_std * 1.5]),
            vel_ned=vel[i] + rng.normal(0, gps_vel_std, 3),
            vel_std=np.full(3, gps_vel_std)))
    truth = {"pos": pos, "vel": vel, "quat": quat, "bias_g": bg, "bias_a": ba, "t": t}
    return t, gyr, acc, fixes, truth


# --------------------------------------------------------------------------
# Stochastic cloning for a learned window increment (Ch7 sec:mm-cloning,
# sec:mm-integration; MAESTRO RULING R4.14, derivation in
# agent-system/memory/sensor-fusion-expert.md 2026-07-28)
# --------------------------------------------------------------------------
#
# A learned motion model reports a displacement over a WINDOW, so its measurement is
# a function of the state at two epochs, not one. Two things follow, and both are
# easy to get wrong in the same direction (over-confidence):
#
#   1. The measurement is RELATIVE. Cloning the state at the window start and
#      keeping the cross-covariance is what stops the filter reading relative
#      information as absolute-position information it does not have.
#   2. The measurement lives in the window-anchored, gravity-aligned frame the model
#      was trained in, NOT the navigation frame. So h is not a bare position
#      difference: it carries the anchor rotation, and therefore a clone-ATTITUDE
#      block in H. That block is not a refinement -- on a 1.4 m increment it is about
#      2.4 cm per degree of yaw error, comparable to the model's own sigma, so
#      dropping it makes the update over-confident exactly where the yaw is worst.


def fixed_frame_increment_H(C_w_n, n_state=15):
    """Jacobian of fixed-packet h=C_w_n.T @ (p_current-p_past).

    C_w_n/z/R are external measurement data, so historical attitude has ZERO
    derivative. This is the model implemented by both packet update paths.
    """
    current = np.zeros((3,n_state))
    past = np.zeros((3,n_state))
    current[:,_IP] = np.asarray(C_w_n).T
    past[:,_IP] = -np.asarray(C_w_n).T
    return current,past


def cloned_increment_H(C_w_n: np.ndarray, d_pred_nav: np.ndarray,
                       C_b_n_clone: np.ndarray,
                       n_state: int = 15):
    """ANALYTICAL UNCERTAIN-ANCHOR MODEL ONLY: `eq:mm-clone-jacobian`.

    A complete estimator using this derivative must also re-evaluate its nominal
    anchor frame from the historical orientation. Fixed C_w_n packet paths instead
    use fixed_frame_increment_H; this helper is NOT their residual's derivative.

    The measurement Jacobian for a window increment
    expressed in the anchored frame, `h = C_w_n^T (p_j - p_i)`.

    Returns (H_j, H_i), the blocks acting on the CURRENT error state and on the
    CLONED error state at the window start, with the error state ordered
    [dp, dv, dtheta, dbg, dba] as `eq:ot-state`:

        H_dp_j     = +C_w_n^T
        H_dp_i     = -C_w_n^T
        H_dtheta_i = [ C_w_n^T (p_j - p_i) ]_x  Pi_psi

    `Pi_psi = e3 e3^T C_b_n(q_i)` keeps only the clone attitude error's YAW part,
    because gravity pins the window frame's other two axes: a roll or pitch error in
    the anchor does not rotate the frame the displacement is expressed in, while a
    yaw error rotates it directly.

    Two places this goes wrong while still running, both guarded here:

    * The error-state attitude of `eq:ot-errorstate` is a BODY-frame rotation
      vector, so the clone's error has to be resolved into local level BEFORE its
      vertical part is taken -- hence the `C_b_n` factor, built from the CLONE's own
      attitude, not the live one. A bare `e3 e3^T` in body axes is the same thing
      only for a perfectly level device; at forty-five degrees it keeps a fraction
      of the true yaw error and leaks roll and pitch into the block.
    * The skew acts on the ROTATED difference, `[C^T d]_x`, not on `C^T [d]_x`. In
      general those are different operators, since the similarity identity is
      `C^T [d]_x C = [C^T d]_x`. In THIS application they coincide, and the reason is
      worth keeping: `C^T [d]_x = [C^T d]_x C^T`, and for a gravity-aligned anchor
      `C = Rz(psi)` we have `C^T e3 = e3`, so `C^T Pi_psi = Pi_psi` and the two forms
      agree exactly. The printed form ships regardless; the tests pin both the general
      difference and the yaw-only agreement.

    `C_b_n_clone` is REQUIRED and has no default. An identity default would silently
    reinstate the level-device approximation that the yaw projection exists to
    prevent -- the original bug, reachable by forgetting an argument. Pass
    `np.eye(3)` explicitly if the device really is level and you mean it.
    """
    if C_b_n_clone is None:
        raise ValueError(
            "cloned_increment_H needs the CLONE's attitude C_b_n. There is no default: "
            "an identity would silently apply the level-device approximation that "
            "Pi_psi exists to avoid. Pass np.eye(3) explicitly for a level device.")
    C = np.asarray(C_w_n, float)
    d = np.asarray(d_pred_nav, float).ravel()
    C_b_n = np.asarray(C_b_n_clone, float)
    H_j = np.zeros((3, n_state))
    H_i = np.zeros((3, n_state))
    H_j[:, _IP] = C.T
    H_i[:, _IP] = -C.T
    e3 = np.array([0.0, 0.0, 1.0])
    Pi_psi = np.outer(e3, e3) @ C_b_n
    H_i[:, _ITH] = _skew(C.T @ d) @ Pi_psi
    return H_j, H_i


def cloned_increment_update(x_pos, x_clone_pos, P, P_cross, P_clone,
                            C_w_n, z_increment, R_meas, C_b_n_clone,
                            n_state: int = 15):
    """One stochastic-cloning update for a FIXED-FRAME window packet.

    C_w_n, z_increment and R_meas are immutable external observation data. The
    C_b_n_clone argument is retained for call compatibility, not used to fabricate
    an attitude derivative of this fixed-frame residual.

    `P` is the current state covariance, `P_clone` the covariance of the cloned
    state at the window start, and `P_cross` the cross-covariance between them --
    the term whose omission is the whole point of cloning. Returns
    (dx, P_new, innovation, S, d2) where `dx` is the correction to the CURRENT error
    state.

    The scalar intuition worth keeping (Kalman's check, R4.14/M2): with anchor
    variance 1, window growth q and measurement variance r, the correct innovation
    covariance is q + r and the absolute-position variance reduction is q^2/(q+r),
    which is at most the window's OWN growth. Setting the cross-covariance to zero
    gives 2 + q + r and a reduction of order the ANCHOR variance -- absolute
    position confidence the measurement never contained. Cloning does not make the
    update more informative; it refuses to fabricate information, and routes the
    relative information into the states that produced the increment.
    """
    C = np.asarray(C_w_n, float)
    p_j = np.asarray(x_pos, float)
    p_i = np.asarray(x_clone_pos, float)
    d = p_j - p_i
    H_j, H_i = fixed_frame_increment_H(C, n_state=n_state)
    P = np.asarray(P, float)
    P_cc = np.asarray(P_clone, float)
    P_jc = np.asarray(P_cross, float)
    # joint innovation covariance over the stacked (current, clone) state
    S = (H_j @ P @ H_j.T + H_j @ P_jc @ H_i.T
         + H_i @ P_jc.T @ H_j.T + H_i @ P_cc @ H_i.T
         + np.asarray(R_meas, float))
    innov = np.asarray(z_increment, float) - C.T @ d
    # gain on the CURRENT state only; the clone is discarded at the window end
    K = (P @ H_j.T + P_jc @ H_i.T) @ np.linalg.inv(S)
    dx = K @ innov
    P_new = P - K @ S @ K.T
    P_new = 0.5 * (P_new + P_new.T)
    d2 = float(innov @ np.linalg.solve(S, innov))
    return dx, P_new, innov, S, d2
