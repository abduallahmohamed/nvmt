#!/usr/bin/env python3
"""Ch10 `sec:cs-batch`: the boot window as an initializer, and the covariance it hands
forward.

ONE SOLVER, TWO HOMES (CH9-R12): this uses `sim/smoother.py`, the same sliding-window
factor-graph solver Ch9's `sec:tc-methods` measures, run over the FIRST N seconds of a
record with the window pinned to the start instead of sliding. No parallel
implementation exists and none should.

KEY NAMES: `sec:cs-batch` carries a CODE-REQUEST and a FIGURE-REQUEST but **no
`% KEY:` block** -- Tracer drafted the section before the solver existed and left the
results to a later round, so there were no names to read. The names below are therefore
derived from what the section ARGUES, clause by clause, and are reported back so he can
paste a `% KEY:` block rather than reverse-engineer them:

  the four clauses of the honest contract (section's own words)      -> key family
  1. keep any prior/damping term identifiable and separate            -> info_ratio_*
  2. compare solved information against the prior's, direction by
     direction; a direction where they AGREE is one the window
     did not observe                                                  -> info_ratio_*,
                                                                         n_directions_unobserved
  3. if you want a conditioning number, non-dimensionalize first
     (raw eigenvalue spread is units-dependent)                       -> cond_raw,
                                                                         cond_raw_heading_deg,
                                                                         cond_nondimensional
  4. inflate anisotropically, in the weak directions                  -> inflation_*
  plus the third over-confidence mechanism (wrong basin), which the
  section attaches a cheap test to: re-solve from several heading
  initializations and compare converged costs                        -> basin_*

Run:  python3 book/code/ch10/10_boot_window.py    [NVMT_FAST=1]
Emits: book/figures/data/10_boot_window{,_fast}.npz + .prov.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
sys.path.insert(0, str(CODE))
from sim import cache                                        # noqa: E402
from sim import smoother as SM                               # noqa: E402
from sim.heading import HeadingLoggingEKF, heading_variance  # noqa: E402
from sim import tracker as T                                 # noqa: E402
from sim.tight import TightlyCoupledEKF                      # noqa: E402

DATA_DIR = cache.DATA_DIR
IN_DIR = CODE.parent / "figures" / "data"
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""
SEED = 20260822
WINDOW_S = 20.0          # the voice note's own working example, and the section's
STATE_NAMES = (["pos_N", "pos_E", "pos_D", "vel_N", "vel_E", "vel_D",
                "att_x", "att_y", "heading"] + [f"bg_{a}" for a in "xyz"]
               + [f"ba_{a}" for a in "xyz"] + ["clk_b", "clk_d"])
UNOBSERVED_RATIO = 1.05  # information within 5 % of the prior's == the window saw nothing


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


def _cfg():
    """The estimator, at the ULISS real-data configuration Ch6 established. The
    tightly-coupled class is used for its state layout and process model; the boot
    window feeds it loosely-coupled position fixes, which is all a real ULISS log has."""
    return TightlyCoupledEKF(sequential=False, gate_chi2_1dof=None,
                             accel_vrw=0.3, gyro_arw=1.0e-3,
                             accel_bias_rw=5.0e-3, gyro_bias_rw=2.0e-5)


def _uliss(cache_name="06_uliss_track_real"):
    p = IN_DIR / f"{cache_name}.npz"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing; rebuild with ULISS_ROOT set")
    z = np.load(p, allow_pickle=True)
    t = np.asarray(z["imu_t_s"], float)
    acc = np.asarray(z["imu_accel_ms2"], float) * T.ULISS_FLU_TO_FRD
    gyr = np.asarray(z["imu_gyro_rads"], float) * T.ULISS_FLU_TO_FRD
    fixes = [T.GpsFix(t=float(z["gnss_t_s"][k]), pos_ned=z["gnss_pos_ned_m"][k],
                      pos_std=z["gnss_pos_std_m"][k], vel_ned=z["gnss_vel_ned_ms"][k],
                      vel_std=np.full(3, float(z["gnss_vel_std_ms"][k])))
             for k in range(len(z["gnss_t_s"]))]
    return t, gyr, acc, fixes, z


def _solve_window(cfg, t, gyr, acc, fixes, window_s, q0, p0, v0, P0=None,
                  max_iters=4, no_measurements=False):
    """Pin the window to the START of the record and solve it once (never sliding).

    `no_measurements=True` builds nodes at the SAME instants carrying no measurement at
    all, which is the reference the information ratio needs: the same prior, propagated
    over the same span, having observed nothing. Passing an empty fix list instead would
    build no nodes and hand back the prior unchanged -- which is what it did on my first
    attempt, and every 'no-measurement sigma' came out exactly equal to the prior sigma,
    a tell that says the reference never propagated.
    """
    m = [f for f in fixes if f.t <= window_s]
    im = t <= window_s
    sm = SM.FixedLagSmoother(cfg=cfg, window_s=None, max_iters=max_iters)
    if no_measurements:
        from sim.tight import RawEpoch
        eps = [RawEpoch(t=f.t, sats=[]) for f in m]
        out = sm.run(t[im], gyr[im], acc[im], eps, q0=q0, p0=p0, v0=v0,
                     P0=(cfg.P0() if P0 is None else P0))
    else:
        out = sm.run(t[im], gyr[im], acc[im], [], q0=q0, p0=p0, v0=v0,
                     P0=(cfg.P0() if P0 is None else P0), fixes=m)
    return out, len(m)


def _info_ratio(P_solved, P_prior):
    """Solved marginal information over the prior's, direction by direction.

    THE SECTION'S SECOND CLAUSE, and it is a stronger test than a conditioning number:
    a direction where the two AGREE is a direction the window did not observe. Computed
    per state axis on the marginal variances, so a ratio of 1 means "the window added
    nothing here" and a large ratio means "the window measured this".
    """
    vs = np.clip(np.asarray(P_solved, float), 1e-300, None)
    vp = np.clip(np.asarray(P_prior, float), 1e-300, None)
    return vp / vs                       # information ratio = prior variance / solved


def _cond_numbers(Lam, prior_sigma):
    """Raw condition number, the SAME number with heading expressed in degrees, and the
    non-dimensionalized one. Publishing the first two together is the section's point:
    the raw spread is not a property of the estimation problem, because rescaling one
    state changes it."""
    Lam = 0.5 * (np.asarray(Lam, float) + np.asarray(Lam, float).T)
    raw = float(np.linalg.cond(Lam))
    S = np.eye(Lam.shape[0])
    S[8, 8] = np.pi / 180.0              # heading in degrees instead of radians
    deg = float(np.linalg.cond(S @ Lam @ S))
    Sn = np.diag(np.asarray(prior_sigma, float))
    nond = float(np.linalg.cond(Sn @ Lam @ Sn))
    return raw, deg, nond


def main():
    print(f"Ch10 boot window (FAST={FAST}, window {WINDOW_S:.0f} s) "
          f"-- solver sim/smoother.py, CH9-R12 one-solver-two-homes")
    cfg = _cfg()
    n = cfg.n_state
    arrays = {}

    t, gyr, acc, fixes, z = _uliss()
    q0 = T.init_attitude_ned(acc[0])
    p0 = np.asarray(fixes[0].pos_ned, float)
    v0 = np.asarray(fixes[0].vel_ned, float)
    P0m = cfg.P0()
    prior_var = np.diag(P0m).copy()

    out, n_fix = _solve_window(cfg, t, gyr, acc, fixes, WINDOW_S, q0, p0, v0)
    solved_var = out.sm_P_diag[-1]
    # HEADING IS NOT solved_var[8]. The solver uses the filter's local, body-axis attitude
    # error (sim/smoother.py `boxminus_state`), so index 8 is the sensor's z axis. The
    # variance about the vertical needs the last node's 3x3 attitude block and ITS attitude.
    solved_head_var = heading_variance(out.sm_P_att[-1], out.sm_quat[-1])
    # THE DENOMINATOR IS NOT THE PRIOR AT t=0. Comparing the window's END marginal
    # against the prior at the window's START confounds "what the measurements bought"
    # with "twenty seconds of process noise", and it produces nonsense like a direction
    # whose solved sigma is LARGER than its prior being labelled unobserved. The right
    # reference is the SAME prior propagated to the SAME instant with NO measurements:
    # the difference between that and the solved marginal is exactly what the window
    # measured. This is Kalman's still-window falsifier generalized to every direction.
    noref, _ = _solve_window(cfg, t, gyr, acc, fixes, WINDOW_S, q0, p0, v0,
                             no_measurements=True)
    prior_ref_var = noref.sm_P_diag[-1]
    ratio = _info_ratio(solved_var, prior_ref_var)
    ref_head_var = heading_variance(noref.sm_P_att[-1], noref.sm_quat[-1])
    head_ratio = float(_info_ratio(solved_head_var, ref_head_var))
    arrays["uliss_info_ratio_about_vertical"] = np.float64(head_ratio)
    arrays["uliss_no_measurement_sigma_about_vertical_deg"] = np.float64(
        np.degrees(np.sqrt(ref_head_var)))
    arrays["uliss_body_z_tilt_from_vertical_deg_at_window_end"] = np.float64(
        np.degrees(np.arccos(np.clip(T.rotmat(out.sm_quat[-1])[2, 2], -1.0, 1.0))))

    print(f"\nULISS S1/TEST_01, first {WINDOW_S:.0f} s: {n_fix} fixes, "
          f"{int(np.sum(t <= WINDOW_S))} inertial samples")
    print("  WHAT THE WINDOW MEASURED -- solved information over the information the SAME")
    print("  window would have ended with had it seen NO measurements. A ratio at 1.00 means")
    print("  the measurements added nothing in that direction (the section's second clause).")
    print(f"{'state':>10} {'no-meas sigma':>14} {'solved sigma':>13} {'info ratio':>11}   verdict")
    unobs = []
    for i, nm in enumerate(STATE_NAMES[:n]):
        ps, ss = np.sqrt(max(prior_ref_var[i], 0.0)), np.sqrt(max(solved_var[i], 0.0))
        v = "UNOBSERVED by the window" if ratio[i] < UNOBSERVED_RATIO else ""
        if ratio[i] < UNOBSERVED_RATIO:
            unobs.append(nm)
        print(f"{nm:>10} {ps:14.5f} {ss:13.5f} {ratio[i]:11.3f}   {v}")
        arrays[f"uliss_info_ratio__{nm}"] = np.float64(ratio[i])
        arrays[f"uliss_no_measurement_sigma__{nm}"] = np.float64(ps)
        arrays[f"uliss_solved_sigma__{nm}"] = np.float64(ss)
    # THE COUNT'S BASIS, stated: the clock states are unobservable in a LOOSELY-coupled
    # boot window BY CONSTRUCTION (there are no pseudoranges to observe them with), so
    # counting them among the unobserved directions would inflate the number with two
    # cells that could never have been anything else. They are reported separately.
    nav = [nm for nm in unobs if not nm.startswith("clk")]
    clk = [nm for nm in unobs if nm.startswith("clk")]
    arrays["uliss_n_directions_unobserved"] = np.float64(len(nav))
    arrays["uliss_unobserved_directions_json"] = json.dumps(nav)
    arrays["uliss_n_state_directions"] = np.float64(n - 2)
    arrays["uliss_n_clock_directions_excluded"] = np.float64(len(clk))
    print(f"  -> {len(nav)} of {n - 2} NAVIGATION directions unobserved: "
          f"{', '.join(nav) or 'none'}")
    print(f"     (clock states excluded from the count: unobservable in a loosely-coupled "
          f"window by construction)")

    # ---- clause 3: the conditioning number is units-dependent -----------------
    Lam_solved = np.diag(1.0 / np.clip(solved_var, 1e-300, None))
    raw, deg, nond = _cond_numbers(Lam_solved, np.sqrt(prior_var))
    # WHICH states set the condition number, because that is what decides whether
    # rescaling any particular one changes it. Published so the claim in `definitions`
    # is checkable instead of asserted.
    _lam_diag = np.diag(np.asarray(Lam_solved, float))
    _i_max, _i_min = int(np.argmax(_lam_diag)), int(np.argmin(_lam_diag))
    _heading_is_extreme = 8 in (_i_max, _i_min)
    arrays["uliss_cond_extreme_max_state"] = STATE_NAMES[_i_max]
    arrays["uliss_cond_extreme_min_state"] = STATE_NAMES[_i_min]
    arrays["uliss_cond_heading_is_an_extreme"] = np.float64(1.0 if _heading_is_extreme else 0.0)
    arrays["uliss_cond_heading_information"] = np.float64(_lam_diag[8])
    arrays["uliss_cond_heading_information_in_degrees"] = np.float64(
        _lam_diag[8] * (np.pi / 180.0) ** 2)
    arrays["uliss_cond_raw"] = np.float64(raw)
    arrays["uliss_cond_raw_heading_in_degrees"] = np.float64(deg)
    arrays["uliss_cond_nondimensional"] = np.float64(nond)
    arrays["uliss_cond_raw_over_degrees_x"] = np.float64(raw / deg if deg else np.nan)
    arrays["uliss_cond_raw_over_nondimensional_x"] = np.float64(raw / nond if nond else np.nan)
    print(f"\n  CONDITIONING (clause 3): raw {raw:.3e} against non-dimensionalized "
          f"{nond:.3e}\n  -- the raw number is {raw / nond:.3g}x the meaningful one, because it is "
          f"reading a unit\n  mismatch (metres against radians against metres per second) as "
          f"ill-conditioning.")
    print(f"  Reported honestly: re-expressing HEADING in degrees changes it by "
          f"{raw / deg:.3g}x here, which is\n  NOT the dramatic demonstration the point "
          f"deserves -- on this matrix heading is not the\n  extreme direction, so rescaling it "
          f"moves nothing. The units-dependence is real and is\n  carried by the raw-vs-"
          f"non-dimensional gap above, not by this particular rescale.")

    # ---- clause 4: anisotropic inflation --------------------------------------
    # inflate ONLY where the window measured nothing, by enough to restore the prior
    infl = np.where(ratio < UNOBSERVED_RATIO, 1.0, 1.0)
    infl_aniso = np.where(ratio < UNOBSERVED_RATIO, prior_var / np.clip(solved_var, 1e-300, None), 1.0)
    scalar_needed = float(np.max(infl_aniso))
    arrays["uliss_anisotropic_inflation_max_x"] = np.float64(scalar_needed)
    arrays["uliss_anisotropic_inflation_n_directions"] = np.float64(int((infl_aniso > 1.0).sum()))
    # the cost of the scalar fallback: how much the WELL-measured directions get widened
    well = ratio >= UNOBSERVED_RATIO
    arrays["uliss_scalar_inflation_overwidens_well_measured_x"] = np.float64(scalar_needed)
    arrays["uliss_n_well_measured_directions"] = np.float64(int(well.sum()))
    print(f"\n  INFLATION (clause 4): {int((infl_aniso > 1.0).sum())} direction(s) need widening; "
          f"the scalar\n  fallback would widen the {int(well.sum())} well-measured directions by the "
          f"same {scalar_needed:.1f}x,\n  which is what throws away most of what the batch was for.")

    # ---- the multi-basin heading test (third over-confidence mechanism) --------
    print(f"\n  BASIN TEST: re-solve the SAME window from several heading initializations\n"
          f"  and compare the costs the solver converges to (the section's cheap test).")
    heads = [0.0, 90.0, 180.0, 270.0] if not FAST else [0.0, 180.0]
    costs = []
    for h in heads:
        qh = T.init_attitude_ned(acc[0], heading_rad=np.radians(h))
        o, _ = _solve_window(cfg, t, gyr, acc, fixes, WINDOW_S, qh, p0, v0)
        # cost proxy: total weighted position residual the solution leaves on the fixes
        c = 0.0
        for f in [f for f in fixes if f.t <= WINDOW_S]:
            k = int(np.argmin(np.abs(o.sm_t - f.t)))
            r = np.asarray(f.pos_ned, float) - o.sm_pos[k]
            c += float(np.sum((r / np.asarray(f.pos_std, float)) ** 2))
        costs.append(c)
        print(f"    heading init {h:6.1f} deg -> converged cost {c:12.3f}")
    costs = np.asarray(costs, float)
    best = float(costs.min())
    BASIN_TOL = 0.05                 # "comparable cost" = within this fraction of the best
    within = int(np.sum(costs <= best * (1.0 + BASIN_TOL)))
    spread = float(costs.max() / max(best, 1e-12))
    arrays["uliss_basin_heading_inits_deg"] = np.asarray(heads, float)
    arrays["uliss_basin_costs"] = costs
    arrays["uliss_basin_best_cost"] = np.float64(best)
    arrays["uliss_basin_n_within_5pct"] = np.float64(within)
    arrays["uliss_basin_n_tested"] = np.float64(len(heads))
    arrays["uliss_basin_tolerance_frac"] = np.float64(BASIN_TOL)
    arrays["uliss_basin_cost_spread_x"] = np.float64(spread)
    # THE VERDICT IS COMPUTED FROM THE COSTS, and the previous wording was simply false
    # against its own array: it said the heading initializations "all converge to the
    # same minimum" while the four costs it published spanned 0.746 to 1.199, a factor
    # of 1.6. `n_within_5pct` = 1 does NOT mean one basin; it means only ONE
    # initialization reached the best cost and the others did not converge to it. Caught
    # by Fig reading the array beside the sentence.
    if within > 1:
        arrays["uliss_basin_verdict"] = (
            f"MULTIPLE BASINS AT COMPARABLE COST: {within} of {len(heads)} heading "
            f"initializations finish within {BASIN_TOL:.0%} of the best cost "
            f"({best:.3f}). P0 from this window is a WITHIN-BASIN number and must not be "
            f"handed forward as though it described the whole belief.")
    elif spread <= 1.0 + BASIN_TOL:
        arrays["uliss_basin_verdict"] = (
            f"ONE BASIN: all {len(heads)} heading initializations finish within "
            f"{BASIN_TOL:.0%} of each other (spread {spread:.3f}x), so P0 describes the "
            f"belief rather than one basin of it.")
    else:
        arrays["uliss_basin_verdict"] = (
            f"HEADING-INITIALIZATION DEPENDENT, which is neither of the two clean "
            f"answers: only {within} of {len(heads)} initializations reaches the best "
            f"cost ({best:.3f}) and the costs span {spread:.3f}x up to "
            f"{costs.max():.3f}. The solver does NOT converge to a common minimum from "
            f"every heading, so the run does not establish a single basin -- but neither "
            f"does it show two basins at COMPARABLE cost, which is what would license "
            f"the within-basin warning. Read it as: this window's solution depends on "
            f"where the heading starts, and P0 from it inherits that dependence. "
            f"Distinguishing 'genuinely multi-modal' from 'not yet converged' needs more "
            f"iterations or a longer window and is not settled here.")
    print(f"    -> {within} of {len(heads)} within {BASIN_TOL:.0%} of the best cost "
          f"({best:.3f}); spread {spread:.3f}x. {str(arrays['uliss_basin_verdict']).split(':')[0]}")

    # ---- the handover, and the trap -------------------------------------------
    # the plain filter, started at the first sample, evaluated at the window's end
    # THE BASELINE MUST EAT THE SAME MEASUREMENTS. My first version ran the filter with
    # an EMPTY fix list, i.e. pure dead reckoning, and duly reported a 1215 m sigma -- a
    # comparison the boot window could not lose. The honest baseline is the book's own
    # loosely-coupled tracker at the ULISS configuration, fed the identical fixes.
    lc = HeadingLoggingEKF(**T.ULISS_REAL_CFG).run(
        t, gyr, acc, [f for f in fixes if f.t <= WINDOW_S], q0=q0, p0=p0, v0=v0)
    kW = int(np.searchsorted(t, WINDOW_S)) - 1
    ekf = lc
    f_sig_pos = float(np.sqrt(max(ekf.P_diag[kW, 0] + ekf.P_diag[kW, 1], 0.0)))
    b_sig_pos = float(np.sqrt(max(solved_var[0] + solved_var[1], 0.0)))
    f_sig_hd = float(np.degrees(np.sqrt(max(ekf.head_var[kW], 0.0))))
    b_sig_hd = float(np.degrees(np.sqrt(max(solved_head_var, 0.0))))
    arrays["uliss_handover_sigma_pos_m"] = np.float64(b_sig_pos)
    arrays["uliss_filter_sigma_pos_m_at_window_end"] = np.float64(f_sig_pos)
    arrays["uliss_handover_sigma_heading_deg"] = np.float64(b_sig_hd)
    arrays["uliss_filter_sigma_heading_deg_at_window_end"] = np.float64(f_sig_hd)
    arrays["uliss_handover_over_filter_pos_sigma_x"] = np.float64(
        b_sig_pos / f_sig_pos if f_sig_pos else np.nan)
    arrays["uliss_handover_over_filter_heading_sigma_x"] = np.float64(
        b_sig_hd / f_sig_hd if f_sig_hd else np.nan)
    print(f"\n  HANDOVER at t={WINDOW_S:.0f} s -- batch vs the recursion's own covariance:")
    print(f"    position 1-sigma  batch {b_sig_pos:8.3f} m   filter {f_sig_pos:8.3f} m   "
          f"ratio {b_sig_pos / f_sig_pos:6.3f}")
    print(f"    heading  1-sigma  batch {b_sig_hd:8.3f} deg filter {f_sig_hd:8.3f} deg "
          f"ratio {b_sig_hd / f_sig_hd:6.3f}")
    if b_sig_hd < f_sig_hd and head_ratio < UNOBSERVED_RATIO:
        print("    *** THE TRAP, MEASURED: the batch reports a TIGHTER heading than the "
              "recursion while\n        its own information ratio says the window measured "
              "NOTHING about heading. That is\n        manufactured certainty (sec:cs-batch's "
              "second mechanism), caught by the contract's\n        own test rather than by "
              "a reviewer.")
        arrays["uliss_manufactured_certainty_detected"] = np.float64(1.0)
    else:
        arrays["uliss_manufactured_certainty_detected"] = np.float64(0.0)

    arrays["uliss_window_s"] = np.float64(WINDOW_S)
    arrays["uliss_n_fixes_in_window"] = np.float64(n_fix)
    arrays["uliss_unobserved_ratio_threshold"] = np.float64(UNOBSERVED_RATIO)

    arrays["span"] = (
        f"ULISS S1/TEST_01 (Etalab 2.0), the FIRST {WINDOW_S:.0f} s of the record as cached "
        f"in 06_uliss_track_real.npz: {n_fix} NAV-PVT fixes and "
        f"{int(np.sum(t <= WINDOW_S))} inertial samples at 50 Hz. ONE track, ONE subject, ONE "
        f"window -- a mechanism demonstration, never a population claim. The person stands "
        f"still for the whole window (the foot reference does not move until about 116 s), "
        f"but the SENSOR is not still: it is at rest until about 14 s and turned fast after "
        f"that (06_coldstart's fast_turning_*), so this is a standing window and not a "
        f"still-sensor window.")
    arrays["definitions"] = json.dumps({
        "solver": ("sim/smoother.py, the SAME sliding-window factor-graph solver Ch9's "
                   "sec:tc-methods measures, with the window PINNED to the start of the "
                   "record instead of sliding (CH9-R12, one solver two homes). Fed "
                   "loosely-coupled position fixes here because a real ULISS log has only "
                   "the receiver's NAV-PVT solution, not raw observables."),
        "info_ratio": ("prior variance over solved variance, per state axis = how much "
                       "information the window ADDED in that direction. 1.00 means it added "
                       "nothing. This is sec:cs-batch's second clause and it is a stronger "
                       f"test than a conditioning number. A direction counts as unobserved "
                       f"below {UNOBSERVED_RATIO}."),
        "cond_numbers": (
            "three of them ON PURPOSE, and the middle one did NOT do what it was added to "
            "show -- reported rather than quietly dropped. `cond_raw` and "
            "`cond_raw_heading_in_degrees` are the same matrix with heading expressed in "
            "radians and in degrees. On this window they are BITWISE EQUAL, and that is "
            "correct arithmetic, not a missing rescale: a condition number is set by the "
            "largest and smallest eigenvalues only, and heading is NEITHER "
            "(`uliss_cond_extreme_max_state` / `_min_state` name the two that are; heading's "
            "information moves from `uliss_cond_heading_information` to "
            "`..._in_degrees` under the rescale and stays strictly between them). So the "
            "section's claim that changing heading's units changes the number is TRUE IN "
            "GENERAL and FALSE ON THIS WINDOW, and the demonstration that does carry it here "
            "is `cond_raw` against `cond_nondimensional`: the raw number is "
            "`uliss_cond_raw_over_nondimensional_x` times the meaningful one, because it is "
            "reading a unit mismatch between metres, radians and metres per second as "
            "ill-conditioning. A sharper way to say the same thing: a raw condition number "
            "is a statement about exactly two states and is blind to the other fifteen, "
            "which is why re-expressing a non-extreme state is free. `cond_nondimensional` "
            "rescales by the prior sigmas and is the one to quote."),
        "heading_axis": (
            "`uliss_handover_sigma_heading_deg`, `uliss_filter_sigma_heading_deg_at_window_end` "
            "and their ratio are 1-sigmas about the VERTICAL, sqrt((R P_att R^T)[2,2]) with "
            "each estimator's own attitude (corrected 2026-12-15; they used to read the body-z "
            "entry). Every per-direction key whose suffix is `heading` "
            "(`uliss_info_ratio__heading`, `uliss_solved_sigma__heading`, "
            "`uliss_no_measurement_sigma__heading`, `uliss_cond_heading_*`) is the STATE "
            "DIRECTION, i.e. the sensor's z axis, and is unchanged. The information ratio "
            "about the vertical is `uliss_info_ratio_about_vertical`."),
        "inflation": ("anisotropic inflation restores the prior in the directions the window "
                      "did not measure. The scalar fallback is reported by how much it would "
                      "OVER-widen the well-measured directions, which is the cost the section "
                      "names."),
        "basin_test": (
            "re-solve the SAME window from several heading initializations and compare the "
            "costs the solver converges to; the cost is the total weighted position residual "
            "the solution leaves on the window's fixes. The tolerance is stated ONCE, as "
            "`uliss_basin_tolerance_frac`, and `uliss_basin_verdict` is COMPUTED from the "
            "costs against it -- there are THREE outcomes and the verdict names whichever "
            "holds: (a) more than one initialization within the tolerance of the best cost "
            "= multiple basins at comparable cost, so P0 is a within-basin number; (b) ALL "
            "initializations within the tolerance of each OTHER (`uliss_basin_cost_spread_x` "
            "at or below 1 + tolerance) = one basin; (c) neither -- only one initialization "
            "reaches the best cost and the rest land at materially higher ones, which "
            "establishes that the solution depends on where the heading starts WITHOUT "
            "establishing two basins at comparable cost. An earlier version of this cache "
            "had a two-branch verdict and duly printed (b)'s wording for case (c), claiming "
            "the initializations 'all converge to the same minimum' beside costs spanning "
            "1.6x."),
        "manufactured_certainty": ("the flag fires when the batch reports a TIGHTER heading "
                                   "sigma than the recursion while its own information ratio "
                                   "says the window measured nothing about heading -- the "
                                   "second over-confidence mechanism, detected by the "
                                   "contract's own test."),
        "NO_KEY_BLOCK_EXISTED": ("sec:cs-batch carries a CODE-REQUEST and a FIGURE-REQUEST but "
                                 "no `% KEY:` block: it was drafted before the solver existed. "
                                 "These names are derived from the section's four contract "
                                 "clauses and are reported to Tracer so he can paste a KEY "
                                 "block rather than reverse-engineer them."),
    })
    arrays["source_kind"] = "real (ULISS S1/TEST_01)"
    arrays["git_commit"] = _git()

    name = f"10_boot_window{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    headline = {k: float(arrays[k]) for k in sorted(arrays)
                if np.asarray(arrays[k]).dtype.kind in "fiub"
                and np.asarray(arrays[k]).ndim == 0}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:cs-batch-window (sec:cs-batch)",
        "script": "book/code/ch10/10_boot_window.py",
        "solver": "book/code/sim/smoother.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "real",
        "sources": ["ULISS (Fu 2023, GEOLOC / Univ. Gustave Eiffel), Etalab Open License "
                    "2.0, DOI 10.57745/ZCBIIB -- cite fu2023uliss"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": headline,
        "OWED_TO_TRACER": ("sec:cs-batch has no % KEY: block; these key names are derived "
                           "from its four contract clauses. Paste them into the section "
                           "rather than inventing a second set."),
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print("Done.")


if __name__ == "__main__":
    main()
