"""Wiring a forecast into the filter the book already built (`sec:mp-prior`).

This module implements the DEFAULT wiring of the chapter, which Maestro ruled
MP-R4(5) after Tracer's scan: Option A, the forecast as a coasting prior through
a satellite dropout, offered to the Chapter 8 integrated tracker (the Chapter 6
loosely-coupled EKF plus the learned-model measurement path, the gate and the
fallback ladder). During a dropout that filter coasts on its process model; a
forecast gives it something to coast ON.

The mechanism is deliberately boring. `sim.tracker.LooselyCoupledEKF.run` grew
ONE optional parameter, `prior_hook`, which is consulted once per epoch and may
return `StatePrior` packets. Each packet enters through the same update path as
a GNSS fix, with the same gate available and the same clone bookkeeping honoured.
With no hook installed the filter is the filter every earlier chapter ran, and a
test pins that claim rather than asserting it.

THE HAZARD, STATED AND NOT RESOLVED HERE
----------------------------------------
A forecast built from the filter's own posterior is correlated with the state it
is then used to correct. A Kalman update assumes the measurement noise is
independent of the state error; when it is not, the reported covariance shrinks
while the true error does not, and every accuracy metric in the book keeps
looking fine while the consistency statistic is the only thing that sees it.
This is the same family as the consider-state defect in `shared-terms.md`, and
it is NOT the correlation stochastic cloning solves (`sec:mm-cloning`): cloning
handles the correlation between two epochs the filter itself holds.

Three facts make it arithmetic rather than rhetoric:

1. `prediction.core.Forecast` publishes `disp_anchor_cross_m2`, the exact
   cross-covariance between the anchor's position error and the forecast's
   displacement error. It is not zero for any model whose position and velocity
   errors are correlated, which is every model a filter produces.
2. `forecast_priors` REFUSES to pick a covariance for you. `covariance_mode` has
   no default, because the two honest choices differ by exactly the anchor's own
   uncertainty and choosing silently is how an over-confident arm gets built by
   accident.
3. Neither mode removes the correlation. Both are wirings a practitioner builds;
   the chapter's job is to measure what each one costs.

    TODO(sable-protocol-item-4): the remedy -- whether the case study runs the
    naive wiring as the deliberately-losing arm only, inflates by a measured
    horizon-dependent factor, or carries the cross-covariance through a
    cloning-style joint update -- is Sable's held-out protocol item 4 and
    Kalman's estimator call. It is NOT guessed here. What this module ships is
    the plumbing plus the instrumentation that will let that decision be made on
    numbers: `disp_anchor_cross_m2`, the separate `prior_*` logs on
    `TrackResult`, and the NEES path in `prediction.scoring`.
"""
from typing import Callable, Optional, Sequence

import numpy as np

from .tracker_ext import FilterView, StatePrior

from .core import Forecast

# The two honest ways to size the covariance of an ABSOLUTE position prior built
# from a forecast, and what each one is.
COVARIANCE_MODES = {
    "displacement": (
        "the forecast's own displacement covariance only. Correct for a RELATIVE "
        "quantity and too small for the absolute position prior built here, "
        "because it omits the anchor's own position uncertainty. This is the "
        "naive wiring people actually build, and it is the chapter's deliberately "
        "losing arm -- tuned honestly, kept in print."),
    "absolute": (
        "the forecast's absolute position covariance, which carries the anchor's "
        "position uncertainty forward. Correctly SIZED for an absolute prior and "
        "still correlated with the state it corrects, so it reduces the "
        "over-confidence rather than removing it."),
}


def forecast_priors(forecast: Forecast, anchor_pos_ned, *, covariance_mode: str,
                    t_anchor_s: Optional[float] = None,
                    horizons_s: Optional[Sequence[float]] = None,
                    gate_chi2: Optional[float] = None,
                    inflate: float = 1.0,
                    label: str = "forecast",
                    apply: bool = True,
                    vertical_sigma_m: float = 1e3) -> list:
    """Turn one `Forecast` into the `StatePrior` packets a filter can consume.

    One packet per rung of the ladder, at epoch `t_anchor + h`, carrying the
    forecast's absolute position mean and the covariance selected by
    `covariance_mode` (see `COVARIANCE_MODES`; there is no default on purpose).

    The forecast is horizontal (`dim = 2`) because the pedestrian corpus has no
    vertical reference to have trained or tuned against. The packet is 3-D
    because the filter is, so the Down channel is given a deliberately enormous
    variance -- `vertical_sigma_m` defaults to a kilometre -- which is a prior
    saying "I know nothing about your altitude" rather than a silent zero that
    would clamp the vertical channel to the horizontal forecast's plane. A prior
    is never accepted tighter than its source declares (`sec:cs-external-prior`),
    and an unsupervised channel declares nothing.

    `inflate` scales every covariance as a VARIANCE (not a sigma), for the crude
    single-factor recalibration `sec:mp-prior` argues is not enough. It is here
    so the chapter can measure that, not assert it.
    """
    if covariance_mode not in COVARIANCE_MODES:
        raise ValueError(
            f"covariance_mode must be one of {sorted(COVARIANCE_MODES)} and has "
            "no default: the two differ by the anchor's own position uncertainty "
            "and choosing silently is how an over-confident arm gets built")
    if inflate <= 0:
        raise ValueError("inflate is a variance scale and is positive")
    if forecast.dim != 2:
        raise ValueError("forecast_priors expects a horizontal (2-D) forecast")

    t0 = float(forecast.t_anchor_s if t_anchor_s is None else t_anchor_s)
    p0 = np.asarray(anchor_pos_ned, float)
    if p0.size < 2:
        raise ValueError("anchor_pos_ned must carry at least North and East")
    C = (forecast.disp_cov_m2 if covariance_mode == "displacement"
         else forecast.require_pos_cov())
    ladder = (np.asarray(forecast.horizons_s, float) if horizons_s is None
              else np.asarray(horizons_s, float))
    idx = [forecast.at(float(h)) for h in ladder]

    out = []
    for k in idx:
        z = np.zeros(3)
        z[:2] = p0[:2] + forecast.disp_mean_m[k]
        z[2] = p0[2] if p0.size > 2 else 0.0
        R = np.zeros((3, 3))
        R[:2, :2] = C[k] * inflate
        R[2, 2] = float(vertical_sigma_m) ** 2
        out.append(StatePrior(
            t=t0 + float(forecast.horizons_s[k]), z=z, R=R, kind="position",
            gate_chi2=gate_chi2, apply=bool(apply),
            label=f"{label}|h={forecast.horizons_s[k]:g}s|{covariance_mode}"))
    return out


class CoastingPriorHook:
    """Option A, made runnable: forecast once at the dropout onset, then feed the
    filter that forecast's rungs as it coasts through the gap.

    Install it as `LooselyCoupledEKF.run(..., prior_hook=hook)`. On the first
    epoch at or after `t_onset_s` it calls `make_forecast(view)` with the
    filter's own posterior at that instant -- which is exactly what a deployed
    system would have, and exactly why the result is correlated with the state
    it will be used to correct. Each rung is then offered at its own epoch,
    once, in time order.

    The anchor is taken ONCE. Re-anchoring every epoch would be a different
    experiment (and a worse hazard: it closes the feedback loop at the filter's
    own rate), so it is not offered here as an option that could be selected by
    accident.

    `on_prior` is an optional observer called with each packet as it is offered,
    for scripts that want to record what the forecast claimed independently of
    what the filter did with it.
    """

    def __init__(self, *, t_onset_s: float,
                 make_forecast: Callable[[FilterView], Forecast],
                 covariance_mode: str,
                 t_end_s: Optional[float] = None,
                 gate_chi2: Optional[float] = None,
                 inflate: float = 1.0,
                 label: str = "coast",
                 apply: bool = True,
                 on_prior: Optional[Callable[[StatePrior], None]] = None):
        if covariance_mode not in COVARIANCE_MODES:
            raise ValueError(f"covariance_mode must be one of "
                             f"{sorted(COVARIANCE_MODES)}")
        self.t_onset_s = float(t_onset_s)
        self.t_end_s = t_end_s
        self.make_forecast = make_forecast
        self.covariance_mode = covariance_mode
        self.gate_chi2 = gate_chi2
        self.inflate = float(inflate)
        self.label = label
        self.apply = bool(apply)
        self.on_prior = on_prior
        # what actually happened, for the emitter to publish
        self.forecast: Optional[Forecast] = None
        self.anchor_t_s: Optional[float] = None
        self.anchor_pos_ned: Optional[np.ndarray] = None
        self.offered: list = []
        self._pending: list = []
        self._armed = True

    def __call__(self, view: FilterView):
        if self._armed and view.t >= self.t_onset_s:
            self._armed = False
            self.forecast = self.make_forecast(view)
            self.anchor_t_s = float(view.t)
            self.anchor_pos_ned = np.asarray(view.pos, float).copy()
            self._pending = forecast_priors(
                self.forecast, self.anchor_pos_ned,
                covariance_mode=self.covariance_mode, t_anchor_s=view.t,
                gate_chi2=self.gate_chi2, inflate=self.inflate, label=self.label,
                apply=self.apply)
            if self.t_end_s is not None:
                self._pending = [p for p in self._pending
                                 if p.t <= float(self.t_end_s)]
        if not self._pending or view.t < self._pending[0].t:
            return ()
        due, keep = [], []
        for p in self._pending:
            (due if p.t <= view.t else keep).append(p)
        self._pending = keep
        for p in due:
            self.offered.append(p)
            if self.on_prior is not None:
                self.on_prior(p)
        return due

    def summary(self) -> dict:
        """What this hook did, in cache-ready keys. Publishing the OFFERED count
        beside the filter's own applied/rejected counts is the point: the two
        differ by the gate, and a number that reports only one of them cannot be
        read."""
        return {
            "prior_wiring": "coasting prior at dropout onset (Option A)",
            "covariance_mode": self.covariance_mode,
            "covariance_mode_means": COVARIANCE_MODES[self.covariance_mode],
            "anchor_t_s": (float("nan") if self.anchor_t_s is None
                           else float(self.anchor_t_s)),
            "n_priors_offered": len(self.offered),
            "priors_are_applied": self.apply,
            "prior_epochs_s": np.array([p.t for p in self.offered], float),
            "inflate_variance_factor": self.inflate,
            "gate_chi2": (float("nan") if self.gate_chi2 is None
                          else float(self.gate_chi2)),
            "feedback_correlation_handled": False,
            "feedback_note": (
                "the forecast is conditioned on this filter's own posterior and "
                "is therefore correlated with the state it corrects; neither "
                "covariance mode removes that. Remedy pending Sable protocol "
                "item 4 and Kalman's ruling."),
        }


def dropout_fixes(fixes, t_start_s: float, t_end_s: float) -> list:
    """The fixes that survive a declared GNSS gap: everything outside
    `[t_start_s, t_end_s)`.

    A one-line helper, but it lives here so that every arm of the case study
    creates its gap the SAME way. Two arms that punch their dropout with two
    different comparison operators differ by one fix at the boundary, which is
    small, invisible and enough to move a tail statistic.
    """
    t0, t1 = float(t_start_s), float(t_end_s)
    return [f for f in fixes if not (t0 <= f.t < t1)]
