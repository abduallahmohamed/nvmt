#!/usr/bin/env python3
"""Ch1 sec:mag-manual-cal -- magnetometer hard/soft-iron ellipsoid-fit
calibration (eq:mag-model, eq:mag-cal) + World Magnetic Model cross-check.

See the CODE-REQUEST comment near sec:mag-manual-cal in
book/chapters/01-imu-eye-view.tex.

  1. Synthesize rotated magnetometer data with KNOWN injected hard-iron
     offset and soft-iron matrix (sim/configs/mag_calibration.yaml). F (the
     true local field magnitude) is NEVER hardcoded -- it is read from
     sim.wmm.seattle_field() at run time, per the CODE-REQUEST.
  2. Ellipsoid fit: nonlinear least squares (JAX-autodiff Jacobian) directly
     on the physical constraint ||A_soft^-1 (m_tilde - b_hard)|| = F, which
     recovers the center (hard iron) and shape (soft iron) -- the "quadric
     fit" in ellipsoid-parameter form rather than the classical algebraic
     SVD form, more numerically direct and consistent with how
     01_accel_calibration.py solves the analogous |f|=g problem.
  3. Report recovered-vs-injected error (P50/P90).
  4. WMM cross-check at the Seattle worked location (book/chapters
     "roughly 53 uT" example): compare the calibrated norm to the model.
  5. REAL DATA: run the SAME blind (no injected truth) ellipsoid fit on the
     real ULISS raw magnetometer log and compare its norm-consistency
     improvement to the factory Ainv/Bias correction -- honoring the
     documented caveat that ULISS mag units are NOT verified to be physical
     uT (no absolute WMM claim is made on the real data, only relative
     norm-consistency, exactly per simulation-expert's flag).

Run:
    python3 book/code/01_mag_calibration.py
    NVMT_FAST=1 python3 book/code/01_mag_calibration.py
"""
import csv
import datetime
import os
import sys
from pathlib import Path

import numpy as np
import jax
import jax.numpy as jnp
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import config, cache, wmm, metrics  # noqa: E402
from sim.mag_model import MagErrorParams, magnetometer_rotation, correct_mag  # noqa: E402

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
# ellipsoid fit via direct nonlinear least squares (eq:mag-cal constraint)
# --------------------------------------------------------------------------
def _params_to_C_b(x):
    c11, c12, c13, c22, c23, c33, bx, by, bz = x
    # symmetric correction matrix: for a magnitude-only constraint, only the
    # SYMMETRIC part of a general correction is identifiable (same rotational
    # gauge-freedom argument as 01_accel_calibration._residuals), so we fit
    # a symmetric 3x3 (6 dof) directly rather than a free 9-dof matrix.
    C = jnp.array([[c11, c12, c13],
                   [c12, c22, c23],
                   [c13, c23, c33]])
    b = jnp.array([bx, by, bz])
    return C, b


def _residuals(x, m_tilde, F):
    C, b = _params_to_C_b(x)
    corrected = (m_tilde - b) @ C.T
    return jnp.linalg.norm(corrected, axis=1) - F


_residuals_jit = jax.jit(_residuals)
_jac_jit = jax.jit(jax.jacfwd(_residuals, argnums=0))


def _residuals_np(x, m_tilde, F):
    return np.asarray(_residuals_jit(jnp.asarray(x), m_tilde, F))


def _jac_np(x, m_tilde, F):
    return np.asarray(_jac_jit(jnp.asarray(x), m_tilde, F))


def ellipsoid_fit(m_tilde: np.ndarray, F: float):
    """Recover (C, b_hard) with corrected = C @ (m_tilde - b_hard), ||corrected|| ~= F.
    Warm start: b0 = sample-cloud centroid (a reasonable hard-iron guess),
    C0 = I / mean-radius (a reasonable soft-iron guess)."""
    b0 = m_tilde.mean(axis=0)
    r0 = np.linalg.norm(m_tilde - b0, axis=1).mean()
    c0 = F / max(r0, 1e-6)
    x0 = np.array([c0, 0.0, 0.0, c0, 0.0, c0, *b0])

    sol = least_squares(_residuals_np, x0, jac=_jac_np, method="lm",
                         args=(m_tilde, F), xtol=1e-14, ftol=1e-14, max_nfev=2000)
    C_hat, b_hat = _params_to_C_b(sol.x)
    C_hat, b_hat = np.asarray(C_hat), np.asarray(b_hat)
    A_soft_hat = np.linalg.inv(C_hat)  # estimate of A_soft (eq:mag-model)
    return {"sol": sol, "C_hat": C_hat, "b_hat": b_hat, "A_soft_hat": A_soft_hat}


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    print(f"=== 01_mag_calibration (FAST={FAST}) ===")

    # Ruling CH13-R5 (WMM epoch rule): emitters must pin the WMM evaluation
    # date. wmm.decimal_year(None) -> date.today(), so an unpinned call emits
    # a different F every day and silently rewrites the committed
    # 01_mag_calibration_table.csv (it drifted twice, 2026-08). The date below
    # was recovered by inversion against the committed CSV value
    # F = 52.61220381403411 uT (git 09be6c5) -- exact match to full precision.
    WMM_EPOCH = datetime.date(2026, 8, 22)
    seattle = wmm.seattle_field(date=WMM_EPOCH)  # NEVER hardcode F -- read it from the model at a PINNED date
    print(f"\n-- WMM Seattle ({seattle['lat_deg']}N, {seattle['lon_deg']}E, "
          f"{seattle['decimal_year']:.2f}) --")
    print(f"  F = {seattle['F_uT']:.3f} uT, declination = {seattle['declination_deg']:.2f} deg, "
          f"inclination = {seattle['inclination_deg']:.2f} deg  ({seattle['source']})")

    cfg = config.load_yaml("mag_calibration.yaml")
    seed = int(cfg["seed"])
    mag_cfg = cfg["mag"]
    params = MagErrorParams(
        hard_iron=np.asarray(mag_cfg["hard_iron_uT"], dtype=float),
        soft_iron=np.asarray(mag_cfg["soft_iron"], dtype=float),
        noise_std_uT=np.asarray(mag_cfg["noise_std_uT"], dtype=float),
        F_uT=seattle["F_uT"],  # OVERRIDE the yaml placeholder with the live WMM value
    )

    print("\n-- Step 1: synthesize rotated magnetometer data (injected hard/soft-iron) --")
    n_samples = 400 if FAST else 3000
    sample = magnetometer_rotation(params, n_samples=n_samples, seed=seed, fs_hz=50.0)
    print(f"  {n_samples} samples, injected hard-iron (uT) = {params.hard_iron}, "
          f"F = {params.F_uT:.3f} uT")

    print("\n-- Step 2: ellipsoid fit (nonlinear LS, JAX-autodiff Jacobian) --")
    fit = ellipsoid_fit(sample.mag, params.F_uT)
    print(f"  scipy least_squares: success={fit['sol'].success}, cost={fit['sol'].cost:.4e}, nfev={fit['sol'].nfev}")

    hard_iron_err_uT = np.abs(fit["b_hat"] - params.hard_iron)
    s_hard = metrics.summarize(hard_iron_err_uT)
    print(f"  hard-iron inj (uT) = {params.hard_iron}")
    print(f"  hard-iron rec (uT) = {np.array2string(fit['b_hat'], precision=3)}")
    print(f"  hard-iron abs error (uT): P50={s_hard.p50:.4f} P90={s_hard.p90:.4f} max={s_hard.max:.4f}")

    # soft-iron: same rotational-gauge-freedom caveat as the accelerometer --
    # only the GRAM matrix (C^T C) is identifiable from magnitude-only data,
    # since we fit a symmetric C directly we compare it to the symmetrized truth.
    A_true = params.soft_iron
    C_true = np.linalg.inv(A_true)
    gram_true = C_true.T @ C_true
    gram_hat = fit["C_hat"].T @ fit["C_hat"]
    gram_err_pct = np.abs((gram_hat - gram_true) / (np.abs(gram_true) + 1e-9)) * 100.0
    print(f"  soft-iron identifiability check (Gram matrix C^T C, relative): "
          f"P50={np.median(gram_err_pct):.2f}% max={gram_err_pct.max():.2f}%")

    print("\n-- Step 3: correct + check the sphere radius (eq:mag-cal) --")
    m_corrected = correct_mag(sample.mag, fit["b_hat"], fit["A_soft_hat"])
    norm_corrected = np.linalg.norm(m_corrected, axis=1)
    print(f"  corrected norm: mean={norm_corrected.mean():.3f} uT, std={norm_corrected.std():.4f} uT "
          f"(target F={params.F_uT:.3f} uT, WMM-predicted)")
    wmm_mismatch_pct = abs(norm_corrected.mean() - seattle["F_uT"]) / seattle["F_uT"] * 100.0
    print(f"  WMM cross-check mismatch: {wmm_mismatch_pct:.3f}% (should be small -- injected F WAS the WMM value)")

    # emit CSV + cached before/after cloud for fig:mag-ellipsoid
    csv_path = FIGDATA / cache.csv_name("01_mag_calibration_table.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["axis", "hard_iron_injected_uT", "hard_iron_recovered_uT"])
        for k in range(3):
            w.writerow([k, params.hard_iron[k], fit["b_hat"][k]])
        w.writerow(["F_WMM_uT", seattle["F_uT"], norm_corrected.mean()])
        # THE ARM AND THE EPOCH TRAVEL WITH THE TABLE (CH13-R5a). The committed
        # version of this file was a pytest FAST-run artifact for weeks and nothing
        # in it said so; two rows make that unmistakable next time.
        w.writerow(["wmm_epoch", WMM_EPOCH.isoformat(), ""])
        w.writerow(["arm", "FAST/smoke" if FAST else "FULL", f"n_samples={n_samples}"])
    print(f"\n  wrote {csv_path}")

    # R4.18 SPAN + SELF-DESCRIBING PROVENANCE (MAESTRO RULING CH13-R5a, 2026-08-25).
    # This cache had never been RECOMPUTED since the span rule existed, so it had
    # never actually passed the gate -- the refresh refused on the first attempt.
    #
    # `fast_arm` and `n_samples` are here because of what went wrong: the committed
    # CSV beside this cache turned out to be a pytest FAST-run artifact, and nothing
    # in either file said so. A cache that records which arm produced it cannot be
    # mistaken for the full run, and R4.18's checklist now asks the question
    # directly. `wmm_epoch` is recorded for the same reason one level down: the
    # field magnitude is read from a model that MOVES WITH THE DATE, so an artifact
    # that does not carry its epoch is not reproducible even when the code is.
    cache.cache("01_mag_ellipsoid" + ("_fast" if FAST else ""), lambda: {
        "mag_raw": sample.mag, "mag_corrected": m_corrected,
        "hard_iron_true": params.hard_iron, "hard_iron_hat": fit["b_hat"],
        "F_uT": params.F_uT, "wmm_source": seattle["source"],
        "seattle_lat": seattle["lat_deg"], "seattle_lon": seattle["lon_deg"],
        "span": (f"{n_samples} synthetic magnetometer samples from one rotation "
                 f"sequence at 50 Hz, seed {seed}, "
                 f"{'FAST/smoke' if FAST else 'FULL'} arm; hard and soft iron "
                 f"injected per book/code/sim/configs/mag_calibration.yaml. Field "
                 f"magnitude F read from the WMM at the PINNED epoch "
                 f"{WMM_EPOCH.isoformat()} for Seattle "
                 f"({seattle['lat_deg']}N, {seattle['lon_deg']}E), decimal year "
                 f"{seattle['decimal_year']:.4f}."),
        "wmm_epoch": WMM_EPOCH.isoformat(),
        "wmm_decimal_year": seattle["decimal_year"],
        "n_samples": n_samples,
        "seed": seed,
        "fast_arm": bool(FAST),
    })

    # --------------------------------------------------------------------
    # Step 4: REAL DATA -- blind ellipsoid fit on the real ULISS mag log
    # --------------------------------------------------------------------
    print("\n-- Step 4: real ULISS magnetometer -- blind ellipsoid fit vs. factory calibration --")
    real_path = FIGDATA / "01_mag_calibration_uliss_S1_TEST_02_real.npz"
    if not real_path.exists():
        print("  [skip] book/figures/data/01_mag_calibration_uliss_S1_TEST_02_real.npz not found "
              "(produced by sim.real_data_prep.prepare_uliss_mag_check; see sim/loaders/uliss.py "
              "for fetch instructions)")
    else:
        # LOAD, never cache(): the `cache.cache(name, lambda: None)` load-only idiom
        # dies under BOOK_REFRESH_DATA=1 (the lambda returns None, require_span
        # iterates it, TypeError), which would crash the R4.18 regen check itself.
        # This cache is PRODUCED by sim.real_data_prep.prepare_uliss_mag_check, which
        # is where its span lives; here it is only read, and the read is already
        # guarded by real_path.exists() above. (Ivy, 2026-08-26, span wave.)
        real = dict(np.load(real_path, allow_pickle=True))
        mag_raw_real = real["mag_raw"]
        print(f"  {real['source']}")
        print(f"  units caveat: {real['units_caveat']}")
        print(f"  factory calibration: raw norm std/mean = {real['norm_raw_std']/real['norm_raw_mean']*100:.2f}%, "
              f"corrected (factory Ainv/Bias) norm std/mean = "
              f"{real['norm_corrected_std']/real['norm_corrected_mean']*100:.3f}%")

        # our OWN blind fit: no ground truth available, so we just target
        # UNIT norm (F=1, arbitrary in these native units) -- only the
        # RELATIVE consistency (std/mean) is a meaningful claim here, per the
        # documented units caveat; we do NOT claim this "1.0" is physical uT.
        our_fit = ellipsoid_fit(mag_raw_real, F=1.0)
        m_corr_ours = correct_mag(mag_raw_real, our_fit["b_hat"], our_fit["A_soft_hat"])
        norm_ours = np.linalg.norm(m_corr_ours, axis=1)
        print(f"  our blind ellipsoid fit: corrected norm std/mean = "
              f"{norm_ours.std()/norm_ours.mean()*100:.3f}% "
              f"(vs. raw {real['norm_raw_std']/real['norm_raw_mean']*100:.2f}%, "
              f"factory {real['norm_corrected_std']/real['norm_corrected_mean']*100:.3f}%)")
        print("  NOTE: no absolute WMM match is claimed on ULISS -- native units unverified as uT "
              "(see sim/real_data_prep.py prepare_uliss_mag_check docstring).")

        # NOT gated on FAST -- this is real data, unaffected by the synthetic
        # sample-count knob, so there is no need for a separate fast-mode cache.
        # Decimated to ~5000 points for caching (STYLEGUIDE: cache derived data
        # for the figure, not a full re-hosting of the resampled real log).
        step = max(len(mag_raw_real) // 5000, 1)
        cache.cache("01_mag_ellipsoid_uliss_real", lambda: {
            # R4.18 span (Ivy, 2026-08-26). The DECIMATION is the load-bearing fact:
            # the drawn clouds are 1-in-`step` samples, but every published std/mean
            # is computed on the FULL record before decimation. A reader recomputing
            # the ratios from the stored arrays would get a slightly different number
            # and think a value had drifted.
            "span": (f"REAL, ONE ULISS track (S1/TEST_02, Fu 2023, Etalab Open "
                     f"License 2.0), the whole magnetometer record with nothing "
                     f"gated out. THREE clouds over the SAME samples: raw, corrected "
                     f"by the dataset's factory Mag_Calib, and corrected by our own "
                     f"blind ellipsoid fit. **The stored point clouds are DECIMATED "
                     f"1-in-{step} to about 5000 points for drawing, while every "
                     f"published std/mean ratio in this cache is computed on the FULL "
                     f"undecimated record**, so recomputing a ratio from the stored "
                     f"arrays will not reproduce it exactly and that is not drift. "
                     f"The blind fit targets UNIT norm (F = 1) because the native "
                     f"units are not verified as uT, so only the RELATIVE consistency "
                     f"is claimed and the 1.0 is a gauge, not a physical field "
                     f"strength. No WMM epoch applies: no absolute field claim is "
                     f"made on this data. In-sample fit, no held-out portion. Not "
                     f"affected by NVMT_FAST, deliberately: real data, one arm."),
            "mag_raw": mag_raw_real[::step], "mag_corrected_factory": real["mag_corrected"][::step],
            "mag_corrected_ours": m_corr_ours[::step],
            "norm_raw_std_over_mean_pct": real["norm_raw_std"] / real["norm_raw_mean"] * 100.0,
            "norm_factory_std_over_mean_pct": real["norm_corrected_std"] / real["norm_corrected_mean"] * 100.0,
            "norm_ours_std_over_mean_pct": float(norm_ours.std() / norm_ours.mean() * 100.0),
        })

    print("\nDone.")


if __name__ == "__main__":
    main()
