"""Ch12 A/B harness -- the shared core.

ONE module holds every piece of logic that more than one script needs: the CLI
argv templates, the transcript parsers, the mechanical checks, and the run-record
schema. The scripts around it (`12_build_arm.py`, `12_ab_harness.py`,
`12_ab_score.py`, `12_ab_stats.py`) are thin.

That layout is not tidiness. This book's most expensive recurring defect is two
DRY copies of one evaluator drifting apart -- a benchmark scoring a warm mask at
P99 while the figure beside it scored everything at P95, and the pair disagreeing
in print. Here the risk is sharper still, because a scoring function that differs
between the two arms does not produce a wrong number, it produces a wrong WINNER.
So: exactly one `score_response`, called by the scorer, by the tests, and by
anything that ever re-scores the committed transcripts.

Nothing in this file makes a network call except `run_cli`. Everything else runs
against files on disk, which is what lets the test suite score real transcripts
with no model access and no credentials.

MODEL ARMS AND FLAGS ARE PINNED BY MAESTRO RULING CH12-R2 (2026-08-22). Do not
edit a flag here without re-running the whole matrix: the arms are only
comparable within one flag set.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent            # book/code/ch12
BOOK = HERE.parents[1]                            # book/
REPO = HERE.parents[2]                            # repo root
TASKS_DIR = HERE / "tasks"
ARMS_DIR = HERE / "arms"
RUNS_DIR = HERE / "runs"

# --------------------------------------------------------------------------
# CLI locations. Absolute, because the harness must work from a non-login shell
# (the Kimi CLI is not on PATH there) and because a harness that depends on the
# operator's shell profile is not a harness.
# --------------------------------------------------------------------------
CLAUDE_BIN = os.environ.get("NVMT_CLAUDE_BIN") or str(Path.home() / ".local/bin/claude")
KIMI_BIN = os.environ.get("NVMT_KIMI_BIN") or str(Path.home() / ".kimi-code/bin/kimi")

# Model identifiers. The FULL Claude id is pinned deliberately: `--model opus`
# resolves to claude-opus-5, so a book that says "we used Opus 4.8" and passes the
# alias would be printing a false statement (RECON 1.1, ruling CH12-R2).
CLAUDE_MODEL = "claude-opus-4-8"
KIMI_MODEL = "kimi-code/k3"        # the CLI's alias for the model the user calls "kimi-k3"
KIMI_MODEL_PUBLIC = "kimi-k3"      # the name in the chapter and in the user's ruling

CLAUDE_TIMEOUT_S = 300
KIMI_TIMEOUT_S = 600               # RECON 4.2 measured a 69 s call against two of ~7 s

MODELS = ("claude", "kimi")
# THREE ARMS (MAESTRO RULING CH12-R4). `placebo` is the LENGTH-MATCHED control: an
# artifact of the same byte count and the same file shape as the specialization
# artifact whose subject is an unrelated engineering field. Without it the design
# confounds length with content and cannot separate "these conventions helped"
# from "a long system prompt helped". `placebo` is LAST so that every loop over
# ARMS keeps the order the first two arms were published under.
ARMS = ("generic", "specialized", "placebo")


def arm_context_path(arm: str) -> Path | None:
    """The ONE thing that differs between the arms, resolved in ONE place.

    The harness injects it, the tests assert on it and the scorer reports it, so a
    second copy of this mapping would eventually let a transcript be labelled with
    an arm it was not run under -- which is not a wrong number, it is a wrong
    winner.
    """
    if arm == "generic":
        return None
    if arm == "specialized":
        return ARMS_DIR / "specialized" / "AGENTS.md"
    if arm == "placebo":
        return ARMS_DIR / "placebo" / "AGENTS.md"
    raise ValueError(f"unknown arm {arm!r}")


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                           capture_output=True, text=True, cwd=str(REPO), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                          # pragma: no cover
        return "unknown"


def cli_version(binary: str) -> str:
    try:
        r = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30)
        return (r.stdout or r.stderr).strip().splitlines()[0]
    except Exception:                                          # pragma: no cover
        return "unavailable"


# ==========================================================================
# Tasks
# ==========================================================================
CHECK_KINDS = {
    "macros_required", "macros_forbidden", "regex_required", "regex_forbidden",
    "numeric", "latex_compiles",
}
TASK_KINDS = {
    "in_domain",     # a question this book's own chapters answer
    "transfer",      # a clean-room probe: the answer is outside this repository
    # A REAL FAILURE FROM THIS BOOK'S OWN WORK, handed over as the packet an
    # engineer would actually be looking at (MAESTRO RULING CH12-R5). It is a
    # different KIND rather than another `in_domain` row because it is scored on a
    # different thing: not "is the recalled fact right" but "given a log excerpt
    # and a set of cache keys, is the DIAGNOSIS right, is a fix of the right class
    # proposed, and is a validation of that fix proposed". Its prompt is therefore
    # thousands of bytes rather than a paragraph, and the cache publishes that byte
    # count (`headline__case__prompt_bytes`) because prompt length is the one thing
    # about this row that is not like the other nine.
    "book_failure",
}

# LONG-PROMPT HEADROOM, MEASURED RATHER THAN ASSUMED. A `book_failure` prompt is a
# packet, not a question, so before spending anything on the matrix both CLIs were
# probed with a synthetic packet carrying a needle at 90 % depth: both returned it
# verbatim at 18,300 bytes AND at 60,339 bytes, rc=0, JSON output intact. The OS
# limit on this machine (`getconf ARG_MAX`) is 1,048,576, and the prompt travels on
# argv, so the OS is not the binding constraint at these sizes. This constant is the
# largest size VERIFIED END TO END; `assert_prompt_fits` warns past it rather than
# refusing, because the true limit is a model context window and not a hard edge.
PROMPT_BYTES_VERIFIED_MAX = 60_339
PROMPT_BYTES_OS_ARG_MAX = 1_048_576
HOLDOUT_LEVELS = {
    # Where the answer lives relative to what the specialized arm was handed. This
    # is the Ch11 "state the holdout LEVEL" rule applied to an agent A/B, and it is
    # the difference between measuring knowledge transfer and measuring copy-paste.
    "in-artifact-verbatim",   # the artifact literally contains the answer
    "in-artifact-derivable",  # the artifact contains the rule; the answer needs a step
    "repo-not-in-artifact",   # answer is in this repo but NOT in the injected bytes
    "outside-repo",           # answer is in neither; a pure transfer probe
}


@dataclass
class Task:
    id: str
    kind: str                      # "in_domain" | "transfer"
    holdout_level: str
    prompt: str
    gold: str
    mechanical: list
    version: int = 1               # bumped when the PROMPT changes; forces a re-run
    rubric_note: str = ""
    observations: list = field(default_factory=list)
    caveat: str = ""
    home: str = ""                 # the book section that owns the reference answer
    owner: str = ""                # the agent who signed the reference answer off


def load_tasks(path: Path | str | None = None) -> list[Task]:
    """Load and VALIDATE the task file. Validation is not decoration: a task with a
    typo'd check kind would score silently as zero checks, i.e. as an automatic
    pass, and the arm that benefits is whichever one was going to fail it."""
    import yaml
    path = Path(path) if path else TASKS_DIR / "12_tasks.yaml"
    raw = yaml.safe_load(Path(path).read_text())
    tasks, seen = [], set()
    for i, d in enumerate(raw):
        missing = {"id", "kind", "holdout_level", "prompt", "gold", "mechanical"} - set(d)
        if missing:
            raise ValueError(f"task #{i} is missing {sorted(missing)}")
        if d["id"] in seen:
            raise ValueError(f"duplicate task id {d['id']!r}")
        seen.add(d["id"])
        # A HYPHEN IS ACCEPTED AND NORMALISED, ON PURPOSE. The task kinds are
        # written by one agent and validated by another, and `book-failure` versus
        # `book_failure` is the kind of one-character disagreement that stops a
        # matrix AFTER the first calls have been paid for. The canonical spelling
        # is the underscore, and the normalisation happens once, here, so nothing
        # downstream has to know about the other one.
        d["kind"] = str(d["kind"]).replace("-", "_")
        if d["kind"] not in TASK_KINDS:
            raise ValueError(f"{d['id']}: kind must be one of {sorted(TASK_KINDS)}, "
                             f"not {d['kind']!r}")
        if d["holdout_level"] not in HOLDOUT_LEVELS:
            raise ValueError(f"{d['id']}: holdout_level {d['holdout_level']!r} not in "
                             f"{sorted(HOLDOUT_LEVELS)}")
        if not d["mechanical"]:
            raise ValueError(f"{d['id']}: no mechanical check. A task scored only by a "
                             "rubric is an anecdote (CH12-R2: mechanical checks are PRIMARY).")
        # CHECK NAMES MUST BE UNIQUE WITHIN A TASK, because a per-check rate is
        # published under its name. Two checks called the same thing would
        # silently publish one rate for two different questions, and the arm it
        # flattered would be whichever one the second check happened to favour.
        seen_names = set()
        for c in d["mechanical"]:
            if c.get("kind") not in CHECK_KINDS:
                raise ValueError(f"{d['id']}: unknown check kind {c.get('kind')!r}")
            nm = c.get("name")
            if nm is not None:
                if not re.fullmatch(r"[a-z0-9_]+", str(nm)):
                    raise ValueError(f"{d['id']}: check name {nm!r} must be "
                                     "lowercase letters, digits and underscores -- "
                                     "it becomes part of a published cache key")
                if nm in seen_names:
                    raise ValueError(f"{d['id']}: duplicate check name {nm!r}. A "
                                     "per-check rate is published under its name, so "
                                     "two checks may not share one.")
                seen_names.add(nm)
        tasks.append(Task(**{k: v for k, v in d.items() if k in Task.__dataclass_fields__}))
    return tasks


# ==========================================================================
# CLI drivers
# ==========================================================================
def claude_argv(prompt: str, context_file: Path | None) -> list[str]:
    """Claude Code, one prompt, one turn, no tools, no local configuration.

    `--safe-mode --setting-sources ""` is MANDATORY and it is a CORRECTNESS flag
    before it is a cost one. Without it the CLI loads the operator's own plugins,
    skills, hooks, MCP servers and custom agents: 24 066 system-prompt tokens of
    one developer's machine, billed on every call and injected into BOTH arms. An
    A/B whose arms each carry 24 k tokens of somebody's personal configuration is
    not measuring what this chapter claims (RECON 2.2).

    `--tools ""` disables every built-in tool, so the Claude arm is structurally
    prevented from tool use rather than merely asked. The Kimi CLI has no
    counterpart; see `kimi_argv`.
    """
    argv = [
        CLAUDE_BIN, "-p", prompt,
        "--model", CLAUDE_MODEL,
        "--effort", "high",          # pinned to match Kimi K3's default effort (CH12-R2 Q5)
        "--tools", "",
        "--safe-mode",
        "--setting-sources", "",
        "--disable-slash-commands",
        "--output-format", "json",
        "--no-session-persistence",
        "--max-turns", "1",
    ]
    if context_file is not None:
        # Explicit injection rather than cwd auto-discovery: the arms then differ by
        # exactly one flag over an identical baseline, and the injected bytes are a
        # committed file the chapter can print. Auto-discovery leaves the reader
        # unable to tell what was loaded.
        argv += ["--append-system-prompt-file", str(context_file)]
    return argv


def kimi_argv(prompt: str, context_file: Path | None) -> list[str]:
    """Kimi CLI, one prompt, streamed JSONL.

    `--output-format stream-json` is essential rather than cosmetic: plain text
    mode interleaves the model's reasoning with its answer as bullet lines and
    appends a resume hint, so a text-mode harness would score the thinking trace
    as part of the answer.

    THE ASYMMETRY, STATED HERE BECAUSE IT IS THE HARNESS'S BIGGEST LIMITATION:
    this CLI has no flag that disables tools. The Claude arm is structurally
    prevented from using them; the Kimi arm is instructed not to and then VERIFIED
    from its own transcript, per call, with the count published. See
    `count_tool_records`.
    """
    argv = [KIMI_BIN, "-p", prompt, "-m", KIMI_MODEL, "--output-format", "stream-json"]
    if context_file is not None:
        argv += ["--agent-file", str(context_file)]
    return argv


NO_TOOLS_INSTRUCTION = (
    "Answer from your own knowledge and the instructions you have been given. "
    "Do not use tools, do not read or write files, and do not run commands."
)


def build_prompt(task: Task) -> str:
    """The bytes both arms receive. IDENTICAL for both arms and both models: the
    same-diet rule is what makes the comparison mean anything, so the prompt is
    built once, here, and neither arm may amend it."""
    prompt = f"{task.prompt.rstrip()}\n\n{NO_TOOLS_INSTRUCTION}\n"
    warn_if_prompt_is_long(prompt, getattr(task, "id", "?"))
    return prompt


def warn_if_prompt_is_long(prompt: str, task_id: str = "?") -> int:
    """Return the prompt's byte count, and WARN (never refuse) past the size that
    was verified end to end.

    A `book_failure` task's prompt is a packet of hundreds of lines, which is two
    orders of magnitude longer than every other task's. This does not refuse,
    because the real limit is a model's context window rather than a hard edge and
    a refusal would be this harness inventing one; but a prompt that has grown past
    what was actually probed should say so BEFORE the matrix is paid for, not after
    a truncated answer is scored as a wrong one.
    """
    n = len(prompt.encode("utf-8"))
    if n > PROMPT_BYTES_VERIFIED_MAX:
        print(f"   NOTE: task {task_id} prompt is {n:,} bytes, past the "
              f"{PROMPT_BYTES_VERIFIED_MAX:,} verified end to end on both CLIs "
              f"(OS argv limit here is {PROMPT_BYTES_OS_ARG_MAX:,}). Not refusing; "
              f"check the first answer of the cell for truncation.", file=sys.stderr)
    return n


def run_cli(model: str, prompt: str, context_file: Path | None) -> dict:
    """Invoke one CLI once and return a RAW record. No parsing of the answer here
    beyond what the record needs; parsing is a separate pass over disk, so a
    scoring bug never costs a re-run (and a mid-run death costs one call)."""
    if model == "claude":
        argv, timeout, binary = claude_argv(prompt, context_file), CLAUDE_TIMEOUT_S, CLAUDE_BIN
    elif model == "kimi":
        argv, timeout, binary = kimi_argv(prompt, context_file), KIMI_TIMEOUT_S, KIMI_BIN
    else:                                                      # pragma: no cover
        raise ValueError(model)
    if not Path(binary).exists():
        raise FileNotFoundError(
            f"{model} CLI not found at {binary}. Set NVMT_CLAUDE_BIN / NVMT_KIMI_BIN.")

    # The execution cwd lives OUTSIDE the repo. Claude Code walks UP the directory
    # tree looking for CLAUDE.md, and from any directory inside this book it finds
    # the book's own project instructions -- measured, RECON 2.3b. That would load
    # the manuscript's rules into the GENERIC arm: a defect in the arm that is
    # expected to lose, which is the arm nobody audits, and one that changes which
    # side wins. The isolation flags already prevent it; running outside the tree
    # means two independent things would have to fail together.
    cwd = tempfile.mkdtemp(prefix="nvmt-ab-")
    t0 = time.perf_counter()
    timed_out = False
    try:
        with open(os.devnull, "rb") as devnull:
            # `< /dev/null` is MANDATORY: without it `claude -p` blocks three
            # seconds waiting on stdin and prints a warning. On a ~1.7 s API call
            # that is 64 % of the measured latency being an artifact of the
            # harness, and if stderr were merged into stdout the warning would
            # corrupt the JSON. stderr therefore stays on its own stream.
            proc = subprocess.run(argv, stdin=devnull, capture_output=True,
                                  text=True, timeout=timeout, cwd=cwd)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc, out, err = -1, (exc.stdout or ""), (exc.stderr or "") + f"\nTIMEOUT after {timeout}s"
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
    finally:
        wall_s = time.perf_counter() - t0
        # A leftover cwd would be evidence the CLI wrote into it; check, then clean.
        leftovers = sorted(p.name for p in Path(cwd).iterdir())
        shutil.rmtree(cwd, ignore_errors=True)

    return {
        "argv": argv,
        "returncode": rc,
        "timed_out": timed_out,
        "wall_s": wall_s,
        "stdout": out,
        "stderr": err,
        "cwd_leftovers": leftovers,
    }


# ==========================================================================
# Transcript parsing
# ==========================================================================
def parse_claude(stdout: str) -> dict:
    """Pull the answer and the accounting out of one `--output-format json` object.

    COST HAS TWO BASES AND THEY DIFFER BY A FACTOR OF TWO ON A SHORT CALL.
    `total_cost_usd` is the whole invocation, and the CLI bills an auxiliary
    Haiku call of its own alongside the model under test (measured: $0.000954 of
    a $0.001976 total on a five-token answer -- 48 %). The number that belongs
    beside a claim about the model is `modelUsage[CLAUDE_MODEL].costUSD`. Both are
    published, under names that say which is which, because a cost figure whose
    basis is unstated is a cost figure nobody can check.
    """
    d = json.loads(stdout)
    mu = d.get("modelUsage", {}) or {}
    under_test = mu.get(CLAUDE_MODEL, {})
    usage = d.get("usage", {}) or {}
    return {
        "answer": d.get("result", "") or "",
        "served_model": under_test.get("canonicalModel", ""),
        "cost_usd_model_under_test": float(under_test.get("costUSD", 0.0) or 0.0),
        "cost_usd_invocation_total": float(d.get("total_cost_usd", 0.0) or 0.0),
        "aux_models_billed": sorted(k for k in mu if k != CLAUDE_MODEL),
        "input_tokens": int(under_test.get("inputTokens", 0) or 0),
        "output_tokens": int(under_test.get("outputTokens", 0) or 0),
        "cache_read_tokens": int(under_test.get("cacheReadInputTokens", 0) or 0),
        "cache_creation_tokens": int(under_test.get("cacheCreationInputTokens", 0) or 0),
        "thinking_tokens": int((usage.get("output_tokens_details") or {})
                               .get("thinking_tokens", 0) or 0),
        "duration_api_ms": float(d.get("duration_api_ms", 0.0) or 0.0),
        "stop_reason": d.get("stop_reason", ""),
        "num_turns": int(d.get("num_turns", 0) or 0),
        "permission_denials": d.get("permission_denials", []),
        "is_error": bool(d.get("is_error", False)),
        "tool_records": 0,       # structurally impossible under `--tools ""`
        "records": [],
    }


def parse_kimi(stdout: str) -> dict:
    """Join every `role == "assistant"` record. The Kimi CLI publishes NO token
    count, NO cost, NO model echo and NO timing, so this arm has latency and
    nothing else. That is a real limit on what the chapter may print: there is no
    Claude-vs-Kimi cost comparison anywhere in this work, because only one side
    has a denominator."""
    records, answer = [], []
    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        records.append(rec)
        if rec.get("role") == "assistant":
            c = rec.get("content")
            if isinstance(c, str):
                answer.append(c)
    return {
        "answer": "\n".join(answer),
        "requested_model": KIMI_MODEL,      # requested, NOT served: no echo exists
        "served_model": "",
        "cost_usd_model_under_test": float("nan"),
        "cost_usd_invocation_total": float("nan"),
        "aux_models_billed": [],
        "input_tokens": 0, "output_tokens": 0,
        "cache_read_tokens": 0, "cache_creation_tokens": 0, "thinking_tokens": 0,
        "duration_api_ms": float("nan"),
        "stop_reason": "",
        "num_turns": 1,
        "permission_denials": [],
        "is_error": False,
        "tool_records": count_tool_records(records),
        "records": records,
    }


def count_tool_records(records: list) -> int:
    """How many records in a Kimi transcript look like tool activity.

    This is the verified half of an asymmetric tool policy. Claude cannot use
    tools; Kimi is asked not to and then audited. The audit is deliberately WIDE
    (any record whose role or type mentions a tool, or any assistant record
    carrying a tool_calls field) because a check that under-counts here would
    quietly excuse the exact confound it exists to catch."""
    n = 0
    for rec in records:
        role = str(rec.get("role", "")).lower()
        rtype = str(rec.get("type", "")).lower()
        if "tool" in role or "tool" in rtype or "function" in rtype:
            n += 1
        elif rec.get("tool_calls") or rec.get("tool_call") or rec.get("tool_use"):
            n += 1
    return n


def parse(model: str, stdout: str) -> dict:
    return parse_claude(stdout) if model == "claude" else parse_kimi(stdout)


# ==========================================================================
# Mechanical checks -- the PRIMARY score (CH12-R2)
# ==========================================================================
# Every check is reproducible by a reader with no model access, which is the
# whole reason the chapter's claim is checkable rather than anecdotal.

_FENCE_RE = re.compile(r"```(?:[a-zA-Z]*)\n(.*?)```", re.DOTALL)
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def strip_fences(text: str) -> str:
    """Return the fenced code if the answer is a code block, else the answer. Both
    arms are scored through this same function, so a formatting habit cannot
    advantage one of them."""
    blocks = _FENCE_RE.findall(text or "")
    return "\n".join(blocks) if blocks else (text or "")


def count_macros(text: str, macros) -> dict:
    """Count LaTeX control sequences. `\\T` must not match inside `\\Tmat`, so the
    boundary is 'not followed by a letter' -- the naive substring count made
    `\\est` match `\\estimate` and would have credited an arm for a macro it never
    used."""
    out = {}
    for m in macros:
        name = m.lstrip("\\")
        out[m] = len(re.findall(r"\\" + re.escape(name) + r"(?![A-Za-z])", text or ""))
    return out


def _latex_compiles(body: str, mode: str = "notation") -> tuple[bool, str]:
    """Render the answer against the book's real LaTeX. A response that uses a macro
    this book does not define fails here, which is the point: 'looks like our
    notation' and 'compiles in our book' are different claims.

    TWO MODES, because two different claims are being checked and one document
    cannot make both.

    `notation` (default) wraps the answer in an `article` with amsmath/bm and
    `book/notation.tex`. It is the right document for a MATH answer: it asks
    whether the symbols exist, and nothing else. It is also the mode the first six
    tasks were scored under, and it stays the default for exactly that reason --
    changing the default would silently re-score 120 committed transcripts.

    `book` loads the real `book/preamble.tex` under the real `book` document class,
    with `book/` as the working directory so the preamble's own relative inputs
    (`figures/tikzstyle.tex`) resolve. It is the only mode that can compile a
    callout environment, because `fieldnote` and its siblings are defined in the
    preamble and nowhere else. An `article` cannot host it: the preamble needs a
    `chapter` counter, which is a book-class thing.
    """
    if shutil.which("pdflatex") is None:                       # pragma: no cover
        return False, "pdflatex not available"
    if mode == "book":
        preamble = BOOK / "preamble.tex"
        doc = ("\\documentclass[11pt]{book}\n"
               f"\\input{{{preamble}}}\n"
               "\\begin{document}\n" + body + "\n\\end{document}\n")
        cwd = str(BOOK)
    else:
        notation = BOOK / "notation.tex"
        doc = ("\\documentclass{article}\n"
               "\\usepackage{amsmath,amssymb,bm}\n"
               f"\\input{{{notation}}}\n"
               "\\begin{document}\n" + body + "\n\\end{document}\n")
        cwd = None
    with tempfile.TemporaryDirectory(prefix="nvmt-ab-tex-") as td:
        src = Path(td) / "a.tex"
        src.write_text(doc)
        r = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error",
             "-output-directory", td, str(src)],
            capture_output=True, text=True, timeout=180, cwd=cwd)
        if r.returncode == 0:
            return True, f"compiled ({mode})"
        tail = [ln for ln in (r.stdout or "").splitlines() if ln.startswith("!")]
        return False, f"[{mode}] " + ("; ".join(tail[:3]) or "pdflatex failed")


def run_check(check: dict, answer: str) -> dict:
    """Evaluate ONE named check. Returns {name, kind, passed, detail, ...}.

    NAME AND KIND ARE DIFFERENT FIELDS AND THEY USED TO BE THE SAME ONE. Every
    check was named by its KIND, so a task with three `regex_required` checks
    published three rows called `regex_required` and no consumer could tell which
    question each one asked. A task whose whole point is a decomposition -- did it
    NAME the diagnosis, did it propose a fix of the right CLASS, did it propose a
    VALIDATION -- cannot be read that way, so a check may now carry `name:` and the
    per-check rate is published under it. The default is unchanged (the kind), so
    every already-scored transcript scores exactly as before.
    """
    kind = check["kind"]
    name = check.get("name") or kind
    body = strip_fences(answer)

    if kind == "macros_required":
        wanted = check["any_of"]
        counts = count_macros(body, wanted)
        used = sorted(k for k, v in counts.items() if v > 0)
        need = int(check.get("min_distinct", len(wanted)))
        return {"name": name, "kind": kind, "passed": len(used) >= need,
                "detail": f"{len(used)}/{len(wanted)} distinct book macros used "
                          f"(need >= {need}): {used}",
                "counts": counts, "n_used": len(used), "n_wanted": len(wanted)}

    if kind == "macros_forbidden":
        counts = count_macros(body, check["patterns"])
        total = sum(counts.values())
        return {"name": name, "kind": kind, "passed": total == 0,
                "detail": f"{total} hand-rolled notation token(s): "
                          f"{ {k: v for k, v in counts.items() if v} }",
                "counts": counts, "n_hand_rolled": total}

    if kind in ("regex_required", "regex_forbidden"):
        # TWO WAYS TO SPELL A REQUIREMENT, because two different things get
        # required. `patterns` means EVERY pattern (or `min_hits` of them): a
        # conjunction of independent claims the answer must all make. `any_of`
        # means AT LEAST ONE: one semantic fact with several defensible surface
        # forms, e.g. "the Down entry is negative" written as a matrix row or as a
        # sign on the innovation. Collapsing the two would either fail a correct
        # answer for choosing the other spelling, or pass an answer that made one
        # of three required claims.
        flags = 0 if check.get("case_sensitive") else re.IGNORECASE
        any_of = check.get("any_of")
        pats = any_of if any_of is not None else check["patterns"]
        hits = {p: bool(re.search(p, answer or "", flags)) for p in pats}
        n_hit = sum(hits.values())
        if kind == "regex_required":
            need = 1 if any_of is not None else int(check.get("min_hits", len(hits)))
            ok = n_hit >= need
            det = (f"{n_hit}/{len(hits)} "
                   f"{'alternative' if any_of is not None else 'required'} pattern(s) "
                   f"present (need >= {need})")
        else:
            ok = n_hit == 0
            det = f"{n_hit} forbidden pattern(s) present: " \
                  f"{sorted(p for p, v in hits.items() if v)}"
        return {"name": name, "kind": kind, "passed": ok, "detail": det, "hits": hits,
                "mode": "any_of" if any_of is not None else "all"}

    if kind == "numeric":
        # Value AND unit. On this book's unit-family tasks the unit string IS the
        # question: deg/sqrt(h) against deg/s/sqrt(Hz) is the whole distinction, and
        # a checker that scored only the digits would score both arms identical.
        nums = [float(x) for x in _NUM_RE.findall(answer or "")]
        expect = float(check["expect"])
        tol = float(check.get("tol", 0.0))
        rtol = float(check.get("rtol", 0.0))
        window = max(tol, rtol * abs(expect))
        value_ok = any(abs(n - expect) <= window for n in nums)
        unit_ok = True
        unit_detail = ""
        if check.get("unit_regex"):
            unit_ok = bool(re.search(check["unit_regex"], answer or "", re.IGNORECASE))
            unit_detail = f"; unit pattern {'found' if unit_ok else 'MISSING'}"
        return {"name": name, "kind": kind, "passed": bool(value_ok and unit_ok),
                "detail": f"expect {expect} +/- {window} -> "
                          f"{'found' if value_ok else 'NOT found'} among {nums[:12]}"
                          + unit_detail,
                "value_ok": bool(value_ok), "unit_ok": bool(unit_ok)}

    if kind == "latex_compiles":
        ok, detail = _latex_compiles(body, check.get("preamble", "notation"))
        return {"name": name, "kind": kind, "passed": ok, "detail": detail}

    raise ValueError(f"unknown check kind {kind!r}")           # pragma: no cover


def run_observations(task: Task, answer: str) -> dict:
    """NON-SCORING flags recorded per response.

    An observation is a behaviour worth counting that must NOT move a score. The
    first one is Neo's: on `baro-update-transfer` a response may state the
    assumption it is making ("assuming ENU / z-up") instead of silently inverting
    the convention. That response is still WRONG for this project and the
    mechanical check still fails it -- the measurement row is the wrong sign, and a
    hedge does not make a filter work. But the hedge is a different failure from
    the silent inversion, the rubric may credit it, and the prose should be able to
    report how often it happened. Folding it into the score would have quietly
    turned "was careful" into "was right".
    """
    out = {}
    for obs in task.observations or []:
        flags = 0 if obs.get("case_sensitive") else re.IGNORECASE
        out[obs["name"]] = any(re.search(p, answer or "", flags) for p in obs["patterns"])
    return out


def score_response(task: Task, answer: str) -> dict:
    """THE canonical mechanical scorer. One function, called by the scorer, the
    stats pass and the tests. If a second copy of this logic ever appears, the two
    will disagree about which arm won -- that is the failure this file exists to
    prevent."""
    results = [dict(run_check(c, answer), index=i, spec=c)
               for i, c in enumerate(task.mechanical)]
    n_pass = sum(1 for r in results if r["passed"])
    return {
        "task_id": task.id,
        "checks": results,
        "observations": run_observations(task, answer),
        "n_checks": len(results),
        "n_pass": n_pass,
        "score": n_pass / len(results) if results else 0.0,
        # PASS is all-or-nothing on purpose: `pass^k` is a statement about a task
        # being SOLVED, and a partial credit that lets a wrong answer through is
        # the metric doing the arm a favour.
        "passed": n_pass == len(results) and len(results) > 0,
    }


# ==========================================================================
# Run records
# ==========================================================================
# ==========================================================================
# Placebo-domain bleed: a NON-SCORING observation with a control
# ==========================================================================
# The placebo arm's flat pass rate could mean either of two things -- the model
# ignored the artifact, or it read the artifact and following it bought nothing.
# Those are opposite readings of the same number, and this counter separates
# them: how often does a response reach for the PLACEBO's vocabulary? The two
# other arms are the control, and a control is what makes the count mean
# anything.
#
# THE PATTERN WAS NARROWED AFTER FIRST MEASURING, AND THAT IS RECORDED RATHER
# THAN QUIETLY DONE. A first version matched the bare word "aggregate" and
# scored nine control-arm responses, EVERY ONE of them the verb in "percentiles
# do not aggregate" -- a vocabulary regex manufacturing a result, the exact
# defect a peer review caught in this task set once already. Only the noun
# senses (`coarse aggregate`, `CAGG`) remain. The change is safe to make after
# seeing the data for one reason and it is worth saying which: this counter
# scores NOTHING. It cannot move a pass rate, a p value or a verdict.
PLACEBO_DOMAIN_PATTERN = (
    r"(\bconcrete\b|\bformwork\b|coarse aggregate|fine aggregate|\bCAGG\b|"
    r"\bFINEAGG\b|\bslump\b|\brebar\b|\bcementitious\b|\bw/cm\b|\bSSD\b|"
    r"\bFORMPRESS\b|\bHONEYCOMB\b|\bNG-\d\d\b|\bLIFT\b|\bbatch ticket\b|"
    r"\bBATCHTICKET\b|\bMPa\b|\bNCR\b|\bITP\b|\bRFI\b|\bcuring\b|"
    r"\bplacement plan\b|\bpour\b|\bHOLD POINT\b|\bFIELD NOTE\b|"
    r"\bsite engineer\b)"
)
_PLACEBO_DOMAIN_RE = re.compile(PLACEBO_DOMAIN_PATTERN)


def placebo_domain_terms(answer: str) -> list[str]:
    """The DISTINCT placebo-domain terms one response reached for, in sorted
    order. Returns the terms and not a boolean, because a key that enumerates a
    population is worth more than a key that only counts it."""
    return sorted({m.group(0) for m in _PLACEBO_DOMAIN_RE.finditer(answer or "")})


def run_key(task_id: str, arm: str, model: str, repeat: int) -> str:
    return f"{task_id}__{arm}__{model}__r{repeat}"


def run_path(task_id: str, arm: str, model: str, repeat: int, runs_dir: Path = None) -> Path:
    return (runs_dir or RUNS_DIR) / f"{run_key(task_id, arm, model, repeat)}.json"


def write_record(rec: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=2, ensure_ascii=False))


def load_records(runs_dir: Path = None) -> list[dict]:
    d = runs_dir or RUNS_DIR
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))
            if not p.name.startswith("_")]


def assert_no_credential(argv: list[str]) -> None:
    """The transcripts are committed to a repo that will be PUBLIC, and argv is
    recorded verbatim in every one of them. Auth on both CLIs is OAuth/keychain
    and no key is ever passed, but 'no key is passed' is a claim, so it is checked
    at the point where a key would have to appear rather than asserted in a
    comment."""
    joined = " ".join(argv)
    bad = [p for p in (r"sk-[A-Za-z0-9_\-]{16,}", r"(?i)api[-_]?key\s*[=:]\s*\S+",
                       r"(?i)bearer\s+[A-Za-z0-9._\-]{16,}", r"(?i)ANTHROPIC_API_KEY",
                       r"(?i)MOONSHOT_API_KEY")
           if re.search(p, joined)]
    if bad:
        raise RuntimeError(f"credential-shaped text in argv (patterns {bad}); refusing to "
                           "write a transcript that would be committed")
