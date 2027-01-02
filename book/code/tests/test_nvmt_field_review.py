"""Offline guards for field reviews. No network or optional data required."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import field_review_gsdc as field
import field_review_platforms as platforms


def test_never_build_filter_inputs_from_the_truth_fallback():
    with pytest.raises(field.Unavailable, match="truth"):
        field.observations({"meta": {"receiver_reference": "truth (baseline absent)"}}, 0)


def test_gps_l1_clock_drift_and_epoch_time():
    d = dict(meta={"receiver_reference": "baseline"}, epoch_index=np.array([0, 0, 1]),
             t_gps_s=np.array([100., 101.]), svid=np.array([1, 1, 2]),
             signal_type=np.array(["GPS_L1", "GPS_L5", "GPS_L1"]), elev_deg=np.array([45., 40., 2.]),
             sat_pos_ecef_rx_m=np.ones((3, 3)), sat_vel_ecef_ms=np.zeros((3, 3)),
             corrected_pr_m=np.ones(3), range_rate_ms=np.ones(3) * 5,
             sat_clk_drift_ms=np.full(3, -.1), pr_unc_m=np.ones(3),
             range_rate_unc_ms=np.ones(3), ref_ecef_m=np.zeros((2, 3)))
    raw, _ = field.observations(d, 90)
    np.testing.assert_allclose(raw["range_rate"], [4.9])
    np.testing.assert_allclose(raw["t"], [10.])


def test_partial_epoch_selection_has_no_off_by_one_or_input_mutation():
    raw = dict(t=np.repeat([19., 20., 39., 40.], 5), sat=np.tile(np.arange(5), 4),
               pr_std=np.tile([10., 2., 4., 1., 3.], 4))
    thin = field.restrict(raw, 0, 3)
    for t in [20., 39.]:
        np.testing.assert_array_equal(thin["sat"][thin["t"] == t], [1, 3, 4])
    np.testing.assert_array_equal(field.restrict(raw, 0, 0)["t"], np.repeat([19., 40.], 5))
    assert len(raw["t"]) == 20


def test_doppler_position_independent_receiver_speed_with_clock_drift():
    u = np.r_[np.eye(3), -np.eye(3)]
    vel = np.array([3., -4., 0.])
    sat_v = np.broadcast_to([4., 7., 3.], u.shape)
    raw = dict(t=np.zeros(6), sat_pos=u * 2e7, sat_vel=sat_v,
               range_rate=(u * (sat_v - vel)).sum(axis=1) + 1.75, rr_std=np.ones(6))
    _, speed = field.doppler(raw, np.zeros_like(u))
    np.testing.assert_allclose(speed, [5.])


def test_common_grid_no_truth_extrapolation():
    def data(t):
        return dict(t_gps_s=t, lat_deg=0*t, lon_deg=0*t, ecef_m=field.gsdc.llh_to_ecef(0*t, 0*t, 0*t))
    t = np.arange(1., 60.)
    tr = SimpleNamespace(time=t, lat=0*t, lon=0*t, alt=0*t)
    stats = field.score({"tight": tr}, data(np.arange(61.)), data(np.arange(2., 62.)), 0, 0)
    assert stats["epochs"] == 58 and stats["middle_epochs"] == 20
    assert stats["whole"]["tight"]["p90"] == 0


def test_withheld_px4_positions_never_reach_the_tracker(monkeypatch):
    t = np.arange(70.)
    gps = dict(t=t, lat=48 + (t == 45) * .01, lon=0*t + 2, alt=0*t)

    def run(cfg, imu, gps):
        assert not np.any((gps["t"] >= 40) & (gps["t"] < 60))
        return SimpleNamespace(time=t, heading_std_deg=0*t, located=t >= 0, position_ned=np.zeros((len(t), 3)),
                               origin=(48., 2., 0.), flag_counts={})

    monkeypatch.setattr(platforms.nvmt, "run", run)
    result = platforms.replay("boat_gps", {"imu": {"t": t}, "gps": gps}, gps)
    assert result["withheld"] == result["comparisons"] == 20


def test_platform_input_identity_checked_before_loading(tmp_path):
    (tmp_path / platforms.NCLT).write_bytes(b"changed")
    with pytest.raises(ValueError, match="Unexpected content"):
        platforms.source(tmp_path, platforms.NCLT, False)


def test_gps_baseline_cannot_use_a_fix_before_receipt():
    cfg = platforms.nvmt.Config.setup("boat_gps")
    t = np.arange(3.)
    data = dict(t=t, arrival=np.array([0., 1., 3.]), lat=48+t/111111, lon=2+0*t, alt=0*t)
    changed = dict(data, lat=data["lat"] + np.array([0., 0., 3/111111]))
    query = np.array([1., 1.5, 2., 2.99, 3.])
    a, _ = platforms.gps_only(cfg, data, query)
    b, _ = platforms.gps_only(cfg, changed, query)
    np.testing.assert_allclose(a[:-1], b[:-1])
    assert np.linalg.norm(a[-1] - b[-1]) > .01


def test_stored_field_reports_do_not_silently_drop_cases():
    import json
    root = Path(__file__).resolve().parents[1] / "examples/results"
    gsdc = json.loads((root / "field-review-gsdc.json").read_text())
    assert set(gsdc["records"]) == {ref.key for ref in field.gsdc.SUBSET}
    scored = [r for r in gsdc["records"].values() if "excluded" not in r]
    assert len(scored) == 7
    for r in scored:
        assert 50 <= r["epochs"] <= 61
        assert 15 <= r["middle_epochs"] <= 21
        assert r["diagnostics"]["three"]["epochs_partial"] >= 15
        for d in r["diagnostics"].values():
            assert d["initial_codes"] >= 5
            assert d["codes_accepted"] + d["codes_rejected"] == d["codes_offered"]
            hist = d["epochs_by_accepted_codes"]
            assert sum(int(n) * k for n, k in hist.items()) == d["codes_accepted"]
            assert sum(k for n, k in hist.items() if int(n) < 4) == d["epochs_below_four_accepted"]
        for arm in ("all_l1", "three", "none", "competition_wls"):
            for group in ("whole", "middle"):
                stats = r[group][arm]
                assert 0 <= stats["p50"] <= stats["p90"] <= stats["max"] < np.inf
    hardware = json.loads((root / "field-review-platforms.json").read_text())
    assert hardware["version"] == gsdc["version"]
    assert set(hardware["records"]) == set(platforms.FILES)
    robot = hardware["records"][platforms.NCLT]
    assert robot["observed"]["comparisons"] > 700
    assert [g["gap_start_s"] for g in robot["additional_gaps"]] == [140, 240]
    for r in hardware["records"].values():
        assert r["withheld"] and r["comparisons"]
        for label in ("horizontal_disagreement_m", "gps_only_disagreement_m"):
            assert 0 <= r[label]["p50"] <= r[label]["p90"] < np.inf
