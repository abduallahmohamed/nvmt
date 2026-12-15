#!/usr/bin/env python3
"""Ch1 sec:imu-case-study -- "Consumer-Grade vs. High-Grade Under Temperature".

DATA: FULLY SYNTHETIC (documented model, NOT measured). No commercial-safe
real thermal-CYCLE (heating+cooling) IMU dataset exists for a consumer-grade
part -- see agent-system/memory/simulation-expert.md (2026-07-05, follow-up
3) for the exhaustive search (Zenodo/GitHub/IEEE DataPort/Mendeley
Data/NASA NEPP/Sensors-Scientific-Reports literature): every real hit was
either non-commercial licensed, heating-only (no cooling leg, so no
hysteresis to show), or published as plots/summary tables with no
downloadable raw file. `sim/imu_model.py`'s temperature-hysteresis
extension (thermal die-lag + a tanh(dT/dt) rate/direction-dependent loop,
both zero-default and backward-compatible) is a documented phenomenological
model, order-of-magnitude grounded in real CC-BY-4.0 literature (Ruzza
et al. 2019, Kim & Jung 2025) but is NOT a per-device datasheet claim.
EVERY figure/caption/table built from this script's output MUST say
"synthetic" -- same honesty convention as this chapter's existing
fig:placement-steps/fig:thermal-profile.

Drives BOTH `sim/configs/thermal_hysteresis_{consumer,highgrade}.yaml`
through one full heating-then-cooling chamber round trip
(`scenarios.chamber_cycle_curve` -> `scenarios.temperature_sweep`), then bins
bias vs. measured temperature SEPARATELY by heating-leg / cooling-leg
(`np.gradient(T)` sign) -- the flagship data behind sec:case-study-sweep's
candidate "heating-vs-cooling hysteresis loop" figure. Full-mode chamber
parameters (T range, ramp, dwell, sample rate) EXACTLY match
`sim.selftest.test_thermal_hysteresis`, so this script's headline
mid-sweep number is a direct, independent reproduction of that
already-validated cross-check (consumer ~0.19 mg vs. high-grade ~0.05 mg,
~3.8x worse), not a new/different setup.

Reports non-naive metrics (P50/P90 of the heating-vs-cooling gap across the
WHOLE sweep, not just one mid-sweep window) per grade, and writes a small
CSV for the case study's headline table.

Run:
    python3 book/code/01_case_study_thermal.py
    NVMT_FAST=1 python3 book/code/01_case_study_thermal.py
"""
import csv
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

CONFIGS = {
    "consumer": "thermal_hysteresis_consumer.yaml",
    "highgrade": "thermal_hysteresis_highgrade.yaml",
}

# Chamber profile: one full heat-then-cool round trip. Full-mode values match
# `sim.selftest.test_thermal_hysteresis` exactly (same T range, ramp, dwell,
# sample rate) -- see module docstring.
T_LO_C, T_HI_C = -10.0, 60.0
T_MID_C = 0.5 * (T_LO_C + T_HI_C)  # = 25 C, also both configs' T_ref_C
RAMP_S = 60.0 if FAST else 1800.0
DWELL_S = 10.0 if FAST else 300.0
FS_HZ = 2.0
DURATION_S = DWELL_S + 2.0 * (RAMP_S + DWELL_S)  # 1 heat leg + 1 cool leg + 3 dwells
N_BINS = 10 if FAST else 30
MIDSWEEP_HALFWIDTH_C = 2.0  # matches selftest's |T - T_mid| < 2.0 window


def _chamber_T_curve(t):
    return scenarios.chamber_cycle_curve(t, T_lo_C=T_LO_C, T_hi_C=T_HI_C, ramp_s=RAMP_S,
                                          dwell_s=DWELL_S, n_cycles=1, start_direction="heat")


def _bin_by_leg(values, T, mask, edges):
    """Per-bin mean of `values` (n,3), restricted to samples where `mask` is
    True (a heating- or cooling-leg selector). NaN in a bin with no samples
    on this leg -- kept NaN (not interpolated) so a figure can show a break
    rather than a fabricated point."""
    n_bins = len(edges) - 1
    out = np.full((n_bins, values.shape[1]), np.nan)
    for i in range(n_bins):
        m = mask & (T >= edges[i]) & (T < edges[i + 1])
        if m.any():
            out[i, :] = values[m].mean(axis=0)
    return out


def run_grade(config_name):
    """One grade's full chamber round trip -> heating/cooling-binned bias vs
    temperature, plus the selftest-matching mid-sweep single-window check."""
    params = config.imu_params_from_yaml(config_name)
    seed = int(config.load_yaml(config_name)["seed"])
    sample = scenarios.temperature_sweep(params, FS_HZ, DURATION_S, seed=seed,
                                          T_curve=_chamber_T_curve)

    T = sample.temperature_C
    dt = 1.0 / FS_HZ
    dTdt = np.gradient(T, dt)
    heating = dTdt > 1e-6
    cooling = dTdt < -1e-6

    accel_mg = units.ms2_to_ug(sample.accel) / 1000.0   # (n,3)
    gyro_dph = units.radps_to_dph(sample.gyro)           # (n,3)

    edges = np.linspace(T_LO_C, T_HI_C, N_BINS + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    accel_heat = _bin_by_leg(accel_mg, T, heating, edges)
    accel_cool = _bin_by_leg(accel_mg, T, cooling, edges)
    gyro_heat = _bin_by_leg(gyro_dph, T, heating, edges)
    gyro_cool = _bin_by_leg(gyro_dph, T, cooling, edges)

    accel_gap_mg = np.abs(accel_heat - accel_cool)   # (N_BINS,3), NaN where a leg is absent
    gyro_gap_dph = np.abs(gyro_heat - gyro_cool)

    # Single-window mid-sweep check -- EXACT reproduction of
    # sim.selftest.test_thermal_hysteresis's method (mid-T +/- 2 C, x-axis),
    # so this number is an independent confirmation of the self-test, not a
    # newly-invented metric.
    m_heat_mid = heating & (np.abs(T - T_MID_C) < MIDSWEEP_HALFWIDTH_C)
    m_cool_mid = cooling & (np.abs(T - T_MID_C) < MIDSWEEP_HALFWIDTH_C)
    midsweep_width_mg = abs(accel_mg[m_heat_mid, 0].mean() - accel_mg[m_cool_mid, 0].mean())

    return {
        "T_centers": centers,
        "accel_heat_mg": accel_heat, "accel_cool_mg": accel_cool, "accel_gap_mg": accel_gap_mg,
        "gyro_heat_dph": gyro_heat, "gyro_cool_dph": gyro_cool, "gyro_gap_dph": gyro_gap_dph,
        "midsweep_width_mg": float(midsweep_width_mg),
        "seed": seed, "n_samples": int(len(T)),
    }


def compute():
    out = {"provenance": np.array("synthetic (documented model, not measured -- see script docstring)")}
    for grade, cfg_name in CONFIGS.items():
        for k, v in run_grade(cfg_name).items():
            out[f"{grade}_{k}"] = v
    # R4.18 span (Ivy, 2026-08-26). Two grades, and TWO differences from
    # 01_bias_temp_hysteresis that make these caches NON-interchangeable despite the
    # identical chamber profile: curvature is left ON here, and gravity is left on.
    out["span"] = (
        f"SYNTHETIC, TWO grades run separately and never pooled: consumer "
        f"({CONFIGS['consumer']}) and high-grade ({CONFIGS['highgrade']}), each ONE "
        f"full chamber round trip {T_LO_C:.0f} C -> {T_HI_C:.0f} C -> {T_LO_C:.0f} C "
        f"at {FS_HZ:.0f} Hz (ramp {RAMP_S:.0f} s, dwell {DWELL_S:.0f} s, "
        f"{DURATION_S:.0f} s and {int(DURATION_S * FS_HZ)} samples per grade), each "
        f"with its own seed from its own config. Binned into {N_BINS} bins. "
        f"EXCLUSIONS: legs are selected by the SIGN of dT/dt, so the three dwells sit "
        f"in neither leg; an empty bin stays NaN rather than interpolated. "
        f"midsweep_width_mg is deliberately NARROWER than the rest of the cache: it "
        f"is the x-axis only, inside |T - {T_MID_C:.0f} C| < "
        f"{MIDSWEEP_HALFWIDTH_C:.0f} C, reproducing sim.selftest."
        f"test_thermal_hysteresis's window exactly so it confirms the self-test "
        f"rather than inventing a metric. **NOT INTERCHANGEABLE with "
        f"01_bias_temp_hysteresis** even though the chamber profile is identical: "
        f"this run keeps the modelled TCO CURVATURE (bias_tco_nonlin) and keeps "
        f"gravity on the vertical axis, where the isolation figures zero the "
        f"curvature and run at zero specific force. Bias here is absolute, not "
        f"referenced to the 25 C bin. "
        + ("FAST SMOKE ARM: 60 s ramps, 10 bins, 300 samples per grade; NOT the "
           "published run." if FAST else
           "FULL arm: 1800 s ramps, 30 bins, 9000 samples per grade; this is the "
           "published run and its profile matches the self-test's."))
    return out


def _valid(col):
    """Drop NaN bins (a leg with no samples in that bin) before summarizing."""
    return col[~np.isnan(col)]


def main():
    print(f"=== 01_case_study_thermal (FAST={FAST}) ===")
    print(f"  chamber profile: {T_LO_C:.0f}C -> {T_HI_C:.0f}C -> {T_LO_C:.0f}C, "
          f"ramp={RAMP_S:.0f}s dwell={DWELL_S:.0f}s fs={FS_HZ:.0f}Hz "
          f"(duration={DURATION_S:.0f}s, {N_BINS} T-bins)")
    if FAST:
        print("  NOTE: FAST mode compresses the ramp far below its full-mode duration, so "
              "dT/dt is far larger than any real chamber -- this exaggerates the thermal-"
              "die-lag mechanism (bias_hysteresis/die-lag is a function of dT/dt) well beyond "
              "the book's reported numbers. FAST output below is a smoke test (no crash, "
              "deterministic) ONLY -- read the full-mode run for the real case-study numbers.")

    d = cache.cache("01_case_study_thermal_loop" + ("_fast" if FAST else ""), compute)

    grade_summary = {}
    for grade in CONFIGS:
        accel_gap_x = _valid(d[f"{grade}_accel_gap_mg"][:, 0])
        gyro_gap_x = _valid(d[f"{grade}_gyro_gap_dph"][:, 0])
        s_accel = metrics.summarize(accel_gap_x)
        s_gyro = metrics.summarize(gyro_gap_x) if gyro_gap_x.size else None
        midsweep = float(d[f"{grade}_midsweep_width_mg"])
        grade_summary[grade] = {"accel": s_accel, "gyro": s_gyro, "midsweep_mg": midsweep}

        print(f"\n-- {grade} (seed={int(d[f'{grade}_seed'])}, "
              f"n={int(d[f'{grade}_n_samples'])} samples) --")
        matches_note = "(same method as sim.selftest's check)" if not FAST else "(FAST -- see NOTE above)"
        print(f"  mid-sweep (T={T_MID_C:.0f}C+/-{MIDSWEEP_HALFWIDTH_C:.0f}C) "
              f"heating-vs-cooling gap: {midsweep:.3f} mg  {matches_note}")
        print(f"  full-sweep accel-x heating-vs-cooling gap (mg): "
              f"P50={s_accel.p50:.3f} P90={s_accel.p90:.3f} max={s_accel.max:.3f}")
        if s_gyro is not None:
            print(f"  full-sweep gyro-x  heating-vs-cooling gap (deg/h): "
                  f"P50={s_gyro.p50:.3f} P90={s_gyro.p90:.3f} max={s_gyro.max:.3f}")

    ratio_midsweep = grade_summary["consumer"]["midsweep_mg"] / max(grade_summary["highgrade"]["midsweep_mg"], 1e-9)
    ratio_fullsweep = grade_summary["consumer"]["accel"].max / max(grade_summary["highgrade"]["accel"].max, 1e-9)
    print(f"\n-- consumer / high-grade contrast --")
    print(f"  mid-sweep width ratio:   {ratio_midsweep:.1f}x")
    print(f"  full-sweep max-gap ratio: {ratio_fullsweep:.1f}x")
    if not FAST:
        print("  (mid-sweep ~3.8x reproduces sim.selftest's cross-check; the case study's "
              "headline 'consumer is noticeably worse after a temperature swing' number. "
              "full-sweep max is larger because the gap widens toward the chamber extremes, "
              "where the modeled TCO nonlinearity is largest -- a genuine long-tail effect, "
              "not a fit artifact.)")
    else:
        print("  (FAST-mode ratios are inflated by the compressed ramp -- see NOTE above, "
              "not comparable to the full-mode numbers.)")

    csv_path = FIGDATA / cache.csv_name("01_case_study_thermal_table.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sensor", "grade", "axis", "unit", "midsweep_gap", "fullsweep_max_gap",
                    "fullsweep_gap_p50", "fullsweep_gap_p90"])
        for grade in CONFIGS:
            s = grade_summary[grade]
            w.writerow(["accel", grade, "x", "mg", f"{s['midsweep_mg']:.4f}",
                        f"{s['accel'].max:.4f}", f"{s['accel'].p50:.4f}", f"{s['accel'].p90:.4f}"])
            if s["gyro"] is not None:
                w.writerow(["gyro", grade, "x", "deg/h", "", f"{s['gyro'].max:.4f}",
                            f"{s['gyro'].p50:.4f}", f"{s['gyro'].p90:.4f}"])
    print(f"\n  wrote {csv_path}")
    print("\nDone.")


if __name__ == "__main__":
    main()
