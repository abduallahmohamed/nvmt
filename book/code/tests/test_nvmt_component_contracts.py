"""Regression checks across the sensor, clock and filter boundaries."""
import numpy as np
import pytest

import nvmt
import nvmt_sim as S
from nvmt_data import CARS, car, rows
from sim.units import G0


def test_course_fixes_are_weighted_in_measurement_order():
    _, imu, gps = car(CARS[0])
    imu, gps = rows(imu, imu["t"] < 14), rows(gps, gps["t"] < 10)
    t = gps["t"]
    delayed = t + 1.5 * ((t > 5) & (np.arange(len(t)) % 2 == 0))
    stale = {k: np.append(v, v[0]) for k, v in gps.items()}
    stale["t"][-1] = 2.111
    stale["arrival"] = np.append(t, t[-1] - 0.01)
    base = nvmt.run("car_gps", imu=imu, gps=gps)
    for stream in ({**gps, "arrival": delayed}, stale):
        tr = nvmt.run("car_gps", imu=imu, gps=stream)
        np.testing.assert_array_equal(tr.position_ned[-1], base.position_ned[-1])
        np.testing.assert_array_equal(tr.tracker.engine.state.P, base.tracker.engine.state.P)
    assert tr.flag_counts["gps_too_old"] == base.flag_counts.get("gps_too_old", 0) + 1


@pytest.mark.parametrize("first", [0.0, 5.0])
def test_live_output_never_backdates_a_stale_fix(first):
    arrival = np.array([first, first + 1, 8.0])
    gps = dict(t=np.arange(3.0), lat=np.full(3, 40.0), lon=np.ones(3), arrival=arrival)
    tr = nvmt.run(nvmt.FixTracker(nvmt.GPS()), gps=gps, output_hz=1)
    per_fix = nvmt.run(nvmt.FixTracker(nvmt.GPS()), gps=gps)
    np.testing.assert_array_equal(per_fix.time, arrival)
    assert per_fix.flag_counts["gps_too_old"] == tr.flag_counts["gps_too_old"]
    np.testing.assert_array_equal(tr.time, np.arange(first, 9.0))
    if first:
        assert not tr.located.any() and tr.flag_counts["gps_too_old"] == 3
    else:
        assert tr.gps_age_s[-1] == 7 and tr.flag_counts["gps_too_old"] == 1


@pytest.mark.parametrize(
    "kind,columns", [("baro", "pressure"), ("wheel", "speed"), ("steering", "angle"), ("mag", "mx,my,mz")]
)
def test_auxiliary_csv_preserves_both_clocks(tmp_path, kind, columns):
    file = tmp_path / "aux.csv"
    file.write_text("t,arrival," + columns + "\n1000,1250," + ",".join(["1"] * len(columns.split(","))) + "\n")
    data = nvmt.read_sensor(kind, file, {"time_unit": "ms"})
    assert data["t"][0] == 1 and data["arrival"][0] == 1.25


@pytest.mark.parametrize("unit,g", [("g", 1.0), ("mg", 1000.0), ("m/s^2", G0)])
def test_recalibration_is_independent_of_old_correction(unit, g):
    faces = np.repeat(np.vstack((np.eye(3), -np.eye(3))), 300, axis=0)
    raw = g * (faces * [1.02, 0.98, 1.01] + [0.02, 0.03, -0.01])
    old = nvmt.IMU(accel_unit=unit, accel_offset=[0.1 * g, 0, 0], accel_matrix=np.eye(3) * 1.2)
    fit = nvmt.calibrate_accel(np.arange(len(raw)) / 100, raw, imu=old)
    imu = nvmt.IMU(accel_unit=unit, axes="FRD", accel_offset=fit["accel_offset"], accel_matrix=fit["accel_matrix"])
    np.testing.assert_allclose(imu.accel_si(raw), G0 * faces, atol=1e-10)


def test_calibration_refuses_broken_inputs():
    t = np.arange(1200) / 100.0
    a = np.zeros((len(t), 3))
    for times in (t[::-1], t.round(), t[:-1]):
        with pytest.raises(nvmt.DataError):
            nvmt.calibrate_gyro(times, a, nvmt.IMU())
        with pytest.raises(nvmt.DataError):
            nvmt.calibrate_accel(times, a)
    for m in (a, a[:, :2], a[:, 0], a + 1):
        with pytest.raises(nvmt.DataError):
            nvmt.calibrate_mag(m, fit="ellipsoid")


@pytest.mark.parametrize("stops", [True, False])
def test_walk_stop_in_gap_and_smooth_motion_control(stops):
    t = np.arange(0.0, 40.0, 0.02)
    speed = 1.5 * np.clip((t - 4) / 2, 0, 1)
    if stops:
        speed *= np.clip((24 - t) / 2, 0, 1)
    pos = np.zeros((len(t), 3))
    pos[:, 0] = np.cumsum(speed) * 0.02
    d = S.sensors(t, pos, S.rot(0 * t), np.random.default_rng(1), outages=((20, 40),))
    if stops:
        d["imu"]["accel"][:, 2] += speed * np.sin(4 * np.pi * t)
    tr = nvmt.run(nvmt.Config.setup("walk_gps", imu={"axes": "FRD"}), imu=d["imu"], gps=d["gps"])
    travel = np.linalg.norm(tr.position_ned[-1, :2] - tr.position_ned[np.searchsorted(tr.time, 30), :2])
    if stops:
        assert travel < 0.5
    else:
        assert travel > 12


def test_gyro_calibration_milliseconds_and_degrees(tmp_path, capsys):
    import yaml
    from nvmt.cli import main

    t = np.arange(2000) / 100
    g = np.random.default_rng(3).normal(0.1, 0.2, (len(t), 3))
    file = tmp_path / "gyro.csv"
    np.savetxt(file, np.c_[t * 1000, g], delimiter=",", header="t,gx,gy,gz", comments="")
    assert main(["calibrate", "gyro", str(file), "--time-unit", "ms", "--gyro-unit", "deg/s"]) == 0
    cfg = nvmt.Config(yaml.safe_load(capsys.readouterr().out))
    assert cfg.imu.gyro_unit == "deg/s"
    ref = nvmt.calibrate_gyro(t, g, nvmt.IMU(gyro_unit="deg/s"))
    assert cfg.imu.gyro_noise == pytest.approx(ref["gyro_noise"], abs=1e-5)


def test_expired_readings_cannot_seed_calibration():
    tr = nvmt.Tracker(
        nvmt.IMU(axes="FRD"),
        gps=nvmt.GPS(),
        mag=nvmt.Magnetometer(unit="relative"),
        mag_calibration="online",
        baro=nvmt.Barometer(unit="m"),
    )
    tr.start_at(48, 2, 3)
    for t in np.arange(0, 7, 0.02):
        tr.add_imu(t, [0, 0, 0], [0, 0, -G0])
    assert tr.add_mag(1, [1, 0, 1]) == "too_old"
    assert tr.hard_iron.n == 0 and tr._mag_scale is None
    assert tr.add_baro(1, 42) == "too_old" and tr._height0 is None
    assert tr.add_mag(6.9, [1, 0, 1]) == "mag_not_calibrated_yet"
    assert tr.hard_iron.n == 1
    assert tr.add_baro(6.9, 54) == "used" and tr._height0 == 54


def test_frozen_gyro_cannot_produce_zero_noise_setup():
    with pytest.raises(nvmt.DataError, match="constant"):
        nvmt.calibrate_gyro(np.arange(1200) / 100, np.zeros((1200, 3)), nvmt.IMU())
