"""The fix that first shows a car's heading must not spoil the sensor offsets.

Before: until then the push was turned by a made-up heading, and velocity was tied to attitude and
offsets through it. The fix that showed the heading turned the attitude, but its large surprise still
went along the old ties: an accelerometer offset of 4 m/s^2, good fixes refused, the track kilometres away.

The simulated car and walker here are used by all `test_nvmt_fix_*` files. Their truth is a formula
or an integral of chosen controls (`nvmt_sim`); nothing of the filter is in it."""
import numpy as np

import nvmt
import nvmt_sim as S

FRD = {"imu": {"preset": "phone", "axes": "FRD"}}


def steps(rng, t, lo, hi, pick, soft):
    """Commands that change every lo to hi seconds, softened over `soft` seconds."""
    x, a = np.zeros(len(t)), 0.0
    while a < t[-1] + 1:
        b = a + rng.uniform(lo, hi)
        x[(t >= a) & (t < b)] = pick()
        a = b
    k = np.hanning(int(soft / (t[1] - t[0])) | 1)
    return np.convolve(np.pad(x, len(k), mode="edge"), k / k.sum(), "same")[len(k):-len(k)]


def drift(gps, seed, size, memory_s):
    """The same fixes with a slow error of `size` metres on each axis that fades over `memory_s`."""
    from sim.tracker import geodetic_to_ned, ned_to_geodetic
    rng, t, x = np.random.default_rng(1000 + seed), gps["t"], size * np.random.default_rng(seed).normal(size=2)
    p = geodetic_to_ned(gps["lat"], gps["lon"], gps["alt"], *S.HERE)
    for i in range(len(t)):
        f = np.exp(-(t[i] - t[i - 1]) / memory_s) if i else 1.0
        x = f * x + size * np.sqrt(1 - f * f) * rng.normal(size=2)
        p[i, :2] += x
    lat, lon, alt = ned_to_geodetic(p, *S.HERE)
    return {**gps, "lat": lat, "lon": lon, "alt": alt}


def car(seed, seconds=100.0, hz=50.0, stand=4.0, ramp=6.0, mount=(0.0, 0.0), loose=False, **kw):
    """City and country driving, 5 to 25 m/s, after standing still. mount: heading and pitch of the sensor
    in the car, deg. loose: a soft, badly aligned car, about twice as bad as the filter assumes: its tyres slip
    (twice `engine.SLIP`), the sensor sits 2.5 m ahead of the rear axle, the axle is 0.5 deg out of true, and
    the nose dives 3.5 deg per g of braking."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * hz)) / hz
    speed = steps(rng, t, 8, 20, lambda: rng.uniform(5, 25), 6.0) * np.clip((t - stand) / ramp, 0, 1)
    turn = steps(rng, t, 4, 10, lambda: rng.choice([0, 0, 1, -1]) * rng.uniform(0.02, 0.2), 2.0) * (t > stand)
    turn = np.clip(turn, -3.0 / np.maximum(speed, 1), 3.0 / np.maximum(speed, 1))        # within the tyres' grip
    pos, yaw, pitch = S.drive(rng, t, speed, turn)
    if loose:
        side, push = turn * speed, np.gradient(speed, t)
        yaw = yaw + 0.015 * side - np.arctan(turn * 2.5 / np.maximum(speed, 1.0)) + np.radians(0.5)
        pitch = pitch + np.radians(3.5) / S.G * push
    M = S.rot(*np.radians([[mount[0]], [mount[1]]]))[0].T
    return S.sensors(t, pos, S.rot(yaw, pitch), rng, mount=M, **{"s_std": 0.3, **kw})


def walker(seed, seconds=160.0, hz=50.0, **kw):
    """A person with a device in the hand, pointing anywhere: steps, sway, turns."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * hz)) / hz
    on = np.clip((t - 4) / 3, 0, 1)
    speed = steps(rng, t, 8, 25, lambda: rng.uniform(1.0, 1.6), 1.5) * on
    turn = steps(rng, t, 3, 8, lambda: rng.choice([0, 0, 0, 1, -1]) * rng.uniform(0.1, 0.5), 1.0) * on
    pos, yaw, _ = S.drive(rng, t, speed + 0.08 * on * np.sin(12 * t), turn)
    pos[:, 2] = 0.015 * on * np.cos(12 * t)
    sway = np.radians(3) * on
    R = S.rot(yaw + rng.uniform(-3, 3) + sway * np.sin(6 * t), np.radians(30) + sway * np.sin(12 * t),
              sway * np.cos(12 * t))
    return S.sensors(t, pos, R, rng, **{"gps_hz": 1.0, "s_std": 0.3, **kw})


def run(d, name="car_gps", **change):
    return nvmt.run(nvmt.Config.setup(name, **{**FRD, **change}), imu=d["imu"], gps=d["gps"])


def nees(track, truth, a, b):
    """Error squared over stated variance, two axes, rows from a to b: 2 if what is stated is true."""
    from sim.tracker import geodetic_to_ned
    k = np.flatnonzero(track.located & (track.time >= a) & (track.time <= b))[::5]
    p = geodetic_to_ned(track.lat[k], track.lon[k], track.alt[k], *S.HERE)
    i = np.clip(np.searchsorted(truth["t"], track.time[k] - 1e-6), 0, len(truth["t"]) - 1)
    return float(np.mean(np.sum(((p - truth["pos"][i])[:, :2] / track.position_std_m[k, :2]) ** 2, 1)))


def test_sparse_fixes_never_lose_a_car():
    lost, refused = [], 0
    for seed in range(30):
        # it pulls away briskly between two fixes, so the next one is the first to show where it points
        d = car(seed, seconds=70.0, stand=6.0, ramp=3.0, gps_hz=0.2, h_std=3.0, v_std=4.5)
        tr = run(d)
        e = S.score(tr, d["truth"], 15, raw=True)
        if np.sqrt(np.mean(e ** 2)) > 20.0:
            lost.append(seed)
        refused += tr.flag_counts.get("gps_outlier_refused", 0)
        assert np.abs(tr.tracker.engine.state.x[4]).max() < 1.0, seed       # offset drawn with 0.2 m/s^2
    assert lost == [] and refused == 0
