"""Ch13 loop: the clock and the cash register.

One append-only JSONL per cycle, `book/code/ch13/cycles/<cycle_id>/ledger.jsonl`,
holding four kinds of record: a STAGE (a span of the pipeline), a CALL (one CLI
invocation, with whatever accounting that vendor publishes), a HUMAN record (an
H1-H4 gate: how long the person looked and what they decided) and a NOTE.

WHY THE CALLEE TIMES ITSELF. `13_productivity` has to charge validate's CPU to the
loop, and validate is Sable's code. A timing taken by the caller and a timing taken
by the callee agree exactly until somebody adds a retry, a cache hit or a lazy
import, and then they disagree silently in the direction that flatters the loop. So
this module is imported by both halves and every stage times itself from the inside.

WHY HUMAN TIME IS IN THE SAME FILE AS MACHINE TIME (CH13-R2 R6, brief constraint 3).
A loop that wins by moving work off the clock has not won. H1-H4 review minutes are
loop cost, so they are recorded by the same mechanism, in the same units, in the same
file -- not reconstructed afterwards from a note in someone's memory.

THREE CLOCKS, AND THEY ARE NOT INTERCHANGEABLE. Every span records wall time, this
process's own CPU, and the CPU of every child process it waited for. They answer
different questions: wall is what the operator waits, self CPU is what the loop's own
arithmetic costs, child CPU is what the CLIs and the spawned interpreters cost.

CHILD CPU IS PROCESS-GLOBAL AND THEREFORE WRONG UNDER CONCURRENCY, AND THIS MODULE
SAYS SO RATHER THAN PUBLISHING IT ANYWAY. `resource.getrusage(RUSAGE_CHILDREN)`
reports totals for the whole process, so two overlapping spans each attribute the
other's children to themselves. The propose stage fans out K candidates in parallel,
which is exactly that case. A span opened while another is open is therefore marked
`cpu_children_s_valid: false` and its child CPU is written as null, not as a number
nobody can use. The wall clock stays valid throughout, and the K per-call wall
clocks are published beside the stage's own so a reader can see the overlap instead
of inferring it from a sum that does not add up.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
import resource
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CH13 = HERE.parent
CYCLES_DIR = CH13 / "cycles"

_LOCK = threading.Lock()
_STATE = threading.local()
_OPEN_SPANS = 0           # process-wide, guarded by _LOCK: see the docstring
_ACTIVE_CYCLE: str | None = None

RECORD_KINDS = ("stage", "call", "human", "note")
HUMAN_GATES = ("H1", "H2", "H3", "H4")


def _now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def set_cycle(cycle_id: str | None) -> None:
    """Name the cycle every later record belongs to.

    A module global rather than a threaded-through argument, because the
    alternative is every one of Sable's emitters growing a `cycle_id=None`
    parameter it forwards and never reads. With no cycle set, spans still time
    themselves and write NOTHING -- so his emitters stay runnable standalone, and a
    `python3 13_loop_validation.py` outside a cycle cannot append to a cycle's
    ledger by accident.
    """
    global _ACTIVE_CYCLE
    _ACTIVE_CYCLE = cycle_id
    if cycle_id:
        (CYCLES_DIR / cycle_id).mkdir(parents=True, exist_ok=True)


def active_cycle() -> str | None:
    return _ACTIVE_CYCLE


def ledger_path(cycle_id: str | None = None) -> Path:
    cid = cycle_id or _ACTIVE_CYCLE
    if not cid:
        raise RuntimeError("no active cycle; call ledger.set_cycle(cycle_id) first")
    return CYCLES_DIR / cid / "ledger.jsonl"


def append(rec: dict, cycle_id: str | None = None) -> dict | None:
    """Append one record. Returns the record, or None when no cycle is active.

    Append-only and one JSON object per line, the same discipline as
    `12_ab_harness.py`'s run records and for the same reason: a bug in a reader
    never costs a re-run, and a death mid-cycle costs one line rather than a file.
    """
    cid = cycle_id or _ACTIVE_CYCLE
    if not cid:
        return None
    if rec.get("kind") not in RECORD_KINDS:
        raise ValueError(f"unknown ledger record kind {rec.get('kind')!r}")
    rec = {"cycle_id": cid, "written_at": _now(), **rec}
    p = ledger_path(cid)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(rec, ensure_ascii=False) + "\n"
    with _LOCK:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(line)
    return rec


def _cpu() -> tuple[float, float]:
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time(), ru.ru_utime + ru.ru_stime


@contextlib.contextmanager
def stage(name: str, cycle_id: str | None = None, **meta):
    """Time one stage of the loop. Use as a context manager.

        with ledger.stage("validate", n_arms=4) as sp:
            ...
            sp["meta"]["n_cells"] = 36

    The record is written on the way OUT, including when the body raises: a stage
    that died is a cost that was paid, and a productivity ledger that only records
    successes is a productivity ledger that lies about the failure rate.
    """
    global _OPEN_SPANS
    with _LOCK:
        _OPEN_SPANS += 1
        concurrent = _OPEN_SPANS > 1
    t0w, (t0s, t0c) = time.perf_counter(), _cpu()
    span = {"kind": "stage", "name": name, "t0": _now(), "meta": dict(meta),
            "ok": True, "error": None}
    try:
        yield span
    except BaseException as exc:                                # noqa: BLE001
        span["ok"] = False
        span["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        t1w, (t1s, t1c) = time.perf_counter(), _cpu()
        with _LOCK:
            _OPEN_SPANS -= 1
        span["t1"] = _now()
        span["wall_s"] = t1w - t0w
        span["cpu_self_s"] = t1s - t0s
        # See the module docstring: under concurrency this number would attribute a
        # sibling's children to this span, so it is withheld rather than published
        # with a caveat somebody has to remember to read.
        span["cpu_children_s"] = None if concurrent else t1c - t0c
        span["cpu_children_s_valid"] = not concurrent
        span["pid"] = os.getpid()
        append(span, cycle_id)


def call(model: str, purpose: str, parsed: dict | None, raw: dict,
         cycle_id: str | None = None, **meta) -> dict | None:
    """Record one CLI invocation.

    `parsed` is `ab_core.parse(...)`'s output or None when the transcript did not
    parse. THE COST FIELDS ARE COPIED AS THEY COME, INCLUDING THE NaNs: the Kimi CLI
    publishes no token count, no cost and no model echo, so this arm has a wall
    clock and nothing else. Writing a zero there instead of a null would make a
    missing measurement look like a free call, and every total computed downstream
    would be a Claude-only total wearing both vendors' names.
    """
    def _num(x):
        try:
            f = float(x)
        except (TypeError, ValueError):
            return None
        return None if f != f else f          # NaN -> null, so a sum cannot swallow it

    p = parsed or {}
    rec = {
        "kind": "call", "model": model, "purpose": purpose,
        "wall_s": raw.get("wall_s"),
        "returncode": raw.get("returncode"),
        "timed_out": raw.get("timed_out", False),
        "cost_usd_model_under_test": _num(p.get("cost_usd_model_under_test")),
        "cost_usd_invocation_total": _num(p.get("cost_usd_invocation_total")),
        "input_tokens": p.get("input_tokens"),
        "output_tokens": p.get("output_tokens"),
        "cache_read_tokens": p.get("cache_read_tokens"),
        "cache_creation_tokens": p.get("cache_creation_tokens"),
        "thinking_tokens": p.get("thinking_tokens"),
        "answer_chars": len(p.get("answer", "") or ""),
        "meta": dict(meta),
    }
    return append(rec, cycle_id)


def human(gate: str, decision: str, review_s: float, reason: str = "",
          cycle_id: str | None = None, **meta) -> dict | None:
    """Record one human gate. CHARGED TO THE LOOP (CH13-R2 R6).

    `review_s` is measured, not estimated: `authority.py` holds the stopwatch and
    calls this. A gate that defaulted without a person looking still writes a
    record, with `review_s` 0.0 and the decision `default`, because "how often did
    the loop stop on its own default" is one of the few honest things a single
    cycle can measure about authority.
    """
    if gate not in HUMAN_GATES:
        raise ValueError(f"unknown gate {gate!r}; expected one of {HUMAN_GATES}")
    return append({"kind": "human", "gate": gate, "decision": decision,
                   "review_s": float(review_s), "reason": reason, "meta": dict(meta)},
                  cycle_id)


def note(text: str, cycle_id: str | None = None, **meta) -> dict | None:
    return append({"kind": "note", "text": text, "meta": dict(meta)}, cycle_id)


def read(cycle_id: str | None = None) -> list[dict]:
    p = ledger_path(cycle_id)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def summarise(records: list[dict]) -> dict:
    """Totals, each with the basis it was computed over.

    EVERY TOTAL HERE NAMES ITS POPULATION, because a cost total whose denominator is
    unstated is the defect this book has paid for most often. `cost_usd_*` sums only
    the calls that PUBLISHED a cost (the Claude arm), and the count of calls that did
    not is published beside it rather than folded in as zero.
    """
    stages = [r for r in records if r["kind"] == "stage"]
    calls = [r for r in records if r["kind"] == "call"]
    humans = [r for r in records if r["kind"] == "human"]
    costed = [c for c in calls if c.get("cost_usd_model_under_test") is not None]
    cpu_ok = [s for s in stages if s.get("cpu_children_s_valid")]
    return {
        "n_stages": len(stages),
        "n_stages_failed": sum(1 for s in stages if not s.get("ok", True)),
        "n_calls": len(calls),
        "n_calls_by_model": {m: sum(1 for c in calls if c["model"] == m)
                             for m in sorted({c["model"] for c in calls})},
        "n_calls_with_published_cost": len(costed),
        "n_calls_without_published_cost": len(calls) - len(costed),
        "cost_usd_model_under_test_sum": sum(c["cost_usd_model_under_test"] for c in costed),
        "cost_usd_invocation_total_sum": sum(
            c["cost_usd_invocation_total"] for c in calls
            if c.get("cost_usd_invocation_total") is not None),
        # `input_tokens` IS NOT THE INPUT, AND THE FIRST REAL CALL PROVED IT.
        # A 13,893-byte prompt came back as `input_tokens = 2` with
        # `cache_creation_tokens = 18,555`: the CLI routes the bulk of a long prompt
        # through the prompt cache, so the field named "input" holds whatever was left
        # over. Publishing `input_tokens_sum` as the loop's input cost would have
        # understated it by four orders of magnitude, and it is the obvious key to
        # quote. All three are published, plus the sum a reader actually wants, and
        # `definitions` says which is which.
        "input_tokens_sum": sum(int(c["input_tokens"] or 0) for c in calls),
        "cache_creation_tokens_sum": sum(int(c.get("cache_creation_tokens") or 0)
                                         for c in calls),
        "cache_read_tokens_sum": sum(int(c.get("cache_read_tokens") or 0) for c in calls),
        "input_tokens_billed_sum": sum(
            int(c["input_tokens"] or 0) + int(c.get("cache_creation_tokens") or 0)
            + int(c.get("cache_read_tokens") or 0) for c in calls),
        "output_tokens_sum": sum(int(c["output_tokens"] or 0) for c in calls),
        "thinking_tokens_sum": sum(int(c.get("thinking_tokens") or 0) for c in calls),
        "stage_wall_s_sum": sum(float(s.get("wall_s") or 0.0) for s in stages),
        "call_wall_s_sum": sum(float(c.get("wall_s") or 0.0) for c in calls),
        "cpu_self_s_sum": sum(float(s.get("cpu_self_s") or 0.0) for s in stages),
        # The basis, stated: child CPU is summed only over spans that ran alone.
        "cpu_children_s_sum_over_valid_spans": sum(
            float(s.get("cpu_children_s") or 0.0) for s in cpu_ok),
        "n_spans_with_valid_child_cpu": len(cpu_ok),
        "n_spans_with_invalid_child_cpu": len(stages) - len(cpu_ok),
        "n_human_gates": len(humans),
        "human_review_s_sum": sum(float(h.get("review_s") or 0.0) for h in humans),
        "human_review_s_by_gate": {g: sum(float(h["review_s"]) for h in humans
                                          if h["gate"] == g)
                                   for g in HUMAN_GATES},
        "n_human_gates_by_decision": {d: sum(1 for h in humans if h["decision"] == d)
                                      for d in sorted({h["decision"] for h in humans})},
    }
