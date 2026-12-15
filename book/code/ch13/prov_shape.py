#!/usr/bin/env python3
"""Ch13 sidecar SHAPE layer -- the half of the sidecar fix that lives outside a pinned file.

WHY THIS MODULE EXISTS AT ALL, when the obvious place for it is `prov.write_sidecar`.
`book/code/ch13/prov.py` is a HASH-PINNED ARTIFACT: its sha256 is recorded in the
`full_marginal_v2` diagnostic-reevaluation manifests embedded in `13_loop_cycle.npz` and
`13_autotune.npz`, and `13_loop_cycle.py --check` verifies every artifact in that manifest on
every build. Editing prov.py -- even to fix a real defect, which is exactly what happened in
e974922 -- invalidates the manifest and blocks the build. Maestro ruled MP-R23 on it, on the
MP-R14 (`sim/tracker.py`) precedent: **the pinned file returns to its pinned bytes and the fix
moves outside it.** Re-pinning a manifest is a versioned re-publish, not a repair.

WHAT THE FIX IS. The pinned writer puts the cache's KEY NAMES in `cached_arrays`, a field two
readers (`book/code/ch11/11_data_card.py` and its library twin `book/code/ch11/datacard.py`)
resolve as a PATH. A list of key names there registers nothing, which took the whole data card
down for weeks while the card still printed "Done" -- `sim.cache.cache` short-circuits on an
existing npz, so the scan was never re-entered. The ratified shape (ml-ai-expert, MP-R18):
`cached_arrays` is a SINGLE-ELEMENT LIST OF PATHS, and the key list keeps its information under
`cache_keys`, beside `n_keys`.

ONE IMPLEMENTATION, TWO INVOCATION SITES -- and the asymmetry is forced, not chosen. Three of the
six Ch13 sidecar emitters are themselves unpinned (`13_calibration_bug.py`, `13_detect_battery.py`,
`13_lever_arm.py`) and call `write_sidecar` from THIS module, which is the pinned writer plus the
reshape. The other three (`13_autotune_emit.py`, `13_loop_validation.py`, `13_loop_cycle.py`) are
pinned by the same manifests and cannot be edited, so after re-emitting one of those caches you
run this file as a script:

    python3 book/code/ch13/prov_shape.py 13_loop_cycle

Both paths call `reshape_sidecar`, so there is no second copy of the rule to drift.
`test_ch13_sidecar_shape.py` fails if a committed Ch13 sidecar loses the shape, which is what a
re-run of a pinned emitter without the step above would look like.

License: MIT, with the rest of book/code/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent

if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sim.cache import DATA_DIR                                    # noqa: E402
from prov import write_sidecar as _write_pinned_sidecar           # noqa: E402

#: Where a committed cache lives, repo-root-relative. The sidecar records the path a READER
#: has to open, which is the committed location, not the (possibly redirected) `DATA_DIR` the
#: run wrote to -- a sidecar that pointed at somebody's scratch directory would be worse than
#: one that pointed nowhere.
CACHE_DIR_REL = "book/figures/data"

#: The six sidecars this layer owns. Named explicitly rather than globbed: `13_productivity`
#: does NOT use the shared writer (it builds its own dict and is already correct), and a glob
#: would quietly adopt it.
CH13_SIDECARS = ("13_autotune", "13_calibration_bug", "13_lever_arm",
                 "13_loop_cycle", "13_loop_detect", "13_loop_validation")


def reshape_sidecar(name: str, *, data_dir: Path | None = None) -> Path:
    """Move the pinned writer's key list to `cache_keys` and put the cache PATH in
    `cached_arrays`. Idempotent: running it on an already-reshaped sidecar is a no-op.

    Checked against the cache itself when the cache is there, because this module inherits
    `prov.py`'s own principle -- a sidecar assembled from arguments can describe a cache it does
    not match, and one checked against the cache cannot.
    """
    d = Path(data_dir) if data_dir is not None else DATA_DIR
    path = d / f"{name}.prov.json"
    prov = json.loads(path.read_text())

    keys = prov.get("cache_keys")
    if keys is None:
        raw = prov.get("cached_arrays")
        # The pinned writer's shape: a list of the cache's key names.
        keys = list(raw) if isinstance(raw, (list, tuple)) else []
    keys = sorted(str(k) for k in keys)

    npz = d / f"{name}.npz"
    if npz.exists():
        with np.load(npz, allow_pickle=True) as z:
            actual = sorted(z.files)
        if actual != keys:
            raise RuntimeError(
                f"{name}: the sidecar's key list does not match the cache it sits beside "
                f"({len(keys)} vs {len(actual)} keys). Reshaping it would publish a sidecar "
                f"that describes a different artifact; re-emit the cache instead.")

    prov["cache_keys"] = keys
    prov["cached_arrays"] = [f"{CACHE_DIR_REL}/{name}.npz"]
    # SORTED, because that is the shape of the six committed sidecars and a stable key order
    # is what makes a provenance diff readable.
    path.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return path


def write_sidecar(name: str, d: dict, **kwargs) -> Path:
    """`prov.write_sidecar` followed by `reshape_sidecar`, for the UNPINNED emitters.

    Deliberately the same name and signature as the pinned writer: an emitter switches by
    changing the import line and nothing else.
    """
    _write_pinned_sidecar(name, d, **kwargs)
    return reshape_sidecar(name)


def main(argv: list[str]) -> int:
    names = [a for a in argv[1:] if not a.startswith("-")] or list(CH13_SIDECARS)
    for name in names:
        try:
            p = reshape_sidecar(name)
        except FileNotFoundError:
            print(f"  {name}: no sidecar in {DATA_DIR}, skipped")
            continue
        print(f"  {name}: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
