"""Synthetic barometer channel on the Ch6 tracker scenario's exact truth (owner:
simulation-expert). The ONE synthetic barometer in the book: `06_baro_data.py` publishes
`06_baro_synthetic[_fast]` through it and `06_baro.py` (Ch6 filter row) draws its seed
population through it.

Model: pressure = inverse hypsometric of the TRUE height (isothermal layer at T_ref)
+ datum bias (weather trend + random walk + first-order door/HVAC-style transients)
+ white noise, rounded to a 1 Pa quantum like the real ULISS BMP280 output.
Everything injected is returned (truth keys); every parameter is an explicit argument.
Deterministic in (seed, baro_seed, duration_s, parameters).
"""
import numpy as np

from . import tracker as TR

# Physical constants (ISA, ICAO Doc 7488).
R_D = 287.05287          # J/(kg K), specific gas constant of dry air
G0 = 9.80665             # m/s^2, standard gravity
T_REF_K = 288.15         # K, ISA sea-level temperature, used as the layer temperature

DEFAULT_P_REF_PA = 101325.0
DEFAULT_TREND_PA_PER_H = -30.0
DEFAULT_RW_PA_PER_SQRT_S = 0.5
DEFAULT_TRANSIENTS = ((0.40, 12.0, 6.0, 1.5), (0.70, -8.0, 4.0, 1.0))
DEFAULT_DECIMATION = 2
BARO_SEED_OFFSET = 1000


def hypsometric_height(p_pa, p_ref_pa, T_K=T_REF_K):
    """Height above the level where pressure is p_ref, isothermal layer at T_K. Up +."""
    return (R_D * T_K / G0) * np.log(p_ref_pa / np.asarray(p_pa, float))


def transient(t, t0, amp, hold, tau):
    """Smooth pulse: first-order rise at t0, hold, first-order decay."""
    up = np.where(t >= t0, 1.0 - np.exp(-(t - t0) / tau), 0.0)
    t1 = t0 + hold
    level_at_t1 = 1.0 - np.exp(-hold / tau)
    down = np.where(t >= t1, level_at_t1 * np.exp(-(t - t1) / tau), 0.0)
    return amp * np.where(t < t1, up, down)


def simulate_baro_on_tracker_truth(seed, duration_s, noise_sigma_pa, *, baro_seed=None,
                                   decimation=DEFAULT_DECIMATION, p_ref_pa=DEFAULT_P_REF_PA,
                                   trend_pa_per_h=DEFAULT_TREND_PA_PER_H,
                                   rw_pa_per_sqrt_s=DEFAULT_RW_PA_PER_SQRT_S,
                                   transients=DEFAULT_TRANSIENTS, quantum_pa=1.0):
    """Barometer on `sim.tracker.simulate_tracker_scenario(duration_s, seed=seed)` truth.

    seed           -- the TRACKER scenario seed (same truth + clock as the tracker run)
    duration_s     -- scenario duration, s
    noise_sigma_pa -- white pressure noise, Pa (the book uses the value measured on the
                      real ULISS channel, `06_baro_real.pressure_white_noise_rms_pa`)
    baro_seed      -- independent stream for drift + noise; default seed + 1000
    transients     -- rows (start as fraction of duration_s, amplitude Pa, hold s, tau s);
                      + Pa makes the baro read LOWER
    Returns a dict of arrays + the parameters that produced them.
    """
    baro_seed = int(seed) + BARO_SEED_OFFSET if baro_seed is None else int(baro_seed)
    t_all, _, _, _, tr = TR.simulate_tracker_scenario(duration_s=duration_s, seed=seed)
    t = t_all[::decimation]
    h_true = -tr["pos"][::decimation, 2]                   # up = -down, above NED origin
    rng = np.random.default_rng(baro_seed)
    dt = float(np.median(np.diff(t)))
    rw = np.concatenate([[0.0], np.cumsum(rng.normal(0.0, rw_pa_per_sqrt_s * np.sqrt(dt), len(t) - 1))])
    weather = trend_pa_per_h * t / 3600.0 + rw
    trans = np.zeros_like(t)
    for frac, amp, hold, tau in transients:
        trans += transient(t, frac * duration_s, amp, hold, tau)
    b_p = weather + trans                                  # datum bias, Pa
    p_clean = p_ref_pa * np.exp(-G0 * h_true / (R_D * T_REF_K)) + b_p
    p_meas = p_clean + rng.normal(0.0, noise_sigma_pa, len(t))
    if quantum_pa:
        p_meas = np.round(p_meas / quantum_pa) * quantum_pa
    h_clean = hypsometric_height(p_clean, p_ref_pa)
    b_h = h_clean - h_true
    return {
        "t_s": t, "pressure_pa": p_meas,
        "baro_height_rel_m": hypsometric_height(p_meas, p_ref_pa),
        "h_true_m": h_true, "b_p_true_pa": b_p, "b_h_true_m": b_h,
        "weather_p_true_pa": weather, "transient_p_true_pa": trans,
        "p_ref_pa": float(p_ref_pa), "T_ref_K": T_REF_K, "R_d_J_per_kgK": R_D, "g0_ms2": G0,
        "fs_hz": float(1.0 / dt), "n_samples": int(len(t)), "duration_s": float(duration_s),
        "scenario_seed": int(seed), "baro_seed": baro_seed, "baro_decimation": int(decimation),
        "baro_noise_sigma_pa": float(noise_sigma_pa), "pressure_quantum_pa": float(quantum_pa),
        "baro_rw_pa_per_sqrt_s": float(rw_pa_per_sqrt_s),
        "weather_trend_pa_per_h": float(trend_pa_per_h),
        "transients_start_frac_amp_pa_hold_s_tau_s": np.array(transients, float),
        "h_true_range_m": float(h_true.max() - h_true.min()),
        "b_h_true_min_m": float(b_h.min()), "b_h_true_max_m": float(b_h.max()),
    }
