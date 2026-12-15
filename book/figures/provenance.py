"""Shared figure-provenance sidecar writer — import in EVERY figure script,
alongside `plotstyle`. NOT a style file (STYLEGUIDE's "one style source" rule
governs `plotstyle.py`/`tikzstyle.tex` only); this is the separate mandatory
reproducibility record from the Maestro figure-provenance ruling
(`agent-system/memory/_shared.md`, 2026-07-05): every figure emits a sidecar
`book/figures/out/<name>.prov.json` recording the generating script AND its
sha256, the data source (dataset + version + license + cached-array path, OR
'synthetic' + generator + params), RNG seed, key parameters, and the git commit.

Usage:
    from provenance import write_prov
    write_prov("01_allan_deviation",
        script="book/figures/01_allan_deviation.py",
        data_source={"kind": "real+synthetic", ...},
        seed=20260705, params={...})
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from plotstyle import OUT

REPO_ROOT = Path(__file__).resolve().parents[2]


def _git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, stderr=subprocess.DEVNULL
        )
        return out.decode().strip()
    except Exception:
        return "unknown"


def _script_sha256(script: str) -> str:
    """Hash the generating script itself (coder-expert's ask, 2026-08-22).

    `git_commit` pins the TREE, which is not the same thing: a figure rendered
    from an edited-but-uncommitted script carries a commit that does not contain
    the code that drew it, and a figure rebuilt after an unrelated commit gets a
    new commit for identical code. The script's own hash answers "was this PDF
    drawn by this file?" directly. Written for every figure here rather than by
    each script, so it cannot be forgotten by one of them.
    """
    p = REPO_ROOT / script
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        return "unknown"


_LABEL_RE = re.compile(r"\\c?ref\{([A-Za-z0-9:_-]+)\}")
_DEF_RE = re.compile(r"\\label\{([A-Za-z0-9:_-]+)\}")


def _check_labels(name, params):
    """Fail if a caption or alt-text proposal cites a label the book lacks.

    A proposal is prose an owner folds VERBATIM into a chapter, so a hand-typed
    label in one is a broken cross-reference that ships -- and it reads as
    correct in the sidecar right up to the build. The instance that prompted
    this was `\\ref{ch:cold-start}` against a real label of
    `ch:cold-start-problem`. Checked here, at write time, so every figure
    inherits it instead of each one remembering to look.
    """
    text = " ".join(str(v) for k, v in (params or {}).items()
                    if "proposal" in k or "caption" in k or "alt" in k)
    cited = set(_LABEL_RE.findall(text))
    if not cited:
        return
    have = set()
    for tex in (REPO_ROOT / "book" / "chapters").glob("*.tex"):
        have |= set(_DEF_RE.findall(tex.read_text(errors="replace")))
    if not have:                      # chapters unreadable: do not fail blind
        return
    missing = sorted(cited - have)
    if missing:
        raise AssertionError(
            "%s: a caption/alt proposal cites label(s) that do not exist in "
            "book/chapters: %s. A proposal is folded verbatim, so this would "
            "ship as a broken cross-reference." % (name, ", ".join(missing)))


def write_prov(name: str, *, script: str, data_source, seed, params=None, extra=None):
    """Write `figures/out/<name>.prov.json`. `data_source` is a dict describing
    where the numbers came from (real dataset + cached-array path + license, or
    synthetic + generator + params). Returns the written Path."""
    _check_labels(name, params)
    doc = {
        "figure": name,
        "script": script,
        "script_sha256": _script_sha256(script),
        "data_source": data_source,
        "seed": seed,
        "params": params or {},
        "git_commit": _git_commit(),
    }
    if extra:
        doc.update(extra)
    p = OUT / f"{name}.prov.json"
    p.write_text(json.dumps(doc, indent=2, default=str))
    print(f"wrote {p}")
    return p
