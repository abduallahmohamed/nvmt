"""Pins the ONE synthetic barometer (`sim.baro_scenario`, owner simulation-expert) to its
published cache, so a refactor cannot silently change the numbers `06_baro.py` scores."""
from pathlib import Path
import sys

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
from sim.baro_scenario import simulate_baro_on_tracker_truth, hypsometric_height   # noqa: E402

DATA = CODE.parent / "figures" / "data"


def test_explicit_call_reproduces_the_fast_cache_bit_exact():
    fast, real = DATA / "06_baro_synthetic_fast.npz", DATA / "06_baro_real.npz"
    if not fast.exists() or not real.exists():
        pytest.skip("baro caches not built")
    z = np.load(fast, allow_pickle=True)
    sigma = float(np.load(real)["pressure_white_noise_rms_pa"])
    out = simulate_baro_on_tracker_truth(20260714, 60.0, sigma)
    for k, v in out.items():
        assert np.array_equal(np.asarray(v), z[k]), k


def test_truth_decomposition_closes():
    out = simulate_baro_on_tracker_truth(7, 20.0, 0.0, quantum_pa=0.0)
    # with zero noise and no quantum, baro height = truth + injected bias exactly
    r = out["baro_height_rel_m"] - out["h_true_m"] - out["b_h_true_m"]
    assert np.max(np.abs(r)) < 1e-9
    assert np.allclose(out["b_p_true_pa"], out["weather_p_true_pa"] + out["transient_p_true_pa"])
    assert out["baro_seed"] == 7 + 1000


def test_hypsometric_sign():
    assert hypsometric_height(101300.0, 101325.0) > 0          # lower pressure reads higher
