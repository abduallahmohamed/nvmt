"""Ch2 case study: the seed rule, and what the committed caches say about the gate.

Until 2026-12-14 the gate switched on after a fixed 6 s. On BROAD trial 28 the
estimate was then about 47 uT off, so the gate rejected 87 % of the samples, nearly
all of them good, and the case study printed that as protection.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
DATA = CODE.parent / "figures" / "data"
_spec = importlib.util.spec_from_file_location("mag_cal", CODE / "02_mag_online_calibration.py")
mc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mc)
FS = 50.0


def _field(n, turning, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / FS
    a, e = (1.1 * t, 1.2 * np.sin(0.7 * t)) if turning else (0 * t, 0 * t)
    u = np.column_stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    return 44.0 * u + np.array([5.0, -3.0, 2.0]) + rng.normal(0, 0.3, (n, 3))


def test_rule_releases_on_a_turning_device_with_a_good_estimate():
    m = _field(2000, True)
    b = mc.online_hard_iron(m)["bias"]
    i, move, cov = mc.seed_index(m, b, FS)
    assert i >= mc.SETTLE_WIN_S * FS
    assert move < mc.SETTLE_TOL_UT and cov >= mc.COVERAGE_MIN
    assert np.linalg.norm(b[i] - [5.0, -3.0, 2.0]) < 1.0


def test_rule_never_releases_on_a_still_device():
    m = _field(2000, False)
    b = mc.online_hard_iron(m)["bias"]
    assert mc.seed_index(m, b, FS)[0] is None
    # the estimate HAS stopped moving, so only the coverage limb holds the gate off
    assert np.linalg.norm(b[-250:] - b[-1], axis=1).max() < mc.SETTLE_TOL_UT


def test_rule_is_causal():
    m = _field(2000, True)
    i, _, _ = mc.seed_index(m, mc.online_hard_iron(m)["bias"], FS)
    late = m.copy()
    late[i + 1:] += 40.0
    assert mc.seed_index(late, mc.online_hard_iron(late)["bias"], FS)[0] == i


@pytest.fixture(scope="module")
def z():
    return np.load(DATA / "02_seed_sweep.npz", allow_pickle=False)


def _row(z, prefix):
    return [str(t)[:2] for t in z["trials"]].index(prefix)


def test_gate_under_the_rule_beats_gate_off_on_trial_28(z):
    a = _row(z, "28")
    assert z["err_gated_uT"][a] < z["err_gateoff_uT"][a]
    assert z["normresid_gated_p50"][a] < z["normresid_gateoff_p50"][a]
    # gate-off lies outside the undisturbed trials' spread, the gated run inside it
    assert z["err_gated_uT"][a] < z["b_ref_spread_uT"].max() < z["err_gateoff_uT"][a]


def test_trial_29_is_a_tie_and_must_not_be_reported_as_a_win(z):
    """The gated run ends slightly FURTHER from the reference than gate-off. Both lie
    inside the reference's spread. If this flips, the printed finding must change."""
    a = _row(z, "29")
    assert z["err_gated_uT"][a] > z["err_gateoff_uT"][a]
    assert z["err_gated_uT"][a] < z["b_ref_spread_uT"].max()


def test_undisturbed_trials_are_left_alone(z):
    u = np.isin(z["roles"], ["rule", "heldout"])
    assert z["seed_rule_released"].all()
    assert (z["gated_frac"][u] < 0.001).all()
    assert (np.abs(z["err_gated_uT"] - z["err_gateoff_uT"])[u] < 0.01).all()


def test_the_rule_waits_longer_than_every_derailing_seed(z):
    for n, safe in zip(z["sweep_trials"], z["sweep_shortest_safe_seed_s"]):
        assert z["seed_rule_s"][list(z["trials"]).index(n)] > safe


def test_the_six_second_seed_rejected_good_samples(z):
    a = _row(z, "28")
    assert z["gated_frac_seed6"][a] > 0.8
    assert z["rejected_on_ref_sphere_frac_seed6"][a] > 0.9
    assert z["rejected_on_ref_sphere_frac"][a] < 0.1


def test_figure_cache_and_sweep_cache_agree(z):
    b = np.load(DATA / "02_bias_vs_transient.npz", allow_pickle=True)
    for tag, t in (("hard", "36"), ("trans", "28")):
        a = _row(z, t)
        np.testing.assert_array_equal(b[f"{tag}_b_online_final_uT"], z["b_gated_uT"][a])
        np.testing.assert_array_equal(b[f"{tag}_b_gateoff_final_uT"], z["b_gateoff_uT"][a])
        assert float(b[f"{tag}_gated_frac"]) == z["gated_frac"][a]
        assert float(b[f"{tag}_warmup_s"]) == z["seed_rule_s"][a]
