"""Unit conversions for the sim toolkit.

Internal convention (used by every array returned from this package):
    accel     -> m/s^2 (SI)
    gyro      -> rad/s (SI)
    mag       -> microtesla (uT)
    time      -> seconds
    temperature -> degrees Celsius

Datasheets and the book's prose use "field" units (ug, deg/s, deg/h,
deg/sqrt(h), (m/s)/sqrt(h)); convert at the boundary, exactly per Ch1's
"Field note: g or m/s^2?" convention (book/chapters/01-imu-eye-view.tex).
Never mix internal SI arrays with field-unit scalars without going through
one of these functions.
"""
import numpy as np

G0 = 9.80665            # standard gravity, m/s^2 (exact, by definition)
SECONDS_PER_HOUR = 3600.0
SQRT_S_PER_SQRT_H = 60.0  # sqrt(3600); converts sqrt(s)-domain <-> sqrt(h)-domain


# ---- accelerometer -----------------------------------------------------
def ug_to_ms2(x_ug):
    """micro-g -> m/s^2."""
    return np.asarray(x_ug) * 1e-6 * G0


def ms2_to_ug(x_ms2):
    """m/s^2 -> micro-g."""
    return np.asarray(x_ms2) / (1e-6 * G0)


def mg_to_ms2(x_mg):
    return np.asarray(x_mg) * 1e-3 * G0


def g_to_ms2(x_g):
    return np.asarray(x_g) * G0


# ---- gyroscope -----------------------------------------------------------
def dps_to_radps(x_dps):
    """deg/s -> rad/s."""
    return np.asarray(x_dps) * np.pi / 180.0


def radps_to_dps(x_radps):
    return np.asarray(x_radps) * 180.0 / np.pi


def dph_to_radps(x_dph):
    """deg/h -> rad/s."""
    return dps_to_radps(np.asarray(x_dph) / SECONDS_PER_HOUR)


def radps_to_dph(x_radps):
    return radps_to_dps(x_radps) * SECONDS_PER_HOUR


# ---- random-walk / noise-density conversions ------------------------------
# ARW (deg/sqrt(h)) = noise density (deg/s/sqrt(Hz)) * 60  -- eq. used at
# book/chapters/01-imu-eye-view.tex "0.003 * 60 = 0.18". Same factor converts
# VRW <-> accel noise density since it is the same sqrt(s)<->sqrt(h) algebra
# regardless of base unit (deg/s or m/s^2).
def noise_density_to_random_walk(nd_per_sqrt_hz):
    """native-unit/sqrt(Hz) -> native-unit/sqrt(h) (ARW or VRW)."""
    return np.asarray(nd_per_sqrt_hz) * SQRT_S_PER_SQRT_H


def random_walk_to_noise_density(rw_per_sqrt_h):
    """native-unit/sqrt(h) -> native-unit/sqrt(Hz)."""
    return np.asarray(rw_per_sqrt_h) / SQRT_S_PER_SQRT_H


def white_sample_sigma(noise_density_per_sqrt_hz, fs_hz):
    """Discrete-time sample std from a continuous-time noise density.

    Standard IMU-simulation discretization (Groves 2013 Ch.4; matches the
    convention used by common open inertial simulators): for a sensor with
    (one-sided) white-noise density N [native-unit/sqrt(Hz)] sampled at fs,
    the i.i.d. per-sample noise added to the rate/specific-force reading has
    std = N * sqrt(fs). Units check: [native/s/sqrt(Hz)] * sqrt(Hz) = native/s.
    """
    return np.asarray(noise_density_per_sqrt_hz) * np.sqrt(fs_hz)


def rrw_step_sigma(rrw_per_sqrt_h_per_h, dt_s):
    """Per-step std of a bias-level random walk (RRW), in the SAME native
    bias unit as `rrw_per_sqrt_h_per_h`'s numerator (e.g. deg/h for gyro RRW
    quoted in deg/h/sqrt(h)).

    Derivation: target Var(bias(t)) = RRW^2 * (t / 3600) with t in seconds.
    A discrete random walk bias[k+1] = bias[k] + q*randn() accumulates
    Var(bias[n]) = n * q^2 = (t/dt) * q^2. Equate and solve:
        q = RRW * sqrt(dt) / 60
    (same sqrt(s)<->sqrt(h) factor as noise_density_to_random_walk).
    """
    return np.asarray(rrw_per_sqrt_h_per_h) * np.sqrt(dt_s) / SQRT_S_PER_SQRT_H


def gm_bias_instability_sigma(bias_instability, floor_constant=0.664):
    """Stationary std of the Gauss-Markov process whose Allan-deviation floor
    reproduces the target `bias_instability` value.

    IEEE Std 952-1997 / Allan (1966) constant: the Allan-deviation floor of a
    flicker-noise (bias-instability) process equals `floor_constant` (~0.664,
    i.e. sqrt(2 ln 2 / pi)) times the process's own 1-sigma magnitude. We
    approximate flicker noise with a first-order Gauss-Markov (OU) process
    (standard simulation practice), so its target stationary std is
    `bias_instability / floor_constant`. See book/chapters/01-imu-eye-view.tex
    sec:allan-variance ("up to a known constant factor ~ 0.664").
    """
    return np.asarray(bias_instability) / floor_constant
