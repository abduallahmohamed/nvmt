"""Pins the comma2k19 GNSS fix-latency constant (MAESTRO RULING RW2-R7) to its derivation
`book/code/comma2k19_timing_audit.py`. Skips offline: the three demo parquets (MIT) must
already be in the local Hugging Face cache; nothing is fetched by the test."""
from pathlib import Path
import importlib.util
import sys

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
from sim.loaders import comma2k19 as C   # noqa: E402


def _cached_parquets():
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return None
    out = []
    for f in C.DEMO_FILES:
        p = try_to_load_from_cache(C.HF_REPO, f, repo_type="dataset")
        if not isinstance(p, str):
            return None
        out.append(Path(p))
    return out


def test_published_latency_equals_its_derivation():
    paths = _cached_parquets()
    if paths is None:
        pytest.skip("comma2k19 demo parquets not in the local HF cache")
    spec = importlib.util.spec_from_file_location("audit", CODE / "comma2k19_timing_audit.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    segs = audit.load_segments(paths)
    assert len(segs) == 64
    assert round(audit.estimate_latency(segs), 4) == C.GNSS_FIX_LATENCY_S
    assert audit.audit_counts(segs) == (C.AUDIT_N_SEGMENTS, C.AUDIT_N_FIXES,
                                        C.AUDIT_N_SEGMENTS_INTERCEPT_FIT)


def test_loader_applies_the_latency_exactly_once():
    z = np.load(CODE.parent / "figures" / "data" / "04_comma2k19_vehicle_seg_real.npz")
    if "gnss_t_arrival_s" not in z.files:
        pytest.skip("extraction cache predates RW2-R7")
    assert np.allclose(z["gnss_t_arrival_s"] - z["gnss_t_s"], C.GNSS_FIX_LATENCY_S, atol=1e-12, rtol=0)
