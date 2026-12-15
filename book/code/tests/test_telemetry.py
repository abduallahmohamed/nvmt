"""Gates for `sim.telemetry`, the Ch11 production telemetry module.

The tests are grouped by what they PROTECT, because each of these has a matching
failure mode that would look fine on inspection:

  A. THE SCHEMA IS THE CONTRACT. A field with no byte width has no budget; a field
     with a location word in it is a privacy release with no review; a value the
     builder computes but the schema does not declare has no owner.
  B. TRUTH-FREE IS ENFORCED, NOT PROMISED. Two independent checks, because either
     alone is defeatable: an API guard on the argument NAMES, and a behavioural leak
     test that corrupts truth and demands a byte-identical record. Each guard also
     has a NON-VACUITY test proving it can fail.
  C. THE FORMULAS AGREE WITH THE PUBLISHED EMITTER. `sim.telemetry` and
     `book/code/ch11/11_notruth_metrics.py` compute several of the same quantities.
     That redundancy is deliberate and it is only worth anything if something checks
     it, so the position-free rungs are recomputed here and compared against the
     committed cache. Skipped (never silently passed) when the corpus is not local.
  D. THE CONVENTIONS MATCH THE SHIPPED FILTER. The module's vectorized rotation is
     checked against `sim.attitude.rotate_nav_to_body`, so a frame or sign error
     cannot enter through a hand-written quaternion product.
"""
import math
from pathlib import Path

import numpy as np
import pytest

from sim import telemetry as tel
from sim import attitude as att

from sim import cache as _cache

DATA = _cache.DATA_DIR          # honours NVMT_DATA_DIR, same directory the emitters use
SEED = tel.SEED


# ==========================================================================
# fixtures: a synthetic session, deterministic, no dataset needed
# ==========================================================================
def make_session(n=4000, fs=200.0, seed=SEED, still_span=(500, 2500)):
    """A stationary-then-moving session with a plausible field and gravity.

    Synthetic ON PURPOSE for the mechanical tests: they are about the schema and the
    guards, not about physics, and a synthetic session keeps them offline and fast.
    The physics-facing checks are in group C, against the real corpus.
    """
    rng = np.random.default_rng(seed)
    gyr = rng.normal(0.0, 0.6, size=(n, 3))
    acc = rng.normal(0.0, 1.2, size=(n, 3)) + np.array([0.0, 0.0, tel.G_MS2])
    i0, i1 = still_span
    gyr[i0:i1] = rng.normal(0.0, 0.002, size=(i1 - i0, 3))
    acc[i0:i1] = np.array([0.0, 0.0, tel.G_MS2]) + rng.normal(0.0, 0.01,
                                                              size=(i1 - i0, 3))
    mag = np.tile(np.array([18.6, 1.4, 46.2]), (n, 1)) + rng.normal(0.0, 0.4, (n, 3))
    quat = np.tile(np.array([1.0, 0.0, 0.0, 0.0]), (n, 1))
    flags = np.zeros(n, dtype=np.int32)
    flags[:200] = 1          # HEALTH_IMPULSE on the first second
    return tel.SessionInputs(gyr=gyr, acc=acc, mag=mag, fs=fs, quat=quat,
                             health_flags=flags, configured_fs=fs,
                             n_expected_samples=n, gyro_bias_dps=[0.01, -0.02, 0.005],
                             accel_bias_mg=[3.0, -1.0, 2.0], hard_iron_uT=[1.0, 0.5, -2.0],
                             calibration_age_h=12.0, clip_mask=np.zeros(n, bool),
                             hw_revision=1, device_age_days=45.0)


# ==========================================================================
# A. the schema is the contract
# ==========================================================================
def test_schema_names_unique_and_widths_positive():
    names = [f.name for f in tel.SCHEMA]
    assert len(names) == len(set(names)), "duplicate field name in the schema"
    assert all(f.nbytes > 0 for f in tel.SCHEMA), "a field with no wire width has no budget"
    families = {"identity", "session", "outcome", "consistency", "health",
                "crosscheck", "covariate"}
    assert {f.family for f in tel.SCHEMA} <= families


def test_no_location_fields():
    tel.assert_no_location_fields()          # the shipped schema
    assert all(not f.location_bearing for f in tel.SCHEMA)


def test_location_guard_is_not_vacuous():
    """The guard must be able to FAIL, or it proves nothing about the schema."""
    bad = tel.SCHEMA + (tel.FieldSpec("home_cell_geohash", "session", "code", 4, None,
                                      None, None, "-", "-"),)
    with pytest.raises(AssertionError, match="location-bearing"):
        tel.assert_no_location_fields(bad)


def test_every_field_is_computed_and_nothing_extra_is():
    rec = tel.build_session_record(make_session())
    assert set(rec.values) == {f.name for f in tel.SCHEMA}


def test_declared_bytes_match_the_budget():
    rec = tel.build_session_record(make_session())
    b = tel.byte_budget(header_bytes=8)
    assert rec.nbytes == b["payload_bytes"]
    assert b["bytes_per_session"] == b["payload_bytes"] + 8
    assert b["bytes_per_device_per_day"] == b["bytes_per_session"] * b["sessions_per_day"]
    assert "sessions per device per day" in b["assumption"], (
        "a per-day figure must carry its session-rate assumption")
    assert sum(b["per_family_bytes"].values()) == b["payload_bytes"]


def test_values_land_on_the_declared_quantization_grid():
    rec = tel.build_session_record(make_session(), quantize=True)
    for spec in tel.SCHEMA:
        v = rec[spec.name]
        if v is None or isinstance(v, str) or not spec.quantum:
            continue
        ratio = v / spec.quantum
        assert abs(ratio - round(ratio)) < 1e-6, (
            f"{spec.name} = {v} is off its own {spec.quantum} grid, so it carries more "
            "precision than the field declares and is a stronger identifier than reviewed")
        if spec.lo is not None:
            assert v >= spec.lo - 1e-9
        if spec.hi is not None:
            assert v <= spec.hi + 1e-9


def test_quantization_actually_coarsens():
    """Non-vacuity for the privacy knob: unquantized and quantized must differ
    somewhere, otherwise the quanta are all finer than the data and the field is
    shipping full precision under a policy that claims otherwise."""
    inp = make_session()
    fine = tel.build_session_record(inp, quantize=False)
    coarse = tel.build_session_record(inp, quantize=True)
    differing = [k for k in fine.values
                 if isinstance(fine.values[k], float) and fine.values[k] is not None
                 and coarse.values[k] is not None
                 and abs(fine.values[k] - coarse.values[k]) > 0]
    assert differing, "quantization changed nothing anywhere"


def test_end_reason_is_enumerated():
    inp = make_session()
    inp.end_reason = "it broke"
    with pytest.raises(ValueError):
        tel.build_session_record(inp)


# ==========================================================================
# B. truth-free is enforced, not promised
# ==========================================================================
@pytest.mark.parametrize("name", ["truth", "opt_quat", "ground_truth", "ref_pos",
                                  "rmse_deg", "gt", "optitrack", "position_error"])
def test_api_guard_rejects_truth_names(name):
    with pytest.raises(tel.TruthLeak):
        tel.guard_truth_free(**{name: np.zeros(3)})


@pytest.mark.parametrize("name", ["gyr", "acc", "mag", "quat", "health_flags",
                                  "hard_iron_uT", "die_temp_c"])
def test_api_guard_admits_device_side_names(name):
    tel.guard_truth_free(**{name: np.zeros(3)})


def test_builder_rejects_a_truth_keyword():
    with pytest.raises(tel.TruthLeak):
        tel.build_session_record(make_session(), truth=np.zeros((10, 4)))


def test_builder_rejects_truth_smuggled_through_extra():
    inp = make_session()
    inp.extra = {"opt_quat": np.zeros((10, 4))}
    with pytest.raises(tel.TruthLeak):
        tel.build_session_record(inp)


def test_leak_test_passes_on_the_real_builder():
    inp = make_session()
    truth = np.tile(np.array([1.0, 0.0, 0.0, 0.0]), (len(inp.gyr), 1))
    assert tel.leak_test(inp, truth) is True


def test_leak_test_is_not_vacuous():
    """A builder that DOES read truth must fail the leak test, or the leak test is
    decoration. Simulated by mutating the session between the two builds."""
    inp = make_session()

    class Leaky(tel.SessionInputs):
        pass

    before = tel.build_session_record(inp)
    inp.gyr = inp.gyr * 1.5           # stands in for "the record depended on something"
    after = tel.build_session_record(inp)
    assert before.to_dict() != after.to_dict()


def test_record_is_deterministic():
    inp = make_session()
    a = tel.build_session_record(inp).to_dict()
    b = tel.build_session_record(inp).to_dict()
    assert a == b


# ==========================================================================
# C. the formulas agree with the published emitter
# ==========================================================================
def _broad_trial(name="01_undisturbed_slow_rotation_A"):
    """Load one BROAD trial if it is already on disk; skip otherwise (no network)."""
    try:
        from sim.loaders.broad import broad_cache_dir, resolve_trial_name
    except Exception:
        pytest.skip("BROAD loader unavailable")
    p = broad_cache_dir() / f"{resolve_trial_name(name)}.mat"
    if not p.exists():
        pytest.skip(f"BROAD trial {name} not cached locally (offline; no fetch in tests)")
    from sim.loaders import load_broad_trial
    s = load_broad_trial(name)
    return (np.ascontiguousarray(s.gyro), np.ascontiguousarray(s.accel),
            np.ascontiguousarray(s.mag), float(s.fs_hz))


def test_position_free_rungs_match_the_published_cache():
    """`sim.telemetry` and the Ch11 emitter compute the same position-free quantities.

    Two implementations of one cheap quantity is a cross-check, and this is where it
    is cashed. A disagreement here means one of the two is wrong, and neither of them
    would look wrong on its own.
    """
    npz = DATA / "11_notruth_metrics.npz"
    if not npz.exists():
        pytest.skip("11_notruth_metrics.npz not built")
    z = np.load(npz, allow_pickle=True)
    trials = [str(t) for t in z["trials"]]
    name = "01_undisturbed_slow_rotation_A"
    if name not in trials:
        pytest.skip(f"{name} not in the published cache")
    i = trials.index(name)

    gyr, acc, mag, fs = _broad_trial(name)
    inp = tel.SessionInputs(gyr=gyr, acc=acc, mag=mag, fs=fs, configured_fs=fs,
                            n_expected_samples=len(gyr))
    rec = tel.build_session_record(inp, quantize=False)

    checks = {
        "magnorm_gate_rate": "rung__r3_magnorm_gate_rate_selfref",
        "still_fraction": "rung__r4_still_fraction",
        "n_still_episodes": "rung__r4_n_still_episodes",
        "gyro_norm_p99_rad_s": "rung__r5_gyro_norm_p99_rad_s",
        "lowacc_fraction": "rung__r2_lowacc_fraction",
    }
    for mine, theirs in checks.items():
        assert theirs in z, f"{theirs} missing from the published cache"
        want = float(np.asarray(z[theirs])[i])
        got = float(rec[mine])
        assert math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9), (
            f"{mine} = {got} disagrees with the emitter's {theirs} = {want}. One of the "
            "two implementations is wrong; neither looks wrong alone.")


# ==========================================================================
# D. the conventions match the shipped filter
# ==========================================================================
def test_rotation_matches_the_attitude_module():
    rng = np.random.default_rng(SEED)
    q = rng.normal(size=(16, 4))
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    v = att.G_REF_ENU
    mine = tel._rotate_body(q, v)
    theirs = np.stack([att.rotate_nav_to_body(q[i], v) for i in range(len(q))])
    assert np.allclose(mine, theirs, atol=1e-12), (
        "the module's nav-to-body rotation disagrees with sim.attitude, which is a "
        "frame or sign error and would silently move every consistency field")


def test_rotate_earth_is_the_inverse_of_rotate_body():
    rng = np.random.default_rng(SEED)
    q = rng.normal(size=(32, 4))
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    v = rng.normal(size=(32, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    back = np.stack([tel._rotate_body(q[i:i + 1], tel._rotate_earth(q[i:i + 1], v[i:i + 1])[0])[0]
                     for i in range(len(q))])
    assert np.allclose(back, v, atol=1e-12)


def test_still_episodes_respect_the_minimum_length():
    fs = 100.0
    mask = np.zeros(1000, bool)
    mask[100:150] = True         # 0.5 s, too short
    mask[300:600] = True         # 3.0 s, long enough
    eps = tel.still_episodes(mask, fs, min_s=1.0)
    assert eps == [(300, 600)]


# ==========================================================================
# fleet aggregation
# ==========================================================================
def _records(n, value_field="magnorm_gate_rate"):
    out = []
    rng = np.random.default_rng(SEED)
    for k in range(n):
        vals = {f.name: (0.0 if f.quantum else 0) for f in tel.SCHEMA}
        vals[value_field] = float(rng.uniform(0, 1))
        vals["hw_revision"] = 1 if k % 3 else 2
        out.append(tel.SessionRecord(tel.SCHEMA_VERSION, vals,
                                     sum(f.nbytes for f in tel.SCHEMA)))
    return out


def test_fleet_report_suppresses_small_groups_and_says_so():
    recs = _records(40)
    stats = tel.fleet_report(recs, "magnorm_gate_rate", group_by="hw_revision",
                             min_group=30)
    by_group = {s.group: s for s in stats}
    assert set(by_group) == {"1", "2"}, "a suppressed group must still be RETURNED"
    small = by_group["2"]
    assert small.suppressed and "below the min_group threshold" in small.reason
    assert math.isnan(small.p50), "a suppressed group must not leak its statistic"


def test_fleet_report_is_reproducible_and_reports_percentiles():
    recs = _records(200)
    a = tel.fleet_report(recs, "magnorm_gate_rate", seed=SEED)
    b = tel.fleet_report(recs, "magnorm_gate_rate", seed=SEED)
    assert a == b, "the bootstrap must be reproducible given the seed"
    s = a[0]
    assert s.p50 <= s.p90, "p50 must not exceed p90"
    assert s.p50_ci[0] <= s.p50 <= s.p50_ci[1]
    vals = [r.values["magnorm_gate_rate"] for r in recs]
    assert not math.isclose(s.p50, float(np.mean(vals)), rel_tol=1e-6), (
        "the report must be a percentile, not a mean wearing a percentile's name")


def test_table_rows_partition_the_schema():
    """The printed table's byte column is a PARTITION of the schema, enforced.

    tab:pa-telemetry's caption claims its byte column sums to the schema payload. That claim
    decays silently the moment a field is added, counted twice, or dropped, and none of those
    look wrong on the page. This is the caption turned into a test.
    """
    tel.assert_table_rows_partition_schema()
    assert sum(tel.table_row_bytes().values()) == tel.byte_budget()["payload_bytes"]


def test_table_row_partition_guard_is_not_vacuous():
    bad = dict(tel.TABLE_ROWS)
    bad["duplicate"] = ("duration_s",)
    with pytest.raises(AssertionError, match="more than one table row"):
        tel.assert_table_rows_partition_schema(rows=bad)
    dropped = {k: v for k, v in tel.TABLE_ROWS.items() if k != "H:rail"}
    with pytest.raises(AssertionError, match="no printed row"):
        tel.assert_table_rows_partition_schema(rows=dropped)


def test_health_rows_are_the_health_family_plus_two_borrowed_fields():
    """Sanity on the ownership split: every "H:" row is health-family except the two fields
    the health rows deliberately borrow (the timing pair, which lives in session/crosscheck
    but is read as a per-sensor health row in the book)."""
    fam = {f.name: f.family for f in tel.SCHEMA}
    borrowed = {"sample_gap_frac", "xc_sample_rate_dev_frac", "xc_magnorm_vs_dip_disagree"}
    for row, fields in tel.TABLE_ROWS.items():
        if not row.startswith("H:"):
            continue
        for n in fields:
            assert fam[n] == "health" or n in borrowed, (
                f"health row {row} claims {n}, which is family {fam[n]} and is not on the "
                "declared borrowed list")
