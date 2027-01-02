"""Guard the stationary-start protocol without downloading phone data."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
sys.path.insert(0, str(EXAMPLES))
import stationary_review as review


def test_start_requires_contiguous_slow_and_fast_solves():
    t = np.arange(220.)
    speed = np.full(len(t), 8.)
    speed[10:20] = 0.             # inside the mounting interval
    speed[121:126] = 0.
    speed[130:137] = .5
    speed[139] = 2.              # 137-138 is only a two-epoch burst
    keep = t != 123              # breaks the earlier stop
    assert review.select(t[keep], speed[keep], 120., 219.) == (130., 140.)
    with pytest.raises(review.field.Unavailable):
        review.select(t[keep], speed[keep], 120., 189.)
    with pytest.raises(review.field.Unavailable):
        review.select(t, np.zeros_like(t), 120., 219.)


def test_mount_uses_only_prior_samples(monkeypatch):
    t = np.arange(200.)
    v = np.where((t >= 125) & (t < 133), 0., 8.)
    monkeypatch.setattr(review.field, "doppler", lambda raw, rx: (t, v))

    def fit(imu, stamp, velocity):
        np.testing.assert_array_equal(stamp, np.arange(120.))
        np.testing.assert_array_equal(velocity[:, 0], v[:120])
        assert imu.t.max() < 120
        return dict(R_dev_to_frd=np.eye(3), corr_forward=.7)

    monkeypatch.setattr(review.gsdc, "estimate_device_to_frd", fit)
    ti = np.arange(2000) / 10
    data = np.ones((len(ti), 3))
    imu = review.IMUSample(ti, data, data.copy(), fs_hz=10)
    start, move, corr, stream, obs = review.prepare(imu, {"t": t}, None)
    assert (start, move, corr) == (125., 133., .7)
    assert stream["t"].min() >= start - .1
    np.testing.assert_array_equal(obs["t"], np.arange(125., 186.))


def test_score_matches_reference_epochs_and_wraps_course():
    t = np.arange(61.)
    truth = dict(t_gps_s=t+1000, speed_ms=np.where(t < 10, .1, 5.), course_deg=t*0+1,
                 ecef_m=review.gsdc.llh_to_ecef(t*0, t*0, t*0), lat_deg=t*0, lon_deg=t*0)

    def track(x):
        return SimpleNamespace(time=x, heading_deg=x*0+359, lat=0*x, lon=0*x, alt=0*x)

    stats = review.score({"full": track(t), "loss": track(t[1:-1])}, truth, 1000, 0., 10.)
    assert stats["epochs"] == dict(rest=9, moving=50, loss=20)
    for e in stats["errors"].values():
        assert e["moving_course_deg"]["max"] == 2.
        assert e["horizontal_m"]["loss"]["max"] == 0.


def test_recorded_stationary_pairs_are_complete():
    report = json.loads((EXAMPLES / "results/stationary-review.json").read_text())
    assert set(report["records"]) == {r.key for r in review.gsdc.SUBSET}
    scored = [r for r in report["records"].values() if "errors" in r]
    assert len(scored) == 8
    for r in scored:
        assert r["movement_after_s"] <= 40 and r["withheld_epochs"] > 0
        assert r["epochs"]["rest"] and r["epochs"]["moving"]
        assert r["epochs"]["loss"] >= 18
        a, b = r["diagnostics"]["all_l1"], r["diagnostics"]["loss_20s"]
        assert a["heading_observed"] is b["heading_observed"] is False
        assert a["time_to_first_fix_s"] == b["time_to_first_fix_s"]
        assert a["tilt_lookahead_s"] == b["tilt_lookahead_s"]
        for scores in r["errors"].values():
            for group in ("rest", "moving", "loss"):
                stats = scores["horizontal_m"][group]
                assert 0 <= stats["p50"] <= stats["p90"] <= stats["max"] < np.inf
