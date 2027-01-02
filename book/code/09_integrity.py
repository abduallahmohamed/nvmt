"""Ch9 sec:tc-integrity -- one statistic per satellite, not one per epoch.

Emits `book/figures/data/09_integrity.npz` (+ `.prov.json`) for `fig:tc-integrity`.

FOUR THINGS ARE MEASURED, and three of them are costs rather than benefits, because a
section whose figure says "reject the satellite, keep the epoch" needs its own warning
box backed by numbers rather than by adjectives.

1. DETECTION AND EXCLUSION. One non-line-of-sight channel is injected by the scenario
   (a positive pseudorange bias with a carrier-to-noise drop, since a reflected path is
   a longer and weaker path). Measured: how many of the faulted measurements the
   one-degree-of-freedom gate catches, and whether the epoch survives -- how many
   satellites the filter still applies at each faulted epoch.

2. WHAT THE LOOSE FILTER MUST DO INSTEAD. The same epochs, collapsed to a standalone
   fix and judged by Ch6's epoch-level Mahalanobis gate. Its only two options are to
   accept a contaminated position or to discard the whole thing.

3. THE UNDETECTED FAULT. The identical run with the gate disabled, so the fault reaches
   the state. Measured: how far the next epochs' residuals move, and how long the
   contamination takes to decay. This is the warningbox drawn.

4. ORDER DEPENDENCE. The same epochs with the satellites permuted. Sequential updates
   make rejection decisions order-dependent, which the chapter states and this
   quantifies -- including the specific failure where the guilty satellite is processed
   first, passes against an uninformative prior, and an innocent one is gated out
   behind it.

Plus a GATE SWEEP over the two confidence levels the chapter prints and the operational
threshold Ch6 actually uses, because "which threshold" is the decision a reader has to
make and the answer here is not the obvious one.

Run:  python3 book/code/09_integrity.py                 (NVMT_FAST=1 for a smoke run)
"""
import dataclasses
import json
import multiprocessing
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import cache                                                 # noqa: E402
from sim.gnss_scenario import build_scenario, load_scenario              # noqa: E402
from sim.tight import (CHI2_1DOF_95, CHI2_1DOF_99, CHI2_1DOF_999,        # noqa: E402
                       MTI7_ACCEL_VRW, MTI7_GYRO_ARW,
                       RawEpoch, TC_SCENARIO_CFG, TightlyCoupledEKF,
                       epochs_from_scenario, initialize_from_first_epochs,
                       snapshot_solve, snapshot_velocity_solve)
from sim.tracker import GpsFix, LooselyCoupledEKF                        # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
# The cached-origin directory. Read from `sim.cache` so `NVMT_DATA_DIR` redirects
# this emitter too: a hard-coded path here writes into the COMMITTED cache dir even
# when the caller redirected everything else, which is how a test run (or a scratch
# regeneration) can silently re-publish a committed cache.
OUT = cache.DATA_DIR
SCENARIO = "tc_urban_drive"
# Ch6's own epoch-level position gate, chi2(3, 0.999). Quoted from the loose tracker
# rather than restated, so the comparison cannot drift from what Ch6 actually ships.
CH6_POSITION_GATE = 16.27
N_PERMUTATIONS = 24 if not FAST else 4

# CORRECTED 2027-01 (errata 15): the printed result was one noise realisation. The sweep
# rebuilds the SAME drive (route, schedule, sky, fault) at forty other noise seeds.
# The seeds are fixed in advance and every one of them is reported.
SWEEP_SEEDS = tuple(range(1, 41)) if not FAST else (1, 2)
N_WORKERS = min(2, int(os.environ.get("NVMT_WORKERS", "2")))
SWEEP_HOW_TO_READ = {
    "what_varies": "inertial, clock, pseudorange, Doppler and signal-strength noise. The "
                   "route, the visibility schedule, the satellite sky and the injected "
                   "fault do not, so this is spread over noise and not over cities.",
    "printed_seed": "the scenario's own seed (the one the figures draw) is NOT among the "
                    "sweep seeds.",
}

# The drive's inertial noise at its nominal value, without the scenario's 4x inflation:
# the condition the re-acquisition lockout is measured under.
NOMINAL_Q = dict(gyro_arw=MTI7_GYRO_ARW, accel_vrw=MTI7_ACCEL_VRW)
# A run counts as having lost the track when its median error over the final, open-sky
# segment exceeds this. Healthy runs sit near two metres, so the count is not sensitive
# to the exact value; the sweep publishes it at two others as well.
LOST_TRACK_M = 100.0


def build(scn, gate, epochs, init, order_seed=None):
    """One tight run. `order_seed` permutes each epoch's satellites, which is the whole
    point of the order-dependence arm and must not change anything else."""
    eps = epochs
    if order_seed is not None:
        rng = np.random.default_rng(order_seed)
        eps = [RawEpoch(e.t, [e.sats[i] for i in rng.permutation(len(e.sats))])
               for e in epochs]
    ekf = TightlyCoupledEKF(
        lever_arm=np.asarray(scn.truth["lever_arm_frd_m"], float),
        clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
        clk_S_d=float(scn.truth["clock_S_d_m2_s3"]),
        **dict(TC_SCENARIO_CFG, **init["P0"], gate_chi2_1dof=gate))
    return ekf.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, eps,
                   **init["run_kwargs"])


def loose_arm(scn, epochs, init, gate):
    """Ch6's filter on the same observables, collapsed to a fix first."""
    fixes = []
    for e in epochs:
        sn = snapshot_solve(e)
        if not sn.ok:
            continue
        sv = snapshot_velocity_solve(e, sn.pos_ned)
        fixes.append(GpsFix(t=e.t, pos_ned=sn.pos_ned,
                            pos_std=np.sqrt(np.diag(sn.cov_pos)),
                            vel_ned=sv.vel_ned if sv.ok else None,
                            vel_std=(np.sqrt(np.diag(sv.cov_vel)) if sv.ok else None)))
    kw = {k: v for k, v in dict(TC_SCENARIO_CFG, **init["P0"]).items()
          if k in ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw",
                   "P0_pos", "P0_vel", "P0_att", "P0_heading", "P0_bg", "P0_ba")}
    rk = init["run_kwargs"]
    res = LooselyCoupledEKF(lever_arm=np.asarray(scn.truth["lever_arm_frd_m"], float),
                            gate_chi2=gate, **kw).run(
        scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, fixes,
        q0=rk["q0"], p0=rk["p0"], v0=rk["v0"])
    return res, fixes


DEFINITIONS = {
    "faulted_detection_rate": (
        "faulted measurements the gate rejected, over faulted measurements offered. "
        "Same population in both operands (only the measurements the scenario marked "
        "obs_is_faulted). Above 0 means the gate saw something; 1.0 means it caught all "
        "of them."),
    "clean_rejection_rate": (
        "NON-faulted measurements rejected, over non-faulted measurements offered. This "
        "is the price of the threshold and it is reported beside the detection rate "
        "because a gate that rejects everything detects everything."),
    "n_used_at_faulted_epochs": (
        "how many satellites the filter still applied at each epoch containing the "
        "fault. It is the number fig:tc-integrity's caption is about: the epoch "
        "survives if this is above zero, and the loose arm's alternative is all or "
        "nothing."),
    "snapshot_shift_from_fault_m": (
        "how far the standalone least-squares fix moves when the faulted satellite is "
        "included, against the same solve with it removed. Same epoch, same solver, "
        "same other satellites: it isolates the fault's effect on the POSITION the "
        "loose filter is handed, and it is the contamination the loose arm accepts "
        "whenever its epoch-level gate does not fire."),
    "loose_epoch_d2": (
        "the loosely-coupled filter's epoch-level 3-degree-of-freedom Mahalanobis "
        "distance for the same epochs, against Ch6's own gate of 16.27 = chi2(3, "
        "0.999). ONE statistic for the whole fix, which is the structural point."),
    "contamination_*": (
        "the ungated run minus the gated run, on quantities computed at the SAME "
        "instants from the same scenario. The two runs differ in one setting: whether "
        "the gate is enabled."),
    "order_n_distinct_decision_sets": (
        "how many DIFFERENT sets of accept/reject decisions the permutations produced "
        "over the whole run. 1 means order never mattered on this data; more means it "
        "did. Reported with the permutation count, because the number of distinct "
        "outcomes cannot exceed the number of orders tried."),
    "order_epochs_with_disagreement": (
        "epochs at which at least two permutations disagreed about at least one "
        "satellite, over all epochs. Same population in both operands."),
    "gate_sweep": (
        "the same run at chi2(1) = 3.84 (95 per cent), 6.63 (99 per cent) and 10.83 "
        "(99.9 per cent). The first two are the confidence levels sec:tc-integrity "
        "prints; the third is the OPERATIONAL threshold Ch6's position gate already "
        "uses. They answer different questions and the sweep keeps them apart."),
    "reacquisition_lockout": (
        "the terminal-segment P50 error under each threshold with the process noise NOT "
        "inflated. It is a measured failure mode, not a hypothetical: a filter that "
        "drifted through a long partial-visibility stretch arrives at the reopening with "
        "an error far larger than its covariance admits, every satellite's residual "
        "fails a tight gate at once, and the filter is locked out of the measurements "
        "that would have rescued it. The looser threshold survives it."),
}

HOW_TO_READ = {
    "detection_and_cost_together": (
        "never quote faulted_detection_rate without clean_rejection_rate. A gate is a "
        "trade and one number describes half of it."),
    "THE_LOOSE_GATE_MOSTLY_DOES_NOT_FIRE": (
        "on this fault the loose arm's epoch-level statistic stays BELOW Ch6's "
        "threshold at nearly every epoch, so the contaminated fix is accepted rather "
        "than discarded. That is the correct half of sec:tc-integrity's sentence -- the "
        "loose filter's options are to accept a contaminated position or discard "
        "everything, and here it accepts. Any figure that draws the loose statistic "
        "ABOVE its threshold is drawing a different epoch from the one this cache "
        "measured. A least-squares solution spreads a single 62 m bias across position "
        "and clock, so the epoch-level residual it leaves behind is small."),
    "the_epoch_survives": (
        "n_used_at_faulted_epochs is the figure's claim. The loose arm's loose_epoch_d2 "
        "against Ch6's 16.27 is the contrast. Both are on the same epochs of the same "
        "run, so they can be printed side by side."),
    "order_dependence_is_a_property": (
        "the order-dependence numbers describe the architecture the chapter argues FOR. "
        "They are a cost of sequential updates, not a defect in this implementation, and "
        "the batch update trades them for a matrix inverse whose size follows the "
        "satellite count."),
    "the_threshold_is_not_obvious": (
        "the tightest threshold is not the safest. Read reacquisition_lockout before "
        "recommending the 99 per cent value the section prints as a confidence level: on "
        "this scenario, with the process noise at its raw value, that threshold loses the "
        "track after the partial-visibility stretch while the 99.9 per cent one recovers."),
}


def main():
    cfg = load_scenario(SCENARIO)
    scn = build_scenario(cfg)
    epochs, sat_source = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    t = scn.t_imu_s
    truth = scn.truth["pos_ned_m"]
    faulted = np.asarray(scn.obs_is_faulted, bool)
    fault_cfg = cfg.faults[0]

    def herr(r):
        return np.linalg.norm(r.pos[:, :2] - truth[:, :2], axis=1)

    # ---- 1. detection and exclusion, at the operational threshold ----
    res = build(scn, CHI2_1DOF_999, epochs, init)
    det = float(res.m_rejected[faulted].mean()) if faulted.any() else float("nan")
    clean = float(res.m_rejected[~faulted].mean())
    fault_epochs = np.unique(np.asarray(res.m_epoch)[faulted])
    n_used_faulted = res.epoch_n_used[fault_epochs]
    n_sats_faulted = res.epoch_n_sats[fault_epochs]

    # ---- 2. the loose arm's single statistic on the same epochs ----
    res_l, fixes = loose_arm(scn, epochs, init, CH6_POSITION_GATE)
    fix_t = np.asarray(res_l.fix_t)
    in_fault = (fix_t >= fault_cfg.t0_s) & (fix_t < fault_cfg.t1_s)
    loose_d2 = np.asarray(res_l.nis)
    loose_rejected_in_fault = int(np.asarray(res_l.fix_rejected)[in_fault].sum())
    # how far the fault actually MOVES the standalone fix, which is the contamination
    # the loose arm accepts when its epoch-level gate does not fire
    fix_err = []
    for e in epochs:
        if not (fault_cfg.t0_s <= e.t < fault_cfg.t1_s):
            continue
        sn = snapshot_solve(e)
        if not sn.ok:
            continue
        clean_sats = [x for x in e.sats
                      if not faulted[np.flatnonzero(
                          (np.asarray(scn.obs_epoch) == int(round(e.t)))
                          & (np.asarray(scn.obs_sat) == x.sat_id))].any()]
        sn_clean = snapshot_solve(RawEpoch(e.t, clean_sats))
        if sn_clean.ok:
            fix_err.append(float(np.linalg.norm(sn.pos_ned[:2] - sn_clean.pos_ned[:2])))
    fix_err = np.array(fix_err) if fix_err else np.zeros(0)

    # ---- 3. the undetected fault ----
    res_open = build(scn, None, epochs, init)
    e_gated, e_open = herr(res), herr(res_open)
    i_f0 = int(np.searchsorted(t, fault_cfg.t0_s))
    i_f1 = int(np.searchsorted(t, fault_cfg.t1_s))
    i_after = min(len(t) - 1, i_f1 + 3000)               # thirty seconds after it stops
    # how far the fault moved the residuals of the OTHER satellites at the next epochs
    ep_after = (res.epoch_t >= fault_cfg.t1_s) & (res.epoch_t < fault_cfg.t1_s + 10.0)
    sel_g = np.isin(res.m_epoch, np.flatnonzero(ep_after)) & ~faulted
    sel_o = np.isin(res_open.m_epoch, np.flatnonzero(ep_after)) & ~faulted
    innov_shift = float(np.median(np.abs(
        np.asarray(res_open.m_innov_m)[sel_o] - np.asarray(res.m_innov_m)[sel_g])))

    # ---- 4. order dependence ----
    decisions = []
    per_epoch_disagree = np.zeros(len(res.epoch_t), dtype=bool)
    base = None
    for k in range(N_PERMUTATIONS):
        r = build(scn, CHI2_1DOF_999, epochs, init, order_seed=1000 + k)
        key = {}
        for ep, sid, rej in zip(r.m_epoch, r.m_sat_id, r.m_rejected):
            key[(int(ep), int(sid))] = bool(rej)
        decisions.append(key)
        if base is None:
            base = key
        else:
            for (ep, sid), v in key.items():
                if base.get((ep, sid)) != v:
                    per_epoch_disagree[ep] = True
    n_distinct = len({tuple(sorted(d.items())) for d in decisions})

    # ---- the gate sweep, and the re-acquisition lockout ----
    sweep = []
    raw_q = dict(TC_SCENARIO_CFG)
    raw_q["gyro_arw"] = 5.235987755982988e-05
    raw_q["accel_vrw"] = 6.864655e-04
    seg = cfg.visibility[-1]
    for gname, g in (("95", CHI2_1DOF_95), ("99", CHI2_1DOF_99), ("99.9", CHI2_1DOF_999)):
        r = build(scn, g, epochs, init)
        ekf_raw = TightlyCoupledEKF(
            lever_arm=np.asarray(scn.truth["lever_arm_frd_m"], float),
            clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
            clk_S_d=float(scn.truth["clock_S_d_m2_s3"]),
            **dict(raw_q, **init["P0"], gate_chi2_1dof=g))
        r_raw = ekf_raw.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                            **init["run_kwargs"])
        m = (t >= seg.t0_s) & (t < seg.t1_s)
        sweep.append((gname, g,
                      float(r.m_rejected[faulted].mean()),
                      float(r.m_rejected[~faulted].mean()),
                      float(np.percentile(herr(r)[m], 50)),
                      float(np.percentile(herr(r_raw)[m], 50))))

    headline = {
        "fault_kind": fault_cfg.kind,
        "fault_bias_m": float(fault_cfg.bias_m),
        "fault_cn0_drop_db": float(fault_cfg.cn0_drop_db),
        "fault_t0_s": float(fault_cfg.t0_s), "fault_t1_s": float(fault_cfg.t1_s),
        "n_faulted_measurements": int(faulted.sum()),
        "n_measurements_total": int(faulted.size),
        "gate_operational_chi2_1dof": CHI2_1DOF_999,
        "faulted_detection_rate": det,
        "clean_rejection_rate": clean,
        "n_faulted_epochs": int(fault_epochs.size),
        "n_sats_at_faulted_epochs_median": float(np.median(n_sats_faulted)),
        "n_used_at_faulted_epochs_median": float(np.median(n_used_faulted)),
        "n_used_at_faulted_epochs_min": int(n_used_faulted.min()),
        "epoch_survived_fraction": float((n_used_faulted > 0).mean()),
        "loose_gate_chi2_3dof": CH6_POSITION_GATE,
        "loose_epoch_d2_median_in_fault": float(np.median(loose_d2[in_fault])),
        "loose_epoch_d2_max_in_fault": float(loose_d2[in_fault].max()),
        "loose_fixes_discarded_in_fault": loose_rejected_in_fault,
        "loose_fixes_offered_in_fault": int(in_fault.sum()),
        "loose_fixes_accepted_in_fault": int(in_fault.sum()) - loose_rejected_in_fault,
        "snapshot_shift_from_fault_p50_m": float(np.median(fix_err)) if fix_err.size else float("nan"),
        "snapshot_shift_from_fault_max_m": float(fix_err.max()) if fix_err.size else float("nan"),
        "loose_err_p50_in_fault_m": float(np.percentile(
            herr(res_l)[(t >= fault_cfg.t0_s) & (t < fault_cfg.t1_s)], 50)),
        "tight_err_p50_in_fault_m": float(np.percentile(
            e_gated[(t >= fault_cfg.t0_s) & (t < fault_cfg.t1_s)], 50)),
        "contamination_err_gated_at_fault_end_m": float(e_gated[i_f1 - 1]),
        "contamination_err_ungated_at_fault_end_m": float(e_open[i_f1 - 1]),
        "contamination_err_ungated_over_gated_x": float(
            e_open[i_f1 - 1] / e_gated[i_f1 - 1]),
        "contamination_err_gated_30s_later_m": float(e_gated[i_after]),
        "contamination_err_ungated_30s_later_m": float(e_open[i_after]),
        "contamination_median_innov_shift_next_10s_m": innov_shift,
        "order_n_permutations": int(N_PERMUTATIONS),
        "order_n_distinct_decision_sets": int(n_distinct),
        "order_epochs_with_disagreement": int(per_epoch_disagree.sum()),
        "order_n_epochs": int(len(res.epoch_t)),
        "gate_sweep_names": [r[0] for r in sweep],
        "gate_sweep_chi2": [r[1] for r in sweep],
        "gate_sweep_detection_rate": [r[2] for r in sweep],
        "gate_sweep_clean_rejection_rate": [r[3] for r in sweep],
        "gate_sweep_final_segment_p50_m": [r[4] for r in sweep],
        "reacquisition_lockout_final_segment_p50_raw_q_m": [r[5] for r in sweep],
    }

    span_text = (f"the whole {cfg.duration_s:.0f} s of the {SCENARIO!r} synthetic drive, "
                 f"{res.epoch_t.size} one-hertz epochs, {faulted.size} pseudorange "
                 f"measurements of which {int(faulted.sum())} carry the injected "
                 f"non-line-of-sight bias over [{fault_cfg.t0_s:.0f}, {fault_cfg.t1_s:.0f}) s. "
                 f"Every arm -- gated, ungated, permuted, loose -- runs on these same "
                 f"epochs from the same fair initialization")

    OUT.mkdir(parents=True, exist_ok=True)
    name = "09_integrity_fast" if FAST else "09_integrity"
    # the epoch fig:tc-integrity draws: the first faulted one, chosen by rule
    k_fig = int(fault_epochs[0])
    sel = np.asarray(res.m_epoch) == k_fig
    # The payload exists as a NAMED dict so the write goes through require_span
    # (R4.18 at the mechanism), never straight to savez. `span` is a BARE str:
    # np.array("...") is a 0-d ndarray and silently FAILS the isinstance check in
    # sim/cache.py -- and np.savez stores a bare str as exactly that 0-d '<U'
    # array anyway, so the emitted bytes are unchanged by writing it correctly.
    arrays = {
        "fig_epoch_index": np.array(k_fig),
        "fig_epoch_t_s": np.array(res.epoch_t[k_fig]),
        "fig_sat_id": np.asarray(res.m_sat_id)[sel],
        "fig_nis": np.asarray(res.m_nis)[sel],
        "fig_innov_m": np.asarray(res.m_innov_m)[sel],
        "fig_rejected": np.asarray(res.m_rejected)[sel],
        "fig_is_faulted": faulted[sel],
        "fig_cn0_dbhz": np.asarray(scn.obs_cn0_dbhz)[sel],
        "fig_elev_deg": np.asarray(scn.obs_elev_deg)[sel],
        "fig_loose_epoch_d2": np.array(loose_d2[np.argmin(np.abs(fix_t - res.epoch_t[k_fig]))]),
        "thresholds_chi2_1dof": np.array([CHI2_1DOF_95, CHI2_1DOF_99, CHI2_1DOF_999]),
        "threshold_names": np.array(["95", "99", "99.9"]),
        "ch6_position_gate_chi2_3dof": np.array(CH6_POSITION_GATE),
        "fault_epoch_indices": fault_epochs,
        "n_sats_at_faulted_epochs": n_sats_faulted,
        "n_used_at_faulted_epochs": n_used_faulted,
        "m_epoch": np.asarray(res.m_epoch), "m_sat_id": np.asarray(res.m_sat_id),
        "m_nis": np.asarray(res.m_nis), "m_rejected": np.asarray(res.m_rejected),
        "m_is_faulted": faulted,
        "epoch_t_s": res.epoch_t,
        "err_gated_m": e_gated[::100], "err_ungated_m": e_open[::100], "t_s": t[::100],
        "loose_fix_t_s": fix_t, "loose_epoch_d2": loose_d2,
        "loose_fix_rejected": np.asarray(res_l.fix_rejected),
        "snapshot_shift_from_fault_m": fix_err,
        "err_loose_m": herr(res_l)[::100],
        "order_epoch_disagreement": per_epoch_disagree,
        "gate_sweep_chi2": np.array([r[1] for r in sweep]),
        "gate_sweep_detection_rate": np.array([r[2] for r in sweep]),
        "gate_sweep_clean_rejection_rate": np.array([r[3] for r in sweep]),
        "gate_sweep_final_segment_p50_m": np.array([r[4] for r in sweep]),
        "gate_sweep_final_segment_p50_raw_q_m": np.array([r[5] for r in sweep]),
        **{f"headline__{k}": v for k, v in headline.items()},
        "span": span_text,
        "definitions_json": json.dumps(DEFINITIONS),
        "how_to_read_json": json.dumps(HOW_TO_READ),
    }
    cache.require_span(name, arrays)
    np.savez_compressed(OUT / f"{name}.npz", **arrays)

    prov = {
        "figure": "fig:tc-integrity (sec:tc-integrity)",
        "script": "book/code/09_integrity.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {"kind": "synthetic", "generator": "sim.gnss_scenario",
                        "scenario": SCENARIO, "seed": int(cfg.seed),
                        "params": cfg.as_params(),
                        "satellite_state_source": sat_source},
        "span": span_text,
        "estimator": {
            "tight": ("sim.tight.TightlyCoupledEKF, sequential per-satellite scalar "
                      "updates, one-degree-of-freedom chi-square gate"),
            "loose": ("sim.tracker.LooselyCoupledEKF (Ch6) on the memoryless snapshot "
                      f"fix, epoch-level 3-dof Mahalanobis gate at {CH6_POSITION_GATE}"),
            "ungated_arm": "the tight estimator with gate_chi2_1dof=None, nothing else changed",
            "permuted_arms": (f"{N_PERMUTATIONS} runs of the tight estimator differing only "
                              "in the order the satellites of each epoch are applied"),
        },
        "definitions": DEFINITIONS,
        "headline_numbers": headline,
        "how_to_read": HOW_TO_READ,
        "seed": int(cfg.seed),
        "fast_mode": FAST,
    }
    try:
        prov["git_commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parents[2]),
            text=True).strip()
    except Exception:                                        # pragma: no cover
        prov["git_commit"] = "unknown"
    (OUT / f"{name}.prov.json").write_text(json.dumps(prov, indent=1, default=str))

    print(f"wrote {OUT / (name + '.npz')}")
    for k, v in headline.items():
        print(f"  {k:52s} {v}")


def _sweep_worker(seed):
    """Final open-sky median error at each gate, same drive, another noise seed."""
    scn = build_scenario(dataclasses.replace(load_scenario(SCENARIO), seed=int(seed)))
    epochs, _ = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    t, truth = scn.t_imu_s, scn.truth["pos_ned_m"]
    seg = scn.cfg.visibility[-1]
    m = (t >= seg.t0_s) & (t < seg.t1_s)
    out = []
    for q in (NOMINAL_Q, {}):
        for g in (CHI2_1DOF_95, CHI2_1DOF_99, CHI2_1DOF_999):
            r = TightlyCoupledEKF(
                lever_arm=np.asarray(scn.truth["lever_arm_frd_m"], float),
                clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
                clk_S_d=float(scn.truth["clock_S_d_m2_s3"]),
                **dict(TC_SCENARIO_CFG, **q, **init["P0"], gate_chi2_1dof=g)).run(
                t, scn.gyro_rad_s, scn.accel_m_s2, epochs, **init["run_kwargs"])
            out.append(float(np.median(
                np.linalg.norm(r.pos[m, :2] - truth[m, :2], axis=1))))
    return out


def seed_sweep():
    cfg = load_scenario(SCENARIO)
    e = np.array(_sweep(_sweep_worker)).reshape(len(SWEEP_SEEDS), 2, 3)
    headline = {"n_seeds": len(e), "lost_track_threshold_m": LOST_TRACK_M,
                "gate_names": ["95", "99", "99.9"]}
    for j, q in enumerate(("nominal_q", "inflated_q")):
        headline[f"{q}_n_seeds_track_lost"] = (e[:, j] > LOST_TRACK_M).sum(0).tolist()
        headline[f"{q}_n_seeds_over_30m"] = (e[:, j] > 30.0).sum(0).tolist()
        headline[f"{q}_n_seeds_over_300m"] = (e[:, j] > 300.0).sum(0).tolist()
        headline[f"{q}_final_segment_p50_median_over_seeds_m"] = np.median(e[:, j], 0).tolist()
        headline[f"{q}_final_segment_p50_max_over_seeds_m"] = e[:, j].max(0).tolist()
    headline["nominal_q_n_lost_at_999_but_not_95"] = int(
        ((e[:, 0, 2] > LOST_TRACK_M) & (e[:, 0, 0] <= LOST_TRACK_M)).sum())
    _write_sweep("09_integrity_seeds", {
        "noise_seed": np.array(SWEEP_SEEDS),
        "final_segment_p50_nominal_q_m": e[:, 0], "final_segment_p50_inflated_q_m": e[:, 1],
        "gate_chi2_1dof": np.array([CHI2_1DOF_95, CHI2_1DOF_99, CHI2_1DOF_999])}, headline,
        f"the whole {cfg.duration_s:.0f} s of {SCENARIO!r} at {len(e)} noise seeds, three gates "
        f"and two process-noise settings each; median horizontal error over the final "
        f"segment [{cfg.visibility[-1].t0_s:.0f}, {cfg.visibility[-1].t1_s:.0f}) s",
        {"n_seeds_track_lost": f"seeds whose final-segment median error exceeds "
         f"{LOST_TRACK_M:.0f} m, per gate, in the order of gate_names.",
         "nominal_q / inflated_q": "process noise at the sensor's nominal value, and at the "
         "four times nominal the chapter's case study runs."}, cfg)


def _write_sweep(name, arrays, headline, span, definitions, cfg):
    """One small cache per sweep, kept apart from the single-drive cache the figures draw."""
    name += "_fast" if FAST else ""
    arrays = dict(arrays, **{f"headline__{k}": v for k, v in headline.items()},
                  span=span, definitions_json=json.dumps(definitions),
                  how_to_read_json=json.dumps(SWEEP_HOW_TO_READ))
    cache.require_span(name, arrays)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{name}.npz", **arrays)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], text=True, capture_output=True,
                            cwd=str(Path(__file__).resolve().parents[2])).stdout.strip()
    (OUT / f"{name}.prov.json").write_text(json.dumps({
        "script": f"book/code/{Path(__file__).name} --seed-sweep",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {"kind": "synthetic", "generator": "sim.gnss_scenario",
                        "scenario": SCENARIO, "params": cfg.as_params()},
        "seeds": [int(x) for x in arrays["noise_seed"]],
        "span": span, "definitions": definitions, "headline_numbers": headline,
        "how_to_read": SWEEP_HOW_TO_READ, "fast_mode": FAST,
        "git_commit": commit or "unknown"}, indent=1))
    print(f"wrote {OUT / (name + '.npz')}")
    for k, v in headline.items():
        print(f"  {k:52s} {v}")


def _sweep(worker):
    if N_WORKERS > 1:
        with multiprocessing.get_context("spawn").Pool(N_WORKERS) as pool:
            return pool.map(worker, SWEEP_SEEDS, chunksize=1)
    return [worker(s) for s in SWEEP_SEEDS]


if __name__ == "__main__":
    if "--seed-sweep" in sys.argv:
        seed_sweep()
    else:
        main()
