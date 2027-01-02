"""Cross-component regression cases for the January integration review."""
import numpy as np
import pytest

import nvmt
from nvmt_data import CARS, PERSON, WALKS, car, rows, walk
from test_nvmt_regressions import _ranges, still_imu


def test_clock_sync_csv_offset_drift_and_separate_arrival(tmp_path):
    # Timestamp clock gains 100 ppm. Receipt stamps use a different epoch.
    spec = {
        "clock": {"sensor_s": [300.0, 400.01, 500.02], "reference_s": [0.0, 100.0, 200.0]},
        "arrival_clock": {"sensor_s": [900.0], "reference_s": [0.0]},
        "time_unit": "ms",
    }
    path = tmp_path / "gps.csv"
    path.write_text("t,arrival,lat,lon\n350005,950100,45,3\n450015,1050400,45,3\n")
    gps = nvmt.read_sensor("gps", path, spec)
    np.testing.assert_allclose(gps["t"], [50, 150])
    np.testing.assert_allclose(gps["arrival"], [50.1, 150.4])
    fit = nvmt.ClockSync.fit(**spec["clock"])
    assert fit(350.005) == pytest.approx(50)
    assert fit.max_residual_s < 1e-10


@pytest.mark.parametrize(
    "x,y",
    [
        ([], []),
        ([0, 1], [0]),
        ([0, 0], [1, 2]),
        ([2, 1], [1, 2]),
        ([0, 1, 2], [0, 1, 9]),
        ([0, 1000], [0, 1]),
        ([0, np.nan], [0, 1]),
    ],
)
def test_clock_sync_refuses_bad_anchors(x, y):
    with pytest.raises(nvmt.ConfigError):
        nvmt.ClockSync.fit(x, y)


def test_calibrated_sensor_and_offset_clock_join_reference_stream():
    _, imu, g = car(CARS[0])
    imu, g = rows(imu, imu["t"] < 11), rows(g, g["t"] < 10)
    g = {**g, "arrival": g["t"] + 0.25}
    ref = nvmt.run("car_gps", imu=imu, gps=g)
    # Different IMU units, a bias, and a GPS device on its own timebase.
    bias = np.array([0.02, -0.03, 0.01])
    raw = {**imu, "accel": imu["accel"] / 9.80665 + bias, "gyro": np.degrees(imu["gyro"])}
    remote = {**g, "t": 1024.0 + 1.0001 * g["t"]}
    before = remote["t"].copy()
    cfg = nvmt.Config.setup(
        "car_gps",
        imu={"gyro_unit": "deg/s", "accel_unit": "g", "accel_offset": bias.tolist()},
        files={"gps": {"clock": {"sensor_s": [1024, 1034.001], "reference_s": [0, 10]}}},
    )
    tr = nvmt.run(cfg, imu=raw, gps=remote)
    np.testing.assert_array_equal(remote["t"], before)
    np.testing.assert_allclose(tr.position_ned, ref.position_ned, atol=1e-7)
    np.testing.assert_allclose(tr.position_std_m, ref.position_std_m, atol=1e-7)
    assert "gps clock" not in nvmt.check(cfg, imu=raw, gps=remote).names("error")
    assert tr.flag_counts == ref.flag_counts


def test_declared_wheel_lag_and_delivery_delay_reproduce_on_time_drive():
    z, imu, g = car(CARS[1])
    imu, g = rows(imu, imu["t"] < 12), rows(g, g["t"] < 7)
    ref = None
    for lag, delay in [(0, 0), (0.5, 0), (-0.5, 0), (0.5, 0.35), (-0.5, 0.35), (0, 0.35)]:
        t = z["can_t_s"] + lag
        wheel = {"t": t, "wheel": z["can_speed_ms"], "arrival": t + delay}
        cfg = nvmt.Config.setup("car_gps_wheels", wheel={"lag_s": lag})
        tr = nvmt.run(cfg, imu=imu, gps=g, wheel=rows(wheel, t + delay < 12))
        assert tr.flag_counts["window_used"] == 8 and "wheel_no_data" not in tr.flag_counts
        if ref is None:
            ref = tr
        np.testing.assert_allclose(tr.position_ned[-1], ref.position_ned[-1], atol=1e-8)
        np.testing.assert_allclose(tr.position_std_m[-1], ref.position_std_m[-1], atol=1e-8)


def test_replayed_barometer_thins_by_measurement_time():
    _, imu, g = car(CARS[1])
    imu, g = rows(imu, imu["t"] < 16), rows(g, g["t"] < 11)
    t = np.arange(4, 13, 0.1)
    cfg = nvmt.Config.setup("car_gps", baro={"unit": "m", "noise_m": 1})
    ref = None
    for lag in [0, 0.28, 1.17]:
        a = t.copy()
        a[::2] += lag
        tr = nvmt.run(cfg, imu=imu, gps=g, baro={"t": t, "value": 10 * np.sin(t), "arrival": a})
        if ref is None:
            ref = tr
        assert tr.flag_counts == ref.flag_counts
        np.testing.assert_allclose(tr.position_ned[-1], ref.position_ned[-1], atol=1e-9)
        np.testing.assert_allclose(tr.tracker.engine.state.P, ref.tracker.engine.state.P, atol=1e-9)


def test_inactive_walking_aids_leave_track_and_heading_alone():
    _, imu, g = walk(WALKS[1])
    imu, g = rows(imu, imu["t"] < 95), rows(g, g["t"] < 95)
    ref = None
    for mode in ("none", "hold_speed"):
        tr = nvmt.run({**PERSON, "stages": {"gap_aid": mode}}, imu=imu, gps=g)
        assert "window_used" not in tr.flag_counts and "heading_taken_from_motion" not in tr.flag_counts
        if ref is None:
            ref = tr
        np.testing.assert_array_equal(tr.position_ned, ref.position_ned)
        np.testing.assert_array_equal(tr.position_std_m, ref.position_std_m)


def test_invalid_satellite_cannot_hide_usable_duplicate():
    raw = _ranges([0, 0, 1, 2, 3, 4])
    raw["pseudorange"][0] = np.nan
    tr = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), raw)
    assert tr.flag_counts == {"sat_invalid": 1}
    assert tr.located.all()


def test_calibration_preserves_unknown_heading_and_raw_output():
    from types import SimpleNamespace

    sample = SimpleNamespace(
        time=np.arange(5),
        located=np.ones(5, bool),
        heading_std_deg=np.array([2, 2, 5, 104, 3]),
        gps_age_s=np.array([0.0, 1.0, 10.0, 10.0, 50.0]),
        position_std_m=np.ones((5, 3)) * 2,
        position_ned=np.zeros((5, 3)),
    )
    data = [(sample, np.array([[1, 1], [1, 1], [0.5, 0.5], [42, 42], [60, 60]])) for _ in range(3)]
    with pytest.raises(nvmt.DataError):
        nvmt.PositionCalibration.fit(data[:1])
    cal = nvmt.PositionCalibration.fit(data)
    # Different per-drive errors warrant a smaller reduction in sigma.
    mixed = nvmt.PositionCalibration.fit([(tr, ref * f) for (tr, ref), f in zip(data, (0.5, 1, 1.5))])
    assert np.sqrt(np.mean(np.square([0.25, 0.5, 0.75]))) < mixed.fresh <= 1
    adjusted = cal.position_std_m(sample)
    np.testing.assert_array_equal(adjusted[:, 0], [1, 1, 0.5, 2, 2])
    assert (adjusted[:, 2] == 2).all() and (sample.position_std_m == 2).all()
    state = nvmt.State(1.0, "tracking", heading_std_deg=2.0, position_std_m=np.ones(3) * 2, gps_age_s=1.0)
    np.testing.assert_array_equal(cal.position_std_m(state), [1, 1, 2])


def test_read_then_run_or_check_corrects_clocks_once(tmp_path):
    cfg = nvmt.Config.setup(
        "car_gps",
        files={
            "gps": {
                "clock": {"sensor_s": [100], "reference_s": [0]},
                "arrival_clock": {"sensor_s": [500], "reference_s": [0]},
            }
        },
    )
    path = tmp_path / "gps.csv"
    path.write_text("t,arrival,lat,lon,alt\n" + "".join(f"{100+i},{500+i+.1},48,2,100\n" for i in range(10)))
    imu = still_imu(np.arange(1101) / 100)
    ref = nvmt.run(cfg, gps=path, imu=imu)
    assert ref.located[-1]
    data = nvmt.read_sensor("gps", path, cfg.columns("gps"))
    for gps in (data, dict(data), {**data, "t": data["t"].copy()}):
        tr = nvmt.run(cfg, gps=gps, imu=imu)
        np.testing.assert_allclose(tr.position_ned, ref.position_ned)
        assert tr.flag_counts == ref.flag_counts
        assert "gps clock" not in nvmt.check(cfg, gps=gps, imu=imu).names("error")
    other = nvmt.Config.setup("car_gps", files={"gps": {"clock": {"sensor_s": [200], "reference_s": [0]}}})
    with pytest.raises(nvmt.ConfigError, match="different clock"):
        nvmt.run(other, gps=data, imu=imu)


def test_expired_wheel_never_changes_a_completed_window():
    z, imu, g = car(CARS[1])
    imu, g = rows(imu, imu["t"] < 12), rows(g, g["t"] < 7)
    t = z["can_t_s"]
    i = np.searchsorted(t, 8)
    w = {"t": t, "wheel": z["can_speed_ms"].copy(), "arrival": t.copy()}
    w["wheel"][i] = 30
    w["arrival"][i] += 3.4
    cfg = nvmt.Config.setup("car_gps_wheels", wheel={"lag_s": 0})
    ref = nvmt.run(cfg, imu=imu, gps=g, wheel=rows(w, (t < 12) & (t != t[i])))
    tr = nvmt.run(cfg, imu=imu, gps=g, wheel=rows(w, t < 12))
    np.testing.assert_allclose(tr.position_ned, ref.position_ned)
    np.testing.assert_allclose(tr.position_std_m, ref.position_std_m)
    assert tr.flag_counts == {**ref.flag_counts, "wheel_too_old": 1}


def test_bicycle_rewinds_controls_without_counting_rejections_twice():
    cfg = nvmt.Config.setup(
        "car_gps_wheels",
        steering={},
        wheel={"lag_s": 0, "scale": 1},
        stages={"fusion": "position_only", "motion_model": "bicycle"},
    )
    t = np.arange(21) / 2
    gps = dict(t=t, lat=48 + 10 * t / 111111, lon=2 + 0 * t, speed=10 + 0 * t, course=0 * t, alt=0 * t)
    gps["lat"][10] += 0.01
    u = np.arange(80) / 10

    def drive(delay):
        steering = dict(t=u, angle=10 * np.sin(u), arrival=u + delay)
        wheel = dict(t=u, wheel=10 + 5 * np.sin(2 * u), arrival=u + delay)
        return nvmt.run(cfg, gps=gps, steering=steering, wheel=wheel, output_hz=10)

    ref, tr = drive(0), drive(0.6)
    assert ref.flag_counts["gps_outlier_refused"] == 1
    assert tr.flag_counts == ref.flag_counts
    for key in ("position_ned", "position_std_m"):
        np.testing.assert_allclose(getattr(tr, key)[-1], getattr(ref, key)[-1], atol=1e-10)


def test_tight_optional_uncertainties_and_shape():
    imu = still_imu(np.arange(11) / 10)
    ref = nvmt.run_tight(nvmt.IMU(), imu, _ranges())
    tr = nvmt.run_tight(nvmt.IMU(), imu, dict(_ranges(), pr_std=None, rr_std=None))
    np.testing.assert_allclose(tr.position_ned, ref.position_ned)
    with pytest.raises(nvmt.DataError, match="shape"):
        nvmt.run_tight(nvmt.IMU(), imu, dict(_ranges(), pr_std=np.ones(5)))


def test_bicycle_control_age_is_independent_of_output_grid():
    cfg = nvmt.Config.setup(
        "car_gps_wheels",
        steering={},
        wheel={"lag_s": 0, "scale": 1},
        stages={"fusion": "position_only", "motion_model": "bicycle"},
    )
    t = np.arange(11.0)
    gps = dict(t=t, lat=48 + 10 * t / 111111, lon=2 + 0 * t, speed=10 + 0 * t, course=0 * t)
    u = np.arange(6.0)
    steering = dict(t=u, angle=15 + 0 * u, arrival=u + 3.4)
    wheel = dict(t=u, wheel=15 + 0 * u, arrival=u + 3.4)
    ref = None
    for hz in (None, 1, 10, 100):
        tr = nvmt.run(cfg, gps=gps, steering=steering, wheel=wheel, output_hz=hz)
        assert tr.flag_counts["wheel_too_old"] == tr.flag_counts["steering_too_old"] == len(u)
        if ref is None:
            ref = tr
        assert tr.flag_counts == ref.flag_counts
        for key in ("position_ned", "position_std_m"):
            np.testing.assert_allclose(getattr(tr, key)[::hz], getattr(ref, key), atol=1e-8)


@pytest.mark.parametrize("arrival", [[0], [0, np.nan], [0, np.inf]])
def test_unusable_arrival_is_explicit(arrival):
    gps = dict(t=np.arange(2.0), lat=np.ones(2), lon=np.ones(2), arrival=np.array(arrival))
    with pytest.raises(nvmt.DataError, match="arrival"):
        nvmt.run("car_gps", imu=still_imu(np.arange(201) / 100), gps=gps)


def test_tight_rejects_invalid_ids_and_unsupported_timing():
    imu = still_imu(np.arange(11) / 10)
    with pytest.raises(nvmt.DataError, match="integers"):
        nvmt.run_tight(nvmt.IMU(), imu, dict(_ranges(), sat=np.arange(6) / 10))
    cfg = {"imu": {}, "stages": {"fusion": "tight"}}
    with pytest.raises(nvmt.ConfigError, match="gps.delay_s"):
        nvmt.Config(dict(cfg, gps={"delay_s": 1}))
    with pytest.raises(nvmt.ConfigError, match="output_hz"):
        nvmt.run(cfg, imu=imu, sat=_ranges(), output_hz=10)


@pytest.mark.parametrize("gap", [0, 4])
def test_session_nominal_rate_and_missing_field(gap):
    tr = nvmt.Tracker(nvmt.IMU(rate_hz=100), gps=nvmt.GPS(), record=True)
    for i in range(400):
        tr.add_imu(i / 100 + (gap if i >= 200 else 0), [0, 0, 0], [0, 0, 9.81])
    rec = tr.session_record()
    assert rec["sample_gap_frac"] == pytest.approx(0.5 if gap else 0, abs=.005)
    assert rec["xc_sample_rate_dev_frac"] == pytest.approx(-.5 if gap else 0, abs=.005)
    assert not {"magnorm_gate_rate", "xc_magnorm_vs_dip_disagree", "accel_bias_norm_mg"} & rec.keys()
