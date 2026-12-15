"""`09p_doublecount` -- the feedback-loop hazard, witnessed twice (`sec:mp-prior`).

    python3 book/code/09p_doublecount.py               # full
    NVMT_FAST=1 python3 book/code/09p_doublecount.py   # smoke arm

THE QUESTION THE CHAPTER'S OWN SKEPTIC ASKS
-------------------------------------------
A forecast built from the filter's posterior is correlated with the state it is then
used to correct, and a Kalman update assumes it is not. The reported covariance then
shrinks while the true error does not, so every accuracy metric keeps looking fine and
the consistency statistic is the only thing that sees it.

ONE CACHE, TWO WITNESSES, AND THE WITNESS IS AN ARM-TOKEN PREFIX
----------------------------------------------------------------
    real_*    a REAL recording. TRUTH-FREE statistics only: NIS, the 2-dof
              Mahalanobis `nsq` against the filter's own covariance, radial coverage,
              the gate counts and the reacquisition family. NO NEES: the ULISS foot
              reference is not survey truth (MP-R10 B3).
    synth_*   a SYNTHETIC scenario whose truth is exact BY CONSTRUCTION, so NEES and
              ANEES against the chi-square band are available -- and it is labelled
              "synthetic (documented model, not measured)" in every key that reads it.

One `span` cannot describe both, so it says the cache holds two and the per-witness
detail sits beside it as `span_real` and `span_synth`.

WHY THE SYNTHETIC WITNESS RUNS ONLY THE SELF-CONDITIONED ARMS
--------------------------------------------------------------
Protocol section 4.2 names three arms: no prior, the self-conditioned prior with its
own covariance, and the same prior inflated. Those are exactly `synth_baseline`,
`synth_cv` and `synth_selfcond` under the roster's own meanings, so no token changes
meaning between the witnesses. The head arms (`pseudo`, `naive`) are deliberately
ABSENT from the synthetic witness: the head is a pedestrian inertial model and a
synthesised stream is not a pedestrian recording, so running it there would be a claim
about the head on data it has no business seeing. The absence is a key, not a gap.

THE REAL WITNESS IS A REDUNDANT PUBLICATION, ON PURPOSE
--------------------------------------------------------
`real_*` runs the SAME evaluator over the SAME pedestrian population as
`09p_case_study`'s `ped_*`, so the shared scalars must agree to the bit. A test asserts
it. Redundant publication of one cheap quantity is a deliberate cross-check and it is
how this book caught a reversed anisotropy once already.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prediction import core as C                          # noqa: E402
from prediction import corpora as CO                      # noqa: E402
from prediction import dropout as DR                      # noqa: E402
from prediction import head as HD                         # noqa: E402
from prediction import rungs as RG                        # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from sim import learned_motion as L                       # noqa: E402
from sim import metrics as MET                            # noqa: E402
from sim import tracker as T                              # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_doublecount_fast" if FAST else "09p_doublecount"   # LITERAL, both arms

# RW3-J5: the applied inflation is the VALIDATION value (09p_inflation_val); the
# test-record value ships only as `forecast_inflation_factor__testcal`.
INFLATION_SOURCE = "val"
REAL_ARMS = DR.ARMS                       # the full roster, on the real recording
SYNTH_ARMS = ("baseline", "cv", "selfcond")

# The synthetic witness. Every parameter is a stated model choice, not a measurement.
SYNTH_SEED = 7
SYNTH_DURATION_S = 300.0 if not FAST else 90.0
SYNTH_IMU_FS = 50.0
SYNTH_GPS_FS = 1.0
SYNTH_GAP_START_S = 120.0 if not FAST else 40.0
SYNTH_GAP_S = 60.0 if not FAST else 20.0
CHI2_ALPHA = 0.05
# The generator's own injected noise, passed EXPLICITLY rather than left at a
# default, so the filter's process noise below can be derived from it and a reader
# can check the derivation without reading another module.
SYNTH_ACCEL_NOISE_MS2 = 0.03
SYNTH_GYRO_NOISE_RADS = 1.0e-3


def synth_cfg() -> dict:
    """The witness filter's noise, DERIVED from the generator's own parameters.

    Not the deployed ULISS tuning, and the reason is the whole point of this
    witness. `07_case_study`'s configuration is a loose-gate, higher-Q tuning fitted
    to a real handheld's unmodelled errors; applied to a synthesised stream it makes
    the filter roughly eight times over-WIDE, and a baseline that is already outside
    its own consistency band cannot show a prior pushing it out. So the witness
    filter's densities come from the generator: a per-sample accelerometer noise of
    `SYNTH_ACCEL_NOISE_MS2` at `SYNTH_IMU_FS` is a velocity random walk of
    `sigma / sqrt(fs)`, and likewise for the gyro. The bias random walks are small
    and stated, because the generator injects CONSTANT biases and a filter that
    models them as random walks is already making an approximation this cache
    discloses rather than hides.
    """
    return dict(gate_chi2=100.0,
                accel_vrw=SYNTH_ACCEL_NOISE_MS2 / np.sqrt(SYNTH_IMU_FS),
                gyro_arw=SYNTH_GYRO_NOISE_RADS / np.sqrt(SYNTH_IMU_FS),
                accel_bias_rw=1e-5, gyro_bias_rw=1e-7)

CFG_YAML = HD.load_config()

HEADLINE_FAMILIES = {
    "real_*__pos_err__*": "REAL witness: horizontal error over the gap against the "
        "foot reference, pooled per-sample across placements.",
    "real_*__nsq__p50": "2-dof Mahalanobis against the filter's OWN covariance. "
        "Truth-free. NOT a NEES.",
    "real_*__nis__p50": "median normalised innovation squared over the satellite "
        "fixes.",
    "real_*__coverage_radial_2dof__at90": "fraction inside the filter's own 90 per "
        "cent ellipse over the gap.",
    "real_*__reported_sigma__p50_m": "what the filter SAYS, beside what happened.",
    "real_*__*_at_gap_end*": "the sigma/error pair at gap end and its ratio.",
    "real_*__*gate_reject__frac": "prior-packet and satellite-fix rejection fractions; "
        "different denominators.",
    "real_*__reacq_*": "what the first fixes after the gap saw.",
    "real_*__n_*": "populations and packet counts.",
    "real_*__state_source": "the arm's diet.",
    "real_*__truth_grade": "the foot reference is NOT survey truth, which is why this "
        "witness publishes no NEES.",
    "real_*__holdout_level": "subject-level.",
    "synth_*__nees__*": "SYNTHETIC ARM ONLY: NEES against EXACT truth, available "
        "because the generator produced the trajectory.",
    "synth_*__anees": "average NEES over the gap, 2 dof, against the chi-square band.",
    "synth_*__anees_over_baseline": "each arm's ANEES divided by the no-prior arm's. "
        "READ THIS FIRST: it is the statistic the feedback hazard predicts a DIRECTION "
        "for, and it survives an overall conservatism the absolute band test does not.",
    "synth_*__nees_nominal_band": "[lo, hi] chi-square band at 2 dof, alpha 0.05.",
    "synth_*__nees_inside_band": "whether ANEES lands inside it.",
    "synth_*__pos_err__*": "gap error against exact truth.",
    "synth_*__*": "the remaining synthetic-witness scalars.",
    "forecast_inflation_*": "the independence inflation of protocol 4.3, measured from "
        "the forecast's own error autocorrelation at the wiring horizon.",
    "synth_duration_s": "length of the synthetic record.",
    "synth_gap_s": "length of its masked gap.",
    "synth_gap_start_s": "where that gap starts.",
    "synth_*_fs_hz": "inertial and satellite rates of the synthetic stream.",
    "synth_seed": "the generator's seed; the only reproducibility claim available for "
        "a synthetic witness.",
    "contrast_pairs": "the conditioning pair and the independence pair.",
    "arm_design": "the 2x2 the roster really is.",
    "arm_denotes": "what an arm IS here, and what the witness prefix means.",
    "synth_generator": "the generator, its seed and every parameter.",
    "truth_grade": "what each witness's reference is.",
    "holdout_level": "what the real witness's holdout is at.",
}


def _ped_grid_params():
    node = CFG_YAML["dropout"]["pedestrian"]
    return dict(gap_s=float(node["gap_s"]), step_s=float(node["start_step_s"]),
                start_offset_s=float(node["start_offset_s"]),
                end_margin_s=float(node["end_margin_s"]))


# --------------------------------------------------------------------------
# the synthetic witness
# --------------------------------------------------------------------------

def _synthetic_record():
    """A synthetic winding walk with exact truth, its inertial stream and its fixes.

    `sim.tracker.simulate_tracker_scenario` is the book's own synthetic tracker
    scenario -- the generator `06_tracker_benchmark` already measures on -- rather
    than `sim.scenarios`, which holds IMU CALIBRATION scenarios and no trajectory or
    satellite generator at all. Named here because the protocol suggested the other
    module and a silent substitution is how a provenance line stops being true.

    The initial attitude is taken from the generator's own truth quaternion. That is
    an ORACLE initialisation and it is deliberate: this witness measures the feedback
    hazard, and a cold-start heading offset would put a second, larger effect in the
    same number.
    """
    t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(
        duration_s=SYNTH_DURATION_S, imu_fs=SYNTH_IMU_FS, gps_fs=SYNTH_GPS_FS,
        seed=SYNTH_SEED, accel_noise=SYNTH_ACCEL_NOISE_MS2,
        gyro_noise=SYNTH_GYRO_NOISE_RADS)
    rec = CO.Record(
        label="synthetic", corpus="synth", t_s=np.asarray(t, float),
        accel_ms2=np.asarray(acc, float), gyro_rads=np.asarray(gyr, float),
        fixes=fixes, truth_t_s=np.asarray(truth["t"], float),
        truth_pos_m=np.asarray(truth["pos"], float)[:, :2],
        imu_fs_hz=float(SYNTH_IMU_FS),
        truth_grade="SYNTHETIC (documented model, not measured): the truth is exact "
                    "by construction, which is why NEES is available here and "
                    "nowhere else in this chapter",
        q0=np.asarray(truth["quat"], float)[0].copy(),
        extra={"seed": SYNTH_SEED, "truth": truth})
    return rec, truth


def _synth_nees(run, rec) -> dict:
    """NEES and ANEES over the gap against EXACT truth, with the chi-square band.

    Horizontal position, 2 degrees of freedom, so it is the same shape as the
    truth-free `nsq` published on the real witness and the two can be read side by
    side -- with the standing caveat that one is a NEES and the other is not.
    """
    t0, t1 = run.gap_s
    res = run.res
    tt = np.asarray(rec.truth_t_s, float)
    sel = (tt >= t0) & (tt <= t1)
    est = np.stack([np.interp(tt, res.t, res.pos[:, 0]),
                    np.interp(tt, res.t, res.pos[:, 1])], axis=1)
    err = est - np.asarray(rec.truth_pos_m, float)[:, :2]
    var_n = np.interp(tt, res.t, np.asarray(res.P_diag, float)[:, 0])
    var_e = np.interp(tt, res.t, np.asarray(res.P_diag, float)[:, 1])
    cov = np.zeros((tt.size, 2, 2))
    cov[:, 0, 0] = var_n
    cov[:, 1, 1] = var_e
    nees = MET.nees(err[sel], cov[sel])
    lo, hi = MET.chi2_consistency_bounds(2, int(nees.size), alpha=CHI2_ALPHA)
    return {"nees__p50": float(np.percentile(nees, 50)),
            "nees__mean": float(np.mean(nees)),
            "anees": float(MET.anees(nees)),
            "nees_nominal_band": np.array([float(lo), float(hi)]),
            "nees_dof": 2, "nees_n": int(nees.size),
            "nees_inside_band": bool(lo <= MET.anees(nees) <= hi),
            "pos_err__p50_m": float(np.percentile(np.linalg.norm(err[sel], axis=1), 50))}


# --------------------------------------------------------------------------
# the real witness
# --------------------------------------------------------------------------

def _real_block():
    spec = RG.corpus_spec("ped", fast=FAST)
    records = RG.load_records("ped", spec["test_labels"])
    ws_by, _tracks = RG.windows_per_record(records, frame_sign=spec["frame_sign"])
    tuning = RG.frozen_tuning("ped", fast=FAST)
    tuned = dict(tuning["bare"])
    tuned["classical_rung"] = tuning["classical_rung"]
    gp = _ped_grid_params()
    infl = DR.measured_inflation("ped", fast=FAST, source=INFLATION_SOURCE)

    suffix = "_fast" if FAST else ""
    head_ckpt = Path(DATA_DIR) / f"{HD.HEAD_CKPT['pedestrian']}{suffix}.pt"
    head, hcfg, hrec = HD.load_head_checkpoint(head_ckpt)
    backbone, norm, _ = L.load_checkpoint(HD.backbone_path(fast=FAST))

    pools = {a: {"gap": [], "cons": [], "reacq": [], "n": 0} for a in REAL_ARMS}
    placements = []
    for rec in records:
        ws = ws_by[rec.label]
        anchors = RG.anchors_of(ws)
        head_f = HD.head_forecaster(backbone, head, norm, hcfg, windows=ws)
        full = CO.run_tracker(rec, spec["cfg"])
        align = DR.fit_alignment(full, rec)
        grid = DR.placement_grid(rec, **gp)
        if FAST:
            grid = grid[:2]
        for nominal in grid:
            j = int(np.argmin(np.abs(anchors - nominal)))
            t0 = float(anchors[j])
            if t0 + gp["gap_s"] > rec.overlap_s()[1]:
                continue
            fc = head_f(t0)
            placements.append((rec.label, t0))
            for arm in REAL_ARMS:
                run = DR.run_arm(rec, spec["cfg"], arm=arm, t_start_s=t0,
                                 gap_s=gp["gap_s"], tuned=tuned,
                                 head_forecaster=(lambda _t, f=fc: f),
                                 inflate_factor=infl["factor"])
                pools[arm]["gap"].append(align.errors(run.res, t0,
                                                      t0 + gp["gap_s"]))
                pools[arm]["cons"].append(DR.consistency(run, align))
                pools[arm]["reacq"].append(DR.reacquisition(run))
                pools[arm]["n"] += 1
    return dict(spec=spec, records=records, pools=pools, placements=placements,
                tuning=tuning, grid=gp, inflation=infl,
                head_checkpoint=head_ckpt.name,
                checkpoint_paths=[head_ckpt, HD.backbone_path(fast=FAST)])


def _synth_block():
    rec, truth = _synthetic_record()
    cfg = synth_cfg()
    tuning_vel = np.gradient(np.asarray(truth["vel"], float)[:, :2],
                             1.0 / SYNTH_IMU_FS, axis=0)
    _ = tuning_vel                        # named; the synthetic rungs tune below
    full = CO.run_tracker(rec, cfg)
    align = DR.fit_alignment(full, rec)
    vel, dt = CO.tracker_velocity_for_tuning(full)
    tuned = {r: C.tune_rung_q(r, vel, dt) for r in RG.TUNED_RUNGS}
    tuned["singer"]["tau"] = 5.0
    tuned["classical_rung"] = "cv"
    infl = DR.measured_inflation("ped", fast=FAST, source=INFLATION_SOURCE)
    out = {}
    for arm in SYNTH_ARMS:
        run = DR.run_arm(rec, cfg, arm=arm, t_start_s=SYNTH_GAP_START_S,
                         gap_s=SYNTH_GAP_S, tuned=tuned,
                         inflate_factor=infl["factor"])
        row = {}
        row.update(DR.consistency(run, align))
        row.update(DR.reacquisition(run))
        row.update(_synth_nees(run, rec))
        gap = MET.summarize(align.errors(run.res, SYNTH_GAP_START_S,
                                         SYNTH_GAP_START_S + SYNTH_GAP_S))
        row["pos_err__p50_m"] = float(gap.p50)
        row["pos_err__mean_m"] = float(gap.mean)
        row["pos_err__p90_m"] = float(gap.p90)
        row["pos_err__max_m"] = float(gap.max)
        row["pos_err__n"] = int(gap.n)
        out[arm] = row
    # THE RATIO IS THE STATISTIC THE HAZARD PREDICTS, and it survives an overall
    # conservatism that the absolute band test does not. If the filter is uniformly
    # wide, every ANEES sits below the band and the band says nothing about the
    # prior; the ratio against the no-prior arm still says which way the prior moved
    # the consistency, which is exactly what eq:mp-covupdate predicts a direction for.
    base = out["baseline"]["anees"]
    for arm in SYNTH_ARMS:
        out[arm]["anees_over_baseline"] = float(out[arm]["anees"] / base)
    return dict(rec=rec, rows=out, cfg=cfg, tuned=tuned, inflation=infl)


def compute() -> dict:
    real = _real_block()
    synth = _synth_block()
    out, tokens = {}, []

    for arm, pool in real["pools"].items():
        token = f"real_{arm}"
        tokens.append(token)
        gap = MET.summarize(np.concatenate(pool["gap"]))
        for stat, v in (("p50", gap.p50), ("mean", gap.mean), ("p90", gap.p90),
                        ("max", gap.max)):
            out[f"{token}__pos_err__{stat}_m"] = float(v)
        out[f"{token}__pos_err__n"] = int(gap.n)
        cons = pool["cons"]
        for key in ("nsq__p50", "nis__p50", "coverage_radial_2dof__at90",
                    "reported_sigma__p50_m", "sigma_at_gap_end_m",
                    "err_at_gap_end_m", "sigma_over_err_at_gap_end",
                    "gate_reject__frac", "fix_gate_reject__frac"):
            vals = np.array([c[key] for c in cons], float)
            out[f"{token}__{key}"] = float(np.nanmedian(vals))
            out[f"{token}__{key}__per_placement"] = vals
        reacq = pool["reacq"]
        out[f"{token}__reacq_first_fix_nis"] = float(np.nanmedian(
            [r["reacq_first_fix_nis"] for r in reacq]))
        out[f"{token}__reacq_gated_count"] = int(
            sum(r["reacq_gated_count"] for r in reacq))
        out[f"{token}__reacq_n_fixes"] = int(sum(r["reacq_n_fixes"] for r in reacq))
        out[f"{token}__n_dropouts"] = int(pool["n"])
        out[f"{token}__holdout_level"] = real["spec"]["holdout_level"]
        out[f"{token}__truth_grade"] = real["records"][0].truth_grade
        out[f"{token}__state_source"] = (
            "none (no prior offered)" if arm == "baseline" else
            ("the filter's OWN posterior at gap onset, rolled out"
             if DR.WIRING[arm]["mean_source"].startswith("self_")
             else "the forecast head over a 1 s inertial window at gap onset"))
        out[f"{token}__n_forecasts_dense"] = int(len(real["placements"]))
        out[f"{token}__n_forecasts_nonoverlap"] = int(len(real["placements"]))

    for arm, row in synth["rows"].items():
        token = f"synth_{arm}"
        tokens.append(token)
        for key, v in row.items():
            if isinstance(v, np.ndarray):
                out[f"{token}__{key}"] = v
            elif isinstance(v, bool):
                out[f"{token}__{key}"] = bool(v)
            else:
                out[f"{token}__{key}"] = float(v)
        out[f"{token}__holdout_level"] = (
            "none: a synthetic scenario has no held-out subject. The generator, its "
            "seed and its parameters are published instead, which is the only "
            "reproducibility claim available here")
        out[f"{token}__truth_grade"] = synth["rec"].truth_grade
        out[f"{token}__state_source"] = (
            "none (no prior offered)" if arm == "baseline" else
            "the filter's OWN posterior at gap onset, rolled out")
        out[f"{token}__n_dropouts"] = 1
        out[f"{token}__n_forecasts_dense"] = 1
        out[f"{token}__n_forecasts_nonoverlap"] = 1

    infl = real["inflation"]
    for band, v in infl["factor_by_bandwidth"].items():
        out[f"forecast_inflation_factor_L{int(band)}"] = float(v)
    out["forecast_inflation_factor"] = float(infl["factor"])
    out["forecast_inflation_lag1_rho_demeaned"] = float(infl["lag1_rho_demeaned"])
    out["forecast_inflation_horizon_s"] = float(infl["horizon_s"])
    out["forecast_inflation_note"] = str(infl["note"])
    # The bare key is an ALIAS and silently equalled the largest bandwidth. Say so:
    # an undeclared alias is a second name for one number, and the two go out of step
    # the moment somebody changes the bandwidth ladder.
    out["forecast_inflation_factor_is_alias_of"] = (
        f"forecast_inflation_factor_L{max(DR.INFLATION_BANDWIDTHS)}")
    out["forecast_inflation_bandwidths"] = np.asarray(DR.INFLATION_BANDWIDTHS, int)
    out["forecast_inflation_source_cache"] = str(infl["source_cache"])
    out["forecast_inflation_source_sha256"] = _sha(
        Path(DATA_DIR) / f"{infl['source_cache']}.npz")
    out["forecast_inflation_source"] = str(infl["source"])
    tc = DR.measured_inflation("ped", fast=FAST, source="horizon")
    for band, v in tc["factor_by_bandwidth"].items():
        out[f"forecast_inflation_factor_L{int(band)}__testcal"] = float(v)
    out["forecast_inflation_factor__testcal"] = float(tc["factor"])
    out["forecast_inflation_lag1_rho_demeaned__testcal"] = float(tc["lag1_rho_demeaned"])
    out["forecast_inflation_testcal_source_cache"] = str(tc["source_cache"])
    out["forecast_inflation_testcal_source_sha256"] = _sha(
        Path(DATA_DIR) / f"{tc['source_cache']}.npz")

    # MP-R18 item 8. The SYNTHETIC witness consumes no checkpoint at all -- its arms
    # are roll-outs of the filter's own posterior -- so the digest map covers the real
    # witness only, and that absence is a fact about the experiment rather than a gap.
    out["consumed_checkpoints"] = json.dumps(
        HD.checkpoint_digests(real["checkpoint_paths"]), sort_keys=True)
    out["consumed_checkpoint_weights"] = json.dumps(
        HD.checkpoint_weight_digests(real["checkpoint_paths"]), sort_keys=True)
    out["consumed_checkpoints_note"] = (
        "the REAL witness only: the synthetic arms are roll-outs of the filter's own "
        "posterior and open no checkpoint, which is why the head arms are absent from "
        "that witness in the first place")
    out["arms"] = np.array(tokens, dtype=object)
    out["real_arms"] = np.array([f"real_{a}" for a in REAL_ARMS], dtype=object)
    out["synth_arms"] = np.array([f"synth_{a}" for a in SYNTH_ARMS], dtype=object)
    out["arm_denotes"] = json.dumps({
        **DR.ARM_DENOTES,
        "WITNESS PREFIX": "real_ = a real ULISS recording, TRUTH-FREE statistics "
            "only. synth_ = a synthetic scenario with exact truth by construction, "
            "which is the only place NEES appears in this chapter.",
        "WHY NO synth_pseudo OR synth_naive": "those arms take the HEAD's mean, and "
            "the head is a pedestrian inertial model. A synthesised stream is not a "
            "pedestrian recording, so scoring the head there would be a claim about "
            "the head on data it has no business seeing. The absence is deliberate "
            "and is recorded here rather than left as a gap.",
    }, sort_keys=True)
    out["arm_design"] = json.dumps(DR.ARM_DESIGN, sort_keys=True)
    out["contrast_pairs"] = json.dumps(DR.CONTRAST_PAIRS, sort_keys=True)
    out["synth_generator"] = json.dumps({
        "function": "sim.tracker.simulate_tracker_scenario",
        "why_not_sim_scenarios": "sim.scenarios holds IMU CALIBRATION scenarios and "
            "no trajectory or satellite generator; simulate_tracker_scenario is the "
            "generator 06_tracker_benchmark already measures on, so the synthetic "
            "witness runs on the corpus Chapter 6 characterised",
        "seed": SYNTH_SEED, "duration_s": SYNTH_DURATION_S,
        "imu_fs_hz": SYNTH_IMU_FS, "gps_fs_hz": SYNTH_GPS_FS,
        "gap_start_s": SYNTH_GAP_START_S, "gap_s": SYNTH_GAP_S,
        "initial_attitude": "the generator's own truth quaternion (an ORACLE "
            "initialisation, deliberate: this witness measures the feedback hazard "
            "and a cold-start heading offset would put a second and larger effect in "
            "the same number)",
        "tracker_cfg": {k: float(v) for k, v in synth["cfg"].items()},
        "tracker_cfg_basis": "DERIVED from the generator: a per-sample accelerometer "
            f"noise of {SYNTH_ACCEL_NOISE_MS2} m/s^2 at {SYNTH_IMU_FS:g} Hz is a "
            "velocity random walk of sigma/sqrt(fs), and likewise for the gyro. NOT "
            "the deployed ULISS tuning, which is fitted to a real handheld's "
            "unmodelled errors and is about eight times over-wide here.",
        "accel_noise_ms2": SYNTH_ACCEL_NOISE_MS2,
        "gyro_noise_rads": SYNTH_GYRO_NOISE_RADS,
        "biases_are_constant": "the generator injects CONSTANT biases while the "
            "filter models them as random walks. That approximation is disclosed "
            "rather than removed, and it is one reason the baseline can be "
            "conservative even at generator-matched densities.",
    }, sort_keys=True)
    out["definitions"] = json.dumps({
        "consumed_checkpoint_weights": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
        "consumed_checkpoints": "{filename: sha256} for every model checkpoint this "
            "emitter OPENED (MP-R18 item 8). The synthetic witness opens none.",
        "nsq__p50": "2-dof Mahalanobis: horizontal error against the FILTER'S OWN "
            "horizontal position covariance. Needs a reference, not exact truth. NOT "
            "a NEES.",
        "anees_over_baseline": "SYNTHETIC ARMS ONLY. Each arm's ANEES divided by the "
            "no-prior arm's, which is the statistic the feedback hazard actually "
            "predicts a DIRECTION for and which survives an overall conservatism the "
            "absolute band test does not. Read it first: if every arm's ANEES sits "
            "below the band because the filter is uniformly wide, the band says "
            "nothing about the prior while this ratio still does.",
        "nees__p50 / anees / nees_nominal_band": "SYNTHETIC ARMS ONLY. NEES needs "
            "exact truth; neither corpus has it (the ULISS foot reference is not "
            "survey truth and comma2k19's pose used the satellite stream a dropout "
            "masks), so this family exists only under the synth_ prefix and is "
            "labelled synthetic wherever it is read. The band is "
            "sim.metrics.chi2_consistency_bounds at 2 dof and alpha = 0.05.",
        "nis__p50": "median normalised innovation squared over the record's satellite "
            "fixes: truth-free, the filter's own statistic, available on both "
            "witnesses.",
        "reported_sigma__p50_m / err_at_gap_end_m": "the pair that is the whole "
            "argument: what the filter SAYS its uncertainty is, beside what the error "
            "actually was. If a prior manufactured confidence they diverge, and "
            "sigma_over_err_at_gap_end is their ratio.",
        "reacq_first_fix_nis": "normalised innovation squared of the FIRST satellite "
            "fix after the gap. The decisive statistic: if P shrank while the error "
            "grew, the first honest fix arrives with a large innovation and may be "
            "gated out -- the filter rejects the truth because it is sure.",
        "gate_reject__frac": "fraction of OFFERED prior packets the gate rejected. "
            "Zero for baseline, which offers none.",
        "forecast_inflation_factor": "AN ALIAS, not a fourth measurement: it equals "
            "forecast_inflation_factor_L<largest bandwidth>, named in "
            "forecast_inflation_factor_is_alias_of. It is the value the pseudo, "
            "selfcond and gate arms were RUN with, measured on the VALIDATION record "
            "(09p_inflation_val, RW3-J5); the pre-J5 test-record value is "
            "forecast_inflation_factor__testcal, applied to nothing. Quote the bandwidth-suffixed key "
            "when the bandwidth matters, which is whenever the number is compared.",
        "forecast_inflation_factor_LNN": "the TAPERED long-run variance inflation at "
            "bandwidth NN, measured from the forecast's own error autocorrelation at "
            "the wiring horizon. Reported at several bandwidths because each lag's "
            "correlation carries its own standard error and a single scalar printed "
            "to two decimals does not have them. The saturated (untapered) form is "
            "deliberately not published: it is not positive-semidefinite-guaranteed "
            "and can DEFLATE a covariance, which is the failure direction this "
            "machinery exists to prevent.",
    }, sort_keys=True)
    out["how_to_read"] = json.dumps({
        "two_witnesses": "real_ and synth_ are different data with different "
            "statistics. A sentence may not carry a real_ number and a synth_ number "
            "without naming which is which, and every synth_ number is labelled "
            "'synthetic (documented model, not measured)'.",
        "redundant_with_the_case_study_on_purpose": "real_* runs the SAME evaluator "
            "over the SAME pedestrian population as 09p_case_study's ped_*, so the "
            "shared scalars agree to the bit and a test asserts it. Redundant "
            "publication of one cheap quantity is a deliberate cross-check.",
        "gate_is_an_identity": "the `gate` arm's trajectory is identical to "
            "`baseline` by construction: every packet is tested against the gate and "
            "then discarded. Its value is the acceptance statistics.",
        "cv_is_selfcond_without_inflation": "see arm_design; the two contrast pairs "
            "are different experiments and contrast_pairs carries both as data.",
        "the_synthetic_filter_is_not_the_deployed_one": "the witness filter's process "
            "noise is DERIVED from the generator's own injected noise, not copied "
            "from the deployed ULISS tuning. A loose-gate, higher-Q tuning fitted to "
            "a real handheld's unmodelled errors makes this filter about eight times "
            "over-wide on a synthesised stream, and a baseline already outside its "
            "own consistency band cannot show a prior pushing it out. The real "
            "witness uses the deployed tuning; the synthetic one uses the generator's. "
            "Neither number may be read as the other's.",
        "read_the_ratio_before_the_band": "if the baseline's ANEES sits below its "
            "band, the filter is conservative and the ABSOLUTE band test is "
            "uninformative about the prior. anees_over_baseline is the statistic the "
            "hazard predicts a direction for and it is published for that reason.",
        "directions_not_magnitudes": "the prose stands whatever the magnitudes are: "
            "the DIRECTIONS are what eq:mp-covupdate predicts, and a direction that "
            "comes out otherwise is a finding about the implementation and gets "
            "reported rather than smoothed.",
    }, sort_keys=True)
    out["holdout_level"] = real["spec"]["holdout_level"]
    out["truth_grade"] = ("real_: " + real["records"][0].truth_grade
                          + " | synth_: " + synth["rec"].truth_grade)
    # The synthetic witness's own geometry, as KEYS rather than only inside the
    # generator JSON: they appear as numerals in the span, and a numeral a reader meets
    # in prose should be one they can look up rather than take on trust.
    out["synth_duration_s"] = float(SYNTH_DURATION_S)
    out["synth_gap_start_s"] = float(SYNTH_GAP_START_S)
    out["synth_gap_s"] = float(SYNTH_GAP_S)
    out["synth_imu_fs_hz"] = float(SYNTH_IMU_FS)
    out["synth_gps_fs_hz"] = float(SYNTH_GPS_FS)
    out["synth_seed"] = int(SYNTH_SEED)
    out["span_integers_not_counts"] = np.array([50], dtype=int)
    out["span_real"] = (
        f"ULISS held-out subject S2, routes "
        f"{', '.join(real['spec']['test_labels'])} "
        f"({real['spec']['holdout_level']}-level holdout), "
        f"{len(real['placements'])} dropout placements of "
        f"{real['grid']['gap_s']:g} s, seven arms, alignment fixed once per route on "
        f"the full-fix run. TRUTH-FREE statistics only: the foot-mounted reference is "
        f"independent of the filter's inputs but is not survey truth, so no NEES is "
        f"claimed and none is published")
    out["span_synth"] = (
        f"SYNTHETIC (documented model, not measured): a "
        f"{SYNTH_DURATION_S:g} s winding walk from "
        f"sim.tracker.simulate_tracker_scenario at seed {SYNTH_SEED}, inertial stream "
        f"at {SYNTH_IMU_FS:g} Hz and fixes at {SYNTH_GPS_FS:g} Hz, one "
        f"{SYNTH_GAP_S:g} s gap from {SYNTH_GAP_START_S:g} s, three arms. The filter's "
        f"process noise is DERIVED from the generator's own injected noise "
        f"({SYNTH_ACCEL_NOISE_MS2} m/s^2 accelerometer, {SYNTH_GYRO_NOISE_RADS} rad/s "
        f"gyro per sample), NOT the deployed ULISS tuning. Truth is exact BY "
        f"CONSTRUCTION, which is the only reason NEES and ANEES appear")
    out["span"] = (
        "TWO WITNESSES IN ONE CACHE, separated by the arm-token prefix. "
        f"real_*: {out['span_real']}. synth_*: {out['span_synth']}. No sentence "
        "carries a number from one witness and a number from the other without "
        "naming which"
        + (" -- SMOKE ARM, no number from it may be printed" if FAST else ""))
    out["is_a_measurement"] = not FAST
    return out


def _sha(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_prov(d: dict) -> Path:
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "dropout.py",
               here.parent / "prediction" / "rungs.py",
               here.parent / "prediction" / "corpora.py",
               here.parent / "prediction" / "integration.py",
               here.parent / "prediction" / "tracker_ext.py",
               here.parent / "sim" / "tracker.py"]
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        "span": d["span"],
        "span_real": d["span_real"],
        "span_synth": d["span_synth"],
        "definitions": json.loads(str(d["definitions"])),
        "how_to_read": json.loads(str(d["how_to_read"])),
        "arm_denotes": json.loads(str(d["arm_denotes"])),
        "contrast_pairs": json.loads(str(d["contrast_pairs"])),
        "synth_generator": json.loads(str(d["synth_generator"])),
        "holdout_level": str(d["holdout_level"]),
        "truth_grade": str(d["truth_grade"]),
        "model": {
            "consumed_checkpoints": json.loads(str(d["consumed_checkpoints"])),
            "consumed_checkpoint_weights": json.loads(
                str(d["consumed_checkpoint_weights"])),
            "weight_hash_note": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
            "consumed_checkpoints_note": str(d["consumed_checkpoints_note"]),
            "checkpoint_hash_note":
                "MP-R18 item 8. A trained checkpoint carries its metadata INSIDE the "
                ".pt (Chapter 8's convention) and has no .prov.json of its own, so "
                "every artifact that consumes one records its SHA256 here.",
        },
        "derived_input": {
            "cache": str(d["forecast_inflation_source_cache"]),
            "cache_sha256": str(d["forecast_inflation_source_sha256"]),
            "what_for": "the independence inflation factor of protocol section 4.3. "
                        "One function computes it (prediction.dropout."
                        "measured_inflation) and two caches publish it, so the factor "
                        "an arm RAN with and the factor a cache PRINTS cannot drift.",
        },
        "data_source": {
            "kind": "mixed",
            "datasets": ["ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB) -- the real "
                         "witness", "synthetic (sim.tracker.simulate_tracker_"
                         "scenario, documented model, not measured) -- the NEES "
                         "witness"],
            "licence": "Etalab Open Licence 2.0 (ULISS)",
            "cite": "fu2023uliss",
            "seed": SYNTH_SEED,
            "attribution_note": "the real half renders printed numbers, so ULISS is "
                                "owed a reader-facing \\cite",
        },
        "headline_numbers": SC.scalars_matching(d, HEADLINE_FAMILIES),
        "headline_definitions": SC.family_definitions(HEADLINE_FAMILIES, d),
        "headline_note":
            "both witnesses in full: the real witness's truth-free family and the "
            "synthetic witness's NEES family. No sentence carries a number from one "
            "and a number from the other without naming which.",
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
    print(f"\nindependence inflation at the wiring horizon: lag-1 rho "
          f"{d['forecast_inflation_lag1_rho_demeaned']:.4f}, tapered factor "
          + ", ".join(f"L={b}: {d[f'forecast_inflation_factor_L{b}']:.3f}"
                      for b in DR.INFLATION_BANDWIDTHS))
    print(f"\n--- REAL witness (truth-free statistics only)\n{'arm':>12} "
          f"{'gap P50':>9} {'sigma P50':>10} {'sigma/err end':>14} {'nsq P50':>9} "
          f"{'cov@90':>8} {'reacq NIS':>10} {'gate rej':>9}")
    for a in REAL_ARMS:
        t = f"real_{a}"
        print(f"{a:>12} {d[t + '__pos_err__p50_m']:9.2f} "
              f"{d[t + '__reported_sigma__p50_m']:10.2f} "
              f"{d[t + '__sigma_over_err_at_gap_end']:14.3f} "
              f"{d[t + '__nsq__p50']:9.2f} "
              f"{d[t + '__coverage_radial_2dof__at90']:8.3f} "
              f"{d[t + '__reacq_first_fix_nis']:10.2f} "
              f"{d[t + '__gate_reject__frac']:9.3f}")
    print(f"\n--- SYNTHETIC witness (exact truth by construction)\n{'arm':>12} "
          f"{'gap P50':>9} {'NEES P50':>9} {'ANEES':>9} {'/baseline':>10} "
          f"{'band':>22} {'inside':>7}")
    for a in SYNTH_ARMS:
        t = f"synth_{a}"
        band = d[f"{t}__nees_nominal_band"]
        print(f"{a:>12} {d[t + '__pos_err__p50_m']:9.2f} "
              f"{d[t + '__nees__p50']:9.2f} {d[t + '__anees']:9.2f} "
              f"{d[t + '__anees_over_baseline']:10.3f} "
              f"{f'[{band[0]:.3f}, {band[1]:.3f}]':>22} "
              f"{str(bool(d[t + '__nees_inside_band'])):>7}")
    if FAST:
        print("\nSMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
