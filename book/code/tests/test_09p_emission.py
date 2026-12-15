"""MP-R21 emission id: every `09p_*` sidecar is stamped at emit time by ONE helper.

Three checks. The helper itself (shape, no wall clock, degrades outside git). Every
`09p_*` emitter that writes a `.prov.json` or `.run.json` calls it. And a RATCHET over
the committed sidecars: each one either carries the stamp or is listed in `NEXT_EMIT`,
and a listed one that has since been re-emitted fails until it is struck off, so the
list can only shrink. The RW2-R7 caches were frozen when the stamp landed (2026-09-22),
so they get it at their next emit, never by a re-emit done only for this field.
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

from prediction import sidecar as SC

CODE = Path(__file__).resolve().parents[1]
DATA = CODE.parent / "figures" / "data"

# Committed before the stamp existed; each gains it at its next emit (RW2-R7 freeze).
NEXT_EMIT = {
    # 09p_case_study / 09p_doublecount struck: stamped at the RW3-J5 re-emit (2026-11-14)
    "09p_horizon.prov.json", "09p_horizon_fast.prov.json",
    "09p_horizon_error.prov.json", "09p_horizon_error_fast.prov.json",
    "09p_predictor_cost.prov.json", "09p_predictor_cost_fast.prov.json",
    "09p_forecast_head_car.run.json", "09p_forecast_head_car_fast.run.json",
    "09p_forecast_head_car_own_backbone.run.json",
    "09p_forecast_head_car_own_backbone_fast.run.json",
    "09p_forecast_head_ped.run.json", "09p_forecast_head_ped_fast.run.json",
}
# Not written by a `09p_*` emitter in this package, so not this helper's to stamp.
OTHER_WRITER = {
    # simulation-expert's dataset emitter; its own `git_commit` field is its id.
    "09p_comma2k19_routes_real.prov.json",
}
# Emitters still in flight in another lane when the stamp landed; they stamp their
# own `git_commit` and should adopt `SC.emission_stamp()` when they are committed.
PENDING_ADOPTION = {"09p_car_p90_audit.py"}


def test_emission_stamp_shape_and_determinism():
    a, b = SC.emission_stamp(), SC.emission_stamp()
    assert a == b                                   # no wall clock: same tree, same bytes
    assert set(a) == {"emission_id", "git_tree_dirty", "emission_note"}
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CODE, text=True).strip()
    assert a["emission_id"] == head
    assert isinstance(a["git_tree_dirty"], bool)


def test_emission_stamp_degrades_outside_git(tmp_path):
    s = SC.emission_stamp(repo=tmp_path)
    assert s["emission_id"] == "unknown" and s["git_tree_dirty"] is None


def test_every_09p_emitter_stamps_through_the_helper():
    missing = []
    for p in sorted(CODE.glob("09p_*.py")):
        if p.name in PENDING_ADOPTION:
            continue
        src = p.read_text()
        writes = re.search(r"\.(prov|run)\.json", src)
        if writes and "SC.emission_stamp()" not in src:
            missing.append(p.name)
    assert not missing, f"09p emitters writing a sidecar without the MP-R21 stamp: {missing}"


def test_committed_09p_sidecars_ratchet():
    unstamped, stale_list = [], []
    for p in sorted(DATA.glob("09p_*.json")):
        if p.name in OTHER_WRITER or not re.search(r"\.(prov|run)\.json$", p.name):
            continue
        if any(p.name.startswith(Path(e).stem) for e in PENDING_ADOPTION):
            continue
        stamped = "emission" in json.loads(p.read_text())
        if not stamped and p.name not in NEXT_EMIT:
            unstamped.append(p.name)
        if stamped and p.name in NEXT_EMIT:
            stale_list.append(p.name)
    assert not unstamped, f"committed 09p sidecars with no emission id: {unstamped}"
    assert not stale_list, f"re-emitted and stamped; strike from NEXT_EMIT: {stale_list}"


@pytest.mark.parametrize("name", sorted(OTHER_WRITER))
def test_other_writer_sidecars_still_carry_a_commit(name):
    p = DATA / name
    if not p.exists():
        pytest.skip(f"{name} not on disk")
    assert json.loads(p.read_text()).get("git_commit")
