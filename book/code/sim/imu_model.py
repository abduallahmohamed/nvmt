"""Synthetic IMU error model — the core numeric engine of the sim toolkit.

Implements, per axis, exactly the measurement models of
`book/chapters/01-imu-eye-view.tex`:

    accel:  f_tilde = S_a M_a f + b_a(t) + n_a(t)      (eq:accel-model)
    gyro:   w_tilde = S_g M_g w + b_g(t) + Gamma_g f + n_g(t)   (eq:gyro-model)

with a three-term stochastic bias b(t) = turn_on + bias_instability(t) [Gauss-
Markov] + rate_random_walk(t) [integrated white noise], plus an optional
temperature-coefficient-of-offset/scale (TCO) term driven by a supplied T(t).

All noise/bias recursions use JAX (`jax.random`, `lax.scan`) with an explicit
PRNGKey seed -> bit-for-bit reproducible given the same seed + JAX version.
Everything is returned as plain numpy arrays (SI units, see `units.py`).

TEMPERATURE-HYSTERESIS EXTENSION (sec:imu-case-study, added 2026-07-05 --
consumer-vs-high-grade case-study data dependency). A thorough commercial-safe
real-dataset search (see agent-system/memory/simulation-expert.md) found no
open, license-clear thermal-CYCLE (heating+cooling) log for a consumer-grade
IMU with downloadable raw numbers; every real hit was either non-commercial
licensed, heating-only (no hysteresis to show), or published as figures/
summary tables with no machine-readable data behind them. This model is
therefore a CLEARLY-SYNTHETIC, documented fallback (never presented as real):
it adds two independent, physically-motivated mechanisms on top of the
existing linear TCO term, both zero by default (fully backward compatible --
every existing figure/config that does not set them is bit-for-bit unaffected):

  1. Thermal die-lag (`thermal_die_lag_tau_s`): the sensing element does not
     track the measured/ambient temperature instantaneously -- there is a
     real thermal-RC lag from package to die. Modeled as a causal first-order
     lag filter of the supplied T(t) BEFORE it drives the TCO terms. On a
     time-varying T(t) (a chamber ramp, not a slow quasi-static sweep) this
     alone produces an apparent bias-vs-MEASURED-T loop (heating leg reads
     different from the cooling leg at the same nominal T), because the die
     is always "behind" the measured temperature by an amount that depends on
     dT/dt's sign. This is a real, well-documented mechanism (package
     thermal gradient / self-heating time constant); qualitatively grounded
     in Ruzza et al. 2019 (CC BY 4.0, real LSM9DS0 thermal-chamber data:
     warming stabilized in ~6s vs. cooling in ~15s -- a real, asymmetric
     heating/cooling time constant on a real consumer-grade 9-axis IMU).
  2. Explicit hysteresis loop (`bias_hysteresis`, `hysteresis_rate_scale_K_per_s`):
     an ADDITIONAL rate-and-direction-dependent offset (a simple saturating
     tanh(dT/dt) operator -- a phenomenological Duhem-type hysteresis, not a
     curve fit to any specific real device) representing package/mold-
     compound viscoelastic stress relaxation, which is direction-dependent
     (not just lagged). Amplitude grounded in the real magnitude class
     reported for consumer/COTS MEMS accelerometers by Kim & Jung, Sensors
     25(19):6131, 2025 (CC BY 4.0): pre-calibration thermal-hysteresis error
     of ~220-450 ug per device (mean 393-645 ug depending on device type) --
     see `agent-system/memory/simulation-expert.md` for the full source
     table. NOT the same part family as the book's BMI270/MTi-7 anchors, so
     used only for ORDER-OF-MAGNITUDE grounding of the modeled amplitude, not
     as a per-device datasheet citation.

Neither mechanism touches the already cite-verified linear `bias_tco` values
(BMI270 accel +/-0.25 mg/K, gyro TCO_G 0.015 dps/K; both `\\cite{bosch2026bmi270}`
already in the chapter) -- this extension only adds curvature + a heating/
cooling split on top of that already-approved straight-line term. Every
figure built from this MUST disclose "synthetic, not measured" in its caption
and `.prov.json`, per the book's figure-provenance rule (Maestro ruling,
2026-07-05) and this chapter's existing fig:placement-steps/fig:thermal-
profile honesty convention.
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import jax
import jax.numpy as jnp
from jax import lax
from scipy.signal import lfilter, lfiltic

from . import units


@dataclass
class AxisParams:
    """One sensor triad's (accel- or gyro-) deterministic + stochastic error
    parameters, all three axes at once. All fields are native SI:
    accel -> m/s^2 (bias, bias_instability), m/s^2/sqrt(Hz) (noise_density),
    (m/s^2)/sqrt(h) (rate_random_walk); gyro -> rad/s, rad/s/sqrt(Hz),
    rad/s/sqrt(h). Use `units.py` helpers to convert from datasheet units.
    """
    bias: np.ndarray = field(default_factory=lambda: np.zeros(3))
    scale: np.ndarray = field(default_factory=lambda: np.zeros(3))          # s_k, total factor = 1+s_k
    misalignment: np.ndarray = field(default_factory=lambda: np.eye(3))     # M, unit diagonal
    noise_density: np.ndarray = field(default_factory=lambda: np.zeros(3))  # native/sqrt(Hz)
    bias_instability: np.ndarray = field(default_factory=lambda: np.zeros(3))  # native (Allan floor)
    bias_instability_tau_s: float = 100.0
    rate_random_walk: np.ndarray = field(default_factory=lambda: np.zeros(3))  # native/sqrt(h)
    bias_tco: np.ndarray = field(default_factory=lambda: np.zeros(3))       # native/K (linear TCO)
    scale_tco: np.ndarray = field(default_factory=lambda: np.zeros(3))      # fractional/K
    # -- temperature-HYSTERESIS extension (see module docstring); all zero by
    # default -> byte-identical to the pre-extension model when unset.
    bias_tco_nonlin: np.ndarray = field(default_factory=lambda: np.zeros(3))  # native/K^2, curvature away from the linear TCO fit
    bias_hysteresis: np.ndarray = field(default_factory=lambda: np.zeros(3))  # native, half-loop amplitude (heating vs cooling)
    hysteresis_rate_scale_K_per_s: float = 0.02   # |dT/dt| at which the loop reaches tanh(1)~76% of full amplitude
    thermal_die_lag_tau_s: float = 0.0            # first-order package->die thermal lag (0 = no lag)

    def __post_init__(self):
        for name in ("bias", "scale", "noise_density", "bias_instability",
                     "rate_random_walk", "bias_tco", "scale_tco",
                     "bias_tco_nonlin", "bias_hysteresis"):
            v = np.asarray(getattr(self, name), dtype=float)
            assert v.shape == (3,), f"{name} must be shape (3,), got {v.shape}"
            setattr(self, name, v)
        self.misalignment = np.asarray(self.misalignment, dtype=float)
        assert self.misalignment.shape == (3, 3)

    def SM(self, T_C: Optional[float] = None, T_ref_C: float = 25.0) -> np.ndarray:
        """Return S @ M (3x3), optionally shifted by scale TCO at temperature T_C."""
        scale = self.scale.copy()
        if T_C is not None:
            scale = scale + self.scale_tco * (T_C - T_ref_C)
        S = np.diag(1.0 + scale)
        return S @ self.misalignment

    def bias_at(self, T_C: Optional[float] = None, T_ref_C: float = 25.0) -> np.ndarray:
        """Static (single-temperature) bias: linear TCO + the nonlinearity
        term. Does NOT include the hysteresis loop -- that needs a T(t)
        TIME SERIES (a direction/rate to key off), so it is only produced by
        `generate_axis_noise`'s full time-series path, never here."""
        b = self.bias.copy()
        if T_C is not None:
            dT = T_C - T_ref_C
            b = b + self.bias_tco * dT + self.bias_tco_nonlin * dT * abs(dT)
        return b


@dataclass
class IMUErrorParams:
    accel: AxisParams
    gyro: AxisParams
    g_sensitivity: np.ndarray = field(default_factory=lambda: np.zeros((3, 3)))  # rad/s per (m/s^2)
    T_ref_C: float = 25.0

    def __post_init__(self):
        self.g_sensitivity = np.asarray(self.g_sensitivity, dtype=float)
        assert self.g_sensitivity.shape == (3, 3)


_FLICKER_POLE_RATIOS = (0.2, 1.0, 5.0)  # relative to bias_instability_tau_s


def _one_gauss_markov_pole(key, n, dt, sigma_pole, tau_s):
    """Single first-order Gauss-Markov (Ornstein-Uhlenbeck) pole, stationary
    std = sigma_pole. Returns (n,3)."""
    active = (sigma_pole > 0) & (tau_s > 0)
    tau_safe = max(tau_s, 1e-9)
    phi = float(np.exp(-dt / tau_safe))
    q = sigma_pole * np.sqrt(max(1.0 - phi ** 2, 0.0))

    def step(b, eps):
        b_new = phi * b + q * eps
        return b_new, b_new

    eps = jax.random.normal(key, (n, 3))
    b0 = jnp.zeros(3)
    _, traj = lax.scan(step, b0, eps)
    traj = jnp.where(jnp.asarray(active), traj, 0.0)
    return traj


def _gauss_markov_process(key, n, dt, sigma_target, tau_s, floor_constant=0.664):
    """Bias-instability process approximated as a SUM of 3 first-order
    Gauss-Markov (Ornstein-Uhlenbeck) poles at staggered correlation times
    (`_FLICKER_POLE_RATIOS` x `tau_s`), a standard practical trick for
    broadening a single OU process's narrow Allan-deviation "hump" into a
    wider quasi-flat plateau that behaves like real 1/f flicker noise over
    a useful span of averaging times (a single pole's plateau is too
    narrow: its Allan deviation keeps rising past its own correlation time
    then falls again at long tau, since a lone OU process is bounded/
    stationary, unlike true flicker noise or a random walk).

    Equal-variance split across the 3 poles, total stationary std =
    sigma_target/floor_constant (empirically calibrated, see
    `book/code/sim/selftest.py`, so that the RESULTING Allan-deviation
    floor lands at ~sigma_target, matching `units.gm_bias_instability_sigma`
    docs). Returns (n,3) array; tau_s == 0 (or sigma_target == 0) -> zeros.
    """
    sigma_total = units.gm_bias_instability_sigma(sigma_target, floor_constant)  # (3,)
    n_poles = len(_FLICKER_POLE_RATIOS)
    sigma_pole = sigma_total / np.sqrt(n_poles)
    keys = jax.random.split(key, n_poles)
    total = jnp.zeros((n, 3))
    for ratio, k in zip(_FLICKER_POLE_RATIOS, keys):
        total = total + _one_gauss_markov_pole(k, n, dt, sigma_pole, tau_s * ratio)
    return np.asarray(total)


def _random_walk_process(key, n, dt, rrw_coeff):
    """Bias-level random walk (RRW): step std = units.rrw_step_sigma.
    Returns (n,3) array of the wandering bias component (starts at 0)."""
    q = units.rrw_step_sigma(rrw_coeff, dt)  # (3,)

    def step(b, eps):
        b_new = b + q * eps
        return b_new, b_new

    eps = jax.random.normal(key, (n, 3))
    b0 = jnp.zeros(3)
    _, traj = lax.scan(step, b0, eps)
    return np.asarray(traj)


def _thermal_die_lag(T_series: np.ndarray, dt: float, tau_s: float) -> np.ndarray:
    """Causal first-order (RC) lag of a measured/ambient temperature series,
    representing the package->die thermal lag (module docstring, mechanism
    1). `tau_s <= 0` returns T_series unchanged (no lag). Deterministic, no
    RNG -- same T_series always gives the same T_die."""
    T_series = np.asarray(T_series, dtype=float)
    if tau_s <= 0:
        return T_series
    a = float(np.exp(-dt / tau_s))
    # y[k] = a*y[k-1] + (1-a)*x[k]; initialize the filter's internal state so
    # y[0] == x[0] exactly (no startup transient from an assumed-zero state).
    zi = lfiltic([1 - a], [1, -a], [T_series[0]], [T_series[0]])
    T_die, _ = lfilter([1 - a], [1, -a], T_series, zi=zi)
    return T_die


def generate_axis_noise(axis: AxisParams, n: int, fs_hz: float, seed: int,
                         T_series: Optional[np.ndarray] = None,
                         T_ref_C: float = 25.0):
    """Generate the full additive bias(t) + white-noise(t) for one triad.

    Returns dict with keys: white (n,3), bias_instability (n,3),
    rate_random_walk (n,3), tco (n,3), turn_on (3,), total (n,3)
    = turn_on + bias_instability + rate_random_walk + tco (the b(t) term
    added on top of S@M@true in the measurement model), plus white separately.

    When `T_series` varies with time (not a static single value) and the axis
    carries nonzero `thermal_die_lag_tau_s` / `bias_hysteresis`, `tco` also
    includes the temperature-HYSTERESIS extension (module docstring): a
    die-lag term (mechanism 1) plus an explicit rate/direction-dependent loop
    (mechanism 2). Both are zero when those fields are left at their
    defaults, so this is a strict superset of the original linear-TCO-only
    behavior. Extra diagnostic keys `tco_linear`, `tco_nonlinear`,
    `hysteresis`, `T_die` are always returned (zeros/T_series-copy when the
    extension is inactive) so a chapter script can disentangle the loop.
    """
    dt = 1.0 / fs_hz
    key = jax.random.PRNGKey(seed)
    k_white, k_bi, k_rrw = jax.random.split(key, 3)

    white_sigma = units.white_sample_sigma(axis.noise_density, fs_hz)  # (3,)
    white = np.asarray(jax.random.normal(k_white, (n, 3)) * white_sigma)

    bias_instability = _gauss_markov_process(k_bi, n, dt, axis.bias_instability,
                                              axis.bias_instability_tau_s)
    rrw = _random_walk_process(k_rrw, n, dt, axis.rate_random_walk)

    if T_series is not None:
        T_arr = np.asarray(T_series, dtype=float)
        T_die = _thermal_die_lag(T_arr, dt, axis.thermal_die_lag_tau_s)
        dT = T_die - T_ref_C
        tco_linear = axis.bias_tco[None, :] * dT[:, None]
        tco_nonlinear = axis.bias_tco_nonlin[None, :] * (dT * np.abs(dT))[:, None]
        if np.any(axis.bias_hysteresis != 0.0) and n > 1:
            dTdt = np.gradient(T_die, dt)
            loop_shape = np.tanh(dTdt / max(axis.hysteresis_rate_scale_K_per_s, 1e-12))
            hysteresis = axis.bias_hysteresis[None, :] * loop_shape[:, None]
        else:
            hysteresis = np.zeros((n, 3))
        tco = tco_linear + tco_nonlinear + hysteresis
    else:
        T_die = None
        tco_linear = np.zeros((n, 3))
        tco_nonlinear = np.zeros((n, 3))
        hysteresis = np.zeros((n, 3))
        tco = np.zeros((n, 3))

    total = axis.bias[None, :] + bias_instability + rrw + tco
    return {
        "white": white,
        "bias_instability": bias_instability,
        "rate_random_walk": rrw,
        "tco": tco,
        "tco_linear": tco_linear,
        "tco_nonlinear": tco_nonlinear,
        "hysteresis": hysteresis,
        "T_die": T_die,
        "turn_on": axis.bias.copy(),
        "total": total,
    }


def apply_measurement_model(f_true: np.ndarray, w_true: np.ndarray,
                             params: IMUErrorParams, fs_hz: float, seed: int,
                             T_series: Optional[np.ndarray] = None):
    """Apply eq:accel-model / eq:gyro-model to noiseless truth trajectories.

    f_true, w_true: (N,3) true specific force (m/s^2) and true angular rate
    (rad/s) in body axes (noiseless). Returns (accel_meas, gyro_meas, comps)
    where comps is a dict with 'accel' and 'gyro' sub-dicts (see
    `generate_axis_noise`), useful for validating injected-vs-recovered
    truth in a chapter script.
    """
    f_true = np.asarray(f_true, dtype=float)
    w_true = np.asarray(w_true, dtype=float)
    n = f_true.shape[0]
    assert f_true.shape == (n, 3) and w_true.shape == (n, 3)

    accel_noise = generate_axis_noise(params.accel, n, fs_hz, seed, T_series, params.T_ref_C)
    gyro_noise = generate_axis_noise(params.gyro, n, fs_hz, seed + 1, T_series, params.T_ref_C)

    if T_series is not None:
        SM_a = np.stack([params.accel.SM(T, params.T_ref_C) for T in T_series])  # (N,3,3)
        SM_g = np.stack([params.gyro.SM(T, params.T_ref_C) for T in T_series])
        accel_clean = np.einsum("nij,nj->ni", SM_a, f_true)
        gyro_clean = np.einsum("nij,nj->ni", SM_g, w_true)
    else:
        SM_a = params.accel.SM()
        SM_g = params.gyro.SM()
        accel_clean = f_true @ SM_a.T
        gyro_clean = w_true @ SM_g.T

    g_sensitivity_term = f_true @ params.g_sensitivity.T

    accel_meas = accel_clean + accel_noise["total"] + accel_noise["white"]
    gyro_meas = gyro_clean + g_sensitivity_term + gyro_noise["total"] + gyro_noise["white"]

    comps = {"accel": accel_noise, "gyro": gyro_noise, "g_sensitivity_term": g_sensitivity_term}
    return accel_meas, gyro_meas, comps
