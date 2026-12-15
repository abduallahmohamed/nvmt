#!/usr/bin/env python3
"""Ch11 sec:pa-telemetry -- one real recorded session, reduced to one telemetry record.

    python3 book/code/ch11/11_telemetry_session.py [trial-name]

What it does, end to end, on a real trial from the magnetic-disturbance corpus (BROAD,
Laidig et al. 2021, CC-BY-4.0):

  1. loads the trial (gyroscope, accelerometer, magnetometer, and the optical
     quaternion, which is loaded ONLY to be withheld);
  2. runs the book's own attitude filter (`sim.attitude.MEKF`) exactly as a device
     would, with no reference of any kind;
  3. reduces the session to ONE `SessionRecord` through `sim.telemetry`, which is the
     module that enforces the truth-free restriction in its API;
  4. proves the restriction behaviourally: it corrupts the optical truth to NaN and
     asserts the record is byte-identical (`sim.telemetry.leak_test`);
  5. prints the record with its byte budget, and runs the same reduction over a clean
     trial and a magnet-disturbed trial side by side, so the reader can see which
     fields move.

EMITS NO CACHE. This script is a demonstration, not an experiment: the published Ch11
caches are emitted by 11_lab_vs_field.py / 11_notruth_metrics.py / 11_aging.py /
11_data_card.py and this file deliberately does not become a second writer of any of
them. Everything printed here is recomputed from the corpus on the spot.

Determinism: the reduction contains no randomness. `SEED` is used only where a
statistic genuinely resamples (`sim.telemetry.fleet_report`'s bootstrap).

License: MIT, with the rest of book/code/.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
for p in (str(CODE_DIR), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from sim import telemetry as tel                      # noqa: E402
import broad_population as pop                        # noqa: E402


def _instrumented_mekf():
    """Borrow `InstrumentedMEKF` from the Ch11 experiment emitter.

    The emitter's filename starts with a digit, so it is deliberately not an
    importable module (see book/code/pyproject.toml). Loading it by path is how a
    demonstration reuses the ONE instrumented filter in the book instead of becoming
    a second implementation of it. That class subclasses `sim.attitude.MEKF`,
    recomputes only the innovation and its covariance, and delegates the state update
    to the parent, with a test proving its quaternion stream is bit-identical to the
    shipped filter.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ch11_notruth_metrics", HERE / "11_notruth_metrics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.InstrumentedMEKF


SEED = tel.SEED
CLEAN_TRIAL = "01_undisturbed_slow_rotation_A"
MAGNET_TRIAL = "32_disturbed_attached_magnet_1cm"


def session_from_trial(trial, *, hw_revision=1, device_age_days=30.0,
                       dataset_version=2):
    """Load one trial and build the inputs a shipped device would have.

    Note what is NOT passed on: the optical quaternion is loaded (it is in the file)
    and never reaches `SessionInputs`, because `SessionInputs` has no parameter that
    could hold it.
    """
    gyr, acc, mag, movement, opt_quat, fs = pop.load(trial)
    filt = _instrumented_mekf()()
    quat = filt.run(gyr, acc, mag, fs)
    inp = tel.SessionInputs(
        gyr=gyr, acc=acc, mag=mag, fs=fs, quat=quat,
        # the estimator's own consistency stream, recovered from the filter itself
        mag_nis=np.asarray(filt.mag_nis_, float),
        acc_nis=np.asarray(filt.acc_nis_, float),
        # A real device also has these; the corpus does not ship them, so they are
        # left None and the record reports them as missing rather than as zero.
        # It has no precision tiers either: this corpus is attitude-only, with no
        # position at all, so the outcome family is honestly empty here.
        gyro_bias_dps=None, accel_bias_mg=None, hard_iron_uT=None,
        tier_codes=None, coast_mask=None,
        configured_fs=fs, n_expected_samples=len(gyr),
        fw_build=20260822, hw_revision=hw_revision, model_version=1,
        dataset_version=dataset_version, device_age_days=device_age_days,
        end_reason="normal",
    )
    return inp, opt_quat


def main():
    trial = sys.argv[1] if len(sys.argv) > 1 else MAGNET_TRIAL

    print("=" * 78)
    print("ONE SESSION, REDUCED TO WHAT MAY LEAVE THE DEVICE")
    print("=" * 78)
    print(f"trial            : {trial}")

    inp, opt_quat = session_from_trial(trial)
    rec = tel.build_session_record(inp)

    print(f"samples          : {len(inp.gyr)} at {inp.fs:.2f} Hz "
          f"({len(inp.gyr) / inp.fs:.1f} s)")
    print()
    fam = tel.schema_by_family()
    for family in ("identity", "session", "outcome", "consistency", "health",
                   "crosscheck", "covariate"):
        print(f"--- {family} " + "-" * (68 - len(family)))
        for spec in fam[family]:
            v = rec[spec.name]
            shown = "NOT REPORTED" if v is None else (
                v if isinstance(v, str) else f"{v:g}")
            print(f"  {spec.name:<32} {str(shown):>14}  {spec.unit}")
    print()

    # --- the restriction, proved rather than asserted -----------------------
    tel.leak_test(inp, opt_quat)
    print("leak test        : PASS (record byte-identical with the optical truth "
          "corrupted to NaN)")
    try:
        tel.build_session_record(inp, truth=opt_quat)
        raise AssertionError("the API guard did not fire")
    except tel.TruthLeak as e:
        print(f"api guard        : PASS ({str(e).split('.')[0]})")

    # --- the budget --------------------------------------------------------
    b = tel.byte_budget()
    print()
    print("--- byte budget " + "-" * 62)
    print(f"  fields                      {b['n_fields']}")
    print(f"  payload                     {b['payload_bytes']} B")
    print(f"  per session (with header)   {b['bytes_per_session']} B")
    for k, v in sorted(b["per_family_bytes"].items(), key=lambda kv: -kv[1]):
        print(f"    {k:<26} {v} B")
    print(f"  per device per day          {b['bytes_per_device_per_day']:.0f} B"
          f"   ({b['sessions_per_day']:g} sessions/day, assumed)")
    print(f"  per device per year         "
          f"{b['bytes_per_device_per_year'] / 1024:.1f} KiB")

    # --- clean against disturbed ------------------------------------------
    print()
    print("--- the same reduction on a clean trial and a magnet trial " + "-" * 19)
    inp_c, _ = session_from_trial(CLEAN_TRIAL, hw_revision=1)
    inp_m, _ = session_from_trial(MAGNET_TRIAL, hw_revision=2)
    rec_c = tel.build_session_record(inp_c)
    rec_m = tel.build_session_record(inp_m)
    watch = ["magnorm_gate_rate", "mag_nis_p50", "mag_nis_p90",
             "mag_correction_p50_deg", "mag_correction_p90_deg",
             "acc_correction_p90_deg", "still_fraction", "gyro_norm_p99_rad_s",
             "xc_magnorm_vs_dip_disagree", "xc_gravity_at_rest_dev_mps2"]
    print(f"  {'field':<32}{'clean':>12}{'magnet 1 cm':>14}")
    for k in watch:
        a, c = rec_c[k], rec_m[k]
        fmt = lambda v: "n/a" if v is None else f"{v:g}"    # noqa: E731
        print(f"  {k:<32}{fmt(a):>12}{fmt(c):>14}")
    print()
    print("  Read the covariate row (gyro_norm_p99_rad_s) before reading any of the")
    print("  others: two sessions that were moved differently are not comparable on a")
    print("  health field, and that row is what tells you so. Ch11 measured this rung's")
    print("  Spearman correlation with hidden error at 0.61 and its detection rate at")
    print("  0.00, which is why it ships as a covariate and never as a health signal.")
    print()
    print("  This is TWO sessions. It is an illustration of the reduction, not a")
    print("  measurement of anything: no percentile, no population, no claim. The")
    print("  measured version over all 39 trials is 11_notruth_metrics.py.")


if __name__ == "__main__":
    main()
