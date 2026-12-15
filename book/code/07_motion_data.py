"""Ch7 (motion models) DATA CACHES -- the CMU-mocap diversity corpus.

SCOPE, after MAESTRO RULING CH7-R4.16(ii) named a single emitter for the
battery caches. This script emits exactly one cache now:

  07_cmu_diversity        the kinematic diversity (speeds including real
      running, subjects, heading change) of the CMU-mocap corpus, for the
      capacity/speed ABLATION only -- "real motion, modeled sensor" (CH7-R4.2).

RETIRED FROM HERE, and where those numbers live instead:
  07_speed_distribution   -> `book/code/07_speed_distribution.py` (single
      emitter; canonical span clipped to the inertial record per R4.16(i),
      canonical speed definition per R4.15)
  still-drift / scale / window-length inputs -> the shared evaluator's battery
      caches (`book/code/07_motion_baselines.py`, `sim/metrics.py`). The
      bin-occupancy and contiguous-run eligibility analysis that used to live
      here folded into that evaluator per R4.16(ii); the walk-vs-brisk bin
      pair it selected is now canonical per R4.12(ii).
  07_gvio_dropout         -> `book/code/07_gvio_dropout.py`.
The helper functions those builders used are kept below because the CMU builder
and the loaders' own checks still use them, and because the gait-cycle note in
`_gait_cycle_average` records WHY the reference has to be handled that way.

ONE EVALUATOR (house rule): every error and pocket row here comes from
`sim.metrics.score_windows` and its reductions. This script chooses the DATA
and the windowing; it does not implement a second way to compute any metric.

Run:
    python3 book/code/07_motion_data.py
Anything whose source is missing is SKIPPED with a message, never fabricated.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import metrics as M                                    # noqa: E402
from sim.cache import DATA_DIR, require_span  # noqa: E402
from sim.loaders import (load_uliss_track, earable_trials, load_earable_trial,  # noqa: E402
                         load_earable_ground_truth, earable_root,
                         load_mobile_gvio_sequence, load_cmu_trial,
                         cmu_locomotion_trials)
from sim.schema import DatasetNotFoundError                     # noqa: E402

# ---- experiment design: decided ONCE, then locked (cache-versioning rule) ----
WINDOW_S = 1.0            # the chapter's one-second window (sec:mm-learned)
CORE_DSPEED_MS = 0.2      # near-constant-velocity core: |speed change| below this
CORE_DHEADING_DEG = 10.0  # ... and |heading change| below this
TAIL_QUANTILE = M.TAIL_DECILE  # upper decile of baseline error (makansi2021longtail)
SEED = 20260727
ULISS_TRACKS = (("S1", "TEST_01"), ("S1", "TEST_02"), ("S1", "TEST_03"),
                ("S2", "TEST_04"), ("S2", "TEST_05"), ("S2", "TEST_06"))
# Speed bins for the window-length curve, per the chapter's binding data note.
BRISK_MS, FAST_MS = (1.2, 1.6), (1.6, 2.5)
WINDOW_LENGTHS_S = (0.5, 1.0, 2.0, 4.0, 6.0, 10.0)
STILL_MIN_RUN_S = 20.0    # what counts as a usable standing-still segment
USABLE_SIGMA_M = 20.0     # a GNSS fix reporting worse than this is not usable indoors
MIN_WINDOWS_PER_POINT = 25  # below this a curve point is reported absent, not thin


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(Path(__file__).resolve().parent),
                                       text=True).strip()
    except Exception:
        return "unknown"


def _write(name: str, arrays: dict, prov: dict):
    npz = DATA_DIR / f"{name}.npz"
        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(name, arrays)
    np.savez(npz, **arrays)
    prov["git_commit"] = _git_commit()
    prov["script"] = "book/code/07_motion_data.py"
    prov["cached_arrays"] = f"book/figures/data/{name}.npz"
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps(prov, indent=2, default=str))
    print(f"wrote {npz}  ({npz.stat().st_size / 1e3:.0f} kB)")


# --------------------------------------------------------------------------
# truth tracks from the cleared corpus
# --------------------------------------------------------------------------
def _gait_cycle_average(t, pos, period_s):
    """Centred moving average over one gait cycle.

    WHY THIS EXISTS (found by loading, and load-bearing for every number in
    this file). ULISS's reference is a FOOT-mounted zero-velocity-aided
    reconstruction, while the device whose motion a model predicts is held in
    the hand. Below one gait cycle the foot's path is stance-and-swing, not
    travel: its speed over a tenth of a second reaches 2.3 m/s in swing and
    zero in stance. Feeding that to any predictor as "the current velocity"
    makes every classical model look absurd -- the constant-velocity baseline
    scores a median 1 s error of 0.81-0.98 m on the raw foot path, against
    0.05-0.12 m on the same walk once a gait cycle is averaged out. The
    artefact is also PHASE-dependent, which is the tell: a 1.0 s state
    lookback (about one cycle) recovers the same good numbers while 1.2 s does
    not. Averaging over one measured cycle fixes the QUANTITY (body travel
    rather than foot mechanics) instead of tuning a lookback until the number
    looks right.
    """
    dt = float(np.median(np.diff(t)))
    w = max(1, int(round(period_s / dt)) | 1)
    if w <= 1:
        return pos
    k = np.ones(w) / w
    return np.stack([np.convolve(pos[:, i], k, mode="same") for i in range(pos.shape[1])],
                    axis=1)


def uliss_truth_tracks(gait_average: bool = True):
    """{label: (t_s, pos_xy_m)} body-travel paths from the foot-mounted
    reference trajectories, each averaged over that track's OWN measured gait
    cycle (the median stride period from `stride_instants`, 0.98-1.10 s across
    the six tracks) -- see `_gait_cycle_average`.

    Truth only: the motion distribution is a property of the MOTION, so it is
    not restricted to the shorter IMU-overlap window. That restriction belongs
    to anything that trains or runs a model, and the overlap is recorded in the
    provenance so prose can be precise about which is which. Edges are trimmed
    by half a smoothing window so no scored sample is a partial average.

    A missing ULISS_ROOT RAISES here (R4.18(iii)); it used to return empty and let
    the caller carry on with whatever other corpus had loaded. An empty return is
    only safe when the caller has no second source to fall through to, and the
    caller that had one picked Earable -- silently swapping the corpus behind every
    number, and making a CC-BY attribution obligation depend on an environment
    variable. Ask for ULISS, get ULISS or an error.
    """
    root = os.environ.get("ULISS_ROOT")
    if not root or not Path(root).exists():
        raise DatasetNotFoundError(
            root or "$ULISS_ROOT",
            "ULISS_ROOT is not set to an existing directory. Set it to the extracted "
            "Geoloc_ds022023 tree; there is no substitute corpus for these tracks "
            "(R4.18(iii): no silent demotion to Earable).")
    out, facts = {}, {}
    for subj, test in ULISS_TRACKS:
        try:
            trk = load_uliss_track(root, subj, test)
        except DatasetNotFoundError as e:
            print(f"  skip ULISS {subj}/{test}: {e.path}")
            continue
        gt = trk["ground_truth"]
        if gt is None or "trajectory" not in gt:
            continue
        tr = gt["trajectory"]
        t = np.asarray(tr["t"], float)
        pos = np.stack([tr["pos_x"], tr["pos_y"]], axis=1)
        raw_path = float(np.linalg.norm(np.diff(pos, axis=0), axis=1).sum())
        st = gt.get("stride_instants")
        period = float(np.median(np.diff(st["t"]))) if st is not None and st["t"].size > 3 else 1.0
        if gait_average:
            dt = float(np.median(np.diff(t)))
            half = int(round(period / dt)) // 2 + 1
            pos = _gait_cycle_average(t, pos, period)[half:-half]
            t = t[half:-half]
        label = f"{subj}/{test}"
        out[label] = (t, pos)
        imu_t = trk["imu"].t
        lo, hi = max(t[0], imu_t[0]), min(t[-1], imu_t[-1])
        facts[label] = {
            "truth_duration_s": float(t[-1] - t[0]),
            "truth_rate_hz": float(1.0 / np.median(np.diff(t))),
            "imu_overlap_s": float(max(0.0, hi - lo)),
            "raw_foot_path_m": raw_path,
            "path_m": float(np.linalg.norm(np.diff(pos, axis=0), axis=1).sum()),
            "gait_period_s": period,
            "n_strides": int(st["t"].size) if st is not None else 0,
            "stride_length_p50_m": (float(np.median(st["length_m"][st["length_m"] > 0]))
                                    if st is not None else float("nan")),
        }
    return out, facts


def earable_truth_tracks(mount: str = "dot_a"):
    """{label: (t_s, pos_xy_m)} from the per-second truth centroids. The
    vertical axis is column 2 (measured: its spread is centimetres on an indoor
    floor while the other two are tens of metres), so the horizontal plane is
    columns 0 and 1."""
    try:
        root = earable_root()
    except DatasetNotFoundError as e:
        print(f"SKIP Earable: {e.path}")
        return {}, {}
    out, facts = {}, {}
    for c in earable_trials(root_dir=root, mount=mount):
        d = load_earable_ground_truth(c["truth_path"])
        t, p = d["sec_t_s"] - d["sec_t_s"][0], d["sec_pos_m"]
        # Whole seconds are MISSING from this product's truth (19 s of the long
        # trial, for instance). A gap is not a slow stretch, and a sliding
        # window that steps across one silently scores a multi-second
        # displacement as a one-second one, so each trial is split into its
        # gap-free runs and every run is scored as its own track.
        cuts = np.flatnonzero(np.diff(t) > 1.5) + 1
        for j, seg in enumerate(np.split(np.arange(t.size), cuts)):
            if seg.size < 6:
                continue
            label = f"{c['trial']}#{j}" if cuts.size else c["trial"]
            ts, ps = t[seg] - t[seg[0]], p[seg]
            out[label] = (ts, ps[:, :2])
            facts[label] = {
                "truth_duration_s": float(ts[-1]), "truth_rate_hz": 1.0,
                "trial": c["trial"], "segment": j,
                "seconds_missing_in_trial": int(d["n_seconds_missing"]),
                "vertical_spread_m": float(np.ptp(ps[:, 2])),
                "path_m": float(np.linalg.norm(np.diff(ps[:, :2], axis=0), axis=1).sum()),
                "stop_and_go": c["stop_and_go"], "speed_label": c["speed"],
                "shape": c["shape"],
            }
    return out, facts


def _score_tracks(tracks: dict, window_s: float = WINDOW_S,
                  model_name="constant velocity", predictor=None):
    """One scoring pass per track. Tracks too short for the window are skipped
    rather than padded."""
    scores = {}
    for label, (t, pos) in tracks.items():
        try:
            scores[label] = M.score_windows(t, pos, predictor or M.cv_predictor(),
                                            window_s=window_s, model_name=model_name,
                                            min_windows=3)
        except ValueError:
            continue
    return scores


def _pool(scores: dict) -> M.WindowScores:
    v = list(scores.values())
    return M.WindowScores(
        model=v[0].model, t_start_s=np.concatenate([s.t_start_s for s in v]),
        duration_s=v[0].duration_s,
        pred_disp_m=np.concatenate([s.pred_disp_m for s in v]),
        true_disp_m=np.concatenate([s.true_disp_m for s in v]),
        err_m=np.concatenate([s.err_m for s in v]),
        true_speed_ms=np.concatenate([s.true_speed_ms for s in v]),
        heading_change_deg=np.concatenate([s.heading_change_deg for s in v]),
        dim=v[0].dim)


def _speed_change(scores: dict) -> np.ndarray:
    """Per-window speed CHANGE: the difference in mean speed between a window
    and the one before it on the same track (first window of each track: 0).
    Derived from the authoritative WindowScores arrays, not from a second pass."""
    out = []
    for s in scores.values():
        d = np.diff(s.true_speed_ms, prepend=s.true_speed_ms[:1])
        out.append(d)
    return np.concatenate(out)


# --------------------------------------------------------------------------
# 6. CMU kinematic diversity (real motion, modeled sensor)
# --------------------------------------------------------------------------
def _cmu_pick(max_subjects: int = 30, walk_per_subject: int = 2, run_per_subject: int = 6):
    """Choose trials by what their OWN description says, and choose for the
    reason this corpus is here: running and subject spread. Matching the broad
    locomotion keyword list instead picks up 'forward jump' and 'walk, stop'
    trials, most of whose capture-volume seconds are the subject standing still
    at the start and end -- which is how a diversity corpus ends up with a
    median speed of 0.17 m/s and no running in it at all."""
    from sim.loaders.cmu_mocap import cmu_motion_search
    def literal(rows, words):
        return [r for r in rows if any(w in r["description"].lower() for w in words)]
    runs = literal(cmu_motion_search("run"), ("run", "jog"))
    walks = literal(cmu_motion_search("walk"), ("walk",))
    by = {}
    for r in runs:
        by.setdefault(r["subject"], {"run": [], "walk": []})["run"].append(r)
    for r in walks:
        by.setdefault(r["subject"], {"run": [], "walk": []})["walk"].append(r)
    # subjects that have BOTH first (they give a within-subject speed contrast)
    order = sorted(by, key=lambda s: (-(len(by[s]["run"]) > 0), -(len(by[s]["walk"]) > 0), s))
    picked = []
    for s in order[:max_subjects]:
        picked += sorted(by[s]["run"], key=lambda x: x["trial"])[:run_per_subject]
        picked += sorted(by[s]["walk"], key=lambda x: x["trial"])[:walk_per_subject]
    return sorted(picked, key=lambda r: (r["subject"], r["trial"]))


def build_cmu_diversity(max_subjects: int = 30):
    try:
        picked = _cmu_pick(max_subjects=max_subjects)
    except DatasetNotFoundError as e:
        print(f"SKIP 07_cmu_diversity: {e.path}")
        return
    tracks, facts, samp_speed, samp_run = {}, [], [], []
    n_frozen_total, n_trials_frozen, seen = 0, 0, set()
    for r in picked:
        label = f"{r['subject']:02d}_{r['trial']:02d}"
        if label in seen:                            # the site lists some trials twice
            continue
        seen.add(label)
        try:
            d = load_cmu_trial(r["subject"], r["trial"])
        except Exception as e:                       # a missing trial is not fatal
            print(f"  skip CMU {r['subject']}/{r['trial']}: {e}")
            continue
        # Split at held frames rather than trusting them: see
        # `load_cmu_trial`'s note. One frame of guard on each side, because the
        # resumed frame is the one carrying the impossible transient.
        n_frozen_total += d["n_frozen"]
        n_trials_frozen += int(d["n_frozen"] > 0)
        # dilate by two frames each way: the impossible transient sits on the
        # frame where motion RESUMES, and a central-difference speed smears it
        # one frame further in both directions
        bad = d["frozen"].copy()
        for shift in (1, 2):
            bad[shift:] |= d["frozen"][:-shift]
            bad[:-shift] |= d["frozen"][shift:]
        keep = ~bad
        cuts = np.flatnonzero(np.diff(keep.astype(int)) != 0) + 1
        is_run = ("run" in r["description"].lower() or "jog" in r["description"].lower())
        for j, seg in enumerate(np.split(np.arange(d["t_s"].size), cuts)):
            if seg.size < 12 or not keep[seg[0]]:
                continue
            slabel = label if cuts.size == 0 else f"{label}#{j}"
            ts, ps = d["t_s"][seg], d["pos_enu_m"][seg][:, :2]
            # speed from the SEGMENT's own positions: the trial-wide gradient
            # still straddles the removed frames at a segment edge
            sp = np.linalg.norm(np.gradient(ps, ts, axis=0), axis=1)
            tracks[slabel] = (ts - ts[0], ps)
            samp_speed.append(sp)
            samp_run.append(np.full(sp.size, is_run))
            facts.append({"subject": r["subject"], "trial": r["trial"],
                          "segment": j, "description": r["description"],
                          "duration_s": float(ts[-1] - ts[0]),
                          "speed_p50_ms": float(np.median(sp)),
                          "speed_p90_ms": float(np.percentile(sp, 90)),
                          "speed_max_ms": float(sp.max()),
                          "is_run_trial": is_run,
                          "heading_alignment_deg": d["heading_alignment_deg"]})
    if not tracks:
        print("SKIP 07_cmu_diversity: no CMU trials loaded.")
        return
    fs = 1.0 / np.median(np.diff(next(iter(tracks.values()))[0]))
    speed_all = np.concatenate(samp_speed)
    is_run_trial = np.concatenate(samp_run)

    # TWO different questions, and this corpus answers them differently.
    # (1) What speeds does it CONTAIN? Per-sample, and the answer includes real
    #     running: these trials reach 4 m/s, which no cleared real-IMU set does.
    # (2) What can it SCORE at the chapter's window? Much less, because a CMU
    #     capture-volume run trial is 1.2-1.4 s end to end -- shorter than one
    #     1 s window plus the causal lookback in front of it. So the running row
    #     of a WINDOWED table stays empty even here, and saying otherwise would
    #     be the exact dishonesty the empty-row rule exists to prevent.
    sc = _score_tracks(tracks)
    sc_short = _score_tracks(tracks, window_s=0.5, model_name="constant velocity")
    too_short = [lab for lab in tracks if lab not in sc]
    pooled = _pool(sc)
    dspeed = _speed_change(sc)
    rowsp = M.speed_pockets(pooled)
    print(M.pocket_table_text(rowsp, "CMU windowed speed pockets, 1.0 s (CV baseline)"))
    if sc_short:
        print(M.pocket_table_text(M.speed_pockets(_pool(sc_short)),
                                  "CMU windowed speed pockets, 0.5 s (CV baseline)"))
    running = pooled.true_speed_ms >= 2.0
    run_samples = speed_all >= 2.0
    arrays = {
        "speed_ms": pooled.true_speed_ms, "speed_change_ms": dspeed,
        "heading_change_deg": pooled.heading_change_deg, "cv_err_m": pooled.err_m,
        "track_labels": np.array(list(sc.keys())),
        "track_index": np.concatenate([np.full(len(s), i) for i, s in enumerate(sc.values())]),
        "trials_json": json.dumps(facts),
        "n_segments_kept": np.int64(len(tracks)),
        "n_trials_fetched": np.int64(len(seen)),
        "n_frozen_frames": np.int64(n_frozen_total),
        "n_trials_with_frozen_frames": np.int64(n_trials_frozen),
        "n_trials": np.int64(len(sc)),
        "n_trials_too_short_for_window": np.int64(len(too_short)),
        "trials_too_short": np.array(too_short),
        "n_subjects": np.int64(len({f["subject"] for f in facts})),
        "n_windows": np.int64(len(pooled)), "seconds": np.float64(len(pooled) * WINDOW_S),
        "window_s": np.float64(WINDOW_S),
        "running_window_fraction": np.float64(float(running.mean())),
        "running_seconds": np.float64(float(running.sum() * WINDOW_S)),
        # per-SAMPLE distribution: the diversity axis this corpus is here for
        "sample_speed_ms": speed_all[::4],          # decimated to 30 Hz for the cache
        "sample_from_run_trial": is_run_trial[::4],
        "sample_rate_hz": np.float64(fs),
        "sample_speed_p50_ms": np.float64(float(np.median(speed_all))),
        "sample_speed_p90_ms": np.float64(float(np.percentile(speed_all, 90))),
        "sample_speed_p99_ms": np.float64(float(np.percentile(speed_all, 99))),
        "sample_speed_max_ms": np.float64(float(speed_all.max())),
        "sample_running_fraction": np.float64(float(run_samples.mean())),
        "sample_running_seconds": np.float64(float(run_samples.sum() / fs)),
        "total_seconds": np.float64(float(speed_all.size / fs)),
        "speed_p50_ms": np.float64(float(np.median(pooled.true_speed_ms))),
        "speed_p90_ms": np.float64(float(np.percentile(pooled.true_speed_ms, 90))),
        "speed_max_ms": np.float64(float(pooled.true_speed_ms.max())),
        "pocket_json": json.dumps([r.as_dict() for r in rowsp]),
        "pocket_half_second_json": json.dumps(
            [r.as_dict() for r in M.speed_pockets(_pool(sc_short))] if sc_short else []),
        "disclosure": "real motion (optical capture), modeled sensor -- not a measured IMU",
    }
    # prove the synthesized-sensor path on one trial, and record its bandwidth
    from sim.config import imu_params_from_yaml
    from sim.mocap_imu import cmu_synth_imu
    params = imu_params_from_yaml(Path(__file__).resolve().parent / "sim" / "configs"
                                  / "noise_budget.yaml")
    ex = max(facts, key=lambda f: f["speed_max_ms"])       # a running trial
    s = cmu_synth_imu(ex["subject"], ex["trial"], params=params, seed=SEED)
    arrays["example_trial"] = f"{ex['subject']:02d}_{ex['trial']:02d}"
    arrays["example_accel_ms2"] = s.accel
    arrays["example_gyro_rads"] = s.gyro
    arrays["example_t_s"] = s.t
    arrays["example_accel_bandwidth_hz"] = np.float64(s.truth["accel_bandwidth_hz"])
    arrays["example_seed"] = np.int64(s.truth["seed"])
    arrays["sensor_model_config"] = "book/code/sim/configs/noise_budget.yaml"
    print(f"  {arrays['n_trials_fetched']} trials fetched / {arrays['n_subjects']} subjects, "
          f"{arrays['total_seconds']:.0f} s of capture; per-SAMPLE speed P50 "
          f"{arrays['sample_speed_p50_ms']:.2f} P90 {arrays['sample_speed_p90_ms']:.2f} "
          f"P99 {arrays['sample_speed_p99_ms']:.2f} max {arrays['sample_speed_max_ms']:.2f} m/s; "
          f"running (>=2 m/s) {arrays['sample_running_fraction'] * 100:.1f} % of samples "
          f"= {arrays['sample_running_seconds']:.0f} s")
    print(f"  windowed at {WINDOW_S:.1f} s: {arrays['n_trials']} trials scoreable, "
          f"{arrays['n_trials_too_short_for_window']} too short; running WINDOWS "
          f"{arrays['running_window_fraction'] * 100:.1f} % "
          f"({arrays['running_seconds']:.0f} s); example trial "
          f"{arrays['example_trial']} synthesized accel bandwidth "
          f"{arrays['example_accel_bandwidth_hz']:.1f} Hz")
    # R4.18/R4.20(ii): metadata only, content untouched. A cache has to say which
    # population it describes; "789 locomotion trials" is not a span until it says
    # WHICH trials and over what the numbers were computed.
    arrays["span"] = (
        f"CMU Graphics Lab motion capture, locomotion trials only, up to "
        f"{max_subjects} subjects, WHOLE trials with no clipping. Per-SAMPLE speeds "
        f"cover every captured frame; WINDOWED quantities cover the trials long "
        f"enough to hold one {WINDOW_S:.1f} s window, and the trials excluded for "
        "being shorter are counted rather than dropped silently.")
    arrays["definitions"] = json.dumps({
        "kind": "DOCUMENTED-SYNTHETIC inertial data synthesized from real mocap "
                "kinematics (R4.2). Allowed for the manifold-distribution figure and "
                "the capacity/speed ablations, where kinematic diversity IS the point; "
                "DISALLOWED for uncertainty numbers and for the case-study model, "
                "where the sensor's own error statistics are the subject",
        "speed_sample": "per-frame horizontal speed from a central difference of the "
                        "root trajectory -- NOT the net-displacement window speed the "
                        "pocket table uses (R4.15); the two are not interchangeable and "
                        "both are emitted with distinct prefixes",
        "speed_window": f"net displacement over a {WINDOW_S:.1f} s window / the window, "
                        "matching sim.metrics.WindowScores.true_speed_ms",
        "running": "speed >= 2.0 m/s; unlike the cleared real corpus this source DOES "
                   "contain running, which is why it carries the capacity ablation",
    })
    _write("07_cmu_diversity", arrays, {
        "purpose": "Ch7 capacity/speed ABLATION support: the kinematic diversity (subjects, "
                   "speeds, running) that no cleared real-IMU set has. CH7-R4.2 scope: "
                   "manifold distribution + speed/capacity ablations ONLY; never "
                   "uncertainty numbers, never the case study",
        "data_source": {
            "kind": "hybrid: real motion, modeled sensor",
            "dataset": "CMU Graphics Lab Motion Capture Database",
            "citation": "mocap.cs.cmu.edu (CMU Graphics Lab)",
            "license": "free for research; may be included in commercially-sold products; "
                       "may not be resold directly",
            "motion": "Vicon 120 Hz ROOT (pelvis) pose; trial descriptions scraped from the "
                      "database's own index, not assumed",
            "sensor": "sim.mocap_imu.imu_from_pose + sim.imu_model (eq:accel-model / "
                      "eq:gyro-model), seed 20260727, params from noise_budget.yaml",
            "trials": facts,
        },
        "method": {"evaluator": "sim.metrics.score_windows + speed_pockets (ONE evaluator)",
                   "window_s": WINDOW_S,
                   "selection": "trials whose own description literally says walk / run / jog; "
                                "up to 6 run and 2 walk trials per subject",
                   "two_distributions": "per-SAMPLE speed (what the corpus contains, running "
                                        "included) and per-WINDOW scores (what it can support "
                                        "at the chapter's window) are reported separately",
                   "frame": "ENU-style Z-up; horizontal plane scored"},
        "honest_limits": [
            "The sensor is MODELED, not measured: every caption built from this says "
            "'real motion, modeled sensor' in those words.",
            "Acceleration is a second derivative of optical position, so it is smoother "
            "than a real accelerometer above the smoother's bandwidth (recorded per cache).",
            "The mount is rigid to the pelvis: no fabric damping, pocket slop or hand tremor.",
            "CAPTURE-VOLUME LIMIT, and it bites exactly where the corpus was wanted: a run "
            "trial is 1.2-1.4 s end to end, SHORTER than one 1 s window plus its causal "
            "lookback. So the corpus supplies real running SPEEDS (up to about 4 m/s) but "
            "almost no running WINDOWS -- the running row of a windowed table stays empty "
            "even here, and a 0.5 s window is the most the running material supports.",
            "Nothing here supports a long-horizon drift claim, for the same reason.",
            "The windowed baseline errors at running speed are dominated by hard "
            "acceleration out of a standstill inside a short capture volume, not by "
            "steady-state running, so they are not comparable with the steady-walking "
            "numbers from the real corpus. This cache is for the DISTRIBUTION and the "
            "capacity ablation, which is also all CH7-R4.2 permits.",
            "Held frames are SPLIT on, never interpolated: the cache records how many "
            "frames and trials were affected so the repair is visible.",
        ],
    })


def main():
    print("== 07_cmu_diversity ==")
    build_cmu_diversity()
    print("Done.")


if __name__ == "__main__":
    main()
