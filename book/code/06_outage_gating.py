#!/usr/bin/env python3
"""Ch6 practical-realities data: the two REAL-DATA caches the rec10 revision asks for.
Single authoritative evaluator (ONE-evaluator rule) so the chapter prose, the example box,
and Fig's plots all agree to the digit. Produces two caches under book/figures/data/:

  06_gating.npz   (fig:ot-gating, sec:ot-measurement-practice)
      The Mahalanobis outlier gate on the real pedestrian route. The tracker already carries
      a chi-square innovation gate and builds R from the receiver's per-fix hAcc/vAcc; here we
      log, per fix, the horizontal (2-dof) and full (3-dof) Mahalanobis distance d^2, the
      reported hAcc, and the gate decision, over the SAME ULISS route + tracker config as the
      Ch6 benchmark (sim.tracker.ULISS_REAL_CFG). We follow the receiver's self-flagged 453 m
      worst fix through the gate to CONFIRM Tracer's example-box arithmetic direction (huge
      hAcc -> huge R -> tiny d^2 -> passes harmlessly with near-zero gain), and demonstrate
      the gate's independent value with a documented-synthetic over-confident-outlier injection.

  06_outage.npz   (fig:ot-outage, sec:ot-stream)
      Coasting through a controlled GPS outage. We mask a window of REAL fixes on the same
      ULISS route and log the position error against the independent foot-mounted reference AND
      the filter's own reported 1-sigma horizontal envelope through the coast and re-acquisition
      transient (the envelope grows WITH the drift -> the filter stays honest about being lost).
      A window-length sweep (5/15/30/60 s) publishes P50/P90 drift at re-acquisition + a settle
      time; a clean synthetic companion (exact truth, no foot-truth floor) gives the growth law.
      ADDED 2027-01 (errata 9): the comparator the sweep lacked, holding the last speed and
      course the receiver reported, on the same windows; and the same pair at 30 s over six
      walks and over the committed car drives, the cars started both at the first GPS course
      and facing north.

All position errors reported non-naively (P50/P90/P99). Round-half-up when a QUOTED scalar is
transcribed into prose; cite the cache KEY, not a hand-copied value.

Run:  python3 book/code/06_outage_gating.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Reads the committed ULISS caches (offline): 06_uliss_track_real.npz (IMU + 3D fixes + foot
truth) and 06_uliss_gnss_fixes_real.npz (all 349 NAV-PVT fixes incl. the 453 m 2D fix).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache                                    # noqa: E402  (require_span only)
from sim import tracker as T                             # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260724

# chi-square gate thresholds (standard quantiles; fig:ot-gating draws the 2-dof 99% line)
GATE_2DOF_95, GATE_2DOF_99 = 5.991, 9.210
GATE_3DOF_95, GATE_3DOF_99 = 7.815, 11.345
GATE_3DOF_999 = 16.266                                    # == the tracker default gate_chi2

DURS = np.array([5.0, 15.0, 30.0, 60.0])                 # outage window lengths (s)
REP_OUTAGE_DUR = 15.0                                     # representative window length (documented)
# Every scenario bound below is NAMED because the caches' `span` fields quote them. A span
# that re-states a clip as a literal can drift from the clip the code actually applied --
# the R4.18 defect one level down (Kalman's design rule, span wave 2026-08-26).
GATING_SYNTH_DUR_S = 90.0                                 # synthetic outlier-injection runs
SWEEP_FIRST_START_S = 20.0                                # earliest outage-window start swept
SWEEP_TAIL_MARGIN_S = 10.0                                # keep this much record after a window
OUTAGE_SYNTH_DUR_S = 100.0                                # synthetic coast-law runs
OUTAGE_SYNTH_GAP_STARTS = (30.0, 55.0)                    # gap starts per seed
COMPARE_DUR_S = 30.0                                      # tracker against hold-speed, walks and cars
CAR_GAP_START_S = 20.0                                    # one gap per drive
CAR_POS_STD_M = np.array([5.0, 5.0, 8.0])                 # as the Ch6 car benchmark
CAR_MOVING_MS = 2.0                                       # a GPS course needs a moving car
WALKS = ("06_uliss_track_real", "07_route_S1_T02_real", "07_route_S1_T03_real",
         "07_route_S2_T04_real", "07_route_S2_T05_real", "07_uliss_route_real")


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
# shared: run the ULISS tracker (same config as the Ch6 benchmark evaluator), with optional
# window masking / extra fixes / gate override.
# --------------------------------------------------------------------------
def _uliss_fixes(z, keep_mask=None, extra=None):
    gt = z["gnss_t_s"]
    keep = np.ones(len(gt), bool) if keep_mask is None else keep_mask
    fixes = [T.GpsFix(t=float(gt[k]), pos_ned=z["gnss_pos_ned_m"][k], pos_std=z["gnss_pos_std_m"][k],
                      vel_ned=z["gnss_vel_ned_ms"][k], vel_std=np.full(3, z["gnss_vel_std_ms"][k]))
             for k in range(len(gt)) if keep[k]]
    if extra is not None:
        fixes = fixes + list(extra)
    return fixes


def _run_uliss(z, fixes, gate="default"):
    a = z["imu_accel_ms2"] * T.ULISS_FLU_TO_FRD
    w = z["imu_gyro_rads"] * T.ULISS_FLU_TO_FRD
    cfg = dict(T.ULISS_REAL_CFG)
    if gate != "default":
        cfg["gate_chi2"] = gate
    return T.LooselyCoupledEKF(**cfg).run(
        z["imu_t_s"], w, a, fixes, q0=T.init_attitude_ned(a[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)


def _est_at(z, res, tq):
    return np.stack([np.interp(tq, z["imu_t_s"], res.pos[:, 0]),
                     np.interp(tq, z["imu_t_s"], res.pos[:, 1])], axis=1)


def _d2_horizontal(res):
    """Horizontal (2-dof) Mahalanobis distance per fix from the logged innovation + S, computed
    from the SINGLE source that formed S. Marginal 2-dof stat = the N/E block of S."""
    d2h = np.empty(len(res.fix_t))
    for k in range(len(res.fix_t)):
        r = res.fix_innov[k][:2]
        d2h[k] = float(r @ np.linalg.solve(res.fix_S[k][:2, :2], r))
    return d2h


# ==========================================================================
# (1) GATE LOG  ->  06_gating.npz
# ==========================================================================
def compute_gating():
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    zf = np.load(FIGDATA / "06_uliss_gnss_fixes_real.npz", allow_pickle=True)

    # canonical run: the shipping tracker on the valid 3D fixes (identical to the benchmark).
    # A trailing fix past the last IMU sample is never processed, so align the reported hAcc to
    # the fixes that WERE processed by exact time-match (res.fix_t is a time-ordered subset).
    fixes = _uliss_fixes(z)
    res = _run_uliss(z, fixes)
    fidx = np.searchsorted(z["gnss_t_s"], res.fix_t)
    assert np.allclose(z["gnss_t_s"][fidx], res.fix_t), "fix-time alignment mismatch"
    hacc = z["gnss_pos_std_m"][fidx, 0]                   # per-fix reported horizontal 1-sigma (m)
    d2_full = res.nis                                     # 3-dof position d^2 (the tracker's own NIS)
    d2_horiz = _d2_horizontal(res)
    med = float(np.median(hacc))
    clean = hacc < med; degr = hacc >= med

    out = {
        # per-fix arrays -- fig:ot-gating draws d2_horiz vs the 2-dof 99% line
        "fix_t_s": res.fix_t, "d2_horiz": d2_horiz, "d2_full": d2_full,
        "hacc_m": hacc, "innov_m": res.fix_innov_m,
        "rejected_operational": res.fix_rejected,        # 3-dof gate the tracker actually ships
        "over_2dof99": d2_horiz > GATE_2DOF_99,           # the figure's rejection marking
        # gate thresholds
        "gate_2dof_95": GATE_2DOF_95, "gate_2dof_99": GATE_2DOF_99,
        "gate_3dof_95": GATE_3DOF_95, "gate_3dof_99": GATE_3DOF_99, "gate_3dof_999": GATE_3DOF_999,
        # d^2 distribution (2-dof horizontal, the figure's statistic)
        "d2h_p50": np.percentile(d2_horiz, 50), "d2h_p90": np.percentile(d2_horiz, 90),
        "d2h_p99": np.percentile(d2_horiz, 99), "d2h_max": d2_horiz.max(), "d2h_mean": d2_horiz.mean(),
        # d^2 distribution (3-dof, the tracker's own NIS)
        "d2f_p50": np.percentile(d2_full, 50), "d2f_p90": np.percentile(d2_full, 90),
        "d2f_p99": np.percentile(d2_full, 99), "d2f_max": d2_full.max(), "d2f_mean": d2_full.mean(),
        "n_fixes": len(res.fix_t),
        "n_over_2dof99": int((d2_horiz > GATE_2DOF_99).sum()),
        "n_over_3dof99": int((d2_full > GATE_3DOF_99).sum()),
        "n_rejected_operational": int(res.fix_rejected.sum()),
        # clean vs degraded: does a large reported hAcc predict a large d^2? -> no
        "hacc_median_m": med,
        "clean_d2h_p50": np.percentile(d2_horiz[clean], 50), "clean_d2h_p90": np.percentile(d2_horiz[clean], 90),
        "degr_d2h_p50": np.percentile(d2_horiz[degr], 50), "degr_d2h_p90": np.percentile(d2_horiz[degr], 90),
        "corr_d2h_hacc": float(np.corrcoef(d2_horiz, hacc)[0, 1]),
        # reported-hAcc distribution over the FULL 349-fix set (the figure's optional inset)
        "hacc_all_p50": np.percentile(zf["hacc_m"], 50), "hacc_all_p90": np.percentile(zf["hacc_m"], 90),
        "hacc_all_max": zf["hacc_m"].max(), "hacc_all": zf["hacc_m"], "fix_type_all": zf["fix_type"],
    }
    out.update(_gating_453(z, zf, fixes))
    out.update(compute_gating_synth())
    out["span"] = (
        f"THREE POPULATIONS in one cache, and the per-fix keys are NOT all over the same "
        f"one. "
        f"(1) The gate log, `fix_t_s`/`d2_horiz`/`d2_full`/`hacc_m`/`innov_m`/"
        f"`rejected_operational` and every `d2h_*`/`d2f_*` percentile: ULISS S1/TEST_01 as "
        f"cached in 06_uliss_track_real.npz, run at sim.tracker.ULISS_REAL_CFG, over the "
        f"{int(out['n_fixes'])} fixes the tracker actually PROCESSED. That is the valid 3-D "
        f"NAV-PVT set minus any trailing fix past the last inertial sample; the 2-D fixes "
        f"the loader already excluded upstream never reach this log at all. "
        f"(2) `hacc_all`, `fix_type_all` and the three `hacc_all_*` percentiles are over a "
        f"DIFFERENT AND LARGER SET: every NAV-PVT fix in 06_uliss_gnss_fixes_real.npz, "
        f"{len(out['hacc_all'])} of them, INCLUDING the 2-D fixes excluded upstream. Do not "
        f"compare an `hacc_all_*` percentile with an `hacc_m`-derived one; they are "
        f"different populations by construction, which is the whole point of publishing "
        f"both. "
        f"(3) The `outlier453_*` keys are ONE fix, not a distribution: the receiver's own "
        f"worst self-flagged fix, injected into the canonical run at its real time so its "
        f"d^2 and applied shift can be read. It is a mechanism demonstration on a single "
        f"event. "
        f"(4) The `synth_gate_*` keys are DOCUMENTED SYNTHETIC and share nothing with the "
        f"real route: {int(out['synth_gate_n_mc'])} runs of "
        f"sim.tracker.simulate_tracker_scenario at {GATING_SYNTH_DUR_S:.0f} s, seeds {SEED}-"
        f"{SEED + int(out['synth_gate_n_mc']) - 1} with the outlier draw on "
        f"{SEED + 100}-{SEED + 100 + int(out['synth_gate_n_mc']) - 1}, exact injected truth, "
        f"in which {100*out['synth_gate_frac']:.0f} % of fixes (never the first five) are "
        f"REPLACED by {out['synth_gate_bias_m']:.0f} m position jumps that keep a small "
        f"reported sigma. Rates are means over runs, NIS percentiles are pooled over all "
        f"runs. "
        f"ARM: this is the {'FAST/smoke' if FAST else 'FULL'} arm. Populations (1)-(3) are "
        f"identical in both arms -- the real route does not shrink under NVMT_FAST; only "
        f"the synthetic outlier arm does, at {int(out['synth_gate_n_mc'])} runs here."
    )
    out["source_kind"] = "mixed"
    return out


def _gating_453(z, zf, base_fixes):
    """Follow the receiver's self-flagged 453 m worst fix through the gate. It is a 2D fix
    (fix_type 2, 3 sats), so the shipping tracker excludes it UPSTREAM on the fix-type flag
    before the Mahalanobis gate ever sees it -- an honest THIRD defense layer. To confirm
    Tracer's arithmetic DIRECTION we inject it into the canonical run at its real time and read
    its logged d^2 and the position shift it actually applied."""
    anchor = z["anchor_lat_lon_h"]
    i453 = int(np.argmax(zf["hacc_m"]))
    hacc453 = float(zf["hacc_m"][i453]); vacc453 = float(zf["vacc_m"][i453]); t453 = float(zf["t_s"][i453])
    ned453 = T.geodetic_to_ned(zf["lat_deg"][i453], zf["lon_deg"][i453], zf["height_m"][i453],
                               anchor[0], anchor[1], anchor[2])
    std453 = np.array([max(hacc453, 1.0), max(hacc453, 1.0), max(vacc453, 2.0)])
    inj = T.GpsFix(t=t453 + 1e-4, pos_ned=ned453, pos_std=std453,
                   vel_ned=zf["vel_ned_ms"][i453], vel_std=np.full(3, max(float(zf["sacc_ms"][i453]), 0.3)))
    res = _run_uliss(z, base_fixes + [inj])
    k = int(np.argmin(np.abs(res.fix_t - (t453 + 1e-4))))
    innov = res.fix_innov[k]; S = res.fix_S[k]
    d2h = float(innov[:2] @ np.linalg.solve(S[:2, :2], innov[:2]))
    return {
        "outlier453_t_s": t453, "outlier453_fix_type": int(zf["fix_type"][i453]),
        "outlier453_num_sv": int(zf["num_sv"][i453]), "outlier453_pdop": float(zf["pdop"][i453]),
        "outlier453_hacc_m": hacc453, "outlier453_innov_m": float(np.linalg.norm(innov[:2])),
        "outlier453_d2_horiz": d2h, "outlier453_d2_full": float(res.nis[k]),
        "outlier453_passes_2dof99": bool(d2h <= GATE_2DOF_99),
        "outlier453_track_shift_m": float(np.linalg.norm(res.fix_dpos_m[k][:2])),
    }


def compute_gating_synth():
    """Gate VALUE on the SYNTHETIC scenario (exact truth, sub-metre clean baseline, so the
    outlier effect is not swamped by real-data error). A fixed-seed subset of fixes is REPLACED
    by OVER-CONFIDENT outliers (multipath-style position jumps keeping a small reported std),
    the "lying fix" of the example box. The standard 3-dof 99.9% gate passes clean fixes and
    rejects the outliers (NIS >> 16). Reports NIS separation, detect/false-positive rates, and
    position error gate ON vs OFF. (On the REAL route the same outliers barely move the aggregate
    P90 -- the consumer-handheld baseline error dominates and each transient self-heals at the
    next fix -- so the controlled scenario is the honest place to isolate the gate's value;
    disclosed synthetic.)"""
    n_mc = 3 if FAST else 8
    on_p50, on_p90, off_p50, off_p90 = [], [], [], []
    nis_out_all, nis_clean_all, det, fp = [], [], [], []
    bias_m, frac = 35.0, 0.10
    for s in range(n_mc):
        t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(
            duration_s=GATING_SYNTH_DUR_S, seed=SEED + s)
        rng = np.random.default_rng(SEED + 100 + s)
        idx = np.sort(rng.choice(np.arange(5, len(fixes)), size=max(int(frac * len(fixes)), 3), replace=False))
        outlier_t = set()
        for k in idx:
            ang = rng.uniform(0, 2 * np.pi)
            jump = np.array([bias_m * np.cos(ang), bias_m * np.sin(ang), 0.0])
            fx = fixes[k]
            fixes[k] = T.GpsFix(t=fx.t, pos_ned=fx.pos_ned + jump, pos_std=np.array([2.0, 2.0, 3.0]),
                                vel_ned=fx.vel_ned, vel_std=fx.vel_std)
            outlier_t.add(round(fx.t, 4))
        q0 = T.init_attitude_ned(acc[0])
        r_on = T.LooselyCoupledEKF(gate_chi2=GATE_3DOF_999).run(t, gyr, acc, fixes, q0=q0,
                                                                p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
        r_off = T.LooselyCoupledEKF(gate_chi2=None).run(t, gyr, acc, fixes, q0=q0,
                                                        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
        warm = t > 15
        e_on = np.linalg.norm(r_on.pos - tr["pos"], axis=1)[warm]
        e_off = np.linalg.norm(r_off.pos - tr["pos"], axis=1)[warm]
        on_p50.append(np.percentile(e_on, 50)); on_p90.append(np.percentile(e_on, 90))
        off_p50.append(np.percentile(e_off, 50)); off_p90.append(np.percentile(e_off, 90))
        tmask = np.array([round(tt, 4) in outlier_t for tt in r_on.fix_t])
        nis_out_all.append(r_on.nis[tmask]); nis_clean_all.append(r_on.nis[~tmask])
        det.append(np.mean(r_on.nis[tmask] > GATE_3DOF_999)); fp.append(np.mean(r_on.nis[~tmask] > GATE_3DOF_999))
    nis_out = np.concatenate(nis_out_all); nis_clean = np.concatenate(nis_clean_all)
    return {
        "synth_gate_bias_m": bias_m, "synth_gate_frac": frac, "synth_gate_n_mc": n_mc,
        "synth_gate_outlier_nis_p50": float(np.percentile(nis_out, 50)),
        "synth_gate_outlier_nis_min": float(nis_out.min()),
        "synth_gate_clean_nis_p90": float(np.percentile(nis_clean, 90)),
        "synth_gate_detect_rate": float(np.mean(det)), "synth_gate_false_pos_rate": float(np.mean(fp)),
        "synth_gate_on_p50_m": float(np.mean(on_p50)), "synth_gate_on_p90_m": float(np.mean(on_p90)),
        "synth_gate_off_p50_m": float(np.mean(off_p50)), "synth_gate_off_p90_m": float(np.mean(off_p90)),
    }


# ==========================================================================
# (2) OUTAGE / coasting  ->  06_outage.npz
# ==========================================================================
def _sigma_h(z, res, tq):
    """Reported 1-sigma horizontal envelope sqrt(P_N + P_E) interpolated onto tq."""
    return np.interp(tq, z["imu_t_s"], np.sqrt(res.P_diag[:, 0] + res.P_diag[:, 1]))


def compute_outage():
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    foot_t = z["foot_t_s"]; foot_xy = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    g1 = float(z["gnss_t_s"][-1])
    # fixed alignment from the FULL-fix run so re-alignment cannot absorb coast drift
    foot_aligned = T.align_trajectory_2d(foot_xy, _est_at(z, _run_uliss(z, _uliss_fixes(z)), foot_t))
    out, rep_start = _outage_sweep_uliss(z, foot_t, foot_aligned, g1)
    out.update(_outage_representative(z, foot_t, foot_aligned, rep_start))
    out.update(_outage_sweep_synth())
    out.update(_outage_compare_walks())
    out.update(_outage_compare_cars())
    dur_list = ", ".join("%.0f" % d for d in DURS)
    gap_list = ", ".join("%.0f s" % x for x in OUTAGE_SYNTH_GAP_STARTS)
    out["span"] = (
        f"TWO POPULATIONS plus a comparison set, and the ARM CHANGES THE REAL ONES -- unlike this chapter's other "
        f"real caches, where NVMT_FAST touches only a synthetic companion. "
        f"(1) REAL, the `uliss_*` curves and every `rep_*` key: ULISS S1/TEST_01 as cached "
        f"in 06_uliss_track_real.npz, at sim.tracker.ULISS_REAL_CFG. For each window length "
        f"in [{dur_list}] s the run is repeated with that window "
        f"of REAL fixes MASKED OUT, sweeping the window start from "
        f"{SWEEP_FIRST_START_S:.0f} s to (last fix - length - {SWEEP_TAIL_MARGIN_S:.0f} s) "
        f"in steps of {out['sweep_step_s']:.0f} s; the reported "
        f"P50/P90 are over those starts, so the SWEEP DENSITY IS PART OF THE STATISTIC and "
        f"the FAST arm is a COARSER SWEEP of the same route, not a shorter one. The scored "
        f"quantity is "
        f"the error at the LAST foot sample inside the masked window, i.e. drift at "
        f"re-acquisition, against the independent foot reference. That reference is aligned "
        f"ONCE, from the UNMASKED full-fix run, and that single alignment is reused for every "
        f"masked run on purpose: re-aligning per run would let the fit absorb the coast drift "
        f"this cache exists to measure. `rep_*` is ONE window, the "
        f"{out['rep_dur_s']:.0f} s start whose drift is closest to that length's P50 -- "
        f"median-representative BY CONSTRUCTION, not cherry-picked, and its identity "
        f"(`rep_start_s`) therefore moves with the sweep density too. One track, one subject. "
        f"(2) SYNTHETIC, the `synth_*` curves: for each of the same {len(DURS)} window "
        f"lengths, {int(out['synth_n_seed'])} seeds ({SEED}-"
        f"{SEED + int(out['synth_n_seed']) - 1}) x "
        f"{len(OUTAGE_SYNTH_GAP_STARTS)} gap start times "
        f"({gap_list}) = "
        f"{len(OUTAGE_SYNTH_GAP_STARTS) * int(out['synth_n_seed'])} runs of "
        f"sim.tracker.simulate_tracker_scenario at {OUTAGE_SYNTH_DUR_S:.0f} s with the gap "
        f"INJECTED as "
        f"gps_gap rather than masked afterwards, exact injected truth, at the tracker's "
        f"DEFAULT config. The scored quantity is the error at the gap's end instant. It "
        f"supplies the clean growth law without a foot-truth error floor and is not "
        f"comparable cell-for-cell with the real curve. "
        f"(3) COMPARATOR. `uliss_hold_*` scores, on exactly the windows of (1), the last fix "
        f"carried on at its reported speed and course. `cmp_walk_*`: the same two estimators "
        f"on {int(out['cmp_walk_n'])} gaps of {COMPARE_DUR_S:.0f} s over "
        f"{len(out['cmp_walk_n_per_walk'])} ULISS walks, the foot route placed on the raw "
        f"fixes (so S1/TEST_01 differs from (1) by under a metre); gaps of one walk overlap "
        f"and are not independent trials. `cmp_car_*`: one {COMPARE_DUR_S:.0f} s gap from "
        f"{CAR_GAP_START_S:.0f} s on each of {int(out['cmp_car_n'])} comma2k19 drives, "
        f"unaligned, against the pose pseudo-truth, tracker started at the first GPS course "
        f"taken above {CAR_MOVING_MS:.0f} m/s; `cmp_car_tracker_north_*` is the same tracker "
        f"started facing north. "
        f"ARM: this is the {'FAST/smoke' if FAST else 'FULL'} arm."
    )
    out["source_kind"] = "mixed"
    return out


def _hold_last(fix_t, fix_pos, fix_vel, st, tq):
    """Position at `tq` if the last fix before the gap is carried on at the speed and course
    the receiver reported with it. No inertial sensor."""
    j = int(np.flatnonzero(fix_t < st)[-1])
    return fix_pos[j, :2] + fix_vel[j, :2] * (tq - fix_t[j])


def _place_on_fixes(z, foot_t, foot_xy):
    """The foot route placed by one rotation and one shift on the raw fixes, so neither
    estimator's own track decides where the reference lies."""
    k = (z["gnss_t_s"] >= foot_t[0]) & (z["gnss_t_s"] <= foot_t[-1])
    c = lambda xy: xy[:, 0] + 1j * xy[:, 1]                # plane as complex numbers
    src = c(np.stack([np.interp(z["gnss_t_s"][k], foot_t, foot_xy[:, i]) for i in range(2)], axis=1))
    dst = c(z["gnss_pos_ned_m"][k])
    r = np.vdot(src - src.mean(), dst - dst.mean()); r /= abs(r)
    ref = (c(foot_xy) - src.mean()) * r + dst.mean()
    return np.stack([ref.real, ref.imag], axis=1)


def _outage_compare_walks():
    """30 s gaps every 15 s on six walks: error at the last foot sample inside the gap, for
    the tracker and for holding the last speed and course."""
    tr, hold, n_per = [], [], []
    for name in WALKS[:2] if FAST else WALKS:
        z = np.load(FIGDATA / f"{name}.npz", allow_pickle=True); z = {k: z[k] for k in z.files}
        ft = z["foot_t_s"]; ref = _place_on_fixes(z, ft, np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1))
        gt, d, n0 = z["gnss_t_s"], COMPARE_DUR_S, len(tr)
        for st in np.arange(SWEEP_FIRST_START_S, gt[-1] - d - SWEEP_TAIL_MARGIN_S, 40.0 if FAST else 15.0):
            win = np.flatnonzero((ft >= st) & (ft <= st + d))
            if st + d > z["imu_t_s"][-1] or not len(win) or st + d - ft[win[-1]] > 0.5:
                continue
            te, rf = ft[win[-1]], ref[win[-1]]
            m = z["imu_t_s"] <= te + 0.05                  # nothing after the gap is scored
            zz = {**z, **{k: z[k][m] for k in ("imu_t_s", "imu_accel_ms2", "imu_gyro_rads")}}
            # only fixes before the gap: one returning just after it would leak into the
            # interpolated end-of-gap position
            res = _run_uliss(zz, _uliss_fixes(z, keep_mask=gt < st))
            tr.append(float(np.linalg.norm(_est_at(zz, res, np.array([te]))[0] - rf)))
            hold.append(float(np.linalg.norm(
                _hold_last(gt, z["gnss_pos_ned_m"], z["gnss_vel_ned_ms"], st, te) - rf)))
        n_per.append(len(tr) - n0)
    return {"cmp_walk_n_per_walk": np.array(n_per), **_pair("cmp_walk", tr, hold)}


def _outage_compare_cars():
    """One 30 s gap per committed comma2k19 drive, unaligned, against the pose pseudo-truth."""
    z = np.load(FIGDATA / "09p_comma2k19_routes_real.npz", allow_pickle=True)
    segs = [str(s) for s in z["segment_tokens"]]
    tr, north, hold = [], [], []
    st, d = CAR_GAP_START_S, COMPARE_DUR_S
    for s in segs[:4] if FAST else segs:
        g = lambda k: z[f"{s}__{k}"].astype(float)
        fixes, anchor = T.comma2k19_fixes(*(g(f"gnss_{k}") for k in (
            "lat_deg", "lon_deg", "alt_m", "speed_ms", "bearing_deg", "t_s")))
        for f in fixes:
            f.pos_std = CAR_POS_STD_M
        pt = g("pose_t_s"); j = np.flatnonzero((pt >= st) & (pt <= st + d))[-1]; te = pt[j]
        rf = ((g("pose_pos_ecef_m")[j] - T.geodetic_to_ecef(*anchor))
              @ T._ecef_to_ned_rotation(*anchor[:2]).T)[:2]
        moving = np.flatnonzero(g("gnss_speed_ms") > CAR_MOVING_MS)
        course = np.radians(g("gnss_bearing_deg")[moving[0]]) if len(moving) else 0.0
        t = g("imu_t_s"); m = t <= te + 0.05; t, acc, gyr = t[m], g("imu_accel_ms2")[m], g("imu_gyro_rads")[m]
        fx = [f for f in fixes if f.t < st]
        for head, errs in ((course, tr), (0.0, north)):
            r = T.LooselyCoupledEKF(**T.COMMA_CAR_CFG).run(
                t, gyr, acc, fx, q0=T.init_attitude_ned(acc[0], heading_rad=head),
                p0=fx[0].pos_ned, v0=fx[0].vel_ned)
            errs.append(float(np.hypot(*([np.interp(te, t, r.pos[:, i]) for i in range(2)] - rf))))
        hold.append(float(np.linalg.norm(_hold_last(
            np.array([f.t for f in fixes]), np.array([f.pos_ned for f in fixes]),
            np.array([f.vel_ned for f in fixes]), st, te) - rf)))
    return {**_pair("cmp_car", tr, hold), "cmp_car_tracker_north_err_m": np.array(north),
            "cmp_car_tracker_north_p50_m": float(np.percentile(north, 50)),
            "cmp_car_tracker_north_p90_m": float(np.percentile(north, 90)),
            "cmp_car_n_north_better": int((np.array(north) < np.array(hold)).sum())}


def _pair(key, tr, hold):
    tr, hold = np.array(tr), np.array(hold)
    return {f"{key}_n": len(tr), f"{key}_tracker_err_m": tr, f"{key}_hold_err_m": hold,
            **{f"{key}_{a}_p{q}_m": float(np.percentile(e, q))
               for a, e in (("tracker", tr), ("hold", hold)) for q in (50, 90)},
            f"{key}_n_tracker_better": int((tr < hold).sum())}


def _outage_representative(z, foot_t, foot_aligned, st):
    """The representative window: the masked REP_OUTAGE_DUR-second window whose re-acquisition
    drift is closest to the route P50 for that length (chosen in the sweep, not cherry-picked).
    Logs the position error AND the reported 1-sigma envelope through pre-outage steady state,
    the coast, and the re-acquisition transient (fig:ot-outage).

    Two recovery timescales are reported, because on a consumer handheld they differ by an order
    of magnitude: the position SNAPS back fast at the first returning fix (rep_reacq_step_m), but
    it does not return to the pre-outage floor -- the coast corrupted HEADING (weak observability),
    which re-converges only slowly through motion, so the FULL settle to the steady band is
    heading-limited (rep_settle_s), an honest tie to the chapter's heading-is-the-barrier thesis."""
    dur = REP_OUTAGE_DUR
    keep = ~((z["gnss_t_s"] >= st) & (z["gnss_t_s"] <= st + dur))
    res = _run_uliss(z, _uliss_fixes(z, keep_mask=keep))
    err = np.linalg.norm(_est_at(z, res, foot_t) - foot_aligned, axis=1)
    sig = _sigma_h(z, res, foot_t)
    win = (foot_t >= st - 8.0) & (foot_t <= st + dur + 100.0)     # pre + coast + full re-acq transient
    after = foot_t >= st + dur
    pre = (foot_t >= st - 15.0) & (foot_t < st)
    pre_band = float(np.percentile(err[pre], 90)) if pre.any() else 5.0
    coast_end_err = float(err[after][0]) if after.any() else float("nan")
    # fast position snap-back: coast-end error minus the floor it reaches in the first 5 s back
    step_win = (foot_t >= st + dur) & (foot_t <= st + dur + 5.0)
    poststep_err = float(err[step_win].min()) if step_win.any() else float("nan")
    reacq_step = coast_end_err - poststep_err if not np.isnan(coast_end_err) else float("nan")
    # full settle: first return below the pre-outage band, searched over the whole remaining route
    ta, ea = foot_t[after], err[after]
    below = np.where(ea < max(pre_band, 5.0))[0]
    settle_s = float(ta[below[0]] - (st + dur)) if len(below) else float("nan")
    return {
        "rep_start_s": st, "rep_dur_s": dur,
        "rep_t_s": foot_t[win] - st, "rep_err_m": err[win], "rep_sigma_h_m": sig[win],
        "rep_coast_end_err_m": coast_end_err,
        "rep_poststep_err_m": poststep_err, "rep_reacq_step_m": reacq_step,
        "rep_sigma_start_m": float(sig[foot_t >= st][0]) if (foot_t >= st).any() else float("nan"),
        "rep_sigma_coast_end_m": float(sig[after][0]) if after.any() else float("nan"),
        "rep_pre_band_m": pre_band, "rep_settle_s": settle_s,
    }


def _outage_sweep_uliss(z, foot_t, foot_aligned, g1):
    """Sweep outage windows of each length across the route; record the coast error at
    re-acquisition. Returns per-length P50/P90 and the start of the median-representative
    REP_OUTAGE_DUR window (for the time-series figure)."""
    step = 40.0 if FAST else 15.0
    p50c, p90c = [], []; out = {}; rep_start = None
    hold50, hold90, n_win, n_better = [], [], [], []
    for d in DURS:
        starts = np.arange(SWEEP_FIRST_START_S, g1 - d - SWEEP_TAIL_MARGIN_S, step)
        end_errs, hold_errs = [], []
        for st in starts:
            keep = ~((z["gnss_t_s"] >= st) & (z["gnss_t_s"] <= st + d))
            res = _run_uliss(z, _uliss_fixes(z, keep_mask=keep))
            err = np.linalg.norm(_est_at(z, res, foot_t) - foot_aligned, axis=1)
            win = (foot_t >= st) & (foot_t <= st + d)
            end_errs.append(float(err[win][-1]) if win.any() else np.nan)
            hold_errs.append(float(np.linalg.norm(
                _hold_last(z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_vel_ned_ms"], st, foot_t[win][-1])
                - foot_aligned[win][-1])) if win.any() else np.nan)
        end_errs, hold_errs = np.array(end_errs), np.array(hold_errs)
        hold50.append(float(np.nanpercentile(hold_errs, 50))); hold90.append(float(np.nanpercentile(hold_errs, 90)))
        n_win.append(int(np.isfinite(end_errs).sum())); n_better.append(int((end_errs < hold_errs).sum()))
        p50 = float(np.nanpercentile(end_errs, 50))
        out[f"uliss_p50_{int(d)}s"] = p50
        out[f"uliss_p90_{int(d)}s"] = float(np.nanpercentile(end_errs, 90))
        p50c.append(p50); p90c.append(out[f"uliss_p90_{int(d)}s"])
        if int(d) == int(REP_OUTAGE_DUR):
            rep_start = float(starts[int(np.nanargmin(np.abs(end_errs - p50)))])
    out["dur_s"] = DURS
    out["uliss_p50_curve"] = np.array(p50c); out["uliss_p90_curve"] = np.array(p90c)
    out["uliss_hold_p50_curve"] = np.array(hold50); out["uliss_hold_p90_curve"] = np.array(hold90)
    out["uliss_n_windows"] = np.array(n_win); out["uliss_n_tracker_better"] = np.array(n_better)
    # published so the span states the sweep density it was actually run at rather than
    # re-deriving it from FAST (a span that can drift from its own arm is the R4.18 defect)
    out["sweep_step_s"] = step
    return out, rep_start


def _outage_sweep_synth():
    n_seed = 4 if FAST else 10
    p50c, p90c = [], []
    for d in DURS:
        errs = []
        for s in range(n_seed):
            for st in OUTAGE_SYNTH_GAP_STARTS:
                t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(
                    duration_s=OUTAGE_SYNTH_DUR_S, seed=SEED + s, gps_gap=(st, st + d))
                res = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
                                                p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
                idx = int(np.argmin(np.abs(t - (st + d))))
                errs.append(float(np.linalg.norm(res.pos[idx] - tr["pos"][idx])))
        errs = np.array(errs)
        p50c.append(float(np.percentile(errs, 50))); p90c.append(float(np.percentile(errs, 90)))
    return {"synth_p50_curve": np.array(p50c), "synth_p90_curve": np.array(p90c),
            # published for the same reason as sweep_step_s: the span must state the arm it
            # was actually run at, not re-derive it from FAST
            "synth_n_seed": n_seed}


# --------------------------------------------------------------------------
# two-file cache (same BOOK_REFRESH_DATA escape hatch as sim.cache.cache) + provenance + report
# --------------------------------------------------------------------------
def _cache(name, compute):
    """Local twin of sim.cache.cache (this emitter writes two caches through FIGDATA
    rather than cache.DATA_DIR). R4.18 ENFORCEMENT ADDED 2026-08-26 (Tracer, span wave):
    this helper wrote without ever calling `require_span`, so both of its caches sat in
    `cache_span_debt.json` while the worklist's one-command check could not have detected
    a fix -- a redirected re-emit completed cleanly whether or not a span existed. Adding
    a span here without this line would have satisfied the ledger and nothing else."""
    p = FIGDATA / f"{name}.npz"
    if p.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        z = np.load(p, allow_pickle=True)
        return {k: z[k] for k in z.files}
    d = compute()
    cache.require_span(name, d)
    np.savez(p, **d)
    print(f"cached data {p}")
    return d


def _prov(name, data_source):
    if FAST:
        return
    (FIGDATA / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:ot-gating" if name == "06_gating" else "fig:ot-outage",
        "script": "book/code/06_outage_gating.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": data_source, "seed": SEED, "git_commit": _git(),
    }, indent=2))


def main():
    print(f"=== 06_outage_gating (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    g = _cache("06_gating" + sfx, compute_gating)
    o = _cache("06_outage" + sfx, compute_outage)

    def gf(k):
        return float(np.asarray(g[k]))

    print("\n-- (1) fig:ot-gating: Mahalanobis gate on the REAL ULISS route --")
    print(f"   {int(gf('n_fixes'))} fixes.  horizontal 2-dof d^2:  p50 {gf('d2h_p50'):.2f}  p90 {gf('d2h_p90'):.2f}  "
          f"p99 {gf('d2h_p99'):.2f}  max {gf('d2h_max'):.2f}  (mean {gf('d2h_mean'):.2f})")
    print(f"                       full 3-dof d^2 (NIS):  p50 {gf('d2f_p50'):.2f}  p90 {gf('d2f_p90'):.2f}  "
          f"p99 {gf('d2f_p99'):.2f}  max {gf('d2f_max'):.2f}  (mean {gf('d2f_mean'):.2f})")
    print(f"   clean (hAcc<{gf('hacc_median_m'):.2f} m) d2h p50 {gf('clean_d2h_p50'):.2f}/p90 {gf('clean_d2h_p90'):.2f};  "
          f"degraded d2h p50 {gf('degr_d2h_p50'):.2f}/p90 {gf('degr_d2h_p90'):.2f};  corr(d2h,hAcc)={gf('corr_d2h_hacc'):.2f}")
    print(f"   over 2-dof 99% ({GATE_2DOF_99}): {int(gf('n_over_2dof99'))};  over 3-dof 99% ({GATE_3DOF_99}): "
          f"{int(gf('n_over_3dof99'))};  operational-gate rejects: {int(gf('n_rejected_operational'))}")
    print(f"   reported hAcc over all 349 fixes:  p50 {gf('hacc_all_p50'):.2f}  p90 {gf('hacc_all_p90'):.2f}  "
          f"max {gf('hacc_all_max'):.2f} m")
    print(f"   453 m self-flagged fix (fix_type {int(gf('outlier453_fix_type'))}, {int(gf('outlier453_num_sv'))} sats, "
          f"pDOP {gf('outlier453_pdop'):.1f}):")
    print(f"       hAcc {gf('outlier453_hacc_m'):.1f} m, horiz innovation {gf('outlier453_innov_m'):.1f} m -> "
          f"d2_horiz {gf('outlier453_d2_horiz'):.4f}  (d2_full {gf('outlier453_d2_full'):.4f})")
    print(f"       PASSES 2-dof 99% gate: {bool(g['outlier453_passes_2dof99'])};  track shift applied "
          f"{gf('outlier453_track_shift_m'):.3f} m (near-zero gain)  -> CONFIRMS the arithmetic direction")
    print(f"   synthetic over-confident outliers ({100*gf('synth_gate_frac'):.0f}% @ +{gf('synth_gate_bias_m'):.0f} m, small std): "
          f"outlier NIS p50 {gf('synth_gate_outlier_nis_p50'):.0f} (min {gf('synth_gate_outlier_nis_min'):.1f}) vs "
          f"clean NIS p90 {gf('synth_gate_clean_nis_p90'):.2f}")
    print(f"       gate detect {100*gf('synth_gate_detect_rate'):.0f}%  false-pos {100*gf('synth_gate_false_pos_rate'):.1f}%;  "
          f"pos err gate ON {gf('synth_gate_on_p50_m'):.2f}/{gf('synth_gate_on_p90_m'):.2f} vs "
          f"OFF {gf('synth_gate_off_p50_m'):.2f}/{gf('synth_gate_off_p90_m'):.2f} m (P50/P90)")

    def of(k):
        return float(np.asarray(o[k]))
    print("\n-- (2) fig:ot-outage: coasting through a GPS outage (real ULISS + synthetic law) --")
    print(f"   representative window: {of('rep_dur_s'):.0f} s from t={of('rep_start_s'):.0f} s.  "
          f"coast drift to {of('rep_coast_end_err_m'):.1f} m at re-acq;  reported 1-sigma "
          f"{of('rep_sigma_start_m'):.1f} -> {of('rep_sigma_coast_end_m'):.1f} m through the coast")
    print(f"      re-acq STEP: snaps back {of('rep_reacq_step_m'):.1f} m to a {of('rep_poststep_err_m'):.1f} m floor "
          f"(position-fast);  FULL settle to the {of('rep_pre_band_m'):.1f} m pre-outage band {of('rep_settle_s'):.1f} s "
          f"(heading-limited)")
    print("   window-length sweep: coast error at re-acquisition")
    print("     dur(s)   ULISS real P50/P90         synthetic P50/P90")
    for i, d in enumerate(np.asarray(o["dur_s"])):
        print(f"      {int(d):>3}     {o['uliss_p50_curve'][i]:7.2f} / {o['uliss_p90_curve'][i]:7.2f} m"
              f"       {o['synth_p50_curve'][i]:7.2f} / {o['synth_p90_curve'][i]:7.2f} m")
    print("   against holding the last speed and course (P50/P90)")
    for i, d in enumerate(np.asarray(o["dur_s"])):
        print(f"      {int(d):>3} s, printed gaps (n={int(o['uliss_n_windows'][i])}): tracker "
              f"{o['uliss_p50_curve'][i]:.1f}/{o['uliss_p90_curve'][i]:.1f}  hold {o['uliss_hold_p50_curve'][i]:.1f}/"
              f"{o['uliss_hold_p90_curve'][i]:.1f} m, tracker better {int(o['uliss_n_tracker_better'][i])}")
    for key, lab in (("cmp_walk", "six walks"), ("cmp_car", "cars")):
        print(f"      30 s, {lab} (n={int(of(key + '_n'))}): tracker {of(key + '_tracker_p50_m'):.1f}/{of(key + '_tracker_p90_m'):.1f}  "
              f"hold {of(key + '_hold_p50_m'):.1f}/{of(key + '_hold_p90_m'):.1f} m, tracker better {int(of(key + '_n_tracker_better'))}")
    print(f"      30 s, cars started facing north: tracker {of('cmp_car_tracker_north_p50_m'):.1f}/"
          f"{of('cmp_car_tracker_north_p90_m'):.1f} m, better {int(of('cmp_car_n_north_better'))}")

    _prov("06_gating", {"kind": "real",
                        "dataset": "ULISS S1/TEST_01 (Fu 2023, Etalab-2.0) real pedestrian route",
                        "note": "per-fix Mahalanobis d^2 (2-dof + 3-dof) + hAcc-driven R over the benchmark "
                                "tracker config (sim.tracker.ULISS_REAL_CFG); the 453 m 2D outlier is injected "
                                "to confirm the huge-R -> tiny-d^2 direction",
                        "synthetic_component": "over-confident-outlier injection on the synthetic scenario "
                                               "(documented-synthetic; disclose in caption) isolates the gate's value"})
    _prov("06_outage", {"kind": "real",
                        "dataset": "ULISS S1/TEST_01 (Fu 2023, Etalab-2.0) real pedestrian route",
                        "note": "position error vs independent foot-truth + reported 1-sigma envelope through "
                                "masked GPS-outage windows (real controlled outage)",
                        "synthetic_component": "sim.tracker.simulate_tracker_scenario (exact truth) gives the "
                                               "clean coast growth law; disclose in caption"})
    print("\nDone.")


if __name__ == "__main__":
    main()
