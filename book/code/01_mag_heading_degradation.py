#!/usr/bin/env python3
"""Ch1 sec:mag-heading -- "Heading from the Magnetometer: What It Gives, Where
It Fails". Cached arrays behind fig:mag-heading-degradation.

DATA: REAL World Magnetic Model values (NOT synthetic). Every number comes
from the official NOAA/NCEI WMM2025-2030 coefficients via `pygeomag` (MIT
license, bundled coefficients are a public-domain US government work), read
live through `sim.wmm.field_at()` -- never hardcoded, per the book-wide WMM
policy. The caption should say "WMM model values", not "synthetic".

WHAT THE FIGURE SHOWS (the heading-collapse story of sec:mag-heading /
_shared.md's magnetometer-heading convention): a level, clean magnetometer's
magnetic heading lives entirely in the two HORIZONTAL field components, whose
length is B_H = F cos I (eq:mag-horizontal). As you move toward the magnetic
pole the dip angle I climbs toward 90 deg, so cos I -> 0, B_H -> 0, and the
heading solution atan2(-m_y, m_x) becomes ill-conditioned: the heading
uncertainty grows like 1 / B_H = 1 / (F cos I). Near the equator I -> 0 gives
the strongest horizontal field (best heading) but a vanishing vertical
component.

We sweep GEOGRAPHIC latitude 0 -> ~88 deg at a FIXED longitude (Seattle's, so
the book's worked Seattle point lands exactly on the trace), altitude 0, at a
fixed 2026 date, and at each latitude read from the WMM:
  F      total intensity (uT)
  I      inclination / magnetic dip (deg)
  D      declination (deg; magnetic-vs-true north, for the optional inset)
  B_H = F cos I   horizontal component (uT) -- what a compass/heading uses
  B_V = F sin I   vertical (down) component (uT)
  cos I          = B_H / F, the collapse trace (heading strength as a
                   fraction of the total field)
  proxy          heading-uncertainty proxy ~ 1 / (F cos I) = 1 / B_H,
                   normalized to its low-latitude (near-equatorial) value so
                   the trace starts at 1 and blows up toward the pole.

The book's worked Seattle location (dip ~68 deg) is marked as a single point.

Reuses the sim engine only (sim.wmm); no new modeling, nothing hardcoded.

Run:
    python3 book/code/01_mag_heading_degradation.py
    NVMT_FAST=1 python3 book/code/01_mag_heading_degradation.py
"""
import os
import sys
import datetime as _dt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sim import wmm, cache  # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FIGDATA.mkdir(parents=True, exist_ok=True)
FAST = os.environ.get("NVMT_FAST", "0") == "1"

# Fixed geomagnetic reference date so the WMM lookup is deterministic (matches
# the sibling mag scripts' 2026 reference date).
REF_DATE = _dt.date(2026, 7, 7)

# Sweep at Seattle's longitude so the book's worked Seattle point (lat 47.6)
# lies exactly on the swept trace, and altitude 0. Latitude runs from the
# geographic equator up to ~88 deg (just short of the geographic pole, where
# the WMM/dip is near-vertical).
SWEEP_LON_DEG = wmm.SEATTLE_LON_DEG
ALT_KM = 0.0
LAT_MAX_DEG = 88.0


def _sweep_lats():
    if FAST:
        return np.linspace(0.0, LAT_MAX_DEG, 15)
    return np.linspace(0.0, LAT_MAX_DEG, 89)   # 1-deg spacing 0..88


def _read_field(lat_deg):
    """Return (F_uT, I_deg, D_deg) from the WMM at (lat, SWEEP_LON, alt, date)."""
    f = wmm.field_at(lat_deg, SWEEP_LON_DEG, alt_km=ALT_KM, date=REF_DATE)
    return float(f["F_uT"]), float(f["inclination_deg"]), float(f["declination_deg"])


def compute():
    lats = _sweep_lats()
    F = np.zeros_like(lats)
    I = np.zeros_like(lats)
    D = np.zeros_like(lats)
    for k, lat in enumerate(lats):
        F[k], I[k], D[k] = _read_field(lat)

    cos_I = np.cos(np.deg2rad(I))
    B_H = F * cos_I                       # horizontal (north) component, uT
    B_V = F * np.sin(np.deg2rad(I))       # vertical (down) component, uT

    # Heading-uncertainty proxy ~ 1 / B_H, normalized to its low-latitude
    # (near-equatorial) value so the trace starts at 1 and diverges toward the
    # pole. The reference is the sweep's lat=0 sample (the strongest-horizontal,
    # best-heading end); using the trace's own endpoint keeps the normalization
    # reproducible and self-contained.
    B_H_ref = float(B_H[0])
    proxy = B_H_ref / B_H                 # dimensionless, == 1 at lat 0

    # --- Seattle marker (the book's worked example, dip ~68 deg) -------------
    sea = wmm.seattle_field(date=REF_DATE)
    F_sea = float(sea["F_uT"])
    I_sea = float(sea["inclination_deg"])
    D_sea = float(sea["declination_deg"])
    cosI_sea = float(np.cos(np.deg2rad(I_sea)))
    B_H_sea = F_sea * cosI_sea
    B_V_sea = F_sea * float(np.sin(np.deg2rad(I_sea)))
    proxy_sea = B_H_ref / B_H_sea

    return {
        # R4.18 span (Ivy, 2026-08-26). Model evaluation, not measurement: the
        # population is a set of LOOKUP POINTS, and the EPOCH is what makes it
        # reproducible (R4.18 calls for the epoch on anything date-dependent, and the
        # WMM is). The normalization reference is part of the population too: the
        # proxy is relative to this sweep's OWN lat=0 sample.
        "span": (f"REAL WMM MODEL VALUES, not measured data and not synthetic: "
                 f"{len(lats)} lookup points on ONE meridian, geographic latitude "
                 f"0 to {LAT_MAX_DEG:.0f} deg at fixed longitude "
                 f"{SWEEP_LON_DEG:.1f} deg (Seattle's), altitude {ALT_KM:.0f} km, "
                 f"every point evaluated at the PINNED epoch "
                 f"{REF_DATE.isoformat()} through sim.wmm.field_at (NOAA/NCEI "
                 f"WMM2025-2030 coefficients via pygeomag). The sweep stops short of "
                 f"the geographic pole at {LAT_MAX_DEG:.0f} deg because the dip goes "
                 f"near-vertical there and the horizontal component the whole figure "
                 f"is about collapses; no point is dropped for any other reason. The "
                 f"Seattle marker is ONE additional lookup at the same epoch, not a "
                 f"member of the swept array. **The heading proxy is NORMALIZED to "
                 f"this sweep's own lat = 0 sample**, so it is 1 there by "
                 f"construction and is a relative degradation curve, not an absolute "
                 f"heading uncertainty in degrees. No seed and no noise model: "
                 f"nothing here is stochastic. "
                 + (f"FAST SMOKE ARM: {len(lats)} points; NOT the published run."
                    if FAST else
                    f"FULL arm: {len(lats)} points at 1 deg spacing; this is the "
                    f"published run.")),
        "provenance": np.array(
            "REAL WMM model values (NOT synthetic): official NOAA/NCEI "
            "WMM2025-2030 coefficients via pygeomag (MIT), read live through "
            "sim.wmm.field_at(); sweep of geographic latitude 0..88 deg at "
            f"fixed longitude {SWEEP_LON_DEG:.1f} deg (Seattle), altitude 0, "
            f"date {REF_DATE.isoformat()}. See 01_mag_heading_degradation.py "
            "docstring."),
        "wmm_source": np.array(sea["source"]),
        "ref_date": np.array(REF_DATE.isoformat()),
        "sweep_lon_deg": np.array(SWEEP_LON_DEG),
        "alt_km": np.array(ALT_KM),
        # --- swept traces (all indexed by lat) ---
        "lat_deg": lats,
        "F_uT": F,
        "inclination_deg": I,
        "declination_deg": D,
        "B_H_uT": B_H,
        "B_V_uT": B_V,
        "cos_I": cos_I,                 # = B_H / F, the collapse trace
        "heading_uncertainty_proxy": proxy,   # ~ 1/(F cos I), normalized to lat 0
        "B_H_over_F": cos_I,            # explicit alias (B_H/F == cos I)
        "proxy_norm_ref_B_H_uT": np.array(B_H_ref),
        # --- Seattle marker ---
        "seattle_lat_deg": np.array(wmm.SEATTLE_LAT_DEG),
        "seattle_F_uT": np.array(F_sea),
        "seattle_inclination_deg": np.array(I_sea),
        "seattle_declination_deg": np.array(D_sea),
        "seattle_cos_I": np.array(cosI_sea),
        "seattle_B_H_uT": np.array(B_H_sea),
        "seattle_B_V_uT": np.array(B_V_sea),
        "seattle_B_H_over_F": np.array(cosI_sea),
        "seattle_heading_uncertainty_proxy": np.array(proxy_sea),
    }


def _nearest(lats, target):
    return int(np.argmin(np.abs(lats - target)))


def main():
    print(f"=== 01_mag_heading_degradation (FAST={FAST}) ===")
    print(f"  REAL WMM sweep: lat 0..{LAT_MAX_DEG:.0f} deg at lon "
          f"{SWEEP_LON_DEG:.1f}, alt 0, date {REF_DATE.isoformat()}")
    name = "01_mag_heading_degradation" + ("_fast" if FAST else "")
    d = cache.cache(name, compute)

    lats = d["lat_deg"]
    F = d["F_uT"]; I = d["inclination_deg"]
    BH = d["B_H_uT"]; cosI = d["cos_I"]; proxy = d["heading_uncertainty_proxy"]

    # low (near-equator) / mid (Seattle latitude) / high (near-pole) samples
    i_lo = 0
    i_mid = _nearest(lats, float(d["seattle_lat_deg"]))
    i_hi = len(lats) - 1

    print("\n-- B_H/F (= cos I) and heading-uncertainty proxy 1/(F cos I) --")
    for label, i in (("low  ", i_lo), ("mid  ", i_mid), ("high ", i_hi)):
        print(f"  {label} lat={lats[i]:5.1f} deg  I={I[i]:5.2f} deg  "
              f"F={F[i]:6.2f} uT  B_H={BH[i]:6.3f} uT  "
              f"B_H/F={cosI[i]:.4f}  proxy={proxy[i]:8.2f}x")

    print("\n-- Seattle worked point (dip ~68 deg) --")
    print(f"  lat={float(d['seattle_lat_deg']):.1f} deg  "
          f"I={float(d['seattle_inclination_deg']):.2f} deg  "
          f"F={float(d['seattle_F_uT']):.2f} uT  "
          f"B_H={float(d['seattle_B_H_uT']):.3f} uT  "
          f"B_H/F={float(d['seattle_B_H_over_F']):.4f}  "
          f"proxy={float(d['seattle_heading_uncertainty_proxy']):.2f}x")

    print("\n-- collapse toward the pole (B_H -> 0 as I -> 90 deg) --")
    print(f"  at lat={lats[i_hi]:.1f} deg: I={I[i_hi]:.3f} deg, "
          f"B_H={BH[i_hi]:.4f} uT ({100*cosI[i_hi]:.2f}% of F), "
          f"proxy={proxy[i_hi]:.1f}x the equatorial value")
    print(f"  confirmed: B_H shrinks from {BH[i_lo]:.2f} uT (equator) to "
          f"{BH[i_hi]:.3f} uT near the pole as the dip steepens.")

    print("\nDone.")


if __name__ == "__main__":
    main()
