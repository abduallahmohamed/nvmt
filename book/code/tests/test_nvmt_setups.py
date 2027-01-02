"""The ready setups: honest, changeable, and the untried ones hold up in simulation."""
import numpy as np
import pytest
import yaml

import nvmt
import nvmt_sim as S
from nvmt.cli import main
from nvmt.platforms import HELP, PLATFORMS, resolve
from nvmt.setups import names

WANTED = {"walk_gps", "walk_gps_baro", "car_gps", "car_gps_wheels", "orientation_9axis", "orientation_6axis",
          "low_power"}
SIMULATED = {"robot_gps_wheels": S.robot, "drone_gps_baro": S.drone, "boat_gps": S.boat}
FLU = np.diag([1.0, -1, -1])


def test_each_setup_says_what_it_was_tested_on():
    assert WANTED | set(SIMULATED) == set(names())
    for s in nvmt.setups():
        assert s.use and len(s.tested_on) > 20 and "\n" not in s.use
        assert ("simulation only, not tried on a real one" == s.tested_on) == (s.name in SIMULATED)
        assert not s.name.startswith("orientation") or "gps" not in s.sensors
        assert nvmt.Config.setup(s.name).tracker().state.status in ("waiting_imu",)
        text = s.path.read_text()
        assert text.startswith("#") and text.count("#") >= 3        # commented in plain words
    drift = next(s for s in nvmt.setups() if s.name == "orientation_6axis").tested_on
    assert "drifts" in drift.lower()


def test_every_field_can_be_changed():
    c = nvmt.Config.setup("car_gps", gps={"position_std_m": 2.0}, tuning={"history_s": 7.0},
                          platform={"top_speed_ms": 60.0}, imu={"axes": "FLU"})
    tr = c.tracker()
    assert tr.gps.position_std_m == 2.0 and tr.tuning.history_s == 7.0 and tr.imu.axes == "FLU"
    assert tr.plat["top_speed_ms"] == 60.0 and tr.plat["course_heading"] and "changed" in tr.platform
    assert tr.imu.accel_noise == 150.0                              # the rest stays
    assert nvmt.Config.setup("car_gps").tracker().gps.position_std_m == 2.1
    assert nvmt.Config.setup("walk_gps_baro", baro=False).tracker().baro is None
    with pytest.raises(nvmt.ConfigError, match="walk_gps"):
        nvmt.Config.setup("walk")
    d = yaml.safe_load(c.to_yaml())                                 # nothing is hidden
    assert nvmt.Config(d).tracker().plat == tr.plat and "setup" not in d


def test_a_file_can_start_from_a_setup(tmp_path, capsys):
    p = tmp_path / "mine.yaml"
    p.write_text("setup: walk_gps\ngps: {position_std_m: 3}\n")
    assert nvmt.Config.load(p).tracker().gps.position_std_m == 3
    assert main(["init", "--setup", "car_gps_wheels", "-o", str(tmp_path / "car.yaml")]) == 0
    assert "wheel" in nvmt.Config.load(tmp_path / "car.yaml").parts
    assert main(["init", "--setup", "nope", "-o", str(tmp_path / "x.yaml")]) == 1
    assert main(["setups"]) == 0 and "Tested on" in capsys.readouterr().out


def test_platform_assumptions_are_visible_and_nothing_else_looks_at_the_name():
    assert all(set(p) == set(HELP) for p in PLATFORMS.values())
    custom = PLATFORMS["custom"]
    assert not custom["course_heading"] and not custom["zero_velocity"] and custom["vertical_std_ms"] >= 1000
    assert custom["top_speed_ms"] >= max(p["top_speed_ms"] for p in PLATFORMS.values())
    for k in ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw"):
        assert custom[k] == max(PLATFORMS[p][k] for p in ("person", "car"))
    for wrong, says in (({"base": "car", "speed": 1}, "no setting 'speed'"), ("boat", "nvmt platforms"),
                        ({"base": "car", "top_speed_ms": -1}, "zero or more"),
                        ({"base": "car", "course_heading": 3}, "true or false")):
        with pytest.raises(nvmt.ConfigError, match=says):
            resolve(wrong)


def holds_up(name, d, tr):
    """Good GPS, then 30 s without it, then GPS again. The limits are round numbers a user could
    live with, not the best seen."""
    good, gap = S.score(tr, d["truth"], 20, 120), S.score(tr, d["truth"], 120, 150)
    assert good["p50"] < 0.5 and good["p99"] < 1.5 and good["height_p50"] < 1.0, good
    assert good["inside"] > 0.9 and gap["inside"] > 0.8, (good, gap)
    late = S.score(tr, d["truth"], 155)
    assert late["p99"] < 1.5 and late["heading_p50"] < 5 and late["heading_inside"] > 0.85, late
    if name == "robot_gps_wheels":
        assert gap["max"] < 5.0                                     # wheels carry it
        blind = nvmt.run(nvmt.Config.setup(name, wheel=False), imu=d["imu"], gps=d["gps"])
        assert S.score(blind, d["truth"], 120, 150)["max"] > gap["max"]
    else:
        assert gap["max"] < 60.0


@pytest.mark.parametrize("seed", [0, 3, 11])
@pytest.mark.parametrize("name", list(SIMULATED))
def test_starting_points_hold_up_against_independent_truth(name, seed):
    d = SIMULATED[name](seed, mount=FLU, outages=((120, 150),))
    holds_up(name, d, nvmt.run(name, imu=d["imu"], gps=d["gps"], **{k: d[k] for k in ("wheel", "baro") if k in d}))


@pytest.mark.parametrize("seed", [0, 3, 11])
def test_the_simulation_can_fail_a_setup(seed):
    """The same boat, called a car. A car goes where it points; a boat is pushed sideways by wind and
    current and skids in turns, so the setup is wrong and the very same check must say so. (This used to
    run the boat without `course_heading`, which no longer fails: its heading is now learned from motion.)"""
    d = S.boat(seed, mount=FLU, outages=((120, 150),))
    tr = nvmt.run(nvmt.Config.setup("boat_gps", platform="car"), imu=d["imu"], gps=d["gps"])
    assert tr.flag_counts["rolling_used"] > 100                     # it fails for the reason given here
    with pytest.raises(AssertionError):
        holds_up("boat_gps", d, tr)
    # the harm itself: it is sure of a heading that is wrong
    assert S.score(tr, d["truth"], 20)["heading_inside"] < 0.7


# -- fixes without an IMU --------------------------------------------------------------------
def test_one_fix_at_a_time_is_the_books_bank():
    from nvmt.points import DWELL_S
    from sim.imm import IMMBank, transition_matrix
    rng = np.random.default_rng(0)
    n = 60
    t = np.arange(n, dtype=float)
    p = np.c_[np.where(t < 20, 0, 1.4 * (t - 20)), 0.3 * t] + rng.normal(0, 1, (n, 2))
    for kind in ("imm", "cv", "ca", "singer", "ct", "stationary"):
        tr = nvmt.FixTracker(nvmt.GPS(), "person", kind, tuning={"gate_chi2": None, "history_s": 1e6})
        fixes = []
        for i in range(n):
            la, lo, al = S.ned_to_geodetic(np.r_[p[i], 0.0], *S.HERE)
            tr.add_gps(t[i], la, lo, al, h_acc=1.0, v_acc=2.0)
            fixes.append(tr.past[-1])
        start = fixes[0][2]
        bank = tr.bank
        book = IMMBank(bank.models, transition_matrix(len(bank.models), DWELL_S, 1.0) if kind == "imm" else np.eye(1),
                       bank.n_union)
        Z, R = zip(*(tr._reading(f[1]) for f in fixes[1:]))
        r = book.run(t[1:], np.array(Z), tr.H, np.array(R), start[2], start[3], mu0=start[1])
        mine = np.array([f[2][2] for f in fixes[1:]])
        assert np.abs(mine - r.x).max() < 1e-8 and np.abs(np.array([f[2][1] for f in fixes[1:]]) - r.mode_prob).max() < 1e-10
        assert np.abs(np.array([f[2][3] for f in fixes[1:]]) - r.P).max() < 1e-7


def test_fix_tracker_lives_by_the_same_rules():
    def feed(tr, order):
        for i in order:
            la, lo, al = S.ned_to_geodetic(np.array([10.0 * i, 0, 0]), *S.HERE)
            assert tr.add_gps(float(i), la, lo, al, h_acc=2.0, speed=10.0, course=0.0) == "used"
        return tr.state
    make = lambda **k: nvmt.FixTracker(nvmt.GPS(), "car", "singer", **k)         # noqa: E731
    a, b = feed(make(), range(20)), feed(make(), [*range(17), 18, 17, 19])
    assert np.allclose(a.position_ned, b.position_ned, atol=1e-9)                # late is rewound
    tr = make()
    s = feed(tr, range(10))
    assert s.status == "tracking" and s.heading_deg is None and s.course_deg == pytest.approx(0, abs=1)
    assert tr.add_gps(9.5, 47.1, 8.0, 400.0, h_acc=2.0) == "used"                # 11 km off
    assert tr.flag_counts["gps_outlier_refused"] == 1 and abs(tr.state.position_ned[0] - 95) < 2
    assert tr.add_gps(9.0, 47, 8) == "gps_duplicate" and tr.add_gps(1.5, 47, 8) == "gps_too_old"
    tr.advance(20.0)
    s = tr.state
    assert s.status == "coasting" and s.position_ned[0] == pytest.approx(200, abs=5)
    assert s.position_std_m[0] > 5 and tr.predict([1, 2]).position_ned[1, 0] == pytest.approx(220, abs=6)
    with pytest.raises(nvmt.ConfigError, match="steering"):
        nvmt.FixTracker(nvmt.GPS(), "car", "bicycle")
    with pytest.raises(nvmt.ConfigError, match="uses no IMU"):
        nvmt.run({"gps": {}, "stages": {"fusion": "position_only"}}, imu=S.boat(0)["imu"], gps=S.boat(0)["gps"])


def test_a_starting_position_is_used_with_its_own_doubt():
    def go(**start):
        tr = nvmt.Config({"gps": {}, "start": start}).tracker()
        for i in range(400):
            tr.add_imu(i / 100, (0, 0, 0), (0, 0, -9.80665))
        return tr
    tr = go(lat=48.0, lon=2.0, std_m=50.0, alt=10.0, heading_deg=120.0, heading_std_deg=15.0)
    s = tr.state
    assert s.lat == pytest.approx(48.0, abs=1e-6) and s.position_std_m[0] >= 50 and s.status == "coasting"
    assert s.heading_deg == pytest.approx(120, abs=1) and 14 < s.heading_std_deg < 17
    assert "started_from_given_position" in tr.flag_counts
    assert tr.add_gps(3.95, 48.0005, 2.0, 12.0, h_acc=3.0) == "used"             # 55 m away: accepted
    assert tr.state.lat == pytest.approx(48.0005, abs=2e-5)
    sure = go(lat=48.0, lon=2.0, std_m=0.01)
    assert sure.state.position_std_m[0] >= 1.0                                    # never below 1 m
    with pytest.raises(nvmt.ConfigError, match="above zero"):
        go(lat=48.0, lon=2.0, std_m=0.0)


def test_sessions_are_compared_only_when_there_are_enough():
    rng = np.random.default_rng(0)
    a = [{"gyro_norm_p99_rad_s": float(x)} for x in rng.normal(1.0, 0.1, 60)]
    b = [{"gyro_norm_p99_rad_s": float(x)} for x in rng.normal(1.5, 0.1, 60)]
    assert nvmt.compare_sessions(a, b)[0]["verdict"] == "changed"
    assert nvmt.compare_sessions(a[:30], a[30:])[0]["verdict"] == "no change seen"
    few = nvmt.compare_sessions(a[:10], b)[0]
    assert few["verdict"] == "too few sessions" and few["old"] is None
