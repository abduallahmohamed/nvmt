"""Gates for the Ch12 A/B harness.

NO NETWORK, NO CREDENTIALS, NO COST. Every test here runs against files already in
the repository: the task file, the generated arm artifact, and the committed run
transcripts. That is the same guarantee the chapter makes to its reader -- the
mechanical half of this experiment is re-derivable from the repo alone -- so the
suite is also the proof that the guarantee holds.

The tests are written on PROPERTIES, not on the values of a particular run, so a
re-run with new numbers does not turn them red for the wrong reason. The two
exceptions are deliberate and named: the arm artifact must still be reproducible
from its sources, and the committed transcripts must still score to the values in
the committed cache.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

CH12 = Path(__file__).resolve().parents[1] / "ch12"
sys.path.insert(0, str(CH12))

ab = pytest.importorskip("ab_core")

RUNS = CH12 / "runs"
ARMS = CH12 / "arms"


def _records():
    if not RUNS.exists() or not any(RUNS.glob("*.json")):
        pytest.skip("no committed transcripts in book/code/ch12/runs/")
    return ab.load_records(RUNS)


# ==========================================================================
# The task file
# ==========================================================================
def test_task_file_loads_and_validates():
    tasks = ab.load_tasks()
    assert tasks, "no tasks"
    assert len({t.id for t in tasks}) == len(tasks), "duplicate task id"


def test_every_task_has_a_mechanical_check():
    """CH12-R2: mechanical checks are the PRIMARY score. A task graded only by a
    rubric is an anecdote, and it would be an anecdote a reader could not re-run."""
    for t in ab.load_tasks():
        assert t.mechanical, f"{t.id} has no mechanical check"


def test_every_gold_answer_passes_its_own_checks():
    """THE CHECKS ARE VALIDATED BEFORE ANY MODEL IS INVOLVED. A check that the
    reference answer itself fails is a broken check, and it would silently make the
    task unwinnable for both arms -- which reads in the results as a tie."""
    for t in ab.load_tasks():
        r = ab.score_response(t, t.gold)
        failed = [c["name"] + ": " + c["detail"] for c in r["checks"] if not c["passed"]]
        assert r["passed"], f"gold answer for {t.id} fails its own checks: {failed}"


def test_checks_reject_an_obviously_wrong_answer():
    """THE DETECTION ARM. A checker that only ever passes is indistinguishable from
    one that cannot fail, and here it would hand every cell a pass and every
    comparison a tie."""
    junk = "I am not able to help with that."
    for t in ab.load_tasks():
        r = ab.score_response(t, junk)
        assert not r["passed"], f"{t.id} scored a PASS on a non-answer"


def test_holdout_levels_span_more_than_one_regime():
    """A set where every answer is held out measures only what specialization
    cannot do; a set where none is measures only retrieval. The chapter reports the
    regimes separately, so the set has to contain more than one."""
    levels = {t.holdout_level for t in ab.load_tasks()}
    assert len(levels) >= 2, f"task set has one holdout regime only: {levels}"


# ==========================================================================
# The arm artifact
# ==========================================================================
def test_the_two_arm_files_are_byte_identical():
    """Claude reads CLAUDE.md, Kimi reads AGENTS.md. If the two ever differ, the
    two models are on different diets and the cross-model comparison is measuring
    the difference between two documents."""
    a = ARMS / "specialized" / "AGENTS.md"
    c = ARMS / "specialized" / "CLAUDE.md"
    if not a.exists():
        pytest.skip("arm not built; run book/code/ch12/12_build_arm.py")
    assert a.read_bytes() == c.read_bytes()


def test_the_committed_artifact_is_the_one_the_transcripts_were_run_with(tmp_path):
    """THE LOAD-BEARING INVARIANT, and the only one here that may never be skipped.

    Whatever happens to the source files afterwards, the artifact on disk must be
    the exact bytes every specialized transcript was given. If it is not, the
    chapter would be printing one artifact and reporting a measurement of another,
    which is the single worst thing this experiment could do quietly.
    """
    a = ARMS / "specialized" / "AGENTS.md"
    if not a.exists():
        pytest.skip("arm not built")
    recs = [r for r in _records() if r["arm"] == "specialized"]
    if not recs:
        pytest.skip("no specialized transcripts")
    on_disk = ab.sha256_file(a)
    used = {r["context_sha256"] for r in recs}
    assert used == {on_disk}, (
        f"the committed artifact ({on_disk[:16]}) is not what the transcripts were run "
        f"with ({sorted(h[:16] for h in used)}). Either restore the artifact or re-run "
        "the matrix: a changed artifact is a changed experiment.")


def test_the_arm_builder_still_runs_and_all_its_anchors_resolve(tmp_path):
    """THE BUILDER'S OWN CORRECTNESS, checked even when the sources have moved.

    Every slice is taken by anchor and every anchor raises on a miss, so a
    successful rebuild proves the extraction logic still finds everything it names.
    This runs unconditionally: a builder that has silently stopped finding a
    section must not hide behind a drifted source.
    """
    r = subprocess.run([sys.executable, str(CH12 / "12_build_arm.py"), "--out", str(tmp_path)],
                       capture_output=True, text=True, cwd=str(ab.REPO), timeout=180)
    assert r.returncode == 0, "ANCHOR MISS or builder failure:\n" + r.stdout + r.stderr
    assert (tmp_path / "specialized" / "AGENTS.md").exists()
    assert (tmp_path / "specialized" / "AGENTS.md").read_bytes() == \
        (tmp_path / "specialized" / "CLAUDE.md").read_bytes()


def test_the_artifact_reproduces_from_its_sources_unless_a_source_has_moved(tmp_path):
    """Byte-equality with a fresh rebuild, WHEN the sources are still what the
    manifest recorded.

    THIS TEST DOES NOT FAIL ON DRIFT, AND THAT IS DELIBERATE. The artifact is sliced
    partly out of `agent-system/memory/*`, which a dozen agents write to daily; a
    hard failure there would fire for reasons that have nothing to do with this
    experiment, and a test that cries wolf every morning is a test people delete.
    Gate the property, not the neighbourhood.

    Nothing is lost by skipping: the invariant that matters is covered by
    `test_the_committed_artifact_is_the_one_the_transcripts_were_run_with`, the
    builder's own correctness by
    `test_the_arm_builder_still_runs_and_all_its_anchors_resolve`, and the
    artifact's provenance by the per-source sha256 in ARM_MANIFEST.json, which a
    reader can check against any commit with `git show`. What drift means in
    practice is that the artifact is PINNED to the commit in the manifest, which is
    the correct state for a finished experiment.
    """
    manifest_path = ARMS / "ARM_MANIFEST.json"
    if not manifest_path.exists():
        pytest.skip("arm not built")
    manifest = json.loads(manifest_path.read_text())
    moved = [src for src, meta in manifest["sources"].items()
             if ab.sha256_file(ab.REPO / src) != meta["sha256"]]
    if moved:
        pytest.skip("artifact is pinned to commit "
                    f"{manifest.get('git_commit')}; source(s) moved since: {moved}")
    r = subprocess.run([sys.executable, str(CH12 / "12_build_arm.py"), "--out", str(tmp_path)],
                       capture_output=True, text=True, cwd=str(ab.REPO), timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / "specialized" / "AGENTS.md").read_bytes() == \
        (ARMS / "specialized" / "AGENTS.md").read_bytes()
    assert json.loads((tmp_path / "ARM_MANIFEST.json").read_text())["artifact_sha256"] == \
        manifest["artifact_sha256"]


def test_the_arm_manifest_records_every_source_hash():
    p = ARMS / "ARM_MANIFEST.json"
    if not p.exists():
        pytest.skip("arm not built")
    m = json.loads(p.read_text())
    assert m["sources"], "no sources recorded"
    for src, meta in m["sources"].items():
        assert len(meta["sha256"]) == 64, src
        assert (ab.REPO / src).exists(), f"{src} recorded but missing from the repo"


# ==========================================================================
# The committed transcripts
# ==========================================================================
# ==========================================================================
# The placebo arm (MAESTRO RULING CH12-R4)
# ==========================================================================
PLACEBO = ARMS / "placebo"


def _placebo_text():
    f = PLACEBO / "AGENTS.md"
    if not f.exists():
        pytest.skip("placebo arm not built; run book/code/ch12/12_build_arm.py")
    return f.read_text()


def test_the_placebo_arm_files_are_byte_identical():
    """Same reason as the specialized arm's: two filenames, two vendors, one diet."""
    a, c = PLACEBO / "AGENTS.md", PLACEBO / "CLAUDE.md"
    if not a.exists():
        pytest.skip("placebo arm not built")
    assert a.read_bytes() == c.read_bytes()


def test_the_placebo_is_length_matched_to_the_specialization_artifact():
    """THE PLACEBO'S ENTIRE JOB. It exists to hold LENGTH fixed while content
    varies, so a placebo that is materially shorter than the artifact it controls
    for does not control for anything -- and a null result would then be readable
    as 'the placebo was too short to help', which is the escape hatch this arm was
    run to close. CH12-R4 pins one per cent."""
    spec = ARMS / "specialized" / "AGENTS.md"
    plac = PLACEBO / "AGENTS.md"
    if not (spec.exists() and plac.exists()):
        pytest.skip("arms not built")
    ns, np_ = spec.stat().st_size, plac.stat().st_size
    frac = (np_ - ns) / ns
    assert abs(frac) <= 0.01, (
        f"placebo is {np_} bytes against the specialization artifact's {ns} "
        f"({frac:+.3%}), outside the 1 % CH12-R4 allows")


def test_the_placebo_names_nothing_from_this_book():
    """THE PROPERTY THAT MAKES IT A PLACEBO, checked rather than intended.

    The control varies exactly one thing: what the rules are ABOUT. If a single
    term of this book's subject matter, notation or tooling leaked into it, the
    third arm would be a weak specialized arm and every conclusion drawn from the
    comparison would be wrong in the direction that flatters the chapter.
    """
    text = _placebo_text()
    banned = [
        # subject matter
        "IMU", "GNSS", "GPS", "inertial", "accelerometer", "gyroscope",
        "magnetometer", "Kalman", "quaternion", "NED", "FRD", "Allan",
        "motion tracking", "dead reckoning", "sensor fusion",
        # this project's tooling and notation
        "nvmt", "sim.cache", "notation.tex", "STYLEGUIDE", "npz", "prov.json",
        r"\\vect", r"\\mathbf", "NVMT_FAST", "how_to_read",
        # datasets
        "ULISS", "comma2k19", "Mid-Air", "Blackbird", "RoNIN", "TUM",
    ]
    hits = [w for w in banned
            if re.search(rf"(?<![A-Za-z]){re.escape(w)}(?![A-Za-z])", text,
                         0 if w.isupper() else re.IGNORECASE)]
    assert not hits, f"the placebo artifact names this book's own material: {hits}"


def test_the_placebo_has_the_same_file_shape_as_the_specialization_artifact():
    """Length is not the only thing held fixed: CH12-R4 asks for the same file
    SHAPE, so that the difference a model sees is subject matter and not format."""
    spec = (ARMS / "specialized" / "AGENTS.md")
    if not spec.exists():
        pytest.skip("arms not built")
    plac = _placebo_text()
    s = spec.read_text()
    for probe, why in [(r"\A---\nname: ", "YAML frontmatter"),
                       (r"\n## ", "at least one '## ' section heading"),
                       (r"\n```", "a fenced verbatim block"),
                       (r"\n## How to answer\n", "the closing 'How to answer' section")]:
        assert re.search(probe, s), f"the specialization artifact lost its {why}"
        assert re.search(probe, plac), f"the placebo has no {why}"
    n_s = len(re.findall(r"^## ", s, re.M))
    n_p = len(re.findall(r"^## ", plac, re.M))
    assert abs(n_s - n_p) <= 3, (
        f"section counts differ too much: specialized {n_s}, placebo {n_p}")


def test_the_placebo_arm_received_one_and_only_one_artifact():
    hashes = {rec["context_sha256"] for rec in _records() if rec["arm"] == "placebo"}
    if not hashes:
        pytest.skip("no placebo transcripts")
    assert len(hashes) <= 1, f"placebo arm used {len(hashes)} different artifacts"


def test_the_committed_placebo_is_the_one_the_transcripts_were_run_with():
    """The same load-bearing invariant the specialized arm has. A placebo artifact
    that changed after the run would make the length match -- the one thing this
    arm is FOR -- a statement about a file nobody was given."""
    f = PLACEBO / "AGENTS.md"
    recs = [r for r in _records() if r["arm"] == "placebo"]
    if not f.exists() or not recs:
        pytest.skip("no placebo arm or no placebo transcripts")
    assert {r["context_sha256"] for r in recs} == {ab.sha256_file(f)}


def test_the_builder_refuses_a_placebo_that_is_not_length_matched(tmp_path):
    """THE DETECTION ARM OF THE LENGTH GATE. A gate that has never been seen to
    fail is indistinguishable from a gate that cannot fail."""
    build = __import__("importlib.util", fromlist=["util"])
    spec_file = ARMS / "specialized" / "AGENTS.md"
    if not spec_file.exists():
        pytest.skip("arms not built")
    import importlib.util
    s = importlib.util.spec_from_file_location("build_arm", CH12 / "12_build_arm.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    n = spec_file.stat().st_size
    ok = mod.check_length_match("x" * n, n)
    assert ok == 0.0
    with pytest.raises(SystemExit) as e:
        mod.check_length_match("x" * int(n * 0.9), n)
    assert "LENGTH MISMATCH" in str(e.value)


def test_the_builder_refuses_to_overwrite_the_committed_specialization_artifact():
    """THE FREEZE GUARD'S DETECTION ARM. The artifact is the experiment's
    independent variable and its sources are files a dozen agents write to daily,
    so a rebuild in the published directory would silently re-point every
    specialized transcript at bytes it was never given."""
    spec_file = ARMS / "specialized" / "AGENTS.md"
    if not spec_file.exists():
        pytest.skip("arms not built")
    r = subprocess.run([sys.executable, str(CH12 / "12_build_arm.py"),
                        "--only", "specialized"],
                       capture_output=True, text=True, cwd=str(ab.REPO), timeout=180)
    before = ab.sha256_file(spec_file)
    if r.returncode == 0:
        # The sources still reproduce the frozen artifact byte for byte, so there
        # was nothing to refuse. Then the invariant that matters is simply that the
        # file did not change.
        assert ab.sha256_file(spec_file) == before
        pytest.skip("sources still reproduce the committed artifact; nothing to refuse")
    assert "REFUSING to overwrite" in (r.stdout + r.stderr)
    assert ab.sha256_file(spec_file) == before, "the guard fired AND still wrote"


def test_the_three_arms_are_the_only_arms_and_each_knows_its_context():
    """One mapping from arm to injected bytes, and the transcripts must match it."""
    for rec in _records():
        assert rec["arm"] in ab.ARMS, rec["key"]
        want = ab.arm_context_path(rec["arm"])
        got = rec["context_file"]
        assert (got is None) == (want is None), rec["key"]
        if want is not None:
            assert Path(got).name == want.name, rec["key"]


def test_the_committed_blinding_order_still_reproduces():
    """THE JUDGE'S BLINDING IS A REPRODUCIBILITY CLAIM, and adding a third arm was
    the obvious way to break it. The pairing salt deliberately leaves the canonical
    pairing's rng key alone; this test is what says so in code, by re-deriving all
    ninety committed shuffles from the seed."""
    import random
    j = CH12 / "judgements.json"
    if not j.exists():
        pytest.skip("no committed judgements")
    recs = json.loads(j.read_text())
    checked = 0
    for r in recs:
        if r.get("pairing", "generic|specialized") != "generic|specialized":
            continue
        if "first_is_specialized" not in r and "first_arm" not in r:
            continue
        rng = random.Random(f"{r['task_id']}|{r['arm_model']}|{r['repeat']}|ch12")
        want = rng.random() < 0.5
        got = (r["first_arm"] == "specialized") if "first_arm" in r \
            else r["first_is_specialized"]
        assert got == want, f"blinding order moved for {r['task_id']} r{r['repeat']}"
        checked += 1
    assert checked > 0, "no canonical-pairing judgements to check"


def test_no_transcript_carries_a_credential():
    """The transcripts ship in a repository that will be public and argv is
    recorded verbatim in every one. 'No key is ever passed' is a claim, so it is
    checked where a key would have to appear."""
    for rec in _records():
        ab.assert_no_credential(rec["argv"])


def test_both_arms_received_identical_prompt_bytes():
    """THE SAME-DIET RULE, ENFORCED ON THE EVIDENCE RATHER THAN ON THE INTENT.
    A generic arm handed a different prompt produces a real number about nothing,
    and it is the arm nobody audits."""
    by_task = {}
    for rec in _records():
        by_task.setdefault(rec["task_id"], set()).add(rec["prompt_sha256"])
    for task_id, hashes in by_task.items():
        assert len(hashes) == 1, (
            f"{task_id} was run with {len(hashes)} different prompts across arms/models; "
            "the arms were not on the same diet")


def test_the_generic_arm_received_no_context_file():
    for rec in _records():
        if rec["arm"] == "generic":
            assert rec["context_file"] is None, rec["key"]
            assert rec["context_bytes"] == 0, rec["key"]


def test_the_specialized_arm_received_one_and_only_one_artifact():
    """Every specialized call in a run must have been given the SAME bytes. Two
    artifact hashes in one matrix means the arm changed mid-experiment."""
    hashes = {rec["context_sha256"] for rec in _records() if rec["arm"] == "specialized"}
    assert len(hashes) <= 1, f"specialized arm used {len(hashes)} different artifacts: {hashes}"


def test_the_claude_arm_is_structurally_toolless():
    """Not an audit: a guarantee. `--tools ""` is what makes the Claude arm's tool
    policy a property of the invocation rather than of the model's compliance."""
    for rec in _records():
        if rec["model"] == "claude":
            argv = rec["argv"]
            assert "--tools" in argv, rec["key"]
            assert argv[argv.index("--tools") + 1] == "", rec["key"]
            assert "--safe-mode" in argv, rec["key"]
            assert "--setting-sources" in argv, rec["key"]
            assert argv[argv.index("--setting-sources") + 1] == "", rec["key"]


def test_the_pinned_model_ids_are_in_every_argv():
    """`--model opus` resolves to a DIFFERENT model. A chapter that says "we used
    Opus 4.8" and passed the alias would be printing a false statement."""
    for rec in _records():
        argv = rec["argv"]
        if rec["model"] == "claude":
            assert argv[argv.index("--model") + 1] == ab.CLAUDE_MODEL, rec["key"]
            assert argv[argv.index("--effort") + 1] == "high", rec["key"]
        else:
            assert argv[argv.index("-m") + 1] == ab.KIMI_MODEL, rec["key"]


def test_the_claude_arm_was_served_the_model_it_asked_for():
    """SERVED, not requested. This is the half of the model-identity claim that the
    Kimi arm cannot make, and the reason the cache states the difference."""
    seen = False
    for rec in _records():
        if rec["model"] != "claude" or rec["returncode"] != 0:
            continue
        served = ab.parse("claude", rec["stdout"])["served_model"]
        if served:
            seen = True
            assert served == ab.CLAUDE_MODEL, f"{rec['key']} served {served}"
    if not seen:
        pytest.skip("no successful Claude transcript carries a served model id")


def test_no_call_ran_inside_the_repository():
    """Claude Code walks UP the tree for CLAUDE.md, so a cwd anywhere inside this
    book loads the book's own project instructions -- into the GENERIC arm, which
    is the arm expected to lose and therefore the arm nobody audits. A baseline
    defect outranks a model defect because it changes which side wins."""
    for rec in _records():
        for a in rec["argv"]:
            assert not a.startswith(str(ab.REPO) + "/book/chapters"), rec["key"]
    # The context file is the only repo path any argv may carry.
    for rec in _records():
        repo_paths = [a for a in rec["argv"] if a.startswith(str(ab.REPO))]
        assert all(a == rec.get("context_file") for a in repo_paths), rec["key"]


def test_no_cli_wrote_into_its_working_directory():
    """A leftover file in the sandbox cwd would be state carried between calls."""
    for rec in _records():
        assert rec.get("cwd_leftovers", []) == [], f"{rec['key']}: {rec['cwd_leftovers']}"


def test_the_kimi_tool_audit_is_recorded_for_every_kimi_call():
    """The verified half of an asymmetric policy. The audit must have RUN on every
    call, whatever it found -- a policy verified on some calls is not a policy."""
    n = 0
    for rec in _records():
        if rec["model"] == "kimi" and rec["returncode"] == 0:
            parsed = ab.parse("kimi", rec["stdout"])
            assert isinstance(parsed["tool_records"], int)
            n += 1
    if n == 0:
        pytest.skip("no successful Kimi transcripts")


def test_scoring_the_committed_transcripts_is_deterministic():
    """The mechanical score must be a function of the transcript alone. If it were
    not, no reader could reproduce the chapter's numbers from the repository."""
    tasks = {t.id: t for t in ab.load_tasks()}
    for rec in _records()[:12]:
        answer = ab.parse(rec["model"], rec["stdout"])["answer"]
        t = tasks[rec["task_id"]]
        a = ab.score_response(t, answer)
        b = ab.score_response(t, answer)
        assert a["n_pass"] == b["n_pass"] and a["passed"] == b["passed"]


# ==========================================================================
# The sidecar's PROSE must agree with the sidecar's KEYS
# ==========================================================================
# A sidecar's prose is read more carefully than its numbers, and it is the part
# that tells a reader how to read the numbers. It is also the part that goes stale
# silently, because it is written as literals in the emitter while the keys around
# it are computed. That happened here: the task set went from six to nine and
# `how_to_read` still opened with "Six tasks", still quoted 0.031 as a floor the
# design could not reach -- by then the value Kimi had actually achieved -- and
# `limits` still carried a token estimate a peer review had already refuted. The
# fix was to derive the sentences; these tests are what keep them derived.

def _prov():
    prov = ab.BOOK / "figures" / "data" / "12_ab.prov.json"
    if not prov.exists():
        pytest.skip("cache not emitted")
    return json.loads(prov.read_text())


def _arms_in(prov: dict) -> list:
    """The arms this cache actually has numbers for, read off its own keys."""
    hn = prov.get("headline_numbers", {})
    return sorted({m.group(1) for k in hn
                   for m in [re.match(r"headline__(?:claude|kimi)__([a-z]+)__pass_rate$", k)]
                   if m})


def _design_fields(d):
    """The fields whose JOB is to state the design: how many tasks, what the floor
    is, what the confound is. A count in one of these is a claim about the whole
    experiment.

    `findings` is deliberately NOT here. A finding legitimately talks about a
    SUBSET -- "the two tasks predicted to tie, tied" -- and a gate that read that
    as a stale set-size claim would fire forever on a correct sentence, which is
    how a gate gets deleted. Gate the property, not the neighbourhood."""
    out = [d.get("how_to_read", ""), d.get("span", "")]
    out += list(d.get("limits", []))
    return [t for t in out if t]


def test_no_prose_field_states_a_task_count_that_is_not_the_real_one():
    """THE EXACT DEFECT, GATED. Any '<n> tasks' claim in the sidecar's prose must
    be the number of tasks the cache was actually built from."""
    import re
    d = _prov()
    n = int(d["headline_numbers"]["headline__n_tasks"])
    bad = []
    for text in _design_fields(d):
        for m in re.finditer(r"\b(\d+)\s+tasks?\b", text, re.IGNORECASE):
            if int(m.group(1)) != n:
                bad.append((m.group(0), text[max(0, m.start() - 60):m.end() + 40]))
    assert not bad, f"sidecar prose claims a task count that is not {n}: {bad}"
    # THE POSITIVE HALF. "Contains no wrong count" is satisfied by a field that
    # states no count at all, which is how a derived sentence quietly stops being
    # derived. The design fields must actually say how big the experiment is.
    joined = " ".join(_design_fields(d))
    assert re.search(rf"\b{n}\s+tasks?\b", joined, re.IGNORECASE), (
        f"no design field states the task count ({n}) at all")


def test_no_prose_field_spells_a_stale_task_count_in_words():
    """The same claim written as a word slips past a digit check, and 'Six tasks'
    is exactly the form the defect took."""
    d = _prov()
    n = int(d["headline_numbers"]["headline__n_tasks"])
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    bad = []
    for text in _design_fields(d):
        low = text.lower()
        for w, v in words.items():
            if v != n and f"{w} tasks" in low:
                bad.append(f"{w} tasks")
    assert not bad, f"sidecar prose spells a task count that is not {n}: {bad}"


def test_every_p_floor_named_in_the_prose_is_a_published_key():
    """`how_to_read` item (2) exists to tell a reader how to read the p values. A
    floor quoted there that no key carries is worse than no floor at all -- and the
    stale one named the value a model had actually achieved."""
    import re
    d = _prov()
    hn = d["headline_numbers"]
    # THE RAW PUBLISHED VALUE, NOT A ROUNDED ONE. Rounding the floor to six
    # decimals before comparing turned 0.0078125 into 0.007812 and then failed to
    # find it in a paragraph that quotes it correctly -- the test rounding one way
    # and the prose formatting the other. Compare what the cache published.
    floors = {float(v) for k, v in hn.items()
              if k.endswith("min_achievable_two_sided_p")}
    if not floors:
        pytest.skip("no floors published")
    # THE POSITIVE DIRECTION ONLY, and deliberately. The first draft asserted that
    # no unpublished floor appears in the prose, which fired on the sentence "do not
    # read a p above 0.05 as evidence of no effect" -- 0.05 there is the conventional
    # threshold, not a floor. A gate that cannot tell a threshold from a floor would
    # be edited away within a week. What actually goes stale is the FLOOR VALUE
    # itself, so that is what is checked: every published floor must appear verbatim
    # in the paragraph whose job is to explain the floors.
    #
    # COMPARED AS NUMBERS, NOT AS FORMATTED STRINGS, and that distinction is not
    # pedantry: the prose prints a floor to five significant digits (0.0078125)
    # while a test rounding to six decimals looks for `0.007812`, which is a
    # PREFIX of it -- so a bounded string search fails on a floor that is quoted
    # correctly. The gate's meaning is "the floor value appears", so every number
    # in the paragraph is parsed and compared numerically.
    htr = d.get("how_to_read", "")
    para = htr[htr.find("(2)"):htr.find("(3)")] or htr
    quoted = [float(x) for x in re.findall(r"\d*\.?\d+(?:[eE][-+]?\d+)?", para)]
    missing = [f for f in floors
               if not any(abs(q - f) <= 1e-9 + 1e-6 * abs(f) for q in quoted)]
    assert not missing, (
        f"how_to_read does not quote the published floor(s) {missing}; it says: "
        f"{para[:400]}")


def test_the_limits_quote_the_measured_token_overhead_not_an_estimate():
    """The length confound is the chapter's own worst objection, and it was being
    conceded 40 % too small because the figure was bytes divided by four."""
    d = _prov()
    key = "headline__claude__specialized_context_token_overhead_median"
    if key not in d["headline_numbers"]:
        pytest.skip("token overhead not published")
    measured = int(round(float(d["headline_numbers"][key])))
    joined = " ".join(d.get("limits", []))
    assert f"{measured:,}" in joined or str(measured) in joined, (
        f"limits do not quote the measured overhead {measured}")
    assert "seven thousand" not in joined.lower(), (
        "limits still carry the refuted bytes/4 estimate")


def test_no_prose_field_states_an_arm_count_that_is_not_the_real_one():
    """THE SAME DEFECT CLASS AS THE STALE TASK COUNT, one axis over. The design
    fields said 'x 2 arms x' for as long as there were two, and the arrival of a
    third is exactly the edit that leaves one of them behind. Digits and words
    both, because 'Six tasks' is the form the original defect took."""
    d = _prov()
    # DERIVED FROM THE CACHE'S OWN ARMS, not from the manifest and not typed: the
    # arms that produced numbers are the arms the prose has to describe.
    n = len(_arms_in(d))
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
    bad = []
    for text in _design_fields(d):
        for m in re.finditer(r"\b(\d+)\s+arms?\b", text, re.IGNORECASE):
            if int(m.group(1)) != n:
                bad.append(m.group(0))
        low = text.lower()
        for w, v in words.items():
            if v != n and f"{w} arms" in low:
                bad.append(f"{w} arms")
    assert not bad, f"sidecar prose claims an arm count that is not {n}: {bad}"
    joined = " ".join(_design_fields(d))
    assert re.search(rf"\b{n}\s+arms?\b", joined, re.IGNORECASE), (
        f"no design field states the arm count ({n}) at all")


def test_every_pairing_publishes_the_same_statistics():
    """ONE SCORING PATH, THREE PAIRINGS. If a pairing were missing a statistic the
    others publish, a reader comparing them would be comparing a full reading
    against a partial one -- and the missing one would be missing silently."""
    d = _prov()
    hn = d["headline_numbers"]
    # ANCHORED, BECAUSE A SUBSTRING MATCH READ A NAMESPACE AS A MODEL. The case
    # study publishes `headline__case__generic__pass_rate_pooled_over_models`,
    # which CONTAINS `__generic__pass_rate`, so a substring test decided `case` was
    # a third vendor and then demanded a full set of paired statistics for it. The
    # cache's grammar for a per-model pass rate is exact and so is this.
    models = sorted({m.group(1) for k in hn
                     for m in [re.fullmatch(r"headline__([a-z0-9]+)__generic__pass_rate",
                                            k)] if m})
    if not models:
        pytest.skip("cache has no per-model pass rates")
    if "placebo" not in _arms_in(d):
        pytest.skip("placebo arm not in this cache")
    stats = ["n_tasks_paired", "n_tasks_unpaired_dropped", "n_tasks_tied",
             "sign_test_two_sided_p", "wilcoxon_two_sided_p",
             "permutation_two_sided_p", "min_achievable_two_sided_p",
             "win_rate_ties_half", "win_rate_ci95_lo", "win_rate_ci95_hi",
             "win_rate_lower_bound_is_structural", "win_rate_support_floor",
             "mean_paired_score_diff", "max_abs_task_score_diff"]
    pairings = ["", "specialized_vs_placebo__", "placebo_vs_generic__"]
    missing = [f"headline__{m}__{pre}{s}" for m in models for pre in pairings
               for s in stats if f"headline__{m}__{pre}{s}" not in hn]
    assert not missing, f"pairings publish different statistics: {missing[:8]}"


def test_the_placebo_verdict_carries_the_numbers_that_size_it():
    """A VERDICT NEVER SHIPS ALONE. A sentence saying the placebo did or did not
    move the unbriefed arm is unquotable without the counts behind it, and this
    repository has published a verdict string that contradicted the array printed
    beside it."""
    d = _prov()
    hn = d["headline_numbers"]
    verdicts = {k: v for k, v in hn.items() if k.endswith("__placebo_verdict")}
    if not verdicts:
        pytest.skip("placebo arm not in this cache")
    for k, v in verdicts.items():
        model = k.split("__")[1]
        assert re.search(r"\d", v), f"{k} states no number"
        # the verdict's own counts must be the ones in the keys
        moved = int(hn[f"headline__{model}__placebo_n_tasks_moved"])
        unmoved = int(hn[f"headline__{model}__placebo_n_tasks_unmoved"])
        paired = int(hn[f"headline__{model}__placebo_vs_generic__n_tasks_paired"])
        assert moved + unmoved == paired, (
            f"{model}: moved {moved} + unmoved {unmoved} != paired {paired}")
        assert bool(hn[f"headline__{model}__placebo_moves_generic"]) == (moved > 0)


def test_the_placebo_share_publishes_its_denominator():
    """PUBLISH EVERY RATIO'S DENOMINATOR AS ITS OWN KEY. The share of the
    specialized arm's gain that the placebo reproduces is meaningless without the
    gain it is a share OF, and a share computed on a near-zero denominator is
    noise wearing a percentage sign."""
    d = _prov()
    hn = d["headline_numbers"]
    keys = [k for k in hn if k.endswith("placebo_share_of_specialized_gain_pass_rate")]
    if not keys:
        pytest.skip("placebo arm not in this cache")
    for k in keys:
        model = k.split("__")[1]
        num = f"headline__{model}__placebo_minus_generic_pass_rate_delta"
        den = f"headline__{model}__specialized_minus_generic_pass_rate_delta"
        assert num in hn and den in hn, f"{k} ships without its operands"
        share, d_num, d_den = float(hn[k]), float(hn[num]), float(hn[den])
        if abs(d_den) > 1e-12:
            assert abs(share - d_num / d_den) < 1e-9, f"{k} is not its own operands"
        else:
            assert share != share, f"{k} must be NaN on a zero denominator"


def test_the_republish_note_moved_no_key_it_forbids_moving():
    """THE MEASURED REPUBLISH NOTE, CHECKED AGAINST ITS OWN PROMISE.

    THE PROMISE CHANGED SHAPE WHEN A TASK WAS ADDED, AND THE TEST HAD TO CHANGE
    WITH IT RATHER THAN BE DELETED. Under the placebo publish the guarantee was a
    list of key names that had to come back bit-identical, and this test enumerated
    them. That guarantee cannot survive a tenth task: pass rates, sign tests, judge
    medians and latency percentiles all aggregate over tasks or over calls, so all
    of them move, and a test asserting otherwise would have to be switched off --
    which is how a gate dies.

    What survives is a PREFIX invariant, and it is strictly stronger where it
    applies: `task_ids` must EXTEND rather than reorder, and every per-task array's
    entries for the already-published tasks must come back bit-identical. A number
    that moves there means a committed transcript was re-scored or a committed cell
    was re-judged. The emitter computes this against git and refuses to publish on
    a break; this checks the published note actually carries the result."""
    d = _prov()
    rep = d.get("republish")
    if not rep or "keys_moved" not in rep:
        pytest.skip("no measured republish note in this cache")
    assert rep["n_keys_bit_identical"] > 0
    # A REMOVAL MUST CARRY ITS REASON. A key that vanishes is a consumer's
    # KeyError, and this cache is read by three figures and a chapter; silence is
    # the one thing that must not be publishable. The emitter refuses without a
    # reason, so what is checked here is that the published note actually carries
    # one -- not that removals never happen.
    if rep["keys_removed"]:
        assert rep.get("keys_removed_reason", "").strip(), (
            f"keys disappeared with no published reason: {rep['keys_removed']}")

    pre = rep.get("per_task_prefix_check")
    if pre is None:
        # An older cache predating the prefix check: fall back to the arm-level
        # promise, which is the right one when the task list did NOT change.
        forbidden = [k for k in rep["keys_moved"]
                     if "__generic__" in k or "__specialized__" in k]
        assert not forbidden, f"arm statistics moved: {forbidden[:8]}"
        return
    if not pre["old_task_list_is_a_prefix_of_the_new"]:
        # Reordering is the one thing that makes every per-task array unreadable
        # against the previous publish, so it is refused outright rather than
        # tolerated with a caveat.
        assert pre["old_task_ids"] == pre["new_task_ids"][:len(pre["old_task_ids"])], (
            "the task list was REORDERED, not extended: every per-task array is now "
            f"indexed differently. old={pre['old_task_ids']} new={pre['new_task_ids']}")
    assert not pre["per_task_arrays_that_moved_on_an_OLD_task"], (
        "a number belonging to an already-published task moved: "
        f"{pre['per_task_arrays_that_moved_on_an_OLD_task']}")
    assert pre["n_per_task_arrays_checked"] > 0, (
        "the prefix check compared nothing, so it proves nothing")
    assert (pre["n_per_task_arrays_identical_on_the_old_tasks"]
            == pre["n_per_task_arrays_checked"])


def test_a_scratch_run_cannot_republish_the_committed_summary(tmp_path):
    """TWO WAYS TO BE A SCRATCH RUN AND THE GUARD ONLY KNEW ONE. `RESULTS.md`
    summarises the PUBLISHED cache, so only a run that is the published cache may
    write it. The redirect was checked; `--name` was not, and a probe under a
    scratch name overwrote the committed summary with partial numbers and left a
    scratch cache in the real data directory. Both halves are checked here, on the
    real script, by running it."""
    results = CH12 / "RESULTS.md"
    if not results.exists():
        pytest.skip("no committed RESULTS.md")
    import importlib.util
    s = importlib.util.spec_from_file_location("ab_score", CH12 / "12_ab_score.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    rows = mod.score_all(RUNS)
    if not rows:
        pytest.skip("no transcripts")
    scores = tmp_path / "scores.json"
    scores.write_text(json.dumps(rows))
    before = results.read_bytes()
    data = tmp_path / "data"
    data.mkdir()
    env = dict(os.environ, NVMT_DATA_DIR=str(data))
    r = subprocess.run([sys.executable, str(CH12 / "12_ab_stats.py"),
                        "--scores", str(scores), "--name", "12_ab_scratch"],
                       capture_output=True, text=True, cwd=str(ab.REPO),
                       env=env, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    assert results.read_bytes() == before, "a scratch run rewrote RESULTS.md"
    assert not (ab.BOOK / "figures" / "data" / "12_ab_scratch.npz").exists(), (
        "a scratch run published into the real data directory")
    assert (data / "12_ab_scratch.npz").exists(), "the redirect got nothing"

    # AND THE OTHER HALF, INDEPENDENTLY. With no redirect, a scratch name must be
    # refused outright rather than quietly writing into the published directory.
    # Checked separately because the first half passes with this half deleted --
    # a guard with two conditions needs two tests or one of them is decorative.
    env2 = {k: v for k, v in os.environ.items() if k != "NVMT_DATA_DIR"}
    r2 = subprocess.run([sys.executable, str(CH12 / "12_ab_stats.py"),
                         "--scores", str(scores), "--name", "12_ab_scratch"],
                        capture_output=True, text=True, cwd=str(ab.REPO),
                        env=env2, timeout=600)
    assert r2.returncode != 0, "a scratch name was accepted with no redirect"
    assert "REFUSING" in (r2.stdout + r2.stderr)
    assert not (ab.BOOK / "figures" / "data" / "12_ab_scratch.npz").exists()
    assert results.read_bytes() == before


def test_the_placebo_domain_counter_has_a_working_control():
    """A NULL RESULT FROM A CONTROL IS WORTH NOTHING IF THE CONTROL WAS IGNORED,
    so the cache measures whether the placebo arm read its artifact. That count is
    only interpretable against the OTHER arms' count, and the counter is a
    vocabulary regex -- the instrument this task set has already been caught by
    once. Both directions are checked: it must fire on placebo-domain text and it
    must NOT fire on the phrase that produced nine false positives in the control
    arms on the first pass."""
    assert ab.placebo_domain_terms("read the rate of rise off the LIFT") == ["LIFT"]
    assert ab.placebo_domain_terms("the w/cm of the concrete") == ["concrete", "w/cm"]
    assert ab.placebo_domain_terms("percentiles do not aggregate") == []
    assert ab.placebo_domain_terms("a session-weighted aggregate of the three") == []
    assert ab.placebo_domain_terms("") == []

    d = _prov()
    hn = d["headline_numbers"]
    if "headline__placebo_domain_bleed_n_placebo_arm" not in hn:
        pytest.skip("placebo arm not in this cache")
    # EVERY COUNT WITH ITS DENOMINATOR, and the control must actually be a control.
    for base in ("n_placebo_arm", "n_control_arms"):
        assert f"headline__placebo_domain_bleed_{base}_denominator" in hn, base
    plac = int(hn["headline__placebo_domain_bleed_n_placebo_arm"])
    plac_n = int(hn["headline__placebo_domain_bleed_n_placebo_arm_denominator"])
    ctrl_n = int(hn["headline__placebo_domain_bleed_n_control_arms_denominator"])
    assert plac_n > 0 and ctrl_n > 0
    assert plac > 0, ("the placebo arm shows no sign of having read its artifact; "
                      "its flat pass rate would then be uninterpretable")
    # The count must be re-derivable from the committed transcripts, not just
    # asserted in the sidecar.
    recs = [r for r in _records() if r["arm"] == "placebo"]
    if recs:
        again = sum(1 for r in recs
                    if ab.placebo_domain_terms(ab.parse(r["model"], r["stdout"])["answer"]))
        assert again == plac, f"cache says {plac}, transcripts say {again}"


def test_every_judgement_file_is_committed():
    """COMMIT WHAT CANNOT BE RECOMPUTED. `scores.json` is derived from the
    committed transcripts offline in seconds and is rightly ignored. A JUDGEMENT
    is not: it is the output of a live cross-family model call, it costs money, it
    needs two vendors' CLIs and it would come back different. They were ignored
    under the same sentence as `scores.json`, which was false of them, and it left
    the chapter publishing rubric medians whose records existed on one laptop.

    Every pairing's file must be tracked, and the rubric keys in the cache must
    have a file behind them."""
    files = sorted(CH12.glob("judgements*.json"))
    if not files:
        pytest.skip("no judgements on disk")
    r = subprocess.run(["git", "ls-files", "--error-unmatch", *[str(f) for f in files]],
                       capture_output=True, text=True, cwd=str(ab.REPO), timeout=60)
    assert r.returncode == 0, (
        "a judgement file is not tracked by git -- it cannot be recomputed, so an "
        "untracked one is evidence that exists nowhere else:\n" + r.stderr)
    ignored = subprocess.run(["git", "check-ignore", *[str(f) for f in files]],
                             capture_output=True, text=True, cwd=str(ab.REPO), timeout=60)
    assert ignored.returncode != 0 or not ignored.stdout.strip(), (
        "a judgement file is gitignored: " + ignored.stdout)


def test_the_post_hoc_grader_change_is_recorded_in_the_task_file():
    """A grader changed after seeing scores is a provenance fact. If it lives only
    in a message, then in six months the chapter prints a result whose provenance is
    a conversation, and a reader auditing the committed transcripts against the
    committed checks finds a discrepancy with nothing attached."""
    t = {x.id: x for x in ab.load_tasks()}["percentile-aggregation-transfer"]
    c = t.caveat.lower()
    assert "widened" in c, "the widening is not in the task's caveat"
    assert "after scoring" in c or "after seeing" in c
    assert "against" in c, "the caveat does not say which way the change moved the result"


# ==========================================================================
# The scorer's own arithmetic
# ==========================================================================
def test_macro_counting_respects_control_sequence_boundaries():
    r"""`\T` must not match inside `\Tmat`, and `\est` must not match inside
    `\estimate`. A naive substring count credits an arm for a macro it never used."""
    counts = ab.count_macros(r"\Tmat \T \estimate \est{\state}", ["\\T", "\\est"])
    assert counts["\\T"] == 1
    assert counts["\\est"] == 1


def test_forbidden_macros_are_counted_in_a_fenced_answer_too():
    """Both arms are scored through the same fence-stripping function, so a
    formatting habit cannot advantage one of them."""
    fenced = "```latex\n\\mathbf{x} + \\hat{y}\n```"
    r = ab.run_check({"kind": "macros_forbidden", "patterns": ["\\mathbf", "\\hat"]}, fenced)
    assert not r["passed"]
    assert r["n_hand_rolled"] == 2


def test_a_numeric_check_fails_on_the_right_number_in_the_wrong_unit():
    """The unit family IS the question on this book's conversion tasks. A checker
    that scored only the digits would score both arms identical."""
    check = {"kind": "numeric", "expect": 0.42, "rtol": 0.02,
             "unit_regex": r"(?:deg|°)\s*/\s*(?:√|sqrt)\s*\(?h"}
    assert ab.run_check(check, "ARW: 0.42 deg/sqrt(h)")["passed"]
    assert not ab.run_check(check, "ARW: 0.42 deg/s/sqrt(Hz)")["passed"]


def test_the_tool_record_counter_sees_a_tool_call():
    assert ab.count_tool_records([{"role": "assistant", "content": "hi"}]) == 0
    assert ab.count_tool_records([{"role": "tool", "content": "ls"}]) == 1
    assert ab.count_tool_records([{"role": "assistant", "tool_calls": [{"name": "read"}]}]) == 1


def test_an_unknown_check_kind_is_refused_at_load(tmp_path):
    """A typo'd check kind would score as zero checks, which reads as an automatic
    pass -- and the arm it helps is whichever one was going to fail it."""
    p = tmp_path / "bad.yaml"
    p.write_text("- id: x\n  kind: in_domain\n  holdout_level: outside-repo\n"
                 "  prompt: 'p'\n  gold: 'g'\n  mechanical:\n    - kind: not_a_kind\n")
    with pytest.raises(ValueError, match="unknown check kind"):
        ab.load_tasks(p)


def test_a_task_with_no_mechanical_check_is_refused_at_load(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("- id: x\n  kind: in_domain\n  holdout_level: outside-repo\n"
                 "  prompt: 'p'\n  gold: 'g'\n  mechanical: []\n")
    with pytest.raises(ValueError, match="no mechanical check"):
        ab.load_tasks(p)


# ==========================================================================
# The case study: a tenth task of a new KIND (MAESTRO RULING CH12-R5)
# ==========================================================================
# The tenth task is a real failure from this book's own work, handed to both arms
# as the packet an engineer would be holding. It is scored by the same rules as
# every other row, but three things about it are new and each one is a way to get
# a number wrong: its `kind`, its per-check NAMES (a pass rate on this row is a
# conjunction of three different questions), and a prompt two orders of magnitude
# longer than any other. These gate all three.

def _stats_module():
    import importlib.util
    s = importlib.util.spec_from_file_location("ab_stats", CH12 / "12_ab_stats.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    return mod


def _score_module():
    import importlib.util
    s = importlib.util.spec_from_file_location("ab_score", CH12 / "12_ab_score.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    return mod


def _write_tasks(tmp_path, tasks) -> Path:
    import yaml
    p = tmp_path / "tasks.yaml"
    p.write_text(yaml.safe_dump(tasks, sort_keys=False))
    return p


def _minimal_task(**over):
    d = {"id": "t1", "kind": "in_domain", "holdout_level": "outside-repo",
         "prompt": "q", "gold": "a",
         "mechanical": [{"kind": "regex_required", "patterns": ["a"]}]}
    d.update(over)
    return d


def test_the_book_failure_kind_is_accepted_and_a_hyphen_is_normalised(tmp_path):
    """A ONE-CHARACTER DISAGREEMENT BETWEEN TWO AGENTS MUST NOT STOP A PAID RUN.
    The task file is written by one agent and validated by another, and
    `book-failure` versus `book_failure` is exactly the kind of mismatch that
    surfaces after the first calls have been billed. The underscore is canonical
    and the hyphen is normalised to it, so both spellings load and only one ever
    reaches the cache."""
    for spelling in ("book_failure", "book-failure"):
        p = _write_tasks(tmp_path, [_minimal_task(kind=spelling)])
        (t,) = ab.load_tasks(p)
        assert t.kind == "book_failure", f"{spelling!r} did not normalise"
    # and an invented kind is still refused, naming the ones that exist
    p = _write_tasks(tmp_path, [_minimal_task(kind="case_study")])
    with pytest.raises(ValueError) as e:
        ab.load_tasks(p)
    assert "book_failure" in str(e.value)


def test_two_checks_in_one_task_may_not_share_a_name(tmp_path):
    """A PER-CHECK RATE IS PUBLISHED UNDER ITS NAME, so two checks with one name
    would publish a single rate for two different questions -- and which one
    survives is an accident of ordering. Refused at load, where it costs nothing,
    rather than discovered in a cache."""
    dup = [{"kind": "regex_required", "name": "diagnosis_named", "any_of": ["a"]},
           {"kind": "regex_forbidden", "name": "diagnosis_named", "patterns": ["b"]}]
    p = _write_tasks(tmp_path, [_minimal_task(mechanical=dup)])
    with pytest.raises(ValueError, match="duplicate check name"):
        ab.load_tasks(p)
    # a name that cannot be a cache key is refused too, for the same reason
    bad = [{"kind": "regex_required", "name": "Diagnosis Named", "any_of": ["a"]}]
    p = _write_tasks(tmp_path, [_minimal_task(mechanical=bad)])
    with pytest.raises(ValueError, match="must be lowercase"):
        ab.load_tasks(p)


def test_a_named_check_reports_its_name_and_an_unnamed_one_reports_its_kind(tmp_path):
    """BOTH HALVES, because the default is what every already-scored transcript
    depends on. Adding names must not rename the checks of the nine tasks that
    were scored before names existed."""
    mech = [{"kind": "regex_required", "name": "diagnosis_named", "any_of": ["heading"]},
            {"kind": "regex_forbidden", "patterns": ["nonsense"]}]
    p = _write_tasks(tmp_path, [_minimal_task(mechanical=mech)])
    (t,) = ab.load_tasks(p)
    sc = ab.score_response(t, "the heading is uncertain")
    names = [c["name"] for c in sc["checks"]]
    kinds = [c["kind"] for c in sc["checks"]]
    assert names == ["diagnosis_named", "regex_forbidden"]
    assert kinds == ["regex_required", "regex_forbidden"]
    assert sc["passed"] is True


def test_every_check_of_the_case_task_carries_a_name():
    """THE CASE TASK'S VERDICT IS A DECOMPOSITION OR IT IS NOTHING. Its pass rate
    is a conjunction over checks that ask different questions -- was the diagnosis
    named, was a fix of the right class proposed, was a validation proposed -- and
    an unnamed check publishes its rate under its KIND, which for three
    `regex_required` checks is one key name for three questions."""
    case = [t for t in ab.load_tasks() if t.kind == "book_failure"]
    if not case:
        pytest.skip("no book_failure task in the committed task file yet")
    for t in case:
        missing = [i for i, c in enumerate(t.mechanical) if not c.get("name")]
        assert not missing, (
            f"{t.id}: checks {missing} have no `name:`. A book_failure task is read "
            "as a per-check decomposition and an unnamed check is keyed by its kind.")


def test_the_case_task_is_the_last_task_in_the_file():
    """PER-TASK ARRAYS ARE INDEXED BY `task_ids`, so a task inserted in the middle
    would SHIFT every already-published per-task array instead of extending it --
    and the republish contract's whole guarantee is that the nine tasks already
    published come back bit-identical in their own positions."""
    tasks = ab.load_tasks()
    case_ix = [i for i, t in enumerate(tasks) if t.kind == "book_failure"]
    if not case_ix:
        pytest.skip("no book_failure task in the committed task file yet")
    assert case_ix == list(range(len(tasks) - len(case_ix), len(tasks))), (
        "the book_failure task(s) must be appended at the END of 12_tasks.yaml")


def test_the_per_task_prefix_check_catches_a_moved_old_task_number(tmp_path):
    """THE DETECTION ARM OF THE PUBLISH GATE. Adding a task moves nearly every
    headline in this cache, so `must_not_move` can no longer be a list of key
    names; what survives is a prefix invariant, and an invariant nobody has seen
    fail is indistinguishable from one that does not work.

    Three cases: an honest extension passes, a moved OLD entry is caught and
    NAMED, and a reordered task list disables the check rather than passing it
    silently."""
    import numpy as np
    st = _stats_module()

    def old_npz(task_ids, arr):
        p = tmp_path / f"old_{len(list(tmp_path.glob('old_*.npz')))}.npz"
        np.savez(p, task_ids=np.array(task_ids), pass_count_by_task=np.array(arr))
        return np.load(p, allow_pickle=False)

    old = old_npz(["a", "b"], [1, 2])

    ok = st.per_task_prefix_report(
        old, {"task_ids": np.array(["a", "b", "c"]),
              "pass_count_by_task": np.array([1, 2, 5])})
    assert ok["old_task_list_is_a_prefix_of_the_new"]
    assert ok["n_per_task_arrays_identical_on_the_old_tasks"] == 2  # ids + the array
    assert ok["per_task_arrays_that_moved_on_an_OLD_task"] == []

    bad = st.per_task_prefix_report(
        old, {"task_ids": np.array(["a", "b", "c"]),
              "pass_count_by_task": np.array([1, 4, 5])})   # `b` moved: 2 -> 4
    assert bad["per_task_arrays_that_moved_on_an_OLD_task"] == ["pass_count_by_task"], (
        "the gate must NAME the array whose old entry moved")

    shifted = st.per_task_prefix_report(
        old, {"task_ids": np.array(["a", "zz", "b"]),
              "pass_count_by_task": np.array([1, 9, 2])})
    assert not shifted["old_task_list_is_a_prefix_of_the_new"]
    assert shifted["n_per_task_arrays_checked"] == 0, (
        "a reordered task list must disable the prefix check, not pass it")


def test_the_judge_never_rejudges_a_cell_that_is_already_on_disk(tmp_path):
    """A JUDGE IS NOT DETERMINISTIC, so re-judging a cell that already has a
    verdict MOVES a published rubric number for a task that did not change. Adding
    a task must therefore MERGE into the judgement files rather than rewrite them.
    Both halves: a cell on disk is never re-planned, and a cell that is not on
    disk is."""
    sm = _score_module()
    rows = [{"key": f"t1__{a}__claude__r1", "task_id": "t1", "arm": a,
             "model": "claude", "repeat": 1, "answer": "x", "passed": True}
            for a in ("generic", "specialized")]
    rows += [{"key": f"t2__{a}__claude__r1", "task_id": "t2", "arm": a,
              "model": "claude", "repeat": 1, "answer": "x", "passed": True}
             for a in ("generic", "specialized")]
    tasks = _write_tasks(tmp_path, [_minimal_task(id="t1"), _minimal_task(id="t2")])
    out = tmp_path / "judgements.json"
    out.write_text(json.dumps([{
        "task_id": "t1", "arm_model": "claude", "repeat": 1,
        "pairing": "generic|specialized", "judge_model": "kimi",
        "scores_judge": {"generic": {"correctness": 1, "conventions": 1,
                                     "actionability": 1},
                         "specialized": {"correctness": 3, "conventions": 3,
                                         "actionability": 3}}}]))
    before = out.read_bytes()

    planned = sm.judge_pairs(rows, out, go=False, tasks_file=tasks)
    assert [p["task_id"] for p in planned] == ["t2"], (
        "a cell already on disk was planned for re-judging")
    assert out.read_bytes() == before, (
        "a judge run without --go wrote to a committed judgement file")

    # ...and the task filter narrows it further, which is how a tenth task is
    # judged without touching the nine.
    planned = sm.judge_pairs(rows, out, go=False, only_tasks=["t1"], tasks_file=tasks)
    assert planned == []


def test_the_committed_judgements_cover_every_task_they_should():
    """A MERGED JUDGEMENT FILE IS ONLY HONEST IF IT IS COMPLETE. The merge keeps
    old records and appends new ones, and the failure mode it introduces is a task
    that was never judged at all -- invisible, because nothing is missing from the
    file that was there before."""
    j = CH12 / "judgements.json"
    if not j.exists():
        pytest.skip("no committed judgements")
    judged = {r["task_id"] for r in json.loads(j.read_text())}
    scored = {r["task_id"] for r in _records()}
    missing = sorted(scored - judged)
    assert not missing, (
        f"tasks with transcripts but no judgement in the canonical pairing: {missing}")


def test_the_published_prompt_bytes_are_the_bytes_that_were_sent():
    """THE PACKET'S SIZE IS A PUBLISHED NUMBER, so it is checked against the
    prompt the harness actually builds -- including the shared no-tools
    instruction, which is part of what every arm received."""
    import numpy as np
    prov = ab.BOOK / "figures" / "data" / "12_ab.prov.json"
    npz = ab.BOOK / "figures" / "data" / "12_ab.npz"
    if not npz.exists():
        pytest.skip("cache not emitted")
    z = np.load(npz, allow_pickle=False)
    if "task_prompt_bytes" not in z.files:
        pytest.skip("cache predates task_prompt_bytes")
    tasks = ab.load_tasks()
    ids = [str(x) for x in z["task_ids"]]
    assert ids == [t.id for t in tasks], "cache and task file disagree about the tasks"
    want = [len(ab.build_prompt(t).encode("utf-8")) for t in tasks]
    assert [int(v) for v in z["task_prompt_bytes"]] == want
    d = json.loads(prov.read_text())
    if int(np.asarray(z.get("headline__case__n_book_failure_tasks", 0))):
        cid = str(z["headline__case__task_id"])
        case = {t.id: t for t in tasks}[cid]
        assert int(z["headline__case__prompt_bytes"]) == \
            len(ab.build_prompt(case).encode("utf-8"))
        assert str(z["headline__case__prompt_sha256"]) == \
            ab.sha256_text(ab.build_prompt(case))
        assert any("packet" in str(s) for s in d["sources"]), (
            "the packet is the case task's prompt and must be a listed source")


def test_the_case_rates_never_travel_without_their_denominators():
    """EVERY RATE IN THE CASE BLOCK IS CHECKED AGAINST ITS OWN NUMERATOR AND
    DENOMINATOR, because a rate at R=5 is unreadable alone (0.6 is three of five)
    and this book has published a ratio whose denominator was nowhere before."""
    import numpy as np
    npz = ab.BOOK / "figures" / "data" / "12_ab.npz"
    if not npz.exists():
        pytest.skip("cache not emitted")
    z = np.load(npz, allow_pickle=False)
    if not int(np.asarray(z.get("headline__case__n_book_failure_tasks", 0))):
        pytest.skip("no book_failure task in the published cache yet")
    names = [str(x) for x in z["case__check_names"]]
    assert names, "the case task published no check names"
    for model in [str(m) for m in z["models"]]:
        for arm in [str(a) for a in z["arms"]]:
            pre = f"case__{model}__{arm}__"
            n_rep = int(z[f"headline__{pre}n_repeats"])
            for nm in names:
                rate = float(z[f"{pre}rate__{nm}"])
                n_pass = int(z[f"{pre}n_pass__{nm}"])
                assert int(z[f"{pre}n_repeats__{nm}"]) == n_rep
                if n_rep:
                    assert abs(rate - n_pass / n_rep) < 1e-12, f"{pre}{nm}"
                    assert 0 <= n_pass <= n_rep
            # THE CONJUNCTION CANNOT EXCEED ITS WEAKEST CHECK. If it does, the
            # pass rate and the per-check rates are not describing one task.
            if n_rep:
                worst = min(float(z[f"{pre}rate__{nm}"]) for nm in names)
                assert float(z[f"headline__{pre}pass_rate"]) <= worst + 1e-12


def test_a_probe_task_file_cannot_publish(tmp_path):
    """THE THIRD WAY TO BE A SCRATCH RUN. The published cache is defined by the
    committed TASK SET as much as by the committed transcripts, so a run against
    another task file must not reach the published directory or the committed
    summary -- which is precisely what makes it safe to rehearse a new task kind
    on fabricated transcripts."""
    results = CH12 / "RESULTS.md"
    if not results.exists():
        pytest.skip("no committed RESULTS.md")
    tasks = _write_tasks(tmp_path, [_minimal_task()])
    scores = tmp_path / "scores.json"
    scores.write_text(json.dumps([]))
    before = results.read_bytes()
    env = {k: v for k, v in os.environ.items() if k != "NVMT_DATA_DIR"}
    r = subprocess.run([sys.executable, str(CH12 / "12_ab_stats.py"),
                        "--scores", str(scores), "--tasks-file", str(tasks)],
                       capture_output=True, text=True, cwd=str(ab.REPO),
                       env=env, timeout=600)
    assert r.returncode != 0, "a probe task file was allowed to publish"
    assert "REFUSING" in (r.stdout + r.stderr)
    assert results.read_bytes() == before


def test_the_case_prompt_embeds_the_committed_packet_verbatim():
    """THE PACKET THE CHAPTER PRINTS AND THE PACKET THE MODELS WERE SENT MUST BE
    THE SAME BYTES. The packet is a GENERATED file and the task file holds a copy
    of it inside the prompt, so there are two places for it to live and exactly
    one of them gets regenerated. A drift between them would leave the chapter
    printing a packet no model ever saw -- and the sidecar cites the packet's
    hash as a source, which is a promise about this."""
    case = [t for t in ab.load_tasks() if t.kind == "book_failure"]
    if not case:
        pytest.skip("no book_failure task in the committed task file yet")
    packet = CH12 / "case" / "packet.md"
    if not packet.exists():
        pytest.skip("no committed packet")
    body = packet.read_text()
    for t in case:
        assert body in t.prompt, (
            f"{t.id}: book/code/ch12/case/packet.md is NOT embedded verbatim in the "
            "task prompt. Re-generate the task file from the packet.")
        # ...and the prompt is MORE than the packet: the answer format is part of
        # what both arms received and is not in the packet.
        assert len(t.prompt) > len(body)


def test_splitting_a_multi_pattern_required_check_preserves_the_verdict(tmp_path):
    """THE PROPERTY THAT MAKES A DECOMPOSITION FREE. A `regex_required` with N
    `patterns` requires all N, and a task's `passed` is the conjunction over its
    checks -- so splitting one N-pattern check into N one-pattern checks cannot
    change any answer's verdict. It changes only `score` granularity, which is
    what buys the per-check rates the case study is read through.

    This is checked over every combination of which patterns an answer satisfies,
    because the two forms agree trivially on an answer that satisfies all of them
    and the interesting cases are the partial ones."""
    import itertools
    pats = ["ALPHA", "BETA", "GAMMA"]
    bundled = _write_tasks(tmp_path, [_minimal_task(
        mechanical=[{"kind": "regex_required", "patterns": pats}])])
    (tmp_path / "s").mkdir()
    split = _write_tasks(tmp_path / "s", [_minimal_task(
        mechanical=[{"kind": "regex_required", "name": f"p{i}", "patterns": [p]}
                    for i, p in enumerate(pats)])])
    (tb,) = ab.load_tasks(bundled)
    (ts,) = ab.load_tasks(split)
    for mask in itertools.product([0, 1], repeat=len(pats)):
        answer = " ".join(p for p, on in zip(pats, mask) if on) or "(nothing)"
        b, s = ab.score_response(tb, answer), ab.score_response(ts, answer)
        assert b["passed"] == s["passed"], (mask, answer)
        assert b["passed"] == all(mask)
    # and the split form is the one that can report WHICH pattern missed
    s = ab.score_response(ts, "ALPHA GAMMA")
    assert [c["passed"] for c in s["checks"]] == [True, False, True]
    assert len(ab.score_response(tb, "ALPHA GAMMA")["checks"]) == 1


def test_the_judge_merge_leaves_committed_records_untouched(tmp_path):
    """AN APPEND-ONLY MERGE MUST BE APPEND-ONLY, and the first version of this one
    was not. Building the 'already judged' set with `setdefault("pairing", ...)`
    mutated the records it was reading, stamping a redundant field onto all ninety
    committed judgements -- so the file's diff showed ninety modifications beside
    ten additions, while the code's own comment promised a reviewer would see only
    additions. The property is checked on the real function, not read off the
    comment."""
    sm = _score_module()
    rows = [{"key": f"{t}__{a}__claude__r1", "task_id": t, "arm": a, "model": "claude",
             "repeat": 1, "answer": "x", "passed": True}
            for t in ("t1", "t2") for a in ("generic", "specialized")]
    tasks = _write_tasks(tmp_path, [_minimal_task(id="t1"), _minimal_task(id="t2")])
    out = tmp_path / "judgements.json"
    committed = [{"task_id": "t1", "arm_model": "claude", "repeat": 1,
                  "judge_model": "kimi",
                  "scores_judge": {"generic": {"correctness": 1, "conventions": 1,
                                               "actionability": 1},
                                   "specialized": {"correctness": 3, "conventions": 3,
                                                   "actionability": 3}}}]
    out.write_text(json.dumps(committed))
    before = json.loads(out.read_text())
    sm.judge_pairs(rows, out, go=False, tasks_file=tasks)
    assert json.loads(out.read_text()) == before, "a dry run modified the file"
    # the in-memory records must not be mutated either: a `pairing` key appearing
    # in a record that had none is how the file diff got dirty in the first place
    assert "pairing" not in committed[0], "judge_pairs mutated its input records"


def test_an_inverted_arm_pairing_is_refused():
    """THE FILENAME ENCODES THE ORIENTATION, so `specialized:placebo` and
    `placebo:specialized` are the same comparison written two ways and only one of
    them is the file the judgements live in. Judging under the inverted one starts
    a FOURTH file, leaves the committed pairing without the new task, and re-blinds
    every pair under a different salt -- and it fails silently, with the judge calls
    already paid for."""
    sm = _score_module()
    d = CH12
    if not (d / "judgements_specialized_vs_placebo.json").exists():
        pytest.skip("no committed placebo pairing file")
    assert sm.judgement_path(d, ("generic", "specialized")).name == "judgements.json"
    assert sm.judgement_path(d, ("placebo", "specialized")).name == \
        "judgements_specialized_vs_placebo.json"
    with pytest.raises(SystemExit) as e:
        sm.judgement_path(d, ("specialized", "placebo"))
    assert "placebo:specialized" in str(e.value), (
        "the refusal must name the invocation the caller meant")


# ==========================================================================
# BOTH COLUMNS OF THE RESCORE (MAESTRO RULING CH12-R7)
# ==========================================================================
# The chapter prints task ten's conjunction twice -- as it was scored when the cache
# shipped, and as it is scored after the adjudication -- so both columns have to be
# keys, and the shipped one has to be provably the thing that shipped.
FROZEN_GRADER = CH12 / "tasks" / "superseded_grader_v4.yaml"


def _npz():
    import numpy as np
    p = ab.BOOK / "figures" / "data" / "12_ab.npz"
    if not p.exists():
        pytest.skip("cache not built")
    return np.load(p, allow_pickle=False)


def _frozen():
    import yaml
    if not FROZEN_GRADER.exists():
        pytest.skip("no frozen v4 grader")
    return yaml.safe_load(FROZEN_GRADER.read_text())


def test_the_frozen_v4_grader_is_the_grader_at_the_commit_it_names():
    """A FREEZE THAT NOBODY RE-EXTRACTS IS A COPY, AND A COPY DRIFTS.

    The whole argument for holding the superseded grader in a file rather than
    reading it out of git at emit time is that a `git show HEAD~n` answers a
    different question tomorrow. That argument only survives if the file is pinned
    to a commit AND the pin is checked, so this re-extracts the block from the named
    commit and demands byte-equality of the parsed checks. It cannot go stale,
    because the thing it compares against cannot move.
    """
    import yaml
    f = _frozen()
    r = subprocess.run(["git", "show", f"{f['frozen_from_commit']}:{f['frozen_from_path']}"],
                       cwd=str(ab.REPO), capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("that commit is not in this clone")
    d = next(t for t in yaml.safe_load(r.stdout) if t["id"] == f["task_id"])
    assert d["mechanical"] == f["mechanical"], (
        f"{FROZEN_GRADER} claims to be the grader at "
        f"{f['frozen_from_commit'][:7]} and is not")


def test_the_shipped_column_reproduces_the_cache_it_claims_to():
    """THE `shipped` COLUMN IS A CLAIM ABOUT A PAST PUBLISH, so it is checked
    against that publish rather than against a memory of it.

    Recomputed here THROUGH THE SAME EVALUATOR the emitter uses -- a second scoring
    implementation is the one defect `ab_core` exists to prevent -- and compared
    both to the published `case__shipped__*` keys and to the cache that was actually
    published at the frozen grader's commit. If those three ever disagree, the
    chapter would print a `shipped` column that never shipped.
    """
    import dataclasses
    import io
    import numpy as np
    z, f = _npz(), _frozen()
    if "case__shipped__check_names" not in z.files:
        pytest.skip("no shipped column in this cache")
    scores = CH12 / "scores.json"
    if not scores.exists():
        pytest.skip("scores.json not built")
    rows = [r for r in json.loads(scores.read_text()) if r["task_id"] == f["task_id"]]
    case = next(t for t in ab.load_tasks() if t.id == f["task_id"])
    shadow = dataclasses.replace(case, mechanical=f["mechanical"], observations=[])

    r = subprocess.run(["git", "show",
                        f"{f['frozen_from_commit']}:book/figures/data/12_ab.npz"],
                       cwd=str(ab.REPO), capture_output=True)
    old = np.load(io.BytesIO(r.stdout), allow_pickle=False) if r.returncode == 0 else None

    for model in sorted({x["model"] for x in rows}):
        for arm in ab.ARMS:
            sub = [x for x in rows if x["model"] == model and x["arm"] == arm]
            n_pass = sum(ab.score_response(shadow, x["answer"])["passed"] for x in sub)
            k = f"headline__case__shipped__{model}__{arm}__pass_count"
            assert int(np.asarray(z[k])) == n_pass, k
            if old is not None:
                ok = f"headline__case__{model}__{arm}__pass_count"
                assert int(np.asarray(old[ok])) == n_pass, (
                    f"the frozen grader scores {model}/{arm} at {n_pass}, but the "
                    f"cache published at {f['frozen_from_commit'][:7]} says "
                    f"{int(np.asarray(old[ok]))}")
    assert bool(np.asarray(z["case__shipped__reproduces_the_committed_v4_cache"]))


def test_the_rescore_raised_the_control_arm_and_not_only_the_briefed_one():
    """THE DIRECTION CHECK, AS A GATE RATHER THAN AS A SENTENCE.

    A grader repair proposed after reading which answers it would rescue is exactly
    the shape of a change that flatters the arm its author wants to win, and this
    task set has manufactured a result that way once already. The published defence
    is that the correction ALSO raises the placebo control on both models and moves
    the unbriefed arm not at all. That defence is a property of the two columns, so
    it is checked here: if a future grader change helps only the specialized arm,
    this goes red and the claim has to be re-argued rather than re-printed.
    """
    import numpy as np
    z = _npz()
    if "case__shipped__check_names" not in z.files:
        pytest.skip("no shipped column in this cache")
    models = [str(m) for m in np.asarray(z["models"])]
    helped_briefed, helped_control, moved_generic = [], [], []
    for m in models:
        def delta(arm):
            return (int(np.asarray(z[f"headline__case__{m}__{arm}__pass_count"]))
                    - int(np.asarray(z[f"headline__case__shipped__{m}__{arm}__pass_count"])))
        helped_briefed.append(delta("specialized"))
        helped_control.append(delta("placebo"))
        moved_generic.append(delta("generic"))
    assert all(d >= 0 for d in helped_control), helped_control
    assert any(d > 0 for d in helped_control), (
        "the correction did not raise the placebo control on any model, so it is a "
        "change that only helps the arm under test -- re-argue it, do not print it")
    assert moved_generic == [0] * len(models), (
        f"the unbriefed arm moved {moved_generic}; the published direction check "
        "says it does not")
    assert any(d > 0 for d in helped_briefed)


def test_every_case_observation_publishes_its_denominator():
    """AN OBSERVATION IS A COUNT, AND A COUNT WITHOUT ITS BASIS IS UNREADABLE -- the
    same rule the per-check rates on this row already follow. Also asserts the
    demoted check is present as an observation and ABSENT from the conjunction: a
    demotion that left it scoring would be invisible in every published number
    except the one it moved."""
    import numpy as np
    z = _npz()
    if "case__observation_names" not in z.files:
        pytest.skip("no observation block in this cache")
    names = [str(x) for x in np.asarray(z["case__observation_names"])]
    checks = [str(x) for x in np.asarray(z["case__check_names"])]
    assert "wrong_fix_class_mentioned_on_the_fix_line" in names
    assert not [c for c in checks if c.startswith("wrong_fix_class")], (
        f"the demoted check is still scoring: {checks}")
    for m in [str(x) for x in np.asarray(z["models"])]:
        for arm in ab.ARMS:
            for n in names:
                assert f"case__{m}__{arm}__obs__{n}" in z.files
                assert f"case__{m}__{arm}__n_repeats__obs__{n}" in z.files
            for n in names:
                assert f"headline__case__{arm}__n_obs_pooled__{n}" in z.files


def test_the_recorded_prompt_defects_are_still_in_the_document_that_ruled_on_them():
    """A DEFECT RECORDED IN A CACHE IS PROSE, AND PROSE GOES STALE. Each entry
    carries a substring of the adjudication it came from, so the block cannot drift
    away from the document that ruled on it without this going red."""
    import numpy as np
    z = _npz()
    if "case__prompt_defects" not in z.files:
        pytest.skip("no prompt-defect block in this cache")
    doc = CH12 / "case" / "adjudication.md"
    if not doc.exists():
        pytest.skip("adjudication.md not present")
    text = doc.read_text()
    entries = json.loads(str(np.asarray(z["case__prompt_defects"])))
    assert entries, "the block is empty"
    for e in entries:
        for field in ("check", "defect", "ruling", "who_it_fails", "fix_owed",
                      "evidence"):
            assert e.get(field), f"{e.get('check')}: missing {field}"
        assert e["evidence"] in text, (
            f"{e['check']}: the evidence quoted from the adjudication "
            f"({e['evidence']!r}) is not in {doc.name} any more")


# ---------------------------------------------------------------------------
# RW2-R14 (2026-09-22): the human second grader is dropped from the design.
# ---------------------------------------------------------------------------
HEADLINE_SNAPSHOT = Path(__file__).resolve().parent / "snapshots" / "12_ab_headline_keys.json"


def test_no_human_agreement_key_and_the_rest_of_the_headline_set_is_unchanged():
    """THE HUMAN SLOT IS RETIRED, NOT HIDDEN. This study has no human second
    grader, so no `human_agreement_rate` key may come back as a placeholder, and
    the retirement must not have taken anything else with it: the published
    headline key names are held to a committed snapshot. A deliberate key change
    updates the snapshot in the same commit, with the ruling that allowed it."""
    z = _npz()
    assert not [k for k in z.files if "human_agreement" in k]
    assert not [k for k in _prov()["headline_numbers"] if "human_agreement" in k]
    snap = json.loads(HEADLINE_SNAPSHOT.read_text())["headline_keys"]
    now = sorted(k for k in z.files if k.startswith("headline__"))
    assert now == snap, (
        f"headline key set moved. added={sorted(set(now) - set(snap))} "
        f"removed={sorted(set(snap) - set(now))}")


def test_the_scorer_writes_no_human_slot():
    """New judgement records carry no `scores_human` field. Records committed
    before RW2-R14 still carry `scores_human: null`; they are frozen inputs, left
    on disk untouched, and nothing in the emitter reads the field."""
    src = (CH12 / "12_ab_score.py").read_text()
    assert '"scores_human"' not in src
    assert "scores_human" not in (CH12 / "12_ab_stats.py").read_text()


def test_the_run_provenance_is_read_off_the_transcripts_not_the_emit_environment():
    """`run_date`, the date in `span` and `cli_versions` describe the CALLS. A
    pure re-aggregation (no call made) must not restamp them with the emit date
    or whatever CLI happens to be installed at emit time."""
    z = _npz()
    tx = [json.loads(p.read_text()) for p in sorted(RUNS.glob("*.json"))]
    tx = [t for t in tx if isinstance(t, dict) and "started_at" in t]
    dates = sorted({str(t["started_at"])[:10] for t in tx})
    want = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
    assert str(z["run_date"]) == want
    assert f"all made on {want}." in str(z["span"])
    cli = json.loads(str(z["cli_versions"]))
    for m in ("claude", "kimi"):
        assert {str(t["cli_version"]) for t in tx if t["model"] == m} == {cli[m]}
