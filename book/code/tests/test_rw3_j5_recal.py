"""RW3-J5 (protocol A2 §11.5, §13 A1/A3/A4): validation-measured calibration constants.

Four things are pinned here:

1. NO TEST-SPLIT RECORD REACHES A CALIBRATION FUNCTION. `prediction.calibration`
   resolves the scored split itself and raises `CalibrationLeak`; these tests hand it
   every scored id and demand the raise happens before any data is touched.
2. ONE ESTIMATOR / ONE SCORER. The validation emitters reuse the published
   estimators; on the TEST records they must reproduce the committed numbers
   (`07_window_autocorr` overconfidence factor, `09p_horizon` per-anchor arrays).
3. THE NEW CACHES are internally consistent with their sources and disjoint from the
   scored records.
4. THE A4 RE-EMITS (`09p_case_study`, `09p_doublecount`, full and fast) move ONLY the
   inflated arms, `gate`'s prior d2 and inflation metadata: every other key is
   bit-identical to the pre-J5 cache at `PRE_J5_REV`. The candidates live in a scratch
   data dir until Maestro promotes (RW3-R6); point `NVMT_RW3_CANDIDATE_DIR` at it. With
   no candidate dir and the committed cache still the pre-J5 bytes, the test skips.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
ROOT = CODE.parents[1]
sys.path.insert(0, str(CODE))
from sim.cache import DATA_DIR                              # noqa: E402
from prediction import calibration as CAL                   # noqa: E402

_DATA = Path(DATA_DIR)
# the commit whose book/figures/data holds every pre-J5 cache (07_case_study v3,
# 09p_case_study / 09p_doublecount with the test-record inflation)
PRE_J5_REV = "54ca34a64ac2551ea44a2f36f6bc70c0764b8192"
CANDIDATE_DIR = Path(os.environ.get("NVMT_RW3_CANDIDATE_DIR", str(_DATA)))


def _git_npz(name):
    try:
        blob = subprocess.check_output(
            ["git", "show", f"{PRE_J5_REV}:book/figures/data/{name}.npz"],
            cwd=str(ROOT), stderr=subprocess.DEVNULL)
    except Exception:                                        # noqa: BLE001
        pytest.skip(f"{name} at {PRE_J5_REV[:7]} not readable from git")
    return blob


def _same(a, b) -> bool:
    if a.shape != b.shape or a.dtype != b.dtype:
        return False
    if a.dtype.kind in "fc":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


# --------------------------------------------------------------------------
# 1. the split guard
# --------------------------------------------------------------------------

def test_scored_ids_cover_both_platforms_test_splits():
    from prediction import rungs as RG
    from sim import learned_motion as L
    ped = CAL.scored_record_ids("ped")
    assert set(L.TEST_TRACKS) <= ped and "S1_TEST_03" not in ped
    car = CAL.scored_record_ids("car")
    assert set(RG.corpus_spec("car")["test_labels"]) <= car
    assert set(RG.corpus_spec("carshift")["test_labels"]) <= car
    assert not set(RG.corpus_spec("car")["val_labels"]) & car


@pytest.mark.parametrize("corpus", ["ped", "car"])
def test_every_scored_id_is_refused_by_the_guard(corpus):
    for rid in sorted(CAL.scored_record_ids(corpus)):
        with pytest.raises(CAL.CalibrationLeak):
            CAL.assert_calibration_records(corpus, [rid])
        with pytest.raises(CAL.CalibrationLeak):        # mixed in with a val id
            CAL.assert_calibration_records(
                corpus, ["S1_TEST_03" if corpus == "ped" else "D20180729_163717_S04", rid])


def test_calibration_functions_raise_before_touching_data():
    """`model=None` proves the raise precedes any model or data access."""
    with pytest.raises(CAL.CalibrationLeak):
        CAL.overconfidence_val(None, None, ["S2_TEST_04"])
    with pytest.raises(CAL.CalibrationLeak):
        CAL.head_inflation_val("ped", ["S2_TEST_06"])
    with pytest.raises(CAL.CalibrationLeak):
        CAL.head_inflation_val("car", ["D20180730_130307_S15"])
    with pytest.raises(CAL.CalibrationLeak):            # carshift is scored too
        CAL.head_inflation_val("car", ["D20180731_205028_S13"])


def test_the_scored_emitters_apply_the_validation_source():
    for f in ("09p_case_study.py", "09p_doublecount.py"):
        src = (CODE / f).read_text()
        assert 'INFLATION_SOURCE = "val"' in src, f
        calls = re.findall(r"measured_inflation\([^)]*\)", src)
        assert calls and all("source=" in c for c in calls), (f, calls)


# --------------------------------------------------------------------------
# 2. one estimator, one scorer
# --------------------------------------------------------------------------

def test_the_nsq_estimator_reproduces_the_committed_test_factor():
    pytest.importorskip("torch")
    from sim import learned_motion as L
    p = _DATA / "07_window_autocorr.npz"
    ck = _DATA / "07_motion_model.pt"
    if not (p.exists() and ck.exists() and (_DATA / "07_uliss_tracks_real.npz").exists()):
        pytest.skip("Ch8 caches not built")
    model, norm, _ = L.load_checkpoint(ck)
    ws = CAL.ped_windows(L.TEST_TRACKS)          # the scorer, NOT a calibration call
    s = CAL.score_windows_for_nsq(model, norm, ws, "cpu")
    r = CAL.nsq_over_dof(s["pred"], s["true"], s["sigma"], s["speed"])
    z = np.load(p)
    # CPU vs the MPS the factor was produced on: float32 reduction order, ~3e-7 rel
    assert r["factor"] == pytest.approx(float(z["overconfidence_factor"]), rel=1e-5)
    assert r["still"] == pytest.approx(float(z["nsq_over_dof_still"]), rel=1e-5)
    assert r["moving"] == pytest.approx(float(z["nsq_over_dof_moving"]), rel=1e-5)


def test_the_val_head_scorer_reproduces_09p_horizon_on_the_test_records():
    pytest.importorskip("torch")
    from prediction import rungs as RG
    p = _DATA / "09p_horizon.npz"
    if not p.exists() or os.environ.get("NVMT_FAST") == "1":
        pytest.skip("09p_horizon not built (or fast env)")
    z = np.load(p, allow_pickle=True)
    for c in ("ped", "car"):
        b = CAL.score_head_records(c, RG.corpus_spec(c)["test_labels"])
        t = f"{c}_learned_head"
        assert np.array_equal(b["err_per_axis_m"], np.asarray(z[t + "__err_per_axis_m"], float))
        assert np.array_equal(b["pred_sigma_axis_m"],
                              np.asarray(z[t + "__pred_sigma_axis_m"], float))


@pytest.mark.parametrize("corpus", ["ped", "car", "carshift"])
def test_horizon_source_reproduces_the_pre_j5_applied_factor(corpus):
    """The refactor onto `inflation_from_per_axis` left the horizon path bit-identical."""
    from prediction import dropout as DR
    z = np.load(io.BytesIO(_git_npz("09p_case_study")), allow_pickle=True)
    r = DR.measured_inflation(corpus, source="horizon")
    assert r["factor"] == float(z[f"{corpus}_inflation_factor"])
    assert r["lag1_rho_demeaned"] == float(z[f"{corpus}_inflation_lag1_rho"])


# --------------------------------------------------------------------------
# 3. the new caches
# --------------------------------------------------------------------------

@pytest.mark.parametrize("suffix", ["", "_fast"])
def test_07_recal_val_cache(suffix):
    p = _DATA / f"07_recal_val{suffix}.npz"
    if not p.exists():
        pytest.skip("07_recal_val not emitted")
    z = np.load(p, allow_pickle=True)
    val = {str(x) for x in z["val_tracks"]}
    assert val == {"S1_TEST_03"} and not val & CAL.scored_record_ids("ped")
    src = _DATA / f"07_window_autocorr{suffix}.npz"
    assert str(z["overconfidence_factor_test_source_sha256"]) == \
        hashlib.sha256(src.read_bytes()).hexdigest()
    assert float(z["overconfidence_factor_test"]) == \
        float(np.load(src)["overconfidence_factor"])
    n = int(z["n_windows_val"])
    assert n == int(z["n_windows_val_still"]) + int(z["n_windows_val_moving"])
    # the regime halves partition the pooled mean
    pooled = (float(z["nsq_over_dof_val_still"]) * int(z["n_windows_val_still"])
              + float(z["nsq_over_dof_val_moving"]) * int(z["n_windows_val_moving"])) / n
    assert pooled == pytest.approx(float(z["overconfidence_factor_val"]), rel=1e-9)
    prov = json.loads((_DATA / f"07_recal_val{suffix}.prov.json").read_text())
    assert prov["cached_arrays"] == f"book/figures/data/07_recal_val{suffix}.npz"
    assert prov["emission"]["emission_id"] not in ("", None)
    assert prov["headline_numbers"]["overconfidence_factor_val"] == \
        float(z["overconfidence_factor_val"])


@pytest.mark.parametrize("suffix", ["", "_fast"])
def test_09p_inflation_val_cache(suffix):
    from prediction import dropout as DR
    p = _DATA / f"09p_inflation_val{suffix}.npz"
    if not p.exists():
        pytest.skip("09p_inflation_val not emitted")
    z = np.load(p, allow_pickle=True)
    recs = json.loads(str(z["val_records"]))
    assert recs == {"ped": ["S1_TEST_03"],
                    "car": ["D20180729_163717_S04", "D20180729_163717_S05"]}
    for c in ("ped", "car"):
        tr = set(np.asarray(z[f"{c}_learned_head__track"]).astype(str))
        assert tr == set(recs[c]) and not tr & CAL.scored_record_ids(c)
        r = DR.measured_inflation(c, fast=bool(suffix), source="val")
        assert r["factor"] == float(z[f"{c}_inflation_factor_val"])
        for b in DR.INFLATION_BANDWIDTHS:
            assert r["factor_by_bandwidth"][b] == float(z[f"{c}_inflation_factor_val_L{b}"])
        tc = DR.measured_inflation(c, fast=bool(suffix), source="horizon")
        assert tc["factor"] == float(z[f"{c}_inflation_factor_testcal"])
    assert bool(z["carshift_uses_car_val"])
    assert DR.measured_inflation("carshift", fast=bool(suffix), source="val")["factor"] \
        == float(z["car_inflation_factor_val"])
    hz = _DATA / f"09p_horizon{suffix}.npz"
    assert str(z["testcal_source_sha256"]) == hashlib.sha256(hz.read_bytes()).hexdigest()
    prov = json.loads((_DATA / f"09p_inflation_val{suffix}.prov.json").read_text())
    assert prov["cached_arrays"] == f"book/figures/data/09p_inflation_val{suffix}.npz"
    for k, v in prov["headline_numbers"].items():
        assert v == float(z[k]), k


# --------------------------------------------------------------------------
# 4. A4 bit-identity: only the inflated arms move
# --------------------------------------------------------------------------

_MAY_MOVE = (
    r"^(ped|car|carshift|real|synth)_(pseudo|selfcond)__",
    r"^(ped|car|carshift|real)_gate__(prior_d2|gate_reject|n_priors)",
    r"inflation",
    r"^(definitions|how_to_read)$",
)


def _candidate(name):
    p = CANDIDATE_DIR / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"no candidate {p}")
    blob = _git_npz(name)
    if p.read_bytes() == blob:
        pytest.skip(f"{name}: candidate is still the pre-J5 cache (not re-emitted)")
    return (np.load(io.BytesIO(blob), allow_pickle=True), np.load(p, allow_pickle=True))


@pytest.mark.parametrize("name", ["09p_case_study", "09p_case_study_fast",
                                  "09p_doublecount", "09p_doublecount_fast"])
def test_a4_reemit_moves_only_the_inflated_arms(name):
    old, new = _candidate(name)
    assert set(old.files) <= set(new.files), "a pre-J5 key disappeared"
    added = set(new.files) - set(old.files)
    assert all("testcal" in k or k.endswith("inflation_source") for k in added), added
    moved = [k for k in old.files if not _same(old[k], new[k])]
    illegal = [k for k in moved if not any(re.search(p, k) for p in _MAY_MOVE)]
    assert not illegal, f"{name}: keys outside the inflated arms moved: {illegal[:20]}"
    # and the recalibration actually took effect
    probe = ("ped_pseudo__dropout_pos_err__p50_m" if "case_study" in name
             else "real_pseudo__pos_err__p50_m")
    assert probe in moved, f"{name}: the inflated arm did not move"
    # the testcal twin is the pre-J5 applied value
    if "case_study" in name:
        for c in ("ped", "car", "carshift"):
            assert float(new[f"{c}_inflation_factor__testcal"]) == \
                float(old[f"{c}_inflation_factor"])
            assert str(new[f"{c}_inflation_source"]) == "val"
    else:
        assert float(new["forecast_inflation_factor__testcal"]) == \
            float(old["forecast_inflation_factor"])
