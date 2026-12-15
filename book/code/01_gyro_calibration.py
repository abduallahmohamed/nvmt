#!/usr/bin/env python3
"""Ch1 sec:gyro-manual-cal -- rate-table scale/misalignment + closed-loop
360-degree check, AND accelerometer-aided self-calibration with no rate table
(eq:gyro-model, tumble_sequence exact kinematics).

See the CODE-REQUEST comment near \\label{code:gyro-cal} in
book/chapters/01-imu-eye-view.tex.

  1. Synthesize gyro data with KNOWN injected bias, scale, misalignment,
     g-sensitivity, ARW (sim/configs/gyro_calibration.yaml); static intervals
     + known single-axis rotations.
  2. Static-mean bias estimate.
  3. Rate-table path: scale + misalignment from three known-rate segments
     (one spin per axis) + the equipment-free 360-degree closed-loop check.
  4. Self-cal path: accelerometer-aided nonlinear least squares (JAX autodiff),
     recovering gyro scale/misalignment/bias from static-pose gravity
     consistency across a random tumble sequence, NO rate table -- reusing
     the (assumed already-calibrated) accelerometer as the attitude
     reference, exactly as the CODE-REQUEST specifies.
  5. Report recovered-vs-injected error (P50/P90 across axes/transitions).

Run:
    python3 book/code/01_gyro_calibration.py
    NVMT_FAST=1 python3 book/code/01_gyro_calibration.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import units, config, cache, scenarios, metrics  # noqa: E402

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
# 3. rate-table path: per-axis scale + misalignment from 3 known-rate spins
# --------------------------------------------------------------------------
def rate_table_calibration(params, fs_hz, seed):
    """Command a known rate about x, then y, then z in turn (3 separate
    known_rate_rotation scenarios -- a real rate table does exactly this,
    one axis at a time). Scale = measured/commanded on the driven axis;
    the leakage onto the OTHER two axes is the misalignment (sec:gyro-errors
    / eq:gyro-model): w_meas = S(1+s) M w_true, and for a spin purely about
    axis j, w_meas_i (i!=j) ~= M_ij * omega_j to first order (M has unit
    diagonal by this book's convention -- eq:gyro-model).

    IMPORTANT: the turn-on bias must be removed BEFORE this ratio is formed --
    at a typical commanded rate (tens of deg/s) a several-hundred-deg/h bias is
    a few 1e-3 FRACTION of the rate, the same order of magnitude as the
    misalignment terms themselves, so skipping the bias step contaminates
    scale/misalignment by an amount comparable to what we're trying to
    recover. Each rate-table run re-estimates its own bias from the static
    dwell that brackets its spin (exactly Step 1's static-mean recipe, applied
    locally) rather than reusing a bias estimated on a different log."""
    n_turns = 1.0 if FAST else 2.0
    rate_dps = 60.0
    # (axis_index, unit_vector) -- one commanded spin per axis, as on a real rate table
    axes = [(0, (1.0, 0.0, 0.0)), (1, (0.0, 1.0, 0.0)), (2, (0.0, 0.0, 1.0))]

    scale = np.zeros(3)
    M_hat = np.eye(3)
    closure_scale_pct = np.zeros(3)
    samples = {}
    for j, axis in axes:
        s = scenarios.known_rate_rotation(params, fs_hz=fs_hz, seed=seed + 10 + j,
                                           axis=axis, rate_dps=rate_dps, n_turns=n_turns)
        samples[j] = s
        i0, i1 = s.truth["spin_slice"]
        b_hat_local = s.gyro[:i0].mean(axis=0)  # static-before dwell, this run only
        w_meas = s.gyro[i0:i1].mean(axis=0) - b_hat_local
        omega_cmd = s.truth["rate_rad_s"]
        scale[j] = w_meas[j] / omega_cmd - 1.0
        for i in range(3):
            if i != j:
                M_hat[i, j] = w_meas[i] / (omega_cmd * (1.0 + scale[i]))
        # equipment-free 360-degree closure check (no rate table needed):
        dt = 1.0 / s.fs_hz
        integrated_angle = np.sum(s.gyro[i0:i1, j] - b_hat_local[j]) * dt
        true_angle = s.truth["total_angle_rad"]
        closure_scale_pct[j] = (integrated_angle / true_angle - 1.0) * 100.0

    return {"scale_hat": scale, "M_hat": M_hat, "closure_scale_pct": closure_scale_pct,
            # exported so the R4.18 span in main() states the arm that actually ran
            # rather than a second copy of these constants that could drift from it
            "rate_dps": rate_dps, "n_turns": n_turns, "samples": samples}


# --------------------------------------------------------------------------
# 4. accel-aided self-calibration (no rate table)
# --------------------------------------------------------------------------
def _rotvec_to_matrix(r):
    """Rodrigues' rotation formula, JAX-differentiable, safe at r ~ 0."""
    theta = jnp.linalg.norm(r) + 1e-12
    k = r / theta
    K = jnp.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return jnp.eye(3) + jnp.sin(theta) * K + (1.0 - jnp.cos(theta)) * (K @ K)


def _segments(pose_id):
    """Contiguous (label, start, end) runs of a pose_id array (label==-1
    during transitions, >=0 during a static dwell), in time order."""
    out = []
    start = 0
    for i in range(1, len(pose_id) + 1):
        if i == len(pose_id) or pose_id[i] != pose_id[start]:
            out.append((int(pose_id[start]), start, i))
            start = i
    return out


def build_self_cal_problem(params, fs_hz, seed, n_poses, rate_dps, dwell_s):
    """Ground truth for the self-cal comes ONLY from the accelerometer (the
    'already calibrated' sensor) + the raw gyro samples during transitions --
    NOT from the scenario's injected omega_body truth, which a real self-cal
    procedure would not have access to. We use the TRUE accel calibration
    here as a stand-in for "already calibrated by 01_accel_calibration",
    per the CODE-REQUEST ("reuse the accel-cal output as the attitude
    reference"), isolating the gyro self-cal problem."""
    sample = scenarios.tumble_sequence(params, fs_hz=fs_hz, seed=seed, n_poses=n_poses,
                                        rate_dps=rate_dps, dwell_s=dwell_s)
    segs = _segments(sample.pose_id)

    SM_a_true = params.accel.SM()
    bias_a_true = params.accel.bias

    def accel_to_gravity_dir(i0, i1):
        f_meas_mean = sample.accel[i0:i1].mean(axis=0)
        return np.linalg.inv(SM_a_true) @ (f_meas_mean - bias_a_true)

    pose_gravity = {}
    for label, i0, i1 in segs:
        if label >= 0:
            pose_gravity[label] = accel_to_gravity_dir(i0, i1)

    # transitions are the -1-labeled segments, in the same order as
    # sample.truth["transitions"] (built in the same sequential order)
    transitions = []
    dt = 1.0 / fs_hz
    minus1_segs = [(i0, i1) for (label, i0, i1) in segs if label == -1]
    assert len(minus1_segs) == len(sample.truth["transitions"])
    for (i0, i1), tr in zip(minus1_segs, sample.truth["transitions"]):
        transitions.append({
            "from_pose": tr["from_pose"], "to_pose": tr["to_pose"],
            "gyro_meas": sample.gyro[i0:i1], "dt": dt,
            "true_omega_body": tr["omega_body"], "true_duration_s": tr["duration_s"],
        })
    return sample, pose_gravity, transitions


def _residuals(x, transitions_meas, transitions_dt, transitions_g0, transitions_g1):
    """x = [Cg (9), bg (3)] = 12 params. Cg approximates (S_g M_g)^-1 fully
    (NOT triangular -- see docstring below: matching VECTOR rotation, not
    just a magnitude, breaks the rotational gauge freedom that forced the
    accelerometer fit into a triangular form)."""
    Cg = x[:9].reshape(3, 3)
    bg = x[9:12]
    resids = []
    for meas, dt, g0, g1 in zip(transitions_meas, transitions_dt, transitions_g0, transitions_g1):
        corrected = (meas - bg) @ Cg.T
        rotvec = jnp.sum(corrected, axis=0) * dt
        R = _rotvec_to_matrix(rotvec)
        g1_pred = R.T @ g0
        resids.append(g1_pred - g1)
    return jnp.concatenate(resids)


def run_self_cal(pose_gravity, transitions):
    meas = [jnp.asarray(t["gyro_meas"]) for t in transitions]
    dts = [t["dt"] for t in transitions]
    g0 = [jnp.asarray(pose_gravity[t["from_pose"]]) for t in transitions]
    g1 = [jnp.asarray(pose_gravity[t["to_pose"]]) for t in transitions]

    def residuals_np(x):
        return np.asarray(_residuals(jnp.asarray(x), meas, dts, g0, g1))

    jac_fn = jax.jit(jax.jacfwd(lambda x: _residuals(x, meas, dts, g0, g1)))

    def jac_np(x):
        return np.asarray(jac_fn(jnp.asarray(x)))

    x0 = np.concatenate([np.eye(3).ravel(), np.zeros(3)])
    sol = least_squares(residuals_np, x0, jac=jac_np, method="lm", xtol=1e-14, ftol=1e-14, max_nfev=2000)
    Cg_hat = sol.x[:9].reshape(3, 3)
    bg_hat = sol.x[9:12]
    SM_g_hat = np.linalg.inv(Cg_hat)
    scale_hat = np.diag(SM_g_hat) - 1.0
    misalign_hat = SM_g_hat - np.diag(np.diag(SM_g_hat))
    return {"sol": sol, "Cg_hat": Cg_hat, "bg_hat": bg_hat, "SM_g_hat": SM_g_hat,
            "scale_hat": scale_hat, "misalign_hat": misalign_hat}


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def _git():
    """House form (matches 03_practical.py:226): the commit the artifact was built at."""
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def main():
    print(f"=== 01_gyro_calibration (FAST={FAST}) ===")
    cfg = config.load_yaml("gyro_calibration.yaml")
    seed = int(cfg["seed"])
    params = config.imu_params_from_yaml("gyro_calibration.yaml")
    fs_hz = 200.0

    bias_true = params.gyro.bias
    scale_true = params.gyro.scale
    SM_true = params.gyro.SM()
    misalign_true = SM_true - np.diag(np.diag(SM_true))

    print("\n-- Step 1: static-mean bias estimate --")
    static_sample = scenarios.static_log(params, duration_s=(20.0 if FAST else 60.0), fs_hz=fs_hz, seed=seed)
    bias_hat = static_sample.gyro.mean(axis=0)
    bias_err_dph = np.abs(units.radps_to_dph(bias_hat - bias_true))
    print(f"  bias inj (deg/h) = {np.array2string(units.radps_to_dph(bias_true), precision=1)}")
    print(f"  bias rec (deg/h) = {np.array2string(units.radps_to_dph(bias_hat), precision=1)}")
    s = metrics.summarize(bias_err_dph)
    print(f"  abs error (deg/h): P50={s.p50:.2f} P90={s.p90:.2f} max={s.max:.2f}")
    print("  (residual is mostly g-sensitivity: a LEVEL static test cannot separate a constant "
          "Gamma_g @ [0,0,g] coupling from true turn-on bias -- sec:gyro-errors g-sensitivity "
          "paragraph -- only varying the orientation, as the rate-table/self-cal steps below do, "
          "resolves this)")

    print("\n-- Step 2: rate-table scale + misalignment + 360-deg closure --")
    rt = rate_table_calibration(params, fs_hz, seed)
    scale_err_pct = np.abs((rt["scale_hat"] - scale_true) * 100.0)
    for k in range(3):
        print(f"  axis{k}: scale inj={scale_true[k]*100:6.3f}%  rec={rt['scale_hat'][k]*100:6.3f}%  "
              f"| 360-deg closure implied scale={rt['closure_scale_pct'][k]:6.3f}%")
    off_diag_mask = ~np.eye(3, dtype=bool)
    misalign_err_mrad = np.abs(rt["M_hat"] - misalign_true - np.eye(3))[off_diag_mask] * 1e3
    true_misalign_mrad = np.abs(misalign_true[off_diag_mask]) * 1e3
    rel_misalign_err_pct = misalign_err_mrad / np.maximum(true_misalign_mrad, 1e-6) * 100.0
    s_scale = metrics.summarize(scale_err_pct)
    s_mis = metrics.summarize(rel_misalign_err_pct)
    print(f"  scale abs error (pct):        P50={s_scale.p50:.3f} P90={s_scale.p90:.3f} max={s_scale.max:.3f}")
    print(f"  misalignment rel error (pct): P50={s_mis.p50:.2f} P90={s_mis.p90:.2f} max={s_mis.max:.2f}")

    print("\n-- Step 3: accelerometer-aided self-calibration (no rate table) --")
    # NOTE on sample size: with ~10 random poses (9 transitions x 3 residual
    # components = 27 equations for 12 unknowns) the problem is well-POSED but
    # poorly CONDITIONED -- random rotation axes only sparsely cover the space
    # needed to separate all 12 terms, so the LM fit converges to a valid but
    # noticeably-off local solution. Errors shrink monotonically with more
    # poses (empirically: ~10 poses -> tens of deg/h bias error; ~40 poses ->
    # a few deg/h) -- exactly the "more tumbling = better self-cal" intuition
    # a real equipment-free procedure trades off against user patience.
    n_poses = 15 if FAST else 40
    dwell_s = 2.0 if FAST else 4.0
    rate_dps = 45.0

    def do_self_cal(p, label):
        sample_sc, pose_gravity, transitions = build_self_cal_problem(
            p, fs_hz, seed=seed + 500, n_poses=n_poses, rate_dps=rate_dps, dwell_s=dwell_s)
        fit = run_self_cal(pose_gravity, transitions)
        print(f"  [{label}] tumble: {n_poses} poses, {len(transitions)} transitions, "
              f"least_squares success={fit['sol'].success}, cost={fit['sol'].cost:.4e}, nfev={fit['sol'].nfev}")
        bias_err_dph_ = np.abs(units.radps_to_dph(fit["bg_hat"] - bias_true))
        scale_err_pct_ = np.abs((fit["scale_hat"] - scale_true) * 100.0)
        misalign_err_mrad_ = np.abs((fit["misalign_hat"] - misalign_true))[off_diag_mask] * 1e3
        rel_pct_ = misalign_err_mrad_ / np.maximum(true_misalign_mrad, 1e-6) * 100.0
        sb, ss, sm = metrics.summarize(bias_err_dph_), metrics.summarize(scale_err_pct_), metrics.summarize(rel_pct_)
        print(f"  [{label}] bias abs err (deg/h): P50={sb.p50:.2f} P90={sb.p90:.2f} max={sb.max:.2f}  |  "
              f"scale abs err (pct): P50={ss.p50:.3f} max={ss.max:.3f}  |  "
              f"misalign rel err (pct): P50={sm.p50:.2f} max={sm.max:.2f}")
        return fit

    import dataclasses
    params_clean = dataclasses.replace(params, g_sensitivity=np.zeros((3, 3)))
    print("  (a) g-sensitivity ZEROED -- isolates/validates the self-cal MATH itself:")
    fit_clean = do_self_cal(params_clean, "clean")
    print("  (b) g-sensitivity AS CONFIGURED -- the real confound: during a dynamic tumble, "
          "specific force is time-varying, and any un-modeled g-sensitivity term (Gamma_g @ f(t), "
          "sec:gyro-errors) leaks into the gyro reading the self-cal fit attributes to scale/"
          "misalignment/bias instead, since it, too, only sees gyro + accel:")
    fit = do_self_cal(params, "as-configured")

    # cache data for fig:gyro-ratecal
    cache.cache("01_gyro_ratecal" + ("_fast" if FAST else ""), lambda: {
        # R4.18 span (Ivy, 2026-08-26). Two DIFFERENT populations live in one cache
        # (rate-table spins and a tumble), and the self-cal arm published here is the
        # AS-CONFIGURED one, which carries the g-sensitivity confound. The clean arm
        # is run for validation and is deliberately not the number that ships.
        "span": (f"SYNTHETIC, TWO separate populations in one cache, not one record. "
                 f"(1) RATE-TABLE arm: THREE independent commanded spins, one per body "
                 f"axis (seeds {seed + 10}, {seed + 11}, {seed + 12}), each "
                 f"{rt['rate_dps']:.0f} deg/s for {rt['n_turns']:.0f} full turn(s) at "
                 f"{fs_hz:.0f} Hz with a static dwell before and after. Scale and "
                 f"leakage are read ONLY over each run's spin slice, and each run "
                 f"re-estimates its own turn-on bias from its OWN static-before dwell "
                 f"rather than sharing one, because at tens of deg/s a few hundred "
                 f"deg/h of bias is the same order as the misalignment being "
                 f"recovered. The closure check integrates the spin slice only. "
                 f"(2) SELF-CAL arm: ONE accelerometer-aided tumble, seed "
                 f"{seed + 500}, {n_poses} static poses joined by "
                 f"{rate_dps:.0f} deg/s transitions, {dwell_s:.0f} s dwell each, at "
                 f"{fs_hz:.0f} Hz. **The published self-cal numbers are the "
                 f"AS-CONFIGURED run, g-sensitivity ON**: the g-sensitivity-zeroed "
                 f"run is computed alongside it to validate the fit's math and is NOT "
                 f"what this cache stores, so the self-cal error here includes the "
                 f"confound a real equipment-free procedure suffers. Both arms are "
                 f"in-sample fits against injected truth from the same config. "
                 + ("FAST SMOKE ARM: 1 turn, 15 poses, 2 s dwell; NOT the published "
                    "run." if FAST else
                    "FULL arm: 2 turns, 40 poses, 4 s dwell; this is the published "
                    "run.")),
        "scale_injected": scale_true, "scale_rate_table": rt["scale_hat"],
        "scale_self_cal": fit["scale_hat"], "closure_scale_pct": rt["closure_scale_pct"],
        "misalign_injected": misalign_true, "misalign_rate_table": rt["M_hat"] - np.eye(3),
        "misalign_self_cal": fit["misalign_hat"],
    })

    # PROVENANCE SIDECAR (Cody, 2026-08-26, at Ivy's request and Maestro's ruling).
    # `closure_scale_pct` and the misalignment off-diagonals are npz-only, and the
    # caption of fig:gyro-ratecal is their ONLY reader-facing surface: the figure
    # script copies them through without plotting them. So NO GATE COULD READ THEM,
    # and that is precisely why this pair sat stale long enough to ship a caption
    # (mean 4.9 / max 8.6 mrad) that no code in the repo could produce. Published as
    # JSON so a reviewer -- or a gate -- can check the caption without loading numpy.
    #
    # The mean/max here are the RATE-TABLE arm, which is what the caption describes.
    # The self-cal arm's off-diagonals sit a few TENTHS away (3.69 / 5.22 mrad), close
    # enough that quoting the wrong arm would read as plausible forever, so both are
    # published side by side and named.
    if not FAST:
        M_rt = rt["M_hat"] - np.eye(3)
        M_sc = fit["misalign_hat"]
        off = lambda M: np.abs(np.asarray(M, float)[~np.eye(3, dtype=bool)])
        prov = {
            "figure": ["fig:gyro-ratecal"],
            "script": "book/code/01_gyro_calibration.py",
            "cached_arrays": "book/figures/data/01_gyro_ratecal.npz",
            "data_source": {"kind": "synthetic",
                            "config": "gyro_calibration.yaml",
                            "note": "in-sample fits against injected truth"},
            "seed": int(seed),
            "params": {
                "arm_published": "rate-table (three commanded spins); the self-cal arm "
                                 "published in the npz is the AS-CONFIGURED run",
                "closure_scale_pct": [float(v) for v in np.asarray(rt["closure_scale_pct"], float).ravel()],
                "closure_scale_pct_absmax": float(np.abs(np.asarray(rt["closure_scale_pct"], float)).max()),
                "misalign_rate_table_offdiag_mrad": [float(v) for v in off(M_rt) * 1e3],
                "misalign_rate_table_offdiag_mean_mrad": float(off(M_rt).mean() * 1e3),
                "misalign_rate_table_offdiag_max_mrad": float(off(M_rt).max() * 1e3),
                "misalign_self_cal_offdiag_mean_mrad": float(off(M_sc).mean() * 1e3),
                "misalign_self_cal_offdiag_max_mrad": float(off(M_sc).max() * 1e3),
            },
            "git_commit": _git(),
        }
        (FIGDATA / "01_gyro_ratecal.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote provenance {FIGDATA / '01_gyro_ratecal.prov.json'}")

    print("\nDone.")


if __name__ == "__main__":
    main()
