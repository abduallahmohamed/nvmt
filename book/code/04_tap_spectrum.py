#!/usr/bin/env python3
"""Ch4 fig:sc-tap-spectrum data: what a TAP looks like in the frequency domain, and how
that differs from a baseline and from continuous vibration. Produces
book/figures/data/04_tap_spectrum.npz.

The impulse/vibration distinction the chapter draws in the time domain (sec:sc-transients)
is sharpest in the frequency domain:

  - a TAP is a brief, near-impulsive event. An ideal impulse has a FLAT (broadband)
    spectrum, so a real tap smears energy across the whole band for a few milliseconds
    -- in a spectrogram it is a vertical stripe, in a PSD a raised broadband shelf.
  - continuous VIBRATION (road/engine, a motor, HVAC) is a sustained periodic forcing:
    its energy collapses onto a few NARROWBAND lines (a fundamental + harmonics), which
    is exactly why a fixed notch (eq:sc-notch) can remove it and cannot remove a tap.

Real data, verified by loading (agent-system/memory/simulation-expert.md):
  tap        -- BROAD 24_disturbed_tapping_A (finger taps during rotation; |a| peaks ~16 g,
                a genuine sharp impulse -- longest run at the axis max is 1 sample, NOT a
                clipped flat-top). CC-BY-4.0.
  baseline   -- BROAD 01_undisturbed_slow_rotation_A (same sensor, ordinary motion, no tap).
  vibration  -- BROAD 26_disturbed_phone_vibration_A (SAME sensor as the tap, so tap and
                vibration PSDs share one frequency axis): a controlled buzz that collapses
                onto a sharp ~39 Hz line -- the textbook narrowband case.
  road-vibration -- comma2k19 real I-280 highway segment, vertical axis. MIT. Included to
                show the honest real-world nuance: road roughness is a BROADBAND floor with
                a strong removable ~15 Hz line on top, not a pure tone. (The 04_vibration_psd
                segment.)

Two one-number contrasts:
  spectral flatness  (geo-mean / arith-mean of the PSD over 5 Hz->Nyquist): ~1 broadband
                     (a tap), ->0 tonal (a controlled buzz).
  dominant-line prominence (dB of the strongest line over the band median): SMALL for a
                     tap (no line, energy spread), LARGE for vibration (a line a notch can kill).

Run:  python3 book/code/04_tap_spectrum.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Requires BROAD (auto-fetch, CC-BY-4.0) + the committed comma2k19 segment cache (offline).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache                                   # noqa: E402
from sim.loaders import load_broad_trial                # noqa: E402
from sim.schema import DatasetNotFoundError             # noqa: E402

# SPLIT-WRITE FIX (2026-08-26): this was hardcoded, so a run under the
# `NVMT_DATA_DIR` redirect sent its npz to the scratch dir and its .prov.json
# sidecar to the REAL tree -- the artifact and its provenance disagreeing, with
# no gate able to see it (a sidecar that never appears in scratch cannot be
# found by checking what the run wrote there). The WRITE dir is redirected; the
# READ dir is deliberately not.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
TAP_TRIAL = "24_disturbed_tapping_A"
BASELINE_TRIAL = "01_undisturbed_slow_rotation_A"
VIB_TRIAL = "26_disturbed_phone_vibration_A"           # controlled narrowband buzz, same sensor
WIN_S = 0.70                                            # analysis-window length (both BROAD trials)


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _spectral_flatness(f, p, f_lo=5.0):
    """Geometric-mean / arithmetic-mean of the PSD over [f_lo, Nyquist]. ~1 broadband,
    ->0 tonal. DC/gravity band excluded via f_lo."""
    band = f >= f_lo
    pb = np.maximum(p[band], 1e-30)
    return float(np.exp(np.mean(np.log(pb))) / np.mean(pb))


def _dominant_line(f, p, f_lo=5.0):
    """(frequency, prominence-dB) of the strongest PSD line over the band median.
    SMALL prominence = broadband (no line, a tap); LARGE = a narrowband line (vibration)."""
    band = f > f_lo
    pk = int(np.argmax(p[band]))
    return float(f[band][pk]), float(10 * np.log10(p[band][pk] / np.median(p[band])))


def compute():
    from scipy.signal import welch, stft

    # ---- tap window (BROAD), centred on the strongest impulse of the vertical axis ----
    s_tap = load_broad_trial(TAP_TRIAL, movement_only=True)
    fs_b = s_tap.fs_hz
    az = s_tap.accel[:, 2]                              # z carries the tap energy (axis_max ~155)
    peak = int(np.argmax(np.abs(az - np.median(az))))
    half = int(0.5 * WIN_S * fs_b)
    i0, i1 = max(peak - half, 0), min(peak + half, len(az))
    tap = az[i0:i1] - np.mean(az[i0:i1])               # detrend gravity DC
    t_tap = (np.arange(len(tap))) / fs_b

    # ---- baseline window (BROAD, ordinary motion, no tap), same length ----
    s_base = load_broad_trial(BASELINE_TRIAL, movement_only=True)
    nwin = len(tap)
    b0 = len(s_base.accel) // 2
    base = s_base.accel[b0:b0 + nwin, 2]
    base = base - np.mean(base)

    # ---- controlled vibration (BROAD, SAME sensor -> shares the tap's frequency axis) ----
    s_vib = load_broad_trial(VIB_TRIAL, movement_only=True)
    vib = s_vib.accel[:, 2] - np.mean(s_vib.accel[:, 2])

    # ---- real road vibration (comma2k19 highway, vertical axis): broadband floor + a line
    zc = np.load(FIGDATA / "04_comma2k19_vehicle_seg_real.npz", allow_pickle=True)
    fs_c = float(zc["imu_fs_hz"])
    road = zc["imu_accel_ms2"][:, 2]
    road = road - np.mean(road)

    # ---- PSDs ----
    f_tap, p_tap = welch(tap, fs=fs_b, nperseg=min(256, len(tap)))
    f_base, p_base = welch(base, fs=fs_b, nperseg=min(256, len(base)))
    f_vib, p_vib = welch(vib, fs=fs_b, nperseg=1024)        # same fs as the tap
    f_road, p_road = welch(road, fs=fs_c, nperseg=1024)

    sf_tap = _spectral_flatness(f_tap, p_tap)
    sf_base = _spectral_flatness(f_base, p_base)
    sf_vib = _spectral_flatness(f_vib, p_vib)
    sf_road = _spectral_flatness(f_road, p_road)

    tap_line_hz, tap_prom_db = _dominant_line(f_tap, p_tap)          # small prom = no line
    vib_line_hz, vib_prom_db = _dominant_line(f_vib, p_vib)          # large prom = a line
    road_line_hz, road_prom_db = _dominant_line(f_road, p_road)

    # tap "broadband-ness": fraction of the 5 Hz->Nyquist band within 10 dB of the peak
    band = f_tap >= 5.0
    pdb = 10 * np.log10(np.maximum(p_tap[band], 1e-30))
    tap_flat_frac = float(np.mean(pdb >= pdb.max() - 10.0))
    tap_bw_hz = float(np.ptp(f_tap[band][pdb >= pdb.max() - 10.0]))  # -10 dB bandwidth

    # tap TIME width: full width at half maximum of |tap| around the impulse
    env = np.abs(tap)
    pk = int(np.argmax(env)); thr = 0.5 * env[pk]
    lo = pk
    while lo > 0 and env[lo] > thr:
        lo -= 1
    hi = pk
    while hi < len(env) - 1 and env[hi] > thr:
        hi += 1
    tap_duration_ms = float(1000.0 * (hi - lo) / fs_b)

    # ---- spectrograms: the tap (vertical broadband stripe) BESIDE a real vehicle vibration
    # segment (horizontal line at the road/engine frequency). SAME STFT window params for both
    # (nperseg/noverlap in samples), each emitted as its own t/f/Sxx so Fig reads a cache and
    # does not recompute physics. Sample rates differ (BROAD 285.7 Hz vs comma2k19 104 Hz), so
    # each carries its own frequency + time axes. Magnitude in dB.
    NPS, NOV = 48, 40
    f_tap_s, t_tap_s, Ztap = stft(tap, fs=fs_b, nperseg=min(NPS, len(tap)),
                                  noverlap=min(NOV, len(tap) - 1), boundary=None)
    road_seg = road[:int(3.0 * fs_c)]                  # ~3 s of the vehicle vibration segment
    f_vib_s, t_vib_s, Zvib = stft(road_seg, fs=fs_c, nperseg=NPS, noverlap=NOV, boundary=None)
    stft_tap_db = 20 * np.log10(np.maximum(np.abs(Ztap), 1e-12))
    stft_vib_db = 20 * np.log10(np.maximum(np.abs(Zvib), 1e-12))

    return {
        # R4.18 span (Ivy, 2026-08-26). FOUR populations from THREE devices at TWO
        # sample rates, held in one cache so the chapter can contrast them. The
        # frequency axes are not interchangeable and the window lengths differ by
        # orders of magnitude, so every PSD's resolution has to be stated.
        "span": (f"REAL throughout, FOUR SEPARATE POPULATIONS from THREE recordings "
                 f"at TWO sample rates, never pooled. (1) TAP: one "
                 f"{WIN_S:.2f} s window ({len(tap)} samples at {fs_b:.1f} Hz) of "
                 f"BROAD {TAP_TRIAL}, movement-gated, centred on the single "
                 f"strongest vertical-axis impulse and mean-removed to drop gravity. "
                 f"(2) BASELINE: an equal-length window from the MIDDLE of BROAD "
                 f"{BASELINE_TRIAL}, ordinary motion, no tap, same sensor and rate, "
                 f"which is what makes it a fair contrast. (3) BROAD VIBRATION: the "
                 f"WHOLE movement phase of {VIB_TRIAL}, a controlled narrowband "
                 f"buzz, same sensor so it shares the tap's frequency axis. (4) ROAD: "
                 f"a comma2k19 highway segment (MIT) at {fs_c:.0f} Hz, a DIFFERENT "
                 f"device and rate, so its PSD lives on its own frequency axis and "
                 f"must not be overlaid on the BROAD ones. **PSD RESOLUTIONS DIFFER "
                 f"BY DESIGN AND ARE NOT COMPARABLE IN LEVEL**: the tap and baseline "
                 f"use nperseg <= 256 over a sub-second window, while the two "
                 f"vibration arms use nperseg = 1024 over many seconds, so the "
                 f"vibration spectra resolve a line the short windows could not. "
                 f"Read shapes, not absolute levels, across arms. Spectrograms use "
                 f"the same STFT parameters for the tap and for about 3 s of the "
                 f"road segment, so the broadband-stripe versus persistent-line "
                 f"contrast is a like-for-like comparison. Nothing is injected and "
                 f"there is no seed anywhere in this cache. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_broad_hz": float(fs_b), "fs_comma_hz": fs_c,
        "tap_trial": TAP_TRIAL, "baseline_trial": BASELINE_TRIAL, "vibration_trial": VIB_TRIAL,
        "road_segment": str(zc["segment_id"]),
        # time trace of the tap window (context panel)
        "tap_win_t_s": t_tap, "tap_win_accel_ms2": tap, "tap_peak_ms2": float(np.max(np.abs(tap))),
        # PSDs (tap + BROAD-vibration share f_tap-scale axis; road on its own axis)
        "psd_f_tap_hz": f_tap, "psd_tap": p_tap,
        "psd_f_base_hz": f_base, "psd_base": p_base,
        "psd_f_vib_hz": f_vib, "psd_vib": p_vib,
        "psd_f_road_hz": f_road, "psd_road": p_road,
        # spectrograms (tap = vertical broadband stripe; vib = horizontal line), same window params
        "stft_nperseg": NPS, "stft_noverlap": NOV,
        "stft_tap_f_hz": f_tap_s, "stft_tap_t_s": t_tap_s, "stft_tap_db": stft_tap_db,
        "stft_vib_f_hz": f_vib_s, "stft_vib_t_s": t_vib_s, "stft_vib_db": stft_vib_db,
        # scalar takeaways
        "tap_spectral_flatness": sf_tap, "baseline_spectral_flatness": sf_base,
        "vibration_spectral_flatness": sf_vib, "road_spectral_flatness": sf_road,
        "tap_line_prom_db": tap_prom_db,
        "vibration_line_freq_hz": vib_line_hz, "vibration_line_prom_db": vib_prom_db,
        "road_line_freq_hz": road_line_hz, "road_line_prom_db": road_prom_db,
        "tap_flat_frac": tap_flat_frac, "tap_bw_hz": tap_bw_hz,
        "tap_duration_ms": tap_duration_ms,
    }


def main():
    print(f"=== 04_tap_spectrum (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    try:
        d = cache.cache("04_tap_spectrum" + sfx, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  tap window: {str(d['tap_trial'])}, |a| peak {f('tap_peak_ms2'):.1f} m/s^2, "
          f"time width (FWHM) {f('tap_duration_ms'):.1f} ms")
    print(f"  spectral flatness  tap {f('tap_spectral_flatness'):.3f}  "
          f"baseline {f('baseline_spectral_flatness'):.3f}  "
          f"buzz {f('vibration_spectral_flatness'):.3f}  road {f('road_spectral_flatness'):.3f}")
    print(f"  tap: {100*f('tap_flat_frac'):.0f}% of the 5 Hz->Nyquist band within 10 dB of peak "
          f"(-10 dB BW {f('tap_bw_hz'):.0f} Hz), line prominence only +{f('tap_line_prom_db'):.1f} dB "
          f"-> broadband, no line")
    print(f"  buzz (BROAD {str(d['vibration_trial'])}): line {f('vibration_line_freq_hz'):.1f} Hz "
          f"+{f('vibration_line_prom_db'):.1f} dB -> narrowband")
    print(f"  road (comma2k19): broadband floor + line {f('road_line_freq_hz'):.1f} Hz "
          f"+{f('road_line_prom_db'):.1f} dB")
    if not FAST:
        (FIGDATA / "04_tap_spectrum.prov.json").write_text(json.dumps({
            "figure": "fig:sc-tap-spectrum", "script": "book/code/04_tap_spectrum.py",
            "cached_arrays": "book/figures/data/04_tap_spectrum.npz",
            "data_source": {"kind": "real",
                            "tap": f"BROAD {TAP_TRIAL} (Laidig 2021, doi:10.3390/data6070072, CC-BY-4.0)",
                            "baseline": f"BROAD {BASELINE_TRIAL}",
                            "vibration": f"BROAD {VIB_TRIAL} (controlled buzz, same sensor)",
                            "road_vibration": f"comma2k19 {str(d['road_segment'])} (arXiv:1812.05752, MIT)",
                            "method": "Welch PSD + STFT spectrogram; spectral flatness (geo/arith-mean) "
                                      "+ dominant-line prominence"},
            "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
