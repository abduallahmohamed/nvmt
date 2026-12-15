"""End-user outage metrics for `09p_system_outage` (protocol §5, §6.2, A2 §11.3; §13 item 8).

Every function takes plain arrays (no filter object, no cache) so each metric has ONE
evaluator and a unit test on hand-built inputs. Pooling is part of every definition:
`POOLING` is copied into each sidecar family's `definitions` entry (J1-judge).

Implemented: err_end{,_along,_cross}, err_peak, jump, jump_2s, t_recover per tier
(eq:cs-time-to-tier restarted at t1, right-censored), tier_hold / tier_end / the
continuous tier_hold_curve, confident_wrong, the chi2(0.999) counterfactual gate,
record-bootstrap paired intervals (seed 20261113, B = 5000), the two-sided sign test,
the strata, the sign-agreement verdict (rule a) and the non-overlap sign test (rule b),
and jitter (behind `JITTER = False`; keys absent, not NaN, when off).

Signed (A3 §14): the relative two-sided calibration rule (d') [K4] and the car coverage
twin with per-axis sigma_ref^2 added [K5].
"""
from __future__ import annotations

from math import comb
from typing import Callable, Dict, Optional, Sequence

import numpy as np

JITTER = False      # §11.3 default; the emitter turns it ON (RW3-K6/R8 authorised)
BOOT_SEED = 20261113
BOOT_B = 5000
CHI2_2_095 = 5.991464547107979                  # r95 of a 2-D Gaussian
CHI2_2_099 = 9.210340371976182                  # confident_wrong threshold (§6.2)
CHI2_2_0999 = 13.815510557964274                # counterfactual gate (§6.2)
TIER_CURVE_R_M = np.geomspace(0.5, 500.0, 61)   # §5: log grid 0.5-500 m
TURN_DEG, STRAIGHT_DEG = 45.0, 15.0             # §4 strata

POOLING = {
    "per_placement": "one scalar per placement; median (or P90/max/mean) over "
                     "placements, placements pooled across records. A record "
                     "contributes as many placements as it has; per-record medians "
                     "are published as well.",
    "legacy_dropout_pos_err": "pooled PER SAMPLE on the reference time base over every "
                              "gap window (09p_case_study semantics).",
    "sign_verdict": "by record (3 ped / 6 car).",
    "jitter": "all revisions within all gaps pooled across placements, plus the "
              "per-placement P90 whose median is the headline.",
}


# --------------------------------------------------------------------------
# geometry
# --------------------------------------------------------------------------

def reference_heading_rad(truth_t_s, truth_xy_m, *, smooth_s: float = 2.0) -> np.ndarray:
    """Course of the reference after a centred boxcar of `smooth_s` on position."""
    t = np.asarray(truth_t_s, float)
    xy = np.asarray(truth_xy_m, float)[:, :2]
    dt = float(np.median(np.diff(t)))
    n = max(1, int(round(smooth_s / dt)))
    if n > 1:
        k = np.ones(n) / n
        xs = np.convolve(xy[:, 0], k, mode="same")
        ys = np.convolve(xy[:, 1], k, mode="same")
    else:
        xs, ys = xy[:, 0], xy[:, 1]
    return np.arctan2(np.gradient(ys, t), np.gradient(xs, t))


def err_components(est_xy, ref_xy, heading_rad) -> dict:
    """Total, along- and cross-track error (absolute) in the reference's track frame."""
    e = np.asarray(est_xy, float) - np.asarray(ref_xy, float)
    u = np.array([np.cos(heading_rad), np.sin(heading_rad)])
    along = float(e @ u)
    cross = float(e @ np.array([-u[1], u[0]]))
    return {"err_end": float(np.hypot(e[0], e[1])), "err_end_along": abs(along),
            "err_end_cross": abs(cross)}


def heading_change_deg(heading_rad, t_s, t0: float, t1: float) -> float:
    """|psi(t1) - psi(t0)| wrapped to [0, 180] (the §4 stratum variable)."""
    t = np.asarray(t_s, float)
    i0, i1 = int(np.argmin(np.abs(t - t0))), int(np.argmin(np.abs(t - t1)))
    d = np.angle(np.exp(1j * (heading_rad[i1] - heading_rad[i0])))
    return float(abs(np.degrees(d)))


def stratum(dpsi_deg: float, corpus: str) -> Optional[str]:
    if dpsi_deg >= TURN_DEG:
        return "turn"
    if dpsi_deg <= STRAIGHT_DEG:
        return "straight"
    return "curve" if corpus in ("car", "carshift") else None


# --------------------------------------------------------------------------
# per-placement scalars
# --------------------------------------------------------------------------

def err_peak(err_gap_m) -> float:
    e = np.asarray(err_gap_m, float)
    return float(np.max(e)) if e.size else float("nan")


def jump(fix_t, fix_rejected, fix_dpos_m, t1: float, *, window_s: float = 2.0) -> dict:
    """Displayed jump at reacquisition: |posterior - prior| horizontal at the FIRST
    ACCEPTED fix at or after t1 (`TrackResult.fix_dpos_m`, the applied correction),
    and `jump_2s`, the norm of the summed corrections over the first `window_s`."""
    ft = np.asarray(fix_t, float)
    ok = ~np.asarray(fix_rejected, bool)
    d = np.asarray(fix_dpos_m, float).reshape(-1, 3)[:, :2]
    idx = np.flatnonzero((ft >= t1) & ok)
    if not idx.size:
        return {"jump": float("nan"), "jump_2s": float("nan"), "t_first_fix_s": float("nan")}
    i0 = idx[0]
    sel = idx[ft[idx] <= ft[i0] + window_s]
    return {"jump": float(np.linalg.norm(d[i0])),
            "jump_2s": float(np.linalg.norm(d[sel].sum(axis=0))),
            "t_first_fix_s": float(ft[i0] - t1)}


def r95_m(var_n, var_e) -> np.ndarray:
    """A conservative 95 % horizontal radius from the diagonal: sqrt(chi2_2(.95) *
    max(var_n, var_e)). `P_diag` carries no N-E cross term, so this bounds the
    ellipse's major axis only when that term is small; stated in `definitions`."""
    return np.sqrt(CHI2_2_095 * np.maximum(np.asarray(var_n, float),
                                           np.asarray(var_e, float)))


def t_recover(t_s, err_m, r95, t1: float, window_s: float, r_tier: float) -> dict:
    """eq:cs-time-to-tier restarted at t1: the first t >= t1 after which err <= r AND
    r95 <= r for EVERY remaining epoch of [t1, t1 + window]. Right-censored at the
    window end (`censored` True, value = window_s)."""
    t = np.asarray(t_s, float)
    sel = (t >= t1) & (t <= t1 + window_s)
    if not sel.any():
        return {"t_recover_s": float("nan"), "censored": True}
    ok = (np.asarray(err_m, float)[sel] <= r_tier) & (np.asarray(r95, float)[sel] <= r_tier)
    ts = t[sel]
    # suffix-all: good from index i to the end
    tail_ok = np.flip(np.cumprod(np.flip(ok).astype(int))).astype(bool)
    idx = np.flatnonzero(tail_ok)
    if not idx.size:
        return {"t_recover_s": float(window_s), "censored": True}
    return {"t_recover_s": float(ts[idx[0]] - t1), "censored": False}


def tier_hold(err_gap_m, r_tier: float) -> bool:
    e = np.asarray(err_gap_m, float)
    return bool(e.size and np.all(e <= r_tier))


def tier_hold_curve(peaks_m: Sequence[float], r_grid=TIER_CURVE_R_M) -> np.ndarray:
    """Fraction of placements whose error stays <= r over the WHOLE gap, for each r
    (holding over the gap is err_peak <= r)."""
    p = np.asarray(peaks_m, float)
    return np.array([float(np.mean(p <= r)) for r in np.asarray(r_grid, float)])


def confident_wrong_frac(packet_mean_xy, packet_cov_xy, ref_xy_at_packet,
                         thresh: float = CHI2_2_099) -> float:
    """Applied prior packets whose d2 against the EVENTUAL reference position, under
    the packet's own covariance, exceeds chi2_2(0.99)."""
    m = np.asarray(packet_mean_xy, float).reshape(-1, 2)
    if not m.size:
        return float("nan")
    S = np.asarray(packet_cov_xy, float).reshape(-1, 2, 2)
    r = np.asarray(ref_xy_at_packet, float).reshape(-1, 2) - m
    d2 = np.einsum("ni,nij,nj->n", r, np.linalg.inv(S), r)
    return float(np.mean(d2 > thresh))


def gate_reject_counterfactual_frac(prior_d2, chi2: float = CHI2_2_0999) -> float:
    d = np.asarray(prior_d2, float)
    return float(np.mean(d > chi2)) if d.size else float("nan")


# --------------------------------------------------------------------------
# pooling, intervals, verdicts
# --------------------------------------------------------------------------

def summary(values) -> dict:
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if not v.size:
        return {"p50": float("nan"), "p90": float("nan"), "max": float("nan"),
                "mean": float("nan"), "n": 0}
    return {"p50": float(np.percentile(v, 50)), "p90": float(np.percentile(v, 90)),
            "max": float(v.max()), "mean": float(v.mean()), "n": int(v.size)}


def record_bootstrap_ci(diffs_by_record: Dict[str, Sequence[float]], *,
                        stat: Callable = np.median, B: int = BOOT_B,
                        seed: int = BOOT_SEED, level: float = 0.95) -> dict:
    """Resample RECORDS with replacement, pool their placements, recompute `stat`.
    Never a sample bootstrap and never a placement bootstrap (§5). `units` is the
    record label list (§6.4 test 6)."""
    labels = list(diffs_by_record)
    arrs = [np.asarray(diffs_by_record[k], float) for k in labels]
    rng = np.random.default_rng(seed)
    n = len(labels)
    vals = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, n, n)
        vals[b] = stat(np.concatenate([arrs[i] for i in pick]))
    a = (1.0 - level) / 2.0
    return {"lo": float(np.quantile(vals, a)), "hi": float(np.quantile(vals, 1 - a)),
            "point": float(stat(np.concatenate(arrs))), "units": labels,
            "B": int(B), "seed": int(seed),
            "n_distinct_multisets": int(comb(2 * n - 1, n))}


def sign_test_two_sided(diffs) -> dict:
    """Exact two-sided binomial sign test on paired differences (zeros dropped)."""
    d = np.asarray(diffs, float)
    d = d[np.isfinite(d) & (d != 0.0)]
    n = int(d.size)
    if n == 0:
        return {"p": float("nan"), "n": 0, "n_neg": 0}
    k = int(min((d < 0).sum(), (d > 0).sum()))
    p = min(1.0, 2.0 * sum(comb(n, j) for j in range(0, k + 1)) * 0.5 ** n)
    return {"p": float(p), "n": n, "n_neg": int((d < 0).sum())}


def sign_agreement(per_record_median_diff: Dict[str, float]) -> dict:
    """Rule (a): every record agrees in sign. Printed as "k of N records"."""
    v = {k: float(x) for k, x in per_record_median_diff.items()}
    neg = sum(x < 0 for x in v.values())
    pos = sum(x > 0 for x in v.values())
    n = len(v)
    return {"k_pays": int(neg), "n_records": n, "all_agree": bool(neg == n or pos == n),
            "direction": "pays" if neg == n else ("costs" if pos == n else "mixed")}


def kill_rule_d_prime(*, coverage: float, coverage_system: float,
                      sigma_over_err_p50: float, sigma_over_err_p50_system: float,
                      reacq_gated: float, reacq_gated_system: float) -> dict:
    """K4, signed; prints as "no worse calibrated than the system" (A3 fix 4). RELATIVE:
    an arm passes only if it moves no further from calibration than `system` in
    EITHER direction (coverage within +0.03 of the system's distance from 0.90,
    |log sigma/err| within log 1.25 of the system's) and gates the truth on return no
    more often."""
    c_ok = abs(coverage - 0.90) <= abs(coverage_system - 0.90) + 0.03
    s_ok = (abs(np.log(sigma_over_err_p50))
            <= abs(np.log(sigma_over_err_p50_system)) + np.log(1.25))
    g_ok = reacq_gated <= reacq_gated_system
    return {"pass": bool(c_ok and s_ok and g_ok), "coverage_ok": bool(c_ok),
            "sigma_over_err_ok": bool(s_ok), "reacq_ok": bool(g_ok)}


def coverage_with_sigma_ref(err_xy, var_n, var_e, sigma_ref_per_axis_m: float,
                            *, chi2_90: float = 4.605170185988092) -> float:
    """K5 (A3 fix 5): radial 2-dof coverage at 90 % with sigma_ref^2 I_2 added to the
    horizontal covariance (diagonal, per axis)."""
    e = np.asarray(err_xy, float).reshape(-1, 2)
    s2 = float(sigma_ref_per_axis_m) ** 2
    nsq = (e[:, 0] ** 2 / (np.asarray(var_n, float) + s2)
           + e[:, 1] ** 2 / (np.asarray(var_e, float) + s2))
    return float(np.mean(nsq <= chi2_90)) if nsq.size else float("nan")


# --------------------------------------------------------------------------
# jitter (K6 defines it; off by default)
# --------------------------------------------------------------------------

def fc_revision_m(t_issue_s, horizon_s, abs_pred_xy, *, h_from: float, h_to: float,
                  dt_s: float, tol_s: float = 0.05) -> np.ndarray:
    """|m_t(h_from) - m_t'(h_to)| for every issue t whose partner t' is the issue
    nearest t + dt_s (within `tol_s`; real window anchors are ~1 s apart, not exactly).
    Both forecast the same target t + h_from = t' + h_to up to the anchor jitter."""
    if abs(h_from - (dt_s + h_to)) > 1e-9:
        raise ValueError("the two forecasts must share a target time")
    t = np.asarray(t_issue_s, float)
    h = np.asarray(horizon_s, float)
    m = np.asarray(abs_pred_xy, float).reshape(-1, 2)
    ia = np.flatnonzero(np.abs(h - h_from) < 1e-9)
    ib = np.flatnonzero(np.abs(h - h_to) < 1e-9)
    if not ia.size or not ib.size:
        return np.zeros(0)
    out = []
    for i in ia:
        j = ib[int(np.argmin(np.abs(t[ib] - (t[i] + dt_s))))]
        if abs(t[j] - (t[i] + dt_s)) <= tol_s:
            out.append(np.linalg.norm(m[i] - m[j]))
    return np.asarray(out, float)


def disp_step_m(prior_xy, post_xy) -> np.ndarray:
    """|posterior - prior| displayed position at each APPLIED packet."""
    return np.linalg.norm(np.asarray(post_xy, float).reshape(-1, 2)
                          - np.asarray(prior_xy, float).reshape(-1, 2), axis=1)


def jitter_keys(prefix: str, revisions_h2to1, disp_steps, *, issue_interval_s: float = 1.0,
                enabled: Optional[bool] = None) -> dict:
    """The §11.3 / RW3-R8 jitter keys, or {} when the flag is off (absent, not NaN).

    `fc_revision_h2to1` in metres per revision AND `fc_revision_h2to1_per_s` in metres
    per second (revision for the same target time divided by the issue interval of the
    diagnostic forecasts, 1 s). `fc_revision_h1to0p5` is NOT emitted: it needs forecasts
    issued 0.5 s apart and the head answers only its 1 s window-anchor grid."""
    if not (JITTER if enabled is None else enabled):
        return {}
    out = {}
    r = np.asarray(revisions_h2to1, float)
    for name, v, unit in (("fc_revision_h2to1", r, "m"),
                          ("fc_revision_h2to1_per_s", r / float(issue_interval_s), "mps"),
                          ("disp_step", disp_steps, "m")):
        sm = summary(v)
        for st in ("p50", "p90", "max", "mean"):
            out[f"{prefix}__{name}__{st}_{unit}"] = sm[st]
    out[f"{prefix}__fc_revision_h2to1__n"] = int(r.size)
    out[f"{prefix}__disp_step__n"] = int(np.asarray(disp_steps).size)
    return out


__all__ = ["BOOT_B", "BOOT_SEED", "CHI2_2_095", "CHI2_2_099", "CHI2_2_0999", "JITTER",
           "POOLING", "TIER_CURVE_R_M", "confident_wrong_frac", "coverage_with_sigma_ref",
           "disp_step_m", "err_components", "err_peak", "fc_revision_m",
           "gate_reject_counterfactual_frac", "heading_change_deg", "jitter_keys",
           "jump", "kill_rule_d_prime", "r95_m", "record_bootstrap_ci",
           "reference_heading_rad", "sign_agreement", "sign_test_two_sided", "stratum",
           "summary", "t_recover", "tier_hold", "tier_hold_curve"]
