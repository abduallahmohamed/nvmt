"""Tests for the Ch6 loosely-coupled outdoor tracker (`sim.tracker`): the 15-state
error-state INS/GNSS EKF, IMU preintegration, the WGS84 frame conversions, the
Mahalanobis outlier gate, and filter consistency (NEES/NIS) -- all on the synthetic
scenario with exact injected truth, fixed seeds, fully offline and deterministic.
"""
import numpy as np
import pytest

from sim import tracker as T
from sim import metrics


def _run_default(seed=7, duration_s=90.0, retain_pv_covariance=False, **ekf_kw):
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=duration_s, seed=seed)
    q0 = T.init_attitude_ned(acc[0])
    res = T.LooselyCoupledEKF(**ekf_kw).run(
        t, gyr, acc, fixes, q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned,
        retain_pv_covariance=retain_pv_covariance)
    return t, res, truth


def test_position_accuracy_and_bias_recovery():
    t, res, truth = _run_default()
    warm = t > 15
    perr = np.linalg.norm(res.pos - truth["pos"], axis=1)[warm]
    assert np.percentile(perr, 50) < 2.5           # sub-GPS-noise (gps std 3 m)
    assert np.percentile(perr, 90) < 4.0
    # inertial biases converge near truth (observable under the excited scenario)
    assert np.linalg.norm(res.bias_g[-1] - truth["bias_g"]) < 0.01     # rad/s
    assert abs(res.bias_a[-1][2] - truth["bias_a"][2]) < 0.03          # vertical accel bias


def test_filter_is_deterministic():
    _, res1, _ = _run_default(seed=3)
    _, res2, _ = _run_default(seed=3)
    assert np.array_equal(res1.pos, res2.pos)
    assert np.array_equal(res1.P_diag, res2.P_diag)


def test_joint_nees_and_nis_match_direct_full_covariance_solves():
    """Check actual filter errors against full P, without forcing an in-band result."""
    t, res, truth = _run_default(seed=11, retain_pv_covariance=True)
    warm = t > 15
    err = np.concatenate([res.pos-truth["pos"], res.vel-truth["vel"]], axis=1)[warm]
    cov = res.P_pv[warm]
    direct = np.array([e @ np.linalg.solve(P, e) for e,P in zip(err,cov)])
    np.testing.assert_allclose(metrics.nees(err,cov),direct,rtol=1e-13)
    diagonal_only = np.sum(err**2/np.diagonal(cov,axis1=1,axis2=2),axis=1)
    assert np.max(np.abs(direct-diagonal_only)) > .1
    assert np.all(np.isfinite(direct)) and np.all(direct >= 0)
    direct_nis = np.array([e @ np.linalg.solve(S,e) for e,S in zip(res.fix_innov,res.fix_S)])
    np.testing.assert_allclose(res.nis,direct_nis,rtol=1e-13)


def test_optional_full_pv_covariance_preserves_every_default_output(monkeypatch):
    from dataclasses import fields
    t,gyr,acc,fixes,truth = T.simulate_tracker_scenario(duration_s=2.,seed=91)
    kwargs = dict(q0=T.init_attitude_ned(acc[0]),p0=fixes[0].pos_ned,v0=fixes[0].vel_ned)
    empty = np.empty
    shapes = []
    def record_empty(shape,*args,**kw):
        shapes.append(shape)
        return empty(shape,*args,**kw)
    monkeypatch.setattr(np,'empty',record_empty)
    default = T.LooselyCoupledEKF().run(t,gyr,acc,fixes,**kwargs)
    assert default.P_pv is None
    assert (len(t),6,6) not in shapes
    shapes.clear()
    retained = T.LooselyCoupledEKF().run(t,gyr,acc,fixes,**kwargs,retain_pv_covariance=True)
    assert (len(t),6,6) in shapes
    assert retained.P_pv.shape == (len(t),6,6)
    for f in fields(T.TrackResult):
        if f.name != 'P_pv':
            np.testing.assert_array_equal(getattr(default,f.name),getattr(retained,f.name),err_msg=f.name)
    np.testing.assert_array_equal(np.diagonal(retained.P_pv,axis1=1,axis2=2),retained.P_diag[:,:6])
    off = retained.P_pv.copy()
    off[:,np.arange(6),np.arange(6)] = 0
    assert np.max(np.abs(off)) > 1e-5
    assert np.linalg.eigvalsh(retained.P_pv).min() > 0


def test_retained_pv_matches_live_post_measurement_covariance():
    class Capture(T.LooselyCoupledEKF):
        def _update(self,*args,**kwargs):
            out = super()._update(*args,**kwargs)
            self.last_live_P = out[5].copy()
            return out
    t,gyr,acc,fixes,_ = T.simulate_tracker_scenario(duration_s=1.01,seed=23)
    f = Capture()
    r=f.run(t,gyr,acc,fixes,q0=T.init_attitude_ned(acc[0]),
            p0=fixes[0].pos_ned,v0=fixes[0].vel_ned,retain_pv_covariance=True)
    # Last simulated epoch is also a GNSS update epoch: captured P is the exact
    # live posterior, and the logged block must be its copy, not a diagonal rebuild.
    assert t[-1] == fixes[-1].t
    np.testing.assert_array_equal(r.P_pv[-1],f.last_live_P[:6,:6])
    saved = r.P_pv[-1].copy()
    f.last_live_P[:] = 0.
    np.testing.assert_array_equal(r.P_pv[-1],saved)


def test_preintegration_matches_double_integration():
    """The Delta-v / Delta-p factor reproduces sample-by-sample double integration
    exactly (fig:ot-preintegration), to machine precision."""
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=30, seed=3)
    dt = 1.0 / 100.0
    i0, i1 = 500, 900
    q0 = truth["quat"][i0]; R0 = T.rotmat(q0)
    v = np.zeros(3); p = np.zeros(3); q = q0.copy()
    for k in range(i0, i1):
        a_nav = T.rotmat(q) @ acc[k] + T.G_NED
        p = p + v * dt + 0.5 * a_nav * dt * dt
        v = v + a_nav * dt
        q = T.qnorm(T.qmul(q, T.dq_from_omega(gyr[k], dt)))
    pre = T.preintegrate(gyr[i0:i1], acc[i0:i1], dt, np.zeros(3), np.zeros(3))
    dtt = pre.dt_total
    dp_pre = R0 @ pre.dp + 0.5 * T.G_NED * dtt * dtt
    dv_pre = R0 @ pre.dv + T.G_NED * dtt
    assert np.linalg.norm(p - dp_pre) < 1e-9
    assert np.linalg.norm(v - dv_pre) < 1e-9


def test_preintegration_bias_jacobian():
    """A first-order bias correction on the stored increment matches a full
    re-integration with the new bias (eq:ot-preint-bias)."""
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=20, seed=4)
    dt = 1.0 / 100.0
    pre = T.preintegrate(gyr[200:600], acc[200:600], dt, np.zeros(3), np.zeros(3))
    db = np.array([0.0, 0.0, 0.02])
    pre2 = T.preintegrate(gyr[200:600], acc[200:600], dt, np.zeros(3), db)
    dp_lin = pre.dp + pre.ddp_dba @ db
    assert np.linalg.norm(pre2.dp - dp_lin) < 1e-6


def test_frame_roundtrip_precision_float64_vs_float32():
    """Geodetic<->NED round trip: double precision is sub-millimetre at every
    distance; single precision sits on a flat metre-level floor (fig:ot-frames)."""
    lat0, lon0, h0 = 37.42, -122.08, 30.0
    f64, f32 = [], []
    for dist in [10.0, 100.0, 1000.0, 10000.0]:
        ned = np.array([dist, 0.0, 0.0])
        lat, lon, h = T.ned_to_geodetic(ned, lat0, lon0, h0)
        ned64 = T.geodetic_to_ned(lat, lon, h, lat0, lon0, h0)
        ned32 = T.geodetic_to_ned(np.float64(np.float32(lat)), np.float64(np.float32(lon)),
                                  np.float64(np.float32(h)), lat0, lon0, h0)
        f64.append(np.linalg.norm(ned64 - ned)); f32.append(np.linalg.norm(ned32 - ned))
    assert max(f64) < 1e-3                          # double precision: sub-mm everywhere
    assert min(f32) > 0.05                          # single precision: metre-level floor
    assert max(f32) < 5.0                           # ... and it is a floor, not unbounded


def test_mahalanobis_gate_rejects_outlier():
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=60, seed=5)
    fixes[30].pos_ned = fixes[30].pos_ned + np.array([50.0, 0.0, 0.0])   # 50 m jump
    res = T.LooselyCoupledEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    assert res.fix_rejected.sum() >= 1              # the injected outlier is caught
    # without the gate, the same outlier is fused (not rejected)
    res_nogate = T.LooselyCoupledEKF(gate_chi2=None).run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    assert res_nogate.fix_rejected.sum() == 0


def test_per_fix_logging_hook():
    """The per-fix innovation + S log (sec:ot-measurement-practice, fig:ot-gating) is
    self-consistent: the 3-dof d^2 recomputed from the logged innovation and S equals the
    tracker's own NIS, and the arrays are shaped one row per processed fix."""
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=60, seed=8)
    res = T.LooselyCoupledEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    m = len(res.fix_t)
    assert res.fix_innov.shape == (m, 3) and res.fix_S.shape == (m, 3, 3)
    assert res.fix_dpos_m.shape == (m, 3)
    d2_from_log = np.array([r @ np.linalg.solve(S, r) for r, S in zip(res.fix_innov, res.fix_S)])
    assert np.allclose(d2_from_log, res.nis, rtol=1e-10, atol=1e-10)
    # the horizontal (2-dof) marginal d^2 never exceeds the full (3-dof) d^2 on a fix
    d2_h = np.array([r[:2] @ np.linalg.solve(S[:2, :2], r[:2]) for r, S in zip(res.fix_innov, res.fix_S)])
    assert np.all(d2_h <= res.nis + 1e-9)


def test_huge_R_fix_passes_gate_with_near_zero_effect():
    """A self-flagged fix reported with an enormous accuracy (huge R) has a tiny d^2 and a
    near-zero Kalman gain, so it PASSES any chi-square gate yet barely moves the track --
    the 453 m outlier teaching point of sec:ot-measurement-practice (huge R -> tiny d^2)."""
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(duration_s=60, seed=9)
    k = 30
    fx = fixes[k]
    # a 300 m off fix, but the receiver reports a 450 m accuracy (it flagged itself)
    fixes[k] = T.GpsFix(t=fx.t, pos_ned=fx.pos_ned + np.array([300.0, 0.0, 0.0]),
                        pos_std=np.array([450.0, 450.0, 450.0]),
                        vel_ned=fx.vel_ned, vel_std=fx.vel_std)
    res = T.LooselyCoupledEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    j = int(np.argmin(np.abs(res.fix_t - fx.t)))
    assert res.nis[j] < 1.0                              # huge R shrinks d^2 under any gate
    assert not res.fix_rejected[j]                       # so it passes the gate
    assert np.linalg.norm(res.fix_dpos_m[j][:2]) < 3.0   # and near-zero gain keeps it harmless


def test_gps_outage_coasts_and_recovers():
    """Over a satellite gap the tracker coasts (error grows) then a fix arrests it."""
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(
        duration_s=90, seed=6, gps_gap=(40.0, 55.0))
    res = T.LooselyCoupledEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    perr = np.linalg.norm(res.pos - truth["pos"], axis=1)
    gap = (t > 40) & (t < 55); after = (t > 60) & (t < 80)
    assert perr[gap].max() > perr[t < 40][10:].mean()   # error grows during the outage
    assert np.percentile(perr[after], 50) < 3.0         # and recovers after fixes resume


# --------------------------------------------------------------------------
# The heading knob's rotation axis (Ch10 cold-start sweep depends on it).
#
# `init_attitude_ned(acc, heading_rad=psi)` used to RIGHT-multiply by a
# z-quaternion, which rotates about the BODY z axis.  q maps BODY->NAV, so that
# coincides with nav Down only for a LEVEL device.  On a tilted first sample the
# old code was 26.6 deg out at roll/pitch = 30/60 AND destroyed the levelling it
# had just computed.  Both halves are gated here, because the yaw half alone is
# blind: at roll=0/pitch=45 the old code still moved yaw by exactly 90 deg while
# swapping roll and pitch.
# --------------------------------------------------------------------------
def _acc_at_rest(roll_deg, pitch_deg):
    """Specific force a device at rest reads at the given roll/pitch (FRD body;
    a level device reads (0, 0, -g), Ch1 eq:accel-atrest)."""
    r, p = np.radians(roll_deg), np.radians(pitch_deg)
    Cx = np.array([[1, 0, 0], [0, np.cos(r), -np.sin(r)], [0, np.sin(r), np.cos(r)]])
    Cy = np.array([[np.cos(p), 0, np.sin(p)], [0, 1, 0], [-np.sin(p), 0, np.cos(p)]])
    return (Cy @ Cx).T @ np.array([0.0, 0.0, -T.G])


def _yaw_pitch_roll_deg(q):
    C = T.rotmat(q)                                   # body -> nav
    return np.degrees([np.arctan2(C[1, 0], C[0, 0]),
                       -np.arcsin(np.clip(C[2, 0], -1.0, 1.0)),
                       np.arctan2(C[2, 1], C[2, 2])])


TILTS = [(0.0, 0.0), (0.0, 10.0), (10.0, 0.0), (20.0, 20.0),
         (0.0, 45.0), (45.0, 0.0), (30.0, 60.0)]


@pytest.mark.parametrize("roll,pitch", TILTS)
@pytest.mark.parametrize("psi_deg", [30.0, 90.0, 120.0, 180.0, -75.0])
def test_heading_knob_rotates_about_nav_down(roll, pitch, psi_deg):
    """Yaw moves by exactly the requested heading, at any tilt."""
    acc = _acc_at_rest(roll, pitch)
    y0 = _yaw_pitch_roll_deg(T.init_attitude_ned(acc))[0]
    y1 = _yaw_pitch_roll_deg(T.init_attitude_ned(acc, heading_rad=np.radians(psi_deg)))[0]
    assert abs((y1 - y0 - psi_deg + 180.0) % 360.0 - 180.0) < 1e-9


@pytest.mark.parametrize("roll,pitch", TILTS)
@pytest.mark.parametrize("psi_deg", [30.0, 90.0, 120.0, 180.0, -75.0])
def test_heading_knob_preserves_the_levelling(roll, pitch, psi_deg):
    """A rotation about Down cannot change tilt, so the initialised attitude must
    still reproduce the measured gravity direction: C^b_n g^n == -f."""
    acc = _acc_at_rest(roll, pitch)
    q = T.init_attitude_ned(acc, heading_rad=np.radians(psi_deg))
    assert np.linalg.norm(T.rotmat(q).T @ T.G_NED - (-acc)) < 1e-9
    ypr0 = _yaw_pitch_roll_deg(T.init_attitude_ned(acc))
    ypr1 = _yaw_pitch_roll_deg(q)
    assert abs(ypr1[1] - ypr0[1]) < 1e-9              # pitch untouched
    assert abs(ypr1[2] - ypr0[2]) < 1e-9              # roll untouched
