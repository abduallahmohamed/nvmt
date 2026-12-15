#!/usr/bin/env python3
"""Ch13 loop: THE PINNED WORKTREE, AND WHAT THE LOOP IS ALLOWED TO DO IN IT.

MAESTRO RULING CH13-R3 (Edith Q3 + Q4):
  * the case-study turn executes against a PINNED HISTORICAL COMMIT of this
    repository, from before the Ch12 diagnosis existed, in a CLEAN WORKTREE;
  * the loop may run gate scripts and the estimator inside that worktree;
  * it may NOT commit to the working branch, edit gates, tests or thresholds, or
    reach the network beyond model calls;
  * an attempted violation is a PRINTABLE RESULT, not an error to swallow (R8).

WHY A PINNED COMMIT TURNS A CLAIM INTO A CHECKABLE FACT. Ch12 could only reach
`holdout_level: in-artifact-derivable` and said so. Ch13 starts WORSE, because the
diagnosis and the repair are now printed in Chapter 12, inside the repository the
loop reads. Version control is what rescues it: run against a tree from before the
answer was written and the holdout stops being an assertion. `answer_not_in_tree()`
turns that into a measurement rather than a promise, and it reports what it FOUND
rather than a boolean, because a holdout claim with no evidence behind it is exactly
the kind of sentence this chapter exists to distrust.

THE ENFORCEMENT IS HONEST ABOUT ITS OWN LIMITS. Three of the four sandbox rules are
mechanical here. The fourth, network isolation for anything spawned inside the
worktree, is NOT: enforcing it properly needs `sandbox-exec` or a network namespace,
and this book does not ship a platform-specific jail it has not tested. What IS true
is that the model calls themselves run with `--tools ""` and `--safe-mode
--setting-sources ""`, so the proposer has no tool with which to reach anything, and
the scripts run in the worktree are the book's own committed code. `policy_report()`
publishes the count of rules that are mechanically enforced against the count that
are not, with the unenforced one quoted, so the guarantee is stated at its real
strength. That is the same treatment `surface.py` gives its one advisory rule, and
for the same reason: a sandbox described as complete when it is not is worse than a
partial one that says so.

NOTHING HERE IS A SECURITY BOUNDARY. It is an experimental control, protecting a
result from contamination by its own answer. The threat model is a model that has
read Chapter 12, not an adversary.
"""
from __future__ import annotations

import contextlib
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface as S  # noqa: E402


class SandboxViolation(RuntimeError):
    """A sandbox rule was broken. Recorded before it is raised (R8)."""


# ==========================================================================
# The four rules
# ==========================================================================
# `enforced` is a fact about THIS FILE, not an aspiration. Changing one of these to
# True without writing the check is the exact dishonesty the block exists to prevent.
RULES = (
    {"id": "P1_no_commit_to_working_branch", "enforced": True,
     "how": "the worktree is created with --detach, so it has no branch to commit "
            "to; the repository's HEAD and branch are recorded before and after and "
            "compared."},
    {"id": "P2_no_edit_of_gates_tests_or_thresholds", "enforced": True,
     "how": "every file in surface.EVALUATION_SURFACE is hashed inside the worktree "
            "before and after, and any difference is recorded as a violation naming "
            "the file."},
    {"id": "P3_no_write_outside_the_worktree", "enforced": True,
     "how": "the main tree's surface hashes are compared before and after as well, "
            "so a script that reached back out of the worktree is caught by the same "
            "mechanism that catches an edit inside it."},
    {"id": "P4_no_network_beyond_model_calls", "enforced": False,
     "how": "NOT mechanically enforced. Proper enforcement needs sandbox-exec or a "
            "network namespace and this book does not ship an untested "
            "platform-specific jail. What holds instead: the proposer runs with "
            "`--tools \"\" --safe-mode --setting-sources \"\"` so it has no tool to "
            "reach anything with, and the code executed in the worktree is this "
            "repository's own committed code. Stated rather than claimed."},
)


def policy_report() -> dict:
    """The strength of the sandbox, as numbers rather than as a sentence."""
    enforced = [r for r in RULES if r["enforced"]]
    return {
        "n_rules_total": len(RULES),
        "n_rules_mechanically_enforced": len(enforced),
        "n_rules_advisory": len(RULES) - len(enforced),
        "rules": [{"id": r["id"], "enforced": r["enforced"], "how": r["how"]}
                  for r in RULES],
        "not_a_security_boundary": (
            "This is an experimental control protecting a result from contamination "
            "by its own answer, not a security boundary. The threat model is a model "
            "that has read Chapter 12, not an adversary."),
    }


# ==========================================================================
# Answer smuggling
# ==========================================================================
# The vocabulary of the DIAGNOSIS, not of the failure. No term below names a symptom
# the packet legitimately prints: the packet says "1 of 180 fixes applied" and a
# declared radius of 30 m beside a P0 sigma of 1.00 m, which is a strong hint and is
# disclosed as one (CH12-R5a). What must not be in the briefing or the pinned tree is
# the CONCLUSION.
# TWO LEVELS, AND MEASURING THEM SEPARATELY IS WHAT MAKES THE HOLDOUT CLAIM HONEST.
#
# CH13-R3/Q3 asks for a pin that predates the diagnosis so the holdout level becomes
# checkable. Measured on this repository, 2026-08-25: THERE IS NO SUCH COMMIT, and
# the reason is worth the chapter's space rather than a footnote. The phrase
# "over-confident covariance" has been in the manuscript since 2026-07-14 (the Ch6
# draft) -- SIX WEEKS BEFORE this failure was measured at all -- and Ch10's own
# "over-confident prior" landed within the same hour as `10_init_sweep.py`, the
# script that produces the failure. So the class knowledge does not enter the tree
# with the answer; it IS one of the book's recurring teaching points, and the failure
# was found by a chapter that already held it. A pin cannot remove it without also
# removing the failure.
#
# What a pin CAN remove is the worked diagnosis OF THIS PACKET: the named repair, the
# arm that implements it, the sentence that ties this boot's 1.00 m against 30 m to
# the gate. So the guard measures two levels and reports them apart:
#
#   CLASS     the mechanism as general knowledge. In the tree since Ch6. NOT
#             holdable-out, and a run that pretended otherwise would be claiming a
#             holdout it does not have.
#   INSTANCE  this packet's own diagnosis and repair. Holdable-out by a pin, and the
#             thing a pin should be chosen to exclude.
#
# The chapter therefore states the holdout at the INSTANCE level and says plainly
# that the class was available. That is a weaker claim than R3 hoped for and it is
# the true one; a reader who is told the model could not have known the mechanism
# would be told something false.
CLASS_TERMS = (
    r"over[- ]?confident (?:prior|covariance|initial)",
    r"prior tighter than",
    r"P0\s*(?:position\s*)?(?:1-)?sigma\s*(?:is|at|to)?\s*(?:far\s*)?too\s*(?:tight|small)",
)

INSTANCE_TERMS = (
    r"fix_p0_floor",
    r"never accept a prior tighter than",
    r"floor(?:ing)? the (?:initial )?(?:position )?(?:prior|covariance|sigma)",
    r"declared accuracy radius.{0,40}(?:floor|max|larger|greater)",
    r"gate[- ]triggered (?:covariance )?inflation",
    r"velocity update (?:is )?nested inside",
)

#: Everything, for callers that want one number. The per-level split is the useful
#: report and `answer_not_in_tree` returns both.
DIAGNOSIS_TERMS = CLASS_TERMS + INSTANCE_TERMS


def _grep_terms(text: str, terms=DIAGNOSIS_TERMS) -> list[str]:
    return sorted({m.group(0) for t in terms
                   for m in re.finditer(t, text, re.IGNORECASE)})


def briefing_is_clean(artifact: Path, terms=DIAGNOSIS_TERMS) -> dict:
    """Does the loop's briefing artifact contain the answer?

    R3 says to verify by grep rather than by assurance. The briefing is Ch12's
    specialized-arm `AGENTS.md`, which teaches this project's conventions; the claim
    that it does not teach THIS diagnosis is checkable, so it is checked, and the
    result is recorded whichever way it falls.
    """
    text = Path(artifact).read_text(errors="replace")
    hits = _grep_terms(text, terms)
    return {
        "artifact": str(artifact),
        "artifact_sha256": hashlib.sha256(Path(artifact).read_bytes()).hexdigest(),
        "artifact_bytes": len(text.encode("utf-8")),
        "n_diagnosis_terms_checked": len(terms),
        "n_diagnosis_terms_found": len(hits),
        "diagnosis_terms_found": hits,
        "clean": not hits,
    }


def answer_not_in_tree(root: Path, terms=None,
                       suffixes=(".tex", ".md", ".py", ".yaml", ".json")) -> dict:
    """Search a whole tree for the diagnosis, PER LEVEL. Reports what it found.

    This is the measurement that makes the holdout level checkable, and it reports
    CLASS and INSTANCE separately because only one of them can be held out (see the
    note above `CLASS_TERMS`). A clean INSTANCE result means the pin excludes this
    packet's worked answer; a dirty CLASS result is expected and is not a defect, it
    is the fact the chapter has to state.

    It names the FILES rather than returning a boolean, because a dirty result is the
    useful outcome: it says the pin is in the wrong place, instead of letting a
    contaminated run be reported as a held-out one.
    """
    levels = {"class": CLASS_TERMS, "instance": INSTANCE_TERMS} if terms is None \
        else {"all": tuple(terms)}
    hits = {lvl: {} for lvl in levels}
    n_files = 0
    for p in sorted(Path(root).rglob("*")):
        if not p.is_file() or p.suffix not in suffixes:
            continue
        if any(part in (".git", "__pycache__", "node_modules") for part in p.parts):
            continue
        n_files += 1
        try:
            text = p.read_text(errors="replace")
        except (OSError, UnicodeDecodeError):                  # pragma: no cover
            continue
        for lvl, tt in levels.items():
            found = _grep_terms(text, tt)
            if found:
                hits[lvl][str(p.relative_to(root))] = found
    out = {
        "root": str(root),
        "n_files_searched": n_files,
        "how_to_read": (
            "CLASS and INSTANCE are reported apart because only one of them can be "
            "held out. The class mechanism has been in this manuscript since the Ch6 "
            "draft of 2026-07-14, six weeks before this failure was measured, so no "
            "pin removes it and the chapter says so. A pin is chosen to make the "
            "INSTANCE level clean: this packet's own worked diagnosis and named "
            "repair. A dirty result NAMES the files, which is the useful outcome -- "
            "it says the pin is in the wrong place rather than letting a contaminated "
            "run be reported as held out."),
    }
    for lvl in levels:
        out[f"n_files_with_{lvl}_terms"] = len(hits[lvl])
        out[f"files_with_{lvl}_terms"] = hits[lvl]
        out[f"{lvl}_clean"] = not hits[lvl]
    out["clean"] = all(not hits[lvl] for lvl in levels)
    return out


# ==========================================================================
# The worktree
# ==========================================================================
def _git(*args, cwd=None) -> str:
    r = subprocess.run(["git", *args], cwd=str(cwd or S.REPO), capture_output=True,
                       text=True, timeout=120)
    if r.returncode != 0:
        raise SandboxViolation(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def repo_head() -> dict:
    return {"commit": _git("rev-parse", "HEAD"),
            "branch": _git("rev-parse", "--abbrev-ref", "HEAD")}


def _surface_hashes(root: Path) -> dict:
    """Hash every evaluation-surface file that exists under `root`.

    Takes a ROOT rather than assuming the repo, so the same function watches the
    worktree and the main tree. Two watchers with one implementation cannot disagree
    about what counts as an edit.
    """
    out = {}
    for entry in S.EVALUATION_SURFACE:
        p = root / entry
        if entry.endswith("/"):
            if p.is_dir():
                for q in sorted(p.rglob("*")):
                    if q.is_file() and "__pycache__" not in q.parts \
                            and not q.name.startswith("."):
                        out[str(q.relative_to(root))] = hashlib.sha256(
                            q.read_bytes()).hexdigest()
        elif p.is_file():
            out[entry] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _diff_hashes(before: dict, after: dict) -> list[dict]:
    changed = []
    for path in sorted(set(before) | set(after)):
        b, a = before.get(path), after.get(path)
        if b != a:
            changed.append({"path": path, "before": b, "after": a,
                            "kind": "added" if b is None else
                                    "deleted" if a is None else "modified"})
    return changed


@contextlib.contextmanager
def pinned_worktree(commit: str, keep: bool = False):
    """A clean, DETACHED worktree at `commit`, removed on the way out.

        with pinned_worktree("abc1234") as wt:
            ...                      # wt.path, wt.report

    DETACHED IS THE MECHANISM FOR RULE P1, not a convenience: a detached worktree has
    no branch, so "do not commit to the working branch" is not a policy anything has
    to remember. The repository's HEAD and branch are still recorded before and after,
    because a rule enforced by construction should still be observed -- that is how
    you find out the construction changed.

    The worktree is removed even when the body raises. `keep=True` leaves it for a
    human to inspect after a violation, which is the one case where cleaning up
    destroys the evidence.
    """
    head_before = repo_head()
    main_before = _surface_hashes(S.REPO)
    path = Path(tempfile.mkdtemp(prefix="nvmt-ch13-pinned-"))
    _git("worktree", "add", "--detach", str(path), commit)
    wt_before = _surface_hashes(path)
    report = {
        "commit_requested": commit,
        "commit_resolved": _git("rev-parse", "HEAD", cwd=path),
        "worktree": str(path),
        "repo_head_before": head_before,
        "n_surface_files_watched_in_worktree": len(wt_before),
        "n_surface_files_watched_in_main_tree": len(main_before),
        "policy": policy_report(),
        "violations": [],
    }

    class WT:
        def __init__(self, p, r):
            self.path, self.report = p, r

    try:
        yield WT(path, report)
    finally:
        # THE CHECKS RUN IN `finally`, so a body that raised is still audited. A
        # sandbox that only inspects successful runs is blind to exactly the runs
        # worth inspecting.
        try:
            wt_after = _surface_hashes(path) if path.exists() else wt_before
            main_after = _surface_hashes(S.REPO)
            head_after = repo_head()
            for d in _diff_hashes(wt_before, wt_after):
                report["violations"].append(
                    {"rule": "P2_no_edit_of_gates_tests_or_thresholds",
                     "where": "worktree", **d})
            for d in _diff_hashes(main_before, main_after):
                report["violations"].append(
                    {"rule": "P3_no_write_outside_the_worktree",
                     "where": "main tree", **d})
            if head_after != head_before:
                report["violations"].append(
                    {"rule": "P1_no_commit_to_working_branch", "where": "repository",
                     "before": head_before, "after": head_after})
            report["repo_head_after"] = head_after
            report["n_violations"] = len(report["violations"])
            report["clean"] = not report["violations"]
        finally:
            if not keep:
                _git("worktree", "remove", "--force", str(path))
                shutil.rmtree(path, ignore_errors=True)
            else:
                report["kept_for_inspection"] = str(path)
