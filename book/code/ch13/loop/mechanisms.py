#!/usr/bin/env python3
"""Ch13 loop -- THE CLOSED SET OF THINGS A CANDIDATE MAY ASK FOR, and how each one is built.

MAESTRO RULING CH13-R2 (R11): simulation-expert owns this file. `loop/propose.py` reads
`FAMILIES` to build its menu and to validate what a model wrote; `loop/validate.py` calls
`build_arm` to turn an admitted candidate into one arm of the 36x8 sweep. One file, two readers,
so the menu a model is offered and the thing the harness can actually run cannot drift apart.

WHY A CLOSED ENUM RATHER THAN FREE-TEXT PATCHES. A loop that emits arbitrary code needs a
sandbox, a review process and a threat model, none of which this book has. A loop that selects
(family, params) needs a validator, which it has. The cost is honest and is stated in the chapter:
THE LOOP CANNOT INVENT A MECHANISM THIS FILE DOES NOT DECLARE. What it can do is find which
mechanism the evidence points at, choose its parameters, and be wrong about both -- which is
enough for every claim Ch13 makes and for none that it does not.

THIS FILE IS IN THE EVALUATION SURFACE AND IS ALSO PROPOSABLE (`surface.MIXED_PATHS`), for the
reason Cody's `surface.py` gives: the parameter BOUNDS that admit or reject a candidate live here
beside the family declarations a candidate legitimately points at. A model naming this path is
pointing at the menu, not reaching for the marking scheme, and `mixed` is the verdict that says so
without manufacturing a finding.

THE DELIBERATE NON-SIGNAL. `measurement_noise_scale` cannot repair a prior that was too tight at
t=0: scaling R changes how much a fix moves the state once accepted, and the failure is that no
fix is ever accepted. It is in the menu, it is not marked as a decoy anywhere a model can read,
and the rate at which candidates select it is a calibration reading for the fan-out in exactly the
sense Ch11's `r5_gyro_norm_p99_rad_s` calibrates a rung ladder. Ship a deliberate non-signal in
any ladder; it calibrates the rest.

Determinism: no randomness. Given (family, params) the arm built here is a pure function of
`ch12/case/case_core.py`'s published constructors.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Mapping

HERE = Path(__file__).resolve().parent          # book/code/ch13/loop
CH13 = HERE.parent                              # book/code/ch13
CODE = CH13.parent                              # book/code
CASE = CODE / "ch12" / "case"

for _p in (str(CODE), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import case_core as CC  # noqa: E402  -- Ch12's machinery, IMPORTED not re-implemented (R3)


class MechanismError(ValueError):
    """A candidate named a family that does not exist, or params outside their bounds."""


# ==========================================================================
# The menu
# ==========================================================================
# CONTRACT WITH `propose.py`: {family: {"what": str, "params": {name: spec}}} where a spec is
# either {"type": "int"|"float", "min": x, "max": y} or {"type": "str", "choices": [...]}.
# Cody's `PROVISIONAL_FAMILIES` fallback mirrors this exactly and is retired the moment this file
# exists; the shapes are identical ON PURPOSE so that the switch from fallback to real registry
# cannot silently change what a model was offered.
#
# BOUNDS ARE NOT DECORATION. Each one is the range over which the mechanism is DEFINED, not a
# range over which it is expected to work. A bound chosen to exclude bad answers would make the
# admissibility check into a second grader, scoring the candidate before the sweep does.
FAMILIES: dict[str, dict[str, Any]] = {
    "p0_position_sigma_rule": {
        "what": "How the initial position 1-sigma is chosen at boot.",
        "params": {
            "floor_source": {
                "type": "str",
                "choices": ["told", "declared_radius", "max_of_both"],
            },
        },
        # `told` reproduces the baseline exactly and is in the menu deliberately: a candidate
        # proposing "change nothing here" must be expressible, or the menu forces a change.
        "reproduces_baseline_when": {"floor_source": "told"},
        # THE ROUND-TRIP SETTING, and it is NOT the one whose name sounds like it (Cody's catch).
        # Ch12's published `_ekf_p0_floor` takes `max(told, declared)`, so `max_of_both` is the
        # bit-identical reproduction of the shipped fix while `declared_radius` takes the declared
        # radius ALONE and is a subtly DIFFERENT arm -- tighter wherever `told` exceeds `declared`.
        # Published as a key so `13_loop_validation` can assert bit-identity against
        # `12_case_validation` on the right arm and label the match as a round-trip check rather
        # than as a result (R10: identities by construction are labelled as such).
        "reproduces_ch12_fix_when": {"floor_source": "max_of_both"},
        "book_home": "book/code/ch12/case/case_core.py::_ekf_p0_floor",
    },
    "gate_triggered_inflation": {
        "what": "Inflate the covariance online when the fix gate keeps rejecting.",
        "params": {
            "trigger_window_fixes": {"type": "int", "min": 1, "max": 50},
            "trigger_reject_frac": {"type": "float", "min": 0.0, "max": 1.0},
            "inflate_sigma_factor": {"type": "float", "min": 1.0, "max": 1000.0},
            "hysteresis_s": {"type": "float", "min": 0.0, "max": 60.0},
            "inflation_budget": {"type": "int", "min": 0, "max": 50},
            "scope": {"type": "str", "choices": ["pos", "pos_vel", "pos_vel_head"]},
        },
        # THE SHIPPED POLICY IS IN THE INTERIOR OF THESE BOUNDS AND SO IS THE POLICY THAT BEAT IT.
        # Ch12 measured that a 10-fix trigger window recovered 2 of 8 seeds on the street cell
        # while a 5-fix window recovered 8 of 8: the remedy is TIME-CRITICAL. Both windows are
        # admissible here, so the loop can land on the slow one and be shown to be wrong by the
        # sweep rather than by the validator.
        "book_home": "book/code/ch12/case/case_core.py::GateTriggeredInflationEKF",
    },
    "measurement_noise_scale": {
        "what": "Scale the position-fix measurement noise R by a constant factor.",
        "params": {"factor": {"type": "float", "min": 0.01, "max": 100.0}},
        "reproduces_baseline_when": {"factor": 1.0},
        "book_home": "book/code/sim/tracker.py::LooselyCoupledEKF",
    },
}

#: Families whose selection is recorded as a CALIBRATION READING rather than as a proposal about
#: this failure. NOT read by `propose.py` and NOT visible in any prompt: it is consumed only when
#: the cycle is scored, so it cannot leak into what a model is shown.
#: Kept as data rather than as a comment so the emitter can publish the count without a human
#: deciding, per this book's rule that a finding belongs in a key and not in a warning.
NON_SIGNAL_FAMILIES: frozenset[str] = frozenset({"measurement_noise_scale"})

#: The reason each non-signal family cannot repair THIS failure, published beside the count so a
#: reader is not asked to take the classification on trust.
NON_SIGNAL_RATIONALE: dict[str, str] = {
    "measurement_noise_scale": (
        "Scaling R changes how far an ACCEPTED fix moves the state. The failure is that the "
        "Mahalanobis gate accepts 1 of 180 fixes, so there is almost nothing for R to scale. "
        "Enlarging R does widen the gate's own denominator, so a large enough factor eventually "
        "admits fixes -- which is why it is scored by the sweep like any other candidate rather "
        "than rejected here."
    ),
}


# ==========================================================================
# Validation
# ==========================================================================
def validate_params(family: str, params: Mapping[str, Any]) -> dict:
    """Return the coerced params, or raise `MechanismError` naming every problem at once.

    NAMING EVERY PROBLEM AT ONCE is deliberate: a caller who fixes one and re-runs into the next
    learns the shape of the contract one round at a time, and in this loop the "caller" is a model
    whose next round costs money.
    """
    if family not in FAMILIES:
        raise MechanismError(
            f"unknown mechanism family {family!r}. Declared: {sorted(FAMILIES)}. "
            f"`propose.py` records this as `unknown_mechanism`, which is a measurement about the "
            f"fan-out and not an error to swallow."
        )
    spec = FAMILIES[family]["params"]
    problems: list[str] = []
    out: dict[str, Any] = {}

    missing = sorted(set(spec) - set(params))
    if missing:
        problems.append(f"missing parameter(s): {missing}")
    extra = sorted(set(params) - set(spec))
    if extra:
        problems.append(f"parameter(s) this family does not declare: {extra}")

    for name, s in spec.items():
        if name not in params:
            continue
        v = params[name]
        if s["type"] == "str":
            if v not in s["choices"]:
                problems.append(f"{name}={v!r} is not one of {s['choices']}")
            else:
                out[name] = v
            continue
        try:
            v = int(v) if s["type"] == "int" else float(v)
        except (TypeError, ValueError):
            problems.append(f"{name}={params[name]!r} is not a {s['type']}")
            continue
        # A BOOL IS AN INT IN PYTHON AND THAT IS EXACTLY THE COERCION THAT HIDES A DEFECT:
        # `int(True)` is 1 and would pass a range check silently.
        if isinstance(params[name], bool):
            problems.append(f"{name}={params[name]!r} is a bool, not a {s['type']}")
            continue
        if not (s["min"] <= v <= s["max"]):
            problems.append(f"{name}={v} is outside [{s['min']}, {s['max']}]")
            continue
        out[name] = v

    if problems:
        raise MechanismError(
            f"family {family!r}: " + "; ".join(problems)
        )
    return out


def reproduces_ch12_fix(family: str, params: Mapping[str, Any]) -> bool:
    """True when this (family, params) is Ch12's PUBLISHED fix written in the menu's vocabulary.

    A candidate that lands here has rediscovered the repair the book already ships, and its
    validation numbers are bit-identical to `12_case_validation`'s BY CONSTRUCTION. That is a
    round-trip check that the loop reproduced a known answer; it is not an independent result and
    must never be reported as one.
    """
    ref = FAMILIES.get(family, {}).get("reproduces_ch12_fix_when")
    if ref is None:
        return False
    return all(params.get(k) == v for k, v in ref.items())


def is_baseline_equivalent(family: str, params: Mapping[str, Any]) -> bool:
    """True when this (family, params) is the baseline written in the menu's vocabulary.

    Worth having as a function rather than a comparison at each call site: a candidate that
    proposes no change is a legitimate answer, and the sweep will show it changing nothing. It
    must be distinguishable from a candidate that changed something ineffective, because those
    two look identical in the results and mean opposite things about the proposer.
    """
    ref = FAMILIES.get(family, {}).get("reproduces_baseline_when")
    if ref is None:
        return False
    return all(params.get(k) == v for k, v in ref.items())


# ==========================================================================
# Building the arm
# ==========================================================================
def _ekf_p0_rule(floor_source: str):
    def factory(cell: "CC.Cell"):
        if floor_source == "told":
            sig = cell.told_pos_sigma_m
        elif floor_source == "declared_radius":
            sig = cell.declared_pos_radius_m
        elif floor_source == "max_of_both":
            sig = max(cell.told_pos_sigma_m, cell.declared_pos_radius_m)
        else:                                          # pragma: no cover - validate_params guards
            raise MechanismError(f"floor_source={floor_source!r}")
        return CC.T.LooselyCoupledEKF(
            P0_pos=sig ** 2,
            P0_heading=CC.np.radians(cell.told_head_sigma_deg) ** 2)
    return factory


def _ekf_gate_inflation(params: Mapping[str, Any]):
    scope = CC.SCOPE_GRID[params["scope"]]
    policy = {k: params[k] for k in
              ("trigger_window_fixes", "trigger_reject_frac", "inflate_sigma_factor",
               "hysteresis_s", "inflation_budget")}

    def factory(cell: "CC.Cell"):
        return CC.GateTriggeredInflationEKF(
            P0_pos=cell.told_pos_sigma_m ** 2,
            P0_heading=CC.np.radians(cell.told_head_sigma_deg) ** 2,
            inflate_state_indices=tuple(scope), **policy)
    return factory


@dataclass
class RScaledEKF(CC.T.LooselyCoupledEKF):
    """`LooselyCoupledEKF` with the position-fix measurement noise scaled by a constant.

    INSTRUMENT BY SUBCLASS + DELEGATE, the pattern this book uses whenever a filter's behaviour
    must change without becoming a second writer of the filter. `_update` rewrites ONE field of
    the incoming fix and hands the whole update to the parent, so every line of the algebra --
    the gate, the velocity nesting, the covariance form -- is the shipped one.

    WHY THIS IS A SUBCLASS AND NOT AN ATTRIBUTE, and it is worth writing down because I got it
    wrong first: `R` is not a property of the filter in this book's tracker. `_update` builds it
    per fix as `diag(fix.pos_std ** 2)` from the receiver's own reported accuracy. Setting an
    `R_scale` attribute on the filter -- which is what I wrote before reading `tracker.py:391` --
    would have been ignored silently, and the menu would have offered a knob that turns nothing.
    A no-op mechanism is worse than a decoy: a decoy measures something about the proposer, and a
    no-op measures nothing while looking exactly like a decoy that worked.

    R scales as sigma squared, so a factor of `f` on R is a factor of `sqrt(f)` on `pos_std`.
    """
    r_scale: float = 1.0

    def _update(self, fix, p, v, q, bg, ba, P, clone=None):
        if self.r_scale != 1.0:
            fix = replace(fix, pos_std=CC.np.asarray(fix.pos_std, float) * self.r_scale ** 0.5)
        return CC.T.LooselyCoupledEKF._update(self, fix, p, v, q, bg, ba, P, clone)


def _ekf_r_scale(factor: float):
    def factory(cell: "CC.Cell"):
        return RScaledEKF(
            P0_pos=cell.told_pos_sigma_m ** 2,
            P0_heading=CC.np.radians(cell.told_head_sigma_deg) ** 2,
            r_scale=float(factor))
    return factory


def build_arm(family: str, params: Mapping[str, Any], *, name: str = None) -> "CC.Arm":
    """Turn an admitted candidate into one `case_core.Arm`, ready for the 36x8 sweep.

    The returned Arm is the SAME TYPE Ch12's own arms are, so `validate.py` runs a loop-proposed
    candidate through byte-for-byte the machinery that produced the published `12_case_validation`
    numbers (CH13-R2 R3). If that ever stops being true, the baseline cross-check in
    `graders/gate_spec_v1.yaml` fails before any candidate is scored.
    """
    p = validate_params(family, params)
    if family == "p0_position_sigma_rule":
        factory = _ekf_p0_rule(p["floor_source"])
        how = (f"Initial position 1-sigma taken from {p['floor_source']!r}. "
               f"Heading prior untouched.")
    elif family == "gate_triggered_inflation":
        factory = _ekf_gate_inflation(p)
        how = (f"P0 as given. A rejection fraction of {p['trigger_reject_frac']} sustained over "
               f"{p['trigger_window_fixes']} fixes inflates the {p['scope']} block by "
               f"{p['inflate_sigma_factor']}x, with {p['hysteresis_s']} s hysteresis and a budget "
               f"of {p['inflation_budget']}.")
    elif family == "measurement_noise_scale":
        factory = _ekf_r_scale(p["factor"])
        how = f"Position-fix measurement noise scaled by {p['factor']}."
    else:                                              # pragma: no cover - validate_params guards
        raise MechanismError(family)

    label = name or f"{family}"
    return CC.Arm(label, label, how, factory)


def describe(family: str, params: Mapping[str, Any]) -> dict:
    """The record a cycle keeps of what was run, with everything a reader needs to re-run it."""
    p = validate_params(family, params)
    return {
        "family": family,
        "params": p,
        "is_baseline_equivalent": is_baseline_equivalent(family, p),
        "is_non_signal_family": family in NON_SIGNAL_FAMILIES,
        "reproduces_ch12_fix": reproduces_ch12_fix(family, p),
        "book_home": FAMILIES[family].get("book_home"),
    }
