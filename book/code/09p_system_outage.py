"""`09p_system_outage` -- the predictor as an ADDITION to the complete tracker.

    NVMT_DATA_DIR=<scratch> python3 book/code/09p_system_outage.py
    NVMT_DATA_DIR=<scratch> NVMT_FAST=1 python3 book/code/09p_system_outage.py

Protocol: agent-system/memory/scans/2026-11-13-ch9-rw3-case-study-protocol.md (A2 §11,
A3 §14, signed by Kalman 2026-11-13); rulings RW3-J1..J9, K1..K6, R6..R10.

Ladder per placement: coast -> system -> system + predictor, on the SAME masked gap.
Order of the run (protocol order): the legacy cells first (ped G = 60 s, car G = 10 s),
then the outage-length sweep, then the route arm (oracle only, RW3-R10). Every cell is
checkpointed to `<DATA_DIR>/_partials_09p_system_outage/` so a dead run resumes.

Calibration constants are VALIDATION-measured throughout (RW3-J5): the Ch8 recal factor
(`07_recal_val`), the head inflation (`09p_inflation_val`), the route sigma_w /
sigma_cross (validation references), the car sigma_ref (train). Writes to a SCRATCH
data dir only until Maestro says promote (RW3-R6).

Corrected 2027-01 (errata 10): the ladder compared every arm with the coast only. Three
SIMPLE arms now run on the same pedestrian gaps and are scored the same way
(`simple_path`): hold the last velocity, hold the last speed and turn with the gyro, and
the same rule started from the tracker's own state. They are not filter arms, so they sit
outside the protocol roster (`SA.SYSTEM_ARMS`, hash unchanged). The `fitted` phase runs
the gyro-course system and the simple rule on the three walks the learned model was
trained or validated on; those keys start with `pedfit_` and are never pooled with `ped_`.

Key grammar (§6.4): `<corpus>_<arm>__g<GG>p<d>s[__<stratum>]__<metric>__<stat>`.
Pooling for every family is in `definitions` (`scoring_outage.POOLING`).
"""
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prediction import calibration as CAL                # noqa: E402
from prediction import can_rung as CR                    # noqa: E402
from prediction import corpora as CO                     # noqa: E402
from prediction import dropout as DR                     # noqa: E402
from prediction import increments as INC                 # noqa: E402
from prediction import route as RT                       # noqa: E402
from prediction import rungs as RG                       # noqa: E402
from prediction import scoring_outage as SO              # noqa: E402
from prediction import sidecar as SC                     # noqa: E402
from prediction import system_arms as SA                 # noqa: E402
from prediction.tracker_sys import run_system_tracker    # noqa: E402
from sim import learned_motion as L                      # noqa: E402
from sim.cache import DATA_DIR, require_span             # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_system_outage_fast" if FAST else "09p_system_outage"   # LITERAL, both arms
PARTIALS = Path(DATA_DIR) / f"_partials_{NAME}"
PROTOCOL = HERE.parents[1] / "agent-system/memory/scans/2026-11-13-ch9-rw3-case-study-protocol.md"
CORPORA = tuple(os.environ.get("NVMT_SYS_CORPORA", "ped").split(","))
PRIMARY = {"ped": "err_end_cross", "car": "err_end_along", "carshift": "err_end_along"}
LEGACY_G = {"ped": 60.0, "car": 10.0, "carshift": 10.0}
LADDER_ARMS = {"ped": ("coast", "system", "system_cvinc", "system_cv", "system_pseudo",
                       "system_pseudo_rx_ci", "system_pseudo_rx_naive"),
               "car": ("coast", "system", "system_r4", "system_cv", "system_pseudo",
                       "system_pseudo_rx_ci", "system_pseudo_rx_naive")}
LADDER_ARMS["ped"] += ("system_refcourse", "system_pseudo_rx_ci_refcourse")      # RW3-R11 twins
LADDER_ARMS["car"] += ("system_refcourse", "system_pseudo_rx_ci_refcourse",
                       "system_gyroframe", "system_pseudo_rx_ci_gyroframe")
LADDER_ARMS["carshift"] = LADDER_ARMS["car"]
PREV_RUNG = {"system": "coast", "system_pseudo_rx_ci": "system",
             "system_pseudo_rx_naive": "system", "system_pseudo": "system",
             "system_cv": "system", "system_cvinc": "coast", "system_r4": "coast",
             "oracle_route": "system", "system_pseudo_rx_ci_refcourse": "system_refcourse",
             "system_pseudo_rx_ci_gyroframe": "system_gyroframe",
             "oracle_route_refcourse": "system_refcourse", "oracle_route_gyroframe": "system_gyroframe"}
JITTER_ARMS = ("system_pseudo", "system_pseudo_rx_ci", "system_pseudo_rx_naive",
               "system_pseudo_rx_ci_refcourse", "system_pseudo_rx_ci_gyroframe")
ROUTE_ARMS = ("oracle_route", "oracle_route_refcourse", "oracle_route_gyroframe")
TWIN_JIT = ("system_pseudo_rx_ci_refcourse", "system_pseudo_rx_ci_gyroframe")
SIMPLE_ARMS = ("hold_velocity", "hold_speed_gyro", "hold_speed_gyro_trkstart")
SIMPLE_VS = ("coast", "system", "system_cvinc", "system_gyroframe")     # paired, total end error
FITTED_WALKS = ("S1_TEST_01", "S1_TEST_02", "S1_TEST_03")   # learned model: trained on 01, 02; validated on 03
FITTED_CACHE = {"S1_TEST_01": "06_uliss_track_real"}        # the one walk corpora.py has no route entry for
FITTED_ARMS = ("system", "system_gyroframe") + SIMPLE_ARMS
R_GRID = np.geomspace(1.0, 300.0, 13)
SCALARS = ("err_end", "err_end_along", "err_end_cross", "err_peak", "jump", "jump_2s",
           "sigma_over_err_at_gap_end", "coverage_radial_2dof__at90", "nsq__p50",
           "reacq_first_fix_nis", "reacq_gated_count", "gate_reject__frac",
           "gate_reject_cf13p8__frac", "confident_wrong__frac", "prior_d2__p50",
           "n_priors_offered", "n_priors_applied", "n_forecasts_per_gap",
           "route_applied", "route_off_route_n", "route_rejected", "route_offered",
           "route_rejected__frac", "route_d2_p50", "route_d2_p90", "n_tracker_framed", "n_tracker_course_guarded")


def _load(name):
    spec = importlib.util.spec_from_file_location(f"_m_{name}", HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# per-corpus setup
# --------------------------------------------------------------------------

def setup(corpus):
    cs = _load("09p_case_study")
    spec = RG.corpus_spec(corpus, fast=False)
    labels = spec["test_labels"][:1] if FAST else spec["test_labels"]
    records = RG.load_records(corpus, labels)
    ws_by, _ = RG.windows_per_record(records, frame_sign=spec["frame_sign"])
    tuning = RG.frozen_tuning(corpus, fast=FAST)
    tuned = dict(tuning["bare"]); tuned["classical_rung"] = tuning["classical_rung"]
    infl = DR.measured_inflation(corpus, fast=FAST, source="val")
    val = RG.load_records(corpus, spec["val_labels"])
    rsig = RT.sigma_val(corpus, val)
    out = dict(cs=cs, spec=spec, records=records, ws_by=ws_by, tuned=tuned, infl=infl,
               route_sigma=rsig, legacy=cs._grid_params(corpus))
    if corpus == "ped":
        import torch
        dev = "mps" if torch.backends.mps.is_available() else "cpu"
        model, norm, _ = L.load_checkpoint(Path(DATA_DIR) / f"07_motion_model{'_fast' if FAST else ''}.pt",
                                           device=dev, forbid_tracks=tuple(labels))
        out["lw"] = {r.label: INC.LearnedWindows(r.label, model, norm, dev) for r in records}
        out["recal"] = INC.recal_factor(fast=FAST, source="val")
        out["gyro_sign"] = CR.gyro_yaw_sign("ped", val)
    else:
        from prediction import head as HD
        z = CO.load_car_cache()
        sp = CO.car_token_split(z, HD.resolve_split("car"))
        out["can_cal"] = CR.calibrate(list(sp.train) + list(sp.val))
        out["can"], out["can_missing"] = {}, []
        for r in records:
            try:
                out["can"][r.label] = CR.can_for_token(r.label)
            except Exception as e:                           # noqa: BLE001
                out["can_missing"].append(f"{r.label}: {type(e).__name__}")
    return out


def car_sigma_ref():
    """K5 / A3 fix 5: horizontal fix-versus-pose residual RMS on car TRAIN segments,
    and its per-axis value (/ sqrt 2)."""
    z = CO.load_car_cache()
    tsplit = CO.car_token_split(z, __import__("prediction.head", fromlist=["x"]).resolve_split("car"))
    res = []
    for tok in tsplit.train:
        rec = CO.load_car_record(z, tok)
        tt = np.asarray(rec.truth_t_s, float); xy = np.asarray(rec.truth_pos_m, float)[:, :2]
        for f in rec.fixes:
            if tt[0] <= f.t <= tt[-1]:
                ref = np.array([np.interp(f.t, tt, xy[:, 0]), np.interp(f.t, tt, xy[:, 1])])
                res.append(np.asarray(f.pos_ned, float)[:2] - ref)
    r = np.asarray(res)
    h = float(np.sqrt(np.mean((r ** 2).sum(1))))
    return {"car_sigma_ref_train_horizontal_rms_m": h,
            "car_sigma_ref_train_per_axis_m": h / np.sqrt(2.0),
            "car_sigma_ref_train_n_fixes": int(len(r)),
            "car_sigma_ref_train_segments": list(tsplit.train)}


# --------------------------------------------------------------------------
# one placement, one arm
# --------------------------------------------------------------------------

def score(run, align, rec, corpus, t0, t1, head_ref, inv_align, gate, sigma_ref=None):
    res = run.res
    tt = align.truth_t_s
    est = align.track_of(res)
    ref = align.truth_xy_m
    e_xy = est - ref
    e = np.linalg.norm(e_xy, axis=1)
    gap = (tt >= t0) & (tt <= t1)
    end = int(np.argmin(np.abs(tt - t1)))
    out = SO.err_components(est[end], ref[end], head_ref[end])
    out["err_peak"] = SO.err_peak(e[gap])
    out.update({k: v for k, v in SO.jump(res.fix_t, res.fix_rejected, res.fix_dpos_m, t1).items()
                if k in ("jump", "jump_2s")})
    var_n = np.interp(tt, res.t, np.asarray(res.P_diag)[:, 0])
    var_e = np.interp(tt, res.t, np.asarray(res.P_diag)[:, 1])
    r95 = SO.r95_m(var_n, var_e)
    rec_s = SA.PLACEMENT[corpus]["recovery_s"]
    tr = [SO.t_recover(tt, e, r95, t1, rec_s, r) for r in R_GRID]
    out["t_recover_curve_s"] = np.array([x["t_recover_s"] for x in tr])
    out["t_recover_curve_censored"] = np.array([x["censored"] for x in tr], bool)
    ar = DR.ArmRun(arm=run.arm, res=res, hook=None, gap_s=run.gap_s, rungs=(), fixes_masked=0)
    c = DR.consistency(ar, align)
    for k in ("sigma_over_err_at_gap_end", "coverage_radial_2dof__at90", "nsq__p50",
              "gate_reject__frac", "prior_d2__p50", "n_priors_offered", "n_priors_applied"):
        out[k] = c[k]
    rq = DR.reacquisition(ar, window_s=rec_s)
    out["reacq_first_fix_nis"] = rq["reacq_first_fix_nis"]
    out["reacq_gated_count"] = rq["reacq_gated_count"]
    d2 = np.asarray(getattr(res, "prior_d2", []), float)
    out["gate_reject_cf13p8__frac"] = SO.gate_reject_counterfactual_frac(d2)
    # confident_wrong: packets that PASSED the gate, d2 vs the eventual reference
    hook = run.hook
    offered = list(getattr(hook, "offered", []) or [])
    cw_m, cw_S, cw_r = [], [], []
    for pk, dd in zip(offered, d2):
        if hasattr(pk, "R") and dd <= gate:
            rr = np.array([np.interp(pk.t, tt, ref[:, 0]), np.interp(pk.t, tt, ref[:, 1])])
            cw_m.append(pk.z[:2]); cw_S.append(np.asarray(pk.R)[:2, :2]); cw_r.append(inv_align(rr))
    out["confident_wrong__frac"] = SO.confident_wrong_frac(cw_m, cw_S, cw_r) if cw_m else float("nan")
    out["n_forecasts_per_gap"] = float(getattr(hook, "n_issues", 1 if offered else 0))
    out["route_applied"] = float(getattr(res, "route_applied", 0))
    out["route_rejected"] = float(getattr(res, "route_rejected", 0))
    rd2 = np.asarray(getattr(res, "route_d2", []), float)
    out["route_offered"] = float(rd2.size)
    out["route_rejected__frac"] = float(out["route_rejected"] / rd2.size) if rd2.size else float("nan")
    out["route_d2_p50"] = float(np.median(rd2)) if rd2.size else float("nan")
    out["route_d2_p90"] = float(np.percentile(rd2, 90)) if rd2.size else float("nan")
    out["route_off_route_n"] = float(getattr(hook, "off_route", 0))
    out["n_tracker_framed"] = float(getattr(res, "n_tracker_framed", 0))
    out["n_tracker_course_guarded"] = float(getattr(res, "n_tracker_course_guarded", 0))
    om = np.asarray(getattr(res, "prior_omega", []), float)
    out["omega"] = om[np.isfinite(om)]
    pre = np.asarray(getattr(res, "prior_pre_pos", np.zeros((0, 3))))
    post = np.asarray(getattr(res, "prior_post_pos", np.zeros((0, 3))))
    out["disp_step"] = SO.disp_step_m(pre[:, :2], post[:, :2]) if len(pre) else np.zeros(0)
    rows = getattr(hook, "rows", None)
    out["jitter_rows"] = np.asarray(rows, float) if rows else np.zeros((0, 4))
    if rows:
        r_ = np.asarray(rows, float)
        out["fc_revision_h2to1"] = SO.fc_revision_m(r_[:, 0], r_[:, 1], r_[:, 2:4],
                                                    h_from=2.0, h_to=1.0, dt_s=1.0)
    out["gap_samples"] = e[gap]
    out["gap_var_mean_m2"] = float(np.mean(var_n[gap] + var_e[gap]))      # stated, horizontal
    out["gap_mse_m2"] = float(np.mean(e[gap] ** 2))                       # real, horizontal
    if sigma_ref is not None:
        out["coverage_radial_2dof__at90__sigma_ref"] = SO.coverage_with_sigma_ref(
            e_xy[gap], var_n[gap], var_e[gap], sigma_ref)
    return out


def simple_path(rec, t_query, *, t_s, p, v, turn, bias_z=0.0, sign=1.0):
    """Horizontal path of a rule with no filter: start at `p` (north, east) at time `t_s`,
    keep the speed |v|, and either keep the direction of `v` or turn it by the yaw gyro
    (bias `bias_z` removed, axis sign `sign`). Causal: the inputs are one state from
    before the gap and the gyro up to each query time. No fix, no reference."""
    tq = np.maximum(np.asarray(t_query, float), t_s)
    p = np.asarray(p, float)[:2]; v = np.asarray(v, float)[:2]
    if not turn:
        return p + v * (tq - t_s)[:, None]
    gt = np.asarray(rec.t_s, float)
    grid = np.r_[t_s, gt[(gt > t_s) & (gt <= tq.max())], tq.max()]
    psi = CR.gyro_heading(rec, t_s, float(np.arctan2(v[1], v[0])), bias_z, sign, grid)
    step = np.diff(grid)[:, None]
    u = np.c_[np.cos(psi), np.sin(psi)]
    d = np.r_[np.zeros((1, 2)), np.cumsum(0.5 * (u[1:] + u[:-1]) * step, axis=0)]
    d *= float(np.hypot(*v))
    return p + np.c_[np.interp(tq, grid, d[:, 0]), np.interp(tq, grid, d[:, 1])]


def simple_start(arm, rec, full, t0):
    """The pre-gap state each simple arm is allowed: the last fix strictly before the gap,
    or the tracker's state at the last inertial sample strictly before it. The gyro bias
    is the tracker's own at that sample, from THIS chapter's filter settings (`ped_cfg`).
    The independent second check (verify-REPORT.md item 6) took the bias from a tracker with
    other bias random walks (5e-3, 2e-5), which alone moves the 60 s P50 / P90 from
    11.6 / 25.9 to 12.0 / 25.1 m; the count against the gyro-course system is 43 of 45 in both."""
    i = int(np.searchsorted(full.t, t0)) - 1
    bias = float(full.bias_g[i][2])
    if arm == "hold_speed_gyro_trkstart":
        return dict(t_s=float(full.t[i]), p=full.pos[i], v=full.vel[i], turn=True, bias_z=bias)
    f = [x for x in rec.fixes if x.t < t0][-1]
    return dict(t_s=float(f.t), p=f.pos_ned, v=f.vel_ned, turn=arm == "hold_speed_gyro",
                bias_z=bias)


def score_simple(arm, rec, full, align, t0, t1, head_ref, sign):
    """Same alignment, same end sample, same components as `score`."""
    tt = align.truth_t_s
    xy = simple_path(rec, np.minimum(tt, tt[int(np.argmin(np.abs(tt - t1)))]),
                     sign=sign, **simple_start(arm, rec, full, t0))
    est = np.c_[xy, np.ones(len(xy))] @ np.asarray(align.A, float)
    end = int(np.argmin(np.abs(tt - t1)))
    out = SO.err_components(est[end], align.truth_xy_m[end], head_ref[end])
    gap = (tt >= t0) & (tt <= t1)
    out["err_peak"] = SO.err_peak(np.linalg.norm(est - align.truth_xy_m, axis=1)[gap])
    return out


def run_cell(corpus, G, arms, st, sigma_ref):
    """Every placement of one (corpus, G) cell for `arms`. Returns per-placement rows."""
    cfg = st["spec"]["cfg"]; gate = float(cfg["gate_chi2"])
    rows = []
    for rec in st["records"]:
        ws = st["ws_by"][rec.label]
        anchors = RG.anchors_of(ws)
        head_f, _hn, _op = st["cs"]._head_forecaster(corpus, ws)
        memo = {}

        def hf(a, _m=memo, _h=head_f):
            if a not in _m:
                _m[a] = _h(a)
            return _m[a]
        full = run_system_tracker(rec, cfg)
        align = DR.fit_alignment(full, rec)
        A = np.asarray(align.A, float)
        Minv, trn = np.linalg.inv(A[:2]), A[2]
        inv_align = (lambda r, Mi=Minv, t_=trn: (np.asarray(r) - t_) @ Mi)
        head_ref = SO.reference_heading_rad(align.truth_t_s, align.truth_xy_m)
        poly = RT.oracle_polyline_ned(rec, align, corpus)
        offset = RT.oracle_offset_m(rec.label, st["route_sigma"]["sigma_cross_val_m"])
        lg = st["legacy"]
        legacy = DR.placement_grid(rec, gap_s=lg["gap_s"], step_s=lg["step_s"],
                                   start_offset_s=lg["start_offset_s"],
                                   end_margin_s=lg["end_margin_s"])
        legacy_t0 = {float(anchors[int(np.argmin(np.abs(anchors - x)))]) for x in legacy}
        grid = SA.dense_grid(rec, corpus, G)
        if FAST:
            grid = grid[:2]
        for nominal in grid:
            j = int(np.argmin(np.abs(anchors - nominal)))
            t0 = float(anchors[j]); t1 = t0 + G
            if t1 > rec.overlap_s()[1]:
                continue
            i0 = int(np.searchsorted(full.t, t0))
            v0 = full.vel[i0][:2]; p0 = full.pos[i0][:2]
            streams = {}
            if corpus == "ped":
                lw = st["lw"][rec.label]
                streams["learned_val"] = INC.learned_increments(lw, t0, t1, st["recal"])
                sel = lw.select(t0, t1)
                streams["cv"] = INC.cv_increments(lw.ws.t_start_s[sel], lw.ws.frame_yaw_rad[sel],
                                                  float(np.linalg.norm(v0)))
                if "gyro_sign" in st:                    # RW3-R12 gyroframe twin
                    psi0 = float(np.arctan2(v0[1], v0[0])); bgz = float(full.bias_g[i0][2])
                    pf = (lambda tq, a=t0, b=psi0, c=bgz: CR.gyro_heading(
                        rec, a, b, c, st["gyro_sign"]["gyro_yaw_sign"], np.atleast_1d(tq))[0])
                    for nm in ("learned_val", "cv"):
                        streams[f"{nm}_gyro"] = CR.reframe(streams[nm], pf)
            if corpus != "ped":
                psi0 = float(np.arctan2(v0[1], v0[0])); bgz = float(full.bias_g[i0][2])
                cal = st["can_cal"]
                streams["cv"] = CR.cv_increments(rec, t0, t1, float(np.linalg.norm(v0)), cal, psi0, bgz)
                if rec.label in st["can"]:
                    streams["can"] = CR.can_increments(rec, st["can"][rec.label], t0, t1, cal, psi0, bgz)
                # reference-course twins (RW3-R11, upper bound): frame = reference course
                tt_r = np.asarray(rec.truth_t_s, float); xy_r = np.asarray(rec.truth_pos_m, float)[:, :2]
                vr = np.gradient(xy_r, tt_r, axis=0)
                crs_r = np.unwrap(np.arctan2(vr[:, 1], vr[:, 0]))
                for nm in ("cv", "can"):
                    if nm in streams:
                        streams[f"{nm}_refcourse"] = [
                            type(w)(w.t_start, w.t_end, w.z_m, w.R_m,
                                    CR._C(float(np.interp(w.t_start, tt_r, crs_r))),
                                    gate_chi2=w.gate_chi2) for w in streams[nm]]
            jit = {a: hf(a) for a in anchors if t0 - 1e-9 <= a < t1 - 2.0 + 1e-9}
            rx = SA.reissue_anchors(anchors, t0, t1)
            dpsi = SO.heading_change_deg(head_ref, align.truth_t_s, t0, t1)
            base = dict(record=rec.label, t0=t0, nominal=float(nominal),
                        is_legacy=bool(any(abs(t0 - x) < 1e-6 for x in legacy_t0)) and G == LEGACY_G[corpus],
                        dpsi_deg=dpsi, stratum=SO.stratum(dpsi, corpus) or "")
            for arm in arms:
                if arm in SIMPLE_ARMS:
                    rows.append(dict(base, arm=arm, eligible=True, **score_simple(
                        arm, rec, full, align, t0, t1, head_ref,
                        st["gyro_sign"]["gyro_yaw_sign"])))
                    continue
                kw = {}
                if corpus != "ped" and SA.increments_stream_for(arm, corpus) == "can" \
                        and "can" not in streams:
                    continue                                   # CAN absent: not improvised
                if arm in ROUTE_ARMS:
                    if not RT.eligible(poly, p0, v0):
                        rows.append(dict(base, arm=arm, eligible=False)); continue
                    kw["route"] = dict(poly_ned=poly, offset_m=offset,
                                       sigma_w=st["route_sigma"]["sigma_w_val_m"],
                                       sigma_b=st["route_sigma"]["sigma_cross_val_m"])
                run = SA.run_system_arm(
                    rec, cfg, arm=arm, corpus=corpus, t_start_s=t0, gap_s=G, streams=streams,
                    tuned=st["tuned"], head_forecaster=hf, inflate_factor=st["infl"]["factor"],
                    reissue_anchors=rx, jitter_forecasts=(jit if arm in JITTER_ARMS else None), **kw)
                m = score(run, align, rec, corpus, t0, t1, head_ref, inv_align, gate,
                          sigma_ref if corpus != "ped" else None)
                rows.append(dict(base, arm=arm, eligible=True, **m))
    return rows


def cell_rows(corpus, G, phase, arms, st, sigma_ref):
    PARTIALS.mkdir(parents=True, exist_ok=True)
    p = PARTIALS / f"{corpus}_{SA.gap_tag(G)}_{phase}.npy"
    if p.exists():
        return list(np.load(p, allow_pickle=True))
    rows = run_cell(corpus, G, arms, st, sigma_ref)
    np.save(p, np.asarray(rows, dtype=object), allow_pickle=True)
    print(f"  cell {corpus} G={G:g} {phase}: {len(rows)} rows", flush=True)
    return rows


# --------------------------------------------------------------------------
# aggregation
# --------------------------------------------------------------------------

def aggregate(corpus, G, rows, out, pops):
    tag = SA.gap_tag(G)
    arms = sorted({r["arm"] for r in rows})
    by = {a: [r for r in rows if r["arm"] == a and r.get("eligible", True)] for a in arms}
    sysrows = {(r["record"], r["t0"]): r for r in by.get("system", [])}
    any_arm = by.get("coast") or next(iter(by.values()))
    starts = [r["t0"] for r in any_arm]
    recs = [r["record"] for r in any_arm]
    nonov = []
    for lab in dict.fromkeys(recs):
        idx = [i for i, x in enumerate(recs) if x == lab]
        sub = SA.nonoverlap_subset([starts[i] for i in idx], G, SA.PLACEMENT[corpus.removesuffix("fit")]["recovery_s"])
        nonov += [(lab, starts[idx[k]]) for k in sub]
    nonov = set(nonov)
    strata = {}
    for r in any_arm:
        strata.setdefault(r["stratum"] or "none", 0); strata[r["stratum"] or "none"] += 1
    pops[f"{corpus}.{tag}"] = {"n_records": len(set(recs)), "n_dense": len(any_arm),
                               "n_nonoverlap": len(nonov), "strata": strata}
    out[f"{corpus}__{tag}__placement_record"] = np.asarray(recs)
    out[f"{corpus}__{tag}__placement_start_s"] = np.asarray(starts, float)
    out[f"{corpus}__{tag}__is_legacy_placement"] = np.asarray([r["is_legacy"] for r in any_arm], bool)
    out[f"{corpus}__{tag}__dpsi_deg__per_placement"] = np.asarray([r["dpsi_deg"] for r in any_arm])
    out[f"{corpus}__{tag}__n_turn45"] = int(sum(r["dpsi_deg"] >= SO.TURN_DEG for r in any_arm))
    prim = PRIMARY[corpus.removesuffix("fit")]
    for a, rs in by.items():
        pre = f"{corpus}_{a}__{tag}"
        n_all = sum(1 for r in rows if r["arm"] == a)
        out[f"{pre}__n_eligible"] = len(rs); out[f"{pre}__n_placements"] = n_all
        if not rs:
            continue
        for m in SCALARS + ("coverage_radial_2dof__at90__sigma_ref",):
            if m not in rs[0]:
                continue
            v = np.asarray([r[m] for r in rs], float)
            out[f"{pre}__{m}__per_placement"] = v
            s = SO.summary(v)
            unit = "_m" if m.startswith(("err", "jump")) else ""
            for stn in ("p50", "p90", "max", "mean"):
                out[f"{pre}__{m}__{stn}{unit}"] = s[stn]
            pr = {}
            for r in rs:
                pr.setdefault(r["record"], []).append(r[m])
            out[f"{pre}__{m}__per_record_p50"] = json.dumps(
                {k: float(np.nanmedian(x)) for k, x in pr.items()}, sort_keys=True)
        # coverage pooled as the mean over placements (the kill rule's input)
        out[f"{pre}__coverage_radial_2dof__at90"] = float(np.nanmean([r["coverage_radial_2dof__at90"] for r in rs]))
        out[f"{pre}__sigma_over_err_at_gap_end__p50"] = float(np.nanmedian([r["sigma_over_err_at_gap_end"] for r in rs]))
        out[f"{pre}__reacq_gated_count__sum"] = int(np.nansum([r["reacq_gated_count"] for r in rs]))
        # FILL-name aliases (Ch9 skeleton): pooled over placements, basis in definitions
        out[f"{pre}__reacq_gated_count"] = out[f"{pre}__reacq_gated_count__sum"]
        nt = float(np.nansum([r.get("n_tracker_framed", 0) for r in rs]))
        if nt:
            out[f"{pre}__tracker_course_guarded__frac"] = float(
                np.nansum([r.get("n_tracker_course_guarded", 0) for r in rs]) / nt)
        out[f"{pre}__gate_reject__frac"] = float(np.nanmean([r["gate_reject__frac"] for r in rs]))
        if "coverage_radial_2dof__at90__sigma_ref" in rs[0]:
            out[f"{pre}__coverage_radial_2dof__at90__sigma_ref"] = float(
                np.nanmean([r["coverage_radial_2dof__at90__sigma_ref"] for r in rs]))
        # t_recover curve: median over placements per radius and censored fraction
        tc = np.asarray([r["t_recover_curve_s"] for r in rs]); cc = np.asarray([r["t_recover_curve_censored"] for r in rs])
        out[f"{pre}__t_recover_curve__p50_s"] = np.median(tc, axis=0)
        out[f"{pre}__t_recover_curve__censored_frac"] = cc.mean(axis=0)
        out[f"{pre}__tier_hold_curve"] = SO.tier_hold_curve([r["err_peak"] for r in rs])
        out[f"{pre}__tier_end_curve"] = SO.tier_hold_curve([r["err_end"] for r in rs])
        # root mean square over the gap, stated (filter) and real (against the reference)
        out[f"{pre}__gap_stated__rms_m"] = float(np.sqrt(np.mean([r["gap_var_mean_m2"] for r in rs])))
        out[f"{pre}__gap_real__rms_m"] = float(np.sqrt(np.mean([r["gap_mse_m2"] for r in rs])))
        out[f"{pre}__coverage_radial_2dof__at90__per_record_mean"] = json.dumps(
            {k: float(np.nanmean([r["coverage_radial_2dof__at90"] for r in rs if r["record"] == k]))
             for k in dict.fromkeys(r["record"] for r in rs)}, sort_keys=True)
        g = np.concatenate([r["gap_samples"] for r in rs])
        sm = SO.summary(g)
        for stn in ("p50", "mean", "p90", "max"):
            out[f"{pre}__dropout_pos_err__{stn}_m"] = sm[stn]
        om = np.concatenate([r["omega"] for r in rs]) if rs else np.zeros(0)
        if a.startswith("system_pseudo_rx_ci") and om.size:
            out[f"{pre}__omega__per_packet"] = om
            out[f"{pre}__omega__p50"] = float(np.median(om))
            out[f"{pre}__omega__min"] = float(om.min()); out[f"{pre}__omega__max"] = float(om.max())
        if a in JITTER_ARMS:
            rv = np.concatenate([r.get("fc_revision_h2to1", np.zeros(0)) for r in rs])
            ds = np.concatenate([r["disp_step"] for r in rs])
            out.update(SO.jitter_keys(pre, rv, ds, enabled=True))
            pp = [float(np.percentile(r["fc_revision_h2to1"], 90)) for r in rs
                  if r.get("fc_revision_h2to1") is not None and len(r["fc_revision_h2to1"])]
            if pp:
                out[f"{pre}__fc_revision_h2to1__per_placement_p90__p50_m"] = float(np.median(pp))
                out[f"{pre}__fc_revision_h2to1_per_s__per_placement_p90__p50_mps"] = float(np.median(pp))
        for sname in ("turn", "straight", "curve"):
            ss = [r for r in rs if r["stratum"] == sname]
            out[f"{corpus}_{a}__{tag}__{sname}__n"] = len(ss)
            if ss:
                for m in ("err_end", prim):
                    out[f"{corpus}_{a}__{tag}__{sname}__{m}__p50_m"] = float(np.median([r[m] for r in ss]))
        # paired against system and against the previous rung
        for ref_arm, lab in (("system", "vs_system"), (PREV_RUNG.get(a), "vs_prev"),
                             (PREV_RUNG.get(a) if a.endswith(("_refcourse", "_gyroframe"))
                              else None, "vs_frame_system")):
            if ref_arm is None or ref_arm == a or ref_arm not in by:
                continue
            refrows = {(r["record"], r["t0"]): r for r in by[ref_arm]}
            pairs = [(r, refrows[(r["record"], r["t0"])]) for r in rs if (r["record"], r["t0"]) in refrows]
            if not pairs:
                continue
            d = np.asarray([x[prim] - y[prim] for x, y in pairs])
            rel = np.asarray([(x[prim] - y[prim]) / max(y[prim], 1e-9) for x, y in pairs])
            byrec = {}
            for (x, y), dd in zip(pairs, d):
                byrec.setdefault(x["record"], []).append(dd)
            ci = SO.record_bootstrap_ci(byrec, B=500 if FAST else SO.BOOT_B)
            ag = SO.sign_agreement({k: float(np.median(v)) for k, v in byrec.items()})
            nv = [dd for (x, _), dd in zip(pairs, d) if (x["record"], x["t0"]) in nonov]
            st_ = SO.sign_test_two_sided(nv)
            k0 = f"{pre}__{prim}__{lab}"
            out[f"{k0}__d_p50_m"] = float(np.median(d))
            out[f"{k0}__rel_p50"] = float(np.median(rel))
            out[f"{k0}__ci95_lo_m"] = ci["lo"]; out[f"{k0}__ci95_hi_m"] = ci["hi"]
            out[f"{k0}__bootstrap_units"] = json.dumps(ci["units"])
            out[f"{k0}__k_records_pay"] = ag["k_pays"]
            out[f"{k0}__direction"] = ag["direction"]
            out[f"{k0}__sign_test_nonoverlap_p"] = st_["p"]
            out[f"{k0}__sign_test_nonoverlap_n"] = st_["n"]
            if lab == "vs_prev":
                out[f"{pre}__sign_vs_prev__n_records"] = ag["k_pays"]
                out[f"{pre}__sign_vs_prev__of_n_records"] = ag["n_records"]
        if a != "system" and "system" in by and by["system"]:
            sp = f"{corpus}_system__{tag}"
            kr = SO.kill_rule_d_prime(
                coverage=out[f"{pre}__coverage_radial_2dof__at90"],
                coverage_system=out[f"{sp}__coverage_radial_2dof__at90"] if f"{sp}__coverage_radial_2dof__at90" in out
                else float(np.nanmean([r["coverage_radial_2dof__at90"] for r in by["system"]])),
                sigma_over_err_p50=out[f"{pre}__sigma_over_err_at_gap_end__p50"],
                sigma_over_err_p50_system=float(np.nanmedian([r["sigma_over_err_at_gap_end"] for r in by["system"]])),
                reacq_gated=out[f"{pre}__reacq_gated_count__sum"],
                reacq_gated_system=int(np.nansum([r["reacq_gated_count"] for r in by["system"]])))
            out[f"{pre}__kill_d_prime__pass"] = kr["pass"]
            out[f"{pre}__kill_d_prime__detail"] = json.dumps(kr)


def fitted_setup(st):
    """`setup("ped")` with the scored walks swapped for the three the learned model was
    fitted or validated on. NOT a clean test of the learned arms, and keyed apart."""
    import torch
    for k, v in FITTED_CACHE.items():
        CO.PED_ROUTE_CACHE.setdefault(k, v)
    records = RG.load_records("ped", FITTED_WALKS[1:2] if FAST else FITTED_WALKS)
    ws_by, _ = RG.windows_per_record(records, frame_sign=st["spec"]["frame_sign"])
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model, norm, meta = L.load_checkpoint(
        Path(DATA_DIR) / f"07_motion_model{'_fast' if FAST else ''}.pt", device=dev)
    lw = {r.label: INC.LearnedWindows(r.label, model, norm, dev) for r in records}
    return dict(st, records=records, ws_by=ws_by, lw=lw), meta


def aggregate_simple(prefix, G, rows, out):
    """Simple arms: summaries of the error components and, per arm, the number of gaps on
    which its total end error is the smaller one against each arm in SIMPLE_VS."""
    tag = SA.gap_tag(G)
    end = {a: {(r["record"], r["t0"]): r["err_end"] for r in rows if r["arm"] == a}
           for a in {r["arm"] for r in rows} if a in SIMPLE_ARMS + SIMPLE_VS}
    for a in SIMPLE_ARMS:
        rs = [r for r in rows if r["arm"] == a]
        if not rs:
            continue
        pre = f"{prefix}_{a}__{tag}"
        out[f"{pre}__n_placements"] = len(rs)
        for m in ("err_end", "err_end_along", "err_end_cross", "err_peak"):
            v = np.asarray([r[m] for r in rs], float)
            out[f"{pre}__{m}__per_placement"] = v
            s = SO.summary(v)
            for stn in ("p50", "p90", "max", "mean"):
                out[f"{pre}__{m}__{stn}_m"] = s[stn]
            out[f"{pre}__{m}__per_record_p50"] = json.dumps(
                {k: float(np.median([r[m] for r in rs if r["record"] == k]))
                 for k in dict.fromkeys(r["record"] for r in rs)}, sort_keys=True)
        for b in SIMPLE_VS:
            if b in end and set(end[b]) == set(end[a]):
                out[f"{pre}__err_end__n_better_than_{b}"] = int(
                    sum(end[a][k] < end[b][k] for k in end[a]))


def compute() -> tuple:
    out, pops, consts = {}, {}, {}
    order = []
    for c in CORPORA:
        Gs = SA.GAP_GRID_S[c]
        order += [(c, LEGACY_G[c], "ladder")]
        order += [(c, g, "ladder") for g in Gs if g != LEGACY_G[c]]
        if c == "ped":                                   # RW3-R12: the missing framing
            order += [(c, LEGACY_G[c], "gyro")] + [(c, g, "gyro") for g in Gs if g != LEGACY_G[c]]
            order += [(c, g, "simple") for g in Gs] + [(c, LEGACY_G[c], "fitted")]
    order += [(c, g, "twinjit") for c in CORPORA for g in SA.GAP_GRID_S[c]
              if any(c in SA.WIRING_SYS[a]["corpora"] for a in TWIN_JIT)]
    order += [(c, g, "route") for c in CORPORA for g in SA.GAP_GRID_S[c]
              if "oracle_route" in SA.WIRING_SYS and c in SA.WIRING_SYS["oracle_route"]["corpora"]]
    setups, srefs, rows_by, simple_by = {}, {}, {}, {}
    sref_all = car_sigma_ref() if any(c != "ped" for c in CORPORA) else None
    if sref_all:
        consts.update(sref_all)
    for c, G, phase in order:
        if c not in setups:
            setups[c] = setup(c)
            st = setups[c]
            consts[f"{c}_recal_factor_val"] = st.get("recal", float("nan"))
            consts[f"{c}_inflation_factor_val"] = st["infl"]["factor"]
            consts[f"{c}_route_sigma_cross_val_m"] = st["route_sigma"]["sigma_cross_val_m"]
            consts[f"{c}_route_sigma_w_val_m"] = st["route_sigma"]["sigma_w_val_m"]
            consts[f"{c}_route_sigma_val_records"] = st["route_sigma"]["records"]
            if "gyro_sign" in st:
                consts.update({f"{c}_gyroframe_{k}": v for k, v in st["gyro_sign"].items()})
            if "can_cal" in st:
                consts.update({f"{c}_{k}": v for k, v in st["can_cal"].items()})
                consts[f"{c}_can_missing"] = st["can_missing"]
        arms = (LADDER_ARMS[c] if phase == "ladder" else
                ("system_gyroframe", "system_pseudo_rx_ci_gyroframe") if phase == "gyro"
                else TWIN_JIT if phase == "twinjit" else
                tuple(a for a in ROUTE_ARMS if c in SA.WIRING_SYS[a]["corpora"]))
        if c not in SA.WIRING_SYS["oracle_route"]["corpora"] and phase == "route":
            continue
        srp = sref_all["car_sigma_ref_train_per_axis_m"] if (sref_all and c != "ped") else None
        if phase in ("simple", "fitted"):
            st_ = setups[c]
            if phase == "fitted":
                st_, meta = fitted_setup(st_)
                consts["pedfit_learned_model_train_tracks"] = list(meta.get("train_tracks", ()))
                consts["pedfit_learned_model_val_tracks"] = list(meta.get("val_tracks", ()))
            simple_by[(c, G, phase)] = cell_rows(
                c, G, phase, SIMPLE_ARMS if phase == "simple" else FITTED_ARMS, st_, None)
            continue
        new = cell_rows(c, G, f"{phase}2" if phase in ("route", "twinjit") else phase,
                        arms, setups[c], srp)
        if phase == "twinjit":            # B5: replace the twin rows run without the tap
            rows_by[(c, G)] = [r for r in rows_by.get((c, G), []) if r["arm"] not in TWIN_JIT]
        rows_by.setdefault((c, G), []).extend(new)
    for (c, G), rows in rows_by.items():
        aggregate(c, G, rows, out, pops)
    for (c, G, phase), rows in simple_by.items():
        if phase == "simple":
            aggregate_simple(c, G, rows_by[(c, G)] + rows, out)
        else:
            sysr = [r for r in rows if r["arm"] not in SIMPLE_ARMS]
            aggregate(f"{c}fit", G, sysr, out, pops)
            aggregate_simple(f"{c}fit", G, rows, out)
    return out, pops, consts


PRINT_CELLS = {
    "ladder_table_ped_g60": [f"ped_{a}__g60p0s__{m}" for a in ("coast", "system", "system_pseudo_rx_ci")
                             for m in ("err_end_cross__p50_m", "err_end__p50_m", "err_end__p90_m",
                                       "err_peak__p50_m", "jump__p50_m", "coverage_radial_2dof__at90",
                                       "sigma_over_err_at_gap_end__p50")]
                            + ["ped_system__g60p0s__sign_vs_prev__n_records",
                               "ped_system_pseudo_rx_ci__g60p0s__sign_vs_prev__n_records"],
    "ped_sentences": ["ped_system_pseudo_rx_naive__g60p0s__err_end_cross__p50_m",
                      "ped_system_pseudo_rx_naive__g60p0s__coverage_radial_2dof__at90",
                      "ped_system_pseudo__g60p0s__err_end__p50_m",
                      "ped_system_pseudo_rx_ci__g60p0s__fc_revision_h2to1_per_s__p50_mps"],
    "simple_table_ped_g60": [f"ped_{a}__g60p0s__err_end__{s}_m" for s in ("p50", "p90")
                             for a in ("coast", "system_cvinc", "system", "system_gyroframe") + SIMPLE_ARMS]
                            + [f"ped_{a}__g60p0s__err_end__n_better_than_system_gyroframe" for a in SIMPLE_ARMS],
    "outage_figure_ped": [f"ped_{a}__g{g}p0s__err_end__p50_m"
                          for a in ("coast", "hold_velocity", "system", "system_cvinc", "system_gyroframe",
                                    "hold_speed_gyro")
                          for g in (10, 30, 60, 120)],
    "car_box_g10": [f"car_{a}__g10p0s__{m}" for a in ("coast", "system", "system_r4", "system_pseudo_rx_ci")
                    for m in ("err_end_along__p50_m", "err_end__p50_m", "err_end__p90_m", "err_peak__p50_m",
                              "jump__p50_m", "coverage_radial_2dof__at90",
                              "coverage_radial_2dof__at90__sigma_ref", "sigma_over_err_at_gap_end__p50")]
                   + ["car__g10p0s__n_turn45", "car_system_pseudo_rx_ci__g10p0s__err_end_along__vs_system__k_records_pay"],
    "car_sweep": [f"car_{a}__g{g:02d}p0s__err_end_along__p50_m" for a in ("coast", "system", "system_pseudo_rx_ci")
                  for g in (5, 10, 20, 30)],
    "route_box_car": [f"car_{a}__g{g}p0s__err_end_cross__p50_m" for a in ("system", "oracle_route") for g in (20, 30)],
    "route_box_ped": [f"ped_{a}__g{g}p0s__err_end_cross__p50_m" for a in ("system", "oracle_route")
                      for g in (60, 120)],
}


def main() -> int:
    if Path(DATA_DIR).resolve() == (HERE.parent / "figures" / "data").resolve() and \
            os.environ.get("NVMT_PROMOTE") != "1":
        raise SystemExit("RW3-R6: write to a SCRATCH data dir (NVMT_DATA_DIR) until promote.")
    out, pops, consts = compute()
    out["span"] = ("09p_system_outage: masked GNSS gaps on the held-out records, ped "
                   "S2_TEST_04/05/06 (ONE subject, S2) at G in {10, 30, 60, 120} s"
                   + ("; car segments at G in {5, 10, 20, 30} s inside cached 60 s segments "
                      "(30 s ceiling)" if any(c != "ped" for c in CORPORA) else "")
                   + ". Dense placement grid per record (§4), each run masks one gap")
    out["definitions"] = json.dumps({"pooling": SO.POOLING,
        "err_end_cross/along": "track-frame components of the gap-end error, frame of the 2 s-smoothed reference course",
        "jump": "|applied correction| at the first accepted fix at or after t1 (TrackResult.fix_dpos_m); jump_2s the summed correction over 2 s. Lower bound on a clean return [N1].",
        "t_recover_curve": "eq:cs-time-to-tier restarted at t1 at each radius in R_GRID_m, right-censored at the recovery window; lower bound on a clean return [N1]",
        "coverage_radial_2dof__at90": "per placement: fraction of gap samples with 2-dof nsq <= chi2_2(0.90); the cell value is the MEAN over placements",
        "kill_d_prime": "relative: no worse calibrated than the system (A3 fix 4)",
        "fc_revision_h2to1": "|m_t(2) - m_{t+1}(1)| of diagnostic (unfused) head forecasts at 1 s anchors; _per_s divides by the 1 s issue interval (RW3-R8). h1to0p5 not emitted: 1 s anchor grid.",
        "omega": "CI weight per applied/offered CI packet",
        "n_turn45": "placements whose reference heading change over the gap is >= 45 deg",
        "increment_frame": "RW3-R11: every system-family arm frames its window increments by the TRACKER'S OWN course at window start (atan2 of the filter velocity at clone opening); below STILL_SPEED_MS 0.15 m/s the last valid course is held (guarded; fraction in __tracker_course_guarded__frac). Twins: *_refcourse = reference-course frame (Ch8's convention, upper bound, uses truth); *_gyroframe = course at gap onset from the filter (last fixes) propagated by the bias-corrected yaw gyro (sign measured on validation), both platforms. RW3-R12: all three framings print side by side; refcourse is never headline.",
        "system_cvinc": "ped: system with the Ch8 constant-velocity window increment (rung 4) instead of the learned one: onset speed from the filter held over the gap, R = 0.3^2 I, frame = the Ch8 window frame (07_case_study.increments_for); reproduces 07's CV sweep to 1e-9 (test)",
        "hold_velocity": "simple arm, no filter: last fix strictly before the gap, its velocity held. Causal. ped only, errata 10",
        "hold_speed_gyro": "simple arm, no filter: last fix strictly before the gap, its speed held, its course turned by the yaw gyro minus the tracker's gyro bias at the last sample before the gap (sign measured on validation, as *_gyroframe). Causal. ped only, errata 10",
        "hold_speed_gyro_trkstart": "hold_speed_gyro started from the tracker's own position and velocity at the last sample before the gap, the start the system arms have",
        "err_end__n_better_than_X": "gaps on which the simple arm's total end error is smaller than arm X's, out of __n_placements",
        "pedfit_*": "60 s gaps on S1_TEST_01/02/03, the walks the learned model was trained (01, 02) or validated (03) on. Not a clean test of the learned arms, never pooled with ped_",
        "gap_stated__rms_m / gap_real__rms_m": "horizontal root mean square over gap samples, averaged over placements: sqrt(mean(P_nn + P_ee)) against sqrt(mean(error^2))",
        "confident_wrong__frac": "per placement: fraction of prior packets that PASSED the gate whose d2 against the reference position at the packet epoch (mapped into the filter frame by the inverse evaluation alignment), under the packet's own horizontal covariance, exceeds chi2_2(0.99) = 9.21; NaN when no packet passed; cell = median over placements",
        "gate_reject__frac (bare)": "MEAN over placements of the per-placement rejected/offered fraction",
        "reacq_gated_count (bare)": "SUM over placements of fixes gated in the recovery window"},
        sort_keys=True)
    out["R_GRID_m"] = R_GRID
    out["tier_thresholds"] = json.dumps({"street": "curve only", "side_of_street": "curve only",
                                         "lane": "curve only", "reason": "no cite-verified geometry standard (§5, §9 D2)"})
    out["deployable_routes_run"] = False
    out["deployable_routes_note"] = "RW3-R10: prior-drive and OSM routes NOT run; oracle_route only, labelled upper bound"
    out["car_can_rung_available"] = bool(any(c != "ped" for c in CORPORA)) and not any(
        json.loads(json.dumps(consts.get(f"{c}_can_missing", []))) for c in CORPORA if c != "ped")
    out["car_ceiling_note"] = "car gaps capped at 30 s by the cached 60 s segments; J7 dropped (RW3-R10)"
    out["jitter_enabled"] = True
    out["calibration_constants"] = json.dumps(consts, sort_keys=True, default=str)
    nested = {}
    for k, v in pops.items():
        c_, t_ = k.split(".")
        nested.setdefault(c_, {})[t_] = v
    out["populations"] = json.dumps(nested, sort_keys=True)
    out["route_source_tokens"] = json.dumps({
        "oracle_route": "scored record's own reference, Douglas-Peucker 2 m ped / 1 m car, "
                        "seeded lateral offset rng([20261113, crc32(label)])",
        "system_route": "not run (RW3-R10)", "system_route_osm": "not run (RW3-R10); no OSM extract"})
    out["roster_sha256"] = SA.roster_hash()
    out["preregistration_sha256"] = _sha(PROTOCOL) if PROTOCOL.exists() else "missing"
    out["print_cells"] = json.dumps(PRINT_CELLS)
    out["arm_denotes"] = json.dumps(SA.ARM_DENOTES_SYS)
    out["leakage_declared"] = json.dumps({"L-a": "oracle geometry is the path travelled",
                                          "L-b": "adherence guaranteed", "L-c": "turns exact"})
    require_span(NAME, out)
    np.savez(Path(DATA_DIR) / f"{NAME}.npz", **out)
    root = HERE.parents[1]
    srcs = [Path(__file__).resolve()] + [HERE / "prediction" / f for f in
            ("system_arms.py", "tracker_sys.py", "route.py", "scoring_outage.py", "increments.py",
             "calibration.py", "dropout.py", "integration.py", "tracker_ext.py", "corpora.py")] + [HERE / "sim/tracker.py"]
    headline = {k: (float(v) if np.ndim(v) == 0 and np.asarray(v).dtype.kind in "fiub" else None)
                for k, v in out.items() if np.ndim(v) == 0 and np.asarray(v).dtype.kind in "fiub"}
    prov = {"figure": NAME, "script": str(Path(__file__).resolve().relative_to(root)),
            "cached_arrays": f"book/figures/data/{NAME}.npz", "span": out["span"],
            "definitions": json.loads(out["definitions"]), "populations": json.loads(out["populations"]),
            "route_source_tokens": json.loads(out["route_source_tokens"]),
            "calibration_constants": json.loads(out["calibration_constants"]),
            "tier_thresholds": json.loads(out["tier_thresholds"]),
            "arm_denotes": SA.ARM_DENOTES_SYS, "print_cells": PRINT_CELLS,
            "preregistration": {"sha256": out["preregistration_sha256"], "file": str(PROTOCOL.relative_to(root))},
            "headline_numbers": headline, "is_a_smoke_arm": FAST,
            "source_sha256": {str(p.relative_to(root)): _sha(p) for p in srcs if p.exists()}}
    prov["emission"] = SC.emission_stamp()
    (Path(DATA_DIR) / f"{NAME}.prov.json").write_text(json.dumps(prov, indent=2, sort_keys=True, default=str) + "\n")
    print(f"wrote {Path(DATA_DIR) / (NAME + '.npz')} ({len(out)} keys)")
    for k in PRINT_CELLS["ladder_table_ped_g60"] + PRINT_CELLS["simple_table_ped_g60"]:
        if k in out:
            print(f"  {k} = {out[k]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
