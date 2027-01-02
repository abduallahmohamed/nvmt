"""`09p_system_outage` scaffolding (protocol A2 §13 items 5, 6, 8, 11; §6.4 tests).

Phase 1 ships the roster, the increment builders, the dense grid, the end-user
metrics and the jitter metric behind its flag. Nothing here runs the experiment.
What runs:

* the roster/wiring pin (§6.4 test 1);
* `coast` IS `09p_case_study` `baseline` at 3 placements to 1e-9 (§6.4 test 2);
* `system_ch8cal` IS `07_case_study`'s recalibrated arm at S2_TEST_06 [120, 180] to
  1e-6 (§6.4 test 3);
* the `system` arm applies the VALIDATION factor, never the test one;
* unit tests of every implemented metric on hand-built inputs.

§12 was SIGNED (A3 §14); the former strict xfails are real tests, plus A3's t1-t5.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
from sim.cache import DATA_DIR                               # noqa: E402
from prediction import scoring_outage as SO                  # noqa: E402
from prediction import system_arms as SA                     # noqa: E402

_DATA = Path(DATA_DIR)
# Pinned from protocol A2 §11.2 on 2026-11-13. Changing an arm changes this hash, and
# the protocol must be amended first (§6.4 test 1).
ROSTER_SHA256 = "db35d7467f12466d3605f2cda3b50f435b20b246487a7de444866c6d54192b64"   # re-pinned 2026-11-13 after A3 §14 labels


# --------------------------------------------------------------------------
# roster
# --------------------------------------------------------------------------

def test_the_roster_and_wiring_are_the_protocol_pinned_values():
    assert SA.roster_hash() == ROSTER_SHA256
    assert SA.SYSTEM_ARMS[:2] == ("coast", "system")
    assert set(SA.STUB_ARMS) == {"system_route", "system_route_osm"}      # RW3-R10
    assert SA.WIRING_SYS["system_pseudo"]["label"] == "naive (onset-only)"   # A3 fix 6
    assert SA.WIRING_SYS["system_r4"]["label"] == "phone in car"           # J3
    assert SA.WIRING_SYS["system_pseudo_rx_naive"]["label"] == "naive re-issue"  # K1
    assert SA.WIRING_SYS["oracle_route"]["corpora"] == ("ped", "car")       # J4
    assert "ped" not in SA.WIRING_SYS["system_route"]["corpora"]            # J4


@pytest.mark.parametrize("arm", sorted(SA.STUB_ARMS))
def test_stub_arms_refuse_to_run(arm):
    with pytest.raises(NotImplementedError):
        SA.run_system_arm(None, {"gate_chi2": 100.0}, arm=arm, corpus="car",
                          t_start_s=0.0, gap_s=10.0, streams={})


def test_gap_tags_and_key_grammar():
    assert SA.gap_tag(60) == "g60p0s" and SA.gap_tag(2.5) == "g02p5s"
    assert SA.key("ped", "system", 60, "err_end", "p90_m") == \
        "ped_system__g60p0s__err_end__p90_m"
    assert SA.key("car", "coast", 10, "err_end_along", "p50_m", stratum="straight") == \
        "car_coast__g10p0s__straight__err_end_along__p50_m"
    with pytest.raises(KeyError):
        SA.key("ped", "not_an_arm", 60, "err_end", "p50_m")


def test_nonoverlap_subset_is_disjoint_and_greedy():
    starts = [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0, 105.0, 120.0]
    idx = SA.nonoverlap_subset(starts, gap_s=30.0, recovery_s=30.0)
    assert idx == [0, 4, 8]


def test_dense_grid_matches_the_protocol_rule():
    from prediction import corpora as CO
    if not (_DATA / "07_route_S2_T04_real.npz").exists():
        pytest.skip("ULISS route caches not built")
    rec = CO.load_ped_record("S2_TEST_04")
    lo, hi = rec.overlap_s()
    g = SA.dense_grid(rec, "ped", 60.0)
    assert g[0] == pytest.approx(lo + 30.0)
    assert g[-1] <= hi - 60.0 - 30.0 + 1e-9 and g[-1] + 15.0 > hi - 60.0 - 30.0
    assert np.allclose(np.diff(g), 15.0)


# --------------------------------------------------------------------------
# arms that must not change (§6.4 tests 2, 3)
# --------------------------------------------------------------------------

def test_coast_is_09p_case_study_baseline_at_three_placements():
    from prediction import corpora as CO
    from prediction import dropout as DR
    p = _DATA / "09p_case_study.npz"
    if not p.exists():
        pytest.skip("09p_case_study not built")
    z = np.load(p, allow_pickle=True)
    recs = np.asarray(z["ped_placement_record"]).astype(str)
    starts = np.asarray(z["ped_placement_start_s"], float)
    want = np.asarray(z["ped_baseline__err_at_gap_end_m__per_placement"], float)
    gap = float(z["ped_gap_s"])
    cfg = CO.ped_cfg()
    for i in (0, 9, 20):                 # three records' worth of spread
        rec = CO.load_ped_record(recs[i])
        align = DR.fit_alignment(CO.run_tracker(rec, cfg), rec)
        run = SA.run_system_arm(rec, cfg, arm="coast", corpus="ped",
                                t_start_s=starts[i], gap_s=gap, streams={})
        got = DR.consistency(DR.ArmRun(arm="coast", res=run.res, hook=None,
                                       gap_s=run.gap_s, rungs=(), fixes_masked=0),
                             align)["err_at_gap_end_m"]
        assert got == pytest.approx(want[i], abs=1e-9), (i, recs[i])


def test_system_ch8cal_reproduces_07_case_study_recal_arm():
    """The lifted increment builder + the Ch9 record + the Ch9 tracker call reproduce
    Chapter 8's printed recalibrated arm (test factor) on its own route and outage."""
    pytest.importorskip("torch")
    from prediction import corpora as CO
    from prediction import increments as INC
    from sim import learned_motion as L
    p = _DATA / "07_case_study.npz"
    if not p.exists():
        pytest.skip("07_case_study not built")
    z = np.load(p, allow_pickle=True)
    t0, gap = float(z["outage_start_s"]), float(z["outage_s"])
    if np.isclose(float(z["overconfidence_factor"]), INC.recal_factor(source="val")):
        pytest.skip("07_case_study has been promoted to the val factor")
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model, norm, _ = L.load_checkpoint(_DATA / "07_motion_model.pt", device=dev,
                                       forbid_tracks=("S2_TEST_06",))
    lw = INC.LearnedWindows("S2_TEST_06", model, norm, dev)
    streams = {"learned_test": INC.learned_increments(lw, t0, t0 + gap,
                                                      INC.recal_factor(source="test"))}
    rec = CO.load_ped_record("S2_TEST_06")
    run = SA.run_system_arm(rec, CO.ped_cfg(), arm="system_ch8cal", corpus="ped",
                            t_start_s=t0, gap_s=gap, streams=streams)
    # 07_case_study's own evaluator: alignment fixed on the full-fix run
    from prediction import dropout as DR
    from sim import metrics as M
    align = DR.fit_alignment(CO.run_tracker(rec, CO.ped_cfg()), rec)
    s = M.summarize(align.errors(run.res, t0, t0 + gap))
    for st, got in (("p50_m", s.p50), ("p90_m", s.p90), ("max_m", s.max)):
        assert got == pytest.approx(float(z[f"plus_learned_recalibrated_sigma__{st}"]),
                                    abs=1e-6), st


def test_the_system_arm_applies_the_validation_factor():
    from prediction import increments as INC
    if not (_DATA / "07_recal_val.npz").exists():
        pytest.skip("07_recal_val not emitted")
    assert INC.recal_factor() == float(np.load(_DATA / "07_recal_val.npz")
                                       ["overconfidence_factor_val"])
    assert SA.increments_stream_for("system", "ped") == "learned_val"
    assert SA.increments_stream_for("system_ch8cal", "ped") == "learned_test"
    assert SA.increments_stream_for("system", "car") == "can"


# --------------------------------------------------------------------------
# metrics on hand-built inputs
# --------------------------------------------------------------------------

def test_err_components_split_in_quadrature():
    r = SO.err_components([3.0, 4.0], [0.0, 0.0], 0.0)
    assert r["err_end"] == 5.0 and r["err_end_along"] == 3.0 and r["err_end_cross"] == 4.0
    r = SO.err_components([0.0, 2.0], [0.0, 0.0], np.pi / 2)
    assert r["err_end_along"] == pytest.approx(2.0) and r["err_end_cross"] == pytest.approx(0.0)


def test_t_recover_and_censoring():
    t = np.arange(0.0, 31.0)
    err = np.r_[np.full(5, 20.0), np.full(26, 2.0)]
    r95 = np.full(31, 3.0)
    assert SO.t_recover(t, err, r95, 0.0, 30.0, 5.0) == {"t_recover_s": 5.0, "censored": False}
    err2 = err.copy(); err2[20] = 9.0           # a later excursion restarts the clock
    assert SO.t_recover(t, err2, r95, 0.0, 30.0, 5.0)["t_recover_s"] == 21.0
    c = SO.t_recover(t, np.full(31, 9.0), r95, 0.0, 30.0, 5.0)
    assert c == {"t_recover_s": 30.0, "censored": True}


def test_jump_reads_the_first_accepted_fix():
    ft = np.array([9.0, 10.2, 10.4, 11.0, 13.0])
    rej = np.array([False, True, False, False, False])
    d = np.array([[9, 9, 0], [50, 0, 0], [3, 4, 0], [1, 0, 0], [7, 7, 0]], float)
    j = SO.jump(ft, rej, d, 10.0)
    assert j["jump"] == 5.0 and j["jump_2s"] == pytest.approx(np.hypot(4, 4))


def test_tier_curve_is_monotone_and_hold_is_peak_below_r():
    peaks = [1.0, 5.0, 50.0]
    c = SO.tier_hold_curve(peaks)
    assert np.all(np.diff(c) >= 0) and c[0] == 0.0 and c[-1] == 1.0
    assert SO.tier_hold([1.0, 2.0], 2.0) and not SO.tier_hold([1.0, 2.1], 2.0)


def test_confident_wrong_and_counterfactual_gate():
    m = np.zeros((2, 2)); S = np.stack([np.eye(2), np.eye(2)])
    ref = np.array([[1.0, 0.0], [4.0, 0.0]])          # d2 = 1, 16
    assert SO.confident_wrong_frac(m, S, ref) == 0.5
    assert SO.gate_reject_counterfactual_frac([1.0, 14.0, 100.0]) == pytest.approx(2 / 3)


def test_record_bootstrap_resamples_records_with_the_fixed_seed():
    d = {"S2_TEST_04": [-1.0, -2.0], "S2_TEST_05": [-0.5], "S2_TEST_06": [1.0, -3.0]}
    a = SO.record_bootstrap_ci(d, B=500)
    b = SO.record_bootstrap_ci(d, B=500)
    assert a == b and a["units"] == list(d) and a["seed"] == 20261113
    assert a["n_distinct_multisets"] == 10                       # §7: 3 records
    assert a["lo"] <= a["point"] <= a["hi"]


def test_sign_test_and_agreement():
    assert SO.sign_test_two_sided([-1] * 5)["p"] == pytest.approx(0.0625)   # §7
    assert SO.sign_test_two_sided([-1] * 6)["p"] == pytest.approx(0.03125)
    v = SO.sign_agreement({"a": -1.0, "b": -0.2, "c": -3.0})
    assert v["all_agree"] and v["k_pays"] == 3 and v["direction"] == "pays"
    assert SO.sign_agreement({"a": -1.0, "b": 0.2})["direction"] == "mixed"


def test_strata_follow_the_protocol_thresholds():
    assert SO.stratum(50.0, "ped") == "turn" and SO.stratum(10.0, "car") == "straight"
    assert SO.stratum(30.0, "car") == "curve" and SO.stratum(30.0, "ped") is None


def test_jitter_is_off_by_default_and_both_units_when_on():
    assert SO.JITTER is False
    assert SO.jitter_keys("ped_system__g60p0s", [1.0], [1.0]) == {}
    on = SO.jitter_keys("ped_system__g60p0s", [1.0, 3.0], [2.0], enabled=True)
    assert on["ped_system__g60p0s__fc_revision_h2to1__p50_m"] == 2.0
    assert on["ped_system__g60p0s__fc_revision_h2to1_per_s__p50_mps"] == 2.0   # RW3-R8
    assert on["ped_system__g60p0s__disp_step__n"] == 1
    assert not any("h1to0p5" in k for k in on)


def test_fc_revision_pairs_forecasts_of_one_target():
    t = [0.0, 0.0, 1.0, 1.0]
    h = [2.0, 1.0, 2.0, 1.0]
    m = [[2.0, 0.0], [1.0, 0.0], [3.0, 0.0], [2.5, 0.0]]   # m_0(2)=2 vs m_1(1)=2.5
    assert np.allclose(SO.fc_revision_m(t, h, m, h_from=2.0, h_to=1.0, dt_s=1.0), [0.5])


# --------------------------------------------------------------------------
# §12 SIGNED (A3 §14): the former xfails, now real, plus t1-t5
# --------------------------------------------------------------------------

from prediction import tracker_sys as TS                       # noqa: E402


def test_ci_update_reduces_to_the_kf_update_at_omega_one():
    P = np.diag([4.0, 4.0]); H = np.eye(2); R = np.eye(2); x = np.zeros(2)
    z = np.array([1.0, 0.0])
    xc, Pc, w, _ = TS.ci_update(x, P, z, H, R, omega=1.0)
    K = P @ np.linalg.inv(P + R)
    assert w == 1.0 and np.allclose(xc, K @ z) and np.allclose(Pc, (np.eye(2) - K) @ P)


def test_ci_omega_minimises_the_posterior_determinant():
    P = np.diag([9.0, 1.0]); R = np.diag([1.0, 9.0])
    w = TS.ci_omega(P, R)
    f = lambda u: np.linalg.det(np.linalg.inv(u * np.linalg.inv(P) + (1 - u) * np.linalg.inv(R)))
    grid = np.linspace(0.05, 0.95, 901)
    assert f(w) <= min(f(u) for u in grid) + 1e-9 and 0.05 <= w <= 0.95


def test_scalar_cross_track_update_matches_2d_with_infinite_along_variance():
    P = np.diag([4.0, 9.0]); x = np.zeros(2)
    n = np.array([0.0, 1.0])
    xs, Ps = TS.scalar_cross_track_update(x, P, np.array([0.0, 1.0]), n, 0.5)
    R = np.diag([1e18, 0.25])
    K = P @ np.linalg.inv(P + R)
    assert np.allclose(xs, K @ np.array([0.0, 1.0]), atol=1e-9)
    assert np.allclose(Ps, (np.eye(2) - K) @ P, atol=1e-9)


def test_t1_consider_with_zero_sigma_b_is_the_plain_rank1_update():
    rng = np.random.default_rng(1)
    A = rng.normal(size=(15, 15)); P = A @ A.T + 15 * np.eye(15)
    h = np.zeros(15); h[0], h[1] = 0.6, 0.8
    dx1, P1, pxb1, _, _ = TS.consider_scalar_update(P, np.zeros(15), h, 0.7, 0.5, 0.0)
    S = h @ P @ h + 0.25
    K = P @ h / S
    assert np.allclose(dx1, K * 0.7, atol=1e-12)
    assert np.allclose(P1, P - np.outer(P @ h, P @ h) / S, atol=1e-12)
    assert np.allclose(pxb1, 0.0, atol=1e-12)


def test_consider_bias_is_not_averaged_away():
    """Repeated identical route packets: with sigma_b > 0 the posterior variance along
    the normal floors near sigma_b^2; without it, it collapses (K3's point)."""
    P = np.diag([100.0, 100.0]); h = np.array([0.0, 1.0])
    Pc, Pn, pxb = P.copy(), P.copy(), np.zeros(2)
    for _ in range(200):
        _, Pc, pxb, _, _ = TS.consider_scalar_update(Pc, pxb, h, 0.0, 0.3, 2.0)
        _, Pn, _, _, _ = TS.consider_scalar_update(Pn, np.zeros(2), h, 0.0, 0.3, 0.0)
    # Schmidt: P is the full error covariance; along the normal it floors at the
    # bias variance (the common offset cannot be averaged out), P_xb -> -sigma_b^2.
    assert h @ Pc @ h == pytest.approx(4.0, rel=0.05)
    assert h @ pxb == pytest.approx(-4.0, rel=0.05)
    assert h @ Pn @ h < 0.01


def _tiny_run(prior_hook=None, increments=True):
    from prediction import corpora as CO
    if not (_DATA / "07_route_S2_T04_real.npz").exists():
        pytest.skip("ULISS route caches not built")
    rec = CO.load_ped_record("S2_TEST_04")
    n = int(np.searchsorted(rec.t_s, rec.t_s[0] + 120.0))
    import dataclasses
    rec = dataclasses.replace(rec, t_s=rec.t_s[:n], gyro_rads=rec.gyro_rads[:n],
                              accel_ms2=rec.accel_ms2[:n],
                              fixes=[f for f in rec.fixes if f.t < rec.t_s[n - 1]])
    from sim import tracker as T
    incs = None
    if increments:
        t0 = float(rec.t_s[0]) + 70.0
        incs = [T.WindowIncrement(t0 + k, t0 + k + 1.0, np.array([1.2, 0.0, 0.0]),
                                  np.eye(3) * 0.1, np.eye(3), gate_chi2=100.0)
                for k in range(20)]
    return rec, CO.ped_cfg(), incs


def test_system_ekf_is_prior_injecting_ekf_bit_for_bit_without_new_packets():
    from prediction.tracker_ext import PriorInjectingEKF
    rec, cfg, incs = _tiny_run()
    fx = [f for f in rec.fixes if not (rec.t_s[0] + 70 <= f.t < rec.t_s[0] + 90)]
    kw = dict(q0=rec.q0, p0=fx[0].pos_ned, v0=fx[0].vel_ned, increments=incs,
              retain_pv_covariance=True)
    a = PriorInjectingEKF(**cfg).run(rec.t_s, rec.gyro_rads, rec.accel_ms2, fx, **kw)
    b = TS.SystemEKF(**cfg).run(rec.t_s, rec.gyro_rads, rec.accel_ms2, fx, **kw)
    for f in ("pos", "vel", "P_diag", "inc_d2", "nis"):
        assert np.array_equal(getattr(a, f), getattr(b, f)), f


class _OnePacket:
    def __init__(self, t, pk):
        self.t, self.pk, self.done = t, pk, False
        self.views = []

    def __call__(self, view):
        if not self.done and view.t >= self.t:
            self.done = True
            self.views.append(view)
            return (self.pk,)
        return ()


def test_t2_t3_ci_gate_uses_s_ci_and_the_update_is_kf_on_scaled_inputs():
    from prediction.tracker_ext import StatePrior
    from sim import tracker as T
    rec, cfg, _ = _tiny_run(increments=False)
    t_pk = float(rec.t_s[0]) + 80.0
    fx = [f for f in rec.fixes if not (t_pk - 10 <= f.t < t_pk + 10)]
    pk = StatePrior(t=t_pk, z=np.zeros(3), R=np.diag([25.0, 25.0, 1e6]), gate_chi2=1e9)
    pk.fusion = "ci"
    hk = _OnePacket(t_pk, pk)
    r = TS.SystemEKF(**cfg).run(rec.t_s, rec.gyro_rads, rec.accel_ms2, fx, q0=rec.q0,
                                p0=fx[0].pos_ned, v0=fx[0].vel_ned, prior_hook=hk)
    v = hk.views[0]
    w = float(r.prior_omega[0])
    H = np.zeros((3, 15)); H[:, 0:3] = np.eye(3)
    Pw, Rw, S = TS.ci_inputs(v.P, H, pk.R, w)
    innov = pk.z - v.pos
    assert r.prior_d2[0] == pytest.approx(float(innov @ np.linalg.solve(S, innov)), rel=1e-12)  # t2
    _p, _v, _q, _bg, _ba, P_kf = T.LooselyCoupledEKF._apply(
        H, S, innov, v.pos, v.vel, v.quat, v.bias_g, v.bias_a, Pw, None)
    K = Pw @ H.T @ np.linalg.inv(S)
    P_ref = (np.eye(15) - K @ H) @ Pw
    assert np.allclose(P_kf, 0.5 * (P_ref + P_ref.T), atol=1e-9)                              # t3
    assert 0.05 <= w <= 0.95


def test_t4_pxb_tracks_the_augmented_dimension_including_clones():
    rec, cfg, incs = _tiny_run()
    t0 = float(rec.t_s[0]) + 70.0
    fx = [f for f in rec.fixes if not (t0 <= f.t < t0 + 20)]
    poly = np.array([[-1e4, 0.0], [1e4, 0.0]])
    from prediction.route import OracleRouteHook
    hk = OracleRouteHook(poly_ned=poly, offset_m=0.0, t_onset_s=t0, t_end_s=t0 + 20,
                         sigma_w=0.5, sigma_b=1.0, gate_chi2=1e9)
    r = TS.SystemEKF(**cfg).run(rec.t_s, rec.gyro_rads, rec.accel_ms2, fx, q0=rec.q0,
                                p0=fx[0].pos_ned, v0=fx[0].vel_ned, increments=incs,
                                prior_hook=hk)
    assert r.route_applied > 0 and r.pxb_rows.size > 0
    assert np.array_equal(r.pxb_rows, r.P_rows)
    assert (r.P_rows == 30).any()                     # a clone was open with P_xb live


def test_t5_car_coverage_twin_uses_per_axis_sigma_ref():
    e = np.array([[3.0, 0.0]])
    assert SO.coverage_with_sigma_ref(e, [1.0], [1.0], 0.0) == 0.0     # 9 > 4.605
    assert SO.coverage_with_sigma_ref(e, [1.0], [1.0], 1.0) == 1.0     # 9/2 <= 4.605


def test_two_sided_kill_rule_fails_over_conservatism():
    base = dict(coverage_system=0.90, sigma_over_err_p50_system=1.0,
                reacq_gated=0, reacq_gated_system=0)
    assert not SO.kill_rule_d_prime(coverage=0.999, sigma_over_err_p50=1.0, **base)["pass"]
    assert not SO.kill_rule_d_prime(coverage=0.90, sigma_over_err_p50=4.0, **base)["pass"]
    assert SO.kill_rule_d_prime(coverage=0.91, sigma_over_err_p50=1.1, **base)["pass"]


def test_reissue_anchors_are_on_the_grid_and_inside_the_gap():
    a = np.arange(0.0, 100.0, 1.0) + 0.013
    r = SA.reissue_anchors(a, 10.013, 70.013)
    assert r[0] == pytest.approx(10.013) and len(r) == 12 and r[-1] < 70.013
    assert set(np.round(r, 6)) <= set(np.round(a, 6))


def test_oracle_route_eligibility_reads_pre_onset_state_only():
    """§6.4 test 5: eligibility depends only on (polyline, p0, v0); perturbing the
    post-onset reference cannot change it because it is not an argument."""
    from prediction import route as RT
    import inspect
    assert list(inspect.signature(RT.eligible).parameters) == ["poly", "p0_xy", "v0_xy"]
    poly = np.array([[0.0, 0.0], [100.0, 0.0]])
    assert RT.eligible(poly, [50.0, 3.0], [1.0, 0.0])
    assert not RT.eligible(poly, [50.0, 30.0], [1.0, 0.0])
    assert not RT.eligible(poly, [50.0, 3.0], [0.0, 1.0])


# --------------------------------------------------------------------------
# car CAN rung (RW3-J3)
# --------------------------------------------------------------------------

def test_can_calibration_refuses_scored_segments():
    from prediction import can_rung as CR
    with pytest.raises(CAL_LEAK):
        CR.calibrate(["D20180730_130307_S15"])


def test_gyro_heading_integrates_from_the_onset_state():
    from prediction import can_rung as CR

    class R:
        t_s = np.arange(0.0, 10.0, 0.01)
        gyro_rads = np.c_[np.zeros(1000), np.zeros(1000), np.full(1000, 0.1)]
    psi = CR.gyro_heading(R, 2.0, 0.5, 0.0, 1.0, np.array([2.0, 7.0]))
    assert psi[0] == pytest.approx(0.5) and psi[1] == pytest.approx(1.0, abs=1e-6)


from prediction.calibration import CalibrationLeak as CAL_LEAK   # noqa: E402


def _ch8_sweep_runs():
    pytest.importorskip("torch")
    import io, json, subprocess, torch
    from prediction import corpora as CO, increments as INC, dropout as DR
    from sim import metrics as M
    blob = subprocess.check_output(["git", "show",
        "54ca34a64ac2551ea44a2f36f6bc70c0764b8192:book/figures/data/07_case_study.npz"],
        cwd=str(CODE.parents[1]))
    v3 = np.load(io.BytesIO(blob), allow_pickle=True)
    sweep = json.loads(str(v3["sweep_json"]))
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model, norm, _ = __import__("sim.learned_motion", fromlist=["x"]).load_checkpoint(
        _DATA / "07_motion_model.pt", device=dev, forbid_tracks=("S2_TEST_06",))
    lw = INC.LearnedWindows("S2_TEST_06", model, norm, dev)
    rec = CO.load_ped_record("S2_TEST_06"); cfg = CO.ped_cfg()
    full = CO.run_tracker(rec, cfg); align = DR.fit_alignment(full, rec)
    G = float(v3["outage_s"]); f_test = float(v3["overconfidence_factor"])
    out = []
    for row in sweep:
        t0 = row["start_s"]; t1 = t0 + G
        v0 = float(np.linalg.norm(full.vel[int(np.searchsorted(rec.t_s, t0))][:2]))
        sel = lw.select(t0, t1)
        streams = {"learned_test": INC.learned_increments(lw, t0, t1, f_test),
                   "cv": INC.cv_increments(lw.ws.t_start_s[sel], lw.ws.frame_yaw_rad[sel], v0)}
        got = {}
        for arm in ("system_ch8cal", "system_cvinc_refcourse"):
            r = SA.run_system_arm(rec, cfg, arm=arm, corpus="ped", t_start_s=t0, gap_s=G,
                                  streams=streams)
            got[arm] = float(np.percentile(align.errors(r.res, t0, t1), 50))
        out.append((row, got))
    return out


def test_b2_ch8cal_and_cvinc_reproduce_ch8_sweep_at_all_four_placements():
    """Sable B2: `system_ch8cal` == 07 v3 learned-recal sweep P50 and `system_cvinc` == 07
    CV sweep P50 at every printed placement, so cvinc beating system is not wiring."""
    if not (_DATA / "07_motion_model.pt").exists():
        pytest.skip("Ch8 checkpoint not built")
    for row, got in _ch8_sweep_runs():
        assert got["system_ch8cal"] == pytest.approx(row["recal_p50_m"], abs=1e-9), row["start_s"]
        assert got["system_cvinc_refcourse"] == pytest.approx(row["cv_p50_m"], abs=1e-9), row["start_s"]


def test_rw3_r11_tracker_framing_is_the_primary_and_twins_are_labelled():
    for a in ("system", "system_cvinc", "system_r4", "system_pseudo_rx_ci", "oracle_route"):
        assert SA.WIRING_SYS[a]["frame"] == "tracker", a
    assert SA.WIRING_SYS["system_refcourse"]["frame"] == "refcourse"
    assert "uses truth" in SA.WIRING_SYS["system_refcourse"]["label"]
    assert SA.WIRING_SYS["system_gyroframe"]["corpora"] == ("ped", "car", "carshift")  # R12
    assert SA.WIRING_SYS["system_ch8cal"]["frame"] == "refcourse"   # reproduces Ch8


def test_tracker_frame_marks_and_ekf_overwrites_the_supplied_frame():
    rec, cfg, incs = _tiny_run()
    fx = [f for f in rec.fixes if not (rec.t_s[0] + 70 <= f.t < rec.t_s[0] + 90)]
    marked = SA._framed({"x": incs}, "x", "tracker", "ped")
    assert all(getattr(w, "frame", None) == "tracker" for w in marked)
    assert not any(getattr(w, "frame", None) for w in incs)       # originals untouched
    r = TS.SystemEKF(**cfg).run(rec.t_s, rec.gyro_rads, rec.accel_ms2, fx, q0=rec.q0,
                                p0=fx[0].pos_ned, v0=fx[0].vel_ned, increments=marked)
    assert r.n_tracker_framed == len(incs) and 0 <= r.n_tracker_course_guarded <= len(incs)


# --------------------------------------------------------------------------
# the simple arms (2027-01, errata 10)
# --------------------------------------------------------------------------

def _outage_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_sysout", CODE / "09p_system_outage.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Turning:
    """Constant yaw rate 0.1 rad/s plus a 0.02 rad/s gyro bias."""
    t_s = np.arange(0.0, 40.0, 0.01)
    gyro_rads = np.c_[np.zeros(4000), np.zeros(4000), np.full(4000, 0.12)]


def test_simple_path_is_a_line_without_the_gyro_and_a_circle_with_it():
    m = _outage_module()
    tq = np.array([5.0, 10.0, 25.0])
    kw = dict(t_s=10.0, p=[3.0, -2.0, 9.0], v=[1.5, 0.0, 7.0])
    line = m.simple_path(_Turning, tq, turn=False, **kw)
    assert np.allclose(line, [[3.0, -2.0], [3.0, -2.0], [3.0 + 22.5, -2.0]])
    arc = m.simple_path(_Turning, tq, turn=True, bias_z=0.02, sign=1.0, **kw)
    w, r = 0.1, 15.0
    want = [3.0 + r * np.sin(w * 15.0), -2.0 + r * (1.0 - np.cos(w * 15.0))]
    assert np.allclose(arc[:2], [3.0, -2.0]) and np.allclose(arc[2], want, atol=1e-3)


def test_simple_arms_start_from_before_the_gap_only():
    """Causal by construction: nothing at or after the start of the gap is read."""
    m = _outage_module()
    from types import SimpleNamespace as NS
    fix = lambda t: NS(t=t, pos_ned=np.array([t, 0.0, 0.0]), vel_ned=np.array([1.0, t, 0.0]))
    full = NS(t=np.arange(0.0, 20.0, 0.1), pos=np.arange(600.0).reshape(200, 3),
              vel=np.arange(600.0).reshape(200, 3), bias_g=np.arange(600.0).reshape(200, 3))
    rec = NS(fixes=[fix(float(k)) for k in range(20)])
    t0 = 10.0                                            # a fix and a sample sit exactly here
    i = int(np.searchsorted(full.t, t0)) - 1
    for arm in m.SIMPLE_ARMS:
        s = m.simple_start(arm, rec, full, t0)
        assert s["t_s"] < t0 and s["bias_z"] == full.bias_g[i][2]
        later = NS(t=full.t, pos=full.pos.copy(), vel=full.vel.copy(), bias_g=full.bias_g.copy())
        for a in (later.pos, later.vel, later.bias_g):
            a[i + 1:] = np.nan
        rec2 = NS(fixes=[f for f in rec.fixes if f.t < t0])
        s2 = m.simple_start(arm, rec2, later, t0)
        assert np.array_equal(s["p"], s2["p"]) and np.array_equal(s["v"], s2["v"]), arm


def test_printed_simple_arms_match_the_independent_second_check():
    """tab:mp-ladder, lower block, against book/review/diag/recheck/verify-REPORT.md item 6."""
    z = np.load(_DATA / "09p_system_outage.npz", allow_pickle=True)
    # The two gyro rules are pinned to the metre: the check took its gyro bias from a tracker
    # with other bias random walks (see simple_start), 12.0 / 25.1 against 11.6 / 25.9 here.
    for a, p50 in (("hold_speed_gyro", 12), ("hold_speed_gyro_trkstart", 15)):
        assert round(float(z[f"ped_{a}__g60p0s__err_end__p50_m"])) == p50, a
    want = {"coast": (134.6, 395.7), "hold_velocity": (56.2, 93.9), "system_cvinc": (56.6, 120.4),
            "system": (57.9, 94.2), "system_gyroframe": (24.7, 43.8)}
    ref = z["ped_system_gyroframe__g60p0s__err_end__per_placement"]
    closer = {"coast": 0, "hold_velocity": 12, "system_cvinc": 8, "system": 4,
              "hold_speed_gyro": 43, "hold_speed_gyro_trkstart": 33}
    for a, (p50, p90) in want.items():
        v = z[f"ped_{a}__g60p0s__err_end__per_placement"]
        assert v.size == 45
        assert (round(float(np.median(v)), 1), round(float(np.percentile(v, 90)), 1)) == (p50, p90), a
    for a, n in closer.items():
        v = z[f"ped_{a}__g60p0s__err_end__per_placement"]
        assert int((v < ref).sum()) == n, a


def test_fitted_walks_are_kept_apart_and_read_as_printed():
    """12.6 m against the rule's 17.4 over 29 placements, and the 0.11 coverage on the
    calibration walk, all on walks the learned model has seen."""
    import json
    z = np.load(_DATA / "09p_system_outage.npz", allow_pickle=True)
    for a, want in (("system_gyroframe", 12.6), ("hold_speed_gyro", 17.4)):
        assert int(z[f"pedfit_{a}__g60p0s__n_placements"]) == 29
        assert round(float(z[f"pedfit_{a}__g60p0s__err_end__p50_m"]), 1) == want
    cov = json.loads(str(z["pedfit_system__g60p0s__coverage_radial_2dof__at90__per_record_mean"]))
    assert round(cov["S1_TEST_03"], 2) == 0.11
    assert set(cov) == {"S1_TEST_01", "S1_TEST_02", "S1_TEST_03"}


def test_ten_second_total_error_is_worse_than_the_coast_on_every_walk():
    """errata 11: ahead of the coast across track, behind it in total error."""
    import json
    z = np.load(_DATA / "09p_system_outage.npz", allow_pickle=True)
    s, c = (json.loads(str(z[f"ped_{a}__g10p0s__err_end__per_record_p50"])) for a in ("system", "coast"))
    assert len(s) == 3 and all(s[k] > c[k] for k in s)
    assert int(z["ped_system__g10p0s__err_end_cross__vs_prev__k_records_pay"]) == 3
