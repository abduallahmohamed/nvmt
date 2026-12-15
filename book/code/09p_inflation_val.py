"""`09p_inflation_val` -- the Ch9 head's independence inflation, measured on VALIDATION.

    python3 book/code/09p_inflation_val.py               # full
    NVMT_FAST=1 python3 book/code/09p_inflation_val.py   # smoke arm, no printed number

WHY (RW3-J5; protocol A2 §11.5 item 3, §13 A3)
----------------------------------------------
`prediction.dropout.measured_inflation` read the head's per-anchor errors from
`09p_horizon`, whose `__track` values are the TEST records (ped S2_TEST_04-06, the six
held-out car segments), and the `pseudo` / `selfcond` / `gate` arms of
`09p_case_study` and `09p_doublecount` APPLY that factor. This cache re-measures it
on the validation records only:

    ped  S1_TEST_03
    car  D20180729_163717_S04, D20180729_163717_S05

`carshift` has no hi-rate validation segment, so it uses the CAR value
(`carshift_uses_car_val`, disclosed). `09p_horizon` is NOT re-emitted.

ONE SCORER: `prediction.calibration.score_head_records` drives `09p_horizon`'s own
`_head_bundle` / `_anchors_for` / `_score` / `_pool` (imported, not copied); a test
pins that on the TEST records it reproduces `09p_horizon`'s committed per-anchor
arrays bit for bit. ONE ESTIMATOR: `calibration.inflation_from_per_axis`, which
`measured_inflation` also calls. The test-derived values are published beside the
validation values as `__testcal` sensitivity keys, read through the same function.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prediction import calibration as CAL                # noqa: E402
from prediction import core as C                         # noqa: E402
from prediction import dropout as DR                     # noqa: E402
from prediction import head as HD                        # noqa: E402
from prediction import rungs as RG                       # noqa: E402
from prediction import sidecar as SC                     # noqa: E402
from sim.cache import DATA_DIR, require_span             # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_inflation_val_fast" if FAST else "09p_inflation_val"   # LITERAL, both arms
HORIZON_NAME = "09p_horizon_fast" if FAST else "09p_horizon"
CORPORA = ("ped", "car")
BANDS = tuple(DR.INFLATION_BANDWIDTHS)


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def compute() -> dict:
    h_wire = float(C.WIRING_HORIZON_S)
    out, val_records, ckpts = {}, {}, {}
    for c in CORPORA:
        labels = tuple(RG.corpus_spec(c, fast=FAST)["val_labels"])
        labels = CAL.assert_calibration_records(c, labels)
        blk = CAL.score_head_records(c, labels, fast=FAST)
        k = int(np.flatnonzero(np.isclose(blk["horizons_s"], h_wire))[0])
        err = blk["err_per_axis_m"][:, k, :]
        sig = blk["pred_sigma_axis_m"][:, k, :]
        r = CAL.inflation_from_per_axis(err, sig, blk["track"], bandwidths=BANDS)
        t = f"{c}_learned_head"
        out[f"{t}__err_per_axis_m"] = err
        out[f"{t}__pred_sigma_axis_m"] = sig
        out[f"{t}__track"] = np.asarray(blk["track"])
        out[f"{t}__t_anchor_s"] = blk["t_anchor_s"]
        for b, v in r["factor_by_bandwidth"].items():
            out[f"{c}_inflation_factor_val_L{b}"] = np.float64(v)
        out[f"{c}_inflation_factor_val"] = np.float64(r["factor"])
        out[f"{c}_lag1_rho_val"] = np.float64(r["lag1_rho_demeaned"])
        out[f"{c}_n_anchors_val"] = np.int64(err.shape[0])
        out[f"{c}_per_record_val"] = json.dumps(r["per_record"], sort_keys=True)
        val_records[c] = list(labels)
        ckpts[c] = blk["head_checkpoint"]
        # the test-derived twin, through the SAME function, from the committed cache
        tc = DR.measured_inflation(c, fast=FAST, source="horizon")
        for b, v in tc["factor_by_bandwidth"].items():
            out[f"{c}_inflation_factor_testcal_L{b}"] = np.float64(v)
        out[f"{c}_inflation_factor_testcal"] = np.float64(tc["factor"])
        out[f"{c}_lag1_rho_testcal"] = np.float64(tc["lag1_rho_demeaned"])
        out[f"{c}_val_over_testcal_factor"] = np.float64(r["factor"] / tc["factor"])
    tcs = DR.measured_inflation("carshift", fast=FAST, source="horizon")
    out["carshift_inflation_factor_testcal"] = np.float64(tcs["factor"])
    for b, v in tcs["factor_by_bandwidth"].items():
        out[f"carshift_inflation_factor_testcal_L{b}"] = np.float64(v)
    out["carshift_uses_car_val"] = np.bool_(True)
    out["horizon_s"] = np.float64(h_wire)
    out["bandwidths"] = np.asarray(BANDS, int)
    out["val_records"] = json.dumps(val_records, sort_keys=True)
    out["head_checkpoints"] = json.dumps(ckpts, sort_keys=True)
    out["testcal_source_cache"] = HORIZON_NAME
    out["testcal_source_sha256"] = _sha(Path(DATA_DIR) / f"{HORIZON_NAME}.npz")
    out["scored_records_excluded"] = json.dumps(
        {c: sorted(CAL.scored_record_ids(c)) for c in CORPORA}, sort_keys=True)
    out["span"] = (
        "VALIDATION records only: ULISS S1_TEST_03 (pedestrian, subject S1) and comma2k19 "
        "D20180729_163717_S04 + S05 (car, lo_rate_gyro validation drive); learned_head "
        f"at the {h_wire:g} s wiring horizon, anchors one window after each "
        "non-overlapping window start. No scored (test or carshift) record enters a _val "
        f"key; _testcal keys are read from {HORIZON_NAME} (the test records)")
    out["definitions"] = json.dumps({
        "{c}_inflation_factor_val_L<b>": "TAPERED (Bartlett/Newey-West) long-run variance "
            "inflation at bandwidth b, from the de-meaned autocorrelation of the head's "
            "whitened signed per-axis errors at the wiring horizon. Pooling: per record, "
            "then the correlations averaged over the validation records (no lag crosses "
            "a record seam). prediction.calibration.inflation_from_per_axis.",
        "{c}_inflation_factor_val": "alias of _val_L<largest bandwidth>; the value a "
            "scored arm applies via dropout.measured_inflation(source='val').",
        "{c}_lag1_rho_val": "lag-1 of the averaged de-meaned autocorrelation.",
        "{c}_inflation_factor_testcal*": "the SAME estimator on 09p_horizon's test-record "
            "arrays (the pre-J5 applied value); a sensitivity key, never applied.",
        "carshift_uses_car_val": "carshift has no hi-rate validation segment; its scored "
            "arms apply the car validation factor. Disclosed.",
        "{c}_learned_head__err_per_axis_m": "(n_anchors, 2) signed per-axis error at the "
            "wiring horizon on the validation records; what measured_inflation reads.",
    }, sort_keys=True)
    return out


def write_prov(d: dict) -> Path:
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "calibration.py",
               here.parent / "prediction" / "dropout.py",
               here.parent / "prediction" / "head.py",
               here.parent / "prediction" / "rungs.py",
               here.parent / "prediction" / "corpora.py",
               here.parent / "prediction" / "scoring.py",
               here.parent / "09p_horizon.py"]
    ck = json.loads(str(d["head_checkpoints"]))
    paths = {Path(DATA_DIR) / n for n in ck.values()} | {HD.backbone_path(fast=FAST)}
    headline = {k: float(d[k]) for k in sorted(d)
                if np.ndim(d[k]) == 0 and np.asarray(d[k]).dtype.kind in "fiub"}
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        "split": {"val_records": json.loads(str(d["val_records"])),
                  "excluded_scored_records": json.loads(str(d["scored_records_excluded"])),
                  "guard": "prediction.calibration.assert_calibration_records"},
        "derived_input": {"cache": f"book/figures/data/{HORIZON_NAME}.npz",
                          "cache_sha256": str(d["testcal_source_sha256"]),
                          "what_for": "the __testcal sensitivity twins only"},
        "model": {"consumed_checkpoints": {p.name: HD.checkpoint_sha256(p)
                                           for p in sorted(paths) if p.exists()},
                  "consumed_checkpoint_weights": {p.name: HD.weight_sha256(p)
                                                  for p in sorted(paths) if p.exists()}},
        "disclosure": ("S1_TEST_03 and D20180729_163717 are the validation records the "
                       "head training stopped on, so the validation value is mildly "
                       "optimistic; neither is a scored record. carshift applies the car "
                       "value (no hi-rate validation segment)."),
        "headline_numbers": headline,
        "is_a_smoke_arm": bool(FAST),
        "source_sha256": {str(p.relative_to(root)): _sha(p) for p in sources if p.exists()},
    }
    prov["emission"] = SC.emission_stamp()
    out = Path(DATA_DIR) / f"{NAME}.prov.json"
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span(NAME, d)
    np.savez(Path(DATA_DIR) / f"{NAME}.npz", **d)
    print(f"wrote {Path(DATA_DIR) / (NAME + '.npz')}")
    print(f"wrote {write_prov(d)}")
    for c in CORPORA:
        print(f"{c:>4}: val factor " + ", ".join(
            f"L{b} {float(d[f'{c}_inflation_factor_val_L{b}']):.3f}" for b in BANDS)
            + f"; lag1 rho {float(d[f'{c}_lag1_rho_val']):.4f} "
              f"(n {int(d[f'{c}_n_anchors_val'])}) | testcal "
            + ", ".join(f"L{b} {float(d[f'{c}_inflation_factor_testcal_L{b}']):.3f}"
                        for b in BANDS)
            + f"; rho {float(d[f'{c}_lag1_rho_testcal']):.4f}")
    if FAST:
        print("SMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
