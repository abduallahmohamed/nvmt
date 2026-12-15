"""Tests for Ch13's loop half owned by simulation-expert (CH13-R2 R11).

WHAT IS GATED HERE, and every one of these is a claim the chapter makes in print:
  * the mechanism menu can be instantiated, and its baseline-equivalent settings really are
    bit-identical to the baseline (which makes `reproduces_baseline_when` a TEST, not a claim);
  * every guard has a NON-VACUITY twin, and -- the half I used to skip -- every guard also has one
    case it must ACQUIT, because a guard built from one instance generalises into convicting the
    innocent;
  * the coast-fraction definition separates a healthy start from a failing one, which the naive
    per-sample definition does NOT, and the test pins the difference rather than the value;
  * the gate convicts a real regression and acquits nothing that changed;
  * `posfix_reject_rate` is exactly `mean(NIS > gate_chi2)`, the redundancy the battery declares.

COST DISCIPLINE: the sweep costs ~1.96 s per start, so every test here runs on a SUBSET of cells
and seeds, named in the test. Nothing in this file touches the network or a CLI.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]          # book/code
LOOP = CODE / "ch13" / "loop"
CASE = CODE / "ch12" / "case"
for _p in (str(CODE), str(LOOP), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import case_core as CC            # noqa: E402
import mechanisms as MECH         # noqa: E402
import detect as DET              # noqa: E402
import validate as VAL            # noqa: E402
import gate as GATE               # noqa: E402
from sim import tracker as T      # noqa: E402
from sim import telemetry as tel  # noqa: E402

# The failing cell the packet is drawn from, and two healthy ones. Named here so a test that
# depends on a cell's OUTCOME says which cell it means.
FAILING = 22
HEALTHY = (0, 5)
SEED = CC.SEEDS[1]                                   # 20260823, the packet's seed


# ==========================================================================
# mechanisms
# ==========================================================================
def test_every_declared_family_can_be_built():
    """A menu entry that cannot be instantiated is a menu entry a model can be marked wrong for."""
    samples = {
        "p0_position_sigma_rule": {"floor_source": "max_of_both"},
        "gate_triggered_inflation": {"trigger_window_fixes": 5, "trigger_reject_frac": 0.8,
                                     "inflate_sigma_factor": 10.0, "hysteresis_s": 5.0,
                                     "inflation_budget": 5, "scope": "pos"},
        "measurement_noise_scale": {"factor": 2.0},
    }
    assert set(samples) == set(MECH.FAMILIES), "a family was added without a build sample"
    for fam, params in samples.items():
        arm = MECH.build_arm(fam, params, name=f"t_{fam}")
        assert arm.factory(CC.CELLS[0]) is not None


def test_params_outside_the_declared_bounds_are_rejected():
    with pytest.raises(MECH.MechanismError):
        MECH.validate_params("measurement_noise_scale", {"factor": 1e6})


def test_a_bool_is_not_accepted_as_an_int():
    """`int(True)` is 1 and would pass a range check silently."""
    with pytest.raises(MECH.MechanismError) as e:
        MECH.validate_params("gate_triggered_inflation",
                             {"trigger_window_fixes": True, "trigger_reject_frac": 0.8,
                              "inflate_sigma_factor": 10.0, "hysteresis_s": 5.0,
                              "inflation_budget": 5, "scope": "pos"})
    assert "bool" in str(e.value)


def test_the_bounds_check_acquits_a_legitimate_extreme():
    """THE ACQUITTAL HALF. A bound chosen to exclude bad answers would be a second grader: the
    slow trigger window Ch12 measured as too slow (10 fixes) must still be ADMISSIBLE, so that the
    sweep is what convicts it and not the validator."""
    p = MECH.validate_params("gate_triggered_inflation",
                             {"trigger_window_fixes": 10, "trigger_reject_frac": 0.8,
                              "inflate_sigma_factor": 10.0, "hysteresis_s": 10.0,
                              "inflation_budget": 3, "scope": "pos"})
    assert p["trigger_window_fixes"] == 10


def test_r_scale_of_one_is_bit_identical_and_nine_is_not():
    """`reproduces_baseline_when` is a TEST, and its non-vacuity twin is in the same test.

    This is the check that caught a real defect: the first implementation set an `R_scale`
    ATTRIBUTE on the filter, which `_update` never reads (it builds R per fix from
    `fix.pos_std`), so the mechanism was a silent no-op that would have looked like a decoy that
    worked.
    """
    cell = CC.CELLS[FAILING]
    base = CC.run_cell_seed(cell, SEED, "baseline")
    CC.ARMS["t_r1"] = MECH.build_arm("measurement_noise_scale", {"factor": 1.0}, name="t_r1")
    CC.ARMS["t_r9"] = MECH.build_arm("measurement_noise_scale", {"factor": 9.0}, name="t_r9")
    r1 = CC.run_cell_seed(cell, SEED, "t_r1")
    r9 = CC.run_cell_seed(cell, SEED, "t_r9")
    assert np.array_equal(base["_res"].pos, r1["_res"].pos), "factor=1.0 must change nothing"
    assert not np.array_equal(base["_res"].pos, r9["_res"].pos), "factor=9.0 must change something"


# ==========================================================================
# detect
# ==========================================================================
def test_fix_rejection_is_exactly_a_nis_threshold():
    """The redundancy `detect.REDUNDANT_GATES` declares, asserted rather than reasoned about.

    If this ever fails, the two gates have become independent evidence and the battery's
    `independent_fired` count is wrong in the direction that flatters a monitor.
    """
    for ci in (FAILING,) + HEALTHY:
        s = CC.run_cell_seed(CC.CELLS[ci], SEED, "baseline")
        nis = np.asarray(s["_res"].nis, float)
        rej = np.asarray(s["_res"].fix_rejected, bool)
        assert np.array_equal(nis > T.LooselyCoupledEKF.gate_chi2, rej), f"cell {ci}"


def test_nis_is_not_blind_to_this_failure():
    """A measured non-claim: the module's docstring previously said NIS was flat and blind here,
    inherited from a DIFFERENT arm's chi-square BOUND. It reads ~300 on the failing start against
    ~1.8 on healthy ones."""
    fail = CC.run_cell_seed(CC.CELLS[FAILING], SEED, "baseline")
    good = CC.run_cell_seed(CC.CELLS[HEALTHY[0]], SEED, "baseline")
    m_fail = float(np.nanmedian(fail["_res"].nis))
    m_good = float(np.nanmedian(good["_res"].nis))
    assert m_fail > 50 * m_good, (m_fail, m_good)


def test_coast_fraction_separates_failing_from_healthy():
    """THE DEFINITION IS WHAT IS PINNED, NOT THE VALUE.

    The naive per-sample mask (coasting = any sample without an applied fix) returns ~0.99 for
    EVERY session of a 1 Hz-fix, 100 Hz-IMU tracker and separates nothing. This asserts the
    separation, and the second half asserts that the naive definition would have failed it -- so
    the test cannot pass for the wrong reason.
    """
    fail_rec, _ = DET.session_from_start(CC.CELLS[FAILING], SEED)
    good_rec, _ = DET.session_from_start(CC.CELLS[HEALTHY[0]], SEED)
    assert fail_rec.values["coast_fraction"] > 0.5
    assert good_rec.values["coast_fraction"] < 0.1

    # the naive definition, recomputed here, must NOT separate them
    def naive(cell):
        s = CC.run_cell_seed(cell, SEED, "baseline")
        res, t = s["_res"], s["_t"]
        fs = 1.0 / float(np.median(np.diff(t)))
        mask = np.ones(len(t), bool)
        applied = np.asarray(res.fix_t)[~np.asarray(res.fix_rejected, bool)]
        if applied.size:
            mask[np.clip(np.round(applied * fs).astype(int), 0, len(t) - 1)] = False
        return float(mask.mean())
    assert naive(CC.CELLS[HEALTHY[0]]) > 0.9, "the naive definition should call a HEALTHY start coasting"


def test_posfix_reject_rate_is_undefined_when_no_fix_was_offered():
    """The `None` IS the outage signal and must not be floored to 0.0, which would claim the
    estimator accepted everything it was offered."""
    n = 500
    si = tel.SessionInputs(gyr=np.zeros((n, 3)), acc=np.tile([0, 0, 9.81], (n, 1)),
                           mag=np.full((n, 3), np.nan), fs=100.0,
                           posfix_accepted=np.array([], bool))
    assert tel.build_session_record(si).values["posfix_reject_rate"] is None
    si2 = tel.SessionInputs(gyr=np.zeros((n, 3)), acc=np.tile([0, 0, 9.81], (n, 1)),
                            mag=np.full((n, 3), np.nan), fs=100.0,
                            posfix_accepted=np.ones(10, bool))
    assert tel.build_session_record(si2).values["posfix_reject_rate"] == 0.0


def test_an_undefined_gate_value_is_not_a_non_firing_one():
    g = DET.BATTERY[0]
    assert g.evaluate(None) is None
    assert g.evaluate(float("nan")) is None
    assert g.evaluate(1.0) is True          # the acquittal half: a real value still evaluates


def test_the_fleet_nulls_the_fields_its_instrument_cannot_produce():
    """A NaN-valued sensor stream reads as a HEALTHY one (`magnorm_gate_rate` -> 0.0), so the
    fleet must null those fields rather than ship a clean bill of magnetic health for a device
    with no magnetometer."""
    rec, _ = DET.session_from_start(CC.CELLS[HEALTHY[0]], SEED)
    for f in DET.NAN_STREAM_READS_HEALTHY:
        assert rec.values[f] is None, f
    # non-vacuity: the module really does return 0.0 for these on a NaN stream
    n = 500
    si = tel.SessionInputs(gyr=np.zeros((n, 3)), acc=np.tile([0, 0, 9.81], (n, 1)),
                           mag=np.full((n, 3), np.nan), fs=100.0)
    raw = tel.build_session_record(si).values
    assert raw["magnorm_gate_rate"] == 0.0, "the hazard this guard exists for has been fixed upstream"


def test_independent_fired_collapses_the_redundant_pair():
    findings = DET.run_battery(
        [type("R", (), {"values": {"coast_fraction": 1.0, "posfix_reject_rate": 0.99,
                                   "duration_s": 180.0}})()],
        extra=[{"nis_median": 300.0, "nees_pos_vel_at_t0": 900.0}])
    fired = {f.gate for f in findings if f.fired_n}
    assert {"fix_rejection", "nis_position"} <= fired
    # four non-control gates fired, but two of them are one statistic
    assert DET.independent_fired(findings) == 3


# ==========================================================================
# validate + gate
# ==========================================================================
@pytest.fixture(scope="module")
def subset_arms():
    """Three cells x two seeds = 6 starts, ~24 s. Named so a reader knows the population."""
    cells = [CC.CELLS[HEALTHY[0]], CC.CELLS[FAILING], CC.CELLS[HEALTHY[1]]]
    seeds = CC.SEEDS[:2]
    base = VAL.run_arm("baseline", cells=cells, seeds=seeds)
    return cells, seeds, base


def test_a_candidate_may_not_be_registered_under_a_published_arm_name(subset_arms):
    cells, seeds, _ = subset_arms
    arm = MECH.build_arm("measurement_noise_scale", {"factor": 2.0}, name="x")
    with pytest.raises(ValueError):
        VAL.run_arm("baseline", factory_arm=arm, cells=cells, seeds=seeds)
    VAL.assert_book_arms_intact()


def test_the_gate_convicts_a_real_regression_and_a_no_op(subset_arms):
    """BOTH DIRECTIONS IN ONE TEST, because a gate that has only ever passed is not a gate.

    The P0 floor genuinely regresses a start at 60 s (Ch12 measured the same thing), and the no-op
    genuinely fails to recover anything. Neither verdict is a bug.
    """
    cells, seeds, base = subset_arms
    real = VAL.validate_candidate("p0_position_sigma_rule", {"floor_source": "max_of_both"},
                                  name="t_floor", cells=cells, seeds=seeds, baseline=base)
    r = GATE.evaluate(base, real["candidate"], cells=cells)
    ids = {f["gate_id"] for f in r["failed"]}
    assert "G3_no_regression_60s" in ids
    assert "G1_recovery" not in ids, "the floor DOES recover every start; only the 60 s cost fails"

    noop = VAL.validate_candidate("measurement_noise_scale", {"factor": 1.0},
                                  name="t_noop", cells=cells, seeds=seeds, baseline=base)
    r2 = GATE.evaluate(base, noop["candidate"], cells=cells)
    ids2 = {f["gate_id"] for f in r2["failed"]}
    assert {"G1_recovery", "G4_tail_moves"} <= ids2, "a no-op must fail to recover the failing start"


def test_an_empty_segment_is_unmeasured_not_failed(subset_arms):
    """The subset contains no grid C cell. That must not manufacture a FAIL."""
    cells, seeds, base = subset_arms
    assert not any(c.grid == "C" for c in cells)
    noop = VAL.validate_candidate("measurement_noise_scale", {"factor": 1.0},
                                  name="t_noop2", cells=cells, seeds=seeds, baseline=base)
    r = GATE.evaluate(base, noop["candidate"], cells=cells)
    assert "grid_C" in r["segments_not_evaluated"]
    assert all(f["segment"] != "grid_C" for f in r["failed"])


def test_segments_are_selected_by_the_baseline_not_the_candidate(subset_arms):
    """Selection-by-one-arm: `failing_cells` membership must not move when the candidate does."""
    cells, seeds, base = subset_arms
    m1 = GATE.segment_masks(base, cells=cells)
    cand = VAL.validate_candidate("p0_position_sigma_rule", {"floor_source": "max_of_both"},
                                  name="t_floor2", cells=cells, seeds=seeds, baseline=base)
    m2 = GATE.segment_masks(base, cells=cells)
    assert np.array_equal(m1["failing_cells"], m2["failing_cells"])
    # and the candidate really did change the outcome, so the invariance is not vacuous
    assert cand["candidate"].run_settled.sum() > base.run_settled.sum()


def test_the_spec_is_read_from_disk_and_has_no_default(tmp_path):
    with pytest.raises(GATE.GateSpecError):
        GATE.load_spec(tmp_path / "absent.yaml")
    spec = GATE.load_spec()
    assert spec["tolerance"]["regression_m"] == 0.0081
    assert [s["name"] for s in spec["segments"]][0] == "all"
