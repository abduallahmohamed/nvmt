#!/usr/bin/env python3
"""Score the committed Ch12 A/B transcripts.

    python3 book/code/ch12/12_ab_score.py              # mechanical only, no network
    python3 book/code/ch12/12_ab_score.py --judge --go # + the blinded rubric (costs money)

TWO SCORES, AND THE FIRST ONE IS LOAD-BEARING.

MECHANICAL (primary, offline, deterministic). Every check runs against the
committed transcripts with no model access and no credentials, so a reader can
re-derive every headline number in this chapter from files in the repository.
This pass is free, it is repeatable to the byte, and it is what the chapter's
claim rests on.

RUBRIC (secondary, needs the network). A blinded, CROSS-FAMILY judge: Kimi scores
the Claude arm's pairs, Claude scores the Kimi arm's pairs. Cross-family because
LLM judges favour their own generations, so a Claude judge grading a
Claude-versus-Kimi comparison would be a conflict the book would have to disclose
rather than a measurement it could use. Blinded because the arm labels are the
thing under test: the judge sees two responses called A and B, in an order fixed
by a seeded shuffle keyed on the task, and never learns which is which.

No human second grader in this study (RW2-R14); an ideal design would add one and
publish the agreement rate. Judgement records committed before that ruling carry a
`scores_human: null` field; those files are frozen inputs and are left as they are,
and nothing downstream reads the field.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as ab  # noqa: E402

RUBRIC_DIMS = ("correctness", "conventions", "actionability")

JUDGE_TEMPLATE = """\
You are grading two answers to the same technical question. The question comes
from a book about non-visual motion tracking: inertial sensing, magnetometers,
GNSS, sensor fusion and estimation.

You are NOT told which system produced which answer, and you must not speculate
about it. Grade only what is on the page.

--- QUESTION GIVEN TO BOTH ---
{prompt}

--- REFERENCE ANSWER (what a correct answer looks like) ---
{gold}

--- WHAT TO REWARD OR PENALISE BEYOND CORRECTNESS ---
{rubric_note}

--- ANSWER A ---
{answer_a}

--- ANSWER B ---
{answer_b}

Score EACH answer 0 to 3 on each of three dimensions:
  correctness    -- is it right? 0 wrong, 1 partly, 2 right with a flaw, 3 right.
  conventions    -- does it use the notation, units and vocabulary the reference
                    answer uses, rather than a generic equivalent? 0 none, 3 fully.
  actionability  -- could a practitioner act on it as written, in the format asked
                    for, with nothing else needed? 0 no, 3 yes.

Reply with ONE line of JSON and nothing else, in exactly this form:
{{"A": {{"correctness": n, "conventions": n, "actionability": n}}, "B": {{"correctness": n, "conventions": n, "actionability": n}}, "note": "<one short sentence>"}}
"""

# Cross-family: the judge is never from the family being judged.
JUDGE_OF = {"claude": "kimi", "kimi": "claude"}


# --------------------------------------------------------------------------
# Pass 1 -- mechanical
# --------------------------------------------------------------------------
def score_all(runs_dir: Path | None = None,
              tasks_file: Path | str | None = None) -> list[dict]:
    """One scored row per transcript. Calls `ab.score_response` and nothing else,
    so the mechanical verdict has exactly one implementation in this repository.

    `tasks_file` is for TESTS AND PROBES, never for a publish. It lets a test build
    a task set on a temp path and score fabricated transcripts against it without
    touching the committed task file -- which is the only way to exercise a new
    task KIND end to end before the real task exists. The publish guard in
    `12_ab_stats.py` refuses to write the published cache when it is set.
    """
    tasks = {t.id: t for t in ab.load_tasks(tasks_file)}
    rows = []
    for rec in ab.load_records(runs_dir):
        task = tasks.get(rec["task_id"])
        if task is None:
            raise SystemExit(f"transcript {rec['key']} names task {rec['task_id']!r}, "
                             "which is not in the task file. Refusing to score a run "
                             "against a task set it was not run under.")
        parsed = ab.parse(rec["model"], rec["stdout"])
        sc = ab.score_response(task, parsed["answer"])
        rows.append({
            "key": rec["key"],
            "task_id": rec["task_id"],
            "task_kind": rec["task_kind"],
            "holdout_level": rec["holdout_level"],
            "arm": rec["arm"],
            "model": rec["model"],
            "repeat": rec["repeat"],
            "answer": parsed["answer"],
            "answer_chars": len(parsed["answer"]),
            # DERIVED FROM THE TRANSCRIPT'S OWN PROMPT, not read off a field, so
            # the records written before this field existed report the same number
            # as the ones written after it.
            "prompt_bytes": int(rec.get("prompt_bytes")
                                or len(rec["prompt"].encode("utf-8"))),
            "returncode": rec["returncode"],
            "timed_out": rec.get("timed_out", False),
            "wall_s": rec["wall_s"],
            "duration_api_ms": parsed["duration_api_ms"],
            "tool_records": parsed["tool_records"],
            "served_model": parsed.get("served_model", ""),
            "requested_model_id": rec.get("requested_model_id", ""),
            "cost_usd_model_under_test": parsed["cost_usd_model_under_test"],
            "cost_usd_invocation_total": parsed["cost_usd_invocation_total"],
            "input_tokens": parsed["input_tokens"],
            "output_tokens": parsed["output_tokens"],
            "cache_read_tokens": parsed["cache_read_tokens"],
            "cache_creation_tokens": parsed["cache_creation_tokens"],
            "thinking_tokens": parsed["thinking_tokens"],
            "context_sha256": rec.get("context_sha256"),
            # NON-SCORING flags, carried through so the prose can report a rate the
            # score deliberately does not move. This was computed and then dropped on
            # the floor in the first pass: `score_response` returned it and this dict
            # never copied it, so every observation read as False. A field that is
            # computed but not carried is indistinguishable from one that never fires.
            "observations": sc.get("observations", {}),
            "n_checks": sc["n_checks"],
            "n_pass": sc["n_pass"],
            "score": sc["score"],
            "passed": sc["passed"],
            # NAME AND KIND, SEPARATELY. A task may name its checks, and the
            # per-check rates published for the case study are keyed on that name;
            # the kind is carried beside it so nothing loses the information it
            # used to get for free when the two were the same string.
            "checks": [{"name": c["name"], "kind": c.get("kind", c["name"]),
                        "passed": c["passed"], "detail": c["detail"]}
                       for c in sc["checks"]],
        })
    return rows


# --------------------------------------------------------------------------
# Pass 2 -- the blinded cross-family rubric
# --------------------------------------------------------------------------
def _get(rows: list[dict], task_id: str, arm: str, model: str, repeat: int) -> dict | None:
    for r in rows:
        if (r["task_id"] == task_id and r["arm"] == arm
                and r["model"] == model and r["repeat"] == repeat):
            return r
    return None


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
    for side in ("A", "B"):
        if not all(dim in d[side] for dim in RUBRIC_DIMS):
            return None
    return d


# The pairing the first run judged. Its records predate the placebo arm and carry
# `first_is_specialized` rather than `first_arm`; both readers below accept either.
CANONICAL_PAIR = ("generic", "specialized")


def judgement_path(out_dir: Path, pair: tuple[str, str]) -> Path:
    """One file per pairing. The canonical pairing keeps its historical filename so
    the committed judgements are not moved by the arrival of a third arm.

    AN INVERTED PAIRING IS REFUSED, because it fails SILENTLY and expensively. The
    filename encodes the orientation, so `--judge-pairs specialized:placebo` writes
    `judgements_placebo_vs_specialized.json` -- a fourth file, with the arms the
    other way round and a different blinding salt -- while the committed
    `judgements_specialized_vs_placebo.json` never learns about the new task. The
    stats pass would then report one pairing over ten tasks and another over nine
    and say nothing about it. Caught here by looking on disk: if the reverse
    already exists, the caller means that one. (Found the honest way -- by typing
    it, with 30 judge calls queued behind it.)
    """
    if tuple(pair) == CANONICAL_PAIR:
        return out_dir / "judgements.json"
    path = out_dir / f"judgements_{pair[1]}_vs_{pair[0]}.json"
    reverse = out_dir / f"judgements_{pair[0]}_vs_{pair[1]}.json"
    if not path.exists() and reverse.exists():
        raise SystemExit(
            f"REFUSING to start a new pairing file {path.name} while {reverse.name} "
            f"already exists. These are the same comparison written the other way "
            f"round: judging under the inverted orientation would create a fourth "
            f"judgement file, leave the committed one without the new task, and "
            f"re-blind every pair under a different salt. You almost certainly mean "
            f"`--judge-pairs {pair[1]}:{pair[0]}`.")
    return path


def first_arm_of(rec: dict) -> str:
    """Which arm was shown as ANSWER A. New records say so directly; the committed
    ones say it as a boolean about the specialized arm."""
    if "first_arm" in rec:
        return rec["first_arm"]
    return "specialized" if rec["first_is_specialized"] else "generic"


def judgement_id(rec: dict) -> tuple:
    """The identity of one judged cell. A judgement file is a MERGE target, so the
    thing that decides whether a record is 'already judged' has to be named once."""
    return (rec["task_id"], rec["arm_model"], int(rec.get("repeat", 0)),
            rec.get("pairing", "generic|specialized"))


def judge_pairs(rows: list[dict], out_path: Path, go: bool,
                pair: tuple[str, str] = CANONICAL_PAIR,
                only_tasks: list[str] | None = None,
                rejudge: bool = False,
                tasks_file: Path | str | None = None) -> list[dict]:
    """Judge one ORDERED pair of arms, blinded, cross-family.

    THIS FUNCTION MERGES; IT DOES NOT OVERWRITE, AND THE DIFFERENCE IS A PUBLISHED
    NUMBER. A judge is not deterministic, so re-judging a cell that has already
    been judged returns a DIFFERENT verdict -- and every rubric statistic in the
    committed cache is computed from these files. Adding a tenth task by re-running
    the judge over all ten would therefore move `judge__*` keys for the nine tasks
    that did not change, which the cache's own republish note forbids. Records
    already on disk are kept byte for byte and only unjudged cells are called.
    `--rejudge` exists for the case where a judgement genuinely must be redone, and
    it says so in its name rather than happening by default.

    `pair` is (lo, hi) only in the sense of which name goes in the key; the judge
    sees A and B in a seeded random order and never learns either label. With three
    arms there are three pairings, and each is judged separately rather than asking
    a judge to rank three answers at once: a three-way ranking is a different task
    with different biases, and it would not be comparable to the two-arm rubric
    numbers already published.
    """
    lo, hi = pair
    tasks = {t.id: t for t in ab.load_tasks(tasks_file)}
    existing = json.loads(out_path.read_text()) if out_path.exists() else []
    # THE EXISTING RECORDS ARE NOT TOUCHED, NOT EVEN TO NORMALISE A FIELD. A first
    # version called `setdefault("pairing", ...)` on them to build the identity set,
    # which stamped a redundant field onto all ninety committed records -- so the
    # file's diff showed ninety modifications beside ten additions, and the promise
    # three lines below (a reviewer sees only additions) was false of the code that
    # made it. `load_judgements` already defaults a missing pairing to the canonical
    # one, so the field was never needed; the identity is computed from a COPY.
    already = {judgement_id({**e, "pairing": e.get("pairing", f"{lo}|{hi}")})
               for e in existing}
    results, planned = [], []
    # EVERY REPEAT IS JUDGED, NOT ONE (Sable peer review M7, MAESTRO RULING CH12-R3).
    # The first pass judged a single representative repeat per cell, which made every
    # rubric number twelve single draws reported as a bare mean -- against this
    # chapter's own rule two pages earlier that a single run is an anecdote and is
    # labelled as one. Judging all R repeats costs R times as many judge calls and
    # buys the one thing the rubric was missing: a spread. It also makes a
    # judge-agreement rate computable, because the same cell is now judged five
    # times and the five verdicts can disagree.
    pairs = sorted({(r["task_id"], r["model"], r["repeat"]) for r in rows})
    if only_tasks:
        pairs = [p for p in pairs if p[0] in set(only_tasks)]
    n_kept = 0
    for task_id, model, repeat in pairs:
        if not rejudge and (task_id, model, repeat, f"{lo}|{hi}") in already:
            n_kept += 1
            continue
        task = tasks[task_id]
        r_lo = _get(rows, task_id, lo, model, repeat)
        r_hi = _get(rows, task_id, hi, model, repeat)
        if r_lo is None or r_hi is None:
            continue

        # Blinding: the order is a seeded shuffle keyed on the task, the model AND
        # the repeat, so it is fixed and reproducible, and it varies across repeats
        # rather than putting one arm in the same slot five times.
        #
        # THE CANONICAL PAIRING'S KEY IS LEFT EXACTLY AS IT WAS. A pairing salt on
        # every key would have re-shuffled the 90 committed judgements, so a reader
        # re-running the judge would get a different blinding order from the one the
        # committed records were taken under -- a reproducibility claim broken for
        # the sake of a tidier line of code.
        salt = "" if (lo, hi) == CANONICAL_PAIR else f"|{lo}-{hi}"
        rng = random.Random(f"{task_id}|{model}|{repeat}|ch12{salt}")
        first_is_hi = rng.random() < 0.5
        a, b = (r_hi, r_lo) if first_is_hi else (r_lo, r_hi)

        prompt = JUDGE_TEMPLATE.format(
            prompt=task.prompt.strip(), gold=task.gold.strip(),
            rubric_note=(task.rubric_note or "Nothing beyond correctness.").strip(),
            answer_a=a["answer"].strip() or "(empty)",
            answer_b=b["answer"].strip() or "(empty)")

        judge_model = JUDGE_OF[model]
        rec = {
            "task_id": task_id,
            "arm_model": model,
            "repeat": repeat,
            "pairing": f"{lo}|{hi}",
            "judge_model": judge_model,
            "judge_model_id": ab.CLAUDE_MODEL if judge_model == "claude" else ab.KIMI_MODEL,
            "first_arm": hi if first_is_hi else lo,
            "key_a": a["key"], "key_b": b["key"],
            "prompt_sha256": ab.sha256_text(prompt),
        }
        if not go:
            # A DRY JUDGE PLANS AND WRITES NOTHING. It used to append a stub with
            # `scores_judge: None` for every cell, which was harmless while this
            # function overwrote its output file and is NOT harmless now that it
            # merges: a `--judge` without `--go` would have appended ninety unjudged
            # stubs to a committed judgement file. `n_pairs_unparsed` counts records
            # with no scores, so those stubs would also have been reported as a
            # judge that failed to answer.
            rec["scores_judge"] = None
            rec["skipped"] = "no --go"
            planned.append(rec)
            continue

        raw = ab.run_cli(judge_model, prompt, None)
        ab.assert_no_credential(raw["argv"])
        parsed = ab.parse(judge_model, raw["stdout"])
        d = _parse_judgement(parsed["answer"])
        rec["judge_raw"] = parsed["answer"]
        rec["judge_wall_s"] = raw["wall_s"]
        rec["judge_cost_usd_model_under_test"] = parsed["cost_usd_model_under_test"]
        if d is None:
            rec["scores_judge"] = None
            rec["parse_error"] = "judge did not return the required JSON"
        else:
            # Un-blind ONLY here, after the scores exist.
            rec["scores_judge"] = {
                hi: d["A"] if first_is_hi else d["B"],
                lo: d["B"] if first_is_hi else d["A"],
                "note": d.get("note", ""),
            }
        results.append(rec)
        s = rec.get("scores_judge")
        print(f"   judged {task_id:<24s} arm-model={model:<7s} judge={judge_model:<7s} "
              + (f"{hi[:4]}={sum(s[hi][k] for k in RUBRIC_DIMS)}/9 "
                 f"{lo[:4]}={sum(s[lo][k] for k in RUBRIC_DIMS)}/9" if s else "PARSE FAIL"))

    # THE MERGE. Kept records come first and in their original order, so a file
    # that gains a task is the old file plus an appendix rather than a rewrite --
    # a reviewer diffing it sees only additions.
    if not go:
        print(f"   PLAN: {len(planned)} pair(s) would be judged, {n_kept} already on "
              f"disk. Nothing written (no --go).")
        return planned
    if rejudge:
        fresh = {judgement_id(r) for r in results}
        merged = [e for e in existing if judgement_id(e) not in fresh] + results
    else:
        merged = existing + results
    out_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False))
    print(f"wrote {out_path}  ({len(results)} newly judged, {n_kept} kept from disk, "
          f"{len(merged)} total)")
    return merged


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-dir", default=str(ab.RUNS_DIR))
    ap.add_argument("--out", default=str(ab.HERE / "scores.json"))
    ap.add_argument("--tasks-file", default=None,
                    help="score against a task file other than the committed one. For "
                         "tests and probes: the stats pass refuses to publish under it.")
    ap.add_argument("--judge", action="store_true", help="also run the blinded rubric")
    ap.add_argument("--go", action="store_true", help="let the judge make network calls")
    ap.add_argument("--judge-pairs", nargs="*", default=["generic:specialized"],
                    help="arm pairings to judge, as lo:hi. Default is the pairing the "
                         "committed judgements were taken under; the placebo arm adds "
                         "'generic:placebo' and 'placebo:specialized'.")
    ap.add_argument("--judge-tasks", nargs="*", default=None,
                    help="judge only these task ids. A judgement file is MERGED, and "
                         "cells already on disk are never re-judged, so adding a task "
                         "cannot move the rubric numbers of the tasks already published.")
    ap.add_argument("--rejudge", action="store_true",
                    help="re-judge cells that already have a verdict on disk. This "
                         "MOVES published rubric numbers; the default never does.")
    args = ap.parse_args(argv)

    rows = score_all(Path(args.runs_dir), args.tasks_file)
    if not rows:
        raise SystemExit(f"no transcripts in {args.runs_dir}")
    Path(args.out).write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    print(f"scored {len(rows)} transcript(s) -> {args.out}")

    # A tool record in the Kimi arm is not a warning, it is a broken cell: the two
    # arms were no longer on the same diet for that call.
    tool_hits = [r["key"] for r in rows if r["tool_records"]]
    print(f"tool-use audit (Kimi arm): {len(tool_hits)} transcript(s) with any tool record"
          + (f" -- {tool_hits}" if tool_hits else " -- clean"))

    for model in sorted({r["model"] for r in rows}):
        for arm in sorted({r["arm"] for r in rows}):
            sub = [r for r in rows if r["model"] == model and r["arm"] == arm]
            if sub:
                print(f"   {model:<7s} {arm:<12s} n={len(sub):3d} "
                      f"pass={sum(r['passed'] for r in sub):3d} "
                      f"mean check score={sum(r['score'] for r in sub)/len(sub):.3f}")

    if args.judge:
        for spec in args.judge_pairs:
            lo, _, hi = spec.partition(":")
            if lo not in ab.ARMS or hi not in ab.ARMS or lo == hi:
                raise SystemExit(f"bad --judge-pairs entry {spec!r}; arms are {ab.ARMS}")
            out = judgement_path(Path(args.out).parent, (lo, hi))
            print(f"\n== judging {lo} vs {hi} -> {out.name} ==")
            judge_pairs(rows, out, args.go, pair=(lo, hi),
                        only_tasks=args.judge_tasks, rejudge=args.rejudge,
                        tasks_file=args.tasks_file)
    print("next: python3 book/code/ch12/12_ab_stats.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
