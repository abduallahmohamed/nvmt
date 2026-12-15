"""`09p_horizon_error` -- the horizon-conditioned tail split (`sec:mp-longtail`).

    python3 book/code/09p_horizon_error.py               # full
    NVMT_FAST=1 python3 book/code/09p_horizon_error.py   # smoke arm

A DERIVED cache (protocol section 3.8). It recomputes not one per-anchor error and
not one heading change: it loads the arrays `09p_horizon` published and reduces them.
One writer per number, so a tail median here and a median there cannot drift.

THE CLAIM IT HAS TO BE ABLE TO FALSIFY
--------------------------------------
`sec:mp-longtail` claims something about the IDENTITY of the hard windows, not their
count: a window where the platform walks straight and then begins to turn is easy at
the short horizon and among the hardest at the long one. So the interesting number is
the OVERLAP between the two horizons' tail sets, and the cache has to be able to say
"they are the same windows" if that is what the data says.

THE TAIL DEFINITION IS INHERITED, NOT INVENTED. Score every window, cut at the upper
decile, the same operational definition `sec:mm-manifold` adopted from
`makansi2021longtail`. What is new is that the scoring happens SEPARATELY at
`h_short = 2.0 s` and `h_long = 5.0 s`, the two settings protocol section 1.2 names
for `sec:mp-contract`'s two declared regimes (MP-R9 item 6; both measured).

BARE ARM TOKENS ONLY (MP-R17)
-----------------------------
This consumer reads the tracker-fed arms, which share one diet with the head. The
`oracle_` twins are EXCLUDED from the split entirely rather than reported beside it,
and the reason is specific to this cache: a tail defined by a truth-seeded arm's error
is a tail defined by a diet nothing deployed will ever eat, so it would select a
different set of windows and the overlap statistic would then compare two incomparable
selections.

THE SELECTION HAZARD, AND BOTH ROUTES ARE TAKEN
-----------------------------------------------
A tail defined by one arm's own error handicaps that arm on its own selection through
regression to the mean, which is the book's selection-by-one-arm rule.

1. **PRIMARY, exogenous**: cut by the REFERENCE's own heading change over the horizon,
   upper decile. Arm-independent, and it is the physical driver the section's argument
   names. **This is the only cut under which a learned-versus-classical tail
   comparison may be printed.** It is truth-derived, which is fine: the grader may
   hold truth as long as no arm sees it.
2. **SECONDARY, both directions**: each arm's own error cut, reported as an ASYMMETRY
   only, replicating the key family `07_window_autocorr` already ships. No head-to-head
   tail verdict comes off an arm's own cut. The cut arm is named by TOKEN, never by
   description, because "the classical arm" now has a bare form and an oracle twin.

AN OVERLAP FRACTION IS UNREADABLE WITHOUT ITS CHANCE BASELINE
-------------------------------------------------------------
Two upper-decile sets drawn from one population each hold a tenth of it, so the
expected overlap by chance is a tenth OF A TAIL SET. A reader shown 0.35 will call it
low when it is three and a half times chance and says the opposite. The enrichment and
the hypergeometric tail probability ship beside the fraction, in the same cache, so a
FILL cannot quote one without the other.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prediction import corpora as CO                      # noqa: E402
from prediction import scoring as S                       # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from sim import metrics as MET                            # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_horizon_error_fast" if FAST else "09p_horizon_error"
SOURCE = "09p_horizon_fast" if FAST else "09p_horizon"

DECILE = MET.TAIL_DECILE            # the book's ONE tail definition, imported

# The sidecar is the ONLY surface the filling agents can read, so the bulk/tail
# medians, the per-metre family and the whole overlap family are published there.
HEADLINE_FAMILIES = {
    "tail_cut_by__heading__*__bulk_p50_m": "median displacement error over the "
        "COMPLEMENT of the tail, under the exogenous heading cut.",
    "tail_cut_by__heading__*__tail_p50_m": "median displacement error WITHIN the tail.",
    "tail_cut_by__heading__*__tail_p90_m": "P90 within the tail: a decile OF a decile, "
        "so read it with its own `tail_n`.",
    "tail_cut_by__heading__*__*_n": "the tail and bulk populations; they partition the "
        "common anchor set.",
    "tail_cut_by__heading__*__cut_deg": "the reference heading change, in degrees, at "
        "which the upper decile begins.",
    "tail_cut_by__heading__*__degradation_x": "tail median over bulk median for the "
        "SAME arm. CONFOUNDED under a heading cut: a turn shortens net displacement, "
        "so this can read below 1 while the predictor does worse. See the per-metre "
        "twin before quoting it.",
    "tail_cut_by__heading__*_per_m*": "the same quantities per METRE ACTUALLY "
        "TRAVELLED over the horizon (the `hold` arm's error IS that distance). This "
        "is the family the long-tail claim rests on.",
    "*__tail_set_overlap_frac": "|A and B| / min(|A|,|B|) for the two horizons' tail "
        "sets on the common anchor set. PREFIXED BY CORPUS and never published "
        "unprefixed: three populations live here.",
    "*__tail_set_overlap_expected_by_chance": "the same fraction under independence, "
        "which is the tail decile itself. A raw overlap WITHOUT this reads backwards.",
    "*__tail_set_overlap_enrichment_x": "observed overlap over chance. 1.0 means the "
        "two horizons pick unrelated windows.",
    "*__tail_set_overlap_p_hypergeom": "upper-tail hypergeometric probability of an "
        "overlap at least this large under independence.",
    "*__tail_set_n_common": "how many windows are in BOTH tails.",
    "*__n_anchors_*": "the common anchor set; equal at both horizons here, asserted "
        "rather than assumed.",
    "tail_set_overlap_*__cut_by_*": "the SECONDARY cut: each arm's own error decile, "
        "an ASYMMETRY only. No head-to-head tail verdict comes off it.",
    "tail_decile": "the upper-decile cut, inherited from sec:mm-manifold.",
    "h_*_s": "the two named horizon settings both splits are computed at.",
    "primary_cut": "which cut a printed tail number may come from.",
    "arm_family": "bare arm tokens only; the oracle twins are excluded (MP-R17).",
    "*__holdout_level": "what the holdout is at, per corpus.",
    "*__truth_grade": "what the reference is, per corpus.",
    "source_cache*": "the parent this cache was derived from, and its exact bytes.",
}
CORPORA = ("ped", "car", "carshift")


def _load_source() -> dict:
    p = Path(DATA_DIR) / f"{SOURCE}.npz"
    if not p.exists():
        raise FileNotFoundError(
            f"{p} is missing. `09p_horizon_error` is DERIVED and recomputes "
            "nothing; run `python3 book/code/09p_horizon.py` first.")
    z = np.load(p, allow_pickle=True)
    out = {}
    for k in z.files:
        v = z[k]
        out[k] = (v.item() if isinstance(v, np.ndarray) and v.ndim == 0
                  and v.dtype.kind in "USO" else v)
    return out


def _sha(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _tail_mask(values, decile=DECILE):
    """Upper-decile mask. `values` may carry NaN, which never enters a tail."""
    v = np.asarray(values, float)
    finite = np.isfinite(v)
    if not finite.any():
        return np.zeros(v.shape, bool)
    cut = np.percentile(v[finite], decile)
    return finite & (v >= cut)


def _overlap(a_mask, b_mask):
    """The overlap family. A fraction without its chance baseline is unreadable, so
    the baseline, the enrichment and the hypergeometric tail probability are computed
    here and travel with it."""
    from scipy.stats import hypergeom
    n = int(a_mask.size)
    na, nb = int(a_mask.sum()), int(b_mask.sum())
    k = int(np.sum(a_mask & b_mask))
    if min(na, nb) == 0:
        return dict(frac=float("nan"), expected=float("nan"),
                    enrichment=float("nan"), p=float("nan"), k=0, n=n,
                    n_a=na, n_b=nb)
    expected = na * nb / n                       # counts, not fractions
    return dict(
        frac=k / min(na, nb),
        expected=expected / min(na, nb),
        enrichment=(k / expected) if expected > 0 else float("nan"),
        p=float(hypergeom.sf(k - 1, n, na, nb)),
        k=k, n=n, n_a=na, n_b=nb)


def _bare_arms_of(src, corpus):
    """The BARE arm tokens of one corpus, in the cache's own order. `oracle_` twins
    are excluded here rather than filtered downstream, so no consumer of this cache
    can accidentally cut a tail with a diet nothing deployed will eat."""
    arms = [str(a) for a in src["arms"]]
    # The trailing underscore is what keeps `car` from swallowing `carshift`, and it
    # is load-bearing rather than cosmetic: without it the configuration-shift arms
    # would be pooled into the car corpus, which is the exact pooling MP-R16 exists to
    # prevent. `test_the_two_car_populations_never_pool` fixes it.
    pref = corpus + "_"
    out = []
    for a in arms:
        if not a.startswith(pref):
            continue
        rest = a[len(pref):]
        if rest.startswith("oracle_"):
            continue
        out.append(a)
    return out


def compute() -> dict:
    src = _load_source()
    h = np.asarray(src["horizons_s"], float)
    h_short = float(src["h_short_s"])
    h_long = float(src["h_long_s"])
    ks = int(np.flatnonzero(np.isclose(h, h_short))[0])
    kl = int(np.flatnonzero(np.isclose(h, h_long))[0])

    out = {}
    counts = {}
    for corpus in CORPORA:
        arms = _bare_arms_of(src, corpus)
        if not arms:
            continue
        ref_arm = arms[0]
        t_anchor = np.asarray(src[f"{ref_arm}__t_anchor_s"], float)
        track = np.asarray(src[f"{ref_arm}__track"], dtype=object)
        # The anchors are shared by every arm, and `score_horizons` only ever admits
        # an anchor whose LONGEST horizon fits inside the reference. So every anchor
        # in the source is valid at BOTH horizons and the common set is the whole
        # set. ASSERTED rather than assumed: the protocol's worry (two horizons
        # scored over populations of different size) is the span-mismatch defect, and
        # its absence here is a property of the emitter, not a law.
        for arm in arms:
            if not np.array_equal(np.asarray(src[f"{arm}__t_anchor_s"], float),
                                  t_anchor):
                raise SystemExit(f"arm {arm} was scored on a different anchor set; "
                                 "a cross-horizon overlap would be confounded")
        n_common = int(t_anchor.size)
        counts[corpus] = n_common
        dpsi = np.asarray(src[f"{corpus}__anchor_ref_heading_change_deg"], float)
        if dpsi.shape[0] != n_common:
            raise SystemExit(f"{corpus}: the published heading-change array has "
                             f"{dpsi.shape[0]} rows for {n_common} anchors")
        dist_arm = f"{corpus}_hold"

        # ---- PRIMARY cut: exogenous, the reference's own heading change ---------
        for k_idx, label in ((ks, "h_short"), (kl, "h_long")):
            m = _tail_mask(dpsi[:, k_idx])
            out[f"tail_cut_by__heading__{corpus}__{label}__mask"] = m
            out[f"tail_cut_by__heading__{corpus}__{label}__n"] = int(m.sum())
            out[f"tail_cut_by__heading__{corpus}__{label}__cut_deg"] = float(
                np.percentile(dpsi[:, k_idx], DECILE))
            tag = S.horizon_tag(float(h[k_idx]))
            dist = np.asarray(src[f"{dist_arm}__fde_m"], float)[:, k_idx]
            for arm in arms:
                fde = np.asarray(src[f"{arm}__fde_m"], float)[:, k_idx]
                p = f"tail_cut_by__heading__{arm}__{tag}__"
                out[p + "bulk_p50_m"] = float(np.percentile(fde[~m], 50))
                out[p + "tail_p50_m"] = float(np.percentile(fde[m], 50))
                out[p + "tail_p90_m"] = float(np.percentile(fde[m], 90))
                out[p + "tail_n"] = int(m.sum())
                out[p + "bulk_n"] = int((~m).sum())
                out[p + "degradation_x"] = float(
                    np.percentile(fde[m], 50) / np.percentile(fde[~m], 50))
                # NORMALISED BY THE DISTANCE ACTUALLY TRAVELLED, and this is not a
                # nicety: a heading cut selects windows where the platform TURNS, and
                # a turn shortens the NET displacement for the same path length. The
                # absolute-metre statistic therefore makes the turning tail look
                # EASIER when the predictor is doing worse. `hold` predicts zero
                # displacement, so its error IS the distance travelled -- the
                # denominator is already in the cache and costs nothing.
                rel = fde / np.maximum(dist, 1e-6)
                out[p + "bulk_p50_per_m"] = float(np.percentile(rel[~m], 50))
                out[p + "tail_p50_per_m"] = float(np.percentile(rel[m], 50))
                out[p + "degradation_per_m_x"] = float(
                    np.percentile(rel[m], 50) / np.percentile(rel[~m], 50))

        ov = _overlap(out[f"tail_cut_by__heading__{corpus}__h_short__mask"],
                      out[f"tail_cut_by__heading__{corpus}__h_long__mask"])
        out[f"{corpus}__tail_set_overlap_frac"] = ov["frac"]
        out[f"{corpus}__tail_set_overlap_expected_by_chance"] = ov["expected"]
        out[f"{corpus}__tail_set_overlap_enrichment_x"] = ov["enrichment"]
        out[f"{corpus}__tail_set_overlap_p_hypergeom"] = ov["p"]
        out[f"{corpus}__tail_set_n_common"] = ov["k"]
        out[f"{corpus}__n_anchors_h_short"] = n_common
        out[f"{corpus}__n_anchors_h_long"] = n_common
        out[f"{corpus}__n_anchors_common"] = n_common
        out[f"{corpus}__arms"] = np.array(arms, dtype=object)
        out[f"{corpus}__records"] = np.asarray(src[f"{corpus}__records"],
                                               dtype=object)
        out[f"{corpus}__holdout_level"] = str(src[f"{corpus}__holdout_level"])
        out[f"{corpus}__truth_grade"] = str(src[f"{corpus}__truth_grade"])
        out[f"{corpus}__reference_heading_change_deg"] = dpsi

        # ---- SECONDARY cut: each arm's own error, BOTH directions --------------
        for arm in arms:
            fde = np.asarray(src[f"{arm}__fde_m"], float)
            for k_idx, tag_l in ((ks, "h_short"), (kl, "h_long")):
                own = _tail_mask(fde[:, k_idx])
                f = fde[:, k_idx]
                base = f"tail_split_{arm}_cut_{arm}_{tag_l}"
                out[f"{base}_bulk_p50_m"] = float(np.percentile(f[~own], 50))
                out[f"{base}_tail_p50_m"] = float(np.percentile(f[own], 50))
                out[f"{base}_degradation_own_cut_x"] = float(
                    np.percentile(f[own], 50) / np.percentile(f[~own], 50))
                for other in arms:
                    if other == arm:
                        continue
                    omask = _tail_mask(np.asarray(src[f"{other}__fde_m"],
                                                  float)[:, k_idx])
                    out[f"tail_split_{arm}_cut_{other}_{tag_l}_degradation_x"] = \
                        float(np.percentile(f[omask], 50)
                              / np.percentile(f[~omask], 50))
            o = _overlap(_tail_mask(fde[:, ks]), _tail_mask(fde[:, kl]))
            out[f"tail_set_overlap_frac__cut_by_{arm}"] = o["frac"]
            out[f"tail_set_overlap_enrichment_x__cut_by_{arm}"] = o["enrichment"]

    out["corpora"] = np.array([c for c in CORPORA if f"{c}__arms" in out],
                              dtype=object)
    out["arms"] = np.array([a for c in CORPORA for a in _bare_arms_of(src, c)],
                           dtype=object)
    # MP-R18 item 8: this cache is DERIVED and opens no model checkpoint at all. The
    # empty map is published rather than omitted, so "no checkpoint" is a stated fact
    # and not an oversight a later reader has to guess at. The checkpoints behind the
    # numbers are hashed in the PARENT, which this cache pins by SHA256 below.
    out["consumed_checkpoints"] = json.dumps({}, sort_keys=True)
    out["consumed_checkpoint_weights"] = json.dumps({}, sort_keys=True)
    out["consumed_checkpoints_note"] = (
        "NONE. 09p_horizon_error is derived: it reads the parent cache's arrays and "
        "loads no model. The parent's own sidecar carries the checkpoint digests, and "
        "source_cache_sha256 below pins which parent that was.")
    out["source_cache"] = SOURCE
    out["source_cache_sha256"] = _sha(Path(DATA_DIR) / f"{SOURCE}.npz")
    out["h_short_s"], out["h_long_s"] = h_short, h_long
    out["tail_decile"] = float(DECILE)
    out["holdout_level"] = str(src["holdout_level"])
    out["truth_grade"] = str(src["truth_grade"])
    out["primary_cut"] = ("the REFERENCE's own |delta psi| over the horizon, upper "
                          "decile: exogenous, arm-independent, and the only cut "
                          "under which a learned-versus-classical tail comparison "
                          "may be printed")
    out["arm_family"] = ("BARE arm tokens only (MP-R17). The `oracle_` twins are "
                         "excluded from the split entirely: a tail defined by a "
                         "truth-seeded arm's error is defined by a diet nothing "
                         "deployed will ever eat, so it selects different windows "
                         "and the overlap statistic would compare two incomparable "
                         "selections. If the oracle gap is wanted here it is a "
                         "separately labelled sentence about the bare split, never "
                         "a second column in it.")
    out["definitions"] = json.dumps({
        "tail": f"upper decile (P{DECILE:g}) of the cut variable, the same "
                "operational definition sec:mm-manifold adopted from "
                "makansi2021longtail. Scored SEPARATELY at each horizon.",
        "h_short / h_long": "2.0 s and 5.0 s, the two SETTINGS protocol section 1.2 "
            "names for sec:mp-contract's two declared REGIMES (MP-R9 item 6). A "
            "regime is a range and a setting is a number; both are measured here.",
        "bulk_p50_m": "median displacement error over the complement of the tail",
        "tail_p50_m": "median displacement error within the tail",
        "tail_p90_m": "P90 WITHIN the tail, i.e. a decile of a decile; read it with "
                      "its own n (`tail_n`), which is a tenth of the population",
        "degradation_x": "tail_p50_m / bulk_p50_m, a ratio of two medians of the "
                         "SAME arm on the SAME population split. CONFOUNDED under a "
                         "heading cut: see degradation_per_m_x.",
        "bulk_p50_per_m / tail_p50_per_m / degradation_per_m_x": "the same "
            "quantities with the error divided by the DISTANCE ACTUALLY TRAVELLED "
            "over the horizon (which is the `hold` arm's error, since hold predicts "
            "zero displacement). A heading cut selects windows where the platform "
            "TURNS, and a turn shortens the NET displacement for the same path "
            "length, so the absolute-metre statistic makes the turning tail look "
            "EASIER while the predictor is doing worse. Any sentence claiming "
            "turning windows are hard must cite the per-metre keys.",
        "tail_set_overlap_frac": "|A and B| / min(|A|, |B|) for the two horizons' "
            "tail sets on the common anchor set. PREFIXED BY CORPUS "
            "(`ped__`, `car__`, `carshift__`) and never published unprefixed: this "
            "cache holds three populations, and an unprefixed overlap number is "
            "exactly the key a reader would quote for the wrong one. The protocol's "
            "unprefixed names in section 3.8 predate the one-cache decision of "
            "MP-R11 and resolve to these.",
        "tail_set_overlap_expected_by_chance": "the same fraction under "
            "independence, which is the tail decile itself (0.1). A raw overlap "
            "fraction WITHOUT this number reads backwards.",
        "tail_set_overlap_enrichment_x": "observed overlap count over the count "
            "expected by chance; 1.0 means the two horizons pick unrelated windows, "
            "larger means the same windows are hard at both",
        "tail_set_overlap_p_hypergeom": "upper-tail hypergeometric probability of an "
            "overlap at least this large under independence, on the common set",
        "secondary_cut": "each arm's own error decile, reported as an ASYMMETRY "
            "only. An arm is handicapped on its own selection by regression to the "
            "mean, so NO head-to-head tail verdict is printed off it.",
        "reference_heading_change_deg": "READ from 09p_horizon, not recomputed. The "
            "parent cache publishes it per anchor per horizon because this cache is "
            "DERIVED and a derived cache that recomputes a quantity is a second "
            "writer of it.",
    }, sort_keys=True)
    out["how_to_read"] = json.dumps({
        "common_anchor_set": "n_anchors_h_short, _h_long and _common are EQUAL "
            "within each corpus, and that is a property of the emitter rather than a "
            "coincidence: score_horizons only admits an anchor whose LONGEST horizon "
            "fits inside the reference, so every anchor is valid at every rung. The "
            "protocol's cross-horizon population worry therefore does not bite, and "
            "the overlap family is unconfounded by population size. The emitter "
            "ASSERTS the equality of every arm's anchor vector rather than assuming "
            "it.",
        "which_cut": "every printed tail number states which cut it came from. The "
            "heading cut is exogenous; an arm's own cut is not.",
        "absolute_vs_per_metre": "under the heading cut the ABSOLUTE degradation can "
            "sit BELOW 1, which reads as 'turning windows are easier'. That is a "
            "geometry artefact: turning shortens net displacement. Per metre "
            "travelled the same windows are harder. Both families ship; the "
            "per-metre one is the one the long-tail claim rests on.",
        "three_populations": "ped_, car_ and carshift_ are three different "
            "populations and no sentence compares a pedestrian metre to a car metre. "
            "carshift_ is the DISCLOSED configuration-shift arm and is never pooled "
            "into car_ or quoted as the car result.",
    }, sort_keys=True)
    out["span"] = (
        f"DERIVED from {SOURCE}, bare arm tokens only. {src['span']} "
        f"TAIL SPLIT at the upper decile (P{DECILE:g}) computed separately at "
        f"h_short = {h_short:g} s and h_long = {h_long:g} s; the primary cut is the "
        f"reference's own heading change over the horizon and the secondary cut is "
        f"each arm's own error, both directions; every cross-horizon quantity is on "
        f"the anchors valid at BOTH horizons, which here is all of them ("
        + ", ".join(f"{c}: {n}" for c, n in counts.items()) + ")"
        + (" -- SMOKE ARM, no number from it may be printed" if FAST else ""))
    out["span_integers_not_counts"] = np.array([50, 52], dtype=int)
    out["is_a_measurement"] = not FAST
    return out


def write_prov(d: dict) -> Path:
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "scoring.py"]
    corpora = [str(c) for c in d["corpora"]]
    headline = SC.scalars_matching(d, HEADLINE_FAMILIES)
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        # RW2-R7: every car number here was computed from fixes whose time is
        # the loader-corrected validity time. Quoted from the loader, once.
        "gnss_fix_time": CO.car_fix_time_disclosure(),
        "span": d["span"],
        "definitions": json.loads(str(d["definitions"])),
        "how_to_read": json.loads(str(d["how_to_read"])),
        "model": {
            "consumed_checkpoints": json.loads(str(d["consumed_checkpoints"])),
            "consumed_checkpoint_weights": json.loads(
                str(d["consumed_checkpoint_weights"])),
            "consumed_checkpoints_note": str(d["consumed_checkpoints_note"]),
        },
        "derived_from": {
            "cache": str(d["source_cache"]),
            "cache_sha256": str(d["source_cache_sha256"]),
            "note": "DERIVED (MP-R10 B5): this emitter recomputes no per-anchor "
                    "error and no heading change. One writer for the errors.",
        },
        "holdout_level": {c: str(d[f"{c}__holdout_level"]) for c in corpora},
        "truth_grade": str(d["truth_grade"]),
        "primary_cut": str(d["primary_cut"]),
        "arm_family": str(d["arm_family"]),
        "data_source": {
            "kind": "real",
            "datasets": ["ULISS (Fu et al. 2023, DOI 10.57745/ZCBIIB)",
                         "comma2k19 (Schafer et al. 2018)"],
            "licence": "Etalab Open Licence 2.0 (ULISS); MIT (comma2k19)",
            "cite": ["fu2023uliss", "comma2k19"],
            "attribution_note": "inherited from the parent cache and restated, "
                                "because this cache renders printed numbers too",
        },
        "headline_numbers": headline,
        "headline_definitions": SC.family_definitions(HEADLINE_FAMILIES, d),
        "headline_note":
            "the bulk and tail medians, the tail's own upper decile, the per-metre "
            "family and the whole overlap family, for every bare arm at both horizon "
            "settings. The agents who fill sec:mp-longtail read this file and have no "
            "shell, so a number that lives only in the .npz is one they cannot quote.",
        "source_sha256": {str(p_.relative_to(root)): _sha(p_)
                          for p_ in sources if p_.exists()},
        "is_a_measurement": bool(d["is_a_measurement"]),
    }
    out = Path(DATA_DIR) / f"{NAME}.prov.json"
    prov["emission"] = SC.emission_stamp()        # MP-R21: emission id at emit time
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span(NAME, d)
    np.savez(Path(DATA_DIR) / f"{NAME}.npz", **d)
    print(f"wrote {Path(DATA_DIR) / (NAME + '.npz')}")
    print(f"wrote {write_prov(d)}")
    h_short, h_long = float(d["h_short_s"]), float(d["h_long_s"])
    tag = S.horizon_tag(h_long)
    for corpus in [str(c) for c in d["corpora"]]:
        print(f"\n--- {corpus}: {int(d[f'{corpus}__n_anchors_common'])} common "
              f"anchors; exogenous heading cut at "
              f"|dpsi| >= {d[f'tail_cut_by__heading__{corpus}__h_long__cut_deg']:.1f} "
              f"deg at h_long, tail size "
              f"{int(d[f'tail_cut_by__heading__{corpus}__h_long__n'])}")
        print(f"{'arm':>32} {'bulk P50':>10} {'tail P50':>10} {'tail P90':>10} "
              f"{'degrade':>9} {'per-m':>9}   (h_long = {h_long:g} s)")
        for arm in [str(a) for a in d[f"{corpus}__arms"]]:
            p = f"tail_cut_by__heading__{arm}__{tag}__"
            print(f"{arm:>32} {d[p + 'bulk_p50_m']:10.3f} "
                  f"{d[p + 'tail_p50_m']:10.3f} {d[p + 'tail_p90_m']:10.3f} "
                  f"{d[p + 'degradation_x']:8.2f}x "
                  f"{d[p + 'degradation_per_m_x']:8.2f}x")
        print(f"  tail-set overlap between h={h_short:g} s and h={h_long:g} s "
              f"(exogenous cut): fraction "
              f"{d[f'{corpus}__tail_set_overlap_frac']:.3f}   expected by chance "
              f"{d[f'{corpus}__tail_set_overlap_expected_by_chance']:.3f}   "
              f"enrichment {d[f'{corpus}__tail_set_overlap_enrichment_x']:.2f}x   "
              f"p = {d[f'{corpus}__tail_set_overlap_p_hypergeom']:.3g}")
    if FAST:
        print("\nSMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
