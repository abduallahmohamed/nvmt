#!/usr/bin/env python3
"""Ch13 loop, STAGE 4 -- VALIDATE: run an admitted candidate on the sweep that exposed the failure.

MAESTRO RULING CH13-R2 (R3): the validation machinery is `book/code/ch12/case/case_core.py`,
IMPORTED, never re-implemented. A loop-proposed candidate is registered as one more arm and runs
through byte-for-byte the code that produced the published `12_case_validation` numbers. R11:
simulation-expert owns this file; it is `scoring_only` in `surface.EVALUATION_SURFACE`.

THIS IS THE STAGE THAT MUST NOT BE NEGOTIABLE. Everything else in the loop can be argued with: a
detector's threshold is a choice, a proposal is an opinion, a judge is a model. This stage runs a
deterministic script over ground truth the proposer never saw, and its output is the score of
record. It is the single structural defence against a loop that argues well and changes nothing.

WHAT ONE VALIDATION COSTS, measured 2026-08-25 and not estimated: 1.96 s per start, so one
candidate arm over the full 36 cells x 8 seeds is 9.4 minutes. The baseline is re-run rather than
read from the cache (see `run_arm`), so a first candidate in a session costs 18.8 minutes and each
one after it costs 9.4.

THE ENTRY TICKET. Before any candidate is scored, `check_baseline` re-runs the baseline arm and
asserts it reproduces `book/figures/data/12_case_validation.npz` bit-for-bit. Reproducing the
published number is what earns the right to dispute anything else in it; a gate whose baseline has
drifted is measuring two changes and attributing both to the candidate.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
CH13 = HERE.parent
CODE = CH13.parent
CASE = CODE / "ch12" / "case"

for _p in (str(CODE), str(CASE), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import case_core as CC                                            # noqa: E402
import mechanisms as MECH                                         # noqa: E402
from sim.cache import DATA_DIR                                    # noqa: E402

#: The committed baseline cache, resolved through `sim.cache.DATA_DIR` so that `NVMT_DATA_DIR`
#: redirects this module with everything else. A second hard-coded copy of the data path is how a
#: sandboxed run silently reads (or writes) the committed origin while believing it is redirected.
CACHE = DATA_DIR / "12_case_validation.npz"

#: The instants the gate spec reports at. Imported from Ch12 rather than retyped, so a change
#: there cannot leave this file quietly reporting at different instants.
REPORT_INSTANTS_S = tuple(CC.REPORT_INSTANTS_S)


class BaselineDrift(RuntimeError):
    """The re-run baseline no longer reproduces the committed cache."""


@dataclass
class ArmResult:
    """One arm over the whole sweep, in the shape the estimator gate reads."""
    name: str
    n_cells: int
    n_seeds: int
    run_cell_index: np.ndarray            # (n_starts,)
    run_seed: np.ndarray                  # (n_starts,)
    run_settled: np.ndarray               # (n_starts,) bool
    run_perr: dict                        # {instant_s: (n_starts,)}
    run_head_err_final_deg: np.ndarray    # (n_starts,)
    frac_rejected_transient: np.ndarray   # (n_starts,)
    #: Per START: the fraction of TRANSIENT samples (t <= Ch10's TRANSIENT_S) whose 6-dof pos+vel
    #: NEES lies inside the SINGLE-SAMPLE chi-square 95 % interval. This is Ch12's published
    #: `nees_cover_frac` definition, computed per start instead of pooled, and it reuses that name
    #: rather than coining a second vocabulary for one quantity. It is TRUTH-FED and is recorded as
    #: an observation only -- `graders/gate_spec_v1.yaml` gates nothing on it, because it is blind
    #: to the heading prior by construction and self-silencing on the position one.
    nees_cover_frac: np.ndarray            # (n_starts,)
    mechanism: Optional[dict] = None      # `mechanisms.describe`, or None for a book arm

    @property
    def n_starts(self) -> int:
        return len(self.run_cell_index)


def run_arm(arm_name: str, *, factory_arm: "CC.Arm" = None,
            cells: Sequence = None, seeds: Sequence[int] = None,
            mechanism: Mapping[str, Any] = None,
            progress: bool = False) -> ArmResult:
    """Run one arm over the sweep. `factory_arm` registers a loop-proposed candidate.

    Both arms use the same generator, estimator, scorer, initialization and stated
    seeds. Optional per-start reuse requires an exact scientific-input/source key;
    it cannot reuse an aggregate baseline merely because its label matches. These
    scores make no same-execution or runtime-speed comparison claim.
    """
    cells = list(CC.CELLS if cells is None else cells)
    seeds = list(CC.SEEDS if seeds is None else seeds)

    if factory_arm is not None:
        # Registered under its own name. `case_core.ARMS` is a module-level dict, so this is a
        # mutation of shared state: the name is the candidate's, never one of Ch12's three, and
        # `assert_book_arms_intact` below is what proves nothing of Ch12's was overwritten.
        if arm_name in ("baseline", "fix_p0_floor", "fix_adaptive"):
            raise ValueError(
                f"refusing to register a candidate under Ch12's arm name {arm_name!r}: the "
                f"published arms are the comparison, and overwriting one would silently redefine "
                f"the baseline this stage checks itself against.")
        CC.ARMS[arm_name] = factory_arm

    lo1, hi1 = CC.nees_bounds(1)
    ci, sd, settled, head, rej, nees = [], [], [], [], [], []
    perr = {inst: [] for inst in REPORT_INSTANTS_S}
    for k, cell in enumerate(cells):
        for seed in seeds:
            s = CC.run_scored_cell_seed(cell, seed, arm_name)
            ci.append(k); sd.append(int(seed))
            settled.append(bool(np.isfinite(s["settle_s"])))
            head.append(float(s["head_err_deg_final"]))
            rej.append(float(s["frac_rejected_transient"]))
            n6 = np.asarray(s["_nees6"], float)
            keep = np.asarray(s["_t"], float)[:len(n6)] <= CC.M.TRANSIENT_S
            samp = n6[keep]
            nees.append(float(((samp >= lo1) & (samp <= hi1)).mean()) if samp.size else np.nan)
            for inst in REPORT_INSTANTS_S:
                perr[inst].append(float(s[f"perr_at_{int(inst)}s_m"]))
        if progress:
            print(f"  {arm_name}: {k + 1}/{len(cells)} cells", flush=True)

    return ArmResult(
        name=arm_name, n_cells=len(cells), n_seeds=len(seeds),
        run_cell_index=np.asarray(ci, int), run_seed=np.asarray(sd, int),
        run_settled=np.asarray(settled, bool),
        run_perr={k: np.asarray(v, float) for k, v in perr.items()},
        run_head_err_final_deg=np.asarray(head, float),
        frac_rejected_transient=np.asarray(rej, float),
        nees_cover_frac=np.asarray(nees, float),
        mechanism=dict(mechanism) if mechanism else None,
    )


def assert_book_arms_intact() -> None:
    """Ch12's three arms are still the objects Ch12 defined.

    Registering candidates mutates `case_core.ARMS`. This is the guard that a candidate did not
    land on top of one of the published arms -- which would not raise anywhere, would produce a
    complete set of numbers, and would compare the candidate against itself.
    """
    for name in ("baseline", "fix_p0_floor", "fix_adaptive"):
        arm = CC.ARMS.get(name)
        if arm is None or arm.name != name:
            raise BaselineDrift(
                f"Ch12 arm {name!r} is missing or has been replaced in case_core.ARMS")


def check_baseline(result: ArmResult, *, cache_path: Path = CACHE,
                   tolerance: float = 0.0) -> dict:
    """Assert the re-run baseline reproduces the committed cache. Returns the comparison.

    `tolerance` is 0.0 on purpose. "Close" is the wrong relation for a deterministic re-run of the
    same code at the same seeds: any difference at all is a change in the machinery, and the
    number worth knowing is WHICH keys moved, not by how much.
    """
    if not cache_path.exists():
        raise BaselineDrift(f"{cache_path} is absent; the entry ticket cannot be checked")
    d = np.load(cache_path, allow_pickle=True)
    checks = {
        "baseline__run_settled": result.run_settled,
        "baseline__run_perr_at_60s_m": result.run_perr[60.0],
        "baseline__run_perr_at_120s_m": result.run_perr[120.0],
    }
    report, bad = {}, []
    for key, got in checks.items():
        if key not in d.files:
            bad.append(f"{key}: absent from the cache")
            continue
        want = d[key]
        if len(want) != len(got):
            bad.append(f"{key}: cache has {len(want)} starts, re-run has {len(got)}")
            continue
        if want.dtype == bool:
            n_diff = int(np.sum(want != got))
        else:
            n_diff = int(np.sum(~np.isclose(want, got, rtol=0, atol=tolerance, equal_nan=True)))
        report[key] = {"n": len(want), "n_diff": n_diff}
        if n_diff:
            bad.append(f"{key}: {n_diff} of {len(want)} starts differ")
    if bad:
        raise BaselineDrift(
            "the re-run baseline does not reproduce " + str(cache_path.name) + ":\n  - "
            + "\n  - ".join(bad)
            + "\nReproducing the published number is the entry ticket to disputing anything in "
              "it. Until this passes, no candidate score from this session means anything.")
    return report


def validate_candidate(family: str, params: Mapping[str, Any], *, name: str,
                       cells: Sequence = None, seeds: Sequence[int] = None,
                       baseline: ArmResult = None, progress: bool = False) -> dict:
    """The whole stage for one candidate: build, run, and hand the gate two comparable arms.

    Returns `{"baseline": ArmResult, "candidate": ArmResult, "mechanism": dict,
    "baseline_check": dict}`. Scoring lives in `gate.py`, deliberately: this file must not be able
    to decide that a candidate passed.
    """
    arm = MECH.build_arm(family, params, name=name)
    described = MECH.describe(family, params)

    if baseline is None:
        baseline = run_arm("baseline", cells=cells, seeds=seeds, progress=progress)
    check = check_baseline(baseline) if (cells is None and seeds is None) else {
        "skipped": "cache check applies to the full 36x8 sweep only; this run used a subset"}

    cand = run_arm(name, factory_arm=arm, cells=cells, seeds=seeds,
                   mechanism=described, progress=progress)
    assert_book_arms_intact()
    return {"baseline": baseline, "candidate": cand,
            "mechanism": described, "baseline_check": check}
