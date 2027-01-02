"""Offline checks for pressure diagnostics and paired quadrotor replays."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import field_sensitivity as review
from sim.baro import height_to_pressure_pa


def sample():
    t = np.arange(100., 201.)
    height = 40 + (t - t[0]) / 2
    return dict(imu=dict(t=t), gps=dict(t=t, arrival=t + 0.11, alt=height, v_acc=np.ones(len(t))),
                baro=dict(t=t, arrival=t + 0.01, value=height_to_pressure_pa(height + 250) / 100))


def test_measurement_time_separates_pressure_arms_and_gps_cutoff():
    src = sample()
    src["gps"]["arrival"][39] = 140.1
    for mode, period in (("all", (100, 160)), ("before_only", (100, 140)), ("gap_only", (140, 160))):
        trial = review.inputs(src, 140, 160, mode)
        np.testing.assert_array_equal(trial["baro"]["t"], np.arange(*period))
        np.testing.assert_array_equal(trial["gps"]["t"], np.arange(100, 140))
        assert trial["gps"]["arrival"][-1] == 140.1
        assert trial["imu"]["t"][-1] == 159
    assert "baro" not in review.inputs(src, 140, 160, "none")
    assert src["gps"]["t"][-1] == src["baro"]["t"][-1] == 200


def test_constant_pressure_datum_offset_and_short_spike_do_not_trigger_warning():
    streams = sample()
    assert review.pressure_check(streams, 0.5)["peak_abs_change_m"] == 0
    streams["gps"]["alt"][30:35] += 10
    result = review.pressure_check(streams, 0.5)
    assert result["peak_abs_change_m"] == 10
    assert result["warning"] is None


def test_continuous_disagreement_requires_support_and_respects_reported_uncertainty():
    streams = sample()
    streams["gps"]["alt"][30:36] -= 10
    result = review.pressure_check(streams, 0.5)
    assert result["flagged_intervals_s"] == [[30, 35]]
    assert result["warning"]
    streams["gps"]["v_acc"][32] = 5
    assert not review.pressure_check(streams, 0.5)["flagged_intervals_s"]
    streams["gps"]["v_acc"][32] = 1
    streams["baro"] = review.platforms.take(streams["baro"], streams["baro"]["t"] != 132)
    assert not review.pressure_check(streams, 0.5)["flagged_intervals_s"]


def test_pressure_check_rejects_misaligned_or_unordered_clocks():
    streams = sample()
    streams["baro"]["t"] = streams["baro"]["t"] + 500
    with pytest.raises(ValueError, match="No paired"):
        review.pressure_check(streams, 0.5)
    streams["baro"]["t"] = streams["baro"]["t"][::-1]
    with pytest.raises(ValueError, match="increasing"):
        review.pressure_check(streams, 0.5)


def test_paired_arms_only_see_prefix_references_score_last_available_state(monkeypatch):
    streams = sample()
    streams["gps"]["t"] = streams["gps"]["t"] + 0.05
    streams["imu"]["t"] = np.arange(100., 201., 0.25)

    def run(cfg, **inputs):
        assert inputs["gps"]["t"][-1] < 140
        t = inputs["imu"]["t"]
        return SimpleNamespace(time=t, heading_std_deg=np.ones(len(t)))

    def pair(track, ref, ix, k, cfg, gps):
        np.testing.assert_array_equal(track.time[ix[k]], np.arange(140, 160))
        np.testing.assert_allclose(ref["t"][k], np.arange(140, 160) + 0.05)
        return dict(gps_only_disagreement_m={"p90": 1}, horizontal_disagreement_m={"p90": 2})

    monkeypatch.setattr(review.nvmt, "run", run)
    monkeypatch.setattr(review.platforms, "pair", pair)
    result = review.replay(streams, 40)
    assert result["comparisons"] == 20
    assert {(r["start_heading"], r["pressure"]) for r in result["cases"]} == {
        ("auto", "all"), ("auto", "none"), ("unknown", "all"), ("unknown", "none"),
        ("auto", "before_only"), ("auto", "gap_only")}
