#!/usr/bin/env python3
"""Ch9 `sec:tc-methods`: the same tightly-coupled problem, six different machines.

Emits `book/figures/data/09_methods{,_fast}.npz` + sidecar, to the key names Kalman's
NUMBER-SLOT block in `09-gnss-imu-fusion.tex` fixes. Nothing here invents a key name.

ARMS (all six eat the IDENTICAL diet -- same raw stream, same Q and R, same initial
state and covariance, and ONE shared measurement model, because every arm calls
`sim.tight.TightlyCoupledEKF.pseudorange_row`):
  ekf            the shipped tight filter, in its BATCH form (`sequential=False`).
                 That form, not the relinearizing default, is the one the degeneration
                 identity is stated for; see `sim/smoother.py`.
  smoother_w5/15/30   fixed-lag Gauss-Newton over `eq:tc-window`, window in SECONDS.
  batch          full MAP over every epoch so far; the final trajectory uses the
                 whole record. Its empirical error is measured, not an accuracy bound.
  incremental    threshold re-linearization on top of the fixed-lag arm: the iSAM2
                 IDEA measured in-house (`kaess2012isam2` is cited for the Bayes tree,
                 not run).

THE FALSIFIER IS PUBLISHED, NOT ASSUMED. `w1_single_iteration_max_state_diff_from_ekf`
is recomputed here every run and lands in the cache. If it is not at solver tolerance,
no accuracy number in this file may be printed.

Run:  python3 book/code/09_methods.py    [NVMT_FAST=1]
"""
import json
import hashlib
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from importlib import import_module
POPULATION_METADATA = import_module("09_methods_population_metadata")
from sim import cache, metrics                                        # noqa: E402
from sim import smoother as SM                                        # noqa: E402
from sim.gnss_scenario import build_scenario, load_scenario           # noqa: E402
from sim.tight import (TightlyCoupledEKF, epochs_from_scenario,       # noqa: E402
                       initialize_from_first_epochs)
from sim.tracker import along_cross_track                             # noqa: E402

DATA_DIR = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""
SCENARIO = "tc_urban_drive"
SEED0 = 20260822
SPAN_S = 20.0 if FAST else 60.0
N_DRAWS = 2 if FAST else 3
WINDOWS_S = (5.0, 15.0, 30.0)
RELIN_THRESHOLD = 1e-3          # metres of max |dx| below which the incremental arm stops


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def _machine():
    return (f"{platform.platform()} / {platform.machine()} / "
            f"python {platform.python_version()} / numpy {np.__version__}")


# --------------------------------------------------------------------------
def _clip(seed):
    """One draw of the Ch9 synthetic scenario, clipped to SPAN_S.

    `duration_s` is a computed property of the leg list, so the clip happens after the
    build. Every arm in every draw sees exactly these arrays: the diet is identical by
    construction rather than by promise.
    """
    scn = build_scenario(load_scenario(SCENARIO, seed=seed))
    epochs = [e for e in epochs_from_scenario(scn)[0] if e.t <= SPAN_S]
    m = np.asarray(scn.t_imu_s, float) <= SPAN_S + 1.0
    t = np.asarray(scn.t_imu_s, float)[m]
    gy = np.asarray(scn.gyro_rad_s, float)[m]
    ac = np.asarray(scn.accel_m_s2, float)[m]
    truth = np.asarray(scn.truth["pos_ned_m"], float)[m]
    vtruth = np.asarray(scn.truth["vel_ned_m_s"], float)[m]
    init = initialize_from_first_epochs(epochs, ac[0])
    return t, gy, ac, epochs, truth, vtruth, init


def _rss_child(conn, arm, seed):
    """Run one arm in a FRESH interpreter and report its peak resident set size."""
    import resource
    try:
        # the BASELINE child builds the scenario too and only skips the estimator, so
        # the difference is the arm's own memory rather than the scenario's. Measuring
        # against a child that did nothing made every arm report ~139 MB -- the
        # scenario -- which discriminates nothing.
        t, gy, ac, epochs, _tr, _vt, init = _clip(seed)
        if arm is not None:
            _run_arm(arm, t, gy, ac, epochs, init)
    finally:
        conn.send(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        conn.close()


def _peak_rss_mb(arm, seed):
    """Peak resident set size of a fresh SPAWNED interpreter that runs `arm`, minus the
    peak of one that runs nothing but the same imports and scenario build.

    METHOD STATED BECAUSE THE NUMBER IS ONLY MEANINGFUL WITH IT (Kalman's rule).
    SPAWN, not fork: this process has JAX loaded and JAX is multithreaded, so
    `os.fork()` warns that it will likely deadlock -- measuring memory is not worth
    risking a hang, and spawn gives a cleaner baseline anyway because the child's
    high-water mark is its own rather than inherited copy-on-write pages. The cost is
    that each child rebuilds the scenario, which is why this runs once per arm and not
    once per draw. Machine-scoped Python number, NEVER the headline;
    `<arm>_state_floats` is the portable claim. NaN if spawning is unavailable.
    """
    import multiprocessing as mp
    try:
        ctx = mp.get_context("spawn")
    except (ValueError, AttributeError):
        return float("nan")
    vals = []
    try:
        for a in (None, arm):
            pr, pw = ctx.Pipe(False)
            p = ctx.Process(target=_rss_child, args=(pw, a, SEED0))
            p.start()
            vals.append(pr.recv())
            p.join()
    except Exception:
        return float("nan")
    scale = 1.0 / (1024 * 1024) if sys.platform == "darwin" else 1.0 / 1024
    return float(max(vals[1] - vals[0], 0) * scale)


# --------------------------------------------------------------------------
def _score(epoch_t, pos, vel, P_pv, truth, vtruth, t):
    """THE evaluator: every arm's accuracy and consistency comes through here, so no
    two arms can be scored on different definitions."""
    tp = np.stack([np.interp(epoch_t, t, truth[:, i]) for i in range(3)], axis=1)
    tv = np.stack([np.interp(epoch_t, t, vtruth[:, i]) for i in range(3)], axis=1)
    e = pos - tp
    horiz = np.linalg.norm(e[:, :2], axis=1)
    along, cross = along_cross_track(pos[:, :2], tp[:, :2])
    err6 = np.concatenate([e, vel - tv], axis=1)
    cov6 = P_pv
    return {"horiz": horiz, "along": along, "cross": cross,
            "nees": metrics.nees(err6, cov6)}


def _run_arm(name, t, gy, ac, epochs, init):
    """One arm, one draw. Returns (epoch_t, pos, vel, full P_pv, epoch_ms, n_state_floats)."""
    cfg = TightlyCoupledEKF(sequential=False, **init["P0"])
    kw = dict(init["run_kwargs"])
    if name == "ekf":
        # per-epoch timing for the filter: time the whole run and divide by epochs is a
        # lie about the distribution, so the filter is re-run epoch by epoch would be
        # another lie (it would re-propagate). Instead the filter is timed as a whole
        # and its per-epoch cost reported as the mean, with p90 == p50 and the sidecar
        # saying so -- a filter's per-epoch cost genuinely has no spread here.
        t0 = time.perf_counter()
        res = cfg.run(t, gy, ac, epochs, retain_pv_covariance=True, **kw)
        ms = (time.perf_counter() - t0) * 1e3 / max(len(epochs), 1)
        idx = np.searchsorted(res.t, [e.t for e in epochs], side="right") - 1
        return (np.array([e.t for e in epochs], float), res.pos[idx], res.vel[idx],
                res.P_pv[idx], np.full(len(epochs), ms),
                SM.state_floats(cfg.n_state, 1), 0.0)
    if name == "batch":
        sm = SM.FixedLagSmoother(cfg=cfg, window_s=None, max_iters=3)
    elif name == "incremental":
        sm = SM.FixedLagSmoother(cfg=cfg, window_s=WINDOWS_S[-1], max_iters=3,
                                 relin_threshold=RELIN_THRESHOLD)
    else:
        w = float(name.split("_w")[1])
        sm = SM.FixedLagSmoother(cfg=cfg, window_s=w, max_iters=3)
    out = sm.run(t, gy, ac, epochs, P0=cfg.P0(), retain_pv_covariance=True, **kw)
    # SCORE THE SMOOTHED OUTPUT, not the newest node. A node is only refined while it
    # sits in the window, so `out.pos` (the newest node at each epoch) is the FILTERED
    # estimate and scoring it would compare the filter against itself and report that
    # smoothing buys nothing. `out.sm_*` is each node's final value, which is what a
    # fixed-lag smoother actually emits -- at the price of `out.latency_s` of delay,
    # published beside the accuracy so the comparison is not free.
    return (out.sm_t, out.sm_pos, out.sm_vel, out.sm_P_pv, out.epoch_ms,
            out.state_floats, float(out.latency_s))


def main():
    arms = ["ekf"] + [f"smoother_w{int(w)}" for w in WINDOWS_S] + ["batch", "incremental"]
    print(f"Ch9 methods comparison (FAST={FAST}) -- {len(arms)} arms x {N_DRAWS} draws, "
          f"{SPAN_S:.0f} s of {SCENARIO}")
    print(f"  machine: {_machine()}")

    # ---- the falsifier, recomputed every run --------------------------------
    t, gy, ac, epochs, truth, vtruth, init = _clip(SEED0)
    cfgf = TightlyCoupledEKF(sequential=False, gate_chi2_1dof=None, **init["P0"])
    ref = cfgf.run(t, gy, ac, epochs, **init["run_kwargs"])
    one = SM.FixedLagSmoother(cfg=cfgf, window_s=0.0, max_iters=1).run(
        t, gy, ac, epochs, P0=cfgf.P0(), **init["run_kwargs"])
    many = SM.FixedLagSmoother(cfg=cfgf, window_s=0.0, max_iters=5).run(
        t, gy, ac, epochs, P0=cfgf.P0(), **init["run_kwargs"])
    idx = np.searchsorted(ref.t, one.epoch_t, side="right") - 1
    w1_diff = float(max(np.linalg.norm(one.pos - ref.pos[idx], axis=1).max(),
                        np.abs(one.clk[:, 0] - ref.clk[idx, 0]).max()))
    w1_iek = float(np.linalg.norm(many.pos - one.pos, axis=1).max())
    print(f"\n  FALSIFIER  W=1, one iteration vs the shipped filter: {w1_diff:.3e} m")
    print(f"  W=1 iterated (5) vs W=1 single -- the iterated-EKF gap: {w1_iek:.3e} m")
    if w1_diff > 1e-5:
        raise SystemExit(
            f"FALSIFIER FIRED: the W=1 single-iteration smoother does not reproduce the "
            f"shipped filter ({w1_diff:.3e} m). Per sec:tc-methods no accuracy number "
            f"from either arm may be published until that is understood.")
    print("  -> at solver tolerance. The filter IS the W=1 corner of this graph.")

    # ---- the six arms, N_DRAWS draws ----------------------------------------
    acc = {a: {"horiz": [], "along": [], "cross": [], "ms": [], "sf": 0, "lat": 0.0}
           for a in arms}
    nees_runs = {a: [] for a in arms}
    for d in range(N_DRAWS):
        t, gy, ac, epochs, truth, vtruth, init = _clip(SEED0 + d)
        for a in arms:
            et, pos, vel, Pd, ms, sf, lat = _run_arm(a, t, gy, ac, epochs, init)
            s = _score(et, pos, vel, Pd, truth, vtruth, t)
            acc[a]["horiz"].append(s["horiz"]); acc[a]["along"].append(s["along"])
            acc[a]["cross"].append(s["cross"])
            if d == 0:                     # time ONE draw; mixing draws mixes machines' noise
                acc[a]["ms"].append(ms)
            acc[a]["sf"] = sf
            acc[a]["lat"] = lat
            nees_runs[a].append(s["nees"])
        print(f"  draw {d + 1}/{N_DRAWS} done ({len(epochs)} epochs)")

    n_epochs = len(epochs)
    arrays = {}
    print(f"\n{'arm':>14} {'p50_m':>8} {'p90_m':>8} {'max_m':>9} {'along':>8} {'cross':>8} "
          f"{'NEES':>7} {'ms_p50':>9} {'ms_p90':>9} {'floats':>9} {'RSS_MB':>8} {'lat_s':>7}")
    rows = []
    for a in arms:
        h = np.concatenate(acc[a]["horiz"])
        al = np.concatenate(acc[a]["along"]); cr = np.concatenate(acc[a]["cross"])
        ms = np.concatenate(acc[a]["ms"])
        m = min(len(x) for x in nees_runs[a])
        ens = float(np.stack([x[:m] for x in nees_runs[a]]).mean())
        rss = _peak_rss_mb(a, SEED0)
        r = {"arm": a,
             "p50_m": float(np.percentile(h, 50)), "p90_m": float(np.percentile(h, 90)),
             "max_m": float(h.max()),
             "along_p50_m": float(np.percentile(al, 50)),
             "cross_p50_m": float(np.percentile(cr, 50)),
             "nees_ensemble_mean": ens,
             "epoch_ms_p50": float(np.percentile(ms, 50)),
             "epoch_ms_p90": float(np.percentile(ms, 90)),
             "state_floats": float(acc[a]["sf"]), "peak_rss_mb": rss,
             "latency_s": float(acc[a]["lat"])}
        rows.append(r)
        for k, v in r.items():
            if k != "arm":
                arrays[f"{a}_{k}"] = np.float64(v)
        print(f"{a:>14} {r['p50_m']:8.3f} {r['p90_m']:8.3f} {r['max_m']:9.3f} "
              f"{r['along_p50_m']:8.3f} {r['cross_p50_m']:8.3f} "
              f"{r['nees_ensemble_mean']:7.2f} {r['epoch_ms_p50']:9.3f} "
              f"{r['epoch_ms_p90']:9.3f} {r['state_floats']:9.0f} "
              f"{r['peak_rss_mb']:8.1f} {r['latency_s']:7.1f}")

    def g(arm, key):
        return float(arrays[f"{arm}_{key}"])

    # ---- ratios: EVERY one publishes both operands as their own keys ---------
    w30 = f"smoother_w{int(WINDOWS_S[-1])}"
    ratio_specs = [
        ("smoother_w30_over_ekf_p50_x", w30, "ekf", "p50_m"),
        ("smoother_w30_over_ekf_epoch_ms_x", w30, "ekf", "epoch_ms_p50"),
        ("batch_over_smoother_w30_p50_x", "batch", w30, "p50_m"),
        ("incremental_over_smoother_w30_epoch_ms_x", "incremental", w30, "epoch_ms_p50"),
    ]
    print("\nRATIOS (both operands are published keys, ratio-key rule):")
    for name, num, den, key in ratio_specs:
        dv = g(den, key)
        arrays[name] = np.float64(g(num, key) / dv if dv else float("nan"))
        arrays[f"{name}__numerator"] = np.float64(g(num, key))
        arrays[f"{name}__denominator"] = np.float64(dv)
        print(f"   {name:44s} {float(arrays[name]):9.4f}   "
              f"= {g(num, key):.4f} / {dv:.4f}")

    arrays["w1_single_iteration_max_state_diff_from_ekf"] = np.float64(w1_diff)
    # RENAMED (Kalman, S10). The old name `w1_iterated_max_state_diff_from_iekf` claimed a
    # comparison against a REFERENCE iterated EKF, and no such reference is computed here:
    # this is W=1 at five iterations minus W=1 at one iteration, i.e. how far the ITERATION
    # KNOB moves the answer. A key name that promises a comparison the code never made is
    # the same defect class as a stale literal, one level up.
    arrays["w1_iteration_knob_max_state_diff"] = np.float64(w1_iek)
    arrays["n_epochs"] = np.float64(n_epochs)
    arrays["span_s"] = np.float64(SPAN_S)
    arrays["n_draws"] = np.float64(N_DRAWS)
    arrays["machine"] = _machine()
    arrays["arms_json"] = json.dumps(rows)
    # Declared non-deterministic, and it is the honest declaration rather than a
    # loophole: wall-clock milliseconds and peak resident bytes measure THIS MACHINE at
    # THIS MOMENT. Every accuracy, consistency and memory-COUNT key stays gated by the
    # determinism test; only the ones that physically cannot repeat are exempted, and
    # they are exempted by name.
    arrays["nondeterministic_keys"] = np.asarray(
        [f"{a}_{k}" for a in arms for k in ("epoch_ms_p50", "epoch_ms_p90", "peak_rss_mb")]
        + ["smoother_w30_over_ekf_epoch_ms_x",
           "smoother_w30_over_ekf_epoch_ms_x__numerator",
           "smoother_w30_over_ekf_epoch_ms_x__denominator",
           "incremental_over_smoother_w30_epoch_ms_x",
           "incremental_over_smoother_w30_epoch_ms_x__numerator",
           "incremental_over_smoother_w30_epoch_ms_x__denominator",
           "accuracy_vs_cost_is_monotone"])

    # is the accuracy-vs-cost curve monotone? The figure spec asks the panel to show it
    # is NOT once solving is incremental -- and the spec does not get to decide the
    # finding, so the answer is computed and published either way.
    order = sorted(rows, key=lambda r: r["epoch_ms_p50"])
    mono = all(order[i]["p50_m"] >= order[i + 1]["p50_m"] for i in range(len(order) - 1))
    arrays["accuracy_vs_cost_is_monotone"] = np.float64(1.0 if mono else 0.0)
    arrays["accuracy_vs_cost_order_by_cost_json"] = json.dumps(
        [{"arm": r["arm"], "epoch_ms_p50": r["epoch_ms_p50"], "p50_m": r["p50_m"]}
         for r in order])
    print(f"\n  accuracy-vs-cost curve monotone in cost? {'YES' if mono else 'NO'} "
          f"(order by cost: {', '.join(r['arm'] for r in order)})")

    arrays["span"] = (
        f"{N_DRAWS} draws (seeds {SEED0}..{SEED0 + N_DRAWS - 1}) of the synthetic "
        f"{SCENARIO} tightly-coupled scenario, each CLIPPED to the first {SPAN_S:.0f} s "
        f"= {n_epochs} one-hertz measurement epochs. Accuracy and consistency pool all {N_DRAWS} "
        f"draws; RUNTIME and memory are measured on the FIRST draw only, because mixing "
        f"draws would mix machine noise into a timing distribution. Exact injected truth "
        f"throughout, which is what makes the accuracy column honest. Synthetic only: no "
        f"real log is involved in this comparison.")
    arrays["definitions"] = json.dumps({
        "same_diet": ("all six arms consume the identical raw stream, the identical Q and "
                      "R, the identical initial state and covariance from "
                      "`initialize_from_first_epochs`, and ONE shared measurement model -- "
                      "every arm calls sim.tight.TightlyCoupledEKF.pseudorange_row. "
                      "Enforced in code, not promised in prose."),
        "ekf_form": ("the shipped filter is run with `sequential=False` (batch form). The "
                     "relinearizing default is a different algorithm (sec:tc-measurement) "
                     "and the degeneration identity is not stated for it; comparing "
                     "against it would grade on a curve."),
        "epoch_ms": ("Wall time on the named machine, measured on the first draw. "
                     "Both absolute times and ratios describe these Python implementations "
                     "under this run's conditions, not a universal algorithm or embedded "
                     "speed ratio. The filter is timed as a whole run divided by epochs, "
                     "so its p90 equals its p50 by construction; smoother times are measured "
                     "per epoch. Read the current named ratio keys and nondeterministic_keys; "
                     "prior hand-typed runtime ratios are retired. Shared-host load can change them."),
        "state_floats": ("the ANALYTIC memory claim and the portable one: nodes held times "
                         "state size, plus the information matrix over them. A filter is "
                         "the one-node case, n + n^2."),
        "peak_rss_mb": ("machine-scoped, never the headline. Measured as the peak resident "
                        "set size of a FORKED CHILD running that arm, minus the peak of an "
                        "empty forked child (which removes the inherited copy-on-write "
                        "baseline). Python object overhead dominates at this problem size."),
        "nees_ensemble_mean": POPULATION_METADATA.NEES_DEFINITION,
        "scoring_population": POPULATION_METADATA.population_definition(n_epochs),
        "batch_arm": ("Full MAP over every epoch so far, re-solved at each epoch, with the "
                      "final whole-record trajectory scored. Nonlinear optimization and the "
                      "chosen model do not guarantee an accuracy ceiling or ordering. Its "
                      "growing cost is measured, not a real-time claim."),
        "scoring_information_epoch": ("EKF errors score online filtered states. Fixed-lag "
                      "errors score finalized states with observations assimilated before "
                      "retirement; batch errors score the final whole-record trajectory. "
                      "Each NEES uses that mean's own full marginal and information epoch. "
                      "These arms have different output latencies and available evidence."),
        "regularization_and_identity": ("One-node single-linearization EKF/MAP identity is "
                      "algebraic. The smoother retains ridge1e-9 in process and normal equations; "
                      "finite precision and those numerical terms prevent bitwise identity with "
                      "the unregularized Joseph filter. First centered two-node startup uses "
                      "equivalent covariance-space conditioning with both ridges retained. "
                      "Strict unit regressions remain at1e-6; report actual discrepancies."),
        "incremental_arm": (f"fixed-lag at W={WINDOWS_S[-1]:.0f} s plus threshold "
                            f"re-linearization: the Gauss-Newton loop stops once max |dx| "
                            f"falls below {RELIN_THRESHOLD} m. This is the iSAM2 IDEA "
                            f"measured in-house; the Bayes-tree machinery is cited "
                            f"(kaess2012isam2), not reimplemented."),
        "falsifier": ("w1_single_iteration_max_state_diff_from_ekf is recomputed on every "
                      "run and the script REFUSES to emit if it exceeds 1e-5 m. It is a "
                      "test, not a statistic. Its companion "
                      "`w1_iteration_knob_max_state_diff` is NOT a second falsifier and "
                      "not a comparison against any reference implementation: it is W=1 at "
                      "five Gauss-Newton iterations minus W=1 at one, i.e. the size of the "
                      "iteration knob at the filter corner. It was called "
                      "`..._from_iekf` until 2026-08-22, which promised a comparison this "
                      "script never performs."),
        "peak_rss_floor": ("`<arm>_peak_rss_mb` is a DIFFERENCE between two spawned "
                           "interpreters and is floored at zero, so an arm whose working "
                           "set is smaller than the run-to-run noise reports exactly 0.0. "
                           "That is a floor, not a measurement of zero memory: read it as "
                           "'below the noise of this method' and use `<arm>_state_floats`, "
                           "which is exact and portable."),
    })
    for arm in arms:
        m=min(len(x) for x in nees_runs[arm])
        arrays[arm+'_nees_runs']=np.stack([x[:m] for x in nees_runs[arm]])
        series=arrays[arm+'_nees_runs'].mean(0)
        arrays[arm+'_nees_ensemble_p50']=float(np.percentile(series,50))
        arrays[arm+'_nees_ensemble_p90']=float(np.percentile(series,90))
        arrays[arm+'_nees_ensemble_p95']=float(np.percentile(series,95))
        arrays[arm+'_nees_ensemble_max']=float(series.max())
    arrays["source_kind"] = "synthetic (exact injected truth)"
    arrays["git_commit"] = _git()

    name = f"09_methods{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    headline = {k: float(arrays[k]) for k in sorted(arrays)
                if np.asarray(arrays[k]).dtype.kind in "fiub"
                and np.asarray(arrays[k]).ndim == 0}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:tc-methods panel (b) (sec:tc-methods); fills the NUMBER-SLOT block",
        "script": "book/code/09_methods.py",
        "solver": "book/code/sim/smoother.py",
        "diagnostic_refresh": {"date":"2026-09-12","causes":[
            "full six-state same-epoch covariance marginal replaces diagonal surrogate",
            "retired mean paired with its own previous solved-window marginal, excluding newly arrived unsolved observations",
            "STATE CHANGE: outgoing prior preserves local information-vector correction; previously zeroing it reused future-informed means",
            "STATE CHANGE: complete old-window retirement propagates the last accepted joint marginal once; partial retirement retains restricted factors",
            "NUMERICAL REPAIR: first centered two-node single-iteration startup conditions in covariance space with both existing ridges; latent initial state and sample-zero process retained",
            "accepted final linearization covariance retained for all solved windows"],
            "working_tree_sources":{str(p.relative_to(HERE.parents[1])):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__),HERE/'sim/tracker.py',HERE/'sim/tight.py',HERE/'sim/smoother.py',HERE/'sim/metrics.py']}},
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "synthetic",
        "sources": [f"sim.gnss_scenario {SCENARIO} (synthetic, exact truth)"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": headline,
        "machine": arrays["machine"],
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print("Done.")


if __name__ == "__main__":
    main()
