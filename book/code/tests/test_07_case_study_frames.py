"""RW3-R12: `07_case_study_frames` refcourse rows ARE 07_case_study_valcal (framing is the
only change), and coast is identical across framings. Candidate in a scratch dir until
promotion: NVMT_RW3_CANDIDATE_DIR."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
DATA = CODE.parent / "figures" / "data"


@pytest.mark.parametrize("suffix", ["", "_fast"])
def test_refcourse_reproduces_valcal_and_coast_is_frame_free(suffix):
    cand = Path(os.environ.get("NVMT_RW3_CANDIDATE_DIR", str(DATA)))
    p = cand / f"07_case_study_frames{suffix}.npz"
    v = DATA / f"07_case_study_valcal{suffix}.npz"
    if not (p.exists() and v.exists()):
        pytest.skip("candidate or valcal cache missing")
    a = np.load(p)
    sw = json.loads(str(np.load(v, allow_pickle=True)["sweep_json"]))
    for row, key in (("learned_recal", "recal_p50_m"), ("learned_raw", "raw_p50_m"),
                     ("cv", "cv_p50_m"), ("coast", "coast_p50_m")):
        assert np.allclose(a[f"refcourse__{row}__p50_m__per_placement"],
                           [r[key] for r in sw], atol=1e-9, rtol=0), row
    for f in ("trackercourse", "gyroframe"):
        assert np.array_equal(a[f"{f}__coast__p50_m__per_placement"],
                              a["refcourse__coast__p50_m__per_placement"])
    d = json.loads(str(a["definitions"]))
    assert set(d["framing_diet"]) == {"refcourse", "trackercourse", "gyroframe"}
    assert "truth" in d["framing_diet"]["refcourse"].lower()
