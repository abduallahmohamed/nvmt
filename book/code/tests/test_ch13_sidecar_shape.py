"""MP-R23: `book/code/ch13/prov.py` is PINNED, and the sidecar shape fix lives outside it.

THE INCIDENT THIS FILE EXISTS TO PREVENT. Commit e974922 fixed a real defect by editing
`prov.py` -- the writer put the cache's KEY NAMES in `cached_arrays`, a field the data-card
readers resolve as a PATH. But `prov.py`'s sha256 is recorded in the `full_marginal_v2`
diagnostic-reevaluation manifests embedded in `13_loop_cycle.npz` and `13_autotune.npz`, so the
edit invalidated both manifests and `13_loop_cycle.py --check` failed on every build. Maestro
ruled (MP-R23, on the MP-R14 `sim/tracker.py` precedent): the pinned file returns to its pinned
bytes, and the fix moves to `prov_shape.py`, which is not pinned.

The two halves are tested separately because they fail separately:
  * the PIN -- prov.py's bytes still hash to what the manifests recorded;
  * the SHAPE -- the six committed sidecars still name a resolvable cache path.
The shape half is the one that catches the forced asymmetry: three of the six emitters are
themselves pinned and cannot import the fixed writer, so re-emitting one of those caches writes
the old shape back unless `python3 book/code/ch13/prov_shape.py <name>` is run after it. This
test is what turns that omission into a failure instead of a silently unregistered dataset.

No network, no publish: every write here goes to a tmp directory.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
CH13 = CODE / "ch13"
REPO = CODE.parents[1]
FIGDATA = REPO / "book" / "figures" / "data"
for _p in (str(CODE), str(CH13)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

prov = pytest.importorskip("prov")
prov_shape = pytest.importorskip("prov_shape")

PROV_PY = CH13 / "prov.py"
#: Both manifests that pin `prov.py`, and the cache each is embedded in.
PINNING_CACHES = ("13_loop_cycle", "13_autotune")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifests(cache: str):
    with np.load(FIGDATA / f"{cache}.npz", allow_pickle=True) as z:
        return [json.loads(str(z[k])) for k in z.files if k.endswith("evaluation_manifest_json")]


@pytest.mark.parametrize("cache", PINNING_CACHES)
def test_prov_py_still_hashes_to_what_the_manifest_pinned(cache):
    """The pin itself. Fails the moment anybody edits the pinned writer again."""
    pinned = [m["artifacts"]["book/code/ch13/prov.py"]
              for m in _manifests(cache) if "book/code/ch13/prov.py" in m["artifacts"]]
    assert pinned, f"{cache} no longer pins prov.py; MP-R23's premise has changed"
    for digest in pinned:
        assert _sha(PROV_PY) == digest, (
            "book/code/ch13/prov.py has moved off its pinned bytes. It is hash-pinned by the "
            f"full_marginal_v2 manifest inside {cache}.npz and `13_loop_cycle.py --check` will "
            "fail on every build. Put the change in book/code/ch13/prov_shape.py instead "
            "(MP-R23); re-pinning a manifest is a versioned re-publish, not a repair.")


@pytest.mark.parametrize("name", prov_shape.CH13_SIDECARS)
def test_committed_sidecar_names_a_cache_path_that_resolves(name):
    """The shape. `cached_arrays` is what the data card resolves; key names there register
    nothing, and the card skips the sidecar rather than raising, so the failure is SILENT."""
    sidecar = FIGDATA / f"{name}.prov.json"
    prov_json = json.loads(sidecar.read_text())
    arrays = prov_json["cached_arrays"]
    assert isinstance(arrays, list) and len(arrays) == 1, (
        f"{name}: `cached_arrays` should be a single-element list of PATHS (MP-R18 shape)")
    assert (REPO / arrays[0]).exists(), (
        f"{name}: `cached_arrays` names {arrays[0]!r}, which is not a file. If this cache was "
        "just re-emitted by a PINNED emitter, run: python3 book/code/ch13/prov_shape.py " + name)
    assert arrays[0] == f"book/figures/data/{name}.npz"
    with np.load(FIGDATA / f"{name}.npz", allow_pickle=True) as z:
        assert sorted(z.files) == sorted(prov_json["cache_keys"]), (
            f"{name}: the sidecar's key list does not describe the cache beside it")
    assert prov_json["n_keys"] == len(prov_json["cache_keys"])


def _fake_cache(tmp_path: Path, name: str) -> dict:
    d = {"span": "a synthetic span, for the shape test only",
         "alpha": np.float64(1.0), "beta": np.arange(3)}
    np.savez(tmp_path / f"{name}.npz", **d)
    return d


def test_reshape_turns_the_pinned_writer_output_into_the_committed_shape(tmp_path, monkeypatch):
    """END TO END on the writer pair, not on a hand-built dict: the pinned writer runs first
    and its output is what gets reshaped, which is exactly the production sequence."""
    monkeypatch.setattr(prov, "DATA_DIR", tmp_path)
    monkeypatch.setattr(prov_shape, "DATA_DIR", tmp_path)
    d = _fake_cache(tmp_path, "13_shape_probe")

    prov.write_sidecar("13_shape_probe", d, unit="one probe", script="tests")
    raw = json.loads((tmp_path / "13_shape_probe.prov.json").read_text())
    # The pinned writer's shape, asserted so this test documents what it is repairing.
    assert raw["cached_arrays"] == sorted(d)

    prov_shape.reshape_sidecar("13_shape_probe", data_dir=tmp_path)
    fixed = json.loads((tmp_path / "13_shape_probe.prov.json").read_text())
    assert fixed["cached_arrays"] == ["book/figures/data/13_shape_probe.npz"]
    assert fixed["cache_keys"] == sorted(d)
    assert fixed["n_keys"] == len(d)
    # Nothing else moved.
    assert {k: v for k, v in fixed.items() if k not in ("cached_arrays", "cache_keys")} == \
           {k: v for k, v in raw.items() if k != "cached_arrays"}


def test_reshape_is_idempotent(tmp_path, monkeypatch):
    """The CLI is safe to run twice, and on a sidecar that is already correct -- otherwise
    nobody would run it after a pinned emitter without first checking whether they had to."""
    monkeypatch.setattr(prov, "DATA_DIR", tmp_path)
    monkeypatch.setattr(prov_shape, "DATA_DIR", tmp_path)
    d = _fake_cache(tmp_path, "13_shape_probe")
    prov_shape.write_sidecar("13_shape_probe", d, unit="one probe", script="tests")
    once = (tmp_path / "13_shape_probe.prov.json").read_bytes()
    prov_shape.reshape_sidecar("13_shape_probe", data_dir=tmp_path)
    assert (tmp_path / "13_shape_probe.prov.json").read_bytes() == once


def test_reshape_refuses_a_sidecar_that_describes_a_different_cache(tmp_path, monkeypatch):
    """A guard with content: reshaping a mismatched sidecar would publish provenance for an
    artifact it does not describe, which is the defect class prov.py was written to avoid."""
    monkeypatch.setattr(prov, "DATA_DIR", tmp_path)
    monkeypatch.setattr(prov_shape, "DATA_DIR", tmp_path)
    d = _fake_cache(tmp_path, "13_shape_probe")
    prov.write_sidecar("13_shape_probe", d, unit="one probe", script="tests")
    np.savez(tmp_path / "13_shape_probe.npz", **{"span": d["span"], "gamma": np.float64(2.0)})
    with pytest.raises(RuntimeError, match="does not match the cache"):
        prov_shape.reshape_sidecar("13_shape_probe", data_dir=tmp_path)


def test_the_unpinned_emitters_import_the_shape_layer_and_the_pinned_ones_cannot():
    """The asymmetry is FORCED, so it is asserted rather than left to a comment. If a manifest
    ever stops pinning one of these three, that emitter should be rewired and this list edited."""
    pinned_paths = set()
    for cache in PINNING_CACHES + ("13_loop_validation",):
        for m in _manifests(cache):
            pinned_paths |= set(m["artifacts"])
    for emitter in ("13_calibration_bug", "13_detect_battery", "13_lever_arm"):
        assert f"book/code/ch13/{emitter}.py" not in pinned_paths, (
            f"{emitter}.py is now pinned; it can no longer carry the import fix")
        src = (CH13 / f"{emitter}.py").read_text()
        assert "from prov_shape import write_sidecar" in src
    for emitter in ("13_autotune_emit", "13_loop_validation", "13_loop_cycle"):
        assert f"book/code/ch13/{emitter}.py" in pinned_paths, (
            f"{emitter}.py is no longer pinned; rewire it to prov_shape and move it above")
        src = (CH13 / f"{emitter}.py").read_text()
        assert "from prov import write_sidecar" in src


#: Every committed Ch13 cache that carries a `full_marginal_v2` manifest, and the key it is
#: under. A manifest that goes MISSING is the failure this table exists to catch.
MANIFEST_CARRIERS = (("13_loop_cycle", "evaluation_manifest_json"),
                     ("13_autotune", "evaluation_manifest_json"),
                     ("13_autotune", "gate_evaluation_manifest_json"),
                     ("13_loop_validation", "evaluation_manifest_json"))


@pytest.mark.parametrize("cache,key", MANIFEST_CARRIERS)
def test_the_committed_cache_still_carries_a_manifest_that_verifies(cache, key):
    """A GATE THAT CAN DISAPPEAR IS NOT A GATE. `13_loop_cycle.py --check` verifies the
    manifest only `if 'evaluation_manifest_json' in z.files`, and re-emitting the cache
    WITHOUT `--diagnostic-version full_marginal_v2` writes a cache with no manifest in it --
    after which the gate passes by having nothing left to check. That is how the pin would be
    lost quietly rather than loudly, so its presence is asserted here and not inferred from
    the gate's exit code."""
    sys.path.insert(0, str(CH13 / "loop"))
    DV = pytest.importorskip("diagnostic_version")
    with np.load(FIGDATA / f"{cache}.npz", allow_pickle=True) as z:
        assert key in z.files, (
            f"{cache}.npz has lost its {key}. If it was just re-emitted, it was re-emitted "
            "without --diagnostic-version full_marginal_v2 and the pin went with it.")
        manifest = json.loads(str(z[key]))
    assert manifest["evaluation_version"] == "full_marginal_v2"
    assert DV.verify_manifest(manifest) is True
