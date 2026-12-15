"""Run sim's own internal reproducibility self-test (fixed-seed recovered-vs-
injected checks for every synthetic scenario) as a subprocess, so a failure
there shows up as a normal pytest failure with full self-test output."""
import subprocess
import sys


def test_sim_selftest_passes():
    result = subprocess.run(
        [sys.executable, "-m", "sim.selftest"],
        capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, (
        f"sim.selftest failed (exit {result.returncode}):\n"
        f"--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}"
    )
    assert "SELF-TEST PASSED" in result.stdout
