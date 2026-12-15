#!/usr/bin/env python3
"""Ch10 cold start -- the initial-condition sweep ("both cases": a good cold start and
a wrong one), `sec:cs-initial-condition` / `sec:cs-wrong-init`.

Ch6 (`sec:ot-coldstart`, `06_tracker_benchmark.py:98-104`) ships ONE point of this
picture: a 120 deg heading error with a 10/10 m offset, on synthetic exact truth.
This script turns that one operating point into a sweep, on the SAME estimator, and
adds the two axes the chapter's argument actually needs:

  (1) HOW WRONG the initial condition is        -- heading error, and position error
      at the named precision tiers of CH10-R3 (city / street / side-of-street / lane);
  (2) HOW CONFIDENT the filter is that it is right -- an honest P0 matched to the
      error, an over-confident P0, and an under-confident one.

The two are crossed deliberately, because the chapter's claim is that they are not
the same failure. A wrong-but-humble initial condition is washed out by the evidence;
a wrong-and-certain one makes the filter REFUSE the evidence that would fix it, and
the mechanism is visible in the count of gate rejections during the transient.

The grid is allowed to contain a cell that never recovers within the record. It does
(see `never_recovers_*`), and that cell is printed rather than hidden -- Maestro
ruling CH10-R3, "the wrong-init demo MAY be the ugly non-recovering cell".

DATA, and what each half can and cannot show (the pairing IS the chapter's argument
in miniature -- Tracer's scan Sec.4):
  SYNTHETIC (`sim.tracker.simulate_tracker_scenario`, exact injected truth) -- the only
    arm whose ERROR can be scored against truth, so it carries settle time, heading
    error, and the transient NEES/NIS against chi-square bounds.
  ULISS S1/TEST_01 + S2/TEST_06 (real handheld pedestrian, Etalab 2.0) -- real position
    error against the INDEPENDENT foot-mounted reference. ULISS has no attitude truth,
    so this half reports the filter's REPORTED heading sigma and never a heading error.

Run:  python3 book/code/ch10/10_init_sweep.py        [NVMT_FAST=1]
Emits: book/figures/data/10_init_sweep{,_fast}.npz + .prov.json
"""
import json
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent                      # book/code
sys.path.insert(0, str(CODE))
from sim import cache, metrics                                   # noqa: E402
from sim import tracker as T                                     # noqa: E402

DATA_DIR = cache.DATA_DIR                    # where this script WRITES (NVMT_DATA_DIR-aware)
IN_DIR = CODE.parent / "figures" / "data"    # where the committed ULISS route caches are
# Read and write are deliberately different directories. `NVMT_DATA_DIR` exists so a test
# or a scratch regeneration cannot re-publish a committed cache; it must not also hide the
# read-only INPUT caches, or a redirected run silently skips the real-data arm and reports
# a synthetic-only result under the same name.
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""
SEED = 20260822

# --------------------------------------------------------------------------
# ONE set of definitions, published into the cache. Every number below comes
# through the single evaluator `_score`; nothing is re-derived anywhere else.
# --------------------------------------------------------------------------
SETTLE_THRESH_M = 5.0        # same threshold Ch6's `_cold_start_settle` uses
SETTLE_SIGMA_MULT = 2.0      # ... and the same "and the covariance agrees" clause
SETTLE_HOLD_S = 30.0         # NEW: it must STAY settled this long (Tracer's fix to
                             # Ch6's "good to the end of the record", which lets a
                             # late outage inflate the settle time of an init that
                             # had already converged)
TRANSIENT_S = 60.0           # the cold-start window every transient metric is over
WARM_START_S = 60.0          # the steady span, scored SEPARATELY so a wrong init
                             # cannot hide inside a whole-track percentile

# CH10-R3's named precision tiers, as prior-position error RADII. These are the
# swept independent variable -- STIPULATED scales chosen to sit at the tier the name
# denotes, NOT measured accuracies of any positioning system. The one with a source
# behind it is `street`: Place Lab reports 20-30 m median for an 802.11/GSM beacon
# database (LaMarca 2005), so 30 m is the tier's pessimistic edge. Nova owns the
# prose tier table; if she assigns different radii, change them HERE and nowhere else.
TIERS = {           # name -> prior position error radius (m)
    "truth":           0.0,
    "lane":            1.5,
    "side_of_street":  5.0,
    "street":         30.0,
    "city":         2000.0,
}

# How confident the filter is told to be about that prior. `honest` sizes P0 from the
# error actually injected (the only choice that makes the initial NEES ~ 1 by
# construction); the other two are the two ways to lie about it.
POS_TRUST = {       # name -> (sigma_m or None meaning "honest, from the tier radius")
    "honest":          None,
    "overconfident":   1.0,
    "underconfident":  2000.0,
}
HEADING_ERRS_DEG = [0.0, 30.0, 90.0, 180.0]
HEAD_TRUST = {      # name -> heading 1-sigma the filter starts with (deg)
    "honest":          None,     # matched to the injected error (floored, see below)
    "overconfident":   5.0,
    "underconfident":  180.0,
}
HONEST_HEADING_FLOOR_DEG = 5.0   # an "honest" P0 for a 0 deg error is not 0 deg: the
                                 # seed still carries the tilt-compensation error, so
                                 # the honest prior is floored rather than degenerate.

# The three windows the transient-consistency LADDER is reported over (reported heading
# sigma, heading error, and the two error/sigma ratios). They are stated ONCE here, every
# rung is computed from them, and the explanatory `nees_excursion_cause` string is
# GENERATED from the computed rungs -- see the comment at the emission site. Until
# 2026-08-22 the rungs and the three correlations were hand-typed literals inside that
# string, which is the defect class this book pays for most (Judge MF2).
NEES_LADDER_WINDOWS_S = ((0.0, 20.0), (20.0, 30.0), (40.0, 52.0))
# Which trust arm the quoted ladder and the top-level correlation keys are taken from.
# All three arms are published per-arm; the honest arm is the one the prose quotes
# because its P0 is the one matched to the injected error.
NEES_LADDER_ARM = "honest"


# --------------------------------------------------------------------------
def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


def settle_time_s(t, perr, sig_pos, thresh_m=SETTLE_THRESH_M,
                  hold_s=SETTLE_HOLD_S):
    """THE settle definition for this chapter, and the only one.

    The first time the horizontal position error is below `thresh_m` AND the filter's
    own reported 1-sigma agrees (a filter that reports a tight covariance while it is
    still far away is lying, not converged) AND it STAYS that way for the next
    `hold_s` seconds. Returns NaN when it never happens -- NaN is the honest value for
    a cell that never recovers, and it is what `never_recovers` counts.

    The hold clause is the fix to Ch6's `_cold_start_settle`, which required the track
    to stay good to the END OF THE RECORD: on a long track a late GNSS outage inflates
    the settle time of an initialization that had converged in seconds.
    """
    t = np.asarray(t, float)
    ok = np.asarray(perr, float) < thresh_m
    if sig_pos is not None:
        ok &= np.asarray(sig_pos, float) < SETTLE_SIGMA_MULT * thresh_m
    if not ok.any():
        return float("nan")
    n = ok.size
    # next_bad[i] = index of the first NOT-ok sample at or after i (n if none), so the
    # hold test is one comparison per candidate instead of a rescan.
    next_bad = np.empty(n + 1, int)
    next_bad[n] = n
    for i in range(n - 1, -1, -1):
        next_bad[i] = i if not ok[i] else next_bad[i + 1]
    for i in np.flatnonzero(ok):
        end_t = t[i] + hold_s
        # `j` is one past the last sample inside the hold window; when the record ends
        # before the window does, the whole remaining record must be ok (j == n).
        j = n if end_t > t[-1] else int(np.searchsorted(t, end_t, side="right"))
        if next_bad[i] >= j:
            return float(t[i])
    return float("nan")


def _pct(a, q):
    a = np.asarray(a, float)
    return float(np.percentile(a, q)) if a.size else float("nan")


def _yaw_rad(quats):
    """Yaw (heading) in radians from a (n, 4) w-first quaternion array. ONE definition,
    used by the evaluator and by the transient-consistency block, so the grids and the
    excursion ladder can never disagree about what "heading" means."""
    q = np.asarray(quats, float)
    return np.arctan2(2 * (q[:, 0] * q[:, 3] + q[:, 1] * q[:, 2]),
                      1 - 2 * (q[:, 2] ** 2 + q[:, 3] ** 2))


def _heading_error_deg(est_quat, truth_quat):
    """Wrapped absolute heading error in degrees. ONE definition (see `_yaw_rad`)."""
    d = _yaw_rad(est_quat) - _yaw_rad(truth_quat)
    return np.degrees(np.abs((d + np.pi) % (2 * np.pi) - np.pi))


def _head_sigma_deg(var_head):
    """The filter's own reported heading 1-sigma in degrees, from the error-state
    covariance diagonal (index 8). Clipped at zero: a negative diagonal is a loss of
    positive definiteness, counted and published separately by `_score`, never silently
    NaN'd. ONE definition, shared by the evaluator and the excursion ladder."""
    return np.degrees(np.sqrt(np.clip(np.asarray(var_head, float), 0.0, None)))


def _score(t, res, truth_pos_xy, truth_quat=None, t_truth=None):
    """THE evaluator. Every arm -- synthetic or real, every cell of every grid --
    is scored here and nowhere else, so no two numbers in this cache can disagree
    about what "settle" or "transient" means (my banked ONE-EVALUATOR rule).

    `truth_pos_xy` is horizontal truth on the grid `t_truth` (defaults to `t`).
    `truth_quat` is optional; when absent (every real arm, because ULISS has no
    attitude reference) the heading-error keys come back NaN and the reported
    heading sigma is published instead.
    """
    t = np.asarray(t, float)
    tt = t if t_truth is None else np.asarray(t_truth, float)
    est_xy = np.stack([np.interp(tt, t, res.pos[:, 0]),
                       np.interp(tt, t, res.pos[:, 1])], axis=1)
    perr = np.linalg.norm(est_xy - np.asarray(truth_pos_xy, float)[:, :2], axis=1)
    # A NEGATIVE variance on the diagonal is not a rounding artifact, it is the filter's
    # covariance having lost positive-definiteness -- which happens in exactly the cells
    # this sweep is about (a huge P0 plus a 180 deg error violates the error-state's
    # small-angle linearization). Count it and publish the count rather than letting a
    # NaN propagate silently into a percentile.
    var_pos = np.interp(tt, t, res.P_diag[:, 0] + res.P_diag[:, 1])
    var_head = np.interp(tt, t, res.P_diag[:, 8])
    n_neg = int((var_pos < 0).sum() + (var_head < 0).sum())
    sig_pos = np.sqrt(np.clip(var_pos, 0.0, None))
    sig_head = _head_sigma_deg(var_head)

    trans = tt <= TRANSIENT_S
    warm = tt > WARM_START_S
    out = {
        "settle_s": settle_time_s(tt, perr, sig_pos),
        "trans_p50_m": _pct(perr[trans], 50), "trans_p90_m": _pct(perr[trans], 90),
        "trans_max_m": float(perr[trans].max()) if trans.any() else float("nan"),
        "warm_p50_m": _pct(perr[warm], 50), "warm_p90_m": _pct(perr[warm], 90),
        "warm_max_m": float(perr[warm].max()) if warm.any() else float("nan"),
        "final_err_m": float(perr[-1]),
        "sig_head_deg_at_0": float(sig_head[0]),
        "sig_head_deg_at_transient_end": float(sig_head[trans][-1]) if trans.any() else float("nan"),
        "sig_head_deg_final": float(sig_head[-1]),
        "n_negative_variance_samples": float(n_neg),
    }
    # gate rejections DURING the transient: the mechanism by which over-confidence
    # becomes permanent (the filter refuses the very measurements that would fix it)
    fix_t = np.asarray(res.fix_t, float)
    rej = np.asarray(res.fix_rejected, bool)
    in_trans = fix_t <= TRANSIENT_S
    out["n_fixes_transient"] = int(in_trans.sum())
    out["n_rejected_transient"] = int((rej & in_trans).sum())
    out["frac_rejected_transient"] = (float((rej & in_trans).sum() / max(in_trans.sum(), 1)))
    out["n_rejected_total"] = int(rej.sum())

    if truth_quat is not None:
        herr = _heading_error_deg(res.quat, truth_quat)
        out["_head_err_deg"] = herr
        out["head_err_deg_at_0"] = float(herr[0])
        out["head_err_deg_at_transient_end"] = float(
            herr[t <= TRANSIENT_S][-1]) if (t <= TRANSIENT_S).any() else float("nan")
        out["head_err_deg_final"] = float(herr[-1])
        # heading settle: |heading error| < 10 deg held for the same window. No
        # covariance clause -- `sig_pos` is None because the sigma being checked in the
        # position version is the POSITION sigma, and pairing it with a heading error
        # would be a different quantity wearing the same name.
        out["head_settle_s"] = settle_time_s(t, herr, None, thresh_m=10.0)
    else:
        for k in ("head_err_deg_at_0", "head_err_deg_at_transient_end",
                  "head_err_deg_final", "head_settle_s"):
            out[k] = float("nan")
    out["_perr"] = perr
    out["_t"] = tt
    out["_sig_head_deg"] = sig_head
    return out


# --------------------------------------------------------------------------
# the two data arms
# --------------------------------------------------------------------------
def _synthetic(seed, duration_s):
    return T.simulate_tracker_scenario(duration_s=duration_s, seed=seed)


def _offset_dir(k):
    """A deterministic but non-degenerate direction for the injected position error,
    so a tier is not measured along one lucky axis. Golden-angle spaced."""
    a = 2.39996323 * k
    return np.array([np.cos(a), np.sin(a), 0.0])


def run_synth_cell(heading_err_deg, head_trust, pos_tier, pos_trust, seed, duration_s,
                   gate_chi2="default", retain_pv_covariance=False):
    """One cell on the synthetic arm: inject the stated initial-condition error, tell
    the filter the stated (honest / over / under) confidence, run, score."""
    t, gyr, acc, fixes, tr = _synthetic(seed, duration_s)
    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(heading_err_deg))

    r_m = TIERS[pos_tier]
    p0 = np.asarray(tr["pos"][0], float) + r_m * _offset_dir(seed)
    v0 = np.asarray(tr["vel"][0], float)

    h_sig = HEAD_TRUST[head_trust]
    if h_sig is None:
        h_sig = max(abs(heading_err_deg), HONEST_HEADING_FLOOR_DEG)
    p_sig = POS_TRUST[pos_trust]
    if p_sig is None:
        p_sig = max(r_m, 1.0)

    kw = {} if gate_chi2 == "default" else {"gate_chi2": gate_chi2}
    ekf = T.LooselyCoupledEKF(P0_pos=p_sig**2,
                              P0_heading=np.radians(h_sig)**2, **kw)
    res = ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0, v0=v0,
                  retain_pv_covariance=retain_pv_covariance)
    s = _score(t, res, tr["pos"], truth_quat=tr["quat"])
    s["_res"] = res
    s["_truth"] = tr
    return s


def run_uliss_cell(npz, heading_err_deg, head_trust, pos_tier, pos_trust, seed):
    """One cell on a real ULISS route. Truth is the foot-mounted reference, aligned
    into NED ONCE against the GNSS FIXES -- which are exogenous to every arm -- and
    never against an arm's own estimate. Aligning per-arm would let the rigid fit
    absorb the very initial-position offset this sweep injects, handicapping nothing
    and measuring nothing (the selection-by-one-arm trap, playbook Sec.7)."""
    t = np.asarray(npz["imu_t_s"], float)
    acc = np.asarray(npz["imu_accel_ms2"], float) * T.ULISS_FLU_TO_FRD
    gyr = np.asarray(npz["imu_gyro_rads"], float) * T.ULISS_FLU_TO_FRD
    fixes = [T.GpsFix(t=float(npz["gnss_t_s"][k]), pos_ned=npz["gnss_pos_ned_m"][k],
                      pos_std=npz["gnss_pos_std_m"][k],
                      vel_ned=npz["gnss_vel_ned_ms"][k],
                      vel_std=np.full(3, float(npz["gnss_vel_std_ms"][k])))
             for k in range(len(npz["gnss_t_s"]))]
    foot_t = np.asarray(npz["foot_t_s"], float)
    foot_xy = np.stack([npz["foot_x_m"], npz["foot_y_m"]], axis=1).astype(float)
    keep = (foot_t >= t[0]) & (foot_t <= t[-1])           # clip truth to the inertial record
    foot_t, foot_xy = foot_t[keep], foot_xy[keep]
    gx = np.stack([np.interp(foot_t, npz["gnss_t_s"], npz["gnss_pos_ned_m"][:, 0]),
                   np.interp(foot_t, npz["gnss_t_s"], npz["gnss_pos_ned_m"][:, 1])], axis=1)
    truth_xy = T.align_trajectory_2d(foot_xy, gx)

    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(heading_err_deg))
    r_m = TIERS[pos_tier]
    p0 = np.asarray(fixes[0].pos_ned, float) + r_m * _offset_dir(seed)
    h_sig = HEAD_TRUST[head_trust]
    if h_sig is None:
        h_sig = max(abs(heading_err_deg), HONEST_HEADING_FLOOR_DEG)
    p_sig = POS_TRUST[pos_trust]
    if p_sig is None:
        p_sig = max(r_m, 1.0)
    cfg = dict(T.ULISS_REAL_CFG)
    ekf = T.LooselyCoupledEKF(P0_pos=p_sig**2, P0_heading=np.radians(h_sig)**2, **cfg)
    res = ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0, v0=fixes[0].vel_ned)
    s = _score(t, res, truth_xy, truth_quat=None, t_truth=foot_t)
    s["_res"] = res
    return s


# --------------------------------------------------------------------------
def _agg(cells, key):
    """Median over seeds, NaN-aware, and a count of how many seeds produced NaN
    (i.e. never settled) so a median is never quoted without its population."""
    v = np.array([c[key] for c in cells], float)
    n_nan = int(np.isnan(v).sum())
    med = float(np.nanmedian(v)) if n_nan < v.size else float("nan")
    return med, n_nan, v


def _window_mean(t, y, w):
    """Mean of `y` over the half-open time window `w = (t0, t1)`."""
    k = (np.asarray(t, float) >= w[0]) & (np.asarray(t, float) < w[1])
    return float(np.mean(np.asarray(y, float)[k])) if k.any() else float("nan")


def _excursion_diagnostics(ens, nees_hi, transient_s=TRANSIENT_S,
                           windows=NEES_LADDER_WINDOWS_S):
    """Every quantity the band-excursion account ASSERTS, measured from one trust arm's
    ensemble curves. Nothing here is typed by hand and nothing is re-derived elsewhere:
    the emitted scalars, the chapter's ladder and the generated `nees_excursion_cause`
    sentence all come out of this one dict (Judge MF2, 2026-08-22).

    Definitions, because two of them have a defensible alternative that gives a
    different number and the reader is owed the choice:
      * a ladder rung is the mean of the ENSEMBLE-MEAN curve over the window -- i.e. the
        seeds are averaged first, then time. `err/sigma` is the RATIO OF THOSE TWO WINDOW
        MEANS, not the window mean of the per-sample ratio: the per-sample form is
        dominated by the samples where the reported sigma is momentarily smallest and
        reads 2.54 against 1.79 in the first window, which would overstate the very
        effect this ladder exists to size.
      * the correlations are Pearson coefficients between the ensemble NEES curve and the
        ensemble companion curve, over the TRANSIENT only (t <= transient_s). Over the
        full record the heading correlation collapses towards zero, because the recovery
        the coefficient is about is finished by then -- so the window is part of the
        claim and is published beside it.
    """
    t = np.asarray(ens["t"], float)
    keep = t <= transient_s
    out = {}
    for name, key in (("heading_error", "head_err_deg"), ("speed", "speed_ms"),
                      ("turn_rate", "turn_rate_dps")):
        out[f"corr_with_{name}"] = float(
            np.corrcoef(ens["nees"][keep], ens[key][keep])[0, 1])
    for i, w in enumerate(windows, start=1):
        sig = _window_mean(t, ens["head_sigma_deg"], w)
        her = _window_mean(t, ens["head_err_deg"], w)
        ver = _window_mean(t, ens["vel_err_ms"], w)
        vsg = _window_mean(t, ens["vel_sigma_ms"], w)
        out[f"w{i}_head_sigma_deg"] = sig
        out[f"w{i}_head_err_deg"] = her
        out[f"w{i}_head_err_over_sigma"] = her / sig
        # both DENOMINATORS ship as their own keys -- a ratio whose denominator is not
        # published cannot be audited (my banked rule, 2026-07-29c)
        out[f"w{i}_vel_err_ms"] = ver
        out[f"w{i}_vel_sigma_ms"] = vsg
        out[f"w{i}_vel_err_over_sigma"] = ver / vsg
    above = keep & (ens["nees"] > nees_hi)
    out["first_above_band_s"] = float(t[above][0]) if above.any() else float("nan")
    out["last_above_band_s"] = float(t[above][-1]) if above.any() else float("nan")
    out["frac_above_band"] = float(above[keep].mean())
    ipk = int(np.argmax(ens["nees"][keep]))
    out["peak_t_s"] = float(t[keep][ipk])
    out["peak_nees"] = float(ens["nees"][keep][ipk])
    # "no turn reversal at the peak" was an assertion; make it a distance. A reversal is
    # a sign change of the TRUTH yaw rate, so it is a property of the scenario, not of
    # any filter arm.
    yr = np.asarray(ens["truth_yaw_rate_dps"], float)[keep]
    tk = t[keep]
    idx = np.nonzero(np.sign(yr[:-1]) * np.sign(yr[1:]) < 0)[0]
    t_rev = 0.5 * (tk[idx] + tk[idx + 1])
    out["n_turn_reversals_in_transient"] = float(t_rev.size)
    out["nearest_turn_reversal_to_peak_s"] = (
        float(np.min(np.abs(t_rev - out["peak_t_s"]))) if t_rev.size else float("nan"))
    out["max_fix_interval_s"] = float(ens["max_fix_interval_s"])
    return out


def compute_transient_diagnostics(n_mc=None,dur=None):
    """Only the existing three-trust NEES ensemble, with matching full P_pv."""
    n_mc = (2 if FAST else 8) if n_mc is None else n_mc
    dur = (90. if FAST else 180.) if dur is None else dur
    arrays = {}
    # ---------------- the drawn transient: NEES/NIS over the cold start ------
    # Consistency is taught on exact truth (CH6-R5). Three trust levels at a fixed
    # 90 deg heading error, ensemble NEES over the same seeds.
    print("\nTRANSIENT CONSISTENCY -- ensemble NEES (pos+vel, dof 6) over the cold start")
    # EVERY companion series the excursion diagnosis needs is collected HERE, in the same
    # loop that builds the NEES curve, on the same seeds and the same time grid. The
    # ladder rungs, the three correlations, the peak location and the fix-interval check
    # are then COMPUTED from these arrays (`_ladder`, below) and the explanatory string is
    # generated from the computed values. Nothing in this block is typed by hand.
    nees_curves, nis_means, ens_series = {}, {}, {}
    for tr_name in HEAD_TRUST:
        runs, nis_all, comp = [], [], {}
        t_ref, max_fix_gap = None, 0.0
        for s in range(n_mc):
            c = run_synth_cell(90.0, tr_name, "truth", "honest", SEED + s, dur, retain_pv_covariance=True)
            res, tru = c["_res"], c["_truth"]
            t_ref = tru["t"]
            err6 = np.concatenate([res.pos - tru["pos"], res.vel - tru["vel"]], axis=1)
            cov6 = res.P_pv
            runs.append(metrics.nees(err6, cov6))
            nis_all.append(res.nis[np.asarray(res.fix_t) <= TRANSIENT_S])
            # companion series, all on `t_ref`
            v_err = np.linalg.norm(res.vel - tru["vel"], axis=1)
            v_sig = np.sqrt(np.clip(res.P_diag[:, 3] + res.P_diag[:, 4]
                                    + res.P_diag[:, 5], 0.0, None))
            yaw_true = np.unwrap(_yaw_rad(tru["quat"]))
            dt = np.gradient(np.asarray(t_ref, float))
            for k, v in (("head_err_deg", c["_head_err_deg"]),
                         ("head_sigma_deg", _head_sigma_deg(res.P_diag[:, 8])),
                         ("vel_err_ms", v_err),
                         ("vel_sigma_ms", v_sig),
                         ("speed_ms", np.linalg.norm(tru["vel"], axis=1)),
                         ("turn_rate_dps", np.degrees(np.abs(np.gradient(yaw_true) / dt))),
                         ("truth_yaw_rate_dps", np.degrees(np.gradient(yaw_true) / dt))):
                comp.setdefault(k, []).append(np.asarray(v, float))
            ft = np.asarray(res.fix_t, float)
            ft = ft[ft <= TRANSIENT_S]
            if ft.size > 1:
                max_fix_gap = max(max_fix_gap, float(np.diff(ft).max()))
        m = min(len(a) for a in runs)
        arrays[f"nees_runs__{tr_name}"] = np.stack([a[:m] for a in runs])
        ens = arrays[f"nees_runs__{tr_name}"].mean(0)
        keep = t_ref[:m] <= TRANSIENT_S
        nees_curves[tr_name] = (t_ref[:m][keep], ens[keep])
        nis_means[tr_name] = float(np.concatenate(nis_all).mean())
        ens_series[tr_name] = {"t": np.asarray(t_ref[:m], float), "nees": ens,
                               "max_fix_interval_s": max_fix_gap}
        for k, v in comp.items():
            ens_series[tr_name][k] = np.stack([a[:m] for a in v]).mean(0)
        print(f"  {tr_name:>15}: NEES at t=0 {ens[0]:9.2f}   median over transient "
              f"{np.median(ens[keep]):8.2f}   final {ens[keep][-1]:7.2f}   "
              f"NIS mean {nis_means[tr_name]:7.2f}")
    nees_lo, nees_hi = metrics.chi2_consistency_bounds(6, n_mc)
    nis_lo, nis_hi = metrics.chi2_consistency_bounds(3, 60)
    print(f"  chi-square bounds: NEES (dof 6, n={n_mc}) [{nees_lo:.2f}, {nees_hi:.2f}]; "
          f"NIS (dof 3, n=60) [{nis_lo:.2f}, {nis_hi:.2f}]")

    excursion = {arm: _excursion_diagnostics(ens_series[arm], nees_hi)
                 for arm in HEAD_TRUST}
    for arm, d in excursion.items():
        for k, v in d.items():
            arrays[f"nees_excursion__{arm}__{k}"] = np.float64(v)
    arrays["nees_ladder_window_bounds_s"] = np.array(NEES_LADDER_WINDOWS_S, float)
    arrays["nees_ladder_arm"] = NEES_LADDER_ARM

    # The top-level (un-suffixed) correlation keys are the arm the prose quotes. They
    # keep the names Ch10's `% KEY:` comments already cite; only their PROVENANCE
    # changed -- from a hand-typed literal to this computation.
    L = excursion[NEES_LADDER_ARM]
    arrays["nees_excursion_corr_with_heading_error"] = np.float64(L["corr_with_heading_error"])
    arrays["nees_excursion_corr_with_speed"] = np.float64(L["corr_with_speed"])
    arrays["nees_excursion_corr_with_turn_rate"] = np.float64(L["corr_with_turn_rate"])
    arrays["nees_excursion_max_fix_interval_s"] = np.float64(L["max_fix_interval_s"])

    _wins = " / ".join(f"{a:.0f}-{b:.0f}" for a, b in NEES_LADDER_WINDOWS_S)
    _lad = lambda key, nd: " -> ".join(  # noqa: E731  (a formatter, not logic)
        f"{L[f'w{i}_{key}']:.{nd}f}" for i in range(1, len(NEES_LADDER_WINDOWS_S) + 1))
    _t_lo = min(excursion[a]["first_above_band_s"] for a in HEAD_TRUST)
    _t_hi = max(excursion[a]["last_above_band_s"] for a in HEAD_TRUST)
    arrays["nees_excursion_cause"] = (
        f"Descriptive transient diagnostic, not a causal identification: {n_mc} independent seeds at a 90 degree heading initialization error. "
        f"For {NEES_LADDER_ARM}, full position-velocity NEES peaks at {L['peak_t_s']:.2f}s. "
        f"Pearson correlations over the transient: heading error {L['corr_with_heading_error']:+.4f}, "
        f"speed {L['corr_with_speed']:+.4f}, turn rate {L['corr_with_turn_rate']:+.4f}. "
        f"Maximum fix interval {L['max_fix_interval_s']:.3f}s; nearest truth yaw-rate reversal {L['nearest_turn_reversal_to_peak_s']:.3f}s from the peak. "
        f"Window means ({_wins}s): heading sigma {_lad('head_sigma_deg',2)}deg; heading error {_lad('head_err_deg',2)}deg; "
        f"heading error/sigma {_lad('head_err_over_sigma',3)}; velocity error/sigma {_lad('vel_err_over_sigma',3)}. "
        "These associations alone neither establish an attitude-to-velocity causal mechanism nor rule out every alternative. "
        "The nominal ensemble band uses independent seeds; successive time points are correlated.")
    print("\n  BAND-EXCURSION DIAGNOSIS (computed, not typed):")
    for arm in HEAD_TRUST:
        d = excursion[arm]
        print(f"    {arm:>15}: corr(NEES, head_err) {d['corr_with_heading_error']:+.4f}  "
              f"speed {d['corr_with_speed']:+.4f}  turn {d['corr_with_turn_rate']:+.4f}  "
              f"peak {d['peak_t_s']:5.1f} s  above band "
              f"{d['first_above_band_s']:5.1f}-{d['last_above_band_s']:5.1f} s")
        print(f"    {'':>15}  sigma " + " -> ".join(
            f"{d[f'w{i}_head_sigma_deg']:.2f}" for i in (1, 2, 3))
            + "   err " + " -> ".join(f"{d[f'w{i}_head_err_deg']:.2f}" for i in (1, 2, 3))
            + "   e/s " + " -> ".join(
                f"{d[f'w{i}_head_err_over_sigma']:.2f}" for i in (1, 2, 3))
            + "   v e/s " + " -> ".join(
                f"{d[f'w{i}_vel_err_over_sigma']:.2f}" for i in (1, 2, 3)))

    for tr_name, (tc, ens) in nees_curves.items():
        arrays[f"fig_nees_t_s__{tr_name}"] = np.asarray(tc, float)
        arrays[f"fig_nees_ens__{tr_name}"] = np.asarray(ens, float)
        arrays[f"nees_ens_at_t0__{tr_name}"] = np.float64(ens[0])
        arrays[f"nees_ens_median_transient__{tr_name}"] = np.float64(np.median(ens))
        arrays[f"nees_ens_final_transient__{tr_name}"] = np.float64(ens[-1])
        arrays[f"nis_mean_transient__{tr_name}"] = np.float64(nis_means[tr_name])
    arrays["nees_chi2_lo"] = np.float64(nees_lo)
    arrays["nees_chi2_hi"] = np.float64(nees_hi)
    arrays["nis_chi2_lo"] = np.float64(nis_lo)
    arrays["nis_chi2_hi"] = np.float64(nis_hi)

    arrays['nees_definition'] = 'Full 6x6 posterior position-velocity marginal at the same output epoch as the scored error; descriptive correlated-time summaries, independent seed ensemble.'
    return arrays


def main():
    n_mc = 2 if FAST else 8
    dur = 90.0 if FAST else 180.0
    arrays = {}
    print(f"Ch10 init sweep  (FAST={FAST}, n_mc={n_mc}, synthetic duration={dur:.0f} s)")

    # ---------------- GRID A: heading error x heading-P0 trust ---------------
    print("\nGRID A -- synthetic, heading error x P0 trust "
          "(position at truth, honest position P0)")
    print("  READ THIS GRID ON THE HEADING COLUMNS. With position seeded at truth and a")
    print("  1 Hz position fix, the POSITION error never leaves the sensor accuracy floor,")
    print("  so `settle_s` is 0 in every cell by construction -- that is not convergence,")
    print("  it is the loosely-coupled tracker's cold start living in the heading channel")
    print("  (the same finding Ch6's real route reports).  `head_settle_s` is |heading")
    print("  error| < 10 deg held 30 s.")
    print(f"{'head_err':>9} {'trust':>15} | {'head_e_t0':>10} {'head_set_s':>11} "
          f"{'head_e_60s':>11} {'head_e_end':>11} {'sighead_60s':>12} {'pos_settle':>11}")
    print("  (`head_e_t0` is the CHECK that the x-axis of this whole experiment is real: "
          "it must\n   equal the requested heading error. It is what the 2026-08-22 "
          "init_attitude_ned fix bought.)")
    a_settle, a_rows = [], []
    for he in HEADING_ERRS_DEG:
        for tr_name in HEAD_TRUST:
            cells = [run_synth_cell(he, tr_name, "truth", "honest", SEED + s, dur)
                     for s in range(n_mc)]
            med_settle, n_never, _ = _agg(cells, "settle_s")
            row = {"heading_err_deg": he, "trust": tr_name,
                   "settle_s_median": med_settle, "n_never_settled": n_never,
                   "n_seeds": n_mc}
            for k in ("trans_p50_m", "trans_p90_m", "trans_max_m", "warm_p50_m",
                      "warm_p90_m", "head_err_deg_at_0",
                      "head_err_deg_at_transient_end",
                      "head_err_deg_final", "head_settle_s",
                      "frac_rejected_transient", "n_rejected_transient", "n_negative_variance_samples",
                      "sig_head_deg_at_0", "sig_head_deg_at_transient_end"):
                m, nn, _ = _agg(cells, k)
                row[k + "_median"] = m
                if nn:
                    row[k + "_n_nan"] = nn
            # the honest prior is DEGENERATE with one of the two liars at the ends of
            # the heading grid, and saying so is cheaper than letting a reader discover
            # two identical rows and assume a bug: at 0 deg injected error the honest
            # prior is the 5 deg floor, which IS the over-confident level; at 180 deg it
            # is 180 deg, which IS the under-confident level (180 deg is the maximum
            # meaningful heading uncertainty, so there is nothing looser to ask for).
            dup = None
            if tr_name == "honest" and he == 0.0:
                dup = "overconfident"
            elif tr_name == "honest" and he == 180.0:
                dup = "underconfident"
            row["duplicate_of_by_construction"] = dup or ""
            a_rows.append(row)
            a_settle.append(med_settle)
            assert abs(row["head_err_deg_at_0_median"] - he) < 1.0, (
                f"injected heading error is {row['head_err_deg_at_0_median']:.3f} deg but "
                f"{he} deg was requested -- the sweep's own x-axis is wrong")
            print(f"{he:9.0f} {tr_name:>15} | {row['head_err_deg_at_0_median']:10.2f} "
                  f"{row['head_settle_s_median']:11.2f} "
                  f"{row['head_err_deg_at_transient_end_median']:11.2f} "
                  f"{row['head_err_deg_final_median']:11.2f} "
                  f"{row['sig_head_deg_at_transient_end_median']:12.2f} "
                  f"{med_settle:11.2f}"
                  + (f"   [== {dup} by construction]" if dup else ""))

    # ---------------- GRID B: position tier x position-P0 trust --------------
    print("\nGRID B -- synthetic, prior-position tier x P0 trust "
          "(heading seeded correctly, honest heading P0)")
    print(f"{'tier':>16} {'radius_m':>9} {'trust':>15} | {'settle_s':>9} "
          f"{'trans_p50':>10} {'trans_max':>10} {'warm_p50':>9} {'rej/fix':>9}")
    b_rows = []
    for tier in TIERS:
        for tr_name in POS_TRUST:
            cells = [run_synth_cell(0.0, "honest", tier, tr_name, SEED + s, dur)
                     for s in range(n_mc)]
            med_settle, n_never, _ = _agg(cells, "settle_s")
            row = {"tier": tier, "tier_radius_m": TIERS[tier], "trust": tr_name,
                   "settle_s_median": med_settle, "n_never_settled": n_never,
                   "n_seeds": n_mc}
            for k in ("trans_p50_m", "trans_p90_m", "trans_max_m", "warm_p50_m",
                      "warm_p90_m", "frac_rejected_transient",
                      "n_rejected_transient", "final_err_m",
                      "n_negative_variance_samples"):
                m, nn, v = _agg(cells, k)
                row[k + "_median"] = m
                row[k + "_min"] = float(np.nanmin(v)) if np.isfinite(v).any() else float("nan")
                row[k + "_max"] = float(np.nanmax(v)) if np.isfinite(v).any() else float("nan")
                if nn:
                    row[k + "_n_nan"] = nn
            b_rows.append(row)
            print(f"{tier:>16} {TIERS[tier]:9.1f} {tr_name:>15} | {med_settle:9.2f} "
                  f"{row['trans_p50_m_median']:10.2f} {row['trans_max_m_median']:10.2f} "
                  f"{row['warm_p50_m_median']:9.2f} "
                  f"{row['n_rejected_transient_median']:4.0f}/"
                  f"{row['frac_rejected_transient_median']*100:4.0f}%")

    # ---------------- GRID C: the ugly corner, both wrong AND certain --------
    print("\nGRID C -- the wrong-init corner: 180 deg heading + a city-scale position "
          "prior, crossed with trust")
    print(f"{'head_trust':>15} {'pos_trust':>15} | {'settle_s':>9} {'trans_max':>10} "
          f"{'warm_p50':>9} {'final_m':>10} {'rejected':>9}")
    c_rows = []
    for htr in HEAD_TRUST:
        for ptr in POS_TRUST:
            cells = [run_synth_cell(180.0, htr, "city", ptr, SEED + s, dur)
                     for s in range(n_mc)]
            med_settle, n_never, _ = _agg(cells, "settle_s")
            row = {"head_trust": htr, "pos_trust": ptr,
                   "settle_s_median": med_settle, "n_never_settled": n_never,
                   "n_seeds": n_mc}
            for k in ("trans_max_m", "warm_p50_m", "warm_max_m", "final_err_m",
                      "n_rejected_transient", "frac_rejected_transient",
                      "head_err_deg_final", "n_negative_variance_samples"):
                m, nn, v = _agg(cells, k)
                row[k + "_median"] = m
                # This corner is where the gate death-spiral lives, and a death spiral
                # is a heavy-tailed quantity: a median over a handful of seeds is not a
                # measurement of it (my own n=1 rule). The spread ships beside it.
                row[k + "_min"] = float(np.nanmin(v)) if np.isfinite(v).any() else float("nan")
                row[k + "_max"] = float(np.nanmax(v)) if np.isfinite(v).any() else float("nan")
            row["duplicate_of_by_construction"] = (
                "head_trust=underconfident (at a 180 deg error the honest heading prior "
                "IS 180 deg)" if htr == "honest" else "")
            c_rows.append(row)
            print(f"{htr:>15} {ptr:>15} | {med_settle:9.2f} {row['trans_max_m_median']:10.1f} "
                  f"{row['warm_p50_m_median']:9.2f} {row['final_err_m_median']:10.2f} "
                  f"{row['n_rejected_transient_median']:9.0f}")

    # ---------------- MECHANISM: is it the wrong prior, or the gate? ---------
    # The grids above show over-confident POSITION priors diverging by kilometres, and
    # non-monotonically in the size of the error, which no "the prior was wrong" story
    # explains. `sim.tracker._update` says why: the velocity update is nested INSIDE
    # `if not rejected`, so a fix whose POSITION innovation fails the Mahalanobis gate
    # also throws away that fix's VELOCITY measurement -- and velocity aiding is what
    # makes heading observable. An over-confident position prior therefore starves the
    # filter of the heading information it needs, which is a coupling between the
    # chapter's two halves, not a position problem.
    #
    # Asserting that would be a story. Re-running the same cells with the gate DISABLED
    # measures it: if the divergence is the prior, it survives; if it is the gate
    # refusing the cure, it disappears.
    print("\nMECHANISM -- the same over-confident cells with the Mahalanobis gate "
          "DISABLED.\n  Everything else identical. The gate is Ch6's; nothing here "
          "changes it, this arm exists\n  only to size how much of the divergence it "
          "accounts for.")
    print(f"{'cell':>34} {'gate':>9} | {'settle_s':>9} {'trans_p50':>10} "
          f"{'warm_p50':>11} {'final_m':>11} {'head_e_end':>11}")
    mech_rows = []
    mech_cells = [("street_overconfident", 0.0, "honest", "street", "overconfident"),
                  ("city_overconfident", 0.0, "honest", "city", "overconfident"),
                  ("h180_city_overconfident", 180.0, "honest", "city", "overconfident")]
    for label, he, htr, tier, ptr in mech_cells:
        for gate_name, gate in (("on (16.27)", "default"), ("OFF", None)):
            cells = [run_synth_cell(he, htr, tier, ptr, SEED + s, dur, gate_chi2=gate)
                     for s in range(n_mc)]
            row = {"cell": label, "gate": gate_name}
            for k in ("settle_s", "trans_p50_m", "warm_p50_m", "final_err_m",
                      "head_err_deg_final", "n_rejected_transient",
                      "n_negative_variance_samples"):
                m, nn, v = _agg(cells, k)
                row[k + "_median"] = m
                row[k + "_min"] = float(np.nanmin(v)) if np.isfinite(v).any() else float("nan")
                row[k + "_max"] = float(np.nanmax(v)) if np.isfinite(v).any() else float("nan")
                if nn:
                    row[k + "_n_nan"] = nn
            mech_rows.append(row)
            print(f"{label:>34} {gate_name:>9} | {row['settle_s_median']:9.2f} "
                  f"{row['trans_p50_m_median']:10.2f} {row['warm_p50_m_median']:11.2f} "
                  f"{row['final_err_m_median']:11.2f} "
                  f"{row['head_err_deg_final_median']:11.2f}")

    arrays.update(compute_transient_diagnostics(n_mc,dur))

    # ---------------- REAL: the same sweep on two ULISS routes ---------------
    print("\nREAL -- ULISS, position error against the foot reference. "
          "No attitude truth here, so the heading column is the filter's REPORTED sigma.")
    print("  WARNING FOR WHOEVER QUOTES THIS TABLE: on a real route `head_off` is an "
          "OFFSET applied to an\n  ARBITRARY seed heading, not a heading ERROR. The 0 deg "
          "row is not a correct heading; it is\n  the body-x-projected-off-Down convention, "
          "and the per-route line above says how far out\n  that is. A 90 or 180 deg row "
          "beating the 0 deg row means the offset happened to point\n  the seed nearer the "
          "truth -- it does NOT mean a wrong heading helps.")
    routes = {"S1_TEST_01": "06_uliss_track_real", "S2_TEST_06": "07_uliss_route_real"}
    if FAST:
        routes = {"S1_TEST_01": "06_uliss_track_real"}
    r_rows = []
    print(f"{'route':>11} {'head_off':>9} {'trust':>15} {'tier':>16} | {'settle_s':>9} "
          f"{'trans_p50':>10} {'warm_p50':>9} {'sig_head_60s':>13} {'rejected':>9}")
    for rname, cname in routes.items():
        p = IN_DIR / f"{cname}.npz"
        if not p.exists():
            raise FileNotFoundError(
                f"{p} is missing. It is a committed origin cache; rebuild it with "
                f"ULISS_ROOT set (book/code/06_tracker_benchmark.py). Raising rather "
                f"than skipping: a silent skip would publish a synthetic-only cache "
                f"under a name whose span claims a real route.")
        z = np.load(p, allow_pickle=True)

        # HOW WRONG IS THE ARBITRARY SEED? On the synthetic arm `heading_err_deg` is a
        # known error, because truth exists. On a real route it is an OFFSET applied to
        # an arbitrary seed: with no magnetometer, `init_attitude_ned` picks the body x
        # axis projected off Down as "North" (tracker.py:121-124), so the seed heading is
        # a property of how the walker was holding the device, not of the world. That
        # arbitrary choice IS the cold-start heading error (Tracer's scan Sec.2).
        #
        # It is measurable: once the pedestrian is moving, the GNSS velocity gives a
        # course over ground. The 0.5 m/s floor is the in-motion-alignment threshold the
        # SPAN practitioner documentation states, and it is the reason this technique
        # does nothing for a pedestrian who starts from standing.
        acc0 = np.asarray(z["imu_accel_ms2"], float)[0] * T.ULISS_FLU_TO_FRD
        Cq = T.rotmat(T.init_attitude_ned(acc0))
        seed_yaw = float(np.degrees(np.arctan2(Cq[1, 0], Cq[0, 0])))
        vne = np.asarray(z["gnss_vel_ned_ms"], float)[:, :2]
        spd = np.linalg.norm(vne, axis=1)
        k_mov = int(np.argmax(spd > 0.5)) if (spd > 0.5).any() else -1
        if k_mov >= 0:
            cog = float(np.degrees(np.arctan2(vne[k_mov, 1], vne[k_mov, 0])))
            t_mov = float(z["gnss_t_s"][k_mov])
            d_seed = float((cog - seed_yaw + 180.0) % 360.0 - 180.0)
        else:
            cog, t_mov, d_seed = float("nan"), float("nan"), float("nan")
        print(f"  [{rname}] arbitrary seed heading {seed_yaw:+.1f} deg; first GNSS course "
              f"over ground above 0.5 m/s is {cog:+.1f} deg at t={t_mov:.1f} s; the seed is "
              f"{abs(d_seed):.1f} deg out.")
        arrays[f"real_{rname}__seed_heading_deg"] = np.float64(seed_yaw)
        arrays[f"real_{rname}__first_moving_course_deg"] = np.float64(cog)
        arrays[f"real_{rname}__first_moving_t_s"] = np.float64(t_mov)
        arrays[f"real_{rname}__seed_heading_error_deg"] = np.float64(abs(d_seed))
        arrays[f"real_{rname}__in_motion_speed_floor_ms"] = np.float64(0.5)

        combos = [(0.0, "honest", "truth"), (0.0, "overconfident", "truth"),
                  (90.0, "honest", "truth"), (90.0, "overconfident", "truth"),
                  (180.0, "honest", "truth"), (180.0, "overconfident", "truth"),
                  (0.0, "honest", "street"), (0.0, "overconfident", "street"),
                  (0.0, "honest", "city"), (0.0, "overconfident", "city"),
                  (180.0, "overconfident", "city")]
        for he, tr_name, tier in combos:
            ptrust = "overconfident" if tr_name == "overconfident" else "honest"
            c = run_uliss_cell(z, he, tr_name, tier, ptrust, SEED)
            row = {"route": rname, "heading_err_deg": he, "trust": tr_name,
                   "tier": tier, "tier_radius_m": TIERS[tier]}
            for k in ("settle_s", "trans_p50_m", "trans_p90_m", "trans_max_m",
                      "warm_p50_m", "warm_p90_m", "warm_max_m", "final_err_m",
                      "sig_head_deg_at_0", "sig_head_deg_at_transient_end",
                      "sig_head_deg_final", "n_fixes_transient",
                      "n_rejected_transient", "frac_rejected_transient",
                      "n_rejected_total", "n_negative_variance_samples"):
                row[k] = float(c[k])
            r_rows.append(row)
            print(f"{rname:>11} {he:9.0f} {tr_name:>15} {tier:>16} | {c['settle_s']:9.2f} "
                  f"{c['trans_p50_m']:10.2f} {c['warm_p50_m']:9.2f} "
                  f"{c['sig_head_deg_at_transient_end']:13.2f} "
                  f"{c['n_rejected_transient']:4.0f}/{c['n_fixes_transient']:<4.0f}")
            if he == 0.0 and tr_name == "honest" and tier == "truth":
                arrays[f"fig_{rname}_t_s"] = c["_t"]
                arrays[f"fig_{rname}_perr_good_init_m"] = c["_perr"]
                arrays[f"fig_{rname}_sig_head_good_init_deg"] = c["_sig_head_deg"]
            if he == 180.0 and tr_name == "overconfident" and tier == "city":
                arrays[f"fig_{rname}_perr_worst_init_m"] = c["_perr"]
                arrays[f"fig_{rname}_sig_head_worst_init_deg"] = c["_sig_head_deg"]

    def _flat(prefix, rows, tag_fn):
        for r in rows:
            tag = tag_fn(r)
            for k, v in r.items():
                if isinstance(v, str):
                    continue
                arrays[f"{prefix}__{tag}__{k}"] = np.float64(v)

    _flat("gridA", a_rows, lambda r: f"h{int(r['heading_err_deg'])}_{r['trust']}")
    _flat("gridB", b_rows, lambda r: f"{r['tier']}_{r['trust']}")
    _flat("gridC", c_rows, lambda r: f"h{r['head_trust']}_p{r['pos_trust']}")
    _flat("real", r_rows, lambda r: f"{r['route']}_h{int(r['heading_err_deg'])}"
                                    f"_{r['trust']}_{r['tier']}")
    _flat("mech", mech_rows,
          lambda r: f"{r['cell']}_gate_{'off' if r['gate'] == 'OFF' else 'on'}")
    arrays["gridA_json"] = json.dumps(a_rows)
    arrays["gridB_json"] = json.dumps(b_rows)
    arrays["gridC_json"] = json.dumps(c_rows)
    arrays["real_json"] = json.dumps(r_rows)
    arrays["mechanism_json"] = json.dumps(mech_rows)

    # --- the headline scalars the prose may quote, computed ONCE, here -------
    # GRID A is a HEADING experiment, so its headline scalars are heading quantities.
    # Quoting `settle_s` off this grid would print a zero and mean nothing: position is
    # seeded at truth and anchored by a 1 Hz fix, so it never leaves the accuracy floor.
    def _A(he, trust):
        return next(r for r in a_rows
                    if r["heading_err_deg"] == he and r["trust"] == trust)

    arrays["headline__n_seeds"] = np.float64(n_mc)
    for he in HEADING_ERRS_DEG:
        for trust in HEAD_TRUST:
            r = _A(he, trust)
            tag = f"h{int(he)}_{trust}"
            arrays[f"headline__gridA_{tag}__head_settle_s"] = np.float64(
                r["head_settle_s_median"])
            arrays[f"headline__gridA_{tag}__head_err_deg_at_60s"] = np.float64(
                r["head_err_deg_at_transient_end_median"])
            arrays[f"headline__gridA_{tag}__head_err_deg_final"] = np.float64(
                r["head_err_deg_final_median"])
            arrays[f"headline__gridA_{tag}__reported_head_sigma_deg_at_60s"] = np.float64(
                r["sig_head_deg_at_transient_end_median"])
    good, wrong_h = _A(0.0, "honest"), _A(180.0, "honest")
    wrong_o = _A(180.0, "overconfident")
    arrays["headline__good_init_head_err_deg_at_60s"] = np.float64(
        good["head_err_deg_at_transient_end_median"])
    arrays["headline__wrong180_honest_head_err_deg_at_60s"] = np.float64(
        wrong_h["head_err_deg_at_transient_end_median"])
    arrays["headline__wrong180_overconfident_head_err_deg_at_60s"] = np.float64(
        wrong_o["head_err_deg_at_transient_end_median"])
    arrays["headline__wrong180_honest_head_settle_s"] = np.float64(
        wrong_h["head_settle_s_median"])
    # the population behind that median: how many seeds never got heading under 10 deg
    arrays["headline__wrong180_honest_n_seeds_heading_never_settled"] = np.float64(
        wrong_h.get("head_settle_s_n_nan", 0))
    arrays["headline__wrong180_honest_n_seeds"] = np.float64(n_mc)
    # The two cells that coincide with another cell by construction, enumerated rather
    # than left for a reader to rediscover as a suspected bug.
    arrays["degenerate_cells_json"] = json.dumps(
        [{"grid": "A", "heading_err_deg": r["heading_err_deg"], "trust": r["trust"],
          "identical_to_trust": r["duplicate_of_by_construction"]}
         for r in a_rows if r["duplicate_of_by_construction"]]
        + [{"grid": "C", "head_trust": r["head_trust"], "pos_trust": r["pos_trust"],
            "identical_to": r["duplicate_of_by_construction"]}
           for r in c_rows if r["duplicate_of_by_construction"]])

    # the mechanism arm's headline pairs: gate on vs gate off, same cell
    for r in mech_rows:
        g = "off" if r["gate"] == "OFF" else "on"
        for k in ("settle_s", "trans_p50_m", "warm_p50_m", "final_err_m",
                  "head_err_deg_final"):
            arrays[f"headline__mech_{r['cell']}_gate_{g}__{k}"] = np.float64(r[k + "_median"])
    for label in {r["cell"] for r in mech_rows}:
        on = next(r for r in mech_rows if r["cell"] == label and r["gate"] != "OFF")
        off = next(r for r in mech_rows if r["cell"] == label and r["gate"] == "OFF")
        den = off["warm_p50_m_median"]
        arrays[f"headline__mech_{label}__warm_p50_gate_on_over_off_x"] = np.float64(
            on["warm_p50_m_median"] / den if den else float("nan"))
        arrays[f"headline__mech_{label}__warm_p50_gate_off_m_denominator"] = np.float64(den)

    all_cells = a_rows + b_rows + c_rows
    never = [r for r in all_cells if r["n_never_settled"] > 0]
    arrays["headline__n_cells_total"] = np.float64(len(all_cells))
    arrays["headline__n_cells_with_a_never_settling_seed"] = np.float64(len(never))
    arrays["never_recovers_cells_json"] = json.dumps(
        [{k: v for k, v in r.items() if not k.endswith("_json")} for r in never])
    # The rejection headline has to come from the grids where the POSITION prior is
    # wrong (B and C). Grid A seeds position at truth, so it rejects nothing and a
    # rejection fraction read off it is a zero that says nothing about over-confidence.
    bc = b_rows + c_rows
    for trust in POS_TRUST:
        rows_t = [r for r in bc if r.get("trust", r.get("pos_trust")) == trust]
        arrays[f"headline__transient_rejection_frac_{trust}_median"] = np.float64(
            np.nanmedian([r["frac_rejected_transient_median"] for r in rows_t]))
        arrays[f"headline__transient_rejection_frac_{trust}_n_cells"] = np.float64(len(rows_t))
    if r_rows:
        rg = [r for r in r_rows if r["heading_err_deg"] == 0 and r["trust"] == "honest"
              and r["tier"] == "truth"]
        rw = [r for r in r_rows if r["heading_err_deg"] == 180
              and r["trust"] == "overconfident" and r["tier"] == "city"]
        # PER-ROUTE FIRST, POOLED SECOND, AND THE POOLING SAID OUT LOUD. Two defects
        # lived in the three lines this replaces (both found by Fig reading the arrays):
        #   * `np.median` over a list containing a NaN returns NaN, so the worst-init
        #     settle came out NaN and SWALLOWED S2/TEST_06's real 139.45 s. One route
        #     never settling is a result; it must not erase the route that did.
        #   * with exactly two routes, a "median" IS their mean, so a pooled number here
        #     is a mean of two route medians and reads as a population statistic when it
        #     is nothing of the kind.
        # Both are fixed by publishing the routes separately and labelling the pooled
        # key for what it is.
        def _per_route(rows, label):
            for r in rows:
                tag = r["route"]
                for k in ("trans_p50_m", "warm_p50_m", "settle_s"):
                    arrays[f"headline__real_{label}_init__{tag}__{k}"] = np.float64(r[k])
            v = np.array([r["settle_s"] for r in rows], float)
            n_never = int(np.isnan(v).sum())
            arrays[f"headline__real_{label}_init_n_routes"] = np.float64(len(rows))
            arrays[f"headline__real_{label}_init_n_routes_never_settled"] = np.float64(n_never)
            for k in ("trans_p50_m", "warm_p50_m"):
                arrays[f"headline__real_{label}_init_{k}"] = np.float64(
                    np.mean([r[k] for r in rows]))
            # NaN-aware, and the count of NaNs ships beside it so the mean cannot be
            # read as covering routes it excluded
            arrays[f"headline__real_{label}_init_settle_s"] = np.float64(
                np.nanmean(v) if n_never < v.size else np.nan)

        if rg:
            _per_route(rg, "good")
        if rw:
            _per_route(rw, "worst")

    arrays["span"] = (
        f"Synthetic arm: {n_mc} seeds of sim.tracker.simulate_tracker_scenario "
        f"(seed {SEED}..{SEED + n_mc - 1}), {dur:.0f} s each, exact injected truth; "
        f"every synthetic cell of every grid uses THE SAME seed set, so cells differ "
        f"only in their initial condition. Real arm: ULISS "
        f"{'S1/TEST_01 only (FAST)' if FAST else 'S1/TEST_01 and S2/TEST_06'}, the whole "
        f"record as cached, foot reference clipped to the inertial span and rigidly "
        f"aligned ONCE against the GNSS fixes (not against any arm's estimate). "
        f"One track per subject -- a filter-level demonstration, never a population claim.")
    arrays["definitions"] = json.dumps({
        "settle_s": (f"first time horizontal position error < {SETTLE_THRESH_M} m AND the "
                     f"filter's reported 1-sigma < {SETTLE_SIGMA_MULT * SETTLE_THRESH_M} m "
                     f"AND both hold continuously for the next {SETTLE_HOLD_S} s. NaN means "
                     "the cell never settled within the record -- NaN is a RESULT here, not "
                     "missing data, and `n_never_settled` counts the seeds it happened to. "
                     "This is Ch6's `_cold_start_settle` plus a HOLD window; Ch6's version "
                     "required the track to stay good to the end of the record, which lets a "
                     "late outage inflate the settle time of an init that had converged."),
        "transient_vs_warm": (f"transient = t <= {TRANSIENT_S} s, warm = t > {WARM_START_S} s. "
                              "They are reported SEPARATELY and never pooled: a wrong init "
                              "disappears inside a whole-track percentile."),
        "tiers": ("prior position-error RADII for CH10-R3's named precision tiers, in metres: "
                  + json.dumps(TIERS) + ". These are the swept independent variable -- "
                  "STIPULATED scales that sit at the tier the name denotes, NOT measured "
                  "accuracies of any positioning system. `street` = 30 m is the pessimistic "
                  "edge of Place Lab's reported 20-30 m median beacon-database accuracy; the "
                  "others carry no source and must not be quoted as measurements. The offset "
                  "direction is golden-angle spaced by seed so no tier is measured along one "
                  "lucky axis."),
        "trust": ("honest = P0 sized from the error actually injected (heading floored at "
                  f"{HONEST_HEADING_FLOOR_DEG} deg, position at 1 m, because a zero-error "
                  "seed still carries tilt-compensation error and a degenerate P0 is not an "
                  "honest one); overconfident = "
                  f"{HEAD_TRUST['overconfident']} deg heading / {POS_TRUST['overconfident']} m "
                  f"position; underconfident = {HEAD_TRUST['underconfident']} deg / "
                  f"{POS_TRUST['underconfident']} m."),
        "heading_error_on_the_real_arm": (
            "ULISS has NO attitude reference, so every real-arm heading column is the "
            "filter's own REPORTED 1-sigma (sqrt of P_diag[8]), never a heading ERROR. "
            "Only the synthetic arm can say whether that reported confidence was earned."),
        "P0_heading_axis": ("P0_heading is the variance of the error-state's third attitude "
                            "component, which is a BODY-frame (local, right-multiplicative) "
                            "error, so it is heading only for a roughly level device. The "
                            "pedestrian and vehicle cases here are; a steeply tilted mount "
                            "would need the nav-frame parameterization."),
        "gate_rejections": (f"counted over fixes with t <= {TRANSIENT_S} s. This is the "
                            "MECHANISM by which over-confidence becomes permanent: the filter "
                            "rejects the measurements that would have corrected it. Published "
                            "as a count AND a fraction, with `n_fixes_transient` as the "
                            "denominator, so no ratio has to be re-derived."),
        "estimator": ("sim.tracker.LooselyCoupledEKF, unmodified -- the same Ch6 15-state "
                      "error-state INS/GNSS EKF, at ULISS_REAL_CFG on the real routes (loose "
                      "gate + higher Q, the consumer-handheld config Ch6 established) and at "
                      "the synthetic default on the synthetic arm. Only P0_pos and P0_heading "
                      "are swept."),
        "nees_excursion_ladder": (
            "`nees_excursion__<arm>__w{1,2,3}_*` are the band-excursion LADDER, computed by "
            "`_excursion_diagnostics` from the ensemble curves and published for all three "
            "trust arms; the un-suffixed `nees_excursion_corr_*` keys are the "
            f"`{NEES_LADDER_ARM}` arm's, which is the arm the prose quotes. Window bounds "
            "are in `nees_ladder_window_bounds_s` = "
            + json.dumps([list(w) for w in NEES_LADDER_WINDOWS_S]) + " s. A rung is the "
            "mean of the ENSEMBLE-MEAN curve over the window -- seeds averaged first, then "
            "time -- and `*_err_over_sigma` is the RATIO OF THE TWO WINDOW MEANS, both of "
            "which ship as their own keys. It is deliberately not the window mean of the "
            "per-sample ratio: that form is dominated by the samples where the reported "
            "sigma is momentarily smallest and reads about 2.5 against 1.8 in the first "
            "window, overstating the very effect the ladder exists to size. The "
            "correlations are Pearson coefficients between the ensemble NEES curve and the "
            f"ensemble companion curve over the TRANSIENT ONLY (t <= {TRANSIENT_S:.0f} s); "
            "over the full record the heading correlation collapses towards zero because "
            "the recovery it is about has finished, so the window is part of the claim. "
            "`nearest_turn_reversal_to_peak_s` replaces what used to be a bare assertion "
            "that no turn reversal sits at the peak: a reversal is a sign change of the "
            "TRUTH yaw rate, so it is a property of the scenario and not of any arm."),
        "heading_axis_fix": ("this cache is the first to depend on init_attitude_ned's heading "
                             "knob being a rotation about NAV DOWN. Before 2026-08-22 it was a "
                             "right-multiply about BODY z, which on a tilted first sample both "
                             "mis-set the yaw and destroyed the levelling. Gated by "
                             "tests/test_tracker.py::test_heading_knob_*."),
    })
    arrays["how_to_read"] = (
        "FIVE things in this cache will mislead anyone who quotes a cell without "
        "reading this key.\n\n"
        "(0) THE REAL-ARM POOLED KEYS ARE MEANS OVER TWO ROUTES, NOT POPULATION "
        "STATISTICS. `headline__real_{good,worst}_init_*` average exactly two ULISS "
        "routes, so they carry no spread and no population claim; the per-route values "
        "are published as `headline__real_*_init__<route>__*` and the prose should "
        "prefer those. The settle key is NaN-aware and ships "
        "`..._n_routes_never_settled` beside it: on the worst-init arm S1/TEST_01 never "
        "settles while S2/TEST_06 settles at 139.45 s, and an earlier version of this "
        "cache used a plain median that returned NaN and erased the route that did "
        "settle. One route never recovering is a RESULT; it must not delete the other "
        "one.\n\n"
        "(1) AN OVER-CONFIDENT P0 DOES NOT FAIL BY BEING WRONG, IT FAILS THROUGH THE "
        "GATE. The kilometre-scale divergences in grids B and C are not the prior being "
        "wrong; they are the Mahalanobis gate rejecting the fixes that would have "
        "corrected it, and in `sim.tracker._update` the velocity update is nested inside "
        "`if not rejected`, so a rejected POSITION fix also discards that fix's VELOCITY "
        "measurement -- which is the measurement that makes heading observable. The "
        "`mech_*` keys measure this instead of asserting it: the same cells re-run with "
        "the gate disabled recover to metres. So the chapter's two halves are coupled "
        "through the gate, and 'over-confident P0' is a MEASUREMENT-STARVATION failure. "
        "This is also why the grids are non-monotone in the size of the prior error: what "
        "matters is when P grows past the gate threshold, not how wrong the prior was.\n\n"
        "(2) HEADING IS A DIFFERENT FAILURE AND THE GATE DOES NOT FIX IT. In the same "
        "mechanism arm, disabling the gate restores position to metres while the 180 deg "
        "heading error stays over 100 deg. A wrong position is recoverable information "
        "starvation; a 180 deg heading is an ambiguity, which is the argument for a "
        "multi-hypothesis initializer rather than a looser gate.\n\n"
        "(3) ON THE REAL ROUTES THERE IS NO ZERO-ERROR HEADING CELL. `heading_err_deg` is "
        "a known error only on the synthetic arm. On ULISS it is an OFFSET added to the "
        "arbitrary seed `init_attitude_ned` produces with no magnetometer, and "
        "`real_*__seed_heading_error_deg` says how far out that seed actually is (measured "
        "against the first GNSS course over ground above 0.5 m/s). On S1/TEST_01 the seed "
        "is 178 deg out, so the 180 deg OFFSET row is the nearly-correct heading and beats "
        "the 0 deg row. Reading that as 'a wrong heading helps' inverts the finding. The "
        "same two keys carry a second result the chapter wants: both walkers are below the "
        "0.5 m/s in-motion-alignment floor for the first ~40 s of the record, so on a real "
        "pedestrian log velocity alignment is unavailable for exactly the window the cold "
        "start cares about.\n\n"
        "(4) THE BAND-EXCURSION LADDER IS AN ENSEMBLE-THEN-TIME MEAN OVER THREE STATED "
        "WINDOWS, AND ITS RATIOS ARE RATIOS OF THOSE MEANS. See the "
        "`nees_excursion_ladder` definition for the exact construction and for why the "
        "per-sample ratio was rejected. Two consequences for anyone quoting it: the "
        "correlations are computed over the TRANSIENT only and shrink towards zero over "
        "the full record, so quoting one without its window is quoting a different "
        "number; and every rung exists for all three trust arms as "
        "`nees_excursion__<arm>__*`, with the heading correlation ranging across the "
        "arms -- the un-suffixed keys are the `" + NEES_LADDER_ARM + "` arm alone. The "
        "whole ladder and the `nees_excursion_cause` sentence are GENERATED from these "
        "keys, so re-deriving either from prose is never necessary and never correct.")
    arrays["source_kind"] = "mixed (synthetic exact-truth + real ULISS)"
    arrays["git_commit"] = _git()

    name = f"10_init_sweep{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    # PROMOTED INTO THE SIDECAR (S6): the consistency and real-arm scalars below live in
    # the npz but were not in `headline_numbers`, so an owner without a shell could not
    # read them -- raw binary floats do not render in a text viewer, and Tracer had to
    # ask for a dump mid-fill. A key that a chapter's own `% KEY:` comment names must be
    # reachable from the SIDECAR, which is the file a no-shell agent can actually open.
    _PROMOTE = ([f"nees_ens_at_t0__{t}" for t in HEAD_TRUST]
                + [f"nees_ens_median_transient__{t}" for t in HEAD_TRUST]
                + [f"nees_ens_final_transient__{t}" for t in HEAD_TRUST]
                + [f"nis_mean_transient__{t}" for t in HEAD_TRUST]
                + ["nees_chi2_lo", "nees_chi2_hi", "nis_chi2_lo", "nis_chi2_hi"]
                + [k for k in arrays if k.startswith("real_") and "__" in k
                   and np.asarray(arrays[k]).dtype.kind in "fiub"
                   and np.asarray(arrays[k]).ndim == 0])
    headline = {k: float(arrays[k]) for k in sorted(arrays)
                if k.startswith("headline__")}
    headline.update({k: float(arrays[k]) for k in sorted(set(_PROMOTE))
                     if k in arrays})
    # EVERY SCALAR AND EVERY NOTE REACHES THE SIDECAR, not just the `headline__` ones.
    # This is the third time in one wave that a key existed only in the .npz and a
    # no-shell owner could not read it (the 16 consistency scalars, Ch11's
    # `sessions_to_detect`, and now `nees_excursion_cause` and its three correlations --
    # Tracer found each of them by asking). A prefix-based filter decides reachability
    # by NAMING CONVENTION, which means every new key is binary-only until someone
    # notices. Publishing all 0-d scalars and all short strings makes the class
    # impossible for this cache instead of fixing it one key at a time; the cost is a
    # slightly longer JSON, which is the file a reader can actually open.
    _scalars = {k: float(np.asarray(arrays[k]))
                for k in sorted(arrays)
                if np.asarray(arrays[k]).dtype.kind in "fiub"
                and np.asarray(arrays[k]).ndim == 0}
    _notes = {k: str(arrays[k]) for k in sorted(arrays)
              if isinstance(arrays[k], str) and not k.endswith("_json")
              and k not in ("span", "definitions", "how_to_read",
                            "how_to_read_the_consistency_block")}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:cs-convergence, fig:cs-wrong-init (sec:cs-initial-condition, "
                  "sec:cs-wrong-init)",
        "script": "book/code/ch10/10_init_sweep.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "mixed (synthetic exact-truth + real ULISS S1/TEST_01"
                + ("" if FAST else " and S2/TEST_06") + ")",
        "sources": ["ULISS (Fu 2023, GEOLOC / Univ. Gustave Eiffel), Etalab Open "
                    "License 2.0, DOI 10.57745/ZCBIIB -- cite fu2023uliss",
                    "synthetic: sim.tracker.simulate_tracker_scenario, seeds "
                    f"{SEED}..{SEED + n_mc - 1}"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": headline,
        # every 0-d scalar in the cache, so no number is reachable only from the binary
        "all_scalars": _scalars,
        # every explanatory note that is not already a top-level field above
        "notes": _notes,
        "how_to_read_the_consistency_block": "Current full-marginal named diagnostics supersede the historical diagonal surrogate. Trust-arm ordering and band comparisons must be read from the current keys, not old numerical prose. Correlations describe associations and do not identify a cause.",
        "how_to_read": str(arrays["how_to_read"]),
        "degenerate_cells": json.loads(str(arrays["degenerate_cells_json"])),
        "mechanism_gate_on_vs_off": json.loads(str(arrays["mechanism_json"])),
        "never_recovers_cells": json.loads(str(arrays["never_recovers_cells_json"])),
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print(f"Cached {DATA_DIR / name}.prov.json")
    print("\nHEADLINE SCALARS the prose may quote:")
    for k, v in headline.items():
        print(f"   {k:64s} {v}")
    print("\nDone.")


def refresh_diagnostics():
    name=f"10_init_sweep{SUFFIX}"
    source=HERE.parents[1]/'figures/data'/f'{name}.npz'
    baseline_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    old=np.load(source,allow_pickle=True);arrays={k:old[k] for k in old.files}
    fresh=compute_transient_diagnostics()
    arrays.update(fresh)
    arrays['span']=str(arrays['span']).split(' Diagnostic refresh:')[0]+' Diagnostic refresh: full position-velocity marginal NEES and derived transient summaries; unchanged other synthetic/real experiments retained from their existing cache.'
    # Existing prose-facing duplicate scalar aliases must follow their source keys.
    for k in list(arrays):
        if k.startswith('headline__') and k[len('headline__'):] in fresh:
            arrays[k]=fresh[k[len('headline__'):]]
    old_def=json.loads(str(arrays['definitions']))
    old_def['nees_full_marginal']=fresh['nees_definition']
    arrays['definitions']=json.dumps(old_def)
    cache.require_span(name,arrays);DATA_DIR.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(DATA_DIR/f'{name}.npz',**arrays)
    meta=json.loads(source.with_suffix('.prov.json').read_text())
    meta['historical_diagonal_diagnostic_note']=meta.pop('how_to_read_the_consistency_block',None)
    meta['how_to_read_the_consistency_block']='Recomputed full-marginal diagnostic; current named values supersede historical diagonal conclusions. Correlation is not causal identification.'
    meta['span']=arrays['span'];meta['definitions']=old_def
    for key in ('headline_numbers','all_scalars'):
        if key in meta:
            meta[key].update({k:np.asarray(v).item() for k,v in fresh.items() if np.asarray(v).shape==() and np.asarray(v).dtype.kind in 'fiu'})
    meta['diagnostic_refresh']={'date':'2026-09-12','baseline_cache_sha256':baseline_hash,
        'definition':fresh['nees_definition'],'generated_description':fresh['nees_excursion_cause'],
        'working_tree_sources':{str(p.relative_to(HERE.parents[2])):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),HERE.parent/'sim/tracker.py',HERE.parent/'sim/metrics.py']},
        'named_scalar_values':{k:np.asarray(v).item() for k,v in fresh.items() if np.asarray(v).shape==()}}
    (DATA_DIR/f'{name}.prov.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('Published',name, fresh['nees_excursion_cause'])

if __name__ == "__main__":
    refresh_diagnostics() if "--diagnostics-only" in sys.argv else main()
