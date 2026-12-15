#!/usr/bin/env python3
"""Ch5 fig:gnss-nongaussian, SIGNED-component data (review wave 2026-09-22).

Why this exists. The published `05_nongaussian` cache plots a horizontal error
MAGNITUDE. A magnitude cannot be negative, and even when the underlying error is
Gaussian its magnitude is not (it is Rayleigh/Rice-like), so fitting a Gaussian to
it is a category error. This emitter re-expresses BOTH panels on a SIGNED
horizontal component, from the same populations, the same reference and the same
seeds, and publishes the result in its OWN cache so that `05_nongaussian` keeps
exactly one writer (test_cache_discipline::test_no_cache_has_more_than_one_writer).
The magnitude keys stay where they are, byte-untouched, for an optional inset.

  (a) REAL open-sky (comma2k19, MIT, one highway segment): CROSS-TRACK component
      of the fix error against the segment's own INS/GNSS/vision pose, interpolated
      onto the fix timestamps exactly as `05_nongaussian.py` does. Positive = the
      fix lies to the RIGHT of the direction of travel. Cross-track is used rather
      than east because east mixes in the along-track offset (heading is ~SE), and
      rather than along-track because along-track is dominated by a constant
      offset that scales with speed (published separately, see definitions).
  (b) DISCLOSED-SYNTHETIC harsh urban canyon (sim.gnss_conditioning, unchanged
      physics, same seeds): component along the axis through the centre of the
      epoch's visible-sky azimuth strip. Positive = fix displaced AWAY from the
      visible sky, i.e. toward the blocked side. The per-satellite RANGE-domain
      error (pseudorange minus true range minus injected clock) is published too,
      because that is where the one-signed multipath bias lives.

Run:  python3 book/code/05_nongaussian_signed_data.py  [NVMT_FAST=1] [BOOK_REFRESH_DATA=1]
Reads the committed comma2k19 cache (offline) + the sim engine. Deterministic.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, gnss_conditioning as GC, tracker as T   # noqa: E402
from sim.loaders import comma2k19 as C2K                   # noqa: E402
from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_NOTE   # noqa: E402

FIGDATA = Path(os.environ.get("NVMT_DATA_DIR") or HERE.parent / "figures" / "data")
IN_DIR = HERE.parent / "figures" / "data"           # committed origins (read side)
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260714                                      # SAME seeds as 05_nongaussian.py
ENV = "urban_canyon"


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _pct(x, q):
    return float(np.percentile(x, q))


def _signed_stats(prefix, x):
    """Every scalar the caption/prose may quote for one signed population."""
    a = np.abs(x)
    med = float(np.median(x))
    rsig = float(1.4826 * np.median(np.abs(x - med)))
    return {
        f"{prefix}_mean": float(x.mean()), f"{prefix}_std": float(x.std()),
        f"{prefix}_p01": _pct(x, 1), f"{prefix}_p10": _pct(x, 10),
        f"{prefix}_p50": _pct(x, 50), f"{prefix}_p90": _pct(x, 90), f"{prefix}_p99": _pct(x, 99),
        f"{prefix}_min": float(x.min()), f"{prefix}_max": float(x.max()),
        f"{prefix}_skew": float(stats.skew(x)),
        f"{prefix}_excess_kurtosis": float(stats.kurtosis(x)),
        f"{prefix}_robust_sigma": rsig,
        f"{prefix}_frac_beyond_3_robust_sigma": float(np.mean(np.abs(x - med) > 3 * rsig)),
        f"{prefix}_frac_positive": float(np.mean(x > 0)),
        f"{prefix}_abs_p50": _pct(a, 50), f"{prefix}_abs_p90": _pct(a, 90),
        f"{prefix}_abs_p99": _pct(a, 99),
        f"{prefix}_abs_tail_ratio_p99_p50": float(_pct(a, 99) / max(_pct(a, 50), 1e-9)),
        # Tail percentiles in units of the FITTED Gaussian (the figure fits mean/std), and of
        # the robust sigma about the median. A Gaussian gives -/+ gaussian_p99_z for both.
        # A P99/P50 ratio is undefined on a signed axis whose median sits near zero.
        f"{prefix}_p01_over_sigma": float((_pct(x, 1) - x.mean()) / x.std()),
        f"{prefix}_p99_over_sigma": float((_pct(x, 99) - x.mean()) / x.std()),
        f"{prefix}_p01_over_robust_sigma": float((_pct(x, 1) - med) / rsig),
        f"{prefix}_p99_over_robust_sigma": float((_pct(x, 99) - med) / rsig),
        f"{prefix}_kurtosis_excess": float(stats.kurtosis(x)),
    }


def _hist(x, edges):
    h, e = np.histogram(x, bins=edges, density=True)
    return h, 0.5 * (e[:-1] + e[1:])


def _real(time_key="gnss_t_s"):
    """`time_key` = "gnss_t_arrival_s" reproduces the PRE-RW2-R7 alignment (arrival stamps)."""
    z = np.load(IN_DIR / "04_comma2k19_vehicle_seg_real.npz", allow_pickle=True)
    lat0, lon0, h0 = float(z["gnss_lat_deg"][0]), float(z["gnss_lon_deg"][0]), float(z["gnss_alt_m"][0])
    gned = T.geodetic_to_ned(z["gnss_lat_deg"], z["gnss_lon_deg"], z["gnss_alt_m"], lat0, lon0, h0)
    a_ecef = T.geodetic_to_ecef(lat0, lon0, h0)
    Cne = T._ecef_to_ned_rotation(lat0, lon0)
    pos = (z["pose_pos_ecef_m"] - a_ecef) @ Cne.T
    vel = z["pose_vel_ecef_ms"] @ Cne.T
    t, tp = z[time_key], z["pose_t_s"]
    ref = np.stack([np.interp(t, tp, pos[:, i]) for i in range(2)], axis=1)   # same reference as before
    v = np.stack([np.interp(t, tp, vel[:, i]) for i in range(2)], axis=1)
    speed = np.linalg.norm(v, axis=1)
    fwd = v / speed[:, None]                               # (N, E) unit direction of travel
    right = np.stack([-fwd[:, 1], fwd[:, 0]], axis=1)      # 90 deg clockwise from travel, NED
    e = gned[:, :2] - ref
    cross = (e * right).sum(1)
    along = (e * fwd).sum(1)
    mag = np.linalg.norm(e, axis=1)
    assert np.all(np.abs(cross) <= mag + 1e-9) and np.allclose(np.hypot(cross, along), mag)
    rho = float(np.corrcoef(cross[:-1], cross[1:])[0, 1])
    return dict(z=z, t=t, cross=cross, along=along, speed=speed, rho=rho)


def _harsh(n):
    n_sat, _, _, _, _, az_span = GC.ENVIRONMENTS[ENV]
    signed, mags, rng_err = [], [], []
    for s in range(n):
        sat, pr, el, cn0, pt, mp = GC.simulate_gnss_epoch(ENV, seed=SEED + s)
        # Recover the epoch's visible-strip centre by replaying the scenario's own first two
        # draws (az offsets, then strip start), and PROVE the replay against the returned
        # satellite azimuths so a future change to the scenario's draw order fails loudly.
        r = np.random.default_rng(SEED + s)
        az = r.uniform(0, az_span, n_sat)
        start = r.uniform(0, 360 - az_span)
        az_sat = np.degrees(np.arctan2(sat[:, 1], sat[:, 0])) % 360.0
        assert np.allclose(az_sat, (az + start) % 360.0), "strip replay out of step with scenario"
        c = np.radians(start + az_span / 2.0)
        toward_sky = np.array([np.cos(c), np.sin(c)])
        e = (GC.solve_position(sat, pr)[0] - pt)[:2]
        signed.append(-float(e @ toward_sky))              # + = away from the visible sky
        mags.append(float(np.linalg.norm(e)))
        rng_err.append(pr - np.linalg.norm(sat - pt, axis=1) - 1000.0)   # clock_m default = 1000 m
    signed, mags = np.array(signed), np.array(mags)
    assert np.all(np.abs(signed) <= mags + 1e-9)
    return signed, mags, np.concatenate(rng_err), n_sat


def compute():
    n = 400 if FAST else 1500
    dec = max(1, n // 400)
    R = _real()
    P = _real("gnss_t_arrival_s")      # frozen pre-fix symptom (S5)
    hs, hmag, hr, n_sat = _harsh(n)
    rdec = max(1, hr.size // 400)

    rx = R["cross"]
    lo, hi = rx.min(), rx.max()
    pad = 0.25 * (hi - lo)
    r_hist, r_ctr = _hist(rx, np.linspace(lo - pad, hi + pad, 40))
    lim = max(abs(_pct(hs, 0.25)), abs(_pct(hs, 99.75)))
    h_hist, h_ctr = _hist(hs, np.linspace(-lim, lim, 60))
    g_hist, g_ctr = _hist(hr, np.linspace(_pct(hr, 0.25), _pct(hr, 99.75), 60))
    seg = str(R["z"]["segment_id"])
    n_real = int(rx.size)

    out = {
        "component": ("(a) real_*: CROSS-TRACK horizontal fix error, + = right of travel. "
                      "(b) harsh_*: horizontal fix error along the visible-sky strip axis, "
                      "+ = away from the visible sky. harsh_range_*: per-satellite range error."),
        "real_component": "cross_track_right_positive",
        "harsh_component": "strip_axis_away_from_visible_sky_positive",
        "real_segment": seg,
        "n_real": n_real, "n_harsh": int(n), "harsh_decimation": int(dec),
        "n_sats_per_epoch": int(n_sat), "n_harsh_range": int(hr.size), "harsh_range_decimation": int(rdec),
        "seed": int(SEED),
        "gnss_fix_latency_s": float(np.asarray(R["z"]["gnss_fix_latency_s"])),
        # ---- frozen PRE-FIX symptom + the audit that resolved it (Judge S5, names committed once)
        "prefix_along_mean_m": float(P["along"].mean()),
        "prefix_along_mean_over_speed_s": float(np.mean(P["along"] / P["speed"])),
        "prefix_speed_ms": float(P["speed"].mean()),
        "audit_pooled_latency_s": float(C2K.GNSS_FIX_LATENCY_S),
        "audit_n_segments": int(C2K.AUDIT_N_SEGMENTS),
        "audit_n_fixes": int(C2K.AUDIT_N_FIXES),
        "audit_n_segments_intercept_fit": int(C2K.AUDIT_N_SEGMENTS_INTERCEPT_FIT),
        "gaussian_p99_z": float(stats.norm.ppf(0.99)),
        "gaussian_frac_beyond_3_sigma": float(2 * stats.norm.sf(3.0)),
        "same_signed_quantity": ("Both panels plot a SIGNED horizontal position-error component "
                                 "(metres) along a physically defined axis. The axes cannot be "
                                 "geometrically identical: the car has a travel direction and no "
                                 "canyon, the synthetic receiver is static beside a wall."),
        "harsh_skew_physical": ("NO on the plotted position component: its skew is not stable "
                                "(harsh_signed_skew changes sign between the FULL and FAST arms) "
                                "because the clock absorbs the common part of the one-signed bias "
                                "and the clustered geometry maps the rest with either sign. YES in "
                                "the RANGE domain (harsh_range_*), where multipath only lengthens "
                                "the measured range."),
        "real_skew_physical": ("NO: real_n_eff_ar1 is below one, so real_signed_skew describes one "
                               "slowly varying record, not a distribution."),
        # ---- (a) REAL, signed
        "real_err_signed": np.sort(rx),
        "real_err_signed_series": rx, "real_t_s": R["t"],
        "real_hist_signed": r_hist, "real_bin_ctr_signed": r_ctr,
        **_signed_stats("real_signed", rx),
        "real_lag1_autocorr": R["rho"],
        "real_n_eff_ar1": float(n_real * (1 - R["rho"]) / (1 + R["rho"])),
        "real_along_err_signed": np.sort(R["along"]),
        "real_along_mean": float(R["along"].mean()), "real_along_std": float(R["along"].std()),
        "real_along_mean_over_speed_s": float(np.mean(R["along"] / R["speed"])),
        "real_speed_mean_ms": float(R["speed"].mean()),
        # ---- (b) SYNTHETIC harsh, signed position component
        "harsh_err_signed": np.sort(hs)[::dec],
        "harsh_hist_signed": h_hist, "harsh_bin_ctr_signed": h_ctr,
        **_signed_stats("harsh_signed", hs),
        "harsh_magnitude_p50_check": _pct(hmag, 50),
        # ---- (b') SYNTHETIC harsh, range domain (where the one-signed bias lives)
        "harsh_range_err": np.sort(hr)[::rdec],
        "harsh_range_hist": g_hist, "harsh_range_bin_ctr": g_ctr,
        **_signed_stats("harsh_range", hr),
    }
    out["span"] = (
        f"TWO SEPARATE POPULATIONS, one per panel, never to be pooled. (a) real_* : kind=real. "
        f"Every GNSS fix epoch in ONE comma2k19 highway segment ({seg}; the digits in dataset names, cache names, the segment id and ruling ids are not "
        f"counts), n_real={n_real} fixes, read from the committed 04_comma2k19_vehicle_seg_real "
        f"cache (MIT) and the same pose pseudo-truth reference as 05_nongaussian, with fix times "
        f"as published in 04_comma2k19_vehicle_seg_real since MAESTRO RULING RW2-R7 (gnss_t_s = arrival - gnss_fix_latency_s, "
        f"calibrated against the comma pose, pooled over the demo segments). "
        f"The fixes are strongly autocorrelated (real_lag1_autocorr), so they are one slowly "
        f"varying record rather than independent draws (real_n_eff_ar1). (b) harsh_* : "
        f"kind=synthetic, DISCLOSED. n_harsh={n} independent simulated urban-canyon epochs "
        f"({'FAST/smoke' if FAST else 'FULL'} arm), the SAME seeds as 05_nongaussian (seed through "
        f"seed+n_harsh-1), unchanged sim.gnss_conditioning physics, raw unconditioned fixes. "
        f"harsh_range_* pools n_harsh_range={hr.size} per-satellite range errors "
        f"(n_sats_per_epoch={n_sat} per epoch). Stored arrays: real_err_signed is the full sorted "
        f"population and real_err_signed_series the same values in time order; harsh_err_signed "
        f"is sorted and decimated by harsh_decimation={dec}, harsh_range_err by "
        f"harsh_range_decimation={rdec}; every scalar is computed over the full population."
    )
    out["definitions"] = json.dumps({
        "real_signed": "e . r_hat, e = GNSS fix minus pose reference (NED, horizontal), r_hat = unit "
                       "vector 90 deg clockwise from the pose velocity direction at the fix time. "
                       "+ = fix right of travel. Insensitive to a timing offset (along-track only).",
        "real_along_err_signed": "e . v_hat, + = fix ahead of the reference along travel.",
        "real_along_mean_over_speed_s": "mean of along-track error divided by speed, AFTER the "
                                        "RW2-R7 pooled fix-latency correction; the residual is this "
                                        "segment's own offset, not the pooled latency. A reading, not "
                                        "a verified latency.",
        "harsh_signed": "-(e . c_hat), c_hat = horizontal unit vector toward the centre azimuth of "
                        "the epoch's visible-sky strip (scenario visible_az_span_deg). + = away from "
                        "the visible sky. Strip centre recovered by replaying the scenario's draws, "
                        "asserted against the returned satellite azimuths.",
        "harsh_range": "pseudorange - true geometric range - injected clock (1000 m); per satellite. "
                       "Gaussian noise plus the one-signed multipath bias.",
        "robust_sigma": "1.4826 * median absolute deviation about the median.",
        "prefix_*": "computed on ARRIVAL stamps before RW2-R7; kept as the symptom the audit started "
                    "from. Same segment, same reference and same definitions as real_along_* and "
                    "real_speed_mean_ms, only the fix time differs (gnss_t_arrival_s).",
        "audit_*": "the RW2-R7 calibration (book/code/comma2k19_timing_audit.py, pinned by "
                   "tests/test_comma2k19_timing.py): pooled least-squares lag over audit_n_segments "
                   "demo segments and audit_n_fixes fixes above 2 m/s; the per-segment "
                   "along = a + b*v intercept fits use only the audit_n_segments_intercept_fit "
                   "segments whose speed span exceeds 8 m/s.",
        "p01/p99_over_sigma": "(percentile - mean) / std: tail percentile in units of the Gaussian "
                              "the figure fits (mean/std). Gaussian: -/+ gaussian_p99_z.",
        "p01/p99_over_robust_sigma": "(percentile - median) / robust_sigma. Gaussian: -/+ "
                                     "gaussian_p99_z. The fitted std is itself inflated by a heavy "
                                     "tail, which hides the tail in the over_sigma form.",
        "kurtosis_excess": "same value as *_excess_kurtosis (requested name); Gaussian = 0.",
        "frac_beyond_3_robust_sigma": "fraction with |x - median| > 3 robust_sigma; a Gaussian "
                                      "gives 0.0027.",
        "skew/excess_kurtosis": "scipy.stats population (biased) moments; Gaussian = 0/0.",
        "abs_*": "percentiles of |signed| (the signed component's magnitude, NOT the 2-D magnitude).",
        "real_n_eff_ar1": "n (1 - rho) / (1 + rho), rho = lag-1 autocorrelation; AR(1) approximation.",
        "hist": "density-normalised histograms; bin centres in *_bin_ctr*.",
    })
    return out


HEADLINE = ["real_signed_mean", "real_signed_std", "real_n_eff_ar1",
            "harsh_range_p50", "harsh_range_p90", "harsh_range_p99", "harsh_range_skew",
            "harsh_range_frac_positive", "harsh_signed_frac_positive",
            "harsh_signed_frac_beyond_3_robust_sigma",
            "prefix_along_mean_m", "prefix_along_mean_over_speed_s", "prefix_speed_ms",
            "audit_pooled_latency_s", "audit_n_segments", "audit_n_fixes",
            "audit_n_segments_intercept_fit", "real_signed_p50", "real_signed_skew",
            "real_lag1_autocorr", "real_n_eff_ar1", "real_signed_p01_over_sigma",
            "real_signed_p99_over_sigma", "real_signed_kurtosis_excess",
            "harsh_signed_p01_over_sigma", "harsh_signed_p99_over_sigma",
            "harsh_signed_p01_over_robust_sigma", "harsh_signed_p99_over_robust_sigma",
            "harsh_signed_kurtosis_excess", "real_along_mean",
            "real_along_mean_over_speed_s", "harsh_signed_mean", "harsh_signed_std",
            "harsh_signed_p50", "harsh_signed_skew", "harsh_signed_excess_kurtosis",
            "harsh_signed_frac_beyond_3_robust_sigma", "harsh_signed_abs_tail_ratio_p99_p50",
            "harsh_range_skew", "harsh_range_frac_positive"]


HEADLINE = list(dict.fromkeys(HEADLINE))       # one entry per key, first position kept


def main():
    print(f"=== 05_nongaussian_signed (FAST={FAST}) ===")
    if FAST:
        d = cache.cache("05_nongaussian_signed_fast", compute)
    else:
        d = cache.cache("05_nongaussian_signed", compute)

    def f(k):
        return float(np.asarray(d[k]))

    def hv(k):                                   # headline value, integers stay integers
        a = np.asarray(d[k])
        return int(a) if a.dtype.kind in "iu" else float(a)
    for k in HEADLINE:
        print(f"  {k:45s} {f(k): .4f}")
    if FAST:
        prov_path = FIGDATA / "05_nongaussian_signed_fast.prov.json"
        cached = "book/figures/data/05_nongaussian_signed_fast.npz"
    else:
        prov_path = FIGDATA / "05_nongaussian_signed.prov.json"
        cached = "book/figures/data/05_nongaussian_signed.npz"
    if True:
        prov_path.write_text(json.dumps({
            "figure": "fig:gnss-nongaussian",
            "arm": "FAST/smoke" if FAST else "FULL",
            "script": "book/code/05_nongaussian_signed_data.py",
            "cached_arrays": cached,
            "companion_cache": "book/figures/data/05_nongaussian.npz (magnitude keys, unchanged, other writer)",
            "data_source": {
                "kind": "real+synthetic",
                "real_open_sky": f"comma2k19 {str(d['real_segment'])} (MIT, Schafer et al. 2018)",
                "gnss_fix_time": GNSS_FIX_LATENCY_NOTE,
                "harsh_synthetic": "sim.gnss_conditioning urban_canyon scenario, DISCLOSED synthetic, "
                                   "unchanged physics and seeds; caption must say so",
            },
            "component": str(d["component"]),
            "sign_convention": {
                "real": "cross-track, + = fix to the RIGHT of the direction of travel (pose velocity)",
                "harsh": "strip axis, + = fix displaced AWAY from the centre of the visible-sky azimuth "
                         "strip (toward the blocked side)",
                "harsh_range": "+ = measured pseudorange longer than true range (clock removed)",
            },
            "span": str(d["span"]),
            "definitions": json.loads(str(d["definitions"])),
            "seed": SEED,
            "headline_numbers": {k: hv(k) for k in HEADLINE},
            "git_commit": _git(),
        }, indent=2))
    print("Done.")


if __name__ == "__main__":
    main()
