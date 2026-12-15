#!/usr/bin/env python3
"""Ch13: what the loop COST, per unit of work (MAESTRO RULING CH13-R2 R6).

    python3 book/code/ch13/13_productivity.py --loop w1-001 --single s1-001
    python3 book/code/ch13/13_productivity.py --list          # what cycles exist

Emits `book/figures/data/13_productivity.npz` + `.prov.json` for
`sec:sl-productivity` and `fig:sl-productivity`.

THE UNIT OF WORK IS FIXED BEFORE ANY RUN AND IS IDENTICAL ACROSS ARMS (brief
constraint 1, DESIGN 2.3): ONE ADMITTED CANDIDATE CARRIED FROM PACKET TO A VALIDATED
VERDICT ON THE 36x8 SWEEP. It has an unambiguous start, an unambiguous end and a
machine-checkable success criterion that no arm can argue with. It does not drift
when an arm struggles, because it is read out of the frozen gate spec's own
population rather than restated here.

THREE ARMS, AND ONLY TWO OF THEM ARE MEASURED. Which is which is published as data
(`arm_evidence_status`), not left to a caption:

  loop            MEASURED   K-wide fan-out, admissibility, validation, gate
  single_agent    MEASURED   K=1 on the same packet, same models, same frozen
                             graders, same seeds; the arms differ in fan-out width
                             and in nothing else
  human_reference DESCRIBED  a reference point with its conditioning stated: n = 1,
                             not blind, and that one person wrote the gold. Never
                             drawn like a measured arm (`fig:sl-productivity`'s own
                             spec forbids it). Nothing human has been run.

THE HUMAN'S REVIEW TIME INSIDE THE LOOP IS LOOP TIME (brief constraint 3), and it is
INSTRUMENTED rather than asserted: `authority.py` times each H1-H4 decision as it is
taken and `ledger.py` writes it to the same file as the machine time. A loop that
wins by moving work off the clock has not won, so `wall_s_including_human_review` is
the headline and the machine-only figure sits beside it under a name that says what
it excludes.

NO CLAUDE-VERSUS-KIMI COST COMPARISON APPEARS ANYWHERE (CH12-R2, banked). The Kimi
CLI publishes no token count, no cost and no model echo, so only one side has a
denominator. Latency is the only resource metric both vendors supply, reported P50
and P90 with n, never as a mean.

THIS SCRIPT REFUSES TO INVENT AN ARM. If a cycle for an arm does not exist, that arm
is reported as not-run with the reason, and no key describing it is written. A
productivity ledger that reports a zero for an arm nobody ran is worse than one that
reports nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent            # book/code/ch13
CODE = HERE.parent                                # book/code
REPO = CODE.parents[1]
for _p in (str(CODE), str(HERE / "loop"), str(CODE / "ch12")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ledger                                     # noqa: E402
from sim import cache as simcache                 # noqa: E402

CACHE = "13_productivity"
FAST = __import__("os").environ.get("NVMT_FAST") == "1"

ARMS = ("loop", "single_agent", "human_reference")

#: What an arm's status may be. NOT_RUN is a distinct value from DESCRIBED: an arm
#: nobody ran is not the same as an arm deliberately published as a reference point,
#: and collapsing them loses the only thing a reader needs to know about each.
EVIDENCE_STATUSES = ("MEASURED", "NOT_RUN", "DESCRIBED")

#: Arms that are DESCRIBED BY RULING and can never become MEASURED, whatever is on
#: disk (CH13-R3: human arm = context only, no human measurement path exists).
DESCRIBED_BY_RULING = frozenset({"human_reference"})


def evidence_status(arm: str, block: dict | None) -> str:
    """DERIVED from whether the arm produced numbers, never declared.

    THIS FIELD LIED FOR A WHOLE EMISSION AND THE FILE REFUTED IT THREE TIMES OVER.
    It was a hard-coded dict saying `single_agent: MEASURED` while that arm had never
    run -- contradicted, in the same artifact, by `span` (which said "not run"), by
    `n_arms_measured` (1 against 3 declared) and by the total absence of any
    `single_agent__*` key. A status that is asserted rather than computed is a
    sentence about intent; the reader takes it as a sentence about evidence.

    Same repair as `cost_basis()` in the tuner: derive the classification from the
    data that defines it, so a new state cannot arrive unclassified and an old one
    cannot persist after its evidence is gone.
    """
    if arm in DESCRIBED_BY_RULING:
        return "DESCRIBED"
    return "MEASURED" if block else "NOT_RUN"

HUMAN_ARM_CONDITIONING = (
    "NOT A MEASUREMENT. The only unassisted human available is the author, which "
    "makes the arm n = 1, unblinded, and written by the person who wrote the gold "
    "answer this loop is scored against. Every honest repair costs the arm its "
    "meaning: the author cannot un-know the answer, and a second engineer is not "
    "available. It is printed as a reference point with that conditioning stated, "
    "never drawn like a measured arm, and no ratio anywhere in this chapter has it "
    "as a denominator (CH13-R2 R6; the option is D3 in the design, and D2's "
    "one-directional form was not run).")

# THE SWEEP'S RESOLUTION TRAVELS WITH ITS SHAPE. 36 x 8 reads as 288 independent
# runs and it is not: Ch10's grid enumerates some configurations more than once, so
# the 36 cells hold 26 DISTINCT configurations and the 288 starts are 208 distinct
# runs. Verified here rather than taken on report -- grouping cells by their four
# defining settings gives 26, and simulation-expert reached the same 208 from the
# other direction by splitting the segments (176 healthy + 32 failing). Two
# derivations agreeing is why it is safe to print.
UNIT_OF_WORK = (
    "one admitted candidate carried from the packet to a validated verdict on the "
    "36 cells x 8 seeds sweep of book/code/ch12/case/case_core.py (288 starts, of "
    "which 208 are DISTINCT runs: the grid enumerates 26 distinct configurations "
    "and repeats ten of them)")


# ==========================================================================
# Reading a cycle off disk
# ==========================================================================
def stage_records(cycle_id: str) -> dict:
    """Every `<NN>_<stage>.json` in a cycle directory, keyed by stage name.

    Keyed by the NAME rather than by the number so that inserting a stage does not
    silently re-point every reader. The number orders the files on disk for a human;
    it is not an identifier.
    """
    d = ledger.CYCLES_DIR / cycle_id
    out = {}
    for p in sorted(d.glob("*.json")):
        stem = p.stem
        name = stem.split("_", 1)[1] if "_" in stem and stem.split("_")[0].isdigit() else stem
        try:
            out[name] = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
    return out


def _verdict_items(verdicts) -> list[tuple[str, dict]]:
    """The gate's verdicts as (candidate_id, record) pairs, whatever shape they take.

    The emitter writes a DICT keyed by candidate id; an earlier reading of the
    contract assumed a list, and a list-only check returns ZERO units against a dict
    -- silently, because "no verdicts yet" and "verdicts I cannot parse" looked the
    same. Accepting both shapes and refusing anything else is the difference between
    a reader that reports nothing and one that reports nothing WHILE LOOKING FINE.
    """
    if isinstance(verdicts, dict):
        return sorted(verdicts.items())
    if isinstance(verdicts, list):
        return [(str(v.get("candidate", i)), v) for i, v in enumerate(verdicts)]
    return []


def units_completed(stages: dict) -> tuple[int, str, dict]:
    """(count, basis, split). A unit is complete when a candidate reached a VERDICT.

    A NEGATIVE VERDICT IS STILL A COMPLETED UNIT OF LOOP WORK, and this is the field
    where that has to be said out loud. The ruled unit is "one admitted candidate
    carried from the packet to a validated verdict on the 36x8 sweep" -- carried to a
    verdict, not carried to a PASS. A loop that proposes a repair, validates it and
    is told no by its own frozen gate has done the whole unit of work; scoring only
    the passes would make the loop look more productive the more permissive its gate
    was, which is precisely backwards.

    So the count ships with its split. `n_units_completed` alone must never be read
    as a success count, and the split is what stops it.

    THE BASIS TRAVELS WITH THE COUNT, always. Three different numbers could each be
    called "units of work" here -- calls made, candidates admitted, candidates
    carried to a verdict -- and only the third is the ruled unit.
    """
    gate = stages.get("gate") or stages.get("ab_gate") or {}
    items = _verdict_items(gate.get("verdicts"))
    if items:
        passed = sum(1 for _, v in items
                     if str(v.get("verdict", "")).upper() == "PASS")
        split = {"n_units_passed_the_gate": passed,
                 "n_units_failed_the_gate": len(items) - passed,
                 "verdicts_by_candidate": {k: str(v.get("verdict", "?"))
                                           for k, v in items}}
        return len(items), (
            f"candidates carried to a gate verdict (gate record): {len(items)}, of "
            f"which {passed} PASSED and {len(items) - passed} FAILED. A candidate the "
            f"gate rejected is still a completed unit of loop work."), split
    prop = stages.get("propose") or {}
    if prop:
        return 0, ("no gate record in this cycle, so no candidate reached a verdict; "
                   f"{prop.get('n_admitted', 0)} were admitted and are NOT units"), {}
    return 0, "no propose record and no gate record in this cycle", {}


def percentile_block(values: list[float], name: str) -> dict:
    """P50/P90 with n and range. NEVER a bare mean (playbook 7, CH12-R2 on latency)."""
    v = sorted(float(x) for x in values if x is not None and float(x) == float(x))
    if not v:
        return {f"{name}_n": 0, f"{name}_p50": float("nan"), f"{name}_p90": float("nan"),
                f"{name}_min": float("nan"), f"{name}_max": float("nan")}
    a = np.asarray(v, float)
    return {
        f"{name}_n": len(v),
        f"{name}_p50": float(np.percentile(a, 50)),
        f"{name}_p90": float(np.percentile(a, 90)),
        f"{name}_min": float(a.min()),
        f"{name}_max": float(a.max()),
    }


def arm_block(arm: str, cycle_ids: list[str]) -> dict:
    """Everything measurable about one arm, over one or more cycles."""
    recs, stages_by_cycle = [], {}
    for cid in cycle_ids:
        recs.extend(ledger.read(cid))
        stages_by_cycle[cid] = stage_records(cid)
    s = ledger.summarise(recs)
    calls = [r for r in recs if r["kind"] == "call"]

    units, basis = 0, []
    n_pass = n_fail = 0
    verdicts_by_candidate: dict = {}
    for cid, st in stages_by_cycle.items():
        n, why, split = units_completed(st)
        units += n
        n_pass += int(split.get("n_units_passed_the_gate", 0))
        n_fail += int(split.get("n_units_failed_the_gate", 0))
        verdicts_by_candidate.update(split.get("verdicts_by_candidate", {}))
        basis.append(f"{cid}: {why}")

    machine_wall = s["stage_wall_s_sum"]
    human_wall = s["human_review_s_sum"]
    block = {
        "arm": arm,
        "evidence_status": evidence_status(arm, {"ran": True}),
        "n_cycles": len(cycle_ids),
        "cycle_ids": list(cycle_ids),
        "n_units_completed": units,
        # THE SPLIT SHIPS WITH THE COUNT. `n_units_completed` is not a success count,
        # and without these two beside it somebody will read it as one.
        "n_units_passed_the_gate": n_pass,
        "n_units_failed_the_gate": n_fail,
        "verdicts_by_candidate_json": json.dumps(verdicts_by_candidate, sort_keys=True),
        "units_basis": " | ".join(basis) or "no cycles",
        "n_calls": s["n_calls"],
        "n_calls_by_model": s["n_calls_by_model"],
        "n_stages": s["n_stages"],
        "n_stages_failed": s["n_stages_failed"],
        # THE HEADLINE IS THE ONE THAT INCLUDES THE PERSON. The machine-only figure
        # is published beside it under a name that says what it leaves out, because
        # the difference between the two IS the review bottleneck this chapter says
        # is the most under-reported cost of a loop.
        "wall_s_including_human_review": machine_wall + human_wall,
        "wall_s_machine_only": machine_wall,
        "human_review_s": human_wall,
        "human_review_s_by_gate": s["human_review_s_by_gate"],
        "n_human_gates": s["n_human_gates"],
        "n_human_gates_by_decision": s["n_human_gates_by_decision"],
        "cpu_self_s": s["cpu_self_s_sum"],
        "cpu_children_s_over_valid_spans": s["cpu_children_s_sum_over_valid_spans"],
        "n_spans_with_valid_child_cpu": s["n_spans_with_valid_child_cpu"],
        "n_spans_with_invalid_child_cpu": s["n_spans_with_invalid_child_cpu"],
        # COST, WITH ITS DENOMINATOR AND ITS POPULATION. Only one vendor publishes a
        # cost, so the count of calls that did NOT is published beside the sum rather
        # than folded in as zero.
        "cost_usd_model_under_test": s["cost_usd_model_under_test_sum"],
        "cost_usd_invocation_total": s["cost_usd_invocation_total_sum"],
        "n_calls_with_published_cost": s["n_calls_with_published_cost"],
        "n_calls_without_published_cost": s["n_calls_without_published_cost"],
        # THREE TOKEN COUNTS, NOT ONE, BECAUSE THE OBVIOUS KEY IS THE WRONG ONE. On
        # the first real call a 13,893-byte prompt reported `input_tokens = 2` and
        # `cache_creation_tokens = 18,555`: the CLI routes a long prompt through the
        # prompt cache. `input_tokens_billed` is the number a reader wants and the
        # other two are published beside it so the split is checkable.
        "input_tokens_billed": s["input_tokens_billed_sum"],
        "input_tokens_uncached": s["input_tokens_sum"],
        "cache_creation_tokens": s["cache_creation_tokens_sum"],
        "cache_read_tokens": s["cache_read_tokens_sum"],
        "output_tokens": s["output_tokens_sum"],
        "thinking_tokens": s["thinking_tokens_sum"],
    }
    # Latency is the only resource metric both vendors supply.
    for model in sorted({c["model"] for c in calls}):
        block.update({f"{model}__{k}": v for k, v in percentile_block(
            [c["wall_s"] for c in calls if c["model"] == model], "call_wall_s").items()})
    block.update(percentile_block([c["wall_s"] for c in calls], "call_wall_s_all_models"))

    if units:
        block["wall_s_per_unit_including_human_review"] = \
            block["wall_s_including_human_review"] / units
        block["n_calls_per_unit"] = block["n_calls"] / units
        block["cost_usd_per_unit_claude_only"] = \
            block["cost_usd_model_under_test"] / units
    else:
        # NO PER-UNIT NUMBER WITHOUT A UNIT. A rate whose denominator is zero is not
        # infinity, it is a measurement that was not taken, and writing NaN here
        # rather than omitting the key means a consumer that expects the key gets a
        # value it cannot mistake for a result.
        for k in ("wall_s_per_unit_including_human_review", "n_calls_per_unit",
                  "cost_usd_per_unit_claude_only"):
            block[k] = float("nan")
    return block


# ==========================================================================
# Emission
# ==========================================================================
def _git_commit() -> str:
    import subprocess
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                           text=True, cwd=str(REPO), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                          # pragma: no cover
        return "unknown"


def judge_run_decision(cycle_id: str) -> dict:
    """Whether the blinded rubric was run on a cycle, and WHY, with its own evidence.

    A DECISION NOT TO SPEND IS A METHODS DECISION AND BELONGS IN THE ARTIFACT
    (Maestro, CH13-R3 follow-up): the chapter quotes a key rather than a message, and
    a reader checks the reason against the same cache that carries it.

    IT LIVES HERE AND NOT IN `gate_judge.py` FOR A REASON WORTH RECORDING. The judge's
    runner is inside `surface.EVALUATION_SURFACE`, so ANY edit to it -- including a
    reporting-only one that changes no check, no pattern and no score -- moves
    `grader_sha` and VOIDS every cycle frozen against it. I found that out by making
    exactly that edit and watching the freeze refuse (the third time it fired in this
    session, and the first time on me). The rule is bytes, not intent, which is the
    whole point of it. So reporting about the grader lives outside the graded set.

    THE JUSTIFYING NUMBER IS COMPUTED, NOT TYPED. If the candidate population ever
    becomes diverse, this sentence stops being true and stops being emitted, rather
    than ageing quietly into a false one.
    """
    st = stage_records(cycle_id)
    prop = st.get("propose") or {}
    checks = st.get("transcript_checks") or {}
    n = int(prop.get("n_calls", 0))
    n_distinct = len(prop.get("distinct_signatures", []))
    # THE GROUPING MUST BE THE ONE THE CLAIM IS ABOUT. A first version took the
    # largest group from `n_by_kind`, which partitions by mechanism FAMILY, and
    # reported "80 of 80, 100 per cent propose the same repair" -- false, because
    # three of those eighty carry different parameters and are a different arm. The
    # claim is about the repair, so the grouping is the full (family, params)
    # SIGNATURE: 77 of 80. A coarser partition flatters the sentence it justifies.
    from collections import Counter
    sigs = Counter(r["signature"] for r in prop.get("candidates", [])
                   if r.get("admitted") and r.get("signature"))
    biggest = max(sigs.values()) if sigs else 0
    ran = bool((checks.get("judge") or {}).get("n_pairs_judged"))
    frac = (biggest / n) if n else float("nan")
    return {
        "cycle_id": cycle_id,
        "rubric_run": ran,
        "n_candidates": n,
        "n_distinct_candidates": n_distinct,
        "n_in_the_largest_group": biggest,
        "grouping": "full (mechanism family, parameters) signature, not family alone",
        "frac_in_the_largest_group": frac,
        "reason": (
            "The blinded cross-family rubric was RUN on this cycle."
            if ran else
            f"The blinded cross-family rubric was NOT run on this cycle. Of {n} "
            f"candidates only {n_distinct} are distinct, and {biggest} of them "
            f"({100.0 * frac:.0f} per cent) propose the same repair, so a rubric "
            f"spread over near-duplicates would measure the judge's own variance "
            f"rather than any difference between the answers. The judge is neither "
            f"disabled nor untested -- it is proven on a live call and it is spent "
            f"where the arms genuinely differ, which is the loop-versus-single-agent "
            f"pairing. Skipping it here is a methods decision and is printed as one."),
    }


def funnel_report(cycle_id: str) -> dict:
    """What the parallel fan-out actually bought, per model, per repeat.

    THE CHAPTER'S VERDICT ON THE PARALLEL-PROPOSAL MECHANISM LIVES HERE AS KEYS
    (Maestro, 2026-08-25), so `sec:sl-proposal` quotes a cache rather than a memory.
    The fan-out is the loop's whole difference in kind from a single agent -- Ch12's
    arms each produced ONE diagnosis -- so "did K=8 buy anything over K=1" is the
    question the section exists to answer, and it is answered per model because the
    two models did not behave the same way.

    THE VERDICT SENTENCE IS COMPUTED AND BRANCHED, not stored. Maestro asked for a
    specific framing preserved verbatim; preserving it as a literal would make it a
    claim that survives its own refutation, so the clause is emitted only when the
    arrays support it and the opposite clause is emitted when they do not. The
    wording is his; the decision to print it is the data's.
    """
    from collections import defaultdict
    st = stage_records(cycle_id)
    prop = st.get("propose") or {}
    rows = [r for r in prop.get("candidates", []) if r.get("admitted")]
    per: dict[tuple[str, str], set] = defaultdict(set)
    for r in rows:
        # key shape: propose__<model>__r<repeat>__k<i>
        parts = r["key"].split("__")
        per[(r["model"], parts[2])].add(r.get("signature"))
    models = sorted({m for m, _ in per})
    out: dict = {
        "cycle_id": cycle_id,
        "k_per_fanout": int(prop.get("k", 0)),
        "repeats": int(prop.get("repeats", 0)),
        "n_calls": int(prop.get("n_calls", 0)),
        "n_distinct_candidates": len(prop.get("distinct_signatures", [])),
        "models": models,
    }
    flat_one = []
    for m in models:
        reps = sorted((rep for mm, rep in per if mm == m),
                      key=lambda r: int(r.lstrip("r")))
        counts = [len(per[(m, rep)]) for rep in reps]
        out[f"distinct_per_fanout__{m}"] = counts
        out[f"max_distinct_per_fanout__{m}"] = max(counts) if counts else 0
        if counts and max(counts) == 1:
            flat_one.append(m)
    out["models_whose_fanout_never_varied"] = flat_one
    out["n_models_whose_fanout_never_varied"] = len(flat_one)
    # A THIRD BRANCH, BECAUSE A TWO-BRANCH VERDICT ON A THREE-OUTCOME QUESTION ALWAYS
    # PRINTS A FALSEHOOD FOR THE THIRD. With K=1 a fan-out CANNOT vary -- one call
    # yields one candidate by construction -- so the two branches below both read as
    # findings when neither is one. The single-agent arm emitted exactly that: "K=1
    # and K=1 are the same experiment for 2 of the 2 models", which is arithmetic
    # wearing the clothes of a result.
    if out["k_per_fanout"] <= 1:
        out["verdict"] = (
            f"NOT APPLICABLE at K={out['k_per_fanout']}. A fan-out of one cannot vary: "
            f"one call yields one candidate by construction, so the distinct-per-fan-out "
            f"arrays here carry no information about the model and must not be read "
            f"beside a K>1 arm's as though they did. This arm's contribution to the "
            f"comparison is its TOTAL distinct count "
            f"({out['n_distinct_candidates']} over {out['n_calls']} calls), not its "
            f"per-fan-out spread.")
        return out
    out["verdict"] = (
        "On this packet, widening the fan-out bought almost nothing: K="
        f"{out['k_per_fanout']} and K=1 are the same experiment for "
        + ("one" if len(flat_one) == 1 else str(len(flat_one)))
        + f" of the {len(models)} models ({', '.join(flat_one)} returned a single "
          f"distinct proposal in every one of its {out['repeats']} fan-outs)."
        if flat_one else
        f"Widening the fan-out produced more than one distinct proposal in at least "
        f"one fan-out for every model, so K={out['k_per_fanout']} is not the same "
        f"experiment as K=1 here.")
    return out


def build(arm_cycles: dict[str, list[str]]) -> dict:
    A: dict = {}
    measured, not_run = [], []
    for arm in ARMS:
        cids = [c for c in arm_cycles.get(arm, []) if (ledger.CYCLES_DIR / c).exists()]
        if arm == "human_reference":
            not_run.append(arm)
            continue
        if not cids:
            not_run.append(arm)
            continue
        measured.append(arm)
        for k, v in arm_block(arm, cids).items():
            key = f"{arm}__{k}"
            A[key] = np.asarray(v) if not isinstance(v, (dict, list)) else \
                np.str_(json.dumps(v))

    # One entry per cycle that produced candidates, so the chapter can quote the
    # decision for the cycle it is describing rather than a chapter-wide claim.
    decisions = [judge_run_decision(c) for arm in ARMS
                 for c in (arm_cycles.get(arm) or [])
                 if (ledger.CYCLES_DIR / c).exists()]
    A["judge_run_decisions"] = np.str_(json.dumps(decisions, indent=1))

    # The proposal funnel, per model, per repeat -- under named keys so the chapter
    # quotes them directly rather than re-deriving from a stage record.
    funnels = [funnel_report(c) for arm in ARMS for c in (arm_cycles.get(arm) or [])
               if (ledger.CYCLES_DIR / c).exists()]
    A["funnel_reports"] = np.str_(json.dumps(funnels, indent=1))
    for f in funnels:
        c = f["cycle_id"]
        A[f"funnel__{c}__k_per_fanout"] = np.asarray(f["k_per_fanout"])
        A[f"funnel__{c}__repeats"] = np.asarray(f["repeats"])
        A[f"funnel__{c}__n_calls"] = np.asarray(f["n_calls"])
        A[f"funnel__{c}__n_distinct_candidates"] = np.asarray(f["n_distinct_candidates"])
        A[f"funnel__{c}__verdict"] = np.str_(f["verdict"])
        A[f"funnel__{c}__n_models_whose_fanout_never_varied"] = np.asarray(
            f["n_models_whose_fanout_never_varied"])
        for m in f["models"]:
            A[f"funnel__{c}__distinct_per_fanout__{m}"] = np.asarray(
                f[f"distinct_per_fanout__{m}"])
    A["n_cycles_with_the_rubric_run"] = np.asarray(
        sum(1 for d in decisions if d["rubric_run"]))
    A["n_cycles_with_the_rubric_declined"] = np.asarray(
        sum(1 for d in decisions if not d["rubric_run"]))

    # THE HUMAN ARM'S REFERENCE POINT (CH13-R3: context only, no human measurement).
    # Recomputed from git by simulation-expert's `arc_reference.arc()`, imported rather
    # than copied so there is one derivation of it in the repository.
    #
    # ITS CAVEATS TRAVEL WITH IT, IN THE SAME OBJECT, and that is the entire reason it
    # is safe to publish. The arc is wall clock between commits and not labour; every
    # step of it was agent-assisted, so it contains no unassisted-human interval at
    # all; it contains NO DISCOVERY interval, because the failure and its diagnosis
    # were produced in the same wave, so the twenty-minute figure measures
    # implementation and not fixing; and n = 1. `do_not_quote_as` names the three
    # things it must never be read as. A reference point whose conditioning can be
    # separated from its numbers becomes a measured arm the first time somebody
    # quotes the number alone.
    try:
        import arc_reference
        arc = arc_reference.arc()
    except Exception as exc:                               # noqa: BLE001
        arc = {"unavailable": f"{type(exc).__name__}: {exc}"}
    A["human_reference__arc_json"] = np.str_(json.dumps(arc, indent=1))
    A["human_reference__arc_is_a_measurement"] = np.asarray(
        bool(arc.get("is_a_measurement", False)))
    A["human_reference__arc_do_not_quote_as"] = np.str_(
        str(arc.get("do_not_quote_as", "")))
    A["human_reference__arc_n_caveats"] = np.asarray(len(arc.get("caveats", [])))

    A["arms"] = np.asarray(list(ARMS), dtype=object)
    # COMPUTED FROM WHAT WAS EMITTED, not declared. `measured` is the list of arms
    # that produced a block above; anything else is NOT_RUN unless it is DESCRIBED by
    # ruling. Built here, after the loop, so it cannot disagree with the keys.
    status = {a: evidence_status(a, {"ran": True} if a in measured else None)
              for a in ARMS}
    A["arm_evidence_status"] = np.str_(json.dumps(status))
    # THE CONTRADICTION THAT WAS SHIPPED IS NOW IMPOSSIBLE, and asserted here rather
    # than trusted: an arm may not be MEASURED without at least one numeric key, and
    # may not carry numeric keys while claiming NOT_RUN.
    for a, st in status.items():
        has_keys = any(k.startswith(f"{a}__n_calls") for k in A)
        if st == "MEASURED" and not has_keys:
            raise RuntimeError(
                f"arm {a!r} is marked MEASURED and emitted no numeric key. That is the "
                f"defect this derivation replaced; refusing to write it again.")
        if st == "NOT_RUN" and has_keys:
            raise RuntimeError(
                f"arm {a!r} is marked NOT_RUN and emitted numeric keys.")
    A["arms_measured"] = np.asarray(measured, dtype=object)
    A["arms_not_run"] = np.asarray(not_run, dtype=object)
    A["n_arms_measured"] = np.asarray(len(measured))
    A["n_arms_declared"] = np.asarray(len(ARMS))
    A["unit_of_work"] = np.str_(UNIT_OF_WORK)
    A["human_reference__conditioning"] = np.str_(HUMAN_ARM_CONDITIONING)
    A["human_reference__was_run"] = np.asarray(False)

    A["span"] = np.str_(
        "Ch13 loop cycles on this machine: "
        + (", ".join(f"{arm}={arm_cycles.get(arm) or 'not run'}" for arm in ARMS))
        + f". Unit of work: {UNIT_OF_WORK}. The human arm was NOT run and carries no "
          "measured key. Every wall-clock figure is one machine, one operator, one "
          "sitting; it is a cost record, not a benchmark."
    )
    A["fast_arm"] = np.asarray(bool(FAST))
    A["data_source_kind"] = np.str_(
        "real (live CLI invocations of two commercial models, timed as they ran) for "
        "the measured arms; the human arm is DESCRIBED and was not run")
    A["licence"] = np.str_("MIT, with the rest of book/code/")
    # THE EMISSION NAMES ITS OWN COMMIT. Every other Ch13 cache publishes this and
    # this one did not, so a figure's sidecar could not name the emission it drew
    # from -- exactly the fact a reader needs when a cache moves under a figure, and
    # this one moved twice in a day.
    A["git_commit"] = np.str_(_git_commit())
    A["definitions"] = np.str_(json.dumps({
        "unit_of_work": UNIT_OF_WORK,
        "sweep_resolution": "36 cells x 8 seeds = 288 starts, 208 DISTINCT. Any "
                            "sentence quoting 288 owes the 208, and any sentence "
                            "quoting a segment's start count owes its distinct count "
                            "too (healthy_cells 248/176, failing_cells 40/32). The "
                            "repeats are Ch10's grid enumerating some configurations "
                            "more than once, not a sampling choice.",
        "n_units_completed": "candidates carried to a gate VERDICT, pass or fail. NOT "
                             "a success count: a candidate the frozen gate rejected "
                             "has still consumed a full unit of loop work, and scoring "
                             "only the passes would make a loop look more productive "
                             "the more permissive its gate was. Read it with "
                             "`n_units_passed_the_gate` and `n_units_failed_the_gate`, "
                             "which always ship beside it.",
        "call": "one CLI invocation. Not a candidate: K candidates per fan-out and R "
                "fan-outs give K*R*models calls.",
        "candidate": "one proposal that parsed and passed admissibility. Not a unit "
                     "of work until it reaches a gate verdict.",
        "cycle": "one pass of the loop, identified by (cycle_id, packet_sha, "
                 "grader_sha, seed_set).",
        "wall_s_including_human_review": "stage wall clock PLUS every H1-H4 review "
                                         "second. This is the headline: review time "
                                         "inside the loop is loop time (CH13-R2 R6).",
        "wall_s_machine_only": "the same sum with the human seconds removed. Named "
                               "for what it excludes so it cannot be quoted as the "
                               "cost of the loop.",
        "cpu_children_s_over_valid_spans": "child CPU summed ONLY over spans that ran "
                                           "alone. RUSAGE_CHILDREN is process-global, "
                                           "so a span that overlapped another would "
                                           "attribute its sibling's children to "
                                           "itself; those spans publish null and are "
                                           "counted separately.",
        "cost_usd_model_under_test": "Claude only, and only over calls that published "
                                     "a cost. The Kimi CLI publishes none, so there "
                                     "is NO cross-vendor cost comparison in this "
                                     "chapter and the uncosted call count ships "
                                     "beside every sum.",
        "input_tokens_billed": "input_tokens + cache_creation_tokens + "
                               "cache_read_tokens. THE KEY TO QUOTE. The CLI routes "
                               "most of a long prompt through the prompt cache, so the "
                               "field literally named `input_tokens` held 2 of 18,557 "
                               "on this chapter's first real call; quoting it as the "
                               "input cost understates it by four orders of magnitude.",
        "call_wall_s_p50": "latency percentile over calls, the only resource metric "
                           "both vendors supply. Never reported as a mean.",
        "evidence_status": "DERIVED, never declared. MEASURED means the arm produced "
                           "numeric keys in THIS cache; NOT_RUN means it produced none; "
                           "DESCRIBED means it is a reference point that cannot be "
                           "measured by ruling (the human arm). The field was "
                           "hard-coded once and shipped `single_agent: MEASURED` for "
                           "an arm that had never run, contradicted three ways inside "
                           "the same file. It is now computed from the emitted keys "
                           "and asserted against them before writing.",
    }))
    A["how_to_read"] = np.str_(
        "(0) TWO ARMS ARE MEASURED AND ONE IS NOT. `arm_evidence_status` says which. "
        "The human arm has no measured key at all, by design: it is n = 1, unblinded, "
        "and the one person available wrote the gold. No ratio in this chapter has it "
        "as a denominator.\n"
        "(1) THE HEADLINE WALL CLOCK INCLUDES THE PERSON. "
        "`*__wall_s_including_human_review` is the number to quote; "
        "`*__wall_s_machine_only` is beside it and is named for what it drops. The "
        "difference is the review bottleneck.\n"
        "(2) COST IS CLAUDE-ONLY AND SAYS SO. Only one vendor publishes a cost, so "
        "every cost key carries `n_calls_without_published_cost`. There is no "
        "Claude-versus-Kimi dollar figure anywhere in this book.\n"
        "(2a) A UNIT IS A CANDIDATE CARRIED TO A VERDICT, NOT TO A PASS. Both of W1's "
        "candidates were rejected by the frozen gate and both are completed units: the "
        "loop proposed, validated and was told no, which is the whole cycle. "
        "`n_units_passed_the_gate` and `n_units_failed_the_gate` ship beside the total "
        "so it cannot be read as a success count.\n"
        "(2a) A UNIT IS A CANDIDATE CARRIED TO A VERDICT, not to a PASS. Both of W1's "
        "candidates were rejected by the frozen gate and both are completed units: "
        "the loop proposed, validated and was told no, which is the whole cycle. "
        "`n_units_passed_the_gate` and `n_units_failed_the_gate` ship beside the "
        "total so it cannot be read as a success count.\n"
        "(3) A COUNT IS NOT A UNIT OF WORK. Calls, admitted candidates and completed "
        "units are three different denominators; `*__units_basis` states which cycles "
        "produced a verdict and which did not.\n"
        "(4) EVERY PER-UNIT RATE IS NaN WHEN NO UNIT COMPLETED. That is a measurement "
        "that was not taken, not a zero and not an infinity.\n"
        "(5) THIS IS A COST RECORD, NOT A BENCHMARK. One machine, one operator, one "
        "sitting, no repeats of the wall clock itself. Latency percentiles have an n; "
        "the stage clocks do not, and a second run of the same cycle would differ."
    )
    return A


def mark_historical_evaluation():
    """Label existing cost/outcome records without replaying or changing them."""
    import hashlib
    path=simcache.DATA_DIR/f"{CACHE}.npz"
    # This repository-owned historical cache contains legacy object-valued metadata.
    with np.load(path,allow_pickle=True) as z:A={k:z[k] for k in z.files}
    note=("Historical original-cycle productivity, including original gate outcomes and "
          "unit-completion decisions. Full-marginal-v2 results are separate reevaluations "
          "of existing candidates; no model calls, proposals, search, or human-review "
          "clocks were replayed. Current reevaluation cost is not added to historical productivity.")
    record={'meaning':note,'input_cache_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'producer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'original_gate_sha256':{c:hashlib.sha256((HERE/'cycles'/c/'06_gate.json').read_bytes()).hexdigest()
                                    for c in ('w1-001','s1-001')}}
    A['historical_evaluation_note']=note
    A['historical_evaluation_manifest_json']=json.dumps(record)
    np.savez_compressed(path,**A)
    side=path.with_suffix('.prov.json');metadata=json.loads(side.read_text())
    metadata['historical_evaluation_note']=note;metadata['historical_evaluation_manifest']=record
    side.write_text(json.dumps(metadata,indent=2)+'\n')
    print('Historical productivity labeled; all original arrays and outcomes preserved.')
    return 0


def main(argv=None) -> int:
    if '--historical-metadata-only' in (sys.argv[1:] if argv is None else argv):
        return mark_historical_evaluation()
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--loop", nargs="*", default=[], help="cycle id(s) for the loop arm")
    ap.add_argument("--single", nargs="*", default=[],
                    help="cycle id(s) for the single-agent arm")
    ap.add_argument("--list", action="store_true", help="show the cycles on disk")
    args = ap.parse_args(argv)

    if args.list or (not args.loop and not args.single):
        have = sorted(p.name for p in ledger.CYCLES_DIR.glob("*") if p.is_dir())
        print(f"cycles on disk: {have or 'none'}")
        for c in have:
            st = stage_records(c)
            n, why = units_completed(st)
            print(f"   {c:20s} stages={sorted(st)}  units={n}  ({why})")
        if not args.list:
            print("\nRefusing to emit without at least one arm's cycles. An arm nobody "
                  "ran is reported as not-run, never as a zero.")
            return 2
        return 0

    A = build({"loop": args.loop, "single_agent": args.single})
    decisions = json.loads(str(A["judge_run_decisions"]))
    funnels = json.loads(str(A["funnel_reports"]))
    arc = json.loads(str(A["human_reference__arc_json"]))
    simcache.require_span(CACHE, A)
    name = f"{CACHE}_fast" if FAST else CACHE
    np.savez(simcache.DATA_DIR / f"{name}.npz", **A)

    scalars = {k: (float(np.asarray(A[k])) if np.asarray(A[k]).dtype.kind in "fiub"
                   else str(np.asarray(A[k])))
               for k in sorted(A) if np.asarray(A[k]).ndim == 0}

    # U4: AN ARRAY-VALUED HEADLINE MUST NOT VANISH SILENTLY. The scalar filter
    # above is right -- `headline_numbers` is what a reader QUOTES -- but a key
    # dropped without trace is indistinguishable from a key that was never
    # emitted, and that cost Ch11 a demo whose own headline could not be read.
    # So the NAMES of the dropped ones ship, pointing at the npz.
    not_scalar = sorted(k for k in A if k.startswith("headline__")
                        and np.asarray(A[k]).ndim != 0)
    (simcache.DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:sl-productivity (sec:sl-productivity)",
        "script": "book/code/ch13/13_productivity.py",
        "produced_from": [f"book/code/ch13/cycles/{c}/ledger.jsonl"
                          for c in (args.loop + args.single)],
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": str(A["data_source_kind"]),
        "licence": str(A["licence"]),
        "span": str(A["span"]),
        "git_commit": str(A["git_commit"]),
        "unit_of_work": UNIT_OF_WORK,
        "arm_evidence_status": json.loads(str(A["arm_evidence_status"])),
        "human_arm_conditioning": HUMAN_ARM_CONDITIONING,
        "human_arm_arc_reference": arc,
        "judge_run_decisions": decisions,
        "funnel_reports": funnels,
        "definitions": json.loads(str(A["definitions"])),
        "how_to_read": str(A["how_to_read"]),
        "headline_numbers": scalars,
        "headline_numbers_not_scalar": not_scalar,
        "withdrawn_names": {
            "13_cost_ledger": (
                "the design's first name for this cache, withdrawn in favour of "
                "`13_productivity` (the skeleton's own caption). Recorded so a "
                "stale-claim grep for the old name lands somewhere.")},
    }, indent=2) + "\n")
    print(f"wrote book/figures/data/{name}.npz + .prov.json")
    for arm in ARMS:
        st = json.loads(str(A["arm_evidence_status"]))[arm]
        u = A.get(f"{arm}__n_units_completed")
        print(f"   {arm:16s} {st:10s} units={int(u) if u is not None else '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
