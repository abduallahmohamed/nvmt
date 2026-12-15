"""Data-origin cache -- drop-in match for `book/figures/plotstyle.py`'s
`cache()` (same `.npz` files under `book/figures/data/`, same
`BOOK_REFRESH_DATA=1` escape hatch), but importable from `book/code/sim`
without pulling in matplotlib/scienceplots. Chapter + figure scripts can
use either `plotstyle.cache` or `sim.cache.cache` interchangeably against
the same directory -- keeping ONE cached-origin convention per
`book/STYLEGUIDE.md` ("Keep the origin").

Values may be numpy arrays (stored as-is) OR nested dict/scalars that
`np.savez` can hold as 0-d object arrays (e.g. floats, small dicts) --
for anything more structured (IMUSample.truth, IMUSample.meta), prefer
`cache_sample()` below, which (de)serializes an IMUSample/MagSample.
"""
import os
from pathlib import Path
from dataclasses import asdict
import numpy as np

# book/code/sim/cache.py -> parents: sim, code, book(inner) -> book/figures/data
#
# `NVMT_DATA_DIR` redirects the whole cached-origin directory somewhere else. It exists for
# ONE reason: the chapter-script smoke test (`tests/test_chapter_scripts.py`) runs sixteen
# emitters for real, and without a redirect every `pytest` run silently RE-PUBLISHES the
# committed `_fast` caches under `book/figures/data/`. That is how two Ch7/Ch8 caches were
# republished by a test run on 2026-07-29. Read at import, so a subprocess launched with the
# variable set picks it up and an in-process test session does not.
DATA_DIR = Path(os.environ.get("NVMT_DATA_DIR")
                or Path(__file__).resolve().parents[2] / "figures" / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def require_span(name: str, arrays: dict) -> None:
    """Every cache must say WHICH POPULATION it was computed over (MAESTRO RULING
    R4.18). Enforced at the mechanism rather than by convention, because the defect
    it prevents is invisible by construction: two caches computed over different
    spans are each internally consistent, every number in both looks healthy, and
    they disagree only in the face of a reader comparing two figures. In Ch7 that
    cost a factor of two on a baseline error before anyone noticed.

    A `span` field must be TEXT naming the span or clip, under the EXACT key
    `span`. A duration does not count: "3663 s" does not tell anyone which
    samples were included. A `definitions` field is required in addition
    wherever a metric admits more than one defensible definition (a speed can
    be net displacement over a window, a boxcar of instantaneous speed, or a
    raw per-sample difference, and they disagree).

    EXACT key, not a name match (2026-08-26, Ivy's find): this gate used to
    accept ANY str-valued key whose name contained "span" or "clip", so a
    time-range key of that shape (`clip_window`, `span_s`) false-passed while
    saying nothing about the population. Tightened only after a pre-check
    confirmed every live cache carries an exact `span` key (173/173; the two
    TUM-VI exceptions write theirs in the producer and land on re-emission).
    """
    span = arrays.get("span")
    if not isinstance(span, (str, np.str_)):
        near = sorted(k for k in arrays
                      if "span" in k.lower() or "clip" in k.lower())
        hint = (f" Keys {near} merely CONTAIN 'span'/'clip' -- rename the one "
                "that names the population to exactly `span`." if near else "")
        raise ValueError(
            f"cache '{name}' has no textual `span` field. Add one naming the "
            "population, e.g. span='ULISS 6 tracks, truth CLIPPED to the inertial "
            "record'. A duration is not a span (R4.18)." + hint)


# ==========================================================================
# DESIGN NOTE: why `cache()` still keys on EXISTENCE and not on a source sha
# (coder-expert, 2026-08-26, final review. Considered and DECLINED for now, with
# the blocking reason measured rather than assumed.)
# ==========================================================================
# The known weakness of this function is that it returns a cache because the FILE
# EXISTS, never asking whether the code or the inputs that produced it have moved.
# That is the root cause of a whole defect class in this book: a stale cache is
# indistinguishable from a fresh one, `require_span` never runs on a cache that is
# not rewritten, and `tests/test_chapter_scripts.py`'s determinism check compares
# snapshots of files nothing recomputed.
#
# The obvious repair is to record a sha over (emitter source, input caches) beside
# each artifact and recompute when it moves. It is the right design and it is NOT
# safe to switch on today, for a reason that is a measurement rather than a worry:
#
#   109 COMMITTED CACHES CARRY NO `span`, AND EVERY ONE OF THEM IS Ch1-Ch6.
#   They predate R4.18. Because nothing recomputes them, they have never been put
#   through `require_span`; the moment one IS recomputed, this function REFUSES to
#   write it (verified directly: delete `02_gyro_stillness_fast.npz`, re-run its
#   emitter, and it raises rather than emitting).
#
# So source-sha invalidation would, on its first run, try to regenerate those 109
# and refuse on all of them -- turning a silent debt into a hard stop across six
# chapters, during final review, with no way to build the book until every span is
# written. The correct order is:
#
#   1. write real spans for the 109 (owner by owner: a span is a claim about WHICH
#      SAMPLES were included, so it cannot be generated);
#   2. THEN set `BOOK_REFRESH_DATA=1` in the chapter-script test so the determinism
#      check stops comparing files to themselves;
#   3. THEN add source-sha invalidation here, with the debt already paid.
#
# `book/code/tests/cache_span_debt.json` is the ledger for step 1 and it is
# self-clearing: an entry that gains a span is reported stale. When that file is
# empty, this note is the specification for the change.
#
# Recorded HERE, in the function it concerns, rather than in a memory file: the next
# person to notice the existence-only weakness will be reading this source.


def csv_name(filename: str, fast: bool = None) -> str:
    """Arm-correct filename for a CSV published BESIDE a cache (MAESTRO RULING,
    2026-08-26). Caches are arm-suffixed by convention -- `X.npz` is the full run and
    `X_fast.npz` the smoke run -- but the CSV tables written alongside them were NOT,
    so both arms wrote the SAME file and whichever ran last won, with nothing recording
    which one did.

    That is not a hypothetical. Hashing each Ch1 emitter's output on both arms against
    what shipped found THREE OF FOUR committed tables byte-identical to their FAST
    output, including `01_noise_budget_table.csv`, which fills `tab:noise-budget` -- a
    table whose own caption calls it "the chapter's product". A reader running the smoke
    test to check the book was silently overwriting the book's numbers with it.

    It is also why `01_mag_calibration_table.csv` "drifted twice" in one day: the drift
    was an arm, not a date.

    Use as `FIGDATA / csv_name("01_noise_budget_table.csv")`. `fast` defaults to the
    NVMT_FAST environment variable so a caller cannot forget to pass it.
    """
    if fast is None:
        fast = os.environ.get("NVMT_FAST", "0") == "1"
    if not fast:
        return filename
    stem, dot, ext = filename.rpartition(".")
    if not dot:                                     # no extension: suffix the whole name
        return f"{filename}_fast"
    return f"{stem}_fast{dot}{ext}"


def cache(name: str, compute, *, enforce_span: bool = True):
    """Identical contract to plotstyle.cache: `compute` is a zero-arg
    function returning a dict of arrays; result is cached to
    `book/figures/data/<name>.npz` and returned as a dict of numpy arrays.

    `enforce_span` applies R4.18's span rule to anything written through here. It is
    a keyword rather than unconditional only so that pre-R4.18 callers can be
    migrated deliberately; new callers should leave it alone."""
    p = DATA_DIR / f"{name}.npz"
    if p.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        z = np.load(p, allow_pickle=True)
        return {k: z[k] for k in z.files}
    d = compute()
    if enforce_span:
        require_span(name, d)
    np.savez(p, **d)
    print(f"cached data {p}")
    return d


def cache_sample(name: str, compute):
    """Cache an IMUSample/MagSample (or any dataclass with array + dict
    fields) by flattening it into an npz-friendly dict, then rebuild it on
    load. `compute` is a zero-arg fn returning the dataclass instance.
    Returns the (possibly reloaded) dataclass instance.
    """
    p = DATA_DIR / f"{name}.npz"
    if p.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        z = np.load(p, allow_pickle=True)
        cls_name = str(z["__class__"])
        fields = {k: z[k] for k in z.files if k != "__class__"}
        return _rebuild(cls_name, fields)
    obj = compute()
    d = asdict(obj)
    d["__class__"] = type(obj).__name__
    np.savez(p, **d)
    print(f"cached data {p}")
    return obj


def _rebuild(cls_name: str, fields: dict):
    from .schema import IMUSample, MagSample
    cls = {"IMUSample": IMUSample, "MagSample": MagSample}[cls_name]
    kwargs = {}
    for k, v in fields.items():
        if v.shape == () and v.dtype == object:
            kwargs[k] = v.item()
        else:
            kwargs[k] = v
    return cls(**kwargs)
