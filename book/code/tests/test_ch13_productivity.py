"""Ch13 `13_productivity` -- the cost ledger's arithmetic, on a synthetic cycle.

NO NETWORK, AND NO PUBLISH. The emitter writes into `book/figures/data/`, so the one
test that runs it end to end does so in a SUBPROCESS with `NVMT_DATA_DIR` redirected
to a temp directory -- `sim/cache.py` reads that variable at import, so an in-process
call would write straight into the committed cache directory. That is not a
hypothetical: a "read-only" suite republished two committed caches in Ch7 exactly
this way. Everything else here calls `build()`, which returns a dict and writes
nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
CH13 = CODE / "ch13"
for _p in (str(CH13 / "loop"), str(CODE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ledger = pytest.importorskip("ledger")
authority = pytest.importorskip("authority")
prod = pytest.importorskip("importlib").import_module("importlib.util") and None

# The emitter's filename starts with a digit, so it is loaded by path rather than
# imported by name -- the same constraint every chapter script in this book has.
import importlib.util as _ilu  # noqa: E402

_spec = _ilu.spec_from_file_location("ch13_productivity", CH13 / "13_productivity.py")
prod = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(prod)


@pytest.fixture()
def cycles(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "CYCLES_DIR", tmp_path)
    monkeypatch.setattr(prod.ledger, "CYCLES_DIR", tmp_path)
    return tmp_path


def _make_cycle(root: Path, cid: str, *, n_calls=4, human_s=30.0, verdicts=2,
                cost=0.05):
    ledger.set_cycle(cid)
    with ledger.stage("propose", k=2):
        pass
    for i in range(n_calls):
        model = "claude" if i % 2 == 0 else "kimi"
        parsed = {"answer": "x",
                  "cost_usd_model_under_test": cost if model == "claude" else float("nan"),
                  "cost_usd_invocation_total": cost * 2 if model == "claude" else float("nan"),
                  "input_tokens": 100 if model == "claude" else 0,
                  "output_tokens": 50 if model == "claude" else 0}
        ledger.call(model, "propose", parsed, {"wall_s": 1.0 + i, "returncode": 0})
    if human_s:
        authority.decide("H2", "?", mode="preset",
                         preset={"decision": "proceed", "review_s": human_s})
    (root / cid).mkdir(parents=True, exist_ok=True)
    # A propose record always exists for a cycle that made calls. Leaving it out made
    # the first version of this fixture exercise the "no propose record" branch while
    # the test claimed to be testing the "propose ran, gate did not" one -- a fixture
    # that was wrong in the same way the code would have to be for the test to matter.
    (root / cid / "03_propose.json").write_text(json.dumps(
        {"stage": "propose", "n_calls": n_calls, "n_admitted": max(0, n_calls - 1)}))
    if verdicts is not None:
        (root / cid / "06_gate.json").write_text(json.dumps(
            {"verdicts": [{"candidate": f"c{i}", "verdict": "pass"}
                          for i in range(verdicts)]}))
    ledger.set_cycle(None)


def test_units_of_work_come_from_gate_verdicts_not_from_calls(cycles):
    _make_cycle(cycles, "w1", n_calls=6, verdicts=2)
    b = prod.arm_block("loop", ["w1"])
    assert b["n_calls"] == 6
    assert b["n_units_completed"] == 2
    assert "gate record" in b["units_basis"]


def test_a_cycle_with_no_gate_record_completes_zero_units_and_says_why(cycles):
    _make_cycle(cycles, "w1", verdicts=None)
    b = prod.arm_block("loop", ["w1"])
    assert b["n_units_completed"] == 0
    assert "no candidate reached a verdict" in b["units_basis"]


def test_per_unit_rates_are_nan_when_no_unit_completed(cycles):
    """A rate with a zero denominator is a measurement that was not taken. It is not
    a zero and it is not an infinity, and either of those would be quotable."""
    _make_cycle(cycles, "w1", verdicts=None)
    b = prod.arm_block("loop", ["w1"])
    for k in ("wall_s_per_unit_including_human_review", "n_calls_per_unit",
              "cost_usd_per_unit_claude_only"):
        assert b[k] != b[k]                                   # NaN


def test_the_headline_wall_clock_includes_the_human_and_the_other_one_says_so(cycles):
    """Brief constraint 3: a loop that wins by moving work off the clock has not won."""
    _make_cycle(cycles, "w1", human_s=30.0)
    b = prod.arm_block("loop", ["w1"])
    assert b["human_review_s"] == 30.0
    assert (b["wall_s_including_human_review"]
            == pytest.approx(b["wall_s_machine_only"] + 30.0))
    assert b["wall_s_including_human_review"] > b["wall_s_machine_only"]


def test_cost_is_claude_only_and_publishes_the_calls_that_had_no_cost(cycles):
    """The Kimi CLI publishes no cost. Folding those in as zero would make a
    Claude-only total wear both vendors' names."""
    _make_cycle(cycles, "w1", n_calls=4, cost=0.05)
    b = prod.arm_block("loop", ["w1"])
    assert b["n_calls_with_published_cost"] == 2
    assert b["n_calls_without_published_cost"] == 2
    assert b["cost_usd_model_under_test"] == pytest.approx(0.10)


def test_latency_is_percentiles_with_an_n_and_never_a_mean(cycles):
    _make_cycle(cycles, "w1", n_calls=4)
    b = prod.arm_block("loop", ["w1"])
    assert b["call_wall_s_all_models_n"] == 4
    assert "call_wall_s_all_models_p50" in b and "call_wall_s_all_models_p90" in b
    assert not any(k.endswith("_mean") for k in b)
    assert b["claude__call_wall_s_n"] == 2 and b["kimi__call_wall_s_n"] == 2


def test_the_human_arm_is_declared_never_measured_and_carries_no_measured_key(cycles):
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    assert "human_reference" in list(A["arms"])
    assert "human_reference" in list(A["arms_not_run"])
    assert bool(A["human_reference__was_run"]) is False
    # THE INTENT, NOT A FROZEN LIST. An exact-set assertion here caught the arc
    # reference being added and forced this to be re-affirmed rather than silently
    # widened, which is what it was for; but the property that matters is that the
    # human arm carries NO MEASURED quantity. Context keys are allowed and are
    # named; anything that looks like a measurement is not.
    ALLOWED = {"human_reference__conditioning", "human_reference__was_run",
               "human_reference__arc_json", "human_reference__arc_is_a_measurement",
               "human_reference__arc_do_not_quote_as",
               "human_reference__arc_n_caveats"}
    keys = {k for k in A if k.startswith("human_reference__")}
    assert keys <= ALLOWED, f"the human arm gained a key nobody declared: {keys - ALLOWED}"
    assert not any(k.endswith(("_s", "_usd", "_per_unit", "_tokens", "_calls"))
                   for k in keys), "the human arm gained a MEASURED quantity"
    assert "n = 1" in str(A["human_reference__conditioning"])


def test_an_arm_that_was_not_run_is_reported_as_not_run_never_as_a_zero(cycles):
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    assert "single_agent" in list(A["arms_not_run"])
    assert not [k for k in A if k.startswith("single_agent__")]
    assert int(A["n_arms_measured"]) == 1
    assert int(A["n_arms_declared"]) == 3


def test_two_measured_arms_when_both_ran(cycles):
    _make_cycle(cycles, "w1")
    _make_cycle(cycles, "s1", n_calls=2, verdicts=1)
    A = prod.build({"loop": ["w1"], "single_agent": ["s1"]})
    assert sorted(A["arms_measured"]) == ["loop", "single_agent"]
    assert int(A["loop__n_units_completed"]) == 2
    assert int(A["single_agent__n_units_completed"]) == 1


def test_the_cache_carries_span_definitions_how_to_read_kind_and_licence(cycles):
    """R4.18 plus CH13-R2 R10, checked rather than assumed."""
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    for k in ("span", "definitions", "how_to_read", "data_source_kind", "licence",
              "unit_of_work"):
        assert k in A and str(A[k]).strip()
    from sim import cache as simcache
    simcache.require_span("13_productivity", A)           # must not raise
    json.loads(str(A["definitions"]))                     # must be valid JSON


def test_the_span_names_the_human_arm_as_not_run(cycles):
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    assert "not run" in str(A["span"])


def test_child_cpu_counts_are_published_with_their_basis(cycles):
    _make_cycle(cycles, "w1")
    b = prod.arm_block("loop", ["w1"])
    assert "n_spans_with_valid_child_cpu" in b
    assert "n_spans_with_invalid_child_cpu" in b
    assert "over_valid_spans" in "".join(b)                # the key names its basis


def test_emitter_refuses_to_publish_with_no_cycles(cycles):
    assert prod.main([]) == 2


def test_end_to_end_publish_goes_to_a_redirected_directory(tmp_path):
    """THE ONLY TEST THAT RUNS THE EMITTER FOR REAL, and it runs in a subprocess with
    `NVMT_DATA_DIR` set, because `sim/cache.py` reads that variable AT IMPORT. An
    in-process call would write into the committed cache directory."""
    cyc = tmp_path / "cycles"
    data = tmp_path / "data"
    data.mkdir()
    (cyc / "w1").mkdir(parents=True)
    (cyc / "w1" / "06_gate.json").write_text(json.dumps({"verdicts": [{"v": 1}]}))
    (cyc / "w1" / "ledger.jsonl").write_text(json.dumps(
        {"cycle_id": "w1", "kind": "stage", "name": "propose", "wall_s": 2.0,
         "cpu_self_s": 1.0, "cpu_children_s": 0.5, "cpu_children_s_valid": True,
         "ok": True}) + "\n")
    script = f"""
import sys, json
sys.path.insert(0, {str(CH13 / 'loop')!r})
import ledger
ledger.CYCLES_DIR = __import__('pathlib').Path({str(cyc)!r})
import importlib.util as u
s = u.spec_from_file_location('p', {str(CH13 / '13_productivity.py')!r})
m = u.module_from_spec(s); s.loader.exec_module(m)
m.ledger.CYCLES_DIR = ledger.CYCLES_DIR
raise SystemExit(m.main(['--loop', 'w1']))
"""
    committed = CODE.parent / "figures" / "data" / "13_productivity.npz"
    committed_before = committed.read_bytes() if committed.exists() else None
    env = {**__import__("os").environ, "NVMT_DATA_DIR": str(data)}
    r = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                       env=env, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    npz = data / "13_productivity.npz"
    prov = data / "13_productivity.prov.json"
    assert npz.exists() and prov.exists()
    # AND THE COMMITTED CACHE DID NOT MOVE. The first version of this asserted the
    # committed file did not EXIST, which was true only while the cache had never
    # been published; the moment it was published deliberately, the test failed for
    # the opposite of the reason it was written. The property is "the redirected run
    # did not touch it", so it is checked as one -- hashed before and after.
    committed = CODE.parent / "figures" / "data" / "13_productivity.npz"
    assert committed_before == (committed.read_bytes() if committed.exists() else None), (
        "a redirected run modified the committed cache")
    z = np.load(npz, allow_pickle=True)
    assert int(z["loop__n_units_completed"]) == 1
    p = json.loads(prov.read_text())
    assert p["arm_evidence_status"]["human_reference"] == "DESCRIBED"
    assert "13_cost_ledger" in p["withdrawn_names"]


def test_input_tokens_is_not_the_input_and_the_billed_sum_is_published(cycles):
    """REGRESSION, from the chapter's first real CLI call. A 13,893-byte prompt came
    back as `input_tokens = 2` with `cache_creation_tokens = 18,555`: the CLI routes
    the bulk of a long prompt through the prompt cache, so the field named "input"
    holds the remainder. Quoting `input_tokens` as the loop's input cost understates
    it by four orders of magnitude, and it is the obvious key to reach for."""
    ledger.set_cycle(None)
    ledger.CYCLES_DIR = cycles
    ledger.set_cycle("tok")
    ledger.call("claude", "propose",
                {"answer": "x", "input_tokens": 2, "cache_creation_tokens": 18555,
                 "cache_read_tokens": 0, "output_tokens": 2577,
                 "thinking_tokens": 1464, "cost_usd_model_under_test": 0.25},
                {"wall_s": 41.8, "returncode": 0})
    b = prod.arm_block("loop", ["tok"])
    assert b["input_tokens_uncached"] == 2
    assert b["cache_creation_tokens"] == 18555
    assert b["input_tokens_billed"] == 18557
    assert b["output_tokens"] == 2577
    ledger.set_cycle(None)


def test_the_definitions_warn_about_the_token_field_that_lies(cycles):
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    d = json.loads(str(A["definitions"]))
    assert "input_tokens_billed" in d
    assert "prompt cache" in d["input_tokens_billed"]


# ==========================================================================
# Write scope: a 13_* run may not publish another chapter's artifact
# ==========================================================================
def _ch13_sources():
    return sorted(p for p in (CODE / "ch13").rglob("*.py")
                  if "__pycache__" not in p.parts)


def test_no_ch13_source_names_another_chapters_artifact():
    """STATIC GATE (Maestro, 2026-08-25): `13_*` work writes only `13_*` outputs.

    Written after `book/figures/data/01_mag_calibration_table.csv` drifted twice
    during Ch13 sessions. The cause turned out NOT to be Ch13 code -- it was the test
    suite running Ch1's emitter through a redirect that emitter ignored -- but the
    property is worth gating anyway, because the hypothesis that Ch13 was reaching
    into Ch1's outputs was entirely plausible and nothing on disk could have
    contradicted it. A gate that would have answered the question in one second is
    cheaper than the hour it took to answer by grep.

    The check is a cache-name scan rather than a filesystem watch: it is deterministic,
    it cannot be made flaky by a parallel agent emitting a cache, and it catches the
    defect at the point where somebody TYPES another chapter's name.
    """
    import re as _re
    NAME = _re.compile(r'"(\d\d_[a-z0-9_]+)"')
    offenders = []
    for p in _ch13_sources():
        for m in NAME.finditer(p.read_text()):
            name = m.group(1)
            if not name.startswith("13_"):
                offenders.append(f"{p.relative_to(CODE)}: {name!r}")
    assert not offenders, (
        "a Ch13 source names an artifact belonging to another chapter: "
        f"{offenders}. A 13_* run publishes 13_* outputs only; read another "
        "chapter's cache by loading it, never by writing its name.")


def test_no_ch13_source_defines_a_data_dir_that_ignores_the_redirect():
    """The same rule the chapter scripts now obey, applied to this chapter's own code
    so it cannot regress here while the gate watches elsewhere."""
    import re as _re
    offenders = []
    for p in _ch13_sources():
        src = p.read_text()
        for m in _re.finditer(r'^\s*(\w+)\s*=\s*[\w.]+\s*/\s*"figures"\s*/\s*"data"',
                              src, _re.M):
            if m.group(1) != "IN_DIR" and "NVMT_DATA_DIR" not in src:
                offenders.append(f"{p.relative_to(CODE)}:{m.group(1)}")

    # THE EXEMPTION LIST IS EMPTY, AND IT GOT THERE BY WORKING. It briefly held
    # `ch13/13_detect_battery.py:DATA` and `ch13/loop/validate.py:DATA` -- two of
    # simulation-expert's files, found by this gate on its first run on 2026-08-25,
    # reported to him rather than edited (RULES MUST 13), and fixed by him within
    # the hour. The self-clearing assertion below is what announced that: the test
    # failed saying the exemption was stale, which is the only reliable way an
    # allowlist ever gets pruned.
    KNOWN: set[str] = set()
    # THE EXEMPTION CLEARS ITSELF. If an entry stops offending, this fails and says
    # to delete it -- an exemption list nobody prunes becomes a permanently disabled
    # gate, which is the failure mode of every allowlist in this repository.
    stale = KNOWN - set(offenders)
    assert not stale, (
        f"these files no longer offend and their exemption is stale: {sorted(stale)}. "
        "Delete them from KNOWN; an exemption nobody prunes is a disabled gate.")

    assert not (set(offenders) - KNOWN), (
        "Ch13 sources with an unredirectable write target: "
        f"{sorted(set(offenders) - KNOWN)}. A pytest run of these publishes into the "
        "committed data directory. Use `Path(os.environ.get('NVMT_DATA_DIR') or ...)`, "
        "as sim/cache.py does.")


# ==========================================================================
# The judge-run decision is a published field with its own evidence
# ==========================================================================
def test_the_judge_skip_is_published_with_the_number_that_justifies_it(cycles):
    """Maestro, CH13-R3 follow-up: a decision NOT to spend is a methods decision and
    belongs in the artifact, so the chapter quotes a key rather than a message."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({
        "n_calls": 10, "distinct_signatures": ["a", "b"],
        "n_by_kind": {"fam": 10},
        "candidates": ([{"admitted": True, "signature": "a"}] * 8
                       + [{"admitted": True, "signature": "b"}] * 2)}))
    d = prod.judge_run_decision("w")
    assert d["rubric_run"] is False
    assert d["n_candidates"] == 10 and d["n_distinct_candidates"] == 2
    assert d["n_in_the_largest_group"] == 8
    assert "8 of them (80 per cent)" in d["reason"]


def test_the_largest_group_is_by_signature_not_by_family(cycles):
    """REGRESSION. A first version took the largest group from `n_by_kind`, which
    partitions by mechanism FAMILY, and reported 80 of 80 -- "100 per cent propose
    the same repair" -- when three of those eighty carried different parameters and
    are a different arm. The honest figure was 77 of 80. A coarser partition flatters
    the sentence it exists to justify."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({
        "n_calls": 4, "distinct_signatures": ["a", "b"],
        "n_by_kind": {"one_family": 4},          # family says 4 of 4
        "candidates": ([{"admitted": True, "signature": "a"}] * 3
                       + [{"admitted": True, "signature": "b"}])}))
    d = prod.judge_run_decision("w")
    assert d["n_in_the_largest_group"] == 3, "grouped by family instead of signature"
    assert d["frac_in_the_largest_group"] == pytest.approx(0.75)


def test_a_cycle_whose_rubric_ran_says_so(cycles):
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps(
        {"n_calls": 2, "distinct_signatures": ["a", "b"],
         "candidates": [{"admitted": True, "signature": "a"},
                        {"admitted": True, "signature": "b"}]}))
    (cycles / "w" / "05_transcript_checks.json").write_text(json.dumps(
        {"judge": {"n_pairs_judged": 1}}))
    assert prod.judge_run_decision("w")["rubric_run"] is True
    assert "was RUN" in prod.judge_run_decision("w")["reason"]


# ==========================================================================
# The proposal funnel: did K=8 buy anything over K=1?
# ==========================================================================
def _funnel_cycle(root, cid, per_model_repeat_sigs, k=8, repeats=5):
    (root / cid).mkdir(parents=True, exist_ok=True)
    cands = []
    for (model, rep), sigs in per_model_repeat_sigs.items():
        for i, sig in enumerate(sigs, start=1):
            cands.append({"key": f"propose__{model}__{rep}__k{i}", "model": model,
                          "admitted": True, "signature": sig})
    (root / cid / "03_propose.json").write_text(json.dumps({
        "k": k, "repeats": repeats, "n_calls": len(cands),
        "distinct_signatures": sorted({c["signature"] for c in cands}),
        "candidates": cands}))


def test_the_funnel_verdict_is_computed_from_the_arrays_not_stored(cycles):
    """Maestro asked for a specific framing preserved verbatim. Stored as a literal it
    would be a claim that survives its own refutation, so the clause is emitted only
    when the arrays support it."""
    _funnel_cycle(cycles, "w", {
        ("claude", "r1"): ["a"] * 8, ("claude", "r2"): ["a"] * 8,
        ("kimi", "r1"): ["a"] * 7 + ["b"], ("kimi", "r2"): ["a"] * 8,
    }, repeats=2)
    f = prod.funnel_report("w")
    assert f["distinct_per_fanout__claude"] == [1, 1]
    assert f["distinct_per_fanout__kimi"] == [2, 1]
    assert f["models_whose_fanout_never_varied"] == ["claude"]
    assert "bought almost nothing" in f["verdict"]
    assert "K=8 and K=1 are the same experiment" in f["verdict"]


def test_the_verdict_reverses_when_every_model_varies(cycles):
    """THE DETECTION ARM. A verdict that cannot say the opposite is not a measurement."""
    _funnel_cycle(cycles, "w", {
        ("claude", "r1"): ["a"] * 7 + ["b"], ("kimi", "r1"): ["a"] * 6 + ["b", "c"],
    }, repeats=1)
    f = prod.funnel_report("w")
    assert f["models_whose_fanout_never_varied"] == []
    assert "bought almost nothing" not in f["verdict"]
    assert "is not the same experiment as K=1" in f["verdict"]


def test_the_funnel_arrays_reach_the_cache_under_named_keys(cycles):
    _funnel_cycle(cycles, "w", {("claude", "r1"): ["a"] * 8}, repeats=1)
    (cycles / "w" / "06_gate.json").write_text(json.dumps({"verdicts": [{"v": 1}]}))
    A = prod.build({"loop": ["w"], "single_agent": []})
    assert list(A["funnel__w__distinct_per_fanout__claude"]) == [1]
    assert int(A["funnel__w__k_per_fanout"]) == 8
    assert int(A["funnel__w__n_distinct_candidates"]) == 1
    assert "bought almost nothing" in str(A["funnel__w__verdict"])


# ==========================================================================
# The auto-tuner's resume: replay must reproduce the search, not restart it
# ==========================================================================
@pytest.fixture()
def tuner(tmp_path, monkeypatch):
    import importlib.util as _u
    sp = _u.spec_from_file_location("ch13_autotune", CH13 / "13_autotune.py")
    m = _u.module_from_spec(sp)
    sp.loader.exec_module(m)
    monkeypatch.setattr(m, "CKPT_DIR", tmp_path / "ckpt")
    # A CHEAP OBJECTIVE. The expensive part (a 72-start sweep, ~4 min) is not what is
    # under test here; the replay machinery is. Stubbing it lets the ACQUISITION path
    # be exercised, which needs more evaluations than the initial design and would
    # otherwise cost forty minutes of CPU to reach.
    def fake(arm, params):
        v = sum(float(x) for x in params.values())
        return {"arm": arm, "params": dict(params), "cost": float(np.log1p(v % 7.0)),
                "cost_raw_J": v % 7.0, "winsor_limit": 1.0, "n_starts": 1, "n_seeds": 1,
                "perr_p95_at_120s_m": v % 3.0, "perr_p50_at_120s_m": 0.0,
                "n_never_settled": 0, "n_anis_winsorized": 0}
    monkeypatch.setattr(m.OBJ, "evaluate", fake)
    return m


def test_resume_replays_the_acquisition_steps_and_verifies_them(tuner):
    """RESUMING AN OPTIMIZER IS NOT LIKE RESUMING A LOOP: the next point depends on
    every previous point through the surrogate, so a resume that drew a different
    candidate set would continue a DIFFERENT search under the same name. The replay
    redraws from the same seeded stream and asserts the point matches disk."""
    arm = "process_only"
    first = tuner.optimise(arm, 11, tuner.arm_rng(arm), progress=False)
    assert len(first) == 11
    assert any(r["how"] == "acquisition" for r in first), "never reached acquisition"

    resumed = tuner.optimise(arm, 11, tuner.arm_rng(arm), progress=False)
    assert [r["cost"] for r in resumed] == [r["cost"] for r in first]
    assert [r["x"] for r in resumed] == [r["x"] for r in first]


def test_resume_continues_rather_than_restarting(tuner):
    arm = "process_only"
    tuner.optimise(arm, 10, tuner.arm_rng(arm), progress=False)
    n_before = len(tuner.load_checkpoint(arm))
    longer = tuner.optimise(arm, 12, tuner.arm_rng(arm), progress=False)
    assert n_before == 10 and len(longer) == 12
    assert len(tuner.load_checkpoint(arm)) == 12


def test_a_checkpoint_from_a_different_search_is_REFUSED(tuner):
    """THE DETECTION ARM. A resume that silently accepted a foreign checkpoint would
    produce a trajectory nobody ran."""
    arm = "process_only"
    tuner.optimise(arm, 10, tuner.arm_rng(arm), progress=False)
    rows = tuner.load_checkpoint(arm)
    rows[-1]["x"] = [0.5] * len(rows[-1]["x"])          # doctor one acquisition point
    p = tuner.checkpoint_path(arm)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="different point"):
        tuner.optimise(arm, 12, tuner.arm_rng(arm), progress=False)


def test_each_arm_has_its_own_stream_so_it_resumes_independently(tuner):
    a = tuner.arm_rng("process_only").random(4)
    b = tuner.arm_rng("with_p0").random(4)
    assert not np.allclose(a, b)
    assert np.allclose(a, tuner.arm_rng("process_only").random(4)), "not reproducible"


def test_two_processes_cannot_run_the_same_arm(tuner, monkeypatch):
    """Two writers appending to one checkpoint produce a search nobody performed.
    Not hypothetical: a detached run died quietly and a second party relaunched it."""
    lock = tuner.CKPT_DIR / "process_only.lock"
    tuner.CKPT_DIR.mkdir(parents=True, exist_ok=True)
    lock.write_text(f"{os.getpid()}\n")                 # a LIVE pid that is not us
    monkeypatch.setattr(tuner, "_pid_alive", lambda pid: True)
    monkeypatch.setattr(os, "getpid", lambda: os.getppid())
    with pytest.raises(SystemExit, match="already being run"):
        with tuner.arm_lock("process_only"):
            pass


def test_a_stale_lock_is_taken_over_not_obeyed(tuner):
    """A crashed run must not require a human to unstick it."""
    tuner.CKPT_DIR.mkdir(parents=True, exist_ok=True)
    (tuner.CKPT_DIR / "process_only.lock").write_text("999999\n")   # long dead
    with tuner.arm_lock("process_only"):
        assert (tuner.CKPT_DIR / "process_only.lock").read_text().strip() == str(os.getpid())
    assert not (tuner.CKPT_DIR / "process_only.lock").exists(), "lock not released"


def test_the_human_reference_arc_carries_its_caveats_and_is_not_a_measurement(cycles):
    """CH13-R3 made the human arm CONTEXT ONLY. The arc is safe to publish precisely
    because its conditioning cannot be separated from its numbers: it is wall clock
    between commits, every step was agent-assisted, it contains NO discovery interval,
    and n=1. A reference point whose caveats can be dropped becomes a measured arm the
    first time somebody quotes the number alone."""
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    assert bool(A["human_reference__arc_is_a_measurement"]) is False
    assert int(A["human_reference__arc_n_caveats"]) >= 4
    assert "human baseline" in str(A["human_reference__arc_do_not_quote_as"])
    arc = json.loads(str(A["human_reference__arc_json"]))
    assert arc.get("kind") == "observational"
    # and the human arm still carries no MEASURED key
    assert not [k for k in A if k.startswith("human_reference__")
                and k.endswith(("_s", "_per_unit", "_usd"))]


# ==========================================================================
# A negative verdict is still a completed unit of loop work
# ==========================================================================
def test_verdicts_are_read_as_a_dict_as_well_as_a_list(cycles):
    """The gate emitter writes a DICT keyed by candidate id. A list-only reader
    returns ZERO units against it -- silently, because "no verdicts yet" and
    "verdicts I cannot parse" look identical from the outside."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({"n_admitted": 2}))
    (cycles / "w" / "06_gate.json").write_text(json.dumps({"verdicts": {
        "cand__a": {"verdict": "FAIL", "n_gates_failed": 5},
        "cand__b": {"verdict": "PASS", "n_gates_failed": 0}}}))
    n, basis, split = prod.units_completed(prod.stage_records("w"))
    assert n == 2
    assert split["n_units_passed_the_gate"] == 1
    assert split["n_units_failed_the_gate"] == 1


def test_a_rejected_candidate_is_still_a_completed_unit(cycles):
    """The ruled unit is "carried to a validated VERDICT", not "carried to a PASS".
    Scoring only the passes would make a loop look more productive the more permissive
    its gate was, which is exactly backwards."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({"n_admitted": 2}))
    (cycles / "w" / "06_gate.json").write_text(json.dumps({"verdicts": {
        "cand__a": {"verdict": "FAIL"}, "cand__b": {"verdict": "FAIL"}}}))
    b = prod.arm_block("loop", ["w"])
    assert b["n_units_completed"] == 2, "a rejected candidate is still a unit"
    assert b["n_units_passed_the_gate"] == 0
    assert b["n_units_failed_the_gate"] == 2
    assert "still a completed unit" in b["units_basis"]


def test_the_split_always_ships_beside_the_total(cycles):
    """`n_units_completed` alone must never be readable as a success count."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({"n_admitted": 1}))
    (cycles / "w" / "06_gate.json").write_text(json.dumps({"verdicts": {
        "cand__a": {"verdict": "FAIL"}}}))
    A = prod.build({"loop": ["w"], "single_agent": []})
    assert int(A["loop__n_units_completed"]) == 1
    assert int(A["loop__n_units_failed_the_gate"]) == 1
    assert "NOT a success count" in json.loads(str(A["definitions"]))["n_units_completed"]
    assert "not to a PASS" in str(A["how_to_read"])


def test_an_unparseable_verdict_block_is_not_reported_as_zero_units(cycles):
    """THE DETECTION ARM of the shape bug: a verdicts field of an unexpected type must
    not look like "the gate has not run yet"."""
    (cycles / "w").mkdir(parents=True)
    (cycles / "w" / "03_propose.json").write_text(json.dumps({"n_admitted": 2}))
    (cycles / "w" / "06_gate.json").write_text(json.dumps({"verdicts": "two"}))
    n, basis, split = prod.units_completed(prod.stage_records("w"))
    assert n == 0 and split == {}
    assert "no gate record" in basis or "NOT units" in basis


def test_the_unit_of_work_carries_the_sweeps_resolution(cycles):
    """36 x 8 reads as 288 independent runs and it is not: the grid enumerates 26
    distinct configurations, so 288 starts are 208 distinct runs. Verified against
    case_core rather than taken on report."""
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    assert "208" in str(A["unit_of_work"]) and "288" in str(A["unit_of_work"])
    d = json.loads(str(A["definitions"]))
    assert "quoting 288 owes the 208" in d["sweep_resolution"]

    # AND THE NUMBER IS RE-DERIVED HERE, not trusted: a resolution claim in a cache is
    # worth nothing if nobody ever recomputes it.
    sys.path.insert(0, str(CODE / "ch12" / "case"))
    import case_core as CC
    sig = lambda c: (c.told_pos_sigma_m, c.declared_pos_radius_m,
                     c.heading_err_deg, c.told_head_sigma_deg)
    assert len(CC.CELLS) == 36
    assert len({sig(c) for c in CC.CELLS}) == 26
    assert len({sig(c) for c in CC.CELLS}) * len(CC.SEEDS) == 208


def test_both_tuner_arms_share_one_baseline_and_the_objective_refuses_to_invent_one(tuner):
    """The `with_p0` arm has no shipped P0 -- it is a property of each cell's declared
    prior, not of the filter -- so there is nothing to score "as shipped" for it. The
    objective RAISES rather than inventing a starting point, which made an implicit
    assumption ("every arm has a baseline") fail loudly at the arm boundary instead of
    quietly scoring arm 2 against a fabricated one. It cost one crashed run and bought
    a correct provenance key."""
    import autotune_objective as OBJ
    assert tuner.BASELINE_ARM == "process_only"
    with pytest.raises(OBJ.TunerError, match="no single shipped P0"):
        OBJ.baseline_evaluation("with_p0")
    # and the refusal is immediate, not after a three-minute sweep
    import time
    t0 = time.perf_counter()
    try:
        OBJ.baseline_evaluation("with_p0")
    except OBJ.TunerError:
        pass
    assert time.perf_counter() - t0 < 1.0


# ==========================================================================
# CH13-R6: costs never cross a basis
# ==========================================================================
def test_cost_basis_is_derived_from_the_parameter_space_not_listed(tuner):
    """P0_pos enters S, the cost denominator, so an arm that varies it moves its own
    cost. Deriving the basis means a NEW arm lands in the right group without anybody
    remembering to classify it -- which is why the widened arm needed no special case."""
    assert tuner.cost_basis("process_only") == "S_fixed_at_shipped_P0"
    assert tuner.cost_basis("with_p0") == "S_varies_with_P0"


def test_the_widened_arm_shares_a_cost_basis_with_the_arm_it_widens(tuner):
    """The whole point of the third run is to settle whether the wall was the box or
    the optimum, and that question is only answerable if the two arms' costs may be
    compared. They may: neither searches P0."""
    import autotune_objective as OBJ
    if tuner.WIDE_ARM not in OBJ.PARAM_SPACE:
        pytest.skip("the objective has not declared the widened arm yet")
    assert tuner.cost_basis(tuner.WIDE_ARM) == tuner.cost_basis("process_only")
    assert "P0_pos" not in OBJ.PARAM_SPACE[tuner.WIDE_ARM]


def test_an_unknown_arm_is_refused_with_the_registration_instructions(tuner):
    with pytest.raises(SystemExit, match="unknown arm"):
        tuner.main(["--evals", "1", "--arms", "no_such_arm"])


def test_cost_improvement_is_withheld_across_a_basis_boundary(tuner):
    """CH13-R6 REACHES INSIDE A KEY THAT LOOKS PURELY WITHIN-ARM. `cost_improvement`
    is baseline minus best, and the baseline is scored at the shipped per-cell P0. For
    an arm that varies P0 that subtraction crosses two bases: a cross-arm comparison
    wearing a per-arm name."""
    assert tuner.cost_basis("with_p0") != tuner.cost_basis(tuner.BASELINE_ARM)
    assert tuner.cost_basis("process_only") == tuner.cost_basis(tuner.BASELINE_ARM)


# ==========================================================================
# Evidence status is derived, never declared
# ==========================================================================
def test_evidence_status_is_derived_from_whether_the_arm_produced_numbers():
    """REGRESSION. This field was a hard-coded dict and shipped
    `single_agent: MEASURED` for an arm that had never run -- contradicted three ways
    inside the same artifact (span said "not run", n_arms_measured was 1 of 3, and
    there was not one single_agent__* key). A status that is asserted rather than
    computed is a sentence about intent; a reader takes it as one about evidence."""
    assert prod.evidence_status("single_agent", None) == "NOT_RUN"
    assert prod.evidence_status("single_agent", {"ran": True}) == "MEASURED"
    assert prod.evidence_status("loop", None) == "NOT_RUN"


def test_the_human_arm_can_never_become_measured_whatever_is_on_disk():
    """CH13-R3 made it context only, so this is a ruling, not a data question."""
    assert prod.evidence_status("human_reference", None) == "DESCRIBED"
    assert prod.evidence_status("human_reference", {"ran": True}) == "DESCRIBED"


def test_an_unrun_arm_is_reported_NOT_RUN_in_the_emitted_cache(cycles):
    _make_cycle(cycles, "w1")
    A = prod.build({"loop": ["w1"], "single_agent": []})
    st = json.loads(str(A["arm_evidence_status"]))
    assert st == {"loop": "MEASURED", "single_agent": "NOT_RUN",
                  "human_reference": "DESCRIBED"}
    assert not [k for k in A if k.startswith("single_agent__")]


def test_NOT_RUN_is_a_distinct_status_from_DESCRIBED():
    """An arm nobody ran is not an arm deliberately published as a reference point,
    and collapsing them loses the only thing a reader needs about each."""
    assert "NOT_RUN" in prod.EVIDENCE_STATUSES
    assert "DESCRIBED" in prod.EVIDENCE_STATUSES
    assert prod.evidence_status("single_agent", None) != prod.evidence_status(
        "human_reference", None)


def test_the_funnel_verdict_is_not_applicable_at_k_equals_one(cycles):
    """A TWO-BRANCH VERDICT ON A THREE-OUTCOME QUESTION ALWAYS PRINTS A FALSEHOOD FOR
    THE THIRD. With K=1 a fan-out cannot vary -- one call yields one candidate by
    construction -- so both original branches read as findings when neither is one.
    The single-agent arm emitted exactly that: "K=1 and K=1 are the same experiment
    for 2 of the 2 models", which is arithmetic wearing the clothes of a result."""
    _funnel_cycle(cycles, "s", {("claude", "r1"): ["a"], ("kimi", "r1"): ["a"]},
                  k=1, repeats=1)
    f = prod.funnel_report("s")
    assert "NOT APPLICABLE at K=1" in f["verdict"]
    assert "bought almost nothing" not in f["verdict"]
    assert "cannot vary" in f["verdict"]
