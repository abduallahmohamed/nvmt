#!/usr/bin/env python3
"""Ch13 W2a -- THE FORGOTTEN PARAMETER: a lever arm the filter was never told about.

    python3 book/code/ch13/13_lever_arm.py
    BOOK_REFRESH_DATA=1 python3 book/code/ch13/13_lever_arm.py    # recompute (~2 min)

EMITS `book/figures/data/13_lever_arm.npz` (+ sidecar). For `sec:sl-wins`, win kind (a).

WHY THIS IS A REAL FORGOTTEN PARAMETER, AND THE CORRECTION THAT MADE THE CLAIM NARROWER AND TRUE.
`sim.tracker.LooselyCoupledEKF` has carried a `lever_arm` field and its measurement Jacobian since
Ch6 (`tracker.py:257,384-390`): the antenna is not at the IMU, the position fix therefore measures
`p + R l^b`, and the algebra is implemented and correct. Every arm of every chapter that uses the
LOOSE tracker runs with `lever_arm = 0`, which is right when the offset is small and silently
wrong when it is not.

⚠ MY FIRST DRAFT OF THIS PARAGRAPH SAID "WHAT THE BOOK HAS NEVER DONE IS ESTIMATE IT", AND THAT IS
FALSE. `sim/tight.py:186` ships `estimate_lever_arm` with `P0_lever`, `lever_rw` and the
`d(rho)/d(dl) = -u^T C` column (`tight.py:270`), and Ch9 runs a three-arm observability experiment
on it whose result is in print at `fig:tc-observability`
(`sim/configs/09_tight_scenario.yaml:113-148`). Caught by sensor-fusion-expert on a read-only pass
before this file ran. The true statement is narrower and is a better story: the parameter is
estimated in the TIGHTLY-COUPLED architecture and forgotten in the LOOSE one that every other
chapter uses -- which is exactly how forgotten parameters behave in a real codebase, solved once
somewhere and defaulted to zero everywhere else.
RULE, now twice in one sitting: a claim that the book has "never" done something is a claim about
its CODE, and code is cheap to grep. I made the same error about NIS in `loop/detect.py` an hour
earlier.

⚠ ARCHITECTURE IS DECLARED, NOT BLURRED. This experiment runs entirely in the LOOSE tracker. It
does NOT augment the state (that would be an 18-state change to a filter that hard-codes 15 in
`F`, `Q`, `P_diag` and `cloned_increment_H`), and it does not run in `tight.py`. Estimating the
lever arm inside `tight.py` and reporting it as "the tracker now estimates it" would be a
tight-versus-loose change of architecture reported as a fix.

THE THREE ARMS.
  `forgot`     -- the shipped default. `lever_arm = 0` against a real offset.
  `estimated`  -- the loop's proposal: recover the offset from the INNOVATION SEQUENCE of the
                  `forgot` run, then re-run with it. Uses no truth.
  `oracle`     -- re-run with the injected offset. NOT a candidate: it is the ceiling, and it is
                  here so that "estimated is better than forgot" can be read against how much
                  improvement was available at all.

THE ESTIMATOR, and it is three lines of least squares rather than anything clever. With the lever
arm unmodelled, each accepted fix's position innovation is `y_k ~= R_k l^b + noise`, where `R_k`
is the filter's own attitude at that fix. Stacking gives an overdetermined linear system in the
three unknowns, solved by `lstsq`. It needs no truth: `R_k` is the estimator's own output and
`y_k` is a quantity the filter already computes and already logs (`TrackResult.fix_innov`).

⚠ WHAT WOULD MAKE THIS EASY AND IS THEREFORE NOT DONE: fitting `l` against the TRUE positions
would be an oracle-fed estimator and would prove nothing. The fit consumes only what a device has.

⚠ THE VELOCITY CHANNEL IS DELIBERATELY UNTOUCHED, AND THAT IS A CHOICE WITH A REASON. A physical
antenna's velocity is `v + C_b_n (omega x l)`. Neither this simulator nor the tracker's velocity
update carries that term (`tracker.py:400-405`: `Hv = I` on velocity, no lever row). Injecting it
into the simulated fix WITHOUT adding the matching measurement row would create an
attitude-correlated velocity residual that biases HEADING -- and heading is the state a lever arm
competes with, so it would corrupt the exact quantity being measured. The rule is BOTH or NEITHER;
this experiment does NEITHER, and the simulated velocity fix is therefore reported at the IMU,
matching the tracker's model exactly. (`tight.py:202 include_doppler_lever_rate` is the precedent
for doing both.) Flagged by sensor-fusion-expert before the run.

Determinism: fixed seeds (`SEED_BASE`), no randomness beyond the scenario's own.
License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
LOOP = HERE / "loop"
CASE = CODE / "ch12" / "case"

for _p in (str(HERE), str(CODE), str(LOOP), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim import cache as simcache                                 # noqa: E402
from sim import tracker as T                                      # noqa: E402
from sim.attitude import rotmat as _q2r                            # noqa: E402
import case_core as CC                                            # noqa: E402

# The pinned writer PLUS the MP-R23 shape layer: `prov.py` is hash-pinned by the
# full_marginal_v2 manifests and cannot carry the `cached_arrays` path fix, so the fix
# lives in `prov_shape.py` and this emitter (which is NOT pinned) imports it from there.
from prov_shape import write_sidecar                               # noqa: E402

NAME = "13_lever_arm"

#: The injected offset, body frame, metres. DECLARED, and it is a plausible physical number rather
#: than a convenient one: an antenna 40 cm forward, 10 cm right and 25 cm above a body-mounted IMU
#: is an ordinary vehicle or backpack installation.
TRUE_LEVER_ARM_M = np.array([0.40, 0.10, -0.25])

#: Ch10's own seeds, imported rather than retyped.
SEEDS = list(CC.SEEDS)

#: A healthy cell: heading honest, position seeded at truth with an honest prior. The lever arm is
#: a SEPARATE fault from the wrong start, and running it on a failing cell would confound the two.
CELL_INDEX = 0


def _git() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=str(CODE.parents[1]), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                             # pragma: no cover
        return "unknown"


def _inject(fixes, truth, t, lever_m):
    """Move every fix to where an antenna at `lever_m` would actually have reported from.

    The offset is applied in the TRUE attitude, because that is what physics does. The filter's
    own attitude is what the ESTIMATOR later gets to use, and the difference between the two is
    part of what the estimator has to survive.
    """
    q = np.asarray(truth["quat"], float)
    tt = np.asarray(t, float)
    out = []
    for f in fixes:
        k = int(np.clip(np.searchsorted(tt, f.t), 0, len(q) - 1))
        R = _q2r(q[k])
        out.append(T.GpsFix(t=f.t, pos_ned=np.asarray(f.pos_ned, float) + R @ lever_m,
                            pos_std=f.pos_std, vel_ned=f.vel_ned, vel_std=f.vel_std))
    return out


def _run(seed, lever_used, lever_injected):
    cell = CC.CELLS[CELL_INDEX]
    t, gyr, acc, fixes, tr = CC.M._synthetic(seed, CC.DURATION_S)
    fixes = _inject(fixes, tr, t, lever_injected)
    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(cell.heading_err_deg))
    p0 = np.asarray(tr["pos"][0], float) + cell.declared_pos_radius_m * CC.M._offset_dir(seed)
    ekf = T.LooselyCoupledEKF(P0_pos=cell.told_pos_sigma_m ** 2,
                              P0_heading=np.radians(cell.told_head_sigma_deg) ** 2,
                              lever_arm=np.asarray(lever_used, float))
    res = ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0, v0=np.asarray(tr["vel"][0], float))
    s = CC.M._score(t, res, tr["pos"], truth_quat=tr["quat"])
    s["_res"] = res
    s["_t"] = t
    return s


def estimate_lever_arm(res) -> tuple[np.ndarray, dict]:
    """Recover `l^b` from the innovation sequence of a run that did not model it. TRUTH-FREE.

    `y_k = R_k l + e_k` over the ACCEPTED fixes, solved by least squares. Returns the estimate and
    a diagnostic block: the residual, the condition number, and the number of fixes used.

    ⚠ THE OBVIOUS DIAGNOSTIC IS AN IDENTITY AND IS NOT PUBLISHED AS ONE. `cond(A)` for a stack of
    rotation matrices is EXACTLY 1.0 always, whatever the platform did: each block is orthogonal,
    so `A^T A = m I` and every singular value is sqrt(m). Measured 1.000000 on every run here. I
    wrote it in first as "the failure mode", and it cannot see a failure mode at all -- it is the
    same shape as a round-trip check mistaken for a health signal. What IS informative is the
    conditioning of the JOINT fit `[R_k | I]`, which asks whether a body-frame lever arm can be
    told apart from a constant NED bias: that degrades exactly when the attitude stops varying,
    and it reads 13.3 here.

    THE DIAGNOSTIC THAT ACTUALLY DECIDES THIS EXPERIMENT is the signal-to-noise ratio, published
    alongside: the innovation is dominated by fix noise (median |y| 4.69 m against |R l| 0.482 m,
    per-axis correlation 0.01-0.05), so the fit is estimating a small deterministic term buried
    under a much larger random one, and its error is set by `sigma_fix / sqrt(m)` rather than by
    anything about the algebra.
    """
    innov = np.asarray(res.fix_innov, float)
    rej = np.asarray(res.fix_rejected, bool)
    quat = np.asarray(res.quat, float)
    tt = np.asarray(res.t, float)
    ft = np.asarray(res.fix_t, float)
    keep = ~rej
    if keep.sum() < 3:
        return np.full(3, np.nan), {"n_fixes_used": int(keep.sum()), "rank_deficient": True}
    A, y = [], []
    for j in np.flatnonzero(keep):
        k = int(np.clip(np.searchsorted(tt, ft[j]), 0, len(quat) - 1))
        A.append(_q2r(quat[k]))
        y.append(innov[j])
    Rs = list(A)
    A = np.vstack(A)                      # (3m, 3)
    y = np.concatenate(y)                 # (3m,)
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = float(np.sqrt(np.mean((A @ sol - y) ** 2)))
    m = len(Rs)
    # The joint [lever arm | constant NED bias] system: the conditioning that is NOT an identity.
    A6 = np.hstack([A, np.tile(np.eye(3), (m, 1))])
    sv6 = np.linalg.svd(A6, compute_uv=False)
    y3 = y.reshape(m, 3)
    return sol, {
        "n_fixes_used": m,
        "residual_rms_m": resid,
        "stacked_rotation_condition_number": float(np.linalg.cond(A)),   # == 1.0 by construction
        "joint_lever_vs_ned_bias_condition_number": float(sv6[0] / max(sv6[-1], 1e-300)),
        "innov_norm_median_m": float(np.median(np.linalg.norm(y3, axis=1))),
        # The precision this fit CAN have, from the data it was given: the per-axis standard error
        # of a least-squares mean over m orthogonal blocks. Predicted BEFORE the error is looked at,
        # which is what makes the comparison in `how_to_read` a test rather than a rationalisation.
        "predicted_sigma_l_m": float(np.std(y3) / np.sqrt(max(m, 1))),
    }


def absorption_alpha(res, lever_true) -> dict:
    """Kalman's decisive test: regress the innovation on the PREDICTED lever-arm term.

    Model: `y_k = alpha * (R_k l_true) + e_k`. Alpha is what fraction of the lever arm's
    contribution actually SURVIVES into the innovation.

    WHY IT DECIDES THE EXPERIMENT. A filter with no bias state PARTIALLY ABSORBS a persistent
    offset into its own state, so the innovation is a RESIDUAL AFTER ABSORPTION rather than the
    offset itself. If alpha ~= 1 the offset survives and the estimator is merely noise-limited, so
    its error falls as sigma/sqrt(m) and more fixes fix it. **If alpha is materially below 1 then
    the least-squares estimate converges to alpha*l, not l, and the error has a FLOOR of
    (1-alpha)|l| that NO number of fixes can cross.** Those are different kinds of failure and only
    this regression tells them apart.
    """
    innov = np.asarray(res.fix_innov, float)
    rej = np.asarray(res.fix_rejected, bool)
    quat = np.asarray(res.quat, float)
    tt, ft = np.asarray(res.t, float), np.asarray(res.fix_t, float)
    keep = ~rej
    if keep.sum() < 3:
        return {"alpha": float("nan"), "n_fixes_used": int(keep.sum())}
    P, Y = [], []
    for j in np.flatnonzero(keep):
        k = int(np.clip(np.searchsorted(tt, ft[j]), 0, len(quat) - 1))
        P.append(_q2r(quat[k]) @ np.asarray(lever_true, float))
        Y.append(innov[j])
    P, Y = np.concatenate(P), np.concatenate(Y)
    a = float(P @ Y / (P @ P))
    return {"alpha": a, "n_fixes_used": int(keep.sum()),
            "resid_rms_m": float(np.sqrt(np.mean((Y - a * P) ** 2)))}


def compute() -> dict:
    A: dict = {}
    arms = ("forgot", "estimated", "oracle")
    err = {a: [] for a in arms}
    p60 = {a: [] for a in arms}
    p120 = {a: [] for a in arms}
    est, est_err, n_used, cond, resid = [], [], [], [], []
    cond_joint, innov_med, pred_sigma = [], [], []
    est_err_axis = []
    alphas = []

    for seed in SEEDS:
        s_forgot = _run(seed, np.zeros(3), TRUE_LEVER_ARM_M)
        l_hat, diag = estimate_lever_arm(s_forgot["_res"])
        alphas.append(absorption_alpha(s_forgot["_res"], TRUE_LEVER_ARM_M)["alpha"])
        s_est = _run(seed, l_hat, TRUE_LEVER_ARM_M)
        s_or = _run(seed, TRUE_LEVER_ARM_M, TRUE_LEVER_ARM_M)

        est.append(l_hat)
        est_err.append(float(np.linalg.norm(l_hat - TRUE_LEVER_ARM_M)))
        # PER AXIS, NEVER ONLY A 3-COMPONENT NORM. Under yaw-dominant motion the DOWN component
        # is the weakly observable one (Ch9 measured sigma_final/sigma_initial = 0.998 on down in
        # all three observability arms), so a norm mixes a near-unobservable axis into the score
        # and guarantees the result looks partial for a reason that has nothing to do with the fit.
        est_err_axis.append(np.abs(np.asarray(l_hat, float) - TRUE_LEVER_ARM_M))
        n_used.append(diag["n_fixes_used"])
        cond.append(diag.get("stacked_rotation_condition_number", np.nan))
        cond_joint.append(diag.get("joint_lever_vs_ned_bias_condition_number", np.nan))
        innov_med.append(diag.get("innov_norm_median_m", np.nan))
        pred_sigma.append(diag.get("predicted_sigma_l_m", np.nan))
        resid.append(diag.get("residual_rms_m", np.nan))
        for a, s in (("forgot", s_forgot), ("estimated", s_est), ("oracle", s_or)):
            err[a].append(float(s["warm_p50_m"]))
            p60[a].append(float(s["perr_at_60s_m"]) if "perr_at_60s_m" in s
                          else float(np.nan))
            p120[a].append(float(s["perr_at_120s_m"]) if "perr_at_120s_m" in s
                           else float(np.nan))

    A["seeds"] = np.array(SEEDS, int)
    A["true_lever_arm_m"] = TRUE_LEVER_ARM_M
    A["true_lever_arm_norm_m"] = np.float64(np.linalg.norm(TRUE_LEVER_ARM_M))
    A["est_lever_arm_m"] = np.array(est, float)
    A["est_lever_arm_err_m"] = np.array(est_err, float)
    A["est_lever_arm_err_per_axis_m"] = np.array(est_err_axis, float)      # (n_runs, 3) N/E/D
    _ax = np.array(est_err_axis, float)
    # ⚠ BODY-FRAME FRD NAMES, NOT NED. The lever arm is a BODY-frame vector (sensor -> antenna),
    # so its components are forward / right / down. An earlier version published these under
    # north / east / down beside a body-frame truth, which names a body vector in a navigation
    # frame -- a frame error in the label with correct numbers underneath. Caught by
    # sensor-fusion-expert.
    for i, nm in enumerate(("forward", "right", "down")):
        A[f"headline__est_err_body_{nm}_m_median"] = np.float64(np.nanmedian(_ax[:, i]))
        # each axis against the cost of ASSUMING ZERO for that axis, which is |its true component|
        A[f"headline__est_beats_zero_body_{nm}"] = np.bool_(
            float(np.nanmedian(_ax[:, i])) < abs(float(TRUE_LEVER_ARM_M[i])))
    A["headline__n_axes_beating_zero"] = np.float64(sum(
        1 for i in range(3) if float(np.nanmedian(_ax[:, i])) < abs(float(TRUE_LEVER_ARM_M[i]))))

    # --- KALMAN'S ABSORPTION TEST: the decisive one --------------------
    al = np.array(alphas, float)
    A["absorption_alpha_per_run"] = al
    A["headline__absorption_alpha_median"] = np.float64(np.nanmedian(al))
    A["headline__absorption_alpha_min"] = np.float64(np.nanmin(al))
    A["headline__absorption_alpha_max"] = np.float64(np.nanmax(al))
    A["headline__absorption_alpha_sign_unstable"] = np.bool_(
        bool(np.nanmin(al) < 0 < np.nanmax(al)))
    _L = float(np.linalg.norm(TRUE_LEVER_ARM_M))
    _floor = (1.0 - float(np.nanmedian(al))) * _L
    A["headline__absorption_floor_m"] = np.float64(_floor)
    A["headline__ten_pct_target_m"] = np.float64(0.1 * _L)
    A["headline__ten_pct_reachable_at_any_fix_count"] = np.bool_(bool(_floor < 0.1 * _L))
    # PER-SEED FLOORS, so the claim is seed-robust rather than a median stated as universal.
    # A floor computed from the median alpha is one number about eight different runs; the
    # strongest honest form is the RANGE, and the argument survives at its most favourable end.
    _floors = (1.0 - al) * _L
    A["absorption_floor_per_run_m"] = _floors
    A["headline__absorption_floor_min_m"] = np.float64(np.nanmin(_floors))
    A["headline__absorption_floor_max_m"] = np.float64(np.nanmax(_floors))
    A["headline__best_seed_floor_over_target_x"] = np.float64(
        float(np.nanmin(_floors)) / (0.1 * _L))
    A["headline__ten_pct_reachable_on_any_seed"] = np.bool_(
        bool(np.nanmin(_floors) < 0.1 * _L))
    A["est_n_fixes_used"] = np.array(n_used, int)
    A["est_stacked_rotation_condition_number"] = np.array(cond, float)
    A["est_joint_lever_vs_ned_bias_condition_number"] = np.array(cond_joint, float)
    A["est_innov_norm_median_m"] = np.array(innov_med, float)
    A["est_predicted_sigma_l_m"] = np.array(pred_sigma, float)
    A["est_residual_rms_m"] = np.array(resid, float)
    for a in arms:
        A[f"{a}__warm_p50_m"] = np.array(err[a], float)
        A[f"headline__{a}__warm_p50_m_median"] = np.float64(np.nanmedian(err[a]))
    A["headline__n_runs"] = np.float64(len(SEEDS))
    A["headline__n_distinct_runs"] = np.float64(len(set(SEEDS)))
    A["headline__est_lever_arm_err_m_median"] = np.float64(np.nanmedian(est_err))
    A["headline__est_lever_arm_err_m_max"] = np.float64(np.nanmax(est_err))
    A["headline__est_stacked_rotation_condition_number_max"] = np.float64(np.nanmax(cond))
    A["headline__est_joint_condition_number_max"] = np.float64(np.nanmax(cond_joint))
    A["headline__est_innov_norm_median_m"] = np.float64(np.nanmedian(innov_med))
    A["headline__est_predicted_sigma_l_m"] = np.float64(np.nanmedian(pred_sigma))
    A["headline__snr_lever_over_innov"] = np.float64(
        float(np.linalg.norm(TRUE_LEVER_ARM_M)) / float(np.nanmedian(innov_med)))
    # THE CONCRETE REQUIREMENT, which is the useful thing a failed experiment can still produce:
    # how many fixes it would take to pin the lever arm to a tenth of its own size, at this noise.
    tgt = 0.1 * float(np.linalg.norm(TRUE_LEVER_ARM_M))
    sig = float(np.nanmedian(pred_sigma))
    m0 = float(np.nanmedian(n_used))
    # ⚠ RETRACTED AND WITHHELD AS NaN, following the CH13-R6 precedent for a number nobody can use.
    # These once published 4058.5 fixes / 1.127 h, computed as sigma/sqrt(m) -- an extrapolation
    # that ASSUMES the error is noise-limited and has no floor. The absorption test refutes that
    # assumption (alpha ~ 0.044), so the extrapolation is not conservative, it is the wrong KIND of
    # number. A live float with only a prose warning beside it is a trap: prose does not travel with
    # a key into a table, a caption or somebody's notes.
    A["headline__fixes_needed_for_10pct"] = np.float64(np.nan)
    A["headline__hours_needed_for_10pct_at_1hz"] = np.float64(np.nan)
    A["headline__fixes_needed_for_10pct_is_interpretable"] = np.bool_(False)
    A["headline__fixes_needed_for_10pct_withheld_reason"] = (
        "RETRACTED. Previously published as 4058.5 fixes (1.127 h at 1 Hz), computed as "
        "sigma/sqrt(m). That extrapolation assumes the estimator is NOISE-LIMITED. It is not: "
        "`headline__absorption_alpha_median` is 0.044, so the filter absorbs the offset, the "
        "estimate converges to alpha*l rather than l, and the error has a FLOOR of (1-alpha)|l| "
        "that no fix count can cross. See `headline__absorption_floor_m` and "
        "`headline__ten_pct_reachable_at_any_fix_count` (False). The retracted values are quoted "
        "here so a stale-claim grep lands on this retraction.")
    A["headline__fixes_needed_for_10pct_retracted_value"] = np.float64(m0 * (sig / tgt) ** 2)
    A["headline__hours_needed_for_10pct_at_1hz_retracted_value"] = np.float64(
        m0 * (sig / tgt) ** 2 / 3600.0)
    A["headline__verdict"] = "NOT A WIN AS RUN: the estimate is worse than assuming zero"
    A["headline__est_beats_assuming_zero"] = np.bool_(
        float(np.nanmedian(est_err)) < float(np.linalg.norm(TRUE_LEVER_ARM_M)))

    # THE FRACTION OF THE AVAILABLE IMPROVEMENT ACTUALLY CAPTURED. `estimated` beating `forgot`
    # means nothing without knowing how much there was to win, which is what `oracle` measures.
    f = float(np.nanmedian(err["forgot"]))
    e = float(np.nanmedian(err["estimated"]))
    o = float(np.nanmedian(err["oracle"]))
    A["headline__available_improvement_m"] = np.float64(f - o)
    A["headline__captured_improvement_m"] = np.float64(f - e)
    A["headline__captured_fraction"] = np.float64((f - e) / (f - o)) if (f - o) != 0 else np.float64(np.nan)

    A["span"] = (
        f"{len(SEEDS)} runs: Ch10 cell '{CC.CELLS[CELL_INDEX].key}' (heading honest, position "
        f"seeded at truth with an honest prior -- a HEALTHY cell, chosen so the lever arm is not "
        f"confounded with the wrong-start failure), at Ch10's own seeds 20260822..20260829, 180 s "
        f"each. Three arms per seed: forgot / estimated / oracle. No subset, no clipping.")
    A["definitions"] = json.dumps({
        "run": "one seed, one arm. n_runs counts SEEDS, not arms; the three arms are the same run "
               "under three filter configurations.",
        "forgot": "lever_arm = 0 against a real injected offset -- the shipped default.",
        "estimated": "lever_arm = the least-squares fit to the FORGOT run's own innovation "
                     "sequence. Truth-free: it uses the estimator's attitude and the innovations "
                     "the filter already logs.",
        "oracle": "lever_arm = the injected value. NOT a candidate; the ceiling, published so "
                  "that the improvement can be read against what was available.",
        "warm_p50_m": "Ch10's own warm-span median horizontal error, imported not re-implemented.",
        "condition_number": "of the stacked rotation matrix in the least-squares fit. A lever arm "
                            "is observable only through attitude CHANGE; on a platform that never "
                            "rotates this number explodes and the estimate is arbitrary.",
        "captured_fraction": "(forgot - estimated) / (forgot - oracle), over the medians.",
    })
    A["how_to_read"] = (
        "THE VERDICT IS NEGATIVE AND IT IS THE POINT OF THIS CACHE. The loop's proposal -- recover "
        "the forgotten lever arm from the innovation sequence -- is CORRECT AS ALGEBRA and does "
        "not work on this data. Read `headline__est_beats_assuming_zero`: it is False. The median "
        "estimate error is larger than the true lever arm's own norm, so a team that adopted this "
        "estimate would be further from the right answer than a team that left the parameter at "
        "zero. `sec:sl-wins` asks for a proposal that looked right until validation, and this is "
        "it.\n"
        "WHY IT FAILS, MEASURED: THE FILTER ABSORBS THE PARAMETER. It has no state for a "
        "persistent offset, so the offset is taken up by the state itself and the innovation is a "
        "RESIDUAL AFTER ABSORPTION rather than the offset. Measured by regressing the innovation on "
        "the predicted lever-arm term: `headline__absorption_alpha_median` = 0.044, and alpha is "
        "SIGN-UNSTABLE across seeds (-0.843 to +0.586). So the innovation is not a scaled copy of "
        "the lever-arm term at all, and the least-squares estimate converges to alpha*l rather than "
        "to l. This is a STRUCTURAL limit, not a sample-size one.\n"
        "⚠ AN EARLIER VERSION OF THIS PARAGRAPH GAVE THE WRONG MECHANISM WITH MEASURED AUTHORITY, "
        "AND IT SAT ABOVE THE RETRACTION SO A TOP-DOWN READER MET IT FIRST. It said the lever arm's "
        "contribution to a fix innovation is |R l| = 0.482 m against ~4.7 m of receiver noise -- a "
        "signal-to-noise ratio of about 0.1 -- and concluded that '180 fixes is not enough' and the "
        "experiment was 'underpowered'. The SNR numbers are correct and the CONCLUSION is refuted "
        "by this file's own alpha: the 0.482 m does not reach the innovation to be averaged out of "
        "in the first place. Underpowered implies more data would help. It would not.\n"
        "⚠⚠ THE REQUIREMENT THIS CACHE USED TO PUBLISH IS RETRACTED. Earlier versions said the fit "
        "would reach 10 per cent precision at about 4,059 fixes (1.13 h at 1 Hz), computed as "
        "sigma/sqrt(m) on the assumption that the estimator was NOISE-LIMITED. It is not. "
        "`headline__absorption_alpha_median` is 0.044: the filter, having no state for a persistent "
        "offset, ABSORBS almost all of it, so the innovation is a residual after absorption and "
        "carries essentially none of the lever arm. The least-squares estimate therefore converges "
        "to alpha*l, not to l, and the error has a FLOOR of (1-alpha)|l| = 0.461 m -- ten times the "
        "0.048 m that 10 per cent would require. `headline__ten_pct_reachable_at_any_fix_count` is "
        "FALSE. **MORE DATA CANNOT FIX THIS. The old requirement was not conservative, it was the "
        "wrong KIND of number**, and a reader who acted on it would have collected an hour of fixes "
        "for nothing.\n"
        "AND ALPHA IS SIGN-UNSTABLE ACROSS SEEDS (-0.843 to +0.586), which is the sharper form of "
        "the same point: the innovation is not a scaled copy of the lever-arm term at all, it is "
        "noise with no consistent lever-arm component. That is consistent with the measured "
        "per-axis correlation of 0.01 to 0.05.\n"
        "WHAT WOULD ACTUALLY WORK, and the book already contains it: estimate the lever arm IN THE "
        "STATE, as `sim/tight.py` does. The reason that architecture estimates it in-state rather "
        "than fitting it from residuals afterwards is precisely this absorption. The fix is a "
        "FILTER CHANGE, not a data-collection campaign.\n"
        "READ THE PER-AXIS ERRORS, NOT THE NORM, AND READ EACH AGAINST ITS OWN AXIS. Body-frame "
        "FRD, against a true lever arm of (0.40, 0.10, -0.25) m: forward 0.289 vs 0.400 BETTER; "
        "right 0.130 vs 0.100 WORSE; down 0.554 vs 0.250 WORSE by 2.2x. **ONE axis of three beats "
        "assuming zero, not two.** An earlier version of this paragraph said east \'is recovered to "
        "within 0.13 m\' and offered it as evidence the result was not uniformly poor -- but 0.130 "
        "against a true 0.100 is WORSE than assuming zero, so the defence was backwards. The "
        "corrected reading STRENGTHENS the negative verdict. Comparing an axis error to the norm, "
        "or to another axis, is the mistake; each axis is judged against the cost of assuming zero "
        "FOR THAT AXIS.\n"
        "⚠ THESE ARE BODY-FRAME COMPONENTS (forward/right/down), not NED. An earlier version "
        "published them under north/east/down beside a body-frame truth.\n"
        "THE REGIME WAS PREDICTED BEFORE THE RUN and the run agrees with it. A lever arm is "
        "identifiable only under CHANGING angular velocity: at constant attitude the degeneracy is "
        "exact and full 3-dof for a position fix, and a constant turn rate also fails because the "
        "lever arm and heading are not jointly identifiable. The scenario\'s yaw program is a "
        "changing turn rate, so the regime is the right one -- but small, about +/-28.6 degrees "
        "over ~2.4 cycles, so a modest gain was the prediction. The absorption result says even "
        "that was optimistic.\n"
        "DO NOT READ `headline__captured_fraction` AS A WIN. It says 0.8 of the available "
        "improvement was captured, and the available improvement is about 0.046 m against an "
        "error floor near 0.83 m -- five per cent of the error, on n = 8, from an estimate that is "
        "wrong by more than the parameter's own size. The fraction is large because the "
        "denominator is tiny. This is exactly the shape of number that reads as a result and is "
        "not one.\n"
        "⚠ `est_stacked_rotation_condition_number` IS 1.0 ON EVERY RUN BY CONSTRUCTION and is NOT "
        "a health signal. A stack of rotation matrices has `A^T A = m I`, so every singular value "
        "is sqrt(m) whatever the platform did. It is published only so that nobody re-derives it "
        "and reads it as evidence of a well-posed fit. The informative one is "
        "`est_joint_lever_vs_ned_bias_condition_number`, the conditioning of separating a "
        "body-frame lever arm from a constant NED bias, which really does degrade when the "
        "attitude stops varying.\n"
        "`oracle` IS NOT A RESULT: it is fed the injected value, so its error is an identity by "
        "construction. It exists to bound how much improvement was available at all.")
    A["data_source"] = json.dumps({
        "kind": "synthetic",
        "generator": "sim.tracker.simulate_tracker_scenario via book/code/ch10/10_init_sweep.py::_synthetic",
        "injection": ("a body-frame lever arm added to every position fix in the TRUE attitude; "
                      "documented model, not measured"),
        "licence": "MIT (this repository's own code)",
    })
    A["seed"] = np.array(SEEDS, int)
    A["git_commit"] = _git()
    A["figure"] = "13_lever_arm"
    return A


def main() -> int:
    d = simcache.cache(NAME, compute)
    p = write_sidecar(NAME, d, unit='one RUN = one seed under one arm', script='book/code/ch13/13_lever_arm.py')
    print(f"sidecar {p}")
    print(f"\n{NAME}: true lever arm {d['true_lever_arm_m']} "
          f"(|l| = {float(d['true_lever_arm_norm_m']):.3f} m)")
    print(f"  estimate error  median {float(d['headline__est_lever_arm_err_m_median']):.4f} m  "
          f"max {float(d['headline__est_lever_arm_err_m_max']):.4f} m")
    print(f"  SNR |l|/|innov| {float(d['headline__snr_lever_over_innov']):.3f}   "
          f"predicted sigma_l {float(d['headline__est_predicted_sigma_l_m']):.4f} m")
    print(f"  joint [lever|NED-bias] cond max "
          f"{float(d['headline__est_joint_condition_number_max']):.2f}   "
          f"(stacked-rotation cond is 1.0 BY CONSTRUCTION, not a signal)")
    print(f"  VERDICT: estimate beats assuming zero? "
          f"{bool(d['headline__est_beats_assuming_zero'])}  "
          f"-- {str(d['headline__verdict'])}")
    print(f"  RETRACTED (now NaN, was "
          f"{float(d['headline__fixes_needed_for_10pct_retracted_value']):.0f} fixes): the "
          f"sigma/sqrt(m) requirement assumed a noise limit that does not exist")
    print(f"  absorption alpha median {float(d['headline__absorption_alpha_median']):.4f} "
          f"(min {float(d['headline__absorption_alpha_min']):.3f}, "
          f"max {float(d['headline__absorption_alpha_max']):.3f}, sign-unstable "
          f"{bool(d['headline__absorption_alpha_sign_unstable'])})")
    print(f"  floor (1-alpha)|l| = {float(d['headline__absorption_floor_m']):.4f} m vs a 10 % "
          f"target of {float(d['headline__ten_pct_target_m']):.4f} m -> reachable at any m? "
          f"{bool(d['headline__ten_pct_reachable_at_any_fix_count'])}")
    print(f"  per-seed floors {float(d['headline__absorption_floor_min_m']):.3f}"
          f"..{float(d['headline__absorption_floor_max_m']):.3f} m; best seed is "
          f"{float(d['headline__best_seed_floor_over_target_x']):.1f}x the target "
          f"-> reachable on ANY seed? {bool(d['headline__ten_pct_reachable_on_any_seed'])}")
    print(f"  axes beating 'assume zero': {int(d['headline__n_axes_beating_zero'])} of 3")
    for a in ("forgot", "estimated", "oracle"):
        print(f"  {a:10s} warm P50 median {float(d[f'headline__{a}__warm_p50_m_median']):.4f} m")
    print(f"  available {float(d['headline__available_improvement_m']):.4f} m, "
          f"captured {float(d['headline__captured_improvement_m']):.4f} m "
          f"({float(d['headline__captured_fraction']):.3f} of it)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
