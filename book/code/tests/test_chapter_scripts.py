"""Run every Ch1 chapter script end-to-end in NVMT_FAST=1 (short smoke-test)
mode and check:
  1. it exits cleanly (return code 0),
  2. it produces its documented cached data-origin files
     (book/figures/data/<name>_fast.npz, per STYLEGUIDE's cached-origins
     convention -- see sim/cache.py),
  3. re-running it (same seed, same fast mode) is deterministic: the cached
     arrays it reads back are numerically identical to what a fresh run just
     produced.

These scripts primarily read REAL data from the small, already-committed
caches under book/figures/data/ (see README "Fetching datasets") rather than
requiring multi-GB raw dataset downloads, so this suite runs offline.

They also WRITE. Every script here ends by emitting its `_fast` cache, so until
2026-07-29 running this file re-published sixteen committed caches into
book/figures/data/ as a side effect of `pytest` -- which is how two Ch7/Ch8 caches
changed under a fix without anyone publishing them. The scripts now run against a
per-session COPY of the data directory (`NVMT_DATA_DIR`), and
`test_smoke_run_does_not_write_into_the_committed_data_dir` gates the property
directly rather than trusting the redirect to stay wired up.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

CODE_DIR = Path(__file__).resolve().parent.parent
FIGDATA = CODE_DIR.parent / "figures" / "data"


def _publishable_names():
    """Every file the scripts in this module publish: their declared caches and the
    provenance sidecar each one writes beside it."""
    names = set()
    for _, cache_files in SCRIPTS_AND_CACHES:
        for c in cache_files:
            names.add(c)
            names.add(c.replace(".npz", ".prov.json"))
    return names


def _publishable_state(path):
    """Size and modification time of exactly those files, which is enough to catch a
    write without hashing 47 MB twice.

    Scoped to the publishable set on purpose. A whole-directory snapshot is the obvious
    formulation and it is FLAKY here: this book is written by parallel agents, and an
    unrelated one emitting a Ch9 cache mid-session failed this test once for something
    it was never meant to police. The property being gated is "these scripts did not
    publish", not "nobody touched the directory".
    """
    return {n: (p.stat().st_size, p.stat().st_mtime_ns)
            for n in _publishable_names() if (p := path / n).is_file()}


@pytest.fixture(scope="session")
def data_sandbox(tmp_path_factory):
    """A writable COPY of book/figures/data for the emitters to publish into.

    A copy, not a tree of symlinks: `np.savez` and `Path.write_text` both follow a
    symlink and would write straight through into the committed file, which is the
    exact failure this fixture exists to prevent. The directory is ~47 MB, so the
    copy costs less than the first script run.
    """
    sandbox = tmp_path_factory.mktemp("figdata")
    shutil.copytree(FIGDATA, sandbox, dirs_exist_ok=True)
    return sandbox

SCRIPTS_AND_CACHES = [
    ("01_noise_budget.py", ["01_noise_budget_synthetic_fast.npz", "01_gyro_drift_fast.npz"]),
    ("01_accel_calibration.py", ["01_accel_sixpos_fast.npz", "01_accel_sixpos_fit_fast.npz"]),
    ("01_gyro_calibration.py", ["01_gyro_ratecal_fast.npz"]),
    ("01_mag_calibration.py", ["01_mag_ellipsoid_fast.npz"]),
    ("01_psd_walk_drive.py", ["01_psd_walk_drive_fast.npz"]),
    ("01_aliasing_demo.py", ["01_aliasing_demo_fast.npz"]),
    ("01_case_study_thermal.py", ["01_case_study_thermal_loop_fast.npz"]),
    ("01_accel_signals.py", ["01_accel_signals_fast.npz"]),
    ("01_gyro_signals.py", ["01_gyro_signals_fast.npz"]),
    ("01_mag_signals.py", ["01_mag_signals_fast.npz"]),
    ("01_bias_temp_hysteresis.py", ["01_bias_temp_hysteresis_accel_fast.npz",
                                    "01_bias_temp_hysteresis_gyro_fast.npz"]),
    ("01_mag_heading_degradation.py", ["01_mag_heading_degradation_fast.npz"]),
    ("01_mag_bias_temp.py", ["01_mag_bias_temp_fast.npz"]),
    ("01_first_contact_atrest.py", ["01_first_contact_atrest_fast.npz"]),
    ("02_mag_online_calibration.py", ["02_online_convergence_fast.npz",
                                      "02_bias_vs_transient_fast.npz",
                                      "02_seed_sweep_fast.npz"]),
    ("02_imu_online_calibration.py", ["02_gyro_stillness_fast.npz",
                                      "02_accel_magnitude_fast.npz"]),
    ("02_gyromag_duality.py", ["02_gyromag_duality_fast.npz"]),
    ("03_attitude_benchmark.py", ["03_benchmark_fast.npz"]),
    ("03_attitude_pipeline.py", ["03_case_study_fast.npz"]),
    ("03_af_figures.py", ["03_6dof_9dof_fast.npz", "03_disturbance_rejection_fast.npz",
                          "03_coldstart_fast.npz"]),
    ("03_practical.py", ["03_practical_fast.npz"]),
    ("04_transients.py", ["04_transients_fast.npz"]),
    ("04_vibration_psd.py", ["04_vibration_psd_fast.npz"]),
    ("04_clipping.py", ["04_clipping_fast.npz"]),
    ("04_stress.py", ["04_stress_fast.npz"]),
    ("04_case_study.py", ["04_case_study_fast.npz"]),
    ("05_case_study.py", ["05_case_study_fast.npz"]),
    ("05_pseudorange_solve.py", ["05_pseudorange_solve.npz"]),   # one arm by design
    ("05_nongaussian_signed_data.py", ["05_nongaussian_signed_fast.npz"]),
    ("06_tracker_benchmark.py", ["06_benchmark_fast.npz"]),
    ("06_ot_figures.py", ["06_predict_update_timing_fast.npz", "06_preintegration_fast.npz",
                          "06_frames_precision_fast.npz", "06_coldstart_fast.npz",
                          "06_metrics_fast.npz"]),
    ("06_outage_gating.py", ["06_gating_fast.npz", "06_outage_fast.npz"]),
    ("06_baro_data.py", ["06_baro_synthetic_fast.npz"]),
    ("06_baro.py", ["06_baro_fast.npz"]),
    ("07_r_sweep.py", ["07_r_sweep_fast.npz"]),
    ("07_case_study.py", ["07_case_study_fast.npz"]),
    # Ch10 scripts live in a SUBDIRECTORY (`book/code/ch10/`, CH10-R1) rather than flat
    # like Ch1-Ch9; `CODE_DIR / name` handles the relative path unchanged.
    ("ch10/10_init_sweep.py", ["10_init_sweep_fast.npz"]),
    ("ch10/10_canyon_visibility.py", ["10_canyon_visibility_fast.npz",
                                     "10_visibility_fast.npz"]),
    ("ch10/10_declination.py", ["10_declination_fast.npz"]),
    ("ch10/10_boot_window.py", ["10_boot_window_fast.npz"]),
    ("09_methods.py", ["09_methods_fast.npz"]),
    ("ch11/11_drift_detection.py", ["11_drift_detection_fast.npz"]),
    ("ch11/11_shift.py", ["11_shift_fast.npz"]),
]

# Scripts that need the deep-learning stack. The case study only LOADS the committed
# checkpoint (it trains nothing, CH7-R4.22), but building the network to load weights
# into still imports torch, so the entry skips rather than fails where torch is absent.
NEEDS_TORCH = {"07_case_study.py"}


# Per-script wall-clock budget for the smoke run. 180 s covers every emitter that does
# its work in-process. `09_methods.py` does not: it is a BENCHMARK whose peak-RSS arm
# spawns a fresh interpreter per configuration plus a matched baseline child, so most of
# its wall time is process startup and it runs at ~70 % CPU even alone. Measured on this
# machine its fast arm takes ~230 s standalone and more under a loaded suite, so the
# 180 s budget was failing it for being a benchmark rather than for being wrong. The
# override is per script and stated here rather than raising the global budget, which
# would hide a genuine slowdown in the other seventeen.
RUN_TIMEOUT_S = 180
RUN_TIMEOUT_OVERRIDE_S = {
    "09_methods.py": 600,
    # These two were added when the determinism test started DELETING caches before
    # each run (2026-08-26). Before that it re-read files nothing had recomputed, so
    # the "run" was nearly free and 180 s was ample; now each of these does its real
    # fast-arm work TWICE. Measured standalone under this runner: 06_outage_gating
    # ~65 s per arm and ~162 s for the full arm, 10_init_sweep comparable, and both
    # exceed 180 s under a loaded suite. The budget was sized for a test that did no
    # work; making the test real is what made these honest costs visible.
    "06_outage_gating.py": 600,
    "ch10/10_init_sweep.py": 600,
}


def _run(script_name, data_dir):
    env = dict(os.environ)
    env["NVMT_FAST"] = "1"
    env["NVMT_DATA_DIR"] = str(data_dir)      # publish into the sandbox, never into the repo
    return subprocess.run(
        [sys.executable, str(CODE_DIR / script_name)],
        capture_output=True, text=True, env=env,
        timeout=RUN_TIMEOUT_OVERRIDE_S.get(script_name, RUN_TIMEOUT_S),
    )


def test_smoke_run_does_not_write_into_the_committed_data_dir(data_sandbox):
    """The property that matters, gated directly. `07_r_sweep.py` is a known writer, so
    if the redirect ever comes unwired this fails immediately instead of a committed
    cache changing under a `pytest` run (which is exactly what happened on 2026-07-29)."""
    before = _publishable_state(FIGDATA)
    assert "07_r_sweep_fast.npz" in before, "the file this test watches for is missing"
    result = _run("07_r_sweep.py", data_sandbox)
    assert result.returncode == 0, result.stderr
    assert (data_sandbox / "07_r_sweep_fast.npz").exists(), "the emitter wrote somewhere else"
    after = _publishable_state(FIGDATA)
    touched = sorted({k for k in set(before) | set(after)
                      if before.get(k) != after.get(k)})
    assert not touched, (
        f"a smoke-test run modified book/figures/data/: {touched} -- caches are "
        "published deliberately, never as a side effect of running the tests")


@pytest.mark.parametrize("script_name,cache_files", SCRIPTS_AND_CACHES)
def test_chapter_script_runs_clean(script_name, cache_files, data_sandbox):
    if script_name in NEEDS_TORCH:
        pytest.importorskip("torch")
    result = _run(script_name, data_sandbox)
    assert result.returncode == 0, (
        f"{script_name} failed (exit {result.returncode}):\n"
        f"--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}"
    )
    assert "Done" in result.stdout
    for cache_file in cache_files:
        assert (data_sandbox / cache_file).exists(), f"{script_name} did not produce {cache_file}"


@pytest.mark.parametrize("script_name,cache_files", SCRIPTS_AND_CACHES)
def test_chapter_script_is_deterministic(script_name, cache_files, data_sandbox):
    """Two runs of the same (fixed-seed, fast-mode) script must agree exactly
    on their cached numeric arrays -- the whole point of a fixed seed."""
    if script_name in NEEDS_TORCH:
        pytest.importorskip("torch")

    # THE TEST ONLY MEANS SOMETHING IF THE SCRIPT ACTUALLY RECOMPUTES. `cache()` keys on
    # file EXISTENCE, and the sandbox is seeded with the committed caches -- so until
    # 2026-08-26 both "runs" returned the same untouched files and this compared every
    # cache to ITSELF. It could not have failed.
    #
    # The fix is DELETING this script's own declared outputs, not setting
    # BOOK_REFRESH_DATA=1. The global flag also forces REAL-DATA re-imports, and two Ch1
    # emitters die under it demanding a 5 GB download -- measured, not feared. Deleting
    # exactly the declared cache_files recomputes what this script owns and leaves the
    # real-data caches it merely READS in place.
    def _force_recompute():
        for cache_file in cache_files:
            (data_sandbox / cache_file).unlink(missing_ok=True)

    _force_recompute()
    _run(script_name, data_sandbox)
    for cache_file in cache_files:
        assert (data_sandbox / cache_file).is_file(), (
            f"{script_name} did not RE-CREATE {cache_file} after it was deleted. A cache "
            f"that only survives by already existing has never been through its gates.")
    snapshot_1 = {}
    for cache_file in cache_files:
        with np.load(data_sandbox / cache_file, allow_pickle=True) as z:
            snapshot_1[cache_file] = {k: np.array(z[k]) for k in z.files}

    _force_recompute()
    _run(script_name, data_sandbox)
    for cache_file in cache_files:
        with np.load(data_sandbox / cache_file, allow_pickle=True) as z:
            # A cache may DECLARE keys that cannot be bit-identical -- wall-clock
            # timings and peak memory are measurements of the machine, not of the
            # computation, and a benchmark that reported identical milliseconds twice
            # would be reporting a constant rather than a measurement. The declaration
            # lives in the cache (`nondeterministic_keys`) rather than in a list here,
            # so the emitter that introduces such a key is the thing that has to admit
            # it, and every OTHER key in that same cache stays gated.
            declared = set()
            if "nondeterministic_keys" in z.files:
                declared = {str(x) for x in np.atleast_1d(z["nondeterministic_keys"])}
            for key, before in snapshot_1[cache_file].items():
                if key in declared:
                    continue
                after = np.array(z[key])
                if before.dtype.kind in "fciu" and after.dtype.kind in "fciu":
                    assert np.array_equal(before, after, equal_nan=True), (
                        f"{script_name}:{cache_file}:{key} changed between two runs "
                        "with the same seed -- reproducibility is broken")


def test_every_suite_run_script_honours_the_data_dir_redirect():
    """STATIC GATE: a script this suite RUNS may not write to a hard-coded data dir.

    THE REDIRECT IS ONLY AS WIDE AS ITS NARROWEST WRITER, and on 2026-08-25 it was
    narrower than the cache module beside it: `sim/cache.py` honours `NVMT_DATA_DIR`
    while thirty chapter scripts defined `FIGDATA = HERE.parent / "figures" / "data"`
    and wrote their CSVs and sidecars straight into the committed directory on every
    `pytest` run. `book/figures/data/01_mag_calibration_table.csv` drifted twice that
    way before anyone traced it.

    THE RUNTIME GUARD COULD NOT SEE IT, which is why this one is static.
    `_publishable_names()` builds its watched set from the caches each script
    DECLARES, so a file nobody declared -- that CSV -- was invisible to it, and the
    guard watched one script that happened to use `sim.cache` and passed. A source
    check has no such blind spot: it does not depend on which files a run happens to
    touch, and it cannot be made flaky by a parallel agent emitting a cache.

    A READ dir is exempt and must be: `IN_DIR` names the committed origins a script
    reads and must NOT follow the redirect, or a redirected run would read an empty
    sandbox and silently compute on nothing.
    """
    offenders = []
    for script_name, _ in SCRIPTS_AND_CACHES:
        src = (CODE_DIR / script_name).read_text()
        for m in re.finditer(r'^\s*(\w+)\s*=\s*[\w.]+\s*/\s*"figures"\s*/\s*"data"',
                             src, re.M):
            name = m.group(1)
            if name == "IN_DIR":
                continue                      # a read dir, deliberately not redirected
            if "NVMT_DATA_DIR" not in src:
                offenders.append(f"{script_name}:{name}")
    assert not offenders, (
        "these scripts define a WRITE-target data directory that ignores "
        f"NVMT_DATA_DIR, so a pytest run publishes into the committed tree: "
        f"{offenders}. Use `Path(os.environ.get('NVMT_DATA_DIR') or ...)`, as "
        "sim/cache.py does.")
