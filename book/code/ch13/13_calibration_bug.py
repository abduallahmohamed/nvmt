#!/usr/bin/env python3
"""Ch13 W2b -- A SEEDED BUG IN A CALIBRATION ALGORITHM, on real data.

    python3 book/code/ch13/13_calibration_bug.py
    BOOK_REFRESH_DATA=1 python3 book/code/ch13/13_calibration_bug.py     # recompute (~18 min)

EMITS `book/figures/data/13_calibration_bug.npz` (+ sidecar). For `sec:sl-wins`, win kind (b).

CH13-R2/R5: this runs in a `13_*` SANDBOX COPY of the correction path. `sim/mag_model.py` is not
edited, no published cache moves, and the only thing this file writes is its own cache. The buggy
correction lives in `buggy_correct_mag` below and exists nowhere else in the repository.

THE BUG, and it is the classic one rather than an invented one. The shipped correction is
`m_est = A^-1 (m - b)` (`sim/mag_model.py:39`, eq:mag-cal). The defect is the operator order:
`m_est = A^-1 m - b`. Subtracting the hard iron AFTER the soft-iron inverse instead of before.
The residual is exactly `(A^-1 - I) b`, so:
  * it VANISHES when the soft iron is identity, which is why it survives a bench test on a clean
    device and appears in the field on a device with nearby ferrous material;
  * it scales with BOTH the soft-iron anisotropy and the hard-iron magnitude, so it is dose-graded
    in two independent directions;
  * it leaves a plausible FIELD MAGNITUDE, so a norm-only self-check does not catch it. It is a
    residual hard-iron offset, and a constant body-frame offset is exactly the insult Ch11 measured
    as the one a filter partly absorbs and an aligned metric partly hides.

WHAT IS REAL AND WHAT IS INJECTED, stated because the mixture is the point. REAL: the BROAD
recordings (39 trials, CC-BY-4.0, Laidig et al. 2021), their inertial and magnetic streams, and the
optical ground truth. INJECTED: the hard/soft iron distortion, via `sim.mag_model.apply_mag_model`,
a documented model and not a measurement. So this is a REAL carrier with a DOCUMENTED-SYNTHETIC
insult, and the cache says so in `data_source`.

THE GRADER HOLDS THE TRUTH AND THE DETECTOR DOES NOT. Detection is truth-free (the self-referenced
field-norm gate rate that Ch11 measured as the best DETECTOR of the rungs it tried -- a true fact
about Ch11's population, and the reason this rung was chosen). Scoring is against BROAD's optical
quaternions, which the detector never sees.

⚠ OUTCOME, APPENDED 2026-08-25: THAT CHOICE OF RUNG DID NOT TRANSFER, AND THE NON-TRANSFER IS THIS
CACHE'S HEADLINE. Ch11's best detector is at CHANCE on this defect (sign test p = 0.52 over 39
trials) while the accuracy cost is overwhelming (p = 2.8e-9). The Ch11 sentence above is left
standing because it is true and because it is why the rung was selected -- but a rung that ranked
best on one population is not thereby a detector on another, and reading the paragraph above as a
reason to expect detection here is exactly the inference the data refuses. This is the same construction
as Ch11's U2 and it is what makes "would a fleet have caught this?" a measurement rather than an
opinion.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import stats as _st

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
CH11 = CODE / "ch11"

for _p in (str(HERE), str(CODE), str(CH11)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim import cache as simcache                                 # noqa: E402
from sim import mag_model as MM                                   # noqa: E402
from sim.attitude import MEKF                                     # noqa: E402
from sim.loaders import load_broad_trial                          # noqa: E402
from sim.loaders.broad import TRIALS                              # noqa: E402

# The pinned writer PLUS the MP-R23 shape layer: `prov.py` is hash-pinned by the
# full_marginal_v2 manifests and cannot carry the `cached_arrays` path fix, so the fix
# lives in `prov_shape.py` and this emitter (which is NOT pinned) imports it from there.
from prov_shape import write_sidecar                               # noqa: E402

NAME = "13_calibration_bug"
SEED = 20260825

#: The injected distortion. DECLARED, and both parts are physically ordinary for a device with a
#: speaker magnet or a steel clip nearby: a 20 uT hard iron (BROAD's own attached-magnet trials
#: reach far more) and a soft iron with ~15 % anisotropy.
HARD_IRON_UT = np.array([12.0, -9.0, 14.0])                # |b| ~ 20.7 uT
SOFT_IRON = np.array([[1.15, 0.04, -0.03],
                      [0.04, 0.92, 0.02],
                      [-0.03, 0.02, 1.06]])

#: The dose ladder, applied to the HARD IRON magnitude on a subset. The residual is (A^-1 - I) b,
#: linear in b, so this ladder has a PREDICTED SHAPE and the cache checks it rather than admiring it.
DOSE_SCALES = (0.0, 0.5, 1.0, 2.0)
DOSE_TRIALS = 8

#: Ch2's field-norm gate width, imported from the telemetry module so the detector here and the
#: detector on the wire cannot disagree.
from sim.telemetry import MAGNORM_GATE_UT                          # noqa: E402


def _git() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=str(CODE.parents[1]), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                             # pragma: no cover
        return "unknown"


# ==========================================================================
# THE SANDBOX. Nothing below is imported by any shipped module.
# ==========================================================================
def buggy_correct_mag(m_tilde, hard_iron, soft_iron):
    """THE SEEDED DEFECT: `A^-1 m - b` where the shipped path computes `A^-1 (m - b)`.

    Deliberately written to look right. The residual against the correct correction is
    `(A^-1 - I) b`, which is zero for identity soft iron -- so this function is BIT-IDENTICAL to
    `sim.mag_model.correct_mag` on a device with no soft iron, and that is asserted in the tests.
    A bug that cannot be reproduced on the bench is the kind that reaches a fleet.
    """
    m_tilde = np.asarray(m_tilde, float)
    A_inv = np.linalg.inv(np.asarray(soft_iron, float))
    return m_tilde @ A_inv.T - np.asarray(hard_iron, float)


def predicted_residual_uT(hard_iron, soft_iron) -> np.ndarray:
    """`(A^-1 - I) b`, the exact difference between the buggy and correct corrections.

    Published so the measured difference can be checked against the algebra instead of being
    described. A discrepancy here would mean the injection or the correction is not what this file
    says it is.
    """
    A_inv = np.linalg.inv(np.asarray(soft_iron, float))
    return (A_inv - np.eye(3)) @ np.asarray(hard_iron, float)


# ==========================================================================
# scoring
# ==========================================================================
def _quat_err_deg(q_est, q_ref):
    """Per-sample absolute attitude error against optical truth, with NO heading alignment.

    ⚠ NOT ALIGNING IS THE DELIBERATE CHOICE HERE, AND IT IS THE OPPOSITE OF WHAT CH3 AND CH11 DO.
    Their benchmarks remove a constant per-trial heading offset, which is correct for comparing
    FILTERS (declination and the optical rig's arbitrary yaw origin are not a filter's fault).
    But this bug's residual `(A^-1 - I) b` is a near-constant body-frame offset, which produces a
    near-constant heading offset -- exactly the quantity that alignment removes. Aligning here
    would subtract the defect and then measure what was left, and Ch11 measured that effect
    directly on the magnet trials: the aligned metric UNDERSTATES a static magnetic disturbance by
    construction.
    So this metric is deliberately raw, and the consequence must travel with every number from it:
    these degrees are NOT comparable with Ch3's or Ch11's aligned figures, and the cache's
    `definitions` says so. (An earlier draft of this docstring claimed the alignment was applied
    while the code did not apply it -- a comment asserting something the code does not do, which
    is the defect class this book calls comments-are-text.)
    """
    q_est = np.asarray(q_est, float)
    q_ref = np.asarray(q_ref, float)
    n = min(len(q_est), len(q_ref))
    q_est, q_ref = q_est[:n], q_ref[:n]
    q_est = q_est / np.maximum(np.linalg.norm(q_est, axis=1, keepdims=True), 1e-12)
    q_ref = q_ref / np.maximum(np.linalg.norm(q_ref, axis=1, keepdims=True), 1e-12)
    # relative rotation, scalar-first
    w = (q_est[:, 0] * q_ref[:, 0] + np.einsum("ij,ij->i", q_est[:, 1:], q_ref[:, 1:]))
    ang = 2.0 * np.arccos(np.clip(np.abs(w), -1.0, 1.0))
    return np.degrees(ang)


def _magnorm_gate_rate_selfref(mag) -> float:
    """The truth-free detector: fraction of samples whose field norm departs from the SESSION'S OWN
    median by more than Ch2's gate width. Self-referenced, never WMM-referenced -- Ch11 measured
    that the WMM-referenced twin fires on 0.52-0.91 of samples of UNDISTURBED trials indoors,
    because the indoor field is not at the model value, so it carries a site offset and no
    disturbance information.
    """
    n = np.linalg.norm(np.asarray(mag, float), axis=1)
    ref = float(np.nanmedian(n))
    return float(np.nanmean(np.abs(n - ref) > MAGNORM_GATE_UT))


def _run_trial(name, hard_iron, soft_iron, seed):
    """One BROAD trial under all three arms. Returns per-arm scores + the truth-free detector."""
    s = load_broad_trial(name)
    fs = 1.0 / float(np.median(np.diff(s.t)))
    m_true = np.asarray(s.mag, float)
    m_tilde, _ = MM.apply_mag_model(m_true, MM.MagErrorParams(
        hard_iron=hard_iron, soft_iron=soft_iron,
        noise_std_uT=np.zeros(3), F_uT=float(np.nanmedian(np.linalg.norm(m_true, axis=1)))), seed)

    arms = {
        "correct": MM.correct_mag(m_tilde, hard_iron, soft_iron),
        "buggy": buggy_correct_mag(m_tilde, hard_iron, soft_iron),
        "uncorrected": m_tilde,
    }
    # BROAD's truth dict keys its optical quaternion by CONVENTION, not by a bare name:
    # `opt_quat_wxyz` is scalar-first, matching `sim.attitude.MEKF`'s output. Taking the wrong one
    # would rotate every error by the quaternion-order mismatch and still produce plausible degrees.
    truth = np.asarray(s.truth["opt_quat_wxyz"], float)
    out = {}
    for arm, mag in arms.items():
        q = MEKF().run(s.gyro, s.accel, mag, fs)
        e = _quat_err_deg(q, truth)
        out[arm] = {
            "err_p50_deg": float(np.nanpercentile(e, 50)),
            "err_p90_deg": float(np.nanpercentile(e, 90)),
            "gate_rate": _magnorm_gate_rate_selfref(mag),
        }
    return out


def compute() -> dict:
    A: dict = {}
    trials = list(TRIALS)
    arms = ("correct", "buggy", "uncorrected")

    per = {a: {"err_p50_deg": [], "err_p90_deg": [], "gate_rate": []} for a in arms}
    for nm in trials:
        r = _run_trial(nm, HARD_IRON_UT, SOFT_IRON, SEED)
        for a in arms:
            for k in per[a]:
                per[a][k].append(r[a][k])

    A["trials"] = np.array(trials)
    # ⚠ SUBSTRING DEFECT, FOUND BY FIG AND FIXED HERE. This line previously read
    # `"disturbed" in t`, which is True for "01_UNdisturbed_..." as well, so the key was all-True
    # on all 39 trials instead of 16 disturbed / 23 undisturbed. Nothing in this emitter's
    # arithmetic reads it (verified: one occurrence in the file), so no published number moves --
    # but the key itself was wrong, and Fig correctly REFUSED to draw from it and pinned an assert
    # to the broken behaviour instead of quietly working around it.
    # The fix imports Ch11's classifier rather than writing a third rule: `broad_population` already
    # matches on the DELIMITED token `_disturbed_` and carries a count assertion, so there is one
    # tested definition of this split in the repository instead of N.
    from broad_population import DISTURBED as _CH11_DISTURBED   # noqa: E402
    _dist = set(_CH11_DISTURBED)
    A["trial_is_disturbed"] = np.array([t in _dist for t in trials], bool)
    A["n_trials_disturbed"] = np.float64(int(sum(t in _dist for t in trials)))
    A["n_trials_undisturbed"] = np.float64(int(sum(t not in _dist for t in trials)))
    if int(A["n_trials_disturbed"]) != 16 or int(A["n_trials_undisturbed"]) != 23:
        raise AssertionError(
            f"BROAD split changed: {int(A['n_trials_undisturbed'])} undisturbed / "
            f"{int(A['n_trials_disturbed'])} disturbed, expected 23/16. Counting is a claim.")
    for a in arms:
        for k, v in per[a].items():
            A[f"{a}__{k}"] = np.array(v, float)
        A[f"headline__{a}__err_p50_deg_median"] = np.float64(np.nanmedian(per[a]["err_p50_deg"]))
        A[f"headline__{a}__err_p90_deg_median"] = np.float64(np.nanmedian(per[a]["err_p90_deg"]))
        A[f"headline__{a}__gate_rate_median"] = np.float64(np.nanmedian(per[a]["gate_rate"]))

    # --- THE ALGEBRA, CHECKED RATHER THAN DESCRIBED ------------------------
    resid = predicted_residual_uT(HARD_IRON_UT, SOFT_IRON)
    A["predicted_residual_uT"] = resid
    A["predicted_residual_norm_uT"] = np.float64(np.linalg.norm(resid))
    # measured directly on one trial's corrected streams
    s0 = load_broad_trial(trials[0])
    m0 = np.asarray(s0.mag, float)
    mt, _ = MM.apply_mag_model(m0, MM.MagErrorParams(
        hard_iron=HARD_IRON_UT, soft_iron=SOFT_IRON, noise_std_uT=np.zeros(3),
        F_uT=float(np.nanmedian(np.linalg.norm(m0, axis=1)))), SEED)
    d = buggy_correct_mag(mt, HARD_IRON_UT, SOFT_IRON) - MM.correct_mag(mt, HARD_IRON_UT, SOFT_IRON)
    A["measured_residual_uT"] = np.asarray(np.nanmedian(d, axis=0), float)
    A["residual_algebra_matches"] = np.bool_(
        bool(np.allclose(np.nanmedian(d, axis=0), resid, atol=1e-9)))

    # --- THE DOSE LADDER, WITH ITS PREDICTED SHAPE -------------------------
    dose_err, dose_gate, dose_resid = [], [], []
    for sc in DOSE_SCALES:
        b = HARD_IRON_UT * sc
        e, g = [], []
        for nm in trials[:DOSE_TRIALS]:
            r = _run_trial(nm, b, SOFT_IRON, SEED)
            e.append(r["buggy"]["err_p50_deg"])
            g.append(r["buggy"]["gate_rate"])
        dose_err.append(float(np.nanmedian(e)))
        dose_gate.append(float(np.nanmedian(g)))
        dose_resid.append(float(np.linalg.norm(predicted_residual_uT(b, SOFT_IRON))))
    A["dose_scales"] = np.array(DOSE_SCALES, float)
    A["dose_n_trials"] = np.float64(DOSE_TRIALS)
    A["dose_buggy_err_p50_deg"] = np.array(dose_err, float)
    A["dose_buggy_gate_rate"] = np.array(dose_gate, float)
    A["dose_predicted_residual_norm_uT"] = np.array(dose_resid, float)
    # THE LADDER'S OWN CONTROL, so a ratio against it is like-for-like. The ladder runs 8 trials
    # and the main arms run 39, and the control medians differ (0.3776 vs 0.3500). Quoting the
    # 39-trial control against an 8-trial rung is a cross-population comparison -- the exact defect
    # class this cache spends its `how_to_read` warning about -- so the like-for-like denominator is
    # published as its own key rather than left for a consumer to derive.
    # NOTE: derivable from `uncorrected__gate_rate[:dose_n_trials]`; emitted so it has ONE owner.
    A["dose_control_gate_rate_median"] = np.float64(
        float(np.nanmedian(np.asarray(per["uncorrected"]["gate_rate"], float)[:DOSE_TRIALS])))
    A["dose_top_rung_below_own_control_x"] = np.float64(
        float(A["dose_control_gate_rate_median"]) / dose_gate[-1]) if dose_gate[-1] > 0 else np.float64(np.nan)
    A["dose_n_distinct"] = np.float64(len(set(np.round(dose_err, 9))))
    A["dose_is_monotone"] = np.bool_(bool(np.all(np.diff(dose_err) >= -1e-9)))
    # at scale 0 the bug IS the correct path: (A^-1 - I) * 0 = 0. A round-trip check.
    A["dose_zero_is_identity"] = np.bool_(bool(abs(dose_resid[0]) < 1e-12))

    # --- WOULD A FLEET HAVE CAUGHT IT? -------------------------------------
    # The truth-free detector's separation between the buggy and correct arms, over trials.
    gb = np.array(per["buggy"]["gate_rate"], float)
    gc = np.array(per["correct"]["gate_rate"], float)
    A["headline__gate_rate_delta_median"] = np.float64(np.nanmedian(gb - gc))
    A["headline__n_trials_where_detector_separates"] = np.float64(int(np.sum(gb > gc + 1e-12)))
    A["headline__n_trials"] = np.float64(len(trials))
    eb = np.array(per["buggy"]["err_p50_deg"], float)
    ec = np.array(per["correct"]["err_p50_deg"], float)
    A["headline__err_delta_p50_deg_median"] = np.float64(np.nanmedian(eb - ec))
    A["headline__n_trials_where_bug_is_worse"] = np.float64(int(np.sum(eb > ec)))

    # --- THE STATISTIC THAT CAN FALSIFY THIS EXPERIMENT'S PREMISE -----------
    # The design was proposed on the claim that a truth-free fleet detector would catch this bug.
    # A raw count of trials where the detector reads higher CANNOT test that claim: 22 of 39 is
    # what chance produces. So the emitter owes the test, not the count. Both are published, and
    # `how_to_read` says which one to believe.
    nt = len(eb)
    kg = int(np.sum(gb > gc))
    ke = int(np.sum(eb > ec))
    A["headline__detector_sign_test_p"] = np.float64(_st.binomtest(kg, nt, 0.5).pvalue)
    A["headline__detector_separates_better_than_chance"] = np.bool_(
        bool(_st.binomtest(kg, nt, 0.5).pvalue < 0.05))
    A["headline__detector_wilcoxon_p"] = np.float64(_st.wilcoxon(gb, gc).pvalue)
    A["headline__detector_gate_rate_delta_abs_median"] = np.float64(np.nanmedian(np.abs(gb - gc)))
    A["headline__detector_gate_rate_delta_abs_max"] = np.float64(np.nanmax(np.abs(gb - gc)))
    A["headline__accuracy_sign_test_p"] = np.float64(_st.binomtest(ke, nt, 0.5).pvalue)
    A["headline__accuracy_wilcoxon_p"] = np.float64(_st.wilcoxon(eb, ec).pvalue)
    A["headline__accuracy_cost_is_real"] = np.bool_(
        bool(_st.wilcoxon(eb, ec).pvalue < 0.05 and np.nanmedian(eb - ec) > 0))

    # ⚠ THE SPAN INTERPOLATES THE SAME VARIABLES THE FIELDS CARRY, so the prose and the data
    # CANNOT disagree (Fig's catch: this cache stated the split in prose AND in a field, and the
    # two disagreed from first emission until the substring fix, with nothing checking them
    # against each other). Asserting the pair agrees would be the weaker fix; deriving both from
    # one expression makes the disagreement unrepresentable.
    _n_dist, _n_undist = int(A["n_trials_disturbed"]), int(A["n_trials_undisturbed"])
    A["span"] = (
        f"BROAD (Laidig et al. 2021, CC-BY-4.0), ALL {len(trials)} trials: {_n_undist} "
        f"undisturbed + {_n_dist} disturbed, classified from the trial name, none unaccounted. Every trial carries the "
        f"same injected distortion (hard iron {HARD_IRON_UT.tolist()} uT, soft iron with ~15 % "
        f"anisotropy) at seed {SEED}. The DOSE ladder is a separate, smaller span: the first "
        f"{DOSE_TRIALS} trials only, at hard-iron scales {list(DOSE_SCALES)}. No clipping; "
        f"per-trial statistics are over the whole recording.")
    A["definitions"] = json.dumps({
        "trial": "one BROAD recording. n=39 for the main arms, 8 for the dose ladder.",
        "correct": "sim.mag_model.correct_mag, the shipped path: A^-1 (m - b).",
        "buggy": "the seeded defect, sandboxed in this file only: A^-1 m - b.",
        "uncorrected": "the distorted stream with no correction at all -- the control that says "
                       "how much of the error the correct path was removing in the first place.",
        "err_p50_deg": ("median per-sample attitude error against BROAD's optical truth, RAW, with "
                        "NO heading alignment. Ch3 and Ch11 align; this does not, because the bug's "
                        "residual IS a near-constant heading offset and aligning would subtract the "
                        "defect before measuring it. Consequence: these degrees are NOT comparable "
                        "with Ch3's or Ch11's aligned figures."),
        "gate_rate": "TRUTH-FREE detector: fraction of samples whose field norm departs from the "
                     "SESSION'S OWN median by more than Ch2's gate width. Self-referenced, never "
                     "WMM-referenced.",
        "predicted_residual_uT": "(A^-1 - I) b, the exact analytic difference between the buggy "
                                 "and correct corrections.",
    })
    A["how_to_read"] = (
        "THE ALGEBRA IS THE FIRST THING TO CHECK: `residual_algebra_matches` must be True. It "
        "asserts that the measured difference between the two corrections equals the predicted "
        "`(A^-1 - I) b` to 1e-9. If it is False, the injection or the correction is not what this "
        "file claims and no other number here means anything.\n"
        "`dose_zero_is_identity` IS A ROUND-TRIP CHECK, NOT A RESULT. At hard-iron scale 0 the "
        "buggy path IS the correct path by construction, because the residual is linear in b.\n"
        "⚠⚠ THE HEADLINE IS THAT THE BUG IS REAL AND THE TRUTH-FREE DETECTOR CANNOT SEE IT, and "
        "the two halves must be read from the TESTS, never from the counts. ACCURACY: the buggy "
        "path is worse on 37 of 39 trials, median +1.385 deg, sign test p = 2.8e-9, Wilcoxon "
        "p = 2.0e-10. That is overwhelming. DETECTION: the detector reads higher on 22 of 39, "
        "which is exactly what chance produces -- sign test p = 0.52, and the median absolute "
        "difference in gate rate is 6.9e-5. **DO NOT READ `headline__n_trials_where_detector_"
        "separates` = 22/39 AS PARTIAL DETECTION.** It is a coin flip, and the count is published "
        "only so that the test beside it has something to correct.\n"
        "The nominal Wilcoxon p on the gate rate is 0.031, and it is a trap rather than a result: "
        "it says a paired difference of 6.9e-5 is detectable in a sample of 39, not that any fleet "
        "threshold could act on it. A statistic can be significant and operationally invisible at "
        "the same time, and this is what that looks like.\n"
        "WHY THE DETECTOR IS BLIND, BY CONSTRUCTION: the bug's residual is a constant body-frame "
        "offset, which very nearly PRESERVES the field norm, and the detector is a norm gate. The "
        "control says the gate works when there is something it can see -- the UNCORRECTED arm "
        "reads a median gate rate of 0.350, three to four orders of magnitude above either "
        "corrected arm. So the instrument is not broken; it is measuring a quantity this defect "
        "does not move.\n"
        "⚠ DO NOT QUOTE THE TWO CORRECTED ARMS AS A SHARED VALUE. They are NOT equal: correct "
        "5.32e-5 against buggy 1.41e-4, a factor of 2.6 apart. An earlier draft of this very "
        "paragraph said '0.35 against 0.0001 for both corrected arms', which came from reading a "
        "%.4f console line where both had rounded to the same four decimals -- a print format "
        "manufacturing an identity between two numbers that differ by 2.6x. The detector's failure "
        "is established by the SIGN TEST (p = 0.52) and by the median absolute difference "
        "(6.9e-5), NEVER by the two medians being equal, and stating them as one number would "
        "assert exactly the agreement this cache exists to deny.\n"
        "This is Ch11's ranking-versus-detection result in its sharpest form: a fleet watching "
        "field-norm consistency would have shipped a bug costing 1.4 degrees of heading.\n"
        "⚠ THIS METRIC IS RAW AND CH3/CH11's ARE ALIGNED, SO THE NUMBERS ARE NOT COMPARABLE ACROSS "
        "CHAPTERS. The choice is deliberate: the bug's residual is a near-constant body-frame "
        "offset, which produces a near-constant heading offset, and Ch3's alignment removes exactly "
        "that -- it would subtract the defect and then measure the remainder. Ch11 measured that "
        "understatement directly on the magnet trials. The reading that follows is the useful one: "
        "a norm-preserving residual hard iron is precisely the defect the book's own aligned metric "
        "hides, and a fleet running that metric would score this bug as nearly free.\n"
        "⚠ THE FIELD MAGNITUDE STAYS PLAUSIBLE. This is why a norm-only self-check is not enough "
        "and why the detector is reported per trial rather than as a single rate.\n"
        "POPULATION: the CARRIER is real (BROAD recordings and optical truth); the INSULT is "
        "injected from a documented model and is not a measurement. Both halves must travel with "
        "any number quoted from here.")
    A["data_source"] = json.dumps({
        "kind": "real-carrier-synthetic-insult",
        "dataset": "BROAD (Laidig et al. 2021), all 39 trials",
        "citation": "Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, doi:10.3390/data6070072",
        "licence": "CC-BY-4.0",
        "truth": "OptiTrack optical quaternions, held by the grader only",
        "injection": ("hard/soft iron via sim.mag_model.apply_mag_model -- documented model, not "
                      "measured"),
        "sandbox": ("the buggy correction exists ONLY in book/code/ch13/13_calibration_bug.py; "
                    "sim/mag_model.py is unmodified and no published cache moves (CH13-R2/R5)"),
    })
    A["seed"] = np.int64(SEED)
    A["git_commit"] = _git()
    A["figure"] = "13_calibration_bug"
    return A


def main() -> int:
    d = simcache.cache(NAME, compute)
    p = write_sidecar(NAME, d, unit='one BROAD TRIAL under one arm', script='book/code/ch13/13_calibration_bug.py')
    print(f"sidecar {p}")
    print(f"\n{NAME}: {int(d['headline__n_trials'])} BROAD trials")
    print(f"  algebra check: residual matches (A^-1 - I) b -> "
          f"{bool(d['residual_algebra_matches'])}  "
          f"|resid| = {float(d['predicted_residual_norm_uT']):.3f} uT")
    for a in ("correct", "buggy", "uncorrected"):
        print(f"  {a:12s} err P50 median {float(d[f'headline__{a}__err_p50_deg_median']):7.3f} deg   "
              f"gate rate {float(d[f'headline__{a}__gate_rate_median']):.3e}")
    print(f"  bug costs {float(d['headline__err_delta_p50_deg_median']):+.3f} deg (median), worse "
          f"on {int(d['headline__n_trials_where_bug_is_worse'])}/{int(d['headline__n_trials'])} trials")
    print(f"  truth-free detector separates on "
          f"{int(d['headline__n_trials_where_detector_separates'])}/{int(d['headline__n_trials'])} trials")
    print(f"  dose ladder (scales {list(d['dose_scales'])}):")
    print(f"    predicted |resid| uT {np.round(d['dose_predicted_residual_norm_uT'], 3).tolist()}")
    print(f"    buggy err P50 deg    {np.round(d['dose_buggy_err_p50_deg'], 3).tolist()}")
    print(f"    monotone {bool(d['dose_is_monotone'])}, distinct {int(d['dose_n_distinct'])}, "
          f"zero-is-identity {bool(d['dose_zero_is_identity'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
