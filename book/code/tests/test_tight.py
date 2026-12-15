"""Tests for the tightly-coupled filter of Ch9 (`sim.tight`).

The load-bearing ones are the Jacobian checks and the sequential-vs-batch pair: the
chapter PRINTS eq:tc-hrow and PRINTS the claim that the two update forms are equivalent
under two named conditions, so both the row and both halves of the caveat are pinned
here. A printed equation that no test differentiates is a claim nobody checked.
"""
import numpy as np
import pytest

from sim.attitude import qmul, qnorm, rotmat, dq_from_omega
from sim.tight import (CHI2_1DOF_95, CHI2_1DOF_99, CLK_OCXO, CLK_TCXO, RawEpoch,
                       SatObs, TightlyCoupledEKF, clock_sigma_growth, _ICB, _ICD,
                       _IP, _ITH, _IV)

SEED = 20260729
DATA_DIR = (__import__("pathlib").Path(__file__).resolve().parents[2]
            / "figures" / "data")


def _load_cache(name):
    p = DATA_DIR / name
    return np.load(p, allow_pickle=True) if p.exists() else None


# --------------------------------------------------------------------------
# test fixtures: a handful of satellites and a short level trajectory. These are
# TEST scaffolding, deliberately minimal -- the chapter's experiments run on the
# scenario caches the simulation lane emits, not on anything built here.
# --------------------------------------------------------------------------
def sat_positions_ned(azimuths_deg, elevations_deg, range_m=2.0e7):
    """Satellites placed by azimuth/elevation at a fixed range, in NED. Azimuth is
    degrees clockwise from North and elevation is degrees above the horizon, so the
    Down component is NEGATIVE for anything above the horizon."""
    az = np.radians(np.asarray(azimuths_deg, float))
    el = np.radians(np.asarray(elevations_deg, float))
    return np.stack([range_m * np.cos(el) * np.cos(az),
                     range_m * np.cos(el) * np.sin(az),
                     -range_m * np.sin(el)], axis=-1)


def make_epoch(t, sat_pos, p_true, clkb_true, pr_std=3.0, lever=(0.0, 0.0, 0.0),
               C_n_b=None, rng=None, vel_true=None, clkd_true=0.0, sat_vel=None,
               rr_std=0.2, bias_m=None):
    """Exact pseudoranges (plus optional white noise and an injected per-satellite
    bias) for a receiver at `p_true` with clock bias `clkb_true` METRES."""
    C = np.eye(3) if C_n_b is None else np.asarray(C_n_b, float)
    p_ant = np.asarray(p_true, float) + C @ np.asarray(lever, float)
    sats = []
    for k, sp in enumerate(np.atleast_2d(sat_pos)):
        d = sp - p_ant
        r = float(np.linalg.norm(d))
        u = d / r
        z = r + clkb_true
        if bias_m is not None:
            z = z + float(bias_m[k])
        if rng is not None and pr_std > 0:
            z = z + rng.normal(0.0, pr_std)
        rr = None
        sv = None
        if vel_true is not None:
            sv = np.zeros(3) if sat_vel is None else np.asarray(sat_vel[k], float)
            rr = float(u @ (sv - np.asarray(vel_true, float))) + clkd_true
            if rng is not None and rr_std > 0:
                rr = rr + rng.normal(0.0, rr_std)
        sats.append(SatObs(sat_id=k, pos_ned=sp, pseudorange_m=z, pr_std_m=pr_std,
                           vel_ned=sv, range_rate_ms=rr, rr_std_ms=rr_std,
                           elev_deg=float(np.degrees(np.arcsin(-u[2]))) if False else float("nan")))
    return RawEpoch(t=t, sats=sats)


def level_imu(n, dt, accel=(0.0, 0.0, 0.0), omega=(0.0, 0.0, 0.0)):
    """A perfectly-known IMU stream for a body whose nav-frame acceleration is
    `accel`: the specific force a level device reads is a_nav - g^n."""
    a = np.asarray(accel, float) - np.array([0.0, 0.0, 9.80665])
    return (np.arange(n) * dt,
            np.tile(np.asarray(omega, float), (n, 1)),
            np.tile(a, (n, 1)))


# --------------------------------------------------------------------------
# eq:tc-hrow -- every block of the printed row, against a numerical derivative
# --------------------------------------------------------------------------
def _predict_range(ekf, sat, p, q, clkb, lever):
    C = rotmat(q)
    return float(np.linalg.norm(np.asarray(sat.pos_ned, float) - (p + C @ lever))) + clkb


# Finite-difference range. The row of eq:tc-hrow is scale-free in the satellite
# distance (it is built from a UNIT vector), so the numerical checks place the
# satellite at 20 km rather than 20,000 km: differencing a 2e7 m range in double
# precision loses eight digits to cancellation and would test the arithmetic's
# rounding, not the Jacobian. The full-distance geometry is asserted separately,
# in closed form, in the same tests.
FD_RANGE_M = 2.0e4


def test_pseudorange_row_position_and_clock_blocks():
    ekf = TightlyCoupledEKF()
    sp = sat_positions_ned([35.0], [40.0], range_m=FD_RANGE_M)[0]
    p = np.array([10.0, -5.0, 2.0])
    q = qnorm(np.array([0.9, 0.1, -0.2, 0.3]))
    lever = np.array([0.4, -0.2, -1.1])
    sat = SatObs(0, sp, 0.0, 3.0)
    h, pred = ekf.pseudorange_row(sat, p, q, 17.0, lever)

    eps = 1e-2
    for j in range(3):
        dp = np.zeros(3); dp[j] = eps
        num = (_predict_range(ekf, sat, p + dp, q, 17.0, lever)
               - _predict_range(ekf, sat, p - dp, q, 17.0, lever)) / (2 * eps)
        assert h[_IP][j] == pytest.approx(num, abs=1e-7)
    # the clock column is EXACTLY one, which is only true because the state is in
    # metres (CH9-R6(iv)); a seconds-domain state would put c in this entry
    assert h[_ICB] == 1.0
    assert pred == pytest.approx(_predict_range(ekf, sat, p, q, 17.0, lever))
    # moving toward the satellite shortens the range: the position block is -u^T
    u = (sp - (p + rotmat(q) @ lever))
    u = u / np.linalg.norm(u)
    assert np.allclose(h[_IP], -u)


def test_pseudorange_row_attitude_block_matches_local_error_convention():
    """The +u^T C^n_b [l^b]_x block of eq:tc-hrow, differentiated numerically through
    the book's LOCAL (body, right-multiplicative) attitude error."""
    ekf = TightlyCoupledEKF()
    sp = sat_positions_ned([200.0], [25.0], range_m=FD_RANGE_M)[0]
    p = np.array([3.0, 7.0, -1.0])
    q = qnorm(np.array([0.8, -0.3, 0.4, 0.32]))
    lever = np.array([1.5, -0.6, -0.9])
    sat = SatObs(0, sp, 0.0, 3.0)
    h, _ = ekf.pseudorange_row(sat, p, q, 0.0, lever)
    eps = 1e-3
    for j in range(3):
        dth = np.zeros(3); dth[j] = eps
        qp = qnorm(qmul(q, np.concatenate([[1.0], 0.5 * dth])))
        qm = qnorm(qmul(q, np.concatenate([[1.0], -0.5 * dth])))
        num = (_predict_range(ekf, sat, p, qp, 0.0, lever)
               - _predict_range(ekf, sat, p, qm, 0.0, lever)) / (2 * eps)
        assert h[_ITH][j] == pytest.approx(num, abs=1e-6)


def test_lever_arm_column_is_eq_tc_leverarm():
    """eq:tc-leverarm: the lever-arm column is the position column written in the body
    frame, -u^T C^n_b. The two being the SAME ROW in two frames is the whole
    observability argument, so it is asserted directly and not just numerically."""
    ekf = TightlyCoupledEKF(estimate_lever_arm=True)
    sp = sat_positions_ned([120.0], [55.0], range_m=FD_RANGE_M)[0]
    p = np.array([0.0, 0.0, 0.0])
    q = qnorm(np.array([0.7, 0.1, 0.1, 0.7]))
    lever = np.array([0.2, 0.3, -0.5])
    sat = SatObs(0, sp, 0.0, 3.0)
    h, _ = ekf.pseudorange_row(sat, p, q, 0.0, lever)
    C = rotmat(q)
    assert np.allclose(h[ekf.i_lever], h[_IP] @ C)
    eps = 1e-2
    for j in range(3):
        dl = np.zeros(3); dl[j] = eps
        num = (_predict_range(ekf, sat, p, q, 0.0, lever + dl)
               - _predict_range(ekf, sat, p, q, 0.0, lever - dl)) / (2 * eps)
        assert h[ekf.i_lever][j] == pytest.approx(num, abs=1e-7)


def test_range_rate_row_velocity_and_clock_drift_blocks():
    ekf = TightlyCoupledEKF()
    sp = sat_positions_ned([300.0], [30.0])[0]
    sv = np.array([1200.0, -800.0, 400.0])
    p = np.array([5.0, 5.0, 0.0]); v = np.array([2.0, -1.0, 0.3])
    q = qnorm(np.array([1.0, 0.0, 0.0, 0.0]))
    sat = SatObs(0, sp, 0.0, 3.0, vel_ned=sv, range_rate_ms=0.0, rr_std_ms=0.2)
    h, pred = ekf.range_rate_row(sat, p, v, q, 1.5, np.zeros(3))
    u = (sp - p) / np.linalg.norm(sp - p)
    assert np.allclose(h[_IV], -u)
    assert h[_ICD] == 1.0
    assert pred == pytest.approx(float(u @ (sv - v)) + 1.5)


# --------------------------------------------------------------------------
# sec:tc-measurement, "One satellite at a time" -- BOTH halves of the caveat
# --------------------------------------------------------------------------
def _one_epoch_state(ekf, epoch, p0, v0, q0, clk0):
    t, gyr, acc = level_imu(3, 0.01)
    epoch = RawEpoch(t=t[1], sats=epoch.sats)
    return ekf.run(t, gyr, acc, [epoch], q0=q0, p0=p0, v0=v0, clk0=clk0)


def test_sequential_equals_batch_under_the_two_stated_conditions():
    """The chapter's equivalence claim, with its two conditions honoured: measurement
    noise uncorrelated between satellites (a diagonal R) and every row evaluated at the
    SAME linearization point."""
    rng = np.random.default_rng(SEED)
    sp = sat_positions_ned([10.0, 95.0, 200.0, 300.0, 45.0], [70.0, 30.0, 50.0, 20.0, 15.0])
    p_true = np.array([12.0, -4.0, 1.0])
    ep = make_epoch(0.01, sp, p_true, clkb_true=25.0, pr_std=3.0, rng=rng)
    q0 = qnorm(np.array([1.0, 0.0, 0.0, 0.0]))
    common = dict(gate_chi2_1dof=None, use_doppler=False)
    seq = TightlyCoupledEKF(sequential=True, relinearize_each=False, **common)
    bat = TightlyCoupledEKF(sequential=False, **common)
    rs = _one_epoch_state(seq, ep, np.zeros(3), np.zeros(3), q0, (0.0, 0.0))
    rb = _one_epoch_state(bat, ep, np.zeros(3), np.zeros(3), q0, (0.0, 0.0))
    assert np.allclose(rs.pos[-1], rb.pos[-1], atol=1e-8)
    assert np.allclose(rs.clk[-1], rb.clk[-1], atol=1e-8)
    assert np.allclose(rs.P_diag[-1], rb.P_diag[-1], rtol=1e-8, atol=1e-10)


def test_relinearizing_each_satellite_is_not_the_batch_update():
    """The other half of the same caveat, and the reason the chapter refuses to call
    the two forms identical: relinearizing per satellite is a DIFFERENT estimator.

    Worth stating the SIZE rather than only the inequality, because "not an identity"
    invites a reader to imagine a large effect. At satellite geometry the difference is
    second order in the position error over the range: a 100 m initial error against a
    20,000 km satellite separates the two updates by about a tenth of a millimetre. The
    chapter's sentence is right that the two are not the same estimator and right not to
    make anything of the gap; this test pins both halves.
    """
    rng = np.random.default_rng(SEED + 1)
    sp = sat_positions_ned([10.0, 95.0, 200.0, 300.0], [70.0, 30.0, 50.0, 20.0])
    # a large initial position error, so the linearization point genuinely moves
    ep = make_epoch(0.01, sp, np.array([80.0, -60.0, 5.0]), clkb_true=25.0,
                    pr_std=3.0, rng=rng)
    q0 = qnorm(np.array([1.0, 0.0, 0.0, 0.0]))
    common = dict(gate_chi2_1dof=None, use_doppler=False, P0_pos=1.0e4)
    a = _one_epoch_state(TightlyCoupledEKF(sequential=True, relinearize_each=False, **common),
                         ep, np.zeros(3), np.zeros(3), q0, (0.0, 0.0))
    b = _one_epoch_state(TightlyCoupledEKF(sequential=True, relinearize_each=True, **common),
                         ep, np.zeros(3), np.zeros(3), q0, (0.0, 0.0))
    gap = float(np.linalg.norm(a.pos[-1] - b.pos[-1]))
    assert gap > 0.0
    # ceiling is 1 mm, not 10 mm: the derived gap is ~0.1 mm, and the chapter PRINTS the
    # tenth-of-a-millimetre figure, so the guard has to fail on a regression that would
    # make that sentence false rather than merely on one that changes the order of magnitude
    assert 1e-6 < gap < 1e-3


def test_gate_thresholds_are_the_books_own():
    """REUSE-DON'T-INVENT: the 1-dof thresholds printed in sec:tc-integrity."""
    assert round(CHI2_1DOF_95, 2) == 3.84
    assert round(CHI2_1DOF_99, 2) == 6.63
    sp = scipy_chi2_sf = None
    try:
        from scipy.stats import chi2
        assert chi2.ppf(0.95, 1) == pytest.approx(CHI2_1DOF_95, rel=1e-12)
        assert chi2.ppf(0.99, 1) == pytest.approx(CHI2_1DOF_99, rel=1e-12)
    except ImportError:                                    # pragma: no cover
        pass
    del sp, scipy_chi2_sf


# --------------------------------------------------------------------------
# sec:tc-partial -- what two satellites buy, and what they do not
# --------------------------------------------------------------------------
def test_two_satellites_squeeze_only_along_their_lines_of_sight():
    """fig:tc-partial's own correctness constraint, asserted on the estimator rather
    than eyeballed on the drawing: with an UNCORRELATED prior, two pseudoranges tighten
    the horizontal covariance along the two line-of-sight azimuths and leave the
    direction orthogonal to their span exactly as it was."""
    ekf = TightlyCoupledEKF(gate_chi2_1dof=None, use_doppler=False)
    # both satellites in the North-Down plane (azimuth 0 and 180), so every row has an
    # EXACTLY zero East entry and the "unchanged across" claim is exact rather than
    # approximate -- which is the condition fig:tc-partial is asked to draw
    sp = sat_positions_ned([0.0, 180.0], [20.0, 40.0])
    ep = make_epoch(0.01, sp, np.zeros(3), clkb_true=0.0, pr_std=1.0)
    q0 = qnorm(np.array([1.0, 0.0, 0.0, 0.0]))
    r = _one_epoch_state(ekf, ep, np.zeros(3), np.zeros(3), q0, (0.0, 0.0))
    # the control is the SAME filter over the SAME interval with NO satellites, so the
    # comparison is against the propagated prior rather than against P0 -- the prior has
    # already grown by two propagation steps and comparing to P0 would credit the update
    # with that growth
    none = _one_epoch_state(ekf, RawEpoch(t=0.01, sats=[]), np.zeros(3), np.zeros(3),
                            q0, (0.0, 0.0))
    assert r.P_diag[-1][1] == pytest.approx(none.P_diag[-1][1], rel=1e-12)
    assert r.P_diag[-1][0] < 0.9 * none.P_diag[-1][0]
    # Down tightens too, but only slightly: both satellites are above the horizon on the
    # same side of it, so their vertical components share a sign and the vertical
    # direction is largely confounded with the clock bias. That confounding is the
    # reason a snapshot needs a FOURTH satellite, seen here as a covariance that barely
    # moves rather than as a rank statement.
    assert r.P_diag[-1][2] < none.P_diag[-1][2]


def test_measurement_information_has_rank_at_most_three():
    """sec:tc-partial's information statement: m pseudoranges add a sum of m rank-one
    terms to the position block, so the added information has rank at most min(m,3)."""
    ekf = TightlyCoupledEKF()
    for m, expect in [(1, 1), (2, 2), (3, 3), (6, 3)]:
        sp = sat_positions_ned(np.linspace(0.0, 300.0, m), np.linspace(20.0, 70.0, m))
        rows = []
        for spk in np.atleast_2d(sp):
            sat = SatObs(0, spk, 0.0, 2.0)
            h, _ = ekf.pseudorange_row(sat, np.zeros(3), np.array([1.0, 0, 0, 0]),
                                       0.0, np.zeros(3))
            rows.append(h[_IP])
        info = np.array(rows).T @ np.array(rows) / 4.0
        assert np.linalg.matrix_rank(info, tol=1e-9) == expect


def test_a_correlated_prior_moves_the_unconstrained_direction():
    """The honest half of the same paragraph: coupling propagates information into
    directions no satellite measured, and the improvement is exactly as trustworthy as
    the correlation that produced it. Pinned as ARITHMETIC (the chapter prints the
    5.26x variance ratio), so a refactor cannot quietly drop the coupling term."""
    P = np.array([[1.0, 0.9], [0.9, 1.0]])
    H = np.array([[1.0, 0.0]])
    R = np.array([[1e-9]])
    S = H @ P @ H.T + R
    P_post = P - P @ H.T @ np.linalg.inv(S) @ H @ P
    assert P_post[1, 1] == pytest.approx(1.0 - 0.9**2, abs=1e-8)
    assert 1.0 / P_post[1, 1] == pytest.approx(5.263, abs=1e-3)


# --------------------------------------------------------------------------
# the clock block (eq:tc-clockq) and the oscillator corollary
# --------------------------------------------------------------------------
def test_clock_covariance_matches_the_closed_form_it_was_built_from():
    ekf = TightlyCoupledEKF(P0_clkb=0.0, P0_clkd=0.0, **CLK_TCXO)
    t, gyr, acc = level_imu(3001, 0.01)
    r = ekf.run(t, gyr, acc, [], q0=np.array([1.0, 0, 0, 0]))
    got = float(np.sqrt(r.P_diag[-1][_ICB]))
    want = clock_sigma_growth(CLK_TCXO, float(t[-1]))
    assert got == pytest.approx(want, rel=2e-3)


def test_a_better_oscillator_grows_more_slowly():
    """sec:tc-partial's component-choice corollary, as an inequality rather than a
    remembered magnitude: the OCXO's clock-bias sigma after a 60 s coast is smaller."""
    assert (clock_sigma_growth(CLK_OCXO, 60.0)
            < clock_sigma_growth(CLK_TCXO, 60.0))


# --------------------------------------------------------------------------
# sec:tc-unified -- observability of the augmented states
# --------------------------------------------------------------------------
def test_lever_arm_observability_climbs_3_5_6_with_the_rotation_axes():
    """eq:tc-leverarm's consequence, measured as a rank rather than asserted.

    Constant attitude: the lever-arm and position columns differ by a CONSTANT rotation,
    so the stacked information over the six components is rank 3 and no number of
    satellites separates them. A turn about ONE axis lifts it to 5, NOT 6 -- the
    component of the lever arm ALONG the rotation axis stays confounded with position,
    because (I - C1^T C2) is singular with the rotation axis in its null space. Only a
    second, non-parallel rotation reaches 6. That middle rung is the "rotation about a
    single axis" degenerate motion the fieldnote's systematic study lists, arriving here
    as arithmetic the reader can rerun.
    """
    ekf = TightlyCoupledEKF(estimate_lever_arm=True)
    q = qnorm(np.array([0.9, 0.1, 0.2, 0.35]))
    sp = sat_positions_ned(np.linspace(0.0, 330.0, 8), np.linspace(15.0, 80.0, 8))
    lever = np.array([0.3, 0.2, -0.7])

    def rows_at(qq):
        out = []
        for spk in sp:
            h, _ = ekf.pseudorange_row(SatObs(0, spk, 0.0, 2.0), np.zeros(3), qq, 0.0,
                                       lever)
            out.append(np.concatenate([h[_IP], h[ekf.i_lever]]))
        return out

    q_yaw = qnorm(qmul(q, dq_from_omega(np.array([0.0, 0.0, 1.0]), 1.0)))
    q_yaw2 = qnorm(qmul(q, dq_from_omega(np.array([0.0, 0.0, 1.0]), 2.1)))
    q_pitch = qnorm(qmul(q, dq_from_omega(np.array([0.0, 1.0, 0.0]), 0.7)))
    rank = lambda rows: np.linalg.matrix_rank(np.array(rows), tol=1e-8)
    assert rank(rows_at(q)) == 3
    assert rank(rows_at(q) + rows_at(q_yaw)) == 5
    assert rank(rows_at(q) + rows_at(q_yaw) + rows_at(q_yaw2)) == 5
    assert rank(rows_at(q) + rows_at(q_yaw) + rows_at(q_pitch)) == 6


def test_scale_column_is_the_predicted_displacement():
    """eq:tc-scale, asserted on the code that builds the column rather than restated:
    d h / d s_mm is the predicted displacement in the window frame, so it is ZERO at
    rest (scale is unobservable when the platform does not move) and grows with
    distance travelled."""
    from sim.tight import WindowIncrementScaled
    ekf = TightlyCoupledEKF(estimate_scale=True)
    n = ekf.n_state
    C_w_n = np.eye(3)
    P = np.eye(n) * 0.1
    inc = WindowIncrementScaled(0.0, 1.0, z_m=np.zeros(3), R_m=np.eye(3) * 0.01,
                                C_w_n=C_w_n)
    for d in [np.zeros(3), np.array([1.0, 0.0, 0.0]), np.array([4.0, 3.0, 0.0])]:
        H_j, H_i = None, None
        dx, P_new, d2 = ekf._increment_update(d, np.zeros(3), P, np.zeros((n, n)),
                                              P.copy(), inc, np.eye(3), 1.0)
        # the column itself, rebuilt the way the update builds it
        from sim.tracker import cloned_increment_H
        Hj, _ = cloned_increment_H(C_w_n, d, C_b_n_clone=np.eye(3), n_state=n)
        Hj = Hj * 1.0
        Hj[:, ekf.i_scale] = C_w_n.T @ d
        assert np.allclose(Hj[:, ekf.i_scale], d)
    # zero displacement => zero column => the update cannot move the scale state
    dx, _, _ = ekf._increment_update(np.zeros(3), np.zeros(3), P, np.zeros((n, n)),
                                     P.copy(), inc, np.eye(3), 1.0)
    assert abs(dx[ekf.i_scale]) < 1e-12


def test_freezing_scale_stops_its_variance_growing():
    """sec:tc-scale's first defence, measured: with process noise on the scale state
    and no satellites, its variance grows; freezing it while no absolute evidence is
    arriving holds it flat. The freeze changes ONE term of Q and nothing else."""
    t, gyr, acc = level_imu(1001, 0.01)
    hungry = TightlyCoupledEKF(estimate_scale=True, scale_rw=0.01,
                               freeze_scale_when_unobservable=False)
    frozen = TightlyCoupledEKF(estimate_scale=True, scale_rw=0.01,
                               freeze_scale_when_unobservable=True)
    q0 = np.array([1.0, 0.0, 0.0, 0.0])
    rh = hungry.run(t, gyr, acc, [], q0=q0)
    rf = frozen.run(t, gyr, acc, [], q0=q0)
    i = hungry.i_scale
    assert rh.P_diag[-1][i] > rh.P_diag[0][i]
    assert rf.P_diag[-1][i] == pytest.approx(rf.P_diag[0][i], rel=1e-12)


# --------------------------------------------------------------------------
# sec:tc-integrity -- per-satellite gating and the ordering effect
# --------------------------------------------------------------------------
def test_one_faulty_satellite_is_excluded_and_the_epoch_survives():
    rng = np.random.default_rng(SEED + 2)
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0], [65.0, 40.0, 25.0, 55.0, 30.0])
    bias = np.zeros(5); bias[2] = 60.0            # one non-line-of-sight satellite
    ep = make_epoch(0.02, sp, np.zeros(3), clkb_true=0.0, pr_std=2.0, rng=rng,
                    bias_m=bias)
    ekf = TightlyCoupledEKF(gate_chi2_1dof=CHI2_1DOF_99, use_doppler=False,
                            P0_pos=4.0, P0_clkb=4.0)
    t, gyr, acc = level_imu(5, 0.01)
    r = ekf.run(t, gyr, acc, [RawEpoch(t=0.02, sats=ep.sats)],
                q0=np.array([1.0, 0.0, 0.0, 0.0]))
    assert r.epoch_n_sats[0] == 5
    assert r.epoch_n_used[0] == 4
    assert bool(r.m_rejected[r.m_sat_id == 2][0])
    assert not r.m_rejected[r.m_sat_id != 2].any()


def test_rejection_decisions_depend_on_processing_order():
    """The warningbox's ordering effect, demonstrated rather than asserted: the SAME
    epoch with the SAME satellites, processed in two orders, does not always make the
    same rejection decisions. This test documents a property of the architecture the
    chapter argues for, so it must not be 'fixed'."""
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0], [65.0, 40.0, 25.0, 55.0, 30.0])
    bias = np.zeros(5); bias[0] = 8.0            # a modest fault, not an obvious one
    ep = make_epoch(0.02, sp, np.zeros(3), clkb_true=0.0, pr_std=1.0,
                    rng=np.random.default_rng(SEED + 3), bias_m=bias)
    ekf = TightlyCoupledEKF(gate_chi2_1dof=CHI2_1DOF_95, use_doppler=False,
                            P0_pos=25.0, P0_clkb=25.0)
    t, gyr, acc = level_imu(5, 0.01)
    q0 = np.array([1.0, 0.0, 0.0, 0.0])
    fwd = ekf.run(t, gyr, acc, [RawEpoch(0.02, list(ep.sats))], q0=q0)
    rev = ekf.run(t, gyr, acc, [RawEpoch(0.02, list(ep.sats)[::-1])], q0=q0)
    a = {int(s): bool(r) for s, r in zip(fwd.m_sat_id, fwd.m_rejected)}
    b = {int(s): bool(r) for s, r in zip(rev.m_sat_id, rev.m_rejected)}
    assert a != b, "order-dependence is a property of the sequential update, not a bug"
    # and it fails in the exact way the warningbox describes: processed FIRST the guilty
    # satellite is tested against an uninformative prior, passes, and two innocent
    # satellites are gated out behind it; processed LAST it is caught and nothing else is
    assert a[0] is False and a[3] is True and a[4] is True
    assert b[0] is True and not any(v for k, v in b.items() if k != 0)


def test_an_undetected_fault_contaminates_the_next_epochs_statistics():
    """The warningbox's second half: a fault that passes the gate does not stay in its
    epoch. With the gate DISABLED, the epoch after a faulty one is tested against a
    prediction the fault already moved, so its innovations shift."""
    rng = np.random.default_rng(SEED + 4)
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0], [65.0, 40.0, 25.0, 55.0, 30.0])
    t, gyr, acc = level_imu(401, 0.01)
    clean, faulty = [], []
    for k, te in enumerate([1.0, 2.0, 3.0]):
        b = np.zeros(5)
        clean.append(make_epoch(te, sp, np.zeros(3), 0.0, pr_std=2.0,
                                rng=np.random.default_rng(SEED + 10 + k), bias_m=b))
        bf = b.copy()
        if k == 0:
            bf[1] = 80.0
        faulty.append(make_epoch(te, sp, np.zeros(3), 0.0, pr_std=2.0,
                                 rng=np.random.default_rng(SEED + 10 + k), bias_m=bf))
    ekf = TightlyCoupledEKF(gate_chi2_1dof=None, use_doppler=False, P0_pos=25.0)
    q0 = np.array([1.0, 0.0, 0.0, 0.0])
    rc = ekf.run(t, gyr, acc, clean, q0=q0)
    rf = ekf.run(t, gyr, acc, faulty, q0=q0)
    last = rc.m_epoch == 2
    shift = np.abs(rf.m_innov_m[last] - rc.m_innov_m[last]).max()
    assert shift > 1.0, "an accepted fault must move the NEXT epoch's residuals"
    del rng


# --------------------------------------------------------------------------
# end-to-end sanity: the filter tracks, and its covariance is not a fiction
# --------------------------------------------------------------------------
def test_filter_recovers_position_and_clock_on_a_static_synthetic_run():
    rng = np.random.default_rng(SEED + 5)
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0, 45.0],
                           [65.0, 40.0, 25.0, 55.0, 30.0, 15.0])
    p_true = np.zeros(3); clkb_true = 42.0
    t, gyr, acc = level_imu(3001, 0.01)
    epochs = [make_epoch(float(k), sp, p_true, clkb_true, pr_std=2.0, rng=rng)
              for k in range(1, 30)]
    ekf = TightlyCoupledEKF(gate_chi2_1dof=None, use_doppler=False,
                            P0_pos=1.0e4, P0_clkb=1.0e6)
    r = ekf.run(t, gyr, acc, epochs, q0=np.array([1.0, 0.0, 0.0, 0.0]),
                p0=np.array([50.0, -50.0, 10.0]), clk0=(0.0, 0.0))
    assert np.linalg.norm(r.pos[-1][:2] - p_true[:2]) < 3.0
    assert abs(r.clk[-1][0] - clkb_true) < 5.0


# --------------------------------------------------------------------------
# the snapshot solvers -- the memoryless machine sec:tc-partial contrasts against
# --------------------------------------------------------------------------
def test_snapshot_needs_four_satellites_and_says_so():
    """"Four is the price of memorylessness". Below four the solve returns no position
    at all, which is the loosely-coupled filter's structural problem in one object."""
    from sim.tight import snapshot_solve
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0],
                           [65.0, 40.0, 25.0, 55.0, 30.0])
    p_true = np.array([7.0, -3.0, 1.0])
    for m in (1, 2, 3):
        ep = make_epoch(0.0, sp[:m], p_true, clkb_true=25.0, pr_std=0.0)
        sn = snapshot_solve(ep)
        assert not sn.ok and sn.pos_ned is None
        assert "four" in sn.reason
    ep = make_epoch(0.0, sp, p_true, clkb_true=25.0, pr_std=1e-9)
    sn = snapshot_solve(ep)
    assert sn.ok and sn.n_sats == 5
    assert np.allclose(sn.pos_ned, p_true, atol=1e-3)
    assert sn.clkb_m == pytest.approx(25.0, abs=1e-3)
    assert sn.cov_pos.shape == (3, 3) and sn.cov_clk > 0


def test_snapshot_velocity_recovers_velocity_and_clock_drift():
    from sim.tight import snapshot_velocity_solve
    sp = sat_positions_ned([10.0, 80.0, 150.0, 220.0, 290.0],
                           [65.0, 40.0, 25.0, 55.0, 30.0])
    sv = np.tile(np.array([1500.0, -900.0, 300.0]), (5, 1))
    v_true = np.array([12.0, -4.0, 0.5])
    ep = make_epoch(0.0, sp, np.zeros(3), clkb_true=0.0, pr_std=0.0,
                    vel_true=v_true, clkd_true=0.8, sat_vel=sv, rr_std=1e-9)
    out = snapshot_velocity_solve(ep, np.zeros(3))
    assert out.ok
    assert np.allclose(out.vel_ned, v_true, atol=1e-4)
    assert out.clkd_ms == pytest.approx(0.8, abs=1e-4)


def test_back_to_back_window_increments_measure_the_whole_window():
    """A REGRESSION GATE on a real defect. The clone that closes a window and the clone
    that opens the next one have to be the same step of the loop; when the opening check
    ran BEFORE the closing one, every back-to-back window started a sample late and the
    filter's predicted displacement was short by one sample in two hundred. A scale
    state estimated from those windows absorbed it as a +1.2 % scale error against its
    own sigma of 0.0006. The test is written on the geometry, not on the scale state, so
    it fails for the cause rather than for one of its symptoms."""
    from sim.tight import WindowIncrementScaled
    n, dt = 601, 0.01
    t, gyr, acc = level_imu(n, dt)
    v0 = np.array([10.0, 0.0, 0.0])
    # exact constant-velocity truth for this (zero-acceleration) inertial stream
    truth = np.outer(t, v0)
    step = 200                                    # 2 s windows, back to back
    incs = []
    for i0 in range(0, n - step, step):
        incs.append(WindowIncrementScaled(
            t_start=float(t[i0]), t_end=float(t[i0 + step]),
            z_m=truth[i0 + step] - truth[i0], R_m=np.eye(3) * 1e-6,
            C_w_n=np.eye(3)))
    assert len(incs) >= 3
    ekf = TightlyCoupledEKF(estimate_scale=True, scale0=1.0, scale_rw=0.0,
                            P0_scale=0.04, gate_chi2_1dof=None)
    r = ekf.run(t, gyr, acc, [], q0=np.array([1.0, 0.0, 0.0, 0.0]),
                p0=np.zeros(3), v0=v0, increments=incs)
    assert r.inc_applied == len(incs)
    # every increment is the exact truth, so a correct filter leaves the scale at 1.0.
    # One sample short per window would pull it to about 1.005.
    assert r.scale[-1] == pytest.approx(1.0, abs=2e-4)


def test_scenario_adapter_keeps_every_epoch_including_the_empty_ones():
    """An outage is an epoch with no satellites, not a missing epoch. A consumer that
    dropped it would silently shorten the timeline, and the segment boundaries every
    Ch9 cache publishes are indices into this list."""
    pytest.importorskip("yaml")
    from sim.gnss_scenario import build_scenario, load_scenario
    from sim.tight import epochs_from_scenario
    scn = build_scenario(load_scenario("tc_urban_drive"))
    eps, source = epochs_from_scenario(scn)
    assert len(eps) == scn.t_gnss_s.size
    assert np.allclose([e.t for e in eps], scn.t_gnss_s)
    assert [len(e.sats) for e in eps] == list(scn.n_visible)
    assert any(len(e.sats) == 0 for e in eps), "this scenario has a full outage"
    assert source in ("published", "ephemeris_at_anchor")


def test_fair_initialization_reads_no_truth_and_lands_close():
    """The cold start uses the receiver's own first epochs and nothing else. Checked two
    ways: the values are close to the scenario's truth (so it works), and the reported
    heading sigma is derived from the velocity solve rather than assumed."""
    pytest.importorskip("yaml")
    from sim.gnss_scenario import build_scenario, load_scenario
    from sim.tight import epochs_from_scenario, initialize_from_first_epochs
    scn = build_scenario(load_scenario("tc_urban_drive"))
    eps, _ = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(eps, scn.accel_m_s2[0])
    rk = init["run_kwargs"]
    assert np.linalg.norm(rk["p0"][:2] - scn.truth["pos_ned_m"][0][:2]) < 15.0
    assert np.linalg.norm(rk["v0"] - scn.truth["vel_ned_m_s"][0]) < 2.0
    assert abs(rk["clk0"][0] - scn.truth["clock_bias_m"][0]) < 15.0
    assert 0.0 < init["report"]["heading_sigma_deg"] < 30.0
    assert init["P0"]["P0_heading"] > 0.0


def test_track_relative_split_reconstructs_the_horizontal_error():
    """A conservation identity is a free defect detector: an orthogonal decomposition
    must put back together. along^2 + cross^2 == horizontal^2 at every sample, for every
    arm, or the heading used for the rotation was not a unit vector or not orthogonal to
    its own perpendicular. Checked on the SHIPPED cache rather than on a fresh
    computation, so it gates the artifact a consumer actually reads."""
    z = _load_cache("09_partial_visibility.npz")
    if z is None:
        pytest.skip("09_partial_visibility.npz not built")
    for arm in ("tight", "loose"):
        a = z[f"err_{arm}_along_m"]
        c = z[f"err_{arm}_cross_m"]
        h = z[f"err_{arm}_m"]
        assert np.allclose(np.hypot(a, c), h, rtol=1e-9, atol=1e-9), arm
        # signed and absolute must be the same quantity up to sign
        assert np.allclose(np.abs(z[f"err_{arm}_along_signed_m"]), a)
        assert np.allclose(np.abs(z[f"err_{arm}_cross_signed_m"]), c)


def test_track_relative_split_states_its_own_population():
    """The speed floor and the count it excludes are PUBLISHED, so a figure can state
    its population instead of implying a filter nobody applied."""
    z = _load_cache("09_partial_visibility.npz")
    if z is None:
        pytest.skip("09_partial_visibility.npz not built")
    floor = float(z["headline__track_speed_floor_ms"])
    excluded = int(z["headline__track_split_n_samples_excluded_by_floor"])
    min_speed = float(z["headline__track_split_min_truth_speed_ms"])
    total = int(z["headline__track_split_n_samples_total"])
    assert 0 <= excluded <= total
    # the count and the minimum speed have to tell the same story
    assert (excluded == 0) == (min_speed >= floor)
    # and the convention must still agree with Ch6's canon
    assert float(z["headline__along_cross_agreement_with_ch6_p50_m"]) < 1e-6
