"""Real drives are calm and the road is not level. The simulated car of `test_nvmt_fix_1` is restless and its
road flat: its own manoeuvres show the tilt, whatever else the filter is told. On a calm drive nothing
does, and two false certainties then reached the track through "a car goes where it points":

1. a fix with only speed and course said "no climb, 0.5 m/s", fresh five times a second. On a slope that turned
   the sensor's pitch by the slope, and gravity became speed in the next GPS gap;
2. a first fix up to 3 s old was carried to now without allowing for the speed it may have gained. The next
   fix put the difference into the gyro offset, and the constraint kept it there.

Path statistics as measured on 22 real drives (comma2k19): slopes 2.8 % rms that last about 340 m, speed
changes of 0.1 to 0.5 m/s^2 rms, bends of a few degrees; the nose dips 0.33 deg per m/s^2; the sensor sits 1.7 m
ahead of the rear axle; GPS speed comes 0.1 s late. Receivers there do not say how good a fix is."""
import numpy as np
import pytest

from test_nvmt_fix_1_heading_reveal import S, drift, nees, run, steps


def calm(seed, seconds=60.0, hz=50.0, gps_hz=5.0, slope=0.028, slope_m=240.0, wander=1.0):
    rng, own = np.random.default_rng(seed), np.random.default_rng(7000 + seed)
    t = np.arange(int(seconds * hz)) / hz
    base = rng.uniform(8, 32)
    speed = np.maximum(base + steps(rng, t, 10, 25, lambda: rng.normal(0, 2.0), 8.0), 4.0)
    turn = steps(rng, t, 5, 15, lambda: rng.choice([0, 0, 1, -1]) * rng.uniform(0.1, 0.9) / base, 3.0)
    pos, yaw, pitch = S.drive(rng, t, speed, turn)
    way = np.cumsum(speed) / hz
    at = np.arange(0, way[-1] + 5, 5.0)
    k = np.exp(-(np.arange(-5 * slope_m, 5 * slope_m, 5.0) / slope_m) ** 2)
    grade = np.interp(way, at, slope * np.convolve(own.normal(size=len(at) + len(k)), k, "valid")[:len(at)]
                      / np.sqrt(np.sum(k ** 2)))
    pos[:, 2] -= np.cumsum(speed * grade) / hz
    pitch = pitch + np.arctan(grade) + np.radians(0.33) * np.gradient(speed, t)
    yaw = yaw + 0.003 * turn * speed - np.arctan(1.7 * turn / speed)
    d = S.sensors(t, pos, S.rot(yaw, pitch), rng, mount=S.rot(*np.radians([[1.0], [-3.0]]))[0].T, gps_hz=gps_hz,
                  h_std=0.15, v_std=0.3, s_std=0.05)
    g = drift(d["gps"], seed, wander, 30.0)
    v = np.stack([np.interp(g["t"] - 0.1, t, d["truth"]["vel"][:, i]) for i in (0, 1)], 1)
    v += own.normal(0, 0.05, v.shape)
    d["gps"] = {k: g[k] for k in ("t", "lat", "lon", "alt")} | {
        "speed": np.hypot(*v.T), "course": np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360}
    return d


def thinned(d, keep):
    return {**d, "gps": {k: v[keep(d["gps"]["t"])] for k, v in d["gps"].items()}}


def p90(d, a, b, **platform):
    return S.score(run(d, platform=platform), d["truth"], a, b)["p90"]


def both(drives, a, b):
    """P90 of each drive with the constraint and without it."""
    return np.array([[p90(d, a, b), p90(d, a, b, no_sideslip=False)] for d in drives]).T


def test_a_gap_on_a_calm_hilly_road():
    """Before: median P90 9.9 m, and worse than without the constraint on 11 of 30 drives."""
    on, off = both([thinned(calm(s), lambda t: (t < 20) | (t > 50)) for s in range(30)], 20, 50)
    assert np.median(on) < 7.5 and np.median(on) < 0.6 * np.median(off)
    assert np.sum(on > 1.02 * off + 0.05) <= 6, (on, off)


def test_sparse_fixes_on_a_calm_road():
    """Before: a fix per 10 s, median P90 7.3 m, and worse than without the constraint on 22 of 30 drives."""
    on, off = both([thinned(calm(s), lambda t: np.r_[True, np.diff(np.floor((t - t[0] + 1e-3) / 10)) > 0])
                    for s in range(30)], 10, 60)
    assert np.median(on) < 4.0 and np.sum(on > 1.02 * off + 0.05) <= 6, (on, off)


def test_an_old_first_fix_does_not_spoil_the_gyro_offset(monkeypatch):
    """Sensors without any offset, a fix per 5 s, 9 s. Before: rms 0.62 deg/s of made-up offset."""
    exact = S.sensors
    monkeypatch.setattr(S, "sensors", lambda *a, **k: exact(*a, **k, imu=dict(gyro_bias=0.0, accel_bias=0.0)))
    e = []
    for seed in range(30):
        d = thinned(calm(seed, seconds=9.0), lambda t: np.r_[True, np.diff(np.floor((t - t[0] + 1e-3) / 5)) > 0])
        e.append(np.degrees(run(d).tracker.engine.state.x[3][2]))
    assert np.sqrt(np.mean(np.square(e))) < 0.2, e


def test_level_ground_is_said_once_per_slope():
    from nvmt.platforms import PLATFORMS
    from nvmt.tracker import level_ground_std
    car, person = PLATFORMS["car"], PLATFORMS["person"]
    assert level_ground_std(30.0, np.inf, car) == pytest.approx(np.hypot(0.5, 0.9))     # the first: 3 % of 30 m/s
    one = level_ground_std(30.0, 0.2, car)                                     # one slope, 10 s, fifty fixes
    assert one / np.sqrt(50) > 0.9                                             # together no surer than one
    assert level_ground_std(0.0, 0.2, car) == 0.5                              # at rest it does not climb
    assert level_ground_std(1.5, 0.2, person) == 0.5


@pytest.mark.parametrize("size", [1.0, 2.1, 4.0])
def test_stated_error_when_the_receiver_reports_it(size):
    n = []
    for seed in range(10):
        d = calm(seed, seconds=120.0, wander=size)
        d["gps"]["h_acc"] = np.full(len(d["gps"]["t"]), np.hypot(size, 0.15))
        n.append(nees(run(d), d["truth"], 20, 120))
    assert 0.7 < np.mean(n) < 3.5, n                                           # 2 is perfect


def test_stated_error_when_it_does_not():
    """Then it can only be what the setup assumes: true for the receiver of the data sheet."""
    n = [nees(run(d), d["truth"], 20, 120) for d in (calm(s, seconds=120.0, wander=2.1) for s in range(10))]
    assert 0.7 < np.mean(n) < 3.5, n


def test_a_worse_receiver_that_says_nothing_never_looks_better():
    """Stated against real error, no accuracy reported, slow errors of 1 to 12 m. Better than the data sheet:
    stated on the safe side. Worse: nothing can show it, but the stated error must not SHRINK. It did (2.9 m
    for an error of 1 m, 0.9 m for one of 12 m): what differed from fix to fix was taken for fresh noise and
    taken off a total that nobody had measured."""
    stated, real = [], []
    for size in (1.0, 4.0, 8.0, 12.0):
        a = []
        for seed in range(6):
            d = calm(seed, seconds=120.0, wander=size)
            tr = run(d)
            k = tr.located & (tr.time > 20)
            a.append((np.median(np.hypot(*tr.position_std_m[k, :2].T)),
                      np.sqrt(np.mean(S.score(tr, d["truth"], 20, 120, raw=True) ** 2))))
        x, y = np.median(a, 0)
        stated.append(x), real.append(y)
    assert stated[0] > real[0]                                                 # safe side
    assert np.all(np.diff(stated) > -0.1), stated
    assert min(stated) > 2.5 * np.sqrt(2) / 1.1774 * 0.9, stated               # no better than the data sheet
