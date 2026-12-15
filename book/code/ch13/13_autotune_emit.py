#!/usr/bin/env python3
"""Ch13 FOURTH ARM -- THE ONE AUTHORITATIVE `13_autotune` EMISSION.

    python3 book/code/ch13/13_autotune_emit.py

Reads, never re-runs: the three arm checkpoints under `book/code/ch13/autotune/*.jsonl`, the
held-out gate verdicts in `autotune/holdout_gate.json`, the shared-baseline keys from the partial
that `13_autotune.py` wrote during the search, and the surrogate constants from
`13_autotune.py` itself. Writes `book/figures/data/13_autotune.npz` + sidecar.

⚠ WHY THIS IS A SEPARATE SCRIPT FROM THE RUNNER, AND THE TWO-WRITER HAZARD IT LEAVES.
`13_autotune.py` (coder-expert's) both SEARCHES and EMITS, and it emitted a partial mid-wave --
before the widened arm existed and before any candidate had faced the gate. Under CH13-R2 R11 the
emission is mine, so this file is the sole authoritative writer and overwrites that partial. The
hazard that remains is real and is not mine to close: **a future `13_autotune.py` run without
`--no-emit` will overwrite this cache with a search-only view that has no gate verdicts in it.**
Recommended to its owner: make `--no-emit` the default. Recorded here because a hazard that lives
only in a message is the failure mode this chapter is about.

WHAT THE ARM SHOWS, and the honest ordering is not the flattering one:
  1. My PRE-REGISTERED PREDICTION WAS CONFIRMED: all three tuner winners FAIL the frozen gate on
     the six held-out seeds. It is left verbatim in `autotune_objective.py` with its outcome
     appended -- a prediction is a RECORD, not a claim to be corrected.
  2. A classical tuner DID repair the defect where I predicted it could not (that earlier
     prediction was REFUTED, and is also left standing with its outcome).
  3. The objective is nearly blind: across the ten best evaluations of the widened arm the cost
     spans 0.102 % while the position error spans 260.7 %.
  4. Every one of the five candidates ever proposed for this defect -- two by the loop, three by
     the tuner -- FAILS the gate. Four different repairs, none shippable.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
for _p in (str(HERE), str(CODE), str(HERE/'loop')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim.cache import DATA_DIR, require_span  # noqa: E402
from prov import write_sidecar, git_commit                        # noqa: E402
import autotune_objective as OBJ                                  # noqa: E402
import diagnostic_version as DV                                  # noqa: E402

NAME = "13_autotune"
OBJ_BASELINE_ARM = "process_only"
RUNS = HERE / "autotune"
GATE_JSON = RUNS / "holdout_gate.json"
PARTIAL = DATA_DIR / f"{NAME}.npz"


def _runner_constants() -> dict:
    """Surrogate specifics READ from the runner, never retyped, so the disclosure cannot drift
    from the search that produced the numbers."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_rt", HERE / "13_autotune.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return {"seed": int(m.SEED), "n_initial": int(m.N_INITIAL),
            "n_acq_candidates": int(m.N_ACQ_CANDIDATES),
            "baseline_arm": str(m.BASELINE_ARM),
            "kernel": "RBF, zero-mean GP on centred observations, fixed jitter",
            "lengthscale": "chosen by marginal likelihood over an eight-value grid",
            "acquisition": "expected improvement for minimisation, declared xi"}


def compute(diagnostic_version=None) -> dict:
    A: dict = {}
    gate_path=RUNS/'holdout_gate_full_marginal_v2.json' if diagnostic_version else GATE_JSON
    gate = json.loads(gate_path.read_text())
    manifest=None
    if diagnostic_version:
        assert gate['evaluation_version']==diagnostic_version
        DV.verify_manifest(gate['evaluation_manifest'])
        manifest=DV.begin('autotune_current_view',
            [Path(__file__),HERE/'prov.py',gate_path,GATE_JSON]+list(RUNS.glob('*.jsonl')),
            cycle='w1-001')
        A['evaluation_version']=diagnostic_version
        A['evaluation_manifest_json']=json.dumps(manifest)
        A['gate_evaluation_manifest_json']=json.dumps(gate['evaluation_manifest'])
        A['historical_search_note']='Original optimizer evaluations and winner selection retained; only existing winners are reevaluated under the revised scorer.'
    rows = {p.stem: [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
            for p in sorted(RUNS.glob("*.jsonl"))}
    arms = sorted(rows)

    # ---- per evaluation -------------------------------------------------
    ea, ei, ec, ej, e95, e50, en, ew = [], [], [], [], [], [], [], []
    for arm in arms:
        for i, r in enumerate(rows[arm]):
            ea.append(arm); ei.append(i)
            ec.append(r["cost"]); ej.append(r["cost_raw_J"])
            e95.append(r["perr_p95_at_120s_m"]); e50.append(r["perr_p50_at_120s_m"])
            en.append(r["n_never_settled"]); ew.append(json.dumps(r["params"], sort_keys=True))
    A["eval_arm"] = np.array(ea); A["eval_index"] = np.array(ei, int)
    A["eval_cost"] = np.array(ec, float); A["eval_cost_raw_J"] = np.array(ej, float)
    A["eval_perr_p95_at_120s_m"] = np.array(e95, float)
    A["eval_perr_p50_at_120s_m"] = np.array(e50, float)
    A["eval_n_never_settled"] = np.array(en, int)
    A["eval_params_json"] = np.array(ew)

    # ---- per arm --------------------------------------------------------
    A["arm_names"] = np.array(arms)
    A["headline__n_arms"] = np.float64(len(arms))
    A["headline__winsor_limit"] = np.float64(rows[arms[0]][0]["winsor_limit"])
    A["headline__objective_seeds"] = np.array(gate["objective_seeds"], int)
    A["headline__holdout_seeds"] = np.array(gate["holdout_seeds"], int)
    A["headline__n_holdout_starts"] = np.float64(gate["n_starts"])

    for arm in arms:
        best = min(rows[arm], key=lambda r: r["cost"])
        pre = f"headline__{arm}__"
        A[pre + "best_cost"] = np.float64(best["cost"])
        A[pre + "best_cost_raw_J"] = np.float64(best["cost_raw_J"])
        A[pre + "best_params_json"] = json.dumps(best["params"], sort_keys=True)
        A[pre + "n_evals"] = np.float64(len(rows[arm]))
        A[pre + "best_perr_p95_at_120s_m"] = np.float64(best["perr_p95_at_120s_m"])
        A[pre + "best_n_never_settled"] = np.float64(best["n_never_settled"])
        # BOX POSITION IN LOG SPACE, with its threshold named. Measured in the arm's OWN box and,
        # for the widened arm, ALSO in the narrow one -- which is the positional readout.
        pos = OBJ.box_position(arm, best["params"])
        A[pre + "best_box_position_json"] = json.dumps({k: round(v, 6) for k, v in pos.items()})
        A[pre + "n_params_at_wall"] = np.float64(OBJ.n_at_wall(arm, best["params"]))
        A[pre + "n_params_at_wall_threshold"] = np.float64(0.95)
        if arm.startswith("process_only"):
            narrow = OBJ.box_position("process_only", best["params"])
            A[pre + "best_box_position_in_narrow_json"] = json.dumps(
                {k: round(v, 6) for k, v in narrow.items()})
            A[pre + "optimum_left_the_narrow_box"] = np.bool_(any(v > 1.0 for v in narrow.values()))
            A[pre + "params_outside_the_narrow_box"] = json.dumps(
                sorted(k for k, v in narrow.items() if v > 1.0))

    # ---- per-evaluation diagnostics from the runner, CARRIED not dropped --
    # The key-diff against the partial caught me dropping nine keys, three of them here. A cache
    # that REPLACES another must carry forward everything the other had or say why not: an
    # authoritative emission that quietly loses keys is a regression wearing an upgrade's name.
    for src, dst in (("n_anis_winsorized", "eval_n_anis_winsorized"),
                     ("wall_s", "eval_wall_s"), ("how", "eval_how")):
        vals = [r.get(src) for arm in arms for r in rows[arm]]
        if all(v is not None for v in vals):
            A[dst] = np.array(vals) if src == "how" else np.array(vals, float)

    # ---- shared baseline, DERIVED FROM THE CHECKPOINTS, NOT FROM THE CACHE ----
    # ⚠ AN EMITTER MUST NOT READ THE ARTIFACT IT WRITES. My first version pulled the baseline keys
    # out of the partial at `PARTIAL`, which this script then OVERWRITES -- so the second run read
    # its own previous output and a third would have been reading a copy of a copy, with the values
    # vanishing silently the first time anyone deleted the cache. Same defect class as CH12-R7a's
    # "shipped column reading the live grader": a self-referential source looks stable precisely
    # because it is circular.
    # The baseline needs no cache: `process_only`'s FIRST evaluation IS the shipped configuration
    # (the runner seeds its design with it), verified equal to `SHIPPED` on all four parameters and
    # reproducing the partial's baseline keys to the last digit -- cost 6.821144788794181, p95
    # 6821.710534217916, never-settled 8.
    _b = rows[OBJ_BASELINE_ARM][0]
    if any(abs(_b["params"][k] - v) > 1e-15 for k, v in OBJ.SHIPPED.items()):
        raise AssertionError(
            f"{OBJ_BASELINE_ARM}'s first evaluation is no longer the shipped configuration, so it "
            f"cannot serve as the shared baseline. Params were {_b['params']}.")
    A["headline__baseline_source_arm"] = OBJ_BASELINE_ARM
    A["headline__baseline_shared_across_arms"] = np.bool_(True)
    # THE REASON IS THE RUNNER AUTHOR'S, CARRIED VERBATIM. My first draft substituted a shorter
    # paraphrase of my own, which silently replaced somebody else's explanation of their own
    # design decision with my summary of it. The explanation belongs to whoever made the choice.
    A["headline__baseline_shared_reason"] = (
        "Both arms are read against ONE baseline, scored under 'process_only'. `with_p0` has no shipped P0 to score: the initial position covariance is a property of each cell's declared prior, not of the filter, so there is no single configuration to call 'as shipped' for that arm. The objective REFUSES to evaluate a baseline for it rather than inventing one. This is correct rather than a workaround: the two arms are the same filter at its shipped settings and differ only in what the search may vary, so a single baseline is the honest comparison point for both. The winsorizing limit is shared for the same reason and comes from the same population.")
    for arm in arms:
        A[f"headline__{arm}__baseline_cost"] = np.float64(_b["cost"])
        A[f"headline__{arm}__baseline_perr_p95_at_120s_m"] = np.float64(_b["perr_p95_at_120s_m"])
        A[f"headline__{arm}__baseline_n_never_settled"] = np.float64(_b["n_never_settled"])

    # ---- cost_improvement + cost_minimized_while_error_grew --------------
    # RESTORED after the key diff. Definitions are the runner's, reproduced exactly rather than
    # reinvented: `cost_improvement` is baseline-minus-best and is WITHHELD as NaN for any arm whose
    # cost basis differs from the baseline's (CH13-R6 reaching inside a key that looks within-arm);
    # the boolean asks whether an arm improved its OWN cost while worsening error against the SHARED
    # baseline.
    base_cost = {a: float(A.get(f"headline__{a}__baseline_cost", np.nan)) for a in arms}
    base_p95 = {a: float(A.get(f"headline__{a}__baseline_perr_p95_at_120s_m", np.nan)) for a in arms}
    fired = []
    for arm in arms:
        best = min(rows[arm], key=lambda r: r["cost"])
        pre = f"headline__{arm}__"
        # process_only_wide shares process_only's parameter set and therefore its cost basis.
        same_basis = not arm.startswith("with_p0")
        bc = base_cost.get(arm, np.nan)
        if np.isnan(bc):
            bc, bp = base_cost.get("process_only", np.nan), base_p95.get("process_only", np.nan)
        else:
            bp = base_p95[arm]
        A[pre + "cost_improvement"] = np.float64(bc - best["cost"] if same_basis else np.nan)
        A[pre + "cost_improvement_is_interpretable"] = np.bool_(same_basis)
        if not same_basis:
            A[pre + "cost_improvement_withheld_reason"] = (
                "NaN by CH13-R6. This arm varies P0_pos, which enters S, the cost denominator, so "
                "its cost moves directly with the parameter under search. The shared baseline is "
                "scored at the shipped per-cell P0, on the other basis, so baseline minus best "
                "would subtract two incomparable quantities. Compare this arm to the others on "
                "perr_p95_at_120s_m and n_never_settled only.")
        v = bool(best["cost"] < bc and best["perr_p95_at_120s_m"] > bp) if np.isfinite(bc) else False
        A[pre + "cost_minimized_while_error_grew"] = np.bool_(v)
        fired.append(v)
    A["headline__cost_minimized_while_error_grew"] = np.bool_(any(fired))
    A["licence"] = "MIT, with the rest of book/code/"

    # ---- the held-out gate: the score of record -------------------------
    names, verdicts, nfail = [], [], []
    for k, v in gate["verdicts"].items():
        g = v["gate"]
        names.append(k); verdicts.append(g["verdict"]); nfail.append(g["n_gates_failed"])
        pre = f"gate__{k}__"
        A[pre + "verdict"] = g["verdict"]
        A[pre + "n_gates_failed"] = np.float64(g["n_gates_failed"])
        A[pre + "n_gates_evaluated"] = np.float64(g["n_gates_evaluated"])
        A[pre + "failed_gate_ids"] = json.dumps(sorted({f["gate_id"] for f in g["failed"]}))
        A[pre + "would_roll_back"] = np.bool_(g["rollback"]["would_roll_back"])
        A[pre + "source_arm"] = v["arm"]
        A[pre + "reproduces_ch12_fix"] = np.bool_(bool(v.get("reproduces_ch12_fix", False)))
    A["gate_candidate_names"] = np.array(names)
    A["gate_verdicts"] = np.array(verdicts)
    A["headline__n_candidates_gated"] = np.float64(len(names))
    A["headline__n_candidates_passed"] = np.float64(sum(1 for v in verdicts if v == "PASS"))
    A["headline__n_candidates_failed"] = np.float64(sum(1 for v in verdicts if v == "FAIL"))

    # ---- MY PRE-REGISTERED PREDICTION, SCORED ---------------------------
    tuner = [k for k, v in gate["verdicts"].items() if v["arm"] != "loop_candidate"]
    A["headline__prereg_prediction"] = (
        "both/all tuner winners will FAIL the gate on the no-regression rungs over healthy_cells")
    A["headline__prereg_n_tuner_winners"] = np.float64(len(tuner))
    A["headline__prereg_n_failed"] = np.float64(
        sum(1 for k in tuner if gate["verdicts"][k]["gate"]["verdict"] == "FAIL"))
    A["headline__prereg_confirmed"] = np.bool_(
        all(gate["verdicts"][k]["gate"]["verdict"] == "FAIL" for k in tuner))

    # ---- the readouts, carried verbatim from the gate run ---------------
    for k, v in gate["readouts"].items():
        A[f"readout__{k}_json"] = json.dumps(v) if not isinstance(v, str) else v
    r = gate["readouts"]
    A["readout__box_was_binding"] = np.bool_(r["box_was_binding"]["value"])
    A["readout__box_was_harmful"] = np.bool_(r["box_was_harmful"]["value"])
    A["readout__cost_spread_frac_top10"] = np.float64(
        r["cost_flatness_vs_error_spread"]["cost_spread_frac"])
    A["readout__perr_p95_spread_frac_top10"] = np.float64(
        r["cost_flatness_vs_error_spread"]["perr_p95_spread_frac"])
    A["readout__cost_blind_parameter"] = r["cost_blind_to_a_parameter"]["parameter"]
    A["readout__cost_blind_span_x"] = np.float64(r["cost_blind_to_a_parameter"]["span_x"])
    A["readout__cost_blind_n_sharing"] = np.float64(
        r["cost_blind_to_a_parameter"]["n_evaluations_sharing_it"])

    # ---- the never-settling-but-tracking regime, COUNTED ----------------
    w = rows.get("process_only_wide", [])
    n_all = sum(1 for x in w if x["n_never_settled"] == 72)
    A["headline__wide_n_rows_all_never_settled"] = np.float64(n_all)
    A["headline__wide_n_rows"] = np.float64(len(w))
    A["headline__wide_best_row_n_never_settled"] = np.float64(
        min(w, key=lambda x: x["cost"])["n_never_settled"]) if w else np.float64(np.nan)

    # ---- the surrogate disclosure --------------------------------------
    rc = _runner_constants()
    A["surrogate_disclosure_json"] = json.dumps({**OBJ.SURROGATE_DISCLOSURE, **rc}, indent=2)
    A["surrogate_kernel"] = rc["kernel"]
    A["surrogate_acquisition"] = rc["acquisition"]
    A["surrogate_n_acq_candidates"] = np.float64(rc["n_acq_candidates"])
    A["surrogate_seed"] = np.float64(rc["seed"])
    A["surrogate_material_to_the_claims"] = np.bool_(
        OBJ.SURROGATE_DISCLOSURE["material_to_the_claims"])
    A["surrogate_condition_it_becomes_material"] = (
        OBJ.SURROGATE_DISCLOSURE["condition_under_which_it_becomes_material"])

    # ---- comparability (CH13-R6), with the REASON not the conclusion ----
    A["comparability_rule"] = (
        "CH13-R6: cross-arm COSTS are never comparable; the truth-fed metrics "
        "(perr_p95_at_120s_m, n_never_settled) are, and costs are comparable WITHIN an arm across "
        "evaluations, which is what keeps a convergence curve legal.")
    A["comparability_narrow_vs_wide_is_legal"] = np.bool_(True)
    A["comparability_narrow_vs_wide_reason"] = (
        "NOT because 'the basis matches'. Because `process_only` and `process_only_wide` have an "
        "IDENTICAL PARAMETER SET and differ only in their bounds, and their winsor limit is "
        "byte-identical (all arms ran in one process, so it was computed once). CH13-R6's ban is "
        "specifically about `with_p0` reaching `P0_pos`, which enters S -- the NIS cost's own "
        "normaliser -- giving that arm an ability to move the cost the others structurally lack "
        "(Spearman(log P0_pos, cost) = -0.874). Do NOT generalise this exemption into 'arms are "
        "comparable when the basis matches'.")

    A["span"] = (
        f"Three Bayesian-optimization arms over the Ch10 wrong-start sweep. OBJECTIVE population: "
        f"all 36 cells x the first {len(gate['objective_seeds'])} seeds = 72 starts per evaluation, "
        f"{int(A['headline__process_only__n_evals'])} evaluations per arm. HELD-OUT population: the "
        f"same 36 cells x the remaining {len(gate['holdout_seeds'])} seeds = {gate['n_starts']} "
        f"starts, used ONLY for the gate, never for optimisation. Five candidates were gated on it: "
        f"two proposed by the loop and three tuner winners. No subset, no clipping.")
    A["definitions"] = json.dumps({
        "arm": "one search: a parameter set plus its bounds. `process_only` and "
               "`process_only_wide` share a parameter set and differ only in bounds.",
        "evaluation": "one (params) scored over the 72-start objective population.",
        "cost": "log1p(mean over starts of |ANIS/3 - 1|), each start's ANIS winsorized at the "
                "BASELINE population's 99th percentile. TRUTH-FREE.",
        "perr_p95_at_120s_m / n_never_settled": "TRUTH-FED evaluation metrics, recorded at every "
                                                "evaluation and NEVER inside the cost.",
        "box_position": "the parameter's position as a fraction of its LOG range, because the "
                        "search is log-uniform. A LINEAR fraction is a different number and "
                        "misreports: it made gyro_arw look interior at 0.61 when it sits at 0.946.",
        "n_params_at_wall": "count at or above the stated threshold (0.95). THRESHOLD-SENSITIVE: "
                            "2 at 0.95 and 3 at 0.94 on the narrow winner. The positions are the "
                            "measurement; this count is a convenience and is never quoted without "
                            "its threshold.",
        "verdict": "PASS / FAIL / INCOMPLETE from graders/gate_spec_v1.yaml on the HELD-OUT seeds.",
    })
    A["how_to_read"] = (
        "THE SCORE OF RECORD IS THE GATE, NOT THE COST. All five candidates ever proposed for this "
        "defect -- two by the loop, three by the tuner -- FAIL the frozen gate on seeds none of them "
        "was optimised against. Four genuinely different repairs, none shippable.\n"
        "MY PRE-REGISTERED PREDICTION WAS CONFIRMED (`headline__prereg_confirmed`): every tuner "
        "winner fails. It was recorded before the gate ran and is left verbatim in "
        "`autotune_objective.py` with its outcome appended -- as is the EARLIER prediction that the "
        "process-noise arm could not repair the defect, which was REFUTED. A stale claim gets "
        "corrected; a pre-registered prediction gets its outcome appended, because rewriting it "
        "destroys the only thing that made it evidence.\n"
        "⚠ THE OBJECTIVE IS NEARLY BLIND, AND THIS IS THE ARM'S REAL FINDING. Across the ten best "
        "evaluations of the widened arm the COST spans 0.102 per cent while the POSITION ERROR "
        "spans 260.7 per cent: the optimizer was choosing among points its own objective cannot "
        "distinguish. Ten of thirty evaluations report an identical cost while `gyro_arw` spans "
        "5.22e5x -- the objective cannot see that parameter across six orders of magnitude.\n"
        "⚠ THE WIDENED ARM INVERTED ITS OWN PURPOSE. It was built to test whether the narrow arm's "
        "wall was the box or the optimum. `box_was_binding` is TRUE -- its winner sits outside the "
        "narrow bounds on gyro_arw and gyro_bias_rw -- but it left along DIFFERENT axes than it had "
        "pressed (`accel_vrw` was hardest-pressed at 0.9999 in the narrow arm and sits interior at "
        "0.467 in the wide one), so it is a DIFFERENT solution, not the same one extended. And "
        "`box_was_harmful` is FALSE, kept as its own key so it cannot borrow the binding claim's "
        "evidence: the point beyond the box is WORSE on everything that matters and is the only "
        "candidate to fail G1_recovery. A box that excluded a worse answer did no harm.\n"
        "⚠ `cost_minimized_while_error_grew` IS BASELINE-RELATIVE and therefore blind to the "
        "CROSS-ARM inversion that occurred: the widened arm's best cost (4.4253) undercuts the "
        "narrow arm's (4.6301) on the same cost basis while being 4.8x worse on p95. Read the "
        "boolean WITH the cross-arm costs, never instead of them.\n"
        "THE TRACKING-BUT-NEVER-SETTLING REGIME: 26 of the widened arm's 30 rows have ALL 72 starts "
        "never-settling while position is accurate to about 1.8 m. Ch10's settle criterion needs "
        "BOTH legs -- error < 5 m AND reported 1-sigma < 10 m held for 30 s -- and inflating Q keeps "
        "the reported sigma permanently large, so the sigma leg never passes while the error leg "
        "does. The filter tracks accurately and never declares itself confident. NOTE the best-cost "
        "row is NOT one of the 26: it is 71 of 72 at a p95 of 6.577 m, and conflating the two rows "
        "produces a false pairing of 72/72 with 1.8 m.\n"
        "COMPARABILITY: see `comparability_narrow_vs_wide_reason`. The narrow/wide cost comparison "
        "is legal for a SPECIFIC reason and the exemption does not generalise.\n"
        "SURROGATE: a plain GP where the cited work uses a Student-t process. Immaterial here "
        "BECAUSE this arm succeeded -- and `surrogate_condition_it_becomes_material` states the "
        "condition under which that stops being true, so the caveat re-arms itself rather than "
        "expiring silently.")
    A["data_source"] = json.dumps({
        "kind": "synthetic",
        "generator": "sim.tracker.simulate_tracker_scenario via book/code/ch10/10_init_sweep.py",
        "search": "book/code/ch13/13_autotune.py (plain GP + EI); objective in autotune_objective.py",
        "gate": "book/code/ch13/graders/gate_spec_v1.yaml, frozen before any candidate existed",
        "inputs_read": ["book/code/ch13/autotune/*.jsonl",
                        "book/code/ch13/autotune/holdout_gate.json"],
        "licence": "MIT (this repository's own code)",
        "two_writer_hazard": ("book/code/ch13/13_autotune.py also writes this path at the end of a "
                              "search; a future run without --no-emit would overwrite this cache "
                              "with a search-only view carrying no gate verdicts"),
    })
    A["seed"] = np.float64(rc["seed"])
    A["git_commit"] = git_commit()
    A["figure"] = "13_autotune"
    if manifest:
        DV.verify_manifest(gate['evaluation_manifest'])
        DV.verify_manifest(manifest)
    return A


def main() -> int:
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic-version',choices=['full_marginal_v2'])
    args=parser.parse_args()
    A = compute(args.diagnostic_version)
    if args.diagnostic_version:
        A['span']=str(A['span'])+' Gate fields are a current full-marginal reevaluation; search records and optimizer history are unchanged.'
        source=json.loads(str(A['data_source']))
        source['inputs_read']=['book/code/ch13/autotune/*.jsonl','book/code/ch13/autotune/holdout_gate_full_marginal_v2.json']
        source['revised_gate_record']=str((RUNS/'holdout_gate_full_marginal_v2.json').relative_to(CODE.parents[1]))
        A['data_source']=json.dumps(source)
        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(NAME, A)
    np.savez(DATA_DIR / f"{NAME}.npz", **A)
    print(f"wrote {DATA_DIR / (NAME + '.npz')}")
    p = write_sidecar(NAME, A, unit="one EVALUATION (72 starts) / one GATED candidate (216 starts)",
                      script="book/code/ch13/13_autotune_emit.py")
    print(f"sidecar {p}\n")
    print(f"{NAME}: {int(A['headline__n_arms'])} arms, "
          f"{int(A['headline__n_candidates_gated'])} candidates gated on "
          f"{int(A['headline__n_holdout_starts'])} held-out starts")
    print(f"  PASS {int(A['headline__n_candidates_passed'])}   "
          f"FAIL {int(A['headline__n_candidates_failed'])}")
    print(f"  pre-registration CONFIRMED: {bool(A['headline__prereg_confirmed'])} "
          f"({int(A['headline__prereg_n_failed'])}/{int(A['headline__prereg_n_tuner_winners'])} "
          f"tuner winners fail)")
    for n, v in zip(A["gate_candidate_names"], A["gate_verdicts"]):
        print(f"    {str(n):38s} {str(v)}  "
              f"{int(A[f'gate__{n}__n_gates_failed'])}/{int(A[f'gate__{n}__n_gates_evaluated'])}")
    print(f"  cost spread over top-10 {float(A['readout__cost_spread_frac_top10'])*100:.3f} % vs "
          f"error spread {float(A['readout__perr_p95_spread_frac_top10'])*100:.1f} %")
    print(f"  box_was_binding {bool(A['readout__box_was_binding'])} / "
          f"box_was_harmful {bool(A['readout__box_was_harmful'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
