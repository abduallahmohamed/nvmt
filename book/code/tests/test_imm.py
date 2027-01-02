"""Tests for the model bank (`sim.imm`) and the two Ch7 figures built on the shared
comma2k19 fair state (`sim.tracker.run_comma2k19_cache`).

The bank is new machinery, so the things under scrutiny are the ones that would make
it silently wrong rather than visibly broken:

  * mode probabilities must stay a probability distribution, including when a mode's
    likelihood underflows -- a NaN row would be interpolated over by any plot;
  * the combined covariance must carry the SPREAD OF THE MEANS, which is the term whose
    absence makes a bank most confident exactly when its models disagree;
  * the reported NIS must be the per-mode one, because a mixture's own innovation is
    not chi-square and collapses toward zero as soon as one mode wanders;
  * mixing across models of DIFFERENT state dimension must not let a model overwrite
    union components it does not model.

Everything is offline and deterministic; the real-data checks read committed caches
and skip when those are absent.
"""
import json
from pathlib import Path

import numpy as np
import pytest

from sim.imm import BankModel, IMMBank, transition_matrix
from sim.motion import CoordinatedTurnModel, cv_model, stationary_model

DATA_DIR = Path(__file__).resolve().parents[2] / "figures" / "data"


def _bank(q_omega=1e-3, q_accel=0.05):
    models = [
        BankModel("stationary", stationary_model(dim=2, q_pos=0.02), [0, 1]),
        BankModel("cv", cv_model(dim=2, q_accel=q_accel), [0, 1, 2, 3]),
        BankModel("ct", CoordinatedTurnModel(q_omega=q_omega, q_accel=q_accel),
                  [0, 1, 2, 3, 4]),
    ]
    return IMMBank(models, transition_matrix(3, dwell_s=20.0, dt_s=0.5), n_union=5)


def _straight_then_turn(n=200, dt=0.5, sigma=5.0, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n) * dt
    pos = np.zeros((n, 2))
    vel = np.array([8.0, 0.0])
    w = np.where((t >= 30) & (t < 60), np.deg2rad(8.0), 0.0)
    for k in range(1, n):
        c, s = np.cos(w[k] * dt), np.sin(w[k] * dt)
        vel = np.array([c * vel[0] - s * vel[1], s * vel[0] + c * vel[1]])
        pos[k] = pos[k - 1] + vel * dt
    return t, pos, pos + rng.normal(0.0, sigma, pos.shape), sigma


def _H_R(sigma):
    H = np.zeros((2, 5))
    H[0, 0] = H[1, 1] = 1.0
    return H, np.eye(2) * sigma ** 2


def _seed_state(Z, sigma):
    return (np.array([Z[0, 0], Z[0, 1], 8.0, 0.0, 0.0]),
            np.diag([sigma ** 2, sigma ** 2, 16.0, 16.0, np.deg2rad(5.0) ** 2]))


def test_mode_probabilities_are_a_distribution_everywhere():
    t, _, Z, sigma = _straight_then_turn()
    H, R = _H_R(sigma)
    res = _bank().run(t, Z, H, R, *_seed_state(Z, sigma))
    assert np.isfinite(res.mode_prob).all()
    assert (res.mode_prob >= 0).all()
    assert np.allclose(res.mode_prob.sum(axis=1), 1.0)


def test_an_impossible_measurement_does_not_produce_a_nan_row():
    """A mode the data rules out underflows to a zero likelihood in linear space, and a
    whole row of zeros leaves the normalization with nothing to divide by. The bank must
    hold the predicted probabilities instead of emitting NaN, which a plot would
    interpolate straight over."""
    t, _, Z, sigma = _straight_then_turn(n=40)
    Z = Z.copy()
    Z[20] += 5.0e4                      # a fix from another county
    H, R = _H_R(sigma)
    res = _bank().run(t, Z, H, R, *_seed_state(Z, sigma))
    assert np.isfinite(res.mode_prob).all()
    assert np.allclose(res.mode_prob.sum(axis=1), 1.0)
    assert np.isfinite(res.x).all()


def test_combined_covariance_carries_the_spread_of_the_means():
    """The output covariance must exceed the probability-weighted mean of the per-mode
    covariances whenever the modes disagree about where the platform is. Without that
    term a bank is most confident exactly when its models conflict."""
    w = np.array([0.5, 0.5])
    xs = np.array([[0.0, 0.0], [10.0, 0.0]])
    Ps = np.stack([np.eye(2), np.eye(2)])
    _, P = IMMBank._combine(w, xs, Ps)
    assert P[0, 0] == pytest.approx(1.0 + 25.0)      # 1 from the modes, 25 from spread
    assert P[1, 1] == pytest.approx(1.0)             # they agree on this axis


def test_a_model_does_not_overwrite_union_components_it_does_not_model():
    """The stationary rung has no opinion about velocity or turn rate, so writing its
    result back must leave those union components as the mixture set them. Letting a
    two-state model zero the other three is how a bank quietly loses its turn rate."""
    bm = BankModel("stationary", stationary_model(dim=2), [0, 1])
    x_u = np.array([1.0, 2.0, 3.0, 4.0, 0.5])
    P_u = np.diag([1.0, 1.0, 9.0, 9.0, 0.25])
    x_new, P_new = bm.insert(x_u, P_u, np.array([7.0, 8.0]), np.eye(2) * 2.0)
    assert x_new[2:].tolist() == [3.0, 4.0, 0.5]
    assert np.allclose(np.diag(P_new)[2:], [9.0, 9.0, 0.25])
    assert x_new[:2].tolist() == [7.0, 8.0]


def test_reported_nis_is_per_mode_and_the_right_mode_is_consistent():
    """The per-mode NIS is chi-square with the measurement dimension when that mode is
    right, so a well-matched rung on data it describes must land near its dof. The
    mixture's own innovation is deliberately not published: it carries the spread of the
    means and reads far too small the moment one mode wanders."""
    t, _, Z, sigma = _straight_then_turn(n=120)
    H, R = _H_R(sigma)
    bank = _bank()
    res = bank.run(t, Z, H, R, *_seed_state(Z, sigma))
    assert res.nis_mode.shape == (len(t), 3)
    assert not hasattr(res, "nis")
    cv_only = bank.run_single(1, t, Z, H, R, *_seed_state(Z, sigma))
    straight = t < 30
    assert 0.3 < cv_only.nis_mode[straight, 0].mean() < 6.0


def test_the_bank_beats_the_model_that_is_wrong_for_the_manoeuvre():
    """The claim soft switching actually supports: not that a bank beats the best model
    chosen with hindsight, but that it beats the one that is wrong for what happened."""
    t, pos, Z, sigma = _straight_then_turn()
    H, R = _H_R(sigma)
    bank = _bank()
    x0, P0 = _seed_state(Z, sigma)
    res = bank.run(t, Z, H, R, x0, P0)
    cv_only = bank.run_single(1, t, Z, H, R, x0, P0)
    turn = (t >= 35) & (t < 60)
    e_bank = np.linalg.norm(res.x[turn, :2] - pos[turn], axis=1)
    e_cv = np.linalg.norm(cv_only.x[turn, :2] - pos[turn], axis=1)
    assert np.median(e_bank) < np.median(e_cv)


def test_transition_matrix_is_stochastic_and_follows_the_dwell_time():
    pi = transition_matrix(4, dwell_s=10.0, dt_s=1.0)
    assert np.allclose(pi.sum(axis=1), 1.0)
    assert np.all(pi >= 0)
    assert pi[0, 0] == pytest.approx(0.9)            # leaves with probability dt/dwell
    sticky = transition_matrix(3, dwell_s=[2.0, 100.0, 100.0], dt_s=1.0)
    assert sticky[0, 0] < sticky[1, 1]
    with pytest.raises(ValueError):
        transition_matrix(2, dwell_s=0.0, dt_s=1.0)


def test_a_bank_rejects_a_non_stochastic_transition_matrix():
    models = [BankModel("cv", cv_model(dim=2), [0, 1, 2, 3])]
    with pytest.raises(ValueError):
        IMMBank(models, np.array([[0.5]]), n_union=4)
    with pytest.raises(ValueError):
        IMMBank(models, np.eye(2), n_union=4)


def test_bank_model_rejects_an_index_of_the_wrong_length():
    with pytest.raises(ValueError):
        BankModel("cv", cv_model(dim=2), [0, 1, 2])


# ---------------------------------------------------------------------------
# the emitted caches: the properties a consumer relies on
# ---------------------------------------------------------------------------

def _load(name):
    p = DATA_DIR / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"{name} not built")
    return np.load(p, allow_pickle=True)


def test_switching_cache_publishes_a_probability_distribution_and_its_verdict():
    z = _load("07_switching")
    mp = z["mode_prob"]
    assert np.allclose(mp.sum(axis=1), 1.0)
    assert bool(z["mode_prob_rows_sum_to_one"])
    assert mp.shape[1] == len(z["mode_names"]) == z["err_single_m"].shape[0]
    assert z["mode_t_s"].size == mp.shape[0]
    assert z["err_t_s"].size == z["err_single_m"].shape[1]
    # a verdict ships with the quantity that sizes it (the standing gate on this book's
    # caches): the turn rung's boolean must carry its measured lift and its population
    assert "turn_rung_responds_at_any_tuning" in z.files
    assert "tuning_grid_max_lift" in z.files
    assert int(z["n_fixes_turning"]) > 0 and int(z["n_fixes_straight_moving"]) > 0
    # and the verdict must agree with its own arithmetic
    assert bool(z["turn_rung_responds_at_any_tuning"]) == bool(
        float(z["tuning_grid_max_lift"]) > 0.05)


def test_switching_cache_scores_every_row_over_one_span():
    """The bank row and the single-model rows have to cover the same samples, or the
    comparison between them is between two populations."""
    z = _load("07_switching")
    assert z["err_bank_m"].shape == z["err_single_m"][0].shape
    assert z["still_mask"].shape == z["err_t_s"].shape
    lo, hi = float(z["clip_start_s"]), float(z["clip_end_s"])
    assert z["err_t_s"].min() >= lo and z["err_t_s"].max() <= hi
    assert z["mode_t_s"].min() >= lo and z["mode_t_s"].max() <= hi


def test_switching_scores_print_without_looking_ahead():
    """2027-01 errata: the chapter prints the causal medians (0.79 bank, 0.74 best single).
    The joined ones stay in the cache, and both orders agree."""
    z = _load("07_switching")
    assert round(float(z["causal_bank_p50_m"]), 2) == 0.79
    assert round(float(z["causal_best_single_p50_m"]), 2) == 0.74
    assert str(z["causal_best_single_name"]) == "coordinated turn"
    assert z["bank_p50_m"] > z["best_single_p50_m"]
    assert z["causal_bank_p50_m"] > z["causal_best_single_p50_m"]


def test_the_two_car_figures_share_one_frame_and_one_grid():
    """fig:mm-control and fig:mm-classical-zoo draw the same sixty seconds of driving.
    If their frames or grids ever diverge the two figures disagree about where the car
    was, and nothing in either one would show it."""
    zc, zz = _load("07_can_control"), _load("07_classical_zoo")
    assert str(zc["fig_segment_id"]) == str(zz["segment_id"])
    assert np.array_equal(zc["fig_anchor_lat_lon_h"], zz["anchor_lat_lon_h"])
    # the zoo's horizon is a contiguous slice of the control figure's grid
    grid, hz = zc["fig_t_s"], zz["fig_t_s"]
    i = int(np.searchsorted(grid, hz[0]))
    assert np.allclose(grid[i:i + hz.size], hz)


def test_classical_zoo_publishes_an_envelope_per_model_and_its_honesty_column():
    z = _load("07_classical_zoo")
    names = [str(n) for n in z["model_names"]]
    assert len(names) == 4
    n = z["fig_t_s"].size
    for name in names:
        tag = name.replace(" ", "_").replace("-", "_")
        assert z[f"{tag}__xy_m"].shape == (n, 2)
        assert z[f"{tag}__cov_xy_m2"].shape == (n, 2, 2)
        # the published sigmas must BE the eigenvalues of the published covariance
        ev = np.linalg.eigvalsh(z[f"{tag}__cov_xy_m2"])
        assert np.allclose(z[f"{tag}__sigma_major_m"], np.sqrt(np.maximum(ev[:, 1], 0)))
        assert np.allclose(z[f"{tag}__sigma_minor_m"], np.sqrt(np.maximum(ev[:, 0], 0)))
        # and the envelope must actually grow: a flat one means Q never reached it
        assert z[f"{tag}__sigma_major_m"][-1] > z[f"{tag}__sigma_major_m"][0]
        assert float(z[f"{tag}__err_over_sigma"]) == pytest.approx(
            float(z[f"{tag}__final_err_m"]) / float(z[f"{tag}__final_sigma_major_m"]))


def test_classical_zoo_turn_is_confirmed_by_independent_sources():
    """A 140 degree turn in six seconds is large enough to be an attitude fault instead
    of a corner, and every initial state in the figure is drawn from that attitude."""
    z = _load("07_classical_zoo")
    a = float(z["horizon_turn_deg"])
    for k in ("horizon_turn_deg_reference_course", "horizon_turn_deg_filter_velocity"):
        assert abs(float(z[k]) - a) < 10.0, (k, float(z[k]), a)


def test_case_study_tracks_reproduce_the_scored_numbers():
    """The figure's curves and the table's numbers must come from the same runs. Scoring
    the published tracks over the published outage has to return the published P50s --
    if a later change recomputes the tracks separately, this is what catches it."""
    z = _load("07_case_study")
    rows = {r["label"]: r for r in json.loads(str(z["rows_json"]))}
    mask = z["fig_outage_mask"]
    ref = z["fig_ref_xy_m"]
    pairs = [("fig_coast_xy_m", "tracker alone (inertial coast)"),
             ("fig_cv_xy_m", "+ constant-velocity increment"),
             ("fig_learned_raw_xy_m", "+ learned, RAW sigma"),
             ("fig_learned_recal_xy_m", "+ learned, recalibrated sigma"),
             ("fig_full_fix_xy_m", "no outage (reference)")]
    for key, label in pairs:
        e = np.linalg.norm(z[key][mask] - ref[mask], axis=1)
        assert float(np.percentile(e, 50)) == pytest.approx(rows[label]["p50_m"],
                                                            abs=1e-9), label


def test_case_study_tracks_share_one_time_base():
    z = _load("07_case_study")
    n = z["fig_t_s"].size
    for key in [str(k) for k in z["fig_track_keys"]]:
        assert z[key].shape == (n, 2), key
    assert z["fig_ref_xy_m"].shape == (n, 2)
    assert z["fig_outage_mask"].shape == (n,)
    assert len(z["fig_track_keys"]) == len(z["fig_track_labels"])
    t0, t1 = float(z["fig_outage_t0_s"]), float(z["fig_outage_t1_s"])
    assert t1 - t0 == pytest.approx(float(z["outage_s"]))
