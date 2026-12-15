"""What a provenance sidecar PUBLISHES, built once for all five `09p_*` emitters.

WHY THIS MODULE EXISTS, AND IT IS NOT TIDINESS
-----------------------------------------------
The agents who fill this chapter's `[FILL: ...]` slots have no shell. They read the
committed `.prov.json` and nothing else, so a number that lives only in the `.npz` is a
number they cannot quote, and a `headline_numbers` block holding P50 alone silently
forces every mean, P90 and max in the chapter to come from somewhere other than the
artifact. Publishing the cache is therefore not a convenience; it is the difference
between a filled slot and a guessed one.

THE BLOCK IS SELECTED BY PATTERN, NEVER TYPED OUT
--------------------------------------------------
`scalars_matching` walks the cache and takes every key matching a declared family, so a
new arm, a new corpus or a new ladder rung appears in the sidecar the moment it appears
in the cache. A hand-listed block would be a second place for the key set to live and
would go stale exactly when somebody adds the arm nobody thought to add to the list.

WHAT IS ADMITTED, AND WHY THE SIZE LIMIT
-----------------------------------------
Scalars of every kind -- floats, ints, bools and STRINGS. The strings matter: a
generated finding such as `ped__oracle_finding` is a headline, and the chapter is
supposed to quote it rather than paraphrase it. Small arrays (four elements or fewer)
are admitted as lists, because a per-axis envelope and a chi-square band ARE headline
numbers. Anything longer is a series, not a headline, and stays in the `.npz`: a
sidecar carrying a thousand-element array is one nobody can read, and the per-anchor
series already have three declared consumers.
"""
import fnmatch
import subprocess
from pathlib import Path

import numpy as np

# Four elements is the largest thing that reads as a NUMBER rather than a series: a
# per-axis variance pair, a two-sided band, a four-rung ladder.
MAX_HEADLINE_ARRAY = 4

_SCALAR = (bool, int, float, str, np.bool_, np.integer, np.floating, np.str_)


def _as_json(value):
    """A cache value rendered for JSON, or `None` when it is a series."""
    if isinstance(value, np.ndarray):
        if value.ndim == 0:
            return _as_json(value.item())
        if value.size > MAX_HEADLINE_ARRAY or value.dtype == object:
            return None
        return [_as_json(v) for v in value.tolist()]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value)
    if isinstance(value, str):
        return value
    return None


def scalars_matching(cache: dict, patterns) -> dict:
    """Every cache key matching one of the `fnmatch` `patterns` whose value is a
    headline (see the module docstring for what that admits).

    Built from the CACHE, so the sidecar cannot claim a key the artifact does not have
    -- which is the direction the existing agreement gate checks, and the direction a
    hand-maintained block fails in.
    """
    out = {}
    for key in sorted(cache):
        if not any(fnmatch.fnmatch(key, p) for p in patterns):
            continue
        rendered = _as_json(cache[key])
        if rendered is not None:
            out[key] = rendered
    return out


def family_definitions(families: dict, cache: dict) -> dict:
    """`{pattern: meaning}` for the families actually present, with a count.

    Definitions are per FAMILY, not per key: this chapter publishes thousands of keys
    and a definition repeated once per arm per rung is noise a reader learns to skip,
    which is the failure mode a definitions block exists to prevent. The count tells a
    reader whether the family they are quoting from is one number or two hundred.
    """
    out = {}
    for pattern, meaning in families.items():
        n = sum(1 for k in cache if fnmatch.fnmatch(k, pattern))
        if n:
            out[pattern] = f"[{n} keys] {meaning}"
    return out


def span_integers(span: str) -> list:
    """Every standalone integer in a span string.

    Deliberately blind to three things that are not counts: anything glued to a decimal
    point (`0.9994 s` is one number, not 9994 of anything) and anything glued to a
    letter or an underscore on either side (`S2_TEST_04` and `comma2k19` are NAMES, and
    a gate that demanded the cache account for "4" and "19" would be answered by
    declaring every integer, which is how a gate stops gating).

    What survives is the class this exists for: population counts written into prose,
    which is where a span and its own arrays drifted apart once already -- 1015 offered
    anchors printed against the 1000 the scorer actually admitted.
    """
    import re
    return [int(m) for m in
            re.findall(r"(?<![\w.])(\d{2,})(?![\w.])", str(span))]


def check_span_integers(cache: dict, *, span_key: str = "span",
                        allow_key: str = "span_integers_not_counts") -> list:
    """Return the integers in `cache[span_key]` that no key in the cache accounts for.

    A span is prose and prose is where a count goes stale, because nothing recomputes
    it. Every integer in it must equal an integer-valued key of the SAME cache, or be
    declared under `allow_key` as something that is not a count (a sample rate, a year,
    a duration). Empty return means the span is consistent with its own arrays.
    """
    declared = set()
    raw = cache.get(allow_key)
    if raw is not None:
        raw = raw.item() if isinstance(raw, np.ndarray) and raw.ndim == 0 else raw
        declared = {int(v) for v in np.atleast_1d(np.asarray(raw)).tolist()}
    counts = set()
    for value in cache.values():
        v = value.item() if isinstance(value, np.ndarray) and value.ndim == 0 else value
        if isinstance(v, (bool, np.bool_)):
            continue
        if isinstance(v, (int, np.integer)):
            counts.add(int(v))
        elif isinstance(v, (float, np.floating)) and float(v).is_integer():
            counts.add(int(v))
    return sorted(n for n in span_integers(cache.get(span_key, ""))
                  if n not in counts and n not in declared)


EMISSION_NOTE = (
    "emission_id is the git commit checked out when this file was WRITTEN (MP-R21 emission "
    "note: until 2026-09-22 the commit hash was the id by convention only). It names the "
    "code a reader should check out, not a guarantee that the code was committed: when "
    "git_tree_dirty is true the working tree differed from that commit at emit time, and "
    "this file's source_sha256 / input hashes are the authority on what actually ran.")


def emission_stamp(repo: Path = None) -> dict:
    """The emission id every `09p_*` sidecar carries, stamped AT EMIT TIME.

    ONE writer for the block (five emitters plus the head trainer's run record call
    it), so the id cannot be spelt five ways. `git_tree_dirty` rides along because two
    different emissions have shared one commit before (Kalman's catch, 2026-09-22): the
    commit alone does not identify an emission from a dirty tree. No wall-clock time is
    stamped, so a re-emit from the same clean commit writes the same bytes.
    Degrades to `"unknown"` / `None` outside a git checkout rather than failing an emit.
    """
    cwd = str(repo or Path(__file__).resolve().parent)

    def _git(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=cwd, text=True,
                                           stderr=subprocess.DEVNULL).strip()
        except Exception:                                   # noqa: BLE001
            return None
    head = _git("rev-parse", "HEAD")
    status = _git("status", "--porcelain", "--untracked-files=no")
    return {"emission_id": head or "unknown",
            "git_tree_dirty": None if status is None else bool(status),
            "emission_note": EMISSION_NOTE}


__all__ = ["EMISSION_NOTE", "MAX_HEADLINE_ARRAY", "check_span_integers", "emission_stamp",
           "family_definitions", "scalars_matching", "span_integers"]
