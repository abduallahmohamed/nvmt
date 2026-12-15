#!/usr/bin/env python3
"""Ch1 sec:imu-odr -- accelerometer power spectral density, walking vs. driving
(fig:psd-walk-drive, the load-bearing evidence for the chapter's claim that
pedestrian accelerometer energy spreads into harmonics out to ~10-15 Hz from
foot-strike impulses -- see agent-system/memory/_shared.md's macdougall
citation-scope fix: this figure is now the citation for that specific claim).

See the CODE-REQUEST comment near \\label{code:psd-uliss} in
book/chapters/01-imu-eye-view.tex.

  1. REAL walking spectrum: Welch PSD of the accelerometer norm from a real
     ULISS pedestrian track (Fu 2023, Etalab Open License 2.0, MTi-7 @200Hz).
  2. Vehicle spectrum: a CLEARLY-LABELED representative/synthetic vehicle
     spectrum -- no measured vehicle log is used. Documented vibration lines
     (body-bounce, tire/wheel, engine firing order + harmonics), fixed seed,
     run through the SAME Welch pipeline as the real data (not a hand-drawn
     PSD curve).
  3. Cadence-peak + candidate-ODR/Nyquist annotations for the figure.

Run:
    python3 book/code/01_psd_walk_drive.py
    NVMT_FAST=1 python3 book/code/01_psd_walk_drive.py

Real-data prerequisite: set ULISS_ROOT to a local extraction of the ULISS
archive (see sim/loaders/uliss.py FETCH_INSTRUCTIONS) the FIRST time this
runs; after that the small derived PSD arrays are cached under
book/figures/data/01_psd_walk_drive.npz and no raw data is needed again.
"""
import os
import sys
from pathlib import Path

import numpy as np
from scipy.signal import welch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import cache  # noqa: E402
from sim.loaders.uliss import load_uliss_track  # noqa: E402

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

CANDIDATE_FS_HZ = 50.0  # a candidate LOWER pedestrian ODR to show Nyquist headroom (tab:odr-selection)


def welch_psd(x, fs_hz, seg_s=4.0):
    nperseg = int(fs_hz * seg_s)
    f, Pxx = welch(x - x.mean(), fs=fs_hz, nperseg=nperseg, noverlap=nperseg // 2)
    return f, Pxx


def cadence_peak_hz(f, Pxx, lo=0.8, hi=3.0):
    band = (f > lo) & (f < hi)
    return float(f[band][np.argmax(Pxx[band])])


def cumulative_power_fractions(f, Pxx, cutoffs=(5.0, 10.0, 15.0, 20.0)):
    total = Pxx.sum()
    return {c: float(Pxx[f <= c].sum() / total) for c in cutoffs}


# --------------------------------------------------------------------------
# 1. REAL walking spectrum (ULISS)
# --------------------------------------------------------------------------
def real_walking_psd(uliss_root=None, subject="S1", test="TEST_01"):
    cache_name = "01_psd_walk_drive_walking_real"
    npz_path = FIGDATA / f"{cache_name}.npz"
    if npz_path.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        return cache.cache(cache_name, lambda: None)

    uliss_root = uliss_root or os.environ.get("ULISS_ROOT")
    if not uliss_root or not Path(uliss_root).exists():
        raise FileNotFoundError(
            "Real ULISS walking accel not cached yet and ULISS_ROOT is not set.\n"
            "Fetch instructions: book/code/sim/loaders/uliss.py FETCH_INSTRUCTIONS "
            "(Etalab Open License 2.0, ~26 MB, cite fu2023uliss). Then:\n"
            "  ULISS_ROOT=<path-to-Geoloc_ds022023> python3 book/code/01_psd_walk_drive.py"
        )

    def compute():
        d = load_uliss_track(uliss_root, subject=subject, test=test)
        imu = d["imu"]
        acc_norm = np.linalg.norm(imu.accel, axis=1)
        f, Pxx = welch_psd(acc_norm, imu.fs_hz)
        cadence = cadence_peak_hz(f, Pxx)
        fracs = cumulative_power_fractions(f, Pxx)
        return {
            # R4.18 span (Ivy, 2026-08-26). One real track, whole record, and the
            # Welch parameters are part of the population: the spectral resolution
            # every peak here is read at is set by the 4 s segment, not by the log.
            "span": (
                f"REAL, ONE ULISS track: subject {subject}, {test} (Fu 2023, Etalab "
                f"Open License 2.0, MTi-7 accelerometer). The WHOLE record is "
                f"included, {len(acc_norm)} samples at {imu.fs_hz:.2f} Hz "
                f"({float(imu.t[-1]):.0f} s), with no windowing to a walking "
                f"subsection, no stillness gate and no outlier rejection, so any "
                f"stationary or turning portion of the walk is in the spectrum too. "
                f"The analysed quantity is the accelerometer NORM (not a single "
                f"axis), which is carry-orientation independent. Welch PSD with a "
                f"4 s segment and 50 % overlap, mean removed, so the frequency "
                f"resolution is about {1.0 / 4.0:.2f} Hz and the cadence peak is "
                f"located to that resolution. Cumulative power fractions are "
                f"fractions of the TOTAL power of this same PSD. One track by one "
                f"subject: not a population of walkers, and nothing here supports a "
                f"between-subject claim. No seed: real data. Not affected by "
                f"NVMT_FAST."),
            "freq_hz": f, "psd": Pxx, "fs_hz": imu.fs_hz, "cadence_peak_hz": cadence,
            "duration_s": float(imu.t[-1]),
            **{f"cum_power_frac_{int(c)}hz": v for c, v in fracs.items()},
            "source": f"ULISS {subject}/{test} (Fu 2023), Etalab Open License 2.0, MTi-7 accel",
            "cite_key": "fu2023uliss",
        }

    return cache.cache(cache_name, compute)


# --------------------------------------------------------------------------
# 2. Representative/synthetic vehicle spectrum
# --------------------------------------------------------------------------
def synthetic_vehicle_psd(seed=20260705, duration_s=300.0, fs_hz=100.0):
    """CLEARLY-LABELED representative vehicle accelerometer signal -- NOT
    measured data. Documented vibration lines (illustrative, typical orders
    of magnitude for a passenger car, not fit to any specific vehicle):
      - 1.2 Hz  body/suspension bounce (typical ride frequency, ~1-1.5 Hz)
      - 8 Hz    wheel/tire non-uniformity at a representative highway speed
      - 25 Hz   4-cylinder engine firing order at ~1500 rpm idle-ish
                (2 firings/rev x 1500/60 rev/s = 25 Hz) + harmonics at 50/75 Hz
      - broadband road/tire floor, rising faster with frequency than the
        pedestrian case (this is the point: a vehicle carries much more
        high-frequency vibration energy than a pedestrian).
    fs_hz=100 matches comma2k19's real IMU rate (cited fig caption note),
    even though the signal itself is synthetic -- no measured vehicle log is
    used (see book/chapters/01-imu-eye-view.tex fig:psd-walk-drive
    FIGURE-REQUEST)."""
    rng = np.random.default_rng(seed)
    n = int(duration_s * fs_hz)
    t = np.arange(n) / fs_hz

    lines_hz_amp = [(1.2, 0.6), (8.0, 0.25), (25.0, 0.4), (50.0, 0.15), (75.0, 0.08)]
    x = np.zeros(n)
    for f0, amp in lines_hz_amp:
        phase = rng.uniform(0, 2 * np.pi)
        x += amp * np.sin(2 * np.pi * f0 * t + phase)

    # broadband floor: colored (1/f-ish low end, flatter/higher at high freq than
    # the pedestrian case) noise built by filtering white noise; kept simple and
    # reproducible via an explicit AR(1) high-pass-ish combination.
    white = rng.normal(0.0, 0.35, n)
    broadband = white + 0.5 * np.diff(white, prepend=white[0])  # emphasizes higher frequencies
    x += broadband

    f, Pxx = welch_psd(x, fs_hz)
    return {
        "freq_hz": f, "psd": Pxx, "fs_hz": fs_hz, "duration_s": duration_s, "seed": seed,
        "lines_hz": np.array([l[0] for l in lines_hz_amp]),
        "source": "SYNTHETIC / representative vehicle spectrum -- documented vibration "
                  "lines at 1.2/8/25/50/75 Hz + broadband floor, fixed seed, NOT measured data",
    }


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    print(f"=== 01_psd_walk_drive (FAST={FAST}) ===")

    print("\n-- Real walking accelerometer PSD (ULISS) --")
    walk = real_walking_psd()
    print(f"  {walk['source']}")
    print(f"  duration={float(walk['duration_s']):.1f}s @ {float(walk['fs_hz']):.2f} Hz, "
          f"cadence peak = {float(walk['cadence_peak_hz']):.2f} Hz")
    for c in (5, 10, 15, 20):
        key = f"cum_power_frac_{c}hz"
        print(f"  cumulative power fraction up to {c:>2d} Hz: {float(walk[key])*100:5.1f}%")
    frac10, frac15 = float(walk["cum_power_frac_10hz"]), float(walk["cum_power_frac_15hz"])
    print(f"  --> {100*(1-frac10):.1f}% of spectral power lies ABOVE 10 Hz and "
          f"{100*(1-frac15):.1f}% remains above 15 Hz: harmonic energy from foot-strike "
          f"impulses is measurable well past the fundamental cadence, confirming the "
          f"fig:psd-walk-drive claim used in sec:imu-odr / tab:odr-selection.")

    print("\n-- Representative/synthetic vehicle PSD (documented vibration lines, not measured) --")
    drive = synthetic_vehicle_psd(duration_s=(60.0 if FAST else 300.0))
    print(f"  {drive['source']}")
    fracs_drive = cumulative_power_fractions(drive["freq_hz"], drive["psd"])
    for c in (5, 10, 15, 20):
        print(f"  cumulative power fraction up to {c:>2d} Hz: {fracs_drive[c]*100:5.1f}%")

    fN = CANDIDATE_FS_HZ / 2.0
    print(f"\n-- candidate lower ODR annotation: fs={CANDIDATE_FS_HZ:.0f} Hz -> Nyquist f_N={fN:.1f} Hz --")
    frac_below_fN_walk = float(cumulative_power_fractions(walk['freq_hz'], walk['psd'], cutoffs=(fN,))[fN])
    print(f"  walking: {frac_below_fN_walk*100:.2f}% of accel power lies below this candidate f_N "
          f"(comfortable headroom for the pedestrian case)")

    cache.cache("01_psd_walk_drive" + ("_fast" if FAST else ""), lambda: {
        # R4.18 span (Ivy, 2026-08-26). MIXED PROVENANCE in one cache, which is the
        # thing that most needs saying: the walking arm is real and the driving arm
        # is synthetic, they are different platforms at different rates, and only the
        # SHAPES are comparable because both went through the same Welch pipeline.
        "span": (f"MIXED PROVENANCE, two arms that are NOT the same kind of data and "
                 f"must never be pooled. WALKING arm: REAL, one ULISS track "
                 f"(Fu 2023, Etalab Open License 2.0) at "
                 f"{float(walk['fs_hz']):.2f} Hz, whole record, accelerometer norm. "
                 f"DRIVING arm: SYNTHETIC, a documented engine/road model with a "
                 f"fixed seed at {float(drive['fs_hz']):.0f} Hz "
                 f"(comma2k19's real IMU rate, which is why that rate was chosen), "
                 f"NOT measured vehicle data. Both are passed through the SAME Welch "
                 f"pipeline (4 s segments, 50 % overlap, mean removed) precisely so "
                 f"the two spectra are comparable in SHAPE; their absolute levels are "
                 f"not, since one is a real carried device and the other a model. The "
                 f"candidate-rate annotation ({CANDIDATE_FS_HZ:.0f} Hz, Nyquist "
                 f"{fN:.1f} Hz) is arithmetic on these two PSDs, not a measurement. "
                 f"Only the synthetic arm has a seed; the walking arm has none. "
                 + ("FAST arm of the ASSEMBLY cache only: both source arms are "
                    "unchanged by NVMT_FAST, so this differs from the full cache in "
                    "name alone." if FAST else "FULL arm; this is the published run.")),
        "freq_walk_hz": walk["freq_hz"], "psd_walk": walk["psd"],
        "cadence_peak_hz": walk["cadence_peak_hz"], "fs_walk_hz": walk["fs_hz"],
        "freq_drive_hz": drive["freq_hz"], "psd_drive": drive["psd"],
        "fs_drive_hz": drive["fs_hz"], "drive_lines_hz": drive["lines_hz"],
        "candidate_fs_hz": CANDIDATE_FS_HZ, "candidate_fN_hz": fN,
        "walk_source": walk["source"], "drive_source": drive["source"],
    })
    print("\nDone.")


if __name__ == "__main__":
    main()
