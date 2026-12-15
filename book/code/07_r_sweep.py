"""Ch7 perfect-increment covariance sweep (`sec:mm-integration`, `fig:mm-r-sweep`).

Measures the effect of assumed displacement covariance on a fixed synthetic
scenario, with exact truth increments, a fixed truth-course packet frame, the same
1 Hz fixes, and increment gating disabled. Only R changes across sigma rows; the
shared model, initialization and tuning remain part of the experiment. No harm,
crossover, or consistency outcome is presumed. The current v3 clone implementation
jointly conditions historical means and covariance and uses the Jacobian of the
actual fixed-frame residual. Older algorithm outcomes are provenance history only.

Emits `07_r_sweep{,_fast}.npz` and provenance. Full: five seeds x120s; fast: two x40s.
Run: python3 book/code/07_r_sweep.py (NVMT_FAST=1 for the fast arm).
"""
import json
import hashlib
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim import tracker as T                               # noqa: E402
from sim.cache import DATA_DIR, require_span               # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""

SEED0 = 20260728
N_SEEDS = 5 if not FAST else 2
DURATION_S = 120.0 if not FAST else 40.0
# The filter starts from a single fix with deliberately large P0, so the first seconds
# are a cold start, not a steady-state track. Scoring them would mix convergence
# transient into a question about R. Same 15 s warm-up the Ch6 tracker tests use.
WARM_S = 15.0
WINDOW_S = 1.0            # the learned model's window (sim.learned_motion.WINDOW_S)
FIRST_WINDOW_S = 2.0

# The grid brackets the learned model's own recalibrated sigma (order 0.1-0.3 m on a
# 1 s pedestrian window) on both sides: absurdly tight, plausible, and loose enough
# that the update is nearly inert.
SIGMA_GRID = (0.02, 0.05, 0.10, 0.20, 0.30, 0.50, 1.00)

# The unchanged historical Ch6 tracker configuration; covariance consistency is measured,
# untouched here, because a sweep over R must not also move Q.
CFG = dict()

# --------------------------------------------------------------------------
# v2 (2026-07-29): VERSIONED RE-PUBLISH after the clone-window lag fix.
# Stated in the cache itself, because a reader comparing this table against a
# printed number from v1 needs to know which numbers moved and which did not.
# --------------------------------------------------------------------------
REPUBLISH_NOTE = (
    "v2 (2026-07-29), a VERSIONED RE-PUBLISH. Cause of the delta: `sim/tracker.py` opened a "
    "stochastic clone BEFORE closing the previous one, so with the contiguous windows this "
    "sweep uses, a closing step could not also be an opening step and every window after the "
    "first was anchored ONE SAMPLE LATE. Its predicted displacement was then short by one "
    "sample (v*dt), which this experiment's over-tight R amplified -- so part of what v1 "
    "attributed to R was the lag. Fixed and gated by "
    "`tests/test_motion.py::test_back_to_back_window_increments_measure_the_whole_window`, "
    "which fails on the old ordering at 0.504 m after six 1 s windows. "
    "WHAT MOVED: every per-sigma outcome, most at the tight end -- sigma=0.02 P50 "
    "6.27 -> 4.25 m and the worst ratio 5.65x -> 3.83x. "
    "WHAT DID NOT MOVE (verified bit-identical against the v1 cache): the no-fusion baseline "
    "and its per-seed medians, the sigma grid, `worst_sigma_m` (0.02), `sigma_first_in_band_m` "
    "(0.20), `sigma_first_better_than_no_fusion_m` (0.30), `d2_mean_in_band`, "
    "`any_sigma_beats_no_fusion`, and every configuration scalar. The no-fusion arm is "
    "identical BY CONSTRUCTION -- it runs no increments -- and is the control that confines "
    "the delta to the cloning path. "
    "ONE VERDICT MOVED, and it is the one to read first: `sigma_harm_within_5pct_m` "
    "0.20 -> 0.30. In v1 that coincided with `sigma_first_in_band_m` and the coincidence was "
    "published as evidence; it does NOT hold in v2. It was always knife-edge -- v1's harm "
    "ratio at sigma=0.2 was 1.0085 against a <=1.05 rule -- so treat the two scalars as "
    "independent measurements that happened to agree once, and quote the MARGIN with them."
)

# The named scalars above are the FULL (book) arm's. The fast arm sweeps the same grid on 2
# short seeds, so its own crossovers sit elsewhere and neither of them moved in v2; saying so
# keeps the smoke-test cache from carrying the book cache's numbers as if they were its own.
if FAST:
    REPUBLISH_NOTE += (
        " THIS IS THE FAST (SMOKE-TEST) ARM: 2 seeds x 40 s, not the book's 5 x 120 s. No "
        "printed number reads it. Its own crossovers are coarser and BOTH held across the fix "
        "(in band 0.30, harm gone 0.50, unchanged); the 6.27/4.25/5.65x/3.83x and the "
        "0.20 -> 0.30 move quoted above belong to the FULL arm and must not be read off this "
        "cache."
    )

REPUBLISH_PROV = {
    "version": 2,
    "date": "2026-07-29",
    "kind": "versioned re-publish (not a re-run of the same code)",
    "delta_cause": ("clone-window lag in sim/tracker.py: the open-clone check ran before the "
                    "close-clone block, so back-to-back windows were anchored one sample late"),
    "fix_commit": "b26003a (sim/tracker.py + tests/test_motion.py)",
    "verdict_keys_bit_identical_to_v1": [
        "sigma_grid_m", "no_fusion_p50_m", "no_fusion_p90_m", "no_fusion_p50_per_seed_m",
        "worst_sigma_m", "sigma_first_in_band_m", "sigma_first_better_than_no_fusion_m",
        "d2_mean_in_band", "any_sigma_beats_no_fusion", "d2_band_halfwidth",
        "n_increments_per_sigma", "n_seeds", "duration_s", "warm_s", "window_s", "seed0",
        "span", "definitions",
    ],
    "verdict_key_that_MOVED": {
        "sigma_harm_within_5pct_m": {"v1": 0.20, "v2": 0.30},
        "consequence": ("the v1 coincidence between the sigma that comes into band and the "
                        "sigma at which the harm disappears does NOT survive; it sat 0.85 % "
                        "from its own threshold in v1"),
    },
    "arm": "FAST smoke-test (2 seeds x 40 s); no printed number reads it, and neither of its "
           "own crossovers moved" if FAST else "FULL book arm (5 seeds x 120 s)",
}

if FAST:
    # the fast arm's own crossovers both held, so claiming the full arm's move here would be
    # simply false in this file
    REPUBLISH_PROV["verdict_key_that_MOVED"] = {
        "none": "both fast-arm crossovers held across the fix (in band 0.30, harm gone 0.50)"}


# Current algorithm version; older numerical narratives remain historical only.
REPUBLISH_PROV = {
    "version": 3, "date": "2026-09-12",
    "causes": ["joint current-observation conditioning now updates historical position and attitude means using the prior cross covariance",
               "fixed externally supplied packet frame uses zero historical-attitude measurement Jacobian",
               "joint right-error covariance resets follow nominal injections, including current reset at increment closure"],
    "measurement_model": "C_w_n, z_m, R_m remain fixed; results are conditional on the supplied frame, not an estimated uncertain-anchor implementation",
    "historical_v2": REPUBLISH_PROV,
    "historical_v2_note": REPUBLISH_NOTE,
    "working_tree_sources": {str(p.relative_to(Path(__file__).resolve().parents[2])):
        hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [Path(__file__), Path(__file__).resolve().parent/'sim/tracker.py',
         Path(__file__).resolve().parent/'sim/attitude.py']},
}
REPUBLISH_NOTE = ("v3 (2026-09-12): joint historical means/covariance resets and fixed packet-frame Jacobian repaired. "
                  "Read current named arrays/headline numbers; historical v2 outcomes are preserved only in provenance history. "
                  "No tuning, measurement rotation, or model retraining accompanies this algorithm repair.")


def _yaw_of(quat):
    """Yaw of a body->NED quaternion: the window frame is gravity-aligned, so the
    anchor rotation is Rz(psi) and psi is all that is needed."""
    R = T.rotmat(quat)
    return float(np.arctan2(R[1, 0], R[0, 0]))


def _Rz(psi):
    c, s = np.cos(psi), np.sin(psi)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _perfect_increments(t, truth, sigma):
    """Non-overlapping 1 s windows tiling the route, each carrying the EXACT truth
    displacement expressed in that window's own gravity-aligned anchored frame, with
    an isotropic R of the given sigma. The filter holds one clone at a time, so the
    windows are contiguous rather than hopped."""
    pos = truth["pos"]
    quat = truth["quat"]
    incs = []
    starts = np.arange(FIRST_WINDOW_S, t[-1] - WINDOW_S, WINDOW_S)
    for a in starts:
        i = int(np.searchsorted(t, a))
        j = int(np.searchsorted(t, a + WINDOW_S))
        C = _Rz(_yaw_of(quat[i]))
        z = C.T @ (pos[j] - pos[i])
        incs.append(T.WindowIncrement(
            t_start=float(t[i]), t_end=float(t[j]), z_m=z,
            R_m=np.eye(3) * sigma ** 2, C_w_n=C,
            gate_chi2=None))          # see the module docstring: gating hides the harm
    return incs


def _run(t, gyr, acc, fixes, increments=None):
    q0 = T.init_attitude_ned(acc[0])
    return T.LooselyCoupledEKF(**CFG).run(
        t, gyr, acc, fixes, q0=q0, p0=fixes[0].pos_ned, v0=fixes[0].vel_ned,
        increments=increments)


def _errors(res, truth, t):
    """THE canonical scoring path for this cache -- one function, called by the
    baseline and by every sigma, so the two can never diverge (the two-evaluator
    defect). Full 3-D position error against the scenario truth, on the warm span."""
    e = np.linalg.norm(res.pos - truth["pos"], axis=1)
    return e[t > WARM_S]


CURRENT_DIAGNOSTIC_DEFINITIONS = {
    'gating': 'DISABLED on increments. frac_over_gate_16p27 reports the hypothetical fraction above chi2(3,0.999) from the same innovations; read the emitted fractions rather than presuming over-tight R causes rejection.',
    'consistency': 'Mean innovation Mahalanobis d^2 using the joint cloning covariance S, with assumed positive packet R. Actual injected packet noise is ZERO in this perfect-increment experiment, so a nominal chi2(3) expectation or band is only a reference and cannot certify statistical consistency. Sequential innovations may also be correlated.'}


def main():
    print(f"R-sweep on the synthetic route with a PERFECT increment "
          f"({N_SEEDS} seeds x {DURATION_S:.0f} s{', FAST' if FAST else ''})")

    base_err = []                                    # pooled warm errors, no fusion
    base_p50_seed = []
    sweep_err = {s: [] for s in SIGMA_GRID}          # pooled warm errors per sigma
    sweep_p50_seed = {s: [] for s in SIGMA_GRID}
    sweep_d2 = {s: [] for s in SIGMA_GRID}           # pooled increment d^2 per sigma
    n_inc_total = 0

    for k in range(N_SEEDS):
        seed = SEED0 + k
        t, gyr, acc, fixes, truth = T.simulate_tracker_scenario(
            duration_s=DURATION_S, seed=seed)
        e0 = _errors(_run(t, gyr, acc, fixes), truth, t)
        base_err.append(e0)
        base_p50_seed.append(float(np.percentile(e0, 50)))
        print(f"  seed {seed}: no fusion P50 {base_p50_seed[-1]:.3f} m", end="", flush=True)
        for s in SIGMA_GRID:
            incs = _perfect_increments(t, truth, s)
            res = _run(t, gyr, acc, fixes, increments=incs)
            e = _errors(res, truth, t)
            sweep_err[s].append(e)
            sweep_p50_seed[s].append(float(np.percentile(e, 50)))
            sweep_d2[s].append(np.asarray(res.inc_d2, float))
            if s == SIGMA_GRID[0]:
                n_inc_total += res.inc_applied
            print(f" | {s:g}: {sweep_p50_seed[s][-1]:.3f}", end="", flush=True)
        print()

    base_pool = np.concatenate(base_err)
    base_p50 = float(np.percentile(base_pool, 50))
    base_p90 = float(np.percentile(base_pool, 90))

    rows = []
    for s in SIGMA_GRID:
        pool = np.concatenate(sweep_err[s])
        d2 = np.concatenate(sweep_d2[s])
        n = int(d2.size)
        rows.append({
            "sigma_m": float(s),
            "p50_m": float(np.percentile(pool, 50)),
            "p90_m": float(np.percentile(pool, 90)),
            "p50_per_seed_m": [float(v) for v in sweep_p50_seed[s]],
            "ratio_vs_no_fusion": float(np.percentile(pool, 50)) / base_p50,
            "d2_mean": float(np.mean(d2)),
            "d2_median": float(np.median(d2)),
            "n_increments": n,
            # a mean of n samples of a 3-dof chi-square has variance 6/n; two of those
            # is the band inside which "consistent" is not distinguishable from 3
            "d2_mean_in_band": bool(abs(np.mean(d2) - 3.0) <= 2.0 * np.sqrt(6.0 / n)),
            "frac_over_gate_16p27": float(np.mean(d2 > 16.27)),
        })

    # Every row's improvement over not fusing, as its own published number. The chapter
    # prints one of these as a percentage ("only by seven percent"), and a printed number
    # must never be a subtraction a reader performs on two other keys.
    for r in rows:
        r["improvement_vs_no_fusion_frac"] = 1.0 - r["ratio_vs_no_fusion"]
    beats = [r for r in rows if r["ratio_vs_no_fusion"] < 1.0]
    best_row = min(rows, key=lambda r: r["p50_m"])

    band_halfwidth = 2.0 * np.sqrt(6.0 / rows[0]["n_increments"])
    in_band = [r for r in rows if r["d2_mean_in_band"]]
    better = [r for r in rows if r["p50_m"] < base_p50]
    # The crossover that always exists: the tightest sigma at which the damage has
    # gone away (within 5 % of the un-fused track). With fixes arriving at 1 Hz the
    # absolute measurements already pin position, so a relative increment has little
    # left to add -- its value shows up over an OUTAGE (sec:mm-case-study). What the
    # sweep measures here is how much an over-confident R can TAKE, and where that
    # stops.
    harmless = [r for r in rows if r["ratio_vs_no_fusion"] <= 1.05]
    worst = max(rows, key=lambda r: r["p50_m"])

    print(f"\n  no fusion at all: P50 {base_p50:.3f} m, P90 {base_p90:.3f} m "
          f"(pooled over {N_SEEDS} seeds, warm span t > {WARM_S:.0f} s)")
    print(f"  {'sigma m':>8}{'P50 m':>9}{'x no-fusion':>13}{'P90 m':>9}"
          f"{'d2 mean':>10}{'in band':>9}{'>gate':>8}")
    for r in rows:
        print(f"  {r['sigma_m']:>8.2f}{r['p50_m']:>9.3f}"
              f"{r['ratio_vs_no_fusion']:>12.2f}x{r['p90_m']:>9.3f}"
              f"{r['d2_mean']:>10.2f}{'yes' if r['d2_mean_in_band'] else 'NO':>9}"
              f"{100 * r['frac_over_gate_16p27']:>7.1f}%")
    print(f"  (3-dof d^2 is consistent at 3.00; band 3.00 +- {band_halfwidth:.2f} "
          f"on {rows[0]['n_increments']} increments)")

    print(f"\n  WORST: sigma {worst['sigma_m']:g} m -> P50 {worst['p50_m']:.3f} m, "
          f"{worst['ratio_vs_no_fusion']:.2f}x the no-fusion P50 "
          f"({base_p50:.3f} m) -- on a PERFECT increment")
    if in_band:
        print(f"  first sigma whose innovation statistic is IN BAND: "
              f"{in_band[0]['sigma_m']:g} m (d^2 mean {in_band[0]['d2_mean']:.2f})")
    if harmless:
        print(f"  first sigma within 5% of the no-fusion P50: "
              f"{harmless[0]['sigma_m']:g} m")
    if in_band and harmless:
        same = in_band[0]["sigma_m"] == harmless[0]["sigma_m"]
        print(f"  consistency and crossover {'COINCIDE' if same else 'DIFFER'}: "
              f"in band at {in_band[0]['sigma_m']:g} m, harmless at "
              f"{harmless[0]['sigma_m']:g} m")
    if better:
        print(f"  tightest sigma that actually BEATS not fusing: "
              f"{better[0]['sigma_m']:g} m (P50 {better[0]['p50_m']:.3f} m, "
              f"best of the grid {min(r['p50_m'] for r in rows):.3f} m)")
    else:
        print("  NO sigma beats not fusing at all: with 1 Hz fixes the absolute "
              "measurements already pin position, so even an EXACT relative "
              "increment has nothing left to add -- it earns its keep over an "
              "outage (sec:mm-case-study). Here R can only take.")

    arrays = {
        "span": (f"synthetic tracker scenario (sim.tracker.simulate_tracker_scenario), "
                 f"{N_SEEDS} seeds from {SEED0}, {DURATION_S:.0f} s each at 100 Hz IMU "
                 f"with 1 Hz fixes throughout (no outage). Position error is scored on "
                 f"the WARM span t > {WARM_S:.0f} s of every seed -- the cold-start "
                 f"transient is excluded -- and the per-sigma P50 is the percentile of "
                 f"the samples POOLED across seeds, not a median of per-seed P50s "
                 f"(both are published). The no-fusion baseline is the SAME filter on "
                 f"the SAME seeds and the same warm span, scored by the same function"),
        "definitions": json.dumps({
            "increment": "PERFECT: the truth displacement over each window, not a model "
                         "prediction. Across rows only R changes; outcomes still depend on the shared filter model, initialization and tuning",
            "increment_frame": "PERFECT: gravity-aligned Rz(psi) from the TRUTH course at "
                               "the window start. A deployed tracker supplies this yaw "
                               "itself and would add its own error -- deliberately absent "
                               "here so the sweep measures one thing",
            "windows": f"contiguous non-overlapping {WINDOW_S:g} s windows from "
                       f"{FIRST_WINDOW_S:g} s to the end of the route (the filter holds "
                       f"one clone at a time)",
            "R": "isotropic, R = sigma^2 I3; sigma is the swept quantity and nothing else "
                 "in the filter changes (Q and the fix R stay at the Ch6 tuning)",
            "gating": CURRENT_DIAGNOSTIC_DEFINITIONS['gating'],
            "metric": "3-D position error vs the scenario truth, P50/P90 over the warm span",
            "consistency": CURRENT_DIAGNOSTIC_DEFINITIONS['consistency'],
            "cloning": "fixed external packet frame: position blocks +C.T and -C.T, zero historical attitude block; full joint means/covariance conditioned by intervening fixes and matching right-error resets",
        }),
        # --- authoritative scalars: nothing downstream re-derives these ---------
        "sigma_grid_m": np.asarray(SIGMA_GRID, float),
        "p50_m": np.asarray([r["p50_m"] for r in rows], float),
        "p90_m": np.asarray([r["p90_m"] for r in rows], float),
        "ratio_vs_no_fusion": np.asarray([r["ratio_vs_no_fusion"] for r in rows], float),
        "d2_mean": np.asarray([r["d2_mean"] for r in rows], float),
        "d2_median": np.asarray([r["d2_median"] for r in rows], float),
        "d2_mean_in_band": np.asarray([r["d2_mean_in_band"] for r in rows], bool),
        "frac_over_gate_16p27": np.asarray([r["frac_over_gate_16p27"] for r in rows], float),
        "p50_per_seed_m": np.asarray([r["p50_per_seed_m"] for r in rows], float),
        "no_fusion_p50_m": np.float64(base_p50),
        "no_fusion_p90_m": np.float64(base_p90),
        "no_fusion_p50_per_seed_m": np.asarray(base_p50_seed, float),
        "worst_sigma_m": np.float64(worst["sigma_m"]),
        "worst_p50_m": np.float64(worst["p50_m"]),
        "worst_ratio_vs_no_fusion": np.float64(worst["ratio_vs_no_fusion"]),
        "sigma_first_in_band_m": np.float64(in_band[0]["sigma_m"] if in_band else np.nan),
        "sigma_first_better_than_no_fusion_m": np.float64(
            better[0]["sigma_m"] if better else np.nan),
        "sigma_harm_within_5pct_m": np.float64(
            harmless[0]["sigma_m"] if harmless else np.nan),
        "best_p50_m": np.float64(min(r["p50_m"] for r in rows)),
        # --- the improvement the chapter prints as a percentage, published as a number ---
        "improvement_vs_no_fusion_frac": np.asarray(
            [r["improvement_vs_no_fusion_frac"] for r in rows], float),
        "best_sigma_m": np.float64(best_row["sigma_m"]),
        "best_sigma_improvement_vs_no_fusion_frac": np.float64(
            best_row["improvement_vs_no_fusion_frac"]),
        # EVERY sigma that beats not fusing, not just the best one: the chapter's sentence
        # says "only sigma = 0.30 beat not fusing at all", and this key is what makes that
        # checkable rather than quotable
        "sigmas_beating_no_fusion_m": np.asarray([r["sigma_m"] for r in beats], float),
        "n_sigmas_beating_no_fusion": np.int64(len(beats)),
        "any_sigma_beats_no_fusion": bool(len(better) > 0),
        "d2_band_halfwidth": np.float64(band_halfwidth),
        "n_increments_per_sigma": np.int64(rows[0]["n_increments"]),
        "n_seeds": np.int64(N_SEEDS),
        "duration_s": np.float64(DURATION_S),
        "warm_s": np.float64(WARM_S),
        "window_s": np.float64(WINDOW_S),
        "seed0": np.int64(SEED0),
        "rows_json": json.dumps(rows, default=float),
    }
    for r in rows:
        tag = f"sigma{str(r['sigma_m']).replace('.', 'p')}"
        arrays[f"{tag}__p50_m"] = np.float64(r["p50_m"])
        arrays[f"{tag}__d2_mean"] = np.float64(r["d2_mean"])

    arrays["how_to_read"] = REPUBLISH_NOTE
    require_span(f"07_r_sweep{SUFFIX}", arrays)          # R4.18 at the mechanism
    np.savez(DATA_DIR / f"07_r_sweep{SUFFIX}.npz", **arrays)
    (DATA_DIR / f"07_r_sweep{SUFFIX}.prov.json").write_text(json.dumps({
        "figure": "sec:mm-integration R-sweep beat (R4.21(iv)); fills FILL(07_r_sweep)",
        "script": "book/code/07_r_sweep.py",
        "cached_arrays": f"book/figures/data/07_r_sweep{SUFFIX}.npz",
        "data_source": {
            "kind": "synthetic",
            "generator": "sim.tracker.simulate_tracker_scenario (Ch6 scenario)",
            "seeds": [SEED0 + k for k in range(N_SEEDS)],
            "span": str(arrays["span"]),
        },
        "definitions": json.loads(str(arrays["definitions"])),
        # HEADLINE NUMBERS so Ch8 prints from named keys, not from a relayed table.
        # Added after the v2 re-publish moved every magnitude on this grid: the sidecar
        # carried the republish NOTE but none of the moved VALUES, so the chapter's
        # owner could see that numbers had changed and not what they had changed to.
        "headline_numbers": {
            "sigma_grid_m": arrays["sigma_grid_m"].tolist(),
            "p50_m": arrays["p50_m"].tolist(),
            "ratio_vs_no_fusion": arrays["ratio_vs_no_fusion"].tolist(),
            "d2_mean": arrays["d2_mean"].tolist(),
            "no_fusion_p50_m": float(arrays["no_fusion_p50_m"]),
            "worst_sigma_m": float(arrays["worst_sigma_m"]),
            "worst_ratio_vs_no_fusion": float(arrays["worst_ratio_vs_no_fusion"]),
            "best_p50_m": float(arrays["best_p50_m"]),
            "sigma_first_in_band_m": float(arrays["sigma_first_in_band_m"]),
            "sigma_first_better_than_no_fusion_m": float(
                arrays["sigma_first_better_than_no_fusion_m"]),
            "sigma_harm_within_5pct_m": float(arrays["sigma_harm_within_5pct_m"]),
            "p50_per_seed_m_at_0p05": arrays["p50_per_seed_m"][1].tolist(),
            "n_seeds": int(arrays["n_seeds"]),
            # --- the printed percentage, as a number rather than a subtraction ---
            "p90_m": arrays["p90_m"].tolist(),
            "improvement_vs_no_fusion_frac": arrays["improvement_vs_no_fusion_frac"].tolist(),
            "best_sigma_m": float(arrays["best_sigma_m"]),
            "best_sigma_improvement_vs_no_fusion_frac": float(
                arrays["best_sigma_improvement_vs_no_fusion_frac"]),
            "sigmas_beating_no_fusion_m": arrays["sigmas_beating_no_fusion_m"].tolist(),
            "n_sigmas_beating_no_fusion": int(arrays["n_sigmas_beating_no_fusion"]),
            "estimator": ("sim.tracker.LooselyCoupledEKF at the Ch6 tuning, PERFECT truth "
                          "increments over contiguous 1 s windows, increment gate DISABLED; "
                          "only R changes across rows"),
            "metric": ("3-D position error vs scenario truth, P50/P90 of the samples POOLED "
                       "across seeds over the warm span; see `span` for the population"),
        },
        "headline_numbers_note": "Current v3 named results are authoritative. Older outcomes in historical_v2 are history, not claims about this re-emission. Coast/no-fusion controls contain no increments; exact array comparisons are recorded in the repair handoff.",
        "republish": REPUBLISH_PROV,
        "limits": [
            "SYNTHETIC route and a PERFECT increment: only R varies across rows; this is "
            "not a performance claim about any learned model",
            "the anchored frame uses the truth course, so a deployed tracker's heading "
            "error is excluded; no uncertain-frame deployment result is demonstrated",
            "one Q tuning (Ch6's); the sigma at which the crossover falls is specific to "
            "this scenario's dynamics and fix quality, the SHAPE is the result",
        ],
    }, indent=2))
    print(f"\nCached book/figures/data/07_r_sweep{SUFFIX}.npz")
    print("Done.")


if __name__ == "__main__":
    if '--metadata-only' in sys.argv:
        from diagnostic_metadata import refresh
        refresh(__file__,f'07_r_sweep{SUFFIX}',CURRENT_DIAGNOSTIC_DEFINITIONS)
    else:main()
