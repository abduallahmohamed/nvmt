"""Calibration constants measured on VALIDATION records only (RW3-J5, protocol A2 §11.5).

Two constants that scored arms APPLY were measured on the held-out records (protocol
§0 F2): Chapter 8's over-confidence factor (20.588, `07_window_autocorr`, the test
subject's windows) and Chapter 9's head inflation (`09p_horizon` per-anchor errors on
the test records). Evaluating calibration ON test is correct; APPLYING a factor fitted
on test to a scored arm is the leak. This module is where the validation twins are
measured, and its one structural rule is that a test-split record id cannot reach a
calibration function: every public entry point resolves the test split ITSELF (the
caller cannot pass a narrower one) and raises before touching data.

ONE ESTIMATOR PER CONSTANT (the 2026-07 lesson). The estimators here are the published
ones, not re-implementations of their idea:

* `nsq_over_dof` is `07_learned_model.py`'s `nis_like.mean() / 2` (l.777-781) and its
  still/moving split (`_still_tail_and_onset`, l.480-518), on truth-frame residuals
  over the model-frame per-axis sigma. A test pins that it reproduces the committed
  `07_window_autocorr` value on the test windows to floating tolerance.
* `inflation_from_per_axis` is the body of `prediction.dropout.measured_inflation`,
  which now calls it, so the horizon (test) path and the validation path share one
  function and cannot drift.
"""
from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np

from sim import metrics as MET


class CalibrationLeak(ValueError):
    """A held-out (scored) record reached a calibration function."""


# --------------------------------------------------------------------------
# the split guard
# --------------------------------------------------------------------------

def scored_record_ids(corpus: str) -> frozenset:
    """Every record id a scored arm is EVALUATED on, for one platform.

    Resolved here, never passed in, so no caller can hand a calibration function a
    split that forgot a record. Pedestrian: the Ch8 test subject (`L.TEST_TRACKS`) and
    the Ch9 split file's test records (the same three, checked). Car: the six held-out
    lo_rate segments AND the five carshift segments, which are scored too.
    """
    if corpus in ("ped", "pedestrian"):
        from sim import learned_motion as L
        from . import head as HD
        return frozenset(L.TEST_TRACKS) | frozenset(HD.resolve_split("pedestrian").test)
    if corpus in ("car", "carshift"):
        from . import rungs as RG
        return (frozenset(RG.corpus_spec("car")["test_labels"])
                | frozenset(RG.corpus_spec("carshift")["test_labels"]))
    raise ValueError(f"unknown corpus {corpus!r}")


def assert_calibration_records(corpus: str, labels: Iterable[str]) -> tuple:
    """Raise `CalibrationLeak` if any of `labels` is a scored (test) record."""
    labels = tuple(str(x) for x in labels)
    if not labels:
        raise ValueError("a calibration needs at least one record")
    leaked = sorted(set(labels) & scored_record_ids(corpus))
    if leaked:
        raise CalibrationLeak(
            f"{corpus}: {leaked} are scored records; a constant an arm APPLIES must be "
            "measured on validation records only (RW3-J5). The test-derived value exists "
            "only as a `__testcal` sensitivity key, read from its committed cache.")
    return labels


# --------------------------------------------------------------------------
# Chapter 8: the over-confidence factor of the learned window increment
# --------------------------------------------------------------------------

def nsq_over_dof(pred_truth_frame: np.ndarray, true_truth_frame: np.ndarray,
                 sigma_axis: np.ndarray, true_speed_ms: np.ndarray, *,
                 still_speed_ms: float = MET.STILL_SPEED_MS) -> dict:
    """`07_learned_model`'s estimator, verbatim in arithmetic.

    nsq_i = sum_axes (pred - true)^2 / sigma^2 (2 dof); factor = mean(nsq) / 2.
    The still/moving partition uses the `_still_tail_and_onset` form (sigma clamped at
    1e-12), whose two halves are genuine partitions of the pooled mean.
    """
    pred = np.asarray(pred_truth_frame, float)
    true = np.asarray(true_truth_frame, float)
    sig = np.asarray(sigma_axis, float)
    if sig.ndim == 1:
        sig = np.stack([sig, sig], axis=1)
    nsq = ((pred - true) ** 2 / sig ** 2).sum(axis=1)                 # l.777
    nsq_part = ((pred - true) ** 2 / np.maximum(sig, 1e-12) ** 2).sum(axis=1)
    still = np.asarray(true_speed_ms, float) < float(still_speed_ms)
    return {
        "nsq_mean": float(nsq.mean()),
        "factor": float(nsq.mean() / 2.0),
        "still": float(nsq_part[still].mean() / 2.0) if still.any() else float("nan"),
        "moving": float(nsq_part[~still].mean() / 2.0) if (~still).any() else float("nan"),
        "n_windows": int(nsq.size),
        "n_still": int(still.sum()),
        "n_moving": int((~still).sum()),
    }


def score_windows_for_nsq(model, norm, ws, device: str = "cpu") -> dict:
    """Model predictions on one WindowSet, framed exactly as `07_learned_model._score`
    frames them (both rotated to the truth frame by the window's own yaw)."""
    from sim import learned_motion as L
    mean, sig = L.predict(model, ws, norm, device)
    pred = L.to_truth_frame(mean, ws.frame_yaw_rad)
    true = L.to_truth_frame(ws.y, ws.frame_yaw_rad)
    return {"pred": pred, "true": true, "sigma": sig,
            "speed": np.asarray(ws.true_speed_ms, float)}


def ped_windows(labels: Sequence[str]):
    """Non-overlapping 1 s windows (`L.EVAL_STRIDE_S`), the stride the Ch8 factor was
    measured at, built through the one shared ULISS loader path."""
    from sim import learned_motion as L
    from sim.cache import DATA_DIR
    tracks = MET.load_uliss_battery_tracks(DATA_DIR / "07_uliss_tracks_real.npz",
                                           clip_to_imu=True, target_fs_hz=L.INPUT_FS_HZ,
                                           tracks=list(labels))
    return L.make_windows({k: tracks[k] for k in labels}, window_s=L.WINDOW_S,
                          stride_s=L.EVAL_STRIDE_S, nominal_fs_hz=L.INPUT_FS_HZ)


def overconfidence_val(model, norm, labels: Sequence[str], device: str = "cpu") -> dict:
    """The Ch8 recalibration factor on VALIDATION windows. Raises on a test id."""
    labels = assert_calibration_records("ped", labels)
    ws = ped_windows(labels)
    s = score_windows_for_nsq(model, norm, ws, device)
    out = nsq_over_dof(s["pred"], s["true"], s["sigma"], s["speed"])
    out["labels"] = labels
    return out


# --------------------------------------------------------------------------
# Chapter 9: the head's independence inflation
# --------------------------------------------------------------------------

def inflation_from_per_axis(err: np.ndarray, sig: np.ndarray, track: np.ndarray, *,
                            bandwidths=(5, 10, 20), min_windows: int = 8) -> dict:
    """The tapered (Bartlett) long-run variance inflation from per-anchor signed
    per-axis errors at ONE horizon, computed per record and then averaged so no lag
    crosses a concatenation seam. The body of `dropout.measured_inflation`."""
    err = np.asarray(err, float)
    sig = np.asarray(sig, float)
    track = np.asarray(track, dtype=object).astype(str)
    rows, per_record = [], {}
    for label in dict.fromkeys(track.tolist()):
        sel = track == label
        if int(sel.sum()) < min_windows:
            continue
        r = MET.window_error_correlation(err[sel], sig[sel],
                                         max_lag=min(30, int(sel.sum()) - 3),
                                         bandwidths=bandwidths)
        rows.append(np.asarray(r["rho_demeaned"], float))
        per_record[label] = {"lag1_rho_demeaned": float(r["lag1_rho_demeaned"]),
                             "n_windows": int(r["n_windows"])}
    if not rows:
        raise ValueError("no record long enough to measure a correlation")
    n = min(len(r) for r in rows)
    rho = np.mean([r[:n] for r in rows], axis=0)
    sweep = MET.inflation_bandwidth_sweep(rho, bandwidths)
    return {
        "lag1_rho_demeaned": float(rho[1]) if rho.size > 1 else float("nan"),
        "factor_by_bandwidth": {int(b): float(v) for b, v in sweep.items()},
        "factor": float(sweep[max(bandwidths)]),
        "bandwidths": tuple(int(b) for b in bandwidths),
        "per_record": per_record,
    }


def head_inflation_val(corpus: str, labels: Sequence[str], *, fast: bool = False,
                       horizon_s: float = None, bandwidths=(5, 10, 20)) -> dict:
    """The 09p_horizon head scorer run on VALIDATION records, then the inflation.

    Same windows (`rungs.windows_per_record`), same anchors (one window length after
    each window start), same head bundle (`09p_horizon._head_bundle`, imported, not
    copied), same scorer (`scoring.score_horizons` via `09p_horizon._score`) and the
    same per-axis arrays (`HorizonScores.as_dict`). Raises on a test id.
    """
    from . import core as C
    labels = assert_calibration_records(corpus, labels)
    hz = horizon_module()
    horizon_s = C.WIRING_HORIZON_S if horizon_s is None else float(horizon_s)
    blk = score_head_records(corpus, labels, fast=fast)
    h = np.asarray(blk["horizons_s"], float)
    k = int(np.flatnonzero(np.isclose(h, horizon_s))[0])
    out = inflation_from_per_axis(blk["err_per_axis_m"][:, k, :],
                                  blk["pred_sigma_axis_m"][:, k, :], blk["track"],
                                  bandwidths=bandwidths)
    out.update(horizon_s=horizon_s, labels=labels, n_anchors=int(blk["track"].size),
               head_checkpoint=blk["head_checkpoint"])
    del hz
    return out


def horizon_module():
    """`book/code/09p_horizon.py` as a module (read-only use of a pinned emitter)."""
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "09p_horizon.py"
    spec = importlib.util.spec_from_file_location("_p09_horizon", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def score_head_records(corpus: str, labels: Sequence[str], *, fast: bool = False) -> dict:
    """Per-anchor head scores on `labels`, pooled the way 09p_horizon pools them.

    NOT a calibration function (no guard): it is the scorer, and a test runs it on the
    test records to prove it reproduces 09p_horizon's committed arrays bit for bit.
    `fast` must match the NVMT_FAST the horizon module was imported under."""
    import os
    from sim import learned_motion as L
    from . import core as C
    from . import head as HD
    from . import rungs as RG
    if (os.environ.get("NVMT_FAST") == "1") != bool(fast):
        raise RuntimeError("fast flag disagrees with NVMT_FAST; the head bundle reads "
                           "the env at import")
    hz = horizon_module()
    ladder = tuple(C.HORIZON_LADDER_S)
    spec = RG.corpus_spec("car" if corpus == "carshift" else corpus, fast=fast)
    records = RG.load_records(corpus, labels)
    ws_by_label, tracks = RG.windows_per_record(records, frame_sign=spec["frame_sign"])
    backbone_ped, norm_ped, _ = L.load_checkpoint(HD.backbone_path(fast=fast))
    heads = hz._head_bundle(corpus, backbone_ped, norm_ped)
    bb, head, norm, hcfg, _hrec, name, _paths = heads["learned_head"]
    scores = []
    for rec in records:
        ws = ws_by_label[rec.label]
        anchors = hz._anchors_for(ws, rec.label)
        f = HD.head_forecaster(bb, head, norm, hcfg, windows=ws)
        scores.append(hz._score(rec, ws, tracks, "learned_head", f, anchors))
    pooled = hz._pool(scores, ladder)
    d = pooled.as_dict(arm=f"{corpus}_learned_head")
    return {"horizons_s": np.asarray(ladder, float),
            "err_per_axis_m": np.asarray(d["err_per_axis_m"], float),
            "pred_sigma_axis_m": np.asarray(d["pred_sigma_axis_m"], float),
            "track": np.asarray(pooled.track, dtype=object).astype(str),
            "t_anchor_s": np.asarray(d["t_anchor_s"], float),
            "head_checkpoint": name}


__all__ = ["CalibrationLeak", "assert_calibration_records", "head_inflation_val",
           "inflation_from_per_axis", "nsq_over_dof", "overconfidence_val",
           "ped_windows", "score_head_records", "score_windows_for_nsq",
           "scored_record_ids"]
