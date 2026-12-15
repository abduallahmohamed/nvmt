"""`nvmt.check` must find planted mistakes and stay quiet on good data."""
import numpy as np
import pytest

import nvmt
from nvmt_data import CAR, CARS, PERSON, WALKS, car, walk

Z = np.array([1.0, 1.0, -1.0])
OTHER_WALKS = ("07_route_S1_T02_real", "07_route_S2_T05_real")


def data(name):
    return (CAR, *car(name)[1:]) if name in CARS else (PERSON, *walk(name)[1:])


@pytest.mark.parametrize("name", WALKS + OTHER_WALKS + CARS)
def test_clean_recordings_pass(name):
    r = nvmt.check(*data(name))
    assert r.ok and r.names("warning") == [], str(r)


@pytest.mark.parametrize("name", WALKS + OTHER_WALKS)
@pytest.mark.parametrize("plant,finds", [
    (lambda i, g: ({**i, "gyro": np.degrees(i["gyro"])}, g), "gyro unit"),
    (lambda i, g: ({**i, "accel": i["accel"] / 9.80665}, g), "accel unit"),
    (lambda i, g: ({**i, "accel": i["accel"] * Z, "gyro": i["gyro"] * Z}, g), "gyro axes"),
    (lambda i, g: ({**i, "accel": i["accel"] * Z}, g), "gyro axes"),
    (lambda i, g: ({**i, "gyro": i["gyro"] * Z}, g), "gyro axes"),
    (lambda i, g: (i, {**g, "lat": g["lon"], "lon": g["lat"]}), "gps lat lon"),
    (lambda i, g: (i, {**g, "t": g["t"] + 5.0}), "gps clock"),
    (lambda i, g: (i, {**g, "t": g["t"] - 5.0}), "gps clock"),
    (lambda i, g: (i, {**g, "t": g["t"] + 1.7e9}), "gps clock"),
    (lambda i, g: ({**i, "t": i["t"] * 1e3}, g), "imu time unit"),
], ids=["deg/s as rad/s", "g as m/s2", "z flipped", "accel z flipped", "gyro z flipped",
        "lat lon swapped", "gps 5 s late", "gps 5 s early", "other epoch", "ms as s"])
def test_planted_mistakes_are_found_on_walks(name, plant, finds):
    c, imu, gps = data(name)
    r = nvmt.check(c, *plant(imu, gps))
    assert finds in r.names("error"), str(r)


@pytest.mark.parametrize("name", CARS)
def test_planted_mistakes_are_found_on_cars(name):
    c, imu, gps = data(name)
    for plant, finds in (({**imu, "gyro": np.degrees(imu["gyro"])}, "gyro unit"),
                         ({**imu, "accel": imu["accel"] / 9.80665}, "accel unit")):
        assert finds in nvmt.check(c, plant, gps).names("error")
    for late in (-2.0, 2.0):
        assert "gps clock" in nvmt.check(c, imu, {**gps, "t": gps["t"] + late}).names("error")
    assert "gps lat lon" in nvmt.check(c, imu, {**gps, "lat": gps["lon"], "lon": gps["lat"]}).names("error")
    # a car that hardly tips cannot show a flipped gyro axis: at least say it is upside down
    r = nvmt.check(c, {**imu, "accel": imu["accel"] * Z}, gps)
    assert "gravity direction" in r.names("warning")


def test_bad_streams_are_described():
    c, imu, gps = data(WALKS[1])
    t = imu["t"].copy()
    t[500:] -= 2.0
    r = nvmt.check(c, {**imu, "t": t}, gps)
    assert "imu time order" in r.names("error") and not r.ok
    keep = (imu["t"] < 100) | (imu["t"] > 103)
    gyro = imu["gyro"].copy()
    gyro[200:210, 0] = np.radians(2000.0)
    gyro[300] = np.nan
    r = nvmt.check(c, {k: v[keep] for k, v in {**imu, "gyro": gyro}.items()}, gps)
    assert {"imu gaps", "imu values", "gyro clipping"} <= set(r.names("warning"))
    r = nvmt.check(c, {**imu, "accel": imu["accel"] * 0.02}, gps)
    assert "gravity seems to have been removed" in str(r)
    r = nvmt.check(c, {**imu, "gyro": np.degrees(imu["gyro"])}, gps)
    assert "gyro_unit: deg/s" in str(r)


# -- a vehicle that stays level: gravity alone cannot show these mistakes ------------------
def _robot(seed=0, **kw):
    from scipy.spatial.transform import Rotation

    import nvmt_sim
    sensor_in_body = Rotation.from_euler("zyx", [35, 20, -10], degrees=True).as_matrix()
    d = nvmt_sim.robot(seed, mount=sensor_in_body, h_std=0.3, **kw)
    return d, sensor_in_body.T                             # FRD = M times (x, y, z)


def _check_robot(d, M, imu=None, gps=None, **unit):
    cfg = {"setup": "robot_gps_wheels", "imu": {"axes": M.tolist(), **unit}}
    return nvmt.check(cfg, imu or d["imu"], gps or d["gps"])


@pytest.mark.parametrize("seed,hz", [(0, 1.0), (0, 5.0), (2, 5.0)])
def test_mount_and_unit_mistakes_on_a_level_robot_are_found(seed, hz):
    d, M = _robot(seed, gps_hz=hz)
    r = _check_robot(d, M)
    assert r.ok and {"mount", "gyro turn rate", "gps clock", "gps lat lon"} <= set(r.names("ok")), str(r)
    assert "gyro unit and axes" in r.names("not checked")  # gravity cannot tell, and it says so
    quarter = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
    assert "mount" in _check_robot(d, quarter @ M).names("error")
    assert "transposed" in str(_check_robot(d, M.T)) and not _check_robot(d, M.T).ok
    assert "gyro unit" in _check_robot(d, M, gyro_unit="deg/s").names("error")
    in_deg = {**d["imu"], "gyro": np.degrees(d["imu"]["gyro"])}
    assert "gyro unit" in _check_robot(d, M, imu=in_deg).names("error")
    late = _check_robot(d, M, gps={**d["gps"], "t": d["gps"]["t"] + 1.0})
    assert "gps.delay_s" in str(late) and "gps clock" in late.names("error")
    wrong = _check_robot(d, M, accel_unit="g")             # one mistake, one error
    assert wrong.names("error") == ["accel unit"]


def test_nothing_is_called_ok_that_could_not_have_failed():
    """The same robot standing still, or without speed and course, or held by a person."""
    d, M = _robot(0)
    still = d["imu"]["t"] < 4.0
    r = _check_robot(d, M, imu={k: v[still] for k, v in d["imu"].items()},
                     gps={k: v[d["gps"]["t"] < 4.0] for k, v in d["gps"].items()})
    assert not {"gyro unit and axes", "gyro turn rate", "mount", "gps clock", "gps lat lon"} & set(r.names("ok"))
    bare = _check_robot(d, M, gps={k: d["gps"][k] for k in ("t", "lat", "lon")})
    assert {"mount", "gps clock", "gps lat lon"} <= set(bare.names("not checked"))
    hand = nvmt.check({"platform": "person", "gps": {}, "imu": {"axes": M.tolist()}}, d["imu"], d["gps"])
    assert "mount" in hand.names("not checked") and "platform: car" in str(hand)


def test_rough_gps_is_no_reason_for_a_false_alarm():
    for seed in range(3):
        d, M = _robot(seed, s_std=1.0, gps_hz=1.0)
        assert _check_robot(d, M).ok, str(_check_robot(d, M))


def test_compass_and_barometer_units():
    c, imu, gps = data(WALKS[1])
    n = len(imu["t"])
    mag = {"t": imu["t"], "xyz": np.tile([20.0, 5.0, -43.0], (n, 1))}
    cfg = {**c, "mag": {}, "baro": {}}
    baro = {"t": imu["t"], "value": np.full(n, 1013.0)}
    r = nvmt.check(cfg, imu, gps, mag=mag, baro=baro)
    assert {"mag size", "baro unit"} <= set(r.names("ok")) and "mag axes" in r.names("not checked")
    r = nvmt.check(cfg, imu, gps, mag={**mag, "xyz": mag["xyz"] / 100}, baro={**baro, "value": baro["value"] * 100})
    assert "mag.unit: gauss" in str(r) and "baro.unit: Pa" in str(r)
    r = nvmt.check(cfg, imu, gps, mag={**mag, "t": mag["t"] + 1e6})
    assert "mag clock" in r.names("error")
