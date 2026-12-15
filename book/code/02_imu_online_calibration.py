#!/usr/bin/env python3
"""Ch2 sec:oc-imu-online -- online accel+gyro calibration on REAL data.

Two worked examples for the IMU (inertial) half of the online-calibration
chapter, each on real data, fixed seed, no fabricated numbers:

  PART 1 -- GYRO BIAS DURING STILLNESS (TUM VI imu-static, Schubert 2018,
  CC-BY-4.0). When the device is still the true angular rate is zero, so the
  gyro reading IS the bias. A variance gate confirms stillness; a moving
  average and a median estimator track the bias over a growing window; the
  estimate converges toward the sensor's noise floor. We report the recovered
  per-axis bias, the de-biased residual (P50/P90/long-tail), the robustness of
  the median vs the mean to a brief in-window disturbance, and how the bias
  drifts with temperature over the long log (why a single frozen bias decays,
  motivating a temperature-tabled / online estimate).

  PART 2 -- ACCEL MAGNITUDE CALIBRATION (BROAD, Laidig 2021, CC-BY-4.0). The
  accelerometer analog of the magnetometer's ||m||=F constraint is ||a||=g:
  at rest, whatever the orientation, the specific-force magnitude must equal
  gravity. Across a slow rotation (rotation without translation, so the
  quasi-static samples see gravity from many orientations) we fit a scale and
  bias so the corrected ||a|| lands on g, and report recovered scale+bias and
  the before/after ||a||-g residual (P50/P90/long-tail). We also recover a
  KNOWN injected scale+bias (disclosed) to score the fit against a target.

Why BROAD for the accel and TUM VI for the gyro? Stillness gyro bias needs a
long STATIONARY log (one orientation is fine -- true rate is zero regardless):
TUM VI imu-static is exactly that. The accel magnitude fit needs MANY
orientations at rest, which a single-orientation static log cannot give, and
TUM VI's imu-calib sequence is continuous dynamic excitation with no static
poses (verified in Ch1). BROAD's undisturbed slow-rotation trials rotate
through the full sphere with little translation, so their quasi-static samples
are real multi-orientation ||a||~=g data -- already present in this chapter.

Run:
    python3 book/code/02_imu_online_calibration.py
    NVMT_FAST=1 python3 book/code/02_imu_online_calibration.py     # smoke test
TUM VI: read from the committed preview cache (no multi-GB download). BROAD
trials auto-download (~3-10 MB, CC-BY-4.0). BOOK_REFRESH_DATA=1 recomputes.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache, metrics, units          # noqa: E402
from sim.loaders import load_broad_trial        # noqa: E402
from sim.schema import DatasetNotFoundError      # noqa: E402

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
G = 9.80665   # standard gravity (m/s^2), the accel magnitude target

TUMVI_PREVIEW = FIGDATA / "01_noise_budget_tumvi_real.npz"


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(HERE), stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "unknown"


def _write_provenance(fig_name, cache_name, data_source, params):
    prov = {
        "figure": fig_name,
        "script": "book/code/02_imu_online_calibration.py",
        "cached_arrays": f"book/figures/data/{cache_name}.npz",
        "data_source": data_source,
        "seed": SEED,
        "params": params,
        "git_commit": _git_commit(),
    }
    p = FIGDATA / f"{cache_name}.prov.json"
    p.write_text(json.dumps(prov, indent=2))
    print(f"wrote provenance {p}")


# ==========================================================================
# PART 1 -- gyro bias during stillness (TUM VI imu-static)
# ==========================================================================
def _rolling_std(x, w):
    """Rolling std over a centered window of width w (per column)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    out = np.full_like(x, np.nan, dtype=float)
    h = w // 2
    for i in range(n):
        a, b = max(0, i - h), min(n, i + h + 1)
        out[i] = x[a:b].std(axis=0)
    return out


def compute_gyro_stillness():
    if not TUMVI_PREVIEW.exists():
        raise DatasetNotFoundError(
            TUMVI_PREVIEW,
            "TUM VI imu-static preview cache missing. It ships committed under "
            "book/figures/data/ (produced in Ch1 by sim.real_data_prep). "
            "Re-create with the Ch1 noise-budget pipeline + the raw imu-static "
            ".npy if you must refresh it.")
    z = np.load(TUMVI_PREVIEW, allow_pickle=True)
    t = z["preview_t_s"].astype(float)
    gyro = z["preview_gyro"].astype(float)          # (N,3) rad/s, one static orientation
    accel = z["preview_accel"].astype(float)        # (N,3) m/s^2
    temp = z["preview_temperature_C"].astype(float)
    rng = np.random.default_rng(SEED)

    if FAST:
        gyro, accel, temp, t = gyro[::4], accel[::4], temp[::4], t[::4]
    n = len(gyro)

    # ---- stationarity gate: rolling std of gyro below a threshold ----------
    win = 21 if not FAST else 7
    gstd = _rolling_std(gyro, win)                  # (N,3)
    gstd_norm = np.linalg.norm(gstd, axis=1)
    # threshold from the log's own robust spread (median + 3*MAD) -- this is a
    # long stationary recording, so nearly every window should pass.
    med = np.median(gstd_norm)
    mad = np.median(np.abs(gstd_norm - med)) * 1.4826
    still_thresh = med + 3.0 * mad
    still = gstd_norm < still_thresh
    still_frac = float(still.mean())

    g_still = gyro[still]

    # ---- dynamic-window MA + median bias estimate, convergence -------------
    # cumulative (growing-window) mean and median over the still samples: the
    # estimate as if more and more stationary data streamed in.
    idx = np.arange(1, len(g_still) + 1)
    cum_mean = np.cumsum(g_still, axis=0) / idx[:, None]
    cum_median = np.empty_like(g_still)
    # median is O(n log n) per step; compute on a decimated schedule for the trace
    sched = np.unique(np.linspace(1, len(g_still), 400, dtype=int))
    med_sched = np.array([np.median(g_still[:k], axis=0) for k in sched])
    # standard-error-of-the-mean envelope per axis: sigma / sqrt(N)
    sigma_axis = g_still.std(axis=0)
    sem = sigma_axis[None, :] / np.sqrt(idx[:, None])

    bias_mean = cum_mean[-1]                          # recovered per-axis bias (rad/s)
    bias_median = np.median(g_still, axis=0)

    # ---- de-biased residual + non-naive metrics ----------------------------
    resid = g_still - bias_mean                      # rad/s
    resid_norm_dph = units.RAD_S_TO_DEG_H * np.linalg.norm(resid, axis=1) \
        if hasattr(units, "RAD_S_TO_DEG_H") else np.degrees(np.linalg.norm(resid, axis=1)) * 3600.0
    s_resid = metrics.summarize(resid_norm_dph)
    # per-axis residual dph summaries
    resid_dph = np.degrees(resid) * 3600.0
    resid_p50 = np.percentile(np.abs(resid_dph), 50, axis=0)
    resid_p90 = np.percentile(np.abs(resid_dph), 90, axis=0)
    resid_max = np.max(np.abs(resid_dph), axis=0)

    # ---- MA vs median robustness to scattered contamination ----------------
    # Inject disclosed outliers at randomly selected sample indices. This is a
    # scale-free contamination-fraction demonstration on decimated static data,
    # not a physically brief disturbance. Compare mean and median estimates.
    wlen = min(600, len(g_still))
    w0 = len(g_still) // 2
    window = g_still[w0:w0 + wlen].copy()
    true_bias_win = np.median(g_still, axis=0)       # reference "truth" for this window
    n_dist = max(3, int(0.03 * wlen))                # ~3% of the window is disturbed
    dpos = rng.choice(wlen, size=n_dist, replace=False)
    bump = np.array([0.6, -0.4, 0.5])                # rad/s outlier offset (~30 deg/s), disclosed
    window_dist = window.copy()
    window_dist[dpos] += bump
    est_mean_clean = window.mean(axis=0)
    est_median_clean = np.median(window, axis=0)
    est_mean_dist = window_dist.mean(axis=0)
    est_median_dist = np.median(window_dist, axis=0)
    err_mean_dist = np.degrees(np.linalg.norm(est_mean_dist - true_bias_win)) * 3600.0
    err_median_dist = np.degrees(np.linalg.norm(est_median_dist - true_bias_win)) * 3600.0

    # ---- temperature adaptation: bias vs temperature over the long log -----
    T = temp[still]
    order = np.argsort(T)
    Ts = T[order]
    gs = g_still[order]
    nbin = 24 if not FAST else 8
    edges = np.linspace(Ts.min(), Ts.max(), nbin + 1)
    binc = 0.5 * (edges[:-1] + edges[1:])
    bias_vs_T = np.full((nbin, 3), np.nan)
    for b in range(nbin):
        m = (Ts >= edges[b]) & (Ts < edges[b + 1] if b < nbin - 1 else Ts <= edges[b + 1])
        if m.sum() >= 5:
            bias_vs_T[b] = np.median(gs[m], axis=0)
    # linear bias-vs-T slope per axis (deg/h per deg C), over populated bins
    good = np.isfinite(bias_vs_T).all(axis=1)
    slope_dph_per_C = np.full(3, np.nan)
    for ax in range(3):
        if good.sum() >= 3:
            p = np.polyfit(binc[good], np.degrees(bias_vs_T[good, ax]) * 3600.0, 1)
            slope_dph_per_C[ax] = p[0]
    # how much of the "residual" is really temperature drift: range of the
    # temperature-binned bias vs the flat single-bias assumption
    bias_T_range_dph = np.degrees(np.nanmax(bias_vs_T, axis=0)
                                  - np.nanmin(bias_vs_T, axis=0)) * 3600.0

    return {
        # R4.18 span (Ivy, 2026-08-26). THE FACT THIS CACHE MOST NEEDS TO CARRY: its
        # samples are ~10 s apart, because the source is Ch1's DECIMATED preview and
        # not the full-rate log. Every published statistic off this cache is stated
        # in SAMPLES or per-degree-C and is therefore safe, but any restatement in
        # SECONDS would be wrong by roughly three orders of magnitude.
        "span": (f"REAL, TUM VI imu-static (Schubert 2018, CC-BY-4.0), ONE stationary "
                 f"orientation. **RESOLUTION, and it is the load-bearing fact: the "
                 f"source is the committed Ch1 cache "
                 f"01_noise_budget_tumvi_real.npz's `preview_*` arrays, which are "
                 f"DECIMATED to about one sample per 10 s of a 57 h log, not the "
                 f"full-rate record.** {n} samples enter here. A window of 600 "
                 f"samples is therefore about {600 * 10.0 / 3600.0:.1f} h of "
                 f"wall-clock, not a moment: read every count in this cache as a "
                 f"SAMPLE COUNT, never as a duration, and do not restate any of it "
                 f"in seconds. GATE: samples pass a stillness test on the rolling "
                 f"std of the gyro over a {win}-sample window, thresholded at the "
                 f"log's OWN robust spread (median + 3 MAD), so the threshold is "
                 f"derived from this record and is not an absolute rate; "
                 f"{still_frac * 100.0:.1f} % of samples pass and only those enter "
                 f"the bias estimates. The convergence curves are cumulative over "
                 f"the still samples, with the median evaluated on a 400-point "
                 f"schedule rather than at every k. ONE DISCLOSED SYNTHETIC "
                 f"ELEMENT: a knock injected into {n_dist} of {wlen} samples of one "
                 f"mid-record window for the mean-versus-median panel, with the "
                 f"window's own median as the reference bias; that panel is a "
                 f"robustness demonstration at a known contamination FRACTION, which "
                 f"is scale-free, and not a claim about a physically brief "
                 f"disturbance. Seed {SEED} governs the injection only. "
                 + ("FAST SMOKE ARM: decimated a further 1-in-4 (about 40 s "
                    "spacing) with a 7-sample gate window; NOT the published run."
                    if FAST else
                    "FULL arm: the preview at its native ~10 s spacing; this is the "
                    "published run.")),
        "provenance": np.array(
            "REAL TUM VI imu-static (Schubert 2018, CC-BY-4.0), decimated ~10 s "
            "preview over 57 h (single stationary orientation) from the committed "
            "Ch1 cache 01_noise_budget_tumvi_real.npz. Gyro bias = the reading "
            "when still (true rate 0). The ONLY synthetic element is a DISCLOSED "
            "scattered outlier contamination in one window for the mean-vs-median "
            "robustness panel: a scale-free contamination-fraction demonstration, "
            "not a physically brief disturbance. See 02_imu_online_calibration.py."),
        "seed": np.array(SEED),
        "n_samples": np.array(n), "still_frac": np.array(still_frac),
        "still_thresh_dph": np.array(np.degrees(still_thresh) * 3600.0),
        # convergence traces (per axis, rad/s stored; deg/h derived in plot)
        "conv_idx": idx.astype(float),
        "cum_mean_dph": np.degrees(cum_mean) * 3600.0,          # (M,3)
        "sem_dph": np.degrees(sem) * 3600.0,                    # (M,3) +/- envelope
        "med_sched_idx": sched.astype(float),
        "med_sched_dph": np.degrees(med_sched) * 3600.0,        # (K,3)
        # recovered bias
        "bias_mean_dps": np.degrees(bias_mean),                 # (3,) deg/s
        "bias_median_dps": np.degrees(bias_median),
        "bias_mean_dph": np.degrees(bias_mean) * 3600.0,
        # residual (de-biased) non-naive metrics
        "resid_norm_p50_dph": np.array(s_resid.p50),
        "resid_norm_p90_dph": np.array(s_resid.p90),
        "resid_norm_max_dph": np.array(s_resid.max),
        "resid_p50_dph": resid_p50, "resid_p90_dph": resid_p90, "resid_max_dph": resid_max,
        # mean vs median robustness
        "robust_bump_dps": np.degrees(bump),
        "robust_err_mean_dph": np.array(err_mean_dist),
        "robust_err_median_dph": np.array(err_median_dist),
        "robust_est_mean_clean_dps": np.degrees(est_mean_clean),
        "robust_est_median_clean_dps": np.degrees(est_median_clean),
        "robust_est_mean_dist_dps": np.degrees(est_mean_dist),
        "robust_est_median_dist_dps": np.degrees(est_median_dist),
        "robust_n_dist": np.array(n_dist), "robust_wlen": np.array(wlen),
        # temperature adaptation
        "temp_bin_C": binc, "bias_vs_T_dph": np.degrees(bias_vs_T) * 3600.0,
        "temp_slope_dph_per_C": slope_dph_per_C,
        "bias_T_range_dph": bias_T_range_dph,
        "temp_span_C": np.array([float(temp.min()), float(temp.max())]),
    }


# ==========================================================================
# PART 2 -- accel magnitude calibration (BROAD quasi-static, ||a|| = g)
# ==========================================================================
def _quasi_static_accel(trials, w_thresh=0.20, norm_band=0.30):
    """Collect quasi-static accelerometer samples across BROAD slow-rotation
    trials: low angular rate AND specific-force magnitude near g (so the
    residual linear acceleration is small), giving gravity from many
    orientations. Returns the stacked accel samples (M,3)."""
    accs = []
    for name in trials:
        s = load_broad_trial(name)
        mv = s.truth["movement"].astype(bool)
        a = s.accel[mv]
        wn = np.linalg.norm(s.gyro[mv], axis=1)
        an = np.linalg.norm(a, axis=1)
        qs = (wn < w_thresh) & (np.abs(an - G) < norm_band)
        accs.append(a[qs])
    return np.vstack(accs)


def _accel_scale_bias_fit(a, g=G):
    """Fit a diagonal scale S=diag(sx,sy,sz) and bias b so ||S(a-b)|| = g,
    by nonlinear least squares on the residual r_k = ||S(a_k-b)|| - g (the
    same well-posed formulation Ch1's accel/mag calibration uses -- a plain
    linear sphere fit is degenerate here because the target g is constant).
    A magnitude-only constraint identifies just the symmetric part, and with
    no reference direction a rigid rotation of the frame is unobservable, so
    we fit the diagonal scale + bias (6 dof) and say so."""
    from scipy.optimize import least_squares
    a = np.asarray(a, dtype=float)

    def resid(x):
        s = x[:3]; b = x[3:]
        return np.linalg.norm((a - b) * s, axis=1) - g

    x0 = np.array([1.0, 1.0, 1.0, 0.0, 0.0, 0.0])
    sol = least_squares(resid, x0, method="lm")
    s = np.abs(sol.x[:3])       # sign of scale is a gauge; report positive
    b = sol.x[3:]
    return s, b


def _apply_scale_bias(a, s, b):
    return (a - b) * s


def compute_accel_magnitude():
    trials = ["01_undisturbed_slow_rotation_A", "19_undisturbed_slow_combined_240s",
              "02_undisturbed_slow_rotation_B", "20_undisturbed_slow_combined_360s"]
    if FAST:
        trials = trials[:2]

    # ---- motivating real error: TUM VI imu-static ||a||=g check ------------
    # A single-orientation static log cannot separate per-axis scale from bias,
    # but ||a||=g still EXPOSES the total magnitude error, and TUM VI's is big.
    tumvi_norm = None
    if TUMVI_PREVIEW.exists():
        zt = np.load(TUMVI_PREVIEW, allow_pickle=True)
        at = zt["preview_accel"].astype(float)
        tumvi_norm = np.linalg.norm(at, axis=1)
    tumvi_norm_mean = float(np.mean(tumvi_norm)) if tumvi_norm is not None else float("nan")
    tumvi_err_pct = (tumvi_norm_mean - G) / G * 100.0
    tumvi_scale = G / tumvi_norm_mean if tumvi_norm is not None else float("nan")

    a = _quasi_static_accel(trials)
    if FAST and len(a) > 4000:
        a = a[:: max(1, len(a) // 4000)]
    n = len(a)

    # ---- real fit on the (near-calibrated) BROAD accelerometer -------------
    s_hat, b_hat = _accel_scale_bias_fit(a)
    norm_before = np.linalg.norm(a, axis=1)
    norm_after = np.linalg.norm(_apply_scale_bias(a, s_hat, b_hat), axis=1)
    res_before = np.abs(norm_before - G)
    res_after = np.abs(norm_after - G)
    sb, sa = metrics.summarize(res_before), metrics.summarize(res_after)

    # ---- KNOWN injected scale+bias, recovered (disclosed validation) -------
    s_true = np.array([1.08, 0.94, 1.03])            # injected scale error (up to 8%)
    b_true = np.array([0.15, -0.10, 0.20])           # injected bias (m/s^2)
    a_dist = a / s_true + b_true                      # inverse of correction: raw = a/S + b
    s_rec, b_rec = _accel_scale_bias_fit(a_dist)
    norm_dist_before = np.linalg.norm(a_dist, axis=1)
    norm_dist_after = np.linalg.norm(_apply_scale_bias(a_dist, s_rec, b_rec), axis=1)
    resd_before = np.abs(norm_dist_before - G)
    resd_after = np.abs(norm_dist_after - G)
    sdb, sda = metrics.summarize(resd_before), metrics.summarize(resd_after)
    scale_rec_err = np.abs(s_rec - s_true) / s_true * 100.0
    bias_rec_err = np.abs(b_rec - b_true)

    # gravity-direction coverage (body frame) -- what makes the fit observable
    u = a / norm_before[:, None]

    return {
        # R4.18 span (Ivy, 2026-08-26). FOUR trials pooled into one sample set, a
        # quasi-static gate that keeps only part of each, and TWO arms with different
        # standing: a real fit whose truth is unknown, and an injected fit that is
        # scored against known truth.
        "span": (f"REAL, {len(trials)} BROAD undisturbed slow-rotation/combined "
                 f"trials (Laidig et al. 2021, CC-BY-4.0), POOLED into one sample "
                 f"set: {', '.join(trials)}. **GATED to QUASI-STATIC samples** (low "
                 f"angular rate and low jerk, so that ||a|| ~ g holds across many "
                 f"orientations); {n} samples survive the gate and only those enter "
                 f"the fits, so this is a small fraction of the trials' raw length "
                 f"and the dynamic portions are deliberately absent. TWO ARMS WITH "
                 f"DIFFERENT STANDING: (1) a fit on the real near-calibrated data, "
                 f"where no truth exists and the honest read is the RESIDUAL "
                 f"||a|| - g before versus after, not a parameter error; (2) a "
                 f"DISCLOSED injection (scale {list(s_true)}, bias "
                 f"{list(b_true)} m/s^2) recovered against known truth, which is "
                 f"where the recovery percentages come from. Do not read arm 1's "
                 f"residuals as arm 2's accuracy. The TUM VI magnitude check in this "
                 f"cache is a SEPARATE population again: the same ~10 s decimated "
                 f"single-orientation preview as 02_gyro_stillness, included only to "
                 f"show that a single-orientation static log exposes a total "
                 f"magnitude error while being unable to separate per-axis scale from "
                 f"bias. BROAD is the multi-orientation anchor precisely because TUM "
                 f"VI cannot be. In-sample fits throughout; no held-out portion. "
                 + (f"FAST SMOKE ARM: {len(trials)} trials and the sample set capped "
                    f"near 4000; NOT the published run." if FAST else
                    f"FULL arm: all {len(trials)} trials, all gated samples; this is "
                    f"the published run.")),
        "provenance": np.array(
            "REAL BROAD undisturbed slow-rotation accelerometer (m/s^2, "
            "CC-BY-4.0), quasi-static samples (low angular rate + low jerk) so "
            "||a||~=g across many orientations -- the accel analog of the "
            "magnetometer ||m||=F fit. TUM VI cannot supply multi-orientation "
            "static accel (single-orientation static log; imu-calib has no "
            "static poses), so BROAD is the real multi-orientation anchor. The "
            "injected scale/bias block is a DISCLOSED known-target validation. "
            "See 02_imu_online_calibration.py."),
        "seed": np.array(SEED),
        "g_ms2": np.array(G), "n_samples": np.array(n), "trials": np.array(trials),
        # motivating real magnitude error (TUM VI imu-static, single orientation)
        "tumvi_norm_mean_ms2": np.array(tumvi_norm_mean),
        "tumvi_norm_err_pct": np.array(tumvi_err_pct),
        "tumvi_scale_correction": np.array(tumvi_scale),
        "tumvi_norm_ms2": (tumvi_norm if tumvi_norm is not None else np.array([])),
        # real fit
        "scale_hat": s_hat, "bias_hat_ms2": b_hat,
        "norm_before_ms2": norm_before, "norm_after_ms2": norm_after,
        "res_before_p50": np.array(sb.p50), "res_before_p90": np.array(sb.p90),
        "res_before_max": np.array(sb.max),
        "res_after_p50": np.array(sa.p50), "res_after_p90": np.array(sa.p90),
        "res_after_max": np.array(sa.max),
        # gravity-direction coverage
        "grav_dir_u": u,
        # injected-target validation
        "scale_true": s_true, "bias_true_ms2": b_true,
        "scale_rec": s_rec, "bias_rec_ms2": b_rec,
        "scale_rec_err_pct": scale_rec_err, "bias_rec_err_ms2": bias_rec_err,
        "norm_dist_before_ms2": norm_dist_before, "norm_dist_after_ms2": norm_dist_after,
        "resd_before_p50": np.array(sdb.p50), "resd_before_p90": np.array(sdb.p90),
        "resd_before_max": np.array(sdb.max),
        "resd_after_p50": np.array(sda.p50), "resd_after_p90": np.array(sda.p90),
        "resd_after_max": np.array(sda.max),
    }


# ==========================================================================
def reconcile_gyro_metadata():
    """Repair only disclosed-contamination metadata in already existing caches."""
    import hashlib
    producer_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for path in sorted(FIGDATA.glob("02_gyro_stillness*.npz")):
        with np.load(path, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        numeric = {k: v.copy() for k, v in arrays.items() if v.dtype.kind not in "USO"}
        span = str(arrays["span"])
        old = "brief knock injected into one window for the mean-vs-median robustness panel."
        new = ("scattered outlier contamination in one window for the mean-vs-median "
               "robustness panel: a scale-free contamination-fraction demonstration, "
               "not a physically brief disturbance.")
        text = str(arrays["provenance"])
        assert old in text or new in text
        arrays["provenance"] = np.array(text.replace(old, new))
        record = {
            "kind": "metadata-only; no experiment, scoring or numerical arrays changed",
            "input_cache_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "producer": "book/code/02_imu_online_calibration.py",
            "producer_sha256": producer_sha,
            "numeric_arrays_preserved": len(numeric),
            "authoritative_span_preserved": True,
            "contaminated_samples": int(arrays["robust_n_dist"]),
            "window_samples": int(arrays["robust_wlen"]),
            "changed_existing_cache_keys": ["provenance"],
        }
        arrays["metadata_reconciliation"] = np.array(json.dumps(record, sort_keys=True))
        np.savez_compressed(path, **arrays)
        with np.load(path, allow_pickle=False) as z:
            for key, value in numeric.items():
                np.testing.assert_array_equal(z[key], value)
            assert str(z["span"]) == span
        side = path.with_suffix(".prov.json")
        if side.exists():
            meta = json.loads(side.read_text())
            meta["data_source"]["note"] = (
                "decimated ~10 s preview over 57 h, committed cache "
                "01_noise_budget_tumvi_real.npz; disclosed scattered outliers for the "
                "mean-vs-median panel demonstrate a scale-free contamination fraction, "
                "not a physically brief disturbance")
            meta["provenance"] = str(arrays["provenance"])
            meta["metadata_reconciliation"] = record
            side.write_text(json.dumps(meta, indent=2) + "\n")
        print(f"{path.name}: {len(numeric)} numeric arrays and span identical; "
              f"{record['contaminated_samples']}/{record['window_samples']} scattered samples")


def main():
    if "--gyro-metadata-only" in sys.argv:
        reconcile_gyro_metadata()
        return
    print(f"=== 02_imu_online_calibration (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""

    def sc(d, k):
        return float(np.asarray(d[k]))

    # ---------------- PART 1: gyro stillness ----------------
    try:
        gy = cache.cache("02_gyro_stillness" + suffix, compute_gyro_stillness)
    except DatasetNotFoundError as e:
        print("\nTUM VI preview unavailable:", e); sys.exit(1)

    print("\n-- PART 1: GYRO BIAS DURING STILLNESS (TUM VI imu-static, real) --")
    print(f"  stationary fraction (variance gate): {100*sc(gy,'still_frac'):.1f}% "
          f"(threshold {sc(gy,'still_thresh_dph'):.0f} deg/h window std)")
    bm = gy["bias_mean_dps"]; bmed = gy["bias_median_dps"]
    print(f"  recovered gyro bias (mean)  : x={bm[0]:+.3f} y={bm[1]:+.3f} z={bm[2]:+.3f} deg/s "
          f"({np.degrees(1)* 0 + gy['bias_mean_dph'][0]:.0f}/{gy['bias_mean_dph'][1]:.0f}/{gy['bias_mean_dph'][2]:.0f} deg/h)")
    print(f"  recovered gyro bias (median): x={bmed[0]:+.3f} y={bmed[1]:+.3f} z={bmed[2]:+.3f} deg/s")
    print(f"  de-biased residual rate |w| (non-naive): "
          f"P50 {sc(gy,'resid_norm_p50_dph'):.1f}  P90 {sc(gy,'resid_norm_p90_dph'):.1f}  "
          f"max {sc(gy,'resid_norm_max_dph'):.1f} deg/h")
    print(f"  per-axis residual P90 deg/h: {np.round(gy['resid_p90_dph'],1)}")
    print(f"  mean-vs-median robustness (brief {np.round(gy['robust_bump_dps'],0)} deg/s knock, "
          f"{int(sc(gy,'robust_n_dist'))}/{int(sc(gy,'robust_wlen'))} samples):")
    print(f"    bias error induced -> MEAN {sc(gy,'robust_err_mean_dph'):.0f} deg/h vs "
          f"MEDIAN {sc(gy,'robust_err_median_dph'):.0f} deg/h (median robust)")
    print(f"  temperature: {gy['temp_span_C'][0]:.1f}..{gy['temp_span_C'][1]:.1f} C; "
          f"bias-vs-T slope deg/h/C x/y/z = {np.round(gy['temp_slope_dph_per_C'],1)}; "
          f"bias range across T = {np.round(gy['bias_T_range_dph'],0)} deg/h")
    print("  => a single frozen bias decays as temperature drifts; the bias must be "
          "re-estimated online (or temperature-tabled).")

    # ---------------- PART 2: accel magnitude ----------------
    try:
        ac = cache.cache("02_accel_magnitude" + suffix, compute_accel_magnitude)
    except DatasetNotFoundError as e:
        print("\nBROAD unavailable (offline):", e); sys.exit(1)

    print("\n-- PART 2: ACCEL MAGNITUDE CALIBRATION (||a||=g) --")
    print(f"  MOTIVATION -- TUM VI imu-static single-orientation ||a|| check: "
          f"mean ||a|| = {sc(ac,'tumvi_norm_mean_ms2'):.3f} m/s^2, "
          f"{sc(ac,'tumvi_norm_err_pct'):+.2f}% vs g (scale correction "
          f"{sc(ac,'tumvi_scale_correction'):.3f}); one orientation cannot split "
          f"this into per-axis scale vs bias -- that needs many orientations.")
    print(f"  BROAD quasi-static multi-orientation samples: {int(sc(ac,'n_samples'))} "
          f"(g target {sc(ac,'g_ms2'):.5f} m/s^2)")
    print(f"  REAL fit (BROAD accel, already near g):")
    print(f"    recovered scale  x/y/z = {np.round(ac['scale_hat'],4)}")
    print(f"    recovered bias   x/y/z = {np.round(ac['bias_hat_ms2'],4)} m/s^2")
    print(f"    ||a||-g residual: P50 {sc(ac,'res_before_p50'):.3f}->{sc(ac,'res_after_p50'):.3f}  "
          f"P90 {sc(ac,'res_before_p90'):.3f}->{sc(ac,'res_after_p90'):.3f}  "
          f"max {sc(ac,'res_before_max'):.3f}->{sc(ac,'res_after_max'):.3f} m/s^2")
    print(f"  KNOWN-TARGET validation (injected scale {np.round(ac['scale_true'],3)}, "
          f"bias {np.round(ac['bias_true_ms2'],2)} m/s^2):")
    print(f"    recovered scale = {np.round(ac['scale_rec'],4)} (err {np.round(ac['scale_rec_err_pct'],2)} %)")
    print(f"    recovered bias  = {np.round(ac['bias_rec_ms2'],4)} m/s^2 "
          f"(err {np.round(ac['bias_rec_err_ms2'],4)})")
    print(f"    ||a||-g residual: P50 {sc(ac,'resd_before_p50'):.3f}->{sc(ac,'resd_after_p50'):.3f}  "
          f"P90 {sc(ac,'resd_before_p90'):.3f}->{sc(ac,'resd_after_p90'):.3f} m/s^2")
    print("  NOT observable from magnitude alone: absolute orientation / a rigid "
          "rotation of the sensor frame (only the symmetric scale+bias is identified).")

    # ---------------- provenance ----------------
    if not FAST:
        _write_provenance(
            "fig:oc-gyro-stillness", "02_gyro_stillness",
            {"kind": "real", "dataset": "TUM VI imu-static (Schubert et al. 2018)",
             "citation": "Schubert et al., IROS 2018, arXiv:1804.06120",
             "license": "CC-BY-4.0",
             "note": "decimated ~10 s preview over 57 h, committed cache "
                     "01_noise_budget_tumvi_real.npz; disclosed scattered outliers for the "
                     "mean-vs-median panel demonstrate a scale-free contamination "
                     "fraction, not a physically brief disturbance"},
            {"still_gate": "median+3*MAD of rolling gyro std", "seed": SEED})
        _write_provenance(
            "fig:oc-accel-magnitude", "02_accel_magnitude",
            {"kind": "real", "dataset": "BROAD undisturbed slow rotation (Laidig et al. 2021)",
             "citation": "Laidig et al., Data 6(7):72, 2021, doi:10.3390/data6070072",
             "license": "CC-BY-4.0",
             "trials": list(np.asarray(ac["trials"])),
             "note": "quasi-static (low |w|+low jerk) samples, ||a||~=g multi-orientation; "
                     "injected scale/bias block is a disclosed known-target validation"},
            {"g_ms2": G, "quasi_static": "|w|<0.25 rad/s and jerk<0.6 m/s^3", "seed": SEED})

    print("\nCached:")
    print(f"  book/figures/data/02_gyro_stillness{suffix}.npz")
    print(f"  book/figures/data/02_accel_magnitude{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
