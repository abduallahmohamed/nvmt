"""Offline controls for GSDC exploratory clock probes."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from test_nvmt_regressions import _ranges

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
sys.path.insert(0, str(EXAMPLES))
import clock_review as review


def test_rate_probe_retains_velocity_codes_and_unsolved_epochs():
    parts = [_ranges(t=0.), _ranges([0, 1, 2], t=1.), _ranges(t=2.)]
    obs = {k: np.concatenate([part[k] for part in parts]) for k in parts[0]}
    obs.update(pr_std=np.full(15, 2.), rr_std=np.full(15, 0.5))
    obs["pseudorange"] += 10 + 3 * obs["t"]
    original = obs["range_rate"].copy()
    obs["range_rate"] += 2 - 4 * obs["t"]
    saved = {k: x.copy() for k, x in obs.items()}
    probe, info = review.rate_probe(obs)
    assert info["solved_epochs"] == 2 and info["unchanged_epochs"] == 1
    assert info["code_bias_slope_m_per_s"] == pytest.approx(3.)
    assert info["median_doppler_drift_m_per_s"] == pytest.approx(-2.)
    for name, data in saved.items():
        np.testing.assert_array_equal(obs[name], data)
        if name != "range_rate":
            np.testing.assert_array_equal(probe[name], data)
    solved = obs["t"] != 1
    np.testing.assert_allclose(probe["range_rate"][solved], original[solved], atol=1e-7)
    np.testing.assert_array_equal(probe["range_rate"][~solved], saved["range_rate"][~solved])


def test_saved_clock_controls_match_moving_review():
    reports = EXAMPLES / "results"
    field = json.loads((reports / "field-review-gsdc.json").read_text())
    review_data = json.loads((reports / "clock-review.json").read_text())
    assert review_data["version"] == field["version"]
    assert review_data["records"].keys() == field["records"].keys()
    for trace, record in review_data["records"].items():
        expected = field["records"][trace]
        if "excluded" in expected:
            assert record == expected
            continue
        for key in ("start_gps_s", "mount_correlation", "epochs", "middle_epochs"):
            assert record[key] == expected[key]
        for segment in ("whole", "middle"):
            for arm in ("all_l1", "competition_wls"):
                assert record[segment][arm] == expected[segment][arm]
        diag = record["diagnostics"]
        assert diag["no_gate"]["codes_rejected"] == 0
        for key, value in diag["all_l1"].items():
            assert expected["diagnostics"]["all_l1"][key] == value
        for arm in ("all_l1", "no_gate", "subtract_drift"):
            d = diag[arm]
            assert d["codes_offered"] == diag["all_l1"]["codes_offered"]
            assert d["codes_accepted"] + d["codes_rejected"] == d["codes_offered"]
            assert np.isfinite(record["whole"][arm]["p90"])
