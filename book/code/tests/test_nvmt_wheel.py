"""The PyPI wheel must install one top-level name, `nvmt`. scripts/build-wheel.py stages a copy
where `sim`, `timing` and `prediction` sit inside nvmt and rewrites their imports. These tests
check the rewrite and the staged tree without building (building needs the network)."""
import importlib.util
from pathlib import Path

import pytest

tomllib = pytest.importorskip("tomllib")   # Python 3.11 and later
CODE = Path(__file__).resolve().parents[1]
SCRIPT = CODE.parents[1] / "scripts" / "build-wheel.py"
pytestmark = pytest.mark.skipif(not SCRIPT.is_file(), reason="scripts/build-wheel.py is not here")


@pytest.fixture(scope="module")
def bw():
    spec = importlib.util.spec_from_file_location("build_wheel", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("before, after", [
    ("from sim.tracker import x\n", "from nvmt._sim.tracker import x\n"),
    ("    from sim import units, wmm\n", "    from nvmt._sim import units, wmm\n"),
    ("from prediction.head import (a,\n  b)\n", "from nvmt._prediction.head import (a,\n  b)\n"),
    ("from timing import core\n", "from nvmt._timing import core\n"),
    ("import sim\n", "from nvmt import _sim as sim\n"),
    ("import sim.tracker as T\n", "import nvmt._sim.tracker as T\n"),
    ("import sim.tracker\n", "import nvmt._sim.tracker; from nvmt import _sim as sim\n"),
    ("m = importlib.import_module('sim.loaders')\n", "m = importlib.import_module('nvmt._sim.loaders')\n"),
    # names that only start like a package stay as they are
    ("from simple import a\nimport timings\nfrom . import sim\n",
     "from simple import a\nimport timings\nfrom . import sim\n"),
])
def test_rewrite(bw, before, after):
    assert bw.rewrite(before) == after


def test_rewrite_refuses_a_form_it_does_not_handle(bw):
    with pytest.raises(ValueError):
        bw.rewrite("import os, sim\n")


def test_staged_tree_has_one_top_level_package(bw, tmp_path):
    src = bw.stage(tmp_path / "src")
    assert sorted(p.name for p in src.iterdir()) == ["LICENSE", "README.md", "nvmt", "pyproject.toml"]
    bad = [b for f in (src / "nvmt").rglob("*.py") for b in bw.leftover_imports(f)]
    assert not bad
    # every module of the four book packages made it in (book tests stay out)
    n_book = sum(1 for pkg in ("nvmt", "sim", "timing", "prediction")
                 for f in (CODE / pkg).rglob("*.py")
                 if "__pycache__" not in f.parts and not f.name.startswith("test_"))
    assert sum(1 for _ in (src / "nvmt").rglob("*.py")) == n_book
    meta = tomllib.loads((src / "pyproject.toml").read_text())
    assert all(p == "nvmt" or p.startswith("nvmt.") for p in meta["tool"]["setuptools"]["packages"])
    assert meta["project"]["version"] == bw._version()
    assert "](LIBRARY.md)" not in (src / "README.md").read_text()


def test_the_check_on_a_built_wheel_can_fail(bw, tmp_path):
    import zipfile
    whl = tmp_path / "x.whl"
    with zipfile.ZipFile(whl, "w") as z:
        z.writestr("nvmt/__init__.py", "")
        z.writestr("sim/__init__.py", "")
        z.writestr("nvmt-9.dist-info/METADATA", "")
    with pytest.raises(SystemExit):
        bw.check_wheel(whl, "9")
