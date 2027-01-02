"""Defects found by the reviews of v0.2.0 (first part) and v0.3.0 (second part, "v3_NN" with the
number of the finding). Each test failed before its fix."""
import numpy as np
import pytest

import nvmt
from nvmt_data import PERSON, WALKS, rows, walk

G = 9.80665


def tick(tr, t):
    tr.add_imu(t, [0, 0, 0], [0, 0, -G])


def start(arm=0.0, platform="car", **kw):
    """A level device that has just found "down" (1 s) and still waits for GPS."""
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(lever_arm_m=[arm, 0, 0]), platform=platform, **kw)
    for k in range(11):
        tick(tr, k / 10)
    return tr


def still_imu(t):
    t = np.asarray(t, float)
    return dict(t=t, gyro=np.zeros((len(t), 3)), accel=np.tile([0, 0, -G], (len(t), 1)))


# 1 ------------------------------------------------------------------ bad times
@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_a_bad_time_never_enters_the_queue(bad):
    tr = start(baro=nvmt.Barometer(unit="m"), mag=nvmt.Magnetometer(), wheel=nvmt.WheelSpeed())
    tr.add_gps(1, 48, 2, 100)
    assert tr.add_baro(bad, 0) == "baro_invalid"
    assert tr.add_mag(bad, [20, 0, 40]) == "mag_invalid"
    assert tr.add_wheel_speed(bad, 3.0) == "wheel_invalid"
    assert tr.add_gps(bad, 48, 2, 100) == "gps_invalid"
    assert not tr.engine.pending
    for i in range(2, 22):
        tr.add_gps(i, 48, 2, 100)
        for j in range(10):
            tick(tr, i - 0.9 + j / 10)
    assert tr.state.gps_age_s == 0 and not tr.engine.pending


def test_the_engine_itself_refuses_a_bad_time():
    from nvmt import engine as E
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    with pytest.raises(nvmt.NvmtError, match="time"):
        tr.engine.add_many([E.obs(E.BARO, 2.0, (0, 1)), E.obs(E.BARO, np.nan, (0, 1))])
    assert not tr.engine.pending


def test_the_queue_is_bounded():
    from nvmt.engine import MAX_PENDING
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    for k in range(MAX_PENDING + 50):
        tr.add_gps(2 + k, 48, 2, 100)
    assert len(tr.engine.pending) == MAX_PENDING and tr.flag_counts["queue_full"] == 50


# 2 ------------------------------------------------------------------ barometer datum
def test_relative_pressure_says_nothing_about_absolute_height():
    tr = start(baro=nvmt.Barometer(unit="m"))
    tr.add_gps(1, 48, 2)
    for t in (1.1, 1.4):
        tick(tr, t)
        tr.add_baro(t, 0)
    assert tr.state.position_std_m[2] > 900
    tick(tr, 1.5)
    tr.add_gps(1.5, 48, 2, 300)
    assert tr.state.alt == pytest.approx(300, abs=2) and "gps_outlier_refused" not in tr.state.flags


# 3 ------------------------------------------------------------------ derived windows
@pytest.mark.parametrize("aid", ["none", "hold_speed"])
def test_a_late_fix_rebuilds_the_motion_windows(aid):
    end = []
    for when in (70, 119):
        tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), gap_aid=aid, tuning={"zero_velocity": False})
        for k in range(161):
            tick(tr, k / 20)
            if k == 30:
                tr.add_gps(1.5, 48, 2, 100, vel_ned=[2, 0, 0])
            if k == when:
                assert tr.add_gps(3.5, 48.000032, 2, 100, vel_ned=[0, 2, 0]) == "used"
        end.append((tr.state.position_ned, tr.flag_counts))
    assert np.allclose(end[0][0], end[1][0], atol=1e-9)
    assert end[0][1] == end[1][1]


def test_late_fixes_end_where_on_time_ones_do_with_every_aid_on_a_real_walk():
    _, imu, gps = walk(WALKS[1])
    imu = rows(imu, (imu["t"] > 40) & (imu["t"] < 100))
    gps = rows(gps, (gps["t"] > 40) & (gps["t"] < 98) & ((gps["t"] % 12) < 6))
    cfg = {**PERSON, "stages": {"gap_aid": "hold_speed"}}
    on_time = nvmt.run(cfg, imu=imu, gps=gps)
    late = nvmt.run(cfg, imu=imu, gps={**gps, "arrival": gps["t"] + 1.9 * (gps["t"] > 50)})
    assert on_time.flag_counts["window_used"] > 5
    assert np.abs(on_time.position_ned[-1] - late.position_ned[-1]).max() < 1e-9


# 4 ------------------------------------------------------------------ caller's buffers
def test_reusing_an_input_buffer_changes_nothing():
    out = []
    for reuse in (False, True):
        lever, iron = np.zeros(3), np.zeros(3)
        tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(lever_arm_m=lever), nvmt.Magnetometer(hard_iron=iron),
                          platform="car")
        g, a, v, m = np.zeros(3), np.array([0, 0, -G]), np.zeros(3), np.array([20.0, 0, 40])
        for k in range(31):
            tr.add_imu(k / 10, g, a)
            if reuse:
                g[:], a[:] = 9, 9
                g, a = np.zeros(3), np.array([0, 0, -G])
            if k in (10, 20):
                tr.add_gps(k / 10, 48, 2, 100, vel_ned=v)
                tr.add_mag(k / 10, m)
                if reuse:
                    v[0], m[:], lever[:], iron[:] = 5, 0, 7, 7
                    v, m = np.zeros(3), np.array([20.0, 0, 40])
        tr.add_gps(1.5, 48, 2, 100)
        out.append(np.r_[tr.state.velocity_ned, tr.state.position_ned, tr.state.heading_deg])
    assert np.array_equal(*out)


def test_a_config_is_not_changed_through_the_dict_it_came_from():
    d = {"gps": {"lever_arm_m": [1, 0, 0]}, "tuning": {"history_s": 2.0}}
    c = nvmt.Config(d)
    d["tuning"]["history_s"] = 9.0
    d["gps"]["lever_arm_m"][0] = 5
    assert c.tracker().tuning.history_s == 2.0 and c.parts["gps"].lever_arm_m[0] == 1


# 5 ------------------------------------------------------------------ file output
def test_output_has_one_ordered_row_per_processed_sample():
    out = [nvmt.run({"gps": {}, "stages": {"conditioning": c}}, imu=still_imu(np.arange(121) / 100),
                    gps=dict(t=[1.19], lat=[48], lon=[2], alt=[100])) for c in (False, True)]
    for x in out:
        assert len(x) == 121 and np.all(np.diff(x.time) > 0) and x.time[-1] == pytest.approx(1.2)
        assert x.located.any() and x.status[-1] == "tracking"
    thin = nvmt.run({"gps": {}, "stages": {"conditioning": True}}, imu=still_imu(np.arange(400) / 100),
                    gps=dict(t=[1.19], lat=[48], lon=[2], alt=[100]), output_hz=10)
    assert np.allclose(np.diff(thin.time), 0.1, atol=0.011)


# 6 ------------------------------------------------------------------ refused fixes
def test_a_refused_fix_changes_nothing():
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    tick(tr, 1.1)
    s, P = tr.state, tr.engine.state.P.copy()
    tr.add_gps(1.1, 48.01, 2, 100, speed=10, course=90)
    n = tr.state
    assert "gps_outlier_refused" in n.flags and "heading_taken_from_course" not in tr.flag_counts
    assert (n.heading_deg, n.heading_std_deg) == (s.heading_deg, s.heading_std_deg)
    assert np.array_equal(P, tr.engine.state.P) and np.array_equal(n.position_ned, s.position_ned)


def test_a_refused_compass_reading_changes_nothing():
    tr = start(mag=nvmt.Magnetometer())
    tr.add_gps(1, 48, 2, 100)
    tick(tr, 1.1)
    before = tr.state.heading_std_deg
    assert tr.add_mag(1.1, [300, 0, 0]) == "mag_disturbed"
    assert tr.add_mag(1.09, [0, 0, -48]) == "mag_disturbed"        # right size, wrong dip
    assert tr.state.heading_std_deg == before and not tr.engine.state.mag_ready
    assert tr.add_mag(1.1, [21.0, 0, 43.0]) == "used"              # not held back by the bad ones
    assert tr.state.heading_std_deg < 15


# 7 ------------------------------------------------------------------ origin
def test_a_discarded_fix_does_not_set_the_origin():
    ref = start()
    tr = start()
    assert tr.add_gps(-10, 0, 0, 0) == "gps_too_old"
    assert tr.origin is None
    for x in (ref, tr):
        x.add_gps(1, 48, 2, 100, speed=10, course=0)
        for k in range(11, 21):
            tick(x, k / 10)
    assert tr.origin == (48, 2, 100)
    assert np.array_equal(tr.state.position_ned, ref.state.position_ned)


# 8, 9 --------------------------------------------------------------- start and restart
@pytest.mark.parametrize("offset", [0.0, 0.01, -0.5])
def test_a_fix_at_the_end_of_an_imu_gap_is_kept(offset):
    g = dict(t=[1, 5 + offset], lat=[48, 48], lon=[2, 2], alt=[100, 100])
    x = nvmt.run({"gps": {}}, imu=still_imu(np.r_[np.arange(21) / 10, np.arange(50, 70) / 10]), gps=g)
    assert x.status[-1] in ("tracking", "coasting") and x.located[-1]


def test_a_fix_from_the_future_waits_for_its_time():
    tr = start()
    assert tr.add_gps(2, 48, 2, 100) == "queued" and tr.add_gps(3, 48.0001, 2, 100) == "queued"
    for k in range(11, 20):
        tick(tr, k / 10)
        assert tr.state.status == "waiting_gps" and tr.state.lat is None and tr.origin is None
    tick(tr, 2.0)
    assert tr.state.status == "tracking" and tr.state.gps_age_s == pytest.approx(0.0)
    assert len(tr.engine.pending) == 1
    for k in range(21, 31):
        tick(tr, k / 10)
    assert tr.state.gps_age_s == pytest.approx(0.0)


# 10 ----------------------------------------------------------------- raw satellites
@pytest.mark.parametrize("shift", [0.0, 0.04])
def test_raw_satellite_track_starts_at_the_first_instant(shift):
    from sim.pvt import satellites_from_sky
    from sim.tracker import _ecef_to_ned_rotation as C
    s, p = satellites_from_sky(48, 2, 100, np.array([30, 55, 25, 70, 40, 35]),
                               np.arange(0., 360., 60.), 2.656e7)
    d = np.linalg.norm(s - p, axis=1)
    raw = dict(t=np.full(6, shift), sat=np.arange(6), sat_pos=s, sat_vel=np.zeros((6, 3)),
               pseudorange=d, range_rate=-(s - p) @ C(48, 2)[0] * 20 / d)
    x = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), raw)
    assert np.allclose(x.position_ned[:, 0], 20 * (x.time - shift), atol=1e-3)
    assert x.time[0] == pytest.approx(0.0 if shift == 0 else 0.1) and x.time[-1] == 1.0


# 11 ----------------------------------------------------------------- empty field
@pytest.mark.parametrize("unit", ["relative", "uT"])
@pytest.mark.parametrize("calibration", ["fixed", "online"])
def test_a_zero_field_has_no_direction(unit, calibration):
    tr = start(mag=nvmt.Magnetometer(unit=unit), mag_calibration=calibration)
    tr.add_gps(1, 48, 2, 100)
    tick(tr, 1.1)
    before = tr.state.heading_std_deg
    assert tr.add_mag(1.1, [0, 0, 0]) == "mag_invalid"
    assert tr.state.heading_std_deg == before and tr._mag_scale is None
    offset = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), nvmt.Magnetometer(unit=unit, hard_iron=(5, 5, 5)))
    assert offset.add_mag(0.0, [5, 5, 5]) == "mag_invalid"


# 12 ----------------------------------------------------------------- antenna offset
def test_the_first_position_of_a_car_uses_its_new_heading():
    tr = start(arm=2)
    tr.add_gps(1, 48, 2, 100, speed=10, course=90)
    assert tr.state.heading_deg == pytest.approx(90)
    assert np.allclose(tr.state.position_ned, [0, -2, 0], atol=1e-9)


# ===================================================================== review of v0.3.0
def many(times, **more):
    n = len(times)
    return dict(t=np.array(times, float), lat=np.full(n, 48.0), lon=np.full(n, 2.0), alt=np.full(n, 100.0), **more)


def pointing(**kw):
    """Level, aligned, no GPS, with a compass."""
    tr = nvmt.Tracker(nvmt.IMU(), mag=nvmt.Magnetometer(), **kw)
    for k in range(11):
        tick(tr, k / 10)
    return tr


EAST = [0, -30, 40]                                    # the field of a device that points east


# one reading, one time ---------------------------------------------------------------------
def test_v3_01_the_same_fix_twice_before_the_start():
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS())
    assert [tr.add_gps(1, 48, 2, 100), tr.add_gps(1, 48, 2, 100)] == ["queued", "gps_duplicate"]
    for k in range(11):
        tick(tr, k / 10)
    assert tr.state.status == "tracking"


def test_v3_02_a_repeated_outlier_is_one_outlier():
    for times in ([1, 4], [1, 1, 1, 1, 4]):
        tr = nvmt.FixTracker(nvmt.GPS())
        tr.add_gps(0, 48, 2, 100)
        for t in times:
            tr.add_gps(t, 48.1, 2, 100)
        assert tr.state.lat == pytest.approx(48) and tr.flag_counts["gps_outlier_refused"] == 2
    tr.add_gps(3, 48, 2, 100)                          # late, between two refused ones: still in order
    assert [p[1].t for p in tr.past] == [0, 1, 3, 4]


def test_v3_03_the_first_fix_given_again():
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    tick(tr, 1.1)
    before = tr.state.position_std_m
    assert tr.add_gps(1, 48, 2, 100) == "gps_duplicate"
    assert np.array_equal(tr.state.position_std_m, before)


def test_v3_04_a_smoother_does_not_count_a_fix_twice():
    out = [nvmt.run({"gps": {}, "stages": {"smoother": "batch"}}, still_imu(np.arange(31) / 10), many(ts))
           for ts in ([1, 2], [1, 2, 2, 2, 2])]
    assert np.array_equal(out[0].position_std_m, out[1].position_std_m) and len(out[0]) == len(out[1])


@pytest.mark.parametrize("rule", ["rewind", "ignore_delay"])
def test_v3_sibling_every_sensor_refuses_a_reading_given_twice(rule):
    tr = start(baro=nvmt.Barometer(unit="m"), mag=nvmt.Magnetometer(), wheel=nvmt.WheelSpeed(), late_data=rule)
    tr.add_gps(1, 48, 2, 100)
    for k in range(11, 31):
        tick(tr, k / 10)
        if k == 20:
            tr.add_gps(1.5, 48, 2, 100), tr.add_baro(1.5, 0), tr.add_mag(1.5, [21, 0, 43]), tr.add_wheel_speed(1.5, 1)
    P = tr.engine.state.P.copy()
    assert tr.add_gps(1.5, 48, 2, 100) == "gps_duplicate" and tr.add_baro(1.5, 0) == "baro_duplicate"
    assert tr.add_mag(1.5, [21, 0, 43]) == "mag_duplicate" and tr.add_wheel_speed(1.5, 1) == "wheel_duplicate"
    assert np.array_equal(P, tr.engine.state.P)
    car = nvmt.FixTracker(nvmt.GPS(), "car", "bicycle", wheel=nvmt.WheelSpeed(), steering=nvmt.Steering())
    assert [car.add_steering(1, 5), car.add_steering(1, 5)] == ["queued", "steering_duplicate"]


def _ranges(rows=slice(None), t=0.0):
    from sim.pvt import satellites_from_sky
    from sim.tracker import _ecef_to_ned_rotation as C
    s, p = satellites_from_sky(48, 2, 100, np.array([30, 55, 25, 70, 40, 35]), np.arange(0., 360., 60.), 2.656e7)
    d = np.linalg.norm(s - p, axis=1)
    raw = dict(t=np.full(6, t), sat=np.arange(6), sat_pos=s, sat_vel=np.zeros((6, 3)), pseudorange=d,
               range_rate=-(s - p) @ C(48, 2)[0] * 20 / d)
    return {k: v[rows] for k, v in raw.items()}


def test_v3_sibling_satellite_rows_given_twice_or_broken():
    one = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), _ranges())
    raw = _ranges([0, 1, 2, 3, 4, 5, 5, 5, 0])
    raw["pseudorange"][8] = np.nan
    two = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), raw)
    assert np.array_equal(one.position_std_m, two.position_std_m) and np.array_equal(one.position_ned, two.position_ned)
    assert two.flag_counts == {"sat_duplicate": 2, "sat_invalid": 1}


# heights ----------------------------------------------------------------------------------
@pytest.mark.parametrize("make", [start, lambda: nvmt.FixTracker(nvmt.GPS())])
def test_v3_05_a_missing_altitude_stays_unknown_however_often_it_is_missing(make):
    tr = make()
    tr.add_gps(1, 48, 2, speed=0)
    for k in range(11, 311):
        if tr.imu is not None:
            tick(tr, k / 10)
        tr.add_gps(k / 10, 48, 2, speed=0)
    # The height must stay unknown while the level position is known. Level, this used to ask for under 2 m,
    # which was wrong for the `Tracker`: 300 copies of one reading from a receiver that is good to 5 m are not
    # 300 readings, and averaging them does not make it better than 5 m. `FixTracker` still believes so.
    assert tr.state.position_std_m[2] > 900 and tr.state.position_std_m[0] < (2 if tr.imu is None else 6)
    if tr.imu is not None:
        tick(tr, 31.1)
    tr.add_gps(31.1, 48, 2, 1000)
    assert tr.state.alt == pytest.approx(1000, abs=2) and "gps_outlier_refused" not in tr.flag_counts


def test_v3_sibling_a_jump_to_a_fix_without_altitude_keeps_the_height():
    for tr in (start(), nvmt.FixTracker(nvmt.GPS(), "car")):
        tr.add_gps(1, 48, 2, 500)
        for k in range(11, 80):
            if tr.imu is not None:
                tick(tr, k / 10)
            if k % 10 == 0:
                tr.add_gps(k / 10, 48.1, 2)
        assert tr.flag_counts["position_reset_to_gps"] == 1
        assert tr.state.lat == pytest.approx(48.1, abs=1e-4)
        assert tr.state.alt == pytest.approx(500, abs=30) and tr.state.position_std_m[2] < 400


def test_v3_06_the_bicycle_starts_with_the_accuracy_of_its_fix():
    tr = nvmt.FixTracker(nvmt.GPS(), "car", "bicycle", wheel=nvmt.WheelSpeed(), steering=nvmt.Steering())
    tr.add_gps(0, 48, 2, 100, h_acc=30)
    assert np.allclose(tr.state.position_std_m[:2], 30)


def test_v3_07_a_wild_height_is_an_outlier_without_an_imu_too():
    tr = nvmt.FixTracker(nvmt.GPS())
    tr.add_gps(0, 48, 2, 100)
    tr.add_gps(1, 48, 2, 1100)
    assert tr.state.alt == pytest.approx(100) and tr.flag_counts["gps_outlier_refused"] == 1
    for t in range(2, 7):                              # but it cannot lock the track out
        tr.add_gps(t, 48, 2, 1100)
    assert tr.state.alt == pytest.approx(1100, abs=5) and tr.flag_counts["position_reset_to_gps"] == 1


def test_v3_25_a_first_climb_is_believed():
    tr = nvmt.FixTracker(nvmt.GPS())
    tr.add_gps(0, 48, 2, 100, vel_ned=[0, 0, -5])
    tr.advance(2)
    assert tr.state.alt == pytest.approx(110) and tr.state.velocity_ned[2] == -5


# clocks -----------------------------------------------------------------------------------
@pytest.mark.parametrize("hz", [None, 1, 10])
@pytest.mark.parametrize("delay", [0, 1, 5])
def test_v3_08_a_known_delay_obeys_the_same_deadline_as_arrival(hz, delay):
    arrival = np.array([10., 11., 12.])
    fixed = nvmt.run(nvmt.FixTracker(nvmt.GPS(delay_s=delay)), gps=many(arrival), output_hz=hz)
    explicit = nvmt.run(nvmt.FixTracker(nvmt.GPS()), output_hz=hz,
                        gps=many(arrival - delay, arrival=arrival))
    np.testing.assert_array_equal(fixed.time, explicit.time)
    np.testing.assert_allclose(fixed.position_ned, explicit.position_ned)
    assert fixed.flag_counts == explicit.flag_counts
    assert fixed.time[0] == 10 and fixed.time[-1] == 12
    if delay == 5:
        assert fixed.flag_counts["gps_too_old"] == 3 and not fixed.located.any()
    else:
        assert fixed.located.all() and not fixed.flag_counts


def test_per_fix_output_still_coasts_across_missing_fixes():
    gap = nvmt.run(nvmt.FixTracker(nvmt.GPS()), gps=many([1, 2, 6]))
    assert np.array_equal(gap.time, [1, 2, 3, 4, 5, 6])


def test_v3_09_a_refused_fix_says_nothing_about_the_imu():
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    assert tr.add_gps(1.7e9, 99, 2) == "gps_not_on_earth"
    for k in range(11, 111):
        tick(tr, k / 10)
    tr.add_gps(11, 48, 2, 100)
    assert tr.state.status == "tracking" and tr.imu_silent_s == 0


def test_v3_10_a_stamp_from_another_clock_is_refused_by_every_sensor():
    for far in (1.7e9, 1.7e12, 1e300):
        tr = start(baro=nvmt.Barometer(unit="m"), mag=nvmt.Magnetometer(unit="relative"), wheel=nvmt.WheelSpeed())
        tr.add_gps(1, 48, 2, 100)
        tick(tr, 1.1)
        tr.add_wheel_speed(1.0, 0)
        assert tr.add_mag(far, [0, 0, 1]) == "mag_time_jump" and tr.add_gps(far, 48, 2, 100) == "gps_time_jump"
        assert tr.add_baro(far, 0) == "baro_time_jump" and tr.add_wheel_speed(far, 1) == "wheel_time_jump"
        assert tr.add_imu(far, (0, 0, 0), (0, 0, -G)) == "imu_time_jump"           # one bad stamp
        assert tr.add_imu(1.2, (0, 0, 0), (0, 0, -G)) == "used"                    # does not end it
        assert not tr.engine.pending and tr.windows.speeds == [(1.0, 0.0)] and tr.state.status == "tracking"


def test_v3_sibling_a_real_long_pause_is_believed_at_the_second_stamp():
    tr = start()
    assert [tr.add_imu(9000 + k / 10, (0, 0, 0), (0, 0, -G)) for k in range(3)] == ["imu_time_jump", "used", "used"]
    fixes = nvmt.FixTracker(nvmt.GPS())
    fixes.add_gps(0, 48, 2, 100)
    assert [fixes.add_gps(t, 48, 2, 100) for t in (1e9, 1, 2)] == ["gps_time_jump", "used", "used"]
    assert [fixes.add_gps(t, 48, 2, 100) for t in (9000, 9001)] == ["gps_time_jump", "used"]


def test_v3_sibling_times_in_milliseconds_since_1970_do_not_break_the_compass():
    tr = nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), nvmt.Magnetometer(), tuning={"max_gap_s": 1e6})
    for k in range(40):
        tr.add_imu(1.7e12 + k * 0.1, (0, 0, 0), (0, 0, -G))
    tr.add_gps(1.7e12 + 3.5, 48, 2, 100)
    tr.add_imu(1.7e12 + 4, (0, 0, 0), (0, 0, -G))
    assert tr.add_mag(1.7e12 + 4, [21, 0, 43]) == "used"


# compass without GPS ------------------------------------------------------------------------
def test_v3_11_the_heading_is_found_again_after_a_hole():
    tr = pointing()
    tr.add_mag(1, EAST)
    assert tr.state.heading_deg == pytest.approx(90)
    for k in range(50, 61):
        tick(tr, k / 10)
    assert tr.state.heading_std_deg > 100 and tr.state.heading_from == "start"
    assert tr.add_mag(6, EAST) == "used"
    assert tr.state.heading_deg == pytest.approx(90) and tr.state.heading_std_deg == pytest.approx(10)


def test_v3_12_a_compass_reading_waits_for_its_time():
    tr = pointing()
    assert tr.add_mag(2, EAST) == "queued"
    for k in range(11, 20):
        tick(tr, k / 10)
        assert tr.state.heading_std_deg > 100
    tick(tr, 2.0)
    assert tr.state.heading_deg == pytest.approx(90, abs=1) and tr.state.heading_std_deg < 11


@pytest.mark.parametrize("gate", [True, False])
def test_v3_13_a_field_that_points_down_has_no_heading(gate):
    tr = pointing(mag_gate=gate)
    assert tr.add_mag(1, [0, 0, 50]) == "mag_disturbed" and tr.state.heading_std_deg > 100
    gps = start(mag=nvmt.Magnetometer(), mag_gate=gate)
    gps.add_gps(1, 48, 2, 100)
    tick(gps, 1.1)
    assert gps.add_mag(1.1, [0, 0, 48]) == "mag_disturbed" and gps.state.heading_std_deg > 100


# status ---------------------------------------------------------------------------------------
def test_v3_14_a_given_start_is_not_a_fix():
    tr = start()
    tr.start_at(48, 2, 5)
    s = tr.state
    assert s.status == "coasting" and s.gps_age_s is None and s.lat == pytest.approx(48)
    assert tr.health()["gps_age_s"] is None
    tick(tr, 1.1)
    assert tr.state.status == "coasting"
    tr.add_gps(1.1, 48, 2, 100)
    assert tr.state.status == "tracking" and tr.state.gps_age_s == 0
    x = nvmt.run({"gps": {}, "start": {"lat": 48, "lon": 2, "std_m": 5}}, still_imu(np.arange(31) / 10))
    assert x.status[-1] == "coasting" and np.isnan(x.gps_age_s).all() and x.located[-1]


def test_v3_15_the_status_follows_the_last_accepted_fix_at_once():
    tr = start()
    tr.add_gps(1, 48, 2, 100)
    for k in range(11, 61):
        tick(tr, k / 10)
    assert tr.state.status == tr.status == "coasting"
    tr.add_gps(5.9, 49, 2, 100)                        # refused: changes nothing
    assert tr.state.status == "coasting"
    tr.add_gps(6, 48, 2, 100)
    assert tr.state.status == tr.status == tr.health()["status"] == "tracking"


# settings ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("change", [{"alt": np.nan}, {"lat": "x"}, {"heading_deg": np.inf, "heading_std_deg": 3},
                                    {"std_m": np.nan}, {"lon": 999}, {"alt_std_m": 0, "alt": 1}])
def test_v3_16_a_start_must_be_numbers(change):
    with pytest.raises(nvmt.ConfigError, match="start"):
        nvmt.Config({"gps": {}, "start": {"lat": 48, "lon": 2, "std_m": 1, **change}})
    with pytest.raises(nvmt.ConfigError, match="start"):
        start().start_at(**{"lat": 48, "lon": 2, "std_m": 1, **change})


@pytest.mark.parametrize("fix,stop,says", [(5, 3, "never started"), (1, 1, "last IMU sample"), (None, 3, "never started")],
                         ids=["17", "18", "no fix"])
def test_v3_17_18_nothing_to_smooth_is_said(fix, stop, says):
    with pytest.raises(nvmt.DataError, match=says):
        nvmt.run({"gps": {}, "stages": {"smoother": "batch"}}, still_imu(np.arange(stop * 10 + 1) / 10),
                 many([] if fix is None else [fix]))


@pytest.mark.parametrize("cfg", [
    {"gps": {}, "stages": {"fusion": "position_only", "smoother": "batch"}},
    {"gps": {}, "stages": {"fusion": "position_only", "gap_aid": "hold_speed"}},
    {"gps": {}, "stages": {"fusion": "position_only"}, "start": {"lat": 1, "lon": 2, "std_m": 3}},
    {"gps": {}, "stages": {"attitude": "mekf"}}, {"stages": {"late_data": "drop"}},
    {"stages": {"smoother": "fixed_lag"}}, {"stages": {"fusion": "tight", "late_data": "drop"}},
    {"stages": {"fusion": "tight"}, "baro": {}}], ids=range(8))
def test_v3_19_a_setting_nothing_would_use_is_refused(cfg):
    with pytest.raises(nvmt.ConfigError, match="does nothing|does not use"):
        nvmt.Config(cfg)


def test_v3_20_check_and_run_agree_about_what_is_on_earth():
    imu = still_imu(np.arange(500) / 100)
    for bad in ({"lon": np.full(4, 999.0)}, {"lat": np.full(4, -95.0)}):
        g = {**many([1, 2, 3, 4]), **bad}
        assert "gps lat lon" in nvmt.check("car_gps", imu, g).names("error")
        assert nvmt.run("car_gps", imu, g).flag_counts["gps_not_on_earth"] == 4


WRONG = [{"stages": {"attitude": "meh"}}, {"gps": {}, "stages": {"gap_aid": "learned"}, "platform": "car"}, {"wheel": {}},
         {"gps": {}, "tuning": {"history_s": "x"}}, {"gps": {}, "platform": {"base": "car", "singer_tau_s": 0}},
         {"stages": {"fusion": "tight"}, "tuning": {"nonsense": 1}}, {"baro": {}}]


@pytest.mark.parametrize("cfg", WRONG, ids=range(len(WRONG)))
def test_v3_21_check_fails_where_run_fails(cfg, tmp_path):
    import yaml
    from nvmt.cli import main
    imu = still_imu(np.arange(500) / 100)
    sat = {"sat": _ranges()} if cfg.get("stages", {}).get("fusion") == "tight" else {}
    with pytest.raises(nvmt.ConfigError):
        nvmt.run(cfg, imu, **sat)
    np.savetxt(tmp_path / "i.csv", np.c_[imu["t"], imu["gyro"], imu["accel"]], delimiter=",",
               header="t,gx,gy,gz,ax,ay,az", comments="")
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(cfg))
    assert main(["check", str(tmp_path / "c.yaml"), "--imu", str(tmp_path / "i.csv")]) == 1


@pytest.mark.parametrize("key", ["stages", "tuning", "files", "gps", "imu", "start"])
@pytest.mark.parametrize("value", [True, 3, "x", [1]])
def test_v3_22_a_section_that_is_no_section(key, value):
    with pytest.raises(nvmt.ConfigError, match=key):
        nvmt.Config({"gps": {}, key: value}).tracker()
    with pytest.raises(nvmt.ConfigError, match="satellites"):
        nvmt.Config({"gps": {}, "stages": {"satellites": value}}).tracker()


def test_v3_23_every_number_a_setup_accepts_can_be_used():
    from nvmt.platforms import PLATFORMS
    refused = []
    for k, v in PLATFORMS["car"].items():
        if isinstance(v, (bool, str)):
            continue
        for model in ("cv", "ca", "singer", "ct"):
            for value in (0, float("inf")):
                try:
                    tr = start(platform={"base": "car", k: value}, forecast=model)
                    fixes = nvmt.FixTracker(nvmt.GPS(), {"base": "car", k: value}, model)
                except nvmt.ConfigError:
                    refused.append((k, value))
                    continue
                for x in (tr, fixes):
                    x.add_gps(1, 48, 2, 100, speed=5, course=10)
                    if x.imu is not None:
                        tick(x, 2)
                    x.add_gps(2, 48, 2, 100)
                    p = x.predict([1.0, 5.0])
                    assert np.isfinite(p.position_ned).all() and np.isfinite(p.std_m).all(), (k, value, model)
                    assert np.isfinite(x.state.position_std_m).all()
    assert ("singer_tau_s", 0) in refused and ("forecast_q", 0) not in refused


@pytest.mark.parametrize("tuning", [{"history_s": np.nan}, {"gate_chi2": 0}, {"align_s": -1}, {"exact_timing": 3},
                                    {"coast_after_s": "3"}, {"recover_after": True}, {"mag_std_deg": None}])
def test_v3_sibling_tuning_must_be_possible(tuning):
    with pytest.raises(nvmt.ConfigError, match=f"tuning.{list(tuning)[0]}"):
        nvmt.Tracker(nvmt.IMU(), nvmt.GPS(), tuning=tuning)
    for bad in (lambda: nvmt.WheelSpeed(lag_s=np.nan), lambda: nvmt.Magnetometer(declination_deg=np.nan),
                lambda: nvmt.GPS(delay_s=np.nan), lambda: nvmt.Conditioning(quiet_s=np.nan)):
        with pytest.raises(nvmt.ConfigError):
            bad()


# the rest -------------------------------------------------------------------------------------
def test_v3_24_raw_ranges_place_the_antenna_not_the_imu():
    for arm in (0, 2):
        x = nvmt.run_tight(nvmt.IMU(), still_imu(np.arange(11) / 10), _ranges(), lever_arm_m=[arm, 0, 0])
        assert np.allclose(x.position_ned[0], [-arm, 0, 0], atol=1e-5)
        assert x.position_ned[-1, 0] == pytest.approx(20 - arm, abs=1e-3)


def test_v3_26_check_never_says_ok_without_a_number():
    d = still_imu(np.arange(1001) / 100)
    d["accel"][:200] = 0
    r = nvmt.check({}, d)
    assert "gravity at the start" in r.names("warning") and "nan" not in str(r)
    assert nvmt.run({}, d).status[-1] == "orienting"
    d["accel"][:400] = 0                               # now the tracker gives up, and check says so
    assert "gravity direction" in nvmt.check({}, d).names("error")
    with pytest.raises(nvmt.NvmtError, match="feel gravity"):
        nvmt.run({}, d)
    r = nvmt.Report()
    r.add("ok", "x", "within nan deg")
    assert r.names("ok") == []


def test_v3_sibling_impossible_numbers_do_not_reach_the_filter():
    tr = start(baro=nvmt.Barometer(unit="m"), mag=nvmt.Magnetometer(), wheel=nvmt.WheelSpeed())
    tr.add_gps(1, 48, 2, 100)
    assert tr.add_imu(1.1, (1e200, 0, 0), (0, 0, -G)) == tr.add_imu(1.1, (0, 0, 0), (0, 0, 1e200)) == "imu_invalid_sample"
    assert tr.add_baro(1.1, 1e200) == "baro_out_of_range" and tr.add_mag(1.1, [1e200, 0, 0]) == "mag_invalid"
    assert tr.add_wheel_speed(1.1, 1e200) == "wheel_invalid"
    tick(tr, 1.2)
    assert tr.add_gps(1.2, 48, 2, 1e200, speed=1e200, course=1, vel_ned=[1e200, 0, 0]) == "used"
    assert np.isfinite(tr.engine.state.P).all() and tr.state.alt == pytest.approx(100, abs=1)
