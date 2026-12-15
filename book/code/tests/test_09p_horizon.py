"""Contract tests for the `09p_horizon` cache (`ch:motion-prediction`).

These gate the ARTIFACT, not the arithmetic: the arithmetic is gated in
`test_prediction.py` against closed forms. What can go wrong in an emitter and
nowhere else is a cache that looks complete and is not -- per-arm arrays that
overwrote each other, a span that says a duration instead of a population, a NEES
key on a corpus with no exact truth, or a key whose name states a conclusion.
"""
import json
from pathlib import Path

import numpy as np
import pytest

from prediction import core as C
from prediction import scoring as S
from sim.cache import DATA_DIR, require_span

NAME = "09p_horizon"
# MP-R11 put three populations in ONE cache and MP-R16 added the third, so every
# arm token and every population key now carries a corpus prefix. These tests were
# written against the single-corpus emission and are updated in place rather than
# relaxed: each gate gains the corpus dimension it was missing.
CORPORA = ("ped", "car", "carshift")


def arms_of(cache, corpus):
    """The arm tokens of ONE corpus. The trailing underscore is load-bearing:
    without it `car` swallows `carshift` and the two populations pool."""
    pref = corpus + "_"
    return [str(a) for a in cache["arms"] if str(a).startswith(pref)]


@pytest.fixture(scope="module")
def cache():
    p = Path(DATA_DIR) / f"{NAME}.npz"
    if not p.exists():
        pytest.skip(f"{p} not emitted; run python3 book/code/09p_horizon.py")
    z = np.load(p, allow_pickle=True)

    def restore(v):
        # np.savez stores a Python str as a 0-d unicode array; every consumer
        # (and `require_span`) wants the string back. Doing it here rather than
        # in each test keeps the fixture the same shape a reader would use.
        if isinstance(v, np.ndarray) and v.ndim == 0 and v.dtype.kind in "USO":
            return v.item()
        return v

    return {k: restore(z[k]) for k in z.files}


def test_the_span_names_a_population_and_passes_the_gate(cache):
    require_span(NAME, cache)
    span = str(cache["span"])
    assert "S2" in span and "holdout" in span
    assert "span_s" not in cache, "the key the span gate was tightened against"
    for token in ("routes", "horizons", "anchors", "segments"):
        assert token in span.lower(), f"the span does not say which {token}"
    # three populations in one cache, so the span has to name all three
    for token in ("ped_", "car_", "carshift_"):
        assert token in span, f"the span does not name the {token} population"


def test_every_arm_carries_its_own_per_anchor_arrays(cache):
    """The defect this catches: merging each arm's dict unprefixed lets the last
    arm silently overwrite every other arm's `fde_m`, leaving a cache that claims
    per-arm arrays and holds one arm's, unlabelled."""
    assert "fde_m" not in cache and "nsq" not in cache
    for corpus in CORPORA:
        arms = arms_of(cache, corpus)
        assert len(arms) >= 6, f"{corpus} carries only {len(arms)} arms"
        n = None
        for arm in arms:
            for key in ("fde_m", "ade_m", "nsq", "nll", "t_anchor_s",
                        "pred_cov_m2", "err_per_axis_m"):
                assert f"{arm}__{key}" in cache, f"{arm} is missing {key}"
            fde = cache[f"{arm}__fde_m"]
            assert fde.shape[1] == cache["horizons_s"].size
            # WITHIN a corpus every arm shares one anchor grid; ACROSS corpora the
            # counts differ and comparing them would be the span-mismatch defect.
            n = fde.shape[0] if n is None else n
            assert fde.shape[0] == n, f"{corpus} arms scored different anchor counts"
            assert np.all(np.isfinite(fde))


def test_the_published_scalars_match_the_arrays_they_summarise(cache):
    """A headline number re-derived downstream from a decimated series is how a
    caption and a figure end up disagreeing. Every scalar here is checked back
    against the array it came from."""
    for arm in [str(a) for a in cache["arms"]]:
        fde = cache[f"{arm}__fde_m"]
        for k, h in enumerate(cache["horizons_s"]):
            assert cache[S.cache_key(arm, "fde", h, "p50_m")] == pytest.approx(
                np.percentile(fde[:, k], 50))
            assert cache[S.cache_key(arm, "fde", h, "p90_m")] == pytest.approx(
                np.percentile(fde[:, k], 90))
            assert cache[S.cache_key(arm, "fde", h, "max_m")] == pytest.approx(
                fde[:, k].max())


def test_no_nees_key_is_published_for_a_corpus_without_exact_truth(cache):
    """The ULISS foot reference is not exact truth, so this cache publishes
    truth-free self-consistency only. A NEES claim would need exact truth."""
    grade = str(cache["truth_grade"]).lower()
    assert "not survey truth" in grade, "the pedestrian grade is missing"
    assert "pseudo-truth" in grade, "the car grade is missing"
    for corpus in CORPORA:
        assert str(cache[f"{corpus}__truth_grade"]).strip()
    for key in cache:
        assert "nees" not in str(key).lower(), f"{key} claims a NEES"


def test_no_key_name_states_a_conclusion(cache):
    """A directional word gets read instead of the value and survives a value
    that contradicts it."""
    banned = ("improvement", "better", "gain", "wins", "worse", "beats")
    for key in cache:
        low = str(key).lower()
        for b in banned:
            assert b not in low, f"{key} states a conclusion"


def test_the_retired_crossing_key_is_absent_and_its_replacement_present(cache):
    """MP-R9: `err_p50_exceeds_sigma` compared a 2-D error norm against a scalar
    sigma and is retired."""
    assert not any("exceeds_sigma" in str(k) for k in cache)
    for arm in [str(a) for a in cache["arms"]]:
        assert f"{arm}__first_horizon_outside_nsq_band_s" in cache
        assert f"{arm}__first_horizon_below_coverage_at90_s" in cache


def test_the_cache_declares_the_diet_of_every_arm_and_warns_about_the_mismatch(cache):
    """Both arms of a comparison must eat the same diet, and here they do not.
    The cache says so rather than leaving a reader to infer it."""
    for arm in [str(a) for a in cache["arms"]]:
        assert str(cache[f"{arm}__diet"]).strip(), f"{arm} has no declared diet"
    warn = str(cache["diet_warning"])
    # MP-R17 REWROTE this guard rather than deleting it: it used to say the arms do
    # NOT share a diet; it now says the bare arms and the head DO and the oracle
    # arms do not. A guard that is now true about a different pair is still a guard.
    assert "SHARE A DIET AND ARE COMPARABLE" in warn
    assert "oracle_" in warn and "NAMES THE DIET" in warn
    for corpus in CORPORA:
        assert "tracker" in str(cache[f"{corpus}_cv__diet"]).lower()
        assert "REFERENCE" in str(cache[f"{corpus}_oracle_cv__diet"])
        assert "inertial window" in str(cache[f"{corpus}_learned_head__diet"])


def test_the_holdout_level_and_the_tuning_basis_are_keys_not_folklore(cache):
    assert str(cache["holdout_level"]) == "subject"
    assert str(cache["ped__holdout_level"]) == "subject"
    assert "drive" in str(cache["car__holdout_level"])
    assert "configuration shift" in str(cache["carshift__holdout_level"])
    for corpus in CORPORA:
        basis = str(cache[f"{corpus}__tuning_selection_basis"])
        assert "MP-R17" in basis
        assert "ALONG-TRACK" in basis.upper()
        assert "validation" in basis and "never on a scored record" in basis
        bare = json.loads(str(cache[f"{corpus}__tuning_bare"]))
        oracle = json.loads(str(cache[f"{corpus}__tuning_oracle"]))
        assert set(bare) >= {"cv", "ct", "ca", "singer"}
        assert bare["ct"]["q_accel"] > 0
        # each diet tunes on its OWN source, so the two are allowed to differ and
        # must not be silently shared
        assert bare["cv"]["q_accel"] != oracle["cv"]["q_accel"]
        assert float(cache[f"{corpus}__singer_tau_s"]) > 0
        assert str(cache[f"{corpus}__classical_rung"]) in ("cv", "ca", "singer", "ct")
    assert [str(c) for c in cache["corpora"]][0].startswith("pedestrian")
    assert bool(cache["is_a_measurement"])


def test_the_two_zero_motion_arms_coincide_by_construction_and_say_so(cache):
    """`hold` and `stationary` both predict zero displacement, so identical error
    columns are an identity. Only their covariances differ, which is what makes
    the pair a clean illustration that accuracy and calibration fail
    separately."""
    notes = json.loads(str(cache["how_to_read"]))
    assert "IDENTITY" in notes["hold_vs_stationary"]
    h0 = cache["horizons_s"][0]
    for corpus in CORPORA:
        assert np.allclose(cache[f"{corpus}_hold__fde_m"],
                           cache[f"{corpus}_stationary__fde_m"])
        a = cache[S.cache_key(f"{corpus}_hold", "overconfidence_factor", h0, "value")]
        b = cache[S.cache_key(f"{corpus}_stationary", "overconfidence_factor", h0,
                              "value")]
        assert not np.isclose(a, b), "the covariances are supposed to differ"


def test_the_ladder_in_the_cache_is_the_ratified_one(cache):
    assert np.allclose(cache["horizons_s"], C.HORIZON_LADDER_S)
    assert float(cache["wiring_horizon_s"]) == C.WIRING_HORIZON_S
