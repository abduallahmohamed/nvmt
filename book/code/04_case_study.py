#!/usr/bin/env python3
"""Ch4 fig:sc-case-study data: the conditioning chain OFF vs ON on real BROAD disturbed
trials, scored as attitude error against OptiTrack truth. Produces
book/figures/data/04_case_study.npz.

HONEST FINDING (surfaced to Maestro/Ivy 2026-07-14): on BROAD's REAL tap and vibration
trials, a decent recursive attitude filter is ALREADY robust to the disturbances (a
brief impulse is fused with a small Kalman gain; an in-band vibration line is averaged
down), so signal conditioning barely moves the attitude error, and over-aggressive
conditioning (a wide notch) can even HURT by distorting the signal. The conditioning's
real, measurable win on this data is at the SIGNAL level -- impulses flagged, the
vibration line suppressed in dB -- and in the per-sample health flag, not a large
attitude-error drop. That is the recoverable-vs-destroyed honesty CH4-R4 demands, and
it is a stronger lesson than a manufactured rescue. We report the real ladder (small
effect) AND the per-stage signal recovery, absolute vs OptiTrack (not injected-minus-
clean), and let the honest numbers stand.

Run:  python3 book/code/04_case_study.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
Requires BROAD (auto-fetch, CC-BY-4.0).
"""
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, conditioning as C, attitude as A   # noqa: E402
from sim.loaders import load_broad_trial                    # noqa: E402
from sim.schema import DatasetNotFoundError                 # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
TAP_TRIAL = "24_disturbed_tapping_A"
VIB_TRIAL = "26_disturbed_phone_vibration_A"
# every scalar/array the chapter (prose or table) prints from -- mirrored into the
# sidecar's headline_numbers so a shell-less reader never re-derives a number, and
# a cache-vs-sidecar mismatch test can catch drift (2026-09-22, Cody2's phase split).
HEADLINE = ["fs_hz", "tap_off_p50p90max", "tap_on_p50p90max", "vib_off_p50p90max", "vib_on_p50p90max",
            "tap_impulse_flagged", "vib_impulse_flagged",
            "tap_impulse_accel", "tap_impulse_gyro", "tap_impulse_both",
            "vib_impulse_accel", "vib_impulse_gyro", "vib_impulse_both",
            "tap_n_move_samples", "tap_n_rest_samples", "vib_n_move_samples", "vib_n_rest_samples",
            "tap_impulse_gyro_move", "tap_impulse_gyro_rest",
            "vib_impulse_gyro_move", "vib_impulse_gyro_rest",
            "tap_impulse_accel_move", "tap_impulse_accel_rest",
            "vib_impulse_accel_move", "vib_impulse_accel_rest",
            "tap_accel_floor_whole_ms2", "tap_accel_floor_move_ms2",
            "tap_gyro_floor_whole_radps", "tap_gyro_floor_move_radps",
            "vib_accel_floor_whole_ms2", "vib_accel_floor_move_ms2",
            "vib_gyro_floor_whole_radps", "vib_gyro_floor_move_radps",
            "tap_impulse_accel_movefloor", "tap_impulse_gyro_movefloor", "tap_impulse_union_movefloor",
            "vib_impulse_accel_movefloor", "vib_impulse_gyro_movefloor", "vib_impulse_union_movefloor",
            "vib_line_hz", "vib_line_suppress_db"]


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


# BROAD earth-frame error metric (matches Ch3 03_attitude_benchmark.broad_errors_deg)
def _qmul(a, b):
    a = np.atleast_2d(a); b = np.atleast_2d(b); n = max(len(a), len(b)); o = np.zeros((n, 4))
    o[:, 0] = a[:, 0]*b[:, 0] - a[:, 1]*b[:, 1] - a[:, 2]*b[:, 2] - a[:, 3]*b[:, 3]
    o[:, 1] = a[:, 0]*b[:, 1] + a[:, 1]*b[:, 0] + a[:, 2]*b[:, 3] - a[:, 3]*b[:, 2]
    o[:, 2] = a[:, 0]*b[:, 2] - a[:, 1]*b[:, 3] + a[:, 2]*b[:, 0] + a[:, 3]*b[:, 1]
    o[:, 3] = a[:, 0]*b[:, 3] + a[:, 1]*b[:, 2] - a[:, 2]*b[:, 1] + a[:, 3]*b[:, 0]
    return o


def _invq(q):
    q = np.atleast_2d(q).copy(); q[:, 1:] *= -1; return q


def _total_err_deg(imu, opt, mv):
    qe = _qmul(imu, _invq(opt)); psi = 2 * np.arctan2(qe[:, 3], qe[:, 0])
    m = mv & np.isfinite(psi) & np.isfinite(imu).all(axis=1)
    psi0 = np.arctan2(np.nanmean(np.sin(psi[m])), np.nanmean(np.cos(psi[m])))
    Rz = np.array([[np.cos(-psi0/2), 0.0, 0.0, np.sin(-psi0/2)]])
    q = _qmul(_qmul(Rz, imu), _invq(opt)); q = q / np.linalg.norm(q, axis=1, keepdims=True)
    total = np.rad2deg(2 * np.arccos(np.clip(np.abs(q[:, 0]), 0, 1)))
    return total, m


def _floor(x):
    """Per-axis Hampel noise floor exactly as sim.conditioning.hampel computes it
    internally: 1.4826 * median(|diff|) / sqrt(2), a GLOBAL statistic over whichever
    array is passed in (see that function's population-sensitivity docstring note,
    2026-09-22)."""
    x = np.asarray(x, float)
    return np.array([1.4826 * np.median(np.abs(np.diff(x[:, c]))) / np.sqrt(2.0)
                      for c in range(x.shape[1])])


def _floorswap(s):
    """FLOOR-SWAP diagnostic (Cody2/Ivy, 2026-09-22): re-run the SAME hampel(k=5,
    n_sigma=6.0) on the movement-ONLY population (sec:sc-transients' population, on
    the same trial) instead of the whole record (this cache's population), and report
    both the per-axis floors and the resulting flag counts -- the print-facing
    evidence for the mechanism explained above _run's PHASE LOCALIZATION comment:
    the whole-record floor is calibrated on a mostly-quiet population and is too low
    once applied to the movement phase. `union_movefloor` (accel OR gyro, any axis)
    for the TAP trial must equal sec:sc-transients' `n_impulse_total` exactly (same
    trial 24_disturbed_tapping_A, same k/n_sigma, same movement_only population) --
    asserted in book/code/tests/test_04_case_study_phase_split.py."""
    s_move = load_broad_trial(s.meta["trial"], movement_only=True)
    acc_floor_whole, gyr_floor_whole = _floor(s.accel), _floor(s.gyro)
    acc_floor_move, gyr_floor_move = _floor(s_move.accel), _floor(s_move.gyro)
    ba = C.hampel(s_move.accel, k=5, n_sigma=6.0)[1].any(axis=1)
    bg = C.hampel(s_move.gyro, k=5, n_sigma=6.0)[1].any(axis=1)
    return dict(
        acc_floor_whole=acc_floor_whole, gyr_floor_whole=gyr_floor_whole,
        acc_floor_move=acc_floor_move, gyr_floor_move=gyr_floor_move,
        acc_movefloor=int(ba.sum()), gyr_movefloor=int(bg.sum()),
        union_movefloor=int((ba | bg).sum()),
    )


def _run(s):
    opt, mv, fs = s.truth["opt_quat_wxyz"], s.truth["movement"], s.fs_hz
    # mild conditioning: Hampel impulse repair (the aggressive notch would distort the
    # signal a robust filter tolerates, so it is left off the end-to-end chain here).
    cfg = C.ConditioningConfig(do_impulse=True, hampel_k=5, hampel_nsigma=6.0)
    res = C.IMUConditioner(cfg).run(s.accel, s.gyro, s.mag, fs)

    def score(acc, gyr):
        q = A.MEKF(acc_gate=None).run(gyr, acc, s.mag, fs)   # a naive downstream estimator
        return _total_err_deg(q, opt, mv)

    off, m = score(s.accel, s.gyro)
    on, _ = score(res.accel, res.gyro)
    lad = lambda e: (float(np.nanpercentile(e[m], 50)), float(np.nanpercentile(e[m], 90)), float(np.nanmax(e[m])))
    imp = int((res.health & C.HEALTH_IMPULSE).astype(bool).sum())
    # HONEST split: the accel channel carries the genuine sparse impulses (taps); the gyro
    # channel's flags are mostly hampel()'s GLOBAL noise floor (median |diff| over the
    # WHOLE record it is given, see PHASE LOCALIZATION below) being calibrated on a
    # record that is mostly quiet rest, then applied unchanged to the movement phase,
    # where it is too low -- not vibration or rotation specifically. So on a vibration
    # trial the count is gyro-dominated and is "samples flagged", NOT "impulses".
    # per-sample, per-sensor (any-axis) counts. A sample can flag on BOTH sensors, so the
    # union total = accel + gyro - both (the health-IMPULSE bit is that union). We report
    # all three so the numbers reconcile exactly and no one sums the overlap twice.
    ba = C.hampel(s.accel, k=5, n_sigma=6.0)[1].any(axis=1)
    bg = C.hampel(s.gyro, k=5, n_sigma=6.0)[1].any(axis=1)
    imp_acc = int(ba.sum()); imp_gyr = int(bg.sum()); imp_both = int((ba & bg).sum())
    # PHASE LOCALIZATION (Cody2 diagnostic, 2026-09-22; mechanism confirmed 2026-09-22
    # after Ivy's catch that "short window" doesn't hold -- a shorter window should
    # track fast motion BETTER, not worse). Split each any-axis flag count by BROAD's
    # own movement mask `mv` (the same mask the ladders are scored over). Finding: on
    # BOTH trials, EVERY gyro flag falls in the movement phase and NONE at rest, at a
    # near-identical ~15% movement-phase rate despite one trial having no vibration
    # source at all. MECHANISM (isolated by substitution test, not just correlation):
    # hampel()'s noise_floor = 1.4826*median(|diff(x)|)/sqrt(2) is a GLOBAL statistic
    # over whichever array is passed in. Passing the WHOLE record (movement + rest, as
    # here) lets the abundant quiet rest samples drag that floor down; applied uniformly
    # to the movement phase, the floor is then too low, and 6*floor gets crossed often.
    # Running the SAME detector on a movement-ONLY slice (as sec:sc-transients' cache
    # does on this same trial) raises the per-axis gyro floor ~3.4-3.9x and collapses
    # the flag count from 5,192 to 150 (accel 726 -> 286; union 5,740 -> 412, matching
    # sec:sc-transients' cached count exactly) -- confirmed causal by forcing only the
    # movement-only floor into an otherwise-unchanged whole-record run and reproducing
    # the same 150. So the shared cause is not "continuous vibration" and not window
    # length: it is the floor's REST-INCLUSIVE calibration population, applied to a
    # phase it was never calibrated for.
    gyr_move = int((bg & mv).sum()); gyr_rest = int((bg & ~mv).sum())
    acc_move = int((ba & mv).sum()); acc_rest = int((ba & ~mv).sum())
    # denominators behind the printed movement-phase RATE (Judge advisory,
    # 2026-09-22): the "~15%" in the chapter divides gyr_move by n_move below, but
    # n_move/n_rest were never their own keys -- a reader could not recompute the
    # percentage from the cache alone.
    n_move = int(mv.sum()); n_rest = int((~mv).sum())
    return (off, on, m, lad(off), lad(on), imp, imp_acc, imp_gyr, imp_both, fs,
            gyr_move, gyr_rest, acc_move, acc_rest, n_move, n_rest)


def compute():
    s_t = load_broad_trial(TAP_TRIAL)
    s_v = load_broad_trial(VIB_TRIAL)
    (off_t, on_t, m_t, lt_off, lt_on, imp_t, imp_t_acc, imp_t_gyr, imp_t_both, fs,
     imp_t_gyr_move, imp_t_gyr_rest, imp_t_acc_move, imp_t_acc_rest,
     n_move_t, n_rest_t) = _run(s_t)
    (off_v, on_v, m_v, lv_off, lv_on, imp_v, imp_v_acc, imp_v_gyr, imp_v_both, _,
     imp_v_gyr_move, imp_v_gyr_rest, imp_v_acc_move, imp_v_acc_rest,
     n_move_v, n_rest_v) = _run(s_v)
    mf_t, mf_v = _floorswap(s_t), _floorswap(s_v)
    # signal-level recovery: the vibration line suppression in dB on the real vib trial
    ax = s_v.accel[:, 2] - np.mean(s_v.accel[:, 2])
    f, pb = C.welch_psd(ax, fs, nperseg=1024)
    band = f > 5.0; f0 = float(f[band][np.argmax(pb[band])])
    _, pa = C.welch_psd(C.notch_filter(ax, f0, fs, r=0.985), fs, nperseg=1024)
    bi = int(np.argmin(np.abs(f - f0)))
    vib_db = float(10 * np.log10(pb[bi] / max(pa[bi], 1e-30)))
    dec = max(1, len(off_t) // 3000)
    return {
        # R4.18 span (Ivy, 2026-08-26). The scoring window is NARROWER than the
        # record (movement-flagged samples only), the two trials are scored
        # separately, and the impulse counts are per-sample flags on two sensors
        # whose union must not be double-counted. All three decide what the printed
        # ladders mean.
        "span": (f"REAL, TWO BROAD trials scored SEPARATELY and never pooled "
                 f"(Laidig et al. 2021, CC-BY-4.0): {TAP_TRIAL} (impulsive taps) and "
                 f"{VIB_TRIAL} (continuous vibration), both at {fs:.1f} Hz. Unlike "
                 f"this chapter's other emitters the trials are loaded WHOLE (the "
                 f"filter runs from the start so it can converge), but **every "
                 f"published error percentile is scored ONLY over movement-flagged "
                 f"samples**, against OptiTrack truth, so the stationary phases are "
                 f"excluded from the ladders while remaining in the record the "
                 f"filter saw. Errors are ABSOLUTE against optical truth, not "
                 f"conditioned-minus-raw differentials. The two arms differ only by "
                 f"the conditioning stage: mild Hampel impulse repair "
                 f"(k=5, n_sigma=6.0), with the aggressive notch deliberately OFF, "
                 f"feeding an identical naive MEKF with its accelerometer gate "
                 f"DISABLED, so the estimator is not allowed to defend itself and "
                 f"the comparison isolates the conditioner. **The impulse counts are "
                 f"SAMPLES FLAGGED, not impulses**, reported per sensor plus their "
                 f"overlap so accel + gyro - both reconciles exactly: on BOTH trials "
                 f"the count is gyro-dominated, and the move/rest split "
                 f"(*_impulse_gyro_move/_rest) shows why -- every gyro flag sits in "
                 f"the movement phase, none at rest, at a matched ~15% rate on both "
                 f"trials even though the tap trial has no vibration source. That "
                 f"rules out vibration as the cause; the mechanism is hampel()'s "
                 f"noise floor being calibrated on the whole record (mostly quiet "
                 f"rest) and applied unchanged to the movement phase, where it is too "
                 f"low -- the match-the-tool lesson is about the floor's calibration "
                 f"population, not a detection success. The "
                 f"vibration line-suppression figure is a separate SIGNAL-LEVEL "
                 f"measurement on the vibration trial's vertical axis only "
                 f"(Welch nperseg=1024, notch at the largest peak above 5 Hz), read "
                 f"at one PSD bin. Traces are decimated 1-in-{dec}; statistics are "
                 f"not. No injection and no seed anywhere. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "tap_trial": TAP_TRIAL, "vib_trial": VIB_TRIAL, "fs_hz": float(fs),
        # ladders (P50/P90/max), conditioning OFF vs ON, absolute vs OptiTrack
        "tap_off_p50p90max": np.array(lt_off), "tap_on_p50p90max": np.array(lt_on),
        "vib_off_p50p90max": np.array(lv_off), "vib_on_p50p90max": np.array(lv_on),
        # total (accel OR gyro) health-IMPULSE flags, + the honest split. The gyro count
        # is NOT "over-flagging continuous vibration": the move/rest split below shows
        # EVERY gyro flag falls in the movement phase and NONE at rest, at a matched
        # ~15% movement-phase rate on BOTH trials even though the tap trial has no
        # vibration source at all -- the shared cause is hampel()'s global noise floor
        # being calibrated on the whole record (mostly quiet rest, which pulls the
        # floor down) and then applied unchanged to the movement phase, where it is
        # too low, not window length or vibration specifically (see PHASE
        # LOCALIZATION comment in _run for the substitution test that isolates it).
        # union totals (health-IMPULSE bit) + the reconciling split:
        # union = accel + gyro - both (per-sample, any-axis, per sensor).
        "tap_impulse_flagged": imp_t, "vib_impulse_flagged": imp_v,
        "tap_impulse_accel": imp_t_acc, "tap_impulse_gyro": imp_t_gyr, "tap_impulse_both": imp_t_both,
        "vib_impulse_accel": imp_v_acc, "vib_impulse_gyro": imp_v_gyr, "vib_impulse_both": imp_v_both,
        # phase localization (movement vs rest, BROAD's own `movement` mask), any-axis
        # flags per sensor. move + rest == the *_impulse_accel / *_impulse_gyro totals
        # above exactly (no third phase; every sample is movement XOR rest).
        # denominators behind the printed "~15%" movement-phase rate (Judge advisory,
        # 2026-09-22): n_move + n_rest == the trial's total sample count exactly.
        "tap_n_move_samples": n_move_t, "tap_n_rest_samples": n_rest_t,
        "vib_n_move_samples": n_move_v, "vib_n_rest_samples": n_rest_v,
        "tap_impulse_gyro_move": imp_t_gyr_move, "tap_impulse_gyro_rest": imp_t_gyr_rest,
        "vib_impulse_gyro_move": imp_v_gyr_move, "vib_impulse_gyro_rest": imp_v_gyr_rest,
        "tap_impulse_accel_move": imp_t_acc_move, "tap_impulse_accel_rest": imp_t_acc_rest,
        "vib_impulse_accel_move": imp_v_acc_move, "vib_impulse_accel_rest": imp_v_acc_rest,
        # FLOOR-SWAP diagnostic (Cody2/Ivy, 2026-09-22): the SAME hampel() re-run on the
        # movement-ONLY population instead of the whole record (see _floorswap). Floors
        # are per-axis (x,y,z), in the sensor's native unit (accel m/s^2, gyro rad/s).
        # tap_impulse_union_movefloor MUST equal sec:sc-transients' n_impulse_total.
        "tap_accel_floor_whole_ms2": mf_t["acc_floor_whole"], "tap_accel_floor_move_ms2": mf_t["acc_floor_move"],
        "tap_gyro_floor_whole_radps": mf_t["gyr_floor_whole"], "tap_gyro_floor_move_radps": mf_t["gyr_floor_move"],
        "vib_accel_floor_whole_ms2": mf_v["acc_floor_whole"], "vib_accel_floor_move_ms2": mf_v["acc_floor_move"],
        "vib_gyro_floor_whole_radps": mf_v["gyr_floor_whole"], "vib_gyro_floor_move_radps": mf_v["gyr_floor_move"],
        "tap_impulse_accel_movefloor": mf_t["acc_movefloor"], "tap_impulse_gyro_movefloor": mf_t["gyr_movefloor"],
        "tap_impulse_union_movefloor": mf_t["union_movefloor"],
        "vib_impulse_accel_movefloor": mf_v["acc_movefloor"], "vib_impulse_gyro_movefloor": mf_v["gyr_movefloor"],
        "vib_impulse_union_movefloor": mf_v["union_movefloor"],
        "vib_line_hz": f0, "vib_line_suppress_db": vib_db,
        # per-sample error traces for the figure (tap trial)
        "t_s": (np.arange(len(off_t))[::dec]) / fs,
        "tap_err_off_deg": off_t[::dec], "tap_err_on_deg": on_t[::dec],
        "movement_mask": m_t[::dec],
    }


def main():
    print(f"=== 04_case_study (FAST={FAST}) ===")
    sfx = "_fast" if FAST else ""
    try:
        d = cache.cache("04_case_study" + sfx, compute)
    except DatasetNotFoundError as e:
        print("BROAD unavailable:", e); sys.exit(1)

    def L(k):
        return np.asarray(d[k])
    print(f"  naive MEKF total error vs OptiTrack, conditioning OFF -> ON (P50/P90/max deg):")
    print(f"    tap  {str(d['tap_trial'])}: OFF {L('tap_off_p50p90max')} -> ON {L('tap_on_p50p90max')}")
    print(f"    vib  {str(d['vib_trial'])}: OFF {L('vib_off_p50p90max')} -> ON {L('vib_on_p50p90max')}")
    print(f"  signal-level recovery (the real, measurable win):")
    for lbl in ("tap", "vib"):
        a = int(L(f"{lbl}_impulse_accel")); g = int(L(f"{lbl}_impulse_gyro"))
        b = int(L(f"{lbl}_impulse_both")); u = int(L(f"{lbl}_impulse_flagged"))
        print(f"    {lbl}: accel {a} (genuine impulses) + gyro {g} (movement-phase over-flags, see below) "
              f"- both {b} = union {u}  [check {a}+{g}-{b}={a+g-b}]")
    print(f"  gyro-flag PHASE LOCALIZATION (movement vs rest, any-axis; the shared-cause diagnostic):")
    for lbl in ("tap", "vib"):
        gm = int(L(f"{lbl}_impulse_gyro_move")); gr = int(L(f"{lbl}_impulse_gyro_rest"))
        g = int(L(f"{lbl}_impulse_gyro"))
        n_move = int(L(f"{lbl}_n_move_samples")); n_rest = int(L(f"{lbl}_n_rest_samples"))
        rate = 100.0 * gm / max(n_move, 1)
        print(f"    {lbl}: movement {gm}/{n_move} ({rate:.1f}%) + rest {gr}/{n_rest} = {gm + gr}  "
              f"[matches gyro total {g}: {gm + gr == g}]")
    print(f"  FLOOR-SWAP (same detector, movement-only population instead of whole record):")
    for lbl in ("tap", "vib"):
        a0 = int(L(f"{lbl}_impulse_accel")); g0 = int(L(f"{lbl}_impulse_gyro"))
        af = int(L(f"{lbl}_impulse_accel_movefloor")); gf = int(L(f"{lbl}_impulse_gyro_movefloor"))
        uf = int(L(f"{lbl}_impulse_union_movefloor"))
        gyro_floor_ratio = L(f"{lbl}_gyro_floor_move_radps") / L(f"{lbl}_gyro_floor_whole_radps")
        print(f"    {lbl}: accel {a0}->{af}, gyro {g0}->{gf}, union->{uf}  "
              f"(gyro floor rises {gyro_floor_ratio}x per axis)")
    print(f"    [check] tap_impulse_union_movefloor == sec:sc-transients n_impulse_total: "
          f"{int(L('tap_impulse_union_movefloor'))}")
    print(f"    vibration line {float(L('vib_line_hz')):.1f} Hz suppressed {float(L('vib_line_suppress_db')):.1f} dB")
    print("  HONEST HEADLINE: a robust filter already handles BROAD's mild real disturbances;")
    print("  conditioning's win here is signal-level + the health flag, not a big attitude drop.")
    if not FAST:
        def hv(k):
            v = np.asarray(d[k])
            return v.tolist() if v.ndim > 0 else v.item()
        (FIGDATA / "04_case_study.prov.json").write_text(json.dumps({
            "figure": "fig:sc-case-study", "script": "book/code/04_case_study.py",
            "cached_arrays": "book/figures/data/04_case_study.npz",
            "data_source": {"kind": "real", "dataset": f"BROAD {TAP_TRIAL} + {VIB_TRIAL}",
                            "citation": "doi:10.3390/data6070072", "license": "CC-BY-4.0",
                            "truth": "OptiTrack opt_quat (ENU)", "estimator": "nvmt MEKF (naive, no gate)",
                            "note": "absolute error vs OptiTrack (not injected-minus-clean); honest "
                                    "small-effect result -- see script docstring + Maestro flag"},
            "headline_numbers": {k: hv(k) for k in HEADLINE},
            "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
