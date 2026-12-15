#!/usr/bin/env python3
"""Ch3 sec:af-library + sec:af-case-study -- the capstone configurable
attitude pipeline, run end-to-end on REAL BROAD.

Drives `sim.pipeline.AttitudePipeline` (raw gyro/accel/mag -> switchable
Ch1/Ch2 calibration stack -> selectable 3DOF filter -> attitude + health
signals) on two BROAD trials, in the configurations the case study compares:

  CLEAN trial (undisturbed rotation) with a DISCLOSED injected miscalibration
  (a known hard-iron offset + gyro bias, so the calibration stack has something
  real to remove -- BROAD's own sensors are near-pristine): run the 9DOF MEKF
  with calibration ON vs OFF. The calibration ON case is the pipeline's clean-
  field accuracy; OFF shows what the calibration is worth.

  DISTURBANCE trial (a stationary environmental magnet): run the 9DOF MEKF with
  inclination/field-norm disturbance gating ON vs OFF. Gating rejects the
  disturbed magnetometer updates (Ch2's signal at the filter level); without it
  the filter absorbs the disturbance.

All error numbers use BROAD's heading/inclination decomposition with the
constant heading offset aligned out, over the movement phase (nanmean). Fills
the case-study [[SLOT:case-...]] cells. The ONLY synthetic element is the
disclosed injected miscalibration on the clean trial.

Run:
    python3 book/code/03_attitude_pipeline.py
    NVMT_FAST=1 python3 book/code/03_attitude_pipeline.py
Requires vqf/ahrs only if those filters are selected; the default MEKF needs
neither. BROAD trials auto-download (CC-BY-4.0). BOOK_REFRESH_DATA=1 recomputes.
"""
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache                                  # noqa: E402
from sim.pipeline import AttitudePipeline, PipelineConfig   # noqa: E402
from sim.loaders import load_broad_trial, fetch_broad_trial  # noqa: E402
from sim.schema import DatasetNotFoundError              # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FIGDATA.mkdir(parents=True, exist_ok=True)
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260713
D2R = np.pi / 180.0

CLEAN_TRIAL = "19_undisturbed_slow_combined_240s"
DIST_TRIAL = "28_disturbed_stationary_magnet_A"

# One constant for the FAST clip, read by `_load` AND by the R4.18 span, so the
# sentence describing the population cannot drift from the slice that made it.
FAST_CLIP_N = 12000


def _arm():
    """R4.18 span fragment: WHICH SAMPLES this arm included. Built at run time
    because one `compute()` writes both `03_case_study` and `..._fast`."""
    if FAST:
        return (f"FAST SMOKE ARM: both trials CLIPPED to the first {FAST_CLIP_N} "
                "samples from the onset of the movement phase. NOT comparable "
                "with the full arm and not a source for any printed number.")
    return "FULL ARM: both trials WHOLE, as loaded, unclipped."
# DISCLOSED injected miscalibration on the clean trial (so calibration has real
# error to remove; BROAD's sensors are near-pristine).
INJ_HARD_IRON_UT = np.array([15.0, -10.0, 8.0])
INJ_GYRO_BIAS_DPS = np.array([2.0, -1.5, 1.0])


# --- BROAD heading/inclination error metric (aligned out constant heading) ---
def _qmul(a, b):
    a = np.atleast_2d(a); b = np.atleast_2d(b); n = max(len(a), len(b)); o = np.zeros((n, 4))
    o[:, 0] = a[:, 0]*b[:, 0]-a[:, 1]*b[:, 1]-a[:, 2]*b[:, 2]-a[:, 3]*b[:, 3]
    o[:, 1] = a[:, 0]*b[:, 1]+a[:, 1]*b[:, 0]+a[:, 2]*b[:, 3]-a[:, 3]*b[:, 2]
    o[:, 2] = a[:, 0]*b[:, 2]-a[:, 1]*b[:, 3]+a[:, 2]*b[:, 0]+a[:, 3]*b[:, 1]
    o[:, 3] = a[:, 0]*b[:, 3]+a[:, 1]*b[:, 2]-a[:, 2]*b[:, 1]+a[:, 3]*b[:, 0]
    return o


def _invq(q):
    q = np.atleast_2d(q).copy(); q[:, 1:] *= -1; return q


def _errors(imu, opt, mv):
    qe = _qmul(imu, _invq(opt)); psi = 2*np.arctan2(qe[:, 3], qe[:, 0])
    m = mv & np.isfinite(psi) & np.isfinite(imu).all(axis=1)
    psi0 = np.arctan2(np.nanmean(np.sin(psi[m])), np.nanmean(np.cos(psi[m])))
    imu = _qmul(np.array([[np.cos(-psi0/2), 0, 0, np.sin(-psi0/2)]]), imu)
    q = _qmul(imu, _invq(opt)); q = q / np.linalg.norm(q, axis=1, keepdims=True)
    heading = np.rad2deg(2*np.arctan(np.abs(q[:, 3] / q[:, 0])))
    incl = np.rad2deg(2*np.arccos(np.clip(np.sqrt(q[:, 0]**2 + q[:, 3]**2), 0, 1)))
    valid = mv & np.isfinite(heading)
    return heading, incl, valid


def _pct(x, valid, p):
    return float(np.percentile(x[valid], p))


def _load(name):
    fetch_broad_trial(name)
    s = load_broad_trial(name)
    mv = s.truth["movement"].astype(bool)
    opt = s.truth["opt_quat_wxyz"]
    g, a, m = s.gyro, s.accel, s.mag
    if FAST:
        i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + FAST_CLIP_N)
        g, a, m, mv, opt = g[i0:i1], a[i0:i1], m[i0:i1], mv[i0:i1], opt[i0:i1]
    return np.ascontiguousarray(g), np.ascontiguousarray(a), np.ascontiguousarray(m), mv, opt, s.fs_hz


def _decimate(x, target=2000):
    step = max(1, len(x) // target)
    return x[::step], step


def compute():
    # ---------- CLEAN trial: calibration ON vs OFF (injected miscal) ----------
    g0, a0, m0, mv, opt, fs = _load(CLEAN_TRIAL)
    g = g0 + INJ_GYRO_BIAS_DPS * D2R
    m = m0 + INJ_HARD_IRON_UT
    cfg_on = PipelineConfig(filter="mekf", use_mag=True, disturbance_gating=False,
                            calibrate_gyro_bias=True, calibrate_hard_iron=True, calibrate_accel=True)
    cfg_off = PipelineConfig(filter="mekf", use_mag=True, disturbance_gating=False,
                             calibrate_gyro_bias=False, calibrate_hard_iron=False, calibrate_accel=False)
    r_on = AttitudePipeline(cfg_on).run(g, a0, m, fs)
    r_off = AttitudePipeline(cfg_off).run(g, a0, m, fs)
    hd_on, inc_on, v = _errors(r_on.quat, opt, mv)
    hd_off, inc_off, _ = _errors(r_off.quat, opt, mv)

    clean_hd_p50 = _pct(hd_on, v, 50); clean_hd_p90 = _pct(hd_on, v, 90)
    clean_inc_p50 = _pct(inc_on, v, 50); clean_inc_p90 = _pct(inc_on, v, 90)
    clean_nocal_hd_p90 = _pct(hd_off, v, 90)
    cal_gain = clean_nocal_hd_p90 / clean_hd_p90     # x-fold heading-P90 improvement

    t0 = np.arange(len(hd_on)) / fs
    td, st = _decimate(t0)

    # ---------- DISTURBANCE trial: gating ON vs OFF ----------
    gd, ad, md, mvd, optd, fsd = _load(DIST_TRIAL)
    dcfg = dict(filter="mekf", use_mag=True, calibrate_hard_iron=True,
                mag_gate_uT=6.0, filter_params={"mag_noise": 0.3})
    r_gon = AttitudePipeline(PipelineConfig(disturbance_gating=True, **dcfg)).run(gd, ad, md, fsd)
    r_goff = AttitudePipeline(PipelineConfig(disturbance_gating=False, **dcfg)).run(gd, ad, md, fsd)
    hd_gon, _, vd = _errors(r_gon.quat, optd, mvd)
    hd_goff, _, _ = _errors(r_goff.quat, optd, mvd)

    dist_on_p50 = _pct(hd_gon, vd, 50); dist_on_tail = float(np.max(hd_gon[vd]))
    dist_off_p50 = _pct(hd_goff, vd, 50); dist_off_tail = float(np.max(hd_goff[vd]))
    dist_on_p90 = _pct(hd_gon, vd, 90); dist_off_p90 = _pct(hd_goff, vd, 90)

    t1 = np.arange(len(hd_gon)) / fsd
    td1, st1 = _decimate(t1)

    return {
        "provenance": np.array(
            "REAL BROAD (Laidig 2021, CC-BY-4.0): capstone AttitudePipeline "
            f"(sim/pipeline.py) end-to-end. CLEAN trial {CLEAN_TRIAL} + DISCLOSED "
            f"injected miscal (hard-iron {list(INJ_HARD_IRON_UT)} uT, gyro bias "
            f"{list(INJ_GYRO_BIAS_DPS)} deg/s) so calibration has real error to "
            f"remove; DIST trial {DIST_TRIAL} (stationary magnet), MEKF 9DOF; "
            "field-norm gate ON only in the disturbance trial's gated arm (clean arms and the disturbance comparison arm run ungated). See 03_attitude_pipeline.py."),
        "span": (f"TWO real BROAD trials (Laidig et al. 2021, CC-BY-4.0) with "
                 f"OptiTrack truth, one per experiment, NOT pooled: the CLEAN "
                 f"trial {CLEAN_TRIAL} carries the calibration-on-vs-off arms, "
                 f"and the DISTURBED trial {DIST_TRIAL} carries the "
                 "gating-on-vs-off arms. Within each experiment both arms run "
                 "over the SAME samples of the SAME trial, so each pair is "
                 "matched by construction; ACROSS the two experiments nothing is "
                 "comparable, because the trials and the injections differ. The "
                 "clean arms are scored against a DISCLOSED injected miscalibration "
                 f"(hard-iron {list(INJ_HARD_IRON_UT)} uT, gyro bias "
                 f"{list(INJ_GYRO_BIAS_DPS)} deg/s) added to otherwise real "
                 "signals, so `cal_gain` is a recovery of an injected error and "
                 "not a measurement of BROAD's own calibration. Percentile and "
                 "max SCALARS are over movement-phase samples with finite error "
                 "on that trial; the `t_s*`/`*_deg` SERIES are DECIMATED to about "
                 f"2000 points, so read the scalars. {_arm()} No RNG: `seed` is "
                 "provenance only, and both injections are fixed constants."),
        "seed": np.array(SEED),
        "clean_trial": np.array(CLEAN_TRIAL), "dist_trial": np.array(DIST_TRIAL),
        "inj_hard_iron_uT": INJ_HARD_IRON_UT, "inj_gyro_bias_dps": INJ_GYRO_BIAS_DPS,
        "recovered_hard_iron_uT": r_on.hard_iron,
        "recovered_gyro_bias_dps": np.degrees(r_on.gyro_bias),
        # ---- clean slots ----
        "case_clean_hdg_p50": np.array(clean_hd_p50),
        "case_clean_hdg_p90": np.array(clean_hd_p90),
        "case_clean_inc_p50": np.array(clean_inc_p50),
        "case_clean_inc_p90": np.array(clean_inc_p90),
        "case_clean_nocal_hdg_p90": np.array(clean_nocal_hd_p90),
        "case_clean_cal_gain": np.array(cal_gain),
        # ---- disturbance slots ----
        "case_dist_on_hdg_p50": np.array(dist_on_p50),
        "case_dist_on_hdg_tail": np.array(dist_on_tail),
        "case_dist_off_hdg_p50": np.array(dist_off_p50),
        "case_dist_off_hdg_tail": np.array(dist_off_tail),
        "case_dist_on_hdg_p90": np.array(dist_on_p90),
        "case_dist_off_hdg_p90": np.array(dist_off_p90),
        # ---- traces for Fig (03_case_study + 03_disturbance_rejection) ----
        "clean_t_s": td,
        "clean_hd_on_deg": hd_on[::st], "clean_inc_on_deg": inc_on[::st],
        "clean_hd_off_deg": hd_off[::st],
        "dist_t_s": td1,
        "dist_hd_on_deg": hd_gon[::st1], "dist_hd_off_deg": hd_goff[::st1],
        "dist_mag_gated": r_gon.mag_gated[::st1],
        "dist_field_norm_uT": r_gon.field_norm_uT[::st1],
        "dist_F_ref_uT": np.array(r_gon.F_ref_uT),
        "dist_gated_frac": np.array(float(r_gon.mag_gated.mean())),
    }


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def main():
    print(f"=== 03_attitude_pipeline (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""
    try:
        d = cache.cache("03_case_study" + suffix, compute)
    except DatasetNotFoundError as e:
        print("\nBROAD unavailable (offline):", e); sys.exit(1)

    def sc(k):
        return float(np.asarray(d[k]))

    print(f"\n  CLEAN trial {str(d['clean_trial'])} (+ disclosed injected miscal)")
    print(f"  recovered hard-iron {np.round(d['recovered_hard_iron_uT'],1)} uT "
          f"(injected {np.round(d['inj_hard_iron_uT'],1)}); gyro bias "
          f"{np.round(d['recovered_gyro_bias_dps'],2)} deg/s (injected {np.round(d['inj_gyro_bias_dps'],2)})")
    print("\n-- CLEAN slots --")
    print(f"  case-clean-hdg-p50 = {sc('case_clean_hdg_p50'):.2f} deg   "
          f"case-clean-hdg-p90 = {sc('case_clean_hdg_p90'):.2f} deg")
    print(f"  case-clean-inc-p50 = {sc('case_clean_inc_p50'):.2f} deg   "
          f"case-clean-inc-p90 = {sc('case_clean_inc_p90'):.2f} deg")
    print(f"  case-clean-nocal-hdg-p90 = {sc('case_clean_nocal_hdg_p90'):.2f} deg  "
          f"-> case-clean-cal-gain = {sc('case_clean_cal_gain'):.1f}x heading-P90")

    print(f"\n  DISTURBANCE trial {str(d['dist_trial'])}  (MEKF 9DOF; gate ON vs OFF arms)")
    print("-- DISTURBANCE slots --")
    print(f"  gating ON : hdg P50 {sc('case_dist_on_hdg_p50'):.2f}  P90 {sc('case_dist_on_hdg_p90'):.2f}  "
          f"tail(max) {sc('case_dist_on_hdg_tail'):.2f} deg  ({100*sc('dist_gated_frac'):.0f}% gated)")
    print(f"  gating OFF: hdg P50 {sc('case_dist_off_hdg_p50'):.2f}  P90 {sc('case_dist_off_hdg_p90'):.2f}  "
          f"tail(max) {sc('case_dist_off_hdg_tail'):.2f} deg")
    print("  => the median barely moves; the TAIL grows without gating -- exactly the "
          "non-naive-metrics lesson (a bare mean would call the unprotected filter fine).")

    if not FAST:
        prov = {
            "figure": ["fig:af-case-study", "fig:af-disturbance-rejection"],
            "script": "book/code/03_attitude_pipeline.py",
            "cached_arrays": "book/figures/data/03_case_study.npz",
            "data_source": {
                "kind": "real",
                "dataset": f"BROAD {CLEAN_TRIAL} + {DIST_TRIAL} (Laidig 2021)",
                "citation": "Laidig et al., Data 6(7):72, 2021, doi:10.3390/data6070072",
                "license": "CC-BY-4.0",
                "disclosed_injection": {"clean_hard_iron_uT": list(INJ_HARD_IRON_UT),
                                        "clean_gyro_bias_dps": list(INJ_GYRO_BIAS_DPS)},
                "pipeline": "sim/pipeline.py AttitudePipeline, MEKF 9DOF; field-norm gate ON only in the disturbance trial's gated arm (clean arms and the disturbance comparison arm run ungated)"},
            "seed": SEED, "git_commit": _git_commit(),
            "params": {"clean_trial": CLEAN_TRIAL, "dist_trial": DIST_TRIAL,
                       "mag_gate_uT": 6.0, "mag_noise": 0.3},
        }
        (FIGDATA / "03_case_study.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote provenance {FIGDATA / '03_case_study.prov.json'}")

    print(f"\nCached: book/figures/data/03_case_study{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
