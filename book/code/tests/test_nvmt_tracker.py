"""The public tracker on real recordings, and what it does when things go wrong.

Reference for the walks: a separate foot-mounted system, turned and shifted onto the track
as the book does. For the cars: the data set's own fused pose, which is not survey truth."""
import time

import numpy as np
import pytest

import nvmt
from nvmt_data import CAR, CARS, PERSON, WALKS, T, at, car, car_error, pct, rows, walk, walk_error


def cfg(base=PERSON, **kw):
    return {**base, **kw}


# -- accuracy through the public door, next to the book's numbers ------------------------
BOOK_WALKING = {WALKS[0]: (6.15, 25.67, 41.01), WALKS[1]: (0.67, 1.74, 2.35)}
BOOK_STANDING = {WALKS[0]: (5.00, 6.15, 6.41), WALKS[1]: (0.92, 1.03, 1.06)}


@pytest.mark.parametrize("name", WALKS)
def test_real_walk_is_as_good_as_the_book(name):
    z, imu, gps = walk(name)
    tr = nvmt.run(PERSON, imu=imu, gps=gps)
    _, e, walking, standing = walk_error(z, tr)
    assert np.all(pct(e[walking]) < np.array(BOOK_WALKING[name]) * 1.05 + 0.05)
    assert np.all(pct(e[standing]) < np.array(BOOK_STANDING[name]) * 1.05 + 0.1)
    assert tr.status[0] == "aligning" and "gps_outlier_refused" not in tr.flag_counts


@pytest.mark.parametrize("name,book", zip(CARS, [(1.59, 1.74, 1.79), (1.65, 2.51, 2.59)]))
def test_real_car_is_as_good_as_the_book(name, book):
    z, imu, gps = car(name)
    tr = nvmt.run(CAR, imu=imu, gps=gps)
    assert np.all(pct(car_error(z, tr)) < np.array(book) * 1.1)
    assert tr.flag_counts["heading_taken_from_course"] == 1


# -- late and irregular data -------------------------------------------------------------
@pytest.mark.parametrize("delay", [0.5, 2.0])
def test_late_gps_is_rewound(delay):
    z, imu, gps = walk(WALKS[1])
    base = nvmt.run(PERSON, imu=imu, gps=gps)
    late = nvmt.run(PERSON, imu=imu, gps={**gps, "arrival": gps["t"] + delay})
    naive = nvmt.run(PERSON, imu=imu, gps={**gps, "t": gps["t"] + delay})
    med = {}
    for k, tr in (("base", base), ("late", late), ("naive", naive)):
        _, e, walking, _ = walk_error(z, tr)
        med[k] = np.median(e[walking])
    assert med["late"] < med["base"] + 0.15 * delay + 0.05
    assert med["naive"] > med["late"] + 0.3
    # look back to a moment whose fixes have all arrived: both runs say the same there
    then = imu["t"][-1] - delay - 0.2
    # (each track counts metres from the first fix it used, so compare on the Earth)
    a, b = (T.geodetic_to_ned(*T.ned_to_geodetic(tr.tracker.engine.state_at(then).x[0], *tr.origin),
                              *base.origin) for tr in (late, base))
    assert np.linalg.norm(a - b) < 0.02


def test_rates_may_change_while_running():
    z, imu, gps = walk(WALKS[1])
    n, t = np.arange(len(imu["t"])), imu["t"]
    keeps = {"50": n >= 0, "25": n % 2 == 0,
             "mixed": np.where((t // 20) % 2 == 0, True, n % 2 == 0)}
    out = {}
    for k, keep in keeps.items():
        tr = nvmt.run(PERSON, imu=rows(imu, keep), gps=gps)
        _, e, walking, _ = walk_error(z, tr)
        std = np.median(np.hypot(*tr.position_std_m[tr.located][:, :2].T))
        out[k] = (*pct(e[walking]), std)
    for k in ("25", "mixed"):
        assert abs(out[k][0] - out["50"][0]) < 0.25, out
        assert abs(out[k][1] - out["50"][1]) < 0.25, out
        assert out[k][3] == pytest.approx(out["50"][3], rel=0.05), out


# -- GPS gaps ----------------------------------------------------------------------------
def test_gps_gap_grows_uncertainty_then_recovers():
    z, imu, gps = walk(WALKS[1])
    full = nvmt.run(PERSON, imu=imu, gps=gps)
    tr = nvmt.run(PERSON, imu=imu, gps=rows(gps, (gps["t"] < 120) | (gps["t"] > 150)))
    s = np.hypot(*tr.position_std_m[:, :2].T)
    i = lambda x: np.searchsorted(tr.time, x)                                   # noqa: E731
    assert s[i(149)] > 10 * s[i(119)]
    assert tr.status[i(119)] == "tracking" and tr.status[i(130)] == "coasting"
    assert tr.status[i(153)] == "tracking" and s[i(155)] < 3
    off = np.linalg.norm((tr.position_ned - full.position_ned)[:, :2], axis=1)
    assert off[i(149)] > 3.0 and off[i(160)] < 1.5


def test_hold_speed_helps_over_a_long_gap_and_states_its_error():
    z, imu, gps = walk(WALKS[1])
    full = nvmt.run(PERSON, imu=imu, gps=gps)
    ratio = []
    for a in (60.0, 120.0):
        cut = rows(gps, (gps["t"] < a) | (gps["t"] > a + 60))
        med = []
        for aid in ("none", "hold_speed"):
            tr = nvmt.run(cfg(stages={"gap_aid": aid}), imu=imu, gps=cut)
            t, e, _, _ = walk_error(z, tr, on=full)
            m = (t > a) & (t < a + 60)
            med.append(np.median(e[m]))
            std = np.interp(t, tr.time, np.hypot(*tr.position_std_m[:, :2].T))
        assert med[1] < 0.5 * med[0]
        ratio.append(np.median(e[m] / std[m]))
    assert max(ratio) < 1.5


# -- bad fixes ---------------------------------------------------------------------------
def test_outliers_are_refused_but_cannot_lock_the_filter_out():
    _, imu, gps = walk(WALKS[1])
    imu, gps = rows(imu, imu["t"] < 120), rows(gps, gps["t"] < 120)
    base = nvmt.run(PERSON, imu=imu, gps=gps)
    few = {**gps, "lat": gps["lat"].copy()}
    few["lat"][[70, 80, 81]] += 0.01                                    # 1.1 km off
    tr = nvmt.run(PERSON, imu=imu, gps=few)
    assert tr.flag_counts["gps_outlier_refused"] == 3
    assert np.linalg.norm((tr.position_ned - base.position_ned)[-1][:2]) < 1.0
    moved = {**gps, "lat": np.where(gps["t"] > 60, gps["lat"] + 0.01, gps["lat"])}
    tr = nvmt.run(PERSON, imu=imu, gps=moved)
    assert tr.flag_counts["position_reset_to_gps"] == 1
    off = (tr.position_ned - base.position_ned)[:, 0]
    assert abs(off[np.searchsorted(tr.time, 59)]) < 1
    assert off[np.searchsorted(tr.time, 70)] == pytest.approx(1112, abs=5)
    # the trap this avoids: without recovery the same data is refused for good
    stuck = nvmt.run(cfg(tuning={"recover_after": 10**9}), imu=imu, gps=moved)
    assert stuck.flag_counts["gps_outlier_refused"] > 20


def tracker(**kw):
    return nvmt.Tracker(nvmt.IMU(gyro_bias=0.5), gps=nvmt.GPS(), **kw)


def still(tr, t0, t1, hz=100.0):
    for i in range(int(round((t1 - t0) * hz))):
        tr.add_imu(t0 + i / hz, (0, 0, 0), (0, 0, -T.G))


def test_start_needs_nothing_and_heading_is_honest():
    tr = tracker()
    assert tr.state.status == "waiting_imu" and tr.state.lat is None
    still(tr, 0, 0.5)
    assert tr.state.status == "aligning"
    still(tr, 0.5, 2)
    s = tr.state
    assert s.status == "waiting_gps" and abs(s.roll_deg) < 0.1 and s.lat is None
    assert tr.add_gps(1.9, 48.0, 2.0, 100.0, h_acc=3.0) == "used"
    s = tr.state
    assert s.status == "tracking" and s.lat == pytest.approx(48.0)
    assert s.heading_std_deg == pytest.approx(103.9, abs=0.2) and "heading_unknown" in s.flags
    assert s.course_deg is None


def test_heading_from_motion_alone_is_not_claimed():
    """The walk again with the sensor axes declared a quarter turn apart: a heading that was really
    known would move by the same quarter turn. It does not, so it must be stated as unknown."""
    _, imu, gps = walk(WALKS[0])
    ends = []
    for quarter in range(4):
        c, s = np.cos(np.pi / 2 * quarter), np.sin(np.pi / 2 * quarter)
        M = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.diag([1.0, -1, -1])
        tr = nvmt.run(cfg(imu={"preset": "industrial", "axes": M.tolist()}), imu=imu, gps=gps, output_hz=1)
        ends.append(np.radians(tr.heading_deg[-30:] + 90 * quarter))
        assert tr.heading_std_deg[-1] > 100 and "heading_unknown" in tr.tracker.state.flags
    mean = [np.exp(1j * e).mean() for e in ends]
    assert max(abs(np.degrees(np.angle(a / b))) for a in mean for b in mean) > 45


def test_each_unused_fix_says_why():
    tr = tracker()
    still(tr, 0, 8)
    add = lambda t, **k: tr.add_gps(t, 48.0, 2.0, 100.0, **{"h_acc": 3.0, **k})  # noqa: E731
    assert add(7.9) == "used"
    still(tr, 8, 12)
    assert add(11.0) == "used" and add(11.0) == "gps_duplicate"
    assert add(7.95) == "too_old"
    assert add(11.5, h_acc=500) == "gps_poor_accuracy"
    assert tr.add_gps(11.6, float("nan"), 2.0) == "gps_invalid"
    assert add(12.5) == "queued"
    assert {"gps_duplicate", "gps_too_old", "gps_poor_accuracy", "gps_invalid"} <= set(tr.flag_counts)
    assert "gps_poor_accuracy" in tr.state.flags
    assert tr.add_gps(12.0, 122.4, 37.7) == "gps_not_on_earth"          # swapped


def test_a_missing_altitude_is_flagged_and_not_believed():
    tr = tracker()
    still(tr, 0, 3)
    tr.add_gps(2.9, 48.0, 2.0)
    assert "gps_no_altitude" in tr.state.flags and tr.state.position_std_m[2] > 500


# -- bad IMU data ------------------------------------------------------------------------
def test_time_going_backwards_is_a_clear_error():
    tr = tracker()
    still(tr, 0, 1)
    with pytest.raises(nvmt.TimeOrderError, match="backwards.*Sort"):
        tr.add_imu(0.5, (0, 0, 0), (0, 0, -T.G))
    tr.add_imu(0.99, (0, 0, 0), (0, 0, -T.G))
    assert tr.flag_counts == {"imu_repeated_time": 1}


def test_bad_samples_gaps_and_clipping_are_flagged():
    tr = tracker()
    still(tr, 0, 5)
    tr.add_gps(4.5, 48.0, 2.0, 100.0, h_acc=3.0)
    tr.add_imu(5.0, (np.nan, 0, 0), (0, 0, -T.G))
    still(tr, 5.01, 6)
    before = tr.state.position_std_m[0]
    still(tr, 7.0, 7.02)                                               # a 1 s hole
    assert "imu_gap" in tr.state.flags and tr.state.position_std_m[0] > before
    var = tr.engine.state.heading_var()
    tr.add_imu(7.02, (40.0, 0, 0), (0, 0, -T.G))                       # beyond 2000 deg/s
    assert "imu_clipped" in tr.state.flags and tr.engine.state.heading_var() >= var
    still(tr, 12, 14)                                                  # a 5 s hole: start again
    assert tr.state.status == "waiting_gps"
    assert {"imu_invalid_sample", "restarted_after_imu_gap"} <= set(tr.flag_counts)
    assert tr.add_gps(13.9, 48.001, 2.0, 100.0, h_acc=3.0) == "used"
    assert tr.state.lat == pytest.approx(48.001, abs=1e-5)


def test_wrong_accelerometer_unit_stops_with_advice():
    tr = tracker()
    with pytest.raises(nvmt.NvmtError, match="accel_unit"):
        for i in range(400):
            tr.add_imu(i / 100, (0, 0, 0), (0, 0, -1.0))


# -- other sensors -----------------------------------------------------------------------
def simulated(seconds=90.0):
    """The book's simulated winding trip, with a compass reading from the Earth field model."""
    import datetime as dt

    from sim.attitude import rotmat
    from sim.wmm import field_at
    t, g, a, fixes, truth = T.simulate_tracker_scenario(duration_s=seconds, seed=4)
    here = (47.0, 8.0, 400.0)
    f = field_at(47.0, 8.0, 0.4, date=dt.date.today(), auto_epoch=True)
    B = np.array([f["X_uT"], f["Y_uT"], f["Z_uT"]])
    mag = np.array([rotmat(q).T @ B for q in truth["quat"]])
    return t, g, a, fixes, truth, here, mag + np.random.default_rng(0).normal(0, 0.3, mag.shape)


def feed_simulated(tr, data, iron=0.0, until=1e9):
    t, g, a, fixes, truth, here, mag = data
    k = 0
    for i in range(len(t)):
        if t[i] > until:
            break
        while k < len(fixes) and fixes[k].t <= t[i]:
            x = fixes[k]
            la, lo, al = T.ned_to_geodetic(x.pos_ned, *here)
            tr.add_gps(x.t, la, lo, al, h_acc=3.0, v_acc=4.5, vel_ned=x.vel_ned, speed_acc=0.3)
            k += 1
        tr.add_imu(t[i], g[i], a[i])
        if i % 10 == 0 and tr.mag:
            tr.add_mag(t[i], mag[i] + iron)
    q = truth["quat"][i - (t[i] > until)]
    R = T.rotmat(q)
    off = tr.state.heading_deg - np.degrees(np.arctan2(R[1, 0], R[0, 0]))
    return abs((off + 180) % 360 - 180)


def test_compass_gives_the_heading_and_a_magnet_is_refused():
    data = simulated()
    base = dict(gps=nvmt.GPS(), mag=nvmt.Magnetometer())
    with_mag = nvmt.Tracker(nvmt.IMU(), **base)
    early = feed_simulated(with_mag, data, until=8.0)
    assert early < 12 and with_mag.state.heading_std_deg < 15
    without = nvmt.Tracker(nvmt.IMU(), gps=nvmt.GPS())
    feed_simulated(without, data, until=8.0)
    assert without.state.heading_std_deg > with_mag.state.heading_std_deg
    magnet = nvmt.Tracker(nvmt.IMU(), **base)
    feed_simulated(magnet, data, iron=np.array([60.0, 0, 0]))
    assert magnet.flag_counts["mag_disturbed"] > 50
    fixed = nvmt.Tracker(nvmt.IMU(), gps=nvmt.GPS(), mag=nvmt.Magnetometer(hard_iron=(60.0, 0, 0)))
    assert feed_simulated(fixed, data, iron=np.array([60.0, 0, 0])) < 12


def test_barometer_steadies_the_height_and_survives_bad_values():
    data = simulated(60.0)
    t, g, a, fixes, truth, here, _ = data
    out = {}
    for baro in (None, nvmt.Barometer(noise_m=0.4)):
        tr = nvmt.Tracker(nvmt.IMU(), gps=nvmt.GPS(), baro=baro)
        from sim.baro import height_to_pressure_pa
        k, err = 0, []
        for i in range(len(t)):
            while k < len(fixes) and fixes[k].t <= t[i]:
                la, lo, al = T.ned_to_geodetic(fixes[k].pos_ned, *here)
                tr.add_gps(fixes[k].t, la, lo, al, h_acc=3.0, v_acc=4.5, vel_ned=fixes[k].vel_ned)
                k += 1
            tr.add_imu(t[i], g[i], a[i])
            if baro and i % 10 == 0:
                tr.add_baro(t[i], height_to_pressure_pa(400.0 - truth["pos"][i][2]) / 100.0)
            if t[i] > 15:
                err.append(tr.state.alt - (400.0 - truth["pos"][i][2]))
        out[baro is None] = np.std(err)
    assert out[False] < 0.7 * out[True]
    assert tr.add_baro(60.0, 0.0) == "baro_out_of_range"


def test_wheel_speed_helps_the_car_through_most_gaps():
    """One real drive, six overlapping 15 s gaps. Better in most, not in all."""
    z, imu, gps = car(CARS[1])
    wheel = {"t": z["can_t_s"], "wheel": z["can_speed_ms"]}
    p90 = []
    for a in (15, 20, 25, 30, 35, 40):
        cut = rows(gps, (gps["t"] < a) | (gps["t"] > a + 15))
        p90.append([pct(car_error(z, nvmt.run(c, imu=imu, gps=cut, wheel=w), a, a + 15))[1]
                    for c, w in ((CAR, None), (cfg(CAR, wheel={}), wheel))])
    p90 = np.array(p90)
    assert (p90[:, 1] < p90[:, 0]).sum() >= 4 and np.median(p90[:, 1]) < np.median(p90[:, 0]), p90


# -- output ------------------------------------------------------------------------------
def test_forecast_health_and_record():
    z, imu, gps = walk(WALKS[1])
    imu, gps = rows(imu, imu["t"] < 150), rows(gps, gps["t"] < 150)
    tr = nvmt.Config(PERSON).tracker(record=True)
    with pytest.raises(nvmt.NvmtError, match="Nothing to predict"):
        tr.predict(1.0)
    nvmt.run(tr, imu=imu, gps=gps)
    p = tr.predict([0.5, 1.0, 5.0])
    s = tr.state
    assert np.allclose(p.position_ned[1], s.position_ned[:2] + s.velocity_ned[:2])
    assert np.all(np.diff(p.std_m[:, 0]) > 0) and p.lat[0] == pytest.approx(s.lat, abs=1e-4)
    assert np.hypot(*tr.predict(2.0).std_m[0]) > np.hypot(*s.position_std_m[:2])
    h = tr.health()
    assert h["imu_rate_hz"] == pytest.approx(50, abs=1) and h["status"] == "tracking"
    rec = tr.session_record()
    assert rec["duration_s"] == 150.0 and not {"lat", "lon", "position"} & set(rec)
    assert "fusion" in str(tr.system())
    with pytest.raises(nvmt.NvmtError, match="record=True"):
        nvmt.Config(PERSON).tracker().session_record()


def test_forecast_is_honest_on_the_real_walk():
    """Five seconds ahead: the real walk lands inside two stated sigma most of the time."""
    z, imu, gps = walk(WALKS[1])
    full = nvmt.run(PERSON, imu=imu, gps=gps)
    tr = nvmt.Config(PERSON).tracker()
    hits = []

    def each(x):
        t = x._t
        if t > 60 and t < 390 and x._due("test", t, 5.0):
            p = x.predict(2.0)
            hits.append(np.linalg.norm(at(full, np.array([t + 2.0]))[0] - p.position_ned[0])
                        / np.hypot(*p.std_m[0]))
    from nvmt.files import feed
    feed(tr, {"imu": imu, "gps": gps}, each)
    assert len(hits) > 50 and 0.6 < np.mean(np.array(hits) < 2.0)


def test_runs_much_faster_than_the_sensors():
    _, imu, gps = walk(WALKS[1])
    tr = nvmt.Config(PERSON).tracker()
    n = 5000
    t0 = time.perf_counter()
    for i in range(n):
        tr.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    per_sample = (time.perf_counter() - t0) / n
    assert 0.01 / per_sample > 10                                      # against 100 Hz
