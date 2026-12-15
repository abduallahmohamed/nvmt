"""Ch11 (production assessment) -- the BROAD trial POPULATION, as a population.

Ch3 (`sec:af-benchmark`) uses BROAD to RANK attitude filters, and for that it
picks a clean subset: 13 undisturbed trials for the table, 9 disturbed trials as
a stress class. Ch11 asks a different question of the same corpus -- *what does
the whole population look like, and how far is its tail from the subset we were
proud of?* -- so it runs **all 39 trials** and keeps the split, the disturbance
KIND, and the magnet DOSE as first-class labels.

Nothing here re-implements an estimator or an error metric. The filters come from
`sim.attitude` (the book's own) plus library VQF, and the error decomposition is
imported from Ch3's harness (`03_attitude_benchmark.broad_errors_deg`) so that a
Ch11 number and a Ch3 number are the same quantity by construction, not by
agreement. One writer per artifact: this module owns only the POPULATION.

Dataset: BROAD (Laidig, Caruso, Cereatti, Seel 2021), doi:10.3390/data6070072,
CC-BY-4.0. myon aktos-t 9-axis IMU at 2000/7 = 285.714 Hz against OptiTrack.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent                    # book/code
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from sim.loaders.broad import TRIALS      # noqa: E402
from sim.loaders import load_broad_trial, fetch_broad_trial   # noqa: E402


# --------------------------------------------------------------------------
# the split, derived MECHANICALLY from the loader's own trial list
# --------------------------------------------------------------------------
# BROAD names every trial `<NN>_<undisturbed|disturbed>_<what>`; we read the
# class out of the name rather than hand-listing it, so the counts are a
# consequence of the dataset and not of our transcription (counting-is-a-claim).
UNDISTURBED = [t for t in TRIALS if "_undisturbed_" in t]
DISTURBED = [t for t in TRIALS if "_disturbed_" in t]
ALL_TRIALS = UNDISTURBED + DISTURBED

assert len(TRIALS) == 39, f"BROAD trial list changed: {len(TRIALS)}"
assert len(UNDISTURBED) == 23 and len(DISTURBED) == 16, (
    f"split changed: {len(UNDISTURBED)} undisturbed / {len(DISTURBED)} disturbed")
assert set(ALL_TRIALS) == set(TRIALS), "a trial is in neither class"

# The dose-graded arm: a magnet physically attached to the device at a stated
# distance. This is the measured stand-in for the chapter's cold open (a user
# storing the device in a metal pen case) -- a real physical insult, graded.
MAGNET_DOSE_CM = {
    "32_disturbed_attached_magnet_1cm": 1.0,
    "33_disturbed_attached_magnet_2cm": 2.0,
    "34_disturbed_attached_magnet_3cm": 3.0,
    "35_disturbed_attached_magnet_4cm": 4.0,
    "36_disturbed_attached_magnet_5cm": 5.0,
}
MAGNET_LADDER = [t for t, _ in sorted(MAGNET_DOSE_CM.items(), key=lambda kv: kv[1])]
assert all(t in DISTURBED for t in MAGNET_LADDER)

# Ch3's own two subsets, recorded here ONLY so Ch11 can state what it adds.
# Source: book/code/03_attitude_benchmark.py (UNDISTURBED / DISTURBED lists).
CH3_UNDISTURBED_N = 13
CH3_DISTURBED_N = 9


def disturbance_kind(trial: str) -> str:
    """Coarse kind label used for the per-kind breakdown. 'none' = undisturbed."""
    if "_undisturbed_" in trial:
        return "none"
    for kind in ("tapping", "phone_vibration", "stationary_magnet",
                 "attached_magnet", "office", "mixed"):
        if kind in trial:
            return kind
    raise ValueError(f"unclassified disturbed trial: {trial}")


KINDS = ["none", "tapping", "phone_vibration", "stationary_magnet",
         "attached_magnet", "office", "mixed"]
# every disturbed trial must land in exactly one kind
assert sorted({disturbance_kind(t) for t in DISTURBED}) == sorted(
    [k for k in KINDS if k != "none"])


def load(trial: str):
    """Fetch (if needed) and load one BROAD trial.

    Returns `(gyro, accel, mag, movement_mask, opt_quat_wxyz, fs_hz)`, all on the
    trial's single shared clock (BROAD ships one synchronized record per trial, so
    there is no cross-stream offset to name here). `movement_mask` is BROAD's own
    `movement` flag: the samples the dataset says to SCORE. Outside it the optical
    quaternion may be NaN, so every statistic in Ch11 is computed on the movement
    phase unless it explicitly says otherwise.
    """
    fetch_broad_trial(trial)
    s = load_broad_trial(trial)
    return (np.ascontiguousarray(s.gyro), np.ascontiguousarray(s.accel),
            np.ascontiguousarray(s.mag), s.truth["movement"].astype(bool),
            s.truth["opt_quat_wxyz"], float(s.fs_hz))


def _ch3_harness():
    """Import Ch3's benchmark harness as a module (its filename starts with a
    digit, so a plain `import` will not do). Ch11 borrows its error metric and
    nothing else -- the ONE definition of attitude error in this book."""
    path = CODE_DIR / "03_attitude_benchmark.py"
    spec = importlib.util.spec_from_file_location("ch3_attitude_benchmark", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ch3_attitude_benchmark"] = mod
    spec.loader.exec_module(mod)
    return mod


_CH3 = None


def broad_errors_deg(imu_quat, opt_quat, movement):
    """Ch3's BROAD error decomposition (total / heading / inclination, degrees,
    constant heading offset aligned out). Imported, never re-derived."""
    global _CH3
    if _CH3 is None:
        _CH3 = _ch3_harness()
    return _CH3.broad_errors_deg(imu_quat, opt_quat, movement)


# THE SPAN CLAUSE IS A PARAMETER, because it is not the same for every consumer.
# `11_lab_vs_field` scores attitude THROUGH the movement mask (`broad_errors_deg(q,
# opt, mv)`), so the mask clause is true of it. `11_notruth_metrics` does not: its 26
# truth-free rungs read the WHOLE session, and it inherited this text anyway -- the
# cache asserted a span the computation never used (Sable, 2026-08-22: 0.28621508
# whole-session against 0.50749592 masked on the same rung). A shared span string is a
# shared CLAIM, and a claim that is true of one caller is not thereby true of the next.
MASKED_SPAN_CLAUSE = ("Per-trial statistics are computed over BROAD's own `movement` "
                      "mask (the samples the dataset says to score), after Ch3's "
                      "constant-heading-offset alignment.")


def span_text(scored_over):
    """The BROAD population span, with the caller declaring WHAT IT SCORED OVER.

    `scored_over` is required and has no default on purpose: the next consumer has to
    say which samples its numbers cover rather than inheriting someone else's answer.
    """
    return (
        "BROAD (Laidig 2021, CC-BY-4.0), ALL 39 trials: 23 undisturbed + 16 disturbed, "
        "classified from the trial name, none unaccounted. "
        + scored_over.strip() + " Ch3 sec:af-benchmark "
        f"scored a SUBSET of the same corpus ({CH3_UNDISTURBED_N} undisturbed / "
        f"{CH3_DISTURBED_N} disturbed); Ch11 numbers are NOT comparable to Ch3 numbers "
        "trial-for-trial without re-reading which trials each covered."
    )


# Kept as a name so the two consumers whose numbers ARE masked keep a byte-identical
# span (no re-emission owed for a change that does not describe them).
SPAN_TEXT = span_text(MASKED_SPAN_CLAUSE)


if __name__ == "__main__":
    print(f"BROAD population: {len(ALL_TRIALS)} trials "
          f"= {len(UNDISTURBED)} undisturbed + {len(DISTURBED)} disturbed")
    for k in KINDS:
        ts = [t for t in ALL_TRIALS if disturbance_kind(t) == k]
        print(f"  {k:20s} {len(ts):2d}")
    print(f"magnet ladder: {[MAGNET_DOSE_CM[t] for t in MAGNET_LADDER]} cm")
