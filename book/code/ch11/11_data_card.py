#!/usr/bin/env python3
"""Ch11 U3 -- the dataset lifecycle as a real artifact.

`sec:pa-dataset-lifecycle` says a dataset is a versioned, hash-keyed artifact with
a card, a composition statement and a retirement policy. This emitter applies that
to THE BOOK'S OWN DATASETS, which is the only version of the claim we are entitled
to make: every field of every card below is read from a committed `.prov.json`
sidecar and its cache, never hand-written.

Three things happen here.

1. A MANIFEST is built over every committed cache the book publishes, keyed on the
   SHA-256 of the artifact's bytes, and then VERIFIED against the files on disk.
   The verification pass is the point: a manifest nobody re-hashes is a manifest
   that quietly describes files that have changed underneath it.

2. A DATA CARD is printed for the book's real anchors (BROAD, ULISS) and for a
   documented-synthetic cache, so the card format is exercised on all three
   source kinds, including the awkward one.

3. A REAL v1 -> v2 VERSION BUMP, with the same estimator scoring differently on
   the two versions. Not a hypothetical:
      v1 = the 13 undisturbed BROAD trials Ch3 `sec:af-benchmark` scores;
      v2 = the full 39-trial population Ch11 U1 scores.
   Identical filter, identical gains, identical error metric -- only the dataset
   version moves, and the headline number moves with it. The card records WHY,
   which is the entire mechanism by which a leaderboard number stays meaningful
   after the data underneath it changes. v1 is then RETIRED FROM THE LEADERBOARD
   and deliberately KEPT IN THE REGRESSION SUITE (CH11-R2).

Run:
    python3 book/code/ch11/11_data_card.py
Requires `11_lab_vs_field.npz` (U1) for the version-bump scores.
Emits: book/figures/data/11_dataset_manifest.npz (+ .prov.json)
       and the rendered cards to stdout (the chapter quotes them verbatim).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parent
sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(HERE))

from sim import cache                                   # noqa: E402
import broad_population as pop                          # noqa: E402
from datacard import (Manifest, DatasetVersion, from_prov, render_card,   # noqa: E402
                      content_hash, short)

REPO_ROOT = CODE_DIR.parents[1]                 # repo root (contains book/)
REPO_FIGDATA = CODE_DIR.parent / "figures" / "data"
FIGDATA = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260822
CACHE_NAME = "11_dataset_manifest"
U1_CACHE = "11_lab_vs_field"

# Limits a producer has to write down because no artifact can infer them.
BROAD_LIMITS = [
    "Handheld LAB recording with an optical reference, not field telemetry: one "
    "device (myon aktos-t), one site (TU Berlin), one operator protocol. The "
    "lab-vs-field gap it measures is lab-clean vs lab-DISTURBED, which is a lower "
    "bound on a real field gap and not an estimate of one.",
    "Optical truth is NaN outside the `movement` mask, so every statistic is "
    "conditioned on that mask and a claim about the still phases needs a different "
    "reference.",
    "39 trials is a small population: a per-trial percentile has n=23 or n=16 "
    "behind it and deserves an interval, never a bare number.",
    "Magnetic disturbances are STAGED (magnets at stated distances, an office). "
    "They are a dose-graded stand-in for a real user's environment, not a sample "
    "of one.",
]
GSDC_LIMITS = [
    "NO URBAN CANYON AND NO PER-TRACE ENVIRONMENT LABEL. The host describes the "
    "whole corpus as Bay Area highway with open sky and small portions of sparse "
    "buildings, overpasses or trees, and the measured truth agrees: median ground "
    "speed is 25-34 m/s on every trace in the subset. A per-environment claim has "
    "to be made over EPOCHS inside a highway drive, and the contrast is "
    "open-highway versus partly-obstructed-highway.",
    "THE OBVIOUS ENVIRONMENT PROXY IS DEVICE-CONFOUNDED, measured: three phones on "
    "one dashboard 20 cm apart, over 1665 epochs common to all three, split 0.88 "
    "versus 0.02 low-sky under one satellite-count threshold. Segment within a "
    "phone; never read a satellite-count difference across devices as a sky "
    "difference.",
    "INERTIAL PRESENCE IS NOT INERTIAL COVERAGE. 8 of the 11 traces carry an "
    "inertial stream and only 6 cover more than 90 % of their drive; the two Mi8 "
    "streams stop after about three minutes. Two further traces carry no bias "
    "columns at all, so their streams are uncalibrated. Filter on "
    "`imu_coverage_frac`, not on `has_imu`.",
    "THE DEVICE FRAME IS NOT THE VEHICLE FRAME and the dashboard mounting is not "
    "published, so any navigation use owes a device-to-vehicle alignment estimated "
    "from the data. The loader ships one and reports its own fit quality rather "
    "than assuming a rotation.",
    "TRUTH IS THE SAME MODALITY, better instrumented: a post-processed NovAtel SPAN "
    "GNSS/INS solution with base stations, lever-arm compensated to the phone. It "
    "is the right reference for a phone's positioning error and it is NOT an "
    "independent modality, so it cannot arbitrate a claim about GNSS itself.",
    "The subset is 11 of the competition's 73 TRAINING traces. The 45 test traces "
    "have no public truth at all, so nothing here generalises to them.",
]
ULISS_LIMITS = [
    "Truth is a foot-mounted reference and is 2D HORIZONTAL; no vertical claim can "
    "be scored against it.",
    "ONE carry mode. It is not a population over how people hold a device, so it "
    "cannot support any mount-shift claim.",
    "The magnetometer is in the sensor's native units, not physical microtesla, "
    "until the shipped factory calibration is applied.",
]


def _as_paths(value) -> list:
    """Every shape of `cached_arrays` in this repo, normalised to a list of paths.

    Bare string, list of strings, or the legacy nested form; anything that is not a
    string is dropped rather than raising, because a registry's job is to register what
    it can and NAME what it cannot. Entries that merely look wrong are filtered by the
    caller's existence check, which is the honest test: a path is a path if it resolves.
    """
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


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def build_manifest():
    """Register every committed cache that carries a provenance sidecar."""
    m = Manifest()
    provs = sorted(REPO_FIGDATA.glob("*.prov.json"))
    registered, skipped = [], []
    for pth in provs:
        try:
            prov = json.loads(pth.read_text())
        except Exception as e:
            skipped.append((pth.name, f"unreadable sidecar: {e}"))
            continue
        if pth.name == f"{CACHE_NAME}.prov.json":
            # A manifest cannot register itself: its own hash is fixed BEFORE the
            # cache is written, so it would report DRIFT against itself on every
            # subsequent run. Named here rather than silently filtered.
            skipped.append((pth.name, "the manifest's own artifact -- self-registration "
                                      "would drift against itself every run"))
            continue
        # NORMALISE BEFORE RESOLVING. Three shapes of `cached_arrays` exist in this
        # repo and all three are legitimate: a bare path string (Chapter 9), a list of
        # paths (Chapters 1 and 11, and now Chapter 13's shared writer), and the
        # legacy nested form. Six Chapter 13 sidecars once carried the cache's KEY
        # NAMES there instead, and `REPO_ROOT / <list of key names>` is a TypeError
        # that took this entire card down rather than skipping one sidecar.
        #
        # The emitter fix removed that CAUSE; this removes the CLASS. A registry that
        # dies on one malformed entry registers nothing, while one that normalises
        # what it can and skips the rest with a reason still registers the other
        # hundred and NAMES what it could not read.
        arts = _as_paths(prov.get("cached_arrays"))
        resolved = [a for a in arts if (REPO_ROOT / a).exists()]
        if not resolved:
            why = ("no `cached_arrays` entry at all" if not arts else
                   f"`cached_arrays` names {len(arts)} entr"
                   f"{'y' if len(arts) == 1 else 'ies'}, none of which is a path that "
                   "exists on disk (key names belong in `cache_keys`)")
            skipped.append((pth.name, why))
            continue
        art = resolved[0]
        v = from_prov(pth, REPO_ROOT, dataset_id=pth.name[:-len(".prov.json")],
                      version="as-committed")
        m.add(v)
        registered.append(v)
    return m, registered, skipped


def version_bump(m: Manifest):
    """The real v1 -> v2 bump, scored with one estimator on two dataset versions."""
    u1 = np.load(FIGDATA / f"{U1_CACHE}.npz", allow_pickle=True)
    trials = [str(t) for t in u1["trials"]]
    ch3 = pop._ch3_harness()
    v1_trials = list(ch3.UNDISTURBED)                  # Ch3's lab subset, 13 trials
    v2_trials = list(pop.ALL_TRIALS)                   # Ch11's full population, 39

    def score(method, names):
        arr = np.asarray(u1[f"{method}__per_trial_total_rmse_deg"], float)
        idx = [trials.index(t) for t in names if t in trials]
        v = arr[idx]
        return {"n": len(v), "p50": float(np.percentile(v, 50)),
                "p90": float(np.percentile(v, 90)), "max": float(np.max(v)),
                "mean": float(np.mean(v))}

    npz = FIGDATA / f"{U1_CACHE}.npz"
    h = content_hash(npz)

    def composition_hash(names):
        """Key an EVALUATION SET on its composition, not on the score file. v1 and
        v2 are scored out of the same cache, so hashing that file would give the
        two versions one hash and destroy the thing the manifest exists to track."""
        import hashlib
        return hashlib.sha256("\n".join(sorted(names)).encode()).hexdigest()
    scores = {}
    for method in ("EKF_thischapter", "VQF"):
        scores[method] = {"v1": score(method, v1_trials), "v2": score(method, v2_trials)}

    v1 = m.add(DatasetVersion(
        dataset_id="broad-attitude-eval", version="v1-lab-subset",
        content_hash=composition_hash(v1_trials), artifact=_rel(npz),
        emitter="book/code/03_attitude_benchmark.py (subset definition) + "
                "book/code/ch11/11_lab_vs_field.py (scores)",
        span=f"BROAD, the {len(v1_trials)} UNDISTURBED trials Ch3 sec:af-benchmark "
             "scores for its table. Clean rotations and translations only; no "
             "magnetic disturbance, no office environment, no magnet.",
        data_source_kind="real", license="CC-BY-4.0",
        citation="Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, "
                 "doi:10.3390/data6070072",
        n_units=len(v1_trials), unit_name="trials",
        definitions={"score": "per-trial total attitude RMSE (deg) over BROAD's "
                              "movement mask, constant heading offset aligned out"},
        change_reason="initial evaluation set: the trials the filter comparison needs."))
    v2 = m.add(DatasetVersion(
        dataset_id="broad-attitude-eval", version="v2-full-population",
        content_hash=composition_hash(v2_trials), artifact=_rel(npz),
        emitter="book/code/ch11/11_lab_vs_field.py",
        span=pop.SPAN_TEXT,
        data_source_kind="real", license="CC-BY-4.0",
        citation="Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, "
                 "doi:10.3390/data6070072",
        n_units=len(v2_trials), unit_name="trials",
        definitions={"score": "per-trial total attitude RMSE (deg) over BROAD's "
                              "movement mask, constant heading offset aligned out "
                              "-- IDENTICAL to v1's definition"},
        supersedes=v1.key,
        change_reason=(
            f"composition change, not a metric change: +{len(pop.UNDISTURBED) - len(v1_trials)} "
            f"undisturbed and +{len(pop.DISTURBED)} disturbed trials, including the "
            "1-5 cm attached-magnet dose ladder and the office trials. The evaluation "
            "set now covers the conditions users produce, so the headline number moves "
            "even though the estimator and the metric did not.")))
    m.retire(v1.key,
             reason="superseded by v2-full-population: v1's composition excludes every "
                    "disturbed condition, so a leaderboard on v1 rewards filters that "
                    "have never been asked the question that matters. KEPT in the "
                    "regression suite -- v1 is the only set that isolates clean-"
                    "condition accuracy, and dropping it would let a disturbance-"
                    "hardened filter regress on the easy case unnoticed.")
    # the two membership LISTS travel out with the versions: they are what the
    # content hash is taken over, and until 2026-08-22 they were computed here and
    # then discarded, which is what made the evaluation sets unenumerable downstream.
    return v1, v2, scores, h, sorted(v1_trials), sorted(v2_trials)


def gsdc_version(m: Manifest):
    """Register the GSDC-2021 curated subset, if its inventory cache exists.

    The dataset's IDENTITY is the raw bytes on disk, which are gitignored and
    therefore not hashable by the manifest's usual route. So the content hash is
    taken over the sorted `path:md5` lines of `sim/loaders/gsdc.py`'s own
    `manifest.json` -- the same trick `composition_hash` uses for an evaluation
    set, applied to a corpus: the thing being identified is the FILE LIST, and the
    cache beside it is only a description of it.

    Returns None (with a reason) when the subset has not been downloaded, so a
    checkout without the data still builds a manifest.
    """
    import hashlib
    npz = REPO_FIGDATA / "gsdc_inventory.npz"
    if not npz.exists():
        return None, "gsdc_inventory.npz is not committed (subset not downloaded here)"
    d = np.load(npz, allow_pickle=True)
    sys.path.insert(0, str(CODE_DIR))
    from sim.loaders import gsdc as gsdc_loader
    try:
        man = gsdc_loader.read_manifest()
    except Exception as e:
        return None, f"raw-file manifest unreadable: {e}"
    lines = sorted(f"{f['path']}:{f['md5']}" for f in man["files"] if f.get("present"))
    v = m.add(DatasetVersion(
        dataset_id="gsdc-2021-subset",
        version="v1-curated-11-traces",
        content_hash=hashlib.sha256("\n".join(lines).encode()).hexdigest(),
        artifact="book/figures/data/gsdc_inventory.npz",
        emitter="book/code/ch11/gsdc_inventory.py (inventory) + "
                "book/code/sim/loaders/gsdc.py (fetch + load)",
        span=str(d["span"]),
        data_source_kind="real",
        license=str(d["license"]),
        citation=str(d["attribution"]),
        n_units=int(d["n_traces"]), unit_name="traces",
        definitions=json.loads(str(d["definitions"])),
        change_reason=(
            "initial registration. Selected so that every collection also appears in "
            "the CC-BY-4.0 standalone Google dataset, which is what makes the licence "
            "independent of the competition's own terms; and so that three phone "
            "models ride three of the four collections simultaneously, which is what "
            "makes a device-to-device comparison at matched epochs possible."),
    ))
    return v, None


def compute():
    m, registered, skipped = build_manifest()
    problems_before = m.verify(REPO_ROOT)
    v1, v2, scores, u1_hash, v1_trials, v2_trials = version_bump(m)
    # REGISTERED BUT NOT YET RE-PUBLISHED (Sable, 2026-08-22). This function is
    # committed and its card renders, but `11_dataset_manifest.npz` on disk was NOT
    # regenerated in the same change. Re-running the audit re-reads the WHOLE
    # figures/data directory, and three caches unrelated to GSDC landed during the
    # same wave, so a refresh moves numbers `sec:pa-versioning` quotes by key
    # (measured against the committed cache: registered 81 -> 84, span-in-sidecar
    # 32 -> 35, no-licence 43 -> 45, no-kind 16 -> 18, skipped 1 -> 1, verify
    # problems 0 -> 0). Per the cache-versioning ruling that is an explicit
    # versioned re-publish, not a silent regenerate, and CH11-R4 already assigns it
    # to the endgame R4.18 cache-hygiene pass. Refresh with:
    #     BOOK_REFRESH_DATA=1 python3 book/code/ch11/11_data_card.py
    # and re-fill the fieldnote in the same change.
    gsdc_v, gsdc_why = gsdc_version(m)
    if gsdc_v is None:
        skipped.append(("gsdc-2021-subset", gsdc_why))

    kinds = {}
    licenses = {}
    for v in registered:
        kinds[v.data_source_kind] = kinds.get(v.data_source_kind, 0) + 1
        licenses[v.license] = licenses.get(v.license, 0) + 1

    out = {
        "span": (f"Every committed provenance sidecar in book/figures/data "
                 f"({len(registered)} registered, {len(skipped)} skipped for want of a "
                 f"resolvable `cached_arrays` path), hashed as committed; plus the two "
                 f"versions of the broad-attitude-eval set (v1 = Ch3's "
                 f"{v1.n_units}-trial lab subset, v2 = Ch11's {v2.n_units}-trial full "
                 f"population). Registration is a statement about THESE FILES AT THIS "
                 f"COMMIT and about nothing else."),
        "seed": np.array(SEED),
        "definitions": json.dumps({
            "content_hash": "for a CACHE, the SHA-256 of the artifact's bytes; for an "
                            "EVALUATION SET (broad-attitude-eval), the SHA-256 of its "
                            "sorted trial-name list, because an evaluation set IS its "
                            "composition -- v1 and v2 are scored out of one cache file, "
                            "so hashing that file would give them one hash.",
            "span_source": "where the population statement was found: `sidecar` (the "
                           ".prov.json carries a top-level `span`), `cache` (a TEXT "
                           "span/clip key inside the .npz, which is what "
                           "sim.cache.require_span checks), or `none` (R4.18 debt). A "
                           "numeric key such as `temp_span_C` is a temperature range, "
                           "not a population, and is NOT counted.",
            "registered": "a cache whose .prov.json names a `cached_arrays` path that "
                          "exists. Caches without one are SKIPPED and counted, never "
                          "silently dropped.",
            "status": "active = on the leaderboard; retired-from-leaderboard = off the "
                      "leaderboard, still in the regression suite; withdrawn = out of "
                      "both, which takes a capability with it and needs a loud reason.",
            "score": "per-trial total attitude RMSE (deg), the SAME definition on both "
                     "versions -- the v1/v2 difference is composition, nothing else.",
            "NOT RECORDED": "a field the sidecar does not carry. It is printed as a gap "
                            "rather than filled with a plausible sentence; the count of "
                            "these is itself a provenance-quality statistic.",
        }),
        "how_to_read": json.dumps({
            "v1_trials / v2_trials": (
                "THE MEMBERSHIP OF EACH EVALUATION SET, sorted, and the only artifact in "
                "the book from which it can be recovered. `content_hash` is the SHA-256 OF "
                "THIS SORTED LIST, so the hash VERIFIES membership and these arrays ENUMERATE "
                "it; a consumer needs both and a hash alone is not a substitute for the list. "
                "v1 is a strict SUBSET of v2 (13 of the 23 undisturbed trials; v2 is all 39). "
                "READ THAT SUBSET RELATION BEFORE PLOTTING THEM AGAINST EACH OTHER: they are a "
                "set and its own superset, not two independent populations, so 13 trials appear "
                "in both and a side-by-side comparison of the two as if they were disjoint "
                "double-counts them."),
            "v1_n_trials / v2_n_trials": (
                "counts only. They were published before the lists were, and a count plus a "
                "hash is exactly the combination that looks complete and is not usable: it can "
                "confirm a list you already have and cannot give you one."),
            "bump__*": (
                "the SAME metric on the two compositions -- the v1-to-v2 difference is "
                "composition and nothing else. `*_p90_deg` moves in the OPPOSITE direction to "
                "`*_p50_deg` for the EKF arm, and that is not an improvement: on 13 values the "
                "90th percentile is nearly the maximum and on 39 it is not, so the statistic "
                "changes MEANING with the population size. Print n beside every percentile."),
        }),
        "manifest_json": m.to_json(),
        "n_registered": np.array(len(registered)),
        "n_skipped": np.array(len(skipped)),
        "skipped": np.array([f"{n}: {why}" for n, why in skipped]),
        "kind_counts": json.dumps(kinds),
        "license_counts": json.dumps(licenses),
        "n_verify_problems": np.array(len(problems_before)),
        "verify_problems": np.array(problems_before if problems_before else ["(none)"]),
        "n_span_not_recorded": np.array(sum(1 for v in registered if v.span_source == "none")),
        "n_span_in_sidecar": np.array(sum(1 for v in registered if v.span_source == "sidecar")),
        "n_span_in_cache_only": np.array(sum(1 for v in registered if v.span_source == "cache")),
        "n_license_not_recorded": np.array(
            sum(1 for v in registered if v.license == "NOT RECORDED")),
        "n_kind_not_recorded": np.array(
            sum(1 for v in registered if v.data_source_kind == "NOT RECORDED")),
        "u1_artifact_hash": u1_hash,
        "v1_key": v1.key, "v2_key": v2.key,
        "v1_n_trials": np.array(v1.n_units), "v2_n_trials": np.array(v2.n_units),
        # THE LISTS THEMSELVES, added 2026-08-22 on the figure author's request, and the
        # request was right: this cache published `composition_hash(v1_trials)` and
        # `n_units` = 13 but never the 13 NAMES, so an evaluation set defined as its own
        # composition could be VERIFIED by a consumer and not ENUMERATED by one. Which 13
        # of the 23 undisturbed trials v1 contains was recoverable from no committed
        # artifact, which made fig:pa-gap's corpus-versus-field split undrawable as
        # specified. Sorted, so the list is the same object the content hash is taken over.
        "v1_trials": np.array(v1_trials),
        "v2_trials": np.array(v2_trials),
        "version_bump_scores": json.dumps(scores),
        "gsdc_key": (gsdc_v.key if gsdc_v is not None else "NOT REGISTERED"),
        "gsdc_registered": np.array(int(gsdc_v is not None)),
        "cards": json.dumps({
            "v1": render_card(v1, BROAD_LIMITS),
            "v2": render_card(v2, BROAD_LIMITS),
            **({"gsdc": render_card(gsdc_v, GSDC_LIMITS)} if gsdc_v is not None else {}),
        }),
    }
    for method, s in scores.items():
        for ver in ("v1", "v2"):
            for stat in ("p50", "p90", "max", "mean"):
                out[f"bump__{method}__{ver}_{stat}_deg"] = np.array(s[ver][stat])
            out[f"bump__{method}__{ver}_n"] = np.array(s[ver]["n"])
        out[f"bump__{method}__p50_shift_deg"] = np.array(s["v2"]["p50"] - s["v1"]["p50"])
        out[f"bump__{method}__max_shift_deg"] = np.array(s["v2"]["max"] - s["v1"]["max"])
    return out


# --------------------------------------------------------------------------
def main():
    print("=== 11_data_card ===")
    d = cache.cache(CACHE_NAME, compute)

    def sc(k):
        return float(np.asarray(d[k]))

    print(f"\n-- MANIFEST over the book's committed caches --")
    print(f"  registered              {int(sc('n_registered'))}")
    print(f"  skipped (no artifact)   {int(sc('n_skipped'))}")
    print(f"  source kinds            {str(d['kind_counts'])}")
    print(f"  licences                {str(d['license_counts'])}")
    print(f"  verification problems   {int(sc('n_verify_problems'))}")
    for p in [str(x) for x in np.atleast_1d(d["verify_problems"])][:8]:
        print(f"      {p}")
    print(f"\n  PROVENANCE GAPS the manifest surfaces (a card cannot invent these):")
    print(f"    span in the sidecar              {int(sc('n_span_in_sidecar'))}"
          f" / {int(sc('n_registered'))}")
    print(f"    span in the cache only           {int(sc('n_span_in_cache_only'))}"
          f" / {int(sc('n_registered'))}")
    print(f"    NO span anywhere (R4.18 debt)    {int(sc('n_span_not_recorded'))}"
          f" / {int(sc('n_registered'))}")
    print(f"    caches with no recorded licence  {int(sc('n_license_not_recorded'))}"
          f" / {int(sc('n_registered'))}")
    print(f"    caches with no recorded kind     {int(sc('n_kind_not_recorded'))}"
          f" / {int(sc('n_registered'))}")
    skipped = [str(x) for x in np.atleast_1d(d["skipped"])]
    if skipped and skipped != [""]:
        print(f"\n  SKIPPED sidecars (named, not swept under the rug):")
        for x in skipped[:10]:
            print(f"    {x}")
        if len(skipped) > 10:
            print(f"    ... and {len(skipped)-10} more")

    cards = json.loads(str(d["cards"]))
    print("\n" + cards["v1"])
    print(cards["v2"])

    scores = json.loads(str(d["version_bump_scores"]))
    print("-- THE VERSION BUMP: one estimator, one metric, two dataset versions --")
    print(f"    {'estimator':22s} {'version':20s} {'n':>3s} {'P50':>7s} {'P90':>7s} "
          f"{'max':>7s} {'mean':>7s}")
    for method, s in scores.items():
        for ver in ("v1", "v2"):
            v = s[ver]
            label = "v1-lab-subset" if ver == "v1" else "v2-full-population"
            print(f"    {method:22s} {label:20s} {v['n']:>3d} {v['p50']:>7.2f} "
                  f"{v['p90']:>7.2f} {v['max']:>7.2f} {v['mean']:>7.2f}")
        print(f"    {'':22s} {'-> shift':20s} {'':>3s} "
              f"{s['v2']['p50']-s['v1']['p50']:>+7.2f} "
              f"{s['v2']['p90']-s['v1']['p90']:>+7.2f} "
              f"{s['v2']['max']-s['v1']['max']:>+7.2f} "
              f"{s['v2']['mean']-s['v1']['mean']:>+7.2f}")
    print("\n  The estimator did not change and the metric did not change. The dataset")
    print("  version did. A leaderboard that does not print which version it scored is")
    print("  reporting a number whose meaning it cannot recover.")

    prov = {
        "unit": "Ch11 U3 (dataset lifecycle: data cards + hash-keyed manifest)",
        "script": "book/code/ch11/11_data_card.py",
        "module": "book/code/ch11/datacard.py",
        "cached_arrays": f"book/figures/data/{CACHE_NAME}.npz",
        "data_source": {
            "kind": "mixed",
            "dataset": "the book's own committed caches (real + documented-synthetic), "
                       "plus BROAD for the version-bump scores",
            "citation": "Laidig, Caruso, Cereatti, Seel, Data 6(7):72, 2021, "
                        "doi:10.3390/data6070072 (BROAD)",
            "license": "CC-BY-4.0 (BROAD); the manifest itself is an artifact of this repo",
        },
        "card_format_sources": [
            "Gebru et al., Datasheets for Datasets, CACM 64(12):86-92, doi:10.1145/3458723",
            "Pushkarna, Zaldivar, Kjartansson, Data Cards, FAccT 2022, "
            "doi:10.1145/3531146.3533231",
        ],
        "seed": SEED,
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        # Surfaced in the sidecar as well as inside the .npz: a reader auditing a printed
        # number opens the sidecar, and a guard that lives only in the binary fires only for
        # readers who already knew to look.
        "how_to_read": json.loads(str(d["how_to_read"])),
        # The two membership lists travel in the sidecar too, so a consumer that reads
        # provenance (which is where a licence and a span already live) does not have to open
        # the .npz to learn what the evaluation sets CONTAIN.
        "evaluation_sets": {
            str(d["v1_key"]): sorted(str(t) for t in d["v1_trials"]),
            str(d["v2_key"]): sorted(str(t) for t in d["v2_trials"]),
        },
        "headline_numbers": {k: float(np.asarray(d[k])) for k in sorted(d)
                             if np.asarray(d[k]).shape == () and
                             np.asarray(d[k]).dtype.kind in "fiu"},
        "git_commit": _git_commit(),
    }
    (FIGDATA / f"{CACHE_NAME}.prov.json").write_text(json.dumps(prov, indent=2))
    print(f"\nwrote {FIGDATA / (CACHE_NAME + '.prov.json')} "
          f"({len(prov['headline_numbers'])} headline numbers)")
    print("\nDone.")


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(CODE_DIR),
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


if __name__ == "__main__":
    main()
