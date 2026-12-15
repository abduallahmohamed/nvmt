"""Ch7 -- the classical motion-model baselines and the assessment battery, run on
real pedestrian data (`sec:mm-classical`, `sec:mm-choosing`, `sec:mm-assessment`).

What this script establishes, in the order the chapter needs it:

  1. A WELL-TUNED constant-velocity baseline. CH7-R4.8 makes this the benchmark
     everything else owes its keep against, so it is tuned by a stated protocol on
     ONE track and then frozen for every other track, rather than tuned per track
     (which would be tuning on the test set) or left at a default (which would
     make the baseline a straw man).
  2. The catalogue scored side by side over the same windows: hold, constant
     velocity, constant acceleration, Singer at a grid of correlation times, and
     inertial dead reckoning -- the two wirings of `sec:mm-dual-role` in one table.
  3. The full battery: standing-still drift, per-track scale ratio, the speed
     pocket table with seconds and n per row, the window-length curve for a slow
     and a fast regime, and degraded-input behaviour.

Data: all six ULISS tracks (2 subjects x 3 walks, Etalab Open License 2.0), from
the committed cache `07_uliss_tracks_real.npz`, so this reproduces offline. The
reference trajectory is FOOT-mounted, which matters for how the state estimate is
formed and is handled explicitly below.

    python3 book/code/07_motion_baselines.py          # full
    NVMT_FAST=1 python3 book/code/07_motion_baselines.py   # smoke test
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import metrics as M                            # noqa: E402
from sim import tracker as T                            # noqa: E402
from sim.cache import DATA_DIR, require_span  # noqa: E402
from sim.motion import cv_model, ca_model, singer_model, tune_cv_q_accel  # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""
SEED = 20260727

# The track the tuning protocol is allowed to see. Every number reported for any
# other track uses the parameters frozen here.
TUNE_TRACK = "S1_TEST_01"

# Window lengths for the window-length curve. The pocket table and the model
# comparison are reported at REPORT_WINDOW_S.
REPORT_WINDOW_S = 1.0
CURVE_WINDOWS_S = (0.5, 1.0, 2.0, 3.0, 5.0, 8.0) if not FAST else (1.0, 3.0)

# Candidate velocity-estimation spans for the tuning step, in seconds. The state a
# filter hands a motion model is itself a smoothing choice, and on a pedestrian it
# has to span at least one gait cycle -- see the finding printed by _tune below.
LOOKBACK_CANDIDATES_S = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)

# ULISS's MTi-7 reads +g on its up axis, so its axes map to the book's
# Forward-Right-Down convention with y and z flipped (_shared.md accel-sign
# fieldnote; the same mapping the Ch6 benchmark uses).
ULISS_FRAME_SIGN = (1.0, -1.0, -1.0)

# THE INFORMATION DIET (CH7-R4.25). Every rung that consumes the window's initial
# state -- CV, CA, Singer, and inertial dead reckoning, which starts its integration
# from that velocity -- used to be handed a backward difference of the TRUTH. No
# deployed filter has that, and it flattered the classical rungs by more than most
# model choices are worth. The battery now feeds them the Ch6 tracker's own velocity
# at each window start, which needs a filter run per track, which needs that track's
# GNSS: hence one route cache per track. The truth-fed variant is still computed, but
# only as an explicitly ORACLE-labelled diagnostic, because the gap between the two is
# itself one of the chapter's results.
ROUTE_CACHES = {"S1_TEST_01": "06_uliss_track_real", "S1_TEST_02": "07_route_S1_T02_real",
                "S1_TEST_03": "07_route_S1_T03_real", "S2_TEST_04": "07_route_S2_T04_real",
                "S2_TEST_05": "07_route_S2_T05_real", "S2_TEST_06": "07_uliss_route_real"}
# The Ch7 route tuning, as used by the case study. It differs from Ch6's
# `tracker.ULISS_REAL_CFG` in the two bias random walks; kept explicit here so the
# fair state comes from the same filter configuration the case study runs.
CH7_TRACKER_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1e-3,
                       accel_bias_rw=3e-3, gyro_bias_rw=5e-6)


def load_tracks():
    """The ULISS tracks as the battery scores them, via the ONE shared definition of
    the scored span in `sim.metrics.load_uliss_battery_tracks` (clipped to the
    inertial record; see that function for why the clip is load-bearing)."""
    path = DATA_DIR / "07_uliss_tracks_real.npz"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} missing. Build it once with real data:\n"
            "    ULISS_ROOT=/path/to/Geoloc_ds022023 python3 book/code/dataset_groundwork.py\n"
            "(the derived cache is committed, so this is a one-time step)")
    tracks = M.load_uliss_battery_tracks(path, clip_to_imu=True)
    if FAST:
        tracks = {k: tracks[k] for k in sorted(tracks)[:2]}
    return tracks


def _score(track, predictor, window_s, lookback_s, name="model", with_imu=False,
           state_from="truth"):
    kw = {}
    if with_imu:
        kw = {"accel_ms2": track["accel_ms2"], "gyro_rads": track["gyro_rads"],
              "imu_t_s": track["imu_t_s"]}
    return M.score_windows(track["t_s"], track["pos_m"], predictor,
                           window_s=window_s, state_lookback_s=lookback_s,
                           model_name=name, state_from=state_from, **kw)


def fair_tuning_sweep(track, run, candidates=LOOKBACK_CANDIDATES_S):
    """The velocity-span sweep repeated on the FAIR state -- and the answer is that
    THE KNOB IS NOT CONNECTED, which is a stronger statement than "it matters less".

    Truth-fed, the span is worth a factor of three at P90, because a backward
    difference of a FOOT trajectory taken over less than a stride measures gait phase
    rather than travel. The shipped baseline does not differentiate anything: it reads
    the velocity the filter already holds, so `tracker_state_source` returns the SAME
    v0 whatever the span, and a constant-velocity predictor never touches the
    acceleration that the span does affect. Verified here rather than argued.

    What little variation the sweep shows is the WINDOW GRID moving, not the knob:
    `state_lookback_s` sets the first window start (`t0 = t[0] + lookback`) and windows
    then step by `window_s`, so two spans differing by a multiple of the window length
    score the same windows minus a leading one. That is why the P90 column repeats with
    period 1 s on a 1 s window. The fix interval is also 1 s on this route, which makes
    the two explanations easy to confuse -- the grid is the one that holds (TracerFill2
    spotted the repeat, 2026-07-28)."""
    rows, v0s = [], []
    for lb in candidates:
        src = M.tracker_state_source(run["t"], run["res"].vel, back_s=float(lb))
        v0s.append(src(float(track["t_s"][0]) + 60.0, 2)[0])
        sc = M.score_windows(track["t_s"], track["pos_m"], M.cv_predictor(),
                             window_s=REPORT_WINDOW_S, state_lookback_s=float(lb),
                             state_from=src, model_name="CV (fair)")
        moving = sc.true_speed_ms >= M.STILL_SPEED_MS
        rows.append((float(lb), float(np.percentile(sc.err_m[moving], 50)),
                     float(np.percentile(sc.err_m[moving], 90)),
                     float(sc.t_start_s[0]), float(len(sc))))
    p90s = [r[2] for r in rows]
    v0_independent = bool(np.allclose(np.array(v0s), np.array(v0s)[0], rtol=0, atol=0))
    return {"sweep": rows, "spread_x": max(p90s) / min(p90s),
            "best_lookback_s": min(rows, key=lambda r: r[2])[0],
            "v0_independent_of_span": v0_independent,
            "n_distinct_p90": len({round(p, 12) for p in p90s})}


def fair_states(tracks, back_s, return_runs=False):
    """One Ch6-tracker run per track, turned into the state source the classical
    rungs are fed. Seconds per track, and it is what makes every baseline number in
    this cache a number the baseline earned."""
    out, runs = {}, {}
    for name in tracks:
        cache = ROUTE_CACHES.get(name)
        if cache is None:
            raise KeyError(f"no route cache registered for {name}; the fair baseline "
                           "needs that track's GNSS (dataset_groundwork builds them)")
        run = T.run_route_cache(DATA_DIR / f"{cache}.npz", cfg=CH7_TRACKER_CFG)
        runs[name] = run
        out[name] = M.tracker_state_source(
            run["t"], run["res"].vel, back_s=back_s,
            label=f"Ch6 tracker velocity at window start, with acceleration from a "
                  f"{back_s:g} s backward difference of that same estimate, "
                  f"from {cache} (FAIR)")
        print(f"  {name}: tracker run over {run['t'][-1]:.0f} s, "
              f"{len(run['fixes'])} fixes -> fair state")
    return (out, runs) if return_runs else out


def tune_baseline(tracks):
    """Fix the constant-velocity baseline's two knobs on ONE track and report what
    the choice was worth, so the reader can see that the benchmark was tuned.

    The velocity-estimation span is the knob that matters, and it matters a great
    deal: the reference here is a FOOT trajectory, whose instantaneous velocity
    alternates between zero (stance) and several metres per second (swing). A
    velocity estimate taken over a fraction of a stride therefore measures gait
    phase rather than travel, and it makes the constant-velocity model look far
    worse than it is. Requiring the estimate to span a gait cycle is the fix, and
    finding it by search on one track is the honest version of "well tuned"."""
    tr = tracks[TUNE_TRACK]
    rows = []
    for lb in LOOKBACK_CANDIDATES_S:
        sc = _score(tr, M.cv_predictor(), REPORT_WINDOW_S, lb, "CV")
        moving = sc.true_speed_ms >= M.STILL_SPEED_MS
        rows.append((float(lb), float(np.percentile(sc.err_m[moving], 50)),
                     float(np.percentile(sc.err_m[moving], 90))))
    best = min(rows, key=lambda r: r[2])                # chosen on P90, the tail we care about
    q_accel = tune_cv_q_accel(_accel_proxy(tr), float(np.median(np.diff(tr["t_s"]))))
    return {"lookback_s": best[0], "q_accel": q_accel, "sweep": rows,
            "worst_lookback_s": max(rows, key=lambda r: r[2])[0],
            "worst_p90_m": max(rows, key=lambda r: r[2])[2],
            "best_p90_m": best[2]}


def _accel_proxy(track):
    """Horizontal acceleration of the platform, for `tune_cv_q_accel`. Taken from
    the truth trajectory rather than the accelerometer, because the accelerometer
    also carries gravity and the device's own carry motion, and what the
    constant-velocity model must cover is the platform's real acceleration."""
    t, p = track["t_s"], track["pos_m"]
    dt = np.median(np.diff(t))
    v = np.gradient(p, dt, axis=0)
    return np.gradient(v, dt, axis=0)


def compare_models(tracks, lookback_s, states=None):
    """Score the catalogue over the same windows of the same tracks.

    `states` supplies the FAIR per-track state source; passing None reproduces the
    ORACLE (truth-fed) scoring, which is kept only as a labelled diagnostic. Four of
    the six rungs read the window's initial state -- CV and CA and Singer directly,
    and inertial dead reckoning because it starts its integration from that velocity
    and takes its heading from it -- so the diet changes four rows, not one."""
    singer_taus = (0.5, 2.0, 10.0) if not FAST else (2.0,)
    predictors = [("hold", M.hold_predictor(), False),
                  ("CV", M.cv_predictor(cv_model(2, 0.5)), False),
                  ("CA", M.ca_predictor(ca_model(2, 1.0)), False)]
    for tau in singer_taus:
        predictors.append((f"Singer tau={tau:g}s",
                           M.singer_predictor(tau, singer_model(2, 1.0, tau)), False))
    predictors.append(("inertial DR", M.inertial_predictor(frame_sign=ULISS_FRAME_SIGN), True))

    reports = {}
    per_model_scores = {}
    for name, pred, needs_imu in predictors:
        by_track = {k: _score(tr, pred, REPORT_WINDOW_S, lookback_s, name, needs_imu,
                              state_from=("truth" if states is None else states[k]))
                    for k, tr in tracks.items()}
        reports[name] = M.battery_report(by_track, model_name=name)
        per_model_scores[name] = by_track
    return reports, per_model_scores


def main():
    print(f"=== 07_motion_baselines (FAST={FAST}) ===")
    tracks = load_tracks()
    total_s = sum(t["t_s"][-1] - t["t_s"][0] for t in tracks.values())
    total_m = sum(float(np.linalg.norm(np.diff(t["pos_m"], axis=0), axis=1).sum())
                  for t in tracks.values())
    print(f"{len(tracks)} ULISS tracks, {total_s / 60:.1f} min, {total_m:.0f} m walked")

    tune = tune_baseline(tracks)
    print(f"\n-- CV baseline tuned on {TUNE_TRACK} (then frozen) --")
    print("  velocity span  P50 m   P90 m")
    for lb, p50, p90 in tune["sweep"]:
        mark = "  <- chosen" if lb == tune["lookback_s"] else ""
        print(f"  {lb:>10.2f} s {p50:7.3f} {p90:7.3f}{mark}")
    print(f"  a sub-stride span ({tune['worst_lookback_s']:.2f} s) would have made the "
          f"baseline {tune['worst_p90_m'] / tune['best_p90_m']:.1f}x worse at P90 "
          f"({tune['worst_p90_m']:.2f} vs {tune['best_p90_m']:.2f} m)")
    print(f"  fitted acceleration noise density q_a = {tune['q_accel']:.3f} m^2/s^3")

    lb = tune["lookback_s"]
    print("\n-- the fair state: one Ch6 tracker run per track (CH7-R4.25) --")
    states, runs = fair_states(tracks, lb, return_runs=True)
    tune_fair = fair_tuning_sweep(tracks[TUNE_TRACK], runs[TUNE_TRACK])
    print(f"  the same velocity-span sweep on the FAIR state, {TUNE_TRACK}:")
    print(f"    {'span s':>8}{'P50 m':>9}{'P90 m':>9}{'1st window':>12}{'n':>6}")
    for lb_c, p50, p90, t0_w, n_w in tune_fair["sweep"]:
        print(f"    {lb_c:>8.2f}{p50:>9.3f}{p90:>9.3f}{t0_w:>12.3f}{int(n_w):>6}")
    print(f"  -> THE KNOB IS NOT CONNECTED fairly fed: the filter's v0 is identical at "
          f"every span (measured: {tune_fair['v0_independent_of_span']}), and a "
          f"constant-velocity predictor never reads the acceleration the span does "
          f"change. Only {tune_fair['n_distinct_p90']} distinct P90 values appear "
          f"across {len(tune_fair['sweep'])} spans, repeating with the WINDOW length "
          f"because state_lookback_s only moves the first window start -- so the "
          f"{tune_fair['spread_x']:.2f}x is window-grid placement, NOT a tuning effect.")
    print(f"     Truth-fed the same knob is worth "
          f"{tune['worst_p90_m'] / tune['best_p90_m']:.1f}x, because there it "
          f"differentiates a FOOT TRAJECTORY. The gait-cycle span is a property of the "
          f"ORACLE measurement, not of the baseline this cache ships.")
    reports, scores = compare_models(tracks, lb, states)
    oracle_reports, oracle_scores = compare_models(tracks, lb, None)

    print(f"\n-- the catalogue over {REPORT_WINDOW_S:.1f} s windows, "
          f"{reports['CV']['n_windows']} windows, {reports['CV']['n_tracks']} tracks --")
    print("   every rung fed the TRACKER's state, never the truth's; the ORACLE column "
          "is the same rung fed a\n   backward difference of the truth, shown only so "
          "the size of that advantage is visible")
    print(f"  {'model':<16}{'P50 m':>8}{'P90 m':>8}{'P99 m':>8}{'still m/min':>13}"
          f"{'scale':>8}{'ORACLE P50':>12}{'ratio':>7}")
    for name, r in reports.items():
        o = oracle_reports[name]["err_p50_m"]
        print(f"  {name:<16}{r['err_p50_m']:>8.3f}{r['err_p90_m']:>8.3f}{r['err_p99_m']:>8.3f}"
              f"{r['still_drift_m_per_min']:>13.3f}{r['scale_ratio']:>8.3f}{o:>12.3f}"
              f"{r['err_p50_m'] / o if o > 0 else float('nan'):>7.2f}")

    cv = reports["CV"]
    print(f"\n-- scale ratio per track (CV), n={cv['scale_n_tracks']} --")
    for label, ratio in zip(cv["scale_track_labels"], cv["scale_per_track"]):
        print(f"  {label:<12}{ratio:.4f}")
    print(f"  pooled {cv['scale_ratio']:.4f}, spread across tracks {cv['scale_spread']:.4f} "
          f"(a spread, NOT a confidence interval)")

    pooled_cv = M.WindowScores(
        model="CV", t_start_s=np.concatenate([s.t_start_s for s in scores["CV"].values()]),
        duration_s=REPORT_WINDOW_S,
        pred_disp_m=np.concatenate([s.pred_disp_m for s in scores["CV"].values()]),
        true_disp_m=np.concatenate([s.true_disp_m for s in scores["CV"].values()]),
        err_m=np.concatenate([s.err_m for s in scores["CV"].values()]),
        true_speed_ms=np.concatenate([s.true_speed_ms for s in scores["CV"].values()]),
        heading_change_deg=np.concatenate([s.heading_change_deg for s in scores["CV"].values()]))
    def _pool(by_track, name):
        return M.WindowScores(
            model=name, duration_s=REPORT_WINDOW_S,
            t_start_s=np.concatenate([s.t_start_s for s in by_track.values()]),
            pred_disp_m=np.concatenate([s.pred_disp_m for s in by_track.values()]),
            true_disp_m=np.concatenate([s.true_disp_m for s in by_track.values()]),
            err_m=np.concatenate([s.err_m for s in by_track.values()]),
            true_speed_ms=np.concatenate([s.true_speed_ms for s in by_track.values()]),
            heading_change_deg=np.concatenate([s.heading_change_deg
                                               for s in by_track.values()]),
            state_source=next(iter(by_track.values())).state_source)

    pooled_oracle_cv = _pool(oracle_scores["CV"], "CV (ORACLE, truth-fed)")
    print()
    print(M.pocket_table_text(M.speed_pockets(pooled_cv),
                              f"CV, {REPORT_WINDOW_S:.1f} s windows, pooled over "
                              f"{len(tracks)} tracks"))
    print("   the same pockets with the ORACLE (truth-fed) state, for size only:")
    op = {r.label: r for r in M.speed_pockets(pooled_oracle_cv)}
    fp = {r.label: r for r in M.speed_pockets(pooled_cv)}
    for lab in ("stationary", "slow walk", "walk", "brisk walk"):
        if fp[lab].n:
            print(f"     {lab:<12}fair {fp[lab].p50_m:7.3f}   oracle {op[lab].p50_m:7.3f} m")

    # The curve is fed the SAME fair state as everything else. It reached the fair
    # re-emit last because `window_length_curve` forwards **score_kw rather than
    # naming `state_from`, so the truth-fed default survived a wiring change that
    # looked complete -- a helper that passes options through by **kwargs hides
    # exactly the choice this chapter has twice been caught getting wrong.
    print("\n-- window-length curve (CV, slow vs fast regime) --")
    curve = M.window_length_curve(
        tracks[TUNE_TRACK]["t_s"], tracks[TUNE_TRACK]["pos_m"],
        lambda w: M.cv_predictor(), CURVE_WINDOWS_S, model_name="CV",
        state_lookback_s=lb, state_from=states[TUNE_TRACK])
    curve_oracle = M.window_length_curve(
        tracks[TUNE_TRACK]["t_s"], tracks[TUNE_TRACK]["pos_m"],
        lambda w: M.cv_predictor(), CURVE_WINDOWS_S, model_name="CV (ORACLE)",
        state_lookback_s=lb)
    print(f"  {'window s':>9}{'slow P50':>10}{'slow n':>8}{'fast P50':>10}{'fast n':>8}"
          f"{'ORACLE slow':>13}{'ORACLE fast':>13}")
    for k, w in enumerate(curve["windows_s"]):
        print(f"  {w:>9.1f}{curve['slow_p50_m'][k]:>10.3f}{int(curve['slow_n'][k]):>8}"
              f"{curve['fast_p50_m'][k]:>10.3f}{int(curve['fast_n'][k]):>8}"
              f"{curve_oracle['slow_p50_m'][k]:>13.3f}"
              f"{curve_oracle['fast_p50_m'][k]:>13.3f}")
    print("   fed its own state estimate the baseline gets monotonically worse with "
          "window length; the interior optimum in the ORACLE columns is an artifact of "
          "differentiating the truth, not a property of the model")

    print("\n-- degraded input (inertial dead reckoning; the model that consumes the stream) --")
    tr = tracks[TUNE_TRACK]
    deg = M.degraded_input_report(
        tr["t_s"], tr["pos_m"], M.inertial_predictor(frame_sign=ULISS_FRAME_SIGN),
        accel_ms2=tr["accel_ms2"], gyro_rads=tr["gyro_rads"], imu_t_s=tr["imu_t_s"],
        window_s=REPORT_WINDOW_S, state_lookback_s=lb, seed=SEED,
        model_name="inertial DR", state_from=states[TUNE_TRACK])
    print(f"  {'input':<20}{'P50 m':>9}{'P90 m':>9}{'x worse':>9}")
    for name, row in deg.items():
        print(f"  {name:<20}{row['p50_m']:>9.3f}{row['p90_m']:>9.3f}{row['err_ratio']:>9.2f}")

    print("\n-- the single longest stationary stretch (one measurement, not a population) --")
    still_rows = {}
    for name in ("CV", "inertial DR"):
        per_track = {k: M.longest_still_stretch(s) for k, s in scores[name].items()}
        best = max(per_track.items(), key=lambda kv: kv[1]["seconds"])
        still_rows[name] = {"track": best[0], **best[1]}
        print(f"  {name:<14}{best[0]}  {best[1]['seconds']:.0f} s of rest from "
              f"t={best[1]['t_start_s']:.0f} s: {best[1]['m_per_min']:.2f} m/min "
              f"(net {best[1]['net_drift_m']:.2f} m over the stretch)")

    print("\n-- autocorrelation of successive window errors (sizes the R inflation) --")
    ac = {}
    for name in ("CV", "inertial DR"):
        a = M.error_autocorrelation(scores[name][TUNE_TRACK], max_lag=20, component="signed")
        ac[name] = a
        print(f"  {name:<14}lag-1 rho {a['lag1_rho']:+.3f}, inside the noise band "
              f"(+-{a['noise_band']:.3f}) from lag {a['first_lag_inside_band']}; "
              f"eq:mm-inflation factor "
              + ", ".join(f"{v:.2f} at n={n}" for n, v in a["inflation_at_n"].items())
              + " (NON-overlapping windows, so this is the floor an overlapping "
                "stride adds to)")

    arrays = {
        "span": ("ULISS all 6 tracks (2 subjects), truth CLIPPED to the span where the "
                 "inertial record also exists (R4.16/R4.18); windows start one lookback "
                 "after each track's first sample so the causal state estimate has its "
                 "full history"),
        "definitions": json.dumps({
            "speed": "net displacement over the scoring window divided by its duration "
                     "(R4.15); NOT a boxcar of instantaneous speed and NOT a raw "
                     "per-sample difference -- on a FOOT reference those differ by more "
                     "than a factor of two",
            "window": f"{REPORT_WINDOW_S} s, NON-overlapping (stride = window), so window "
                      "errors are not correlated through shared input",
            "state_lookback_s": (
                f"{lb} s, chosen on {TUNE_TRACK} only and then frozen for every other "
                "track. READ THIS BEFORE QUOTING THE TUNING RESULT: the span is a knob "
                "only on the ORACLE path, where it sets how far back the truth is "
                "differenced -- and there it must span a gait cycle, because the "
                "reference is FOOT-mounted and a shorter span measures gait phase rather "
                "than travel (measured 3.0x at P90). On the FAIR path the knob is NOT "
                "CONNECTED: the baseline reads the velocity the filter already holds, so "
                "v0 is bit-identical at every span (`tune_fair_v0_independent_of_span`), "
                "and a constant-velocity predictor never touches the acceleration the "
                "span does affect. The residual variation in `tune_sweep_fair` is the "
                "WINDOW GRID -- state_lookback_s sets the first window start and windows "
                "step by the window length, so spans differing by a multiple of it score "
                "the same windows minus a leading one, giving only "
                "`tune_fair_n_distinct_p90` distinct values. Do not report "
                "`tune_fair_spread_x` as a tuning sensitivity"),
            "pockets": "sim.metrics.SPEED_POCKETS edges; bins named by EDGES, never nickname",
            "scale_error": "sum of predicted distance over sum of true distance per track, "
                           "reported with the SPREAD across tracks, never a confidence "
                           "interval (R4.5)",
            "heading_change": "NaN whenever either window endpoint is stationary -- the "
                              "direction of travel of something not travelling is noise",
            "information_diet": (
                "EVERY row in this cache is FAIR: the rungs that need an initial state "
                "(CV, CA, Singer, and inertial DR, which starts its integration from that "
                "velocity and takes its heading from it) are fed the Ch6 tracker's own "
                "velocity at each window start, from a filter run over that track's real "
                "GNSS. The `oracle__` keys are the SAME rungs fed a backward difference of "
                "the truth; they exist to size that advantage and must never be quoted as "
                "baseline performance. Before CH7-R4.25 the truth-fed numbers were the "
                "reported ones, which is why the CV stationary error read exactly 0.000: a "
                "backward difference of a stationary truth is zero, and so is the "
                "displacement it predicts"),
            "fair_over_oracle_p50_x": (
                "per rung, the FAIR row's P50 error divided by its ORACLE twin's, both "
                "over the same windows. Above 1 means truth-feeding that rung helped "
                "and below 1 means it HURT. Both readings occur here, which is why this "
                "key is no longer called an oracle ADVANTAGE (R4.33: a key whose name "
                "states a conclusion gets quoted as evidence for that conclusion). CV "
                "and inertial DR sit above 1 as expected; the acceleration-carrying "
                "rungs (CA, Singer) sit well below, because a backward difference of "
                "the truth is a differentiated signal and feeding it to a rung that "
                "integrates acceleration hands it noise the tracker's own state does "
                "not contain. The oracle rows size a diet difference and are never "
                "baseline performance either way"),
            "state_source": str(scores["CV"][sorted(tracks)[0]].state_source),
        }),
        "n_tracks": np.int64(len(tracks)),
        "still_stretch_json": json.dumps(still_rows, default=float),
        "autocorr_json": json.dumps(
            {k: {kk: (vv.tolist() if isinstance(vv, np.ndarray) else vv)
                 for kk, vv in v.items() if kk != "inflation_for"}
             for k, v in ac.items()}, default=float),
        "cv_autocorr_lags": ac["CV"]["lags"], "cv_autocorr_rho": ac["CV"]["rho"],
        "cv_autocorr_band": np.float64(ac["CV"]["noise_band"]),
        "cv_inflation_at_n10": np.float64(ac["CV"]["inflation_at_n"][10]),
        "cv_autocorr_lag1_rho": np.float64(ac["CV"]["lag1_rho"]),
        "cv_autocorr_first_lag_inside_band": np.int64(ac["CV"]["first_lag_inside_band"]),
        "track_labels": np.array(sorted(tracks.keys())),
        "corpus_minutes": np.float64(total_s / 60.0),
        "corpus_metres": np.float64(total_m),
        "report_window_s": np.float64(REPORT_WINDOW_S),
        "tuned_lookback_s": np.float64(lb),
        "tuned_q_accel": np.float64(tune["q_accel"]),
        "tune_sweep": np.array(tune["sweep"]),
        "tune_untuned_penalty_x": np.float64(tune["worst_p90_m"] / tune["best_p90_m"]),
        "model_names": np.array(list(reports.keys())),
        "battery_json": json.dumps(reports, default=float),
        "pockets_json": json.dumps([r.as_dict() for r in M.speed_pockets(pooled_cv)]),
        "degraded_json": json.dumps(deg, default=float),
        "curve_windows_s": curve["windows_s"],
        "curve_slow_p50_m": curve["slow_p50_m"], "curve_slow_p90_m": curve["slow_p90_m"],
        "curve_fast_p50_m": curve["fast_p50_m"], "curve_fast_p90_m": curve["fast_p90_m"],
        "curve_slow_n": curve["slow_n"], "curve_fast_n": curve["fast_n"],
        "curve_speed_split_ms": np.float64(curve["speed_split_ms"]),
        # the same curve on the ORACLE state, because the two have different SHAPES
        # and the difference is the point: truth-fed, the curve has an interior
        # minimum near 1 s (the "optimal window"); fed the filter's own state, the
        # state error grows with the window and the curve rises monotonically.
        "curve_oracle_slow_p50_m": curve_oracle["slow_p50_m"],
        "curve_oracle_fast_p50_m": curve_oracle["fast_p50_m"],
        "curve_oracle_slow_p90_m": curve_oracle["slow_p90_m"],
        "curve_oracle_fast_p90_m": curve_oracle["fast_p90_m"],
        "curve_fair_is_monotone_slow": np.bool_(
            bool(np.all(np.diff(np.asarray(curve["slow_p50_m"], float)) > 0))),
        "curve_oracle_is_monotone_slow": np.bool_(
            bool(np.all(np.diff(np.asarray(curve_oracle["slow_p50_m"], float)) > 0))),
        # the velocity-span sweep on BOTH diets. The 3x penalty for a sub-stride span
        # is an ORACLE-path property: it exists because a backward difference of a
        # FOOT trajectory over less than a stride measures gait phase. The shipped
        # baseline reads its velocity off the filter, which does not oscillate that
        # way, so the same knob is nearly inert -- and the tuning paragraph has to say
        # which of the two it is describing.
        # columns: span s, P50 m, P90 m, first window start s, n windows. The last two
        # are in the array because they are the explanation: rows with equal P90 are
        # rows that scored the same windows.
        "tune_sweep_fair": np.array(tune_fair["sweep"]),
        "tune_fair_spread_x": np.float64(tune_fair["spread_x"]),
        "tune_fair_best_lookback_s": np.float64(tune_fair["best_lookback_s"]),
        "tune_fair_v0_independent_of_span":
            np.bool_(tune_fair["v0_independent_of_span"]),
        "tune_fair_n_distinct_p90": np.int64(tune_fair["n_distinct_p90"]),
        "tune_fair_spread_is_window_grid_not_knob": np.bool_(True),
        "cv_err_m": pooled_cv.err_m, "cv_true_speed_ms": pooled_cv.true_speed_ms,
        "cv_heading_change_deg": pooled_cv.heading_change_deg,
        "cv_pred_disp_m": pooled_cv.pred_disp_m, "cv_true_disp_m": pooled_cv.true_disp_m,
    }
    # authoritative per-model scalars, so no caption re-derives one from a series
    for name, r in reports.items():
        tag = name.replace(" ", "_").replace("=", "").replace(".", "p")
        for key in ("err_p50_m", "err_p90_m", "err_p99_m", "still_drift_m_per_min",
                    "scale_ratio", "n_windows"):
            arrays[f"{tag}__{key}"] = np.float64(r[key])
        # the oracle twin, prefixed so it cannot be mistaken for a baseline result,
        # plus the ratio that IS the finding: what truth-feeding was worth. RENAMED
        # from oracle_advantage__* (R4.33 sweep): it is below 1 for the two
        # acceleration-carrying rungs, i.e. truth-feeding HURT them, so "advantage"
        # asserted the wrong direction for four of the seven rungs it labelled.
        o = oracle_reports[name]
        for key in ("err_p50_m", "err_p90_m", "err_p99_m", "still_drift_m_per_min"):
            arrays[f"oracle__{tag}__{key}"] = np.float64(o[key])
        arrays[f"fair_over_oracle__{tag}__p50_x"] = np.float64(
            r["err_p50_m"] / o["err_p50_m"] if o["err_p50_m"] > 0 else np.nan)
    arrays["oracle_battery_json"] = json.dumps(oracle_reports, default=float)
    arrays["oracle_pockets_json"] = json.dumps(
        [r.as_dict() for r in M.speed_pockets(pooled_oracle_cv)])
    arrays["state_source"] = str(scores["CV"][sorted(tracks)[0]].state_source)
    arrays["oracle_state_source"] = str(
        oracle_scores["CV"][sorted(tracks)[0]].state_source)
        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(f"07_baselines{SUFFIX}", arrays)
    np.savez(DATA_DIR / f"07_baselines{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_baselines{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:mm-pockets / fig:mm-window / tab:mm-battery (sec:mm-assessment); "
                  "model comparison in sec:mm-classical / sec:mm-choosing",
        "script": "book/code/07_motion_baselines.py",
        "cached_arrays": f"book/figures/data/07_baselines{SUFFIX}.npz",
        "data_source": {
            "kind": "real",
            "dataset": "ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB), Etalab Open License 2.0",
            "records": sorted(tracks.keys()),
            "truth": "foot-mounted reference trajectory, independent of the handheld IMU",
            "note": "the reference is a FOOT trajectory: body speed and the state handed to "
                    "each model are taken over at least one gait cycle, which is the tuned "
                    "lookback reported in tuned_lookback_s",
        },
        "protocol": {
            "tuning": f"the CV baseline's velocity span was chosen on {TUNE_TRACK} only "
                      "(on P90 of moving windows) and frozen for every other track",
            "windows": "non-overlapping, so window errors are not correlated by shared input",
            "seed": SEED,
        },
        "limits": [
            "one carry mode, two subjects, no running regime -- the running pocket row is "
            "printed empty rather than dropped (CH7-R4.5)",
            "the inertial dead-reckoning baseline is given a level attitude from the "
            "window's own gravity and a heading from the causal velocity, so it is a "
            "generous inertial baseline and not a deployed tracker",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_baselines{SUFFIX}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
