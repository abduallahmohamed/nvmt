#!/usr/bin/env python3
"""Ch6 barometer-fusion section data: the REAL ULISS barometer channel for the Ch6
case-study record (S1/TEST_01), on the same clock as `06_uliss_track_real`.

ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB, Etalab Open License 2.0) ships
`raw_measurement/pressure.csv` (columns tow, nano, p). The dataset page names the
pressure sensor as a Bosch BMP280 inside the handheld ULISS unit. Verified by loading
the file (2026-09-22): integer pascals, uniform 50 Hz (0.020 s every step, no gaps,
no NaN), 17355 samples across the whole record. A barometer's absolute reading is
tied to the weather, not to a datum, so the height it gives is RELATIVE; the tracker
must carry a baro offset (or difference against a reference) to fuse it with GNSS.

Published keys (see `definitions` in the cache for the formulas):
  t_s, pressure_pa, baro_height_rel_m, baro_pressure_altitude_m      (50 Hz)
  gnss_t_s, gnss_height_ell_m, gnss_vacc_m, gnss_height_std_m         (NAV-PVT fixes)

SECOND CACHE, `06_baro_synthetic[_fast]` (DISCLOSED SYNTHETIC, the SCORED arm): a pressure
channel on the exact truth of `sim.tracker.simulate_tracker_scenario(duration_s, seed=20260714)`,
the call and clock the Ch6 tracker benchmark uses (90 s FULL, 60 s FAST, 100 Hz truth grid,
baro at every 2nd sample = 50 Hz like ULISS). Inverse hypsometric of the true height, plus a
datum bias (weather trend + random walk + two door/HVAC-style transients) plus white noise at
the level MEASURED on the real ULISS channel, quantised to 1 Pa like the real sensor output.
Every injected quantity is in the cache (truth keys) and every parameter is in the prov.

Run:  ULISS_ROOT=/path/to/Geoloc_ds022023 python3 book/code/06_baro_data.py [NVMT_FAST=1] [BOOK_REFRESH_DATA=1]
Raw data is never committed (fetch: see sim/loaders/uliss.py). Without ULISS_ROOT the
committed cache is returned as-is; with it and BOOK_REFRESH_DATA=1 it is rebuilt.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, baro_scenario as BS            # noqa: E402
from sim.loaders import load_uliss_track             # noqa: E402

FIGDATA = Path(os.environ.get("NVMT_DATA_DIR") or HERE.parent / "figures" / "data")
IN_DIR = HERE.parent / "figures" / "data"
SUBJECT, TEST = "S1", "TEST_01"
FAST = os.environ.get("NVMT_FAST", "0") == "1"

# ---- synthetic arm parameters (ALL published in the cache + prov) ----
SCEN_SEED = 20260714        # the tracker benchmark's SEED: same scenario, same truth, same clock
BARO_SEED = 20261714        # independent stream for the baro noise/drift (SCEN_SEED + 1000)
SYN_DUR_S = 60.0 if FAST else 90.0      # = 06_tracker_benchmark `dur`
BARO_DECIM = 2              # 100 Hz truth grid -> 50 Hz baro (the ULISS rate)
SYN_P_REF_PA = 101325.0     # pressure at truth height 0 (NED origin) with zero datum bias
WEATHER_TREND_PA_PER_H = -30.0   # falling barometer, "tens of Pa per hour" class (illustrative)
WEATHER_RW_PA_PER_SQRT_S = 0.5   # datum random walk (30 Pa after 1 h, 1-sigma)
# (start as fraction of duration, amplitude Pa, hold s, edge time constant s). + Pa reads LOWER.
TRANSIENTS = ((0.40, 12.0, 6.0, 1.5), (0.70, -8.0, 4.0, 1.0))   # door/HVAC-style, illustrative

# Physical constants (ISA, ICAO Doc 7488). The hypsometric equation for a layer of
# mean temperature T: dh = (R_d T / g0) ln(p_ref / p).
R_D = 287.05287          # J/(kg K), specific gas constant of dry air
G0 = 9.80665             # m/s^2, standard gravity
T_REF_K = 288.15         # K, ISA sea-level temperature, used as the layer temperature
L_K_PER_M = 0.0065       # K/m, ISA tropospheric lapse rate
P_STD_PA = 101325.0      # Pa, ISA sea-level pressure
REF_WINDOW_S = 1.0       # s, p_ref = mean pressure over the first second of the record


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def hypsometric_height(p_pa, p_ref_pa, T_K=T_REF_K):
    """Height above the level where pressure is p_ref, isothermal layer at T_K."""
    return (R_D * T_K / G0) * np.log(p_ref_pa / np.asarray(p_pa, float))


def pressure_altitude(p_pa):
    """ISA pressure altitude (standard-atmosphere datum 101325 Pa), NOT a geometric height."""
    return (T_REF_K / L_K_PER_M) * (1.0 - (np.asarray(p_pa, float) / P_STD_PA) ** (R_D * L_K_PER_M / G0))


def compute():
    root = os.environ.get("ULISS_ROOT")
    if not root:
        raise SystemExit("06_baro_real: set ULISS_ROOT to the extracted Geoloc_ds022023 dir "
                         "(Etalab-2.0, see sim/loaders/uliss.py), or keep the committed cache.")
    trk = load_uliss_track(root, SUBJECT, TEST)
    pr = trk["pressure"]
    if pr is None:
        raise SystemExit(f"06_baro_real: no pressure.csv in {SUBJECT}/{TEST}")
    t = np.asarray(pr["t"], float)
    p = np.asarray(pr["p"], float)
    dt = np.diff(t)
    assert np.all(dt > 0) and np.all(np.isfinite(p)), "pressure timestamps/values unusable"
    assert np.allclose(p, np.round(p)), "pressure no longer integer Pa: units changed?"
    assert 9.0e4 < p.min() and p.max() < 1.1e5, "pressure outside the Pa range: units?"

    p_ref = float(p[t < t[0] + REF_WINDOW_S].mean())
    h_rel = hypsometric_height(p, p_ref)
    h_pa = pressure_altitude(p)

    # GNSS reference: the SAME 3-D fixes, clock and anchor as the Ch6 tracker cache.
    z = np.load(IN_DIR / "06_uliss_track_real.npz", allow_pickle=True)
    g_t = np.asarray(z["gnss_t_s"], float)
    h_anchor = float(z["anchor_lat_lon_h"][2])
    g_h = h_anchor - np.asarray(z["gnss_pos_ned_m"], float)[:, 2]          # NED down -> ellipsoidal up
    g_std = np.asarray(z["gnss_pos_std_m"], float)[:, 2]
    # Raw receiver vAcc for the same fixes (the cache floors its std; this does not).
    gl = trk["gnss"]
    idx = np.array([int(np.argmin(np.abs(gl["t_s"] - ti))) for ti in g_t])
    assert np.allclose(gl["t_s"][idx], g_t, atol=1e-6), "GNSS fix match to the tracker cache failed"
    assert np.allclose(gl["height_m"][idx], g_h, atol=1e-3), "GNSS height disagrees with the tracker cache"
    g_vacc = np.asarray(gl["vacc_m"], float)[idx]

    # Measured characteristics (not datasheet claims).
    white_pa = float(np.std(np.diff(p)) / np.sqrt(2.0))                     # first-difference estimate
    hb = np.interp(g_t, t, h_rel)
    off = float(np.median(g_h - hb))
    resid = g_h - (hb + off)
    k = int(round(1.0 / np.median(dt)))                                       # 1 s block means
    nb = len(h_rel) // k
    h1 = h_rel[:nb * k].reshape(nb, k).mean(1)
    t1 = t[:nb * k].reshape(nb, k).mean(1)
    i_max = int(np.argmax(h1))

    n = int(len(t))
    return {
        "t_s": t, "pressure_pa": p,
        "baro_height_rel_m": h_rel, "baro_pressure_altitude_m": h_pa,
        "gnss_t_s": g_t, "gnss_height_ell_m": g_h, "gnss_vacc_m": g_vacc, "gnss_height_std_m": g_std,
        "p_ref_pa": p_ref, "T_ref_K": T_REF_K, "R_d_J_per_kgK": R_D, "g0_ms2": G0,
        "fs_hz": float(1.0 / np.median(dt)), "n_samples": n, "n_gnss": int(len(g_t)),
        "pressure_quantum_pa": 1.0,
        "pressure_white_noise_rms_pa": white_pa,
        "height_white_noise_rms_m": float(R_D * T_REF_K / G0 * white_pa / p_ref),
        "baro_rel_1s_max_m": float(h1[i_max]), "baro_rel_1s_max_t_s": float(t1[i_max]),
        "baro_rel_1s_min_m": float(h1.min()),
        "gnss_minus_baro_offset_median_m": off,
        "gnss_minus_baro_resid_std_m": float(resid.std()),
        "gnss_minus_baro_resid_abs_p50_m": float(np.percentile(np.abs(resid), 50)),
        "gnss_minus_baro_resid_abs_p90_m": float(np.percentile(np.abs(resid), 90)),
        "gnss_vacc_p50_m": float(np.median(g_vacc)), "gnss_vacc_max_m": float(g_vacc.max()),
        "record": f"ULISS {SUBJECT}/{TEST}",
        "data_source": "real",
        "span": (f"ULISS (Fu et al. 2023, Etalab-2.0), ONE record: subject S1, TEST_01 (the Ch6 "
                 f"case-study record; the citation year, licence version and record ids are not counts), the WHOLE barometer channel: "
                 f"n_samples={n} pressure samples on the native uniform grid (fs_hz), same clock as "
                 f"06_uliss_track_real (zero = first accelerometer sample). GNSS reference: the "
                 f"n_gnss={len(g_t)} 3-D NAV-PVT fixes of 06_uliss_track_real, unchanged. One walk, "
                 f"one subject -- a filter-level demonstration, never a population claim."),
        "definitions": json.dumps({
            "pressure_pa": "raw pressure.csv column p, Pa (integer-valued; Bosch BMP280 per the "
                           "dataset page). Not resampled, not filtered.",
            "baro_height_rel_m": "hypsometric (R_d T_ref / g0) ln(p_ref / p), isothermal layer at "
                                 "T_ref_K; height RELATIVE to the level where p = p_ref (mean of "
                                 "the first second). Up positive.",
            "baro_pressure_altitude_m": "ISA pressure altitude (T0/L)(1-(p/101325)^(R_d L/g0)); a "
                                        "weather-dependent reading, NOT ellipsoidal or MSL height.",
            "gnss_height_ell_m": "anchor ellipsoidal height minus NED down of the Ch6 tracker cache "
                                 "(equals NAV-PVT height, checked).",
            "gnss_vacc_m": "raw receiver vAcc for the same fixes, unfloored.",
            "gnss_height_std_m": "the tracker cache's vertical std (vAcc floored, see that cache).",
            "pressure_white_noise_rms_pa": "std(diff(p))/sqrt(2): white-noise level of the "
                                           "handheld walking record, includes the 1 Pa quantum.",
            "gnss_minus_baro_*": "gnss_height_ell_m minus (baro_height_rel_m interpolated to the "
                                 "fix times + one constant median offset). A comparison, not an "
                                 "error: neither is truth; the foot reference is 2-D only.",
            "baro_rel_1s_*": "extremes of 1 s block means of baro_height_rel_m.",
        }),
    }


def compute_synthetic():
    """Publishes the synthetic arm through `sim.baro_scenario` (the ONE generator).
    Reads the module globals SCEN_SEED / BARO_SEED / SYN_DUR_S at call time, which
    06_baro.py relied on before the explicit-argument function existed; new callers
    should call `sim.baro_scenario.simulate_baro_on_tracker_truth` directly."""
    z = np.load(IN_DIR / "06_baro_real.npz", allow_pickle=True)
    sigma = float(z["pressure_white_noise_rms_pa"])           # grounded on the REAL channel
    out = BS.simulate_baro_on_tracker_truth(
        SCEN_SEED, SYN_DUR_S, sigma, baro_seed=BARO_SEED, decimation=BARO_DECIM,
        p_ref_pa=SYN_P_REF_PA, trend_pa_per_h=WEATHER_TREND_PA_PER_H,
        rw_pa_per_sqrt_s=WEATHER_RW_PA_PER_SQRT_S, transients=TRANSIENTS, quantum_pa=1.0)
    n = out["n_samples"]
    return {
        **out,
        "data_source": "synthetic",
        "span": (f"DISCLOSED SYNTHETIC ({'FAST/smoke' if FAST else 'FULL'} arm). ONE run of "
                 f"sim.tracker.simulate_tracker_scenario at duration_s (seconds, not a count) and "
                 f"scenario_seed, the same call and 100 Hz clock as the Ch6 tracker benchmark; "
                 f"n_samples={n} baro samples at every baro_decimation-th truth sample. Pressure from "
                 f"the exact truth height plus the injected datum bias and white noise (baro_seed); "
                 f"one run, a filter-level demonstration, never a population claim."),
        "definitions": json.dumps({
            "pressure_pa": "p_ref exp(-g0 h_true / (R_d T_ref)) + b_p_true_pa + white noise, rounded to 1 Pa.",
            "baro_height_rel_m": "hypsometric (R_d T_ref / g0) ln(p_ref / pressure_pa), up positive; the "
                                 "same formula as 06_baro_real, so the two caches share one interface.",
            "h_true_m": "exact scenario height, = -truth pos down, same origin as the tracker NED.",
            "b_p_true_pa": "injected datum bias in Pa = weather_p_true_pa + transient_p_true_pa. "
                           "+ Pa makes the baro read LOWER.",
            "b_h_true_m": "the same bias in HEIGHT metres: noise-free baro height minus h_true_m. "
                          "What a baro-offset state should estimate.",
            "weather_p_true_pa": "weather_trend_pa_per_h * t + random walk (baro_rw_pa_per_sqrt_s).",
            "transient_p_true_pa": "sum of first-order rise/hold/decay pulses; rows of "
                                   "transients_start_frac_amp_pa_hold_s_tau_s = (start as fraction "
                                   "of duration_s, amplitude Pa, hold s, time constant s). Illustrative "
                                   "door/HVAC-style events, not fitted to a measurement.",
            "baro_noise_sigma_pa": "copied from 06_baro_real pressure_white_noise_rms_pa (measured on "
                                   "the handheld walk), so the synthetic arm is no quieter than the real one.",
        }),
    }


def main():
    print("=== 06_baro_real ===")
    if not (IN_DIR / "06_baro_real.npz").exists() and not os.environ.get("ULISS_ROOT"):
        raise SystemExit("06_baro_real missing and ULISS_ROOT unset; the synthetic arm reads its noise level.")
    d = cache.cache("06_baro_real", compute)

    def f(k):
        return float(np.asarray(d[k]))
    head = ["fs_hz", "n_samples", "n_gnss", "p_ref_pa", "pressure_white_noise_rms_pa",
            "height_white_noise_rms_m", "baro_rel_1s_max_m", "baro_rel_1s_max_t_s",
            "baro_rel_1s_min_m", "gnss_minus_baro_offset_median_m", "gnss_minus_baro_resid_std_m",
            "gnss_minus_baro_resid_abs_p50_m", "gnss_minus_baro_resid_abs_p90_m",
            "gnss_vacc_p50_m", "gnss_vacc_max_m"]
    for k in head:
        print(f"  {k:36s} {f(k): .4f}")
    (FIGDATA / "06_baro_real.prov.json").write_text(json.dumps({
        "purpose": "Ch6 barometer-fusion section (vertical-channel measurement)",
        "script": "book/code/06_baro_data.py",
        "cached_arrays": "book/figures/data/06_baro_real.npz",
        "data_source": {
            "kind": "real",
            "dataset": "ULISS Pedestrian Inertial Navigation Dataset",
            "record": "S1/TEST_01 raw_measurement/pressure.csv (+ gnss via 06_uliss_track_real)",
            "citation": "Fu et al. 2023, DOI 10.57745/ZCBIIB",
            "license": "Etalab Open License 2.0",
            "sensor": "Bosch BMP280 (named on the dataset landing page)",
            "archive_md5": "58f6ec6c40cc9feaf3b43d8bdea14184 (Geoloc_ds022023.7z, verified 2026-09-22)",
            "units": "pressure Pa, time s, heights m (up positive)",
        },
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        "headline_numbers": {k: f(k) for k in head},
        "seed": None,
        "git_commit": _git(),
    }, indent=2))

    print(f"=== 06_baro_synthetic (FAST={FAST}) ===")
    if FAST:
        ds = cache.cache("06_baro_synthetic_fast", compute_synthetic)
    else:
        ds = cache.cache("06_baro_synthetic", compute_synthetic)
    shead = ["duration_s", "n_samples", "fs_hz", "baro_noise_sigma_pa", "baro_rw_pa_per_sqrt_s",
             "weather_trend_pa_per_h", "h_true_range_m", "b_h_true_min_m", "b_h_true_max_m"]
    for k in shead:
        print(f"  {k:36s} {float(np.asarray(ds[k])): .4f}")
    if not FAST:
        (FIGDATA / "06_baro_synthetic.prov.json").write_text(json.dumps({
            "purpose": "Ch6 barometer-fusion section, SCORED synthetic arm (vertical error with truth)",
            "script": "book/code/06_baro_data.py",
            "cached_arrays": "book/figures/data/06_baro_synthetic.npz",
            "data_source": {
                "kind": "synthetic",
                "disclosure": "DISCLOSED synthetic pressure on the synthetic tracker scenario truth; "
                              "caption must say so",
                "trajectory": "sim.tracker.simulate_tracker_scenario(duration_s, seed=scenario_seed), "
                              "default 100 Hz, as in 06_tracker_benchmark",
                "noise_grounding": "white level measured on the real ULISS BMP280 channel (06_baro_real)",
            },
            "parameters": {
                "scenario_seed": SCEN_SEED, "baro_seed": BARO_SEED, "duration_s_full": 90.0,
                "duration_s_fast": 60.0, "baro_decimation": BARO_DECIM, "p_ref_pa": SYN_P_REF_PA,
                "T_ref_K": T_REF_K, "weather_trend_pa_per_h": WEATHER_TREND_PA_PER_H,
                "baro_rw_pa_per_sqrt_s": WEATHER_RW_PA_PER_SQRT_S,
                "baro_noise_sigma_pa": float(np.asarray(ds["baro_noise_sigma_pa"])),
                "pressure_quantum_pa": 1.0,
                "transients_start_frac_amp_pa_hold_s_tau_s": [list(x) for x in TRANSIENTS],
            },
            "span": str(ds["span"]),
            "definitions": json.loads(str(ds["definitions"])),
            "headline_numbers": {k: float(np.asarray(ds[k])) for k in shead},
            "seed": SCEN_SEED,
            "git_commit": _git(),
        }, indent=2))
    print("Done.")


if __name__ == "__main__":
    main()
