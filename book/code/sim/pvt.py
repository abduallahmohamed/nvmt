"""Single-epoch pseudorange position solve, written to be WATCHED rather than used
blind (`sec:gnss-signal`, `eq:pseudorange`; the worked example that replaces Ch5's
four-spheres picture).

`gnss_conditioning.solve_position` is the book's working solver and it only returns
the answer. This module exposes the same Gauss-Newton iteration with its history,
plus the closed-form Bancroft solution that shows the pseudorange equations have TWO
roots. There is deliberately no second geometry matrix: both functions call
`gnss_conditioning._geometry_matrix`, and a test pins that `gauss_newton_trace`
lands on the same answer as `solve_position` (one evaluator per metric path).

Conventions: Earth-centered Earth-fixed (ECEF) metres; the fourth unknown is the
receiver clock bias expressed as a RANGE, b = c*dt in metres (CH9-R6(iv) clock states
in metres); geometry-matrix rows are [-unit line of sight receiver->satellite, 1].
"""
from dataclasses import dataclass

import numpy as np

from .gnss_conditioning import _geometry_matrix
from .tracker import WGS84_A, _ecef_to_ned_rotation, ecef_to_geodetic, geodetic_to_ecef

__all__ = ["satellites_from_sky", "sky_from_ecef", "pseudoranges", "gauss_newton_trace",
           "bancroft", "GNTrace"]


def satellites_from_sky(lat_deg, lon_deg, h_m, el_deg, az_deg, orbit_radius_m):
    """ECEF satellite positions seen from a receiver at (lat, lon, h) at the given
    elevations/azimuths, each placed ON a sphere of radius `orbit_radius_m` about the
    Earth centre (so every satellite has the same orbital radius, as GPS does to first
    order). Returns (sat_ecef (n,3), receiver_ecef (3,))."""
    p = geodetic_to_ecef(lat_deg, lon_deg, h_m)
    C_en = _ecef_to_ned_rotation(lat_deg, lon_deg)           # ECEF -> NED
    el = np.radians(np.asarray(el_deg, float)); az = np.radians(np.asarray(az_deg, float))
    u_ned = np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), -np.sin(el)], axis=1)
    u_e = u_ned @ C_en                                         # rows: C_en.T @ u_ned
    # |p + r u| = R  ->  r^2 + 2 r (u.p) + |p|^2 - R^2 = 0, take the positive root
    up = u_e @ p
    r = -up + np.sqrt(up ** 2 - (p @ p - orbit_radius_m ** 2))
    return p + r[:, None] * u_e, p


def sky_from_ecef(sat_ecef, p_ecef):
    """(elevation_deg, azimuth_deg) of each satellite seen from `p_ecef`. The
    independent check that `satellites_from_sky` placed what it claimed."""
    lat, lon, _ = ecef_to_geodetic(np.asarray(p_ecef, float))
    los = np.asarray(sat_ecef, float) - p_ecef
    u = los / np.linalg.norm(los, axis=1, keepdims=True)
    ned = u @ _ecef_to_ned_rotation(float(lat), float(lon)).T
    el = np.degrees(np.arcsin(-ned[:, 2]))
    az = np.degrees(np.arctan2(ned[:, 1], ned[:, 0])) % 360.0
    return el, az


def pseudoranges(sat_ecef, p_ecef, cdt_m, noise_sigma_m=0.0, seed=0):
    """rho_k = |s_k - p| + c*dt (+ white noise when `noise_sigma_m` > 0)."""
    rho = np.linalg.norm(np.asarray(sat_ecef) - p_ecef, axis=1) + cdt_m
    if noise_sigma_m > 0:
        rho = rho + np.random.default_rng(seed).normal(0.0, noise_sigma_m, len(rho))
    return rho


@dataclass
class GNTrace:
    x: np.ndarray            # (4,) final [p_ecef, c*dt]
    iterates: np.ndarray     # (n_iter+1, 4) x_0 .. x_n (row 0 is the start)
    resid_norm_m: np.ndarray # (n_iter+1,) |rho - h(x_k)| at each iterate, row 0 at x_0
    step_norm_m: np.ndarray  # (n_iter,) |dx| of each update
    G: np.ndarray            # (n,4) geometry matrix at the final iterate
    converged: bool


def gauss_newton_trace(sat_ecef, rho, x0, tol_m=1e-4, max_iter=20):
    """Unweighted Gauss-Newton on x = [p (3), b = c*dt] with the full history.
    The update is the SAME normal-equations step `solve_position` takes
    (`solve(G^T G, G^T r)`), so on four satellites it is the exact Newton step."""
    sat = np.asarray(sat_ecef, float); rho = np.asarray(rho, float)
    x = np.asarray(x0, float).copy()
    its = [x.copy()]; res = []; steps = []
    converged = False
    for _ in range(max_iter):
        G, rng = _geometry_matrix(sat, x[:3])
        r = rho - (rng + x[3])
        res.append(float(np.linalg.norm(r)))
        dx = np.linalg.solve(G.T @ G, G.T @ r)
        x = x + dx
        its.append(x.copy()); steps.append(float(np.linalg.norm(dx)))
        if np.linalg.norm(dx[:3]) < tol_m:
            converged = True
            break
    G, rng = _geometry_matrix(sat, x[:3])
    res.append(float(np.linalg.norm(rho - (rng + x[3]))))
    return GNTrace(x=x, iterates=np.array(its), resid_norm_m=np.array(res),
                   step_norm_m=np.array(steps), G=G, converged=converged)


def _lorentz(a, b):
    return a[..., 0] * b[..., 0] + a[..., 1] * b[..., 1] + a[..., 2] * b[..., 2] - a[..., 3] * b[..., 3]


def bancroft(sat_ecef, rho):
    """Closed-form solution of the pseudorange equations (Bancroft 1985). Squaring
    |s_k - p| = rho_k - b gives a system linear in y = [p, b] plus the single
    quadratic term <y,y> (Lorentz inner product), so there are exactly TWO
    candidate solutions. Returns a list of two dicts, each with `x` (4,),
    `radius_m`, `range_sign_ok` (rho_k - b >= 0 for every k, i.e. the squared
    equation's root is a root of the ORIGINAL one), and `resid_norm_m` of the
    original, unsquared equations. Four satellites: exact; more: least squares."""
    sat = np.asarray(sat_ecef, float); rho = np.asarray(rho, float)
    A = np.hstack([sat, rho[:, None]])                  # rows a_k = [s_k, rho_k]
    alpha = 0.5 * _lorentz(A, A)
    Bp = np.linalg.pinv(A)
    M = np.diag([1.0, 1.0, 1.0, -1.0])
    u = Bp @ alpha; v = Bp @ np.ones(len(rho))
    a2 = _lorentz(v, v); a1 = 2.0 * (_lorentz(u, v) - 1.0); a0 = _lorentz(u, u)
    out = []
    for lam in np.roots([a2, a1, a0]):
        if abs(np.imag(lam)) > 1e-9 * max(1.0, abs(lam)):
            continue
        y = M @ (u + np.real(lam) * v)
        rng = np.linalg.norm(sat - y[:3], axis=1)
        out.append(dict(x=y, radius_m=float(np.linalg.norm(y[:3])),
                        range_sign_ok=bool(np.all(rho - y[3] >= 0.0)),
                        resid_norm_m=float(np.linalg.norm(rho - (rng + y[3])))))
    return out
