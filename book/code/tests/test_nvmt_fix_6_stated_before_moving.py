"""A car stands, GPS goes, then it drives off: is the stated error true all the way through the gap?

It is, and was when this test was written: a guard, not the record of a bug. A held-out report seemed to show
66 m stated against 144 m real, but that was the MEDIAN stated error beside the RMS of the real one. In a gap
where the error grows from 1 to 336 m those differ by a factor of two whatever the filter does. Like for like
it was 143 against 144. So here both are taken the same way, at the same instants.

What makes it true is the ring of `BookFilter.propagate`: the IMU says how far the car went, not which way.
The last test takes the ring away, to show that these numbers can fail."""
import numpy as np
import pytest

from nvmt import engine
from test_nvmt_fix_1_heading_reveal import S, drift, run, steps
from test_nvmt_fix_6_calm_hilly_road import calm, thinned

GAP = (20.0, 50.0)


def pulls_away(seed, seconds=60.0, hz=50.0, slope=0.028, slope_m=240.0):
    """Stands still, pulls away at 0.8 to 2.5 m/s^2 somewhere between 21 and 35 s, then drives like `calm`:
    8 to 30 m/s, bends, slopes, a sensor mounted askew, GPS speed 0.1 s late, no accuracy reported."""
    rng, own = np.random.default_rng(seed), np.random.default_rng(7000 + seed)
    t = np.arange(int(seconds * hz)) / hz
    base, push, go = rng.uniform(8, 30), rng.uniform(0.8, 2.5), rng.uniform(21, 35)
    cruise = np.maximum(base + steps(rng, t, 10, 25, lambda: rng.normal(0, 2.0), 8.0), 4.0)
    x = np.clip((t - go) / (base / push), 0, 1)
    speed = cruise * x * x * (3 - 2 * x)
    turn = steps(rng, t, 5, 15, lambda: rng.choice([0, 0, 1, -1]) * rng.uniform(0.1, 0.9) / base, 3.0) * (speed > 0.5)
    pos, yaw, pitch = S.drive(rng, t, speed, turn)
    way = np.cumsum(speed) / hz
    at = np.arange(0, way[-1] + 5, 5.0)
    k = np.exp(-(np.arange(-5 * slope_m, 5 * slope_m, 5.0) / slope_m) ** 2)
    grade = np.interp(way, at, slope * np.convolve(own.normal(size=len(at) + len(k)), k, "valid")[:len(at)]
                      / np.sqrt(np.sum(k ** 2)))
    pos[:, 2] -= np.cumsum(speed * grade) / hz
    pitch = pitch + np.arctan(grade) + np.radians(0.33) * np.gradient(speed, t)
    yaw = yaw - np.arctan(turn * 1.7 / np.maximum(speed, 1.0))
    mount = S.rot(np.radians([1.0]), np.radians([-3.0]))[0].T
    d = S.sensors(t, pos, S.rot(yaw, pitch), rng, mount=mount, h_std=0.15, v_std=0.3, s_std=0.05)
    g = drift(d["gps"], seed, 1.0, 30.0)
    v = np.stack([np.interp(g["t"] - 0.1, t, d["truth"]["vel"][:, i]) for i in (0, 1)], 1)
    v += own.normal(0, 0.05, v.shape)
    d["gps"] = {k: g[k] for k in ("t", "lat", "lon", "alt")} | {
        "speed": np.hypot(*v.T), "course": np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360}
    return thinned(d, lambda t: (t < GAP[0]) | (t > GAP[1]))


def in_gap(seed):
    """(mean squared error over stated variance: 2 is right; real over stated, both RMS over the gap)."""
    from sim.tracker import geodetic_to_ned
    d = pulls_away(seed)
    tr, x = run(d), d["truth"]
    k = np.flatnonzero(tr.located & (tr.time > GAP[0]) & (tr.time < GAP[1]))
    assert tr.heading_std_deg[k].min() > 100, seed                              # it never saw a heading
    p = geodetic_to_ned(tr.lat[k], tr.lon[k], tr.alt[k], *S.HERE)
    e = (p - x["pos"][np.clip(np.searchsorted(x["t"], tr.time[k] - 1e-6), 0, len(x["t"]) - 1)])[:, :2]
    s = tr.position_std_m[k, :2]
    return np.mean(np.sum((e / s) ** 2, 1)), np.sqrt(np.sum(e ** 2) / np.sum(s ** 2))


def without_ring(monkeypatch):
    init = engine.EngineOptions.__init__
    monkeypatch.setattr(engine.EngineOptions, "__init__",
                        lambda self, *a, **k: init(self, *a, **{**k, "hold_ring": False}))


def test_stated_is_real_when_it_drives_off_in_the_gap():
    n, ratio = np.array([in_gap(seed) for seed in range(30)]).T
    assert 0.5 < n.mean() < 2.5 and n.max() < 3.0, n                            # measured 0.85, at most 1.35
    assert 0.6 < np.median(ratio) and ratio.max() < 1.15, ratio                 # measured 0.88, at most 0.97


def test_without_the_ring_it_would_be_far_too_sure(monkeypatch):
    without_ring(monkeypatch)
    n, ratio = np.array([in_gap(seed) for seed in range(30)]).T
    assert n.mean() > 3.0 and np.median(ratio) > 1.5, (n, ratio)                # measured 4.7 and 1.95


@pytest.mark.parametrize("seed", range(5))
def test_a_gap_with_a_known_heading_does_not_use_the_ring(seed, monkeypatch):
    d = thinned(calm(seed), lambda t: (t < GAP[0]) | (t > GAP[1]))
    a = run(d)
    without_ring(monkeypatch)
    b = run(d)
    k = (a.time > GAP[0]) & (a.time < GAP[1])
    for f in ("lat", "lon", "position_std_m"):
        assert np.array_equal(getattr(a, f)[k], getattr(b, f)[k]), f
