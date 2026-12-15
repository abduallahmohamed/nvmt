#!/usr/bin/env python3
"""Ch1 sec:imu-worked-assessment -- from a raw static log to a noise budget.

Fills book/chapters/01-imu-eye-view.tex `tab:noise-budget` and the cached
data behind `fig:allan-deviation` / `fig:gyro-drift` (see the CODE-REQUEST
comment near \\label{code:noise-budget}).

Two data sources, per the chapter's own division of labor:

  PRIMARY (teaching anchor) -- a synthetic IMU generator (book/code/sim/)
    with INJECTED ground truth (bias, ARW/VRW, bias instability, RRW), fixed
    seed. Because the truth is known, this is the only way to *validate* the
    Allan-variance read-off: we show recovered matches injected.

  REAL ANCHOR (cross-check) -- TUM VI `imu-static` (Schubert et al. 2018,
    CC BY 4.0), a long real stationary log recorded by the dataset's authors
    specifically for Allan-variance / noise-density estimation. The heavy
    (57.2-hour) Allan analysis was already run once by simulation-expert and
    cached to book/figures/data/01_noise_budget_tumvi_real.npz (small, derived,
    committed) -- this script loads that cache rather than requiring a fresh
    multi-GB download. We compare the recovered numbers against the TUM VI
    AUTHORS' OWN published Allan-derived reference (sim/configs/
    tumvi_imu_calib_reference.yaml, copied from their dso/imu_config.yaml) --
    a real-vs-real, independent-pipeline cross-check.

Run:
    python3 book/code/01_noise_budget.py
    NVMT_FAST=1 python3 book/code/01_noise_budget.py   # short smoke-test mode

Outputs:
    book/figures/data/01_noise_budget_synthetic.npz   (Allan curves + fit, one seed)
    book/figures/data/01_gyro_drift.npz                (synthetic naive-integration drift)
    book/figures/data/01_gyro_drift_tumvi_real.npz     (real naive-integration drift, if
                                                         computed at least once -- see below)
    book/figures/data/01_noise_budget_table.csv        (tab:noise-budget, Injected+Recovered)
    book/figures/data/01_noise_budget_real_vs_reference.csv
"""
import csv
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # allow `python3 book/code/01_noise_budget.py` with no install

from sim import units, allan, config, cache, metrics  # noqa: E402
from sim import scenarios  # noqa: E402
from sim.real_data_prep import median_terms  # noqa: E402
from sim.loaders.tumvi import load_tumvi_imu_static  # noqa: E402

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
# 1. PRIMARY: synthetic injected-truth Allan-variance validation
# --------------------------------------------------------------------------
def run_synthetic(seed_override=None):
    params = config.imu_params_from_yaml("noise_budget.yaml")
    cfg = config.load_yaml("noise_budget.yaml")
    seed = seed_override if seed_override is not None else int(cfg["seed"])

    fs_hz = 100.0
    duration_s = 900.0 if FAST else 6 * 3600.0  # 15 min (fast) vs 6 h (full)

    def compute():
        sample = scenarios.static_log(params, duration_s, fs_hz, seed=seed)
        out = {"fs_hz": fs_hz, "duration_s": duration_s, "seed": seed}
        for axis in range(3):
            tau_g, sA_g = allan.overlapping_allan_deviation(sample.gyro[:, axis], 1.0 / fs_hz, n_taus=120)
            tau_a, sA_a = allan.overlapping_allan_deviation(sample.accel[:, axis], 1.0 / fs_hz, n_taus=120)
            gt = allan.gyro_terms_from_allan(tau_g, sA_g)
            at = allan.accel_terms_from_allan(tau_a, sA_a)
            out[f"gyro_tau_axis{axis}"] = tau_g
            out[f"gyro_sigmaA_axis{axis}"] = sA_g
            out[f"accel_tau_axis{axis}"] = tau_a
            out[f"accel_sigmaA_axis{axis}"] = sA_a
            out[f"gyro_ARW_deg_sqrth_axis{axis}"] = gt["ARW_deg_sqrth"]
            out[f"gyro_BI_deg_h_axis{axis}"] = gt["bias_instability_deg_h"]
            out[f"gyro_RRW_deg_h_sqrth_axis{axis}"] = gt["RRW_deg_h_sqrth"] or np.nan
            out[f"accel_VRW_ms_sqrth_axis{axis}"] = at["VRW_ms_sqrth"]
            out[f"accel_BI_ug_axis{axis}"] = at["bias_instability_ug"]
            out[f"accel_RRW_ms2_sqrth_axis{axis}"] = at["RRW_ms2_sqrth"] or np.nan
        # static-bias calibration + gravity-vector sanity check (sec:imu-calibration
        # Step 2): true rate is 0 and true specific force is [0,0,g] throughout.
        out["gyro_turnon_bias_measured_dph"] = units.radps_to_dph(sample.gyro.mean(axis=0))
        out["accel_gravity_residual_ug"] = units.ms2_to_ug(
            sample.accel.mean(axis=0) - np.array([0.0, 0.0, units.G0]))
        # R4.18 span (Ivy, 2026-08-26). The FAST warning here is not boilerplate: an
        # Allan curve's long-tau end is bounded by RECORD LENGTH, so bias instability
        # and RRW read off a 15 min smoke run are a different quantity from the same
        # names read off 6 h. That is the one substitution this cache must not permit.
        out["span"] = (
            f"SYNTHETIC single stationary log, ONE seed ({seed}), "
            f"{duration_s:.0f} s at {fs_hz:.0f} Hz "
            f"({int(duration_s * fs_hz)} samples), ALL THREE AXES analysed "
            f"separately and never pooled. True rate is zero and true specific force "
            f"is a constant [0, 0, g] for the whole record, so nothing is gated, "
            f"trimmed or outlier-rejected and every sample enters both the Allan "
            f"curves and the bias/gravity means. Overlapping Allan deviation, 120 "
            f"tau points per axis; the noise terms are READ OFF that curve "
            f"(ARW at tau = 1 s, bias instability at the minimum, RRW from the "
            f"long-tau slope), and the whole point of the synthetic arm is that "
            f"injected truth is known, so these are recovery checks rather than "
            f"characterizations of a part. "
            + (f"**FAST SMOKE ARM, NOT COMPARABLE: {duration_s:.0f} s cannot support "
               f"the long-tau end of an Allan curve, so bias instability and RRW "
               f"from this arm are not the same quantity as the published ones and "
               f"must never be quoted beside them.**" if FAST else
               f"FULL arm: {duration_s / 3600.0:.0f} h, which is what the published "
               f"long-tau terms rest on."))
        return out

    cache_name = "01_noise_budget_synthetic" + ("_fast" if FAST else "")
    result = cache.cache(cache_name, compute)
    return params, result


def gyro_drift_synthetic(params, seed, fs_hz=100.0, duration_s=None):
    """Naive-integration heading drift on a stationary synthetic log
    (fig:gyro-drift): true rate is 0, so any heading is pure error."""
    duration_s = duration_s if duration_s is not None else (120.0 if FAST else 600.0)

    def compute():
        sample = scenarios.static_log(params, duration_s, fs_hz, seed=seed + 100)
        dt = 1.0 / fs_hz
        axis = int(np.argmax(np.abs(params.gyro.bias)))  # most-biased axis, most legible plot
        heading_deg = np.degrees(np.cumsum(sample.gyro[:, axis]) * dt)
        t = sample.t
        bias_dps = np.degrees(params.gyro.bias[axis])
        bias_trend_deg = bias_dps * t
        arw_dps_sqrth = units.noise_density_to_random_walk(units.radps_to_dps(params.gyro.noise_density[axis]))
        arw_envelope_deg = arw_dps_sqrth / 60.0 * np.sqrt(t)  # deg/sqrt(h) -> deg/sqrt(s) * sqrt(t[s])
        # decimate to ~500 points for caching (STYLEGUIDE: cache derived data, not
        # a full-rate re-hosting of the raw series); the drift is a smooth curve,
        # no information lost for the figure at this decimation.
        step = max(len(t) // 500, 1)
        return {"t_s": t[::step], "heading_error_deg": heading_deg[::step],
                "bias_trend_deg": bias_trend_deg[::step], "arw_envelope_deg": arw_envelope_deg[::step],
                "axis": axis, "source": "synthetic (sim.scenarios.static_log, injected truth)", "seed": seed + 100,
                # R4.18 span (Ivy, 2026-08-26). Two facts a reader needs and cannot
                # infer: this is a DIFFERENT record from the noise-budget log (seed
                # +100, not the budget seed), and it is ONE axis, chosen by which
                # injected bias is largest, not an average over the triad.
                "span": (
                    f"SYNTHETIC stationary log, a SEPARATE record from "
                    f"01_noise_budget_synthetic despite the shared config: seed "
                    f"{seed + 100}, {duration_s:.0f} s at {fs_hz:.0f} Hz. True rate "
                    f"is zero throughout, so the whole plotted heading is error by "
                    f"construction and no part of it is signal. **ONE AXIS ONLY, "
                    f"index {axis}, selected as the axis with the LARGEST injected "
                    f"bias** (the most legible case, not the typical one and not a "
                    f"triad average). The bias trend and the ARW envelope are drawn "
                    f"from INJECTED truth, not fitted to the series, so agreement "
                    f"between them and the walk is a validation and not a fit. "
                    f"Stored series are decimated 1-in-{step} to about 500 points "
                    f"for drawing; the curve is smooth, but any statistic recomputed "
                    f"from the stored arrays is a statistic of the decimated series. "
                    + ("FAST SMOKE ARM: 120 s, too short for the bias trend to "
                       "dominate the ARW walk, which is the figure's whole point; "
                       "NOT the published run." if FAST else
                       "FULL arm: 600 s; this is the published run."))}

    return cache.cache("01_gyro_drift" + ("_fast" if FAST else ""), compute)


# --------------------------------------------------------------------------
# 2. REAL ANCHOR: TUM VI imu-static cross-check against the authors' own numbers
# --------------------------------------------------------------------------
def real_vs_reference():
    """Load the already-cached real TUM VI Allan analysis (computed once by
    simulation-expert from the real 57.2h imu-static log, see
    sim.real_data_prep.prepare_tumvi_static_allan) and compare its
    median-of-3-axes terms against the TUM VI authors' own published
    Allan-derived reference numbers."""
    real = cache.cache("01_noise_budget_tumvi_real", _raise_missing_real)
    med = median_terms(real)

    ref = config.load_yaml("tumvi_imu_calib_reference.yaml")["raw"]
    ref_gyro_arw = units.noise_density_to_random_walk(units.radps_to_dps(ref["gyroscope_noise_density"]))
    ref_gyro_rrw = units.radps_to_dph(ref["gyroscope_random_walk"] * units.SQRT_S_PER_SQRT_H)
    ref_accel_vrw = units.noise_density_to_random_walk(ref["accelerometer_noise_density"])
    ref_accel_rrw = ref["accelerometer_random_walk"] * units.SQRT_S_PER_SQRT_H

    rows = [
        ("Gyro ARW (deg/sqrt(h))", med["gyro_ARW_deg_sqrth"], ref_gyro_arw),
        ("Gyro RRW (deg/h/sqrt(h))", med["gyro_RRW_deg_h_sqrth"], ref_gyro_rrw),
        ("Accel VRW ((m/s)/sqrt(h))", med["accel_VRW_ms_sqrth"], ref_accel_vrw),
        ("Accel RRW ((m/s^2)/sqrt(h))", med["accel_RRW_ms2_sqrth"], ref_accel_rrw),
    ]
    return real, med, rows


def _raise_missing_real():
    """Only invoked if the committed real-data cache is ever missing (e.g. a
    fresh clone that skipped the repo's committed data cache); tells the user
    exactly how simulation-expert produced it, rather than fabricating one."""
    raise FileNotFoundError(
        "book/figures/data/01_noise_budget_tumvi_real.npz is missing. Regenerate it with:\n"
        "  from sim.real_data_prep import prepare_tumvi_static_allan\n"
        "  prepare_tumvi_static_allan('<path-to-dataset-calib-imu-static2.npy>')\n"
        "(fetch instructions: book/code/sim/loaders/tumvi.py STATIC_INSTRUCTIONS; CC BY 4.0)"
    )


def gyro_drift_real(npy_path=None):
    """REAL naive-integration heading drift (fig:gyro-drift real anchor),
    computed from the real TUM VI imu-static log. Cached once (small, ~1.5MB
    derived array) so this never needs the 2.6GB+ raw file again. If the raw
    file isn't available locally and the cache doesn't exist yet, this is
    skipped (not fabricated) -- see README for how to regenerate."""
    cache_name = "01_gyro_drift_tumvi_real"
    npz_path = FIGDATA / f"{cache_name}.npz"
    if npz_path.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        return cache.cache(cache_name, lambda: None)

    npy_path = npy_path or os.environ.get("TUMVI_STATIC_NPY")
    if not npy_path or not Path(npy_path).exists():
        print("  [skip] real TUM VI gyro-drift: no local imu-static.npy found "
              "(set TUMVI_STATIC_NPY to compute+cache it once; see sim/loaders/tumvi.py)")
        return None

    def compute():
        duration_s = 1800.0  # 30 min real static data is plenty to show the bias/ARW crossover
        n = int(duration_s * 199.36)
        sample = load_tumvi_imu_static(npy_path, max_samples=n)
        dt = 1.0 / sample.fs_hz
        # bias per-axis from the FIRST 60s (a realistic boot-time static cal), then
        # integrate the REMAINDER to see how the true (uncalibrated-thereafter) drift looks
        n_cal = int(60.0 * sample.fs_hz)
        b_hat = sample.gyro[:n_cal].mean(axis=0)
        gyro_corrected = sample.gyro[n_cal:] - b_hat
        axis = int(np.argmax(np.abs(b_hat)))
        t = sample.t[n_cal:] - sample.t[n_cal]
        heading_deg = np.degrees(np.cumsum(gyro_corrected[:, axis]) * dt)
        # residual bias after the boot-time cal (the bias-instability wander) sets the
        # linear trend; fit it directly from the corrected series (real data, no injected truth)
        lin_fit = np.polyfit(t, heading_deg, 1)
        step = max(len(t) // 500, 1)  # decimate for caching, see gyro_drift_synthetic
        return {"t_s": t[::step], "heading_error_deg": heading_deg[::step],
                "bias_trend_deg": (lin_fit[0] * t)[::step],
                "residual_bias_dps": lin_fit[0], "axis": axis, "boot_cal_s": 60.0,
                "source": "TUM VI imu-static (Schubert et al. 2018), CC BY 4.0", "cite_key": "schubert2018tumvi",
                # R4.18 span (Ivy, 2026-08-26). The 60 s calibration window is INSIDE
                # the record and is EXCLUDED from the integration, so the plotted span
                # is shorter than the loaded one. And unlike its synthetic twin, the
                # trend here is FITTED, because real data has no injected truth.
                "span": (
                    f"REAL, TUM VI imu-static (Schubert et al. 2018, CC BY 4.0). The "
                    f"FIRST {duration_s:.0f} s of the static log are loaded at "
                    f"~199.36 Hz ({n} samples), and they are used in two disjoint "
                    f"ways: the first {60.0:.0f} s serve as a boot-time static "
                    f"calibration and supply the per-axis bias, and ONLY THE "
                    f"REMAINDER is integrated, so the plotted record is about "
                    f"{duration_s - 60.0:.0f} s and the calibration window appears "
                    f"nowhere in the drift curve. **ONE AXIS ONLY, index {axis}, the "
                    f"one with the largest estimated bias.** This is a 30 min window "
                    f"of a 57 h log, not the whole log, chosen to show the "
                    f"bias-versus-ARW crossover. Unlike the synthetic twin, the "
                    f"bias trend is FITTED to the corrected series (there is no "
                    f"injected truth on real data), so the trend agreeing with the "
                    f"walk is not independent evidence. Stored series decimated "
                    f"1-in-{step} to about 500 points. Not affected by NVMT_FAST: "
                    f"real data, single arm.")}

    return cache.cache(cache_name, compute)


# --------------------------------------------------------------------------
# 3. assemble tab:noise-budget + CSV
# --------------------------------------------------------------------------
def build_table_rows(params, synth):
    def med(prefix, conv=lambda x: x):
        return float(np.median([conv(synth[f"{prefix}_axis{a}"]) for a in range(3)]))

    injected = {
        "gyro_arw": float(np.median(units.noise_density_to_random_walk(units.radps_to_dps(params.gyro.noise_density)))),
        "gyro_bi": float(np.median(units.radps_to_dph(params.gyro.bias_instability))),
        "gyro_bias": float(np.median(np.abs(units.radps_to_dph(params.gyro.bias)))),
        "accel_vrw": float(np.median(units.noise_density_to_random_walk(units.ms2_to_ug(params.accel.noise_density)) / 1e6 * units.G0)),
        "accel_bi": float(np.median(units.ms2_to_ug(params.accel.bias_instability))),
        "accel_bias": float(np.median(np.abs(units.ms2_to_ug(params.accel.bias)))),
    }
    # accel VRW injected in (m/s)/sqrt(h): noise density is native m/s^2/sqrt(Hz) already
    injected["accel_vrw"] = float(np.median(units.noise_density_to_random_walk(params.accel.noise_density)))

    # accel turn-on bias: this log is a SINGLE static pose (true f = [0,0,g]
    # throughout), so -- exactly as sec:imu-worked-assessment Step 2 says --
    # "whatever residual remains after removing the known gravity direction is
    # the accelerometer turn-on bias PLUS a tilt error": with non-zero
    # misalignment (config injects ~0.3-0.6 mrad off-diagonal terms), gravity
    # leaks through M_a into the residual at a magnitude (mrad * g) that can
    # exceed the pure bias itself. This is NOT a bug -- it is the physical
    # reason \\cref{sec:accel-manual-cal} exists: only six-position (or full
    # multi-position LM, book/code/01_accel_calibration.py) separates bias
    # from misalignment cleanly. Gyro has no such confound here because the
    # true rate is exactly zero, so nothing can leak through M_g.
    grav_res_ug = synth["accel_gravity_residual_ug"]

    recovered = {
        "gyro_arw": med("gyro_ARW_deg_sqrth"),
        "gyro_bi": med("gyro_BI_deg_h"),
        "gyro_bias": float(np.median(np.abs(synth["gyro_turnon_bias_measured_dph"]))),
        "accel_vrw": med("accel_VRW_ms_sqrth"),
        "accel_bi": med("accel_BI_ug"),
        "accel_bias": float(np.median(np.abs(grav_res_ug))),
    }

    rows = [
        ("Gyro ARW", "ARW", injected["gyro_arw"], recovered["gyro_arw"], "deg/sqrt(h)", "Allan read-off at tau=1s"),
        ("Gyro bias instability", "--", injected["gyro_bi"], recovered["gyro_bi"], "deg/h", "Allan floor (GM-approx, loose tol.)"),
        ("Gyro turn-on bias", "b_g", injected["gyro_bias"], recovered["gyro_bias"], "deg/h", "static mean (clean: true rate=0)"),
        ("Accel VRW", "VRW", injected["accel_vrw"], recovered["accel_vrw"], "(m/s)/sqrt(h)", "Allan read-off at tau=1s"),
        ("Accel bias instability", "--", injected["accel_bi"], recovered["accel_bi"], "ug", "Allan floor (GM-approx, loose tol.)"),
        ("Accel turn-on bias", "b_a", injected["accel_bias"], recovered["accel_bias"], "ug",
         "single-pose residual = bias+misalignment leakage; see 01_accel_calibration for clean separation"),
    ]
    return rows


def main():
    print(f"=== 01_noise_budget (FAST={FAST}) ===")
    params, synth = run_synthetic()
    rows = build_table_rows(params, synth)

    print("\n-- tab:noise-budget (synthetic, injected vs recovered) --")
    csv_path = FIGDATA / cache.csv_name("01_noise_budget_table.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["term", "symbol", "injected", "recovered", "units", "rel_err_pct", "note"])
        for term, sym, inj, rec, unit, note in rows:
            rel_err = abs(rec - inj) / abs(inj) * 100.0 if inj != 0 else float("nan")
            print(f"  {term:24s} injected={inj:10.4f}  recovered={rec:10.4f}  {unit:16s} rel_err={rel_err:5.1f}%  ({note})")
            w.writerow([term, sym, inj, rec, unit, rel_err, note])
    print(f"  wrote {csv_path}")

    # per-axis P50/P90 (non-naive metrics) on the |recovered-injected| relative
    # error across the 6 terms x whatever axis spread is available
    rel_errs = np.array([abs(r[3] - r[2]) / abs(r[2]) for r in rows if r[2] != 0])
    s = metrics.summarize(rel_errs)
    print(f"\n  recovered-vs-injected relative error summary: "
          f"P50={s.p50*100:.1f}% P90={s.p90*100:.1f}% mean={s.mean*100:.1f}% max={s.max*100:.1f}%")

    print("\n-- real TUM VI imu-static vs authors' own published reference --")
    real, med, real_rows = real_vs_reference()
    print(f"  ({real['hours']:.1f} real hours @ {real['fs_hz']:.2f} Hz, {real['source']})")
    csv_path2 = FIGDATA / cache.csv_name("01_noise_budget_real_vs_reference.csv")
    with open(csv_path2, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["term", "our_real_measurement", "tumvi_published_reference", "rel_err_pct"])
        for term, ours, ref in real_rows:
            rel_err = abs(ours - ref) / abs(ref) * 100.0
            print(f"  {term:28s} ours={ours:10.4f}  tumvi_ref={ref:10.4f}  rel_err={rel_err:5.1f}%")
            w.writerow([term, ours, ref, rel_err])
    print(f"  wrote {csv_path2}")

    print("\n-- fig:gyro-drift data --")
    seed = int(config.load_yaml("noise_budget.yaml")["seed"])
    drift_synth = gyro_drift_synthetic(params, seed)
    print(f"  synthetic: axis={drift_synth['axis']}, "
          f"final heading error={drift_synth['heading_error_deg'][-1]:.2f} deg "
          f"over {drift_synth['t_s'][-1]:.0f} s")
    drift_real = gyro_drift_real()
    if drift_real is not None:
        residual_bias_dph = drift_real['residual_bias_dps'] * 3600.0
        print(f"  real (TUM VI): axis={drift_real['axis']}, residual bias after 60s boot-cal = "
              f"{residual_bias_dph:.4f} deg/h, "
              f"final heading error over {drift_real['t_s'][-1]:.0f}s = {drift_real['heading_error_deg'][-1]:.3f} deg")

    print("\nDone. No noise number above was typed by hand.")


if __name__ == "__main__":
    main()
