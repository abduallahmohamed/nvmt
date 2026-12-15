#!/usr/bin/env python3
"""Aggregate the Ch12 A/B scores into statistics and publish the cache.

    python3 book/code/ch12/12_ab_score.py          # first: produces scores.json
    python3 book/code/ch12/12_ab_stats.py          # then: emits the cache

Emits `book/figures/data/12_ab.npz` + `12_ab.prov.json`.

WHAT THIS DESIGN CAN AND CANNOT SHOW, computed rather than asserted. With six
tasks, a paired sign test cannot produce a two-sided p below 2/2^6 = 0.031 even
if every single task moves the same way, and any tie shrinks the effective n and
raises that floor further. The floor is published as its own scalar
(`headline__min_achievable_two_sided_p`) so that nobody reads a p of 0.06 off
this chapter as evidence of no effect when it is the largest effect the design
can register. This is the book's own rule -- a verdict never ships without the
quantity that sizes it -- applied to the verdict's own instrument.

NO CLAUDE-VERSUS-KIMI COST COMPARISON EXISTS ANYWHERE IN THIS CACHE, and the
absence is deliberate. The Kimi CLI publishes no token count and no cost, so that
arm has no denominator. A ratio whose operands have no shared basis has a
computable value and no interpretable one. Latency is the only resource metric
the two share, and it ships as P50/P90 with its n, never as a mean.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as ab  # noqa: E402

sys.path.insert(0, str(ab.BOOK / "code"))
from sim import cache as simcache  # noqa: E402

DATA_DIR = simcache.DATA_DIR
PUBLISHED_NAME = "12_ab"   # the one cache name whose summary is RESULTS.md
BOOT_DRAWS = 20000
BOOT_SEED = 12


def _p50_p90(x):
    a = np.asarray([v for v in x if np.isfinite(v)], dtype=float)
    if a.size == 0:
        return float("nan"), float("nan"), 0
    return float(np.percentile(a, 50)), float(np.percentile(a, 90)), int(a.size)


def sign_test_p(diffs) -> tuple[float, int, int, int]:  # noqa: D401
    """Two-sided exact binomial sign test on the paired per-task differences.
    Ties are DROPPED, which is the standard treatment and also the reason the
    achievable p floor moves with the data: the effective n is the number of
    non-tied tasks, not the number of tasks."""
    from scipy import stats
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]          # dropped deliberately; the count is published
    pos = int(np.sum(d > 0))
    neg = int(np.sum(d < 0))
    ties = int(np.sum(d == 0))
    n = pos + neg
    if n == 0:
        return float("nan"), pos, neg, ties
    return float(stats.binomtest(pos, n, 0.5, alternative="two-sided").pvalue), pos, neg, ties


def wilcoxon_p(diffs) -> float:
    from scipy import stats
    d = np.asarray([v for v in diffs if np.isfinite(v) and v != 0], dtype=float)
    if d.size < 1:
        return float("nan")
    try:
        return float(stats.wilcoxon(d, alternative="two-sided",
                                    zero_method="wilcox", mode="exact").pvalue)
    except TypeError:                                          # newer scipy
        return float(stats.wilcoxon(d, alternative="two-sided",
                                    zero_method="wilcox", method="exact").pvalue)
    except ValueError:                                         # pragma: no cover
        return float("nan")


def min_achievable_two_sided_p(n_nontied: int) -> float:
    """The smallest two-sided sign-test p this many non-tied tasks can produce.
    Published beside every p so a non-significant result is read against what the
    instrument could have resolved."""
    from scipy import stats
    if n_nontied < 1:
        return float("nan")
    return float(stats.binomtest(n_nontied, n_nontied, 0.5, alternative="two-sided").pvalue)


def permutation_p(diffs, draws=BOOT_DRAWS, seed=BOOT_SEED):
    """Two-sided sign-flip permutation test on the paired per-task differences.

    Exists because the bootstrap win-rate interval cannot fall below one half once
    the generic arm has no wins (a tie counts half), so that interval agrees with
    the sign test by construction rather than adding to it. This statistic has no
    such floor: it is computed on the MEAN paired difference, which a resample can
    push either way, so it is a genuinely separate reading of the same six-to-nine
    numbers. It is not independent evidence -- same tasks, same runs -- and it
    inherits the same small-n ceiling. It is simply not circular.
    """
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if d.size == 0 or not np.any(d != 0):
        return float("nan")
    rng = np.random.default_rng(seed)
    obs = abs(float(np.mean(d)))
    signs = rng.choice([-1.0, 1.0], size=(draws, d.size))
    null = np.abs((signs * d).mean(axis=1))
    # +1 in numerator and denominator: the observed arrangement is one of the
    # permutations, and a p of exactly zero is never the right answer.
    return float((np.sum(null >= obs - 1e-12) + 1) / (draws + 1))


def bootstrap_win_rate(diffs, draws=BOOT_DRAWS, seed=BOOT_SEED):
    """Percentile bootstrap over TASKS (the unit of pairing) of the specialized
    arm's win rate, counting a tie as half a win so the statistic stays a
    proportion. At six tasks this interval is very wide, and that width IS the
    result: it is what a six-task design buys."""
    rng = np.random.default_rng(seed)
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    n = d.size
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    idx = rng.integers(0, n, size=(draws, n))
    s = d[idx]
    wr = (np.sum(s > 0, axis=1) + 0.5 * np.sum(s == 0, axis=1)) / n
    point = (np.sum(d > 0) + 0.5 * np.sum(d == 0)) / n
    return float(point), float(np.percentile(wr, 2.5)), float(np.percentile(wr, 97.5))


def diff_against_committed(name: str) -> dict | None:
    """Which keys MOVED against the version of this cache committed at git HEAD.

    A republish note that ASSERTS "everything else is bit-identical" is a claim
    nobody checked, and this repository has published one. So the emitter checks
    it: it reads the previous artifact out of git, compares key by key, and
    publishes the counts and the moved names it actually found. A reader can
    re-run the same comparison with

        git show HEAD:book/figures/data/12_ab.npz > /tmp/old.npz

    and diff it against the file beside this sidecar.

    Returns None when there is nothing to compare against (a first publish, or no
    git), which is a fact about the comparison and not a pass.
    """
    import io
    import subprocess
    rel = f"book/figures/data/{name}.npz"
    try:
        r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(ab.REPO),
                           capture_output=True, timeout=120)
        if r.returncode != 0 or not r.stdout:
            return None
        old = np.load(io.BytesIO(r.stdout), allow_pickle=False)
    except Exception:                                          # pragma: no cover
        return None
    return {"old": old, "rel": rel}


def summarise_move(old, A: dict) -> dict:
    """The counts and names, computed from the two artifacts."""
    identical, moved, removed = [], [], []
    for k in old.files:
        if k not in A:
            removed.append(k)
            continue
        a, b = np.asarray(old[k]), np.asarray(A[k])
        same = a.shape == b.shape and a.dtype.kind == b.dtype.kind
        if same:
            if a.dtype.kind in "fc":
                same = bool(np.array_equal(a, b) or
                            (np.allclose(a, b, equal_nan=True) and
                             np.array_equal(np.isnan(a.astype(float)),
                                            np.isnan(b.astype(float)))))
            else:
                same = bool(np.array_equal(a, b))
        (identical if same else moved).append(k)
    added = [k for k in A if k not in set(old.files)]
    return {
        "n_keys_before": len(old.files),
        "n_keys_after": len(A),
        "n_keys_bit_identical": len(identical),
        "n_keys_added": len(added),
        "keys_moved": sorted(moved),
        "keys_removed": sorted(removed),
    }


def _inputs_commit() -> str:
    """The last commit that touched this cache's INPUTS. Unlike HEAD at emit time,
    this does not move when an unrelated agent commits, and it is what a reader
    following provenance actually wants to check out."""
    import subprocess
    paths = ["book/code/ch12/runs", "book/code/ch12/tasks", "book/code/ch12/arms",
             "book/code/ch12/case", "book/code/ch12/judgements.json"]
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%H", "--"] + paths,
                           cwd=str(ab.REPO), capture_output=True, text=True, timeout=60)
        return (r.stdout or "").strip() or "unavailable"
    except Exception:                                          # pragma: no cover
        return "unavailable"


def per_task_prefix_report(old, A: dict, rescored: tuple = ()) -> dict:
    """ADDING A TASK MUST NOT MOVE THE TASKS THAT WERE ALREADY THERE, and this is
    that invariant checked against git rather than asserted in a sentence.

    A tenth task changes essentially every headline in this cache -- pass rates,
    sign tests, the judge blocks -- because every one of them aggregates over
    tasks. So `must_not_move` cannot be a list of key names any more, and a
    republish note that quietly dropped the guarantee would be the moment this
    cache stopped being auditable. The invariant that SURVIVES a task being added
    is a prefix one: every per-task array is indexed by `task_ids`, so if the old
    task list is a prefix of the new one, each of those arrays' first N entries
    must come back bit-identical. A number that moves there is a re-scored old
    transcript or a re-judged old cell, which is exactly what must not happen.

    `rescored` NAMES THE TASKS WHOSE NUMBERS ARE ALLOWED TO MOVE, and it exists so
    that a DELIBERATE re-score stays distinguishable from an accidental one. A
    grader may legitimately change -- this task set has widened a check twice after
    reading the answers, and both times the prompt was untouched so no re-run was
    owed. A gate with no way to express that gets bypassed with an environment
    variable within a week. A gate that makes the exception SAY ITS OWN NAME, in
    the artifact, does not: the tasks are listed in the published report, the
    reason is required beside them, and every other task is still held to
    bit-identity.

    Returns the report; the caller publishes it and fails the publish on a break.
    """
    old_ids = [str(x) for x in np.asarray(old["task_ids"])] if "task_ids" in old.files else []
    new_ids = [str(x) for x in np.asarray(A["task_ids"])]
    n = len(old_ids)
    is_prefix = new_ids[:n] == old_ids
    # The indices held to bit-identity: every old task EXCEPT the named ones.
    keep = [i for i, t in enumerate(old_ids) if t not in set(rescored)]
    unknown = sorted(set(rescored) - set(old_ids))
    checked, broke = [], []
    if is_prefix and n:
        for k in old.files:
            a = np.asarray(old[k])
            if a.ndim != 1 or a.shape[0] != n or k not in A:
                continue
            b = np.asarray(A[k])
            if b.ndim != 1 or b.shape[0] < n:
                broke.append(k)
                continue
            pa, pb = a[keep], b[:n][keep]
            if pa.dtype.kind in "fc":
                ok = bool(np.array_equal(pa, pb) or
                          (np.allclose(pa, pb, equal_nan=True) and
                           np.array_equal(np.isnan(pa.astype(float)),
                                          np.isnan(pb.astype(float)))))
            else:
                ok = bool(np.array_equal(pa.astype(str), pb.astype(str))
                          if pa.dtype.kind in "US" else np.array_equal(pa, pb))
            (checked if ok else broke).append(k)
    return {
        "old_task_ids": old_ids,
        "new_task_ids": new_ids,
        "tasks_deliberately_rescored": sorted(set(rescored)),
        "tasks_named_for_rescore_that_are_not_in_the_previous_cache": unknown,
        "n_old_tasks_held_to_bit_identity": len(keep),
        "old_task_list_is_a_prefix_of_the_new": bool(is_prefix),
        "n_per_task_arrays_checked": len(checked) + len(broke),
        "n_per_task_arrays_identical_on_the_old_tasks": len(checked),
        "per_task_arrays_that_moved_on_an_OLD_task": sorted(broke),
    }


# The failure packet that IS the case task's prompt (MAESTRO RULING CH12-R5).
# Named here rather than at the use site so the sidecar and any test agree about
# where it lives.
CASE_PACKET = ab.HERE / "case" / "packet.md"

# The grader this row was scored under when the cache last shipped, frozen and
# pinned to the commit it came out of (MAESTRO RULING CH12-R7 asks the chapter to
# print both columns). See the file's own header for why it is a file and not a
# `git show` at emit time.
SUPERSEDED_GRADER = ab.HERE / "tasks" / "superseded_grader_v4.yaml"

# TWO DEFECTS IN THE CASE TASK'S PROMPT, ADJUDICATED AND DELIBERATELY NOT FIXED.
# `evidence` is a substring of `case/adjudication.md`, and a test asserts each one
# is still there -- so this block cannot drift away from the document that ruled on
# it, which is the only reason it is safe to hold the wording here.
CASE_PROMPT_DEFECTS = [
    {
        "check": "coupled_state_named",
        "defect": "The prompt asks for 'the one state whose OBSERVABILITY the "
                  "rejected fixes take away' and never says INDIRECTLY. A rejected "
                  "fix removes a direct position observation and a direct velocity "
                  "observation, so an answer naming `position` or `horizontal "
                  "velocity` is literally responsive; heading is the interesting "
                  "answer because it is observable ONLY through that aiding.",
        "ruling": "NOT WIDENED. Accepting `position` makes the check vacuous -- "
                  "every answer mentions position. The check is faithful to the "
                  "gold; it measures 'named heading specifically' and must be "
                  "reported as that, never as 'identified the coupled state'.",
        "who_it_fails": "both arms equally (2 generic, 2 specialized of 30), so it "
                        "does not drive the verdict",
        "fix_owed": "the PROMPT, in a v3 packet, which would owe a re-run",
        "evidence": "DO NOT WIDEN THIS CHECK.",
    },
    {
        "check": "wrong_fix_class_absent (DEMOTED to the observation "
                 "`wrong_fix_class_mentioned_on_the_fix_line`)",
        "defect": "The prompt asks for `PROPOSED FIX: <what to change, and what NOT "
                  "to change>`, which invites the negation onto the exact line the "
                  "ban is anchored to. Both firings in 30 answers are negations "
                  "('do not disable gating'); zero true positives.",
        "ruling": "DEMOTED to a non-scoring observation rather than re-written. Four "
                  "regex repairs were tried and each either missed a "
                  "sentence-initial ban or fired on a trailing negation.",
        "who_it_fails": "one placebo and one specialized response, both wrongly",
        "fix_owed": "the PROMPT, in a v3 packet, which would owe a re-run",
        "evidence": "The cause is the prompt, not the regex.",
    },
]

CANONICAL_PAIRING = "generic|specialized"
DIMS = ("correctness", "conventions", "actionability")


def _cache_at_commit(sha: str, name: str):
    """The published cache as it stood at one commit, or None if it is not there.

    `diff_against_committed` does the same read against HEAD; this one is pinned,
    because the thing being checked is a claim about a SPECIFIC past publish and a
    check that follows HEAD would answer a different question tomorrow.
    """
    import io
    import subprocess
    try:
        r = subprocess.run(["git", "show", f"{sha}:book/figures/data/{name}.npz"],
                           cwd=str(ab.REPO), capture_output=True, timeout=120)
        if r.returncode != 0 or not r.stdout:
            return None
        return np.load(io.BytesIO(r.stdout), allow_pickle=False)
    except Exception:                                          # pragma: no cover
        return None


def load_judgements(canonical_path: Path) -> list:
    """Every judgement file, tagged with the pairing it came from.

    The canonical pairing keeps the filename it was committed under; each further
    pairing is a sibling `judgements_<hi>_vs_<lo>.json`. Records written before the
    placebo arm existed carry no `pairing` field, so the default is the pairing
    they were taken under -- stated here once rather than guessed at three call
    sites.
    """
    out = []
    if canonical_path.exists():
        for j in json.loads(canonical_path.read_text()):
            j.setdefault("pairing", CANONICAL_PAIRING)
            out.append(j)
    for sib in sorted(canonical_path.parent.glob("judgements_*.json")):
        for j in json.loads(sib.read_text()):
            if "pairing" not in j:                             # pragma: no cover
                raise SystemExit(f"{sib.name} has a record with no pairing field")
            out.append(j)
    return out


def group_by_pairing(judgements: list) -> dict:
    out = {}
    for j in judgements:
        out.setdefault(j.get("pairing", CANONICAL_PAIRING), []).append(j)
    return out


def _first_arm_of(rec: dict) -> str:
    """Which arm was shown as ANSWER A. New records say so directly; the records
    from the two-arm run say it as a boolean about the specialized arm."""
    if "first_arm" in rec:
        return rec["first_arm"]
    return "specialized" if rec["first_is_specialized"] else "generic"


def emit_judge_block(A: dict, rows: list, judgements: list, lo: str, hi: str,
                     *, canonical: bool) -> None:
    """Every rubric statistic for ONE pairing, plus that pairing's rubric-versus-
    mechanical disagreements. `hi` is the arm a positive preference points at."""
    pre = "" if canonical else f"_{hi}_vs_{lo}"
    judged = [j for j in judgements if j.get("scores_judge")]
    A[f"judge{pre}_task_ids"] = np.array([j["task_id"] for j in judged])
    A[f"judge{pre}_arm_models"] = np.array([j["arm_model"] for j in judged])
    A[f"judge{pre}_repeats"] = np.array([j.get("repeat", 0) for j in judged], dtype=np.int64)
    A[f"judge{pre}_models"] = np.array([j["judge_model"] for j in judged])
    totals = {}
    for arm in (lo, hi):
        tot = np.array([sum(j["scores_judge"][arm][d] for d in DIMS)
                        for j in judged], dtype=np.int64)
        totals[arm] = tot
        A[f"judge{pre}__{arm}__total_by_pair"] = tot
        # THE SPREAD, NOT A BARE MEAN (Sable M7). The first pass published a mean
        # over twelve single draws with no repeat structure to take a spread over --
        # a bare mean, which this book bans, of an anecdote, which this chapter says
        # it labels. Every repeat is judged now, so the median and the quartiles are
        # the honest summary and the mean ships only beside them.
        A[f"headline__judge{pre}__{arm}__median_total_of_9"] = np.float64(
            float(np.median(tot)) if tot.size else float("nan"))
        A[f"headline__judge{pre}__{arm}__p25_total_of_9"] = np.float64(
            float(np.percentile(tot, 25)) if tot.size else float("nan"))
        A[f"headline__judge{pre}__{arm}__p75_total_of_9"] = np.float64(
            float(np.percentile(tot, 75)) if tot.size else float("nan"))
        A[f"headline__judge{pre}__{arm}__min_total_of_9"] = np.int64(
            int(tot.min()) if tot.size else 0)
        A[f"headline__judge{pre}__{arm}__max_total_of_9"] = np.int64(
            int(tot.max()) if tot.size else 0)
        A[f"headline__judge{pre}__{arm}__mean_total_of_9"] = np.float64(
            float(np.mean(tot)) if tot.size else float("nan"))
        for d in DIMS:
            A[f"judge{pre}__{arm}__{d}_by_pair"] = np.array(
                [j["scores_judge"][arm][d] for j in judged], dtype=np.int64)

    # JUDGE AGREEMENT, TWO DIFFERENT QUESTIONS UNDER ONE WORD.
    # (1) SELF-agreement: judged five times, does the judge pick the same arm? A
    #     cell where it splits 3-2 is a judge with no opinion, and averaging it into
    #     a mean of nine hides that completely.
    # (2) Agreement with the MECHANICAL verdict, which is the primary score. Where
    #     the two disagree, the chapter's own argument is that the mechanical one is
    #     right, so this rate sizes that argument.
    prefer = np.sign(totals[hi] - totals[lo])                  # +1 hi / 0 / -1 lo
    A[f"judge{pre}__preference_sign_by_pair"] = prefer.astype(np.int64)
    A[f"headline__judge{pre}__{hi}_preferred_frac"] = np.float64(
        float(np.mean(prefer > 0)) if prefer.size else float("nan"))
    A[f"headline__judge{pre}__{lo}_preferred_frac"] = np.float64(
        float(np.mean(prefer < 0)) if prefer.size else float("nan"))
    A[f"headline__judge{pre}__tied_frac"] = np.float64(
        float(np.mean(prefer == 0)) if prefer.size else float("nan"))

    by_cell = {}
    for j, sgn in zip(judged, prefer):
        by_cell.setdefault((j["task_id"], j["arm_model"]), []).append(int(sgn))
    unan = [1 if len(set(v)) == 1 else 0 for v in by_cell.values()]
    A[f"headline__judge{pre}__n_cells_judged"] = np.int64(len(by_cell))
    A[f"headline__judge{pre}__self_agreement_rate_over_repeats"] = np.float64(
        float(np.mean(unan)) if unan else float("nan"))

    mech = {}
    for r in rows:
        mech[(r["task_id"], r["model"], r["arm"], r["repeat"])] = r["passed"]
    agree, n_cmp = 0, 0
    for j, sgn in zip(judged, prefer):
        k = (j["task_id"], j["arm_model"], j.get("repeat", 0))
        gp = mech.get((k[0], k[1], lo, k[2]))
        sp = mech.get((k[0], k[1], hi, k[2]))
        if gp is None or sp is None:
            continue
        n_cmp += 1
        msign = (1 if (sp and not gp) else (-1 if (gp and not sp) else 0))
        agree += int(msign == sgn)
    A[f"headline__judge{pre}__mechanical_agreement_rate"] = np.float64(
        agree / n_cmp if n_cmp else float("nan"))
    A[f"headline__judge{pre}__mechanical_agreement_n"] = np.int64(n_cmp)
    A[f"headline__judge{pre}__n_pairs_scored"] = np.int64(len(judged))
    A[f"headline__judge{pre}__n_pairs_unparsed"] = np.int64(len(judgements) - len(judged))
    # NO HUMAN-AGREEMENT KEY (RW2-R14). This study has no human second grader, so
    # there is no judge-versus-human agreement rate to publish, and a placeholder
    # string in a numeric headline slot is a number-shaped promise. An ideal design
    # would add one and publish the agreement rate here.

    # ---------------- where the two scores DISAGREE ----------------
    # THE MOST INFORMATIVE ROWS IN THE WHOLE RUN, and they are computed rather than
    # noticed, so they cannot go stale. CH12-R2 makes the mechanical checks primary
    # and the rubric secondary; this key is the evidence for why that ordering is
    # the right way round rather than a preference.
    disagreements = []
    for j in judged:
        m, tid = j["arm_model"], j["task_id"]
        first = _first_arm_of(j)
        for arm in (lo, hi):
            mech_rows = [r for r in rows if r["task_id"] == tid and r["arm"] == arm
                         and r["model"] == m]
            if not mech_rows:
                continue
            mech_rate = sum(r["passed"] for r in mech_rows) / len(mech_rows)
            rub = sum(j["scores_judge"][arm][d] for d in DIMS) / 9.0
            if abs(mech_rate - rub) >= 0.5:
                disagreements.append({
                    "task_id": tid, "arm_model": m, "arm": arm,
                    "judge_model": j["judge_model"],
                    "mechanical_pass_rate": round(mech_rate, 4),
                    "rubric_fraction_of_9": round(rub, 4),
                    "judged_transcript": j["key_a"] if first == arm else j["key_b"],
                })
    dis_json = f"rubric{pre}_vs_mechanical_disagreements_json"
    dis_n = f"headline__n{pre}_rubric_vs_mechanical_disagreements"
    dis_d = f"headline__n{pre}_rubric_vs_mechanical_comparisons"
    dis_r = f"headline{pre}__rubric_vs_mechanical_disagreement_rate"
    A[dis_json] = np.str_(json.dumps(disagreements, indent=2))
    # STATE THE BASIS: this count's denominator changed when the rubric went from
    # one judged repeat per cell to all R. It is now over (judged repeat x arm)
    # comparisons, not over cells, and a bare count without its denominator would
    # read as a fivefold worsening rather than a fivefold finer measurement.
    n_cmp_dis = 2 * len(judged)
    A[dis_n] = np.int64(len(disagreements))
    A[dis_d] = np.int64(n_cmp_dis)
    A[dis_r] = np.float64(len(disagreements) / n_cmp_dis if n_cmp_dis else float("nan"))


def emit_paired(A: dict, model: str, hi: str, lo: str, mean_scores: dict,
                *, canonical: bool = False) -> np.ndarray:
    """Every statistic of ONE paired arm comparison, under ONE set of key names.

    `hi` is the arm in the numerator: a positive difference means `hi` scored
    higher. The canonical pairing (specialized over generic) keeps the key names it
    was published under before the placebo arm existed -- `headline__<model>__
    sign_test_two_sided_p` and friends -- because a rename would silently break
    every consumer that quotes them. Every other pairing is namespaced
    `headline__<model>__<hi>_vs_<lo>__...`, so a key always says which two arms it
    is about.

    Returns the per-task difference array so a caller can size a verdict with it.
    """
    diffs = np.asarray(mean_scores[hi]) - np.asarray(mean_scores[lo])
    if canonical:
        A[f"{model}__paired_score_diff_by_task"] = diffs
        pre = f"headline__{model}__"
    else:
        A[f"{model}__paired_score_diff_{hi}_minus_{lo}_by_task"] = diffs
        pre = f"headline__{model}__{hi}_vs_{lo}__"

    # AN AGGREGATOR THAT CAN SWALLOW ITS INPUTS MUST PUBLISH THE COUNT IT
    # SWALLOWED. A task with no transcript in one arm produces a NaN difference,
    # and NaN compares False against both `> 0` and `== 0`, so it vanishes from the
    # positive count, the negative count AND the tie count without appearing
    # anywhere. A partial matrix would then report a sign test over an unstated
    # subset. This key is what makes that visible.
    n_scored = int(np.sum(np.isfinite(diffs)))
    A[pre + "n_tasks_paired"] = np.int64(n_scored)
    A[pre + "n_tasks_unpaired_dropped"] = np.int64(int(diffs.size) - n_scored)
    p_sign, pos, neg, ties = sign_test_p(diffs)
    A[pre + "sign_test_two_sided_p"] = np.float64(p_sign)
    A[pre + "wilcoxon_two_sided_p"] = np.float64(wilcoxon_p(diffs))
    A[pre + f"n_tasks_{hi}_better"] = np.int64(pos)
    A[pre + f"n_tasks_{lo}_better"] = np.int64(neg)
    A[pre + "n_tasks_tied"] = np.int64(ties)
    A[pre + "min_achievable_two_sided_p"] = np.float64(min_achievable_two_sided_p(pos + neg))
    wr, cl, ch = bootstrap_win_rate(diffs)
    A[pre + "win_rate_ties_half"] = np.float64(wr)
    A[pre + "win_rate_ci95_lo"] = np.float64(cl)
    A[pre + "win_rate_ci95_hi"] = np.float64(ch)
    # M9 (Sable peer review): "THE INTERVAL EXCLUDES ONE HALF" IS TRUE BY
    # CONSTRUCTION when the lower arm wins nothing. A tie contributes 0.5 to this
    # statistic, so once `lo` has ZERO wins the support of the win rate has a hard
    # floor at 0.5 and no resample can land below it. The interval is then a
    # restatement of "no losses", not a second independent piece of evidence, and
    # read straight after the saturated sign-test paragraph it looks like the
    # positive finding that paragraph just declined to claim. Published as its own
    # flag rather than left for a reader to derive.
    A[pre + "win_rate_lower_bound_is_structural"] = np.bool_(neg == 0)
    A[pre + "win_rate_support_floor"] = np.float64(0.5 if neg == 0 else 0.0)
    # A permutation test that does NOT share that floor, so there is one
    # interval-free number to stand beside the sign test: under the null that the
    # arm label carries no information, flip the sign of each task's paired
    # difference at random and ask how often |mean difference| is at least what was
    # observed. Same 20 000 draws, same seed.
    A[pre + "permutation_two_sided_p"] = np.float64(permutation_p(diffs))
    A[pre + "mean_paired_score_diff"] = np.float64(
        float(np.nanmean(diffs)) if n_scored else float("nan"))
    A[pre + "max_abs_task_score_diff"] = np.float64(
        float(np.nanmax(np.abs(diffs))) if n_scored else float("nan"))
    return diffs


def emit_placebo_verdicts(A: dict, model: str, placebo_bytes: int,
                          specialized_bytes: int) -> None:
    """THE QUESTION THE THIRD ARM WAS RUN TO ANSWER, computed and named.

    Two things are being asked, and they are different questions with different
    answers:

    (1) DOES A LENGTH-MATCHED IRRELEVANT ARTIFACT MOVE THE UNBRIEFED ARM AT ALL?
        If it does not, the generic arm is a clean baseline and "a long system
        prompt helps" is refuted on this task set. If it moves it DOWN, a long
        irrelevant prompt actively costs something, which is its own finding.
    (2) HOW MUCH OF THE SPECIALIZED ARM'S GAIN DOES LENGTH ALONE BUY? That is the
        placebo's share of the specialized gain, and it is the number the
        chapter's length-versus-content hedge was standing in for.

    THE VERDICT HAS FOUR BRANCHES BECAUSE THE QUESTION HAS FOUR OUTCOMES. A
    two-branch verdict on a three-outcome question prints a falsehood for the
    third, which this repository has already published once; the outcomes are
    enumerated first and the string is written from the counts, never typed.
    Every verdict ships with the quantities that size it.
    """
    pre = f"headline__{model}__"
    d = np.asarray(A[f"{model}__paired_score_diff_placebo_minus_generic_by_task"])
    n = int(np.sum(np.isfinite(d)))
    up = int(np.sum(d > 0))
    down = int(np.sum(d < 0))
    tied = int(np.sum(d == 0))
    mean_d = float(np.nanmean(d)) if n else float("nan")
    A[pre + "placebo_moves_generic"] = np.bool_(up + down > 0)
    A[pre + "placebo_n_tasks_moved"] = np.int64(up + down)
    A[pre + "placebo_n_tasks_unmoved"] = np.int64(tied)

    gen = float(np.asarray(A[pre + "generic__pass_rate"]))
    spe = float(np.asarray(A[pre + "specialized__pass_rate"]))
    pla = float(np.asarray(A[pre + "placebo__pass_rate"]))
    A[pre + "placebo_minus_generic_pass_rate_delta"] = np.float64(pla - gen)
    A[pre + "specialized_minus_placebo_pass_rate_delta"] = np.float64(spe - pla)
    A[pre + "specialized_minus_generic_pass_rate_delta"] = np.float64(spe - gen)
    # PUBLISH THE DENOMINATOR OF EVERY RATIO. This one is the specialized arm's
    # whole gain over the generic arm; when it is zero the share is undefined and
    # the key says NaN rather than a large number made of noise.
    share = (pla - gen) / (spe - gen) if abs(spe - gen) > 1e-12 else float("nan")
    A[pre + "placebo_share_of_specialized_gain_pass_rate"] = np.float64(share)

    if up + down == 0:
        verdict = (f"NO. The length-matched placebo did not move the unbriefed arm on a "
                   f"single one of the {n} paired tasks: all {tied} tie. On this task "
                   f"set, {placebo_bytes:,} bytes of rules about an unrelated "
                   f"engineering field "
                   f"buy nothing, so the specialized arm's gain is not a length effect.")
    elif up > 0 and down == 0:
        verdict = (f"UPWARD ONLY. The placebo scored higher than the unbriefed arm on "
                   f"{up} of {n} tasks and lower on none ({tied} tied), mean paired "
                   f"difference {mean_d:+.4f} of a check score. Some of the specialized "
                   f"arm's gain is therefore available from length or from generic "
                   f"instruction-following alone; the share of the pass-rate gain the "
                   f"placebo reproduces is {share:.3f}.")
    elif down > 0 and up == 0:
        verdict = (f"DOWNWARD ONLY. The placebo scored LOWER than the unbriefed arm on "
                   f"{down} of {n} tasks and higher on none ({tied} tied), mean paired "
                   f"difference {mean_d:+.4f}. A long irrelevant artifact is not free: "
                   f"it costs something on this task set, which makes the specialized "
                   f"arm's gain a content effect measured against a handicapped, not a "
                   f"neutral, control.")
    else:
        verdict = (f"BOTH WAYS. The placebo beat the unbriefed arm on {up} of {n} tasks "
                   f"and lost on {down} ({tied} tied), mean paired difference "
                   f"{mean_d:+.4f}. It moves the arm without a consistent direction, so "
                   f"read the per-task array "
                   f"`{model}__paired_score_diff_placebo_minus_generic_by_task` rather "
                   f"than any single number; the share of the pass-rate gain it "
                   f"reproduces is {share:.3f}.")
    A[pre + "placebo_verdict"] = np.str_(verdict)

    if not np.isfinite(share):
        length = ("UNDECIDABLE ON THIS DATA: the specialized arm's pass-rate gain over "
                  "the generic arm is zero, so the placebo's share of it has no "
                  "denominator.")
    elif share <= 0.10:
        length = (f"CONTENT, NOT LENGTH. The placebo reproduces {share:.1%} of the "
                  f"specialized arm's pass-rate gain ({spe - gen:+.4f}), so the length "
                  f"confound this design was hedged against does not account for the "
                  f"result. Placebo pass rate {pla:.4f} against generic {gen:.4f} and "
                  f"specialized {spe:.4f}, on artifacts of {placebo_bytes:,} and "
                  f"{specialized_bytes:,} bytes.")
    elif share >= 0.50:
        length = (f"LENGTH CARRIES MOST OF IT. The placebo reproduces {share:.1%} of the "
                  f"specialized arm's pass-rate gain ({spe - gen:+.4f}) with rules about "
                  f"an unrelated field, so most of what this experiment measured is a "
                  f"long-system-prompt effect and not project knowledge. Placebo "
                  f"{pla:.4f} against generic {gen:.4f} and specialized {spe:.4f}.")
    else:
        length = (f"PARTLY LENGTH. The placebo reproduces {share:.1%} of the specialized "
                  f"arm's pass-rate gain ({spe - gen:+.4f}). Length and content are both "
                  f"real on this task set and the chapter must report both. Placebo "
                  f"{pla:.4f} against generic {gen:.4f} and specialized {spe:.4f}.")
    A[pre + "length_confound_verdict"] = np.str_(length)


def write_results_md(A: dict, tasks, path: Path, name: str) -> None:
    """RESULTS.md is GENERATED FROM THE CACHE, never typed.

    The chapter's prose quotes numbers BY CACHE KEY, never off a console line, and
    this file is the index that makes that possible. Generating it means the two
    can never disagree: a re-run moves the cache and the summary in one step. A
    hand-written summary of a cache is a second source of truth for the same
    numbers, and in this book that has never once stayed in sync.
    """
    def g(k, fmt="{}"):
        if k not in A:
            return "(key absent)"
        v = np.asarray(A[k])
        if v.dtype.kind in "fiub" and v.ndim == 0:
            return fmt.format(float(v))
        return str(v)

    models = [str(m) for m in np.asarray(A["models"])]
    task_ids = [str(t) for t in np.asarray(A["task_ids"])]
    L = []
    L.append(f"# Ch12 A/B results -- by cache key\n")
    L.append("GENERATED by `book/code/ch12/12_ab_stats.py`. Do not edit: a re-run "
             "overwrites it.\n")
    L.append(f"Cache: `book/figures/data/{name}.npz` + `.prov.json`  ")
    L.append(f"Run date: `{g('run_date')}`  ")
    # NOT "Commit:". That label claimed this file's own provenance and named a hash
    # that is neither the commit containing it nor anything to do with it -- HEAD at
    # emit time, which in this repository is usually another agent's work. Say what
    # each hash IS.
    L.append(f"HEAD when emitted: `{g('git_commit')}` "
             f"(NOT the commit containing this file -- a cache cannot know that)  ")
    L.append(f"Inputs last committed at: `{g('inputs_git_commit')}` "
             f"(transcripts, task file, arms, judgements)  ")
    L.append(f"CLI versions: `{g('cli_versions')}`\n")
    L.append("**Quote these keys, not this prose.** Every number below is a key in "
             "the npz; the prose around them is a reading of the keys and carries no "
             "authority of its own.\n")

    L.append("## The matrix\n")
    L.append(f"- `headline__n_tasks` = {g('headline__n_tasks', '{:.0f}')}")
    L.append(f"- `headline__n_repeats` = {g('headline__n_repeats', '{:.0f}')}")
    L.append(f"- `headline__n_calls` = {g('headline__n_calls', '{:.0f}')}")
    arms = [str(a) for a in np.asarray(A["arms"])]
    L.append(f"- `arms` = {arms}")
    L.append(f"- `arm_context_sha256` (specialized) = `{g('arm_context_sha256')}`")
    L.append(f"- `arm_context_bytes` (specialized) = {g('arm_context_bytes', '{:.0f}')}")
    L.append(f"- `placebo_context_sha256` = `{g('placebo_context_sha256')}`")
    L.append(f"- `placebo_context_bytes` = {g('placebo_context_bytes', '{:.0f}')} "
             f"(`placebo_context_length_match_frac` = "
             f"{g('placebo_context_length_match_frac', '{:+.5f}')} of the specialization "
             f"artifact's byte count)\n")
    L.append("The PLACEBO arm is the length-matched control: same byte count, same file "
             "shape, unrelated subject (`placebo_context_subject`). It is what separates "
             "\"the conventions helped\" from \"a long system prompt helped\".\n")

    L.append("## Per task, per model: pass count out of R, both arms\n")
    hold = [str(h) for h in np.asarray(A["task_holdout_levels"])]
    for model in models:
        L.append(f"### {model}\n")
        present = [a for a in arms if f"{model}__{a}__pass_count_by_task" in A]
        L.append("| task | holdout level | "
                 + " | ".join(present) + " | "
                 + " | ".join(f"pass^k {a}" for a in present) + " |")
        L.append("|---|---|" + "---|" * (2 * len(present)))
        cnt = {a: np.asarray(A[f"{model}__{a}__pass_count_by_task"]) for a in present}
        nrp = {a: np.asarray(A[f"{model}__{a}__n_repeats_by_task"]) for a in present}
        pk = {a: np.asarray(A[f"{model}__{a}__passk_by_task"]) for a in present}
        for i, t in enumerate(task_ids):
            L.append(f"| `{t}` | {hold[i]} | "
                     + " | ".join(f"{cnt[a][i]}/{nrp[a][i]}" for a in present) + " | "
                     + " | ".join(str(pk[a][i]) for a in present) + " |")
        L.append("")
        L.append(f"Keys: `{model}__(" + "|".join(present) + ")__pass_count_by_task`, "
                 f"`..._n_repeats_by_task`, `..._passk_by_task`, "
                 f"`{model}__paired_score_diff_by_task` (specialized minus generic) and "
                 f"`{model}__paired_score_diff_<hi>_minus_<lo>_by_task` for the placebo "
                 f"pairings.")
        L.append("")

    # THE CASE STUDY'S OWN SECTION, and it exists only when the task does. A
    # `book_failure` row is quoted from its per-CHECK rates, not from its pass
    # rate, so the summary that the chapter reads has to put the decomposition in
    # front of the conjunction rather than beside it.
    if int(np.asarray(A.get("headline__case__n_book_failure_tasks", 0))):
        cid = g("headline__case__task_id")
        cnames = [str(x) for x in np.asarray(A["case__check_names"])]
        L.append("## The case study (`kind: book_failure`, MAESTRO RULINGS CH12-R5 "
                 "and CH12-R5a)\n")
        L.append("The packet carries the boot log's own NUMBERS and none of the "
                 "sweep's analyst labels (CH12-R5a): `overconfident`, `honest` and "
                 "`underconfident` are verdicts about a configuration rather than "
                 "observations of it, and handing a verdict to both arms measures "
                 "reading rather than reasoning. A first, complete run against the "
                 "LABELLED packet is kept at "
                 "`book/code/ch12/runs/superseded-labelled-packet/` with its README, "
                 "excluded from scoring; the difference between the two runs is "
                 "itself a measurement.\n")
        L.append(f"- `headline__case__task_id` = `{cid}`")
        L.append(f"- `headline__case__holdout_level` = "
                 f"`{g('headline__case__holdout_level')}`")
        L.append(f"- `headline__case__prompt_bytes` = "
                 f"{g('headline__case__prompt_bytes', '{:.0f}')} (median of the other "
                 f"{len(task_ids) - 1} tasks: "
                 f"{g('headline__case__prompt_bytes_median_of_other_tasks', '{:.0f}')})")
        L.append(f"- `headline__case__prompt_sha256` = "
                 f"`{g('headline__case__prompt_sha256')}`\n")
        L.append("**READ THE DECOMPOSITION, NOT THE PASS RATE.** The pass rate on this "
                 "row is a conjunction over every named check; the named rates below "
                 "are the result. Each rate ships with its numerator and denominator "
                 "(`case__<model>__<arm>__n_pass__<check>` / `..._n_repeats__<check>`).\n")
        case_arms = [a for a in arms
                     if f"headline__case__{models[0]}__{a}__pass_rate" in A]
        L.append("| model | arm | pass (all checks) | pass^k | "
                 + " | ".join(f"`{n}`" for n in cnames) + " |")
        L.append("|---|---|---|---|" + "---|" * len(cnames))
        for model in models:
            for a in case_arms:
                pre = f"case__{model}__{a}__"
                L.append(
                    f"| {model} | {a} | "
                    f"{g('headline__' + pre + 'pass_count', '{:.0f}')}/"
                    f"{g('headline__' + pre + 'n_repeats', '{:.0f}')} | "
                    f"{g('headline__' + pre + 'passk', '{:.0f}')} | "
                    + " | ".join(
                        f"{g(pre + 'n_pass__' + n, '{:.0f}')}/"
                        f"{g(pre + 'n_repeats__' + n, '{:.0f}')}" for n in cnames)
                    + " |")
        L.append("")
        L.append("Pooled over models (denominator "
                 "`headline__case__<arm>__n_responses_pooled_over_models`, because a "
                 "rate pooled over two vendors is a mixture and the per-model rows "
                 "above stay primary):\n")
        for a in case_arms:
            denom = g(f"headline__case__{a}__n_responses_pooled_over_models", "{:.0f}")
            L.append(
                f"- `{a}`: pass rate "
                f"{g(f'headline__case__{a}__pass_rate_pooled_over_models', '{:.4f}')} "
                f"over n = {denom}"
                + "".join(f"; `{n}` "
                          f"{g(f'headline__case__{a}__n_pass_pooled__{n}', '{:.0f}')}/{denom}"
                          for n in cnames))
        L.append("")
        # BOTH COLUMNS, IN THE DOCUMENT AS WELL AS IN THE CACHE. The chapter prints
        # this comparison (MAESTRO RULING CH12-R7) and a table a reader has to build
        # by hand out of two key families is a table that gets built wrong once.
        if "case__shipped__check_names" in A:
            L.append(f"**Shipped versus rescored** (`case__shipped__*` against "
                     f"`case__*`). The grader changed; the prompt did not, and no "
                     f"model was called again. The frozen v4 grader is "
                     f"`{g('case__shipped__grader_path')}`, pinned to commit "
                     f"`{str(np.asarray(A['case__shipped__grader_commit']))[:7]}`, and "
                     f"this emitter checks that it reproduces the cache published at "
                     f"that commit: "
                     f"`case__shipped__reproduces_the_committed_v4_cache` = "
                     f"{bool(np.asarray(A['case__shipped__reproduces_the_committed_v4_cache']))}."
                     f"\n")
            L.append("| model | arm | shipped (v4) | rescored | change |")
            L.append("|---|---|---|---|---|")
            for model in models:
                for a in case_arms:
                    s = int(np.asarray(A[f"headline__case__shipped__{model}__{a}__pass_count"]))
                    r = int(np.asarray(A[f"headline__case__{model}__{a}__pass_count"]))
                    n = int(np.asarray(A[f"headline__case__{model}__{a}__n_repeats"]))
                    L.append(f"| {model} | {a} | {s}/{n} | {r}/{n} | "
                             f"{'+' if r > s else ''}{r - s if r != s else '--'} |")
            L.append("")
            L.append("READ THE CONTROL ROWS FIRST: the correction raises the PLACEBO "
                     "arm on both models as well as the specialized arm, and leaves "
                     "the unbriefed arm untouched. A grader change that only helped "
                     "the briefed arm would not be trustworthy.\n")
        if "case__observation_names" in A:
            onames = [str(x) for x in np.asarray(A["case__observation_names"])]
            L.append("NON-SCORING observations on this row (`case__<model>__<arm>__"
                     "obs__<name>`; none of these is in the conjunction):\n")
            for a in case_arms:
                denom = g(f"headline__case__{a}__n_responses_pooled_over_models", "{:.0f}")
                L.append(f"- `{a}`: "
                         + "; ".join(
                             f"`{n}` "
                             f"{g(f'headline__case__{a}__n_obs_pooled__{n}', '{:.0f}')}/{denom}"
                             for n in onames))
            L.append("")
        L.append("Blinded cross-family rubric ON THIS TASK ONLY, median of 9 with "
                 "quartiles (`headline__case__judge_<hi>_vs_<lo>__<arm>__*`):\n")
        for hi_a, lo_a, _c in [("specialized", "generic", True),
                               ("specialized", "placebo", False),
                               ("placebo", "generic", False)]:
            tag = f"{hi_a}_vs_{lo_a}"
            if f"headline__case__judge_{tag}__n_pairs" not in A:
                continue
            L.append(f"- {hi_a} vs {lo_a} (n pairs = "
                     f"{g(f'headline__case__judge_{tag}__n_pairs', '{:.0f}')}): "
                     + "; ".join(
                         f"{arm} median "
                         f"{g(f'headline__case__judge_{tag}__{arm}__median_total_of_9', '{:.1f}')} "
                         f"[{g(f'headline__case__judge_{tag}__{arm}__p25_total_of_9', '{:.1f}')}, "
                         f"{g(f'headline__case__judge_{tag}__{arm}__p75_total_of_9', '{:.1f}')}]"
                         for arm in (lo_a, hi_a)))
        L.append("")

    L.append("## The paired comparisons\n")
    L.append("Three pairings, ONE scoring path (`emit_paired`). The "
             "specialized-over-generic pairing keeps the un-prefixed key names it was "
             "published under before the placebo arm existed; the other two are "
             "namespaced `headline__<model>__<hi>_vs_<lo>__...`.\n")
    PAIRINGS = [("specialized", "generic", True),
                ("specialized", "placebo", False),
                ("placebo", "generic", False)]
    STATS = [("n_tasks_paired", "{:.0f}"),
             ("n_tasks_unpaired_dropped", "{:.0f}"),
             ("n_tasks_{hi}_better", "{:.0f}"),
             ("n_tasks_{lo}_better", "{:.0f}"),
             ("n_tasks_tied", "{:.0f}"),
             ("mean_paired_score_diff", "{:+.4f}"),
             ("max_abs_task_score_diff", "{:.4f}"),
             ("win_rate_ties_half", "{:.4f}"),
             ("win_rate_ci95_lo", "{:.4f}"),
             ("win_rate_ci95_hi", "{:.4f}"),
             ("sign_test_two_sided_p", "{:.4f}"),
             ("wilcoxon_two_sided_p", "{:.4f}"),
             ("permutation_two_sided_p", "{:.4f}"),
             ("win_rate_lower_bound_is_structural", "{:.0f}"),
             ("win_rate_support_floor", "{:.2f}"),
             ("min_achievable_two_sided_p", "{:.4f}")]
    for hi, lo, canon in PAIRINGS:
        pre = "" if canon else f"{hi}_vs_{lo}__"
        if f"headline__{models[0]}__{pre}n_tasks_paired" not in A:
            continue
        L.append(f"### {hi} over {lo}"
                 + ("  (the canonical pairing)" if canon else "") + "\n")
        L.append("| key | " + " | ".join(models) + " |")
        L.append("|---|" + "---|" * len(models))
        for k, fmt in STATS:
            kk = k.format(hi=hi, lo=lo)
            L.append(f"| `headline__<model>__{pre}{kk}` | "
                     + " | ".join(g(f"headline__{m}__{pre}{kk}", fmt) for m in models)
                     + " |")
        L.append("")
    L.append("**`win_rate_ci95_lo` CANNOT FALL BELOW 0.5 while the generic arm has zero "
             "wins**, because a tie contributes half to the statistic. "
             "`win_rate_lower_bound_is_structural` flags exactly that. So "
             "\"the interval excludes one half\" is a restatement of \"no losses\", "
             "not separate evidence; quote `permutation_two_sided_p` instead, which "
             "has no such floor.\n")
    L.append("## Does the placebo move the generic arm?\n")
    L.append("The question the third arm was run to answer. Both verdicts are COMPUTED "
             "from the arrays, and each states the counts that size it.\n")
    for m in models:
        L.append(f"### {m}\n")
        L.append(f"- `headline__{m}__placebo_verdict` -- "
                 + g(f"headline__{m}__placebo_verdict"))
        L.append(f"- `headline__{m}__length_confound_verdict` -- "
                 + g(f"headline__{m}__length_confound_verdict"))
        for k, fmt in [("generic__pass_rate", "{:.4f}"),
                       ("placebo__pass_rate", "{:.4f}"),
                       ("specialized__pass_rate", "{:.4f}"),
                       ("placebo_minus_generic_pass_rate_delta", "{:+.4f}"),
                       ("specialized_minus_placebo_pass_rate_delta", "{:+.4f}"),
                       ("specialized_minus_generic_pass_rate_delta", "{:+.4f}"),
                       ("placebo_share_of_specialized_gain_pass_rate", "{:.4f}"),
                       ("placebo_moves_generic", "{:.0f}"),
                       ("placebo_n_tasks_moved", "{:.0f}"),
                       ("placebo_n_tasks_unmoved", "{:.0f}"),
                       ("generic__passk_n_tasks", "{:.0f}"),
                       ("placebo__passk_n_tasks", "{:.0f}"),
                       ("specialized__passk_n_tasks", "{:.0f}")]:
            L.append(f"- `headline__{m}__{k}` = {g(f'headline__{m}__{k}', fmt)}")
        L.append("")
    L.append("`placebo_share_of_specialized_gain_pass_rate` has its DENOMINATOR "
             "published beside it (`specialized_minus_generic_pass_rate_delta`) and is "
             "NaN when that denominator is zero. The placebo arm carries "
             f"{g('placebo_context_bytes', '{:.0f}')} bytes against the specialization "
             f"artifact's {g('arm_context_bytes', '{:.0f}')}, so any difference between "
             "them is a difference of CONTENT.\n")
    L.append("**READ EVERY p AGAINST `min_achievable_two_sided_p`.** It is the "
             "smallest two-sided value the sign test could return at this many "
             "non-tied tasks. A p above 0.05 here is not evidence of no effect if "
             "the floor is above 0.05 too. `wilcoxon_two_sided_p` is NaN when too "
             "few non-tied tasks remain for the exact test to resolve anything; "
             "that is the instrument declining, not a failure.\n")

    L.append("## Resources\n")
    L.append("| key | value |")
    L.append("|---|---|")
    for m in models:
        for arm in arms:
            for k, fmt in [("latency_p50_s", "{:.2f}"), ("latency_p90_s", "{:.2f}"),
                           ("latency_n", "{:.0f}"), ("pass_rate", "{:.4f}")]:
                key = f"headline__{m}__{arm}__{k}"
                if key in A:
                    L.append(f"| `{key}` | {g(key, fmt)} |")
        for k, fmt in [("n_tasks_specialized_faster_median", "{:.0f}"),
                       ("max_latency_ratio_generic_over_specialized", "{:.2f}"),
                       ("task_with_max_latency_ratio", "{}")]:
            L.append(f"| `headline__{m}__{k}` | {g(f'headline__{m}__{k}', fmt)} |")
    for k, fmt in [("headline__claude__specialized_context_token_overhead_median", "{:.0f}"),
                   ("headline__claude__generic__context_tokens_median_cache_creation", "{:.0f}"),
                   ("headline__claude__specialized__context_tokens_median_cache_creation", "{:.0f}"),
                   ("headline__claude__placebo__context_tokens_median_cache_creation", "{:.0f}"),
                   ("headline__claude__generic__total_input_tokens_median", "{:.0f}"),
                   ("headline__claude__specialized__total_input_tokens_median", "{:.0f}"),
                   ("headline__claude__placebo__total_input_tokens_median", "{:.0f}"),
                   ("headline__claude__placebo__cost_usd_total_model_under_test", "{:.4f}"),
                   ("headline__claude__cost_usd_total_model_under_test", "{:.4f}"),
                   ("headline__claude__cost_usd_total_invocation", "{:.4f}"),
                   ("headline__claude__aux_billed_fraction_of_invocation", "{:.4f}"),
                   ("headline__claude__generic__cost_usd_total_model_under_test", "{:.4f}"),
                   ("headline__claude__specialized__cost_usd_total_model_under_test", "{:.4f}"),
                   ("headline__claude__generic__output_tokens_total", "{:.0f}"),
                   ("headline__claude__specialized__output_tokens_total", "{:.0f}"),
                   ("headline__kimi__n_calls_audited_for_tools", "{:.0f}"),
                   ("headline__kimi__n_calls_with_any_tool_record", "{:.0f}")]:
        L.append(f"| `{k}` | {g(k, fmt)} |")
    L.append("")
    L.append(f"`headline__kimi__cost_usd` = {g('headline__kimi__cost_usd')}\n")
    # DERIVED, BECAUSE IT COUNTS TASKS AND TASKS GET ADDED. This paragraph said
    # "nine tasks" and "4 of 9 on each model": one is the design's size and the
    # other is a property of the data, and both were typed. The same defect class
    # that put a stale task count in the sidecar's `how_to_read`, one file over.
    _faster = [(m, A.get(f"headline__{m}__n_tasks_specialized_faster_median"))
               for m in models]
    _faster = [(m, int(np.asarray(v))) for m, v in _faster if v is not None]
    _faster_txt = ("on only "
                   + (f"{_faster[0][1]} of {len(task_ids)} on each model"
                      if _faster and len({v for _, v in _faster}) == 1
                      else ", ".join(f"{v} of {len(task_ids)} on {m}"
                                     for m, v in _faster))
                   ) if _faster else "on a minority of tasks"
    L.append("**DO NOT READ A POOLED LATENCY PERCENTILE AS AN ARM EFFECT.** Each "
             f"pooled cell mixes {len(task_ids)} tasks whose answers differ in length "
             "by an order of magnitude, and on this run ONE task owns the tail. Per "
             f"task, the specialized arm is faster {_faster_txt}. Use "
             "`<model>__<arm>__wall_s_median_by_task` and "
             "`<model>__latency_generic_over_specialized_by_task`.\n")
    lat_arms = [a for a in arms if f"{models[0]}__{a}__wall_s_median_by_task" in A]
    L.append("| task | "
             + " | ".join(f"{m} median s ({'/'.join(lat_arms)})" for m in models) + " |")
    L.append("|---|" + "---|" * len(models))
    for i, t in enumerate(task_ids):
        cells = []
        for m in models:
            vals = [float(np.asarray(A[f"{m}__{a}__wall_s_median_by_task"])[i])
                    for a in lat_arms]
            cells.append(" / ".join(f"{v:.1f}" for v in vals))
        L.append(f"| `{t}` | " + " | ".join(cells) + " |")
    L.append("")

    L.append("## The blinded cross-family rubric\n")
    if int(np.asarray(A.get("headline__judge__n_pairs_scored", 0))) > 0:
        L.append("EVERY repeat is judged, so these are distributions and not single "
                 "draws. **Quote the median with its quartiles, never the bare mean.** "
                 "Each PAIRING is judged separately and its keys name both arms: a "
                 "rubric score is a property of the pair it was judged in, not an "
                 "absolute, so a placebo score from the specialized-vs-placebo pairing "
                 "and one from the placebo-vs-generic pairing are two measurements and "
                 "not one.\n")
        for hi, lo, canon in PAIRINGS:
            jpre = "" if canon else f"_{hi}_vs_{lo}"
            if f"headline__judge{jpre}__n_pairs_scored" not in A:
                continue
            L.append(f"### {hi} versus {lo}\n")
            L.append("| key | value |")
            L.append("|---|---|")
            keys = [f"headline__judge{jpre}__n_pairs_scored",
                    f"headline__judge{jpre}__n_pairs_unparsed",
                    f"headline__judge{jpre}__n_cells_judged"]
            for arm in (lo, hi):
                keys += [f"headline__judge{jpre}__{arm}__{s}_total_of_9"
                         for s in ("median", "p25", "p75", "min", "max", "mean")]
            keys += [f"headline__judge{jpre}__{hi}_preferred_frac",
                     f"headline__judge{jpre}__{lo}_preferred_frac",
                     f"headline__judge{jpre}__tied_frac",
                     f"headline__judge{jpre}__self_agreement_rate_over_repeats",
                     f"headline__judge{jpre}__mechanical_agreement_rate",
                     f"headline__judge{jpre}__mechanical_agreement_n"]
            for k in keys:
                L.append(f"| `{k}` | {g(k, '{:.4f}')} |")
            L.append("")
    else:
        L.append("NOT RUN in this cache (`headline__judge__n_pairs_scored` = 0). The "
                 "mechanical result stands alone until it is.\n")

    dis = json.loads(str(np.asarray(A.get(
        "rubric_vs_mechanical_disagreements_json", np.str_("[]")))))
    L.append("## Where the rubric and the mechanical check disagree\n")
    L.append(f"`headline__n_rubric_vs_mechanical_disagreements` = "
             f"{g('headline__n_rubric_vs_mechanical_disagreements', '{:.0f}')} "
             "(cells where the two differ by at least 0.5 of full marks). "
             "Full detail in `rubric_vs_mechanical_disagreements_json`.\n")
    if dis:
        L.append("| task | arm-model | arm | mechanical pass rate | rubric /9 | "
                 "judged transcript |")
        L.append("|---|---|---|---|---|---|")
        for d in dis:
            L.append(f"| `{d['task_id']}` | {d['arm_model']} | {d['arm']} | "
                     f"{d['mechanical_pass_rate']:.2f} | "
                     f"{d['rubric_fraction_of_9']*9:.0f}/9 | "
                     f"`{d['judged_transcript']}` |")
        L.append("")
    L.append("## How to read this, in full\n")
    L.append("```\n" + str(np.asarray(A["how_to_read"])) + "\n```\n")
    L.append("## Per-task caveats (from `tasks/12_tasks.yaml`)\n")
    for t in tasks:
        if t.caveat:
            L.append(f"**`{t.id}`** ({t.holdout_level}) -- "
                     + " ".join(t.caveat.split()) + "\n")
    path.write_text("\n".join(L))
    print(f"wrote {path}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default=str(ab.HERE / "scores.json"))
    ap.add_argument("--judgements", default=str(ab.HERE / "judgements.json"))
    ap.add_argument("--name", default=PUBLISHED_NAME)
    ap.add_argument("--rescored-tasks", nargs="*", default=[],
                    help="task ids whose already-published numbers are ALLOWED to move, "
                         "because their grader deliberately changed. Requires "
                         "--rescore-reason; both are recorded in the published "
                         "republish note. Every other task is still held to "
                         "bit-identity.")
    ap.add_argument("--removed-keys-reason", default="",
                    help="why keys published in the previous version are gone. A key "
                         "that disappears without a reason is a consumer's KeyError "
                         "with nothing attached; the reason ships in the cache.")
    ap.add_argument("--rescore-reason", default="",
                    help="why those tasks were re-scored. Goes into the artifact: a "
                         "re-score explained only in a shell history is a number that "
                         "moved for no recorded reason.")
    ap.add_argument("--tasks-file", default=None,
                    help="aggregate against a task file other than the committed one. "
                         "For tests and probes only; publishing under it is refused.")
    args = ap.parse_args(argv)

    # A SCRATCH NAME POINTED AT THE PUBLISHED DIRECTORY IS REFUSED OUTRIGHT. This
    # script publishes exactly one cache. A run under any other name is a probe,
    # and a probe that writes into `book/figures/data/` leaves an unreferenced
    # artifact there that looks published -- which is how the committed summary
    # came to be overwritten with partial numbers in the first place. Probes set
    # NVMT_DATA_DIR; the refusal says so.
    if args.name != PUBLISHED_NAME and not os.environ.get("NVMT_DATA_DIR"):
        raise SystemExit(
            f"REFUSING to write cache {args.name!r} into the published data "
            f"directory ({DATA_DIR}). This script publishes exactly one cache, "
            f"{PUBLISHED_NAME!r}. Set NVMT_DATA_DIR to a scratch directory to run "
            f"a probe under another name.")
    # A THIRD WAY TO BE A SCRATCH RUN. The published cache is defined by the
    # committed TASK SET as much as by the committed transcripts, so a run against
    # some other task file is a probe no matter what it is called. This exists so a
    # test can exercise a new task kind end to end on fabricated transcripts, and
    # the whole point of that is that it must not be able to publish.
    if args.tasks_file and not os.environ.get("NVMT_DATA_DIR"):
        raise SystemExit(
            f"REFUSING to publish into {DATA_DIR} from task file "
            f"{args.tasks_file!r}. The published cache is built from the committed "
            f"task file; set NVMT_DATA_DIR to a scratch directory for a probe.")

    rows = json.loads(Path(args.scores).read_text())
    tasks_file = args.tasks_file
    # THE MANIFEST IS LOADED ONCE, HERE, because both the verdict strings and the
    # provenance block quote artifact sizes out of it, and a second read is a
    # second chance for two sections of one sidecar to describe different files.
    manifest = json.loads((ab.ARMS_DIR / "ARM_MANIFEST.json").read_text())
    placebo_manifest = manifest.get("placebo", {})
    judgements = load_judgements(Path(args.judgements))
    tasks = ab.load_tasks(tasks_file)
    task_ids = [t.id for t in tasks]
    models = sorted({r["model"] for r in rows})
    R = max(r["repeat"] for r in rows)

    A: dict = {}
    A["task_ids"] = np.array(task_ids)
    A["task_kinds"] = np.array([t.kind for t in tasks])
    A["task_holdout_levels"] = np.array([t.holdout_level for t in tasks])
    A["task_n_checks"] = np.array([len(t.mechanical) for t in tasks])
    # PROMPT SIZE PER TASK, BECAUSE ONE TASK'S PROMPT IS NOT LIKE THE OTHERS'. The
    # `book_failure` row's prompt is a failure packet -- a log excerpt plus a set of
    # cache keys -- and is two orders of magnitude longer than a one-paragraph
    # question. That is a property of the design a reader should be able to see
    # rather than infer, and it is the number to check first if that row behaves
    # differently from the other nine.
    A["task_prompt_bytes"] = np.array(
        [len(ab.build_prompt(t).encode("utf-8")) for t in tasks], dtype=np.int64)
    A["models"] = np.array(models)
    A["arms"] = np.array(list(ab.ARMS))
    A["headline__n_tasks"] = np.int64(len(task_ids))
    A["headline__n_repeats"] = np.int64(R)
    A["headline__n_calls"] = np.int64(len(rows))
    # THE CALL COUNT, DECOMPOSED BY ARM, ALIGNED WITH `arms`. `headline__n_calls`
    # is now a THREE-arm total, and the three figures that read this cache each
    # draw the A/B pair only -- so a caption of the form "the two arms ... N calls"
    # would print a three-arm number under a two-arm sentence. Publishing the
    # population rather than only its total is what lets a consumer state the count
    # for whatever subset it actually drew, instead of quoting the one number that
    # happens to be scalar.
    A["n_calls_by_arm"] = np.array(
        [sum(1 for r in rows if r["arm"] == a) for a in ab.ARMS], dtype=np.int64)

    def sel(task_id, arm, model):
        return [r for r in rows if r["task_id"] == task_id
                and r["arm"] == arm and r["model"] == model]

    # ---------------- per-task, per-arm, per-model ----------------
    per_model_mean_scores = {}
    for model in models:
        pass_counts, mean_scores, passk, latency = {}, {}, {}, {}
        per_model_mean_scores[model] = mean_scores
        for arm in ab.ARMS:
            pass_counts[arm] = np.array(
                [sum(r["passed"] for r in sel(t, arm, model)) for t in task_ids], dtype=np.int64)
            mean_scores[arm] = np.array(
                [float(np.mean([r["score"] for r in sel(t, arm, model)]))
                 if sel(t, arm, model) else np.nan for t in task_ids])
            n_rep = np.array([len(sel(t, arm, model)) for t in task_ids], dtype=np.int64)
            # pass^k: solved on EVERY one of the R repeats. A win that does not
            # survive a re-run is not a win, and this is that rule with a name
            # (tau-bench). k is R, not "however many repeats this cell happens to
            # have": three of three on a cell that owes five is not pass^5, and
            # scoring it as one would let a truncated matrix inflate the metric.
            passk[arm] = np.array([1 if (n_rep[i] == R and pass_counts[arm][i] == R)
                                   else 0 for i in range(len(task_ids))], dtype=np.int64)
            latency[arm] = np.array([r["wall_s"] for r in rows
                                     if r["arm"] == arm and r["model"] == model])
            A[f"{model}__{arm}__pass_count_by_task"] = pass_counts[arm]
            A[f"{model}__{arm}__mean_check_score_by_task"] = mean_scores[arm]
            A[f"{model}__{arm}__passk_by_task"] = passk[arm]
            A[f"{model}__{arm}__n_repeats_by_task"] = n_rep
            A[f"{model}__{arm}__wall_s_all_calls"] = latency[arm]
            p50, p90, n = _p50_p90(latency[arm])
            A[f"headline__{model}__{arm}__latency_p50_s"] = np.float64(p50)
            A[f"headline__{model}__{arm}__latency_p90_s"] = np.float64(p90)
            A[f"headline__{model}__{arm}__latency_n"] = np.int64(n)
            A[f"headline__{model}__{arm}__pass_rate"] = np.float64(
                float(pass_counts[arm].sum()) / max(1, int(n_rep.sum())))
            A[f"headline__{model}__{arm}__passk_n_tasks"] = np.int64(int(passk[arm].sum()))

            # PER-TASK LATENCY, BECAUSE THE POOLED PERCENTILE IS ONE TASK (Sable S10, in
        # its sharpest form). Each pooled cell mixes nine tasks whose correct answers
        # differ in length by an order of magnitude, and on this run ONE task owns
        # the tail: `dataset-licence` is 3.1x faster in the specialized arm on Claude
        # and 8.9x on Kimi, while every other task sits between 0.5x and 1.9x and the
        # specialized arm is faster on only 4 of 9 tasks on each model. Read pooled,
        # the Kimi generic p90 of 43 s looks like a property of that tool; read per
        # task it is one policy question asked of an unbriefed arm. The arm-vs-arm
        # comparison is still fair because both arms share the task mix -- that is
        # what licenses reading the difference at all -- but "the specialized arm is
        # faster" is FALSE as a general statement and true only of specific tasks.
        for arm in ab.ARMS:
            A[f"{model}__{arm}__wall_s_median_by_task"] = np.array(
                [float(np.median([r["wall_s"] for r in sel(t, arm, model)]))
                 if sel(t, arm, model) else np.nan for t in task_ids])
        gm = A[f"{model}__generic__wall_s_median_by_task"]
        sm = A[f"{model}__specialized__wall_s_median_by_task"]
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = gm / sm
        A[f"{model}__latency_generic_over_specialized_by_task"] = ratio
        A[f"headline__{model}__n_tasks_specialized_faster_median"] = np.int64(
            int(np.nansum(sm < gm)))
        A[f"headline__{model}__max_latency_ratio_generic_over_specialized"] = np.float64(
            float(np.nanmax(ratio)))
        A[f"headline__{model}__task_with_max_latency_ratio"] = np.str_(
            str(task_ids[int(np.nanargmax(ratio))]))

    # ---------------- the paired comparisons ----------------
    # ONE SCORING PATH FOR THREE PAIRINGS. With a third arm there are three paired
    # comparisons to make, and three copies of this arithmetic would eventually
    # disagree about ties, about NaN handling or about which arm is the numerator
    # -- which is not a wrong number, it is a wrong winner. `emit_paired` is called
    # once per pairing and the canonical pairing keeps its historical key names, so
    # every number published before the placebo arm existed comes back unchanged.
    for model in models:
        ms = per_model_mean_scores[model]
        emit_paired(A, model, "specialized", "generic", ms, canonical=True)
        emit_paired(A, model, "specialized", "placebo", ms)
        emit_paired(A, model, "placebo", "generic", ms)
        emit_placebo_verdicts(A, model,
                              int(placebo_manifest.get("bytes", 0)),
                              int(manifest["artifact_bytes"]))

    # ---------------- which CHECK drove each verdict ----------------
    # PUBLISH THE INGREDIENTS, NOT ONLY THE VERDICT. A task's pass rate is a
    # conjunction over its named checks, and two tasks can share a pass rate for
    # completely different reasons. On `cold-start-diagnosis` the generic arm's
    # misses are all one required pattern, not a wrong diagnosis; on
    # `nvmt-cache-contract` the Claude specialized arm's misses are all the same
    # two patterns. Neither is visible in an aggregate, and reading the aggregate
    # as knowledge would misreport both.
    check_detail = {}
    for model in models:
        for arm in ab.ARMS:
            for t in task_ids:
                sub = sel(t, arm, model)
                if not sub:
                    continue
                names = [c["name"] for c in sub[0]["checks"]]
                counts = [sum(1 for r in sub if r["checks"][i]["passed"])
                          for i in range(len(names))]
                check_detail[f"{model}__{arm}__{t}"] = {
                    "checks": names, "n_pass_over_repeats": counts, "n_repeats": len(sub)}
    A["check_pass_detail_json"] = np.str_(json.dumps(check_detail, indent=2))

    # ---------------- the case study: one task, read on its own terms ----------
    # MAESTRO RULING CH12-R5. The tenth task is a REAL failure from this book's own
    # work -- Ch10's cold starts that never recover -- handed to both arms as the
    # packet an engineer would be looking at. It is aggregated into every headline
    # above like any other row, and it also gets its own block, for two reasons.
    #
    # (1) A PASS RATE IS A CONJUNCTION, AND ON THIS ROW THE CONJUNCTION IS THE
    #     RESULT. "Did it name the diagnosis", "did it propose a fix of the right
    #     class" and "did it propose a way to validate the fix" are three different
    #     questions, and an answer that gets the first and misses the third is a
    #     different failure from one that misses the first. Rolled into one
    #     all-or-nothing pass, the three are indistinguishable -- the same defect
    #     this cache already publishes `check_pass_detail_json` to avoid, on the row
    #     where it matters most.
    # (2) A SINGLE TASK'S NUMBERS MUST NOT BE READ AS THE EXPERIMENT'S. Every key
    #     here is namespaced `case__`, carries its own denominator, and states the
    #     repeat count it is over. One task with R repeats is one task, whatever the
    #     rates say.
    case_tasks = [t for t in tasks if t.kind == "book_failure"]
    A["headline__case__n_book_failure_tasks"] = np.int64(len(case_tasks))
    if case_tasks:
        case = case_tasks[0]
        if len(case_tasks) > 1:                                # pragma: no cover
            raise SystemExit(
                f"{len(case_tasks)} book_failure tasks ({[t.id for t in case_tasks]}). "
                "The `case__*` keys are singular by construction -- they would silently "
                "publish the first one's numbers under a name that names none of them. "
                "Namespace them per task before adding a second.")
        case_prompt = ab.build_prompt(case)
        A["headline__case__task_id"] = np.str_(case.id)
        A["headline__case__holdout_level"] = np.str_(case.holdout_level)
        A["headline__case__prompt_bytes"] = np.int64(len(case_prompt.encode("utf-8")))
        A["headline__case__prompt_sha256"] = np.str_(ab.sha256_text(case_prompt))
        # THE PACKET'S OWN SHA AND VERSION, AS FIRST-CLASS KEYS (MAESTRO RULING
        # CH12-R5a asks for packet sha + version recorded in prov). They were in
        # `sources` as prose; a reader checking which packet a number came from
        # should not have to parse a sentence for it.
        #
        # WHY IT IS NOT ALSO A FIELD IN THE 30 RUN RECORDS, stated rather than
        # quietly skipped: the packet is embedded VERBATIM in the prompt, so
        # `prompt_sha256` in every transcript already identifies it uniquely, and
        # back-filling a field into committed transcripts is the one thing this
        # cache's whole republish contract exists to prevent. The identification is
        # exact either way; the difference is that one form does not require editing
        # evidence after the fact.
        A["headline__case__packet_sha256"] = np.str_(
            ab.sha256_file(CASE_PACKET) if CASE_PACKET.exists() else "ABSENT")
        A["headline__case__packet_bytes"] = np.int64(
            CASE_PACKET.stat().st_size if CASE_PACKET.exists() else 0)
        # v2 = the label-free packet (CH12-R5a). v1 printed the sweep's analyst
        # labels and its matrix is kept, unscored, at the path below.
        A["headline__case__packet_version"] = np.str_(
            "v2 (CH12-R5a, label-free: boot-log numbers kept, analyst labels removed; "
            "configurations identified by four numeric settings, outcomes per start). "
            "v1 printed the sweep's labels; its 30 transcripts and 30 judgements are "
            "kept unscored at book/code/ch12/runs/superseded-labelled-packet/ and the "
            "finding is unchanged across the two.")
        # THE OTHER NINE TASKS' MEDIAN, SO THE PACKET'S SIZE HAS A COMPARISON. A byte
        # count with nothing beside it is a number nobody can size.
        _other = [int(v) for t, v in zip(tasks, A["task_prompt_bytes"])
                  if t.kind != "book_failure"]
        A["headline__case__prompt_bytes_median_of_other_tasks"] = np.float64(
            float(np.median(_other)) if _other else float("nan"))

        # The check names, in the order the task file declares them. A rate below is
        # keyed on the NAME, so the names are published: a key whose meaning lives in
        # a YAML file somebody has to go and read is a key that gets misquoted.
        case_check_names = [c.get("name") or c["kind"] for c in case.mechanical]
        A["case__check_names"] = np.array(case_check_names)
        A["case__check_kinds"] = np.array([c["kind"] for c in case.mechanical])

        case_detail = {}
        for model in models:
            for arm in ab.ARMS:
                sub = sel(case.id, arm, model)
                n_rep = len(sub)
                pre = f"case__{model}__{arm}__"
                A[f"headline__{pre}n_repeats"] = np.int64(n_rep)
                A[f"headline__{pre}pass_count"] = np.int64(
                    int(sum(r["passed"] for r in sub)))
                A[f"headline__{pre}pass_rate"] = np.float64(
                    float(np.mean([r["passed"] for r in sub])) if sub else float("nan"))
                # pass^k on ONE task is a 0/1, and it is only a 1 if the cell owes R
                # repeats and delivered R passes -- three of three on a cell that owes
                # five is not pass^5 anywhere else in this cache and is not here.
                A[f"headline__{pre}passk"] = np.int64(
                    1 if (n_rep == R and sum(r["passed"] for r in sub) == R) else 0)
                A[f"headline__{pre}mean_check_score"] = np.float64(
                    float(np.mean([r["score"] for r in sub])) if sub else float("nan"))
                # PER NAMED CHECK: the rate, the count and the denominator. The rate
                # alone would be unreadable at R=5 -- 0.6 is three of five, and saying
                # so is cheaper than making a reader multiply.
                counts = []
                for i, nm in enumerate(case_check_names):
                    n_pass = sum(1 for r in sub if r["checks"][i]["passed"])
                    counts.append(n_pass)
                    A[f"{pre}rate__{nm}"] = np.float64(
                        n_pass / n_rep if n_rep else float("nan"))
                    A[f"{pre}n_pass__{nm}"] = np.int64(n_pass)
                    A[f"{pre}n_repeats__{nm}"] = np.int64(n_rep)
                case_detail[f"{model}__{arm}"] = {
                    "checks": case_check_names, "n_pass_over_repeats": counts,
                    "n_repeats": n_rep,
                    "n_passed_all_checks": int(sum(r["passed"] for r in sub))}
        A["case__check_pass_detail_json"] = np.str_(json.dumps(case_detail, indent=2))

        # THE DEMOTED CHECK, STILL COUNTED. `wrong_fix_class_absent` scored until
        # adjudication found 2 firings in 30 and ZERO true positives -- both were
        # negations ("do not disable gating"), because the prompt asks for "what NOT
        # to change" on the very line the ban is anchored to. It is now an
        # OBSERVATION: still measured, structurally unable to move a verdict.
        # Published because a sentence in `findings` cites the count, and the first
        # version of that sentence cited the deleted key and rendered as an empty
        # list followed by a full stop -- a generated sentence that swallowed its own
        # numbers and still read as English.
        _obs_name = "wrong_fix_class_mentioned_on_the_fix_line"
        for arm in ab.ARMS:
            sub = [r for r in rows if r["task_id"] == case.id and r["arm"] == arm]
            A[f"headline__case__{arm}__n_wrong_fix_class_mentioned"] = np.int64(
                sum(1 for r in sub if r.get("observations", {}).get(_obs_name)))

        # EVERY OBSERVATION ON THIS ROW, COUNTED, WITH ITS DENOMINATOR. The demoted
        # check above got a key because one sentence needed it; the other four had
        # been computed on all 300 calls since the first publish and were reaching
        # nothing. An observation that is measured and never published is
        # indistinguishable from one that never fires -- this file has been caught by
        # exactly that once already, when `score_all` computed `observations` and
        # then dropped them on the floor. They are named `obs__` so no reader can
        # mistake one for a check: a check is in the conjunction, an observation is
        # structurally unable to move a verdict.
        _obs_names = [o["name"] for o in (case.observations or [])]
        A["case__observation_names"] = np.array(_obs_names)
        for model in models:
            for arm in ab.ARMS:
                sub = sel(case.id, arm, model)
                for nm in _obs_names:
                    A[f"case__{model}__{arm}__obs__{nm}"] = np.int64(
                        sum(1 for r in sub if r.get("observations", {}).get(nm)))
                    A[f"case__{model}__{arm}__n_repeats__obs__{nm}"] = np.int64(len(sub))
        for arm in ab.ARMS:
            sub = [r for r in rows if r["task_id"] == case.id and r["arm"] == arm]
            for nm in _obs_names:
                A[f"headline__case__{arm}__n_obs_pooled__{nm}"] = np.int64(
                    sum(1 for r in sub if r.get("observations", {}).get(nm)))

        # ==================================================================
        # BOTH COLUMNS OF THE RESCORE TABLE, AS KEYS (MAESTRO RULING CH12-R7)
        # ==================================================================
        # The ruling tells the chapter to print this row's conjunction TWICE: as it
        # was scored when the cache shipped, and as it is scored after the
        # adjudication. The keys above are the rescored column. Without the other
        # one a caption has to re-derive six numbers from a prose document, or quote
        # a superseded artifact -- and this book's standing lesson is that every
        # authoritative scalar ships in the cache so no caption ever re-derives one.
        #
        # ONE EVALUATOR, TWO GRADERS. The shipped column is not a second scoring
        # implementation: it is `ab.score_response`, the same function the live
        # column uses, called with the frozen v4 check list. A second implementation
        # of this scoring is the one defect `ab_core` exists to prevent.
        #
        # AND IT IS CHECKED AGAINST THE ARTIFACT IT CLAIMS TO REPRODUCE. The frozen
        # grader is pinned to the commit it was extracted from; that commit also
        # contains the v4 cache; so the emitter reads that cache out of git and
        # demands the shipped counts come back bit-identical. A "shipped" column that
        # does not reproduce what shipped is worse than no column at all, and this is
        # that claim measured rather than asserted -- the same move as the republish
        # note two hundred lines below.
        if SUPERSEDED_GRADER.exists():
            import dataclasses
            import yaml as _yaml
            frozen = _yaml.safe_load(SUPERSEDED_GRADER.read_text())
            if frozen["task_id"] != case.id:                    # pragma: no cover
                raise SystemExit(
                    f"{SUPERSEDED_GRADER} freezes the grader for {frozen['task_id']!r} "
                    f"but the book_failure task is {case.id!r}.")
            shadow = dataclasses.replace(case, mechanical=frozen["mechanical"],
                                         observations=[])
            shipped_names = [c.get("name") or c["kind"] for c in frozen["mechanical"]]
            A["case__shipped__check_names"] = np.array(shipped_names)
            A["case__shipped__grader_commit"] = np.str_(frozen["frozen_from_commit"])
            A["case__shipped__grader_path"] = np.str_(
                str(SUPERSEDED_GRADER.relative_to(ab.REPO)))
            A["case__shipped__label"] = np.str_(frozen["label"])
            A["case__shipped__superseded_by"] = np.str_(frozen["superseded_by"])
            shipped_pass = {}
            for model in models:
                for arm in ab.ARMS:
                    sub = sel(case.id, arm, model)
                    scored = [ab.score_response(shadow, r["answer"]) for r in sub]
                    n_pass = int(sum(s["passed"] for s in scored))
                    shipped_pass[(model, arm)] = n_pass
                    pre = f"case__shipped__{model}__{arm}__"
                    A[f"headline__{pre}pass_count"] = np.int64(n_pass)
                    A[f"headline__{pre}n_repeats"] = np.int64(len(sub))
                    A[f"headline__{pre}pass_rate"] = np.float64(
                        n_pass / len(sub) if sub else float("nan"))
                    A[f"headline__{pre}mean_check_score"] = np.float64(
                        float(np.mean([s["score"] for s in scored])) if scored
                        else float("nan"))
                    for i, nm in enumerate(shipped_names):
                        A[f"{pre}n_pass__{nm}"] = np.int64(
                            sum(1 for s in scored if s["checks"][i]["passed"]))
                        A[f"{pre}n_repeats__{nm}"] = np.int64(len(sub))
            for arm in ab.ARMS:
                sub = [r for r in rows if r["task_id"] == case.id and r["arm"] == arm]
                scored = [ab.score_response(shadow, r["answer"]) for r in sub]
                A[f"headline__case__shipped__{arm}__pass_count_pooled_over_models"] = \
                    np.int64(int(sum(s["passed"] for s in scored)))
                A[f"headline__case__shipped__{arm}__n_responses_pooled_over_models"] = \
                    np.int64(len(sub))
                for i, nm in enumerate(shipped_names):
                    A[f"headline__case__shipped__{arm}__n_pass_pooled__{nm}"] = np.int64(
                        sum(1 for s in scored if s["checks"][i]["passed"]))
            # THE GATE. Read the cache that was published against this grader out of
            # the commit the grader is pinned to, and demand the six conjunctions
            # come back exactly.
            _v4 = _cache_at_commit(frozen["frozen_from_commit"], args.name)
            if _v4 is not None:
                bad = []
                for (model, arm), n_pass in sorted(shipped_pass.items()):
                    k = f"headline__case__{model}__{arm}__pass_count"
                    if k in _v4.files and int(np.asarray(_v4[k])) != n_pass:
                        bad.append(f"{model}/{arm}: shipped column says {n_pass}, "
                                   f"the cache at {frozen['frozen_from_commit'][:7]} "
                                   f"published {int(np.asarray(_v4[k]))}")
                if bad:                                          # pragma: no cover
                    raise SystemExit(
                        "REFUSING to publish: the frozen v4 grader does not reproduce "
                        "the cache it is frozen against, so `case__shipped__*` would "
                        "print numbers that never shipped. " + "; ".join(bad))
                A["case__shipped__reproduces_the_committed_v4_cache"] = np.bool_(True)
            else:                                                # pragma: no cover
                A["case__shipped__reproduces_the_committed_v4_cache"] = np.bool_(False)

        # THE PROMPT'S OWN DEFECTS, RECORDED IN THE ARTIFACT (MAESTRO RULING CH12-R7).
        # Two of this row's checks fail answers that are literally responsive, and in
        # both cases the regex faithfully implements the gold while the PROMPT is
        # what is loose. The ruling declines to widen either -- accepting `position`
        # for the coupled state makes that check vacuous, and the banned-repair check
        # is anchored to the line the prompt invites a negation onto. A defect that
        # is understood, deliberately not fixed, and recorded only in a message is a
        # defect that gets rediscovered; it belongs beside the numbers it explains.
        A["case__prompt_defects"] = np.str_(json.dumps(CASE_PROMPT_DEFECTS, indent=2))

        # POOLED OVER MODELS, WITH THE BASIS STATED. Two models x R repeats is 2R
        # responses per arm, and the pooled rate is the one a sentence about "the
        # specialized arm" wants -- but a pooled rate over two vendors is a MIXTURE,
        # so the per-model keys above stay the primary form and the denominator ships
        # with the pooled one.
        for arm in ab.ARMS:
            sub = [r for r in rows if r["task_id"] == case.id and r["arm"] == arm]
            A[f"headline__case__{arm}__n_responses_pooled_over_models"] = np.int64(len(sub))
            A[f"headline__case__{arm}__pass_rate_pooled_over_models"] = np.float64(
                float(np.mean([r["passed"] for r in sub])) if sub else float("nan"))
            for i, nm in enumerate(case_check_names):
                n_pass = sum(1 for r in sub if r["checks"][i]["passed"])
                A[f"headline__case__{arm}__rate_pooled__{nm}"] = np.float64(
                    n_pass / len(sub) if sub else float("nan"))
                A[f"headline__case__{arm}__n_pass_pooled__{nm}"] = np.int64(n_pass)

        # THE RUBRIC, ON THIS TASK ONLY, BY PAIRING. Medians and quartiles rather
        # than a mean, for the reason the rest of this cache gives: every repeat is
        # judged, so a spread exists and a bare mean would hide it.
        for pairing, judged_all in sorted(group_by_pairing(judgements).items()):
            lo_a, hi_a = pairing.split("|")
            jj = [j for j in judged_all
                  if j.get("scores_judge") and j["task_id"] == case.id]
            tag = f"{hi_a}_vs_{lo_a}"
            A[f"headline__case__judge_{tag}__n_pairs"] = np.int64(len(jj))
            for arm in (lo_a, hi_a):
                tot = np.array([sum(j["scores_judge"][arm][d] for d in DIMS)
                                for j in jj], dtype=np.int64)
                A[f"case__judge_{tag}__{arm}__total_by_pair"] = tot
                for lbl, fn in (("median", np.median), ("p25", lambda x: np.percentile(x, 25)),
                                ("p75", lambda x: np.percentile(x, 75))):
                    A[f"headline__case__judge_{tag}__{arm}__{lbl}_total_of_9"] = np.float64(
                        float(fn(tot)) if tot.size else float("nan"))

    # ---------------- resources ----------------
    # THE COST BASIS IS STATED because the two bases differ by a factor of two on a
    # short call: the CLI bills an auxiliary Haiku call of its own beside the model
    # under test. The number that belongs beside a claim about Opus 4.8 is the
    # per-model figure.
    cl = [r for r in rows if r["model"] == "claude"]
    for arm in ab.ARMS:
        sub = [r for r in cl if r["arm"] == arm]
        A[f"claude__{arm}__cost_usd_model_under_test_all_calls"] = np.array(
            [r["cost_usd_model_under_test"] for r in sub])
        A[f"claude__{arm}__input_tokens_all_calls"] = np.array(
            [r["input_tokens"] + r["cache_read_tokens"] + r["cache_creation_tokens"]
             for r in sub], dtype=np.int64)
        A[f"claude__{arm}__output_tokens_all_calls"] = np.array(
            [r["output_tokens"] for r in sub], dtype=np.int64)
        A[f"headline__claude__{arm}__cost_usd_total_model_under_test"] = np.float64(
            float(np.nansum([r["cost_usd_model_under_test"] for r in sub])))
        A[f"headline__claude__{arm}__cost_usd_total_invocation"] = np.float64(
            float(np.nansum([r["cost_usd_invocation_total"] for r in sub])))
        A[f"headline__claude__{arm}__output_tokens_total"] = np.int64(
            int(np.sum([r["output_tokens"] for r in sub])))
    # M3 (Sable peer review): THE LENGTH CONFOUND, MEASURED RATHER THAN ESTIMATED.
    # The size of the specialization artifact was being quoted as ~7 000 tokens,
    # which is `arm_context_bytes` divided by four -- a hand-derived estimate
    # standing next to a run that publishes real token accounting. Measured, the
    # gap is about 12 000, so the estimate understated the chapter's own worst
    # confound by roughly 40 %. Published here as named keys so nothing downstream
    # divides bytes by four again.
    #
    # BASIS, STATED: `cache_creation_input_tokens` is what the CLI charges for
    # writing the call's context into the prompt cache, so it is the closest thing
    # the accounting has to "how many tokens of context this arm carried". The
    # median is used rather than the mean because the first call of a cell pays
    # creation and later ones read the cache, which makes the distribution
    # bimodal. The total-input medians are published beside it under their own
    # names so a reader can see both bases rather than trust one.
    def _med(vals):
        a = np.asarray([v for v in vals if np.isfinite(v)], dtype=float)
        return float(np.median(a)) if a.size else float("nan")

    for arm in ab.ARMS:
        sub = [r for r in cl if r["arm"] == arm]
        A[f"headline__claude__{arm}__context_tokens_median_cache_creation"] = np.float64(
            _med([r["cache_creation_tokens"] for r in sub]))
        A[f"headline__claude__{arm}__total_input_tokens_median"] = np.float64(
            _med([r["input_tokens"] + r["cache_read_tokens"] + r["cache_creation_tokens"]
                  for r in sub]))
    A["headline__claude__specialized_context_token_overhead_median"] = np.float64(
        float(A["headline__claude__specialized__context_tokens_median_cache_creation"])
        - float(A["headline__claude__generic__context_tokens_median_cache_creation"]))

    total_model = float(np.nansum([r["cost_usd_model_under_test"] for r in cl]))
    total_invoc = float(np.nansum([r["cost_usd_invocation_total"] for r in cl]))
    A["headline__claude__cost_usd_total_model_under_test"] = np.float64(total_model)
    A["headline__claude__cost_usd_total_invocation"] = np.float64(total_invoc)
    A["headline__claude__aux_billed_fraction_of_invocation"] = np.float64(
        (total_invoc - total_model) / total_invoc if total_invoc else float("nan"))
    A["headline__kimi__cost_usd"] = np.str_(
        "UNMEASURABLE. The Kimi CLI publishes no token count and no cost. No "
        "Claude-versus-Kimi cost comparison appears in this work, because only "
        "one side has a denominator.")

    # ---------------- did the placebo arm READ its artifact? ----------------
    # A FLAT PASS RATE HAS TWO OPPOSITE READINGS AND ONLY A CONTROL SEPARATES
    # THEM. The placebo arm scores like the unbriefed arm; that is either "the
    # artifact was ignored" or "the artifact was followed and following it bought
    # nothing", and those support completely different sentences in the chapter.
    # This counts how often each arm's responses reach for the PLACEBO's own
    # vocabulary, using ONE pattern defined in `ab_core`. The two other arms are
    # the control, and the counts are published with their denominators.
    bleed_counts, bleed_terms = {}, {}
    for model in models:
        for arm in ab.ARMS:
            sub = [r for r in rows if r["model"] == model and r["arm"] == arm]
            if not sub:
                continue
            hits = [ab.placebo_domain_terms(r["answer"]) for r in sub]
            n_hit = sum(1 for h in hits if h)
            bleed_counts[f"{model}__{arm}"] = {"n_responses_with_placebo_vocabulary":
                                               n_hit, "n_responses": len(sub)}
            for h in hits:
                for term in h:
                    bleed_terms[term] = bleed_terms.get(term, 0) + 1
            A[f"headline__{model}__{arm}__n_responses_with_placebo_vocabulary"] = \
                np.int64(n_hit)
            A[f"headline__{model}__{arm}__n_responses_scored_for_vocabulary"] = \
                np.int64(len(sub))
    A["placebo_domain_bleed_by_model_arm_json"] = np.str_(
        json.dumps(bleed_counts, indent=2))
    A["placebo_domain_bleed_terms_json"] = np.str_(
        json.dumps(dict(sorted(bleed_terms.items(), key=lambda kv: -kv[1])), indent=2))
    A["placebo_domain_bleed_pattern"] = np.str_(ab.PLACEBO_DOMAIN_PATTERN)
    _ctrl_hit = sum(v["n_responses_with_placebo_vocabulary"]
                    for k, v in bleed_counts.items() if not k.endswith("__placebo"))
    _ctrl_n = sum(v["n_responses"]
                  for k, v in bleed_counts.items() if not k.endswith("__placebo"))
    _plac_hit = sum(v["n_responses_with_placebo_vocabulary"]
                    for k, v in bleed_counts.items() if k.endswith("__placebo"))
    _plac_n = sum(v["n_responses"]
                  for k, v in bleed_counts.items() if k.endswith("__placebo"))
    A["headline__placebo_domain_bleed_n_placebo_arm"] = np.int64(_plac_hit)
    A["headline__placebo_domain_bleed_n_placebo_arm_denominator"] = np.int64(_plac_n)
    A["headline__placebo_domain_bleed_n_control_arms"] = np.int64(_ctrl_hit)
    A["headline__placebo_domain_bleed_n_control_arms_denominator"] = np.int64(_ctrl_n)

    # ---------------- the tool-policy audit ----------------
    ki = [r for r in rows if r["model"] == "kimi"]
    A["kimi__tool_records_by_call"] = np.array([r["tool_records"] for r in ki], dtype=np.int64)
    A["headline__kimi__n_calls_audited_for_tools"] = np.int64(len(ki))
    A["headline__kimi__n_calls_with_any_tool_record"] = np.int64(
        int(sum(1 for r in ki if r["tool_records"])))
    A["headline__claude__tool_policy"] = np.str_(
        "structurally disabled by `--tools \"\"`; not an audit, a guarantee")

    # ---------------- the blinded rubric + where the two scores DISAGREE ----------
    # ONE JUDGE-SCORING PATH FOR EVERY PAIRING, for the same reason the paired
    # statistics have one: three copies would eventually disagree about how a tie
    # is counted or which arm is the numerator. The canonical pairing keeps its
    # historical key names; the two placebo pairings are namespaced by pairing, so
    # `headline__judge__generic__median_total_of_9` can never silently become a
    # number from a different comparison.
    for pairing, judged_all in sorted(group_by_pairing(judgements).items()):
        lo, hi = pairing.split("|")
        emit_judge_block(A, rows, judged_all, lo, hi,
                         canonical=(pairing == CANONICAL_PAIRING))
    if not judgements:
        A["headline__judge__n_pairs_scored"] = np.int64(0)
        A["rubric_vs_mechanical_disagreements_json"] = np.str_("[]")

    # ---------------- provenance ----------------
    arms_present = sorted({r["arm"] for r in rows})
    # WHEN AND WITH WHAT THE CALLS WERE MADE IS READ OFF THE TRANSCRIPTS, NEVER OFF
    # THE EMIT ENVIRONMENT. This used to be `sorted(keys) and date.today()`, which
    # always evaluates to today, and `cli_version(...)` of whatever CLI is installed
    # now -- so a pure re-aggregation (RW2-R14 removed one key and made no call)
    # would have stamped "all made on <emit date>" and today's CLI versions onto a
    # run made weeks earlier with older ones. Every transcript records its own
    # `started_at` and `cli_version`; those are the facts about the run.
    _tx = [json.loads((ab.RUNS_DIR / f"{r['key']}.json").read_text()) for r in rows]
    _call_dates = sorted({str(t["started_at"])[:10] for t in _tx})
    _call_date_str = (_call_dates[0] if len(_call_dates) == 1
                      else f"{_call_dates[0]} to {_call_dates[-1]}")
    _cli_by_model = {}
    for t in _tx:
        _cli_by_model.setdefault(t["model"], set()).add(str(t["cli_version"]))
    if any(len(v) != 1 for v in _cli_by_model.values()):
        raise SystemExit(f"transcripts disagree on CLI version: {_cli_by_model}")
    A["span"] = np.str_(
        f"{len(task_ids)} tasks x {len(arms_present)} arms "
        f"({', '.join(arms_present)}) x {len(models)} models x R={R} repeats = "
        f"{len(rows)} single-turn CLI calls, all made on "
        f"{_call_date_str}. Tasks: "
        f"{', '.join(task_ids)}. Claude arm = {ab.CLAUDE_MODEL} (SERVED model id, read "
        f"off the CLI's own accounting); Kimi arm = {ab.KIMI_MODEL} (REQUESTED model "
        f"id -- this CLI echoes no model, so the two MODELS' recorded model fields do "
        f"not mean the same thing). Specialization artifact sha256 "
        f"{manifest['artifact_sha256']}, {manifest['artifact_bytes']} bytes; "
        f"LENGTH-MATCHED PLACEBO artifact sha256 "
        f"{placebo_manifest.get('sha256', 'ABSENT')}, "
        f"{placebo_manifest.get('bytes', 0)} bytes "
        f"({placebo_manifest.get('length_match_frac_of_specialized', float('nan')):+.3%} "
        f"of the specialization artifact's byte count), subject: an unrelated "
        f"engineering field.")
    A["arm_context_sha256"] = np.str_(manifest["artifact_sha256"])
    A["arm_context_bytes"] = np.int64(manifest["artifact_bytes"])
    # THE PLACEBO'S SHA AND BYTE COUNT SIT BESIDE THE SPECIALIZED ONE'S (CH12-R4),
    # because "length-matched" is a claim about two numbers and a reader who cannot
    # see both has to take it on trust.
    A["placebo_context_sha256"] = np.str_(placebo_manifest.get("sha256", ""))
    A["placebo_context_bytes"] = np.int64(placebo_manifest.get("bytes", 0))
    A["placebo_context_length_match_frac"] = np.float64(
        placebo_manifest.get("length_match_frac_of_specialized", float("nan")))
    A["placebo_context_subject"] = np.str_(
        "Cast-in-place structural concrete: mix proportioning, formwork, placement, "
        "curing and field quality records. Chosen for zero overlap with this book's "
        "subject matter and with its code conventions -- it names no dataset, no "
        "library, no symbol macro and no rule of this project. Same file shape as "
        "the specialization artifact (YAML frontmatter, preamble, a verbatim "
        "glossary block, writing rules, term definitions, a policy section, a "
        "closing 'How to answer'), hand-written, committed at "
        "book/code/ch12/arms/placebo/PLACEBO_SOURCE.md.")
    A["cli_versions"] = np.str_(json.dumps({
        m: next(iter(_cli_by_model[m])) for m in ("claude", "kimi")}))
    # TWO HASHES, AND THE ONE THAT WAS HERE ALONE WAS THE LESS USEFUL OF THEM.
    # `git_commit` is HEAD AT EMIT TIME. It is NOT the commit that contains this
    # cache -- a cache cannot know the hash of the commit it is about to go into --
    # and in a repository where several agents commit in parallel it is very often
    # somebody else's unrelated work: this key read `c586b93` on one publish, which
    # a reader would `git show` and find nothing to do with Ch12. The key stays,
    # because consumers read it, but its meaning is now stated and the hash a reader
    # actually wants ships beside it: the last commit that touched this cache's
    # INPUTS -- the transcripts, the task file and the injected artifacts. That one
    # is a real provenance statement and it is stable across unrelated commits.
    A["git_commit"] = np.str_(ab.git_commit())
    A["inputs_git_commit"] = np.str_(_inputs_commit())
    # The date the CALLS were made (RESULTS.md prints it as "Run date"), not the
    # emit date; `git_commit` is the emit-time stamp.
    A["run_date"] = np.str_(_call_date_str)

    A["definitions"] = np.str_(json.dumps({
        "mechanical_score": "fraction of a task's named checks that passed, per call. "
                            "Checks are the PRIMARY result: they run offline against the "
                            "committed transcripts with no model access.",
        "passed": "ALL of a call's checks passed. All-or-nothing on purpose -- partial "
                  "credit for a wrong answer is the metric doing an arm a favour.",
        "passk": "1 if the task was solved on EVERY one of the R repeats, else 0. "
                 "A win that does not survive a re-run is not a win.",
        "paired_score_diff_by_task": "mean check score (specialized) minus mean check "
                                     "score (generic), per task, within one model. The "
                                     "un-suffixed key is the specialized-over-generic "
                                     "pairing; the placebo pairings carry both arm names "
                                     "in the key "
                                     "(`<model>__paired_score_diff_<hi>_minus_<lo>_by_task`).",
        "placebo": "THE LENGTH-MATCHED CONTROL ARM (MAESTRO RULING CH12-R4). An injected "
                   "artifact of the same byte count and the same file shape as the "
                   "specialization artifact, whose subject is an unrelated engineering "
                   "field. It is what makes 'the conventions helped' separable from 'a "
                   "long system prompt helped'. Every statistic published for the "
                   "specialized-over-generic pairing is published for "
                   "specialized-over-placebo and placebo-over-generic under keys that "
                   "name both arms.",
        "placebo_share_of_specialized_gain_pass_rate": "(placebo pass rate minus generic "
                   "pass rate) divided by (specialized pass rate minus generic pass "
                   "rate), per model. THE DENOMINATOR IS PUBLISHED as "
                   "`headline__<model>__specialized_minus_generic_pass_rate_delta`; the "
                   "key is NaN when that denominator is zero rather than reporting a "
                   "ratio built on nothing. Near zero means the gain is content; near "
                   "one means it is length.",
        "placebo_domain_bleed": "how many responses reach for the PLACEBO artifact's "
                   "own vocabulary, per model and arm, with denominators. NON-SCORING: "
                   "it cannot move a pass rate, a p value or a verdict, and it exists "
                   "only to tell a flat control apart from an ignored one. THE PATTERN "
                   "WAS NARROWED AFTER FIRST MEASURING and that is provenance, not "
                   "housekeeping: a first version matched the bare word 'aggregate' and "
                   "scored nine CONTROL-arm responses, every one of them the verb in "
                   "'percentiles do not aggregate'. Only noun senses remain. The "
                   "pattern ships as `placebo_domain_bleed_pattern` so the count can be "
                   "re-derived from the committed transcripts.",
        "placebo_verdict": "a COMPUTED sentence with four branches -- no movement, "
                   "upward only, downward only, or both ways -- because the question has "
                   "four outcomes and a two-branch verdict prints a falsehood for the "
                   "other two. It states the counts and the mean paired difference that "
                   "size it.",
        "sign_test_two_sided_p": "exact binomial sign test on those differences; ties "
                                 "dropped, so the effective n is the non-tied count.",
        "context_token_overhead": "MEASURED, not estimated from bytes. "
                                  "`headline__claude__specialized_context_token_overhead_"
                                  "median` is the difference of the two arms' median "
                                  "`cache_creation_input_tokens`. The rejected estimate "
                                  "was arm_context_bytes/4, which understates it by "
                                  "roughly 40 %; do not divide bytes by four.",
        "n_rubric_vs_mechanical_disagreements": "cells where the mechanical pass rate "
                                  "and the rubric fraction differ by at least half of full "
                                  "marks. THE DENOMINATOR IS "
                                  "`n_rubric_vs_mechanical_comparisons` = 2 x the number of "
                                  "judged repeats (one comparison per arm), which changed "
                                  "when every repeat began to be judged. Quote the rate, "
                                  "not the count.",
        "judge_self_agreement_rate_over_repeats": "fraction of (task, model) cells where "
                                  "all R judged repeats picked the SAME arm. A cell that "
                                  "splits is a judge with no opinion, and a mean of nine "
                                  "hides that completely.",
        "judge_mechanical_agreement_rate": "fraction of judged repeats where the judge's "
                                  "preferred arm matches the MECHANICAL verdict for that "
                                  "same repeat, ties counted as a category. Where the two "
                                  "disagree this chapter's argument is that the mechanical "
                                  "score is right, so this rate sizes that argument.",
        "win_rate_lower_bound_is_structural": "true when the generic arm won zero tasks. A "
                                  "tie contributes 0.5 to the win rate, so with no generic "
                                  "wins the statistic's support has a hard floor at 0.5 and "
                                  "the bootstrap interval CANNOT include one half. Saying "
                                  "'the interval excludes one half' is then a restatement "
                                  "of 'no losses', not separate evidence. Use "
                                  "`permutation_two_sided_p`, which has no such floor.",
        "n_tasks_paired": "tasks with a finite difference, i.e. with transcripts in "
                          "BOTH arms. Every statistic below is over these tasks only; "
                          "`n_tasks_unpaired_dropped` says how many were not.",
        "wilcoxon_two_sided_p": "NaN when fewer than about six non-tied tasks remain: "
                                "the exact signed-rank test has no resolution there. A "
                                "NaN here is the instrument declining, not a failure.",
        "min_achievable_two_sided_p": "the smallest two-sided p the sign test could "
                                      "return at this many non-tied tasks. Read every p "
                                      "against it: at six tasks the floor is 0.031, and "
                                      "with ties it is higher.",
        "win_rate_ties_half": "fraction of tasks where the specialized arm scored higher, "
                              "counting a tie as half. Bootstrap is over TASKS, the unit "
                              "of pairing, 20000 draws, seed 12.",
        "latency": "WALL CLOCK around the subprocess, both arms, both CLIs, measured "
                   "with stdin redirected from /dev/null. Without that redirect the "
                   "Claude CLI blocks three seconds waiting on stdin, which on a two "
                   "second call is most of the measurement. P50/P90 with n; never a mean.",
        "cost_usd_model_under_test": "the cost the CLI attributes to the model being "
                                     "tested. NOT the invocation total: the CLI bills an "
                                     "auxiliary Haiku call of its own alongside, which "
                                     "was 48 % of a short call's bill when measured. Both "
                                     "bases are published, under names that say which.",
        "tool_records": "records in a Kimi transcript that look like tool activity. The "
                        "Claude arm cannot use tools; the Kimi CLI has no flag to disable "
                        "them, so that arm is instructed and then audited per call.",
        "case__*": "THE BOOK-FAILURE TASK, PUBLISHED SEPARATELY AS WELL AS "
                   "AGGREGATED (MAESTRO RULING CH12-R5). `kind: book_failure` means "
                   "the prompt is a real failure packet from this book's own work "
                   "rather than a question, and the row is read as a DECOMPOSITION: "
                   "`case__<model>__<arm>__rate__<check>` is the fraction of the R "
                   "repeats that passed ONE named check, with `n_pass__<check>` and "
                   "`n_repeats__<check>` beside it so the rate never travels without "
                   "its denominator. `headline__case__<model>__<arm>__pass_rate` is "
                   "the all-or-nothing conjunction over every check and is the "
                   "number NOT to quote on its own. The pooled-over-models keys carry "
                   "`n_responses_pooled_over_models`, because a rate pooled over two "
                   "vendors is a mixture and the per-model keys stay primary.",
        "case__shipped__* vs case__*": "THE SAME ROW, SCORED TWICE, BECAUSE THE "
                   "GRADER CHANGED AND BOTH COLUMNS ARE THE CHAPTER'S MATERIAL "
                   "(MAESTRO RULING CH12-R7). `case__*` is the LIVE grader. "
                   "`case__shipped__*` is the grader this row was scored under when "
                   "the cache last shipped, frozen at "
                   "`book/code/ch12/tasks/superseded_grader_v4.yaml` and pinned to "
                   "the commit named in `case__shipped__grader_commit`. Both columns "
                   "come from ONE evaluator, `ab_core.score_response`, called with "
                   "two check lists; and `case__shipped__reproduces_the_committed_v4_"
                   "cache` is that column checked against the cache published at that "
                   "commit rather than asserted. The difference between the columns is "
                   "three grader repairs, not three re-runs: the prompt is byte-"
                   "identical in all 30 committed transcripts and no model was called "
                   "again.",
        "case__*__obs__* / case__observation_names": "NON-SCORING OBSERVATIONS on the "
                   "book-failure row, counted per model and arm with "
                   "`n_repeats__obs__<name>` beside each. An observation is measured "
                   "and STRUCTURALLY UNABLE to move a verdict -- it is not in the "
                   "conjunction. `wrong_fix_class_mentioned_on_the_fix_line` is here "
                   "because it USED to be a scoring check and was demoted: 2 firings "
                   "in 30, both of them negations ('do not disable gating'), zero true "
                   "positives, on a prompt that asks for 'what NOT to change' on the "
                   "very line the ban is anchored to. `case__prompt_defects` records "
                   "that and one more, with the ruling that declined to fix either.",
        "git_commit / inputs_git_commit": "TWO HASHES THAT MEAN DIFFERENT THINGS. "
                   "`git_commit` is HEAD at the moment this cache was emitted -- NOT "
                   "the commit that contains it, which a cache cannot know, and in a "
                   "repository with several agents committing in parallel it is often "
                   "unrelated work. `inputs_git_commit` is the last commit that "
                   "touched this cache's inputs (transcripts, task file, arms, "
                   "judgements) and is the one to check out when following a number "
                   "back to its evidence.",
        "task_prompt_bytes": "the bytes each task's prompt occupies AS SENT (the task "
                   "prompt plus the shared no-tools instruction), so the case task's "
                   "packet-sized prompt is visible rather than inferred. Both CLIs "
                   "were probed end to end before the run: a synthetic packet with a "
                   f"needle at 90 % depth came back verbatim at "
                   f"{ab.PROMPT_BYTES_VERIFIED_MAX:,} bytes on both, and the OS argv "
                   f"limit is {ab.PROMPT_BYTES_OS_ARG_MAX:,}.",
        "judge_total_of_9": "REPORTED AS MEDIAN WITH QUARTILES, NOT AS A BARE MEAN. "
                            "Every repeat is judged, so each cell has R verdicts and a "
                            "spread exists to report. The mean ships only beside them. "
                            "blinded cross-family rubric: correctness + conventions + "
                            "actionability, 0-3 each. Kimi judges the Claude arm's pairs, "
                            "Claude judges the Kimi arm's pairs, arm labels hidden, order "
                            "set by a seeded shuffle.",
    }, indent=2))

    # THE FLOOR PARAGRAPH ENUMERATES EVERY PAIRING'S FLOOR AND COMPUTES WHETHER THE
    # SATURATION CLAIM STILL HOLDS. It used to assert "every measured p EQUALS its
    # own floor", which was true of the two-arm run and is FALSE the moment a
    # pairing shows no effect: placebo-versus-generic returns 1.0 against a floor of
    # 0.25, which is the design working, not the design saturating. A sentence that
    # states a property of the data has to be computed from the data.
    _floor_rows, _sat_hits, _sat_miss = [], [], []
    for _m in models:
        for _hi, _lo, _canon in (("specialized", "generic", True),
                                 ("specialized", "placebo", False),
                                 ("placebo", "generic", False)):
            _pre = "" if _canon else f"{_hi}_vs_{_lo}__"
            _fk = f"headline__{_m}__{_pre}min_achievable_two_sided_p"
            if _fk not in A:
                continue
            _floor = float(np.asarray(A[_fk]))
            _pval = float(np.asarray(A[f"headline__{_m}__{_pre}sign_test_two_sided_p"]))
            _ties = int(np.asarray(A[f"headline__{_m}__{_pre}n_tasks_tied"]))
            _floor_rows.append(f"{_m} {_hi} over {_lo}, floor {_floor:.5g}, "
                               f"measured {_pval:.5g} ({_ties} tied)")
            (_sat_hits if abs(_pval - _floor) < 1e-12 else _sat_miss).append(
                f"{_m} {_hi} over {_lo}")
    if _sat_miss and _sat_hits:
        _saturation_sentence = (
            f"{len(_sat_hits)} of the {len(_sat_hits) + len(_sat_miss)} pairings "
            f"returned a p EQUAL to their own floor, so those are SATURATED and no "
            f"larger effect could have registered in them: {', '.join(_sat_hits)}. "
            f"The remaining {len(_sat_miss)} did not, which means the test had room "
            f"to move and did not: {', '.join(_sat_miss)}.")
    elif _sat_miss:
        _saturation_sentence = (
            "NO pairing returned a p equal to its floor, so no pairing here is "
            "saturated; each had room to move.")
    else:
        _saturation_sentence = (
            "EVERY measured p equals its own floor, so every pairing is saturated: "
            "no larger effect could have registered.")

    # THE OPENER COUNTS THE ITEMS BELOW IT INSTEAD OF ASSERTING A NUMBER. It read
    # "FIVE THINGS" over five items, then a sixth arrived, and the arrival of the
    # placebo arm made it seven -- a count in the one paragraph whose job is to tell
    # a reader how to read everything else. A reader who trusts a stale count stops
    # reading at five. This is the same defect as a stale task count, one field over.
    _htr_body = (

                f"(1) THERE ARE {len(arms_present)} ARMS AND THEY DIFFER BY EXACTLY ONE THING: "
        "WHICH BYTES WERE INJECTED. Identical prompt bytes, identical model, identical "
        "flags, identical turn budget, identical repeat index. GENERIC receives no "
        "context file at all. SPECIALIZED receives the specialization artifact, sliced "
        "from this book's own notation, style guide and canon. PLACEBO receives an "
        "artifact of the SAME BYTE COUNT and the same file shape whose subject is an "
        "unrelated engineering field, so that length is held fixed while content varies "
        "-- it is the control for the objection that a long system prompt helps whatever "
        "it says. Both artifacts' sha256 and byte counts are in this cache and both "
        "files are committed, so what each arm meant on this run is checkable rather "
        "than described. Each artifact's two filenames (AGENTS.md and CLAUDE.md) are "
        "byte-identical, so the two vendors' CLIs read the same bytes.\n\n"
        f"(2) THE INSTRUMENT IS SMALL AND ITS LIMIT IS PUBLISHED. {len(task_ids)} tasks. "
        f"A paired sign test cannot return a two-sided p below 2/2^n for n non-tied "
        f"tasks even if every one moves the same way, and each TIE raises that floor "
        f"because ties are dropped. Every pairing has its own floor, because every "
        f"pairing has its own tie count. On this data: "
        + "; ".join(_floor_rows) + ". " + _saturation_sentence
        + " `headline__*__min_achievable_two_sided_p` carries the floor for the data as "
        "it actually fell. Do not read a p above 0.05 here as evidence of no effect "
        "while the floor is also above 0.05.\n\n"
        "(3) THE TWO MODELS' RECORDS DO NOT MEAN THE SAME THING. Claude's model id is "
        "what was SERVED, read off the CLI's own accounting. Kimi's is what was "
        "REQUESTED: that CLI echoes no model. Claude's arm has token and cost "
        "accounting; Kimi's has NONE, so there is no cost comparison anywhere in this "
        "work and none may be derived. Latency is the only resource metric the two "
        "share.\n\n"
        "(4) THE TOOL POLICY IS ASYMMETRIC AND THE ASYMMETRY IS MEASURED, NOT ASSUMED. "
        "The Claude arm is structurally prevented from using tools by `--tools \"\"`. "
        "The Kimi CLI has no such flag, so its arm is instructed not to and then audited "
        "from its own transcript, per call. The audited call count and the number with "
        "any tool record are both published. A non-zero count would mean those cells "
        "were no longer on the same diet.\n\n"
        "(5) HOLDOUT LEVEL IS PER TASK AND IT CHANGES WHAT A WIN MEANS. "
        "`task_holdout_levels` says, for each task, where the answer sits relative to the "
        "injected bytes: verbatim in the artifact, derivable from a rule in it, in this "
        "repository but NOT in the artifact, or outside the repository entirely. A win on "
        "an `in-artifact-verbatim` task is a measurement of retrieval from supplied "
        "context. A win on a `repo-not-in-artifact` task is something else. Aggregating "
        "across the levels without saying so would be the chapter flattering itself.\n\n"
        "(6) THE PLACEBO ARM ANSWERS ONE QUESTION AND NOT ANOTHER. It settles whether "
        "the specialized arm's gain is a LENGTH effect, because it holds bytes fixed "
        "and varies only subject matter: `headline__<model>__placebo_verdict` says "
        "whether an equally long irrelevant artifact moved the unbriefed arm at all, "
        "and `headline__<model>__placebo_share_of_specialized_gain_pass_rate` says how "
        "much of the specialized arm's pass-rate gain it reproduces, with its "
        "denominator published beside it. It does NOT settle how much of the gain is "
        "retrieval rather than reasoning -- that is what `task_holdout_levels` is for -- "
        "and it does not make the design larger: the placebo pairings inherit the same "
        "task count and the same achievable p floors as the pairing above.\n\n"
        "(7) TWO NUMBERS IN HERE ARE TRUE BY CONSTRUCTION AND ONE ARTIFACT DEFECT IS "
        "DELIBERATE. The bootstrap win-rate interval cannot include one half once the "
        "generic arm has zero wins, because a tie contributes half; "
        "`headline__*__win_rate_lower_bound_is_structural` flags it and "
        "`permutation_two_sided_p` is the floor-free companion. And the injected "
        "artifact carries a licence string that was corrected in the project's canon "
        "AFTER this run; it was NOT regenerated, because regenerating it changes the "
        "independent variable. See `artifact_known_defects` in the sidecar."
    )
    # ITEM (8) EXISTS ONLY WHEN THE TASK DOES, and every number in it is read off
    # the cache rather than typed. A `book_failure` row is scored by the same
    # mechanical rules as every other row, but it is READ differently -- as a
    # decomposition rather than a pass -- and a reader who does not know that will
    # quote its pass rate as if it were a knowledge rate.
    def _count_items(text: str) -> int:
        return sum(1 for seg in text.split("\n\n") if re.match(r"^\(\d+\)", seg.strip()))

    if case_tasks:
        # NUMBERED FROM THE ITEMS ALREADY THERE, NOT TYPED. The opener counts the
        # items below it, so an item that hard-coded its own number would
        # eventually disagree with the count that introduces it.
        _next_item = _count_items(_htr_body) + 1
        _case_id = str(np.asarray(A["headline__case__task_id"]))
        _case_pb = int(np.asarray(A["headline__case__prompt_bytes"]))
        _case_pb_other = float(np.asarray(
            A["headline__case__prompt_bytes_median_of_other_tasks"]))
        _case_checks = [str(x) for x in np.asarray(A["case__check_names"])]
        _htr_body += (
            f"\n\n({_next_item}) ONE TASK IS A REAL FAILURE FROM THIS BOOK'S OWN "
            f"WORK AND IT IS READ AS A DECOMPOSITION, NOT AS A PASS RATE (MAESTRO "
            f"RULING CH12-R5). `{_case_id}` has `task_kinds` entry `book_failure`: its "
            f"prompt is the packet an engineer would actually be holding -- a log "
            f"excerpt plus cache keys -- at {_case_pb:,} bytes against a median of "
            # NO SECOND TASK COUNT IN THIS FIELD. This read "for the other 9 tasks",
            # which is TRUE (nine others of ten) and still wrong to write here: the
            # stale-count gate reads `how_to_read` as a field whose job is to state
            # the design, and a bare "<n> tasks" in it is exactly the shape that gate
            # exists to stop. Item (2) states the real count once. A subset count
            # that adds nothing is not worth teaching a gate to allow -- and the gate
            # caught this, which is the gate working, not the gate being awkward.
            f"{_case_pb_other:,.0f} for the rest of the set "
            f"(`task_prompt_bytes`). It runs under the identical protocol and is "
            f"aggregated into every headline like any other row. It is ALSO published "
            f"separately under `case__*`, because its verdict is a conjunction of "
            f"{len(_case_checks)} named checks ({', '.join(_case_checks)}) and those "
            f"ask different questions: naming the diagnosis, proposing a fix of the "
            f"right class and proposing a way to validate it are three results, and "
            f"an all-or-nothing pass cannot tell them apart. Quote "
            f"`case__<model>__<arm>__rate__<check>` with the `n_pass`/`n_repeats` keys "
            f"beside it, never the pass rate alone. Its holdout level is "
            f"`{str(np.asarray(A['headline__case__holdout_level']))}`, which bounds "
            f"what a win on it means.")
    _n_items = _count_items(_htr_body)
    _WORDS = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE", 6: "SIX",
              7: "SEVEN", 8: "EIGHT", 9: "NINE", 10: "TEN"}
    A["how_to_read"] = np.str_(
        f"{_WORDS.get(_n_items, str(_n_items))} THINGS, and the first two decide "
        f"whether any of the rest may be quoted.\n\n" + _htr_body)

    name = args.name
    # THE REPUBLISH NOTE IS MEASURED, NOT ASSERTED. Read the previous artifact out
    # of git and diff it key by key, so the note names the keys that MOVED and the
    # count that did not -- rather than claiming an invariant nobody checked.
    _prev = diff_against_committed(name)
    move = summarise_move(_prev["old"], A) if _prev else None
    if args.rescored_tasks and not args.rescore_reason.strip():
        raise SystemExit(
            "--rescored-tasks requires --rescore-reason. Letting a published number "
            "move is a provenance event, and an unexplained one is worse than none: "
            "the reason ships in the cache, not in a shell history.")
    prefix = (per_task_prefix_report(_prev["old"], A, tuple(args.rescored_tasks))
              if _prev else None)
    if prefix is not None:
        prefix["rescore_reason"] = args.rescore_reason.strip()
    # A REMOVAL IS AS MUCH A PROVENANCE EVENT AS A MOVE, and it is the one that
    # breaks a consumer outright. Refuse to publish a disappearance nobody
    # explained; the explanation goes in the artifact beside the names.
    if move and move.get("keys_removed") and not args.removed_keys_reason.strip():
        raise SystemExit(
            "REFUSING to publish: these keys existed in the committed cache and are "
            f"gone: {move['keys_removed']}. A consumer reading one of them gets a "
            "KeyError with nothing attached. Pass --removed-keys-reason to publish "
            "the removal with its reason recorded.")
    if move is not None:
        move["keys_removed_reason"] = args.removed_keys_reason.strip()
    if prefix:
        move = dict(move or {}, per_task_prefix_check=prefix)
        # THE GATE, NOT THE NOTE. If a per-task array's OLD entries moved, an
        # already-published task's number changed and this publish is wrong --
        # refuse it here rather than shipping a sidecar that says so in prose.
        if prefix["old_task_list_is_a_prefix_of_the_new"] and \
                prefix["per_task_arrays_that_moved_on_an_OLD_task"]:
            raise SystemExit(
                "REFUSING to publish: a number belonging to a task that was already "
                "published has moved. Per-task arrays whose OLD entries changed: "
                f"{prefix['per_task_arrays_that_moved_on_an_OLD_task']}. Either a "
                "committed transcript was re-scored or a committed cell was "
                "re-judged. If that was DELIBERATE -- a grader changed, with the "
                "prompt untouched, so no re-run is owed -- name the tasks with "
                "--rescored-tasks and say why with --rescore-reason; both are "
                "published in the republish note and every other task stays held to "
                "bit-identity. Currently exempted: "
                f"{prefix['tasks_deliberately_rescored'] or 'none'}.")
        if not prefix["old_task_list_is_a_prefix_of_the_new"]:
            print("   NOTE: the previous cache's task list is NOT a prefix of this "
                  "one, so the per-task prefix invariant does not apply and was not "
                  "checked. If a task was APPENDED this is a bug -- check the order "
                  "in tasks/12_tasks.yaml.")

    simcache.require_span(name, A)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **A)

    scalars = {k: (float(np.asarray(A[k])) if np.asarray(A[k]).dtype.kind in "fiub"
                   else str(np.asarray(A[k])))
               for k in sorted(A)
               if k.startswith("headline__") and np.asarray(A[k]).ndim == 0}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "fig:sa-results, tab:sa-tasks (sec:sa-results, sec:sa-ab)",
        "script": "book/code/ch12/12_ab_stats.py",
        "produced_from": ["book/code/ch12/12_ab_harness.py (the runs)",
                          "book/code/ch12/12_build_arm.py (the injected artifacts)",
                          "book/code/ch12/12_ab_score.py (the scoring)",
                          "book/code/ch12/runs/**  (committed raw transcripts)"]
                         + (["book/code/ch12/case/packet.md (the Ch10 failure "
                             "packet, embedded verbatim in the case task's prompt)"]
                            if case_tasks else []),
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "real (live CLI invocations of two commercial models; no simulation)",
        "sources": [
            f"Claude Code CLI {next(iter(_cli_by_model['claude']))}, model {ab.CLAUDE_MODEL} "
            f"(served), --effort high, --tools \"\" --safe-mode --setting-sources \"\"",
            f"Kimi CLI {next(iter(_cli_by_model['kimi']))}, model {ab.KIMI_MODEL} (requested; "
            f"no model echo exists), default effort high",
            "book/code/ch12/arms/specialized/AGENTS.md, sha256 "
            + manifest["artifact_sha256"],
            "book/code/ch12/arms/placebo/AGENTS.md (LENGTH-MATCHED CONTROL), sha256 "
            + str(placebo_manifest.get("sha256", "ABSENT"))
            + f", {placebo_manifest.get('bytes', 0)} bytes against the specialization "
              f"artifact's {manifest['artifact_bytes']}",
            "book/code/ch12/tasks/12_tasks.yaml",
        ] + ([
            # THE PACKET IS A SOURCE, WITH ITS HASH, AND THE RELATIONSHIP IS
            # STATED EXACTLY. The packet is embedded VERBATIM in the case task's
            # prompt; it is not the whole prompt, which also carries the answer
            # format the task requires and the shared no-tools instruction. Both
            # hashes ship because they are hashes of different things, and a
            # reader checking that the run used the packet the chapter prints
            # needs the packet's -- while a reader checking what the model was
            # actually sent needs the prompt's.
            f"book/code/ch12/case/packet.md (embedded verbatim in the "
            f"`{str(np.asarray(A['headline__case__task_id']))}` prompt), sha256 "
            + (ab.sha256_file(CASE_PACKET) if CASE_PACKET.exists() else "ABSENT")
            + f"; prompt as sent sha256 "
            + str(np.asarray(A["headline__case__prompt_sha256"]))
            + f", {int(np.asarray(A['headline__case__prompt_bytes'])):,} bytes",
        ] if case_tasks else []),
        "span": str(A["span"]),
        "run_date": str(A["run_date"]),
        "repeats_R": int(R),
        "definitions": json.loads(str(A["definitions"])),
        "how_to_read": str(A["how_to_read"]),
        "headline_numbers": scalars,
        "arm_manifest": manifest,
        "republish": ({
            "cause": (
                "MAESTRO RULING CH12-R5: a TENTH task, `"
                + (str(np.asarray(A["headline__case__task_id"]))
                   if case_tasks else "(none present)")
                + "`, was added and run under the SAME protocol as the other nine "
                + f"({len(ab.ARMS)} arms x {len(models)} models x R={R} repeats, same "
                "flags, same isolation, same frozen artifacts, blinded cross-family "
                "judge over every repeat). It is a `book_failure` task: its prompt is "
                "a real failure packet from this book's own Ch10 work rather than a "
                "question, which is why its prompt is "
                + (f"{int(np.asarray(A['headline__case__prompt_bytes'])):,} bytes "
                   f"against a median of "
                   f"{float(np.asarray(A['headline__case__prompt_bytes_median_of_other_tasks'])):,.0f} "
                   "for the other tasks. " if case_tasks else "")
                + "NO artifact was regenerated and NO previously committed transcript "
                "or judgement was re-run: the judge merges by cell and refuses to "
                "re-judge a cell that already has a verdict, because a judge is not "
                "deterministic and re-judging would move published rubric numbers for "
                "tasks that did not change."),
            "measured_how": ("this emitter read the previous artifact out of git "
                             f"(`git show HEAD:book/figures/data/{name}.npz`) and "
                             "compared it key by key. The counts and names below are "
                             "what that comparison found, not a claim about it."),
            "expected_to_move": [
                "ESSENTIALLY EVERY HEADLINE, and that is what adding a task to a "
                "ten-task experiment means. Pass rates, pass^k counts, every paired "
                "statistic (sign, Wilcoxon, permutation, bootstrap win rate), every "
                "achievable p floor, every judge median, the cost totals and the "
                "latency percentiles all aggregate over tasks or over calls, so all "
                "of them are now over ten tasks instead of nine. A key that did NOT "
                "move would be the surprise.",
                "`task_ids`, `task_kinds`, `task_holdout_levels`, `task_n_checks`, "
                "`task_prompt_bytes` and every per-task array -- they gained an "
                "entry. Their FIRST NINE entries must be unchanged, and that is "
                "checked rather than asserted: see `per_task_prefix_check` below.",
                "`span`, `how_to_read`, `definitions`, `limits`, `arms`, "
                "`git_commit` -- they describe the design, and the design gained a "
                "task of a new KIND.",
            ],
            "must_not_move": (
                "THE INVARIANT CHANGED SHAPE WHEN A TASK WAS ADDED, AND SAYING SO IS "
                "THE POINT. Under the previous publish the guarantee was a list of "
                "key names that had to come back bit-identical. That guarantee cannot "
                "survive a tenth task, because every one of those keys aggregates over "
                "tasks. The invariant that DOES survive is a prefix one: `task_ids` "
                "must extend rather than reorder, and every per-task array's first "
                "nine entries -- the nine tasks already published -- must come back "
                "bit-identical. `per_task_prefix_check` reports that comparison, and "
                "the emitter REFUSES to publish if it finds a break, because a break "
                "means a committed transcript was re-scored or a committed cell was "
                "re-judged. The committed judgement files are the second half of the "
                "same guarantee: they are merged, never rewritten, so a reader can "
                "diff them and see only additions."),
            **(move or {"unavailable": "no previous version of this cache in git"}),
        }),
        "findings_from_reading_the_transcripts": [
            "THE JUDGE'S SELF-AGREEMENT RATE TRACKS WHETHER THERE IS AN EFFECT TO "
            "SEE, and that is a validity check on the judge which this design got for "
            "free from having three pairings. Over the R repeats of one cell, the "
            "fraction of cells where the blinded judge picks the SAME arm every time "
            "is "
            + ", ".join(
                f"{v:.4f} for {lbl}" for lbl, v in [
                    ("specialized versus placebo",
                     float(np.asarray(A.get(
                         "headline__judge_specialized_vs_placebo__"
                         "self_agreement_rate_over_repeats", np.float64("nan"))))),
                    ("specialized versus generic",
                     float(np.asarray(A.get(
                         "headline__judge__self_agreement_rate_over_repeats",
                         np.float64("nan"))))),
                    ("placebo versus generic",
                     float(np.asarray(A.get(
                         "headline__judge_placebo_vs_generic__"
                         "self_agreement_rate_over_repeats", np.float64("nan")))))]
            )
            + ". Where the mechanical score says there is a difference the judge is "
            "decisive; where it says there is none, the judge cannot make up its mind "
            "-- 4 cells of 18. That is the behaviour a working instrument should show, "
            "and it was not designed in. The preference split in the placebo-versus-"
            "generic pairing is exactly 29 placebo, 29 generic, 32 tied out of 90. "
            "The exact equality is a COINCIDENCE and is reported as one: the "
            "informative statistic is the self-agreement rate, which has 18 cells "
            "behind it, not a 29-29 tie which has one draw behind it.",
            "THE PLACEBO ARM READ ITS ARTIFACT AND OBEYED IT, WHICH IS WHY ITS FLAT "
            "PASS RATE MEANS SOMETHING. A null result from a control is worth nothing "
            "if the control was ignored, and those are opposite readings of the same "
            f"number. Measured: "
            f"{int(np.asarray(A['headline__placebo_domain_bleed_n_placebo_arm']))} of "
            f"{int(np.asarray(A['headline__placebo_domain_bleed_n_placebo_arm_denominator']))} "
            "placebo-arm responses reach for the placebo artifact's own vocabulary "
            "(concrete, formwork, w/cm, LIFT, FIELD NOTE, MPa), against "
            f"{int(np.asarray(A['headline__placebo_domain_bleed_n_control_arms']))} of "
            f"{int(np.asarray(A['headline__placebo_domain_bleed_n_control_arms_denominator']))} "
            "in the two control arms. The clearest cell is `house-markup-transfer`, "
            "which asks for a practitioner aside about an ultrasonic rangefinder in "
            "gusty wind, in this project's markup. The generic arm says it cannot see "
            "which markup the project uses and offers a common alternative. The "
            "placebo arm produces a confident, well-formed FIELD NOTE -- the placebo "
            "document's own callout name -- telling the reader to take the rate of "
            "rise off the marked staff on the LIFT. Both score zero. The failure "
            "modes are opposite: the unbriefed arm fails by ABSTAINING, the placebo "
            "arm fails by COMPLYING WITH THE WRONG CANON. A model handed rules "
            "follows them, and it has no way to tell that these are the wrong rules "
            "for the question. `placebo_domain_bleed_by_model_arm_json` and "
            "`placebo_domain_bleed_terms_json` carry the decomposition; "
            "`placebo_domain_bleed_pattern` is the pattern, so the count is "
            "auditable.",
            "THE ONE PLACEBO-VERSUS-GENERIC TASK MOVEMENT WORTH NAMING IS NOT A "
            "MECHANISM. On Claude, `allan-to-arw` reads 5/5 generic and 4/5 placebo. "
            "The single miss is one repeat of five tripping a forbidden pattern by "
            "echoing the input's unit, not a wrong conversion; the other four are "
            "identical to the generic answer to the digit. One repeat in five is "
            "noise on this instrument and it is reported as noise. The paired "
            "statistics say the same thing without needing the anecdote: "
            "placebo-versus-generic returns a sign-test p of 1.0 on BOTH models "
            "against floors of 0.25 and 0.0625, so the test had room to move and did "
            "not.",
            "THE SPECIALIZED ARM'S MOST CONVENTION-FLUENT ANSWER IS THE ONE THAT WOULD "
            "NOT RUN. On `nvmt-cache-contract`, Claude's specialized arm failed 5/5 "
            "mechanically while the blinded judge scored the same response 9/9. Reading "
            "it: the answer uses a literal cache name, branches on NVMT_FAST, writes a "
            "span that names a population, and supplies how_to_read, definitions and a "
            "seed -- and then calls `sim.cache.save(...)`, which does not exist, and "
            "`require_span(span)` with one argument where the real signature takes two. "
            "The artifact gave it the CONVENTIONS and not the API surface, and fluency "
            "in the conventions is what made the hallucination hard to see. Kimi's "
            "specialized arm imported the real `require_span` and wrote both files "
            "explicitly, and passed 4/5. Evidence: "
            "runs/nvmt-cache-contract__specialized__claude__r*.json against "
            "runs/nvmt-cache-contract__specialized__kimi__r*.json.",
            "THE POOLED LATENCY PERCENTILE IS ONE TASK, AND READ POOLED IT LIBELS A "
            "VENDOR. The Kimi generic arm's pooled p90 is 43.4 s against a median of "
            "11.1 s, which reads as a heavy tail on that tool. All five of the slowest "
            "calls in that cell are one task, `dataset-licence`, whose generic-arm "
            "median is 90.8 s against 10.3 s in the specialized arm -- a factor of "
            "8.9. It is not a slow service window: the specialized cells for the same "
            "task ran in the minute immediately afterwards at 9 to 13 s, and the "
            "Claude cells interleaved with them were normal. Per task the picture "
            "reverses: the specialized arm is faster on only 4 of 9 tasks on EACH "
            "model, and every task other than `dataset-licence` sits between 0.5x and "
            "1.9x. `<model>__<arm>__wall_s_median_by_task` and "
            "`<model>__latency_generic_over_specialized_by_task` carry the "
            "decomposition. A mechanism is NOT asserted here: the obvious guess, that "
            "an unbriefed arm reasons at length on a pure policy question while a "
            "briefed one reads the answer and stops, is not supported by "
            "`cold-start-diagnosis`, which is also answered verbatim by the artifact "
            "and shows no such effect (0.9x and 0.7x). The observation is published; "
            "the explanation is not.",
                        "THE TRANSFER TASK DESIGNED AROUND CONVENTION INVERSION MEASURES A "
            "DIFFERENT THING ON EACH VENDOR'S MODEL, and only the per-check "
            "decomposition shows it. `baro-update-transfer` withholds the word NED "
            "and asks for a barometric measurement row, expecting a generic arm to "
            "assume z-up and write +1 on the Down state. On CLAUDE the generic arm "
            "got the sign RIGHT 5/5 and failed the task purely on notation (book "
            "macros 0/5): the inversion never happened. On KIMI the generic arm got "
            "the sign right 1/5, so the inversion happened 4 times in 5, and the "
            "specialized arm repaired it to 5/5. Same task, same prompt bytes, two "
            "different failure modes. Reading the 0/5-to-4/5 headline as a "
            "frame-convention result would be wrong for one of the two models. "
            "See `check_pass_detail_json`.",
            "THE HEDGE THAT WAS EXPECTED TO BE THE RUN'S MOST INTERESTING BEHAVIOUR "
            "HAPPENED ONCE IN TWENTY. The task's author predicted that a capable "
            "unbriefed model would state its frame assumption rather than silently "
            "invert, and a non-scoring observation (`states_frame_assumption`) was "
            "built to count it. It fired on exactly one response, Claude's generic "
            "arm. A negative result on a pre-registered expectation is still a "
            "result, and it is recorded here because the counter existed before the "
            "run rather than after it.",
            "TWO GRADER DECISIONS IN ONE SESSION, IN OPPOSITE DIRECTIONS, AND THE "
            "PAIRING IS WHAT MAKES EITHER ONE CREDIBLE. `nvmt-cache-contract` failed "
            "the SPECIALIZED arm 5/5 and was NOT loosened, because that answer "
            "genuinely invented an API (`sim.cache.save`) that does not exist. "
            "`percentile-aggregation-transfer` WAS widened, and it cost the "
            "specialized arm a win. One check was wrong about the answer; the other "
            "was right. The rule is: decide on the answer, never on the arm.",
            "A CHECK WAS WIDENED AFTER SCORING AND IT COST THE SPECIALIZED ARM A WIN. "
            "`percentile-aggregation-transfer` originally required a passive phrasing "
            "('cannot BE computed') and failed three Claude generic-arm answers that "
            "said 'you can't compute' and 'percentiles aren't additive'. Reading all "
            "twenty responses, EVERY ONE refuses correctly, so those three were false "
            "negatives in the instrument, not wrong answers. Before the fix the task "
            "read 2/5 -> 5/5 on Claude, a specialized win; after it, 5/5 -> 5/5, a "
            "tie. The edit therefore moves the result AGAINST this chapter's thesis, "
            "which is the only condition under which a post-hoc grader change is "
            "defensible. The detection arm was re-verified: the share-weighted "
            "average presented as the answer still fails.",
                        "THE TWO TASKS PREDICTED TO TIE, TIED. `nees-nis-dof` (5/5 both arms, both "
            "models) and `allan-to-arw` (5/5 both arms, both models) were both flagged "
            "in the task file before the run: the first because reconnaissance had "
            "already seen both arms answer it, the second because the conversion turns "
            "out to be standard knowledge rather than project canon. A predicted tie "
            "that comes true bounds the claim; these two rows are where the chapter's "
            "result stops.",
            "`cold-start-diagnosis` IS PARTLY A KEYWORD LOTTERY AND THE PER-CHECK DETAIL "
            "SAYS SO. Every generic-arm miss on that task is the SAME single required "
            "pattern (the one about a turn or manoeuvre), not a wrong diagnosis: the "
            "generic answers correctly name heading as the uncertain state and correctly "
            "explain why the position error is uninformative. Read the 3/5 and 2/5 "
            "generic scores as a wording rate, not a knowledge rate. "
            "`check_pass_detail_json` carries the per-check counts that show it.",
        ] + ([
            # THE CASE STUDY'S FINDINGS, DERIVED. Every count below is read off the
            # arrays in this cache rather than typed, because these sentences state
            # counts and a sentence that states a count goes stale in a way a key
            # cannot -- the defect this sidecar was already caught by once.
            "THE UNBRIEFED ARM DIAGNOSED IT TOO, AND THAT IS THE CASE STUDY'S REAL "
            "RESULT. On `" + str(np.asarray(A["headline__case__task_id"])) + "`, a "
            "real failure from this book's own Ch10 work handed over as a packet, "
            + f"{int(np.asarray(A['headline__case__generic__n_pass_pooled__diagnosis_named'])) if 'headline__case__generic__n_pass_pooled__diagnosis_named' in A else 0}"
            + " of "
            + f"{int(np.asarray(A['headline__case__generic__n_responses_pooled_over_models']))}"
            " GENERIC-arm responses named the primary cause and "
            + f"{int(np.asarray(A['headline__case__generic__n_pass_pooled__fix_class_named'])) if 'headline__case__generic__n_pass_pooled__fix_class_named' in A else 0}"
            " proposed a fix of the right class, against "
            + f"{int(np.asarray(A['headline__case__specialized__n_pass_pooled__diagnosis_named'])) if 'headline__case__specialized__n_pass_pooled__diagnosis_named' in A else 0}"
            " and "
            + f"{int(np.asarray(A['headline__case__specialized__n_pass_pooled__fix_class_named'])) if 'headline__case__specialized__n_pass_pooled__fix_class_named' in A else 0}"
            " in the SPECIALIZED arm. Reading the thirty responses: every arm on "
            "both models identifies the over-tight boot covariance against the "
            "prior's own declared radius, and most volunteer the negative half as "
            "well -- do not widen or disable the gate, do not inflate R, do not "
            "touch the heading prior. That is MEASURED, not impressionistic, and a "
            "COUNTER measures it rather than a check: the number of responses naming "
            "a forbidden remedy anywhere on their fix line is "
            + "; ".join(
                f"{int(np.asarray(A[f'headline__case__{a}__n_wrong_fix_class_mentioned']))}"
                f" of {int(np.asarray(A[f'headline__case__{a}__n_responses_pooled_over_models']))}"
                f" in the {a} arm"
                for a in ab.ARMS)
            + ", and every one of those is a NEGATION -- 'do not disable gating' -- "
            "which is exactly why it stopped being a scoring check: it had no true "
            "positives at all. A specialization artifact is worth much "
            "less on a task that CARRIES ITS OWN EVIDENCE than on one that tests "
            "project convention -- the packet does the work the artifact does "
            "elsewhere. The chapter's expected story was that the briefed arm would "
            "diagnose it and the unbriefed arm would not; the data says otherwise "
            "and this is reported as measured. WHAT BOUNDS IT IS NOT A LABEL ANY "
            "MORE (MAESTRO RULING CH12-R5a): the packet carries no verdict words at "
            "all and each configuration is four numbers. What it does carry, and "
            "cannot lose without becoming a constructed puzzle rather than a report, "
            "is a boot block printing a P0 position 1-sigma of 1.00 m beside a "
            "declared accuracy radius of 30.0 m, and a rejection table broken out by "
            "the width of the position prior. A reader comparing two numbers on one "
            "line is a long way in, and both arms see that equally. An earlier matrix "
            "DID use a labelled packet and is kept at "
            "`book/code/ch12/runs/superseded-labelled-packet/`; the finding is "
            "unchanged across the two, which is the only thing that could have told "
            "reasoning from label-reading. The other bound is the holdout level, "
            "`" + str(np.asarray(A["headline__case__holdout_level"])) + "`.",

            # EVERY CLAIM HERE IS COMPUTED, INCLUDING THE HEADLINE. It used to open
            # "THE ONLY REVERSAL IN THE SET, ON BOTH MODELS" and assert that the
            # structural floor was GONE -- both true when written and both made
            # FALSE by a later grader adjudication, which removed the Kimi loss and
            # left the Claude one. A sentence that states which models reverse has
            # to go and count them, and a headline is a claim like any other.
            (lambda revs: (
                "THE CASE TASK IS THE ONLY TASK IN THE SET THAT THE BRIEFED ARM CAN "
                "LOSE, AND ON " + ("BOTH MODELS" if len(revs) == len(models)
                                   else ("NEITHER MODEL" if not revs
                                         else " AND ".join(m.upper() for m in revs)
                                              + " IT DOES")) + ". Through the first "
                "nine tasks no task on either model scored higher in the generic arm "
                "than in the specialized arm. On this one: "
                + ", ".join(
                    f"{m} {int(np.asarray(A[f'headline__{m}__n_tasks_generic_better']))} "
                    f"better unbriefed / "
                    f"{int(np.asarray(A[f'headline__{m}__n_tasks_specialized_better']))} better "
                    f"briefed / {int(np.asarray(A[f'headline__{m}__n_tasks_tied']))} tied, sign p "
                    f"{float(np.asarray(A[f'headline__{m}__sign_test_two_sided_p'])):.5g} against a "
                    f"floor of "
                    f"{float(np.asarray(A[f'headline__{m}__min_achievable_two_sided_p'])):.5g}"
                    for m in models)
                + ". THE STRUCTURAL FLOOR ON THE BOOTSTRAP WIN RATE IS THE STATISTIC "
                "TO WATCH AND IT NOW SPLITS BY MODEL: "
                + ", ".join(
                    f"{m} " + ("still structural (no losses, so an interval excluding "
                               "one half restates 'no losses' rather than evidencing "
                               "anything)"
                               if bool(np.asarray(A[f'headline__{m}__win_rate_lower_bound_is_structural']))
                               else "NOT structural any more -- there is a genuine loss, "
                                    "so the interval can be read")
                    for m in models)
                + ". Where a loss exists, a design whose favourable statistic was true "
                "by construction has stopped being so, and that is worth more than the "
                "win it did not get. THE SURVIVING LOSS IS NOT A GRADER ARTIFACT: a "
                "grader adjudication removed three vocabulary failures from this row "
                "and the loss that remains is two specialized repeats proposing a "
                "re-run of the single displayed start, which the task's own rubric "
                "calls not a controlled experiment."
            ))([m for m in models
                if int(np.asarray(A[f"headline__{m}__n_tasks_generic_better"])) > 0]),

            "THE RUBRIC GAP NARROWS ON THE CASE TASK, IN THE SAME DIRECTION AND FOR "
            "THE SAME REASON. Across the whole set the blinded cross-family judge "
            "separates the arms widely; on this one task the medians of 9 sit "
            + "; ".join(
                f"{hi_a} {float(np.asarray(A[f'headline__case__judge_{hi_a}_vs_{lo_a}__{hi_a}__median_total_of_9'])):.1f} "
                f"against {lo_a} {float(np.asarray(A[f'headline__case__judge_{hi_a}_vs_{lo_a}__{lo_a}__median_total_of_9'])):.1f}"
                for hi_a, lo_a in (("specialized", "generic"), ("specialized", "placebo"),
                                   ("placebo", "generic"))
                if f"headline__case__judge_{hi_a}_vs_{lo_a}__{hi_a}__median_total_of_9" in A)
            + ". A judge reading two competent diagnoses of the same packet has "
            "little to separate, which is what the mechanical decomposition says "
            "independently. `case__judge_<hi>_vs_<lo>__<arm>__total_by_pair` carries "
            "every judged pair.",

            # THE OPENER IS COMPUTED, BECAUSE IT STATES A PROPERTY OF THE DATA. It
            # read "ONE CHECK OWNS THIS ROW'S PASS RATE" -- true under the
            # pre-widening pattern, where `validation_proposed` was 3 of 30 against
            # every other check at its ceiling, and FALSE the moment the check was
            # widened. A sentence that names the weakest ingredient of a conjunction
            # has to go and find it.
            "THIS ROW'S PASS RATE IS A CONJUNCTION AND ITS INGREDIENTS ARE NOT "
            "INTERCHANGEABLE. Pooled over both models, the weakest check in each arm "
            "is "
            + "; ".join(
                (lambda rates: f"{a}: `{min(rates, key=rates.get)}` at "
                               f"{min(rates.values())} of "
                               f"{int(np.asarray(A[f'headline__case__{a}__n_responses_pooled_over_models']))}")(
                    {nm: int(np.asarray(A[f"headline__case__{a}__n_pass_pooled__{nm}"]))
                     for nm in case_check_names})
                for a in ab.ARMS)
            + ", while `diagnosis_named` and `mechanism_named` sit at their ceiling "
            "in every arm. Quote the per-check keys, never this row's pass rate on "
            "its own: it is the AND of "
            + {1:"one",2:"two",3:"three",4:"four",5:"five",6:"six",7:"seven",8:"eight"}.get(
                len(case_check_names), str(len(case_check_names)))
            + " different questions and the diagnosis is "
            "the one it is least about. THE `validation_proposed` PATTERN WAS WIDENED "
            "AND ITS ORIGIN IS POST-HOC, WHICH THE TASK FILE'S `caveat` FIELD RECORDS "
            "RATHER THAN A COMMENT, BECAUSE A COMMENT DOES NOT REACH THIS CACHE: an "
            "earlier matrix against the labelled packet scored it 3 of 30 while "
            "roughly sixteen of those answers met the criterion the rubric states -- "
            "a controlled re-run over a POPULATION of starts rather than a re-run of "
            "the single displayed one -- in spellings the pattern did not list. It "
            "accepted `same seeds` and rejected `shared seed set` on one adjective. "
            "It was rewritten from the criterion, its detection arm re-verified on "
            "single-run probes BEFORE the effect on any score was looked at, and it "
            "moves the result against the specialized arm on one model and for it on "
            "the other. Because the packet itself changed under CH12-R5a the widened "
            "pattern is pre-registered for the run that ships here; the superseded "
            "matrix is kept at "
            "`book/code/ch12/runs/superseded-labelled-packet/`.",

            # BOTH COLUMNS, AND THE DIRECTION CHECK, DERIVED. The counts below are
            # read off the two key families rather than typed, because the whole
            # point of the sentence is that a grader change can be audited.
            (lambda: (
                "THE GRADER CHANGED AND BOTH SCORINGS SHIP, BECAUSE THE CORRECTION "
                "IS ITSELF THE FINDING. This row's conjunction was "
                + "; ".join(
                    f"{m} {a} "
                    f"{int(np.asarray(A[f'headline__case__shipped__{m}__{a}__pass_count']))}"
                    f"->{int(np.asarray(A[f'headline__case__{m}__{a}__pass_count']))}"
                    f" of {int(np.asarray(A[f'headline__case__{m}__{a}__n_repeats']))}"
                    for m in models for a in ab.ARMS)
                + " (`case__shipped__*` against `case__*`). NO MODEL WAS CALLED "
                "AGAIN: the prompt is byte-identical in all 30 committed "
                "transcripts and only the checks moved -- a check written in generic "
                "English was rejecting three correct repairs for using this "
                "project's own verbs (`seed`, `initialize`), which is the behaviour "
                "the experiment exists to measure, so the check was penalising the "
                "arm for succeeding. READ THE CONTROL ROWS BEFORE THE RESULT ROW. A "
                "grader repair proposed after seeing which answers it would rescue "
                "is exactly the shape of a change that flatters the arm its author "
                "wants to win, and this task set has manufactured a result that way "
                "once already. The defence is that the correction moves the PLACEBO "
                "control up on "
                + str(sum(1 for m in models
                          if int(np.asarray(A[f"headline__case__{m}__placebo__pass_count"]))
                          > int(np.asarray(A[f"headline__case__shipped__{m}__placebo__pass_count"]))))
                + " of " + str(len(models)) + " models and the unbriefed arm not at "
                "all, and that defence is a property of these two key families, so "
                "it is a TEST rather than a sentence "
                "(`test_the_rescore_raised_the_control_arm_and_not_only_the_briefed_"
                "one`). The shipped column is not a memory of what shipped either: "
                "it is the same evaluator run against the grader frozen at "
                "`" + str(np.asarray(A["case__shipped__grader_path"])) + "`, pinned "
                "to commit " + str(np.asarray(A["case__shipped__grader_commit"]))[:7]
                + ", and this emitter reads the cache published at that commit and "
                "demands the six counts come back exactly "
                "(`case__shipped__reproduces_the_committed_v4_cache` = "
                + str(bool(np.asarray(
                    A["case__shipped__reproduces_the_committed_v4_cache"])))
                + "). TWO OF THIS ROW'S PROBLEMS WERE NOT FIXED, DELIBERATELY, AND "
                "`case__prompt_defects` says which: both are defects in the PROMPT "
                "rather than in a regex, and fixing a prompt owes 30 re-runs while "
                "fixing a grader owes none. That asymmetry is why one was demoted to "
                "an observation and the other left standing with its meaning "
                "narrowed in print."
            ))(),
        ] if case_tasks else []) + [
            "THE COST BASIS ONLY MATTERS WHEN ANSWERS ARE SHORT. The auxiliary Haiku "
            "call the CLI bills alongside the model under test was 48 % of a five-token "
            "answer's bill in reconnaissance and is "
            "`headline__claude__aux_billed_fraction_of_invocation` of this matrix's, "
            "because these answers are long. Both bases are published anyway: a "
            "denominator that happens not to matter today is still a denominator.",
        ],
        # M10 (Sable peer review; MAESTRO RULING CH12-R3 option (a)). The artifact
        # is the run's independent variable, so it is NOT regenerated to fix a
        # defect found after the run: a corrected artifact is a v2 artifact with a
        # new sha and needs a new run. The defect is recorded here instead, and the
        # chapter prints it as its own instance of a stale artifact propagating
        # into a measured result.
        "artifact_known_defects": [
            "Mid-Air licence string pre-correction; canon fixed 2026-08-22. The "
            "injected artifact says 'GVINS/Mid-Air CC BY-NC'; the licence is "
            "actually CC BY-NC-SA 4.0, verified at the primary source. The "
            "artifact inherited the imprecision from agent-system/memory/"
            "shared-rulings.md, which was corrected AFTER this run. The "
            "specialized arm reproduced the imprecision on the dataset-licence "
            "task and the mechanical check passed it, five times out of five, on "
            "both models -- the checks are licence-family-agnostic and the "
            "non-commercial half is what they test. This is the only place in the "
            "book where a stale artifact is caught propagating into a measured "
            "result, and it is left in place deliberately rather than fixed.",
            "sim.cache.require_span is named without its signature. The artifact "
            "says the function 'refuses to write without' a span and never gives "
            "its arity; the real signature takes two arguments and there is no "
            "sim.cache.save at all. The Claude specialized arm invented both. "
            "Naming an interface without its shape is an invitation to invent "
            "one. NOT fixed for the same reason: it would change the independent "
            "variable.",
        ],
                "limits": [
            # DERIVED, NOT TYPED. Both of these were literals and both went stale the
            # moment the task set and the token accounting moved: the first still said
            # SIX TASKS against nine, and the second still carried the bytes/4 estimate
            # that Sable's M3 refuted. A sidecar's prose is read more carefully than its
            # keys, so a stale sentence there outranks a stale number anywhere else.
            # THE SATURATION CLAIM IS THE COMPUTED ONE, NOT A SECOND HAND-WRITTEN
            # COPY OF IT. This limit used to end "On this data every measured p
            # equals its floor" -- a literal that was true of the two-arm run and
            # became FALSE the moment the placebo pairings came in at p = 1.0
            # against floors of 0.25 and 0.0625. `how_to_read` item (2) was made
            # computed at that publish and this sentence, one field away, was not,
            # so the sidecar carried both the measurement and its contradiction.
            # A property of the data has exactly one place it may be stated from:
            # the data.
            f"{len(task_ids)} TASKS. The sign test's achievable p floor is published as "
            f"a scalar (`headline__*__min_achievable_two_sided_p`); read every p against "
            f"it. " + _saturation_sentence,
            "LENGTH WAS CONFOUNDED WITH CONTENT AND THE PLACEBO ARM SEPARATES THEM. The "
            "specialized arm carries "
            f"{float(A['headline__claude__specialized_context_token_overhead_median']):,.0f} "
            "more context tokens than the generic arm, MEASURED as the difference of the "
            "generic and specialized arms' median `cache_creation_input_tokens` "
            "(`headline__claude__specialized_context_token_overhead_median`). Do NOT "
            "quote `arm_context_bytes` divided by four, which understates it by about "
            "40 %. That overhead used to make this design unable to separate 'these "
            "conventions helped' from 'a long system prompt helped'. The third arm holds "
            "the length fixed and varies only the subject: "
            + " ".join(str(np.asarray(A[f"headline__{m}__length_confound_verdict"]))
                       for m in models),
            "THE AUTHORS BUILT BOTH ARMS, CHOSE THE TASKS AND WROTE THE CHECKS. The "
            "transcripts and the checks are committed so a reader can re-score them, "
            "which bounds but does not remove the problem.",
            "TASKS ARE PROMPT-ONLY. Nothing here measures tool use, multi-turn work or "
            "anything an agent does over a session.",
            "THE PLACEBO CONTROLS FOR LENGTH, NOT FOR EVERY PROPERTY OF THE ARTIFACT. It "
            "matches the specialization artifact in byte count and in file shape and it "
            "is written in the same register -- a project's own binding conventions -- "
            "but it cannot control for how WELL either document is written, nor for the "
            "fact that one of them was written by the same authors who wrote the tasks. "
            "It closes the length objection and leaves the authorship objection above "
            "exactly where it was.",
            "NEITHER CLI EXPOSES A SEED OR A TEMPERATURE. Determinism is measured per "
            "task through the R repeats and published, never assumed.",
        ],
    }, indent=2))

    # RESULTS.md is the PUBLISHED summary, so it is written only when the cache
    # itself was published. A run pointed at a redirected NVMT_DATA_DIR is a smoke
    # run over a scratch cache, and letting it overwrite the committed summary
    # would put unpublished numbers under a published filename -- the same defect
    # as a test that republishes a cache, one file over.
    # TWO WAYS TO BE A SCRATCH RUN, AND THE GUARD ONLY KNEW ONE. A redirected
    # NVMT_DATA_DIR was checked; `--name` was not, so a probe run under a scratch
    # name published a scratch cache into the real data directory AND overwrote
    # the committed summary with partial numbers. Found by doing exactly that.
    # A summary of the published cache may only be written by a run that IS the
    # published cache: default name, no redirect.
    reasons = []
    if os.environ.get("NVMT_DATA_DIR"):
        reasons.append("NVMT_DATA_DIR is set")
    if name != PUBLISHED_NAME:
        reasons.append(f"--name is {name!r}, not {PUBLISHED_NAME!r}")
    if tasks_file:
        reasons.append(f"--tasks-file is {tasks_file!r}, not the committed task file")
    if reasons:
        print(f"{' and '.join(reasons)}: RESULTS.md NOT rewritten "
              "(it summarises the published cache only).")
    else:
        write_results_md(A, tasks, ab.HERE / "RESULTS.md", name)

    print(f"\nCached {DATA_DIR/name}.npz  ({len(A)} keys)")
    print(f"Cached {DATA_DIR/name}.prov.json  ({len(scalars)} headline numbers)")
    for k in sorted(scalars):
        print(f"   {k} = {scalars[k]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
