#!/usr/bin/env python3
"""Ch1 fig:bias-vs-temp (accel) + fig:gyro-bias-temp (gyro): per-axis bias
vs. die temperature over a full HEATING + COOLING chamber cycle, showing the
HYSTERESIS LOOP the two figures now mandate (standing preference: TCO plots
always show both legs + the loop, never a single monotonic curve).

DATA: SYNTHETIC (documented model, NOT measured). No commercial-safe real
thermal-CYCLE IMU dataset with downloadable raw numbers exists (exhaustive
search: agent-system/memory/simulation-expert.md, 2026-07-05 follow-up 3).
This reuses the SAME documented hysteresis engine as the case study
(scenarios.chamber_cycle_curve + imu_model's die-lag/tanh(dT/dt) loop), so
NOTHING new is modeled here. Every figure/caption built from these caches
MUST disclose "synthetic" (imu-mems-expert already did in both captions).

REPRESENTATIVE SENSOR = the CONSUMER grade
(sim/configs/thermal_hysteresis_consumer.yaml), because both chapter figures
sit next to fieldnotes quoting the consumer-part (BMI270) datasheet TCO the
config reuses UNCHANGED: accel TCO +/-0.25 mg/K and gyro TCO_G 0.015 dps/K,
both already \\cite{bosch2026bmi270}. The magnitudes here are therefore
grounded in the already-set, already-cited config numbers -- no new datasheet
claim. (The two-grade CONTRAST lives in the separate fig:case-study-thermal /
01_case_study_thermal_loop.npz; these two figures show ONE grade's TCO in
isolation, per the chapter's own note, so that cache is NOT reused here.)

Emits TWO single-sensor, per-axis (x/y/z) caches, each with the heating leg,
the cooling leg, the fitted mean-TCO line, and the loop width:
  - 01_bias_temp_hysteresis_accel.npz  -> fig:bias-vs-temp
  - 01_bias_temp_hysteresis_gyro.npz   -> fig:gyro-bias-temp
The accel cache also carries a warm-up-transient inset (first ~5 min after
power-on); the gyro cache also carries the deterministic scale-factor-error
(ppm) vs. temperature line (a static log cannot observe gyro scale directly,
so that trace is the injected scale_tco, reported honestly as such).

Run:
    python3 book/code/01_bias_temp_hysteresis.py
    NVMT_FAST=1 python3 book/code/01_bias_temp_hysteresis.py
"""
import os
import sys
from pathlib import Path

import numpy as np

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

CONFIG = "thermal_hysteresis_consumer.yaml"

# Chamber profile: one full heat-then-cool round trip. Full-mode values match
# the case study (sim.selftest.test_thermal_hysteresis / 01_case_study_thermal)
# EXACTLY -- same T range, ramp, dwell, sample rate -- so the loop width these
# figures show is the same physically-realistic dT/dt the case study validated.
T_LO_C, T_HI_C = -10.0, 60.0
T_REF_C = 25.0
RAMP_S = 60.0 if FAST else 1800.0
DWELL_S = 10.0 if FAST else 300.0
FS_HZ = 2.0
DURATION_S = DWELL_S + 2.0 * (RAMP_S + DWELL_S)  # 1 heat leg + 1 cool leg + 3 dwells
N_BINS = 10 if FAST else 30


def _load_params():
    """Load the consumer config, then zero ONLY the modeled `bias_tco_nonlin`
    (TCO curvature) term on both triads. That field is a non-datasheet modeling
    choice added for the case study's "the loop widens toward the chamber
    extremes" long-tail story (fig:case-study-thermal); over this figure's full
    +/-35 K range it dominates the linear TCO and bends the bias-vs-T curve into
    a parabola, which is not the picture these two figures want. Ivy's spec is a
    predominantly LINEAR TCO with a hysteresis loop about it ("a fitted mean-TCO
    line for the linear coefficient"), so the isolation figures keep the CITED
    linear TCO (BMI270 accel +/-0.25 mg/K, gyro TCO_G 0.015 dps/K) and the
    hysteresis loop (die-lag + tanh(dT/dt), which is what separates the heating
    and cooling legs) but drop the curvature. Every cited number is unchanged;
    only a modeled, non-cited curvature field is set to zero here."""
    params = config.imu_params_from_yaml(CONFIG)
    params.accel.bias_tco_nonlin = np.zeros(3)
    params.gyro.bias_tco_nonlin = np.zeros(3)
    return params, int(config.load_yaml(CONFIG)["seed"])


def _chamber_T_curve(t):
    return scenarios.chamber_cycle_curve(
        t, T_lo_C=T_LO_C, T_hi_C=T_HI_C, ramp_s=RAMP_S, dwell_s=DWELL_S,
        n_cycles=1, start_direction="heat")


def _bin_by_leg(values, T, mask, edges):
    """Per-bin mean of `values` (n,3) over samples where `mask` is True (a
    heating- or cooling-leg selector). A bin with no samples on this leg stays
    NaN (not interpolated) so a figure shows a break, never a fabricated point.
    """
    n_bins = len(edges) - 1
    out = np.full((n_bins, values.shape[1]), np.nan)
    for i in range(n_bins):
        m = mask & (T >= edges[i]) & (T < edges[i + 1])
        if m.any():
            out[i, :] = values[m].mean(axis=0)
    return out


def _fit_mean_tco(centers, heat, cool):
    """Fit a straight mean-TCO line per axis to the combined heating+cooling
    binned means (the loop's centerline). Returns (slope, intercept), each (3,).
    Bins where a leg is NaN are dropped from that axis's fit."""
    slope = np.zeros(3)
    intercept = np.zeros(3)
    for k in range(3):
        x = np.concatenate([centers, centers])
        y = np.concatenate([heat[:, k], cool[:, k]])
        good = ~np.isnan(y)
        p = np.polyfit(x[good], y[good], 1)
        slope[k], intercept[k] = p[0], p[1]
    return slope, intercept


def _loop_stats(gap):
    """P50 / P90 / max of the per-bin heating-vs-cooling gap, per axis, over
    bins where both legs are present. Non-naive summary (house style)."""
    p50 = np.zeros(3); p90 = np.zeros(3); gmax = np.zeros(3)
    for k in range(3):
        col = gap[:, k]
        col = col[~np.isnan(col)]
        s = metrics.summarize(col)
        p50[k], p90[k], gmax[k] = s.p50, s.p90, s.max
    return p50, p90, gmax


def _sweep(params, seed):
    """One full chamber round trip -> per-leg binned bias (relative to the
    T_ref bin) + measured temperature series. Bias is read as measured static
    output minus the T_ref-bin value, so gravity/turn-on/scale-at-ref cancel
    and only the temperature-varying part (linear TCO + curvature + the
    heating/cooling loop) remains."""
    # g_ref = 0 -> the sweep sees ZERO true specific force / rate, so the
    # measured output is the pure bias(t) on every axis. This isolates the
    # bias TCO + hysteresis (what a "bias vs temperature" figure is about). If
    # gravity were left on the vertical axis, the accelerometer's scale-factor
    # temperature drift (scale_tco) would modulate that 1 g and add an apparent
    # ~scale_tco*g slope (~0.08 mg/K on z here) to the bias, confounding the
    # per-axis bias TCO. Standard zero-input bench characterization removes it.
    sample = scenarios.temperature_sweep(params, FS_HZ, DURATION_S, seed=seed,
                                          T_curve=_chamber_T_curve, g_ref=np.zeros(3))
    T = sample.temperature_C
    dt = 1.0 / FS_HZ
    dTdt = np.gradient(T, dt)
    heating = dTdt > 1e-6
    cooling = dTdt < -1e-6

    accel_mg = units.ms2_to_ug(sample.accel) / 1000.0   # (n,3) mg
    gyro_dph = units.radps_to_dph(sample.gyro)           # (n,3) deg/h

    edges = np.linspace(T_LO_C, T_HI_C, N_BINS + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    i_ref = int(np.argmin(np.abs(centers - T_REF_C)))

    def _rel(binned):
        # subtract the T_ref-bin value (mean of both legs there) so the plotted
        # quantity is bias RELATIVE to the reference-temperature calibration.
        heat = _bin_by_leg(binned, T, heating, edges)
        cool = _bin_by_leg(binned, T, cooling, edges)
        both_ref = np.nanmean(np.stack([heat[i_ref], cool[i_ref]]), axis=0)
        return heat - both_ref, cool - both_ref

    accel_heat, accel_cool = _rel(accel_mg)
    gyro_heat, gyro_cool = _rel(gyro_dph)
    return centers, accel_heat, accel_cool, gyro_heat, gyro_cool


def compute_accel():
    params, seed = _load_params()
    centers, heat, cool, _gh, _gc = _sweep(params, seed)

    slope, intercept = _fit_mean_tco(centers, heat, cool)
    gap = np.abs(heat - cool)
    p50, p90, gmax = _loop_stats(gap)

    # warm-up inset: first ~5 min after power-on, self-heating transient. Use
    # the sim package's own documented default warm-up curve (20C->45C,
    # tau=120s) and isolate the temperature-driven bias via the model's own
    # 'tco' component (the injected bias shift), so the inset shows the
    # transient decaying, free of gravity/turn-on/noise.
    warm_fs = 20.0
    warm_dur = 60.0 if FAST else 300.0
    warm = scenarios.temperature_sweep(params, warm_fs, warm_dur, seed=seed + 5,
                                       T_curve=scenarios.warmup_curve)
    tco = warm.meta["components"]["accel"]["tco"]           # (n,3) m/s^2
    bias_warm_mg = units.ms2_to_ug(tco) / 1000.0            # relative to T_ref by construction

    return {
        # R4.18 span (Ivy, 2026-08-26). The load-bearing fact is the EXCLUSION: the
        # legs are selected by the sign of dT/dt, so all three dwells are in the
        # record and in NEITHER leg. A reader comparing sample counts to duration
        # would otherwise conclude samples went missing.
        "span": (f"SYNTHETIC consumer-grade chamber run ({CONFIG}), ONE full round "
                 f"trip {T_LO_C:.0f} C -> {T_HI_C:.0f} C -> {T_LO_C:.0f} C at "
                 f"{FS_HZ:.0f} Hz: ramp {RAMP_S:.0f} s, dwell {DWELL_S:.0f} s, "
                 f"{DURATION_S:.0f} s and {int(DURATION_S * FS_HZ)} samples in total, "
                 f"seed {seed}. EXCLUSIONS, both deliberate: samples are split into "
                 f"legs by the SIGN of dT/dt, so the three dwells (dT/dt ~ 0) belong "
                 f"to NEITHER the heating nor the cooling leg and appear in no binned "
                 f"value; and a temperature bin with no samples on a leg stays NaN "
                 f"rather than being interpolated, so a gap in the loop is a real gap. "
                 f"Binned into {N_BINS} bins across the chamber range. Bias is read "
                 f"RELATIVE to the {T_REF_C:.0f} C bin, so turn-on bias and gravity "
                 f"cancel and only the temperature-varying part survives; the sweep "
                 f"runs at ZERO true specific force (g_ref = 0) so the scale-factor "
                 f"TCO cannot masquerade as bias. The modelled TCO CURVATURE "
                 f"(bias_tco_nonlin) is zeroed here while the cited linear TCO is "
                 f"kept, so this cache is not interchangeable with the case study's, "
                 f"which keeps curvature on. The warm-up inset is a SEPARATE record "
                 f"(seed {seed + 5}, {warm_fs:.0f} Hz, {warm_dur:.0f} s, "
                 f"scenarios.warmup_curve) and plots the model's own injected 'tco' "
                 f"COMPONENT rather than a measured output. "
                 + ("FAST SMOKE ARM: 60 s ramps, 10 bins, 300 samples; NOT the "
                    "published run." if FAST else
                    "FULL arm: 1800 s ramps, 30 bins, 9000 samples; this is the "
                    "published run and it matches the case study's chamber profile.")),
        "provenance": np.array(
            "synthetic (documented model, not measured) -- consumer grade "
            "(thermal_hysteresis_consumer.yaml, BMI270-anchored TCO); see "
            "01_bias_temp_hysteresis.py docstring"),
        "config": np.array(CONFIG),
        "grade": np.array("consumer"),
        "seed": np.array(seed),
        "T_ref_C": np.array(T_REF_C),
        "T_centers": centers,
        "bias_heat_mg": heat, "bias_cool_mg": cool, "bias_gap_mg": gap,
        "fit_slope_mg_per_K": slope, "fit_intercept_mg": intercept,
        "loop_width_p50_mg": p50, "loop_width_p90_mg": p90, "loop_width_max_mg": gmax,
        "injected_bias_tco_mg_per_K": units.ms2_to_ug(params.accel.bias_tco) / 1000.0,
        # warm-up inset
        "t_warm_s": warm.t, "T_warm_C": warm.temperature_C, "bias_warm_mg": bias_warm_mg,
    }


def compute_gyro():
    params, seed = _load_params()
    centers, _ah, _ac, heat, cool = _sweep(params, seed)

    slope, intercept = _fit_mean_tco(centers, heat, cool)
    gap = np.abs(heat - cool)
    p50, p90, gmax = _loop_stats(gap)

    # scale-factor error (ppm) vs temperature. A static log carries no true
    # rotation, so gyro scale is NOT observable from the sweep; this trace is
    # the DETERMINISTIC injected scale_tco (fractional/K -> ppm), reported
    # honestly as the injected truth. No hysteresis loop on scale in the model.
    T_grid = np.linspace(T_LO_C, T_HI_C, 61)
    scale_err_ppm = (params.gyro.scale_tco[None, :] * (T_grid - T_REF_C)[:, None]) * 1e6

    return {
        # R4.18 span (Ivy, 2026-08-26). Same chamber record as the accel cache, plus
        # one array that is NOT a measurement at all and has to say so: a static log
        # carries no true rotation, so gyro SCALE is unobservable from this sweep.
        "span": (f"SYNTHETIC consumer-grade chamber run ({CONFIG}), the SAME single "
                 f"round trip as 01_bias_temp_hysteresis_accel read on the gyro "
                 f"triad: {T_LO_C:.0f} C -> {T_HI_C:.0f} C -> {T_LO_C:.0f} C at "
                 f"{FS_HZ:.0f} Hz, {DURATION_S:.0f} s, "
                 f"{int(DURATION_S * FS_HZ)} samples, seed {seed}, binned into "
                 f"{N_BINS} bins. Same two exclusions: the three dwells fall in "
                 f"NEITHER leg because legs are selected by the sign of dT/dt, and an "
                 f"empty bin stays NaN rather than being interpolated. Bias is "
                 f"relative to the {T_REF_C:.0f} C bin. TCO curvature is zeroed, the "
                 f"cited linear TCO_G is kept. **scale_err_ppm IS NOT MEASURED**: a "
                 f"static log contains no true rotation, so gyro scale factor is "
                 f"unobservable here, and that array is the INJECTED scale_tco "
                 f"evaluated analytically on a 61-point temperature grid, published "
                 f"as injected truth. It carries no hysteresis because the model puts "
                 f"none on scale. "
                 + ("FAST SMOKE ARM: 60 s ramps, 10 bins; NOT the published run."
                    if FAST else
                    "FULL arm: 1800 s ramps, 30 bins; this is the published run.")),
        "provenance": np.array(
            "synthetic (documented model, not measured) -- consumer grade "
            "(thermal_hysteresis_consumer.yaml, BMI270-anchored TCO_G); see "
            "01_bias_temp_hysteresis.py docstring"),
        "config": np.array(CONFIG),
        "grade": np.array("consumer"),
        "seed": np.array(seed),
        "T_ref_C": np.array(T_REF_C),
        "T_centers": centers,
        "bias_heat_dph": heat, "bias_cool_dph": cool, "bias_gap_dph": gap,
        "fit_slope_dph_per_K": slope, "fit_intercept_dph": intercept,
        "loop_width_p50_dph": p50, "loop_width_p90_dph": p90, "loop_width_max_dph": gmax,
        "injected_bias_tco_dph_per_K": units.radps_to_dph(params.gyro.bias_tco),
        # scale-factor error (deterministic, injected scale_tco)
        "T_grid_C": T_grid, "scale_err_ppm": scale_err_ppm,
        "injected_scale_tco_ppm_per_K": params.gyro.scale_tco * 1e6,
    }


def main():
    print(f"=== 01_bias_temp_hysteresis (FAST={FAST}) ===")
    print(f"  representative sensor: consumer grade ({CONFIG})")
    print(f"  chamber: {T_LO_C:.0f}C -> {T_HI_C:.0f}C -> {T_LO_C:.0f}C, "
          f"ramp={RAMP_S:.0f}s dwell={DWELL_S:.0f}s fs={FS_HZ:.0f}Hz, {N_BINS} T-bins")
    if FAST:
        print("  NOTE: FAST compresses the ramp far below full-mode, inflating dT/dt "
              "and thus the die-lag loop -- smoke test only, NOT the book numbers.")

    da = cache.cache("01_bias_temp_hysteresis_accel" + ("_fast" if FAST else ""), compute_accel)
    dg = cache.cache("01_bias_temp_hysteresis_gyro" + ("_fast" if FAST else ""), compute_gyro)

    axnames = ("x", "y", "z")
    print("\n-- accelerometer (fig:bias-vs-temp) --")
    print(f"  injected linear TCO (mg/K): "
          + ", ".join(f"{n}={v:+.3f}" for n, v in zip(axnames, da["injected_bias_tco_mg_per_K"])))
    print(f"  fitted mean-TCO slope (mg/K): "
          + ", ".join(f"{n}={v:+.3f}" for n, v in zip(axnames, da["fit_slope_mg_per_K"])))
    print("  heating-vs-cooling loop width (mg)  P50 / P90 / max:")
    for k, n in enumerate(axnames):
        print(f"    {n}: {da['loop_width_p50_mg'][k]:.3f} / "
              f"{da['loop_width_p90_mg'][k]:.3f} / {da['loop_width_max_mg'][k]:.3f}")

    print("\n-- gyroscope (fig:gyro-bias-temp) --")
    print(f"  injected linear TCO (deg/h/K): "
          + ", ".join(f"{n}={v:+.2f}" for n, v in zip(axnames, dg["injected_bias_tco_dph_per_K"])))
    print(f"  fitted mean-TCO slope (deg/h/K): "
          + ", ".join(f"{n}={v:+.2f}" for n, v in zip(axnames, dg["fit_slope_dph_per_K"])))
    print("  heating-vs-cooling loop width (deg/h)  P50 / P90 / max:")
    for k, n in enumerate(axnames):
        print(f"    {n}: {dg['loop_width_p50_dph'][k]:.1f} / "
              f"{dg['loop_width_p90_dph'][k]:.1f} / {dg['loop_width_max_dph'][k]:.1f}")
    print(f"  injected scale-factor TCO (ppm/K): "
          + ", ".join(f"{n}={v:+.0f}" for n, v in zip(axnames, dg["injected_scale_tco_ppm_per_K"])))

    print("\nDone.")


if __name__ == "__main__":
    main()
