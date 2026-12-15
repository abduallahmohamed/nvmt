"""Ch7 `sec:mm-case-study` / fallback ladder: what a real GNSS dropout looks like.

Source: Mobile-GVIO IO-3 (Zenodo 10.5281/zenodo.20525157, CC-BY-4.0,
verified from the Zenodo API license field). REAL data, EVALUATION ONLY
(MAESTRO RULING CH7-R4.3). Ground truth is Fast-LIO2 LiDAR-inertial mapping,
time-aligned to the phone's inertial clock by this loader's |omega|
cross-correlation (the dataset ships no alignment; see `sim.loaders.mobile_gvio`).

The finding this cache carries (CORRECTED, R4.33): indoors the phone still
REPORTS a fix (NavSatStatus.status == 0, never NO_FIX), it keeps reporting at
very nearly its nominal 1 Hz, and its reported position keeps tracking the
walker. Exactly ONE channel degrades, and it is the one nobody looks at: the
receiver's own sigma_h inflates by more than an order of magnitude. That is a
worse thing to be handed than a silent receiver, because neither the cadence
nor the track warns you -- and it is why R-inflation (not a gate) is the honest
first defence, exactly the split Ch6 `sec:ot-measurement-practice` establishes.

The earlier "the position freezes" reading was a QUANTITY MISMATCH and is
retracted: it divided a bounding SPAN by a PATH LENGTH. This route is a CLOSED
LOOP (646.7 m of path, 9.9 m of net displacement), which is the worst possible
geometry for a span statistic -- the ratio is small there for a PERFECT receiver
too, so it measured the walk and not the receiver.

The statistic that actually settles it is PATH LENGTH against PATH LENGTH over
the same timestamps (`fix_path_over_truth_path`), because a frozen or sticky
receiver reports a SHORT path while the walker keeps moving and a loop cannot
disguise that. Measured: 809.7 m of reported path against 612.1 m walked, so
1.32 -- a third MORE ground, the opposite of frozen. Read its DIRECTION and not
its size: path length only ever grows with noise. Same-kind extents agree
(`fix_span_over_truth_span` = 1.07).

Run: python3 book/code/07_gvio_dropout.py      (BOOK_REFRESH_DATA=1 to recompute)
Emits book/figures/data/07_gvio_dropout.npz
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim.cache import cache                                    # noqa: E402
from sim.loaders import load_mobile_gvio_sequence              # noqa: E402

# UPGRADED Indoor-2 -> IO-3 as a versioned re-publish (MAESTRO RULING R4.19(i)):
# IO-3 carries 519 s with 487 fixes and full-span truth, so it shows a real dropout
# AND the recovery after it, which is what the fallback ladder needs; Indoor-2 had
# only 10 fixes inside the analysis window and no recovery to show. IO-3's bag is
# paired with IO-2's ground truth, which is a packaging defect in the publisher's
# archive rather than a choice here -- IO-3's own truth file is 18 days off its own
# bag and correlates at noise level. The pairing is measured and lives in
# sim.loaders.mobile_gvio.MEASURED_BAG_TRUTH_PAIRING.
SEQ = "IO-3"
PREVIOUS_SEQ = "Indoor-2"
R_EARTH_M = 6371000.0


def _local_xy(lat_deg, lon_deg, lat0, lon0):
    """Equirectangular metres about (lat0, lon0). Fine over the tens of metres
    this sequence spans; we only ever use it for displacement magnitudes."""
    k = np.pi / 180.0
    x = (np.asarray(lon_deg) - lon0) * k * R_EARTH_M * np.cos(lat0 * k)
    y = (np.asarray(lat_deg) - lat0) * k * R_EARTH_M
    return x, y


def compute():
    d = load_mobile_gvio_sequence(SEQ)
    imu, g, tr = d["imu"], d["gnss"], d["truth"]
    if tr is None or "t_imu_s" not in tr:
        raise RuntimeError("Mobile-GVIO truth missing or unaligned; refusing to cache")

    # ---- truth on the inertial clock -------------------------------------
    t_tr = tr["t_imu_s"]
    pos = tr["pos_m"]
    step = np.linalg.norm(np.diff(pos, axis=0), axis=1)
    path_m = float(step.sum())
    net_m = float(np.linalg.norm(pos[-1] - pos[0]))
    dt = np.diff(t_tr)
    v = step / np.maximum(dt, 1e-9)
    w = max(int(round(1.0 / np.median(dt))), 1)
    v_s = np.convolve(v, np.ones(w) / w, mode="same")

    # ---- GNSS inside the inertial window ---------------------------------
    m = g["in_imu_window"]
    t_fix = g["t_imu_s"][m]
    sig = np.sqrt(g["cov"][m, 0])
    lat, lon = g["lat_deg"][m], g["lon_deg"][m]
    gaps = np.diff(t_fix)
    gx, gy = _local_xy(lat, lon, float(lat[0]), float(lon[0]))
    fix_disp_m = np.hypot(gx - gx[0], gy - gy[0])           # from the first fix
    fix_span_m = float(np.hypot(gx.max() - gx.min(), gy.max() - gy.min()))

    # What the walker did between the first and last in-window fix, measured several
    # ways, because the difference between them is the whole of R4.33. The PATH is
    # distance travelled; the SPAN is how far apart the extremes are. This route is a
    # CLOSED LOOP -- it returns to within a few per cent of its own path length of
    # where it started -- so the path exceeds the span by a large factor for ANY
    # receiver, perfect or not, and a span-over-path ratio measures the LOOP, not the
    # receiver.
    i0 = int(np.searchsorted(t_tr, t_fix[0]))
    i1 = int(np.searchsorted(t_tr, t_fix[-1]))
    truth_path_over_fixes_m = float(step[i0:i1].sum())
    win = pos[i0:i1 + 1]
    truth_span_over_fixes_m = float(np.hypot(win[:, 0].max() - win[:, 0].min(),
                                             win[:, 1].max() - win[:, 1].min()))
    truth_net_over_fixes_m = float(np.linalg.norm(win[-1, :2] - win[0, :2]))
    truth_max_disp_over_fixes_m = float(np.linalg.norm(win[:, :2] - win[0, :2],
                                                       axis=1).max())

    # THE LIKE-FOR-LIKE STATISTIC (the one a frozen receiver cannot survive): PATH
    # LENGTH against PATH LENGTH. A sticky or frozen receiver reports a SHORT path
    # while the walker keeps moving, and unlike a span that verdict is not defeated by
    # a closed loop. Both sides are summed over the SAME timestamps -- the truth is
    # decimated onto the fix times -- because a path length grows with sampling rate
    # and comparing a 1 Hz sum against a 10 Hz sum would not be like for like. The
    # rate sensitivity is published (`truth_path_rate_inflation_x`) rather than
    # assumed negligible.
    truth_xy_at_fix = np.stack([np.interp(t_fix, t_tr, pos[:, 0]),
                                np.interp(t_fix, t_tr, pos[:, 1])], axis=1)
    truth_path_at_fix_times_m = float(
        np.sum(np.linalg.norm(np.diff(truth_xy_at_fix, axis=0), axis=1)))
    fix_path_m = float(np.sum(np.hypot(np.diff(gx), np.diff(gy))))
    # The rate-inflation control must vary the RATE ONLY. `truth_path_over_fix_window_m`
    # is a 3-D path and the decimated one is horizontal, so dividing those two would
    # blend the vertical component into what is supposed to be a sampling-rate figure --
    # the same mixed-kind mistake one level down, caught on this statistic's first run.
    # The horizontal full-rate path is therefore computed and published separately.
    truth_path_2d_over_fixes_m = float(
        np.sum(np.linalg.norm(np.diff(pos[i0:i1 + 1, :2], axis=0), axis=1)))

    # The truth's displacement-from-first, matching `fix_disp_from_first_m`: horizontal,
    # and referenced to the truth sample nearest the FIRST FIX'S TIMESTAMP rather than
    # to the truth's own element 0. The two records do not start at the same instant, so
    # indexing from element 0 would bake a constant head-start into the comparison and
    # it would read as tracking error from the very first sample.
    j0 = int(np.argmin(np.abs(t_tr - t_fix[0])))
    truth_disp_m = np.linalg.norm(pos[:, :2] - pos[j0, :2], axis=1)

    # Does the reported track follow the reference? Each curve is distance from its own
    # start, so this is a SHAPE comparison on a shared clock, not an absolute position
    # error: the fixes are geodetic and the truth is in the LiDAR solution's own local
    # frame, with no published transform between them.
    disp_resid = np.abs(fix_disp_m - np.interp(t_fix, t_tr, truth_disp_m))

    # ---- whole-log stale-fix structure (all fixes, incl. outdoors) --------
    LAT, LON = g["lat_deg"], g["lon_deg"]
    same = (np.diff(LAT) == 0) & (np.diff(LON) == 0)
    runs, cur = [], 0
    for s in same:
        if s:
            cur += 1
        elif cur:
            runs.append(cur + 1)
            cur = 0
    if cur:
        runs.append(cur + 1)
    runs = np.array(runs) if runs else np.zeros(0)
    sig_all = np.sqrt(g["cov"][:, 0])

    return {
        # provenance / scope
        "sequence": SEQ, "license": "CC-BY-4.0",
        "span": (f"Mobile-GVIO {SEQ}, the WHOLE logged sequence: every satellite fix in "
                 "the log and the full-span ground truth, so the dropout AND the "
                 "recovery after it are both inside the scored window. Versioned "
                 f"re-publish superseding {PREVIOUS_SEQ}, whose analysis window held "
                 "only 10 fixes and showed no recovery (R4.19(i))"),
        "definitions": json.dumps({
            "truth_pairing": (f"{SEQ}'s bag is scored against IO-2's ground truth. This is "
                              "a MEASURED pairing, not a choice: this sequence's own truth "
                              "file is 18 days off its own bag and correlates at noise "
                              "level. See sim.loaders.mobile_gvio."
                              "MEASURED_BAG_TRUTH_PAIRING"),
            "time_alignment": "|omega| cross-correlation between the phone IMU and the "
                              "Fast-LIO2 truth; the dataset ships no alignment, so the "
                              "correlation peak and its sharpness are published alongside",
            "fix_status": ("the phone REPORTS a fix throughout (status never NO_FIX) and "
                           "keeps reporting at very nearly its nominal rate. The ONLY "
                           "channel that degrades is the receiver's own reported "
                           "accuracy, which inflates by more than an order of magnitude "
                           "-- which is why R-inflation rather than a gate is the honest "
                           "first defence. Read `fix_rate_in_window_hz` before describing "
                           "this as a rate collapse: that was the INDOOR-2 signature "
                           "(0.10 Hz, 10 fixes in 102 s) and it does NOT hold on this "
                           "sequence, which keeps ~0.94 Hz across the whole 519 s. Do not "
                           "describe the position as frozen either -- see "
                           "`fix_span_over_truth_path`."),
            "fix_span_over_truth_path": (
                "ROUTE-GEOMETRY CONTEXT, NOT TRACKING QUALITY. fix_span_m (a bounding-box "
                "DIAGONAL, kind: extent) divided by truth_path_over_fix_window_m (a PATH "
                "LENGTH, kind: distance travelled) -- DELIBERATELY MIXED-KIND, and the "
                "mixing is declared here because that is the only condition under which "
                "such a ratio may ship. What it measures is the ROUTE: this sequence is a "
                "CLOSED LOOP (646.7 m of path, 9.9 m net displacement over the whole "
                "record; 621.9 m of path and 24.5 m net over the fix window), and a loop "
                "drives any span-over-path ratio toward zero for a PERFECT receiver just "
                "as hard as for a broken one. A perfect receiver on this walk reports the "
                "same ~0.41. The key is kept only because an earlier revision quoted it as "
                "evidence that the position had frozen (RETRACTED, R4.33) and the "
                "retraction should stay auditable. For tracking use "
                "`fix_path_over_truth_path` first and `fix_span_over_truth_span` second."),
            "fix_path_over_truth_path": (
                "THE LIKE-FOR-LIKE STATISTIC, and the one a frozen receiver cannot "
                "survive: fix_path_m over truth_path_at_fix_times_m, PATH LENGTH over "
                "PATH LENGTH, both summed over the SAME fix timestamps. A sticky or "
                "frozen receiver reports a SHORT path while the walker keeps moving, so "
                "this would read well BELOW 1; unlike a span ratio it is not defeated by "
                "a closed loop. MEASURED HERE: 1.32 -- the reported track covers about a "
                "third MORE ground than the walker did, which is the opposite of frozen "
                "and agrees with `fix_span_over_truth_span` > 1. READ THE DIRECTION, NOT "
                "THE MAGNITUDE: path length is a noise-AMPLIFYING statistic, because any "
                "unbiased jitter in a position series adds length and never removes it, "
                "and at 14 m of reported uncertainty against ~1.2 m of real travel per "
                "second the excess is wander rather than over-travel. Above 1 refutes "
                "freezing; it does not quantify how far the receiver moved."),
            "truth_path_rate_inflation_x": (
                "HORIZONTAL truth path at its native ~10 Hz divided by the HORIZONTAL "
                "path decimated onto the ~1 Hz fix timestamps -- rate is the only thing "
                "that differs between numerator and denominator. Published because a "
                "path length is not sampling-rate invariant, so "
                "`fix_path_over_truth_path` would be meaningless if the two sides were "
                "summed at different rates. Measured 1.004: decimation costs 0.4 % and "
                "the comparison is genuinely like for like. Note that "
                "`truth_path_over_fix_window_m` is a 3-D path and must NOT be used here; "
                "dividing it by the decimated horizontal one blends the vertical "
                "component into a sampling-rate figure and reads 1.6 % (that mistake was "
                "made and caught on this statistic's first run -- the mixed-kind class "
                "one level down). The vertical part ships separately as "
                "`truth_path_vertical_inflation_x`."),
            "truth_path_vertical_inflation_x": (
                "3-D truth path over horizontal truth path, same samples: how much of "
                "the walker's travel is vertical. About 1.2 % on this indoor-to-outdoor "
                "walk, whose truth spans roughly 6.7 m in height."),
            "fix_span_over_truth_span": (
                "fix_span_m divided by truth_span_over_fix_window_m: bounding-box "
                "diagonal over bounding-box diagonal, the same quantity on both sides "
                "and over the same time window. Above 1 means the reported track covers "
                "MORE ground than the reference, which is what happens here -- so the "
                "reported position did not freeze, did not shrink, and is a CONTROL "
                "panel in fig:mm-dropout rather than the failure. Still not an accuracy "
                "measure: two tracks can span the same extent and disagree everywhere in "
                "between, which is what `fix_truth_disp_resid_*_m` is for."),
            "fix_truth_disp_resid_m": (
                "|fix_disp_from_first_m - truth_disp_from_first_m| at the fix times, "
                "truth interpolated onto the fix clock. Each curve is horizontal "
                "distance from its own time-matched start, so this compares SHAPE on a "
                "shared clock; it is NOT an absolute position error, because the fixes "
                "are geodetic and the truth is in the LiDAR solution's own local frame "
                "with no published transform between them. A difference in metres, not a "
                "ratio -- the pair itself must be read as a time series."),
            "truth_disp_from_first_m": (
                "HORIZONTAL distance of each truth sample from the truth sample NEAREST "
                "IN TIME to the first fix's timestamp -- matched by TIME, never by index. "
                "The two records do not begin at the same instant (the truth's own first "
                "sample precedes the first fix), so referencing the truth's element 0 "
                "would bake a constant head-start into the pair and it would read as "
                "tracking error from the very first sample. Same definition as "
                "`fix_disp_from_first_m`, which is horizontal by construction because it "
                "comes from lat/lon. THIS PAIR IS A TIME-SERIES COMPARISON, NOT A SCALAR "
                "QUALITY MEASURE: on a closed loop both series return toward zero, so any "
                "ratio between them is geometry-unstable and none is published. The "
                "residual scalars below summarise AGREEMENT (a difference in metres) and "
                "are not a ratio; the prose scalar for tracking is "
                "`fix_path_over_truth_path`."),
            "time_base": (
                "One clock throughout: the phone's inertial clock. The truth arrives on "
                "it via the loader's |omega| cross-correlation, whose offset is published "
                "as `align_offset_s` (-283.27 s, corr 0.64) and is REUSED here rather "
                "than re-derived -- one alignment estimate, one place. Resample "
                "direction, wherever the two series meet: the ~10 Hz TRUTH is "
                "interpolated ONTO the ~1 Hz FIX timestamps, never the reverse, so no "
                "fix is invented. That applies to both "
                "`fix_truth_disp_resid_*` and `truth_path_at_fix_times_m`."),
            "role": "EVALUATION ONLY (CH7-R4.3); never in any training set",
        }),
        "previous_sequence": PREVIOUS_SEQ,
        "cite_key": d["meta"]["cite_key"], "doi": d["meta"]["doi"],
        "role": "EVALUATION ONLY (CH7-R4.3)",
        # truth
        "truth_t_s": t_tr, "truth_pos_m": pos,
        "truth_disp_from_first_m": truth_disp_m,
        "truth_path_m": path_m, "truth_net_disp_m": net_m,
        "truth_speed_ms": v_s,
        "truth_speed_p50": float(np.percentile(v_s, 50)),
        "truth_speed_p90": float(np.percentile(v_s, 90)),
        "truth_rate_hz": float(1.0 / np.median(dt)),
        # alignment (the step the dataset does not ship)
        "align_offset_s": float(tr["time_offset_s"]),
        "align_corr": float(tr["align_corr"]),
        "align_peak_sharpness": float(tr["peak_sharpness"]),
        "align_overlap_s": float(tr["overlap_s"]),
        # the dropout itself
        "fix_t_s": t_fix, "fix_sigma_h_m": sig,
        "fix_lat_deg": lat, "fix_lon_deg": lon,
        "fix_disp_from_first_m": fix_disp_m,
        "fix_gap_s": gaps,
        "n_fix_in_window": int(m.sum()),
        "n_fix_whole_log": int(LAT.size),
        "imu_window_s": float(imu.t[-1] - imu.t[0]),
        "gnss_log_span_s": float(g["stamp_s"][-1] - g["stamp_s"][0]),
        "fix_rate_in_window_hz": float(m.sum() / (imu.t[-1] - imu.t[0])),
        "fix_gap_max_s": float(gaps.max()), "fix_gap_median_s": float(np.median(gaps)),
        "fix_span_m": fix_span_m,
        "truth_path_over_fix_window_m": truth_path_over_fixes_m,
        "truth_span_over_fix_window_m": truth_span_over_fixes_m,
        "truth_net_over_fix_window_m": truth_net_over_fixes_m,
        "truth_max_disp_over_fix_window_m": truth_max_disp_over_fixes_m,
        "fix_max_disp_from_first_m": float(fix_disp_m.max()),
        # mixed-kind (extent over distance-travelled), kept ONLY so the retracted number
        # stays auditable; the name states both quantities and the definition declares
        # the mixing, which is the only condition under which it may ship (R4.33)
        "fix_span_over_truth_path": float(fix_span_m / max(truth_path_over_fixes_m, 1e-9)),
        # PATH over PATH, same timestamps: the statistic a frozen receiver cannot survive
        "fix_path_m": fix_path_m,
        "truth_path_at_fix_times_m": truth_path_at_fix_times_m,
        "fix_path_over_truth_path": float(
            fix_path_m / max(truth_path_at_fix_times_m, 1e-9)),
        "truth_path_2d_over_fix_window_m": truth_path_2d_over_fixes_m,
        "truth_path_rate_inflation_x": float(
            truth_path_2d_over_fixes_m / max(truth_path_at_fix_times_m, 1e-9)),
        "truth_path_vertical_inflation_x": float(
            truth_path_over_fixes_m / max(truth_path_2d_over_fixes_m, 1e-9)),
        # same-kind extents, the secondary confirmation
        "fix_span_over_truth_span": float(fix_span_m / max(truth_span_over_fixes_m, 1e-9)),
        "fix_truth_disp_resid_p50_m": float(np.median(disp_resid)),
        "fix_truth_disp_resid_p90_m": float(np.percentile(disp_resid, 90)),
        "fix_truth_disp_resid_max_m": float(disp_resid.max()),
        "fix_sigma_min_m": float(sig.min()), "fix_sigma_max_m": float(sig.max()),
        "fix_status_codes": np.unique(g["status"][m]),
        # whole-log staleness
        "held_run_lengths": runs,
        "held_run_max_s": float(runs.max()) if runs.size else 0.0,
        "identical_consecutive_frac": float(same.mean()),
        "sigma_all_p50_m": float(np.median(sig_all)),
        "sigma_all_max_m": float(sig_all.max()),
    }


def write_prov(d: dict) -> Path:
    """Write the `.prov.json` sidecar FROM THE CACHE ITSELF.

    The sidecar used to be maintained by hand, and it drifted the moment this
    cache was re-published: it still named Indoor-2 while the data was IO-3,
    which is the caption-versus-cache defect class living in the one file whose
    whole job is to say what the data is. Deriving it from the same dict that
    becomes the npz means the two cannot disagree again.
    """
    from sim.cache import DATA_DIR
    import subprocess
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parent),
            text=True).strip()
    except Exception:
        commit = "unknown"
    prov = {
        "purpose": ("Ch7 sec:mm-integration / sec:mm-case-study: a REAL GNSS dropout AND "
                    "recovery with LiDAR-inertial truth throughout, for the fallback ladder"),
        "data_source": {
            "kind": "real",
            "dataset": "Mobile-GVIO",
            "sequence": str(d["sequence"]),
            "supersedes_sequence": str(d["previous_sequence"]),
            "citation": f"Zenodo {d['doi']}",
            "cite_key": str(d["cite_key"]),
            "license": str(d["license"]),
            "role": str(d["role"]),
            "truth": "Fast-LIO2 LiDAR-inertial, TUM format, aligned by |omega| correlation",
        },
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        "headline_numbers": {
            k: (float(d[k]) if np.ndim(d[k]) == 0 else np.asarray(d[k]).tolist())
            for k in ("n_fix_in_window", "n_fix_whole_log", "imu_window_s",
                      "fix_rate_in_window_hz", "fix_gap_max_s", "fix_gap_median_s",
                      "fix_span_m", "truth_path_over_fix_window_m",
                      "truth_span_over_fix_window_m", "truth_net_over_fix_window_m",
                      "truth_max_disp_over_fix_window_m", "fix_max_disp_from_first_m",
                      "fix_path_m", "truth_path_at_fix_times_m",
                      "truth_path_2d_over_fix_window_m",
                      "fix_path_over_truth_path", "truth_path_rate_inflation_x",
                      "truth_path_vertical_inflation_x",
                      "fix_span_over_truth_path", "fix_span_over_truth_span",
                      "fix_truth_disp_resid_p50_m", "fix_truth_disp_resid_p90_m",
                      "fix_truth_disp_resid_max_m",
                      "fix_sigma_min_m", "fix_sigma_max_m", "sigma_all_p50_m",
                      "sigma_all_max_m", "identical_consecutive_frac", "held_run_max_s",
                      "align_offset_s", "align_corr", "align_peak_sharpness",
                      "truth_path_m", "truth_net_disp_m")
        },
        "git_commit": commit,
        "script": "book/code/07_gvio_dropout.py",
        "cached_arrays": "book/figures/data/07_gvio_dropout.npz",
    }
    p = DATA_DIR / "07_gvio_dropout.prov.json"
    p.write_text(json.dumps(prov, indent=2, default=str))
    return p


if __name__ == "__main__":
    d = cache("07_gvio_dropout", compute)
    print(f"wrote sidecar {write_prov(d)}")
    print(f"\nMobile-GVIO {SEQ} dropout cache")
    print(f"  truth: {d['truth_path_m']:.1f} m path, {d['truth_net_disp_m']:.1f} m net, "
          f"{d['truth_rate_hz']:.1f} Hz, speed P50 {d['truth_speed_p50']:.2f} "
          f"P90 {d['truth_speed_p90']:.2f} m/s")
    print(f"  alignment: {d['align_offset_s']:+.2f} s (corr {d['align_corr']:.2f}, "
          f"sharpness {d['align_peak_sharpness']:.2f}, overlap {d['align_overlap_s']:.0f} s)")
    print(f"  FIXES KEEP ARRIVING: {d['n_fix_in_window']} fixes in "
          f"{d['imu_window_s']:.1f} s = {d['fix_rate_in_window_hz']:.2f} Hz "
          f"(nominal 1 Hz -- NOT a rate collapse on this sequence; that was Indoor-2); "
          f"max gap {d['fix_gap_max_s']:.1f} s, median {d['fix_gap_median_s']:.1f} s")
    print(f"  POSITION KEEPS TRACKING (the 'frozen fix' claim is RETRACTED, R4.33). "
          f"PATH against PATH, same timestamps -- the test a frozen receiver cannot "
          f"pass, and a closed loop cannot defeat: fixes {d['fix_path_m']:.1f} m against "
          f"the walker's {d['truth_path_at_fix_times_m']:.1f} m = "
          f"{d['fix_path_over_truth_path']:.3f}x. That is a THIRD MORE ground, not less "
          f"(read the direction, not the size: path length only ever grows with noise). "
          f"Decimating the truth to the fix rate costs "
          f"{(d['truth_path_rate_inflation_x']-1)*100:.1f}% (horizontal both sides, so "
          f"rate is the only difference), so the two are comparable")
    print(f"    confirmed by extent: fixes span {d['fix_span_m']:.1f} m against the "
          f"truth's {d['truth_span_over_fix_window_m']:.1f} m = "
          f"{d['fix_span_over_truth_span']:.3f}x; the two distance-from-first curves "
          f"differ by {d['fix_truth_disp_resid_p50_m']:.1f} m at P50 / "
          f"{d['fix_truth_disp_resid_max_m']:.1f} m at worst")
    print(f"    (the retracted number, kept auditable: span {d['fix_span_m']:.1f} m over "
          f"PATH {d['truth_path_over_fix_window_m']:.1f} m = "
          f"{d['fix_span_over_truth_path']*100:.1f}% -- mixed-kind, and this route is a "
          f"CLOSED LOOP ending {d['truth_net_over_fix_window_m']:.0f} m from its start, "
          f"so a perfect receiver scores the same)")
    print(f"  receiver is NOT silent: sigma_h {d['fix_sigma_min_m']:.0f}-"
          f"{d['fix_sigma_max_m']:.0f} m, status codes {d['fix_status_codes']} "
          f"(0 == fix, never NO_FIX)")
    print(f"  whole log: {d['n_fix_whole_log']} fixes over {d['gnss_log_span_s']:.0f} s, "
          f"{d['identical_consecutive_frac']*100:.1f}% consecutive-identical, "
          f"longest held run {d['held_run_max_s']:.0f} s, "
          f"sigma p50 {d['sigma_all_p50_m']:.1f} max {d['sigma_all_max_m']:.0f} m")
