"""Barometric height aiding for the Ch6 loosely-coupled tracker (the 10th degree of
freedom; `sec:ot-*` barometer section, user ruling CH6 10-DOF 2026-09-22).

WHY A SUBCLASS AND NOT A FLAG ON `sim.tracker`
----------------------------------------------
`sim/tracker.py` is a HASH-PINNED artifact (Ch12/Ch13 evaluation manifests; see
`prediction/tracker_ext.py` for the full story). Any edit to it, however additive,
blocks the book build. So the barometer lives here as `BaroAidedEKF`, a subclass
whose 16-state loop is a COPY of the parent's no-clone loop with two additions (the
16th state, the barometric update). The copy is GUARDED, not trusted:
`tests/test_baro.py` runs the 16-state loop with NO barometer and asserts it matches
the parent's 15-state output, so a change to the parent that is not mirrored here
fails loudly. And with `baro=None` the subclass does not run its own loop at all: it
calls the parent, so the default path is bit-identical by construction.

THE MEASUREMENT
---------------
    z = h_baro = h + b_p + v,      h = -p_D  (NED: Down is positive, height is not)
    H = [0 0 -1 | 0 ... 0 | +1]    (vertical-position column, then the 16th column)
b_p is the pressure-datum bias in HEIGHT metres: whatever the reference pressure
gets wrong (weather, the datum itself, the anchor's own height) shows up as a slowly
varying offset between barometric and true height. It is a random walk,
    b_p(k+1) = b_p(k) + w,  w ~ N(0, q_b dt).
Neither GNSS nor the barometer alone makes b_p observable; together they do: GNSS
supplies the absolute but noisy height, the barometer the precise but offset one.

UNITS, AND WHICH LAYER CONVERTS
-------------------------------
Data stays raw-faithful (pressure in Pa). Conversion to height happens at the point
of use, in `pressure_to_height_m` (International Standard Atmosphere troposphere
formula), and noise densities are carried across with the LOCAL slope
`dh_dp_m_per_pa`. Pa -> m is about -0.083 m/Pa near sea level (8.3 m per hPa).
"""
from dataclasses import dataclass, field, fields
from typing import Optional

import numpy as np

from .tracker import (G_NED, LooselyCoupledEKF, TrackResult, _IBA, _IBG, _IP, _ITH, _IV,
                      _skew, dq_from_omega, qmul, qnorm, rotmat)

__all__ = ["pressure_to_height_m", "height_to_pressure_pa", "dh_dp_m_per_pa",
           "BaroMeasurements", "BaroAidedEKF", "BaroTrackResult", "N_STATE", "I_BP"]

# ISA troposphere constants (ISO 2533): T0, lapse rate, and the exponent R*L/(g*M)
ISA_T0_K = 288.15
ISA_L_K_PER_M = 0.0065
ISA_EXP = 0.190263
ISA_P0_PA = 101325.0
N_STATE = 16
I_BP = 15                                        # index of the pressure-datum bias state


def pressure_to_height_m(press_pa, press_ref_pa=ISA_P0_PA):
    """Barometric height (m) above the level where pressure is `press_ref_pa` (ISA)."""
    return (ISA_T0_K / ISA_L_K_PER_M) * (1.0 - (np.asarray(press_pa, float) / press_ref_pa) ** ISA_EXP)


def height_to_pressure_pa(h_m, press_ref_pa=ISA_P0_PA):
    """Inverse of `pressure_to_height_m`."""
    return press_ref_pa * (1.0 - np.asarray(h_m, float) * ISA_L_K_PER_M / ISA_T0_K) ** (1.0 / ISA_EXP)


def dh_dp_m_per_pa(press_pa, press_ref_pa=ISA_P0_PA):
    """Local slope dh/dp (m/Pa, NEGATIVE) used to carry Pa noise into metres."""
    press = np.asarray(press_pa, float)
    return -(ISA_T0_K / ISA_L_K_PER_M) * ISA_EXP * (press / press_ref_pa) ** (ISA_EXP - 1.0) / press_ref_pa


@dataclass
class BaroMeasurements:
    """Barometric heights ready for the filter: `t` (M,) on the IMU clock, `h_m` (M,)
    height relative to the SAME origin as the navigation frame's zero height
    (h = -p_D), `sigma_m` scalar or (M,) 1-sigma white noise in metres."""
    t: np.ndarray
    h_m: np.ndarray
    sigma_m: np.ndarray

    @classmethod
    def from_pressure(cls, t, press_pa, press_ref_pa, sigma_pa, h_origin_m=0.0):
        """Point-of-use conversion from raw pressure. `h_origin_m` is the barometric
        height of the navigation-frame origin (subtracted so both share a zero); any
        error in it is absorbed by b_p, which is the point of the state."""
        press = np.asarray(press_pa, float)
        h = pressure_to_height_m(press, press_ref_pa) - h_origin_m
        sig = np.abs(dh_dp_m_per_pa(press, press_ref_pa)) * sigma_pa
        return cls(t=np.asarray(t, float), h_m=h, sigma_m=sig)


@dataclass
class BaroTrackResult(TrackResult):
    b_p: np.ndarray = field(default_factory=lambda: np.zeros(0))          # (N,) datum bias (m)
    baro_t: np.ndarray = field(default_factory=lambda: np.zeros(0))       # (K,) processed baro times
    baro_innov_m: np.ndarray = field(default_factory=lambda: np.zeros(0)) # (K,) innovation (m)
    baro_S_m2: np.ndarray = field(default_factory=lambda: np.zeros(0))    # (K,) innovation variance
    baro_rejected: np.ndarray = field(default_factory=lambda: np.zeros(0, bool))

    @classmethod
    def from_parent(cls, r: TrackResult, n: int):
        """Wrap a 15-state result (baro=None path) without touching its arrays."""
        kw = {f.name: getattr(r, f.name) for f in fields(TrackResult)}
        return cls(**kw, b_p=np.full(n, np.nan))


@dataclass
class BaroAidedEKF(LooselyCoupledEKF):
    """`LooselyCoupledEKF` + optional barometric height with a 16th error state.

    `baro_bias_rw_m` is the datum random-walk density q_b^(1/2) in m/sqrt(s);
    `P0_baro_bias` the initial variance of b_p (m^2) about the caller's `bp0`;
    `baro_gate_chi2` a 1-dof innovation gate (None disables)."""
    baro_bias_rw_m: float = 0.04
    P0_baro_bias: float = 25.0
    baro_gate_chi2: Optional[float] = None
    # DIAGNOSTIC ONLY (06_baro outage budget, falsification tests): boolean (16,) mask of
    # the states a BAROMETER update may correct; masked gain rows are zeroed and the
    # covariance is updated in Joseph form so it stays a valid covariance for the
    # suboptimal gain. None (default) = the ordinary update, untouched.
    baro_gain_mask: Optional[np.ndarray] = None

    def run(self, t, gyr, acc, fixes, q0, p0=None, v0=None, bg0=None, ba0=None,
            increments=None, retain_pv_covariance=False, baro=None, bp0=0.0):
        if baro is None:                   # the default path IS the parent: bit-identical
            r = super().run(t, gyr, acc, fixes, q0, p0, v0, bg0, ba0,
                            increments=increments, retain_pv_covariance=retain_pv_covariance)
            return BaroTrackResult.from_parent(r, len(np.asarray(t)))
        if increments:
            raise NotImplementedError("barometer + stochastic cloning is not implemented")
        return self._run16(t, gyr, acc, fixes, q0, p0, v0, bg0, ba0,
                           retain_pv_covariance, baro, bp0)

    # -- COPY of LooselyCoupledEKF.run's no-clone path, 15 -> 16 states ----------------
    def _run16(self, t, gyr, acc, fixes, q0, p0, v0, bg0, ba0, retain_pv, baro, bp0):
        t = np.asarray(t, float)
        gyr = np.asarray(gyr, float); acc = np.asarray(acc, float)
        n = len(t)
        q = qnorm(np.asarray(q0, float))
        p = np.zeros(3) if p0 is None else np.asarray(p0, float).copy()
        v = np.zeros(3) if v0 is None else np.asarray(v0, float).copy()
        bg = np.zeros(3) if bg0 is None else np.asarray(bg0, float).copy()
        ba = np.zeros(3) if ba0 is None else np.asarray(ba0, float).copy()
        bp = float(bp0)
        P = np.diag([self.P0_pos]*3 + [self.P0_vel]*3
                    + [self.P0_att, self.P0_att, self.P0_heading]
                    + [self.P0_bg]*3 + [self.P0_ba]*3 + [self.P0_baro_bias]).astype(float)
        x = [p, v, q, bg, ba, bp]

        fixes = sorted(fixes, key=lambda f: f.t)
        fi = 0
        bt = np.asarray(baro.t, float); bh = np.asarray(baro.h_m, float)
        bs = np.broadcast_to(np.asarray(baro.sigma_m, float), bt.shape)
        order = np.argsort(bt, kind="stable"); bt, bh, bs = bt[order], bh[order], bs[order]
        bi = 0
        pos = np.zeros((n, 3)); vel = np.zeros((n, 3)); quat = np.zeros((n, 4))
        bgs = np.zeros((n, 3)); bas = np.zeros((n, 3)); Pdiag = np.zeros((n, N_STATE))
        bps = np.zeros(n)
        Ppv = np.empty((n, 6, 6)) if retain_pv else None
        fix_t = []; nis_list = []; innov_list = []; rejected = []
        innov_vec_list = []; S_list = []; dpos_list = []
        b_t = []; b_in = []; b_S = []; b_rej = []

        for i in range(n):
            p, v, q, bg, ba, bp = x
            dt = t[i] - t[i-1] if i > 0 else (t[1] - t[0] if n > 1 else 0.01)
            omega = gyr[i] - bg
            R = rotmat(q)
            a_nav = R @ (acc[i] - ba) + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            F = np.eye(N_STATE)
            F[_IP, _IV] = np.eye(3) * dt
            F[_IV, _ITH] = -R @ _skew(acc[i] - ba) * dt
            F[_IV, _IBA] = -R * dt
            F[_ITH, _ITH] = np.eye(3) - _skew(omega) * dt
            F[_ITH, _IBG] = -np.eye(3) * dt
            Q = np.zeros((N_STATE, N_STATE))
            Q[_IV, _IV] = np.eye(3) * self.accel_vrw**2 * dt
            Q[_ITH, _ITH] = np.eye(3) * self.gyro_arw**2 * dt
            Q[_IBG, _IBG] = np.eye(3) * self.gyro_bias_rw**2 * dt
            Q[_IBA, _IBA] = np.eye(3) * self.accel_bias_rw**2 * dt
            Q[I_BP, I_BP] = self.baro_bias_rw_m**2 * dt
            P = F @ P @ F.T + Q
            x = [p, v, q, bg, ba, bp]
            while fi < len(fixes) and fixes[fi].t <= t[i] + 1e-9:
                fix = fixes[fi]; fi += 1
                p_before = x[0].copy()
                x, P, d2, innm, rej, innv, Sm = self._gnss_update16(fix, x, P)
                fix_t.append(fix.t); nis_list.append(d2)
                innov_list.append(innm); rejected.append(rej)
                innov_vec_list.append(innv); S_list.append(Sm); dpos_list.append(x[0] - p_before)
            while bi < len(bt) and bt[bi] <= t[i] + 1e-9:
                H = np.zeros((1, N_STATE)); H[0, 2] = -1.0; H[0, I_BP] = 1.0
                innov = np.array([bh[bi] - (-x[0][2] + x[5])])
                S = H @ P @ H.T + bs[bi]**2
                d2 = float(innov[0]**2 / S[0, 0])
                rej = self.baro_gate_chi2 is not None and d2 > self.baro_gate_chi2
                if not rej:
                    if self.baro_gain_mask is None:
                        x, P = self._apply16(H, S, innov, x, P)
                    else:
                        x, P = self._apply16_masked(H, S, innov, x, P, bs[bi]**2,
                                                    np.asarray(self.baro_gain_mask, bool))
                b_t.append(bt[bi]); b_in.append(innov[0]); b_S.append(S[0, 0]); b_rej.append(rej)
                bi += 1
            p, v, q, bg, ba, bp = x
            pos[i] = p; vel[i] = v; quat[i] = q; bgs[i] = bg; bas[i] = ba; bps[i] = bp
            Pdiag[i] = np.diag(P)
            if Ppv is not None:
                Ppv[i] = P[:6, :6].copy()

        return BaroTrackResult(
            t=t, pos=pos, vel=vel, quat=quat, bias_g=bgs, bias_a=bas, P_diag=Pdiag,
            fix_t=np.array(fix_t), nis=np.array(nis_list), fix_innov_m=np.array(innov_list),
            fix_rejected=np.array(rejected, dtype=bool),
            fix_innov=np.array(innov_vec_list).reshape(-1, 3),
            fix_S=np.array(S_list).reshape(-1, 3, 3),
            fix_dpos_m=np.array(dpos_list).reshape(-1, 3), P_pv=Ppv,
            b_p=bps, baro_t=np.array(b_t), baro_innov_m=np.array(b_in),
            baro_S_m2=np.array(b_S), baro_rejected=np.array(b_rej, dtype=bool))

    def _gnss_update16(self, fix, x, P):
        """Mirror of `LooselyCoupledEKF._update` with a 16-column H (b_p column zero)."""
        p, v, q, bg, ba, bp = x
        R = rotmat(q)
        h = p + R @ self.lever_arm
        H = np.zeros((3, N_STATE)); H[:, _IP] = np.eye(3)
        if np.any(self.lever_arm):
            H[:, _ITH] = -R @ _skew(self.lever_arm)
        Rm = np.diag(np.asarray(fix.pos_std, float)**2)
        innov = np.asarray(fix.pos_ned, float) - h
        S = H @ P @ H.T + Rm
        d2 = float(innov @ np.linalg.solve(S, innov))
        innov_norm = float(np.linalg.norm(innov))
        rejected = self.gate_chi2 is not None and d2 > self.gate_chi2
        if not rejected:
            x, P = self._apply16(H, S, innov, x, P)
            if fix.vel_ned is not None:
                Hv = np.zeros((3, N_STATE)); Hv[:, _IV] = np.eye(3)
                vstd = np.asarray(fix.vel_std, float) if fix.vel_std is not None else np.full(3, 0.3)
                Sv = Hv @ P @ Hv.T + np.diag(vstd**2)
                innov_v = np.asarray(fix.vel_ned, float) - x[1]
                x, P = self._apply16(Hv, Sv, innov_v, x, P)
        return x, P, d2, innov_norm, rejected, innov.copy(), S.copy()

    @staticmethod
    def _apply16_masked(H, S, innov, x, P, R, mask):
        """Diagnostic suboptimal update: gain rows outside `mask` zeroed, Joseph form."""
        p, v, q, bg, ba, bp = x
        K = P @ H.T @ np.linalg.inv(S)
        K[~mask, :] = 0.0
        dx = K @ innov
        A = np.eye(N_STATE) - K @ H
        P = A @ P @ A.T + K @ np.atleast_2d(R) @ K.T
        P = 0.5 * (P + P.T)
        p = p + dx[_IP]; v = v + dx[_IV]
        dth = dx[_ITH]
        q = qnorm(qmul(q, np.array([1.0, 0.5*dth[0], 0.5*dth[1], 0.5*dth[2]])))
        bg = bg + dx[_IBG]; ba = ba + dx[_IBA]; bp = bp + dx[I_BP]
        return [p, v, q, bg, ba, bp], P

    @staticmethod
    def _apply16(H, S, innov, x, P):
        """Same arithmetic as the parent's no-clone `_apply`, 16 states."""
        p, v, q, bg, ba, bp = x
        K = P @ H.T @ np.linalg.inv(S)
        dx = K @ innov
        P = (np.eye(N_STATE) - K @ H) @ P
        P = 0.5 * (P + P.T)
        p = p + dx[_IP]; v = v + dx[_IV]
        dth = dx[_ITH]
        q = qnorm(qmul(q, np.array([1.0, 0.5*dth[0], 0.5*dth[1], 0.5*dth[2]])))
        bg = bg + dx[_IBG]; ba = ba + dx[_IBA]; bp = bp + dx[I_BP]
        return [p, v, q, bg, ba, bp], P


def score_uliss_horizontal(res, imu_t, foot_t, foot_xy, warm_s=None):
    """Horizontal scoring of ANY tracker result against the ULISS foot reference.

    This is `sim.tracker.evaluate_uliss_route`'s scoring half, which cannot take a
    different filter because it lives in the pinned file and constructs its own
    `LooselyCoupledEKF`. A COPY, therefore, and GUARDED like the loop above:
    `tests/test_baro.py` feeds it the parent's own run and asserts it reproduces
    `evaluate_uliss_route`'s percentiles exactly, and `06_baro.py` asserts the same
    against the committed `06_benchmark.u_pos_err_p50_m`. Note the foot reference is
    RIGIDLY ALIGNED TO EACH RUN'S OWN ESTIMATE, as in the original, so a comparison
    between two filters is between two separately aligned scores."""
    from .tracker import ULISS_WARM_S, align_trajectory_2d
    warm_s = ULISS_WARM_S if warm_s is None else warm_s
    est_at = np.stack([np.interp(foot_t, imu_t, res.pos[:, 0]),
                       np.interp(foot_t, imu_t, res.pos[:, 1])], axis=1)
    foot_aligned = align_trajectory_2d(foot_xy, est_at)
    perr = np.linalg.norm(est_at - foot_aligned, axis=1)
    warm = foot_t > warm_s
    return {"perr": perr, "warm": warm,
            "p50": float(np.percentile(perr[warm], 50)),
            "p90": float(np.percentile(perr[warm], 90)),
            "p99": float(np.percentile(perr[warm], 99))}
