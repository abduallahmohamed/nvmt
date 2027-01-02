"""The published numbers: examples/results/benchmark.json must still be what the code gives. A
result more than 10 percent worse fails.

By default a part is run again. NVMT_FULL_BENCHMARK=1 runs every recording (about 15 minutes)."""
import json
import os
import sys

import numpy as np
import pytest

from nvmt_data import CODE, DATA

sys.path.insert(0, str(CODE / "examples"))
import benchmark as B                                                             # noqa: E402

import nvmt                                                                       # noqa: E402

RESULT = json.loads(B.OUT.read_text())
FULL = os.environ.get("NVMT_FULL_BENCHMARK") == "1"
pytestmark = pytest.mark.skipif(not DATA.is_dir(), reason="the book's data folder is not here")


def no_worse(new, old, where, floor=0.02):
    """Every error in `new` at most 10 % above `old` (and `floor`, for errors near zero)."""
    bad = []
    for k, v in new.items():
        if isinstance(v, dict):
            bad += no_worse(v, old[k], f"{where}, {k}", floor)
        elif k in ("p50", "p90", "p99", "max", "rmse") and v > 1.1 * old[k] + floor:
            bad.append(f"{where} {k}: {old[k]} -> {v}")
    return bad


def test_the_comparison_can_fail():
    old = RESULT["walks"]["S2/TEST_06"]
    worse = {s: {k: v * 1.2 + 0.1 for k, v in x.items()} for s, x in old.items()}
    assert no_worse(worse, old, "x") and not no_worse(old, old, "x")


@pytest.mark.parametrize("name", list(B.WALKS) if FULL else ["S1/TEST_02", "S2/TEST_06"])
def test_walks(name):
    assert not no_worse(B.walks([name])[name], RESULT["walks"][name], name)


DRIVES = list(RESULT["cars"])


@pytest.mark.parametrize("name", DRIVES if FULL else [DRIVES[1], DRIVES[7], DRIVES[-1]])
def test_drives(name):
    assert not no_worse(B.cars([name])[name], RESULT["cars"][name], name)


def test_held_out_drives():
    held = B.held_out_drives()
    if not held:
        pytest.skip("comma2k19 demo files 1 and 2 not downloaded")
    assert set(held) == set(RESULT["cars_held_out"])
    for name in held if FULL else list(held)[::20]:
        assert not no_worse(B.cars([name], held)[name], RESULT["cars_held_out"][name], name)


def turned(z, deg):
    """The same drive on a road that runs `deg` further to the right. The sensors do not feel it."""
    from sim.tracker import ecef_to_geodetic, geodetic_to_ecef, geodetic_to_ned, ned_to_geodetic
    a, home = np.radians(deg), (z["gnss_lat_deg"][0], z["gnss_lon_deg"][0], z["gnss_alt_m"][0])
    turn = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
    z = dict(z)
    z["pose_pos_ecef_m"] = np.asarray(geodetic_to_ecef(*ned_to_geodetic(
        geodetic_to_ned(*ecef_to_geodetic(z["pose_pos_ecef_m"]), *home) @ turn, *home)))
    z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"] = ned_to_geodetic(geodetic_to_ned(
        z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"], *home) @ turn, *home)
    z["gnss_bearing_deg"] = (z["gnss_bearing_deg"] + deg) % 360
    return z


def test_s04_was_good_by_luck():
    """P90 in the 30 s gap of this drive: 7 m with 0.4.1, 45 m with 0.5.0. That is not a loss of skill. Before
    it knew a heading 0.4.1 went on as if facing north, and this road runs close to north. With the whole world
    turned, so that only the road's direction changes, 0.4.1 gave up to 31 m, 29 in the middle. 0.5.0 makes no such
    guess: it gives the same at every angle. Why it is still above those 29 m is not explained."""
    name = "D20180727_060357_S04"
    z = B.drives()[name]
    p90 = [B.cars([name], {name: turned(z, a)})[name]["car_gps"]["gap_30s"]["p90"] for a in (0, 90, 180)]
    assert p90[0] == pytest.approx(RESULT["cars"][name]["car_gps"]["gap_30s"]["p90"], rel=0.1)
    assert max(p90) - min(p90) < 0.5 and 35 < p90[0] < 55


@pytest.mark.parametrize("trial", list(RESULT["orientation"]) if FULL else ["36_disturbed_attached_magnet_5cm"])
def test_attitude(trial):
    if trial not in B.cached_trials():
        pytest.skip("BROAD file not downloaded")
    new, old = B.orientation([trial])[trial], RESULT["orientation"][trial]
    for k in ("9 axes, fixed", "9 axes, online", "6 axes"):
        assert not no_worse(new[k], old[k], f"{trial}, {k}", floor=0.1)


def test_barometer():
    if not FULL:
        pytest.skip("NVMT_FULL_BENCHMARK=1")
    assert not no_worse(B.barometer(), RESULT["barometer"], "baro")


def test_the_file_is_whole_and_its_summary_follows_from_it():
    assert len(RESULT["walks"]) == 6 and len(RESULT["cars"]) == 24 and len(RESULT["cars_held_out"]) == 42 and len(RESULT["orientation"]) == 14
    assert not RESULT["left_out"] and RESULT["summary"] == B.summary(RESULT)
    assert RESULT["nvmt"] == nvmt.__version__
    assert "NO height truth" in RESULT["notes"]["barometer"]


def test_the_attitude_is_the_books_where_the_setup_matches():
    """Same recording, same filter, offset known: our RMS error against the book's printed run. No
    worse on average. Single recordings differ by up to 30 %, both ways: the start and the compass
    checks are not the book's."""
    mine, book = [], []
    for x in RESULT["orientation"].values():
        if x["book, 9 axes, Madgwick, RMSE"]:
            for k in ("heading", "tilt"):
                mine.append(x["9 axes, fixed"][k]["rmse"])
                book.append(x["book, 9 axes, Madgwick, RMSE"][k])
    assert len(mine) == 24
    assert sum(mine) < 1.05 * sum(book) and max(a / b for a, b in zip(mine, book)) < 1.3


def test_setups_quote_these_numbers():
    s = {x.name: x.tested_on for x in nvmt.setups()}
    r, sm = RESULT, RESULT["summary"]
    lo, hi = (f([x["walk_gps"]["p50"] for x in r["walks"].values()]) for f in (min, max))
    assert f"P50 {lo:.1f} to {hi:.1f} m" in s["walk_gps"]
    drives = [x["car_gps"]["gps"]["p50"] for k, x in r["cars"].items() if "cache" not in k]
    held = [x["car_gps"]["gps"]["p50"] for x in r["cars_held_out"].values()]
    assert f"P50 {min(drives):.1f} to {max(drives):.1f} m, held out {min(held):.1f} to {max(held):.1f} m" in s["car_gps"]
    gap, out = sm["cars, car_gps, gap_30s"], sm["cars held out, car_gps, gap_30s"]
    assert f"P90 was {gap['p90']:.0f} m in the middle drive, held out {out['p90']:.0f} m" in s["car_gps"]
    assert f"Worst {gap['worst_p90']:.0f} and {out['worst_p90']:.0f} m" in s["car_gps"]
    foot = sm["walks, walk_gps, gap_30_s"]
    assert f"P90 was {foot['p90']:.0f} m in the middle walk and {foot['worst_p90']:.0f} m in the worst" in s["walk_gps"]
    thin = [x["low_power"]["p50"] for x in r["walks"].values()]
    assert f"P50 {min(thin):.1f} to {max(thin):.1f} m" in s["low_power"]
    w, n = (r["cars"]["07 cache, 100 Hz, wheels"][k]["gap_30s"]["p90"] for k in ("car_gps_wheels", "car_gps"))
    assert f"{w:.0f} m instead of {n:.0f} m" in s["car_gps_wheels"]
    for name, label in (("orientation_9axis", "9 axes, online"), ("orientation_6axis", "6 axes")):
        for kind in ("undisturbed", "disturbed"):
            tilt = np.median([x[label]["tilt"]["p50"] for x in r["orientation"].values()      # not the rounded summary
                              if x["disturbed"] == (kind == "disturbed") and "tilt" in x[label]])
            assert f"{tilt:.1f}" in s[name], (name, kind)
