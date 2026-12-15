#!/usr/bin/env python3
"""Ch6 barometer row, "fifteen plus one": the loosely-coupled tracker with and without a
barometric height row. Produces book/figures/data/06_baro[_fast].npz + .prov.json for
fig:ot-baro (Maestro ruling, review wave 2, 2026-09-22).

THE FILTERS
  nobaro  the unmodified 15-state filter (sim.tracker.LooselyCoupledEKF), bit-identical to
          the benchmark: this script ASSERTS its scores reproduce five committed
          06_benchmark scalars exactly.
  baro    sim.baro.BaroAidedEKF: the same filter plus z = h + b_p + v, h = -p_D, and a 16th
          random-walk state b_p (pressure-datum offset, height metres). H row: MINUS ONE on
          the Down-position error, PLUS ONE on b_p (NED, Down positive).

TWO ARMS, NEVER MIXED; every key carries its arm prefix
  synth_*  SCORED. Sable's synthetic barometer (sim.baro_scenario.simulate_baro_on_tracker_truth: real-BMP280
           white noise 4.71 Pa and 1 Pa quantum, -30 Pa/h weather trend, 0.5 Pa/sqrt(s) datum
           walk, two illustrative door/HVAC-style transients) on the benchmark scenario
           simulate_tracker_scenario(seed 20260714...). Called once per seed; at seed 20260714
           asserted bit-identical to her published 06_baro_synthetic[_fast].npz. The filter
           models the datum as a random walk ONLY: trend and transients are unmodelled.
             synth_*          no outage, the 25 benchmark runs (regression anchor)
             synth_outage_*   the same runs with a GNSS OUTAGE of OUTAGE_S seconds starting
                              2 s before the +12 Pa transient, scored inside the outage
             synth_long_*     the same seeds at 300 s (supplementary population)
  real_*   UNSCORED vertically. ULISS S1/TEST_01, Sable's real BMP280 channel
           (06_baro_real.npz), tracker at REAL_CFG plus a 1-dof baro gate. The foot reference
           is 2-D, so vertical keys are track, offset, consistency and GNSS-vs-estimate
           DISAGREEMENT, never error; horizontal is scored against the foot reference.

Run:  python3 book/code/06_baro.py   [NVMT_FAST=1]
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache                                          # noqa: E402
from sim import tracker as T                                   # noqa: E402
from sim import baro as B                                      # noqa: E402
from sim import baro_scenario as BS                            # noqa: E402

FIGDATA = Path(os.environ.get("NVMT_DATA_DIR") or HERE.parent / "figures" / "data")
IN_DIR = HERE.parent / "figures" / "data"                     # committed origins (read only)
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260714                                                # == 06_tracker_benchmark.SEED
N_MC = 5 if FAST else 25                                       # == 06_tracker_benchmark
DUR_S = 60.0 if FAST else 90.0                                 # == 06_tracker_benchmark
WARM_S = 15.0                                                  # == 06_tracker_benchmark warm mask
DECIM = 10                                                     # 100 Hz -> 10 Hz series (real: 50 -> 5 Hz)
SUFFIX = "_fast" if FAST else ""
NAME = f"06_baro{SUFFIX}"
LONG_DUR_S = 300.0                                             # steady-state supplementary arm
OUTAGE_S = 16.0                                                # GNSS outage length
OUTAGE_LEAD_S = 2.0                                            # outage opens this long before the transient
TRANSIENT_FRAC = 0.40                                          # Sable's first (+12 Pa) transient start


def outage_window(dur_s):
    """FULL (90 s): 34-50 s; FAST (60 s): 22-38 s. Contains the +12 Pa transient (Sable)."""
    t0 = TRANSIENT_FRAC * dur_s - OUTAGE_LEAD_S
    return (t0, t0 + OUTAGE_S)


def _inputs():
    return [REAL_BARO, SYNTH_BARO, IN_DIR / "06_uliss_track_real.npz",
            IN_DIR / ("06_benchmark" + SUFFIX + ".npz")]


# ---- barometer data: Sable's generator and caches (simulation-expert owns them) -----
REAL_BARO = IN_DIR / "06_baro_real.npz"                        # Sable's real-sensor cache
SYNTH_BARO = IN_DIR / f"06_baro_synthetic{SUFFIX}.npz"         # Sable's synthetic cache (one run)
# real-data barometer config (tuning choices, stated): datum random walk equal to the
# synthetic generator's (0.5 Pa/sqrt(s)), and the standard 1-dof outlier gate at
# chi2(1, 0.999). NOT a transient filter: the ~6 m barometric rise between ~240 s and
# ~290 s is SUSTAINED (a level change on the walk), passes the gate, and is kept. What
# the gate rejects is scattered single samples (u_baro_rejected_t_s).
U_BARO_RW_PA_PER_SQRT_S = 0.5
U_BARO_GATE_CHI2 = 10.83


def _real_sensor():
    if not REAL_BARO.exists():
        raise SystemExit("06_baro: needs book/figures/data/06_baro_real.npz (Sable, 06_baro_data.py)")
    return np.load(REAL_BARO, allow_pickle=True)


def synth_baro(seed, dur_s):
    """Sable's ONE synthetic barometer (`sim.baro_scenario.simulate_baro_on_tracker_truth`,
    explicit arguments; baro stream = seed + 1000) at the book's noise level, the real
    BMP280's measured white noise. `compute` asserts it reproduces her published
    06_baro_synthetic[_fast].npz bit-exact at the benchmark seed before using anything."""
    sigma = float(_real_sensor()["pressure_white_noise_rms_pa"])
    return BS.simulate_baro_on_tracker_truth(int(seed), float(dur_s), sigma)


def _hyps_slope_m_per_pa(bd, press_pa):
    """|dh/dp| of the hypsometric conversion Sable's caches use: (R_d T / g0) / p."""
    return float(bd["R_d_J_per_kgK"]) * float(bd["T_ref_K"]) / (float(bd["g0_ms2"]) * float(press_pa))


SOURCES = ["06_baro.py", "06_baro_data.py", "sim/baro_scenario.py", "sim/baro.py", "sim/tracker.py"]


def _git():
    """(HEAD commit, tree_dirty). Dirty = any emitter source or input cache differs from
    HEAD, in which case the commit alone does NOT identify the code that produced the
    emission and `source_sha256` is the authority (Kalman, 2026-09-22)."""
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
        paths = [str(HERE / s) for s in SOURCES] + [str(p) for p in _inputs()]
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--", *paths],
                                             cwd=str(HERE), text=True).strip())
        return head, dirty
    except Exception:
        return "unknown", True


def run_pair(seed, dur_s=DUR_S, gap=None):
    t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=dur_s, seed=seed, gps_gap=gap)
    q0 = T.init_attitude_ned(acc[0])
    kw = dict(q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    r0 = T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw)    # the untouched default
    bd = synth_baro(seed, dur_s)
    assert np.array_equal(bd["h_true_m"], -tr["pos"][::int(bd["baro_decimation"]), 2])
    slope = _hyps_slope_m_per_pa(bd, np.median(bd["pressure_pa"]))
    sig_m = float(bd["baro_noise_sigma_pa"]) * slope
    meas = B.BaroMeasurements(t=bd["t_s"], h_m=bd["baro_height_rel_m"],
                              sigma_m=np.full(len(bd["t_s"]), sig_m))
    # b_p initialised from the first barometer height minus the first GNSS height; its
    # variance is the sum of the two measurements' variances
    k0 = int(np.searchsorted(meas.t, fixes[0].t))
    bp0 = float(meas.h_m[k0] - (-fixes[0].pos_ned[2]))
    ekf = B.BaroAidedEKF(baro_bias_rw_m=float(bd["baro_rw_pa_per_sqrt_s"]) * slope,
                         P0_baro_bias=float(fixes[0].pos_std[2] ** 2 + sig_m ** 2))
    r1 = ekf.run(t, gyr, acc, fixes, **kw, baro=meas, bp0=bp0)
    return t, tr, r0, r1, bd, slope, fixes


def _score(n_mc, dur_s, keep_series, gap=None):
    """Seed-paired scoring of both filters over `n_mc` runs. Without `gap`: warm span
    t > WARM_S (the benchmark's). With `gap`: ONLY samples inside the outage window."""
    vert = {"nobaro": [], "baro": []}; hor = {"nobaro": [], "baro": []}
    vn = {"nobaro": [], "baro": []}; runm = {"nobaro": [], "baro": []}; end = {"nobaro": [], "baro": []}
    runh = {"nobaro": [], "baro": []}
    series = None
    for s in range(n_mc):
        t, tr, r0, r1, bd, slope, fixes = run_pair(SEED + s, dur_s, gap)
        mask = (t > WARM_S) if gap is None else ((t >= gap[0]) & (t <= gap[1]))
        for arm, r in (("nobaro", r0), ("baro", r1)):
            e = (r.pos[:, 2] - tr["pos"][:, 2])[mask]
            vert[arm].append(np.abs(e)); runm[arm].append(np.abs(e).mean())   # benchmark's definition
            vn[arm].append(e ** 2 / r.P_diag[mask][:, 2])
            hor[arm].append(np.linalg.norm((r.pos - tr["pos"])[:, :2], axis=1)[mask])
            runh[arm].append(hor[arm][-1].mean())
            end[arm].append(abs(e[-1]))
        if keep_series and s == 0:
            sl = slice(None, None, DECIM)
            b_true_imu = np.interp(t, bd["t_s"], bd["b_h_true_m"])
            series = {
                "t_s": t[sl], "h_ref_m": -tr["pos"][sl, 2],
                "h_est_nobaro_m": -r0.pos[sl, 2], "h_est_baro_m": -r1.pos[sl, 2],
                "vert_err_nobaro_m": (-r0.pos[:, 2] + tr["pos"][:, 2])[sl],
                "vert_err_baro_m": (-r1.pos[:, 2] + tr["pos"][:, 2])[sl],
                "b_p_est_m": r1.b_p[sl], "b_p_true_m": b_true_imu[sl],
                "sigma_h_nobaro_m": np.sqrt(r0.P_diag[sl, 2]),
                "sigma_h_baro_m": np.sqrt(r1.P_diag[sl, 2]),
                "sigma_bp_m": np.sqrt(r1.P_diag[sl, B.I_BP]),
                "baro_t_s": bd["t_s"], "baro_h_m": bd["baro_height_rel_m"],
                "gnss_fix_t_s": np.array([f.t for f in fixes]),
                "baro_nis_mean": float(np.mean(r1.baro_innov_m**2 / r1.baro_S_m2)),
                "baro_n_rejected": int(r1.baro_rejected.sum()),
                "b_p_err_final_m": float(r1.b_p[-1] - b_true_imu[-1]),
            }
            wm = mask[sl]
            series["sigma_h_nobaro_median_m"] = float(np.median(series["sigma_h_nobaro_m"][wm]))
            series["sigma_h_baro_median_m"] = float(np.median(series["sigma_h_baro_m"][wm]))
            if gap is None:
                series.update({
                    "gnss_vert_std_m": float(fixes[0].pos_std[2]),
                    "baro_sigma_m": float(bd["baro_noise_sigma_pa"]) * slope,
                    "baro_noise_sigma_pa": float(bd["baro_noise_sigma_pa"]),
                    "baro_rw_pa_per_sqrt_s": float(bd["baro_rw_pa_per_sqrt_s"]),
                    "baro_rw_m_per_sqrt_s": float(bd["baro_rw_pa_per_sqrt_s"]) * slope,
                    "weather_trend_pa_per_h": float(bd["weather_trend_pa_per_h"]),
                    "transients_start_frac_amp_pa_hold_s_tau_s": bd["transients_start_frac_amp_pa_hold_s_tau_s"],
                    "baro_fs_hz": float(bd["fs_hz"])})
    out = dict(series) if series else {}
    for arm in ("nobaro", "baro"):
        v = np.concatenate(vert[arm]); h = np.concatenate(hor[arm])
        m = min(len(a) for a in vn[arm])
        out[f"vert_p50_{arm}_m"] = float(np.percentile(v, 50))
        out[f"vert_p90_{arm}_m"] = float(np.percentile(v, 90))
        out[f"vert_max_{arm}_m"] = float(v.max())
        out[f"horiz_p50_{arm}_m"] = float(np.percentile(h, 50))
        out[f"horiz_p90_{arm}_m"] = float(np.percentile(h, 90))
        # benchmark's `vert_pos_nees_ens_mean` construction: per-epoch mean over runs, then time mean
        out[f"vert_nees_{arm}_ens_mean"] = float(np.stack([a[:m] for a in vn[arm]]).mean(0).mean())
        out[f"run_mean_abs_vert_{arm}_m"] = np.array(runm[arm])
        out[f"run_mean_horiz_{arm}_m"] = np.array(runh[arm])
        if gap is not None:
            out[f"vert_at_end_p50_{arm}_m"] = float(np.median(end[arm]))
    out["n_runs_baro_better"] = int(np.sum(out["run_mean_abs_vert_baro_m"] < out["run_mean_abs_vert_nobaro_m"]))
    out["n_runs_baro_horiz_worse"] = int(np.sum(out["run_mean_horiz_baro_m"] > out["run_mean_horiz_nobaro_m"]))
    dh = out["run_mean_horiz_baro_m"] - out["run_mean_horiz_nobaro_m"]
    out["mean_run_horiz_diff_m"] = float(np.mean(dh))
    out["median_run_horiz_diff_m"] = float(np.median(dh))
    out["max_run_horiz_diff_m"] = float(np.max(dh))
    return out, series


def compute_real():
    """ULISS S1/TEST_01 with and without the real barometer (`real_*` keys)."""
    z = np.load(IN_DIR / "06_uliss_track_real.npz", allow_pickle=True)
    rb = _real_sensor()
    foot_xy = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    rc = T.run_route_cache(IN_DIR / "06_uliss_track_real.npz")      # the benchmark's own run path
    t, fixes, r0 = rc["t"], rc["fixes"], rc["res"]
    sig_m = float(rb["height_white_noise_rms_m"])
    meas = B.BaroMeasurements(t=np.asarray(rb["t_s"], float), h_m=np.asarray(rb["baro_height_rel_m"], float),
                              sigma_m=np.full(len(rb["t_s"]), sig_m))
    slope = _hyps_slope_m_per_pa(rb, np.median(rb["pressure_pa"]))
    k0 = int(np.searchsorted(meas.t, fixes[0].t))
    bp0 = float(meas.h_m[k0] - (-fixes[0].pos_ned[2]))
    ekf = B.BaroAidedEKF(**T.ULISS_REAL_CFG, baro_bias_rw_m=U_BARO_RW_PA_PER_SQRT_S * slope,
                         P0_baro_bias=float(fixes[0].pos_std[2] ** 2 + sig_m ** 2),
                         baro_gate_chi2=U_BARO_GATE_CHI2)
    r1 = ekf.run(t, rc["gyro"], rc["accel"], fixes, q0=T.init_attitude_ned(rc["accel"][0]),
                 p0=fixes[0].pos_ned, v0=fixes[0].vel_ned, baro=meas, bp0=bp0)
    s0 = B.score_uliss_horizontal(r0, t, z["foot_t_s"], foot_xy)
    s1 = B.score_uliss_horizontal(r1, t, z["foot_t_s"], foot_xy)
    ft = np.array([f.t for f in fixes]); gh = -np.array([f.pos_ned[2] for f in fixes])
    warm_f = ft > T.ULISS_WARM_S; warm = t > T.ULISS_WARM_S
    d = {}
    for arm, r, sc in (("nobaro", r0, s0), ("baro", r1, s1)):
        h = -r.pos[:, 2]
        d[f"real_horiz_p50_{arm}_m"] = sc["p50"]; d[f"real_horiz_p90_{arm}_m"] = sc["p90"]
        d[f"real_gnss_minus_est_h_std_{arm}_m"] = float(np.std((gh - np.interp(ft, t, h))[warm_f]))
        # 1 s height increments on the warm span: how much the vertical track jitters
        t1 = np.arange(t[warm][0], t[-1], 1.0)
        d[f"real_h_1s_step_rms_{arm}_m"] = float(np.sqrt(np.mean(np.diff(np.interp(t1, t, h)) ** 2)))
        d[f"real_sigma_h_warm_median_{arm}_m"] = float(np.median(np.sqrt(r.P_diag[warm, 2])))
    nis = r1.baro_innov_m ** 2 / r1.baro_S_m2
    sl = slice(None, None, DECIM)
    d.update({
        "real_baro_t_s": np.asarray(rb["t_s"], float)[sl],
        "real_baro_h_m": np.asarray(rb["baro_height_rel_m"], float)[sl],
        "real_t_s": t[sl], "real_h_est_nobaro_m": -r0.pos[sl, 2], "real_h_est_baro_m": -r1.pos[sl, 2],
        "real_b_p_est_m": r1.b_p[sl], "real_sigma_h_nobaro_m": np.sqrt(r0.P_diag[sl, 2]),
        "real_sigma_h_baro_m": np.sqrt(r1.P_diag[sl, 2]), "real_gnss_t_s": ft, "real_gnss_h_m": gh,
        "real_baro_nis_mean": float(nis[~r1.baro_rejected].mean()),
        "real_baro_nis_mean_all": float(nis.mean()),
        "real_baro_n": int(len(r1.baro_t)), "real_baro_n_rejected": int(r1.baro_rejected.sum()),
        "real_baro_rejected_t_s": r1.baro_t[r1.baro_rejected],
        "real_b_p_drift_m": float(r1.b_p[-1] - r1.b_p[np.argmax(t >= fixes[0].t)]),
        "real_baro_noise_sigma_m": sig_m, "real_baro_noise_sigma_pa": float(rb["pressure_white_noise_rms_pa"]),
        "real_baro_rw_m_per_sqrt_s": float(U_BARO_RW_PA_PER_SQRT_S * slope),
        "real_baro_gate_chi2": U_BARO_GATE_CHI2, "real_record": str(rb["record"]),
        "real_data_source": "real: ULISS S1/TEST_01 BMP280 (Fu 2023, Etalab-2.0) via 06_baro_real.npz",
    })
    return d


# ---- outage error budget + falsification variants (Maestro, RW2, non-blocking) ----------
_ALL = set(range(B.N_STATE))


def _allow(idx):
    m = np.zeros(B.N_STATE, bool); m[sorted(idx)] = True
    return m


# name -> (gain mask for BAROMETER updates only, what it tests). None = ordinary update.
BUDGET_VARIANTS = {
    "baro": (None, "the ordinary 15+1 filter"),
    "vonly": (_allow({2, 5, B.I_BP}), "baro may correct only p_D, v_D and b_p"),
    "nohoriz": (_allow(_ALL - {0, 1, 3, 4}), "baro gain to horizontal position/velocity zeroed"),
    "noba": (_allow(_ALL - {12, 13, 14}), "baro may not correct b_a (b_a frozen by the baro row)"),
    "noatt": (_allow(_ALL - {6, 7, 8}), "baro may not correct attitude"),
}
BUDGET_STATES = ["horiz", "pos_n", "pos_e", "vel_h", "vel_d", "tilt_deg", "heading_deg", "bg_norm",
                 "ba_xy", "ba_z", "entry_horiz", "entry_vel_h", "entry_tilt_deg", "entry_heading_deg",
                 "entry_ba_xy"]


def _att_err_deg(r, tr, idx):
    """(tilt, heading) error in degrees: small-angle vector of R_est R_true^T in NED."""
    from sim.attitude import rotmat
    out = np.zeros((len(idx), 2))
    for j, i in enumerate(idx):
        dR = rotmat(r.quat[i]) @ rotmat(tr["quat"][i]).T
        th = 0.5 * np.array([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]])
        out[j] = [np.degrees(np.hypot(th[0], th[1])), np.degrees(abs(th[2]))]
    return out


def _budget_row(r, tr, m, i0):
    idx = np.where(m)[0]; a = _att_err_deg(r, tr, idx[::5]); e0 = _att_err_deg(r, tr, [i0])[0]
    dp = r.pos - tr["pos"]; dv = r.vel - tr["vel"]
    v = dict(horiz=np.linalg.norm(dp[m, :2], axis=1).mean(), pos_n=abs(dp[m, 0]).mean(),
             pos_e=abs(dp[m, 1]).mean(), vel_h=np.linalg.norm(dv[m, :2], axis=1).mean(),
             vel_d=abs(dv[m, 2]).mean(), tilt_deg=a[:, 0].mean(), heading_deg=a[:, 1].mean(),
             bg_norm=np.linalg.norm(r.bias_g[m] - tr["bias_g"], axis=1).mean(),
             ba_xy=np.linalg.norm(r.bias_a[m][:, :2] - tr["bias_a"][:2], axis=1).mean(),
             ba_z=abs(r.bias_a[m][:, 2] - tr["bias_a"][2]).mean(),
             entry_horiz=np.linalg.norm(dp[i0, :2]), entry_vel_h=np.linalg.norm(dv[i0, :2]),
             entry_tilt_deg=e0[0], entry_heading_deg=e0[1],
             entry_ba_xy=np.linalg.norm(r.bias_a[i0, :2] - tr["bias_a"][:2]))
    return np.array([v[k] for k in BUDGET_STATES])


def outage_budget(n_mc, dur_s, gap):
    from scipy.stats import binomtest
    rows = {k: [] for k in ["nobaro", *BUDGET_VARIANTS]}
    for s in range(n_mc):
        seed = SEED + s
        t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=dur_s, seed=seed, gps_gap=gap)
        kw = dict(q0=T.init_attitude_ned(acc[0]), p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
        bd = synth_baro(seed, dur_s)
        slope = _hyps_slope_m_per_pa(bd, np.median(bd["pressure_pa"]))
        sig_m = float(bd["baro_noise_sigma_pa"]) * slope
        meas = B.BaroMeasurements(t=bd["t_s"], h_m=bd["baro_height_rel_m"], sigma_m=np.full(len(bd["t_s"]), sig_m))
        k0 = int(np.searchsorted(meas.t, fixes[0].t)); bp0 = float(meas.h_m[k0] - (-fixes[0].pos_ned[2]))
        m = (t >= gap[0]) & (t <= gap[1]); i0 = int(np.argmax(m))
        rows["nobaro"].append(_budget_row(T.LooselyCoupledEKF().run(t, gyr, acc, fixes, **kw), tr, m, i0))
        for name, (mask, _) in BUDGET_VARIANTS.items():
            ekf = B.BaroAidedEKF(baro_bias_rw_m=float(bd["baro_rw_pa_per_sqrt_s"]) * slope,
                                 P0_baro_bias=float(fixes[0].pos_std[2] ** 2 + sig_m ** 2), baro_gain_mask=mask)
            rows[name].append(_budget_row(ekf.run(t, gyr, acc, fixes, **kw, baro=meas, bp0=bp0), tr, m, i0))
    b0 = np.array(rows["nobaro"])
    out = {"synth_outage_budget_states": np.array(BUDGET_STATES),
           "synth_outage_budget_variants": np.array(list(BUDGET_VARIANTS)),
           "synth_outage_budget_variant_meaning": np.array([v[1] for v in BUDGET_VARIANTS.values()]),
           "synth_outage_budget_nobaro_median": np.median(b0, axis=0),
           "synth_outage_budget_nobaro_runs": b0}
    rng = np.random.default_rng(SEED)
    for name in BUDGET_VARIANTS:
        b = np.array(rows[name]); diff = b - b0
        out[f"synth_outage_budget_{name}_median_diff"] = np.median(diff, axis=0)
        out[f"synth_outage_budget_{name}_n_worse"] = np.sum(diff > 0, axis=0).astype(int)
        hd = diff[:, 0]
        out[f"synth_outage_budget_{name}_horiz_sign_p"] = float(binomtest(int(np.sum(hd > 0)), len(hd)).pvalue)
        boot = np.median(hd[rng.integers(0, len(hd), (4000, len(hd)))], axis=1)
        out[f"synth_outage_budget_{name}_horiz_median_ci95_m"] = np.percentile(boot, [2.5, 97.5])
    return out


def compute():
    # ONE generator: Sable's function, re-called at her own seed and duration, must
    # reproduce her committed cache bit-exact before its population is trusted
    pub = np.load(SYNTH_BARO, allow_pickle=True); mine = synth_baro(SEED, DUR_S)
    for k in ("t_s", "pressure_pa", "baro_height_rel_m", "h_true_m", "b_h_true_m"):
        assert np.array_equal(pub[k], mine[k]), f"synth_baro no longer reproduces {SYNTH_BARO.name}:{k}"
    gap = outage_window(DUR_S)
    d = {}
    sc, _ = _score(N_MC, DUR_S, keep_series=True)
    d.update({f"synth_{k}": v for k, v in sc.items()})
    oc, _ = _score(N_MC, DUR_S, keep_series=True, gap=gap)
    d.update({f"synth_outage_{k}": v for k, v in oc.items()})
    # Maestro's ruled figure-facing names (RW2-R4 add-on). Same objects as synth_outage_*,
    # so the two names cannot diverge; definitions says so.
    d.update({"outage_t0_s": float(gap[0]), "outage_t1_s": float(gap[1]),
              "outage_t_s": oc["t_s"],
              "outage_vert_err_nobaro_m": oc["vert_err_nobaro_m"], "outage_vert_err_baro_m": oc["vert_err_baro_m"],
              "outage_n_better_of_25": oc["n_runs_baro_better"]})
    for arm in ("nobaro", "baro"):
        for st in ("p50", "p90", "max"):
            d[f"outage_vert_{st}_{arm}_m"] = oc[f"vert_{st}_{arm}_m"]
        d[f"outage_horiz_p50_{arm}_m"] = oc[f"horiz_p50_{arm}_m"]
    d.update(outage_budget(N_MC, DUR_S, gap))
    hz = {v: float(d[f"synth_outage_budget_{v}_median_diff"][0]) for v in BUDGET_VARIANTS}
    blocked = ("vonly", "nohoriz", "noba")
    persists = all(hz[v] > 0 for v in blocked)
    ci = d["synth_outage_budget_baro_horiz_median_ci95_m"]
    d["synth_outage_budget_verdict"] = (
        f"HYPOTHESIS (barometer update re-weights tilt/b_a through the shared covariance and corrects "
        f"horizontal velocity the wrong way): "
        f"{'FALSIFIED' if persists else 'NOT falsified'} on this population. The paired median horizontal "
        f"penalty with the ordinary filter is {hz['baro']:+.3f} m (sign-test p "
        f"{float(d['synth_outage_budget_baro_horiz_sign_p']):.2f}, bootstrap 95% CI "
        f"[{d['synth_outage_budget_baro_horiz_median_ci95_m'][0]:+.2f}, "
        f"{d['synth_outage_budget_baro_horiz_median_ci95_m'][1]:+.2f}] m); with the barometer barred from "
        f"horizontal position/velocity it is {hz['nohoriz']:+.3f} m, from b_a {hz['noba']:+.3f} m, and "
        f"restricted to p_D/v_D/b_p {hz['vonly']:+.3f} m"
        f"{', so the penalty does not need that pathway' if persists else ''}. "
        + (f"MORE IMPORTANT: the ordinary-filter horizontal penalty is itself NOT distinguishable from zero "
           f"(its 95% interval contains 0), so no horizontal effect of the barometer inside the outage is "
           f"established. " if ci[0] <= 0.0 <= ci[1] else "")
        + f"{len(BUDGET_VARIANTS)} variants were tested, so a single p below 0.05 among them is expected "
          f"by chance about one time in four. Horizontal drift inside the gap tracks a heading error of "
          f"about {float(d['synth_outage_budget_nobaro_median'][BUDGET_STATES.index('heading_deg')]):.0f} deg "
          f"(median, no barometer) that both arms share, and the arms enter the gap in the same state "
          f"(entry_* differences near zero). No mechanism is confirmed.")
    lg, _ = _score(N_MC, LONG_DUR_S, keep_series=False)
    d.update({f"synth_long_{k}": v for k, v in lg.items()})
    d.update({"synth_outage_window_s": np.array(gap), "synth_long_dur_s": LONG_DUR_S,
              "synth_n_mc": N_MC, "synth_dur_s": DUR_S, "synth_warm_s": WARM_S,
              "synth_seeds": np.arange(SEED, SEED + N_MC),
              "synth_data_source": (
                  "disclosed-synthetic barometer: Sable's sim.baro_scenario.simulate_baro_on_tracker_truth (white noise "
                  "+ 1 Pa quantum from the REAL ULISS BMP280, -30 Pa/h weather trend, datum random walk, "
                  "two illustrative door/HVAC-style transients), one call per seed; seed 20260714 "
                  f"asserted bit-identical to {SYNTH_BARO.name}")})
    d.update(compute_real())

    # ---- REGRESSION GATE: the no-baro filter IS the committed benchmark ----
    bench = np.load(IN_DIR / ("06_benchmark" + SUFFIX + ".npz"), allow_pickle=True)
    pairs = (("synth_vert_p50_nobaro_m", "vert_err_p50_m"), ("synth_vert_p90_nobaro_m", "vert_err_p90_m"),
             ("synth_vert_nees_nobaro_ens_mean", "vert_pos_nees_ens_mean"),
             ("real_horiz_p50_nobaro_m", "u_pos_err_p50_m"), ("real_horiz_p90_nobaro_m", "u_pos_err_p90_m"))
    for mine_k, theirs in pairs:
        assert d[mine_k] == float(bench[theirs]), (mine_k, d[mine_k], float(bench[theirs]))
    d["regression_vs_06_benchmark"] = "; ".join(f"{a} == 06_benchmark.{b}" for a, b in pairs) + \
        " (bit-exact, asserted at emission)"
    d["synth_outage_budget_definitions"] = (
        "Per-state error budget over the SAME seeds and GNSS gap as synth_outage_*. For each run, each "
        "state's error is averaged over the samples inside the gap (entry_* = the value at the first "
        "in-gap sample): horiz = |NE position error|, pos_n/pos_e = |N|,|E| error, vel_h = |NE velocity "
        "error|, vel_d = |D velocity error|, tilt_deg/heading_deg = small-angle split of R_est R_true^T "
        "in NED (every 5th sample), bg_norm = |b_g error|, ba_xy/ba_z = body-frame b_a error. Rows of "
        "synth_outage_budget_nobaro_runs are runs, columns follow synth_outage_budget_states. For each "
        "variant in synth_outage_budget_variants (meaning in _variant_meaning): _median_diff = median "
        "over runs of (variant - nobaro), paired; _n_worse = runs where the variant's error is larger; "
        "_horiz_sign_p = two-sided binomial sign test on the horizontal paired differences; "
        "_horiz_median_ci95_m = bootstrap (4000 resamples of runs, seed 20260714) 95% interval of the "
        "horizontal median difference. Variants differ from 'baro' ONLY in which states a BAROMETER "
        "update may correct (gain rows zeroed, covariance in Joseph form); GNSS updates are untouched. "
        "Diagnostic filters: none of them is the book's filter.")
    d["outage_note"] = (
        f"outage_* keys are the figure-facing names ruled by Maestro (RW2-R4 add-on) and are the SAME "
        f"values as synth_outage_* (assigned from one object). GNSS withheld over [outage_t0_s, "
        f"outage_t1_s] = [{gap[0]:.0f}, {gap[1]:.0f}] s, opening {OUTAGE_LEAD_S:.0f} s before Sable's first "
        f"(+12 Pa) transient at {TRANSIENT_FRAC:.2f} of the duration so the unmodelled transient falls inside "
        f"the outage. Percentiles are over samples INSIDE the window only. outage_n_better_of_25 = number "
        f"of paired runs whose per-run mean |vertical error| inside the window is smaller with the "
        f"barometer; in the _fast cache it is out of synth_n_mc = 5, not 25. outage_t_s and the two "
        f"outage_vert_err series are the first seed only, 10 Hz, SIGNED (est - true, height). Pooled "
        f"horizontal percentiles over within-run-correlated samples overstate a difference: for horizontal "
        f"comparisons use synth_outage_n_runs_baro_horiz_worse and synth_outage_median_run_horiz_diff_m.")
    d["arm_prefixes"] = ("synth_ = scored synthetic (no outage); synth_outage_ = same runs with a GNSS "
                         "outage, scored inside it; synth_long_ = same seeds at 300 s; real_ = ULISS "
                         "S1/TEST_01, vertically UNSCORED")
    d["definitions"] = (
        "Height h = -p_D (NED Down positive). H row of the barometer: -1 on the Down-position error, +1 on "
        "b_p. Vertical error = |p_D,est - p_D,true|; horizontal = |NE position error|. synth_* percentiles: "
        f"warm span t > {WARM_S:.0f} s pooled over all runs, EXACTLY 06_tracker_benchmark's vert_err "
        "definition. synth_outage_* percentiles: ONLY samples inside synth_outage_window_s (GNSS fixes "
        "withheld there by simulate_tracker_scenario(gps_gap=...)), pooled over runs; "
        "synth_outage_vert_at_end_p50_* = median over runs of |vertical error| at the last sample inside "
        "the outage. n_runs_baro_better = number of runs (of synth_n_mc) whose per-run MEAN |vertical "
        "error| over that arm's scoring mask is smaller with the barometer than without, seed-paired on "
        "identical IMU/GNSS draws; the per-run means are run_mean_abs_vert_{nobaro,baro}_m. "
        "n_runs_baro_horiz_worse = the same paired count for per-run MEAN horizontal error (baro LARGER), "
        "and mean/median/max_run_horiz_diff_m = mean/median/max over runs of (baro - nobaro) per-run mean "
        "horizontal error (the mean is outlier-sensitive: quote the median with the count); use "
        "these, not the pooled horizontal percentiles, for any horizontal comparison: pooled samples "
        "within a run are strongly correlated, so a pooled P50 gap can come from a few runs. "
        "vert_nees_*_ens_mean = per-epoch mean over runs of e_D^2/P_DD, then time mean (06_benchmark's "
        "vert_pos_nees_ens_mean construction). Printable form of synth_n_runs_baro_better: 'the barometer "
        "lowered the mean absolute height error in N of synth_n_mc paired runs', per-run mean over the "
        "warm span, same seeds and same IMU/GNSS draws in both arms. Synthetic barometer noise is GAUSSIAN "
        "at the real channel's first-difference white level, so it is slightly KINDER in the tails than "
        "the real BMP280 (real_baro_n_rejected at the chi2(1,0.999) gate is about three times the Gaussian "
        "rate); synth_*baro_n_rejected = 0 is a property of that Gaussian model, not of the sensor. b_p = pressure-datum offset in HEIGHT metres; "
        "b_p_true_m = Sable's b_h_true_m (noise-free baro height minus true height). sigma_h = sqrt of "
        "the filter's Down variance; sigma_h_*_median_m over the arm's scoring mask, first seed. Noise "
        "Pa->m via the hypsometric slope (R_d T/g0)/press at the median pressure, the conversion Sable's "
        f"caches use. Series: first seed only, decimated 1-in-{DECIM}; baro_t_s/baro_h_m at the "
        "barometer's own 50 Hz; percentiles always over the full-rate population. vert_err_* series are "
        "SIGNED (est - true, height). REAL real_*: horizontal against the ULISS foot reference, rigidly "
        "aligned to EACH run's own estimate (as 06_benchmark), warm span foot t > sim.tracker.ULISS_WARM_S; "
        "real_gnss_minus_est_h_std_* = std of (GNSS height - estimated height) at warm fix epochs, a "
        "DISAGREEMENT not an error; real_h_1s_step_rms_* = RMS of 1 s height increments over the warm "
        "span; real_baro_nis_mean over ACCEPTED samples, _all over all; real_b_p_drift_m = b_p at the end "
        "minus at the first fix; real_baro_t_s/real_baro_h_m are Sable's t_s/baro_height_rel_m (relative to her local p_ref, up positive) decimated 1-in-10 on the barometer's own clock; real_b_p_est_m relates them to the estimated height as h_baro = h + b_p.")
    d["span"] = (
        f"{'FAST/smoke' if FAST else 'FULL'} arm. synth_*: {N_MC} runs of "
        f"sim.tracker.simulate_tracker_scenario at {DUR_S:.0f} s, seeds {SEED}-{SEED + N_MC - 1} (the SAME "
        f"runs as 06_tracker_benchmark's synthetic arm), warm span t > {WARM_S:.0f} s, EXACT INJECTED "
        f"TRUTH, each run scored with and without the barometer (seed-paired). synth_outage_*: the SAME "
        f"seeds and duration with GNSS withheld over {gap[0]:.0f}-{gap[1]:.0f} s, scored ONLY inside that "
        f"window; IMU and truth draws are identical to synth_*, the GNSS noise draws after the gap are "
        f"not. synth_long_*: the same seeds re-simulated at {LONG_DUR_S:.0f} s, a DIFFERENT population. "
        f"Series: first seed only. real_*: ONE ULISS record (S1/TEST_01), one subject, the whole record "
        f"with 06_benchmark's warm span; horizontal vs the independent 2-D foot reference; NO vertical "
        f"truth exists on this record. kind=mixed.")
    d["source_kind"] = "mixed"
    return d


def _prov(d):
    npz = FIGDATA / f"{NAME}.npz"
    text = ("span", "definitions", "synth_outage_budget_verdict", "synth_outage_budget_definitions", "synth_data_source", "real_data_source", "real_record", "outage_note",
            "regression_vs_06_benchmark", "source_kind", "arm_prefixes")
    head, dirty = _git()
    prov = {
        "figure": "fig:ot-baro (panel a real_*, panel b synth_outage_*), sec:ot-baro",
        "script": "book/code/06_baro.py", "cached_arrays": f"book/figures/data/{NAME}.npz",
        "cache_sha256": hashlib.sha256(npz.read_bytes()).hexdigest(),
        "data_source": {"kind": "mixed", "synth": d["synth_data_source"], "real": d["real_data_source"],
                        "method": "sim.baro.BaroAidedEKF (15+1 states) vs sim.tracker.LooselyCoupledEKF (15)"},
        "arm_prefixes": d["arm_prefixes"], "span": d["span"], "definitions": d["definitions"],
        "regression": d["regression_vs_06_benchmark"],
        "headline_numbers": {**{k: np.asarray(v).item() for k, v in d.items()
                                if np.asarray(v).shape == () and k not in text},
                             # two-element intervals, readable without the npz (Kalman, no shell)
                             **{k: [float(x) for x in np.asarray(v)] for k, v in d.items()
                                if k.endswith("_ci95_m") or k == "synth_outage_window_s"}},
        "real_baro_config": {"gate_chi2": U_BARO_GATE_CHI2, "rw_pa_per_sqrt_s": U_BARO_RW_PA_PER_SQRT_S},
        "synth_outage_window_s": list(d["synth_outage_window_s"]),
        "outage_note": d["outage_note"],
        "synth_outage_budget_verdict": d["synth_outage_budget_verdict"],
        "synth_outage_budget_definitions": d["synth_outage_budget_definitions"],
        "git_commit": head, "git_tree_dirty": dirty,
        "git_note": ("git_commit is HEAD at emission. When git_tree_dirty is true the emitter sources or "
                     "inputs differed from HEAD, so source_sha256/input_sha256 identify the code and data, "
                     "not the commit."),
        "source_sha256": {s: hashlib.sha256((HERE / s).read_bytes()).hexdigest() for s in SOURCES},
        "input_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in _inputs()},
    }
    (FIGDATA / f"{NAME}.prov.json").write_text(json.dumps(prov, indent=2) + "\n")


def main():
    print(f"=== 06_baro (FAST={FAST}) ===")
    d = compute()
    cache.require_span(NAME, d)
    FIGDATA.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FIGDATA / f"06_baro{SUFFIX}.npz", **d)
    _prov(d)
    g = lambda k: float(np.asarray(d[k]))
    print(f"synth source: {d['synth_data_source']}")
    print(f"baro: sigma {g('synth_baro_noise_sigma_pa'):.2f} Pa = {g('synth_baro_sigma_m'):.3f} m, datum walk "
          f"{g('synth_baro_rw_pa_per_sqrt_s'):.2f} Pa/sqrt(s) = {g('synth_baro_rw_m_per_sqrt_s'):.4f} m/sqrt(s)")
    for pre, label in (("synth_", "no outage, warm span"), ("synth_outage_", "INSIDE the GNSS outage"),
                       ("synth_long_", f"{LONG_DUR_S:.0f} s runs")):
        print(f"-- {pre}* ({label}) --")
        for arm in ("nobaro", "baro"):
            extra = (f"  |err| at outage end P50 {g(f'{pre}vert_at_end_p50_{arm}_m'):.4f}"
                     if pre == "synth_outage_" else "")
            print(f"  {arm:6s}: vert P50 {g(f'{pre}vert_p50_{arm}_m'):.4f}  P90 {g(f'{pre}vert_p90_{arm}_m'):.4f}  "
                  f"max {g(f'{pre}vert_max_{arm}_m'):.4f} | horiz P50 {g(f'{pre}horiz_p50_{arm}_m'):.4f} | "
                  f"vNEES {g(f'{pre}vert_nees_{arm}_ens_mean'):.3f}{extra}")
        print(f"  baro better (vertical) in {int(g(f'{pre}n_runs_baro_better'))}/{int(g('synth_n_mc'))} runs; "
              f"horizontal worse in {int(g(f'{pre}n_runs_baro_horiz_worse'))}, mean paired diff "
              f"{g(f'{pre}mean_run_horiz_diff_m'):+.4f} m, median {g(f'{pre}median_run_horiz_diff_m'):+.4f}, "
              f"max {g(f'{pre}max_run_horiz_diff_m'):+.4f}")
    print(f"outage window {d['synth_outage_window_s']} s")
    print("-- synth_outage_budget_* (paired median diff vs nobaro / n worse) --")
    V = list(BUDGET_VARIANTS)
    print("  " + "state".ljust(18) + "nobaro_med".rjust(11) + "".join(v.rjust(15) for v in V))
    for j, st in enumerate(BUDGET_STATES):
        print("  " + st.ljust(18) + f"{d['synth_outage_budget_nobaro_median'][j]:11.3f}" + "".join(
            f"{d[f'synth_outage_budget_{v}_median_diff'][j]:+9.3f}/{int(d[f'synth_outage_budget_{v}_n_worse'][j]):2d}  " for v in V))
    for v in V:
        print(f"  {v}: horiz sign p {g(f'synth_outage_budget_{v}_horiz_sign_p'):.3f}  CI95 "
              f"{np.round(d[f'synth_outage_budget_{v}_horiz_median_ci95_m'], 3)}")
    print(f"  VERDICT: {d['synth_outage_budget_verdict']}")
    print("-- real_* ULISS: horizontal vs foot truth; NO vertical truth --")
    for arm in ("nobaro", "baro"):
        print(f"  {arm:6s}: horiz P50 {g(f'real_horiz_p50_{arm}_m'):.4f}  P90 {g(f'real_horiz_p90_{arm}_m'):.4f} | "
              f"GNSS-est h std {g(f'real_gnss_minus_est_h_std_{arm}_m'):.3f} | 1 s step rms "
              f"{g(f'real_h_1s_step_rms_{arm}_m'):.3f} | sigma_h med {g(f'real_sigma_h_warm_median_{arm}_m'):.3f}")
    print(f"  baro NIS {g('real_baro_nis_mean'):.3f}; rejected {int(g('real_baro_n_rejected'))}/"
          f"{int(g('real_baro_n'))}; b_p drift {g('real_b_p_drift_m'):.3f} m")
    print(f"regression: {d['regression_vs_06_benchmark']}")
    print(f"cached {FIGDATA / (NAME + '.npz')}")
    print("Done.")


if __name__ == "__main__":
    main()
