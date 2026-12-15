"""nvmt tightly-coupled GNSS/INS filter -- the estimator Ch9 builds
(book/chapters/09-gnss-imu-fusion.tex).

This is NOT a new estimator either. It is `sim.tracker.LooselyCoupledEKF` with the
measurement interface moved one layer upstream: instead of one position fix per epoch
it consumes one scalar pseudorange (and optionally one scalar range rate) per
satellite, and it carries the two receiver-clock states those raw observables need.
The predict step, the strapdown mechanization, the attitude error convention and the
bias states are all Ch6's, unchanged, and this module imports rather than restates them.

State (eq:tc-clockstate), error-state ordering as eq:ot-errorstate plus the clock:

    dx = [ dp ; dv ; dtheta ; db_g ; db_a ; d(c dt) ; d(c dt_dot) ]  in R^17

CLOCK STATES ARE CARRIED IN METRES (MAESTRO RULING CH9-R6(iv)): `clkb` is c*delta_t in
metres and `clkd` is c*delta_t_dot in metres per second. That makes the clock column of
every measurement row exactly 1 with no unit conversion buried in it, and puts the clock
block of P on the same scale as the position block. Nothing in this module ever holds a
clock quantity in seconds; a caller handing one in seconds will be wrong by 3e8 and the
tests pin the units.

Two OPTIONAL augmentations, off by default, each adding states only when asked
(sec:tc-unified -- an augmented state that the motion does not excite is harmful, so
adding one is a decision the caller makes, never a default):

    estimate_lever_arm : + dl (3)   the body-frame sensor->antenna offset l^b
    estimate_scale     : + ds (1)   a motion model's displacement scale s_mm

Frames. Everything the filter touches lives in the local NED tangent frame of
`sim.tracker` (gravity g^n = (0,0,+g), q = C^n_b, a level device reads (0,0,-g)).
Satellite positions arrive ALREADY ROTATED INTO THAT FRAME -- the caller does the
ECEF->NED rotation of eq:tc-los, because the caller owns the anchor. That conversion is
distance-preserving, so a geometric range computed in NED equals the ECEF one exactly;
the Sagnac correction and the ephemeris evaluation belong to whoever builds the epoch,
not here. This module documents WHICH LAYER CONVERTS and never converts silently.
"""
from dataclasses import dataclass, field
from typing import Optional, Sequence
import numpy as np

from .attitude import qmul, qnorm, rotmat, dq_from_omega, _skew
from .tracker import (G_NED, fixed_frame_increment_H, _joint_current_observation,
                      _inject_clone_and_reset, _reset_current_covariance)

# --------------------------------------------------------------------------
# chi-square gate thresholds. REUSE, DO NOT INVENT (playbook §7): these are the
# same two confidence levels Ch6's sec:ot-metrics already adopted, evaluated at the
# one degree of freedom a scalar pseudorange residual has instead of the two a
# horizontal position needed (where the numbers are 5.99 / 9.21).
# --------------------------------------------------------------------------
CHI2_1DOF_95 = 3.841458820694124
CHI2_1DOF_99 = 6.634896601021214
# The OPERATIONAL rejection threshold is a separate choice from the two confidence
# levels the chapter prints. Ch6 already made it: its position gate is chi2(3, 0.999),
# not chi2(3, 0.99), because a gate set at the confidence level you quote rejects one
# good measurement in a hundred and a filter recovering from a large error cannot
# afford them. This is the one-degree-of-freedom twin, and `09_integrity.py` measures
# what the tighter setting costs rather than leaving the choice to taste.
CHI2_1DOF_999 = 10.827566170662733

# error-state block indices. The first fifteen are Ch6's, byte-for-byte, so a
# 15-state Jacobian written for the loose filter drops into the top-left corner.
_IP, _IV, _ITH, _IBG, _IBA = slice(0, 3), slice(3, 6), slice(6, 9), slice(9, 12), slice(12, 15)
_ICB, _ICD = 15, 16                       # clock bias (m), clock drift (m/s)
_N_BASE = 17


@dataclass
class SatObs:
    """One satellite's raw observables at one epoch (what sec:tc-measurement calls
    "the epoch before the collapse").

    `pos_ned` / `vel_ned` are the satellite's position and velocity ALREADY in the
    tracker's local NED frame -- see the module docstring on which layer converts.
    `pr_std_m` is the per-satellite sigma of sec:tc-integrity, which a caller is meant
    to set from carrier-to-noise density ratio and elevation rather than leave constant.
    """
    sat_id: int
    pos_ned: np.ndarray
    pseudorange_m: float
    pr_std_m: float
    vel_ned: Optional[np.ndarray] = None
    range_rate_ms: Optional[float] = None
    rr_std_ms: Optional[float] = None
    cn0_dbhz: float = float("nan")
    elev_deg: float = float("nan")


@dataclass
class RawEpoch:
    """One epoch of raw measurements: a timestamp and the satellites tracked at it.
    An epoch with an EMPTY satellite list is a legal, meaningful object -- it is the
    full outage of sec:tc-partial, and the filter propagates through it."""
    t: float
    sats: Sequence[SatObs] = field(default_factory=list)


@dataclass
class WindowIncrementScaled:
    """A motion model's window displacement, with the scale of eq:tc-scale applied.

    The model reports `z_m`, a displacement in the window-anchored gravity-aligned
    frame `C_w_n`, over [t_start, t_end]. C_w_n is a fixed external packet transform;
    the residual has no historical-attitude derivative. The filter compares it against its own
    predicted displacement multiplied by the scale state, so h = s * C_w_n^T (p_j - p_i)
    and the scale column is the predicted displacement itself (eq:tc-scale). The
    stochastic-cloning bookkeeping is Ch7's (sec:mm-cloning) and is imported, not
    rewritten -- only the scale factor and its column are new here.
    """
    t_start: float
    t_end: float
    z_m: np.ndarray
    R_m: np.ndarray
    C_w_n: np.ndarray
    gate_chi2: Optional[float] = None


@dataclass
class TightResult:
    """Everything the Ch9 experiments read. Per-SATELLITE logs are flat arrays with an
    epoch index beside them, because a per-epoch ragged list is the shape that makes a
    consumer re-derive the segmentation (my own banked defect); the segmentation ships
    as data."""
    t: np.ndarray                       # (N,) IMU time
    pos: np.ndarray                     # (N,3) NED position
    vel: np.ndarray                     # (N,3) NED velocity
    quat: np.ndarray                    # (N,4) scalar-first, body->NED
    bias_g: np.ndarray                  # (N,3)
    bias_a: np.ndarray                  # (N,3)
    clk: np.ndarray                     # (N,2) [c*dt (m), c*dt_dot (m/s)]
    P_diag: np.ndarray                  # (N,n) covariance diagonal, n = state size
    lever_arm: np.ndarray               # (N,3) estimate (constant if not augmented)
    scale: np.ndarray                   # (N,) estimate (1.0 if not augmented)
    # per-epoch
    epoch_t: np.ndarray                 # (E,)
    epoch_n_sats: np.ndarray            # (E,) satellites PRESENT at the epoch
    epoch_n_used: np.ndarray            # (E,) satellites actually applied (gate passed)
    # per-satellite-measurement (flat, one entry per pseudorange offered)
    m_epoch: np.ndarray                 # (M,) index into epoch_t
    m_sat_id: np.ndarray                # (M,)
    m_innov_m: np.ndarray               # (M,) scalar innovation (m)
    m_S: np.ndarray                     # (M,) innovation variance (m^2)
    m_nis: np.ndarray                   # (M,) innov^2 / S, 1-dof chi-square
    m_rejected: np.ndarray              # (M,) bool
    m_order: np.ndarray                 # (M,) position of this satellite within its epoch
    # window-increment path (scale)
    inc_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    inc_d2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    inc_applied: int = 0
    inc_rejected: int = 0
    # covariance snapshots for the epochs named in `capture_epochs`
    captured: dict = field(default_factory=dict)

    # Optional full posterior [position,velocity] covariance at each output epoch.
    P_pv: Optional[np.ndarray] = None


@dataclass
class TightlyCoupledEKF:
    """The tightly-coupled filter of sec:tc-measurement.

    Process noise for the fifteen inertial states is Ch6's, and the defaults here are
    the SYNTHETIC tuning of `sim.tracker` (a real log needs its own configuration; that
    lesson is banked and the real configs live beside their scenarios, never inside the
    estimator).

    Clock process noise is eq:tc-clockq, driven by two power spectral densities:
    `clk_S_b` (m^2/s, the oscillator's phase noise, the white term applied directly to
    the level) and `clk_S_d` (m^2/s^3, the frequency random walk). Both are in METRES
    because the states are. The defaults are a consumer temperature-compensated crystal
    oscillator; `TCXO`/`OCXO` presets below give the contrast sec:tc-partial's "a better
    clock buys a longer useful partial outage" corollary is about.

    `sequential` selects the update form of sec:tc-measurement's "One satellite at a
    time" paragraph. `relinearize_each` decides whether each satellite's row is built
    against the state the previous satellites already moved. The chapter's equivalence
    claim (sequential == batch) holds only for `relinearize_each=False` with a diagonal
    R, and `tests/test_tight.py` pins BOTH the equivalence and its failure.
    """
    # --- inertial process noise (Ch6 synthetic tuning) ---
    gyro_arw: float = 3.0e-4
    accel_vrw: float = 0.08
    gyro_bias_rw: float = 5.0e-6
    accel_bias_rw: float = 3.0e-3
    # --- clock process noise (eq:tc-clockq), metres ---
    clk_S_b: float = 0.04                # m^2/s
    clk_S_d: float = 0.004               # m^2/s^3
    # --- geometry ---
    lever_arm: np.ndarray = field(default_factory=lambda: np.zeros(3))
    # --- augmentations (sec:tc-unified) ---
    estimate_lever_arm: bool = False
    estimate_scale: bool = False
    scale_rw: float = 0.0                # process-noise density on s_mm (1/sqrt(s))
    lever_rw: float = 0.0                # process-noise density on l^b (m/sqrt(s))
    freeze_scale_when_unobservable: bool = False
    scale0: float = 1.0
    # --- gating (sec:tc-integrity) ---
    gate_chi2_1dof: Optional[float] = CHI2_1DOF_99
    sequential: bool = True
    relinearize_each: bool = True
    use_doppler: bool = True
    # sec:tc-measurement names two terms the printed Doppler row drops. This switch
    # restores the one a rotating platform makes: the antenna is swept around the
    # inertial sensor at omega x l. Default False so the code matches eq:tc-hrow as
    # printed; the experiments MEASURE what turning it on is worth rather than
    # asserting the term is negligible.
    include_doppler_lever_rate: bool = False
    # --- initial covariance ---
    P0_pos: float = 25.0
    P0_vel: float = 25.0
    P0_att: float = (10.0 * np.pi / 180) ** 2
    P0_heading: float = (60.0 * np.pi / 180) ** 2
    P0_bg: float = (2.0 * np.pi / 180) ** 2
    P0_ba: float = 0.25
    P0_clkb: float = 900.0               # (30 m)^2
    P0_clkd: float = 25.0                # (5 m/s)^2
    P0_lever: float = 0.25               # (0.5 m)^2 per axis
    P0_scale: float = 0.04               # (0.2)^2

    # ---------------- state layout ----------------
    @property
    def i_lever(self) -> Optional[slice]:
        return slice(_N_BASE, _N_BASE + 3) if self.estimate_lever_arm else None

    @property
    def i_scale(self) -> Optional[int]:
        if not self.estimate_scale:
            return None
        return _N_BASE + (3 if self.estimate_lever_arm else 0)

    @property
    def n_state(self) -> int:
        return _N_BASE + (3 if self.estimate_lever_arm else 0) + (1 if self.estimate_scale else 0)

    def P0(self) -> np.ndarray:
        d = ([self.P0_pos] * 3 + [self.P0_vel] * 3
             + [self.P0_att, self.P0_att, self.P0_heading]
             + [self.P0_bg] * 3 + [self.P0_ba] * 3
             + [self.P0_clkb, self.P0_clkd])
        if self.estimate_lever_arm:
            d += [self.P0_lever] * 3
        if self.estimate_scale:
            d += [self.P0_scale]
        return np.diag(np.asarray(d, float))

    # ---------------- measurement model ----------------
    def pseudorange_row(self, sat: SatObs, p, q, clkb, lever, scale=None):
        """The row of eq:tc-hrow, and the predicted pseudorange that goes with it.

        Returns (h, rho_hat) with `h` the COLUMN vector whose transpose is the row, so
        the scalar quadratic form is h^T P h -- the shape order the chapter prints.

        Signs, each derived rather than pattern-matched:
          * the antenna is at p_ant = p + C^n_b l^b, and the range is
            r = ||p_sat - p_ant||, so d r / d p_ant = -u^T with u the RECEIVER->SATELLITE
            unit vector: moving toward a satellite SHORTENS the range.
          * the book's attitude error is LOCAL (body, right-multiplicative), so
            C^n_b(q (x) dq) ~ C^n_b (I + [dtheta]_x) and the antenna moves by
            -C^n_b [l^b]_x dtheta, giving d r / d dtheta = +u^T C^n_b [l^b]_x.
          * the clock bias adds directly to the range, so its column is exactly 1 --
            which is only true because the state is in metres (CH9-R6(iv)).
        """
        n = self.n_state
        C = rotmat(q)
        p_ant = np.asarray(p, float) + C @ np.asarray(lever, float)
        d = np.asarray(sat.pos_ned, float) - p_ant
        r = float(np.linalg.norm(d))
        u = d / r
        h = np.zeros(n)
        h[_IP] = -u
        h[_ITH] = (u @ C @ _skew(np.asarray(lever, float)))
        h[_ICB] = 1.0
        if self.i_lever is not None:
            # eq:tc-leverarm: the same row written in the body frame
            h[self.i_lever] = -(u @ C)
        return h, r + float(clkb)

    def range_rate_row(self, sat: SatObs, p, v, q, clkd, lever, omega=None):
        """The Doppler row: the same geometry one derivative up. Velocity block -u^T,
        clock-drift column 1. The two terms sec:tc-measurement names as knowingly
        dropped (the line of sight rotating as the satellite moves, and the lever arm
        being swept by the platform's angular rate) are dropped here too, deliberately
        and in one place, so the code matches the printed model."""
        n = self.n_state
        C = rotmat(q)
        p_ant = np.asarray(p, float) + C @ np.asarray(lever, float)
        d = np.asarray(sat.pos_ned, float) - p_ant
        r = float(np.linalg.norm(d))
        u = d / r
        v_sat = np.zeros(3) if sat.vel_ned is None else np.asarray(sat.vel_ned, float)
        h = np.zeros(n)
        h[_IV] = -u
        h[_ICD] = 1.0
        v_ant = np.asarray(v, float)
        if self.include_doppler_lever_rate and omega is not None:
            l = np.asarray(lever, float)
            w = np.asarray(omega, float)
            v_ant = v_ant + C @ np.cross(w, l)
            # v_ant carries C (w - db_g) x l, so perturbing the attitude gives
            # -C [w x l]_x dtheta and perturbing the gyro bias gives +C [l]_x db_g
            h[_ITH] = u @ C @ _skew(np.cross(w, l))
            h[_IBG] = -(u @ C @ _skew(l))
        return h, float(u @ (v_sat - v_ant)) + float(clkd)

    # ---------------- propagation ----------------
    def _FQ(self, dt, R, acc_corrected, omega, scale_frozen=False):
        n = self.n_state
        F = np.eye(n)
        F[_IP, _IV] = np.eye(3) * dt
        F[_IV, _ITH] = -R @ _skew(acc_corrected) * dt
        F[_IV, _IBA] = -R * dt
        F[_ITH, _ITH] = np.eye(3) - _skew(omega) * dt
        F[_ITH, _IBG] = -np.eye(3) * dt
        F[_ICB, _ICD] = dt                       # the clock integrates its own drift
        Q = np.zeros((n, n))
        Q[_IV, _IV] = np.eye(3) * self.accel_vrw**2 * dt
        Q[_ITH, _ITH] = np.eye(3) * self.gyro_arw**2 * dt
        Q[_IBG, _IBG] = np.eye(3) * self.gyro_bias_rw**2 * dt
        Q[_IBA, _IBA] = np.eye(3) * self.accel_bias_rw**2 * dt
        # eq:tc-clockq, integrated over dt. Driven by S_d alone this is exactly the
        # constant-velocity block of eq:mm-cv; the S_b*dt corner is the one term with
        # no kinematic counterpart.
        Q[_ICB, _ICB] = self.clk_S_b * dt + self.clk_S_d * dt**3 / 3.0
        Q[_ICB, _ICD] = self.clk_S_d * dt**2 / 2.0
        Q[_ICD, _ICB] = Q[_ICB, _ICD]
        Q[_ICD, _ICD] = self.clk_S_d * dt
        if self.i_lever is not None and self.lever_rw:
            Q[self.i_lever, self.i_lever] = np.eye(3) * self.lever_rw**2 * dt
        if self.i_scale is not None and self.scale_rw and not scale_frozen:
            # sec:tc-scale, first defence: a state that carries process noise while it
            # is unobservable grows an appetite, and the first fix after the outage is
            # where it does its damage. Freezing sets this term to zero, nothing else.
            Q[self.i_scale, self.i_scale] = self.scale_rw**2 * dt
        return F, Q

    # ---------------- the run ----------------
    def run(self, t, gyr, acc, epochs, q0, p0=None, v0=None, bg0=None, ba0=None,
            clk0=(0.0, 0.0), lever0=None, increments=None, capture_epochs=(),
            retain_pv_covariance=False):
        """`capture_epochs` names epoch INDICES whose covariance is to be stored
        immediately before and immediately after that epoch's update. fig:tc-partial
        draws exactly that pair, and a figure agent must not have to re-run an
        estimator to get it -- the before/after ellipses come out of the same run that
        produced every number beside them."""
        t = np.asarray(t, float)
        gyr = np.asarray(gyr, float)
        acc = np.asarray(acc, float)
        n = len(t)
        ns = self.n_state
        q = qnorm(np.asarray(q0, float))
        p = np.zeros(3) if p0 is None else np.asarray(p0, float).copy()
        v = np.zeros(3) if v0 is None else np.asarray(v0, float).copy()
        bg = np.zeros(3) if bg0 is None else np.asarray(bg0, float).copy()
        ba = np.zeros(3) if ba0 is None else np.asarray(ba0, float).copy()
        clkb, clkd = float(clk0[0]), float(clk0[1])
        lever = (np.asarray(self.lever_arm, float).copy() if lever0 is None
                 else np.asarray(lever0, float).copy())
        scale = float(self.scale0)
        P = self.P0()

        epochs = sorted(epochs, key=lambda e: e.t)
        ei = 0
        incs = sorted(increments or [], key=lambda w: w.t_start)
        ii = 0
        clone = None

        pos = np.zeros((n, 3)); vel = np.zeros((n, 3)); quat = np.zeros((n, 4))
        bgs = np.zeros((n, 3)); bas = np.zeros((n, 3)); clks = np.zeros((n, 2))
        Ppv = np.empty((n,6,6)) if retain_pv_covariance else None
        Pd = np.zeros((n, ns)); levers = np.zeros((n, 3)); scales = np.zeros(n)
        ep_t = []; ep_ns = []; ep_used = []
        m_ep = []; m_id = []; m_in = []; m_S = []; m_nis = []; m_rej = []; m_ord = []
        inc_t = []; inc_d2 = []; inc_applied = 0; inc_rejected = 0
        # "unobservable" for the freeze test means: no absolute evidence has arrived
        # within the last `freeze_after_s`. Gating the freeze on the ARRIVAL OF
        # EVIDENCE rather than on a timer is sec:tc-scale's third defence; the timer
        # here is only how long we wait before declaring the evidence gone.
        last_sat_t = -np.inf
        want_capture = {int(k) for k in capture_epochs}
        captured = {}

        for i in range(n):
            dt = t[i] - t[i-1] if i > 0 else (t[1] - t[0] if n > 1 else 0.01)
            omega = gyr[i] - bg
            R = rotmat(q)
            f = acc[i] - ba
            a_nav = R @ f + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            clkb = clkb + clkd * dt                       # the clock propagates itself
            frozen = (self.freeze_scale_when_unobservable
                      and (t[i] - last_sat_t) > 1.0)
            F, Q = self._FQ(dt, R, f, omega, scale_frozen=frozen)
            P = F @ P @ F.T + Q
            if clone is not None:
                clone[2] = F @ clone[2]

            while ei < len(epochs) and epochs[ei].t <= t[i] + 1e-9:
                ep = epochs[ei]; ei += 1
                k_ep = ei - 1
                if k_ep in want_capture:
                    captured[k_ep] = {"t_s": float(ep.t), "P_before": P.copy(),
                                      "pos_before": p.copy(),
                                      "los_ned": np.array([np.asarray(sat.pos_ned, float)
                                                           - (p + rotmat(q) @ lever)
                                                           for sat in ep.sats]).reshape(-1, 3),
                                      "n_sats": len(ep.sats)}
                    if captured[k_ep]["los_ned"].size:
                        d = captured[k_ep]["los_ned"]
                        captured[k_ep]["los_ned"] = d / np.linalg.norm(d, axis=1, keepdims=True)
                out = self._update_epoch(ep, p, v, q, bg, ba, clkb, clkd, lever, scale, P,
                                         clone, omega=omega)
                p, v, q, bg, ba, clkb, clkd, lever, scale, P, logs = out
                ep_t.append(ep.t); ep_ns.append(len(ep.sats))
                ep_used.append(int(sum(1 for r in logs if not r[3])))
                for order, (sid, innov, Sv, rej, nis) in enumerate(logs):
                    m_ep.append(len(ep_t) - 1); m_id.append(sid); m_in.append(innov)
                    m_S.append(Sv); m_nis.append(nis); m_rej.append(rej); m_ord.append(order)
                if ep.sats:
                    last_sat_t = ep.t
                if k_ep in want_capture:
                    captured[k_ep]["P_after"] = P.copy()
                    captured[k_ep]["pos_after"] = p.copy()

            if clone is not None and t[i] >= clone[3].t_end:
                p_i, P_clone, P_cross, inc, C_b_n_i = clone
                res = self._increment_update(p, p_i, P, P_cross, P_clone, inc, C_b_n_i, scale)
                dx, P_new, d2 = res
                inc_t.append(float(t[i])); inc_d2.append(d2)
                if inc.gate_chi2 is None or d2 <= inc.gate_chi2:
                    p, v, q, bg, ba, clkb, clkd, lever, scale = self._apply_dx(
                        dx, p, v, q, bg, ba, clkb, clkd, lever, scale)
                    P = _reset_current_covariance(P_new, dx)
                    inc_applied += 1
                else:
                    inc_rejected += 1
                clone = None

            # Open the next window AFTER closing the previous one, in the SAME step.
            # Doing it before the close (which is how the loosely-coupled tracker's
            # loop happens to be ordered) leaves back-to-back windows one sample short
            # at the joint, because the closing step cannot also be an opening step.
            # One sample in two hundred is half a percent of the window's displacement,
            # and a scale state estimated from those windows absorbs it as a scale
            # error -- measured at +1.2 % before this was fixed, on a state whose own
            # sigma was 0.0006. A bias of twenty sigma is not a tuning problem.
            if clone is None and incs:
                while ii < len(incs) and incs[ii].t_end <= t[i]:
                    ii += 1
                if ii < len(incs) and incs[ii].t_start <= t[i]:
                    clone = [p.copy(), P.copy(), P.copy(), incs[ii], rotmat(q)]
                    ii += 1

            pos[i] = p; vel[i] = v; quat[i] = q; bgs[i] = bg; bas[i] = ba
            clks[i] = (clkb, clkd); Pd[i] = np.diag(P)
            if Ppv is not None:
                Ppv[i] = P[:6,:6].copy()
            levers[i] = lever; scales[i] = scale

        return TightResult(
            t=t, pos=pos, vel=vel, quat=quat, bias_g=bgs, bias_a=bas, clk=clks,
            P_diag=Pd, lever_arm=levers, scale=scales,
            epoch_t=np.array(ep_t, float), epoch_n_sats=np.array(ep_ns, int),
            epoch_n_used=np.array(ep_used, int),
            m_epoch=np.array(m_ep, int), m_sat_id=np.array(m_id, int),
            m_innov_m=np.array(m_in, float), m_S=np.array(m_S, float),
            m_nis=np.array(m_nis, float), m_rejected=np.array(m_rej, bool),
            m_order=np.array(m_ord, int),
            inc_t=np.array(inc_t, float), inc_d2=np.array(inc_d2, float),
            inc_applied=inc_applied, inc_rejected=inc_rejected,
            captured=captured, P_pv=Ppv)

    # ---------------- one epoch ----------------
    def _update_epoch(self, ep, p, v, q, bg, ba, clkb, clkd, lever, scale, P, clone,
                      omega=None):
        logs = []
        if self.sequential:
            # the state the rows are built against. With relinearize_each=False every
            # row uses the PROPAGATED state (the batch linearization point), which is
            # the condition under which the chapter's equivalence claim holds.
            frozen = None if self.relinearize_each else (p.copy(), rotmat(q).copy(),
                                                         v.copy(), lever.copy(), float(clkb),
                                                         float(clkd))
            # With the linearization point held fixed, the k-th residual must be taken
            # against the point the rows were built at, corrected by everything the
            # earlier satellites have already moved: nu_k = z_k - h_k(x0) - h_k^T dx.
            # Dropping that correction term is what turns the "algebraically
            # equivalent" claim into a false one, and it is the same shape of error
            # either way round -- so the accumulator exists in the code, and the test
            # that would fail without it is the equivalence test itself.
            dx_acc = np.zeros(self.n_state)
            # Frozen rows and accumulators stay in one error chart. With a live
            # clone, defer BOTH nominal injections/resets until all rows finish.
            defer_joint = frozen is not None and clone is not None
            dc_acc = np.zeros(self.n_state) if defer_joint else None
            for sat in ep.sats:
                if frozen is None:
                    h, pred = self.pseudorange_row(sat, p, q, clkb, lever, scale)
                    innov0 = 0.0
                else:
                    h, pred = self._row_at(sat, frozen)
                    innov0 = float(h @ dx_acc)
                innov = float(sat.pseudorange_m) - pred - innov0
                S = float(h @ P @ h) + float(sat.pr_std_m) ** 2
                nis = innov * innov / S
                rej = self.gate_chi2_1dof is not None and nis > self.gate_chi2_1dof
                logs.append((int(sat.sat_id), innov, S, bool(rej), nis))
                if not rej:
                    dx, P = self._kalman_scalar(h, S, innov, P, clone, clone_delta_acc=dc_acc)
                    dx_acc = dx_acc + dx
                    if not defer_joint:
                        p, v, q, bg, ba, clkb, clkd, lever, scale = self._apply_dx(
                            dx, p, v, q, bg, ba, clkb, clkd, lever, scale)
                    if self.use_doppler and sat.range_rate_ms is not None:
                        if frozen is None:
                            hv, predv = self.range_rate_row(sat, p, v, q, clkd, lever,
                                                           omega=omega)
                            innv0 = 0.0
                        else:
                            hv, predv = self._rr_row_at(sat, frozen)
                            innv0 = float(hv @ dx_acc)
                        rr_std = sat.rr_std_ms if sat.rr_std_ms is not None else 0.3
                        innv = float(sat.range_rate_ms) - predv - innv0
                        Sv = float(hv @ P @ hv) + float(rr_std) ** 2
                        dxv, P = self._kalman_scalar(hv, Sv, innv, P, clone, clone_delta_acc=dc_acc)
                        dx_acc = dx_acc + dxv
                        if not defer_joint:
                            p, v, q, bg, ba, clkb, clkd, lever, scale = self._apply_dx(
                                dxv, p, v, q, bg, ba, clkb, clkd, lever, scale)
            if defer_joint:
                p, v, q, bg, ba, clkb, clkd, lever, scale = self._apply_dx(
                    dx_acc, p, v, q, bg, ba, clkb, clkd, lever, scale)
                P = _inject_clone_and_reset(P, clone, dx_acc, dc_acc)
        else:
            # batch: stack the rows that pass their own gate, one matrix update
            rows = []; innovs = []; sig2 = []
            for sat in ep.sats:
                h, pred = self.pseudorange_row(sat, p, q, clkb, lever, scale)
                innov = float(sat.pseudorange_m) - pred
                S = float(h @ P @ h) + float(sat.pr_std_m) ** 2
                nis = innov * innov / S
                rej = self.gate_chi2_1dof is not None and nis > self.gate_chi2_1dof
                logs.append((int(sat.sat_id), innov, S, bool(rej), nis))
                if not rej:
                    rows.append(h); innovs.append(innov); sig2.append(float(sat.pr_std_m) ** 2)
                    if self.use_doppler and sat.range_rate_ms is not None:
                        hv, predv = self.range_rate_row(sat, p, v, q, clkd, lever)
                        rr_std = sat.rr_std_ms if sat.rr_std_ms is not None else 0.3
                        rows.append(hv); innovs.append(float(sat.range_rate_ms) - predv)
                        sig2.append(float(rr_std) ** 2)
            if rows:
                H = np.array(rows); z = np.array(innovs); Rm = np.diag(sig2)
                S = H @ P @ H.T + Rm
                if clone is not None:
                    dx, dc, P, cross, past = _joint_current_observation(
                        P, clone[2], clone[1], H, S, z, Rm)
                    clone[1], clone[2] = past, cross
                    P = _inject_clone_and_reset(P, clone, dx, dc)
                else:
                    K = P @ H.T @ np.linalg.inv(S)
                    dx = K @ z
                    A = np.eye(self.n_state) - K @ H
                    P = A @ P @ A.T + K @ Rm @ K.T
                    P = 0.5 * (P + P.T)
                p, v, q, bg, ba, clkb, clkd, lever, scale = self._apply_dx(
                    dx, p, v, q, bg, ba, clkb, clkd, lever, scale)
        return p, v, q, bg, ba, clkb, clkd, lever, scale, P, logs

    def _row_at(self, sat, frozen):
        """Build a row at a FIXED linearization point (the propagated state), which is
        what makes sequential and batch algebraically identical."""
        p0, C0, v0, lever0, clkb0, clkd0 = frozen
        n = self.n_state
        p_ant = p0 + C0 @ lever0
        d = np.asarray(sat.pos_ned, float) - p_ant
        r = float(np.linalg.norm(d))
        u = d / r
        h = np.zeros(n)
        h[_IP] = -u
        h[_ITH] = u @ C0 @ _skew(lever0)
        h[_ICB] = 1.0
        if self.i_lever is not None:
            h[self.i_lever] = -(u @ C0)
        return h, r + clkb0

    def _rr_row_at(self, sat, frozen):
        """The Doppler twin of `_row_at`, at the same fixed linearization point."""
        p0, C0, v0, lever0, clkb0, clkd0 = frozen
        n = self.n_state
        d = np.asarray(sat.pos_ned, float) - (p0 + C0 @ lever0)
        u = d / float(np.linalg.norm(d))
        v_sat = np.zeros(3) if sat.vel_ned is None else np.asarray(sat.vel_ned, float)
        h = np.zeros(n)
        h[_IV] = -u
        h[_ICD] = 1.0
        return h, float(u @ (v_sat - v0)) + clkd0

    @staticmethod
    def _kalman_scalar(h, S, innov, P, clone=None, *, clone_delta_acc=None):
        """One scalar correction in Joseph form. Joseph rather than the short form
        because a tightly-coupled filter applies dozens of scalar updates per second
        and the short form's asymmetry accumulates; Joseph keeps P positive
        semi-definite by construction and costs one extra product at this size."""
        if clone is not None:
            dx, dc, P, cross, past = _joint_current_observation(
                P, clone[2], clone[1], np.atleast_2d(h), np.array([[S]]), np.array([innov]))
            clone[1], clone[2] = past, cross
            if clone_delta_acc is None:
                P = _inject_clone_and_reset(P, clone, dx, dc)
            else:
                clone_delta_acc += dc
            return dx, P
        n = P.shape[0]
        K = (P @ h) / S
        dx = K * innov
        A = np.eye(n) - np.outer(K, h)
        sigma2 = S - float(h @ P @ h)
        P = A @ P @ A.T + np.outer(K, K) * sigma2
        P = 0.5 * (P + P.T)
        return dx, P

    def _apply_dx(self, dx, p, v, q, bg, ba, clkb, clkd, lever, scale):
        p = p + dx[_IP]
        v = v + dx[_IV]
        dth = dx[_ITH]
        q = qnorm(qmul(q, np.array([1.0, 0.5*dth[0], 0.5*dth[1], 0.5*dth[2]])))
        bg = bg + dx[_IBG]
        ba = ba + dx[_IBA]
        clkb = clkb + float(dx[_ICB])
        clkd = clkd + float(dx[_ICD])
        if self.i_lever is not None:
            lever = lever + dx[self.i_lever]
        if self.i_scale is not None:
            scale = scale + float(dx[self.i_scale])
        return p, v, q, bg, ba, clkb, clkd, lever, scale

    # ---------------- the scaled window increment (eq:tc-scale) ----------------
    def _increment_update(self, p_j, p_i, P, P_cross, P_clone, inc, C_b_n_i, scale):
        n = self.n_state
        C = np.asarray(inc.C_w_n, float)
        d = np.asarray(p_j, float) - np.asarray(p_i, float)
        H_j, H_i = fixed_frame_increment_H(C, n_state=n)
        # h = s * C^T (p_j - p_i): every block that acts through the displacement is
        # multiplied by the scale, and the scale gets a column of its own equal to the
        # PREDICTED DISPLACEMENT (eq:tc-scale).
        H_j = H_j * scale
        H_i = H_i * scale
        d_w = C.T @ d
        if self.i_scale is not None:
            H_j[:, self.i_scale] = d_w
        S = (H_j @ P @ H_j.T + H_j @ P_cross @ H_i.T
             + H_i @ P_cross.T @ H_j.T + H_i @ P_clone @ H_i.T
             + np.asarray(inc.R_m, float))
        innov = np.asarray(inc.z_m, float) - scale * d_w
        K = (P @ H_j.T + P_cross @ H_i.T) @ np.linalg.inv(S)
        dx = K @ innov
        P_new = P - K @ S @ K.T
        P_new = 0.5 * (P_new + P_new.T)
        d2 = float(innov @ np.linalg.solve(S, innov))
        return dx, P_new, d2


# --------------------------------------------------------------------------
# Oscillator presets. sec:tc-partial's corollary -- "a better clock buys a longer
# useful partial outage" -- is a claim about these two numbers, so they live in one
# place and every experiment quotes them rather than inventing its own.
#
# Both are expressed in METRES (S_b in m^2/s, S_d in m^2/s^3), i.e. the seconds-domain
# Allan densities already multiplied by c^2. The seconds-domain constants themselves
# are NOT printed here: the chapter deliberately did not harden the h0/h-2 conversion
# into print (sec:tc-measurement's src block says why), and neither does this module.
# These two pairs are a modelling CHOICE that produces the qualitative TCXO/OCXO
# contrast, not a datasheet reading, and the experiments say so in their caches.
# --------------------------------------------------------------------------
# THESE ARE FILTER PROCESS-NOISE SETTINGS, NOT HARDWARE. Handing the quiet pair to a
# filter whose receiver actually carries the noisy oscillator makes the filter
# over-confident about its own clock and it diverges -- measured, 483x worse, which is
# how this warning got written. The oscillator corollary is run by changing the
# SCENARIO's clock and telling the filter the truth, never by changing the filter alone.
CLK_TCXO = dict(clk_S_b=0.04, clk_S_d=0.004)     # consumer temperature-compensated
CLK_OCXO = dict(clk_S_b=4.0e-4, clk_S_d=4.0e-7)  # ~1e4x quieter frequency random walk


@dataclass
class Snapshot:
    """One standalone position solution: what a receiver hands a LOOSELY-coupled
    filter, and what it cannot hand one below four satellites."""
    ok: bool
    n_sats: int
    pos_ned: Optional[np.ndarray] = None
    clkb_m: float = float("nan")
    cov_pos: Optional[np.ndarray] = None       # 3x3 position covariance (m^2)
    cov_clk: float = float("nan")              # clock-bias variance (m^2)
    reason: str = ""


@dataclass
class SnapshotVelocity:
    """The Doppler twin of `Snapshot`: velocity and clock DRIFT from one epoch's range
    rates. Same four unknowns, same four-satellite floor, and the same fact that a
    filter does not need it re-solved because it propagates both."""
    ok: bool
    n_sats: int
    vel_ned: Optional[np.ndarray] = None
    clkd_ms: float = float("nan")
    cov_vel: Optional[np.ndarray] = None
    reason: str = ""


def snapshot_velocity_solve(epoch, pos_ned):
    """Least-squares velocity + clock drift from one epoch of range rates.

    Linear given the geometry, so no iteration: each satellite contributes
    `rho_dot_k = u_k . (v_sat_k - v) + c dt_dot`. `pos_ned` only fixes the line-of-sight
    directions, and a few metres of error there moves a unit vector by parts in 1e7.
    """
    sats = [s for s in epoch.sats if s.range_rate_ms is not None and s.vel_ned is not None]
    m = len(sats)
    if m < 4:
        return SnapshotVelocity(ok=False, n_sats=m,
                                reason=f"{m} Doppler measurements: the solve needs four")
    p = np.asarray(pos_ned, float)
    H = np.zeros((m, 4)); z = np.zeros(m); w = np.zeros(m)
    for k, s in enumerate(sats):
        d = np.asarray(s.pos_ned, float) - p
        u = d / np.linalg.norm(d)
        H[k, :3] = -u
        H[k, 3] = 1.0
        z[k] = float(s.range_rate_ms) - float(u @ np.asarray(s.vel_ned, float))
        w[k] = 1.0 / (float(s.rr_std_ms if s.rr_std_ms is not None else 0.3) ** 2)
    W = np.diag(w)
    N = H.T @ W @ H
    if np.linalg.matrix_rank(N, tol=1e-9) < 4:
        return SnapshotVelocity(ok=False, n_sats=m, reason="rank deficient geometry")
    x = np.linalg.solve(N, H.T @ W @ z)
    cov = np.linalg.inv(N)
    return SnapshotVelocity(ok=True, n_sats=m, vel_ned=x[:3], clkd_ms=float(x[3]),
                            cov_vel=cov[:3, :3])


def snapshot_solve(epoch, p_init=None, clkb_init=0.0, max_iter=10, tol=1e-4):
    """The memoryless least-squares fix of \\cref{eq:pseudorange} -- four unknowns,
    so four equations, re-solved from scratch at every epoch with nothing carried over.

    This is deliberately implemented as its own function rather than as a mode of the
    filter, because sec:tc-partial's argument is precisely that these are different
    machines: "four is the price of memorylessness, and a filter has memory". Below four
    satellites this returns `ok=False` and NO position, which is the loosely-coupled
    filter's whole problem stated in code.

    Weighting is 1/sigma^2 per satellite, so the returned covariance is the standard
    (H^T W H)^-1 and is comparable with the filter's own position block.
    """
    sats = list(epoch.sats)
    m = len(sats)
    if m < 4:
        return Snapshot(ok=False, n_sats=m,
                        reason=f"{m} satellites: a standalone solution needs four")
    p = np.zeros(3) if p_init is None else np.asarray(p_init, float).copy()
    b = float(clkb_init)
    W = np.diag([1.0 / float(s.pr_std_m) ** 2 for s in sats])
    for _ in range(max_iter):
        H = np.zeros((m, 4)); r = np.zeros(m)
        for k, s in enumerate(sats):
            d = np.asarray(s.pos_ned, float) - p
            rng = float(np.linalg.norm(d))
            u = d / rng
            H[k, :3] = -u
            H[k, 3] = 1.0
            r[k] = float(s.pseudorange_m) - (rng + b)
        N = H.T @ W @ H
        if np.linalg.matrix_rank(N, tol=1e-9) < 4:
            return Snapshot(ok=False, n_sats=m,
                            reason="geometry is rank deficient in (position, clock)")
        dx = np.linalg.solve(N, H.T @ W @ r)
        p = p + dx[:3]; b = b + dx[3]
        if np.linalg.norm(dx) < tol:
            cov = np.linalg.inv(N)
            return Snapshot(ok=True, n_sats=m, pos_ned=p, clkb_m=b,
                            cov_pos=cov[:3, :3], cov_clk=float(cov[3, 3]))
    return Snapshot(ok=False, n_sats=m, reason="did not converge")


def satellite_states_ned(scn):
    """(satellite position, satellite velocity) in NED, one row per observation, for a
    `sim.gnss_scenario.TightScenario`, plus a string naming WHERE THEY CAME FROM.

    Where a satellite is, is an EPHEMERIS fact: a receiver computes it from the
    navigation message without knowing its own position to better than a few hundred
    metres. So this function does exactly what a receiver does. It evaluates the
    scenario's own constellation at each epoch through
    `gnss_constellation.transmit_geometry` -- the same Sagnac-consistent transmit-time
    geometry the scenario used, called rather than reimplemented -- at the SCENARIO
    ANCHOR, a fixed published point, and not at the platform's true position.

    The residual dependence on the point it is evaluated at is a transit-time effect:
    an error `d` in the assumed receiver position changes the flight time by `d/c` and
    therefore moves the satellite by `|v_sat| d / c`, about a millimetre per hundred
    metres. `sat_state_anchor_sensitivity_mm_per_100m` in the caches measures it rather
    than asserting it. Nothing about the platform's motion reaches the filter this way,
    which is a property a reader can check by reading these fifteen lines.

    Two paths, and the choice is published rather than hidden:

      "published"    the scenario emits `obs_sat_pos_ned_m` / `obs_sat_vel_ned_m_s`.
                     Preferred when present; nothing is recomputed.
      "ephemeris_at_anchor"  the path above.
    """
    pos = getattr(scn, "obs_sat_pos_ned_m", None)
    vel = getattr(scn, "obs_sat_vel_ned_m_s", None)
    if pos is not None and vel is not None:
        return np.asarray(pos, float), np.asarray(vel, float), "published"

    from .gnss_constellation import Constellation, transmit_geometry

    const = Constellation(**dict(scn.cfg.constellation))
    anchor_ecef = np.asarray(scn.truth["anchor_ecef_m"], float)
    C_e_n = np.asarray(scn.truth["C_ecef_to_ned"], float)
    epoch_s = float(scn.cfg.epoch_s)
    obs_ep = np.asarray(scn.obs_epoch, int)
    obs_sat = np.asarray(scn.obs_sat, int)
    p_out = np.zeros((obs_ep.size, 3))
    v_out = np.zeros((obs_ep.size, 3))
    for k, t in enumerate(np.asarray(scn.t_gnss_s, float)):
        sl = scn.epoch_slice(k)
        if sl.start == sl.stop:
            continue
        g = transmit_geometry(const, epoch_s + float(t), anchor_ecef, np.zeros(3),
                              C_e_n=C_e_n)
        idx = obs_sat[sl]
        p_out[sl] = (g.sat_pos_ecef[idx] - anchor_ecef) @ C_e_n.T
        v_out[sl] = g.sat_vel_ecef[idx] @ C_e_n.T
    return p_out, v_out, "ephemeris_at_anchor"


def epochs_from_scenario(scn, sigma_from="published", elev_floor_deg=5.0):
    """Turn a `TightScenario` into the `RawEpoch` list this filter consumes.

    `sigma_from` selects the per-satellite pseudorange sigma of sec:tc-integrity:

      "published"  the scenario's own `obs_sigma_pr_m`
      "constant"   one number for every satellite, the naive choice the section
                   argues against -- kept so an experiment can MEASURE what the
                   elevation/C-N0 weighting buys instead of asserting it

    Every epoch in `t_gnss_s` becomes a `RawEpoch`, INCLUDING the ones with no
    satellites: an outage is an epoch with an empty list, not a missing epoch, and a
    consumer that dropped it would silently shorten the timeline.
    """
    sat_pos, sat_vel, source = satellite_states_ned(scn)
    pr = np.asarray(scn.obs_pseudorange_m, float)
    dop = np.asarray(scn.obs_doppler_m_s, float)
    sig = np.asarray(scn.obs_sigma_pr_m, float)
    sig_do = np.asarray(scn.obs_sigma_doppler_m_s, float)
    cn0 = np.asarray(scn.obs_cn0_dbhz, float)
    elev = np.asarray(scn.obs_elev_deg, float)
    sat_i = np.asarray(scn.obs_sat, int)
    if sigma_from == "constant":
        sig = np.full_like(sig, float(np.median(sig)))
    elif sigma_from != "published":
        raise ValueError(f"sigma_from must be 'published' or 'constant', got {sigma_from!r}")
    out = []
    for k, t in enumerate(np.asarray(scn.t_gnss_s, float)):
        sl = scn.epoch_slice(k)
        sats = [SatObs(sat_id=int(sat_i[j]), pos_ned=sat_pos[j],
                       pseudorange_m=float(pr[j]), pr_std_m=float(sig[j]),
                       vel_ned=None if sat_vel is None else sat_vel[j],
                       range_rate_ms=None if sat_vel is None else float(dop[j]),
                       rr_std_ms=float(sig_do[j]), cn0_dbhz=float(cn0[j]),
                       elev_deg=float(elev[j]))
                for j in range(sl.start, sl.stop)]
        out.append(RawEpoch(t=float(t), sats=sats))
    return out, source


# --------------------------------------------------------------------------
# The configuration this chapter's scenarios run on. Ch6's lesson, banked and
# obeyed: an estimator ships with the configuration its data needs, and the
# configuration lives beside the scenario rather than inside the estimator.
#
# The inertial numbers are the MTi-7 budget the scenario itself injects
# (`configs/noise_budget.yaml`: gyro 0.003 deg/s/sqrt(Hz) and 300 deg/h turn-on
# bias; accel 70 ug/sqrt(Hz) and 120 ug turn-on bias), with the white densities
# INFLATED 4x.
#
# HISTORICAL SELECTION: this inflation was selected using a diagonal position
# diagnostic. Those old numbers cannot establish joint covariance calibration.
# The unchanged 4x configuration is now reevaluated with the full 3x3 position
# marginal in `09_partial_visibility.py` (`consistency_*`). Its correlated-time
# segment medians are descriptive; no universal consistency verdict is implied.
#
# A REFUTED EXPLANATION, recorded so nobody re-derives it: the first rationale
# offered for this inflation was the omega x l term eq:tc-hrow drops from the Doppler
# row, which the scenario generates the truth WITH. Measured, that term is 0.063 m/s
# at the median TURNING epoch against a 0.145 m/s Doppler sigma, and restoring it
# (`include_doppler_lever_rate=True`) improves open sky by about a tenth of a metre
# while leaving the partial-visibility segments slightly worse. It is not what the
# inflation is for.
# --------------------------------------------------------------------------
MTI7_GYRO_ARW = 5.235987755982988e-05        # 0.003 deg/s/sqrt(Hz) in rad/s/sqrt(Hz)
MTI7_ACCEL_VRW = 6.864655e-04                # 70 ug/sqrt(Hz) in m/s^2/sqrt(Hz)
Q_INFLATION = 4.0

TC_SCENARIO_CFG = dict(
    gyro_arw=MTI7_GYRO_ARW * Q_INFLATION,
    accel_vrw=MTI7_ACCEL_VRW * Q_INFLATION,
    gyro_bias_rw=2.0e-7,
    accel_bias_rw=2.0e-5,
    P0_bg=(300.0 / 3600.0 * np.pi / 180.0) ** 2,     # 300 deg/h turn-on bias
    P0_ba=(120e-6 * 9.80665) ** 2,                   # 120 ug turn-on bias
    P0_att=(3.0 * np.pi / 180) ** 2,
    gate_chi2_1dof=CHI2_1DOF_999,
)


def initialize_from_first_epochs(epochs, accel0):
    """A FAIR cold start: everything the filter begins with comes from the receiver's
    own first epochs, and nothing from the truth arrays.

    Position and clock bias come from the memoryless snapshot solve; velocity and clock
    drift from the Doppler solve at that position; the attitude from gravity (roll and
    pitch) plus the heading of the solved velocity. Each initial variance comes from the
    solve that produced it rather than from a number somebody liked, and the heading
    variance is propagated from the velocity covariance through
    `d(atan2(vE,vN)) = (vN dvE - vE dvN)/|v|^2`, so a slow platform starts with an
    honestly worse heading than a fast one.

    Returns a dict ready to splat into `TightlyCoupledEKF.run`, plus `P0_*` overrides
    for the constructor and a `report` describing what it had to work with.
    """
    from .tracker import init_attitude_ned
    if not epochs:
        raise ValueError("cannot initialize: no epochs")
    # ONE epoch, the first, because the state being initialised is the state AT the
    # first epoch. Re-solving at successive epochs to "warm up" moves the answer
    # forward in time with the platform: at fourteen metres per second, three epochs
    # of warm-up put the initial position thirty metres down the road, and the filter
    # then spends its first seconds undoing that. `snapshot_solve` already iterates to
    # convergence within the epoch, which is the only warm-up this needs.
    sn = snapshot_solve(epochs[0])
    if not sn.ok:
        raise ValueError(f"cannot initialize: first epoch has no standalone fix ({sn.reason})")
    sv = snapshot_velocity_solve(epochs[0], sn.pos_ned)
    if not sv.ok:
        raise ValueError(f"cannot initialize velocity: {sv.reason}")
    vN, vE = float(sv.vel_ned[0]), float(sv.vel_ned[1])
    speed2 = vN * vN + vE * vE
    g = np.array([vN, -vE]) / max(speed2, 1e-9)         # d psi / d (vE, vN), reordered
    var_psi = float(g @ np.array([[sv.cov_vel[1, 1], sv.cov_vel[1, 0]],
                                  [sv.cov_vel[0, 1], sv.cov_vel[0, 0]]]) @ g)
    heading = float(np.arctan2(vE, vN))
    q0 = init_attitude_ned(np.asarray(accel0, float), heading_rad=heading)
    return {
        "run_kwargs": dict(q0=q0, p0=sn.pos_ned.copy(), v0=sv.vel_ned.copy(),
                           clk0=(sn.clkb_m, sv.clkd_ms)),
        "P0": dict(P0_pos=float(np.trace(sn.cov_pos) / 3.0),
                   P0_vel=float(np.trace(sv.cov_vel) / 3.0),
                   P0_clkb=float(sn.cov_clk),
                   P0_clkd=float(max(sv.cov_vel.trace() / 3.0, 1e-4)),
                   P0_heading=float(max(var_psi, (1.0 * np.pi / 180) ** 2))),
        "report": {"n_sats_pos": sn.n_sats, "n_sats_vel": sv.n_sats,
                   "heading_rad": heading, "heading_sigma_deg": float(np.degrees(np.sqrt(var_psi))),
                   "speed_ms": float(np.sqrt(speed2))},
    }


def clock_sigma_growth(cfg, dt_s, P0=(0.0, 0.0)):
    """Closed-form 1-sigma of the clock BIAS after coasting `dt_s` with no satellites,
    from eq:tc-clockq alone. Used to check the filter's own covariance against the
    model it was built from, which is the cheapest possible test of the clock block."""
    S_b, S_d = cfg["clk_S_b"], cfg["clk_S_d"]
    var = P0[0] + P0[1] * dt_s**2 + S_b * dt_s + S_d * dt_s**3 / 3.0
    return float(np.sqrt(var))
