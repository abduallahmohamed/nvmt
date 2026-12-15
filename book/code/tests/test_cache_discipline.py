"""Mechanical gates for the two cache rules that were actually violated in the
Ch7 wave. Both failures were invisible to every other test: the artifacts looked
healthy, the numbers looked plausible, and only a reader comparing two figures
would have noticed.

1. ONE WRITER PER ARTIFACT. A second emitter for one cache name overwrote a
   canonical `.npz` while leaving the first emitter's `.prov.json` in place, so
   data and provenance silently disagreed.
2. A CACHE RECORDS ITS SPAN AND ITS DEFINITIONS. Two caches computed the same
   quantity over different spans (one clipped to the inertial record, one not),
   each internally consistent, disagreeing by nearly 2x on the pooled baseline
   error. Nothing in either file said which population it described.
3. A KEY'S NAME MUST NOT STATE A CONCLUSION (banked R4.33). `frozen_ratio` was a
   bounding SPAN over a PATH LENGTH on a CLOSED-LOOP walk -- 646.7 m of path ending
   9.9 m from its start, the worst possible geometry for a span statistic, where the
   ratio is small for a perfect receiver too. Because the name said "frozen", three
   consumers quoted it as evidence the receiver had frozen and nobody re-derived
   it. The general failure needs no mixed units: a directional word in a key name
   is read INSTEAD of the value, so it survives a value that contradicts it
   (`fig_bias_estimate_effect_x` = 0.05 under a definition asserting the estimates
   hurt; `startq_*_degradation_x` below 1 for two arms of three).
"""
import json
import re
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parents[1]          # book/code
DATA_DIR = CODE_DIR.parent / "figures" / "data"

# Four ways a chapter script publishes a cache here: the `cache`/`cache_sample`
# helpers, a local `_write` wrapper, or a direct `np.savez` (often with an
# f-string `{SUFFIX}`). Only WRITE sites count -- matching bare "name.npz"
# anywhere would count a script that READS another script's cache as a writer.
_HELPER_CALL = re.compile(r"""(?:cache|cache_sample|_write)\(\s*["']([0-9][0-9A-Za-z_]*)["']""")
# One parameterized BUILDER may legitimately emit several named caches, e.g.
# `build_uliss_track(..., name="07_uliss_route_real")`. The gate asks whether a cache
# can be REGENERATED from the repo, and it can: the name is a literal in the call.
# Scoped to `build_*(` deliberately -- a bare `name=` anywhere would also match places
# that merely READ a cache by name, and would then report a second "writer" that does
# not write.
_NAME_KWARG = re.compile(
    r"""build_[0-9A-Za-z_]*\([^)]{0,300}?name\s*=\s*["']([0-9][0-9A-Za-z_]*)["']""", re.S)
_SAVEZ_CALL = re.compile(r"""np\.savez(?:_compressed)?\((?P<args>[^)]{0,240})""", re.S)
_NAME_IN_PATH = re.compile(r"""["'/]([0-9][0-9A-Za-z_]*?)(?:\{SUFFIX\}|\{suffix\})?\.npz["']""")


def _writers_by_cache() -> dict:
    out = {}
    for f in sorted(CODE_DIR.glob("*.py")):             # chapter scripts only, not sim/
        src = f.read_text()
        names = {m.group(1) for m in _HELPER_CALL.finditer(src)}
        names |= {m.group(1) for m in _NAME_KWARG.finditer(src)}
        for m in _SAVEZ_CALL.finditer(src):
            names |= {n.group(1) for n in _NAME_IN_PATH.finditer(m.group("args"))}
        for n in names:
            out.setdefault(n, set()).add(f.name)
    return out


def test_no_cache_has_more_than_one_writer():
    """Two writers for one artifact is a defect even when the newer one's numbers
    are better: whichever runs last wins silently, and a stale provenance sidecar
    from the loser keeps claiming authorship."""
    multi = {k: sorted(v) for k, v in _writers_by_cache().items() if len(v) > 1}
    assert not multi, (
        "these caches have more than one writer; pick ONE owner per artifact:\n"
        + "\n".join(f"  {k}: {v}" for k, v in sorted(multi.items())))


def test_every_published_cache_has_a_writer_in_the_repo():
    """A cache on disk with no emitter cannot be regenerated, so it is not
    reproducible no matter how good its numbers are."""
    writers = _writers_by_cache()
    orphans = []
    for p in sorted(DATA_DIR.glob("*.npz")):
        stem = p.stem
        if stem.endswith("_fast"):                      # fast variants share an emitter
            stem = stem[: -len("_fast")]
        if stem not in writers:
            orphans.append(p.name)
    # Long-standing derived caches predate this gate; it exists to stop NEW ones.
    known = {p.name for p in DATA_DIR.glob("*.npz")
             if not p.stem.startswith(("07_",))}
    new_orphans = [o for o in orphans if o not in known]
    assert not new_orphans, (
        "Ch7 caches on disk with no emitter in book/code/:\n  " + "\n  ".join(new_orphans))


# The span/definition rule is NEW (banked 2026-07-28) and most existing caches
# predate it, so this gate blocks REGRESSION rather than demanding a sweep: the
# non-compliant set may shrink, never grow. Ratification + a compliance sweep is
# Maestro's call; until then the debt is named here instead of being invisible.
SPAN_DEBT = set()   # CLEARED 2026-07-28: every Ch7 cache records its span


def _records_a_span(path: Path) -> bool:
    """True when the cache carries a TEXT field naming its span or clip. A bare
    duration (`gnss_log_span_s`) does not count: 3663 s does not tell a reader
    which population was scored."""
    z = np.load(path, allow_pickle=True)
    for k in z.files:
        if any(w in k.lower() for w in ("span", "clip")):
            v = z[k]
            if v.dtype.kind in "US" or v.dtype == object:
                return True
    return False


def test_ch7_caches_record_their_span_and_the_debt_does_not_grow():
    present = sorted(p for p in DATA_DIR.glob("07_*.npz") if not p.stem.endswith("_fast"))
    if not present:
        pytest.skip("no Ch7 caches built")
    missing = {p.name for p in present if not _records_a_span(p)}
    new = sorted(missing - SPAN_DEBT)
    assert not new, (
        "these Ch7 caches do not record the SPAN they were computed over "
        "(a text field, not a duration). Two caches over different spans each look "
        "internally consistent and disagree only in a reader's face:\n  "
        + "\n  ".join(new))


# Ch9's caches adopted the convention from the start and the debt is now EMPTY:
# every 09_* cache carries `span`, `definitions_json` and `how_to_read_json` inside
# the .npz as well as in its sidecar, so a consumer holding the array file alone can
# still say which population it holds. Keep this set empty rather than deleting it --
# an empty debt list is a standing assertion; a deleted one is a rule nobody enforces.
CH9_SPAN_DEBT = set()


def test_ch9_caches_record_their_span_in_the_cache_not_only_the_sidecar():
    present = sorted(p for p in DATA_DIR.glob("09_*.npz") if not p.stem.endswith("_fast"))
    if not present:
        pytest.skip("no Ch9 caches built")
    missing = {p.name for p in present if not _records_a_span(p)}
    new = sorted(missing - CH9_SPAN_DEBT)
    assert not new, (
        "these Ch9 caches record no SPAN in the .npz itself:\n  " + "\n  ".join(new))
    # The debt must not quietly become permanent: once a listed cache complies,
    # it has to leave the list, or the list stops meaning anything.
    built = {p.name for p in present}
    fixed = sorted((CH9_SPAN_DEBT & built) - missing)
    assert not fixed, (
        "these caches now record a span; remove them from CH9_SPAN_DEBT:\n  "
        + "\n  ".join(fixed))


def _headline_pairs(npz: Path, prov: dict):
    """(key, prov_value, cache_value) for every headline number, tolerating the
    two naming conventions in use: the cache may store a headline under its bare
    name or prefixed with `headline__`."""
    z = np.load(npz, allow_pickle=True)
    keys = set(z.files)
    for k, v in prov.get("headline_numbers", {}).items():
        cache_key = k if k in keys else (f"headline__{k}" if f"headline__{k}" in keys else None)
        if cache_key is None:
            yield k, v, None
            continue
        a = z[cache_key]
        yield k, v, (a.item() if a.ndim == 0 else None)


@pytest.mark.parametrize("stem", ["09_scenario_drive", "09_scenario_observability",
                                  "09_partial_visibility"])
def test_a_sidecars_headline_numbers_agree_with_its_own_cache(stem):
    """The sidecar must be DERIVED from the cache, not maintained beside it.

    This is the defect that bit this repo once already: a second emitter rewrote
    a `.npz` and left the first emitter's `.prov.json` in place, so the artifact
    claimed provenance and numbers it no longer had. Nothing else notices, because
    each file is internally consistent -- only comparing them across catches it.
    """
    npz = DATA_DIR / f"{stem}.npz"
    prov_path = DATA_DIR / f"{stem}.prov.json"
    if not npz.exists() or not prov_path.exists():
        pytest.skip(f"{stem} not built")
    prov = json.loads(prov_path.read_text())
    assert prov.get("data_source", {}).get("kind") == "synthetic", stem
    assert "seed" in prov and "span" in prov and "definitions" in prov

    missing, mismatched, checked = [], [], 0
    for k, pv, cv in _headline_pairs(npz, prov):
        if cv is None and not isinstance(pv, (int, float)):
            continue
        if cv is None:
            missing.append(k)
            continue
        checked += 1
        if isinstance(pv, (int, float)) and isinstance(cv, (int, float)):
            if not np.isclose(float(pv), float(cv), rtol=1e-9, atol=0.0):
                mismatched.append((k, pv, cv))
        elif str(pv) != str(cv):
            mismatched.append((k, pv, cv))
    assert checked > 0, f"{stem}: no headline number was checkable against the cache"
    assert not missing, f"{stem}: headline numbers with no cache key: {missing}"
    assert not mismatched, f"{stem}: sidecar disagrees with its cache: {mismatched[:5]}"


def test_the_speed_distribution_cache_states_its_span_and_its_definitions():
    """The one cache at the centre of the span dispute must stay self-describing:
    a consumer cannot infer either choice from the numbers."""
    p = DATA_DIR / "07_speed_distribution.npz"
    if not p.exists():
        pytest.skip("07_speed_distribution not built")
    z = np.load(p, allow_pickle=True)
    assert "span" in z.files
    span = str(z["span"])
    assert "clip" in span.lower(), span              # the ruled span (R4.16/R4.17)
    assert "speed_definition" in z.files
    d = str(z["speed_definition"]).lower()
    assert "net displacement" in d, d
    assert "not path" in d or "path length/time" in d, d
    # the buckets must be traceable to the shared edges, not re-invented here
    from sim.metrics import SPEED_POCKETS
    assert [str(x) for x in z["pocket_labels"]] == [p_[0] for p_ in SPEED_POCKETS]
    assert np.allclose(z["pocket_lo_ms"], [p_[1] for p_ in SPEED_POCKETS])


# A key name that asserts a DIRECTION, mapped to the side of 1.0 it asserts. These
# are ratio words: a "degradation" of 0.33 is not a degradation, and a reader who
# trusts the name never learns that. Words whose sign is conventionally free are
# deliberately absent -- "lift" is signed in its own field, and 07_switching
# publishes a negative one AS the finding, which is honest rather than contradictory.
DIRECTIONAL_KEY_WORDS = {"degradation": "above", "penalty": "above",
                         "advantage": "above", "improvement": "below",
                         "overconfidence": "above"}
# Names RETIRED because they were quoted as conclusions. A grep for one of these
# must find nothing rather than find a number (the `nis` precedent: delete, never
# deprecate, or the old name keeps circulating).
RETIRED_KEY_NAMES = {"frozen_ratio"}


def _ch7_caches():
    return sorted(DATA_DIR.glob("07_*.npz"))


def test_no_ch7_cache_key_states_a_conclusion_its_value_contradicts():
    """R4.33's banked class, mechanised. The rule is not "avoid adjectives": it is
    that a name asserting a direction must AGREE with every value published under
    it, in every cache including the fast twins. When the two disagree, one of them
    is wrong and a reader has no way to tell which -- and the name is what gets
    quoted, because it needs no arithmetic.

    Renaming to state the two quantities (`fair_over_oracle__CV__p50_x`) costs
    nothing and makes the direction re-derivable from the key alone."""
    if not _ch7_caches():
        pytest.skip("no Ch7 caches built")
    bad = []
    for p in _ch7_caches():
        z = np.load(p, allow_pickle=True)
        for k in z.files:
            for word, side in DIRECTIONAL_KEY_WORDS.items():
                if word not in k.lower():
                    continue
                v = z[k]
                if v.dtype.kind not in "fiu" or v.ndim != 0:
                    continue
                x = float(v)
                if not np.isfinite(x):
                    continue
                if (side == "above" and x < 1.0) or (side == "below" and x > 1.0):
                    bad.append(f"  {p.name}: {k} = {x:.4g} but its name asserts "
                               f"{side} 1.0")
    assert not bad, (
        "these cache keys assert a direction their own value contradicts. Rename to "
        "state the two quantities and leave the reading to `definitions` (R4.33):\n"
        + "\n".join(bad))


def test_retired_conclusion_named_keys_stay_gone():
    """A retracted name must not come back on a re-emission, and a consumer that
    still greps for it must find nothing rather than a plausible number."""
    if not _ch7_caches():
        pytest.skip("no Ch7 caches built")
    found = [f"{p.name}:{k}" for p in _ch7_caches()
             for k in np.load(p, allow_pickle=True).files if k in RETIRED_KEY_NAMES]
    assert not found, ("retired key names are back in these caches (R4.33): "
                       + ", ".join(found))


def test_the_dropout_cache_compares_like_with_like():
    """The specific defect R4.33 was raised on: this cache's headline ratio divided
    a bounding SPAN by a PATH LENGTH. Both operands still ship -- the retracted number
    stays auditable -- but the LIKE-FOR-LIKE statistic must ship beside them and the key
    names must say which is which, so the two cannot be swapped again.

    The decisive one is PATH over PATH (a frozen receiver reads below 1 and a closed
    loop cannot disguise it); the same-kind EXTENT ratio is the confirmation."""
    p = DATA_DIR / "07_gvio_dropout.npz"
    if not p.exists():
        pytest.skip("07_gvio_dropout not built")
    z = np.load(p, allow_pickle=True)
    defs = str(z["definitions"])
    for k in ("fix_span_over_truth_path", "fix_span_over_truth_span",
              "fix_path_over_truth_path", "truth_path_at_fix_times_m",
              "truth_path_rate_inflation_x", "truth_span_over_fix_window_m",
              "truth_disp_from_first_m"):
        assert k in z.files, k
    # the mixed-kind one must declare its mixing IN THE ARTIFACT -- that declaration is
    # the only condition under which a mixed-kind ratio may ship at all
    assert "MIXED-KIND" in defs.upper()
    assert "NOT TRACKING QUALITY" in defs.upper()
    # the two ratios must actually disagree, which is the whole point: reading the wrong
    # one flips the conclusion about whether the receiver kept tracking
    assert float(z["fix_span_over_truth_path"]) < 1.0 < float(
        z["fix_span_over_truth_span"])
    # a path-over-path comparison is only honest if one rate was used on both sides
    assert abs(float(z["truth_path_rate_inflation_x"]) - 1.0) < 0.05


def test_the_zoo_ships_a_mahalanobis_d_that_brackets_its_own_ratio():
    """`err/sigma_major` is a LOWER BOUND on the Mahalanobis distance, so it convicts a
    rung and can never acquit one (Kalman's covariance-ellipse-containment ruling). The
    bound is only tight when the error lies along the major axis, and on this segment
    the kinematic bicycle shows how loose it gets: ratio 1.55, actual d 3.56.

    Gated as the sandwich err/sigma_major <= d <= err/sigma_minor, which is the
    algebraic fact the whole ruling rests on -- if a future refactor ever computes d
    from a scalar sigma, this fails."""
    for suffix in ("", "_fast"):
        p = DATA_DIR / f"07_classical_zoo{suffix}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        tags = sorted(k[: -len("__final_mahalanobis_d")] for k in z.files
                      if k.endswith("__final_mahalanobis_d"))
        assert tags, f"{p.name} carries no Mahalanobis key"
        for tag in tags:
            d = float(z[f"{tag}__final_mahalanobis_d"])
            lo = float(z[f"{tag}__err_over_sigma"])
            hi = float(z[f"{tag}__final_err_m"]) / float(z[f"{tag}__sigma_minor_m"][-1])
            assert lo - 1e-9 <= d <= hi + 1e-9, (p.name, tag, lo, d, hi)
            # and the per-sample series must be the thing the scalar came from
            assert np.isclose(float(z[f"{tag}__mahalanobis_d"][-1]), d)


def test_a_ratio_with_a_structural_bound_actually_respects_it():
    """`still_directionality` is |mean of vectors| / mean of magnitudes, which the
    triangle inequality puts in [0, 1]. It used to divide that mean by a MEDIAN, and
    the mismatch was not theoretical: the fast cache shipped 1.194, a "fraction of the
    motion that persists" larger than all of it.

    A bound that a quantity has BY CONSTRUCTION is the cheapest possible gate, because
    violating it proves an estimator mismatch without needing to know the right answer."""
    for suffix in ("", "_fast"):
        p = DATA_DIR / f"07_window_autocorr{suffix}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        if "still_directionality" not in z.files:
            continue
        d = float(z["still_directionality"])
        assert 0.0 <= d <= 1.0, (p.name, d)


def test_a_time_series_statistic_never_crosses_a_concatenation_seam():
    """The scored arrays are CONCATENATED OVER TRACKS, so array order is not time order.
    A first version of the still-drift direction keys took array order on faith, paired
    the last window of one track with the first of another, and `unwrap`ped the
    direction across that join -- reporting a 359 deg arc, a perfect full-circle closure
    that existed only in the concatenation. The two real stands sweep about 180 deg each.

    Gated three ways, because the artifact looked like a finding: the arc cannot exceed
    a full turn plus slack, the stand count must be published, and the pooled ratio must
    ship the per-stand values it pools (it sits BELOW both of them, being a
    population-mixing artifact rather than a measurement of either stand)."""
    for suffix in ("", "_fast"):
        p = DATA_DIR / f"07_window_autocorr{suffix}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        if "still_dir_arc_deg" not in z.files:
            continue
        assert float(z["still_dir_arc_deg"]) <= 360.0, float(z["still_dir_arc_deg"])
        assert int(z["still_n_stands"]) >= 1
        per = np.asarray(z["still_per_stand_directionality"], float)
        assert per.size == int(z["still_n_stands"]), (per, int(z["still_n_stands"]))
        assert np.all((per >= 0.0) & (per <= 1.0)), per
        # the effective count must be reported and must not pretend to be the raw one
        assert float(z["still_n_eff"]) <= float(z["still_n_windows"])


def test_a_directional_statistic_is_reported_per_segment_never_only_pooled():
    """A VECTOR MEAN DOES NOT POOL, and unlike a variance it is not even conservative:
    ||mean(A u B)|| can fall BELOW both ||mean(A)|| and ||mean(B)|| when the two mean
    directions partly oppose. That is precisely how a pooled still-drift directionality
    of 0.0595 came out of two stands measuring 0.765 and 0.220 -- a number describing
    neither, and the most flattering in the set.

    So every directional quantity ships PER SEGMENT with the n and duration that size
    it, and a consumer that finds only a pooled scalar is being handed an artifact."""
    for suffix in ("", "_fast"):
        p = DATA_DIR / f"07_window_autocorr{suffix}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        if "still_per_stand_directionality" not in z.files:
            continue
        k = int(z["still_n_stands"])
        for key in ("still_per_stand_directionality", "still_per_stand_lag1_cos",
                    "still_per_stand_arc_deg", "still_per_stand_n",
                    "still_per_stand_seconds"):
            assert key in z.files, key
            assert np.asarray(z[key]).size == k, (key, np.asarray(z[key]).size, k)
        # the pooled value must not be quoted as if it summarised the parts: assert the
        # non-conservatism is VISIBLE rather than hidden behind a single scalar
        per = np.asarray(z["still_per_stand_directionality"], float)
        if k > 1:
            assert np.asarray(z["still_per_stand_n"], float).min() > 0
            # a pooled directional mean below every part is legal and is exactly why the
            # per-stand array is mandatory -- record the relationship, do not forbid it
            assert float(z["still_directionality"]) <= per.max() + 1e-9


def test_an_error_against_a_sigma_is_never_a_norm_over_a_norm():
    """ONE defect, three files, three people (sensor-fusion-expert's synthesis):
    `err/sigma_major` in the zoo, `|e|/||sigma||` in the regime keys, and a
    difference-of-magnitudes in a reviewer's pair argument are all the same mistake --
    COLLAPSE THE COVARIANCE TO ONE NUMBER, THEN COMPARE IT WITH AN ERROR. Every version
    discards the direction, so every version yields a BOUND rather than a distance:
    it can convict and never acquit, and it understates whenever the error concentrates
    on the thin axis.

    The rule: a key pairing an error with a sigma is computed PER AXIS (equivalently, as
    a full Mahalanobis distance), never norm over norm. Checked two ways -- by
    recomputing from the component arrays where they ship, which catches a silent
    regression exactly, and by requiring a per-axis twin beside any surviving bound."""
    p = DATA_DIR / "07_window_autocorr.npz"
    if not p.exists():
        pytest.skip("07_window_autocorr not built")
    z = np.load(p, allow_pickle=True)
    need = ("pred_disp_m", "true_disp_m", "sigma_m", "true_speed_ms")
    if not all(k in z.files for k in need):
        pytest.skip("component arrays absent")
    e = np.asarray(z["pred_disp_m"], float) - np.asarray(z["true_disp_m"], float)
    sig = np.asarray(z["sigma_m"], float)
    nsq = (e ** 2 / np.maximum(sig, 1e-12) ** 2).sum(axis=1)      # per-axis, 2 dof
    # NOTE (sensor-fusion-expert): an "and it must NOT equal the norm-over-norm value"
    # clause was removed rather than kept. It FALSE-POSITIVES on correct code whenever the
    # covariance is ISOTROPIC, where the two formulas genuinely coincide -- exactly the
    # zoo's constant-velocity and Gauss-Markov rungs at eccentricity 1.00 and 1.01. The
    # positive equality check is sufficient on its own: the wrong formula cannot satisfy
    # it except in the degenerate case where there is nothing to catch.
    from sim.metrics import STILL_SPEED_MS
    still = np.asarray(z["true_speed_ms"], float) < STILL_SPEED_MS
    for key, mask in (("nsq_over_dof_still", still), ("nsq_over_dof_moving", ~still)):
        if key not in z.files:
            continue
        assert np.isclose(float(z[key]), nsq[mask].mean() / 2.0, rtol=1e-6), key
    for key, mask in (("err_over_sigma_still_p50", still),
                      ("err_over_sigma_moving_p50", ~still)):
        if key not in z.files:
            continue
        got = float(z[key])
        assert np.isclose(got, float(np.median(np.sqrt(nsq[mask]))), rtol=1e-6), key
    # the pooled factor must be a genuine partition of its parts -- the conservation
    # identity that caught the original defect by arithmetic alone, now mechanical
    if all(k in z.files for k in ("overconfidence_factor", "nsq_over_dof_still",
                                  "nsq_over_dof_moving")):
        n_s, n_m = int(still.sum()), int((~still).sum())
        pooled = (n_s * float(z["nsq_over_dof_still"])
                  + n_m * float(z["nsq_over_dof_moving"])) / (n_s + n_m)
        assert np.isclose(pooled, float(z["overconfidence_factor"]), rtol=1e-6)


def test_a_surviving_sigma_bound_ships_a_per_axis_twin():
    """A collapsed bound may still ship -- the zoo keeps `err_over_sigma` because
    consumers read it -- but never ALONE, because alone it will be read as a distance.
    Every cache publishing one must publish the per-axis quantity beside it."""
    for p in sorted(DATA_DIR.glob("07_*.npz")):
        z = np.load(p, allow_pickle=True)
        bounds = [k for k in z.files if k.endswith("__err_over_sigma")]
        for b in bounds:
            twin = b.replace("__err_over_sigma", "__final_mahalanobis_d")
            assert twin in z.files, (p.name, b, "no per-axis twin")


def test_a_position_derived_angle_ships_its_undefined_mask():
    """A bearing needs displacement, so heading change is undefined below the
    still threshold. Recording 0 there fabricates "went straight" out of a
    standstill; pooling the noise printed a P90 of 92 deg/s for walking."""
    p = DATA_DIR / "07_speed_distribution.npz"
    if not p.exists():
        pytest.skip("07_speed_distribution not built")
    z = np.load(p, allow_pickle=True)
    if "heading_change_deg" not in z.files:
        pytest.skip("this cache carries no position-derived angle")
    assert "moving_mask" in z.files and "walking_mask" in z.files
    head = z["heading_change_deg"]
    moving = z["moving_mask"]
    assert moving.shape == head.shape
    # the headline percentiles must be the masked ones, and masking must MATTER
    walking_p90 = float(z["abs_heading_change_walking_p90"])
    pooled_p90 = float(np.percentile(np.abs(head[np.isfinite(head)]), 90))
    assert walking_p90 < pooled_p90, (walking_p90, pooled_p90)


# ==========================================================================
# R4.18: is every committed cache REGENERABLE TODAY?
# ==========================================================================
def _span_missing(stem, z):
    """True when a loaded cache has no textual span, using EMIT-TIME semantics.

    `require_span` type-checks `str`/`np.str_`, and a 0-d '<U' array loaded back from
    an npz is NEITHER -- so calling it on on-disk arrays reports EVERY cache as
    failing (117 of them on this corpus). That is a fact about the loader, not about
    the caches, and it is exactly the kind of instrument error that a count wildly at
    odds with the expected one should make you suspect.
    """
    from sim import cache as _sc
    A = {k: (str(z[k]) if z[k].ndim == 0 and z[k].dtype.kind in "US" else z[k])
         for k in z.files}
    try:
        _sc.require_span(stem, A)
        return False
    except ValueError:
        return True


#: Caches committed BEFORE R4.18 existed, which therefore carry no `span`. Every one
#: is Ch1-Ch6; from Ch7 on, the rule was in force and every cache complies. The
#: boundary is the rule's introduction, not a quality difference between chapters.
#:
#: THEY ARE NOT REGENERABLE TODAY, AND THAT IS THE POINT OF THIS LIST. `sim.cache.cache`
#: calls `require_span` only when it WRITES; a cache whose file exists is returned
#: unread. So these pass every day by existing, and the moment one is deleted its
#: emitter REFUSES to recreate it. Verified directly: deleting
#: `02_gyro_stillness_fast.npz` and re-running its emitter raises the R4.18 ValueError
#: and writes nothing.
#:
#: The list is DEBT, recorded so it is measurable and cannot grow. Each entry clears
#: when its emitter gains a span naming its population -- which has to be WRITTEN, not
#: generated: a span is a claim about which samples were included, and a
#: machine-invented one would satisfy the gate while telling the reader nothing.
CACHES_WITHOUT_SPAN_PRE_R418 = set(json.loads(
    (Path(__file__).parent / "cache_span_debt.json").read_text()))


def test_no_new_cache_ships_without_a_span():
    """A cache that has never been recomputed has never actually passed its gates."""
    import numpy as _np
    missing = set()
    for p in sorted(DATA_DIR.glob("*.npz")):
        with _np.load(p, allow_pickle=True) as z:
            if _span_missing(p.stem, z):
                missing.add(p.stem)
    new = missing - CACHES_WITHOUT_SPAN_PRE_R418
    assert not new, (
        f"{len(new)} cache(s) ship with no textual `span`, and they are not on the "
        f"pre-R4.18 debt list: {sorted(new)}. R4.18 requires a span naming the "
        f"POPULATION the cache was computed over; a duration is not a span. Add one "
        f"to the emitter -- it must be written, not generated.")


def test_the_span_debt_list_has_no_stale_entries():
    """SELF-CLEARING. An entry that no longer lacks a span must be pruned, or the list
    becomes a permanently disabled gate -- the failure mode of every allowlist here."""
    import numpy as _np
    missing = set()
    for p in sorted(DATA_DIR.glob("*.npz")):
        with _np.load(p, allow_pickle=True) as z:
            if _span_missing(p.stem, z):
                missing.add(p.stem)
    stale = CACHES_WITHOUT_SPAN_PRE_R418 - missing
    assert not stale, (
        f"{len(stale)} cache(s) on the pre-R4.18 debt list now HAVE a span and must "
        f"be removed from book/code/tests/cache_span_debt.json: {sorted(stale)}")


def test_require_span_demands_the_exact_key():
    """Tightened 2026-08-26 (Ivy's find): the gate used to accept ANY str-valued
    key whose name contained "span" or "clip", so a time-range key of that shape
    false-passed while naming no population. The pre-check that made tightening
    safe is `book/code/span_precheck.py`: 173/173 live caches carry an exact
    `span`; the two TUM-VI exceptions write theirs in the producer.

    Every case below PASSED the old gate (or was never exercised by it), so each
    is a forced-failure proof of the tightened one."""
    from sim import cache as _sc
    import numpy as _np
    import pytest as _pt

    # the pass cases: exact key, str or np.str_ (what np.savez round-trips produce
    # at EMIT time -- emitters pass python str)
    _sc.require_span("ok", {"span": "ULISS 6 tracks, truth clipped to the inertial record"})
    _sc.require_span("ok", {"span": _np.str_("synthetic, 60 s at 100 Hz")})

    # the decoys, each of which the OLD substring gate accepted
    for decoy in ("clip", "clip_window", "span_s", "time_span", "my_span_note",
                  "SPAN_DESCRIPTION"):
        with _pt.raises(ValueError, match="no textual `span` field"):
            _sc.require_span("decoy", {decoy: "the first 3663 s of the walking log"})

    # a non-str exact key still fails (a bare duration is not a span, R4.18)
    with _pt.raises(ValueError):
        _sc.require_span("decoy", {"span": 3663.0})
    # ... and neither is a 0-d numpy array of text -- emit a python str
    with _pt.raises(ValueError):
        _sc.require_span("decoy", {"span": _np.array("60 s at 100 Hz")})

    # the error must POINT at the near-miss keys so the fix is obvious
    try:
        _sc.require_span("decoy", {"clip_window": "first hour", "x": _np.zeros(3)})
    except ValueError as e:
        assert "clip_window" in str(e), str(e)
    else:
        raise AssertionError("require_span accepted a clip-shaped decoy")


# ==========================================================================
# The WMM epoch class: no emitter may read a date-dependent field at "today"
# ==========================================================================
#: WMM entry points whose `date=None` resolves to TODAY. A committed number produced
#: by one of these without an explicit date is not reproducible: the World Magnetic
#: Model drifts, so the artifact changes on a calendar boundary with no code change.
#: That is how `01_mag_calibration_table.csv` drifted twice in one day (CH13-R5a).
WMM_NEEDS_EXPLICIT_DATE = {"seattle_field", "field_at", "decimal_year"}

#: `berlin_field` is EXEMPT and the exemption is a fact about the source, not a
#: courtesy: its default is `BROAD_EPOCH_DECIMAL_YEAR = 2021.35`, a pinned constant,
#: because BROAD was recorded then. Calling it with no date is CORRECT.
WMM_PINNED_DEFAULT = {"berlin_field"}


def _wmm_calls_without_a_date(path: Path):
    """Every call to a date-defaulting WMM entry point that passes no `date=`.

    AST, NOT REGEX, and the difference is not stylistic: a regex over lines reported
    NINE offenders on this corpus and the true answer is ZERO. Five were mentions
    inside docstrings, one was a nested `float(lat)` closing the argument list early,
    and three were `berlin_field`, whose default is pinned. A checker that cannot
    tell a docstring from a call will be overridden the first time it cries wolf.
    """
    import ast
    tree = ast.parse(path.read_text())
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", None)
        if name in WMM_PINNED_DEFAULT or name not in WMM_NEEDS_EXPLICIT_DATE:
            continue
        if any(k.arg == "date" for k in node.keywords):
            continue
        # field_at(lat, lon, alt, date) may pass it positionally
        if name == "field_at" and len(node.args) >= 4:
            continue
        out.append((name, node.lineno))
    return out


def test_no_emitter_reads_the_magnetic_field_at_today():
    """A published number that moves with the calendar is not reproducible, and it
    moves silently: no code changed, so nothing looks wrong."""
    offenders = []
    for p in sorted(list(CODE_DIR.glob("*.py")) + list(CODE_DIR.glob("ch*/*.py"))):
        if p.name == "wmm.py":
            continue
        for name, line in _wmm_calls_without_a_date(p):
            offenders.append(f"{p.relative_to(CODE_DIR)}:{line} {name}()")
    assert not offenders, (
        "these call a date-defaulting WMM entry point with no explicit date, so the "
        f"artifact they produce drifts with the calendar: {offenders}. Pass an "
        "explicit pinned epoch, as 01_mag_calibration.py does (WMM_EPOCH).")


def test_the_wmm_date_check_can_actually_fire(tmp_path):
    """DETECTION ARM. A checker that has only seen compliant code cannot tell a
    working check from a disabled one -- and this one replaced a regex that reported
    nine false offenders, so its credibility is the whole point."""
    good = tmp_path / "good.py"
    good.write_text("from sim.wmm import seattle_field\n"
                    "'''a docstring mentioning seattle_field() must not fire'''\n"
                    "f = seattle_field(date=2026.5)\n"
                    "g = berlin_field()\n")
    assert _wmm_calls_without_a_date(good) == []
    bad = tmp_path / "bad.py"
    bad.write_text("from sim.wmm import seattle_field\nf = seattle_field()\n")
    assert [n for n, _ in _wmm_calls_without_a_date(bad)] == ["seattle_field"]


# ==========================================================================
# The ARM-CLOBBER class: a smoke run must never overwrite a canonical table
# ==========================================================================
#: Caches are arm-suffixed by convention (`X.npz` full, `X_fast.npz` smoke), but the CSV
#: tables written beside them were not, so BOTH arms wrote the SAME filename and
#: whichever ran last won. Measured 2026-08-26 by hashing every Ch1 emitter's output on
#: both arms against what shipped: THREE OF FOUR committed tables were byte-identical to
#: their FAST output, including the one feeding `tab:noise-budget`, a table whose own
#: caption calls it "the chapter's product". It is also the real story behind
#: "01_mag_calibration_table.csv drifted twice in one day" -- the drift was an ARM.
_CSV_PATH_LITERAL = re.compile(r"""/\s*["'][^"']*\.csv["']""")


def _unguarded_csv_writes(path: Path):
    """A `.csv` filename joined onto a directory as a bare literal, i.e. NOT routed
    through `sim.cache.csv_name()`, which is the single place the arm rule lives."""
    out = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        code = line.split("#")[0]
        if "csv_name(" in code:
            continue
        if _CSV_PATH_LITERAL.search(code):
            out.append((i, line.strip()))
    return out


def test_no_emitter_writes_an_arm_ambiguous_csv():
    offenders = {}
    for f in sorted(CODE_DIR.glob("*.py")) + sorted((CODE_DIR.parent / "figures").glob("*.py")):
        hits = _unguarded_csv_writes(f)
        if hits:
            offenders[f.name] = hits
    assert not offenders, (
        "these write a CSV under a bare literal filename, so the FAST and FULL arms "
        "share one file and the last run wins:\n"
        + "\n".join(f"  {k}:{v}" for k, v in offenders.items())
        + "\nRoute it through sim.cache.csv_name(), which defaults to NVMT_FAST.")


def test_csv_name_suffixes_only_on_the_fast_arm():
    """The rule itself, so the gate above cannot pass against a broken helper."""
    from sim.cache import csv_name
    assert csv_name("01_noise_budget_table.csv", fast=False) == "01_noise_budget_table.csv"
    assert csv_name("01_noise_budget_table.csv", fast=True) == "01_noise_budget_table_fast.csv"
    assert csv_name("noext", fast=True) == "noext_fast"


# ==========================================================================
# R4.18 EXIT: the debt is paid except for NAMED, DOCUMENTED exceptions
# ==========================================================================
#: The span wave took the debt from 109 to 2. What remains is not "not done yet": it is
#: two caches whose raw source is a 5.1 GB archive, recorded with name, URL, size, reason
#: and the condition that discharges them. `BOOK_REFRESH_DATA=1` tolerates ONLY entries
#: that appear here -- a silent skip is exactly what R4.18 exists to prevent.
_EXCEPTIONS = json.loads((Path(__file__).parent / "cache_span_exceptions.json").read_text())


def test_every_remaining_span_debt_is_a_documented_exception():
    debt = set(json.loads((Path(__file__).parent / "cache_span_debt.json").read_text()))
    documented = {e["cache"] for e in _EXCEPTIONS}
    undocumented = debt - documented
    assert not undocumented, (
        f"{len(undocumented)} cache(s) still lack a span and are NOT documented "
        f"exceptions: {sorted(undocumented)}. Either discharge them by re-emitting, or "
        f"add an entry to cache_span_exceptions.json with name, source_url, reason and "
        f"the condition that discharges it.")


def test_every_documented_exception_is_actually_justified():
    """An exception list that accepts an empty reason is a disabled gate with extra
    steps. Every field a reader would need to act on has to be present and non-trivial."""
    bad = []
    for e in _EXCEPTIONS:
        for field in ("cache", "producer", "source_url", "reason", "discharges_when", "recorded"):
            if not str(e.get(field, "")).strip():
                bad.append((e.get("cache", "<unnamed>"), f"missing {field}"))
        if len(str(e.get("reason", ""))) < 60:
            bad.append((e.get("cache", "<unnamed>"), "reason too thin to act on"))
        if not str(e.get("source_url", "")).startswith("http"):
            bad.append((e.get("cache", "<unnamed>"), "source_url is not a URL"))
    assert not bad, f"under-documented exceptions: {bad}"


def test_no_exception_outlives_its_debt():
    """SELF-CLEARING, like the debt list itself: an exception for a cache that now has a
    span is stale, and a stale exemption is how a gate quietly stops gating."""
    debt = set(json.loads((Path(__file__).parent / "cache_span_debt.json").read_text()))
    stale = {e["cache"] for e in _EXCEPTIONS} - debt
    assert not stale, (
        f"these caches now carry a span and their exception must be removed from "
        f"cache_span_exceptions.json: {sorted(stale)}")
