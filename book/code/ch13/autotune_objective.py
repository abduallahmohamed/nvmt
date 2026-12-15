#!/usr/bin/env python3
"""Ch13 FOURTH ARM (CH13-R3) -- the classical auto-tuner's OBJECTIVE, metrics and parameter space.

MAESTRO RULING CH13-R3: simulation-expert designs the cost, the metrics and the cache keys;
coder-expert runs the optimizer under the shared budget. This file is therefore the objective and
nothing else: it contains no optimizer, no CLI, no network, and no loop. `evaluate(params)` is a
pure deterministic function of its arguments, so whatever surrogate is wired around it, the thing
being optimized is fixed and auditable.

WHY THIS ARM EXISTS. The chapter claims an agentic loop found and repaired a defect. The obvious
objection is that a classical method would have found it faster and cheaper, and the paper that
pairs Bayesian optimization with a filter-consistency cost is the strongest form of that
objection. So it is run against the SAME defect, under the SAME budget, and scored by the SAME
frozen gate. If it wins, that is the chapter's headline and it should be.

TWO ARMS, BECAUSE THE ONE-ARM VERSION ANSWERS A QUESTION NOBODY ASKED. The defect is an INITIAL
COVARIANCE, and a filter auto-tuner conventionally searches PROCESS NOISE. So:
  `process_only`  -- the four process-noise densities. THE FIX IS NOT IN THIS SPACE.
  `with_p0`       -- the same four plus `P0_pos`. The fix is reachable.

⚠⚠ OUTCOME, APPENDED 2026-08-25: THE PREDICTION ABOVE WAS REFUTED, AND IT IS LEFT STANDING VERBATIM
ON PURPOSE. `process_only` repaired the failure completely -- never-settled 8 -> 0, p95 6821.7 ->
1.383 m over 30 evaluations -- by inflating Q until the covariance grew fast enough for the
Mahalanobis gate to readmit the fixes it had been rejecting. It did not repair the over-tight prior;
it made the filter forget the prior fast enough not to matter.
THE PREDICTION IS NOT EDITED TO MATCH THE RESULT, and that is the whole point: a pre-registration
rewritten after the fact is not a pre-registration, it is a summary. A STALE CLAIM GETS CORRECTED; A
PRE-REGISTERED PREDICTION GETS ITS OUTCOME APPENDED. Anyone reading the paragraph above should read
it as what was believed before the run, never as a current claim about the search space.
Two caveats travel with the refutation and are in the cache: the winner is a BOUNDARY solution
(`accel_vrw` at 0.9999 of its log box, `accel_bias_rw` at 0.9971, `gyro_arw` at 0.9459) at a
physically absurd 7.99 m/s^2/sqrt(Hz), and it was UNGATED at the time of writing.
Whichever way it comes out is a result. If `process_only` fails and `with_p0` succeeds, the finding
is that a classical tuner is exactly as good as its parameter list, and choosing that list is the
judgement the loop is being credited with. If `process_only` succeeds anyway, that is more
interesting and it belongs in print ahead of anything the loop did.

⚠ THE FAILURE MODE THAT IS MEASURED RATHER THAN ASSUMED AWAY: A CONSISTENCY COST IS MINIMIZABLE BY
MAKING THE FILTER USELESS. Inflate every covariance and the innovations look perfectly consistent
while the position error diverges. So position error and the never-settled count are EVALUATION
metrics, reported beside the cost at every evaluation and never inside it. A tuner that wins on the
cost and loses on the error is the most informative outcome available here, and the cache carries
`headline__cost_minimized_while_error_grew` as an explicit boolean so nobody has to notice it.

SURROGATE (Maestro, CH13-R5): the published pairing uses a Student-t process; we run a GP and cite
the paper as the family with our simpler instantiation. The honest difference between the two is
tail robustness, and this objective has enormous tails -- a diverged start returns ANIS ~1e5. That
is handled HERE, explicitly, by winsorizing each start's ANIS at the baseline population's 99th
percentile and optimizing `log1p(J)`, rather than implicitly by the surrogate. The chapter states
that substitution rather than eliding it.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
CASE = CODE / "ch12" / "case"
LOOP = HERE / "loop"

for _p in (str(HERE), str(CODE), str(LOOP), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import case_core as CC                                            # noqa: E402
from sim import tracker as T                                      # noqa: E402

#: 3-dof position innovation, so a consistent filter has ANIS ~= 3.
NIS_DOF = 3

#: The objective's population: ALL 36 cells at the FIRST TWO seeds. Stratified over every cell
#: rather than over the 5 failing ones, deliberately -- optimizing on the failing subset is
#: selection-by-one-arm and would tune to it. The remaining six seeds are HELD OUT and are what the
#: winner is finally validated on through the frozen gate, so the tuner is scored on data it never
#: optimized against.
OBJECTIVE_SEEDS = tuple(CC.SEEDS[:2])
HOLDOUT_SEEDS = tuple(CC.SEEDS[2:])

#: The shipped values every search range is centred on, read from the filter rather than retyped.
_D = T.LooselyCoupledEKF()
SHIPPED = {
    "gyro_arw": _D.gyro_arw,
    "accel_vrw": _D.accel_vrw,
    "gyro_bias_rw": _D.gyro_bias_rw,
    "accel_bias_rw": _D.accel_bias_rw,
}

#: LOG-UNIFORM, two decades either side of shipped. Bounds are the range over which the parameter
#: is DEFINED and plausible, never a range chosen to exclude bad answers -- a bound that excludes
#: failure turns the search space into a second grader.
PARAM_SPACE: dict[str, dict] = {
    "process_only": {
        k: {"type": "float", "log": True, "min": v / 100.0, "max": v * 100.0, "shipped": v}
        for k, v in SHIPPED.items()
    },
}
PARAM_SPACE["with_p0"] = dict(PARAM_SPACE["process_only"])
PARAM_SPACE["with_p0"]["P0_pos"] = {
    # variance, m^2. Spans "absurdly certain" (0.01 m^2 = 10 cm sigma) to "no idea at all"
    # (1e6 m^2 = 1 km sigma), so the correct answer for a 30 m declared radius (900 m^2) sits well
    # inside the interval rather than at an edge.
    "type": "float", "log": True, "min": 1e-2, "max": 1e6, "shipped": None,
}

#: WIDE ARM (CH13-R6 item 7, Maestro-approved). `process_only`'s optimum pressed against its box in
#: THREE of four directions, so its result is a statement about the box as much as about the system.
#: This arm re-runs it with every UPPER bound a further 1000x out (shipped x 1e5 instead of x 1e2);
#: lower bounds are unchanged, because nothing pressed downward.
#:
#: WHY EVERY PARAMETER AND NOT ONLY THE THREE THAT PRESSED: constraining the widening to the ones
#: that moved last time presupposes the answer, and leaves the objection that the search was only
#: permitted to leave where it had already tried to. `gyro_bias_rw` sat at 0.44 of its log box and
#: is expected to stay interior; if it suddenly presses, that is information.
#:
#: ⚠ THE CONFOUND, STATED BEFORE THE RUN: 30 evaluations over a much larger log volume is a SPARSER
#: search, so a worse cost in this arm does NOT establish that the optimum was interior after all.
#: THE PRIMARY READOUT IS THEREFORE POSITIONAL, NOT SCORED: does the optimum land OUTSIDE the
#: original box (`log_frac_of_box` > 1.0 measured against `process_only`'s bounds)? Finding a point
#: outside the old box is positive evidence that the search wanted to leave; failing to find one in
#: a sparser search is weak evidence of anything, and the cache says so.
PARAM_SPACE["process_only_wide"] = {
    k: {"type": "float", "log": True, "min": v["min"], "max": v["shipped"] * 1e5,
        "shipped": v["shipped"]}
    for k, v in PARAM_SPACE["process_only"].items()
}

ARMS = tuple(PARAM_SPACE)


def box_position(arm: str, params) -> dict:
    """Where each parameter sits in its box, as a fraction of the LOG range.

    ⚠ THE LOG RANGE IS THE ONLY CORRECT ONE HERE AND I REPORTED A LINEAR FRACTION ONCE BY MISTAKE.
    The search is log-uniform, so `value / max` is not the position the optimizer sees: on
    `process_only`'s winner it made `gyro_arw` look interior at 0.61 when its true position was
    **0.946**, and the honest count of parameters pressed against the wall went from two to three.
    A fraction is meaningless without naming the space it is a fraction of.

    Values outside the arm's own box (which happens when comparing a WIDE arm's optimum against the
    NARROW arm's bounds) return >1.0 on purpose: that is the readout.
    """
    import math
    spec = PARAM_SPACE[arm]
    out = {}
    for k, v in params.items():
        if k not in spec:
            continue
        s = spec[k]
        lo, hi = math.log(s["min"]), math.log(s["max"])
        out[k] = (math.log(float(v)) - lo) / (hi - lo)
    return out


def n_at_wall(arm: str, params, threshold: float = 0.95) -> int:
    """How many parameters sit at or past `threshold` of their log box.

    Published beside every optimum. An optimum at the wall is a statement about the BOX, not about
    the system, and a reader cannot recover that from the parameter values alone.

    ⚠ THIS COUNT IS THRESHOLD-SENSITIVE AND MUST NOT BE QUOTED ALONE. On `process_only`'s winner it
    returns 2 at the default 0.95 (`accel_vrw` 0.9999, `accel_bias_rw` 0.9971) and 3 at 0.94,
    because `gyro_arw` sits at **0.9459** -- just under a round number. `box_position` publishes all
    four fractions for exactly this reason: the positions are the measurement and the count is a
    convenience. Any prose quoting "N parameters at the wall" states the threshold in the same
    sentence.
    """
    return sum(1 for f in box_position(arm, params).values() if f >= threshold)


class TunerError(ValueError):
    pass


def validate_params(arm: str, params) -> dict:
    if arm not in PARAM_SPACE:
        raise TunerError(f"unknown arm {arm!r}; declared: {list(PARAM_SPACE)}")
    spec = PARAM_SPACE[arm]
    missing = sorted(set(spec) - set(params))
    extra = sorted(set(params) - set(spec))
    if missing or extra:
        raise TunerError(f"arm {arm!r}: missing {missing}, unexpected {extra}")
    out = {}
    for k, s in spec.items():
        v = float(params[k])
        if not (s["min"] <= v <= s["max"]):
            raise TunerError(f"{k}={v:g} outside [{s['min']:g}, {s['max']:g}]")
        out[k] = v
    return out


def _ekf_for(cell, p: dict):
    """One filter under the tuner's parameters. `P0_pos` is overridden only in the `with_p0` arm;
    otherwise the cell's own (wrong) prior is left exactly as the baseline had it, which is what
    makes `process_only` a fair test of whether process noise can repair an initial covariance."""
    kw = {k: p[k] for k in SHIPPED if k in p}
    p0 = p.get("P0_pos", cell.told_pos_sigma_m ** 2)
    return T.LooselyCoupledEKF(P0_pos=p0,
                               P0_heading=np.radians(cell.told_head_sigma_deg) ** 2, **kw)


def _winsor_limit(cache_path: Path = None) -> float:
    """The 99th percentile of the BASELINE population's per-start ANIS, used as the winsorizing
    limit. Derived from the baseline arm alone and computed ONCE per session, so the cost's shape
    cannot drift between evaluations of the same optimization."""
    if not hasattr(_winsor_limit, "_v"):
        vals = []
        for cell in CC.CELLS:
            for seed in OBJECTIVE_SEEDS:
                s = CC.run_cell_seed(cell, seed, "baseline")
                nis = np.asarray(s["_res"].nis, float)
                vals.append(float(np.nanmean(nis)) if nis.size else np.nan)
        _winsor_limit._v = float(np.nanpercentile(vals, 99))
    return _winsor_limit._v


def evaluate(arm: str, params, *, seeds=None, winsor: float = None) -> dict:
    """Run the sweep under `params` and return the cost AND the evaluation metrics.

    THE COST IS TRUTH-FREE AND THE EVALUATION METRICS ARE NOT. `cost` uses only the innovation
    stream, which a device has. `perr_p95_at_120s_m` and `n_never_settled` use the reference
    trajectory, which it does not. They are returned together so that a caller CAN see the
    divergence between them, and the cost field is the only one an optimizer is permitted to read.
    """
    p = validate_params(arm, params)
    seeds = tuple(OBJECTIVE_SEEDS if seeds is None else seeds)
    lim = _winsor_limit() if winsor is None else float(winsor)

    anis, perr, settled = [], [], []
    for cell in CC.CELLS:
        for seed in seeds:
            t, gyr, acc, fixes, tr = CC.M._synthetic(seed, CC.DURATION_S)
            q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(cell.heading_err_deg))
            p0v = np.asarray(tr["pos"][0], float) + cell.declared_pos_radius_m * CC.M._offset_dir(seed)
            res = _ekf_for(cell, p).run(t, gyr, acc, fixes, q0=q0, p0=p0v,
                                        v0=np.asarray(tr["vel"][0], float))
            s = CC.M._score(t, res, tr["pos"], truth_quat=tr["quat"])
            # FAIL ON CALL ONE, NOT AFTER A THREE-MINUTE SWEEP (simulation-expert's
            # request, 2026-08-25). The keys below are read at the bottom of this loop;
            # without this the first missing one surfaces as a KeyError after a full
            # 72-start pass, and in an optimizer that is a wasted evaluation every time
            # somebody changes `_score`. Checked once per call rather than per start.
            if not anis:
                _need = {"perr_at_120s_m", "perr_at_60s_m", "settle_s"}
                _have = set(s) | set(CC.error_at_instants(s["_t"], s["_perr"]))
                if not _need <= _have:
                    raise TunerError(
                        f"the scored result is missing {sorted(_need - _have)}. "
                        f"`_score` plus `error_at_instants` supplied {sorted(_have)}. "
                        f"This objective MIRRORS case_core.run_cell_seed; if that "
                        f"function's output has changed, this mirror has forked from "
                        f"it and must be re-synchronised rather than patched.")
            # `_score` does not compute the reported instants; `run_cell_seed` applies
            # this update as a separate step and this mirror of it dropped the step, so
            # `perr_at_120s_m` did not exist. Applied by MAESTRO RULING 2026-08-25 as a
            # one-line instance transfer; owner of record remains simulation-expert.
            s.update(CC.error_at_instants(s["_t"], s["_perr"]))
            nis = np.asarray(res.nis, float)
            anis.append(float(np.nanmean(nis)) if nis.size else np.nan)
            perr.append(float(s["perr_at_120s_m"]))
            settled.append(bool(np.isfinite(s["settle_s"])))

    a = np.clip(np.asarray(anis, float), None, lim)
    J = float(np.nanmean(np.abs(a / NIS_DOF - 1.0)))
    return {
        "arm": arm,
        "params": p,
        "cost": float(np.log1p(J)),          # the ONLY field an optimizer may read
        "cost_raw_J": J,
        "winsor_limit": lim,
        "n_starts": len(anis),
        "n_seeds": len(seeds),
        # --- evaluation only; never in the cost ---
        "perr_p95_at_120s_m": float(np.nanpercentile(perr, 95)),
        "perr_p50_at_120s_m": float(np.nanpercentile(perr, 50)),
        "n_never_settled": int(np.sum(~np.asarray(settled, bool))),
        "n_anis_winsorized": int(np.sum(np.asarray(anis, float) > lim)),
    }


#: THE SURROGATE DISCLOSURE, AND IT ENCODES A CONDITION RATHER THAN A VERDICT.
#:
#: The published pairing of a filter-consistency cost with Bayesian optimization uses a STUDENT-T
#: PROCESS surrogate; this arm runs a plain GP. Running the simpler variant while citing that paper
#: is a same-diet hazard aimed at our own classical baseline, and it was flagged before the runs.
#:
#: WHY IT IS IMMATERIAL HERE, AND THE REASON IS DIRECTIONAL. Had the classical arm LOST, a weaker
#: instantiation losing would be no evidence at all about the published method and the substitution
#: would be fatal to the comparison. The classical arm WON -- it repaired the failure completely --
#: and a weaker instantiation winning is evidence A FORTIORI: if the simpler surrogate finds a
#: repair, "a classical auto-tuner can find this" is supported rather than undermined.
#:
#: ⚠ SO THE CAVEAT RE-ARMS ITSELF IF THE DIRECTION EVER FLIPS. That standing condition is published
#: as data, not left as a judgement for someone to inherit: a flat "not material" silently expires
#: the day a re-run shows the classical arm failing.
#:
#: The other two claims this arm supports are surrogate-INDEPENDENT and were checked individually
#: rather than waved through: the boundary pressure is a property of the OBJECTIVE (monotone in Q
#: inside the box), so any optimiser following that gradient hits the same wall; and the cross-arm
#: cost incomparability (CH13-R6) is a property of the cost function.
#:
#: NOT CLAIMED: that a Student-t surrogate would find the same optimum. Only that nothing the
#: chapter says depends on whether it would.
SURROGATE_DISCLOSURE: dict = {
    "implemented": "plain Gaussian process",
    "published_variant": "Student-t process",
    "cited_for": ("the CONCEPT -- classical auto-tuning as the baseline a loop must beat -- never "
                  "as the method implemented here"),
    "honest_difference": "tail robustness",
    "how_tails_are_handled_instead": (
        "explicitly in the COST rather than implicitly in the surrogate: each start's ANIS is "
        "winsorized at the baseline population's 99th percentile and the objective is log1p(J), "
        "because a diverged start returns ANIS ~1e5 and would otherwise own the objective"),
    "material_to_the_claims": False,
    "why_immaterial": (
        "DIRECTIONAL: this arm SUCCEEDED, and a weaker instantiation succeeding is evidence a "
        "fortiori for 'a classical auto-tuner can find this'"),
    "condition_under_which_it_becomes_material": (
        "any re-run in which the classical arm FAILS. Such a result may NOT be reported as evidence "
        "about the published method without re-running the Student-t variant."),
    "surrogate_specifics_source": (
        "book/code/ch13/13_autotune.py -- kernel, lengthscale selection, acquisition and candidate "
        "count are READ from the runner at emit time, never retyped here, so the disclosure cannot "
        "drift from the search that produced the numbers"),
}

#: The cache `13_autotune` must carry. Declared here so the emitter and this objective cannot
#: disagree about what was measured, and so a reader can see the key list without running anything.
CACHE_KEYS = {
    "per_evaluation": ["eval_arm", "eval_index", "eval_cost", "eval_cost_raw_J",
                       "eval_perr_p95_at_120s_m", "eval_perr_p50_at_120s_m",
                       "eval_n_never_settled", "eval_n_anis_winsorized", "eval_params_json"],
    "per_arm": ["headline__{arm}__best_cost", "headline__{arm}__best_params_json",
                "headline__{arm}__best_box_position_json", "headline__{arm}__n_params_at_wall",
                "headline__{arm}__optimum_left_the_narrow_box",
                "headline__{arm}__n_evals", "headline__{arm}__baseline_cost",
                "headline__{arm}__cost_improvement",
                "headline__{arm}__best_perr_p95_at_120s_m",
                "headline__{arm}__best_n_never_settled",
                "headline__{arm}__holdout_n_never_settled",
                "headline__{arm}__holdout_gate_verdict"],
    "cross_arm": ["headline__cost_minimized_while_error_grew",
                  "headline__n_arms", "headline__winsor_limit",
                  "headline__objective_seeds", "headline__holdout_seeds"],
    "required_by_R10": ["span", "definitions", "how_to_read", "data_source", "seed", "git_commit"],
    "disclosure": ["surrogate_disclosure_json", "surrogate_kernel", "surrogate_acquisition",
                   "surrogate_n_acq_candidates", "surrogate_seed"],
}


def baseline_evaluation(arm: str = "process_only") -> dict:
    """The shipped parameters, scored by the same objective. Every improvement is read against this.

    A tuner's cost curve without its starting point is unreadable: an optimizer always improves on
    its own first sample, and that is not the same as improving on the system.
    """
    p = dict(SHIPPED)
    if arm == "with_p0":
        # the shipped arm's P0 is the CELL's, which varies; represent it by leaving the override
        # out is not possible here, so the baseline for this arm is scored per cell in `evaluate`
        # via `params` lacking P0_pos. Use the process-only baseline and say so.
        raise TunerError(
            "the `with_p0` arm has no single shipped P0: it is a property of each cell's prior. "
            "Use baseline_evaluation('process_only'), which is the same filter, and say in the "
            "cache that both arms share one baseline.")
    return evaluate(arm, p)


if __name__ == "__main__":                                        # pragma: no cover
    print(json.dumps({"arms": list(ARMS),
                      "objective_seeds": list(OBJECTIVE_SEEDS),
                      "holdout_seeds": list(HOLDOUT_SEEDS),
                      "space": {a: {k: {kk: vv for kk, vv in s.items()}
                                    for k, s in PARAM_SPACE[a].items()} for a in ARMS},
                      "cache_keys": CACHE_KEYS}, indent=2, default=str))
