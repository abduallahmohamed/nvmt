"""Ch11 -- dataset lifecycle as runnable code: data cards + a versioning manifest.

`sec:pa-dataset-lifecycle` argues that a dataset is a versioned artifact with a
provenance record, a stated composition, and a retirement policy -- not a folder.
This module is the argument in executable form, and the book applies it to its
OWN datasets, which is the only honest way to make the point.

Shape of the card follows the two sources the chapter cites: Gebru et al.,
*Datasheets for Datasets* (CACM 64(12):86-92, doi:10.1145/3458723) for the
question set (motivation, composition, collection, uses, distribution,
maintenance), and Pushkarna, Zaldivar & Kjartansson, *Data Cards* (FAccT 2022,
doi:10.1145/3531146.3533231) for the operational half -- versions, lifecycle,
retirement. Neither paper prescribes a file format; the FIELDS below are ours,
and are chosen so that every one of them can be FILLED FROM DATA WE ALREADY
HAVE (the `.prov.json` sidecar plus the cache's `span` and `definitions`),
because a card that has to be written by hand is a card that goes stale.

RETIREMENT RULE (Maestro ruling CH11-R2): a dataset version is retired from the
LEADERBOARD, never from the REGRESSION SUITE. Dropping an old version out of the
regression suite is how a system silently loses a capability it used to have, so
`retire()` clears `in_leaderboard` and deliberately leaves `in_regression_suite`
alone. Passing `drop_from_regression=True` is possible and logs a loud reason,
because sometimes a dataset really must go (a licence lapses); it is never the
default.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


def content_hash(path: Path) -> str:
    """SHA-256 of the file's bytes. The manifest is keyed on this, so 'version 2'
    is a statement about CONTENT, not about who last edited a name."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def short(h: str, n: int = 12) -> str:
    return h[:n]


@dataclass
class DatasetVersion:
    """One immutable, hash-keyed version of one dataset as the book uses it."""
    dataset_id: str
    version: str
    content_hash: str
    artifact: str                      # repo-relative path of the cached artifact
    emitter: str                       # the script that produced it
    span: str                          # WHICH POPULATION (R4.18)
    data_source_kind: str              # "real" | "synthetic" | "mixed"
    license: str
    citation: str
    n_units: Optional[int] = None      # trials / tracks / sessions, whatever the unit is
    unit_name: str = "unit"
    definitions: dict = field(default_factory=dict)
    supersedes: Optional[str] = None   # "<dataset_id>@<version>"
    change_reason: str = ""
    in_leaderboard: bool = True
    in_regression_suite: bool = True
    retired_reason: str = ""
    span_source: str = "none"          # "sidecar" | "cache" | "none"  (R4.18 audit)

    @property
    def key(self) -> str:
        return f"{self.dataset_id}@{self.version}"

    @property
    def status(self) -> str:
        if self.in_leaderboard:
            return "active"
        return "retired-from-leaderboard" if self.in_regression_suite else "withdrawn"


class Manifest:
    """A hash-keyed registry of dataset versions, with an explicit retirement path."""

    def __init__(self):
        self._v: dict[str, DatasetVersion] = {}
        self.log: list[str] = []

    def add(self, v: DatasetVersion) -> DatasetVersion:
        if v.key in self._v:
            raise ValueError(f"{v.key} already registered -- a version is immutable; "
                             "bump the version rather than overwriting it")
        self._v[v.key] = v
        self.log.append(f"add {v.key} hash={short(v.content_hash)} "
                        f"kind={v.data_source_kind} n={v.n_units}")
        return v

    def get(self, key: str) -> DatasetVersion:
        return self._v[key]

    def versions(self, dataset_id: str) -> list[DatasetVersion]:
        return [v for v in self._v.values() if v.dataset_id == dataset_id]

    def leaderboard(self, dataset_id: str) -> list[DatasetVersion]:
        return [v for v in self.versions(dataset_id) if v.in_leaderboard]

    def regression_suite(self) -> list[DatasetVersion]:
        return [v for v in self._v.values() if v.in_regression_suite]

    def retire(self, key: str, reason: str, *, drop_from_regression: bool = False):
        """Retire a version FROM THE LEADERBOARD. The regression suite keeps it
        unless the caller explicitly says otherwise (CH11-R2): a version that
        leaves the regression suite takes its capability with it."""
        v = self._v[key]
        v.in_leaderboard = False
        v.retired_reason = reason
        self.log.append(f"retire {key} from leaderboard: {reason}")
        if drop_from_regression:
            v.in_regression_suite = False
            self.log.append(
                f"WITHDRAW {key} from the regression suite too: {reason} -- this is the "
                "dangerous one; nothing now tests the behaviour this version covered")
        return v

    def verify(self, root: Path) -> list[str]:
        """Re-hash every registered artifact and report drift. A manifest that is
        never verified is a manifest that quietly describes files that changed."""
        problems = []
        for v in self._v.values():
            p = root / v.artifact
            if not p.exists():
                problems.append(f"MISSING {v.key}: {v.artifact}")
                continue
            h = content_hash(p)
            if h != v.content_hash:
                problems.append(f"DRIFT {v.key}: recorded {short(v.content_hash)} "
                                f"on disk {short(h)}")
        return problems

    def to_json(self) -> str:
        return json.dumps(
            {"versions": [asdict(v) | {"status": v.status} for v in self._v.values()],
             "log": self.log}, indent=2, sort_keys=False)


# --------------------------------------------------------------------------
def _as_paths(value) -> list:
    """Every shape of `cached_arrays` in this repo, normalised to a list of paths.
    Bare string, list of strings, or the legacy nested form."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    out = []
    if isinstance(value, (list, tuple)):
        for v in value:
            out.extend(_as_paths(v))
    elif isinstance(value, dict):
        for v in value.values():
            out.extend(_as_paths(v))
    return out


def from_prov(prov_path: Path, repo_root: Path, *, dataset_id: str, version: str,
              n_units=None, unit_name="unit", **over) -> DatasetVersion:
    """Build a version record from a committed `.prov.json` sidecar + its cache.

    Everything here is READ, never re-typed: the whole point of the lifecycle
    section is that the card is derivable from artifacts the pipeline already
    emits. Anything the sidecar does not carry comes back as an explicit
    "NOT RECORDED" so a gap in the provenance shows up in the card as a gap,
    rather than being papered over with a plausible sentence."""
    prov = json.loads(prov_path.read_text())
    ds = prov.get("data_source", {})
    # Same normalisation as the card's scan, and for the same reason: three shapes of
    # `cached_arrays` exist in this repo (bare path, list of paths, legacy nested) and
    # a non-string here would raise inside `repo_root / art` two lines down. Falling
    # back to the sidecar's own stem is the honest recovery when none resolves -- it is
    # what the artifact is called.
    art = ""
    for cand in _as_paths(prov.get("cached_arrays")):
        if (repo_root / cand).exists():
            art = cand
            break
    if not art:
        # THE CACHE BESIDE THE SIDECAR, extension included. This used to drop the
        # `.npz`: `<name>.prov.json` -> `with_suffix("")` -> `<name>.prov` ->
        # `<name>`, a path that never exists, so the "honest recovery" recovered
        # nothing and every field below came back ARTIFACT-MISSING. Found while
        # repairing MP-R23, by feeding this function the OLD `cached_arrays` shape
        # (a list of key names) that a pinned Chapter 13 emitter still writes --
        # the one input the fallback exists for. A fallback that has never been
        # exercised has never been tested.
        stem = prov_path.name[: -len(".prov.json")]
        art = str((prov_path.parent / f"{stem}.npz"))
    art_path = repo_root / art
    try:
        art = str(art_path.relative_to(repo_root))
    except ValueError:
        pass
    span, span_source = prov.get("span"), "sidecar"
    if not span:
        span, span_source = _span_from_cache(art_path)
    kw = dict(
        dataset_id=dataset_id,
        version=version,
        content_hash=content_hash(art_path) if art_path.exists() else "ARTIFACT-MISSING",
        artifact=art,
        emitter=prov.get("script", "NOT RECORDED"),
        span=span or "NOT RECORDED",
        span_source=span_source,
        data_source_kind=ds.get("kind", "NOT RECORDED"),
        license=ds.get("license", "NOT RECORDED"),
        citation=ds.get("citation", ds.get("dataset", "NOT RECORDED")),
        n_units=n_units,
        unit_name=unit_name,
        definitions=prov.get("definitions", {}) if isinstance(prov.get("definitions"), dict) else {},
    )
    kw.update(over)
    return DatasetVersion(**kw)


def _span_from_cache(art_path: Path):
    """Look for the span WHERE THE BOOK'S OWN GATE LOOKS.

    `sim.cache.require_span` accepts a cache as compliant when it carries a
    TEXT-valued key whose name contains "span" or "clip". Using any looser rule
    here (e.g. any key containing "span") would count `temp_span_C`, a temperature
    range, as a population statement -- and an audit that counts the wrong thing is
    worse than no audit. So this applies exactly the gate's rule.
    """
    if not art_path.exists() or art_path.suffix != ".npz":
        return None, "none"
    try:
        import numpy as _np
        z = _np.load(art_path, allow_pickle=True)
        for k in z.files:
            if ("span" in k.lower() or "clip" in k.lower()):
                v = z[k]
                if v.dtype.kind in "US" and v.shape == ():
                    return str(v), "cache"
    except Exception:
        return None, "none"
    return None, "none"


CARD_TEMPLATE = """\
================================================================================
DATA CARD  --  {dataset_id}  version {version}          status: {status}
================================================================================
IDENTITY
  content hash      {hash_full}
  artifact          {artifact}
  produced by       {emitter}
  supersedes        {supersedes}
  change reason     {change_reason}

COMPOSITION  (what population is inside)
  span              {span}
  units             {n_units} {unit_name}
  source kind       {data_source_kind}

PROVENANCE AND TERMS
  license           {license}
  citation          {citation}

DEFINITIONS  (quantities with more than one defensible form)
{definitions}

LIFECYCLE
  on leaderboard    {in_leaderboard}
  in regression     {in_regression_suite}
  retired because   {retired_reason}

KNOWN LIMITS  (stated by the producer; absence here means nobody wrote them down)
{limits}
================================================================================
"""


def render_card(v: DatasetVersion, limits: Optional[list[str]] = None) -> str:
    defs = "\n".join(f"  - {k}: {_wrap(str(val), indent=4)}"
                     for k, val in v.definitions.items()) or "  (none recorded)"
    lim = "\n".join(f"  - {_wrap(x, indent=4)}" for x in (limits or [])) \
        or "  (none recorded)"
    return CARD_TEMPLATE.format(
        dataset_id=v.dataset_id, version=v.version, status=v.status,
        hash_full=v.content_hash, artifact=v.artifact, emitter=v.emitter,
        supersedes=v.supersedes or "-", change_reason=v.change_reason or "-",
        span=_wrap(v.span), n_units=v.n_units if v.n_units is not None else "?",
        unit_name=v.unit_name, data_source_kind=v.data_source_kind,
        license=v.license, citation=_wrap(v.citation),
        definitions=defs, in_leaderboard=v.in_leaderboard,
        in_regression_suite=v.in_regression_suite,
        retired_reason=_wrap(v.retired_reason) if v.retired_reason else "-", limits=lim)


def _wrap(text: str, width: int = 62, indent: int = 20) -> str:
    import textwrap
    lines = textwrap.wrap(text, width=width) or [""]
    pad = " " * indent
    return ("\n" + pad).join(lines)
