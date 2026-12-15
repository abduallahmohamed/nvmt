"""sim.baro: barometric height aiding for the Ch6 tracker (16th state = datum bias)."""
import hashlib
from pathlib import Path

import numpy as np
import pytest

from sim import baro as B
from sim import tracker as T

CODE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def scenario():
    t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=40.0, seed=20260714)
    q0 = T.init_attitude_ned(acc[0])
    return t, gyr, acc, fixes, tr, dict(q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)


def test_isa_round_trip_and_slope():
    h = np.array([-50.0, 0.0, 40.0, 1500.0])
    assert np.allclose(B.pressure_to_height_m(B.height_to_pressure_pa(h)), h, atol=1e-9)
    # ~8.3 m per hPa near sea level; slope is negative and matches a finite difference
    s = B.dh_dp_m_per_pa(101325.0)
    fd = (B.pressure_to_height_m(101325.5) - B.pressure_to_height_m(101324.5)) / 1.0
    assert -0.09 < s < -0.08 and abs(s - fd) < 1e-8


def test_default_path_is_the_parent(scenario):
    """baro=None never runs the copied loop: the 15-state result, bit for bit."""
    t, gyr, acc, fixes, _, kw = scenario
    r15 = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw)
    rb = B.BaroAidedEKF().run(t, gyr, acc, fixes, **kw)
    for k in ("pos", "vel", "quat", "bias_g", "bias_a", "P_diag", "nis", "fix_innov", "fix_S"):
        assert np.array_equal(getattr(r15, k), getattr(rb, k)), k


def test_copied_loop_matches_parent_without_measurements(scenario):
    """GUARD for the copied 16-state loop: fed zero barometer samples it must reproduce
    the parent exactly. If sim.tracker's loop changes and this copy does not, this fails."""
    t, gyr, acc, fixes, _, kw = scenario
    r15 = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw)
    empty = B.BaroMeasurements(t=np.zeros(0), h_m=np.zeros(0), sigma_m=np.zeros(0))
    r16 = B.BaroAidedEKF().run(t, gyr, acc, fixes, **kw, baro=empty)
    for k in ("pos", "vel", "quat", "bias_g", "bias_a", "nis", "fix_innov", "fix_S"):
        assert np.array_equal(getattr(r15, k), getattr(r16, k)), k
    assert np.array_equal(r15.P_diag, r16.P_diag[:, :15])


def test_baro_update_sign_and_bias(scenario):
    """A constant 10 m datum offset is absorbed by b_p, not by the height; the NED sign
    (h = -p_D) is right because the vertical error shrinks rather than doubling."""
    t, gyr, acc, fixes, tr, kw = scenario
    tb = t[::4]; h_true = -tr["pos"][::4, 2]
    rng = np.random.default_rng(3)
    meas = B.BaroMeasurements(t=tb, h_m=h_true + 10.0 + rng.normal(0, 0.25, len(tb)),
                              sigma_m=np.full(len(tb), 0.25))
    ekf = B.BaroAidedEKF(baro_bias_rw_m=1e-3, P0_baro_bias=200.0)
    r = ekf.run(t, gyr, acc, fixes, **kw, baro=meas, bp0=0.0)
    assert abs(r.b_p[-1] - 10.0) < 1.5
    late = t > 30
    assert np.sqrt(np.mean(r.P_diag[late, 2])) < np.sqrt(np.mean(
        T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw).P_diag[late, 2]))
    assert len(r.baro_t) == len(tb) and not r.baro_rejected.any()


def test_increments_refused_with_baro(scenario):
    t, gyr, acc, fixes, _, kw = scenario
    meas = B.BaroMeasurements(t=t[:1], h_m=np.zeros(1), sigma_m=np.ones(1))
    with pytest.raises(NotImplementedError):
        B.BaroAidedEKF().run(t, gyr, acc, fixes, **kw, baro=meas, increments=[object()])


def test_pinned_tracker_untouched():
    """sim/tracker.py is hash-pinned by the Ch12/Ch13 manifests; baro must not edit it."""
    src = (CODE / "sim" / "tracker.py").read_text()
    assert "baro" not in src.lower()


def test_uliss_scorer_copy_matches_pinned_evaluator():
    """GUARD for the copied scoring half of `evaluate_uliss_route` (see sim.baro)."""
    data = CODE.parent / "figures" / "data" / "06_uliss_track_real.npz"
    if not data.exists():
        pytest.skip("06_uliss_track_real.npz not present")
    z = np.load(data, allow_pickle=True)
    foot_xy = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    r = T.evaluate_uliss_route(z["imu_t_s"], z["imu_accel_ms2"], z["imu_gyro_rads"],
                               z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_pos_std_m"],
                               z["gnss_vel_ned_ms"], z["gnss_vel_std_ms"], z["foot_t_s"], foot_xy)
    s = B.score_uliss_horizontal(r["res"], z["imu_t_s"], z["foot_t_s"], foot_xy)
    assert (s["p50"], s["p90"], s["p99"]) == (r["p50"], r["p90"], r["p99"])
    assert np.array_equal(s["perr"], r["perr"])


def test_diagnostic_gain_mask_all_false_is_no_barometer(scenario):
    """An all-False baro gain mask must leave the filter as the 15-state parent: K = 0, so
    no state moves. Not BIT-identical: the Joseph path re-symmetrizes P after each baro
    sample, and F P F^T is only symmetric to round-off, so bits differ at ~1e-12."""
    t, gyr, acc, fixes, tr, kw = scenario
    tb = t[::4]
    meas = B.BaroMeasurements(t=tb, h_m=-tr["pos"][::4, 2] + 3.0, sigma_m=np.full(len(tb), 0.4))
    r15 = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw)
    rm = B.BaroAidedEKF(baro_gain_mask=np.zeros(B.N_STATE, bool)).run(t, gyr, acc, fixes, **kw, baro=meas)
    for k in ("pos", "vel", "quat", "bias_g", "bias_a"):
        assert np.allclose(getattr(r15, k), getattr(rm, k), rtol=0, atol=1e-9), k
    assert np.all(rm.b_p == 0.0)
