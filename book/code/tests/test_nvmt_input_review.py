"""Validation uses the same files, clocks and row identities as replay."""
import numpy as np
import pytest
import yaml

import nvmt
from nvmt.cli import main
from test_nvmt_regressions import _ranges, still_imu

POSITION = {"gps": {}, "stages": {"fusion": "position_only"}}
BICYCLE = {
    "platform": "car", "gps": {}, "wheel": {"unit": "km/h", "scale": 1, "lag_s": 0},
    "steering": {"unit": "deg", "wheelbase_m": 2.5, "ratio": 10, "sign": 1},
    "stages": {"fusion": "position_only", "motion_model": "bicycle"},
}
TIGHT = {"platform": "car", "stages": {"fusion": "tight"}}


def csv(path, header, values):
    np.savetxt(path, values, delimiter=",", header=header, comments="")
    return path


def sat_csv(tmp_path, d):
    header = "t,prn,sat_x,sat_y,sat_z,sat_vx,sat_vy,sat_vz,pseudorange,range_rate"
    return csv(tmp_path / "sat.csv", header, np.c_[d["t"], d["sat"], d["sat_pos"], d["sat_vel"],
                                                  d["pseudorange"], d["range_rate"]])


def cli_both(tmp_path, cfg, **files):
    path = tmp_path / "test.yaml"
    path.write_text(yaml.safe_dump(cfg))
    args = [str(path)]
    for key, src in files.items():
        args.extend(["--" + key, str(src)])
    for command in ("check", "run"):
        assert main([command, *args]) == 0


def test_position_and_bicycle_files_with_separate_clocks(tmp_path):
    gps = tmp_path / "gps.csv"
    gps.write_text("t,lat,lon,speed,course\n" + "".join(f"{i},48,2,10,{5*i}\n" for i in range(5)))
    cli_both(tmp_path, POSITION, gps=gps)
    spec = {"time": "stamp", "time_unit": "ms", "clock": {"sensor_s": [30], "reference_s": [0]},
            "arrival_clock": {"sensor_s": [80], "reference_s": [0]}}
    cfg = nvmt.Config({**BICYCLE, "files": {"wheel": spec, "steering": spec}})
    t = np.arange(9) * 500
    angle = np.degrees(np.arctan(2.5 * np.radians(5) / 10)) * 10
    wheel = csv(tmp_path / "w.csv", "stamp,arrival,speed", np.c_[30000+t, 80100+t, np.full(9, 36)])
    steer = csv(tmp_path / "a.csv", "stamp,arrival,angle", np.c_[30000+t, 80100+t, np.full(9, angle)])
    files = dict(gps=gps, wheel=wheel, steering=steer)
    cli_both(tmp_path, cfg.data, **files)
    arrays = {k: nvmt.read_sensor(k, path, cfg.columns(k)) for k, path in files.items()}
    report = nvmt.check(cfg, **files)
    assert report.ok and {"wheel unit", "steering unit"} <= set(report.names("ok")), str(report)
    assert str(nvmt.check(cfg, **arrays)) == str(report)
    np.testing.assert_allclose(nvmt.run(cfg, **files).position_ned, nvmt.run(cfg, **arrays).position_ned)
    bad = {**cfg.data, "wheel": {"unit": "m/s"}, "steering": {"unit": "rad", "ratio": 10}}
    assert {"wheel unit", "steering unit"} <= set(nvmt.check(bad, **files).names("error"))


def test_satellite_clock_and_usable_ids(tmp_path):
    t = np.arange(101) / 100
    imu = csv(tmp_path / "imu.csv", "t,gx,gy,gz,ax,ay,az", np.c_[t, np.zeros((101, 5)), np.full(101, -9.81)])
    cfg = {**TIGHT, "files": {"sat": {"time_unit": "ms", "clock": {"sensor_s": [10], "reference_s": [0]}}}}
    d = _ranges([0, 0, 1, 2, 3, 4, 5, 3], t=10250)
    d["pseudorange"][0] = np.nan
    sat = sat_csv(tmp_path, d)
    cli_both(tmp_path, cfg, imu=imu, sat=sat)
    report = nvmt.check(cfg, imu=imu, sat=sat)
    assert report.ok and "sat geometry" in report.names("ok")
    for name, row in (("sat values", 1), ("sat duplicate", 8)):
        assert any(n == name and f"data row {row}" in text for _, n, text in report.findings)
    tr = nvmt.run(cfg, imu=imu, sat=sat)
    assert tr.flag_counts["sat_invalid"] == tr.flag_counts["sat_duplicate"] == 1
    assert tr.time[0] == pytest.approx(0.25)
    d["sat"] = d["sat"].astype(float)
    d["sat"][2] = 0.25
    sat_csv(tmp_path, d)
    with pytest.raises(nvmt.DataError, match="integers.*data row 3"):
        nvmt.run(cfg, imu=imu, sat=sat)
    assert "data row 3" in str(nvmt.check(cfg, imu=imu, sat=sat))


def test_tight_units_geometry_and_repeated_epoch_ids():
    imu = still_imu(np.arange(101) / 100)
    d = _ranges()
    d["sat_pos"][2] /= 1000
    report = nvmt.check(TIGHT, imu=imu, sat=d)
    assert "sat units" in report.names("error") and "data row 3" in str(report)
    bad = _ranges([0, 1, 2, 3, 3])
    assert "sat geometry" in nvmt.check(TIGHT, imu=imu, sat=bad).names("error")
    with pytest.raises(nvmt.DataError, match="five"):
        nvmt.run(TIGHT, imu=imu, sat=bad)
    two = {k: np.concatenate([v, _ranges(t=0.8)[k]]) for k, v in _ranges().items()}
    assert "sat duplicate" not in nvmt.check(TIGHT, imu=imu, sat=two).names("warning")
    two["t"][-1] = 0
    assert "data row 12" in str(nvmt.check(TIGHT, imu=imu, sat=two))


def test_loose_wheel_malformed_reset_and_units(tmp_path):
    imu = still_imu(np.arange(201) / 100)
    wheel = tmp_path / "wheel.csv"
    wheel.write_text("t,speed\n0,11\n1,broken\n2,12\n0,13\n")
    report = nvmt.check("car_gps_wheels", imu=imu, wheel=wheel)
    assert "wheel time order" in report.names("error") and "data row 4" in str(report)
    assert "wheel values" in report.names("warning") and "data row 2" in str(report)
    tr = nvmt.run("car_gps_wheels", imu=imu, wheel=wheel)
    assert tr.flag_counts["wheel_duplicate"] == tr.flag_counts["wheel_invalid"] == 1
    wheel.write_text("t,speed\n0,11\n1000,12\n2000,12\n")
    report = nvmt.check("car_gps_wheels", imu=imu, wheel=wheel)
    assert "wheel time unit" in report.names("error") and "data row 2" in str(report)


@pytest.mark.parametrize("extra, message", [
    ({"imu": {}}, "position_only"), ({"sat": {}}, "tight"),
    ({"mag": {}}, "mag"), ({"wheel": {"t": [0]}}, "wheel"),
])
def test_unsupported_inputs(extra, message):
    gps = dict(t=[0, 1], lat=[40, 40], lon=[1, 1])
    report = nvmt.check(POSITION, gps=gps, **extra)
    assert not report.ok and message in str(report)
    with pytest.raises(nvmt.ConfigError, match=message):
        nvmt.run(POSITION, gps=gps, **extra)


@pytest.mark.parametrize("bad, message", [
    ({"t": [0]}, "missing angle"), ({"t": [0], "angle": [0, 1]}, "shape"),
    ({"t": [0], "angle": [0], "arrival": [np.nan]}, "arrival.*data row 1"),
])
def test_bad_control_arrays(bad, message):
    gps = dict(t=[0, 1], lat=[40, 40], lon=[1, 1])
    with pytest.raises(nvmt.DataError, match=message) as exc:
        nvmt.run(BICYCLE, gps=gps, steering=bad)
    report = nvmt.check(BICYCLE, gps=gps, steering=bad)
    assert not report.ok and str(exc.value) in str(report)


def test_standalone_gps_time_units_and_invalid_positions(tmp_path):
    path = tmp_path / "gps.csv"
    t = np.arange(5)
    gps = csv(path, "t,lat,lon,speed,course", np.c_[t * 1000, 48 + t / 11120, 2 + t*0, 10 + t*0, t*0])
    report = nvmt.check(POSITION, gps=gps)
    assert "gps time unit" in report.names("error") and "data row 2" in str(report)
    cfg = {**POSITION, "files": {"gps": {"time_unit": "ms"}}}
    cli_both(tmp_path, cfg, gps=gps)
    gps = nvmt.read_sensor("gps", gps, cfg["files"]["gps"])
    gps["lat"][3] = 95
    report = nvmt.check(cfg, gps=gps)
    assert "gps lat lon" in report.names("error") and "data row 4" in str(report)
    assert nvmt.run(cfg, gps=gps).flag_counts["gps_not_on_earth"] == 1


def test_tight_requires_increasing_imu_and_measurement_times():
    imu = still_imu(np.arange(101) / 100)
    imu["t"][2] = np.nan
    imu["t"][3] = imu["t"][1]
    report = nvmt.check(TIGHT, imu=imu, sat=_ranges())
    assert "imu repeated times" in report.names("error") and "data row 4" in str(report)
    with pytest.raises(nvmt.DataError, match="must increase"):
        nvmt.run(TIGHT, imu=imu, sat=_ranges())
    unsupported = dict(_ranges(), arrival=np.arange(6))
    assert not nvmt.check(TIGHT, imu=imu, sat=unsupported).ok
    with pytest.raises(nvmt.DataError, match="measurement times"):
        nvmt.run(TIGHT, imu=imu, sat=unsupported)


def test_real_wheel_and_steering_recording():
    from nvmt_data import CARS, car
    z, imu, gps = car(CARS[1])
    wheel = {"t": z["can_t_s"], "wheel": z["can_speed_ms"]}
    steering = {"t": z["can_steering_t_s"], "angle": z["can_steering_angle_deg"]}
    cfg = {**BICYCLE, "wheel": {}, "steering": {}}
    report = nvmt.check(cfg, gps=gps, wheel=wheel, steering=steering)
    assert report.ok and "wheel unit" in report.names("ok"), str(report)
    assert nvmt.check("car_gps_wheels", imu=imu, gps=gps, wheel=wheel).ok
    bad = {**cfg, "wheel": {"unit": "km/h"}, "steering": {"unit": "rad"}}
    report = nvmt.check(bad, gps=gps, wheel=wheel, steering=steering)
    assert {"steering unit", "wheel unit"} <= set(report.names("error"))
