#!/usr/bin/env python3
"""Ch13 loop -- THE GRADER FREEZE (MAESTRO RULING CH13-R2, R7).

    python3 book/code/ch13/loop/freeze.py --cycle w1-001            # write the record
    python3 book/code/ch13/loop/freeze.py --cycle w1-001 --verify   # check it still holds
    python3 book/code/ch13/loop/freeze.py --surface                 # what would be frozen

WHAT IT IS FOR. A loop that proposes changes must not be able to move the bar those
changes are scored against. R7 makes that mechanical rather than cultural: before any
candidate exists, the sha256 of every artifact that can decide a verdict is written
into `book/code/ch13/cycles/<cycle_id>/00_freeze.json`, and `verify()` re-hashes them
on demand. A cycle whose graded artifacts moved mid-cycle is VOID -- not "re-scored",
void -- because a re-score after the answers are on disk is the defect Ch12 paid for
twice.

THE ASYMMETRY THIS DEFENDS AGAINST, which is why the check has to be automatic: a
stale PROMPT stops a run and announces itself, while a stale GRADER just returns a
number. Only one half of the pair complains, so the half that stays quiet is the half
that silently decides a published result.

TWO LAYERS, AND BOTH ARE NEEDED. This file was written twice inside ten minutes, once
by each of the chapter's two code owners, in incompatible shapes; this is the merge,
and the reason each layer survives it:

  ROLES     the five or six artifacts a cycle record QUOTES BY NAME. A printed
            before/after column names `gate_spec` and reads its sha, so the roles have
            to be addressable by name rather than by position in a list.
  SURFACE   every file whose bytes can decide a verdict, from
            `surface.EVALUATION_SURFACE`, with directory prefixes expanded. Freezing
            only the roles would freeze the THRESHOLDS and not the arithmetic that
            applies them: `gate_spec_v1.yaml` pins a tolerance of 0.0081 m, while
            `gate.py`, `detect.py`, `validate.py`, `ab_core.py` and `sim/metrics.py`
            could all move without the record noticing. A gate whose spec is frozen
            while its interpreter moves is an unfrozen gate that reports as frozen.

A NEW FILE UNDER A FROZEN DIRECTORY PREFIX CHANGES `grader_sha`, on purpose. Adding a
tenth grader after the freeze leaves all nine existing files bit-identical while
changing what "the evaluation surface" means, and the new file would be the one nobody
audited. The digest is taken over the EXPANSION, so it moves.

WHAT IS DELIBERATELY NOT FROZEN: the repository as a whole. A repo-wide hash goes
stale on every commit by every agent and is therefore ignored within a day, which is
worse than no check at all -- a gate everyone routes around has been repealed quietly.

Determinism / dependencies: stdlib plus `surface`. No network, no CLI, no numpy. It is
imported by the propose stage, which must not be able to fail for a reason unrelated
to freezing.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface as S  # noqa: E402

CYCLES_DIR = S.CH13 / "cycles"
RECORD_VERSION = 2

#: The artifacts a cycle record quotes BY NAME. Order fixed so two records diff
#: legibly. Every one is also inside the surface expansion below; being a role means
#: "a printed column may name this", not "this is frozen and the rest is not".
ROLES: tuple[tuple[str, str], ...] = (
    ("gate_spec", "book/code/ch13/graders/gate_spec_v1.yaml"),
    ("transcript_checks", "book/code/ch13/graders/transcript_checks_v2.yaml"),
    ("packet", "book/code/ch12/case/packet.json"),
    # THE BYTES A MODEL IS ACTUALLY SENT. `packet.md` is embedded verbatim in the
    # propose prompt while `packet.json` is the machine-readable sibling, and hashing
    # one is not hashing the other. Both come off the same generator, which is exactly
    # what makes it tempting to treat one hash as covering both; "generated from the
    # same script" is the kind of promise this whole mechanism exists to replace.
    ("packet_md", "book/code/ch12/case/packet.md"),
    ("arms_manifest", "book/code/ch12/arms/ARM_MANIFEST.json"),
    ("case_core", "book/code/ch12/case/case_core.py"),
)

#: Roles that may legitimately be absent. `transcript_checks` is the coder's half: a
#: cycle that only exercises the estimator gate (W2a, W2b) never invokes a model and
#: does not need it. An absent role is recorded as null WITH a reason, never skipped
#: silently -- "there was no transcript grader" and "nobody looked" must not look the
#: same in the record. `require(need=...)` is how a caller refuses the escape hatch.
OPTIONAL_ROLES = frozenset({"transcript_checks"})


class FreezeError(RuntimeError):
    """A frozen artifact moved, is missing, or the record is absent."""


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(S.REPO),
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except Exception:                                   # pragma: no cover
        return "unknown"


def freeze_path(cycle_id: str) -> Path:
    return CYCLES_DIR / cycle_id / "00_freeze.json"


def expand_surface() -> list[str]:
    """Every FILE in the evaluation surface, with directory prefixes expanded.

    Sorted, repo-relative, deterministic. `__pycache__` and dotfiles are excluded:
    a .pyc is a derived artifact whose bytes change with the interpreter, so
    including it would void cycles for reasons that have nothing to do with a grader
    moving -- and a check that cries wolf is a check that gets switched off.
    """
    out: set[str] = set()
    for entry in S.EVALUATION_SURFACE:
        p = S.REPO / entry
        if entry.endswith("/"):
            if p.is_dir():
                out.update(
                    str(q.relative_to(S.REPO)) for q in sorted(p.rglob("*"))
                    if q.is_file() and not q.name.startswith(".")
                    and "__pycache__" not in q.parts)
        elif p.is_file():
            out.add(entry)
    return sorted(out)


def missing_surface() -> list[str]:
    """Surface entries that resolve to nothing on disk.

    A prefix matching no file is a hole, not a pass: an empty directory where a
    grader was expected is the same absence as a deleted file and is easier to create
    by accident.
    """
    out = []
    for entry in S.EVALUATION_SURFACE:
        p = S.REPO / entry
        if entry.endswith("/"):
            if not p.is_dir() or not any(q.is_file() for q in p.rglob("*")):
                out.append(entry)
        elif not p.is_file():
            out.append(entry)
    return out


def _role_table() -> dict:
    out: dict = {}
    for role, rel in ROLES:
        p = S.REPO / rel
        if p.is_file():
            out[role] = {"path": rel, "sha256": sha256_file(p), "bytes": p.stat().st_size}
        elif role in OPTIONAL_ROLES:
            out[role] = {"path": rel, "sha256": None, "bytes": None,
                         "absent_reason": "optional role, not present at freeze time"}
        else:
            raise FreezeError(
                f"cannot freeze: required artifact {rel} does not exist. A freeze "
                f"record that silently omits a grader is worse than no freeze record.")
    return out


def _surface_table() -> tuple[list[dict], str]:
    """(rows, grader_sha).

    The digest is over `path\\tsha` pairs SORTED BY PATH, so it is a property of the
    set and its contents rather than of the order somebody typed the list in.
    """
    rows = []
    h = hashlib.sha256()
    for rel in expand_surface():
        p = S.REPO / rel
        sha = sha256_file(p)
        rows.append({"path": rel, "sha256": sha, "bytes": p.stat().st_size,
                     "class": S.classify_path(rel)})
        h.update(f"{rel}\t{sha}\n".encode("utf-8"))
    return rows, h.hexdigest()


def write(cycle_id: str, *, note: str = "", overwrite: bool = False) -> Path:
    """Write `00_freeze.json` for `cycle_id`. Refuses to overwrite by default.

    REFUSING TO OVERWRITE IS THE POINT. Re-freezing an existing cycle after candidates
    exist is exactly the move R7 forbids, and it is the move that looks most like
    housekeeping. If the artifacts genuinely need to change, that is a NEW cycle id and
    a new `_vN` grader file, so the before and after read two separately frozen
    artifacts (CH12-R7a).
    """
    dest = freeze_path(cycle_id)
    if dest.exists() and not overwrite:
        raise FreezeError(
            f"{dest.relative_to(S.REPO)} already exists. Re-freezing a cycle after it "
            f"has started is what R7 forbids: use a new cycle id (and a new `_vN` "
            f"grader file) instead. Pass --overwrite only to repair a record written "
            f"in the same sitting, before any candidate was generated.")
    miss = missing_surface()
    if miss:
        raise FreezeError(
            "cannot freeze: these evaluation-surface entries resolve to nothing on "
            "disk:\n" + "".join(f"    {m}\n" for m in miss)
            + "A grader that does not exist cannot be frozen, and a freeze that "
              "skipped its absent members would certify a surface it never read.")
    rows, grader_sha = _surface_table()
    roles = _role_table()
    packet_h = hashlib.sha256()
    for role in ("packet", "packet_md"):
        packet_h.update(f"{role}\t{roles[role]['sha256']}\n".encode("utf-8"))
    record = {
        "record_version": RECORD_VERSION,
        "cycle_id": cycle_id,
        "spec": "CH13-R2/R7 grader freeze",
        "frozen_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "artifacts": roles,
        # THE QUESTION AND THE MARKING SCHEME ARE TWO HASHES. Conflating them makes a
        # packet typo void a cycle for a reason the record would state wrongly, and
        # makes "the grader did not move" and "the question did not move" one claim
        # when they are two.
        "grader_sha": grader_sha,
        "packet_sha": packet_h.hexdigest(),
        "n_surface_files": len(rows),
        "n_surface_files_by_class": {
            c: sum(1 for r in rows if r["class"] == c) for c in S.PATH_CLASSES},
        "surface_files": rows,
        # The CLASSIFICATION is part of what the surface MEANS: moving a file between
        # classes changes which candidates are admissible without changing any
        # grader's bytes, so the table as it stood at freeze time is recorded too.
        "surface_rules": S.rule_report(),
        "note": note,
        "how_to_read": (
            "Every sha256 here was taken BEFORE any candidate for this cycle existed. "
            "`loop/propose.py` calls `freeze.require(cycle_id, need=...)` and refuses "
            "to make a single CLI call if any artifact on disk no longer matches, so a "
            "candidate generated against a moved grader cannot exist rather than being "
            "detected afterwards. A cycle whose artifacts moved mid-cycle is void: its "
            "candidates were scored against a bar that was not the bar they were "
            "proposed under. A null sha256 means the artifact was ABSENT at freeze "
            "time and the reason is recorded beside it; it does NOT mean unchecked, and "
            "`need=` refuses that escape hatch for any role a caller must have. "
            "`grader_sha` covers every file in the surface expansion, not only the "
            "named roles: freezing the thresholds without the arithmetic that applies "
            "them would be an unfrozen gate that reports as frozen."),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(record, indent=2) + "\n")
    return dest


def load(cycle_id: str) -> dict:
    p = freeze_path(cycle_id)
    if not p.exists():
        raise FreezeError(
            f"no freeze record at {p.relative_to(S.REPO)}. Under CH13-R2/R7 the graders "
            f"are frozen BEFORE any candidate exists, so a missing record means this "
            f"cycle has not been started properly. Run: python3 "
            f"book/code/ch13/loop/freeze.py --cycle {cycle_id}")
    return json.loads(p.read_text())


def verify(cycle_id: str) -> dict:
    """Re-hash everything the record covers and compare. Returns it, or raises.

    Names EVERY offending path rather than the first, because a caller who fixes one
    and re-runs into the next learns the shape of the problem one round at a time.
    """
    record = load(cycle_id)
    problems: list[str] = []

    now_roles = _role_table()
    for role, want in record["artifacts"].items():
        got = now_roles.get(role)
        if got is None:
            problems.append(f"{role}: no longer a declared role (ROLES was edited)")
        elif want.get("sha256") != got.get("sha256"):
            problems.append(
                f"{role} ({want['path']}): frozen {str(want.get('sha256'))[:12]} "
                f"now {str(got.get('sha256'))[:12]}")
    for role in now_roles:
        if role not in record["artifacts"]:
            problems.append(f"{role}: added to ROLES after this cycle was frozen")

    rows, grader_sha = _surface_table()
    if grader_sha != record.get("grader_sha"):
        was = {r["path"]: r["sha256"] for r in record.get("surface_files", [])}
        now = {r["path"]: r["sha256"] for r in rows}
        for path in sorted(set(was) | set(now)):
            if was.get(path) != now.get(path):
                problems.append(f"surface {path}: frozen {str(was.get(path))[:12]} "
                                f"now {str(now.get(path))[:12]}")

    if problems:
        raise FreezeError(
            f"frozen artifacts have moved since cycle {cycle_id!r} was frozen; this "
            f"cycle is VOID, not re-scorable (CH13-R2/R7):\n  - "
            + "\n  - ".join(problems))
    return record


def require(cycle_id: str, *, need: tuple[str, ...] = ()) -> dict:
    """`verify`, plus an assertion that the named roles are present (not null).

    The propose stage calls `require(cycle_id, need=("gate_spec", "transcript_checks",
    ...))`: a cycle that will generate transcripts must have a frozen transcript
    grader, and the optional-role escape hatch must not quietly cover that case.
    """
    record = verify(cycle_id)
    absent = [r for r in need if record["artifacts"].get(r, {}).get("sha256") is None]
    if absent:
        raise FreezeError(
            f"cycle {cycle_id!r} needs {sorted(absent)} frozen and the record has them "
            f"as null. Freeze the missing grader and start a new cycle id; do not "
            f"proceed with an unfrozen grader on the promise of freezing it later.")
    return record


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cycle", help="cycle id, e.g. w1-001")
    ap.add_argument("--verify", action="store_true", help="check instead of writing")
    ap.add_argument("--overwrite", action="store_true",
                    help="repair a record written in this sitting, before any candidate exists")
    ap.add_argument("--note", default="", help="one line recorded in the freeze record")
    ap.add_argument("--surface", action="store_true",
                    help="print what would be frozen, and exit")
    a = ap.parse_args(argv)

    if a.surface or not a.cycle:
        rows, grader_sha = _surface_table()
        print("== Ch13 evaluation surface ==")
        for r in rows:
            print(f"   {r['class']:<13s} {r['sha256'][:12]}  {r['path']}")
        print(f"   -> {len(rows)} file(s), grader_sha {grader_sha}")
        if missing_surface():
            print(f"   NOT FREEZABLE: {missing_surface()}")
        have = sorted(p.parent.name for p in CYCLES_DIR.glob("*/00_freeze.json")) \
            if CYCLES_DIR.exists() else []
        print(f"   cycles with a freeze record: {have or 'NONE'}")
        return 0 if a.surface else 2

    if a.verify:
        rec = verify(a.cycle)
        print(f"cycle {a.cycle}: freeze HOLDS ({rec['frozen_at']}, "
              f"git {rec['git_commit'][:8]}, {rec['n_surface_files']} surface files)")
        for role, art in rec["artifacts"].items():
            sha = art.get("sha256")
            print(f"  {role:20s} {(sha[:16]) if sha else 'ABSENT (recorded)':17s} {art['path']}")
        return 0

    dest = write(a.cycle, note=a.note, overwrite=a.overwrite)
    rec = json.loads(dest.read_text())
    print(f"wrote {dest.relative_to(S.REPO)}")
    print(f"  grader_sha {rec['grader_sha']}   ({rec['n_surface_files']} surface files)")
    print(f"  packet_sha {rec['packet_sha']}")
    for role, art in rec["artifacts"].items():
        sha = art.get("sha256")
        print(f"  {role:20s} {(sha[:16]) if sha else 'ABSENT (recorded)':17s} {art['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
