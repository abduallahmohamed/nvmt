#!/usr/bin/env python3
"""Ch11 U1 -- the lab-vs-field gap, MEASURED on BROAD.

Ch3 `sec:af-benchmark` ranked attitude filters on a clean SUBSET of BROAD (13
undisturbed trials for the table, 9 disturbed as a stress class). Ch11 re-cuts the
SAME corpus as a POPULATION question: run the book's shipped attitude pipeline,
with the gains it was shipped with, over **all 39 trials** -- 23 undisturbed (the
lab set we were proud of) and 16 disturbed (what users actually do) -- and print
the per-trial and per-dose error distributions.

The 5 `attached_magnet_{1..5}cm` trials are a magnet physically stuck to the
device at a graded distance: a real, dose-graded stand-in for the chapter's cold
open (a user who stores the device in a metal pen case).

WHAT THIS HARNESS CAN AND CANNOT DO -- stated up front because it changes the
reading of every number below:
  * It scores ATTITUDE against optical truth on BROAD's own `movement` mask,
    using Ch3's error decomposition (total / heading / inclination). Imported,
    not re-derived.
  * Ch3's metric ALIGNS OUT a constant heading offset per trial. That is correct
    for a filter comparison (it removes magnetic declination and OptiTrack's
    arbitrary ENU yaw origin), but it also removes exactly the error a constant
    magnetic disturbance produces. So the aligned numbers UNDERSTATE a static
    magnet. We therefore also publish the offset that was removed, referenced to
    the undisturbed trials' circular median, as `heading_offset_dev_deg`.
  * Gains are the ones Ch3 TUNED ON THE UNDISTURBED SUBSET, read from the
    committed `03_benchmark.npz`. Not re-tuned here. A pipeline tuned in the lab
    and shipped to the field is the situation the chapter is about.
  * It says NOTHING about position, about a full navigation stack, or about any
    device other than BROAD's myon aktos-t. BROAD is a handheld lab recording,
    not field telemetry; the gap it measures is lab-clean vs lab-DISTURBED, which
    is a LOWER BOUND on a real field gap, not an estimate of one.
  * VQF's published 1.74 deg / 2.11 deg are VQF's OWN numbers from the VQF paper
    under VQF's own protocol. Nothing here reproduces or claims them.

Run:
    python3 book/code/ch11/11_lab_vs_field.py
    NVMT_FAST=1 python3 book/code/ch11/11_lab_vs_field.py    # smoke test
    BOOK_REFRESH_DATA=1 ...                                  # recompute

Emits: book/figures/data/11_lab_vs_field.npz (+ .prov.json)
Data:  BROAD, Laidig et al. 2021, doi:10.3390/data6070072, CC-BY-4.0.
"""
import json
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

from sim import cache                                        # noqa: E402
from sim.attitude import MahonyFilter, MadgwickFilter, MEKF  # noqa: E402
import broad_population as pop                               # noqa: E402

REPO_FIGDATA = CODE_DIR.parent / "figures" / "data"   # committed origins, never redirected
FIGDATA = cache.DATA_DIR                              # outputs (honours NVMT_DATA_DIR)
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260822          # no stochastic step in U1; recorded for the contract

CACHE_NAME = "11_lab_vs_field"
CH3_CACHE = REPO_FIGDATA / "03_benchmark.npz"

def ch3_gains():
    """Ch3's TAGP-tuned gains, read from the COMMITTED Ch3 cache -- never re-tuned
    here, and never silently defaulted. A quiet fallback to different gains would
    make this unit's numbers depend on which files happen to be on disk, which is
    the env-var-dependent-fallback defect; so it raises instead."""
    if not CH3_CACHE.exists():
        raise FileNotFoundError(
            f"{CH3_CACHE} is missing. Ch11 U1 runs the pipeline with the gains Ch3 "
            "tuned; it will not invent them. Rebuild Ch3's cache first: "
            "python3 book/code/03_attitude_benchmark.py")
    z = np.load(CH3_CACHE, allow_pickle=True)
    return (float(np.asarray(z["nvmt_mahony_kp_star"])),
            float(np.asarray(z["nvmt_madgwick_beta_star"])),
            "book/figures/data/03_benchmark.npz (Ch3 TAGP tuning on its undisturbed subset)")


MAHONY_KI = 0.3          # Ch3's fixed value


# --------------------------------------------------------------------------
# filters -- 9DOF only. The magnetometer is the channel the disturbances attack,
# so a 6DOF arm would be blind to the very thing this unit measures.
# --------------------------------------------------------------------------
def _runners(kp, beta):
    def run_vqf(g, a, m, fs):
        from vqf import offlineVQF
        return offlineVQF(g, a, m, 1.0 / fs)["quat9D"]

    return {
        "EKF-thischapter": lambda g, a, m, fs: MEKF().run(g, a, m, fs),
        "Complementary-Mahony": lambda g, a, m, fs: MahonyFilter(kp=kp, ki=MAHONY_KI).run(g, a, m, fs),
        "Gradient-Madgwick": lambda g, a, m, fs: MadgwickFilter(beta=beta).run(g, a, m, fs),
        "VQF": run_vqf,
    }


def _safe(name):
    return name.replace("-", "_")


def _rmse(x):
    return float(np.sqrt(np.nanmean(x ** 2)))


def _circ_median_deg(a):
    """Circular median-ish central value: the circular MEAN direction. Used only
    as the undisturbed reference for the removed-heading-offset deviation."""
    r = np.deg2rad(np.asarray(a, float))
    return float(np.degrees(np.arctan2(np.nanmean(np.sin(r)), np.nanmean(np.cos(r)))))


def _wrap180(x):
    return (np.asarray(x, float) + 180.0) % 360.0 - 180.0


def _removed_heading_offset_deg(imu_quat, opt_quat, movement):
    """The CONSTANT heading error (estimate minus optical truth, about the earth
    vertical) that Ch3's metric removes before scoring, in degrees.

    Extracted from Ch3's own `_align_heading` (never re-derived): that function
    builds the aligned estimate as `Rz(-psi0) * imu`, where `psi0` is the circular
    mean heading error over the movement phase. So `aligned * inv(imu)` IS the
    correction rotation, its yaw angle is `-psi0`, and we return `psi0`.
    """
    ch3 = pop._ch3_harness() if pop._CH3 is None else pop._CH3
    pop._CH3 = ch3
    q_al = ch3._align_heading(imu_quat, opt_quat, movement)
    rz = ch3._qmul(q_al, ch3._invq(imu_quat))[0]
    return float(-np.degrees(2.0 * np.arctan2(rz[3], rz[0])))


# --------------------------------------------------------------------------
def compute():
    kp, beta, gains_src = ch3_gains()
    runners = _runners(kp, beta)
    trials = pop.ALL_TRIALS
    if FAST:
        trials = (pop.UNDISTURBED[:2] + pop.MAGNET_LADDER[:2])
        runners = {"EKF-thischapter": runners["EKF-thischapter"], "VQF": runners["VQF"]}

    import vqf as _vqf
    lib_versions = {"vqf": getattr(_vqf, "__version__", "2.1.2")}

    out = {
        "span": pop.SPAN_TEXT + (" [FAST SMOKE SUBSET]" if FAST else ""),
        "seed": np.array(SEED),
        "definitions": json.dumps({
            "error_metric": "Ch3 broad_errors_deg (BROAD broad_utils.py decomposition): "
                            "earth-frame error quaternion q_imu*inv(q_opt), split into TOTAL "
                            "rotation angle, HEADING (about the vertical) and INCLINATION "
                            "(tilt), in degrees, over BROAD's `movement` mask, with a CONSTANT "
                            "per-trial heading offset aligned out.",
            "per_trial_rmse": "sqrt(nanmean(err^2)) over the movement-phase samples of ONE trial.",
            "*_over_trials": "percentile taken OVER THE 23/16 PER-TRIAL RMSE VALUES -- the "
                             "population statistic. P50<=P90<=max always holds in this family.",
            "*_pooled": "percentile taken over every movement-phase SAMPLE of every trial in "
                        "the class, pooled. A long trial contributes more samples; use the "
                        "over_trials family for a per-trial statement.",
            "heading_offset_dev_deg": "the constant heading rotation the metric ALIGNED OUT on "
                                      "this trial, minus the circular mean of that quantity over "
                                      "the 23 undisturbed trials. The reference removes magnetic "
                                      "declination and OptiTrack's arbitrary ENU yaw origin, "
                                      "which are common to all trials; what is left is a "
                                      "constant heading bias attributable to the trial's own "
                                      "disturbance. It is NOT part of the aligned RMSE -- it is "
                                      "the error the aligned metric cannot see.",
            "gains": f"Mahony k_P and Madgwick beta TAGP-tuned by Ch3 on its UNDISTURBED subset, "
                     f"read from {gains_src}; NOT re-tuned for Ch11. MEKF Q/R from the Ch1 Allan "
                     f"budget, never tuned.",
            "dof": "9DOF (magnetometer used) for every arm. No 6DOF arm: the disturbances attack "
                   "the magnetometer, so a 6DOF arm is blind to the treatment.",
            "not_ours": "VQF's published 1.74 deg (undisturbed) / 2.11 deg (all 39) are VQF's own "
                        "numbers under VQF's own protocol and are NOT reproduced here.",
            "magnet_dose_ladder": "the five attached-magnet trials at 1/2/3/4/5 cm. There is "
                                  "exactly ONE trial per dose, and the trials also differ in "
                                  "how the device was moved, so the ladder is a spot check at "
                                  "five doses and NOT a dose-response curve. "
                                  "`*__magnet_dose_spearman_rho` (n=5) and "
                                  "`*__magnet_dose_is_monotone` are published so that five "
                                  "points are not read as a trend; a dose-response claim "
                                  "would need repeats at each dose, which BROAD does not have.",
        }),
        "methods": np.array(list(runners.keys())),
        "trials": np.array(trials),
        "undisturbed_trials": np.array(pop.UNDISTURBED),
        "disturbed_trials": np.array(pop.DISTURBED),
        "magnet_ladder_trials": np.array(pop.MAGNET_LADDER),
        "magnet_dose_cm": np.array([pop.MAGNET_DOSE_CM[t] for t in pop.MAGNET_LADDER]),
        "trial_kind": np.array([pop.disturbance_kind(t) for t in trials]),
        "trial_is_disturbed": np.array([t in pop.DISTURBED for t in trials]),
        "n_undisturbed": np.array(len([t for t in trials if t in pop.UNDISTURBED])),
        "n_disturbed": np.array(len([t for t in trials if t in pop.DISTURBED])),
        "ch3_subset_n_undisturbed": np.array(pop.CH3_UNDISTURBED_N),
        "ch3_subset_n_disturbed": np.array(pop.CH3_DISTURBED_N),
        "mahony_kp": np.array(kp), "madgwick_beta": np.array(beta),
        "mahony_ki": np.array(MAHONY_KI),
        "lib_versions": np.array(json.dumps(lib_versions)),
    }

    # ---- one pass over the corpus, all filters per trial (load each trial once)
    per = {m: {"total": [], "heading": [], "incl": [], "offset": []} for m in runners}
    pooled = {m: {"total": [], "heading": [], "incl": []} for m in runners}
    durations, n_scored = [], []
    for ti, name in enumerate(trials):
        g, a, mg, mv, opt, fs = pop.load(name)
        if FAST:
            i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + 6000)
            g, a, mg, mv, opt = g[i0:i1], a[i0:i1], mg[i0:i1], mv[i0:i1], opt[i0:i1]
        durations.append(len(g) / fs)
        n_scored.append(int(mv.sum()))
        for mname, runner in runners.items():
            t0 = time.time()
            q = runner(g, a, mg, fs)
            tot, hdg, inc, valid = pop.broad_errors_deg(q, opt, mv)
            per[mname]["total"].append(_rmse(tot[valid]))
            per[mname]["heading"].append(_rmse(hdg[valid]))
            per[mname]["incl"].append(_rmse(inc[valid]))
            per[mname]["offset"].append(_removed_heading_offset_deg(q, opt, mv))
            step = max(1, int(valid.sum()) // 4000)
            pooled[mname]["total"].append(tot[valid][::step])
            pooled[mname]["heading"].append(hdg[valid][::step])
            pooled[mname]["incl"].append(inc[valid][::step])
            print(f"  [{ti+1:2d}/{len(trials)}] {name:38s} {mname:22s} "
                  f"tot {per[mname]['total'][-1]:6.2f} deg  ({time.time()-t0:4.1f}s)",
                  flush=True)

    out["trial_duration_s"] = np.array(durations)
    out["trial_scored_samples"] = np.array(n_scored)

    und_idx = np.array([i for i, t in enumerate(trials) if t in pop.UNDISTURBED])
    dis_idx = np.array([i for i, t in enumerate(trials) if t in pop.DISTURBED])

    for mname in runners:
        k = _safe(mname)
        offs = np.array(per[mname]["offset"])
        ref = _circ_median_deg(offs[und_idx])
        dev = _wrap180(offs - ref)
        out[f"{k}__heading_offset_removed_deg"] = offs
        out[f"{k}__heading_offset_undisturbed_ref_deg"] = np.array(ref)
        out[f"{k}__heading_offset_dev_deg"] = dev
        # spread of the SAME quantity over the 23 undisturbed trials: the noise
        # floor against which a disturbed trial's deviation has to be judged.
        # Without it, a 15 deg deviation is a number with no scale attached.
        ud = np.abs(dev[und_idx])
        out[f"{k}__heading_offset_dev_undisturbed_p50_deg"] = np.array(float(np.percentile(ud, 50)))
        out[f"{k}__heading_offset_dev_undisturbed_p90_deg"] = np.array(float(np.percentile(ud, 90)))
        out[f"{k}__heading_offset_dev_undisturbed_max_deg"] = np.array(float(np.max(ud)))
        dd = np.abs(dev[dis_idx]) if len(dis_idx) else np.array([np.nan])
        out[f"{k}__heading_offset_dev_disturbed_p50_deg"] = np.array(float(np.percentile(dd, 50)))
        out[f"{k}__heading_offset_dev_disturbed_p90_deg"] = np.array(float(np.percentile(dd, 90)))
        out[f"{k}__heading_offset_dev_disturbed_max_deg"] = np.array(float(np.max(dd)))
        for comp in ("total", "heading", "incl"):
            arr = np.array(per[mname][comp])
            out[f"{k}__per_trial_{comp}_rmse_deg"] = arr
            for cls, idx in (("undisturbed", und_idx), ("disturbed", dis_idx)):
                if len(idx) == 0:
                    continue
                v = arr[idx]
                out[f"{k}__{cls}__{comp}_p50_over_trials"] = np.array(float(np.percentile(v, 50)))
                out[f"{k}__{cls}__{comp}_p90_over_trials"] = np.array(float(np.percentile(v, 90)))
                out[f"{k}__{cls}__{comp}_max_over_trials"] = np.array(float(np.max(v)))
                out[f"{k}__{cls}__{comp}_mean_over_trials"] = np.array(float(np.mean(v)))
                pv = np.concatenate([pooled[mname][comp][i] for i in idx])
                out[f"{k}__{cls}__{comp}_p50_pooled"] = np.array(float(np.percentile(pv, 50)))
                out[f"{k}__{cls}__{comp}_p90_pooled"] = np.array(float(np.percentile(pv, 90)))
                out[f"{k}__{cls}__{comp}_p99_pooled"] = np.array(float(np.percentile(pv, 99)))
                out[f"{k}__{cls}__{comp}_max_pooled"] = np.array(float(np.max(pv)))
                out[f"{k}__{cls}__{comp}_samples_deg"] = pv[::max(1, len(pv) // 6000)]
        # --- the dose ladder ---
        ladder = [t for t in pop.MAGNET_LADDER if t in trials]
        li = [trials.index(t) for t in ladder]
        out[f"{k}__magnet_dose_cm"] = np.array([pop.MAGNET_DOSE_CM[t] for t in ladder])
        for comp in ("total", "heading", "incl"):
            out[f"{k}__magnet_dose_{comp}_rmse_deg"] = np.array(per[mname][comp])[li]
        out[f"{k}__magnet_dose_heading_offset_dev_deg"] = dev[li]
        # Is the ladder actually dose-GRADED in its effect? Measured, not assumed.
        # n = 5, one trial per dose, so this can neither establish nor refute a
        # dose-response; it exists so that nobody reads five points as a curve.
        from scipy.stats import spearmanr as _sp
        dose_cm = np.array([pop.MAGNET_DOSE_CM[t] for t in ladder], float)
        dose_err = np.array(per[mname]["total"])[li]
        if len(dose_cm) >= 3:
            rr = _sp(dose_cm, dose_err)
            out[f"{k}__magnet_dose_spearman_rho"] = np.array(float(rr.statistic))
            out[f"{k}__magnet_dose_spearman_p"] = np.array(float(rr.pvalue))
            out[f"{k}__magnet_dose_n"] = np.array(len(dose_cm))
            d1 = np.diff(dose_err)
            out[f"{k}__magnet_dose_is_monotone"] = np.array(
                bool(np.all(d1 >= 0) or np.all(d1 <= 0)))
            out[f"{k}__magnet_dose_sign_changes"] = np.array(
                int(np.sum(np.diff(np.sign(d1)) != 0)))
        # --- per disturbance kind (median of the per-trial total RMSE) ---
        for kind in pop.KINDS:
            ki = [i for i, t in enumerate(trials) if pop.disturbance_kind(t) == kind]
            if not ki:
                continue
            v = np.array(per[mname]["total"])[ki]
            out[f"{k}__kind_{kind}__total_p50_over_trials"] = np.array(float(np.percentile(v, 50)))
            out[f"{k}__kind_{kind}__total_max_over_trials"] = np.array(float(np.max(v)))
            out[f"{k}__kind_{kind}__n_trials"] = np.array(len(ki))
    return out


# --------------------------------------------------------------------------
def main():
    print(f"=== 11_lab_vs_field (FAST={FAST}) ===")
    name = CACHE_NAME + ("_fast" if FAST else "")
    d = cache.cache(name, compute)

    def sc(k):
        return float(np.asarray(d[k]))

    methods = [str(x) for x in d["methods"]]
    print(f"\nspan: {str(d['span'])}\n")
    print("-- per-trial TOTAL attitude error RMSE, distribution OVER TRIALS (deg) --")
    print(f"    {'method':22s} | {'class':12s} | {'P50':>6s} {'P90':>6s} {'max':>6s} {'mean':>6s}")
    for m in methods:
        k = _safe(m)
        for cls in ("undisturbed", "disturbed"):
            if f"{k}__{cls}__total_p50_over_trials" not in d:
                continue
            print(f"    {m:22s} | {cls:12s} | "
                  f"{sc(f'{k}__{cls}__total_p50_over_trials'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_p90_over_trials'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_max_over_trials'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_mean_over_trials'):>6.2f}")

    print("\n-- pooled per-SAMPLE total error (deg): where the tail lives --")
    print(f"    {'method':22s} | {'class':12s} | {'P50':>6s} {'P90':>6s} {'P99':>6s} {'max':>7s}")
    for m in methods:
        k = _safe(m)
        for cls in ("undisturbed", "disturbed"):
            if f"{k}__{cls}__total_p50_pooled" not in d:
                continue
            print(f"    {m:22s} | {cls:12s} | "
                  f"{sc(f'{k}__{cls}__total_p50_pooled'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_p90_pooled'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_p99_pooled'):>6.2f} "
                  f"{sc(f'{k}__{cls}__total_max_pooled'):>7.2f}")

    print("\n-- the DOSE ladder: magnet attached at 1..5 cm (per-trial RMSE, deg) --")
    dose = np.asarray(d[f"{_safe(methods[0])}__magnet_dose_cm"])
    print(f"    {'method':22s} | " + " ".join(f"{c:>5.0f}cm" for c in dose) + "   metric")
    for m in methods:
        k = _safe(m)
        print(f"    {m:22s} | " + " ".join(
            f"{v:>7.2f}" for v in np.asarray(d[f'{k}__magnet_dose_total_rmse_deg'])) + "   total RMSE")
        print(f"    {'':22s} | " + " ".join(
            f"{v:>7.2f}" for v in np.asarray(d[f'{k}__magnet_dose_heading_offset_dev_deg'])
        ) + "   CONSTANT heading bias the metric aligned out")

    print("\n-- the error the aligned metric CANNOT see: |constant heading bias| (deg),")
    print("   referenced to the circular mean over the undisturbed trials --")
    print(f"    {'method':22s} | {'undisturbed P50/P90/max':>26s} | {'disturbed P50/P90/max':>26s}")
    for m in methods:
        k = _safe(m)
        u = tuple(sc(f"{k}__heading_offset_dev_undisturbed_{t}_deg") for t in ("p50", "p90", "max"))
        v = tuple(sc(f"{k}__heading_offset_dev_disturbed_{t}_deg") for t in ("p50", "p90", "max"))
        print(f"    {m:22s} | {u[0]:8.2f} {u[1]:8.2f} {u[2]:8.2f} | "
              f"{v[0]:8.2f} {v[1]:8.2f} {v[2]:8.2f}")

    print("\n-- per disturbance kind (median per-trial total RMSE, deg) --")
    for m in methods:
        k = _safe(m)
        row = []
        for kind in ["none", "tapping", "phone_vibration", "stationary_magnet",
                     "attached_magnet", "office", "mixed"]:
            key = f"{k}__kind_{kind}__total_p50_over_trials"
            row.append(f"{kind}={sc(key):.2f}" if key in d else f"{kind}=--")
        print(f"    {m:22s} | " + "  ".join(row))

    if not FAST:
        prov = {
            "unit": "Ch11 U1 (lab-vs-field gap)",
            "script": "book/code/ch11/11_lab_vs_field.py",
            "cached_arrays": f"book/figures/data/{CACHE_NAME}.npz",
            "data_source": {
                "kind": "real",
                "dataset": "BROAD, all 39 trials (Laidig et al. 2021)",
                "citation": "Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, "
                            "doi:10.3390/data6070072",
                "license": "CC-BY-4.0",
                "truth": "OptiTrack optical attitude (opt_quat, ENU)",
                "baselines": json.loads(str(d["lib_versions"])),
                "baseline_licenses": "vqf MIT",
            },
            "seed": SEED,
            "span": str(d["span"]),
            "definitions": json.loads(str(d["definitions"])),
            "params": {"mahony_kp": sc("mahony_kp"), "mahony_ki": sc("mahony_ki"),
                       "madgwick_beta": sc("madgwick_beta"),
                       "gains_source": "book/figures/data/03_benchmark.npz (Ch3 TAGP tuning)"},
            "headline_numbers": {k: float(np.asarray(d[k])) for k in sorted(d)
                                 if np.asarray(d[k]).shape == () and
                                 np.asarray(d[k]).dtype.kind in "fiu"},
            "git_commit": _git_commit(),
        }
        (FIGDATA / f"{CACHE_NAME}.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote {FIGDATA / (CACHE_NAME + '.prov.json')} "
              f"({len(prov['headline_numbers'])} headline numbers)")
    print("\nDone.")


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(CODE_DIR),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


if __name__ == "__main__":
    main()
