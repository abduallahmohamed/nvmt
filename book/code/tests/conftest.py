"""Skips for the public repository: tests that need files which are not published, or a dataset you may not have."""
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
NEEDS_MANUSCRIPT = {
    "test_every_gold_answer_passes_its_own_checks", "test_the_arm_builder_still_runs_and_all_its_anchors_resolve",
    "test_the_artifact_reproduces_from_its_sources_unless_a_source_has_moved",
    "test_the_arm_manifest_records_every_source_hash",
    "test_the_builder_refuses_to_overwrite_the_committed_specialization_artifact"}

FULL_MODE_ONLY = {"test_baseline_recomputed_from_source_reproduces_the_cache",
                  "test_end_to_end_publish_goes_to_a_redirected_directory"}


def _has_earable():
    from sim.loaders import earable
    try:
        earable.earable_root()
        return True
    except Exception:
        return False


def pytest_collection_modifyitems(items):
    manuscript = (ROOT / "book/notation.tex").exists()
    earable = None
    for item in items:
        name = item.originalname or item.name
        if name in NEEDS_MANUSCRIPT and not manuscript:
            item.add_marker(pytest.mark.skip(reason="needs the book's LaTeX source, which is not published"))
        elif name in FULL_MODE_ONLY and os.environ.get("NVMT_FAST"):
            item.add_marker(pytest.mark.skip(reason="no fast version: run without NVMT_FAST"))
        elif "11_drift_detection" in item.name:
            earable = _has_earable() if earable is None else earable
            if not earable:
                item.add_marker(pytest.mark.skip(reason="needs the Earable dataset (see sim/loaders/earable.py)"))
