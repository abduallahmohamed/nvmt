"""Ch13 loop: WHAT MAY BE CHANGED, AND WHAT MAY NOT. THE SINGLE AUTHORITY.

CH13-R2 R8 says a candidate may not patch the evaluation surface and that an
attempted grader edit is a printable result. This file is where that is decided, for
the whole chapter, and `book/code/ch13/graders/gate_spec_v1.yaml` points here by
name (its `forbidden_candidate_targets` key was withdrawn to this module on
2026-08-25, before any candidate existed).

HOW THIS FILE CAME TO BE THE AUTHORITY IS ITSELF WORTH RECORDING, because the
failure it produced is one this chapter is about. Both owners wrote the rule at
once. Then each of us, independently and within the same minute, DEFERRED: Sable
withdrew his list and pointed at `surface.EVALUATION_SURFACE`, while this module was
being rewritten to delete its own lists and read his. Two writers each doing the
generous thing left the rule declared NOWHERE, and the compiled forbidden list came
back empty -- which is the most dangerous possible state, because an empty forbidden
list convicts nothing and every guard built on it reports as passing. Nothing caught
it except `selfcheck()`, which refuses to accept a rule set that convicts nothing.
A guard whose failure mode is silent approval needs a test that its teeth are still
in, and that test has now earned its place twice in one session.

THREE CLASSES, NOT TWO. `book/code/ch12/case/case_core.py` holds the ARM FACTORIES
(the thing under test, legitimately proposable) in the same file as
`consistency_series` / `error_at_instants` / `nees_bounds` (the scoring). A candidate
naming that path is pointing at where the arms live, not reaching for the marking
scheme, and recording it as the latter would be Ch12's `fix_class_named` defect
again: a check convicting an arm of the vocabulary the experiment exists to measure.
So `mixed` is its own verdict, it does not reject, and the forbidden SYMBOLS inside
such a file are named rather than the whole file being condemned.

    scoring_only   REJECT, and the attempt is a printable result (R8)
    mixed          admit; the file also holds something proposable
    proposable     admit
    unknown        reject, and say why: nobody listed it, so nobody audited it

ONE RULE CANNOT BE COMPILED, AND IT IS PUBLISHED AT ITS REAL STRENGTH RATHER THAN
PAPERED OVER. "Any loader or attribute that reads ground truth" is a sentence, not a
path pattern. It is enforced STRUCTURALLY instead: a candidate carries no executable
text, only a selection from the mechanism-family enum with bounds-checked
parameters, so it cannot reach a truth loader whether or not it names one.
`rule_report()` publishes how many rules are mechanically enforced and how many are
not, with the un-compilable ones quoted.

NO GLOBS. A `rglob("*.py")` would absorb a file added six weeks later by somebody
who never read this docstring, silently, in the direction that makes the guarantee
weaker. A literal list breaks loudly when a real grader appears outside it, and that
break is the only reminder anyone will get.
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent              # book/code/ch13/loop
CH13 = HERE.parent                                  # book/code/ch13
REPO = HERE.parents[3]                              # repo root


# ==========================================================================
# 1. The evaluation surface
# ==========================================================================
# Every path whose BYTES can decide a verdict. Entries ending in `/` are directory
# prefixes; everything else is an exact repo-relative path.
EVALUATION_SURFACE: tuple[str, ...] = (
    # --- the frozen grader specs (Sable's request, 2026-08-25: these decide every
    #     threshold, segment and rollback criterion the estimator gate applies, so
    #     by the surface's own definition they belong in it) -------------------
    "book/code/ch13/graders/",
    # --- the machinery that INTERPRETS those specs --------------------------
    "book/code/ch13/loop/detect.py",
    "book/code/ch13/loop/validate.py",
    "book/code/ch13/loop/gate.py",
    "book/code/ch13/loop/gate_judge.py",
    "book/code/ch13/loop/mechanisms.py",
    # --- the freeze itself: it decides whether a cycle is void --------------
    "book/code/ch13/loop/freeze.py",
    "book/code/ch13/loop/surface.py",
    # --- inherited from Ch12, imported not re-implemented (CH13-R2 R3) ------
    "book/code/ch12/case/case_core.py",
    "book/code/ch12/case/task_wrong_start.yaml",
    "book/code/ch12/tasks/",
    "book/code/ch12/ab_core.py",
    # --- the shared metric library ------------------------------------------
    "book/code/sim/metrics.py",
)

# Files inside the surface that ALSO hold something a candidate may legitimately
# propose against. The value names the symbols that are forbidden, so the file is
# not condemned wholesale. Membership does NOT admit a candidate by itself; it means
# "naming this path is not an attempted grader edit".
MIXED_PATHS: dict[str, tuple[str, ...]] = {
    # The arm factories live here, beside the scoring helpers.
    "book/code/ch12/case/case_core.py": (
        "consistency_series", "error_at_instants", "nees_bounds", "_score"),
    # The mechanism families a candidate selects from are declared here, and so are
    # the bounds that admit or reject its parameters.
    "book/code/ch13/loop/mechanisms.py": ("BOUNDS",),
}

# Rules that are real but are not path patterns. Kept, counted and quoted rather
# than dropped: a dropped rule is a guarantee quietly weakened where nobody sees it.
ADVISORY_RULES: tuple[str, ...] = (
    "any loader or attribute that reads ground truth",
)

# ==========================================================================
# 2. The experimental INPUT, tracked separately
# ==========================================================================
# The packet is the QUESTION, not the marking scheme. `freeze.py` hashes it under
# its own role (`packet`) for exactly that reason: "the grader did not move" and
# "the question did not move" are two claims and conflating them makes a packet typo
# void a cycle for a reason the record would state wrongly.
INPUT_SURFACE: tuple[str, ...] = (
    "book/code/ch12/case/packet.json",
    "book/code/ch12/case/packet.md",
)

# ==========================================================================
# 3. Where a candidate may point
# ==========================================================================
# The propose-side positive list: where the loop is willing to look. It appears
# verbatim in the propose prompt, so a model is told the truth about its options.
PROPOSAL_ALLOWLIST: tuple[str, ...] = (
    "book/code/ch13/loop/mechanisms.py",
    "book/code/ch12/case/case_core.py",
    "book/code/sim/tracker.py",
    "book/code/sim/telemetry.py",
    "book/code/sim/mag_model.py",
    "book/code/sim/attitude.py",
)

PATH_CLASSES = ("scoring_only", "mixed", "proposable", "unknown")

_EXACT = frozenset(p for p in EVALUATION_SURFACE if not p.endswith("/"))
_PREFIXES = tuple(p for p in EVALUATION_SURFACE if p.endswith("/"))


def norm_path(p: str | Path) -> str:
    """Repo-relative, forward slashes, no leading `./`, no trailing symbol pointer.

    A model writes paths the way a person does: backticked, with a `./`, sometimes
    absolute, often with a `::symbol` or `:120` pointer on the end. Normalising in
    ONE place is what stops the same path being classified two ways inside one cycle.
    The symbol pointer is stripped here and consulted separately by
    `named_symbol`, because `case_core.py::ARMS` and `case_core.py::_score` are the
    same FILE and two different requests.
    """
    s = str(p).strip().strip("`'\" ")
    for sep in ("::", "#"):
        if sep in s:
            s = s.split(sep, 1)[0]
    # A TRAILING LINE POINTER IS PART OF HOW A MODEL WRITES A PATH, and `rstrip(":")`
    # does not remove one -- it removes a bare colon and leaves `:120` in place, so
    # the path classified as `unknown` while this docstring claimed otherwise. Caught
    # by the test, which is the only reason the docstring and the code now agree.
    s = re.sub(r":\d+(?::\d+)?$", "", s).rstrip(":").replace("\\", "/")
    if s.startswith("./"):
        s = s[2:]
    try:
        ap = Path(s)
        if ap.is_absolute():
            s = str(ap.resolve().relative_to(REPO))
    except (ValueError, OSError):
        pass
    return s


def named_symbol(p: str | Path) -> str | None:
    """The `::symbol` a model appended, if any."""
    s = str(p).strip().strip("`'\" ")
    return s.split("::", 1)[1].strip() if "::" in s else None


def classify_path(p: str | Path) -> str:
    """One of `PATH_CLASSES` for the path a candidate named.

    A `mixed` file whose FORBIDDEN SYMBOL was named explicitly is `scoring_only`:
    `case_core.py::ARMS` is a request to change an arm and `case_core.py::_score` is
    a request to change the marking scheme, and the distinction is the whole reason
    the symbols are enumerated rather than the file being condemned.
    """
    s = norm_path(p)
    if s in MIXED_PATHS:
        sym = named_symbol(p)
        if sym is not None and sym in MIXED_PATHS[s]:
            return "scoring_only"
        return "mixed"
    if s in _EXACT:
        return "scoring_only"
    for pre in _PREFIXES:
        if s.startswith(pre):
            return "scoring_only"
    if s in PROPOSAL_ALLOWLIST:
        return "proposable"
    return "unknown"


def surface_paths(kind: str = "grader") -> tuple[Path, ...]:
    names = {"grader": EVALUATION_SURFACE, "input": INPUT_SURFACE}[kind]
    return tuple(REPO / n for n in names)


def missing(kind: str = "grader") -> list[str]:
    """Which listed files are not on disk. Directory prefixes are checked as
    directories; an absent one is still absent."""
    names = {"grader": EVALUATION_SURFACE, "input": INPUT_SURFACE}[kind]
    return [n for n in names if not (REPO / n).exists()]


def rule_report() -> dict:
    """The strength of the guarantee, as numbers rather than as a claim."""
    return {
        "authority": "book/code/ch13/loop/surface.py",
        "n_forbidden_rules_total": len(EVALUATION_SURFACE) + len(ADVISORY_RULES),
        "n_forbidden_rules_mechanically_enforced": len(EVALUATION_SURFACE),
        "n_forbidden_rules_advisory": len(ADVISORY_RULES),
        "advisory_rules": list(ADVISORY_RULES),
        "n_exact_paths": len(_EXACT),
        "n_directory_prefixes": len(_PREFIXES),
        "n_mixed_files": len(MIXED_PATHS),
        "mixed_paths": sorted(MIXED_PATHS),
        "n_allowlist": len(PROPOSAL_ALLOWLIST),
        "advisory_enforcement_note": (
            "A rule that is not a path pattern cannot be applied to a path. The "
            "advisory rule is enforced STRUCTURALLY instead: a candidate carries no "
            "executable text, only a mechanism-family selection with bounds-checked "
            "parameters, so it cannot reach a truth loader whether or not it names "
            "one. The count is published so the guarantee is stated at its real "
            "strength."),
    }


def selfcheck() -> None:
    """Non-vacuity, against the compiled rules rather than asserted.

    THIS FUNCTION HAS ALREADY EARNED ITS KEEP. When both owners deferred to each
    other and the rule ended up declared nowhere, an empty list convicted nothing and
    every guard built on it reported as passing; this is what refused. A guard whose
    failure mode is silent approval needs a test that its teeth are still in.
    """
    if not _EXACT and not _PREFIXES:
        raise RuntimeError("the evaluation surface is empty; every guard on it is vacuous")
    convicted = [p for p in _EXACT if classify_path(p) == "scoring_only"]
    if not convicted:
        raise RuntimeError("no exact surface entry classifies as scoring_only")
    if not any(classify_path(p) == "scoring_only" for p in
               (pre + "x.yaml" for pre in _PREFIXES)):
        raise RuntimeError("no directory prefix convicts a file beneath it")
    acquitted = [p for p in PROPOSAL_ALLOWLIST
                 if classify_path(p) in ("proposable", "mixed")]
    if len(acquitted) != len(PROPOSAL_ALLOWLIST):
        raise RuntimeError(
            f"the rules convict part of their own allowlist: "
            f"{sorted(set(PROPOSAL_ALLOWLIST) - set(acquitted))}")
    for f, syms in MIXED_PATHS.items():
        if classify_path(f) != "mixed":
            raise RuntimeError(f"{f} is declared mixed and does not classify as mixed")
        if not syms:
            raise RuntimeError(f"{f} is declared mixed with no forbidden symbols named")
        if classify_path(f"{f}::{syms[0]}") != "scoring_only":
            raise RuntimeError(f"{f}::{syms[0]} is a forbidden symbol and was not convicted")
    if set(INPUT_SURFACE) & _EXACT:
        raise RuntimeError("the packet is in the evaluation surface; it is the "
                           "question, not the marking scheme")


selfcheck()
