#!/usr/bin/env python3
"""Ch11 U2 -- which metrics survive when the ground truth is gone.

The chapter's claim is that a fielded system has to be judged by statistics that
need no reference. BROAD lets us TEST that claim instead of asserting it: it
carries optical truth, so we can compute a ladder of truth-free statistics from
the sensor stream alone, HIDE the truth, and then ask the grader's question --
do these statistics RANK the 39 trials the way the truth does?

The ladder (each rung's diet is stated in the cache `definitions`, and every rung
prints WHAT IT CANNOT SEE):

  R1  self-consistency        -- MEKF innovation / NIS on the accelerometer and
                                 magnetometer updates. Online, no truth.
  R2  cross-sensor residuals  -- magnetometer norm and DIP angle against the WMM
                                 reference for a coarse known position, and
                                 accelerometer norm against g.
  R3  integrity flags         -- the Ch2 field-norm gate as a session RATE, in two
                                 versions: against WMM (needs a coarse position)
                                 and against the session's OWN median (needs
                                 nothing, and is blind to a constant offset --
                                 that blindness is measured here, not assumed).
  R4  stationary episodes     -- stillness detected from the IMU itself (never
                                 from BROAD's `movement` label), then attitude
                                 WANDER across each still episode. During a still
                                 episode the true attitude is constant, so wander
                                 is an error proxy that needs no reference.
  R5  session-level rates     -- fraction of the session spent outside the
                                 accelerometer's low-acceleration band, and the
                                 rate of large attitude jumps.

GRADING. Hidden truth = the per-trial attitude RMSE from U1 (`11_lab_vs_field`),
which is the quantity a fielded monitor would want and cannot have. We report
Spearman rank correlation over the 39 trials with a bootstrap interval and its n,
never a bare correlation, and a detection rate for the 16 disturbed trials at a
false-alarm rate FIXED on the 23 undisturbed ones.

PRE-REGISTERED HONESTY CONDITIONS (written before the run, kept whatever happens):
  * report at least one rung that FAILS, by name;
  * report rho with n and an interval;
  * the two gate flavours in R3 are a designed contrast, so the position-free one
    is expected to lose -- if it does not, say so.

Run:
    python3 book/code/ch11/11_notruth_metrics.py
    NVMT_FAST=1 python3 book/code/ch11/11_notruth_metrics.py
Requires `11_lab_vs_field.npz` (U1) for the hidden truth.
Emits: book/figures/data/11_notruth_metrics.npz (+ .prov.json)
Data:  BROAD, Laidig et al. 2021, doi:10.3390/data6070072, CC-BY-4.0.
"""
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

from sim import cache                                    # noqa: E402
from sim.attitude import (MEKF, G_REF_ENU as _G_REF_ENU,           # noqa: E402
                          rotate_nav_to_body, _skew)
from sim.wmm import berlin_field                         # noqa: E402
import broad_population as pop                           # noqa: E402

REPO_FIGDATA = CODE_DIR.parent / "figures" / "data"   # committed origins, never redirected
FIGDATA = cache.DATA_DIR                              # outputs (honours NVMT_DATA_DIR)
# The split matches the three sibling Ch11 emitters. Without it the U1 cache below
# is READ through the WRITE redirect, so a redirected run looks for a committed
# origin inside a scratch directory. A write redirect must never move the reads.
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260822
CACHE_NAME = "11_notruth_metrics"
U1_CACHE = "11_lab_vs_field"

G_MS2 = 9.80665
# Stillness detector -- IMU-only, never BROAD's `movement` label.
STILL_GYRO_RAD_S = 0.05          # ~2.9 deg/s
STILL_ACC_TOL_MS2 = 0.5          # |‖a‖ - g| tolerance
STILL_MIN_S = 1.0                # shortest episode we score
LOWACC_TOL_MS2 = 0.5             # R5's low-acceleration band, same tolerance
MAGNORM_GATE_UT = 5.0            # Ch2 field-norm gate width


# --------------------------------------------------------------------------
# R1: an INSTRUMENTED MEKF -- same recursion, innovations recorded.
# --------------------------------------------------------------------------
class InstrumentedMEKF(MEKF):
    """`sim.attitude.MEKF` with the innovation and its covariance recorded.

    The measurement update is DELEGATED to the parent's `_update`, so the state
    trajectory is the shipped filter's by construction, not by agreement. Only S
    and the innovation are recomputed here (three lines, from the same q/P/r_nav),
    and `verify_bit_identical()` asserts the quaternion stream matches
    `MEKF.run()` exactly -- the guard for the one-writer rule.
    """

    def reset_log(self):
        self.acc_nis_, self.mag_nis_ = [], []
        self.acc_innov_norm_, self.mag_innov_norm_ = [], []
        self.acc_corr_deg_, self.mag_corr_deg_ = [], []

    def _update(self, q, P, z_body, r_nav, Rscalar):
        h = rotate_nav_to_body(q, r_nav)
        H = np.zeros((3, 6))
        H[:, 0:3] = _skew(h)
        S = H @ P @ H.T + np.eye(3) * Rscalar
        innov = z_body - h
        nis = float(innov @ np.linalg.solve(S, innov))
        # accel updates are the only ones whose nav reference is gravity
        is_acc = bool(np.allclose(r_nav, _G_REF_ENU))
        (self.acc_nis_ if is_acc else self.mag_nis_).append(nis)
        (self.acc_innov_norm_ if is_acc else self.mag_innov_norm_).append(
            float(np.linalg.norm(innov)))
        res = MEKF._update(q, P, z_body, r_nav, Rscalar)
        # |dtheta| of the correction the filter actually applied: dq_corr is
        # [1, dtheta/2], so the applied rotation angle is 2*|vector part|.
        corr = float(np.degrees(2.0 * np.linalg.norm(res[1][1:])))
        (self.acc_corr_deg_ if is_acc else self.mag_corr_deg_).append(corr)
        return res

    def run(self, gyr, acc, mag, fs):
        self.reset_log()
        return MEKF.run(self, gyr, acc, mag, fs)


def verify_bit_identical(gyr, acc, mag, fs):
    """The instrumented filter must BE the shipped filter, not resemble it."""
    a = MEKF().run(gyr, acc, mag, fs)
    b = InstrumentedMEKF().run(gyr, acc, mag, fs)
    if not np.array_equal(a, b):
        raise AssertionError(
            "InstrumentedMEKF diverged from sim.attitude.MEKF -- the instrumented "
            f"pass is no longer the shipped filter (max |dq| = {np.abs(a-b).max():.3e})")
    return True


# --------------------------------------------------------------------------
# stillness, detected from the IMU alone
# --------------------------------------------------------------------------
def still_mask(gyr, acc):
    return ((np.linalg.norm(gyr, axis=1) < STILL_GYRO_RAD_S) &
            (np.abs(np.linalg.norm(acc, axis=1) - G_MS2) < STILL_ACC_TOL_MS2))


def episodes(mask, fs, min_s=STILL_MIN_S):
    """Contiguous True runs at least `min_s` long, as (start, stop) indices."""
    out, n_min = [], int(round(min_s * fs))
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i >= n_min:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _angle_between_quats_deg(qa, qb):
    """Total rotation angle between scalar-first unit quaternions, in degrees.
    Uses Ch3's VECTORISED quaternion product (`sim.attitude.qmul` is scalar-only),
    keeping one quaternion algebra in the book."""
    ch3 = pop._ch3_harness() if pop._CH3 is None else pop._CH3
    pop._CH3 = ch3
    d = ch3._qmul(np.atleast_2d(qa), ch3._invq(np.atleast_2d(qb)))
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    return np.degrees(2.0 * np.arccos(np.clip(np.abs(d[:, 0]), 0.0, 1.0)))


# --------------------------------------------------------------------------
def _p(x, q):
    return float(np.percentile(np.asarray(x, float), q)) if len(np.atleast_1d(x)) else float("nan")


def trial_rungs(gyr, acc, mag, fs, wmm):
    """Every truth-free statistic for ONE trial. `wmm` is the reference field for
    a COARSE known position (the diet a fielded device actually has: it knows
    roughly where it is, so it knows what the field should look like)."""
    q = InstrumentedMEKF()
    quat = q.run(gyr, acc, mag, fs)
    r = {}

    # --- R1 self-consistency (no truth, no position) ---
    r["r1_mag_nis_p50"] = _p(q.mag_nis_, 50)
    r["r1_mag_nis_p90"] = _p(q.mag_nis_, 90)
    r["r1_acc_nis_p50"] = _p(q.acc_nis_, 50)
    r["r1_acc_nis_p90"] = _p(q.acc_nis_, 90)
    r["r1_mag_innov_norm_p90"] = _p(q.mag_innov_norm_, 90)

    # --- R2 cross-sensor residuals ---
    an = np.linalg.norm(acc, axis=1)
    mn = np.linalg.norm(mag, axis=1)
    r["r2_accnorm_dev_p50"] = _p(np.abs(an - G_MS2), 50)
    r["r2_accnorm_dev_p90"] = _p(np.abs(an - G_MS2), 90)
    r["r2_magnorm_dev_wmm_p50"] = _p(np.abs(mn - wmm["F_uT"]), 50)
    r["r2_magnorm_dev_wmm_p90"] = _p(np.abs(mn - wmm["F_uT"]), 90)
    # the position-free twin: deviation from the SESSION'S OWN median field
    # magnitude. Same estimator, different diet -- the paired contrast that makes
    # "what does a coarse position buy you" a measurement rather than an opinion.
    mn_med = float(np.median(mn))
    r["r2_magnorm_dev_selfref_p50"] = _p(np.abs(mn - mn_med), 50)
    r["r2_magnorm_dev_selfref_p90"] = _p(np.abs(mn - mn_med), 90)
    # DIP: angle between the field vector and the local horizontal plane, where
    # "down" comes from the accelerometer -- so this rung is only meaningful on
    # low-acceleration samples, and we restrict it to them.
    lowacc = np.abs(an - G_MS2) < LOWACC_TOL_MS2
    if lowacc.sum() > 10:
        u_down = -acc[lowacc] / an[lowacc, None]          # specific force ~ -g
        m_hat = mag[lowacc] / np.maximum(mn[lowacc, None], 1e-9)
        # dip = angle of the field BELOW horizontal; in the northern hemisphere the
        # field points down and north, so m_hat . u_down is POSITIVE and dip ~ +68 deg
        # at the Berlin site. (Getting this sign wrong shows up as a ~2*inclination
        # residual, which is how it was caught.)
        dip = np.degrees(np.arcsin(np.clip(np.einsum("ij,ij->i", m_hat, u_down), -1, 1)))
        r["r2_dip_dev_wmm_p50"] = _p(np.abs(dip - wmm["inclination_deg"]), 50)
        r["r2_dip_dev_wmm_p90"] = _p(np.abs(dip - wmm["inclination_deg"]), 90)
        r["r2_dip_std_selfref"] = float(np.std(dip))       # position-free variant
        r["r2_lowacc_fraction"] = float(lowacc.mean())
    else:
        for k in ("r2_dip_dev_wmm_p50", "r2_dip_dev_wmm_p90", "r2_dip_std_selfref"):
            r[k] = float("nan")
        r["r2_lowacc_fraction"] = float(lowacc.mean())

    # --- R3 integrity flags, as session RATES, in two diets ---
    r["r3_magnorm_gate_rate_wmm"] = float(
        (np.abs(mn - wmm["F_uT"]) > MAGNORM_GATE_UT).mean())
    r["r3_magnorm_gate_rate_selfref"] = float(
        (np.abs(mn - float(np.median(mn))) > MAGNORM_GATE_UT).mean())

    # --- R4 stationary episodes: attitude WANDER while genuinely still ---
    sm = still_mask(gyr, acc)
    eps = episodes(sm, fs)
    wander, drift_rate = [], []
    for i0, i1 in eps:
        seg = quat[i0:i1]
        d = _angle_between_quats_deg(seg, seg[0][None, :])
        wander.append(float(np.max(d)))
        drift_rate.append(float(d[-1] / ((i1 - i0) / fs) * 60.0))    # deg/min
    r["r4_n_still_episodes"] = float(len(eps))
    r["r4_still_fraction"] = float(sm.mean())
    r["r4_still_wander_p50_deg"] = _p(wander, 50) if wander else float("nan")
    r["r4_still_wander_max_deg"] = float(np.max(wander)) if wander else float("nan")
    r["r4_still_drift_p90_deg_per_min"] = _p(np.abs(drift_rate), 90) if wander else float("nan")

    # --- R5 session-level rates: how hard is the filter having to pull? ---
    # The correction magnitude is exact (read off the filter's own dq_corr), needs
    # no truth and no position, and is the cheapest thing a device can telemeter.
    r["r5_mag_correction_p90_deg"] = _p(q.mag_corr_deg_, 90)
    r["r5_mag_correction_max_deg"] = float(np.max(q.mag_corr_deg_)) if q.mag_corr_deg_ else float("nan")
    r["r5_acc_correction_p90_deg"] = _p(q.acc_corr_deg_, 90)
    # CONFOUND CONTROL, not a health signal: how vigorously the trial was moved.
    # It is expected to correlate with error (fast translation corrupts the gravity
    # reference) for reasons that have nothing to do with a disturbance, so it is
    # reported so that a rung which merely re-measures motion vigour is visible.
    # `r2_lowacc_fraction` is the second control of the same kind (session vigour
    # seen through the accelerometer) and doubles as the dip rung's coverage record.
    r["r5_gyro_norm_p99_rad_s"] = _p(np.linalg.norm(gyr, axis=1), 99)
    return r


RUNGS = None      # filled on first trial, keeps the key order stable


# --------------------------------------------------------------------------
def _spearman(x, y):
    from scipy.stats import spearmanr
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 5:
        return float("nan"), float("nan"), int(m.sum())
    rho, p = spearmanr(x[m], y[m])
    return float(rho), float(p), int(m.sum())


def _spearman_boot(x, y, n_boot=2000, seed=SEED):
    from scipy.stats import spearmanr
    rng = np.random.default_rng(seed)
    m = np.isfinite(x) & np.isfinite(y)
    xs, ys = x[m], y[m]
    n = len(xs)
    if n < 5:
        return float("nan"), float("nan")
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if len(np.unique(xs[idx])) < 3 or len(np.unique(ys[idx])) < 3:
            continue
        vals.append(spearmanr(xs[idx], ys[idx]).statistic)
    if not vals:
        return float("nan"), float("nan")
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def compute():
    global RUNGS
    u1 = np.load(REPO_FIGDATA / f"{U1_CACHE}{'_fast' if FAST else ''}.npz", allow_pickle=True)
    trials = [str(t) for t in u1["trials"]]
    wmm = berlin_field()

    # the instrumented filter must be the shipped filter -- checked on real data
    g0, a0, m0, mv0, _, fs0 = pop.load(trials[0])
    verify_bit_identical(g0[:4000], a0[:4000], m0[:4000], fs0)

    rows = []
    # The rungs below read WHOLE SESSIONS. `mv` (BROAD's movement mask) is loaded and
    # deliberately NOT applied, so its coverage is published: a span that says "whole
    # session" is checkable only if the alternative it is NOT is also on the page.
    mv_frac = []
    for i, name in enumerate(trials):
        g, a, m, mv, opt, fs = pop.load(name)
        mv_frac.append(float(np.mean(np.asarray(mv, bool))))
        if FAST:
            i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + 6000)
            g, a, m = g[i0:i1], a[i0:i1], m[i0:i1]
        r = trial_rungs(g, a, m, fs, wmm)
        if RUNGS is None:
            RUNGS = list(r.keys())
        rows.append([r[k] for k in RUNGS])
        print(f"  [{i+1:2d}/{len(trials)}] {name:38s} "
              f"magNIS50 {r['r1_mag_nis_p50']:7.4f}  gate(wmm) {r['r3_magnorm_gate_rate_wmm']:5.3f}  "
              f"wander50 {r['r4_still_wander_p50_deg']:6.2f}", flush=True)
    X = np.array(rows)                       # (n_trials, n_rungs)

    is_dist = np.array([t in pop.DISTURBED for t in trials])
    out = {
        # GENERATED FROM THE MASK ACTUALLY USED. This key read "Per-trial statistics
        # are computed over BROAD's own `movement` mask" until 2026-08-22, inherited
        # from the shared SPAN_TEXT -- FALSE for all 26 rungs here, which read whole
        # sessions (Sable: 0.28621508 whole-session against 0.50749592 masked on the
        # same rung). The chapter stated the split correctly and only the artifact
        # lied, which is the worse direction: prose gets re-read, a span does not.
        "span": pop.span_text(
            f"Per-trial statistics are computed over the WHOLE SESSION -- every sample "
            f"of each trial, NOT BROAD's `movement` mask. The mask is loaded and left "
            f"unapplied; it would have covered "
            f"{100.0 * float(np.mean(mv_frac)):.1f} % of samples on average "
            f"({100.0 * float(np.min(mv_frac)):.1f}-{100.0 * float(np.max(mv_frac)):.1f} % "
            f"across the {len(mv_frac)} trials), so the two spans are different "
            f"populations and their numbers must not be compared. Whole-session is the "
            f"RIGHT span for these rungs: a truth-free monitor on a device does not know "
            f"which samples an optical lab would have scored.")
        + " Truth-free rungs are computed from gyro/accel/mag ONLY; "
                "the optical quaternion is loaded but never touched by any rung (it enters "
                "only through U1's per-trial RMSE, which is the HIDDEN TRUTH being predicted)."
                + (" [FAST SMOKE SUBSET]" if FAST else ""),
        "movement_mask_frac_by_trial": np.asarray(mv_frac, float),
        "movement_mask_frac_mean": np.float64(np.mean(mv_frac)),
        "seed": np.array(SEED),
        "definitions": json.dumps({
            "diet": {
                "R1 self-consistency": "gyro+accel+mag only. NO position, NO truth.",
                "R2 cross-sensor": "gyro+accel+mag + a COARSE KNOWN POSITION (the WMM "
                                   "reference field at the recording site). A fielded device "
                                   "has this; a device with no fix does not.",
                "R3 integrity flags": "two diets on purpose -- `_wmm` uses the coarse position, "
                                      "`_selfref` uses the session's own median field magnitude "
                                      "and therefore needs nothing.",
                "R4 stationary episodes": "gyro+accel only for the DETECTION (BROAD's `movement` "
                                          "label is never read), filter output for the wander.",
                "R5 session rates": "gyro+accel + filter output.",
            },
            "hidden_truth": "per-trial attitude RMSE (deg) from 11_lab_vs_field, i.e. the "
                            "OptiTrack-referenced error of the same filter, over the same "
                            "movement mask. Loaded only at grading time.",
            "stillness": f"IMU-only: |omega| < {STILL_GYRO_RAD_S} rad/s AND ||a|| within "
                         f"{STILL_ACC_TOL_MS2} m/s^2 of g, contiguous runs >= {STILL_MIN_S} s.",
            "dip": "angle of the field vector above the local horizontal, with 'down' taken "
                   "from the accelerometer; computed ONLY on low-acceleration samples "
                   f"(|‖a‖-g| < {LOWACC_TOL_MS2} m/s^2), so it is undefined during vigorous "
                   "motion and `r2_lowacc_fraction` records how much of the session qualified.",
            "gate": f"|‖m‖ - reference| > {MAGNORM_GATE_UT} uT, as a fraction of samples.",
            "nis": "innov^T S^-1 innov for one 3-vector MEKF update, dof nominally 3 but "
                   "EFFECTIVELY 2: both z and h are unit vectors, so the component along h "
                   "vanishes to first order. It is used here as a RELATIVE statistic ranked "
                   "across trials, never compared to a chi-square(3) bound.",
            "spearman": "Spearman rank correlation over the trials with finite values on both "
                        "sides; n reported per rung; interval = percentile bootstrap over "
                        "TRIALS (2000 resamples, seed in the cache).",
            "detection": "threshold = the 90th percentile of the rung over the UNDISTURBED "
                         "trials, so the false-alarm rate is fixed at ~0.10 BY CONSTRUCTION; "
                         "the reported number is the fraction of DISTURBED trials above it. "
                         "Direction is chosen per rung as the sign of its rho, so a rung that "
                         "is informative in either direction gets credit.",
        }),
        "trials": np.array(trials),
        "rung_names": np.array(RUNGS),
        "rung_values": X,
        "trial_is_disturbed": is_dist,
        "wmm_reference": json.dumps({k: v for k, v in wmm.items()
                                     if isinstance(v, (int, float, str))}),
        "n_trials": np.array(len(trials)),
        "n_undisturbed": np.array(int((~is_dist).sum())),
        "n_disturbed": np.array(int(is_dist.sum())),
    }
    for j, k in enumerate(RUNGS):
        out[f"rung__{k}"] = X[:, j]

    # ---- grade every rung against the hidden truth, for two filters ----
    for mname in ("EKF_thischapter", "VQF"):
        key = f"{mname}__per_trial_total_rmse_deg"
        if key not in u1.files:
            continue
        y = np.asarray(u1[key], float)
        out[f"hidden_truth__{mname}_total_rmse_deg"] = y
        for j, k in enumerate(RUNGS):
            x = X[:, j]
            rho, pval, n = _spearman(x, y)
            lo, hi = _spearman_boot(x, y)
            out[f"rho__{mname}__{k}"] = np.array(rho)
            out[f"rho_p__{mname}__{k}"] = np.array(pval)
            out[f"rho_n__{mname}__{k}"] = np.array(n)
            out[f"rho_ci_lo__{mname}__{k}"] = np.array(lo)
            out[f"rho_ci_hi__{mname}__{k}"] = np.array(hi)
        # detection at a false-alarm rate fixed on the undisturbed trials
        for j, k in enumerate(RUNGS):
            x = X[:, j]
            sign = 1.0 if not np.isfinite(float(np.asarray(out[f"rho__{mname}__{k}"]))) \
                else np.sign(float(np.asarray(out[f"rho__{mname}__{k}"]))) or 1.0
            xs = sign * x
            u = xs[~is_dist]
            u = u[np.isfinite(u)]
            if len(u) < 3:
                out[f"det__{mname}__{k}"] = np.array(float("nan"))
                continue
            thr = float(np.percentile(u, 90))
            d = xs[is_dist]
            out[f"det__{mname}__{k}"] = np.array(float(np.nanmean(d > thr)))
            out[f"far__{mname}__{k}"] = np.array(float(np.mean(u > thr)))
            out[f"thr__{mname}__{k}"] = np.array(thr)
    return out


# --------------------------------------------------------------------------
def main():
    print(f"=== 11_notruth_metrics (FAST={FAST}) ===")
    name = CACHE_NAME + ("_fast" if FAST else "")
    d = cache.cache(name, compute)
    rungs = [str(x) for x in d["rung_names"]]

    def sc(k):
        return float(np.asarray(d[k]))

    n = int(np.asarray(d["n_trials"]))
    print(f"\nn = {n} trials ({int(np.asarray(d['n_undisturbed']))} undisturbed / "
          f"{int(np.asarray(d['n_disturbed']))} disturbed)")
    for mname, label in (("EKF_thischapter", "the book's MEKF"), ("VQF", "VQF (SOTA)")):
        if f"rho__{mname}__{rungs[0]}" not in d:
            continue
        print(f"\n-- ranking the hidden truth of {label}: Spearman rho "
              f"[95% bootstrap CI], detection at FAR≈0.10 --")
        print(f"    {'rung':34s} {'rho':>6s}  {'95% CI':>16s}  {'p':>8s}  {'det':>5s}")
        order = sorted(rungs, key=lambda k: -abs(sc(f"rho__{mname}__{k}"))
                       if np.isfinite(sc(f"rho__{mname}__{k}")) else 0)
        for k in order:
            rho = sc(f"rho__{mname}__{k}")
            lo, hi = sc(f"rho_ci_lo__{mname}__{k}"), sc(f"rho_ci_hi__{mname}__{k}")
            det = sc(f"det__{mname}__{k}") if f"det__{mname}__{k}" in d else float("nan")
            print(f"    {k:34s} {rho:>6.2f}  [{lo:>6.2f},{hi:>6.2f}]  "
                  f"{sc(f'rho_p__{mname}__{k}'):>8.4f}  {det:>5.2f}")
    print("\n-- WHAT EACH RUNG CANNOT SEE --")
    for line in CANNOT_SEE:
        print("   " + line)

    if not FAST:
        prov = {
            "unit": "Ch11 U2 (truth-free metrics graded against hidden truth)",
            "script": "book/code/ch11/11_notruth_metrics.py",
            "cached_arrays": f"book/figures/data/{CACHE_NAME}.npz",
            "data_source": {
                "kind": "real",
                "dataset": "BROAD, all 39 trials (Laidig et al. 2021)",
                "citation": "Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, "
                            "doi:10.3390/data6070072",
                "license": "CC-BY-4.0",
                "truth": "OptiTrack optical attitude -- HELD BY THE GRADER ONLY",
            },
            "seed": SEED,
            "span": str(d["span"]),
            "definitions": json.loads(str(d["definitions"])),
            "cannot_see": CANNOT_SEE,
            "wmm_reference": json.loads(str(d["wmm_reference"])),
            "headline_numbers": {k: float(np.asarray(d[k])) for k in sorted(d)
                                 if np.asarray(d[k]).shape == () and
                                 np.asarray(d[k]).dtype.kind in "fiu"},
            "git_commit": _git_commit(),
        }
        (FIGDATA / f"{CACHE_NAME}.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote {FIGDATA / (CACHE_NAME + '.prov.json')} "
              f"({len(prov['headline_numbers'])} headline numbers)")
    print("\nDone.")


CANNOT_SEE = [
    "R1 NIS is blind to any error the filter's own R already absorbs: a slowly growing "
    "bias that the filter tracks looks CONSISTENT, because consistency is measured "
    "against the filter's own claimed uncertainty, not against the world.",
    "R1 is also blind to a disturbance the filter has already been steered by -- once "
    "the estimate has followed a corrupted magnetometer, the innovation is small again.",
    "R2 dip and norm need a COARSE POSITION to have a reference at all; with no fix "
    "there is no WMM value to compare against, and the rung degrades to R3's self-"
    "referential form.",
    "R2 dip is undefined during vigorous motion (the accelerometer is not a vertical "
    "reference then); `r2_lowacc_fraction` records how much of each session qualified.",
    "R3's self-referential gate is blind BY CONSTRUCTION to a constant offset: if the "
    "field is wrong by the same amount all session, the session's own median is wrong "
    "too and the residual is zero. This is measured here, not assumed.",
    "R4 stationary-episode truth is biased by whatever made the user stop -- stops "
    "happen at desks, in cars, next to metal -- so it samples a non-random slice of "
    "the session, and it says nothing at all about a session with no stops.",
    "R4 sees attitude WANDER, not attitude ERROR: a filter that is confidently wrong "
    "and perfectly steady scores perfectly.",
    "R5 rates are counts, not errors: they tell you something changed, never how far "
    "off you are, and a rate can only be read against its own baseline.",
]


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(CODE_DIR),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


if __name__ == "__main__":
    main()
