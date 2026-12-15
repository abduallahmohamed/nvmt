"""PRE-CHECK for the require_span exact-key tightening (deferred item, 2026-08-26).

`require_span` (sim/cache.py) currently accepts ANY str-valued key whose name
contains "span" or "clip" (case-insensitive). Before it can demand the EXACT
key `span`, every live cache must carry one. This script enumerates all live
caches under book/figures/data/ (the emitters' declared outputs land there by
construction of sim.cache.DATA_DIR) and classifies each:

  EXACT_SPAN  -- an exact `span` key, str-valued (passes today AND tightened)
  DECOY_ONLY  -- passes today ONLY via a span|clip-shaped key that is not
                 exactly `span` (would FAIL the tightened gate: owner must land
                 a real span first)
  NO_SPAN     -- no span|clip-shaped str key at all (already failing the gate;
                 expected ONLY for the documented TUM-VI exceptions)

Emit-time semantics: a 0-d '<U'/'<S' array loaded back from an npz is neither
str nor np.str_, so keys are unwrapped to str before classification -- exactly
what test_cache_discipline._span_missing does, and for the same reason.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FIGDATA = HERE.parent / "figures" / "data"
EXCEPTIONS = {e["cache"] for e in json.loads(
    (HERE / "tests" / "cache_span_exceptions.json").read_text())}


def classify(z):
    keys = {}
    for k in z.files:
        v = z[k]
        if v.ndim == 0 and v.dtype.kind in "US":
            keys[k] = str(v)          # emit-time str
        elif isinstance(v, (str, np.str_)):
            keys[k] = v
    str_keys = {k for k, v in keys.items() if isinstance(v, (str, np.str_))}
    if "span" in str_keys:
        return "EXACT_SPAN", sorted(str_keys - {"span"})
    decoys = sorted(k for k in str_keys
                    if "span" in k.lower() or "clip" in k.lower())
    if decoys:
        return "DECOY_ONLY", decoys
    return "NO_SPAN", sorted(str_keys)


def main():
    buckets = {"EXACT_SPAN": [], "DECOY_ONLY": [], "NO_SPAN": []}
    for p in sorted(FIGDATA.glob("*.npz")):
        with np.load(p, allow_pickle=True) as z:
            cls, extra = classify(z)
        buckets[cls].append((p.stem, extra))

    n = sum(len(v) for v in buckets.values())
    print(f"live caches scanned: {n}")
    print(f"EXACT_SPAN : {len(buckets['EXACT_SPAN'])}")
    print(f"DECOY_ONLY : {len(buckets['DECOY_ONLY'])}")
    for stem, decoys in buckets["DECOY_ONLY"]:
        print(f"    {stem}: passes only via {decoys}")
    print(f"NO_SPAN    : {len(buckets['NO_SPAN'])}")
    for stem, str_keys in buckets["NO_SPAN"]:
        tag = " (documented exception)" if stem in EXCEPTIONS else " *** UNEXPECTED ***"
        print(f"    {stem}{tag} str-keys={str_keys}")

    unexpected = [s for s, _ in buckets["NO_SPAN"] if s not in EXCEPTIONS]
    if buckets["DECOY_ONLY"] or unexpected:
        print("\nPRE-CHECK: NOT CLEAN -- gate must stay as-is")
        return 1
    print("\nPRE-CHECK: CLEAN -- every live cache carries an exact `span` key"
          " (or is a documented exception)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
