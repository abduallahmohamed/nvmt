"""`09p_case_study` -- the forecast as a coasting prior through a dropout.

    python3 book/code/09p_case_study.py               # full
    NVMT_FAST=1 python3 book/code/09p_case_study.py   # smoke arm, no printed number

WHAT THIS CACHE IS (MP-R11, protocol sections 3.5 and 3.6)
-----------------------------------------------------------
Option A, measured: every satellite fix is masked over a window of a real record, the
Chapter 8 integrated tracker coasts, and a forecast is offered at the same measurement
port the learned window increment already uses. Seven arms, three populations, ONE
evaluator (`prediction.dropout`), which is also the evaluator `09p_doublecount` calls.

⚠ THIS CACHE HOLDS THREE POPULATIONS AND THE SEPARATION IS CARRIED BY KEYS.
A cache holding two populations is exactly the artifact in which a reader joins them
by accident, and the domains' gaps are NOT the same experiment: at walking pace 60 s
is roughly 70 m and at highway speed 10 s is roughly 280 m. So every population
quantity is published per corpus -- `ped_gap_s` / `car_gap_s` / `carshift_gap_s`,
`*_gap_path_m`, `ped_n_routes` / `car_n_segments`, `*_truth_grade` -- and
**no sentence in this chapter compares a pedestrian metre to a car metre.**

`carshift_` is the MP-R16 configuration-shift population: the five high-rate segments
of the same vehicle and driver, carrying the SAME arm set so the shift can be read arm
by arm rather than only in aggregate. Its numbers are never pooled into `car_` and
never quoted as the car result.

⚠ ONE TOKEN, TWO OBJECTS, ACROSS TWO CACHES. `cv`, `classical` and the head appear as
arm tokens in BOTH this cache and `09p_horizon`, and they denote different objects:
there an arm is a FORECASTER and its numbers are displacement errors over a horizon;
here an arm is a FILTER RUN and its numbers are position errors over a gap. `arm_denotes`
says so as a key, and no line may place a number from one beside a number from the
other under the same token without naming both caches.

NO NEES KEY (Kalman B3). NEES needs exact truth; the pedestrian foot reference is not
survey truth and the car reference is a pseudo-truth built from the very satellite
stream the dropout masks. The NEES witness lives only in `09p_doublecount`'s disclosed
synthetic arm. What is published here is truth-free: NIS, the 2-dof Mahalanobis `nsq`
against the filter's own covariance, radial coverage, and the gate counts.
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
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_case_study_fast" if FAST else "09p_case_study"   # LITERAL, both arms

CORPORA = ("ped", "car", "carshift")
# RW3-J5 (protocol A2 §11.5 item 4): the factor the inflated arms APPLY is measured on
# the VALIDATION records (`09p_inflation_val`). The pre-J5 value, measured on the
# test records' `09p_horizon` arrays, is published beside it as a `__testcal`
# sensitivity key and applied to nothing.
INFLATION_SOURCE = "val"
# Transcribed from `prediction/configs/09p_forecast.yaml` at run time, never from a
# literal here. The grids themselves are computed PER RECORD from the overlap of
# inertial data, fixes and reference -- the foot reference starts at a different epoch
# on every ULISS route and a fixed grid would score one of them outside its own truth.
CFG_YAML = HD.load_config()

HEADLINE_FAMILIES = {
    "*__dropout_pos_err__*": "horizontal error against the record's own reference over "
        "the MASKED WINDOW, under an alignment fitted once per record on the full-fix "
        "run. Percentiles are of the POOLED per-sample errors across every placement, "
        "never an average of per-placement percentiles.",
    "*__record_pos_err__*": "the same error over the WHOLE record: how much of the "
        "record the gap actually moves.",
    "*__nsq__p50": "2-dof Mahalanobis of the error against the FILTER'S OWN position "
        "covariance over the gap. Needs a reference, not exact truth. NOT a NEES.",
    "*__nis__p50": "median normalised innovation squared over the record's satellite "
        "fixes: truth-free, the filter's own statistic.",
    "*__coverage_radial_2dof__at90": "fraction of gap epochs inside the filter's own "
        "90 per cent ellipse.",
    "*__reported_sigma__p50_m": "what the filter SAYS its horizontal uncertainty is "
        "over the gap. Published beside the error, never instead of it.",
    "*__sigma_at_gap_end_m": "the filter's reported sigma at gap end.",
    "*__err_at_gap_end_m": "the actual error at gap end. The PAIR is the argument.",
    "*__sigma_over_err_at_gap_end": "their ratio: if a prior manufactured confidence "
        "it falls.",
    "*__gate_reject__frac": "fraction of OFFERED PRIOR packets the gate rejected. Zero "
        "for baseline, which offers none.",
    "*__fix_gate_reject__frac": "fraction of SATELLITE fixes the filter's own gate "
        "rejected. A DIFFERENT denominator; never add the two.",
    "*__reacq_*": "what the first fixes after the gap saw. `reacq_first_fix_nis` is "
        "the decisive statistic: if P shrank while the error grew, the first honest "
        "fix arrives with a large innovation and may be gated out.",
    "*__n_priors_*": "offered, applied and gated-only packet counts. `gate`'s packets "
        "are all gated-only BY CONSTRUCTION, which is why its trajectory equals "
        "baseline's.",
    "*__n_dropouts": "how many placements the arm pooled.",
    "*__state_source": "the arm's information diet at gap onset.",
    "*_gap_s": "gap DURATION, per corpus.",
    "*_gap_path_m": "reference PATH LENGTH travelled during the gap, per corpus. A "
        "duration is not an experiment: NO SENTENCE COMPARES A PEDESTRIAN METRE TO A "
        "CAR METRE.",
    "*_n_routes": "pedestrian population count.",
    "*_n_segments": "car and configuration-shift population counts.",
    "*_truth_grade": "what the reference is, per corpus.",
    "*_holdout_level": "what the holdout is at, per corpus.",
    "*_classical_rung": "the validation-selected rung the `classical` arm rolled out.",
    "*_inflation_*": "the measured independence inflation the pseudo/selfcond/gate "
        "arms were RUN with (protocol 4.3), tapered, at several bandwidths.",
    "*_window_*": "window length in SAMPLES at each group's own decimated rate "
        "(MP-R16), and the duration those samples span.",
    "*_n_forecasts_*": "dense and non-overlapping placement counts.",
    "contrast_pairs": "which pair is the CONDITIONING contrast and which the "
        "INDEPENDENCE contrast. Neither may carry the other's claim.",
    "arm_design": "the 2x2 plus three: `cv` IS `selfcond` without the inflation and "
        "`gate` IS `baseline` by construction.",
    "arm_denotes": "what an arm IS here: a FILTER RUN scored in position over a gap.",
    "carshift_logging_config": "what differs in the configuration-shift population.",
}


def _grid_params(corpus):
    node = CFG_YAML["dropout"]["pedestrian" if corpus == "ped" else "car"]
    return dict(gap_s=float(node["gap_s"]), step_s=float(node["start_step_s"]),
                start_offset_s=float(node["start_offset_s"]),
                end_margin_s=float(node["end_margin_s"]))


def _head_forecaster(corpus, ws):
    """The chapter's head for this corpus, wrapped over ONE record's window set.

    Pedestrian: the head over the frozen Chapter 8 backbone. Car and configuration
    shift: MP-R8's primary arm, the frozen PEDESTRIAN backbone plus the car-trained
    head and the car normaliser -- the same object `09p_horizon` scores as
    `car_learned_head`, so the two caches describe one model.
    """
    suffix = "_fast" if FAST else ""
    domain = "pedestrian" if corpus == "ped" else "car"
    path = Path(DATA_DIR) / f"{HD.HEAD_CKPT[domain]}{suffix}.pt"
    head, hcfg, hrec = HD.load_head_checkpoint(path)
    backbone, norm_ped, _ = L.load_checkpoint(HD.backbone_path(fast=FAST))
    norm = (L.Normaliser(**hrec["normaliser"]) if "normaliser" in hrec else norm_ped)
    return (HD.head_forecaster(backbone, head, norm, hcfg, windows=ws), path.name,
            [path, HD.backbone_path(fast=FAST)])


def _gap_path_m(record, t0, t1) -> float:
    """Reference PATH LENGTH travelled during the gap. Published beside `gap_s`
    because a duration is not an experiment: 60 s on foot and 10 s on a highway are
    different distances and the cache has to carry both so the difference cannot be
    lost."""
    tt = np.asarray(record.truth_t_s, float)
    xy = np.asarray(record.truth_pos_m, float)[:, :2]
    sel = (tt >= t0) & (tt <= t1)
    if sel.sum() < 2:
        return float("nan")
    return float(np.sum(np.linalg.norm(np.diff(xy[sel], axis=0), axis=1)))


def _corpus(corpus) -> dict:
    spec = RG.corpus_spec(corpus, fast=FAST)
    records = RG.load_records(corpus, spec["test_labels"])
    ws_by, tracks = RG.windows_per_record(records, frame_sign=spec["frame_sign"])
    tuning = RG.frozen_tuning(corpus, fast=FAST)
    tuned = dict(tuning["bare"])
    tuned["classical_rung"] = tuning["classical_rung"]
    gp = _grid_params(corpus)
    infl = DR.measured_inflation(corpus, fast=FAST, source=INFLATION_SOURCE)
    infl_testcal = DR.measured_inflation(corpus, fast=FAST, source="horizon")

    pools = {a: {"gap": [], "record": [], "cons": [], "reacq": [], "n": 0}
             for a in DR.ARMS}
    placements, gap_paths, anchor_offsets, checkpoint_paths = [], [], [], []
    for rec in records:
        ws = ws_by[rec.label]
        anchors = RG.anchors_of(ws)
        head_f, head_name, opened = _head_forecaster(corpus, ws)
        checkpoint_paths.extend(opened)
        full = CO.run_tracker(rec, spec["cfg"])
        align = DR.fit_alignment(full, rec)
        grid = DR.placement_grid(rec, **gp)
        if FAST:
            grid = grid[:2]
        for nominal in grid:
            # SNAP the gap start to a window anchor. The head answers only anchors on
            # its own window grid and refuses the nearest match, deliberately, so the
            # grid is snapped here and BOTH epochs are published: a snapped value
            # quietly replacing a nominal one is how a placement grid stops being the
            # grid the cache says it is.
            j = int(np.argmin(np.abs(anchors - nominal)))
            t0 = float(anchors[j])
            if t0 + gp["gap_s"] > rec.overlap_s()[1]:
                continue
            fc = head_f(t0)
            anchor_offsets.append(t0 - nominal)
            placements.append((rec.label, float(nominal), t0))
            gap_paths.append(_gap_path_m(rec, t0, t0 + gp["gap_s"]))
            for arm in DR.ARMS:
                run = DR.run_arm(rec, spec["cfg"], arm=arm, t_start_s=t0,
                                 gap_s=gp["gap_s"], tuned=tuned,
                                 head_forecaster=(lambda _t, f=fc: f),
                                 inflate_factor=infl["factor"])
                pools[arm]["gap"].append(align.errors(run.res, t0,
                                                      t0 + gp["gap_s"]))
                pools[arm]["record"].append(
                    align.errors(run.res, align.truth_t_s[0], align.truth_t_s[-1]))
                pools[arm]["cons"].append(DR.consistency(run, align))
                pools[arm]["reacq"].append(DR.reacquisition(run))
                pools[arm]["n"] += 1
    return {"corpus": corpus, "spec": spec, "records": records, "pools": pools,
            "placements": placements, "gap_paths": gap_paths, "tuning": tuning,
            "grid": gp, "inflation": infl, "inflation_testcal": infl_testcal,
            "head_checkpoint": head_name,
            "checkpoint_paths": checkpoint_paths,
            "anchor_offsets": anchor_offsets,
            "window_s_exact": float(ws_by[records[0].label].window_s),
            "window_n_samples": int(round(float(ws_by[records[0].label].window_s)
                                          * float(ws_by[records[0].label].fs_hz)))}


def compute() -> dict:
    out, arm_tokens = {}, []
    blocks = {c: _corpus(c) for c in CORPORA}
    for corpus, block in blocks.items():
        spec = block["spec"]
        gp = block["grid"]
        for arm, pool in block["pools"].items():
            token = f"{corpus}_{arm}"
            arm_tokens.append(token)
            # POOL THE SAMPLES, not the per-placement percentiles. A percentile of
            # pooled samples and an average of per-placement percentiles are two
            # different numbers and only the first describes the population.
            gap = MET.summarize(np.concatenate(pool["gap"]))
            whole = MET.summarize(np.concatenate(pool["record"]))
            for stat, v in (("p50", gap.p50), ("mean", gap.mean),
                            ("p90", gap.p90), ("max", gap.max)):
                out[f"{token}__dropout_pos_err__{stat}_m"] = float(v)
            out[f"{token}__dropout_pos_err__n"] = int(gap.n)
            for stat, v in (("p50", whole.p50), ("mean", whole.mean),
                            ("p90", whole.p90), ("max", whole.max)):
                out[f"{token}__record_pos_err__{stat}_m"] = float(v)
            out[f"{token}__record_pos_err__n"] = int(whole.n)

            cons = pool["cons"]
            for key in ("nsq__p50", "nis__p50", "coverage_radial_2dof__at90",
                        "reported_sigma__p50_m", "sigma_at_gap_end_m",
                        "err_at_gap_end_m", "sigma_over_err_at_gap_end",
                        "gate_reject__frac", "fix_gate_reject__frac",
                        "prior_d2__p50"):
                vals = np.array([c[key] for c in cons], float)
                out[f"{token}__{key}"] = float(np.nanmedian(vals))
                out[f"{token}__{key}__per_placement"] = vals
            out[f"{token}__n_priors_offered"] = int(
                sum(c["n_priors_offered"] for c in cons))
            out[f"{token}__n_priors_applied"] = int(
                sum(c["n_priors_applied"] for c in cons))
            out[f"{token}__n_priors_gated_only"] = int(
                sum(c["n_priors_gated_only"] for c in cons))

            reacq = pool["reacq"]
            first = np.array([r["reacq_first_fix_nis"] for r in reacq], float)
            out[f"{token}__reacq_first_fix_nis"] = float(np.nanmedian(first))
            out[f"{token}__reacq_first_fix_nis__per_placement"] = first
            out[f"{token}__reacq_gated_count"] = int(
                sum(r["reacq_gated_count"] for r in reacq))
            out[f"{token}__reacq_n_fixes"] = int(
                sum(r["reacq_n_fixes"] for r in reacq))
            out[f"{token}__reacq_window_s"] = float(reacq[0]["reacq_window_s"])
            out[f"{token}__n_dropouts"] = int(pool["n"])
            out[f"{token}__state_source"] = (
                "none (no prior offered)" if arm == "baseline" else
                ("the filter's OWN posterior at gap onset, rolled out"
                 if DR.WIRING[arm]["mean_source"].startswith("self_")
                 else "the forecast head over a 1 s inertial window at gap onset"))

        # --- population keys, EXPLICITLY PER CORPUS and never as one shared key ---
        out[f"{corpus}_gap_s"] = float(gp["gap_s"])
        out[f"{corpus}_gap_path_m"] = float(np.nanmedian(block["gap_paths"]))
        out[f"{corpus}_gap_path_m__per_placement"] = np.asarray(block["gap_paths"],
                                                                float)
        pop = "n_routes" if spec["population"] == "routes" else "n_segments"
        out[f"{corpus}_{pop}"] = len(spec["test_labels"])
        out[f"{corpus}_truth_grade"] = block["records"][0].truth_grade
        out[f"{corpus}_records"] = np.array(list(spec["test_labels"]), dtype=object)
        out[f"{corpus}_holdout_level"] = spec["holdout_level"]
        out[f"{corpus}_holdout_source"] = spec["holdout_source"]
        out[f"{corpus}_n_dropouts"] = len(block["placements"])
        out[f"{corpus}_placement_record"] = np.array(
            [p[0] for p in block["placements"]], dtype=object)
        out[f"{corpus}_placement_nominal_start_s"] = np.array(
            [p[1] for p in block["placements"]], float)
        out[f"{corpus}_placement_start_s"] = np.array(
            [p[2] for p in block["placements"]], float)
        out[f"{corpus}_placement_snap_offset_s"] = np.asarray(
            block["anchor_offsets"], float)
        out[f"{corpus}_placement_grid_params"] = json.dumps(
            {k: float(v) for k, v in gp.items()}, sort_keys=True)
        out[f"{corpus}_window_n_samples"] = block["window_n_samples"]
        out[f"{corpus}_window_s_exact"] = block["window_s_exact"]
        out[f"{corpus}_head_checkpoint"] = block["head_checkpoint"]
        # MP-R18 item 8: a checkpoint carries its metadata inside the .pt, so the
        # consuming artifact records its hash. A filename is not a version.
        out[f"{corpus}_consumed_checkpoints"] = json.dumps(
            HD.checkpoint_digests(block["checkpoint_paths"]), sort_keys=True)
        out[f"{corpus}_consumed_checkpoint_weights"] = json.dumps(
            HD.checkpoint_weight_digests(block["checkpoint_paths"]), sort_keys=True)
        out[f"{corpus}_classical_rung"] = str(block["tuning"]["classical_rung"])
        out[f"{corpus}_tuning_bare"] = json.dumps(
            {a: {k: float(v) for k, v in kw.items()}
             for a, kw in block["tuning"]["bare"].items()}, sort_keys=True)
        out[f"{corpus}_inflation_factor"] = float(block["inflation"]["factor"])
        out[f"{corpus}_inflation_lag1_rho"] = float(
            block["inflation"]["lag1_rho_demeaned"])
        out[f"{corpus}_inflation_source_cache"] = str(block["inflation"]["source_cache"])
        out[f"{corpus}_inflation_source_sha256"] = _sha(
            Path(DATA_DIR) / f"{block['inflation']['source_cache']}.npz")
        out[f"{corpus}_inflation_by_bandwidth"] = json.dumps(
            {str(k): float(v)
             for k, v in block["inflation"]["factor_by_bandwidth"].items()},
            sort_keys=True)
        out[f"{corpus}_inflation_source"] = str(block["inflation"]["source"])
        tc = block["inflation_testcal"]
        out[f"{corpus}_inflation_factor__testcal"] = float(tc["factor"])
        out[f"{corpus}_inflation_lag1_rho__testcal"] = float(tc["lag1_rho_demeaned"])
        out[f"{corpus}_inflation_by_bandwidth__testcal"] = json.dumps(
            {str(k): float(v) for k, v in tc["factor_by_bandwidth"].items()},
            sort_keys=True)
        out[f"{corpus}_inflation_testcal_source_cache"] = str(tc["source_cache"])
        out[f"{corpus}_inflation_testcal_source_sha256"] = _sha(
            Path(DATA_DIR) / f"{tc['source_cache']}.npz")
        out[f"{corpus}_tracker_cfg"] = json.dumps(
            {k: float(v) for k, v in spec["cfg"].items()}, sort_keys=True)
        out[f"{corpus}_n_forecasts_dense"] = int(len(block["placements"]))
        out[f"{corpus}_n_forecasts_nonoverlap"] = int(len(block["placements"]))

    out["carshift_logging_config"] = (
        "the five comma2k19 segments logged on 2018-07-31 and 2018-08-01: "
        "accelerometer and gyro together at about 104 Hz with a magnetometer, "
        "against about 100 Hz accelerometer with a 10 Hz gyro and no magnetometer on "
        "the seventeen earlier segments. Same vehicle, same driver, different logging "
        "configuration. A MEASUREMENT of what that alone does, never a generalisation "
        "holdout and never pooled into car_.")
    _ckpts = [q for b in blocks.values() for q in b["checkpoint_paths"]]
    out["consumed_checkpoints"] = json.dumps(HD.checkpoint_digests(_ckpts),
                                             sort_keys=True)
    out["consumed_checkpoint_weights"] = json.dumps(
        HD.checkpoint_weight_digests(_ckpts), sort_keys=True)
    out["arms"] = np.array(arm_tokens, dtype=object)
    out["arm_roster"] = np.array(DR.ARMS, dtype=object)
    out["corpora"] = np.array(CORPORA, dtype=object)
    out["arm_denotes"] = json.dumps(DR.ARM_DENOTES, sort_keys=True)
    out["arm_design"] = json.dumps(DR.ARM_DESIGN, sort_keys=True)
    out["contrast_pairs"] = json.dumps(DR.CONTRAST_PAIRS, sort_keys=True)
    out["holdout_level"] = blocks["ped"]["spec"]["holdout_level"]
    out["definitions"] = json.dumps({
        "consumed_checkpoint_weights": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged -- this arc did exactly that three times and every state_dict came back bit-identical. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
        "consumed_checkpoints": "{filename: sha256} for every model checkpoint this "
            "emitter OPENED (MP-R18 item 8), built from the paths the loader returned "
            "rather than from a list of names kept beside it.",
        "dropout_pos_err": "horizontal error against the record's own reference over "
            "the masked window, under a rigid 2-D alignment fitted ONCE on the "
            "full-fix run and reused by every arm. Percentiles are of the POOLED "
            "per-sample errors across every placement, never an average of "
            "per-placement percentiles.",
        "record_pos_err": "the same error over the WHOLE record, which is how much of "
            "the record the gap actually moves.",
        "nsq__p50": "the 2-degree-of-freedom Mahalanobis statistic: horizontal error "
            "against the filter's OWN horizontal position covariance, over the gap. "
            "It needs a REFERENCE, not exact truth, and it is a self-consistency "
            "statement about the filter's covariance. It is NOT a NEES and no NEES is "
            "published here (Kalman B3).",
        "nis__p50": "median normalised innovation squared over the record's satellite "
            "fixes: truth-free, the filter's own statistic.",
        "coverage_radial_2dof__at90": "fraction of gap epochs whose error lies inside "
            "the filter's own 90 per cent covariance ellipse.",
        "reported_sigma__p50_m": "sqrt of the mean of the filter's own North and East "
            "position variances over the gap. Published beside the error, never "
            "instead of it: the pair is the argument.",
        "sigma_at_gap_end_m / err_at_gap_end_m": "the pair 06_outage already ships "
            "(rep_sigma_coast_end_m, rep_coast_end_err_m), reused rather than "
            "reinvented. If a prior manufactured confidence they diverge.",
        "gate_reject__frac": "fraction of OFFERED prior packets the Mahalanobis gate "
            "rejected. Zero for baseline, which offers none.",
        "fix_gate_reject__frac": "fraction of SATELLITE fixes the filter's own gate "
            "rejected over the whole record. A different denominator from "
            "gate_reject__frac and never to be added to it.",
        "reacq_first_fix_nis": "normalised innovation squared of the FIRST satellite "
            "fix after the gap, median across placements. The decisive statistic of "
            "the feedback hazard: if a prior manufactured confidence, P shrank while "
            "the error grew, so the first fix arrives with a large innovation and may "
            "be gated out -- the filter rejects the truth because it is sure.",
        "reacq_gated_count": "how many fixes in the reacquisition window the gate "
            "rejected, SUMMED over placements. Its denominator is reacq_n_fixes.",
        "gap_s / gap_path_m": "gap DURATION and the reference PATH LENGTH travelled "
            "during it. Both, per corpus, because a duration is not an experiment: at "
            "walking pace 60 s is tens of metres and at highway speed 10 s is "
            "hundreds. NO SENTENCE COMPARES A PEDESTRIAN METRE TO A CAR METRE.",
        "placement_start_s vs placement_nominal_start_s": "the grid is computed per "
            "record from the overlap of inertial data, fixes and reference, then "
            "SNAPPED to a window anchor because the head answers only anchors on its "
            "own window grid and refuses a nearest match. Both epochs are published "
            "and placement_snap_offset_s is their difference.",
        "inflation_factor": "the TAPERED long-run variance inflation measured from "
            "the forecast's own error autocorrelation at the wiring horizon "
            "(prediction.dropout.measured_inflation(source='val'), reading "
            "09p_inflation_val: the VALIDATION records, RW3-J5; carshift takes the car "
            "value). It is the factor the `pseudo`, `selfcond` and `gate` arms were "
            "actually RUN with, so the number printed and the number used are one "
            "value.",
        "inflation_factor__testcal": "the SAME estimator on 09p_horizon's TEST-record "
            "arrays: the factor these arms ran with before RW3-J5. A sensitivity key, "
            "applied to no arm.",
        "window_n_samples": "MP-R16: the window length is in SAMPLES at each group's "
            "own decimated rate, published per corpus. A seconds-only statement "
            "describes two different models on the two car configurations.",
    }, sort_keys=True)
    out["how_to_read"] = json.dumps({
        "gate_is_an_identity": "the `gate` arm's trajectory is IDENTICAL to "
            "`baseline` BY CONSTRUCTION: every packet is tested against the gate and "
            "then discarded, so nothing enters the state. That is the point -- it "
            "changes what is accepted without changing what is believed -- and its "
            "value is n_priors_gated_only, gate_reject__frac and the reacquisition "
            "statistics. The stronger form, replacing the satellite gate centre with "
            "the forecast, is Option B and MP-R4.5 ruled it prose plus literature.",
        "cv_is_selfcond_without_inflation": "see arm_design. Four arms are one 2x2 "
            "over {mean: self, head} x {R: raw, inflated}. pseudo vs selfcond reads "
            "DOWN a column and is the CONDITIONING contrast; pseudo vs naive reads "
            "ACROSS a row and is the INDEPENDENCE contrast. A sentence that uses one "
            "pair to make the other's claim is the defect selfcond was added to "
            "prevent.",
        "the_ladder_is_shorter_than_the_gap": "the forecast is taken ONCE at gap "
            "onset and offers the ladder rungs that fit inside the gap, so on a 60 s "
            "pedestrian gap it acts only in the first 5 s. Whatever the arms then do "
            "to the error at gap end they do through the state they leave behind at "
            "5 s. Every arm shares that schedule, so the contrast is about the mean "
            "and the covariance rather than about who got more packets.",
        "three_populations": "ped_, car_ and carshift_ are three different "
            "populations with three different gaps. Read gap_s and gap_path_m before "
            "reading any metre.",
        "no_nees": "NEES needs exact truth and neither corpus has it. The NEES "
            "witness is 09p_doublecount's disclosed synthetic arm.",
    }, sort_keys=True)

    ped, car, shift = blocks["ped"], blocks["car"], blocks["carshift"]
    out["truth_grade"] = ("ped: " + ped["records"][0].truth_grade + " | car and "
                          "carshift: " + car["records"][0].truth_grade)
    out["span"] = (
        f"THREE POPULATIONS, ONE CACHE, SEPARATED BY ARM-TOKEN PREFIX AND BY "
        f"PER-CORPUS KEYS. ped_: ULISS held-out subject S2, "
        f"{len(ped['spec']['test_labels'])} routes, "
        f"{out['ped_n_dropouts']} dropout placements of "
        f"{out['ped_gap_s']:g} s each covering a median "
        f"{out['ped_gap_path_m']:.1f} m of reference path, scored against a 2-D "
        f"foot-mounted reference that is NOT survey truth. car_: comma2k19 shard 0, "
        f"{len(car['spec']['test_labels'])} held-out segments inside the homogeneous "
        f"low-rate logging group, {out['car_n_dropouts']} placements of "
        f"{out['car_gap_s']:g} s each covering a median "
        f"{out['car_gap_path_m']:.1f} m, scored against comma's own vision-aided "
        f"pose, a PSEUDO-truth built from the very satellite stream these placements "
        f"mask. carshift_: the {len(shift['spec']['test_labels'])} high-rate segments "
        f"of the same vehicle and driver, {out['carshift_n_dropouts']} placements, a "
        f"DISCLOSED CONFIGURATION-SHIFT population that is never pooled into car_. "
        f"Seven arms per population; the gap is punched identically for every arm and "
        f"the alignment is fixed once per record on the full-fix run. A pedestrian "
        f"metre and a car metre are not comparable quantities"
        + (" -- SMOKE ARM, no number from it may be printed" if FAST else ""))
    out["span_integers_not_counts"] = np.array([50, 52], dtype=int)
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
               here.parent / "prediction" / "core.py",
               here.parent / "prediction" / "integration.py",
               here.parent / "prediction" / "tracker_ext.py",
               here.parent / "prediction" / "head.py",
               here.parent / "sim" / "tracker.py",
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
        "contrast_pairs": json.loads(str(d["contrast_pairs"])),
        "arm_design": json.loads(str(d["arm_design"])),
        "holdout_level": {c: str(d[f"{c}_holdout_level"]) for c in CORPORA},
        "truth_grade": str(d["truth_grade"]),
        "derived_input": {
            "cache": str(d["ped_inflation_source_cache"]),
            "cache_sha256": str(d["ped_inflation_source_sha256"]),
            "what_for": "the independence inflation factor of protocol section 4.3, "
                        "measured from the forecast's own error autocorrelation at "
                        "the wiring horizon by prediction.dropout.measured_inflation. "
                        "The arms were RUN with this factor, so the cache that "
                        "supplied it is named and hashed rather than assumed.",
        },
        "model": {
            "consumed_checkpoints": json.loads(str(d["consumed_checkpoints"])),
            "consumed_checkpoint_weights": json.loads(
                str(d["consumed_checkpoint_weights"])),
            "weight_hash_note": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged -- this arc did exactly that three times and every state_dict came back bit-identical. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
            "consumed_checkpoints_per_corpus": {
                c: json.loads(str(d[f"{c}_consumed_checkpoints"])) for c in CORPORA},
            "checkpoint_hash_note":
                "MP-R18 item 8. A trained checkpoint carries its metadata INSIDE the "
                ".pt (Chapter 8's convention) and has no .prov.json of its own, so "
                "every artifact that consumes one records its SHA256 here.",
        },
        "populations": {c: {"gap_s": float(d[f"{c}_gap_s"]),
                            "gap_path_m": float(d[f"{c}_gap_path_m"]),
                            "n_dropouts": int(d[f"{c}_n_dropouts"]),
                            "inflation_factor": float(d[f"{c}_inflation_factor"]),
                            "classical_rung": str(d[f"{c}_classical_rung"]),
                            "head_checkpoint": str(d[f"{c}_head_checkpoint"])}
                        for c in CORPORA},
        "data_source": {
            "kind": "real",
            "datasets": ["ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB)",
                         "comma2k19 (Schafer et al. 2018)"],
            "licence": "Etalab Open Licence 2.0 (ULISS); MIT (comma2k19)",
            "cite": ["fu2023uliss", "comma2k19"],
            "attribution_note": "this cache renders printed numbers for BOTH corpora, "
                                "so both datasets are owed a reader-facing \\cite",
        },
        "cross_check": {
            "baseline_vs_07_case_study":
                "prediction.dropout is a SECOND implementation of Chapter 8's "
                "evaluator, taken deliberately under the protocol's own fallback "
                "because lifting the closure in place would edit a script its own "
                "sidecar hashes. tests/test_prediction.py asserts the baseline arm "
                "reproduces 07_case_study's tracker_alone_inertial_coast at the "
                "shared placement.",
        },
        "headline_numbers": SC.scalars_matching(d, HEADLINE_FAMILIES),
        "headline_definitions": SC.family_definitions(HEADLINE_FAMILIES, d),
        "headline_note":
            "every arm, every corpus, every statistic the KEY block names -- not only "
            "the P50. The agents who fill this chapter read this file and have no "
            "shell. Per-placement series stay in the .npz.",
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
    for corpus in CORPORA:
        print(f"--- {corpus}: {int(d[f'{corpus}_n_dropouts'])} placements of "
              f"{d[f'{corpus}_gap_s']:g} s (median "
              f"{d[f'{corpus}_gap_path_m']:.1f} m of reference path), inflation "
              f"factor {d[f'{corpus}_inflation_factor']:.3f}, classical rung "
              f"{d[f'{corpus}_classical_rung']}")
        print(f"{'arm':>18} {'gap P50':>9} {'mean':>9} {'P90':>9} {'max':>9} "
              f"{'sigma P50':>10} {'nsq P50':>9} {'cov@90':>8} {'reacq NIS':>10} "
              f"{'gate rej':>9}")
        for arm in DR.ARMS:
            t = f"{corpus}_{arm}"
            print(f"{arm:>18} {d[t + '__dropout_pos_err__p50_m']:9.2f} "
                  f"{d[t + '__dropout_pos_err__mean_m']:9.2f} "
                  f"{d[t + '__dropout_pos_err__p90_m']:9.2f} "
                  f"{d[t + '__dropout_pos_err__max_m']:9.2f} "
                  f"{d[t + '__reported_sigma__p50_m']:10.2f} "
                  f"{d[t + '__nsq__p50']:9.2f} "
                  f"{d[t + '__coverage_radial_2dof__at90']:8.3f} "
                  f"{d[t + '__reacq_first_fix_nis']:10.2f} "
                  f"{d[t + '__gate_reject__frac']:9.3f}")
        print()
    if FAST:
        print("SMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
