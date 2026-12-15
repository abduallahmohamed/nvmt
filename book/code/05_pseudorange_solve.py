#!/usr/bin/env python3
"""Ch5 worked example: solving the pseudorange equations by hand (sec:gnss-signal,
eq:pseudorange). Replaces the four-spheres picture with numbers a reader can watch.
Produces book/figures/data/05_pseudorange_solve.npz + .prov.json.

WHAT IT DOES
  1. Places a receiver at an arbitrary mid-latitude WGS-84 point and four satellites
     on a sphere of GPS orbital radius (26 559.8 km, ~20 200 km altitude) at chosen
     elevations 21-68 deg and azimuths spread round the sky.
  2. Builds noiseless pseudoranges rho_k = |s_k - p| + c*dt with c*dt = 300 m.
  3. Solves for [p, c*dt] by Gauss-Newton (sim.pvt.gauss_newton_trace, which calls the
     SAME geometry matrix as the book's working solver) from the Earth's centre, and
     again from a start 1000 km wrong, logging residual norm and position error per
     update.
  4. Shows the second root. Squaring |s_k - p| = rho_k - c*dt makes the system solvable
     in closed form (Bancroft), and the closed form has TWO roots. For this geometry
     the second is NOT a solution of the original equations: it needs rho_k - c*dt < 0,
     a negative distance, and it sits 10 204 km from the Earth's centre. Both are
     published as the rejection reason.
  5. Asks how often a GENUINE second root exists (both roots satisfy the unsquared
     equations exactly, so a residual cannot choose) over a seeded population of
     random four-satellite skies, and publishes where those roots lie.

DISCLOSED SYNTHETIC. No real ephemeris is read; the geometry is chosen, not observed.
The optional `--noise-sigma-m S` switch adds white ranging noise for exploration; it
PRINTS only and never writes the cache, so the cached example stays noiseless.
There is ONE arm: the example is a single epoch and runs in well under a second, so
NVMT_FAST has no effect and the cache is unsuffixed by design.

Run:  python3 book/code/05_pseudorange_solve.py  [--noise-sigma-m 1.0]
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, pvt                                     # noqa: E402
from sim.gnss_constellation import GPS_SEMI_MAJOR_M            # noqa: E402
from sim.gnss_conditioning import solve_position               # noqa: E402

FIGDATA = Path(os.environ.get("NVMT_DATA_DIR") or HERE.parent / "figures" / "data")
NAME = "05_pseudorange_solve"
SEED = 20260922
RX_LAT_DEG, RX_LON_DEG, RX_H_M = 47.2184, -1.5536, 40.0        # arbitrary, not a surveyed site
SAT_EL_DEG = np.array([68.0, 41.0, 27.0, 21.0])
SAT_AZ_DEG = np.array([35.0, 148.0, 262.0, 318.0])
TRUE_CDT_M = 300.0                                             # c*dt, ~1.0 microsecond
WRONG_GUESS_M = 1.0e6                                          # second start: 1000 km East-ish (ECEF +x)
TOL_M = 1e-4                                                   # stop when |dp| < 0.1 mm
POP_N, POP_EL_RANGE = 2000, (15.0, 85.0)                       # second-root population sweep


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _trace_arrays(tr, p_true, prefix):
    """Per-UPDATE arrays (index k = after update k+1) plus the start as scalars."""
    err = np.linalg.norm(tr.iterates[:, :3] - p_true, axis=1)
    return {
        f"{prefix}resid_norm_m": tr.resid_norm_m[1:], f"{prefix}pos_err_m": err[1:],
        f"{prefix}cdt_m": tr.iterates[1:, 3], f"{prefix}p_ecef": tr.iterates[1:, :3],
        f"{prefix}step_norm_m": tr.step_norm_m,
    }, float(tr.resid_norm_m[0]), float(err[0])


def second_root_population(seed=SEED, n=POP_N):
    """Fraction of random 4-satellite skies whose second Bancroft root ALSO satisfies the
    unsquared equations, and the most Earth-like such geometry."""
    rng = np.random.default_rng(seed)
    radii, cdts, best = [], [], None
    for _ in range(n):
        el = rng.uniform(*POP_EL_RANGE, 4); az = rng.uniform(0.0, 360.0, 4)
        s, p = pvt.satellites_from_sky(RX_LAT_DEG, RX_LON_DEG, RX_H_M, el, az, GPS_SEMI_MAJOR_M)
        sols = pvt.bancroft(s, pvt.pseudoranges(s, p, TRUE_CDT_M))
        other = [q for q in sols if np.linalg.norm(q["x"][:3] - p) > 1.0]
        if other and other[0]["range_sign_ok"]:
            q = other[0]; radii.append(q["radius_m"]); cdts.append(q["x"][3])
            if best is None or q["radius_m"] < best[2]["radius_m"]:
                best = (el, az, q)
    return np.array(radii), np.array(cdts), best


def compute():
    sat, p_true = pvt.satellites_from_sky(RX_LAT_DEG, RX_LON_DEG, RX_H_M,
                                          SAT_EL_DEG, SAT_AZ_DEG, GPS_SEMI_MAJOR_M)
    el_chk, az_chk = pvt.sky_from_ecef(sat, p_true)
    assert np.allclose(el_chk, SAT_EL_DEG, atol=1e-9) and np.allclose(az_chk, SAT_AZ_DEG, atol=1e-9)
    rho = pvt.pseudoranges(sat, p_true, TRUE_CDT_M)

    x0 = np.zeros(4)                                           # Earth centre, zero clock
    tr = pvt.gauss_newton_trace(sat, rho, x0, tol_m=TOL_M)
    assert tr.converged
    # one evaluator: the book's working solver lands on the same answer
    p_ws, b_ws, _ = solve_position(sat, rho, p0=np.zeros(3), iters=20)
    assert np.linalg.norm(p_ws - tr.x[:3]) < 1e-6 and abs(b_ws - tr.x[3]) < 1e-6

    x0_w = np.r_[p_true + np.array([WRONG_GUESS_M, 0.0, 0.0]), 0.0]
    tr_w = pvt.gauss_newton_trace(sat, rho, x0_w, tol_m=TOL_M)
    assert tr_w.converged

    # a start on the far side of the constellation (beyond the satellites, opposite the
    # receiver) does NOT find another root: Gauss-Newton runs away
    x0_far = np.r_[-p_true / np.linalg.norm(p_true) * 4.0e7, 0.0]
    tr_far = pvt.gauss_newton_trace(sat, rho, x0_far, tol_m=TOL_M, max_iter=50)

    sols = pvt.bancroft(sat, rho)
    true_sol = min(sols, key=lambda q: np.linalg.norm(q["x"][:3] - p_true))
    second = max(sols, key=lambda q: np.linalg.norm(q["x"][:3] - p_true))
    rng_second = np.linalg.norm(sat - second["x"][:3], axis=1)
    geo_range_second = rho - second["x"][3]                    # what the equation calls |s_k - p|
    reason = (
        f"RANGE SIGN (primary): the second Bancroft root solves only the SQUARED equations "
        f"|s_k - p|^2 = (rho_k - c*dt)^2. Its clock term c*dt = {second['x'][3]/1e3:.1f} km exceeds "
        f"every pseudorange, so rho_k - c*dt is negative for all {int(np.sum(geo_range_second < 0))} "
        f"satellites: it asks for a negative distance, and the residual of the ORIGINAL "
        f"equations there is {second['resid_norm_m']/1e3:.0f} km. RADIUS (corroborating): it lies "
        f"{second['radius_m']/1e3:.0f} km from the Earth's centre against "
        f"{true_sol['radius_m']/1e3:.1f} km for the true root. The residual test and the "
        f"radius test agree for this geometry; see genuine2_* for a sky where only the "
        f"radius test can decide.")

    radii, cdts, best = second_root_population()
    G = tr.G
    Q = np.linalg.inv(G.T @ G)
    d = {}
    arr, x0_res, x0_err = _trace_arrays(tr, p_true, "iter_")
    d.update(arr)
    arr_w, x0w_res, x0w_err = _trace_arrays(tr_w, p_true, "wrong1000_iter_")
    d.update(arr_w)
    d.update({
        "sat_ecef": sat, "sat_el_deg": el_chk, "sat_az_deg": az_chk,
        "sat_range_m": np.linalg.norm(sat - p_true, axis=1),
        "sat_orbit_radius_m": float(GPS_SEMI_MAJOR_M),
        "rx_lat_deg": RX_LAT_DEG, "rx_lon_deg": RX_LON_DEG, "rx_h_m": RX_H_M,
        "true_p_ecef": p_true, "true_cdt_m": TRUE_CDT_M, "pseudorange_m": rho,
        "x0": x0, "x0_resid_norm_m": x0_res, "x0_pos_err_m": x0_err,
        "n_iter": int(len(tr.step_norm_m)),
        "n_iter_to_1m": int(np.argmax(d["iter_pos_err_m"] < 1.0) + 1),
        "final_pos_err_m": float(d["iter_pos_err_m"][-1]),
        "final_cdt_m": float(tr.x[3]),
        "G_final": G, "gdop": float(np.sqrt(np.trace(Q))), "pdop": float(np.sqrt(np.trace(Q[:3, :3]))),
        "wrong1000_x0": x0_w, "wrong1000_x0_resid_norm_m": x0w_res, "wrong1000_x0_pos_err_m": x0w_err,
        "wrong1000_n_iter": int(len(tr_w.step_norm_m)),
        "far_side_x0": x0_far, "far_side_converged": bool(tr_far.converged),
        "far_side_n_iter_run": int(len(tr_far.step_norm_m)),
        "far_side_final_radius_km": float(np.linalg.norm(tr_far.x[:3]) / 1e3),
        "far_side_final_resid_norm_m": float(tr_far.resid_norm_m[-1]),
        "second_root_p_ecef": second["x"][:3], "second_root_cdt_m": float(second["x"][3]),
        "second_root_radius_km": second["radius_m"] / 1e3,
        "second_root_range_sign_ok": bool(second["range_sign_ok"]),
        "second_root_resid_norm_m": float(second["resid_norm_m"]),
        "second_root_geometric_range_m": geo_range_second,
        "second_root_dist_to_sats_m": rng_second,
        "true_root_bancroft_err_m": float(np.linalg.norm(true_sol["x"][:3] - p_true)),
        "rejection_reason": reason,
        "pop_n_geometries": POP_N, "pop_el_range_deg": np.array(POP_EL_RANGE),
        "pop_n_genuine_second_root": int(len(radii)),
        "pop_genuine_second_root_fraction": float(len(radii) / POP_N),
        "pop_genuine_second_root_min_radius_km": float(radii.min() / 1e3) if len(radii) else np.nan,
        "pop_genuine_second_root_radius_km": radii / 1e3,
        "pop_genuine_second_root_cdt_km": cdts / 1e3,
    })
    if best is not None:
        el_b, az_b, q_b = best
        d.update({"genuine2_sat_el_deg": el_b, "genuine2_sat_az_deg": az_b,
                  "genuine2_root_p_ecef": q_b["x"][:3], "genuine2_root_cdt_m": float(q_b["x"][3]),
                  "genuine2_root_radius_km": q_b["radius_m"] / 1e3,
                  "genuine2_root_resid_norm_m": q_b["resid_norm_m"]})
    d["definitions"] = (
        "Unknowns x = [p_ecef (m), b = c*dt (m)]. Geometry-matrix row k = [-u_k, 1], u_k the unit "
        "line of sight receiver->satellite (sim.gnss_conditioning._geometry_matrix). Residual r = "
        "rho - (|s - p| + b); iter_resid_norm_m[k] = |r| AFTER update k+1, x0_resid_norm_m at the "
        "start. iter_pos_err_m = |p_k - true_p_ecef|. n_iter counts updates until |dp| < 1e-4 m "
        "(the last few are polishing below 1 mm; n_iter_to_1m is the first update under 1 m). "
        "gdop/pdop from inv(G_final^T G_final), frame-independent traces. A GENUINE second root "
        "satisfies the unsquared equations (range_sign_ok: rho_k - b >= 0 for all k); a spurious "
        "one satisfies only the squared ones.")
    d["span"] = (
        f"ONE synthetic epoch, noiseless: receiver at {RX_LAT_DEG} N {abs(RX_LON_DEG)} W "
        f"{RX_H_M:.0f} m (arbitrary, not surveyed), four satellites placed on a "
        f"{GPS_SEMI_MAJOR_M/1e3:.1f} km-radius sphere at el {SAT_EL_DEG.tolist()} deg / az "
        f"{SAT_AZ_DEG.tolist()} deg, c*dt = {TRUE_CDT_M:.0f} m. Three Gauss-Newton starts on that one "
        f"epoch (Earth centre, 1000 km wrong, far side beyond the satellites). The pop_* keys ONLY "
        f"are over a different population: {POP_N} random four-satellite skies, elevations uniform "
        f"{POP_EL_RANGE} deg, azimuths uniform, same receiver and clock, seed {SEED}. kind=synthetic.")
    d["source_kind"] = "synthetic"
    return d


def _prov(d):
    scal = {k: np.asarray(v).item() for k, v in d.items()
            if np.asarray(v).shape == () and k not in ("span", "definitions", "rejection_reason")}
    npz = FIGDATA / f"{NAME}.npz"
    prov = {
        "figure": "sec:gnss-signal worked example (prose); a figure of the iteration may draw it later",
        "script": "book/code/05_pseudorange_solve.py",
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        "cache_sha256": hashlib.sha256(npz.read_bytes()).hexdigest(),
        "data_source": {"kind": "synthetic",
                        "generator": "sim.pvt.satellites_from_sky + sim.pvt.pseudoranges (chosen geometry, exact truth)",
                        "disclosure": "Chosen synthetic geometry, noiseless; no real ephemeris or receiver data is read.",
                        "method": "Gauss-Newton (sim.pvt.gauss_newton_trace) + closed-form Bancroft (sim.pvt.bancroft)"},
        "span": d["span"], "definitions": d["definitions"], "rejection_reason": d["rejection_reason"],
        # per-update arrays as lists, so a reader without a shell can check the examplebox table
        # by key (Judge S3). Index k = after update k+1; the start is x0_* in the scalars.
        "headline_numbers": {**scal, **{k: [float(x) for x in np.ravel(d[k])] for k in (
            "iter_pos_err_m", "iter_cdt_m", "iter_resid_norm_m", "iter_step_norm_m",
            "wrong1000_iter_pos_err_m", "wrong1000_iter_cdt_m", "wrong1000_iter_resid_norm_m",
            "sat_el_deg", "sat_az_deg", "sat_range_m", "second_root_geometric_range_m",
            "genuine2_sat_el_deg", "genuine2_sat_az_deg")}}, "seed": SEED, "git_commit": _git(),
        "source_sha256": {p: hashlib.sha256((HERE / p).read_bytes()).hexdigest()
                          for p in ["05_pseudorange_solve.py", "sim/pvt.py", "sim/gnss_conditioning.py"]},
    }
    (FIGDATA / f"{NAME}.prov.json").write_text(json.dumps(prov, indent=2) + "\n")


def _report(d):
    g = lambda k: float(np.asarray(d[k]))
    print(f"receiver ECEF {np.round(d['true_p_ecef'], 3)}  c*dt {g('true_cdt_m'):.1f} m")
    for k in range(4):
        print(f"  sat {k}: el {d['sat_el_deg'][k]:5.1f}  az {d['sat_az_deg'][k]:6.1f}  "
              f"range {d['sat_range_m'][k]/1e3:9.1f} km  rho {d['pseudorange_m'][k]:.3f} m")
    print(f"GDOP {g('gdop'):.3f}  PDOP {g('pdop'):.3f}")
    print(f"start (Earth centre): resid {g('x0_resid_norm_m'):.4e} m  pos err {g('x0_pos_err_m'):.4e} m")
    for k, (r, e, b) in enumerate(zip(d["iter_resid_norm_m"], d["iter_pos_err_m"], d["iter_cdt_m"])):
        print(f"  update {k+1}: resid {r:.4e} m  pos err {e:.4e} m  c*dt {b:.4f} m")
    print(f"n_iter {int(g('n_iter'))}  n_iter_to_1m {int(g('n_iter_to_1m'))}")
    print(f"start 1000 km wrong: pos err {g('wrong1000_x0_pos_err_m'):.4e} m")
    for k, (r, e) in enumerate(zip(d["wrong1000_iter_resid_norm_m"], d["wrong1000_iter_pos_err_m"])):
        print(f"  update {k+1}: resid {r:.4e} m  pos err {e:.4e} m")
    print(f"far-side start: converged {bool(d['far_side_converged'])} after "
          f"{int(g('far_side_n_iter_run'))} updates, |p| {g('far_side_final_radius_km'):.4e} km")
    print(f"second root: radius {g('second_root_radius_km'):.1f} km  c*dt {g('second_root_cdt_m')/1e3:.1f} km  "
          f"range_sign_ok {bool(d['second_root_range_sign_ok'])}  resid {g('second_root_resid_norm_m')/1e3:.0f} km")
    print(f"  geometric range rho-b (km): {np.round(d['second_root_geometric_range_m']/1e3, 1)}")
    print(f"  REJECTION: {str(d['rejection_reason'])}")
    print(f"population: {int(g('pop_n_genuine_second_root'))}/{int(g('pop_n_geometries'))} skies "
          f"({100*g('pop_genuine_second_root_fraction'):.2f}%) have a genuine second root; nearest at "
          f"{g('pop_genuine_second_root_min_radius_km'):.0f} km from Earth centre")
    if "genuine2_root_radius_km" in d:
        print(f"  genuine2 example: el {np.round(d['genuine2_sat_el_deg'],1)} az {np.round(d['genuine2_sat_az_deg'],1)} "
              f"root radius {g('genuine2_root_radius_km'):.0f} km c*dt {g('genuine2_root_cdt_m')/1e3:.0f} km "
              f"resid {g('genuine2_root_resid_norm_m'):.2e} m")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--noise-sigma-m", type=float, default=0.0,
                    help="explore with white ranging noise (prints only; never writes the cache)")
    a = ap.parse_args(argv)
    if a.noise_sigma_m > 0:
        sat, p = pvt.satellites_from_sky(RX_LAT_DEG, RX_LON_DEG, RX_H_M, SAT_EL_DEG, SAT_AZ_DEG, GPS_SEMI_MAJOR_M)
        rho = pvt.pseudoranges(sat, p, TRUE_CDT_M, a.noise_sigma_m, seed=SEED)
        tr = pvt.gauss_newton_trace(sat, rho, np.zeros(4), tol_m=TOL_M)
        for k, x in enumerate(tr.iterates[1:]):
            print(f"update {k+1}: resid {tr.resid_norm_m[k+1]:.4e} m  pos err {np.linalg.norm(x[:3]-p):.4e} m  c*dt {x[3]:.3f} m")
        print("(noise arm: nothing written)")
        return
    d = compute()
    cache.require_span(NAME, d)
    FIGDATA.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FIGDATA / "05_pseudorange_solve.npz", **d)
    _prov(d)
    _report(d)
    print(f"cached {FIGDATA / (NAME + '.npz')}")
    print("Done.")


if __name__ == "__main__":
    main()
