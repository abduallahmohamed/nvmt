"""Heading uncertainty is rotation about the VERTICAL, not the sensor's z axis (found
2026-12-15: five scripts read `P_diag[8]` as heading)."""
import importlib.util
import json
import re
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest

from sim import heading as H
from sim import tracker as T

CODE = Path(__file__).resolve().parents[1]
DATA = CODE.parent / "figures" / "data"


def _quat(axis, deg):
    a = np.radians(deg) / 2
    return np.r_[np.cos(a), np.sin(a) * np.asarray(axis, float)]


def _cov(seed=3):
    A = np.random.default_rng(seed).normal(size=(3, 3))
    return A @ A.T + np.diag([0.1, 0.2, 0.3])


def test_level_attitude_gives_the_body_z_variance_at_any_yaw():
    P = _cov()
    for yaw in (0.0, 73.0, -140.0):
        assert H.heading_variance(P, _quat([0, 0, 1], yaw)) == pytest.approx(P[2, 2], rel=1e-12)


def test_a_sensor_on_its_side_gives_the_variance_of_the_axis_that_is_vertical():
    P = _cov()
    assert abs(P[0, 0] - P[2, 2]) > 0.1 and abs(P[1, 1] - P[2, 2]) > 0.1   # can fail
    assert H.heading_variance(P, _quat([0, 1, 0], 90)) == pytest.approx(P[0, 0], rel=1e-12)
    assert H.heading_variance(P, _quat([1, 0, 0], 90)) == pytest.approx(P[1, 1], rel=1e-12)


def test_oblique_attitude_matches_monte_carlo_through_the_filters_own_error_chart():
    """Independent of the formula: perturb q by q <- q (x) dq and read the yaw rotation."""
    P, q = 1e-6 * _cov(), T.qnorm(T.qmul(_quat([0, 0, 1], 40), _quat([0.6, 0.8, 0], 65)))
    R, rng = T.rotmat(q), np.random.default_rng(0)
    z = []
    for d in rng.multivariate_normal(np.zeros(3), P, 20000):
        dR = T.rotmat(T.qnorm(T.qmul(q, np.r_[1.0, 0.5 * d]))) @ R.T
        z.append(0.5 * (dR[1, 0] - dR[0, 1]))
    assert np.var(z) == pytest.approx(H.heading_variance(P, q), rel=0.04)


def test_logging_heading_leaves_every_parent_output_bit_identical():
    t, gyr, acc, fixes, _ = T.simulate_tracker_scenario(duration_s=30.0, seed=7)
    kw = dict(q0=T.init_attitude_ned(acc[0]), p0=fixes[0].pos_ned, v0=fixes[0].vel_ned,
              retain_pv_covariance=True)
    a = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw)
    b = H.HeadingLoggingEKF().run(t, gyr, acc, fixes, **kw)
    for f in fields(T.TrackResult):
        np.testing.assert_array_equal(getattr(a, f.name), getattr(b, f.name), err_msg=f.name)
    assert b.head_var.shape == t.shape
    # same epoch as P_diag: near level, the two agree; they are not the same array
    level = np.array([T.rotmat(q)[2, 2] for q in b.quat]) > np.cos(np.radians(2.0))
    assert level.sum() > 20
    np.testing.assert_allclose(b.head_var[level], b.P_diag[level, 8], rtol=0.05)
    with pytest.raises(NotImplementedError):
        H.HeadingLoggingEKF().run(t, gyr, acc, fixes, **kw, increments=[object()])


def test_smoother_attitude_block_is_the_one_its_diagonal_came_from():
    from sim import smoother as SM
    from sim.tight import TightlyCoupledEKF
    t, gyr, acc, fixes, _ = T.simulate_tracker_scenario(duration_s=6.0, seed=7)
    cfg = TightlyCoupledEKF(sequential=False, gate_chi2_1dof=None)
    out = SM.FixedLagSmoother(cfg=cfg, window_s=None).run(
        t, gyr, acc, [], q0=T.init_attitude_ned(acc[0]), p0=fixes[0].pos_ned,
        v0=fixes[0].vel_ned, P0=cfg.P0(), fixes=fixes)
    assert out.sm_P_att.shape == (len(out.sm_t), 3, 3)
    np.testing.assert_array_equal(np.diagonal(out.sm_P_att, axis1=1, axis2=2),
                                  out.sm_P_diag[:, 6:9])


def test_the_substitution_is_undone_even_after_an_error():
    original = T.LooselyCoupledEKF
    with pytest.raises(RuntimeError):
        with H.heading_logged():
            assert T.LooselyCoupledEKF is H.HeadingLoggingEKF
            raise RuntimeError
    assert T.LooselyCoupledEKF is original


def test_walk_and_turning_detectors_on_the_two_pedestrian_records():
    got = {}
    for name in ("06_uliss_track_real", "07_uliss_route_real"):
        z = np.load(DATA / f"{name}.npz", allow_pickle=True)
        w0, w1 = H.walk_interval_s(z["foot_t_s"], np.stack([z["foot_x_m"], z["foot_y_m"]], 1))
        got[name] = (w0, w1, *H.fast_turning_interval_s(z["imu_t_s"], z["imu_gyro_rads"], w0))
    w0, w1, a, b, total = got["06_uliss_track_real"]
    assert 115 < w0 < 118 and 335 < w1 < 341 and 13 < a < 15 and 49 < b < 52 and 30 < total < 37
    w0, _, a, _, total = got["07_uliss_route_real"]
    assert 44 < w0 < 46 and np.isnan(a) and total == 0.0        # the negative control


def test_one_shuffled_foot_is_not_a_walk():
    t = np.arange(0, 60, 0.1)
    x = np.where(t > 10, 0.05, 0.0) + np.clip(t - 40, 0, None)
    w0, _ = H.walk_interval_s(t, np.stack([x, 0 * x], 1))
    assert w0 == pytest.approx(40.0, abs=0.2)


def test_published_sweep_uses_the_vertical_and_does_not_score_an_undefined_seed():
    """Re-running the pinned 10_init_sweep.py alone would silently undo the correction."""
    for suffix in ("", "_fast"):
        z = np.load(DATA / f"10_init_sweep{suffix}.npz", allow_pickle=True)
        assert "vertical" in str(z["heading_sigma_basis"]), suffix
        assert np.isnan(z["real_S1_TEST_01__seed_heading_error_deg"])
        assert str(z["real_S1_TEST_01__seed_heading_error_status"]).startswith("not defined")
        assert float(z["real_S1_TEST_01__first_moving_t_s"]) > 115


# Scripts allowed to index the attitude diagonal at 8, with the reason.
_BODY_Z_READERS = {
    "ch10/10_init_sweep.py": "hash-pinned; corrected by 10_init_sweep_heading.py",
    "ch10/10_init_sweep_heading.py": "writes the substitute column",
    "sim/heading.py": "documents the trap",
}


def test_no_other_script_reads_the_body_z_variance_as_heading():
    pat = re.compile(r"P_diag\s*\[[^\]]*\b8\s*\]")
    bad = []
    for p in CODE.rglob("*.py"):
        rel = p.relative_to(CODE).as_posix()
        if rel.startswith(("tests/", "build/")) or rel in _BODY_Z_READERS:   # build/: copies left by pip install
            continue
        for i, line in enumerate(p.read_text().splitlines(), 1):
            if pat.search(line.split("#")[0]):
                bad.append(f"{rel}:{i}")
    assert not bad, f"P_diag[8] is the sensor's z axis, not heading; use sim.heading: {bad}"
