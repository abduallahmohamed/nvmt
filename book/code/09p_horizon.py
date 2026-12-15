"""`09p_horizon` -- the primary horizon cache for `ch:motion-prediction`.

    python3 book/code/09p_horizon.py               # full
    NVMT_FAST=1 python3 book/code/09p_horizon.py   # smoke arm, no printed number

WHAT THIS CACHE IS (MP-R10 B5 / MP-R11, protocol sections 3.9 and 3.4.1)
------------------------------------------------------------------------
The per-anchor, per-arm, per-horizon error arrays plus each arm's own predicted
envelope, for `sec:mp-classical` and `fig:mp-horizon`. It is the PRIMARY cache:
`09p_horizon_error` is derived from these arrays and recomputes nothing.

Corpus is a KEY inside the cache and a prefix on every arm token, never a name
suffix, so a reader cannot end up holding two files whose names imply they are
comparable. They are not: the two domains' horizons cover wildly different
distances and no sentence in this chapter may compare a pedestrian metre to a car
metre. Three corpora ship here:

    ped_*        ULISS held-out SUBJECT S2, three routes
    car_*        comma2k19 held-out DRIVES inside the homogeneous low-rate group
    carshift_*   the five high-rate segments, a DISCLOSED CONFIGURATION-SHIFT arm
                 (MP-R16). Never pooled into `car_*` and never quoted as the car
                 result.

WHAT A BARE ARM TOKEN MEANS NOW (MAESTRO RULING MP-R17)
--------------------------------------------------------
Two diet gaps in the first emission favoured the classical rungs: a truth-seeded
anchor, and process noise fitted per TEST route. Both are closed here and the
cache is re-emitted ONCE.

* A BARE arm (`cv`, `ca`, `singer`, `ct`, `stationary`) is a TRACKER-FED arm. Its
  anchor state comes from the Chapter 8 integrated tracker's posterior on the same
  record, run with ALL fixes present -- this cache measures forecast quality, not a
  dropout gap -- with the velocity taken from the run and NO acceleration passed, so
  `sim.metrics.tracker_state_source` takes its own backward difference. That is the
  state a deployed system holds.
* Every arm is scored in the NAVIGATION frame. The head's anchored-frame output is
  rotated back by its own `C_w_n`; its anchor yaw is UNCHANGED, because the measured
  causal margin is positive and moving it would re-publish the Chapter 8 checkpoint's
  own frame for no gain.
* Each rung is tuned ONCE on the VALIDATION record and FROZEN for every scored
  record. Per-test-route tuning is the mirror image of the leak this rule prevents.
  The Singer rung's correlation time is SELECTED on validation too, never on test.
* The truth-seeded numbers are not thrown away: they survive as `oracle_`-prefixed
  twins, a disclosed upper bound matching `07_baselines`' oracle family. `hold` has
  NO oracle twin and needs no reseed, because it predicts zero displacement and has
  no state source at all -- `arm_denotes` says so rather than leaving a reader to
  infer it from an absent key.

THE DIET RULE THAT FOLLOWS: the bare arms and the head SHARE a diet and are
comparable with each other; the `oracle_` arms do not and are an upper bound, never a
baseline. Any sentence putting a bare number beside an oracle number names the diet in
that sentence.

NO NEES KEYS ON EITHER CORPUS. The ULISS foot reference is not exact truth and
comma2k19's pose is a pseudo-truth built from the very satellite stream a dropout
masks, so this cache publishes truth-free calibration only: the normalised squared
error against each arm's OWN reported covariance, its coverage and its likelihood.
Those are statements about a predictor's self-consistency, which need no exact truth.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prediction import core as C                          # noqa: E402
from prediction import corpora as CO                      # noqa: E402
from prediction import head as HD                         # noqa: E402
from prediction import rungs as RG                        # noqa: E402
from prediction import scoring as S                       # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from sim import learned_motion as L                       # noqa: E402
from sim import motion as M                               # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_horizon_fast" if FAST else "09p_horizon"      # LITERAL, both arms

# The classical ladder, in the order the chapter prints it. `hold` first because it
# is the floor an arm has to clear. `stationary` is on it because a pedestrian record
# opens standing still and a forecast that integrates a standing person's noise into
# a walk is the first failure a reader should see.
BARE_ARMS = ("hold", "stationary", "cv", "ca", "singer", "ct")
# `hold` has no state source, so it has no oracle twin (MP-R17).
ORACLE_ARMS = tuple(f"oracle_{a}" for a in BARE_ARMS if a != "hold")

# The Singer correlation time is SELECTED on validation, never on test, and so is the
# best classical rung: choosing a baseline's hyperparameter on the scored data is the
# classic way to build a straw man while believing the tuning was fair. Both live in
# `prediction.rungs` because `09p_case_study` freezes the SAME values, and two copies
# of "fitted once" is two onces.
SINGER_TAU_LADDER_S = RG.SINGER_TAU_LADDER_S
H_SHORT_S, H_LONG_S = RG.H_SHORT_S, RG.H_LONG_S


def _isotropic_ct_rung(q_accel):
    """Chapter 7's ISOTROPIC coordinated-turn noise, as a DIAGNOSTIC and never an arm.

    MP-R15 upheld the split: Chapter 7 keeps the isotropic form because there it is a
    REGULARISER doing P-conditioning inside a filter bank, and the rank-one along-track
    form ships only as the Chapter 9 roll-out rung. So the isotropic form has no place
    on the arm roster -- but the chapter's per-axis paragraph COMPARES the two, and a
    printed comparison needs both halves measured on the SAME population under the SAME
    diet. It is published under a `ct_isotropic_diag` token with its own definition, so
    no reader can mistake it for a competing forecaster.

    Same state seating, same turn-rate seed variance, same tuned density as the shipped
    rung; the ONLY difference is which Q the roll-out integrates.
    """
    return C.Rung("ct_isotropic_diag", "coordinated turn (isotropic Q, diagnostic)",
                  lambda dim, **kw: M.CoordinatedTurnModel(**kw),
                  C.CLASSICAL_RUNGS["ct"].make_state, "sec:mm-turn",
                  extra_var={4: C.CT_OMEGA_VAR_DEFAULT},
                  default_kwargs={"q_accel": float(q_accel)})


def _straight_path_control(q_accel):
    """MP-R15(c)'s decisive control, RUN here rather than quoted from a note.

    On a straight path with a varying speed the scorer's along axis and `Q`'s `u`
    COINCIDE, so the isotropic and along-track forms inject the same along-track
    variance and must give the SAME along-track statistic. If they do, whatever
    separates them on a real record is the ROTATION of the roll-out and not the
    along-track term -- which is the only reading under which the real-data gap is a
    mechanism rather than a defect.

    Synthetic and disclosed as such: it is a CONTROL, whose whole value is that the
    algebra is unambiguous there. Generated from its own measurement, so the verdict
    cannot contradict the numbers published beside it.
    """
    dt = 0.1
    t = np.arange(0.0, 300.0, dt)
    sp = 1.4 + 0.6 * np.sin(0.7 * t) + 0.25 * np.sin(2.3 * t)   # speed varies, no turn
    pos = np.stack([np.cumsum(sp) * dt, np.zeros_like(t)], axis=1)
    vel = np.gradient(pos, dt, axis=0)
    anchor = C.anchor_from_arrays(t, vel, vel_var=np.full((t.size, 2), 0.04),
                                  pos_var=np.full((t.size, 2), 1.0),
                                  label="straight-path control (synthetic)")
    ladder = tuple(C.HORIZON_LADDER_S)
    out = {}
    for label, rung in (("isotropic", _isotropic_ct_rung(q_accel)),
                        ("along_track", C.CLASSICAL_RUNGS["ct"])):
        f = C.classical_forecaster(rung, anchor=anchor, horizons_s=ladder, dim=2,
                                   model_kwargs={"q_accel": float(q_accel)})
        sc = S.score_horizons(t, pos, f, horizons_s=ladder, stride_s=1.0,
                              model_name=label)
        out[label] = np.array([float(np.nanmean(sc.along_cross_nsq(k)[0]))
                               for k in range(len(ladder))])
        out[label + "_cross"] = np.array([float(np.nanmean(sc.along_cross_nsq(k)[1]))
                                          for k in range(len(ladder))])
    gap = float(np.max(np.abs(out["isotropic"] - out["along_track"])))
    agree = gap <= 1e-9 * max(1.0, float(np.max(out["along_track"])))
    return out, gap, agree


def _score(record, ws, tracks, arm_token, forecaster, anchors):
    tr = tracks[record.label]
    return S.score_horizons(np.asarray(tr["t_s"], float),
                            np.asarray(tr["pos_m"], float)[:, :2],
                            forecaster, horizons_s=tuple(C.HORIZON_LADDER_S),
                            anchors_s=anchors, model_name=arm_token,
                            track_label=record.label)


def _anchors_for(ws, label):
    """Anchors for ONE record, one window length after each window start.

    ⚠ A WINDOW SET MUST HOLD ONE RECORD WHEN A HEAD READS IT. Every ULISS route and
    every comma2k19 segment starts its own clock at zero, so window start times
    COLLIDE across records inside a pooled set, and `head_forecaster` matches an
    anchor to a window by start time. Pooled, it would silently answer from another
    record's window -- the same sample of inertial data scored against a different
    record's future. The corpus loop therefore builds one window set per record and
    this helper is the only place a label filter is still applied, as a belt-and-
    braces check on a set that should already hold exactly one record.
    """
    labels = np.unique(np.asarray(ws.track, dtype=object).astype(str))
    if labels.size != 1 or labels[0] != str(label):
        raise ValueError(
            f"the window set holds {labels.tolist()} but anchors were asked for "
            f"{label!r}; every record's clock starts at zero, so a pooled set has "
            "colliding window starts and a head would answer from the wrong record")
    return np.sort(np.asarray(ws.t_start_s, float)) + float(ws.window_s)


def _head_bundle(corpus, backbone_ped, norm_ped):
    """Which (backbone, head, normaliser) triple each learned arm is, named once.

    Three distinct learned arms exist on the car side and confusing them is easy:
    `learned_head` is MP-R8's primary (frozen PEDESTRIAN backbone, car-trained head,
    car normaliser); `learned_head_carbackbone` is MP-R8's FALLBACK (car backbone,
    car head); `learned_head_crossdomain` is the PEDESTRIAN pipeline end to end,
    zero-shot, so it takes the pedestrian normaliser as well as the pedestrian head.
    """
    suffix = "_fast" if FAST else ""
    out = {}
    if corpus == "ped":
        path = Path(DATA_DIR) / f"{HD.HEAD_CKPT['pedestrian']}{suffix}.pt"
        head, hcfg, hrec = HD.load_head_checkpoint(path)
        out["learned_head"] = (backbone_ped, head, norm_ped, hcfg, hrec, path.name,
                               [path, HD.backbone_path(fast=FAST)])
        return out
    for arm, key, use_car_norm, use_car_backbone in (
            ("learned_head", "car", True, False),
            ("learned_head_carbackbone", "car_own_backbone", True, True),
            ("learned_head_crossdomain", "pedestrian", False, False)):
        path = Path(DATA_DIR) / f"{HD.HEAD_CKPT[key]}{suffix}.pt"
        if not path.exists():
            continue
        head, hcfg, hrec = HD.load_head_checkpoint(path)
        if use_car_backbone:
            bb_path = Path(DATA_DIR) / f"{HD.BACKBONE_CKPT_CAR}{suffix}.pt"
            backbone, bb_norm, _ = L.load_checkpoint(bb_path)
            norm = L.Normaliser(**hrec["normaliser"]) if "normaliser" in hrec else bb_norm
            name = f"{path.name} over {bb_path.name}"
            opened = [path, bb_path]
        else:
            backbone = backbone_ped
            norm = (L.Normaliser(**hrec["normaliser"]) if use_car_norm
                    else norm_ped)
            name = path.name
            opened = [path, HD.backbone_path(fast=FAST)]
        out[arm] = (backbone, head, norm, hcfg, hrec, name, opened)
    return out


def _corpus(corpus, backbone_ped, norm_ped):
    """Everything one corpus contributes: pooled per-arm scores, the frozen tuning,
    the causal margins and the population metadata."""
    ladder = tuple(C.HORIZON_LADDER_S)
    spec = RG.corpus_spec(corpus, fast=FAST)
    test_labels = spec["test_labels"]
    val_labels = spec["val_labels"]
    cfg, frame_sign = spec["cfg"], spec["frame_sign"]
    holdout_source, holdout_level = spec["holdout_source"], spec["holdout_level"]
    population = spec["population"]
    records = RG.load_records(corpus, test_labels)

    # --- windows, ONE SET PER RECORD (see `prediction.rungs.windows_per_record`).
    # MP-R16: window length is in SAMPLES at each group's own decimated rate, so the
    # scored group and the validation group each state their own sample count.
    ws_by_label, tracks = RG.windows_per_record(records, frame_sign=frame_sign)
    ws = ws_by_label[records[0].label]      # shared window_s / fs for this corpus

    # --- the frozen tuning, fitted ONCE on the validation record, per diet -----
    tuning = RG.frozen_tuning(corpus, fast=FAST, ladder=ladder)
    tuned_bare = {a: tuning["bare"][a] for a in BARE_ARMS if a != "hold"}
    tuned_oracle = {a: tuning["oracle"][a] for a in BARE_ARMS if a != "hold"}
    tau_tr, sweep_tr = tuning["singer_tau_s"], tuning["singer_tau_sweep_val_fde_p50_m"]
    tau_ref = tuning["oracle_singer_tau_s"]
    sweep_ref = tuning["oracle_singer_tau_sweep_val_fde_p50_m"]

    heads = _head_bundle(corpus, backbone_ped, norm_ped)

    rows, margins, reaches, per_record, speeds = {}, {}, {}, [], []
    for rec in records:
        ws = ws_by_label[rec.label]
        anchors = _anchors_for(ws, rec.label)
        res = CO.run_tracker(rec, cfg)
        a_tracker = CO.tracker_anchor(res)
        a_ref = CO.reference_anchor(rec)
        # the causal margin, for the SCORED records (MP-R17), analytic AND measured
        tr = tracks[rec.label]
        tt = np.asarray(tr["t_s"], float)
        margins[rec.label] = HD.assert_frame_is_causal_for_forecast(
            window_s=float(ws.window_s), truth_dt_s=float(np.median(np.diff(tt))))
        reaches[rec.label] = HD.measure_course_reach_s(
            tt, np.asarray(tr["pos_m"], float)[:, :2],
            perturb_index=len(tt) // 2, smooth_s=float(ws.window_s))

        # The evidence for the oracle finding below: what each diet thinks the
        # platform's SPEED is. Measured, not asserted.
        v_tr, _ = CO.tracker_velocity_for_tuning(res)
        v_ref, _ = CO.reference_velocity_for_tuning(rec)
        speeds.append((float(np.median(np.linalg.norm(v_tr, axis=1))),
                       float(np.std(np.linalg.norm(v_tr, axis=1))),
                       float(np.median(np.linalg.norm(v_ref, axis=1))),
                       float(np.std(np.linalg.norm(v_ref, axis=1)))))

        for arm in BARE_ARMS:
            if arm == "hold":
                f = C.hold_forecaster(ladder, dim=2, sigma_m=1.0)
            else:
                f = C.classical_forecaster(arm, anchor=a_tracker, horizons_s=ladder,
                                           dim=2, model_kwargs=tuned_bare[arm])
            rows.setdefault(arm, []).append(_score(rec, ws, tracks, arm, f, anchors))
        # THE CT PER-AXIS DIAGNOSTIC (Judge MF1). Same tracker-fed anchor, same frozen
        # density, same anchors, same scorer as the shipped `ct` rung; only Q's rank
        # differs. Scored here so the chapter's per-axis comparison rests on the full
        # held-out population under the deployable diet, rather than on one route
        # under the oracle diet as the drafted paragraph did.
        f_iso = C.classical_forecaster(
            _isotropic_ct_rung(tuned_bare["ct"]["q_accel"]), anchor=a_tracker,
            horizons_s=ladder, dim=2,
            model_kwargs={"q_accel": tuned_bare["ct"]["q_accel"]})
        rows.setdefault("ct_isotropic_diag", []).append(
            _score(rec, ws, tracks, "ct_isotropic_diag", f_iso, anchors))

        for arm in ORACLE_ARMS:
            base = arm[len("oracle_"):]
            f = C.classical_forecaster(base, anchor=a_ref, horizons_s=ladder, dim=2,
                                       model_kwargs=tuned_oracle[base])
            rows.setdefault(arm, []).append(_score(rec, ws, tracks, arm, f, anchors))
        for arm, (bb, head, norm, hcfg, _hrec, _nm, _paths) in heads.items():
            f = HD.head_forecaster(bb, head, norm, hcfg, windows=ws)
            rows.setdefault(arm, []).append(_score(rec, ws, tracks, arm, f, anchors))
        per_record.append((rec.label, len(anchors), float(anchors[0]),
                           float(anchors[-1] + ladder[-1])))

    ws = ws_by_label[records[0].label]
    return {
        "corpus": corpus, "records": records, "labels": list(test_labels),
        "rows": rows, "ws": ws, "ws_by_label": ws_by_label, "tracks": tracks,
        "tuned_bare": tuned_bare, "tuned_oracle": tuned_oracle,
        "singer_tau_s": tau_tr, "singer_tau_sweep": sweep_tr,
        "oracle_singer_tau_s": tau_ref, "oracle_singer_tau_sweep": sweep_ref,
        "margins": margins, "reaches": reaches, "per_record": per_record,
        "anchor_speeds": speeds,
        "val_labels": list(val_labels), "holdout_level": holdout_level,
        "tuning": tuning, "classical_rung": tuning["classical_rung"],
        "classical_rung_sweep": tuning["classical_rung_sweep_val_fde_p50_m"],
        "selection_basis": tuning["selection_basis"],
        "holdout_source": holdout_source, "population": population,
        "heads": {k: v[5] for k, v in heads.items()},
        "head_records": {k: v[4] for k, v in heads.items()},
        "checkpoint_paths": [q for v in heads.values() for q in v[6]],
        "truth_grade": records[0].truth_grade,
        "window_n_samples": int(round(float(ws.window_s) * float(ws.fs_hz))),
        "window_s_exact": float(ws.window_s), "window_fs_hz": float(ws.fs_hz),
        "timebase": {r.label: CO.timebase_report(r) for r in records},
        "cfg": cfg,
    }


def _pool(scores, ladder):
    """Concatenate per-record scores into ONE population. Pooling is done on the
    PER-ANCHOR arrays and every reduction is recomputed from them, so a pooled
    percentile is a percentile of the pooled population rather than an average of
    per-record percentiles, which is a different and wrong number."""
    first = scores[0]
    cat = lambda attr: np.concatenate([getattr(sc, attr) for sc in scores], 0)
    tracks = np.concatenate([np.asarray(sc.track, dtype=object) for sc in scores])
    return S.HorizonScores(
        model=first.model, horizons_s=np.asarray(ladder, float),
        t_anchor_s=cat("t_anchor_s"), pred_disp_m=cat("pred_disp_m"),
        true_disp_m=cat("true_disp_m"), fde_m=cat("fde_m"), ade_m=cat("ade_m"),
        pred_cov_m2=cat("pred_cov_m2"), nsq=cat("nsq"), nll=cat("nll"),
        true_speed_ms=cat("true_speed_ms"), state_source=first.state_source,
        span_s=(min(sc.span_s[0] for sc in scores),
                max(sc.span_s[1] for sc in scores)),
        ade_basis=first.ade_basis, dim=first.dim, track=tracks)


def _reference_heading_change_deg(block, anchors, labels, ladder):
    """|delta psi| of the REFERENCE over each horizon, in degrees, per anchor.

    Published HERE rather than recomputed downstream: `09p_horizon_error`'s primary
    tail cut is exogenous and needs this array, and a derived cache that recomputes a
    quantity is a second writer of it. Truth-derived, which is fine -- the grader may
    hold truth as long as no arm sees it -- and unwrapped before differencing, because
    a walk that crosses north would otherwise register a 360 degree turn.
    """
    out = np.zeros((anchors.size, len(ladder)))
    labels = np.asarray(labels, dtype=object).astype(str)
    for rec in block["records"]:
        tr = block["tracks"][rec.label]
        tt = np.asarray(tr["t_s"], float)
        pos = np.asarray(tr["pos_m"], float)[:, :2]
        course, _ = L.track_course(tt, pos, smooth_s=float(block["ws"].window_s))
        course = np.unwrap(course)
        sel = labels == str(rec.label)
        a = anchors[sel]
        out[sel] = np.stack(
            [np.abs(np.interp(a + h, tt, course) - np.interp(a, tt, course))
             for h in ladder], axis=1) * 180.0 / np.pi
    return out


# WHAT THE SIDECAR PUBLISHES. The agents who fill this chapter's [FILL] slots have no
# shell: they read the committed .prov.json and nothing else, so every quantity a
# `% KEY:` block names has to be IN it. Selected by pattern, never typed out, so a new
# arm or rung appears in the sidecar the moment it appears in the cache.
HEADLINE_FAMILIES = {
    "*__fde_h*__*": "final displacement error at a rung: the norm of (predicted minus "
        "reference) horizontal displacement FROM THE ANCHOR, so the forecaster is not "
        "charged for the tracker's position error. Statistics are across forecasts on "
        "the dense stride; `__n` is that population.",
    "*__ade_h*__*": "average displacement error: the inner mean runs over the ladder "
        "rungs WITHIN one forecast, then the published statistic runs ACROSS "
        "forecasts. The two averages are different and must never be conflated.",
    "*__overconfidence_factor_h*__value": "mean(nsq)/dof at that rung. 1 is "
        "calibrated, larger means the arm's own covariance is too small by that "
        "factor in variance. NOT comparable with Chapter 8's scalar (MP-R3).",
    "*__nsq_h*__mean": "mean normalised squared error against the arm's OWN envelope, "
        "2 degrees of freedom.",
    "*__coverage_radial_2dof_h*__*": "fraction of forecasts inside the arm's own "
        "Mahalanobis ellipse at the stated level.",
    "*__coverage_per_axis_h*__*": "fraction inside the two-sided per-axis interval at "
        "the stated level.",
    "*__sigma_mean_h*__m": "sqrt of the mean axis variance: a TABLE CONVENIENCE and "
        "never an error denominator.",
    "*__nll_h*__*": "2-D Gaussian negative log-likelihood; P50 and mean are both "
        "published because the mean is what the training loss optimises.",
    "*__envelope_h*__var_per_axis": "the arm's OWN predicted per-axis variance of the "
        "anchor-relative displacement error, [north, east], averaged over anchors. "
        "Form h^2 P_vv + q h^3/3, NOT eq:mp-horizon-cov (MP-R10 B5).",
    "*__first_horizon_*_s": "the shortest rung at which the named consistency "
        "statistic leaves its nominal level, NaN when none does -- which PRINTS as "
        "'coverage held across every rung swept', never as an absent sentence.",
    "*__nsq_along_1dof_h*__mean": "the normalised squared error split in the TRACK "
        "frame, ALONG component, 1 degree of freedom so its expectation is 1. The "
        "along direction is the TRUTH's own net displacement over the horizon. A "
        "scalar nsq averages an along/cross asymmetry into something merely mediocre; "
        "this separates them. Diet and population are the arm's own: tracker-fed on "
        "the full held-out set unless the token says `oracle_`.",
    "*__nsq_cross_1dof_h*__mean": "the same split, CROSS component, 1 dof.",
    "ct_isotropic_diag*": "A DIAGNOSTIC, NOT AN ARM. Chapter 7's isotropic "
        "coordinated-turn Q, scored with the SAME tracker-fed anchor, the same frozen "
        "density, the same anchors and the same scorer as the shipped `ct` rung, so "
        "the chapter's per-axis comparison has both halves on one population under one "
        "diet. MP-R15 ruled the isotropic form is Chapter 7's REGULARISER and ships "
        "there, not as a Chapter 9 forecaster, which is why this token is absent from "
        "`arms` and must never be ranked against one.",
    "*__reference_heading_change_h*__*_deg": "how far the REFERENCE actually turned "
        "over the horizon, as a population statistic (P50, P90, max over the scored "
        "anchors), not the per-anchor series. This is the mechanism the per-axis "
        "comparison rests on: an isotropic Q injects two degrees of freedom per "
        "sub-step and the roll-out carries the cross-track part onto the scorer's "
        "along axis, so the amount of rotation decides whether the two forms can "
        "differ at all.",
    "ct_axis_control*": "MP-R15(c)'s STRAIGHT-PATH CONTROL, synthetic and disclosed as "
        "such, run by this emitter rather than quoted: with zero turn rate the two "
        "axes coincide and the two Q forms must agree. It is the control that "
        "separates an implementation defect from a mechanism, and its verdict is "
        "generated from its own measurement in ct_axis_control_finding.",
    "*__oracle_finding": "generated from THIS run's numbers: how many rung-by-horizon "
        "cells the oracle diet lost, the signed constant-velocity gap at h_short, "
        "both diets' speed statistics, and the 2x2 that puts the gap on the anchor.",
    "*__oracle_is_an_upper_bound": "True only if NO oracle rung exceeds its bare twin "
        "at ANY rung -- a strict test, so read it beside the generated finding.",
    "*__oracle_minus_bare__*": "the oracle twin's median final displacement error "
        "MINUS its bare twin's, per rung per horizon. POSITIVE means the "
        "reference-derived anchor was the WORSE one.",
    "*__anchor_speed_*_ms": "median and standard deviation of the speed each diet "
        "reports over the scored records: the evidence for the oracle finding.",
    "*__anchor_frame_causal_margin*": "window length minus the anchored frame's course "
        "lookahead, per SCORED record, published analytic AND measured (MP-R17).",
    "*__n_forecasts_*": "dense = every anchor on the scoring stride; nonoverlap = "
        "anchors at least h_max apart. EVERY inferential statistic uses the second.",
    "*__n_records": "how many routes or segments the arm pooled.",
    "*__singer_tau_s": "the Singer correlation time SELECTED on the validation record "
        "and frozen; the whole sweep is in the cache beside it.",
    "*__classical_rung": "the best classical rung, selected on validation at the "
        "wiring horizon and frozen.",
    "*__holdout_level": "what the holdout is AT. On a two-subject corpus only a "
        "subject-level holdout means anything.",
    "*__truth_grade": "what the reference IS. Neither corpus has exact truth, which "
        "is why no NEES is published here.",
    "car_floor*": "MP-R8's pre-registered floor, evaluated on the VALIDATION drive at "
        "h_short and never on test: both criteria, both arms, and the outcome.",
    "diet_warning": "which arms share a diet and are therefore comparable (MP-R17).",
    "arm_denotes": "what an arm IS in this cache: a FORECASTER scored in displacement "
        "over a horizon, not a filter run scored in position over a gap.",
    "h_*_s": "the two named horizon SETTINGS of protocol 1.2, distinct from the "
        "chapter's two horizon REGIMES.",
}

DIET_WARNING = (
    "BARE ARM TOKENS AND THE LEARNED HEAD SHARE A DIET AND ARE COMPARABLE WITH EACH "
    "OTHER (MP-R17). Every bare rung is seeded from the Ch8 integrated tracker's "
    "posterior on the same record with all fixes present, velocity from the run and "
    "no acceleration passed; the head reads a real inertial window; each rung's "
    "process noise is fitted ONCE on the validation record and frozen for every "
    "scored record, and the Singer correlation time is selected on validation too. "
    "THE `oracle_` ARMS DO NOT EAT THAT DIET. They are seeded from a backward "
    "difference of the REFERENCE, which no deployed filter holds, and tuned on the "
    "reference's own velocity, so they are NOT a baseline and ANY SENTENCE THAT PUTS "
    "A BARE NUMBER AND AN ORACLE NUMBER TOGETHER NAMES THE DIET IN THAT SENTENCE. "
    "⚠ AND THE SIGN OF THAT GAP IS MEASURED, NOT ASSUMED, BECAUSE ON ONE CORPUS IT "
    "COMES OUT THE OTHER WAY. Read `<corpus>__oracle_is_an_upper_bound` and "
    "`<corpus>__oracle_minus_bare__<rung>__<h>__fde_p50_m` before writing the word "
    "'upper bound' about either corpus. `hold` has no state source, so it has no "
    "oracle twin and needed no reseed.")


def compute() -> dict:
    ladder = tuple(C.HORIZON_LADDER_S)
    backbone_ped, norm_ped, meta_ped = L.load_checkpoint(HD.backbone_path(fast=FAST))
    ped_split = HD.resolve_split("pedestrian")
    HD.assert_no_backbone_leak(meta_ped, ped_split.test, split=ped_split)

    corpora = ["ped", "car", "carshift"]
    blocks = {}
    for corpus in corpora:
        blocks[corpus] = _corpus(corpus, backbone_ped, norm_ped)

    out, shared_seen, arm_tokens = {}, {}, []
    SHARED = {"horizons_s", "dim", "still_speed_ms", "nonoverlap_stride_s",
              "definitions", "how_to_read"}
    DIAGNOSTIC_ARMS = {"ct_isotropic_diag"}
    for corpus, block in blocks.items():
        for arm, scores in block["rows"].items():
            token = f"{corpus}_{arm}"
            # A DIAGNOSTIC IS NOT AN ARM. It is published, defined and scored, but it
            # is kept out of `arms` so no consumer iterating the roster ranks it
            # against the forecasters -- MP-R15 ruled the isotropic form is Chapter
            # 7's regulariser, not a Chapter 9 competitor.
            if arm not in DIAGNOSTIC_ARMS:
                arm_tokens.append(token)
            pooled = _pool(scores, ladder)
            for k, v in pooled.as_dict(arm=token).items():
                if k in SHARED:
                    shared_seen.setdefault(k, v)
                elif k.startswith(f"{token}__"):
                    out[k] = v
                else:
                    out[f"{token}__{k}"] = v
            out[f"{token}__n_records"] = len(scores)
            # each arm's OWN predicted envelope, the second thing fig:mp-horizon
            # draws. For an anchor-relative displacement error the honest envelope
            # is h^2 P_vv + q h^3/3 per axis, which is exactly what the roll-out's
            # displacement covariance IS -- not eq:mp-horizon-cov, which carries the
            # anchor's own position block and over-covers by P_pp + 2h P_pv.
            var = np.asarray(pooled.pred_cov_m2, float)
            for k, hk in enumerate(ladder):
                out[S.cache_key(token, "envelope", hk, "var_per_axis")] = \
                    np.array([float(np.mean(var[:, k, 0, 0])),
                              float(np.mean(var[:, k, 1, 1]))])
            out[f"{token}__diet"] = (
                CO.REFERENCE_DIET if arm.startswith("oracle_") else
                ("none (predicts no motion)" if arm == "hold" else
                 ("1 s real inertial window at the record's own decimated rate, in "
                  "the gravity-aligned window-anchored frame, rotated back to NED "
                  "by that window's own transform" if arm.startswith("learned_head")
                  else CO.TRACKER_DIET)))

        # per-corpus population metadata, under its OWN name (never a shared key)
        labels_for_anchors = np.asarray(
            out[f"{corpus}_{BARE_ARMS[0]}__track"], dtype=object)
        anchors = np.asarray(out[f"{corpus}_{BARE_ARMS[0]}__t_anchor_s"], float)
        dpsi = _reference_heading_change_deg(block, anchors, labels_for_anchors, ladder)
        out[f"{corpus}__anchor_ref_heading_change_deg"] = dpsi
        # THE ROTATION DIAGNOSTIC as a population statistic, not a per-anchor series
        # (Judge MF1). This is the quantity the per-axis paragraph's mechanism rests
        # on: an isotropic Q injects two degrees of freedom per sub-step and the
        # roll-out CARRIES the cross-track part onto the scorer's along axis, so how
        # far the reference actually turns over a horizon is what decides whether the
        # two forms can differ at all.
        for k, hk in enumerate(ladder):
            tag = S.horizon_tag(float(hk))
            out[f"{corpus}__reference_heading_change_{tag}__p50_deg"] = float(
                np.percentile(dpsi[:, k], 50))
            out[f"{corpus}__reference_heading_change_{tag}__p90_deg"] = float(
                np.percentile(dpsi[:, k], 90))
            out[f"{corpus}__reference_heading_change_{tag}__max_deg"] = float(
                np.max(dpsi[:, k]))
        out[f"{corpus}__records"] = np.array(block["labels"], dtype=object)
        out[f"{corpus}__n_{block['population']}"] = len(block["labels"])
        out[f"{corpus}__record_anchor_counts"] = np.array(
            [r[1] for r in block["per_record"]])
        out[f"{corpus}__record_epoch_ranges_s"] = np.array(
            [[r[2], r[3]] for r in block["per_record"]])
        out[f"{corpus}__holdout_level"] = block["holdout_level"]
        out[f"{corpus}__holdout_source"] = block["holdout_source"]
        out[f"{corpus}__validation_records"] = np.array(block["val_labels"],
                                                        dtype=object)
        out[f"{corpus}__truth_grade"] = block["truth_grade"]
        out[f"{corpus}__window_n_samples"] = block["window_n_samples"]
        out[f"{corpus}__window_s_exact"] = block["window_s_exact"]
        out[f"{corpus}__window_fs_hz"] = block["window_fs_hz"]
        out[f"{corpus}__timebase_report"] = json.dumps(block["timebase"],
                                                       sort_keys=True)
        out[f"{corpus}__tracker_cfg"] = json.dumps(
            {k: float(v) for k, v in block["cfg"].items()}, sort_keys=True)
        out[f"{corpus}__tuning_bare"] = json.dumps(
            {a: {k: float(v) for k, v in kw.items()}
             for a, kw in block["tuned_bare"].items()}, sort_keys=True)
        out[f"{corpus}__tuning_oracle"] = json.dumps(
            {a: {k: float(v) for k, v in kw.items()}
             for a, kw in block["tuned_oracle"].items()}, sort_keys=True)
        out[f"{corpus}__singer_tau_s"] = float(block["singer_tau_s"])
        out[f"{corpus}__singer_tau_sweep_val_fde_p50_m"] = json.dumps(
            {str(k): float(v) for k, v in block["singer_tau_sweep"].items()},
            sort_keys=True)
        out[f"{corpus}__oracle_singer_tau_s"] = float(block["oracle_singer_tau_s"])
        out[f"{corpus}__classical_rung"] = str(block["classical_rung"])
        out[f"{corpus}__classical_rung_sweep_val_fde_p50_m"] = json.dumps(
            {str(k): float(v) for k, v in block["classical_rung_sweep"].items()},
            sort_keys=True)
        out[f"{corpus}__tuning_selection_basis"] = str(block["selection_basis"])
        out[f"{corpus}__anchor_frame_causal_margin_s"] = json.dumps(
            {k: float(v) for k, v in block["margins"].items()}, sort_keys=True)
        out[f"{corpus}__course_reach_measured_s"] = json.dumps(
            {k: float(v) for k, v in block["reaches"].items()}, sort_keys=True)
        out[f"{corpus}__anchor_frame_causal_margin_measured_s"] = json.dumps(
            {k: float(block["window_s_exact"] - v)
             for k, v in block["reaches"].items()}, sort_keys=True)
        out[f"{corpus}__head_checkpoints"] = json.dumps(block["heads"],
                                                        sort_keys=True)
        # MP-R18 item 8: a checkpoint carries its metadata inside the .pt, so the
        # artifact that CONSUMES it records its hash. A filename is not a version --
        # 09p_forecast_head_car.pt named the same file before and after the
        # window-collision fix moved its floor from 17.9 m to 22.2 m.
        out[f"{corpus}__consumed_checkpoints"] = json.dumps(
            HD.checkpoint_digests(block["checkpoint_paths"]), sort_keys=True)
        out[f"{corpus}__consumed_checkpoint_weights"] = json.dumps(
            HD.checkpoint_weight_digests(block["checkpoint_paths"]), sort_keys=True)
        # --- THE ORACLE GAP, WITH ITS SIGN, AND THE MECHANISM BESIDE IT --------
        sp = np.asarray(block["anchor_speeds"], float)
        out[f"{corpus}__anchor_speed_tracker_p50_ms"] = float(np.median(sp[:, 0]))
        out[f"{corpus}__anchor_speed_tracker_std_ms"] = float(np.median(sp[:, 1]))
        out[f"{corpus}__anchor_speed_reference_p50_ms"] = float(np.median(sp[:, 2]))
        out[f"{corpus}__anchor_speed_reference_std_ms"] = float(np.median(sp[:, 3]))
        upper_bound = True
        for rung in (a for a in BARE_ARMS if a != "hold"):
            for hk in ladder:
                bare = float(out[S.cache_key(f"{corpus}_{rung}", "fde", hk, "p50_m")])
                orc = float(out[S.cache_key(f"{corpus}_oracle_{rung}", "fde", hk,
                                            "p50_m")])
                out[f"{corpus}__oracle_minus_bare__{rung}__"
                    f"{S.horizon_tag(float(hk))}__fde_p50_m"] = orc - bare
                if orc > bare:
                    upper_bound = False
        out[f"{corpus}__oracle_is_an_upper_bound"] = bool(upper_bound)
        # The FINDING, generated from the numbers rather than asserted beside them.
        # A self-contradicting note gets fixed at the f-string, never in the
        # artifact, because editing the artifact is undone by the next render.
        n_worse = sum(1 for rung in (a for a in BARE_ARMS if a != "hold")
                      for hk in ladder
                      if out[f"{corpus}__oracle_minus_bare__{rung}__"
                             f"{S.horizon_tag(float(hk))}__fde_p50_m"] > 0)
        n_cells = len([a for a in BARE_ARMS if a != "hold"]) * len(ladder)
        gap_cv = out[f"{corpus}__oracle_minus_bare__cv__"
                     f"{S.horizon_tag(float(H_SHORT_S))}__fde_p50_m"]
        out[f"{corpus}__oracle_finding"] = (
            f"MEASURED on {corpus}: the oracle (reference-seeded) rung is WORSE than "
            f"its tracker-fed twin in {n_worse} of {n_cells} rung-by-horizon cells, "
            f"and at h_short = {H_SHORT_S:g} s the constant-velocity rung's oracle "
            f"twin is {gap_cv:+.3f} m on the median final displacement error "
            f"(positive = the oracle diet was the WORSE anchor). The diet's speed "
            f"statistics are the mechanism: the tracker reports a median "
            f"{out[f'{corpus}__anchor_speed_tracker_p50_ms']:.3f} m/s with standard "
            f"deviation {out[f'{corpus}__anchor_speed_tracker_std_ms']:.3f}, the "
            f"differentiated reference a median "
            f"{out[f'{corpus}__anchor_speed_reference_p50_ms']:.3f} m/s with standard "
            f"deviation {out[f'{corpus}__anchor_speed_reference_std_ms']:.3f}. A 2x2 "
            f"over {{anchor source}} x {{tuning source}} puts the whole gap on the "
            f"ANCHOR: swapping the tuning moves the median error by exactly zero, "
            f"because a process-noise density changes a roll-out's covariance and "
            f"not its mean.")

    # --- MP-R8's pre-registered car floor, READ from the run records -----------
    # The floor is EVALUATED by 09p_train_head (one evaluator, on the validation
    # drive, at the same tracker-fed diet); this cache publishes the outcome so the
    # chapter can print it either way without re-deriving a number.
    floor = {}
    for arm, rec in blocks["car"]["head_records"].items():
        if "floor_passed" not in rec:
            continue
        for k, v in rec.items():
            if k.startswith("floor_"):
                floor[f"{arm}__{k}"] = v
    out["car_floor"] = json.dumps(floor, sort_keys=True, default=str)
    out["car_floor_passed_frozen_backbone"] = bool(
        blocks["car"]["head_records"]["learned_head"]["floor_passed"])
    if "learned_head_carbackbone" in blocks["car"]["head_records"]:
        out["car_floor_passed_car_backbone"] = bool(
            blocks["car"]["head_records"]["learned_head_carbackbone"]["floor_passed"])

    _ckpts = [q for b in blocks.values() for q in b["checkpoint_paths"]]
    # --- MP-R15(c)'s control, run and turned into a verdict STRING ----------------
    _q = json.loads(str(out["ped__tuning_bare"]))["ct"]["q_accel"]
    _ctl, _gap, _agree = _straight_path_control(_q)
    for k, hk in enumerate(C.HORIZON_LADDER_S):
        tag = S.horizon_tag(float(hk))
        out[f"ct_axis_control__isotropic__nsq_along_1dof_{tag}__mean"] = float(
            _ctl["isotropic"][k])
        out[f"ct_axis_control__along_track__nsq_along_1dof_{tag}__mean"] = float(
            _ctl["along_track"][k])
        out[f"ct_axis_control__along_track__nsq_cross_1dof_{tag}__mean"] = float(
            _ctl["along_track_cross"][k])
    out["ct_axis_control__max_abs_along_difference"] = float(_gap)
    out["ct_axis_control__forms_agree"] = bool(_agree)
    out["ct_axis_control_finding"] = (
        "STRAIGHT-PATH CONTROL (synthetic, documented model, not measured; q_accel "
        f"{_q:.5f} taken from the pedestrian corpus's own frozen tuning). With zero "
        "turn rate the scorer's along axis and Q's u COINCIDE, so the isotropic and "
        "along-track forms inject the same along-track variance and MUST give the "
        "same along-track statistic. MEASURED: they agree to "
        f"{_gap:.3e} at the worst rung, and the along-track form's cross-track "
        "statistic is identically zero because a straight path has no cross error. "
        + ("The forms therefore AGREE when the axes are aligned, which rules out an "
           "implementation defect in the along-track term and leaves the ROTATION of "
           "the roll-out as the only thing that can separate them on a turning record "
           "-- read it beside <corpus>__reference_heading_change_* for how far the "
           "reference actually turns."
           if _agree else
           "THE FORMS DISAGREE EVEN WITH THE AXES ALIGNED, which would be an "
           "implementation defect rather than a mechanism, and no per-axis comparison "
           "may be printed until it is explained."))

    out["consumed_checkpoints"] = json.dumps(HD.checkpoint_digests(_ckpts),
                                             sort_keys=True)
    out["consumed_checkpoint_weights"] = json.dumps(
        HD.checkpoint_weight_digests(_ckpts), sort_keys=True)
    out["definitions"] = json.dumps({
        **{k: str(v) for k, v in shared_seen["definitions"].items()},
        "consumed_checkpoint_weights": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged -- this arc did exactly that three times and every state_dict came back bit-identical. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
        "consumed_checkpoints":
            "{filename: sha256} for every model checkpoint this emitter OPENED "
            "(MP-R18 item 8). Trained checkpoints follow Chapter 8's convention and "
            "carry their metadata inside the .pt rather than in a sidecar, so the "
            "consuming artifact records the hash. Built from the paths the loader "
            "returned, never from a list of names kept beside it, because such a "
            "list is free to drift from what was actually read.",
        "envelope_hNN__var_per_axis":
            "the arm's OWN predicted per-axis variance of the anchor-relative "
            "displacement error, averaged over anchors. Form: h^2 P_vv + q h^3/3, "
            "with P_vv the tracker's posterior velocity covariance at the anchor and "
            "q the process-noise density the arm propagates with. This is NOT "
            "eq:mp-horizon-cov, which is the ABSOLUTE position growth law and "
            "over-covers an anchor-relative error by P_pp + 2 h P_pv. Scoring an "
            "anchor-relative error against an absolute envelope charges the "
            "forecaster for the tracker's position uncertainty, which is exactly "
            "what the error basis declines to charge it for, and an over-wide "
            "envelope makes a miscalibrated forecaster look calibrated (MP-R10 B5).",
        "coverage_radial_2dof / coverage_per_axis":
            "the covering set is built from THAT envelope. A coverage number is a "
            "statement about a specific envelope and is meaningless without it.",
        "nsq": "e^T Sigma^-1 e with Sigma the envelope above, so nsq is a genuine "
               "2-degree-of-freedom Mahalanobis quantity and overconfidence_factor "
               "is mean(nsq)/2 per horizon.",
        "oracle_ prefix":
            "the same rung seeded from a backward difference of the REFERENCE and "
            "tuned on the reference's velocity, retained from the pre-MP-R17 "
            "emission unchanged so the two are comparable. It is a DIET, and whether "
            "it is an UPPER BOUND is a measurement: see "
            "<corpus>__oracle_is_an_upper_bound.",
        "oracle_is_an_upper_bound":
            "True only if NO oracle rung's median final displacement error exceeds "
            "its bare twin's at ANY rung of the ladder -- a strict test, so read it "
            "beside <corpus>__oracle_finding, which reports how many cells went each "
            "way and by how much. MP-R17's premise was that the truth-seeded anchor "
            "FLATTERED the classical rungs. Read the generated finding before "
            "repeating that premise about either corpus. Where the reference is a "
            "FOOT-MOUNTED solution, differentiating it gives the FOOT's instantaneous "
            "velocity -- near zero through stance, large through swing -- and not the "
            "body's travel velocity a constant-velocity roll-out wants, which is a "
            "physical mechanism rather than a numerical one and is why the anchor "
            "speed statistics ship beside the errors.",
        "oracle_finding":
            "generated from this run's own numbers: the count of rung-by-horizon "
            "cells where the oracle diet was the worse anchor, the signed "
            "constant-velocity gap at h_short, the two diets' speed statistics, and "
            "the 2x2 control that puts the gap on the anchor rather than the tuning.",
        "oracle_minus_bare__RUNG__hNN__fde_p50_m":
            "the oracle twin's median final displacement error MINUS its bare twin's, "
            "per rung per horizon. NEGATIVE means truth-seeding helped; POSITIVE "
            "means the reference-derived anchor was the worse one. Published signed, "
            "per rung, because the sign differs by corpus.",
        "anchor_speed_*":
            "median and standard deviation of the speed each diet reports, over the "
            "scored records. The evidence for the oracle finding above, in the cache "
            "rather than in a sentence.",
        "corpus prefix":
            "ped_ = ULISS held-out subject S2; car_ = comma2k19 held-out drives "
            "inside the homogeneous low-rate logging group; carshift_ = the five "
            "high-rate segments, a DISCLOSED CONFIGURATION-SHIFT arm that is never "
            "pooled into car_ and never quoted as the car result (MP-R16).",
        "window_n_samples":
            "MP-R16: the window length is in SAMPLES at each group's own decimated "
            "rate, never from a shared nominal, and window_s_exact is the duration "
            "those samples actually span. A seconds-only statement would describe "
            "two different models on the two car configurations.",
        "singer_tau_s":
            "the Singer correlation time SELECTED on the validation record by median "
            "final displacement error at h_short, then frozen. The protocol's "
            "`singer_tau*` wildcard resolves to the arm token `singer`; the selected "
            "value is this key and the whole sweep is published beside it, so the "
            "arm token stays stable between runs while the selection stays auditable.",
        "anchor_frame_causal_margin_s":
            "window length minus the anchored frame's course lookahead. Published "
            "ANALYTIC and MEASURED (a perturbation of the reference strictly after "
            "an index), for the SCORED records (MP-R17). A guard whose result is not "
            "in the artifact cannot be audited later.",
        "timebase_report":
            "what the sample clock actually did. The car cache's imu_fs_hz is a "
            "MEDIAN spacing, and on the low-rate group 27 per cent of the decimated "
            "timestamps are short-spaced, so the effective rate is 55.1 Hz against a "
            "published median of 50.10 Hz. The window layer therefore regrids onto a "
            "uniform grid at the published rate; the filter does not, because it "
            "takes dt from consecutive timestamps.",
    }, sort_keys=True)
    scorer_notes = {k: str(v) for k, v in shared_seen["how_to_read"].items()}
    out["how_to_read"] = json.dumps({**scorer_notes, **{
        "hold_vs_stationary": "identical error columns are an IDENTITY: both predict "
            "zero displacement. Only their covariances differ, which is what makes "
            "the pair a clean illustration that accuracy and calibration are "
            "separate failures.",
        "overconfidence_factor": "1 means calibrated; larger means the arm's own "
            "covariance is too small by that factor in variance. Read it beside the "
            "error, never instead of it.",
        "arm_comparison": "WITHIN one corpus the bare arms and the learned head share "
            "a diet and one anchor grid, so a comparison among them is fair. ACROSS "
            "corpora nothing is comparable: see the corpus prefix definition and "
            "diet_warning.",
        "three_learned_arms_on_the_car": "car_learned_head is MP-R8's primary arm "
            "(FROZEN pedestrian backbone, car-trained head); "
            "car_learned_head_carbackbone is MP-R8's fallback (same architecture "
            "trained on the car training drives); car_learned_head_crossdomain is "
            "the pedestrian pipeline end to end, zero-shot, pedestrian normaliser "
            "included. Three different models, three tokens, no synonyms.",
        "population": "curves and percentiles come from the dense stride; anything "
            "inferential comes from the non-overlap mask, and both counts are "
            "published per arm. A percentile printed without its count and basis "
            "inherits the unstated-conditioning defect before anyone reads it.",
        "the_oracle_is_not_automatically_an_upper_bound": "a truth-derived anchor "
            "is only an oracle if the truth is of the QUANTITY the model needs. Read "
            "<corpus>__oracle_finding, which is generated from this run's numbers, "
            "before writing the words 'upper bound' about either corpus. The signed "
            "per-rung gaps are in the cache and neither corpus's sign may be "
            "paraphrased from the other's.",
        "nan_crossing": "a NaN in first_horizon_below_coverage_atNN_s or "
            "first_horizon_outside_nsq_band_s PRINTS as 'coverage holds across every "
            "rung swept', never as an absent sentence.",
    }}, sort_keys=True)

    out["corpora"] = np.array(["pedestrian (ULISS)", "car (comma2k19)",
                               "car configuration shift (comma2k19 hi-rate)"],
                              dtype=object)
    out["arms"] = np.array(arm_tokens, dtype=object)
    out["arm_denotes"] = json.dumps({
        "WHAT AN ARM IS IN THIS CACHE":
            "a FORECASTER, and its numbers are DISPLACEMENT errors over a horizon. "
            "In 09p_case_study the same tokens (cv, classical, the head) denote a "
            "FILTER RUN scored by POSITION error over a gap. No printed line, table "
            "or caption may place a number from one beside a number from the other "
            "under the same token without naming both caches.",
        "hold": "predicts no motion; the floor a predictor must clear. It has NO "
                "state source, so it has no oracle twin and needed no reseed.",
        "stationary": "Ch7 stationary model rolled forward. Its MEAN is identical to "
                      "hold's BY CONSTRUCTION -- a stationary model started from a "
                      "zero displacement predicts zero displacement -- so the two "
                      "arms differ only in the covariance they claim, and the "
                      "identical error columns are an identity rather than a "
                      "coincidence.",
        "cv": "Ch7 constant velocity rolled forward from the tracker posterior",
        "ca": "Ch7 constant acceleration rolled forward from the tracker posterior",
        "singer": "Ch7 Singer model at the validation-selected correlation time",
        "ct": "Ch7 coordinated turn with the ALONG-TRACK process noise of MP-R12 "
              "(prediction.core.AlongTrackCoordinatedTurn), tuned on the along-track "
              "projection of the tracker's own acceleration",
        "learned_head": "the Ch9 forecast head. Pedestrian: over the FROZEN Ch8 "
                        "backbone. Car: MP-R8's primary arm, FROZEN pedestrian "
                        "backbone plus a car-trained head and a car normaliser.",
        "learned_head_carbackbone": "MP-R8 item 1's FALLBACK arm, car only: the same "
            "~43k-parameter architecture trained on the car training drives, with a "
            "head over it. Present because the pre-registered floor failed, and it "
            "is what separates 'the frozen pedestrian backbone carries no car "
            "signal' from 'a small inertial forecaster does not work on a car'.",
        "learned_head_crossdomain": "car only: the PEDESTRIAN pipeline end to end, "
            "zero-shot, pedestrian normaliser included.",
        "oracle_*": "the bare rung's twin, seeded from a backward difference of the "
                    "REFERENCE and tuned on the reference's velocity. It names a DIET, "
                    "not a verdict: whether it bounds its bare twin from above is a "
                    "MEASUREMENT, published per corpus as oracle_is_an_upper_bound and "
                    "as the generated <corpus>__oracle_finding. On the pedestrian "
                    "corpus it is measurably WORSE than the bare arm, so the phrase "
                    "'upper bound' is retired here (MP-R18 item 1).",
    }, sort_keys=True)
    out["horizons_s"] = np.asarray(ladder, float)
    out["h_short_s"], out["h_long_s"] = float(H_SHORT_S), float(H_LONG_S)
    out["wiring_horizon_s"] = float(C.WIRING_HORIZON_S)
    out["bare_arms"] = np.array(BARE_ARMS + ("learned_head",), dtype=object)
    out["oracle_arms"] = np.array(ORACLE_ARMS, dtype=object)
    out["singer_tau_ladder_s"] = np.asarray(SINGER_TAU_LADDER_S, float)
    # kept for a single-corpus reader that would otherwise reach for a bare key
    out["holdout_level"] = blocks["ped"]["holdout_level"]
    out["truth_grade"] = ("ped: " + blocks["ped"]["truth_grade"] + " | car and "
                          "carshift: " + blocks["car"]["truth_grade"])
    out["diet_warning"] = DIET_WARNING
    # THE SCORED COUNT, NOT THE OFFERED ONE. `per_record` holds the anchors this
    # emitter HANDED to the scorer; `score_horizons` then admits only those whose
    # LONGEST horizon still lands inside the reference, so 1015 offered pedestrian
    # anchors became 1000 scored. The span used to print the offered number while the
    # arrays carried the scored one, which is a cache disagreeing with its own prose.
    n_ped, n_car, n_shift = (int(out[f"{c}_{BARE_ARMS[0]}__n_forecasts_dense"])
                             for c in ("ped", "car", "carshift"))
    out["span"] = (
        f"THREE POPULATIONS, ONE CACHE, SEPARATED BY ARM-TOKEN PREFIX. "
        f"ped_: ULISS held-out subject S2, routes "
        f"{', '.join(blocks['ped']['labels'])} "
        f"({blocks['ped']['holdout_level']}-level holdout), {n_ped} dense forecasts "
        f"per arm against a 2-D foot-mounted reference that is NOT survey truth. "
        f"car_: comma2k19 shard 0, {len(blocks['car']['labels'])} held-out segments "
        f"across 2 drives inside the homogeneous low-rate logging group "
        f"({blocks['car']['holdout_level']}), {n_car} dense forecasts per arm "
        f"against comma's own vision-aided pose, a PSEUDO-truth. carshift_: the "
        f"{len(blocks['carshift']['labels'])} high-rate segments of the same vehicle "
        f"and driver, a DISCLOSED CONFIGURATION-SHIFT arm, {n_shift} dense forecasts "
        f"per arm, never pooled into car_. Anchors on the make_windows grid at "
        f"{L.EVAL_STRIDE_S:g} s stride, each anchor one window length after its "
        f"window start ({blocks['ped']['window_n_samples']} samples = "
        f"{blocks['ped']['window_s_exact']:.4f} s on ULISS, "
        f"{blocks['car']['window_n_samples']} = "
        f"{blocks['car']['window_s_exact']:.4f} s on the low-rate car group, "
        f"{blocks['carshift']['window_n_samples']} = "
        f"{blocks['carshift']['window_s_exact']:.4f} s on the high-rate group); "
        f"horizons {list(ladder)} s; bare arms tracker-fed and oracle_ arms "
        f"reference-fed, each rung tuned once on its corpus's validation record"
        + (" -- SMOKE ARM, no number from it may be printed" if FAST else ""))
    # The counts a reader meets in the span PROSE, declared so the mechanical gate can
    # tell a population from a sample rate. Nothing here is a count of forecasts.
    out["span_integers_not_counts"] = np.array(
        [50, 52], dtype=int)      # window lengths in SAMPLES (MP-R16), not populations
    out["is_a_measurement"] = not FAST
    return out


def _sha(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_prov(d: dict) -> Path:
    """The provenance sidecar protocol section 6 requires. Reader-facing attribution
    is owed by BOTH corpora because both render printed numbers, so both datasets are
    CITED and not merely mentioned in a comment."""
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "core.py",
               here.parent / "prediction" / "scoring.py",
               here.parent / "prediction" / "head.py",
               here.parent / "prediction" / "corpora.py",
               here.parent / "prediction" / "tracker_ext.py",
               here.parent / "sim" / "motion.py",
               here.parent / "sim" / "tracker.py",
               here.parent / "sim" / "learned_motion.py",
               here.parent / "prediction" / "configs" / "09p_forecast.yaml"]
    arms = [str(a) for a in d["arms"]]
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        # RW2-R7: every car number here was computed from fixes whose time is
        # the loader-corrected validity time. Quoted from the loader, once.
        "gnss_fix_time": CO.car_fix_time_disclosure(),
        "span": d["span"],
        "definitions": json.loads(str(d["definitions"])),
        "how_to_read": json.loads(str(d["how_to_read"])),
        "arm_denotes": json.loads(str(d["arm_denotes"])),
        "holdout_level": {c: str(d[f"{c}__holdout_level"])
                          for c in ("ped", "car", "carshift")},
        "truth_grade": str(d["truth_grade"]),
        "corpora": [str(c) for c in d["corpora"]],
        "data_source": {
            "kind": "real",
            "datasets": ["ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB)",
                         "comma2k19 (Schafer et al. 2018)"],
            "licence": "Etalab Open Licence 2.0 (ULISS); MIT (comma2k19)",
            "cite": ["fu2023uliss", "comma2k19"],
            "attribution_note": "this cache renders printed numbers for BOTH "
                                "corpora, so both datasets are owed a reader-facing "
                                "\\cite; a % src comment does not discharge it",
        },
        "model": {
            "backbone": "07_motion_model (Ch8, FROZEN, never rewritten)",
            "consumed_checkpoints": json.loads(str(d["consumed_checkpoints"])),
            "consumed_checkpoint_weights": json.loads(
                str(d["consumed_checkpoint_weights"])),
            "weight_hash_note": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged -- this arc did exactly that three times and every state_dict came back bit-identical. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
            "consumed_checkpoints_per_corpus": {
                c: json.loads(str(d[f"{c}__consumed_checkpoints"]))
                for c in ("ped", "car", "carshift")},
            "checkpoint_hash_note":
                "MP-R18 item 8. A trained checkpoint carries its metadata INSIDE the "
                ".pt (Chapter 8's convention) and has no .prov.json of its own, so "
                "every artifact that consumes one records its SHA256 here. A "
                "filename is not a version.",
            "head_checkpoints": {c: json.loads(str(d[f"{c}__head_checkpoints"]))
                                 for c in ("ped", "car", "carshift")},
            "head_seed_selection": "median validation NLL across 5 seeds",
            "car_floor": json.loads(str(d["car_floor"])),
        },
        "tuning": {c: {"bare": json.loads(str(d[f"{c}__tuning_bare"])),
                       "oracle": json.loads(str(d[f"{c}__tuning_oracle"])),
                       "singer_tau_s": float(d[f"{c}__singer_tau_s"]),
                       "singer_tau_sweep_val_fde_p50_m":
                           json.loads(str(d[f"{c}__singer_tau_sweep_val_fde_p50_m"]))}
                   for c in ("ped", "car", "carshift")},
        "causal_margin_s": {c: {
            "analytic": json.loads(str(d[f"{c}__anchor_frame_causal_margin_s"])),
            "measured": json.loads(
                str(d[f"{c}__anchor_frame_causal_margin_measured_s"]))}
            for c in ("ped", "car", "carshift")},
        "headline_numbers": SC.scalars_matching(d, HEADLINE_FAMILIES),
        "headline_definitions": SC.family_definitions(HEADLINE_FAMILIES, d),
        "headline_note":
            "EVERY quantity this chapter's KEY blocks name is here, not only the P50: "
            "the agents who fill the [FILL] slots read this file and have no shell, so "
            "a number that lives only in the .npz is a number they cannot quote. "
            "Selected by key PATTERN from the cache itself, so it cannot claim a key "
            "the artifact does not have and cannot go stale when an arm is added. "
            "Series longer than four elements stay in the .npz.",
        "diet_warning": str(d["diet_warning"]),
        "source_sha256": {str(p_.relative_to(root)): _sha(p_)
                          for p_ in sources if p_.exists()},
        "is_a_measurement": bool(d["is_a_measurement"]),
    }
    out = Path(DATA_DIR) / f"{NAME}.prov.json"
    prov["emission"] = SC.emission_stamp()        # MP-R21: emission id at emit time
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span(NAME, d)
    np.savez(Path(DATA_DIR) / f"{NAME}.npz", **d)
    print(f"wrote {Path(DATA_DIR) / (NAME + '.npz')}")
    print(f"wrote {write_prov(d)}")
    print(f"\nspan: {d['span']}\n")
    h = d["horizons_s"]
    arms = [str(a) for a in d["arms"]]
    for corpus in ("ped", "car", "carshift"):
        mine = [a for a in arms if a.startswith(corpus + "_")
                and not a[len(corpus) + 1:].startswith("oracle_")]
        oracles = [a for a in arms if a.startswith(corpus + "_oracle_")]
        print(f"--- {corpus}: {int(d[[k for k in d if k.startswith(corpus + '__n_')][0]])} "
              f"records, {int(d[mine[0] + '__n_forecasts_dense'])} dense / "
              f"{int(d[mine[0] + '__n_forecasts_nonoverlap'])} non-overlapping "
              f"anchors per arm")
        print(f"{'arm':>32} " + " ".join(f"{f'h={x:g}s':>16}" for x in h)
              + "   FDE P50/P90 m")
        for arm in mine + oracles:
            cells = [f"{d[S.cache_key(arm, 'fde', hk, 'p50_m')]:7.3f}/"
                     f"{d[S.cache_key(arm, 'fde', hk, 'p90_m')]:7.3f}" for hk in h]
            print(f"{arm:>32} " + " ".join(f"{c:>16}" for c in cells))
        print(f"{'arm':>32} " + " ".join(f"{f'h={x:g}s':>16}" for x in h)
              + "   over-confidence factor")
        for arm in mine + oracles:
            cells = [f"{d[S.cache_key(arm, 'overconfidence_factor', hk, 'value')]:9.3f}"
                     for hk in h]
            print(f"{arm:>32} " + " ".join(f"{c:>16}" for c in cells))
        print()
    print("MP-R8 car floor (evaluated on the VALIDATION drive by 09p_train_head): "
          f"frozen-backbone arm passed = {bool(d['car_floor_passed_frozen_backbone'])}"
          + (f", car-backbone fallback arm passed = "
             f"{bool(d['car_floor_passed_car_backbone'])}"
             if "car_floor_passed_car_backbone" in d else ""))
    if FAST:
        print("\nSMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
