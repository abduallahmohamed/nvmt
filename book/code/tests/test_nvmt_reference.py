"""The tables must hold everything the code can say, and bad samples must never stop a live loop."""
from pathlib import Path
import re
import warnings

import numpy as np
import pytest

import nvmt
from nvmt import reference as R
from nvmt.files import _MAY, _NEEDS
from nvmt_data import CODE

SRC = "\n".join(p.read_text() for p in Path(nvmt.__file__).parent.glob("*.py") if p.name != "reference.py")


def test_every_flag_and_return_value_is_explained():
    said = set(re.findall(r'(?:_flag|_drop|\.flag|out\.add)\("([a-z0-9_]+)"', SRC))
    said |= set(re.findall(r'counts\["([a-z_0-9]+)"\]', SRC))
    said.discard("gps_")                                   # built from the reason, next line
    said |= {f"gps_{x}" for x in ("duplicate", "too_old", "before_start")}
    said |= {f"{x}_invalid" for x in ("wheel", "steering")}
    said -= {"_time_jump", "_duplicate"}
    said |= {f"{x}_time_jump" for x in ("imu", "gps", "mag", "baro", "wheel", "steering")}
    said |= {f"{x}_duplicate" for x in ("mag", "baro", "wheel", "steering")}
    known = set(R.FLAGS) | set(R.COUNTERS)
    assert len(said) > 35 and not said - known, said - known
    for f in known:                                        # and nothing is explained that cannot happen
        stem = f.split("_", 1)[1] if f.startswith(
            ("gps_", "wheel_", "steering_", "vibration_", "imu_", "mag_", "baro_")) else f
        assert f in SRC or stem in SRC, f
    back = set(re.findall(r'return "([a-z_]+)"', SRC)) - {"used", "identity"}
    assert not {b for b in back if b not in {**R.RETURNS, **R.FLAGS, **R.STATUS}}
    status = set(re.findall(r'status = "([a-z_]+)"', SRC)) | {"tracking", "coasting", "smoothed"}
    assert status == set(R.STATUS)


def test_every_file_format_is_listed():
    assert set(R.FORMATS) == set(_NEEDS)
    for kind, cols in R.FORMATS.items():
        assert {c[0] for c in cols if c[2]} == set(_NEEDS[kind])
        assert {c[0] for c in cols if not c[2]} == set(_MAY.get(kind, ()))
    text = R.flags() + R.formats() + "".join(R.markdown().values())
    assert "pressure_pa" in text and "imu_lost" in text and "=" in R.AXES


def test_the_worked_mount_example_is_right():
    M = [[0, 0, 1], [1, 0, 0], [0, 1, 0]]
    assert "[[0, 0, 1]" in R.AXES
    # x right, y down, z forward: at rest y reads -1 g; pushing forward reads on z
    a = nvmt.IMU(axes=M, accel_unit="g").accel_si([0, -1.0, 0.5]) / 9.80665
    assert np.allclose(a, [0.5, 0, -1])
    assert np.allclose(nvmt.IMU(axes=M).gyro_si([1.0, 0, 0]), [0, 1, 0])


BAD = [None, "x", float("nan"), float("inf"), [], [1, 2], [[1, 2, 3]], {"a": 1}]


def test_no_bad_sample_ever_raises_in_a_live_loop():
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), nvmt.Magnetometer(), nvmt.Barometer(), platform="car",
                      wheel=nvmt.WheelSpeed())
    ok = (0, 0, 0), (0, 0, -9.80665)
    for k in range(300):
        assert tr.add_imu(k / 100, *ok) == "used"
        b = BAD[k % len(BAD)]
        assert tr.add_imu(b, *ok) == "imu_invalid_sample"
        assert tr.add_imu(k / 100 + 0.005, b, ok[1]) == tr.add_imu(k / 100 + 0.005, ok[0], b) == "imu_invalid_sample"
        assert tr.add_gps(b, 48, 2) == tr.add_gps(k / 100, b, 2) == tr.add_gps(k / 100, 48, b) == "gps_invalid"
        assert tr.add_mag(b, [1, 2, 3]) == tr.add_mag(1.0, b) == "mag_invalid"
        assert tr.add_baro(b, 1000) == tr.add_baro(1.0, b) == "baro_invalid"
        assert tr.add_wheel_speed(b, 1) == tr.add_wheel_speed(1.0, b) == "wheel_invalid"
    assert tr.add_gps(2.9, 95.0, 2.0) == "gps_not_on_earth"
    assert tr.add_gps(2.95, 48, 2, b, h_acc=b, vel_ned=b) == "used" and tr.state.status == "tracking"
    assert "gps_no_altitude" in tr.state.flags


def test_a_dead_imu_cannot_be_missed():
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS())
    for k in range(400):
        tr.add_imu(k / 100, (0, 0, 0), (0, 0, -9.80665))
    tr.add_gps(3.9, 48, 2, 100)
    tr.add_imu(4.0, (0, 0, 0), (0, 0, -9.80665))
    assert tr.state.status == "tracking"
    for t in (5, 6, 7):
        tr.add_gps(t, 48, 2, 100)
    s = tr.state
    assert s.status == "imu_lost" and "imu_silent" in s.flags and s.time == 4.0
    h = tr.health()
    assert h["status"] == "imu_lost" and h["imu_rate_hz"] is None and h["imu_silent_s"] == 3.0
    tr.add_imu(7.0, (0, 0, 0), (0, 0, -9.80665))           # back again
    assert tr.state.status == "aligning" and "restarted_after_imu_gap" in tr.state.flags


def test_unused_columns_are_named(tmp_path):
    p = tmp_path / "g.csv"
    p.write_text("t,lat,lon,vel_north,vel_east,vel_down,hdop\n" + "1,48,2,0,0,0,1\n" * 3)
    with pytest.warns(nvmt.DataWarning, match="vel_north.*hdop.*Not found.*vel_ned"):
        nvmt.read_sensor("gps", p)
    from nvmt_data import PERSON
    walk = CODE / "examples" / "data" / "uliss_walk2_imu.csv"
    r = nvmt.check(PERSON, walk, p)
    assert "gps columns" in r.names("warning")
    with warnings.catch_warnings():
        warnings.simplefilter("error")                     # named columns are not reported
        nvmt.read_sensor("gps", p, {"vel_ned": ["vel_north", "vel_east", "vel_down"], "h_acc": "hdop"})
        nvmt.read_sensor("imu", walk)


def test_command_line_tables(capsys):
    from nvmt.cli import main
    for cmd, word in (("flags", "gps_outlier_refused"), ("formats", "pressure_hpa"), ("platforms", "course_min_ms"),
                      ("setups", "No independent position truth"), ("options", "Chapter 13")):
        assert main([cmd]) == 0
        assert word in capsys.readouterr().out
    assert main(["options", "--chapter", "7"]) == 0
    out = capsys.readouterr().out
    assert "motion_model" in out and "Chapter 6" not in out
    assert main(["options", "--chapter", "14"]) == 1


def test_public_package_surface_and_setup_round_trip():
    """Protect documented imports, including those loaded from a standalone wheel."""
    import yaml

    public = set("""
        PositionCalibration ClockSync IMU GPS Magnetometer Barometer WheelSpeed Steering
        Conditioning Tracker FixTracker Tuning State Prediction Config Setup setups Track
        Report run run_tight check read_sensor load_sensor_logger calibrate_accel calibrate_gyro
        calibrate_mag compare_sessions NvmtError ConfigError DataError DataWarning TimeOrderError
    """.split())
    assert set(nvmt.__all__) == public | {"__version__"}
    assert all(callable(getattr(nvmt, name)) for name in public)
    for setup in nvmt.setups():
        config = nvmt.Config.setup(setup.name)
        data = yaml.safe_load(config.to_yaml())
        restored = nvmt.Config(data)
        restored.test()
        assert yaml.safe_load(restored.to_yaml()) == data, setup.name
