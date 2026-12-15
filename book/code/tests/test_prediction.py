"""Tests for `prediction` (`ch:motion-prediction`): the forecast contract, the
classical roll-out rungs against closed form, the horizon-indexed scorer, the
learned forecast head over the frozen Chapter 8 backbone, and the filter
extension point.

Everything here is offline and deterministic. The only artifact read from disk is
the committed Chapter 8 checkpoint, which is 190 kB and lives in the repository,
so a fresh clone runs this suite without fetching a dataset.
"""
import numpy as np
import pytest

from prediction import core as C
from prediction import integration as I
from prediction import scoring as S
from sim import motion as M
from prediction import tracker_ext as TX
from sim import tracker as T

torch = pytest.importorskip("torch", reason="the forecast head needs PyTorch")

LADDER = C.HORIZON_LADDER_S


# ---------------------------------------------------------------------------
# the roll-out against closed form
# ---------------------------------------------------------------------------

def test_cv_rollout_matches_the_closed_form_growth_law():
    """`sec:mp-contract`'s growth law: position variance q h^3 / 3 from a certain
    state, plus s^2 h^2 when the anchor's velocity has variance s^2."""
    q, s2 = 0.5, 0.09
    m = M.cv_model(dim=2, q_accel=q)
    x0 = np.array([0.0, 0.0, 1.2, -0.4])

    fc = C.roll_out_forecast(m, x0, None, horizons_s=LADDER, step_s=0.1)
    got = np.array([Ck[0, 0] for Ck in fc.disp_cov_m2])
    assert np.allclose(got, C.cv_growth_law(q, LADDER), rtol=0, atol=1e-12)

    P0 = np.diag([0.0, 0.0, s2, s2])
    fc2 = C.roll_out_forecast(m, x0, P0, horizons_s=LADDER, step_s=0.1)
    got2 = np.array([Ck[1, 1] for Ck in fc2.disp_cov_m2])
    assert np.allclose(got2, C.cv_growth_law(q, LADDER, vel_var=s2),
                       rtol=0, atol=1e-12)
    # and the mean is just velocity times time
    assert np.allclose(fc2.disp_mean_m,
                       np.outer(np.asarray(LADDER), x0[2:]), atol=1e-12)


def test_ca_rollout_matches_its_closed_form():
    """[p, v, a] with white jerk: displacement variance is
    h^2 s_v^2 + h^4/4 s_a^2 + q_jerk h^5 / 20, the last term being `ca_model`'s
    own Q block read as a growth law."""
    qj, sv, sa = 1.0, 0.04, 0.01
    m = M.ca_model(dim=2, q_jerk=qj)
    x0 = np.array([0.0, 0.0, 1.0, 0.0, 0.2, 0.0])
    P0 = np.diag([0.0, 0.0, sv, sv, sa, sa])
    fc = C.roll_out_forecast(m, x0, P0, horizons_s=LADDER, step_s=0.05)
    h = np.asarray(LADDER)
    want = h ** 2 * sv + h ** 4 / 4.0 * sa + qj * h ** 5 / 20.0
    got = np.array([Ck[0, 0] for Ck in fc.disp_cov_m2])
    assert np.allclose(got, want, rtol=1e-12, atol=1e-12)
    # mean: v h + a h^2 / 2
    assert np.allclose(fc.disp_mean_m[:, 0], 1.0 * h + 0.5 * 0.2 * h ** 2,
                       atol=1e-12)


def test_the_three_covariances_satisfy_their_own_identity():
    """pos = anchor + displacement, so
    Var(pos) = Var(anchor) + Var(disp) + 2 Cov(anchor, disp).

    If this ever fails, one of the three blocks has been computed against a
    different definition, which is exactly the confusion the module exists to
    prevent."""
    m = M.cv_model(dim=2, q_accel=0.4)
    P0 = np.array([[4.0, 0.5, 0.3, 0.0],
                   [0.5, 3.0, 0.0, 0.2],
                   [0.3, 0.0, 0.09, 0.01],
                   [0.0, 0.2, 0.01, 0.07]])
    fc = C.roll_out_forecast(m, np.array([1.0, 2.0, 0.8, 0.1]), P0,
                             horizons_s=LADDER, step_s=0.1)
    P_anchor = P0[:2, :2]
    for k in range(len(LADDER)):
        X = fc.disp_anchor_cross_m2[k]
        want = P_anchor + fc.disp_cov_m2[k] + X + X.T
        assert np.allclose(fc.pos_cov_m2[k], want, rtol=0, atol=1e-10)


def test_the_cross_covariance_is_not_zero_for_a_real_posterior():
    """The hazard block is only interesting if it is populated. A filter's
    position and velocity errors are correlated, so it is."""
    m = M.cv_model(dim=2, q_accel=0.4)
    P0 = np.diag([4.0, 4.0, 0.09, 0.09])
    P0[0, 2] = P0[2, 0] = 0.3
    fc = C.roll_out_forecast(m, np.zeros(4), P0, horizons_s=LADDER, step_s=0.1)
    # Cov(p0, d) = P_pv * h exactly for constant velocity
    got = np.array([X[0, 0] for X in fc.disp_anchor_cross_m2])
    assert np.allclose(got, 0.3 * np.asarray(LADDER), atol=1e-12)


def test_the_grid_step_does_not_change_a_linear_rollout():
    """A linear-Gaussian model's F and Q compose exactly, so a hundred small
    steps and one big one must agree to machine precision. This pins the
    accumulation of Phi and Qacc, which is the only non-obvious arithmetic in
    the roll-out."""
    m = M.singer_model(dim=2, sigma_accel=0.8, tau=4.0)
    x0 = np.array([0.0, 0.0, 1.1, 0.2, 0.05, -0.05])
    P0 = np.diag([1.0, 1.0, 0.05, 0.05, 0.02, 0.02])
    coarse = C.roll_out_forecast(m, x0, P0, horizons_s=LADDER, step_s=5.0)
    fine = C.roll_out_forecast(m, x0, P0, horizons_s=LADDER, step_s=0.01)
    assert np.allclose(coarse.disp_mean_m, fine.disp_mean_m, atol=1e-10)
    assert np.allclose(coarse.disp_cov_m2, fine.disp_cov_m2, rtol=1e-9, atol=1e-10)
    assert np.allclose(coarse.pos_cov_m2, fine.pos_cov_m2, rtol=1e-9, atol=1e-10)


def test_uncertainty_grows_with_horizon_for_every_rung():
    """Whatever the model, a data-free horizon cannot get more certain as it
    gets longer. A rung that fails this has a sign error or a Q that is not
    positive semidefinite."""
    anchor = _fair_anchor()
    for key in C.CLASSICAL_RUNGS:
        f = C.classical_forecaster(key, anchor=anchor, dim=2)
        fc = f(5.0)
        tr = np.trace(fc.disp_cov_m2, axis1=1, axis2=2)
        assert np.all(np.diff(tr) > 0), f"{key} does not grow with horizon"
        for Ck in fc.disp_cov_m2:
            assert np.all(np.linalg.eigvalsh(Ck) > 0), f"{key} covariance not PD"


def test_coordinated_turn_degenerates_to_constant_velocity_at_zero_turn_rate():
    """The turn rate is estimated from the anchor's own centripetal component and
    is zero for straight motion. The chapter says the degeneracy out loud rather
    than letting a coordinated-turn model report a CV answer under another
    name."""
    ct = C.CLASSICAL_RUNGS["ct"]
    x0 = ct.make_state(np.array([1.3, 0.0]), np.array([0.0, 0.0]), 2)
    assert x0[4] == 0.0
    fc = C.roll_out_forecast(M.CoordinatedTurnModel(), x0, None,
                             horizons_s=LADDER, step_s=0.1, dim=2)
    assert np.allclose(fc.disp_mean_m[:, 0], 1.3 * np.asarray(LADDER), atol=1e-9)
    assert np.allclose(fc.disp_mean_m[:, 1], 0.0, atol=1e-9)


def test_a_turning_anchor_produces_a_curved_coordinated_turn_forecast():
    """The other half of the same check: a real centripetal acceleration has to
    bend the forecast, or the turn-rate estimate is not being used."""
    ct = C.CLASSICAL_RUNGS["ct"]
    x0 = ct.make_state(np.array([2.0, 0.0]), np.array([0.0, 1.0]), 2)
    assert x0[4] == pytest.approx(0.5)           # (v x a)_z / |v|^2 = 2/4
    fc = C.roll_out_forecast(M.CoordinatedTurnModel(), x0, None,
                             horizons_s=LADDER, step_s=0.01, dim=2)
    assert fc.disp_mean_m[-1, 1] > 1.0           # it turned left, measurably
    # speed is preserved by construction, so the path length is v * h
    assert np.linalg.norm(fc.disp_mean_m[0]) < 2.0 * 0.5


# ---------------------------------------------------------------------------
# the Forecast contract
# ---------------------------------------------------------------------------

def _forecast(h=LADDER, dim=2):
    h = np.asarray(h, float)
    return C.Forecast(t_anchor_s=3.0, horizons_s=h,
                      disp_mean_m=np.arange(h.size * dim, dtype=float
                                            ).reshape(h.size, dim),
                      disp_cov_m2=np.tile(np.eye(dim), (h.size, 1, 1)),
                      dim=dim, source="test", state_source="test")


@pytest.mark.parametrize("bad", ["order", "sign", "mean_shape", "cov_shape",
                                 "asymmetric"])
def test_the_forecast_contract_refuses_a_malformed_forecast(bad):
    kw = dict(t_anchor_s=0.0, horizons_s=np.array([1.0, 2.0]),
              disp_mean_m=np.zeros((2, 2)),
              disp_cov_m2=np.tile(np.eye(2), (2, 1, 1)),
              dim=2, source="t", state_source="t")
    if bad == "order":
        kw["horizons_s"] = np.array([2.0, 1.0])
    elif bad == "sign":
        kw["horizons_s"] = np.array([0.0, 1.0])
    elif bad == "mean_shape":
        kw["disp_mean_m"] = np.zeros((3, 2))
    elif bad == "cov_shape":
        kw["disp_cov_m2"] = np.zeros((2, 3, 3))
    elif bad == "asymmetric":
        cov = np.tile(np.eye(2), (2, 1, 1)); cov[0, 0, 1] = 0.5
        kw["disp_cov_m2"] = cov
    with pytest.raises(ValueError):
        C.Forecast(**kw)


def test_at_refuses_a_horizon_the_ladder_does_not_have():
    fc = _forecast()
    assert fc.at(2.0) == 2
    with pytest.raises(KeyError):
        fc.at(2.5)


def test_rotation_rotates_the_covariance_and_not_just_the_mean():
    m = M.cv_model(dim=2, q_accel=0.4)
    P0 = np.diag([0.0, 0.0, 0.25, 0.01])         # anisotropic on purpose
    fc = C.roll_out_forecast(m, np.array([0.0, 0.0, 2.0, 0.0]), P0,
                             horizons_s=LADDER, step_s=0.1)
    rot = fc.rotated(np.pi / 2)
    assert np.allclose(np.linalg.norm(rot.disp_mean_m, axis=1),
                       np.linalg.norm(fc.disp_mean_m, axis=1))
    # the anisotropy must have followed the mean around, not stayed put
    assert np.allclose(rot.disp_cov_m2[:, 0, 0], fc.disp_cov_m2[:, 1, 1])
    assert np.allclose(rot.disp_cov_m2[:, 1, 1], fc.disp_cov_m2[:, 0, 0])
    # and a full turn is the identity
    back = fc.rotated(np.pi / 2).rotated(-np.pi / 2)
    assert np.allclose(back.disp_cov_m2, fc.disp_cov_m2, atol=1e-12)
    assert np.allclose(back.disp_mean_m, fc.disp_mean_m, atol=1e-12)


def test_inflate_scales_variance_not_sigma():
    fc = _forecast()
    assert np.allclose(fc.inflated(4.0).disp_cov_m2, 4.0 * fc.disp_cov_m2)
    assert np.allclose(fc.inflated(4.0).sigma_m(), 2.0 * fc.sigma_m())
    with pytest.raises(ValueError):
        fc.inflated(0.0)


# ---------------------------------------------------------------------------
# the scorer
# ---------------------------------------------------------------------------

def _straight_truth(speed=1.4, duration=60.0, fs=10.0):
    t = np.arange(0.0, duration, 1.0 / fs)
    return t, np.stack([speed * t, np.zeros_like(t)], axis=1)


def _fair_anchor(speed=1.4, duration=60.0, fs=10.0, pos_var=4.0, vel_var=0.09):
    t = np.arange(0.0, duration, 1.0 / fs)
    vel = np.tile(np.array([speed, 0.0]), (t.size, 1))
    return C.anchor_from_arrays(
        t, vel, pos_var=np.tile(pos_var, (t.size, 2)),
        vel_var=np.tile(vel_var, (t.size, 2)),
        label="synthetic constant-velocity anchor (TEST)")


def test_an_exact_forecaster_scores_zero_on_the_motion_it_assumes():
    """A constant-velocity roll-out on a constant-velocity truth is exactly
    right. If this is not zero, the anchor time, the interpolation or the
    horizon indexing is off by something."""
    t, pos = _straight_truth()
    f = C.classical_forecaster("cv", anchor=_fair_anchor(), dim=2)
    sc = S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0,
                          model_name="cv")
    assert np.max(sc.fde_m) < 1e-9
    assert sc.state_source.endswith("(TEST)")
    assert sc.span_s[1] <= t[-1] + 1e-9


def test_the_hold_rung_is_wrong_by_exactly_the_distance_travelled():
    t, pos = _straight_truth(speed=1.4)
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER), horizons_s=LADDER,
                          stride_s=1.0, model_name="hold")
    want = 1.4 * np.asarray(LADDER)
    assert np.allclose(np.median(sc.fde_m, axis=0), want, atol=1e-9)


def test_the_scorer_refuses_a_forecaster_answering_a_different_ladder():
    t, pos = _straight_truth()
    f = C.classical_forecaster("cv", anchor=_fair_anchor(),
                               horizons_s=(0.5, 1.0), dim=2)
    with pytest.raises(ValueError, match="different horizon ladder"):
        S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)


def test_the_scorer_refuses_a_diet_that_changes_mid_pass():
    """Two arms with two diets inside one pass is the leak this book has met
    three times. It raises rather than averaging them."""
    t, pos = _straight_truth()
    fair = C.classical_forecaster("cv", anchor=_fair_anchor(), dim=2)
    state = {"n": 0}

    def f(t0):
        state["n"] += 1
        fc = fair(t0)
        if state["n"] > 3:
            return C.Forecast(
                t_anchor_s=fc.t_anchor_s, horizons_s=fc.horizons_s,
                disp_mean_m=fc.disp_mean_m, disp_cov_m2=fc.disp_cov_m2,
                dim=2, source=fc.source, state_source="truth (ORACLE)")
        return fc

    with pytest.raises(ValueError, match="information diet changed"):
        S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)


def test_the_scorer_refuses_a_track_shorter_than_its_longest_horizon():
    t, pos = _straight_truth(duration=3.0)
    f = C.classical_forecaster("cv", anchor=_fair_anchor(duration=3.0), dim=2)
    with pytest.raises(ValueError, match="shorter than the longest horizon"):
        S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)


def test_published_scalars_are_the_scorers_own_arithmetic():
    """A consumer quoting `hold__fde_h2p0s__p90_m` must be quoting this pass, not
    re-deriving a percentile from a decimated series."""
    t, pos = _straight_truth()
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER), horizons_s=LADDER,
                          stride_s=1.0, model_name="hold")
    d = sc.as_dict()
    for k, h in enumerate(LADDER):
        assert d[S.cache_key("hold", "fde", h, "p50_m")] == pytest.approx(
            np.percentile(sc.fde_m[:, k], 50))
        assert d[S.cache_key("hold", "fde", h, "p90_m")] == pytest.approx(
            np.percentile(sc.fde_m[:, k], 90))
        assert d[S.cache_key("hold", "fde", h, "max_m")] == pytest.approx(
            sc.fde_m[:, k].max())
        assert d[S.cache_key("hold", "ade", h, "p50_m")] == pytest.approx(
            np.percentile(sc.ade_m[:, k], 50))
    assert d["n_forecasts_dense"] == len(sc)
    assert d["n_forecasts_nonoverlap"] == int(sc.nonoverlap_mask().sum())
    assert d["state_source"] == sc.state_source
    assert set(d) >= {"horizons_s", "scored_epoch_range_s", "still_speed_ms",
                      "definitions", "how_to_read", "ade_basis"}
    assert "ladder rungs" in d["ade_basis"]


def test_the_horizon_tag_and_key_shape_are_the_protocols():
    assert S.horizon_tag(0.5) == "h0p5s" and S.horizon_tag(5.0) == "h5p0s"
    assert S.cache_key("cv", "fde", 2.0, "p90_m") == "cv__fde_h2p0s__p90_m"
    with pytest.raises(ValueError, match="states a conclusion"):
        S.cache_key("cv_improvement", "fde", 1.0, "p50_m")


def test_ade_averages_within_a_forecast_and_fde_does_not():
    """The trap the protocol names: the A in ADE is an average WITHIN one
    forecast. At the first rung they coincide; after that ADE is the running
    mean and must be smaller than FDE for an error that grows."""
    t, pos = _straight_truth(speed=1.4)
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER), horizons_s=LADDER,
                          stride_s=1.0, model_name="hold")
    assert np.allclose(sc.ade_m[:, 0], sc.fde_m[:, 0])
    assert np.all(sc.ade_m[:, -1] < sc.fde_m[:, -1])


def test_the_non_overlapping_population_respects_the_longest_horizon():
    t, pos = _straight_truth(duration=120.0)
    f = C.classical_forecaster("cv", anchor=_fair_anchor(duration=120.0), dim=2)
    sc = S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)
    mask = sc.nonoverlap_mask()
    kept = sc.t_anchor_s[mask]
    assert np.all(np.diff(kept) >= max(LADDER) - 1e-9)
    assert mask.sum() < len(sc)
    assert sc.as_dict()["nonoverlap_stride_s"] == pytest.approx(max(LADDER))


def test_calibration_keys_read_a_deliberately_overconfident_forecast():
    """Shrink the covariance by a known factor and the over-confidence factor
    must report that factor, while the displacement error does not move at all.
    That is the whole argument of `sec:mp-contract` in one assertion."""
    t, pos = _straight_truth()
    honest = C.hold_forecaster(LADDER, sigma_m=2.0)
    proud = lambda t0: honest(t0).inflated(1.0 / 25.0)      # sigma / 5
    a = S.score_horizons(t, pos, honest, horizons_s=LADDER, stride_s=1.0,
                         model_name="honest")
    b = S.score_horizons(t, pos, proud, horizons_s=LADDER, stride_s=1.0,
                         model_name="proud")
    assert np.allclose(a.fde_m, b.fde_m)                     # accuracy unchanged
    for k in range(len(LADDER)):
        assert b.overconfidence_factor(k) == pytest.approx(
            25.0 * a.overconfidence_factor(k))
        assert b.coverage_radial(k, 0.9) <= a.coverage_radial(k, 0.9)


def test_the_scorer_refuses_a_covariance_that_is_not_positive_definite():
    t, pos = _straight_truth()
    base = C.hold_forecaster(LADDER)

    def broken(t0):
        fc = base(t0)
        cov = fc.disp_cov_m2.copy()
        cov[1] = np.zeros((2, 2))
        return C.Forecast(t_anchor_s=fc.t_anchor_s, horizons_s=fc.horizons_s,
                          disp_mean_m=fc.disp_mean_m, disp_cov_m2=cov, dim=2,
                          source="broken", state_source=fc.state_source)

    with pytest.raises((ValueError, np.linalg.LinAlgError)):
        S.score_horizons(t, pos, broken, horizons_s=LADDER, stride_s=1.0)


def test_the_consistency_path_reads_a_consistent_ensemble_as_consistent():
    """NEES is the column that sees an over-confident covariance, so it is worth
    pinning that it reads a KNOWN-good ensemble correctly. Errors drawn from
    exactly the reported covariance give ANEES near the state dimension."""
    rng = np.random.default_rng(20260917)
    h = np.asarray(LADDER)
    cov = np.stack([np.diag([0.2 * hk, 0.05 * hk]) for hk in h])
    n = 4000
    truth = np.zeros((n, h.size, 2))
    pred = np.stack([rng.multivariate_normal(np.zeros(2), cov[k], size=n)
                     for k in range(h.size)], axis=1)
    from sim import metrics as _MET
    nees = np.stack([_MET.nees(pred[:, k] - truth[:, k], cov[k])
                     for k in range(h.size)], axis=1)
    sc = S.HorizonScores(
        model="synthetic", horizons_s=h, t_anchor_s=np.arange(n, dtype=float),
        pred_disp_m=pred, true_disp_m=truth,
        fde_m=np.linalg.norm(pred - truth, axis=-1),
        ade_m=np.linalg.norm(pred - truth, axis=-1),
        pred_cov_m2=np.tile(cov, (n, 1, 1, 1)), nsq=nees,
        nll=np.zeros((n, h.size)), true_speed_ms=np.ones(n),
        state_source="synthetic", span_s=(0.0, float(n)),
        ade_basis="test")
    lo, hi = sc.consistency_bounds(nonoverlap=False)
    for k in range(h.size):
        assert lo < sc.anees(k) < hi
        assert sc.overconfidence_factor(k) == pytest.approx(sc.anees(k) / 2)
        assert sc.coverage_radial(k, 0.9) == pytest.approx(0.9, abs=0.02)


def test_the_table_text_carries_the_diet_and_the_anchor_count():
    t, pos = _straight_truth()
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER), horizons_s=LADDER,
                          stride_s=2.0, model_name="hold")
    txt = S.horizon_table_text(sc)
    assert "diet:" in txt and "nsq" in txt and "growth exponents" in txt
    assert f"anchors: {len(sc)} dense" in txt


# ---------------------------------------------------------------------------
# the filter extension point
# ---------------------------------------------------------------------------

def _scenario(duration_s=30.0, seed=11):
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(
        duration_s=duration_s, seed=seed)
    return t, gyr, acc, fixes, truth


def _run(fixes, t, gyr, acc, **kw):
    return TX.PriorInjectingEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned, **kw)


def _run_parent(fixes, t, gyr, acc, **kw):
    return T.LooselyCoupledEKF().run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned, **kw)


def test_the_subclass_is_bit_identical_to_the_parent_filter():
    """THE guard on the copied loop.

    `PriorInjectingEKF.run` is a copy of `LooselyCoupledEKF.run` with one block
    inserted, because `sim/tracker.py` is a pinned artifact of Chapter 13's
    frozen evaluation manifest and of every cached Chapter 12/13 score, so it may
    not be edited for one chapter's hook. A copied loop is a DRY defect; what
    makes it survivable is that it is GUARDED rather than trusted. If the parent's
    loop changes and this copy does not, this fails loudly, which is precisely
    what a silent divergence does not do.
    """
    t, gyr, acc, fixes, _ = _scenario()
    parent = _run_parent(fixes, t, gyr, acc)
    for res in (_run(fixes, t, gyr, acc),
                _run(fixes, t, gyr, acc, prior_hook=lambda view: ()),
                _run(fixes, t, gyr, acc, prior_hook=lambda view: None)):
        for f in ("pos", "vel", "quat", "bias_g", "bias_a", "P_diag", "fix_t",
                  "nis", "fix_innov_m", "fix_rejected", "fix_innov", "fix_S",
                  "fix_dpos_m", "inc_t", "inc_d2"):
            assert np.array_equal(getattr(parent, f), getattr(res, f)), \
                f"{f} diverged: the copied loop no longer matches its parent"
        assert res.inc_applied == parent.inc_applied
        assert res.prior_applied == 0 and res.prior_rejected == 0
        assert res.prior_t.size == 0


def test_the_subclass_stays_bit_identical_on_the_cloning_path():
    """The insertion point sits between the fixes and the window close, which is
    the one place an ordering mistake would corrupt the clone bookkeeping. Run an
    arm that actually uses cloning and compare again."""
    t, gyr, acc, fixes, _ = _scenario(duration_s=20.0, seed=9)
    incs = [T.WindowIncrement(t_start=float(t0), t_end=float(t0) + 1.0,
                              z_m=np.array([1.0, 0.2, 0.0]),
                              R_m=np.diag([0.25, 0.25, 1.0]), C_w_n=np.eye(3),
                              gate_chi2=100.0)
            for t0 in (4.0, 6.0, 8.0, 10.0)]
    parent = _run_parent(fixes, t, gyr, acc, increments=incs)
    child = _run(fixes, t, gyr, acc, increments=incs)
    assert parent.inc_applied > 0, "the fixture must actually exercise cloning"
    for f in ("pos", "vel", "quat", "P_diag", "inc_t", "inc_innov", "inc_d2"):
        assert np.array_equal(getattr(parent, f), getattr(child, f))
    assert child.inc_applied == parent.inc_applied
    assert child.inc_rejected == parent.inc_rejected


def test_the_result_widens_the_parents_fields_rather_than_retyping_them():
    """`PriorTrackResult.from_parent` copies the parent's field list, so a new
    field on `TrackResult` arrives here automatically instead of being silently
    dropped."""
    from dataclasses import fields
    parent_names = {f.name for f in fields(T.TrackResult)}
    child_names = {f.name for f in fields(TX.PriorTrackResult)}
    assert parent_names < child_names
    assert child_names - parent_names == {
        "prior_t", "prior_innov", "prior_d2", "prior_kind", "prior_label",
        "prior_applied", "prior_rejected", "prior_gated_only"}


def test_the_pinned_tracker_file_is_not_edited_by_this_chapter():
    """The reason the subclass exists, asserted rather than remembered. If a
    future wave moves the hook into `sim/tracker.py`, Chapter 13's manifest check
    and 1582 cached scores go with it, so that has to be a deliberate decision
    and not a convenience."""
    import inspect
    src = inspect.getsource(T)
    assert "prior_hook" not in src, (
        "sim/tracker.py now mentions prior_hook. It is pinned by "
        "ch13/cycles/w1-001/06_gate_full_marginal_v2.json and by every cached "
        "Ch12/Ch13 score; editing it blocks the build and invalidates them.")
    assert "class StatePrior" not in src and "class FilterView" not in src


def test_a_tight_position_prior_moves_the_state_and_is_logged_separately():
    t, gyr, acc, fixes, _ = _scenario()
    base = _run(fixes, t, gyr, acc)
    t_hit = float(t[len(t) // 2])
    target = base.pos[len(t) // 2] + np.array([25.0, 0.0, 0.0])
    fired = {"done": False}

    def hook(view):
        if fired["done"] or view.t < t_hit:
            return ()
        fired["done"] = True
        return [TX.StatePrior(t=view.t, z=target, R=np.diag([1e-4, 1e-4, 1e-4]),
                             kind="position", label="test")]

    res = _run(fixes, t, gyr, acc, prior_hook=hook)
    assert res.prior_applied == 1 and res.prior_rejected == 0
    assert res.prior_t.size == 1 and res.prior_kind[0] == "position"
    assert res.prior_label[0] == "test"
    # it went where it was told, and the fix log did not grow
    idx = int(np.searchsorted(t, t_hit))
    assert np.linalg.norm(res.pos[idx] - target) < 0.1
    assert res.fix_t.size == base.fix_t.size


def test_a_gated_prior_is_counted_and_not_applied():
    t, gyr, acc, fixes, _ = _scenario()
    base = _run(fixes, t, gyr, acc)
    t_hit = float(t[len(t) // 2])
    fired = {"done": False}

    def hook(view):
        if fired["done"] or view.t < t_hit:
            return ()
        fired["done"] = True
        return [TX.StatePrior(t=view.t, z=view.pos + np.array([500.0, 0, 0]),
                             R=np.diag([1.0, 1.0, 1.0]), kind="position",
                             gate_chi2=16.27, label="wild")]

    res = _run(fixes, t, gyr, acc, prior_hook=hook)
    assert res.prior_applied == 0 and res.prior_rejected == 1
    assert res.prior_d2[0] > 16.27
    assert np.array_equal(base.pos, res.pos)      # gated out means untouched


def test_a_velocity_prior_uses_the_velocity_row():
    t, gyr, acc, fixes, _ = _scenario()
    t_hit = float(t[len(t) // 2])
    fired = {"done": False}

    def hook(view):
        if fired["done"] or view.t < t_hit:
            return ()
        fired["done"] = True
        return [TX.StatePrior(t=view.t, z=np.array([3.0, 0.0, 0.0]),
                             R=np.diag([1e-6, 1e-6, 1e-6]), kind="velocity")]

    res = _run(fixes, t, gyr, acc, prior_hook=hook)
    idx = int(np.searchsorted(t, t_hit))
    assert res.prior_applied == 1
    assert res.vel[idx][0] == pytest.approx(3.0, abs=0.05)


def test_an_unknown_prior_kind_raises_rather_than_being_ignored():
    t, gyr, acc, fixes, _ = _scenario(duration_s=5.0)
    hook = lambda view: [TX.StatePrior(t=view.t, z=np.zeros(3), R=np.eye(3),
                                      kind="attitude")]
    with pytest.raises(ValueError, match="unknown StatePrior kind"):
        _run(fixes, t, gyr, acc, prior_hook=hook)


# ---------------------------------------------------------------------------
# the Option A wiring
# ---------------------------------------------------------------------------

def _cv_forecast(P0=None):
    m = M.cv_model(dim=2, q_accel=0.4)
    P = np.diag([9.0, 9.0, 0.09, 0.09]) if P0 is None else P0
    return C.roll_out_forecast(m, np.array([0.0, 0.0, 1.4, 0.0]), P,
                               horizons_s=LADDER, step_s=0.1)


def test_forecast_priors_refuses_to_pick_a_covariance_for_you():
    fc = _cv_forecast()
    with pytest.raises(TypeError):
        I.forecast_priors(fc, np.zeros(3))          # covariance_mode is required
    with pytest.raises(ValueError, match="no default"):
        I.forecast_priors(fc, np.zeros(3), covariance_mode="whatever")


def test_the_two_covariance_modes_differ_by_the_anchors_own_uncertainty():
    """The naive wiring is smaller by exactly the anchor block plus its cross
    terms. That is the arithmetic behind the chapter's losing arm."""
    fc = _cv_forecast()
    rel = I.forecast_priors(fc, np.zeros(3), covariance_mode="displacement")
    absol = I.forecast_priors(fc, np.zeros(3), covariance_mode="absolute")
    for k in range(len(LADDER)):
        assert np.all(np.diag(rel[k].R)[:2] < np.diag(absol[k].R)[:2])
        X = fc.disp_anchor_cross_m2[k]
        assert np.allclose(absol[k].R[:2, :2] - rel[k].R[:2, :2],
                           np.diag([9.0, 9.0]) + X + X.T, atol=1e-9)


def test_priors_declare_ignorance_about_the_unsupervised_vertical_channel():
    fc = _cv_forecast()
    pr = I.forecast_priors(fc, np.array([10.0, 20.0, 30.0]),
                           covariance_mode="absolute")
    assert pr[0].R[2, 2] >= 1e6                   # a kilometre of sigma, squared
    assert pr[0].z[2] == 30.0                     # and it repeats the anchor
    assert pr[0].z[0] == pytest.approx(10.0 + fc.disp_mean_m[0, 0])
    assert [p.t for p in pr] == [pytest.approx(h) for h in LADDER]


def test_inflation_is_a_variance_scale_on_the_emitted_R():
    fc = _cv_forecast()
    a = I.forecast_priors(fc, np.zeros(3), covariance_mode="displacement")
    b = I.forecast_priors(fc, np.zeros(3), covariance_mode="displacement",
                          inflate=9.0)
    assert np.allclose(b[0].R[:2, :2], 9.0 * a[0].R[:2, :2])


def test_the_coasting_hook_anchors_once_and_offers_each_rung_once():
    t, gyr, acc, fixes, _ = _scenario(duration_s=40.0)
    t0, t1 = 15.0, 25.0
    calls = {"n": 0}

    def make(view):
        calls["n"] += 1
        return _cv_forecast()

    hook = I.CoastingPriorHook(
        t_onset_s=t0, t_end_s=t1, make_forecast=make,
        covariance_mode="absolute", gate_chi2=None)
    res = _run(I.dropout_fixes(fixes, t0, t1), t, gyr, acc, prior_hook=hook)
    assert calls["n"] == 1, "the forecast must be made once, at the onset"
    on_ladder = [h for h in LADDER if t0 + h <= t1]
    assert hook.summary()["n_priors_offered"] == len(on_ladder)
    assert res.prior_applied == len(on_ladder)
    assert np.all(np.diff(res.prior_t) > 0)
    assert hook.anchor_t_s == pytest.approx(t0, abs=0.05)


def test_the_coasting_hook_publishes_the_unresolved_hazard():
    hook = I.CoastingPriorHook(t_onset_s=1.0, make_forecast=lambda v: _cv_forecast(),
                               covariance_mode="displacement")
    s = hook.summary()
    assert s["feedback_correlation_handled"] is False
    assert "correlated" in s["feedback_note"]
    assert s["covariance_mode"] == "displacement"
    assert "naive" in s["covariance_mode_means"]


def test_dropout_fixes_removes_exactly_the_declared_gap():
    _, _, _, fixes, _ = _scenario(duration_s=40.0)
    kept = I.dropout_fixes(fixes, 15.0, 25.0)
    assert all(not (15.0 <= f.t < 25.0) for f in kept)
    assert len(kept) < len(fixes)
    # half-open on purpose: a fix exactly at the end of the gap survives
    assert any(f.t == pytest.approx(25.0) for f in fixes) == \
        any(f.t == pytest.approx(25.0) for f in kept)


# ---------------------------------------------------------------------------
# the forecast head over the frozen Chapter 8 backbone
# ---------------------------------------------------------------------------

from prediction import head as HD           # noqa: E402  (after the torch skip)


@pytest.fixture(scope="module")
def backbone():
    path = HD.backbone_path()
    if not path.exists():
        pytest.skip(f"the Ch8 checkpoint is not on disk at {path}")
    import sim.learned_motion as L
    model, norm, meta = L.load_checkpoint(path)
    return model, norm, meta


def test_the_embedding_reproduces_the_backbones_own_forward_exactly(backbone):
    """`window_embedding` repeats two lines of the backbone's `forward`, which is
    a DRY hazard. This is the gate on it: if the backbone's shape ever changes,
    it fails HERE rather than moving a number somewhere downstream."""
    model, norm, _ = backbone
    rng = np.random.default_rng(7)
    x = norm.apply(rng.normal(size=(5, 6, 50)).astype(np.float32))
    xt = torch.from_numpy(x)
    with torch.no_grad():
        mean_ref, ls_ref = model(xt)
        e = HD.window_embedding(model, xt)
        o = model.head(e)
        mean = o[:, :model.out_dim]
        ls = o[:, model.out_dim:].clamp(HD.LOG_SIGMA_MIN, HD.LOG_SIGMA_MAX)
    assert torch.equal(mean, mean_ref)
    assert torch.equal(ls, ls_ref)
    assert HD.embedding_dim(model) == e.shape[1]


def test_the_head_emits_a_positive_definite_covariance_untrained(backbone):
    """Building through the Cholesky factor means this holds at initialisation,
    for any input. A filter handed an indefinite R does not fail loudly."""
    model, _, _ = backbone
    torch.manual_seed(0)
    head = HD.build_head(HD.embedding_dim(model), len(LADDER))
    e = torch.randn(9, HD.embedding_dim(model)) * 10.0
    with torch.no_grad():
        mean, log_sigma = head(e)
        cov = HD.covariance_from_log_sigma(log_sigma).numpy()
    assert mean.shape == (9, len(LADDER), 2)
    assert log_sigma.shape == (9, len(LADDER), 2)
    for C_ in cov.reshape(-1, 2, 2):
        assert np.all(np.linalg.eigvalsh(C_) > 0)
        assert C_[0, 1] == 0.0 and C_[1, 0] == 0.0     # diagonal in the anchored frame


def test_the_head_emits_the_protocols_output_width(backbone):
    """Protocol section 1.3: four numbers per rung, sixteen for the ladder."""
    model, _, _ = backbone
    head = HD.build_head(HD.embedding_dim(model), len(LADDER))
    out_features = head.net[-1].out_features
    assert out_features == 4 * len(LADDER)
    assert out_features == 16, "the ratified ladder has four rungs"


def test_the_sigma_clamp_is_the_backbones_own(backbone):
    """A head whose sigma floor differs from the model it sits on is two
    conventions in one artifact."""
    import sim.learned_motion as L
    assert (HD.LOG_SIGMA_MIN, HD.LOG_SIGMA_MAX) == (L.LOG_SIGMA_MIN,
                                                    L.LOG_SIGMA_MAX)
    model, _, _ = backbone
    torch.manual_seed(1)
    head = HD.build_head(HD.embedding_dim(model), len(LADDER))
    with torch.no_grad():
        _, log_sigma = head(torch.randn(16, HD.embedding_dim(model)) * 1e4)
    assert float(log_sigma.min()) >= HD.LOG_SIGMA_MIN - 1e-6
    assert float(log_sigma.max()) <= HD.LOG_SIGMA_MAX + 1e-6


def test_the_gaussian_loss_agrees_with_an_explicit_covariance_computation():
    """The loss is written per axis for stability. Pin it against the textbook
    form, in exactly the shape protocol section 3.2 scores, so a refactor cannot
    change what is optimised."""
    torch.manual_seed(3)
    log_sigma = torch.randn(4, 3, 2) * 0.3
    target = torch.randn(4, 3, 2)
    mean = torch.randn(4, 3, 2)
    got = float(HD.forecast_nll(mean, log_sigma, target))
    cov = HD.covariance_from_log_sigma(log_sigma).numpy()
    e = (target - mean).numpy()
    ref = 0.0
    for i in range(4):
        for k in range(3):
            Ci = cov[i, k]
            ref += 0.5 * (e[i, k] @ np.linalg.solve(Ci, e[i, k])
                          + np.log(np.linalg.det(2 * np.pi * Ci)))
    assert got == pytest.approx(ref / 4.0, rel=1e-5)


def test_a_full_training_run_is_refused_while_a_split_is_provisional(backbone):
    """MP-R4(4): no empirical result before the protocol governs it. Exercised
    against a synthetic provisional split so the test keeps its meaning after
    the real one is ratified."""
    model, _, _ = backbone
    e = np.zeros((8, HD.embedding_dim(model)), np.float32)
    y = np.zeros((8, len(LADDER), 2), np.float32)
    cfg = HD.HeadConfig(epochs=1, mse_epochs=1)
    pending = HD.Split(train=("A",), val=("B",), test=("C",), level="subject",
                       provisional=True, source="TEST -- PROVISIONAL")
    with pytest.raises(RuntimeError, match="PROVISIONAL"):
        HD.train_head(model, e, y, e, y, cfg, split=pending)
    # and a smoke run is allowed through the same guard
    head, out = HD.train_head(model, e, y, e, y, cfg, split=pending, smoke=True)
    assert out.smoke is True and out.split["provisional"] is True


def test_unfreezing_the_chapter_eight_backbone_is_refused(backbone):
    model, _, _ = backbone
    e = np.zeros((4, HD.embedding_dim(model)), np.float32)
    y = np.zeros((4, len(LADDER), 2), np.float32)
    with pytest.raises(NotImplementedError, match="one-model rule"):
        HD.train_head(model, e, y, e, y,
                      HD.HeadConfig(epochs=1, freeze_backbone=False), smoke=True)


def test_a_smoke_run_learns_a_trivial_target_and_is_stamped_as_smoke(backbone):
    """Tiny, seeded, and not a measurement. It checks the loop runs and the
    result carries the stamp that keeps its numbers out of print."""
    model, _, _ = backbone
    rng = np.random.default_rng(0)
    d = HD.embedding_dim(model)
    e = rng.normal(size=(64, d)).astype(np.float32)
    w = rng.normal(size=(d, 2)).astype(np.float32) * 0.1
    base = e @ w
    y = np.stack([base * h for h in LADDER], axis=1).astype(np.float32)
    cfg = HD.HeadConfig(epochs=400, mse_epochs=400, batch_size=32, seed=0,
                        lr=3e-3)
    head, out = HD.train_head(model, e, y, e[:16], y[:16], cfg, smoke=True)
    assert out.smoke is True and out.split["provisional"] in (True, False)
    with torch.no_grad():
        mean, _ = head(torch.from_numpy(e))
    start = float(np.mean((y - 0.0) ** 2))
    end = float(np.mean((y - mean.numpy()) ** 2))
    assert end < 0.5 * start, "the head did not fit a linear target at all"


def test_the_head_forecaster_produces_a_scorable_forecast(backbone):
    """End to end on a synthetic WindowSet: the head answers the ladder the
    scorer asks for, in the frame it claims."""
    import sim.learned_motion as L
    model, norm, _ = backbone
    rng = np.random.default_rng(5)
    n, Lw = 40, 50
    ws = L.WindowSet(
        x=rng.normal(size=(n, 6, Lw)).astype(np.float32),
        y=np.zeros((n, 2), np.float32),
        t_start_s=np.arange(n, dtype=float),
        frame_yaw_rad=np.full(n, 0.3),
        true_speed_ms=np.full(n, 1.3), track=np.array(["T"] * n),
        fs_hz=50.0, window_s=1.0)
    cfg = HD.HeadConfig()
    head = HD.build_head(HD.embedding_dim(model), len(LADDER))
    f = HD.head_forecaster(model, head, norm, cfg, windows=ws)
    fc = f(5.0)                                 # window starting at 4.0 s
    assert fc.t_anchor_s == 5.0
    assert np.allclose(fc.horizons_s, LADDER)
    assert fc.dim == 2 and fc.disp_cov_m2.shape == (len(LADDER), 2, 2)
    for C_ in fc.disp_cov_m2:
        assert np.all(np.linalg.eigvalsh(C_) > 0)
    with pytest.raises(KeyError, match="no window starts"):
        f(5.4)                                  # off the window grid
    # the frame rotation is real: the unrotated answer differs
    raw = HD.head_forecaster(model, head, norm, cfg, windows=ws,
                             to_nav_frame=False)(5.0)
    assert not np.allclose(raw.disp_mean_m, fc.disp_mean_m)
    assert np.allclose(np.linalg.norm(raw.disp_mean_m, axis=1),
                       np.linalg.norm(fc.disp_mean_m, axis=1))


# ---------------------------------------------------------------------------
# targets, frames and leakage
# ---------------------------------------------------------------------------

def test_the_anchored_frame_does_not_see_past_the_forecast_anchor():
    """ANALYTIC arm. The course smoothing is centred, so it reaches forward. With
    the chapter's one-second window, one-second smoothing and the ULISS foot
    reference's own 0.1 s step it reaches 0.6 s, which is inside the observed
    window. Change any of the three and this raises."""
    margin = HD.assert_frame_is_causal_for_forecast(window_s=1.0, smooth_s=1.0,
                                                    truth_dt_s=0.1)
    assert margin == pytest.approx(0.4)
    with pytest.raises(ValueError, match="see the horizon"):
        HD.assert_frame_is_causal_for_forecast(window_s=1.0, smooth_s=3.0)


def test_the_measured_course_reach_agrees_with_the_analytic_one_to_a_sample():
    """MEASURED arm, the one to believe. Perturb the reference after an index and
    find the earliest course sample that moves. The protocol records that on
    ULISS the measurement and the formula disagree by one sample; the same
    relationship must hold on a synthetic track with the same step."""
    dt, smooth = 0.1, 1.0
    tt = np.arange(0.0, 60.0, dt)
    pos = np.stack([1.4 * tt, 0.2 * np.sin(0.2 * tt)], axis=1)
    reach = HD.measure_course_reach_s(tt, pos, perturb_index=300,
                                      smooth_s=smooth)
    analytic = 0.5 * smooth + dt
    assert reach > 0.0, "a centred kernel does look ahead"
    assert reach <= analytic + 1e-9
    assert analytic - reach == pytest.approx(dt)   # exactly one sample apart,
    #                                               the same gap the protocol
    #                                               measured on ULISS
    # reproducible at another anchor, as the protocol reports
    assert HD.measure_course_reach_s(tt, pos, perturb_index=420,
                                     smooth_s=smooth) == pytest.approx(reach)
    # and the measured reach still leaves the one-second window a margin
    assert 1.0 - reach > 0.0


def test_forecast_targets_recover_a_known_future_displacement():
    """On a synthetic straight track with a known frame yaw, the target is the
    displacement rotated into the anchored frame -- and windows whose horizon
    runs off the end of the truth are dropped, not clipped."""
    import sim.learned_motion as L
    speed, psi = 1.5, 0.4
    tt = np.arange(0.0, 30.0, 0.01)
    pos = np.stack([speed * tt * np.cos(psi), speed * tt * np.sin(psi)], axis=1)
    tracks = {"T": {"t_s": tt, "pos_m": pos}}
    n = 28
    ws = L.WindowSet(x=np.zeros((n, 6, 50), np.float32), y=np.zeros((n, 2), np.float32),
                     t_start_s=np.arange(n, dtype=float),
                     frame_yaw_rad=np.full(n, psi), true_speed_ms=np.full(n, speed),
                     track=np.array(["T"] * n), fs_hz=50.0, window_s=1.0)
    targets, valid, margins = HD.forecast_targets(tracks, ws, LADDER)
    # in the anchored frame the walk is purely along the first axis
    assert np.allclose(targets[valid][:, :, 0],
                       speed * np.asarray(LADDER), atol=1e-6)
    assert np.allclose(targets[valid][:, :, 1], 0.0, atol=1e-6)
    # the last windows cannot see 5 s ahead and are dropped
    assert valid.sum() < n and valid[:20].all()
    assert not valid[-1]
    # the causal margin is computed from THIS track's own step and published
    assert margins["T"] == pytest.approx(1.0 - (0.5 * 1.0 + 0.01))


def test_forecast_targets_refuse_a_window_whose_frame_would_see_the_horizon():
    import sim.learned_motion as L
    tt = np.arange(0.0, 30.0, 0.1)
    pos = np.stack([1.4 * tt, np.zeros_like(tt)], axis=1)
    # A window so short that half its own smoothing plus the truth step covers
    # it. This is the real expiry condition, and it is why the guard takes the
    # truth step from the data rather than assuming a fast reference.
    ws = L.WindowSet(x=np.zeros((3, 6, 50), np.float32), y=np.zeros((3, 2), np.float32),
                     t_start_s=np.arange(3, dtype=float),
                     frame_yaw_rad=np.zeros(3), true_speed_ms=np.full(3, 1.4),
                     track=np.array(["T"] * 3), fs_hz=50.0, window_s=0.2)
    with pytest.raises(ValueError, match="see the horizon"):
        HD.forecast_targets({"T": {"t_s": tt, "pos_m": pos}}, ws, LADDER)


def test_the_train_test_overlap_guard_catches_a_split_that_is_not_one():
    import sim.learned_motion as L
    ws = L.WindowSet(x=np.zeros((2, 6, 50), np.float32), y=np.zeros((2, 2), np.float32),
                     t_start_s=np.arange(2, dtype=float), frame_yaw_rad=np.zeros(2),
                     true_speed_ms=np.ones(2), track=np.array(["A", "C"]),
                     fs_hz=50.0, window_s=1.0)
    good = HD.Split(("A",), ("B",), ("C",), "subject", False, "t")
    HD.assert_no_train_test_overlap(ws, good, h_max_s=5.0)
    bad = HD.Split(("A",), ("B",), ("A", "C"), "subject", False, "t")
    with pytest.raises(ValueError, match="overlaps"):
        HD.assert_no_train_test_overlap(ws, bad, h_max_s=5.0)


def test_the_backbone_leak_guard_names_the_offending_tracks():
    meta = {"train_tracks": ["S1_TEST_01"], "val_tracks": ["S1_TEST_03"]}
    HD.assert_no_backbone_leak(meta, ["S2_TEST_04"])           # fine
    with pytest.raises(ValueError, match="S1_TEST_03"):
        HD.assert_no_backbone_leak(meta, ["S2_TEST_04", "S1_TEST_03"])
    # protocol 2.3: BOTH lists, so a head-only fit is caught even when the
    # backbone never saw the track
    split = HD.Split(("X",), (), ("S2_TEST_04",), "subject", False, "t")
    with pytest.raises(ValueError, match="X"):
        HD.assert_no_backbone_leak(meta, ["X"], split=split)


def test_the_split_is_reported_with_its_level_and_its_provenance():
    sp = HD.resolve_split("pedestrian")
    assert sp.level == "subject"
    assert sp.source
    assert not (set(sp.train) & set(sp.test))
    assert not (set(sp.val) & set(sp.test))
    if sp.provisional:
        assert "PROVISIONAL" in sp.source
    if HD.PROTOCOL_SPLIT_JSON.exists():
        car = HD.resolve_split("car")
        # Pin the PROPERTY, not the string. Sable may refine the level with a
        # stratification (she has: "drive, within config_group=lo_rate_gyro",
        # because comma2k19's segments differ in gyro rate and mixing config
        # groups would confound). What must never change is that the split is by
        # DRIVE and never by segment: segments from one drive are minutes apart
        # on the same road with the same traffic and the same calibration.
        assert car.level.startswith("drive"), car.level
        assert "segment" not in car.level.lower()
        assert not (set(car.train) & set(car.test))
    with pytest.raises(ValueError):
        HD.resolve_split("drone")


# ---------------------------------------------------------------------------
# anchors on a real (non-uniform) window grid
# ---------------------------------------------------------------------------

def test_explicit_anchors_survive_a_grid_that_is_not_uniform():
    """`make_windows` snaps window starts to actual inertial samples, so on a
    nominal 50 Hz stream that is really 50.3 Hz they are not exactly a second
    apart. A uniform arange walks off that grid after the first anchor; an
    explicit anchor list does not."""
    t, pos = _straight_truth(duration=60.0, fs=10.0)
    grid = np.arange(0.0, 50.0, 1.0) * (1.0 + 3e-3)       # 0.3 % off nominal
    f = C.classical_forecaster("cv", anchor=_fair_anchor(duration=60.0), dim=2)
    sc = S.score_horizons(t, pos, f, horizons_s=LADDER, anchors_s=grid)
    assert np.allclose(sc.t_anchor_s, grid[grid <= 60.0 - max(LADDER) + 1e-9])
    assert np.max(sc.fde_m) < 1e-9


def test_anchors_outside_the_scorable_span_are_refused_not_clipped_silently():
    t, pos = _straight_truth(duration=20.0)
    f = C.classical_forecaster("cv", anchor=_fair_anchor(duration=20.0), dim=2)
    with pytest.raises(ValueError, match="none of the"):
        S.score_horizons(t, pos, f, horizons_s=LADDER,
                         anchors_s=np.array([18.0, 19.0]))


def test_the_coordinated_turn_rung_carries_a_stated_along_track_density():
    """Its zero default claims the platform's speed is exactly constant, which
    on a real walk made the rung about twenty-five times over-confident while its
    displacement error tracked constant velocity's. The default is stated, and
    overridable, rather than inherited."""
    r = C.CLASSICAL_RUNGS["ct"]
    assert r.default_kwargs["q_accel"] > 0
    f = C.classical_forecaster("ct", anchor=_fair_anchor(), dim=2)
    assert f.model.q_accel == r.default_kwargs["q_accel"]
    louder = C.classical_forecaster("ct", anchor=_fair_anchor(), dim=2,
                                    model_kwargs={"q_accel": 4.0})
    assert louder.model.q_accel == 4.0
    a, b = f(5.0), louder(5.0)
    assert np.all(np.trace(b.disp_cov_m2, axis1=1, axis2=2)
                  > np.trace(a.disp_cov_m2, axis1=1, axis2=2))


def test_the_constant_velocity_sigma_growth_exponent_is_its_analytic_value():
    """Process-noise-dominated constant velocity grows as h^1.5. The scorer's
    log-log fit must recover that, or the growth-exponent keys mean nothing."""
    t, pos = _straight_truth(duration=120.0)
    anchor = C.anchor_from_arrays(
        np.arange(0.0, 120.0, 0.1),
        np.tile(np.array([1.4, 0.0]), (1200, 1)),
        label="certain velocity (TEST)")          # no variance -> process only
    f = C.classical_forecaster("cv", anchor=anchor, dim=2)
    sc = S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)
    assert sc.growth_exponents()["cv_sigma_growth_exponent"] == pytest.approx(
        1.5, abs=1e-6)


# ---------------------------------------------------------------------------
# the experiment config
# ---------------------------------------------------------------------------

def test_the_config_and_the_module_constant_declare_the_same_ladder():
    """Two homes for one value is one home too many. The library rolls out and
    scores with `HORIZON_LADDER_S`; the YAML is what the experiment declares.
    The training script stops the run when they disagree, and this is the gate
    that notices before anyone runs it."""
    cfg = HD.load_config()
    assert tuple(cfg["horizons_s"]) == tuple(C.HORIZON_LADDER_S)
    assert cfg["wiring_horizon_s"] == C.WIRING_HORIZON_S
    assert cfg["nonoverlap_stride_s"] == C.NONOVERLAP_STRIDE_S


def test_the_config_holds_the_head_parameters_that_used_to_be_literals():
    cfg = HD.load_config()["head"]
    for key in ("seeds", "epochs", "mse_epochs", "lr", "batch_size", "device",
                "train_stride_s", "eval_stride_s", "freeze_backbone",
                "checkpoint_ped", "seed_selection"):
        assert key in cfg, f"{key} is missing from the experiment config"
    assert cfg["freeze_backbone"] is True
    assert cfg["device"] == "cpu", "MPS is not bit-reproducible (protocol 6)"
    assert "median" in cfg["seed_selection"] and "test" not in cfg["seed_selection"]
    assert cfg["checkpoint_ped"] == HD.HEAD_CKPT["pedestrian"]
    assert HD.load_config()["fast"]["seeds"] == [0]


def test_the_checkpoint_names_are_literal_and_per_domain():
    """Protocol section 6: no f-string cache or checkpoint names. Neither a
    reader nor the gate can tell what a computed name emits without executing
    it."""
    assert HD.HEAD_CKPT["pedestrian"] == "09p_forecast_head_ped"
    assert HD.HEAD_CKPT["car"] == "09p_forecast_head_car"


def test_the_calibration_crossing_is_mahalanobis_and_not_a_norm_over_a_sigma():
    """A calibrated isotropic 2-D model has a median error norm of 1.177 sigma,
    so "the median error exceeds its own one sigma" is TRUE at every horizon for
    an honest model. The crossing key must therefore be the 2-dof consistency
    statistic leaving its band, not that comparison."""
    t, pos = _straight_truth(duration=200.0)
    honest = C.hold_forecaster(LADDER, sigma_m=2.0)
    sc = S.score_horizons(t, pos, honest, horizons_s=LADDER, stride_s=1.0,
                          model_name="hold")
    d = sc.as_dict()
    assert "hold__first_horizon_outside_nsq_band_s" in d
    assert d["hold__nsq_band_lo"] < d["hold__nsq_band_hi"]
    assert "first_horizon_outside_nsq_band_s" in d["definitions"]
    # no key in this module ever divides an error norm by a sigma
    for key in d:
        low = str(key).lower()
        assert "exceeds_sigma" not in low and "over_sigma" not in low


def test_the_crossing_reports_the_shortest_failing_rung_and_nan_when_none_fails():
    rng = np.random.default_rng(4)
    h = np.asarray(LADDER, float)
    n = 3000
    cov = np.stack([np.eye(2) * (0.1 * hk) for hk in h])
    pred = np.stack([rng.multivariate_normal(np.zeros(2), cov[k], size=n)
                     for k in range(h.size)], axis=1)
    from sim import metrics as _MET
    nsq = np.stack([_MET.nees(pred[:, k], cov[k]) for k in range(h.size)], axis=1)
    kw = dict(model="s", horizons_s=h, t_anchor_s=np.arange(n) * 10.0,
              pred_disp_m=pred, true_disp_m=np.zeros_like(pred),
              fde_m=np.linalg.norm(pred, axis=-1),
              ade_m=np.linalg.norm(pred, axis=-1),
              pred_cov_m2=np.tile(cov, (n, 1, 1, 1)),
              nll=np.zeros((n, h.size)), true_speed_ms=np.ones(n),
              state_source="synthetic", span_s=(0.0, 1.0), ade_basis="test")
    good = S.HorizonScores(nsq=nsq, **kw)
    assert np.isnan(good.first_horizon_outside_band_s())
    # shrink the covariance only at the 2 s rung: that rung must be named
    bad = nsq.copy()
    bad[:, 2] *= 9.0
    assert S.HorizonScores(nsq=bad, **kw).first_horizon_outside_band_s() == 2.0


def test_the_coverage_crossing_key_replaces_the_retired_one():
    """MP-R9: `err_p50_exceeds_sigma` is retired. Its replacement is a
    full-covariance reading, so it cannot reopen the banned comparison."""
    t, pos = _straight_truth(duration=200.0)
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER, sigma_m=2.0),
                          horizons_s=LADDER, stride_s=1.0, model_name="hold")
    d = sc.as_dict()
    for lv in (50, 90, 95):
        assert f"hold__first_horizon_below_coverage_at{lv}_s" in d
    assert "first_horizon_below_coverage_atNN_s" in d["definitions"]
    assert not any("exceeds_sigma" in k for k in d)
    # a generously sized forecast keeps its nominal coverage at every rung
    roomy = lambda t0: C.hold_forecaster(LADDER, sigma_m=200.0)(t0)
    ok = S.score_horizons(t, pos, roomy, horizons_s=LADDER, stride_s=1.0,
                          model_name="roomy")
    assert np.isnan(ok.first_horizon_below_nominal_coverage_s(0.9))
    # a deliberately tight one fails at the first rung
    tight = lambda t0: C.hold_forecaster(LADDER, sigma_m=0.01)(t0)
    assert S.score_horizons(t, pos, tight, horizons_s=LADDER, stride_s=1.0,
                            model_name="tight"
                            ).first_horizon_below_nominal_coverage_s(0.9) == LADDER[0]


# ---------------------------------------------------------------------------
# MP-R12: the coordinated-turn rung's process noise is ALONG-TRACK
# ---------------------------------------------------------------------------

def test_the_turn_models_acceleration_noise_is_rank_one_along_the_track():
    """MAESTRO RULING MP-R12, Kalman's verdict. The term is `q_s * u u^T` with
    `u = v / |v|`, so it has exactly one non-zero eigenvalue and that eigenvector
    is the direction of travel. The isotropic form it replaces injected
    cross-track noise the turn rate already accounts for."""
    m = C.AlongTrackCoordinatedTurn(q_omega=0.01, q_accel=0.5)
    x = np.array([0.0, 0.0, 2.0, 0.0, 0.1])
    Q = m.Q(1.0, x)
    vel_block = Q[2:4, 2:4]
    w, V = np.linalg.eigh(vel_block)
    assert np.isclose(w[0], 0.0, atol=1e-12), "a rank-one term has one zero eigenvalue"
    assert w[1] > 0
    assert np.allclose(np.abs(V[:, 1]), np.array([1.0, 0.0]), atol=1e-9)
    # the position and cross blocks carry the SAME direction with t^3/3, t^2/2
    assert np.allclose(Q[:2, :2], 0.5 / 3.0 * np.outer([1, 0], [1, 0]), atol=1e-12)
    assert np.allclose(Q[:2, 2:4], 0.5 / 2.0 * np.outer([1, 0], [1, 0]), atol=1e-12)
    assert np.allclose(Q[2:4, :2], Q[:2, 2:4].T)


def test_the_along_track_term_follows_the_state_and_not_an_axis():
    """Rotate the platform's velocity and the noise must rotate with it. An
    isotropic term passes this test trivially, which is exactly why the previous
    code survived; the rank-one check above is what distinguishes them."""
    m = C.AlongTrackCoordinatedTurn(q_omega=0.01, q_accel=0.7)
    for psi in (0.0, 0.3, 1.1, -2.4):
        u = np.array([np.cos(psi), np.sin(psi)])
        Q = m.Q(0.5, np.array([0.0, 0.0, 3.0 * u[0], 3.0 * u[1], 0.05]))
        assert np.allclose(Q[2:4, 2:4], 0.7 * 0.5 * np.outer(u, u), atol=1e-12)
        # no cross-track velocity noise, at any heading
        w = np.array([-u[1], u[0]])
        assert abs(w @ Q[2:4, 2:4] @ w) < 1e-12


def test_the_turn_model_adds_no_cross_track_acceleration_noise():
    """Chapter 7's thesis about this model is that the only thing wandering is
    the turn rate. Cross-track uncertainty therefore comes from `q_omega`, and
    adding it again under `q_accel` would count it twice."""
    quiet = C.AlongTrackCoordinatedTurn(q_omega=0.0, q_accel=1.0)
    x = np.array([0.0, 0.0, 1.5, 0.0, 0.2])
    Q = quiet.Q(1.0, x)
    assert Q[3, 3] == pytest.approx(0.0, abs=1e-12)     # cross-track velocity
    assert Q[1, 1] == pytest.approx(0.0, abs=1e-12)     # cross-track position
    turning = C.AlongTrackCoordinatedTurn(q_omega=0.05, q_accel=0.0)
    assert turning.Q(1.0, x)[4, 4] > 0


def test_the_turn_model_refuses_to_invent_a_direction_it_does_not_have():
    """No state and no speed both mean no direction of travel. The honest answer
    is the turn-rate term alone, not a silent isotropic fallback, which is how
    the defect this ruling fixed got in."""
    m = C.AlongTrackCoordinatedTurn(q_omega=0.01, q_accel=0.5)
    for x in (None, np.array([0.0, 0.0, 0.0, 0.0, 0.1]),
              np.array([0.0, 0.0, 1e-3, 1e-3, 0.1])):
        Q = m.Q(1.0, x)
        assert np.allclose(Q[:4, :4], 0.0), "an invented direction leaked in"
        assert Q[4, 4] > 0
    assert C.CT_SPEED_EPS > 0


def test_the_prose_and_the_code_agree_about_along_track():
    """The defect MP-R12 names was a docstring saying `along-track` over code
    applying `q_accel * I`. Pin the agreement so it cannot silently reopen."""
    import inspect
    along = inspect.getsource(C.AlongTrackCoordinatedTurn)
    assert "np.outer(u, u)" in along, "the along-track term is gone"
    assert "q_accel * dt * np.eye(2)" not in along, "the isotropic form is back"
    # and Chapter 7's shipped model now says ISOTROPIC, which is what it does
    parent = inspect.getsource(M.CoordinatedTurnModel)
    assert "ISOTROPIC" in M.CoordinatedTurnModel.__doc__
    assert "q_accel * dt * np.eye(2)" in parent, "Ch7's caches depend on this form"
    assert "AlongTrackCoordinatedTurn" in M.CoordinatedTurnModel.__doc__


def test_the_track_frame_split_reads_an_anisotropic_covariance_correctly():
    """`along_cross_nsq` is the diagnostic MP-R12 asks for. Feed it a forecast
    that is deliberately tight ALONG the track and roomy across it, and the two
    1-dof numbers must separate in the direction the construction implies."""
    t, pos = _straight_truth(speed=1.4, duration=200.0)       # travel along +x
    base = C.hold_forecaster(LADDER, sigma_m=1.0)

    def skewed(t0):
        fc = base(t0)
        cov = np.tile(np.diag([0.01, 100.0]), (len(LADDER), 1, 1))
        return C.Forecast(t_anchor_s=fc.t_anchor_s, horizons_s=fc.horizons_s,
                          disp_mean_m=fc.disp_mean_m, disp_cov_m2=cov, dim=2,
                          source="skewed", state_source=fc.state_source)

    sc = S.score_horizons(t, pos, skewed, horizons_s=LADDER, stride_s=1.0)
    along, cross = sc.along_cross_nsq(1)
    assert np.nanmean(along) > 100 * np.nanmean(cross) + 1.0
    # the scalar nsq cannot make that distinction, which is the point
    assert np.isfinite(sc.anees(1))
    d = sc.as_dict()
    assert S.cache_key("model", "nsq_along_1dof", 1.0, "mean") in d
    assert S.cache_key("model", "nsq_cross_1dof", 1.0, "mean") in d


def test_a_non_finite_state_does_not_poison_the_turn_models_noise():
    """New failure mode introduced by making Q state-dependent, and caught by an
    IMM test that depends on a bank recovering from one absurd measurement.
    Before MP-R12 this model's Q ignored the state and stayed finite; propagating
    a NaN velocity into Q would turn one bad fix into a permanently poisoned
    covariance."""
    m = C.AlongTrackCoordinatedTurn(q_omega=1e-3, q_accel=0.05)
    for v in ((np.nan, 1.0), (np.inf, 1.0), (1.0, -np.inf)):
        Q = m.Q(0.1, np.array([0.0, 0.0, v[0], v[1], 0.1]))
        assert np.all(np.isfinite(Q)), f"velocity {v} poisoned Q"
        assert Q[4, 4] > 0
    # a merely enormous but finite velocity still gets its along-track term
    Q = m.Q(0.1, np.array([0.0, 0.0, 1e9, 1e9, 0.1]))
    assert np.all(np.isfinite(Q)) and Q[2, 2] > 0


def test_the_scorer_never_emits_a_key_that_false_passes_the_span_gate():
    """`sim.cache.require_span` demands the EXACT key `span` holding TEXT naming
    the population, and it was tightened in August precisely because keys like
    `span_s` used to false-pass while saying nothing about which samples went in.
    The numeric epoch range is therefore `scored_epoch_range_s`."""
    from sim.cache import require_span
    t, pos = _straight_truth()
    sc = S.score_horizons(t, pos, C.hold_forecaster(LADDER), horizons_s=LADDER,
                          stride_s=1.0, model_name="hold")
    bare = sc.as_dict()
    assert "span_s" not in bare
    assert "scored_epoch_range_s" in bare
    with pytest.raises(ValueError, match="no textual `span` field"):
        require_span("09p_test", bare)
    named = sc.as_dict(span="ULISS S2_TEST_04, subject-level holdout, "
                            "window-start anchors")
    require_span("09p_test", named)          # must not raise
    assert isinstance(named["span"], str)


def test_the_turn_rung_is_tuned_on_the_along_track_projection_only():
    """MP-R12: `tune_cv_q_accel` takes the along-track projection for the
    coordinated turn and the full 2-D acceleration for constant velocity. On a
    platform whose acceleration is mostly lateral the two differ a lot, and
    feeding CT the 2-D magnitude tunes an along-track density against motion the
    turn rate already explains."""
    dt = 0.1
    t = np.arange(0.0, 120.0, dt)
    # constant speed on a circle: ALL acceleration is cross-track
    w, r = 0.25, 8.0
    v = np.stack([-r * w * np.sin(w * t), r * w * np.cos(w * t)], axis=1)
    q_ct = C.tune_rung_q("ct", v, dt)["q_accel"]
    q_cv = C.tune_rung_q("cv", v, dt)["q_accel"]
    assert q_ct < 0.05 * q_cv, "the turn rung was tuned on cross-track motion"
    assert C.tune_rung_q("stationary", v, dt) == {}
    assert "q_jerk" in C.tune_rung_q("ca", v, dt)
    assert "sigma_accel" in C.tune_rung_q("singer", v, dt)
    # and the tuned value flows straight into the model
    f = C.classical_forecaster("ct", anchor=_fair_anchor(), dim=2,
                               model_kwargs=C.tune_rung_q("ct", v, dt))
    assert f.model.q_accel == pytest.approx(q_ct)


# ---------------------------------------------------------------------------
# MP-R15(c): where the along-track statistic's gap comes from
# ---------------------------------------------------------------------------

class _IsotropicCT(M.CoordinatedTurnModel):
    """Chapter 7's shipped form, here only so the two can be compared."""


def _ct_rung(model_cls, q):
    return C.Rung("ct", "ct", lambda dim, **kw: model_cls(**kw),
                  C.CLASSICAL_RUNGS["ct"].make_state, "sec:mm-turn",
                  extra_var={4: C.CT_OMEGA_VAR_DEFAULT},
                  default_kwargs={"q_accel": q})


def test_the_turn_models_direction_is_recomputed_not_frozen_at_the_anchor():
    """MP-R15(c), first question. `roll_out_forecast` calls `model.Q(dt, x)` with
    the CURRENT rolled-out state at every sub-step, so `u` follows the platform
    around the turn. Freezing it at the anchor would make the noise point the
    wrong way for the whole horizon."""
    m = C.AlongTrackCoordinatedTurn(q_omega=0.05, q_accel=1.0)
    x = np.array([0.0, 0.0, 2.0, 0.0, 0.6])
    blocks = []
    for _ in range(3):
        blocks.append(m.Q(0.1, x)[2:4, 2:4].copy())
        x = m.predict(x, 0.1)
    assert not np.allclose(blocks[1], blocks[0]), "u looks frozen at the anchor"
    assert np.max(np.abs(blocks[2] - blocks[0])) > np.max(
        np.abs(blocks[1] - blocks[0])), "u should keep turning with the state"


def test_the_scorer_axis_and_the_noise_axis_are_different_vectors_on_purpose():
    """MP-R15(c), second question. They are NOT the same vector and must not be
    conflated: `Q`'s `u` is the MODEL's instantaneous heading at each sub-step,
    while the scorer's along axis is the TRUTH's net displacement over the whole
    horizon, which is `sim.tracker.along_cross_track`'s convention. On a turning
    platform the two differ by most of the swept angle."""
    x = np.array([0.0, 0.0, 2.0, 0.0, 0.5])           # heading +x, turning left
    u_noise = C.AlongTrackCoordinatedTurn.along_track_unit(x)
    assert np.allclose(u_noise, [1.0, 0.0])
    m = C.AlongTrackCoordinatedTurn(q_omega=0.01, q_accel=0.5)
    fc = C.roll_out_forecast(m, x, None, horizons_s=LADDER, step_s=0.01, dim=2)
    net = fc.disp_mean_m[-1]
    u_scorer = net / np.linalg.norm(net)
    angle = np.degrees(np.arccos(np.clip(u_noise @ u_scorer, -1, 1)))
    assert angle > 20.0, "the two axes should diverge on a turning roll-out"


def test_on_a_straight_path_the_two_noise_forms_give_the_same_along_statistic():
    """MP-R15(c), the decisive control, and the one that settles whether the gap
    measured on real data is a defect.

    With zero turn rate the scorer's along axis and `Q`'s `u` COINCIDE, so the
    isotropic and along-track forms inject exactly the same along-track variance
    and must produce the SAME along-track statistic. They do, to floating point.
    Whatever separates them on a real walk is therefore the rotation of the
    roll-out, not the along-track term.
    """
    dt = 0.1
    t = np.arange(0.0, 300.0, dt)
    sp = 1.4 + 0.6 * np.sin(0.7 * t) + 0.25 * np.sin(2.3 * t)   # real error, no turn
    pos = np.stack([np.cumsum(sp) * dt, np.zeros_like(t)], axis=1)
    vel = np.gradient(pos, dt, axis=0)
    anchor = C.anchor_from_arrays(t, vel, vel_var=np.full((t.size, 2), 0.04),
                                  pos_var=np.full((t.size, 2), 1.0),
                                  label="straight control (TEST)")
    stats = {}
    for name, cls in (("iso", _IsotropicCT), ("along", C.AlongTrackCoordinatedTurn)):
        f = C.classical_forecaster(_ct_rung(cls, 15.2527), anchor=anchor, dim=2)
        sc = S.score_horizons(t, pos, f, horizons_s=LADDER, stride_s=1.0)
        stats[name] = np.array([np.nanmean(sc.along_cross_nsq(k)[0])
                                for k in range(len(LADDER))])
        cross = np.array([np.nanmean(sc.along_cross_nsq(k)[1])
                          for k in range(len(LADDER))])
        assert np.allclose(cross, 0.0, atol=1e-12), "a straight path has no cross error"
    assert np.allclose(stats["iso"], stats["along"], rtol=1e-9, atol=1e-12), (
        "the two forms disagree along-track even with the axes aligned, which "
        "WOULD be an implementation defect")


# ---------------------------------------------------------------------------
# PHASE 2: the corpus layer, the dropout evaluator and the emitted caches
# ---------------------------------------------------------------------------
import json                                                   # noqa: E402
import re                                                     # noqa: E402
from pathlib import Path                                      # noqa: E402

from prediction import corpora as CO                          # noqa: E402
from prediction import dropout as DR                          # noqa: E402
from prediction import rungs as RG                            # noqa: E402
from prediction import sidecar as SC                        # noqa: E402
from sim.cache import DATA_DIR                                # noqa: E402

_DATA = Path(DATA_DIR)


def _need(name):
    p = _DATA / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"{name} is not emitted")
    return np.load(p, allow_pickle=True)


def _scalar(z, key):
    v = z[key]
    return v.item() if getattr(v, "ndim", 1) == 0 else v


# --- the collision that would have been invisible ---------------------------

def test_a_pooled_window_set_is_refused_because_record_clocks_collide():
    """Every ULISS route and every comma2k19 segment starts its own clock at zero,
    so window start times COLLIDE across records in a pooled set -- and a head
    matches an anchor to a window BY START TIME. Pooled, it would answer from
    another record's window: the same inertial samples scored against a different
    record's future, silently, with every number still looking plausible.

    The guard is what makes that impossible, so the guard is what is tested. The
    DETECTION arm is the point: a set holding two records must RAISE."""
    class _WS:
        def __init__(self, labels, starts, window_s=1.0, fs_hz=50.0):
            self.track = np.array(labels, dtype=object)
            self.t_start_s = np.asarray(starts, float)
            self.window_s = window_s
            self.fs_hz = fs_hz

    one = _WS(["A", "A"], [0.0, 1.0])
    assert np.allclose(RG.anchors_of(one), [1.0, 2.0])
    two = _WS(["A", "B"], [0.0, 0.0])
    with pytest.raises(ValueError, match="colliding|single record"):
        RG.anchors_of(two)


# --- the gating-only packet -------------------------------------------------

def test_a_gating_only_prior_is_tested_and_then_discarded():
    """The `gate` arm changes what is ACCEPTED without changing what is BELIEVED,
    and that has to be an identity rather than an intention.

    Both arms of the check run: with `apply=False` the trajectory is bit-identical
    to a run with no hook at all AND the packets are counted; with `apply=True`
    the SAME packets move the state, which is what makes the first half
    non-vacuous."""
    t, gyr, acc, fixes, truth = _scenario(duration_s=30.0, seed=5)
    plain = _run(fixes, t, gyr, acc)

    def hook_factory(apply_flag):
        def hook(view):
            if abs(view.t - 10.0) > 1e-9:
                return ()
            z = np.asarray(view.pos, float) + np.array([25.0, -25.0, 0.0])
            return [TX.StatePrior(t=view.t, z=z, R=np.diag([4.0, 4.0, 1e6]),
                                  gate_chi2=1e9, label="probe",
                                  apply=apply_flag)]
        return hook

    gated = _run(fixes, t, gyr, acc, prior_hook=hook_factory(False))
    applied = _run(fixes, t, gyr, acc, prior_hook=hook_factory(True))

    assert np.array_equal(gated.pos, plain.pos), (
        "a gating-only packet moved the state; the gate arm would no longer be an "
        "identity with the baseline")
    assert np.array_equal(gated.P_diag, plain.P_diag)
    assert gated.prior_gated_only == 1 and gated.prior_applied == 0
    # the non-vacuous half: the same packet, applied, DOES move the state
    assert applied.prior_applied == 1 and applied.prior_gated_only == 0
    assert not np.array_equal(applied.pos, plain.pos)


# --- the lifted Chapter 8 evaluator -----------------------------------------

def test_the_lifted_dropout_evaluator_reproduces_chapter_8s_own_coast():
    """MP-R8 item 4 and protocol section 3.5: the `baseline` arm must reproduce
    `07_case_study`'s `tracker_alone_inertial_coast` at the shared placement.

    `prediction.dropout` is a SECOND implementation of that evaluator, taken
    deliberately because lifting the closure in place would edit a script its own
    provenance sidecar hashes. This test is the whole justification for that
    choice: redundant publication of one cheap quantity is only a cross-check if
    somebody actually crosses it."""
    ch8 = _DATA / "07_case_study.npz"
    if not ch8.exists():
        pytest.skip("07_case_study.npz is not on disk")
    if not (_DATA / "07_uliss_route_real.npz").exists():
        pytest.skip("the ULISS route cache is not on disk")
    z = np.load(ch8, allow_pickle=True)
    rec = CO.load_ped_record("S2_TEST_06")
    cfg = CO.ped_cfg()
    full = CO.run_tracker(rec, cfg)
    align = DR.fit_alignment(full, rec)
    run = DR.run_arm(rec, cfg, arm="baseline", t_start_s=float(z["outage_start_s"]),
                     gap_s=float(z["outage_s"]))
    got = DR.error_summaries(run, align)
    for stat in ("p50", "p90", "max"):
        want = float(z[f"tracker_alone_inertial_coast__{stat}_m"])
        assert got[f"dropout_pos_err__{stat}_m"] == pytest.approx(want, rel=0, abs=1e-9), (
            f"the lifted evaluator and Chapter 8 disagree on {stat}: "
            f"{got[f'dropout_pos_err__{stat}_m']} vs {want}")


# --- the car split and the window length ------------------------------------

def test_the_car_split_resolves_to_the_ratified_segment_counts():
    """MP-R16: 9 train / 2 validation / 6 test INSIDE the 17 homogeneous low-rate
    segments, with the 5 high-rate segments as the configuration-shift arm. The
    counts are read from the ratified artifact and from the prepared cache, never
    asserted from memory."""
    if not (_DATA / f"{CO.CAR_CACHE}.npz").exists():
        pytest.skip("the comma2k19 multi-segment cache is not on disk")
    import prediction.head as HD_
    z = CO.load_car_cache()
    split = CO.car_token_split(z, HD_.resolve_split("car"))
    assert (len(split.train), len(split.val), len(split.test)) == (9, 2, 6)
    shift = CO.car_tokens_in_group(z, "hi_rate_gyro")
    assert len(shift) == 5
    every = set(split.train) | set(split.val) | set(split.test) | set(shift)
    assert every == set(np.asarray(z["segment_tokens"], dtype=object).astype(str)), (
        "9 + 2 + 6 + 5 must account for all 22 segments, and the identity of the "
        "union is the check, not the sum")
    assert not (set(split.train) | set(split.val) | set(split.test)) & set(shift)


def test_the_window_length_is_in_samples_at_each_groups_own_rate():
    """MP-R16: never from a shared nominal. The low-rate group decimates to about
    50.10 Hz and the high-rate group to about 52.18 Hz, so one second is 50 samples
    on one and 52 on the other, and the two window sets span different durations."""
    if not (_DATA / f"{CO.CAR_CACHE}.npz").exists():
        pytest.skip("the comma2k19 multi-segment cache is not on disk")
    z = CO.load_car_cache()
    got = {}
    for group in ("lo_rate_gyro", "hi_rate_gyro"):
        tok = CO.car_tokens_in_group(z, group)[0]
        rec = CO.load_car_record(z, tok)
        ws, _ = CO.windows_for_records([rec], stride_s=1.0,
                                       frame_sign=CO.CAR_FRAME_SIGN)
        got[group] = (int(round(ws.window_s * ws.fs_hz)), float(ws.window_s))
    assert got["lo_rate_gyro"][0] == 50
    assert got["hi_rate_gyro"][0] == 52
    assert got["lo_rate_gyro"][1] != got["hi_rate_gyro"][1], (
        "the two groups must span different durations for the same sample count; "
        "if they do not, the rate is being taken from a shared nominal")


def test_the_car_timebase_irregularity_is_measured_not_assumed():
    """The prepared car cache publishes `imu_fs_hz` from the MEDIAN spacing, and on
    the low-rate group that is not the rate the samples arrive at. The window layer
    regrids because of it, so the irregularity has to be a measurement in the code
    rather than a remark in a docstring."""
    if not (_DATA / f"{CO.CAR_CACHE}.npz").exists():
        pytest.skip("the comma2k19 multi-segment cache is not on disk")
    z = CO.load_car_cache()
    lo = CO.timebase_report(CO.load_car_record(
        z, CO.car_tokens_in_group(z, "lo_rate_gyro")[0]))
    hi = CO.timebase_report(CO.load_car_record(
        z, CO.car_tokens_in_group(z, "hi_rate_gyro")[0]))
    assert lo["imu_frac_samples_short_spaced"] > 0.2
    assert hi["imu_frac_samples_short_spaced"] == pytest.approx(0.0, abs=1e-9)
    assert lo["imu_fs_effective_hz"] > lo["imu_fs_median_hz"] * 1.05, (
        "the effective and median rates must disagree on the low-rate group; if "
        "they agree the regrid in prediction.corpora is solving a problem that is "
        "no longer there and its docstring is stale")
    grid = CO.regrid_uniform(CO.load_car_record(
        z, CO.car_tokens_in_group(z, "lo_rate_gyro")[0]))["imu_t_s"]
    assert np.allclose(np.diff(grid), np.diff(grid)[0], rtol=0, atol=1e-12)


# --- the emitted caches -----------------------------------------------------

@pytest.mark.parametrize("name", ["09p_horizon", "09p_horizon_error",
                                  "09p_case_study", "09p_doublecount",
                                  "09p_predictor_cost"])
def test_every_09p_cache_carries_a_bare_str_span(name):
    """`sim.cache.require_span` demands the exact key `span` as a bare Python str
    and was tightened in August with `span_s` named as one of the two false-passers.
    Three drafted KEY blocks asked for `span_s`, so the gate is repeated here per
    cache rather than trusted once."""
    z = _need(name)
    assert "span" in z.files, f"{name} carries no `span`"
    assert "span_s" not in z.files, f"{name} carries the banned `span_s`"
    span = _scalar(z, "span")
    assert isinstance(span, str) and len(span) > 80


def test_the_horizon_cache_pairs_every_bare_rung_with_an_oracle_twin():
    """MP-R17: `oracle_` twins for every bare rung EXCEPT `hold`, which has no
    state source and therefore no diet to swap."""
    z = _need("09p_horizon")
    arms = [str(a) for a in z["arms"]]
    for corpus in ("ped", "car", "carshift"):
        bare = {a[len(corpus) + 1:] for a in arms
                if a.startswith(corpus + "_")
                and not a[len(corpus) + 1:].startswith("oracle_")}
        oracle = {a[len(corpus) + 1 + len("oracle_"):] for a in arms
                  if a.startswith(corpus + "_oracle_")}
        assert "hold" in bare and "hold" not in oracle
        assert {"stationary", "cv", "ca", "singer", "ct"} <= oracle
        assert oracle == bare - {"hold"} - {a for a in bare
                                            if a.startswith("learned_head")}
    denotes = json.loads(_scalar(z, "arm_denotes"))
    assert "hold" in denotes and "oracle twin" in denotes["hold"]


def test_the_horizon_error_cache_reads_bare_arms_only():
    """MP-R17: the tail split excludes the `oracle_` twins entirely. A tail defined
    by a truth-seeded arm's error is defined by a diet nothing deployed will eat,
    so it selects different windows and the overlap statistic would then compare
    two incomparable selections."""
    z = _need("09p_horizon_error")
    arms = [str(a) for a in z["arms"]]
    assert arms and not any("oracle_" in a for a in arms)
    for corpus in [str(c) for c in z["corpora"]]:
        assert float(z[f"{corpus}__tail_set_overlap_expected_by_chance"]) > 0
        assert np.isfinite(float(z[f"{corpus}__tail_set_overlap_enrichment_x"]))
        assert np.isfinite(float(z[f"{corpus}__tail_set_overlap_p_hypergeom"]))


def test_the_derived_cache_names_its_parent_and_its_hash():
    """One writer for the errors (MP-R10 B5). A derived cache that cannot name the
    exact bytes it was derived from is not derived, it is a second opinion."""
    z = _need("09p_horizon_error")
    parent = _DATA / f"{_scalar(z, 'source_cache')}.npz"
    assert parent.exists()
    import hashlib
    want = hashlib.sha256(parent.read_bytes()).hexdigest()
    assert _scalar(z, "source_cache_sha256") == want, (
        "09p_horizon_error was derived from a different 09p_horizon than the one on "
        "disk; re-run the derived emitter")


def test_the_two_horizon_settings_are_the_protocols_named_ones():
    """MP-R9 item 6: `sec:mp-contract` declares two REGIMES and the protocol names
    the two SETTINGS inside them. A regime is a range and a setting is a number."""
    for name in ("09p_horizon", "09p_horizon_error"):
        z = _need(name)
        assert float(_scalar(z, "h_short_s")) == 2.0
        assert float(_scalar(z, "h_long_s")) == 5.0


def test_the_case_study_separates_its_populations_by_key():
    """MP-R11 put both corpora in one cache, which sharpens the separation rule
    rather than softening it: the two domains' gaps are not the same experiment and
    the keys have to carry that, because the filename no longer does."""
    z = _need("09p_case_study")
    for corpus in ("ped", "car", "carshift"):
        for key in ("gap_s", "gap_path_m", "truth_grade", "holdout_level",
                    "n_dropouts"):
            assert f"{corpus}_{key}" in z.files, f"missing {corpus}_{key}"
    assert "gap_s" not in z.files, (
        "a shared, un-prefixed gap key is exactly how a pedestrian metre gets "
        "compared to a car metre")
    assert float(z["ped_gap_s"]) != float(z["car_gap_s"])
    assert "carshift_logging_config" in z.files
    assert "nees" not in " ".join(z.files).lower(), (
        "NEES needs exact truth and neither corpus has it (Kalman B3)")


def test_the_gate_arm_is_an_identity_with_the_baseline_in_the_cache():
    """Published, not just intended: the gating-only arm believes nothing, so its
    trajectory statistics must equal the baseline's to the bit."""
    z = _need("09p_case_study")
    for corpus in ("ped", "car", "carshift"):
        for stat in ("p50", "mean", "p90", "max"):
            a = float(z[f"{corpus}_gate__dropout_pos_err__{stat}_m"])
            b = float(z[f"{corpus}_baseline__dropout_pos_err__{stat}_m"])
            assert a == b, f"{corpus}: gate and baseline diverged on {stat}"
        assert int(z[f"{corpus}_gate__n_priors_gated_only"]) > 0, (
            "a gating-only arm that gated nothing is not measuring anything")
        assert int(z[f"{corpus}_baseline__n_priors_offered"]) == 0


def test_the_two_caches_agree_on_the_shared_pedestrian_population():
    """`09p_doublecount`'s real witness runs the SAME evaluator over the SAME
    pedestrian population as `09p_case_study`'s `ped_*`. Redundant publication of
    one cheap quantity is a deliberate cross-check, and this is the crossing."""
    a = _need("09p_case_study")
    b = _need("09p_doublecount")
    for arm in DR.ARMS:
        for stat in ("p50", "mean", "p90", "max"):
            want = float(a[f"ped_{arm}__dropout_pos_err__{stat}_m"])
            got = float(b[f"real_{arm}__pos_err__{stat}_m"])
            assert got == want, (
                f"real_{arm} and ped_{arm} disagree on {stat}: {got} vs {want}. "
                "Two caches computing one quantity two ways is the duplicate-writer "
                "defect wearing a witness prefix.")


def test_the_inflation_factor_the_arms_ran_with_is_the_one_that_prints():
    """One function, two publishers. If these diverge, an arm was run with a
    covariance the cache does not describe."""
    a = _need("09p_case_study")
    b = _need("09p_doublecount")
    assert float(a["ped_inflation_factor"]) == float(b["forecast_inflation_factor"])
    for band in DR.INFLATION_BANDWIDTHS:
        assert f"forecast_inflation_factor_L{band}" in b.files
    assert float(b["forecast_inflation_factor"]) >= 1.0, (
        "a TAPERED long-run factor below one would DEFLATE a covariance, which is "
        "the failure direction the taper exists to prevent")


def test_nees_appears_only_on_the_synthetic_witness():
    """Kalman B3: NEES needs exact truth. Neither corpus has it, so the family must
    exist under `synth_` and nowhere else."""
    z = _need("09p_doublecount")
    nees_keys = [k for k in z.files if "nees" in k.lower()]
    assert nees_keys, "the synthetic witness publishes no NEES at all"
    assert all(k.startswith("synth_") for k in nees_keys), (
        f"NEES keys outside the synthetic witness: "
        f"{[k for k in nees_keys if not k.startswith('synth_')]}")
    assert "span_real" in z.files and "span_synth" in z.files
    for arm in ("baseline", "cv", "selfcond"):
        band = z[f"synth_{arm}__nees_nominal_band"]
        assert band.shape == (2,) and band[0] < band[1]


def test_the_cost_guard_is_recorded_whether_or_not_it_fired():
    """A guard whose result is not in the artifact cannot be audited later, and
    this one is expected to fire: the classical arm is a Python loop and the head
    is a fused Torch forward pass."""
    z = _need("09p_predictor_cost")
    assert "latency_ordering_contradicts_macs" in z.files
    fired = bool(_scalar(z, "latency_ordering_contradicts_macs"))
    note = _scalar(z, "latency_ordering_guard_note")
    assert ("THE GUARD FIRED" in note) == fired, (
        "the generated note and the boolean disagree; the note is built from the "
        "boolean at the f-string so this can only fail if one of them was edited")
    for setting in ("h_short", "h_long"):
        assert f"{setting}__arm_order_by_macs" in z.files
        assert f"{setting}__arm_order_by_latency_p50" in z.files
    assert np.isnan(float(_scalar(z, "energy_j_per_forecast"))), (
        "energy stays blank with its reason in the cell (CH7-R3.6)")


def test_the_cost_cache_cross_checks_its_own_parameter_count():
    """Analytic against the framework's own, published BOTH ways and asserted equal
    in the emitter. Here the published pair is checked, so a future edit that keeps
    the assert but drops one of the numbers still fails."""
    z = _need("09p_predictor_cost")
    for setting in ("h_short", "h_long"):
        a = int(z[f"learned_head__{setting}__params_analytic_backbone"])
        b = int(z[f"learned_head__{setting}__params_backbone"])
        assert a == b
        c = int(z[f"learned_head__{setting}__params_analytic_head"])
        d = int(z[f"learned_head__{setting}__params_head"])
        assert c == d
        assert int(z[f"learned_head__{setting}__params"]) == b + d


def test_no_09p_key_states_a_conclusion():
    """A key's name must not state a conclusion: a directional word gets read
    instead of the value and survives a value that contradicts it."""
    banned = ("improvement", "better", "gain", "worse")
    for name in ("09p_horizon", "09p_horizon_error", "09p_case_study",
                 "09p_doublecount", "09p_predictor_cost"):
        p = _DATA / f"{name}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        bad = [k for k in z.files
               if any(w in k.lower() for w in banned) and "count" not in k.lower()]
        assert not bad, f"{name}: {bad}"


def test_every_09p_cache_has_a_sidecar_agreeing_with_it():
    """The sidecar must be DERIVED from the cache, not maintained beside it. This
    is the defect that bit this repo once already: a second emitter rewrote a .npz
    and left the first emitter's .prov.json claiming numbers it no longer had."""
    for name in ("09p_horizon", "09p_horizon_error", "09p_case_study",
                 "09p_doublecount", "09p_predictor_cost"):
        npz = _DATA / f"{name}.npz"
        prov = _DATA / f"{name}.prov.json"
        if not npz.exists():
            continue
        assert prov.exists(), f"{name} has no provenance sidecar"
        blob = json.loads(prov.read_text())
        z = np.load(npz, allow_pickle=True)
        assert blob["span"] == _scalar(z, "span")
        assert blob["data_source"]["kind"] in ("real", "synthetic", "mixed")
        checked = 0
        for k, v in blob.get("headline_numbers", {}).items():
            assert k in z.files, f"{name}: sidecar headline {k} has no cache key"
            # A headline is a float, a bool, a STRING (a generated finding is a
            # headline and the chapter quotes it verbatim) or a SHORT LIST (a per-axis
            # envelope, a chi-square band). Compare by TYPE: coercing every one of them
            # through float() is what made this gate fail on its own new content, and a
            # gate that cannot read what it guards is not guarding it.
            got = _scalar(z, k)
            if isinstance(v, str):
                assert str(got) == v, f"{name}: sidecar text differs on {k}"
            elif isinstance(v, bool):
                assert bool(got) == v, f"{name}: sidecar bool differs on {k}"
            elif isinstance(v, list):
                assert np.array_equal(np.asarray(got, float), np.asarray(v, float)), \
                    f"{name}: sidecar list differs on {k}"
            else:
                a, b = float(got), float(v)
                # NaN IS A PUBLISHED VALUE HERE, not a hole: a NaN crossing means
                # "coverage held across every rung swept" and a blank energy cell
                # means the rig does not exist (CH7-R3.6). Two NaNs agree.
                same = (np.isnan(a) and np.isnan(b)) or a == pytest.approx(
                    b, rel=0, abs=0.0)
                assert same, f"{name}: sidecar disagrees with its cache on {k}"
            checked += 1
        assert checked > 0, f"{name}: no headline number was checkable"


def test_the_config_and_the_code_declare_the_same_roster_and_selections():
    """Protocol section 6: nothing tunable lives in a script literal, so the YAML
    is the declaration a reader can check WITHOUT executing anything. Two homes for
    one value is one home too many, so the declaration and the code are asserted
    equal rather than maintained in parallel."""
    import prediction.head as HD_
    cfg = HD_.load_config()
    assert tuple(cfg["arms"]["integrated"]) == DR.ARMS
    assert tuple(cfg["rung_selection"]["singer_tau_ladder_s"]) == RG.SINGER_TAU_LADDER_S
    assert tuple(cfg["rung_selection"]["classical_candidates"]) == RG.CLASSICAL_CANDIDATES
    assert float(cfg["h_short_s"]) == RG.H_SHORT_S
    assert float(cfg["h_long_s"]) == RG.H_LONG_S
    assert float(cfg["rung_selection"]["classical_selected_at_horizon_s"]) == \
        C.WIRING_HORIZON_S
    assert tuple(cfg["inflation"]["bandwidths"]) == DR.INFLATION_BANDWIDTHS
    assert cfg["car"]["backbone_fallback"] == HD_.BACKBONE_CKPT_CAR
    assert cfg["car"]["checkpoint_fallback"] == HD_.HEAD_CKPT_CAR_OWN


def test_the_arm_design_names_every_cell_and_every_arm():
    """The roster is a 2x2 plus three, and `cv` is `selfcond` without the
    inflation. That is an IDENTITY of the design, so it is published rather than
    left to be rediscovered later as a coincidence."""
    cells = set(DR.ARM_DESIGN["cells"].values())
    outside = set(DR.ARM_DESIGN["outside_the_grid"])
    assert cells | outside == set(DR.ARMS)
    assert not cells & outside
    for a, b in (("cv", "selfcond"), ("naive", "pseudo")):
        assert DR.WIRING[a]["mean_source"] == DR.WIRING[b]["mean_source"]
        assert DR.WIRING[a]["inflate"] != DR.WIRING[b]["inflate"]
    assert DR.WIRING["pseudo"]["mean_source"] != DR.WIRING["selfcond"]["mean_source"]
    assert DR.WIRING["gate"]["apply"] is False
    assert all(DR.WIRING[a]["apply"] for a in DR.ARMS
               if DR.WIRING[a] is not None and a != "gate")


def test_the_frozen_tuning_is_fitted_once_and_does_not_see_a_scored_record():
    """MP-R17: each rung is tuned ONCE on the validation record and frozen. The
    leak this closes is the mirror image of the one the held-out split exists to
    prevent, so the guard is that the tuning's own record is a VALIDATION record
    and never a scored one."""
    if not (_DATA / "07_route_S1_T03_real.npz").exists():
        pytest.skip("the ULISS route caches are not on disk")
    tuning = RG.frozen_tuning("ped", fast=True)
    spec = RG.corpus_spec("ped", fast=True)
    assert tuning["validation_record_used"] in spec["val_labels"]
    assert tuning["validation_record_used"] not in spec["test_labels"]
    assert tuning["singer_tau_s"] in RG.SINGER_TAU_LADDER_S
    assert tuning["classical_rung"] in RG.CLASSICAL_CANDIDATES
    # each diet tunes on its OWN source, so the two must be allowed to differ
    assert set(tuning["bare"]) == set(tuning["oracle"]) == set(RG.TUNED_RUNGS)
    assert tuning["bare"]["cv"]["q_accel"] != tuning["oracle"]["cv"]["q_accel"]


def test_the_oracle_gap_is_published_with_its_sign_and_its_mechanism():
    """MP-R17 assumed the truth-seeded anchor FLATTERED the classical rungs. On a
    foot-mounted reference it does the opposite, because differentiating a foot's
    position gives the FOOT's velocity and not the body's travel velocity. The
    finding is generated from the run's own numbers, so it cannot contradict them."""
    z = _need("09p_horizon")
    for corpus in ("ped", "car", "carshift"):
        gap = float(z[f"{corpus}__oracle_minus_bare__cv__h2p0s__fde_p50_m"])
        finding = _scalar(z, f"{corpus}__oracle_finding")
        assert f"{gap:+.3f} m" in finding, (
            "the generated finding and the published gap disagree; the finding is "
            "built from the key at the f-string so this can only fail if one of "
            "them was edited in the artifact")
        assert float(z[f"{corpus}__anchor_speed_tracker_p50_ms"]) > 0
        assert float(z[f"{corpus}__anchor_speed_reference_p50_ms"]) > 0
    # the mechanism, on the corpus that has it: the differentiated foot reference
    # reports a median speed far below the tracker's and a far larger spread
    assert (float(z["ped__anchor_speed_reference_p50_ms"])
            < 0.7 * float(z["ped__anchor_speed_tracker_p50_ms"]))
    assert (float(z["ped__anchor_speed_reference_std_ms"])
            > 2.0 * float(z["ped__anchor_speed_tracker_std_ms"]))


def test_the_two_car_populations_never_pool():
    """`car` is a prefix of `carshift`, so a token filter written with a bare
    `startswith("car")` would sweep the configuration-shift arms into the car corpus
    and pool the two populations MP-R16 exists to keep apart.

    The trailing underscore is what prevents it, and that is load-bearing rather than
    cosmetic, so it is fixed here: the car and configuration-shift arm sets must be
    disjoint in every cache that carries both, and the naive filter must be shown to
    fail on the same data."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_09p_horizon_error", Path(__file__).resolve().parents[1] / "09p_horizon_error.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    z = _need("09p_horizon")
    src = {"arms": z["arms"]}
    car = set(mod._bare_arms_of(src, "car"))
    shift = set(mod._bare_arms_of(src, "carshift"))
    assert car and shift
    assert not car & shift, f"the two car populations pooled: {sorted(car & shift)}"
    # the DETECTION arm: the filter the underscore protects against really would pool
    naive = {a for a in [str(x) for x in z["arms"]] if a.startswith("car")}
    assert naive > car | shift, (
        "a bare startswith('car') filter no longer over-matches, so this guard is "
        "vacuous and the comment in _bare_arms_of is stale")


def test_the_case_study_and_the_horizon_cache_describe_one_car_head():
    """MP-R8's primary car arm is scored as a FORECASTER in `09p_horizon` and fed to
    a FILTER in `09p_case_study`. They must be the same checkpoint, or the two caches
    describe two models under one token."""
    a = _need("09p_horizon")
    b = _need("09p_case_study")
    for corpus in ("ped", "car", "carshift"):
        heads = json.loads(_scalar(a, f"{corpus}__head_checkpoints"))
        assert heads["learned_head"] == str(_scalar(b, f"{corpus}_head_checkpoint"))


def test_every_derived_input_hash_matches_the_cache_it_was_read_from():
    """A cache that names its input and hashes a DIFFERENT copy of it is worse than
    one that names nothing: it looks audited. `09p_case_study` and
    `09p_doublecount` both RAN their arms with an inflation factor measured from
    `09p_horizon`, so the bytes they measured it from are pinned and crossed here.

    This also catches the ordering mistake it is easy to make by hand: re-emitting
    the parent after the children leaves both children pointing at bytes that no
    longer exist."""
    import hashlib
    parent = _DATA / "09p_horizon.npz"
    if not parent.exists():
        pytest.skip("09p_horizon is not emitted")
    want = hashlib.sha256(parent.read_bytes()).hexdigest()
    # RW3-J5: after the validation re-emit the APPLIED factor's source is
    # `09p_inflation_val`, and 09p_horizon is hashed under the `__testcal` twin. Each
    # hash is checked against the cache its own `*_source_cache` key NAMES, so the
    # test holds both before and after the re-emit without special-casing either.
    pairs = (("09p_case_study", "ped_inflation_source_cache", "ped_inflation_source_sha256"),
             ("09p_case_study", "ped_inflation_testcal_source_cache",
              "ped_inflation_testcal_source_sha256"),
             ("09p_doublecount", "forecast_inflation_source_cache",
              "forecast_inflation_source_sha256"),
             ("09p_doublecount", "forecast_inflation_testcal_source_cache",
              "forecast_inflation_testcal_source_sha256"),
             ("09p_horizon_error", None, "source_cache_sha256"))
    for name, cache_key, key in pairs:
        p = _DATA / f"{name}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        if cache_key is not None and cache_key not in z.files:
            assert "testcal" in cache_key, f"{name} does not name its inflation source"
            continue                              # a pre-J5 cache has no twin
        src = parent if cache_key is None else _DATA / f"{_scalar(z, cache_key)}.npz"
        if cache_key is not None and str(_scalar(z, cache_key)) == "09p_horizon":
            src = parent
        assert key in z.files, f"{name} does not name the bytes it was derived from"
        exp = want if src == parent else hashlib.sha256(src.read_bytes()).hexdigest()
        assert _scalar(z, key) == exp, (
            f"{name}.{key} points at a different {src.name} than the one on disk; "
            "re-run the child emitters after the parent, never the other way round")


# --- MP-R18 item 8: checkpoints have no sidecar, so consumers carry their hash ---

# A checkpoint NAME, not the bare extension: these sidecars discuss "the .pt" in
# prose, and a scanner that matched every token ending in `.pt` would demand a hash
# for the words of its own explanation.
_CKPT_NAME = re.compile(r"\b[0-9A-Za-z][0-9A-Za-z_\-]*\.pt\b")


def _named_checkpoints(blob):
    """Every checkpoint FILENAME mentioned anywhere in a provenance sidecar."""
    found = set()

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(k)
                walk(v)
        elif isinstance(node, (list, tuple)):
            for v in node:
                walk(v)
        elif isinstance(node, str):
            found.update(_CKPT_NAME.findall(node))
    walk(blob)
    return found


@pytest.mark.parametrize("name", ["09p_horizon", "09p_horizon_error",
                                  "09p_case_study", "09p_doublecount",
                                  "09p_predictor_cost"])
def test_every_consuming_sidecar_hashes_the_checkpoints_it_names(name):
    """MP-R18 item 8. A trained checkpoint follows Chapter 8's convention and carries
    its metadata INSIDE the `.pt`, so it has no `.prov.json` of its own. The
    compensating discipline is that every artifact which CONSUMES one records its
    SHA256 -- because a filename is not a version, and this chapter has already had
    one file keep its name across a change that moved a published result.

    The gate is deliberately built by SCANNING the sidecar for any `*.pt` it mentions,
    rather than by checking a list of expected names: a sidecar that starts naming a
    new checkpoint and forgets to hash it then fails immediately, which is exactly the
    drift a hand-maintained list would miss."""
    npz = _DATA / f"{name}.npz"
    prov = _DATA / f"{name}.prov.json"
    if not npz.exists():
        pytest.skip(f"{name} is not emitted")
    blob = json.loads(prov.read_text())
    digests = blob.get("model", {}).get("consumed_checkpoints")
    assert digests is not None, (
        f"{name}.prov.json has no model.consumed_checkpoints block")
    named = _named_checkpoints(blob)
    missing = sorted(n for n in named if n not in digests)
    assert not missing, (
        f"{name}.prov.json names {missing} but does not hash them")
    for fname, want in digests.items():
        f = _DATA / fname
        assert f.exists(), f"{name} hashes {fname}, which is not on disk"
        assert HD.checkpoint_sha256(f) == want, (
            f"{name}.prov.json's hash of {fname} does not match the file on disk; "
            "re-emit the consumer after the checkpoint, never the other way round")
    z = np.load(npz, allow_pickle=True)
    assert "consumed_checkpoints" in z.files, (
        f"{name} carries the digests only in the sidecar; a consumer reading the "
        "cache alone could not check them")
    assert json.loads(_scalar(z, "consumed_checkpoints")) == digests


def test_the_derived_cache_declares_that_it_opens_no_checkpoint():
    """An EMPTY map is published rather than omitted, so 'this cache loads no model'
    is a stated fact and not an oversight a later reader has to guess at."""
    z = _need("09p_horizon_error")
    assert json.loads(_scalar(z, "consumed_checkpoints")) == {}
    note = _scalar(z, "consumed_checkpoints_note")
    assert note.startswith("NONE") and "source_cache_sha256" in note


def test_every_head_run_record_hashes_the_backbone_it_was_fitted_over():
    """A head is a function OF a backbone, so its run record names the backbone and
    now hashes it too. `09p_forecast_head_car_own_backbone` consumes two: the car
    backbone it sits on and the pedestrian one whose normaliser it reads."""
    import prediction.head as HD_
    expected = {HD_.HEAD_CKPT_PED: 1, HD_.HEAD_CKPT_CAR: 1,
                HD_.HEAD_CKPT_CAR_OWN: 2}
    for stem, n_consumed in expected.items():
        p = _DATA / f"{stem}.run.json"
        if not p.exists():
            pytest.skip(f"{stem} is not trained")
        rec = json.loads(p.read_text())
        digests = rec.get("consumed_checkpoints")
        assert digests, f"{stem}.run.json does not hash what it consumed"
        assert len(digests) == n_consumed, (
            f"{stem} consumed {sorted(digests)}, expected {n_consumed} checkpoints")
        assert rec["backbone_checkpoint"] in digests
        for fname, want in digests.items():
            assert HD_.checkpoint_sha256(_DATA / fname) == want, (
                f"{stem}.run.json's hash of {fname} is stale")


# --- the span is prose, and prose is where a count goes stale --------------------

@pytest.mark.parametrize("name", ["09p_horizon", "09p_horizon_error",
                                  "09p_case_study", "09p_doublecount",
                                  "09p_predictor_cost"])
def test_every_integer_in_a_span_is_accounted_for_by_the_cache(name):
    """A span says how many of a thing were scored, and NOTHING recomputes it.

    Both horizon caches shipped spans claiming 1015 / 359 / 300 dense forecasts per arm
    while their own arrays held 1000 / 329 / 275: the emitter was printing the anchors
    it OFFERED the scorer, and `score_horizons` had admitted only those whose longest
    horizon still landed inside the reference. Each file was internally plausible and
    only the cross-check catches it.

    So every standalone integer in a `span` must equal an integer-valued key of the
    SAME cache, or be declared under `span_integers_not_counts` as something that is
    not a count. Name fragments (`S2_TEST_04`, `comma2k19`) and decimals (`0.9994 s`)
    are not integers for this purpose; a gate that demanded those be declared would be
    answered by declaring everything, which is how a gate stops gating."""
    z = _need(name)
    cache = {k: z[k] for k in z.files}
    orphans = SC.check_span_integers(cache)
    assert not orphans, (
        f"{name}: the span names {orphans}, which match no key in the cache and are "
        "not declared as non-counts. Either the span is stale or the number belongs "
        "in span_integers_not_counts with a reason.")


def test_the_span_integer_gate_can_actually_fire():
    """THE DETECTION ARM. A gate whose failure path has never run is a comment."""
    honest = {"span": "42 routes scored", "n_routes": 42}
    assert SC.check_span_integers(honest) == []
    stale = {"span": "43 routes scored", "n_routes": 42}
    assert SC.check_span_integers(stale) == [43]
    declared = {"span": "43 routes scored", "n_routes": 42,
                "span_integers_not_counts": np.array([43])}
    assert SC.check_span_integers(declared) == []
    # and the two classes it must stay blind to
    assert SC.span_integers("routes S2_TEST_04 of comma2k19 at 0.9994 s") == []


@pytest.mark.parametrize("name", ["09p_horizon", "09p_horizon_error",
                                  "09p_case_study", "09p_doublecount",
                                  "09p_predictor_cost"])
def test_the_sidecar_publishes_more_than_the_median(name):
    """The agents who fill this chapter's [FILL] slots have NO SHELL: they read the
    committed sidecar and nothing else. A `headline_numbers` block holding P50 alone
    silently forces every mean, P90 and max in the chapter to come from somewhere
    other than the artifact, which is the defect this gate exists to prevent."""
    npz = _DATA / f"{name}.npz"
    if not npz.exists():
        pytest.skip(f"{name} is not emitted")
    blob = json.loads((_DATA / f"{name}.prov.json").read_text())
    hn = blob["headline_numbers"]
    assert len(hn) >= 40, f"{name}: only {len(hn)} headline numbers"
    assert blob.get("headline_definitions"), f"{name}: families are undefined"
    assert blob.get("headline_note")
    # every family definition names how many keys it covers, so a reader knows
    # whether they are quoting from one number or two hundred
    for pattern, meaning in blob["headline_definitions"].items():
        assert meaning.startswith("[") and " keys] " in meaning, pattern
    if name in ("09p_horizon", "09p_case_study"):
        # the four statistics the KEY blocks name, not just the first of them
        stats = {k.rsplit("__", 1)[-1] for k in hn}
        for want in ("mean_m", "p90_m", "max_m", "p50_m"):
            assert want in stats, f"{name}: no {want} reached the sidecar"


def test_the_bare_inflation_factor_declares_which_bandwidth_it_is():
    """An undeclared alias is a second name for one number, and the two go out of step
    the moment somebody changes the bandwidth ladder."""
    z = _need("09p_doublecount")
    alias = _scalar(z, "forecast_inflation_factor_is_alias_of")
    assert alias.startswith("forecast_inflation_factor_L")
    assert float(_scalar(z, "forecast_inflation_factor")) == float(_scalar(z, alias))
    assert int(alias.rsplit("_L", 1)[1]) == max(
        int(b) for b in np.asarray(z["forecast_inflation_bandwidths"]).tolist())
    defs = json.loads(_scalar(z, "definitions"))
    assert "ALIAS" in defs["forecast_inflation_factor"]


def test_the_cost_cache_declares_what_it_deliberately_lacks():
    """A missing key reads as an oversight unless the artifact says otherwise. A cost
    run has no holdout and no truth grade because it scores nothing."""
    z = _need("09p_predictor_cost")
    assert "holdout_level" not in z.files and "truth_grade" not in z.files
    for key in ("holdout_level_absent_by_design", "truth_grade_absent_by_design"):
        assert key in z.files, f"{key} is missing"
        assert len(_scalar(z, key)) > 80
    blob = json.loads((_DATA / "09p_predictor_cost.prov.json").read_text())
    assert set(blob["absent_by_design"]) == {"holdout_level", "truth_grade"}


# --- the WEIGHT hash, beside the file hash (simulation-expert's proposal) --------

def test_a_weight_hash_ignores_metadata_and_a_file_hash_does_not():
    """THE WHOLE POINT, demonstrated rather than asserted.

    A `.pt` pickles weights AND metadata, so writing one provenance field changes the
    file's bytes while the model is the same model. Re-save the committed head with an
    extra metadata key and the two hashes must disagree about what happened: the FILE
    hash moves, the WEIGHT hash does not."""
    import torch
    src = _DATA / "09p_forecast_head_ped.pt"
    if not src.exists():
        pytest.skip("the pedestrian head is not trained")
    import tempfile
    blob = torch.load(src, map_location="cpu", weights_only=False)
    with tempfile.TemporaryDirectory() as td:
        twin = Path(td) / "twin.pt"
        blob = dict(blob)
        blob["meta"] = dict(blob["meta"])
        blob["meta"]["a_new_provenance_field"] = "added after the fact"
        torch.save(blob, twin)
        assert HD.checkpoint_sha256(twin) != HD.checkpoint_sha256(src), (
            "the file hash did not move on a metadata rewrite, so this test is not "
            "exercising the case it exists for")
        assert HD.weight_sha256(twin) == HD.weight_sha256(src), (
            "the weight hash moved on a METADATA-ONLY rewrite; it is supposed to see "
            "the tensors and nothing else")


def test_a_weight_hash_does_move_when_a_weight_moves():
    """The other arm: a hash that never changes is not a hash. One element of one
    tensor is enough, and so is a rename, because a renamed layer is a different model
    even when the bytes coincide."""
    import torch
    src = _DATA / "09p_forecast_head_ped.pt"
    if not src.exists():
        pytest.skip("the pedestrian head is not trained")
    import tempfile
    base = HD.weight_sha256(src)
    with tempfile.TemporaryDirectory() as td:
        blob = torch.load(src, map_location="cpu", weights_only=False)
        sd = dict(blob["state_dict"])
        k = sorted(sd)[0]
        nudged = sd[k].clone()
        nudged.view(-1)[0] += 1e-6
        sd[k] = nudged
        p1 = Path(td) / "nudged.pt"
        torch.save({**blob, "state_dict": sd}, p1)
        assert HD.weight_sha256(p1) != base, "a changed weight did not change the hash"

        sd2 = dict(blob["state_dict"])
        sd2[f"renamed.{k}"] = sd2.pop(k)
        p2 = Path(td) / "renamed.pt"
        torch.save({**blob, "state_dict": sd2}, p2)
        assert HD.weight_sha256(p2) != base, (
            "a renamed parameter did not change the hash; the name is part of the "
            "model and the digest must cover it")


@pytest.mark.parametrize("name", ["09p_horizon", "09p_horizon_error",
                                  "09p_case_study", "09p_doublecount",
                                  "09p_predictor_cost"])
def test_every_sidecar_publishes_weight_hashes_beside_file_hashes(name):
    """Published separately so every existing reader of `consumed_checkpoints` keeps
    working and the new field is greppable on its own name. The two maps cover the
    same checkpoints, or one of them is stale."""
    npz = _DATA / f"{name}.npz"
    if not npz.exists():
        pytest.skip(f"{name} is not emitted")
    blob = json.loads((_DATA / f"{name}.prov.json").read_text())
    files = blob["model"]["consumed_checkpoints"]
    weights = blob["model"]["consumed_checkpoint_weights"]
    assert set(files) == set(weights), (
        f"{name}: the file-hash and weight-hash maps cover different checkpoints")
    for fname, want in weights.items():
        assert HD.weight_sha256(_DATA / fname) == want, (
            f"{name}: the published weight hash of {fname} is stale")
        assert want != files[fname], (
            "a weight hash equal to the file hash means one of them is not what it "
            "says it is")
    z = np.load(npz, allow_pickle=True)
    assert json.loads(_scalar(z, "consumed_checkpoint_weights")) == weights


def test_the_head_run_records_hash_the_weights_they_were_fitted_over():
    """A head is a function of a backbone's WEIGHTS, not of its file's metadata."""
    import prediction.head as HD_
    for stem in (HD_.HEAD_CKPT_PED, HD_.HEAD_CKPT_CAR, HD_.HEAD_CKPT_CAR_OWN):
        p = _DATA / f"{stem}.run.json"
        if not p.exists():
            pytest.skip(f"{stem} is not trained")
        rec = json.loads(p.read_text())
        weights = rec.get("consumed_checkpoint_weights")
        assert weights, f"{stem}.run.json does not hash the weights it consumed"
        assert set(weights) == set(rec["consumed_checkpoints"])
        for fname, want in weights.items():
            assert HD_.weight_sha256(_DATA / fname) == want, (
                f"{stem}.run.json's weight hash of {fname} is stale")


# --------------------------------------------------------------------------
# RW2-R7: comma2k19 fix time is corrected ONCE, in the loader, and disclosed
# --------------------------------------------------------------------------

def test_car_fixes_use_the_loader_corrected_time_and_are_not_shifted_again():
    """The loader stamps each fix at arrival - GNSS_FIX_LATENCY_S and keeps the
    arrival stamp. A `Record` must carry exactly `gnss_t_s`: equal to it, and
    therefore one latency EARLIER than arrival, never two."""
    if not (_DATA / f"{CO.CAR_CACHE}.npz").exists():
        pytest.skip("the comma2k19 multi-segment cache is not on disk")
    from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_S
    z = CO.load_car_cache()
    for tok in np.asarray(z["segment_tokens"], dtype=object).astype(str):
        t_fix = np.asarray(z[f"{tok}__gnss_t_s"], float)
        t_arr = np.asarray(z[f"{tok}__gnss_t_arrival_s"], float)
        np.testing.assert_allclose(t_arr - t_fix, GNSS_FIX_LATENCY_S, atol=1e-9)
        rec = CO.load_car_record(z, tok)
        np.testing.assert_array_equal(np.array([f.t for f in rec.fixes]), t_fix)


def test_a_car_cache_without_the_fix_latency_is_refused(tmp_path, monkeypatch):
    """A pre-RW2-R7 cache has arrival-stamped fixes and no `gnss_fix_latency_s`.
    Loading it would silently re-score every tracker-fed car arm on the old time
    axis, so it must raise; so must a cache built with a different constant."""
    monkeypatch.setattr(CO, "DATA_DIR", str(tmp_path))
    np.savez(tmp_path / f"{CO.CAR_CACHE}.npz", segment_tokens=np.array(["a"]))
    with pytest.raises(RuntimeError, match="predates RW2-R7"):
        CO.load_car_cache()
    np.savez(tmp_path / f"{CO.CAR_CACHE}.npz", segment_tokens=np.array(["a"]),
             gnss_fix_latency_s=np.float64(0.172))
    with pytest.raises(RuntimeError, match="one of them is stale"):
        CO.load_car_cache()


@pytest.mark.parametrize("artifact", [
    "09p_horizon.prov.json", "09p_horizon_fast.prov.json",
    "09p_horizon_error.prov.json", "09p_horizon_error_fast.prov.json",
    "09p_case_study.prov.json", "09p_case_study_fast.prov.json",
    "09p_forecast_head_car.run.json", "09p_forecast_head_car_fast.run.json",
    "09p_forecast_head_car_own_backbone.run.json",
    "09p_forecast_head_car_own_backbone_fast.run.json"])
def test_every_car_consuming_sidecar_quotes_the_loader_fix_latency_note(artifact):
    """RW2-R7: every artifact that renders a car number discloses the fix-time
    correction in the loader's own words, with the constant the cache applied."""
    import json
    from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_NOTE, GNSS_FIX_LATENCY_S
    path = _DATA / artifact
    if not path.exists():
        pytest.skip(f"{artifact} is not on disk")
    block = json.loads(path.read_text()).get("gnss_fix_time")
    assert block is not None, f"{artifact} has no gnss_fix_time block"
    assert block["gnss_fix_latency_note"] == GNSS_FIX_LATENCY_NOTE
    assert block["gnss_fix_latency_s"] == GNSS_FIX_LATENCY_S
