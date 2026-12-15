#!/usr/bin/env python3
"""Ch10 cold start -- does a COARSE position discharge the declination chicken-and-egg?
(`sec:cs-tiers`, Nova's scan item A10.)

The beat: a magnetometer gives MAGNETIC heading; a map-usable heading needs the
declination; declination is indexed by a position you do not have at t=0. That reads
like a deadlock and is not one, because declination varies slowly with position -- so
the honest test is a COMPARISON, not an assumption: does the declination change across
your position uncertainty stay small against the field model's own stated uncertainty
at that latitude?

NOVA'S FALSIFIER, attached when she proposed the beat and deliberately not softened:

    if a position error of order TENS OF KILOMETRES moves declination past the
    model's stated uncertainty at mid-latitude, the beat inverts and the paragraph
    is rewritten to say a coarse tier does NOT discharge declination.

This script answers it in both directions and prints the verdict either way. It also
publishes the SPREAD over several mid-latitude sites rather than one, because the
gradient is not a function of latitude alone -- it varies with longitude too, and one
site would let the prose generalize from a lucky place.

Run:  python3 book/code/ch10/10_declination.py    [NVMT_FAST=1]
Emits: book/figures/data/10_declination{,_fast}.npz + .prov.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
sys.path.insert(0, str(CODE))
from sim import cache                                     # noqa: E402
from sim.wmm import field_at                              # noqa: E402

DATA_DIR = cache.DATA_DIR
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SUFFIX = "_fast" if FAST else ""

EPOCH = 2026.5                 # fixed decimal year: the answer must not drift with today's date
KM_PER_DEG_LAT = 111.32

# ---------------------------------------------------------------------------
# The WMM's OWN stated declination uncertainty.
#
# The model publishes an error model of the form
#     sigma_D(deg) = sqrt(D_base^2 + (D_coef / H_nT)^2)
# i.e. a floor plus a term that blows up where the HORIZONTAL intensity is small,
# which is exactly why the polar answer differs from the mid-latitude one. That
# H-dependence is the physics, not a fudge: declination is an angle in the horizontal
# plane, so a fixed vector error becomes a larger angle as H shrinks.
#
# *** THESE TWO CONSTANTS ARE THE ONE THING IN THIS SCRIPT I CANNOT VERIFY MYSELF. ***
# They are quoted from NCEI's WMM accuracy statement. The coefficient was 5205 until
# 2026-08-22, which Nova identified as the PREVIOUS generation's value; the current
# statement gives 5417. Larger sigma_D is the conservative direction for this beat (it
# widens the model's own uncertainty, so a coarse position clears it more easily), and
# Nova confirmed nothing printed flips -- but the margin numbers move, so it is
# re-emitted rather than left. Cici must confirm both
# against `wmm2025` before any number derived from them is PRINTED. To make the
# chapter's conclusion robust to a correction, this cache publishes the raw
# `decl_change_deg` (exact, straight from pygeomag, independent of these constants)
# AND the crossing distance under a SENSITIVITY BAND of candidate uncertainties, so a
# revised constant changes a number here and not the direction of the argument.
WMM_SIGMA_D_BASE_DEG = 0.26
WMM_SIGMA_D_COEF_NT_DEG = 5417.0
SIGMA_SENSITIVITY_BAND_DEG = (0.20, 0.30, 0.40, 0.61)   # incl. the often-quoted global RMS

MID_LAT_SITES = [
    ("Berlin", 52.52, 13.40),
    ("Seattle", 47.60, -122.30),
    ("Illinois (near the agonic line)", 40.00, -87.00),
    ("Tokyo", 35.68, 139.77),
    ("Madrid", 40.42, -3.70),
    ("Sydney", -33.87, 151.21),
    ("Buenos Aires", -34.60, -58.38),
]
HIGH_LAT_SITES = [
    ("Reykjavik", 64.15, -21.94),
    ("Tromso", 69.65, 18.96),
    ("Svalbard", 78.22, 15.65),
    ("near the north magnetic pole", 86.00, 150.00),
    ("McMurdo (Antarctic)", -77.85, 166.67),
]
POS_ERR_KM = np.array([1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0])
N_BEARINGS = 8 if FAST else 24


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       cwd=str(CODE), text=True).strip()
    except Exception:
        return "unknown"


def wmm_declination_sigma_deg(h_uT):
    """The model's own stated declination uncertainty at this horizontal intensity."""
    h_nT = max(float(h_uT) * 1000.0, 1e-6)
    return float(np.hypot(WMM_SIGMA_D_BASE_DEG, WMM_SIGMA_D_COEF_NT_DEG / h_nT))


def _decl(lat, lon):
    return field_at(float(lat), float(lon), 0.0, date=EPOCH)["declination_deg"]


def declination_change(lat, lon, err_km, n_bearings=N_BEARINGS):
    """Declination change induced by a position error of `err_km`, evaluated on a ring
    of candidate true positions at that radius.

    The WORST case over the ring is the number the claim needs: "a position error of
    this size cannot move declination past the model uncertainty" has to hold in every
    direction, not on average. The median ships beside it so the worst case can be seen
    for what it is rather than mistaken for a typical value.
    """
    d0 = _decl(lat, lon)
    out = []
    for b in np.linspace(0.0, 360.0, n_bearings, endpoint=False):
        dlat = err_km * np.cos(np.radians(b)) / KM_PER_DEG_LAT
        # guard the cos(lat) singularity: at 86 deg it is small but finite, and a
        # polar site is exactly where this must not silently blow up
        coslat = max(np.cos(np.radians(lat)), 1e-3)
        dlon = err_km * np.sin(np.radians(b)) / (KM_PER_DEG_LAT * coslat)
        d1 = _decl(np.clip(lat + dlat, -89.9, 89.9), ((lon + dlon + 180.0) % 360.0) - 180.0)
        out.append(abs((d1 - d0 + 180.0) % 360.0 - 180.0))
    out = np.asarray(out, float)
    return float(out.max()), float(np.median(out))


def crossing_km(err_km, worst, sigma):
    """Largest swept position error whose WORST-case declination change is still under
    `sigma`, and the smallest that exceeds it. NaN on either side when the grid does not
    bracket the crossing -- the grid's own limits are a fact about the answer, and
    inventing an interpolated crossing outside them would not be."""
    under = err_km[worst < sigma]
    over = err_km[worst >= sigma]
    return (float(under.max()) if under.size else float("nan"),
            float(over.min()) if over.size else float("nan"))


def main():
    print(f"Ch10 declination-vs-coarse-position (FAST={FAST}, WMM epoch {EPOCH}, "
          f"{N_BEARINGS} bearings per ring)")
    print(f"  model uncertainty: sigma_D = sqrt({WMM_SIGMA_D_BASE_DEG}^2 + "
          f"({WMM_SIGMA_D_COEF_NT_DEG:.0f}/H_nT)^2) deg  <-- CONSTANTS OWED TO CICI")

    rows, arrays = [], {}
    lat_l, lon_l, err_l, chg_l, sig_l = [], [], [], [], []
    for group, sites in (("mid", MID_LAT_SITES), ("high", HIGH_LAT_SITES)):
        print(f"\n{'MID-LATITUDE' if group == 'mid' else 'HIGH-LATITUDE'} SITES "
              f"-- worst-case |declination change| (deg) over a ring of that radius")
        print(f"{'site':>32} {'lat':>7} {'H(uT)':>7} {'sigma_D':>8} | "
              + " ".join(f"{k:>7.0f}" for k in POS_ERR_KM) + "   under/over (km)")
        for nm, la, lo in sites:
            f0 = field_at(la, lo, 0.0, date=EPOCH)
            sigma = wmm_declination_sigma_deg(f0["H_uT"])
            worst = np.array([declination_change(la, lo, e)[0] for e in POS_ERR_KM])
            med = np.array([declination_change(la, lo, e)[1] for e in POS_ERR_KM])
            u, o = crossing_km(POS_ERR_KM, worst, sigma)
            rows.append({"site": nm, "group": group, "lat_deg": la, "lon_deg": lo,
                         "declination_deg": f0["declination_deg"], "H_uT": f0["H_uT"],
                         "wmm_decl_sigma_deg": sigma,
                         "worst_change_deg": worst.tolist(),
                         "median_change_deg": med.tolist(),
                         "largest_pos_err_km_under_sigma": u,
                         "smallest_pos_err_km_over_sigma": o})
            lat_l += [la] * len(POS_ERR_KM); lon_l += [lo] * len(POS_ERR_KM)
            err_l += POS_ERR_KM.tolist(); chg_l += worst.tolist()
            sig_l += [sigma] * len(POS_ERR_KM)
            print(f"{nm:>32} {la:7.2f} {f0['H_uT']:7.2f} {sigma:8.3f} | "
                  + " ".join(f"{v:7.3f}" for v in worst)
                  + f"   {u:.0f}/{o:.0f}" if np.isfinite(u) and np.isfinite(o)
                  else f"{nm:>32} {la:7.2f} {f0['H_uT']:7.2f} {sigma:8.3f} | "
                       + " ".join(f"{v:7.3f}" for v in worst) + f"   {u}/{o}")

    # ---- the four keys Nova's `% KEY:` block names, in her order ----------------
    arrays["lat_deg"] = np.asarray(lat_l, float)
    arrays["lon_deg"] = np.asarray(lon_l, float)
    arrays["pos_err_km"] = np.asarray(err_l, float)
    arrays["decl_change_deg"] = np.asarray(chg_l, float)
    arrays["wmm_decl_sigma_deg"] = np.asarray(sig_l, float)
    arrays["site_name"] = np.asarray([r["site"] for r in rows for _ in POS_ERR_KM])
    arrays["site_group"] = np.asarray([r["group"] for r in rows for _ in POS_ERR_KM])
    arrays["sites_json"] = json.dumps(rows)

    # ---- THE FALSIFIER, answered ------------------------------------------------
    mid = [r for r in rows if r["group"] == "mid"]
    high = [r for r in rows if r["group"] == "high"]
    i50 = int(np.where(POS_ERR_KM == 50.0)[0][0])
    i10 = int(np.where(POS_ERR_KM == 10.0)[0][0])
    mid_50 = np.array([r["worst_change_deg"][i50] for r in mid])
    mid_10 = np.array([r["worst_change_deg"][i10] for r in mid])
    mid_sig = np.array([r["wmm_decl_sigma_deg"] for r in mid])
    n_mid_over_50 = int((mid_50 >= mid_sig).sum())
    n_mid_over_10 = int((mid_10 >= mid_sig).sum())

    # THE VERDICT IS NOT A BOOLEAN, and forcing it into one would misdirect the rewrite.
    # Nova's falsifier says "a position error of order TENS OF KILOMETRES". That phrase
    # spans roughly 10-90 km and THE ANSWER CHANGES INSIDE IT: at 10 and 20 km no
    # mid-latitude site crosses its own sigma, by 50 km some do. So the decisive number
    # is the largest swept radius at which EVERY mid-latitude site is still under, and
    # the decisive CONTEXT is that the ladder in sec:cs-tiers contains no tier that
    # coarse -- its weakest rung (a cached last-known position, a Cell-ID hit, a
    # database lookup) is kilometres, not tens of kilometres.
    per_r_over = np.array([
        int((np.array([r["worst_change_deg"][k] for r in mid]) >= mid_sig).sum())
        for k in range(len(POS_ERR_KM))])
    all_under = POS_ERR_KM[per_r_over == 0]
    largest_all_under_km = float(all_under.max()) if all_under.size else float("nan")
    # the coarsest tier the chapter's OWN ladder names (10_init_sweep TIERS: city = 2 km).
    # If the beat holds there, it holds for every tier the chapter actually uses.
    CITY_TIER_KM = 2.0
    ktier = int(np.argmin(np.abs(POS_ERR_KM - CITY_TIER_KM)))
    tier_change = np.array([r["worst_change_deg"][ktier] for r in mid])
    n_tier_over = int((tier_change >= mid_sig).sum())
    tier_margin = float((mid_sig / np.maximum(tier_change, 1e-12)).min())

    state = ("HOLDS" if (n_mid_over_10 == 0 and n_mid_over_50 == 0)
             else "STRADDLES" if n_mid_over_10 == 0 else "FIRES")
    verdict_survives = (state != "FIRES")

    print("\n" + "=" * 78)
    print("FALSIFIER (Nova, sec:cs-tiers): does a position error of order TENS OF")
    print("KILOMETRES move declination past the model's stated uncertainty at mid-latitude?")
    print("=" * 78)
    for k, r_km in enumerate(POS_ERR_KM):
        print(f"    at {r_km:6.0f} km: {per_r_over[k]} of {len(mid)} mid-latitude sites "
              f"exceed their own sigma_D")
    print(f"  LARGEST swept position error at which EVERY mid-latitude site is still under "
          f"its own sigma_D: {largest_all_under_km:.0f} km.")
    print(f"  VERDICT: {state}.")
    if state == "STRADDLES":
        print("  The falsifier's own phrase 'of order tens of kilometres' STRADDLES the answer:")
        print(f"  at 10 and 20 km NO mid-latitude site crosses; by 50 km {n_mid_over_50} of "
              f"{len(mid)} do.")
        print("  It is neither softened away nor fired, because the ladder in sec:cs-tiers")
        print("  contains no tier that coarse -- its weakest rung is kilometres, not tens of them.")
        print(f"  AT THE LADDER'S COARSEST NAMED TIER ({CITY_TIER_KM:.0f} km, the city tier of "
              f"10_init_sweep): {n_tier_over} of {len(mid)}")
        print(f"  mid-latitude sites exceed sigma_D, and the TIGHTEST margin is {tier_margin:.1f}x.")
        print("  So Nova's beat STANDS AS WRITTEN for every tier the chapter names, and the honest")
        print(f"  qualifier is a DISTANCE rather than a hedge: it holds to about "
              f"{largest_all_under_km:.0f} km at mid-latitude,")
        print("  and the steepest mid-latitude sites lose it by 50 km. Nova decides the wording.")
    elif state == "HOLDS":
        print("  The falsifier does NOT fire anywhere in the swept range. The beat stands.")
    else:
        print("  THE FALSIFIER FIRES at 10 km. The paragraph inverts: a coarse tier does NOT")
        print("  discharge declination. Rewrite the beat.")
    print(f"  NOT UNIFORM, and the prose must not generalize from one site: across the "
          f"{len(mid)} mid-latitude\n  sites the worst-case change at 50 km spans "
          f"{mid_50.min():.3f} to {mid_50.max():.3f} deg -- a factor of "
          f"{mid_50.max() / max(mid_50.min(), 1e-9):.1f}. The steepest is "
          f"{mid[int(np.argmax(mid_50))]['site']}.")
    hi_10 = np.array([r["worst_change_deg"][i10] for r in high])
    hi_sig = np.array([r["wmm_decl_sigma_deg"] for r in high])
    print(f"  HIGH-LATITUDE COUNTERPART: at 10 km, {int((hi_10 >= hi_sig).sum())} of "
          f"{len(high)} sites already exceed their own sigma_D\n  (worst "
          f"{hi_10.max():.3f} deg at {high[int(np.argmax(hi_10))]['site']}). The same "
          f"comparison, the other answer.")

    arrays["falsifier__n_mid_sites"] = np.float64(len(mid))
    arrays["falsifier__n_mid_sites_over_sigma_at_10km"] = np.float64(n_mid_over_10)
    arrays["falsifier__n_mid_sites_over_sigma_at_50km"] = np.float64(n_mid_over_50)
    arrays["falsifier__mid_worst_change_at_10km_deg"] = np.float64(mid_10.max())
    arrays["falsifier__mid_worst_change_at_50km_deg"] = np.float64(mid_50.max())
    arrays["falsifier__mid_min_change_at_50km_deg"] = np.float64(mid_50.min())
    arrays["falsifier__mid_spread_at_50km_x"] = np.float64(mid_50.max() / max(mid_50.min(), 1e-9))
    arrays["falsifier__mid_steepest_site"] = mid[int(np.argmax(mid_50))]["site"]
    arrays["falsifier__mid_min_sigma_deg"] = np.float64(mid_sig.min())
    arrays["falsifier__beat_survives"] = np.float64(1.0 if verdict_survives else 0.0)
    arrays["falsifier__state"] = state
    arrays["falsifier__largest_pos_err_km_all_mid_under_sigma"] = np.float64(largest_all_under_km)
    arrays["falsifier__n_mid_over_sigma_by_radius"] = per_r_over.astype(float)
    arrays["falsifier__pos_err_km_grid"] = POS_ERR_KM.astype(float)
    arrays["falsifier__ladder_coarsest_tier_km"] = np.float64(CITY_TIER_KM)
    arrays["falsifier__n_mid_over_sigma_at_ladder_tier"] = np.float64(n_tier_over)
    arrays["falsifier__tightest_margin_at_ladder_tier_x"] = np.float64(tier_margin)
    arrays["falsifier__verdict_text"] = {
        "HOLDS": ("HOLDS: no mid-latitude site in the swept range moves declination past the "
                  "WMM's own stated uncertainty."),
        "STRADDLES": (
            f"STRADDLES, and the distinction is the deliverable. The falsifier's phrase 'of "
            f"order tens of kilometres' spans the answer: at 10 km and 20 km NO mid-latitude "
            f"site crosses its own sigma_D, and by 50 km {n_mid_over_50} of {len(mid)} do "
            f"(steepest: {mid[int(np.argmax(mid_50))]['site']}). Every mid-latitude site is "
            f"still under at {largest_all_under_km:.0f} km. DECISIVE FOR THE PROSE: the "
            f"sec:cs-tiers ladder names no tier that coarse -- at its coarsest named tier "
            f"({CITY_TIER_KM:.0f} km) {n_tier_over} of {len(mid)} sites exceed sigma_D and the "
            f"tightest margin is {tier_margin:.1f}x. So the beat STANDS AS WRITTEN for every "
            f"tier the chapter actually uses, and the honest qualifier is a DISTANCE rather "
            f"than a hedge. It is NOT softened: at the coarse end of 'tens of kilometres' the "
            f"comparison does fail at the steepest mid-latitude sites, and the prose must not "
            f"claim otherwise."),
        "FIRES": ("FIRES: at 10 km, mid-latitude declination change already exceeds the WMM's "
                  "own stated uncertainty. The sec:cs-tiers paragraph inverts."),
    }[state]
    arrays["falsifier__n_high_sites"] = np.float64(len(high))
    arrays["falsifier__n_high_sites_over_sigma_at_10km"] = np.float64(int((hi_10 >= hi_sig).sum()))
    arrays["falsifier__high_worst_change_at_10km_deg"] = np.float64(hi_10.max())
    arrays["falsifier__high_steepest_site"] = high[int(np.argmax(hi_10))]["site"]

    # ---- robustness to the two unverified constants -----------------------------
    print("\nSENSITIVITY -- the crossing distance under a BAND of candidate model")
    print("uncertainties, so a corrected constant moves a number and not the argument:")
    print(f"{'sigma_D assumed (deg)':>23} | {'mid-lat sites still under it at 50 km':>40}")
    for sg in SIGMA_SENSITIVITY_BAND_DEG:
        n_under = int((mid_50 < sg).sum())
        arrays[f"sensitivity__n_mid_under_at_50km_sigma{str(sg).replace('.', 'p')}"] = \
            np.float64(n_under)
        print(f"{sg:23.2f} | {n_under:>27} of {len(mid)}")
    arrays["sensitivity_band_deg"] = np.asarray(SIGMA_SENSITIVITY_BAND_DEG, float)
    arrays["wmm_sigma_base_deg"] = np.float64(WMM_SIGMA_D_BASE_DEG)
    arrays["wmm_sigma_coef_nT_deg"] = np.float64(WMM_SIGMA_D_COEF_NT_DEG)
    arrays["epoch_decimal_year"] = np.float64(EPOCH)

    arrays["span"] = (
        f"{len(rows)} sites ({len(mid)} mid-latitude, {len(high)} high-latitude), each at "
        f"{len(POS_ERR_KM)} position-error radii from {POS_ERR_KM.min():.0f} to "
        f"{POS_ERR_KM.max():.0f} km, {N_BEARINGS} bearings per radius, WMM at a FIXED epoch "
        f"{EPOCH} and sea level. `decl_change_deg` is the WORST case over the ring of "
        f"bearings at that radius, not the mean. Sites are named individually in "
        f"`sites_json`/`site_name`; nothing here is a global average and the mid-latitude "
        f"group spans a factor of {mid_50.max() / max(mid_50.min(), 1e-9):.1f} at 50 km.")
    arrays["definitions"] = json.dumps({
        "decl_change_deg": ("|declination(true position) - declination(assumed position)| for a "
                            "position error of `pos_err_km`, maximised over a ring of bearings "
                            "at that radius. Worst case because the claim it serves must hold "
                            "in every direction; the per-site median ships in sites_json."),
        "wmm_decl_sigma_deg": (f"the MODEL's own stated declination uncertainty, "
                               f"sqrt({WMM_SIGMA_D_BASE_DEG}^2 + "
                               f"({WMM_SIGMA_D_COEF_NT_DEG:.0f}/H_nT)^2) deg, evaluated at each "
                               "site's horizontal intensity. IT IS NOT A MEASUREMENT MADE HERE "
                               "and the two constants are quoted from the WMM technical report "
                               "-- CICI MUST VERIFY THEM against wmm2025 before any derived "
                               "number is printed. The `sensitivity__*` keys give the same "
                               "comparison under four candidate uncertainties so the "
                               "conclusion does not rest on them."),
        "worst_vs_median": ("worst case answers 'can a position error of this size EVER push "
                            "declination past the model uncertainty'; the median answers 'does "
                            "it typically'. The chapter's claim is the first one."),
        "epoch": (f"fixed decimal year {EPOCH}, so the answer is reproducible and does not "
                  "drift with the date the script is run. Declination secular variation is "
                  "real but is a different question from this one."),
        "what_this_does_NOT_show": ("this is the WMM's spatial gradient only. It says nothing "
                                    "about local magnetic anomalies, indoor disturbance, or "
                                    "magnetometer calibration error -- all of which Ch1 and Ch2 "
                                    "own and all of which are larger than these numbers in a "
                                    "building. The claim is narrow on purpose: a COARSE "
                                    "POSITION is good enough to look declination up."),
    })
    arrays["source_kind"] = "analytic (WMM field model evaluated on a grid; no dataset)"
    arrays["git_commit"] = _git()

    name = f"10_declination{SUFFIX}"
    cache.require_span(name, arrays)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(DATA_DIR / f"{name}.npz", **arrays)
    def _jsonable(v):
        a = np.asarray(v)
        if a.dtype.kind not in "fiub":
            return str(v)
        return float(a) if a.ndim == 0 else a.tolist()

    headline = {k: _jsonable(arrays[k]) for k in sorted(arrays)
                if k.startswith(("falsifier__", "sensitivity__"))}
    (DATA_DIR / f"{name}.prov.json").write_text(json.dumps({
        "figure": "sec:cs-tiers (the declination chicken-and-egg beat); no figure yet",
        "script": "book/code/ch10/10_declination.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
        "kind": "analytic",
        "sources": ["WMM via pygeomag (MIT; bundles NOAA/NCEI coefficients, public domain) "
                    "-- cite wmm2025, doi:10.25923/prbc-s316"],
        "span": str(arrays["span"]),
        "definitions": json.loads(arrays["definitions"]),
        "headline_numbers": headline,
        "falsifier": {"asked_by": "navigation-gps-expert (Nova), sec:cs-tiers % KEY block",
                      "question": ("does a position error of order tens of kilometres move "
                                   "declination past the model's stated uncertainty at "
                                   "mid-latitude?"),
                      "verdict": str(arrays["falsifier__verdict_text"])},
        "OWED_TO_CICI": ("verify WMM_SIGMA_D_BASE_DEG = 0.26 and WMM_SIGMA_D_COEF_NT_DEG = 5417 "
                         "against the WMM2025 technical report's declination error model before "
                         "any sigma-derived number is printed. decl_change_deg does not depend "
                         "on them."),
        "git_commit": arrays["git_commit"],
    }, indent=1))
    print(f"\nCached {DATA_DIR / name}.npz  ({len(arrays)} keys)")
    print("\nHEADLINE SCALARS the prose may quote:")
    for k, v in headline.items():
        print(f"   {k:64s} {v}")
    print("\nDone.")


if __name__ == "__main__":
    main()
