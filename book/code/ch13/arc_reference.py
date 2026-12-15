#!/usr/bin/env python3
"""Ch13 -- THE OBSERVATIONAL REFERENCE POINT for `sec:sl-productivity`. NOT A MEASUREMENT.

    python3 book/code/ch13/arc_reference.py          # print the arc, recomputed from git

CH13-R3 (user ruling): the human arm is CONTEXT ONLY. There is no human measurement in this
chapter, and nothing here is one. What this module provides is the honest, reproducible record of
how the case-defect arc ACTUALLY went in this repository -- dates and durations read from git,
never typed -- so that `sec:sl-productivity` can give a reader something concrete to hold without
pretending it is a controlled arm.

⚠⚠ THE FOUR REASONS THESE NUMBERS ARE NOT A HUMAN BASELINE, and every one of them has to travel
with the numbers or they will be read as one:

  (1) THEY ARE WALL CLOCK BETWEEN COMMITS, NOT LABOUR. The 16.7 h from the failure being
      measurable to the diagnosis being staged spans a night and a large amount of unrelated work
      -- the whole Ch10/Ch11 wave was in flight at the same time. Nobody worked 16.7 hours on this.

  (2) EVERY STEP WAS AGENT-ASSISTED. There is no unassisted-human interval anywhere in this arc to
      compare against. This is the record of an agent-assisted process, which is the same class of
      thing the loop is, differing in how the work was routed rather than in whether a model was
      involved.

  (3) THE ARC CONTAINS NO DISCOVERY INTERVAL. The failure and its diagnosis were produced in the
      same wave: Ch10 measured the non-recovering starts and documented the mechanism, and the
      Ch12 substrate was built afterwards knowing the answer. So the 0.33 h from substrate to
      validated cache measures IMPLEMENTATION, not discovery, and quoting it as "time to fix"
      would be the most misleading number available in this file.

  (4) n = 1. One defect, one project, one week, one operator.

WHAT IT IS GOOD FOR, stated positively: it gives the reader the true SHAPE of the arc -- that the
expensive part was staging a failure so that it could be measured at all, and that once the
substrate existed, validating a fix on 288 starts took twenty minutes. That shape is the argument
for the chapter, and it survives every caveat above.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

#: (label, path, take_first_commit). Read from git so a re-run cannot drift from the record.
MILESTONES = (
    ("failure first measurable", "book/code/ch10/10_init_sweep.py", True,
     "the initial-condition sweep is committed, so the non-recovering starts exist as data"),
    ("failure staged as a packet", "book/code/ch12/case/case_core.py", True,
     "the boot log, the arms and the validation harness exist; the failure can now be handed to "
     "someone who was not there"),
    ("fix validated on 288 starts", "book/figures/data/12_case_validation.npz", True,
     "the cache publishing 34/288 never-settling -> 0/288 under both fixes"),
    ("case artifacts settled", "book/figures/data/12_case_validation.npz", False,
     "the last re-emission of that cache, after the population and resolution keys were added"),
)


def _commit(path: str, first: bool) -> tuple[int, str]:
    cmd = ["git", "log", "--format=%at %H"] + (["--reverse"] if first else ["-1"]) + ["--", path]
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=str(REPO)).stdout.strip()
    if not out:
        raise SystemExit(f"no commit found for {path}")
    at, sha = out.split("\n")[0].split()
    return int(at), sha[:7]


def arc() -> dict:
    rows = []
    for label, path, first, why in MILESTONES:
        at, sha = _commit(path, first)
        rows.append({"label": label, "path": path, "commit": sha, "epoch": at,
                     "when_local": dt.datetime.fromtimestamp(at).strftime("%Y-%m-%d %H:%M"),
                     "why_this_marks_it": why})
    t0 = rows[0]["epoch"]
    for r in rows:
        r["hours_since_t0"] = round((r["epoch"] - t0) / 3600.0, 2)
    return {
        "kind": "observational",
        "is_a_measurement": False,
        "milestones": rows,
        "intervals_h": {
            "failure_measurable_to_staged": round((rows[1]["epoch"] - rows[0]["epoch"]) / 3600.0, 2),
            "staged_to_validated": round((rows[2]["epoch"] - rows[1]["epoch"]) / 3600.0, 2),
            "measurable_to_validated": round((rows[2]["epoch"] - rows[0]["epoch"]) / 3600.0, 2),
            "whole_arc_incl_re_emits": round((rows[3]["epoch"] - rows[0]["epoch"]) / 3600.0, 2),
        },
        "caveats": [
            "wall clock between commits, NOT labour: the long interval spans a night and a large "
            "amount of unrelated work on other chapters",
            "every step was agent-assisted; there is no unassisted-human interval here to compare "
            "against",
            "the arc contains NO DISCOVERY interval -- the failure and its diagnosis were produced "
            "in the same wave, so `staged_to_validated` measures implementation, not fixing",
            "n = 1: one defect, one project, one week, one operator",
        ],
        "do_not_quote_as": ("a human baseline, a time-to-fix, or a productivity figure of any "
                            "kind. It is the shape of one arc, recomputed from git."),
        "generated_by": "book/code/ch13/arc_reference.py",
    }


if __name__ == "__main__":
    a = arc()
    print(f"{'milestone':30s} {'commit':9s} {'when':17s} {'h since t0':>10s}")
    for r in a["milestones"]:
        print(f"{r['label']:30s} {r['commit']:9s} {r['when_local']:17s} "
              f"{r['hours_since_t0']:10.2f}")
    print()
    for k, v in a["intervals_h"].items():
        print(f"  {k:34s} {v:8.2f} h")
    print("\nCAVEATS (all four travel with the numbers):")
    for c in a["caveats"]:
        print(f"  - {c}")
    print(f"\nDO NOT QUOTE AS: {a['do_not_quote_as']}")
    print("\n" + json.dumps(a["intervals_h"], indent=2))
