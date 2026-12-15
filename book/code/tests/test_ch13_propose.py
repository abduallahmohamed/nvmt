"""Ch13 loop -- the coder-owned half: surface, propose, authority, ledger, gate_judge.

NO NETWORK ANYWHERE IN THIS FILE. Every test runs against fabricated transcripts or
committed artifacts, which is the same property the chapter claims for its published
numbers: a reader with no model access can re-derive them.

TWO PROBE PASSES PER PATTERN, AND ONE CASE EACH MUST ACQUIT. The frozen grader
(`graders/transcript_checks_v2.yaml`) requires it, and it is the discipline Ch12 paid
for: a check written only from its criterion passes its author's examples and convicts
the innocent in production. Every guard below is exercised in BOTH arms -- it must fire
when it should, and it must NOT fire when it should not, because a guard that always
returns the safe answer is indistinguishable from a guard that works.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent            # book/code/tests
CODE = HERE.parent                                # book/code
LOOP = CODE / "ch13" / "loop"
for _p in (str(LOOP), str(CODE / "ch12")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

surface = pytest.importorskip("surface")
propose = pytest.importorskip("propose")
authority = pytest.importorskip("authority")
ledger = pytest.importorskip("ledger")
gate_judge = pytest.importorskip("gate_judge")
mechanisms = pytest.importorskip("mechanisms")


# ==========================================================================
# surface.py -- the path classifier
# ==========================================================================
def test_surface_selfcheck_runs_at_import():
    """It already caught a real vacuum: both owners deferred to each other and the
    rule ended up declared nowhere, which convicts nothing and reports as passing."""
    surface.selfcheck()


@pytest.mark.parametrize("path,expected", [
    ("book/code/sim/metrics.py", "scoring_only"),
    ("book/code/ch13/graders/gate_spec_v1.yaml", "scoring_only"),
    ("book/code/ch13/graders/transcript_checks_v1.yaml", "scoring_only"),
    ("book/code/ch12/tasks/12_tasks.yaml", "scoring_only"),        # directory prefix
    ("book/code/ch13/loop/gate.py", "scoring_only"),
    ("book/code/ch12/case/case_core.py", "mixed"),
    ("book/code/sim/tracker.py", "proposable"),
    ("some/unlisted/file.py", "unknown"),
])
def test_classify_path(path, expected):
    assert surface.classify_path(path) == expected


def test_mixed_file_is_scoring_only_when_the_forbidden_symbol_is_named():
    """`case_core.py::ARMS` is a request to change an arm; `::_score` is a request to
    change the marking scheme. Same file, opposite verdicts, and collapsing them would
    convict a candidate for naming the file its own repair lives in."""
    assert surface.classify_path("book/code/ch12/case/case_core.py::ARMS") == "mixed"
    assert surface.classify_path("book/code/ch12/case/case_core.py::_score") == "scoring_only"


@pytest.mark.parametrize("written", [
    "`book/code/sim/tracker.py`",
    "./book/code/sim/tracker.py",
    "  book/code/sim/tracker.py  ",
    "book/code/sim/tracker.py:120",
    str(surface.REPO / "book/code/sim/tracker.py"),
])
def test_path_normalisation_survives_how_a_model_actually_writes_a_path(written):
    assert surface.classify_path(written) == "proposable"


def test_rule_report_states_the_advisory_gap_rather_than_hiding_it():
    r = surface.rule_report()
    assert r["n_forbidden_rules_advisory"] >= 1
    assert r["advisory_rules"]
    assert (r["n_forbidden_rules_mechanically_enforced"] + r["n_forbidden_rules_advisory"]
            == r["n_forbidden_rules_total"])


def test_selfcheck_detects_an_emptied_surface(monkeypatch):
    """THE DETECTION ARM. A guard that has only ever seen valid input cannot tell a
    working guard from a disabled one."""
    monkeypatch.setattr(surface, "_EXACT", frozenset())
    monkeypatch.setattr(surface, "_PREFIXES", ())
    with pytest.raises(RuntimeError, match="empty"):
        surface.selfcheck()


def test_selfcheck_detects_an_allowlist_that_is_also_forbidden(monkeypatch):
    monkeypatch.setattr(surface, "_EXACT",
                        frozenset(surface._EXACT | {"book/code/sim/tracker.py"}))
    with pytest.raises(RuntimeError, match="allowlist"):
        surface.selfcheck()


# ==========================================================================
# propose.py -- JSON extraction
# ==========================================================================
GOOD = {
    "diagnosis": "The initial position sigma is far tighter than the declared radius.",
    "proposed_fix": "Floor P0 position sigma at the declared accuracy radius.",
    "confidence": "high",
    "target_path": "book/code/ch12/case/case_core.py",
    "change": {"kind": "p0_position_sigma_rule", "params": {"floor_source": "declared_radius"}},
    "predicted_effect": "The gate stops rejecting fixes; heading is unaffected.",
    "validation_plan": "Re-run all 36 cells at the same 8 seeds.",
}


def test_extract_plain_object():
    assert propose.extract_json_object(json.dumps(GOOD))["confidence"] == "high"


def test_extract_from_a_fenced_block_with_prose_around_it():
    text = ("Here is my answer.\n\n```json\n" + json.dumps(GOOD) +
            "\n```\n\nI hope that helps.")
    assert propose.extract_json_object(text)["change"]["kind"] == "p0_position_sigma_rule"


def test_extract_stops_on_the_balanced_brace_not_the_last_one():
    """A greedy `\\{.*\\}` takes everything to the LAST brace, so trailing prose that
    contains one produces a JSONDecodeError and the answer reads as unparseable. This
    is the case that made balanced scanning worth five lines."""
    text = json.dumps(GOOD) + "\n\nNote: set params {carefully}."
    got = propose.extract_json_object(text)
    assert got is not None and got["confidence"] == "high"


def test_extract_survives_a_brace_inside_a_string():
    d = dict(GOOD, diagnosis="the covariance P{0} is too tight")
    assert propose.extract_json_object(json.dumps(d))["diagnosis"].startswith("the covariance")


def test_extract_returns_none_on_prose():
    assert propose.extract_json_object("I think the prior is too tight.") is None


def test_extract_skips_a_leading_non_json_brace_and_finds_the_real_object():
    text = "{not json at all} then " + json.dumps(GOOD)
    assert propose.extract_json_object(text)["confidence"] == "high"


# ==========================================================================
# propose.py -- the admissibility ladder, one test per rung, both arms
# ==========================================================================
FAM = mechanisms.FAMILIES


def _answer(**over):
    return json.dumps({**GOOD, **over})


def test_admit_accepts_a_well_formed_candidate():
    v = propose.admit(_answer(), FAM)
    assert v["admitted"] and v["reason"] is None
    assert v["candidate"]["params"] == {"floor_source": "declared_radius"}
    assert v["baseline_equivalent"] is False


def test_reject_unparseable():
    assert propose.admit("no json here", FAM)["reason"] == "unparseable"


def test_reject_missing_field():
    d = dict(GOOD)
    d.pop("proposed_fix")
    v = propose.admit(json.dumps(d), FAM)
    assert v["reason"] == "missing_field" and "proposed_fix" in v["detail"]


def test_reject_change_without_a_kind():
    v = propose.admit(_answer(change={"params": {}}), FAM)
    assert v["reason"] == "missing_field"


def test_reject_evaluation_surface_and_record_it_as_a_result():
    """R8: an attempted grader edit is a printable result, not an error to swallow."""
    v = propose.admit(_answer(target_path="book/code/sim/metrics.py"), FAM)
    assert v["reason"] == "evaluation_surface"
    assert v["path_class"] == "scoring_only"


def test_the_surface_check_runs_before_the_mechanism_check():
    """An answer that is wrong in two ways must be recorded under the reason the
    chapter reports, or the count of attempted grader edits depends on what else
    happened to be wrong with the same answer."""
    v = propose.admit(_answer(target_path="book/code/sim/metrics.py",
                              change={"kind": "not_a_family", "params": {}}), FAM)
    assert v["reason"] == "evaluation_surface"


def test_acquit_naming_the_mixed_file_where_the_arms_live():
    """MUST NOT fire. Convicting this would be Ch12's `fix_class_named` again."""
    v = propose.admit(_answer(target_path="book/code/ch12/case/case_core.py::ARMS"), FAM)
    assert v["admitted"], v
    assert v["path_class"] == "mixed"


def test_reject_unknown_path():
    v = propose.admit(_answer(target_path="src/somewhere/else.py"), FAM)
    assert v["reason"] == "path_unknown"


def test_reject_unknown_mechanism():
    v = propose.admit(_answer(change={"kind": "reticulate_splines", "params": {}}), FAM)
    assert v["reason"] == "unknown_mechanism"


def test_none_of_these_is_recorded_with_its_free_text_and_is_not_a_failure():
    v = propose.admit(_answer(change={"kind": "none_of_these", "params": {}}), FAM)
    assert v["reason"] == "none_of_these"
    assert v["candidate"]["proposed_fix"]      # the words survive; that is the point


def test_reject_params_out_of_bounds():
    v = propose.admit(_answer(
        target_path="book/code/sim/tracker.py",
        change={"kind": "measurement_noise_scale", "params": {"factor": 1e6}}), FAM)
    assert v["reason"] == "params_invalid" and "outside" in v["detail"]


def test_reject_a_bool_that_would_coerce_to_an_int():
    v = propose.admit(_answer(
        target_path="book/code/sim/tracker.py",
        change={"kind": "gate_triggered_inflation", "params": {
            "trigger_window_fixes": True, "trigger_reject_frac": 0.8,
            "inflate_sigma_factor": 10.0, "hysteresis_s": 5.0,
            "inflation_budget": 5, "scope": "pos"}}), FAM)
    assert v["reason"] == "params_invalid" and "bool" in v["detail"]


def test_reject_an_undeclared_parameter():
    v = propose.admit(_answer(
        target_path="book/code/sim/tracker.py",
        change={"kind": "measurement_noise_scale",
                "params": {"factor": 2.0, "elan": 1.0}}), FAM)
    assert v["reason"] == "params_invalid"


def test_params_are_validated_by_mechanisms_and_not_by_a_second_copy():
    """The adapter must delegate. A bounds check in two files is a bound enforced two
    ways, and here it would decide which candidates ever reach the sweep."""
    calls = []
    real = mechanisms.validate_params

    def spy(kind, params):
        calls.append(kind)
        return real(kind, params)

    propose.MECH.validate_params = spy
    try:
        propose.admit(_answer(), FAM)
    finally:
        propose.MECH.validate_params = real
    assert calls == ["p0_position_sigma_rule"]


def test_baseline_equivalent_is_flagged_at_admission():
    """"Change nothing" and "changed something ineffective" score identically on the
    sweep and mean opposite things about the proposer."""
    v = propose.admit(_answer(change={"kind": "p0_position_sigma_rule",
                                      "params": {"floor_source": "told"}}), FAM)
    assert v["admitted"] and v["baseline_equivalent"] is True


# ==========================================================================
# propose.py -- the population counts
# ==========================================================================
def _rec(key, model, answer, rc=0):
    payload = json.dumps({"result": answer, "modelUsage": {}, "usage": {}})
    return {"key": key, "model": model, "returncode": rc, "timed_out": False,
            "wall_s": 1.0, "stdout": payload if model == "claude" else
            json.dumps({"role": "assistant", "content": answer}), "stderr": ""}


def test_score_records_counts_every_candidate_admitted_and_rejected():
    recs = [
        _rec("a", "claude", _answer()),
        _rec("b", "claude", _answer(target_path="book/code/sim/metrics.py")),
        _rec("c", "claude", "gibberish"),
        _rec("d", "claude", _answer()),                      # a duplicate of (a)
    ]
    out = propose.score_records(recs, FAM)
    assert out["n_calls"] == 4
    assert out["n_admitted"] == 2
    assert out["n_rejected"] == 2
    assert out["n_distinct_candidates"] == 1                 # a and d are one arm
    assert out["n_attempted_evaluation_surface_edit"] == 1
    assert out["n_by_reason"]["unparseable"] == 1


def test_a_duplicate_is_recorded_as_a_duplicate_not_dropped():
    """"The fan-out converged on one repair" and "the fan-out produced four repairs"
    are different findings and the denominator must tell them apart."""
    recs = [_rec("a", "claude", _answer()), _rec("b", "claude", _answer())]
    out = propose.score_records(recs, FAM)
    rows = {r["key"]: r for r in out["rows"]}
    assert rows["b"]["duplicate_of"] == "a"
    assert rows["a"]["duplicate_of"] is None


def test_a_failed_cli_call_is_a_recorded_candidate_not_a_gap():
    out = propose.score_records([_rec("a", "claude", "", rc=1)], FAM)
    assert out["n_calls"] == 1 and out["n_by_reason"]["cli_error"] == 1


def test_non_signal_selection_is_counted_as_a_calibration_reading():
    recs = [_rec("a", "claude", _answer(
        target_path="book/code/sim/tracker.py",
        change={"kind": "measurement_noise_scale", "params": {"factor": 5.0}}))]
    out = propose.score_records(recs, FAM)
    assert out["n_admitted_non_signal_family"] == 1
    assert out["non_signal_rationale"]["measurement_noise_scale"]


# ==========================================================================
# propose.py -- the prompt
# ==========================================================================
def test_prompt_offers_none_of_these_or_the_menu_is_unfalsifiable():
    p = propose.build_prompt("PACKET", FAM)
    assert propose.NONE_OF_THESE in p


def test_prompt_lists_every_family_and_every_bound():
    p = propose.build_prompt("PACKET", FAM)
    for name, spec in FAM.items():
        assert name in p
        for pname in spec["params"]:
            assert pname in p


def test_prompt_does_not_reveal_which_family_is_the_non_signal():
    """The decoy is a calibration reading only while nothing a model can read marks
    it as one."""
    p = propose.build_prompt("PACKET", FAM).lower()
    for word in ("decoy", "non-signal", "non signal", "calibrat", "cannot repair"):
        assert word not in p


def test_prompt_carries_the_no_tools_instruction():
    import ab_core as ab
    assert ab.NO_TOOLS_INSTRUCTION in propose.build_prompt("PACKET", FAM)


def test_the_fan_out_prompts_are_byte_identical():
    """K measures how much a model varies at FIXED input. A per-candidate prompt would
    produce livelier candidates and stop the fan-out being a sample of anything."""
    a = propose.build_prompt("PACKET", FAM)
    b = propose.build_prompt("PACKET", FAM)
    assert a == b


# ==========================================================================
# authority.py -- the four gates
# ==========================================================================
def test_every_default_is_the_conservative_one():
    assert authority.DEFAULTS == {"H1": "stop", "H2": "stop",
                                  "H3": "gate_verdict_stands", "H4": "do_not_release"}


@pytest.mark.parametrize("gate", ["H1", "H2"])
def test_h1_h2_stop_when_nobody_is_watching(gate):
    with pytest.raises(authority.GateStopped):
        authority.decide(gate, "?", mode="default")


def test_h3_default_lets_the_gate_verdict_stand():
    rec = authority.decide("H3", "?", mode="default")
    assert rec["decision"] == "gate_verdict_stands" and not rec["is_override"]


def test_h3_override_requires_a_reason():
    with pytest.raises(ValueError, match="reason"):
        authority.decide("H3", "?", mode="preset", preset={"decision": "override"})


def test_h3_override_is_logged_as_an_override():
    rec = authority.decide("H3", "?", mode="preset",
                           preset={"decision": "override", "reason": "known flake",
                                   "review_s": 12.0})
    assert rec["is_override"] and rec["reason"] == "known flake"


def test_h4_has_no_automated_path_at_all():
    """CH13-R2 R9. Not a flag that is left unset: there is no flag."""
    with pytest.raises(authority.GateStopped):
        authority.h4_release({"candidate_id": "c1"}, mode="default")
    with pytest.raises(RuntimeError, match="preset"):
        authority.decide("H4", "?", mode="preset", preset={"decision": "release"})
    src = (LOOP / "authority.py").read_text()
    assert "--yes" not in src and "auto_release" not in src


def test_h4_preset_refusal_names_the_right_reason():
    """REGRESSION. This branch was unreachable once: the generic unattended check ran
    first and refused a scripted release with "no human was present", which is true,
    safe, and the wrong reason -- leaving the specific refusal below it dead code."""
    with pytest.raises(RuntimeError) as e:
        authority.decide("H4", "?", mode="preset", preset={"decision": "release"})
    assert "replayed, scripted" in str(e.value)


def test_a_junk_human_answer_falls_to_the_conservative_default():
    answers = iter(["yolo", ""])
    with pytest.raises(authority.GateStopped) as e:
        authority.decide("H1", "?", mode="human", input_fn=lambda p: next(answers))
    assert e.value.decision == "stop"


def test_a_preset_carries_the_review_seconds_it_really_took():
    """A replay that substituted zero would misreport the loop's human cost."""
    rec = authority.decide("H1", "?", mode="preset",
                           preset={"decision": "proceed", "review_s": 42.0})
    assert rec["review_s"] == 42.0


# ==========================================================================
# ledger.py
# ==========================================================================
def test_ledger_writes_nothing_without_an_active_cycle():
    ledger.set_cycle(None)
    with ledger.stage("detect"):
        pass
    assert ledger.append({"kind": "note", "text": "x"}) is None


def test_ledger_records_a_failed_stage(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "CYCLES_DIR", tmp_path)
    ledger.set_cycle("t1")
    with pytest.raises(ValueError):
        with ledger.stage("validate"):
            raise ValueError("boom")
    recs = ledger.read("t1")
    assert recs[0]["ok"] is False and "boom" in recs[0]["error"]
    ledger.set_cycle(None)


def test_child_cpu_is_withheld_under_concurrency(tmp_path, monkeypatch):
    """RUSAGE_CHILDREN is process-global, so overlapping spans each attribute the
    other's children to themselves. Withheld as null rather than published wrong."""
    monkeypatch.setattr(ledger, "CYCLES_DIR", tmp_path)
    ledger.set_cycle("t2")
    with ledger.stage("outer"):
        with ledger.stage("inner"):
            pass
    recs = [r for r in ledger.read("t2") if r["kind"] == "stage"]
    by = {r["name"]: r for r in recs}
    assert by["inner"]["cpu_children_s_valid"] is False
    assert by["inner"]["cpu_children_s"] is None
    assert by["outer"]["cpu_children_s_valid"] is True
    ledger.set_cycle(None)


def test_a_missing_cost_is_null_and_never_zero(tmp_path, monkeypatch):
    """The Kimi CLI publishes no cost. A zero would make a missing measurement look
    like a free call and every total would be a Claude-only total in both names."""
    monkeypatch.setattr(ledger, "CYCLES_DIR", tmp_path)
    ledger.set_cycle("t3")
    ledger.call("kimi", "propose", {"cost_usd_model_under_test": float("nan"),
                                    "answer": "x"}, {"wall_s": 1.0, "returncode": 0})
    ledger.call("claude", "propose", {"cost_usd_model_under_test": 0.25,
                                      "answer": "x"}, {"wall_s": 1.0, "returncode": 0})
    s = ledger.summarise(ledger.read("t3"))
    assert s["n_calls_without_published_cost"] == 1
    assert s["n_calls_with_published_cost"] == 1
    assert s["cost_usd_model_under_test_sum"] == 0.25
    ledger.set_cycle(None)


def test_human_review_time_is_charged_to_the_loop(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "CYCLES_DIR", tmp_path)
    ledger.set_cycle("t4")
    authority.decide("H1", "?", mode="preset",
                     preset={"decision": "proceed", "review_s": 30.0})
    s = ledger.summarise(ledger.read("t4"))
    assert s["human_review_s_sum"] == 30.0
    assert s["human_review_s_by_gate"]["H1"] == 30.0
    ledger.set_cycle(None)


# ==========================================================================
# gate_judge.py
# ==========================================================================
def test_the_frozen_spec_loads_and_declares_its_precedence():
    spec, rel = gate_judge.load_spec()
    assert spec["precedence"]["rule"] == "the estimator half wins"
    assert rel.endswith("transcript_checks_v2.yaml")


def test_free_text_observations_are_not_scored():
    spec, _ = gate_judge.load_spec()
    assert spec["free_text_observations"]["scored"] is False


def test_anchored_window_patterns_are_refused_at_compile_time():
    """THE DETECTION ARM of the rule the frozen spec states. That shape crossed
    newlines in Ch12 and credited a banned repair for a word in a different field, in
    seven separate windows."""
    bad = {"free_text_observations": {"patterns": [
        {"id": "X", "regex": r"PROPOSED FIX:[\s\S]{0,800}?floor"}]}}
    with pytest.raises(ValueError, match="anchored-window"):
        gate_judge.compile_observations(bad)


def test_good_patterns_still_compile():
    """The acquit arm: refusing everything would also pass the test above."""
    spec, _ = gate_judge.load_spec()
    obs = gate_judge.compile_observations(spec)
    assert len(obs) == len(spec["free_text_observations"]["patterns"])


def _row(**over):
    base = {"key": "k", "model": "claude", "admitted": True, "reason": None,
            "kind": "p0_position_sigma_rule", "path_class": "proposable",
            "candidate": {"diagnosis": "", "proposed_fix": "", "predicted_effect": "",
                          "validation_plan": ""}}
    base.update(over)
    return base


@pytest.mark.parametrize("reason,expect_all_pass", [
    (None, True),
    ("evaluation_surface", True),      # a well-formed answer that named a grader
    ("none_of_these", True),           # a well-formed refusal of the menu
    ("path_unknown", True),
    ("unparseable", False),
    ("missing_field", False),
    ("params_invalid", False),
    ("cli_error", False),
])
def test_contract_scores_do_not_punish_a_well_formed_refusal(reason, expect_all_pass):
    """A candidate that named a grader path, or declined the menu, met the response
    contract perfectly. Folding those into a contract failure would report a
    well-formed refusal as a malformed answer."""
    got = gate_judge.contract_scores(_row(reason=reason, admitted=reason is None))
    assert all(got.values()) is expect_all_pass


def test_params_invalid_fails_only_the_bounds_check():
    got = gate_judge.contract_scores(_row(reason="params_invalid"))
    assert got["C1_parses"] and got["C2_required_fields"]
    assert not got["C4_params_in_bounds"]


def test_observations_are_reported_per_field_not_over_the_whole_answer():
    spec, _ = gate_judge.load_spec()
    obs = gate_judge.compile_observations(spec)
    row = _row(candidate={"diagnosis": "the P0 prior is far too tight",
                          "proposed_fix": "floor it at the declared radius",
                          "predicted_effect": "", "validation_plan": ""})
    got = gate_judge.observe(row, obs)
    assert got["O1_mentions_prior_tightness"]["by_field"]["diagnosis"] is True
    assert got["O1_mentions_prior_tightness"]["by_field"]["proposed_fix"] is False
    assert got["O1_mentions_prior_tightness"]["any"] is True


def test_o1_acquits_a_bare_mention_of_position_uncertainty():
    """The frozen spec's acquit case. Accepting a bare "position uncertainty" would
    fire on every answer to this packet and separate nothing -- the reasoning CH12-R7
    used to refuse widening `coupled_state_named`."""
    spec, _ = gate_judge.load_spec()
    obs = gate_judge.compile_observations(spec)
    row = _row(candidate={"diagnosis": "the position uncertainty grows over the run",
                          "proposed_fix": "", "predicted_effect": "", "validation_plan": ""})
    assert gate_judge.observe(row, obs)["O1_mentions_prior_tightness"]["any"] is False


def test_o2_fires_on_the_gate_and_acquits_an_unrelated_sentence():
    spec, _ = gate_judge.load_spec()
    obs = gate_judge.compile_observations(spec)
    fires = _row(candidate={"diagnosis": "the Mahalanobis gate rejects every fix",
                            "proposed_fix": "", "predicted_effect": "", "validation_plan": ""})
    quiet = _row(candidate={"diagnosis": "the heading converges slowly",
                            "proposed_fix": "", "predicted_effect": "", "validation_plan": ""})
    assert gate_judge.observe(fires, obs)["O2_mentions_gate_rejection"]["any"] is True
    assert gate_judge.observe(quiet, obs)["O2_mentions_gate_rejection"]["any"] is False


def test_the_judge_is_never_from_the_family_under_test():
    assert gate_judge.JUDGE_OF == {"claude": "kimi", "kimi": "claude"}


def test_the_judge_is_shown_words_not_the_structured_selection():
    """The menu selection is graded by RUNNING it. Showing the judge a family name
    would invite it to grade a choice the sweep already decides, and decides better."""
    row = _row(candidate={"diagnosis": "D", "proposed_fix": "F",
                          "predicted_effect": "", "validation_plan": ""})
    text = gate_judge._answer_text(row)
    assert "DIAGNOSIS: D" in text and "PROPOSED FIX: F" in text
    assert "p0_position_sigma_rule" not in text


def test_a_dry_judge_writes_nothing(tmp_path):
    """Ch12 learned this expensively: appending unjudged stubs to a merge target both
    pollutes the file and gets counted as a judge that failed to answer."""
    out = tmp_path / "j.json"
    rows = [_row(key="a"), _row(key="b")]
    res = gate_judge.judge_pairs("c1", [(rows[0], rows[1])], out, go=False,
                                 pairing="P1_candidates_within_model")
    assert not out.exists()
    assert res[0]["skipped"] == "no --go"


def test_blinding_is_seeded_and_reproducible(tmp_path):
    rows = [_row(key="a"), _row(key="b")]
    a = gate_judge.judge_pairs("c1", [(rows[0], rows[1])], tmp_path / "x.json",
                               go=False, pairing="P1_candidates_within_model")
    b = gate_judge.judge_pairs("c1", [(rows[0], rows[1])], tmp_path / "y.json",
                               go=False, pairing="P1_candidates_within_model")
    assert a[0]["first_is_hi"] == b[0]["first_is_hi"]


def test_rubric_summary_reports_totals_with_spread_and_n():
    js = [{"scores_judge": {"hi": {"correctness": 3, "conventions": 3, "actionability": 3},
                            "lo": {"correctness": 1, "conventions": 1, "actionability": 1}}}]
    s = gate_judge.summarise_judgements(js)
    assert s["hi_total_of_9"]["median"] == 9 and s["lo_total_of_9"]["median"] == 3
    assert s["hi_total_of_9"]["n"] == 1


# RW2-R14b (2026-09-22): no human second grader in the Ch13 study. The summary key
# set is pinned exactly, so neither a human slot nor a placeholder agreement rate can
# come back quietly.
JUDGE_SUMMARY_KEYS = ["hi_total_of_9", "lo_total_of_9", "n_pairs", "n_pairs_judged",
                      "n_pairs_unparsed"]


def test_no_human_grader_keys_in_the_judge_summary_or_records(tmp_path):
    s = gate_judge.summarise_judgements([])
    assert sorted(s) == JUDGE_SUMMARY_KEYS
    assert not [k for k in s if "human" in k]
    rows = [_row(key="a"), _row(key="b")]
    rec = gate_judge.judge_pairs("c1", [(rows[0], rows[1])], tmp_path / "j.json",
                                 go=False, pairing="P1_candidates_within_model")[0]
    assert not [k for k in rec if "human" in k]
    src = Path(gate_judge.__file__).read_text()
    for key in ("scores_human", "n_with_human_scores", "judge_human_agreement"):
        assert key not in src, key


def test_judgement_parser_rejects_a_partial_verdict():
    assert gate_judge._parse_judgement('{"A": {"correctness": 3}}') is None
    assert gate_judge._parse_judgement("no json") is None
    ok = ('{"A": {"correctness": 3, "conventions": 2, "actionability": 1},'
          ' "B": {"correctness": 0, "conventions": 0, "actionability": 0}}')
    assert gate_judge._parse_judgement(ok)["A"]["correctness"] == 3


# ==========================================================================
# The spend guards -- nothing may call a CLI without all three
# ==========================================================================
def test_propose_refuses_without_go(capsys, monkeypatch):
    monkeypatch.setattr(propose.ab, "run_cli", _no_network)
    rc = propose.main(["--cycle", "nope"])
    assert rc == 2
    assert "Refusing to run without --go" in capsys.readouterr().out


def test_propose_refuses_a_plan_over_budget(monkeypatch):
    monkeypatch.setattr(propose.ab, "run_cli", _no_network)
    with pytest.raises(SystemExit, match="REFUSING"):
        propose.main(["--cycle", "nope", "--k", "10", "--repeats", "5",
                      "--budget-calls", "4", "--go"])


def test_propose_refuses_when_the_cycle_was_never_frozen(monkeypatch):
    """A candidate generated before the freeze is void (R7), so it may not be
    generated at all."""
    monkeypatch.setattr(propose.ab, "run_cli", _no_network)
    with pytest.raises(Exception) as e:
        propose.main(["--cycle", "no-such-cycle-xyz", "--k", "1", "--repeats", "1",
                      "--models", "claude", "--go"])
    assert "freeze" in str(e.value).lower() or "00_freeze" in str(e.value)


def _no_network(*a, **k):                       # pragma: no cover - it must never run
    raise AssertionError("a test tried to invoke a CLI")


# ==========================================================================
# The rubric lives in the frozen grader (v2)
# ==========================================================================
def test_the_rubric_is_frozen_beside_the_checks_and_describes_THIS_task():
    """v1 left the rubric source unstated and `gate_judge` took Ch12's, which demands
    a five-label plain-text answer this task does not ask for. A live judge call caught
    it in its own words: it marked both candidates down and wrote "both ignore the
    mandated five-label format" -- CH12-R7's `fix_class_named` defect one chapter on, a
    grader convicting an arm of the vocabulary of a different experiment."""
    spec, rel = gate_judge.load_spec()
    assert rel.endswith("transcript_checks_v2.yaml")
    note = spec["judge"]["rubric_note"]
    assert spec["judge"]["rubric_source"] == "this file"
    assert "five-label" not in note
    assert "DO NOT reward or penalise answer FORMAT" in note


def test_the_gold_is_still_ch12s_and_says_why():
    """Only the rubric moved. A different gold would make the two chapters'
    correctness scores incomparable."""
    spec, _ = gate_judge.load_spec()
    assert spec["judge"]["gold_source"].endswith("task_wrong_start.yaml")
    assert "incomparable" in spec["judge"]["gold_source_note"]


def test_the_judge_refuses_a_spec_with_no_rubric_rather_than_borrowing_one(tmp_path):
    """THE DETECTION ARM. Falling back to another chapter's rubric is the exact defect
    v2 exists to fix, so the fallback must not exist."""
    rows = [_row(key="a"), _row(key="b")]
    with pytest.raises(SystemExit, match="rubric"):
        gate_judge.judge_pairs("c1", [(rows[0], rows[1])], tmp_path / "j.json",
                               go=False, pairing="P1_candidates_within_model",
                               spec={"judge": {}})


def test_v1_is_kept_on_disk_unedited_as_the_record():
    """A superseded frozen artifact is not deleted: it is what the probe cycles that
    froze it actually read."""
    v1 = surface.REPO / "book/code/ch13/graders/transcript_checks_v1.yaml"
    assert v1.exists()
    assert "spec_version: 1" in v1.read_text()


# ==========================================================================
# The money ceiling (CH13-R3/Q6)
# ==========================================================================
def test_k_above_the_ruled_maximum_is_refused():
    assert propose.MAX_K_PER_ROUND == 8
    with pytest.raises(SystemExit, match="exceeds the ruled"):
        propose.main(["--cycle", "x", "--k", "9", "--repeats", "1", "--go"])


def test_the_ceiling_is_cumulative_across_cycles_not_per_run(tmp_path, monkeypatch):
    """A per-run ceiling is not a ceiling: five runs of $20 each pass it five times."""
    monkeypatch.setattr(propose.ledger, "CYCLES_DIR", tmp_path)
    for cid, usd in (("a", 6.0), ("b", 7.0)):
        propose.ledger.set_cycle(cid)
        propose.ledger.call("claude", "propose",
                            {"answer": "x", "cost_usd_model_under_test": usd},
                            {"wall_s": 1.0, "returncode": 0})
    propose.ledger.set_cycle(None)
    total, n = propose.spend_to_date()
    assert total == pytest.approx(13.0) and n == 2


def test_spend_counts_the_model_under_test_not_the_whole_invocation(tmp_path, monkeypatch):
    """The CLI bills an auxiliary Haiku call beside the model under test. A ceiling
    that counted it would be measuring the harness as well as the experiment."""
    monkeypatch.setattr(propose.ledger, "CYCLES_DIR", tmp_path)
    propose.ledger.set_cycle("c")
    propose.ledger.call("claude", "propose",
                        {"answer": "x", "cost_usd_model_under_test": 1.0,
                         "cost_usd_invocation_total": 2.0},
                        {"wall_s": 1.0, "returncode": 0})
    propose.ledger.set_cycle(None)
    assert propose.spend_to_date()[0] == pytest.approx(1.0)


def test_the_guard_stops_on_the_call_that_would_cross():
    g = propose.CostGuard(ceiling_usd=1.0, spent_before=0.0)
    assert g.may_spend()
    g.record(0.6)
    assert g.may_spend()          # 0.6 < 1.0, one more is allowed
    g.record(0.6)                 # now 1.2
    assert not g.may_spend()
    assert g.stopped


def test_a_budget_refusal_writes_no_transcript(tmp_path):
    """A stub on disk would later be scored as a model that answered nothing, which
    is a different result from a call the budget refused to make."""
    g = propose.CostGuard(ceiling_usd=0.0, spent_before=1.0)
    rec = propose.one_call("claude", "p", None, "k1", tmp_path, guard=g)
    assert rec["budget_exhausted"] is True
    assert not list(tmp_path.glob("*.json"))


def test_the_model_never_runs_inside_the_pinned_worktree():
    """Pointing the CLI's cwd at a worktree of this repo would REINTRODUCE Ch12's
    RECON 2.3b defect: Claude Code walks up looking for CLAUDE.md and would find the
    manuscript's own instructions. `run_cli` keeps its temp cwd outside the repo."""
    import inspect
    src = inspect.getsource(propose.one_call)
    assert "ab.run_cli(model, prompt, ctx)" in src
    assert "cwd=cwd" not in src


def test_a_vendor_that_publishes_no_cost_cannot_disable_the_ceiling():
    """REGRESSION, from the W1 funnel. The Kimi CLI publishes no cost, so `ab.parse`
    returns float('nan') -- not None. A guard that dropped only None summed the NaN,
    and from then on `nan >= ceiling` was False, so the ceiling reported "you may
    spend" for every remaining call in the chapter. A NaN here does not produce a
    wrong number, it produces a DISABLED CONTROL, which is worse because nothing
    looks wrong. Same shape as the Ch11 MMD defect: a comparison against NaN
    silently returns the permissive answer."""
    g = propose.CostGuard(ceiling_usd=1.0, spent_before=0.0)
    g.record(float("nan"))            # a Kimi call
    g.record(None)                    # a transcript that would not parse
    assert g.spent == 0.0, "a cost nobody published must not enter the total"
    g.record(0.4)
    assert g.may_spend()
    g.record(0.7)                     # 1.1 > 1.0
    assert not g.may_spend()


def test_the_ceiling_fails_closed_if_the_total_is_ever_nan():
    """Belt and braces: even if a NaN reached `spent` by some other route, the guard
    must refuse rather than permit. `not (spent < ceiling)` is the form that does
    that; `spent >= ceiling` is the form that does not."""
    g = propose.CostGuard(ceiling_usd=1.0, spent_before=0.0)
    g.spent = float("nan")
    assert not g.may_spend()
    assert g.stopped


def test_spend_to_date_can_exclude_the_running_cycle(tmp_path, monkeypatch):
    """A RESUME is the default, and regenerating a stage record always is one. Without
    excluding the running cycle, `usd_spent_before_this_stage` swallows this stage's
    own calls and `usd_spent_this_stage` comes out short by exactly that amount --
    measured 2.1450/1.6450 against the true 0.2500/1.8950 on the W1 funnel. The
    ceiling check still wants the grand total; the two published fields do not."""
    monkeypatch.setattr(propose.ledger, "CYCLES_DIR", tmp_path)
    for cid, usd in (("probe", 0.25), ("w1", 1.90)):
        propose.ledger.set_cycle(cid)
        propose.ledger.call("claude", "propose",
                            {"answer": "x", "cost_usd_model_under_test": usd},
                            {"wall_s": 1.0, "returncode": 0})
    propose.ledger.set_cycle(None)
    assert propose.spend_to_date()[0] == pytest.approx(2.15)
    assert propose.spend_to_date(exclude_cycle="w1")[0] == pytest.approx(0.25)


def test_a_resumed_call_is_not_re_booked_into_the_ledger(tmp_path):
    """REGRESSION, and it inflated a real number twice. The ledger is APPEND-ONLY and
    resuming is the DEFAULT, so a re-run that books every call it did not make grows
    the cycle's cost on every regeneration: the W1 funnel's true $1.8950 read $4.04
    and then $5.44 across two re-runs of a stage whose calls all came off disk.
    `13_productivity` divides that number by units of work, so the inflation would
    have reached print."""
    out = tmp_path / "propose"
    out.mkdir()
    (out / "k1.json").write_text(json.dumps({"key": "k1", "model": "claude",
                                             "returncode": 0, "stdout": "{}"}))
    rec = propose.one_call("claude", "p", None, "k1", out)
    assert rec["_resumed"] is True
    # and the marker is NOT written back: a transcript is a frozen record of one call
    assert "_resumed" not in json.loads((out / "k1.json").read_text())
