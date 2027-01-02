"""Checks of the external evaluation methodology."""
import sys
from pathlib import Path

import numpy as np
import pytest

import nvmt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import forecast_review as F
import pedestrian_review as P
import road_review as R
import external_forecast as E


def test_vertical_mount_warning_is_specific_to_vehicle_forward():
    t = np.arange(700) / 100
    imu = dict(t=t, accel=np.tile([0, 9.81, 0], (len(t), 1)), gyro=np.zeros((len(t), 3)))

    def check(setup, axes):
        return nvmt.check(nvmt.Config.setup(setup, imu={"axes": axes}), imu=imu)

    key = "vehicle forward axis"
    assert key in check("car_gps", "phone").names("warning")
    assert key not in check("car_gps", "FRD").names("warning")
    assert key not in check("walk_gps", "phone").names("warning")


def test_matched_forecasts_and_no_extrapolation():
    t = np.arange(9.)
    xy = np.c_[3*t, 4*t]
    q = np.array([1., 2.])
    a = q[:, None] + F.HORIZONS
    exact = np.stack([3*a, 4*a], axis=2)
    errors = F.score(t, xy, q, {"cv": exact, "offset": exact + [3, 4]})
    for key in map(str, F.HORIZONS):
        assert errors["cv"][key]["max_m"] == 0
        assert errors["offset"][key]["p90_m"] == 5
    with pytest.raises(ValueError):
        F.score(t, xy, q, {"cv": exact[:1]})
    with pytest.raises(ValueError):
        F.score(t, xy, q+4, {"cv": exact})
    assert E.supported(t, a[0])
    assert not E.supported(np.delete(t, 2), a[0])


def test_prediction_order_leaves_filter_unchanged():
    tr = nvmt.Config.setup("walk_gps").tracker()
    for i in range(401):
        if i % 100 == 0:
            tr.add_gps(i/100, 48 + i/1e7, 2, 20)
        tr.add_imu(i/100, [0., 0., 0.], [0., 0., 9.81])
    models = F.MODELS[:-1]
    saved = tr.forecast
    p = tr.engine.state.P.copy()
    first, last = F.predict_all(tr, models), F.predict_all(tr, reversed(models))
    for k in models:
        np.testing.assert_array_equal(first[k], last[k])
    np.testing.assert_array_equal(tr.engine.state.P, p)
    assert tr.forecast == saved


def test_gap_boundaries_and_axis_coverage():
    np.testing.assert_array_equal(P.gap(np.array([59., 60., 89., 90., 180.])), [False, True, True, False, True])
    e = np.array([[0., 2.], [5., 8.]])
    s = np.ones_like(e)
    scores = R.statistics(e, s, 2*s, np.array([True, False]))
    assert scores["raw_coverage"] == .5 and scores["transfer_coverage"] == 1.
    assert scores["p90_m"] == 2.
