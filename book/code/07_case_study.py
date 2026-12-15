"""Ch7 held-out real-route dropout comparison (`sec:mm-case-study`).

Runs coast, constant-velocity and learned displacement updates on the same masked
ULISS outage and evaluator. Loads the committed subject-disjoint checkpoint; trains
nothing. Raw and recalibrated learned covariance are compared without presuming
which wins. Prepared C_w_n/z_m/R_m packets remain fixed during filtering: this is a
result conditional on the supplied window frame, not an uncertain-anchor estimator
or a measurement of degraded tracker-heading inference. The v3 fixed-frame clone
algorithm and historical v2 outcomes are distinguished in the cache provenance.

Run: python3 book/code/07_case_study.py (NVMT_FAST=1 for the fast arm).
"""
import json
import hashlib
import os
import sys
from math import comb
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import learned_motion as L                       # noqa: E402
from sim import metrics as M                              # noqa: E402
from sim import tracker as T                              # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""

# The route: the held-out subject's longest walk (ULISS S2/TEST_06), cached with its
# real 1 Hz NAV-PVT fixes by `dataset_groundwork.build_uliss_track`. The battery
# cache carries no GNSS -- the model never sees a fix -- so the filter-level study
# needs this second route cache, and it must belong to the TEST subject.
ROUTE_CACHE = "07_uliss_route_real"
ROUTE_TRACK = "S2_TEST_06"
ROUTE_LABEL = "S2/TEST_06"                  # subject/record, as ULISS names it

# The outage: a window of the real route with every satellite fix masked out. 60 s is
# long enough that the process model decides the outcome and short enough that a
# consumer handheld has not left the map (Ch6 measured 60 s of coasting at P50 647 m).
OUTAGE_START_S = 120.0
OUTAGE_S = 60.0 if not FAST else 20.0
# Several placements, so no directional claim rests on one window. The placement
# turns out to dominate everything, which is itself the finding.
SWEEP_STARTS = ((60.0, 120.0, 180.0, 240.0) if not FAST else (60.0, 120.0))

# The tracker configuration ULISS needs (Ch6: a consumer handheld wants a loose gate
# and higher Q, or the gate death-spirals).
CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1e-3,
           accel_bias_rw=3e-3, gyro_bias_rw=5e-6)

# --------------------------------------------------------------------------
# v2 (2026-07-29): VERSIONED RE-PUBLISH after the clone-window lag fix. The headline
# of this note is what did NOT move: every verdict this section argues from survived
# the fix, and only the magnitudes shifted.
# --------------------------------------------------------------------------
REPUBLISH_NOTE = (
    "v2 (2026-07-29), a VERSIONED RE-PUBLISH. Cause of the delta: `sim/tracker.py` opened a "
    "stochastic clone BEFORE closing the previous one, so with this study's contiguous 1 s "
    "windows (EVAL_STRIDE_S == WINDOW_S) a closing step could not also be an opening step and "
    "every window after the first was anchored ONE SAMPLE LATE, making its predicted "
    "displacement short by one sample. Fixed and gated by "
    "`tests/test_motion.py::test_back_to_back_window_increments_measure_the_whole_window`. "
    "WHAT MOVED: the fused arms' error magnitudes, by 1-4 %, which is enough to change every "
    "cell of the placement table at one decimal (CV median 10.23 -> 10.66 m, learned-recal "
    "10.38 -> 10.70, learned-raw 11.16 -> 11.45, CV/recal ratio 0.985 -> 0.996). Quote v2 or "
    "v1 consistently; do not mix them in one sentence. "
    "WHAT DID NOT MOVE -- and this is the part to read: EVERY VERDICT KEY IS BIT-IDENTICAL TO "
    "v1. Recalibrated beats raw at 4 of 4 placements (sign-test p = 0.0625 unchanged), the "
    "learned model beats tuned constant velocity at 1 of 4, coasting beats every increment at "
    "1 of 4, and the coast arm is identical TO THE BIT because it runs no increments -- which "
    "is the control proving the delta is confined to the cloning path. The chapter's argument "
    "is unchanged; its numerals are not."
)

REPUBLISH_PROV = {
    "version": 2,
    "date": "2026-07-29",
    "kind": "versioned re-publish (not a re-run of the same code)",
    "delta_cause": ("clone-window lag in sim/tracker.py: the open-clone check ran before the "
                    "close-clone block, so back-to-back windows were anchored one sample late"),
    "fix_commit": "b26003a (sim/tracker.py + tests/test_motion.py)",
    "verdict_keys_bit_identical_to_v1": [
        "sweep_raw_better_count", "sweep_recal_better_count", "sweep_learned_beats_cv_count",
        "sweep_coast_wins_count", "sweep_raw_vs_recal_sign_test_p", "sweep_n_placements",
        "sweep_coast_p50_median_m", "sweep_coast_p50_min_m", "sweep_coast_p50_max_m",
        "sweep_coast_spread_ratio", "tracker_alone_inertial_coast__p50_m",
        "tracker_alone_inertial_coast__p90_m", "tracker_alone_inertial_coast__p99_m",
        "tracker_alone_inertial_coast__max_m", "no_outage_reference__p50_m",
        "no_outage_reference__p90_m", "no_outage_reference__p99_m",
        "no_outage_reference__max_m", "overconfidence_factor", "n_increments",
        "inc_applied_cv", "inc_applied_learned_raw", "inc_applied_learned_recal",
        "inc_gated_learned_raw", "route_track", "route_is_held_out", "model_seed",
        "model_train_tracks", "model_val_tracks", "model_test_tracks", "model_n_params",
        "outage_start_s", "outage_s", "n_fixes_masked", "sweep_starts_s", "span",
        "definitions", "fig_ref_xy_m", "fig_coast_xy_m", "fig_full_fix_xy_m",
    ],
    "verdict_keys_that_moved": "none",
    "arm": "FAST smoke-test (shorter outage, 2 placements); no printed number reads it"
           if FAST else "FULL book arm (60 s outage, 4 placements)",
}
if FAST:
    REPUBLISH_NOTE += (
        " THIS IS THE FAST (SMOKE-TEST) ARM: a 20 s outage at 2 placements, not the book's "
        "60 s at 4. No printed number reads it, and the medians quoted above are the FULL "
        "arm's."
    )


# Current algorithm version; older numerical narratives remain historical only.
REPUBLISH_PROV = {
    "version": 3, "date": "2026-09-12",
    "causes": ["joint current-observation conditioning now updates historical position and attitude means using the prior cross covariance",
               "fixed externally supplied packet frame uses zero historical-attitude measurement Jacobian",
               "joint right-error covariance resets follow nominal injections, including current reset at increment closure"],
    "measurement_model": "C_w_n, z_m, R_m remain fixed; results are conditional on the supplied frame, not an estimated uncertain-anchor implementation",
    "historical_v2": REPUBLISH_PROV,
    "historical_v2_note": REPUBLISH_NOTE,
    "working_tree_sources": {str(p.relative_to(Path(__file__).resolve().parents[2])):
        hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [Path(__file__), Path(__file__).resolve().parent/'sim/tracker.py',
         Path(__file__).resolve().parent/'sim/attitude.py']},
}
REPUBLISH_NOTE = ("v3 (2026-09-12): joint historical means/covariance resets and fixed packet-frame Jacobian repaired. "
                  "Read current named arrays/headline numbers; historical v2 outcomes are preserved only in provenance history. "
                  "No tuning, measurement rotation, or model retraining accompanies this algorithm repair.")


def _load_route():
    z = np.load(DATA_DIR / f"{ROUTE_CACHE}.npz", allow_pickle=True)
    t = z["imu_t_s"]; acc = z["imu_accel_ms2"]; gyr = z["imu_gyro_rads"]
    flip = np.array([1.0, -1.0, -1.0])          # ULISS FLU -> book FRD
    fixes = [T.GpsFix(t=float(z["gnss_t_s"][k]), pos_ned=z["gnss_pos_ned_m"][k],
                      pos_std=z["gnss_pos_std_m"][k],
                      vel_ned=z["gnss_vel_ned_ms"][k],
                      vel_std=np.full(3, float(z["gnss_vel_std_ms"][k])))
             for k in range(len(z["gnss_t_s"]))]
    foot = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    return t, acc * flip, gyr * flip, fixes, z["foot_t_s"], foot


def _run(t, acc, gyr, fixes, increments=None):
    q0 = T.init_attitude_ned(acc[0])
    ekf = T.LooselyCoupledEKF(**CFG)
    return ekf.run(t, gyr, acc, fixes, q0=q0, p0=fixes[0].pos_ned,
                   v0=fixes[0].vel_ned, increments=increments)


CURRENT_DIAGNOSTIC_DEFINITIONS = {
    'cloning': 'Fixed external packet frame C_w_n: position Jacobian blocks +C.T and -C.T, zero historical attitude block. Joint current/clone means and covariance condition on intervening observations with matching right-error resets. The uncertain-anchor derivation is a different measurement model.'}


def main():
    print(f"=== 07_case_study (FAST={FAST}) ===")
    t, acc, gyr, fixes, foot_t, foot_xy = _load_route()
    t0, t1 = OUTAGE_START_S, OUTAGE_START_S + OUTAGE_S
    kept = [f for f in fixes if not (t0 <= f.t <= t1)]
    print(f"route {ROUTE_TRACK}: {t[-1]:.0f} s, {len(fixes)} fixes; outage "
          f"{t0:.0f}-{t1:.0f} s masks {len(fixes) - len(kept)} fixes")

    # the alignment is fixed once, on the full-fix run
    full = _run(t, acc, gyr, fixes)
    est_full = np.stack([np.interp(foot_t, t, full.pos[:, 0]),
                         np.interp(foot_t, t, full.pos[:, 1])], axis=1)
    aligned_full = T.align_trajectory_2d(est_full, foot_xy)
    # the rigid transform that alignment implies, reused for every configuration
    A = np.linalg.lstsq(np.c_[est_full, np.ones(len(est_full))], aligned_full, rcond=None)[0]

    def track_of(res):
        """A run's horizontal track on the reference's own time base, in the alignment
        fixed above. The figure's curves and the evaluator's errors come from this one
        function, so a drawn track cannot disagree with the number printed beside it."""
        est = np.stack([np.interp(foot_t, t, res.pos[:, 0]),
                        np.interp(foot_t, t, res.pos[:, 1])], axis=1)
        return np.c_[est, np.ones(len(est))] @ A

    def errors(res, a, b):
        """THE evaluator. Horizontal error against the independent foot reference over
        the window [a, b], with the 2-D alignment fixed on the full-fix run so a
        re-alignment cannot absorb the outage drift (the Ch6 discipline, reused
        deliberately). Every row of every table below comes through here, so the
        headline and the sweep cannot drift apart."""
        e = np.linalg.norm(track_of(res) - foot_xy, axis=1)
        return e[(foot_t >= a) & (foot_t <= b)]

    def score(res, label):
        s = M.summarize(errors(res, t0, t1))
        print(f"  {label:<34}P50 {s.p50:7.2f}  P90 {s.p90:7.2f}  max {s.max:7.2f} m")
        return {"label": label, "p50_m": s.p50, "p90_m": s.p90, "p99_m": s.p99,
                "max_m": s.max, "n": int(s.n)}

    # ---- the chapter's model, loaded rather than retrained ---------------------
    import torch                                              # noqa: F401
    ckpt = DATA_DIR / f"07_motion_model{SUFFIX}.pt"
    if not ckpt.exists():
        raise FileNotFoundError(
            f"{ckpt} missing -- run book/code/07_learned_model.py first; the case "
            "study deliberately does not train its own model (CH7-R4.22)")
    device = "mps" if not FAST else "cpu"
    # the guard is the point: this raises if the route is a track the model fitted
    model, norm, meta = L.load_checkpoint(ckpt, device=device,
                                          forbid_tracks=(ROUTE_TRACK,))
    print(f"  model: seed {meta['seed']} of the battery ({meta['seed_selection']}), "
          f"trained on {meta['train_tracks']}, validated on {meta['val_tracks']}; "
          f"{ROUTE_TRACK} is in its TEST set -- held out")

    tracks = M.load_uliss_battery_tracks(DATA_DIR / "07_uliss_tracks_real.npz",
                                         clip_to_imu=True, target_fs_hz=L.INPUT_FS_HZ,
                                         tracks=[ROUTE_TRACK])
    ws = L.make_windows(tracks, window_s=L.WINDOW_S, stride_s=L.EVAL_STRIDE_S,
                        nominal_fs_hz=L.INPUT_FS_HZ)
    zc = np.load(DATA_DIR / f"07_window_autocorr{SUFFIX}.npz", allow_pickle=True)
    overconf = float(zc["overconfidence_factor"])
    print(f"  recalibrating the model's sigma by the over-confidence factor measured "
          f"on THESE weights, {overconf:.1f}x (sqrt in sigma: {np.sqrt(overconf):.2f}x)")
    mean, sig = L.predict(model, ws, norm, device)

    # the tracker's own speed at outage onset, from the run that still had fixes up
    # to that moment: available to any deployed filter, and no truth in it
    i_onset = int(np.searchsorted(t, t0))
    cv_speed_ms = float(np.linalg.norm(full.vel[i_onset][:2]))
    print(f"  CV rung holds the tracker's own speed at outage onset: "
          f"{cv_speed_ms:.2f} m/s (no truth)")

    def increments_for(a, b, v_onset):
        """The three increment streams over [a, b], built from ONE set of model
        predictions: learned with recalibrated R, learned with raw R, and the tuned
        constant-velocity rung."""
        sel = (ws.t_start_s >= a) & (ws.t_start_s + L.WINDOW_S <= b)
        rec, raw, cv = [], [], []
        for k in np.where(sel)[0]:
            psi = float(ws.frame_yaw_rad[k])
            C = np.array([[np.cos(psi), -np.sin(psi), 0.0],
                          [np.sin(psi), np.cos(psi), 0.0], [0.0, 0.0, 1.0]])
            z3 = np.array([mean[k, 0], mean[k, 1], 0.0])
            s3 = np.array([sig[k, 0], sig[k, 1], 0.5])
            w0, w1 = float(ws.t_start_s[k]), float(ws.t_start_s[k] + L.WINDOW_S)
            rec.append(T.WindowIncrement(w0, w1, z3,
                                         np.diag((s3 * np.sqrt(overconf)) ** 2),
                                         C, gate_chi2=100.0))
            raw.append(T.WindowIncrement(w0, w1, z3, np.diag(s3 ** 2), C,
                                         gate_chi2=100.0))
            # The CV third line uses the tracker's OWN speed at the moment the fixes
            # stopped, held constant for the whole outage -- the last thing a filter
            # actually knows. Feeding it the truth speed per window would make it an
            # oracle rather than a baseline, and it would beat the learned model for a
            # reason that has nothing to do with either model.
            cv.append(T.WindowIncrement(w0, w1,
                                        np.array([v_onset * L.WINDOW_S, 0.0, 0.0]),
                                        np.eye(3) * 0.3 ** 2, C, gate_chi2=100.0))
        return rec, raw, cv

    inc_learned, inc_learned_raw, inc_cv = increments_for(t0, t1, cv_speed_ms)

    print(f"\n-- horizontal error over the {OUTAGE_S:.0f} s outage, vs the independent "
          "foot reference --")
    rows = [score(full, "no outage (reference)")]
    r_coast = _run(t, acc, gyr, kept)
    rows.append(score(r_coast, "tracker alone (inertial coast)"))
    r_cv = _run(t, acc, gyr, kept, increments=inc_cv)
    rows.append(score(r_cv, "+ constant-velocity increment"))
    r_lr = _run(t, acc, gyr, kept, increments=inc_learned_raw)
    rows.append(score(r_lr, "+ learned, RAW sigma"))
    r_lc = _run(t, acc, gyr, kept, increments=inc_learned)
    rows.append(score(r_lc, "+ learned, recalibrated sigma"))
    # the same run objects the table was scored from, kept for the figure's tracks
    rows_res = {"coast": r_coast, "cv": r_cv, "learned_raw": r_lr, "learned_recal": r_lc}
    print(f"\n  increments applied: CV {r_cv.inc_applied}/{len(inc_cv)}, "
          f"learned-raw {r_lr.inc_applied}/{len(inc_learned_raw)} "
          f"(gated {r_lr.inc_rejected}), learned-recal {r_lc.inc_applied}"
          f"/{len(inc_learned)} (gated {r_lc.inc_rejected})")
    print(f"  increment innovation d^2 (3 dof): CV {np.mean(r_cv.inc_d2):.2f}, "
          f"learned-raw {np.mean(r_lr.inc_d2):.2f}, "
          f"learned-recal {np.mean(r_lc.inc_d2):.2f}")

    coast = rows[1]["p50_m"]
    best = min(rows[2:], key=lambda r: r["p50_m"])
    print(f"\n  VERDICT: the best process model over the outage is "
          f"'{best['label']}' at P50 {best['p50_m']:.2f} m against the coast's "
          f"{coast:.2f} m ({coast / best['p50_m']:.1f}x better)")
    lr = [r for r in rows if r["label"].startswith("+ learned, recal")][0]
    cv = [r for r in rows if r["label"].startswith("+ constant")][0]
    print(f"  learned vs constant velocity: {lr['p50_m']:.2f} vs {cv['p50_m']:.2f} m "
          f"-> the learned model {'BEATS' if lr['p50_m'] < cv['p50_m'] else 'does NOT beat'} CV")

    # ---- the SAME comparison over several outage placements -------------------
    # One masked window cannot support a directional claim about raw versus
    # recalibrated sigma (Neo's n=1 caveat). Sweep the placement and report the
    # spread; the sweep costs one tracker run per configuration per placement and
    # nothing else, because the model and its increments are already computed.
    print(f"\n-- the same head-to-head at {len(SWEEP_STARTS)} outage placements --")
    print(f"  {'start s':>8}{'coast':>10}{'+CV':>9}{'+raw':>9}{'+recal':>9}"
          f"   raw better?")
    sweep = []
    for st in SWEEP_STARTS:
        en = st + OUTAGE_S
        kept_s = [f for f in fixes if not (st <= f.t <= en)]
        v_onset = float(np.linalg.norm(full.vel[int(np.searchsorted(t, st))][:2]))
        rec_s, raw_s, cv_s = increments_for(st, en, v_onset)
        if len(rec_s) < 5:
            continue

        def p50(res):
            return float(np.percentile(errors(res, st, en), 50))
        row = {"start_s": float(st),
               "coast_p50_m": p50(_run(t, acc, gyr, kept_s)),
               "cv_p50_m": p50(_run(t, acc, gyr, kept_s, increments=cv_s)),
               "raw_p50_m": p50(_run(t, acc, gyr, kept_s, increments=raw_s)),
               "recal_p50_m": p50(_run(t, acc, gyr, kept_s, increments=rec_s))}
        row["raw_better"] = bool(row["raw_p50_m"] < row["recal_p50_m"])
        sweep.append(row)
        print(f"  {st:>8.0f}{row['coast_p50_m']:>10.2f}{row['cv_p50_m']:>9.2f}"
              f"{row['raw_p50_m']:>9.2f}{row['recal_p50_m']:>9.2f}"
              f"   {'yes' if row['raw_better'] else 'NO'}")
    # A sign test on four placements, published rather than left to be done by hand:
    # four out of four in one direction is p = 0.0625 one-sided, which is suggestive
    # and not significant. The count alone invites a stronger reading than it earns.
    def sign_p(k, n):
        return float(0.5 ** n * sum(comb(n, j) for j in range(k, n + 1)))

    rr = np.array([r["raw_p50_m"] for r in sweep])
    rc = np.array([r["recal_p50_m"] for r in sweep])
    rv = np.array([r["cv_p50_m"] for r in sweep])
    rk = np.array([r["coast_p50_m"] for r in sweep])
    nr = int(sum(r["raw_better"] for r in sweep))
    print(f"\n  raw sigma beats recalibrated in {nr} of {len(sweep)} placements; "
          f"raw P50 median {np.median(rr):.2f} (range {rr.min():.2f}-{rr.max():.2f}), "
          f"recal median {np.median(rc):.2f} ({rc.min():.2f}-{rc.max():.2f})")
    print(f"  learned (recal) beats CV in {int(np.sum(rc < rv))} of {len(sweep)} "
          f"placements; CV median {np.median(rv):.2f} "
          f"({rv.min():.2f}-{rv.max():.2f})")
    print(f"  the coast alone spans {rk.min():.1f}-{rk.max():.1f} m across the same "
          f"{len(sweep)} placements ({rk.max() / rk.min():.1f}x) -- any single-outage "
          "number is one draw from a wide distribution")

    # values the caption caveat quotes, taken from the sweep this cache publishes

    _coast = [r["coast_p50_m"] for r in sweep]

    _coast_lo, _coast_hi = min(_coast), max(_coast)

    _coast_spread = _coast_hi / max(_coast_lo, 1e-9)

    _n_placements = len(sweep)


    arrays = {
        "span": (f"ULISS {ROUTE_LABEL}, a walk by the HELD-OUT "
                 f"subject, with satellite fixes MASKED over {t0:.0f}-{t1:.0f} s. The "
                 "model is the assessment battery's median-seed model, loaded from its "
                 "checkpoint and not retrained: trained on subject S1 "
                 f"({', '.join(meta['train_tracks'])}), validated on "
                 f"{', '.join(meta['val_tracks'])}, so this route is in its TEST set "
                 "and the chapter quotes ONE model everywhere (CH7-R4.22). Error is "
                 "scored over the outage window only, against the independent foot "
                 "reference, with the 2-D alignment fixed on the full-fix run so "
                 "re-alignment cannot absorb the drift"),
        "definitions": json.dumps({
            "split": "BY SUBJECT: subject S1 trains and validates, subject S2 is the "
                     "test set. This route belongs to S2. `load_checkpoint` raises if "
                     "the route appears in the model's train or validation tracks, so "
                     "the split is enforced by the code and not by a comment",
            "increment_frame": "the model's window-anchored frame; C_w_n is built from the "
                               "frame yaw the model was trained against. At inference a "
                               "deployed tracker supplies this heading and during an "
                               "outage that heading is itself degrading, so the benefit "
                               "reported here is OPTIMISTIC and heading degradation is a "
                               "rung on the fallback ladder",
            "R_recalibration": f"the model's raw sigma multiplied by sqrt of the measured "
                               f"over-confidence factor ({overconf:.2f}), measured on THESE "
                               "weights in 07_window_autocorr; the RAW-sigma variant is run "
                               "too because that comparison is the argument",
            "cv_increment": "speed at outage onset held constant over the outage, in the "
                            "same anchored frame -- the same information the filter has",
            "cloning": CURRENT_DIAGNOSTIC_DEFINITIONS['cloning'],
            "metric": "horizontal error vs the foot reference, P50/P90/max over the "
                      "outage; ONE evaluator serves the table and the sweep",
            "placement_sweep": "the same head-to-head at each start in "
                               f"{list(SWEEP_STARTS)} s, each masking {OUTAGE_S:.0f} s. "
                               "The sweep, not any single window, is the artifact",
            "figure_tracks": "the fig_*_xy_m series are the FOUR scored runs plus the "
                             "full-fix run and the reference, all on the reference's own "
                             "time base and all through the one alignment fixed on the "
                             "full-fix run. They are the same run objects the table above "
                             "was scored from, published rather than recomputed, so a "
                             "drawn track cannot disagree with the number beside it. "
                             "fig_outage_mask marks the drawn outage; "
                             "fig_sweep_outage_windows_s carries the other placements. "
                             "The WHOLE route is emitted, but fig_recommended_window_s "
                             "is the part worth drawing: lead-in before the fixes stop "
                             "and lead-out after they return, so the divergence and the "
                             "re-acquisition are both visible",
            "figure_scale_warning": "the coast reaches fig_coast_max_err_m inside the "
                                    "outage while the other three stay near ten metres, "
                                    "so on shared axes the coast flattens everything "
                                    "else into one line. That is a property of the data "
                                    "and not of the plot: the three process-model tracks "
                                    "need an inset or a broken axis to be separable at "
                                    "all. Form is the figure agent's call",
            # GENERATED, not typed. As a literal this carried the FULL arm's numbers
            # (5.6 to 98.8 m, spread 17.7x) into the _fast sidecar as well, whose own
            # cache reads 11.3 to 12.9 m with a spread of 1.14x -- wrong by a factor of
            # eight, in the arm nobody proofreads. A shared constant emitted into two
            # caches is TWO claims (banked 2026-07-29g; this is the same defect, found
            # again by the S5/S6 sweep).
            "caption_bound_caveat": (
                "this is ONE masked window at ONE placement. The sweep in this same "
                f"cache has the coast alone spanning {_coast_lo:.1f} to {_coast_hi:.1f} m "
                f"across {_n_placements} placements (sweep_coast_spread_ratio "
                f"{_coast_spread:.2f}x), so a caption that does not carry the spread "
                "invites the reader to over-read the cost of this particular outage"),
            "sign_test": "one-sided binomial on the raw-versus-recalibrated direction "
                         "across the placements: 4 of 4 is p = 0.0625, suggestive and "
                         "NOT significant. The count on its own reads stronger than it "
                         "is, so the p-value ships with it",
        }),
        # ---- the figure's tracks -------------------------------------------------
        # All four runs plus the reference on ONE time base (the foot reference's own),
        # in the SAME alignment every number above was scored in. These are the arrays
        # already computed for the headline placement, published rather than recomputed:
        # a figure drawn from a second run of the same thing is a second chance to
        # disagree with the table.
        "fig_t_s": foot_t,
        "fig_ref_xy_m": foot_xy,
        "fig_coast_xy_m": track_of(rows_res["coast"]),
        "fig_cv_xy_m": track_of(rows_res["cv"]),
        "fig_learned_recal_xy_m": track_of(rows_res["learned_recal"]),
        "fig_learned_raw_xy_m": track_of(rows_res["learned_raw"]),
        "fig_full_fix_xy_m": track_of(full),
        "fig_track_labels": np.array([
            "inertial coast", "constant-velocity increment",
            "learned, recalibrated sigma", "learned, raw sigma",
            "no outage (the alignment run)"]),
        "fig_track_keys": np.array([
            "fig_coast_xy_m", "fig_cv_xy_m", "fig_learned_recal_xy_m",
            "fig_learned_raw_xy_m", "fig_full_fix_xy_m"]),
        "fig_outage_t0_s": np.float64(t0),
        "fig_outage_t1_s": np.float64(t1),
        "fig_outage_mask": (foot_t >= t0) & (foot_t <= t1),
        # the whole route is emitted; this is the window worth DRAWING -- 20 s of
        # lead-in before the fixes stop and 40 s of lead-out after they return, so the
        # divergence and the re-acquisition are both on the page
        "fig_recommended_window_s": np.array([t0 - 20.0, t1 + 40.0]),
        "fig_coast_max_err_m": np.float64(float(np.max(
            np.linalg.norm(track_of(rows_res["coast"]) - foot_xy, axis=1)[
                (foot_t >= t0) & (foot_t <= t1)]))),
        "fig_sweep_outage_windows_s": np.array(
            [[float(s), float(s) + OUTAGE_S] for s in SWEEP_STARTS], dtype=float),
        "route_track": ROUTE_TRACK,
        "model_seed": np.int64(meta["seed"]),
        "model_train_tracks": np.array(meta["train_tracks"]),
        "model_val_tracks": np.array(meta["val_tracks"]),
        "model_test_tracks": np.array(meta["test_tracks"]),
        "route_is_held_out": np.bool_(ROUTE_TRACK in meta["test_tracks"]),
        "outage_start_s": np.float64(t0), "outage_s": np.float64(OUTAGE_S),
        "n_fixes_masked": np.int64(len(fixes) - len(kept)),
        "rows_json": json.dumps(rows, default=float),
        "sweep_json": json.dumps(sweep, default=float),
        "sweep_starts_s": np.array(SWEEP_STARTS, dtype=float),
        "sweep_n_placements": np.int64(len(sweep)),
        "sweep_raw_better_count": np.int64(nr),
        "sweep_raw_p50_median_m": np.float64(np.median(rr)),
        "sweep_raw_p50_min_m": np.float64(rr.min()),
        "sweep_raw_p50_max_m": np.float64(rr.max()),
        "sweep_recal_p50_median_m": np.float64(np.median(rc)),
        "sweep_recal_p50_min_m": np.float64(rc.min()),
        "sweep_recal_p50_max_m": np.float64(rc.max()),
        "sweep_cv_p50_median_m": np.float64(np.median(rv)),
        "sweep_cv_p50_min_m": np.float64(rv.min()),
        "sweep_cv_p50_max_m": np.float64(rv.max()),
        "sweep_coast_p50_median_m": np.float64(np.median(rk)),
        "sweep_coast_p50_min_m": np.float64(rk.min()),
        "sweep_coast_p50_max_m": np.float64(rk.max()),
        "sweep_coast_spread_ratio": np.float64(rk.max() / rk.min()),
        "sweep_recal_better_count": np.int64(len(sweep) - nr),
        "sweep_raw_vs_recal_sign_test_p": np.float64(
            sign_p(max(nr, len(sweep) - nr), len(sweep))),
        "sweep_learned_beats_cv_count": np.int64(int(np.sum(rc < rv))),
        "sweep_cv_over_recal_median_ratio": np.float64(np.median(rv) / np.median(rc)),
        "sweep_coast_over_recal_median_ratio": np.float64(np.median(rk) / np.median(rc)),
        # the placements where COASTING beat every increment: fusing a process model
        # is not free, and on this route it costs at the placement where the coast
        # happened to drift least
        "sweep_coast_wins_count": np.int64(int(np.sum(
            (rk < rv) & (rk < rc) & (rk < rr)))),
        "overconfidence_factor": np.float64(overconf),
        "n_increments": np.int64(len(inc_learned)),
        "inc_applied_cv": np.int64(r_cv.inc_applied),
        "inc_applied_learned_raw": np.int64(r_lr.inc_applied),
        "inc_applied_learned_recal": np.int64(r_lc.inc_applied),
        "inc_gated_learned_raw": np.int64(r_lr.inc_rejected),
        "inc_d2_mean_cv": np.float64(np.mean(r_cv.inc_d2)),
        "inc_d2_mean_learned_raw": np.float64(np.mean(r_lr.inc_d2)),
        "inc_d2_mean_learned_recal": np.float64(np.mean(r_lc.inc_d2)),
        "model_n_params": np.int64(sum(p.numel() for p in model.parameters())),
    }
    for r in rows:
        tag = (r["label"].replace(" ", "_").replace("(", "").replace(")", "")
               .replace(",", "").replace("+", "plus").replace("-", "_"))
        for key in ("p50_m", "p90_m", "p99_m", "max_m"):
            arrays[f"{tag}__{key}"] = np.float64(r[key])
    arrays["how_to_read"] = REPUBLISH_NOTE
    require_span(f"07_case_study{SUFFIX}", arrays)
    np.savez(DATA_DIR / f"07_case_study{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_case_study{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "fig:mm-case-study (sec:mm-case-study); fills FILL(07_case_study)",
        "script": "book/code/07_case_study.py",
        "cached_arrays": f"book/figures/data/07_case_study{SUFFIX}.npz",
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": {
            k: (float(arrays[k]) if np.ndim(arrays[k]) == 0
                else np.asarray(arrays[k]).tolist())
            for k in ("sweep_json", "sweep_coast_p50_median_m", "sweep_cv_p50_median_m",
                      "sweep_recal_p50_median_m", "sweep_raw_p50_median_m",
                      "sweep_cv_over_recal_median_ratio",
                      "sweep_coast_over_recal_median_ratio",
                      "sweep_coast_wins_count", "sweep_coast_spread_ratio",
                      "sweep_learned_beats_cv_count", "sweep_raw_better_count",
                      "sweep_raw_vs_recal_sign_test_p", "overconfidence_factor")
            if k in arrays and np.asarray(arrays[k]).dtype.kind in "fiub"
        } | {
            # The twelve cells SPELLED OUT in the sidecar, in the column order the
            # printed table uses. `sweep_json` in the npz holds the same rows, but a
            # chapter owner reading the sidecar should not have to open the npz and
            # re-map arm names onto columns to transcribe a table.
            "column_order": ["coast", "cv", "learned_recal", "learned_raw"],
            "placements": [
                {"start_s": r["start_s"],
                 "coast_p50_m": round(r["coast_p50_m"], 4),
                 "cv_p50_m": round(r["cv_p50_m"], 4),
                 "learned_recal_p50_m": round(r["recal_p50_m"], 4),
                 "learned_raw_p50_m": round(r["raw_p50_m"], 4),
                 "best_arm": min(("coast", r["coast_p50_m"]), ("cv", r["cv_p50_m"]),
                                 ("learned_recal", r["recal_p50_m"]),
                                 ("learned_raw", r["raw_p50_m"]), key=lambda kv: kv[1])[0]}
                for r in sweep],
            "estimator": ("sim.tracker.LooselyCoupledEKF at the ULISS REAL_CFG (loose gate, "
                          "raised Q), increments fused by stochastic cloning; the learned "
                          "arms use the committed held-out checkpoint, nothing retrained"),
            "metric": ("horizontal error vs the independent foot reference over the masked "
                       "outage, 2-D alignment FIXED on the full-fix run so re-alignment "
                       "cannot absorb the drift; see `span` for the population"),
        },
        "headline_numbers_note": "Current v3 named results are authoritative. Older outcomes in historical_v2 are history, not claims about this re-emission. Coast/no-fusion controls contain no increments; exact array comparisons are recorded in the repair handoff.",
        "republish": REPUBLISH_PROV,
        "limits": [
            "the increment uses the fixed prepared packet frame; results are conditional on that supplied frame and do not demonstrate estimation of uncertain anchor orientation",
            "one route and one subject: a filter-level demonstration, not a population "
            "claim. The placement sweep shows how wide one route already is",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_case_study{SUFFIX}.npz")
    print("\nDone.")


if __name__ == "__main__":
    if '--metadata-only' in sys.argv:
        from diagnostic_metadata import refresh
        refresh(__file__,f'07_case_study{SUFFIX}',CURRENT_DIAGNOSTIC_DEFINITIONS)
    else:main()
