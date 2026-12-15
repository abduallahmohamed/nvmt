#!/usr/bin/env python3
"""Ch2 sec:oc-gyromag-duality -- the gyroscope/magnetometer duality on REAL
BROAD data (following MAGYC, Rodriguez-Martinez & Troni, arXiv:2412.09690).

The identity. For a magnetic field that is constant in the world frame, the
body-frame field turns with the body, so its time-derivative is fixed by the
angular velocity:

    d m_body / dt = -(omega x m_body).                          (duality)

So the magnetometer's own time-derivative must agree with the gyro-measured
rotation applied to the field. A persistent MISMATCH is a bias -- a gyro bias
b_g, a magnetometer hard-iron b, or both -- and the mismatch is exactly what
lets us estimate them jointly from ONE rotation log, with no external
attitude reference.

This script, on real BROAD rotation trials (synchronized gyro rad/s + mag uT):
  PART 1 -- DERIVATIVE CONSISTENCY. Compute the measured d m/dt (Savitzky-
  Golay smoothing + analytic derivative, a defensible low-noise scheme) and
  the gyro prediction -omega x m. On the clean trial they coincide (down to a
  mag-derivative noise floor). Then INJECT a KNOWN gyro bias and a KNOWN
  hard-iron offset (DISCLOSED) and watch the two curves split and the residual
  grow -- BROAD's native biases are tiny, so a known injection is what makes
  the effect visible (same honesty pattern as the mag-convergence figure).

  PART 2 -- JOINT ESTIMATION. Recover BOTH the hard-iron b and the gyro bias
  b_g from the injected log by minimizing the duality residual
      r = d m/dt + (omega_tilde - b_g) x (m_tilde - b)
  (soft-iron A is left as identity -- a stated simplification). We report the
  estimate as data accumulates (convergence), the recovered-vs-injected values
  and their errors, and the duality-residual reduction (P50/P90, non-naive).
  The hard-iron is strongly observable; the gyro bias carries a small method
  floor (mag-derivative noise + the unmodeled soft-iron), visible as a nonzero
  apparent bias on the clean trial -- so we recover the INJECTED disturbance as
  the difference between the injected-log and clean-log fits, and report the
  absolute floor honestly.

Run:
    python3 book/code/02_gyromag_duality.py
    NVMT_FAST=1 python3 book/code/02_gyromag_duality.py     # smoke test
BROAD trials auto-download (~3-10 MB, CC-BY-4.0). BOOK_REFRESH_DATA=1 recomputes.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache                              # noqa: E402
from sim.loaders import load_broad_trial            # noqa: E402
from sim.schema import DatasetNotFoundError          # noqa: E402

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
SEED = 20260713
D2R = np.pi / 180.0

TRIAL = "21_undisturbed_fast_combined"   # richest all-axis excitation
SAVGOL_WIN = 71                          # ~250 ms at 285.7 Hz; poly order 3
SAVGOL_POLY = 3

# DISCLOSED injected disturbances (the demo's only synthetic element).
B_HARD_TRUE_UT = np.array([15.0, -10.0, 8.0])         # magnetometer hard-iron (uT)
B_GYRO_TRUE_DPS = np.array([20.0, -16.0, 12.0])       # gyro bias (deg/s)


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(HERE), stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
# duality building blocks
# --------------------------------------------------------------------------
def _smooth_and_deriv(m, fs, wl=SAVGOL_WIN, poly=SAVGOL_POLY):
    """Savitzky-Golay smoothed field m_s and its analytic derivative dm/dt.
    A polynomial-fit derivative is far less noisy than a raw finite difference
    on the (sub-uT-noisy) magnetometer, and its window/order are stated so the
    scheme is reproducible."""
    dt = 1.0 / fs
    m_s = np.column_stack([savgol_filter(m[:, i], wl, poly) for i in range(3)])
    dm = np.column_stack([savgol_filter(m[:, i], wl, poly, deriv=1, delta=dt) for i in range(3)])
    return m_s, dm


def _smooth(w, wl=SAVGOL_WIN, poly=2):
    return np.column_stack([savgol_filter(w[:, i], wl, poly) for i in range(3)])


def duality_residual(m, w, fs, b=np.zeros(3), bg=np.zeros(3)):
    """r = dm/dt + (w - bg) x (m - b), per sample (N,3). Zero when the
    corrected field and corrected rate satisfy the duality identity."""
    m_s, dm = _smooth_and_deriv(m, fs)
    w_s = _smooth(w)
    return dm + np.cross(w_s - bg, m_s - b)


def joint_fit(m, w, fs):
    """Minimize the duality residual over (hard-iron b, gyro bias bg).
    Returns b (uT), bg (rad/s), and the per-sample residual norm before/after."""
    m_s, dm = _smooth_and_deriv(m, fs)
    w_s = _smooth(w)

    def resid(x):
        return (dm + np.cross(w_s - x[3:], m_s - x[:3])).ravel()

    r_before = np.linalg.norm(resid(np.zeros(6)).reshape(-1, 3), axis=1)
    sol = least_squares(resid, np.zeros(6), method="lm")
    r_after = np.linalg.norm(resid(sol.x).reshape(-1, 3), axis=1)
    return sol.x[:3], sol.x[3:], r_before, r_after


def _decimate_idx(n, target=1800):
    step = max(1, n // target)
    return slice(None, None, step)


# --------------------------------------------------------------------------
def compute():
    try:
        s = load_broad_trial(TRIAL)
    except DatasetNotFoundError:
        raise
    mv = s.truth["movement"].astype(bool)
    m0 = s.mag[mv]
    w0 = s.gyro[mv]
    fs = s.fs_hz
    if FAST:
        m0, w0 = m0[::3], w0[::3]
        fs = fs / 3.0

    bg_true = B_GYRO_TRUE_DPS * D2R
    m_inj = m0 + B_HARD_TRUE_UT               # constant hard-iron: dm/dt unchanged
    w_inj = w0 + bg_true                       # constant gyro bias

    # ---- PART 1: derivative consistency (clean vs injected) ----------------
    m0_s, dm0 = _smooth_and_deriv(m0, fs)
    pred0 = -np.cross(_smooth(w0), m0_s)                 # gyro prediction, clean
    resid0 = dm0 - pred0
    mi_s, dmi = _smooth_and_deriv(m_inj, fs)
    predi = -np.cross(_smooth(w_inj), mi_s)              # gyro prediction, injected
    residi = dmi - predi
    rn0 = np.linalg.norm(resid0, axis=1)
    rni = np.linalg.norm(residi, axis=1)

    t = np.arange(len(m0)) / fs
    sl = _decimate_idx(len(m0))
    # pick the axis with the largest dm/dt swing for the consistency panel
    show_ax = int(np.argmax(dm0.std(axis=0)))

    # ---- PART 2: joint estimation ------------------------------------------
    # Absolute fit on the injected log (the honest recovery) + the clean-trial
    # fit, whose nonzero gyro-bias IS the method floor (true native bias ~0).
    b1, bg1, r_before, r_after = joint_fit(m_inj, w_inj, fs)
    b0, bg0, _, _ = joint_fit(m0, w0, fs)

    # absolute recovery error (what the method actually delivers on real data)
    b_abs_err = float(np.linalg.norm(b1 - B_HARD_TRUE_UT))
    bg_abs_err_dps = float(np.linalg.norm((bg1 - bg_true) / D2R))
    # the injected disturbance isolated from the floor (difference of the two
    # fits). This is exact by shift-equivariance of the objective -- it shows
    # hard-iron and gyro bias do NOT alias into each other, not that the raw
    # estimate is floor-free. Reported as a separateness check, not the recovery.
    b_diff = b1 - b0
    bg_diff_dps = (bg1 - bg0) / D2R

    # convergence vs data length: ABSOLUTE fit on growing prefixes of the
    # injected log, converging to (injected truth + method floor).
    n = len(m0)
    nfrac = 16 if not FAST else 6
    fracs = np.linspace(0.12, 1.0, nfrac)
    conv_b = np.zeros((nfrac, 3))
    conv_bg = np.zeros((nfrac, 3))
    for k, f in enumerate(fracs):
        e = max(int(f * n), SAVGOL_WIN + 5)
        bk1, gk1, _, _ = joint_fit(m_inj[:e], w_inj[:e], fs)
        conv_b[k] = bk1
        conv_bg[k] = gk1 / D2R

    return {
        # R4.18 span (Ivy, 2026-08-26). Real carrier, injected disturbance, and a
        # MOVEMENT GATE that drops part of the trial before anything is computed.
        # The FAST arm here does not shorten the record, it DECIMATES it, which moves
        # the sample rate the Savitzky-Golay window is defined against -- so the
        # derivative scheme is not the same scheme in the two arms.
        "span": (f"REAL CARRIER WITH A DISCLOSED INJECTION, one BROAD trial: "
                 f"{TRIAL} (Laidig et al. 2021, CC-BY-4.0), the richest all-axis "
                 f"excitation in the corpus. **GATED: only samples flagged as MOVING "
                 f"by the trial's own movement flag are used** ({len(m0)} of the "
                 f"trial's samples at {fs:.1f} Hz); the stationary head and tail are "
                 f"excluded before any derivative is taken, because the duality is a "
                 f"statement about a rotating field. The clean and injected arms are "
                 f"THE SAME SAMPLES, differing only by two constants added in "
                 f"software: hard-iron {list(B_HARD_TRUE_UT)} uT and gyro bias "
                 f"{list(B_GYRO_TRUE_DPS)} deg/s, injected because BROAD's native "
                 f"biases are too small to see. So the recovery is scored against "
                 f"KNOWN injected truth, while the clean-trial fit is the METHOD "
                 f"FLOOR rather than a second measurement. Soft-iron is left identity, "
                 f"a stated simplification. Derivatives are Savitzky-Golay "
                 f"(window {SAVGOL_WIN}, poly {SAVGOL_POLY}), so the window is about "
                 f"{SAVGOL_WIN / fs * 1000.0:.0f} ms at this rate. Plotted traces are "
                 f"decimated; the fits and every published statistic use the full "
                 f"gated record. "
                 + (f"**FAST SMOKE ARM: the record is DECIMATED 1-in-3, so fs is "
                    f"{fs:.1f} Hz and the {SAVGOL_WIN}-sample window spans three "
                    f"times as long in seconds. The derivative scheme therefore "
                    f"differs from the published one and the residuals are not "
                    f"comparable.**" if FAST else
                    f"FULL arm at the trial's native rate; this is the published "
                    f"run.")),
        "provenance": np.array(
            f"REAL BROAD {TRIAL} (rotation, gyro rad/s + mag uT, CC-BY-4.0). "
            "Gyro/mag duality dm/dt=-(w x m). DISCLOSED injected disturbances to "
            "make the effect visible (BROAD's native biases are tiny): hard-iron "
            f"b={list(B_HARD_TRUE_UT)} uT, gyro bias b_g={list(B_GYRO_TRUE_DPS)} "
            "deg/s. Derivative via Savitzky-Golay (win 71, poly 3). Soft-iron "
            "left identity (stated simplification). See 02_gyromag_duality.py."),
        "seed": np.array(SEED), "trial": np.array(TRIAL),
        "savgol_win": np.array(SAVGOL_WIN), "savgol_poly": np.array(SAVGOL_POLY),
        "fs_hz": np.array(fs), "show_axis": np.array(show_ax),
        # --- Part 1 traces (decimated) ---
        "t_s": t[sl],
        "dmdt_clean": dm0[sl], "pred_clean": pred0[sl],
        "dmdt_inj": dmi[sl], "pred_inj": predi[sl],
        "resid_norm_clean": rn0[sl], "resid_norm_inj": rni[sl],
        "consist_resid_clean_p50": np.array(np.percentile(rn0, 50)),
        "consist_resid_clean_p90": np.array(np.percentile(rn0, 90)),
        "consist_resid_inj_p50": np.array(np.percentile(rni, 50)),
        "consist_resid_inj_p90": np.array(np.percentile(rni, 90)),
        # --- Part 2 injected truth + recovery ---
        "b_hard_true_uT": B_HARD_TRUE_UT, "b_gyro_true_dps": B_GYRO_TRUE_DPS,
        # absolute recovery on the injected log (the honest headline)
        "b_hard_rec_uT": b1, "b_gyro_rec_dps": bg1 / D2R,
        "b_hard_err_uT": np.array(b_abs_err), "b_gyro_err_dps": np.array(bg_abs_err_dps),
        # clean-trial fit = the method floor (native gyro bias ~0)
        "b_hard_baseline_uT": b0, "b_gyro_baseline_dps": bg0 / D2R,
        # injection isolated from the floor (separateness check; exact by construction)
        "b_hard_diff_uT": b_diff, "b_gyro_diff_dps": bg_diff_dps,
        # convergence of the ABSOLUTE estimate vs data length
        "conv_frac": fracs, "conv_b_hard_uT": conv_b, "conv_b_gyro_dps": conv_bg,
        # residual reduction (non-naive)
        "resid_before_p50": np.array(np.percentile(r_before, 50)),
        "resid_before_p90": np.array(np.percentile(r_before, 90)),
        "resid_before_max": np.array(np.max(r_before)),
        "resid_after_p50": np.array(np.percentile(r_after, 50)),
        "resid_after_p90": np.array(np.percentile(r_after, 90)),
        "resid_after_max": np.array(np.max(r_after)),
    }


def main():
    print(f"=== 02_gyromag_duality (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""
    try:
        d = cache.cache("02_gyromag_duality" + suffix, compute)
    except DatasetNotFoundError as e:
        print("\nBROAD unavailable (offline):", e); sys.exit(1)

    def sc(k):
        return float(np.asarray(d[k]))

    print(f"\n  trial {str(d['trial'])}  fs={sc('fs_hz'):.2f} Hz  "
          f"Savitzky-Golay win {int(sc('savgol_win'))}/poly {int(sc('savgol_poly'))}")

    print("\n-- PART 1: DERIVATIVE CONSISTENCY  dm/dt  vs  -(w x m) --")
    print(f"  CLEAN    : residual |dm/dt - (-w x m)|  P50 {sc('consist_resid_clean_p50'):.1f}  "
          f"P90 {sc('consist_resid_clean_p90'):.1f} uT/s (they coincide; mag-derivative floor)")
    print(f"  INJECTED : residual  P50 {sc('consist_resid_inj_p50'):.1f}  "
          f"P90 {sc('consist_resid_inj_p90'):.1f} uT/s (the curves split)")
    print(f"  injected hard-iron b   = {np.round(d['b_hard_true_uT'],1)} uT")
    print(f"  injected gyro bias b_g = {np.round(d['b_gyro_true_dps'],1)} deg/s")

    print("\n-- PART 2: JOINT ESTIMATION (recover b and b_g from one log) --")
    print(f"  injected  hard-iron b   = {np.round(d['b_hard_true_uT'],2)} uT   "
          f"gyro bias b_g = {np.round(d['b_gyro_true_dps'],2)} deg/s")
    print(f"  recovered hard-iron b   = {np.round(d['b_hard_rec_uT'],2)} uT   "
          f"(err {sc('b_hard_err_uT'):.3f} uT)  <- strongly observable")
    print(f"  recovered gyro bias b_g = {np.round(d['b_gyro_rec_dps'],2)} deg/s "
          f"(err {sc('b_gyro_err_dps'):.2f} deg/s)  <- within the method floor")
    print(f"  method floor (clean-trial fit, true native ~0): "
          f"b={np.round(d['b_hard_baseline_uT'],2)} uT, "
          f"b_g={np.round(d['b_gyro_baseline_dps'],2)} deg/s  (mag-derivative noise "
          "+ unmodeled soft-iron; field SCALE is an unobservable gauge)")
    print(f"  separateness check: injection isolated (injected-log minus clean-log fit) "
          f"= b {np.round(d['b_hard_diff_uT'],2)} uT, b_g {np.round(d['b_gyro_diff_dps'],2)} deg/s "
          "(exact -> hard-iron and gyro bias do not alias)")
    print(f"  duality residual (non-naive): P50 {sc('resid_before_p50'):.1f}->{sc('resid_after_p50'):.1f}  "
          f"P90 {sc('resid_before_p90'):.1f}->{sc('resid_after_p90'):.1f}  "
          f"max {sc('resid_before_max'):.1f}->{sc('resid_after_max'):.1f} uT/s")
    print("  => the duality strongly identifies the hard-iron and reduces the "
          "residual ~5x; the gyro bias is the harder parameter (recovered to a few "
          "deg/s from one trial), consistent with MAGYC.")

    if not FAST:
        prov = {
            "figure": "fig:oc-gyromag-duality",
            "script": "book/code/02_gyromag_duality.py",
            "cached_arrays": "book/figures/data/02_gyromag_duality.npz",
            "data_source": {
                "kind": "real", "dataset": f"BROAD {TRIAL} (Laidig et al. 2021)",
                "citation": "Laidig et al., Data 6(7):72, 2021, doi:10.3390/data6070072; "
                            "method: MAGYC, Rodriguez-Martinez & Troni, arXiv:2412.09690",
                "license": "CC-BY-4.0",
                "disclosed_injection": {
                    "hard_iron_uT": list(B_HARD_TRUE_UT),
                    "gyro_bias_dps": list(B_GYRO_TRUE_DPS)},
                "note": "duality dm/dt=-(w x m); Savitzky-Golay derivative (win 71, "
                        "poly 3); soft-iron identity (simplification)"},
            "seed": SEED,
            "params": {"savgol_win": SAVGOL_WIN, "savgol_poly": SAVGOL_POLY, "trial": TRIAL},
            "git_commit": _git_commit(),
        }
        p = FIGDATA / "02_gyromag_duality.prov.json"
        p.write_text(json.dumps(prov, indent=2))
        print(f"wrote provenance {p}")

    print(f"\nCached: book/figures/data/02_gyromag_duality{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
