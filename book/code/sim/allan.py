"""Overlapping Allan deviation + slope-fit helpers -- eq:allan-def
(book/chapters/01-imu-eye-view.tex sec:allan-variance), shared by
01_noise_budget, 01_accel_calibration, and 01_gyro_calibration.

All arrays here are in whatever native unit `y` is expressed in (this
package always calls it with SI: rad/s for gyro, m/s^2 for accel -- see
units.py); the `gyro_terms_from_allan` / `accel_terms_from_allan`
convenience wrappers convert the fitted coefficients to the book's
datasheet-style units (deg/sqrt(h) ARW, deg/h bias instability, etc).

Derivations (kept explicit so the self-test can *check* recovery, not just
assert it):
  - White noise (ARW/VRW): sigma_A(tau) = N / sqrt(tau), N = noise density
    in native/sqrt(Hz). At tau = 1 s, sigma_A(1) = N numerically. This is
    the "read ARW/VRW at tau=1s" recipe in sec:allan-variance.
  - Bias instability: Allan-deviation floor (curve minimum) ~= 0.6642 *
    sigma_gm, where sigma_gm is the stationary std of the first-order
    Gauss-Markov process used to approximate flicker noise (IEEE Std
    952-1997 / Allan 1966 constant, cited in the chapter as "~0.664").
    Approximate by construction (GM != true 1/f) -- expect a coarser
    match than white-noise/RRW recovery.
  - Rate random walk: a Wiener-process bias term with continuous diffusion
    sigma_rw (native/sqrt(s)) contributes sigma_A(tau) = sigma_rw *
    sqrt(tau/3) (IEEE Std 952-1997 "rate random walk" term, +1/2 slope).
"""
from typing import Optional, Tuple
import numpy as np

from . import units


def overlapping_allan_deviation(y: np.ndarray, dt: float, n_taus: int = 100,
                                 min_m: int = 1, max_m: Optional[int] = None
                                 ) -> Tuple[np.ndarray, np.ndarray]:
    """Overlapping Allan deviation via the standard cumulative-sum ("phase")
    formula (mathematically equivalent to eq:allan-def's bin-mean form, and
    the fast O(N log N)-friendly way to compute it):

        theta[k]   = dt * cumsum(y)[k]        (phase / integrated quantity)
        AVAR(m*dt) = mean((theta[k+2m] - 2 theta[k+m] + theta[k])^2)
                     / (2 (m dt)^2)

    Returns (tau, sigma_A), tau log-spaced from `min_m*dt` to `max_m*dt`.
    """
    y = np.asarray(y, dtype=float).ravel()
    n = y.shape[0]
    if max_m is None:
        max_m = max(n // 4, min_m + 1)
    max_m = min(max_m, n // 2 - 1)
    if max_m <= min_m:
        raise ValueError(f"log too short ({n} samples) for min_m={min_m}, max_m={max_m}")

    theta = np.concatenate([[0.0], np.cumsum(y) * dt])  # length n+1
    ms = np.unique(np.round(np.logspace(np.log10(min_m), np.log10(max_m), n_taus)).astype(int))
    ms = ms[(ms >= 1) & (ms <= max_m)]

    tau = ms.astype(float) * dt
    sigma2 = np.empty(ms.shape[0])
    for i, m in enumerate(ms):
        t0 = theta[0: n + 1 - 2 * m]
        t1 = theta[m: n + 1 - m]
        t2 = theta[2 * m: n + 1]
        diff = t2 - 2 * t1 + t0
        sigma2[i] = np.mean(diff ** 2) / (2.0 * (m * dt) ** 2)
    return tau, np.sqrt(sigma2)


def _log_interp(tau: np.ndarray, sigma_A: np.ndarray, tau_query: float) -> float:
    """Interpolate sigma_A at tau_query on log-log axes (linear in log-log)."""
    log_tau, log_sig = np.log(tau), np.log(sigma_A)
    return float(np.exp(np.interp(np.log(tau_query), log_tau, log_sig)))


def fit_allan_slopes(tau: np.ndarray, sigma_A: np.ndarray, tau_arw_s: float = 1.0,
                      rrw_slope_threshold: float = 0.3, rrw_tail_frac: float = 0.3
                      ) -> dict:
    """Extract the three stochastic terms from an Allan-deviation curve.

    Returns dict:
      white_noise_at_1s   -- sigma_A(tau_arw_s), native/sqrt(Hz) numeric (= ND)
      bias_instability_floor -- min(sigma_A), native units (raw curve floor)
      tau_floor_s         -- tau at the floor
      rrw_sigma_rw        -- Wiener-process diffusion coeff, native/sqrt(s),
                              or None if no rising (+1/2) tail is detected
      slopes              -- (tau, local log-log slope) for diagnostics/plots
    """
    tau = np.asarray(tau, dtype=float); sigma_A = np.asarray(sigma_A, dtype=float)
    order = np.argsort(tau)
    tau, sigma_A = tau[order], sigma_A[order]

    white_at_1s = _log_interp(tau, sigma_A, tau_arw_s)

    log_tau, log_sig = np.log(tau), np.log(sigma_A)
    local_slope = np.gradient(log_sig, log_tau)

    # Bias-instability floor = the FIRST local minimum (falling -1/2 white
    # noise turning to rising/flat), not the curve's global minimum: a lone
    # first-order Gauss-Markov bias process (our synthetic bias-instability
    # model) forms a HUMP that itself eventually decays at tau >> tau_c
    # (it is stationary/bounded, unlike RRW), so on a log tau grid wide
    # enough to include that decay a naive global argmin would pick a point
    # on the GM hump's own far tail instead of the true white/BI crossover.
    # A real device's flicker-noise floor is much flatter over a wide tau
    # range, so this distinction rarely matters there -- it matters here
    # because our teaching approximation is a single-pole GM process.
    sign_change = np.where((local_slope[:-1] < 0) & (local_slope[1:] >= 0))[0]
    i_floor = int(sign_change[0] + 1) if sign_change.size > 0 else int(np.argmin(sigma_A))
    floor = float(sigma_A[i_floor])
    tau_floor = float(tau[i_floor])

    n = tau.shape[0]
    tail_start = int(n * (1 - rrw_tail_frac))
    tail_idx = np.arange(max(tail_start, i_floor + 1), n)
    rrw_sigma_rw = None
    if tail_idx.size >= 3:
        rising = tail_idx[local_slope[tail_idx] > rrw_slope_threshold]
        if rising.size >= 2:
            # sigma_A(tau) = sigma_rw * sqrt(tau/3) -> sigma_rw = sigma_A / sqrt(tau/3)
            est = sigma_A[rising] / np.sqrt(tau[rising] / 3.0)
            rrw_sigma_rw = float(np.median(est))

    return {
        "white_noise_at_1s": white_at_1s,
        "bias_instability_floor": floor,
        "tau_floor_s": tau_floor,
        "rrw_sigma_rw": rrw_sigma_rw,
        "slopes": (tau, local_slope),
    }


def gyro_terms_from_allan(tau: np.ndarray, sigma_A_radps: np.ndarray) -> dict:
    """Fitted terms in book-standard gyro units: ARW deg/sqrt(h),
    bias instability deg/h, RRW deg/h/sqrt(h)."""
    fit = fit_allan_slopes(tau, sigma_A_radps)
    nd_dps = units.radps_to_dps(fit["white_noise_at_1s"])
    arw = units.noise_density_to_random_walk(nd_dps)
    bias_instab_dph = units.radps_to_dph(fit["bias_instability_floor"])
    rrw = None
    if fit["rrw_sigma_rw"] is not None:
        sigma_rw_radps_per_sqrts = fit["rrw_sigma_rw"]
        rrw_radps_per_sqrth = sigma_rw_radps_per_sqrts * units.SQRT_S_PER_SQRT_H
        rrw = units.radps_to_dph(rrw_radps_per_sqrth)
    return {"ARW_deg_sqrth": arw, "bias_instability_deg_h": bias_instab_dph,
            "RRW_deg_h_sqrth": rrw, "tau_floor_s": fit["tau_floor_s"]}


def accel_terms_from_allan(tau: np.ndarray, sigma_A_ms2: np.ndarray) -> dict:
    """Fitted terms in book-standard accel units: VRW (m/s)/sqrt(h),
    bias instability ug, RRW (m/s^2)/h... reported per-hour/sqrt(h)."""
    fit = fit_allan_slopes(tau, sigma_A_ms2)
    vrw = units.noise_density_to_random_walk(fit["white_noise_at_1s"])
    bias_instab_ug = units.ms2_to_ug(fit["bias_instability_floor"])
    rrw = None
    if fit["rrw_sigma_rw"] is not None:
        rrw = fit["rrw_sigma_rw"] * units.SQRT_S_PER_SQRT_H  # (m/s^2)/sqrt(h)
    return {"VRW_ms_sqrth": vrw, "bias_instability_ug": bias_instab_ug,
            "RRW_ms2_sqrth": rrw, "tau_floor_s": fit["tau_floor_s"]}
