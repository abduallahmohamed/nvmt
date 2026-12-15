#!/usr/bin/env python3
"""Ch12 A/B runner: tasks x arms x models x repeats, one CLI call at a time.

    python3 book/code/ch12/12_ab_harness.py                 # the full matrix
    python3 book/code/ch12/12_ab_harness.py --dry-run       # print the plan, call nothing
    python3 book/code/ch12/12_ab_harness.py --tasks allan-to-arw --repeats 1
    python3 book/code/ch12/12_ab_harness.py --models claude  # one vendor only

THIS SCRIPT COSTS MONEY AND USES THE NETWORK. It refuses to start without
`--go` so that no import, no test and no absent-minded invocation can spend.

WHAT IT WRITES. One JSON record per call into `book/code/ch12/runs/`, containing
the raw stdout, the raw stderr, the exact argv, the wall clock, the exit code and
the sha256 of the injected context. Nothing is parsed and nothing is scored here.
Parsing is a separate pass over disk (`12_ab_score.py`), so a bug in a grader
never costs a re-run and a death mid-matrix costs one call.

ORDER IS FIXED AND TASK-MAJOR: task, then arm, then model, then repeat. A partial
run is therefore always a balanced prefix -- every task that ran, ran in both arms
on both models -- so a matrix cut short by a rate limit is still an experiment
rather than an accident that favours whichever arm went first.

RESUME IS THE DEFAULT. A call whose record already exists on disk is skipped.
Deleting a record re-runs exactly that cell.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as ab  # noqa: E402

SPECIALIZED_CTX = ab.arm_context_path("specialized")


def arm_context(arm: str) -> Path | None:
    """The ONE thing that differs between the arms. Resolved by `ab_core` so the
    harness, the tests and the scorer cannot disagree about what an arm IS."""
    ctx = ab.arm_context_path(arm)
    if ctx is not None and not ctx.exists():
        raise SystemExit(f"missing {ctx}. Run 12_build_arm.py first.")
    return ctx


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true",
                    help="actually invoke the CLIs (they cost money)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    ap.add_argument("--repeats", type=int, default=5,
                    help="R, the repeat count (CH12-R2 pins R=5)")
    ap.add_argument("--tasks", nargs="*", default=None, help="task ids (default: all)")
    ap.add_argument("--arms", nargs="*", default=list(ab.ARMS))
    ap.add_argument("--models", nargs="*", default=list(ab.MODELS))
    ap.add_argument("--runs-dir", default=str(ab.RUNS_DIR))
    ap.add_argument("--force", action="store_true",
                    help="re-run cells whose record already exists")
    args = ap.parse_args(argv)

    runs_dir = Path(args.runs_dir)
    tasks = ab.load_tasks()
    if args.tasks:
        by_id = {t.id: t for t in tasks}
        unknown = [t for t in args.tasks if t not in by_id]
        if unknown:
            raise SystemExit(f"unknown task id(s): {unknown}")
        tasks = [by_id[t] for t in args.tasks]

    plan = [(t, arm, model, r)
            for t in tasks
            for arm in args.arms
            for model in args.models
            for r in range(1, args.repeats + 1)]

    print(f"== Ch12 A/B matrix ==")
    print(f"   tasks   {len(tasks)}: {[t.id for t in tasks]}")
    print(f"   arms    {args.arms}")
    print(f"   models  {args.models}  "
          f"(claude={ab.CLAUDE_MODEL}, kimi={ab.KIMI_MODEL})")
    print(f"   repeats {args.repeats}")
    print(f"   calls   {len(plan)}")
    # EVERY ARM'S INJECTED BYTES, NAMED AND HASHED, BEFORE ANY MONEY IS SPENT.
    # With three arms the operator can no longer keep "which file is which arm" in
    # their head, and the placebo is only a control if its byte count matches the
    # specialized artifact's -- so the header prints both, every run.
    for arm in args.arms:
        ctx = ab.arm_context_path(arm)
        if ctx is None:
            print(f"   arm {arm:<12s} NO context file (that is the arm)")
        elif ctx.exists():
            print(f"   arm {arm:<12s} {ab.sha256_file(ctx)[:16]}...  "
                  f"{ctx.stat().st_size:,} bytes  ({ctx})")
        else:
            print(f"   arm {arm:<12s} ABSENT -- run 12_build_arm.py  ({ctx})")
    print(f"   runs -> {runs_dir}")

    if args.dry_run:
        for t, arm, model, r in plan:
            print(f"   PLAN {ab.run_key(t.id, arm, model, r)}")
        return 0
    if not args.go:
        print("\nRefusing to run without --go (these calls cost money).")
        return 2

    runs_dir.mkdir(parents=True, exist_ok=True)
    started = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    n_done = n_skip = n_fail = 0

    for i, (task, arm, model, r) in enumerate(plan, start=1):
        path = ab.run_path(task.id, arm, model, r, runs_dir)
        if path.exists() and not args.force:
            n_skip += 1
            continue
        ctx = arm_context(arm)
        prompt = ab.build_prompt(task)
        raw = ab.run_cli(model, prompt, ctx)
        ab.assert_no_credential(raw["argv"])

        rec = {
            "key": ab.run_key(task.id, arm, model, r),
            "task_id": task.id,
            "task_kind": task.kind,
            "holdout_level": task.holdout_level,
            "arm": arm,
            "model": model,
            "repeat": r,
            "requested_model_id": ab.CLAUDE_MODEL if model == "claude" else ab.KIMI_MODEL,
            "prompt": prompt,
            "prompt_sha256": ab.sha256_text(prompt),
            # THE PROMPT'S SIZE IS PART OF THE RECORD NOW, because one task's
            # prompt is a failure packet two orders of magnitude longer than the
            # rest and "the prompt bytes are identical across arms" is a claim a
            # reader should be able to check per call, not only per task file.
            "prompt_bytes": len(prompt.encode("utf-8")),
            "context_file": str(ctx) if ctx else None,
            "context_sha256": ab.sha256_file(ctx) if ctx else None,
            "context_bytes": ctx.stat().st_size if ctx else 0,
            "started_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "harness_started_at": started,
            "git_commit": ab.git_commit(),
            "cli_version": ab.cli_version(ab.CLAUDE_BIN if model == "claude" else ab.KIMI_BIN),
            **raw,
        }
        ab.write_record(rec, path)

        ok = raw["returncode"] == 0 and not raw["timed_out"]
        n_done += 1
        n_fail += 0 if ok else 1
        try:
            answer = ab.parse(model, raw["stdout"])["answer"]
        except Exception:
            answer = ""
        print(f"[{i:3d}/{len(plan)}] {rec['key']:<52s} "
              f"rc={raw['returncode']} {raw['wall_s']:6.1f}s "
              f"{len(answer):5d} chars {'' if ok else '  <-- FAILED'}")

    print(f"\ndone: {n_done} call(s), {n_skip} skipped (already on disk), {n_fail} failed")
    print(f"next: python3 book/code/ch12/12_ab_score.py")
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
