#!/usr/bin/env python3
"""GSDC-2021 subset inventory -- the origin cache four chapters will read.

Emits `book/figures/data/gsdc_inventory.npz` (+ `.prov.json`): one row per trace of
the curated subset, plus the handful of verification numbers that establish the
loader reconstructs the corpus correctly. Nothing here is a chapter result. It is
the DATA CARD's evidence: what is on disk, how long it runs, what it carries, what
it does NOT carry, and how good the raw observables actually are.

WHY THE CACHE NAME HAS NO CHAPTER PREFIX. `gsdc_inventory` describes a DATASET, and
Ch5 (per-environment raw error), Ch6 (survey-grade car truth), Ch9
(`sec:tc-case-study`'s raw pseudorange anchor) and Ch11 (fleet) will all read it.
A `11_` prefix would say it belongs to one of them. The emitter sits in `ch11/`
because that is where `datacard.py`, the versioning machinery it registers into,
already lives.

THE ENVIRONMENT QUESTION, ANSWERED HONESTLY. GSDC-2021 has no urban-canyon subset
and no per-trace environment label; the host says every trace is highway with open
sky and small portions of sparse buildings, overpasses or trees, and the measured
truth agrees (median ground speed 25-34 m/s on every trace in the subset, and the
two "US-SF" collections both START in Mountain View). So this cache does NOT invent
a per-trace tag. It publishes:
  * the host's own sentence, verbatim, as `environment_statement`;
  * per-trace measured sky proxies (satellite counts, C/N0, high-elevation counts);
  * a per-EPOCH split (`frac_epochs_{low,mid,high}_sky_pooled`) by POOLED QUARTILES
    of the high-elevation satellite count over the whole subset, with the quartile
    edges published as data.

AND THEN IT PUBLISHES THE MEASUREMENT THAT LIMITS THAT SPLIT. Three phones ride one
dashboard 20 cm apart, so at a MATCHED epoch they see one sky. They do not report
one sky. On 2020-09-04-US-SF-1, over 1665 epochs common to all three, the Pixel 4
has a median of 12 satellites above 30 deg and the Pixel 4 XL has 20; the pooled
split therefore calls 0.88 of the Pixel 4's epochs low-sky and 0.02 of the Pixel 4
XL's. **A satellite-count threshold classifies the RECEIVER, not the environment.**
The `confound__*` keys carry that measurement. Any per-environment segmentation
built on this corpus has to be made WITHIN one phone's own distribution, and a
device-to-device comparison must never read a satellite-count difference as a sky
difference.

Run:
    python3 book/code/ch11/gsdc_inventory.py
    BOOK_REFRESH_DATA=1 python3 book/code/ch11/gsdc_inventory.py     # re-publish
Requires the subset on disk (`sim.loaders.gsdc.fetch_gsdc_subset`).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

from sim import cache                                    # noqa: E402
from sim.loaders import gsdc                             # noqa: E402
from sim.tight import snapshot_solve, snapshot_velocity_solve   # noqa: E402

CACHE_NAME = "gsdc_inventory"
SEED = 20260822
FIGDATA = cache.DATA_DIR
REPO_ROOT = CODE_DIR.parents[1]

#: The trace the verification numbers are computed on. One trace, named, because a
#: verification number pooled over a subset hides which trace it came from.
VERIFY_TRACE = gsdc.TraceRef("2020-09-04-US-SF-1", "Pixel4")
HIGH_ELEV_DEG = 30.0          # "high elevation" for the sky proxy, stipulated once
ELEV_FLOOR_DEG = 5.0          # matches gsdc_raw_epochs' default
#: Bin EDGES, stipulated once and published, so a consumer never re-invents them.
ELEV_BINS = ((5, 15), (15, 30), (30, 45), (45, 60), (60, 90))
CN0_BINS = ((0, 25), (25, 30), (30, 35), (35, 40), (40, 99))


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def _trace_row(tr: gsdc.TraceRef) -> dict:
    """Everything measurable about one trace, from the files themselves."""
    trace = gsdc.load_gsdc_trace(None, tr.collection, tr.phone)
    truth, der, imu = trace["truth"], trace["derived"], trace["imu"]
    t = truth["t_gps_s"]
    ei = der["epoch_index"]
    keep = der["elev_deg"] >= ELEV_FLOOR_DEG
    n_ep = int(der["n_epochs"])
    n_sats = np.array([int(np.sum(keep[ei == k])) for k in range(n_ep)])
    n_high = np.array([int(np.sum(keep[ei == k] & (der["elev_deg"][ei == k] >= HIGH_ELEV_DEG)))
                       for k in range(n_ep)])
    cn0 = der.get("cn0_dbhz")
    cn0_ep = np.array([float(np.nanmedian(cn0[ei == k])) if np.any(np.isfinite(cn0[ei == k]))
                       else np.nan for k in range(n_ep)]) if cn0 is not None else \
        np.full(n_ep, np.nan)
    lat, lon = truth["lat_deg"], truth["lon_deg"]
    speed = truth["speed_ms"]
    row = {
        "key": tr.key,
        "collection": tr.collection,
        "phone": tr.phone,
        "truth_n": int(t.shape[0]),
        "truth_duration_s": float(t[-1] - t[0]),
        "truth_rate_hz": float(1.0 / np.median(np.diff(t))),
        "truth_available": True,
        "truth_10hz_available": bool(
            (gsdc.trace_dir(gsdc.gsdc_root(), tr) / "supplemental"
             / f"SPAN_{tr.phone}_10Hz.nmea").exists()),
        "lat_min": float(lat.min()), "lat_max": float(lat.max()),
        "lon_min": float(lon.min()), "lon_max": float(lon.max()),
        "speed_p50_ms": float(np.median(speed)),
        "speed_p90_ms": float(np.percentile(speed, 90)),
        "speed_max_ms": float(speed.max()),
        "height_min_m": float(truth["height_ellipsoid_m"].min()),
        "height_max_m": float(truth["height_ellipsoid_m"].max()),
        "n_epochs": n_ep,
        "n_signal_rows": int(der["raw_pr_m"].shape[0]),
        "sats_per_epoch_p50": float(np.median(n_sats)),
        "sats_per_epoch_p10": float(np.percentile(n_sats, 10)),
        "sats_high_elev_p50": float(np.median(n_high)),
        "cn0_p50_dbhz": float(np.nanmedian(cn0_ep)) if np.any(np.isfinite(cn0_ep)) else np.nan,
        "constellations": sorted({gsdc.CONSTELLATION_NAMES.get(int(c), "?")
                                  for c in np.unique(der["constellation"])}),
        "signal_types": sorted({str(s) for s in np.unique(der["signal_type"])}),
        "gnsslog_join_rate": float(der.get("gnsslog_join_rate", np.nan)),
        "status_join_rate": float(der.get("status_join_rate", np.nan)),
        "has_status_stream": float(der.get("status_join_rate", 0.0)) > 0.0,
        "pr_unc_reported_p50_m": float(np.median(der["pr_unc_m"])),
        "rr_unc_reported_p50_ms": float(np.nanmedian(der["range_rate_unc_ms"]))
        if der.get("range_rate_unc_ms") is not None else np.nan,
        "has_imu": imu is not None,
        # TWO rates, because ONE rate hides a dropout. `nominal` is 1/median(dt) and
        # `effective` is samples over the record's own span; they agree on a healthy
        # stream and diverge by 10x on a stream that stops early.
        "imu_rate_nominal_hz": float(imu.fs_hz) if imu is not None else np.nan,
        "imu_rate_effective_hz": (float(len(imu) / imu.t[-1]) if imu is not None
                                  and imu.t[-1] > 0 else np.nan),
        "imu_max_gap_s": (float(np.max(np.diff(imu.t))) if imu is not None
                          and len(imu) > 1 else np.nan),
        "imu_coverage_s": (float(len(imu) / imu.fs_hz) if imu is not None
                           and imu.fs_hz else np.nan),
        "imu_coverage_frac": (float(len(imu) / imu.fs_hz / (t[-1] - t[0]))
                              if imu is not None and imu.fs_hz else np.nan),
        "imu_n": int(len(imu)) if imu is not None else 0,
        "imu_has_mag": bool(imu is not None and imu.mag is not None),
        "imu_bias_columns_present": (bool(imu.meta["bias_columns_present"]["accel"])
                                     if imu is not None else False),
        "high_sats_p10": float(np.percentile(n_high, 10)),
        "high_sats_p50": float(np.median(n_high)),
        "high_sats_p90": float(np.percentile(n_high, 90)),
        "imu_t0_minus_gnss_t0_s": (float(imu.meta["t0_gps_s"] - der["t_gps_s"][0])
                                   if imu is not None else np.nan),
        "_t": der["t_gps_s"].tolist(),      # working field, popped before publishing
    }
    return row, n_high, n_sats, cn0_ep


def _verify(tr: gsdc.TraceRef) -> dict:
    """The numbers that establish the loader reconstructs the corpus.

    Every claim the loader's docstring makes about real data is re-derived here, so
    a docstring number is a cache key rather than a remembered one.
    """
    truth = gsdc.load_gsdc_truth(None, tr)
    out = {}

    def residual(der, pr, sat):
        ei = der["epoch_index"]
        rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                       for i in range(3)], axis=1)
        rng = np.linalg.norm(sat - rx[ei], axis=1)
        r = pr - rng
        acc = []
        for k in range(int(der["n_epochs"])):
            m = (ei == k) & (der["elev_deg"] >= ELEV_FLOOR_DEG)
            if m.sum() < 4:
                continue
            acc.append(np.abs(r[m] - np.median(r[m])))
        return float(np.median(np.concatenate(acc)))

    def decomposed(der):
        """Split the residual into a PER-SIGNAL CONSTANT and what is left.

        Necessary, not decorative. A per-satellite offset that persists for the
        whole record is not code noise, and the receiver's own `rawPrUncM` is a
        statement about epoch-to-epoch noise. Comparing the two without separating
        them compares different quantities and gives the wrong optimism factor by
        a factor of 2.6.
        """
        ei = der["epoch_index"]
        el = der["elev_deg"]
        con = der["constellation"]
        rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                       for i in range(3)], axis=1)
        r = der["corrected_pr_m"] - np.linalg.norm(
            der["sat_pos_ecef_rx_m"] - rx[ei], axis=1)
        res = np.full_like(r, np.nan)
        for k in range(int(der["n_epochs"])):
            m = (ei == k) & (el >= ELEV_FLOOR_DEG)
            if m.sum() < 4:
                continue
            for c_ in np.unique(con[m]):
                mm = m & (con == c_)
                if mm.sum() < 2:
                    continue
                res[mm] = r[mm] - np.median(r[mm])
        ok = np.isfinite(res)
        key = np.array([f"{c}-{v}-{g}" for c, v, g in
                        zip(con, der["svid"], der["signal_type"])])
        deb = res.copy()
        offs = []
        for k in np.unique(key[ok]):
            m = ok & (key == k)
            o = float(np.median(res[m]))
            offs.append(o)
            deb[m] = res[m] - o
        return res, deb, ok, key, np.asarray(offs), el, der["cn0_dbhz"]

    d_imp = gsdc.load_gsdc_derived(None, tr, epoch_time="implied", join_gnsslog=False)
    d_lab = gsdc.load_gsdc_derived(None, tr, epoch_time="label", join_gnsslog=False)
    out["resid_implied_m"] = residual(d_imp, d_imp["corrected_pr_m"], d_imp["sat_pos_ecef_rx_m"])
    out["resid_label_m"] = residual(d_lab, d_lab["corrected_pr_m"], d_lab["sat_pos_ecef_rx_m"])
    out["resid_no_sagnac_m"] = residual(d_imp, d_imp["corrected_pr_m"], d_imp["sat_pos_ecef_tx_m"])
    out["resid_no_isrb_m"] = residual(
        d_imp, d_imp["corrected_pr_m"] + d_imp["isrb_m"], d_imp["sat_pos_ecef_rx_m"])
    q = (d_imp["t_gps_s_implied"] - d_imp["t_gps_s_label"]) * 1000.0
    out["epoch_label_offset_p50_ms"] = float(np.median(q))
    out["epoch_label_offset_p10_ms"] = float(np.percentile(q, 10))
    out["epoch_label_offset_p90_ms"] = float(np.percentile(q, 90))
    out["pr_unc_reported_p50_m"] = float(np.median(d_imp["pr_unc_m"]))
    out["pr_sigma_optimism_factor"] = out["resid_implied_m"] / out["pr_unc_reported_p50_m"]

    # end-to-end: a WLS fix on the loader's own corrected pseudoranges, both grids,
    # against the competition's OWN baseline scored the same way.
    origin = gsdc.llh_to_ecef(truth["lat_deg"][0], truth["lon_deg"][0],
                              truth["height_ellipsoid_m"][0])
    rot = gsdc.ned_rotation(truth["lat_deg"][0], truth["lon_deg"][0])
    tn = (truth["ecef_m"] - origin) @ rot.T

    def horiz(x_ecef, ts):
        ref = np.array([np.interp(ts, truth["t_gps_s"], tn[:, i]) for i in range(3)])
        v = rot @ (x_ecef - origin)
        return float(np.hypot(v[0] - ref[0], v[1] - ref[1]))

    for name, der in (("implied", d_imp), ("label", d_lab)):
        x, errs = None, []
        for k in range(int(der["n_epochs"])):
            fix = gsdc.wls_fix(der, k, x0=x)
            if fix is None:
                continue
            x = fix["ecef_m"]
            errs.append(horiz(x, der["t_gps_s"][k]))
        out[f"wls_{name}_p50_m"] = float(np.median(errs))
        out[f"wls_{name}_p95_m"] = float(np.percentile(errs, 95))
        out[f"wls_{name}_n"] = float(len(errs))
    # CONSISTENCY of the single-epoch fix against survey-grade truth: the Ch6
    # question (`sec:ot-metrics`) asked of a real phone rather than of a simulation.
    # 2-dof horizontal NEES, with the covariance the receiver's OWN reported
    # pseudorange sigmas produce through the geometry.
    x, nees, herr = None, [], []
    rot_ned = gsdc.ned_rotation(truth["lat_deg"][0], truth["lon_deg"][0])
    for k in range(int(d_imp["n_epochs"])):
        fix = gsdc.wls_fix(d_imp, k, x0=x)
        if fix is None:
            continue
        x = fix["ecef_m"]
        ref = np.array([np.interp(d_imp["t_gps_s"][k], truth["t_gps_s"],
                                  truth["ecef_m"][:, i]) for i in range(3)])
        e = (rot_ned @ (x - ref))[:2]
        c = (rot_ned @ fix["cov_ecef_m2"] @ rot_ned.T)[:2, :2]
        nees.append(float(e @ np.linalg.inv(c) @ e))
        herr.append(float(np.hypot(e[0], e[1])))
    nees = np.asarray(nees)
    herr = np.asarray(herr)
    out["wls_nees2_p50"] = float(np.median(nees))
    out["wls_nees2_p90"] = float(np.percentile(nees, 90))
    out["wls_nees2_mean"] = float(np.mean(nees))
    out["wls_anees2"] = float(np.mean(nees) / 2.0)
    # ANEES IS A MEAN, so a handful of grossly diverged epochs own it. On the Mi8 of
    # 2020-09-04-US-SF-1 the raw ANEES is 7816 while the median NEES is 3.06. The
    # trimmed twin and the outlier count ship BESIDE it so nobody quotes one alone.
    keep99 = nees <= np.percentile(nees, 99)
    out["wls_anees2_trimmed99"] = float(np.mean(nees[keep99]) / 2.0)
    out["wls_n_gross_outliers_over_100m"] = float(int(np.sum(herr > 100.0)))
    out["wls_nees2_n"] = float(nees.shape[0])
    out["wls_formal_sigma_h_p50_m"] = float(np.median(
        [np.sqrt(np.trace((rot_ned @ gsdc.wls_fix(d_imp, k)["cov_ecef_m2"]
                           @ rot_ned.T)[:2, :2]) / 2.0)
         for k in range(0, int(d_imp["n_epochs"]), 10)
         if gsdc.wls_fix(d_imp, k) is not None]))

    bl = gsdc.load_gsdc_baseline(None, tr)
    be = [horiz(bl["ecef_m"][i], bl["t_gps_s"][i]) for i in range(bl["t_gps_s"].shape[0])]
    out["baseline_p50_m"] = float(np.median(be))
    out["baseline_p95_m"] = float(np.percentile(be, 95))

    # THE DECOMPOSITION. Computed on the joined table so C/N0 is available.
    d_join = gsdc.load_gsdc_derived(None, tr, epoch_time="implied")
    res, deb, ok, key, offs, el, cn0 = decomposed(d_join)
    out["resid_perconst_clock_m"] = float(np.median(np.abs(res[ok])))
    out["resid_debiased_m"] = float(np.median(np.abs(deb[ok])))
    out["resid_debiased_p90_m"] = float(np.percentile(np.abs(deb[ok]), 90))
    out["per_signal_offset_abs_p50_m"] = float(np.median(np.abs(offs)))
    out["per_signal_offset_abs_p90_m"] = float(np.percentile(np.abs(offs), 90))
    out["per_signal_offset_abs_max_m"] = float(np.max(np.abs(offs)))
    out["n_signals"] = float(offs.shape[0])
    out["pr_sigma_optimism_factor_debiased"] = (
        out["resid_debiased_m"] / out["pr_unc_reported_p50_m"])
    for lo, hi in ELEV_BINS:
        m = ok & (el >= lo) & (el < hi)
        out[f"resid_debiased_elev_{lo}_{hi}_p50_m"] = float(np.median(np.abs(deb[m])))
        out[f"n_signals_elev_{lo}_{hi}"] = float(len(np.unique(key[m])))
        out[f"n_rows_elev_{lo}_{hi}"] = float(int(m.sum()))
    for lo, hi in CN0_BINS:
        m = ok & np.isfinite(cn0) & (cn0 >= lo) & (cn0 < hi)
        if m.sum() < 50:
            continue
        out[f"resid_debiased_cn0_{lo}_{hi}_p50_m"] = float(np.median(np.abs(deb[m])))
        out[f"n_signals_cn0_{lo}_{hi}"] = float(len(np.unique(key[m])))

    # Ch9's OWN solvers, unmodified, on this loader's epochs
    trace = gsdc.load_gsdc_trace(None, tr.collection, tr.phone, with_imu=True)
    epochs, meta = gsdc.gsdc_raw_epochs(trace)
    pe, ve, te, vn = [], [], [], []
    for ep in epochs:
        sn = snapshot_solve(ep)
        if not sn.ok:
            continue
        tt = ep.t + meta["t0_gps_s"]
        ref = np.array([np.interp(tt, truth["t_gps_s"], tn[:, i]) for i in range(3)])
        pe.append(float(np.hypot(*(sn.pos_ned[:2] - ref[:2]))))
        sv = snapshot_velocity_solve(ep, sn.pos_ned)
        if sv.ok:
            ve.append(float(np.hypot(sv.vel_ned[0], sv.vel_ned[1])
                            - np.interp(tt, truth["t_gps_s"], truth["speed_ms"])))
            te.append(tt - trace["imu"].meta["t0_gps_s"])
            vn.append(sv.vel_ned)
    out["snapshot_pos_p50_m"] = float(np.median(pe))
    out["snapshot_pos_p95_m"] = float(np.percentile(pe, 95))
    out["snapshot_pos_n"] = float(len(pe))
    out["snapshot_speed_err_p50_ms"] = float(np.median(np.abs(ve)))
    out["snapshot_speed_err_p95_ms"] = float(np.percentile(np.abs(ve), 95))

    # the Doppler residual, and how the receiver's two reported sigmas compare
    der = trace["derived"]
    ei = der["epoch_index"]
    rx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], truth["ecef_m"][:, i])
                   for i in range(3)], axis=1)
    v_truth = np.gradient(truth["ecef_m"], truth["t_gps_s"], axis=0)
    vrx = np.stack([np.interp(der["t_gps_s"], truth["t_gps_s"], v_truth[:, i])
                    for i in range(3)], axis=1)
    d = der["sat_pos_ecef_rx_m"] - rx[ei]
    u = d / np.linalg.norm(d, axis=1)[:, None]
    pred = np.sum(u * (der["sat_vel_ecef_ms"] - vrx[ei]), axis=1)
    rr = der["range_rate_ms"]
    acc = []
    for k in range(int(der["n_epochs"])):
        m = (ei == k) & np.isfinite(rr) & (der["elev_deg"] >= HIGH_ELEV_DEG)
        if m.sum() < 4:
            continue
        r = rr[m] - pred[m]
        acc.append(np.abs(r - np.median(r)))
    out["doppler_resid_p50_ms"] = float(np.median(np.concatenate(acc)))
    out["doppler_sign_corr_as_logged"] = float(
        np.corrcoef(rr[np.isfinite(rr)], pred[np.isfinite(rr)])[0, 1])
    out["rr_unc_reported_p50_ms"] = float(np.nanmedian(der["range_rate_unc_ms"]))
    out["rr_sigma_optimism_factor"] = out["doppler_resid_p50_ms"] / out["rr_unc_reported_p50_ms"]

    # device -> FRD mounting, fitted truth-free and CHECKED against truth's course
    al = gsdc.estimate_device_to_frd(trace["imu"], np.array(te), np.array(vn))
    out["align_corr_forward"] = float(al["corr_forward"])
    out["align_gravity_ms2"] = float(al["gravity_mean_ms2"])
    imu = trace["imu"]
    w = max(1, int(round(imu.fs_hz * 5.0)))
    kern = np.ones(w) / w
    gyro_frd = (imu.gyro @ al["R_dev_to_frd"].T)
    gz = np.convolve(gyro_frd[:, 2], kern, mode="same")
    tth = truth["t_gps_s"] - imu.meta["t0_gps_s"]
    yaw_truth = np.gradient(np.unwrap(np.radians(truth["course_deg"])), truth["t_gps_s"])
    out["align_gyro_yaw_corr_vs_truth"] = float(
        np.corrcoef(gz, np.interp(imu.t, tth, yaw_truth))[0, 1])
    return out


def _sky_confound(rows, highs, keys, q25):
    """How much of the pooled sky split is the DEVICE rather than the sky.

    Restricted to epochs shared by every phone of one collection, so the sky is
    held fixed by construction. Reports the collection with the widest spread and
    the two phones that produce it.
    """
    by_col = {}
    for row, n_high in zip(rows, highs):
        by_col.setdefault(row["collection"], []).append((row, n_high))
    best = None
    for col, items in by_col.items():
        if len(items) < 2:
            continue
        secs = [set(np.round(r["_t"]).astype(int)) for r, _ in items]
        common = sorted(set.intersection(*secs))
        if len(common) < 100:
            continue
        fracs = []
        for (row, n_high) in items:
            idx = {int(round(tt)): i for i, tt in enumerate(row["_t"])}
            v = np.array([n_high[idx[c]] for c in common])
            fracs.append((row["phone"], float(np.mean(v <= q25)), float(np.median(v))))
        fracs.sort(key=lambda x: x[1])
        spread = fracs[-1][1] - fracs[0][1]
        if best is None or spread > best["spread"]:
            best = {"collection": col, "n_matched_epochs": len(common),
                    "spread": spread,
                    "phone_least_low": fracs[0][0], "frac_low_least": fracs[0][1],
                    "median_high_sats_least": fracs[0][2],
                    "phone_most_low": fracs[-1][0], "frac_low_most": fracs[-1][1],
                    "median_high_sats_most": fracs[-1][2]}
    return best or {}


def _fleet(traces):
    """The device-population comparison, at MATCHED EPOCHS.

    This is the thing GSDC-2021 gives the book that no other cleared dataset does:
    three phone models riding one dashboard on one drive, so a device-to-device
    difference is measured with the environment held EXACTLY fixed rather than
    controlled for. Restricted to seconds present in every phone of a collection.
    """
    by_col = {}
    for tr in traces:
        by_col.setdefault(tr.collection, []).append(tr)
    out = {}
    for col, trs in sorted(by_col.items()):
        if len(trs) < 2:
            continue
        per = {}
        for tr in trs:
            truth = gsdc.load_gsdc_truth(None, tr)
            der = gsdc.load_gsdc_derived(None, tr, join_gnsslog=False)
            rot = gsdc.ned_rotation(truth["lat_deg"][0], truth["lon_deg"][0])
            x, rows = None, {}
            for k in range(int(der["n_epochs"])):
                fix = gsdc.wls_fix(der, k, x0=x)
                if fix is None:
                    continue
                x = fix["ecef_m"]
                t = der["t_gps_s"][k]
                ref = np.array([np.interp(t, truth["t_gps_s"], truth["ecef_m"][:, i])
                                for i in range(3)])
                e = (rot @ (x - ref))[:2]
                c = (rot @ fix["cov_ecef_m2"] @ rot.T)[:2, :2]
                rows[int(round(t))] = (float(np.hypot(e[0], e[1])),
                                       float(e @ np.linalg.inv(c) @ e),
                                       int(fix["n_sats"]))
            per[tr.phone] = rows
        common = sorted(set.intersection(*[set(v) for v in per.values()]))
        if len(common) < 100:
            continue
        cells = {}
        for phone, rows in per.items():
            err = np.array([rows[c][0] for c in common])
            nz = np.array([rows[c][1] for c in common])
            ns = np.array([rows[c][2] for c in common])
            cells[phone] = {
                "err_p50_m": float(np.median(err)),
                "err_p95_m": float(np.percentile(err, 95)),
                "nees2_p50": float(np.median(nz)),
                "anees2": float(np.mean(nz) / 2.0),
                "anees2_trimmed99": float(np.mean(nz[nz <= np.percentile(nz, 99)]) / 2.0),
                "n_gross_outliers_over_100m": int(np.sum(err > 100.0)),
                "sats_p50": float(np.median(ns)),
            }
        out[col] = {"n_matched_epochs": len(common), "phones": cells}
    return out


def compute():
    traces = gsdc.list_gsdc_traces()
    if not traces:
        raise SystemExit("GSDC-2021 subset is not on disk. Run\n"
                         "  python3 -c \"from sim.loaders.gsdc import fetch_gsdc_subset;"
                         " fetch_gsdc_subset()\"\n" + gsdc.FETCH_INSTRUCTIONS)
    rows, highs, sats, cn0s = [], [], [], []
    for tr in traces:
        print(f"  reading {tr.key} ...", flush=True)
        row, n_high, n_sat, cn0 = _trace_row(tr)
        rows.append(row)
        highs.append(n_high)
        sats.append(n_sat)
        cn0s.append(cn0)

    # POOLED-QUARTILE sky split. Relative to this corpus, edges published as data.
    pooled = np.concatenate(highs)
    q25, q75 = float(np.percentile(pooled, 25)), float(np.percentile(pooled, 75))
    for row, n_high in zip(rows, highs):
        row["frac_epochs_low_sky_pooled"] = float(np.mean(n_high <= q25))
        row["frac_epochs_high_sky_pooled"] = float(np.mean(n_high >= q75))
        row["frac_epochs_mid_sky_pooled"] = float(
            np.mean((n_high > q25) & (n_high < q75)))

    # THE CONFOUND, MEASURED, because the split above invites exactly one wrong
    # reading. Three phones ride ONE dashboard 20 cm apart and see ONE sky at one
    # instant, so any difference between them at MATCHED epochs is the RECEIVER.
    confound = _sky_confound(rows, highs, [r["key"] for r in rows], q25)

    for row in rows:
        row.pop("_t", None)                 # working field, never published
    verify = _verify(VERIFY_TRACE)
    print("  device comparison at matched epochs ...", flush=True)
    fleet = _fleet(traces)
    man = gsdc.read_manifest()

    out = {
        "span": (
            f"The curated GSDC-2021 subset actually on disk: {len(rows)} traces over "
            f"{len({r['collection'] for r in rows})} collections and "
            f"{len({r['phone'] for r in rows})} phone models, every collection also "
            "published in the CC-BY-4.0 standalone Google dataset. TRAINING split only; "
            "the competition's 44 other training traces and its whole test split are "
            "NOT downloaded and nothing here describes them. Per-trace statistics are "
            "over the trace's full record with no clipping; the satellite counts are "
            f"over signals at or above {ELEV_FLOOR_DEG:g} deg elevation."),
        "seed": np.array(SEED),
        "license": gsdc.LICENSE,
        "license_source": gsdc.LICENSE_SOURCE,
        "attribution": gsdc.ATTRIBUTION,
        "cite_keys": np.array(list(gsdc.CITE_KEYS)),
        "truth_kind": gsdc.TRUTH_KIND,
        "environment_statement": gsdc.HOST_ENVIRONMENT_STATEMENT,
        "rows_json": json.dumps(rows, indent=1),
        "trace_keys": np.array([r["key"] for r in rows]),
        "n_traces": np.array(len(rows)),
        "n_collections": np.array(len({r["collection"] for r in rows})),
        "n_phone_models": np.array(len({r["phone"] for r in rows})),
        "n_traces_with_imu": np.array(sum(1 for r in rows if r["has_imu"])),
        "n_traces_with_status": np.array(sum(1 for r in rows if r["has_status_stream"])),
        "total_truth_duration_s": np.array(sum(r["truth_duration_s"] for r in rows)),
        "imu_rate_min_hz": np.array(min([r["imu_rate_nominal_hz"] for r in rows if r["has_imu"]])),
        "imu_rate_max_hz": np.array(max([r["imu_rate_nominal_hz"] for r in rows if r["has_imu"]])),
        "speed_p50_min_ms": np.array(min(r["speed_p50_ms"] for r in rows)),
        "speed_p50_max_ms": np.array(max(r["speed_p50_ms"] for r in rows)),
        "sky_split_q25_high_elev_sats": np.array(q25),
        "sky_split_q75_high_elev_sats": np.array(q75),
        "n_traces_with_full_imu_coverage": np.array(
            sum(1 for r in rows if r["has_imu"] and r["imu_coverage_frac"] > 0.9)),
        "n_traces_without_imu_bias_columns": np.array(
            sum(1 for r in rows if r["has_imu"] and not r["imu_bias_columns_present"])),
        "manifest_total_bytes": np.array(man["total_bytes"]),
        "manifest_n_files": np.array(man["n_present"]),
        "verify_trace": VERIFY_TRACE.key,
        "fleet_json": json.dumps(fleet, indent=1),
        "fleet_n_collections": np.array(len(fleet)),
        "fleet_err_p50_spread_max": np.array(max(
            (max(c["err_p50_m"] for c in v["phones"].values())
             / min(c["err_p50_m"] for c in v["phones"].values()))
            for v in fleet.values()) if fleet else np.nan),
        "fleet_err_p50_min_m": np.array(min(
            c["err_p50_m"] for v in fleet.values() for c in v["phones"].values())
            if fleet else np.nan),
        "fleet_err_p50_max_m": np.array(max(
            c["err_p50_m"] for v in fleet.values() for c in v["phones"].values())
            if fleet else np.nan),
        "definitions": json.dumps({
            "environment": (
                "GSDC-2021 CARRIES NO PER-TRACE ENVIRONMENT LABEL and no urban-canyon "
                "subset. `environment_statement` is the host's own sentence, quoted. "
                "`frac_epochs_{low,mid,high}_sky_pooled` are the fractions of a trace's "
                f"epochs whose count of satellites at or above {HIGH_ELEV_DEG:g} deg "
                "elevation falls at or below the POOLED 25th percentile, between, or at "
                "or above the POOLED 75th. The edges (`sky_split_q25_high_elev_sats`, "
                "`_q75_`) are STIPULATED quartiles of THIS subset, not absolute "
                "thresholds. The word `sky` in these key names is a PROXY name, not a "
                "claim about the environment -- see `confound__*`."),
            "confound__*": (
                "the device confound in that proxy, measured on epochs SHARED by every "
                "phone of one collection, so the sky is held fixed by construction. "
                "`frac_low_least` / `frac_low_most` are the pooled-split low-sky "
                "fractions of the two phones that disagree most, and "
                "`median_high_sats_least` / `_most` are their median high-elevation "
                "satellite counts at those same epochs. They are the reason the split "
                "above is named for a proxy and not for an environment."),
            "resid_*_m": (
                "median absolute per-satellite pseudorange residual ABOUT THE EPOCH'S OWN "
                "MEDIAN, against the SPAN truth position, over signals at or above "
                f"{ELEV_FLOOR_DEG:g} deg. Subtracting the epoch median removes the "
                "receiver clock bias, so what is left is geometry plus multipath plus "
                "code noise. It is NOT a positioning error."),
            "wls_*": (
                "horizontal error of a single-epoch weighted least-squares fix built on "
                "the loader's corrected pseudoranges, one clock per constellation, warm-"
                "started from the previous epoch. `baseline_*` is the COMPETITION'S OWN "
                "WLS solution scored identically -- the reference this reconstruction has "
                "to match, and the only reason these keys exist."),
            "snapshot_*": (
                "the same quantities from `sim.tight.snapshot_solve` and "
                "`snapshot_velocity_solve`, Ch9's OWN solvers, run UNMODIFIED on the "
                "epochs `gsdc_raw_epochs` produces. They are the evidence for the claim "
                "that this loader feeds the tightly-coupled chapter with no emitter "
                "change."),
            "*_optimism_factor": (
                "measured residual divided by the receiver's OWN reported 1-sigma. Above "
                "1 the receiver is optimistic, below 1 conservative. Code and Doppler go "
                "in OPPOSITE directions on this phone, which is the point of publishing "
                "both. WHICH RESIDUAL MATTERS: `pr_sigma_optimism_factor` divides the "
                "residual that still CONTAINS the per-signal constant offsets, and "
                "`pr_sigma_optimism_factor_debiased` divides the one that does not. The "
                "receiver's sigma is a statement about epoch-to-epoch noise, so the "
                "DEBIASED factor is the like-for-like comparison; the other one measures "
                "how far the whole error budget exceeds the noise the receiver reports."),
            "per_signal_offset_* and resid_debiased_*": (
                "A `signal` is one (constellation, svid, signalType). Each one's MEDIAN "
                "residual over the whole record is treated as a constant offset and "
                "removed; `per_signal_offset_abs_*` describes those constants and "
                "`resid_debiased_*` is what survives. The split is not cosmetic: the "
                "constants are the LARGER half."),
            "wls_nees2_* / wls_anees2": (
                "2-dof HORIZONTAL normalized estimation error squared of the "
                "single-epoch fix against SPAN truth, using the covariance the "
                "receiver's own `rawPrUncM` produces through the geometry. The "
                "chi-square-2 references are median 1.386 and mean 2.0, so ANEES is the "
                "mean divided by 2 and 1.0 is consistency. This is Ch6 sec:ot-metrics' "
                "question asked of a real phone. **ANEES IS A MEAN AND REAL GNSS HAS "
                "GROSS OUTLIERS**: quote `wls_nees2_p50` and `wls_anees2_trimmed99` "
                "beside it, and `wls_n_gross_outliers_over_100m` says how many epochs "
                "are doing the damage. On one trace of this subset the raw ANEES is "
                "7816 while the median NEES is 3.06 -- the conclusion (over-confident) "
                "is robust, the magnitude is not."),
            "fleet_json": (
                "per COLLECTION, the phones that logged it simultaneously, scored ONLY "
                "on seconds present in every one of them. The environment is not "
                "controlled for; it is IDENTICAL. `fleet_err_p50_spread_max` is the "
                "largest ratio between the best and worst device median inside one "
                "collection, and it is a device-population statement in the strictest "
                "sense the book can make."),
            "resid_debiased_elev_* / _cn0_*": (
                "the elevation- and C/N0-weighting evidence, with bin EDGES stipulated "
                "in ELEV_BINS / CN0_BINS and published. `n_signals_*` beside each bin is "
                "the number of distinct signals in it -- the EFFECTIVE sample size, "
                "because a bin holding four satellites observed 1700 times each is four "
                "units and not seven thousand."),
            "imu_t0_minus_gnss_t0_s": (
                "the inertial record's first sample minus the first GNSS epoch, on the "
                "SHARED GPS clock. The two streams of one recording do not start "
                "together and a time offset without its zero is unreadable."),
            "align_*": (
                "the device-to-FRD mounting fitted by `estimate_device_to_frd` from the "
                "specific force and the DOPPLER velocity alone. "
                "`align_gyro_yaw_corr_vs_truth` is the CHECK, not part of the fit: the "
                "aligned gyro's Down component against the SPAN truth's own course rate."),
        }),
        "how_to_read": json.dumps({
            "THE SUBSET IS NOT THE DATASET": (
                "Every count here describes the 11 downloaded traces, not GSDC-2021's 73. "
                "A statement about the corpus needs the competition's own figures, not "
                "these."),
            "THE SKY PROXY MEASURES THE RECEIVER TOO": (
                "Three phones on one dashboard, 20 cm apart, at the SAME second, split "
                "0.88 versus 0.02 low-sky on 2020-09-04-US-SF-1. Whatever this corpus "
                "can say about environments, an absolute satellite-count threshold "
                "cannot say it across devices. Segment WITHIN a phone, or compare "
                "devices at matched epochs and call the difference what it is: the "
                "receiver."),
            "TWO IMU RATES AND A COVERAGE FRACTION": (
                "`imu_rate_nominal_hz` is 1/median(dt) and says nothing about whether "
                "the stream ran. `imu_coverage_frac` does: the Mi8 traces log at a "
                "nominal 200 Hz and COVER about a tenth of their drive, stopping after "
                "roughly three minutes in a single jump. Filter on coverage, not on "
                "`has_imu`."),
            "there is no canyon in here": (
                "Median ground speed is 25-34 m/s on every trace and the host describes "
                "the whole corpus as highway with open sky. Ch5's per-environment beat "
                "cannot be served by picking traces; it has to be served by segmenting "
                "epochs, and even then the contrast is open-highway versus "
                "partly-obstructed-highway."),
            "resid_label_m and wls_label_*": (
                "the cost of believing `derived.csv`'s own timestamp, published so the "
                "trap is a measured number rather than a warning. They are NOT a property "
                "of the data; they are a property of reading it wrong."),
            "doppler_sign_corr_as_logged": (
                "+1 means Android's PseudorangeRateMetersPerSecond already IS a range "
                "rate and must not be negated. The first draft of the loader negated it; "
                "this key is what would have caught that on real data."),
            "THE ELEVATION TREND ONLY APPEARS AFTER DE-BIASING, and that is the find": (
                "On the raw residual the trend RUNS BACKWARDS above 45 deg -- 6.7 m at "
                "30-45 and 26.4 m at 60-90 -- because the top bin contains FOUR signals, "
                "two of which happen to carry the largest constant offsets in the record "
                "(one GPS satellite sits 29.5 m off its constellation's median for all "
                "1727 of its epochs). Remove the per-signal constants and the trend is "
                "monotone and modest: 7.48 / 4.46 / 4.77 / 4.45 / 3.50 m. THE ROW COUNT "
                "IS NOT THE SAMPLE SIZE; the signal count is. No elevation- or "
                "C/N0-weighting claim may be made from this corpus without the "
                "de-biasing and without `n_signals_*` printed beside it."),
            "THE RECEIVER'S FORMAL COVARIANCE IS OVER-CONFIDENT: DIRECTION ROBUST, MAGNITUDE NOT": (
                "On the verify trace, 1746 epochs against survey-grade truth: formal "
                "horizontal 1-sigma 1.30 m against a 3.93 m median error, ANEES 11.18, "
                "trimmed 9.00, median NEES 8.53, ZERO gross outliers -- solid there. "
                "ACROSS THE 11 MATCHED-EPOCH CELLS OF `fleet_json` the trimmed ANEES "
                "runs 0.93 to 9.02 and 10 of 11 sit above 1, so the DIRECTION is a "
                "property of the corpus and the MAGNITUDE is a property of the "
                "device-and-drive. Do not print `wls_anees2` as the corpus's number. "
                "Mechanism: a covariance built from reported code sigmas cannot know "
                "about an error that does not vary, which is the per-signal offsets "
                "seen from the other side."),
            "WHAT THE PER-SIGNAL OFFSETS ARE IS AN OPEN QUESTION": (
                "They are constant over 30 minutes, up to 29.5 m, and NOT explained by "
                "the log's inter-signal-bias columns, which are empty on this phone. "
                "Broadcast ephemeris error, unmodelled satellite hardware bias and a "
                "systematic multipath geometry are all candidates and this cache does not "
                "choose between them. What it does establish is that a single-epoch fix "
                "is still good to 3.9 m, because ~25 satellites and a per-constellation "
                "clock absorb most of the common part."),
            "traces without an inertial stream": (
                "`has_imu` is False for real traces in this subset. IMU presence is a "
                "property of the TRACE, not of the dataset, and any experiment needing "
                "both raw GNSS and inertial data must filter on it rather than assume."),
        }),
    }
    for k, v in verify.items():
        out[f"verify__{k}"] = np.array(v)
    for k, v in confound.items():
        out[f"confound__{k}"] = np.array(v)
    return out


def main():
    d = cache.cache(CACHE_NAME, compute)
    print(f"\nGSDC-2021 subset inventory  ({int(d['n_traces'])} traces, "
          f"{int(d['n_collections'])} collections, {int(d['n_phone_models'])} phone models)")
    print(f"  total truth duration   {float(d['total_truth_duration_s']) / 60:.1f} min")
    print(f"  on disk                {float(d['manifest_total_bytes']) / 1e6:.0f} MB "
          f"over {int(d['manifest_n_files'])} files")
    print(f"  traces with an IMU     {int(d['n_traces_with_imu'])} of {int(d['n_traces'])}"
          f"   (nominal {float(d['imu_rate_min_hz']):.0f}-{float(d['imu_rate_max_hz']):.0f} Hz)")
    print(f"  ... covering >90% of the drive: {int(d['n_traces_with_full_imu_coverage'])}"
          f"   ; without bias columns: {int(d['n_traces_without_imu_bias_columns'])}")
    print(f"  traces with Status     {int(d['n_traces_with_status'])} of {int(d['n_traces'])}")
    print(f"  median speed range     {float(d['speed_p50_min_ms']):.1f}-"
          f"{float(d['speed_p50_max_ms']):.1f} m/s   (every trace is a highway drive)")
    print(f"\nVerification on {str(d['verify_trace'])}:")
    for k in ("wls_anees2", "wls_anees2_trimmed99", "wls_nees2_p50",
              "wls_n_gross_outliers_over_100m", "wls_formal_sigma_h_p50_m",
              "resid_implied_m", "resid_perconst_clock_m", "resid_debiased_m",
              "per_signal_offset_abs_p50_m", "per_signal_offset_abs_max_m", "n_signals",
              "pr_sigma_optimism_factor_debiased",
              "resid_label_m", "resid_no_sagnac_m", "resid_no_isrb_m",
              "epoch_label_offset_p50_ms", "wls_implied_p50_m", "wls_implied_p95_m",
              "wls_label_p50_m", "baseline_p50_m", "baseline_p95_m",
              "snapshot_pos_p50_m", "snapshot_speed_err_p50_ms",
              "doppler_resid_p50_ms", "doppler_sign_corr_as_logged",
              "pr_sigma_optimism_factor", "rr_sigma_optimism_factor",
              "align_corr_forward", "align_gyro_yaw_corr_vs_truth"):
        print(f"  {k:34s} {float(d['verify__' + k]):12.4f}")
    rows = json.loads(str(d["rows_json"]))
    print("\nPer trace:")
    print(f"  {'trace':38s} {'dur_s':>7s} {'eps':>5s} {'sats':>5s} {'CN0':>5s} "
          f"{'IMU Hz':>7s} {'cover':>6s} {'hi_sky':>7s} {'lo_sky':>7s}")
    for r in rows:
        print(f"  {r['key']:38s} {r['truth_duration_s']:7.0f} {r['n_epochs']:5d} "
              f"{r['sats_per_epoch_p50']:5.0f} {r['cn0_p50_dbhz']:5.1f} "
              f"{(r['imu_rate_nominal_hz'] if r['has_imu'] else float('nan')):7.1f} "
              f"{(r['imu_coverage_frac'] if r['has_imu'] else float('nan')):6.2f} "
              f"{r['frac_epochs_high_sky_pooled']:7.2f} {r['frac_epochs_low_sky_pooled']:7.2f}")
    fleet = json.loads(str(d["fleet_json"]))
    if fleet:
        print(f"\nDevice comparison at MATCHED epochs "
              f"(largest within-collection spread {float(d['fleet_err_p50_spread_max']):.2f}x):")
        for col, v in fleet.items():
            print(f"  {col}  ({v['n_matched_epochs']} matched epochs)")
            for ph, c in v["phones"].items():
                print(f"     {ph:10s} err p50={c['err_p50_m']:6.2f} p95={c['err_p95_m']:7.2f} m  "
                      f"sats p50={c['sats_p50']:5.1f}  NEES p50={c['nees2_p50']:7.2f}  "
                      f"ANEES {c['anees2']:9.2f} (trim99 {c['anees2_trimmed99']:7.2f}, "
                      f"{c['n_gross_outliers_over_100m']} gross)")
    if "confound__collection" in d:
        print(f"\nDevice confound in the sky proxy, {str(d['confound__collection'])}, "
              f"{int(d['confound__n_matched_epochs'])} matched epochs:")
        print(f"  {str(d['confound__phone_most_low']):12s} median high-elev sats "
              f"{float(d['confound__median_high_sats_most']):5.1f}  low-sky fraction "
              f"{float(d['confound__frac_low_most']):.2f}")
        print(f"  {str(d['confound__phone_least_low']):12s} median high-elev sats "
              f"{float(d['confound__median_high_sats_least']):5.1f}  low-sky fraction "
              f"{float(d['confound__frac_low_least']):.2f}")

    if os.environ.get("NVMT_FAST", "0") != "1":
        prov = {
            "unit": "GSDC-2021 curated subset inventory (data card evidence)",
            "script": "book/code/ch11/gsdc_inventory.py",
            "cached_arrays": f"book/figures/data/{CACHE_NAME}.npz",
            "data_source": {
                "kind": "real",
                "dataset": f"GSDC-2021, curated subset of {int(d['n_traces'])} traces",
                "citation": gsdc.ATTRIBUTION,
                "license": gsdc.LICENSE,
                "license_source": gsdc.LICENSE_SOURCE,
                "truth": gsdc.TRUTH_KIND,
                "environment_statement": gsdc.HOST_ENVIRONMENT_STATEMENT,
                "raw_bytes_on_disk": int(d["manifest_total_bytes"]),
                "raw_files_on_disk": int(d["manifest_n_files"]),
                "raw_data_committed": False,
            },
            "seed": SEED,
            "span": str(d["span"]),
            "definitions": json.loads(str(d["definitions"])),
            "how_to_read": json.loads(str(d["how_to_read"])),
            "params": {"high_elev_deg": HIGH_ELEV_DEG, "elev_floor_deg": ELEV_FLOOR_DEG,
                       "verify_trace": VERIFY_TRACE.key},
            "headline_numbers": {k: float(np.asarray(d[k])) for k in sorted(d)
                                 if np.asarray(d[k]).shape == ()
                                 and np.asarray(d[k]).dtype.kind in "fiu"},
            "git_commit": _git_commit(),
        }
        (FIGDATA / f"{CACHE_NAME}.prov.json").write_text(json.dumps(prov, indent=2))
        print(f"\nwrote {FIGDATA / (CACHE_NAME + '.prov.json')} "
              f"({len(prov['headline_numbers'])} headline numbers)")


if __name__ == "__main__":
    main()
