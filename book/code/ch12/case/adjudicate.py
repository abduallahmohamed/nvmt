#!/usr/bin/env python3
"""Regenerate `case/adjudication.md` from the 30 committed task-10 transcripts.

WHY THIS FILE EXISTS. The first version of `adjudication.md` was produced by an
ad-hoc script that was never committed, and its own header said so. That is the
defect this chapter keeps finding in other people's work: a finding that lives only
in a document, with no way to re-derive it. ml-ai-expert counted three instances on
this chapter of a claim that did not survive contact with the record it named.

So: the graders are read, the numbers are computed, and `--check` fails if the
committed document does not match a fresh run.

    python3 book/code/ch12/case/adjudicate.py           # rewrite the document
    python3 book/code/ch12/case/adjudicate.py --check   # verify it is current

TWO GRADERS, EACH NAMED (MAESTRO RULING CH12-R7a, 2026-08-24). Every transcript is
scored twice: once by the FROZEN v4 grader in `tasks/superseded_grader_v4.yaml`,
which is what `12_ab.npz`'s `case__shipped__*` keys were produced with, and once by
the LIVE grader in `tasks/12_tasks.yaml` at HEAD, which is what its `case__*` keys
publish. The previous version read the LIVE grader for BOTH columns and predicted
the rescore from the staged proposal; the moment coder-expert synced the widening
the two columns printed identical values under a label that said they differed --
a column LABEL that outlived its condition. Columns that name their grader cannot
converge by accident.

AND THE AGREEMENT WITH THE CACHE IS MEASURED, NOT ASSERTED: if `12_ab.npz` is in the
checkout, both columns are compared against its published pass counts and the result
is printed in the document.
"""
from __future__ import annotations

import dataclasses
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent          # book/code/ch12/case
CH12 = HERE.parent
CODE = CH12.parent
for p in (str(CODE), str(CH12)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ab_core as ab                                                  # noqa: E402

RUNS = CH12 / "runs"
TASKS = CH12 / "tasks" / "12_tasks.yaml"                # the LIVE grader, at HEAD
FROZEN = CH12 / "tasks" / "superseded_grader_v4.yaml"   # the grader v4 shipped with
STAGED = HERE / "task_wrong_start.yaml"                 # the proposal, now shipped
CACHE = CODE.parent / "figures" / "data" / "12_ab.npz"
DOC = HERE / "adjudication.md"
TASK_ID = "wrong-start-diagnosis"

# ---------------------------------------------------------------------------
# NEITHER GRADER IS RETYPED HERE.
#
# The first version of this file hard-coded my own widened patterns, which was the
# same drift it was written to prevent: coder-expert improved them and my prediction
# would have been against a grader nobody was going to run. The second version read
# the staged proposal, which was right until it shipped -- at which point the
# "shipped" column was reading the widened grader and the table converged.
#
# So: the SHIPPED column is `ab.score_response` called with the frozen v4 check list,
# exactly as `12_ab_stats.py` produces `case__shipped__*` (one evaluator, two graders;
# a second scoring implementation is the one defect `ab_core` exists to prevent), and
# the RESCORED column is `ab.score_response` on the live task, which carries six
# scored checks with `wrong_fix_class_absent` demoted to an observation.
# ---------------------------------------------------------------------------

# The v4-only failures I judge to be grader artifacts rather than answer defects.
# This is a JUDGEMENT and is written by hand; `render` asserts it equals the computed
# set difference (shipped minus rescored) in every row, so it cannot drift into
# describing rows the graders no longer disagree about.
ARTIFACT_NOTE = {
    ("claude", "specialized", 1): "fix_class_named",
    ("claude", "specialized", 5): "fix_class_named",
    ("kimi", "specialized", 4): "fix_class_named",
    ("claude", "placebo", 1): "validation_proposed",
    ("kimi", "placebo", 1): "validation_proposed + wrong_fix_class_absent",
    ("kimi", "specialized", 3): "wrong_fix_class_absent",
}


def graders():
    """The live task, the frozen-v4 shadow of it, and the frozen file's provenance."""
    live = next(t for t in ab.load_tasks(TASKS) if t.id == TASK_ID)
    frozen = yaml.safe_load(FROZEN.read_text())
    if frozen["task_id"] != TASK_ID:                            # pragma: no cover
        raise SystemExit(f"{FROZEN} freezes the grader for {frozen['task_id']!r}")
    shadow = dataclasses.replace(live, mechanical=frozen["mechanical"],
                                 observations=[])
    return live, shadow, frozen


def _failed(scored):
    return [c["spec"].get("name") or c["name"]
            for c in scored["checks"] if not c["passed"]]


def load() -> list[dict]:
    """Score every transcript under BOTH graders. The answer comes through the
    harness's own parser: Claude's stdout is a JSON envelope, and scoring it raw is
    how my first pass disagreed with the published cache."""
    live, shadow, _ = graders()
    rows = []
    for f in sorted(RUNS.glob(f"{TASK_ID}__*.json")):
        d = json.loads(f.read_text())
        ans = ab.parse(d["model"], d["stdout"])["answer"]
        rows.append({
            "model": d["model"], "arm": d["arm"], "rep": d["repeat"], "ans": ans,
            # QUOTE BY PATH AND PROMPT SHA, NEVER BY CELL KEY (coder-expert's rule,
            # banked after he quoted a v1 answer at me twice: the superseded run has
            # the SAME cell keys in a sibling directory, `load_records` stops the
            # scorer reading them and nothing stopped a human. A cell key does not
            # identify a transcript; a path and a prompt sha do.
            "path": str(f.relative_to(CODE)), "prompt_sha": d["prompt_sha256"][:8],
            "v4": _failed(ab.score_response(shadow, ans)),
            "live": _failed(ab.score_response(live, ans)),
        })
    if len(rows) != 30:
        raise SystemExit(f"expected 30 transcripts, found {len(rows)} -- "
                         "superseded runs must stay out of the non-recursive glob")
    return rows


def block(ans: str, label: str) -> str:
    m = re.search(rf"^{label}:(.*?)(?=^[A-Z][A-Z ]+:|\Z)", ans, re.M | re.S)
    return " ".join(m.group(1).split()) if m else "<<MISSING>>"


def conj(rows, model, arm, key):
    sel = [r for r in rows if r["model"] == model and r["arm"] == arm]
    return sum(1 for r in sel if not r[key]), len(sel)


def cache_agreement(rows):
    """Compare both computed columns against the published cache. A document that
    claims to reproduce a number owes the comparison, not the claim."""
    if not CACHE.exists():                                      # pragma: no cover
        return None
    import numpy as np
    z = np.load(CACHE)
    out = {"shipped": [], "rescored": []}
    for m in ("claude", "kimi"):
        for a in ("generic", "placebo", "specialized"):
            for col, key, pre in (("shipped", "v4", f"headline__case__shipped__{m}__{a}__"),
                                  ("rescored", "live", f"headline__case__{m}__{a}__")):
                k = pre + "pass_count"
                if k not in z.files:                            # pragma: no cover
                    return None
                mine = conj(rows, m, a, key)[0]
                out[col].append((m, a, mine, int(np.asarray(z[k]))))
    return out


def residual(rows, model="claude"):
    """WHICH REPEATS CARRY THE ARM GAP -- the measurement CH12-R7a turns on, computed
    per repeat because a per-check total cannot express it (Fig's ruling: ask which
    source can REPRESENT the answer before asking which is right)."""
    out = {}
    for arm in ("generic", "placebo", "specialized"):
        sel = [r for r in rows if r["model"] == model and r["arm"] == arm]
        out[arm] = {
            "n": len(sel),
            "pass": sum(1 for r in sel if not r["live"]),
            "val": sorted(r["rep"] for r in sel if "validation_proposed" in r["live"]),
            "other": {r["rep"]: [c for c in r["live"] if c != "validation_proposed"]
                      for r in sel
                      if any(c != "validation_proposed" for c in r["live"])},
            # the conjunction with validation_proposed removed from it
            "pass_ex_val": sum(1 for r in sel
                               if not [c for c in r["live"]
                                       if c != "validation_proposed"]),
        }
    return out


def verb_asymmetry(rows) -> dict:
    """The measurement the whole artifact finding rests on, recomputed rather than
    quoted: does the briefed arm reach for the project's verbs more than the controls?"""
    bookv = re.compile(r"\b(seed|seeds|seeded|initiali[sz]e[ds]?|derive[sd]?)\b", re.I)
    macro = re.compile(r"\\Pcov|\\est|\\state|\\Rcov|\\Kgain")
    out = {}
    for arm in ("generic", "placebo", "specialized"):
        sel = [r for r in rows if r["arm"] == arm]
        out[arm] = (sum(1 for r in sel if bookv.search(block(r["ans"], "PROPOSED FIX"))),
                    sum(1 for r in sel if macro.search(r["ans"])), len(sel))
    return out


def render(rows) -> str:
    va = verb_asymmetry(rows)
    live, _, frozen = graders()
    sha = frozen["frozen_from_commit"][:7]
    staged_same = (ab.load_tasks(STAGED)[0].mechanical == live.mechanical)
    res = residual(rows, "claude")
    sp, pl = res["specialized"], res["placebo"]
    agree = cache_agreement(rows)

    # the artifact column is a judgement; it must describe the rows the two graders
    # actually disagree about, or it is prose about a vanished condition.
    for r in rows:
        diff = set(r["v4"]) - set(r["live"])
        note = ARTIFACT_NOTE.get((r["model"], r["arm"], r["rep"]), "")
        have = set(x.strip() for x in note.split("+") if x.strip())
        if diff != have:                                        # pragma: no cover
            raise SystemExit(
                f"ARTIFACT_NOTE is stale for {r['model']}/{r['arm']}/r{r['rep']}: "
                f"the graders differ on {sorted(diff)}, the note says {sorted(have)}")

    L = [
        "# Adjudication: task 10 `wrong-start-diagnosis`",
        "",
        "GENERATED FILE. Do not edit by hand; edit `book/code/ch12/case/adjudicate.py`",
        "and re-run it (`--check` verifies this file is current). Every table is computed",
        "from the 30 committed transcripts in `book/code/ch12/runs/`, not transcribed.",
        "A correction to anything below belongs in the generator: a note prepended to this",
        "file is deleted by the next run. Corrections on record are listed at the end.",
        "",
        "Domain judge: simulation-expert (Sable), who wrote the packet, the gold and the",
        "checks and is therefore adjudicating his own instrument. Stated here because it",
        "is the main reason to distrust this document.",
        "",
        "**EACH COLUMN NAMES THE GRADER IT RAN (CH12-R7a).** `shipped` is the FROZEN v4",
        f"grader, `book/code/ch12/tasks/superseded_grader_v4.yaml`, pinned to commit `{sha}`",
        "-- the grader `12_ab.npz`'s `case__shipped__*` keys were produced with. `rescored`",
        "is the LIVE grader, `book/code/ch12/tasks/12_tasks.yaml` at HEAD, six scored checks",
        "with `wrong_fix_class_absent` demoted to an observation -- what the cache's `case__*`",
        "keys publish. Both are run through `ab.score_response`, one evaluator with two check",
        "lists. An earlier version of this document read the LIVE grader for BOTH columns and",
        "predicted the rescore from the staged proposal; when that proposal shipped, the two",
        "columns printed identical values under a label that said they differed. The columns",
        "can no longer converge by accident: they agree only where the graders agree.",
        "",
        "The staged proposal in `case/task_wrong_start.yaml` and the live grader are",
        ("IDENTICAL on `mechanical`: the widening this document recommended has shipped."
         if staged_same else
         "NOT identical on `mechanical`: the widening recommended here has not fully"
         " shipped, so the rescored column is still ahead of the live grader."),
        "",
        "## VERDICT: **MIXED**, the headline is a GRADER ARTIFACT, and the residual is ONE REPEAT",
        "",
        "- **The reversal that makes this task quotable is an artifact.** `fix_class_named`",
        "  reads 10/10 generic against 7/10 specialized under v4, the only reversal in the",
        "  ten-task set. All three failures propose exactly the repair the validation cache",
        "  measures and are rejected on vocabulary the specialization artifact itself teaches.",
        "  Widened, the check reads 10/10 against 10/10 and the reversal disappears.",
        "- **The residual loss is real, small, and it is a SINGLE REPEAT** -- it does",
        "  NOT rest on `validation_proposed`, which is what this document said until",
        f"  CH12-R7a. Under the live grader claude specialized reads {sp['pass']}/{sp['n']}",
        f"  against placebo {pl['pass']}/{pl['n']} and generic {res['generic']['pass']}"
        f"/{res['generic']['n']}. `validation_proposed` cannot be what",
        f"  separates them: it fails {len(res['generic']['val'])} claude repeats in generic (r"
        f"{', r'.join(str(x) for x in res['generic']['val'])}), {len(pl['val'])} in placebo",
        f"  (r{', r'.join(str(x) for x in pl['val'])}) and {len(sp['val'])} in specialized (r"
        f"{', r'.join(str(x) for x in sp['val'])}) -- two each, to the same check,",
        "  though not the same indices -- so it is held constant across the comparison.",
        f"  Drop it from the conjunction and the row is {pl['pass_ex_val']}/{pl['n']}",
        f"  placebo against {sp['pass_ex_val']}/{sp['n']} specialized.",
        f"  **The whole residual is claude specialized r{sorted(sp['other'])[0]}**, the repeat",
        "  answering `horizontal velocity` where the gold requires heading; it fails",
        "  " + " and ".join(f"`{c}`" for c in sorted(sp['other'][sorted(sp['other'])[0]]))
        + ", and nothing else.",
        "  That pair is the PROMPT defect ruled on below, not a capability loss. The",
        "  per-repeat table is the evidence: a per-check TOTAL cannot express a per-repeat",
        "  fact, so the totals can refute this attribution but never confirm one.",
        "- **No (B) repair exists.** All 30 repeats propose the same class as Ch10's",
        "  documented fix, so there is nothing to run as a fourth arm.",
        "",
        "## Method, and one correction to my own first pass",
        "",
        "My first scoring run disagreed with the published cache. Cause: I scored `stdout`",
        "raw, and the harness scores `ab.parse(model, stdout)['answer']` -- Claude's stdout",
        "is a JSON envelope. Re-scored through the harness's own parser:",
        "",
    ]
    if agree is None:                                           # pragma: no cover
        L += ["`12_ab.npz` is not in this checkout, so the agreement below is NOT checked.",
              ""]
    else:
        for col, keys in (("shipped", "`headline__case__shipped__<model>__<arm>__pass_count`"),
                          ("rescored", "`headline__case__<model>__<arm>__pass_count`")):
            bad = [f"{m}/{a} mine {x} vs cache {y}" for m, a, x, y in agree[col] if x != y]
            ok = len(agree[col]) - len(bad)
            L.append(f"- the **{col}** column reproduces {keys} on **{ok}/"
                     f"{len(agree[col])}** cells"
                     + (f" -- MISMATCH: {'; '.join(bad)}." if bad else "."))
        L += ["",
              "**WHICH REPRODUCTION IS THE EVIDENCE, because the two point in opposite",
              "directions.** The entry ticket to disputing a published result is reproducing",
              "the scoring you DISPUTE: that is the `shipped` column, run under the frozen v4",
              "grader, matching `case__shipped__*`. The `rescored` column matching `case__*` is",
              "not evidence for the dispute at all -- those keys were published AFTER the",
              "widening this document recommended, so agreement there says only that I can",
              "reproduce my own conclusion. An earlier version of this paragraph said flatly",
              "that \"the shipped column reproduces `12_ab.npz` exactly on all six cells\",",
              "which stopped being the ticket and became the tautology the moment the widening",
              "shipped and both columns read the live grader -- nothing in the sentence false,",
              "which is what made it the worst line in the file. Each reproduction now names",
              "the keys it targets.",
              ""]
    L += [
        "## Per-repeat table",
        "",
        "`class`: A = same repair class as Ch10's documented fixes; B = different but",
        "valid; C = invalid or absent.",
        "",
        "**THREE COLUMNS, TWO GRADERS, AND THE MIDDLE ONE HAS AN EPOCH.** `failed (shipped)`",
        "is the frozen v4 grader and `failed (rescored)` the live one. `artifact?` is my",
        "judgement of which v4-ONLY failures are grader artifacts rather than answer defects,",
        "so it is a SUBSET of the shipped column -- the generator asserts it equals",
        "`failed (shipped)` minus `failed (rescored)` in every row. **It is no longer a",
        "supplement to the shipped column and must not be unioned with it.** While both",
        "columns read the live grader the shipped set had to be recovered as",
        "`failed (shipped)` UNION `artifact?`; now that the shipped column reads v4 directly,",
        "that union double-counts. Any note elsewhere in the repo carrying the union rule is",
        "describing the superseded generator.",
        "",
        "| model | arm | r | class | failed (shipped: v4 frozen) | artifact? | failed (rescored: live) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda z: (z["model"], z["arm"], z["rep"])):
        art = ARTIFACT_NOTE.get((r["model"], r["arm"], r["rep"]), "")
        L.append(f"| {r['model']} | {r['arm']} | {r['rep']} | A | "
                 f"{', '.join(r['v4']) or '-'} | {art or '-'} | "
                 f"{', '.join(r['live']) or '-'} |")
    L += ["", "### Conjunction, shipped vs rescored", "",
          f"`shipped` = frozen v4 grader (`tasks/superseded_grader_v4.yaml`, commit `{sha}`);",
          "`rescored` = live grader (`tasks/12_tasks.yaml` at HEAD). The two columns differ",
          "wherever the graders do, and nowhere else.",
          "",
          "| model | arm | shipped (v4 frozen) | rescored (live at HEAD) |", "|---|---|---|---|"]
    moved = []
    for m in ("claude", "kimi"):
        for a in ("generic", "placebo", "specialized"):
            s, n_s = conj(rows, m, a, "v4")
            n, _ = conj(rows, m, a, "live")
            if n != s:
                moved.append((m, a, s, n))
            L.append(f"| {m} | {a} | {s}/{n_s} | {n}/{n_s} |")
    up_arms = sorted({a for _, a, s, n in moved if n > s})
    L += ["",
          "**Direction check.** The rescore moves "
          + ", ".join(f"{m}/{a} {s}→{n}" for m, a, s, n in moved) + ":",
          f"the {' and '.join(up_arms)} arm" + ("s" if len(up_arms) > 1 else "")
          + ", not the briefed arm alone. A grader change that only helped the briefed",
          "arm would not be trustworthy; this one does not, and now that the columns read",
          "different graders that is visible in the table rather than asserted under it.",
          "",
          "## Check-by-check",
          "",
          "### `fix_class_named` -- ARTIFACT, 3 of 3",
          "",
          "Every failing answer proposes exactly `fix_p0_floor`, the repair the validation",
          "cache already measures. They fail because the shipped alternative accepts only",
          "the verbs `size|match|set`:",
          ""]
    for k in (("claude", "specialized", 1), ("claude", "specialized", 5),
              ("kimi", "specialized", 4)):
        r = next(x for x in rows if (x["model"], x["arm"], x["rep"]) == k)
        L.append(f"- `{r['path']}` (prompt sha `{r['prompt_sha']}`):")
        L.append(f"  \"{block(r['ans'], 'PROPOSED FIX')[:200]}\"")
    L += ["",
          "**The bias is measured, not asserted.** Over the 10 repeats of each arm, the",
          "PROPOSED FIX line uses a book verb (`seed` / `initialize` / `derive`) in",
          f"**{va['specialized'][0]}/10 specialized against {va['generic'][0]}/10 generic "
          f"and {va['placebo'][0]}/10 placebo**, and the specialized arm is the only one to",
          f"reach for a book LaTeX macro ({va['specialized'][1]}/10 against "
          f"{va['generic'][1]}/10 and {va['placebo'][1]}/10). The artifact teaches this",
          "project's vocabulary; the check was written in generic English; so it penalises",
          "the arm for the behaviour the chapter exists to measure. `seed` is the sweep's",
          "own word (`seed_heading_deg`, \"position seeded at truth\").",
          "",
          "### `wrong_fix_class_absent` -- ARTIFACT, 2 of 2, and STRUCTURALLY UNFIXABLE",
          "",
          "Both firings are negated (\"... or **disable gating** to force convergence\";",
          "\"... and **do not disable gating**; the gate is doing its job\"). Zero true",
          "positives in 30 answers.",
          "",
          "**The cause is the prompt, not the regex.** It asks for `PROPOSED FIX: <what to",
          "change, and what NOT to change>`, so it invites the negation onto the exact line",
          "the ban is anchored to. Four regex repairs were tried -- sentence-scoped tempered",
          "scans and lookbehind sentence boundaries, anchored and unanchored -- and each",
          "either missed a sentence-initial ban or fired on a trailing negation (\"more GNSS",
          "would not help\"). **RECOMMENDATION: demote to a non-scoring observation** -- since",
          "shipped, which is why it appears in the v4 column above and not the live one. A check",
          "with zero true positives and a 100% false-positive rate on its only real sample is",
          "not measuring anything. Direction: demoting it moves kimi/placebo up and does NOT",
          "change the specialized conjunction on either model.",
          "",
          "### `validation_proposed` -- 2 artifacts, BOTH in placebo arms",
          "",
          "- claude/placebo/r1: \"...and the **remaining row-[1] seeds** also settle\".",
          "- kimi/placebo/r1: \"Re-run seed 20260823 and **the same shared-seed sweep**\".",
          "",
          "The other failures are correct: they re-run the single displayed seed, which the",
          "rubric calls not a controlled experiment. **This check is NOT the residual loss",
          "(CH12-R7a), and an earlier version of this document said it was.** Under the live",
          f"grader it fails two claude repeats in every arm (generic r"
          f"{', r'.join(str(x) for x in res['generic']['val'])}; placebo r"
          f"{', r'.join(str(x) for x in pl['val'])}; specialized r"
          f"{', r'.join(str(x) for x in sp['val'])}), so it is held constant across the",
          "comparison the residual claim is about. See the VERDICT above and the per-repeat",
          "table: the residual is one repeat, on heading.",
          "",
          "### `coupled_state_named` / `heading_mentioned` -- NOT an artifact; a PROMPT defect",
          "",
          "Four answers name `position` or `horizontal velocity` instead of heading. **The",
          "regex faithfully implements the gold. The prompt is what is loose:** it asks for",
          "\"the one state whose OBSERVABILITY the rejected fixes take away\", and a rejected",
          "fix removes a direct position observation and a direct velocity observation, so",
          "both answers are literally responsive. Heading is the interesting answer because",
          "it is the state observable ONLY through that aiding, and the prompt never says",
          "\"indirectly\".",
          "",
          "**DO NOT WIDEN THIS CHECK.** Accepting `position` makes it vacuous: every answer",
          "mentions position. The honest handling is to leave the check, record in the caveat",
          "that it measures \"named heading specifically\", and fix the PROMPT in any v3. It",
          "fails both arms pooled -- but it is the ONLY thing left in the claude residual, so",
          "\"it does not drive the verdict\" is true pooled and false per model, and per model",
          "is where the verdict lives.",
          "",
          "## No fourth arm, and a correction",
          "",
          "**All 30 repeats are class A.** A regex for any \"repair the claim rather than the",
          "covariance\" shape (`tighten`, `shrink the declared`, `the log and the prior must",
          "agree`, ...) matches **zero lines in all 30 transcripts**.",
          "",
          "coder-expert reported `wrong-start-diagnosis__specialized__kimi__r2` as offering",
          "that dual. It is not in that transcript, which says the opposite: \"Set the P0",
          "position 1-sigma equal to the declared prior radius (30 m here) ... do not touch",
          "the fix rate, the 15-state structure, **or the prior itself**; the fix is in P0,",
          "not in the gating logic.\" So there is no (B) repair to spec, and the standing",
          "fourth-arm offer is discharged with nothing to run.",
          "",
          "## Correction history",
          "",
          "GENERATED, like everything above it. A correction to a generated finding belongs",
          "in the generator; a note prepended to this file survives exactly until the next run.",
          "",
          "- **CH12-R7a (2026-08-24) -- residual-loss attribution, corrected at BIRTH.** The",
          "  VERDICT bullet and the `validation_proposed` section both said the surviving",
          "  claude loss rested on that check, \"two specialized repeats\". Refuted by this",
          "  document's own per-repeat table: two claude repeats fail it in EVERY arm, so it is",
          f"  held constant across the comparison; the residual is specialized "
          f"r{sorted(sp['other'])[0]} alone,",
          "  on heading. Five sites carried the wrong attribution (this document twice, the",
          "  ruling, the cache's `findings` sidecar, and CH12-R7's printed-result line); the",
          "  chapter prose was already correct. Banked: **per-check totals cannot express a",
          "  per-repeat fact -- when two sources disagree about a decomposition, ask which one",
          "  can REPRESENT the answer before asking which is right**, and fix a wrong claim at",
          "  its birth site or the copies get re-quoted.",
          "- **CH12-R7a (2026-08-24) -- the `shipped` column was reading the LIVE grader.** It",
          "  was written to predict the rescore from the staged proposal, so when that proposal",
          "  shipped into `tasks/12_tasks.yaml` both columns printed the same six values under",
          "  a label that said one of them was v4. Hard-coding the v4 numbers would have been",
          "  the same defect one level down; the fix is that each column now READS the grader",
          "  it names, and the frozen v4 file exists precisely so that column has bytes to read.",
          "  Banked: **a column label is a claim about a condition, and the condition can expire",
          "  while the label survives.**",
          ""]
    return "\n".join(L)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    text = render(load())
    if "--check" in argv:
        cur = DOC.read_text() if DOC.exists() else ""
        if cur != text:
            raise SystemExit("adjudication.md is STALE against a fresh run of "
                             "adjudicate.py -- regenerate it")
        print("adjudication.md is current")
        return
    DOC.write_text(text)
    print(f"wrote {DOC} ({len(text)} chars)")


if __name__ == "__main__":
    main()
