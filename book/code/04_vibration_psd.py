#!/usr/bin/env python3
"""Ch4 fig:sc-vibration-psd data: locate and suppress a vibration line on a REAL
vehicle segment. Produces book/figures/data/04_vibration_psd.npz.

comma2k19 is a real I-280 highway drive on a consumer IMU: road and engine energy
rides on the accelerometer. We take the PSD of a corrupted axis, find the dominant
in-band vibration line, apply the fixed second-order notch (eq:sc-notch) at that line,
and take the PSD again -- the line drops, the motion band survives, at a phase cost
near the notch the chapter quantifies.

Run:  python3 book/code/04_vibration_psd.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Reads the committed comma2k19 segment cache (offline).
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

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def compute():
    z = np.load(FIGDATA / "04_comma2k19_vehicle_seg_real.npz", allow_pickle=True)
    fs = float(z["imu_fs_hz"])
    ax = z["imu_accel_ms2"][:, 2]                       # vertical axis carries road/engine energy
    ax = ax - np.mean(ax)                               # drop DC (gravity) for the PSD
    f, p_before = C.welch_psd(ax, fs, nperseg=1024)
    # dominant in-band vibration line above the low-frequency motion band (>5 Hz)
    band = f > 5.0
    f0 = float(f[band][np.argmax(p_before[band])])
    ax_notched = C.notch_filter(ax, f0, fs, r=0.985)
    _, p_after = C.welch_psd(ax_notched, fs, nperseg=1024)
    bi = int(np.argmin(np.abs(f - f0)))
    reduction_db = float(10 * np.log10(p_before[bi] / max(p_after[bi], 1e-30)))
    return {
        # R4.18 span (Ivy, 2026-08-26). The notch frequency is DISCOVERED from this
        # one segment above a 5 Hz floor, not specified, so both the frequency and
        # the reduction are properties of this recording rather than of vehicles.
        "span": (f"REAL, ONE comma2k19 highway segment (MIT licence), segment "
                 f"{str(z['segment_id'])}: {len(ax)} samples at {fs:.0f} Hz, the "
                 f"WHOLE cached segment with nothing trimmed, VERTICAL AXIS ONLY "
                 f"(it carries the road and engine energy), DC removed so gravity "
                 f"does not dominate the PSD. **The notch frequency is DISCOVERED, "
                 f"not specified**: it is the largest PSD peak ABOVE 5 Hz "
                 f"({f0:.1f} Hz here), a floor chosen to exclude the vehicle-motion "
                 f"band, so both the line and the reduction belong to this segment "
                 f"and are not a property of vehicles in general. Welch PSD with "
                 f"nperseg = 1024, so the frequency resolution is about "
                 f"{fs / 1024.0:.2f} Hz and the line is located to that. The "
                 f"reduction is read at the single nearest PSD bin to the line, "
                 f"before versus after a fixed second-order notch (r = 0.985), so it "
                 f"is a per-bin figure and NOT the broadband change; the "
                 f"accelerometer standard deviations before and after are the "
                 f"broadband counterpart and are the honest measure of what the "
                 f"notch cost. One segment, one vehicle: nothing here supports a "
                 f"fleet or cross-vehicle claim. No seed, no injection. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_hz": fs, "segment": str(z["segment_id"]), "notch_f0_hz": f0,
        "freq_hz": f, "psd_before": p_before, "psd_after": p_after,
        "line_reduction_db": reduction_db,
        "accel_std_before": float(np.std(ax)), "accel_std_after": float(np.std(ax_notched)),
    }


def main():
    print(f"=== 04_vibration_psd (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    d = cache.cache("04_vibration_psd" + sfx, compute)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  segment {str(d['segment'])}: dominant line {f('notch_f0_hz'):.1f} Hz")
    print(f"  notch: line PSD down {f('line_reduction_db'):.1f} dB; accel std "
          f"{f('accel_std_before'):.3f} -> {f('accel_std_after'):.3f} m/s^2")
    if not FAST:
        (FIGDATA / "04_vibration_psd.prov.json").write_text(json.dumps({
            "figure": "fig:sc-vibration-psd", "script": "book/code/04_vibration_psd.py",
            "cached_arrays": "book/figures/data/04_vibration_psd.npz",
            "data_source": {"kind": "real", "dataset": f"comma2k19 {str(d['segment'])}",
                            "citation": "arXiv:1812.05752", "license": "MIT",
                            "method": "Welch PSD + fixed notch eq:sc-notch @ dominant line"},
            "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
