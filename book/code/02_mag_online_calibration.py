#!/usr/bin/env python3
"""Ch2 sec:oc-case-study -- online magnetometer hard-iron calibration on
REAL BROAD data (myon aktos-t, TU Berlin, Laidig et al. 2021, CC-BY-4.0).

See the CODE-REQUEST comment near sec:oc-case-study in
book/chapters/02-imu-mag-online-calibration.tex.

The case study proves the chapter end to end on real data:

  (a) CONVERGENCE. Run an ONLINE recursive hard-iron tracker over a clean
      rotation trial with a KNOWN injected hard-iron offset, and show the
      bias estimate converge to it. The tracker is a recursive-least-squares
      sphere fit: for a pure hard-iron b, the measurements lie on a sphere
      of radius F centred at b, so
          ||m - b||^2 = F^2   <=>   ||m||^2 = 2 m^T b + (F^2 - ||b||^2),
      which is LINEAR in theta = [b; c], c = F^2 - ||b||^2, with regressor
      h = [2 m_x, 2 m_y, 2 m_z, 1] and target y = ||m||^2. Recursive LS on
      theta is the natural online form; the one-shot normal-equations
      solution is the batch LLS ellipsoid (sphere) fit we compare against.

  (b) HARD-IRON vs TRANSIENT, AND WHEN TO SWITCH THE GATE ON. Run the SAME
      gated tracker on real disturbance trials. On `attached_magnet` a magnet
      is FIXED to the sensor body, a genuine body-frame hard-iron offset: it
      is absorbed as bias. On `stationary_magnet` A and B a magnet sits in
      the room, so a minority of samples, taken near it, fit no common
      sphere. The gate can only reject them if the estimate is already good
      when the gate switches on. Switched on too early, it tests every
      sample against a wrong sphere and locks the error in. So the seed
      phase ends by a RULE the device computes (`seed_index`), fixed on
      undisturbed trials only, and `02_seed_sweep` shows what a short fixed
      seed does instead, next to the gate-off run on the same samples.

  (c) VERIFICATION. The no-reference self-consistency signal is the
      inclination (dip) angle: a correctly calibrated field has a CONSTANT
      inclination regardless of orientation, so the SPREAD of the
      inclination is a reference-free calibration verdict. We compute it in
      the world frame using the optical attitude truth (opt_quat, which the
      chapter permits as an available attitude black box), and cross-check
      its MEAN against the WMM Berlin reference (F, declination, inclination
      at the recording site). We also report the purely onboard
      accel-vs-mag dip angle (no external reference at all).

  (d) NON-NAIVE METRICS. P50 / P90 / long-tail (max) of the residual
      field-norm error and the inclination error, before vs after
      calibration -- never a bare mean.

Real data throughout. The ONLY synthetic element is the KNOWN hard-iron
offset injected in (a), which is disclosed in-cache and in-print; it exists
so convergence can be scored against a known target. Every WMM number is
read live from `sim.wmm.berlin_field()` (WMM2020 coefficients at BROAD's
2021.35 epoch), never hardcoded.

Run:
    python3 book/code/02_mag_online_calibration.py
    NVMT_FAST=1 python3 book/code/02_mag_online_calibration.py     # smoke test
BROAD trials auto-download (~3-10 MB each, CC-BY-4.0) into ~/.cache/nvmt/broad
(override NVMT_BROAD_DIR). Set BOOK_REFRESH_DATA=1 to recompute the caches.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache, wmm, metrics            # noqa: E402
from sim.loaders import load_broad_trial       # noqa: E402
from sim.schema import DatasetNotFoundError    # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FIGDATA.mkdir(parents=True, exist_ok=True)
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260712

# Injected hard-iron for the convergence demo (uT). Real rotation field +
# this KNOWN offset, so the online estimate can be scored against a target.
B_TRUE_UT = np.array([15.0, -10.0, 8.0])

# Fixed field-norm consistency gate (uT). Motivated by the clean sensor's
# own field-norm spread: on the undisturbed rotation trial the post-fit
# residual has P90 ~1.4 uT, so a threshold of ~3x that (5 uT ~ 0.1 F)
# accepts an honest hard-iron sphere while rejecting a transient that throws
# samples far off any sphere. Reported alongside the clean-sensor scale.
GATE_UT = 5.0
WARMUP_S = 6.0     # (a) ONLY: fixed seed for the convergence demo (trial 06)

# (b) The seed rule. The gate stays off until BOTH hold, each computed from
# past samples only:
#   settled : over the last SETTLE_WIN_S the bias estimate was never more than
#             SETTLE_TOL_UT from where it is now (one fifth of the gate);
#   covered : the smallest eigenvalue of the covariance of m, over the mean of
#             ||m||^2, is at least COVERAGE_MIN. Without this a device lying
#             still would pass, because its estimate does not move either.
# Fixed on RULE_TRIALS alone (2026-12-14). There, 5 s / 1 uT releases at 11 to
# 16 s with the estimate within 1.1 uT of the trial's batch fit. The looser
# 3 s / 1 uT releases trial 02 while still 5.3 uT off, and 3 s / 2 uT makes
# trial 03 reject 80 % of its samples. COVERAGE_MIN is about half the smallest coverage at release (0.0093).
# Disclosure: fixed-seed results on trials 28, 29 and 36 were already known to
# the author; they were not used to pick any of the three constants.
SETTLE_WIN_S = 5.0
SETTLE_TOL_UT = 1.0
COVERAGE_MIN = 0.005

RULE_TRIALS = ("06_undisturbed_fast_rotation_A", "01_undisturbed_slow_rotation_A",
               "02_undisturbed_slow_rotation_B", "03_undisturbed_slow_rotation_C")
HELDOUT_TRIALS = ("19_undisturbed_slow_combined_240s",
                  "20_undisturbed_slow_combined_360s",
                  "21_undisturbed_fast_combined")
ROOM_TRIALS = ("28_disturbed_stationary_magnet_A", "29_disturbed_stationary_magnet_B")
ATTACHED_TRIAL = "36_disturbed_attached_magnet_5cm"
SWEEP_TRIALS = RULE_TRIALS + ROOM_TRIALS + (ATTACHED_TRIAL,)
SWEEP_S = np.arange(1, 31)
OLD_SEED_S = 6.0   # the fixed seed this case study used before the rule


# --------------------------------------------------------------------------
# batch sphere (hard-iron) fit -- one-shot normal equations
# --------------------------------------------------------------------------
def batch_sphere_fit(m):
    """LLS sphere fit: ||m||^2 = 2 m^T b + c. Returns (b, F)."""
    m = np.asarray(m, dtype=float)
    A = np.column_stack([2.0 * m, np.ones(len(m))])
    y = (m ** 2).sum(axis=1)
    theta, *_ = np.linalg.lstsq(A, y, rcond=None)
    b = theta[:3]
    F = float(np.sqrt(max(theta[3] + b @ b, 1e-9)))
    return b, F


# --------------------------------------------------------------------------
# online recursive-least-squares hard-iron tracker (Kalman-style, lambda=1)
# --------------------------------------------------------------------------
def online_hard_iron(m, gate_uT=None, warmup=0, P0=1e4):
    """Track the hard-iron bias online from the field-norm consistency.

    State theta = [b_x, b_y, b_z, c], measurement y = ||m||^2, regressor
    h = [2 m_x, 2 m_y, 2 m_z, 1]. Pure recursive LS (forgetting factor 1) so
    it converges to the batch normal-equations solution and never winds up.

    A sample is GATED OUT (not used to update) when its field-norm residual
    given the current estimate, | ||m - b|| - F |, exceeds `gate_uT` -- i.e.
    it does not lie on the sphere the estimate has settled on. During the
    first `warmup` samples the gate is off so the estimate can form.

    Returns a dict of per-sample histories (bias, F, residual, gated mask).
    """
    m = np.asarray(m, dtype=float)
    n = len(m)
    theta = np.zeros(4)
    P = np.eye(4) * P0
    bias_hist = np.zeros((n, 3))
    F_hist = np.zeros(n)
    resid = np.zeros(n)
    gated = np.zeros(n, dtype=bool)
    for i in range(n):
        mi = m[i]
        h = np.array([2.0 * mi[0], 2.0 * mi[1], 2.0 * mi[2], 1.0])
        y = mi @ mi
        b = theta[:3]
        F = np.sqrt(max(theta[3] + b @ b, 1e-9))
        r = np.linalg.norm(mi - b) - F
        resid[i] = r
        accept = (gate_uT is None) or (i < warmup) or (abs(r) < gate_uT)
        if accept:
            Ph = P @ h
            K = Ph / (1.0 + h @ Ph)
            theta = theta + K * (y - h @ theta)
            P = P - np.outer(K, Ph)
        else:
            gated[i] = True
        b = theta[:3]
        bias_hist[i] = b
        F_hist[i] = np.sqrt(max(theta[3] + b @ b, 1e-9))
    return {"bias": bias_hist, "F": F_hist, "resid": resid, "gated": gated,
            "b_final": bias_hist[-1].copy(), "F_final": float(F_hist[-1])}


def seed_index(m, bias_hist, fs):
    """First sample at which the gate may switch on, or None if never.

    `bias_hist` is the GATE-OFF run. Up to the returned index the gated run is
    the same run, so the rule is causal. Returns (index, settle excursion uT,
    coverage) at release.
    """
    m = np.asarray(m, dtype=float)
    w = int(round(SETTLE_WIN_S * fs))
    k = np.arange(1, len(m) + 1)
    mean = np.cumsum(m, axis=0) / k[:, None]
    second = np.cumsum(m[:, :, None] * m[:, None, :], axis=0) / k[:, None, None]
    cov = second - mean[:, :, None] * mean[:, None, :]
    coverage = np.linalg.eigvalsh(cov)[:, 0] / np.trace(second, axis1=1, axis2=2)
    for i in range(w, len(m)):
        if coverage[i] < COVERAGE_MIN:
            continue
        move = np.sqrt(((bias_hist[i - w:i] - bias_hist[i]) ** 2).sum(axis=1).max())
        if move < SETTLE_TOL_UT:
            return i, float(move), float(coverage[i])
    return None, float("nan"), float("nan")


# --------------------------------------------------------------------------
# self-consistency signals
# --------------------------------------------------------------------------
def world_inclination_deg(m_body, quat_xyzw):
    """Inclination (dip angle below horizontal) of the field expressed in the
    world/ENU frame via the optical attitude. Constant for a calibrated mag,
    regardless of orientation -- the reference-free self-consistency signal.
    Yaw-invariant, so robust to any optical-vs-true-north offset."""
    R = Rotation.from_quat(quat_xyzw)
    m_world = R.apply(m_body)                 # ENU: [East, North, Up]
    horiz = np.linalg.norm(m_world[:, :2], axis=1)
    return np.degrees(np.arctan2(-m_world[:, 2], horiz))   # +down => +incl


def onboard_dip_deg(accel, mag):
    """Purely onboard dip proxy: the angle between gravity (accel) and the
    field. No external reference; noisier under dynamic accel, but a cheap
    field-deployable anomaly signal."""
    gu = accel / np.linalg.norm(accel, axis=1, keepdims=True)
    mu = mag / np.linalg.norm(mag, axis=1, keepdims=True)
    return np.degrees(np.arccos(np.clip((gu * mu).sum(axis=1), -1.0, 1.0)))


def norm_residual(m, b, F):
    """Per-sample | ||m - b|| - F | -- the field-norm consistency error."""
    return np.abs(np.linalg.norm(m - b, axis=1) - F)


# --------------------------------------------------------------------------
# helpers: load a trial's movement-phase mag (+ finite-quat mask, accel)
# --------------------------------------------------------------------------
def _load_trial_arrays(name):
    # NB: IMUSample.slice() does not slice arrays nested in .truth, so we
    # apply the movement mask ourselves to keep mag/accel/quat aligned.
    s = load_broad_trial(name)
    mv = s.truth["movement"].astype(bool)
    mag = s.mag[mv]
    accel = s.accel[mv]
    quat = s.truth["opt_quat_xyzw"][mv]
    fin = np.isfinite(quat).all(axis=1)
    step = 1
    if FAST:   # smoke test: decimate to keep it quick, keep sphere coverage
        step = max(1, len(mag) // 4000)
        mag, accel, quat, fin = mag[::step], accel[::step], quat[::step], fin[::step]
    return {"mag": mag, "accel": accel, "quat": quat, "fin": fin,
            "fs_hz": s.fs_hz, "fs_eff_hz": s.fs_hz / step, "meta": s.meta}


def _decimate(arr, target=2000):
    step = max(1, len(arr) // target)
    return np.asarray(arr)[::step], step


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(HERE), stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "unknown"


def _write_provenance(fig_name, dataset_trials, cache_name, params):
    """Emit a data-side provenance sidecar under book/figures/data/ so the
    figure agent + FIGURES.md can trace every number back to its origin
    (mandatory figure-provenance preference). The figure's own out/*.prov.json
    is Fig's; this records the DATA origin behind the cached arrays. Named
    after the cache (npz) so it sits beside it, with the figure label inside."""
    prov = {
        "figure": fig_name,
        "script": "book/code/02_mag_online_calibration.py",
        "cached_arrays": f"book/figures/data/{cache_name}.npz",
        "data_source": {
            "kind": "real",
            "dataset": "BROAD (Berlin Robust Orientation estimation Assessment Dataset)",
            "citation": "Laidig, Caruso, Cereatti, Seel 2021, Data 6(7):72, doi:10.3390/data6070072",
            "license": "CC-BY-4.0",
            "trials": dataset_trials,
            "units": "mag uT, accel m/s^2, gyro rad/s (physical, no conversion)",
            "attitude_truth": "OptiTrack opt_quat (ENU), used for world-frame inclination",
        },
        "seed": SEED,
        "params": params,
        "git_commit": _git_commit(),
    }
    p = FIGDATA / f"{cache_name}.prov.json"
    p.write_text(json.dumps(prov, indent=2))
    print(f"wrote provenance {p}")


# --------------------------------------------------------------------------
# (a) online convergence on a clean rotation trial + injected hard-iron
# --------------------------------------------------------------------------
def compute_convergence(field):
    trial = "06_undisturbed_fast_rotation_A"
    d = _load_trial_arrays(trial)
    m_clean = d["mag"]
    fs = d["fs_hz"]
    m = m_clean + B_TRUE_UT                       # real field + KNOWN offset

    b_batch, F_batch = batch_sphere_fit(m)
    warmup = int(WARMUP_S * fs) if not FAST else 200
    res = online_hard_iron(m, gate_uT=GATE_UT, warmup=warmup)
    bias = res["bias"]

    err_to_true = np.linalg.norm(bias - B_TRUE_UT, axis=1)
    conv_idx = int(np.argmax(err_to_true < 1.0))    # first sample within 1 uT
    conv_time_s = conv_idx / fs
    final_err_true = float(np.linalg.norm(res["b_final"] - B_TRUE_UT))
    final_err_batch = float(np.linalg.norm(res["b_final"] - b_batch))

    # before/after field-norm (raw vs online-corrected with the final bias)
    norm_before = np.linalg.norm(m, axis=1)
    norm_after = np.linalg.norm(m - res["b_final"], axis=1)

    t = np.arange(len(m)) / fs
    t_d, step = _decimate(t)
    F_wmm = field["F_uT"]

    return {
        # R4.18 span (Ivy, 2026-08-26). Real field, injected offset, movement-gated,
        # and the convergence TIME is a derived quantity whose meaning depends on the
        # trial's rate and on the warm-up: state both, or "converged in N seconds" is
        # unreproducible.
        "span": (f"REAL CARRIER WITH A DISCLOSED INJECTION, ONE BROAD trial: {trial} "
                 f"(Laidig et al. 2021, CC-BY-4.0). **GATED to the MOVEMENT phase** "
                 f"by the trial's own movement flag ({len(m)} samples at "
                 f"{fs:.1f} Hz), because a sphere fit needs rotation; the stationary "
                 f"head and tail are excluded before the tracker starts. A KNOWN "
                 f"hard-iron offset {list(B_TRUE_UT)} uT is added to the real field, "
                 f"so convergence is scored against a TARGET rather than against a "
                 f"second estimate, and BROAD's own hard-iron is small enough that "
                 f"this injection is what makes the effect visible. The recursive "
                 f"tracker runs with a {GATE_UT} uT residual gate and a warm-up of "
                 f"{warmup} samples ({warmup / fs:.1f} s), and the reported "
                 f"convergence index is the FIRST sample whose bias error falls "
                 f"below 1 uT, so it is a threshold crossing on this trial at this "
                 f"rate and not a general settling time. The batch sphere fit over "
                 f"the same gated samples is the comparison arm. F comes from a live "
                 f"WMM lookup for Berlin, so it is a dated model value. Plotted "
                 f"series are decimated; the estimates are not. "
                 + (f"FAST SMOKE ARM: the trial is decimated to about 4000 samples "
                    f"and the warm-up is fixed at 200 samples rather than "
                    f"{WARMUP_S:.0f} s, so BOTH the sample rate and the warm-up "
                    f"differ and no convergence number from this arm is comparable."
                    if FAST else
                    f"FULL arm at the trial's native rate with a {WARMUP_S:.0f} s "
                    f"warm-up; this is the published run.")),
        "provenance": np.array(
            "REAL BROAD 06_undisturbed_fast_rotation_A field (CC-BY-4.0) + a "
            "KNOWN injected hard-iron offset b_true=[15,-10,8] uT, so the "
            "online recursive-LS sphere tracker's convergence can be scored "
            "against a target. F from live WMM2020 Berlin. See "
            "02_mag_online_calibration.py."),
        "seed": np.array(SEED), "trial": np.array(trial),
        "fs_hz": np.array(fs),
        # time-series traces (decimated for plotting)
        "t_s": t_d,
        "bias_est_uT": bias[::step],            # (n,3) online bias estimate
        "F_est_uT": res["F"][::step],
        "err_to_true_uT": err_to_true[::step],
        "norm_before_uT": norm_before[::step],
        "norm_after_uT": norm_after[::step],
        # targets / headline scalars
        "b_true_uT": B_TRUE_UT,
        "b_batch_uT": b_batch,
        "b_final_uT": res["b_final"],
        "F_batch_uT": np.array(F_batch),
        "conv_time_s": np.array(conv_time_s),
        "conv_idx": np.array(conv_idx),
        "final_err_true_uT": np.array(final_err_true),
        "final_err_batch_uT": np.array(final_err_batch),
        "gated_frac": np.array(float(res["gated"][warmup:].mean())),
        # WMM Berlin reference
        "F_wmm_uT": np.array(F_wmm),
        "decl_wmm_deg": np.array(field["declination_deg"]),
        "incl_wmm_deg": np.array(field["inclination_deg"]),
        "wmm_source": np.array(field["source"]),
        "gate_uT": np.array(GATE_UT),
    }


# --------------------------------------------------------------------------
# (b)+(c)+(d) hard-iron vs transient, with the same gated tracker
# --------------------------------------------------------------------------
def _analyse_disturbance(name, field):
    d = _load_trial_arrays(name)
    m, accel, quat, fin = d["mag"], d["accel"], d["quat"], d["fin"]
    fs = d["fs_eff_hz"]

    b_batch, F_batch = batch_sphere_fit(m)
    off = online_hard_iron(m)                       # gate off throughout
    i_on, _, _ = seed_index(m, off["bias"], fs)
    warmup = len(m) if i_on is None else i_on
    res = online_hard_iron(m, gate_uT=GATE_UT, warmup=warmup)
    gated_frac = float(res["gated"][warmup:].mean()) if warmup < len(m) else 0.0
    warmup_s = warmup / fs
    # The per-sample decision variable the gate ACTUALLY tests: the signed
    # field-norm residual against the estimate AT DECISION TIME,
    #   gate_resid_i = ||m_i - b_hat_i|| - F_hat_i,
    # so a sample is gated out (post-warmup) iff |gate_resid_i| >= GATE_UT.
    # Exposing this (not ||m - b_final||) is what makes a "gate = +/-GATE_UT
    # band" figure self-consistent: colour == band membership by construction.
    gate_resid = res["resid"]

    # field-norm residual before (raw, best sphere radius) vs after (batch center)
    nr_before = norm_residual(m, np.zeros(3), F_batch)
    nr_after = norm_residual(m, b_batch, F_batch)
    s_nr_before = metrics.summarize(nr_before)
    s_nr_after = metrics.summarize(nr_after)
    s_nr_gated = metrics.summarize(norm_residual(m, res["b_final"], res["F_final"]))
    s_nr_off = metrics.summarize(norm_residual(m, off["b_final"], off["F_final"]))

    # inclination self-consistency (attitude-referenced), finite quats only
    incl_before = world_inclination_deg(m[fin], quat[fin])
    incl_after = world_inclination_deg((m - b_batch)[fin], quat[fin])
    incl_mean_after = float(np.mean(incl_after))
    ie_before = np.abs(incl_before - np.mean(incl_before))
    ie_after = np.abs(incl_after - incl_mean_after)
    s_ie_before = metrics.summarize(ie_before)
    s_ie_after = metrics.summarize(ie_after)

    # purely onboard dip (no external reference)
    dip = onboard_dip_deg(accel, m)

    t = np.arange(len(m)) / fs
    t_d, step = _decimate(t)
    # decimated inclination trace on the finite-quat timeline
    t_incl = t[fin]
    ti_d, istep = _decimate(t_incl)

    return {
        "trial": name,
        "fs_hz": fs,
        "b_batch_uT": b_batch, "F_batch_uT": F_batch,
        "b_online_final_uT": res["b_final"],
        "b_gateoff_final_uT": off["b_final"],
        "normresid_after_gated": s_nr_gated, "normresid_after_gateoff": s_nr_off,
        "gated_frac": gated_frac,
        "warmup_s": warmup_s,
        # decimated traces for the figure
        "t_s": t_d,
        "norm_before_uT": np.linalg.norm(m, axis=1)[::step],
        "norm_after_uT": np.linalg.norm(m - b_batch, axis=1)[::step],
        # THE gate decision variable (signed residual vs the decision-time
        # estimate); |gate_resid_uT| >= gate_uT AND t_s >= warmup_s <=> gated.
        "gate_resid_uT": gate_resid[::step],
        "gated_mask": res["gated"][::step],
        "t_incl_s": ti_d,
        "incl_before_deg": incl_before[::istep],
        "incl_after_deg": incl_after[::istep],
        "incl_mean_after_deg": incl_mean_after,
        "incl_std_before_deg": float(np.std(incl_before)),
        "incl_std_after_deg": float(np.std(incl_after)),
        "dip_std_deg": float(np.std(dip)),
        # non-naive metrics (P50/P90/max) before vs after
        "normresid_before": s_nr_before, "normresid_after": s_nr_after,
        "inclerr_before": s_ie_before, "inclerr_after": s_ie_after,
    }


def compute_bias_vs_transient(field):
    hard = _analyse_disturbance(ATTACHED_TRIAL, field)   # body-fixed hard-iron
    trans = _analyse_disturbance(ROOM_TRIALS[0], field)  # environmental transient

    out = {
        # R4.18 span (Ivy, 2026-08-26). TWO trials that are deliberately NOT pooled:
        # the whole result is the CONTRAST between them, so anything that averages
        # the two destroys it. Also: the inclination arm runs on a subset of the
        # samples the norm arm uses, because optical truth is not finite everywhere.
        "span": (f"REAL, TWO BROAD disturbance trials (Laidig et al. 2021, "
                 f"CC-BY-4.0) analysed SEPARATELY and never pooled, because the "
                 f"result IS the contrast: {hard['trial']} at "
                 f"{hard['fs_hz']:.1f} Hz, where a magnet is FIXED to the sensor "
                 f"body and is therefore a genuine body-frame hard-iron a "
                 f"calibrator should absorb, versus {trans['trial']} at "
                 f"{trans['fs_hz']:.1f} Hz, where the magnet is in the ENVIRONMENT "
                 f"and reaches only the samples taken near it. Both are **GATED "
                 f"to the MOVEMENT phase** by each trial's own movement flag before "
                 f"anything is computed. Nothing is injected here: unlike this "
                 f"chapter's other mag caches, both disturbances are physically "
                 f"real, which is why these trials were chosen. **THE INCLINATION "
                 f"ARM USES FEWER SAMPLES THAN THE NORM ARM**: world-frame "
                 f"inclination needs OptiTrack attitude, so only samples with a "
                 f"finite optical quaternion enter it, while the field-norm "
                 f"statistics use every movement-phase sample. The online tracker "
                 f"runs twice on the same samples: `*_b_gateoff_final_uT` with no "
                 f"gate at all, and `*_b_online_final_uT` with a {GATE_UT} uT "
                 f"residual gate that switches on at `*_warmup_s`. That time is "
                 f"computed per trial by the seed rule: the estimate stayed within "
                 f"{SETTLE_TOL_UT} uT over the last {SETTLE_WIN_S:.0f} s and the "
                 f"coverage is at least {COVERAGE_MIN}; the constants were fixed on "
                 f"four undisturbed trials (see 02_seed_sweep). `*_gated_frac` is "
                 f"the rejected share of the samples AFTER that time only. "
                 f"`*_normresid_before_*` is | ||m|| - F_batch | with no bias "
                 f"removed; `*_normresid_after_*` uses the trial's own BATCH fit; "
                 f"`*_normresid_after_gated_*` and `*_normresid_after_gateoff_*` use "
                 f"that tracker run's final bias and radius. All four cover every "
                 f"movement-phase sample, including the seed phase and the samples "
                 f"the gate rejected. The gate decision variable published here is the "
                 f"signed residual against the estimate AT DECISION TIME, not "
                 f"against the final bias, so a band drawn at +/-{GATE_UT} uT "
                 f"matches the gate by construction. F, declination and inclination "
                 f"come from a live WMM lookup for Berlin, a dated model value. "
                 f"Traces are decimated on two different timelines (all samples, and "
                 f"the finite-quaternion subset); every statistic uses the "
                 f"undecimated arrays. "
                 + ("FAST SMOKE ARM: each trial decimated to about 4000 samples and "
                    "the seed rule run at the decimated rate, so no number here is "
                    "the published one." if FAST else
                    "FULL arm at native rates; this is the published run.")),
        "provenance": np.array(
            "REAL BROAD (CC-BY-4.0): 36_disturbed_attached_magnet_5cm (magnet "
            "FIXED to the sensor body = calibratable hard-iron) vs "
            "28_disturbed_stationary_magnet_A (environmental magnet = "
            "transient that reaches some samples). Same gated online tracker on both; "
            "inclination via OptiTrack opt_quat; WMM2020 Berlin reference. "
            "See 02_mag_online_calibration.py."),
        "seed": np.array(SEED),
        "gate_uT": np.array(GATE_UT),
        "F_wmm_uT": np.array(field["F_uT"]),
        "decl_wmm_deg": np.array(field["declination_deg"]),
        "incl_wmm_deg": np.array(field["inclination_deg"]),
        "wmm_source": np.array(field["source"]),
        "hard_label": np.array("attached magnet 5 cm (body-fixed hard-iron)"),
        "trans_label": np.array("stationary magnet A (environmental transient)"),
    }
    for tag, r in (("hard", hard), ("trans", trans)):
        out[f"{tag}_trial"] = np.array(r["trial"])
        out[f"{tag}_b_batch_uT"] = r["b_batch_uT"]
        out[f"{tag}_b_online_final_uT"] = r["b_online_final_uT"]
        out[f"{tag}_b_gateoff_final_uT"] = r["b_gateoff_final_uT"]
        out[f"{tag}_F_batch_uT"] = np.array(r["F_batch_uT"])
        out[f"{tag}_gated_frac"] = np.array(r["gated_frac"])
        out[f"{tag}_warmup_s"] = np.array(r["warmup_s"])
        out[f"{tag}_t_s"] = r["t_s"]
        out[f"{tag}_norm_before_uT"] = r["norm_before_uT"]
        out[f"{tag}_norm_after_uT"] = r["norm_after_uT"]
        out[f"{tag}_gate_resid_uT"] = r["gate_resid_uT"]
        out[f"{tag}_gated_mask"] = r["gated_mask"]
        out[f"{tag}_t_incl_s"] = r["t_incl_s"]
        out[f"{tag}_incl_before_deg"] = r["incl_before_deg"]
        out[f"{tag}_incl_after_deg"] = r["incl_after_deg"]
        out[f"{tag}_incl_mean_after_deg"] = np.array(r["incl_mean_after_deg"])
        out[f"{tag}_incl_std_before_deg"] = np.array(r["incl_std_before_deg"])
        out[f"{tag}_incl_std_after_deg"] = np.array(r["incl_std_after_deg"])
        out[f"{tag}_dip_std_deg"] = np.array(r["dip_std_deg"])
        for metric, s in (("normresid_before", r["normresid_before"]),
                          ("normresid_after", r["normresid_after"]),
                          ("normresid_after_gated", r["normresid_after_gated"]),
                          ("normresid_after_gateoff", r["normresid_after_gateoff"]),
                          ("inclerr_before", r["inclerr_before"]),
                          ("inclerr_after", r["inclerr_after"])):
            out[f"{tag}_{metric}_p50"] = np.array(s.p50)
            out[f"{tag}_{metric}_p90"] = np.array(s.p90)
            out[f"{tag}_{metric}_max"] = np.array(s.max)
    return out, hard, trans


# --------------------------------------------------------------------------
# (b) the seed rule on every trial, and the fixed-seed sweep
# --------------------------------------------------------------------------
def compute_seed_sweep():
    trials = RULE_TRIALS + HELDOUT_TRIALS + ROOM_TRIALS + (ATTACHED_TRIAL,)
    data = {n: _load_trial_arrays(n) for n in trials}
    batch = {n: batch_sphere_fit(data[n]["mag"]) for n in trials}

    # The device's own bias: mean of the batch fits on the four rule trials.
    b_rule = np.array([batch[n][0] for n in RULE_TRIALS])
    b_ref = b_rule.mean(axis=0)
    F_ref = float(np.mean([batch[n][1] for n in RULE_TRIALS]))
    ref_dist = np.linalg.norm(b_rule - b_ref, axis=1)

    rows = {k: [] for k in (
        "n_samples", "duration_s", "b_batch_uT", "b_gateoff_uT", "b_gated_uT",
        "b_seed6_uT", "seed_rule_s", "seed_rule_released", "seed_move_uT",
        "seed_coverage", "seed_err_batch_uT", "gated_frac", "gated_frac_seed6",
        "off_ref_sphere_frac", "off_ref_sphere_frac_first6s",
        "rejected_on_ref_sphere_frac", "rejected_on_ref_sphere_frac_seed6")}
    nr = {f"normresid_{a}_{q}": [] for a in ("before", "batch", "gateoff", "gated")
          for q in ("p50", "p90", "max")}
    sweep_b = np.full((len(SWEEP_TRIALS), len(SWEEP_S), 3), np.nan)
    sweep_g = np.full((len(SWEEP_TRIALS), len(SWEEP_S)), np.nan)

    def rejected(run, i0):
        return float(run["gated"][i0:].mean()) if i0 < len(run["gated"]) else 0.0

    for n in trials:
        m, fs = data[n]["mag"], data[n]["fs_eff_hz"]
        b_b, F_b = batch[n]
        off = online_hard_iron(m)
        i_on, move, coverage = seed_index(m, off["bias"], fs)
        i0 = len(m) if i_on is None else i_on
        run = online_hard_iron(m, GATE_UT, i0)
        i6 = int(OLD_SEED_S * fs)
        run6 = online_hard_iron(m, GATE_UT, i6)
        # Samples more than one gate off the DEVICE's own sphere. Undefined for
        # the attached magnet, whose true sphere is shifted.
        attached = n == ATTACHED_TRIAL
        off_ref = norm_residual(m, b_ref, F_ref) >= GATE_UT

        def on_sphere_share(r):
            g = r["gated"]
            return float((~off_ref[g]).mean()) if g.any() and not attached else np.nan

        for k, v in (
                ("n_samples", len(m)), ("duration_s", len(m) / fs),
                ("b_batch_uT", b_b), ("b_gateoff_uT", off["b_final"]),
                ("b_gated_uT", run["b_final"]), ("b_seed6_uT", run6["b_final"]),
                ("seed_rule_s", i0 / fs), ("seed_rule_released", i_on is not None),
                ("seed_move_uT", move), ("seed_coverage", coverage),
                ("seed_err_batch_uT",
                 float(np.linalg.norm(off["bias"][min(i0, len(m) - 1)] - b_b))),
                ("gated_frac", rejected(run, i0)), ("gated_frac_seed6", rejected(run6, i6)),
                ("off_ref_sphere_frac", np.nan if attached else float(off_ref.mean())),
                ("off_ref_sphere_frac_first6s",
                 np.nan if attached else float(off_ref[:i6].mean())),
                ("rejected_on_ref_sphere_frac", on_sphere_share(run)),
                ("rejected_on_ref_sphere_frac_seed6", on_sphere_share(run6))):
            rows[k].append(v)
        for arm, b, F in (("before", np.zeros(3), F_b), ("batch", b_b, F_b),
                          ("gateoff", off["b_final"], off["F_final"]),
                          ("gated", run["b_final"], run["F_final"])):
            st = metrics.summarize(norm_residual(m, b, F))
            for q in ("p50", "p90", "max"):
                nr[f"normresid_{arm}_{q}"].append(getattr(st, q))
        if n in SWEEP_TRIALS:
            a = SWEEP_TRIALS.index(n)
            for c, sec in enumerate(SWEEP_S):
                i = int(sec * fs)
                g = online_hard_iron(m, GATE_UT, i)
                sweep_b[a, c], sweep_g[a, c] = g["b_final"], rejected(g, i)

    out = {k: np.array(v) for k, v in {**rows, **nr}.items()}
    # Scored against the device's own bias everywhere except the attached
    # magnet, where the target is the magnet's offset: that trial's batch fit.
    target = np.array([batch[n][0] if n == ATTACHED_TRIAL else b_ref for n in trials])
    for arm in ("batch", "gateoff", "gated", "seed6"):
        out[f"err_{arm}_uT"] = np.linalg.norm(out[f"b_{arm}_uT"] - target, axis=1)
    sweep_target = np.array([target[trials.index(n)] for n in SWEEP_TRIALS])
    sweep_err = np.linalg.norm(sweep_b - sweep_target[:, None], axis=2)
    # Shortest swept seed from which it and every longer one end within 1 uT of
    # where the 30 s seed ends AND reject under half the samples. Both limbs: a
    # run can end near the right bias after rejecting most of a clean trial (03).
    ok = ((np.linalg.norm(sweep_b - sweep_b[:, -1:], axis=2) < SETTLE_TOL_UT)
          & (sweep_g < 0.5))
    safe = np.array([SWEEP_S[len(SWEEP_S) - int(np.argmin(np.r_[o[::-1], False]))]
                     for o in ok])
    out.update({
        "span": (
            f"REAL, ten BROAD trials (Laidig et al. 2021, CC-BY-4.0), never pooled, "
            f"nothing injected; every row is one trial, in the order of `trials`. "
            f"MOVEMENT phase only, by each trial's own flag, with time counted in "
            f"movement samples. Roles: rule = the four undisturbed rotation trials "
            f"on which the seed rule was fixed; heldout = undisturbed, not used to "
            f"fix it; room = magnet fixed in the room; attached = magnet fixed to "
            f"the sensor. `b_batch`, `b_gateoff` and `b_gated` are the batch fit, "
            f"the tracker with no gate, and the tracker with a {GATE_UT} uT gate that "
            f"switches on at `seed_rule_s`; `b_seed6` switches it on at a fixed "
            f"{OLD_SEED_S:.0f} s. All use every movement sample, less those the gate "
            f"rejects. `seed_err_batch_uT` is the distance from the batch fit of the "
            f"same trial at the moment the gate switches on. `gated_frac*` is the "
            f"rejected share of samples AFTER the seed phase. `normresid_*` covers "
            f"ALL movement samples, rejected ones included. `err_*_uT` is the "
            f"distance to `b_ref_uT`, the mean batch fit of the four rule trials, "
            f"whose own distances to that mean are `b_ref_spread_uT`: differences "
            f"below that spread are not resolved, and on the rule trials the "
            f"reference contains the trial itself. The attached trial is scored "
            f"against its own batch fit instead, which is not independent. "
            f"`off_ref_sphere_frac` is the share of samples at least {GATE_UT} uT off "
            f"the reference sphere, over the trial and over its first 6 s; "
            f"`rejected_on_ref_sphere_frac*` is the share of REJECTED samples that "
            f"lie within {GATE_UT} uT of that sphere, so were good. `sweep_*` is one "
            f"full gated run per fixed seed length, rows `sweep_trials`, columns "
            f"`sweep_seed_s`; `sweep_shortest_safe_seed_s` is the shortest swept seed "
            f"from which it and every longer one end within {SETTLE_TOL_UT} uT of the "
            f"30 s seed's bias and reject under half the samples. "
            + ("FAST SMOKE ARM: trials decimated to about 4000 samples; no number "
               "here is the published one." if FAST else
               "FULL arm at native rates; this is the published run.")),
        "provenance": np.array(
            "REAL BROAD (CC-BY-4.0); seed rule, gate-off run, batch fit and "
            "fixed-seed sweep. See 02_mag_online_calibration.py."),
        "seed": np.array(SEED), "gate_uT": np.array(GATE_UT),
        "settle_win_s": np.array(SETTLE_WIN_S), "settle_tol_uT": np.array(SETTLE_TOL_UT),
        "coverage_min": np.array(COVERAGE_MIN),
        "trials": np.array(trials),
        "roles": np.array(["rule"] * len(RULE_TRIALS) + ["heldout"] * len(HELDOUT_TRIALS)
                          + ["room"] * len(ROOM_TRIALS) + ["attached"]),
        "b_ref_uT": b_ref, "F_ref_uT": np.array(F_ref), "b_ref_spread_uT": ref_dist,
        "sweep_trials": np.array(SWEEP_TRIALS), "sweep_seed_s": SWEEP_S,
        "sweep_b_final_uT": sweep_b, "sweep_gated_frac": sweep_g,
        "sweep_err_uT": sweep_err, "sweep_shortest_safe_seed_s": safe,
    })
    return out


# --------------------------------------------------------------------------
def main():
    print(f"=== 02_mag_online_calibration (FAST={FAST}) ===")

    # WMM Berlin reference (live, WMM2020 @ BROAD epoch 2021.35 -- never hardcoded)
    try:
        field = wmm.berlin_field()
    except wmm.WMMUnavailableError as e:
        print(e); sys.exit(1)
    print("\n-- WMM Berlin reference (BROAD site 52.512N,13.327E) --")
    print(f"  F = {field['F_uT']:.2f} uT   declination = {field['declination_deg']:+.2f} deg   "
          f"inclination = {field['inclination_deg']:.2f} deg")
    print(f"  epoch {field['decimal_year']:.2f}  coeffs {field['coefficients_file']}")

    suffix = "_fast" if FAST else ""
    try:
        conv = cache.cache("02_online_convergence" + suffix, lambda: compute_convergence(field))
        bvt = cache.cache("02_bias_vs_transient" + suffix,
                          lambda: compute_bias_vs_transient(field)[0])
        swp = cache.cache("02_seed_sweep" + suffix, compute_seed_sweep)
    except DatasetNotFoundError as e:
        print("\nBROAD data unavailable (offline) and no cache present -- cannot compute.")
        print(e); sys.exit(1)

    def sc(d, k):   # scalar out of a cached 0-d array
        return float(np.asarray(d[k]))

    # ---- (a) convergence ----
    print("\n-- (a) ONLINE CONVERGENCE (clean rotation + injected hard-iron) --")
    print(f"  injected b_true      = {np.round(conv['b_true_uT'], 2)} uT  (|b|={np.linalg.norm(conv['b_true_uT']):.2f})")
    print(f"  batch LLS sphere fit = {np.round(conv['b_batch_uT'], 2)} uT  F={sc(conv,'F_batch_uT'):.2f}")
    print(f"  online final estimate= {np.round(conv['b_final_uT'], 2)} uT")
    print(f"  final error vs true  = {sc(conv,'final_err_true_uT'):.3f} uT "
          f"(= the sensor's own native hard-iron, also absorbed)")
    print(f"  final error vs batch = {sc(conv,'final_err_batch_uT'):.4f} uT (online -> batch)")
    print(f"  converged <1 uT of target in {sc(conv,'conv_time_s'):.2f} s "
          f"({int(sc(conv,'conv_idx'))} samples)")

    # ---- (b) hard-iron vs transient ----
    print("\n-- (b) HARD-IRON vs TRANSIENT (same gated tracker, gate = "
          f"{sc(bvt,'gate_uT'):.1f} uT ~ 0.1 F) --")
    print(f"  {'':26s} {'|b|_online':>11s} {'gated%':>8s} {'normresid P90->':>16s} {'max->':>13s}")
    for tag, pre in (("HARD-IRON (attached 5cm)", "hard"), ("TRANSIENT (stationary A)", "trans")):
        p90b, p90a = sc(bvt, f"{pre}_normresid_before_p90"), sc(bvt, f"{pre}_normresid_after_p90")
        maxb, maxa = sc(bvt, f"{pre}_normresid_before_max"), sc(bvt, f"{pre}_normresid_after_max")
        bmag = float(np.linalg.norm(bvt[f"{pre}_b_online_final_uT"]))
        print(f"  {tag:26s} {bmag:>10.2f}  {100*sc(bvt, pre+'_gated_frac'):>7.1f}  "
              f"{p90b:>6.2f}->{p90a:<7.2f} {maxb:>5.1f}->{maxa:<6.1f}")
    print("\n-- (b) SEED RULE: gate on once the estimate moved < "
          f"{SETTLE_TOL_UT:.0f} uT in {SETTLE_WIN_S:.0f} s and coverage >= {COVERAGE_MIN} --")
    spread = np.asarray(swp["b_ref_spread_uT"])
    print(f"  reference bias {np.round(swp['b_ref_uT'], 2)} uT, spread of its four trials "
          f"{spread.min():.2f} to {spread.max():.2f} uT")
    print(f"  {'trial':36s} {'role':8s} {'seed s':>6s} {'|b| gated/off/batch/6s':>25s} "
          f"{'err gated/off/batch/6s':>25s} {'rej%':>5s} {'rej% 6s':>7s}")
    for a, n in enumerate(swp["trials"]):
        norms = [np.linalg.norm(swp[f"b_{k}_uT"][a]) for k in ("gated", "gateoff", "batch", "seed6")]
        errs = [swp[f"err_{k}_uT"][a] for k in ("gated", "gateoff", "batch", "seed6")]
        print(f"  {str(n):36s} {str(swp['roles'][a]):8s} {swp['seed_rule_s'][a]:6.1f} "
              + " ".join(f"{v:5.2f}" for v in norms) + "   "
              + " ".join(f"{v:5.2f}" for v in errs)
              + f"  {100 * swp['gated_frac'][a]:5.1f} {100 * swp['gated_frac_seed6'][a]:7.1f}")
    print("  shortest fixed seed that does not derail (s): "
          + ", ".join(f"{str(n)[:2]}: {v}" for n, v in
                      zip(swp["sweep_trials"], swp["sweep_shortest_safe_seed_s"])))

    # ---- (c) inclination self-consistency + WMM cross-check ----
    incl_wmm = sc(bvt, "incl_wmm_deg")
    print("\n-- (c) INCLINATION SELF-CONSISTENCY (attitude-referenced) + WMM cross-check --")
    for tag, pre in (("HARD-IRON (attached 5cm)", "hard"), ("TRANSIENT (stationary A)", "trans")):
        print(f"  {tag:22s} incl std {sc(bvt, pre+'_incl_std_before_deg'):.2f} -> "
              f"{sc(bvt, pre+'_incl_std_after_deg'):.2f} deg  | mean {sc(bvt, pre+'_incl_mean_after_deg'):.2f} deg "
              f"(WMM {incl_wmm:.2f})  | onboard dip std {sc(bvt, pre+'_dip_std_deg'):.1f} deg")
    print("  => batch-fit calibration shrinks the attached magnet's scatter, not the room magnet's. "
          "Mean matches WMM within "
          f"~{abs(sc(bvt,'hard_incl_mean_after_deg')-incl_wmm):.1f} deg (real indoor distortion).")

    # ---- (d) non-naive metrics table ----
    print("\n-- (d) NON-NAIVE METRICS (before -> after calibration) --")
    for tag, pre in (("HARD-IRON (attached 5cm)", "hard"), ("TRANSIENT (stationary A)", "trans")):
        print(f"  {tag}")
        print(f"    field-norm err (uT): P50 {sc(bvt,pre+'_normresid_before_p50'):.2f}->"
              f"{sc(bvt,pre+'_normresid_after_p50'):.2f}  "
              f"P90 {sc(bvt,pre+'_normresid_before_p90'):.2f}->{sc(bvt,pre+'_normresid_after_p90'):.2f}  "
              f"max {sc(bvt,pre+'_normresid_before_max'):.2f}->{sc(bvt,pre+'_normresid_after_max'):.2f}")
        print(f"    inclination err(deg): P50 {sc(bvt,pre+'_inclerr_before_p50'):.2f}->"
              f"{sc(bvt,pre+'_inclerr_after_p50'):.2f}  "
              f"P90 {sc(bvt,pre+'_inclerr_before_p90'):.2f}->{sc(bvt,pre+'_inclerr_after_p90'):.2f}  "
              f"max {sc(bvt,pre+'_inclerr_before_max'):.2f}->{sc(bvt,pre+'_inclerr_after_max'):.2f}")

    # ---- provenance sidecars for the figure agent ----
    if not FAST:
        _write_provenance("fig:oc-online-convergence",
                          ["06_undisturbed_fast_rotation_A (+injected hard-iron)"],
                          "02_online_convergence",
                          {"b_true_uT": B_TRUE_UT.tolist(), "gate_uT": GATE_UT,
                           "warmup_s": WARMUP_S, "wmm": field["coefficients_file"]})
        _write_provenance("fig:oc-bias-vs-transient",
                          ["36_disturbed_attached_magnet_5cm",
                           "28_disturbed_stationary_magnet_A"],
                          "02_bias_vs_transient",
                          {"gate_uT": GATE_UT, "settle_win_s": SETTLE_WIN_S,
                           "settle_tol_uT": SETTLE_TOL_UT, "coverage_min": COVERAGE_MIN,
                           "hard_warmup_s": sc(bvt, "hard_warmup_s"),
                           "trans_warmup_s": sc(bvt, "trans_warmup_s"),
                           "wmm": field["coefficients_file"]})
        _write_provenance("seed rule and seed-length sweep (sec:oc-case-study)",
                          [str(n) for n in swp["trials"]], "02_seed_sweep",
                          {"gate_uT": GATE_UT, "settle_win_s": SETTLE_WIN_S,
                           "settle_tol_uT": SETTLE_TOL_UT, "coverage_min": COVERAGE_MIN,
                           "sweep_seed_s": SWEEP_S.tolist()})

    print("\nCached:")
    print(f"  book/figures/data/02_online_convergence{suffix}.npz")
    print(f"  book/figures/data/02_bias_vs_transient{suffix}.npz")
    print(f"  book/figures/data/02_seed_sweep{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
