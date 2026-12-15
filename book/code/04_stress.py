#!/usr/bin/env python3
"""Ch4 fig:sc-stress data: the shared mechanical-stress signature -- at one mount event
the inertial bias steps AND the magnetometer's field-norm/inclination invariants break
together. Produces book/figures/data/04_stress.npz.

DOCUMENTED-SYNTHETIC (CH4-R5): no commercial-safe real stress/strain IMU+mag dataset
exists, so this uses simulation-expert's board-flex stress scenario
(`scenarios.stress_event_log`), which steps the accel bias, gyro bias, and mag
hard/soft-iron simultaneously at one event. Magnitudes are ORDER-OF-MAGNITUDE, not
datasheet; "synthetic (documented model, not measured)" MUST appear in the caption and
this sidecar. The DETECTION here is the book's own conditioning: a bias-vs-history step
test (sec:sc-stress) and the Ch2 field-norm/inclination invariants.

Run:  python3 book/code/04_stress.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, conditioning as C, scenarios, config   # noqa: E402
from scipy.spatial.transform import Rotation                   # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _correct_mag(mag, hard, soft):
    return (mag - hard) @ np.linalg.inv(soft).T


def compute():
    ip, mp, kw = config.stress_event_from_yaml("stress_event.yaml")
    s = scenarios.stress_event_log(ip, mp, **kw)
    fs = s.fs_hz
    tr = s.truth
    event_idx = int(tr["event_idx"])
    F = float(tr["F_uT"])
    quat = tr["orientation_quat"]                       # (N,4) scalar-last
    hard0, soft0 = tr["base_hard_iron"], tr["base_soft_iron"]

    # (a) inertial side: a stillness-gated gyro-bias estimate over a sliding window,
    # then the step test that reads the disagreement as a stress EVENT (sec:sc-stress).
    win = int(1.0 * fs)
    step = max(1, win // 4)
    idx = np.arange(win, len(s), step)
    gyro_bias = np.array([np.median(s.gyro[i - win:i], axis=0) for i in idx])
    accel_bias_proxy = np.array([np.linalg.norm(s.accel[i - win:i], axis=0).mean() for i in idx])
    t_bias = idx / fs
    step_mask = C.detect_bias_step(gyro_bias, win=8, k_sigma=5.0)

    # (b) magnetometer side: correct with the PRE-event calibration; the norm and
    # inclination invariants are flat before the event and jump after (Ch2 signature).
    mag_corr = _correct_mag(s.mag, hard0, soft0)
    norm = np.linalg.norm(mag_corr, axis=1)
    down_body = Rotation.from_quat(quat).inv().apply([0.0, 0.0, 1.0])
    cos_inc = np.clip((mag_corr / norm[:, None] * down_body).sum(axis=1), -1, 1)
    incl = np.degrees(np.arccos(cos_inc))
    t = np.arange(len(s)) / fs
    dec = max(1, len(s) // 4000)

    pre = slice(0, event_idx); post = slice(event_idx, len(s))
    return {
        # R4.18 span (Ivy, 2026-08-26). Fully synthetic under ruling CH4-R5, and the
        # magnitudes are ORDER-OF-MAGNITUDE rather than datasheet, which bounds what
        # may be read off this cache: the SIMULTANEITY of the signatures is the
        # result, not any individual number's size.
        "span": (f"SYNTHETIC (documented model, not measured), ruling CH4-R5: no "
                 f"commercial-safe real stress/strain inertial dataset exists, so "
                 f"this is sim.scenarios.stress_event_log's board-flex model driven "
                 f"from configs/stress_event.yaml. ONE continuous record, "
                 f"{len(s)} samples at {fs:.0f} Hz, containing exactly ONE mount "
                 f"event at {event_idx / fs:.0f} s, which steps the accelerometer "
                 f"bias, the gyro bias and the magnetometer hard/soft-iron "
                 f"SIMULTANEOUSLY. **That simultaneity is the result; the "
                 f"magnitudes are order-of-magnitude choices and no datasheet number "
                 f"is claimed**, so read this cache for the shared signature and not "
                 f"for how large a real re-seat would be. THREE DIFFERENT SAMPLE "
                 f"POPULATIONS: the inertial arm is a stillness-gated median over a "
                 f"sliding {win}-sample ({1.0:.0f} s) window advanced every "
                 f"{step} samples, so it has one point per window rather than per "
                 f"sample; the magnetometer invariants are per-sample over the whole "
                 f"record, decimated 1-in-{dec} for storage only; and the pre/post "
                 f"statistics split that same record at the event, so 'pre' and "
                 f"'post' are unequal-length populations whose sizes depend on where "
                 f"the event sits. The magnetometer is corrected with the PRE-event "
                 f"calibration deliberately, which is what makes the post-event jump "
                 f"visible at all. "
                 + ("FAST SMOKE ARM." if FAST else
                    "FULL arm; this is the published run.")),
        "fs_hz": float(fs), "event_time_s": float(event_idx / fs), "F_uT": F,
        "t_bias_s": t_bias, "gyro_bias_dps": np.degrees(gyro_bias),
        "bias_step_mask": step_mask,
        "gyro_bias_step_true_dps": np.degrees(tr["gyro_bias_step"]),
        "accel_bias_step_true_ms2": tr["accel_bias_step"],
        "t_s": t[::dec], "mag_norm_uT": norm[::dec], "inclination_deg": incl[::dec],
        "norm_err_pre_uT": float(np.mean(np.abs(norm[pre] - F))),
        "norm_err_post_uT": float(np.mean(np.abs(norm[post] - F))),
        "incl_std_pre_deg": float(np.std(incl[pre])), "incl_std_post_deg": float(np.std(incl[post])),
        "mag_hard_iron_step_uT": tr["mag_hard_iron_step"],
    }


def main():
    print(f"=== 04_stress (FAST={FAST}) ===  [DOCUMENTED-SYNTHETIC board-flex, CH4-R5]")
    sfx = "_fast" if FAST else ""
    d = cache.cache("04_stress" + sfx, compute)

    def f(k):
        return float(np.asarray(d[k]))
    print(f"  event at {f('event_time_s'):.0f} s")
    print(f"  inertial: gyro-bias step {np.round(d['gyro_bias_step_true_dps'],3)} deg/s flagged by "
          f"the history test at {int(np.asarray(d['bias_step_mask']).sum())} window(s)")
    print(f"  magnetometer: corrected-norm error {f('norm_err_pre_uT'):.2f} -> {f('norm_err_post_uT'):.2f} uT "
          f"(x{f('norm_err_post_uT')/max(f('norm_err_pre_uT'),1e-3):.0f}); "
          f"inclination std {f('incl_std_pre_deg'):.2f} -> {f('incl_std_post_deg'):.2f} deg")
    if not FAST:
        (FIGDATA / "04_stress.prov.json").write_text(json.dumps({
            "figure": "fig:sc-stress", "script": "book/code/04_stress.py",
            "cached_arrays": "book/figures/data/04_stress.npz",
            "data_source": {"kind": "synthetic",
                            "generator": "sim.scenarios.stress_event_log (documented board-flex model)",
                            "disclosure": "synthetic (documented model, not measured); magnitudes "
                                          "order-of-magnitude, NOT datasheet (CH4-R5)",
                            "detection": "bias-vs-history step test + Ch2 field-norm/inclination invariants"},
            "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
