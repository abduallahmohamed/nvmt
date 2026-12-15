#!/usr/bin/env python3
"""Ch1 sec:accel-manual-cal -- six-position closed form + full multi-position
nonlinear least squares accelerometer calibration (eq:sixpos, eq:accel-cal-lsq).

See the CODE-REQUEST comment near \\label{code:accel-cal} in
book/chapters/01-imu-eye-view.tex.

  1. Synthesize static-pose accel data with KNOWN injected bias, scale,
     misalignment, noise (sim/configs/accel_calibration.yaml).
  2. Six-position closed form (eq:sixpos) -- warm start.
  3. Full multi-position nonlinear least squares (eq:accel-cal-lsq),
     Levenberg-Marquardt with a JAX-autodiff Jacobian, recovering the 9
     parameters (3 bias + 6 lower-triangular correction-matrix entries).
  4. Report recovered-vs-injected error (P50/P90 across axes).
  5. Optional: re-fit at a different temperature to show the parameters shift.
  6. REAL-DATA note: TUM VI's real IMU logs do NOT include a real six-position
     calibration sequence (see "REAL-DATA LIMITATION" below) -- the real-data
     component here is the single-pose gravity-norm sanity check from the
     REAL TUM VI imu-static log (reusing 01_noise_budget's cached real
     analysis), which is honest but partial: it validates ONE pose, not a
     full multi-position fit.

Run:
    python3 book/code/01_accel_calibration.py
    NVMT_FAST=1 python3 book/code/01_accel_calibration.py
"""
import csv
import os
import sys
from pathlib import Path

import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import units, config, cache, scenarios, metrics  # noqa: E402
from sim.imu_model import AxisParams, IMUErrorParams  # noqa: E402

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


# --------------------------------------------------------------------------
# 1-2. six-position closed form (eq:sixpos)
# --------------------------------------------------------------------------
AXIS_POSE_PAIRS = [(4, 5, 0), (2, 3, 1), (0, 1, 2)]  # (+pose_id, -pose_id, axis)


def six_position_closed_form(sample):
    g = units.G0
    bias = np.zeros(3)
    scale = np.zeros(3)
    for pos_id, neg_id, k in AXIS_POSE_PAIRS:
        r_pos = sample.accel[sample.pose_id == pos_id, k].mean()
        r_neg = sample.accel[sample.pose_id == neg_id, k].mean()
        bias[k] = (r_pos + r_neg) / 2.0
        scale[k] = (r_pos - r_neg) / (2 * g) - 1.0
    return bias, scale


# --------------------------------------------------------------------------
# 3. full multi-position nonlinear least squares (eq:accel-cal-lsq)
# --------------------------------------------------------------------------
def _params_to_C_b(x):
    c11, c21, c22, c31, c32, c33, bx, by, bz = x
    C = jnp.array([[c11, 0.0, 0.0],
                   [c21, c22, 0.0],
                   [c31, c32, c33]])
    b = jnp.array([bx, by, bz])
    return C, b


def _residuals(x, f_tilde, g):
    """r_i = ||C (f_tilde_i - b)|| - g -- eq:accel-cal-lsq, C approximating
    (S_a M_a)^-1. C is parameterized LOWER-TRIANGULAR (6 free entries) rather
    than a full 3x3 (9 entries) because the gravity-magnitude constraint alone
    cannot identify a rotation applied to the correction (||Rv|| = ||v|| for
    any rotation R): only 6 of the 9 entries of a general correction matrix
    are observable from |f|=g data, which is exactly why the chapter's
    equation calls out "the upper-triangular S_a M_a" -- 3 scale + 3
    misalignment, not a free 3x3."""
    C, b = _params_to_C_b(x)
    corrected = (f_tilde - b) @ C.T
    return jnp.linalg.norm(corrected, axis=1) - g


_residuals_jit = jax.jit(_residuals)
_jac_jit = jax.jit(jax.jacfwd(_residuals, argnums=0))


def _residuals_np(x, f_tilde, g):
    return np.asarray(_residuals_jit(jnp.asarray(x), f_tilde, g))


def _jac_np(x, f_tilde, g):
    return np.asarray(_jac_jit(jnp.asarray(x), f_tilde, g))


def full_lsq_fit(sample, bias0, scale0):
    """Levenberg-Marquardt fit of the 9 params, JAX-autodiff Jacobian,
    warm-started from the six-position closed form. Fits against the
    PER-POSE MEAN reading (each static dwell has a single true specific
    force, so averaging removes white noise before the nonlinear fit --
    standard practice, and keeps the N=n_poses, unknowns=9 problem
    well-determined even with few tilted poses)."""
    pose_ids = np.unique(sample.pose_id)
    f_pose_mean = np.array([sample.accel[sample.pose_id == p].mean(axis=0) for p in pose_ids])

    C0_diag = 1.0 / (1.0 + scale0)
    x0 = np.array([C0_diag[0], 0.0, C0_diag[1], 0.0, 0.0, C0_diag[2], *bias0])

    sol = least_squares(_residuals_np, x0, jac=_jac_np, method="lm",
                         args=(f_pose_mean, units.G0), xtol=1e-14, ftol=1e-14)
    C_hat, b_hat = _params_to_C_b(sol.x)
    C_hat, b_hat = np.asarray(C_hat), np.asarray(b_hat)
    SM_hat = np.linalg.inv(C_hat)  # estimate of S_a @ M_a
    scale_hat = np.diag(SM_hat) - 1.0
    misalign_hat = SM_hat - np.diag(np.diag(SM_hat))
    return {"sol": sol, "C_hat": C_hat, "b_hat": b_hat, "SM_hat": SM_hat,
            "scale_hat": scale_hat, "misalign_hat": misalign_hat,
            "residual_rms_ug": units.ms2_to_ug(float(np.sqrt(np.mean(sol.fun ** 2))))}


# --------------------------------------------------------------------------
# 5 (optional). Temperature shift demo
# --------------------------------------------------------------------------
def temperature_shift_demo(params: IMUErrorParams, T_new_C=45.0):
    """What the SM_a/bias would be at a different temperature -- the closed-form
    analytic shift, not a re-simulated fit (sec:accel-manual-cal 'why one
    calibration is not enough'). AxisParams.SM()/bias_at() already implement
    the TCO model exactly as used inside apply_measurement_model."""
    SM_ref = params.accel.SM(T_C=params.T_ref_C, T_ref_C=params.T_ref_C)
    SM_new = params.accel.SM(T_C=T_new_C, T_ref_C=params.T_ref_C)
    bias_ref = params.accel.bias_at(T_C=params.T_ref_C, T_ref_C=params.T_ref_C)
    bias_new = params.accel.bias_at(T_C=T_new_C, T_ref_C=params.T_ref_C)
    return {
        "T_ref_C": params.T_ref_C, "T_new_C": T_new_C,
        "scale_shift_pct": (np.diag(SM_new) - np.diag(SM_ref)) * 100.0,
        "bias_shift_ug": units.ms2_to_ug(bias_new - bias_ref),
    }


# --------------------------------------------------------------------------
# 6. REAL-DATA component
# --------------------------------------------------------------------------
def real_data_note():
    """See docstring: TUM VI's dynamic imu-calib sequence has ZERO windows of
    even 0.3s with low accel+gyro variance (checked directly -- 5th-percentile
    windowed variance is still ~0.005 rad^2/s^2 on gyro, i.e. NOT a rest
    interval), so no real multi-position static-pose dataset is available to
    drive eq:sixpos/eq:accel-cal-lsq end to end. The honest real-data
    component we CAN offer is the single-pose gravity-norm check already
    computed from the real (genuinely static) TUM VI imu-static log in
    01_noise_budget.py -- reused here, not recomputed."""
    p = FIGDATA / "01_noise_budget_synthetic.npz"
    real_p = FIGDATA / "01_noise_budget_tumvi_real.npz"
    if not real_p.exists():
        return None
    # LOAD, never cache(): `cache.cache(name, lambda: None)` was a load-only idiom
    # that works ONLY while the file exists and BOOK_REFRESH_DATA is unset. Under the
    # R4.18 regen check (BOOK_REFRESH_DATA=1) it calls the lambda, hands None to
    # require_span, and dies with a TypeError instead of emitting or reporting -- so
    # the idiom would have crashed the very command that verifies this wave. The read
    # is already guarded by p.exists() above. (Ivy, 2026-08-26, span wave.)
    synth = dict(np.load(p, allow_pickle=True)) if p.exists() else None
    if synth is None:
        return None
    grav_res_ug = synth["accel_gravity_residual_ug"]
    return {
        "note": ("no real multi-position accelerometer calibration dataset found; TUM VI "
                 "imu-calib is a continuous dynamic 6-DOF excitation with no static dwell "
                 "(checked: 0/172 windows of 0.3s pass a joint accel+gyro low-variance test)"),
        "real_single_pose_gravity_residual_ug": grav_res_ug,
    }


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def build_dataset(seed):
    params = config.imu_params_from_yaml("accel_calibration.yaml")
    fs_hz = 50.0
    dwell_s = 5.0 if FAST else 20.0

    def compute():
        sample = scenarios.six_position(params, fs_hz=fs_hz, dwell_s=dwell_s, seed=seed, n_tilted=6)
        n_poses = int(sample.pose_id.max()) + 1
        return {
            # R4.18 span (Ivy, 2026-08-26). Written from what the emitter includes:
            # sim.scenarios.six_position holds 6 axis-aligned poses (+/-x, +/-y, +/-z)
            # and 6 RANDOM TILTED poses drawn from seed+777, each for the full dwell.
            "span": (f"SYNTHETIC six-position calibration record, ALL {n_poses} static "
                     f"poses and every sample of each: the 6 axis-aligned faces "
                     f"(+/-x, +/-y, +/-z) plus 6 randomly tilted poses drawn from "
                     f"seed+777, each held {dwell_s:.0f} s at {fs_hz:.0f} Hz for "
                     f"{len(sample.t)} samples in total. True angular rate is zero and "
                     f"every sample is static, so nothing is gated or clipped out. "
                     f"Injected error truth comes from configs/accel_calibration.yaml, "
                     f"seed {seed}. "
                     + ("FAST SMOKE ARM: 5 s dwell, 3000 samples; NOT the published "
                        "run, whose numbers come from the 20 s / 12000-sample arm."
                        if FAST else
                        "FULL arm: 20 s dwell, 12000 samples; this is the published run.")),
            "t": sample.t, "accel": sample.accel, "pose_id": sample.pose_id,
        }

    cache_name = "01_accel_sixpos" + ("_fast" if FAST else "")
    raw = cache.cache(cache_name, compute)

    # rebuild a lightweight object exposing .accel/.pose_id (cache() only stores arrays)
    class _S:
        pass
    s = _S()
    s.accel, s.pose_id, s.t = raw["accel"], raw["pose_id"].astype(int), raw["t"]
    return params, s


def main():
    print(f"=== 01_accel_calibration (FAST={FAST}) ===")
    cfg = config.load_yaml("accel_calibration.yaml")
    seed = int(cfg["seed"])
    params, sample = build_dataset(seed)

    bias_true = params.accel.bias
    scale_true = params.accel.scale
    SM_true = params.accel.SM()
    misalign_true = SM_true - np.diag(np.diag(SM_true))

    print("\n-- Step 1: six-position closed form (eq:sixpos) --")
    bias0, scale0 = six_position_closed_form(sample)
    bias_err_ug = np.abs(units.ms2_to_ug(bias0 - bias_true))
    scale_err_pct = np.abs((scale0 - scale_true) * 100.0)
    for k in range(3):
        print(f"  axis{k}: bias inj={units.ms2_to_ug(bias_true[k]):8.2f} ug  rec={units.ms2_to_ug(bias0[k]):8.2f} ug  "
              f"| scale inj={scale_true[k]*100:6.3f}%  rec={scale0[k]*100:6.3f}%")
    s_bias = metrics.summarize(bias_err_ug)
    s_scale = metrics.summarize(scale_err_pct)
    print(f"  bias abs error (ug):   P50={s_bias.p50:.2f} P90={s_bias.p90:.2f} max={s_bias.max:.2f}")
    print(f"  scale abs error (pct): P50={s_scale.p50:.3f} P90={s_scale.p90:.3f} max={s_scale.max:.3f}")

    print("\n-- Step 2: full multi-position LM fit (eq:accel-cal-lsq, JAX-autodiff Jacobian) --")
    fit = full_lsq_fit(sample, bias0, scale0)
    print(f"  scipy least_squares: success={fit['sol'].success}, cost={fit['sol'].cost:.4e}, "
          f"nfev={fit['sol'].nfev}, residual RMS={fit['residual_rms_ug']:.3f} ug (should be near noise floor)")
    bias_err2_ug = np.abs(units.ms2_to_ug(fit["b_hat"] - bias_true))
    scale_err2_pct = np.abs((fit["scale_hat"] - scale_true) * 100.0)
    for k in range(3):
        print(f"  axis{k}: bias inj={units.ms2_to_ug(bias_true[k]):8.2f} ug  rec={units.ms2_to_ug(fit['b_hat'][k]):8.2f} ug  "
              f"| scale inj={scale_true[k]*100:6.3f}%  rec={fit['scale_hat'][k]*100:6.3f}%")
    s_bias2 = metrics.summarize(bias_err2_ug)
    s_scale2 = metrics.summarize(scale_err2_pct)
    print(f"  bias abs error (ug):   P50={s_bias2.p50:.2f} P90={s_bias2.p90:.2f} max={s_bias2.max:.2f}")
    print(f"  scale abs error (pct): P50={s_scale2.p50:.3f} P90={s_scale2.p90:.3f} max={s_scale2.max:.3f}")

    # misalignment: compare via the ROTATION-INVARIANT Gram matrix C^T C
    # (only this is identifiable from |f|=g alone -- see _residuals docstring),
    # not the raw entries, which carry an unidentifiable rotational gauge freedom.
    C_true = np.linalg.inv(SM_true)
    gram_true = C_true.T @ C_true
    gram_hat = fit["C_hat"].T @ fit["C_hat"]
    gram_err_pct = np.abs((gram_hat - gram_true) / (np.abs(gram_true) + 1e-9)) * 100.0
    print(f"\n  misalignment identifiability check: ||C^T C (recovered) - C^T C (true)|| relative, "
          f"P50={np.median(gram_err_pct):.2f}% max={gram_err_pct.max():.2f}% "
          f"(this Gram-matrix form is what |f|=g actually constrains; raw off-diagonal entries of a "
          f"free 3x3 misalignment are NOT individually identifiable from gravity magnitude alone -- "
          f"our fit uses a triangular 6-dof parameterization, which is)")

    print("\n-- Step 3 (optional): temperature shift --")
    shift = temperature_shift_demo(params, T_new_C=45.0)
    print(f"  at {shift['T_new_C']}C (ref {shift['T_ref_C']}C): "
          f"scale shift = {np.array2string(shift['scale_shift_pct'], precision=4)} %, "
          f"bias shift = {np.array2string(shift['bias_shift_ug'], precision=2)} ug")

    print("\n-- Step 4: real-data note --")
    real = real_data_note()
    if real is not None:
        print(f"  {real['note']}")
        print(f"  real single-pose gravity residual (TUM VI imu-static, ug): "
              f"{np.array2string(real['real_single_pose_gravity_residual_ug'], precision=1)}")
    else:
        print("  [skip] run 01_noise_budget.py first to populate the real-data cache it reuses")

    # emit CSV for fig:accel-sixpos + the chapter's discussion
    csv_path = FIGDATA / cache.csv_name("01_accel_calibration_table.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["axis", "bias_injected_ug", "bias_sixpos_ug", "bias_lsq_ug",
                    "scale_injected_pct", "scale_sixpos_pct", "scale_lsq_pct"])
        for k in range(3):
            w.writerow([k, units.ms2_to_ug(bias_true[k]), units.ms2_to_ug(bias0[k]), units.ms2_to_ug(fit["b_hat"][k]),
                        scale_true[k] * 100, scale0[k] * 100, fit["scale_hat"][k] * 100])
    print(f"\n  wrote {csv_path}")

    # cache the pose cloud (before/after correction) for fig:accel-sixpos
    corrected = (sample.accel - fit["b_hat"]) @ fit["C_hat"].T
    cache.cache("01_accel_sixpos_fit" + ("_fast" if FAST else ""), lambda: {
        # R4.18 span (Ivy, 2026-08-26). Derived from 01_accel_sixpos: the SAME pose
        # cloud, every sample of it, before and after the fitted correction.
        "span": (f"DERIVED from the 01_accel_sixpos"
                 f"{'_fast' if FAST else ''} record: the same "
                 f"{int(sample.pose_id.max()) + 1} static poses and all "
                 f"{len(sample.pose_id)} samples, carried through twice, once raw and "
                 f"once corrected by the multi-position fit (eq:accel-cal-lsq) solved "
                 f"on that whole record. No pose is held out of the fit and none is "
                 f"excluded from the cloud, so the corrected arm is an IN-SAMPLE fit "
                 f"and is read as a recovery check against injected truth rather than "
                 f"as a generalization result. "
                 + ("FAST SMOKE ARM (5 s dwell); not the published run."
                    if FAST else "FULL arm (20 s dwell); this is the published run.")),
        "pose_id": sample.pose_id, "accel_raw": sample.accel, "accel_corrected": corrected,
        "bias_hat": fit["b_hat"], "C_hat": fit["C_hat"], "g": units.G0,
        "bias_true": bias_true, "SM_true": SM_true,
    })
    print("Done.")


if __name__ == "__main__":
    main()
