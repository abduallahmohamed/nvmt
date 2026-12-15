"""Which records a corpus holds out, and the process noise every rung is frozen at.

Two emitters need both (`09p_horizon` scores forecasters, `09p_case_study` feeds them
to a filter), and MP-R17's whole point is that the tuning is fitted ONCE and frozen.
Two copies of "once" is two onces, so it lives here and both call it.

THE TUNING RULE, AS CODE RATHER THAN AS A RULE SOMEBODY HAS TO REMEMBER
-----------------------------------------------------------------------
Each rung's process noise is fitted on the VALIDATION record of its corpus and frozen
for every scored record. Per-test-record tuning is the mirror image of the leak the
held-out split exists to prevent, and the first emission of `09p_horizon` did it.

EACH DIET TUNES ON ITS OWN SOURCE. A bare arm is seeded from the tracker's posterior
and tuned on the tracker's velocity; an `oracle_` arm is seeded from the reference and
tuned on the reference's velocity. Mixing them would make the oracle gap a mixture of
two effects -- a better anchor and a differently fitted `q` -- and the cache would not
be able to say which.

THE SINGER CORRELATION TIME AND THE BEST CLASSICAL RUNG ARE BOTH SELECTIONS, AND BOTH
HAPPEN ON VALIDATION. Selecting a baseline's hyperparameter on the scored data is the
classic way to build a straw man while believing the tuning was fair. Both sweeps are
published, so the selection is auditable rather than asserted.
"""
from typing import Optional, Sequence

import numpy as np

from sim import learned_motion as L

from . import core as C
from . import corpora as CO
from . import head as HD
from . import scoring as S

# The Singer correlation times swept on validation.
SINGER_TAU_LADDER_S = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0)
# The rungs a `classical` prior may be selected from. `hold` and `stationary` are not
# candidates: neither predicts motion, so neither is a "best classical rung".
CLASSICAL_CANDIDATES = ("cv", "ca", "singer", "ct")
TUNED_RUNGS = ("stationary", "cv", "ca", "singer", "ct")
H_SHORT_S, H_LONG_S = 2.0, 5.0            # protocol 1.2, named once for the chapter


def corpus_spec(corpus: str, *, fast: bool = False) -> dict:
    """Which records a corpus scores, which it validates on, and what the filter runs.

    `carshift` deliberately validates on the CAR validation drive and inherits the
    car's frozen tuning and the car's trained head. That is what a configuration-shift
    arm IS: the same trained and tuned system, measured on data logged differently. A
    shift arm that re-tuned on its own data would measure nothing.
    """
    if corpus == "ped":
        split = HD.resolve_split("pedestrian")
        return dict(
            corpus=corpus,
            test_labels=tuple(split.test[:1] if fast else split.test),
            val_labels=tuple(split.val),
            cfg=CO.ped_cfg(), frame_sign=tuple(L.ULISS_FRAME_SIGN),
            holdout_level=split.level, holdout_source=split.source,
            population="routes", head_domain="pedestrian")
    z = CO.load_car_cache()
    drives = HD.resolve_split("car")
    tsplit = CO.car_token_split(z, drives)
    if corpus == "car":
        test_labels = tuple(tsplit.test[:1] if fast else tsplit.test)
        level = tsplit.level
    elif corpus == "carshift":
        shift = CO.car_tokens_in_group(z, "hi_rate_gyro")
        test_labels = tuple(shift[:1] if fast else shift)
        level = ("configuration shift: the five hi_rate_gyro segments, NOT a "
                 "generalisation holdout and never pooled with car_")
    else:
        raise ValueError(f"unknown corpus {corpus!r}")
    return dict(
        corpus=corpus, test_labels=test_labels, val_labels=tuple(tsplit.val),
        cfg=dict(CO.COMMA_CAR_CFG), frame_sign=tuple(CO.CAR_FRAME_SIGN),
        holdout_level=level, holdout_source=tsplit.source,
        population="segments", head_domain="car")


def load_records(corpus: str, labels: Sequence[str]) -> list:
    if corpus == "ped":
        return [CO.load_ped_record(r) for r in labels]
    z = CO.load_car_cache()
    return [CO.load_car_record(z, t) for t in labels]


def windows_per_record(records, *, frame_sign, stride_s: float = None):
    """`({label: WindowSet}, {label: track})`, ONE WINDOW SET PER RECORD.

    Every ULISS route and every comma2k19 segment starts its own clock at zero, so
    window start times COLLIDE across records in a pooled set, and a head matches an
    anchor to a window BY START TIME. Pooled, it would silently answer from another
    record's window: the same inertial samples scored against a different record's
    future. This is the single most dangerous thing in this chapter's plumbing and it
    is why the helper exists at all.
    """
    stride = L.EVAL_STRIDE_S if stride_s is None else float(stride_s)
    ws_by, tracks = {}, {}
    for rec in records:
        w, tk = CO.windows_for_records([rec], stride_s=stride, frame_sign=frame_sign)
        ws_by[rec.label] = w
        tracks.update(tk)
    return ws_by, tracks


def _score(track, forecaster, anchors, name, label, ladder):
    return S.score_horizons(np.asarray(track["t_s"], float),
                            np.asarray(track["pos_m"], float)[:, :2],
                            forecaster, horizons_s=tuple(ladder),
                            anchors_s=anchors, model_name=name, track_label=label)


def anchors_of(ws) -> np.ndarray:
    """One window length after each window start, for a set holding ONE record."""
    labels = np.unique(np.asarray(ws.track, dtype=object).astype(str))
    if labels.size != 1:
        raise ValueError(f"the window set holds {labels.tolist()}; anchors are only "
                         "well defined for a single record (colliding clocks)")
    return np.sort(np.asarray(ws.t_start_s, float)) + float(ws.window_s)


def _sweep_and_select(track, anchor, vel, dt, anchors, ladder, label):
    """The two validation selections, on one record, through the one scorer."""
    k_short = int(np.flatnonzero(np.isclose(np.asarray(ladder, float),
                                            H_SHORT_S))[0])
    k_wire = int(np.flatnonzero(np.isclose(np.asarray(ladder, float),
                                           C.WIRING_HORIZON_S))[0])
    tau_sweep = {}
    for tau in SINGER_TAU_LADDER_S:
        kw = C.tune_rung_q("singer", vel, dt)
        kw["tau"] = float(tau)
        f = C.classical_forecaster("singer", anchor=anchor, horizons_s=tuple(ladder),
                                   dim=2, model_kwargs=kw)
        sc = _score(track, f, anchors, "singer", label, ladder)
        tau_sweep[float(tau)] = float(
            np.percentile(np.asarray(sc.fde_m, float)[:, k_short], 50))
    tau = float(min(tau_sweep, key=tau_sweep.get))

    tuned = {}
    for rung in TUNED_RUNGS:
        kw = C.tune_rung_q(rung, vel, dt)
        if rung == "singer":
            kw["tau"] = tau
        tuned[rung] = kw

    rung_sweep = {}
    for rung in CLASSICAL_CANDIDATES:
        f = C.classical_forecaster(rung, anchor=anchor, horizons_s=tuple(ladder),
                                   dim=2, model_kwargs=tuned[rung])
        sc = _score(track, f, anchors, rung, label, ladder)
        rung_sweep[rung] = float(
            np.percentile(np.asarray(sc.fde_m, float)[:, k_wire], 50))
    best = min(rung_sweep, key=rung_sweep.get)
    return tuned, tau, tau_sweep, best, rung_sweep


def frozen_tuning(corpus: str, *, fast: bool = False,
                  ladder: Sequence[float] = C.HORIZON_LADDER_S) -> dict:
    """Fit every rung ONCE on the corpus's validation record, both diets, and select
    the Singer correlation time and the best classical rung there too.

    Returns a dict the emitters publish verbatim, so the frozen values are in the
    artifact rather than in somebody's head.
    """
    spec = corpus_spec(corpus, fast=fast)
    val_records = load_records(corpus, spec["val_labels"])
    ws_by, tracks = windows_per_record(val_records, frame_sign=spec["frame_sign"])
    rec = val_records[0]
    ws = ws_by[rec.label]
    anchors = anchors_of(ws)
    track = tracks[rec.label]

    res = CO.run_tracker(rec, spec["cfg"])
    a_tracker = CO.tracker_anchor(res)
    a_ref = CO.reference_anchor(rec)
    vel_tr, dt_tr = CO.tracker_velocity_for_tuning(res)
    vel_ref, dt_ref = CO.reference_velocity_for_tuning(rec)

    bare, tau, tau_sweep, best, rung_sweep = _sweep_and_select(
        track, a_tracker, vel_tr, dt_tr, anchors, ladder, rec.label)
    oracle, tau_o, tau_sweep_o, best_o, rung_sweep_o = _sweep_and_select(
        track, a_ref, vel_ref, dt_ref, anchors, ladder, rec.label)
    return {
        "corpus": corpus,
        "validation_records": list(spec["val_labels"]),
        "validation_record_used": rec.label,
        "n_validation_anchors": int(anchors.size),
        "bare": bare, "oracle": oracle,
        "singer_tau_s": tau, "singer_tau_sweep_val_fde_p50_m": tau_sweep,
        "oracle_singer_tau_s": tau_o,
        "oracle_singer_tau_sweep_val_fde_p50_m": tau_sweep_o,
        "classical_rung": best,
        "classical_rung_sweep_val_fde_p50_m": rung_sweep,
        "oracle_classical_rung": best_o,
        "selection_basis":
            f"tuned with sim.motion.tune_cv_q_accel on the validation record's own "
            f"velocity (the along-track projection for the coordinated turn, the "
            f"full 2-D acceleration for every isotropic rung); the Singer "
            f"correlation time selected by median final displacement error at "
            f"h_short = {H_SHORT_S:g} s and the best classical rung by the same "
            f"statistic at the wiring horizon {C.WIRING_HORIZON_S:g} s, both on "
            f"validation and never on a scored record (MP-R17)",
    }


__all__ = ["CLASSICAL_CANDIDATES", "H_LONG_S", "H_SHORT_S", "SINGER_TAU_LADDER_S",
           "TUNED_RUNGS", "anchors_of", "corpus_spec", "frozen_tuning",
           "load_records", "windows_per_record"]
