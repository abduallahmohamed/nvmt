"""09p_car_p90_audit (RW2-R11, owner simulation-expert).

Pins the cache to its source and pins the claims Ch9 prints from it:
  * the post/aligned cell IS the published 09p_case_study car number (4 dp);
  * a from-source recompute of the baseline arm reproduces the cache (4 dp);
  * the segment-bootstrap interval of the aligned P90 change spans zero on EVERY arm;
  * unaligned, and with the turn segment removed, the P90 falls on every arm;
  * the sidecar's headline numbers are the cache's, and the span's counts are keys.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
DATA = CODE.parent / "figures" / "data"
NPZ = DATA / "09p_car_p90_audit.npz"
PROV = DATA / "09p_car_p90_audit.prov.json"
CASE = DATA / "09p_case_study.npz"

pytestmark = pytest.mark.skipif(not (NPZ.exists() and PROV.exists() and CASE.exists()),
                                reason="09p_car_p90_audit or 09p_case_study not built")


@pytest.fixture(scope="module")
def z():
    return np.load(NPZ, allow_pickle=True)


@pytest.fixture(scope="module")
def arms(z):
    return [str(a) for a in z["arms"]]


def _f(z, k):
    return float(z[k])


def test_post_aligned_cell_is_the_published_case_study_number(z, arms):
    pub = np.load(CASE, allow_pickle=True)
    for arm in arms:
        for q in ("p50", "p90"):
            got = _f(z, f"car_{arm}__record_{q}_post_m")
            want = float(pub[f"car_{arm}__record_pos_err__{q}_m"])
            assert round(got, 4) == round(want, 4), (arm, q, got, want)


def test_bootstrap_interval_spans_zero_on_every_arm(z, arms):
    """PRINTED CLAIM (Ch9): across segments the rise cannot be told from zero."""
    for arm in arms:
        lo = _f(z, f"car_{arm}__dp90_seg_boot_ci95_lo_m")
        hi = _f(z, f"car_{arm}__dp90_seg_boot_ci95_hi_m")
        assert lo < 0.0 < hi, (arm, lo, hi)


def test_unaligned_and_turn_excluded_p90_fall_on_every_arm(z, arms):
    """PRINTED CLAIM (Ch9): the rise is the scoring, not the timestamps."""
    for arm in arms:
        k = f"car_{arm}__"
        assert _f(z, k + "record_p90_unaligned_post_m") < _f(z, k + "record_p90_unaligned_prefix_m"), arm
        assert _f(z, k + "record_p90_excl_seg22_post_m") < _f(z, k + "record_p90_excl_seg22_prefix_m"), arm
        assert _f(z, k + "record_p90_post_m") > _f(z, k + "record_p90_prefix_m"), arm


def test_seg22_is_the_interchange_turn(z):
    assert str(z["seg22_id"]) == "b0c9d2329ad1606b|2018-07-30--13-03-07/22"
    assert _f(z, "seg22_heading_span_deg") > 90.0
    # fixes disagree with the reference by metres in the turn at EITHER fix time,
    # while outside the turn the timing correction shrinks the disagreement
    for tag in ("prefix", "post"):
        assert _f(z, f"seg22_turn_fix_vs_pose_p50_{tag}_m") > 3.0
    assert (_f(z, "seg22_outside_turn_fix_vs_pose_p50_post_m")
            < _f(z, "seg22_outside_turn_fix_vs_pose_p50_prefix_m"))
    assert int(z["n_segments"]) == 6


def test_sidecar_headline_numbers_are_the_cache(z):
    prov = json.loads(PROV.read_text())
    assert prov["seed"] == int(z["seed"]) == 20260922
    assert prov["git_commit"] and prov["fast_arm"]
    assert prov["span"] == str(z["span"])
    hn = prov["headline_numbers"]
    for key in ("n_segments", "seg22_heading_span_deg", "car_baseline__dp90_seg_boot_ci95_lo_m",
                "car_baseline__dp90_seg_boot_ci95_hi_m"):
        assert key in hn, key
    for k, v in hn.items():
        c = z[k].item()
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            assert np.isclose(float(v), float(c), rtol=1e-12, atol=0.0), k
        else:
            assert str(v) == str(c), k


def test_span_counts_are_keys_and_there_is_no_fast_arm(z):
    import sys
    sys.path.insert(0, str(CODE))
    from prediction import sidecar as SC
    cache = {k: z[k] for k in z.files}
    cache["span"] = str(z["span"])
    assert SC.check_span_integers(cache) == []
    assert not (DATA / "09p_car_p90_audit_fast.npz").exists(), \
        "no fast arm by design (RW2-R11); a _fast file is a second writer"


def test_baseline_recomputed_from_source_reproduces_the_cache(z, monkeypatch):
    """The cache is regenerable: rerun the baseline arm through the emitter's own
    harness at both fix times and match the cache to 4 dp."""
    # This read-only audit has no fast arm. Always compare like with like,
    # including when the surrounding chapter suite runs in smoke-test mode.
    monkeypatch.delenv("NVMT_FAST", raising=False)
    spec = importlib.util.spec_from_file_location("car_p90_audit", CODE / "09p_car_p90_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    seg = str(z["seg22_token"])
    for tag, lag in (("prefix", mod.LAG_PREFIX_S), ("post", mod.LAG_POST_S)):
        r = mod.record_pools(lag, "aligned", arms=("baseline",))
        pools = r["pools"]["baseline"]
        allv = np.concatenate([pools[t] for t in r["tokens"]])
        rest = np.concatenate([pools[t] for t in r["tokens"] if t != seg])
        assert round(float(np.percentile(allv, 90)), 4) == round(
            _f(z, f"car_baseline__record_p90_{tag}_m"), 4), tag
        assert round(float(np.percentile(rest, 90)), 4) == round(
            _f(z, f"car_baseline__record_p90_excl_seg22_{tag}_m"), 4), tag
