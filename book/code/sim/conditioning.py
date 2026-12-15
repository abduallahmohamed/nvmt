"""nvmt signal conditioning -- the IMU/magnetometer signal-recovery toolkit Ch4 builds
(book/chapters/04-signal-conditioning.tex).

Each corruption gets the tool matched to it, with an honest recoverable-vs-destroyed
line (CH4-R4):
  - impulse transients (taps, footfalls) -> running-median + Hampel detect/repair
    (eq:sc-hampel): a NONLINEAR order-statistic that rejects the outlier instead of
    averaging it in.
  - continuous vibration (motors/HVAC/road) -> a fixed second-order notch (eq:sc-notch)
    for a stable line, an LMS adaptive canceler (eq:sc-lms) for a drifting one, and
    reference-free spectral subtraction.
  - saturation/clipping -> a tuning-free rail detector (|x| ~ a_FS + flat-top run) and
    short-gap cubic-spline reconstruction that REFUSES to invent a long gap.
  - mechanical stress -> detection by a broken invariant (bias-vs-history / field-norm),
    read as a calibration-invalidation event, not drift (ties Ch2).

The centrepiece is the per-sample HEALTH FLAG. The most important output of conditioning
is not the cleaned signal, it is the scalar quality flag that tells the downstream
estimator when to believe the sample (sec:sc-unknown-state). The SAME interface is
consumed by the Ch3 attitude filter's gating and by the Ch6 outdoor tracker (which
coasts / down-weights on a low-trust sample), so it is designed once here.
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

# ---------------------------------------------------------------------------
# per-sample health flags (uint8 bitmask) -- the interface Ch4/Ch6 share
# ---------------------------------------------------------------------------
HEALTH_OK = 0
HEALTH_IMPULSE = 1            # an impulse was detected and repaired here
HEALTH_VIBRATION = 2          # vibration was suppressed on this stream
HEALTH_RAIL = 4              # the sample railed (saturated)
HEALTH_RECONSTRUCTED = 8     # the sample was reconstructed (short-gap spline)
HEALTH_UNRECOVERABLE = 16    # flagged unrecoverable -> the estimator should COAST
HEALTH_INVARIANT_BROKEN = 32  # a calibration invariant broke (stress event)

_FLAG_NAMES = {HEALTH_IMPULSE: "impulse", HEALTH_VIBRATION: "vibration", HEALTH_RAIL: "rail",
               HEALTH_RECONSTRUCTED: "reconstructed", HEALTH_UNRECOVERABLE: "unrecoverable",
               HEALTH_INVARIANT_BROKEN: "invariant_broken"}


def health_trust(flags):
    """Map per-sample health flags to a trust weight in [0,1] for the estimator.
    An UNRECOVERABLE sample (a long clip, a coasted stretch) gets 0 -> the filter
    should predict-only there; everything else is trusted (a repaired/reconstructed
    sample is a conservative estimate, not a fabrication). INVARIANT_BROKEN does not
    zero the trust by itself -- it signals "re-baseline the calibration", handled by
    the calibration layer, not by dropping the sample."""
    flags = np.asarray(flags)
    return np.where(flags & HEALTH_UNRECOVERABLE, 0.0, 1.0)


def describe_flags(flag):
    """Human-readable list of the reasons set in one flag value."""
    return [name for bit, name in _FLAG_NAMES.items() if flag & bit] or ["ok"]


# ---------------------------------------------------------------------------
# impulse transients: running median + Hampel (sec:sc-transients)
# ---------------------------------------------------------------------------
def _rolling_median(x, k):
    from scipy.ndimage import median_filter
    return median_filter(x, size=2 * k + 1, mode="nearest")


def running_median(x, k=3):
    """Median filter of half-width k, per channel. The blunt order-statistic tool:
    removes impulses but edits every sample."""
    x = np.asarray(x, float)
    if x.ndim == 1:
        return _rolling_median(x, k)
    return np.stack([_rolling_median(x[:, c], k) for c in range(x.shape[1])], axis=1)


def hampel(x, k=7, n_sigma=3.0):
    """Hampel impulse detector + repair (eq:sc-hampel). In a sliding window of
    half-width k, compute the median m and the scaled MAD S = 1.4826*MAD; declare a
    sample an outlier when |x - m| > n_sigma*S and replace ONLY those by m, leaving
    every clean sample untouched. Returns (repaired, outlier_mask). Works per channel
    on (N,) or (N,3).

    POPULATION-SENSITIVITY (2026-09-22, Cody2/Ivy, book/code/04_case_study.py's Ch4
    case study): `noise_floor` below is a GLOBAL statistic -- one number per channel,
    computed once over WHATEVER array `x` is, not per-window. Call this on a mixed
    record (a quiet REST stretch concatenated with an active MOVEMENT phase) and the
    floor is dragged down by the quiet majority, then applied UNCHANGED to the active
    phase, where it is too low and over-triggers there. Measured on a real BROAD
    trial: computing the floor over a movement+rest record gives a per-axis gyro floor
    of about 0.008-0.017 rad/s; computing it on the movement phase alone (excluding
    rest entirely) raises it to about 0.027-0.065 rad/s -- a 3.4-3.9x difference that
    swings the movement-phase flag count by more than an order of magnitude (5,192 ->
    150 samples on that trial, holding k/n_sigma fixed). Call this on the SAME
    population you intend the floor to represent: if you are detecting outliers within
    one phase of a longer record, slice to that phase first rather than passing the
    whole record and expecting the floor to adapt locally -- it does not, by design
    (that is the point of a GLOBAL floor: it must not implode to zero locally, but the
    price is that it is not local either)."""
    x = np.asarray(x, float)
    if x.ndim == 1:
        m = _rolling_median(x, k)
        S = 1.4826 * _rolling_median(np.abs(x - m), k)
        # Floor the local scale with a GLOBAL robust noise estimate so it cannot
        # implode to zero on a smooth, low-noise stretch (the classic Hampel
        # "implosion", Pearson 2016): the MAD of the first difference estimates the
        # sample-to-sample noise sigma robustly, ignoring both the slow signal and
        # the spikes. Without this floor a clean sample that merely differs from its
        # local median by a hair reads as an infinite-sigma outlier.
        noise_floor = 1.4826 * np.median(np.abs(np.diff(x))) / np.sqrt(2.0)
        S = np.maximum(S, noise_floor)
        out = np.abs(x - m) > n_sigma * np.maximum(S, 1e-12)
        rep = np.where(out, m, x)
        return rep, out
    reps, masks = [], []
    for c in range(x.shape[1]):
        r, o = hampel(x[:, c], k, n_sigma)
        reps.append(r); masks.append(o)
    return np.stack(reps, axis=1), np.stack(masks, axis=1)


# ---------------------------------------------------------------------------
# continuous vibration: notch, LMS, spectral subtraction (sec:sc-vibration)
# ---------------------------------------------------------------------------
def notch_filter(x, f0, fs, r=0.98, zero_phase=False):
    """Second-order digital notch (eq:sc-notch): a zero on the unit circle at
    +/-omega_0 kills the line, poles at radius r < 1 keep the rest flat. r near 1 =
    narrow/surgical, smaller r = wider/gentler. Causal `lfilter` by default (shows the
    real phase drag near f0); `zero_phase` uses filtfilt for a display-only comparison."""
    from scipy.signal import lfilter, lfilter_zi, filtfilt
    w0 = 2 * np.pi * f0 / fs
    b = np.array([1.0, -2.0 * np.cos(w0), 1.0])
    a = np.array([1.0, -2.0 * r * np.cos(w0), r * r])
    x = np.asarray(x, float)

    def _apply(col):
        if zero_phase:
            return filtfilt(b, a, col)
        # initialize the filter state to the signal's first value so a large DC (e.g.
        # gravity on the accelerometer) does not ring through a catastrophic startup
        # transient -- the notch passes DC, but a zero-state causal filter would not.
        zi = lfilter_zi(b, a) * col[0]
        return lfilter(b, a, col, zi=zi)[0]

    if x.ndim == 1:
        return _apply(x)
    return np.stack([_apply(x[:, c]) for c in range(x.shape[1])], axis=1)


def lms_canceler(x, reference, mu=0.01, n_taps=8):
    """LMS adaptive interference canceler (eq:sc-lms). Drives an FIR filter of the
    `reference` (a signal correlated with the vibration -- a tacho, wheel speed, or a
    self-generated oscillator locked to the tracked line) to subtract whatever in `x`
    correlates with it, and follows the line as it drifts. Returns (cleaned, weights).
    `x` is 1-D."""
    x = np.asarray(x, float).ravel()
    ref = np.asarray(reference, float).ravel()
    n = len(x)
    w = np.zeros(n_taps)
    out = np.empty(n)
    buf = np.zeros(n_taps)
    for t in range(n):
        buf[1:] = buf[:-1]; buf[0] = ref[t]
        yhat = w @ buf                       # estimate of the correlated interference
        e = x[t] - yhat                       # residual = the wanted signal
        w = w + mu * e * buf                  # eq:sc-lms
        out[t] = e
    return out, w


def oscillator_reference(f0, fs, n, phase=0.0):
    """A self-generated cosine reference at f0 (+ a quadrature companion via a 2-tap
    LMS), for canceling a tracked line when no external tacho exists."""
    t = np.arange(n) / fs
    return np.cos(2 * np.pi * f0 * t + phase)


def spectral_subtraction(x, fs, noise_segment, floor=0.05):
    """Reference-free vibration suppression: estimate the vibration magnitude spectrum
    from a segment believed motion-quiet, then subtract that template from the running
    signal's magnitude spectrum (phase kept). More fragile than a tracked notch (it
    assumes the measured template still holds) but needs no tacho. `x` is 1-D."""
    x = np.asarray(x, float).ravel()
    N = len(x)
    X = np.fft.rfft(x)
    noise = np.asarray(noise_segment, float).ravel()
    Nn = np.abs(np.fft.rfft(noise, n=N)) * np.sqrt(N / max(len(noise), 1))
    mag = np.maximum(np.abs(X) - Nn, floor * np.abs(X))
    return np.fft.irfft(mag * np.exp(1j * np.angle(X)), n=N)


def welch_psd(x, fs, nperseg=1024):
    from scipy.signal import welch
    f, p = welch(np.asarray(x, float).ravel(), fs=fs, nperseg=min(nperseg, len(x)))
    return f, p


# ---------------------------------------------------------------------------
# saturation / clipping: rail detect + short-gap reconstruction (sec:sc-clipping)
# ---------------------------------------------------------------------------
def detect_rail(x, a_fs, min_run=3, tol=0.005):
    """Rail (saturation) detector. A sample rails when it sits within `tol` of the
    known full-scale +/-a_FS AND belongs to a flat-topped run of at least `min_run`
    consecutive railed samples (either signature alone can be a coincidence; together
    at full scale they are saturation). Tuning-free: a_FS is a device constant.
    Returns a boolean mask, per channel."""
    x = np.asarray(x, float)
    if x.ndim > 1:
        return np.stack([detect_rail(x[:, c], a_fs, min_run, tol) for c in range(x.shape[1])], axis=1)
    near = np.abs(np.abs(x) - a_fs) <= tol * a_fs
    mask = np.zeros(len(x), bool)
    i = 0
    while i < len(x):
        if near[i]:
            j = i
            while j < len(x) and near[j] and np.sign(x[j]) == np.sign(x[i]):
                j += 1
            if j - i >= min_run:
                mask[i:j] = True
            i = j
        else:
            i += 1
    return mask


def reconstruct_gaps(x, rail_mask, max_gap, clamp=True):
    """Reconstruct short railed gaps by cubic-spline infill anchored on clean samples
    each side; flag any run longer than `max_gap` as UNRECOVERABLE rather than fill it
    (a long gap offers the model nothing real to anchor on -- reconstruction there is
    fabrication, sec:sc-clipping). Returns (repaired, reconstructed_mask, unrecoverable_mask).

    `clamp` (default True, sec:sc-clipping): a railed sample is not a missing sample, it
    is a ONE-SIDED MEASUREMENT -- the sensor asserts |truth| >= |recorded rail value|,
    with the sign of the rail it hit. A plain interpolator is free to ignore that and
    routinely does: on the Ch4 figure cache 9 of 20 infilled samples come back INSIDE
    the rail, i.e. at a magnitude the recording had already excluded, where the infill
    is a WORSE estimate than the railed sample it replaced. Clamping every flagged
    sample to at least the railed magnitude (same sign) costs one line, removes a
    failure the measurement alone is enough to catch, and can never push a sample away
    from truth: truth is on the far side of the rail by construction. It does NOT make
    the rest of the interpolation right -- a reconstruction is still a model, not a
    measurement. Pass `clamp=False` for the unguarded legacy behaviour (fig:sc-clipping
    deliberately prints the unclamped artefact, so its committed cache is generated with
    the clamp off and stays bit-reproducible).

    The floor is the recorded railed sample itself, not the nominal a_FS, so a detector
    tolerance (`detect_rail(tol=...)`) can never clamp a sample past what was measured.
    """
    from scipy.interpolate import CubicSpline
    x = np.asarray(x, float).copy()
    railed_value = x.copy()                    # pre-infill: the one-sided measurements
    rail_mask = np.asarray(rail_mask, bool)
    rec = np.zeros(len(x), bool); unr = np.zeros(len(x), bool)
    idx = np.arange(len(x))
    i = 0
    while i < len(x):
        if rail_mask[i]:
            j = i
            while j < len(x) and rail_mask[j]:
                j += 1
            lo = max(i - 4, 0); hi = min(j + 4, len(x))
            anchors = np.concatenate([idx[lo:i], idx[j:hi]])
            if (j - i) <= max_gap and len(idx[lo:i]) >= 2 and len(idx[j:hi]) >= 2:
                cs = CubicSpline(anchors, x[anchors])
                x[i:j] = cs(idx[i:j]); rec[i:j] = True
            else:
                unr[i:j] = True
            i = j
        else:
            i += 1
    if clamp and rec.any():
        # s * max(s * fill, |railed|): hold the fill at the rail or beyond it, on the
        # side the sensor pinned to. Also repairs a fill that crossed zero entirely.
        s = np.sign(railed_value[rec])
        s[s == 0] = 1.0
        x[rec] = s * np.maximum(s * x[rec], np.abs(railed_value[rec]))
    return x, rec, unr


def inside_rail_split(recorded, reconstructed, reconstructed_mask, truth=None, t=None):
    """Per-run audit of a rail reconstruction: how many infilled samples came back
    INSIDE the rail, i.e. at a magnitude below the recorded railed sample they
    replaced (the one-sided measurement `reconstruct_gaps(clamp=True)` enforces).

    A "run" is a maximal contiguous stretch of `reconstructed_mask`; a single clean
    sample between two railed stretches therefore splits them into two runs. With
    `truth`, each run also reports how many infilled samples are a WORSE estimate than
    the railed sample they replaced, and both RMSEs. With `t`, each run reports its
    first/last timestamp. This is the ONE evaluator for the fig:sc-clipping split
    (cache `04_clipping.npz`, figure sidecar `headline_numbers.inside_rail_split`).

    Returns a JSON-ready dict: totals plus a `runs` list in time order.
    """
    rec_in = np.asarray(recorded, float)
    rec_out = np.asarray(reconstructed, float)
    m = np.asarray(reconstructed_mask, bool)
    inside = m & (np.abs(rec_out) < np.abs(rec_in))
    idx = np.flatnonzero(m)
    runs = []
    if idx.size:
        breaks = np.flatnonzero(np.diff(idx) > 1) + 1
        for seg in np.split(idx, breaks):
            r = {"first_index": int(seg[0]), "last_index": int(seg[-1]),
                 "n_reconstructed": int(seg.size),
                 "n_inside_rail": int(inside[seg].sum())}
            if t is not None:
                tt = np.asarray(t, float)
                r["t_first_s"] = float(tt[seg[0]]); r["t_last_s"] = float(tt[seg[-1]])
            if truth is not None:
                tr = np.asarray(truth, float)[seg]
                e_fill = np.abs(rec_out[seg] - tr); e_rail = np.abs(rec_in[seg] - tr)
                r["n_worse_than_railed"] = int((e_fill > e_rail).sum())
                r["rmse_infill"] = float(np.sqrt(np.mean(e_fill ** 2)))
                r["rmse_railed"] = float(np.sqrt(np.mean(e_rail ** 2)))
            runs.append(r)
    return {"n_reconstructed": int(m.sum()), "n_inside_rail": int(inside.sum()),
            "n_runs": len(runs), "runs": runs,
            "definition": ("inside the rail = |reconstructed| < |recorded railed sample| on a "
                           "reconstructed sample; a run = maximal contiguous stretch of "
                           "reconstructed_mask; worse than railed = |infill - truth| > "
                           "|railed - truth|")}


# ---------------------------------------------------------------------------
# stress event: broken invariant (sec:sc-stress) -- ties Ch2
# ---------------------------------------------------------------------------
def detect_bias_step(bias_series, win, k_sigma=5.0):
    """Detect a step in a (stillness-gated) bias series: a value that disagrees with
    its own recent history by more than k_sigma robust deviations = the zero moved (a
    stress event), not slow drift. Returns a boolean mask over the series."""
    b = np.asarray(bias_series, float)
    if b.ndim == 1:
        b = b[:, None]
    out = np.zeros(len(b), bool)
    for c in range(b.shape[1]):
        for t in range(win, len(b)):
            hist = b[t - win:t, c]
            m = np.median(hist); s = 1.4826 * np.median(np.abs(hist - m)) + 1e-9
            if abs(b[t, c] - m) > k_sigma * s:
                out[t] = True
    return out


# ---------------------------------------------------------------------------
# the conditioning pipeline (sec:sc-unknown-state) -- one config-driven front end
# ---------------------------------------------------------------------------
@dataclass
class ConditioningConfig:
    hampel_k: int = 7
    hampel_nsigma: float = 3.0
    do_impulse: bool = True
    notch_f0: Optional[float] = None          # set to suppress a fixed line
    notch_r: float = 0.98
    do_vibration: bool = False
    accel_fs_range: Optional[float] = None    # full-scale (m/s^2) for the rail detector
    gyro_fs_range: Optional[float] = None     # full-scale (rad/s)
    rail_min_run: int = 3
    max_reconstruct_gap: int = 8
    clamp_reconstruction: bool = True         # hold an infill at/beyond the rail it replaced
    do_clipping: bool = False


@dataclass
class ConditioningResult:
    accel: np.ndarray
    gyro: np.ndarray
    mag: Optional[np.ndarray]
    health: np.ndarray                        # (N,) uint8 bitmask, per sample
    impulse_mask: np.ndarray                  # (N,3) per-axis impulse detections (accel)
    rail_mask: np.ndarray

    @property
    def trust(self):
        return health_trust(self.health)


class IMUConditioner:
    """Config-driven conditioning front end: raw accel/gyro[/mag] in -> conditioned
    streams + a per-sample health flag out. Runs the chapter's order (impulse ->
    vibration -> rail/reconstruct), OR-ing each stage's detection into `health`."""

    def __init__(self, config: Optional[ConditioningConfig] = None):
        self.cfg = config or ConditioningConfig()

    def run(self, accel, gyro, mag=None, fs=None) -> ConditioningResult:
        cfg = self.cfg
        accel = np.asarray(accel, float).copy()
        gyro = np.asarray(gyro, float).copy()
        n = len(accel)
        health = np.zeros(n, np.uint8)
        imp_mask = np.zeros((n, 3), bool)
        rail_mask = np.zeros((n, 3), bool)

        if cfg.do_impulse:
            accel, ia = hampel(accel, cfg.hampel_k, cfg.hampel_nsigma)
            gyro, ig = hampel(gyro, cfg.hampel_k, cfg.hampel_nsigma)
            imp_mask = ia
            health |= np.where((ia | ig).any(axis=1), HEALTH_IMPULSE, 0).astype(np.uint8)

        if cfg.do_vibration and cfg.notch_f0 is not None and fs is not None:
            accel = notch_filter(accel, cfg.notch_f0, fs, cfg.notch_r)
            gyro = notch_filter(gyro, cfg.notch_f0, fs, cfg.notch_r)
            health |= HEALTH_VIBRATION

        if cfg.do_clipping and cfg.accel_fs_range is not None:
            rm = detect_rail(accel, cfg.accel_fs_range, cfg.rail_min_run)
            rail_mask = rm
            for c in range(3):
                rep, rec, unr = reconstruct_gaps(accel[:, c], rm[:, c], cfg.max_reconstruct_gap,
                                                 clamp=cfg.clamp_reconstruction)
                accel[:, c] = rep
                health |= np.where(rec, HEALTH_RECONSTRUCTED, 0).astype(np.uint8)
                health |= np.where(unr, HEALTH_UNRECOVERABLE, 0).astype(np.uint8)
            health |= np.where(rm.any(axis=1), HEALTH_RAIL, 0).astype(np.uint8)

        return ConditioningResult(accel=accel, gyro=gyro, mag=mag, health=health,
                                  impulse_mask=imp_mask, rail_mask=rail_mask)
