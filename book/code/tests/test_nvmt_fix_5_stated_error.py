"""The stated position error must be true when the GPS error drifts slowly, and also when it does not. How
much of it is slow is measured from how well the fixes fit together."""
import numpy as np
import pytest

from test_nvmt_fix_1_heading_reveal import car, drift, nees, run, walker


@pytest.mark.parametrize("make, setup", [(walker, "walk_gps"), (car, "car_gps")])
@pytest.mark.parametrize("noise, wander, lo, hi", [
    (0.3, (2.0, 20.0), 1.0, 4.0),         # slow: each fix is off like the one before
    (3.0, None, 0.5, 3.0),                # fresh: each fix is off in its own way
    (2.0, (2.0, 20.0), 0.7, 4.0)])        # half and half
def test_it_is_true_for_slow_and_for_fresh_errors(make, setup, noise, wander, lo, hi):
    n = []
    for seed in range(12):
        d = make(seed, seconds=160.0, gps_hz=1.0, h_std=noise)
        if wander:
            d["gps"] = drift(d["gps"], seed, *wander)
        d["gps"]["h_acc"][:] = np.hypot(noise, wander[0] if wander else 0.0)   # the receiver is honest in sum
        n.append(nees(run(d, setup), d["truth"], 40, 160))
    assert lo < np.mean(n) < hi, n                                             # 2 is perfect


def test_the_track_itself_is_untouched():
    d = walker(0, seconds=60.0)
    a, b = run(d, "walk_gps"), run(d, "walk_gps", platform={"slow_gps_s": 0})
    ok = a.located
    assert np.array_equal(a.position_ned[ok], b.position_ned[ok])
    assert (a.position_std_m[ok][-500:] >= b.position_std_m[ok][-500:] - 1e-9)[:, :2].all()
