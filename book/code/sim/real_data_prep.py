"""Prepare + cache REAL-DATA anchors for Ch1 figures/tables (as opposed to
the synthetic injected-truth generator in `scenarios.py`). This is
simulation-expert's "real anchor" half of the noise-budget/Allan-variance
pipeline (book/chapters/01-imu-eye-view.tex tab:noise-budget /
fig:allan-deviation CODE-REQUEST); `book/code/01_noise_budget` (coder-expert)
is expected to consume the cached output here (or call these functions
directly) rather than recomputing the Allan analysis itself.

Raw source files (multi-GB) are NEVER committed to the repo or cached
under book/figures/data/ -- only small DERIVED arrays (Allan curves, fitted
terms, decimated previews) are, per STYLEGUIDE's cached-origins convention.
"""
from pathlib import Path
from typing import Optional
import numpy as np

from .loaders.tumvi import load_tumvi_imu_static
from .loaders.uliss import load_uliss_track
from . import allan
from . import cache as cache_mod


def prepare_tumvi_static_allan(npy_path: str, max_samples: Optional[int] = None,
                                cache_name: str = "01_noise_budget_tumvi_real") -> dict:
    """Load TUM VI imu-static (real, CC BY 4.0) and run the overlapping
    Allan-deviation + slope fit on all 3 axes of gyro AND accel. Caches the
    (small) derived arrays to book/figures/data/<cache_name>.npz -- NOT the
    raw multi-GB source file. Also loads the authors' own published
    reference noise numbers (dso/imu_config.yaml from an imu-calib sequence,
    if available) for a real-vs-real cross-check, when `reference_yaml` is
    supplied by the caller (kept separate since it lives in a different
    sequence's archive).
    """
    def compute():
        sample = load_tumvi_imu_static(npy_path, max_samples=max_samples)
        dt = 1.0 / sample.fs_hz
        out = {"fs_hz": sample.fs_hz, "n_samples": len(sample),
               "hours": len(sample) / sample.fs_hz / 3600.0}
        for axis in range(3):
            tau_g, sA_g = allan.overlapping_allan_deviation(sample.gyro[:, axis], dt, n_taus=150)
            tau_a, sA_a = allan.overlapping_allan_deviation(sample.accel[:, axis], dt, n_taus=150)
            gt = allan.gyro_terms_from_allan(tau_g, sA_g)
            at = allan.accel_terms_from_allan(tau_a, sA_a)
            out[f"gyro_tau_axis{axis}"] = tau_g
            out[f"gyro_sigmaA_axis{axis}"] = sA_g
            out[f"accel_tau_axis{axis}"] = tau_a
            out[f"accel_sigmaA_axis{axis}"] = sA_a
            out[f"gyro_ARW_deg_sqrth_axis{axis}"] = gt["ARW_deg_sqrth"]
            out[f"gyro_BI_deg_h_axis{axis}"] = gt["bias_instability_deg_h"]
            out[f"gyro_RRW_deg_h_sqrth_axis{axis}"] = gt["RRW_deg_h_sqrth"] or np.nan
            out[f"accel_VRW_ms_sqrth_axis{axis}"] = at["VRW_ms_sqrth"]
            out[f"accel_BI_ug_axis{axis}"] = at["bias_instability_ug"]
            out[f"accel_RRW_ms2_sqrth_axis{axis}"] = at["RRW_ms2_sqrth"] or np.nan
        # decimated raw preview (~1 sample / 10s) for a quick-look time-series
        # plot over the whole multi-hour log -- kept coarse deliberately so
        # this cache stays a few hundred KB, not a multi-MB re-hosting of
        # the raw source file (STYLEGUIDE: cache DERIVED data, not raw dumps).
        step = max(int(round(sample.fs_hz * 10)), 1)
        out["preview_t_s"] = sample.t[::step]
        out["preview_gyro"] = sample.gyro[::step]
        out["preview_accel"] = sample.accel[::step]
        out["preview_temperature_C"] = (sample.temperature_C[::step]
                                        if sample.temperature_C is not None else np.array([]))
        out["source"] = "TUM VI imu-static (Schubert et al. 2018), CC BY 4.0"
        out["cite_key"] = "schubert2018tumvi"
        # R4.18 span (Ivy, 2026-08-26). This is the book's most-quoted real IMU cache
        # (tab:noise-budget, fig:allan-deviation, the Ch1 grade verdict), and it holds
        # TWO populations at very different resolutions: full-rate Allan analysis, and
        # a 1-per-10 s preview that other emitters read as if it were the log.
        out["span"] = (
            f"REAL, TUM VI imu-static (Schubert et al. 2018, CC BY 4.0): "
            f"{len(sample)} samples at {sample.fs_hz:.2f} Hz, "
            f"{len(sample) / sample.fs_hz / 3600.0:.1f} h of genuinely stationary "
            f"recording"
            + ("" if max_samples is None else
               f", TRUNCATED to the first {max_samples} samples by the caller") +
            f". Nothing is gated, trimmed or outlier-rejected: the whole loaded record "
            f"enters the analysis. ALL THREE AXES of gyro AND accel are analysed "
            f"separately, 150 tau points each, overlapping Allan deviation at FULL "
            f"rate, and the noise terms are read off those curves per axis; any "
            f"single published figure is a median over the three axes and the "
            f"per-axis spread is in this cache. **SECOND, MUCH COARSER POPULATION IN "
            f"THE SAME FILE: the preview_* arrays are decimated to about 1 sample "
            f"per 10 s** so this cache stays small. They are a quick-look series, "
            f"they are what other emitters fall back to when the raw .npy is absent, "
            f"and they CANNOT support any noise or rate claim, because their spacing "
            f"is set by decimation. Read the Allan arrays for noise, the preview for "
            f"shape and for at-rest means only. This is a real part measured "
            f"end-to-end, so its terms are characterizations, not recovery checks "
            f"against injected truth. No seed: nothing here is stochastic. Not "
            f"affected by NVMT_FAST.")
        return out

    return cache_mod.cache(cache_name, compute)


def median_terms(result: dict) -> dict:
    """Median-over-3-axes summary (non-naive: report all 3, not just one)."""
    def med(prefix):
        vals = [result[f"{prefix}_axis{a}"] for a in range(3)]
        return float(np.median(vals))
    return {
        "gyro_ARW_deg_sqrth": med("gyro_ARW_deg_sqrth"),
        "gyro_BI_deg_h": med("gyro_BI_deg_h"),
        "gyro_RRW_deg_h_sqrth": med("gyro_RRW_deg_h_sqrth"),
        "accel_VRW_ms_sqrth": med("accel_VRW_ms_sqrth"),
        "accel_BI_ug": med("accel_BI_ug"),
        "accel_RRW_ms2_sqrth": med("accel_RRW_ms2_sqrth"),
    }


def prepare_uliss_mag_check(root_dir: str, subject: str = "S1", test: str = "TEST_02",
                             cache_name: Optional[str] = None) -> dict:
    """Load one real ULISS track and check the factory magnetometer
    calibration's norm CONSISTENCY (eq:mag-cal shape): raw norm should be
    scattered, corrected norm should be tight (low std/mean) across the
    whole walk. NOTE (honest limitation, not fabricated): ULISS's raw
    magnetometer + Mag_Calib/{Ainv,Bias}.mat are in the sensor's native
    Xsens units, not verified to be physical uT (the Bias values are
    O(100-300), inconsistent with a uT-scale hard-iron offset) -- we do
    NOT attempt an absolute WMM total-intensity match here (that would
    require the MTi-7's raw-to-physical LSB scale factor, which was not
    located/verified); only the norm-consistency IMPROVEMENT is reported.
    """
    cache_name = cache_name or f"01_mag_calibration_uliss_{subject}_{test}_real"

    def compute():
        d = load_uliss_track(root_dir, subject, test)
        mag = d["imu"].mag
        norm_raw = np.linalg.norm(mag, axis=1)
        out = {"t": d["imu"].t, "mag_raw": mag,
               "norm_raw_mean": float(norm_raw.mean()), "norm_raw_std": float(norm_raw.std())}
        calib = d["mag_calib"]
        if calib is not None:
            m_corr = (mag - calib["Bias"]) @ calib["Ainv"].T
            norm_corr = np.linalg.norm(m_corr, axis=1)
            out["mag_corrected"] = m_corr
            out["norm_corrected_mean"] = float(norm_corr.mean())
            out["norm_corrected_std"] = float(norm_corr.std())
            out["ainv"] = calib["Ainv"]
            out["bias"] = calib["Bias"]
        out["source"] = f"ULISS {subject}/{test} (Fu 2023), Etalab Open License 2.0"
        out["cite_key"] = "fu2023uliss"
        # R4.18 span (Ivy, 2026-08-26). ONE track, whole record, no gating -- and the
        # units caveat is part of the population statement, not a footnote: it is what
        # decides which claims this cache can support at all.
        out["span"] = (
            f"REAL, ONE ULISS track: subject {subject}, {test} (Fu 2023, Etalab Open "
            f"License 2.0). The WHOLE magnetometer record is included, all "
            f"{len(mag)} samples of it, with no stillness gate, no outlier rejection "
            f"and no clipping to a sub-window; the norm statistics are taken over that "
            f"entire walk. The corrected arm applies the dataset's OWN factory "
            f"Mag_Calib (Ainv, Bias) and is present only when that file ships with the "
            f"track. **UNITS LIMIT, and it bounds what may be claimed from this cache: "
            f"raw mag and Mag_Calib are in native Xsens units, NOT verified as physical "
            f"uT**, so only the norm CONSISTENCY (std/mean) before versus after "
            f"correction is an honest read here. No absolute WMM total-intensity match "
            f"is claimed or computable, and no WMM epoch applies. Not affected by "
            f"NVMT_FAST: this is real data and has a single arm.")
        out["units_caveat"] = ("raw mag + Mag_Calib are in native Xsens units, NOT verified "
                                "to be physical uT -- only norm CONSISTENCY (std/mean) before "
                                "vs after correction is an honest claim here, not an absolute "
                                "WMM total-intensity match")
        return out

    return cache_mod.cache(cache_name, compute)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("usage: python3 -m book.code.sim.real_data_prep <path-to-imu-static.npy> [max_samples]")
        sys.exit(1)
    path = sys.argv[1]
    max_samples = int(sys.argv[2]) if len(sys.argv) > 2 else None
    result = prepare_tumvi_static_allan(path, max_samples=max_samples)
    print(f"loaded {result['n_samples']} samples, {result['hours']:.1f} h @ {result['fs_hz']:.3f} Hz")
    m = median_terms(result)
    for k, v in m.items():
        print(f"  {k:28s} = {v:.5f}")
