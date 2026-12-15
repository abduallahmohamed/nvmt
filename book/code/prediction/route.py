"""Route geometry for `oracle_route` (protocol §3.1, A2 [K2]/[K3], A3 fix 2/3; RW3-R10).

Deployable routes (prior-drive, OSM) were NOT run (RW3-R10: they reach about 2 of 6 car
segments). Only the ORACLE route ships, on both platforms, labelled an UPPER BOUND:

    polyline   the scored record's own reference, Douglas-Peucker at 2 m (ped) / 1 m (car)
    offset     ONE seeded rigid lateral offset per record, d ~ N(0, sigma_cross_val^2),
               rng = np.random.default_rng([20261113, zlib.crc32(label)])
    packet     scalar cross-track, z = n^T (p_foot + d n), R = sigma_w^2, consider bias
               sigma_b = sigma_cross_val (Schmidt, never estimated)
    leakage    (L-a) geometry is the path travelled, not a centreline; (L-b) adherence is
               guaranteed; (L-c) turn locations are exact. NOT leaked: timing, speed,
               along-track progress, fixes after t0.

sigma_cross_val and sigma_w are measured on the VALIDATION records' references against
their own DP polylines: sigma_cross_val = RMS of the signed lateral residual, sigma_w =
the RMS after removing each traversal's mean offset (K3).
"""
from __future__ import annotations

import zlib

import numpy as np

DP_TOL_M = {"ped": 2.0, "car": 1.0, "carshift": 1.0}
SEED = 20261113
MAX_SEG_ANGLE_DEG = 60.0          # §3.1 segment direction vs filter velocity
ELIG_DIST_M, ELIG_ANGLE_DEG = 15.0, 30.0
PACKET_DT_S = 1.0                 # 1 Hz during the gap


def dp_simplify(xy: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker, iterative. Returns the kept vertices."""
    xy = np.asarray(xy, float)
    n = len(xy)
    keep = np.zeros(n, bool); keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        seg = xy[b] - xy[a]
        L = np.hypot(*seg)
        rel = xy[a + 1:b] - xy[a]
        d = (np.abs(seg[0] * rel[:, 1] - seg[1] * rel[:, 0]) / L if L > 0
             else np.hypot(rel[:, 0], rel[:, 1]))
        k = int(np.argmax(d))
        if d[k] > tol:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    return xy[keep]


def _project(poly, p):
    """For every segment: foot point, signed lateral offset (left of travel positive),
    distance and unit direction."""
    a, b = poly[:-1], poly[1:]
    d = b - a
    L2 = np.maximum((d ** 2).sum(1), 1e-12)
    s = np.clip(((p - a) * d).sum(1) / L2, 0.0, 1.0)
    foot = a + s[:, None] * d
    u = d / np.sqrt(L2)[:, None]
    nrm = np.c_[-u[:, 1], u[:, 0]]
    r = p - foot
    return foot, (r * nrm).sum(1), np.hypot(r[:, 0], r[:, 1]), u, nrm


def foot_and_normal(poly, p_xy, v_xy=None, *, max_angle_deg=MAX_SEG_ANGLE_DEG):
    """Nearest segment whose direction is within `max_angle_deg` of the velocity
    (any segment when the speed is below 0.3 m/s). Returns (foot, normal, dist) or
    None when no segment qualifies."""
    p = np.asarray(p_xy, float)[:2]
    foot, _, dist, u, nrm = _project(np.asarray(poly, float), p)
    ok = np.ones(len(dist), bool)
    if v_xy is not None and np.hypot(*np.asarray(v_xy, float)[:2]) >= 0.3:
        vh = np.asarray(v_xy, float)[:2] / np.hypot(*np.asarray(v_xy, float)[:2])
        ok = (u @ vh) >= np.cos(np.radians(max_angle_deg))
    if not ok.any():
        return None
    k = int(np.flatnonzero(ok)[np.argmin(dist[ok])])
    return foot[k], nrm[k], float(dist[k])


def lateral_residuals(points_xy, poly) -> np.ndarray:
    """Signed lateral residual of each point to its nearest segment."""
    out = np.empty(len(points_xy))
    for i, p in enumerate(np.asarray(points_xy, float)):
        _, lat, dist, _, _ = _project(poly, p)
        out[i] = lat[int(np.argmin(dist))]
    return out


def sigma_val(corpus: str, val_records) -> dict:
    """sigma_cross_val and sigma_w on the VALIDATION references (K3). The callers pass
    records already cleared by `calibration.assert_calibration_records`."""
    from . import calibration as CAL
    CAL.assert_calibration_records("car" if corpus == "carshift" else corpus,
                                   [r.label for r in val_records])
    res, demeaned = [], []
    for rec in val_records:
        xy = np.asarray(rec.truth_pos_m, float)[:, :2]
        poly = dp_simplify(xy, DP_TOL_M[corpus])
        r = lateral_residuals(xy, poly)
        res.append(r); demeaned.append(r - r.mean())
    r = np.concatenate(res); w = np.concatenate(demeaned)
    return {"sigma_cross_val_m": float(np.sqrt(np.mean(r ** 2))),
            "sigma_w_val_m": float(np.sqrt(np.mean(w ** 2))),
            "n_points": int(r.size), "records": [x.label for x in val_records],
            "dp_tol_m": DP_TOL_M[corpus]}


def oracle_polyline_ned(record, align, corpus: str) -> np.ndarray:
    """The record's reference, DP-simplified IN THE REFERENCE FRAME, mapped into the
    filter's NED frame by inverting the evaluation alignment (ORACLE: declared)."""
    poly_ref = dp_simplify(np.asarray(record.truth_pos_m, float)[:, :2], DP_TOL_M[corpus])
    A = np.asarray(align.A, float)            # ref = [est, 1] @ A
    M, tr = A[:2], A[2]
    return (poly_ref - tr) @ np.linalg.inv(M)


def oracle_offset_m(label: str, sigma_cross_val_m: float) -> float:
    rng = np.random.default_rng([SEED, zlib.crc32(str(label).encode())])
    return float(rng.normal(0.0, sigma_cross_val_m))


def eligible(poly, p0_xy, v0_xy) -> bool:
    """Pre-onset filter state ONLY: within 15 m of the polyline AND heading within
    30 deg of the route (§3.1)."""
    r = foot_and_normal(poly, p0_xy, v0_xy, max_angle_deg=ELIG_ANGLE_DEG)
    return r is not None and r[2] <= ELIG_DIST_M


class OracleRouteHook:
    """At 1 Hz through the gap, one scalar cross-track `RoutePacket` at the filter's own
    predicted position projected onto the polyline (+ the seeded offset)."""

    def __init__(self, *, poly_ned, offset_m, t_onset_s, t_end_s, sigma_w, sigma_b,
                 gate_chi2, dt_s=PACKET_DT_S):
        self.poly = np.asarray(poly_ned, float)
        self.offset = float(offset_m)
        self.times = list(np.arange(float(t_onset_s) + dt_s, float(t_end_s) - 1e-9, dt_s))
        self.sigma_w, self.sigma_b, self.gate = float(sigma_w), float(sigma_b), gate_chi2
        self.offered, self.off_route = [], 0

    def __call__(self, view):
        from .tracker_sys import RoutePacket
        if not self.times or view.t < self.times[0]:
            return ()
        self.times.pop(0)
        r = foot_and_normal(self.poly, view.pos[:2], view.vel[:2])
        if r is None:
            self.off_route += 1
            return ()
        foot, nrm, _ = r
        pk = RoutePacket(t=float(view.t), p_foot=foot + self.offset * nrm, normal=nrm,
                         sigma_w=self.sigma_w, sigma_b=self.sigma_b, gate_chi2=self.gate)
        self.offered.append(pk)
        return (pk,)


__all__ = ["DP_TOL_M", "OracleRouteHook", "dp_simplify", "eligible", "foot_and_normal",
           "lateral_residuals", "oracle_offset_m", "oracle_polyline_ned", "sigma_val"]
