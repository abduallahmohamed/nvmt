"""Check that replay can actually use measurements before diagnosing their units."""
import numpy as np
import pytest

import nvmt
from test_nvmt_input_review import BICYCLE, POSITION, TIGHT
from test_nvmt_regressions import _ranges, still_imu


def fixes():
    return dict(t=np.arange(4.), lat=[48] * 4, lon=[2] * 4)


def test_poor_accuracy_does_not_consume_a_good_duplicate():
    gps = dict(fixes(), t=[0, 0, 1, 2], h_acc=[5000, 5, 5, 5])
    report = nvmt.check(POSITION, gps=gps)
    assert report.ok and "gps accuracy" in report.names("warning")
    assert "data row 1" in str(report) and "gps duplicate" not in report.names("warning")
    tr = nvmt.run(POSITION, gps=gps)
    assert len(tr) == 3 and tr.flag_counts["gps_poor_accuracy"] == 1
    gps["h_acc"] = [5000] * 4
    assert not nvmt.check(POSITION, gps=gps).ok
    with pytest.raises(nvmt.DataError, match="No usable samples"):
        nvmt.run(POSITION, gps=gps)


@pytest.mark.parametrize("delay,arrival", [(10, None), (0, 10), (2, 2)])
@pytest.mark.parametrize("policy", ["rewind", "drop", "ignore_delay"])
def test_position_only_receipt_deadlines(delay, arrival, policy):
    gps = fixes()
    if arrival is not None:
        gps["arrival"] = gps["t"] + arrival
    cfg = dict(POSITION, gps={"delay_s": delay}, stages={**POSITION["stages"], "late_data": policy})
    report = nvmt.check(cfg, gps=gps)
    tr = nvmt.run(cfg, gps=gps)
    assert report.ok == tr.located.any() == (policy == "ignore_delay")
    if not report.ok:
        assert "gps deadline" in report.names("warning") and "data row 1" in str(report)


def test_control_lag_and_explicit_receipt_deadlines():
    t = np.arange(4.)
    streams = dict(gps=fixes(), wheel=dict(t=t, wheel=np.ones(4), arrival=t+3),
                   steering=dict(t=t, angle=np.zeros(4), arrival=t+9))
    cfg = dict(BICYCLE, wheel={"lag_s": .2})
    report = nvmt.check(cfg, **streams)
    assert not report.ok and {"wheel deadline", "steering deadline"} <= set(report.names("warning"))
    tr = nvmt.run(cfg, **streams)
    assert tr.flag_counts["wheel_too_old"] == tr.flag_counts["steering_too_old"] == 4
    assert tr.pass_sensors["filter"] == ("gps",)


@pytest.mark.parametrize("policy", ["rewind", "drop", "ignore_delay"])
def test_loose_deadlines_use_the_last_imu_before_receipt(policy):
    cfg = dict(platform="car", imu={"rate_hz": 20}, gps={}, wheel={}, stages={"late_data": policy})
    t = np.arange(1., 6.)
    streams = dict(imu=still_imu(np.arange(201) / 20),
                   gps=dict(t=t, arrival=t+5, lat=48+t*10/111185, lon=[2]*5,
                            speed=[10]*5, course=[0]*5, alt=[100]*5),
                   wheel=dict(t=t, arrival=t+5, wheel=[10]*5))
    report = nvmt.check(cfg, **streams)
    tr = nvmt.run(cfg, **streams)
    assert report.ok == tr.located.any() == (policy == "ignore_delay")
    if policy == "ignore_delay":
        assert "wheel unit" in report.names("ok")
    else:
        assert {"gps deadline", "wheel deadline"} <= set(report.names("warning"))
        assert {"gps values", "wheel values"} <= set(report.names("error"))
        assert "wheel unit" not in report.names("ok")
        assert tr.pass_sensors["filter"] == ("imu",)
        for name in ("gps", "wheel"):
            suffix = "late_dropped" if policy == "drop" else "too_old"
            assert tr.flag_counts[name + "_" + suffix] == 5


def auxiliary_streams(delay):
    t = np.arange(2., 6.)
    return dict(imu=still_imu(np.arange(221) / 20),
                gps=dict(fixes(), t=[1., 3., 6., 9.], alt=[100]*4),
                mag=dict(t=t, arrival=t+delay, xyz=np.tile([20., 0., 43.], (4, 1))),
                baro=dict(t=t, arrival=t+delay, value=np.full(4, 1013.)))


@pytest.mark.parametrize("policy,delay,accepted", [
    ("drop", 5, False), ("rewind", 5, False), ("ignore_delay", 5, True),
    ("drop", .5, False), ("rewind", .5, True),
])
def test_compass_and_pressure_deadlines_agree_with_replay(policy, delay, accepted):
    cfg = dict(imu={"rate_hz": 20}, gps={}, mag={}, baro={},
               stages={"mag_gate": False, "late_data": policy})
    streams = auxiliary_streams(delay)
    report = nvmt.check(cfg, **streams)
    tr = nvmt.run(cfg, **streams)
    assert report.ok == accepted
    for name in ("mag", "baro"):
        assert (name in tr.pass_sensors["filter"]) == accepted
        if not accepted:
            assert name + " values" in report.names("error")
            assert any(level == "warning" and key == name + " deadline" and "4 affected" in text
                       for level, key, text in report.findings)
            if policy == "drop":
                assert tr.flag_counts[name + "_late_dropped"] == 4
    assert ({"mag size", "baro unit"} & set(report.names("ok"))) == (
        {"mag size", "baro unit"} if accepted else set())


@pytest.mark.parametrize("delay,accepted", [(.24, True), (.26, False)])
def test_attitude_compass_uses_processed_imu_and_its_own_freshness_limit(delay, accepted):
    streams = auxiliary_streams(delay)
    inputs = dict(imu=streams["imu"], mag=streams["mag"])
    cfg = dict(imu={"rate_hz": 20}, mag={}, stages={"mag_gate": False})
    report = nvmt.check(cfg, **inputs)
    tr = nvmt.run(cfg, **inputs)
    assert report.ok == accepted == ("mag" in tr.pass_sensors["filter"])
    if not accepted:
        assert "mag deadline" in report.names("warning")
        assert tr.flag_counts["mag_too_old"] == 4


def test_expired_or_invalid_auxiliary_rows_cannot_determine_units():
    cfg = dict(imu={"rate_hz": 20}, gps={}, mag={}, baro={}, stages={"late_data": "drop"})
    streams = auxiliary_streams([5, 5, 5, 0])
    streams["mag"]["xyz"][:3] /= 100  # would suggest gauss
    streams["baro"]["value"][:3] = 800
    report = nvmt.check(cfg, **streams)
    assert report.ok and {"mag size", "baro unit"} <= set(report.names("ok"))
    assert "1013 hPa" in str(report) and "mag.unit: gauss" not in str(report)
    streams = auxiliary_streams(0)
    streams["mag"]["xyz"][:] = 0
    streams["baro"]["value"][:] = np.nan
    assert {"mag values", "baro values"} <= set(nvmt.check(cfg, **streams).names("error"))
    streams["baro"]["value"][:] = 101300
    assert "baro.unit: Pa" in str(nvmt.check(cfg, **streams))
    streams["baro"]["value"][:] = np.nan
    assert "baro values" in nvmt.check(dict(cfg, baro={"unit": "m"}), **streams).names("error")


@pytest.mark.parametrize("policy,delay", [("drop", 3/32), ("rewind", 3+1/32)])
def test_loose_deadline_boundary_includes_imu_jitter_and_wheel_lag(policy, delay):
    # Binary fractions make the exact boundary representable. The first fix
    # initializes at receipt, so give the next one a measurement after startup.
    cfg = dict(platform="car", imu={"rate_hz": 32}, gps={"delay_s": delay},
               wheel={"lag_s": .1}, stages={"late_data": policy}, record=True)
    t = np.array([5., 9., 10., 11.])
    streams = dict(imu=still_imu(np.arange(385) / 32),
                   gps=dict(fixes(), t=t), wheel=dict(t=t-delay, arrival=t, wheel=[10]*4))
    report = nvmt.check(cfg, **streams)
    tr = nvmt.run(cfg, **streams)
    assert "gps deadline" not in report.names("warning")
    assert tr.tracker.health()["gps_counts"]["applied"] == 4
    if policy == "rewind":
        assert "wheel deadline" in report.names("warning")
        assert tr.flag_counts["wheel_too_old"] == 4
    else:
        assert report.ok and "wheel deadline" not in report.names("warning")


@pytest.mark.parametrize("loose", [True, False])
def test_wheel_units_use_first_valid_gps_receipt_instead_of_first_source_row(loose):
    t = np.arange(2., 7.)
    stamps = np.repeat(t, 2)
    gps = dict(t=stamps, arrival=stamps+[.1, 0]*5, lat=48+stamps*36/111185,
               lon=[2]*10, speed=[10, 36]*5, course=[0]*10)
    streams = dict(gps=gps, wheel=dict(t=t, wheel=[36]*5))
    cfg = dict(BICYCLE, wheel={"unit": "m/s"}, tuning={"gate_chi2": None})
    if loose:
        cfg = dict(platform="car", imu={"rate_hz": 20}, gps={}, wheel={}, tuning={"gate_chi2": None})
        streams["imu"] = still_imu(np.arange(141) / 20)
    report = nvmt.check(cfg, **streams)
    assert report.ok and "wheel unit" in report.names("ok"), str(report)
    assert "gps duplicate" in report.names("warning") and "data row 1" in str(report)
    tr = nvmt.run(cfg, **streams)
    assert tr.flag_counts["gps_duplicate"] == 5
    gps["arrival"] = stamps+[0, .1]*5
    assert "wheel unit" in nvmt.check(cfg, **streams).names("error")


def test_unordered_satellite_rows_are_grouped_by_epoch():
    imu = still_imu(np.arange(301) / 100)
    parts = [_ranges(t=i) for i in range(3)]
    sat = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    order = np.random.default_rng(31).permutation(len(sat["t"]))
    shuffled = {k: v[order] for k, v in sat.items()}
    report = nvmt.check(TIGHT, imu=imu, sat=shuffled)
    assert report.ok and "sat time order" in report.names("warning"), str(report)
    ordered = nvmt.run(TIGHT, imu=imu, sat=sat)
    np.testing.assert_array_equal(ordered.position_ned, nvmt.run(TIGHT, imu=imu, sat=shuffled).position_ned)


def test_later_reset_after_ordinary_inversion():
    report = nvmt.check(POSITION, gps=dict(fixes(), t=[0, 3, 2, 0]))
    assert any(level == "error" and name == "gps time order" and "data row 4" in text
               for level, name, text in report.findings)


@pytest.mark.parametrize("method", ["batch", "fixed_lag"])
def test_satellite_smoothing_needs_an_epoch_after_start(method):
    cfg = dict(TIGHT, stages={"fusion": "tight", "smoother": method})
    imu = still_imu(np.arange(101) / 100)
    assert "sat smoother" in nvmt.check(cfg, imu=imu, sat=_ranges()).names("error")
    with pytest.raises(nvmt.DataError, match="Nothing to smooth"):
        nvmt.run(cfg, imu=imu, sat=_ranges())
    more = _ranges([0], t=.8)
    sat = {k: np.concatenate([v, more[k]]) for k, v in _ranges().items()}
    assert nvmt.check(cfg, imu=imu, sat=sat).ok
    assert len(nvmt.run(cfg, imu=imu, sat=sat)) == 2


@pytest.mark.parametrize("offset", [0, 30])
def test_vertical_forward_and_single_overlap_do_not_break_mount_check(offset):
    t = np.arange(3001) / 100
    imu = still_imu(t)
    imu["accel"][:] = [-9.80665, 0, 0]
    imu["gyro"][:, 0] = .1 * np.cos(.5 * t)
    tg = np.arange(31.)
    gps = dict(t=tg + offset, lat=48 + tg / 11111, lon=np.full(31, 2.), speed=np.full(31, 10.),
               course=np.degrees(.2 * np.sin(.5 * tg)) % 360)
    with np.errstate(invalid="raise", divide="raise"):
        report = nvmt.check("car_gps", imu=imu, gps=gps)
    assert "vehicle forward axis" in report.names("warning")
    assert "mount" in report.names("not checked")
