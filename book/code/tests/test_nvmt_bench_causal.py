"""The benchmark may not know the future: every estimator is scored with what it had by each instant,
and says how unsure it is at the last instant of a gap, not after GPS is back."""
import json
import sys

import numpy as np
import pytest

from nvmt_data import CODE, DATA

sys.path.insert(0, str(CODE / "examples"))
import benchmark as B                                                             # noqa: E402

import nvmt                                                                       # noqa: E402
from sim.tracker import geodetic_to_ecef, ned_to_geodetic                         # noqa: E402

HOME = (48.0, 2.0, 100.0)
GAP = B.CAR_GAP
needs_data = pytest.mark.skipif(not DATA.is_dir(), reason="the book's data folder is not here")


def drive(moved_after_gap=0.0):
    """One minute at 15 m/s, straight North until 25 s, then a steady left bend: inside the gap of the
    benchmark (20 to 50 s) a straight line is wrong. moved_after_gap: metres added to the fixes behind it."""
    t = np.arange(0.0, 60.0, 0.01)
    rate = np.where(t > 25, -0.05, 0.0)                                      # rad/s about Down
    course = np.cumsum(rate) * 0.01
    v = 15.0 * np.c_[np.cos(course), np.sin(course), 0 * t]
    p = np.cumsum(v, 0) * 0.01
    k = np.arange(0, len(t), 20)                                             # fixes at 5 Hz
    fix = p[k] + np.outer(t[k] > GAP[1], [moved_after_gap, 0, 0])
    lat, lon, alt = ned_to_geodetic(fix, *HOME)
    return {"imu_t_s": t, "imu_gyro_rads": np.c_[0 * t, 0 * t, rate],
            "imu_accel_ms2": np.c_[0 * t, 15.0 * rate, 0 * t - 9.81],
            "gnss_t_s": t[k], "gnss_lat_deg": lat, "gnss_lon_deg": lon, "gnss_alt_m": alt,
            "gnss_speed_ms": np.full(len(k), 15.0), "gnss_bearing_deg": np.degrees(course[k]) % 360,
            "pose_t_s": t[::5], "pose_pos_ecef_m": np.array([geodetic_to_ecef(*x) for x in np.c_[
                ned_to_geodetic(p[::5], *HOME)]])}


def fixes(z, keep=slice(None)):
    return {k: v[keep] for k, v in B.car_streams(z)[1].items()}


def outage(z):
    return (z["gnss_t_s"] < GAP[0]) | (z["gnss_t_s"] > GAP[1])


def test_gps_only_gets_worse_through_a_gap_and_says_so():
    z = drive()
    tr = nvmt.run(B.gps_only("car_gps"), gps=fixes(z, outage(z)), output_hz=10)
    inside = (tr.time > GAP[0]) & (tr.time < GAP[1])
    assert inside.sum() >= 299                                # a row every 0.1 s, not one a second
    t = np.arange(21.0, 50.0)
    k = np.searchsorted(z["pose_t_s"], t - 1e-6)
    est, std = B.known_at(tr, t)
    e = np.linalg.norm(est - B.drive_reference(z, tr.origin)[k], axis=1)
    assert (np.diff(e[6:]) > 0).all() and e[-1] > 200         # it went on straight; joined to the next fix: near 0
    assert (np.diff(std[:, 0]) > 0).all()


def test_steady_rows_hold_only_what_had_arrived():
    z = drive()
    g = fixes(z, outage(z))
    g["arrival"] = g["t"] + 0.7
    tr = nvmt.run(B.gps_only("car_gps"), gps=g, output_hz=10)
    assert np.allclose(np.diff(tr.time)[:-1], 0.1)
    assert np.nanmin(tr.gps_age_s) > 0.69                     # no fix before it came in
    until = 30.0
    cut = nvmt.run(B.gps_only("car_gps"), gps={k: v[g["arrival"] <= until] for k, v in g.items()}, output_hz=10)
    n = len(cut) - 1
    assert np.array_equal(cut.position_ned[:n], tr.position_ned[:n])


def test_known_at_reads_no_later_row():
    z = drive()
    tr = nvmt.run(B.gps_only("car_gps"), gps=fixes(z), output_hz=10)
    t = np.array([10.0, 30.04, 30.099])
    before = B.known_at(tr, t)
    tr.position_ned[tr.time > 30.1 - 1e-3] += 1000
    tr.position_std_m[tr.time > 30.1 - 1e-3] += 1000
    assert np.array_equal(before, B.known_at(tr, t))
    assert np.isnan(B.known_at(tr, np.array([-1.0]))[0]).all()


def test_what_comes_after_the_gap_changes_no_score_in_it(monkeypatch):
    """Of any estimator: errors, error at the end, and stated error at the end."""
    got = []
    for moved in (0.0, 30.0):
        monkeypatch.setattr(B, "drives", lambda moved=moved: {"made up": drive(moved)})
        got.append(B.cars(["made up"])["made up"])
    a, b = ({k: v["gap_30s"] for k, v in x.items()} for x in got)
    assert a == b and set(a) == {"car_gps", B.GPS_ONLY}
    gps_only = a[B.GPS_ONLY]
    assert gps_only["stated_at_end"] > 100                    # 7 when it was read after the first fix behind the gap
    assert gps_only["error_at_end"] > 200 and gps_only["p90"] > 100
    assert got[0][B.GPS_ONLY]["gps"] != got[1][B.GPS_ONLY]["gps"]            # the change is seen where it may be


@needs_data
@pytest.mark.parametrize("label", ["walk_gps", "low_power", "learned", "hold", "baro", "GPS only", "GPS only, late"])
def test_no_estimator_of_the_walks_sees_the_future(label):
    imu, gps, _ = B.walk(B.WALKS["S1/TEST_01"])
    end, until = 110.0, 80.0
    aid = {"learned": ["learned"], "hold": B.hold_options()[:1]}.get(label)
    more = {}
    if label == "learned":
        pytest.importorskip("torch")
    if aid is not None:                                       # with a gap that is still open at `until`
        gps = {k: v[(gps["t"] < 60) | (gps["t"] > 90)] for k, v in gps.items()}
    if label in ("low_power", "GPS only, late"):
        gps = {k: v[gps["t"] % 10 < 3] for k, v in gps.items()}
        gps["arrival"] = gps["t"] + 0.7
    if label == "baro":
        z = np.load(DATA / "06_baro_real.npz", allow_pickle=True)
        more["baro"] = {"t": z["t_s"], "value": z["pressure_pa"] / 100.0}
    if label.startswith("GPS only"):
        cfg, hz = B.gps_only("walk_gps"), 20
    else:
        setup = {"low_power": "low_power", "baro": "walk_gps_baro"}.get(label, "walk_gps")
        cfg, hz = nvmt.Config.setup(setup, **B.XSENS, stages={"gap_aid": aid[0]} if aid else {}), None
        more["imu"] = imu
    tracks = []
    for stop in (end, until):
        part = {n: {k: v[d.get("arrival", d["t"]) <= stop] for k, v in d.items()} for n, d in {"gps": gps, **more}.items()}
        tracks.append(nvmt.run(cfg, output_hz=hz, **part))
    t = np.arange(5.0, min(x.time[-1] for x in tracks) - 0.5, 0.37)
    got = [B.known_at(x, t) for x in tracks]
    assert t[-1] > 70
    assert np.array_equal(got[0], got[1], equal_nan=True) and np.isfinite(got[0][0][-1]).all()


@needs_data
def test_one_reference_is_a_turn_and_a_shift_of_the_foot_route():
    _, gps, foot = B.walk(B.WALKS["S2/TEST_06"])
    ref = B.reference(foot, gps, (gps["lat"][0], gps["lon"][0], gps["alt"][0]))
    far = lambda p: np.linalg.norm(p - p[0], axis=1)                         # noqa: E731
    assert np.allclose(far(ref), far(foot[:, 1:]))
    near = np.array([np.interp(gps["t"], foot[:, 0], ref[:, i]) for i in (0, 1)]).T
    fix = B.geodetic_to_ned(gps["lat"], gps["lon"], gps["alt"], gps["lat"][0], gps["lon"][0], gps["alt"][0])[:, :2]
    assert np.median(np.linalg.norm(near - fix, axis=1)) < 2


def test_worse_than_gps_only_counts_and_can_be_zero():
    def row(mine, base):
        f = lambda e: {"p50": e, "p90": 2 * e, "p99": 3 * e, "error_at_end": 3 * e}      # noqa: E731
        return {"car_gps": {"gps": f(mine), "gap_30s": f(mine)}, B.GPS_ONLY: {"gps": f(base), "gap_30s": f(base)}}
    r = {"cars": {"a": row(1, 2), "b": row(2.01, 2), "c": row(5, 2)}}
    assert B.worse_than_gps_only(r)["cars, car_gps, gap_30s"] == {"of": 3, "p50": 2, "p90": 2, "end": 2, "clearly": 1}
    r = {"cars": {"a": row(1, 2)}}
    del r["cars"]["a"]["car_gps"]["gps"]["error_at_end"]                     # no gap: no end to compare
    assert B.worse_than_gps_only(r)["cars, car_gps, gps"] == {"of": 1, "p50": 0, "p90": 0, "clearly": 0}


def test_the_published_file_says_what_it_was_made_with():
    r = json.loads(B.OUT.read_text())
    assert r["schema"] == 3 and len(r["code"]["engine_sha256"]) == 64 and len(r["code"]["git_commit"]) == 40
    assert set(r["walk_gaps"]) == {"30_s", "60_s"} and r["worse_than_gps_only"] == B.worse_than_gps_only(r)
    for x in r["cars"].values():
        assert x[B.GPS_ONLY]["gap_30s"]["stated_at_end"] > 50


def scored(e, std):
    return B.score(np.stack([e, 0 * e], 1), np.stack([std, std], 1) / np.sqrt(2))


def test_stated_and_real_are_the_same_statistic():
    """Until 0.5.0 a median stated error stood beside an RMS real one. In a gap, where both grow alike,
    that alone made a true statement look half as large as it should be."""
    grows = np.linspace(0.0, 300.0, 3001) ** 2 / 300
    s = scored(grows, grows + 1e-9)
    assert s["stated_rms"] == pytest.approx(s["real_rms"], rel=1e-3)
    assert np.median(grows) < 0.6 * s["real_rms"]             # what the old pairing showed
    rng = np.random.default_rng(0)
    d, std = rng.normal(size=(20000, 2)) * [3.0, 1.0], np.tile([3.0, 1.0], (20000, 1))
    assert B.score(d, std)["nees"] == pytest.approx(2.0, abs=0.05)
    assert B.score(d, std / 2)["nees"] == pytest.approx(8.0, abs=0.2)        # too sure shows


def test_every_group_of_the_published_file_says_if_it_was_seen():
    r = json.loads(B.OUT.read_text())
    assert set(r["data_seen"]) >= {k for k in ("walks", "walk_gaps", "cars", "cars_held_out", "orientation", "barometer") if k in r}
    assert r["data_seen"]["cars_held_out"].startswith("held out: opened once") and len(r["cars_held_out"]) == 42
    assert not set(r["cars_held_out"]) & set(r["cars"])
    assert {k for k in r["data_seen"] if "seen during development" == r["data_seen"][k]} >= {"walks", "cars"}
    for name, x in r["summary"].items():
        if name.startswith(("walks", "cars")):
            assert {"real_rms", "stated_rms", "nees"} <= set(x) and "stated_at_end" not in x, name
