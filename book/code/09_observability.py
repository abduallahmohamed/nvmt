"""Ch9 sec:tc-unified -- an augmented state converges only under a motion that excites it.

Emits `book/figures/data/09_observability.npz` (+ `.prov.json`) for
`fig:tc-observability`, plus every scalar the section might print.

TWO AUGMENTED STATES, because they are unobservable for different reasons and the
section makes a different claim about each.

LEVER ARM (eq:tc-leverarm). Three arms, from `gnss_scenario.observability_triple`:
translation only, a CONSTANT turn rate, and a CHANGING angular velocity. Three rather
than two because sec:tc-unified makes a three-way claim, and a straight-versus-weaving
pair would be equally well explained by "any rotation helps" -- the constant-turn arm is
the one that can falsify that. The three share seed, sky, clock, duration and speed
profile exactly; only the yaw program differs, and `observability_triple` asserts it.

A PREDICTION MADE BEFORE THE RUN, recorded here so the result cannot be read backwards
into it: every arm of this triple turns about the DOWN axis only, because the trajectory
generator is level and yaw-only. The rows of eq:tc-leverarm at two attitudes C1 and C2
separate the lever arm from position only in directions where (I - C1^T C2) is
invertible, and for a pure yaw pair that matrix is singular with the yaw axis in its
null space. So the VERTICAL lever-arm component should stay unobservable in all three
arms, however hard the platform turns. `tests/test_tight.py` pins the rank ladder
(3 at fixed attitude, 5 after one rotation axis, 6 only after a second) and this script
measures whether the filter behaves as the ranks predict.

SCALE (eq:tc-scale). A motion model reports a window displacement scaled by `s_mm`; the
filter carries `s_mm` as a state whose measurement column is the predicted displacement
itself. Measured here: whether the state converges, what its uncertainty does when the
sky closes, and what happens on the first fix after an outage to a scale state that was
allowed to grow an appetite -- the defences sec:tc-scale lists, run against each other
rather than argued.

Run:  python3 book/code/09_observability.py            (NVMT_FAST=1 for a smoke run)
"""
import dataclasses
import json
import hashlib
import multiprocessing
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sim import cache                                                 # noqa: E402
from sim.gnss_scenario import (build_scenario, load_scenario,          # noqa: E402
                               observability_triple)
from sim.tight import (TC_SCENARIO_CFG, TightlyCoupledEKF,             # noqa: E402
                       WindowIncrementScaled, epochs_from_scenario,
                       initialize_from_first_epochs)

FAST = os.environ.get("NVMT_FAST") == "1"
# The cached-origin directory. Read from `sim.cache` so `NVMT_DATA_DIR` redirects
# this emitter too: a hard-coded path here writes into the COMMITTED cache dir even
# when the caller redirected everything else, which is how a test run (or a scratch
# regeneration) can silently re-publish a committed cache.
OUT = cache.DATA_DIR
ARMS = ("obs_straight", "obs_constant_turn", "obs_changing_turn")
SCALE_SCENARIO = "tc_urban_drive"

# The lever-arm errors the filter is asked to remove are DRAWN from its own prior;
# this seed fixes them, and the same draws are used for all three arms so the
# comparison is like for like.
LEVER_ENSEMBLE_SEED = 4242
# The motion model's true scale, and the noise on its reported displacement.
SCALE_TRUE = 0.90
SCALE_MEAS_SIGMA_M = 0.20
SCALE_WINDOW_S = 2.0


N_DRAWS = 200 if not FAST else 3
LEVER_PRIOR_SIGMA_M = 0.5
# CORRECTED 2027-01 (errata 6): every draw now carries its own noise. Draw k runs on
# the scenario rebuilt at noise seed (scenario seed + k), and draw k uses that same
# noise in all three arms, so the arms stay paired. Until then the ensemble was ten
# injected errors on ONE noise realisation, which is one trial counted ten times.
# Draw 0 keeps the scenario's own seed.
N_WORKERS = min(2, int(os.environ.get("NVMT_WORKERS", "2")))
BOOTSTRAP_SEED = 77
N_BOOTSTRAP = 4000
TURNING_ARMS = ("obs_constant_turn", "obs_changing_turn")


def _lever_filter_run(scn, epochs, init, error, pinned):
    """One filter run from the true lever arm plus `error`.

    ORACLE DIET when `pinned`, and it never leaves the ORACLE_heading_pinned_* keys: that
    arm starts at the true attitude with a heading variance of 1e-12 and effectively no
    gyro noise, so it is handed a quantity no deployed filter has. It is a MECHANISM
    PROBE (does a heading that must be estimated hold the lever arm back?) and is never
    quoted as performance or printed without the word `pinned`.
    """
    truth_lever = np.asarray(scn.truth["lever_arm_frd_m"], float)
    kw = dict(TC_SCENARIO_CFG, **init["P0"])
    rk = dict(init["run_kwargs"])
    if pinned:
        kw["P0_heading"] = 1e-12
        kw["P0_att"] = 1e-12
        kw["gyro_arw"] = 1e-9
        rk["q0"] = scn.truth["quat_b_n"][0].copy()
    ekf = TightlyCoupledEKF(
        lever_arm=truth_lever, estimate_lever_arm=True,
        include_doppler_lever_rate=True,
        clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
        clk_S_d=float(scn.truth["clock_S_d_m2_s3"]), **kw)
    res = ekf.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                  lever0=truth_lever + error, **rk)
    return res, ekf.i_lever, truth_lever


def _lever_draw(job):
    """Draw k of one arm, on its own noise. Module level so a worker process can run it."""
    arm, k, error, decimate = job
    cfg = load_scenario(arm)
    scn = build_scenario(dataclasses.replace(cfg, seed=int(cfg.seed) + k))
    epochs, source = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    res, i, truth_lever = _lever_filter_run(scn, epochs, init, error, pinned=False)
    out = {"err": res.lever_arm[-1] - truth_lever,
           "sigma": np.sqrt(res.P_diag[-1, i]),
           "sigma0": np.sqrt(res.P_diag[0, i]), "source": source}
    if k == 0:
        # draw 0 is the trajectory fig:tc-observability plots. It is the FIRST draw and
        # not the best one: picking the most flattering member of an ensemble is how a
        # figure stops being a measurement.
        idx = np.arange(0, len(scn.t_imu_s), decimate)
        out["traj"] = {"t_s": scn.t_imu_s[idx],
                       "est_err": res.lever_arm[idx] - truth_lever,
                       "sigma": np.sqrt(res.P_diag[idx, i]),
                       "injected": np.array(error),
                       "initial_sigma": np.sqrt(res.P_diag[0, i])}
    if arm in TURNING_ARMS:
        res_p, i, _ = _lever_filter_run(scn, epochs, init, error, pinned=True)
        out["pinned_err"] = res_p.lever_arm[-1] - truth_lever
        out["pinned_sigma"] = np.sqrt(res_p.P_diag[-1, i])
    return out


def _rms(x):
    return np.sqrt((np.asarray(x) ** 2).mean(0))


def _ratio_ci(err, draws):
    """95 percent bootstrap interval, over draws, of final RMS error over injected RMS
    error, per component. One resampling sequence for every arm, so it is paired."""
    g = np.random.default_rng(BOOTSTRAP_SEED)
    n = len(draws)
    return np.array([_rms(err[i]) / _rms(draws[i])
                     for i in (g.integers(0, n, n) for _ in range(N_BOOTSTRAP))])


def run_lever_arms(triple, decimate, n_draws=N_DRAWS):
    """The triple over an ENSEMBLE of injected lever-arm errors, each on its own noise.

    An ensemble and not a single injected error, because reading the sigma alone both
    turning arms look equally successful. And fresh noise per draw, because with the
    noise held fixed the ensemble only measures how one noise record treats ten starts.

    Errors are drawn from the filter's own prior, N(0, LEVER_PRIOR_SIGMA_M^2) per axis,
    so `mean (err/sigma)^2` has expectation 1 under the assumed calibrated model.
    A finite ensemble need not realize 1, including at initialization.
    """
    draws = np.random.default_rng(LEVER_ENSEMBLE_SEED).normal(
        0.0, LEVER_PRIOR_SIGMA_M, (n_draws, 3))
    jobs = [(arm, k, d, decimate) for arm in ARMS for k, d in enumerate(draws)]
    if N_WORKERS > 1:
        with multiprocessing.get_context("spawn").Pool(N_WORKERS) as pool:
            done = pool.map(_lever_draw, jobs, chunksize=2)
    else:
        done = [_lever_draw(j) for j in jobs]
    out = {}
    for a, arm in enumerate(ARMS):
        runs = done[a * n_draws:(a + 1) * n_draws]
        scn = triple[arm]
        errs = np.array([r["err"] for r in runs])
        sigs = np.array([r["sigma"] for r in runs])
        yaw_deg = np.degrees(scn.truth["yaw_rad"])
        boot = _ratio_ci(errs, draws)
        out[arm] = {
            "traj": runs[0]["traj"],
            "draws": draws,
            "final_err": errs,
            "final_sigma": sigs,
            "rms_err_final": _rms(errs),
            "rms_err_injected": _rms(draws),
            "ratio_boot": boot,
            "err_over_sigma_sq_mean": ((errs / sigs) ** 2).mean(0),
            "sigma_final_over_initial": (
                sigs.mean(0) / np.mean([r["sigma0"] for r in runs], axis=0)),
            "truth": np.asarray(scn.truth["lever_arm_frd_m"], float),
            "yaw_rate_mean_abs_deg_s": float(np.mean(np.abs(np.degrees(
                scn.truth["yaw_rate_rad_s"])))),
            "yaw_rate_std_deg_s": float(np.std(np.degrees(scn.truth["yaw_rate_rad_s"]))),
            "yaw_arc_total_deg": float(np.sum(np.abs(np.diff(yaw_deg)))),
            "yaw_net_change_deg": float(yaw_deg[-1] - yaw_deg[0]),
            "yaw_span_deg": float(yaw_deg.max() - yaw_deg.min()),
            "source": runs[0]["source"],
        }
        if arm in TURNING_ARMS:
            pe = np.array([r["pinned_err"] for r in runs])
            ps = np.array([r["pinned_sigma"] for r in runs])
            out[arm]["pinned"] = {
                "err": pe, "rms": _rms(pe), "boot": _ratio_ci(pe, draws),
                "err_over_sigma_sq_mean": ((pe / ps) ** 2).mean(0)}
    return out


def make_scale_increments(scn, rng):
    """The motion model's reported window displacements.

    C_w_n is the IDENTITY here: the model reports in the navigation frame. That is a
    deliberate fixed external frame. Historical attitude therefore has zero
    measurement Jacobian in this packet path; an uncertain estimated anchor would
    be a different measurement model.
    """
    t = scn.t_imu_s
    pos = scn.truth["pos_ned_m"]
    step = int(round(SCALE_WINDOW_S / (t[1] - t[0])))
    incs = []
    for i0 in range(0, len(t) - step, step):
        i1 = i0 + step
        d = pos[i1] - pos[i0]
        z = SCALE_TRUE * d + rng.normal(0.0, SCALE_MEAS_SIGMA_M, 3)
        incs.append(WindowIncrementScaled(
            t_start=float(t[i0]), t_end=float(t[i1]), z_m=z,
            R_m=np.eye(3) * SCALE_MEAS_SIGMA_M ** 2, C_w_n=np.eye(3)))
    return incs


def run_scale_arm(scn, epochs, init, incs, decimate, **over):
    ekf = TightlyCoupledEKF(
        lever_arm=np.asarray(scn.truth["lever_arm_frd_m"], float),
        estimate_scale=True, scale0=1.0,
        clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
        clk_S_d=float(scn.truth["clock_S_d_m2_s3"]),
        **dict(TC_SCENARIO_CFG, **init["P0"], **over))
    res = ekf.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                  increments=incs, **init["run_kwargs"])
    i = ekf.i_scale
    idx = np.arange(0, len(scn.t_imu_s), decimate)
    return res, {
        "t_s": scn.t_imu_s[idx],
        "scale": res.scale[idx],
        "sigma": np.sqrt(res.P_diag[idx, i]),
        "i_scale": i,
    }


DEFINITIONS = {
    "sigma_final_over_initial": (
        "the augmented state's one-sigma uncertainty at the end of the run over its "
        "value at the start, PER COMPONENT, averaged over the ensemble. Same kind. It "
        "is what the filter CLAIMS to have learned. READ IT WITH "
        "rms_err_final_over_injected: on this triple the two disagree, and the sigma is "
        "the one that is wrong."),
    "rms_err_final_over_injected": (
        "root-mean-square lever-arm error over the ensemble at the end of the run, over "
        "the root-mean-square error that was injected. Same kind, same population, same "
        "component. Below 1 means the filter actually removed some of the error. This "
        "is the quantity that answers `did it converge`, and sigma_final_over_initial "
        "is not."),
    "err_over_sigma_sq_mean": (
        "mean over the ensemble of (final error / final sigma)^2, per component. It is "
        "1 IN EXPECTATION under the assumed model, because initial errors are drawn "
        "from the filter's prior; a finite ensemble need not realize 1. Values above "
        "1 indicate error exceeding reported marginal variance on this ensemble, "
        "without guaranteeing a formal calibration verdict. PER AXIS, against the "
        "valid scalar covariance marginal."),
    "yaw_arc_total_deg / yaw_net_change_deg / yaw_span_deg": (
        "three DIFFERENT measures of how much heading the arm covered, published "
        "together because they disagree and a claim about `the same yaw coverage` means "
        "a different one of them to different people. yaw_net_change is final minus "
        "initial and is matched between the two turning arms BY DESIGN (both 1800 deg, "
        "which is what makes the comparison fair). yaw_arc_total is the total absolute "
        "path swept and is LARGER on the changing-turn arm (about 2585) because its rate "
        "reverses. yaw_span is max minus min. Any statement about matched coverage must "
        "name which of the three it means."),
    "ORACLE_heading_pinned_*": (
        "a MECHANISM PROBE on an oracle diet, not a performance number. The arm is "
        "started at the TRUE attitude with a heading variance of 1e-12, which no "
        "deployed filter has. It asks one question: does the constant turn fail because "
        "the heading must be estimated alongside? With fresh noise per draw the answer "
        "is NO, or not only: the pinned constant-turn arm ends as badly as the free one. "
        "On the single shared noise realisation used before 2027-01 it looked like YES. "
        "Never print it without the word `pinned`."),
    "draw_zero": (
        "the trajectory arrays hold DRAW 0 of the ensemble, not the best draw. Reading a "
        "single trajectory is what produced the wrong first answer to this experiment; "
        "the trajectory is for the figure's shape and the ensemble keys are for the "
        "claim."),
    "vertical_component": (
        "the third component of every lever-arm triple is the DOWN axis. All three arms "
        "turn about Down only, so the algebra predicts this component stays "
        "unobservable in every arm. That is a PREDICTION recorded before the run, not a "
        "reading taken after it."),
    "scale_noq / scale_hungry / scale_frozen": (
        "the same filter with no process noise on the scale state, with process noise, "
        "and with process noise switched off while no satellite has been seen for a "
        "second. The three differ in that ONE term of Q and in nothing else. The freeze "
        "can only act during the FULL outage: in the two- and three-satellite windows "
        "satellites are visible, so `frozen` and `hungry` are the same filter there."),
    "scale_jump_at_reopen": (
        "the largest signed excursion of the scale estimate within two seconds of the "
        "first four-satellite epoch after the outage, relative to its value just "
        "before. Sampling the value AT two seconds instead catches the excursion "
        "part-way through its decay and understates it."),
    "scale_hungry_over_frozen_jump_x": (
        "|hungry excursion| over |frozen excursion|. Same kind. Above 1 means the "
        "hungry state moved further. Read it WITH err_at_last_sub_four_*: the two arms "
        "enter the reopening in different overall states, so part of this ratio is the "
        "state the freeze bought earlier rather than the scale state's appetite at that "
        "instant."),
    "scale_sigma_ratio_across_outage": (
        "scale sigma at the last instant of the outage over its value at the first. "
        "Same kind. Above 1 means the uncertainty grew while nothing corrected it. This "
        "is the one quantity in the group that ISOLATES the freeze, because the freeze "
        "is active over exactly this interval."),
    "scale_sigma_outage_end_hungry_over_frozen_x": (
        "the same two sigmas against each other at the end of the outage. Same kind, "
        "same instant, and the cleanest single measurement of what the freeze does."),
    "scale_noq_abs_err_over_sigma": (
        "|final scale estimate - true scale| over the state's own final sigma. MIXED "
        "KIND is declared: an error over an uncertainty, both dimensionless here. Above "
        "1 means the filter is more confident than it has earned, which is what a scale "
        "state absorbing someone else's displacement error looks like."),
}

HOW_TO_READ = {
    "three_arms_not_two": (
        "read constant_turn against changing_turn before concluding anything about "
        "angular motion. A straight-versus-weaving pair cannot distinguish `changing "
        "angular velocity is what matters` from `any rotation helps`."),
    "WHAT_THIS_TRIPLE_FOUND": (
        "by sigma the two turning arms look alike: both narrow the horizontal band to "
        "0.42-0.46 of its initial width while the straight arm holds at 0.995. By ERROR, "
        "over 200 draws with fresh noise, they differ: the constant turn ends about 1.3 "
        "times WORSE than it started on both axes, and the changing turn leaves the "
        "forward error where it was and removes about a fifth of the sideways one. "
        "Neither turning arm is consistent: read err_over_sigma_sq_mean, near 9 on the "
        "constant turn and 4.6 / 2.6 on the changing one, against about 1 when straight."),
    "THE_SECOND_TRAP": (
        "until 2027-01 the ten injected errors shared one noise realisation, so the "
        "ensemble was one trial. It reported a fifth and a third removed by the changing "
        "turn, no harm from the constant turn, and a pinned arm that converged. Fresh "
        "noise per draw overturned all three. Vary the noise whenever you vary the start."),
    "THE_TRAP_THIS_EXPERIMENT_FELL_INTO_FIRST": (
        "run with a single injected error and read by sigma, this experiment reported "
        "that a constant turn rate makes the lever arm observable -- confidently, and "
        "wrongly. Both halves of the fix were needed: a population instead of one draw, "
        "and the error instead of the covariance. Anyone re-deriving a conclusion from "
        "these arrays should read err_over_sigma_sq_mean before quoting any sigma."),
    "what_this_triple_can_decide": (
        "the arms differ ONLY in the yaw program, so any difference is attributable to "
        "angular motion. They all rotate about ONE axis, so this experiment says "
        "nothing about a lever-arm component along a second rotation axis and does not "
        "try to. It also cannot speak to a SHORT observation window over which a "
        "constant turn sweeps only a small arc, which is a different regime."),
    "vertical_stays_unobservable": (
        "the Down component's sigma ratio is about 0.998 in all three arms, matching "
        "the prediction recorded before the run. It is the same shape of result as the "
        "odometer-calibration finding sec:tc-unified already cites: ordinary driving "
        "never produces the motion that would reveal a vertical mounting offset."),
    "scale_during_an_outage": (
        "whether the scale state keeps learning through the outage depends on how well "
        "the filter knows its own displacement over a window without satellites, which "
        "is a property of the INERTIAL grade rather than of the architecture. This "
        "scenario carries an industrial-grade unit and a two-second window. Read "
        "scale_noq_sigma_ratio_across_outage before assuming either way."),
    "WHY_THE_CONSTANT_TURN_ARM_FAILS": (
        "NOT ESTABLISHED. The proposed mechanism was a heading and lever-arm trade, and "
        "its falsifying test is the pinned arm. Starting at the true heading does not "
        "rescue the constant turn (see ORACLE_heading_pinned_over_injected_x and its "
        "interval), so the starting heading is not the explanation on this scenario."),
    "no_process_noise_wins_outright": (
        "on a scale that is genuinely constant, the arm with NO process noise beats "
        "both others on every measure here. That is sec:tc-scale's first defence in its "
        "strongest form. The freeze is the remedy for a scale you do expect to move, "
        "which this scenario's is not; do not read the comparison as evidence against "
        "freezing in general."),
}


def main():
    dec = 100 if not FAST else 500

    triple = observability_triple()
    lev = run_lever_arms(triple, dec)

    cfg = load_scenario(SCALE_SCENARIO)
    scn = build_scenario(cfg)
    epochs, sat_source = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    incs = make_scale_increments(scn, np.random.default_rng(int(cfg.seed) + 991))
    res_q0, sc_q0 = run_scale_arm(scn, epochs, init, incs, dec, scale_rw=0.0)
    res_hun, sc_hun = run_scale_arm(scn, epochs, init, incs, dec, scale_rw=0.02)
    res_frz, sc_frz = run_scale_arm(scn, epochs, init, incs, dec, scale_rw=0.02,
                                    freeze_scale_when_unobservable=True)

    t = scn.t_imu_s
    truth = scn.truth["pos_ned_m"]
    out_w = [w for w in cfg.visibility if w.policy == "outage"][0]
    i_out0 = int(np.searchsorted(t, out_w.t0_s))
    i_out1 = int(np.searchsorted(t, out_w.t1_s))
    reopen = scn.t_gnss_s[(scn.t_gnss_s >= out_w.t1_s) & (scn.n_visible >= 4)]
    i_re = int(np.searchsorted(t, reopen[0])) if reopen.size else i_out1
    i_re_after = min(len(t) - 1, i_re + 200)
    i_sc = sc_q0["i_scale"]

    def scale_jump(res):
        base = float(res.scale[i_re - 1])
        seg = res.scale[i_re - 1:i_re_after + 1] - base
        return float(seg[int(np.argmax(np.abs(seg)))])

    def sig_ratio(res):
        return float(np.sqrt(res.P_diag[i_out1 - 1, i_sc])
                     / np.sqrt(res.P_diag[i_out0, i_sc]))

    def herr(r):
        return np.linalg.norm(r.pos[:, :2] - truth[:, :2], axis=1)

    e_q0, e_hun, e_frz = herr(res_q0), herr(res_hun), herr(res_frz)

    headline = {
        "lever_prior_sigma_m": LEVER_PRIOR_SIGMA_M,
        "lever_n_draws": int(N_DRAWS),
        "lever_truth_frd_m": [float(x) for x in lev[ARMS[0]]["truth"]],
        "lever_rms_err_injected_m": [float(x) for x in lev[ARMS[0]]["rms_err_injected"]],
        "scale_true": SCALE_TRUE,
        "scale_window_s": SCALE_WINDOW_S,
        "scale_measurement_sigma_m": SCALE_MEAS_SIGMA_M,
        "outage_t0_s": float(out_w.t0_s),
        "outage_t1_s": float(out_w.t1_s),
        "first_four_sat_epoch_after_outage_t_s": float(t[i_re]),
    }
    for nm in ARMS:
        a = lev[nm]
        headline[f"{nm}_yaw_rate_mean_abs_deg_s"] = a["yaw_rate_mean_abs_deg_s"]
        headline[f"{nm}_yaw_rate_std_deg_s"] = a["yaw_rate_std_deg_s"]
        headline[f"{nm}_yaw_arc_total_deg"] = a["yaw_arc_total_deg"]
        headline[f"{nm}_yaw_net_change_deg"] = a["yaw_net_change_deg"]
        headline[f"{nm}_yaw_span_deg"] = a["yaw_span_deg"]
        headline[f"{nm}_rms_err_final_m"] = [float(x) for x in a["rms_err_final"]]
        headline[f"{nm}_rms_err_final_over_injected"] = [
            float(f / i0) for f, i0 in zip(a["rms_err_final"], a["rms_err_injected"])]
        headline[f"{nm}_sigma_final_over_initial"] = [
            float(x) for x in a["sigma_final_over_initial"]]
        headline[f"{nm}_err_over_sigma_sq_mean"] = [
            float(x) for x in a["err_over_sigma_sq_mean"]]
        headline[f"{nm}_rms_err_final_over_injected_ci95"] = np.percentile(
            a["ratio_boot"], [2.5, 97.5], axis=0).T.tolist()
        headline[f"{nm}_n_draws_error_fell"] = [
            int(x) for x in (np.abs(a["final_err"]) < np.abs(a["draws"])).sum(0)]
    for nm in TURNING_ARMS:
        d, a = lev[nm]["pinned"], lev[nm]
        headline[f"{nm}_ORACLE_heading_pinned_rms_err_m"] = [float(x) for x in d["rms"]]
        headline[f"{nm}_ORACLE_heading_pinned_over_free_x"] = [
            float(x) for x in d["rms"] / a["rms_err_final"]]
        headline[f"{nm}_ORACLE_heading_pinned_over_injected_x"] = [
            float(x) for x in d["rms"] / a["rms_err_injected"]]
        headline[f"{nm}_ORACLE_heading_pinned_over_injected_ci95"] = np.percentile(
            d["boot"], [2.5, 97.5], axis=0).T.tolist()
        headline[f"{nm}_ORACLE_heading_pinned_err_over_sigma_sq_mean"] = [
            float(x) for x in d["err_over_sigma_sq_mean"]]
    diff = lev["obs_changing_turn"]["ratio_boot"] - lev["obs_constant_turn"]["ratio_boot"]
    headline["changing_minus_constant_ratio"] = [
        float(x - y) for x, y in zip(
            headline["obs_changing_turn_rms_err_final_over_injected"],
            headline["obs_constant_turn_rms_err_final_over_injected"])]
    headline["changing_minus_constant_ratio_ci95"] = np.percentile(
        diff, [2.5, 97.5], axis=0).T.tolist()
    headline.update({
        "scale_noq_final": float(res_q0.scale[-1]),
        "scale_noq_final_sigma": float(np.sqrt(res_q0.P_diag[-1, i_sc])),
        "scale_noq_abs_err": float(abs(res_q0.scale[-1] - SCALE_TRUE)),
        "scale_noq_abs_err_over_sigma": float(
            abs(res_q0.scale[-1] - SCALE_TRUE) / np.sqrt(res_q0.P_diag[-1, i_sc])),
        "scale_hungry_final_abs_err": float(abs(res_hun.scale[-1] - SCALE_TRUE)),
        "scale_frozen_final_abs_err": float(abs(res_frz.scale[-1] - SCALE_TRUE)),
        "scale_noq_sigma_ratio_across_outage": sig_ratio(res_q0),
        "scale_hungry_sigma_ratio_across_outage": sig_ratio(res_hun),
        "scale_frozen_sigma_ratio_across_outage": sig_ratio(res_frz),
        "scale_sigma_at_outage_end_hungry": float(np.sqrt(res_hun.P_diag[i_out1 - 1, i_sc])),
        "scale_sigma_at_outage_end_frozen": float(np.sqrt(res_frz.P_diag[i_out1 - 1, i_sc])),
        "scale_sigma_outage_end_hungry_over_frozen_x": float(
            np.sqrt(res_hun.P_diag[i_out1 - 1, i_sc])
            / np.sqrt(res_frz.P_diag[i_out1 - 1, i_sc])),
        "scale_noq_jump_at_reopen": scale_jump(res_q0),
        "scale_hungry_jump_at_reopen": scale_jump(res_hun),
        "scale_frozen_jump_at_reopen": scale_jump(res_frz),
        "scale_hungry_over_frozen_jump_x": float(
            abs(scale_jump(res_hun)) / max(abs(scale_jump(res_frz)), 1e-12)),
        "err_at_last_sub_four_noq_m": float(e_q0[i_re - 1]),
        "err_at_last_sub_four_hungry_m": float(e_hun[i_re - 1]),
        "err_at_last_sub_four_frozen_m": float(e_frz[i_re - 1]),
        "n_increments_applied": int(res_q0.inc_applied),
        "n_increments_rejected": int(res_q0.inc_rejected),
    })

    span_text = (f"lever arm: all three {load_scenario(ARMS[0]).duration_s:.0f} s arms of "
                 f"the observability triple, whole run, sampled every {dec / 100:.0f} s. "
                 f"scale: the whole {cfg.duration_s:.0f} s of {SCALE_SCENARIO!r} with a "
                 f"motion-model window displacement every {SCALE_WINDOW_S:.0f} s "
                 f"({res_q0.inc_applied} applied). Every arm is scored against its own "
                 f"scenario's injected truth; the three lever-arm arms share seed, sky, "
                 f"clock, duration and speed profile and differ only in the yaw program")

    OUT.mkdir(parents=True, exist_ok=True)
    name = "09_observability_fast" if FAST else "09_observability"
    arrays = {
        "arm_names": np.array(list(ARMS)),
        "t_s": lev[ARMS[0]]["traj"]["t_s"],
        "scale_t_s": sc_q0["t_s"],
        "scale_noq": sc_q0["scale"], "scale_noq_sigma": sc_q0["sigma"],
        "scale_hungry": sc_hun["scale"], "scale_hungry_sigma": sc_hun["sigma"],
        "scale_frozen": sc_frz["scale"], "scale_frozen_sigma": sc_frz["sigma"],
        "err_noq_m": e_q0[::dec], "err_hungry_m": e_hun[::dec],
        "err_frozen_m": e_frz[::dec],
        "outage_t0_s": np.array(out_w.t0_s), "outage_t1_s": np.array(out_w.t1_s),
        "first_four_sat_epoch_after_outage_t_s": np.array(t[i_re]),
    }
    for nm in ARMS:
        a = lev[nm]
        arrays[f"{nm}_lever_err_m"] = a["traj"]["est_err"]
        arrays[f"{nm}_lever_sigma_m"] = a["traj"]["sigma"]
        arrays[f"{nm}_lever_injected_m"] = a["traj"]["injected"]
        arrays[f"{nm}_lever_final_err_ensemble_m"] = a["final_err"]
        arrays[f"{nm}_lever_final_sigma_ensemble_m"] = a["final_sigma"]
    arrays["lever_draws_m"] = lev[ARMS[0]]["draws"]
    # The REST of the payload joins the SAME named dict so the write goes through
    # require_span (R4.18 at the mechanism), never straight to savez. `span` is a
    # BARE str: np.array("...") is a 0-d ndarray and silently FAILS the isinstance
    # check in sim/cache.py -- and np.savez stores a bare str as exactly that 0-d
    # '<U' array anyway, so the emitted bytes are unchanged by writing it correctly.
    arrays.update({f"headline__{k}": v for k, v in headline.items()})
    arrays["span"] = span_text
    arrays["definitions_json"] = json.dumps(DEFINITIONS)
    arrays["how_to_read_json"] = json.dumps(HOW_TO_READ)
    cache.require_span(name, arrays)
    np.savez_compressed(OUT / f"{name}.npz", **arrays)

    prov = {
        "algorithm_repair": {
            "date": "2026-09-12", "scope": "scaled increment arms only; no-clone lever arms preserve their arithmetic",
            "causes": ["condition current and historical means/covariances jointly", "fixed C=I observation has zero historical-attitude Jacobian", "matching current/clone right-error resets; frozen sequential rows inject/reset once per epoch"],
            "measurement_model": "fixed externally supplied packet C_w_n/z_m/R_m; no uncertain-anchor implementation",
            "working_tree_sources": {str(p.relative_to(Path(__file__).resolve().parents[2])): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__), Path(__file__).resolve().parent/'sim/tracker.py', Path(__file__).resolve().parent/'sim/tight.py', Path(__file__).resolve().parent/'sim/attitude.py']},
        },
        "figure": "fig:tc-observability (sec:tc-unified)",
        "script": "book/code/09_observability.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {
            "kind": "synthetic", "generator": "sim.gnss_scenario",
            "lever_arm_scenarios": list(ARMS), "scale_scenario": SCALE_SCENARIO,
            "seed": int(cfg.seed),
            "params": {n: load_scenario(n).as_params() for n in ARMS},
            "satellite_state_source": sat_source,
        },
        "span": span_text,
        "estimator": {
            "lever_arm": (f"sim.tight.TightlyCoupledEKF, 20 states (17 plus the body-"
                          f"frame lever arm), run {N_DRAWS} times per arm from the true "
                          f"lever arm plus an error drawn from the filter's own prior, "
                          f"N(0, {LEVER_PRIOR_SIGMA_M}^2 I). The Doppler lever-rate term "
                          f"is INCLUDED here (include_doppler_lever_rate=True): a filter "
                          f"estimating a lever arm should not drop the one measurement a "
                          f"rotating platform's lever arm produces, and dropping it "
                          f"biases the estimate -- measured, 4.4 sigma against 2.9"),
            "scale": ("sim.tight.TightlyCoupledEKF, 18 states (17 plus the motion-model "
                      f"scale), started at 1.0 against a true scale of {SCALE_TRUE}; the "
                      "increment update is Ch7's stochastic cloning with the scale column "
                      "of eq:tc-scale added"),
            "initialization": ("initialize_from_first_epochs -- snapshot position, Doppler "
                               "velocity, gravity-and-course attitude. No estimator reads a "
                               "truth array"),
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
        print(f"  {k:46s} {v}")


if __name__ == "__main__":
    if '--metadata-only' in sys.argv:
        from diagnostic_metadata import refresh
        refresh(__file__,'09_observability'+('_fast' if FAST else ''),
                {'err_over_sigma_sq_mean':DEFINITIONS['err_over_sigma_sq_mean']},'definitions_json')
    else:main()
