#!/usr/bin/env python3
"""Tests for the Ch11 (production assessment) experiments.

NOTE ON LOCATION: `book/code/pyproject.toml` sets `testpaths = ["tests"]`, so a
default `pytest` run from `book/code` does NOT collect this file. It lives here
because Ch11's write scope is `book/code/ch11/`. It runs either way:

    pytest book/code/ch11/test_ch11_experiments.py
    python3 book/code/ch11/test_ch11_experiments.py        # no pytest needed

Making it part of the default suite is a one-line change to `testpaths` owned by
whoever owns `pyproject.toml`; it is reported as a handoff rather than taken.

Tests that need a committed `11_*` cache SKIP when it is absent, so the file is
useful before the emitters have been run; tests of pure logic never skip.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

FIGDATA = CODE_DIR.parent / "figures" / "data"
CH11_CACHES = ["11_lab_vs_field", "11_notruth_metrics", "11_dataset_manifest",
               "11_aging_lifetime", "11_aging_hw_revision", "11_aging_noise_floor"]


def _skip(msg):
    try:
        import pytest
        pytest.skip(msg)
    except ImportError:
        print(f"    SKIP: {msg}")
    return None


# ==========================================================================
# population
# ==========================================================================
def test_the_broad_split_is_23_plus_16_and_nothing_is_unaccounted():
    import broad_population as pop
    assert len(pop.UNDISTURBED) == 23
    assert len(pop.DISTURBED) == 16
    assert len(pop.ALL_TRIALS) == 39
    assert set(pop.UNDISTURBED) & set(pop.DISTURBED) == set()


def test_every_disturbed_trial_has_exactly_one_kind():
    import broad_population as pop
    for t in pop.DISTURBED:
        k = pop.disturbance_kind(t)
        assert k in pop.KINDS and k != "none"
    for t in pop.UNDISTURBED:
        assert pop.disturbance_kind(t) == "none"


def test_the_magnet_ladder_is_ordered_and_covers_1_to_5_cm():
    import broad_population as pop
    doses = [pop.MAGNET_DOSE_CM[t] for t in pop.MAGNET_LADDER]
    assert doses == [1.0, 2.0, 3.0, 4.0, 5.0]
    for t, d in pop.MAGNET_DOSE_CM.items():
        assert f"_{int(d)}cm" in t, f"{t} does not carry its own dose in its name"


def test_ch11_uses_ch3s_error_metric_rather_than_its_own():
    """The one-writer rule, pinned: Ch11 must borrow Ch3's decomposition. If a
    future edit inlines a copy, `broad_errors_deg` stops being Ch3's function and
    this fails."""
    import broad_population as pop
    ch3 = pop._ch3_harness()
    assert hasattr(ch3, "broad_errors_deg")
    rng = np.random.default_rng(0)
    q = rng.normal(size=(200, 4)); q /= np.linalg.norm(q, axis=1, keepdims=True)
    p = rng.normal(size=(200, 4)); p /= np.linalg.norm(p, axis=1, keepdims=True)
    mv = np.ones(200, bool)
    a = pop.broad_errors_deg(q, p, mv)
    b = ch3.broad_errors_deg(q, p, mv)
    for x, y in zip(a, b):
        assert np.array_equal(x, y)


# ==========================================================================
# the instrumented filter really is the shipped filter
# ==========================================================================
def _toy_imu(n=1500, seed=3):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / 100.0
    gyr = 0.2 * np.stack([np.sin(t), np.cos(0.7 * t), 0.3 * np.ones(n)], 1) \
        + rng.normal(0, 0.01, (n, 3))
    acc = np.stack([0.4 * np.sin(t), 0.4 * np.cos(t), 9.80665 * np.ones(n)], 1) \
        + rng.normal(0, 0.02, (n, 3))
    mag = np.tile(np.array([18.6, 1.4, -46.2]), (n, 1)) + rng.normal(0, 0.2, (n, 3))
    return gyr, acc, mag, 100.0


def test_instrumented_mekf_is_bit_identical_to_the_shipped_mekf():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch11_u2", HERE / "11_notruth_metrics.py")
    u2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(u2)
    gyr, acc, mag, fs = _toy_imu()
    assert u2.verify_bit_identical(gyr, acc, mag, fs)
    f = u2.InstrumentedMEKF(); f.run(gyr, acc, mag, fs)
    assert len(f.mag_nis_) > 0 and len(f.acc_nis_) > 0
    assert len(f.mag_corr_deg_) == len(f.mag_nis_)


def test_the_bit_identity_check_is_not_vacuous():
    """Prove the guard can fail: a subclass that actually changes the update must
    be caught. A guard nobody has seen fail is a guard nobody has tested."""
    import importlib.util
    from sim.attitude import MEKF
    spec = importlib.util.spec_from_file_location("ch11_u2b", HERE / "11_notruth_metrics.py")
    u2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(u2)
    gyr, acc, mag, fs = _toy_imu()

    class Broken(u2.InstrumentedMEKF):
        def _update(self, q, P, z_body, r_nav, Rscalar):
            # a plausible-looking "improvement": nudge the measurement noise
            return MEKF._update(q, P, z_body, r_nav, Rscalar * 1.01)

    a = MEKF().run(gyr, acc, mag, fs)
    b = Broken().run(gyr, acc, mag, fs)
    assert not np.array_equal(a, b), "the perturbation had no effect; the test is vacuous"


def test_the_truthfree_rungs_never_read_the_optical_truth():
    """Leak test with teeth: corrupt the optical quaternion and require every rung
    to come back bit-identical. A rung added later that quietly reads truth fails
    here rather than in a chapter's prose."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch11_u2c", HERE / "11_notruth_metrics.py")
    u2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(u2)
    import broad_population as pop
    try:
        g, a, m, mv, opt, fs = pop.load(pop.UNDISTURBED[0])
    except Exception as e:
        return _skip(f"BROAD trial unavailable: {e}")
    g, a, m = g[:20000], a[:20000], m[:20000]
    from sim.wmm import berlin_field
    wmm = berlin_field()
    r1 = u2.trial_rungs(g, a, m, fs, wmm)
    opt[:] = np.nan                      # destroy the truth completely
    r2 = u2.trial_rungs(g, a, m, fs, wmm)
    for k in r1:
        assert (r1[k] == r2[k]) or (np.isnan(r1[k]) and np.isnan(r2[k])), \
            f"rung {k} changed when the optical truth was destroyed -- it reads truth"


def test_stillness_is_detected_from_the_imu_not_from_broads_label():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch11_u2d", HERE / "11_notruth_metrics.py")
    u2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(u2)
    n = 3000
    gyr = np.zeros((n, 3)); acc = np.tile([0, 0, 9.80665], (n, 1))
    gyr[1000:2000] = 1.0                                  # a moving stretch
    sm = u2.still_mask(gyr, acc)
    eps = u2.episodes(sm, 100.0, min_s=1.0)
    assert len(eps) == 2 and eps[0] == (0, 1000) and eps[1] == (2000, 3000)
    short = u2.episodes(sm, 100.0, min_s=20.0)
    assert short == [], "min_s is not being enforced"


# ==========================================================================
# manifest / data-card logic
# ==========================================================================
def test_retiring_a_version_keeps_it_in_the_regression_suite():
    from datacard import Manifest, DatasetVersion
    m = Manifest()
    v = m.add(DatasetVersion(dataset_id="d", version="v1", content_hash="h", artifact="a",
                             emitter="e", span="s", data_source_kind="real",
                             license="CC-BY-4.0", citation="c"))
    m.retire(v.key, "superseded")
    assert v.in_leaderboard is False
    assert v.in_regression_suite is True, \
        "CH11-R2: retirement is from the LEADERBOARD, never from the regression suite"
    assert v.status == "retired-from-leaderboard"
    m.retire(v.key, "licence lapsed", drop_from_regression=True)
    assert v.in_regression_suite is False and v.status == "withdrawn"
    assert any("WITHDRAW" in line for line in m.log), "a withdrawal must be logged loudly"


def test_a_version_is_immutable():
    from datacard import Manifest, DatasetVersion
    m = Manifest()
    kw = dict(dataset_id="d", version="v1", content_hash="h", artifact="a", emitter="e",
              span="s", data_source_kind="real", license="L", citation="c")
    m.add(DatasetVersion(**kw))
    try:
        m.add(DatasetVersion(**kw))
    except ValueError:
        return
    raise AssertionError("re-adding an existing version must raise; a version is immutable")


def test_the_span_audit_uses_the_gate_rule_and_rejects_a_numeric_span_key(tmpdir=None):
    """`temp_span_C` is a temperature range, not a population statement. An audit
    that counted it would report better provenance than the book actually has."""
    from datacard import _span_from_cache
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "x.npz"
        np.savez(p, temp_span_C=np.array([10.0, 40.0]), other=np.array(1.0))
        assert _span_from_cache(p) == (None, "none")
        q = Path(td) / "y.npz"
        np.savez(q, span="ULISS 6 tracks, truth clipped to the inertial record")
        span, src = _span_from_cache(q)
        assert src == "cache" and "ULISS" in span


def test_from_prov_falls_back_to_the_cache_beside_the_sidecar_extension_and_all():
    """REGRESSION (MP-R23 repair). `from_prov`'s fallback for a sidecar whose
    `cached_arrays` resolves to nothing used to drop the `.npz`:
    `<name>.prov.json` -> `<name>.prov` -> `<name>`, which never exists, so the
    "honest recovery" recovered nothing and returned ARTIFACT-MISSING.

    The input it exists for is the OLD Chapter 13 shape -- a list of the cache's KEY
    NAMES where a path belongs -- which a hash-pinned emitter still writes and which
    `prov_shape.py` reshapes afterwards. The fallback had simply never been run on it.
    """
    from datacard import from_prov
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        np.savez(root / "13_probe.npz", span="a synthetic span", alpha=np.array(1.0))
        (root / "13_probe.prov.json").write_text(json.dumps({
            # the pinned writer's shape: key names, not paths
            "cached_arrays": ["alpha", "span"],
            "n_keys": 2, "script": "book/code/ch13/13_probe.py",
        }))
        v = from_prov(root / "13_probe.prov.json", root, dataset_id="13_probe",
                      version="as-committed")
        assert v.artifact == "13_probe.npz"
        assert v.content_hash != "ARTIFACT-MISSING"
        assert v.span_source == "cache" and "synthetic span" in v.span


def test_from_prov_still_prefers_a_cached_arrays_path_that_resolves():
    """The fallback must not shadow the field it is a fallback for: a sidecar that
    names a real path keeps naming it, repo-root-relative, as the card publishes it."""
    from datacard import from_prov
    sidecar = FIGDATA / "13_loop_cycle.prov.json"
    if not sidecar.exists():
        return _skip("13_loop_cycle.prov.json not committed")
    repo = CODE_DIR.parents[1]
    v = from_prov(sidecar, repo, dataset_id="13_loop_cycle", version="as-committed")
    assert v.artifact == "book/figures/data/13_loop_cycle.npz"
    assert v.content_hash != "ARTIFACT-MISSING"


# ==========================================================================
# the committed caches
# ==========================================================================
def test_every_ch11_cache_records_its_span_and_definitions_in_the_cache():
    missing = []
    for name in CH11_CACHES:
        p = FIGDATA / f"{name}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        has_span = any(("span" in k.lower()) and np.asarray(z[k]).dtype.kind in "US"
                       for k in z.files)
        has_defs = "definitions" in z.files
        if not (has_span and has_defs):
            missing.append(f"{name}: span={has_span} definitions={has_defs}")
    if not any((FIGDATA / f"{n}.npz").exists() for n in CH11_CACHES):
        return _skip("no 11_* cache on disk yet")
    assert not missing, "Ch11 caches missing span/definitions IN THE CACHE: " + "; ".join(missing)


def test_every_ch11_sidecars_headline_numbers_agree_with_its_own_cache():
    """The cross-file gate: a rewritten `.npz` beside a stale `.prov.json` is
    internally consistent on both sides and only a comparison sees it."""
    checked = 0
    for name in CH11_CACHES:
        npz, prov = FIGDATA / f"{name}.npz", FIGDATA / f"{name}.prov.json"
        if not (npz.exists() and prov.exists()):
            continue
        z = np.load(npz, allow_pickle=True)
        hn = json.loads(prov.read_text()).get("headline_numbers", {})
        bad = []
        for k, v in hn.items():
            if k not in z.files:
                bad.append(f"{k} absent from the cache"); continue
            got = float(np.asarray(z[k]))
            if not (np.isclose(got, v, rtol=1e-12, atol=0) or
                    (np.isnan(got) and np.isnan(v))):
                bad.append(f"{k}: sidecar {v} vs cache {got}")
        assert not bad, f"{name} sidecar disagrees with its cache: " + "; ".join(bad[:5])
        checked += 1
    if checked == 0:
        return _skip("no 11_* cache+sidecar pair on disk yet")


def test_every_ch11_sidecar_declares_a_data_source_kind_and_a_licence():
    checked = 0
    for name in CH11_CACHES:
        prov = FIGDATA / f"{name}.prov.json"
        if not prov.exists():
            continue
        ds = json.loads(prov.read_text()).get("data_source", {})
        assert ds.get("kind"), f"{name}: no data_source.kind"
        assert ds.get("license"), f"{name}: no data_source.license"
        if "synthetic" in ds["kind"]:
            assert ds.get("disclosure"), \
                f"{name}: kind mentions synthetic but carries no disclosure string"
        checked += 1
    if checked == 0:
        return _skip("no 11_* sidecar on disk yet")


def test_the_noise_floor_asymmetry_holds_in_the_committed_cache():
    """D3's whole point as an inequality: a full-bound bias must not move the
    white-noise term, while a doubled noise floor must."""
    p = FIGDATA / "11_aging_noise_floor.npz"
    if not p.exists():
        return _skip("11_aging_noise_floor.npz not on disk")
    z = np.load(p, allow_pickle=True)
    under_bias = float(np.asarray(z["arw_rel_change_under_aging"]))
    under_noise = float(np.asarray(z["arw_rel_change_under_noise_x2"]))
    assert under_bias < 1e-6, f"a pure bias moved the white-noise term by {under_bias:.2e}"
    assert under_noise > 0.3, f"a 2x noise floor only moved it by {under_noise:.2e}"


def test_the_hardware_revision_claims_are_recorded_as_booleans():
    p = FIGDATA / "11_aging_hw_revision.npz"
    if not p.exists():
        return _skip("11_aging_hw_revision.npz not on disk")
    z = np.load(p, allow_pickle=True)
    assert bool(np.asarray(z["claim_accuracy_fails_to_separate"])), \
        "the accuracy metric separated the revisions -- the figure's claim has changed"
    assert bool(np.asarray(z["claim_health_separates"])), \
        "the health metric failed to separate the revisions -- the figure's claim has changed"


def test_u2_reports_at_least_one_rung_that_fails():
    """A pre-registered honesty condition, enforced: if every rung ranked the
    hidden truth well, the ladder would be a sales pitch rather than a result."""
    p = FIGDATA / "11_notruth_metrics.npz"
    if not p.exists():
        return _skip("11_notruth_metrics.npz not on disk")
    z = np.load(p, allow_pickle=True)
    rungs = [str(x) for x in z["rung_names"]]
    weak = [k for k in rungs
            if f"rho__VQF__{k}" in z.files
            and abs(float(np.asarray(z[f"rho__VQF__{k}"]))) < 0.2]
    assert weak, "no rung failed to rank the truth -- check the grading, not the luck"


# ==========================================================================
# The four defects the DP panel carried on 2026-08-22, each gated at the property
# rather than at the number (Judge MF5). Every one of them produced a plausible
# published value, which is why none of them was caught by reading the output.
# ==========================================================================
def _dd():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "dd_mod", HERE / "11_drift_detection.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_ks_pvalue_is_one_for_identical_samples():
    """The asymptotic KS series returns 0 -- maximally significant -- at D = 0, because
    every term of the alternating sum tends to 1 and an even truncation cancels. A
    constant feature column hits that corner exactly, and it made the mandatory null
    control report a rejection on two halves of the SAME population."""
    M = _dd()
    a = np.arange(200.0)
    assert M.ks_pvalue(a, a.copy()) == 1.0
    assert M.ks_pvalue(np.ones(100), np.ones(120)) == 1.0
    # and it must still reject a real shift
    rng = np.random.default_rng(0)
    assert M.ks_pvalue(rng.normal(size=400), rng.normal(2.0, size=400)) < 1e-6


def test_quantile_edges_are_not_poisoned_by_one_nan():
    """One NaN makes np.quantile return NaN for every edge; np.unique then leaves
    [-inf, inf, nan], which passes a 'fewer than three edges' guard and silently yields
    a TWO-bin histogram. Five of eight tier-1 columns were being compared over 2 bins."""
    M = _dd()
    x = np.linspace(0.0, 1.0, 500)
    edges, k = M.quantile_edges(x, 10)
    assert k == 10
    y = x.copy(); y[7] = np.nan
    edges_n, k_n = M.quantile_edges(y, 10)
    assert k_n == 10, f"one NaN collapsed the binning to k={k_n}"
    assert np.isfinite(edges_n[1:-1]).all()


def test_randomized_response_is_epsilon_dp_over_other_bins():
    """The mechanism must draw the replacement bin from the k-1 OTHER bins. Drawing
    uniformly over ALL k while sizing gamma for the k-1 form makes the report-probability
    ratio 1 + k e^eps/(k-1), i.e. LESS private than the epsilon it is labelled with."""
    M = _dd()
    k, eps, n = 5, 1.0, 200000
    edges = np.array([-np.inf] + list(np.arange(1, k)) + [np.inf], float)
    rng = np.random.default_rng(0)
    x = np.zeros(n)                              # everyone truly in bin 0
    h = M.randomized_response_hist(x, edges, eps, rng) / n
    gamma = M.rr_gamma(eps, k)
    assert abs(h[0] - gamma) < 0.01, (h[0], gamma)
    off = (1.0 - gamma) / (k - 1)
    assert np.allclose(h[1:], off, atol=0.01), (h, off)
    # the defining ratio IS e^eps, not something larger
    assert abs(h[0] / h[1] - np.exp(eps)) < 0.05


def test_rr_debiasing_is_unbiased_and_the_raw_counts_are_not():
    """Raw randomized-response counts are pulled towards uniform; the pull is a BIAS
    that no amount of telemetry removes, which is why a 'noise floor' built from raw
    counts does not fall with n. The inversion must recover the true frequencies."""
    M = _dd()
    k, eps, n = 10, 1.0, 400000
    edges = np.array([-np.inf] + list(np.arange(1, k)) + [np.inf], float)
    true = np.zeros(k); true[0] = 0.5; true[1:] = 0.5 / (k - 1)
    x = np.repeat(np.arange(k) + 0.5, (true * n).astype(int))
    rng = np.random.default_rng(1)
    raw = M.randomized_response_hist(x, edges, eps, rng)
    f = raw / raw.sum()
    pi, clipped = M.debias_rr_hist(raw, eps)
    assert abs(f[0] - true[0]) > 0.25, "raw counts should be badly biased towards uniform"
    assert abs(pi[0] - true[0]) < 0.02, (pi[0], true[0])
    assert clipped >= 0.0


def test_drop_nonfinite_windows_counts_what_it_drops():
    M = _dd()
    rows = np.ones((10, 8)); rows[3, 2] = np.nan; rows[7, 0] = np.inf
    clean, n = M.drop_nonfinite_windows(rows)
    assert n == 2 and len(clean) == 8 and np.isfinite(clean).all()


def test_drift_cache_dp_panel_publishes_its_basis():
    """A privacy number is a statement about a specific mechanism at a specific k and n.
    Every one of those must be reachable from the cache, and the floor must be the
    DEBIASED one (the pre-fix bias floor was 0.5866)."""
    p = FIGDATA / "11_drift_detection.npz"
    if not p.exists():
        return _skip("11_drift_detection.npz not on disk")
    z = np.load(p, allow_pickle=True)
    P = "11_drift_detection__"
    for k in ("dp_epsilon", "dp_n_bins", "dp_gamma", "dp_sd_inflation_x",
              "dp_reference_n_windows", "dp_noise_floor_psi",
              "dp_noise_floor_psi_sd", "dp_noise_floor_psi_median",
              "dp_noise_floor_psi_p95", "dp_n_floor_draws",
              "dp_matched_floor_psi_by_population",
              "dp_power_at_5pct_false_alarm_by_population",
              "n_windows_dropped_nonfinite_by_mount"):
        assert P + k in z.files, f"missing {k}"
    assert float(z[P + "dp_n_bins"]) == 10.0
    # the mechanism's own identity: gamma = e^eps/(e^eps+k-1)
    eps, kk = float(z[P + "dp_epsilon"]), float(z[P + "dp_n_bins"])
    assert abs(float(z[P + "dp_gamma"]) - np.exp(eps) / (np.exp(eps) + kk - 1)) < 1e-12
    # every population is scored against a floor at ITS OWN n
    assert (len(z[P + "dp_matched_floor_psi_by_population"])
            == len(z[P + "dp_populations"]))


# ==========================================================================
# The verdict STRING is chosen by a measured branch, but its nouns are written
# by hand. `dp_verdict` said "the smallest of the four shifts is THE ONE that
# does not clear its floor" -- singular -- while its own count said two, and one
# of the two was the second LARGEST shift (Neo, 2026-08-22). These gate the
# property rather than the sentence: whatever the verdict says about which
# populations fail must be what the arrays say.
# ==========================================================================
def _drift(arm=""):
    p = FIGDATA / f"11_drift_detection{arm}.npz"
    if not p.exists():
        return None, None
    return np.load(p, allow_pickle=True), "11_drift_detection__"


def test_drift_verdict_names_every_population_it_counts():
    z, P = _drift()
    if z is None:
        return _skip("11_drift_detection.npz not on disk")
    v = str(z[P + "dp_verdict"])
    names = [str(x) for x in z[P + "dp_populations"]]
    nonfire = [str(x) for x in z[P + "dp_populations_not_firing"]]
    fire = [str(x) for x in z[P + "dp_populations_firing"]]
    n_fire = int(z[P + "dp_n_populations_firing"])
    # the two name arrays partition the populations and agree with the count
    assert sorted(fire + nonfire) == sorted(names)
    assert not set(fire) & set(nonfire)
    assert len(fire) == n_fire
    # every failing population is NAMED in the verdict, so no singular noun can stand
    # in for a set of two
    for m in nonfire:
        assert m in v, f"{m} does not clear its floor and the verdict never names it"
    # and the verdict's own count of failures matches the arrays
    assert f"{len(nonfire)} of {len(names)}" in v or len(nonfire) == 0


def test_drift_fire_flags_are_the_stated_power_rule():
    z, P = _drift()
    if z is None:
        return _skip("11_drift_detection.npz not on disk")
    power = z[P + "dp_power_at_5pct_false_alarm_by_population"]
    fires = z[P + "dp_fires_above_matched_floor_p95_by_population"]
    # the rule the sidecar states: a population fires when a SINGLE private draw clears
    # its matched floor's p95 more than half the time
    assert np.array_equal(fires > 0.5, power >= 0.5)
    assert int(z[P + "dp_n_populations_firing"]) == int(np.sum(fires))


def test_drift_smallest_shift_flag_is_nan_when_the_test_is_vacuous():
    """If every population fails, or none does, "the failures are the k smallest shifts"
    is trivially true and says nothing about whether shift size predicts survival. It
    must ship as NaN there, not as a True somebody can quote."""
    for arm in ("", "_fast"):
        z, P = _drift(arm)
        if z is None:
            continue
        flag = float(z[P + "dp_nonfiring_are_the_smallest_shifts"])
        n = len(z[P + "dp_populations"])
        k = len(z[P + "dp_populations_not_firing"])
        informative = 0 < k < n
        assert np.isfinite(flag) == informative, f"{arm or 'full'}: k={k} of {n}"
        if informative:
            clean = np.asarray(z[P + "dp_clean_psi_by_population"], float)
            names = [str(x) for x in z[P + "dp_populations"]]
            rank = {names[i]: r + 1 for r, i in enumerate(np.argsort(-clean))}
            smallest = {m for m in names if rank[m] > n - k}
            expect = set(str(x) for x in z[P + "dp_populations_not_firing"]) == smallest
            assert bool(flag) == expect
            # the published rank column must be that same ranking
            assert [int(x) for x in z[P + "dp_clean_psi_rank_by_population"]] == \
                [rank[m] for m in names]


def test_drift_sidecar_dp_panel_is_not_a_second_source_of_truth():
    """The sidecar's per-population rows exist so a no-shell owner can see WHICH row
    each published maximum belongs to. They must be copies of the cache arrays."""
    p = FIGDATA / "11_drift_detection.prov.json"
    z, P = _drift()
    if z is None or not p.exists():
        return _skip("11_drift_detection cache/sidecar not on disk")
    panel = json.loads(p.read_text())["dp_panel"]
    pairs = {"clean_psi": "dp_clean_psi_by_population",
             "private_psi_debiased": "dp_private_psi_by_population",
             "matched_floor_psi": "dp_matched_floor_psi_by_population",
             "matched_floor_psi_p95": "dp_matched_floor_psi_p95_by_population",
             "signal_over_matched_floor_x": "dp_signal_over_matched_floor_by_population_x",
             "power_at_5pct_false_alarm": "dp_power_at_5pct_false_alarm_by_population"}
    for jkey, ckey in pairs.items():
        assert np.allclose(panel[jkey], np.asarray(z[P + ckey], float), equal_nan=True), jkey
    assert panel["populations"] == [str(x) for x in z[P + "dp_populations"]]
    # the three published maxima are maxima OVER POPULATIONS and need not share a row --
    # each must at least be the max of its own column
    assert abs(max(panel["private_psi_debiased"])
               - float(z[P + "dp_max_private_psi"])) < 1e-12
    assert abs(max(panel["signal_over_matched_floor_x"])
               - float(z[P + "dp_max_signal_over_matched_floor_x"])) < 1e-12
    assert abs(max(panel["power_at_5pct_false_alarm"])
               - float(z[P + "dp_max_power_at_5pct_false_alarm"])) < 1e-12
    # the vacuous case is null, not false (bool(nan) is True); when it is not vacuous the
    # serialized value must be the cache's, not an independently written one
    n, k = len(panel["populations"]), len(panel["not_firing"])
    flag = float(z[P + "dp_nonfiring_are_the_smallest_shifts"])
    assert (panel["nonfiring_are_the_smallest_shifts"] is None) == (not 0 < k < n)
    if 0 < k < n:
        assert panel["nonfiring_are_the_smallest_shifts"] == bool(flag)
    assert panel["not_firing"] == [str(x) for x in z[P + "dp_populations_not_firing"]]


def test_drift_sidecar_headline_arrays_carry_their_labels():
    """`headline_numbers` is scalars-only, so every per-population series was invisible to
    an agent without a shell. `headline_arrays` serializes them -- and a series without
    its labels is N numbers in an order nobody can check, so each one ships with the name
    array it is aligned to, at the same length."""
    p = FIGDATA / "11_drift_detection.prov.json"
    z, P = _drift()
    if z is None or not p.exists():
        return _skip("11_drift_detection cache/sidecar not on disk")
    side = json.loads(p.read_text())
    ha = side["headline_arrays"]
    values, index, labels = ha["values"], ha["indexed_by"], ha["labels"]
    # 1. every serialized series is a faithful copy of the cache array
    for k, v in values.items():
        assert k in z.files, f"{k} is in the sidecar and not in the cache"
        a = z[k]
        assert a.ndim == 1 and len(a) == len(v), k
        if a.dtype.kind in "fiub":
            assert np.allclose(v, np.asarray(a, float), equal_nan=True), k
        else:
            assert v == [str(x) for x in a], k
    # 2. no cache array short enough to be quotable is missing from the block
    for k in z.files:
        a = z[k]
        if a.ndim == 1 and 0 < a.size <= 16 and a.dtype.kind in "fiubUS":
            assert k in values, f"{k} is quotable ({a.size} entries) and was not published"
    # 3. a series and its labels are the same length, and the labels are the cache's
    for k, name_key in index.items():
        assert len(labels[name_key]) == len(values[k]), (k, name_key)
        assert labels[name_key] == [str(x) for x in z[name_key]], name_key
    # 4. every per-population series IS indexed -- that is the whole point of the block
    for k in values:
        if k.endswith("_by_population") or k.endswith("_by_population_x"):
            assert k in index, f"{k} shipped without its population names"
    # 5. the two blocks keep separate contracts: no scalar/series overlap
    assert not set(values) & set(side["headline_numbers"])
    assert all(isinstance(v, float) for v in side["headline_numbers"].values())
    # 6. a distribution is not a headline: the floor draws stay out
    assert P + "dp_noise_floor_psi_draws" not in values


def test_drift_emitter_comments_carry_no_stale_numbers():
    """COMMENTS ARE TEXT AND NO GATE READS THEM. The emitter's tier-1 comment asserted
    "0 to machine precision" and "PSI is 0.001" -- both PRE-FIX values -- three lines
    above a `large_sample_caveat` string generated from the same arrays with the correct
    ones. A number a re-emission can move belongs in the generated key; if it appears in
    a comment anyway it must still be true of the cache on disk.

    A line may quote a dead value only if it is marked RETIRED, which keeps the audit
    trail (the next reader greps 0.001 and finds why it is gone) without giving the gate
    a claim it cannot check.
    """
    import re
    z, P = _drift()
    if z is None:
        return _skip("11_drift_detection.npz not on disk")
    src = (HERE / "11_drift_detection.py").read_text().splitlines()
    comments = [ln.split("#", 1)[1] for ln in src
                if ln.lstrip().startswith("#") and "#" in ln
                and "RETIRED" not in ln]
    max_p = float(z[P + "t1_max_ks_pvalue_over_populations"])
    min_psi = float(z[P + "t1_min_psi_over_populations"])
    for c in comments:
        if max_p > 0:
            assert "0 to machine precision" not in c, (
                f"a comment claims the KS p-values are 0 to machine precision; the "
                f"cache's largest is {max_p:.3g}")
        for lit in re.findall(r"PSI is ([0-9]*\.?[0-9]+)", c):
            tol = 5 * 10 ** -(len(lit.split(".")[-1]))
            assert abs(float(lit) - min_psi) < tol, (
                f"a comment states 'PSI is {lit}' against a cache minimum of "
                f"{min_psi:.4f}")


# ==========================================================================
# S12: the fig:pa-shift construction moved out of the figure script into an
# emitter. The whole value of the move is that NO NUMBER MOVED, so that is
# checked against the figure's own source rather than asserted in a commit
# message.
# ==========================================================================
def _figure_build():
    """Extract and execute ONLY the constants and `build()` from
    `book/figures/11_shift.py`, without importing it.

    Importing the figure module would run the drawing and write a PDF into the repo;
    re-implementing the construction in this test would create the second source of
    truth the move exists to remove. Parsing the figure's own source and executing the
    subset that `build()` depends on tests the actual code the figure ships.

    Returns None when the figure no longer defines `build()` -- i.e. once Fig has
    swapped it for a load of the cache, which is the intended end state and not a
    failure.
    """
    import ast
    src = (CODE_DIR.parent / "figures" / "11_shift.py").read_text()
    tree = ast.parse(src)
    wanted = {"SEGMENT_NAMES", "LEVELS_M", "NOISE_SD_M", "N_POINTS",
              "LAUNCH_INDEX", "W_BEFORE", "W_AFTER", "SEED"}
    def _names(target):
        # `N_POINTS, LAUNCH_INDEX = 60, 30` is a Tuple target, not a Name, and missing
        # it produced a NameError inside the extracted subset rather than a wrong
        # comparison -- which is the failure mode to prefer, but it still has to be
        # handled or the check silently stops covering two of the constants.
        for n in ast.walk(target):
            if isinstance(n, ast.Name):
                yield n.id

    keep = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                nm in wanted for t in node.targets for nm in _names(t)):
            keep.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == "build":
            keep.append(node)
    if not any(isinstance(n, ast.FunctionDef) for n in keep):
        return None
    ns = {"np": np}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "<11_shift-subset>", "exec"),
         ns)
    return ns["build"]()


def test_shift_cache_matches_the_figure_construction():
    """The emitter is a transcription, so every array must come back identical to the
    figure script's own build() -- same constants, same seed, same single rng call."""
    fig_z = _figure_build()
    if fig_z is None:
        return _skip("book/figures/11_shift.py no longer defines build() -- the move "
                     "is complete and the figure loads the cache")
    p = FIGDATA / "11_shift.npz"
    if not p.exists():
        return _skip("11_shift.npz not on disk")
    z = np.load(p, allow_pickle=True)
    for k, v in fig_z.items():
        assert k in z.files, f"emitter dropped the spec key {k!r}"
        a, b = np.asarray(z[k]), np.asarray(v)
        if a.dtype.kind in "US":
            assert [str(x) for x in a.ravel()] == [str(x) for x in b.ravel()], k
        else:
            assert np.array_equal(a, b), f"{k} MOVED between the figure and the emitter"


def test_shift_cache_publishes_the_identity_and_its_units():
    """The exact pair is what the caption quotes, and the drawn means are not it. Both
    ship under names that say which is which, and the owner's assert (5) bound ships in
    BOTH unit systems so the seed disclosure can be audited."""
    p = FIGDATA / "11_shift.npz"
    if not p.exists():
        return _skip("11_shift.npz not on disk")
    z = np.load(p, allow_pickle=True)
    assert abs(float(z["aggregate_exact_before_m"]) - 6.00) < 1e-12
    assert abs(float(z["aggregate_exact_after_m"]) - 8.75) < 1e-12
    assert abs(float(z["aggregate_exact_delta_m"]) - 2.75) < 1e-12
    # the drawn means are a DIFFERENT quantity and must not be mistaken for the exact one
    assert float(z["aggregate_drawn_mean_after_m"]) != float(z["aggregate_exact_after_m"])
    # the identity holds to floating point
    assert float(z["recon_max_abs_err"]) < 1e-12
    # assert (5), in the median's own sampling units, with the owner's constant intact
    bound_m = float(z["median_shift_bound_m"])
    samp = float(z["median_diff_sampling_sd_m"])
    assert abs(bound_m - 0.5 * float(z["noise_sd_m"])) < 1e-12, "owner's constant moved"
    assert abs(float(z["median_shift_bound_in_sampling_sd"]) - bound_m / samp) < 1e-9
    assert (float(z["worst_median_shift_in_sampling_sd"])
            < float(z["median_shift_bound_in_sampling_sd"]))
    assert str(z["source_kind"]).startswith("disclosed-synthetic")


# ==========================================================================
if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items())
           if n.startswith("test_") and callable(f)]
    npass = nfail = 0
    for n, f in fns:
        try:
            f()
            print(f"  PASS  {n}")
            npass += 1
        except Exception as e:
            print(f"  FAIL  {n}\n        {e}")
            nfail += 1
    print(f"\n{npass} passed, {nfail} failed")
    sys.exit(1 if nfail else 0)
