"""ONE dropout experiment, called by two emitters (`09p_case_study`, `09p_doublecount`).

`sec:mm-case-study` established the shape: mask every satellite fix over a window of a
real record, let the filter coast, and score the horizontal error against an
independent reference under an alignment fixed on the FULL-FIX run so a re-alignment
cannot absorb the outage drift. This module is that experiment with one addition --
the filter may be offered a forecast at the same port -- and it is written once,
because two emitters computing a gap error two ways is the duplicate-writer defect
this book has already paid for.

THE ALIGNMENT IS FIXED ON THE FULL-FIX RUN AND REUSED BY EVERY ARM
------------------------------------------------------------------
`07_case_study` does exactly this and the discipline is Chapter 6's. Re-aligning each
arm to its own trajectory would let a rigid transform absorb the drift the experiment
exists to measure, and it would do so silently, because every arm would still look
internally consistent.

⚠ THIS IS A SECOND IMPLEMENTATION OF CHAPTER 8'S EVALUATOR, ON PURPOSE.
MP-R8 item 4 approved lifting the closure out of `07_case_study.py` under a
byte-identity test. Lifting it in place would edit a script whose own provenance
sidecar hashes it, and Chapter 8's caches are never re-emitted by this wave, so the
protocol's stated fallback is taken instead: a second implementation plus a
cross-check test that the two agree. `tests/test_prediction.py` runs that
cross-check against the COMMITTED `07_case_study.npz` at the shared placement, which
is the protocol's own requirement that the `baseline` arm reproduce
`tracker_alone_inertial_coast`. A redundant publication of one cheap quantity is a
deliberate cross-check; it is how the reversed-anisotropy defect was caught.

THE ARMS (protocol section 3.5, MP-R10 B4; tokens are binding everywhere)
-------------------------------------------------------------------------
    baseline   no forecast; the filter as built, coasting the gap
    cv         constant-velocity roll-out as the coasting prior
    classical  the validation-selected best classical rung as the prior
    gate       the forecast used ONLY as a gating and association prior
    pseudo     the forecast as a pseudo-measurement, covariance inflated per 4.3
    naive      the SAME means, RAW per-epoch-independent covariance
    selfcond   same port, same gate, same R schedule as `pseudo`, with the head's
               output replaced by a roll-out of the filter's OWN posterior

THE TWO CONTRAST PAIRS ARE DIFFERENT EXPERIMENTS AND MUST NOT BE READ AS EACH OTHER.
`pseudo` against `selfcond` varies CONDITIONING only and is the only pair in this book
that can support a self-confirmation claim. `pseudo` against `naive` holds the MEANS
identical and varies the R schedule, so it measures the cost of assuming independence
across a correlated horizon and says nothing about conditioning.

ONE ANCHOR, THE RATIFIED LADDER, EVERY ARM
------------------------------------------
The forecast is taken ONCE at gap onset (protocol section 4: "forecast once at the
dropout onset, then feed the filter that forecast's rungs as it coasts through the
gap") and every arm offers packets at the SAME epochs, the rungs of
`core.HORIZON_LADDER_S` that fall inside the gap. Classical rungs could answer a dense
ladder and the head cannot -- it answers exactly four rungs -- so giving the classical
arms a denser schedule would make the contrast about the schedule rather than about
the mean and the covariance. The consequence is stated rather than hidden: on a
pedestrian gap of 60 s a 5 s ladder acts only in the first 5 s, and whatever the arms
then do to the error at gap end they do through the state they leave behind at 5 s.
"""
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np

from sim import metrics as MET
from sim.tracker import align_trajectory_2d

from . import core as C
from . import corpora as CO
from .integration import CoastingPriorHook, dropout_fixes, forecast_priors
from .tracker_ext import FilterView

# The roster, in the order the chapter prints it. Binding tokens (MP-R10 B4).
ARMS = ("baseline", "cv", "classical", "gate", "pseudo", "naive", "selfcond")

# Arms that offer a prior at all, and how each one is wired.
#   mean_source     where the displacement mean comes from
#   covariance_mode how the absolute position covariance is sized
#   inflate         'measured' takes the section 4.3 factor, 1.0 takes none
#   apply           False = gating only, tested and then discarded
WIRING = {
    "baseline":  None,
    "cv":        dict(mean_source="self_cv", covariance_mode="absolute",
                      inflate="none", apply=True),
    "classical": dict(mean_source="self_classical", covariance_mode="absolute",
                      inflate="none", apply=True),
    "gate":      dict(mean_source="head", covariance_mode="absolute",
                      inflate="measured", apply=False),
    "pseudo":    dict(mean_source="head", covariance_mode="absolute",
                      inflate="measured", apply=True),
    "naive":     dict(mean_source="head", covariance_mode="absolute",
                      inflate="none", apply=True),
    "selfcond":  dict(mean_source="self_cv", covariance_mode="absolute",
                      inflate="measured", apply=True),
}

# THE ROSTER IS A 2x2 PLUS TWO, AND SAYING SO IS CHEAPER THAN LETTING SOMEBODY
# DISCOVER IT. Four of the seven arms are one factorial design: the MEAN is either a
# roll-out of the filter's own posterior or the head's output, and the R SCHEDULE is
# either raw per-epoch-independent or inflated by the measured long-run factor.
#
#                    raw R            inflated R
#   self  mean       cv               selfcond
#   head  mean       naive            pseudo
#
# So `pseudo` vs `selfcond` reads DOWN a column (conditioning, R held fixed) and
# `pseudo` vs `naive` reads ACROSS a row (independence, mean held fixed). `cv` is
# `selfcond` without the inflation and that is an IDENTITY of the design, published
# here rather than left to be rediscovered as a coincidence. `classical` swaps the
# roll-out model for the validation-selected best rung; `gate` is `pseudo` with every
# packet discarded after the gate test.
ARM_DESIGN = {
    "factors": {"mean": ["self", "head"], "r_schedule": ["raw", "inflated"]},
    "cells": {"self+raw": "cv", "self+inflated": "selfcond",
              "head+raw": "naive", "head+inflated": "pseudo"},
    "outside_the_grid": {
        "baseline": "no prior at all",
        "classical": "self mean from the validation-selected best rung, raw R",
        "gate": "head mean, inflated R, every packet DISCARDED after the gate test"},
}

ARM_DENOTES = {
    "WHAT AN ARM IS IN THIS CACHE":
        "a FILTER RUN fed by a forecaster, scored by POSITION error over a gap. In "
        "09p_horizon the same tokens (cv, classical, the head) denote a FORECASTER "
        "scored by DISPLACEMENT error over a horizon. No printed line, table or "
        "caption may place a number from one beside a number from the other under "
        "the same token without naming which cache each came from.",
    "baseline": "no forecast at all; the filter as built, coasting the gap on its "
                "process model. Reproduces 07_case_study's "
                "tracker_alone_inertial_coast at the shared placement, and that "
                "cross-check is a test.",
    "cv": "a constant-velocity roll-out of the filter's OWN posterior at gap onset, "
          "offered as the coasting prior with its own roll-out covariance and NO "
          "inflation. Identical in mean to selfcond; see ARM_DESIGN.",
    "classical": "the validation-selected best classical rung rolled out from the "
                 "same posterior, same wiring as cv.",
    "gate": "the forecast used ONLY as a gating and association prior: each packet is "
            "tested against the gate and then DISCARDED. Its trajectory is therefore "
            "IDENTICAL to baseline BY CONSTRUCTION, which is the point -- it changes "
            "what is accepted without changing what is believed, and its value is "
            "the acceptance statistics. The stronger form, replacing the satellite "
            "gate centre with the forecast, is Option B and MP-R4.5 ruled it prose "
            "plus literature, not built.",
    "pseudo": "the forecast as a pseudo-measurement at the same port, absolute "
              "position covariance, inflated by the MEASURED long-run factor of "
              "protocol section 4.3. The head reports only a DISPLACEMENT "
              "covariance, so the absolute one is assembled as Var(anchor) + "
              "Var(disp) with the CROSS BLOCK SET TO ZERO -- an approximation that "
              "UNDERSTATES the feedback hazard rather than inventing one, and it is "
              "recorded here because it is the only place in this cache where a "
              "covariance is assembled rather than propagated.",
    "naive": "the SAME means as pseudo with NO inflation: the per-epoch-independent "
             "R schedule. The deliberately losing arm, tuned honestly, kept in print.",
    "selfcond": "the CONDITIONING WITNESS (MP-R10 B4): same port, same gate, same R "
                "schedule as pseudo, with the head's output replaced by a roll-out "
                "of the filter's OWN posterior.",
}

CONTRAST_PAIRS = {
    "conditioning": ["pseudo", "selfcond"],
    "conditioning_note":
        "port, gate, R schedule, tuning and diet identical; the ONLY difference is "
        "where the mean came from, a head that saw inertial data against a roll-out "
        "of the filter's own posterior. The only pair in this book that isolates "
        "conditioning, so the only pair that can support a self-confirmation claim.",
    "independence": ["pseudo", "naive"],
    "independence_note":
        "the means are the SAME; the R schedule differs. It measures what assuming "
        "independence across a correlated horizon costs, and says nothing about "
        "conditioning. A sentence that uses one pair to make the other's claim is "
        "the defect the selfcond arm was added to prevent.",
}


# --------------------------------------------------------------------------
# the evaluator
# --------------------------------------------------------------------------

@dataclass
class Alignment:
    """The rigid 2-D transform from filter output to reference frame, fitted ONCE on
    the full-fix run and reused by every arm."""
    A: np.ndarray
    truth_t_s: np.ndarray
    truth_xy_m: np.ndarray

    def track_of(self, res) -> np.ndarray:
        est = np.stack([np.interp(self.truth_t_s, res.t, res.pos[:, 0]),
                        np.interp(self.truth_t_s, res.t, res.pos[:, 1])], axis=1)
        return np.c_[est, np.ones(len(est))] @ self.A

    def errors(self, res, a: float, b: float) -> np.ndarray:
        e = np.linalg.norm(self.track_of(res) - self.truth_xy_m, axis=1)
        return e[(self.truth_t_s >= a) & (self.truth_t_s <= b)]


def fit_alignment(res_full, record) -> Alignment:
    tt = np.asarray(record.truth_t_s, float)
    xy = np.asarray(record.truth_pos_m, float)[:, :2]
    est = np.stack([np.interp(tt, res_full.t, res_full.pos[:, 0]),
                    np.interp(tt, res_full.t, res_full.pos[:, 1])], axis=1)
    aligned = align_trajectory_2d(est, xy)
    A = np.linalg.lstsq(np.c_[est, np.ones(len(est))], aligned, rcond=None)[0]
    return Alignment(A=A, truth_t_s=tt, truth_xy_m=xy)


# --------------------------------------------------------------------------
# the hooks
# --------------------------------------------------------------------------

def _forecast_at_onset(kind, *, tuned, head_forecaster, ladder, gap_s):
    """`(FilterView) -> Forecast` for one arm's mean source.

    Every self-conditioned mean is built INSIDE the hook from the view, which is the
    whole point: it is a roll-out of the filter's own posterior at that instant, not
    of anything that saw inertial data, and it is therefore correlated with the state
    it is about to correct. That correlation is the hazard `sec:mp-prior` describes,
    and this is where it enters.
    """
    rungs = tuple(h for h in ladder if h <= gap_s + 1e-9)
    if not rungs:
        raise ValueError(f"no ladder rung fits inside a {gap_s} s gap")

    if kind in ("self_cv", "self_classical"):
        rung = "cv" if kind == "self_cv" else tuned["classical_rung"]
        kw = dict(tuned[rung])

        def make(view):
            # the filter's OWN posterior: its velocity, its velocity covariance, its
            # position covariance and the cross block between them.
            v = np.asarray(view.vel, float)[:2]
            P = np.asarray(view.P, float)
            P_pva = np.zeros((6, 6))
            P_pva[:2, :2] = P[0:2, 0:2]
            P_pva[2:4, 2:4] = P[3:5, 3:5]
            P_pva[:2, 2:4] = P[0:2, 3:5]
            P_pva[2:4, :2] = P[3:5, 0:2]

            def one(_t, dim):
                return v, np.zeros(dim), P_pva
            one.label = ("roll-out of the FILTER'S OWN POSTERIOR at gap onset: "
                         "velocity, velocity covariance, position covariance and "
                         "the cross block, with no inertial window read")
            g = C.classical_forecaster(rung, anchor=one, horizons_s=rungs, dim=2,
                                       model_kwargs=kw)
            return g(float(view.t))
        return make, rungs

    if kind == "head":
        def make(view):
            fc = head_forecaster(float(view.t))
            idx = [fc.at(float(h)) for h in rungs]
            disp_cov = fc.disp_cov_m2[idx]
            # THE HEAD REPORTS A DISPLACEMENT COVARIANCE AND NOTHING ELSE, so the
            # ABSOLUTE position covariance the port wants has to be assembled here:
            #     Var(pos) = Var(anchor) + Var(disp) + 2 Cov(anchor, disp)
            # The anchor block is the FILTER'S OWN horizontal position covariance,
            # which is the honest thing to add and is what stops the prior being
            # accepted tighter than its source declares. THE CROSS BLOCK IS SET TO
            # ZERO and that is an APPROXIMATION, not a fact: the head read a window
            # anchored on the filter's own frame, so its displacement error is not
            # independent of the filter's position error, and setting that
            # correlation to zero UNDERSTATES the hazard sec:mp-prior describes.
            # The classical arms do not need this assembly: their roll-out carries
            # the anchor covariance through and publishes the cross block for real.
            P_pos = np.asarray(view.P, float)[0:2, 0:2]
            pos_cov = disp_cov + P_pos[None, :, :]
            return C.Forecast(
                t_anchor_s=fc.t_anchor_s, horizons_s=np.asarray(rungs, float),
                disp_mean_m=fc.disp_mean_m[idx], disp_cov_m2=disp_cov,
                dim=fc.dim, source=fc.source, state_source=fc.state_source,
                pos_cov_m2=pos_cov,
                disp_anchor_cross_m2=np.zeros_like(disp_cov),
                anchor_pos_m=np.asarray(view.pos, float)[:2].copy())
        return make, rungs

    raise ValueError(f"unknown mean source {kind!r}")


@dataclass
class ArmRun:
    arm: str
    res: object
    hook: Optional[CoastingPriorHook]
    gap_s: tuple
    rungs: tuple
    fixes_masked: int
    extra: dict = field(default_factory=dict)


def run_arm(record, cfg, *, arm: str, t_start_s: float, gap_s: float,
            tuned: Optional[dict] = None, head_forecaster=None,
            inflate_factor: float = 1.0,
            ladder: Sequence[float] = C.HORIZON_LADDER_S) -> ArmRun:
    """One arm of the dropout experiment on one record."""
    if arm not in WIRING:
        raise KeyError(f"{arm!r} is not in the ratified roster {ARMS}")
    t_end_s = float(t_start_s) + float(gap_s)
    kept = dropout_fixes(record.fixes, t_start_s, t_end_s)
    masked = len(record.fixes) - len(kept)
    wiring = WIRING[arm]
    if wiring is None:
        res = CO.run_tracker(record, cfg, fixes=kept)
        return ArmRun(arm=arm, res=res, hook=None,
                      gap_s=(float(t_start_s), t_end_s), rungs=(),
                      fixes_masked=masked)
    if wiring["mean_source"] == "head" and head_forecaster is None:
        raise ValueError(f"arm {arm} needs a head forecaster")
    make, rungs = _forecast_at_onset(
        wiring["mean_source"], tuned=dict(tuned or {}),
        head_forecaster=head_forecaster, ladder=tuple(ladder), gap_s=float(gap_s))
    hook = CoastingPriorHook(
        t_onset_s=float(t_start_s), make_forecast=make,
        covariance_mode=wiring["covariance_mode"], t_end_s=t_end_s,
        gate_chi2=float(cfg["gate_chi2"]),
        inflate=(float(inflate_factor) if wiring["inflate"] == "measured" else 1.0),
        label=arm, apply=bool(wiring["apply"]))
    res = CO.run_tracker(record, cfg, fixes=kept, prior_hook=hook)
    return ArmRun(arm=arm, res=res, hook=hook, gap_s=(float(t_start_s), t_end_s),
                  rungs=rungs, fixes_masked=masked)


# --------------------------------------------------------------------------
# the statistics every arm publishes
# --------------------------------------------------------------------------

def reacquisition(run: ArmRun, *, window_s: float = 30.0) -> dict:
    """What the first fixes after the gap saw.

    This is the decisive statistic of the feedback hazard: if a prior manufactured
    confidence, `P` shrank while the error grew, so the first fix after the gap
    arrives with a large innovation and may be GATED OUT -- the filter rejects the
    truth because it is sure.
    """
    t_end = run.gap_s[1]
    ft = np.asarray(run.res.fix_t, float)
    nis = np.asarray(run.res.nis, float)
    rej = np.asarray(run.res.fix_rejected, bool)
    sel = (ft >= t_end) & (ft <= t_end + float(window_s))
    if not sel.any():
        return {"reacq_first_fix_nis": float("nan"), "reacq_gated_count": 0,
                "reacq_n_fixes": 0, "reacq_window_s": float(window_s)}
    idx = np.flatnonzero(sel)
    return {"reacq_first_fix_nis": float(nis[idx[0]]),
            "reacq_gated_count": int(rej[idx].sum()),
            "reacq_n_fixes": int(idx.size),
            "reacq_window_s": float(window_s)}


def consistency(run: ArmRun, align: Alignment) -> dict:
    """The truth-free family plus the reported-sigma/error pair.

    `nsq` is a genuine 2-degree-of-freedom Mahalanobis quantity: the horizontal error
    against the filter's own horizontal position covariance. It needs a REFERENCE, not
    exact truth, and it is reported as a self-consistency statement about the filter's
    own covariance -- NOT as a NEES, which neither corpus can support.
    """
    t0, t1 = run.gap_s
    res = run.res
    tt = align.truth_t_s
    xy = align.track_of(res)
    err_xy = xy - align.truth_xy_m
    var_n = np.interp(tt, res.t, np.asarray(res.P_diag, float)[:, 0])
    var_e = np.interp(tt, res.t, np.asarray(res.P_diag, float)[:, 1])
    nsq = err_xy[:, 0] ** 2 / np.maximum(var_n, 1e-12) \
        + err_xy[:, 1] ** 2 / np.maximum(var_e, 1e-12)
    sigma = np.sqrt(0.5 * (var_n + var_e))
    inside = nsq <= 4.605170185988092          # chi2(2).ppf(0.90)
    gap = (tt >= t0) & (tt <= t1)
    end = np.argmin(np.abs(tt - t1))
    nis = np.asarray(res.nis, float)
    rej = np.asarray(res.fix_rejected, bool)
    pr_d2 = np.asarray(getattr(res, "prior_d2", np.zeros(0)), float)
    n_offered = int(getattr(res, "prior_applied", 0)
                    + getattr(res, "prior_rejected", 0)
                    + getattr(res, "prior_gated_only", 0))
    out = {
        "nsq__p50": float(np.percentile(nsq[gap], 50)) if gap.any() else float("nan"),
        "nsq__mean": float(np.mean(nsq[gap])) if gap.any() else float("nan"),
        "coverage_radial_2dof__at90": (float(np.mean(inside[gap])) if gap.any()
                                       else float("nan")),
        "reported_sigma__p50_m": (float(np.percentile(sigma[gap], 50)) if gap.any()
                                  else float("nan")),
        "sigma_at_gap_end_m": float(sigma[end]),
        "err_at_gap_end_m": float(np.linalg.norm(err_xy[end])),
        "nis__p50": float(np.percentile(nis, 50)) if nis.size else float("nan"),
        "nis__mean": float(np.mean(nis)) if nis.size else float("nan"),
        "fix_gate_reject__frac": float(np.mean(rej)) if rej.size else float("nan"),
        "prior_d2__p50": float(np.percentile(pr_d2, 50)) if pr_d2.size else float("nan"),
        "n_priors_offered": n_offered,
        "n_priors_applied": int(getattr(res, "prior_applied", 0)),
        "n_priors_gated_only": int(getattr(res, "prior_gated_only", 0)),
        "gate_reject__frac": (float(getattr(res, "prior_rejected", 0) / n_offered)
                              if n_offered else 0.0),
    }
    out["sigma_over_err_at_gap_end"] = (out["sigma_at_gap_end_m"]
                                        / max(out["err_at_gap_end_m"], 1e-9))
    return out


def error_summaries(run: ArmRun, align: Alignment) -> dict:
    """Gap-window and whole-record horizontal error, through ONE evaluator."""
    t0, t1 = run.gap_s
    gap = MET.summarize(align.errors(run.res, t0, t1))
    whole = MET.summarize(align.errors(run.res, align.truth_t_s[0],
                                       align.truth_t_s[-1]))
    return {
        "dropout_pos_err__p50_m": gap.p50, "dropout_pos_err__mean_m": gap.mean,
        "dropout_pos_err__p90_m": gap.p90, "dropout_pos_err__max_m": gap.max,
        "dropout_pos_err__n": int(gap.n),
        "record_pos_err__p50_m": whole.p50, "record_pos_err__mean_m": whole.mean,
        "record_pos_err__p90_m": whole.p90, "record_pos_err__max_m": whole.max,
        "record_pos_err__n": int(whole.n),
    }


def placement_grid(record, *, gap_s: float, step_s: float, start_offset_s: float,
                   end_margin_s: float) -> list:
    """Gap start epochs computed PER RECORD from the overlap of inertial data, fixes
    and reference -- never hardcoded.

    The ULISS foot reference starts at 44.4, 40.9, 39.6, 39.6 and -4.9 s on the five
    routes, so a fixed grid would silently score one route outside its own truth.
    """
    lo, hi = record.overlap_s()
    first = lo + float(start_offset_s)
    last = hi - float(end_margin_s)
    if last < first:
        return []
    n = int(np.floor((last - first) / float(step_s))) + 1
    return [float(first + k * float(step_s)) for k in range(n)]


__all__ = ["ARMS", "ARM_DENOTES", "ARM_DESIGN", "Alignment", "ArmRun",
           "CONTRAST_PAIRS", "WIRING",
           "consistency", "error_summaries", "fit_alignment", "placement_grid",
           "reacquisition", "run_arm"]


# --------------------------------------------------------------------------
# the independence inflation (protocol section 4.3), measured once
# --------------------------------------------------------------------------

INFLATION_BANDWIDTHS = (5, 10, 20)


def measured_inflation(corpus: str, *, arm: str = "learned_head",
                       fast: bool = False,
                       horizon_s: float = C.WIRING_HORIZON_S,
                       bandwidths=INFLATION_BANDWIDTHS,
                       source: str = "horizon") -> dict:
    """The forecast's own error autocorrelation, turned into a variance inflation.

    Successive forecasts over one gap are massively correlated, so treating each as an
    independent measurement understates the variance of their sum (`eq:mm-inflation`).
    Chapter 8 measured lag-1 rho = +0.832 for non-overlapping learned increments; this
    is the same measurement for a forecast, at the WIRING horizon, which is the only
    rung the measurement path consumes.

    `source` (RW3-J5, protocol A2 §11.5 item 3):
    * "val": READ from `09p_inflation_val`, the 09p_horizon head scorer run on the
      VALIDATION records only (ped S1_TEST_03; car D20180729_163717_S04/S05).
      `carshift` has no hi-rate validation segment and takes the CAR value, disclosed
      in that cache's `carshift_uses_car_val`. This is the factor a scored arm applies.
    * "horizon" (the default, kept so existing callers stay bit-identical): READ from
      `09p_horizon`'s per-anchor arrays, whose `__track` values are the TEST records.
      After J5 it is the `__testcal` sensitivity value only.

    Either way the arithmetic is `prediction.calibration.inflation_from_per_axis`:
    per record, then the de-meaned correlations averaged so no lag crosses a
    concatenation seam; the TAPERED (Bartlett) factor is the published one (the
    saturated form has no PSD guarantee and can deflate a covariance).

    One function, every publisher (`09p_case_study`, `09p_doublecount`,
    `09p_inflation_val`), so the factor an arm was RUN with and the factor a cache
    PRINTS cannot drift.
    """
    from pathlib import Path
    from sim.cache import DATA_DIR
    from . import calibration as CAL
    if source == "val":
        name = "09p_inflation_val_fast" if fast else "09p_inflation_val"
        path = Path(DATA_DIR) / f"{name}.npz"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing; run book/code/09p_inflation_val.py first.")
        z = np.load(path, allow_pickle=True)
        if arm != "learned_head":
            raise ValueError("09p_inflation_val publishes the learned_head arm only")
        if not np.isclose(float(z["horizon_s"]), float(horizon_s)):
            raise ValueError(f"{name} is at horizon {float(z['horizon_s'])} s, "
                             f"not {horizon_s} s")
        c = "car" if corpus == "carshift" else corpus
        err = np.asarray(z[f"{c}_learned_head__err_per_axis_m"], float)
        sig = np.asarray(z[f"{c}_learned_head__pred_sigma_axis_m"], float)
        track = np.asarray(z[f"{c}_learned_head__track"], dtype=object).astype(str)
        CAL.assert_calibration_records(c, dict.fromkeys(track.tolist()))
        token = f"{c}_{arm}"
    elif source == "horizon":
        name = "09p_horizon_fast" if fast else "09p_horizon"
        path = Path(DATA_DIR) / f"{name}.npz"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing; the inflation factor is measured from the forecast "
                "errors it publishes. Run book/code/09p_horizon.py first.")
        z = np.load(path, allow_pickle=True)
        token = f"{corpus}_{arm}"
        h = np.asarray(z["horizons_s"], float)
        k = int(np.flatnonzero(np.isclose(h, float(horizon_s)))[0])
        err = np.asarray(z[f"{token}__err_per_axis_m"], float)[:, k, :]
        sig = np.asarray(z[f"{token}__pred_sigma_axis_m"], float)[:, k, :]
        track = np.asarray(z[f"{token}__track"], dtype=object).astype(str)
    else:
        raise ValueError(f"source must be 'val' or 'horizon', not {source!r}")
    try:
        r = CAL.inflation_from_per_axis(err, sig, track, bandwidths=bandwidths)
    except ValueError:
        raise ValueError(f"{token}: no record long enough to measure a correlation")
    return {
        "source_cache": name, "source": source, "arm": token,
        "horizon_s": float(horizon_s),
        "lag1_rho_demeaned": r["lag1_rho_demeaned"],
        "factor_by_bandwidth": r["factor_by_bandwidth"],
        "factor": r["factor"],
        "bandwidths": r["bandwidths"],
        "per_record": r["per_record"],
        "note": "TAPERED (Bartlett/Newey-West) long-run variance inflation, averaged "
                "over per-record de-meaned autocorrelations so no lag crosses a "
                "concatenation seam. The saturated form is deliberately not used: it "
                "is not positive-semidefinite-guaranteed and can deflate a covariance.",
    }
