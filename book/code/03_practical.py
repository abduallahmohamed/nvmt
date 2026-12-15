#!/usr/bin/env python3
"""Ch3 sec:af-practical -- practical-operations resilience of the nvmt MEKF on
REAL BROAD: multi-rate magnetometer corrections and a mid-trial DROPOUT.

On one rotation trial, the 9DOF MEKF is run in four configurations against the
full-rate baseline (all real data; the decimation/dropout are DISCLOSED
per-sample injections, not fabricated measurements):

  - BASELINE      -- magnetometer at the full IMU rate.
  - DROPOUT       -- the magnetometer is withheld for a mid-trial window (fig:
                     af-dropout): heading loses its absolute reference and
                     coasts on the gyro, the heading error grows, and it
                     re-converges the moment corrections resume. Tilt still
                     tracks (the accelerometer is untouched).
  - MULTI-RATE    -- the magnetometer applied only every 6th (~48 Hz-class) and
                     every 30th (~9.5 Hz-class) sample, the rest skipped: a
                     slow, asynchronous mag stream. Attitude barely moves off
                     the baseline -- heading is a slow state, so a low mag rate
                     is fine, which is why real systems run the mag slow.

The MEKF coasts on any sample whose measurement is NaN (it simply skips that
update), so a dropout is a window of NaN mag and a multi-rate stream is a
mostly-NaN mag -- no special filter code, exactly how an asynchronous sensor
feed behaves in production. Saturation handling is left to the chapter text
(a gyro-rail detector is a separate mechanism).

Run:
    python3 book/code/03_practical.py
    NVMT_FAST=1 python3 book/code/03_practical.py
BROAD auto-downloads (CC-BY-4.0). BOOK_REFRESH_DATA=1 recomputes.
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
SEED = 20260714

TRIAL = "20_undisturbed_slow_combined_360s"
DROPOUT_START_S = 30.0        # after movement begins
DROPOUT_LEN_S = 30.0

# One constant for the FAST clip, read by `compute()` AND by the R4.18 span.
# NOTE the FAST arm here changes more than the clip: it also moves the dropout
# start and shortens the dropout, so it is a DIFFERENT EXPERIMENT rather than a
# shorter run of the same one. The span says so in as many words.
FAST_CLIP_N = 20000
FAST_DROPOUT_START_S = 5.0
FAST_DROPOUT_LEN_S = 8.0


def _qmul(a, b):
    a = np.atleast_2d(a); b = np.atleast_2d(b); n = max(len(a), len(b)); o = np.zeros((n, 4))
    o[:, 0] = a[:, 0]*b[:, 0]-a[:, 1]*b[:, 1]-a[:, 2]*b[:, 2]-a[:, 3]*b[:, 3]
    o[:, 1] = a[:, 0]*b[:, 1]+a[:, 1]*b[:, 0]+a[:, 2]*b[:, 3]-a[:, 3]*b[:, 2]
    o[:, 2] = a[:, 0]*b[:, 2]-a[:, 1]*b[:, 3]+a[:, 2]*b[:, 0]+a[:, 3]*b[:, 1]
    o[:, 3] = a[:, 0]*b[:, 3]+a[:, 1]*b[:, 2]-a[:, 2]*b[:, 1]+a[:, 3]*b[:, 0]
    return o


def _invq(q):
    q = np.atleast_2d(q).copy(); q[:, 1:] *= -1; return q


def _aligned(imu, opt, mv):
    qe = _qmul(imu, _invq(opt)); psi = 2*np.arctan2(qe[:, 3], qe[:, 0])
    m = mv & np.isfinite(psi) & np.isfinite(imu).all(axis=1)
    psi0 = np.arctan2(np.nanmean(np.sin(psi[m])), np.nanmean(np.cos(psi[m])))
    imu = _qmul(np.array([[np.cos(-psi0/2), 0, 0, np.sin(-psi0/2)]]), imu)
    q = _qmul(imu, _invq(opt))
    return q / np.linalg.norm(q, axis=1, keepdims=True)


def _heading_err_deg(imu, opt, mv):
    q = _aligned(imu, opt, mv)
    return np.rad2deg(2*np.arctan(np.abs(q[:, 3] / q[:, 0])))


def _incl_err_deg(imu, opt, mv):
    """Inclination (tilt) error -- the accelerometer keeps this bounded through
    a mag dropout, so it is the subordinate 'tilt holds while heading coasts'
    trace."""
    q = _aligned(imu, opt, mv)
    return np.rad2deg(2*np.arccos(np.clip(np.sqrt(q[:, 0]**2 + q[:, 3]**2), 0, 1)))


def compute():
    from sim.attitude import MEKF
    fetch_broad_trial(TRIAL)
    s = load_broad_trial(TRIAL)
    mv = s.truth["movement"].astype(bool)
    opt = s.truth["opt_quat_wxyz"]
    g = np.ascontiguousarray(s.gyro); a = np.ascontiguousarray(s.accel)
    m = np.ascontiguousarray(s.mag); fs = s.fs_hz
    if FAST:
        i0 = int(np.argmax(mv)); i1 = min(len(g), i0 + FAST_CLIP_N)
        g, a, m, mv, opt = g[i0:i1], a[i0:i1], m[i0:i1], mv[i0:i1], opt[i0:i1]
    n = len(g); t = np.arange(n) / fs
    t0 = float(t[mv][0])
    dstart = t0 + (DROPOUT_START_S if not FAST else FAST_DROPOUT_START_S)
    dlen = DROPOUT_LEN_S if not FAST else FAST_DROPOUT_LEN_S
    win = (t >= dstart) & (t < dstart + dlen)

    base = MEKF().run(g, a, m, fs)
    m_drop = m.astype(float).copy(); m_drop[win] = np.nan          # mag withheld in window
    drop = MEKF().run(g, a, m_drop, fs)

    def _decimate_mag(k):
        mm = m.astype(float).copy()
        keep = (np.arange(n) % k) == 0
        mm[~keep] = np.nan
        return MEKF().run(g, a, mm, fs)
    mr6 = _decimate_mag(6)
    mr30 = _decimate_mag(30)

    hb = _heading_err_deg(base, opt, mv)
    hd = _heading_err_deg(drop, opt, mv)
    h6 = _heading_err_deg(mr6, opt, mv)
    h30 = _heading_err_deg(mr30, opt, mv)
    # inclination (tilt) error: bounded through the dropout (accel corrects it)
    ib = _incl_err_deg(base, opt, mv)
    idr = _incl_err_deg(drop, opt, mv)
    valid = mv & np.isfinite(hd)

    def _p(x, p):
        return float(np.nanpercentile(x[valid], p))

    inwin = win & valid
    after = (t >= dstart + dlen) & (t < dstart + dlen + 8.0) & valid
    dropout_hd_p50 = float(np.percentile(hd[inwin], 50))
    dropout_hd_max = float(np.max(hd[inwin]))
    baseline_hd_p50 = float(np.percentile(hb[inwin], 50))
    # recovery time: after resume, first time dropout heading returns within
    # 1 deg of the baseline heading error
    rec = np.where(after & (hd <= hb + 1.0))[0]
    recovery_s = float((rec[0] / fs) - (dstart + dlen)) if len(rec) else float("nan")

    # traces cover the MOVEMENT phase only (BROAD scores that; the still lead-in
    # / tail hold the init transient and a post-trial settle that are not the
    # multi-rate/dropout story), so a whisker off the trace equals the movement-
    # phase worst-case scalar -- no ambiguity between trace-max and scalar-max.
    mvi = np.where(mv)[0]; a0, a1 = int(mvi[0]), int(mvi[-1]) + 1
    step = max(1, (a1 - a0) // 3000)
    sl = slice(a0, a1, step)
    return {
        "provenance": np.array(
            f"REAL BROAD {TRIAL} (CC-BY-4.0), nvmt MEKF 9DOF. DISCLOSED per-sample "
            f"injections: magnetometer WITHHELD (NaN) for a {dlen:.0f}s mid-trial "
            "dropout, and DECIMATED to every 6th/30th sample for the multi-rate "
            "runs. The MEKF coasts on NaN measurements (skips the update). Real "
            "gyro/accel/mag + optical truth throughout. See 03_practical.py."),
        "span": (f"ONE real BROAD trial, {TRIAL} (Laidig et al. 2021, CC-BY-4.0), "
                 "with OptiTrack truth. FOUR nvmt MEKF runs over the SAME samples "
                 "of that one trial, so the four arms are matched by construction: "
                 "a baseline with every magnetometer sample, one with the "
                 f"magnetometer WITHHELD (NaN) for a {dlen:.0f} s window starting "
                 f"{dstart - t0:.0f} s after the movement phase begins, and two "
                 "multi-rate runs keeping every 6th and every 30th magnetometer "
                 "sample. The dropout SCALARS (`dropout_hd_p50/max`, the baseline "
                 "comparison and `recovery_s`) are over samples INSIDE that window "
                 "only, and `recovery_s` is searched in the 8 s AFTER it, so "
                 "neither is a whole-record statistic; all are further restricted "
                 "to movement-phase samples with a finite dropout heading error. "
                 "The plotted SERIES cover the movement phase only, decimated to "
                 "about 3000 points, and are cut to the same span the scalars use "
                 "so a whisker off the trace equals the movement-phase worst case. "
                 + (f"FAST SMOKE ARM AND A DIFFERENT EXPERIMENT, not merely a "
                    f"shorter one: the trial is CLIPPED to the first {FAST_CLIP_N} "
                    "samples from the onset of the movement phase AND the dropout "
                    f"is moved to {FAST_DROPOUT_START_S:.0f} s in and shortened to "
                    f"{FAST_DROPOUT_LEN_S:.0f} s (against "
                    f"{DROPOUT_START_S:.0f} s / {DROPOUT_LEN_S:.0f} s on the full "
                    "arm), so the coasting interval differs and no number here is "
                    "comparable with the full arm or publishable."
                    if FAST else
                    "FULL ARM: the entire trial record as loaded, unclipped, with "
                    f"the dropout at {DROPOUT_START_S:.0f} s in for "
                    f"{DROPOUT_LEN_S:.0f} s.")
                 + " No RNG: `seed` is recorded for provenance, and the dropout "
                   "and decimation are deterministic masks rather than draws."),
        "seed": np.array(SEED), "trial": np.array(TRIAL), "fs_hz": np.array(fs),
        "t_s": t[sl],
        "hd_baseline_deg": hb[sl], "hd_dropout_deg": hd[sl],
        "hd_magrate6_deg": h6[sl], "hd_magrate30_deg": h30[sl],
        # inclination (tilt) traces -- tilt HOLDS while heading coasts
        "incl_baseline_deg": ib[sl], "incl_dropout_deg": idr[sl],
        "dropout_mask": win[sl],
        "dropout_start_s": np.array(dstart), "dropout_len_s": np.array(dlen),
        # headline scalars
        "baseline_hd_p50_deg": np.array(baseline_hd_p50),
        "dropout_hd_p50_deg": np.array(dropout_hd_p50),
        "dropout_hd_max_deg": np.array(dropout_hd_max),
        "dropout_incl_max_deg": np.array(float(np.nanmax(idr[inwin]))),   # tilt stays small
        "dropout_recovery_s": np.array(recovery_s),
        # multi-rate: P50/P90/max per rate (all over the movement phase), cache-backed
        "baseline_hd_p50_full_deg": np.array(_p(hb, 50)),
        "baseline_hd_p90_deg": np.array(_p(hb, 90)), "baseline_hd_max_deg": np.array(_p(hb, 100)),
        "magrate6_hd_p50_deg": np.array(_p(h6, 50)),
        "magrate6_hd_p90_deg": np.array(_p(h6, 90)), "magrate6_hd_max_deg": np.array(_p(h6, 100)),
        "magrate30_hd_p50_deg": np.array(_p(h30, 50)),
        "magrate30_hd_p90_deg": np.array(_p(h30, 90)), "magrate30_hd_max_deg": np.array(_p(h30, 100)),
    }


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def main():
    print(f"=== 03_practical (FAST={FAST}) ===")
    suffix = "_fast" if FAST else ""
    try:
        d = cache.cache("03_practical" + suffix, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def sc(k):
        return float(np.asarray(d[k]))

    print(f"\n  trial {str(d['trial'])}  mag dropout {sc('dropout_start_s'):.0f}-"
          f"{sc('dropout_start_s')+sc('dropout_len_s'):.0f}s")
    print("\n-- fig:af-dropout (magnetometer withheld mid-trial) --")
    print(f"  baseline heading err in the window: P50 {sc('baseline_hd_p50_deg'):.2f} deg")
    print(f"  dropout  heading err in the window: P50 {sc('dropout_hd_p50_deg'):.2f}  "
          f"max {sc('dropout_hd_max_deg'):.2f} deg (coasts on the gyro)")
    print(f"  dropout  INCLINATION (tilt) err in the window: max {sc('dropout_incl_max_deg'):.2f} deg "
          "-- tilt HOLDS (accel still corrects it) while heading coasts")
    print(f"  recovery after corrections resume: {sc('dropout_recovery_s'):.1f} s")
    print("\n-- multi-rate magnetometer (heading is a slow state -> low rate is fine) --")
    print(f"  full-rate baseline: heading P50 {sc('baseline_hd_p50_full_deg'):.2f}  P90 "
          f"{sc('baseline_hd_p90_deg'):.2f}  max {sc('baseline_hd_max_deg'):.2f} deg")
    print(f"  mag every 6th  (~48 Hz):  P50 {sc('magrate6_hd_p50_deg'):.2f}  P90 "
          f"{sc('magrate6_hd_p90_deg'):.2f}  max {sc('magrate6_hd_max_deg'):.2f} deg")
    print(f"  mag every 30th (~9.5 Hz): P50 {sc('magrate30_hd_p50_deg'):.2f}  P90 "
          f"{sc('magrate30_hd_p90_deg'):.2f}  max {sc('magrate30_hd_max_deg'):.2f} deg")

    if not FAST:
        prov = {
            "figure": ["fig:af-dropout", "fig:af-multirate"],
            "script": "book/code/03_practical.py",
            "cached_arrays": "book/figures/data/03_practical.npz",
            "data_source": {"kind": "real", "dataset": f"BROAD {TRIAL} (Laidig 2021)",
                            "citation": "Laidig et al., Data 6(7):72, 2021, doi:10.3390/data6070072",
                            "license": "CC-BY-4.0",
                            "disclosed_injection": {"mag_dropout_window_s": [sc('dropout_start_s'),
                                                    sc('dropout_start_s')+sc('dropout_len_s')],
                                                    "mag_decimation": ["every 6th", "every 30th"]},
                            "note": "nvmt MEKF coasts on NaN measurements (skips the update)"},
            "seed": SEED, "git_commit": _git()}
        (FIGDATA / "03_practical.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote provenance {FIGDATA / '03_practical.prov.json'}")
    print(f"\nCached: book/figures/data/03_practical{suffix}.npz")
    print("\nDone.")


if __name__ == "__main__":
    main()
