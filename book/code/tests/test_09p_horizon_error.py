"""Contract tests for the DERIVED `09p_horizon_error` cache (`sec:mp-longtail`)."""
import json
from pathlib import Path

import numpy as np
import pytest

from sim.cache import DATA_DIR, require_span

NAME = "09p_horizon_error"
# MP-R11 put three populations in ONE parent cache, so the derived cache carries
# three too and every population key gains a corpus prefix. These gates were written
# against the single-corpus emission and are updated in place, each gaining the
# corpus dimension it was missing rather than losing an assertion.
CORPORA = ("ped", "car", "carshift")


@pytest.fixture(scope="module")
def cache():
    p = Path(DATA_DIR) / f"{NAME}.npz"
    if not p.exists():
        pytest.skip(f"{p} not emitted; run book/code/09p_horizon_error.py")
    z = np.load(p, allow_pickle=True)

    def restore(v):
        if isinstance(v, np.ndarray) and v.ndim == 0 and v.dtype.kind in "USO":
            return v.item()
        return v

    return {k: restore(z[k]) for k in z.files}


def test_it_declares_itself_derived_and_names_its_source(cache):
    require_span(NAME, cache)
    assert str(cache["source_cache"]).startswith("09p_horizon")
    assert "DERIVED" in str(cache["span"])
    # a derived cache that cannot name the exact BYTES it came from is not derived,
    # it is a second opinion
    assert len(str(cache["source_cache_sha256"])) == 64
    assert "BARE arm tokens only" in str(cache["arm_family"])


def test_every_cross_horizon_quantity_lives_on_the_common_anchor_set(cache):
    """A 5 s horizon needs 5 s of remaining track, so it can have fewer valid
    anchors than a 1 s horizon, and comparing two tail SETS across populations of
    different size is the span-mismatch defect wearing a new hat."""
    for corpus in CORPORA:
        n = int(cache[f"{corpus}__n_anchors_common"])
        assert int(cache[f"{corpus}__n_anchors_h_short"]) == n
        assert int(cache[f"{corpus}__n_anchors_h_long"]) == n
        assert n > 0
    notes = json.loads(str(cache["how_to_read"]))
    assert "common_anchor_set" in notes
    assert "score_horizons" in notes["common_anchor_set"]
    assert float(cache["h_short_s"]) == 2.0 and float(cache["h_long_s"]) == 5.0


def test_the_overlap_fraction_ships_with_its_chance_baseline(cache):
    """A raw overlap fraction reads backwards without it: two upper-decile sets
    overlap a tenth of a tail set by chance."""
    # PREFIXED BY CORPUS and deliberately never published unprefixed: this cache
    # holds three populations and an unprefixed overlap number is exactly the key a
    # reader would quote for the wrong one.
    assert "tail_set_overlap_frac" not in cache
    for corpus in CORPORA:
        for key in ("tail_set_overlap_frac", "tail_set_overlap_expected_by_chance",
                    "tail_set_overlap_enrichment_x", "tail_set_overlap_p_hypergeom",
                    "tail_set_n_common"):
            assert f"{corpus}__{key}" in cache, f"{corpus}__{key} is missing"
        exp = float(cache[f"{corpus}__tail_set_overlap_expected_by_chance"])
        assert exp == pytest.approx(1.0 - float(cache["tail_decile"]) / 100.0,
                                    abs=0.02)
        frac = float(cache[f"{corpus}__tail_set_overlap_frac"])
        enr = float(cache[f"{corpus}__tail_set_overlap_enrichment_x"])
        assert enr == pytest.approx(frac / exp, rel=1e-6)


def test_the_primary_cut_is_exogenous(cache):
    """A tail defined by one arm's own error handicaps that arm on its own
    selection. The printable cut must not come from any arm."""
    primary = str(cache["primary_cut"])
    assert "REFERENCE" in primary and "arm-independent" in primary
    for corpus in CORPORA:
        dpsi = np.asarray(cache[f"{corpus}__reference_heading_change_deg"], float)
        assert dpsi.shape[0] == int(cache[f"{corpus}__n_anchors_common"])
        assert np.all(dpsi >= 0)
        assert float(cache[f"tail_cut_by__heading__{corpus}__h_long__cut_deg"]) > 0
    # and it reads the parent's published array rather than recomputing it
    defs = json.loads(str(cache["definitions"]))
    assert "READ from 09p_horizon" in defs["reference_heading_change_deg"]


def test_both_directions_of_the_arm_own_cut_are_published(cache):
    # WITHIN a corpus, because an arm of one corpus cannot cut another corpus's
    # anchors: they are different populations with different anchor counts.
    for corpus in CORPORA:
        arms = [str(a) for a in cache[f"{corpus}__arms"]]
        assert arms and not any("oracle_" in a for a in arms)
        for arm in arms:
            assert (f"tail_split_{arm}_cut_{arm}_h_long_degradation_own_cut_x"
                    in cache)
            for other in arms:
                if other != arm:
                    assert (f"tail_split_{arm}_cut_{other}_h_long_degradation_x"
                            in cache)


def test_the_per_metre_family_exists_because_the_absolute_one_is_confounded(cache):
    """A heading cut selects windows where the platform TURNS, and a turn
    shortens the NET displacement for the same path length. The absolute-metre
    degradation therefore reads BELOW 1 while the predictor is doing worse."""
    for corpus in CORPORA:
        arms = [str(a) for a in cache[f"{corpus}__arms"]]
        for arm in arms:
            base = f"tail_cut_by__heading__{arm}__h5p0s__"
            for suffix in ("bulk_p50_per_m", "tail_p50_per_m",
                           "degradation_per_m_x"):
                assert base + suffix in cache, f"{base + suffix} is missing"
        # `hold` predicts zero motion, so its error IS the distance travelled and
        # its per-metre ratio is exactly 1. That is an IDENTITY of the
        # normalisation, which is what makes the denominator auditable.
        assert float(cache[f"tail_cut_by__heading__{corpus}_hold__h5p0s__"
                           "degradation_per_m_x"]) == pytest.approx(1.0, abs=1e-9)
        # THE CONFOUND IS REAL BUT ITS SIGN IS A MEASUREMENT, NOT A CONSTANT. The
        # single-corpus emission had the absolute ratio below 1 and the per-metre
        # above it; under the MP-R17 tracker-fed diet the pedestrian arms sit above
        # 1 on both, and on the car the normalisation runs the OTHER way because the
        # turning tail there travels further, not less. So the gate is that the two
        # families DIFFER -- if they agreed, the per-metre family would be dead
        # weight and the definition below would be false.
        absolute = float(cache[f"tail_cut_by__heading__{corpus}_cv__h5p0s__"
                               "degradation_x"])
        per_m = float(cache[f"tail_cut_by__heading__{corpus}_cv__h5p0s__"
                            "degradation_per_m_x"])
        assert absolute != pytest.approx(per_m, rel=0.02), (
            f"{corpus}: the absolute and per-metre degradations agree to 2 per "
            "cent, so the heading cut is not selecting windows whose distance "
            "differs and the per-metre family has nothing to correct")
    defs = json.loads(str(cache["definitions"]))
    assert "CONFOUNDED" in defs["degradation_x"]


def test_the_tail_p90_carries_its_own_n(cache):
    """It is a decile of a decile, so its population is a tenth of the cache's."""
    for corpus in CORPORA:
        n = int(cache[f"{corpus}__n_anchors_common"])
        for arm in [str(a) for a in cache[f"{corpus}__arms"]]:
            tail_n = int(cache[f"tail_cut_by__heading__{arm}__h5p0s__tail_n"])
            bulk_n = int(cache[f"tail_cut_by__heading__{arm}__h5p0s__bulk_n"])
            assert tail_n == pytest.approx(n * 0.1, rel=0.15)
            assert tail_n + bulk_n == n, "the split must partition the population"
            assert f"tail_cut_by__heading__{arm}__h5p0s__tail_p90_m" in cache


def test_no_key_name_states_a_conclusion(cache):
    for key in cache:
        low = str(key).lower()
        for b in ("improvement", "better", "gain", "wins", "worse", "beats"):
            assert b not in low, f"{key} states a conclusion"
