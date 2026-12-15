"""Smoke test: the `sim` package imports cleanly and exposes its documented
public API (book/code/sim/__init__.py docstring)."""
import numpy as np


def test_import_public_api():
    from sim import units, schema, imu_model, mag_model, rotations, scenarios, allan, wmm, metrics, cache, config
    from sim.schema import IMUSample, MagSample, DatasetNotFoundError
    from sim.loaders import load_tumvi_imu_static, load_tumvi_imu_calib, load_uliss_track

    assert hasattr(units, "G0")
    assert hasattr(scenarios, "static_log")
    assert hasattr(allan, "overlapping_allan_deviation")


def test_units_roundtrip():
    from sim import units
    x = np.array([1.0, -2.0, 3.0])
    assert np.allclose(units.radps_to_dps(units.dps_to_radps(x)), x)
    assert np.allclose(units.ms2_to_ug(units.ug_to_ms2(x)), x)
    assert np.allclose(units.radps_to_dph(units.dph_to_radps(x)), x)


def test_metrics_summarize_is_non_naive():
    from sim.metrics import summarize
    errs = np.array([1.0, 2.0, 3.0, 4.0, 100.0])
    s = summarize(errs)
    # a non-naive report exposes P50/P90/mean/max distinctly (the whole point
    # of the book's metrics convention -- a bare mean would hide the P90/max
    # long tail)
    assert s.p50 < s.p90 <= s.max
    assert s.mean != s.p50
