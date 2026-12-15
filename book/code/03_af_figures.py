#!/usr/bin/env python3
"""Ch3 concept-figure data on REAL BROAD: the 6DOF-vs-9DOF heading trade and
magnetic-disturbance rejection (fig:af-6dof-9dof, fig:af-disturbance-rejection).

Both use the tuning-free VQF reference filter (dlaidig `vqf`, MIT) so the
comparison isolates the design choice, not a tuning artefact:

  1. 03_6dof_9dof.npz -- VQF-6D vs VQF-9D heading error over a long rotation
     trial, anchored at the start. Without the magnetometer (6DOF) heading
     drifts on the gyro; with it (9DOF) heading is bounded. This is the
     magnetometer's job in one picture.

  2. 03_disturbance_rejection.npz -- VQF-9D with magnetic-disturbance rejection
     ON (default) vs OFF (`magDistRejectionEnabled=False`) through a stationary
     environmental magnet. With rejection the field-norm/inclination invariant
     break (Ch2 sec:magcal-detection) is detected and the mag update dropped, so
     heading holds; without it the filter absorbs the disturbance and heading
     swings. Real data, no injection.

Run:
    python3 book/code/03_af_figures.py
    NVMT_FAST=1 python3 book/code/03_af_figures.py
Requires `pip install vqf` (MIT). BROAD auto-downloads. BOOK_REFRESH_DATA=1 recomputes.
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
from sim.loaders import load_broad_trial, fetch_broad_trial   # noqa: E402
from sim.schema import DatasetNotFoundError              # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260713

DRIFT_TRIAL = "20_undisturbed_slow_combined_360s"       # longest, to expose 6D drift
DIST_TRIAL = "28_disturbed_stationary_magnet_A"


def _qmul(a, b):
    a = np.atleast_2d(a); b = np.atleast_2d(b); n = max(len(a), len(b)); o = np.zeros((n, 4))
    o[:, 0] = a[:, 0]*b[:, 0]-a[:, 1]*b[:, 1]-a[:, 2]*b[:, 2]-a[:, 3]*b[:, 3]
    o[:, 1] = a[:, 0]*b[:, 1]+a[:, 1]*b[:, 0]+a[:, 2]*b[:, 3]-a[:, 3]*b[:, 2]
    o[:, 2] = a[:, 0]*b[:, 2]-a[:, 1]*b[:, 3]+a[:, 2]*b[:, 0]+a[:, 3]*b[:, 1]
    o[:, 3] = a[:, 0]*b[:, 3]+a[:, 1]*b[:, 2]-a[:, 2]*b[:, 1]+a[:, 3]*b[:, 0]
    return o


def _invq(q):
    q = np.atleast_2d(q).copy(); q[:, 1:] *= -1; return q


def _heading_error_deg(imu, opt, mv, anchor):
    """Per-sample heading error (deg) after aligning the constant heading offset
    over the `anchor` window (use the trial start to expose later drift)."""
    qe = _qmul(imu, _invq(opt)); psi = 2*np.arctan2(qe[:, 3], qe[:, 0])
    m = mv & np.isfinite(psi) & anchor
    psi0 = np.arctan2(np.nanmean(np.sin(psi[m])), np.nanmean(np.cos(psi[m])))
    imu = _qmul(np.array([[np.cos(-psi0/2), 0, 0, np.sin(-psi0/2)]]), imu)
    q = _qmul(imu, _invq(opt)); q = q / np.linalg.norm(q, axis=1, keepdims=True)
    return np.rad2deg(2*np.arctan(np.abs(q[:, 3] / q[:, 0])))


# The FAST clip length lives here rather than inline in `_load` so the R4.18 span
# below cannot drift from the clip it describes: one constant, read by the code
# that does the clipping AND by the sentence that claims it.
FAST_CLIP_N = 15000


def _arm():
    """R4.18 span fragment naming WHICH SAMPLES this arm included.

    The same `compute_*` functions write both `<name>` and `<name>_fast`, so the
    span has to be built at run time or the smoke artifact would carry the full
    arm's description -- which is the exact confusion R4.18 exists to prevent."""
    if FAST:
        return (f"FAST SMOKE ARM: the trial is CLIPPED to the first {FAST_CLIP_N} "
                "samples from the onset of the movement phase. NOT comparable "
                "with the full arm and not a source for any printed number.")
    return "FULL ARM: the entire trial record as loaded, unclipped."


def _load(name):
    fetch_broad_trial(name)
    s = load_broad_trial(name)
    mv = s.truth["movement"].astype(bool)
    opt = s.truth["opt_quat_wxyz"]
    g = np.ascontiguousarray(s.gyro); a = np.ascontiguousarray(s.accel); m = np.ascontiguousarray(s.mag)
    if FAST:
        i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + FAST_CLIP_N)
        g, a, m, mv, opt = g[i0:i1], a[i0:i1], m[i0:i1], mv[i0:i1], opt[i0:i1]
    return g, a, m, mv, opt, s.fs_hz


def _dec(x, target=2500):
    step = max(1, len(x) // target); return x[::step], step


def _pct(x, v, p):
    return float(np.percentile(x[v], p))


def compute_6dof_9dof():
    from vqf import offlineVQF
    g, a, m, mv, opt, fs = _load(DRIFT_TRIAL)
    Ts = 1.0 / fs
    q9 = offlineVQF(g, a, m, Ts)["quat9D"]
    q6 = offlineVQF(g, a, m, Ts)["quat6D"]
    # anchor both on the first 15% of the movement phase, so later 6D drift shows
    n = len(g); anchor = np.zeros(n, bool)
    mv_idx = np.where(mv)[0]
    anchor[mv_idx[:max(1, len(mv_idx)//7)]] = True
    hd9 = _heading_error_deg(q9, opt, mv, anchor)
    hd6 = _heading_error_deg(q6, opt, mv, anchor)
    t = np.arange(n) / fs
    v = mv & np.isfinite(hd9)
    td, st = _dec(t)
    return {
        "provenance": np.array(
            f"REAL BROAD {DRIFT_TRIAL} (CC-BY-4.0) vs OptiTrack truth. VQF-6D vs "
            "VQF-9D heading error, anchored on the trial start so 6DOF gyro-only "
            "heading DRIFT (no mag) vs 9DOF bounded (with mag) is visible. No "
            "injection. See 03_af_figures.py."),
        "span": (f"ONE real BROAD trial, {DRIFT_TRIAL} (Laidig et al. 2021, "
                 "CC-BY-4.0), with OptiTrack truth. Both arms of the comparison "
                 "(VQF-6D and VQF-9D) are run over the SAME samples of that one "
                 "trial, so the pair is matched by construction. The p50/p90/max "
                 "SCALARS are computed over movement-phase samples with a finite "
                 "heading error (`mv & isfinite`), i.e. the still lead-in and tail "
                 "and any OptiTrack dropout are excluded. The `t_s`/`hd_*_deg` "
                 "SERIES are DECIMATED to about 2500 points for plotting, so a "
                 "maximum read off the series is not the published maximum: read "
                 f"the scalars. {_arm()} No RNG: `seed` is recorded for "
                 "provenance only and no result here depends on it."),
        "seed": np.array(SEED), "trial": np.array(DRIFT_TRIAL),
        "t_s": td, "hd_6d_deg": hd6[::st], "hd_9d_deg": hd9[::st],
        "hd_6d_p50": np.array(_pct(hd6, v, 50)), "hd_6d_p90": np.array(_pct(hd6, v, 90)),
        "hd_6d_max": np.array(float(np.max(hd6[v]))),
        "hd_9d_p50": np.array(_pct(hd9, v, 50)), "hd_9d_p90": np.array(_pct(hd9, v, 90)),
        "hd_9d_max": np.array(float(np.max(hd9[v]))),
    }


def compute_disturbance_rejection():
    from vqf import offlineVQF
    g, a, m, mv, opt, fs = _load(DIST_TRIAL)
    Ts = 1.0 / fs
    out_on = offlineVQF(g, a, m, Ts)                                  # rejection ON (default)
    out_off = offlineVQF(g, a, m, Ts, params={"magDistRejectionEnabled": False})
    q_on, q_off = out_on["quat9D"], out_off["quat9D"]
    dist_detected = np.asarray(out_on.get("magDistDetected", np.zeros(len(g)))).astype(bool)
    hd_on = _heading_error_deg(q_on, opt, mv, mv)
    hd_off = _heading_error_deg(q_off, opt, mv, mv)
    fn = np.linalg.norm(m, axis=1)
    F_ref = float(np.median(fn))
    t = np.arange(len(g)) / fs
    v = mv & np.isfinite(hd_on)
    td, st = _dec(t)
    return {
        "provenance": np.array(
            f"REAL BROAD {DIST_TRIAL} (CC-BY-4.0, stationary environmental magnet). "
            "VQF-9D magnetic-disturbance rejection ON (default) vs OFF "
            "(magDistRejectionEnabled=False). Rejection detects the field-norm/"
            "inclination break and drops the mag update; heading holds vs swings. "
            "No injection. See 03_af_figures.py."),
        "span": (f"ONE real BROAD trial, {DIST_TRIAL} (Laidig et al. 2021, "
                 "CC-BY-4.0), a stationary environmental magnet, with OptiTrack "
                 "truth. Rejection ON and OFF are two VQF-9D runs over the SAME "
                 "samples of that one trial. The p50/p90/max SCALARS and "
                 "`dist_detected_frac` are over movement-phase samples with a "
                 "finite heading error (`mv & isfinite`); `dist_detected_frac` is "
                 "the mean over the movement phase specifically. The `t_s`, "
                 "`hd_*_deg`, `field_norm_uT` and `mag_dist_detected` SERIES are "
                 "DECIMATED to about 2500 points for plotting, so the drawn "
                 "detector trace is a subsample of the one the fraction counts. "
                 f"{_arm()} No RNG: `seed` is provenance only, no result depends "
                 "on it, and the disturbance is the dataset's own, not injected."),
        "seed": np.array(SEED), "trial": np.array(DIST_TRIAL),
        "t_s": td, "hd_on_deg": hd_on[::st], "hd_off_deg": hd_off[::st],
        "field_norm_uT": fn[::st], "F_ref_uT": np.array(F_ref),
        "mag_dist_detected": dist_detected[::st],
        "dist_detected_frac": np.array(float(dist_detected[mv].mean())),
        "hd_on_p50": np.array(_pct(hd_on, v, 50)), "hd_on_p90": np.array(_pct(hd_on, v, 90)),
        "hd_on_max": np.array(float(np.max(hd_on[v]))),
        "hd_off_p50": np.array(_pct(hd_off, v, 50)), "hd_off_p90": np.array(_pct(hd_off, v, 90)),
        "hd_off_max": np.array(float(np.max(hd_off[v]))),
    }


def _heading_offset(imu, opt, mask):
    qe = _qmul(imu, _invq(opt)); psi = 2*np.arctan2(qe[:, 3], qe[:, 0])
    m = mask & np.isfinite(psi)
    return np.arctan2(np.nanmean(np.sin(psi[m])), np.nanmean(np.cos(psi[m])))


def _total_error_deg_offset(imu, opt, psi0):
    """Total attitude error (deg) after removing a GIVEN constant heading
    offset psi0 (so cold-start inits share one alignment and their transients
    are comparable)."""
    imu = _qmul(np.array([[np.cos(-psi0/2), 0, 0, np.sin(-psi0/2)]]), imu)
    q = _qmul(imu, _invq(opt)); q = q / np.linalg.norm(q, axis=1, keepdims=True)
    return np.rad2deg(2*np.arccos(np.clip(np.abs(q[:, 0]), 0, 1)))


COLDSTART_TRIAL = "01_undisturbed_slow_rotation_A"


# A DISCLOSED "no prior knowledge" cold init: a 120 deg rotation about [1,1,1].
# (On BROAD an identity init is coincidentally good -- every trial starts with
# the device held roughly level facing the same way, ~3-10 deg from identity --
# so identity shows no cold-start; a deliberately-wrong seed is the honest demo.)
Q_COLD_INIT = np.array([0.5, 0.5, 0.5, 0.5])


def compute_coldstart():
    """MEKF cold-start: an analytic TRIAD init (quat_from_acc_mag on the first
    sample) vs a DELIBERATELY-WRONG init (a disclosed 120 deg rotation standing
    in for 'no prior orientation knowledge'), on the SAME log. The init
    sensitivity is the DISAGREEMENT between the two estimates over time,
    angle(q_cold(t), q_triad(t)): it starts ~120 deg and washes out as the cold
    run converges onto the same trajectory -- the cold-start cost. The TRIAD
    run's error vs OptiTrack (aligned) confirms the analytic init is accurate
    from the first sample. One trial, our MEKF.

    Why not an identity init: on BROAD the identity quaternion is coincidentally
    a GOOD seed (all trials start ~level facing the same heading), so it shows
    no convergence -- hence the disclosed wrong init."""
    from sim.attitude import MEKF
    g, a, m, mv, opt, fs = _load(COLDSTART_TRIAL)
    # A good init starts CONFIDENT (default small P0); a cold start must start
    # UNCERTAIN (large attitude P0), which is the principled setup and lets the
    # high early gain pull the wrong init in fast.
    p0_cold = (90.0 * np.pi / 180) ** 2
    q_triad = MEKF().run(g, a, m, fs)                              # analytic TRIAD init, confident
    q_cold = MEKF(q_init=Q_COLD_INIT, P0_att=p0_cold).run(g, a, m, fs)   # wrong init, uncertain
    n = len(g); t = np.arange(n) / fs
    fin = np.isfinite(opt).all(axis=1)
    # init disagreement = angle between the two estimates (no truth alignment needed)
    qd = _qmul(q_cold, _invq(q_triad))
    qd = qd / np.linalg.norm(qd, axis=1, keepdims=True)
    disagree = np.rad2deg(2 * np.arccos(np.clip(np.abs(qd[:, 0]), 0, 1)))
    # TRIAD accuracy vs truth (aligned over the whole finite-truth span)
    psi0 = _heading_offset(q_triad, opt, fin)
    err_triad = _total_error_deg_offset(q_triad, opt, psi0)
    # convergence time: first sample the disagreement drops below 5 deg
    below = disagree < 5.0
    conv_s = float(np.argmax(below) / fs) if np.any(below) else float("nan")
    tmax = float(t.max())
    win = t <= min(20.0, tmax)
    idx = np.where(win)[0]; step = max(1, len(idx) // 1500); sel = idx[::step]
    fv = fin & win
    return {
        "provenance": np.array(
            f"REAL BROAD {COLDSTART_TRIAL} (CC-BY-4.0). nvmt MEKF cold-start: "
            "analytic TRIAD init vs a DISCLOSED deliberately-wrong init (120 deg "
            "rotation, standing in for no prior orientation knowledge -- an "
            "identity init is coincidentally good on BROAD). Init sensitivity = "
            "angle between the two estimates over time (washes out as the cold "
            "init converges); TRIAD-vs-OptiTrack error confirms the analytic init "
            "is accurate from t=0. See 03_af_figures.py."),
        "span": (f"ONE real BROAD trial, {COLDSTART_TRIAL} (Laidig et al. 2021, "
                 "CC-BY-4.0), with OptiTrack truth. TWO nvmt MEKF runs over the "
                 "SAME samples of that one trial: an analytic TRIAD init with the "
                 "default confident P0, and a DISCLOSED deliberately-wrong init "
                 "(120 deg about [1,1,1], q=[.5,.5,.5,.5]) with an uncertain "
                 "90 deg attitude P0. `init_disagreement_deg` is the angle BETWEEN "
                 "THE TWO ESTIMATES and uses no truth at all, so OptiTrack "
                 "dropouts do not gate it; `err_triad_vs_truth_deg` does use truth "
                 "and its heading offset is aligned over the whole finite-truth "
                 "span. `conv_s` is the first sample the disagreement falls below "
                 "5 deg, over the whole record. THE PLOTTED WINDOW IS NOT THE "
                 "SCORED POPULATION: the `t_s`/`*_deg` series cover only the first "
                 "min(20 s, trial length) and are decimated to about 1500 points, "
                 f"while the scalars are over the record. {_arm()} No RNG: `seed` "
                 "is provenance only and the wrong init is a fixed disclosed "
                 "constant, not a drawn one."),
        "seed": np.array(SEED), "trial": np.array(COLDSTART_TRIAL), "fs_hz": np.array(fs),
        "cold_init_quat": Q_COLD_INIT,
        "t_s": t[sel],
        "init_disagreement_deg": disagree[sel],           # cold-vs-TRIAD estimate angle
        "err_triad_vs_truth_deg": err_triad[sel],
        "cold_init_disagreement_deg": np.array(float(disagree[0])),
        "converge_5deg_s": np.array(conv_s),
        "triad_err_p50_deg": np.array(float(np.percentile(err_triad[fv], 50))),
    }


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def _prov(fig, name, trial, note):
    p = FIGDATA / f"{name}.prov.json"
    p.write_text(json.dumps({
        "figure": fig, "script": "book/code/03_af_figures.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": {"kind": "real", "dataset": f"BROAD {trial} (Laidig 2021)",
                        "citation": "Laidig et al., Data 6(7):72, 2021, doi:10.3390/data6070072",
                        "license": "CC-BY-4.0", "baseline": "vqf 2.1.2 (MIT)", "note": note},
        "seed": SEED, "git_commit": _git()}, indent=2))
    print(f"wrote provenance {p}")


def main():
    print(f"=== 03_af_figures (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""
    try:
        d6 = cache.cache("03_6dof_9dof" + suffix, compute_6dof_9dof)
        dd = cache.cache("03_disturbance_rejection" + suffix, compute_disturbance_rejection)
        dc = cache.cache("03_coldstart" + suffix, compute_coldstart)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def sc(d, k):
        return float(np.asarray(d[k]))

    print(f"\n-- fig:af-6dof-9dof ({str(d6['trial'])}) heading error --")
    print(f"  6DOF (no mag): P50 {sc(d6,'hd_6d_p50'):.2f}  P90 {sc(d6,'hd_6d_p90'):.2f}  "
          f"max {sc(d6,'hd_6d_max'):.1f} deg  (drifts on the gyro)")
    print(f"  9DOF (+mag)  : P50 {sc(d6,'hd_9d_p50'):.2f}  P90 {sc(d6,'hd_9d_p90'):.2f}  "
          f"max {sc(d6,'hd_9d_max'):.1f} deg  (bounded)")

    print(f"\n-- fig:af-disturbance-rejection ({str(dd['trial'])}) heading error --")
    print(f"  rejection ON : P50 {sc(dd,'hd_on_p50'):.2f}  P90 {sc(dd,'hd_on_p90'):.2f}  "
          f"max {sc(dd,'hd_on_max'):.1f} deg  ({100*sc(dd,'dist_detected_frac'):.0f}% flagged disturbed)")
    print(f"  rejection OFF: P50 {sc(dd,'hd_off_p50'):.2f}  P90 {sc(dd,'hd_off_p90'):.2f}  "
          f"max {sc(dd,'hd_off_max'):.1f} deg  (absorbs the disturbance)")

    print(f"\n-- fig:af-coldstart ({str(dc['trial'])}) MEKF init sensitivity --")
    print(f"  DISCLOSED wrong init (120 deg) vs analytic TRIAD: starts "
          f"{sc(dc,'cold_init_disagreement_deg'):.1f} deg apart, washes out to <5 deg in "
          f"{sc(dc,'converge_5deg_s'):.2f} s (the cold-start cost)")
    print(f"  analytic TRIAD init accuracy vs OptiTrack (aligned): P50 {sc(dc,'triad_err_p50_deg'):.2f} deg "
          "-- good from t=0 (this is now correct after the quat_from_acc_mag convention fix)")

    if not FAST:
        _prov("fig:af-6dof-9dof", "03_6dof_9dof", DRIFT_TRIAL,
              "VQF-6D vs VQF-9D heading error, start-anchored")
        _prov("fig:af-disturbance-rejection", "03_disturbance_rejection", DIST_TRIAL,
              "VQF-9D magDistRejection ON vs OFF")
        _prov("fig:af-coldstart", "03_coldstart", COLDSTART_TRIAL,
              "nvmt MEKF TRIAD init vs identity init, total error vs time")
    print(f"\nCached: book/figures/data/03_6dof_9dof{suffix}.npz, "
          f"03_disturbance_rejection{suffix}.npz, 03_coldstart{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
