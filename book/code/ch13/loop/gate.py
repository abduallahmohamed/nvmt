#!/usr/bin/env python3
"""Ch13 loop, STAGE 5 -- THE ESTIMATOR HALF OF THE RELEASE GATE.

MAESTRO RULING CH13-R2 (R11): simulation-expert owns this file; it is `scoring_only` in
`surface.EVALUATION_SURFACE`. The transcript half is `gate_judge.py` (coder-expert), separate on
purpose: the two are graded by different machinery and must be able to disagree.

WHAT IT DOES. Reads the thresholds, segments and rollback criteria from
`book/code/ch13/graders/gate_spec_v1.yaml` -- a FROZEN file, never a literal in this module -- and
applies them to two `validate.ArmResult`s. It decides nothing on its own; every number it compares
against was fixed before any candidate existed (R7).

THE GATE IS READ PER SEGMENT, which is `sec:pa-release-gate`'s requirement and not a stylistic
choice: an aggregate that holds can hide a segment that collapsed, and on this sweep the effect is
extreme. 31 of 36 cells are healthy under every arm and dominate any pooled statistic, so a cure
that lives entirely in the tail of the other five is invisible in a median. The gate would pass a
candidate that changed nothing if it were read in aggregate, and it would do so quietly.

WHAT THE GATE DELIBERATELY CANNOT DO. It cannot decide to release (H4 is never automated), it
cannot widen a threshold, and it cannot choose a segment after seeing the numbers -- the segment
list is in the frozen spec. If a candidate fails on a segment nobody thought to name, that is a
finding about the segment list, and the fix is a `_v2` spec and a new cycle.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
CH13 = HERE.parent
CODE = CH13.parent
CASE = CODE / "ch12" / "case"

for _p in (str(CODE), str(CASE), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import case_core as CC                                            # noqa: E402

SPEC_PATH = CH13 / "graders" / "gate_spec_v1.yaml"


class GateSpecError(RuntimeError):
    """The spec is absent, or names something this module cannot evaluate."""


def load_spec(path: Path = SPEC_PATH) -> dict:
    """Load the frozen spec. NO DEFAULTS: an absent spec raises rather than falling back.

    A default threshold is how an unfrozen gate comes to look like a frozen one.
    """
    if not Path(path).exists():
        raise GateSpecError(
            f"{path} is absent. The estimator gate has no built-in thresholds on purpose: every "
            f"number it applies is frozen in that file before any candidate exists (CH13-R2 R7).")
    return yaml.safe_load(Path(path).read_text())


# ==========================================================================
# Segments
# ==========================================================================
def segment_masks(baseline, *, cells: Sequence = None) -> dict:
    """The named segments, as boolean masks over starts.

    MEMBERSHIP IS COMPUTED FROM THE CELL DEFINITIONS AND FROM THE BASELINE'S OUTCOME, never from a
    candidate's. Selecting `failing_cells` by the arm under test would handicap that arm on its own
    selection by construction (playbook selection-by-one-arm rule); selecting it by the baseline,
    which is not a candidate, does not.
    """
    cells = list(CC.CELLS if cells is None else cells)
    ci = baseline.run_cell_index
    grid = np.array([c.grid for c in cells])
    # a cell is FAILING when at least one of its seeds never settled UNDER THE BASELINE
    failing_cells = {k for k in range(len(cells))
                     if np.any(~baseline.run_settled[ci == k])}
    out = {
        "all": np.ones(len(ci), bool),
        "grid_A": grid[ci] == "A",
        "grid_B": grid[ci] == "B",
        "grid_C": grid[ci] == "C",
        "failing_cells": np.isin(ci, sorted(failing_cells)),
    }
    out["healthy_cells"] = ~out["failing_cells"]
    return out


def distinct_starts(baseline, mask: np.ndarray, *, cells: Sequence = None) -> int:
    """How many of the masked starts are DISTINCT runs.

    A PUBLISHED COUNT CARRIES NO STATEMENT ABOUT ITS OWN RESOLUTION AND THE CONSUMER CANNOT SUPPLY
    ONE. Two of the five failing cells are Ch10's duplicate-by-construction pair -- at a 180 deg
    heading error the matched heading prior IS the widest one -- so 40 masked starts contain 32
    distinct runs, and "40 of 40 recovered" is true while overstating its resolution. Duplication
    is detected from the RESULTS (bit-identical columns), not from a label, so the count is a
    measurement rather than a claim about two names.
    """
    cells = list(CC.CELLS if cells is None else cells)
    ci = baseline.run_cell_index[mask]
    sd = baseline.run_seed[mask]
    p60 = baseline.run_perr[60.0][mask]
    p120 = baseline.run_perr[120.0][mask]
    seen = set()
    for s, a, b in zip(sd, p60, p120):
        seen.add((int(s), float(a), float(b)))
    return len(seen)


# ==========================================================================
# The statistics the spec names
# ==========================================================================
def _p(x, q):
    x = np.asarray(x, float)
    return float(np.nanpercentile(x, q)) if x.size else float("nan")


def statistics(baseline, candidate, mask: np.ndarray) -> dict:
    """Every statistic `gate_spec_v1.yaml` can name, over one segment."""
    d120 = candidate.run_perr[120.0][mask] - baseline.run_perr[120.0][mask]
    d60 = candidate.run_perr[60.0][mask] - baseline.run_perr[60.0][mask]
    b95 = _p(baseline.run_perr[120.0][mask], 95)
    c95 = _p(candidate.run_perr[120.0][mask], 95)
    return {
        "n_starts": int(mask.sum()),
        "n_starts_never_settled": int(np.sum(~candidate.run_settled[mask])),
        "n_starts_never_settled_baseline": int(np.sum(~baseline.run_settled[mask])),
        "max_start_delta_perr_at_120s_m": float(np.nanmax(d120)) if d120.size else float("nan"),
        "max_start_delta_perr_at_60s_m": float(np.nanmax(d60)) if d60.size else float("nan"),
        "n_starts_worse_at_120s": int(np.sum(d120 > 0)),
        "n_starts_worse_at_60s": int(np.sum(d60 > 0)),
        "delta_p50_perr_at_120s_m": (_p(candidate.run_perr[120.0][mask], 50)
                                     - _p(baseline.run_perr[120.0][mask], 50)),
        "p95_perr_at_120s_m_baseline": b95,
        "p95_perr_at_120s_m_candidate": c95,
        "ratio_p95_perr_at_120s_baseline_over_candidate": (b95 / c95) if c95 > 0 else float("inf"),
        # OBSERVATIONS (never gated). O1 exists so that a candidate silently degrading heading
        # while passing every position gate is visible.
        "head_err_deg_final_median_baseline": _p(baseline.run_head_err_final_deg[mask], 50),
        "head_err_deg_final_median_candidate": _p(candidate.run_head_err_final_deg[mask], 50),
        "frac_rejected_transient_median_candidate": _p(candidate.frac_rejected_transient[mask], 50),
        "nees_cover_frac_median_candidate": _p(candidate.nees_cover_frac[mask], 50),
    }


@dataclass
class GateResult:
    gate_id: str
    segment: str
    statistic: str
    value: float
    rule: str
    threshold: float
    passed: bool
    is_declared_design_position: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _apply_rule(value: float, rule: str, threshold: float) -> bool:
    if not np.isfinite(value):
        # AN UNDEFINED STATISTIC DOES NOT PASS. A segment whose statistic could not be computed is
        # a segment the gate did not read, and treating that as a pass is how an empty comparison
        # becomes a green light.
        return False
    op = rule.split()[0]
    if op == "<=":
        return value <= threshold
    if op == ">=":
        return value >= threshold
    if op == "==":
        return value == threshold
    raise GateSpecError(f"unsupported rule {rule!r}")


def evaluate(baseline, candidate, *, spec: dict = None, cells: Sequence = None) -> dict:
    """Apply the frozen spec. Returns the full per-segment record and one overall verdict."""
    spec = load_spec() if spec is None else spec
    tol = float(spec["tolerance"]["regression_m"])
    masks = segment_masks(baseline, cells=cells)
    seg_names = [s["name"] for s in spec["segments"]]
    unknown = sorted(set(seg_names) - set(masks))
    if unknown:
        raise GateSpecError(f"the spec names segments this module cannot build: {unknown}")

    per_segment, results, not_evaluated = {}, [], []
    for name in seg_names:
        m = masks[name]
        st = statistics(baseline, candidate, m)
        st["n_distinct_starts"] = distinct_starts(baseline, m, cells=cells)
        per_segment[name] = st
        if st["n_starts"] == 0:
            # AN EMPTY SEGMENT IS UNMEASURED, NOT FAILED -- the same "undefined is not false" rule
            # `detect.Gate.evaluate` applies to an absent field, and it is here because the defect
            # found in one path is a hypothesis about every path that shares its shape. Every
            # statistic over no starts is NaN, and NaN does not pass, so without this a segment
            # nobody populated would read as a candidate's failure. On the full 36-cell sweep no
            # segment is ever empty; on a subset run several are, and a subset run must not be able
            # to manufacture a FAIL.
            not_evaluated.append(name)
            continue
        for g in spec["gates"]:
            applies = g.get("applies_to_segments")
            if applies is not None and name not in applies:
                continue
            stat = g["statistic"]
            if stat not in st:
                raise GateSpecError(
                    f"gate {g['id']} names statistic {stat!r}, which this module does not compute")
            thr = tol if g["rule"].endswith("tolerance.regression_m") else float(
                g["rule"].split()[-1])
            results.append(GateResult(
                gate_id=g["id"], segment=name, statistic=stat, value=float(st[stat]),
                rule=g["rule"], threshold=thr,
                passed=_apply_rule(float(st[stat]), g["rule"], thr),
                is_declared_design_position=bool(g.get("declared_design_position", False)),
            ))

    failed = [r for r in results if not r.passed]
    rollback = _rollback(baseline, candidate, masks, spec, per_segment)
    if failed:
        verdict = "FAIL"
    elif not_evaluated:
        # NOT A PASS. Every gate that ran passed, and some named segment had no starts, so the
        # spec was not fully applied. Calling that PASS would let a truncated run certify a
        # candidate.
        verdict = "INCOMPLETE"
    else:
        verdict = "PASS"
    return {
        "spec_version": spec["spec_version"],
        "spec_path": str(SPEC_PATH),
        "tolerance_m": tol,
        "verdict": verdict,
        "segments_not_evaluated": not_evaluated,
        "n_gates_evaluated": len(results),
        "n_gates_failed": len(failed),
        "failed": [r.to_dict() for r in failed],
        "gates": [r.to_dict() for r in results],
        "per_segment": per_segment,
        "rollback": rollback,
        "how_to_read": (
            "Read PER SEGMENT. 31 of 36 cells are healthy under every arm and dominate any pooled "
            "statistic, so `all` cannot see a cure that lives in the tail of the other five: "
            "G4_tail_moves is scored on `failing_cells` for that reason and G5_median_holds is "
            "used only to prove the cure cost nothing, never to demonstrate it. `n_distinct_starts` "
            "is published beside every `n_starts` because two of the five failing cells are "
            "duplicates by construction, so 40 starts contain 32 distinct runs. Every threshold "
            "here comes from the frozen spec; none is a literal in gate.py."),
    }


def _rollback(baseline, candidate, masks, spec, per_segment) -> dict:
    """The rollback criteria, evaluated on the SAME segments as the gate.

    A criterion evaluated on the aggregate while the gate is read per segment is not a rollback
    criterion; it is a way of not noticing.
    """
    tol = float(spec["tolerance"]["regression_m"])
    triggers = []
    for name, st in per_segment.items():
        if st["n_starts"] == 0:
            continue
        if st["n_starts_never_settled"] > st["n_starts_never_settled_baseline"]:
            triggers.append(f"{name}: never-settling starts rose "
                            f"{st['n_starts_never_settled_baseline']} -> "
                            f"{st['n_starts_never_settled']}")
        for inst in (60, 120):
            v = st[f"max_start_delta_perr_at_{inst}s_m"]
            if np.isfinite(v) and v > 10 * tol:
                triggers.append(f"{name}: a start regressed {v:.4f} m at {inst} s, "
                                f"past the {10 * tol:.4f} m rollback bound")
        if np.isfinite(st["delta_p50_perr_at_120s_m"]) and st["delta_p50_perr_at_120s_m"] > tol:
            triggers.append(f"{name}: segment P50 at 120 s rose "
                            f"{st['delta_p50_perr_at_120s_m']:.4f} m")
    return {"would_roll_back": bool(triggers), "triggers": triggers,
            "bound_m": 10 * tol,
            "note": "criteria are the frozen spec's, evaluated on the gate's own segments"}
