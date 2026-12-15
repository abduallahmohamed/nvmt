"""Ch7 -- train and assess the case-study learned motion model
(`sec:mm-learned`, `sec:mm-uncertainty`, `sec:mm-assessment`, `sec:mm-case-study`).

Implements the chapter's MODEL SPEC. Train is REAL ULISS ONLY, split BY SUBJECT:
subject S1's first two walks train, S1's third validates and stops training, and all
three of subject S2's walks are the test set and are touched exactly once. No window
from a test track appears in training, which matters here more than it usually does
because training windows overlap at a 0.1 s stride -- any within-track split would
leak by construction.

The honest expectation, set by CH7-R4.8 before any number was produced: a small model
trained on half an hour of near-constant-velocity handheld walking SHOULD NOT beat a
well-tuned constant-velocity model in the bulk. That outcome confirms the chapter's
thesis rather than embarrassing it, and the interesting comparison is per speed
pocket and in the tail, not on an aggregate.

    python3 book/code/07_learned_model.py               # full, 5 seeds + ablations
    NVMT_FAST=1 python3 book/code/07_learned_model.py    # 1 seed, few epochs
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.stats import hypergeom

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import learned_motion as L                     # noqa: E402
from sim import metrics as M                            # noqa: E402
from sim import tracker as T                            # noqa: E402
from sim.cache import DATA_DIR, require_span  # noqa: E402
FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""

# THE SPLIT (CH7-R4.1 / R4.3, blocking). By subject, not by window. It lives in the
# package because the case study uses it too and the chapter quotes ONE model
# (CH7-R4.22); a local copy here would be free to drift from the one the case study
# reads. The median-seed model trained below is written to MODEL_CKPT and the case
# study LOADS it -- retraining "the same" model twice is exactly how two sections end
# up describing different weights.
TRAIN_TRACKS = L.TRAIN_TRACKS
VAL_TRACKS = L.VAL_TRACKS
TEST_TRACKS = L.TEST_TRACKS
MODEL_CKPT = "07_motion_model"

# The route caches the fair classical baseline needs, and the tracker tuning the
# chapter's own case study runs (CH7-R4.25). One filter run per track supplies the
# state the CV rung is fed; without it the rung reads the truth's velocity.
ROUTE_CACHES = {"S1_TEST_01": "06_uliss_track_real", "S1_TEST_02": "07_route_S1_T02_real",
                "S1_TEST_03": "07_route_S1_T03_real", "S2_TEST_04": "07_route_S2_T04_real",
                "S2_TEST_05": "07_route_S2_T05_real", "S2_TEST_06": "07_uliss_route_real"}
CH7_TRACKER_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1e-3,
                       accel_bias_rw=3e-3, gyro_bias_rw=5e-6)

DECILE = M.TAIL_DECILE          # the chapter's one tail definition, from the package

SEEDS = (0,) if FAST else (0, 1, 2, 3, 4)
EPOCHS = 12 if FAST else 200
MSE_EPOCHS = 4 if FAST else 10
CAPACITY_CHANNELS = (32,) if FAST else (16, 32, 64)
RATE_HZ = (50.0,) if FAST else (20.0, 50.0, 100.0, 200.0)


def _device():
    try:
        import torch
        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def _windows(fs_hz=L.INPUT_FS_HZ, window_s=L.WINDOW_S):
    """Windows for every split at one input rate. The inertial stream is
    anti-alias filtered down from the cached 200 Hz source by the single shared
    path in `sim.metrics.load_uliss_battery_tracks`, so no two rates in the
    ablation differ in how they were produced."""
    path = DATA_DIR / "07_uliss_tracks_real.npz"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} missing. Build it once with real data:\n"
            "    ULISS_ROOT=/path/to/Geoloc_ds022023 python3 book/code/dataset_groundwork.py")
    tracks = M.load_uliss_battery_tracks(path, clip_to_imu=True, target_fs_hz=fs_hz)
    out = {}
    for name, keys, stride in (("train", TRAIN_TRACKS, L.TRAIN_STRIDE_S),
                               ("val", VAL_TRACKS, L.TRAIN_STRIDE_S),
                               ("test", TEST_TRACKS, L.EVAL_STRIDE_S),
                               ("test_overlap", TEST_TRACKS, L.TRAIN_STRIDE_S)):
        out[name] = L.make_windows({k: tracks[k] for k in keys},
                                   window_s=window_s, stride_s=stride,
                                   nominal_fs_hz=fs_hz)
    return out


def _decay_text(c, max_lag=30):
    """A decay lag that never happened prints as what it is. `decay_lag` is None when
    the de-meaned correlation never enters the noise band inside `max_lag`, and the
    old max_lag+1 sentinel read as a measurement (CH7-R4.22)."""
    return f"{c['decay_lag']}" if c["decay_within_max_lag"] else f">{max_lag} (none)"


def _score(ws, pred_frame):
    """Per-window error in the truth frame, and the battery scalars derived from it.
    Scoring goes through `sim.metrics` so the learned model and the classical
    baselines are reduced by the SAME evaluator."""
    pred = L.to_truth_frame(pred_frame, ws.frame_yaw_rad)
    truth = L.to_truth_frame(ws.y, ws.frame_yaw_rad)
    err = np.linalg.norm(pred - truth, axis=1)
    sc = M.WindowScores(model="learned", t_start_s=ws.t_start_s,
                        duration_s=ws.window_s, pred_disp_m=pred,
                        true_disp_m=truth, err_m=err,
                        true_speed_ms=ws.true_speed_ms,
                        heading_change_deg=np.full(err.shape, np.nan))
    return sc


def train_seeds(w, device, channels=32, seeds=SEEDS, beta=0.0):
    """Train one model per seed; return every trained model with its result."""
    norm = L.Normaliser.fit(w["train"].x)          # TRAIN split statistics only
    runs = []
    for seed in seeds:
        cfg = L.TrainConfig(channels=channels, epochs=EPOCHS, mse_epochs=MSE_EPOCHS,
                            seed=seed, device=device, beta_nll=beta)
        model, res = L.train_model(w["train"], w["val"], norm, cfg)
        mean, sig = L.predict(model, w["test"], norm, device)
        sc = _score(w["test"], mean)
        s = sc.summary()
        runs.append({"seed": seed, "model": model, "res": res, "scores": sc,
                     "cfg": cfg, "sigma": sig, "p50": s.p50, "p90": s.p90,
                     "p99": s.p99, "val_nll": res.val_nll})
        print(f"    seed {seed}: val NLL {res.val_nll:+.3f}  test P50 {s.p50:.3f}  "
              f"P90 {s.p90:.3f} m  ({res.epochs_run} epochs)")
    return norm, runs


def _pool(by_track, name):
    """Pool per-track scores into one WindowScores, carrying the information diet
    forward so the pooled row cannot lose track of what its predictor was fed."""
    return M.WindowScores(
        model=name, duration_s=L.WINDOW_S,
        t_start_s=np.concatenate([s.t_start_s for s in by_track.values()]),
        pred_disp_m=np.concatenate([s.pred_disp_m for s in by_track.values()]),
        true_disp_m=np.concatenate([s.true_disp_m for s in by_track.values()]),
        err_m=np.concatenate([s.err_m for s in by_track.values()]),
        true_speed_ms=np.concatenate([s.true_speed_ms for s in by_track.values()]),
        heading_change_deg=np.concatenate([s.heading_change_deg
                                           for s in by_track.values()]),
        state_source=next(iter(by_track.values())).state_source)


def fair_states(track_names, back_s):
    """The Ch6 tracker's own state per track, for the fairly-fed classical rungs
    (CH7-R4.25). Same route caches and the same tuning the case study runs."""
    out = {}
    for name in track_names:
        run = T.run_route_cache(DATA_DIR / f"{ROUTE_CACHES[name]}.npz",
                                cfg=CH7_TRACKER_CFG)
        out[name] = M.tracker_state_source(
            run["t"], run["res"].vel, back_s=back_s,
            label=f"Ch6 tracker velocity at window start, acceleration from a "
                  f"{back_s:g} s backward difference of that estimate, "
                  f"from {ROUTE_CACHES[name]} (FAIR)")
    return out


def _halves(cut_err, errs, decile):
    """Split one shared window set by `cut_err`'s own upper `decile` and report each
    predictor's error in both halves. `errs` maps predictor name to its per-window
    error over the SAME windows, in the same order."""
    thr = float(np.percentile(cut_err, decile))
    tail = cut_err >= thr
    out = {"threshold_m": thr, "n_tail": int(tail.sum()), "n_bulk": int((~tail).sum())}
    for name, e in errs.items():
        bulk_p50 = float(np.percentile(e[~tail], 50))
        tail_p50 = float(np.percentile(e[tail], 50))
        out[f"{name}_p50_bulk_m"] = bulk_p50
        out[f"{name}_p50_tail_m"] = tail_p50
        out[f"{name}_p90_bulk_m"] = float(np.percentile(e[~tail], 90))
        out[f"{name}_p90_tail_m"] = float(np.percentile(e[tail], 90))
        # how much harder the tail is FOR THIS PREDICTOR. Under its own cut this is
        # inflated by construction; under the other predictor's cut it is not.
        out[f"{name}_tail_over_bulk_x"] = tail_p50 / bulk_p50 if bulk_p50 > 0 else float("nan")
    out["learned_over_cv_bulk_x"] = out["learned_p50_bulk_m"] / out["cv_p50_bulk_m"]
    out["learned_over_cv_tail_x"] = out["learned_p50_tail_m"] / out["cv_p50_tail_m"]
    out["learned_wins_tail"] = bool(out["learned_p50_tail_m"] < out["cv_p50_tail_m"])
    out["learned_wins_bulk"] = bool(out["learned_p50_bulk_m"] < out["cv_p50_bulk_m"])
    # A boolean reads as a verdict however thin the margin is, so the margin travels
    # with it. On this corpus a tail verdict inside a few per cent is inside the
    # seed-to-seed spread and is not a finding in either direction (R4.27(iii)).
    out["tail_margin_frac"] = abs(out["learned_p50_tail_m"] - out["cv_p50_tail_m"]) / \
        max(1e-9, out["cv_p50_tail_m"])
    out["bulk_margin_frac"] = abs(out["learned_p50_bulk_m"] - out["cv_p50_bulk_m"]) / \
        max(1e-9, out["cv_p50_bulk_m"])
    return out


def tail_split(test_tracks, model, norm, device, lb, states):
    """The chapter's thesis as a measurement: define the TAIL by a predictor's OWN
    error quantile (the Makansi operational definition, CH7-R4.26(ii)) and ask who
    wins each half.

    THE CUT IS MADE BOTH WAYS, and it has to be (R4.26(ii) as amended). A tail defined
    by one arm's own error quantile handicaps that arm by construction: the windows
    where a predictor happened to do worst are also the windows where it regresses
    toward its own mean, so ANY second predictor tends to look flatter there. Cutting
    by the baseline alone would therefore manufacture "the learned model wins the
    tail" out of regression to the mean. Cutting BOTH ways separates the two: each
    predictor's degradation on the OTHER's tail is unhandicapped, and the asymmetry
    between those two numbers is the finding.

    Both predictors go through ONE `score_windows` pass per track, so the two window
    sets are identical BY CONSTRUCTION. Matching two separate evaluations afterwards
    is what produced a 33-of-1011 overlap and nearly a conclusion drawn from four
    windows. The learned model runs here through `learned_predictor`, the DEPLOYABLE
    path -- its frame yaw comes from the same estimated velocity the baseline gets,
    not from the truth course -- so this is the pessimistic reading of the learned
    model and the tail result is measured against it."""
    cv_e, lr_e, sp = [], [], []
    cv_by_track, lr_by_track = {}, {}
    for k, tk in test_tracks.items():
        s_cv = M.score_windows(tk["t_s"], tk["pos_m"], M.cv_predictor(),
                               window_s=L.WINDOW_S, state_lookback_s=lb,
                               state_from=states[k], model_name="CV (fair)")
        s_lr = M.score_windows(
            tk["t_s"], tk["pos_m"],
            L.learned_predictor(model, norm, fs_hz=L.INPUT_FS_HZ,
                                frame_sign=L.ULISS_FRAME_SIGN, device=device),
            window_s=L.WINDOW_S, state_lookback_s=lb, state_from=states[k],
            accel_ms2=tk["accel_ms2"], gyro_rads=tk["gyro_rads"],
            imu_t_s=tk["imu_t_s"], model_name="learned (deployable frame)")
        if len(s_cv) != len(s_lr):                 # cannot happen; assert it anyway
            raise AssertionError(f"{k}: {len(s_cv)} CV windows vs {len(s_lr)} learned")
        # BOTH ARMS, ONE DIET. The tail verdict in this chapter reversed once because
        # the baseline was fed the tracker's state while the learned arm was still
        # taking its window frame yaw from a truth-derived velocity. A comparison
        # whose two arms ate differently is not a comparison, and the check is one
        # line, so it is made here rather than trusted.
        if s_cv.state_source != s_lr.state_source:
            raise AssertionError(
                f"{k}: the two arms were fed different states -- CV got "
                f"'{s_cv.state_source}' and the learned model got '{s_lr.state_source}'")
        cv_e.append(s_cv.err_m); lr_e.append(s_lr.err_m); sp.append(s_cv.true_speed_ms)
        cv_by_track[k] = s_cv; lr_by_track[k] = s_lr
    cv = np.concatenate(cv_e); lr = np.concatenate(lr_e); spd = np.concatenate(sp)
    errs = {"cv": cv, "learned": lr}
    by_cv = _halves(cv, errs, DECILE)
    by_learned = _halves(lr, errs, DECILE)
    cv_tail = cv >= by_cv["threshold_m"]
    lr_tail = lr >= by_learned["threshold_m"]
    out = {"n_windows": int(cv.size), "decile": DECILE,
           "definition": "tail = the upper decile of ONE predictor's own error over a "
                         "shared window set, cut BOTH ways (R4.26(ii) as amended); both "
                         "predictors scored in one pass, so the window sets are "
                         "identical by construction",
           "why_both_ways": "a tail cut by one arm's own error quantile handicaps that "
                            "arm through regression to the mean, so the other arm looks "
                            "flat there whether or not it is robust. The unhandicapped "
                            "numbers are each predictor's degradation on the OTHER's "
                            "tail, and the asymmetry between them is the result",
           "learned_path": "learned_predictor (deployable): window frame yaw from the "
                           "estimated velocity, not the truth course",
           "overall_cv_p50_m": float(np.percentile(cv, 50)),
           "overall_learned_p50_m": float(np.percentile(lr, 50)),
           "overall_cv_p90_m": float(np.percentile(cv, 90)),
           "overall_learned_p90_m": float(np.percentile(lr, 90)),
           "speed_p50_tail_ms": float(np.median(spd[cv_tail])),
           "speed_p50_bulk_ms": float(np.median(spd[~cv_tail])),
           "speed_p50_learned_tail_ms": float(np.median(spd[lr_tail])),
           "by_cv_cut": by_cv, "by_learned_cut": by_learned,
           # How much the two tails are the SAME windows -- reported against what
           # chance would give, because the raw count alone reads as independence and
           # the data does not show independence. Two subsets of size k drawn from n
           # share k^2/n by chance; the measured overlap runs above that, so a
           # MINORITY of windows really are hard for both models, and the honest
           # phrase is "largely disjoint", never "orthogonal" (ml-ai-expert, 2026-07-28).
           "tail_overlap_n": int((cv_tail & lr_tail).sum()),
           "tail_overlap_frac_of_cv_tail": float((cv_tail & lr_tail).sum()
                                                 / max(1, cv_tail.sum())),
           "tail_overlap_expected_by_chance": float(cv_tail.sum() * lr_tail.sum()
                                                    / cv.size),
           "tail_overlap_enrichment_x": float((cv_tail & lr_tail).sum()
                                              / max(1e-9, cv_tail.sum() * lr_tail.sum()
                                                    / cv.size)),
           "tail_overlap_p_hypergeom": float(
               hypergeom.sf(int((cv_tail & lr_tail).sum()) - 1, int(cv.size),
                            int(cv_tail.sum()), int(lr_tail.sum()))),
           "tail_disjoint_frac_of_cv_tail": float(1.0 - (cv_tail & lr_tail).sum()
                                                  / max(1, cv_tail.sum())),
           "both_arms_fair_fed": True,
           # THE SYMMETRIC READ: each predictor's tail/bulk degradation on the tail
           # the OTHER predictor defines -- neither number is self-selected
           "cv_degradation_on_learned_tail_x": by_learned["cv_tail_over_bulk_x"],
           "learned_degradation_on_cv_tail_x": by_cv["learned_tail_over_bulk_x"],
           "cv_degradation_own_cut_x": by_cv["cv_tail_over_bulk_x"],
           "learned_degradation_own_cut_x": by_learned["learned_tail_over_bulk_x"]}
    # ALREADY CHECKED AND REJECTED -- recorded so it is not rediscovered and printed
    # by someone who does not know it was examined. Sweeping the cut finds two places
    # where the learned model does win: the 95th and 99th percentiles of the CV
    # baseline's OWN error. Both are rejected, and not for being inconvenient: the cut
    # is defined by the arm being compared against (so that arm is handicapped there
    # by regression to the mean), it is the best of five cut points tried, and the
    # 99th percentile holds ELEVEN windows. The numbers are deliberately kept as prose
    # in one field rather than as scalar keys, because a scalar key is quotable and
    # this must not be quoted.
    wins = []
    for q in (75.0, 80.0, 90.0, 95.0, 99.0):
        m = cv >= np.percentile(cv, q)
        if np.percentile(lr[m], 50) < np.percentile(cv[m], 50):
            wins.append(f"{q:g}th (n={int(m.sum())}: learned "
                        f"{np.percentile(lr[m], 50):.3f} vs CV {np.percentile(cv[m], 50):.3f})")
    out["extreme_quantile_check"] = (
        "Cut swept at the 75/80/90/95/99th percentiles of BOTH predictors' errors. "
        "Under the learned model's own cut the CV baseline wins at every one. Under "
        "the CV baseline's own cut the learned model wins only at: "
        + ("; ".join(wins) if wins else "none")
        + ". REJECTED as a finding and not to be printed: the winning cuts are "
          "self-selected (defined by the arm being compared against, which regression "
          "to the mean handicaps on its own selection), they are the best of five cut "
          "points, and the extreme one holds a handful of windows. The chapter's "
          "definition is the upper decile, where the answer is the CV baseline.")
    # THE PER-POCKET TABLE, both arms on these same windows (CH7-R4.26(iv), task 23).
    # The chapter's other pocket table pairs `pockets_json` with
    # `cv_baseline_pockets_json`, and those two come from DIFFERENT window sets (the
    # learned arm from make_windows, the CV arm from score_windows: 1015 windows
    # against 1011) AND from different information diets. A pocket win read off that
    # pairing is not a comparison. These rows are the one both arms can be read from.
    cv_pool = _pool(cv_by_track, "CV (fair), shared windows")
    lr_pool = _pool(lr_by_track, "learned (deployable frame), shared windows")
    cvp = {r.label: r for r in M.speed_pockets(cv_pool)}
    lrp = {r.label: r for r in M.speed_pockets(lr_pool)}
    out["pockets_shared"] = {
        lab: {"n": int(cvp[lab].n),
              "cv_fair_p50_m": float(cvp[lab].p50_m),
              "learned_p50_m": float(lrp[lab].p50_m),
              "cv_fair_p90_m": float(cvp[lab].p90_m),
              "learned_p90_m": float(lrp[lab].p90_m),
              "adequately_populated": bool(cvp[lab].n >= 30),
              "learned_wins": bool(lrp[lab].p50_m < cvp[lab].p50_m)}
        for lab in cvp if cvp[lab].n}
    out["pockets_shared_learned_wins"] = sorted(
        lab for lab, r in out["pockets_shared"].items()
        if r["learned_wins"] and r["adequately_populated"])
    out["state_source_cv"] = cv_pool.state_source
    out["state_source_learned"] = lr_pool.state_source
    out["pockets_shared_note"] = (
        "both arms scored in ONE pass over identical windows and fed the same state; "
        "a pocket under 30 windows reports its count and is not a finding")
    # the headline keys keep the names the CV-cut result already published, so a
    # consumer reading them gets the same quantity it always did
    for k in ("threshold_m", "n_tail", "n_bulk", "cv_p50_bulk_m", "cv_p50_tail_m",
              "cv_p90_bulk_m", "cv_p90_tail_m", "learned_p50_bulk_m",
              "learned_p50_tail_m", "learned_p90_bulk_m", "learned_p90_tail_m",
              "learned_over_cv_bulk_x", "learned_over_cv_tail_x",
              "learned_wins_tail", "learned_wins_bulk",
              "tail_margin_frac", "bulk_margin_frac"):
        out[k] = by_cv[k]
    return out


def reverse_fold(tracks_all, device, lb):
    """Train on S2 and test on S1 -- the other half of the only fold this corpus
    supports (CH7-R4.23). Two subjects means exactly two folds, and a pocket result
    that appears in one and reverses in the other is a sample-size result, not a
    finding. Same spec, same protocol, same seeds, and the CV column is fed the same
    fair state as everywhere else."""
    trn, val, tst = ("S2_TEST_04", "S2_TEST_05"), ("S2_TEST_06",), TRAIN_TRACKS + VAL_TRACKS
    w = {"train": L.make_windows({k: tracks_all[k] for k in trn}, window_s=L.WINDOW_S,
                                 stride_s=L.TRAIN_STRIDE_S, nominal_fs_hz=L.INPUT_FS_HZ),
         "val": L.make_windows({k: tracks_all[k] for k in val}, window_s=L.WINDOW_S,
                               stride_s=L.TRAIN_STRIDE_S, nominal_fs_hz=L.INPUT_FS_HZ),
         "test": L.make_windows({k: tracks_all[k] for k in tst}, window_s=L.WINDOW_S,
                                stride_s=L.EVAL_STRIDE_S, nominal_fs_hz=L.INPUT_FS_HZ)}
    norm, runs = train_seeds(w, device)
    p50s = np.array([r["p50"] for r in runs])
    med = runs[int(np.argsort(p50s)[len(p50s) // 2])]
    sc = med["scores"]
    states = fair_states(tst, lb)
    cv_sc = _pool({k: M.score_windows(tracks_all[k]["t_s"], tracks_all[k]["pos_m"],
                                      M.cv_predictor(), window_s=L.WINDOW_S,
                                      state_lookback_s=lb, state_from=states[k],
                                      model_name="CV (fair)")
                   for k in tst}, "CV (fair), reverse fold")
    lp = {r.label: r for r in M.speed_pockets(sc)}
    cp = {r.label: r for r in M.speed_pockets(cv_sc)}
    # THE REVERSE FOLD GETS THE SAME TREATMENT AS THE FORWARD ONE (R4.30 made the
    # reversal a headline, so it has to survive the check that dissolved the tail win).
    # `sc` above is the make_windows path, whose TARGET frame is anchored on the truth
    # COURSE, while the CV column beside it is tracker-fed -- an asymmetric diet, and
    # in the forward fold that asymmetry alone was worth 0.438 -> 0.655. So the fold is
    # ALSO scored with both arms through one pass on the same state, and both readings
    # are published: a reversal that only exists under the asymmetric diet is not a
    # reversal.
    ts = tail_split({k: tracks_all[k] for k in tst}, med["model"], norm, device, lb, states)
    # This fold's tail verdict gets judged against THIS fold's seed spread. The median
    # seed shows the learned model ahead in the tail by well under a per cent, which is
    # a verdict a reader will quote and a margin that cannot support one -- so the same
    # per-seed check the forward fold gets is run here rather than borrowing the
    # forward fold's spread, which would be a cross-fold comparison of exactly the kind
    # R4.30 exists to stop (TracerFill2 flagged the bare boolean, 2026-07-28).
    seed_tail = []
    for r in runs:
        st = tail_split({k: tracks_all[k] for k in tst}, r["model"], norm, device, lb,
                        states)
        seed_tail.append({"seed": int(r["seed"]),
                          "cv_p50_tail_m": st["cv_p50_tail_m"],
                          "learned_p50_tail_m": st["learned_p50_tail_m"],
                          "learned_wins_tail": bool(st["learned_wins_tail"])})
    n_wins = sum(s["learned_wins_tail"] for s in seed_tail)
    spread = (max(s["learned_p50_tail_m"] for s in seed_tail)
              - min(s["learned_p50_tail_m"] for s in seed_tail))
    ts["seed_verdicts"] = seed_tail
    ts["n_seeds_learned_wins_tail"] = n_wins
    ts["n_seeds"] = len(seed_tail)
    ts["tail_seed_spread_m"] = float(spread)
    # the margin has to clear the spread of the thing that produced it
    ts["tail_verdict_within_seed_noise"] = bool(
        abs(ts["learned_p50_tail_m"] - ts["cv_p50_tail_m"]) < spread)
    print(f"  reverse-fold TAIL across seeds: learned wins in {n_wins} of "
          f"{len(seed_tail)}; margin on the median seed "
          f"{100 * ts['tail_margin_frac']:.1f}% against a seed spread of {spread:.3f} m "
          f"-> {'INSIDE the noise, not a finding' if ts['tail_verdict_within_seed_noise'] else 'outside the seed spread'}")
    return {"train_tracks": list(trn), "val_tracks": list(val), "test_tracks": list(tst),
            "seed": int(med["seed"]), "n_test_windows": int(len(sc)),
            "learned_p50_m": float(sc.summary().p50),
            "learned_p90_m": float(sc.summary().p90),
            "cv_fair_p50_m": float(np.percentile(cv_sc.err_m, 50)),
            "cv_fair_p90_m": float(np.percentile(cv_sc.err_m, 90)),
            "state_source": cv_sc.state_source,
            # the comparable pair, both arms deployable-framed on identical windows
            "learned_p50_m_deployable_frame": float(ts["overall_learned_p50_m"]),
            "learned_p90_m_deployable_frame": float(ts["overall_learned_p90_m"]),
            "cv_fair_p50_m_shared_windows": float(ts["overall_cv_p50_m"]),
            "cv_fair_p90_m_shared_windows": float(ts["overall_cv_p90_m"]),
            "learned_wins_shared_windows":
                bool(ts["overall_learned_p50_m"] < ts["overall_cv_p50_m"]),
            "truth_course_frame_advantage_p50_x":
                float(ts["overall_learned_p50_m"] / max(1e-9, sc.summary().p50)),
            "pockets_shared": ts["pockets_shared"],
            "pockets_shared_learned_wins": ts["pockets_shared_learned_wins"],
            "tail_split": {k: ts[k] for k in
                           ("n_windows", "cv_p50_bulk_m", "cv_p50_tail_m",
                            "learned_p50_bulk_m", "learned_p50_tail_m",
                            "learned_wins_tail", "tail_margin_frac",
                            "tail_seed_spread_m", "tail_verdict_within_seed_noise",
                            "n_seeds_learned_wins_tail", "n_seeds",
                            "tail_overlap_n",
                            "tail_overlap_expected_by_chance")},
            "pockets": {lab: {"n": int(lp[lab].n), "learned_p50_m": float(lp[lab].p50_m),
                              "cv_fair_p50_m": float(cp[lab].p50_m),
                              "sufficient": bool(lp[lab].n >= 30),
                              "note": "learned arm TRUTH-COURSE framed; see "
                                      "pockets_shared for the same-diet pairing"}
                        for lab in ("stationary", "slow walk", "walk", "brisk walk")}}



def _still_tail_and_onset(sc, sig) -> dict:
    """The worst single STANDING prediction, and the still->moving ONSET, with the
    counts that size them.

    Both are EXISTENCE PROOFS, not rates, and the counts are emitted so nobody converts
    one event into a frequency. On this corpus there is exactly ONE onset in the whole
    test set, and it is the worst-calibrated window of all of them -- which is worth
    knowing and is not a measured failure rate.
    """
    still = sc.true_speed_ms < M.STILL_SPEED_MS
    pred = np.linalg.norm(sc.pred_disp_m, axis=1)
    err = sc.err_m
    # ONE estimator, and it must be the SAME one the pooled `overconfidence_factor`
    # uses: PER-AXIS whitening, sum((e/sigma)^2) over axes -- the 2-dof chi-square, and
    # the Mahalanobis distance of a diagonal covariance. A first version used
    # |e| / ||sigma|| instead, which is a different statistic: sensor-fusion-expert
    # caught it by ARITHMETIC ALONE, without seeing the code, because a pooled value
    # (20.59) cannot lie outside both of its parts (0.27, 6.05) under one estimator.
    # It can under two. Per-regime factors are now genuine partitions of the pooled one.
    sig2 = np.asarray(sig, float)
    if sig2.ndim == 1:
        sig2 = np.stack([sig2, sig2], axis=1)
    nsq_all = ((sc.pred_disp_m - sc.true_disp_m) ** 2
               / np.maximum(sig2, 1e-12) ** 2).sum(axis=1)
    zs = np.sqrt(nsq_all)
    sg = np.linalg.norm(sig2, axis=1)
    t = np.asarray(sc.t_start_s, float)
    seam = np.r_[False, np.diff(t) < 0]
    onsets = [i for i in range(1, still.size)
              if still[i - 1] and not still[i] and not seam[i]]
    i_worst = int(np.argmax(np.where(still, pred, -np.inf)))
    out = {
        "still_worst_pred_disp_m": np.float64(pred[i_worst]),
        "still_worst_true_disp_m": np.float64(
            float(np.linalg.norm(sc.true_disp_m[i_worst]))),
        "still_worst_true_speed_ms": np.float64(float(sc.true_speed_ms[i_worst])),
        "still_worst_over_median_x": np.float64(pred[i_worst] / np.median(pred[still])),
        "still_worst_err_over_sigma": np.float64(zs[i_worst]),
        "still_worst_sigma_pctile_among_still": np.float64(
            100.0 * float((sg[still] < sg[i_worst]).mean())),
        "still_n_windows_basis": np.int64(int(still.sum())),
        "err_over_sigma_still_p50": np.float64(float(np.median(zs[still]))),
        "err_over_sigma_moving_p50": np.float64(float(np.median(zs[~still]))),
        "n_still_to_moving_onsets": np.int64(len(onsets)),
    }
    # PER REGIME, never pooled: the two halves fail in OPPOSITE directions (still
    # conservative, moving over-confident), so a single pooled over-confidence factor
    # describes neither and is dominated by the moving half plus the mean's tail
    # sensitivity. Requested by ml-ai-expert against a number of their own.
    nsq = zs ** 2
    # NAMED FOR THE QUANTITY, NOT A CONCLUSION -- and not by choice: naming these
    # `overconfidence_factor_{still,moving}` tripped the R4.33 gate within minutes,
    # because the still value is 0.27 and "overconfidence" asserts above 1. That is the
    # whole point of the split: the two regimes fail in OPPOSITE directions, so no
    # single directional name can cover both. Above 1 = over-confident, below 1 =
    # under-confident (conservative).
    out["nsq_over_dof_still"] = np.float64(float(nsq[still].mean() / 2.0))
    out["nsq_over_dof_moving"] = np.float64(float(nsq[~still].mean() / 2.0))

    if onsets:
        i = onsets[0]
        out["onset_err_over_sigma"] = np.float64(zs[i])
        out["onset_rank_among_all_windows"] = np.int64(int((zs > zs[i]).sum()) + 1)
        out["onset_n_windows_total"] = np.int64(int(zs.size))
        # THE LEAD TEST, and it REFUTES the lead. If the model's motion led the foot
        # reference by one window, scoring prediction[k] against truth[k+1] would
        # IMPROVE the fit at the onset. It degrades it threefold, so the early
        # prediction is not a timing offset. Published because the lead reading is
        # physically plausible (body-mounted input, foot-mounted truth) and will be
        # proposed again by anyone who has not run this.
        j = i - 1
        if j >= 0 and i + 1 < zs.size:
            # SAME per-axis estimator as the unshifted number it is compared against.
            # A first version divided by ||sigma|| here while the baseline used per-axis
            # whitening, so the "shift is worse" comparison was between two different
            # statistics -- the defect this whole round has been about, inside the key
            # that carries the refutation.
            e_sh = ((sc.pred_disp_m[j] - sc.true_disp_m[i]) ** 2
                    / np.maximum(sig2[j], 1e-12) ** 2).sum()
            out["onset_lead1_err_over_sigma"] = np.float64(float(np.sqrt(e_sh)))
            out["onset_unshifted_err_over_sigma"] = np.float64(zs[j])
            out["onset_pair_distance_frac_of_truth"] = np.float64(
                float((np.linalg.norm(sc.pred_disp_m[j]) + np.linalg.norm(sc.pred_disp_m[i]))
                      / max(np.linalg.norm(sc.true_disp_m[j])
                            + np.linalg.norm(sc.true_disp_m[i]), 1e-12)))
    # THE RANK-ONE WINDOW as named scalars. ml-ai-expert declined to print it while it
    # was only recomputable, which is the right instinct: a chapter should not print a
    # number a reader cannot audit from a key. It is the cleanest illustration of the
    # moving regime failing on its own -- no transition story available to explain it.
    i_w = int(np.argmax(zs))
    out["worst_window_err_over_sigma"] = np.float64(float(zs[i_w]))
    out["worst_window_pred_disp_m"] = np.float64(float(pred[i_w]))
    out["worst_window_true_disp_m"] = np.float64(
        float(np.linalg.norm(sc.true_disp_m[i_w])))
    out["worst_window_is_still"] = np.bool_(bool(still[i_w]))
    out["worst_window_is_transition_adjacent"] = np.bool_(
        bool((i_w > 0 and still[i_w - 1]) or (i_w + 1 < still.size and still[i_w + 1])))

    # frame-invariant lead check over the WHOLE corpus: displacement MAGNITUDE only,
    # because each window's vector target lives in its own course-anchored frame and
    # vectors from different windows cannot be added or compared directionally
    pm = np.linalg.norm(sc.pred_disp_m, axis=1)
    tm = np.linalg.norm(sc.true_disp_m, axis=1)
    blk = np.cumsum(seam)
    for lag in (-1, 0, 1):
        rs = []
        for b in np.unique(blk):
            mm = blk == b
            a, c = pm[mm], tm[mm]
            if lag > 0:
                a, c = a[:-lag], c[lag:]
            elif lag < 0:
                a, c = a[-lag:], c[:lag]
            if a.size > 10:
                rs.append(float(np.corrcoef(a, c)[0, 1]))
        out[f"pred_true_mag_corr_lag_{'m1' if lag < 0 else ('p1' if lag > 0 else '0')}"] = \
            np.float64(float(np.mean(rs)) if rs else np.nan)

    # THE OFF-BY-ONE CHECK, emitted rather than merely performed. The magnitude
    # correlation above peaks weakly at lag -1, and an exact one-window peak is the
    # shape an INDEXING OFFSET takes -- so the alignment is tested on ERROR, which is
    # what an offset would actually improve. It does not: lag 0 is the minimum, so
    # prediction[i] is scored against the truth of its own window and the correlation
    # peak is a weak artifact of two smooth autocorrelated series. Published so nobody
    # has to re-raise the question from the correlation numbers alone.
    for lag in (-1, 0, 1):
        es = []
        for b in np.unique(blk):
            mm = blk == b
            a, c = sc.pred_disp_m[mm], sc.true_disp_m[mm]
            if lag > 0:
                a, c = a[:-lag], c[lag:]
            elif lag < 0:
                a, c = a[-lag:], c[:lag]
            if a.shape[0] > 10:
                es.append(np.linalg.norm(a - c, axis=1))
        tag = "m1" if lag < 0 else ("p1" if lag > 0 else "0")
        out[f"err_p50_m_at_lag_{tag}"] = np.float64(
            float(np.median(np.concatenate(es))) if es else np.nan)
    return out

def main():
    device = _device()
    print(f"=== 07_learned_model (FAST={FAST}, device={device}) ===")
    w = _windows()
    print(f"windows: train {len(w['train'])} (stride {L.TRAIN_STRIDE_S} s), "
          f"val {len(w['val'])}, test {len(w['test'])} (non-overlapping)")
    print(f"split BY SUBJECT: train {TRAIN_TRACKS} / val {VAL_TRACKS} / "
          f"test {TEST_TRACKS} -- no test window in train")

    print("\n-- training (2-stage MSE -> Gaussian NLL) --")
    norm, runs = train_seeds(w, device)
    p50s = np.array([r["p50"] for r in runs])
    p90s = np.array([r["p90"] for r in runs])
    med = runs[int(np.argsort(p50s)[len(p50s) // 2])]
    # The test-independent selection rule, for comparison: the median VALIDATION NLL
    # never touches the test subject. Reported beside the seed actually used, because
    # "which model did you report" is a selection question and selection can leak.
    vnll = np.array([r["val_nll"] for r in runs])
    seed_by_val = runs[int(np.argsort(vnll)[len(vnll) // 2])]["seed"]
    print(f"  across {len(runs)} seeds: P50 median {np.median(p50s):.3f} "
          f"(spread {p50s.max() - p50s.min():.3f}), P90 median {np.median(p90s):.3f} "
          f"(spread {p90s.max() - p90s.min():.3f}); {med['res'].n_params} params, "
          f"stage-2 loss {med['res'].stage2_loss}")

    # The median-seed model IS the chapter's model: written out here, loaded by the
    # case study. Reporting a median across seeds and then running a differently
    # seeded model through the outage would be two models wearing one name.
    L.save_checkpoint(DATA_DIR / f"{MODEL_CKPT}{SUFFIX}.pt", med["model"], norm,
                      med["cfg"], {"train_tracks": list(TRAIN_TRACKS),
                                   "val_tracks": list(VAL_TRACKS),
                                   "test_tracks": list(TEST_TRACKS),
                                   "seed": int(med["seed"]),
                                   "seed_selection": "median test P50 across seeds",
                                   "out_dim": 2, "window_s": float(L.WINDOW_S),
                                   "input_fs_hz": float(L.INPUT_FS_HZ),
                                   "test_p50_m": float(med["p50"]),
                                   "val_nll": float(med["val_nll"])})
    print(f"  wrote the median-seed model to {MODEL_CKPT}{SUFFIX}.pt "
          f"(seed {med['seed']}) -- the case study loads THIS artifact")
    agree = ("they AGREE, so the reported model owes nothing to the test set"
             if seed_by_val == med["seed"] else
             "they DISAGREE: the reported model was selected using the test subject")
    print(f"  seed selection: median TEST P50 picks seed {med['seed']}; the "
          f"test-independent rule (median VAL NLL) picks seed {seed_by_val} -- {agree}")

    # the comparison that matters: the learned model against the tuned CV baseline,
    # on the SAME test windows, reduced by the SAME evaluator
    base = np.load(DATA_DIR / "07_baselines.npz", allow_pickle=True)
    sc = med["scores"]
    # The CV baseline scored on the SAME held-out tracks, through the SAME evaluator.
    # The all-six-track number in 07_baselines.npz is the right one for the classical
    # catalogue and the WRONG one to put beside a held-out-subject result: the two
    # would differ by which tracks they cover as much as by which model ran.
    # ...and fed the SAME diet a deployed filter would give it (CH7-R4.25): the Ch6
    # tracker's own velocity at each window start, never the truth's. The truth-fed
    # variant is scored too, as an explicitly oracle-labelled diagnostic, because the
    # gap between the two is larger than the gap between CV and the learned model.
    lb = float(base["tuned_lookback_s"])
    cv_by_track, cv_oracle_by_track = {}, {}
    cv_tracks = M.load_uliss_battery_tracks(
        DATA_DIR / "07_uliss_tracks_real.npz", clip_to_imu=True,
        target_fs_hz=L.INPUT_FS_HZ, tracks=list(TEST_TRACKS))
    states = fair_states(list(TEST_TRACKS), lb)
    for k, t in cv_tracks.items():
        cv_by_track[k] = M.score_windows(t["t_s"], t["pos_m"], M.cv_predictor(),
                                         window_s=L.WINDOW_S, state_lookback_s=lb,
                                         state_from=states[k], model_name="CV (fair)")
        cv_oracle_by_track[k] = M.score_windows(
            t["t_s"], t["pos_m"], M.cv_predictor(), window_s=L.WINDOW_S,
            state_lookback_s=lb, model_name="CV (ORACLE)")
    cv_sc = _pool(cv_by_track, "CV on the held-out subject (fair)")
    cv_oracle_sc = _pool(cv_oracle_by_track, "CV on the held-out subject (ORACLE)")
    cv_p50 = float(np.percentile(cv_sc.err_m, 50))
    cv_p90 = float(np.percentile(cv_sc.err_m, 90))
    cv_or_p50 = float(np.percentile(cv_oracle_sc.err_m, 50))
    cv_or_p90 = float(np.percentile(cv_oracle_sc.err_m, 90))
    print(f"\n-- learned vs the tuned CV baseline, BOTH on the held-out subject --")
    print(f"  learned          P50 {sc.summary().p50:.3f}  P90 {sc.summary().p90:.3f} m")
    print(f"  CV, tracker-fed  P50 {cv_p50:.3f}  P90 {cv_p90:.3f} m   <- the baseline")
    print(f"  CV, truth-fed    P50 {cv_or_p50:.3f}  P90 {cv_or_p90:.3f} m   "
          f"(ORACLE, {cv_p50 / cv_or_p50:.1f}x flattered; never quote as a baseline)")
    verdict = "BEATS" if sc.summary().p50 < cv_p50 else "does NOT beat"
    print(f"  -> the learned model {verdict} the fairly-fed CV at P50 "
          f"({cv_p50 / sc.summary().p50:.2f}x)")

    print()
    print(M.pocket_table_text(M.speed_pockets(sc),
                              "learned model, held-out subject S2, 1 s windows"))
    print()
    # NOT the same windows as the table above, and the counts say so: the learned arm
    # is scored on make_windows' set and this one on score_windows'. They are printed
    # together for orientation only -- the pocket comparison that is valid is the
    # shared-window table further down (task 23).
    print(M.pocket_table_text(M.speed_pockets(cv_sc),
                              "tuned CV baseline, FAIRLY FED -- a DIFFERENT window "
                              "set from the table above, do not pair the rows"))
    lp = {r.label: r for r in M.speed_pockets(sc)}
    cp = {r.label: r for r in M.speed_pockets(cv_sc)}
    op = {r.label: r for r in M.speed_pockets(cv_oracle_sc)}
    wins = [lab for lab in lp
            if lp[lab].n >= 30 and cp[lab].n >= 30 and lp[lab].p50_m < cp[lab].p50_m]
    print(f"\n  the learned model wins the ADEQUATELY POPULATED pocket(s): "
          f"{wins or 'none'} (floor 30 windows; a pocket below it is a sample size, "
          "not a finding)")
    print("  what truth-feeding was worth, per pocket (fair / ORACLE CV):")
    for lab in ("stationary", "slow walk", "walk", "brisk walk"):
        if cp[lab].n:
            print(f"     {lab:<12}{cp[lab].p50_m:7.3f} / {op[lab].p50_m:7.3f} m")

    # THE TAIL SPLIT: the chapter's thesis, cut BOTH ways (R4.26(ii) as amended)
    print("\n-- bulk vs tail, cut by EACH predictor's own error decile --")
    ts = tail_split(cv_tracks, med["model"], norm, device, lb, states)
    for title, key in (("cut by the FAIR CV's own decile", "by_cv_cut"),
                       ("cut by the LEARNED model's own decile", "by_learned_cut")):
        h = ts[key]
        print(f"  {title} (threshold {h['threshold_m']:.3f} m, n_tail {h['n_tail']}):")
        print(f"    {'half':<8}{'n':>6}{'fair CV':>10}{'learned':>10}   verdict")
        for half in ("bulk", "tail"):
            a, b = h[f"cv_p50_{half}_m"], h[f"learned_p50_{half}_m"]
            print(f"    {half:<8}{h['n_' + half]:>6}{a:>10.3f}{b:>10.3f}   "
                  f"{'LEARNED WINS' if b < a else 'CV wins'} ({b / a:.2f}x)")
    print(f"  SYMMETRIC READ (neither self-selected): CV degrades "
          f"{ts['cv_degradation_on_learned_tail_x']:.2f}x on the learned model's tail, "
          f"the learned model {ts['learned_degradation_on_cv_tail_x']:.2f}x on CV's; "
          f"self-selected they read {ts['cv_degradation_own_cut_x']:.2f}x and "
          f"{ts['learned_degradation_own_cut_x']:.2f}x, which is the handicap the cut "
          f"puts on whichever arm defines it")
    print(f"  the two tails share {ts['tail_overlap_n']} of {ts['n_tail']} windows "
          f"against {ts['tail_overlap_expected_by_chance']:.0f} by chance "
          f"({ts['tail_overlap_enrichment_x']:.1f}x enrichment, hypergeometric "
          f"p={ts['tail_overlap_p_hypergeom']:.1e}): "
          f"{100 * ts['tail_disjoint_frac_of_cv_tail']:.0f}% of the baseline's worst "
          f"windows are NOT the learned model's, so the failure modes are LARGELY "
          f"DISJOINT with a minority hard for both -- not orthogonal, which would "
          f"claim an independence this overlap refutes")
    print(f"  tail windows' speed p50 {ts['speed_p50_tail_ms']:.2f} vs bulk "
          f"{ts['speed_p50_bulk_ms']:.2f} m/s -- the tail is not a speed effect")
    print("\n-- per pocket, BOTH arms on the same windows and the same diet "
          "(the only pocket comparison this cache supports) --")
    print(f"  {'bucket':<13}{'n':>6}{'fair CV':>10}{'learned':>10}   verdict")
    for lab, r in ts["pockets_shared"].items():
        mark = ("learned wins" if r["learned_wins"] else "CV wins")
        if not r["adequately_populated"]:
            mark += f" (n={r['n']}, below the 30-window floor: not a finding)"
        print(f"  {lab:<13}{r['n']:>6}{r['cv_fair_p50_m']:>10.3f}"
              f"{r['learned_p50_m']:>10.3f}   {mark}")
    print(f"  adequately populated pockets the learned model wins: "
          f"{ts['pockets_shared_learned_wins'] or 'NONE'}")
    # Is the tail verdict stable across seeds, or is it inside the training noise?
    # The margin on the median seed is a few percent, which is the size of the spread
    # between seeds, so the question has to be asked rather than assumed either way.
    seed_verdicts = []
    for r in runs:
        st = tail_split(cv_tracks, r["model"], norm, device, lb, states)
        seed_verdicts.append({"seed": int(r["seed"]),
                              "cv_p50_tail_m": st["cv_p50_tail_m"],
                              "learned_p50_tail_m": st["learned_p50_tail_m"],
                              "learned_wins_tail": bool(st["learned_wins_tail"]),
                              "learned_wins_tail_by_own_cut":
                                  bool(st["by_learned_cut"]["learned_wins_tail"])})
    ts["seed_verdicts"] = seed_verdicts
    ts["n_seeds_learned_wins_tail"] = sum(v["learned_wins_tail"] for v in seed_verdicts)
    ts["n_seeds"] = len(seed_verdicts)
    print(f"  ACROSS SEEDS: the learned model wins the CV-cut tail in "
          f"{ts['n_seeds_learned_wins_tail']} of {ts['n_seeds']} seeds "
          + ", ".join(f"s{v['seed']}:{v['learned_p50_tail_m']:.3f}" for v in seed_verdicts)
          + f" against CV's {ts['cv_p50_tail_m']:.3f} -- a verdict that changes with the "
            "seed is not a finding about model classes")

    # uncertainty: is the reported sigma usable as an R?
    sig = med["sigma"]
    z = np.linalg.norm(L.to_truth_frame(med["scores"].pred_disp_m * 0
                                        + (med["scores"].pred_disp_m
                                           - med["scores"].true_disp_m),
                                        np.zeros(len(sc))), axis=1)
    nis_like = ((sc.pred_disp_m - sc.true_disp_m) ** 2 / sig ** 2).sum(axis=1)
    print(f"\n-- reported uncertainty (2 dof; a calibrated sigma gives mean ~2) --")
    print(f"  median sigma {np.median(sig):.3f} m, normalised squared error "
          f"mean {nis_like.mean():.2f}, P90 {np.percentile(nis_like, 90):.2f}")
    over = nis_like.mean() / 2.0
    print(f"  -> the raw network variance is {'OVER' if over > 1 else 'under'}-confident "
          f"by a factor of {over:.1f} in the mean; never ship it as R unrecalibrated")

    # ---------------------------------------------------------------------
    # correlation structure (eq:mm-inflation), to the frozen spec: Bartlett-tapered
    # Newey-West at several bandwidths, on WHITENED SIGNED PER-AXIS residuals in the
    # model's own window-anchored frame, emitted raw AND de-meaned, pooled as the
    # headline plus per-pocket as a mixture diagnostic.
    # ---------------------------------------------------------------------
    print("\n-- correlation structure of successive window errors --")
    mean_o, sig_o = L.predict(med["model"], w["test_overlap"], norm, device)
    sc_o = _score(w["test_overlap"], mean_o)
    corr = {}
    for tag, s_, sg, stride, consumed in (
            ("non-overlapping", sc, sig, L.EVAL_STRIDE_S, 60.0 / L.EVAL_STRIDE_S / 60.0 * 60.0),
            ("training stride", sc_o, sig_o, L.TRAIN_STRIDE_S, 60.0)):
        # signed per-axis errors in the MODEL frame, in metres (not the magnitude, and
        # not along/cross-track: the factor scales the model's own per-axis variances,
        # and along/cross-track is degenerate at rest)
        e_frame = (s_.pred_disp_m - s_.true_disp_m)
        c = M.window_error_correlation(e_frame, sg, max_lag=30, bandwidths=(5, 10, 20))
        c["stride_s"] = stride
        # the rate conversion uses increments CONSUMED per minute, not computed: at a
        # 0.1 s stride the computed count is 600 while a filter still consumes 60
        c["increments_consumed_per_min"] = 60.0
        c["bias_rate_m_per_min"] = M.bias_rate_m_per_min(c["bias_norm_m"], 60.0)
        corr[tag] = c
        f = c["factor_by_bandwidth"]
        print(f"  {tag:<16} stride {stride:.1f} s | lag-1 rho demeaned "
              f"{c['lag1_rho_demeaned']:+.3f} raw {c['lag1_rho_raw']:+.3f} | decay lag "
              f"{_decay_text(c)} | factor "
              + ", ".join(f"{v:.2f}@L={k}" for k, v in f.items()))
        print(f"                   bias |b| {c['bias_norm_m']:.4f} m -> "
              f"{c['bias_rate_m_per_min']:.2f} m/min (60 increments consumed/min); "
              f"plateau {c['plateau_raw']:.3f}, b/sigma cross-check "
              f"{c['bias_over_sigma_crosscheck']:.2f} "
              f"(+-{100 * c['bias_over_sigma_crosscheck_rel_se']:.0f} %)")

    print("\n-- per-pocket correlation (mixture diagnostic; read the decay lag first) --")
    pocket_corr = M.per_pocket_correlation(sc, sc.pred_disp_m - sc.true_disp_m, sig,
                                           min_windows=30, max_lag=30,
                                           bandwidths=(5, 10, 20))
    print(f"  {'bucket':<12}{'N':>5}{'decay':>12}{'rho1_dm':>9}{'rho1_raw':>9}"
          f"{'f@L=10':>8}{'var m2':>9}{'|b| m':>8}")
    for r in pocket_corr:
        if r["insufficient_data"]:
            print(f"  {r['label']:<12}{r['n_windows']:>5}   insufficient data "
                  f"(floor {r['min_windows']} windows)")
            continue
        print(f"  {r['label']:<12}{r['n_windows']:>5}{_decay_text(r):>12}"
              f"{r['lag1_rho_demeaned']:>+9.3f}{r['lag1_rho_raw']:>+9.3f}"
              f"{r['factor_by_bandwidth'][10]:>8.2f}"
              f"{np.mean(r['var_about_mean_m2_per_axis']):>9.4f}{r['bias_norm_m']:>8.4f}")

    # the beta-NLL negative check, with its statistics rather than as an assertion
    tail = M.tail_underfit_check(
        sc.err_m, sig, decile=90.0,
        loss_schedule=f"{MSE_EPOCHS} epochs MSE warm-up, then Gaussian NLL "
                      f"({med['res'].stage2_loss})")
    print("\n-- beta-NLL negative check (top decile of per-window error) --")
    print(f"  tail n={tail['n_tail']} above {tail['threshold_m']:.3f} m: error median "
          f"{tail['err_median_tail_m']:.3f} m vs bulk {tail['err_median_bulk_m']:.3f} "
          f"({tail['err_ratio_tail_to_bulk']:.2f}x); sigma median "
          f"{tail['sigma_median_tail_m']:.3f} vs {tail['sigma_median_bulk_m']:.3f} "
          f"({tail['sigma_ratio_tail_to_bulk']:.2f}x)")
    print(f"  normalised squared error: tail {tail['nsq_median_tail']:.2f} vs bulk "
          f"{tail['nsq_median_bulk']:.2f} -> ratio "
          f"{tail['nsq_ratio_tail_to_bulk']:.2f}")
    print(f"  {tail['reading']}")

    # OPTIONAL DIAGNOSTIC (Kalman): is the walking pockets' long correlation the SCALE
    # error's signature? A persistent scale error produces exactly a long-correlated
    # per-window error while moving. Divide the predictions by the fitted scale and
    # recompute; if the correlation collapses, that identifies it and links
    # sec:mm-uncertainty's second layer to sec:mm-assessment's scale metric.
    scale = M.scale_error(sc).ratio
    sc_rescaled = M.WindowScores(
        model="learned (scale-corrected)", t_start_s=sc.t_start_s,
        duration_s=sc.duration_s, pred_disp_m=sc.pred_disp_m / scale,
        true_disp_m=sc.true_disp_m,
        err_m=np.linalg.norm(sc.pred_disp_m / scale - sc.true_disp_m, axis=1),
        true_speed_ms=sc.true_speed_ms,
        heading_change_deg=np.full(len(sc), np.nan))
    print(f"\n-- is the walking correlation the scale error's signature? "
          f"(dividing predictions by the fitted scale {scale:.3f}) --")
    pocket_rescaled = M.per_pocket_correlation(
        sc_rescaled, sc_rescaled.pred_disp_m - sc_rescaled.true_disp_m, sig,
        min_windows=30, max_lag=30, bandwidths=(5, 10, 20))
    before = {r["label"]: r for r in pocket_corr}
    for r in pocket_rescaled:
        b = before.get(r["label"], {})
        if r["insufficient_data"] or b.get("insufficient_data", True):
            continue
        print(f"  {r['label']:<12} decay lag {_decay_text(b):>9} -> "
              f"{_decay_text(r):>9}"
              f" | factor@L=10 {b['factor_by_bandwidth'][10]:.2f} -> "
              f"{r['factor_by_bandwidth'][10]:.2f}")
    arrays_extra_scale = json.dumps(pocket_rescaled, default=float)

    arrays = {
        "span": ("ULISS: subject S1 tracks 01+02 TRAIN, S1 track 03 VALIDATION, subject "
                 "S2 tracks 04+05+06 TEST -- split BY SUBJECT, no test window in train. "
                 "Truth CLIPPED to the span where the inertial record also exists "
                 "(R4.16/R4.18). Every reported error is on the TEST subject only, and the "
                 "CV baseline quoted beside it is scored on those SAME windows"),
        "definitions": json.dumps({
            "frame": "gravity-aligned, window-anchored. INPUT rotated by the attitude "
                     "filter's own yaw at window start (drift cancels: same integration "
                     "in both terms); TARGET rotated by the truth COURSE at window start "
                     "(drift-free). Referencing the target to the filter's yaw does NOT "
                     "work here -- the device-yaw-minus-course angle VARIES by ~1692 deg "
                     "over one 347 s track. Position-only truth gives COURSE, not device "
                     "yaw, so that variation cannot be decomposed into filter drift versus "
                     "real re-orientation of the device relative to travel (4.9 deg/s would "
                     "be high for pure drift); either way a per-track constant offset cannot "
                     "absorb it and the network is left nothing to fit but zero",
            "course": "truth direction of travel, smoothed over one gait cycle, HELD "
                      "through stops (a course needs displacement, so it is undefined at "
                      "rest; dropping those windows would delete the standing-still "
                      "windows). This is an OPTIMISTIC stand-in for the heading a deployed "
                      "tracker supplies",
            "speed": "net displacement over the window divided by its duration (R4.15)",
            "correlation": "computed on WHITENED (per-axis, by the model's own predicted "
                           "sigma) SIGNED PER-AXIS residuals in the MODEL's window-anchored "
                           "frame -- never the error magnitude (non-negative, so its mean "
                           "is not a bias) and never along/cross-track (a rotating basis, "
                           "degenerate at rest). Emitted RAW and DE-MEANED: the gap between "
                           "them measures the pocket's mean error",
            "inflation_factor": "Bartlett-tapered Newey-West, 1 + 2*sum_l (1 - l/(L+1)) "
                                "rho_l, at bandwidths 5/10/20. The taper is KEPT for "
                                "positive semidefiniteness -- a rectangular sum on a noisy "
                                "rho can return a factor below one, which would DEFLATE "
                                "the covariance. Reported at several bandwidths because L "
                                "is a choice",
            "bias": "the SAMPLE MEAN is the primary estimator, in metres, on UN-whitened "
                    "per-axis errors. The plateau route (b/sigma = sqrt(P/(1-P))) is a "
                    "CROSS-CHECK from a different moment, with its own propagated relative "
                    "standard error; if the two disagree outside their intervals that is a "
                    "finding, not something to average",
            "bias_rate": "|b| times the increments the filter CONSUMES per minute (60), "
                         "not the number computed (600 at the 0.1 s training stride)",
            "pocket_floor": "pockets under 30 windows report insufficient_data rather than "
                            "a number",
            "scale_error": "per-track ratios and their spread; the finite-n "
                           "variance-of-a-sum machinery is deliberately NOT on this path "
                           "(R4.5)",
            "overconfidence_factor": (
                "mean normalised squared error divided by its 2-dof expectation. "
                "Operands are LIKE FOR LIKE (a chi-square statistic over the "
                "expectation of the same statistic), so the ratio is well posed. THE "
                "NAME IS VALID IN ONE DIRECTION ONLY: above 1 the model is "
                "over-confident, which is what happens here and why it is named that "
                "way, but BELOW 1 WOULD MEAN UNDER-CONFIDENCE -- a conservative "
                "covariance, not a well-calibrated one -- and the name would then be "
                "actively misleading. Check the value against 1 before quoting the "
                "name (R4.33)."),
            "still_directionality": (
                "position_drift_m_per_min over mean_path_m_per_min, both from "
                "sim.metrics.still_drift. DELIBERATELY MIXED-KIND and declared: a "
                "net-displacement rate over a path-length rate. It is a PERSISTENCE "
                "measure, NOT a quality measure -- near 0 the invented motion cancels, "
                "near 1 it all points one way, and a model can be badly wrong at either "
                "extreme. Numerator and denominator now use the SAME estimator (a mean "
                "of vectors over a mean of magnitudes), which is what puts it in [0,1] "
                "by the triangle inequality; it previously divided a mean by a MEDIAN "
                "and had no such bound. NOTE the denominator is NOT "
                "`hallucinated_path_m_per_min`, which stays a median by its own "
                "canonical definition."),
            "still_directionality_how_to_read": (
                "THE POOLED VALUE (0.0595) IS NOT A PROPERTY OF ANY STAND. The still "
                "windows are TWO stands on TWO DIFFERENT TEST TRACKS "
                "(`still_n_stands` = 2; 12 windows over ~11 s, and 44 over ~43 s), and "
                "`still_per_stand_directionality` = [0.765, 0.220]. The pooled number is "
                "BELOW BOTH, because pooling takes one vector mean over two stands whose "
                "own mean directions partly oppose -- a population-mixing artifact, not "
                "a measurement of how the model behaves while standing. Quote the "
                "per-stand values, or quote the pooled one only as a pooled quantity and "
                "say what it pools. "
                "WHAT SURVIVES is the PERSISTENCE, and it rests on TWO INDEPENDENT "
                "CONFIRMATIONS, not on a pair count. Both stands separately show high "
                "lag-1 alignment (`still_per_stand_lag1_cos` = [+0.815, +0.952]). The "
                "pooled +0.884 must NOT be described as measured over 54 pairs: those "
                "pairs come from two stands and carry exactly the within-stand "
                "autocorrelation they are measuring, which is the same reason n_eff is "
                "about 1.1. Cite the STAND count, never the pair count. So: at rest the "
                "predicted displacement is directionally persistent from window to "
                "window and wanders progressively rather than holding a bearing, "
                "observed on both available stands. That refutes 'close to "
                "directionless' outright, and it is the part a filter cares about -- "
                "persistent directions accumulate LINEARLY, independent ones as the "
                "square root of time. "
                "WHAT IS NOT MEASURED is the ratio itself. `still_n_eff` is about 1.1 "
                "per stand, so a stand's directionality is essentially ONE draw; never "
                "quote it without the effective count, and never as a model property. "
                "THE SPREAD IS ONE OUTLIER WINDOW, NOT INSTABILITY AND NOT DURATION. "
                "0.765 against 0.220 looks like a factor of 3.5 across two stands. Drop "
                "the single largest-magnitude window from each "
                "(`still_per_stand_directionality_trimmed1`) and they become 0.734 and "
                "0.707 -- close agreement. The long stand holds 42 windows at an "
                "essentially FIXED direction (median step 1.4 deg) plus two final "
                "predictions at 7x and 20x the median magnitude pointing about 178 deg "
                "the other way (`still_per_stand_max_over_median_mag` = [1.5, 19.9]); "
                "those two alone carry its ratio from 0.999 to 0.220. So the quantity IS "
                "stable across the two stands once the tail is separated, and any story "
                "about the BULK -- slow rotation, decorrelation with duration, isotropy "
                "-- is wrong. All three were proposed here and all three were refuted by "
                "this decomposition. "
                "THE OUTLIER WINDOWS ARE THE REAL RESULT AND THEY ARE NOT TRANSITIONS. "
                "The last window of that stand has a TRUE SPEED of 0.0003 m/s -- the "
                "platform is verifiably motionless -- while the model predicts 0.53 m, "
                "about twenty times its own typical standing prediction. That is a "
                "hallucination on a dead-still input, and it is the most consequential "
                "fact in the still pocket. It is invisible in the headline scalars by "
                "construction. The POOLED numbers: `hallucinated_path` is a MEDIAN and "
                "moves 1.5983 -> 1.5981 without that window (robust to it), while "
                "`mean_path` moves 2.3900 -> 1.8558, an inflation of **1.288x**. Their "
                "ratio, mean over median, is **1.4953** -- the pooled 1.5 the chapter "
                "prints, and itself a tail indicator. (An earlier revision said 1.6x "
                "here; that was the LONG STAND's own with/without ratio mislabelled as "
                "the pooled key's, which is a scope error of exactly the kind this "
                "entry warns about.) Report the tail separately; do not let a median "
                "hide it or a mean smear it. "
                "DO NOT reach for an independent-sample isotropic null either: 1/sqrt(n) "
                "assumes 56 independent directions and there are closer to one per "
                "stand. "
                "SWEPT ARC IS REFUTED AS THE CONTROLLING VARIABLE -- answered "
                "NEGATIVELY, not left open. The hypothesis was that directionality "
                "follows sin(T/2)/(T/2) in the swept arc T, so that short stops barely "
                "cancel and long ones do. The two stands sweep 180.6 and 189.6 deg -- "
                "essentially the SAME arc -- and their directionalities differ by 3.5x "
                "(0.765 vs 0.220), straddling the sinc prediction of 0.637 at 180 deg. "
                "Arc length does not control this quantity, and the corollary that a "
                "short stop costs more absolute error than a long one is withdrawn with "
                "it. Do not re-open either. "
                "HISTORICAL WARNING, because the artifact was seductive: an earlier "
                "revision of these keys took ARRAY ORDER for time order, paired the last "
                "window of one track with the first of another, and unwrapped across "
                "that join. It reported a 359 deg arc -- an apparently perfect "
                "full-circle closure that existed only in the concatenation -- and a "
                "story about motion that cancels by rotating exactly once. Neither stand "
                "does that."),
            "tail": "the upper decile (sim.metrics.TAIL_DECILE) of ONE predictor's own "
                    "error over a shared window set, cut BOTH ways. The arm that defines "
                    "the cut is handicapped on it by regression to the mean, so a tail "
                    "winner read off a single cut is an artifact of the cut; the "
                    "unhandicapped quantities are each predictor's degradation on the "
                    "OTHER's tail, and the tail_overlap keys say how much the two tails "
                    "are even the same windows",
            "err_p50_m_vs_deployable": "err_p50_m scores the model in its TRAINING "
                                       "frame, which make_windows anchors on the truth "
                                       "COURSE at the window start -- so the direction "
                                       "of travel is given and only the distance has to "
                                       "be predicted. That number is NOT comparable with "
                                       "a fairly-fed CV baseline, which has to produce a "
                                       "direction from an estimated velocity. The "
                                       "comparable pair is learned_p50_m_deployable_"
                                       "frame against cv_fair_p50_m_shared_windows",
            "information_diet": "BOTH arms are fed the same state at each window start -- "
                                "the Ch6 tracker's own velocity, never the truth's. This "
                                "matters for the LEARNED arm too and is easy to miss: "
                                "learned_predictor takes its window frame yaw from the "
                                "state it is handed, so a truth-fed state quietly gives "
                                "the network a truth-derived heading (worth 0.610 vs "
                                "0.655 m at P50, and it flipped the tail verdict)",
        }),
        "device": device, "seeds": np.array(SEEDS),
        "n_params": np.int64(med["res"].n_params),
        "channels": np.int64(32), "window_s": np.float64(L.WINDOW_S),
        "input_fs_hz": np.float64(L.INPUT_FS_HZ),
        "train_tracks": np.array(TRAIN_TRACKS), "val_tracks": np.array(VAL_TRACKS),
        "test_tracks": np.array(TEST_TRACKS),
        "n_train_windows": np.int64(len(w["train"])),
        "n_test_windows": np.int64(len(w["test"])),
        "err_p50_m": np.float64(sc.summary().p50),
        "err_p90_m": np.float64(sc.summary().p90),
        "err_p99_m": np.float64(sc.summary().p99),
        "seed_p50_m": p50s, "seed_p90_m": p90s,
        "seed_p50_spread_m": np.float64(p50s.max() - p50s.min()),
        "cv_baseline_p50_m": np.float64(cv_p50), "cv_baseline_p90_m": np.float64(cv_p90),
        "cv_baseline_state_source": cv_sc.state_source,
        "oracle_cv_baseline_p50_m": np.float64(cv_or_p50),
        "oracle_cv_baseline_p90_m": np.float64(cv_or_p90),
        "oracle_cv_advantage_p50_x": np.float64(cv_p50 / cv_or_p50),
        "oracle_cv_baseline_pockets_json": json.dumps(
            [r.as_dict() for r in M.speed_pockets(cv_oracle_sc)]),
        "cv_over_learned_p50_x": np.float64(cv_p50 / sc.summary().p50),
        # SEED SELECTION, published so nobody has to ask whether the reported model was
        # chosen with the test set (CH7-R4.24). It was chosen by the MEDIAN test P50,
        # which does touch the test subject; the val-NLL median is the test-independent
        # rule, and the boolean says whether the two agree on this run.
        "seed_val_nll": np.array([r["val_nll"] for r in runs], dtype=float),
        "median_seed_by_test_p50": np.int64(med["seed"]),
        "median_seed_by_val_nll": np.int64(seed_by_val),
        "seed_selection_agrees_with_test_independent_rule": np.bool_(
            int(seed_by_val) == int(med["seed"])),
        "tail_split_json": json.dumps(ts, default=float),
        "tail_split_learned_wins_tail": np.bool_(ts["learned_wins_tail"]),
        "tail_split_cv_p50_tail_m": np.float64(ts["cv_p50_tail_m"]),
        "tail_split_learned_p50_tail_m": np.float64(ts["learned_p50_tail_m"]),
        "tail_split_cv_p50_bulk_m": np.float64(ts["cv_p50_bulk_m"]),
        "tail_split_learned_p50_bulk_m": np.float64(ts["learned_p50_bulk_m"]),
        "tail_split_threshold_m": np.float64(ts["threshold_m"]),
        "tail_split_n_tail": np.int64(ts["n_tail"]),
        "tail_split_n_bulk": np.int64(ts["n_bulk"]),
        # the OTHER cut and the symmetric read (R4.26(ii) as amended). A caption that
        # quotes a tail winner without these is quoting a self-selected arm.
        "tail_split_learned_cut_threshold_m":
            np.float64(ts["by_learned_cut"]["threshold_m"]),
        "tail_split_learned_cut_cv_p50_tail_m":
            np.float64(ts["by_learned_cut"]["cv_p50_tail_m"]),
        "tail_split_learned_cut_learned_p50_tail_m":
            np.float64(ts["by_learned_cut"]["learned_p50_tail_m"]),
        "tail_split_learned_cut_cv_p50_bulk_m":
            np.float64(ts["by_learned_cut"]["cv_p50_bulk_m"]),
        "tail_split_learned_cut_learned_p50_bulk_m":
            np.float64(ts["by_learned_cut"]["learned_p50_bulk_m"]),
        "tail_split_learned_cut_learned_wins_tail":
            np.bool_(ts["by_learned_cut"]["learned_wins_tail"]),
        "tail_split_cv_degradation_on_learned_tail_x":
            np.float64(ts["cv_degradation_on_learned_tail_x"]),
        "tail_split_learned_degradation_on_cv_tail_x":
            np.float64(ts["learned_degradation_on_cv_tail_x"]),
        "tail_split_cv_degradation_own_cut_x":
            np.float64(ts["cv_degradation_own_cut_x"]),
        "tail_split_learned_degradation_own_cut_x":
            np.float64(ts["learned_degradation_own_cut_x"]),
        "tail_split_overlap_n": np.int64(ts["tail_overlap_n"]),
        "tail_split_overlap_frac_of_cv_tail":
            np.float64(ts["tail_overlap_frac_of_cv_tail"]),
        # the overlap NEVER travels without its chance expectation: the raw count
        # alone reads as independence, and the two tails are in fact weakly but
        # significantly associated (a minority of windows are hard for both)
        "tail_split_overlap_expected_by_chance":
            np.float64(ts["tail_overlap_expected_by_chance"]),
        "tail_split_overlap_enrichment_x":
            np.float64(ts["tail_overlap_enrichment_x"]),
        "tail_split_overlap_p_hypergeom": np.float64(ts["tail_overlap_p_hypergeom"]),
        "tail_split_disjoint_frac_of_cv_tail":
            np.float64(ts["tail_disjoint_frac_of_cv_tail"]),
        "tail_split_both_arms_fair_fed": np.bool_(ts["both_arms_fair_fed"]),
        "tail_split_extreme_quantile_check": str(ts["extreme_quantile_check"]),
        "tail_split_n_seeds_learned_wins_tail":
            np.int64(ts.get("n_seeds_learned_wins_tail", -1)),
        "tail_split_n_seeds": np.int64(ts.get("n_seeds", 0)),
        # the margin beside the verdict, so `learned_wins_tail` can never be read
        # without seeing how thin it is
        "tail_split_tail_margin_frac": np.float64(ts["tail_margin_frac"]),
        "tail_split_bulk_margin_frac": np.float64(ts["bulk_margin_frac"]),
        # the pocket comparison both arms can actually be read from: one pass, one
        # window set, one diet. `pockets_json` vs `cv_baseline_pockets_json` are NOT
        # that pairing -- different windowings and different diets (task 23).
        "pockets_shared_json": json.dumps(ts["pockets_shared"], default=float),
        # both arms' diets, published so a gate can check they MATCH rather than
        # a reader having to trust that they did
        "tail_split_state_source_cv": str(ts["state_source_cv"]),
        "tail_split_state_source_learned": str(ts["state_source_learned"]),
        "pockets_shared_learned_wins": np.array(ts["pockets_shared_learned_wins"]),
        "pockets_shared_n_learned_wins":
            np.int64(len(ts["pockets_shared_learned_wins"])),
        # the learned model's error in the DEPLOYABLE frame (yaw from the estimated
        # velocity), which is the number comparable with a fairly-fed CV baseline.
        # `err_p50_m` is the same model scored in a frame anchored on the TRUTH
        # course, which is not.
        "learned_p50_m_deployable_frame": np.float64(ts["overall_learned_p50_m"]),
        "learned_p90_m_deployable_frame": np.float64(ts["overall_learned_p90_m"]),
        "cv_fair_p50_m_shared_windows": np.float64(ts["overall_cv_p50_m"]),
        "cv_fair_p90_m_shared_windows": np.float64(ts["overall_cv_p90_m"]),
        "cv_baseline_pockets_json": json.dumps([r.as_dict()
                                                for r in M.speed_pockets(cv_sc)]),
        "cv_baseline_still_drift_m_per_min": np.float64(M.still_drift(cv_sc).m_per_min),
        "cv_baseline_scale_ratio": np.float64(M.scale_error(cv_sc).ratio),
        "learned_wins_pockets": np.array(wins),
        "cv_baseline_err_m": cv_sc.err_m,
        "cv_baseline_true_speed_ms": cv_sc.true_speed_ms,
        "beats_cv_at_p50": np.bool_(sc.summary().p50 < cv_p50),
        "still_drift_m_per_min": np.float64(M.still_drift(sc).m_per_min),
        "still_n_windows": np.int64(M.still_drift(sc).n_windows),
        "scale_ratio": np.float64(M.scale_error(sc).ratio),
        "pockets_json": json.dumps([r.as_dict() for r in M.speed_pockets(sc)]),
        "sigma_median_m": np.float64(np.median(sig)),
        "nsq_mean": np.float64(nis_like.mean()),
        "nsq_dof": np.int64(2),
        "overconfidence_factor": np.float64(over),
        # per-window arrays, the artifact owed to sec:mm-uncertainty
        "err_m": sc.err_m, "true_speed_ms": sc.true_speed_ms,
        "pred_disp_m": sc.pred_disp_m, "true_disp_m": sc.true_disp_m,
        "sigma_m": sig, "t_start_s": sc.t_start_s,
        "correlation_json": json.dumps(
            {k: {kk: (vv.tolist() if isinstance(vv, np.ndarray) else vv)
                 for kk, vv in v.items()} for k, v in corr.items()}, default=float),
        "pocket_correlation_json": json.dumps(pocket_corr, default=float),
        "pocket_correlation_scale_corrected_json": arrays_extra_scale,
        "tail_underfit_json": json.dumps(tail, default=float),
        "tail_nsq_ratio_tail_to_bulk": np.float64(tail["nsq_ratio_tail_to_bulk"]),
        "tail_sigma_ratio_tail_to_bulk": np.float64(tail["sigma_ratio_tail_to_bulk"]),
        "tail_err_ratio_tail_to_bulk": np.float64(tail["err_ratio_tail_to_bulk"]),
        "scale_used_for_correction": np.float64(scale),
        "still_hallucinated_path_m_per_min": np.float64(
            M.still_drift(sc).hallucinated_path_m_per_min),
        "still_position_drift_m_per_min": np.float64(
            M.still_drift(sc).position_drift_m_per_min),
        "still_directionality": np.float64(M.still_drift(sc).directionality),
        "still_mean_path_m_per_min": np.float64(M.still_drift(sc).mean_path_m_per_min),
        "still_dir_lag1_cos": np.float64(M.still_drift(sc).dir_lag1_cos),
        "still_dir_arc_deg": np.float64(M.still_drift(sc).dir_arc_deg),
        "still_n_eff": np.float64(M.still_drift(sc).n_eff),
        "still_n_stands": np.int64(M.still_drift(sc).n_stands),
        "still_per_stand_directionality": np.array(
            M.still_drift(sc).per_stand_directionality, float),
        "still_per_stand_lag1_cos": np.array(M.still_drift(sc).per_stand_lag1_cos, float),
        "still_per_stand_arc_deg": np.array(M.still_drift(sc).per_stand_arc_deg, float),
        "still_per_stand_n": np.array(M.still_drift(sc).per_stand_n, int),
        "still_per_stand_seconds": np.array(M.still_drift(sc).per_stand_seconds, float),
        "still_per_stand_max_over_median_mag": np.array(
            M.still_drift(sc).per_stand_max_over_median_mag, float),
        "still_per_stand_directionality_trimmed1": np.array(
            M.still_drift(sc).per_stand_directionality_trimmed1, float),
        # THE TAIL ITEM, reported beside the rates because the rates cannot see it: a
        # median is blind to one bad window and a mean smears it. A model that is fine
        # at the median and catastrophic once per stand is a different product risk
        # from one that is uniformly mediocre, and only this distinguishes them.
        **_still_tail_and_onset(sc, sig),
    }
    for tag, key in (("non-overlapping", "nonoverlap"), ("training stride", "trainstride")):
        c = corr[tag]
        arrays[f"{key}_stride_s"] = np.float64(c["stride_s"])
        arrays[f"{key}_lag1_rho_demeaned"] = np.float64(c["lag1_rho_demeaned"])
        arrays[f"{key}_lag1_rho_raw"] = np.float64(c["lag1_rho_raw"])
        # NaN, never a max_lag+1 sentinel: "the correlation never entered the noise
        # band inside 30 lags" is not a lag of 31 (CH7-R4.22). The boolean carries the
        # fact so a caption never has to infer it from a number.
        arrays[f"{key}_decay_lag"] = np.float64(
            c["decay_lag"] if c["decay_within_max_lag"] else np.nan)
        arrays[f"{key}_decay_within_max_lag"] = np.bool_(c["decay_within_max_lag"])
        arrays[f"{key}_rho_demeaned"] = c["rho_demeaned"]
        arrays[f"{key}_rho_raw"] = c["rho_raw"]
        arrays[f"{key}_noise_band"] = np.float64(c["noise_band"])
        arrays[f"{key}_bias_norm_m"] = np.float64(c["bias_norm_m"])
        arrays[f"{key}_bias_rate_m_per_min"] = np.float64(c["bias_rate_m_per_min"])
        arrays[f"{key}_plateau_raw"] = np.float64(c["plateau_raw"])
        arrays[f"{key}_bias_over_sigma_crosscheck"] = np.float64(c["bias_over_sigma_crosscheck"])
        arrays[f"{key}_bias_over_sigma_crosscheck_rel_se"] = np.float64(
            c["bias_over_sigma_crosscheck_rel_se"])
        for bw, val in c["factor_by_bandwidth"].items():
            arrays[f"{key}_factor_L{bw}"] = np.float64(val)

    # ABLATIONS
    if not FAST:
        print("\n-- capacity ablation (channels; trained on the same real split) --")
        cap = []
        for ch in CAPACITY_CHANNELS:
            _, r = train_seeds(w, device, channels=ch, seeds=(0,))
            s = r[0]["scores"].summary()
            cap.append({"channels": ch, "n_params": r[0]["res"].n_params,
                        "p50_m": s.p50, "p90_m": s.p90, "val_nll": r[0]["val_nll"]})
            print(f"  {ch:>3} ch, {r[0]['res'].n_params:>7} params: "
                  f"P50 {s.p50:.3f} P90 {s.p90:.3f} m")
        arrays["capacity_json"] = json.dumps(cap, default=float)

        print("\n-- input-rate ablation (trained AND run at the same rate) --")
        rate = []
        for fs in RATE_HZ:
            wr = _windows(fs_hz=fs)
            _, r = train_seeds(wr, device, seeds=(0,))
            s = r[0]["scores"].summary()
            rate.append({"fs_hz": fs, "p50_m": s.p50, "p90_m": s.p90,
                         "n_samples_per_window": int(wr["train"].x.shape[-1])})
            print(f"  {fs:>5.0f} Hz ({wr['train'].x.shape[-1]:>3} samples/window): "
                  f"P50 {s.p50:.3f} P90 {s.p90:.3f} m")
        arrays["rate_json"] = json.dumps(rate, default=float)

        # THE MISMATCH ROW: train at 200 Hz, RUN at 50 Hz. One evaluation, no
        # retraining -- which is the point. The matched sweep above shows a model
        # trained at a low rate is fine; this shows that changing the rate AFTER
        # training is a different sentence and a bug.
        print("\n-- train-at-200 / run-at-50 MISMATCH (one eval, no retraining) --")
        w200 = _windows(fs_hz=200.0)
        norm200 = L.Normaliser.fit(w200["train"].x)
        cfg200 = L.TrainConfig(channels=32, epochs=EPOCHS, mse_epochs=MSE_EPOCHS,
                               seed=0, device=device)
        m200, _r200 = L.train_model(w200["train"], w200["val"], norm200, cfg200)
        mm, _ = L.predict(m200, w200["test"], norm200, device)
        matched = _score(w200["test"], mm).summary()
        # run the SAME weights on 50 Hz windows, zero-padded to the trained length so
        # the network's input shape is satisfied -- which is what a deployment that
        # quietly changed its sensor rate would produce
        w50 = _windows(fs_hz=50.0)
        x50 = w50["test"].x
        pad = np.zeros((x50.shape[0], x50.shape[1], w200["test"].x.shape[2]),
                       dtype=np.float32)
        pad[:, :, :x50.shape[2]] = x50
        ws_pad = L.WindowSet(x=pad, y=w50["test"].y, t_start_s=w50["test"].t_start_s,
                             frame_yaw_rad=w50["test"].frame_yaw_rad,
                             true_speed_ms=w50["test"].true_speed_ms,
                             track=w50["test"].track, fs_hz=50.0,
                             window_s=L.WINDOW_S)
        mmis, _ = L.predict(m200, ws_pad, norm200, device)
        mismatched = _score(ws_pad, mmis).summary()
        print(f"  trained 200 Hz, run 200 Hz: P50 {matched.p50:.3f}  P90 {matched.p90:.3f} m")
        print(f"  trained 200 Hz, run  50 Hz: P50 {mismatched.p50:.3f}  "
              f"P90 {mismatched.p90:.3f} m  -> {mismatched.p50 / matched.p50:.1f}x worse")
        arrays["mismatch_matched_p50_m"] = np.float64(matched.p50)
        arrays["mismatch_matched_p90_m"] = np.float64(matched.p90)
        arrays["mismatch_run50_p50_m"] = np.float64(mismatched.p50)
        arrays["mismatch_run50_p90_m"] = np.float64(mismatched.p90)
        arrays["mismatch_ratio_p50"] = np.float64(mismatched.p50 / matched.p50)

        # STATIC compute counts for the embedded table (analytic, no energy figure)
        print("\n-- static compute cost (analytic; no energy figure, R3.6) --")
        costs = [L.static_cost(channels=ch) for ch in CAPACITY_CHANNELS]
        print(f"  {'ch':>4}{'params':>9}{'MACs':>12}{'peak act. B':>13}")
        for c in costs:
            print(f"  {c['channels']:>4}{c['params']:>9}{c['macs']:>12}"
                  f"{c['peak_activation_bytes_fp32']:>13}")
        arrays["static_cost_json"] = json.dumps(costs, default=float)

        # RELIABILITY curve: secondary panel of fig:mm-calibration (R4.7)
        q = np.linspace(0.05, 0.95, 19)
        z = np.abs(sc.pred_disp_m - sc.true_disp_m) / np.maximum(sig, 1e-9)
        from scipy.stats import norm as _norm
        expected = q
        observed = np.array([float(np.mean(z < _norm.ppf(0.5 + qq / 2.0))) for qq in q])
        arrays["reliability_expected"] = expected
        arrays["reliability_observed"] = observed
        arrays["coverage_basis"] = (
            "AXIS COMPONENTS, NOT WINDOWS -- the third convention, and the one that "
            "actually explains the numbers. The curve pools 2n = 2030 individual "
            "components (each window's x and y compared separately against its own "
            "sigma), so `reliability_observed` is a fraction of COMPONENTS. It is not "
            "the fraction of windows inside anything: only 6.1 % of windows have BOTH "
            "components inside the nominal-50 interval, and 9.0 % fall inside the "
            "radial 2-dof region. Quote the basis with the number.")
        arrays["coverage_n_components"] = np.int64(int(z.size))
        arrays["coverage_both_components_inside_at_50"] = np.float64(
            float((z < _norm.ppf(0.75)).all(axis=1).mean()))
        _still_m = sc.true_speed_ms < M.STILL_SPEED_MS
        arrays["coverage_per_axis_at_50_still"] = np.float64(
            float((z[_still_m] < _norm.ppf(0.75)).mean()))
        arrays["coverage_per_axis_at_50_moving"] = np.float64(
            float((z[~_still_m] < _norm.ppf(0.75)).mean()))
        arrays["coverage_reconciliation"] = (
            "The pooled 0.21182 is a MIXTURE of two regimes that differ by a factor of "
            "five: 85.71 % of STILL components are inside the nominal-50 interval "
            "against 17.41 % of MOVING ones. Still is 5.52 % of components, so "
            "0.0552*0.8571 + 0.9448*0.1741 = 0.21182 exactly. Anyone reconciling this "
            "from summary statistics must use the PER-COMPONENT median (2.48 moving), "
            "NOT the radial `err_over_sigma_moving_p50` (5.10) -- those differ by a "
            "factor of 2.06 and the radial one makes the coverage look impossible.")
        arrays["reliability_note"] = (
            "PER-AXIS coverage of the model's own predicted sigma; a calibrated model "
            "sits on the diagonal. STATE 'per axis' WHEREVER THESE ARE PRINTED. A reader "
            "told that a 95 % interval contains 45 % pictures the 2-D confidence REGION, "
            "and that region is far worse: radial 2-dof coverage is 19.2 %, not 45 %. "
            "Per-axis is the more forgiving of the two because it asks each component "
            "separately and never penalises an error for being long in both at once. "
            "Both forms are published below; print the radial one, or say per-axis.")
        # BOTH forms as named scalars, because the prose was printing 21/45 with no key
        # and no way for a reader to tell which convention produced them (ml-ai-expert
        # caught this two lines above the paragraph we had just corrected for exactly
        # that defect class).
        from scipy.stats import chi2 as _chi2
        _d2 = ((sc.pred_disp_m - sc.true_disp_m) ** 2 / np.maximum(sig, 1e-12) ** 2).sum(axis=1)
        for _p in (0.5, 0.95):
            arrays[f"coverage_per_axis_at_{int(_p*100)}"] = np.float64(
                float(np.mean(z < _norm.ppf(0.5 + _p / 2.0))))
            arrays[f"coverage_radial_2dof_at_{int(_p*100)}"] = np.float64(
                float(np.mean(_d2 < _chi2.ppf(_p, 2))))
        print("\n-- reliability (coverage of the model's own sigma) --")
        for k in (0, 9, 18):
            print(f"  nominal {expected[k]:.2f} -> observed {observed[k]:.2f}")

        # THE OTHER FOLD. Two subjects support exactly two folds, and a per-pocket
        # result that appears in one and reverses in the other is a sample size rather
        # than a finding (CH7-R4.23). Trained last because it is a second full seed
        # sweep and nothing above depends on it.
        print("\n-- REVERSE FOLD: train on S2, test on S1, same spec and protocol --")
        tracks_all = M.load_uliss_battery_tracks(
            DATA_DIR / "07_uliss_tracks_real.npz", clip_to_imu=True,
            target_fs_hz=L.INPUT_FS_HZ)
        rf = reverse_fold(tracks_all, device, lb)
        print(f"  overall, learned arm TRUTH-COURSE framed: learned "
              f"{rf['learned_p50_m']:.3f} vs fair CV {rf['cv_fair_p50_m']:.3f} m over "
              f"{rf['n_test_windows']} windows")
        print(f"  overall, BOTH ARMS DEPLOYABLE on identical windows: learned "
              f"{rf['learned_p50_m_deployable_frame']:.3f} vs fair CV "
              f"{rf['cv_fair_p50_m_shared_windows']:.3f} m -> "
              f"{'learned wins' if rf['learned_wins_shared_windows'] else 'CV wins'}"
              f"   <- the comparable pair (R4.29(i)); the truth-course frame is worth "
              f"{rf['truth_course_frame_advantage_p50_x']:.2f}x to the learned arm here")
        print(f"  {'pocket':<12}{'N':>6}{'learned':>10}{'fair CV':>10}   verdict")
        for lab, r in rf["pockets"].items():
            v = ("insufficient" if not r["sufficient"]
                 else ("LEARNED" if r["learned_p50_m"] < r["cv_fair_p50_m"] else "CV"))
            print(f"  {lab:<12}{r['n']:>6}{r['learned_p50_m']:>10.3f}"
                  f"{r['cv_fair_p50_m']:>10.3f}   {v}")
        fwd = {lab: {"n": int(lp[lab].n), "learned_p50_m": float(lp[lab].p50_m),
                     "cv_fair_p50_m": float(cp[lab].p50_m),
                     "sufficient": bool(lp[lab].n >= 30)}
               for lab in ("stationary", "slow walk", "walk", "brisk walk")}
        agree = [lab for lab in fwd
                 if fwd[lab]["sufficient"] and rf["pockets"][lab]["sufficient"]
                 and ((fwd[lab]["learned_p50_m"] < fwd[lab]["cv_fair_p50_m"])
                      == (rf["pockets"][lab]["learned_p50_m"]
                          < rf["pockets"][lab]["cv_fair_p50_m"]))]
        print(f"  pockets where BOTH folds are adequately populated AND agree on the "
              f"winner: {agree or 'none'}")
        # The agree-list above is computed from the ASYMMETRIC pockets (learned arm
        # truth-course framed in both folds). R4.30 makes the fold comparison a
        # headline, so it also gets computed from the same-diet pockets, and the two
        # are published side by side: a fold disagreement that appears only under the
        # asymmetric diet is a property of the diet, not of the subjects.
        fwd_shared = ts["pockets_shared"]
        rev_shared = rf["pockets_shared"]
        agree_shared = [
            lab for lab in fwd_shared
            if lab in rev_shared and fwd_shared[lab]["adequately_populated"]
            and rev_shared[lab]["adequately_populated"]
            and fwd_shared[lab]["learned_wins"] == rev_shared[lab]["learned_wins"]]
        print(f"  same-diet pockets adequately populated in BOTH folds that agree: "
              f"{agree_shared or 'none'}")
        arrays["reverse_fold_json"] = json.dumps(rf, default=float)
        arrays["forward_fold_pockets_json"] = json.dumps(fwd, default=float)
        arrays["folds_agree_pockets"] = np.array(agree, dtype=object)
        arrays["folds_agree_pockets_shared_diet"] = np.array(agree_shared, dtype=object)
        arrays["forward_fold_pockets_shared_json"] = json.dumps(fwd_shared, default=float)
        arrays["reverse_fold_pockets_shared_json"] = json.dumps(rev_shared, default=float)
        arrays["reverse_fold_learned_p50_m_deployable_frame"] = \
            np.float64(rf["learned_p50_m_deployable_frame"])
        arrays["reverse_fold_cv_fair_p50_m_shared_windows"] = \
            np.float64(rf["cv_fair_p50_m_shared_windows"])
        arrays["reverse_fold_learned_wins_shared_windows"] = \
            np.bool_(rf["learned_wins_shared_windows"])
        arrays["reverse_fold_learned_p50_m"] = np.float64(rf["learned_p50_m"])
        arrays["reverse_fold_cv_fair_p50_m"] = np.float64(rf["cv_fair_p50_m"])
        arrays["reverse_fold_n_test_windows"] = np.int64(rf["n_test_windows"])

        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(f"07_window_autocorr{SUFFIX}", arrays)
    np.savez(DATA_DIR / f"07_window_autocorr{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_window_autocorr{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:mm-calibration / fig:mm-pockets (learned rows) / fig:mm-case-study; "
                  "fills FILL(07_window_autocorr) and FILL(07_capacity_ablation)",
        "script": "book/code/07_learned_model.py",
        "cached_arrays": f"book/figures/data/07_window_autocorr{SUFFIX}.npz",
        "data_source": {
            "kind": "real",
            "dataset": "ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB), Etalab Open License 2.0",
            "train": list(TRAIN_TRACKS), "val": list(VAL_TRACKS), "test": list(TEST_TRACKS),
            "split": "BY SUBJECT. Subject S1 trains and validates, subject S2 is the test "
                     "set. Training windows overlap at a 0.1 s stride, so a within-track "
                     "split would leak by construction; the test subject is touched once.",
        },
        "model": {
            "architecture": "dilated 1-D TCN, 4 residual blocks, dilations 1/2/4/8, "
                            "32 channels, kernel 5, global average pool, Gaussian head",
            "n_params": int(med["res"].n_params),
            "input": "1.0 s at 50 Hz = 50 samples x 6 channels, gravity-aligned and "
                     "window-anchored; anti-alias filtered down from the cached 200 Hz "
                     "source at the point of use",
            "output": "2D horizontal displacement mean + 2 log-variances",
            "loss": "MSE for the first epochs, then Gaussian NLL; early stop on val NLL",
            "seeds": list(SEEDS),
        },
        # HEADLINE NUMBERS, so a consumer without a Python shell can audit every printed
        # value against the artifact and cite the key name at the print site. Added
        # because Ch8's owner was otherwise reading calibration scalars out of a chat
        # message -- which is precisely the channel that carried the truth-fed baseline
        # and the mean-over-median mix before either was caught.
        "headline_numbers": {
            k: (float(arrays[k]) if np.ndim(arrays[k]) == 0
                else np.asarray(arrays[k]).tolist())
            for k in ("nsq_over_dof_still", "nsq_over_dof_moving",
                      "overconfidence_factor", "err_over_sigma_still_p50",
                      "err_over_sigma_moving_p50", "onset_err_over_sigma",
                      "onset_rank_among_all_windows", "onset_n_windows_total",
                      "n_still_to_moving_onsets", "still_worst_pred_disp_m",
                      "still_worst_true_disp_m", "still_worst_err_over_sigma",
                      "still_n_windows_basis", "still_directionality",
                      "still_per_stand_directionality",
                      "still_per_stand_directionality_trimmed1",
                      "still_mean_path_m_per_min", "still_hallucinated_path_m_per_min",
                      "still_dir_lag1_cos", "still_per_stand_lag1_cos", "still_n_stands",
                      "coverage_per_axis_at_50", "coverage_per_axis_at_95",
                      "coverage_radial_2dof_at_50", "coverage_radial_2dof_at_95",
                      "worst_window_err_over_sigma", "worst_window_pred_disp_m",
                      "worst_window_true_disp_m", "worst_window_is_still",
                      "worst_window_is_transition_adjacent",
                      "coverage_n_components", "coverage_both_components_inside_at_50",
                      "coverage_per_axis_at_50_still", "coverage_per_axis_at_50_moving")
            if k in arrays
        },
        "headline_numbers_note": (
            "EVERY printed calibration number must be read from these keys and the key "
            "named at the print site. The estimator is PER-AXIS whitening, sum((e/sigma)^2) "
            "over axes (2 dof); a norm-over-norm form is banned and gated. The pooled "
            "`overconfidence_factor` is the window-weighted average of the two regime "
            "factors -- check that identity before quoting any of the three."),
        "deviations_from_spec": [
            "output is 2D + 2 log-variances, not 3D + 3: ULISS's reference trajectory is "
            "(tow, pos_x, pos_y) with no vertical channel, so a third output would be "
            "unsupervised",
            "32 channels yields ~43k parameters, below the spec's 50-80k target band; the "
            "channel count is kept because the capacity ablation is defined on it",
        ],
        "limits": [
            "two subjects, one carry mode, no running regime -- the held-out set is ONE "
            "subject, so a spread across seeds is not a spread across people",
            "scoring a window-anchored prediction in the truth frame uses a per-track "
            "constant heading offset fitted from the truth, the same information a filter "
            "takes from its first fix; it is not per-window truth",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_window_autocorr{SUFFIX}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
