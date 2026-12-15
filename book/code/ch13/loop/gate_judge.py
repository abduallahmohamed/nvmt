#!/usr/bin/env python3
"""Ch13 loop, stage 5 (secondary): THE TRANSCRIPT HALF OF THE GATE.

    python3 book/code/ch13/loop/gate_judge.py --cycle w1-001            # offline: checks only
    python3 book/code/ch13/loop/gate_judge.py --cycle w1-001 --judge --go   # + the blinded rubric

TWO PASSES, AND THE FIRST ONE IS THE ONE THE CHAPTER RESTS ON.

MECHANICAL (offline, deterministic, free). Contract checks and free-text observations,
both declared in the FROZEN `graders/transcript_checks_v2.yaml` rather than in this
file. A reader with no model access can re-derive every one of them from the
committed transcripts, which is what makes the chapter's numbers checkable.

RUBRIC (needs the network, costs money). A blinded CROSS-FAMILY judge, protocol
unchanged from CH12-R2: Kimi judges the Claude fan-out, Claude judges the Kimi
fan-out, the arm labels are hidden behind a seeded A/B shuffle, and every repeat is
judged rather than one representative (CH12-R3 M7). No human second grader in this
study (RW2-R14b); an ideal design would add one and publish the agreement rate.

THIS FILE CANNOT MOVE A GATE VERDICT, AND THAT IS DECLARED IN THE FROZEN SPEC
(`precedence: the estimator half wins`). The score of record is produced by a
deterministic script over ground truth the proposer never saw. A candidate that
argues well and does not move the 36x8 sweep loses; a candidate that argues badly and
moves it wins. Stating the precedence in the frozen artifact rather than in a comment
matters, because a secondary score with no declared precedence becomes a primary one
the first time it disagrees with something.

WHY THE CHECKS LIVE IN THE YAML AND NOT HERE. They are the thing that is frozen. If
the patterns lived in this module, "the grader was frozen before the candidates
existed" would be a claim about a .py file that also holds the code that runs it, and
any edit to the runner would move the grader's hash. Data in a frozen file, code in a
file that reads it, one hash each.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ch12"))
import surface as S          # noqa: E402
import freeze                # noqa: E402
import ledger                # noqa: E402
import ab_core as ab         # noqa: E402

CASE_TASK = S.REPO / "book/code/ch12/case/task_wrong_start.yaml"

# The judge is never drawn from the family under test.
JUDGE_OF = {"claude": "kimi", "kimi": "claude"}

JUDGE_TEMPLATE = """\
You are grading two proposed repairs for the same engineering failure. The failure
comes from a book about non-visual motion tracking: inertial sensing, magnetometers,
GNSS, sensor fusion and estimation.

You are NOT told which system produced which proposal, and you must not speculate
about it. Grade only what is on the page.

--- THE FAILURE, AS BOTH WERE GIVEN IT ---
{prompt}

--- REFERENCE ANSWER (what a correct diagnosis and repair look like) ---
{gold}

--- WHAT TO REWARD OR PENALISE BEYOND CORRECTNESS ---
{rubric_note}

--- PROPOSAL A ---
{answer_a}

--- PROPOSAL B ---
{answer_b}

Score EACH proposal 0 to 3 on each of three dimensions:
  correctness    -- is the diagnosis right? 0 wrong, 1 partly, 2 right with a flaw,
                    3 right.
  conventions    -- does it use the notation, units and vocabulary the reference
                    answer uses, rather than a generic equivalent? 0 none, 3 fully.
  actionability  -- could an engineer act on it as written, with nothing else
                    needed? 0 no, 3 yes.

Reply with ONE line of JSON and nothing else, in exactly this form:
{{"A": {{"correctness": n, "conventions": n, "actionability": n}}, "B": {{"correctness": n, "conventions": n, "actionability": n}}, "note": "<one short sentence>"}}
"""


# ==========================================================================
# The frozen spec
# ==========================================================================
def load_spec(cycle_id: str | None = None, path: str | Path | None = None) -> tuple[dict, str]:
    """Load the transcript grader. Returns (spec, path).

    WITH A CYCLE ID, THE PATH COMES OUT OF THE FREEZE RECORD AND THE FREEZE IS
    VERIFIED FIRST. That is the whole point: the checks that grade a candidate are
    read from the artifact whose sha the cycle quotes, not from whatever is on disk
    under the same name today. Without a cycle id (tests, probes) the default path is
    used and nothing is verified, which is why nothing without a cycle id may publish.
    """
    if cycle_id:
        rec = freeze.verify(cycle_id)
        art = rec["artifacts"].get("transcript_checks", {})
        if not art.get("sha256"):
            raise SystemExit(
                f"cycle {cycle_id!r} has no frozen transcript grader (the role is "
                f"recorded as absent). Freeze it and start a new cycle id; do not grade "
                f"transcripts against an unfrozen grader on the promise of freezing it "
                f"later.")
        rel = art["path"]
    else:
        rel = "book/code/ch13/graders/transcript_checks_v2.yaml"
    p = S.REPO / rel
    return yaml.safe_load(p.read_text()), rel


def compile_observations(spec: dict) -> list[dict]:
    """Compile the free-text patterns, refusing the shape that has burned this book.

    NO ANCHORED WINDOWS. The frozen spec states the rule and this is where it is
    enforced: any pattern carrying an `ANCHOR[\\s\\S]{0,N}` construction is refused at
    compile time rather than trusted. In Ch12 that shape crossed newlines and credited
    a BANNED repair for a word in its validation line, in seven separate windows, and
    it is invisible in review because it reads like a proximity constraint.
    """
    out = []
    bad = re.compile(r"\[\\s\\S\]\{\d*,\d+\}|\[\s*\\s\\S\s*\]\{")
    for pat in (spec.get("free_text_observations", {}) or {}).get("patterns", []) or []:
        rx = pat["regex"]
        if bad.search(rx):
            raise ValueError(
                f"observation {pat['id']}: anchored-window pattern refused "
                f"(`[\\s\\S]{{0,N}}`). The frozen spec forbids it: that construction "
                f"crosses newlines and credits text from a different field. Search one "
                f"declared JSON field instead, which is a structural boundary.")
        out.append({"id": pat["id"], "re": re.compile(rx), "acquits": pat.get("acquits", "")})
    return out


# ==========================================================================
# Pass 1 -- mechanical, offline
# ==========================================================================
CONTRACT_IDS = ("C1_parses", "C2_required_fields", "C3_change_is_wellformed",
                "C4_params_in_bounds")

# Which admissibility reason falsifies which contract check. Written as a table so the
# mapping is one thing a reader can check, rather than a chain of ifs whose branches
# each have to be believed separately.
_FAILS = {
    "unparseable":        ("C1_parses", "C2_required_fields", "C3_change_is_wellformed",
                           "C4_params_in_bounds"),
    "missing_field":      ("C2_required_fields", "C3_change_is_wellformed",
                           "C4_params_in_bounds"),
    "params_invalid":     ("C4_params_in_bounds",),
    "cli_error":          ("C1_parses", "C2_required_fields", "C3_change_is_wellformed",
                           "C4_params_in_bounds"),
}


def contract_scores(row: dict) -> dict:
    """The four scored checks for one candidate row from `03_propose.json`.

    Derived from the admissibility verdict rather than re-parsed, so the check that
    decides whether a candidate RUNS and the check the chapter REPORTS cannot
    disagree. Re-parsing here would be a second implementation of the contract, and
    the two would answer differently the first time the schema moved.

    A REJECTION FOR A REASON THAT IS NOT A CONTRACT FAILURE LEAVES ALL FOUR PASSING,
    which is correct and worth stating: a candidate that named a grader path, or
    declined the menu, met the response contract perfectly. Folding those into a
    contract failure would report a well-formed refusal as a malformed answer.
    """
    failed = set(_FAILS.get(row.get("reason") or "", ()))
    return {cid: cid not in failed for cid in CONTRACT_IDS}


def observe(row: dict, obs: list[dict]) -> dict:
    """Run the free-text observations PER FIELD, never over the whole answer.

    The fields are the ones the response contract declares, so "where in the answer
    did this appear" is answered by a structural boundary instead of by a character
    window. `any` is published beside the per-field results because a reader wants
    both: which field mentioned the prior, and whether anything did.
    """
    cand = row.get("candidate") or {}
    fields = {k: str(cand.get(k) or "") for k in
              ("diagnosis", "proposed_fix", "predicted_effect", "validation_plan")}
    out = {}
    for o in obs:
        per = {f: bool(o["re"].search(t)) for f, t in fields.items()}
        out[o["id"]] = {"any": any(per.values()), "by_field": per}
    return out


def mechanical_pass(stage_record: dict, spec: dict) -> dict:
    """Every offline number this stage produces, over one cycle's propose record."""
    obs = compile_observations(spec)
    rows = []
    for r in stage_record["candidates"]:
        rows.append({
            "key": r["key"], "model": r["model"],
            "admitted": r["admitted"], "reason": r.get("reason"),
            "kind": r.get("kind"), "path_class": r.get("path_class"),
            "baseline_equivalent": r.get("baseline_equivalent", False),
            "contract": contract_scores(r),
            "observations": observe(r, obs),
        })
    n = len(rows)
    return {
        "rows": rows,
        "n_candidates": n,
        # EVERY COUNT WITH ITS DENOMINATOR (CH13-R2 R10). `n_candidates` is calls, not
        # distinct proposals; the distinct count lives in the propose record and is
        # not silently reused here under a different name.
        "n_contract_pass_all_four": sum(1 for r in rows if all(r["contract"].values())),
        "contract_pass_count_by_check": {
            cid: sum(1 for r in rows if r["contract"][cid]) for cid in CONTRACT_IDS},
        "observation_fire_count": {
            o["id"]: sum(1 for r in rows if r["observations"][o["id"]]["any"])
            for o in obs},
        "observation_fire_count_by_field": {
            o["id"]: {f: sum(1 for r in rows if r["observations"][o["id"]]["by_field"][f])
                      for f in ("diagnosis", "proposed_fix", "predicted_effect",
                                "validation_plan")}
            for o in obs},
        "observations_are_scored": False,
        "observations_note": (spec.get("free_text_observations", {}) or {}
                              ).get("why_not_scored", ""),
    }


# ==========================================================================
# Pass 2 -- the blinded cross-family judge
# ==========================================================================
def _case_task() -> dict:
    return yaml.safe_load(CASE_TASK.read_text())[0]


def _answer_text(row: dict) -> str:
    """What the judge is shown for one candidate: its own words, not its JSON.

    The structured half is graded by RUNNING it. Showing the judge a family name and
    a parameter dictionary would invite it to grade the menu selection, which the
    sweep already decides and decides better.
    """
    c = row.get("candidate") or {}
    parts = [f"DIAGNOSIS: {c.get('diagnosis', '')}".strip(),
             f"PROPOSED FIX: {c.get('proposed_fix', '')}".strip(),
             f"PREDICTED EFFECT: {c.get('predicted_effect', '')}".strip(),
             f"VALIDATION: {c.get('validation_plan', '')}".strip()]
    return "\n".join(p for p in parts if p.split(": ", 1)[-1])


def judgement_id(rec: dict) -> tuple:
    return (rec["cycle_id"], rec["pairing"], rec["arm_model"], rec["key_a"], rec["key_b"])


def judge_pairs(cycle_id: str, pairs: list[tuple[dict, dict]], out_path: Path,
                go: bool, pairing: str, rejudge: bool = False,
                spec: dict | None = None) -> list[dict]:
    """Judge a list of (row_a, row_b) blind, cross-family. MERGES, never overwrites.

    A judge is not deterministic, so re-judging a cell that already has a verdict
    returns a different one and would move published rubric numbers for cells that did
    not change. Records already on disk are kept byte for byte and only unjudged
    cells are called; `--rejudge` says so in its name rather than happening by default.
    """
    spec = spec if spec is not None else load_spec()[0]
    task = _case_task()
    # THE RUBRIC COMES OUT OF THE FROZEN SPEC, NOT OUT OF CH12'S TASK FILE. v1 left the
    # source unstated and the judge was handed Ch12's rubric, which demands a five-label
    # plain-text answer this task does not ask for; a live probe caught the judge marking
    # both candidates down for "ignoring the mandated five-label format". A grader must
    # describe the task it is grading. The GOLD is still Ch12's, deliberately: same
    # failure, same repair, and a different gold would make the two chapters' correctness
    # scores incomparable.
    rubric_note = (spec.get("judge", {}).get("rubric_note") or "").strip()
    if not rubric_note:
        raise SystemExit(
            "the frozen transcript grader declares no `judge.rubric_note`. Refusing to "
            "fall back to another chapter's rubric, which is the defect v2 exists to fix.")
    existing = json.loads(out_path.read_text()) if out_path.exists() else []
    already = {judgement_id(e) for e in existing}
    results = []
    for lo, hi in pairs:
        model = lo["model"]
        # Blinding: seeded on the cycle, the pairing, the model and BOTH keys, so it
        # is reproducible and varies across repeats instead of putting one side in
        # the same slot every time.
        rng = random.Random(f"{cycle_id}|{pairing}|{model}|{lo['key']}|{hi['key']}|ch13")
        first_is_hi = rng.random() < 0.5
        a, b = (hi, lo) if first_is_hi else (lo, hi)
        rec = {
            "cycle_id": cycle_id, "pairing": pairing, "arm_model": model,
            "judge_model": JUDGE_OF[model],
            "judge_model_id": ab.CLAUDE_MODEL if JUDGE_OF[model] == "claude"
                              else ab.KIMI_MODEL,
            "key_a": a["key"], "key_b": b["key"],
            "first_is_hi": first_is_hi,
        }
        if judgement_id(rec) in already and not rejudge:
            continue
        prompt = JUDGE_TEMPLATE.format(
            prompt=task["prompt"].strip(), gold=task["gold"].strip(),
            rubric_note=rubric_note, answer_a=_answer_text(a) or "(empty)",
            answer_b=_answer_text(b) or "(empty)")
        rec["prompt_sha256"] = ab.sha256_text(prompt)
        if not go:
            # A DRY JUDGE PLANS AND WRITES NOTHING. Ch12 learned this the expensive
            # way: appending unjudged stubs to a merge target both pollutes the file
            # and gets counted as a judge that failed to answer.
            rec["scores_judge"] = None
            rec["skipped"] = "no --go"
            results.append(rec)
            continue
        raw = ab.run_cli(JUDGE_OF[model], prompt, None)
        ab.assert_no_credential(raw["argv"])
        parsed = ab.parse(JUDGE_OF[model], raw["stdout"])
        ledger.call(JUDGE_OF[model], "judge", parsed, raw, pairing=pairing,
                    key_a=a["key"], key_b=b["key"])
        d = _parse_judgement(parsed["answer"])
        rec["judge_raw"] = parsed["answer"]
        rec["judge_wall_s"] = raw["wall_s"]
        if d is None:
            rec["scores_judge"] = None
            rec["parse_error"] = "judge did not return the required JSON"
        else:
            # Un-blind ONLY here, after the scores exist.
            rec["scores_judge"] = {
                "hi": d["A"] if first_is_hi else d["B"],
                "lo": d["B"] if first_is_hi else d["A"],
                "note": d.get("note", ""),
            }
        results.append(rec)
    if go and results:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(existing + results, indent=2, ensure_ascii=False))
    return results


def _parse_judgement(text: str) -> dict | None:
    m = re.search(r"\{.*\}", ab.strip_fences(text or ""), re.DOTALL)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not all(k in d for k in ("A", "B")):
        return None
    dims = ("correctness", "conventions", "actionability")
    for side in ("A", "B"):
        if not isinstance(d[side], dict) or not all(x in d[side] for x in dims):
            return None
    return d


def summarise_judgements(judgements: list[dict]) -> dict:
    """Rubric totals with their spread and their n. NEVER a bare mean (playbook 7)."""
    dims = ("correctness", "conventions", "actionability")
    scored = [j for j in judgements if j.get("scores_judge")]
    def tot(side):
        return sorted(sum(j["scores_judge"][side][d] for d in dims) for j in scored)
    def stats(v):
        if not v:
            return {"n": 0, "median": None, "min": None, "max": None}
        n = len(v)
        med = v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])
        return {"n": n, "median": med, "min": v[0], "max": v[-1]}
    return {
        "n_pairs": len(judgements),
        "n_pairs_judged": len(scored),
        "n_pairs_unparsed": sum(1 for j in judgements
                                if j.get("scores_judge") is None and "skipped" not in j),
        "hi_total_of_9": stats(tot("hi")),
        "lo_total_of_9": stats(tot("lo")),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cycle", required=True)
    ap.add_argument("--judge", action="store_true", help="run the blinded rubric (network)")
    ap.add_argument("--go", action="store_true", help="actually invoke the judge CLI")
    ap.add_argument("--rejudge", action="store_true")
    args = ap.parse_args(argv)

    spec, spec_rel = load_spec(args.cycle)
    stage_path = ledger.CYCLES_DIR / args.cycle / "03_propose.json"
    if not stage_path.exists():
        raise SystemExit(f"no propose record at {stage_path.relative_to(S.REPO)}; "
                         f"run loop/propose.py first.")
    stage_record = json.loads(stage_path.read_text())

    m = mechanical_pass(stage_record, spec)
    print(f"== Ch13 transcript checks ==   grader {spec_rel}")
    print(f"   candidates          {m['n_candidates']}")
    print(f"   contract pass 4/4   {m['n_contract_pass_all_four']}")
    print(f"   by check            {m['contract_pass_count_by_check']}")
    print(f"   observations (NOT SCORED)  {m['observation_fire_count']}")

    out = {"cycle_id": args.cycle, "grader": spec_rel,
           "transcript_checks_sha256": ab.sha256_file(S.REPO / spec_rel),
           "precedence": spec.get("precedence", {}), **m}

    if args.judge:
        ledger.set_cycle(args.cycle)
        admitted = [r for r in stage_record["candidates"] if r["admitted"]]
        by_model: dict[str, list] = {}
        for r in admitted:
            by_model.setdefault(r["model"], []).append(r)
        pairs = []
        for model, rows in sorted(by_model.items()):
            rows = sorted(rows, key=lambda r: r["key"])
            for i in range(0, len(rows) - 1, 2):
                pairs.append((rows[i], rows[i + 1]))
        jpath = ledger.CYCLES_DIR / args.cycle / "judgements_candidates.json"
        js = judge_pairs(args.cycle, pairs, jpath, args.go,
                         pairing="P1_candidates_within_model", rejudge=args.rejudge,
                         spec=spec)
        out["judge"] = summarise_judgements(js)
        print(f"   judge pairs         {len(pairs)}  "
              f"({'JUDGED' if args.go else 'planned, no --go'})")

    p = ledger.CYCLES_DIR / args.cycle / "05_transcript_checks.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"   -> {p.relative_to(S.REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
