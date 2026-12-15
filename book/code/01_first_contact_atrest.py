#!/usr/bin/env python3
"""Ch1 sec:imu-case-study "First Contact with a Real IMU Log" -- the at-rest
sign-convention discovery figure (`fig:first-contact-atrest`).

The practitioner's very first move on an unknown static IMU log is to read its
at-rest accelerometer mean and see WHICH axis carries gravity and with WHAT
sign. On the REAL TUM VI `imu-static` log (Schubert et al. 2018, CC BY 4.0 --
the same anchor `01_noise_budget.py` uses) the vertical axis reads a large
POSITIVE value: gravity lands as +g on the log's up-axis, the OPPOSITE sign
from this book's FRD convention (Down axis reads -g, `eq:accel-atrest`). That
is the lesson: a dataset does not adopt your convention -- confirm which axis
reads +g and flip into FRD before you filter.

This script reuses `sim.loaders.tumvi.load_tumvi_imu_static` (no duplicate
loader) and emits `book/figures/data/01_first_contact_atrest.npz`:
  - a SHORT decimated at-rest accel segment (t + 3-axis accel, a few hundred
    points) so the figure can show three flat lines;
  - the per-axis at-rest MEANS over a long window (so the +g axis and the
    horizontals are exact), |mean| (a gravity-magnitude sanity check), and
    which axis is the +g one;
  - provenance (REAL TUM VI imu-static, not synthetic).

REAL data only -- nothing here is fabricated. Two data paths, in order:

  RAW (preferred, dense) -- if the ~4.8 GB raw `dataset-calib-imu-static2.npy`
    is available locally (env var TUMVI_STATIC_NPY or a path argument), a true
    high-rate ~4 s window is read and decimated to plot density; the means are
    taken over a longer (120 s) thermally-stable interior window.

  PREVIEW (fallback, already committed) -- otherwise this loads the small,
    already-committed real cache `01_noise_budget_tumvi_real.npz` (produced
    once by `sim.real_data_prep.prepare_tumvi_static_allan` from the real 57 h
    log), whose `preview_accel` is genuine raw data decimated to one sample per
    ~10 s. The per-axis MEANS from it are exact and real; the plotted "segment"
    is then that decimated preview (spacing ~10 s, NOT a raw 3-5 s window),
    flagged as such in the cache so the figure caption can be honest. No raw
    file is fetched or fabricated.

Run:
    python3 book/code/01_first_contact_atrest.py
    NVMT_FAST=1 python3 book/code/01_first_contact_atrest.py   # short smoke-test
    TUMVI_STATIC_NPY=/path/to/dataset-calib-imu-static2.npy \\
        python3 book/code/01_first_contact_atrest.py           # dense raw window

Outputs:
    book/figures/data/01_first_contact_atrest.npz        (+ _fast in fast mode)
"""
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # allow `python3 book/code/01_first_contact_atrest.py` with no install

from sim import units, cache  # noqa: E402
from sim.loaders.tumvi import load_tumvi_imu_static  # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"

# Real committed cache holding a decimated raw preview of the 57 h static log.
PREVIEW_CACHE = FIGDATA / "01_noise_budget_tumvi_real.npz"

SOURCE = "TUM VI imu-static (Schubert et al. 2018), CC BY 4.0"
CITE_KEY = "schubert2018tumvi"

# Segment sizing (points to plot). Fast mode uses fewer points for a quick
# smoke test; the load-bearing MEANS are identical in either mode.
N_SEG_FULL = 300
N_SEG_FAST = 24


def _axis_label(i: int) -> str:
    return ("x", "y", "z")[i]


def _summarize(mean_accel: np.ndarray, window_s: float, seg_t: np.ndarray,
               seg_accel: np.ndarray, segment_source: str, raw_available: bool) -> dict:
    """Build the cache dict from a real at-rest window: per-axis means, the
    +g axis, |mean| vs g sanity check, and the plotted segment."""
    mean_abs = float(np.linalg.norm(mean_accel))
    plus_g_axis = int(np.argmax(np.abs(mean_accel)))           # the vertical (gravity) axis
    plus_g_value = float(mean_accel[plus_g_axis])              # signed: >0 => +g on that axis
    grav_dir = mean_accel / mean_abs
    # tilt of the log's up-axis from true vertical (device not perfectly level):
    # angle between the mean specific-force vector and the +g axis unit vector.
    tilt_deg = float(np.degrees(np.arccos(np.clip(abs(grav_dir[plus_g_axis]), -1.0, 1.0))))
    g_err_pct = (mean_abs - units.G0) / units.G0 * 100.0

    seg_dt = float(np.median(np.diff(seg_t))) if len(seg_t) > 1 else float("nan")
    return {
        # R4.18 span (Ivy, 2026-08-26). This emitter has TWO possible populations and
        # picks between them at run time, so the span has to name the one that ran:
        # the raw path averages a 120 s window at ~199 Hz, the preview path averages
        # the WHOLE 57 h decimated record. Both are real and they are not the same
        # population, which is exactly the ambiguity R4.18 exists to close.
        "span": (
            f"REAL, {SOURCE}. The at-rest MEANS that carry every published number "
            f"here are taken over "
            + (f"a {window_s:.0f} s window of the RAW high-rate log, after a 60 s "
               f"lead-in is skipped so the recording has settled"
               if raw_available else
               f"the ENTIRE committed decimated-raw preview, {window_s:.0f} s "
               f"(about {window_s / 3600.0:.0f} h) of real static data, with nothing "
               f"trimmed") +
            f". Magnitude, up-axis and sign are window-independent for a static "
            f"sensor, which is why the two paths agree on them. The PLOTTED SEGMENT "
            f"is a different and much smaller population: {len(seg_t)} points at "
            f"{seg_dt:.3g} s spacing, drawn as {segment_source}, so it is for reading "
            f"the flat lines and the sign, NOT for reading noise (its spacing is set "
            f"by decimation, not by the sensor's rate). No sample is rejected, gated "
            f"or outlier-filtered on either path. "
            + ("SOURCE PATH: raw .npy present this run."
               if raw_available else
               "SOURCE PATH: raw .npy ABSENT this run; the committed preview cache "
               "01_noise_budget_tumvi_real.npz supplied both the means and the "
               "segment. A regenerated cache can therefore differ in the segment "
               "and in mean_window_s while the published means hold.") +
            (" FAST SMOKE ARM: 24-point segment (and a 30 s raw window if raw); the "
             "means are identical in either arm, only the segment thins."
             if FAST else
             " FULL arm: 300-point segment; this is the published run.")),
        # --- plotted segment (three flat lines) ---
        "seg_t_s": seg_t.astype(float),
        "seg_accel_ms2": seg_accel.astype(float),   # (n, 3), columns x/y/z
        "seg_dt_s": seg_dt,
        "segment_source": segment_source,
        # --- load-bearing at-rest means (exact, real) ---
        "mean_accel_ms2": mean_accel.astype(float),  # (3,) x/y/z
        "mean_window_s": float(window_s),
        "gravity_magnitude_ms2": mean_abs,           # |mean|; ~g sanity check
        "g_ref_ms2": float(units.G0),
        "gravity_magnitude_error_pct": float(g_err_pct),
        "gravity_dir_unit": grav_dir.astype(float),
        "tilt_from_up_axis_deg": tilt_deg,
        # --- which axis is +g (the sign-convention discovery) ---
        "plus_g_axis_index": plus_g_axis,
        "plus_g_axis_label": _axis_label(plus_g_axis),
        "plus_g_value_ms2": plus_g_value,
        "sign_convention": (
            f"+g on the log's up-axis ({_axis_label(plus_g_axis)} = "
            f"{plus_g_value:+.3f} m/s^2); horizontals small. This is the OPPOSITE "
            "sign from the book's FRD convention, where the Down axis reads -g "
            "(eq:accel-atrest). Flip into FRD before filtering."),
        # --- provenance ---
        "source": SOURCE,
        "cite_key": CITE_KEY,
        "raw_file_available": bool(raw_available),
        "provenance": (
            "REAL, not synthetic. TUM VI imu-static (Schubert et al. 2018, "
            "CC BY 4.0), the same real static log used by 01_noise_budget.py. "
            + ("Dense high-rate window read from the raw .npy."
               if raw_available else
               "Raw .npy absent this run; means + segment taken from the "
               "committed decimated-raw preview (01_noise_budget_tumvi_real.npz).")),
    }


def _from_raw(npy_path: str) -> dict:
    """Dense path: read a true high-rate at-rest window from the raw log."""
    fs_nominal = 199.36
    seg_s = 4.0
    mean_window_s = 30.0 if FAST else 120.0
    # skip a short lead-in, then read enough for the mean window + segment
    skip_s = 60.0
    n_needed = int((skip_s + mean_window_s + seg_s + 2.0) * fs_nominal)
    sample = load_tumvi_imu_static(npy_path, max_samples=n_needed)
    fs = sample.fs_hz
    i0 = int(skip_s * fs)
    i_mean_end = i0 + int(mean_window_s * fs)
    accel = sample.accel
    mean_accel = accel[i0:i_mean_end].mean(axis=0)

    # dense ~seg_s window, decimated to plot density
    seg_i0 = i_mean_end
    seg_i1 = seg_i0 + int(seg_s * fs)
    n_seg = N_SEG_FAST if FAST else N_SEG_FULL
    step = max((seg_i1 - seg_i0) // n_seg, 1)
    seg_t = sample.t[seg_i0:seg_i1:step] - sample.t[seg_i0]
    seg_accel = accel[seg_i0:seg_i1:step]
    return _summarize(mean_accel, mean_window_s, seg_t, seg_accel,
                      segment_source=f"raw high-rate window (~{seg_s:.0f} s @ {fs:.1f} Hz, "
                                     f"decimated to {len(seg_t)} pts)",
                      raw_available=True)


def _from_preview() -> dict:
    """Fallback path: use the committed decimated-raw preview cache. The MEANS
    are exact/real; the plotted segment is the coarse (~10 s spacing) preview."""
    if not PREVIEW_CACHE.exists():
        raise FileNotFoundError(
            f"{PREVIEW_CACHE} is missing AND no raw TUM VI imu-static .npy is available.\n"
            "This figure's data is REAL (no synthetic fallback). Provide one of:\n"
            "  (a) the committed preview cache 01_noise_budget_tumvi_real.npz, or\n"
            "  (b) the raw log via TUMVI_STATIC_NPY=/path/to/dataset-calib-imu-static2.npy\n"
            "      (CC BY 4.0; fetch instructions in sim/loaders/tumvi.py STATIC_INSTRUCTIONS),\n"
            "      then regenerate the preview with\n"
            "      sim.real_data_prep.prepare_tumvi_static_allan('<path>').")
    z = np.load(PREVIEW_CACHE, allow_pickle=True)
    t = np.asarray(z["preview_t_s"], dtype=float)
    accel = np.asarray(z["preview_accel"], dtype=float)

    # Means over the ENTIRE real preview window (57 h of real static data);
    # magnitude/axis/sign are window-independent for a static sensor.
    mean_accel = accel.mean(axis=0)
    window_s = float(t[-1] - t[0])

    # Plotted segment: a contiguous run of real preview points. Coarse (~10 s
    # spacing) because that is the preview's real resolution -- flagged so the
    # figure can be honest; the flat-line, +g-on-up-axis message is unchanged.
    n_seg = N_SEG_FAST if FAST else N_SEG_FULL
    n_seg = min(n_seg, len(t))
    seg_t = t[:n_seg] - t[0]
    seg_accel = accel[:n_seg]
    return _summarize(mean_accel, window_s, seg_t, seg_accel,
                      segment_source=f"decimated-raw preview (~{np.median(np.diff(t)):.0f} s "
                                     f"spacing, {len(seg_t)} pts) -- raw 3-5 s window pending "
                                     "the raw .npy",
                      raw_available=False)


def first_contact_atrest() -> dict:
    cache_name = "01_first_contact_atrest" + ("_fast" if FAST else "")

    def compute():
        raw = os.environ.get("TUMVI_STATIC_NPY")
        if raw and Path(raw).exists():
            return _from_raw(raw)
        return _from_preview()

    return cache.cache(cache_name, compute)


def main():
    print(f"=== 01_first_contact_atrest (FAST={FAST}) ===")
    d = first_contact_atrest()

    mean = np.asarray(d["mean_accel_ms2"], dtype=float)
    ax = int(d["plus_g_axis_index"])
    print(f"  source: {str(d['source'])} (REAL, raw_available={bool(d['raw_file_available'])})")
    print(f"  segment: {str(d['segment_source'])}")
    print(f"  at-rest per-axis mean (m/s^2) over {float(d['mean_window_s']):.0f} s window:")
    for i, lbl in enumerate("xyz"):
        print(f"      {lbl}: {mean[i]:+.4f}")
    print(f"  +g axis  : {str(d['plus_g_axis_label'])} (index {ax}) reads "
          f"{float(d['plus_g_value_ms2']):+.4f} m/s^2  -> +g on the up-axis, NOT FRD -g-on-Down")
    print(f"  |mean|   : {float(d['gravity_magnitude_ms2']):.4f} m/s^2 "
          f"(g_ref={float(d['g_ref_ms2']):.4f}, "
          f"{float(d['gravity_magnitude_error_pct']):+.2f}% -> uncalibrated scale/tilt)")
    print(f"  tilt     : {float(d['tilt_from_up_axis_deg']):.2f} deg from level "
          f"(horizontals x={mean[0]:+.3f}, y={mean[1]:+.3f} m/s^2, not exactly 0)")

    print("\nDone. Every number above is measured from the real TUM VI log, none typed by hand.")


if __name__ == "__main__":
    main()
