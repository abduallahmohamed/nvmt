"""The published numbers: examples/results/benchmark.json must still be what the code gives. A
result more than 10 percent worse fails.

By default a part is run again. NVMT_FULL_BENCHMARK=1 runs every recording (about 8 minutes)."""
import json
import os
import sys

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
    assert len(RESULT["walks"]) == 6 and len(RESULT["cars"]) == 24 and len(RESULT["orientation"]) == 14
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
    assert f"P50 {min(drives):.1f} to {max(drives):.1f} m" in s["car_gps"]
    w, n = (r["cars"]["07 cache, 100 Hz, wheels"][k]["gap_30s"]["p90"] for k in ("car_gps_wheels", "car_gps"))
    assert f"{w:.0f} m instead of {n:.0f} m" in s["car_gps_wheels"]
    for name, label in (("orientation_9axis", "9 axes, online"), ("orientation_6axis", "6 axes")):
        for kind in ("undisturbed", "disturbed"):
            assert f"{sm[f'orientation, {label}, {kind}']['tilt_p50']:.1f}" in s[name], (name, kind)
