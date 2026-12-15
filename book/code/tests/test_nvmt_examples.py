"""Every example runs as a user would run it, and prints what it promises."""
import os
import subprocess
import sys

import pytest

from nvmt_data import CODE

EX = CODE / "examples"
SAYS = {"all_setups": "orientation_6axis", "car_drive": "car_gps_wheels", "which_way": "magnetic north",
        "changing_rates": "coasting", "your_own_device": "heading", "compare_options": "nvmt options",
        "live_stream": "flags"}


def run(name, *args):
    env = {**os.environ, "PYTHONPATH": str(CODE)}
    r = subprocess.run([sys.executable, "-W", "error::RuntimeWarning", str(EX / f"{name}.py"), *args], env=env,
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout


@pytest.mark.parametrize("name", list(SAYS))
def test_example(name):
    out = run(name, *(["--speed", "0"] if name == "live_stream" else []))
    assert SAYS[name] in out and "nan" not in out


def test_samples_are_small_and_name_their_source():
    text = (EX / "data" / "SOURCE.txt").read_text()
    for family, licence in (("uliss", "Etalab"), ("comma", "MIT"), ("broad", "CC BY 4.0")):
        files = list((EX / "data").glob(f"{family}_*.csv"))
        assert files and sum(f.stat().st_size for f in files) < (2.5e6 if family == "uliss" else 1.5e6)
        assert licence in text
    for f in (EX / "data").glob("*.csv"):
        assert f.name.rsplit("_", 1)[0] + "_" in text.replace("*", "") or f.name.split("_")[0] in text
