#!/usr/bin/env python3
"""Ch13 loop, STAGE 1 -- DETECT: which gates fire on a fleet, and what a firing gate can mean.

MAESTRO RULING CH13-R2 (R11): simulation-expert owns this file. It is in
`surface.EVALUATION_SURFACE` as `scoring_only`: nothing a candidate proposes may change what
counts as a detection.

WHAT THIS STAGE IS FOR, and it is narrower than "monitoring". The chapter's premise is that
something NOTICED. This file is the something. It takes a fleet of `sim.telemetry.SessionRecord`s
-- the 83 bytes per session a device is actually allowed to send -- and runs a battery of gates
over it, each of which declares its threshold, its population and whether it needs ground truth.

THE FINDING THIS STAGE PRODUCED ON THIS BOOK'S OWN FAILURE. Every number below is MEASURED
(2026-08-25) by running the battery over the failing start `B__h0_honest__street_overconfident`
at seed 20260823 and over two healthy cells at the same seed -- not read out of a packet, for a
reason recorded at the bottom of this block.

  signal                     failing start      healthy starts     fires?  needs truth?
  pos+vel NEES at t=0        897.7              ~ in band          yes     YES
  the same NEES at 120 s     6.11               --                 NO      yes
  position NIS, median       300.4              1.80 / 1.78        yes     no
  posfix_reject_rate         0.9944 (179/180)   0.0                yes     no
  coast_fraction             1.0                ~0.0               yes     no

Three consequences shape everything below.

(1) THE FAILURE IS VISIBLE WITHOUT TRUTH, BY A FACTOR OF ~170. The statistic that screams loudest,
    NEES, needs a reference trajectory a shipped device does not have, and it SELF-SILENCES: the
    reported sigma inflates to match the runaway until the ratio looks healthy (897.7 at t=0 ->
    6.11 by 120 s). Nothing is lost by not having it, because the position innovation says the
    same thing louder and says it on the device.

(2) TWO OF THESE GATES ARE ONE STATISTIC, AND THE BATTERY HAS TO KNOW THAT. `posfix_reject_rate`
    is EXACTLY `mean(NIS > gate_chi2)`: the tracker's outlier gate is a threshold at
    chi2(3, 0.999) = 16.27 on the same Mahalanobis distance the NIS stream reports. Asserted, not
    inferred -- `rejected == (nis > gate_chi2)` holds on every one of the 180 fixes on the failing
    start AND on every fix of a healthy one. So a battery that counted both as independent
    detections would be reporting one piece of evidence twice, which is how a monitor talks itself
    into confidence. They are published as a REDUNDANT PAIR (see `REDUNDANT_GATES`), and the pair
    is still worth having: a rate over a threshold and a median of the underlying quantity fail
    differently when the threshold is wrong.

(3) FIRING IS NOT DIAGNOSING. `coast_fraction` rises both when the estimator rejects every fix it
    is offered and when it is offered none at all. Those are different faults with different
    owners, and the schema could not tell them apart until `posfix_reject_rate` was added under
    CH13-R2/R4. Every `Finding` carries a `separability` verdict, and a gate that fires without
    separating says so.

⚠ A CORRECTION I HAD TO MAKE TO THIS FILE'S OWN HEADLINE, recorded because the chapter's honesty
  rests on it. The first version of this docstring said "NIS is flat at 2.43 across every arm" and
  concluded that the gate-rejection fraction was the ONLY truth-free signal that fires. Both
  clauses were wrong. The 2.43 came from the packet's `consistency_arm_90deg_heading_error` block
  -- a DIFFERENT ARM, with heading error at 90 degrees and position seeded at truth -- and in that
  block it is the chi-square BAND EDGE, not the statistic's value. So the claim joined two
  populations and misread a bound as a measurement, in one sentence. Measuring it took one command.
  RULE, and it is one this book has paid for before: a number carried from another artifact
  carries that artifact's POPULATION and its ROLE (is it a value or a bound?), and a detect stage
  is the last place to inherit either on trust.

WHAT A DERIVED FLEET IS AND IS NOT (Q2, ACCEPTED by CH13-R2). `fleet_from_sweep` wraps the 288
real estimator runs of the wrong-start sweep in the real 51-field schema. The estimator output is
real; the population is not a field population, and no claim about real users may rest on it. It
is recorded as `kind: derived` in every cache that consumes it and disclosed in print.

Determinism: no randomness. `sim.telemetry.fleet_report`'s bootstrap takes `sim.telemetry.SEED`.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field, asdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent          # book/code/ch13/loop
CH13 = HERE.parent                              # book/code/ch13
CODE = CH13.parent                              # book/code
CASE = CODE / "ch12" / "case"

for _p in (str(CODE), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim import telemetry as tel                                  # noqa: E402
from sim import tracker as _T                                     # noqa: E402
import case_core as CC                                            # noqa: E402

#: The tracker's own outlier gate, chi2(3, 0.999). Read from the filter rather than retyped, so
#: the redundancy assertion below cannot drift from the threshold it is about.
GATE_CHI2 = float(_T.LooselyCoupledEKF.gate_chi2)

#: The fleet's instrument. A start of the Ch10 wrong-start scenario is an inertial + GNSS
#: recording: there is NO MAGNETOMETER on it and no precision-tier stream. Those fields are
#: reported ABSENT rather than filled, because synthesizing a magnetometer to complete a schema
#: is fabricating a sensor, and a fabricated sensor reads as a healthy one.
FLEET_INSTRUMENT_ABSENT_FIELDS: tuple[str, ...] = (
    "mag_nis_p50", "mag_nis_p90", "mag_correction_p50_deg", "mag_correction_p90_deg",
    "hard_iron_norm_uT", "calibration_age_h", "magnorm_gate_rate",
    "xc_magnorm_vs_dip_disagree", "lowacc_fraction",
    "tier_best_code", "tier_time_to_first_s", "tier_best_fraction", "fallback_rate",
)

#: ⚠ A NaN-VALUED SENSOR STREAM READS AS A HEALTHY ONE, and this is why the list above exists
#: rather than a column of NaNs. Measured 2026-08-25 on `sim.telemetry.build_session_record` with
#: an all-NaN magnetometer: `magnorm_gate_rate` comes back 0.0 and `xc_magnorm_vs_dip_disagree`
#: comes back 0.0 -- a perfect bill of magnetic health for a device with no magnetometer -- because
#: each is the mean of a comparison, every comparison against NaN is False, and the mean of no
#: True values is zero. (`lowacc_fraction` correctly reads 1.0, i.e. "undefined on the whole
#: session", which is what the other two should do.) Reported to the module's owner; until it is
#: fixed at the source, this module NULLS these fields explicitly and publishes the list, so no
#: consumer can read a zero here as evidence.
NAN_STREAM_READS_HEALTHY = ("magnorm_gate_rate", "xc_magnorm_vs_dip_disagree")


# ==========================================================================
# The gate battery
# ==========================================================================
@dataclass(frozen=True)
class Gate:
    """One detection rule, with everything a review needs in one place.

    `needs_truth` is not documentation. A gate that needs a reference trajectory can be run on a
    bench and never on a fleet, and the whole point of this stage is to know which of the two a
    signal is BEFORE building a monitor on it.
    """
    name: str
    field: str                       # the telemetry field it reads, or a derived name
    rule: str                        # human-readable, e.g. ">= 0.5"
    threshold: float
    direction: str                   # "above" | "below"
    needs_truth: bool
    population: str                  # what one evaluation is over
    rationale: str
    #: What ELSE produces this reading. A gate whose `also_consistent_with` is non-empty cannot
    #: diagnose on its own, and the `Finding` says so rather than leaving it to the reader.
    also_consistent_with: tuple[str, ...] = ()
    #: A gate that is deliberately expected NOT to separate anything, kept to calibrate the rest
    #: (Ch11's `r5_gyro_norm_p99_rad_s`: it ranked as well as genuine rungs and detected nothing,
    #: and the PAIR is what made the ladder readable).
    is_control: bool = False

    def evaluate(self, value: Optional[float]) -> Optional[bool]:
        """True (fires), False (does not), or None (undefined on this session).

        NONE IS NOT FALSE. An undefined field means the device could not compute the quantity, and
        collapsing that to "did not fire" is how an outage becomes a clean bill of health.
        """
        if value is None or (isinstance(value, float) and not np.isfinite(value)):
            return None
        return value >= self.threshold if self.direction == "above" else value <= self.threshold


#: THE BATTERY. Thresholds are declared here and frozen with this file; none is derived from a
#: candidate's performance. Where a threshold is a design choice rather than a measurement, the
#: rationale says the word "declared".
BATTERY: tuple[Gate, ...] = (
    Gate(
        name="coasting",
        field="coast_fraction",
        rule=">= 0.5", threshold=0.5, direction="above",
        needs_truth=False,
        population="one session",
        rationale=(
            "DECLARED: half a session with no correcting measurement applied is not a device "
            "having a hard time, it is a device running open loop. The pinned definition matters "
            "more than the number: under CH13-R2/R4 a REJECTED fix counts as coasting, and under "
            "the other reading of the same field this failure is invisible."),
        also_consistent_with=("a genuine GNSS outage",
                              "a device indoors for most of the session"),
    ),
    Gate(
        name="fix_rejection",
        field="posfix_reject_rate",
        rule=">= 0.5", threshold=0.5, direction="above",
        needs_truth=False,
        population="one session, denominator = fixes OFFERED",
        rationale=(
            "DECLARED at one half: a receiver delivering fixes that the estimator throws away more "
            "often than it keeps is describing a disagreement between the filter and its own input, "
            "which is a fault whatever its cause. Measured 0.9944 on the failing start against 0.0 "
            "on healthy ones. REDUNDANT WITH `nis_position` BY CONSTRUCTION: this rate is exactly "
            "mean(NIS > gate_chi2), so the two are one statistic summarized twice."),
        also_consistent_with=("a receiver reporting accuracies that are genuinely optimistic",),
    ),
    Gate(
        name="nees_transient",
        field="nees_pos_vel_at_t0",
        rule=">= 12.59", threshold=12.5916, direction="above",
        needs_truth=True,
        population="one start, single-sample 6-dof chi-square 95 % upper bound",
        rationale=(
            "chi2(6, 0.95) = 12.5916, so the threshold is the distribution's own, not a choice. "
            "IN THE BATTERY ONLY TO BE SHOWN UNUSABLE: it needs a reference trajectory, so it "
            "cannot run on a fleet, and it self-silences as the reported sigma inflates to match "
            "the error (897.7 at t=0 falls to 6.11 by 120 s on the failing start)."),
    ),
    Gate(
        name="nis_position",
        field="nis_median",
        rule=">= 7.81", threshold=7.8147, direction="above",
        needs_truth=False,
        population="one start, median over the 3-dof position innovation of every OFFERED fix",
        rationale=(
            "chi2(3, 0.95) = 7.8147, so the threshold is the distribution's own rather than a "
            "choice. Truth-free and NOT blind to this failure: measured 300.4 on the failing start "
            "against 1.80 and 1.78 on healthy ones. It sees rejected fixes because the tracker "
            "computes the innovation and its covariance BEFORE the gate decides "
            "(`sim/tracker.py:391-395`), so the statistic exists even for a fix that is thrown "
            "away -- which is the whole reason a rejected fix is observable at all."),
        also_consistent_with=("a receiver whose reported accuracy is genuinely optimistic",
                              "a genuine large position jump the filter was right to reject"),
    ),
    Gate(
        name="session_length",
        field="duration_s",
        rule=">= 60", threshold=60.0, direction="above",
        needs_truth=False,
        population="one session",
        rationale=(
            "A DELIBERATE NON-SIGNAL. Session length is a covariate, not a health signal: every "
            "start in this fleet is 180 s, so this gate fires on 100 % of a fleet in which only "
            "some sessions failed. It is here to calibrate the others -- a gate that fires "
            "everywhere separates nothing, and reading its fire-rate beside a real gate's is what "
            "makes the real one legible."),
        is_control=True,
    ),
)


#: Gates that are ONE STATISTIC summarized two ways. Published as data, not as a comment, so the
#: emitter can report "k gates fired, of which j independent" without a human deciding which.
#: VERIFIED, not asserted: `rejected == (nis > gate_chi2)` holds on every fix of the failing start
#: and of a healthy one, because `LooselyCoupledEKF.gate_chi2` (16.27 = chi2(3, 0.999)) thresholds
#: the same Mahalanobis distance the NIS stream reports.
REDUNDANT_GATES: tuple[tuple[str, ...], ...] = (
    ("fix_rejection", "nis_position"),
)

#: Why each redundancy holds, beside the pair, so a reader is not asked to take it on trust.
REDUNDANCY_RATIONALE: dict[str, str] = {
    "fix_rejection|nis_position": (
        "posfix_reject_rate == mean(nis > gate_chi2) exactly. The outlier gate IS a threshold on "
        "the NIS stream. Keeping both is still worth one extra byte: the rate fails when the "
        "THRESHOLD is wrong and the median fails when the SCALE is wrong, so they disagree in "
        "exactly the case where the gate is mistuned."),
}


def independent_fired(findings) -> int:
    """How many of the fired gates are independent evidence.

    A monitor that counts one statistic twice talks itself into confidence, and the count is what
    a human reads at H1. Collapses each `REDUNDANT_GATES` group to at most one, and ignores
    controls, which fire by construction.
    """
    fired = {f.gate for f in findings if f.fired_n > 0 and not f.is_control}
    for group in REDUNDANT_GATES:
        hit = [g for g in group if g in fired]
        for g in hit[1:]:
            fired.discard(g)
    return len(fired)


@dataclass
class Finding:
    """What DETECT hands to ANALYZE. Serializable; every number in it is reproducible."""
    gate: str
    fired_n: int
    evaluated_n: int
    undefined_n: int
    fire_rate: float
    needs_truth: bool
    is_control: bool
    population: str
    threshold: float
    rule: str
    separability: str
    also_consistent_with: tuple[str, ...]
    separated_by: tuple[str, ...] = ()
    notes: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["also_consistent_with"] = list(self.also_consistent_with)
        d["separated_by"] = list(self.separated_by)
        return d


def run_battery(records: Sequence[Any], *, battery: Sequence[Gate] = BATTERY,
                extra: Optional[Sequence[dict]] = None) -> list[Finding]:
    """Evaluate every gate over a fleet.

    `records` are `SessionRecord`s (or dicts). `extra` supplies per-session values for gates whose
    field is NOT in the telemetry schema -- the truth-fed ones -- so that a bench battery and a
    fleet battery are the same code and differ only in what they are fed. A gate whose field is
    absent everywhere is reported with `evaluated_n == 0`, never silently skipped: the difference
    between "nothing fired" and "nothing was measured" is the one this stage exists to keep.
    """
    n = len(records)
    if extra is not None and len(extra) != n:
        raise ValueError(f"extra has {len(extra)} rows for {n} records")

    out: list[Finding] = []
    for g in battery:
        verdicts: list[Optional[bool]] = []
        for i, r in enumerate(records):
            vals = r.values if hasattr(r, "values") and not isinstance(r, dict) else r
            v = vals.get(g.field)
            if v is None and extra is not None:
                v = extra[i].get(g.field)
            verdicts.append(g.evaluate(v))
        fired = sum(1 for v in verdicts if v is True)
        undef = sum(1 for v in verdicts if v is None)
        evaluated = n - undef
        out.append(Finding(
            gate=g.name,
            fired_n=fired,
            evaluated_n=evaluated,
            undefined_n=undef,
            fire_rate=(fired / evaluated) if evaluated else float("nan"),
            needs_truth=g.needs_truth,
            is_control=g.is_control,
            population=g.population,
            threshold=g.threshold,
            rule=g.rule,
            separability="",                 # filled by `separability`
            also_consistent_with=g.also_consistent_with,
        ))
    return separability(out)


def separability(findings: Sequence[Finding]) -> list[Finding]:
    """Fill each finding's `separability` verdict, and name what would settle it.

    THREE VERDICTS, and the middle one is the honest common case:
      `diagnostic`      -- the gate fired and nothing else in its list explains the reading;
      `ambiguous`       -- it fired and something else could have produced it; the gates that
                           WOULD settle it are named in `separated_by`;
      `not_fired` / `unmeasured`.
    """
    by_name = {f.gate: f for f in findings}
    for f in findings:
        if f.evaluated_n == 0:
            f.separability = "unmeasured"
            f.notes = ("no session in this fleet could compute the field; this is not a "
                       "non-detection, it is an absent instrument")
            continue
        if f.fired_n == 0:
            f.separability = "not_fired"
            continue
        if f.is_control:
            f.separability = "control"
            f.notes = ("fires by construction; its rate is the yardstick the other gates' rates "
                       "are read against")
            continue
        if not f.also_consistent_with:
            f.separability = "diagnostic"
            continue
        # The one pairing this book can actually resolve: coasting is ambiguous between "rejected
        # everything" and "was offered nothing", and the fix-rejection gate settles it -- but only
        # if that gate was MEASURED, which is exactly what a schema without the field cannot do.
        settlers = []
        if f.gate == "coasting":
            fr = by_name.get("fix_rejection")
            if fr is not None and fr.evaluated_n > 0:
                settlers.append("fix_rejection")
        f.separability = "ambiguous" if not settlers else "diagnostic"
        f.separated_by = tuple(settlers)
        if settlers:
            f.notes = (f"ambiguous on its own; settled here by {settlers[0]}, whose denominator is "
                       f"the fixes OFFERED")
        else:
            f.notes = ("fired, and this fleet cannot say why: the field that would separate the "
                       "causes was not measured on it")
    return findings


# ==========================================================================
# The derived fleet
# ==========================================================================
#: How long the estimator may go without an applied correction before it counts as COASTING,
#: expressed in units of the expected fix interval. DECLARED, and it is the second half of the
#: definition CH13-R2/R4 pinned.
COAST_GRACE_FIX_INTERVALS = 2.0


def _coast_mask_from_result(res, n_samples: int, fs: float,
                            grace_intervals: float = COAST_GRACE_FIX_INTERVALS) -> np.ndarray:
    """A sample is COASTING when the estimator has gone longer than its expected correction
    cadence without an APPLIED correction.

    TWO DECISIONS, and both had to be made here because nothing on disk had made them.

    (1) A REJECTED FIX IS COASTING (CH13-R2/R4, pinned). The state was propagated and never
        corrected, which is the thing the field reports. The mask is therefore built from
        `fix_rejected`, not from `fix_t`. This is the difference between the wrong start being
        fleet-visible and being invisible.

    (2) COASTING IS MEASURED AGAINST THE CORRECTION CADENCE, NOT THE SAMPLE CLOCK -- and this one
        I got wrong first, in a way only running the battery could show. Marking every IMU sample
        that did not coincide with an applied fix gives `coast_fraction` ~= 0.99 for EVERY session
        in this fleet, healthy or failing, because fixes arrive at 1 Hz and the IMU runs at 100 Hz:
        99 % of samples have no correction BY CONSTRUCTION. Under that reading the gate fired on
        8 of 8 starts including the healthy ones, and the field measured the sensor ratio rather
        than the estimator's health. A device between two on-time fixes is not coasting; it is
        working. So a sample counts only once more than `grace_intervals` expected fix intervals
        have passed since the last APPLIED correction.

    The grace factor is DECLARED at two intervals: one missed opportunity is a dropped fix, which
    every receiver does; two consecutive is the estimator no longer being corrected.
    """
    t = np.arange(n_samples) / fs
    fix_t = np.asarray(res.fix_t, float)
    applied = fix_t[~np.asarray(res.fix_rejected, bool)]
    # The expected cadence comes from the fixes the receiver OFFERED, which is what a device knows
    # about its own receiver. Deriving it from the APPLIED ones would make the threshold loosen
    # exactly when fixes start being rejected, hiding the failure inside its own definition.
    if fix_t.size >= 2:
        interval = float(np.median(np.diff(fix_t)))
    elif fix_t.size == 1:
        interval = float(max(fix_t[0], 1.0))
    else:
        return np.ones(n_samples, bool)          # nothing was ever offered: coasting throughout
    grace = grace_intervals * interval
    if applied.size == 0:
        return t >= grace
    # time since the most recent applied correction at or before each sample
    idx = np.searchsorted(applied, t, side="right") - 1
    since = np.where(idx >= 0, t - applied[np.clip(idx, 0, None)], t)
    return since > grace


@lru_cache(maxsize=16)
def _synthetic_cached(seed: int, duration_s: float):
    """Ch10's generator, memoized on (seed, duration).

    The scenario depends ONLY on the seed and the duration -- the cell varies the filter's initial
    condition, not the trajectory or the sensor streams. Without this the fleet re-derives the same
    eight recordings 36 times each: 288 calls instead of 8, and the difference is minutes. Keyed on
    the two arguments that actually determine the output, so the memo cannot serve a stale record
    for a different scenario.
    """
    return CC.M._synthetic(seed, duration_s)


def session_from_start(cell, seed: int, arm: str = "baseline",
                       duration_s: float = None) -> tuple[Any, dict]:
    """One start of the wrong-start sweep -> one `SessionRecord` + the truth-fed extras.

    Returns `(record, extra)`. The RECORD contains only what a device may send; the EXTRA carries
    the truth-fed quantities (`nees_pos_vel_at_t0`) used ONLY by the bench gates, so that a gate
    needing truth cannot accidentally be evaluated against a fleet record.
    """
    s = CC.run_cell_seed(cell, seed, arm,
                         **({} if duration_s is None else {"duration_s": duration_s}))
    res, t = s["_res"], s["_t"]
    n = len(t)
    fs = 1.0 / float(np.median(np.diff(t)))

    # The instrument: inertial only. The streams are re-derived from Ch10's OWN generator at the
    # same seed rather than carried out of the scorer, because `run_cell_seed` does not return
    # them; `_synthetic` is deterministic in the seed, so these are the same arrays the filter
    # just ran on. (Asserted in the tests rather than assumed: a "same generator, same seed"
    # claim is a claim about a function, and functions are cheap to check.)
    # The magnetometer does not exist on this platform and is passed as NaN so every mag-derived
    # field is produced by the module and then explicitly nulled below.
    _t2, gyr, acc, _fixes, _tr = _synthetic_cached(
        int(seed), float(CC.DURATION_S if duration_s is None else duration_s))
    mag = np.full((n, 3), np.nan)

    rejected = np.asarray(res.fix_rejected, bool)
    inputs = tel.SessionInputs(
        gyr=gyr, acc=acc, mag=mag, fs=fs,
        quat=None,
        coast_mask=_coast_mask_from_result(res, n, fs),
        posfix_accepted=~rejected,
        fw_build=20260822, hw_revision=1, model_version=1, dataset_version=1,
        end_reason="normal",
    )
    rec = tel.build_session_record(inputs)
    values = dict(rec.values)
    for k in FLEET_INSTRUMENT_ABSENT_FIELDS:
        values[k] = None
    rec = tel.SessionRecord(schema_version=rec.schema_version, values=values, nbytes=rec.nbytes)

    nees6 = s.get("_nees6")
    nees0 = float(nees6[0]) if nees6 is not None and len(nees6) else float("nan")
    nis = np.asarray(res.nis, float)
    # Computed HERE, in the one pass that already has `res` in hand. An emitter that re-ran
    # `run_cell_seed` to recover these would triple the cost of a fleet for quantities that were
    # already on the table -- and would also, more quietly, be computing them from a SECOND
    # execution rather than from the one whose record it is publishing.
    extra = {
        "nees_pos_vel_at_t0": nees0,
        "nis_median": float(np.nanmedian(nis)) if nis.size else float("nan"),
        "settled": bool(np.isfinite(s["settle_s"])),
        "reject_equals_nis_threshold": bool(
            np.array_equal(nis > GATE_CHI2, np.asarray(res.fix_rejected, bool))),
        "frac_rejected_transient": float(s["frac_rejected_transient"]),
    }
    return rec, extra


def fleet_from_sweep(arm: str = "baseline", *, cells=None, seeds=None,
                     duration_s: float = None) -> tuple[list, list[dict], dict]:
    """The whole 36 x 8 sweep as a fleet of session records.

    Returns `(records, extras, provenance)`. COSTS ~1.96 s PER START (measured 2026-08-25), so a
    full fleet is ~9.4 minutes; callers that only need a shape should pass a subset of cells.
    """
    cells = list(CC.CELLS if cells is None else cells)
    seeds = list(CC.SEEDS if seeds is None else seeds)
    records, extras, index = [], [], []
    for ci, cell in enumerate(cells):
        for seed in seeds:
            rec, ex = session_from_start(cell, seed, arm, duration_s)
            records.append(rec)
            extras.append(ex)
            index.append({"cell_index": ci, "cell_key": cell.key, "seed": int(seed)})
    prov = {
        "kind": "derived",
        "what": ("the 288 real estimator runs of the Ch10 wrong-start sweep, wrapped in the real "
                 "51-field telemetry schema. The estimator output is real; the POPULATION is not "
                 "a field population and no claim about real users rests on it."),
        "source_arm": arm,
        "n_starts": len(records),
        "n_cells": len(cells),
        "n_seeds": len(seeds),
        "unit_note": "a CELL is an initial condition; a START is one cell at one seed",
        "instrument_absent_fields": list(FLEET_INSTRUMENT_ABSENT_FIELDS),
        "instrument_note": ("this platform has no magnetometer and no precision-tier stream; those "
                            "fields are NULLED rather than filled, because a synthesized sensor "
                            "reads as a healthy one"),
        "coast_definition": ("a sample is coasting when no correcting measurement was APPLIED; a "
                             "REJECTED fix IS coasting (CH13-R2/R4)"),
        "index": index,
        "licence": "MIT (this repository's own code)",
    }
    return records, extras, prov
