"""Train the Ch9 forecast head over the frozen Chapter 8 backbone
(`sec:mp-recurrent`, `ch:motion-prediction`).

    python3 book/code/09p_train_head.py                 # pedestrian, full, 5 seeds
    python3 book/code/09p_train_head.py car             # car head, MP-R8 + MP-R16
    python3 book/code/09p_train_head.py car_own_backbone  # MP-R8's fallback arm
    NVMT_FAST=1 python3 book/code/09p_train_head.py     # smoke, 1 seed

EMITTER SCRIPTS LIVE FLAT AT `book/code/09p_*.py` (MAESTRO RULING MP-R11),
beside the `prediction/` package that holds the library code, exactly as
`10_timing_fusion.py` sits beside `timing/`. The reason is a gate, not taste:
every source-scanning gate in `tests/test_cache_discipline.py` globs
`CODE_DIR.glob("*.py")`, so a script inside the package directory would be
invisible to all of them.

WHAT THIS TRAINS, AND WHAT IT DOES NOT
--------------------------------------
It trains a small multilayer perceptron that reads the Chapter 8 temporal
convolutional network's pooled window embedding and emits, per rung of the
ratified horizon ladder, a displacement mean and a per-axis log-sigma. The
backbone is FROZEN and is never written: Chapter 8 quotes one model everywhere,
and a second set of weights wearing its name is the drift that rule forbids.

No new large model is trained here (MP-R4 item 4). The corpus is about half an
hour across two subjects.

THE PROTOCOL GOVERNS EVERY CHOICE BELOW
---------------------------------------
`agent-system/briefs/2026-09-17-motion-prediction-protocol.md`, with the split
read from its machine-readable sibling at run time rather than copied here:

* the SPLIT is by subject, read from the protocol file. `train_head` refuses a
  full-size run while that file marks it provisional.
* the SEED RULE is a five-seed battery with the MEDIAN seed selected by
  VALIDATION negative log-likelihood, never by test. The full spread is
  published and the best seed is never quoted.
* the LEAKAGE guards run before training, not after: the backbone's fitted
  tracks, the head's own fitted tracks, and the window-interval overlap.
* the CAUSAL MARGIN of the anchored frame is measured from each track's own
  truth step and published, because a guard whose result is not in the artifact
  cannot be audited later.

WHAT IT WRITES
--------------
The head checkpoint beside the backbone, plus a JSON run record next to it. It
does NOT write a book cache: the printed numbers of this chapter come from the
scoring emitters, which read this checkpoint, and one artifact has one writer.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prediction import corpora as CO                       # noqa: E402
from prediction import core as C                           # noqa: E402
from prediction import head as HD                          # noqa: E402
from prediction import scoring as S                        # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from prediction.core import HORIZON_LADDER_S               # noqa: E402
from sim import learned_motion as L                        # noqa: E402
from sim import metrics as MET                             # noqa: E402
from sim.cache import DATA_DIR                             # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""

# `pedestrian` (ULISS, held out by SUBJECT) or `car` (comma2k19, held out by DRIVE
# inside one logging configuration). One script, two domains, because the training
# recipe, the seed rule, the guards and the run record are identical and a second
# script would be a second place for them to drift.
DOMAIN = (sys.argv[1] if len(sys.argv) > 1
          else os.environ.get("NVMT_DOMAIN", "pedestrian")).strip().lower()
if DOMAIN not in ("pedestrian", "car", "car_own_backbone"):
    raise SystemExit("domain is 'pedestrian', 'car' or 'car_own_backbone', not "
                     f"{DOMAIN!r}")
IS_CAR = DOMAIN in ("car", "car_own_backbone")

TRACKS_CACHE = "07_uliss_tracks_real.npz"

# MP-R8 item 1, pre-registered in protocol section 7.1 BEFORE any car number
# existed, and printed in the chapter whichever way it goes. Read from the ratified
# split JSON rather than retyped, so this script cannot hold a second copy of a
# threshold somebody else ratified.
FLOOR_HORIZON_S = 2.0
FLOOR_CV_FACTOR = 1.25

# Every number below comes from `prediction/configs/09p_forecast.yaml`, not from
# a literal here (protocol section 6). The FAST arm overrides only the keys it
# names, so the smoke run cannot silently diverge on a parameter nobody listed.
CFG = HD.load_config()
_HEAD = dict(CFG["head"])
if FAST:
    _HEAD.update(CFG["fast"])

SEEDS = tuple(_HEAD["seeds"])
EPOCHS = int(_HEAD["epochs"])
MSE_EPOCHS = int(_HEAD["mse_epochs"])
TRAIN_STRIDE_S = float(_HEAD["train_stride_s"])
VAL_STRIDE_S = float(_HEAD["eval_stride_s"])
DEVICE = str(_HEAD["device"])
LADDER = tuple(CFG["horizons_s"])
# Two homes for one value is one home too many. The module constant is what the
# library rolls out and scores with; the YAML is what this experiment declares.
# If they ever disagree the run stops, rather than the library and the artifact
# describing different ladders.
if LADDER != tuple(HORIZON_LADDER_S):
    raise SystemExit(f"the config ladder {LADDER} disagrees with "
                     f"prediction.core.HORIZON_LADDER_S {HORIZON_LADDER_S}; "
                     "one of them is stale and no run should choose between them")




def _load(tracks_wanted, stride_s):
    path = Path(DATA_DIR) / TRACKS_CACHE
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing. It is the committed prepared ULISS cache; "
            "see book/code/README.md for how it is built.")
    tracks = MET.load_uliss_battery_tracks(path, clip_to_imu=True,
                                           target_fs_hz=L.INPUT_FS_HZ,
                                           tracks=tuple(tracks_wanted))
    ws = L.make_windows(tracks, window_s=L.WINDOW_S, stride_s=stride_s)
    return tracks, ws


def _pedestrian_inputs():
    """ULISS: the split, the windows and the frozen backbone, exactly as the
    committed pedestrian checkpoint was produced. Unchanged by the car addition."""
    split = HD.resolve_split("pedestrian")
    backbone_path = HD.backbone_path(fast=FAST)
    backbone, norm, meta = L.load_checkpoint(backbone_path)
    HD.assert_no_backbone_leak(meta, split.test, split=split)
    tracks_tr, ws_tr = _load(split.train, TRAIN_STRIDE_S)
    tracks_va, ws_va = _load(split.val, VAL_STRIDE_S)
    return dict(split=split, guard_split=split, backbone=backbone,
                backbone_path=backbone_path, norm=norm, norm_fitted_on="Chapter 8's "
                "training subjects, loaded with the frozen backbone",
                consumed=[backbone_path],
                tracks_tr=tracks_tr, ws_tr=ws_tr, tracks_va=tracks_va, ws_va=ws_va,
                window_s=L.WINDOW_S, extra={})


def _train_car_backbone(ws_tr, ws_va, norm):
    """MP-R8 item 1's FALLBACK: the SAME architecture Chapter 8 trained, fitted on
    the car training drives instead of the walking ones.

    It exists to separate two readings of a failed floor that look identical in a
    table. "The frozen pedestrian backbone carries no car signal" and "a small
    inertial forecaster does not work on a car" are different claims with different
    consequences, and only running both can tell them apart.

    `sim.learned_motion.train_model` is CALLED, not reimplemented: this must be the
    same architecture, the same two-stage schedule and the same early-stopping rule
    as the pedestrian backbone, or the comparison measures the training recipe.
    """
    runs = []
    for seed in SEEDS:
        cfg = L.TrainConfig(epochs=EPOCHS, mse_epochs=MSE_EPOCHS, seed=seed,
                            device=DEVICE)
        model, res = L.train_model(ws_tr, ws_va, norm, cfg)
        runs.append((seed, model, res, cfg))
        print(f"  backbone seed {seed}: val NLL {res.val_nll:.6f} over "
              f"{res.epochs_run} epochs, {res.n_params} parameters")
    order = sorted(range(len(runs)), key=lambda i: runs[i][2].val_nll)
    seed, model, res, cfg = runs[order[len(order) // 2]]
    print(f"selected car-backbone seed {seed} (median validation NLL of "
          f"{[round(r[2].val_nll, 4) for r in runs]})")
    path = Path(DATA_DIR) / f"{HD.BACKBONE_CKPT_CAR}{SUFFIX}.pt"
    L.save_checkpoint(path, model, norm, cfg, {
        "corpus": "comma2k19 (car)", "seed": seed,
        "seeds": list(SEEDS),
        "val_nll_per_seed": [r[2].val_nll for r in runs],
        "n_params": res.n_params,
        "train_tracks": list(np.unique(np.asarray(ws_tr.track, dtype=object))),
        "val_tracks": list(np.unique(np.asarray(ws_va.track, dtype=object))),
        "why": "MP-R8 item 1 fallback: the frozen pedestrian backbone's car head "
               "missed the pre-registered floor, so the same architecture is "
               "trained on the car training drives and BOTH arms are reported",
        "smoke": bool(FAST), "is_a_measurement": not FAST})
    print(f"wrote {path.name}")
    return model, res, path


def _car_inputs(own_backbone: bool = False):
    """comma2k19: the MP-R16 split resolved to segment tokens inside the homogeneous
    low-rate group, windowed at THAT group's own decimated rate.

    The backbone is the FROZEN PEDESTRIAN one (MP-R8 item 1). What is new on this side
    is the normaliser: the protocol normalises per sensor triad from the TRAINING
    SPLIT ONLY, and a car's acceleration band is nothing like a walker's, so the car
    head is fed car-normalised windows. Using the pedestrian statistics instead would
    put the car stream several standard deviations outside the range the frozen
    backbone was ever shown, which is a different experiment and not the one MP-R8
    ordered. The pedestrian normaliser still ships in the checkpoint's record, because
    the zero-shot cross-domain arm of `09p_horizon` is the pedestrian pipeline
    end to end and needs it.
    """
    split_drives = HD.resolve_split("car")
    z = CO.load_car_cache()
    split = CO.car_token_split(z, split_drives)
    ped_backbone_path = HD.backbone_path(fast=FAST)
    _, ped_norm, meta = L.load_checkpoint(ped_backbone_path)
    # The pedestrian backbone never saw a car at all, so the cross-corpus leak guard
    # is vacuous; it is still run over the head's OWN split, which is not.
    HD.assert_no_backbone_leak({}, split.test, split=split)

    recs_tr = [CO.load_car_record(z, tok) for tok in split.train]
    recs_va = [CO.load_car_record(z, tok) for tok in split.val]
    ws_tr, tracks_tr = CO.windows_for_records(recs_tr, stride_s=TRAIN_STRIDE_S,
                                              frame_sign=CO.CAR_FRAME_SIGN)
    ws_va, tracks_va = CO.windows_for_records(recs_va, stride_s=VAL_STRIDE_S,
                                              frame_sign=CO.CAR_FRAME_SIGN)
    norm = L.Normaliser.fit(ws_tr.x)
    backbone_extra = {}
    if own_backbone:
        backbone, bb_res, backbone_path = _train_car_backbone(ws_tr, ws_va, norm)
        backbone_extra = {"car_backbone_val_nll": float(bb_res.val_nll),
                          "car_backbone_n_params": int(bb_res.n_params),
                          "car_backbone_checkpoint": backbone_path.name,
                          "backbone_corpus": "comma2k19 (car), trained here"}
    else:
        backbone, _, _ = L.load_checkpoint(ped_backbone_path)
        backbone_path = ped_backbone_path
        backbone_extra = {"backbone_corpus": "ULISS (pedestrian), FROZEN (MP-R8 "
                                             "item 1 primary arm)"}
    timebase = {r.label: CO.timebase_report(r) for r in recs_tr + recs_va}
    return dict(split=split, guard_split=split, backbone=backbone,
                backbone_path=backbone_path,
                consumed=[backbone_path, ped_backbone_path], norm=norm,
                norm_fitted_on="the car TRAINING segments only "
                               f"({len(split.train)} segments, "
                               f"{len(ws_tr)} windows)",
                tracks_tr=tracks_tr, ws_tr=ws_tr, tracks_va=tracks_va, ws_va=ws_va,
                window_s=float(ws_tr.window_s),
                extra={"drive_split": split_drives.as_dict(),
                       "segment_split": split.as_dict(),
                       "config_group": "lo_rate_gyro",
                       "window_n_samples": int(round(ws_tr.window_s * ws_tr.fs_hz)),
                       "window_s_exact": float(ws_tr.window_s),
                       "window_fs_hz": float(ws_tr.fs_hz),
                       "pedestrian_normaliser": ped_norm.as_dict(),
                       "timebase_report": timebase,
                       # RW2-R7: the floor below runs the tracker on these fixes.
                       "gnss_fix_time": CO.car_fix_time_disclosure(z),
                       **backbone_extra,
                       "val_records": [r.label for r in recs_va]})


def _car_floor(backbone, head, norm, cfg, recs_va):
    """MP-R8 item 1 / protocol section 7.1, evaluated on the VALIDATION drive and
    never on test.

    Both conditions run through `prediction.scoring.score_horizons`, the one
    evaluator, with the SAME tracker-fed diet MP-R17 fixes for `09p_horizon`, so the
    floor is not measured under a diet the published table does not use.
    """
    blob = json.loads(HD.PROTOCOL_SPLIT_JSON.read_text())["car"]["floor"]
    h_floor = float(blob["horizon_s"])
    conds = " ".join(blob["conditions"])
    if str(FLOOR_CV_FACTOR) not in conds or abs(h_floor - FLOOR_HORIZON_S) > 1e-9:
        raise SystemExit("the ratified floor in the split JSON and this script "
                         f"disagree: JSON says {blob}, script says "
                         f"h={FLOOR_HORIZON_S} factor={FLOOR_CV_FACTOR}")
    ladder = tuple(cfg.horizons_s)
    rows, per_arm = {}, {}
    cv_kw = None
    for rec in recs_va:
        res = CO.run_tracker(rec, dict(CO.COMMA_CAR_CFG))
        anchor = CO.tracker_anchor(res)
        vel, dt = CO.tracker_velocity_for_tuning(res)
        if cv_kw is None:
            cv_kw = C.tune_rung_q("cv", vel, dt)
        # ONE window set per record. Every segment's clock starts at zero, so a
        # pooled set has colliding window starts and `head_forecaster` would answer
        # an anchor from ANOTHER segment's window -- the same inertial samples scored
        # against a different segment's future.
        ws_one, _ = CO.windows_for_records([rec], stride_s=VAL_STRIDE_S,
                                           frame_sign=CO.CAR_FRAME_SIGN)
        anchors = np.sort(np.asarray(ws_one.t_start_s, float)) + float(ws_one.window_s)
        truth_t = np.asarray(rec.truth_t_s, float)
        truth_p = np.asarray(rec.truth_pos_m, float)
        for arm, forecaster in (
                ("hold", C.hold_forecaster(ladder, dim=2, sigma_m=1.0)),
                ("cv", C.classical_forecaster("cv", anchor=anchor,
                                              horizons_s=ladder, dim=2,
                                              model_kwargs=cv_kw)),
                ("learned_head", HD.head_forecaster(backbone, head, norm, cfg,
                                                    windows=ws_one))):
            sc = S.score_horizons(truth_t, truth_p, forecaster, horizons_s=ladder,
                                  anchors_s=anchors, model_name=arm,
                                  track_label=rec.label)
            k = int(np.flatnonzero(np.isclose(np.asarray(ladder, float), h_floor))[0])
            per_arm.setdefault(arm, []).append(np.asarray(sc.fde_m, float)[:, k])
    for arm, chunks in per_arm.items():
        rows[arm] = float(np.percentile(np.concatenate(chunks), 50))
    beats_hold = rows["learned_head"] < rows["hold"]
    within_cv = rows["learned_head"] <= FLOOR_CV_FACTOR * rows["cv"]
    return {
        "floor_horizon_s": h_floor,
        "floor_cv_factor": FLOOR_CV_FACTOR,
        "floor_evaluated_on": [r.label for r in recs_va],
        "floor_learned_head_fde_p50_m": rows["learned_head"],
        "floor_hold_fde_p50_m": rows["hold"],
        "floor_cv_fde_p50_m": rows["cv"],
        "floor_cv_tuning": cv_kw,
        "floor_beats_hold": bool(beats_hold),
        "floor_within_cv_factor": bool(within_cv),
        "floor_passed": bool(beats_hold and within_cv),
        "floor_state_source": CO.TRACKER_DIET,
        "floor_note": blob.get("calibration_is_not_in_the_floor", ""),
        "floor_on_failure": blob.get("on_failure", ""),
    }


def main() -> int:
    print(f"=== 09p_train_head domain={DOMAIN} FAST={FAST} ===")
    inp = (_pedestrian_inputs() if DOMAIN == "pedestrian"
           else _car_inputs(own_backbone=DOMAIN == "car_own_backbone"))
    split, guard_split = inp["split"], inp["guard_split"]
    backbone, backbone_path, norm = inp["backbone"], inp["backbone_path"], inp["norm"]
    ws_tr, ws_va = inp["ws_tr"], inp["ws_va"]
    tracks_tr, tracks_va = inp["tracks_tr"], inp["tracks_va"]
    window_s = float(inp["window_s"])

    print(f"split: {split.level}-level, provisional={split.provisional}")
    print(f"  source: {split.source}")
    print(f"  train {split.train}  val {split.val}  test {split.test}")
    print(f"backbone: {backbone_path.name}, embedding "
          f"{HD.embedding_dim(backbone)}, frozen")
    print(f"normaliser: fitted on {inp['norm_fitted_on']}")

    # Guard 2: no fitted window's interval may reach a held-out record.
    HD.assert_no_train_test_overlap(ws_tr, guard_split, h_max_s=max(LADDER),
                                    window_s=window_s)
    HD.assert_no_train_test_overlap(ws_va, guard_split, h_max_s=max(LADDER),
                                    window_s=window_s)

    # Guard 3, and its published number: the anchored frame's causal margin, from
    # each record's OWN truth step.
    y_tr, ok_tr, margins_tr = HD.forecast_targets(tracks_tr, ws_tr, LADDER,
                                                  window_s=window_s)
    y_va, ok_va, margins_va = HD.forecast_targets(tracks_va, ws_va, LADDER,
                                                  window_s=window_s)
    margins = {**margins_tr, **margins_va}
    # The formula is a claim about the code; the perturbation is a measurement of
    # it. Ship both (protocol section 1.4, required treatment item 1), because on
    # ULISS they disagree by one sample and the measurement is the one to believe.
    reaches = {}
    for label, tr in {**tracks_tr, **tracks_va}.items():
        tt = np.asarray(tr["t_s"], float)
        reaches[label] = HD.measure_course_reach_s(
            tt, np.asarray(tr["pos_m"], float)[:, :2],
            perturb_index=len(tt) // 2, smooth_s=window_s)
    print(f"anchor_frame_causal_margin_s (analytic): "
          f"{ {k: round(v, 4) for k, v in margins.items()} }")
    print(f"course_reach_measured_s (perturbation): "
          f"{ {k: round(v, 4) for k, v in reaches.items()} }")
    print(f"windows: {int(ok_tr.sum())} train (of {len(ws_tr)}), "
          f"{int(ok_va.sum())} val (of {len(ws_va)}) -- the dropped ones cannot "
          f"see {max(LADDER)} s of their own truth")

    import torch
    with torch.no_grad():
        e_tr = HD.window_embedding(backbone, torch.from_numpy(
            norm.apply(ws_tr.x[ok_tr]))).numpy()
        e_va = HD.window_embedding(backbone, torch.from_numpy(
            norm.apply(ws_va.x[ok_va]))).numpy()
    y_tr, y_va = y_tr[ok_tr], y_va[ok_va]

    runs = []
    for seed in SEEDS:
        cfg = HD.HeadConfig(horizons_s=tuple(LADDER), epochs=EPOCHS,
                            mse_epochs=MSE_EPOCHS, seed=seed)
        head, out = HD.train_head(backbone, e_tr, y_tr, e_va, y_va, cfg,
                                  split=guard_split, smoke=FAST)
        runs.append((seed, head, out, cfg))
        print(f"  seed {seed}: val NLL {out.val_nll:.6f} over {out.epochs_run} "
              f"epochs, {out.n_params} head parameters")

    # THE SEED RULE: median by VALIDATION negative log-likelihood, never by test.
    # The median rather than the minimum, because selecting the best seed reports
    # the luckiest run and this book prints what it would have deployed.
    order = sorted(range(len(runs)), key=lambda i: runs[i][2].val_nll)
    pick = order[len(order) // 2]
    seed, head, out, cfg = runs[pick]
    nlls = [r[2].val_nll for r in runs]
    print(f"selected seed {seed} (median validation NLL of "
          f"{[round(v, 4) for v in nlls]})")

    name = HD.HEAD_CKPT[DOMAIN]
    ckpt = Path(DATA_DIR) / f"{name}{SUFFIX}.pt"
    record = {
        "domain": DOMAIN,
        "seed": seed, "seed_selection": "median validation NLL across seeds",
        "seeds": list(SEEDS), "val_nll_per_seed": nlls,
        "val_nll": out.val_nll, "embed_dim": HD.embedding_dim(backbone),
        "horizons_s": list(LADDER),
        "backbone_checkpoint": backbone_path.name,
        "backbone_frozen": True,
        "split": split.as_dict(),
        "normaliser": norm.as_dict(),
        "normaliser_fitted_on": inp["norm_fitted_on"],
        "anchor_frame_causal_margin_s": margins,
        "course_reach_measured_s": reaches,
        "course_reach_measured_margin_s": {k: window_s - v
                                           for k, v in reaches.items()},
        "n_train_windows": int(ok_tr.sum()), "n_val_windows": int(ok_va.sum()),
        "train_stride_s": TRAIN_STRIDE_S, "val_stride_s": VAL_STRIDE_S,
        "window_s": window_s, "input_fs_hz": float(ws_tr.fs_hz),
        "output_form": "per rung: 2 means and 2 log-sigmas, a diagonal Gaussian "
                       "in the window-anchored frame (protocol 1.3)",
        "frame_note": "the anchored frame's yaw is the truth COURSE at the "
                      "window start, Chapter 8's convention and an OPTIMISTIC "
                      "stand-in for a deployed tracker's heading",
        "device": DEVICE,
        "config": "book/code/prediction/configs/09p_forecast.yaml",
        # MP-R18 item 8. A trained checkpoint carries its metadata INSIDE the .pt
        # (Chapter 8's convention), so every artifact that CONSUMES one records its
        # hash. This head consumed the backbone(s) below; a filename alone would not
        # have distinguished two checkpoints that differed by a real result.
        "consumed_checkpoints": HD.checkpoint_digests(inp["consumed"]),
        # The WEIGHT hash beside the file hash, so a later reader can tell a
        # metadata-only re-save of a backbone from a genuine retrain of it. This
        # record has been re-saved three times in one arc with the state_dict
        # bit-identical every time, which is precisely the case a file hash cannot
        # describe.
        "consumed_checkpoint_weights": HD.checkpoint_weight_digests(inp["consumed"]),
        "own_weight_sha256_note":
            "the head's OWN weight hash is written by the reader of this record, not "
            "here: a checkpoint cannot contain the hash of the file it is being "
            "written into. Consumers publish it under consumed_checkpoint_weights.",
        "smoke": bool(FAST),
        "is_a_measurement": not FAST,
        **inp["extra"],
    }
    if IS_CAR:
        z = CO.load_car_cache()
        recs_va = [CO.load_car_record(z, tok) for tok in split.val]
        floor = _car_floor(backbone, head, norm, cfg, recs_va)
        record.update(floor)
        verdict = "PASSED" if floor["floor_passed"] else "FAILED"
        print(f"\nMP-R8 car floor on the VALIDATION drive, "
              f"h={floor['floor_horizon_s']:g} s (P50 final displacement error):")
        print(f"  learned_head {floor['floor_learned_head_fde_p50_m']:.3f} m   "
              f"hold {floor['floor_hold_fde_p50_m']:.3f} m   "
              f"cv {floor['floor_cv_fde_p50_m']:.3f} m")
        print(f"  beats hold: {floor['floor_beats_hold']}   within "
              f"{FLOOR_CV_FACTOR}x cv: {floor['floor_within_cv_factor']}   "
              f"-> {verdict}")
        if not floor["floor_passed"]:
            print("  FLOOR FAILED. MP-R8's fallback applies: " +
                  floor["floor_on_failure"])

    HD.save_head_checkpoint(ckpt, head, cfg, record)
    # MP-R21 emission id goes in the JSON record ONLY, never into the checkpoint's own
    # metadata: a per-commit field inside the .pt would change the file hash on every
    # retrain even when the weights come back bit-identical.
    (Path(DATA_DIR) / f"{name}{SUFFIX}.run.json").write_text(
        json.dumps({**record, "emission": SC.emission_stamp()},
                   indent=2, sort_keys=True, default=str))
    print(f"wrote {ckpt.name} and {name}{SUFFIX}.run.json")
    if FAST:
        print("SMOKE RUN: stamped smoke=True. No number from it may be printed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
