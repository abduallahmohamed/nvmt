#!/usr/bin/env python3
"""Ch4 fig:sc-transients data: the Hampel impulse detector/repair on a REAL tapped
inertial recording (BROAD tap trial). Produces book/figures/data/04_transients.npz.

BROAD `24_disturbed_tapping_A` is finger-tapping during rotation: real ~16 g accel
impulses riding on ordinary rotational motion. The Hampel filter (eq:sc-hampel) flags
the impulse samples as robust outliers and repairs them by the local median, leaving
the surrounding motion untouched -- the inertial analog of Ch2's magnetometer gate.

Run:  python3 book/code/04_transients.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Requires BROAD (auto-fetch, CC-BY-4.0).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, conditioning as C, metrics    # noqa: E402
from sim.loaders import load_broad_trial               # noqa: E402
from sim.schema import DatasetNotFoundError            # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
TRIAL = "24_disturbed_tapping_A"


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def compute():
    s = load_broad_trial(TRIAL, movement_only=True)
    fs = s.fs_hz
    accel, gyro = s.accel, s.gyro
    # short window (~17 ms) matched to the millisecond tap, conservative threshold: the
    # median tracks the sustained rotation, so only the brief high-energy impulse trips
    # the detector. On this aggressive tapping-during-rotation trial a small residue of
    # fast single-axis motion still flags (the n_sigma tradeoff the chapter names).
    rep_a, mask_a = C.hampel(accel, k=5, n_sigma=6.0)
    rep_g, mask_g = C.hampel(gyro, k=5, n_sigma=6.0)
    imp = (mask_a | mask_g).any(axis=1)
    # non-naive: how far the repaired trace sits below the raw at the impulses
    anorm = np.linalg.norm(accel, axis=1)
    sp = metrics.summarize(anorm[imp]) if imp.any() else None
    # a ~3 s window centered on the strongest tap, for the figure
    peak = int(np.argmax(anorm))
    w = int(1.5 * fs)
    i0, i1 = max(peak - w, 0), min(peak + w, len(accel))
    return {
        # R4.18 span (Ivy, 2026-08-26). The statistics and the plotted traces come
        # from DIFFERENT populations here: detection runs over the whole gated trial,
        # the arrays are a 3 s window around one tap. Confusing them would make the
        # impulse fraction look enormously higher than it is.
        "span": (f"REAL, ONE BROAD trial: {TRIAL} (Laidig et al. 2021, CC-BY-4.0), "
                 f"finger-tapping during rotation, **GATED to the MOVEMENT phase** by "
                 f"the loader ({int(len(accel))} samples at {fs:.1f} Hz). TWO "
                 f"POPULATIONS IN ONE CACHE: every published COUNT and FRACTION "
                 f"(n_impulse_total, impulse_frac_pct, the accel-at-impulse "
                 f"percentiles, the raw maximum) is computed over that WHOLE gated "
                 f"trial, while the stored TRACES are a {2 * w / fs:.1f} s window "
                 f"centred on the single strongest tap, chosen by peak "
                 f"|accel|. Do not compute a rate from the traces. Detection is a "
                 f"Hampel filter with half-width k=5 (about "
                 f"{11.0 / fs * 1000.0:.0f} ms) at n_sigma=6.0 on accel and gyro "
                 f"independently, a sample counting as impulsive if EITHER triad "
                 f"flags ANY axis; the threshold is deliberately conservative so the "
                 f"sustained rotation stays in the median, and on this aggressive "
                 f"trial a residue of fast single-axis motion still flags, which is "
                 f"the n_sigma tradeoff the chapter names rather than a defect. "
                 f"Nothing is injected: the taps are physically real. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_hz": float(fs), "trial": TRIAL,
        "t_s": (np.arange(i0, i1) - i0) / fs,
        "accel_raw": accel[i0:i1], "accel_repaired": rep_a[i0:i1],
        "gyro_raw": gyro[i0:i1], "gyro_repaired": rep_g[i0:i1],
        "impulse_mask": imp[i0:i1],
        "n_impulse_total": int(imp.sum()), "n_samples": int(len(accel)),
        "impulse_frac_pct": float(100 * imp.sum() / len(accel)),
        "accel_max_raw_ms2": float(anorm.max()),
        "accel_at_impulse_p50": float(sp.p50) if sp else 0.0,
        "accel_at_impulse_max": float(sp.max) if sp else 0.0,
    }


def main():
    print(f"=== 04_transients (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    try:
        d = cache.cache("04_transients" + sfx, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  trial {str(d['trial'])}: {int(f('n_impulse_total'))} impulse samples flagged "
          f"({f('impulse_frac_pct'):.2f}% of {int(f('n_samples'))})")
    print(f"  raw |a| max {f('accel_max_raw_ms2'):.1f} m/s^2 (~{f('accel_max_raw_ms2')/9.81:.0f} g); "
          f"repaired to local median at every flagged sample")
    print(f"  window: {len(d['t_s'])} samples around the strongest tap")
    if not FAST:
        (FIGDATA / "04_transients.prov.json").write_text(json.dumps({
            "figure": "fig:sc-transients", "script": "book/code/04_transients.py",
            "cached_arrays": "book/figures/data/04_transients.npz",
            "data_source": {"kind": "real", "dataset": f"BROAD {TRIAL} (Laidig 2021)",
                            "citation": "doi:10.3390/data6070072", "license": "CC-BY-4.0",
                            "method": "Hampel eq:sc-hampel, k=7 n_sigma=4"},
            "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
