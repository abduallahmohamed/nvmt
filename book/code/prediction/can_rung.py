"""Car `system` = EKF + CAN wheel speed, Ch8 ladder rung 3 (RW3-J3; protocol §2).

CAN comes through the one comma2k19 loader (`sim.loaders.comma2k19.load_comma2k19_can`,
raw-faithful m/s, the clock zeroed at the segment's accelerometer start, i.e. the SAME
clock as the car record's inertial stream and its latency-corrected fixes).

Calibration constants, measured on car TRAIN + VALIDATION segments only (guarded):
* `lag_s`: the CAN stamp lag, t_true = t_can - lag, minimising the RMS of
  pose_speed - scale * can_speed over a grid (the timestamp audit, applied before any
  number prints). The along-track window residual is then regressed on speed and on
  acceleration (the standing lesson): a nonzero acceleration slope means a stamp lag
  is left.
* `scale`: least-squares pose_speed / can_speed (wheel odometry reads ~1 % low).
* `sigma_along_m`, `sigma_cross_m`: RMS of the 1 s window displacement residual in the
  window's initial course frame (along: CAN-integrated minus pose; cross: pose lateral).

Heading of each increment window (the increment frame C_w_n): the filter's own course
at gap onset (pre-onset state) propagated by the bias-corrected z gyro, whose sign
against the pose course is measured on train (`gyro_yaw_sign`). No reference after t0.
"""
from __future__ import annotations

import numpy as np

from sim import tracker as T

WINDOW_S = 1.0
LAG_GRID_S = np.round(np.arange(-0.5, 0.5001, 0.005), 4)
VERTICAL_SIGMA_M = 0.5
GATE_CHI2 = 100.0


def can_for_token(token: str) -> dict:
    """CAN for one car token through the existing loader, or raises."""
    from . import increments as INC
    return INC.load_car_can(token)


def _pose_speed(rec):
    tt = np.asarray(rec.truth_t_s, float)
    xy = np.asarray(rec.truth_pos_m, float)[:, :2]
    v = np.gradient(xy, tt, axis=0)
    return tt, xy, np.hypot(v[:, 0], v[:, 1]), np.arctan2(v[:, 1], v[:, 0])


def calibrate(tokens) -> dict:
    """Scale, lag, window sigmas, gyro sign and the audit regression on `tokens`
    (train + val; a scored id raises)."""
    from . import calibration as CAL
    from . import corpora as CO
    CAL.assert_calibration_records("car", tokens)
    z = CO.load_car_cache()
    data = []
    for tok in tokens:
        rec = CO.load_car_record(z, tok)
        can = can_for_token(tok)
        data.append((tok, rec, np.asarray(can["t_s"], float), np.asarray(can["speed_ms"], float)))
    cost = []
    for lag in LAG_GRID_S:
        num = den = 0.0; res = []
        for _, rec, ct, cv in data:
            tt, _, sp, _ = _pose_speed(rec)
            c = np.interp(tt, ct - lag, cv, left=np.nan, right=np.nan)
            ok = np.isfinite(c) & (sp > 2.0)
            num += float(sp[ok] @ c[ok]); den += float(c[ok] @ c[ok])
            res.append((sp[ok], c[ok]))
        s = num / den
        cost.append(np.sqrt(np.mean(np.concatenate([(a - s * b) ** 2 for a, b in res]))))
    k = int(np.argmin(cost)); lag = float(LAG_GRID_S[k])
    num = den = 0.0
    for _, rec, ct, cv in data:
        tt, _, sp, _ = _pose_speed(rec)
        c = np.interp(tt, ct - lag, cv, left=np.nan, right=np.nan)
        ok = np.isfinite(c) & (sp > 2.0)
        num += float(sp[ok] @ c[ok]); den += float(c[ok] @ c[ok])
    scale = num / den
    # window residuals + the audit regression + gyro sign
    al, cr, spd, acc, dpsi_g, dpsi_p = [], [], [], [], [], []
    for _, rec, ct, cv in data:
        tt, xy, sp, crs = _pose_speed(rec)
        gt = np.asarray(rec.t_s, float); gz = np.asarray(rec.gyro_rads, float)[:, 2]
        w0 = tt[0] + 1.0
        while w0 + WINDOW_S <= tt[-1] - 1.0:
            sel = (ct - lag >= w0) & (ct - lag <= w0 + WINDOW_S)
            i0, i1 = np.searchsorted(tt, w0), np.searchsorted(tt, w0 + WINDOW_S)
            if sel.sum() >= 2 and i1 < len(tt) and sp[i0] > 2.0:
                d_can = scale * float(np.trapezoid(cv[sel], ct[sel] - lag))
                dp = xy[i1] - xy[i0]
                u = np.array([np.cos(crs[i0]), np.sin(crs[i0])])
                al.append(d_can - float(dp @ u)); cr.append(float(dp @ np.array([-u[1], u[0]])))
                spd.append(sp[i0]); acc.append((sp[i1] - sp[i0]) / WINDOW_S)
                g = (gt >= w0) & (gt <= w0 + WINDOW_S)
                dpsi_g.append(float(np.trapezoid(gz[g], gt[g])) if g.sum() > 1 else np.nan)
                dpsi_p.append(float(np.angle(np.exp(1j * (crs[i1] - crs[i0])))))
            w0 += WINDOW_S
    al = np.asarray(al); cr = np.asarray(cr); spd = np.asarray(spd); acc = np.asarray(acc)
    X = np.c_[np.ones_like(spd), spd, acc]
    beta, *_ = np.linalg.lstsq(X, al, rcond=None)
    dg, dp_ = np.asarray(dpsi_g), np.asarray(dpsi_p)
    ok = np.isfinite(dg) & (np.abs(dp_) > 0.005)
    sign = float(np.sign(np.sum(dg[ok] * dp_[ok]))) if ok.any() else 1.0
    corr = float(np.corrcoef(dg[ok], dp_[ok])[0, 1]) if ok.sum() > 2 else float("nan")
    return {"can_lag_s": lag, "can_scale": float(scale),
            "can_sigma_along_m": float(np.sqrt(np.mean(al ** 2))),
            "can_sigma_cross_m": float(np.sqrt(np.mean(cr ** 2))),
            "can_audit_slope_speed_m_per_mps": float(beta[1]),
            "can_audit_slope_accel_m_per_mps2": float(beta[2]),
            "can_audit_intercept_m": float(beta[0]),
            "gyro_yaw_sign": sign, "gyro_yaw_vs_pose_course_corr": corr,
            "n_windows": int(al.size), "tokens": list(tokens),
            "lag_grid_s": [float(LAG_GRID_S[0]), float(LAG_GRID_S[-1]), 0.005]}


def gyro_heading(rec, t0, psi0, bg_z, sign, t_query):
    """psi(t) = psi0 + sign * int_{t0}^{t} (gyro_z - bg_z) dt, from pre-onset state."""
    gt = np.asarray(rec.t_s, float)
    gz = sign * (np.asarray(rec.gyro_rads, float)[:, 2] - bg_z)
    i0 = int(np.searchsorted(gt, t0))
    cum = np.r_[0.0, np.cumsum(0.5 * (gz[i0 + 1:] + gz[i0:-1]) * np.diff(gt[i0:]))]
    return psi0 + np.interp(t_query, gt[i0:], cum)


def _C(psi):
    return np.array([[np.cos(psi), -np.sin(psi), 0.0], [np.sin(psi), np.cos(psi), 0.0],
                     [0.0, 0.0, 1.0]])


def can_increments(rec, can, t0, t1, cal, psi0, bg_z) -> list:
    ct = np.asarray(can["t_s"], float) - cal["can_lag_s"]
    cv = np.asarray(can["speed_ms"], float) * cal["can_scale"]
    starts = np.arange(t0, t1 - WINDOW_S + 1e-9, WINDOW_S)
    psis = gyro_heading(rec, t0, psi0, bg_z, cal["gyro_yaw_sign"], starts)
    out = []
    for w0, psi in zip(starts, psis):
        sel = (ct >= w0) & (ct <= w0 + WINDOW_S)
        if sel.sum() < 2:
            continue
        d = float(np.trapezoid(cv[sel], ct[sel]))
        out.append(T.WindowIncrement(float(w0), float(w0) + WINDOW_S, np.array([d, 0.0, 0.0]),
                                     np.diag([cal["can_sigma_along_m"] ** 2,
                                              cal["can_sigma_cross_m"] ** 2, VERTICAL_SIGMA_M ** 2]),
                                     _C(float(psi)), gate_chi2=GATE_CHI2))
    return out


def cv_increments(rec, t0, t1, v_onset, cal, psi0, bg_z) -> list:
    """`system_r4` "phone in car": onset speed held, same gyro-propagated frame,
    R = 0.3^2 I (07_case_study's CV increment sigma)."""
    starts = np.arange(t0, t1 - WINDOW_S + 1e-9, WINDOW_S)
    psis = gyro_heading(rec, t0, psi0, bg_z, cal["gyro_yaw_sign"], starts)
    return [T.WindowIncrement(float(w0), float(w0) + WINDOW_S,
                              np.array([float(v_onset) * WINDOW_S, 0.0, 0.0]),
                              np.eye(3) * 0.3 ** 2, _C(float(psi)), gate_chi2=GATE_CHI2)
            for w0, psi in zip(starts, psis)]


__all__ = ["calibrate", "can_for_token", "can_increments", "cv_increments", "gyro_heading"]


def gyro_yaw_sign(corpus: str, records) -> dict:
    """Sign (and correlation) of the bias-free z-gyro yaw increment against the
    reference course change over 1 s windows, on CALIBRATION records only."""
    from . import calibration as CAL
    CAL.assert_calibration_records("car" if corpus == "carshift" else corpus,
                                   [r.label for r in records])
    dg, dp = [], []
    for rec in records:
        tt = np.asarray(rec.truth_t_s, float); xy = np.asarray(rec.truth_pos_m, float)[:, :2]
        v = np.gradient(xy, tt, axis=0); sp = np.hypot(v[:, 0], v[:, 1])
        crs = np.arctan2(v[:, 1], v[:, 0])
        gt = np.asarray(rec.t_s, float); gz = np.asarray(rec.gyro_rads, float)[:, 2]
        for w0 in np.arange(tt[0] + 1.0, tt[-1] - 2.0, 1.0):
            i0, i1 = np.searchsorted(tt, w0), np.searchsorted(tt, w0 + 1.0)
            if i1 >= len(tt) or sp[i0] < 0.5:
                continue
            g = (gt >= w0) & (gt <= w0 + 1.0)
            if g.sum() > 1:
                dg.append(float(np.trapezoid(gz[g], gt[g])))
                dp.append(float(np.angle(np.exp(1j * (crs[i1] - crs[i0])))))
    dg, dp = np.asarray(dg), np.asarray(dp)
    ok = np.abs(dp) > 0.005
    return {"gyro_yaw_sign": float(np.sign(np.sum(dg[ok] * dp[ok]))),
            "gyro_yaw_vs_course_corr": float(np.corrcoef(dg[ok], dp[ok])[0, 1]),
            "n_windows": int(ok.sum()), "records": [r.label for r in records]}


def reframe(incs, psi_of_t):
    """Copies of `incs` with C_w_n from psi_of_t(window start)."""
    return [T.WindowIncrement(w.t_start, w.t_end, w.z_m, w.R_m,
                              _C(float(psi_of_t(w.t_start))), gate_chi2=w.gate_chi2)
            for w in incs]
