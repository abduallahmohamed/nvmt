#!/usr/bin/env python3
"""Ch13 STAGE 4+5 emitter: validate the W1 funnel's candidates and score them through the frozen gate.

    python3 book/code/ch13/13_loop_validation.py
    BOOK_REFRESH_DATA=1 python3 book/code/ch13/13_loop_validation.py    # recompute (~29 min)

EMITS `book/figures/data/13_loop_validation.npz` (+ sidecar) and writes one verdict record per
candidate into `book/code/ch13/cycles/<cycle>/06_gate.json`.

WHAT THIS IS THE EVIDENCE FOR. `sec:sl-wins` and `sec:sl-case-study` claim the loop's proposals
were VALIDATED rather than merely plausible. This is that step, and it is the one stage of the loop
that is not negotiable: a deterministic script, over ground truth no proposer saw, applying
thresholds frozen before any candidate existed (`graders/gate_spec_v1.yaml`, CH13-R2 R7).

THE CANDIDATES COME FROM THE FUNNEL, NOT FROM ME. They are read out of the committed cycle record
`cycles/<cycle>/03_propose.json`, deduplicated exactly as the propose stage deduplicated them. If
the funnel is re-run and produces different candidates, this emitter scores those instead without
being edited -- which is the property that stops the validation from quietly becoming a test of
the candidates I expected.

⚠ ONE OF THE TWO IS A ROUND-TRIP AND MUST BE LABELLED AS ONE. `p0_position_sigma_rule` at
`floor_source=max_of_both` IS Ch12's published `_ekf_p0_floor`, so its numbers are bit-identical to
`12_case_validation`'s `fix_p0_floor` columns BY CONSTRUCTION. That is a check that the loop
reproduced a known answer, never an independent result, and the emitter ASSERTS the bit-identity
rather than describing it. `floor_source=declared_radius` is the subtly different variant -- it
takes the declared radius alone rather than the max, so it is TIGHTER wherever the filter was told
more than the source declared -- and it is a genuinely new arm.

COST: 3 arms x 288 starts at ~1.96 s = ~29 minutes. No network, no CLI.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
LOOP = HERE / "loop"
CASE = CODE / "ch12" / "case"

for _p in (str(HERE), str(CODE), str(LOOP), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim import cache as simcache                                 # noqa: E402
from sim.cache import DATA_DIR                                    # noqa: E402
from prov import write_sidecar, git_commit                        # noqa: E402
import case_core as CC                                            # noqa: E402
import mechanisms as MECH                                         # noqa: E402
import validate as VAL                                            # noqa: E402
import gate as GATE                                               # noqa: E402
import diagnostic_version as DV                                   # noqa: E402

NAME = "13_loop_validation"
CYCLE = "w1-001"
CYCLES_DIR = HERE / "cycles"

#: HOLDOUT, REPORTED AS CLASS APART FROM INSTANCE (Maestro, CH13-R5). A single scalar cannot say
#: what is true here: the diagnosis's VOCABULARY predates the failure by six weeks, while the
#: repair APPLIED TO THIS FAILURE does not exist in the pinned tree at all. Collapsing those into
#: one `holdout_level` would either overstate the holdout or discard the distinction that makes it
#: honest.
HOLDOUT = {
    "class_level": {
        "level": "in-artifact-derivable",
        "why": ("the CLASS vocabulary -- an over-confident covariance, a gate rejecting fixes that "
                "disagree with a confident wrong state -- has been in the manuscript since "
                "2026-07-14, six weeks before this failure was measured, and Ch10 states the "
                "repair's PRINCIPLE in the author's own voice at "
                "book/chapters/10-cold-start-problem.tex:2029-2035 of the pinned commit "
                "(a reported accuracy 'is a floor rather than a truth')."),
        "removable_by_a_pin": False,
        "reason_not_removable": ("no pin removes it without going back before Ch10 existed, and "
                                 "then the failure does not exist either"),
    },
    "instance_level": {
        "level": "held-out",
        "why": ("the proposer never had access to the repair. It ran with NO TOOLS "
                "(--tools \"\" --safe-mode --setting-sources \"\") in a temp directory OUTSIDE the "
                "repository, with the packet passed in argv as the only thing it could read. So "
                "Ch12's `_ekf_p0_floor` and `GateTriggeredInflationEKF` were unreachable whether or "
                "not they existed on disk."),
        "carried_by": "tool denial",
        "residue": ("the one surviving instance-level phrase, 'velocity update is nested inside', "
                    "lives inside 10_init_sweep.py itself, so removing it removes the failure's "
                    "own source"),
    },
    # ⚠ CORRECTED 2026-08-25. THE PIN WAS DESIGNED AS A SECOND, INDEPENDENT CONTROL AND WAS NOT
    # USED FOR THIS CYCLE. `cycles/w1-001/03_propose.json` records `pin: null` and
    # `sandbox.pinned: false`. An earlier version of this block justified the instance-level
    # holdout BY the pin -- "the repair does not exist at the pinned commit" -- which is a TRUE
    # statement about commit 1b6ea43 and implies something false about this run, namely that the
    # run used it. Every clause was true and the sentence had stopped being evidence.
    # The holdout is carried by the TOOL DENIAL, which did hold and which is the stronger of the
    # two controls anyway: it makes the repair unreachable rather than absent.
    "pin": {
        "commit": "1b6ea43",
        "designed_as": "a second, independent control",
        "used_for_this_cycle": False,
        "source": "cycles/w1-001/03_propose.json -> pin: null, sandbox.pinned: false",
        "consequence": ("the two-independent-controls claim does NOT hold for w1-001; ONE control "
                        "held. Do not describe this cycle as having run against a pinned tree."),
    },
}


def load_candidates(cycle: str = CYCLE) -> list[dict]:
    """The distinct candidates the funnel produced, with their call counts. READ, never typed."""
    p = CYCLES_DIR / cycle / "03_propose.json"
    if not p.exists():
        raise SystemExit(f"{p} is absent; run the propose stage first")
    rec = json.loads(p.read_text())
    counts: dict[tuple, int] = {}
    for c in rec.get("candidates", []):
        cand = c.get("candidate") or {}
        if not c.get("admitted") or not cand.get("kind"):
            continue
        key = (cand["kind"], json.dumps(cand.get("params", {}), sort_keys=True))
        counts[key] = counts.get(key, 0) + 1
    out = []
    for (kind, params_json), n in sorted(counts.items(), key=lambda kv: -kv[1]):
        out.append({"family": kind, "params": json.loads(params_json), "n_calls": n})
    return out


def _arm_name(family: str, params: dict) -> str:
    tail = "_".join(f"{k}-{v}" for k, v in sorted(params.items()))
    return f"cand__{family}__{tail}"


def compute(evaluation_manifest=None) -> dict:
    cands = load_candidates()
    if not cands:
        raise SystemExit("no admitted candidates in the cycle record")

    base = VAL.run_arm("baseline", progress=True)
    check = VAL.check_baseline(base)

    A: dict = {}
    A["cycle_id"] = CYCLE
    A["n_candidates"] = np.float64(len(cands))
    A["n_calls_total"] = np.float64(sum(c["n_calls"] for c in cands))
    A["candidate_names"] = np.array([_arm_name(c["family"], c["params"]) for c in cands])
    A["baseline_check_json"] = json.dumps(check)

    # Ch12's published fix, re-read so the round-trip assertion has something to compare against.
    ref = np.load(DATA_DIR / "12_case_validation.npz", allow_pickle=True)

    verdicts = {}
    for c in cands:
        name = _arm_name(c["family"], c["params"])
        described = MECH.describe(c["family"], c["params"])
        out = VAL.validate_candidate(c["family"], c["params"], name=name, baseline=base,
                                     progress=True)
        cand = out["candidate"]
        v = GATE.evaluate(base, cand)
        verdicts[name] = v

        pre = f"cand__{name}__"
        A[pre + "family"] = c["family"]
        A[pre + "params_json"] = json.dumps(c["params"], sort_keys=True)
        A[pre + "n_calls"] = np.float64(c["n_calls"])
        A[pre + "verdict"] = v["verdict"]
        A[pre + "n_gates_evaluated"] = np.float64(v["n_gates_evaluated"])
        A[pre + "n_gates_failed"] = np.float64(v["n_gates_failed"])
        A[pre + "failed_json"] = json.dumps([{k: f[k] for k in
                                              ("gate_id", "segment", "statistic", "value")}
                                             for f in v["failed"]])
        A[pre + "would_roll_back"] = np.bool_(v["rollback"]["would_roll_back"])
        A[pre + "rollback_triggers_json"] = json.dumps(v["rollback"]["triggers"])
        A[pre + "reproduces_ch12_fix"] = np.bool_(described["reproduces_ch12_fix"])
        A[pre + "is_baseline_equivalent"] = np.bool_(described["is_baseline_equivalent"])
        A[pre + "n_starts_never_settled"] = np.float64(
            v["per_segment"]["all"]["n_starts_never_settled"])
        A[pre + "run_settled"] = cand.run_settled
        A[pre + "run_perr_at_60s_m"] = cand.run_perr[60.0]
        A[pre + "run_perr_at_120s_m"] = cand.run_perr[120.0]
        for seg, st in v["per_segment"].items():
            for stat in ("n_starts", "n_distinct_starts", "n_starts_never_settled",
                         "max_start_delta_perr_at_60s_m", "max_start_delta_perr_at_120s_m",
                         "delta_p50_perr_at_120s_m",
                         "ratio_p95_perr_at_120s_baseline_over_candidate"):
                A[f"{pre}seg__{seg}__{stat}"] = np.float64(st[stat])

        # --- THE ROUND-TRIP ASSERTION, not a description -------------------
        if described["reproduces_ch12_fix"]:
            same = (np.array_equal(cand.run_settled, ref["fix_p0_floor__run_settled"]) and
                    np.allclose(cand.run_perr[120.0], ref["fix_p0_floor__run_perr_at_120s_m"],
                                rtol=0, atol=0, equal_nan=True))
            A[pre + "matches_ch12_fix_p0_floor_bitwise"] = np.bool_(bool(same))
            if not same:
                raise AssertionError(
                    f"{name} claims to reproduce Ch12's published fix and does not match "
                    f"12_case_validation's fix_p0_floor columns. Either mechanisms.py's "
                    f"`reproduces_ch12_fix_when` is wrong or the machinery has drifted; both are "
                    f"defects and neither may be published.")

    A["baseline__run_settled"] = base.run_settled
    A["baseline__run_perr_at_120s_m"] = base.run_perr[120.0]
    A["baseline__n_starts_never_settled"] = np.float64(int(np.sum(~base.run_settled)))

    # --- holdout, CLASS apart from INSTANCE --------------------------------
    A["holdout_json"] = json.dumps(HOLDOUT, indent=2)
    A["holdout_class_level"] = HOLDOUT["class_level"]["level"]
    A["holdout_instance_level"] = HOLDOUT["instance_level"]["level"]
    A["holdout_pin_commit"] = HOLDOUT["pin"]["commit"]
    A["holdout_pin_used_for_this_cycle"] = np.bool_(HOLDOUT["pin"]["used_for_this_cycle"])
    A["holdout_carried_by"] = HOLDOUT["instance_level"]["carried_by"]

    A["span"] = (
        f"All 288 STARTS of the Ch10 wrong-start sweep (36 CELLS x 8 SEEDS, 20260822..20260829, "
        f"180 s each), run under the baseline arm and under each of the {len(cands)} distinct "
        f"candidates the W1 funnel produced across {int(A['n_calls_total'])} calls. No subset, no "
        f"clipping. The baseline is RE-RUN in the same session as the candidates, not read from "
        f"the cache, and is asserted bit-identical to 12_case_validation before anything is scored.")
    A["definitions"] = json.dumps({
        "start": "one cell at one seed; the scoring unit. n=288.",
        "cell": "one initial condition. n=36.",
        "candidate": "one (mechanism family, params) pair admitted by the propose stage. Distinct "
                     "candidates, not calls: 80 calls produced these.",
        "verdict": "PASS / FAIL / INCOMPLETE from graders/gate_spec_v1.yaml, read PER SEGMENT. "
                   "INCOMPLETE means every gate that ran passed and some named segment had no "
                   "starts -- it is not a pass.",
        "reproduces_ch12_fix": "this (family, params) IS Ch12's published _ekf_p0_floor, so its "
                               "numbers are bit-identical BY CONSTRUCTION and are a round-trip "
                               "check, never an independent result.",
        "holdout": "reported as CLASS apart from INSTANCE; a single level cannot express that the "
                   "diagnosis vocabulary predates the failure while the applied repair does not "
                   "exist in the pinned tree.",
    })
    A["how_to_read"] = (
        "READ THE VERDICTS PER SEGMENT, NOT IN AGGREGATE. 31 of 36 cells are healthy under every "
        "arm and dominate any pooled statistic, so `seg__all__*` cannot see a cure that lives in "
        "the tail of the other five. That is why G4 is scored on `failing_cells` and G5 is used "
        "only to prove a cure cost nothing.\n"
        "⚠ A `PASS` ON THE CANDIDATE THAT REPRODUCES CH12's FIX IS NOT EVIDENCE ABOUT THE LOOP'S "
        "JUDGEMENT, it is evidence that the machinery is wired correctly. "
        "`cand__*__matches_ch12_fix_p0_floor_bitwise` is the assertion that makes it a round-trip "
        "check; the emitter raises rather than publishing if it fails.\n"
        "⚠ THE TWO CANDIDATES ARE NOT THE SAME FIX. `max_of_both` takes max(what the filter was "
        "told, what the source declared); `declared_radius` takes the declared radius ALONE and is "
        "therefore TIGHTER wherever the filter was told more than the source declared. The funnel "
        "produced the second on 3 of 80 calls, all from one model. Whether the gate separates them "
        "is the interesting number here, and it is a fact about the gate as much as about the "
        "models.\n"
        "`n_calls` IS NOT EVIDENCE OF CORRECTNESS. It counts how often a fan-out converged on a "
        "candidate, which measures agreement among models, not whether the candidate works. The "
        "gate verdict is the only thing here that measures the latter.\n"
        "HOLDOUT: read `holdout_json`, not a single level. The class-level vocabulary is "
        "in-artifact-derivable and no pin can remove it; the instance-level repair is genuinely "
        "held out at the pinned commit.")
    A["data_source"] = json.dumps({
        "kind": "synthetic",
        "generator": ("sim.tracker.simulate_tracker_scenario via book/code/ch10/10_init_sweep.py; "
                      "arms via book/code/ch12/case/case_core.py (imported, CH13-R2 R3)"),
        "candidates_from": f"book/code/ch13/cycles/{CYCLE}/03_propose.json",
        "gate_spec": "book/code/ch13/graders/gate_spec_v1.yaml (frozen before any candidate existed)",
        "licence": "MIT (this repository's own code)",
    })
    A["seed"] = np.array(list(CC.SEEDS), int)
    A["git_commit"] = git_commit()
    A["figure"] = "13_loop_validation"
    if evaluation_manifest:
        # This cache is a current reevaluation view. Its original proposal counts,
        # transcript and historical gate record remain their historical artifacts.
        DV.verify_manifest(evaluation_manifest)
        A['evaluation_version']=DV.VERSION
        A['evaluation_manifest_json']=json.dumps(evaluation_manifest)
        A['span']=str(A['span'])+' Current full-marginal reevaluation of existing candidates; not replayed original agent decisions.'
        return A  # Dedicated 13_gate_cycle owns the separate v2 verdict record.

    # the per-candidate verdict record the cycle keeps
    out_p = CYCLES_DIR / CYCLE / "06_gate.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps({
        "stage": "gate", "cycle_id": CYCLE,
        "gate_spec": "book/code/ch13/graders/gate_spec_v1.yaml",
        "baseline_check": check,
        "holdout": HOLDOUT,
        "verdicts": {k: {"verdict": v["verdict"], "n_gates_failed": v["n_gates_failed"],
                         "failed": v["failed"], "rollback": v["rollback"]}
                     for k, v in verdicts.items()},
    }, indent=2) + "\n")
    print(f"wrote {out_p}")
    return A


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic-version',choices=[DV.VERSION])
    args=parser.parse_args(argv)
    if args.diagnostic_version:
        manifest=DV.begin('loop_validation_view',
            [Path(__file__),CYCLES_DIR/CYCLE/'03_propose.json',CYCLES_DIR/CYCLE/'06_gate.json',
             DATA_DIR/'12_case_validation.npz'],cycle=CYCLE)
        d=compute(evaluation_manifest=manifest)
        DV.verify_manifest(manifest)
        simcache.require_span(NAME,d)
        np.savez_compressed(DATA_DIR/f'{NAME}.npz',**d)
    else:
        d = simcache.cache(NAME, compute)
    p = write_sidecar(NAME, d, unit="one START of the Ch10 wrong-start sweep",
                      script="book/code/ch13/13_loop_validation.py")
    print(f"sidecar {p}\n")
    print(f"{NAME}: {int(d['n_candidates'])} distinct candidates from "
          f"{int(d['n_calls_total'])} calls")
    print(f"  baseline never-settled: {int(d['baseline__n_starts_never_settled'])}/288")
    for nm in d["candidate_names"]:
        nm = str(nm)
        pre = f"cand__{nm}__"
        print(f"\n  {nm}")
        print(f"    calls {int(d[pre+'n_calls'])}   VERDICT {str(d[pre+'verdict'])}   "
              f"gates failed {int(d[pre+'n_gates_failed'])}/{int(d[pre+'n_gates_evaluated'])}")
        print(f"    never-settled {int(d[pre+'n_starts_never_settled'])}/288   "
              f"reproduces Ch12 fix: {bool(d[pre+'reproduces_ch12_fix'])}   "
              f"rollback: {bool(d[pre+'would_roll_back'])}")
        for f in json.loads(str(d[pre + "failed_json"])):
            print(f"      FAIL {f['gate_id']:22s} {f['segment']:14s} "
                  f"{f['statistic']:34s} {f['value']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
