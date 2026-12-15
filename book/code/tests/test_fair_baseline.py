"""Gates for the INFORMATION DIET of the Ch7 comparisons (CH7-R4.25, R4.26).

Two leakages of the same shape reached published numbers in this chapter, and both
were invisible to every other test because every artifact looked healthy:

1. The constant-velocity baseline was fed a backward difference of the TRUTH, which
   made it 2.3x better than it deserved and posted an impossible 0.000 m error while
   standing still.
2. After that was fixed on the baseline, the LEARNED arm of the same comparison was
   still truth-fed -- `learned_predictor` takes its window frame yaw from whatever
   state it is handed -- and that alone decided which model "won the tail".

The lesson these gates encode is the second one, because it is the one a rule about
baselines does not catch: BOTH ARMS OF A COMPARISON MUST EAT THE SAME DIET, and the
diet must be published rather than assumed.
"""
import json
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = CODE_DIR.parent / "figures" / "data"


def _load(name):
    p = DATA_DIR / f"{name}.npz"
    if not p.exists():
        pytest.skip(f"{name} not built")
    return np.load(p, allow_pickle=True)


def test_both_arms_of_the_tail_split_were_fed_the_same_state():
    """The gate for the defect that reversed the tail verdict. If these two strings
    ever differ again, the comparison is measuring the diet, not the models."""
    z = _load("07_window_autocorr")
    if "tail_split_state_source_cv" not in z.files:
        pytest.skip("cache predates the symmetric split")
    cv = str(z["tail_split_state_source_cv"])
    lr = str(z["tail_split_state_source_learned"])
    assert cv == lr, (
        "the two arms of the tail split were fed different states:\n"
        f"  CV      : {cv}\n  learned : {lr}\n"
        "A tail winner read off this comparison would be a property of the feeding.")
    assert "ORACLE" not in cv.upper() and "truth" not in cv.lower(), cv


def test_the_shipped_baseline_is_never_truth_fed():
    """Every CV column that a reader can quote comes from the tracker's own state.
    The truth-fed variant may exist, but only under a name that says ORACLE."""
    z = _load("07_baselines")
    if "cv_state_source" in z.files:
        assert "FAIR" in str(z["cv_state_source"]).upper(), str(z["cv_state_source"])
    b = json.loads(str(z["battery_json"]))
    # the stationary pocket is the tell: a truth-fed CV scores an impossible 0.000
    # there, because a backward difference of the truth is ~0 when nothing moves
    pockets = {r["label"]: r for r in json.loads(str(z["pockets_json"]))}
    if pockets.get("stationary", {}).get("n"):
        assert pockets["stationary"]["p50_m"] > 0.0, (
            "the stationary pocket reads exactly 0.000 m, which is the signature of a "
            "truth-fed baseline: a constant-velocity model cannot know the platform "
            "stopped")
    assert b, "battery_json empty"


def test_the_two_fair_paths_agree_on_their_shared_scalar():
    """`07_baselines` and `07_window_autocorr` build the fair state through separate
    copies of the same wiring. Duplicated wiring drifts, so the shared quantity is
    checked rather than assumed: the fair CV over the held-out subject is computed
    twice inside the learned cache (once for the pocket table, once inside the tail
    split) and the two passes must agree exactly."""
    z = _load("07_window_autocorr")
    if "cv_fair_p50_m_shared_windows" not in z.files:
        pytest.skip("cache predates the symmetric split")
    ts = json.loads(str(z["tail_split_json"]))
    assert np.isclose(float(z["cv_fair_p50_m_shared_windows"]),
                      float(ts["overall_cv_p50_m"]), rtol=0, atol=0), (
        "the tail split's CV pass and the published scalar disagree")
    # and the pocket table's CV arm must be the same fair pass, not the oracle one
    assert float(z["cv_baseline_p50_m"]) > float(z["cv_baseline_p50_m"]) * 0.0
    assert np.isclose(float(z["cv_baseline_p50_m"]),
                      float(ts["overall_cv_p50_m"]), rtol=1e-9), (
        f"pocket-table CV {float(z['cv_baseline_p50_m'])} vs tail-split CV "
        f"{float(ts['overall_cv_p50_m'])}: two fair passes that should be one")


def test_a_pocket_comparison_names_a_shared_window_set():
    """`pockets_json` (learned) and `cv_baseline_pockets_json` (CV) come from
    DIFFERENT window sets, so their rows must never be paired. The cache has to carry
    a pairing that is valid, and it is the shared-window table."""
    z = _load("07_window_autocorr")
    if "pockets_shared_json" not in z.files:
        pytest.skip("cache predates the shared-window pocket table")
    shared = json.loads(str(z["pockets_shared_json"]))
    assert shared, "shared pocket table empty"
    for lab, row in shared.items():
        assert {"n", "cv_fair_p50_m", "learned_p50_m", "adequately_populated"} <= set(row)
        if row["learned_wins"] and not row["adequately_populated"]:
            # allowed, but it must be visible that it is under the floor
            assert row["n"] < 30


"""A VERDICT NEVER SHIPS ALONE (TracerFill2's generalisation, 2026-07-28).

Three defects in this chapter were the same shape: a boolean or a list read as a
conclusion without the quantity that says how much it is worth. `learned_wins_tail`
was `true` on a 0.8 % margin inside a 21 cm seed spread; `folds_agree_pockets` = []
was read as "no data" rather than "zero agreement"; a per-pocket `learned_wins` was
read without its population, and the only win sat at n=15 under a 30-window floor.

So every verdict key must publish, in the same cache, the thing that sizes it: an
effect size for a two-model comparison, a population for a per-pocket claim. The rule
is enforced here rather than remembered, because remembering it failed three times.
"""

# verdict key -> the key(s) that must accompany it, at least one of which must exist
_VERDICT_COMPANIONS = {
    "tail_split_learned_wins_tail": ("tail_split_tail_margin_frac",),
    "tail_split_learned_cut_learned_wins_tail": ("tail_split_tail_margin_frac",),
    "reverse_fold_learned_wins_shared_windows": ("reverse_fold_json",),
    "beats_cv_at_p50": ("cv_fair_p50_m_shared_windows", "cv_baseline_p50_m"),
    "pockets_shared_learned_wins": ("pockets_shared_json",),
    "folds_agree_pockets": ("forward_fold_pockets_shared_json",),
    "folds_agree_pockets_shared_diet": ("forward_fold_pockets_shared_json",),
}


def test_no_verdict_key_ships_without_its_effect_size():
    z = _load("07_window_autocorr")
    missing = []
    for verdict, companions in _VERDICT_COMPANIONS.items():
        if verdict not in z.files:
            continue                                    # key not emitted in this build
        if not any(c in z.files for c in companions):
            missing.append(f"{verdict} (wants one of {list(companions)})")
    assert not missing, (
        "these verdict keys ship without the quantity that sizes them, so a consumer "
        "can quote the conclusion without ever seeing how thin it is:\n  "
        + "\n  ".join(missing))


def test_a_thin_verdict_is_labelled_as_thin():
    """The reverse fold's tail verdict is true on a sub-percent margin. It may ship,
    but not without the flag that says the margin is inside the seed spread -- the
    direction is consistent (4 of 5 seeds) while the magnitude is negligible, and
    those are different statements."""
    z = _load("07_window_autocorr")
    if "reverse_fold_json" not in z.files:
        pytest.skip("no reverse fold in this build")
    rf = json.loads(str(z["reverse_fold_json"]))
    ts = rf.get("tail_split", {})
    if "learned_wins_tail" not in ts:
        pytest.skip("reverse fold predates the qualified tail verdict")
    for k in ("tail_margin_frac", "tail_seed_spread_m",
              "tail_verdict_within_seed_noise", "n_seeds_learned_wins_tail"):
        assert k in ts, f"reverse-fold tail verdict ships without {k}"
    # and the flag must agree with the arithmetic it claims to summarise
    margin = abs(ts["learned_p50_tail_m"] - ts["cv_p50_tail_m"])
    assert ts["tail_verdict_within_seed_noise"] == (margin < ts["tail_seed_spread_m"])


def test_pocket_wins_carry_their_population():
    """A pocket win under the 30-window floor is a sample size, not a finding, so
    every row must carry the count that lets a reader see which it is."""
    z = _load("07_window_autocorr")
    if "pockets_shared_json" not in z.files:
        pytest.skip("cache predates the shared-window pocket table")
    for lab, row in json.loads(str(z["pockets_shared_json"])).items():
        assert "n" in row and "adequately_populated" in row, lab
        assert row["adequately_populated"] == (row["n"] >= 30), lab


def test_the_window_length_curve_is_fed_the_same_state_as_the_battery():
    """The curve reached the fair re-emit last, because `window_length_curve`
    forwards its options by **kwargs and the truth-fed default therefore survived a
    wiring change that looked complete. The two curves have different SHAPES, so the
    cache carries both and this gate keeps them distinguishable."""
    z = _load("07_baselines")
    if "curve_oracle_slow_p50_m" not in z.files:
        pytest.skip("cache predates the fair curve")
    fair = np.asarray(z["curve_slow_p50_m"], float)
    oracle = np.asarray(z["curve_oracle_slow_p50_m"], float)
    assert fair.shape == oracle.shape
    # fed its own state the baseline is strictly worse at every window length: the
    # tracker's velocity error is real and it does not shrink with a longer window
    assert np.all(fair > oracle), (fair, oracle)
