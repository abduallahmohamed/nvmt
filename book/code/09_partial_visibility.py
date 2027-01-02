"""Ch9 sec:tc-partial -- what a partial constellation actually buys.

Emits `book/figures/data/09_partial_visibility.npz` (+ `.prov.json`) for
`fig:tc-partial`, and every scalar the section's prose might print.

THREE ARMS, and the reason there are three rather than two is the whole design:

  tight            the tightly-coupled filter of `sim.tight`, every epoch, including
                   the ones with one, two or three satellites.
  tight_four_plus  the IDENTICAL estimator with the sub-four epochs emptied. It sees
                   raw pseudoranges exactly when a standalone solution would have been
                   possible and never otherwise.
  loose            Ch6's `LooselyCoupledEKF` fed the memoryless snapshot fixes computed
                   from the same observables, which exist only at four satellites or
                   more.

`tight` versus `tight_four_plus` differ in ONE thing: whether sub-four measurements are
used. That pair, and only that pair, carries the sub-four claim (MAESTRO RULING CH9-R3:
our own demonstration carries it, never `falco2017loose`, whose canyon ran on five to
six satellites). `loose` answers the different and larger question of what the whole
architecture buys, and it is reported separately rather than blended in, because a
loose-versus-tight gap contains the sub-four effect plus the per-satellite gate plus the
clock state plus the measurement interface, and a single number over all four would name
none of them.

SAME DIET (playbook §7). All three arms consume the same inertial stream, start from the
same fair initialization (`initialize_from_first_epochs`: snapshot position, Doppler
velocity, gravity-and-course attitude -- no truth array is read by any estimator), and
carry the same inertial process noise. The one place they cannot be identical is the
loose arm's clock, which it does not have: that absence IS the architecture, not a
handicap someone chose.

Run:  python3 book/code/09_partial_visibility.py        (NVMT_FAST=1 for a smoke run)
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
from sim.gnss_constellation import horizontal_information_geometry   # noqa: E402
from sim.gnss_scenario import build_scenario, load_scenario          # noqa: E402
from sim.tight import (CHI2_1DOF_99, CHI2_1DOF_999, RawEpoch,          # noqa: E402
                       TC_SCENARIO_CFG, TightlyCoupledEKF,
                       epochs_from_scenario, initialize_from_first_epochs,
                       snapshot_solve, snapshot_velocity_solve)
from sim.tracker import GpsFix, LooselyCoupledEKF                    # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
# The cached-origin directory. Read from `sim.cache` so `NVMT_DATA_DIR` redirects
# this emitter too: a hard-coded path here writes into the COMMITTED cache dir even
# when the caller redirected everything else, which is how a test run (or a scratch
# regeneration) can silently re-publish a committed cache.
OUT = cache.DATA_DIR
SCENARIO = "tc_urban_drive"
# The one epoch fig:tc-partial draws its ellipse pair from: the first epoch of the
# TWO-satellite window, picked by a rule the code executes rather than by eye.
# Two satellites is the case the figure is about, and the first epoch of the window is
# the one where the prior has not yet been reshaped by earlier two-satellite updates.
ELLIPSE_WINDOW_POLICY = "canyon"
ELLIPSE_WINDOW_N_SATS = 2

# CORRECTED 2027-01 (errata 14): the printed result was one noise realisation. The sweep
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


def horizontal_axes(P2):
    """(major, minor) 1-sigma semi-axes and the major-axis azimuth of a 2x2 horizontal
    covariance, azimuth measured clockwise from North to match the book's nav frame."""
    w, V = np.linalg.eigh(np.asarray(P2, float))
    order = np.argsort(w)[::-1]
    w = w[order]; V = V[:, order]
    return float(np.sqrt(max(w[0], 0.0))), float(np.sqrt(max(w[1], 0.0))), \
        float(np.degrees(np.arctan2(V[1, 0], V[0, 0])))


def segments_from_scenario(scn):
    """The visibility segmentation, PUBLISHED as data rather than left for a consumer
    to infer from a satellite count. A segmentation that has to be re-derived is a
    segmentation two consumers will derive differently."""
    t0 = []; t1 = []; pol = []; nmed = []
    for w in scn.cfg.visibility:
        m = (scn.t_gnss_s >= w.t0_s) & (scn.t_gnss_s < w.t1_s)
        t0.append(w.t0_s); t1.append(w.t1_s); pol.append(w.policy)
        nmed.append(float(np.median(scn.n_visible[m])) if m.any() else 0.0)
    return (np.array(t0, float), np.array(t1, float),
            np.array(pol, dtype=object), np.array(nmed, float))


def run_arms(scn, epochs, init, clk_cfg, gate=CHI2_1DOF_999, capture=()):
    """The three arms, from one place, so no two of them can drift apart on a setting
    nobody remembered to copy (the single-evaluator rule)."""
    lever = np.asarray(scn.truth["lever_arm_frd_m"], float)
    common = dict(TC_SCENARIO_CFG, **init["P0"])
    common["gate_chi2_1dof"] = gate
    ekf = TightlyCoupledEKF(lever_arm=lever, **clk_cfg, **common)
    res_tight = ekf.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                        capture_epochs=capture, retain_pv_covariance=True, **init["run_kwargs"])

    blind = [RawEpoch(e.t, e.sats if len(e.sats) >= 4 else []) for e in epochs]
    res_blind = TightlyCoupledEKF(lever_arm=lever, **clk_cfg, **common).run(
        scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, blind,
        capture_epochs=capture, retain_pv_covariance=True, **init["run_kwargs"])

    # the loose arm: the same observables, collapsed to a position + velocity fix first
    fixes = []
    n_no_fix = 0
    for e in epochs:
        sn = snapshot_solve(e)
        if not sn.ok:
            n_no_fix += 1
            continue
        sv = snapshot_velocity_solve(e, sn.pos_ned)
        fixes.append(GpsFix(t=e.t, pos_ned=sn.pos_ned,
                            pos_std=np.sqrt(np.diag(sn.cov_pos)),
                            vel_ned=sv.vel_ned if sv.ok else None,
                            vel_std=(np.sqrt(np.diag(sv.cov_vel)) if sv.ok else None)))
    loose_kw = {k: v for k, v in common.items()
                if k in ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw",
                         "P0_pos", "P0_vel", "P0_att", "P0_heading", "P0_bg", "P0_ba")}
    rk = init["run_kwargs"]
    res_loose = LooselyCoupledEKF(lever_arm=lever, gate_chi2=None, **loose_kw).run(
        scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, fixes,
        q0=rk["q0"], p0=rk["p0"], v0=rk["v0"], retain_pv_covariance=True)
    return res_tight, res_blind, res_loose, len(fixes), n_no_fix


def herr(res, truth_pos):
    return np.linalg.norm(res.pos[:, :2] - truth_pos[:, :2], axis=1)


# Below this speed "the direction of travel" is not a direction, so the track-relative
# split is undefined and those samples are excluded from the ladder rather than
# silently rotated by whatever the noise happened to point at. The count excluded is
# published so the figure can state its population.
TRACK_SPEED_FLOOR_MS = 0.5


def along_cross_from_truth_velocity(est_xy, truth_xy, truth_vel_ned):
    """Track-relative error split, sec:ot-metrics' definition with its heading taken
    from the scenario's OWN TRUTH VELOCITY.

    Convention, all three choices stated because each is a choice:

    (a) HEADING SOURCE is the truth velocity, so NEITHER arm is scored against its own
        estimated heading. Ch6's `sim.tracker.along_cross_track` obtains the same
        direction by differencing the truth track; here the velocity is available
        exactly, so this is the same quantity without the differencing noise, and
        `along_cross_agreement_with_ch6_p50_m` measures that the two agree.
    (b) SIGNED and ABSOLUTE are both emitted. The `_m` series and the p50/p90/max ladder
        are ABSOLUTE, matching Ch6's canon so the rows can sit beside its numbers; the
        `_signed_m` series is emitted beside them because an along-track BIAS is a real
        signature that an absolute value destroys. Positive along = the estimate is
        ahead of the truth along the direction of travel; positive cross = to the right
        of it.
    (c) SPEED FLOOR `TRACK_SPEED_FLOOR_MS`; samples below it are masked out of the
        ladder and reported as a count.

    Returns (along_abs, cross_abs, along_signed, cross_signed, valid_mask).
    """
    est = np.asarray(est_xy, float)[:, :2]
    tru = np.asarray(truth_xy, float)[:, :2]
    vel = np.asarray(truth_vel_ned, float)[:, :2]
    speed = np.linalg.norm(vel, axis=1)
    valid = speed >= TRACK_SPEED_FLOOR_MS
    head = np.zeros_like(vel)
    head[valid] = vel[valid] / speed[valid, None]
    head[~valid] = np.array([1.0, 0.0])
    err = est - tru
    along = np.sum(err * head, axis=1)
    cross = np.sum(err * np.stack([-head[:, 1], head[:, 0]], axis=1), axis=1)
    return np.abs(along), np.abs(cross), along, cross, valid


def uncorrelated_prior_panel(los_ned, sigmas_m, sigma_pos_m, sigma_clk_m):
    """A small, exactly-drawable version of the same update for fig:tc-partial's panel.

    fig:tc-partial's correctness constraint (Nova's sign-off) asks for a prior that is
    UNCORRELATED between the constrained and unconstrained directions, so that "left as
    it was in the third direction" is literally true of the case drawn. A real inertial
    prior is not like that, so this is built explicitly rather than pretended: a
    three-element state (north, east, clock bias), an isotropic horizontal prior, and
    the same two lines of sight the filter actually saw at the captured epoch.

    Emitted BESIDE the filter's real captured pair, never instead of it. The real pair
    is what the estimator did; this is what the drawing may claim. A caption that shows
    one and describes the other is the caption-versus-drawing defect the playbook names.
    """
    P = np.diag([sigma_pos_m ** 2, sigma_pos_m ** 2, sigma_clk_m ** 2])
    for u, sig in zip(np.atleast_2d(los_ned), np.atleast_1d(sigmas_m)):
        h = np.array([-u[0], -u[1], 1.0])
        S = float(h @ P @ h) + float(sig) ** 2
        K = (P @ h) / S
        A = np.eye(3) - np.outer(K, h)
        P = A @ P @ A.T + np.outer(K, K) * float(sig) ** 2
        P = 0.5 * (P + P.T)
    return P


def consistency_by_segment(res, truth_pos, t, seg_t0, seg_t1):
    """Median full 3-state position NEES at the same posterior output epochs.

    Compare descriptively with the nominal chi-square median under a correctly
    specified Gaussian model. Correlated segment samples are not independent trials.
    """
    err = res.pos - truth_pos
    if res.P_pv is None:
        raise ValueError("full same-epoch P_pv required for position NEES")
    cov = res.P_pv[:,:3,:3]
    nsq = np.einsum('ij,ij->i',err,np.linalg.solve(cov,err[...,None])[...,0])
    return np.array([float(np.median(nsq[(t >= a) & (t < b)]))
                     for a, b in zip(seg_t0, seg_t1)])


CHI2_3DOF_MEDIAN = 2.3659738843200528


DEFINITIONS = {
        "err_*_along_m / err_*_cross_m": "track-relative error, sec:ot-metrics' "
                           "definition. ABSOLUTE values, matching Ch6's canon so these "
                           "rows sit beside its numbers, and every p50/p90/max ladder is "
                           "computed from them. The `_signed_m` twins ship beside them "
                           "because an along-track BIAS is a real signature that an "
                           "absolute value destroys: positive along = the estimate is "
                           "AHEAD of the truth along the direction of travel, positive "
                           "cross = to its RIGHT",
        "track_relative_heading_source": "the scenario's own TRUTH VELOCITY, so neither "
                           "arm is scored against a heading it estimated itself. Ch6's "
                           "sim.tracker.along_cross_track obtains the same direction by "
                           "DIFFERENCING the truth track; the velocity is exact here, so "
                           "this is the same quantity without the differencing noise. "
                           "along_cross_agreement_with_ch6_p50_m measures the two against "
                           "each other rather than asserting they agree, and reads 1.6e-13",
        "track_speed_floor_ms": "below this speed the direction of travel is not a "
                           "direction, so the split is undefined and those samples are "
                           "EXCLUDED from every along/cross ladder rather than rotated by "
                           "whatever the noise pointed at. "
                           "track_split_n_samples_excluded_by_floor is that count (0 here) "
                           "and track_split_min_truth_speed_ms says how close the run ever "
                           "came to the floor (9.0 m/s), so a figure can state its "
                           "population honestly instead of implying a filter nobody applied",
        "along_cross_ladder_span": "the p50/p90/max rows are computed at FULL inertial "
                           "rate over each segment, exactly like the horizontal rows "
                           "beside them; the (600,) series are the 1 Hz plotting "
                           "decimation of the same arrays. Never compute a ladder from a "
                           "decimated series",
        "tight_four_plus": "the sub-four CONTROL. It differs from `tight` in exactly "
                           "one thing: whether epochs with fewer than four satellites "
                           "are used. Any difference between the two is the sub-four "
                           "effect and nothing else, which is what CH9-R3 requires our "
                           "own demonstration to carry",
        "last_sub_four_instant_s": "the last inertial sample still inside a window with "
                           "fewer than four satellites. Scoring at the WINDOW BOUNDARY "
                           "instead measures the state after the sky has reopened and "
                           "both arms have been corrected, which reads as though the "
                           "sub-four measurements bought nothing",
        "sub_four_err_fourplus_over_tight_x": "horizontal error at that instant, "
                           "tight_four_plus over tight. SAME KIND (a horizontal error in "
                           "metres, same instant, same estimator, two measurement diets). "
                           "Above 1 means using the sub-four measurements helped",
        "sub_four_err_loose_over_tight_x": "the same ratio for the loose arm. Same kind, "
                           "but it is NOT the sub-four effect: it also contains the "
                           "measurement interface, the clock state and the per-satellite "
                           "gate. Quote it as the architecture, never as sub-four",
        "least_constrained_sigma_before_m / _after_m": "one-sigma position uncertainty "
                           "along the horizontal direction the visible satellites "
                           "constrain least (the smallest right singular vector of their "
                           "horizontal lines of sight), immediately before and after the "
                           "captured update. The pair, with least_constrained_max_los_"
                           "projection beside it, is the direct measurement of "
                           "sec:tc-partial's claim that the prior's coupling improves a "
                           "direction no satellite measured",
        "least_constrained_max_row_residual": "the largest |[-u|1] . (w, c)| over the "
                           "visible satellites, for the unit horizontal direction w and "
                           "the clock offset c that together minimise it. Near zero means "
                           "the direction really is unconstrained -- a shift along w "
                           "reproduces every pseudorange exactly if the clock absorbs c -- "
                           "so any shrink along it came through the prior. A large value "
                           "would mean part of the shrink was direct and the word "
                           "`unconstrained` was too strong",
        "least_constrained_clock_component_m_per_m": "the metres of clock bias that go "
                           "with one metre of position along w in that unconstrained "
                           "combination. It is what makes the direction invisible, and it "
                           "is why the smallest singular vector of the lines of sight "
                           "ALONE is the wrong quantity here",
        "least_constrained_var_before_over_after_x": "prior over posterior VARIANCE along "
                           "that direction. Same kind, same direction, same update. Above "
                           "1 means it tightened",
        "ellipse_minor_axis_shrink_x / _major_": "one-sigma semi-axis before over after. "
                           "Same kind. Above 1 means that axis tightened",
        "panel_null_direction_sigma_before_over_after_x": "the panel prior's sigma along "
                       "the invisible combination of [-u | 1], over the posterior's. Same "
                       "kind. EXACTLY 1 by construction, because the panel prior is isotropic "
                       "over all three elements and that is what makes the combination "
                       "P-invariant. FigC9 found the defect this replaced: with the filter's "
                       "own clock variance in the third slot the prior was isotropic "
                       "horizontally but not overall, and this ratio was 1.17",
        "panel_drawn_horizontal_sigma_before_over_after_x": "the same ratio for the "
                       "HORIZONTAL PART of that combination, which is what a top-down panel "
                       "actually draws. It is NOT 1 and it cannot be: the invisible "
                       "combination carries a clock component (see least_constrained_clock_"
                       "component_m_per_m = 0.279 m of clock per metre of position), so a "
                       "purely horizontal shift IS visible to the pseudoranges. Read THIS "
                       "number, not the one above, before writing any caption about the drawn "
                       "across-direction",
        "panel_prior_3x3 / panel_posterior_3x3": "a SEPARATE three-element (north, east, "
                           "clock bias) demonstration with an ISOTROPIC, uncorrelated "
                           "prior and the same two lines of sight, built so fig:tc-partial "
                           "can draw a case in which `unchanged across the lines of sight` "
                           "is literally true. It is NOT what the filter did. The captured "
                           "ellipse_P_before/after pair is what the filter did. A caption "
                           "must say which of the two it is describing",
        "consistency_*": "median full three-state position NEES, e.T solve(P_position,e), using the same-epoch posterior 3x3 marginal including off-diagonal correlations. Nominal chi-square median is a descriptive comparison under model assumptions; correlated time samples do not establish global calibration.",
        "clock_h_scale": "multiplier applied to the scenario's oscillator Allan "
                           "coefficients h0 and h_-2, i.e. a QUIETER RECEIVER CLOCK, with "
                           "the filter told the truth about it each time. It is not a "
                           "datasheet part and is deliberately not named as one. Changing "
                           "only the filter's belief measures an over-confident filter "
                           "instead, and does so catastrophically",
        "clock_quietest_over_noisiest_two_sat_p50_x": "two-satellite-window P50 with the "
                           "quietest clock over the same with the scenario's own. Same "
                           "kind. The name states no direction; BELOW 1 means the better "
                           "oscillator helped",
        "dropped_over_doppler_sigma_p50_turning_x": "median |omega x l| over epochs whose "
                           "yaw rate exceeds half a degree per second, divided by the "
                           "median Doppler sigma. MIXED KIND, declared: a velocity "
                           "magnitude over a velocity sigma. It is quoted over TURNING "
                           "epochs because the term is identically zero on a straight leg "
                           "and a median over all epochs is therefore 0.0 and says nothing",
        "open_sky_p50_with_lever_rate_term_m": "open-sky P50 with the dropped Doppler term "
                           "RESTORED, against open_sky_tight_p50_m without it. This is the "
                           "measurement that refuted the first explanation offered for the "
                           "process-noise inflation; see sim/tight.py",
    }


HOW_TO_READ = {
        "three_arms": "read tight vs tight_four_plus for the sub-four claim and tight "
                      "vs loose for the architecture. Do not quote a loose-vs-tight gap "
                      "as evidence about sub-four measurements: it contains the gate, "
                      "the clock state and the interface as well",
        "loose_after_240_s": "the loose arm gets no fix at all between the start of the "
                             "three-satellite canyon and the end of the two-satellite "
                             "window, so its error there is an inertial coast whose "
                             "length is a property of the scenario. Quote it as what a "
                             "position-level interface does on THIS sky, never as a "
                             "general coast rate",
        "WHAT_THE_PANEL_MAY_AND_MAY_NOT_CLAIM": "with an isotropic prior the invisible "
                       "combination is preserved exactly, so the panel is a correct picture of "
                       "`a partial constellation is a partial update`. It does NOT license the "
                       "words `exactly unchanged` about the across-direction of the DRAWN "
                       "ellipse, which tightens by about four per cent, because the invisible "
                       "combination is not purely horizontal. `Essentially unchanged`, with "
                       "panel_drawn_horizontal_sigma_before_over_after_x available, is the "
                       "claim this artifact supports",
        "ellipse_panel_b": "the loose arm produces no fix on the captured epoch, so its "
                           "panel shows an ellipse that only grows. That is this epoch, "
                           "below four satellites -- it is not a claim that the loose "
                           "filter never produces a fix",
    }


def main():
    cfg = load_scenario(SCENARIO)
    scn = build_scenario(cfg)
    epochs, sat_state_source = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    clk_cfg = dict(clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
                   clk_S_d=float(scn.truth["clock_S_d_m2_s3"]))

    seg_t0, seg_t1, seg_pol, seg_nmed = segments_from_scenario(scn)
    # the ellipse epoch, chosen by rule: first epoch of the two-satellite window
    two_sat = [i for i, (a, b, p, nm) in enumerate(zip(seg_t0, seg_t1, seg_pol, seg_nmed))
               if p == ELLIPSE_WINDOW_POLICY and int(nm) == ELLIPSE_WINDOW_N_SATS]
    if not two_sat:
        raise RuntimeError("scenario has no two-satellite window; fig:tc-partial needs one")
    k_ell = int(np.searchsorted(scn.t_gnss_s, seg_t0[two_sat[0]]))

    res_t, res_b, res_l, n_fixes, n_no_fix = run_arms(
        scn, epochs, init, clk_cfg, capture=(k_ell,))

    t = scn.t_imu_s
    truth = scn.truth["pos_ned_m"]
    e_t, e_b, e_l = herr(res_t, truth), herr(res_b, truth), herr(res_l, truth)

    # ---- per-segment metrics, all three arms, ONE scoring path ----
    rows = {}
    for name, e in (("tight", e_t), ("tight_four_plus", e_b), ("loose", e_l)):
        for stat, fn in (("p50", lambda x: np.percentile(x, 50)),
                         ("p90", lambda x: np.percentile(x, 90)),
                         ("max", np.max)):
            rows[f"{name}_{stat}_m"] = np.array(
                [float(fn(e[(t >= a) & (t < b)])) for a, b in zip(seg_t0, seg_t1)])

    # ---- track-relative split (sec:ot-metrics), requested by FigC9 for fig:tc-case-study ----
    tv = scn.truth["vel_ned_m_s"]
    ac = {}
    for nm, r in (("tight", res_t), ("loose", res_l), ("tight_four_plus", res_b)):
        a_abs, c_abs, a_sgn, c_sgn, valid = along_cross_from_truth_velocity(
            r.pos, truth, tv)
        ac[nm] = dict(along=a_abs, cross=c_abs, along_signed=a_sgn,
                      cross_signed=c_sgn, valid=valid)
    track_valid = ac["tight"]["valid"]
    for nm in ac:
        for comp in ("along", "cross"):
            v = ac[nm][comp]
            for stat, fn in (("p50", lambda x: np.percentile(x, 50)),
                             ("p90", lambda x: np.percentile(x, 90)),
                             ("max", np.max)):
                rows[f"{nm}_{comp}_{stat}_m"] = np.array([
                    float(fn(v[(t >= a) & (t < b) & track_valid]))
                    for a, b in zip(seg_t0, seg_t1)])
    # bind the convention to Ch6's canon rather than asserting they agree
    from sim.tracker import along_cross_track
    ch6_a, ch6_c = along_cross_track(res_t.pos[:, :2], truth[:, :2])
    ch6_agree = float(np.percentile(
        np.abs(ch6_a[track_valid] - ac["tight"]["along"][track_valid]), 50))

    # ---- covariance evolution: horizontal major/minor axis over time ----
    dec = 100 if not FAST else 500                      # 1 Hz plotting series
    idx = np.arange(0, len(t), dec)
    axes = {}
    for name, res in (("tight", res_t), ("tight_four_plus", res_b), ("loose", res_l)):
        # P_diag is all these runs carry per sample; the horizontal semi-axes need the
        # full 2x2, so the DIAGONAL sigmas are what is published per sample and the
        # full ellipse only at the captured epoch. Naming them apart keeps a consumer
        # from reading one as the other.
        axes[f"{name}_sigma_n_m"] = np.sqrt(res.P_diag[idx, 0])
        axes[f"{name}_sigma_e_m"] = np.sqrt(res.P_diag[idx, 1])

    # ---- the ellipse pair fig:tc-partial draws ----
    cap_t = res_t.captured[k_ell]
    P_before = cap_t["P_before"]; P_after = cap_t["P_after"]
    los = cap_t["los_ned"]
    sl = scn.epoch_slice(k_ell)
    sig_pr = np.asarray(scn.obs_sigma_pr_m, float)[sl]
    maj0, min0, az0 = horizontal_axes(P_before[:2, :2])
    maj1, min1, az1 = horizontal_axes(P_after[:2, :2])

    # The horizontal direction the epoch's measurements genuinely do not constrain.
    #
    # Getting this right matters and the obvious version is wrong: the smallest right
    # singular vector of the lines of sight alone IGNORES THE CLOCK COLUMN, and the
    # clock is exactly what lets a common shift along every line of sight go unnoticed.
    # The measurement rows are [-u | 1] in (position, clock), so the unconstrained set
    # is that matrix's null space. A horizontal direction w is unconstrained when some
    # clock offset c satisfies u_k . w = c for EVERY visible satellite, i.e. when w is
    # orthogonal to every DIFFERENCE of horizontal lines of sight. That is what is
    # solved here, and `residual` records how nearly it is achieved so the word
    # "unconstrained" is not taken on trust.
    A = np.hstack([-los[:, :2], np.ones((los.shape[0], 1))])     # m x 3, (N, E, clock)
    _, sv, Vt = np.linalg.svd(A)
    w3 = Vt[-1]
    w_unc = w3[:2] / np.linalg.norm(w3[:2])
    c_unc = w3[2] / np.linalg.norm(w3[:2])
    resid = np.abs(A @ np.concatenate([w_unc, [c_unc]]))
    proj = resid                       # per-satellite residual sensitivity, ideally ~0
    var_before = float(w_unc @ P_before[:2, :2] @ w_unc)
    var_after = float(w_unc @ P_after[:2, :2] @ w_unc)

    # The drawable, honestly-labelled uncorrelated-prior version for the figure panel.
    #
    # The clock variance is set EQUAL TO THE HORIZONTAL ONE, so the prior is isotropic
    # over all three elements. FigC9 found the defect this fixes: with the filter's own
    # clock variance here (954 against 7156) the prior was isotropic horizontally but not
    # overall, the invisible combination of `[-u | 1]` was therefore not P-invariant, and
    # the direction the panel exists to show as unchanged shrank by 1.25x. Isotropic over
    # all three makes it exactly invariant, verified below and published as a key.
    P_panel_prior = np.diag([maj0 ** 2] * 3)
    P_panel = uncorrelated_prior_panel(los, sig_pr, maj0, maj0)
    # Two ratios, because they are different quantities and only one of them is exact.
    # `n` is the invisible combination in (north, east, clock); `w_unc` is its horizontal
    # part, which is what a top-down panel can draw. The clock component is what makes
    # the combination invisible, so marginalising it away is NOT the same as restricting
    # to it: the full combination is preserved exactly, the drawn horizontal marginal is
    # preserved only nearly. A caption that says "exactly unchanged" about the DRAWN
    # ellipse would describe a figure nobody drew.
    n3 = np.concatenate([w_unc, [c_unc]])
    panel_null_ratio = float(np.sqrt(n3 @ P_panel_prior @ n3)
                             / np.sqrt(n3 @ P_panel @ n3))
    panel_horiz_ratio = float(np.sqrt(w_unc @ P_panel_prior[:2, :2] @ w_unc)
                              / np.sqrt(w_unc @ P_panel[:2, :2] @ w_unc))

    # ---- the scenario author's own statistic, published so we hold ONE object ----
    # Dilution of precision is undefined below four satellites, which is the case this
    # section is about. `horizontal_information_geometry` is defined there: the two
    # eigenvalues of A^T A over the horizontal lines of sight, in the same units, so
    # their ratio is same-kind and says how lopsided the epoch's information is.
    # Emitted here as well as in the scenario cache deliberately -- the alternative is
    # the figure agent reading one anisotropy from me and another from the scenario.
    aniso = np.full(scn.t_gnss_s.size, np.nan)
    for k in range(scn.t_gnss_s.size):
        sl = scn.epoch_slice(k)
        if sl.stop - sl.start >= 1:
            # returns (major, minor, azimuth_of_major_deg) -- the anisotropy is the
            # RATIO of the first two, both eigenvalues of A^T A in the same units.
            # (`g[-1]` is the azimuth in degrees and reading it as the ratio produces
            # a plausible-looking number that points the wrong way; checked against the
            # scenario author's own measured values rather than assumed.)
            major, minor, _ = horizontal_information_geometry(
                np.asarray(scn.obs_los_ned)[sl])
            aniso[k] = float(major / minor) if minor > 0 else np.inf
    seg_aniso = np.array([
        float(np.nanmedian(aniso[(scn.t_gnss_s >= a) & (scn.t_gnss_s < b)]))
        if np.isfinite(aniso[(scn.t_gnss_s >= a) & (scn.t_gnss_s < b)]).any() else float("nan")
        for a, b in zip(seg_t0, seg_t1)])

    # ---- the sub-four demonstration (CH9-R3) ----
    sub4 = scn.n_visible < 4
    n_sub4_epochs = int(sub4.sum())
    n_sub4_with_sats = int(((scn.n_visible > 0) & sub4).sum())
    used_in_sub4 = int(sum(int(res_t.epoch_n_used[k]) for k in np.flatnonzero(sub4)))
    # The instant that matters is the LAST one still below four satellites, not the
    # window boundary: at the boundary the sky has already reopened and both arms have
    # been corrected, which reads as "the sub-four measurements bought almost nothing".
    stretch_ends = [b for b, nm in zip(seg_t1, seg_nmed) if nm < 4]
    end_idx = [int(np.searchsorted(t, x) - 1) for x in stretch_ends]
    sub4_end = {
        "t_s": np.array([float(t[i]) for i in end_idx]),
        "tight_m": np.array([float(e_t[i]) for i in end_idx]),
        "tight_four_plus_m": np.array([float(e_b[i]) for i in end_idx]),
        "loose_m": np.array([float(e_l[i]) for i in end_idx]),
    }
    i_end = end_idx[-1]

    # ---- consistency, the quantity that chose the process noise ----
    cons = {f"consistency_{n}": consistency_by_segment(r, truth, t, seg_t0, seg_t1)
            for n, r in (("tight", res_t), ("tight_four_plus", res_b), ("loose", res_l))}

    # ---- the oscillator corollary, run on the HARDWARE and not on the filter ----
    # sec:tc-partial: "a better clock buys a longer useful partial outage". That is a
    # claim about the receiver's oscillator, so the SCENARIO's clock is what changes and
    # the filter is told the truth each time. Changing only the filter's belief measures
    # something else entirely (an over-confident filter), which is recorded in
    # sim/tight.py beside the presets so nobody repeats it.
    clk_scales = [1.0, 0.1, 0.01] if not FAST else [1.0, 0.01]
    clk_rows = []
    for sc in clk_scales:
        c2 = load_scenario(SCENARIO, clock=dict(cfg.clock, h0=cfg.clock["h0"] * sc,
                                                h_minus2=cfg.clock["h_minus2"] * sc))
        s2 = build_scenario(c2)
        ep2, _ = epochs_from_scenario(s2)
        in2 = initialize_from_first_epochs(ep2, s2.accel_m_s2[0])
        r2, _, _, _, _ = run_arms(s2, ep2, in2,
                                  dict(clk_S_b=float(s2.truth["clock_S_b_m2_s"]),
                                       clk_S_d=float(s2.truth["clock_S_d_m2_s3"])))
        e2 = herr(r2, s2.truth["pos_ned_m"])
        clk_rows.append((sc, float(s2.truth["clock_S_d_m2_s3"]), float(e2[i_end]),
                         float(np.percentile(e2[(t >= seg_t0[3]) & (t < seg_t1[3])], 50))))
    clk_scale_arr = np.array([r[0] for r in clk_rows])
    clk_Sd_arr = np.array([r[1] for r in clk_rows])
    clk_end_arr = np.array([r[2] for r in clk_rows])
    clk_p50_arr = np.array([r[3] for r in clk_rows])

    # ---- what the dropped Doppler lever-arm term is worth ----
    om = scn.truth["omega_body_rad_s"][scn.truth["epoch_imu_index"]]
    lev = np.asarray(scn.truth["lever_arm_frd_m"], float)
    swept = np.linalg.norm(np.cross(om, lev), axis=1)
    turning = np.abs(om[:, 2]) > np.radians(0.5)
    ekf_lr = TightlyCoupledEKF(lever_arm=lev, include_doppler_lever_rate=True,
                               **clk_cfg, **dict(TC_SCENARIO_CFG, **init["P0"]))
    res_lr = ekf_lr.run(scn.t_imu_s, scn.gyro_rad_s, scn.accel_m_s2, epochs,
                        retain_pv_covariance=True, **init["run_kwargs"])
    e_lr = herr(res_lr, truth)
    dropped = {
        "p50_turning_m_s": float(np.median(swept[turning])) if turning.any() else 0.0,
        "p90_turning_m_s": float(np.percentile(swept[turning], 90)) if turning.any() else 0.0,
        "max_m_s": float(swept.max()),
        "frac_epochs_turning": float(turning.mean()),
        "median_doppler_sigma_m_s": float(np.median(scn.obs_sigma_doppler_m_s)),
        "open_sky_p50_with_term_m": float(np.percentile(e_lr[(t >= seg_t0[0]) & (t < seg_t1[0])], 50)),
    }

    headline = {
        "open_sky_tight_p50_m": float(rows["tight_p50_m"][0]),
        "open_sky_loose_p50_m": float(rows["loose_p50_m"][0]),
        "three_sat_tight_p50_m": float(rows["tight_p50_m"][1]),
        "three_sat_tight_four_plus_p50_m": float(rows["tight_four_plus_p50_m"][1]),
        "three_sat_loose_p50_m": float(rows["loose_p50_m"][1]),
        "outage_tight_p50_m": float(rows["tight_p50_m"][2]),
        "outage_tight_four_plus_p50_m": float(rows["tight_four_plus_p50_m"][2]),
        "two_sat_tight_p50_m": float(rows["tight_p50_m"][3]),
        "two_sat_tight_p90_m": float(rows["tight_p90_m"][3]),
        "two_sat_tight_four_plus_p50_m": float(rows["tight_four_plus_p50_m"][3]),
        "two_sat_loose_p50_m": float(rows["loose_p50_m"][3]),
        "recovered_tight_p50_m": float(rows["tight_p50_m"][4]),
        "recovered_loose_p50_m": float(rows["loose_p50_m"][4]),
        "n_epochs_total": int(scn.t_gnss_s.size),
        "n_epochs_below_four": n_sub4_epochs,
        "n_epochs_below_four_with_at_least_one_sat": n_sub4_with_sats,
        "n_epochs_with_standalone_fix": int(n_fixes),
        "n_pseudoranges_applied_below_four": used_in_sub4,
        "last_sub_four_instant_s": float(sub4_end["t_s"][-1]),
        "at_last_sub_four_instant_tight_m": float(sub4_end["tight_m"][-1]),
        "at_last_sub_four_instant_tight_four_plus_m": float(sub4_end["tight_four_plus_m"][-1]),
        "at_last_sub_four_instant_loose_m": float(sub4_end["loose_m"][-1]),
        "sub_four_err_fourplus_over_tight_x": float(
            sub4_end["tight_four_plus_m"][-1] / sub4_end["tight_m"][-1]),
        "sub_four_err_loose_over_tight_x": float(
            sub4_end["loose_m"][-1] / sub4_end["tight_m"][-1]),
        "horizontal_information_anisotropy_by_segment": [float(x) for x in seg_aniso],
        "track_speed_floor_ms": TRACK_SPEED_FLOOR_MS,
        "track_split_n_samples_total": int(track_valid.size),
        "track_split_n_samples_excluded_by_floor": int((~track_valid).sum()),
        "track_split_min_truth_speed_ms": float(np.linalg.norm(tv[:, :2], axis=1).min()),
        "along_cross_agreement_with_ch6_p50_m": ch6_agree,
        "tight_along_p50_by_segment_m": [float(x) for x in rows["tight_along_p50_m"]],
        "tight_cross_p50_by_segment_m": [float(x) for x in rows["tight_cross_p50_m"]],
        "loose_along_p50_by_segment_m": [float(x) for x in rows["loose_along_p50_m"]],
        "loose_cross_p50_by_segment_m": [float(x) for x in rows["loose_cross_p50_m"]],
        "ellipse_epoch_index": int(k_ell),
        "ellipse_epoch_t_s": float(cap_t["t_s"]),
        "ellipse_n_sats": int(cap_t["n_sats"]),
        "ellipse_major_before_m": maj0, "ellipse_minor_before_m": min0,
        "ellipse_major_after_m": maj1, "ellipse_minor_after_m": min1,
        "ellipse_major_azimuth_before_deg": az0,
        "ellipse_major_azimuth_after_deg": az1,
        "ellipse_minor_axis_shrink_x": float(min0 / min1),
        "ellipse_major_axis_shrink_x": float(maj0 / maj1),
        "least_constrained_sigma_before_m": float(np.sqrt(var_before)),
        "least_constrained_sigma_after_m": float(np.sqrt(var_after)),
        "least_constrained_var_before_over_after_x": float(var_before / var_after),
        "least_constrained_max_row_residual": float(proj.max()),
        "panel_null_direction_sigma_before_over_after_x": panel_null_ratio,
        "panel_drawn_horizontal_sigma_before_over_after_x": panel_horiz_ratio,
        "least_constrained_clock_component_m_per_m": float(c_unc),
        "measurement_matrix_smallest_singular_value": float(sv[-1]),
        "consistency_tight_by_segment": [float(x) for x in cons["consistency_tight"]],
        "consistency_loose_by_segment": [float(x) for x in cons["consistency_loose"]],
        "chi2_3dof_median_reference": CHI2_3DOF_MEDIAN,
        "clock_h_scales": [float(x) for x in clk_scale_arr],
        "clock_S_d_m2_s3": [float(x) for x in clk_Sd_arr],
        "clock_sweep_err_at_last_sub_four_m": [float(x) for x in clk_end_arr],
        "clock_sweep_two_sat_p50_m": [float(x) for x in clk_p50_arr],
        "clock_quietest_over_noisiest_two_sat_p50_x": float(clk_p50_arr[-1] / clk_p50_arr[0]),
        "dropped_doppler_lever_rate_p50_turning_m_s": dropped["p50_turning_m_s"],
        "dropped_doppler_lever_rate_max_m_s": dropped["max_m_s"],
        "dropped_over_doppler_sigma_p50_turning_x": float(
            dropped["p50_turning_m_s"] / dropped["median_doppler_sigma_m_s"]),
        "open_sky_p50_with_lever_rate_term_m": dropped["open_sky_p50_with_term_m"],
        "frac_epochs_turning": dropped["frac_epochs_turning"],
        "init_heading_sigma_deg": float(init["report"]["heading_sigma_deg"]),
        "gate_chi2_1dof_operational": CHI2_1DOF_999,
        "gate_chi2_1dof_99_printed": CHI2_1DOF_99,
        "n_gated_measurements": int(res_t.m_rejected.sum()),
        "n_measurements_total": int(res_t.m_rejected.size),
    }

    span_text = (f"the whole {cfg.duration_s:.0f} s of the {SCENARIO!r} synthetic drive at "
                 f"{scn.t_gnss_s.size} one-hertz epochs, scored against the scenario's own "
                 f"injected kinematic truth on the {len(t)}-sample inertial grid. Every "
                 f"per-segment row covers the SAME instants for all three arms. The "
                 f"segmentation is the scenario's visibility windows, published here as "
                 f"seg_t0_s/seg_t1_s/seg_policy rather than inferred from a satellite count")

    OUT.mkdir(parents=True, exist_ok=True)
    name = "09_partial_visibility_fast" if FAST else "09_partial_visibility"
    # The payload exists as a NAMED dict so the write goes through require_span
    # (R4.18 at the mechanism), never straight to savez. `span` is a BARE str:
    # np.array("...") is a 0-d ndarray and silently FAILS the isinstance check in
    # sim/cache.py -- and np.savez stores a bare str as exactly that 0-d '<U'
    # array anyway, so the emitted bytes are unchanged by writing it correctly.
    arrays = {
        "t_s": t[idx],
        "seg_t0_s": seg_t0, "seg_t1_s": seg_t1, "seg_n_sats_median": seg_nmed,
        "seg_policy": np.array([str(p) for p in seg_pol]),
        "epoch_t_s": scn.t_gnss_s, "epoch_n_visible": scn.n_visible,
        "epoch_n_used_tight": res_t.epoch_n_used,
        "err_tight_m": e_t[idx], "err_tight_four_plus_m": e_b[idx], "err_loose_m": e_l[idx],
        "truth_xy_m": truth[idx, :2],
        "track_tight_xy_m": res_t.pos[idx, :2], "track_loose_xy_m": res_l.pos[idx, :2],
        "track_tight_four_plus_xy_m": res_b.pos[idx, :2],
        "ellipse_P_before_2x2": P_before[:2, :2], "ellipse_P_after_2x2": P_after[:2, :2],
        "panel_prior_3x3": P_panel_prior, "panel_posterior_3x3": P_panel,
        "ellipse_P_loose_2x2": np.diag(
            res_l.P_diag[int(np.searchsorted(t, cap_t["t_s"])), :2]),
        "least_constrained_row_residual": proj,
        "ellipse_los_ned": los, "ellipse_los_azimuth_deg": np.degrees(
            np.arctan2(los[:, 1], los[:, 0])),
        "ellipse_sigma_pr_m": sig_pr,
        "horizontal_information_anisotropy": aniso,
        "horizontal_information_anisotropy_by_segment": seg_aniso,
        "ellipse_unconstrained_dir_ne": w_unc,
        "sub4_end_t_s": sub4_end["t_s"], "sub4_end_tight_m": sub4_end["tight_m"],
        "sub4_end_tight_four_plus_m": sub4_end["tight_four_plus_m"],
        "sub4_end_loose_m": sub4_end["loose_m"],
        "err_with_lever_rate_m": e_lr[idx],
        "err_tight_along_m": ac["tight"]["along"][idx],
        "err_tight_cross_m": ac["tight"]["cross"][idx],
        "err_loose_along_m": ac["loose"]["along"][idx],
        "err_loose_cross_m": ac["loose"]["cross"][idx],
        "err_tight_along_signed_m": ac["tight"]["along_signed"][idx],
        "err_tight_cross_signed_m": ac["tight"]["cross_signed"][idx],
        "err_loose_along_signed_m": ac["loose"]["along_signed"][idx],
        "err_loose_cross_signed_m": ac["loose"]["cross_signed"][idx],
        "track_split_valid": track_valid[idx],
        "clock_h_scale": clk_scale_arr, "clock_S_d_m2_s3": clk_Sd_arr,
        "clock_err_at_last_sub_four_m": clk_end_arr, "clock_two_sat_p50_m": clk_p50_arr,
        **rows, **axes, **cons,
        **{f"headline__{k}": v for k, v in headline.items()},
        "span": span_text,
        "definitions_json": json.dumps(DEFINITIONS),
        "how_to_read_json": json.dumps(HOW_TO_READ),
    }
    cache.require_span(name, arrays)
    np.savez_compressed(OUT / f"{name}.npz", **arrays)

    prov = {
        "diagnostic_refresh": {"version":"full_position_marginal_v2","date":"2026-09-12",
            "definition":"Same-epoch full 3x3 posterior position marginal; scalar quadratic form includes off-diagonal correlations. Historical diagonal diagnostic superseded.",
            "working_tree_sources":{str(p.relative_to(Path(__file__).resolve().parents[2])):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__),Path(__file__).resolve().parent/'sim/tracker.py',Path(__file__).resolve().parent/'sim/tight.py']}},
        "figure": "fig:tc-partial (sec:tc-partial)",
        "script": "book/code/09_partial_visibility.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {"kind": "synthetic", "generator": "sim.gnss_scenario",
                        "scenario": SCENARIO, "seed": int(cfg.seed),
                        "params": cfg.as_params(),
                        "satellite_state_source": sat_state_source},
        "span": span_text,
        "estimator": {
            "tight": "sim.tight.TightlyCoupledEKF, 17 states, sequential per-satellite "
                     "scalar updates with relinearization, 1-dof chi-square gate at 6.63",
            "tight_four_plus": "the identical estimator with every sub-four epoch emptied",
            "loose": "sim.tracker.LooselyCoupledEKF (Ch6), fed the memoryless snapshot "
                     "position+velocity solve, which exists only at four satellites or more",
            "shared": "one inertial stream, one fair initialization, one inertial Q",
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
    """The three arms of `run_arms` on the same drive at another noise seed."""
    scn = build_scenario(dataclasses.replace(load_scenario(SCENARIO), seed=int(seed)))
    epochs, _ = epochs_from_scenario(scn)
    init = initialize_from_first_epochs(epochs, scn.accel_m_s2[0])
    clk_cfg = dict(clk_S_b=float(scn.truth["clock_S_b_m2_s"]),
                   clk_S_d=float(scn.truth["clock_S_d_m2_s3"]))
    res = run_arms(scn, epochs, init, clk_cfg)[:3]
    t, truth = scn.t_imu_s, scn.truth["pos_ned_m"]
    sub4 = [w for w, n in zip(scn.cfg.visibility, segments_from_scenario(scn)[3]) if n < 4]
    i = int(np.searchsorted(t, sub4[-1].t1_s)) - 1
    m = (t >= sub4[0].t0_s) & (t < sub4[-1].t1_s)
    e = [herr(r, truth) for r in res]
    return [float(t[i])] + [float(x[i]) for x in e] + [float(np.median(x[m])) for x in e]


def seed_sweep():
    cfg = load_scenario(SCENARIO)
    rows = np.array(_sweep(_sweep_worker))
    end, mid = rows[:, 1:4], rows[:, 4:7]
    q = lambda x: [float(v) for v in np.percentile(x, [0, 25, 50, 75, 100])]
    r_end, r_mid = end[:, 1] / end[:, 0], mid[:, 1] / mid[:, 0]
    g = np.random.default_rng(77)
    boot = [np.median(r_end[g.integers(0, len(r_end), len(r_end))]) for _ in range(4000)]
    headline = {
        "n_seeds": len(rows), "last_sub_four_instant_s": float(rows[0, 0]),
        "fourplus_over_tight_min_q25_median_q75_max": q(r_end),
        "fourplus_over_tight_median_ci95": [float(v) for v in np.percentile(boot, [2.5, 97.5])],
        "n_seeds_sub_four_measurements_hurt": int((r_end < 1).sum()),
        "n_seeds_ratio_at_least_ten": int((r_end >= 10).sum()),
        "stretch_median_ratio_min_q25_median_q75_max": q(r_mid),
        "n_seeds_sub_four_measurements_hurt_stretch_median": int((r_mid < 1).sum()),
        "tight_err_m_min_q25_median_q75_max": q(end[:, 0]),
        "fourplus_err_m_min_q25_median_q75_max": q(end[:, 1]),
        "loose_err_m_min_q25_median_q75_max": q(end[:, 2]),
        "loose_over_tight_min_q25_median_q75_max": q(end[:, 2] / end[:, 0]),
        "abs_fourplus_over_loose_minus_one_median_max": [
            float(np.median(abs(end[:, 1] / end[:, 2] - 1))),
            float(np.max(abs(end[:, 1] / end[:, 2] - 1)))],
    }
    _write_sweep("09_partial_visibility_seeds", {
        "noise_seed": np.array(SWEEP_SEEDS), "err_last_sub_four_m": end,
        "err_stretch_median_m": mid,
        "arm_names": np.array(["tight", "tight_four_plus", "loose"])}, headline,
        f"the whole {cfg.duration_s:.0f} s of {SCENARIO!r} at {len(rows)} noise seeds, three "
        f"arms each; errors are horizontal, scored at the last inertial sample inside a "
        f"sub-four window (t = {rows[0, 0]:.2f} s) and as the median over all sub-four windows",
        {"fourplus_over_tight": "horizontal error of the filter denied sub-four epochs over "
         "that of the filter that used them, same seed, same instant. Above 1 means the "
         "sub-four measurements helped.",
         "stretch_median_ratio": "the same ratio of medians over the whole sub-four stretch.",
         "median_ci95": "bootstrap over seeds, 4000 resamples, seed 77."}, cfg)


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
