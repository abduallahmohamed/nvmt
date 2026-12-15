"""`07_case_study_valcal` -- Chapter 8's case study with the VALIDATION recalibration.

    NVMT_DATA_DIR=<scratch> python3 book/code/07_case_study_valcal.py
    NVMT_DATA_DIR=<scratch> NVMT_FAST=1 python3 book/code/07_case_study_valcal.py

WHY A NEIGHBOUR (RW3-J5; ruling RW3-R6; protocol A2 §11.5 item 2, §13 A2)
--------------------------------------------------------------------------
`07_case_study.py` applies `07_window_autocorr`'s `overconfidence_factor` (measured on
the TEST subject) to its scored `plus_learned_recalibrated_sigma` arm. RW3-R6 pins
`07_*` scripts against edits, so the v4 run is THIS file: it reads the pinned script's
source, applies a small set of EXACT text substitutions (each asserted to match exactly
once, so a drifted source fails loudly instead of running something else), and runs it.
The only functional substitution is where the factor is read:

    overconf = float(zc["overconfidence_factor"])            # v3: test-measured
 -> overconf = <07_recal_val{SUFFIX}>["overconfidence_factor_val"]   # v4: validation

The others rename the outputs (`07_case_study_valcal{SUFFIX}`) and correct the one
definitions string that named the factor's source. Everything else -- route, outage,
placements, tracker tuning, checkpoint, evaluator, device -- is the pinned code
executing, so a test can demand that every key NOT downstream of the recalibrated arm
is bit-identical to the committed v3 cache.

THE TESTCAL ARM. The v3 recalibrated arm IS the test-calibrated arm: same code, same
factor. It is copied from the committed `07_case_study{SUFFIX}.npz` (sha-pinned) as
`plus_learned_testcal_sigma__*`, a sensitivity key printed nowhere.

Validation-calibrated runs go to a SCRATCH data dir until Maestro says "promote"
(RW3-R6), so run this with NVMT_DATA_DIR pointed at a copy of book/figures/data.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prediction import sidecar as SC                     # noqa: E402
from sim.cache import DATA_DIR                            # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""
PINNED = HERE / "07_case_study.py"
NAME = f"07_case_study_valcal{SUFFIX}"
V3 = f"07_case_study{SUFFIX}"
RECAL = f"07_recal_val{SUFFIX}"

# (old, new, expected count). Exact, counted: if the pinned source ever changes, the
# neighbour refuses to run rather than silently running a different experiment.
SUBSTITUTIONS = (
    ('    overconf = float(zc["overconfidence_factor"])\n',
     '    overconf = float(np.load(DATA_DIR / f"07_recal_val{SUFFIX}.npz", '
     'allow_pickle=True)["overconfidence_factor_val"])\n', 1),
    ('"weights in 07_window_autocorr; the RAW-sigma variant is run "',
     '"weights on the VALIDATION track (07_recal_val, RW3-J5); the RAW-sigma '
     'variant is run "', 1),
    ('07_case_study{SUFFIX}', '07_case_study_valcal{SUFFIX}', 6),
)

# keys whose value is DOWNSTREAM of the recalibrated arm, so they may move; every
# other key of the v3 cache must be bit-identical (tests/test_07_case_study_valcal.py)
RECAL_DEPENDENT = (
    "overconfidence_factor", "plus_learned_recalibrated_sigma__p50_m",
    "plus_learned_recalibrated_sigma__p90_m", "plus_learned_recalibrated_sigma__p99_m",
    "plus_learned_recalibrated_sigma__max_m", "fig_learned_recal_xy_m",
    "inc_applied_learned_recal", "inc_d2_mean_learned_recal", "rows_json", "sweep_json",
    "sweep_raw_better_count", "sweep_recal_better_count",
    "sweep_raw_vs_recal_sign_test_p", "sweep_recal_p50_median_m",
    "sweep_recal_p50_min_m", "sweep_recal_p50_max_m", "sweep_learned_beats_cv_count",
    "sweep_cv_over_recal_median_ratio", "sweep_coast_over_recal_median_ratio",
    "sweep_coast_wins_count", "definitions", "how_to_read",
)


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def transformed_source() -> str:
    src = PINNED.read_text()
    for old, new, n in SUBSTITUTIONS:
        got = src.count(old)
        if got != n:
            raise RuntimeError(f"pinned 07_case_study.py changed: {old!r} occurs {got} "
                               f"times, expected {n}; refusing to run")
        src = src.replace(old, new)
    return src


def run_pinned_with_val_factor() -> None:
    g = {"__name__": "_07_case_study_valcal", "__file__": str(PINNED)}
    exec(compile(transformed_source(), str(PINNED), "exec"), g)   # noqa: S102
    g["main"]()


def postprocess() -> dict:
    """Add the v4 keys to the freshly written cache and extend its sidecar."""
    p_new = Path(DATA_DIR) / f"{NAME}.npz"
    p_v3 = Path(DATA_DIR) / f"{V3}.npz"
    p_rc = Path(DATA_DIR) / f"{RECAL}.npz"
    d = dict(np.load(p_new, allow_pickle=True))
    v3 = np.load(p_v3, allow_pickle=True)
    rc = np.load(p_rc, allow_pickle=True)
    for st in ("p50_m", "p90_m", "p99_m", "max_m"):
        d[f"plus_learned_testcal_sigma__{st}"] = np.float64(
            v3[f"plus_learned_recalibrated_sigma__{st}"])
    for k in ("sweep_recal_p50_median_m", "sweep_recal_p50_min_m", "sweep_recal_p50_max_m"):
        d[k.replace("sweep_recal_", "sweep_testcal_")] = np.float64(v3[k])
    d["sweep_testcal_json"] = str(v3["sweep_json"])
    d["overconfidence_factor_val"] = np.float64(rc["overconfidence_factor_val"])
    d["overconfidence_factor_test"] = np.float64(rc["overconfidence_factor_test"])
    d["overconfidence_factor_source"] = f"{RECAL}.npz:overconfidence_factor_val"
    d["recal_source_sha256"] = _sha(p_rc)
    d["testcal_source"] = f"{V3}.npz (committed v3; its recalibrated arm used the TEST factor)"
    d["testcal_source_sha256"] = _sha(p_v3)
    d["pinned_script_sha256"] = _sha(PINNED)
    d["version"] = np.int64(4)
    d["how_to_read"] = (str(d["how_to_read"]) + " v4 (RW3-J5): the recalibrated arm "
                        "applies the VALIDATION factor overconfidence_factor_val; the "
                        "v3 test-calibrated arm is plus_learned_testcal_sigma__*.")
    np.savez(DATA_DIR / f"07_case_study_valcal{SUFFIX}.npz", **d)   # literal: writer registry
    prov_p = Path(DATA_DIR) / f"{NAME}.prov.json"
    prov = json.loads(prov_p.read_text())
    root = HERE.parents[1]
    prov["script"] = str(Path(__file__).resolve().relative_to(root))
    prov["executes_pinned_script"] = {
        "path": str(PINNED.relative_to(root)), "sha256": _sha(PINNED),
        "substitutions": [{"old": o, "new": n, "count": c} for o, n, c in SUBSTITUTIONS]}
    prov["derived_input"] = [
        {"cache": f"book/figures/data/{RECAL}.npz", "cache_sha256": _sha(p_rc),
         "key": "overconfidence_factor_val", "what_for": "the APPLIED recal factor"},
        {"cache": f"book/figures/data/{V3}.npz", "cache_sha256": _sha(p_v3),
         "what_for": "plus_learned_testcal_sigma__* and sweep_testcal_* (copied)"}]
    prov["recal_dependent_keys"] = list(RECAL_DEPENDENT)
    prov["version"] = 4
    hn = prov.setdefault("headline_numbers", {})
    for k in ("overconfidence_factor_val", "overconfidence_factor_test",
              "plus_learned_testcal_sigma__p50_m", "sweep_testcal_p50_median_m"):
        hn[k] = float(d[k])
    prov["emission"] = SC.emission_stamp()
    prov_p.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return d


def main() -> int:
    if Path(DATA_DIR).resolve() == (HERE.parent / "figures" / "data").resolve() and \
            os.environ.get("NVMT_PROMOTE") != "1":
        raise SystemExit("RW3-R6: validation-calibrated runs go to a SCRATCH data dir "
                         "until Maestro says promote. Set NVMT_DATA_DIR (or "
                         "NVMT_PROMOTE=1 once promotion is ruled).")
    run_pinned_with_val_factor()
    d = postprocess()
    print(f"\nv4: overconfidence factor applied {float(d['overconfidence_factor']):.4f} "
          f"(val) vs v3 {float(d['overconfidence_factor_test']):.4f} (test)")
    print(f"    sweep recal P50 median {float(d['sweep_recal_p50_median_m']):.3f} m "
          f"(v3 testcal {float(d['sweep_testcal_p50_median_m']):.3f}); CV "
          f"{float(d['sweep_cv_p50_median_m']):.3f}; learned beats CV "
          f"{int(d['sweep_learned_beats_cv_count'])}/{int(d['sweep_n_placements'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
