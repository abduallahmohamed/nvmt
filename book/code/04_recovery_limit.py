#!/usr/bin/env python3
"""Ch4 fig:sc-recovery-limit data: WHY a low-frequency disturbance near the gravity /
bias band cannot be filtered out without destroying the reference it shares a band with.
Produces book/figures/data/04_recovery_limit.npz.

DOCUMENTED-SYNTHETIC (the injected disturbance IS the point -- its truth is known
exactly, so no real dataset applies; disclosed in every downstream caption + prov.json).

Two parts, the same lesson for the two inertial sensors:

  ACCELEROMETER / gravity band (sim.scenarios.low_freq_accel_disturbance).
    A device tilts SLOWLY, so the true gravity direction an accel-only tilt estimate
    reads is a low-frequency signal near DC. A spurious low-frequency specific force
    (< 0.5 Hz) added on a horizontal axis lands in the SAME band. Three tilt estimates
    are scored against the exact injected gravity direction:
      clean     -- no disturbance (the noise floor);
      accept    -- low-pass the raw accel to extract gravity; the disturbance rides
                   inside the pass-band, so the tilt error is ~asin(d/g);
      high-pass -- remove the disturbance with a high-pass; it strips the gravity DC too,
                   so the tilt reference collapses.
    A high-pass cutoff SWEEP (zero-phase, the best a linear filter could do) shows there
    is NO cutoff that removes the disturbance and keeps the reference: the best case is
    "accept", which still carries the disturbance error. That is the recovery LIMIT.

  GYROSCOPE / near-DC bias band. A genuine slow rotation and a slow bias drift produce
    an IDENTICAL raw gyro signal, so no gyro-only processing can tell them apart:
      case R -- a real slow yaw turn (rate w0 over a span), zero bias;
      case B -- zero true rotation, bias drifts by the same w0 over the same span.
    The raw signals match to the noise. Two policies, neither right for both:
      trust-all  -- integrate the raw rate: recovers R's turn, invents B's turn;
      bias-track -- subtract a slow (EMA) bias estimate: kills B's drift, erases R's turn.
    Breaking the ambiguity needs an EXTERNAL heading reference (mag/GPS) -- a forward
    reference to Ch6.

Run:  python3 book/code/04_recovery_limit.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, metrics, scenarios, units        # noqa: E402

# SPLIT-WRITE FIX (2026-08-26): this was hardcoded, so a run under the
# `NVMT_DATA_DIR` redirect sent its npz to the scratch dir and its .prov.json
# sidecar to the REAL tree -- the artifact and its provenance disagreeing, with
# no gate able to see it (a sidecar that never appears in scratch cannot be
# found by checking what the run wrote there). The WRITE dir is redirected; the
# READ dir is deliberately not.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260724
G = units.G0

# accel gravity-band scenario params (fixed, documented)
DUR = 120.0
FS = 100.0
TILT_AMP_DEG = 8.0
TILT_FREQ_HZ = 0.05
DISTURB_AMP_MS2 = 1.5            # ~asin(1.5/9.81) = 8.8 deg of apparent tilt
DISTURB_FREQ_HZ = 0.20          # < 0.5 Hz: inside the gravity band
GRAV_LP_CUT_HZ = 0.5            # the "accept" gravity-extraction low-pass cutoff

# gyro near-DC scenario params
GYRO_DUR = 140.0
GYRO_FS = 100.0
GYRO_W0_DPS = 0.30             # the ambiguous near-DC rate (real turn OR bias drift)
GYRO_SPAN = (40.0, 100.0)     # 60 s -> a ~18 deg heading change
GYRO_NOISE = 3e-4             # rad/s white noise (ARW-scale)
GYRO_BIAS_TAU_S = 15.0        # the bias-tracker EMA time constant


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _grav_dir(accel, fs, mode, cutoff):
    """Estimate the per-sample gravity direction (unit vector) from accel.
    mode='lowpass' extracts the gravity component (accept path); mode='highpass'
    removes the low band (the naive-cleanup path that also kills gravity). Zero-phase
    (filtfilt) so the result is the BEST a linear filter of that cutoff could do."""
    from scipy.signal import butter, filtfilt
    b, a = butter(2, cutoff / (fs / 2.0), btype=("low" if mode == "lowpass" else "high"))
    g = np.stack([filtfilt(b, a, accel[:, c]) for c in range(3)], axis=1)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


def _tilt_err_deg(dir_est, dir_true):
    """Angular error (deg) between estimated and true gravity direction, per sample."""
    dot = np.clip(np.sum(dir_est * dir_true, axis=1), -1.0, 1.0)
    return np.degrees(np.arccos(dot))


def compute_accel():
    clean = scenarios.low_freq_accel_disturbance(
        duration_s=DUR, fs_hz=FS, seed=SEED, tilt_amp_deg=TILT_AMP_DEG,
        tilt_freq_hz=TILT_FREQ_HZ, disturb_amp_ms2=0.0)
    dist = scenarios.low_freq_accel_disturbance(
        duration_s=DUR, fs_hz=FS, seed=SEED, tilt_amp_deg=TILT_AMP_DEG,
        tilt_freq_hz=TILT_FREQ_HZ, disturb_amp_ms2=DISTURB_AMP_MS2,
        disturb_freq_hz=DISTURB_FREQ_HZ, disturb_axis=0)
    gtrue = dist.truth["grav_dir_true"]
    t = dist.t
    warm = t > 5.0                                      # skip filter edge transient

    err_clean = _tilt_err_deg(_grav_dir(clean.accel, FS, "lowpass", GRAV_LP_CUT_HZ), gtrue)
    err_accept = _tilt_err_deg(_grav_dir(dist.accel, FS, "lowpass", GRAV_LP_CUT_HZ), gtrue)
    err_hp = _tilt_err_deg(_grav_dir(dist.accel, FS, "highpass", GRAV_LP_CUT_HZ), gtrue)

    s_clean = metrics.summarize(err_clean[warm])
    s_accept = metrics.summarize(err_accept[warm])
    s_hp = metrics.summarize(err_hp[warm])

    # high-pass cutoff SWEEP: for each cutoff, tilt error P50/P90 (the best a filter can do)
    cutoffs = np.array([0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0])
    hp_p50, hp_p90 = [], []
    for fc in cutoffs:
        e = _tilt_err_deg(_grav_dir(dist.accel, FS, "highpass", float(fc)), gtrue)[warm]
        hp_p50.append(float(np.percentile(e, 50))); hp_p90.append(float(np.percentile(e, 90)))

    # PSDs (x-component): true gravity direction vs injected disturbance -> band overlap
    from scipy.signal import welch
    fpx, p_grav = welch(gtrue[:, 0] - np.mean(gtrue[:, 0]), fs=FS, nperseg=2048)
    _, p_dist = welch(dist.truth["disturbance_ms2"][:, 0], fs=FS, nperseg=2048)

    return {
        "acc_t_s": t,
        "acc_err_clean_deg": err_clean, "acc_err_accept_deg": err_accept, "acc_err_hp_deg": err_hp,
        "acc_clean_p50": s_clean.p50, "acc_clean_p90": s_clean.p90,
        "acc_accept_p50": s_accept.p50, "acc_accept_p90": s_accept.p90,
        "acc_hp_p50": s_hp.p50, "acc_hp_p90": s_hp.p90,
        "acc_hp_sweep_cutoff_hz": cutoffs,
        "acc_hp_sweep_p50_deg": np.array(hp_p50), "acc_hp_sweep_p90_deg": np.array(hp_p90),
        "acc_accept_theory_deg": float(np.degrees(np.arcsin(DISTURB_AMP_MS2 / G))),
        "acc_disturb_freq_hz": DISTURB_FREQ_HZ, "acc_tilt_freq_hz": TILT_FREQ_HZ,
        "acc_disturb_amp_ms2": DISTURB_AMP_MS2,
        "acc_psd_f_hz": fpx, "acc_psd_grav_dir": p_grav, "acc_psd_disturb": p_dist,
    }


def _ema_bias(x, dt, tau):
    """Causal exponential-moving-average bias estimate (the bias-tracker policy)."""
    a = dt / tau
    b = np.empty_like(x); acc = 0.0
    for k in range(len(x)):
        acc = acc + a * (x[k] - acc); b[k] = acc
    return b


def compute_gyro():
    n = int(GYRO_DUR * GYRO_FS); dt = 1.0 / GYRO_FS
    t = np.arange(n) * dt
    w0 = units.dps_to_radps(GYRO_W0_DPS)
    span = (t >= GYRO_SPAN[0]) & (t <= GYRO_SPAN[1])
    rng = np.random.default_rng(SEED + 1)
    noise = rng.normal(0.0, GYRO_NOISE, n)              # SAME noise draw for both cases

    # case R: real slow turn (rate w0 over the span), zero bias
    true_rate_R = np.where(span, w0, 0.0)
    meas_R = true_rate_R + noise
    # case B: no true rotation, bias drifts by w0 over the same span
    bias_B = np.where(span, w0, 0.0)
    meas_B = 0.0 + bias_B + noise

    raw_maxdiff = float(np.max(np.abs(meas_R - meas_B)))   # == 0 by construction (indistinguishable)

    true_head_R = np.cumsum(true_rate_R) * dt              # a real turn accrues heading
    true_head_B = np.zeros(n)                              # a drift accrues none

    # policy trust-all: integrate the raw rate
    head_trust_R = np.cumsum(meas_R) * dt
    head_trust_B = np.cumsum(meas_B) * dt
    # policy bias-track: subtract a slow EMA bias estimate, then integrate
    corr_R = meas_R - _ema_bias(meas_R, dt, GYRO_BIAS_TAU_S)
    corr_B = meas_B - _ema_bias(meas_B, dt, GYRO_BIAS_TAU_S)
    head_bt_R = np.cumsum(corr_R) * dt
    head_bt_B = np.cumsum(corr_B) * dt

    def deg(x):
        return float(np.degrees(x))
    return {
        "gyro_t_s": t, "gyro_w0_dps": GYRO_W0_DPS, "gyro_span_s": np.array(GYRO_SPAN),
        "gyro_true_turn_deg": deg(w0 * (GYRO_SPAN[1] - GYRO_SPAN[0])),
        "gyro_raw_maxdiff_radps": raw_maxdiff,
        "gyro_meas_R": meas_R, "gyro_meas_B": meas_B,
        "gyro_true_head_R_deg": np.degrees(true_head_R), "gyro_true_head_B_deg": np.degrees(true_head_B),
        "gyro_head_trust_R_deg": np.degrees(head_trust_R), "gyro_head_trust_B_deg": np.degrees(head_trust_B),
        "gyro_head_bt_R_deg": np.degrees(head_bt_R), "gyro_head_bt_B_deg": np.degrees(head_bt_B),
        # end-of-track heading error for each (policy, case)
        "gyro_err_trust_R_deg": deg(abs(head_trust_R[-1] - true_head_R[-1])),
        "gyro_err_trust_B_deg": deg(abs(head_trust_B[-1] - true_head_B[-1])),
        "gyro_err_bt_R_deg": deg(abs(head_bt_R[-1] - true_head_R[-1])),
        "gyro_err_bt_B_deg": deg(abs(head_bt_B[-1] - true_head_B[-1])),
        "gyro_bias_tau_s": GYRO_BIAS_TAU_S,
    }


def main():
    print(f"=== 04_recovery_limit (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    d = cache.cache("04_recovery_limit" + sfx, lambda: {
        # R4.18 span (Ivy, 2026-08-26). TWO unrelated scenarios in one cache, both
        # fully synthetic because the claim is an IMPOSSIBILITY and only injected
        # truth can support one. The warm-up exclusion and the zero-phase filtering
        # are what make the negative result honest rather than a filter artefact.
        # NOTE: the pre-existing `gyro_span_s` key is a TIME RANGE, not an R4.18 span.
        "span": (
            f"SYNTHETIC THROUGHOUT, deliberately: this cache supports a NEGATIVE "
            f"claim (no linear filter separates a disturbance that shares the "
            f"signal's band), and only injected truth can establish one. TWO "
            f"UNRELATED SCENARIOS held in one file and never pooled. "
            f"(1) ACCELEROMETER/gravity band: {DUR:.0f} s at {FS:.0f} Hz, seed "
            f"{SEED}, a {TILT_AMP_DEG:.0f} deg tilt at {TILT_FREQ_HZ} Hz, run TWICE "
            f"with the SAME seed so the arms are paired sample for sample: once "
            f"clean and once with a {DISTURB_AMP_MS2} m/s^2 disturbance at "
            f"{DISTURB_FREQ_HZ} Hz on the x axis, which sits INSIDE the "
            f"{GRAV_LP_CUT_HZ} Hz gravity band by construction. **The first 5 s are "
            f"EXCLUDED from every summary statistic** as a filter edge transient, so "
            f"the percentiles describe the settled regime; the traces still contain "
            f"those samples. All filtering is zero-phase (filtfilt), i.e. the BEST a "
            f"linear filter of that cutoff could do, which is what makes the "
            f"conclusion a limit rather than a tuning failure. The high-pass sweep "
            f"covers 8 cutoffs from 0.02 to 1.0 Hz; no cutoff is omitted for being "
            f"unflattering. (2) GYROSCOPE/near-DC: {GYRO_DUR:.0f} s at "
            f"{GYRO_FS:.0f} Hz, a {GYRO_W0_DPS} deg/s rate applied between "
            f"{GYRO_SPAN[0]:.0f} and {GYRO_SPAN[1]:.0f} s (a ~18 deg heading change) "
            f"against ARW-scale white noise, read by a bias tracker with a "
            f"{GYRO_BIAS_TAU_S:.0f} s time constant. The two arms answer different "
            f"questions and share no samples. "
            + ("FAST SMOKE ARM." if FAST else
               "FULL arm; this is the published run.")),
        **compute_accel(), **compute_gyro()})

    def f(k):
        return float(np.asarray(d[k]))
    print("\n-- accelerometer / gravity band (tilt error vs injected truth) --")
    print(f"  clean     P50 {f('acc_clean_p50'):.2f}  P90 {f('acc_clean_p90'):.2f} deg")
    print(f"  accept    P50 {f('acc_accept_p50'):.2f}  P90 {f('acc_accept_p90'):.2f} deg "
          f"(theory asin(d/g) = {f('acc_accept_theory_deg'):.2f} deg)")
    print(f"  high-pass P50 {f('acc_hp_p50'):.2f}  P90 {f('acc_hp_p90'):.2f} deg "
          f"(gravity reference destroyed)")
    best = float(np.min(np.asarray(d['acc_hp_sweep_p50_deg'])))
    print(f"  best high-pass cutoff P50 over the sweep = {best:.2f} deg "
          f"(never beats accept -> no separating cutoff exists)")
    print("\n-- gyroscope / near-DC bias band (a real turn vs a bias drift) --")
    print(f"  true turn {f('gyro_true_turn_deg'):.1f} deg; raw signals differ by "
          f"{f('gyro_raw_maxdiff_radps'):.2e} rad/s (indistinguishable)")
    print(f"  trust-all : case-R err {f('gyro_err_trust_R_deg'):.1f} deg (correct)  "
          f"case-B err {f('gyro_err_trust_B_deg'):.1f} deg (invents a turn)")
    print(f"  bias-track: case-R err {f('gyro_err_bt_R_deg'):.1f} deg (erases the turn)  "
          f"case-B err {f('gyro_err_bt_B_deg'):.1f} deg (correct)")
    if not FAST:
        (FIGDATA / "04_recovery_limit.prov.json").write_text(json.dumps({
            "figure": "fig:sc-recovery-limit", "script": "book/code/04_recovery_limit.py",
            "cached_arrays": "book/figures/data/04_recovery_limit.npz",
            "data_source": {"kind": "synthetic",
                            "generator": "sim.scenarios.low_freq_accel_disturbance + gyro near-DC "
                                         "ambiguity (this script)",
                            "disclosure": "synthetic (documented model, not measured) -- the injected "
                                          "disturbance IS the point; disclose in caption",
                            "params": {"seed": SEED, "disturb_amp_ms2": DISTURB_AMP_MS2,
                                       "disturb_freq_hz": DISTURB_FREQ_HZ, "gyro_w0_dps": GYRO_W0_DPS,
                                       "gyro_span_s": list(GYRO_SPAN)}},
            "seed": SEED, "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
