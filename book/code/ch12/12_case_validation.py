#!/usr/bin/env python3
"""Ch12 case study -- VALIDATION of the proposed fix on the SAME 36 starts.

MAESTRO RULING CH12-R5. The Ch12 case study is built on a real failure of the
book's own system: Ch10's `10_init_sweep` sweeps 36 initial-condition cells at 8
seeds each, and five of those cells contain at least one seed that never settles.
The chapter's A/B asks both arms of both models to diagnose it and to propose a
fix. THIS SCRIPT MEASURES WHETHER THE FIX ACTUALLY WORKS, on the estimator and not
on the transcript, so "the specialized arm led to better results" is a number.

Three arms, same 36 cells, same 8 seeds, same scenario, same evaluator:

  baseline      Ch10 as shipped. BIT-IDENTICAL to `10_init_sweep`
                (`test_ch12_case.py` asserts it against Ch10's own runner).
  fix_p0_floor  The chapter's own rule at the interface: never accept a position
                prior tighter than the accuracy its SOURCE declares. No truth.
  fix_adaptive  The truth-free online remedy: a sustained gate-rejection fraction
                triggers a bounded inflation of the position block, with
                hysteresis and a budget. The gate is never opened.

WHAT THIS SCRIPT WILL NOT DO. It will not report the adaptive arm's tuned policy
without the sweep that produced it: `policy_sensitivity` runs 4 policies x 3
covariance scopes on every failing cell and every number goes in the cache. The
first policy tried recovered 2 of 8 seeds on the street cell and the second
recovered 8 of 8, and a chapter about specialized agents proposing fixes cannot
publish only the tuning that worked.

Run:  python3 book/code/ch12/12_case_validation.py
      NVMT_FAST=1 ... for a 2-seed smoke run (writes `_fast`, never the real cache)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent          # book/code/ch12
CODE = HERE.parent                              # book/code
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(HERE / "case"))

from sim import cache                                            # noqa: E402
import case_core as C                                            # noqa: E402

FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""
NAME = f"12_case_validation{SUFFIX}"
ARM_ORDER = ["baseline", "fix_p0_floor", "fix_adaptive"]
NEES_DEFINITIONS = {
    'nees_cover_frac': 'Descriptive fraction of correlated (run,sample) pairs at t<=60s whose six-state full-marginal NEES lies in the nominal single-sample chi-square interval. It is not independent-trial coverage or a formal calibration verdict.',
    'cell_nees_ens_in_band_frac': 'Descriptive fraction of transient times for which the independent-seed ensemble mean full-marginal NEES lies in its n-seed chi-square reference band. Times are correlated; this time fraction is not an independent-ensemble confidence test.'}


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:                                            # pragma: no cover
        return "unknown"


def _pct(a, q):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(np.percentile(a, q)) if a.size else float("nan")


def _nan_median(a):
    a = np.asarray(a, float)
    return float(np.nanmedian(a)) if np.isfinite(a).any() else float("nan")


def compute(diagnostics_only=False):
    seeds = C.SEEDS[:2] if FAST else C.SEEDS
    dur = 90.0 if FAST else C.DURATION_S
    cells = C.CELLS
    n_s = len(seeds)
    lo1, hi1 = C.nees_bounds(1)              # single-sample 6-dof band
    loN, hiN = C.nees_bounds(n_s)            # ensemble band, Ch10's own form

    A: dict = {}
    A["cell_key"] = np.array([c.key for c in cells])
    A["cell_grid"] = np.array([c.grid for c in cells])
    A["cell_heading_err_deg"] = np.array([c.heading_err_deg for c in cells], float)
    A["cell_head_trust"] = np.array([c.head_trust for c in cells])
    A["cell_pos_tier"] = np.array([c.pos_tier for c in cells])
    A["cell_pos_trust"] = np.array([c.pos_trust for c in cells])
    A["cell_declared_radius_m"] = np.array([c.declared_pos_radius_m for c in cells], float)
    A["cell_told_pos_sigma_m"] = np.array([c.told_pos_sigma_m for c in cells], float)
    A["cell_told_head_sigma_deg"] = np.array([c.told_head_sigma_deg for c in cells], float)
    A["seeds"] = np.array(seeds, int)
    A["nees_band_single_lo"] = np.float64(lo1)
    A["nees_band_single_hi"] = np.float64(hi1)
    A["nees_band_ensemble_lo"] = np.float64(loN)
    A["nees_band_ensemble_hi"] = np.float64(hiN)

    failing_cells = []
    for arm in ARM_ORDER:
        print(f"\n=== ARM {arm} ({C.ARMS[arm].label}) ===")
        n_never = np.zeros(len(cells))
        settle_med = np.zeros(len(cells))
        warm_med = np.zeros(len(cells))
        rej_med = np.zeros(len(cells))
        head_med = np.zeros(len(cells))
        p60_med = np.zeros(len(cells))
        p120_med = np.zeros(len(cells))
        cover_cell = np.zeros(len(cells))
        ens_in_band = np.zeros(len(cells))
        n_infl = np.zeros(len(cells))
        run_p60, run_p120, run_settled = [], [], []
        # PUBLISH THE INDEX, DO NOT MAKE AN AUDITOR DERIVE IT. The run arrays are
        # cell-major with `n_s` seeds per cell, so run i belongs to cell i // n_s --
        # exactly derivable and still arguable. ml-ai-expert's brief asks for per-start
        # numbers rather than pooled ones, and a per-start array nobody can attribute
        # to a start is a pooled array with more elements.
        run_cell_ix, run_seed = [], []
        cover_num = cover_den = 0

        for ci, cell in enumerate(cells):
            runs = [C.run_scored_cell_seed(cell, s, arm, duration_s=dur) for s in seeds]
            settle = np.array([r["settle_s"] for r in runs], float)
            n_never[ci] = float(np.isnan(settle).sum())
            settle_med[ci] = _nan_median(settle)
            warm_med[ci] = _nan_median([r["warm_p50_m"] for r in runs])
            rej_med[ci] = _nan_median([r["frac_rejected_transient"] for r in runs])
            head_med[ci] = _nan_median([r["head_err_deg_final"] for r in runs])
            p60 = np.array([r["perr_at_60s_m"] for r in runs], float)
            p120 = np.array([r["perr_at_120s_m"] for r in runs], float)
            p60_med[ci], p120_med[ci] = _nan_median(p60), _nan_median(p120)
            n_infl[ci] = float(np.mean([len(r["_inflation_times"]) for r in runs]))
            run_p60 += list(p60); run_p120 += list(p120)
            run_settled += list(np.isfinite(settle))
            run_cell_ix += [ci] * len(seeds); run_seed += list(seeds)

            # NEES: per-sample coverage over the transient, pooled over seeds, AND
            # the ensemble-mean curve against the n-seed band (Ch10's own form).
            t = runs[0]["_t"]
            m = min(len(r["_nees6"]) for r in runs)
            tt = np.asarray(runs[0]["_t"], float)[:m]
            keep = tt <= C.M.TRANSIENT_S
            stack = np.stack([r["_nees6"][:m] for r in runs])
            samp = stack[:, keep]
            cover_cell[ci] = float(((samp >= lo1) & (samp <= hi1)).mean())
            cover_num += int(((samp >= lo1) & (samp <= hi1)).sum()); cover_den += samp.size
            ens = stack.mean(0)[keep]
            ens_in_band[ci] = float(((ens >= loN) & (ens <= hiN)).mean())
            if arm == "baseline" and n_never[ci] > 0:
                failing_cells.append(cell)
            print(f"  {cell.key:44s} never {int(n_never[ci])}/{n_s}  "
                  f"warm_p50 {warm_med[ci]:11.2f}  p60 {p60_med[ci]:10.2f}  "
                  f"rej {rej_med[ci]:.3f}  cover {cover_cell[ci]:.3f}")

        for nm, v in (("cell_n_never_settled", n_never),
                      ("cell_settle_s_median", settle_med),
                      ("cell_warm_p50_m_median", warm_med),
                      ("cell_frac_rejected_transient_median", rej_med),
                      ("cell_head_err_deg_final_median", head_med),
                      ("cell_perr_at_60s_m_median", p60_med),
                      ("cell_perr_at_120s_m_median", p120_med),
                      ("cell_nees_cover_frac", cover_cell),
                      ("cell_nees_ens_in_band_frac", ens_in_band),
                      ("cell_mean_n_inflations", n_infl)):
            A[f"{arm}__{nm}"] = v
        A[f"{arm}__run_perr_at_60s_m"] = np.array(run_p60, float)
        A[f"{arm}__run_perr_at_120s_m"] = np.array(run_p120, float)
        A[f"{arm}__run_settled"] = np.array(run_settled, bool)
        A[f"{arm}__run_cell_index"] = np.array(run_cell_ix, int)
        A[f"{arm}__run_seed"] = np.array(run_seed, int)
        assert len(run_cell_ix) == len(run_p60) == len(cells) * n_s

        n_runs = len(run_settled)
        h = {
            "n_cells": float(len(cells)),
            "n_seeds": float(n_s),
            "n_runs": float(n_runs),
            "n_runs_recovered": float(np.sum(run_settled)),
            "n_runs_never_settled": float(n_runs - np.sum(run_settled)),
            "n_cells_with_a_never_settling_seed": float((n_never > 0).sum()),
            "perr_p50_at_60s_m": _pct(run_p60, 50),
            "perr_p90_at_60s_m": _pct(run_p60, 90),
            "perr_p95_at_60s_m": _pct(run_p60, 95),
            "perr_p50_at_120s_m": _pct(run_p120, 50),
            "perr_p90_at_120s_m": _pct(run_p120, 90),
            "perr_p95_at_120s_m": _pct(run_p120, 95),
            "nees_cover_frac": cover_num / max(cover_den, 1),
            "nees_ens_in_band_frac_median": float(np.median(ens_in_band)),
            "frac_rejected_transient_median_over_cells": float(np.nanmedian(rej_med)),
        }
        for k, v in h.items():
            A[f"headline__{arm}__{k}"] = np.float64(v)
        print(f"  -> recovered {h['n_runs_recovered']:.0f}/{n_runs}  "
              f"P50@60s {h['perr_p50_at_60s_m']:.2f} m  P95@60s {h['perr_p95_at_60s_m']:.2f} m")

    # ---------------- per-start deltas: did the fix make anything WORSE? ----
    # ml-ai-expert's brief asks that a start made worse be as visible as one improved.
    # A remedy is a change to every start, not only to the broken ones, and a fix that
    # cures five cells while quietly degrading thirty is not an improvement. So the
    # degradation is COUNTED here rather than left for a reader to notice its absence.
    base60 = A["baseline__run_perr_at_60s_m"]
    base120 = A["baseline__run_perr_at_120s_m"]
    for arm in ARM_ORDER[1:]:
        for tag, b in (("60s", base60), ("120s", base120)):
            d = A[f"{arm}__run_perr_at_{tag}_m"] - b
            A[f"{arm}__run_perr_delta_at_{tag}_m"] = d
            rel = d / np.maximum(b, 1e-9)
            worse = (d > 0.5) & (rel > 0.10)     # both absolute and relative, so a
            A[f"headline__{arm}__n_runs_worse_at_{tag}"] = np.float64(worse.sum())
            A[f"headline__{arm}__worst_degradation_at_{tag}_m"] = np.float64(
                float(d.max()) if d.size else float("nan"))
            A[f"headline__{arm}__n_runs_better_at_{tag}"] = np.float64(
                int(((-d > 0.5) & (-rel > 0.10)).sum()))
            print(f"  {arm} at {tag}: {int(worse.sum())} runs worse, "
                  f"worst degradation {float(d.max()):.2f} m")

    # ---------------- the HEADING LIMIT, as its own headline key ------------
    # ml-ai-expert refused to retype a range out of a message, correctly, and would
    # not print it while it existed only in prose. It is a published number now.
    # THE POPULATION IS PART OF THE NUMBER: figure agent found that "the three grid C
    # rows" and "grid C" are different sets (3 failing cells inside a 9-cell grid) and
    # that the two happen to coincide for one arm and not for another, which is exactly
    # how a range gets quoted under the wrong span. Both are published, per arm.
    gridC = A["cell_grid"] == "C"
    failing = A["baseline__cell_n_never_settled"] > 0
    gridC_failing = gridC & failing
    A["headline__n_gridC_cells"] = np.float64(int(gridC.sum()))
    A["headline__n_gridC_failing_cells"] = np.float64(int(gridC_failing.sum()))
    for arm in ARM_ORDER:
        h = A[f"{arm}__cell_head_err_deg_final_median"]
        # THREE populations, not two. `failing` is ALL FIVE cells that contain a
        # non-settling seed; `gridC_failing` is the THREE of them at a half turn. Both
        # get called "the failing set" in conversation and they behave differently:
        # over the three, every arm shows exactly two distinct heading outcomes; over
        # the five, every arm shows four. A claim proved on the three and stated of the
        # five is wrong, and neither min/max pair reveals the substitution -- so the
        # five-cell set is published rather than left to be derived.
        for tag, mask in (("failing", failing),
                          ("gridC_failing", gridC_failing), ("gridC_all", gridC)):
            v = h[mask]
            A[f"headline__{arm}__{tag}_head_err_deg_final_median_min"] = np.float64(float(np.nanmin(v)))
            A[f"headline__{arm}__{tag}_head_err_deg_final_median_max"] = np.float64(float(np.nanmax(v)))
            # HOW MANY DISTINCT VALUES ARE BEHIND THE RANGE. A range over nine labels
            # that has two values is a PAIR, and it reads as a spread. Under
            # `fix_p0_floor` grid C collapses exactly that way: flooring the position
            # prior at the city radius maps all three position-trust settings onto one
            # (max(1, 2000) = max(2000, 2000) = 2000), and at a 180 deg heading error
            # the matched prior IS 180, so the heading axis has two levels and not
            # three. Nine cells, two experiments. Counting is a claim, so it is a key.
            u = np.unique(np.round(v[np.isfinite(v)], 9))
            A[f"headline__{arm}__{tag}_head_err_deg_final_median_n_distinct"] = np.float64(len(u))
            A[f"headline__{arm}__{tag}_n_cells"] = np.float64(int(mask.sum()))
            print(f"  heading limit {arm:14s} {tag:14s} "
                  f"{float(np.nanmin(v)):.3f} - {float(np.nanmax(v)):.3f} deg  "
                  f"(n_cells={int(mask.sum())}, n_DISTINCT={len(u)})")

    if diagnostics_only:
        return A  # Existing policy-search results are retained, never searched again.

    # ---------------- the policy sensitivity grid ---------------------------
    print(f"\n=== POLICY SENSITIVITY ({len(failing_cells)} failing cells x "
          f"{len(C.POLICY_GRID)} policies x {len(C.SCOPE_GRID)} scopes) ===")
    # HOW MANY OF THOSE RUNS ARE INDEPENDENT. Two of the five failing cells are
    # identical by construction (Ch10 flags it: at a 180 deg heading error the matched
    # heading prior IS the widest one), so a policy row that reports 40 runs is
    # reporting 32 distinct outcomes with 8 of them counted twice. "40 of 40 recovered"
    # is true and overstates its own resolution, which is the same defect as a range
    # over nine cells holding two values -- a COUNT OF RUNS IS NOT A COUNT OF
    # INDEPENDENT EXPERIMENTS, and nothing in the count says which it is.
    _fail_ident = [(round(float(A["cell_declared_radius_m"][i]), 6),
                    round(float(A["cell_told_pos_sigma_m"][i]), 6),
                    round(float(A["cell_heading_err_deg"][i]), 6),
                    round(float(A["cell_told_head_sigma_deg"][i]), 6))
                   for i in np.where(failing)[0]]
    n_distinct_cfg = len(set(_fail_ident))
    A["headline__n_failing_cells"] = np.float64(len(_fail_ident))
    A["headline__n_failing_cells_distinct"] = np.float64(n_distinct_cfg)
    print(f"  failing cells {len(_fail_ident)}, DISTINCT configurations {n_distinct_cfg} "
          f"(two are identical by construction)")

    grid = []
    for pi, pol in enumerate(C.POLICY_GRID):
        for sname, scope in C.SCOPE_GRID.items():
            n_ok = n_tot = 0
            warms = []
            for cell in failing_cells:
                for s in seeds:
                    r = C.run_cell_seed_policy(cell, s, pol, scope, duration_s=dur)
                    n_tot += 1
                    n_ok += int(np.isfinite(r["settle_s"]))
                    warms.append(r["warm_p50_m"])
            row = dict(pol, scope=sname, policy_index=pi,
                       n_runs=n_tot, n_recovered=n_ok,
                       n_distinct_runs=n_distinct_cfg * len(seeds),
                       n_distinct_configurations=n_distinct_cfg,
                       warm_p50_m_median=_nan_median(warms),
                       is_shipped_default=(
                           sname == "pos"
                           and pol["trigger_window_fixes"] == 5
                           and pol["inflate_sigma_factor"] == 10.0))
            grid.append(row)
            print(f"  win{pol['trigger_window_fixes']:>2} k{pol['inflate_sigma_factor']:>5.0f} "
                  f"hys{pol['hysteresis_s']:>4.1f} scope {sname:13s} -> "
                  f"{n_ok:3d}/{n_tot:3d} recovered, warm_p50 med {row['warm_p50_m_median']:12.2f}")
    A["policy_sensitivity_json"] = json.dumps(grid)
    A["failing_cells_json"] = json.dumps([c.key for c in failing_cells])
    A["headline__n_failing_cells_baseline"] = np.float64(len(failing_cells))

    # ---------------- span, definitions, how_to_read ------------------------
    A["span"] = (
        f"Ch10's synthetic init sweep, RE-RUN IN FULL: {len(cells)} initial-condition "
        f"cells (grid A 12 + grid B 15 + grid C 9, derived from 10_init_sweep's own "
        f"grids) x {n_s} seeds ({seeds[0]}..{seeds[-1]}), {dur:.0f} s per run, one shared "
        f"seed set across every cell so two cells differ only in their initial "
        f"condition. THREE ARMS over that same population. The policy-sensitivity "
        f"block is a SUBSET: the {len(failing_cells)} cells that contain a "
        f"never-settling seed under the baseline arm, at the same seeds.")
    A["definitions"] = json.dumps({
        "settle_s": "Ch10's definition, imported not re-implemented: horizontal error "
                    "< 5 m AND reported position 1-sigma < 10 m, both held 30 s. NaN = "
                    "never settled within the record.",
        "recovered": "a RUN (one cell, one seed) whose settle_s is finite. "
                     "n_runs_recovered counts runs, not cells.",
        "perr_at_60s_m / perr_at_120s_m": "horizontal error at the nearest 100 Hz "
                    "sample to that instant, per run. Percentiles are over the pooled "
                    "population of all cells x seeds, so they describe the SWEEP, not a "
                    "device: 31 of 36 cells are healthy under every arm and dominate the "
                    "median.",
        "nees_cover_frac": NEES_DEFINITIONS['nees_cover_frac'],
        "cell_nees_ens_in_band_frac": NEES_DEFINITIONS['cell_nees_ens_in_band_frac'],
        "declared_radius_m": "the accuracy radius the PRIOR SOURCE reports about itself "
                    "(Ch10's tier radius). It is not ground truth and a shipped device "
                    "has it at boot; fix_p0_floor uses only this.",
        "told_pos_sigma_m": "the position 1-sigma the filter is actually given.",
    })
    A["how_to_read"] = (
        "(1) THE POPULATION IS THE SWEEP, NOT A PRODUCT. Pooled percentiles run over "
        "all 36 cells, and 31 of them never fail under any arm, so a pooled P50 barely "
        "moves between arms even when the failure is completely cured. Read "
        "`n_runs_recovered` and the per-cell rows for the effect; read P95 for the tail. "
        "A P50 quoted alone from this cache understates the fix by construction.\n"
        "(2) THE BASELINE ARM IS CH10, NOT A REIMPLEMENTATION OF IT. It is asserted "
        "bit-identical to `10_init_sweep.run_synth_cell` in tests/test_ch12_case.py. If "
        "that test fails, nothing in this cache is comparable to Ch10 and none of it "
        "should be printed.\n"
        "(3) `fix_p0_floor` ON GRID B REPRODUCES CH10'S OWN `honest` CELLS EXACTLY, "
        "because flooring an over-confident prior at the declared radius IS the honest "
        "prior there. That is a cross-check, not a new measurement; the new measurement "
        "is grid C, where the position prior is fixed and a half-turn heading error is "
        "not.\n"
        "(4) NEITHER FIX TOUCHES HEADING, ON PURPOSE. Ch10 measures that a half-turn "
        "heading error is an AMBIGUITY and not a covariance problem: with the gate "
        "disabled the position comes back under two metres while the final heading error "
        "is 127 degrees. Read `cell_head_err_deg_final_median` on the grid C rows as the "
        "bound on what a covariance remedy can buy, never as a failure of the fix.\n"
        "(5) THE ADAPTIVE ARM'S POLICY WAS SELECTED ON THIS DATA and the selection is "
        "published as `policy_sensitivity_json`. The shipped default is one row of that "
        "grid, flagged `is_shipped_default`. The grid's own finding is the useful one: "
        "the remedy is time-critical, and the first policy tried (a 10-fix window, 10 s "
        "of hysteresis) is already too late on most seeds.\n"
        "(6) EVERY RUN IS ATTRIBUTABLE. `<arm>__run_cell_index` and `<arm>__run_seed` "
        "index the 288-long run arrays back to `cell_key` and to the seed, so a "
        "per-start comparison is a lookup rather than an assumption about ordering. "
        "The three arms share the cell order and the seed order, so run i of one arm "
        "and run i of another are the SAME start.\n"
        "(7) THE DEGRADATION IS COUNTED, NOT ASSUMED ABSENT. "
        "`headline__<arm>__n_runs_worse_at_*` counts starts the fix made worse by more "
        "than 0.5 m AND more than 10 %, both thresholds, so neither a sub-metre "
        "wobble nor a large relative move on a tiny error is counted as harm. "
        "`worst_degradation_at_*_m` is the single worst start, unfiltered.\n"
        "(9) THE HEADING LIMIT IS A RANGE OVER A NAMED SET, PER ARM. "
        "`headline__<arm>__gridC_failing_head_err_deg_final_median_{min,max}` runs over "
        "the THREE grid C cells that contain a non-settling seed; "
        "`..._gridC_all_...` runs over all NINE grid C cells. They coincide for "
        "`fix_p0_floor` and differ for `fix_adaptive`, so quoting one range under the "
        "other's name is wrong for one arm and right for the other, which is the worst "
        "case. Name the arm and the set in the same sentence as the number.\n"
        "(8b) A COUNT OF RUNS IS NOT A COUNT OF INDEPENDENT EXPERIMENTS. The policy "
        "grid's `n_runs` = 40 is 5 failing cells x 8 seeds, but only "
        "`n_distinct_configurations` = 4 of those cells differ: two are identical by "
        "construction, so `n_distinct_runs` = 32 and 8 of the 40 are a bit-identical "
        "repeat of another 8. '40 of 40 recovered' is true and overstates its "
        "resolution. Same defect as a range over nine cells holding two values.\n"
        "(9a) THERE ARE THREE POPULATIONS HERE AND TWO OF THEM ARE CALLED 'THE FAILING "
        "SET'. `failing` = all FIVE cells with a non-settling seed; `gridC_failing` = "
        "the THREE of those at a 180 deg heading error; `gridC_all` = all NINE half-turn "
        "cells. Over the three, every arm shows exactly TWO distinct heading outcomes; "
        "over the five, every arm shows FOUR. A statement proved on the three and made "
        "about the five is false, and the min/max pair looks the same either way.\n"
        "(9b) AND READ `..._n_distinct` BEFORE QUOTING ANY OF THOSE RANGES. Grid C has "
        "nine cells but not nine experiments: under `fix_p0_floor` the position-trust "
        "axis collapses (flooring at the city radius maps 1 m and 2000 m onto the same "
        "2000 m) and at a 180 deg heading error the matched prior IS 180 deg, so that "
        "range spans exactly TWO distinct values, each repeated. `baseline` and "
        "`fix_adaptive` span four. A range quoted as though it were a spread over nine "
        "configurations overstates its own resolution, and nothing in the min/max pair "
        "reveals it.\n"
        "(10) `cell_mean_n_inflations` IS THE FALSE-TRIGGER CHECK. On the 31 healthy "
        "cells it should be 0: an adaptive remedy that fires on a healthy start has "
        "bought a visible position jump for nothing (Ch10's re-init BUDGET argument).")
    A["kind"] = "synthetic"
    A["data_source"] = json.dumps({
        "kind": "synthetic",
        "generator": "sim.tracker.simulate_tracker_scenario via "
                     "book/code/ch10/10_init_sweep.py::_synthetic",
        "licence": "MIT (this repository's own code)",
        "note": "Documented model, not measured. Ch10 runs the same scenario; this "
                "cache re-runs it under remedy arms and adds nothing to the scenario.",
    })
    A["seed"] = np.int64(C.M.SEED)
    A["script"] = "book/code/ch12/12_case_validation.py"
    A["figure"] = "fig:sa-case"   # ml-ai-expert's label; adopted, never forked
    A["git_commit"] = _git()
    return A


def main():
    refresh = '--diagnostics-only' in sys.argv
    if refresh:
        import hashlib
        import evaluation_cache
        source=HERE.parents[1]/'figures/data'/f'{NAME}.npz'
        old=np.load(source,allow_pickle=False);arrays={k:old[k] for k in old.files}
        prior_sha=hashlib.sha256(source.read_bytes()).hexdigest()
        fresh=compute(diagnostics_only=True)
        # Optional covariance logging must preserve every state/accuracy/control.
        for k,v in fresh.items():
            if k in arrays and 'nees' not in k and np.asarray(v).dtype.kind not in 'USO':
                np.testing.assert_array_equal(v,arrays[k],err_msg=f'non-diagnostic control changed: {k}')
        arrays.update(fresh)
        definitions=json.loads(str(arrays['definitions']))
        definitions.update(NEES_DEFINITIONS)
        definitions['nees_full_marginal']='Six-state error and full 6x6 position-velocity marginal at the same output epoch. Single-sample/time fractions are descriptive over correlated times, not independent ensemble coverage.'
        arrays['definitions']=json.dumps(definitions)
        arrays['diagnostic_evaluation_version']='full_marginal_v2'
        arrays['diagnostic_evaluation_manifest']=json.dumps({'input_cache_sha256':prior_sha,
            'scientific_sources':evaluation_cache.source_versions(),
            'producer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'reuse':'Existing policy sensitivity and all non-diagnostic experiments retained; no policy search or proposals rerun.'})
        arrays['span']=str(arrays['span']).split(' Diagnostic refresh:')[0]+' Diagnostic refresh: full-marginal NEES; same starts/seeds/configurations, existing policy experiments retained.'
        cache.require_span(NAME,arrays);cache.DATA_DIR.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(cache.DATA_DIR/f'{NAME}.npz',**arrays)
    else:
        arrays = cache.cache(NAME, compute)
    headline = {k: float(v) for k, v in arrays.items() if k.startswith("headline__")}
    prov = {
        "script": "book/code/ch12/12_case_validation.py",
        "shared_module": "book/code/ch12/case/case_core.py",
        "upstream": "book/code/ch10/10_init_sweep.py (imported; its grids, its "
                    "evaluator, its settle definition)",
        "ruling": "MAESTRO RULING CH12-R5",
        "data_source": json.loads(str(arrays["data_source"])),
        "kind": str(arrays["kind"]),
        "seed": int(arrays["seed"]),
        "span": str(arrays["span"]),
        "definitions": json.loads(str(arrays["definitions"])),
        "how_to_read": str(arrays["how_to_read"]),
        "arms": {k: {"label": v.label, "how": v.how} for k, v in C.ARMS.items()},
        "failing_cells": json.loads(str(arrays["failing_cells_json"])),
        "policy_sensitivity": json.loads(str(arrays["policy_sensitivity_json"])),
        "headline_numbers": headline,
        "git_commit": str(arrays["git_commit"]),
    }
    if refresh:
        prov['diagnostic_evaluation_version']='full_marginal_v2'
        prov['diagnostic_evaluation_manifest']=json.loads(str(arrays['diagnostic_evaluation_manifest']))
    (cache.DATA_DIR / f"{NAME}.prov.json").write_text(json.dumps(prov, indent=1))
    print(f"\nCached {cache.DATA_DIR / NAME}.npz ({len(arrays)} keys)")
    print(f"Cached {cache.DATA_DIR / NAME}.prov.json")
    print("\nHEADLINE SCALARS:")
    for k, v in headline.items():
        print(f"   {k:70s} {v}")


if __name__ == "__main__":
    main()
