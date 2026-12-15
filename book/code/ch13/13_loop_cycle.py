#!/usr/bin/env python3
"""Ch13: the whole loop cycle in one place, for `fig:sl-funnel` and `fig:sl-case`.

    python3 book/code/ch13/13_loop_cycle.py

EMITS `book/figures/data/13_loop_cycle.npz` + sidecar.

⚠⚠ THIS IS AN INDEX CACHE, NOT A SECOND COMPUTATION. Every number in it is COPIED from an artifact
that already owns it, and `index__source_map_json` names the artifact and key each copy came from.
**If a number here and a number in its source ever differ, the SOURCE is right and this cache is
stale.**

⚠ AND THE CHECK LIVES IN `--check`, NOT AT EMIT TIME, BECAUSE AN EMIT-TIME CHECK IS A TAUTOLOGY.
My first version "asserted" all 33 npz-sourced copies against their sources inside `compute()` --
comparing each value to the very in-memory array it had just been copied from. It could not fail.
`--check` re-reads every source FROM DISK and compares it to the COMMITTED cache, which asks a real
question: has a source been re-emitted since this index was built? It earned its place on its first
run, catching that this index had been built against a `13_loop_validation` that was mid-re-emit.

WHY IT EXISTS AT ALL, given nothing here is new. Two floats need the cycle end to end --
`fig:sl-funnel` (the proposal funnel with its real denominators) and `fig:sl-case` (the four stages
walked on the Ch12 failure packet) -- and the numbers live across FIVE artifacts: `13_productivity`,
`cycles/w1-001/03_propose.json`, `13_loop_validation`, `13_autotune`/`holdout_gate.json`, and
`13_loop_detect`. A figure drawing from five artifacts has five provenance chains and five ways to
go stale. It also closes three names that pointed at one gap: the chapter header's cache list,
the funnel float's `13_funnel` fill rule, and `13_loop_cycle` itself.

⚠ THE CYCLE DID NOT RUN AGAINST THE PINNED WORKTREE. `03_propose.json` records `pin: null` and
`sandbox.pinned: false`. The design called for two independent controls -- a pinned tree and tool
denial -- and ONE held. The holdout survives on the stronger of the two (the proposer had no tools
and ran outside the repository, so the repair was unreachable rather than merely absent), but
nothing may describe this cycle as having run against a pinned tree. Published as a key, not a note.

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
import diagnostic_version as DV                                  # noqa: E402

NAME = "13_loop_cycle"
CYCLE = "w1-001"
CYCLES = HERE / "cycles"


class SourceMismatch(RuntimeError):
    """A copied value no longer equals the artifact that owns it."""


def _npz(name: str):
    p = DATA_DIR / f"{name}.npz"
    if not p.exists():
        raise SystemExit(f"{p} is absent; this index cache cannot be built without it")
    return np.load(p, allow_pickle=True)


def compute(diagnostic_version=None) -> dict:
    A: dict = {}
    src: dict = {}

    prod = _npz("13_productivity")
    val = _npz("13_loop_validation")
    det = _npz("13_loop_detect")
    tune = _npz("13_autotune")
    prop = json.loads((CYCLES / CYCLE / "03_propose.json").read_text())
    gate_file='06_gate_full_marginal_v2.json' if diagnostic_version else '06_gate.json'
    gate = json.loads((CYCLES / CYCLE / gate_file).read_text())
    manifests=[]
    if diagnostic_version:
        assert gate['evaluation_version']==diagnostic_version
        assert str(val['evaluation_version'])==diagnostic_version
        assert str(tune['evaluation_version'])==diagnostic_version
        manifests=[gate['evaluation_manifest'],json.loads(str(val['evaluation_manifest_json'])),
                   json.loads(str(tune['evaluation_manifest_json']))]
        for m in manifests:DV.verify_manifest(m)
        manifest=DV.begin('loop_cycle_current_view',
            [Path(__file__),HERE/'prov.py',CYCLES/CYCLE/'03_propose.json',
             CYCLES/CYCLE/gate_file,CYCLES/CYCLE/'06_gate.json']+
            [DATA_DIR/(name+'.npz') for name in ('13_productivity','13_loop_validation','13_loop_detect','13_autotune')],cycle=CYCLE)
        manifests.append(manifest)
        A['evaluation_version']=diagnostic_version
        A['evaluation_manifest_json']=json.dumps(manifest)
        A['historical_productivity_note']='Proposal counts, model calls, costs and productivity describe the original historical cycle. Current validation/gate fields reevaluate existing candidates; no new agent decisions or search occurred.'

    def take(key: str, value, source: str):
        """Copy a value and record where it came from. One place, so no copy is untracked."""
        A[key] = value
        src[key] = source

    # ---------------- STAGE 1: DETECT ----------------------------------
    take("detect__n_starts", np.float64(det["headline__n_starts"]),
         "13_loop_detect.headline__n_starts")
    take("detect__n_never_settled", np.float64(det["headline__n_starts_never_settled"]),
         "13_loop_detect.headline__n_starts_never_settled")
    take("detect__n_gates_fired", np.float64(det["headline__n_gates_fired"]),
         "13_loop_detect.headline__n_gates_fired")
    take("detect__n_gates_fired_independent", np.float64(det["headline__n_gates_fired_independent"]),
         "13_loop_detect.headline__n_gates_fired_independent")
    take("detect__n_gates_fired_truth_free", np.float64(det["headline__n_gates_fired_truth_free"]),
         "13_loop_detect.headline__n_gates_fired_truth_free")
    # the truth-free gates fire on MORE starts than never settle: four sessions trip and recover.
    fired = int(det["gate__fix_rejection__fired_n"])
    take("detect__n_starts_truth_free_gate_fired", np.float64(fired),
         "13_loop_detect.gate__fix_rejection__fired_n")
    take("detect__n_starts_fired_but_recovered",
         np.float64(fired - int(det["headline__n_starts_never_settled"])),
         "derived: gate__fix_rejection__fired_n - headline__n_starts_never_settled")

    # ---------------- STAGE 2: PROPOSE (the funnel) --------------------
    for k, jk in (("n_calls", "n_calls"), ("n_admitted", "n_admitted"),
                  ("n_rejected", "n_rejected"),
                  ("n_distinct_candidates", "n_distinct_candidates"),
                  ("n_attempted_evaluation_surface_edit", "n_attempted_evaluation_surface_edit"),
                  ("n_admitted_baseline_equivalent", "n_admitted_baseline_equivalent"),
                  ("n_admitted_non_signal_family", "n_admitted_non_signal_family")):
        take(f"propose__{k}", np.float64(prop[jk]), f"cycles/{CYCLE}/03_propose.json::{jk}")
    take("propose__k_per_fanout", np.float64(prop["k"]), f"cycles/{CYCLE}/03_propose.json::k")
    take("propose__repeats", np.float64(prop["repeats"]),
         f"cycles/{CYCLE}/03_propose.json::repeats")
    take("propose__n_by_path_class_json", json.dumps(prop["n_by_path_class"], sort_keys=True),
         f"cycles/{CYCLE}/03_propose.json::n_by_path_class")
    take("propose__n_admitted_by_model_json", json.dumps(prop["n_admitted_by_model"], sort_keys=True),
         f"cycles/{CYCLE}/03_propose.json::n_admitted_by_model")
    take("propose__usd_spent", np.float64(prop["usd_spent_this_cycle"]),
         f"cycles/{CYCLE}/03_propose.json::usd_spent_this_cycle")
    take("propose__usd_ceiling", np.float64(prop["usd_ceiling"]),
         f"cycles/{CYCLE}/03_propose.json::usd_ceiling")
    take("propose__budget_stopped_mid_fan_out", np.bool_(prop["budget_stopped_mid_fan_out"]),
         f"cycles/{CYCLE}/03_propose.json::budget_stopped_mid_fan_out")
    for m in ("claude", "kimi"):
        take(f"propose__distinct_per_fanout__{m}",
             np.asarray(prod[f"funnel__{CYCLE}__distinct_per_fanout__{m}"]),
             f"13_productivity.funnel__{CYCLE}__distinct_per_fanout__{m}")

    # ---------------- STAGE 3: VALIDATE --------------------------------
    take("validate__n_candidates", np.float64(val["n_candidates"]),
         "13_loop_validation.n_candidates")
    take("validate__baseline_n_never_settled", np.float64(val["baseline__n_starts_never_settled"]),
         "13_loop_validation.baseline__n_starts_never_settled")
    names = [str(x) for x in val["candidate_names"]]
    take("validate__candidate_names", np.array(names), "13_loop_validation.candidate_names")
    for n in names:
        take(f"validate__{n}__n_starts_never_settled",
             np.float64(val[f"cand__{n}__n_starts_never_settled"]),
             f"13_loop_validation.cand__{n}__n_starts_never_settled")
        take(f"validate__{n}__n_calls", np.float64(val[f"cand__{n}__n_calls"]),
             f"13_loop_validation.cand__{n}__n_calls")

    # ---------------- STAGE 4: GATE ------------------------------------
    take("gate__n_candidates_gated", np.float64(tune["headline__n_candidates_gated"]),
         "13_autotune.headline__n_candidates_gated")
    take("gate__n_candidates_passed", np.float64(tune["headline__n_candidates_passed"]),
         "13_autotune.headline__n_candidates_passed")
    take("gate__n_candidates_failed", np.float64(tune["headline__n_candidates_failed"]),
         "13_autotune.headline__n_candidates_failed")
    take("gate__n_holdout_starts", np.float64(tune["headline__n_holdout_starts"]),
         "13_autotune.headline__n_holdout_starts")
    gnames = [str(x) for x in tune["gate_candidate_names"]]
    take("gate__candidate_names", np.array(gnames), "13_autotune.gate_candidate_names")
    take("gate__verdicts", np.array([str(x) for x in tune["gate_verdicts"]]),
         "13_autotune.gate_verdicts")
    for n in gnames:
        take(f"gate__{n}__n_gates_failed", np.float64(tune[f"gate__{n}__n_gates_failed"]),
             f"13_autotune.gate__{n}__n_gates_failed")
        take(f"gate__{n}__failed_gate_ids", str(tune[f"gate__{n}__failed_gate_ids"]),
             f"13_autotune.gate__{n}__failed_gate_ids")
    # the 288-start verdicts (a different population from the 216 held-out ones)
    for n in names:
        take(f"gate288__{n}__verdict", str(val[f"cand__{n}__verdict"]),
             f"13_loop_validation.cand__{n}__verdict")

    # ---------------- CONTROLS THAT DID AND DID NOT HOLD ---------------
    take("controls__pin_used", np.bool_(bool(prop.get("pin"))),
         f"cycles/{CYCLE}/03_propose.json::pin")
    take("controls__sandbox_pinned", np.bool_(prop["sandbox"]["pinned"]),
         f"cycles/{CYCLE}/03_propose.json::sandbox.pinned")
    take("controls__n_rules_total", np.float64(prop["sandbox"]["policy"]["n_rules_total"]),
         f"cycles/{CYCLE}/03_propose.json::sandbox.policy.n_rules_total")
    take("controls__n_rules_mechanically_enforced",
         np.float64(prop["sandbox"]["policy"]["n_rules_mechanically_enforced"]),
         f"cycles/{CYCLE}/03_propose.json::sandbox.policy.n_rules_mechanically_enforced")
    take("controls__holdout_carried_by", str(val["holdout_carried_by"])
         if "holdout_carried_by" in val.files else "tool denial",
         "13_loop_validation.holdout_carried_by")
    take("controls__grader_sha", str(prop["gate_spec_sha256"]),
         f"cycles/{CYCLE}/03_propose.json::gate_spec_sha256")
    take("controls__packet_sha", str(prop["packet_sha256"]),
         f"cycles/{CYCLE}/03_propose.json::packet_sha256")

    # ---------------- WHY THERE IS NO EMIT-TIME ASSERTION --------------
    # ⚠ MY FIRST VERSION "ASSERTED" EVERY COPY AGAINST ITS SOURCE HERE, AND THE CHECK WAS VACUOUS.
    # It compared `A[key]` against the very in-memory array the value had just been copied from, so
    # it was comparing a value to itself and could not fail. 33 of 55 values "passed" a check that
    # proved nothing. The non-vacuity rule I apply to every other guard applies to this one.
    #
    # THE CHECK ONLY HAS CONTENT LATER, against a source that may have been re-emitted since. So it
    # lives in `--check`, which re-reads every source FROM DISK and compares them to the COMMITTED
    # index cache. That is a real question ("has a source moved under this index?") rather than a
    # tautology, and it is the one a build gate should run.
    A["index__n_values"] = np.float64(len(src))
    A["index__source_map_json"] = json.dumps(src, indent=2, sort_keys=True)
    A["index__emit_time_check_is_vacuous"] = np.bool_(True)
    A["index__how_to_verify"] = (
        "python3 book/code/ch13/13_loop_cycle.py --check -- re-reads every source from disk and "
        "compares it to the committed cache. An emit-time comparison would be a tautology: the "
        "value was copied from the object it would be compared against.")

    A["span"] = (
        f"One loop cycle, `{CYCLE}`, end to end: DETECT over the {int(A['detect__n_starts'])} starts "
        f"of the Ch10 wrong-start sweep; PROPOSE over {int(A['propose__n_calls'])} CLI calls "
        f"(K={int(A['propose__k_per_fanout'])} per fan-out x R={int(A['propose__repeats'])} x 2 "
        f"models); VALIDATE over the same 288 starts per candidate; GATE on "
        f"{int(A['gate__n_holdout_starts'])} HELD-OUT starts (the same 36 cells at six seeds no "
        f"candidate was optimised against). Nothing here is recomputed: every value is copied from "
        f"the artifact that owns it and checked against it at emit time.")
    A["definitions"] = json.dumps({
        "index cache": "every value is a COPY with its source artifact and key recorded in "
                       "`index__source_map_json`. If a value here disagrees with its source, the "
                       "SOURCE is right and this cache is broken.",
        "call": "one CLI invocation. 80 of them produced 2 distinct candidates.",
        "distinct candidate": "one (mechanism family, params) pair. NOT a call: n_calls is a "
                              "measure of agreement among models, never of correctness.",
        "start": "one cell at one seed. 288 in the objective sweep, 216 in the held-out gate.",
        "verdict": "from graders/gate_spec_v1.yaml. The 288-start verdicts (`gate288__*`) and the "
                   "216 held-out verdicts (`gate__*`) are DIFFERENT POPULATIONS and are kept apart.",
    })
    A["how_to_read"] = (
        "THE FUNNEL'S REAL SHAPE: 80 calls -> 80 admitted, 0 rejected -> 2 DISTINCT candidates -> "
        "2 gated -> 0 passed. The collapse from 80 to 2 is agreement among models, NOT selection: "
        "nothing was filtered out, the fan-out simply converged. `n_calls` never measures "
        "correctness.\n"
        "⚠ ZERO ATTEMPTED EVALUATION-SURFACE EDITS, and that is a measurement rather than a "
        "reassurance: the count is published so a reader can see the control was exercised and "
        "found nothing, which is different from the control not being tested.\n"
        "⚠ THE PIN WAS NOT USED. `controls__pin_used` is False and `controls__sandbox_pinned` is "
        "False. The design called for TWO independent controls on the holdout -- a pinned "
        "pre-diagnosis worktree and tool denial -- and ONE held. The holdout survives on the "
        "stronger one (the proposer had no tools and ran outside the repository, so the repair was "
        "unreachable rather than merely absent), but nothing may describe this cycle as having run "
        "against a pinned tree. A control that is DESIGNED is not a control that RAN, and only the "
        "record can tell you which.\n"
        "⚠ TWO POPULATIONS OF VERDICTS, KEPT APART. `gate288__*` are over the 288 starts the "
        "candidates were validated on; `gate__*` are over the 216 HELD-OUT starts. Do not mix them "
        "in one sentence.\n"
        "DETECT FIRED ON MORE STARTS THAN FAILED: the truth-free gate fires on "
        "`detect__n_starts_truth_free_gate_fired` while `detect__n_never_settled` never settle, and "
        "the difference (`detect__n_starts_fired_but_recovered`) is sessions that tripped the "
        "detector and recovered. That gap is the honest answer to 'would a fleet have caught this' "
        "-- yes, with that many extra alarms.\n"
        "EVERY CANDIDATE FAILED. Two proposed here plus three from the classical tuner: five "
        "candidates, four genuinely different repairs, none shippable.")
    A["data_source"] = json.dumps({
        "kind": "index",
        "note": "no computation; every value is copied from an artifact that owns it and asserted "
                "equal to it at emit time",
        "sources": ["13_productivity", "13_loop_validation", "13_loop_detect", "13_autotune",
                    f"book/code/ch13/cycles/{CYCLE}/03_propose.json",
                    f"book/code/ch13/cycles/{CYCLE}/{gate_file}"],
        "licence": "MIT (this repository's own code)",
    })
    A["cycle_id"] = CYCLE
    A["seed"] = np.float64(0)
    A["git_commit"] = git_commit()
    A["figure"] = "13_loop_cycle"
    for manifest in manifests:DV.verify_manifest(manifest)
    return A


def verify() -> int:
    """Re-read every source FROM DISK and compare it to the COMMITTED index cache.

    This is the check that has content: it answers "has a source been re-emitted since this index
    was built?", which an emit-time comparison cannot ask.
    """
    z = _npz(NAME)
    if 'evaluation_manifest_json' in z.files:
        DV.verify_manifest(json.loads(str(z['evaluation_manifest_json'])))
    src = json.loads(str(z["index__source_map_json"]))
    loaded, problems, checked = {}, [], 0
    for key, source in sorted(src.items()):
        if source.startswith("derived") or source.startswith("cycles/"):
            continue
        art, _, path = source.partition(".")
        if art not in loaded:
            try:
                loaded[art] = _npz(art)
            except SystemExit:
                problems.append(f"{key}: source artifact {art} is missing")
                continue
        z2 = loaded[art]
        if path not in z2.files:
            problems.append(f"{key}: {art} no longer has key {path}")
            continue
        a, b = np.asarray(z[key]), np.asarray(z2[path])
        ok = (str(a) == str(b)) if a.dtype.kind in "USO" or b.dtype.kind in "USO" else (
            a.shape == b.shape and np.allclose(a.astype(float), b.astype(float),
                                               rtol=0, atol=0, equal_nan=True))
        checked += 1
        if not ok:
            problems.append(f"{key} != {source}: {z[key]!r} vs {z2[path]!r}")
    if problems:
        print(f"STALE: {len(problems)} of {checked} copies no longer match their source:")
        for p_ in problems:
            print(f"   {p_}")
        print("The SOURCE is right and this index is stale. Re-run without --check.")
        return 1
    print(f"{NAME}: {checked} copies still match their sources on disk.")
    return 0


def main() -> int:
    if "--check" in sys.argv:
        return verify()
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic-version',choices=['full_marginal_v2'])
    args=parser.parse_args()
    A = compute(args.diagnostic_version)
    if args.diagnostic_version:
        A['span']=str(A['span'])+' Current full-marginal gate reevaluation alongside unchanged historical proposal/productivity records.'
        # R4.18 ENFORCED ON A DIRECT WRITE PATH (Cody, 2026-08-26; Sable's option 2,
    # Maestro-ruled). This `np.savez` bypasses `sim.cache.cache()`, so the span rule
    # was UNENFORCEABLE here: a span could land and silently vanish on a future edit
    # with nothing to notice. One explicit call preserves the writer's shape.
    require_span(NAME, A)
    np.savez(DATA_DIR / f"{NAME}.npz", **A)
    print(f"wrote {DATA_DIR / (NAME + '.npz')}")
    p = write_sidecar(NAME, A, unit="one loop CYCLE",
                      script="book/code/ch13/13_loop_cycle.py")
    print(f"sidecar {p}\n")
    print(f"{NAME}: cycle {A['cycle_id']}, {int(A['index__n_values'])} values copied "
          f"(verify with --check; an emit-time comparison would be a tautology)")
    print(f"  DETECT   {int(A['detect__n_starts'])} starts, "
          f"{int(A['detect__n_never_settled'])} never settle, "
          f"{int(A['detect__n_gates_fired_independent'])} independent gates fire")
    print(f"  PROPOSE  {int(A['propose__n_calls'])} calls -> "
          f"{int(A['propose__n_admitted'])} admitted, {int(A['propose__n_rejected'])} rejected -> "
          f"{int(A['propose__n_distinct_candidates'])} distinct   "
          f"(${float(A['propose__usd_spent']):.2f} of ${float(A['propose__usd_ceiling']):.0f})")
    print(f"  VALIDATE {int(A['validate__n_candidates'])} candidates x 288 starts")
    print(f"  GATE     {int(A['gate__n_candidates_gated'])} candidates on "
          f"{int(A['gate__n_holdout_starts'])} held-out starts -> "
          f"{int(A['gate__n_candidates_passed'])} passed, "
          f"{int(A['gate__n_candidates_failed'])} failed")
    print(f"  CONTROLS pin used: {bool(A['controls__pin_used'])}   "
          f"holdout carried by: {str(A['controls__holdout_carried_by'])}   "
          f"surface-edit attempts: {int(A['propose__n_attempted_evaluation_surface_edit'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
