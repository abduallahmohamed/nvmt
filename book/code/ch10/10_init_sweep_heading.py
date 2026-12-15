#!/usr/bin/env python3
"""Publish `10_init_sweep{,_fast}` with heading measured about the VERTICAL, and with the
first-moving / seed-heading statistic taken from a walk the foot reference confirms.

WHY A SECOND SCRIPT. `10_init_sweep.py` is hash-pinned by the Ch12/Ch13 evaluation
manifests (shared-conventions, "HASH-PINNED SOURCE FILES"), so it keeps its bytes and the
correction lives here, like `10_reconcile_diagnostic_metadata.py`. The sweep arms, the
evaluator and every score are the pinned script's own: this one runs them unchanged,
substitutes the heading variance, and REFUSES to publish if any other number moves.

WHAT IT CORRECTS
  1. Reported heading sigma. `_score` and the excursion ladder read `P_diag[8]`, which is
     the sensor's z axis. Here it is sqrt((R P_att R^T)[2,2]) (`sim.heading`).
  2. `real_*__first_moving_t_s` fired on the first GNSS speed above 0.5 m/s. On S1/TEST_01
     that happens at 39.8 s while the person stands still and turns the sensor. Now the
     foot reference must have started a sustained walk first (`sim.heading.walk_interval_s`).
  3. `real_*__seed_heading_error_deg` compares the seed at t = 0 with the course at that
     moment, which means something only if the sensor kept its orientation in between. If
     it was turned fast, the error is NaN and `..._status` says why.

Run:  python3 book/code/ch10/10_init_sweep_heading.py   [NVMT_FAST=1]
      (re-runs the whole sweep into a temporary directory, then updates the committed cache.
       After any re-run of 10_init_sweep.py itself, run this again.)
"""
import dataclasses
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sim import cache, heading as H, tracker as T                # noqa: E402

_spec = importlib.util.spec_from_file_location("ch10_init_sweep", HERE / "10_init_sweep.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

ROUTES = {"S1_TEST_01": "06_uliss_track_real", "S2_TEST_06": "07_uliss_route_real"}
SPEED_FLOOR_MS = 0.5
# substrings of every key that is a reported heading sigma, or a ratio over one
HEADING_KEYS = ("sig_head", "head_sigma", "head_err_over_sigma")
BASIS = ("rotation about the vertical, sqrt((R P_att R^T)[2,2]), R = body->NED "
         "(10_init_sweep_heading.py); not P_diag[8], which is the sensor's z axis")


def vertical(res):
    """`res` with the body-z variance replaced by the heading variance, for readers that
    index `P_diag[:, 8]`. A copy: the filter's own result is not touched."""
    P = res.P_diag.copy()
    P[:, 8] = res.head_var
    return dataclasses.replace(res, P_diag=P)


def rerun_sweep():
    """The pinned sweep, in full, with only the heading variance substituted."""
    score, synth = M._score, M.run_synth_cell

    def score_vertical(t, res, *a, **k):
        out, alt = score(t, res, *a, **k), score(t, vertical(res), *a, **k)
        out.update({key: alt[key] for key in alt if "sig_head" in key})
        return out

    def synth_vertical(*a, **k):
        s = synth(*a, **k)
        s["_res"] = vertical(s["_res"])
        return s

    with tempfile.TemporaryDirectory() as tmp, H.heading_logged():
        keep = M.DATA_DIR
        M.DATA_DIR, M._score, M.run_synth_cell = Path(tmp), score_vertical, synth_vertical
        try:
            M.main()
        finally:
            M.DATA_DIR, M._score, M.run_synth_cell = keep, score, synth
        with np.load(Path(tmp) / f"10_init_sweep{M.SUFFIX}.npz", allow_pickle=True) as z:
            return {k: z[k] for k in z.files}


def first_course(z):
    """Walk start, first trustworthy course over ground, and whether the seed heading can
    be scored against it."""
    foot = np.stack([z["foot_x_m"], z["foot_y_m"]], axis=1)
    w0, _ = H.walk_interval_s(z["foot_t_s"], foot)
    v = np.asarray(z["gnss_vel_ned_ms"], float)[:, :2]
    gt = np.asarray(z["gnss_t_s"], float)
    k = int(np.flatnonzero((np.linalg.norm(v, axis=1) > SPEED_FLOOR_MS) & (gt >= w0))[0])
    course, t_mov = float(np.degrees(np.arctan2(v[k, 1], v[k, 0]))), float(gt[k])

    t = np.asarray(z["imu_t_s"], float)
    acc = np.asarray(z["imu_accel_ms2"], float) * T.ULISS_FLU_TO_FRD
    gyr = np.asarray(z["imu_gyro_rads"], float) * T.ULISS_FLU_TO_FRD
    q0 = T.init_attitude_ned(acc[0]); R0 = T.rotmat(q0)
    seed = float(np.degrees(np.arctan2(R0[1, 0], R0[0, 0])))
    # how far the sensor was from its t = 0 orientation, at most, up to the walk: gyroscope
    # only, minus its mean over the first 8 s (the sensor rests there on both records)
    bias, q, far = gyr[t < 8.0].mean(axis=0), q0, 0.0
    for i in range(1, int(np.searchsorted(t, w0))):
        q = T.qnorm(T.qmul(q, T.dq_from_omega(gyr[i] - bias, t[i] - t[i - 1])))
        c = (np.trace(T.rotmat(q) @ R0.T) - 1.0) / 2.0
        far = max(far, float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))))
    _, _, turning = H.fast_turning_interval_s(t, gyr, before_s=w0)
    err = abs((course - seed + 180.0) % 360.0 - 180.0)
    if turning > 0.0:
        status = (f"not defined: the sensor was turned fast for {turning:.1f} s between the "
                  f"seed at t=0 and the walk at {w0:.1f} s, so the course at walk start says "
                  f"nothing about the seed")
        err = float("nan")
    else:
        status = (f"defined: no fast turning before the walk at {w0:.1f} s; the sensor "
                  f"stayed within {far:.1f} deg of its t=0 orientation (gyroscope, bias "
                  f"removed)")
    return {"first_moving_t_s": t_mov, "first_moving_course_deg": course,
            "seed_heading_error_deg": err, "walk_start_t_s": w0,
            "fast_turning_before_walk_s": turning,
            "max_sensor_rotation_before_walk_deg": far}, status


def _strip(obj):
    """A row structure without its heading-sigma entries, for the equality check."""
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if not any(h in k for h in HEADING_KEYS)}
    return [_strip(v) for v in obj] if isinstance(obj, list) else obj


def merge(old, fresh):
    """Committed cache + corrected heading keys. Raises if anything else differs."""
    out, moved = dict(old), []
    for k, a in old.items():
        if k not in fresh:
            continue
        b = fresh[k]
        if a.dtype.kind in "fiub":
            if np.array_equal(a, b, equal_nan=a.dtype.kind == "f"):
                continue
            if not any(h in k for h in HEADING_KEYS):
                first = k.startswith("real_") and ("first_moving" in k or "seed_heading" in k)
                if not first:                # those are replaced below, not from the rerun
                    moved.append(k)
                continue
            out[k] = b
        elif k.endswith("_json"):
            if json.dumps(_strip(json.loads(str(a)))) != json.dumps(_strip(json.loads(str(b)))):
                moved.append(k)
            out[k] = b
    if moved:
        raise SystemExit(f"NOT PUBLISHED: non-heading values moved: {moved}")
    out["nees_excursion_cause"] = fresh["nees_excursion_cause"]
    return out


def main():
    name = f"10_init_sweep{M.SUFFIX}"
    src = M.IN_DIR / f"{name}.npz"
    with np.load(src, allow_pickle=True) as z:
        old = {k: z[k] for k in z.files}
    fresh = rerun_sweep()
    arrays = merge(old, fresh)

    lines = []
    for r, cname in ROUTES.items():
        if f"real_{r}__first_moving_t_s" not in old:
            continue                                   # the FAST arm runs S1 only
        vals, status = first_course(np.load(M.IN_DIR / f"{cname}.npz", allow_pickle=True))
        for k, v in vals.items():
            arrays[f"real_{r}__{k}"] = np.float64(v)
        arrays[f"real_{r}__seed_heading_error_status"] = np.array(status)
        lines.append(f"{r}: first course over ground of the walk at "
                     f"{vals['first_moving_t_s']:.1f} s; seed heading error {status}"
                     + ("" if np.isnan(vals["seed_heading_error_deg"])
                        else f"; {vals['seed_heading_error_deg']:.1f} deg"))

    arrays["heading_sigma_basis"] = np.array(BASIS)
    d = json.loads(str(arrays["definitions"]))
    d["heading_error_on_the_real_arm"] = (
        "ULISS has NO attitude reference, so every real-arm heading column is the filter's "
        "own REPORTED 1-sigma, never a heading ERROR. Only the synthetic arm can say whether "
        "that reported confidence was earned.")
    d["heading_sigma_basis"] = BASIS
    d["first_moving_t_s"] = (
        f"time of the first GNSS course with speed > {SPEED_FLOOR_MS} m/s at or after "
        "`walk_start_t_s`, the start of sustained foot-reference motion. Until 2026-12-15 the "
        "speed alone triggered it, which fired while the S1 person stood still.")
    d["seed_heading_error_deg"] = (
        "|seed heading at t=0 - course at first_moving_t_s|, defined only if the sensor was "
        "not turned fast in between; NaN otherwise, with the reason in "
        "`seed_heading_error_status`.")
    arrays["definitions"] = np.array(json.dumps(d))

    how = str(arrays["how_to_read"])
    a, b = how.index("`real_*__seed_heading_error_deg` says"), how.index("(4) THE BAND-EXC") \
        if "(4) THE BAND-EXC" in how else how.index("(4) The excursion ladder")
    arrays["how_to_read"] = np.array(
        how[:a] + "`real_*__seed_heading_error_deg` says how far out that seed is where that "
        "can be measured at all. " + " ".join(x + "." for x in lines)
        + " So no cell of the S1 rows may be called the correct heading.\n\n" + how[b:])
    arrays["git_commit"] = np.array(M._git())

    cache.require_span(name, {k: (str(v) if np.asarray(v).dtype.kind == "U" else v)
                              for k, v in arrays.items()})
    np.savez_compressed(M.DATA_DIR / f"{name}.npz", **arrays)

    meta = json.loads((M.IN_DIR / f"{name}.prov.json").read_text())
    scalars = {k: float(v) for k, v in arrays.items()
               if np.asarray(v).dtype.kind in "fiub" and np.asarray(v).ndim == 0}
    for block in ("headline_numbers", "all_scalars"):
        meta[block].update({k: scalars[k] for k in meta[block] if k in scalars})
        meta[block].update({k: v for k, v in scalars.items() if k.startswith("real_")})
    meta["definitions"] = d
    meta["how_to_read"] = str(arrays["how_to_read"])
    meta.setdefault("notes", {}).update(
        {k: str(arrays[k]) for k in arrays
         if k in ("nees_excursion_cause", "heading_sigma_basis") or k.endswith("_status")})
    meta["git_commit"] = str(arrays["git_commit"])
    meta["heading_axis_correction"] = {
        "script": "book/code/ch10/10_init_sweep_heading.py", "basis": BASIS,
        "other_numbers": "bit-identical to the previous cache, checked before publishing"}
    (M.DATA_DIR / f"{name}.prov.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("\n".join(lines))
    print(f"published {M.DATA_DIR / name}.npz")


if __name__ == "__main__":
    main()
