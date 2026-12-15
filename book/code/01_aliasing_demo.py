#!/usr/bin/env python3
"""Ch1 sec:imu-odr -- aliasing demo (eq:alias-fold): a high-frequency tone
sampled below Nyquist folds into a low-frequency ghost inside the motion band.

See the CODE-REQUEST comment near \\label{code:aliasing-demo} in
book/chapters/01-imu-eye-view.tex.

  1. Synthesize a high-frequency sine (default 95 Hz) as a densely-sampled
     "truth" signal.
  2. Resample it at a low ODR (default 100 Hz) and show, via eq:alias-fold,
     that the reconstructed tone appears at f_s - f = 5 Hz.
  3. Return both time series (dense truth + sampled) and their spectra.
  4. Parameterized (f_true, f_s) so a reader can explore other folds.

Pure injected-truth didactic demo -- no real data needed, fixed seed.

Run:
    python3 book/code/01_aliasing_demo.py
    NVMT_FAST=1 python3 book/code/01_aliasing_demo.py
"""
import os
import sys
from pathlib import Path

import numpy as np
from scipy.signal import welch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache  # noqa: E402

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

SEED = 20260705


def alias_fold_signed_hz(f_true_hz: float, fs_hz: float) -> float:
    """SIGNED fold: f_true - fs*round(f_true/fs). This is the value that
    exactly reproduces sin(2*pi*f_true*t_k + phase) at the sample instants
    t_k = k/fs (proof: f_true*t_k = f_alias_signed*t_k + fs*round(.)*t_k, and
    the second term is an integer multiple of 2*pi*t_k*fs = 2*pi*k, which
    vanishes inside a sine) -- i.e. the exact "ghost" frequency to draw."""
    return f_true_hz - fs_hz * round(f_true_hz / fs_hz)


def alias_fold_hz(f_true_hz: float, fs_hz: float) -> float:
    """eq:alias-fold (book convention, a magnitude/PSD-location quantity):
    f_alias = |f_true - fs*round(f_true/fs)|."""
    return abs(alias_fold_signed_hz(f_true_hz, fs_hz))


def generate_demo(f_true_hz=95.0, fs_hz=100.0, duration_s=1.0, dense_oversample=40, seed=SEED):
    """Dense 'truth' curve (fs_hz*dense_oversample, effectively continuous for
    plotting) + the actual low-rate sampled sequence at fs_hz. A small random
    phase (fixed seed) avoids a suspiciously-perfect zero-phase demo while
    staying fully reproducible."""
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0, 2 * np.pi)

    fs_dense = fs_hz * dense_oversample
    t_dense = np.arange(int(duration_s * fs_dense)) / fs_dense
    x_dense = np.sin(2 * np.pi * f_true_hz * t_dense + phase)

    t_sampled = np.arange(int(duration_s * fs_hz)) / fs_hz
    x_sampled = np.sin(2 * np.pi * f_true_hz * t_sampled + phase)

    f_alias_signed = alias_fold_signed_hz(f_true_hz, fs_hz)
    f_alias = abs(f_alias_signed)
    # the ghost waveform the sampler "sees": using the SIGNED fold frequency
    # makes this curve pass through EXACTLY the same points as x_sampled at
    # every t_k = k/fs (see alias_fold_signed_hz docstring) -- not an
    # approximation or a plotting trick, the identical sample values.
    ghost_dense = np.sin(2 * np.pi * f_alias_signed * t_dense + phase)

    return {
        "t_dense_s": t_dense, "x_dense_truth": x_dense, "ghost_dense": ghost_dense,
        "t_sampled_s": t_sampled, "x_sampled": x_sampled,
        "f_true_hz": f_true_hz, "fs_hz": fs_hz, "f_nyquist_hz": fs_hz / 2.0,
        "f_alias_hz": f_alias, "phase_rad": phase, "seed": seed,
    }


def spectra(demo):
    """Welch PSD of the (fictitious, continuous) dense truth signal and of the
    actual low-rate sampled sequence, so the figure can show the fold across
    the Nyquist line in the frequency domain."""
    fs_dense = demo["fs_hz"] * (len(demo["t_dense_s"]) // max(len(demo["t_sampled_s"]), 1))
    f_truth, P_truth = welch(demo["x_dense_truth"], fs=1.0 / np.median(np.diff(demo["t_dense_s"])),
                              nperseg=min(4096, len(demo["x_dense_truth"])))
    f_sampled, P_sampled = welch(demo["x_sampled"], fs=demo["fs_hz"],
                                  nperseg=min(256, len(demo["x_sampled"])))
    return {"freq_truth_hz": f_truth, "psd_truth": P_truth,
            "freq_sampled_hz": f_sampled, "psd_sampled": P_sampled}


def main():
    print(f"=== 01_aliasing_demo (FAST={FAST}) ===")
    f_true_hz, fs_hz = 95.0, 100.0
    duration_s = 0.5 if FAST else 2.0

    def compute():
        demo = generate_demo(f_true_hz=f_true_hz, fs_hz=fs_hz, duration_s=duration_s, seed=SEED)
        sp = spectra(demo)
        out = dict(demo)
        out.update(sp)
        # R4.18 span (Ivy, 2026-08-26). Analytic demo: the "population" is one pure
        # tone rendered on TWO time grids, and the Welch segment lengths matter
        # because the sampled PSD is estimated from a short record.
        out["span"] = (
            f"SYNTHETIC/analytic, no sensor and no noise model: ONE pure "
            f"{f_true_hz:.0f} Hz sine of duration {duration_s:.1f} s, rendered on TWO "
            f"grids and complete on both. The dense 'continuous' truth is "
            f"{len(demo['t_dense_s'])} samples at {fs_hz * 40:.0f} Hz (40x "
            f"oversampled, for drawing only); the sampled sequence is "
            f"{len(demo['t_sampled_s'])} samples at {fs_hz:.0f} Hz, which is the "
            f"record the aliasing claim is about. One random start phase drawn from "
            f"seed {SEED}; nothing is windowed out or discarded. The ghost curve is "
            f"the SIGNED fold at {alias_fold_signed_hz(f_true_hz, fs_hz):+.0f} Hz and "
            f"passes through the identical sample values, so it is an identity rather "
            f"than a fit. PSDs are Welch estimates over these same records "
            f"(nperseg <= 4096 dense, <= 256 sampled), so the sampled spectrum's "
            f"resolution is set by a {duration_s:.1f} s record. "
            + ("FAST SMOKE ARM: 0.5 s, 50 sampled points; NOT the published run."
               if FAST else
               "FULL arm: 2.0 s, 200 sampled points; this is the published run."))
        return out

    cache_name = "01_aliasing_demo" + ("_fast" if FAST else "")
    result = cache.cache(cache_name, compute)

    print(f"\n  f_true = {f_true_hz:.1f} Hz, f_s = {fs_hz:.1f} Hz, "
          f"f_Nyquist = {float(result['f_nyquist_hz']):.1f} Hz")
    print(f"  eq:alias-fold predicts f_alias = |f_true - f_s*round(f_true/f_s)| = "
          f"{alias_fold_hz(f_true_hz, fs_hz):.2f} Hz")
    print(f"  cached f_alias = {float(result['f_alias_hz']):.2f} Hz  (should match exactly)")

    # sanity check: the sampled points of the true 95Hz tone and of the
    # "ghost" 5Hz tone (at the sample instants) must coincide EXACTLY -- that
    # IS the aliasing identity (alias_fold_signed_hz docstring), not just a
    # plotting trick.
    t_sampled = result["t_sampled_s"]
    phase = float(result["phase_rad"])
    f_alias_signed = alias_fold_signed_hz(f_true_hz, fs_hz)
    x_true_at_samples = np.sin(2 * np.pi * f_true_hz * t_sampled + phase)
    ghost_at_samples = np.sin(2 * np.pi * f_alias_signed * t_sampled + phase)
    max_err_vs_truth = np.max(np.abs(x_true_at_samples - result["x_sampled"]))
    max_err_ghost_vs_sampled = np.max(np.abs(ghost_at_samples - result["x_sampled"]))
    print(f"  sanity: max|true(t_k) - x_sampled(t_k)|  = {max_err_vs_truth:.2e} (same signal by construction)")
    print(f"  sanity: max|ghost(t_k) - x_sampled(t_k)| = {max_err_ghost_vs_sampled:.2e} "
          f"(should be ~0 to machine precision -- THIS is the aliasing identity: a "
          f"{f_alias_signed:+.1f} Hz tone is pointwise IDENTICAL to the {f_true_hz:.0f} Hz "
          f"tone at every sample instant, not merely similar-looking)")

    # find the actual PSD peak of the sampled signal and confirm it lands at f_alias
    f_s, P_s = result["freq_sampled_hz"], result["psd_sampled"]
    peak_hz = float(f_s[np.argmax(P_s)])
    print(f"  PSD peak of the SAMPLED signal: {peak_hz:.2f} Hz (should equal f_alias = "
          f"{float(result['f_alias_hz']):.2f} Hz, NOT f_true = {f_true_hz:.1f} Hz -- "
          f"the {f_true_hz:.0f} Hz energy is genuinely gone from the sampled data, "
          f"not just mis-plotted)")

    print(f"\n  wrote cached data to book/figures/data/{cache_name}.npz "
          f"(t_dense_s, x_dense_truth, ghost_dense, t_sampled_s, x_sampled, "
          f"freq_truth_hz, psd_truth, freq_sampled_hz, psd_sampled)")
    print("\nDone.")


if __name__ == "__main__":
    main()
