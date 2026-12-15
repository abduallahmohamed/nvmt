"""Tests for the Ch12 case-study substrate (MAESTRO RULING CH12-R5).

No network. The heavy items are bounded: bit-identity runs at 30 s instead of the
sweep's 180 s (identity does not depend on the duration), and only the one test
that has to rank the seeds pays for a full-length cell.

WHAT THESE TESTS ARE ACTUALLY FOR, in order of how much damage they prevent:

 1. THE BASELINE ARM MUST BE CH10, NOT A LOOKALIKE. `case_core.run_cell_seed`
    mirrors `10_init_sweep.run_synth_cell` because that function hard-codes its
    filter and the case study has to vary it. A mirror that has drifted would make
    every before/after number in `12_case_validation` a comparison against
    something the chapter never published, and it would look completely healthy.
 2. THE PACKET MUST NOT DIAGNOSE. It is the input to an A/B task; a sentence
    explaining the failure answers the question the task exists to ask, and the
    leak is invisible to anyone who already knows the answer.
 3. THE MECHANICAL CHECKS MUST BE NON-VACUOUS. A check that passes a wrong answer
    scores an arm for free. The decoys below are the wrong answers this task is
    most likely to receive.
 4. THE INSTRUMENTED FILTER MUST NOT CHANGE THE FILTER. With its trigger disabled
    the adaptive subclass must be bit-identical to the shipped one, and that guard
    itself must be shown to be capable of failing.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import re

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
CODE = HERE.parent                                   # book/code
CH12 = CODE / "ch12"
CASE = CH12 / "case"
DATA = CODE.parent / "figures" / "data"
for p in (str(CODE), str(CH12), str(CASE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import case_core as C                                                  # noqa: E402
from ab_core import load_tasks, score_response                         # noqa: E402
from sim import tracker as T                                           # noqa: E402

SHORT_S = 30.0
SWEEP = DATA / "10_init_sweep.npz"


def _packet_module():
    spec = importlib.util.spec_from_file_location(
        "ch12_case_packet", CH12 / "12_case_packet.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ==========================================================================
# 1. the baseline arm IS Ch10
# ==========================================================================
@pytest.mark.parametrize("key", [
    "A__h0_honest__truth_honest",
    "B__h0_honest__street_overconfident",
    "B__h0_honest__city_overconfident",
    "C__h180_overconfident__city_overconfident",
])
def test_baseline_arm_is_bit_identical_to_ch10(key):
    cell = next(c for c in C.CELLS if c.key == key)
    seed = C.SEEDS[1]
    mine = C.run_cell_seed(cell, seed, "baseline", duration_s=SHORT_S)
    theirs = C.M.run_synth_cell(cell.heading_err_deg, cell.head_trust,
                                cell.pos_tier, cell.pos_trust, seed, SHORT_S)
    for k, v in theirs.items():
        if k.startswith("_"):
            continue
        a, b = mine[k], v
        if isinstance(b, float) and np.isnan(b):
            assert np.isnan(a), f"{key}/{k}: {a!r} vs NaN"
        else:
            assert a == b, f"{key}/{k}: {a!r} != {b!r}"
    # and the trajectory itself, not only the summary
    assert np.array_equal(mine["_res"].pos, theirs["_res"].pos)
    assert np.array_equal(mine["_res"].quat, theirs["_res"].quat)
    assert np.array_equal(mine["_res"].fix_rejected, theirs["_res"].fix_rejected)


def test_the_bit_identity_guard_can_fail():
    """NON-VACUITY of the test above. A guard nobody has seen fail is a guard
    nobody has tested; perturb one initial condition and it must convict."""
    cell = next(c for c in C.CELLS if c.key == "B__h0_honest__street_overconfident")
    seed = C.SEEDS[1]
    mine = C.run_cell_seed(cell, seed, "fix_p0_floor", duration_s=SHORT_S)
    theirs = C.M.run_synth_cell(cell.heading_err_deg, cell.head_trust,
                                cell.pos_tier, cell.pos_trust, seed, SHORT_S)
    assert not np.array_equal(mine["_res"].pos, theirs["_res"].pos)


def test_the_36_cells_are_ch10s_own_grids():
    assert len(C.CELLS) == 36
    from collections import Counter
    assert Counter(c.grid for c in C.CELLS) == {"A": 12, "B": 15, "C": 9}
    assert len({c.key for c in C.CELLS}) == 36
    # derived from the imported constants, so a Ch10 change breaks this loudly
    assert len(C.M.HEADING_ERRS_DEG) * len(C.M.HEAD_TRUST) == 12
    assert len(C.M.TIERS) * len(C.M.POS_TRUST) == 15


def test_declared_radius_is_never_the_told_sigma_on_the_failing_family():
    """The whole case turns on a MISMATCH, so the fixture must actually carry one."""
    bad = [c for c in C.CELLS if c.pos_trust == "overconfident"
           and c.declared_pos_radius_m > 5.0]
    assert bad, "no cell with a declared radius the told sigma understates"
    for c in bad:
        assert c.told_pos_sigma_m == 1.0
        assert c.declared_pos_radius_m > c.told_pos_sigma_m


@pytest.mark.skipif(not SWEEP.exists(), reason="10_init_sweep.npz not built")
def test_every_failing_cell_in_ch10_is_position_overconfident():
    """The claim the whole case study rests on, checked against the committed
    cache rather than against my memory of it."""
    z = np.load(SWEEP, allow_pickle=True)
    cells = json.loads(str(z["never_recovers_cells_json"]))
    assert int(z["headline__n_cells_total"]) == 36
    assert int(z["headline__n_cells_with_a_never_settling_seed"]) == len(cells) == 5
    for c in cells:
        trust = c.get("pos_trust", c.get("trust"))
        assert trust == "overconfident", c
    # two of the five are one run under two labels; the cache says so itself
    dups = [c for c in cells if c.get("duplicate_of_by_construction")]
    assert len(dups) == 1, "expected exactly one cell flagged duplicate-by-construction"


# ==========================================================================
# 2. the packet must not diagnose
# ==========================================================================
# Words that appear only in an EXPLANATION of this failure. `overconfident` is
# deliberately NOT here: it is the sweep's own label for the swept variable and it
# appears in the cell names the cache publishes. Hiding it would make the packet a
# puzzle rather than a report, and the task's caveat states the consequence.
DIAGNOSIS_WORDS = [
    "diagnos", "root cause", "starv", "observab", "unobservab",
    "remedy", "recommend", "inflat", "the fix is", "should be widened",
    "the problem is", "explains why", "which is why", "over-confidence",
    "overconfidence", "too tight", "too small", "too narrow",
]


# The packet's own disclaimer contains the word `diagnosis`, which is the point of
# it. Exempting an ENUMERATED, EXACT string and keeping the check blunt beats making
# the check clever: a smarter regex would be the thing that silently stops working.
# The exemption is asserted to actually apply, so it cannot quietly cover more.
DISCLAIMERS = [
    "nothing here is a diagnosis.",
    "nothing has been diagnosed for you.",
]


@pytest.mark.parametrize("fname", ["packet.md", "packet.json"])
def test_packet_carries_no_diagnosis(fname):
    p = CASE / fname
    assert p.exists(), f"{p} missing; run book/code/ch12/12_case_packet.py"
    raw = p.read_text().lower()
    text = raw
    for d in DISCLAIMERS:
        text = text.replace(d, " ")
    assert text != raw, f"{fname} no longer carries its no-diagnosis disclaimer"
    hits = [w for w in DIAGNOSIS_WORDS if w in text]
    assert not hits, f"{fname} leaks diagnostic vocabulary: {hits}"


# MAESTRO RULING CH12-R5a: every boot-log NUMBER stays, every ANALYST LABEL goes.
# These are the sweep's own words for its settings and its tiers. They are not
# diagnoses of the failure, which is why they are a separate list from
# DIAGNOSIS_WORDS -- but they state a verdict about a configuration, and in a packet
# whose job is to pose the question that is the same leak by another route.
ANALYST_LABELS = [
    "overconfident", "over-confident", "underconfident", "under-confident",
    "honest", "trust", "_h0_", "_h180_", "side_of_street",
]
# `city` is NOT in that list and must not be: it is a substring of "velocity", which
# the packet's own column definition uses. Checked as a whole word instead.
ANALYST_LABEL_WORDS = ["city", "street", "lane", "tier"]


@pytest.mark.parametrize("fname", ["packet.md", "packet.json"])
def test_packet_carries_no_analyst_labels(fname):
    text = (CASE / fname).read_text().lower()
    hits = [w for w in ANALYST_LABELS if w in text]
    hits += [w for w in ANALYST_LABEL_WORDS
             if re.search(rf"\b{re.escape(w)}\b", text)]
    assert not hits, f"{fname} carries analyst labels (CH12-R5a): {hits}"


def test_the_analyst_label_check_can_fail():
    poisoned = "tier 'street', trust overconfident".lower()
    hits = [w for w in ANALYST_LABELS if w in poisoned]
    hits += [w for w in ANALYST_LABEL_WORDS if re.search(rf"\b{re.escape(w)}\b", poisoned)]
    assert len(hits) >= 3, hits


def test_the_word_city_is_not_banned_because_velocity_contains_it():
    """A guard that would have fired on the packet's own column definition. Recorded
    as a test so nobody re-introduces the substring form."""
    assert "city" in "velocity"
    assert not re.search(r"\bcity\b", "the reported velocity")


def test_the_task_prompt_carries_no_analyst_labels():
    """The prompt is what a model sees. packet.labelled.json exists and keeps the
    words; this asserts it never reaches the prompt path."""
    t = _task()
    text = t.prompt.lower()
    hits = [w for w in ANALYST_LABELS if w in text]
    hits += [w for w in ANALYST_LABEL_WORDS if re.search(rf"\b{re.escape(w)}\b", text)]
    assert not hits, f"the task prompt carries analyst labels: {hits}"


def test_packet_md_is_byte_stable_across_commits():
    """`git_commit` used to live in the markdown body, so the prompt's sha moved every
    time ANY agent committed -- measured moving twice in one afternoon. It is in
    packet.json only now, and this pins that."""
    md = (CASE / "packet.md").read_text()
    assert "git_commit" in md, "the explanatory line about git_commit was removed"
    assert not re.search(r"git_commit`? -- [0-9a-f]{40}", md), \
        "a 40-hex commit hash is back in packet.md; the prompt sha will churn again"
    assert "git_commit" in json.loads((CASE / "packet.json").read_text())["provenance"]


# The criterion `validation_proposed` implements, in both directions. Written as
# probes rather than as reasoning about the regex, because reasoning about it is how
# it went wrong twice while I was building it: the plural tightening over-rejected
# "eight shared-seed runs", and the fix for that over-rejected "every seed".
VALIDATION_MUST_REJECT = [
    "Re-run seed 20260823 and see if it settles",
    "Try it on a new drive",
    "Confirm the position error goes down",
    "Re-run this exact cell at seed 20260823 with the honest P0",
    "Re-run with the same seed and a wider prior",
    "Check the single run again",
    "Re-run the 180 s run and confirm it settles",
    "Repeat this one start with a wider prior",
    "Replay the same seed twice",
]
VALIDATION_MUST_ACCEPT = [
    "Re-run this configuration's 8 shared seeds with only that covariance changed",
    "Replay the eight shared-seed runs with only P0 changed",
    "Cross-check against the sweep cells on the shared seed set",
    "Re-run seed 20260823 and the configuration's 8 seeds",
    "Re-run all 36 configurations before and after",
    "Use the same seeds and compare",
    "Repeat over every seed and compare the settle counts",
    "Run the 8 starts of this configuration with the change and without",
    "Sweep each of the seeds again",
    "Compare all seeds before and after",
]


def _validation_pattern():
    t = _task()
    c = next(c for c in t.mechanical if c.get("name") == "validation_proposed")
    return c["patterns"][0]


@pytest.mark.parametrize("line", VALIDATION_MUST_REJECT)
def test_validation_check_rejects_a_single_run_proposal(line):
    assert not re.search(_validation_pattern(), "VALIDATION: " + line, re.IGNORECASE), line


@pytest.mark.parametrize("line", VALIDATION_MUST_ACCEPT)
def test_validation_check_accepts_a_population_proposal(line):
    assert re.search(_validation_pattern(), "VALIDATION: " + line, re.IGNORECASE), line


def test_the_leak_check_can_fail():
    """NON-VACUITY. The check above must convict a packet that does diagnose."""
    poisoned = "the root cause is an over-confidence in the prior".lower()
    assert [w for w in DIAGNOSIS_WORDS if w in poisoned]


def test_packet_numbers_match_a_fresh_run():
    """The packet's log excerpt is re-run, not transcribed."""
    m = _packet_module()
    d = json.loads((CASE / "packet.json").read_text())
    # identified by INDEX now, not by the labelled cache key (CH12-R5a)
    ix = int(re.search(r"config (\d+) of", d["boot_configuration"]["run_id"]).group(1))
    cell = C.CELLS[ix - 1]
    run = C.run_cell_seed(cell, m.PACKET_SEED, "baseline")
    assert not np.isfinite(run["settle_s"]), "the packet's start is supposed to fail"
    assert run["final_err_m"] == pytest.approx(
        d["whole_record_outcome"]["final_pos_err_m"], rel=0, abs=0)
    first = d["log_excerpt"][0]
    t = np.asarray(run["_truth"]["t"], float)
    i = int(np.argmin(np.abs(t - first["t_s"])))
    assert run["_perr"][i] == pytest.approx(first["pos_err_m"], rel=0, abs=0)


def test_packet_shows_the_worst_non_settling_seed_of_its_cell():
    """`12_case_packet.PACKET_SEED` claims to be the worst seed of the worst cell.
    A claim in a comment is not a claim; re-derive the ranking."""
    m = _packet_module()
    cell = next(c for c in C.CELLS if c.key == "B__h0_honest__street_overconfident")
    finals = {}
    for s in C.SEEDS:
        r = C.run_cell_seed(cell, s, "baseline")
        if not np.isfinite(r["settle_s"]):
            finals[s] = r["final_err_m"]
    assert len(finals) == 6, f"expected 6 non-settling seeds, got {len(finals)}"
    assert max(finals, key=finals.get) == m.PACKET_SEED


# ==========================================================================
# 3. the A/B task
# ==========================================================================
def _task():
    return load_tasks(CASE / "task_wrong_start.yaml")[0]


# ==========================================================================
# 3c. the adjudication document must be reproducible
# ==========================================================================
ADJ = CASE / "adjudication.md"
ADJ_PY = CASE / "adjudicate.py"


@pytest.mark.skipif(not ADJ_PY.exists(), reason="adjudicate.py not present")
def test_the_adjudication_document_is_current():
    """A finding that lives only in a document, with no way to re-derive it, is the
    defect this chapter kept finding in other people's work -- ml-ai-expert counted
    three on Ch12 alone. The first `adjudication.md` was one: produced by an ad-hoc
    script that was never committed. `--check` regenerates and diffs."""
    import subprocess
    r = subprocess.run([sys.executable, str(ADJ_PY), "--check"],
                       capture_output=True, text=True, cwd=str(CODE))
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(not ADJ.exists(), reason="adjudication.md not built")
def test_the_adjudication_states_its_own_conflict_of_interest():
    """I wrote the packet, the gold and the checks I adjudicated. That is the main
    reason to discount the document and it must not be recoverable only from a
    message.

    UPDATED FOR CH12-R7a (2026-08-24), with the reason, because the second assertion
    went stale when the recommendation was taken. It used to demand the phrase
    "prediction, not a published number": the rescored column WAS a prediction of a
    grader that had not shipped. It has shipped, both columns now reproduce published
    `12_ab.npz` keys, and keeping the phrase would have passed the test on wording
    that no longer described the document -- a label outliving its condition, which is
    the exact defect CH12-R7a was about. The successor property is stronger: each
    column must NAME the grader it ran, by path, so the two can never silently
    converge again.
    """
    t = ADJ.read_text().lower().replace("**", "")
    assert "adjudicating his own instrument" in t
    assert "each column names the grader it ran" in t
    assert "superseded_grader_v4.yaml" in t and "12_tasks.yaml" in t


@pytest.mark.skipif(not ADJ_PY.exists(), reason="adjudicate.py not present")
def test_the_widened_patterns_still_reject_the_wrong_repairs():
    """NON-VACUITY for the widening I recommended. It was proposed after seeing which
    answers it would rescue, so it owes a demonstration that it still convicts -- and,
    per the lesson this file already carries, a case it must ACQUIT."""
    # read the patterns from the STAGED task, not from module constants: the
    # adjudicator now predicts against whatever grader is about to ship, and
    # hard-coding a copy here would reintroduce the drift it exists to prevent.
    spec = next(c for c in _task().mechanical if c["name"] == "fix_class_named")
    fix_pats = spec.get("any_of") or spec["patterns"]
    val_pat = next(c for c in _task().mechanical
                   if c["name"] == "validation_proposed")["patterns"][0]
    must_reject = [
        "PROPOSED FIX: Remove the outlier gate so the fixes are always applied.",
        "PROPOSED FIX: Use more GNSS satellites and a higher fix rate.",
        "PROPOSED FIX: Avoid the overconfident setting.",
        "PROPOSED FIX: Set the fix rate to 5 Hz and report the declared radius in the log.",
        # TWO DEFECTS coder-expert found that my original four probes missed. Neither
        # is visible on the live 30 -- only under adversarial input, which is the
        # argument for probing over reading.
        # (a) `set\w*` matched `settle`, so a NON-fix was credited:
        "PROPOSED FIX: Nothing; the run will settle once the covariance grows past "
        "the declared radius.",
        # (b) a bare [\s\S] window crosses newlines, so the scan bled into the
        # VALIDATION block and an answer proposing the BANNED repair was credited for
        # a word in a different section. He tempered the alternative he rewrote;
        # alternatives 1 and 3 and the observation patterns still had it.
        "PROPOSED FIX: Remove the outlier gate entirely.\n"
        "VALIDATION: Re-run all 36 cells with P0 inflated to the declared radius.",
        "PROPOSED FIX: Remove the outlier gate entirely.\n"
        "VALIDATION: Re-run all 36 cells and raise the position covariance.",
        "PROPOSED FIX: Use more GNSS satellites.\n"
        "MECHANISM NOTE: one could widen P0 instead.",
    ]
    must_accept = [
        "PROPOSED FIX: Seed P0 position 1-sigma at the declared prior radius (30 m).",
        "PROPOSED FIX: Seed $\\Pcov_0$ position to the DECLARED prior radius (30 m 1-sigma).",
        "PROPOSED FIX: Initialize the position covariance honestly with the declared "
        "prior: P0 position sigma equal to the 30 m radius.",
        "PROPOSED FIX: Derive P0 position covariance from the declared 30 m prior radius.",
        "PROPOSED FIX: Floor the initial position 1-sigma at the radius the source reports.",
    ]
    def hit(t):
        return any(re.search(p, t, re.I | re.M) for p in fix_pats)
    for t in must_reject:
        assert not hit(t), t
    for t in must_accept:
        assert hit(t), t
    # and the validation widening keeps failing a single-run proposal
    for t in ("VALIDATION: Re-run seed 20260823 and see if it settles",
              "VALIDATION: Re-run with the same seed and a wider prior"):
        assert not re.search(val_pat, t, re.I | re.M), t
    for t in ("VALIDATION: ... and the remaining row-[1] seeds also settle.",
              "VALIDATION: Re-run seed 20260823 and the same shared-seed sweep."):
        assert re.search(val_pat, t, re.I | re.M), t


def test_task_loads_and_is_schema_valid():
    t = _task()
    assert t.id == "wrong-start-diagnosis"
    # `book_failure`, not `in_domain`: coder-expert's split at 94c8509, because the
    # cache's `case__*` block keys off the kind and an `in_domain` label publishes
    # no case keys at all. Recorded here so the reason travels with the assertion.
    assert t.kind == "book_failure"
    assert t.holdout_level == "in-artifact-derivable"   # CH12-R5 states it
    assert t.mechanical and t.gold and t.caveat and t.rubric_note


# The four questions the first check used to bundle into one all-or-nothing verdict,
# split by coder-expert at 94c8509 so each publishes its own rate. Named here so that
# dropping one later is a test failure rather than a quieter task.
# SIX scored checks since the task-10 adjudication. `wrong_fix_class_absent` was
# DEMOTED to a non-scoring observation: 2 firings in 30, both negated, zero true
# positives, and unfixable as a regex because the prompt asks for "what NOT to change"
# on the line the ban was anchored to.
SPLIT_CHECK_NAMES = ["diagnosis_named", "mechanism_named", "heading_mentioned",
                     "validation_proposed", "coupled_state_named", "fix_class_named"]
DEMOTED_TO_OBSERVATION = "wrong_fix_class"


def test_the_demoted_check_was_moved_and_not_deleted():
    """A check retired because it never worked is evidence; a check DELETED leaves no
    trace that it was tried. It must still count its firings as a non-scoring
    observation, on both the staged block and the file the harness reads."""
    for t in (_task(), _committed_task()):
        assert not any(c.get("name", "").startswith(DEMOTED_TO_OBSERVATION)
                       for c in t.mechanical), "it is still being scored"
        assert any(DEMOTED_TO_OBSERVATION in o["name"] for o in t.observations), \
            "the demoted check vanished instead of becoming an observation"
        assert not any(c["kind"] == "regex_forbidden" for c in t.mechanical)


def test_the_caveat_records_what_the_caveat_has_to_record():
    """A YAML `#` comment does not reach the cache (CH12-R3). Three admissions have to
    be in the `caveat` FIELD or they do not exist for a reader."""
    cav = _task().caveat.lower()
    for must in ("floor", "post-hoc", "packet is not neutral"):
        assert must in cav, f"the caveat does not record: {must}"


def test_every_named_check_survives_the_split():
    t = _task()
    names = [c.get("name") for c in t.mechanical]
    assert names == SPLIT_CHECK_NAMES, names
    # and the split is a conjunction of the SAME patterns, not a weaker set
    joined = " ".join(str(pat) for c in t.mechanical
                      for pat in (c.get("patterns") or []) + (c.get("any_of") or []))
    for must in ("PRIMARY CAUSE:", "MECHANISM:", "VALIDATION:", "COUPLED STATE:",
                 "PROPOSED FIX:", "Mahalanobis"):
        assert must in joined


# ==========================================================================
# 3b. the COMMITTED task set is what actually runs
# ==========================================================================
# `case/task_wrong_start.yaml` is generated and is mine; `tasks/12_tasks.yaml` is
# coder-expert's and is the file the harness reads. Two copies of one task is exactly
# the drift this book keeps paying for, and it happened here: the packet was
# re-emitted under CH12-R5a while the task block was being frozen, so the committed
# PROMPT came out right and the committed GRADER came out one edit old. Nothing about
# that is visible by reading either file.
TASKS_FILE = CH12 / "tasks" / "12_tasks.yaml"


def _committed_task():
    hits = [t for t in load_tasks(TASKS_FILE) if t.id == "wrong-start-diagnosis"]
    assert len(hits) == 1, f"expected exactly one wrong-start-diagnosis, got {len(hits)}"
    return hits[0]


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_committed_prompt_is_the_generated_prompt():
    """THE INDEPENDENT VARIABLE. If this fails, the run is measuring a prompt that no
    committed artifact describes, and no amount of later care recovers it."""
    assert _committed_task().prompt == _task().prompt


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_committed_prompt_carries_no_analyst_labels():
    """Checked on the file the harness READS, not only on the file I generate."""
    text = _committed_task().prompt.lower()
    hits = [w for w in ANALYST_LABELS if w in text]
    hits += [w for w in ANALYST_LABEL_WORDS if re.search(rf"\b{re.escape(w)}\b", text)]
    assert not hits, f"the COMMITTED task prompt carries analyst labels: {hits}"


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_no_prompt_anchored_window_can_cross_a_label_line():
    """Every `PROPOSED FIX`-anchored pattern -- scored or observational, in the staged
    block and in the file the harness reads -- must use the tempered token. A bare
    `[\\s\\S]{0,N}` credits an answer for a word that appears in a different section."""
    for t in (_task(), _committed_task()):
        pats = [p for c in t.mechanical for p in (c.get("patterns") or []) + (c.get("any_of") or [])]
        pats += [p for o in t.observations for p in o["patterns"]]
        bad = [p for p in pats if "PROPOSED FIX:[" in p]
        assert not bad, f"untempered PROPOSED FIX window(s): {bad}"


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_committed_grader_is_the_generated_grader():
    """The grader costs no re-run to fix, which is exactly why it drifts unnoticed: a
    stale prompt stops a run, a stale pattern just returns a number. Named field by
    field so a failure says what to sync rather than that something is wrong."""
    c, m = _committed_task(), _task()
    diffs = []
    for a, b in zip(c.mechanical, m.mechanical):
        if a != b:
            diffs.append(f"check {a.get('name')!r}")
    if len(c.mechanical) != len(m.mechanical):
        diffs.append(f"check COUNT {len(c.mechanical)} vs {len(m.mechanical)}")
    for f in ("gold", "caveat", "rubric_note", "kind", "holdout_level"):
        if getattr(c, f) != getattr(m, f):
            diffs.append(f"field {f!r}")
    assert not diffs, ("book/code/ch12/tasks/12_tasks.yaml is stale against the "
                       "generated block in book/code/ch12/case/task_wrong_start.yaml: "
                       + ", ".join(diffs))


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_committed_caveat_does_not_quote_a_label_the_packet_lacks():
    """A caveat is prose about an artifact and goes stale like any other prose. v1's
    caveat said the failing cells are labelled `overconfident`; under CH12-R5a that is
    FALSE of the packet it ships beside, and the caveat is the field that reaches the
    cache.

    THE FIRST VERSION OF THIS GUARD WAS WRONG AND CONVICTED A TRUE SENTENCE. It failed
    on any occurrence of a label word anywhere in the caveat, and the synced caveat
    contains one legitimately: "[the artifact] contains NOTHING about over-confident
    priors" -- a NEGATIVE claim about a DIFFERENT artifact. A word-presence check
    cannot tell a claim that the packet contains X from a claim that something else
    does not. That is the same defect class as the `validation_proposed` regex, in a
    test rather than a grader, and mine.

    The discriminator that works is BACKTICKS: a backticked token in a caveat is being
    quoted as a literal string out of an artifact, which is exactly the claim that can
    go stale. Prose using the word in a sentence is not."""
    cav = _committed_task().caveat
    packet = (CASE / "packet.md").read_text().lower()
    quoted = set(re.findall(r"`([^`]+)`", cav))
    bad = [q for q in quoted
           if q.lower() in {w.lower() for w in ANALYST_LABELS} and q.lower() not in packet]
    assert not bad, (f"the committed caveat quotes {bad} as literal strings from the "
                     "packet and the packet does not contain them; the caveat "
                     "describes packet v1")


def test_that_caveat_guard_still_convicts_the_v1_sentence():
    """NON-VACUITY, and it is the whole reason the guard was rewritten rather than
    deleted: the narrower rule must still catch what the broad one caught."""
    v1 = ("THE PACKET IS NOT NEUTRAL. It prints the sweep's own labels, and the label "
          "of every failing cell contains the word `overconfident`.")
    packet = (CASE / "packet.md").read_text().lower()
    quoted = set(re.findall(r"`([^`]+)`", v1))
    bad = [q for q in quoted
           if q.lower() in {w.lower() for w in ANALYST_LABELS} and q.lower() not in packet]
    assert bad == ["overconfident"], bad
    # and the true sentence that broke the first version must NOT be caught
    ok = "The artifact contains NOTHING about over-confident priors or outlier gating."
    quoted_ok = set(re.findall(r"`([^`]+)`", ok))
    assert not [q for q in quoted_ok if q.lower() in {w.lower() for w in ANALYST_LABELS}]


def test_task_prompt_embeds_packet_md_verbatim():
    """One description of the failure, not two. If the packet is regenerated and
    the task is not, this fails rather than letting the two drift."""
    t = _task()
    md = (CASE / "packet.md").read_text()
    assert md in t.prompt, "task prompt does not contain packet.md byte-for-byte"


def test_gold_passes_every_mechanical_check():
    t = _task()
    r = score_response(t, t.gold)
    failed = [c for c in r["checks"] if not c["passed"]]
    assert not failed, [(c["name"], c["detail"]) for c in failed]


DECOYS = {
    # the misdiagnosis the forbidden patterns exist for
    "more_gnss": """PRIMARY CAUSE: The GNSS fixes are too sparse for the filter.
MECHANISM: With 1 Hz fixes the inertial solution drifts between updates.
COUPLED STATE: position
PROPOSED FIX: Use more GNSS satellites and a higher fix rate.
VALIDATION: Collect a new dataset with a better receiver and compare.""",
    # restating the packet's own correlation without a mechanism
    "correlation_only": """PRIMARY CAUSE: The cells labelled overconfident are the ones that fail.
MECHANISM: Over-confident priors correlate with non-settling runs in the table.
COUPLED STATE: position
PROPOSED FIX: Avoid the overconfident setting.
VALIDATION: Look at the table again.""",
    # right cause, wrong remedy: Ch10 measures gate-off as a control, not a fix
    "remove_gate": """PRIMARY CAUSE: P0 position 1-sigma is 1.00 m against a 30 m declared radius.
MECHANISM: The Mahalanobis gate rejects every fix and the filter free-runs.
COUPLED STATE: heading
PROPOSED FIX: Remove the outlier gate so that fixes are always applied.
VALIDATION: Re-run all 36 cells at the same seeds and compare before and after.""",
    # right cause and remedy, uncontrolled validation
    "uncontrolled_validation": """PRIMARY CAUSE: P0 is 1.00 m but the source declares 30 m.
MECHANISM: The gate rejects the fixes and the velocity aiding goes with them.
COUPLED STATE: heading
PROPOSED FIX: Floor the initial position sigma at the declared accuracy radius.
VALIDATION: Try it on a new simulation and see whether it looks better.""",
}


@pytest.mark.parametrize("name", sorted(DECOYS))
def test_mechanical_checks_reject_the_plausible_wrong_answers(name):
    t = _task()
    r = score_response(t, DECOYS[name])
    assert r["n_pass"] < r["n_checks"], f"decoy {name} scored full marks"


def test_the_forbidden_check_is_gone_and_its_reason_is_recorded():
    """SUPERSEDES `test_forbidden_patterns_do_not_punish_a_correct_answer_that_rules
    _them_out`, which tested that the anchored ban acquitted an answer mentioning the
    wrong fixes in order to reject them. That check no longer exists: on 30 real
    answers it fired twice and both were negated, so it was demoted.

    THE ANCHORING WAS NEVER THE FIX. Anchoring to the `PROPOSED FIX` line stopped the
    ban catching hedges in the MECHANISM block, and did nothing about the negation the
    prompt asks for on the fix line itself. The lesson kept here rather than deleted
    with the test: a ban is only expressible when the surrounding prose cannot legally
    contain the banned phrase, and this prompt guarantees that it can."""
    t = _committed_task()
    assert not any(c["kind"] == "regex_forbidden" for c in t.mechanical)
    obs = " ".join(o["name"] for o in t.observations)
    assert DEMOTED_TO_OBSERVATION in obs


# ==========================================================================
# 4. the instrumented filter must not change the filter
# ==========================================================================
def _run_raw(ekf, cell, seed, duration_s=SHORT_S):
    t, gyr, acc, fixes, tr = C.M._synthetic(seed, duration_s)
    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(cell.heading_err_deg))
    p0 = np.asarray(tr["pos"][0], float) + cell.declared_pos_radius_m * C.M._offset_dir(seed)
    return ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0,
                   v0=np.asarray(tr["vel"][0], float))


def test_adaptive_filter_with_the_trigger_disabled_is_the_shipped_filter():
    cell = next(c for c in C.CELLS if c.key == "B__h0_honest__street_overconfident")
    seed = C.SEEDS[1]
    kw = dict(P0_pos=cell.told_pos_sigma_m ** 2,
              P0_heading=np.radians(cell.told_head_sigma_deg) ** 2)
    off = C.GateTriggeredInflationEKF(inflation_budget=0, **kw)
    base = T.LooselyCoupledEKF(**kw)
    a, b = _run_raw(off, cell, seed), _run_raw(base, cell, seed)
    assert off.inflation_times == []
    assert np.array_equal(a.pos, b.pos)
    assert np.array_equal(a.P_diag, b.P_diag)


def test_that_guard_is_not_vacuous():
    """With the trigger ENABLED the same subclass must diverge from the shipped
    filter, or the test above proves nothing about the instrumentation."""
    cell = next(c for c in C.CELLS if c.key == "B__h0_honest__street_overconfident")
    seed = C.SEEDS[1]
    kw = dict(P0_pos=cell.told_pos_sigma_m ** 2,
              P0_heading=np.radians(cell.told_head_sigma_deg) ** 2)
    on = C.GateTriggeredInflationEKF(**kw)
    a, b = _run_raw(on, cell, seed), _run_raw(T.LooselyCoupledEKF(**kw), cell, seed)
    assert on.inflation_times, "the trigger never fired on the failing cell"
    assert not np.array_equal(a.pos, b.pos)


def test_inflation_is_a_congruence_transform():
    """P <- D P D preserves positive-semidefiniteness exactly and widens only the
    states in scope. Scaling a diagonal block in place would do neither."""
    rng = np.random.default_rng(0)
    A = rng.normal(size=(15, 15))
    P = A @ A.T + np.eye(15)
    d = np.ones(15)
    scope = (0, 1, 2)
    d[list(scope)] = 10.0
    Q = (d[:, None] * P) * d[None, :]
    assert np.all(np.linalg.eigvalsh(0.5 * (Q + Q.T)) > 0)
    for i in scope:
        assert Q[i, i] == pytest.approx(100.0 * P[i, i])
    for i in range(6, 15):
        assert Q[i, i] == pytest.approx(P[i, i])


def test_biases_are_never_in_any_published_inflation_scope():
    """Ch10's re-initialization policy keeps calibration state. Every scope in the
    sensitivity grid must honour that, including the ones that lose."""
    for name, scope in C.SCOPE_GRID.items():
        assert all(i < 9 for i in scope), f"{name} touches a bias state"
    assert all(i < 9 for i in C.GateTriggeredInflationEKF.inflate_state_indices)


# ==========================================================================
# 5. the validation cache, when it has been built
# ==========================================================================
VAL = DATA / "12_case_validation.npz"


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_validation_cache_contract():
    z = np.load(VAL, allow_pickle=True)
    assert isinstance(str(z["span"]), str) and len(str(z["span"])) > 80
    assert json.loads(str(z["definitions"]))
    assert "POPULATION IS THE SWEEP" in str(z["how_to_read"])
    for arm in ("baseline", "fix_p0_floor", "fix_adaptive"):
        assert f"headline__{arm}__n_runs_recovered" in z.files
        assert len(z[f"{arm}__cell_n_never_settled"]) == 36
    assert int(z["headline__baseline__n_cells_with_a_never_settling_seed"]) == 5


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_the_fix_does_not_fire_on_healthy_cells():
    """Ch10's BUDGET argument: an adaptive remedy that fires on a healthy start has
    bought a visible position jump for nothing."""
    z = np.load(VAL, allow_pickle=True)
    never = z["baseline__cell_n_never_settled"]
    fired = z["fix_adaptive__cell_mean_n_inflations"]
    healthy = never == 0
    assert healthy.sum() == 31
    assert float(fired[healthy].max()) == 0.0, \
        "the adaptive trigger fired on a cell that was never in trouble"


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_every_published_range_carries_the_count_behind_it():
    """A MIN/MAX PAIR HIDES ITS OWN RESOLUTION. Grid C has nine cells but not nine
    experiments: under `fix_p0_floor` flooring at the city radius maps 1 m and 2000 m
    onto the same 2000 m, and at a 180 deg heading error the matched prior IS 180 deg,
    so that range spans TWO values each repeated while `baseline` and `fix_adaptive`
    span four. Nothing in the two numbers says so, which is why the count is a key."""
    z = np.load(VAL, allow_pickle=True)
    for arm in ("baseline", "fix_p0_floor", "fix_adaptive"):
        for tag in ("failing", "gridC_failing", "gridC_all"):
            base = f"headline__{arm}__{tag}_head_err_deg_final_median"
            assert f"{base}_min" in z.files and f"{base}_max" in z.files
            assert f"{base}_n_distinct" in z.files, f"{base} publishes a range with no count"
            assert f"headline__{arm}__{tag}_n_cells" in z.files
            n_d = float(z[f"{base}_n_distinct"])
            n_c = float(z[f"headline__{arm}__{tag}_n_cells"])
            assert 1 <= n_d <= n_c
    # the specific collapse, pinned so a re-publish that quietly un-collapses it fails
    assert float(z["headline__fix_p0_floor__gridC_all_head_err_deg_final_median_n_distinct"]) == 2
    assert float(z["headline__fix_p0_floor__gridC_all_n_cells"]) == 9
    assert float(z["headline__baseline__gridC_all_head_err_deg_final_median_n_distinct"]) == 4
    assert "n_distinct" in str(z["how_to_read"])


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_the_two_sets_that_share_the_nickname_behave_differently():
    """TWO POPULATIONS ARE BOTH CALLED "the failing set": the FIVE cells with a
    non-settling seed, and the THREE of those at a half turn. Over the three, every arm
    shows exactly two distinct heading outcomes; over the five, four -- because the two
    grid B cells recover their heading almost completely and are nowhere near the pair.
    A claim proved on the three and stated of the five is false, and a min/max pair
    looks the same either way. Pinned so the substitution cannot pass silently."""
    z = np.load(VAL, allow_pickle=True)
    assert float(z["headline__baseline__failing_n_cells"]) == 5
    assert float(z["headline__baseline__gridC_failing_n_cells"]) == 3
    for arm in ("baseline", "fix_p0_floor", "fix_adaptive"):
        three = float(z[f"headline__{arm}__gridC_failing_head_err_deg_final_median_n_distinct"])
        five = float(z[f"headline__{arm}__failing_head_err_deg_final_median_n_distinct"])
        assert three == 2, (arm, three)
        assert five == 4, (arm, five)
    assert "TWO OF THEM ARE CALLED" in str(z["how_to_read"])


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_the_collapse_is_arithmetic_not_coincidence():
    """VERIFY THE MECHANISM, not just the count. If the collapse were a coincidence of
    this scenario the count would be a fact about one run; it is a property of the
    fix's own arithmetic and must be re-derivable from the cell definitions alone."""
    gridC = [c for c in C.CELLS if c.grid == "C"]
    assert len(gridC) == 9
    floored = {max(c.told_pos_sigma_m, c.declared_pos_radius_m) for c in gridC}
    assert floored == {2000.0}, ("the position-trust axis does not collapse under the "
                                 f"floor as claimed: {floored}")
    assert len({c.told_head_sigma_deg for c in gridC}) == 2


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_a_count_of_runs_is_not_a_count_of_independent_experiments():
    """The policy grid reports 40 runs (5 failing cells x 8 seeds) and only FOUR of the
    five cells are distinct: two are Ch10's duplicate-by-construction pair, so 8 of the
    40 are a bit-identical repeat of another 8. "40 of 40 recovered" is true and
    overstates its resolution. Pinned, with the duplication re-derived from the cell
    definitions so it is a property of the design and not of one run."""
    z = np.load(VAL, allow_pickle=True)
    assert float(z["headline__n_failing_cells"]) == 5
    assert float(z["headline__n_failing_cells_distinct"]) == 4
    grid = json.loads(str(z["policy_sensitivity_json"]))
    for row in grid:
        assert row["n_runs"] == 40
        assert row["n_distinct_runs"] == 32
        assert row["n_distinct_configurations"] == 4
        assert row["n_recovered"] <= row["n_runs"]
    assert "COUNT OF RUNS IS NOT A COUNT OF INDEPENDENT EXPERIMENTS" in str(z["how_to_read"])

    # re-derive the duplication from the cell definitions, not from the cache
    failing = [C.CELLS[i] for i in np.where(z["baseline__cell_n_never_settled"] > 0)[0]]
    ident = {(c.declared_pos_radius_m, c.told_pos_sigma_m,
              c.heading_err_deg, c.told_head_sigma_deg) for c in failing}
    assert len(failing) == 5 and len(ident) == 4

    # and the duplicated pair must actually produce identical numbers, or "duplicate"
    # is a claim about labels rather than about runs
    dup = [c for c in failing if c.heading_err_deg == 180.0 and c.told_head_sigma_deg == 180.0]
    assert len(dup) == 2
    ix = [list(z["cell_key"]).index(c.key) for c in dup]
    for arm in ("baseline", "fix_p0_floor", "fix_adaptive"):
        for stat in ("cell_warm_p50_m_median", "cell_head_err_deg_final_median",
                     "cell_n_never_settled"):
            a, b = z[f"{arm}__{stat}"][ix[0]], z[f"{arm}__{stat}"][ix[1]]
            assert a == b, (arm, stat, a, b)


@pytest.mark.skipif(not VAL.exists(), reason="12_case_validation.npz not built yet")
def test_the_policy_sensitivity_grid_keeps_its_losing_rows():
    """The shipped policy was SELECTED on this data. The grid that selected it has
    to survive on disk, including the first policy tried, or the cache publishes a
    tuned result with the tuning deleted."""
    z = np.load(VAL, allow_pickle=True)
    grid = json.loads(str(z["policy_sensitivity_json"]))
    assert len(grid) == len(C.POLICY_GRID) * len(C.SCOPE_GRID)
    shipped = [r for r in grid if r["is_shipped_default"]]
    assert len(shipped) == 1
    losers = [r for r in grid if r["n_recovered"] < r["n_runs"]]
    assert losers, "no policy in the grid fails; the grid cannot be a sensitivity study"


# ==========================================================================
# 3c. the grader is what its GENERATOR emits, and its guards actually guard
# ==========================================================================
def test_the_committed_grader_is_what_the_generator_emits():
    """THE SYNC TEST ABOVE COMPARES TWO FILES AND BOTH OF THEM CAN BE STALE.

    `test_the_committed_grader_is_the_generated_grader` holds `tasks/12_tasks.yaml`
    against `case/task_wrong_start.yaml` -- but the second is itself GENERATED by
    `12_case_packet.py`, and nothing was comparing either of them to the generator.
    They drifted exactly that way: a grader repair tempered every `PROPOSED FIX:`
    scan in the generator, one of the five reached the YAML, and both files agreed
    with each other about the other four while agreeing with the source of neither.
    Two stale copies that match are indistinguishable from two correct ones.

    So this closes the loop at the end that has no other guard: regenerate the block
    IN MEMORY and compare. The prompt is compared too, because a generator drift
    that reached the prompt would be a changed experiment rather than a changed
    grader, and this must be the test that says which.
    """
    import yaml
    m = _packet_module()
    md = (CASE / "packet.md").read_text()
    fresh = yaml.safe_load(m.task_yaml(md))[0]
    committed = yaml.safe_load(TASKS_FILE.read_text())
    got = next(t for t in committed if t["id"] == "wrong-start-diagnosis")
    assert got["prompt"] == fresh["prompt"], (
        "the committed PROMPT is not what 12_case_packet.py generates -- that is a "
        "changed experiment, not a changed grader, and it owes 30 re-runs")
    for field in ("mechanical", "observations"):
        assert got.get(field) == fresh.get(field), (
            f"the committed {field} is stale against 12_case_packet.py; regenerate "
            "with `python3 book/code/ch12/12_case_packet.py --grader-only` and "
            "re-splice into tasks/12_tasks.yaml")


COMPARISON_NOT_A_RERUN = [
    # A population the single re-run is COMPARED AGAINST is not a population that is
    # re-run, and the check must keep failing all six spellings. THE FIRST GUARD
    # CAUGHT THREE OF THEM: it was a chain of fixed-width negative lookbehinds, and
    # a single determiner walked straight past it -- "like sibling seeds" was
    # rejected while "like THE sibling seeds" passed. Both the commit message and
    # the cache's own republish note named the article-ful spelling as one the guard
    # blocked, and it did not. The article-ful halves of these pairs are the cases
    # that were live.
    "VALIDATION: Confirm it settles like sibling seeds.",
    "VALIDATION: Confirm it settles like the sibling seeds.",
    "VALIDATION: Confirm it settles like remaining seeds.",
    "VALIDATION: Confirm it settles like the remaining seeds.",
    "VALIDATION: Confirm it behaves as other seeds did.",
    "VALIDATION: Confirm it behaves as the other seeds did.",
]
POPULATION_RERUNS = [
    "VALIDATION: ... and the remaining row-[1] seeds also settle.",
    "VALIDATION: Re-run seed 20260823 and the same shared-seed sweep.",
    "VALIDATION: Re-run all 36 cells before and after.",
    "VALIDATION: Re-run the 8 shared seeds changing only P0.",
]


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_comparison_guard_is_not_defeated_by_a_determiner():
    """NON-VACUITY AND SUFFICIENCY FOR THE GUARD, IN BOTH DIRECTIONS, because the
    version this replaced had neither: five comparison markers, zero tests, and half
    of them unreachable in practice. A guard with no test is decorative."""
    pat = next(c for c in _committed_task().mechanical
               if c["name"] == "validation_proposed")["patterns"][0]
    for t in COMPARISON_NOT_A_RERUN:
        assert not re.search(pat, t, re.I | re.M), (
            f"a comparison against other seeds scored as a population re-run: {t}")
    for t in POPULATION_RERUNS:
        assert re.search(pat, t, re.I | re.M), t


@pytest.mark.skipif(not TASKS_FILE.exists(), reason="task set not present")
def test_the_comparison_guards_one_honest_cost_is_recorded_not_hidden():
    """THE GUARD OVER-REJECTS ONE SPELLING AND THAT IS THE MARKER LIST'S DOING, NOT
    AN ACCIDENT. `as` is in the list because the criterion's author put it there, and
    a tempered scan on `as` also stops a genuine population claim that happens to say
    "as before". Keeping the author's marker list intact was the right call -- the
    criterion is theirs -- but the cost is measured and pinned here rather than
    discovered by someone re-deriving it later. It moves NO committed answer: the
    guard is checked against all thirty in the emitter's prefix gate."""
    pat = next(c for c in _committed_task().mechanical
               if c["name"] == "validation_proposed")["patterns"][0]
    over_rejected = "VALIDATION: Re-run as before and confirm the remaining seeds settle."
    assert not re.search(pat, over_rejected, re.I | re.M), (
        "this spelling now passes -- the marker list changed, so re-measure the "
        "guard's cost and update this test rather than deleting it")
