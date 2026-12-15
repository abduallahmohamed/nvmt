#!/usr/bin/env python3
"""Ch4 fig:sc-clipping data: rail detection + short-gap reconstruction on a real
accelerometer trace with DOCUMENTED-SYNTHETIC clipping injected (no commercial-safe
real saturated dataset). Produces book/figures/data/04_clipping.npz.

A real BROAD accelerometer window supplies the true motion (including a genuine peak).
We clip it at a full-scale rail below the peak, then: detect the rail (|x| ~ a_FS +
flat-top run), spline-reconstruct the SHORT clip (recovers the peak), and flag a
deliberately LONG saturated stretch as unrecoverable rather than fabricate it. The
recovered-vs-true peak error is reported non-naively. The clipping is synthetic and
disclosed; the underlying trace is real.

Run:  python3 book/code/04_clipping.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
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
from sim import cache, conditioning as C              # noqa: E402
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
TRIAL = "15_undisturbed_fast_translation_A"            # real, strong accel peaks, no taps


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def compute():
    s = load_broad_trial(TRIAL, movement_only=True)
    fs = s.fs_hz
    ax = s.accel[:, 0]
    # a 4 s window around the strongest excursion of this axis
    peak_i = int(np.argmax(np.abs(ax)))
    w = int(2.0 * fs)
    i0, i1 = max(peak_i - w, 0), min(peak_i + w, len(ax))
    x = ax[i0:i1].copy()
    t = (np.arange(len(x))) / fs
    # rail from the ORIGINAL natural peak, so the natural peak saturates in a SHORT
    # (~13-sample) run the spline can honestly recover.
    a_fs = 0.90 * np.max(np.abs(x))
    # DOCUMENTED-SYNTHETIC over-range: BOTH clip events are cases where the TRUE signal
    # genuinely EXCEEDS the rail (a real over-range the sensor cannot represent), NOT a
    # stuck rail. The short one is the natural peak; the long one is an injected smooth
    # sustained excursion (~0.3 s) reaching ~1.5x the rail in a separate region.
    c_idx = int(0.20 * len(x))                          # centre of the long excursion
    sig = 0.16 * fs                                      # wide enough to stay over-range ~0.3 s
    bump = 1.7 * a_fs * np.exp(-((np.arange(len(x)) - c_idx) ** 2) / (2 * sig ** 2))
    bump[bump < 0.04 * a_fs] = 0.0                       # localize it
    true = x + bump                                      # the true signal now rises above the rail
    clipped = np.clip(true, -a_fs, a_fs)                 # genuine over-range clipping
    rail = C.detect_rail(clipped, a_fs, min_run=3)
    # clamp=False PINS THE LEGACY (unguarded) INFILL. `reconstruct_gaps` now defaults to
    # clamp=True (hold a fill at/beyond the railed magnitude it replaced), but fig:sc-clipping
    # panel (c) EXISTS to print the unclamped failure the chapter then argues against: over the
    # first rail run the spline comes back INSIDE the rail (9 of 20 infilled samples do), where
    # it is worse than the railed sample. Flipping this to True would erase the figure's subject
    # and change the committed cache. Keep it False so 04_clipping.npz stays reproducible.
    recon, rec, unr = C.reconstruct_gaps(clipped, rail, max_gap=int(0.07 * fs), clamp=False)
    # peak recovery on the SHORT clip (the natural peak): compare the reconstruction to
    # the TRUE value in the reconstructed region (not the global max, which is the long bump).
    true_peak = float(np.max(np.abs(true[rec]))) if rec.any() else float(np.max(np.abs(x)))
    recon_peak = float(np.max(np.abs(recon[rec]))) if rec.any() else a_fs
    clipped_peak = float(a_fs)
    return {
        # R4.18 span (Ivy, 2026-08-26). The rail is not a datasheet limit, it is set
        # FROM the window's own peak, and one of the two clip events is injected. Both
        # facts decide what the recovery percentage means, and neither is inferable
        # from the arrays.
        "span": (f"REAL CARRIER, DOCUMENTED-SYNTHETIC CLIPPING (no commercial-safe "
                 f"real saturated inertial dataset exists). Carrier: a "
                 f"{2 * w / fs:.1f} s window ({len(x)} samples at {fs:.1f} Hz) of "
                 f"BROAD {TRIAL} (Laidig et al. 2021, CC-BY-4.0), movement-gated, "
                 f"centred on the strongest excursion of ONE axis (x). **The "
                 f"full-scale rail is DERIVED FROM THIS WINDOW, at 0.90 of its own "
                 f"natural peak ({a_fs:.2f} m/s^2), not from any part's datasheet**, "
                 f"chosen so the natural peak saturates in a short run a spline can "
                 f"honestly recover. TWO CLIP EVENTS OF DIFFERENT PROVENANCE: the "
                 f"SHORT one is the carrier's own natural peak crossing that rail, "
                 f"and the LONG one is an INJECTED smooth Gaussian excursion of about "
                 f"0.3 s reaching ~1.5x the rail, placed away from it. Both are "
                 f"genuine OVER-RANGE (the true signal exceeds the rail), never a "
                 f"stuck rail. **The published peak-recovery error is scored ONLY "
                 f"over the reconstructed region**, i.e. the short event, against "
                 f"injected-plus-carrier truth; the long event is the refusal case "
                 f"and is excluded from that number by construction, so the "
                 f"percentage is 'how well a recoverable gap recovers', not an "
                 f"average over both. Reconstruction refuses any gap longer than "
                 f"{int(0.07 * fs)} samples ({0.07 * 1000:.0f} ms). No seed: the "
                 f"injection is deterministic. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_hz": float(fs), "trial": TRIAL, "a_fs_ms2": float(a_fs),
        "t_s": t, "true": true, "clipped": clipped, "reconstructed": recon,
        "rail_mask": rail, "reconstructed_mask": rec, "unrecoverable_mask": unr,
        "true_peak_ms2": true_peak, "clipped_peak_ms2": clipped_peak,
        "recovered_peak_ms2": recon_peak,
        "long_excursion_true_peak_ms2": float(np.max(np.abs(true[unr]))) if unr.any() else 0.0,
        "peak_recovery_err_ms2": float(abs(recon_peak - true_peak)),
        "peak_recovery_err_pct": float(100 * abs(recon_peak - true_peak) / true_peak),
        "n_reconstructed": int(rec.sum()), "n_unrecoverable": int(unr.sum()),
    }


def main():
    print(f"=== 04_clipping (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    try:
        d = cache.cache("04_clipping" + sfx, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  trial {str(d['trial'])}: rail at {f('a_fs_ms2'):.1f} m/s^2")
    print(f"  short clip: true peak {f('true_peak_ms2'):.1f}, clipped to {f('clipped_peak_ms2'):.1f}, "
          f"spline recovered {f('recovered_peak_ms2'):.1f} m/s^2 "
          f"(err {f('peak_recovery_err_pct'):.1f}%)")
    print(f"  reconstructed {int(f('n_reconstructed'))} samples; "
          f"flagged {int(f('n_unrecoverable'))} unrecoverable (long stretch, not fabricated)")
    split = C.inside_rail_split(d["clipped"], d["reconstructed"], d["reconstructed_mask"],
                                d["true"], d["t_s"])
    print(f"  inside the rail: {split['n_inside_rail']} of {split['n_reconstructed']} infilled samples "
          f"(per run: {[(r['n_inside_rail'], r['n_reconstructed']) for r in split['runs']]})")
    if not FAST:
        # MERGE into the committed sidecar so fields added by other passes survive.
        _p = FIGDATA / "04_clipping.prov.json"
        _old = json.loads(_p.read_text()) if _p.exists() else {}
        _old.update({
            "figure": "fig:sc-clipping", "script": "book/code/04_clipping.py",
            "cached_arrays": "book/figures/data/04_clipping.npz",
            "data_source": {"kind": "real+synthetic",
                            "dataset": f"BROAD {TRIAL} (real trace)", "license": "CC-BY-4.0",
                            "synthetic": "clipping injected (documented-synthetic; no commercial-safe "
                                         "real saturated dataset) -- disclose 'synthetic clipping' in caption",
                            "method": "rail detect + short-gap cubic-spline reconstruction"},
            "git_commit": _git()})
        # ONE evaluator: sim.conditioning.inside_rail_split (the figure sidecar quotes the same).
        _old.setdefault("headline_numbers", {})["inside_rail_split"] = split
        _p.write_text(json.dumps(_old, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
