"""`SystemEKF`: `PriorInjectingEKF` plus the two update paths Kalman signed (protocol A3 §14).

* COVARIANCE INTERSECTION packets (K1, fix 1). A `StatePrior` carrying
  `fusion = "ci"` is fused as a KF update with P/omega and R/(1 - omega); omega minimises
  det of the posterior POSITION block over [0.05, 0.95] (golden section). The gate's d2
  uses S_CI = H P H^T / omega + R / (1 - omega) (1a); omega is logged per packet (1b);
  the division inflates the WHOLE augmented covariance, current state AND the open
  clone's blocks (1c) -- conservative by design.
* ROUTE packets with a SCHMIDT-CONSIDER lateral bias (K2, K3; fix 2, fix 3). A
  `RoutePacket` is the scalar z = n^T p_foot, H = n^T [I_2 0 ...], R = sigma_w^2. The
  consider parameter b (fixed variance sigma_b^2, never estimated) has cross-covariance
  P_xb with the FULL augmented state, clone rows included:
    (i)   P_xb = 0 at the first route packet of the gap;
    (ii)  every predict: P_xb <- F P_xb (clone rows do not move);
    (iii) route packet: S = H P H^T + H P_xb + P_xb^T H^T + sigma_b^2 + sigma_w^2,
          K = (P H^T + P_xb) / S, P <- P - K S K^T, P_xb <- P_xb - K (H P_xb + sigma_b^2);
    (iv)  every other update j: P_xb <- P_xb - K_j H_j P_xb;
    (v)   clone birth copies the current P_xb rows; clone discard drops them; the
          attitude-chart resets that act on P act on P_xb identically.

WHY A SUBCLASS IN A NEW FILE (not an edit of `tracker_ext.py`, which §13.6 names): the
RW3-J5 re-emits hash `tracker_ext.py`; editing it would make their sidecars describe
code that never ran. The loop below is the parent's loop with the additions marked
`# SYS`. With no CI packet and no route packet it is `PriorInjectingEKF` bit for bit
(test), and `sim/tracker.py` is untouched.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from sim import tracker as T
from sim.tracker import (G_NED, TrackResult, _IBA, _IBG, _IP, _ITH, _IV,
                         _attitude_reset, _inject_clone_and_reset,
                         _reset_current_covariance, _skew, cloned_increment_update,
                         dq_from_omega, fixed_frame_increment_H, qmul, qnorm, rotmat)

from .tracker_ext import FilterView, PriorInjectingEKF, PriorTrackResult

OMEGA_BOUNDS = (0.05, 0.95)
# RW3-R11 low-speed guard: the protocol's still threshold (sim.metrics.STILL_SPEED_MS)
from sim.metrics import STILL_SPEED_MS as TRACKER_COURSE_MIN_SPEED_MS   # noqa: E402
_GOLD = (np.sqrt(5.0) - 1.0) / 2.0


# --------------------------------------------------------------------------
# covariance intersection
# --------------------------------------------------------------------------

def ci_omega(P_pos: np.ndarray, R: np.ndarray, *, bounds=OMEGA_BOUNDS,
             tol: float = 1e-6) -> float:
    """omega minimising det[(omega P^-1 + (1-omega) R^-1)^-1] (the CI posterior of a
    direct measurement of the block P describes), golden section on `bounds`."""
    lo, hi = float(bounds[0]), float(bounds[1])
    if hi - lo <= 0:
        return lo
    Pi, Ri = np.linalg.inv(P_pos), np.linalg.inv(R)

    def f(w):
        return -np.linalg.slogdet(w * Pi + (1.0 - w) * Ri)[1]   # log det posterior
    a, b = lo, hi
    c, d = b - _GOLD * (b - a), a + _GOLD * (b - a)
    fc, fd = f(c), f(d)
    while b - a > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - _GOLD * (b - a); fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + _GOLD * (b - a); fd = f(d)
    return float(0.5 * (a + b))


def ci_inputs(P: np.ndarray, H: np.ndarray, R: np.ndarray, omega: float):
    """(P/omega, R/(1-omega), S_CI) -- fix 1a/1c."""
    Pw = P / omega
    Rw = R / (1.0 - omega)
    return Pw, Rw, H @ Pw @ H.T + Rw


def ci_update(x, P, z, H, R, *, omega_bounds=OMEGA_BOUNDS, omega=None):
    """Stand-alone linear CI update (for tests and the definitions): returns
    (x_post, P_post, omega, S_CI)."""
    P = np.asarray(P, float); H = np.asarray(H, float); R = np.asarray(R, float)
    if omega is None:
        sel = np.flatnonzero(np.abs(H).sum(axis=0) > 0)
        omega = (ci_omega(P[np.ix_(sel, sel)], R, bounds=omega_bounds)
                 if omega_bounds[1] > omega_bounds[0] else float(omega_bounds[0]))
    if omega >= 1.0:                              # the KF limit (R/(1-omega) -> R/0 guard)
        S = H @ P @ H.T + R
        K = P @ H.T @ np.linalg.inv(S)
        return x + K @ (z - H @ x), (np.eye(len(P)) - K @ H) @ P, 1.0, S
    Pw, Rw, S = ci_inputs(P, H, R, omega)
    K = Pw @ H.T @ np.linalg.inv(S)
    return x + K @ (z - H @ x), (np.eye(len(P)) - K @ H) @ Pw, float(omega), S


# --------------------------------------------------------------------------
# the scalar route update with a consider bias
# --------------------------------------------------------------------------

def consider_scalar_update(P, Pxb, h, innov, sigma_w, sigma_b):
    """Fix 3 (iii) on a (possibly augmented) covariance. Returns
    (dx, P_new, Pxb_new, S, K)."""
    P = np.asarray(P, float); Pxb = np.asarray(Pxb, float); h = np.asarray(h, float)
    hPxb = float(h @ Pxb)
    S = float(h @ P @ h) + 2.0 * hPxb + sigma_b ** 2 + sigma_w ** 2
    K = (P @ h + Pxb) / S
    dx = K * float(innov)
    P_new = P - S * np.outer(K, K)
    P_new = 0.5 * (P_new + P_new.T)
    Pxb_new = Pxb - K * (hPxb + sigma_b ** 2)
    return dx, P_new, Pxb_new, S, K


def scalar_cross_track_update(x, P, p_foot, normal, sigma_w, *, consider=None):
    """Stand-alone rank-1 cross-track update on a state whose first two entries are the
    horizontal position. `consider=(Pxb, sigma_b)` turns on fix 3; returns (x, P) or
    (x, P, Pxb)."""
    n = np.asarray(normal, float)
    h = np.zeros(len(P)); h[:2] = n
    innov = float(n @ np.asarray(p_foot, float)[:2] - n @ np.asarray(x, float)[:2])
    if consider is None:
        dx, Pn, _, _, _ = consider_scalar_update(P, np.zeros(len(P)), h, innov, sigma_w, 0.0)
        return np.asarray(x, float) + dx, Pn
    Pxb, sb = consider
    dx, Pn, Pxbn, _, _ = consider_scalar_update(P, Pxb, h, innov, sigma_w, sb)
    return np.asarray(x, float) + dx, Pn, Pxbn


@dataclass
class RoutePacket:
    """A scalar cross-track measurement: z = n^T p_foot, R = sigma_w^2, plus the
    consider bias variance sigma_b^2 (K3)."""
    t: float
    p_foot: np.ndarray                    # (2,) NED foot point on the route
    normal: np.ndarray                    # (2,) unit route normal at the foot point
    sigma_w: float
    sigma_b: float
    gate_chi2: Optional[float] = None
    label: str = "route"


@dataclass
class SystemTrackResult(PriorTrackResult):
    prior_omega: np.ndarray = field(default_factory=lambda: np.zeros(0))
    prior_fusion: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=object))
    prior_post_pos: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    prior_pre_pos: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    route_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    route_d2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    route_applied: int = 0
    route_rejected: int = 0
    pxb_rows: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))
    P_rows: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))
    n_tracker_framed: int = 0
    n_tracker_course_guarded: int = 0


@dataclass
class SystemEKF(PriorInjectingEKF):
    """See the module docstring. `prior_hook` may return `StatePrior`s (with optional
    `fusion` attribute "kf"/"ci") and `RoutePacket`s in one sequence."""

    # -- P_xb bookkeeping on every non-route update (fix 3 iv, v) --------------
    def _apply(self, H, S, innov, p, v, q, bg, ba, P, clone=None):     # noqa: D401
        if self._pxb is not None:
            if clone is not None:
                n = len(P)
                joint = np.block([[P, clone[2]], [clone[2].T, clone[1]]])
                Hj = np.c_[H, np.zeros((H.shape[0], n))]
                gain = np.linalg.solve(S, Hj @ joint).T
                pxb = np.r_[self._pxb, self._pxb_c]
                pxb = pxb - gain @ (Hj @ pxb)
                delta = gain @ innov
                self._pxb = _attitude_reset(delta[:n]) @ pxb[:n]
                self._pxb_c = _attitude_reset(delta[n:]) @ pxb[n:]
            else:
                K = P @ H.T @ np.linalg.inv(S)
                self._pxb = self._pxb - K @ (H @ self._pxb)
        return T.LooselyCoupledEKF._apply(H, S, innov, p, v, q, bg, ba, P, clone)

    def run(self, t, gyr, acc, fixes, q0, p0=None, v0=None, bg0=None, ba0=None,
            increments=None, retain_pv_covariance=False, prior_hook=None):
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
        self._pxb = None; self._pxb_c = None                    # SYS
        fixes = sorted(fixes, key=lambda f: f.t)
        fi = 0
        incs = sorted(increments or [], key=lambda w: w.t_start)
        ii = 0
        clone = None
        inc_innov = []; inc_d2 = []; inc_t = []; inc_applied = 0; inc_rejected = 0
        pos = np.zeros((n, 3)); vel = np.zeros((n, 3)); quat = np.zeros((n, 4))
        bgs = np.zeros((n, 3)); bas = np.zeros((n, 3)); Pdiag = np.zeros((n, 15))
        Ppv = np.empty((n, 6, 6)) if retain_pv_covariance else None
        fix_t = []; nis_list = []; innov_list = []; rejected = []
        innov_vec_list = []; S_list = []; dpos_list = []
        pr_t = []; pr_innov = []; pr_d2 = []; pr_kind = []; pr_label = []
        pr_applied = 0; pr_rejected = 0; pr_gated_only = 0
        pr_omega = []; pr_fusion = []; pr_pre = []; pr_post = []          # SYS
        rt_t = []; rt_d2 = []; rt_applied = 0; rt_rejected = 0            # SYS
        pxb_rows = []; P_rows = []                                        # SYS
        n_trk = 0; n_guard = 0; last_course = None                        # SYS RW3-R11

        for i in range(n):
            dt = t[i] - t[i-1] if i > 0 else (t[1] - t[0] if n > 1 else 0.01)
            omega = gyr[i] - bg
            R = rotmat(q)
            a_nav = R @ (acc[i] - ba) + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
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
                clone[2] = F @ clone[2]
            if self._pxb is not None:                                    # SYS (ii)
                self._pxb = F @ self._pxb
            while fi < len(fixes) and fixes[fi].t <= t[i] + 1e-9:
                fix = fixes[fi]; fi += 1
                p_before = p.copy()
                p, v, q, bg, ba, P, d2, innm, rej, innv, Sm = self._update(fix, p, v, q, bg, ba, P, clone)
                fix_t.append(fix.t); nis_list.append(d2)
                innov_list.append(innm); rejected.append(rej)
                innov_vec_list.append(innv); S_list.append(Sm); dpos_list.append(p - p_before)
            if prior_hook is not None:
                view = FilterView(t=float(t[i]), pos=p.copy(), vel=v.copy(),
                                  quat=q.copy(), bias_g=bg.copy(), bias_a=ba.copy(),
                                  P=P.copy())
                for pr in (prior_hook(view) or ()):
                    if isinstance(pr, RoutePacket):                      # SYS route
                        if self._pxb is None:                            # (i)
                            self._pxb = np.zeros(15)
                            self._pxb_c = None if clone is None else np.zeros(15)
                        nrm = np.asarray(pr.normal, float)
                        h = np.zeros(15)
                        h[0], h[1] = nrm[0], nrm[1]
                        innov = float(nrm @ np.asarray(pr.p_foot, float)[:2] - nrm @ p[:2])
                        if clone is not None:
                            joint = np.block([[P, clone[2]], [clone[2].T, clone[1]]])
                            ha = np.r_[h, np.zeros(15)]
                            pxa = np.r_[self._pxb, self._pxb_c]
                        else:
                            joint, ha, pxa = P, h, self._pxb
                        S_r = (float(ha @ joint @ ha) + 2.0 * float(ha @ pxa)
                               + pr.sigma_b ** 2 + pr.sigma_w ** 2)
                        d2r = innov ** 2 / S_r
                        rt_t.append(float(t[i])); rt_d2.append(d2r)
                        if pr.gate_chi2 is not None and d2r > pr.gate_chi2:
                            rt_rejected += 1
                            continue
                        dxa, Jn, pxa_n, _, _ = consider_scalar_update(
                            joint, pxa, ha, innov, pr.sigma_w, pr.sigma_b)
                        if clone is not None:
                            dx, dc = dxa[:15], dxa[15:]
                            P = Jn[:15, :15]; clone[2] = Jn[:15, 15:]; clone[1] = Jn[15:, 15:]
                            P = _inject_clone_and_reset(P, clone, dx, dc)
                            self._pxb = _attitude_reset(dx) @ pxa_n[:15]
                            self._pxb_c = _attitude_reset(dc) @ pxa_n[15:]
                        else:
                            dx = dxa; P = Jn; self._pxb = pxa_n
                        p = p + dx[_IP]; v = v + dx[_IV]
                        dth = dx[_ITH]
                        q = qnorm(qmul(q, np.array([1.0, 0.5*dth[0], 0.5*dth[1], 0.5*dth[2]])))
                        bg = bg + dx[_IBG]; ba = ba + dx[_IBA]
                        rt_applied += 1
                        continue
                    H = np.zeros((3, 15))
                    if pr.kind == "position":
                        H[:, _IP] = np.eye(3); h_pred = p
                    elif pr.kind == "velocity":
                        H[:, _IV] = np.eye(3); h_pred = v
                    else:
                        raise ValueError(f"unknown StatePrior kind {pr.kind!r}")
                    Rp = np.asarray(pr.R, float)
                    innov_p = np.asarray(pr.z, float) - h_pred
                    fusion = getattr(pr, "fusion", "kf")                  # SYS CI
                    if fusion == "ci":
                        w = ci_omega(P[_IP, _IP], Rp)
                        P_use, Rw, Sp = ci_inputs(P, H, Rp, w)
                        if clone is not None:                            # (1c)
                            clone[1] = clone[1] / w; clone[2] = clone[2] / w
                        if self._pxb is not None:
                            raise NotImplementedError(
                                "CI packet with an active consider bias: no arm combines "
                                "them, and the signed design does not define it")
                    else:
                        w = float("nan"); P_use = P
                        Sp = H @ P @ H.T + Rp
                    d2p = float(innov_p @ np.linalg.solve(Sp, innov_p))   # (1a) S_CI
                    pr_t.append(float(t[i])); pr_innov.append(innov_p.copy())
                    pr_d2.append(d2p); pr_kind.append(pr.kind)
                    pr_label.append(pr.label); pr_omega.append(w); pr_fusion.append(fusion)
                    if pr.gate_chi2 is not None and d2p > pr.gate_chi2:
                        pr_rejected += 1
                        if fusion == "ci" and clone is not None:          # undo (1c)
                            clone[1] = clone[1] * w; clone[2] = clone[2] * w
                        continue
                    if not getattr(pr, "apply", True):
                        pr_gated_only += 1
                        if fusion == "ci" and clone is not None:
                            clone[1] = clone[1] * w; clone[2] = clone[2] * w
                        continue
                    pr_pre.append(p.copy())
                    p, v, q, bg, ba, P = self._apply(H, Sp, innov_p, p, v, q,
                                                     bg, ba, P_use, clone)
                    pr_post.append(p.copy())
                    pr_applied += 1
            if clone is not None and t[i] >= clone[3].t_end:
                p_i, P_clone, P_cross, inc, C_b_n_i = clone
                dx, P_new, innov, S, d2 = cloned_increment_update(
                    p, p_i, P, P_cross, P_clone, inc.C_w_n, inc.z_m, inc.R_m, C_b_n_i)
                inc_innov.append(innov); inc_d2.append(d2); inc_t.append(float(t[i]))
                if inc.gate_chi2 is None or d2 <= inc.gate_chi2:
                    if self._pxb is not None:                            # SYS (iv)
                        H_j, H_i = fixed_frame_increment_H(inc.C_w_n)
                        K = (P @ H_j.T + P_cross @ H_i.T) @ np.linalg.inv(S)
                        self._pxb = _attitude_reset(dx) @ (
                            self._pxb - K @ (H_j @ self._pxb + H_i @ self._pxb_c))
                    p = p + dx[_IP]; v = v + dx[_IV]
                    q = qnorm(qmul(q, np.concatenate([[1.0], 0.5 * dx[_ITH]])))
                    bg = bg + dx[_IBG]; ba = ba + dx[_IBA]
                    P = _reset_current_covariance(P_new, dx)
                    inc_applied += 1
                else:
                    inc_rejected += 1
                clone = None
                self._pxb_c = None                                       # SYS (v) drop
            if clone is None and incs:
                while ii < len(incs) and incs[ii].t_end <= t[i]:
                    ii += 1
                if ii < len(incs) and incs[ii].t_start <= t[i]:
                    inc_open = incs[ii]
                    if getattr(inc_open, "frame", None) == "tracker":        # SYS RW3-R11
                        # the tracker's OWN course at window start; below the still
                        # speed the course is undefined and the last valid one is held
                        vh = float(np.hypot(v[0], v[1]))
                        n_trk += 1
                        if vh >= TRACKER_COURSE_MIN_SPEED_MS:
                            course = float(np.arctan2(v[1], v[0]))
                        else:
                            n_guard += 1
                            course = (last_course if last_course is not None
                                      else float(np.arctan2(v[1], v[0])))
                        c_, s_ = np.cos(course), np.sin(course)
                        inc_open = T.WindowIncrement(
                            inc_open.t_start, inc_open.t_end, inc_open.z_m, inc_open.R_m,
                            np.array([[c_, -s_, 0.0], [s_, c_, 0.0], [0.0, 0.0, 1.0]]),
                            gate_chi2=inc_open.gate_chi2)
                    clone = [p.copy(), P.copy(), P.copy(), inc_open, rotmat(q)]
                    ii += 1
                    if self._pxb is not None:                            # SYS (v) copy
                        self._pxb_c = self._pxb.copy()
            if self._pxb is not None:                                    # (t4) audit
                pxb_rows.append(15 + (15 if self._pxb_c is not None else 0))
                P_rows.append(15 + (15 if clone is not None else 0))
            if np.hypot(v[0], v[1]) >= TRACKER_COURSE_MIN_SPEED_MS:      # SYS RW3-R11
                last_course = float(np.arctan2(v[1], v[0]))
            pos[i] = p; vel[i] = v; quat[i] = q; bgs[i] = bg; bas[i] = ba
            Pdiag[i] = np.diag(P)
            if Ppv is not None:
                Ppv[i] = P[:6, :6].copy()

        base = TrackResult(
            t=t, pos=pos, vel=vel, quat=quat, bias_g=bgs, bias_a=bas, P_diag=Pdiag,
            fix_t=np.array(fix_t), nis=np.array(nis_list), fix_innov_m=np.array(innov_list),
            fix_rejected=np.array(rejected, dtype=bool),
            fix_innov=np.array(innov_vec_list).reshape(-1, 3),
            fix_S=np.array(S_list).reshape(-1, 3, 3),
            fix_dpos_m=np.array(dpos_list).reshape(-1, 3),
            inc_t=np.array(inc_t),
            inc_innov=(np.array(inc_innov).reshape(-1, 3) if inc_innov else np.zeros((0, 3))),
            inc_d2=np.array(inc_d2), inc_applied=inc_applied,
            inc_rejected=inc_rejected, P_pv=Ppv)
        pr = PriorTrackResult.from_parent(
            base, prior_t=np.array(pr_t),
            prior_innov=(np.array(pr_innov).reshape(-1, 3) if pr_innov else np.zeros((0, 3))),
            prior_d2=np.array(pr_d2), prior_kind=np.array(pr_kind, dtype=object),
            prior_label=np.array(pr_label, dtype=object), prior_applied=pr_applied,
            prior_rejected=pr_rejected, prior_gated_only=pr_gated_only)
        from dataclasses import fields as _f
        return SystemTrackResult(
            **{f.name: getattr(pr, f.name) for f in _f(PriorTrackResult)},
            prior_omega=np.array(pr_omega, float),
            prior_fusion=np.array(pr_fusion, dtype=object),
            prior_pre_pos=np.array(pr_pre).reshape(-1, 3),
            prior_post_pos=np.array(pr_post).reshape(-1, 3),
            route_t=np.array(rt_t), route_d2=np.array(rt_d2),
            route_applied=rt_applied, route_rejected=rt_rejected,
            pxb_rows=np.array(pxb_rows, int), P_rows=np.array(P_rows, int),
            n_tracker_framed=n_trk, n_tracker_course_guarded=n_guard)


def run_system_tracker(rec, cfg, *, fixes=None, prior_hook=None, increments=None,
                       retain_pv: bool = True):
    """`corpora.run_tracker` on `SystemEKF` (same initialisation, same call)."""
    use = sorted(rec.fixes if fixes is None else fixes, key=lambda f: f.t)
    ekf = SystemEKF(**cfg)
    return ekf.run(rec.t_s, rec.gyro_rads, rec.accel_ms2, use, q0=rec.q0,
                   p0=use[0].pos_ned, v0=use[0].vel_ned, increments=increments,
                   retain_pv_covariance=retain_pv, prior_hook=prior_hook)


__all__ = ["OMEGA_BOUNDS", "RoutePacket", "SystemEKF", "SystemTrackResult", "ci_inputs",
           "ci_omega", "ci_update", "consider_scalar_update", "run_system_tracker",
           "scalar_cross_track_update"]
