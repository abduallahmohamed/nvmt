"""A car moves neither sideways nor out of its floor. That keeps heading, tilt and offsets right, and carries
it through a GPS gap, also when the sensor is mounted askew: the angles are found while driving."""
import numpy as np
import pytest

from nvmt import engine as E
from test_nvmt_fix_1_heading_reveal import S, car, run


@pytest.mark.parametrize("mount, loose", [((0.0, 0.0), False), ((3.0, 4.0), False), ((-8.0, -10.0), False),
                                          ((3.0, 4.0), True)])
def test_it_helps_in_a_gap_however_the_sensor_sits(mount, loose):
    """Largest error in 30 s without GPS, as a share of the way driven meanwhile, with the constraint and
    without it on the same drives. A simulated car that goes exactly where it points would flatter the
    constraint, so the last case is a car about twice as loose as the filter assumes."""
    drives = [car(seed, seconds=100.0, gps_hz=5.0, h_std=1.5, mount=mount, loose=loose, outages=((65, 95),))
              for seed in range(8)]

    def share(d, tr):
        k = (d["truth"]["t"] >= 65) & (d["truth"]["t"] <= 95)
        way = np.hypot(*np.diff(d["truth"]["pos"][k, :2], axis=0).T).sum()
        return S.score(tr, d["truth"], 65, 95)["max"] / way
    runs = [run(d) for d in drives]
    on = np.array([share(d, tr) for d, tr in zip(drives, runs)])
    # round numbers, not the best seen: about 0.5 % (1.3 % for the loose car) against 5 % without
    assert np.median(on) < 0.025 and on.max() < 0.05, on
    for tr in runs:
        assert tr.flag_counts["rolling_used"] > 200
        assert np.degrees(tr.tracker.engine.state.mount[0][1]) == pytest.approx(mount[1], abs=1.5)
    off = np.array([share(d, run(d, platform={"no_sideslip": False})) for d in drives])
    assert np.median(off) > 0.04 and (on < off).all(), (on, off)               # it is the constraint that does it


def test_it_is_off_when_it_says_nothing_or_would_be_wrong():
    used = lambda tr: tr.flag_counts.get("rolling_used", 0)                    # noqa: E731
    d = car(1, seconds=30.0, stand=40.0, gps_hz=1.0)
    assert used(run(d)) == 0                                                   # never moved
    d = car(1, seconds=40.0, gps_hz=1.0, outages=((3, 60),))
    assert used(run(d)) == 0                                                   # heading never seen
    d = car(1, seconds=40.0, gps_hz=1.0)
    assert used(run(d)) > 50 and used(run(d, platform={"no_sideslip": False})) == 0
    assert used(run(d, "boat_gps")) == 0                                       # drifts sideways by nature
    tr = run(d)                                                                # past the grip of the tyres
    eng, s = tr.tracker.engine, tr.tracker.engine.state.copy()
    v = float(np.hypot(*s.x[1][:2]))
    before, hard = s.Pf.copy(), np.array([0, 0, 1.2 * E.GRIP_MS2 / v])
    eng._rolling(s, (hard + s.x[3], 0.2))
    assert np.array_equal(before, s.Pf)
    eng._rolling(s, (0 * hard + s.x[3], 0.2))
    assert not np.array_equal(before, s.Pf)                                    # and the check can fail
