#!/usr/bin/env python3
"""Build the PyPI sdist and wheel of `nvmt` so it installs ONE top-level name: `nvmt`.

In the book's code folder the filter lives in three sibling packages, `sim`, `timing` and
`prediction`, and every chapter script says `import sim`. Those names are too generic to put in
a stranger's site-packages, so this script builds from a STAGED copy where they become private
subpackages of nvmt:

    sim        -> nvmt._sim        (and sim.loaders -> nvmt._sim.loaders)
    timing     -> nvmt._timing
    prediction -> nvmt._prediction

and rewrites their imports in the staged copy only. The book's own files are never edited.

    python3 scripts/build-wheel.py                      # sdist + wheel into book/code/dist/
    python3 scripts/build-wheel.py --out /some/dir
    python3 scripts/build-wheel.py --stage-tests DIR    # also write the nvmt tests and examples,
                                                        # rewritten the same way, to run against
                                                        # an installed wheel from DIR

Needs `pip install build`. The build step fetches setuptools into an isolated environment.
"""
import argparse
import ast
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "book" / "code"
INNER = {"sim": "_sim", "timing": "_timing", "prediction": "_prediction"}
PACKAGES = ["nvmt", "nvmt._sim", "nvmt._sim.loaders", "nvmt._timing", "nvmt._prediction"]
PACKAGE_DATA = {"nvmt": ["py.typed", "data/*.pt", "setup_files/*.yaml"],
                "nvmt._sim": ["configs/*.yaml"],
                "nvmt._prediction": ["configs/*.yaml"]}
PUBLIC_CODE_URL = "https://github.com/abduallahmohamed/nvmt/blob/main/book/code/"
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "test_*.py", ".DS_Store")

_NAMES = "|".join(INNER)
_FROM = re.compile(rf"^(\s*)from\s+({_NAMES})((?:\.\w+)*)(\s+import\b)", re.M)
_IMPORT = re.compile(rf"^(\s*)import\s+({_NAMES})((?:\.\w+)*)(\s+as\s+\w+)?[ \t]*$", re.M)
_IMPORT_ANY = re.compile(rf"^\s*import\s+[^#\n]*\b({_NAMES})\b", re.M)
_DYNAMIC = re.compile(rf"""((?:import_module|__import__)\(\s*)(['"])({_NAMES})((?:\.\w+)*)\2""")


def rewrite(src: str) -> str:
    """The same Python source with `sim`, `timing` and `prediction` imports pointing inside nvmt."""
    src = _FROM.sub(lambda m: f"{m[1]}from nvmt.{INNER[m[2]]}{m[3]}{m[4]}", src)

    def one(m):
        pad, pkg, sub, alias = m[1], m[2], m[3], m[4]
        new = f"nvmt.{INNER[pkg]}{sub}"
        if alias:                                    # import sim.tracker as T
            return f"{pad}import {new}{alias}"
        if not sub:                                  # import sim
            return f"{pad}from nvmt import {INNER[pkg]} as {pkg}"
        # import sim.tracker: load it, then bind the name `sim` the way Python would
        return f"{pad}import {new}; from nvmt import {INNER[pkg]} as {pkg}"
    src = _IMPORT.sub(one, src)
    src = _DYNAMIC.sub(lambda m: f"{m[1]}{m[2]}nvmt.{INNER[m[3]]}{m[4]}{m[2]}", src)
    left = [m.group(0).strip() for m in _IMPORT_ANY.finditer(src)
            if not m.group(0).lstrip().startswith("import nvmt")]
    if left:
        raise ValueError(f"import form this script does not rewrite: {left[0]!r}")
    return src


def leftover_imports(path: Path) -> list:
    """Every import in `path` that still names `sim`, `timing` or `prediction` at the top level."""
    bad = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        elif (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", ""))
              in ("import_module", "__import__") and node.args
              and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
            names = [node.args[0].value]
        bad += [f"{path}:{node.lineno}: {n}" for n in names if n.split(".")[0] in INNER]
    return bad


def _rewrite_tree(folder: Path):
    for f in folder.rglob("*.py"):
        f.write_text(rewrite(f.read_text(encoding="utf-8")), encoding="utf-8")


def _version() -> str:
    text = (CODE / "nvmt" / "__init__.py").read_text(encoding="utf-8")
    v = re.search(r'^__version__ = "([^"]+)"', text, re.M)[1]
    p = re.search(r'^version = "([^"]+)"', (CODE / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
    if v != p:
        raise SystemExit(f"nvmt.__version__ is {v} but pyproject.toml says {p}: make them agree")
    return v


def _pyproject() -> str:
    """The book's pyproject, with its tool sections swapped for the one-package layout."""
    text = (CODE / "pyproject.toml").read_text(encoding="utf-8")
    head = text.split("\n[tool.", 1)[0].rstrip().split("\n")
    while head and head[-1].startswith("#"):        # the comment that belongs to [tool.setuptools]
        head.pop()
    data = "\n".join(f'"{k}" = {v!r}'.replace("'", '"') for k, v in PACKAGE_DATA.items())
    return ("\n".join(head).rstrip() + "\n\n"
            "# Written by scripts/build-wheel.py: the book's sim, timing and prediction packages\n"
            "# ship inside nvmt (nvmt._sim, nvmt._timing, nvmt._prediction).\n"
            "[tool.setuptools]\n"
            f"packages = {PACKAGES!r}\n".replace("'", '"') + "\n"
            "[tool.setuptools.package-data]\n" + data + "\n")


def _readme() -> str:
    """README with its relative links made absolute, since PyPI shows it without the folder."""
    text = (CODE / "README.md").read_text(encoding="utf-8")
    return re.sub(r"\]\((?!https?://|#|mailto:)([^)\s]+)\)", lambda m: f"]({PUBLIC_CODE_URL}{m[1]})", text)


def stage(dest: Path) -> Path:
    """Write the one-package source tree into `dest` and return it."""
    shutil.copytree(CODE / "nvmt", dest / "nvmt", ignore=SKIP)
    for pkg, inner in INNER.items():
        shutil.copytree(CODE / pkg, dest / "nvmt" / inner, ignore=SKIP)
    _rewrite_tree(dest / "nvmt")
    bad = [b for f in (dest / "nvmt").rglob("*.py") for b in leftover_imports(f)]
    if bad:
        raise SystemExit("imports left unrewritten:\n" + "\n".join(bad))
    (dest / "pyproject.toml").write_text(_pyproject(), encoding="utf-8")
    (dest / "README.md").write_text(_readme(), encoding="utf-8")
    shutil.copy2(CODE / "LICENSE", dest / "LICENSE")
    return dest


def stage_tests(dest: Path):
    """The nvmt tests and examples, rewritten, laid out as book/code is (tests/, examples/)."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "tests").mkdir(exist_ok=True)
    for f in [*(CODE / "tests").glob("test_nvmt_*.py"), *(CODE / "tests").glob("nvmt_*.py")]:
        (dest / "tests" / f.name).write_text(rewrite(f.read_text(encoding="utf-8")), encoding="utf-8")
    # The calibration equivalence test imports the original chapter algorithm.
    # Keep it in the test tree only, never in the distribution.
    for name in ("01_accel_calibration.py", "01_mag_calibration.py", "02_mag_online_calibration.py"):
        (dest / name).write_text(rewrite((CODE / name).read_text(encoding="utf-8")), encoding="utf-8")
    if (dest / "examples").exists():
        shutil.rmtree(dest / "examples")
    shutil.copytree(CODE / "examples", dest / "examples", ignore=SKIP)
    _rewrite_tree(dest / "examples")


def check_wheel(wheel: Path, version: str):
    """The wheel must hold nvmt and its dist-info, nothing else, at the top."""
    tops = {n.split("/")[0] for n in zipfile.ZipFile(wheel).namelist()}
    want = {"nvmt", f"nvmt-{version}.dist-info"}
    if tops != want:
        raise SystemExit(f"wheel top level is {sorted(tops)}, expected {sorted(want)}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", type=Path, default=CODE / "dist", help="where the sdist and wheel go")
    p.add_argument("--stage-tests", type=Path, help="also write the rewritten tests and examples here")
    p.add_argument("--keep", type=Path, help="stage into this (empty) folder and keep it")
    a = p.parse_args(argv)
    version = _version()
    with tempfile.TemporaryDirectory(prefix="nvmt-wheel-") as tmp:
        src = stage(a.keep or Path(tmp) / "src")
        out = a.out.resolve()
        out.mkdir(parents=True, exist_ok=True)
        old = set(out.glob(f"nvmt-{version}*"))
        for f in old:
            f.unlink()
        subprocess.run([sys.executable, "-m", "build", "--outdir", str(out), str(src)], check=True)
    wheel = out / f"nvmt-{version}-py3-none-any.whl"
    check_wheel(wheel, version)
    if a.stage_tests:
        stage_tests(a.stage_tests.resolve())
        print("tests and examples:", a.stage_tests.resolve())
    print("built:", *sorted(str(f) for f in out.glob(f"nvmt-{version}*")), sep="\n  ")


if __name__ == "__main__":
    main()
