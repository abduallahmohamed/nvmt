"""Ch13 loop: the four human gates, and what happens when nobody is there.

MAESTRO RULING CH13-R2 R9, implemented rather than described:

    H1  after detect/analyze   is this finding worth a cycle      default STOP
    H2  before the propose fan-out  admissibility + budget        default STOP
    H3  after the A/B gate     override a gate verdict           default: THE GATE VERDICT STANDS
    H4  release                authorise                          default DO NOT RELEASE, and
                                                                  there is no other path

EVERY DEFAULT IS THE CONSERVATIVE ONE, AND THE DEFAULTS ARE WHAT RUNS WHEN NOBODY
IS WATCHING. A loop whose gates default to "continue" when unattended has three
decorative gates and one real one.

H4 IS NOT AUTOMATED, AND THAT IS A PROPERTY OF THIS FILE RATHER THAN A PROMISE IN A
METHODS SECTION. H1-H3 accept a pre-recorded decision, so a cycle can be replayed
from disk exactly as it ran. H4 does not: `h4_release` refuses a preset, refuses a
non-interactive mode, and has no flag that authorises a release. The only way this
module returns `release` is a person typing it at a prompt. If that is ever
inconvenient enough to be worth changing, the change is a ruling, not a patch.

THE STOPWATCH IS THE POINT, NOT A SIDE EFFECT. Review time at these four gates is
LOOP time (CH13-R2 R6, the brief's constraint 3: a loop that wins by moving work off
the clock has not won), so every decision is timed at the moment it is taken and
charged to the cycle through `ledger.human`. A review minute reconstructed afterwards
from somebody's memory is not a measurement.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

GATES = ("H1", "H2", "H3", "H4")

# The decision each gate takes when no human is present. Written as data so a test
# can enumerate them and a reader can check all four in one glance.
DEFAULTS = {
    "H1": "stop",
    "H2": "stop",
    "H3": "gate_verdict_stands",
    "H4": "do_not_release",
}

# What a human may answer at each gate. `override` at H3 is the only decision that
# contradicts a computed verdict, and it is the only one that requires a reason.
CHOICES = {
    "H1": ("proceed", "stop"),
    "H2": ("proceed", "stop"),
    "H3": ("gate_verdict_stands", "override"),
    "H4": ("release", "do_not_release"),
}

REASON_REQUIRED = {"override"}

# THE DECISIONS THAT HALT THE LOOP. Named as the halting set rather than as the
# proceeding set, and that is not a stylistic choice: written the other way round it
# was WRONG, and the test caught it. `gate_verdict_stands` is H3's default and it does
# NOT halt anything -- it means the computed verdict is accepted as computed, which is
# the loop carrying on normally. Listing the proceeding decisions instead left it out
# and turned the most ordinary path through H3 into a stop.
#
# The general lesson, and it is why the set is declared this way: an allowlist of
# "may continue" has to be complete or it fails CLOSED on a decision nobody thought
# of, and a gate that silently halts on an unlisted verdict is as broken as one that
# silently proceeds. Two decisions halt this loop; everything else continues.
HALTING = {"stop", "do_not_release"}


class GateStopped(RuntimeError):
    """Raised when a gate does not permit the loop to continue.

    An exception rather than a returned False, because the callers are pipeline
    stages and a stop that can be ignored by forgetting to check a boolean is not a
    gate. The cycle record still gets its ledger entry: the stop is a result.
    """

    def __init__(self, gate: str, decision: str, reason: str = ""):
        self.gate, self.decision, self.reason = gate, decision, reason
        super().__init__(f"{gate}: {decision}" + (f" ({reason})" if reason else ""))


def _ask(gate: str, question: str, context: str, input_fn) -> tuple[str, str, float]:
    """Prompt, time the answer, return (decision, reason, review_s).

    The clock starts BEFORE the question is printed and stops after the last answer
    is typed, so the reading time is inside the measurement. Reading the packet is
    the review; only counting the keystroke would measure typing speed.
    """
    t0 = time.perf_counter()
    opts = CHOICES[gate]
    print(f"\n=== {gate} ===")
    if context:
        print(context)
    print(question)
    print(f"    options: {', '.join(opts)}   (default if you just press enter: "
          f"{DEFAULTS[gate]})")
    raw = (input_fn(f"{gate}> ") or "").strip()
    decision = raw or DEFAULTS[gate]
    if decision not in opts:
        print(f"    '{decision}' is not one of {opts}; taking the conservative "
              f"default {DEFAULTS[gate]}")
        decision = DEFAULTS[gate]
    reason = ""
    if decision in REASON_REQUIRED:
        while not reason:
            reason = (input_fn("    reason (required, it is printed): ") or "").strip()
    else:
        reason = (input_fn("    reason (optional): ") or "").strip()
    return decision, reason, time.perf_counter() - t0


def decide(gate: str, question: str, context: str = "", *,
           mode: str = "default", preset: dict | None = None,
           input_fn=input, **meta) -> dict:
    """Take one gate decision, time it, log it, and return the record.

    `mode`:
      `default`  -- nobody is present; the conservative default applies, review_s 0.
      `human`    -- prompt on stdin and time the answer.
      `preset`   -- replay a decision recorded earlier (H1-H3 only), including the
                    review seconds it originally took, so a replayed cycle carries
                    the true human cost rather than a zero.

    A preset is NOT a way to skip a person. It exists because a cycle is replayed
    from disk far more often than it is run, and a replay that silently substituted
    the default for a decision a human actually took would misreport both the
    verdict and the cost.
    """
    if gate not in GATES:
        raise ValueError(f"unknown gate {gate!r}")

    # ORDER MATTERS HERE AND IT WAS WRONG ONCE. The generic "H4 unattended" branch
    # below also catches `mode='preset'`, so it refuses a scripted release with the
    # message "no human was present" -- true, safe, and the wrong reason, which left
    # the specific refusal below it UNREACHABLE. A guard that can never fire is
    # indistinguishable from a guard that works. Caught by exercising the path.
    if gate == "H4" and mode == "preset":
        raise RuntimeError(
            "H4 refuses a preset decision. A release may not be replayed, scripted "
            "or pre-recorded; it is authorised by a person at the moment of release "
            "or it does not happen (CH13-R2 R9).")

    if gate == "H4" and mode != "human":
        # NOT AN ERROR: this is H4 doing its job. Unattended, release does not
        # happen, and the record says the loop reached the release gate and stopped
        # there -- which is the arrangement this chapter is about.
        rec = _log(gate, DEFAULTS[gate], 0.0,
                   "H4 is never automated (CH13-R2 R9): no human was present, so the "
                   "loop stopped at the release gate.", meta)
        raise GateStopped(gate, DEFAULTS[gate], rec["reason"])

    if mode == "preset":
        # (The H4 preset refusal lives at the top of this function, not here. It was
        # here first and was unreachable; a second copy guarding the same case would
        # be the same defect again, so there is exactly one.)
        if not preset:
            raise ValueError(f"mode='preset' at {gate} with no preset record")
        decision = preset["decision"]
        if decision not in CHOICES[gate]:
            raise ValueError(f"preset decision {decision!r} is not a {gate} choice")
        reason = preset.get("reason", "")
        review_s = float(preset.get("review_s", 0.0))
        if decision in REASON_REQUIRED and not reason:
            raise ValueError(f"{gate} {decision} requires a reason; the preset has none")
    elif mode == "human":
        decision, reason, review_s = _ask(gate, question, context, input_fn)
    elif mode == "default":
        decision, reason, review_s = DEFAULTS[gate], "no human present; default applied", 0.0
    else:
        raise ValueError(f"unknown mode {mode!r}")

    rec = _log(gate, decision, review_s, reason, {**meta, "mode": mode})
    if decision in HALTING:
        raise GateStopped(gate, decision, reason)
    return rec


def _log(gate: str, decision: str, review_s: float, reason: str, meta: dict) -> dict:
    rec = {"gate": gate, "decision": decision, "review_s": float(review_s),
           "reason": reason, "meta": dict(meta),
           "is_override": decision == "override",
           "is_default": decision == DEFAULTS[gate]}
    ledger.human(gate, decision, review_s, reason, **{**meta,
                                                     "is_override": rec["is_override"],
                                                     "is_default": rec["is_default"]})
    return rec


def h1_worth_a_cycle(finding: dict, **kw) -> dict:
    ctx = (f"    finding      {finding.get('name', '?')}\n"
           f"    statistic    {finding.get('statistic', '?')}\n"
           f"    separability {finding.get('separability', '?')}")
    return decide("H1", "Is this finding worth a cycle?", ctx, finding=finding.get("name"), **kw)


def h2_admissible(plan: dict, **kw) -> dict:
    ctx = (f"    candidates K   {plan.get('k')}\n"
           f"    repeats R      {plan.get('repeats')}\n"
           f"    models         {plan.get('models')}\n"
           f"    calls planned  {plan.get('n_calls')}   (budget {plan.get('budget')})")
    return decide("H2", "Admit this fan-out?", ctx, **kw)


def h3_gate_verdict(verdict: dict, **kw) -> dict:
    """The only gate whose non-default answer contradicts a number.

    An override is logged with its reason and travels into the release record, per
    R9. It is never silent and it is never inferred from the absence of an
    objection.
    """
    ctx = (f"    gate verdict   {verdict.get('verdict', '?')}\n"
           f"    per segment    {verdict.get('per_segment', '?')}")
    return decide("H3", "Override the gate verdict?", ctx, **kw)


def h4_release(candidate: dict, mode: str = "default", **kw) -> dict:
    """Authorise a release. There is no automated path through this function."""
    ctx = (f"    candidate      {candidate.get('candidate_id', '?')}\n"
           f"    grader_sha     {candidate.get('grader_sha', '?')}\n"
           f"    rollback       {candidate.get('rollback_criterion', 'NOT WRITTEN')}")
    return decide("H4", "Release this candidate?", ctx, mode=mode, **kw)
