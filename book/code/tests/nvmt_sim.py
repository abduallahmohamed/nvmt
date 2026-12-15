"""Simulated platforms with their own truth, for the nvmt tests. Nothing here uses the filter or
its motion models: the path is a formula or an integral of chosen controls, the IMU readings are
derivatives of it, and the sensor errors come from the book's error model (`sim.imu_model`).

Axes of the world: North, East, Down; of the body: Forward, Right, Down. SI units, degrees for
latitude and longitude."""
import numpy as np
from scipy.signal import fftconvolve

from sim.tracker import ned_to_geodetic

G = 9.80665
HERE = (47.0, 8.0, 400.0)


def rot(yaw, pitch=0.0, roll=0.0):
    """(n, 3, 3) body to world, from angles in rad (arrays)."""
    yaw, pitch, roll = np.broadcast_arrays(yaw, pitch, roll)
    c, s = np.cos, np.sin
    R = np.empty((len(yaw), 3, 3))
    R[:, 0] = np.c_[c(pitch) * c(yaw), s(roll) * s(pitch) * c(yaw) - c(roll) * s(yaw),
                    c(roll) * s(pitch) * c(yaw) + s(roll) * s(yaw)]
    R[:, 1] = np.c_[c(pitch) * s(yaw), s(roll) * s(pitch) * s(yaw) + c(roll) * c(yaw),
                    c(roll) * s(pitch) * s(yaw) - s(roll) * c(yaw)]
    R[:, 2] = np.c_[-s(pitch), s(roll) * c(pitch), c(roll) * c(pitch)]
    return R


def smooth_noise(rng, t, seconds, size):
    """Random wander with about this memory (s) and rms `size`."""
    dt = t[1] - t[0]
    k = np.exp(-0.5 * (np.arange(-7 * seconds, 7 * seconds + dt, dt) / seconds) ** 2)
    x = fftconvolve(rng.normal(size=len(t) + len(k)), k, "valid")[:len(t)]
    return size * x / max(x.std(), 1e-12)


def sensors(t, pos, R, rng, imu=dict(), gps_hz=5.0, h_std=1.0, v_std=2.0, s_std=0.08, wander=None,
            mount=np.eye(3), arrival=0.0, outages=()):
    """Recordings from a true path: pos (n, 3) m, R (n, 3, 3), on an even fine grid t.

    imu: gyro_noise deg/s/rtHz, accel_noise ug/rtHz, gyro_bias deg/s, accel_bias mg (1 sigma).
    mount: sensor axes in body axes, v_sensor = mount @ v_body. wander: (rms m, memory s) of a
    slowly moving GPS error. Returns dict(imu, gps, truth)."""
    dt = t[1] - t[0]
    vel = np.gradient(pos, dt, axis=0)
    acc = np.gradient(vel, dt, axis=0)
    dR = np.einsum("nji,njk->nik", R[:-1], R[1:])
    w = np.stack([dR[:, 2, 1] - dR[:, 1, 2], dR[:, 0, 2] - dR[:, 2, 0], dR[:, 1, 0] - dR[:, 0, 1]], 1) / (2 * dt)
    w = np.vstack([w[:1], w])                              # the turn over the step before each sample
    f = np.einsum("nji,nj->ni", R, acc - [0, 0, G])
    p = dict(gyro_noise=0.01, accel_noise=200.0, gyro_bias=0.3, accel_bias=20.0, **{}) | dict(imu)
    root = 1 / np.sqrt(dt)
    w = w + np.radians(p["gyro_noise"]) * root * rng.normal(size=w.shape) + np.radians(
        p["gyro_bias"]) * rng.normal(size=3)
    f = f + p["accel_noise"] * 1e-6 * G * root * rng.normal(size=f.shape) + p["accel_bias"] * 1e-3 * G * rng.normal(
        size=3)
    i = np.arange(int(0.4 / dt), len(t), int(round(1 / gps_hz / dt)))
    keep = np.ones(len(i), bool)
    for a, b in outages:
        keep &= (t[i] < a) | (t[i] > b)
    i = i[keep]
    e = rng.normal(size=(len(i), 3)) * [h_std, h_std, v_std]
    if wander:
        e[:, :2] += np.stack([smooth_noise(rng, t, wander[1], wander[0])[i] for _ in range(2)], 1)
    lat, lon, alt = ned_to_geodetic(pos[i] + e, *HERE)
    v = vel[i] + rng.normal(size=(len(i), 3)) * s_std
    gps = dict(t=t[i], lat=lat, lon=lon, alt=alt, h_acc=np.full(len(i), h_std), v_acc=np.full(len(i), v_std),
               speed=np.hypot(v[:, 0], v[:, 1]), course=np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360,
               speed_acc=np.full(len(i), s_std))
    if arrival:
        gps["arrival"] = gps["t"] + arrival
    yaw = np.degrees(np.arctan2(R[:, 1, 0], R[:, 0, 0])) % 360
    return dict(imu=dict(t=t, gyro=w @ mount.T, accel=f @ mount.T), gps=gps,
                truth=dict(t=t, pos=pos, vel=vel, yaw=yaw, R=R))


def drive(rng, t, speed, turn):
    """A wheeled vehicle on gently rolling ground: it goes where it points. speed m/s and turn
    rate rad/s are arrays; returns (pos, yaw, pitch)."""
    dt = t[1] - t[0]
    yaw = rng.uniform(0, 2 * np.pi) + np.cumsum(turn) * dt
    way = np.cumsum(speed) * dt
    ground = lambda s: 0.3 * np.sin(s / 9.0) + 0.1 * np.sin(s / 2.3)             # noqa: E731
    slope = (ground(way + 0.01) - ground(way - 0.01)) / 0.02
    v = np.c_[speed * np.cos(yaw), speed * np.sin(yaw)]
    xy = np.vstack([np.zeros(2), np.cumsum((v[1:] + v[:-1]) / 2 * dt, 0)])
    return np.c_[xy, -ground(way)], yaw, np.arctan(slope)


def robot(seed=0, seconds=240.0, hz=100.0, mount=np.eye(3), **kw):
    """A delivery robot: up to 1.5 m/s, stops, turns on the spot and in curves, wheels that shake
    the body. With wheel speed that reads 2 % wrong and slips now and then."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * hz)) / hz
    want, turn = np.zeros(len(t)), np.zeros(len(t))
    x = 4.0
    while x < seconds:                                     # stretches of one command each
        n = rng.uniform(3, 9)
        m = (t >= x) & (t < x + n)
        what = rng.choice(["go", "curve", "spot", "stop"], p=[0.45, 0.35, 0.12, 0.08])
        want[m] = {"go": rng.uniform(0.8, 1.5), "curve": rng.uniform(0.5, 1.2)}.get(what, 0.0)
        turn[m] = {"curve": rng.uniform(0.15, 0.5), "spot": rng.uniform(0.4, 0.9)}.get(what, 0.0) * rng.choice(
            [-1, 1])
        x += n
    k = np.exp(-np.arange(0, 3, 1 / hz) / 0.4)             # motors answer within about half a second
    speed, turn = (np.convolve(u, k / k.sum())[:len(t)] for u in (want, turn))
    pos, yaw, pitch = drive(rng, t, speed, turn)
    shake = np.minimum(speed, 1.0)
    R = rot(yaw, pitch + 0.004 * shake * np.sin(2 * np.pi * 11 * t), 0.005 * shake * np.sin(2 * np.pi * 7 * t + 1))
    out = sensors(t, pos, R, rng, mount=mount, **kw)
    j = np.arange(0, len(t), int(hz / 20))
    slip = 1 + 0.15 * (smooth_noise(rng, t, 0.5, 1.0)[j] > 2.0)
    out["wheel"] = dict(t=t[j], wheel=speed[j] * 1.02 * slip + rng.normal(0, 0.02, len(j)))
    return out


def drone(seed=0, seconds=240.0, hz=100.0, **kw):
    """A small quadrotor: it tilts to accelerate, hovers, climbs, yaws on its own, drifts sideways and
    vibrates. The path is a sum of slow curves; the tilt follows from the acceleration."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * hz)) / hz
    on = np.clip((t - 5) / 8, 0, 1) ** 2 * (3 - 2 * np.clip((t - 5) / 8, 0, 1))      # lies still first
    pos = np.stack([on * smooth_noise(rng, t, 6.0, 25.0), on * smooth_noise(rng, t, 6.0, 25.0),
                    -on * (25 + smooth_noise(rng, t, 10.0, 8.0))], 1)
    pos -= pos[0]
    acc = np.gradient(np.gradient(pos, 1 / hz, axis=0), 1 / hz, axis=0) + 0.25 * np.c_[
        np.gradient(pos[:, :2], 1 / hz, axis=0), np.zeros(len(t))]                    # drag needs tilt too
    yaw = on * smooth_noise(rng, t, 8.0, 1.5)
    push = acc - [0, 0, G]                                 # thrust points along -Down of the body
    c, s = np.cos(yaw), np.sin(yaw)
    fx, fy = c * push[:, 0] + s * push[:, 1], -s * push[:, 0] + c * push[:, 1]
    pitch = np.arctan2(fx, push[:, 2]) + np.pi
    pitch = (pitch + np.pi) % (2 * np.pi) - np.pi
    roll = np.arcsin(np.clip(fy / np.linalg.norm(push, axis=1), -1, 1))
    buzz = on * 0.003
    R = rot(yaw, pitch + buzz * np.sin(2 * np.pi * 31 * t), roll + buzz * np.sin(2 * np.pi * 37 * t))
    out = sensors(t, pos, R, rng, **kw)
    j = np.arange(0, len(t), int(hz / 10))
    from sim.baro import height_to_pressure_pa
    h = HERE[2] - pos[j, 2] + smooth_noise(rng, t, 40.0, 0.5)[j]        # wind and weather wander
    out["baro"] = dict(t=t[j], value=height_to_pressure_pa(h + rng.normal(0, 0.3, len(j))) / 100.0)
    return out


def boat(seed=0, seconds=300.0, hz=50.0, **kw):
    """A motor boat in a swell: it rolls, pitches and heaves all the time, also at anchor, drifts
    sideways with wind and current, and skids outward in turns."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * hz)) / hz
    speed = np.clip(3.5 + smooth_noise(rng, t, 12.0, 2.0), 0, 8) * np.clip((t - 15) / 10, 0, 1)
    turn = smooth_noise(rng, t, 5.0, 0.12) * np.clip(speed / 3, 0, 1)
    yaw = rng.uniform(0, 2 * np.pi) + np.cumsum(turn) / hz
    side = -1.5 * turn * speed + smooth_noise(rng, t, 20.0, 0.15)
    drift = np.array([0.25, -0.2])
    v = np.c_[speed * np.cos(yaw) - side * np.sin(yaw), speed * np.sin(yaw) + side * np.cos(yaw)] + drift
    xy = np.vstack([np.zeros(2), np.cumsum((v[1:] + v[:-1]) / 2 / hz, 0)])
    wave = smooth_noise(rng, t, 0.7, 1.0)
    pos = np.c_[xy, 0.25 * smooth_noise(rng, t, 0.9, 1.0)]
    R = rot(yaw + 0.02 * wave, 0.04 * smooth_noise(rng, t, 0.8, 1.0), 0.07 * smooth_noise(rng, t, 0.9, 1.0)
            + 0.15 * turn * speed / 3)
    return sensors(t, pos, R, rng, **kw)


def score(track, truth, after=20.0, until=np.inf, raw=False):
    """P50, P90, P99, max horizontal error (m), P50 and P90 heading error (deg), and the share of rows
    inside two stated sigma. raw: the errors themselves, metres."""
    from sim.tracker import geodetic_to_ned
    ok = track.located & (track.time >= after) & (track.time <= until)
    p = geodetic_to_ned(track.lat[ok], track.lon[ok], track.alt[ok], *HERE)
    i = np.clip(np.searchsorted(truth["t"], track.time[ok] - 1e-6), 0, len(truth["t"]) - 1)
    d = p - truth["pos"][i]
    e = np.hypot(d[:, 0], d[:, 1])
    if raw:
        return e
    s = np.hypot(track.position_std_m[ok, 0], track.position_std_m[ok, 1])
    h = np.abs((track.heading_deg[ok] - truth["yaw"][i] + 180) % 360 - 180)
    return dict(p50=np.percentile(e, 50), p90=np.percentile(e, 90), p99=np.percentile(e, 99), max=e.max(),
                heading_p50=np.nanpercentile(h, 50), heading_p90=np.nanpercentile(h, 90),
                height_p50=np.percentile(np.abs(d[:, 2]), 50), inside=float(np.mean(e < 2 * s)),
                heading_inside=float(np.mean(h < 2 * np.maximum(track.heading_std_deg[ok], 0.1))))
