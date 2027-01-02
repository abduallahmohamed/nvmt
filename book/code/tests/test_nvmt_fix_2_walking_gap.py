"""On foot with GPS away, the IMU must not make the track worse than doing nothing. The heading of a device
in the hand is not known, so its push cannot be used; the speed is held and turned with the gyro."""
import numpy as np
import pytest

import nvmt
import nvmt_sim as S
from test_nvmt_fix_1_heading_reveal import FRD, run, walker


def test_a_walk_through_a_gap_is_no_worse_than_without_an_imu():
    with_imu, without = [], []
    for seed in range(12):
        d = walker(seed, h_std=3.0, outages=((100, 130),))
        with_imu.append(S.score(run(d, "walk_gps"), d["truth"], 100, 130)["p90"])
        cv = nvmt.FixTracker(nvmt.GPS())
        g, e = d["gps"], []
        for i in np.flatnonzero(g["t"] < 100):
            cv.add_gps(**{k: v[i] for k, v in g.items()})
        from sim.tracker import geodetic_to_ned
        for x in np.arange(100.5, 130, 1.0):
            cv.advance(x)
            s = cv.state
            p = geodetic_to_ned(s.lat, s.lon, s.alt, *S.HERE)
            e.append(np.hypot(*(p - d["truth"]["pos"][np.searchsorted(d["truth"]["t"], x)])[:2]))
        without.append(np.percentile(e, 90))
    assert np.median(with_imu) < np.median(without) and max(with_imu) < 60.0
    assert max(with_imu) <= max(without)


def test_heading_comes_from_motion_only_when_motion_shows_it():
    d = S.drone(3, seconds=90.0)
    tr = nvmt.run(nvmt.Config.setup("drone_gps_baro", baro=False, imu={"axes": "FRD"}), imu=d["imu"], gps=d["gps"])
    assert tr.flag_counts.get("heading_taken_from_motion") == 1
    assert S.score(tr, d["truth"], 60)["heading_p50"] < 5
    # the same with a push that has nothing to do with the GPS: another drone's IMU
    other = S.drone(4, seconds=90.0)
    tr = nvmt.run(nvmt.Config.setup("drone_gps_baro", baro=False, imu={"axes": "FRD"}), imu=other["imu"], gps=d["gps"])
    assert "heading_taken_from_motion" not in tr.flag_counts and tr.heading_std_deg[-1] > 100


def test_the_default_is_the_platforms():
    tr = nvmt.Config.setup("walk_gps", **FRD).tracker()
    assert tr.gap_aid == "hold_speed"
    assert nvmt.Config.setup("walk_gps", stages={"gap_aid": "none"}, **FRD).tracker().gap_aid == "none"


@pytest.mark.parametrize("start, learns", [("auto", True), ("compass", False), ("unknown", False)])
def test_start_heading_decides_whether_motion_may_show_it(start, learns):
    d = S.drone(3, seconds=90.0)
    tr = nvmt.run(nvmt.Config.setup("drone_gps_baro", baro=False, imu={"axes": "FRD"}, stages={"start_heading": start}),
                  imu=d["imu"], gps=d["gps"])
    assert ("heading_taken_from_motion" in tr.flag_counts) == learns
    assert (tr.heading_std_deg[-1] < 20) == learns and (tr.heading_std_deg[-1] > 100) == (not learns)
