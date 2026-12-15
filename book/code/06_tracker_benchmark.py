#!/usr/bin/env python3
"""Ch6 end-to-end benchmark of the loosely-coupled outdoor tracker (sec:ot-case-study,
fig:ot-benchmark). Produces book/figures/data/06_benchmark.npz.

Three anchors, the book's synthetic-for-injected-truth / real-for-accuracy split
(CH6-R5):

  SYNTHETIC (sim.tracker.simulate_tracker_scenario, exact injected truth) -- carries
    the strict consistency test a real dataset cannot: a Monte Carlo NEES/NIS against
    chi-square bounds, the cold-start settle time, the position-error percentiles with
    along/cross/vertical decomposition, and the conditioning ablation.
  ULISS S1/TEST_01 (real pedestrian, PRIMARY) -- the tracker on a real handheld IMU +
    NAV-PVT fixes, scored against the INDEPENDENT foot-mounted reference trajectory
    (aligned into NED). Real position accuracy + cold start.
  comma2k19 (real car, secondary) -- the same tracker + metrics on a vehicle, scored
    against comma's tightly-coupled INS/GNSS/vision pose PSEUDO-truth (disclosed; the
    survey-grade GSDC-2021 car anchor of CH6-R5 swaps in once its loader lands).

Real handheld/vehicle data needs a looser gate + larger process noise than the
synthetic default: a consumer IMU drifts fast between 1 Hz fixes, so an over-tight
gate would reject good fixes (a divergence death-spiral). That is an honest real-data
lesson, disclosed here.

Run:  python3 book/code/06_tracker_benchmark.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
"""
import json
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, metrics                          # noqa: E402
from sim import tracker as T                            # noqa: E402
from sim import heading as H                            # noqa: E402
from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_NOTE as COMMA_LATENCY_NOTE  # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260714
REAL_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1.0e-3,
                accel_bias_rw=5.0e-3, gyro_bias_rw=2.0e-5)   # consumer-IMU real-data config
# NAMED because the cache's `span` quotes it: a span that re-states a clip as a literal can
# drift from the clip the code applied (Kalman's design rule, span wave 2026-08-26).
CAR_WARM_S = 10.0                                             # comma2k19 cold-start skip


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
def _cold_start_settle(t, perr, Pdiag, thresh_m=5.0):
    """Time until the position error settles below `thresh_m` AND the reported 1-sigma
    agrees with it (a filter that reports tight covariance while still far is lying)."""
    sig = np.sqrt(Pdiag[:, 0] + Pdiag[:, 1])
    ok = (perr < thresh_m) & (sig < 2 * thresh_m)
    for i in range(len(t)):
        if ok[i] and ok[min(i + 50, len(t) - 1):].all() if i + 50 < len(t) else ok[i]:
            return float(t[i])
    return float(t[np.argmax(perr < thresh_m)]) if (perr < thresh_m).any() else float(t[-1])


def compute_synthetic(diagnostics_only=False):
    n_mc = 5 if FAST else 25
    dur = 60.0 if FAST else 90.0
    perr_all, along_all, cross_all, vert_all = [], [], [], []
    nees_runs, nis_all, vnees_runs = [], [], []
    for s in range(n_mc):
        t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=dur, seed=SEED + s)
        q0 = T.init_attitude_ned(acc[0])
        res = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, q0=q0,
                                        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned,
                                        retain_pv_covariance=True)
        warm = t > 15
        perr = np.linalg.norm(res.pos - tr["pos"], axis=1)
        perr_all.append(perr[warm]); vert_all.append(np.abs(res.pos[:, 2] - tr["pos"][:, 2])[warm])
        al, cr = T.along_cross_track(res.pos[warm], tr["pos"][warm])
        along_all.append(al); cross_all.append(cr)
        err6 = np.concatenate([res.pos - tr["pos"], res.vel - tr["vel"]], axis=1)[warm]
        cov6 = res.P_pv[warm]
        nees_runs.append(metrics.nees(err6, cov6))
        # vertical (Down) 1-dof position NEES: err_z^2 / P_zz -- if ~1 the covariance is
        # honest, so a larger vertical ERROR is the fix geometry (weak vertical dilution of
        # precision), not a filter fault (sec:ot-metrics vertical-channel fieldnote).
        vnees_runs.append(((res.pos[:, 2] - tr["pos"][:, 2])[warm] ** 2) / res.P_diag[warm][:, 2])
        nis_all.append(res.nis[np.array(res.fix_t) > 15])
    perr = np.concatenate(perr_all)
    # ensemble NEES: per-timestep mean over the MC runs
    m = min(len(a) for a in nees_runs)
    ens = np.stack([a[:m] for a in nees_runs]).mean(0)
    mv = min(len(a) for a in vnees_runs)
    vnees_ens = np.stack([a[:mv] for a in vnees_runs]).mean(0)
    nees_lo, nees_hi = metrics.chi2_consistency_bounds(6, n_mc)
    nis = np.concatenate(nis_all)
    nis_lo, nis_hi = metrics.chi2_consistency_bounds(3, len(nis))

    diagnostic = {
        "nees_dof": 6, "nees_ens_mean": float(ens.mean()),
        "nees_chi2_lo": nees_lo, "nees_chi2_hi": nees_hi, "nees_series": ens,
        "nees_runs": np.stack([a[:m] for a in nees_runs]), "nees_t_s": t[warm][:m],
        "nees_ens_p50": float(np.percentile(ens,50)), "nees_ens_p90": float(np.percentile(ens,90)),
        "nees_ens_p95": float(np.percentile(ens,95)), "nees_ens_max": float(ens.max()),
        "nees_ens_in_band_fraction": float(np.mean((ens>=nees_lo)&(ens<=nees_hi))),
        "nees_ens_outside_band_fraction": float(np.mean((ens<nees_lo)|(ens>nees_hi))),
        "nees_n_scored_epochs_per_run": m,
        "nees_definition": "e=[p-p_truth,v-v_truth] at each posterior output epoch; e.T solve(full P_pv,e). Ensemble over independent seeds; descriptive summaries over correlated time samples are not independent coverage trials or a global consistency test.",
    }
    if diagnostics_only:
        return diagnostic

    # cold start: wrong initial attitude (heading 120 deg off) + large P0
    t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=dur, seed=SEED)
    q_bad = T.init_attitude_ned(acc[0], heading_rad=np.radians(120.0))
    res = T.LooselyCoupledEKF(P0_heading=(120 * np.pi/180)**2).run(
        t, gyr, acc, fixes, q0=q_bad, p0=fixes[0].pos_ned + np.array([10., 10., 0]), v0=np.zeros(3))
    perr_cs = np.linalg.norm(res.pos - tr["pos"], axis=1)
    settle = _cold_start_settle(t, perr_cs, res.P_diag)

    # ablation: conditioning (calibration) OFF -- a large uncalibrated bias left in.
    # A loose EKF eventually estimates the bias, so the cost lives in the cold-start
    # TRANSIENT (and worsens over any GPS gap); scored over the FULL track including
    # the settle, not just the warm steady state (where the difference washes out).
    big_bg = (0.06, -0.04, 0.05); big_ba = (0.3, -0.2, 0.25)      # uncalibrated consumer IMU
    gap = (8.0, 20.0)                                             # outage during cold start
    p_full, p_abl = [], []
    for s in range(n_mc):
        t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(
            duration_s=dur, seed=SEED + 50 + s, gyro_bias=big_bg, accel_bias=big_ba, gps_gap=gap)
        q0 = T.init_attitude_ned(acc[0])
        win = (t >= gap[0]) & (t <= gap[1] + 2.0)                # the outage + settle
        # conditioned: Ch2-style pre-removal of the bias (good calibration + prior)
        res_f = T.LooselyCoupledEKF().run(
            t, gyr - np.array(big_bg), acc - np.array(big_ba), fixes, q0=q0,
            p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
        # unconditioned: raw IMU, filter must estimate the large bias from scratch
        res_a = T.LooselyCoupledEKF().run(
            t, gyr, acc, fixes, q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
        p_full.append(np.linalg.norm(res_f.pos - tr["pos"], axis=1)[win])
        p_abl.append(np.linalg.norm(res_a.pos - tr["pos"], axis=1)[win])
    abl_full_p90 = float(np.percentile(np.concatenate(p_full), 90))
    abl_off_p90 = float(np.percentile(np.concatenate(p_abl), 90))

    return {
        **diagnostic,
        "pos_err_p50_m": float(np.percentile(perr, 50)),
        "pos_err_p90_m": float(np.percentile(perr, 90)),
        "pos_err_p99_m": float(np.percentile(perr, 99)),
        "along_track_p50_m": float(np.percentile(np.concatenate(along_all), 50)),
        "cross_track_p50_m": float(np.percentile(np.concatenate(cross_all), 50)),
        "vert_err_p50_m": float(np.percentile(np.concatenate(vert_all), 50)),
        "vert_err_p90_m": float(np.percentile(np.concatenate(vert_all), 90)),
        "vert_pos_nees_ens_mean": float(vnees_ens.mean()), "vert_pos_nees_dof": 1,
        "nees_dof": 6, "nees_ens_mean": float(ens.mean()),
        "nees_chi2_lo": nees_lo, "nees_chi2_hi": nees_hi, "nees_series": ens,
        "nis_mean": float(nis.mean()), "nis_dof": 3,
        "nis_chi2_lo": nis_lo, "nis_chi2_hi": nis_hi,
        "cold_start_settle_s": settle,
        "abl_full_p90_m": abl_full_p90, "abl_off_p90_m": abl_off_p90,
        "abl_degrade_ratio": abl_off_p90 / abl_full_p90,
        "n_mc": n_mc,
        # published beside n_mc so the cache's span can state the arm it was actually run
        # at instead of re-deriving it from NVMT_FAST
        "synth_dur_s": dur,
    }


def _real_track(imu_t, accel, gyro, fixes, frame_flip):
    """Run the tracker on a real IMU+GNSS record; `frame_flip` maps the sensor axes
    to the tracker's FRD (per _shared.md accel-sign convention)."""
    a = accel * frame_flip; w = gyro * frame_flip
    q0 = T.init_attitude_ned(a[0])
    return T.LooselyCoupledEKF(**REAL_CFG).run(
        imu_t, w, a, fixes, q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)


def compute_uliss():
    # SINGLE source of the ULISS real-route numbers (sim.tracker.evaluate_uliss_route);
    # the metrics figure (06_ot_figures) calls the exact same evaluator, so the benchmark
    # ladder and the metrics CDF agree to the digit.
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    r = T.evaluate_uliss_route(
        z["imu_t_s"], z["imu_accel_ms2"], z["imu_gyro_rads"],
        z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_pos_std_m"],
        z["gnss_vel_ned_ms"], z["gnss_vel_std_ms"],
        z["foot_t_s"], np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1))
    return {
        "u_pos_err_p50_m": r["p50"], "u_pos_err_p90_m": r["p90"], "u_pos_err_p99_m": r["p99"],
        "u_along_p50_m": r["along_p50"], "u_cross_p50_m": r["cross_p50"],
        "u_nis_mean": r["nis_mean"], "u_track_len_m": r["track_len_m"],
        "u_n_fixes": r["n_fixes"], "u_fix_rejected": r["fix_rejected"],
        # figure arrays (decimated) for fig:ot-benchmark
        "u_est_xy": r["est_xy"][::5], "u_truth_xy": r["truth_xy"][::5],
        "u_perr": r["perr"][::5], "u_t": r["foot_t"][::5],
        **_split_by_walking(z, r),
    }


def _split_by_walking(z, r):
    """The warm span holds three different situations; pooled percentiles hide that. Same
    samples, same errors and same alignment as `u_pos_err_*`, only partitioned in time."""
    ft, perr = r["foot_t"], r["perr"]
    w0, w1 = H.walk_interval_s(ft, np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1))
    masks = {"standing": r["warm"] & (ft < w0), "walking": (ft >= w0) & (ft <= w1),
             "after_walk": ft > w1}
    assert sum(int(m.sum()) for m in masks.values()) == int(r["warm"].sum())
    out = {"u_walk_start_s": w0, "u_walk_end_s": w1, "u_n_scored": int(r["warm"].sum()),
           # foot samples later than the last inertial sample are scored against the LAST
           # estimate held constant (np.interp); counted, so nobody has to rediscover it
           "u_n_scored_after_imu_end": int((ft > z["imu_t_s"][-1]).sum())}
    for name, m in masks.items():
        out[f"u_n_{name}"] = int(m.sum())
        for q in (50, 90, 99):
            out[f"u_{name}_pos_err_p{q}_m"] = float(np.percentile(perr[m], q))
    return out


def compute_comma():
    z = np.load(FIGDATA / "04_comma2k19_vehicle_seg_real.npz", allow_pickle=True)
    t = z["imu_t_s"]; acc = z["imu_accel_ms2"]; gyr = z["imu_gyro_rads"]
    glat, glon, galt, gtt = z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"], z["gnss_t_s"]
    # anchor NED at the first GNSS fix; pose ECEF pseudo-truth -> same NED frame
    lat0, lon0, h0 = float(glat[0]), float(glon[0]), float(galt[0])
    gned = T.geodetic_to_ned(glat, glon, galt, lat0, lon0, h0)
    fixes = [T.GpsFix(t=float(gtt[k]), pos_ned=gned[k], pos_std=np.array([5., 5., 8.]),
                      vel_ned=None, vel_std=None) for k in range(len(gtt))]
    a_ecef = T.geodetic_to_ecef(lat0, lon0, h0)
    Cne = T._ecef_to_ned_rotation(lat0, lon0)
    truth_ned = (z["pose_pos_ecef_m"] - a_ecef) @ Cne.T
    truth_t = z["pose_t_s"]
    res = _real_track(t, acc, gyr, fixes, np.array([1.0, 1.0, 1.0]))   # comma is FRD already
    est_at = np.stack([np.interp(truth_t, t, res.pos[:, i]) for i in range(3)], axis=1)
    # align out the constant offset between the pseudo-truth frame and our anchor
    tal = T.align_trajectory_2d(est_at[:, :2], truth_ned[:, :2])
    perr = np.linalg.norm(tal - truth_ned[:, :2], axis=1)
    warm = truth_t > CAR_WARM_S
    return {
        "car_pos_p50_m": float(np.percentile(perr[warm], 50)),
        "car_pos_p90_m": float(np.percentile(perr[warm], 90)),
        "car_n_fixes": len(fixes), "car_seg": str(z["segment_id"]),
    }


def _prov(d=None, suffix=""):
    # HEADLINE VALUES IN THE SIDECAR (Maestro ruling, 2026-08-26): the owner who
    # restates a printed number reads the ARTIFACT, not a message about it. These two
    # fill 06-outdoor-tracking.tex:1235, and they were npz-only -- which is how a stale
    # p90 (3.89 m, against 4.09 m from the code) stayed in the prose unnoticed.
    headline = {}
    if d is not None:
        for k in ("car_pos_p50_m", "car_pos_p90_m"):
            if k in d:
                headline[k] = float(np.asarray(d[k]))
    # MERGE into the existing sidecar: `refresh_diagnostics` records a `diagnostic_refresh`
    # block there, and rewriting the file wholesale would silently drop it (RW2-R7 rerun).
    path = FIGDATA / f"06_benchmark{suffix}.prov.json"
    old = IN_DIR_PROV(suffix)
    new = {
        "figure": "fig:ot-benchmark / tab (sec:ot-case-study)",
        "script": "book/code/06_tracker_benchmark.py",
        "cached_arrays": f"book/figures/data/06_benchmark{suffix}.npz",
        "gnss_fix_latency_note": COMMA_LATENCY_NOTE,
        "data_source": {
            "kind": "mixed",
            "synthetic": "sim.tracker.simulate_tracker_scenario (exact injected truth; NEES/NIS, "
                         "cold-start, ablation)",
            "uliss": "ULISS S1/TEST_01 (Fu 2023, Etalab-2.0) real pedestrian, independent "
                     "foot-mounted truth; PRIMARY accuracy anchor",
            "comma2k19": "comma2k19 (MIT) real car vs INS/GNSS/vision pseudo-truth (disclosed); "
                         "GSDC-2021 survey-grade car swaps in once its loader lands",
        },
        "headline_numbers": headline,
        "seed": SEED, "real_data_config": REAL_CFG, "git_commit": _git()}
    old.update(new)
    path.write_text(json.dumps(old, indent=2))


def IN_DIR_PROV(suffix):
    """The committed sidecar (read side, never redirected), or {} if absent."""
    src = HERE.parent / "figures" / "data" / f"06_benchmark{suffix}.prov.json"
    return json.loads(src.read_text()) if src.exists() else {}


def main():
    print(f"=== 06_tracker_benchmark (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""

    def _build():
        d = {**compute_synthetic(), **compute_uliss(), **compute_comma()}
        d["span"] = (
            f"THREE ANCHORS merged into one cache, one key prefix each, and NO key mixes "
            f"them. Read the prefix before comparing any two numbers here: the three arms "
            f"differ in data, in truth quality and in tracker config, so a cross-arm "
            f"comparison of magnitudes is not a like-for-like one. "
            f"(1) SYNTHETIC, unprefixed keys (`pos_err_*`, `along_/cross_/vert_*`, `nees_*`, "
            f"`nis_*`, `cold_start_settle_s`, `abl_*`): {int(d['n_mc'])} runs of "
            f"sim.tracker.simulate_tracker_scenario at {float(d['synth_dur_s']):.0f} s, "
            f"seeds {SEED}-{SEED + int(d['n_mc']) - 1}, EXACT INJECTED TRUTH at the "
            f"tracker's DEFAULT config, scored over the warm span. This is the only arm that "
            f"can carry a strict consistency test, and the chi-square bands "
            f"`nees_chi2_lo/hi` and `nis_chi2_lo/hi` are functions of the run count, so THE "
            f"BANDS MOVE WITH THE ARM: a FAST in-band verdict is not a FULL in-band verdict. "
            f"The `abl_*` pair is a same-seed conditioning ablation, not a second population. "
            f"(2) REAL PEDESTRIAN, `u_*` keys, the PRIMARY accuracy anchor: ULISS S1/TEST_01 "
            f"as cached in 06_uliss_track_real.npz, scored by "
            f"sim.tracker.evaluate_uliss_route against the INDEPENDENT foot-mounted "
            f"reference over {int(d['u_n_fixes'])} fixes. Percentiles are over the WARM span "
            f"(foot t > sim.tracker.ULISS_WARM_S = {T.ULISS_WARM_S:.0f} s) while `u_nis_mean` "
            f"is over ALL processed fixes -- the one key here on a different span. The warm "
            f"span is partitioned by the foot reference into standing ({int(d['u_n_standing'])} "
            f"samples, before u_walk_start_s = {float(d['u_walk_start_s']):.2f} s), walking "
            f"({int(d['u_n_walking'])}) and after the walk ({int(d['u_n_after_walk'])}, of which "
            f"{int(d['u_n_scored_after_imu_end'])} lie past the inertial record and are scored "
            f"against the last estimate held constant); `u_standing_*`, `u_walking_*` and "
            f"`u_after_walk_*` score them apart. The foot "
            f"reference is RIGIDLY ALIGNED TO THIS RUN'S OWN ESTIMATE, so a constant offset "
            f"and rotation between the foot frame and the NED anchor are removed before "
            f"scoring. The `u_est_xy`/`u_truth_xy`/`u_perr`/`u_t` figure arrays are decimated "
            f"1-in-5; the percentiles are not. This arm carries NO attitude truth, so no "
            f"heading error and no strict NEES exist on it. One track, one subject -- a "
            f"filter-level demonstration, never a population claim. "
            f"(3) REAL CAR, `car_*` keys, secondary: one comma2k19 segment "
            f"({str(d['car_seg'])}) from 04_comma2k19_vehicle_seg_real.npz over "
            f"{int(d['car_n_fixes'])} fixes, scored against comma's own INS/GNSS/vision pose "
            f"as PSEUDO-TRUTH -- derived from the same satellite signal being fused, so it "
            f"is a cross-modality accuracy check and NOT an independent reference; it may "
            f"not carry a consistency claim. Warm span is truth t > {CAR_WARM_S:.0f} s. "
            f"Arms (2) and (3) "
            f"both run REAL_CFG (looser gate, higher process noise) rather than the "
            f"synthetic default, which is why their magnitudes are not comparable with (1). "
            f"ARM: this is the {'FAST/smoke' if FAST else 'FULL'} arm. Arms (2) and (3) are "
            f"identical in both -- neither real record shrinks under NVMT_FAST -- so ONLY "
            f"the synthetic keys distinguish 06_benchmark from 06_benchmark_fast."
        )
        d["source_kind"] = "mixed"
        d["gnss_fix_latency_note"] = COMMA_LATENCY_NOTE     # car arm fix times (RW2-R7)
        return d

    d = cache.cache("06_benchmark" + suffix, _build)

    def g(k):
        return float(np.asarray(d[k]))
    print("\n-- SYNTHETIC (exact truth) --")
    print(f"  pos err: P50 {g('pos_err_p50_m'):.2f}  P90 {g('pos_err_p90_m'):.2f}  P99 {g('pos_err_p99_m'):.2f} m")
    print(f"  along {g('along_track_p50_m'):.2f}  cross {g('cross_track_p50_m'):.2f} m (P50);  "
          f"vert P50 {g('vert_err_p50_m'):.2f} / P90 {g('vert_err_p90_m'):.2f} m "
          f"(vertical NEES {g('vert_pos_nees_ens_mean'):.2f}, dof 1)")
    print(f"  NEES(6) ens-mean {g('nees_ens_mean'):.2f}  band [{g('nees_chi2_lo'):.2f},{g('nees_chi2_hi'):.2f}]  "
          f"-> {'time-average in nominal pointwise band (descriptive)' if g('nees_chi2_lo')<=g('nees_ens_mean')<=g('nees_chi2_hi') else 'time-average outside nominal pointwise band'}")
    print(f"  NIS(3) mean {g('nis_mean'):.2f}  band [{g('nis_chi2_lo'):.2f},{g('nis_chi2_hi'):.2f}]")
    print(f"  cold-start settle {g('cold_start_settle_s'):.1f} s (120 deg wrong heading + 14 m offset)")
    print(f"  ablation (conditioning off): P90 {g('abl_off_p90_m'):.2f} vs {g('abl_full_p90_m'):.2f} m "
          f"-> {g('abl_degrade_ratio'):.1f}x worse")
    print("\n-- ULISS pedestrian (real, PRIMARY; vs independent foot truth) --")
    print(f"  pos err: P50 {g('u_pos_err_p50_m'):.2f}  P90 {g('u_pos_err_p90_m'):.2f}  P99 {g('u_pos_err_p99_m'):.2f} m")
    for s in ("standing", "walking", "after_walk"):
        print(f"    {s:>10}: P50 {g(f'u_{s}_pos_err_p50_m'):.2f}  P90 {g(f'u_{s}_pos_err_p90_m'):.2f}  "
              f"P99 {g(f'u_{s}_pos_err_p99_m'):.2f} m  (n = {int(g(f'u_n_{s}'))})")
    print(f"  along {g('u_along_p50_m'):.2f}  cross {g('u_cross_p50_m'):.2f} m (P50)  track len {g('u_track_len_m'):.0f} m")
    print(f"  NIS {g('u_nis_mean'):.2f}  fixes {int(g('u_n_fixes'))} (rejected {int(g('u_fix_rejected'))})  walk {g('u_track_len_m'):.1f} m")
    print("\n-- comma2k19 car (real, secondary; vs INS/GNSS/vision pseudo-truth) --")
    print(f"  pos err: P50 {g('car_pos_p50_m'):.2f}  P90 {g('car_pos_p90_m'):.2f} m  ({int(g('car_n_fixes'))} fixes)")

    _prov(d, suffix)
    print(f"\nCached book/figures/data/06_benchmark{suffix}.npz")
    print("\nDone.")


def refresh_diagnostics():
    """Recompute the six-state diagnostic only; preserve every other experiment."""
    name = "06_benchmark" + ("_fast" if FAST else "")
    source = HERE.parent/'figures/data'/f'{name}.npz'
    baseline_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    old = np.load(source,allow_pickle=True)
    data = {k:old[k] for k in old.files}
    assert int(data['n_mc']) == (5 if FAST else 25)
    assert float(data['synth_dur_s']) == (60. if FAST else 90.)
    data.update(compute_synthetic(diagnostics_only=True))
    data['span'] = str(data['span']).split(' Diagnostic refresh:')[0] + (
        ' Diagnostic refresh: six-state NEES now uses the full position-velocity marginal at the scored state epoch; unchanged accuracy, scalar vertical NEES, NIS, cold-start/ablation and real-data arms are retained from the existing cache.')
    cache.require_span(name,data)
    FIGDATA.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(FIGDATA/f'{name}.npz',**data)
    previous = json.loads(source.with_suffix('.prov.json').read_text()) if source.with_suffix('.prov.json').exists() else {}
    previous['diagnostic_refresh'] = {
        'date':'2026-09-12','script':'book/code/06_tracker_benchmark.py --diagnostics-only',
        'baseline_cache_sha256':baseline_hash,
        'definition':data['nees_definition'],'span':data['span'],
        'seeds':list(range(SEED,SEED+int(data['n_mc']))),
        'working_tree_sources':{str(p.relative_to(HERE.parents[1])):hashlib.sha256(p.read_bytes()).hexdigest()
             for p in [Path(__file__),HERE/'sim/tracker.py',HERE/'sim/metrics.py']},
        'headline_numbers':{k:np.asarray(v).item() for k,v in data.items() if k.startswith('nees_') and np.asarray(v).shape==()},
    }
    previous['cached_arrays']=f'book/figures/data/{name}.npz'
    (FIGDATA/f'{name}.prov.json').write_text(json.dumps(previous,indent=2)+'\n')
    print(name,json.dumps(previous['diagnostic_refresh']['headline_numbers']))

if __name__ == "__main__":
    refresh_diagnostics() if "--diagnostics-only" in sys.argv else main()
