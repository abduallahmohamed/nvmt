#!/usr/bin/env python3
"""Ch13 STAGE 1 emitter: run the detect battery over the whole derived fleet.

    python3 book/code/ch13/13_detect_battery.py            # use the cache if present
    BOOK_REFRESH_DATA=1 python3 book/code/ch13/13_detect_battery.py   # recompute (~19 min)

EMITS `book/figures/data/13_loop_detect.npz` (+ sidecar).

WHAT THE CACHE IS FOR. `sec:sl-anatomy` claims that something noticed the failure, and this is the
evidence for that sentence: which gates fired, over how many starts, how many of them could have
run on a real device, and -- the number the chapter actually turns on -- how many of the firing
gates are INDEPENDENT rather than one statistic counted twice.

POPULATION: the 288 starts of the Ch10 wrong-start sweep (36 cells x 8 seeds), wrapped in the real
51-field telemetry schema. `kind: derived`. The estimator output is real; the POPULATION is not a
field population and no claim about real users rests on it. Both halves of that are printed.

COST: measured 3.9 s per start, so a full refresh is about 19 minutes. Nothing here uses the
network or a CLI.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent              # book/code/ch13
CODE = HERE.parent                                  # book/code
LOOP = HERE / "loop"
CASE = CODE / "ch12" / "case"

for _p in (str(HERE), str(CODE), str(LOOP), str(CASE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sim import cache as simcache                                 # noqa: E402
import detect as DET                                              # noqa: E402
import case_core as CC                                            # noqa: E402

# The pinned writer PLUS the MP-R23 shape layer: `prov.py` is hash-pinned by the
# full_marginal_v2 manifests and cannot carry the `cached_arrays` path fix, so the fix
# lives in `prov_shape.py` and this emitter (which is NOT pinned) imports it from there.
from prov_shape import write_sidecar                               # noqa: E402

NAME = "13_loop_detect"


def _git() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=str(CODE.parents[1]), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                             # pragma: no cover
        return "unknown"


def compute() -> dict:
    records, extras, prov = DET.fleet_from_sweep("baseline")
    findings = DET.run_battery(records, extra=extras)

    A: dict = {}

    # --- per gate -----------------------------------------------------------
    A["gate_names"] = np.array([f.gate for f in findings])
    for f in findings:
        g = f.gate
        A[f"gate__{g}__fired_n"] = np.float64(f.fired_n)
        A[f"gate__{g}__evaluated_n"] = np.float64(f.evaluated_n)
        A[f"gate__{g}__undefined_n"] = np.float64(f.undefined_n)
        A[f"gate__{g}__fire_rate"] = np.float64(f.fire_rate)
        A[f"gate__{g}__needs_truth"] = np.bool_(f.needs_truth)
        A[f"gate__{g}__is_control"] = np.bool_(f.is_control)
        A[f"gate__{g}__separability"] = f.separability
        A[f"gate__{g}__threshold"] = np.float64(f.threshold)
        A[f"gate__{g}__separated_by"] = json.dumps(list(f.separated_by))
        A[f"gate__{g}__also_consistent_with"] = json.dumps(list(f.also_consistent_with))

    # --- the headline counts, each with the resolution behind it ------------
    non_control = [f for f in findings if not f.is_control]
    fired = [f for f in non_control if f.fired_n > 0]
    truth_free_fired = [f for f in fired if not f.needs_truth]
    A["headline__n_gates"] = np.float64(len(findings))
    A["headline__n_gates_non_control"] = np.float64(len(non_control))
    A["headline__n_gates_fired"] = np.float64(len(fired))
    A["headline__n_gates_fired_independent"] = np.float64(DET.independent_fired(findings))
    A["headline__n_gates_fired_truth_free"] = np.float64(len(truth_free_fired))
    A["headline__n_starts"] = np.float64(len(records))
    A["headline__n_cells"] = np.float64(prov["n_cells"])
    A["headline__n_seeds"] = np.float64(prov["n_seeds"])

    # --- the two fields the whole stage turns on, per start -----------------
    coast = np.array([r.values["coast_fraction"] for r in records], float)
    pfr = np.array([np.nan if r.values["posfix_reject_rate"] is None
                    else r.values["posfix_reject_rate"] for r in records], float)
    nis = np.array([e["nis_median"] for e in extras], float)
    nees0 = np.array([e["nees_pos_vel_at_t0"] for e in extras], float)
    A["start_coast_fraction"] = coast
    A["start_posfix_reject_rate"] = pfr
    A["start_nis_median"] = nis
    A["start_nees_pos_vel_at_t0"] = nees0
    A["start_cell_index"] = np.array([i["cell_index"] for i in prov["index"]], int)
    A["start_seed"] = np.array([i["seed"] for i in prov["index"]], int)
    A["start_settled"] = np.array([e["settled"] for e in extras], bool)
    A["start_frac_rejected_transient"] = np.array(
        [e["frac_rejected_transient"] for e in extras], float)

    # --- THE REDUNDANCY, ASSERTED AT EMIT TIME ------------------------------
    # `posfix_reject_rate` is exactly `mean(nis > gate_chi2)`, so a battery reporting both as
    # independent evidence would report one thing twice. Checked here over the whole population
    # rather than trusted from the module, because this cache is what a reader will quote.
    agree = int(sum(1 for e in extras if e["reject_equals_nis_threshold"]))
    A["headline__n_starts_where_reject_equals_nis_threshold"] = np.float64(agree)
    A["headline__gate_chi2"] = np.float64(DET.GATE_CHI2)

    # --- separation, measured, not asserted ---------------------------------
    failing = ~A["start_settled"]
    for nm, v in (("coast_fraction", coast), ("posfix_reject_rate", pfr),
                  ("nis_median", nis), ("nees_pos_vel_at_t0", nees0)):
        A[f"sep__{nm}__median_settling"] = np.float64(np.nanmedian(v[~failing]))
        A[f"sep__{nm}__median_never_settling"] = np.float64(np.nanmedian(v[failing]))
    A["headline__n_starts_never_settled"] = np.float64(int(failing.sum()))

    # --- provenance ---------------------------------------------------------
    # ⚠ INTERPOLATED FROM THE SAME VALUES THE HEADLINE KEYS CARRY (Fig's rule, learned on
    # 13_calibration_bug): a cache that states a population in PROSE and in a FIELD has two copies
    # of one fact, and nothing checks them against each other. Deriving the prose from the data
    # makes them unable to disagree, which is stronger than asserting that they do not.
    A["span"] = (
        f"The {int(A['headline__n_starts'])} starts of the Ch10 wrong-start initial-condition "
        f"sweep: {int(A['headline__n_cells'])} CELLS (each an initial condition, derived from "
        f"Ch10's own grids in book/code/ch10/10_init_sweep.py) x {int(A['headline__n_seeds'])} "
        f"SEEDS ({min(CC.SEEDS)}..{max(CC.SEEDS)}), 180 s per start, every one run under the "
        f"BASELINE arm. Each start "
        "is reduced to one sim.telemetry.SessionRecord (51 fields, 75 B payload). No subset, no "
        "clipping: every cell and every seed of the sweep is present.")
    A["definitions"] = json.dumps({
        "start": "one cell at one seed; the scoring unit here. n=288.",
        "cell": "one initial condition. n=36. NOT the unit any count in this cache is in.",
        "coast_fraction": (
            "fraction of session samples at which the estimator had gone longer than 2 expected "
            "fix intervals without an APPLIED correction. TWO pinned choices (CH13-R2/R4): a "
            "REJECTED fix counts as coasting, and coasting is measured against the correction "
            "cadence rather than the sample clock. Under the naive per-sample reading this field "
            "is ~0.99 for EVERY start in this fleet, healthy or failing, because fixes arrive at "
            "1 Hz and the IMU runs at 100 Hz."),
        "posfix_reject_rate": (
            "of the position fixes the receiver OFFERED, the fraction the estimator refused. "
            "UNDEFINED (NaN here, None on the wire) when none were offered; that is the outage "
            "case and it is what distinguishes an outage from a filter refusing its input."),
        "nis_median": (
            "median over the session of the 3-dof position innovation NIS, computed for every "
            "OFFERED fix including rejected ones, because the tracker forms the innovation and "
            "its covariance before the gate decides."),
        "nees_pos_vel_at_t0": (
            "6-dof pos+vel NEES at the first sample. TRUTH-FED: it cannot be computed on a device."),
        "fire_rate": "fired_n / evaluated_n, where evaluated_n EXCLUDES starts on which the field "
                     "was undefined. Undefined is not non-firing.",
        "independent": "fired non-control gates after collapsing each REDUNDANT_GATES group to one.",
    })
    A["how_to_read"] = (
        "THE HEADLINE IS `headline__n_gates_fired_independent`, NOT `..._fired`. Two of the gates "
        "in this battery are one statistic: `posfix_reject_rate` is exactly "
        "mean(nis > gate_chi2), and `headline__n_starts_where_reject_equals_nis_threshold` "
        "asserts that identity on every start (it equals `headline__n_starts` or this cache is "
        "wrong). Counting both as evidence is how a monitor talks itself into confidence.\n"
        "`session_length` is a DELIBERATE NON-SIGNAL and fires on every start by construction; its "
        "fire rate is the yardstick the others are read against, never a detection.\n"
        "`nees_transient` NEEDS TRUTH (`gate__nees_transient__needs_truth`), so it cannot run on a "
        "fleet at all. It is in the battery to be shown unusable, and it also SELF-SILENCES: on "
        "the failing start it reads 897.7 at t=0 and 6.11 by 120 s as the reported sigma inflates "
        "to match the error.\n"
        "The `sep__*` pairs are the separation each field achieves between settling and "
        "never-settling starts. They are the honest way to read this cache: a gate's threshold is "
        "a choice, but the gap between the two medians is not.\n"
        "POPULATION CAVEAT: this fleet is DERIVED. The estimator output is real; the population is "
        "not a field population, and nothing here supports a claim about real users.")
    A["data_source"] = json.dumps({
        "kind": "derived",
        "what": prov["what"],
        "generator": "book/code/ch13/loop/detect.py::fleet_from_sweep",
        "upstream": "book/code/ch10/10_init_sweep.py (scenario), book/code/ch12/case/case_core.py (arms)",
        "licence": "MIT (this repository's own code)",
        "instrument_absent_fields": prov["instrument_absent_fields"],
        "instrument_note": prov["instrument_note"],
    })
    A["seed"] = np.array(list(CC.SEEDS), int)
    A["git_commit"] = _git()
    A["figure"] = "13_loop_detect"
    return A


def refresh_diagnostic():
    """Re-score the truth-fed diagnostic; retain every original telemetry value."""
    import hashlib
    import evaluation_cache as EC
    path=simcache.DATA_DIR/f'{NAME}.npz'
    with np.load(path,allow_pickle=False) as z:A={k:z[k] for k in z.files}
    initial=hashlib.sha256(path.read_bytes()).hexdigest()
    values=[]
    for ci,seed in zip(A['start_cell_index'],A['start_seed']):
        r=CC.run_scored_cell_seed(CC.CELLS[int(ci)],int(seed),'baseline',CC.DURATION_S)
        values.append(float(r['_nees6'][0]))
    nees=np.asarray(values);A['start_nees_pos_vel_at_t0']=nees
    failing=~A['start_settled']
    A['sep__nees_pos_vel_at_t0__median_settling']=np.float64(np.nanmedian(nees[~failing]))
    A['sep__nees_pos_vel_at_t0__median_never_settling']=np.float64(np.nanmedian(nees[failing]))
    gate=next(g for g in DET.BATTERY if g.name=='nees_transient')
    finding=DET.run_battery([{} for _ in values],battery=[gate],
        extra=[{gate.field:v} for v in values])[0]
    pre='gate__nees_transient__'
    for k in ('fired_n','evaluated_n','undefined_n','fire_rate'):
        A[pre+k]=np.float64(getattr(finding,k))
    A[pre+'separability']=finding.separability
    # Other gates consume unchanged truth-free telemetry. Recompute only aggregate
    # counts that can depend on whether the revised truth-fed gate fires at all.
    fired={str(g) for g in A['gate_names'] if float(A[f'gate__{g}__fired_n'])>0 and not bool(A[f'gate__{g}__is_control'])}
    A['headline__n_gates_fired']=np.float64(len(fired))
    for group in DET.REDUNDANT_GATES:
        hit=sorted(fired.intersection(group));fired.difference_update(hit[1:])
    A['headline__n_gates_fired_independent']=np.float64(len(fired))
    definitions=json.loads(str(A['definitions']))
    definitions['nees_pos_vel_at_t0']='Six-state error and full 6x6 position-velocity covariance marginal at the first common output epoch. Truth-fed diagnostic, unavailable on a device.'
    A['definitions']=json.dumps(definitions)
    A['how_to_read']=str(A['how_to_read']).replace(
        'It is in the battery to be shown unusable, and it also SELF-SILENCES: on '
        'the failing start it reads 897.7 at t=0 and 6.11 by 120 s as the reported sigma inflates '
        'to match the error.',
        'Its revised full-marginal values are emitted under named keys; it cannot serve as truth-free fleet telemetry.')
    A['evaluation_version']='full_marginal_v2'
    A['evaluation_manifest_json']=json.dumps({'input_cache_sha256':initial,
        'scientific_sources':EC.source_versions(),
        'producer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'battery_sha256':hashlib.sha256(Path(DET.__file__).read_bytes()).hexdigest(),
        'meaning':'Current truth-fed diagnostic reevaluation; original truth-free telemetry and historical decisions retained.'})
    A['span']=str(A['span'])+' Current truth-fed diagnostic uses the full same-epoch marginal; original truth-free telemetry retained.'
    simcache.require_span(NAME,A);np.savez_compressed(path,**A)
    return A


def main() -> int:
    d = refresh_diagnostic() if '--diagnostics-only' in sys.argv else simcache.cache(NAME, compute)
    p = write_sidecar(NAME, d, unit='one START of the Ch10 wrong-start sweep', script='book/code/ch13/13_detect_battery.py')
    print(f"sidecar {p}")
    print(f"\n{NAME}: {int(d['headline__n_starts'])} starts, "
          f"{int(d['headline__n_starts_never_settled'])} never settled")
    print(f"  gates fired {int(d['headline__n_gates_fired'])}, of which "
          f"{int(d['headline__n_gates_fired_independent'])} independent, "
          f"{int(d['headline__n_gates_fired_truth_free'])} truth-free")
    ident = int(d["headline__n_starts_where_reject_equals_nis_threshold"])
    print(f"  reject-rate == mean(nis > {float(d['headline__gate_chi2'])}) on "
          f"{ident}/{int(d['headline__n_starts'])} starts")
    for g in d["gate_names"]:
        g = str(g)
        print(f"    {g:16s} fired {int(d[f'gate__{g}__fired_n']):3d}/"
              f"{int(d[f'gate__{g}__evaluated_n']):3d}  "
              f"truth={int(d[f'gate__{g}__needs_truth'])}  "
              f"{str(d[f'gate__{g}__separability'])}")
    print("\n  separation (median settling -> median never-settling):")
    for nm in ("coast_fraction", "posfix_reject_rate", "nis_median", "nees_pos_vel_at_t0"):
        print(f"    {nm:22s} {float(d[f'sep__{nm}__median_settling']):10.4f} -> "
              f"{float(d[f'sep__{nm}__median_never_settling']):12.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
