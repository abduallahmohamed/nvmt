"""Attitude without GPS: the live filters against the book's, and the mode itself against real
optical truth (two BROAD recordings travel with the examples)."""
import sys

import numpy as np
import pytest

import nvmt
from nvmt.orient import LiveAttitude
from nvmt_data import CODE
from sim import attitude as A

EX = CODE / "examples" / "data"


def tumbling(n=3000, fs=100.0, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fs
    w = np.c_[0.8 * np.sin(0.7 * t), 0.6 * np.cos(0.5 * t), 0.9 * np.sin(0.3 * t + 1)]
    q, up, north = A.qnorm(np.array([0.9, 0.2, -0.1, 0.3])), [], []
    for x in w:
        q = A.qnorm(A.qmul(q, A.dq_from_omega(x, 1 / fs)))
        up.append(A.rotate_nav_to_body(q, np.array([0, 0, 1.0])))
        north.append(A.rotate_nav_to_body(q, np.array([0, 0.45, -0.89])))
    return (w + rng.normal(0, 0.01, w.shape) + 0.01, 9.80665 * np.array(up) + rng.normal(0, 0.2, w.shape),
            49 * np.array(north) + rng.normal(0, 0.5, w.shape), fs)


@pytest.mark.parametrize("compass", [True, False])
@pytest.mark.parametrize("gate", [None, 0.02])
@pytest.mark.parametrize("kind", ["madgwick", "mahony", "mekf"])
def test_one_step_at_a_time_is_the_books_filter(kind, gate, compass):
    g, a, m, fs = tumbling()
    ref = A.run_filter(kind, g, a, m if compass else None, fs, acc_gate=gate)
    f = LiveAttitude(kind, acc_gate=gate)
    f.q = A._init_state(a[0], m[0] if compass else None)
    out = []
    for i in range(len(g)):
        f.held = (0.0, m[i]) if compass else None
        f.step(g[i], a[i], 1 / fs)
        out.append(f.q)
    assert np.abs(np.array(out) - ref).max() < 1e-9


def test_vqf_live_is_vqf_and_survives_a_rate_change():
    vqf = pytest.importorskip("vqf")
    g, a, m, fs = tumbling(6000)
    ref = vqf.VQF(1 / fs).updateBatch(g, a, m)["quat9D"]
    f = LiveAttitude("vqf")
    f.q, f.north = A._init_state(a[0], m[0]), True
    for i in range(len(g)):
        f.held = (0.0, m[i])
        f.step(g[i], a[i], 1 / fs)
        if i == 2999:
            assert np.abs(np.abs(f.q @ ref[i]) - 1) < 1e-9
    f.held = None
    for i in range(0, 2000, 4):
        f.step(g[i], a[i], 4 / fs)
    assert f.vqf_dt == pytest.approx(4 / fs) and np.isfinite(f.q).all()


# -- the mode ------------------------------------------------------------------------------
def play(tr, n=2000, hz=100.0, rate=(0, 0, 0), field=(21.0, 0.0, 43.0), t0=0.0, mag_hz=25.0):
    for k in range(n):
        t = t0 + k / hz
        if tr.mag is not None and k % int(hz / mag_hz) == 0:
            yaw = rate[2] * max(0.0, t - t0)
            c, s = np.cos(yaw), np.sin(yaw)
            tr.add_mag(t, [c * field[0] + s * field[1], -s * field[0] + c * field[1], field[2]])
        tr.add_imu(t, rate if k else (0, 0, 0), (0, 0, -9.80665))


def test_it_gives_attitude_and_never_a_position():
    tr = nvmt.Tracker(nvmt.IMU(), mag=nvmt.Magnetometer(), platform="custom")
    assert tr.state.status == "waiting_imu"
    play(tr, 400)
    s = tr.state
    assert s.status == "orienting" and abs(s.roll_deg) < 0.5 and abs(s.pitch_deg) < 0.5
    assert min(s.heading_deg, 360 - s.heading_deg) < 1 and s.heading_from == "magnetic north"
    assert s.lat is s.position_ned is s.speed is s.position_std_m is s.gps_age_s is None
    assert s.heading_std_deg < 15 and "heading_unknown" not in s.flags
    for ask, says in ((lambda: tr.predict(1.0), "no GPS"), (lambda: tr.add_gps(1, 48, 2), "attitude only"),
                      (lambda: tr.start_at(48, 2, 5), "needs a tracker with gps")):
        with pytest.raises(nvmt.NvmtError, match=says):
            ask()
    assert tr.health()["status"] == "orienting" and "attitude only" in str(tr.system())
    for wrong in (dict(baro=nvmt.Barometer()), dict(gap_aid="hold_speed"),
                  dict(wheel=nvmt.WheelSpeed(), platform="car")):
        with pytest.raises(nvmt.ConfigError, match="Without a GPS"):
            nvmt.Tracker(nvmt.IMU(), **wrong)


def test_heading_turns_the_right_way_and_declination_is_added():
    tr = nvmt.Tracker(nvmt.IMU(), mag=nvmt.Magnetometer(declination_deg=10.0), platform="custom")
    play(tr, 300)
    start = tr.state.heading_deg
    assert start == pytest.approx(10.0, abs=1) and tr.state.heading_from == "north"
    play(tr, 900, rate=(0, 0, np.radians(10)), t0=3.0)     # clockwise seen from above
    assert tr.state.heading_deg == pytest.approx(100, abs=4)


def test_without_a_compass_north_stays_unknown_and_drift_is_stated():
    tr = nvmt.Tracker(nvmt.IMU(), platform="custom")
    play(tr, 300)
    early = tr.state.heading_drift_deg
    play(tr, 6000, t0=3.0)
    s = tr.state
    assert s.heading_from == "start" and s.heading_std_deg > 103 and "heading_unknown" in s.flags
    assert s.heading_drift_deg > early + 0.5


def test_a_magnet_is_left_out_and_holes_are_flagged():
    tr = nvmt.Tracker(nvmt.IMU(), mag=nvmt.Magnetometer(), platform="custom")
    play(tr, 1500)
    for k in range(300):                                   # a magnet comes near for 3 s
        t = 15.0 + k / 100
        assert tr.add_mag(t, [-60, 30, 43]) == "mag_disturbed"
        tr.add_imu(t, (0, 0, 0), (0, 0, -9.80665))
    h = tr.state.heading_deg
    assert min(h, 360 - h) < 1 and tr.flag_counts["mag_disturbed"] == 300
    naive = nvmt.Tracker(nvmt.IMU(), mag=nvmt.Magnetometer(), platform="custom", mag_gate=False)
    play(naive, 1500)
    for k in range(300):
        naive.add_mag(15 + k / 100, [-60, 30, 43])
        naive.add_imu(15 + k / 100, (0, 0, 0), (0, 0, -9.80665))
    h = naive.state.heading_deg
    assert min(h, 360 - h) > 3
    assert tr.add_mag(17.0, [21, 0, 43]) == "mag_too_old"
    before = tr.state.heading_drift_deg
    tr.add_imu(19.0, (0, 0, 0), (0, 0, -9.80665))
    assert "imu_gap" in tr.state.flags and tr.state.heading_drift_deg > before
    tr.add_imu(30.0, (0, 0, 0), (0, 0, -9.80665))
    assert tr.state.status == "aligning"


sys.path.insert(0, str(CODE / "examples"))
IMU, MAG = EX / "broad_turning_imu.csv", EX / "broad_turning_mag.csv"


def test_real_recording_against_optical_truth():
    from common import attitude_errors, load_turning
    imu, mag, ref = load_turning()
    tr = nvmt.run("orientation_9axis", imu=imu, mag=mag)
    settled = tr.tracker.hard_iron.settled_at
    assert settled < 25 and tr.status[-1] == "orienting" and not tr.located.any()
    h, tilt = attitude_errors(tr, ref, settled + 1)
    assert np.median(h) < 3 and np.percentile(h, 90) < 5 and np.median(tilt) < 2
    late = ref[ref[:, 0] >= settled + 1, 0]
    assert np.mean(h < 2 * np.interp(late, tr.time, tr.heading_std_deg)) > 0.9     # it says how good it is
    six = nvmt.run("orientation_6axis", imu=imu)
    h, tilt = attitude_errors(six, ref)
    assert np.median(tilt) < 2.5 and six.heading_std_deg[-1] > 100
    assert np.mean(h < 2 * six.heading_drift_deg[-1]) > 0.95


def test_files_of_the_mode(tmp_path):
    tr = nvmt.run("orientation_9axis", imu=IMU, mag=MAG, output_hz=10)
    head = tr.to_csv(tmp_path / "o.csv").read_text().splitlines()[0]
    assert head == "t_s,status,roll_deg,pitch_deg,heading_deg,heading_std_deg,heading_drift_deg"
    assert tr.plot(tmp_path / "o.png").stat().st_size > 10_000 and "attitude only" in tr.summary()
    with pytest.raises(nvmt.DataError, match="no positions"):
        tr.to_gpx(tmp_path / "o.gpx")
