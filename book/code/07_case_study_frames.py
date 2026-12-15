"""`07_case_study_frames` -- Chapter 8's case-study rows under three increment framings.

    NVMT_DATA_DIR=<scratch> python3 book/code/07_case_study_frames.py
    NVMT_DATA_DIR=<scratch> NVMT_FAST=1 python3 book/code/07_case_study_frames.py

RULING RW3-R12. The pinned `07_case_study.py` frames every increment (learned and CV) by
`frame_yaw_rad`, the REFERENCE course at the window start (`sim/learned_motion.py`
docstring, item 2). That is a truth-derived heading. This NEIGHBOUR (the pin stays)
re-runs the same rows on the same route, outage length and placements, with the
VALIDATION recalibration factor (`07_recal_val`), under three framings:

    refcourse      the reference course at window start (Ch8 as printed; uses truth;
                   upper bound, never headline)
    trackercourse  the tracker's OWN course at window start (filter velocity at clone
                   opening; below STILL_SPEED_MS the last valid course is held)
    gyroframe      the filter's course at gap onset (last fixes) propagated by the
                   bias-corrected yaw gyro through the gap (sign measured on validation)

Rows: coast (no increments, so identical under every framing), CV increment, learned
increment with RAW sigma, learned increment with the validation-recalibrated sigma.
Evaluator: Ch8's own (window P50 against the foot reference, alignment fixed on the
full-fix run), plus the gap-end error. `refcourse` reproduces `07_case_study_valcal`'s
sweep to 1e-9 (test), so the framing is the only thing that changes.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prediction import can_rung as CR                     # noqa: E402
from prediction import corpora as CO                      # noqa: E402
from prediction import dropout as DR                      # noqa: E402
from prediction import increments as INC                  # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from prediction.tracker_sys import run_system_tracker     # noqa: E402
from sim import learned_motion as L                       # noqa: E402
from sim import metrics as M                              # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""
NAME = f"07_case_study_frames{SUFFIX}"
ROUTE = "S2_TEST_06"
FRAMES = ("refcourse", "trackercourse", "gyroframe")
ROWS = ("coast", "cv", "learned_raw", "learned_recal")
DIET = {
    "refcourse": "REFERENCE (foot-truth) course at each window start. Uses truth: an upper "
                 "bound, and the framing Chapter 8 printed.",
    "trackercourse": "the tracker's own course estimate at each window start (atan2 of the "
                     "filter velocity when the clone opens); low-speed guard holds the last "
                     "course below STILL_SPEED_MS. No truth.",
    "gyroframe": "the filter's course at gap onset (from the last fixes) propagated by the "
                 "bias-corrected yaw gyro through the gap; gyro sign measured on the "
                 "validation track. No truth after onset; the usual dead-reckoning heading.",
}


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def compute() -> dict:
    import torch
    v3 = np.load(DATA_DIR / f"07_case_study{SUFFIX}.npz", allow_pickle=True)
    G = float(v3["outage_s"])
    starts = [float(x) for x in np.asarray(v3["sweep_starts_s"], float)]
    dev = "mps" if (torch.backends.mps.is_available() and not FAST) else "cpu"
    model, norm, meta = L.load_checkpoint(DATA_DIR / f"07_motion_model{SUFFIX}.pt",
                                          device=dev, forbid_tracks=(ROUTE,))
    lw = INC.LearnedWindows(ROUTE, model, norm, dev)
    f_val = INC.recal_factor(fast=FAST, source="val")
    sign = CR.gyro_yaw_sign("ped", [CO.load_ped_record("S1_TEST_03")])
    rec = CO.load_ped_record(ROUTE)
    cfg = CO.ped_cfg()
    full = run_system_tracker(rec, cfg)
    align = DR.fit_alignment(full, rec)
    tt = align.truth_t_s
    res = {f: {r: {"p50": [], "end": []} for r in ROWS} for f in FRAMES}
    guards = []
    for t0 in starts:
        t1 = t0 + G
        kept = [f for f in rec.fixes if not (t0 <= f.t <= t1)]       # 07's own mask
        i0 = int(np.searchsorted(rec.t_s, t0))
        v0 = full.vel[i0][:2]
        sel = lw.select(t0, t1)
        if sel.size < 5:
            continue
        base = {"cv": INC.cv_increments(lw.ws.t_start_s[sel], lw.ws.frame_yaw_rad[sel],
                                        float(np.linalg.norm(v0))),
                "learned_raw": INC.learned_increments(lw, t0, t1, 1.0),
                "learned_recal": INC.learned_increments(lw, t0, t1, f_val)}
        psi0 = float(np.arctan2(v0[1], v0[0])); bgz = float(full.bias_g[i0][2])
        pf = (lambda tq: CR.gyro_heading(rec, t0, psi0, bgz, sign["gyro_yaw_sign"],
                                         np.atleast_1d(tq))[0])
        coast = run_system_tracker(rec, cfg, fixes=kept)
        for f in FRAMES:
            for r in ROWS:
                if r == "coast":
                    run = coast
                else:
                    inc = base[r]
                    if f == "trackercourse":
                        import copy
                        inc = [copy.copy(w) for w in inc]
                        for w in inc:
                            w.frame = "tracker"
                    elif f == "gyroframe":
                        inc = CR.reframe(inc, pf)
                    run = run_system_tracker(rec, cfg, fixes=kept, increments=inc)
                    if f == "trackercourse":
                        guards.append((run.n_tracker_course_guarded, run.n_tracker_framed))
                e = align.errors(run, t0, t1)
                res[f][r]["p50"].append(float(np.percentile(e, 50)))
                end = int(np.argmin(np.abs(tt - t1)))
                res[f][r]["end"].append(float(np.linalg.norm(
                    align.track_of(run)[end] - align.truth_xy_m[end])))
    out = {}
    for f in FRAMES:
        for r in ROWS:
            p50 = np.asarray(res[f][r]["p50"]); end = np.asarray(res[f][r]["end"])
            out[f"{f}__{r}__p50_m__per_placement"] = p50
            out[f"{f}__{r}__p50_m__median"] = np.float64(np.median(p50))
            out[f"{f}__{r}__err_end_m__per_placement"] = end
            out[f"{f}__{r}__err_end_m__median"] = np.float64(np.median(end))
    g, n = sum(a for a, _ in guards), sum(b for _, b in guards)
    out["trackercourse__guarded_frac"] = np.float64(g / n if n else np.nan)
    out["sweep_starts_s"] = np.asarray(starts, float)
    out["outage_s"] = np.float64(G)
    out["recal_factor_val"] = np.float64(f_val)
    out["gyro_yaw_sign"] = np.float64(sign["gyro_yaw_sign"])
    out["gyro_yaw_vs_course_corr_val"] = np.float64(sign["gyro_yaw_vs_course_corr"])
    out["route_track"] = ROUTE
    out["model_seed"] = np.int64(meta["seed"])
    out["span"] = (f"ULISS {ROUTE} (held-out subject S2), fixes masked {G:g} s at starts "
                   f"{starts} s (07_case_study's own sweep), Ch8 checkpoint seed "
                   f"{meta['seed']}, validation recal factor; window P50 and gap-end error vs "
                   "the foot reference, alignment fixed on the full-fix run")
    out["definitions"] = json.dumps({
        "framing_diet": DIET,
        "rows": {"coast": "no increments (identical in every framing)",
                 "cv": "Ch8 CV increment: tracker onset speed held, R = 0.3^2 I",
                 "learned_raw": "Ch8 learned increment, raw network sigma",
                 "learned_recal": "Ch8 learned increment, sigma x sqrt(overconfidence_factor_val)"},
        "p50_m": "07_case_study's metric: P50 of horizontal error over the outage window "
                 "(pooled per sample on the reference time base) per placement; __median "
                 "is the median over placements",
        "err_end_m": "horizontal error at the reference sample nearest the gap end",
        "trackercourse__guarded_frac": "fraction of tracker-framed windows whose course "
                                        "was held because speed < STILL_SPEED_MS",
    }, sort_keys=True)
    return out


def main() -> int:
    if Path(DATA_DIR).resolve() == (HERE.parent / "figures" / "data").resolve() and \
            os.environ.get("NVMT_PROMOTE") != "1":
        raise SystemExit("RW3-R6: write to a SCRATCH data dir (NVMT_DATA_DIR) until promote.")
    d = compute()
    require_span(NAME, d)
    np.savez(DATA_DIR / f"07_case_study_frames{SUFFIX}.npz", **d)
    root = HERE.parents[1]
    srcs = [Path(__file__).resolve(), HERE / "prediction/can_rung.py",
            HERE / "prediction/increments.py", HERE / "prediction/tracker_sys.py",
            HERE / "sim/tracker.py", HERE / "07_case_study.py"]
    prov = {"figure": NAME, "script": str(Path(__file__).resolve().relative_to(root)),
            "cached_arrays": f"book/figures/data/{NAME}.npz", "span": d["span"],
            "definitions": json.loads(d["definitions"]),
            "derived_input": [
                {"cache": f"book/figures/data/07_recal_val{SUFFIX}.npz",
                 "cache_sha256": _sha(DATA_DIR / f"07_recal_val{SUFFIX}.npz")},
                {"cache": f"book/figures/data/07_case_study{SUFFIX}.npz",
                 "cache_sha256": _sha(DATA_DIR / f"07_case_study{SUFFIX}.npz"),
                 "what_for": "route, outage length and sweep placements"}],
            "headline_numbers": {k: float(v) for k, v in d.items()
                                 if np.ndim(v) == 0 and np.asarray(v).dtype.kind in "fiu"},
            "is_a_smoke_arm": FAST,
            "source_sha256": {str(p.relative_to(root)): _sha(p) for p in srcs if p.exists()}}
    prov["emission"] = SC.emission_stamp()
    (DATA_DIR / f"{NAME}.prov.json").write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    print(f"wrote {DATA_DIR / (NAME + '.npz')}")
    for f in FRAMES:
        print(f"  {f:<14}" + "  ".join(f"{r} {float(d[f'{f}__{r}__p50_m__median']):.2f}/"
                                         f"{float(d[f'{f}__{r}__err_end_m__median']):.2f}"
                                         for r in ROWS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
