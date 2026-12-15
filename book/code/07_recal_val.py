"""`07_recal_val` -- Chapter 8's sigma recalibration factor, measured on VALIDATION.

    python3 book/code/07_recal_val.py               # full (07_motion_model.pt)
    NVMT_FAST=1 python3 book/code/07_recal_val.py    # smoke arm (07_motion_model_fast.pt)

WHY THIS FILE EXISTS (RW3-J5; protocol A2 §11.5 item 1, §13 A1)
-----------------------------------------------------------------
Chapter 8's `overconfidence_factor` (`07_window_autocorr`, 20.588 on the full arm) is
computed by `07_learned_model.py` on the TEST subject's windows, and
`07_case_study.py` APPLIES it to the scored `plus_learned_recalibrated_sigma` arm. A
factor fitted on the records it is then scored on flatters that arm. Evaluating
calibration on test stays correct (the 20.6 / 21.8 diagnostics are not defects); only
the APPLIED constant moves to a validation measurement.

This is a NEW non-pinned neighbour (the MP-R14 / MP-R23 precedent): `07_learned_model`
and `07_window_autocorr` are not re-emitted, the checkpoint is not retrained (its
weight digest is unchanged), and the test-derived value is copied here as a hashed
DERIVED INPUT so one cache carries both.

WHAT IS MEASURED
----------------
Same checkpoint (`07_motion_model{,_fast}.pt`, the median seed), same windows
(non-overlapping, `L.EVAL_STRIDE_S`, through the one shared ULISS loader), same
estimator (mean of the 2-dof normalised squared error over 2; still/moving split at
`STILL_SPEED_MS`) -- `prediction.calibration.nsq_over_dof`, which a test pins to
reproduce the committed test value. Only the RECORD changes: S1_TEST_03.

DISCLOSURE: S1_TEST_03 is the validation track the checkpoint's training STOPPED on
(early stopping by validation NLL), so the value is mildly optimistic -- but it is not
the test subject, and no test-split id can reach `calibration.overconfidence_val`.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prediction import calibration as CAL                # noqa: E402
from prediction import head as HD                        # noqa: E402
from prediction import sidecar as SC                     # noqa: E402
from sim import learned_motion as L                      # noqa: E402
from sim.cache import DATA_DIR, require_span             # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
SUFFIX = "_fast" if FAST else ""
NAME = f"07_recal_val{SUFFIX}"
CKPT = f"07_motion_model{SUFFIX}.pt"
TEST_SOURCE = f"07_window_autocorr{SUFFIX}"
VAL_TRACKS = tuple(L.VAL_TRACKS)


def _device():
    """The device `07_learned_model` scored on (MPS when present). On MPS the
    estimator reproduces the committed test factor to ~1e-9 relative; on CPU to
    ~3e-7 (float32 reduction order). Recorded in the cache."""
    try:
        import torch
        if torch.backends.mps.is_available():
            return "mps"
    except Exception:                                       # noqa: BLE001
        pass
    return "cpu"


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def compute() -> dict:
    device = _device()
    model, norm, meta = L.load_checkpoint(DATA_DIR / CKPT, device=device)
    r = CAL.overconfidence_val(model, norm, VAL_TRACKS, device=device)
    zt = np.load(DATA_DIR / f"{TEST_SOURCE}.npz", allow_pickle=True)
    f_test = float(zt["overconfidence_factor"])
    span = (f"ULISS validation track {', '.join(VAL_TRACKS)} (subject S1), "
            f"{r['n_windows']} non-overlapping {L.WINDOW_S:g} s windows at "
            f"{L.EVAL_STRIDE_S:g} s stride, truth clipped to the inertial record. "
            "No test-subject (S2) window enters the measured value; the test-derived "
            f"value is copied from {TEST_SOURCE} as a derived input")
    return {
        "span": span,
        "overconfidence_factor_val": np.float64(r["factor"]),
        # R4.33: the per-regime halves fail in OPPOSITE directions (still is
        # conservative), so they carry the quantity's name, not "overconfidence".
        "nsq_over_dof_val_still": np.float64(r["still"]),
        "nsq_over_dof_val_moving": np.float64(r["moving"]),
        "nsq_mean_val": np.float64(r["nsq_mean"]),
        "nsq_dof": np.int64(2),
        "n_windows_val": np.int64(r["n_windows"]),
        "n_windows_val_still": np.int64(r["n_still"]),
        "n_windows_val_moving": np.int64(r["n_moving"]),
        "overconfidence_factor_test": np.float64(f_test),
        "overconfidence_factor_test_source": f"{TEST_SOURCE}.npz:overconfidence_factor",
        "overconfidence_factor_test_source_sha256": _sha(DATA_DIR / f"{TEST_SOURCE}.npz"),
        "val_over_test_factor": np.float64(r["factor"] / f_test),
        "val_tracks": np.asarray(VAL_TRACKS),
        "test_tracks_excluded": np.asarray(sorted(CAL.scored_record_ids("ped"))),
        "checkpoint": CKPT,
        "checkpoint_sha256": _sha(DATA_DIR / CKPT),
        "checkpoint_weight_sha256": HD.weight_sha256(DATA_DIR / CKPT),
        "checkpoint_seed": np.int64(int(meta["seed"])),
        "checkpoint_val_tracks": np.asarray(meta["val_tracks"]),
        "still_speed_ms": np.float64(CAL.MET.STILL_SPEED_MS),
        "window_s": np.float64(L.WINDOW_S),
        "stride_s": np.float64(L.EVAL_STRIDE_S),
        "device": device,
        "definitions": json.dumps({
            "overconfidence_factor_val": "mean over validation windows of "
                "sum_axes((pred - true)/sigma)^2, divided by 2 dof; pred and true in the "
                "truth frame, sigma the model's per-axis 1-sigma. The estimator of "
                "07_learned_model (l.777-781), via prediction.calibration.nsq_over_dof. "
                "Pooling: one value over all windows of the validation track.",
            "nsq_over_dof_val_still": "the same mean restricted to windows whose true "
                "speed is below still_speed_ms; above 1 = over-confident, below 1 = "
                "conservative. Partitions the pooled value with _moving.",
            "nsq_over_dof_val_moving": "the complement of _still.",
            "overconfidence_factor_test": "COPIED, not recomputed: 07_window_autocorr's "
                "overconfidence_factor, measured on the TEST subject S2. After RW3-J5 "
                "it is a sensitivity value (`__testcal`) and is never applied to a "
                "scored arm.",
            "val_over_test_factor": "overconfidence_factor_val / "
                "overconfidence_factor_test.",
        }, sort_keys=True),
    }


def write_prov(d: dict) -> Path:
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "calibration.py",
               here.parent / "sim" / "learned_motion.py", here.parent / "sim" / "metrics.py"]
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        "split": {"calibration_records": [str(x) for x in d["val_tracks"]],
                  "excluded_scored_records": [str(x) for x in d["test_tracks_excluded"]],
                  "guard": "prediction.calibration.assert_calibration_records raises "
                           "CalibrationLeak on any scored id"},
        "derived_input": {
            "cache": f"book/figures/data/{TEST_SOURCE}.npz",
            "cache_sha256": str(d["overconfidence_factor_test_source_sha256"]),
            "key": "overconfidence_factor",
            "what_for": "the test-derived twin, published beside the validation value "
                        "as a sensitivity key; not applied to any scored arm."},
        "model": {"consumed_checkpoints": {str(d["checkpoint"]):
                                           str(d["checkpoint_sha256"])},
                  "consumed_checkpoint_weights": {str(d["checkpoint"]):
                                                  str(d["checkpoint_weight_sha256"])},
                  "seed": int(d["checkpoint_seed"]),
                  "not_retrained": "RW3-J5 is a recalibration only; the weight digest "
                                   "is the committed one."},
        "disclosure": "S1_TEST_03 is the validation track the checkpoint's training "
                      "stopped on, so the value is mildly optimistic; it is not test.",
        "headline_numbers": {k: (float(d[k]) if np.ndim(d[k]) == 0 and
                                 np.asarray(d[k]).dtype.kind in "fiu" else None)
                             for k in ("overconfidence_factor_val",
                                       "nsq_over_dof_val_still", "nsq_over_dof_val_moving",
                                       "overconfidence_factor_test", "val_over_test_factor",
                                       "n_windows_val", "n_windows_val_still",
                                       "n_windows_val_moving")},
        "is_a_smoke_arm": bool(FAST),
        "source_sha256": {str(p.relative_to(root)): _sha(p) for p in sources if p.exists()},
        "rounding": "round half-up at print; never truncate",
    }
    prov["emission"] = SC.emission_stamp()
    out = Path(DATA_DIR) / f"{NAME}.prov.json"
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span(NAME, d)
    np.savez(DATA_DIR / f"07_recal_val{SUFFIX}.npz", **d)
    print(f"wrote {DATA_DIR / (NAME + '.npz')}")
    print(f"wrote {write_prov(d)}")
    print(f"overconfidence_factor_val  {float(d['overconfidence_factor_val']):.4f} "
          f"(n {int(d['n_windows_val'])}; still {float(d['nsq_over_dof_val_still']):.4f} "
          f"n {int(d['n_windows_val_still'])}, moving "
          f"{float(d['nsq_over_dof_val_moving']):.4f} n {int(d['n_windows_val_moving'])})")
    print(f"overconfidence_factor_test {float(d['overconfidence_factor_test']):.4f} "
          f"(derived input, sensitivity only); val/test "
          f"{float(d['val_over_test_factor']):.4f}; device {d['device']}")
    if FAST:
        print("SMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
