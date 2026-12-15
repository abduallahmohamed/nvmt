"""Non-naive metrics -- P50/P90/mean/max + long-tail reporting.

Per team preference (agent-system/memory/preferences.md, "examples",
2026-07-05): "Metrics must NOT be naive: report P90/P50/median/mean +
long-tail cases." Every chapter script that reports an error should use
`summarize()` (or `long_tail_report()` for the worst cases), not a bare
mean/RMSE. Also includes book-wide Monte Carlo consistency metrics
(RMSE, NEES/NIS/ANEES) for later chapters (ch3 state estimation onward).

The second half of this module is Ch7's MOTION-MODEL ASSESSMENT BATTERY
(`sec:mm-assessment`): standing-still drift, scale error, speed pockets, the
window-length curve, and degraded-input behaviour. Those are motion-model
metrics, not new statistics -- the percentile estimators and consistency
statistics above are used unchanged, per the chapter's own boundary.

House rule (RETROSPECTIVE-2026-07): ONE evaluator per metric path. Every item in
the battery is derived from a SINGLE scoring pass, `score_windows`, so a figure,
a table and a caption cannot disagree about the same model. Do not add a second
way to compute any of these numbers; extend the battery here and call it.
"""
from dataclasses import dataclass, asdict
from typing import Optional
import numpy as np


@dataclass
class Summary:
    n: int
    mean: float
    std: float
    p50: float
    p90: float
    p99: float
    max: float
    min: float

    def as_dict(self):
        return asdict(self)


def summarize(errors: np.ndarray) -> Summary:
    """P50/P90/P99/mean/std/max/min of an array of (non-negative, typically
    absolute) errors. Use this instead of a bare mean or RMSE everywhere the
    book reports accuracy."""
    e = np.asarray(errors, dtype=float).ravel()
    return Summary(
        n=e.size, mean=float(np.mean(e)), std=float(np.std(e)),
        p50=float(np.percentile(e, 50)), p90=float(np.percentile(e, 90)),
        p99=float(np.percentile(e, 99)), max=float(np.max(e)), min=float(np.min(e)),
    )


def long_tail_report(errors: np.ndarray, top_k: int = 5, labels: Optional[list] = None) -> dict:
    """The worst `top_k` cases by error magnitude, with optional labels
    (e.g. axis name, segment id, dataset track) -- the "long-tail" half of
    the non-naive-metrics preference: never let a good P50 hide a bad worst
    case."""
    e = np.asarray(errors, dtype=float).ravel()
    order = np.argsort(e)[::-1][:top_k]
    return {
        "top_k": top_k,
        "indices": order.tolist(),
        "values": e[order].tolist(),
        "labels": [labels[i] for i in order] if labels is not None else None,
    }


def rmse(errors: np.ndarray, axis=None) -> float:
    e = np.asarray(errors, dtype=float)
    return float(np.sqrt(np.mean(e ** 2, axis=axis)))


def nees(error: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Normalized Estimation Error Squared, per sample.
    error: (N,d) state error (est - truth). cov: (N,d,d) or (d,d) filter
    covariance. Returns (N,) NEES values; a consistent filter has
    E[NEES] ~= d (state dimension)."""
    error = np.asarray(error, dtype=float)
    cov = np.asarray(cov, dtype=float)
    n, d = error.shape
    if cov.ndim == 2:
        cov = np.broadcast_to(cov, (n, d, d))
    out = np.empty(n)
    for k in range(n):
        out[k] = error[k] @ np.linalg.solve(cov[k], error[k])
    return out


def nis(innovation: np.ndarray, innovation_cov: np.ndarray) -> np.ndarray:
    """Normalized Innovation Squared, per sample -- same math as `nees` but
    on the measurement innovation instead of the state error."""
    return nees(innovation, innovation_cov)


def anees(nees_values: np.ndarray) -> float:
    """Average NEES across a Monte Carlo ensemble (and/or time), the scalar
    consistency statistic reported alongside a chi-squared bound."""
    return float(np.mean(nees_values))


def chi2_consistency_bounds(dof: int, n_samples: int, alpha: float = 0.05):
    """Two-sided (1-alpha) chi-squared/n bounds for ANEES consistency
    checking (Bar-Shalom et al. convention): ANEES should fall inside
    [chi2.ppf(alpha/2, dof*n)/n, chi2.ppf(1-alpha/2, dof*n)/n] under H0
    (filter is consistent). Requires scipy.stats.chi2."""
    from scipy.stats import chi2
    lo = chi2.ppf(alpha / 2.0, dof * n_samples) / n_samples
    hi = chi2.ppf(1.0 - alpha / 2.0, dof * n_samples) / n_samples
    return float(lo), float(hi)


# ===========================================================================
# Ch7 motion-model assessment battery (sec:mm-assessment)
# ===========================================================================
#
# Everything below hangs off ONE scoring pass. `score_windows` slides a window
# along a track, asks a predictor for the displacement over that window, and
# records the prediction, the truth, and the window's own conditions (mean speed,
# heading change, whether the platform was stationary). Every battery item is
# then a reduction over those records:
#
#     score_windows  ->  WindowScores  ->  still_drift / scale_error /
#                                          speed_pockets / window_length_curve /
#                                          degraded_input_report
#
# A predictor is any callable `f(MotionWindow) -> displacement` (or
# `-> (displacement, covariance)` when it reports uncertainty, which the
# degraded-input item needs in order to say whether a failure is loud or quiet).
# The classical models of `sim.motion` are wrapped by the `*_predictor` factories
# here; a learned model implements the same call and drops straight in.


# Canonical speed buckets for the pocket table, in m/s, defined ONCE so a figure
# and a table cannot bucket differently. Pedestrian-shaped: the first bucket is
# standing still, the last is running, which the cleared corpus does not contain
# (the row is printed empty rather than dropped -- CH7-R4.5).
SPEED_POCKETS = (
    ("stationary", 0.0, 0.2),
    ("slow walk", 0.2, 0.8),
    ("walk", 0.8, 1.4),
    ("brisk walk", 1.4, 2.0),
    ("running", 2.0, np.inf),
)

# A window counts as stationary when the platform's true displacement over it
# implies a mean speed below this (m/s). Chosen above the truth's own noise floor
# and far below any real gait speed.
STILL_SPEED_MS = 0.15

# The operational tail (makansi2021longtail): the upper decile of a predictor's own
# error over a shared window set. One definition for the whole chapter -- the split
# and the data script must cut at the same place or their "tails" are different
# populations wearing one word.
TAIL_DECILE = 90.0


@dataclass
class MotionWindow:
    """One window handed to a predictor. `v0_ms` and `a0_ms2` are the causal
    state estimate at the window start (what a filter would already have); the
    inertial arrays are the window's own conditioned samples, which is what a
    learned model consumes. `dim` is the spatial dimension being scored."""
    t_s: np.ndarray
    duration_s: float
    v0_ms: np.ndarray
    a0_ms2: np.ndarray
    accel_ms2: Optional[np.ndarray] = None
    gyro_rads: Optional[np.ndarray] = None
    dim: int = 2


@dataclass
class WindowScores:
    """The authoritative per-window record. Every battery number is a reduction
    over these arrays, so they are the single source of truth for the chapter's
    model comparisons."""
    model: str
    t_start_s: np.ndarray          # (m,) window start times
    duration_s: float              # window length actually used
    pred_disp_m: np.ndarray        # (m,dim) predicted displacement
    true_disp_m: np.ndarray        # (m,dim) true displacement over the same window
    err_m: np.ndarray              # (m,) Euclidean displacement error
    true_speed_ms: np.ndarray      # (m,) |true displacement| / duration
    heading_change_deg: np.ndarray  # (m,) true heading change across the window
    pred_sigma_m: Optional[np.ndarray] = None   # (m,) predicted 1-sigma, when reported
    dim: int = 2
    # WHAT THE PREDICTOR WAS FED for its initial state. Carried on the scores and
    # published by every emitter, because a baseline's INFORMATION DIET is part of its
    # definition (CH7-R4.25): a constant-velocity model handed the truth's own velocity
    # is a different model from one handed a tracker's estimate, and the two differ by
    # more than several model choices do. Reporting a baseline without its diet is not
    # reporting a number.
    state_source: str = "truth backward difference (ORACLE)"

    def __len__(self):
        return int(self.t_start_s.size)

    @property
    def stationary(self) -> np.ndarray:
        return self.true_speed_ms < STILL_SPEED_MS

    def summary(self):
        """P50/P90/P99/tail of the displacement error -- `summarize` unchanged."""
        return summarize(self.err_m)


def truth_finite_diff_state(t: np.ndarray, pos: np.ndarray, k: int, back_s: float):
    """Causal velocity and acceleration at sample `k` from a short BACKWARD
    difference of THE TRUTH. Backward only, so nothing peeks into the window.

    The name says TRUTH because that is the whole point (CH7-R4.25). This is an
    ORACLE state: no deployed filter has the truth's velocity, and handing it to a
    constant-velocity baseline flatters that baseline by more than most model choices
    are worth -- on ULISS it took the CV window error from 0.294 m to 0.127 m and
    manufactured an exactly 0.000 m error while standing still, because a backward
    difference of a stationary truth is zero and so is the displacement it predicts.
    It was previously called `_finite_diff_state` with a docstring asserting it was
    "the state a filter would already hold", which was never tested and was false.

    Use it for oracle-labelled diagnostics and for descriptors of the window itself
    (the true heading change is a label, not information given to a model). For a
    baseline that has to earn its number, pass `score_windows` a `state_from` built
    from an actual estimator."""
    dt = np.median(np.diff(t))
    n = max(2, int(round(back_s / dt)))
    lo = max(0, k - n)
    if k - lo < 2:
        return np.zeros(pos.shape[1]), np.zeros(pos.shape[1])
    span = t[k] - t[lo]
    v = (pos[k] - pos[lo]) / span
    mid = (lo + k) // 2
    if mid - lo >= 1 and k - mid >= 1:
        v_early = (pos[mid] - pos[lo]) / (t[mid] - t[lo])
        v_late = (pos[k] - pos[mid]) / (t[k] - t[mid])
        a = (v_late - v_early) / (0.5 * span)
    else:
        a = np.zeros(pos.shape[1])
    return v, a


def tracker_state_source(t_s, vel_ms, acc_ms2=None, back_s: float = 1.0,
                         label: str = "tracker estimate (FAIR)"):
    """Build the `state_from` a fairly-fed baseline needs: initial velocity and
    acceleration at each window start, from an actual estimator's output.

    This is the honest diet for the classical rungs -- the same state a deployed
    filter holds as the window opens, with the same errors in it.

    When the estimator reports no acceleration, it is taken as a BACKWARD difference
    of the estimator's own velocity over `back_s`, which a deployed filter can do
    because it is differentiating its own state history rather than the truth. Do not
    be tempted to leave it at zero: a zero acceleration silently collapses constant
    acceleration and every Singer variant onto constant velocity, and they then report
    identical numbers under different names -- which is what happened the first time
    this function existed."""
    t = np.asarray(t_s, float).ravel()
    v = np.asarray(vel_ms, float)
    a = None if acc_ms2 is None else np.asarray(acc_ms2, float)

    def _interp(arr, t_at, dim):
        vals = np.array([np.interp(t_at, t, arr[:, i])
                         for i in range(min(dim, arr.shape[1]))])
        out = np.zeros(dim)
        out[:vals.size] = vals
        return out

    def f(t_start: float, dim: int):
        vv = _interp(v, t_start, dim)
        if a is not None:
            return vv, _interp(a, t_start, dim)
        t_back = max(float(t[0]), t_start - back_s)
        span = t_start - t_back
        if span <= 0:
            return vv, np.zeros(dim)
        return vv, (vv - _interp(v, t_back, dim)) / span

    f.label = label
    return f


def score_windows(t_s, pos_truth_m, predictor, *, window_s: float,
                  stride_s: Optional[float] = None, model_name: str = "model",
                  accel_ms2=None, gyro_rads=None, imu_t_s=None,
                  state_lookback_s: float = 0.5, state_from="truth",
                  min_windows: int = 1) -> WindowScores:
    """THE scoring pass. Slide a `window_s` window along a truth track and score
    a predictor's displacement over each one.

    `t_s`, `pos_truth_m` are the truth trajectory ((n,) and (n,dim)); `predictor`
    is a callable taking a `MotionWindow` and returning either a displacement
    (dim,) or a (displacement, covariance) pair. The inertial arrays are optional
    and are passed through to the predictor on the window's own time support.

    `state_from` decides what the predictor is FED as its state at each window start
    (CH7-R4.25). `"truth"` is the ORACLE path -- a backward difference of the truth --
    and is kept for diagnostics and for legacy callers that document it; anything else
    must be a callable `(t_start, dim) -> (v, a)`, e.g. from `tracker_state_source`.
    The choice is recorded on the returned scores as `state_source` so every cache
    downstream can publish what its baseline was allowed to see.

    `stride_s` defaults to NON-OVERLAPPING windows. That default is deliberate:
    overlapping windows re-use the same inertial data in several scores, which
    both flatters the model and makes the error series correlated -- the same
    independence violation `sec:mm-integration` warns about at the filter level.
    Pass a shorter stride knowingly.
    """
    t = np.asarray(t_s, float).ravel()
    pos = np.asarray(pos_truth_m, float)
    if pos.ndim == 1:
        pos = pos[:, None]
    dim = pos.shape[1]
    stride_s = float(window_s if stride_s is None else stride_s)

    starts, preds, trues, sig, idx = [], [], [], [], []
    t_end = t[-1] - window_s
    # Start late enough that the causal state estimate has its full history. Scoring
    # from t[0] hands the first window a zero velocity, which is not a model error
    # but shows up as one -- and a single window with an error the size of the whole
    # displacement is enough to dominate a variance and flatten an autocorrelation.
    t0 = t[0] + state_lookback_s
    while t0 <= t_end + 1e-9:
        k0 = int(np.searchsorted(t, t0))
        k1 = int(np.searchsorted(t, t0 + window_s))
        if k1 >= t.size or k1 <= k0:
            break
        if state_from == "truth":
            v0, a0 = truth_finite_diff_state(t, pos, k0, state_lookback_s)
        else:
            v0, a0 = state_from(float(t[k0]), dim)
        w = MotionWindow(t_s=t[k0:k1 + 1], duration_s=float(t[k1] - t[k0]),
                         v0_ms=v0, a0_ms2=a0, dim=dim)
        if accel_ms2 is not None:
            it = t if imu_t_s is None else np.asarray(imu_t_s, float).ravel()
            j0, j1 = np.searchsorted(it, [t[k0], t[k1]])
            if j1 - j0 < 2:
                # Fail loudly. A window with no inertial support would otherwise be
                # scored as whatever the predictor does with an empty input, which
                # silently turns an inertial model into a hold model -- exactly the
                # quiet failure this module exists to expose. Clip the truth to the
                # inertial record before scoring instead.
                raise ValueError(
                    f"window at t={t[k0]:.1f}..{t[k1]:.1f} s has {j1 - j0} inertial "
                    f"samples; the inertial record spans {it[0]:.1f}..{it[-1]:.1f} s "
                    f"while the truth spans {t[0]:.1f}..{t[-1]:.1f} s. Clip the truth "
                    "to the overlap before scoring an input-driven predictor.")
            w.accel_ms2 = np.asarray(accel_ms2, float)[j0:j1]
            if gyro_rads is not None:
                w.gyro_rads = np.asarray(gyro_rads, float)[j0:j1]
        out = predictor(w)
        if isinstance(out, tuple):
            d, cov = out
            sig.append(float(np.sqrt(np.trace(np.atleast_2d(cov))[()] if np.ndim(cov) else cov)))
        else:
            d = out
            sig.append(np.nan)
        starts.append(float(t[k0]))
        idx.append((k0, k1))
        preds.append(np.asarray(d, float).ravel()[:dim])
        trues.append(pos[k1] - pos[k0])
        t0 += stride_s

    if len(starts) < min_windows:
        raise ValueError(f"only {len(starts)} windows of {window_s} s fit in a "
                         f"{t[-1] - t[0]:.1f} s track (need {min_windows})")
    preds, trues = np.array(preds), np.array(trues)
    dur = float(window_s)
    true_speed = np.linalg.norm(trues, axis=1) / dur
    # heading change across the window, from the truth's own direction of travel,
    # using the SAME sample indices the window was scored on
    head = []
    for k0, k1 in idx:
        # the window's own heading change is a LABEL describing the window, not
        # information handed to a model, so the truth is the right source here
        v_in, _ = truth_finite_diff_state(t, pos, k0, state_lookback_s)
        v_out, _ = truth_finite_diff_state(t, pos, k1, state_lookback_s)
        # Heading change is UNDEFINED when either endpoint is stationary: the
        # direction of travel of something that is not travelling is noise. Recording
        # 0 degrees there would fabricate "went straight" out of a standstill and
        # drags any pooled percentile down; NaN forces the consumer to mask.
        if (np.linalg.norm(v_in[:2]) < STILL_SPEED_MS
                or np.linalg.norm(v_out[:2]) < STILL_SPEED_MS):
            head.append(np.nan)
        else:
            c = np.clip(v_in[:2] @ v_out[:2] / (np.linalg.norm(v_in[:2]) * np.linalg.norm(v_out[:2])), -1, 1)
            head.append(float(np.degrees(np.arccos(c))))
    sig_arr = np.array(sig)
    return WindowScores(
        model=model_name, t_start_s=np.array(starts), duration_s=dur,
        pred_disp_m=preds, true_disp_m=trues,
        err_m=np.linalg.norm(preds - trues, axis=1),
        true_speed_ms=true_speed, heading_change_deg=np.array(head),
        pred_sigma_m=None if np.all(np.isnan(sig_arr)) else sig_arr, dim=dim,
        state_source=("truth backward difference (ORACLE)" if state_from == "truth"
                      else getattr(state_from, "label", "external estimate (FAIR)")),
    )


# --- predictors for the classical models -----------------------------------

def cv_predictor(model=None):
    """Constant velocity as a window displacement predictor: the state's velocity
    times the window. The chapter's benchmark, so it is given the same causal
    state every other predictor gets -- no more and no less."""
    def f(w: MotionWindow):
        d = w.v0_ms[:w.dim] * w.duration_s
        if model is None:
            return d
        Q = model.Q(w.duration_s)
        return d, Q[:w.dim, :w.dim]
    return f


def ca_predictor(model=None):
    """Constant acceleration: velocity times the window plus half the causal
    acceleration times the window squared."""
    def f(w: MotionWindow):
        d = w.v0_ms[:w.dim] * w.duration_s + 0.5 * w.a0_ms2[:w.dim] * w.duration_s ** 2
        if model is None:
            return d
        Q = model.Q(w.duration_s)
        return d, Q[:w.dim, :w.dim]
    return f


def singer_predictor(tau_s: float, model=None):
    """Singer: the causal acceleration decays with correlation time `tau_s` over
    the window instead of persisting (CA) or vanishing (CV), so the displacement
    contribution of acceleration is its exact integral."""
    def f(w: MotionWindow):
        T, tau = w.duration_s, float(tau_s)
        # int_0^T int_0^s e^{-u/tau} du ds: the displacement an exponentially
        # decaying acceleration contributes, between CA's T^2/2 and CV's zero.
        gain = tau * (T - tau * (1.0 - np.exp(-T / tau)))
        d = w.v0_ms[:w.dim] * T + w.a0_ms2[:w.dim] * gain
        if model is None:
            return d
        Q = model.Q(T)
        return d, Q[:w.dim, :w.dim]
    return f


def hold_predictor():
    """Predict no motion at all. The floor every other model must beat, and the
    reference the standing-still item is read against."""
    def f(w: MotionWindow):
        return np.zeros(w.dim)
    return f


# --- the battery -----------------------------------------------------------

@dataclass
class StillDrift:
    """Standing-still drift, by TWO routes that answer different questions and must
    not be conflated (R4.20(i)).

    `hallucinated_path_m_per_min` is the MEDIAN per-window displacement magnitude,
    scaled to a rate. Magnitudes cannot cancel, so it describes invented PATH LENGTH
    rather than net travel.

    IT IS NOT AN UPPER BOUND ON THE POSITION, and this docstring used to say it was.
    The bound is a triangle-inequality statement about a MEAN of magnitudes; taken
    against a MEDIAN it can invert, and on this corpus it does -- inertial dead
    reckoning on the long stop gives a median rate of 2.58 m/min against a net drift
    rate of 11.09 m/min, so the supposed ceiling sits a factor of four BELOW the
    quantity it was said to bound. Ch8 `sec:mm-assessment` deliberately refuses to
    print that claim; leaving it here would have made this file the last place in the
    repo asserting it, which is where the next instance would have picked it up.
    Use `mean_path_m_per_min` if a genuine bound is wanted -- that one satisfies
    `position_drift <= mean_path` by the triangle inequality.

    `position_drift_m_per_min` is the magnitude of the MEAN signed displacement: the
    systematic part, and what the tracker's position actually does. Over a sustained
    stop the systematic part grows linearly while the random-direction part grows as
    the square root of time, so this is the number that dominates after about a minute.

    `directionality` is the ratio of the two, and BOTH SIDES MUST USE THE SAME
    ESTIMATOR or it is not a ratio of anything. It was |mean of vectors| over MEDIAN of
    magnitudes, which mixes a mean with a median and silently breaks the [0,1] bound
    this quantity is supposed to have (that bound is the triangle inequality, and the
    triangle inequality says nothing about a median). It is now |mean of vectors| over
    MEAN of magnitudes, published alongside as `mean_path_m_per_min`, so it is a
    genuine vector-strength in [0,1]: 0 is a pure random walk that cancels, 1 is
    motion that all points one way. `hallucinated_path_m_per_min` stays the MEDIAN,
    because that is its own canonical definition elsewhere in the book -- it is simply
    not the denominator here.

    DELIBERATELY MIXED-KIND, and declared: a net-displacement rate over a
    path-length rate. It is a PERSISTENCE measure, not a quality measure -- a model
    can be badly wrong at either extreme, and a low value means the invented motion
    cancels rather than that there is little of it.

    `n_windows` and `seconds` state the basis; a scalar from a handful of seconds of
    rest supports no population claim and the caller is expected to say so."""
    m_per_min: float                  # alias of hallucinated_path, kept for callers
    p90_m_per_min: float
    n_windows: int
    seconds: float
    hallucinated_path_m_per_min: float = float("nan")
    position_drift_m_per_min: float = float("nan")
    mean_path_m_per_min: float = float("nan")   # the directionality DENOMINATOR
    directionality: float = float("nan")   # drift / MEAN path magnitude, in [0,1]
    # Structure of the invented motion, published because `directionality` ALONE invites
    # the wrong reading in both directions. A low value looks like isotropic noise, and
    # an isotropic null with n independent draws is the reference a reader reaches for --
    # but consecutive windows are not independent, and these say by how much.
    #
    # COMPUTED PER CONTIGUOUS STAND AND NEVER ACROSS A SEAM. The scored arrays are
    # CONCATENATED OVER TRACKS, so array order is not time order: a first version of
    # these three took array order on faith and paired the last window of one track with
    # the first of another, then `unwrap`ped the direction across that join. It reported
    # a 359 deg arc -- a full-circle closure that existed only in the concatenation --
    # where the two real stands each sweep about 180 deg. Direction statistics are only
    # meaningful within one uninterrupted stand.
    dir_lag1_cos: float = float("nan")     # +1 persistent, 0 independent, -1 oscillating
    dir_arc_deg: float = float("nan")      # sweep within a stand, worst (largest) stand
    n_eff: float = float("nan")            # n*(1-r)/(1+r); an INDEPENDENT-sample n is wrong
    n_stands: int = 0                      # contiguous stands pooled into `directionality`
    # EVERY directional quantity per stand, because none of them pools. A vector mean is
    # not a conservative summary the way a variance is: ||mean(A u B)|| can fall BELOW
    # both ||mean(A)|| and ||mean(B)|| when the two mean directions partly oppose, which
    # is exactly how a pooled 0.0595 came out of stands at 0.765 and 0.220. Report these
    # as k observations with their n and duration, never as a distribution.
    per_stand_directionality: tuple = ()   # each stand's OWN value; pooled hides these
    per_stand_lag1_cos: tuple = ()         # the persistence claim rests on THESE, not on
    per_stand_arc_deg: tuple = ()          #   the pair count -- pairs are not independent
    per_stand_n: tuple = ()
    per_stand_seconds: tuple = ()
    # A stand's directionality can be set almost entirely by a HANDFUL OF OUTLIER
    # WINDOWS: on this corpus one stand's last two predictions are 7x and 20x the median
    # magnitude and point ~178 deg the other way, which alone drags its ratio from 0.999
    # to 0.220. Publish the tail so nobody explains that ratio with a story about the
    # bulk (rotation, decorrelation, isotropy -- all three were proposed and all three
    # were wrong). `trimmed` drops the single largest-magnitude window per stand.
    per_stand_max_over_median_mag: tuple = ()
    per_stand_directionality_trimmed1: tuple = ()
    speed_threshold_ms: float = STILL_SPEED_MS

    def as_dict(self):
        return asdict(self)


def _contiguous_stands(scores: WindowScores, mask) -> list:
    """Index groups for each uninterrupted stand under `mask`.

    Two things break a stand, and BOTH must, because the scored arrays are
    concatenated over tracks. A TRACK SEAM shows up as the window start time jumping
    BACKWARDS (the next track restarts its clock); a pause inside one track shows up as
    a forward gap much larger than the window step. Grouping on time alone would merge
    two tracks whose clocks happen to run on, and grouping on array order alone would
    treat a concatenation join as adjacency -- which is the defect this function exists
    to prevent.
    """
    t = getattr(scores, "t_start_s", None)
    idx = np.flatnonzero(mask)
    if t is None or idx.size == 0:
        return [idx] if idx.size else []
    t = np.asarray(t, float)
    # track blocks first, from backward jumps in the FULL array
    seams = np.flatnonzero(np.diff(t) < 0) + 1
    block_of = np.zeros(t.size, int)
    for s in seams:
        block_of[s:] += 1
    out = []
    for b in np.unique(block_of[idx]):
        sel = idx[block_of[idx] == b]
        sel = sel[np.argsort(t[sel])]
        if sel.size == 0:
            continue
        gaps = np.diff(t[sel])
        step = np.median(gaps) if gaps.size else 0.0
        cut = np.flatnonzero(gaps > 3.0 * step) + 1 if step > 0 else np.array([], int)
        out.extend(g for g in np.split(sel, cut) if g.size)
    return out


def still_drift(scores: WindowScores) -> StillDrift:
    """Reduce the scoring pass to the standing-still scalar. Uses the PREDICTED
    displacement magnitude, not the error: at rest the truth displacement is zero
    by construction, so the two coincide, and stating it as predicted motion is
    what makes the number mean "the model invented this"."""
    m = scores.stationary
    n = int(m.sum())
    if n == 0:
        return StillDrift(float("nan"), float("nan"), 0, 0.0)
    per_min = np.linalg.norm(scores.pred_disp_m[m], axis=1) / scores.duration_s * 60.0
    hall = float(np.median(per_min))
    # the systematic part: the mean SIGNED displacement, which is what the position does
    drift = float(np.linalg.norm(scores.pred_disp_m[m].mean(axis=0))
                  / scores.duration_s * 60.0)
    # the directionality denominator must be the MEAN of the magnitudes, matching the
    # mean-of-vectors numerator: |mean(v)| <= mean(|v|) is the triangle inequality, so
    # this ratio is in [0, 1] by construction. Against the MEDIAN it is not, and a
    # heavy-tailed still-pocket could hand a reader a "directionality" above one.
    mean_path = float(per_min.mean())
    # How the invented motion is STRUCTURED, not just how much of it survives averaging.
    # Needed because a small `directionality` has two very different explanations and the
    # scalar cannot distinguish them: directions that are independent and cancel by luck,
    # or directions that rotate smoothly and cancel by construction.
    lag1 = arc = n_eff = float("nan")
    per_stand: list = []
    lag1s, arcs, neffs, ns, secs = [], [], [], [], []
    maxmed, trimmed = [], []
    stands = _contiguous_stands(scores, m)
    if stands:
        for sel in stands:
            d_s = scores.pred_disp_m[sel]
            mag_s = np.linalg.norm(d_s, axis=1)
            keep = mag_s > 0
            if int(keep.sum()) < 3:
                continue
            u = d_s[keep] / mag_s[keep, None]
            r1 = float(np.einsum("ij,ij->i", u[:-1], u[1:]).mean())
            ang = np.unwrap(np.arctan2(u[:, 1], u[:, 0]))
            lag1s.append(r1)
            arcs.append(float(np.degrees(ang.max() - ang.min())))
            neffs.append(float(u.shape[0] * (1 - r1) / (1 + r1)) if r1 < 1 else 1.0)
            ns.append(int(keep.sum()))
            secs.append(float(int(keep.sum()) * scores.duration_s))
            mk = mag_s[keep]
            maxmed.append(float(mk.max() / np.median(mk)) if np.median(mk) > 0
                          else float("nan"))
            drop = np.argmax(mk)
            kept = np.ones(mk.size, bool)
            kept[drop] = False
            if kept.sum() >= 2:
                dk = d_s[keep][kept]
                trimmed.append(float(np.linalg.norm(dk.mean(axis=0))
                                     / np.linalg.norm(dk, axis=1).mean()))
            else:
                trimmed.append(float("nan"))
            per_stand.append(float(np.linalg.norm(d_s[keep].mean(axis=0))
                                   / mag_s[keep].mean()))
        if lag1s:
            # the WORST (largest) arc and the SMALLEST effective count, because both are
            # the conservative read: a wide sweep is the one that cancels, and a small
            # n_eff is the one that says the number is barely measured
            lag1 = float(np.mean(lag1s))
            arc = float(np.max(arcs))
            n_eff = float(np.min(neffs))
    return StillDrift(hall, float(np.percentile(per_min, 90)), n,
                      float(n * scores.duration_s),
                      hallucinated_path_m_per_min=hall,
                      position_drift_m_per_min=drift,
                      mean_path_m_per_min=mean_path,
                      directionality=(drift / mean_path if mean_path > 0
                                      else float("nan")),
                      dir_lag1_cos=lag1, dir_arc_deg=arc, n_eff=n_eff,
                      n_stands=len(per_stand),
                      per_stand_directionality=tuple(per_stand),
                      per_stand_lag1_cos=tuple(lag1s),
                      per_stand_arc_deg=tuple(arcs),
                      per_stand_n=tuple(ns),
                      per_stand_seconds=tuple(secs),
                      per_stand_max_over_median_mag=tuple(maxmed),
                      per_stand_directionality_trimmed1=tuple(trimmed))


@dataclass
class ScaleError:
    """Scale error as a ratio of predicted to true distance travelled, per track.
    Reported with the number of tracks and the SPREAD across them, never as a
    confidence interval: five tracks from two subjects are not a sample that
    supports one (CH7-R4.5)."""
    ratio: float                  # pooled: total predicted distance / total true
    per_track: tuple = ()
    track_labels: tuple = ()
    spread: float = float("nan")  # max - min across tracks
    n_tracks: int = 0

    def as_dict(self):
        return asdict(self)


def scale_error(scores_by_track) -> ScaleError:
    """Pooled and per-track scale ratio. `scores_by_track` is a mapping of track
    label -> WindowScores (or a single WindowScores for one track).

    The ratio uses summed DISTANCE rather than a mean of per-window ratios: a
    window at rest has a true distance near zero, and per-window ratios are
    dominated by those near-singular terms."""
    if isinstance(scores_by_track, WindowScores):
        scores_by_track = {"track": scores_by_track}
    labels, ratios, pred_tot, true_tot = [], [], 0.0, 0.0
    for label, sc in scores_by_track.items():
        p = float(np.linalg.norm(sc.pred_disp_m, axis=1).sum())
        q = float(np.linalg.norm(sc.true_disp_m, axis=1).sum())
        labels.append(str(label))
        ratios.append(p / q if q > 0 else float("nan"))
        pred_tot += p
        true_tot += q
    r = np.array(ratios, float)
    return ScaleError(ratio=pred_tot / true_tot if true_tot > 0 else float("nan"),
                      per_track=tuple(ratios), track_labels=tuple(labels),
                      spread=float(np.nanmax(r) - np.nanmin(r)) if r.size > 1 else float("nan"),
                      n_tracks=len(labels))


# A pocket row with fewer than this many windows supports no conclusion, and the
# reader cannot tell that from a printed percentile. Rows below it are flagged so
# prose and captions can say so instead of quoting the number as a result.
POCKET_MIN_WINDOWS = 10


@dataclass
class PocketRow:
    """One row of the speed-pocket table. `n` and `seconds` are printed for every
    row, and an EMPTY row keeps its place with n=0 and NaN metrics rather than
    being dropped: a missing row reads as a metric the model passed. `thin` marks a
    row that is populated but too thinly to support a claim -- the case a
    percentile from three windows would otherwise hide."""
    label: str
    lo_ms: float
    hi_ms: float
    n: int
    seconds: float
    p50_m: float
    p90_m: float
    p50_frac_of_distance: float   # error as a fraction of the distance travelled
    thin: bool = False

    def as_dict(self):
        return asdict(self)


def speed_pockets(scores: WindowScores, pockets=SPEED_POCKETS) -> list:
    """Error per speed bucket, one `PocketRow` per bucket including the empty
    ones. Buckets are half-open [lo, hi)."""
    rows = []
    for label, lo, hi in pockets:
        m = (scores.true_speed_ms >= lo) & (scores.true_speed_ms < hi)
        n = int(m.sum())
        if n == 0:
            rows.append(PocketRow(label, float(lo), float(hi), 0, 0.0,
                                  float("nan"), float("nan"), float("nan")))
            continue
        e = scores.err_m[m]
        dist = np.linalg.norm(scores.true_disp_m[m], axis=1)
        frac = e / np.maximum(dist, 1e-9)
        rows.append(PocketRow(label, float(lo), float(hi), n,
                              float(n * scores.duration_s),
                              float(np.percentile(e, 50)), float(np.percentile(e, 90)),
                              float(np.median(frac)), thin=n < POCKET_MIN_WINDOWS))
    return rows


def pocket_table_text(rows, title: str = "speed pockets") -> str:
    """The pocket table as text, for a script's console output and for eyeballing
    a cache. Empty buckets print the honest sentence rather than a blank."""
    out = [f"{title}:",
           f"  {'bucket':<12}{'range m/s':>12}{'n':>6}{'sec':>8}{'P50 m':>9}{'P90 m':>9}"]
    for r in rows:
        hi = "inf" if not np.isfinite(r.hi_ms) else f"{r.hi_ms:.1f}"
        rng = f"{r.lo_ms:.1f}-{hi}"
        if r.n == 0:
            out.append(f"  {r.label:<12}{rng:>12}{0:>6}{0.0:>8.1f}"
                       f"{'  no data in corpus':>19}")
        else:
            flag = "   (too thin to conclude from)" if r.thin else ""
            out.append(f"  {r.label:<12}{rng:>12}{r.n:>6}{r.seconds:>8.1f}"
                       f"{r.p50_m:>9.3f}{r.p90_m:>9.3f}{flag}")
    return "\n".join(out)


# The slow/fast boundary for the window-length curve. Derived from the canonical
# buckets rather than chosen: it is the walk / brisk-walk edge, so "slow" and "fast"
# here mean the same thing they mean in the pocket table. A split placed INSIDE a
# bucket would give the chapter two different definitions of slow motion.
SPEED_SPLIT_MS = SPEED_POCKETS[3][1]


def window_length_curve(t_s, pos_truth_m, predictor_factory, windows_s,
                        *, speed_split_ms: float = SPEED_SPLIT_MS, model_name="model",
                        **score_kw) -> dict:
    """Error against window length, split into a slow and a fast regime. The
    crossing of the two curves is the argument for an adaptive window.

    The default split is `SPEED_SPLIT_MS`, the walk / brisk-walk bucket edge, so the
    two regimes named here are unions of the pocket-table buckets rather than a
    second, incompatible notion of slow and fast.

    `predictor_factory` is called with the window length, so a predictor whose
    parameters depend on the window (a Singer correlation time, a learned model's
    input length) can be rebuilt per point. Windows are scored by the SAME pass
    every other battery item uses."""
    out = {"windows_s": np.asarray(windows_s, float), "speed_split_ms": speed_split_ms,
           "slow_p50_m": [], "slow_p90_m": [], "slow_n": [],
           "fast_p50_m": [], "fast_p90_m": [], "fast_n": [], "all_p50_m": []}
    for w in out["windows_s"]:
        sc = score_windows(t_s, pos_truth_m, predictor_factory(float(w)),
                           window_s=float(w), model_name=model_name, **score_kw)
        slow = (sc.true_speed_ms >= STILL_SPEED_MS) & (sc.true_speed_ms < speed_split_ms)
        fast = sc.true_speed_ms >= speed_split_ms
        for tag, m in (("slow", slow), ("fast", fast)):
            e = sc.err_m[m]
            out[f"{tag}_n"].append(int(m.sum()))
            out[f"{tag}_p50_m"].append(float(np.percentile(e, 50)) if e.size else np.nan)
            out[f"{tag}_p90_m"].append(float(np.percentile(e, 90)) if e.size else np.nan)
        out["all_p50_m"].append(float(np.percentile(sc.err_m, 50)))
    for k, v in out.items():
        if isinstance(v, list):
            out[k] = np.array(v, float)
    return out


# Named input degradations for the degraded-input item. Each takes (accel, gyro,
# rng) and returns the degraded pair. They mirror the real failures Ch4 names, so
# the ladder in sec:mm-integration is grounded in the same taxonomy.
def degradation_clip(limit_ms2: float = 20.0):
    def f(accel, gyro, rng):
        return np.clip(accel, -limit_ms2, limit_ms2), gyro
    return f


def degradation_dropout(fraction: float = 0.5, hold: bool = True):
    """Drop a fraction of samples. `hold` replays the last good sample (a stale
    stream, which is the quiet failure) instead of leaving a gap."""
    def f(accel, gyro, rng):
        n = accel.shape[0]
        keep = rng.random(n) > fraction
        keep[0] = True
        a, g = accel.copy(), gyro.copy()
        if hold:
            idx = np.maximum.accumulate(np.where(keep, np.arange(n), 0))
            a, g = accel[idx], gyro[idx]
        else:
            a[~keep] = 0.0
            g[~keep] = 0.0
        return a, g
    return f


def degradation_bias(accel_bias_ms2=(0.3, 0.0, 0.0), gyro_bias_rads=(0.0, 0.0, 0.01)):
    def f(accel, gyro, rng):
        return accel + np.asarray(accel_bias_ms2, float), gyro + np.asarray(gyro_bias_rads, float)
    return f


def degradation_rate(decimate: int = 5):
    """Feed the model every n-th sample, held. The rate the model was TRAINED at
    and the rate it is RUN at are different sentences (CH7-R3 R3.8)."""
    def f(accel, gyro, rng):
        idx = np.repeat(np.arange(0, accel.shape[0], decimate), decimate)[:accel.shape[0]]
        return accel[idx], gyro[idx]
    return f


DEGRADATIONS = {
    "clipped": degradation_clip(),
    "stale (50 % held)": degradation_dropout(0.5),
    "biased": degradation_bias(),
    "decimated 5x": degradation_rate(5),
}


def degraded_input_report(t_s, pos_truth_m, predictor, degradations=None, *,
                          accel_ms2, gyro_rads, imu_t_s=None, seed: int = 20260727,
                          model_name="model", **score_kw) -> dict:
    """Score the same predictor on clean and on degraded input, and report both
    the accuracy loss AND whether the model's own uncertainty grew with it.

    The second half is the point: a model that gets worse and SAYS so can be
    gated and survived, while one that stays confident on garbage drags the filter
    with it. `sigma_ratio` is NaN for a predictor that reports no uncertainty,
    which is itself the answer for such a model.
    """
    degradations = DEGRADATIONS if degradations is None else degradations
    rng = np.random.default_rng(seed)
    base = score_windows(t_s, pos_truth_m, predictor, accel_ms2=accel_ms2,
                         gyro_rads=gyro_rads, imu_t_s=imu_t_s,
                         model_name=model_name, **score_kw)
    rows = {"clean": {"p50_m": float(np.percentile(base.err_m, 50)),
                      "p90_m": float(np.percentile(base.err_m, 90)),
                      "sigma_m": float(np.nanmedian(base.pred_sigma_m))
                      if base.pred_sigma_m is not None else float("nan"),
                      "err_ratio": 1.0, "sigma_ratio": 1.0}}
    for name, deg in degradations.items():
        a, g = deg(np.asarray(accel_ms2, float), np.asarray(gyro_rads, float), rng)
        sc = score_windows(t_s, pos_truth_m, predictor, accel_ms2=a, gyro_rads=g,
                           imu_t_s=imu_t_s, model_name=f"{model_name} [{name}]",
                           **score_kw)
        p50 = float(np.percentile(sc.err_m, 50))
        sig = (float(np.nanmedian(sc.pred_sigma_m))
               if sc.pred_sigma_m is not None else float("nan"))
        rows[name] = {
            "p50_m": p50, "p90_m": float(np.percentile(sc.err_m, 90)),
            "sigma_m": sig,
            "err_ratio": p50 / rows["clean"]["p50_m"] if rows["clean"]["p50_m"] > 0 else np.nan,
            "sigma_ratio": sig / rows["clean"]["sigma_m"] if rows["clean"]["sigma_m"] > 0 else np.nan,
        }
        # A failure is LOUD when the reported sigma grows at least as fast as the
        # error did, QUIET when the error grows and the confidence does not.
        rows[name]["loud"] = bool(np.isfinite(rows[name]["sigma_ratio"])
                                  and rows[name]["sigma_ratio"] >= rows[name]["err_ratio"] * 0.9)
    return rows


def battery_report(scores_by_track, *, model_name=None) -> dict:
    """The whole battery for one model as a flat dict of authoritative scalars,
    ready to go straight into a cache (so no caption ever re-derives a number
    from a plotting series). `scores_by_track` maps a track label to its
    `WindowScores`; the pocket table and still-drift are computed on the POOLED
    windows, the scale ratio per track as well as pooled."""
    if isinstance(scores_by_track, WindowScores):
        scores_by_track = {"track": scores_by_track}
    tracks = list(scores_by_track.values())
    pooled = WindowScores(
        model=model_name or tracks[0].model,
        t_start_s=np.concatenate([s.t_start_s for s in tracks]),
        duration_s=tracks[0].duration_s,
        pred_disp_m=np.concatenate([s.pred_disp_m for s in tracks]),
        true_disp_m=np.concatenate([s.true_disp_m for s in tracks]),
        err_m=np.concatenate([s.err_m for s in tracks]),
        true_speed_ms=np.concatenate([s.true_speed_ms for s in tracks]),
        heading_change_deg=np.concatenate([s.heading_change_deg for s in tracks]),
        dim=tracks[0].dim,
    )
    if len({s.duration_s for s in tracks}) > 1:
        raise ValueError("pooling windows of different lengths would mix regimes; "
                         "score each length separately")
    sd = still_drift(pooled)
    se = scale_error(scores_by_track)
    rows = speed_pockets(pooled)
    s = pooled.summary()
    return {
        "model": pooled.model, "window_s": pooled.duration_s,
        "n_windows": len(pooled), "n_tracks": len(tracks),
        "err_p50_m": s.p50, "err_p90_m": s.p90, "err_p99_m": s.p99,
        "err_max_m": s.max, "err_mean_m": s.mean,
        "still_drift_m_per_min": sd.m_per_min, "still_drift_p90_m_per_min": sd.p90_m_per_min,
        "still_n_windows": sd.n_windows, "still_seconds": sd.seconds,
        "scale_ratio": se.ratio, "scale_per_track": se.per_track,
        "scale_track_labels": se.track_labels, "scale_spread": se.spread,
        "scale_n_tracks": se.n_tracks,
        "pockets": [r.as_dict() for r in rows],
    }


def _level_attitude(accel_frd: np.ndarray, v0_nav: np.ndarray) -> np.ndarray:
    """A body-to-navigation rotation whose tilt comes from the window's own gravity
    direction and whose heading comes from the causal velocity.

    Tilt: a level accelerometer in Forward-Right-Down reads -g on its Down axis, so
    the navigation frame's Down direction expressed in BODY coordinates is
    -mean(a)/|mean(a)|. Rotating that body vector onto the navigation Down axis
    fixes two of the three degrees of freedom; the third (heading) is not
    observable from gravity and is set from the velocity estimate. Getting this
    construction backwards -- treating a body-frame direction as a column of the
    body-to-navigation matrix -- silently leaks a component of gravity into the
    horizontal channel whenever the device is tilted, which on a handheld record is
    always.
    """
    a_mean = accel_frd.mean(axis=0)
    down_b = -a_mean / max(np.linalg.norm(a_mean), 1e-9)
    e3 = np.array([0.0, 0.0, 1.0])
    # minimal rotation taking down_b (body) onto e3 (nav): Rodrigues about their cross
    axis = np.cross(down_b, e3)
    s, c = np.linalg.norm(axis), float(down_b @ e3)
    if s < 1e-12:
        R0 = np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    else:
        k = axis / s
        K = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
        R0 = np.eye(3) + s * K + (1.0 - c) * (K @ K)
    # yaw so the body forward axis points along the estimated direction of travel
    if np.linalg.norm(v0_nav[:2]) > 1e-6:
        x_nav = R0 @ np.array([1.0, 0.0, 0.0])
        yaw = np.arctan2(v0_nav[1], v0_nav[0]) - np.arctan2(x_nav[1], x_nav[0])
        cz, sz = np.cos(yaw), np.sin(yaw)
        R0 = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]) @ R0
    return R0


def inertial_predictor(*, g_ms2: float = 9.80665, R_init=None, frame_sign=(1.0, 1.0, 1.0),
                       accel_bias_ms2=(0.0, 0.0, 0.0)):
    """Dead reckoning on the inertial stream, as a window displacement predictor.

    This is the OTHER wiring of `sec:mm-dual-role` -- Ch6's process model, driven
    by a measured input instead of an assumed dynamics -- expressed against the
    same interface as the assumed-dynamics models, so the two can be scored side
    by side. It re-uses `sim.tracker.preintegrate` rather than re-implementing the
    integration; Ch6 owns that mechanism.

    Two deliberate concessions, both of which flatter this predictor and are
    disclosed wherever its numbers are reported:
      * the attitude at the window start is built from the window's own gravity
        direction plus the heading of the causal velocity estimate, so the
        predictor is not charged for the absolute-heading problem that
        `\\cref{ch:attitude-filters}` owns;
      * the accelerometer bias is whatever the caller passes, defaulting to zero.
    It is therefore a generous inertial baseline, not a deployed tracker. The
    reason to include it anyway is that it CONSUMES the inertial stream, which is
    what makes the degraded-input item mean anything for a classical model.

    `frame_sign` maps the sensor's axes onto the book's Forward-Right-Down
    convention (ULISS's MTi-7 reads +g on its up axis, so it needs (1,-1,-1)).
    """
    from .tracker import preintegrate, rotmat

    def f(w: MotionWindow):
        if w.accel_ms2 is None or w.gyro_rads is None or w.accel_ms2.shape[0] < 2:
            return np.zeros(w.dim)
        sign = np.asarray(frame_sign, float)
        acc = np.asarray(w.accel_ms2, float) * sign
        gyr = np.asarray(w.gyro_rads, float) * sign
        dt = w.duration_s / acc.shape[0]
        if R_init is not None:
            R = np.asarray(R_init, float)
        else:
            R = _level_attitude(acc, np.asarray(w.v0_ms, float))
        pre = preintegrate(gyr, acc, dt, np.zeros(3), np.asarray(accel_bias_ms2, float))
        T = w.duration_s
        g_nav = np.array([0.0, 0.0, g_ms2])               # NED: gravity along +Down
        v0 = np.zeros(3)
        v0[:min(3, w.v0_ms.size)] = np.asarray(w.v0_ms, float)[:3]
        d = v0 * T + 0.5 * g_nav * T ** 2 + R @ pre.dp
        return d[:w.dim]
    return f


def error_autocorrelation(scores: WindowScores, max_lag: int = 20,
                          component: str = "norm") -> dict:
    """Empirical autocorrelation of SUCCESSIVE per-window errors, and the variance
    inflation an independence assumption is missing (`eq:mm-inflation`).

    This is `sec:mm-uncertainty`'s primary artifact and `sec:mm-integration`'s
    double-counting evidence in one pass: if successive window errors are
    correlated, then treating each window's covariance as independent
    under-states the variance of their sum by the bracket of `eq:mm-inflation`,

        Var(sum of n errors) = n sigma^2 (1 + 2 sum_l (1 - l/n) rho_l).

    `component` selects what the correlation is computed on: "norm" for the error
    magnitude, or "signed" for the per-axis error stacked, which is the quantity
    the filter actually consumes. Returns the lags, rho, the noise band
    (+-1.96/sqrt(m), the usual white-noise band), the first lag inside that band,
    and the inflation factor.
    """
    if component == "norm":
        e = scores.err_m - scores.err_m.mean()
        series = [e]
    else:
        d = scores.pred_disp_m - scores.true_disp_m
        series = [d[:, c] - d[:, c].mean() for c in range(d.shape[1])]
    m = series[0].size
    max_lag = int(min(max_lag, m - 2))
    rho = np.zeros(max_lag + 1)
    used = 0
    for x in series:
        denom = float(x @ x)
        if denom <= 0:
            # a component with no variance carries no correlation information;
            # averaging it in as zero would dilute the components that do
            continue
        for lag in range(max_lag + 1):
            rho[lag] += float(x[lag:] @ x[:m - lag]) / denom
        used += 1
    rho /= max(used, 1)
    band = 1.96 / np.sqrt(m)
    inside = np.where(np.abs(rho[1:]) < band)[0]
    first_inside = int(inside[0] + 1) if inside.size else max_lag + 1

    def inflation_for(n_sum: int) -> float:
        """The bracket of `eq:mm-inflation` for a sum of `n_sum` window errors.

        Two deliberate choices. The factor depends on HOW MANY windows are being
        accumulated, so it is a function of n rather than one number -- quoting a
        single "inflation factor" without its n is meaningless. And the sum runs
        only over lags whose correlation is statistically distinguishable from
        zero: including the noise-level tail lets estimation noise at high lag
        cancel a real correlation at lag 1 and can even return a factor below one,
        which would be an artifact of the estimator rather than a property of the
        data."""
        sig = min(first_inside, n_sum)
        lags = np.arange(1, max(sig, 1))
        if lags.size == 0:
            return 1.0
        return 1.0 + 2.0 * float(np.sum((1.0 - lags / n_sum) * rho[lags]))

    return {"lags": np.arange(max_lag + 1), "rho": rho, "noise_band": float(band),
            "first_lag_inside_band": first_inside, "n_windows": int(m),
            "inflation_for": inflation_for,
            "inflation_at_n": {n: inflation_for(n) for n in (2, 5, 10, 20)},
            "lag1_rho": float(rho[1]) if max_lag >= 1 else float("nan"),
            "component": component}


def longest_still_stretch(scores: WindowScores):
    """The single longest run of consecutive stationary windows, and the model's
    predicted drift rate over just that stretch.

    The pooled standing-still scalar mixes many short stops; a reader asking "how
    fast does it wander when the platform stands still for two minutes" wants the
    one long stretch, stated as one measurement with its duration attached rather
    than as a population claim."""
    m = scores.stationary.astype(int)
    best_len = best_start = cur_len = 0
    for k, v in enumerate(m):
        cur_len = cur_len + 1 if v else 0
        if cur_len > best_len:
            best_len, best_start = cur_len, k - cur_len + 1
    if best_len == 0:
        return {"n_windows": 0, "seconds": 0.0, "m_per_min": float("nan"),
                "t_start_s": float("nan"), "net_drift_m": float("nan")}
    sl = slice(best_start, best_start + best_len)
    per_min = np.linalg.norm(scores.pred_disp_m[sl], axis=1) / scores.duration_s * 60.0
    net = float(np.linalg.norm(scores.pred_disp_m[sl].sum(axis=0)))
    return {"n_windows": int(best_len), "seconds": float(best_len * scores.duration_s),
            "m_per_min": float(np.median(per_min)),
            "p90_m_per_min": float(np.percentile(per_min, 90)),
            "t_start_s": float(scores.t_start_s[best_start]),
            "net_drift_m": net,
            "net_m_per_min": net / (best_len * scores.duration_s) * 60.0}


def pocket_run_structure(scores: WindowScores, pockets=SPEED_POCKETS,
                         window_lengths_s=(2.0, 5.0, 10.0)) -> list:
    """Per speed bucket: how many CONTIGUOUS runs the bucket is made of, how long
    its longest run is, and how many non-overlapping windows of each requested
    length fit inside those runs.

    This decides whether a per-bucket window-length curve is computable at all, and
    total seconds is the wrong test for it. A bucket can hold several minutes in
    aggregate and still be unusable, because the time arrives as hundreds of
    fragments: a speed band that the platform only ever passes THROUGH, between
    standing and walking, looks well populated in a histogram and contains no
    interval long enough to evaluate a multi-second window over. Report the run
    structure next to the population or the pocket table will mislead.
    """
    dur = scores.duration_s
    out = []
    for label, lo, hi in pockets:
        m = (scores.true_speed_ms >= lo) & (scores.true_speed_ms < hi)
        runs, cur = [], 0
        for v in m:
            if v:
                cur += 1
            elif cur:
                runs.append(cur)
                cur = 0
        if cur:
            runs.append(cur)
        runs = np.array(runs, int)
        row = {"label": label, "lo_ms": float(lo), "hi_ms": float(hi),
               "n_windows": int(m.sum()), "seconds": float(m.sum() * dur),
               "n_runs": int(runs.size),
               "longest_run_s": float(runs.max() * dur) if runs.size else 0.0,
               "median_run_s": float(np.median(runs) * dur) if runs.size else 0.0}
        for w in window_lengths_s:
            need = int(np.ceil(w / dur))
            row[f"fits_{w:g}s"] = int(np.sum(runs // need)) if runs.size else 0
        out.append(row)
    return out


# The scored span is part of the evaluation protocol, not of the dataset, so it
# lives here with the evaluator rather than in a loader -- and it lives in exactly
# one place, because two scripts choosing their own span is how the same model ends
# up with two different P50s in the same chapter.
def antialias_decimate(x: np.ndarray, fs_in_hz: float, fs_out_hz: float):
    """Low-pass then subsample, returning (decimated array, decimation factor).

    Subsampling without the filter folds every component above the new Nyquist back
    into the band (`sec:imu-odr`), and a walking accelerometer has real content well
    past 25 Hz, so a 200 Hz stream "decimated" to 50 Hz by slicing is already
    corrupted and every model trained on it inherits the corruption. This is a
    correctness step, not a smoothing preference. `scipy.signal.decimate` applies a
    zero-phase (forward-backward) filter, so no group delay is introduced and the
    truth alignment is unaffected.
    """
    x = np.asarray(x, float)
    q = int(round(fs_in_hz / fs_out_hz))
    if q <= 1:
        return x, 1
    from scipy.signal import decimate
    out = decimate(x, q, axis=0, ftype="fir", zero_phase=True)
    return out, q


def load_uliss_battery_tracks(cache_path, *, clip_to_imu: bool = True,
                              target_fs_hz: Optional[float] = 50.0,
                              tracks=None) -> dict:
    """The ULISS tracks as the battery scores them: label -> dict with the truth
    trajectory and the inertial stream on a shared clock.

    `clip_to_imu` restricts each track to the span where BOTH the reference
    trajectory and the inertial record exist, and it defaults to True because that
    is the only span on which an input-driven model and an assumed-dynamics model
    can be compared over the same windows. It matters more than it sounds: on
    S1/TEST_01 the foot reference covers 491 s against 347 s of inertial data, and
    most of the extra time is the subject standing still before the walk starts, so
    including it changes the stationary population by a factor of two and moves
    every pooled percentile.

    Set `clip_to_imu=False` only for a figure that uses the truth alone, and say so
    in the caption -- numbers from the two spans are not comparable.

    `target_fs_hz` low-passes and decimates the inertial stream from its cached
    source rate (see `antialias_decimate`); pass None to get the source rate
    untouched. Every rate the input-rate ablation reports comes through here, from
    the one cached source, so no two rates differ in how they were produced.
    """
    z = np.load(cache_path, allow_pickle=True)
    keys = [str(k) for k in z["track_keys"]] if tracks is None else list(tracks)
    out = {}
    for k in keys:
        ft = z[f"{k}__foot_t_s"].astype(float)
        it = z[f"{k}__imu_t_s"].astype(float)
        acc = z[f"{k}__imu_accel_ms2"].astype(float)
        gyr = z[f"{k}__imu_gyro_rads"].astype(float)
        fs = float(z[f"{k}__imu_fs_hz"])
        if target_fs_hz is not None and target_fs_hz < fs:
            acc, q = antialias_decimate(acc, fs, target_fs_hz)
            gyr, _ = antialias_decimate(gyr, fs, target_fs_hz)
            it, fs = it[::q][:acc.shape[0]], fs / q
            acc, gyr = acc[:it.size], gyr[:it.size]
        m = ft >= 0.0
        if clip_to_imu:
            m &= (ft >= max(0.0, it[0])) & (ft <= it[-1])
        out[k] = {
            "t_s": ft[m],
            "pos_m": np.stack([z[f"{k}__foot_x_m"][m], z[f"{k}__foot_y_m"][m]],
                              axis=1).astype(float),
            "imu_t_s": it, "accel_ms2": acc, "gyro_rads": gyr, "imu_fs_hz": fs,
            "clipped_to_imu": bool(clip_to_imu),
        }
    return out


# ===========================================================================
# Variance inflation for correlated window measurements (eq:mm-inflation)
# ===========================================================================
#
# The weight (1 - l/n) appears in TWO different calculations that answer two
# different questions, and they are one accidental substitution apart. They get two
# functions named after what they return, never one function with a mode flag,
# because the algebra is three lines of the same shape either way:
#
#   variance_of_sum(rho, n)          the variance of a sum of exactly n window
#                                    errors. The weight is COMBINATORIAL -- it counts
#                                    the (n - l) lag-l pairs among n terms -- and the
#                                    result is exact given rho.
#   long_run_inflation_factor(rho,L) the effective-sample-size reduction for a stream
#                                    the filter keeps receiving. The SAME weight is
#                                    now a Bartlett taper and L is a chosen
#                                    bandwidth. This is the Newey-West
#                                    heteroskedasticity-and-autocorrelation-consistent
#                                    estimator, and it is the quantity the chapter
#                                    quotes.
#
# Evaluating the first at n = L+1 and calling it the long-run factor is the specific
# bug the naming prevents. The two coincide numerically at L = n-1, which is exactly
# why the mistake is easy to make and hard to see.
#
# Never write the bracket as 1 + 2*sum(rho**2). That form is a coincidence of the
# idealized triangular overlap model, where the weight (1 - l/n) happens to equal
# rho_l; a measured rho is not triangular and the shorthand is then simply wrong.


def variance_of_sum(rho, n: int) -> float:
    """The exact bracket of `eq:mm-inflation` for a sum of exactly `n` window errors:

        Var(sum) = n sigma^2 (1 + 2 sum_{l=1}^{n-1} (1 - l/n) rho_l)

    and this returns the bracket. `rho` is indexed from lag 0 (rho[0] is ignored).

    NOT for the reported scale error. `sec:mm-assessment` ships scale as per-track
    ratios plus their measured spread, explicitly not as a confidence interval
    (CH7-R4.5), and routing it through this function would make it a confidence
    interval in everything but name. Its legitimate use is analytic -- showing how
    total-distance uncertainty grows with track length -- and it assumes the
    per-window variance and correlation are STATIONARY across the span summed, which
    on a real track they are not: error concentrates at stops, turns and speed
    changes, which is this chapter's whole thesis. Evaluate it per regime or state
    the caveat beside the number.
    """
    rho = np.asarray(rho, float).ravel()
    n = int(n)
    if n <= 1:
        return 1.0
    lags = np.arange(1, min(n, rho.size))
    return 1.0 + 2.0 * float(np.sum((1.0 - lags / n) * rho[lags]))


def long_run_inflation_factor(rho, bandwidth: int) -> float:
    """The Bartlett-tapered (Newey-West) long-run variance inflation factor:

        f(L) = 1 + 2 sum_{l=1}^{L} (1 - l/(L+1)) rho_l

    KEEP THE TAPER. The Bartlett kernel is positive semidefinite, which is what
    guarantees a non-negative estimate; a rectangular truncated sum has no such
    guarantee and on a noisy rho can return a factor BELOW ONE, which would silently
    DEFLATE the covariance -- the exact failure direction this machinery exists to
    prevent, and invisible in a calibration plot.

    `bandwidth` is a choice, so report the factor at more than one: each rho_l
    carries a standard error around 1/sqrt(N), so partial sums accumulate variance as
    L grows. Use `inflation_bandwidth_sweep`.
    """
    rho = np.asarray(rho, float).ravel()
    L = int(min(bandwidth, rho.size - 1))
    if L < 1:
        return 1.0
    lags = np.arange(1, L + 1)
    return 1.0 + 2.0 * float(np.sum((1.0 - lags / (L + 1.0)) * rho[lags]))


def saturated_inflation_factor(rho, max_lag: Optional[int] = None) -> float:
    """The UNTAPERED limit `1 + 2 sum_{l>=1} rho_l`, which is what
    `long_run_inflation_factor` converges to as the bandwidth grows.

    This is the form the chapter's worked triangular example quotes as ten. It is
    NOT positive-semidefinite-guaranteed, so it is for analytic and reference use
    (and for reproducing that example), never the number to publish from a measured
    autocorrelation -- use the tapered estimator for that.
    """
    rho = np.asarray(rho, float).ravel()
    hi = rho.size if max_lag is None else int(min(max_lag + 1, rho.size))
    return 1.0 + 2.0 * float(np.sum(rho[1:hi]))


def inflation_bandwidth_sweep(rho, bandwidths=(5, 10, 20)) -> dict:
    """The tapered factor at several bandwidths, so the reader sees the sensitivity
    rather than a single scalar printed to two decimals it does not have."""
    return {int(L): long_run_inflation_factor(rho, int(L)) for L in bandwidths}


def _autocorr(x: np.ndarray, max_lag: int) -> np.ndarray:
    """Biased autocorrelation of a 1-D series, lag 0 first. No de-meaning here: the
    caller decides, because whether the mean is removed is the whole point of the
    raw-versus-de-meaned pair."""
    x = np.asarray(x, float).ravel()
    m = x.size
    denom = float(x @ x)
    if denom <= 0:
        return np.zeros(max_lag + 1)
    return np.array([float(x[l:] @ x[:m - l]) / denom
                     for l in range(min(max_lag, m - 2) + 1)])


def window_error_correlation(err_per_axis: np.ndarray, sigma_per_axis=None, *,
                             max_lag: int = 30, bandwidths=(5, 10, 20)) -> dict:
    """The correlation structure of a sequence of per-window errors, with everything
    the chapter needs to quote a variance inflation and to separate a bias from a
    drift.

    `err_per_axis` is (n_windows, n_axes) of SIGNED per-axis errors in METRES, in the
    model's OWN window-anchored frame -- the frame its predicted covariance is
    diagonal in. Two rules behind that, both of which produce plausible numbers when
    broken:

      * SIGNED components, never the error magnitude. A magnitude is non-negative, so
        its mean is not a bias (a zero-mean 2-axis error has expected magnitude
        sigma*sqrt(pi/2)) and de-meaning it destroys the identity below while still
        printing numbers.
      * The MODEL frame, not along-track and cross-track. The factor multiplies the
        model's own per-axis variances, so a correlation computed in a different
        basis does not correspond to the variances it scales -- and along/cross-track
        is degenerate at rest anyway, since a stationary platform has no track
        direction.

    `sigma_per_axis`, when given, is the model's predicted 1-sigma per window per
    axis. The correlation that feeds the factor is then computed on the WHITENED
    residual (each axis divided by its own sigma): that makes the axes commensurable,
    which matters because the factor is a scalar, and strips the variance
    heterogeneity that does not belong in a correlation. The BIAS is computed on the
    UN-whitened errors in metres, because whitening divides the bias by sigma too and
    a gap test on whitened residuals recovers the dimensionless |b|/sigma, which
    cannot be compared against a standing-still rate in metres per minute.

    Returns raw AND de-meaned correlations. The gap between them measures the mean
    error: for e = b + eps with white eps, the raw autocorrelation plateaus at
    b^2/(b^2+sigma^2), so the plateau plus the de-meaned variance recovers |b|.
    Reading the three cases: an OFFSET shows a high raw plateau and a near-zero
    de-meaned correlation; a DRIFT shows both high; white noise shows both near zero.
    """
    e = np.asarray(err_per_axis, float)
    if e.ndim == 1:
        e = e[:, None]
    n, n_ax = e.shape
    out = {"n_windows": int(n), "n_axes": int(n_ax), "max_lag": int(max_lag)}
    # --- correlation for the factor: whitened if sigma is available -----------
    if sigma_per_axis is not None:
        sig = np.asarray(sigma_per_axis, float)
        if sig.ndim == 1:
            sig = sig[:, None]
        w = e / np.maximum(sig, 1e-12)
        out["whitened"] = True
    else:
        w = e
        out["whitened"] = False
    rho_raw = np.mean([_autocorr(w[:, c], max_lag) for c in range(n_ax)], axis=0)
    rho_dm = np.mean([_autocorr(w[:, c] - w[:, c].mean(), max_lag)
                      for c in range(n_ax)], axis=0)
    band = 1.96 / np.sqrt(max(n, 2))
    out["rho_raw"] = rho_raw
    out["rho_demeaned"] = rho_dm
    out["noise_band"] = float(band)
    # The decay lag is the first lag whose de-meaned correlation falls inside the
    # noise band. If that never happens inside `max_lag`, there IS no measured decay
    # lag: `decay_lag` is None and the boolean says so. It used to fall back to
    # max_lag + 1, which reads as a measurement -- a caption quoting "31" against a
    # max_lag of 30 states the opposite of what happened (CH7-R4.22).
    inside = np.where(np.abs(rho_dm[1:]) < band)[0]
    decayed = bool(inside.size)
    out["decay_within_max_lag"] = decayed
    out["decay_lag"] = int(inside[0] + 1) if decayed else None
    out["lag1_rho_demeaned"] = float(rho_dm[1]) if rho_dm.size > 1 else float("nan")
    out["lag1_rho_raw"] = float(rho_raw[1]) if rho_raw.size > 1 else float("nan")
    out["factor_by_bandwidth"] = inflation_bandwidth_sweep(rho_dm, bandwidths)
    out["bandwidths"] = tuple(int(b) for b in bandwidths)
    # The SATURATED (untapered) factor is the apples-to-apples comparison against a
    # published pooled figure such as TLIO's ten, so it is emitted alongside the
    # tapered sweep rather than left to be re-derived. Summed only to the de-meaned
    # decay lag, since beyond that the terms are noise -- so it is only a limit when
    # the correlation actually decayed inside the range looked at. When it did not,
    # the sum of everything looked at is NOT that limit and is not published as one.
    out["saturated_factor"] = (saturated_inflation_factor(rho_dm, out["decay_lag"])
                               if decayed else float("nan"))
    # --- bias: the SAMPLE MEAN is the primary estimator ----------------------
    mean_axis = e.mean(axis=0)
    out["mean_error_m_per_axis"] = mean_axis
    out["bias_norm_m"] = float(np.linalg.norm(mean_axis))
    out["var_about_mean_m2_per_axis"] = e.var(axis=0)
    # --- the plateau cross-check, from a different moment --------------------
    # A plateau of the RAW correlation beyond the de-meaned decay lag estimates
    # P = b^2/(b^2+sigma^2), hence |b|/sigma = sqrt(P/(1-P)). Badly conditioned as
    # P -> 1, so the plateau's own standard error is propagated rather than a
    # threshold flag being chosen: d(b/s)/(b/s) = dP / (2 P (1-P)).
    lo = min(out["decay_lag"] if decayed else rho_dm.size,
             max(rho_raw.size - 2, 1))
    plateau = float(np.mean(rho_raw[lo:])) if rho_raw.size > lo else float("nan")
    out["plateau_raw"] = plateau
    out["plateau_se"] = float(band / 1.96)
    if np.isfinite(plateau) and 0.0 < plateau < 1.0:
        ratio = float(np.sqrt(plateau / (1.0 - plateau)))
        rel = out["plateau_se"] / (2.0 * plateau * (1.0 - plateau))
        out["bias_over_sigma_crosscheck"] = ratio
        out["bias_over_sigma_crosscheck_rel_se"] = float(rel)
    else:
        out["bias_over_sigma_crosscheck"] = float("nan")
        out["bias_over_sigma_crosscheck_rel_se"] = float("nan")
    if sigma_per_axis is not None:
        sig = np.asarray(sigma_per_axis, float)
        med = float(np.median(sig))
        out["sigma_median_m"] = med
        out["bias_over_sigma_from_mean"] = (out["bias_norm_m"] / med
                                            if med > 0 else float("nan"))
    # --- the two discriminators, stated rather than left to a reader ----------
    # (1) raw versus de-meaned: an OFFSET loses its correlation when de-meaned, a
    #     DRIFT keeps it, white noise has none either way.
    r1_raw, r1_dm = out["lag1_rho_raw"], out["lag1_rho_demeaned"]
    if not (np.isfinite(r1_raw) and np.isfinite(r1_dm)):
        out["discriminator_raw_vs_demeaned"] = "undetermined"
    elif r1_raw > 0.3 and abs(r1_dm) < 0.15:
        out["discriminator_raw_vs_demeaned"] = "offset (raw high, de-meaned near zero)"
    elif r1_dm > 0.3:
        out["discriminator_raw_vs_demeaned"] = "drift (correlation survives de-meaning)"
    else:
        out["discriminator_raw_vs_demeaned"] = "white (neither correlated)"
    # (2) plateau versus mean. A plateau-derived bias LARGER than the sample mean's,
    #     outside their intervals, indicates the fluctuation about the bias carries
    #     its own correlation -- i.e. drift rather than a constant offset -- because
    #     the plateau identity assumes that fluctuation is white.
    #     COMPARE LIKE WITH LIKE: the plateau identity's sigma is the ACTUAL
    #     fluctuation about the bias, not the sigma the model predicts. Dividing the
    #     mean by the PREDICTED sigma instead would fold a calibration error into a
    #     drift diagnosis and label a pure offset as drift (it did, before this).
    resid_std = float(np.sqrt(np.mean(out["var_about_mean_m2_per_axis"])))
    out["bias_over_residual_std"] = (out["bias_norm_m"] / resid_std
                                     if resid_std > 0 else float("nan"))
    bm = out["bias_over_residual_std"]
    bp = out["bias_over_sigma_crosscheck"]
    rel = out["bias_over_sigma_crosscheck_rel_se"]
    if np.isfinite(bm) and np.isfinite(bp) and np.isfinite(rel):
        lo, hi = bp * (1.0 - rel), bp * (1.0 + rel)
        out["discriminator_plateau_vs_mean"] = (
            "plateau ABOVE mean -> correlated fluctuation (drift)" if bm < lo else
            "plateau BELOW mean" if bm > hi else
            "consistent (offset, white fluctuation)")
        out["bias_over_sigma_crosscheck_interval"] = (float(lo), float(hi))
    else:
        out["discriminator_plateau_vs_mean"] = "undetermined"
    return out


def tail_underfit_check(err_m, sigma_m, *, decile: float = 90.0,
                        loss_schedule: str = "unspecified") -> dict:
    """The statistics behind the beta-NLL negative check (seitzer2022betanll).

    The pathology: a model trained on Gaussian negative log-likelihood can buy
    likelihood by INFLATING its variance where the error is large, instead of fitting
    the mean there. Where that happens, the hard decile is over-covered -- its
    predicted sigma grows faster than its error does -- and the normalised squared
    error in that decile comes out LOW rather than high.

    So the diagnostic is the direction of the coverage, not the size of the error.
    `nsq_ratio_tail_to_bulk` well below one means the tail's variance was inflated to
    swallow it, which is the pathology and the case for beta-NLL. At or above one
    means the tail is under-covered like everything else, so variance inflation is not
    what the model did and beta-NLL has nothing to fix here.

    SCOPE, and it is not optional. An MSE warm-up before the likelihood stage is a
    known mitigation for exactly this pathology, so a negative result on a
    warm-started model supports "with an MSE warm-up we did not observe it" and NEVER
    "it does not happen". Pass `loss_schedule` and it is carried into the reading, so
    the artifact states its own scope and a later reader cannot drop the condition.
    Reporting the absence while quietly having taken the prophylactic would be the
    same shape of error as reporting a baseline that was secretly using truth.

    Reported rather than asserted, because a negative check without its statistics is
    an assertion.
    """
    e = np.asarray(err_m, float).ravel()
    sig = np.asarray(sigma_m, float)
    if sig.ndim > 1:
        sig = np.sqrt((sig ** 2).sum(axis=1))          # per-window total sigma
    thr = float(np.percentile(e, decile))
    tail, bulk = e >= thr, e < thr
    nsq = (e / np.maximum(sig, 1e-12)) ** 2
    out = {
        "decile": float(decile), "threshold_m": thr,
        "n_tail": int(tail.sum()), "n_bulk": int(bulk.sum()),
        "err_median_tail_m": float(np.median(e[tail])),
        "err_median_bulk_m": float(np.median(e[bulk])),
        "sigma_median_tail_m": float(np.median(sig[tail])),
        "sigma_median_bulk_m": float(np.median(sig[bulk])),
        "nsq_median_tail": float(np.median(nsq[tail])),
        "nsq_median_bulk": float(np.median(nsq[bulk])),
    }
    out["err_ratio_tail_to_bulk"] = out["err_median_tail_m"] / out["err_median_bulk_m"]
    out["sigma_ratio_tail_to_bulk"] = out["sigma_median_tail_m"] / out["sigma_median_bulk_m"]
    out["nsq_ratio_tail_to_bulk"] = out["nsq_median_tail"] / out["nsq_median_bulk"]
    out["variance_inflation_pathology"] = bool(out["nsq_ratio_tail_to_bulk"] < 0.5)
    out["loss_schedule"] = loss_schedule
    out["reading"] = (
        ("PRESENT: the tail's variance was inflated to swallow its error, which is what "
         "beta-NLL exists to fix")
        if out["variance_inflation_pathology"] else
        ("ABSENT under this loss schedule (%s): the tail is under-covered along with "
         "everything else, so variance inflation is not the failure mode here. An MSE "
         "warm-up is a known mitigation for this pathology, so this supports 'we did "
         "not observe it with a warm-up', NOT 'it does not happen'." % loss_schedule))
    return out


def bias_rate_m_per_min(bias_norm_m: float, increments_consumed_per_min: float) -> float:
    """Convert a per-window bias magnitude into a drift rate.

    The multiplier is the number of increments the filter CONSUMES per minute, not
    the number computed. At a one-second stride both are sixty; at a tenth-second
    overlapping stride the computed count is six hundred while the consumed count is
    still sixty, and using six hundred would inflate the comparison tenfold and read
    as a real disagreement with the standing-still scalar."""
    return float(bias_norm_m) * float(increments_consumed_per_min)


def per_pocket_correlation(scores: WindowScores, err_per_axis, sigma_per_axis=None, *,
                           pockets=SPEED_POCKETS, min_windows: int = 30,
                           max_lag: int = 30, bandwidths=(5, 10, 20)) -> list:
    """The correlation diagnostic per speed pocket, as a mixture check on the pooled
    factor.

    A pooled correlation over a heterogeneous track is a variance-weighted average of
    the regimes' correlation SHAPES, and a bandwidth sweep cannot detect that: the
    sweep varies the bandwidth on already-pooled data. Note what can and cannot
    appear. Variance differences between pockets are invisible to a correlation by
    construction (it is normalised by the lag-0 term) and harmless to the factor
    anyway, since the factor scales the model's own per-window covariance which
    already carries the variance. What CAN corrupt the factor is a difference in
    correlation LENGTH -- during a stop the per-window error is nearly constant, so
    it decays far more slowly than in the bulk, and a pooled factor then
    under-inflates the tail. So the decay lag is the column to read first.

    Pockets below `min_windows` report `insufficient_data` rather than a number: each
    correlation estimate carries a standard error around 1/sqrt(N), per-pocket N is
    small on this corpus, and a noisy per-pocket factor would otherwise read as a
    real divergence -- reporting our own sample size as if it were a finding.
    """
    e = np.asarray(err_per_axis, float)
    if e.ndim == 1:
        e = e[:, None]
    rows = []
    for label, lo, hi in pockets:
        m = (scores.true_speed_ms >= lo) & (scores.true_speed_ms < hi)
        n = int(m.sum())
        row = {"label": label, "lo_ms": float(lo), "hi_ms": float(hi), "n_windows": n,
               "seconds": float(n * scores.duration_s)}
        if n < min_windows:
            row["insufficient_data"] = True
            row["min_windows"] = int(min_windows)
            rows.append(row)
            continue
        sig = None if sigma_per_axis is None else np.asarray(sigma_per_axis, float)[m]
        c = window_error_correlation(e[m], sig, max_lag=max_lag, bandwidths=bandwidths)
        row.update({"insufficient_data": False, "min_windows": int(min_windows),
                    "decay_lag": c["decay_lag"],
                    "decay_within_max_lag": c["decay_within_max_lag"],
                    "lag1_rho_demeaned": c["lag1_rho_demeaned"],
                    "lag1_rho_raw": c["lag1_rho_raw"],
                    "noise_band": c["noise_band"],
                    "factor_by_bandwidth": c["factor_by_bandwidth"],
                    "mean_error_m_per_axis": c["mean_error_m_per_axis"].tolist(),
                    "bias_norm_m": c["bias_norm_m"],
                    "var_about_mean_m2_per_axis": c["var_about_mean_m2_per_axis"].tolist(),
                    "plateau_raw": c["plateau_raw"],
                    "saturated_factor": c["saturated_factor"],
                    "discriminator_raw_vs_demeaned": c["discriminator_raw_vs_demeaned"],
                    "discriminator_plateau_vs_mean": c["discriminator_plateau_vs_mean"],
                    "bias_over_sigma_from_mean": c.get("bias_over_sigma_from_mean", float("nan")),
                    # the LIKE-FOR-LIKE ratio the plateau test is read against: the bias
                    # divided by the ACTUAL fluctuation about it, not by the sigma the
                    # model predicts. It also says where this pocket sits in the
                    # well-conditioned band for the plateau route, which degrades as the
                    # bias grows past the fluctuation.
                    "bias_over_residual_std": c["bias_over_residual_std"],
                    "bias_over_sigma_crosscheck": c["bias_over_sigma_crosscheck"],
                    "bias_over_sigma_crosscheck_rel_se": c["bias_over_sigma_crosscheck_rel_se"],
                    "rho_raw": c["rho_raw"].tolist(),
                    "rho_demeaned": c["rho_demeaned"].tolist()})
        rows.append(row)
    return rows
