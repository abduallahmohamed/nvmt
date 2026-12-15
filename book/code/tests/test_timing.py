"""Behavioral timing checks; no committed cache is rewritten by these tests."""
from pathlib import Path
import json
import os
import subprocess
import sys
import numpy as np
import pytest
from timing import Event, GaussianState, LinearMotion, ReplayFilter, HistoricalKF, chronological
from timing.core import scalar_witness
from timing.experiments import linear_fixture, run_linear, prepare_uliss, run_online, available_reference

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT/'book/figures/data/06_uliss_track_real.npz'


def event(eid, epoch, arrival, z, sensor='position'):
    return Event(eid, sensor, epoch, arrival, np.array([z]), np.array([[.25]]), sensor)


def test_continuous_white_acceleration_interval_split():
    m = LinearMotion(.7)
    F1, Q1 = m.matrices(.003)
    F2, Q2 = m.matrices(.002)
    F, Q = m.matrices(.005)
    np.testing.assert_allclose(F2 @ F1, F, atol=1e-15)
    np.testing.assert_allclose(F2 @ Q1 @ F2.T+Q2, Q, atol=1e-15)
    # An independent constant-acceleration-per-interval covariance is a different
    # model and must not quietly substitute for continuous white acceleration.
    B = np.array([.005**2/2, .005])
    assert not np.allclose(.7*np.outer(B, B), Q, atol=1e-10)


def test_scalar_clone_marginal_and_conditional_are_different():
    d = scalar_witness()
    np.testing.assert_allclose(d['posterior_mean_m'], [.8, .8])
    np.testing.assert_allclose(d['posterior_covariance_m2'], [[1.8, .8], [.8, .8]])
    assert d['marginal_variance_m2'] == pytest.approx(1.8)
    assert d['conditional_variance_m2'] == pytest.approx(1.)
    assert d['information_marginal_variance_m2'] == pytest.approx(1.8)
    assert d['information_marginal_mean_m'] == pytest.approx(.8)
    assert d['zero_cross_current_correction_m'] == 0.


def test_replay_includes_intervening_correction_and_prevents_duplicates():
    model = LinearMotion(.2)
    prior = GaussianState(np.zeros(2), np.eye(2))
    grid = np.arange(0., 2.01, .1)
    late = event('past', .5, 1.5, 4.)
    later = event('velocity', 1., 1., -2., 'velocity')
    filt = ReplayFilter(model, prior, 0., grid, 2.)
    filt.advance(1., [later])
    filt.advance(1.5, [late])
    correct, _, _, _ = chronological(model, prior, 0., 1.5, [late, later], grid)
    # Deliberately broken IMU-only replay omits the already-arrived correction.
    broken, _, _, _ = chronological(model, prior, 0., 1.5, [late], grid)
    np.testing.assert_allclose(filt.state.mean, correct.mean, atol=1e-12)
    np.testing.assert_allclose(filt.state.covariance, correct.covariance, atol=1e-12)
    assert np.linalg.norm(broken.mean-correct.mean) > 1.
    before = filt.state.copy()
    filt.advance(1.5, [late])
    np.testing.assert_array_equal(filt.state.mean, before.mean)
    np.testing.assert_array_equal(filt.state.covariance, before.covariance)
    assert filt.audit[-1][2] == 'duplicate'
    assert filt.admitted == {'past', 'velocity'}
    assert filt.total_updates == 3  # first later, then late AND later


def test_history_drop_logged_and_checkpoint_payload_bounded():
    model = LinearMotion()
    prior = GaussianState(np.zeros(2), np.eye(2))
    grid = np.arange(0., 10.01, .1)
    f = ReplayFilter(model, prior, 0., grid, .5)
    for now in grid:
        f.advance(now)
    f.advance(10., [event('too_old', 8., 10., 0.)])
    assert f.audit[-1][2] == 'outside_history'
    assert not f.admitted
    assert f.peak_checkpoints <= 8
    assert f.base_time >= 9.3


def test_arrival_permutations_equal_same_available_information():
    model = LinearMotion()
    prior = GaussianState(np.zeros(2), np.eye(2))
    grid = np.linspace(0, 2, 21)
    a = event('a', .4, 1.3, 1.)
    b = event('b', .9, 1.3, 2.)
    c = event('independent_same_time', .4, 1.3, -.5, 'velocity')
    states = []
    for ordering in [[a,b,c], [c,a,b], [b,c,a]]:
        f = ReplayFilter(model, prior, 0., grid, 2.)
        # Separate delivery calls at one output epoch stress rollback ordering.
        for ev in ordering:
            f.advance(1.3, [ev])
        states.append(f.advance(2.).copy())
    for s in states[1:]:
        np.testing.assert_allclose(s.mean, states[0].mean, atol=1e-12)
        np.testing.assert_allclose(s.covariance, states[0].covariance, atol=1e-12)


def test_clone_birth_singular_then_updates_history_and_marginalizes():
    m = LinearMotion()
    p = GaussianState(np.zeros(2), np.eye(2))
    h = HistoricalKF(m, p, 0., [.2, .4], .5)
    h.advance(.2)
    assert np.linalg.matrix_rank(h.state.covariance, tol=1e-10) == 2
    h.advance(.4)
    old_mean = h.state.mean.copy()
    h.advance(.4, [event('old', .2, .4, 1.)])
    assert np.linalg.norm(h.state.mean[:2]-old_mean[:2]) > 0
    assert np.linalg.norm(h.state.mean[2:4]-old_mean[2:4]) > 0
    before = h.state.copy()
    h.advance(.8)
    # Old .2 clone is removed; .4 clone survives. Its mean and covariance marginal
    # are unchanged by current-only propagation and removal of the other node.
    assert h.times == [.4]
    np.testing.assert_allclose(h.state.mean[2:], before.mean[4:])
    np.testing.assert_allclose(h.state.covariance[2:, 2:], before.covariance[4:, 4:])


def test_linear_full_mean_and_covariance_match_fresh_available_reference():
    data = run_linear(3.)
    for i in [0,1]:
        np.testing.assert_allclose(data['mean'][i], data['available_reference_mean'], atol=1e-9)
        np.testing.assert_allclose(data['covariance'][i], data['available_reference_covariance'], atol=1e-9)
        assert np.linalg.eigvalsh(data['covariance'][i]).min() > 0
    assert data['duplicate_delivery_count'] == 1
    assert 'velocity005' in data['replay_trace_physical_ids']


def test_clock_policy_future_and_backward():
    m = LinearMotion()
    f = ReplayFilter(m, GaussianState(np.zeros(2), np.eye(2)), 0., np.linspace(0,2,21))
    f.advance(1., [event('future', 1.5, .9, 0.)])
    assert f.audit[-1][2] == 'future_timestamp'
    with pytest.raises(ValueError, match='backward'):
        f.advance(.8)
    with pytest.raises(ValueError, match='not available'):
        f.advance(1., [event('unavailable', .8, 1.2, 0.)])


def test_real_shared_adapter_replay_vs_available_reference_and_psd():
    z, model, prior, events, output, grid, delivery_grid = prepare_uliss(SOURCE, 12.)
    result = run_online(model, prior, events, output, grid, delivery_grid, 3., 'replay')
    ref, refcov, _, indices, deltas = available_reference(model, prior, events, output, grid)
    np.testing.assert_allclose(result['mean'], ref, atol=1e-8)
    np.testing.assert_allclose(result['covariance'], refcov, atol=1e-8)
    assert np.max(deltas) < 1e-8
    assert np.linalg.eigvalsh(result['covariance']).min() > 0
    # Sensor values preserved; bootstrap not re-updated.
    assert events[0].event_id == 'navpvt0001'
    np.testing.assert_array_equal(events[0].values[:3], z['gnss_pos_ned_m'][1])
    assert result['estimator'].admitted == {e.event_id for e in events}


def test_fast_emitter_redirects_and_emits_readable_provenance(tmp_path):
    committed = {p.name:p.read_bytes() for p in (ROOT/'book/figures/data').glob('10_timing_*')}
    env = dict(os.environ, NVMT_FAST='1', NVMT_DATA_DIR=str(tmp_path), OPENBLAS_NUM_THREADS='1')
    subprocess.run([sys.executable, str(ROOT/'book/code/10_timing_fusion.py')], env=env,
                   cwd=tmp_path, check=True, capture_output=True, text=True, timeout=120)
    for name in ['scalar', 'linear', 'uliss']:
        z = np.load(tmp_path/f'10_timing_{name}_fast.npz', allow_pickle=False)
        assert z['span'].item()
        json.loads(z['definitions_json'].item())
        json.loads(z['how_to_read_json'].item())
        meta = json.loads(z['provenance_json'].item())
        assert meta['fast']
        assert meta['working_tree_sources']
    for name, before in committed.items():
        assert (ROOT/'book/figures/data'/name).read_bytes() == before


@pytest.mark.parametrize('policy', ['replay', 'wrong', 'drop_late'])
@pytest.mark.parametrize('now', [0., 1.])
def test_repeated_same_epoch_noops_and_duplicates_do_not_grow_numeric_history(policy, now):
    model = LinearMotion()
    prior = GaussianState(np.zeros(2), np.eye(2))
    f = ReplayFilter(model, prior, 0., np.arange(0., 2.01, .1), 1., policy)
    fix = event('same', now, now, 2.)
    f.advance(now, [fix])
    before = f.state.copy()
    count, peak_count = len(f.checkpoints), f.peak_checkpoints
    payload = sum(s.nbytes for _, s in f.checkpoints)+f.base_state.nbytes
    peak_payload = f.peak_payload_bytes
    work = f.total_propagations, f.total_updates
    for _ in range(100):
        f.advance(now)
        f.advance(now, [fix])
    np.testing.assert_array_equal(f.state.mean, before.mean)
    np.testing.assert_array_equal(f.state.covariance, before.covariance)
    assert len(f.checkpoints) == count
    assert f.peak_checkpoints == peak_count
    assert sum(s.nbytes for _, s in f.checkpoints)+f.base_state.nbytes == payload
    assert f.peak_payload_bytes == peak_payload
    assert (f.total_propagations, f.total_updates) == work
    assert f.last_work == (0, 0)
    assert sum(a[2]=='duplicate' for a in f.audit) == 100


@pytest.mark.parametrize('epoch', [.5, 1.])
def test_unique_same_time_observations_still_update_without_duplicate_checkpoints(epoch):
    model = LinearMotion()
    prior = GaussianState(np.zeros(2), np.eye(2))
    grid = np.arange(0., 2.01, .1)
    f = ReplayFilter(model, prior, 0., grid, 1.)
    a, b = event('a', epoch, 1., 1.), event('b', epoch, 1., 3.)
    f.advance(1., [a])
    before = f.state.copy()
    count = len(f.checkpoints)
    snapshot_bytes = sum(s.nbytes for _, s in f.checkpoints)
    payload = f.peak_payload_bytes
    f.advance(1., [b])
    expected, _, _, _ = chronological(model, prior, 0., 1., [a,b], grid)
    np.testing.assert_allclose(f.state.mean, expected.mean, atol=1e-12)
    np.testing.assert_allclose(f.state.covariance, expected.covariance, atol=1e-12)
    assert np.linalg.norm(f.state.mean-before.mean) > .1
    assert len(f.checkpoints) == count
    assert len({t for t, _ in f.checkpoints}) == count
    assert sum(s.nbytes for _, s in f.checkpoints) == snapshot_bytes
    assert f.peak_payload_bytes == payload+b.values.nbytes+b.covariance.nbytes+16
    assert f.admitted == {'a', 'b'}
