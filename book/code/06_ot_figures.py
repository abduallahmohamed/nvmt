#!/usr/bin/env python3
"""Ch6 concept-figure data for the outdoor tracker. Produces five caches under
book/figures/data/:

  06_predict_update_timing.npz (fig:ot-timing)   -- on a real ULISS segment, the
      dense inertial prediction times vs the sparse GPS fix times, and the position
      innovation each fix corrects (the drift accumulated since the last one).
  06_preintegration.npz (fig:ot-preintegration)  -- over a GPS outage, sample-by-sample
      double integration and the preintegrated Delta-v/Delta-p factor trace the SAME
      position, but the factor reaches it at the fix rate and stays bias-correctable.
  06_frames_precision.npz (fig:ot-frames)         -- geodetic<->NED reconstruction error
      vs distance from the anchor: float32 storage sits on a flat metre floor, float64
      is negligible, and the flat-tangent curvature limit rises as distance squared.
  06_coldstart.npz (fig:ot-coldstart)             -- the REAL ULISS route cold-start: the
      reported position 1-sigma (anchored at the first fix; settle time in
      `pos_sigma_settle_s`), the reported HEADING 1-sigma about the VERTICAL (the real
      barrier; `heading_sigma_settle_s`), and the position error vs the independent foot
      truth (a flat GNSS-accuracy floor). The person stands for the first part of the
      record and the sensor is turned fast during it: `walk_start_s`, `fast_turning_*`.
      NO SETTLE TIME IS TYPED HERE ON PURPOSE. RETIRED: this line read "settles ~2 s" until
      2026-08-22 -- a value from before S9 redefined the settle rule (first below the
      threshold and HELD for `settle_dwell_s`), by which time the key said 44.80 s. A
      docstring is text a prose agent reads and no gate checks, so the numbers live in
      the keys and the sidecar note is generated from them.
  06_metrics.npz (fig:ot-metrics)                 -- (a) the position-error CDF on the real
      ULISS route (P50/P90/tail); (b) the ensemble NEES over a synthetic run vs its
      chi-square band (exact injected truth).

Run:  python3 book/code/06_ot_figures.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Only the metrics experiment: python3 book/code/06_ot_figures.py --metrics-only
"""
import json
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, metrics                          # noqa: E402
from sim import tracker as T                            # noqa: E402
from sim import heading as H                            # noqa: E402

# IN_DIR = the COMMITTED origin caches this script READS (06_uliss_track_real.npz).
# Reads must never follow a write redirect, or a redirected run silently skips the
# real-data arm and publishes a synthetic result under a real span.
FIGDATA = HERE.parent / "figures" / "data"
# ... while every WRITE goes through cache.DATA_DIR, which honours NVMT_DATA_DIR.
# `_prov` used to write sidecars straight into the committed directory, so a
# "redirected" run still published them -- a redirect is only as wide as its
# narrowest writer (banked 2026-08-22, same defect found in three Ch9 emitters).
OUT_DIR = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260714
REAL_CFG = dict(gate_chi2=100.0, accel_vrw=0.3, gyro_arw=1.0e-3,
                accel_bias_rw=5.0e-3, gyro_bias_rw=2.0e-5)
WGS84_R = 6371000.0
# the synthetic arm's cold-start skip, used by BOTH the NEES mask and the NIS mask and
# quoted by the cache's span. Named rather than repeated: a span that re-states a clip as
# a literal can drift from the clip the code applied, which is the R4.18 defect one level
# down (Kalman's design rule, span wave 2026-08-26).
SYNTH_WARM_S = 15.0


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _uliss_fixes(z):
    gt, gp, gpstd = z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_pos_std_m"]
    gv, gvstd = z["gnss_vel_ned_ms"], z["gnss_vel_std_ms"]
    return [T.GpsFix(t=float(gt[k]), pos_ned=gp[k], pos_std=gpstd[k],
                     vel_ned=gv[k], vel_std=np.full(3, gvstd[k])) for k in range(len(gt))]


def compute_timing():
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    t = z["imu_t_s"]; acc = z["imu_accel_ms2"] * np.array([1, -1, -1.])
    gyr = z["imu_gyro_rads"] * np.array([1, -1, -1.]); fixes = _uliss_fixes(z)
    res = T.LooselyCoupledEKF(**REAL_CFG).run(
        t, gyr, acc, fixes, q0=T.init_attitude_ned(acc[0]),
        p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    # a 12 s window well into the track
    w0, w1 = 60.0, 72.0
    imu_win = t[(t >= w0) & (t <= w1)]
    fmask = (res.fix_t >= w0) & (res.fix_t <= w1)
    return {"imu_t_s": imu_win - w0, "fix_t_s": res.fix_t[fmask] - w0,
            "fix_innov_m": res.fix_innov_m[fmask], "imu_fs_hz": float(z["imu_fs_hz"]),
            "gps_fs_hz": 1.0, "window_s": w1 - w0,
            "span": (
                f"ULISS S1/TEST_01 as cached in 06_uliss_track_real.npz. The TRACKER runs "
                f"over the whole record (every 3-D NAV-PVT fix, inertial axes flipped "
                f"FLU->FRD, local REAL_CFG with gate_chi2 = {REAL_CFG['gate_chi2']:.0f}, "
                f"seeded q0 from the first accel "
                f"sample and p0/v0 from the first fix); this cache KEEPS ONLY the window "
                f"t = {w0:.0f}-{w1:.0f} s of that run, {len(imu_win)} inertial samples at "
                f"{float(z['imu_fs_hz']):.0f} Hz against {int(fmask.sum())} fixes, with the "
                f"time axis re-zeroed to the window start. The window is a DRAWING excerpt "
                f"chosen for legibility well into the track, not a measurement span: no "
                f"statistic here is a summary of the route. `fix_innov_m` is the innovation "
                f"MAGNITUDE at each of those fixes. One track, one subject. "
                f"FAST and FULL are byte-identical for this cache -- compute_timing has no "
                f"NVMT_FAST branch, so 06_predict_update_timing_fast is the same run under "
                f"another name."),
            "source_kind": "real"}


def compute_preintegration():
    # synthetic so the "same trajectory" claim is against exact truth over a real-length gap
    dur = 60.0
    t, gyr, acc, fixes, tr = T.simulate_tracker_scenario(duration_s=dur, seed=SEED)
    dt = 1.0 / 100.0
    i0 = int(20 * 100); i1 = int(35 * 100)                # a 15 s "outage"
    q0 = tr["quat"][i0]; v0 = tr["vel"][i0]; p0 = tr["pos"][i0]
    R0 = T.rotmat(q0)
    # sample-by-sample double integration (nav frame)
    v = v0.copy(); p = p0.copy(); q = q0.copy()
    di = [p.copy()]
    for k in range(i0, i1):
        a_nav = T.rotmat(q) @ acc[k] + T.G_NED
        p = p + v * dt + 0.5 * a_nav * dt * dt; v = v + a_nav * dt
        q = T.qnorm(T.qmul(q, T.dq_from_omega(gyr[k], dt)))
        di.append(p.copy())
    di = np.array(di)
    # preintegrated factor, evaluated at 1 Hz (the fix rate)
    pre_p = [p0.copy()]; pre_t = [0.0]
    for j in range(i0 + 100, i1 + 1, 100):                # every 1 s
        pre = T.preintegrate(gyr[i0:j], acc[i0:j], dt, np.zeros(3), np.zeros(3))
        dtt = pre.dt_total
        pre_p.append(p0 + v0 * dtt + R0 @ pre.dp + 0.5 * T.G_NED * dtt * dtt)
        pre_t.append(dtt)
    pre_p = np.array(pre_p)
    tt = np.arange(len(di)) * dt
    truth = tr["pos"][i0:i1 + 1]
    return {"t_s": tt, "double_int_xy": di[:, :2], "double_int_perr":
            np.linalg.norm(di - truth, axis=1),
            "preint_t_s": np.array(pre_t), "preint_xy": pre_p[:, :2],
            "truth_xy": truth[:, :2],
            "span": (
                f"ONE synthetic run with exact injected truth: "
                f"sim.tracker.simulate_tracker_scenario(duration_s={dur:.0f}, seed={SEED}). "
                f"Not real data and not an ensemble -- a single seed, shown because the claim "
                f"is an IDENTITY between two integrators rather than a statistic. Scored over "
                f"one simulated outage, samples {i0}-{i1} at {1.0/dt:.0f} Hz, i.e. "
                f"t = {i0*dt:.0f}-{i1*dt:.0f} s ({(i1-i0)*dt:.0f} s), with the time axis "
                f"re-zeroed to the window start. Both arms start from the TRUTH state at the "
                f"window's first sample (attitude, velocity and position taken from the "
                f"simulator, not from a filter) and coast with NO fixes: per-sample double "
                f"integration at {1.0/dt:.0f} Hz against the preintegrated factor evaluated "
                f"every 1 s, the fix rate. Both are run at ZERO assumed bias, so this cache "
                f"shows the bookkeeping equivalence and NOT the bias-correctability claim that "
                f"eq:ot-preint-bias makes. "
                f"FAST and FULL are byte-identical -- compute_preintegration has no NVMT_FAST "
                f"branch, so 06_preintegration_fast is the same run under another name."),
            "source_kind": "synthetic"}


def compute_frames_precision():
    lat0, lon0, h0 = 37.42, -122.08, 30.0
    dists = np.array([1, 3, 10, 30, 100, 300, 1000, 3000, 10000, 30000, 100000.0])
    e32, e64, curv = [], [], []
    for d in dists:
        ned = np.array([d, 0.0, 0.0])
        lat, lon, h = T.ned_to_geodetic(ned, lat0, lon0, h0)
        e64.append(np.linalg.norm(T.geodetic_to_ned(lat, lon, h, lat0, lon0, h0) - ned))
        e32.append(np.linalg.norm(T.geodetic_to_ned(
            np.float64(np.float32(lat)), np.float64(np.float32(lon)),
            np.float64(np.float32(h)), lat0, lon0, h0) - ned))
        # flat-tangent curvature limit: a point d North at the SAME ellipsoidal height
        # dips |Down| ~ d^2/2R below the tangent plane (the error of assuming flat).
        curv.append(abs(T.geodetic_to_ned(lat, lon, h0, lat0, lon0, h0)[2]))
    return {"distance_m": dists, "err_float32_m": np.array(e32),
            "err_float64_m": np.array(e64), "err_curvature_m": np.array(curv),
            "span": (
                f"No dataset and no seed: a deterministic geodesy sweep over {len(dists)} "
                f"STIPULATED distances from {dists[0]:.0f} m to {dists[-1]/1000:.0f} km "
                f"(roughly 1-3 per decade), from ONE anchor at lat {lat0}, lon {lon0}, "
                f"h {h0:.0f} m. "
                f"EVERY SAMPLE POINT LIES DUE NORTH OF THE ANCHOR -- one bearing, not a "
                f"bearing sweep -- so these curves are a demonstration of the two mechanisms' "
                f"SHAPES against distance and not a bound over all directions; the meridian "
                f"and prime-vertical radii differ, so an east-west sweep would not reproduce "
                f"these values exactly. Each point is a round trip ned_to_geodetic -> "
                f"geodetic_to_ned at full double precision (`err_float64_m`) and with the "
                f"geodetic triple passed through float32 storage first (`err_float32_m`); "
                f"`err_curvature_m` is a THIRD quantity and not a round-trip error at all -- "
                f"it is the |Down| component of a point placed at the same ELLIPSOIDAL "
                f"HEIGHT, i.e. how far the ellipsoid falls away from the anchor's tangent "
                f"plane, which is the error of ASSUMING flat rather than an error committed "
                f"by this code. "
                f"FAST and FULL are byte-identical -- compute_frames_precision has no "
                f"NVMT_FAST branch and no random input, so 06_frames_precision_fast is the "
                f"same computation under another name."),
            "source_kind": "derived"}


def compute_coldstart():
    # REAL ULISS route cold-start (sec:ot-coldstart). A loose tracker anchors position at
    # the first fix, so the reported POSITION uncertainty converges quickly relative to the
    # heading (the settle time itself is `pos_sigma_settle_s`, never typed here -- RETIRED
    # 2026-08-22: this comment said "~2 s", a pre-S9 value against a key reading 44.80 s)
    # and the position error against the independent foot truth sits at the consumer-GNSS accuracy
    # floor, not a transient. The real barrier is the HEADING.
    # WHAT THE RECORD SHOWS (corrected 2026-12-15; this comment used to tell a "walks
    # straight, then turns" story that did not happen). The person stands until
    # `walk_start_s`: the foot reference does not move and the GNSS speed has a median
    # of 0.03 m/s (it reads up to about 1 m/s while the sensor is being turned).
    # Inside that stretch, over `fast_turning_start_s`..`fast_turning_end_s`, the gyroscope
    # reads hundreds of deg/s: the sensor is being turned. WHY is not recorded anywhere in
    # the cache. The reported heading sigma settles after walking starts.
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    foot_xy = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    with H.heading_logged():
        r = T.evaluate_uliss_route(
            z["imu_t_s"], z["imu_accel_ms2"], z["imu_gyro_rads"],
            z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_pos_std_m"],
            z["gnss_vel_ned_ms"], z["gnss_vel_std_ms"], z["foot_t_s"], foot_xy)
    res = r["res"]; t = res.t
    pos_sig = np.sqrt(res.P_diag[:, 0] + res.P_diag[:, 1])
    # about the VERTICAL, never P_diag[:, 8] (that is the sensor's z axis; sim.heading)
    head_sig = np.degrees(np.sqrt(res.head_var))
    walk_start, walk_end = H.walk_interval_s(z["foot_t_s"], foot_xy)
    turn0, turn1, turn_s = H.fast_turning_interval_s(z["imu_t_s"], z["imu_gyro_rads"],
                                                     before_s=walk_start)
    gyro_deg = np.degrees(np.linalg.norm(z["imu_gyro_rads"], axis=1))
    gspd = np.linalg.norm(z["gnss_vel_ned_ms"][:, :2], axis=1)
    standing_gnss = gspd[z["gnss_t_s"] < walk_start]
    perr_on_t = np.interp(t, r["foot_t"], r["perr"])
    pos_ss = float(np.median(pos_sig[t > 30])); head_ss = float(np.median(head_sig[t > 60]))

    # ONE DWELL FOR BOTH CHANNELS, AND AN HONESTY KEY BESIDE EACH (Vista, 2026-08-22).
    # The old dwells were 4 s and 8 s, which is short enough that the heading settle
    # fired on a four-second DIP: it reported 52.78 s at a sigma of 17.4 deg, and 10 %
    # of the samples AFTER that moment were back above the same threshold. A settle
    # that its own series violates one time in ten is not a settle.
    #
    # A longer dwell fixes heading cleanly (60 s -> 122.93 s, with ZERO later
    # exceedance) and does NOT fix position, because the position sigma is a SAWTOOTH:
    # it grows between 1 Hz fixes and drops at each one, and later outages push its
    # peaks well above any multiple of the median steady value. No dwell makes it a
    # permanence claim. So the definition is stated for what it is -- a LOCAL dwell
    # property -- and every settle ships with the fraction of later samples that
    # exceed its own threshold, so nobody can read permanence into it.
    SETTLE_DWELL_S = 60.0

    def _settle(sig, ss, mult, hold_s=SETTLE_DWELL_S):
        below = sig < mult * ss
        hold = int(hold_s * (len(t) / (t[-1] - t[0])))
        for i in range(len(t)):
            if below[i] and below[i:min(i + hold, len(t))].all():
                return float(t[i])
        return float("nan")

    def _frac_above_after(sig, ss, mult, settle_s):
        """The honesty key: how often the series goes back above its own threshold
        after the moment the settle statistic reported. Zero means the settle really is
        permanent on this record; anything else bounds what the number may claim."""
        if not np.isfinite(settle_s):
            return float("nan")
        later = sig[t > settle_s]
        return float(np.mean(later > mult * ss)) if later.size else float("nan")

    settle_pos = _settle(pos_sig, pos_ss, 1.5)                # position sigma to steady
    settle_head = _settle(head_sig, head_ss, 3.0)             # heading sigma (the barrier)
    exceed_pos = _frac_above_after(pos_sig, pos_ss, 1.5, settle_pos)
    exceed_head = _frac_above_after(head_sig, head_ss, 3.0, settle_head)
    dec = max(1, len(t) // 2000)
    return {
        "t_s": t[::dec], "pos_err_m": perr_on_t[::dec],
        "reported_sigma_m": pos_sig[::dec], "heading_sigma_deg": head_sig[::dec],
        # KEY NAMES DECLARE THEIR KIND (CH6-R2). Both of these are settles of the
        # filter's REPORTED 1-sigma, not of an error: ULISS carries no attitude truth,
        # and position is anchored at the first fix so its error never has a transient
        # to settle. The old names (settle_s, settle_heading_s, pos_err_floor_m) read as
        # error convergence and re-seeded exactly that claim at six prose sites.
        "pos_sigma_settle_s": settle_pos, "heading_sigma_settle_s": settle_head,
        # published BESIDE each settle, never separately: a settle time without this
        # number is a permanence claim the series may not support (Vista 2026-08-22)
        "pos_sigma_frac_above_threshold_after_settle": exceed_pos,
        "heading_sigma_frac_above_threshold_after_settle": exceed_head,
        "settle_dwell_s": SETTLE_DWELL_S,
        "pos_sigma_init_m": float(pos_sig[0]), "pos_sigma_steady_m": pos_ss,
        "heading_sigma_init_deg": float(head_sig[0]), "heading_sigma_steady_deg": head_ss,
        # Full-resolution numerical witness for Fig's first-minute window. Do not
        # take the maximum of the decimated drawing series below.
        "heading_sigma_max_window_deg": float(np.max(head_sig[(t >= 0.) & (t <= 60.)])),
        "heading_sigma_max_window_start_s": 0.,
        "heading_sigma_max_window_end_s": 60.,
        # what the person and the sensor were doing (sim.heading's two detectors)
        "walk_start_s": walk_start, "walk_end_s": walk_end,
        "fast_turning_start_s": turn0, "fast_turning_end_s": turn1,
        "fast_turning_total_s": turn_s,
        "fast_turning_gyro_median_deg_s": float(np.median(
            gyro_deg[(z["imu_t_s"] >= turn0) & (z["imu_t_s"] <= turn1)])),
        "standing_gnss_speed_median_ms": float(np.median(standing_gnss)),
        "standing_gnss_speed_max_ms": float(np.max(standing_gnss)),
        "standing_frac_of_first_60s": float(min(walk_start, 60.0) / 60.0),
        "standing_frac_of_record": float((walk_start - t[0]) / (t[-1] - t[0])),
        **{f"heading_sigma_at_walk_start{'' if d == 0 else f'_plus_{d}s'}_deg":
           float(np.interp(walk_start + d, t, head_sig)) for d in (0, 5, 10, 20)},
        # the warm-span P50 of the position error -- the same quantity Ch6 publishes
        # as its canonical 5.76 m, not a separate "floor". Named for what it IS.
        "pos_err_warm_p50_m": r["p50"],
        # R4.18: every cache says WHICH POPULATION it was computed over, and (CH6-R2)
        # which quantities admit more than one reading. Added at the v2 re-publish.
        # The flag that stood here -- "the other four Ch6 caches predate the rule and
        # would fail it on a recompute, not fixed here" -- is DELETED ON RESOLUTION
        # (2026-08-26, span wave): all four now carry spans, as do the two in
        # 06_outage_gating.py and 06_benchmark. A guard that survives its own resolution
        # is worse than none, because the next reader acts on it.
        "span": ("ULISS S1/TEST_01, the WHOLE record as cached in 06_uliss_track_real.npz "
                 "(inertial decimated to 50 Hz, every 3-D NAV-PVT fix, foot reference on its "
                 "own native span, which outruns the inertial record), scored by sim.tracker.evaluate_uliss_route. "
                 "pos_err_warm_p50_m is a P50 over the WARM span only (foot_t > "
                 "sim.tracker.ULISS_WARM_S); the plotted series are the whole record, "
                 "decimated for drawing. The person STANDS from t = 0 to walk_start_s and "
                 "walks from there to walk_end_s; the first 60 s are standing throughout. "
                 "One track, one subject -- a filter-level "
                 "demonstration, never a population claim."),
        "definitions": json.dumps({
            "pos_sigma_settle_s": (f"first time the filter's REPORTED position 1-sigma "
                                   f"falls below 1.5x its steady value and stays below for "
                                   f"the next {SETTLE_DWELL_S:.0f} s. A settle of CONFIDENCE, "
                                   f"not of error. It is a LOCAL dwell property and NOT a "
                                   f"permanence claim: the position sigma is a sawtooth "
                                   f"(growing between 1 Hz fixes, dropping at each) and later "
                                   f"outages push its peaks back above the threshold, which "
                                   f"is exactly what "
                                   f"`pos_sigma_frac_above_threshold_after_settle` reports. "
                                   f"Quote the two together or neither."),
            "heading_sigma": ("1-sigma of the rotation error about the VERTICAL, "
                              "sqrt((R P_att R^T)[2,2]), R = body->NED. Until 2026-12-15 "
                              "every heading_sigma_* key read entry 8 of the diagonal, the "
                              "sensor's own z axis and not heading."),
            "walk_start_s": (f"first foot-reference step > {H.WALK_STEP_M} m after t=0 that "
                             f"opens {H.WALK_HOLD_S:.0f} s covering >= {H.WALK_NET_M:.0f} m "
                             f"net; walk_end_s is the mirror image."),
            "fast_turning_start_s": (f"first and last instant before walk_start_s at which "
                                     f"the {H.FAST_TURN_WINDOW_S:.0f} s median gyroscope "
                                     f"magnitude exceeds {H.FAST_TURN_DEG_S:.0f} deg/s; "
                                     f"fast_turning_total_s is the time above it. The sensor "
                                     f"is turned while the foot reference does not move. Why "
                                     f"is not recorded."),
            "standing_frac": ("share of the window (first 60 s, or the inertial record) that "
                              "lies before walk_start_s."),
            "heading_sigma_settle_s": (f"same rule on the REPORTED heading 1-sigma (3x steady, "
                                       f"held {SETTLE_DWELL_S:.0f} s). Also confidence, not "
                                       f"error: ULISS has no attitude reference, so no heading "
                                       f"error exists to measure on this route. Later "
                                       f"exceedance of the threshold: {exceed_head:.3f}."),
            "heading_sigma_max_window_deg": ("Maximum REPORTED heading 1-sigma over original "
                                             "50 Hz tracker epochs in inclusive [0,60] s; "
                                             "computed before plot decimation. Not heading error."),
            "settle_dwell_s": ("the dwell both settles must hold for, in seconds. ONE value "
                               "for both channels so the two numbers are comparable."),
            "frac_above_threshold_after_settle": ("fraction of samples AFTER the reported "
                                                  "settle that are back above that settle's "
                                                  "own threshold. Zero means the settle is "
                                                  "permanent on this record; anything else "
                                                  "bounds what the settle time may claim. "
                                                  "Published beside every settle because a "
                                                  "settle without it reads as permanence."),
            "pos_err_warm_p50_m": ("P50 of the position error against the independent "
                                   "foot-mounted reference over the warm span. This is the "
                                   "same quantity Ch6 publishes as its canonical route "
                                   "accuracy, not a separate 'floor'."),
            "why_position_has_no_transient": ("evaluate_uliss_route seeds p0 = fixes[0].pos_ned, "
                                              "so position starts ON the first GNSS fix and its "
                                              "error sits at the receiver's accuracy from t=0. "
                                              "There is no position-error transient to settle "
                                              "on this route, which is what the old key names "
                                              "implied and what CH6-R2 repaired."),
        }),
        "source_kind": "real",
    }


def compute_metrics():
    # (a) real ULISS position-error CDF vs the independent foot truth -- the SAME
    # evaluator (sim.tracker.evaluate_uliss_route) the benchmark uses, so the CDF's
    # P50/P90 and the benchmark ladder are the identical route + numbers to the digit.
    z = np.load(FIGDATA / "06_uliss_track_real.npz", allow_pickle=True)
    ur = T.evaluate_uliss_route(
        z["imu_t_s"], z["imu_accel_ms2"], z["imu_gyro_rads"],
        z["gnss_t_s"], z["gnss_pos_ned_m"], z["gnss_pos_std_m"],
        z["gnss_vel_ned_ms"], z["gnss_vel_std_ms"],
        z["foot_t_s"], np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1))
    perr = ur["perr"][ur["warm"]]                      # score over the warm span, as the benchmark does
    perr_s = np.sort(perr); cdf = np.arange(1, len(perr_s) + 1) / len(perr_s)
    # (b) synthetic ensemble NEES vs chi-square band (exact truth)
    n_mc = 5 if FAST else 25
    dur_s = 60.0 if FAST else 90.0          # bound to a name so the span cannot drift from the arm
    nees_runs = []; nis_all = []
    for s in range(n_mc):
        ts, gy, ac, fx, tr = T.simulate_tracker_scenario(duration_s=dur_s, seed=SEED + s)
        r = T.LooselyCoupledEKF().run(ts, gy, ac, fx, q0=T.init_attitude_ned(ac[0]),
                                      p0=fx[0].pos_ned, v0=fx[0].vel_ned, retain_pv_covariance=True)
        warm = ts > SYNTH_WARM_S
        err = np.concatenate([r.pos - tr["pos"], r.vel - tr["vel"]], axis=1)[warm]
        cov = r.P_pv[warm]  # FULL marginal; position/velocity correlations matter
        nees_runs.append(metrics.nees(err, cov))
        nis_all.append(r.nis[np.array(r.fix_t) > SYNTH_WARM_S])
    m = min(len(a) for a in nees_runs)
    runs = np.stack([a[:m] for a in nees_runs])
    ens = runs.mean(0)
    lo, hi = metrics.chi2_consistency_bounds(6, n_mc)
    nis = np.concatenate(nis_all)
    nis_lo, nis_hi = metrics.chi2_consistency_bounds(3, len(nis))
    tt = ts[warm][:m]
    return {"cdf_err_m": perr_s[::3], "cdf": cdf[::3],
            # identical to 06_benchmark's u_pos_err_* (same evaluator) -> P50/P90/P99, plus
            # the walk length + NIS for the panel annotation (no cache disagreement).
            "cdf_p50": ur["p50"], "cdf_p90": ur["p90"], "cdf_p99": ur["p99"],
            "cdf_track_len_m": ur["track_len_m"], "cdf_nis_mean": ur["nis_mean"],
            "nees_t_s": tt[::10], "nees_series": ens[::10],
            # authoritative NEES statistic = the FULL (undecimated) ensemble mean; the
            # decimated nees_series above is for plotting only (its subsample mean drifts).
            "nees_ens_mean": float(ens.mean()),
            "nees_ens_p50": float(np.percentile(ens, 50)),
            "nees_ens_p90": float(np.percentile(ens, 90)),
            "nees_ens_p95": float(np.percentile(ens, 95)),
            "nees_ens_max": float(ens.max()),
            "nees_ens_below_band_fraction": float(np.mean(ens < lo)),
            "nees_ens_above_band_fraction": float(np.mean(ens > hi)),
            "nees_ens_in_band_fraction": float(np.mean((ens >= lo) & (ens <= hi))),
            "nees_ens_outside_band_fraction": float(np.mean((ens < lo) | (ens > hi))),
            "nees_ens_mean_in_band": bool(lo <= ens.mean() <= hi),
            "nees_runs": runs, "nees_full_t_s": tt,
            "nees_n_runs": n_mc, "nees_n_scored_epochs_per_run": m,
            "nees_seed_start": SEED, "nees_seed_end": SEED+n_mc-1,
            "nees_covariance_kind": "full 6x6 position-velocity marginal",
            "definitions": json.dumps({
                "nees": "At each warm epoch e=[p-p_truth,v-v_truth], e.T solve(P_pv,e); P_pv is the full posterior 6x6 marginal logged at that same output epoch.",
                "nees_ens_statistics": "Ensemble mean over independent scenario seeds at each epoch, then descriptive P50/P90/P95/max/mean and in/outside-band fractions over the FULL undecimated warm time grid. Correlated time samples are not independent coverage trials.",
                "nees_band": "Nominal pointwise 95% chi-square band for ensemble size nees_n_runs and six state dimensions, under linear-Gaussian correctly specified consistency assumptions. Comparing a time-average with this band is descriptive, not an additional formal coverage test.",
                "experiment_limits": "Unchanged historical simulator, initialization, filter and tuning. Exact synthetic truth is available, but excitation and exact truth do not themselves prove the covariance model consistent. No parameter was retuned to put the result in band.",
                "populations": "Synthetic NEES/NIS panel and independent-reference real ULISS error-CDF panel are separate; no real-reference NEES is inferred."}),
            "nees_dof": 6, "nees_lo": lo, "nees_hi": hi,
            # synthetic NIS (dof 3) for a small annotation on the consistency panel
            "nis_mean": float(nis.mean()), "nis_dof": 3, "nis_lo": nis_lo, "nis_hi": nis_hi,
            "span": (
                f"TWO POPULATIONS in one cache; no key mixes them. "
                f"(a) REAL, the `cdf_*` keys: ULISS S1/TEST_01 as cached in "
                f"06_uliss_track_real.npz, scored by sim.tracker.evaluate_uliss_route against "
                f"the independent foot-mounted reference. The CDF and cdf_p50/p90/p99 cover "
                f"the WARM span only (foot samples with t > sim.tracker.ULISS_WARM_S = "
                f"{T.ULISS_WARM_S:.0f} s), {len(perr)} of {len(ur['perr'])} foot samples, and "
                f"the plotted curve is decimated 1-in-3 while the percentiles are not. "
                f"`cdf_nis_mean` is the ONE key on a different span: it is the mean over ALL "
                f"processed fixes, warm and cold, because evaluate_uliss_route computes it "
                f"that way. The foot reference is RIGIDLY ALIGNED TO THIS RUN'S OWN ESTIMATE "
                f"(align_trajectory_2d), so a constant offset and rotation between the foot "
                f"frame and the NED anchor are removed before scoring. One track, one subject "
                f"-- a filter-level demonstration, never a population claim. "
                f"(b) SYNTHETIC, the `nees_*`/`nis_*` keys: {n_mc} runs of "
                f"sim.tracker.simulate_tracker_scenario at {dur_s:.0f} s, seeds "
                f"{SEED}-{SEED + n_mc - 1}, exact injected truth, at the tracker's DEFAULT "
                f"config rather than the real route's, scored over t > {SYNTH_WARM_S:.0f} s "
                f"(the same constant masks both the NEES and the NIS samples). "
                f"THE ARMS DIFFER: this is the {'FAST/smoke' if FAST else 'FULL'} arm. The "
                f"real half above is identical in both arms, but the synthetic half is not, "
                f"and the difference is not only noise -- `nees_lo`/`nees_hi` are "
                f"chi2_consistency_bounds(6, n_mc) and `nis_lo`/`nis_hi` are "
                f"chi2_consistency_bounds(3, {len(nis)}), so THE BANDS THEMSELVES MOVE WITH "
                f"THE ARM (fewer runs, wider band). A FAST in-band verdict is not a FULL "
                f"in-band verdict. `nees_ens_mean` is the mean of the UNDECIMATED ensemble "
                f"curve; `nees_series` is decimated 1-in-10 for drawing and its own mean "
                f"drifts from that scalar. Full 6x6 position-velocity covariance is used, including "
                f"its off-diagonal correlations; the prior diagonal-only statistic is superseded."),
            "source_kind": "mixed"}


def _prov(name, fig, note, kind="mixed", source=None, params=None):
    ds = {"kind": kind, "note": note}
    ds.update(source if source is not None else {
        "uliss": "ULISS S1/TEST_01 (Fu 2023, Etalab-2.0)",
        "synthetic": "sim.tracker.simulate_tracker_scenario (exact truth)"})
    (OUT_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": fig, "script": "book/code/06_ot_figures.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "data_source": ds, "git_commit": _git(),
        **({"params": params} if params is not None else {})}, indent=2))


def write_metrics_provenance(name, data):
    keys = ("nees_ens_mean", "nees_ens_p50", "nees_ens_p90", "nees_ens_p95",
            "nees_ens_max", "nees_ens_in_band_fraction", "nees_ens_outside_band_fraction",
            "nees_ens_below_band_fraction", "nees_ens_above_band_fraction",
            "nees_ens_mean_in_band", "nees_lo", "nees_hi", "nees_n_runs",
            "nees_n_scored_epochs_per_run", "nees_seed_start", "nees_seed_end")
    params = {k: np.asarray(data[k]).item() for k in keys}
    params["working_tree_sources"] = {str(p.relative_to(HERE.parents[1])): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [Path(__file__), HERE/'sim/tracker.py', HERE/'sim/metrics.py']}
    params["definitions"] = json.loads(str(data["definitions"]))
    params["span"] = str(data["span"])
    _prov(name, "fig:ot-metrics", "Independent-reference ULISS CDF and exact-truth synthetic six-state NEES using the full position-velocity covariance marginal; no consistency verdict presumed.",
          params=params)
    return params


def publish_metrics_only():
    """Recompute only 06_metrics for the selected arm, through its producer path."""
    name = "06_metrics" + ("_fast" if FAST else "")
    data = compute_metrics()
    cache.require_span(name, data)
    np.savez(OUT_DIR / f"{name}.npz", **data)
    params = write_metrics_provenance(name, data)
    print(name, json.dumps(params), flush=True)


def main():
    print(f"=== 06_ot_figures (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    dt_ = cache.cache("06_predict_update_timing" + sfx, compute_timing)
    dp = cache.cache("06_preintegration" + sfx, compute_preintegration)
    df = cache.cache("06_frames_precision" + sfx, compute_frames_precision)
    dc = cache.cache("06_coldstart" + sfx, compute_coldstart)
    dm = cache.cache("06_metrics" + sfx, compute_metrics)

    def f(d, k):
        return float(np.asarray(d[k]))
    print(f"\n  timing: {len(dt_['imu_t_s'])} IMU predicts vs {len(dt_['fix_t_s'])} GPS fixes in "
          f"{f(dt_,'window_s'):.0f}s; per-fix drift corrected P50 {np.percentile(dt_['fix_innov_m'],50):.2f} m")
    print(f"  preintegration: double-int vs preint final-pos diff "
          f"{np.linalg.norm(dp['double_int_xy'][-1]-dp['preint_xy'][-1]):.2e} m (same trajectory)")
    print(f"  frames: @100km float32 {f(df,'err_float32_m') if False else df['err_float32_m'][-1]:.2f} m "
          f"| float64 {df['err_float64_m'][-1]:.2e} m | curvature {df['err_curvature_m'][-1]:.1f} m")
    print(f"  frames: float32 floor P50 {np.percentile(df['err_float32_m'],50):.2f} m (flat, data-type)")
    print(f"  cold start (REAL ULISS): reported position sigma {f(dc,'pos_sigma_init_m'):.1f}->{f(dc,'pos_sigma_steady_m'):.1f} m "
          f"settles {f(dc,'pos_sigma_settle_s'):.1f} s. Position is anchored at the first "
          f"fix, so its ERROR has no transient: warm-span P50 {f(dc,'pos_err_warm_p50_m'):.1f} m (GNSS accuracy)")
    print(f"    HEADING is the barrier: reported sigma {f(dc,'heading_sigma_init_deg'):.0f}->{f(dc,'heading_sigma_steady_deg'):.0f} deg, "
          f"settling at {f(dc,'heading_sigma_settle_s'):.0f} s; standing until {f(dc,'walk_start_s'):.1f} s, sensor turned fast "
          f"{f(dc,'fast_turning_start_s'):.1f}-{f(dc,'fast_turning_end_s'):.1f} s")
    print(f"  metrics: ULISS CDF P50 {f(dm,'cdf_p50'):.2f} P90 {f(dm,'cdf_p90'):.2f} P99 {f(dm,'cdf_p99'):.2f} m "
          f"(walk {f(dm,'cdf_track_len_m'):.1f}m, NIS {f(dm,'cdf_nis_mean'):.2f}); "
          f"NEES ens-mean {f(dm,'nees_ens_mean'):.2f} band [{f(dm,'nees_lo'):.2f},{f(dm,'nees_hi'):.2f}]")

    if not FAST:
        _prov("06_predict_update_timing", "fig:ot-timing", "real predict/correct timing", "real")
        _prov("06_preintegration", "fig:ot-preintegration", "double-int vs preint over a gap", "synthetic")
        _prov("06_frames_precision", "fig:ot-frames", "float32/64 + curvature vs distance", "synthetic")
        # GENERATED FROM THE KEYS, never typed. RETIRED: the previous note carried "sigma
        # settles ~2 s" from an emitter run that predated S9's settle redefinition, so the
        # sidecar -- the artifact a prose agent trusts most -- contradicted its own
        # cache by a factor of twenty. Every number below is read out of `dc`.
        _prov("06_coldstart", "fig:ot-coldstart",
              f"REAL ULISS route cold-start: reported position sigma + reported heading "
              f"sigma + position error vs time. Position is ANCHORED AT THE FIRST FIX, so "
              f"its error has no transient to settle -- it sits at the consumer-GNSS "
              f"accuracy from the start (pos_err_warm_p50_m = "
              f"{f(dc,'pos_err_warm_p50_m'):.2f} m) and only the REPORTED sigma settles "
              f"(pos_sigma_settle_s = {f(dc,'pos_sigma_settle_s'):.2f} s, from "
              f"{f(dc,'pos_sigma_init_m'):.2f} m to {f(dc,'pos_sigma_steady_m'):.2f} m). "
              f"The person stands until walk_start_s = {f(dc,'walk_start_s'):.2f} s (foot "
              f"reference still, median GNSS speed {f(dc,'standing_gnss_speed_median_ms'):.2f} m/s) while the sensor is turned fast from "
              f"{f(dc,'fast_turning_start_s'):.1f} to {f(dc,'fast_turning_end_s'):.1f} s; why is "
              f"not recorded. Heading is the barrier: its reported sigma about the vertical is "
              f"{f(dc,'heading_sigma_at_walk_start_deg'):.1f} deg at walk start and "
              f"{f(dc,'heading_sigma_at_walk_start_plus_20s_deg'):.1f} deg 20 s later "
              f"(heading_sigma_settle_s = "
              f"{f(dc,'heading_sigma_settle_s'):.2f} s, {f(dc,'heading_sigma_init_deg'):.1f} "
              f"deg to {f(dc,'heading_sigma_steady_deg'):.2f} deg). BOTH settles use the "
              f"same rule -- first below the threshold AND held for settle_dwell_s = "
              f"{f(dc,'settle_dwell_s'):.0f} s -- and ULISS carries no attitude truth, so "
              f"both are settles of the filter's own REPORTED uncertainty, never of a "
              f"measured error. Read each beside its own "
              f"*_frac_above_threshold_after_settle (position "
              f"{f(dc,'pos_sigma_frac_above_threshold_after_settle'):.3f}, heading "
              f"{f(dc,'heading_sigma_frac_above_threshold_after_settle'):.3f}): a settle "
              f"without it reads as permanence, and the position sigma is a sawtooth that "
              f"goes back above its threshold at later outages",
              kind="real", source={"uliss": "ULISS S1/TEST_01 (Fu 2023, Etalab-2.0), real pedestrian "
                                    "route + independent foot-mounted truth; nvmt loosely-coupled tracker"},
              params={key: f(dc, key) for key in dc
                      if key.startswith(("heading_sigma_", "walk_", "fast_turning_", "standing_"))
                      and np.ndim(dc[key]) == 0})
        write_metrics_provenance("06_metrics", dm)
    print("\nDone.")


if __name__ == "__main__":
    if "--metrics-only" in sys.argv:
        publish_metrics_only()
    else:
        main()
