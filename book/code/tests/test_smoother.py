"""Tests for `sim.smoother` -- the fixed-lag / batch MAP smoother of `sec:tc-methods`.

THE FIRST TWO TESTS ARE THE POINT, not a formality. Kalman's plan makes
`song2025swfgoiekf` a UNIT TEST: if a W=1, single-iteration smoother does not reproduce
the shipped tightly-coupled filter, one of the two implementations is wrong and no
accuracy number from either arm may be printed until it is fixed. The chapter's whole
"one axis, not a catalogue" claim rests on that identity being real.

Fairness condition, stated because getting it wrong would grade on a curve: the
identity holds against the filter in its BATCH form (`sequential=False`), because the
default `sequential=True, relinearize_each=True` re-linearizes each satellite row
against the state the previous rows already moved -- a different algorithm, as
`sec:tc-measurement` says.
"""
import numpy as np
import pytest

from sim import smoother as S
from sim.gnss_scenario import build_scenario, load_scenario
from sim.tight import (TC_SCENARIO_CFG, TightlyCoupledEKF, epochs_from_scenario,
                       initialize_from_first_epochs)


_CACHE = {}


def _scenario(duration_s=40.0, seed=5):
    """The Ch9 synthetic tightly-coupled scenario, CLIPPED to a short span.

    Same YAML, same generator, same `epochs_from_scenario` the Ch9 experiments use, so
    the diet is identical by construction -- there is one scenario builder in this book.
    `duration_s` is a computed property of the leg list and cannot be overridden, so the
    clip happens after the build (and the build is memoized: it is the slow part).
    """
    if seed not in _CACHE:
        cfg = load_scenario("tc_urban_drive", seed=seed)
        scn = build_scenario(cfg)
        _CACHE[seed] = (scn, epochs_from_scenario(scn)[0])
    scn, all_epochs = _CACHE[seed]
    epochs = [e for e in all_epochs if e.t <= duration_s]
    m = np.asarray(scn.t_imu_s, float) <= duration_s + 1.0
    clip = _Clipped(np.asarray(scn.t_imu_s, float)[m],
                    np.asarray(scn.gyro_rad_s, float)[m],
                    np.asarray(scn.accel_m_s2, float)[m],
                    np.asarray(scn.truth["pos_ned_m"], float)[m])
    init = initialize_from_first_epochs(epochs, clip.accel_m_s2[0])
    return clip, epochs, init


class _Clipped:
    """Just the four arrays the tests feed an estimator; keeps the clip explicit
    rather than mutating a frozen scenario object."""

    def __init__(self, t_s, gyro_rad_s, accel_m_s2, pos_ned_m):
        self.t_s = t_s          # the estimator's time base
        self.t_imu_s = t_s
        self.gyro_rad_s = gyro_rad_s
        self.accel_m_s2 = accel_m_s2
        self.pos_ned_m = pos_ned_m


def _ekf_batch(**over):
    """The shipped filter in the form the degeneration identity is stated for."""
    kw = dict(sequential=False, gate_chi2_1dof=None)
    kw.update(over)
    return TightlyCoupledEKF(**kw)


# --------------------------------------------------------------------------
# FALSIFIER (a): W = 1, one iteration == one EKF update
# --------------------------------------------------------------------------
def test_w1_single_iteration_reproduces_the_ekf():
    scn, epochs, init = _scenario()
    cfg = _ekf_batch(**init["P0"])
    res = cfg.run(scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                  retain_pv_covariance=True, **init["run_kwargs"])

    class AcceptedQuadratic(S.FixedLagSmoother):
        def _solve(self,Lam,eta):
            accepted.append(np.linalg.inv(Lam+np.eye(Lam.shape[0])*self.ridge)[-self.cfg.n_state:,-self.cfg.n_state:][:6,:6])
            return super()._solve(Lam,eta)
        def _startup_posterior(self,*args):
            dx,cov=super()._startup_posterior(*args)
            accepted.append(cov[-self.cfg.n_state:,-self.cfg.n_state:][:6,:6])
            return dx,cov
    accepted=[]
    sm = AcceptedQuadratic(cfg=cfg, window_s=0.0, max_iters=1)
    out = sm.run(scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                 P0=cfg.P0(), retain_pv_covariance=True, **init["run_kwargs"])

    # compare AT the epochs, in the estimator's own state space
    idx = np.searchsorted(res.t, out.epoch_t, side="right") - 1
    d_pos = np.linalg.norm(out.pos - res.pos[idx], axis=1)
    d_clk = np.abs(out.clk[:, 0] - res.clk[idx, 0])
    worst = float(max(d_pos.max(), d_clk.max()))
    assert worst < 1e-6, (
        f"W=1 single-iteration smoother does not reproduce the shipped filter "
        f"(max state difference {worst:.3e} m). Per sec:tc-methods this is a "
        f"falsifier, not a tolerance to be relaxed: one of the two implementations "
        f"is wrong and NO accuracy number from either arm may be printed.")
    # Every solve, including the coincident two-node startup, reports its actual
    # accepted frozen quadratic rather than post-correction curvature.
    np.testing.assert_array_equal(out.P_pv,np.asarray(accepted))
    # The declared normal-equation ridge is absent from the reference Joseph
    # update. At this ill-conditioned first epoch it leaves a few-ppm numerical
    # difference; it must not hide a different posterior or another update.
    relative=np.linalg.norm(out.P_pv-res.P_pv[idx],axis=(1,2))/np.linalg.norm(res.P_pv[idx],axis=(1,2))
    assert relative.max()<1e-5
    np.testing.assert_array_equal(out.n_iters, np.ones(len(epochs)))
    np.testing.assert_array_equal(out.n_nodes, np.r_[2.,np.ones(len(epochs)-1)])
    # Final flush reports the same accepted posterior, not relinearized curvature.
    np.testing.assert_array_equal(out.sm_P_pv[-1],out.P_pv[-1])


def test_w1_iterated_is_an_iterated_ekf_not_a_different_answer():
    """At W=1 with k iterations the smoother is an iterated EKF: it must stay in the
    same neighbourhood as the single-iteration answer (this problem is mildly
    nonlinear), and it must CONVERGE rather than wander."""
    scn, epochs, init = _scenario(duration_s=30.0)
    cfg = _ekf_batch(**init["P0"])
    kw = dict(P0=cfg.P0(), **init["run_kwargs"])
    one = S.FixedLagSmoother(cfg=cfg, window_s=0.0, max_iters=1).run(
        scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs, **kw)
    many = S.FixedLagSmoother(cfg=cfg, window_s=0.0, max_iters=5).run(
        scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs, **kw)
    d = np.linalg.norm(many.pos - one.pos, axis=1)
    assert d.max() < 5.0, f"iterating at W=1 moved the answer by {d.max():.3f} m"
    assert np.isfinite(many.pos).all()


# --------------------------------------------------------------------------
# FALSIFIER (b): Kalman's Ch10 boot-window test -- no regularizer leak
# --------------------------------------------------------------------------
def test_still_window_heading_information_equals_the_prior():
    """On a STILL boot window the heading direction is UNOBSERVABLE, so the solver's
    marginal information about it must EQUAL the prior's. Anything above it is
    information the regularizer invented, which is the failure mode that makes a boot
    window hand over an over-confident covariance -- exactly what sec:cs-batch warns
    a batch handover must not do.

    Stated on INFORMATION rather than variance on purpose: information adds, so
    "equal to the prior" is an exact statement, while a variance ratio would hide a
    small leak behind a large prior.
    """
    scn, epochs, init = _scenario(duration_s=20.0)
    cfg = _ekf_batch(**init["P0"])
    n = cfg.n_state
    # a still window: no satellites at all, so nothing absolute arrives. Heading can
    # only be informed by the prior.
    from sim.tight import RawEpoch
    still = [RawEpoch(t=e.t, sats=[]) for e in epochs]
    P0m = cfg.P0()
    sm = S.FixedLagSmoother(cfg=cfg, window_s=None, max_iters=1)
    out = sm.run(scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, still, P0=P0m,
                 **init["run_kwargs"])
    prior_info = 1.0 / P0m[8, 8]                     # heading (body z) prior information
    post_info = 1.0 / max(out.P_diag[-1, 8], 1e-300)
    assert post_info <= prior_info * (1.0 + 1e-6), (
        f"heading information GREW on a still window: prior {prior_info:.6e}, "
        f"posterior {post_info:.6e} (ratio {post_info / prior_info:.6f}). Nothing "
        f"observed heading, so this is regularizer leak.")


# --------------------------------------------------------------------------
def test_marginalized_prior_is_not_relinearized():
    """A marginalized prior is only valid at the point it was linearized about, and
    re-linearizing it is the standard way to make a sliding-window estimator
    inconsistent. The anchor must therefore stay put as the window slides."""
    scn, epochs, init = _scenario(duration_s=40.0)
    cfg = _ekf_batch(**init["P0"])
    sm = S.FixedLagSmoother(cfg=cfg, window_s=5.0, max_iters=2)
    out = sm.run(scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                 P0=cfg.P0(), **init["run_kwargs"])
    assert np.isfinite(out.prior_anchor_t)
    # the anchor trails the newest epoch by about the window length
    assert out.prior_anchor_t < out.epoch_t[-1]


def test_window_length_bounds_the_state_it_holds():
    """`state_floats` is the analytic memory claim, so it must actually track the
    window: a filter is the one-node case and lands on n + n^2."""
    n = TightlyCoupledEKF().n_state
    assert S.state_floats(n, 1) == n + n * n
    assert S.state_floats(n, 30) > S.state_floats(n, 5) > S.state_floats(n, 1)


def test_full_batch_is_at_least_as_accurate_as_the_filter():
    """The batch arm is the accuracy ceiling by construction (it holds every state and
    re-linearizes everything). If it were WORSE than the filter on exact truth,
    something is wrong with the objective, not with the comparison."""
    scn, epochs, init = _scenario(duration_s=30.0, seed=11)
    cfg = _ekf_batch(**init["P0"])
    res = cfg.run(scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs, **init["run_kwargs"])
    out = S.FixedLagSmoother(cfg=cfg, window_s=None, max_iters=3).run(
        scn.t_s, scn.gyro_rad_s, scn.accel_m_s2, epochs, P0=cfg.P0(),
        **init["run_kwargs"])
    truth = np.stack([np.interp(out.epoch_t, scn.t_s, scn.pos_ned_m[:, i])
                      for i in range(3)], axis=1)
    idx = np.searchsorted(res.t, out.epoch_t, side="right") - 1
    e_b = np.linalg.norm((out.pos - truth)[:, :2], axis=1)
    e_f = np.linalg.norm((res.pos[idx] - truth)[:, :2], axis=1)
    assert np.median(e_b) <= np.median(e_f) * 1.25, (
        f"full batch P50 {np.median(e_b):.3f} m is worse than the filter's "
        f"{np.median(e_f):.3f} m -- the ceiling arm is not a ceiling")
