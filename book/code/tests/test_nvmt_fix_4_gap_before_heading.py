"""GPS is lost while a car still stands: nobody has seen which way it points. It must not be sent off in a
made-up direction. It stays where it was, and says how far it may have gone: that the IMU does know."""
import numpy as np

from test_nvmt_fix_1_heading_reveal import S, car, nees, run


def test_it_stays_and_says_how_far_it_may_be():
    ratio, n = [], []
    for seed in range(20):
        d = car(seed, seconds=45.0, stand=10.0, gps_hz=5.0, outages=((9.9, 40),))
        tr, x = run(d), d["truth"]
        gone = np.hypot(*(x["pos"][np.searchsorted(x["t"], 39.9)] - x["pos"][0])[:2])
        err = S.score(tr, x, 39.5, 40)["max"]
        ratio.append(err / gone)
        n.append(nees(tr, x, 15, 40))
        assert S.score(tr, x, 41.5)["max"] < 15.0, seed                        # found again with GPS
        assert tr.heading_std_deg[np.searchsorted(tr.time, 39)] > 100
    assert max(ratio) < 1.3                     # no further off than the way it drove (it was up to twice that)
    assert 1.0 < np.mean(n) < 3.5 and max(n) < 8.0                             # 2 is perfect


def test_a_car_that_stays_does_not_drift_away():
    d = car(2, seconds=45.0, stand=60.0, gps_hz=5.0, outages=((9.9, 40),))
    tr = run(d)
    e = S.score(tr, d["truth"], 10, 40)
    # the GPS speed it holds is off by some 0.3 m/s (that is the receiver's noise), so 30 s are about 10 m
    assert e["max"] < 15.0 and e["inside"] == 1.0
