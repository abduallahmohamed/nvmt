"""THE horizon-indexed scorer (`sec:mp-contract`). One evaluator, one metric path.

Every number this chapter prints about how good a forecast is comes through
`score_horizons` and out of the `HorizonScores` it returns. That is a rule with
scar tissue behind it: this book has twice had two DRY copies of a scoring pass
drift apart on a warm mask, a percentile or a scenario length, and each time the
defect surfaced as two tables disagreeing about one recording. A second
implementation of the horizon error is a defect even if it is correct today.

The metric contract implemented here is Sable's protocol section 3
(`agent-system/briefs/2026-09-17-motion-prediction-protocol.md`). No metric
convention is invented: percentiles, Mahalanobis distance, NEES and NIS are
`sec:ot-metrics`'s and come from `sim.metrics`. What is genuinely new is the
HORIZON INDEX, and only that.

THE TWO DISPLACEMENT ERRORS
---------------------------
For a forecast issued at anchor `t_a`, with `d(h) = p(t_a + h) - p(t_a)` the
truth's own horizontal displacement over the horizon:

    FDE(h) = || d_hat(h) - d(h) ||_2                       final displacement
    ADE(h) = mean over rungs tau in (0, h] of FDE(tau)     average displacement

Both are DISPLACEMENT errors, so the anchor's own position error cancels out of
them and the number measures the predictor rather than the filter that fed it.
The absolute position error of a forecast is a different, larger quantity and it
is what the case study's track-level arms report; do not compare the two.

THE TRAP IN THE WORD "AVERAGE". The "A" in average displacement error is an
average WITHIN one forecast. The book's non-naive-metric rule applies ACROSS
forecasts. So every printed ADE is a PERCENTILE OF A PER-FORECAST AVERAGE, and
the two averages must never be conflated. `ade_basis` records which rungs the
inner average ran over, because a ladder-bound predictor and a densely evaluated
one do not compute the same inner average, and only the published basis can tell
them apart afterwards.

WHAT IS REPORTED BESIDE THE ERROR
---------------------------------
The calibration family, always, because accuracy and covariance fail
independently and the chapter's whole argument is that a filter can only consume
the second one:

    nsq(h)     = e^T Sigma^-1 e, 2 degrees of freedom
    NLL(h)     = 0.5 [ nsq + ln det(2 pi Sigma) ]
    coverage   per axis at 50 % and 90 %, and radial 2-dof at 50/90/95 %
    reliability observed against expected coverage over a level ladder

`overconfidence_factor(h) = mean(nsq(h)) / 2` is the horizon-indexed analogue of
Chapter 8's single scalar, and MP-R3 is explicit that Chapter 8's number may not
be reused here: layer (2)'s covariance is per-window, layer (3)'s is per-horizon.

Per the error-versus-sigma key rule, every pairing of an error with a sigma in
this module is either PER AXIS or a full Mahalanobis distance. Never a norm over
a norm: a collapsed ratio convicts and cannot acquit, and it understates exactly
when the error concentrates on the thin axis.

OVERLAP
-------
At a one-second stride with a five-second ladder, consecutive forecasts share up
to four seconds of future. Curves and percentiles come from the dense stride;
anything inferential comes from `nonoverlap_mask`. Both counts are published, so
a reader can always see which population a number came from.

WHAT A BEST-OF-N SCORE WOULD NOT SEE
------------------------------------
`min_over_k` is deliberately absent. The minimum-over-samples displacement score
the forecasting literature reports improves with sample COUNT alone and never
scores a covariance, so it cannot answer the question this chapter asks of a
predictor. `sec:mp-contract` says that in prose; this module says it by not
offering the function. Sable's protocol section 1.3 adds the structural reason:
this chapter emits no mixture, so there is no N to be best of.
"""
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np

from sim import metrics as MET

from .core import HORIZON_LADDER_S, NONOVERLAP_STRIDE_S, Forecast

# Below this truth speed at the anchor the platform is treated as standing, the
# same threshold the retrodictive battery uses, imported rather than retyped so
# the two chapters cannot disagree about what "still" means.
STILL_SPEED_MS = MET.STILL_SPEED_MS

# The level ladder the reliability curve is drawn on, matching the names Chapter
# 8 already publishes (`reliability_observed` / `reliability_expected`).
RELIABILITY_LEVELS = (0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99)

# Coverage levels reported as scalars, per axis and radially.
AXIS_COVERAGE_LEVELS = (0.5, 0.9)
RADIAL_COVERAGE_LEVELS = (0.5, 0.9, 0.95)


def horizon_tag(h: float) -> str:
    """`0.5 -> 'h0p5s'`, the horizon spelling protocol section 3.7 fixes for
    cache keys. One function, because a key spelled two ways is two keys."""
    return "h" + f"{float(h):.1f}".replace(".", "p") + "s"


def cache_key(arm: str, metric: str, h: float, stat: str) -> str:
    """`<arm>__<metric>_h<H>__<stat>`, protocol section 3.7, following
    `07_baselines`'s existing `Singer_tau0p5s__err_p50_m` style.

    A key's name must not state a conclusion: no `improvement`, `better`, `gain`
    or `wins`, because a directional word gets read instead of the value and
    survives a value that contradicts it."""
    banned = ("improvement", "better", "gain", "wins", "worse")
    for token in (arm, metric, stat):
        low = str(token).lower()
        for b in banned:
            if b in low:
                raise ValueError(f"cache key part {token!r} states a conclusion "
                                 f"({b!r}); name the quantity, not the verdict")
    return f"{arm}__{metric}_{horizon_tag(h)}__{stat}"


def _axis_z(level: float) -> float:
    from scipy.stats import norm
    return float(norm.ppf(0.5 * (1.0 + float(level))))


def _radial_chi2(level: float, dof: int = 2) -> float:
    from scipy.stats import chi2
    return float(chi2.ppf(float(level), dof))


@dataclass
class HorizonScores:
    """The authoritative per-anchor, per-horizon record. Every printed number is
    a reduction over these arrays, so they are the single source of truth for
    every table, caption and figure in `sec:mp-classical` and `sec:mp-case-study`.
    """
    model: str
    horizons_s: np.ndarray          # (H,)
    t_anchor_s: np.ndarray          # (m,)
    pred_disp_m: np.ndarray         # (m, H, dim)
    true_disp_m: np.ndarray         # (m, H, dim)
    fde_m: np.ndarray               # (m, H) final displacement error
    ade_m: np.ndarray               # (m, H) average displacement error
    pred_cov_m2: np.ndarray         # (m, H, dim, dim) the FULL reported covariance
    nsq: np.ndarray                 # (m, H) e^T Sigma^-1 e, dim dof
    nll: np.ndarray                 # (m, H) Gaussian negative log-likelihood
    true_speed_ms: np.ndarray       # (m,) truth speed at the anchor -- a LABEL
    state_source: str               # the predictor's information diet
    span_s: tuple                   # (first anchor, last scored epoch)
    ade_basis: str                  # what the inner average ran over
    dim: int = 2
    track: Optional[np.ndarray] = None
    notes: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return int(self.t_anchor_s.size)

    @property
    def stationary(self) -> np.ndarray:
        return self.true_speed_ms < STILL_SPEED_MS

    @property
    def pred_sigma_axis_m(self) -> np.ndarray:
        """(m, H, dim) per-axis 1-sigma, read off the diagonal of the reported
        covariance. Derived rather than stored, so it cannot drift from the
        matrix the scorer actually used."""
        return np.sqrt(np.diagonal(self.pred_cov_m2, axis1=-2, axis2=-1))

    def along_cross_nsq(self, k: int):
        """Per-anchor normalised squared error at rung `k`, SPLIT IN THE TRACK
        FRAME: `(along, cross)`, one degree of freedom each, so each has
        expectation 1 for a calibrated model.

        The along direction is the TRUTH's own displacement over the horizon,
        which is the same convention `sim.tracker.along_cross_track` uses for a
        trajectory. Anchors whose truth displacement is too short to define a
        direction are returned as NaN rather than pointed somewhere arbitrary.

        This is the decomposition MAESTRO RULING MP-R12 requires for the
        coordinated-turn rung, and it is the diagnostic a scalar `nsq` cannot
        give: an isotropic covariance can be badly wrong along the track and
        about right across it, and the scalar averages that into something
        merely mediocre.
        """
        d = self.true_disp_m[:, k]
        e = self.pred_disp_m[:, k] - d
        C = self.pred_cov_m2[:, k]
        n = np.linalg.norm(d, axis=-1)
        ok = n > 1e-6
        along = np.full(n.shape, np.nan)
        cross = np.full(n.shape, np.nan)
        u = np.zeros_like(d)
        u[ok] = d[ok] / n[ok, None]
        w = np.stack([-u[:, 1], u[:, 0]], axis=-1)      # the left normal
        for name, axis, out in (("along", u, along), ("cross", w, cross)):
            proj = np.einsum("ij,ij->i", e, axis)
            var = np.einsum("ij,ijk,ik->i", axis, C, axis)
            good = ok & (var > 0)
            out[good] = proj[good] ** 2 / var[good]
        return along, cross

    @property
    def pred_sigma_m(self) -> np.ndarray:
        """(m, H) a SCALAR uncertainty radius, `sqrt(mean of the axis
        variances)`. A table and plotting convenience with an explicit
        definition, never the thing a filter consumes and never the denominator
        of an error ratio: collapsing two axes to one number throws away the
        along/cross-track anisotropy that is the whole shape of a motion
        forecast."""
        return np.sqrt(np.mean(self.pred_sigma_axis_m ** 2, axis=-1))

    # -- population selection ------------------------------------------------
    def nonoverlap_mask(self, stride_s: float = NONOVERLAP_STRIDE_S
                        ) -> np.ndarray:
        """(m,) boolean selecting anchors at least `stride_s` apart, greedily
        from the first. Every p-value, sign test and confidence interval in this
        chapter runs on THIS population; every curve and percentile runs on the
        dense one. Publishing both counts is what lets a reader tell which."""
        t = np.asarray(self.t_anchor_s, float)
        keep = np.zeros(t.size, dtype=bool)
        last = -np.inf
        for i, ti in enumerate(t):
            if ti - last >= float(stride_s) - 1e-9:
                keep[i] = True
                last = ti
        return keep

    # -- reductions ----------------------------------------------------------
    def summary(self, k: int, metric: str = "fde") -> MET.Summary:
        return MET.summarize(getattr(self, f"{metric}_m")[:, k])

    def anees(self, k: int) -> float:
        """Mean normalised squared error at rung `k`. Named ANEES for continuity
        with `sim.metrics`; the protocol calls the per-forecast quantity `nsq`."""
        return float(MET.anees(self.nsq[:, k]))

    def overconfidence_factor(self, k: int) -> float:
        """`mean(nsq) / dof`. One means calibrated, larger means the reported
        covariance is too small by that factor in variance."""
        return self.anees(k) / float(self.dim)

    def consistency_bounds(self, alpha: float = 0.05, nonoverlap: bool = True):
        """The chi-square band the mean normalised squared error should sit in.

        Computed over the NON-OVERLAPPING population by default, because the
        band's width assumes independent samples and a dense sliding anchor
        supplies nothing of the kind. Even then it is an ORIENTATION rather than
        a hypothesis test: the reference is not exact truth in either corpus."""
        n = int(self.nonoverlap_mask().sum()) if nonoverlap else len(self)
        return MET.chi2_consistency_bounds(self.dim, max(1, n), alpha=alpha)

    def coverage_per_axis(self, k: int, level: float) -> np.ndarray:
        """(dim,) fraction of forecasts whose per-axis error falls inside the
        two-sided interval the reported per-axis sigma implies."""
        z = _axis_z(level)
        e = np.abs(self.pred_disp_m[:, k] - self.true_disp_m[:, k])
        return np.mean(e <= z * self.pred_sigma_axis_m[:, k], axis=0)

    def coverage_radial(self, k: int, level: float) -> float:
        """Fraction of forecasts inside the `level` Mahalanobis ellipse. The
        full-covariance statement, which the per-axis pair cannot make."""
        return float(np.mean(self.nsq[:, k] <= _radial_chi2(level, self.dim)))

    def reliability(self, k: int, levels: Sequence[float] = RELIABILITY_LEVELS):
        """Observed against expected radial coverage, the curve `sec:mm-uncertainty`
        already draws for Chapter 8, here once per horizon."""
        lv = np.asarray(levels, float)
        return lv, np.array([self.coverage_radial(k, l) for l in lv])

    def growth_exponents(self) -> dict:
        """Log-log slopes against horizon, protocol section 3.3: the exponent of
        the PREDICTED sigma and the exponent of the MEASURED P50 error.

        A constant-velocity roll-out's position sigma grows as `h^1.5` in the
        process-noise-dominated regime, so the predicted exponent has an analytic
        value to be checked against. If the predicted exponent matches and the
        measured one does not, that disagreement is the section's finding and it
        prints rather than being tuned away."""
        h = np.asarray(self.horizons_s, float)
        if h.size < 2:
            return {"cv_sigma_growth_exponent": float("nan"),
                    "measured_err_growth_exponent_p50": float("nan")}
        sig = np.mean(self.pred_sigma_m, axis=0)
        p50 = np.array([np.percentile(self.fde_m[:, k], 50) for k in range(h.size)])
        lh = np.log(h)

        def slope(y):
            y = np.asarray(y, float)
            ok = np.isfinite(y) & (y > 0)
            if ok.sum() < 2:
                return float("nan")
            return float(np.polyfit(lh[ok], np.log(y[ok]), 1)[0])

        return {"cv_sigma_growth_exponent": slope(sig),
                "measured_err_growth_exponent_p50": slope(p50)}

    def first_horizon_outside_band_s(self, alpha: float = 0.05) -> float:
        """The shortest rung at which the 2-dof consistency statistic leaves its
        nominal band, or NaN if it never does.

        This is the admissible form of "where does the model stop believing
        itself", and it replaces the tempting and BANNED comparison of a median
        error NORM against a scalar sigma. That comparison is decided by an
        unstated convention rather than by calibration: for a perfectly
        calibrated isotropic 2-D Gaussian the error norm is Rayleigh with median
        `sigma * sqrt(2 ln 2) = 1.177 sigma`, so "the median error exceeds its
        own one sigma" is TRUE at every horizon for an honest model, while the
        same median against `sqrt(trace P) = 1.414 sigma` is FALSE at every
        horizon. A number that correct and that misleading survives every
        arithmetic check, which is why `sec:ot-metrics`' Mahalanobis convention
        owns this question and a norm over a norm is refused everywhere in this
        module.

        Reported in the same units as the ladder, so a caption can say "past
        this many seconds the roll-out is no longer describing its own error".
        """
        lo, hi = self.consistency_bounds(alpha=alpha)
        h = np.asarray(self.horizons_s, float)
        for k in range(h.size):
            if not (lo <= self.anees(k) <= hi):
                return float(h[k])
        return float("nan")

    def first_horizon_below_nominal_coverage_s(self, level: float = 0.9,
                                               tol: float = 0.0) -> float:
        """The shortest rung whose RADIAL coverage falls below its nominal level,
        or NaN if none does (MP-R9).

        The plain-language form of the same question `first_horizon_outside_band_s`
        answers: "past this horizon the model's stated ellipse no longer contains
        the fraction of outcomes it claims". Coverage is the reading a caption can
        state without teaching a statistic, and it is still a FULL-COVARIANCE
        quantity, so it does not reopen the banned norm-over-a-sigma comparison.

        `tol` lets a caller allow a stated slack; the default demands the nominal
        level exactly, and the level is published beside the answer so no reader
        has to guess which one was used.
        """
        h = np.asarray(self.horizons_s, float)
        for k in range(h.size):
            if self.coverage_radial(k, level) < float(level) - float(tol):
                return float(h[k])
        return float("nan")

    def rows(self, metric: str = "fde") -> list:
        """One row per rung, in the order the chapter's table prints them."""
        out = []
        for k, h in enumerate(np.asarray(self.horizons_s, float)):
            s = self.summary(k, metric)
            out.append({
                "horizon_s": float(h), "n": int(s.n),
                "p50_m": s.p50, "mean_m": s.mean, "p90_m": s.p90,
                "p99_m": s.p99, "max_m": s.max,
                "sigma_mean_m": float(np.mean(self.pred_sigma_m[:, k])),
                "nsq_mean": self.anees(k),
                "overconfidence_factor": self.overconfidence_factor(k),
                "nll_p50": float(np.percentile(self.nll[:, k], 50)),
                "nll_mean": float(np.mean(self.nll[:, k])),
            })
        return out

    def as_dict(self, arm: Optional[str] = None,
                span: Optional[str] = None) -> dict:
        """Cache-ready arrays, the authoritative scalars, and the definitions a
        reader needs to know what each one means.

        The per-rung reductions are published here, in full precision, rather
        than left to be re-derived downstream from a decimated plotting series.
        That has bitten this book before: a caption and a figure disagreed
        because one of them re-computed a percentile over a subsample. A
        consumer quoting `<arm>__fde_h2p0s__p90_m` is quoting this scorer, not
        its own arithmetic.

        `span` is the TEXTUAL population string `sim.cache.require_span` demands
        under exactly that key. It is a parameter rather than something invented
        here because only the emitter knows which routes, which holdout level and
        which corpus went in. NOTE the numeric epoch range is published as
        `scored_epoch_range_s` and deliberately NOT as `span_s`: that key is the
        exact false-pass the span gate was tightened against in August, because a
        time range says nothing about which samples were included.
        """
        name = arm or self.model
        h = np.asarray(self.horizons_s, float)
        nonov = self.nonoverlap_mask()
        out = {
            "model": self.model, "arm": name,
            "horizons_s": h, "t_anchor_s": self.t_anchor_s,
            "fde_m": self.fde_m, "ade_m": self.ade_m,
            # SIGNED per-axis error, published because the independence inflation of
            # protocol section 4.3 needs it and a magnitude cannot supply it: a
            # magnitude is non-negative, so its mean is not a bias and its
            # autocorrelation is not the one that scales a variance.
            "err_per_axis_m": self.pred_disp_m - self.true_disp_m,
            "pred_sigma_axis_m": self.pred_sigma_axis_m,
            "pred_cov_m2": self.pred_cov_m2,
            "nsq": self.nsq, "nll": self.nll,
            "true_speed_ms": self.true_speed_ms,
            "n_forecasts_dense": len(self),
            "n_forecasts_nonoverlap": int(nonov.sum()),
            "nonoverlap_stride_s": float(NONOVERLAP_STRIDE_S),
            "nonoverlap_mask": nonov,
            "dim": int(self.dim),
            "state_source": self.state_source,
            "ade_basis": self.ade_basis,
            "scored_epoch_range_s": np.asarray(self.span_s, float),
            "still_speed_ms": float(STILL_SPEED_MS),
            "stationary_fraction": float(np.mean(self.stationary)),
            "definitions": {
                "error_basis": "horizontal displacement from the anchor "
                               "position, not absolute position: the forecaster "
                               "is not charged for the tracker's position error "
                               "at the anchor",
                "fde": "|| predicted displacement - true displacement ||_2 at "
                       "the horizon",
                "ade": "mean over " + self.ade_basis + " of the same quantity, "
                       "then a percentile ACROSS forecasts: the inner average is "
                       "within one forecast, the outer statistic is across them",
                "nsq": "e^T Sigma^-1 e with %d degrees of freedom" % self.dim,
                "nll": "0.5 [ nsq + ln det(2 pi Sigma) ], the 2-D Gaussian "
                       "negative log-likelihood; P50 and mean are both reported "
                       "because the mean is what the training loss optimises",
                "overconfidence_factor": "mean(nsq) / dof, horizon-indexed. NOT "
                                         "comparable with Chapter 8's scalar: "
                                         "that one is per observed window, this "
                                         "one is per horizon (MP-R3)",
                "coverage_per_axis": "fraction inside the two-sided per-axis "
                                     "interval at the stated level",
                "coverage_radial": "fraction inside the Mahalanobis ellipse at "
                                   "the stated level, %d dof" % self.dim,
                "nsq_along_1dof / nsq_cross_1dof": "the normalised squared error "
                    "split in the TRACK frame, 1 dof each so each has expectation "
                    "1. The along direction is the truth's own displacement over "
                    "the horizon. A scalar nsq averages an along/cross asymmetry "
                    "into something merely mediocre; this separates them",
                "sigma": "sqrt(mean of the axis variances); a table convenience, "
                         "never an error denominator",
                "n_forecasts_dense": "every anchor on the scoring stride; "
                                     "consecutive anchors share future",
                "n_forecasts_nonoverlap": "anchors at least h_max apart; every "
                                          "inference statistic uses THIS count",
                "err_per_axis_m": "SIGNED per-axis displacement error (predicted "
                    "minus reference), (n_anchors, n_horizons, dim), in the frame "
                    "the forecast was scored in. Signed and per axis because the "
                    "independence inflation factor multiplies per-axis variances "
                    "and a magnitude's autocorrelation does not correspond to them",
            },
            **({"span": str(span)} if span is not None else {}),
            "how_to_read": {
                "state_source": "the information diet at the anchor. Two arms "
                                "with different diets are not comparable, "
                                "whatever their numbers say.",
                "consistency_band": "an orientation, not a hypothesis test: the "
                                    "reference is not exact truth in either "
                                    "corpus, and anchors overlap.",
            },
        }
        for metric in ("fde", "ade"):
            rows = self.rows(metric)
            for k, hk in enumerate(h):
                for row_key, stat in (("p50_m", "p50_m"), ("mean_m", "mean_m"),
                                      ("p90_m", "p90_m"), ("p99_m", "p99_m"),
                                      ("max_m", "max_m"), ("n", "n")):
                    out[cache_key(name, metric, hk, stat)] = rows[k][row_key]
        for k, hk in enumerate(h):
            out[cache_key(name, "nsq", hk, "mean")] = self.anees(k)
            out[cache_key(name, "overconfidence_factor", hk, "value")] = \
                self.overconfidence_factor(k)
            out[cache_key(name, "nll", hk, "p50")] = float(
                np.percentile(self.nll[:, k], 50))
            out[cache_key(name, "nll", hk, "mean")] = float(np.mean(self.nll[:, k]))
            out[cache_key(name, "sigma_mean", hk, "m")] = float(
                np.mean(self.pred_sigma_m[:, k]))
            for lv in AXIS_COVERAGE_LEVELS:
                cov = self.coverage_per_axis(k, lv)
                out[cache_key(name, "coverage_per_axis",
                              hk, f"at{int(lv * 100)}")] = cov
            for lv in RADIAL_COVERAGE_LEVELS:
                out[cache_key(name, f"coverage_radial_{self.dim}dof",
                              hk, f"at{int(lv * 100)}")] = \
                    self.coverage_radial(k, lv)
            along, cross = self.along_cross_nsq(k)
            out[cache_key(name, "nsq_along_1dof", hk, "mean")] = float(
                np.nanmean(along))
            out[cache_key(name, "nsq_cross_1dof", hk, "mean")] = float(
                np.nanmean(cross))
            lv, obs = self.reliability(k)
            out[cache_key(name, "reliability_expected", hk, "curve")] = lv
            out[cache_key(name, "reliability_observed", hk, "curve")] = obs
        out.update({f"{name}__{k}": v for k, v in self.growth_exponents().items()})
        lo, hi = self.consistency_bounds()
        out[f"{name}__first_horizon_outside_nsq_band_s"] = \
            self.first_horizon_outside_band_s()
        out[f"{name}__nsq_band_lo"] = lo
        out[f"{name}__nsq_band_hi"] = hi
        for lv in RADIAL_COVERAGE_LEVELS:
            out[f"{name}__first_horizon_below_coverage_at{int(lv * 100)}_s"] = \
                self.first_horizon_below_nominal_coverage_s(lv)
        out["definitions"]["first_horizon_below_coverage_atNN_s"] = (
            "the shortest rung whose radial (full-covariance) coverage falls "
            "below the nominal NN per cent, NaN if none does. MP-R9's replacement "
            "for the retired `err_p50_exceeds_sigma`, which compared a 2-D error "
            "NORM against a scalar sigma and is banned by CH8-R3")
        out["definitions"]["first_horizon_outside_nsq_band_s"] = (
            "the shortest rung whose mean normalised squared error leaves the "
            "chi-square band, NaN if none does. The admissible form of the "
            "calibration-crossing question: a median error NORM against a scalar "
            "sigma is decided by an unstated convention (Rayleigh median is "
            "1.177 sigma, sqrt(trace) is 1.414 sigma) rather than by calibration, "
            "and is refused")
        if self.track is not None:
            out["track"] = self.track
        out.update({f"note_{k}": v for k, v in self.notes.items()})
        return out


def _interp_pos(t, pos, t_at):
    """Linear interpolation of a (n, dim) trajectory onto arbitrary epochs."""
    t_at = np.atleast_1d(np.asarray(t_at, float))
    return np.stack([np.interp(t_at, t, pos[:, c]) for c in range(pos.shape[1])],
                    axis=-1)


def score_horizons(t_s, pos_truth_m, forecaster: Callable[[float], Forecast], *,
                   horizons_s: Sequence[float] = HORIZON_LADDER_S,
                   stride_s: float = 1.0,
                   anchors_s=None,
                   model_name: str = "model",
                   dim: int = 2,
                   t_first_s: Optional[float] = None,
                   t_last_s: Optional[float] = None,
                   speed_lookback_s: float = 1.0,
                   track_label: Optional[str] = None,
                   min_anchors: int = 1,
                   notes: Optional[dict] = None) -> HorizonScores:
    """Slide an anchor along a truth track, ask `forecaster` for a `Forecast` at
    each anchor, and score every rung of the ladder against the truth.

    `forecaster` is `(t_anchor_s) -> Forecast`; build one with
    `prediction.core.classical_forecaster` or `prediction.head.head_forecaster`.
    Its ladder must MATCH `horizons_s` exactly -- a predictor quietly answering a
    different ladder is the kind of mismatch that produces a beautiful, wrong
    table, so it raises rather than resamples.

    `anchors_s` overrides the uniform `stride_s` grid with an explicit list, and
    a windowed predictor NEEDS it. `make_windows` snaps window starts to actual
    inertial samples, so on a nominal 50 Hz stream that is really 50.3 Hz the
    starts are not exactly one second apart and a uniform `arange` walks off the
    grid after the first anchor. Pass `windows.t_start_s + window_s`. The
    alternative -- letting the predictor answer from the nearest window -- would
    make it look better or worse than it is, depending on which way the platform
    turned.

    Anchors stop early enough that the longest horizon still lands inside the
    truth, so no rung is ever scored against an extrapolated reference. The last
    SCORED epoch, not the last anchor, is what `span_s` reports, because that is
    the span the numbers actually cover.

    The inner average of ADE runs over the rungs of THIS ladder. An emitter that
    wants a reference-dense ADE passes a dense ladder and reads the rungs it
    wants to report; either way `ade_basis` says which was done.
    """
    t = np.asarray(t_s, float).ravel()
    pos = np.asarray(pos_truth_m, float)
    if pos.ndim != 2 or pos.shape[0] != t.size:
        raise ValueError("pos_truth_m must be (n, dim) on the same epochs as t_s")
    pos = pos[:, :dim]
    h = np.asarray(horizons_s, float)
    if np.any(np.diff(h) <= 0) or np.any(h <= 0):
        raise ValueError("horizons_s must be strictly increasing and positive")
    if stride_s <= 0:
        raise ValueError("stride_s must be positive")

    lo = float(t[0] if t_first_s is None else max(t[0], t_first_s))
    hi_limit = float(t[-1] if t_last_s is None else min(t[-1], t_last_s))
    hi = hi_limit - float(h[-1])
    if hi < lo:
        raise ValueError(f"the track is shorter than the longest horizon "
                         f"({h[-1]} s): no anchor can be scored")
    if anchors_s is None:
        anchors = np.arange(lo, hi + 1e-9, float(stride_s))
    else:
        a = np.sort(np.asarray(anchors_s, float).ravel())
        anchors = a[(a >= lo - 1e-9) & (a <= hi + 1e-9)]
        if anchors.size == 0:
            raise ValueError(
                f"none of the {a.size} supplied anchors fits: they must lie in "
                f"[{lo:.3f}, {hi:.3f}] s so the {h[-1]} s horizon lands inside "
                "the reference")
    if anchors.size < min_anchors:
        raise ValueError(f"{anchors.size} anchors is fewer than the required "
                         f"{min_anchors}")

    m, H = anchors.size, h.size
    pred = np.zeros((m, H, dim))
    truth = np.zeros((m, H, dim))
    cov = np.zeros((m, H, dim, dim))
    nsq = np.zeros((m, H))
    nll = np.zeros((m, H))
    speed = np.zeros(m)
    state_source = None
    log2pi = dim * np.log(2.0 * np.pi)

    for i, t0 in enumerate(anchors):
        fc = forecaster(float(t0))
        if fc.dim != dim:
            raise ValueError(f"forecaster reports dim={fc.dim}, scoring dim={dim}")
        fh = np.asarray(fc.horizons_s, float)
        if fh.shape != h.shape or not np.allclose(fh, h, rtol=0, atol=1e-9):
            raise ValueError("the forecaster answered a different horizon ladder "
                             f"({fh.tolist()}) than the one being scored "
                             f"({h.tolist()})")
        if state_source is None:
            state_source = fc.state_source
        elif state_source != fc.state_source:
            raise ValueError("the information diet changed mid-pass: "
                             f"{state_source!r} then {fc.state_source!r}")
        p0 = _interp_pos(t, pos, t0)[0]
        d_true = _interp_pos(t, pos, t0 + h) - p0
        e = fc.disp_mean_m - d_true
        pred[i], truth[i] = fc.disp_mean_m, d_true
        cov[i] = fc.disp_cov_m2
        nsq[i] = MET.nees(e, fc.disp_cov_m2)
        sign, logdet = np.linalg.slogdet(fc.disp_cov_m2)
        if np.any(sign <= 0):
            raise ValueError(f"a forecast covariance is not positive definite at "
                             f"anchor {t0}: a filter handed this does not fail "
                             "loudly, it fails later")
        nll[i] = 0.5 * (nsq[i] + logdet + log2pi)
        t_back = max(float(t[0]), t0 - speed_lookback_s)
        span = t0 - t_back
        speed[i] = (0.0 if span <= 0 else
                    float(np.linalg.norm(p0 - _interp_pos(t, pos, t_back)[0]) / span))

    fde = np.linalg.norm(pred - truth, axis=-1)
    # ADE: the running mean of FDE over the rungs at or below each horizon. The
    # inner average is within one forecast; the statistic across forecasts comes
    # later and separately.
    ade = np.cumsum(fde, axis=1) / np.arange(1, H + 1)[None, :]
    return HorizonScores(
        model=model_name, horizons_s=h, t_anchor_s=anchors, pred_disp_m=pred,
        true_disp_m=truth, fde_m=fde, ade_m=ade, pred_cov_m2=cov,
        nsq=nsq, nll=nll, true_speed_ms=speed,
        state_source=state_source or "unstated",
        span_s=(float(anchors[0]), float(anchors[-1] + h[-1])),
        ade_basis=f"ladder rungs in (0, h]: {h.tolist()} s", dim=dim,
        track=(None if track_label is None else np.array([track_label] * m)),
        notes=dict(notes or {}))


def horizon_table_text(scores: HorizonScores, title: Optional[str] = None,
                       metric: str = "fde") -> str:
    """The stdout table every emitter prints. Carries the information diet in its
    header, because a row of accuracies without the diet that produced them is
    not a result."""
    lines = [title or f"{scores.model} -- horizon-indexed {metric.upper()}"]
    lines.append(f"  diet: {scores.state_source}")
    lines.append(f"  anchors: {len(scores)} dense / "
                 f"{int(scores.nonoverlap_mask().sum())} non-overlapping   "
                 f"span: {scores.span_s[0]:.3f} to {scores.span_s[1]:.3f} s   "
                 f"still: {100 * np.mean(scores.stationary):.1f}%")
    lines.append(f"  {'h (s)':>7} {'P50':>8} {'mean':>8} {'P90':>8} {'P99':>8} "
                 f"{'max':>8} {'sigma':>8} {'nsq':>8} {'ovconf':>8}")
    for r in scores.rows(metric):
        lines.append(f"  {r['horizon_s']:7.2f} {r['p50_m']:8.3f} {r['mean_m']:8.3f} "
                     f"{r['p90_m']:8.3f} {r['p99_m']:8.3f} {r['max_m']:8.3f} "
                     f"{r['sigma_mean_m']:8.3f} {r['nsq_mean']:8.3f} "
                     f"{r['overconfidence_factor']:8.3f}")
    lo, hi = scores.consistency_bounds()
    g = scores.growth_exponents()
    lines.append(f"  mean-nsq orientation band for {scores.dim} dof over the "
                 f"non-overlapping population: [{lo:.3f}, {hi:.3f}]")
    lines.append(f"  growth exponents: predicted sigma "
                 f"{g['cv_sigma_growth_exponent']:.3f}, measured P50 "
                 f"{g['measured_err_growth_exponent_p50']:.3f}")
    return "\n".join(lines)
