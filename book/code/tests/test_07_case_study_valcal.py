"""RW3-J5 / RW3-R6 (protocol A2 §13 A2): `07_case_study_valcal` is the pinned Ch8 case
study run with the VALIDATION recalibration factor, and nothing else changed.

Every key of the committed v3 `07_case_study{,_fast}.npz` that is NOT downstream of the
recalibrated arm must be bit-identical in the v4 neighbour cache: the coast, the CV and
the raw-sigma arms, the no-outage reference, the figure tracks other than the recal
one, the split metadata. The candidate lives in a scratch data dir until promotion;
point `NVMT_RW3_CANDIDATE_DIR` at it (default: the data dir).
"""
import importlib.util
import io
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
ROOT = CODE.parents[1]
PRE_J5_REV = "54ca34a64ac2551ea44a2f36f6bc70c0764b8192"


def _mod():
    spec = importlib.util.spec_from_file_location("_valcal", CODE / "07_case_study_valcal.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_substitutions_still_match_the_pinned_source_exactly():
    """If the pinned script drifts, the neighbour must refuse rather than run."""
    m = _mod()
    src = m.transformed_source()
    assert 'zc["overconfidence_factor"])' not in src
    assert '["overconfidence_factor_val"]' in src
    assert "07_case_study{SUFFIX}" not in src


def test_the_neighbour_refuses_the_committed_data_dir_without_promotion(monkeypatch):
    m = _mod()
    monkeypatch.setattr(m, "DATA_DIR", CODE.parent / "figures" / "data")
    monkeypatch.delenv("NVMT_PROMOTE", raising=False)
    with pytest.raises(SystemExit):
        m.main()


@pytest.mark.parametrize("suffix", ["", "_fast"])
def test_only_recal_dependent_keys_moved(suffix):
    cand = Path(os.environ.get("NVMT_RW3_CANDIDATE_DIR",
                               str(CODE.parent / "figures" / "data")))
    p = cand / f"07_case_study_valcal{suffix}.npz"
    if not p.exists():
        pytest.skip(f"no candidate {p}")
    try:
        blob = subprocess.check_output(
            ["git", "show", f"{PRE_J5_REV}:book/figures/data/07_case_study{suffix}.npz"],
            cwd=str(ROOT), stderr=subprocess.DEVNULL)
    except Exception:                                        # noqa: BLE001
        pytest.skip("v3 cache not readable from git")
    v3 = np.load(io.BytesIO(blob), allow_pickle=True)
    v4 = np.load(p, allow_pickle=True)
    dep = set(_mod().RECAL_DEPENDENT)
    assert set(v3.files) <= set(v4.files)
    bad = []
    for k in v3.files:
        a, b = v3[k], v4[k]
        same = (a.shape == b.shape and a.dtype == b.dtype and
                (np.array_equal(a, b, equal_nan=True) if a.dtype.kind in "fc"
                 else np.array_equal(a, b)))
        if not same and k not in dep:
            bad.append(k)
    assert not bad, f"non-recal keys moved: {bad}"
    assert float(v4["overconfidence_factor"]) == float(v4["overconfidence_factor_val"])
    assert float(v4["overconfidence_factor_test"]) == float(v3["overconfidence_factor"])
    for st in ("p50_m", "p90_m", "p99_m", "max_m"):
        assert float(v4[f"plus_learned_testcal_sigma__{st}"]) == \
            float(v3[f"plus_learned_recalibrated_sigma__{st}"])
    assert int(v4["version"]) == 4
