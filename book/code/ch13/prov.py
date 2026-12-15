#!/usr/bin/env python3
"""Ch13 sidecar writer: surface a cache's guards where an auditor will actually look.

WHY A SIDECAR AT ALL, when every field below is already inside the `.npz`. A reader auditing a
printed number opens the JSON, not the binary. A guard that exists only inside an npz is a guard
that only fires for readers who already knew to look, which is the opposite of what a guard is for.
This is Ch11's rule (`11_aging.py:560-564`) applied to Ch13's caches.

Resolves the output directory through `sim.cache.DATA_DIR`, so `NVMT_DATA_DIR` redirects sidecars
with the caches they describe. A sidecar written beside a redirected cache in the COMMITTED
directory is worse than none: the data and its provenance would then disagree about which run
produced them, which is a defect this repository has already paid for once.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
REPO = CODE.parents[1]

if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))

from sim.cache import DATA_DIR                                    # noqa: E402


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=str(REPO), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                             # pragma: no cover
        return "unknown"


def _maybe_json(v):
    """A field stored as a JSON string in the npz is restored to an object in the sidecar.

    Stored as text in the binary because npz has no dict type; restored here because a sidecar
    reader should not have to double-parse. If it is not valid JSON it stays a string rather than
    raising -- a prose span field is the common case.
    """
    s = str(v)
    try:
        return json.loads(s)
    except Exception:
        return s


def write_sidecar(name: str, d: dict, *, unit: str = "", script: str = "",
                  extra: dict | None = None) -> Path:
    """Write `<name>.prov.json` beside `<name>.npz`, from the cache's own contents.

    EVERY FIELD IS READ OUT OF THE CACHE, never passed in alongside it. A sidecar assembled from
    arguments can describe a cache it does not match; one assembled from the cache cannot.
    """
    prov = {
        "unit": unit,
        "script": script,
        "cached_arrays": sorted(d.keys()),
        "n_keys": len(d),
        "git_commit": git_commit(),
    }
    for key in ("span", "definitions", "how_to_read", "data_source", "figure"):
        if key in d:
            prov[key] = _maybe_json(d[key])
    for key in ('evaluation_version','evaluation_manifest_json','gate_evaluation_manifest_json',
                'historical_productivity_note','historical_search_note'):
        if key in d:
            prov[key.removesuffix('_json')]=_maybe_json(d[key])
    if "seed" in d:
        s = np.asarray(d["seed"])
        prov["seed"] = int(s) if s.shape == () else [int(x) for x in s.ravel()]
    # Scalars only: an auditor checking a printed number wants the scalars, and dumping arrays here
    # would duplicate the cache in a file nobody diffs.
    prov["headline_numbers"] = {
        k: (bool(np.asarray(d[k])) if np.asarray(d[k]).dtype == bool else float(np.asarray(d[k])))
        for k in sorted(d)
        if np.asarray(d[k]).shape == () and np.asarray(d[k]).dtype.kind in "fiub"
    }
    prov["headline_text"] = {k: str(d[k]) for k in sorted(d)
                             if np.asarray(d[k]).shape == ()
                             and np.asarray(d[k]).dtype.kind in "US"
                             and k not in ("span", "definitions", "how_to_read",
                                           "data_source", "figure", "git_commit")}
    if extra:
        prov.update(extra)
    p = DATA_DIR / f"{name}.prov.json"
    p.write_text(json.dumps(prov, indent=2) + "\n")
    return p
