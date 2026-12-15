#!/usr/bin/env python3
"""Ch1 sec:mag-errors "Temperature." -- cached arrays behind fig:mag-bias-temp:
the magnetometer's OFFSET (hard-iron-equivalent, uT) and SENSITIVITY (soft-
iron-equivalent scale, %) drift with die temperature over a full HEATING +
COOLING chamber cycle, tracing a HYSTERESIS LOOP (the standing TCO rule: a
temperature plot always shows both legs + the loop, never a single monotonic
curve). Mirrors 01_bias_temp_hysteresis (accel/gyro) for the magnetometer.

DATA: SYNTHETIC (documented model, NOT measured). No commercial-safe real
thermal-CYCLE magnetometer dataset with downloadable raw numbers exists (same
gap as the inertial thermal-cycle search: agent-system/memory/
simulation-expert.md). No magnetometer-datasheet TCO number is claimed. Every
figure/caption built from these caches MUST disclose "synthetic" (imu-mems-
expert already did in the fig:mag-bias-temp caption + the sec:mag-errors
"Temperature" paragraph, which states the magnitude only qualitatively:
sensitivity TCO "a few tenths of a percent per kelvin", TYPICAL).

MAGNITUDES (modeling choices, NOT datasheet claims): grounded in the
qualitative magnitude class the chapter already states for a typical MEMS
magnetometer -- a sensitivity temperature coefficient of a few tenths of a
percent per kelvin and a small offset drift of order a few hundredths of a
microtesla per kelvin. Because Earth's field is only tens of microtesla, even
a small absolute offset drift is a large RELATIVE error -- the point of the
"Temperature" paragraph. Consumer vs. high-grade differ by a modest factor
(wider loop / larger TCO for the consumer part), consistent with the same
grade contrast the chapter draws for the inertial sensors.

MECHANISM REUSE (zero new modeling): the heating/cooling loop is produced by
exactly the same validated engine the inertial thermal-hysteresis figures use
-- `imu_model.generate_axis_noise` with a time-varying chamber temperature
(mechanism 1: a causal package->die thermal lag; mechanism 2: an explicit
rate/direction-dependent tanh(dT/dt) loop; see imu_model.py module docstring),
driven by `scenarios.chamber_cycle_curve`. The magnetometer offset (uT) and
sensitivity (%) are each modeled as one such temperature-driven channel: the
per-axis `bias_tco` carries the linear offset/sensitivity TCO, `bias_hysteresis`
the loop half-amplitude, and `thermal_die_lag_tau_s` the package lag. All
stochastic terms are zeroed, so each channel's output is the pure deterministic
TCO + hysteresis vs. temperature. Nothing about the mechanism is reinvented.

Emits ONE cache (01_mag_bias_temp.npz) carrying, for BOTH grades and BOTH
channels (offset uT / sensitivity %), the heating leg, the cooling leg, the
fitted mean-TCO line, and the loop-width summary (P50/P90/max), all per axis.

Run:
    python3 book/code/01_mag_bias_temp.py
    NVMT_FAST=1 python3 book/code/01_mag_bias_temp.py
"""
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache, scenarios, metrics  # noqa: E402
from sim.imu_model import AxisParams, generate_axis_noise  # noqa: E402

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

SEED = 20260707

# Chamber profile: one full heat-then-cool round trip. Full-mode values match
# the inertial thermal figures (01_bias_temp_hysteresis / 01_case_study_thermal)
# EXACTLY -- same T range, ramp, dwell, sample rate -- so the realistic dT/dt
# the die-lag mechanism keys off is the same one those already-validated
# figures use. (FAST compresses the ramp far below full-mode, which inflates
# dT/dt and thus the loop; smoke-test only, not the book numbers.)
T_LO_C, T_HI_C = -10.0, 60.0
T_REF_C = 25.0
RAMP_S = 60.0 if FAST else 1800.0
DWELL_S = 10.0 if FAST else 300.0
FS_HZ = 2.0
DURATION_S = DWELL_S + 2.0 * (RAMP_S + DWELL_S)  # 1 heat leg + 1 cool leg + 3 dwells
N_BINS = 10 if FAST else 30

HYST_RATE_SCALE = 0.02          # |dT/dt| (K/s) reaching ~76% of full loop amplitude
DIE_LAG_CONSUMER_S = 25.0       # package->die thermal lag (same class as the consumer IMU)
DIE_LAG_HIGHGRADE_S = 15.0      # tighter package -> smaller apparent loop

# --- MODELED magnetometer TCO magnitudes (NOT datasheet claims; see docstring)
# Offset channel = hard-iron-equivalent drift (uT); native unit fed to
# AxisParams is uT. Sensitivity channel = soft-iron-equivalent scale (%);
# native unit fed to AxisParams is percent. Curvature is left at zero so the
# fitted mean-TCO is a clean straight line (the loop comes from the die-lag +
# hysteresis mechanism, not from bending the mean curve -- same choice as the
# inertial isolation figures).
GRADES = {
    "consumer": {
        "die_lag_s": DIE_LAG_CONSUMER_S,
        # offset: small uT/K, a few tenths uT of loop
        "offset_tco_uT_per_K": [0.060, -0.050, 0.070],
        "offset_hyst_uT":      [0.150, -0.120, 0.160],
        # sensitivity: a few tenths %/K, small % loop
        "sens_tco_pct_per_K":  [0.300, -0.250, 0.280],
        "sens_hyst_pct":       [0.080, -0.070, 0.090],
    },
    "highgrade": {
        "die_lag_s": DIE_LAG_HIGHGRADE_S,
        "offset_tco_uT_per_K": [0.015, -0.012, 0.016],
        "offset_hyst_uT":      [0.035, -0.028, 0.038],
        "sens_tco_pct_per_K":  [0.080, -0.070, 0.075],
        "sens_hyst_pct":       [0.020, -0.017, 0.022],
    },
}


def _channel_axis(tco, hyst, die_lag_s):
    """Build an AxisParams that carries ONLY a linear TCO + hysteresis loop +
    package die-lag (all stochastic + turn-on terms zero), so
    `generate_axis_noise`'s returned 'tco' component IS the pure temperature-
    driven offset (uT) or sensitivity (%) channel. `tco`/`hyst` are given in
    the channel's native unit (uT for offset, % for sensitivity); AxisParams
    treats bias_tco/bias_hysteresis as generic per-axis coefficients, so the
    same validated die-lag + tanh(dT/dt) engine applies unit-agnostically."""
    return AxisParams(
        bias=np.zeros(3),
        bias_tco=np.asarray(tco, dtype=float),
        bias_hysteresis=np.asarray(hyst, dtype=float),
        hysteresis_rate_scale_K_per_s=HYST_RATE_SCALE,
        thermal_die_lag_tau_s=die_lag_s,
    )


def _chamber_T_curve(t):
    return scenarios.chamber_cycle_curve(
        t, T_lo_C=T_LO_C, T_hi_C=T_HI_C, ramp_s=RAMP_S, dwell_s=DWELL_S,
        n_cycles=1, start_direction="heat")


def _bin_by_leg(values, T, mask, edges):
    """Per-bin mean of `values` (n,3) over samples where `mask` is True (a
    heating- or cooling-leg selector). A bin with no samples on this leg stays
    NaN (not interpolated) so a figure shows a break, never a fabricated point."""
    n_bins = len(edges) - 1
    out = np.full((n_bins, values.shape[1]), np.nan)
    for i in range(n_bins):
        m = mask & (T >= edges[i]) & (T < edges[i + 1])
        if m.any():
            out[i, :] = values[m].mean(axis=0)
    return out


def _fit_mean_tco(centers, heat, cool):
    """Straight mean-TCO line per axis fitted to the combined heating+cooling
    binned means (the loop's centerline). Returns (slope, intercept), each (3,).
    Bins where a leg is NaN are dropped from that axis's fit."""
    slope = np.zeros(3); intercept = np.zeros(3)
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


def _sweep_channel(tco, hyst, die_lag_s, T, heat_mask, cool_mask, edges, centers, i_ref, seed):
    """Drive one channel (offset or sensitivity) through the chamber cycle and
    return (heat, cool, gap, slope, intercept, p50, p90, gmax), all relative to
    the T_ref bin so the plotted quantity is drift RELATIVE to a reference-
    temperature calibration."""
    n = len(T)
    axis = _channel_axis(tco, hyst, die_lag_s)
    comps = generate_axis_noise(axis, n, FS_HZ, seed, T_series=T, T_ref_C=T_REF_C)
    values = comps["tco"]                       # (n,3) pure TCO + hysteresis
    heat = _bin_by_leg(values, T, heat_mask, edges)
    cool = _bin_by_leg(values, T, cool_mask, edges)
    both_ref = np.nanmean(np.stack([heat[i_ref], cool[i_ref]]), axis=0)
    heat = heat - both_ref
    cool = cool - both_ref
    gap = np.abs(heat - cool)
    slope, intercept = _fit_mean_tco(centers, heat, cool)
    p50, p90, gmax = _loop_stats(gap)
    return heat, cool, gap, slope, intercept, p50, p90, gmax


def compute():
    dt = 1.0 / FS_HZ
    n = int(round(DURATION_S * FS_HZ))
    t = np.arange(n) / FS_HZ
    T = _chamber_T_curve(t)

    dTdt = np.gradient(T, dt)
    heat_mask = dTdt > 1e-6
    cool_mask = dTdt < -1e-6

    edges = np.linspace(T_LO_C, T_HI_C, N_BINS + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    i_ref = int(np.argmin(np.abs(centers - T_REF_C)))

    out = {
        # R4.18 span (Ivy, 2026-08-26). The magnitudes here are MODELLING CHOICES,
        # not datasheet numbers, and that belongs in the span and not only in the
        # provenance string: this is the one thermal cache in Ch1 with no cited part
        # behind its coefficients.
        "span": (f"SYNTHETIC magnetometer thermal model, TWO grades run separately "
                 f"and never pooled ({', '.join(GRADES)}), each driven through ONE "
                 f"full chamber round trip {T_LO_C:.0f} C -> {T_HI_C:.0f} C -> "
                 f"{T_LO_C:.0f} C at {FS_HZ:.0f} Hz (ramp {RAMP_S:.0f} s, dwell "
                 f"{DWELL_S:.0f} s, {DURATION_S:.0f} s and {n} samples), binned into "
                 f"{N_BINS} bins, base seed {SEED} with a distinct derived seed per "
                 f"grade and per channel. TWO SEPARATE CHANNELS are driven through "
                 f"the same temperature series and stored side by side: offset "
                 f"(hard-iron-equivalent, uT) and sensitivity (soft-iron-equivalent "
                 f"scale, %). They are not two views of one quantity. EXCLUSIONS, as "
                 f"in the inertial thermal caches: legs are selected by the SIGN of "
                 f"dT/dt so the three dwells fall in neither leg, and an empty bin "
                 f"stays NaN rather than interpolated. Values are RELATIVE to the "
                 f"{T_REF_C:.0f} C bin. **PROVENANCE LIMIT: the coefficients are "
                 f"MODELLING CHOICES**, grounded only in the chapter's qualitative "
                 f"'a few tenths of a percent per kelvin' sensitivity and a small "
                 f"uT/K offset. No magnetometer datasheet number is claimed here, so "
                 f"the grade RATIO is the readable result and the absolute levels are "
                 f"illustrative. "
                 + ("FAST SMOKE ARM: 60 s ramps, 10 bins; NOT the published run."
                    if FAST else
                    "FULL arm: 1800 s ramps, 30 bins; this is the published run.")),
        "provenance": np.array(
            "synthetic (documented model, not measured): magnetometer offset "
            "(hard-iron-equiv, uT) + sensitivity (soft-iron-equiv scale, %) TCO "
            "with a heat+cool hysteresis loop, produced by the same validated "
            "die-lag + tanh(dT/dt) engine as the inertial thermal figures "
            "(imu_model.generate_axis_noise + scenarios.chamber_cycle_curve). "
            "Magnitudes are modeling choices grounded only in the chapter's "
            "qualitative 'a few tenths of a percent per kelvin' sensitivity + "
            "small uT/K offset; NO magnetometer-datasheet number claimed. See "
            "01_mag_bias_temp.py docstring."),
        "seed": np.array(SEED),
        "T_ref_C": np.array(T_REF_C),
        "T_centers": centers,
        "fs_hz": np.array(FS_HZ),
        "chamber": np.array(f"{T_LO_C:.0f}..{T_HI_C:.0f}C ramp={RAMP_S:.0f}s "
                            f"dwell={DWELL_S:.0f}s"),
    }

    for gi, (grade, p) in enumerate(GRADES.items()):
        # offset channel (uT)
        oh, oc, ogap, osl, oic, op50, op90, omax = _sweep_channel(
            p["offset_tco_uT_per_K"], p["offset_hyst_uT"], p["die_lag_s"],
            T, heat_mask, cool_mask, edges, centers, i_ref, SEED + 10 * gi + 1)
        # sensitivity channel (%)
        sh, sc, sgap, ssl, sic, sp50, sp90, smax = _sweep_channel(
            p["sens_tco_pct_per_K"], p["sens_hyst_pct"], p["die_lag_s"],
            T, heat_mask, cool_mask, edges, centers, i_ref, SEED + 10 * gi + 2)

        out.update({
            f"{grade}_die_lag_s": np.array(p["die_lag_s"]),
            # offset channel (uT)
            f"{grade}_offset_heat_uT": oh, f"{grade}_offset_cool_uT": oc,
            f"{grade}_offset_gap_uT": ogap,
            f"{grade}_offset_fit_slope_uT_per_K": osl,
            f"{grade}_offset_fit_intercept_uT": oic,
            f"{grade}_offset_loop_p50_uT": op50,
            f"{grade}_offset_loop_p90_uT": op90,
            f"{grade}_offset_loop_max_uT": omax,
            f"{grade}_offset_injected_tco_uT_per_K": np.asarray(p["offset_tco_uT_per_K"]),
            f"{grade}_offset_injected_hyst_uT": np.asarray(p["offset_hyst_uT"]),
            # sensitivity channel (%)
            f"{grade}_sens_heat_pct": sh, f"{grade}_sens_cool_pct": sc,
            f"{grade}_sens_gap_pct": sgap,
            f"{grade}_sens_fit_slope_pct_per_K": ssl,
            f"{grade}_sens_fit_intercept_pct": sic,
            f"{grade}_sens_loop_p50_pct": sp50,
            f"{grade}_sens_loop_p90_pct": sp90,
            f"{grade}_sens_loop_max_pct": smax,
            f"{grade}_sens_injected_tco_pct_per_K": np.asarray(p["sens_tco_pct_per_K"]),
            f"{grade}_sens_injected_hyst_pct": np.asarray(p["sens_hyst_pct"]),
        })
    return out


def main():
    print(f"=== 01_mag_bias_temp (FAST={FAST}) ===")
    print(f"  synthetic mag TCO; chamber {T_LO_C:.0f}C -> {T_HI_C:.0f}C -> "
          f"{T_LO_C:.0f}C, ramp={RAMP_S:.0f}s dwell={DWELL_S:.0f}s fs={FS_HZ:.0f}Hz, "
          f"{N_BINS} T-bins")
    if FAST:
        print("  NOTE: FAST compresses the ramp, inflating dT/dt and the loop -- "
              "smoke test only, NOT the book numbers.")
    d = cache.cache("01_mag_bias_temp" + ("_fast" if FAST else ""), compute)

    ax = ("x", "y", "z")
    for grade in GRADES:
        print(f"\n-- {grade} magnetometer --")
        print("  OFFSET (uT):")
        print("    injected TCO (uT/K): "
              + ", ".join(f"{n}={v:+.3f}" for n, v in zip(ax, d[f"{grade}_offset_injected_tco_uT_per_K"])))
        print("    fitted mean-TCO (uT/K): "
              + ", ".join(f"{n}={v:+.3f}" for n, v in zip(ax, d[f"{grade}_offset_fit_slope_uT_per_K"])))
        print("    loop width (uT) P50/P90/max: "
              + ", ".join(f"{n}={d[f'{grade}_offset_loop_p50_uT'][k]:.3f}/"
                          f"{d[f'{grade}_offset_loop_p90_uT'][k]:.3f}/"
                          f"{d[f'{grade}_offset_loop_max_uT'][k]:.3f}"
                          for k, n in enumerate(ax)))
        print("  SENSITIVITY (%):")
        print("    injected TCO (%/K): "
              + ", ".join(f"{n}={v:+.3f}" for n, v in zip(ax, d[f"{grade}_sens_injected_tco_pct_per_K"])))
        print("    fitted mean-TCO (%/K): "
              + ", ".join(f"{n}={v:+.3f}" for n, v in zip(ax, d[f"{grade}_sens_fit_slope_pct_per_K"])))
        print("    loop width (%) P50/P90/max: "
              + ", ".join(f"{n}={d[f'{grade}_sens_loop_p50_pct'][k]:.3f}/"
                          f"{d[f'{grade}_sens_loop_p90_pct'][k]:.3f}/"
                          f"{d[f'{grade}_sens_loop_max_pct'][k]:.3f}"
                          for k, n in enumerate(ax)))

    # consumer-vs-high-grade loop-width contrast (x-axis P50, the headline)
    o_ratio = d["consumer_offset_loop_p50_uT"][0] / d["highgrade_offset_loop_p50_uT"][0]
    s_ratio = d["consumer_sens_loop_p50_pct"][0] / d["highgrade_sens_loop_p50_pct"][0]
    print(f"\n-- consumer/high-grade loop-width ratio (x-axis, P50) --")
    print(f"  offset: {o_ratio:.1f}x   sensitivity: {s_ratio:.1f}x")

    print("\nDone.")


if __name__ == "__main__":
    main()
