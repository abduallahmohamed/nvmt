"""World Magnetic Model (WMM) lookup — expected geomagnetic total intensity
F (and declination/inclination) from (lat, lon, alt, date), for the
magnetometer WMM cross-check in book/chapters/01-imu-eye-view.tex
sec:mag-manual-cal / the 01_mag_calibration CODE-REQUEST.

Backend: `pygeomag` (https://pypi.org/project/pygeomag/, MIT license,
verified via `gh api repos/boxpet/pygeomag/license` -> spdx MIT). It bundles
the OFFICIAL NOAA/NCEI WMM2025 coefficient file (WMM.COF, valid 2025.0-
2030.0, Chulliat et al. 2025 -- `wmm2025` in book/refs.bib) -- itself a US
government work (public domain) -- so both the wrapper code and the
underlying coefficients are commercial-safe. We deliberately do NOT
hardcode any field value anywhere in the book: every WMM number a chapter
script prints must come from `field_at()` at run time.

Install: `pip install pygeomag` (no further dependencies).

WARNING (ruling CH13-R5, WMM epoch rule): `date=None` means "today", so the
returned field DRIFTS from day to day (secular variation). Any script that
EMITS committed artifacts (CSV tables, cached figure data, in-book numbers)
must pass an explicit pinned `date=` -- otherwise re-runs silently rewrite
committed data (this happened twice to 01_mag_calibration_table.csv).
`date=None` is kept only for interactive/exploratory use and warns.
"""
import datetime as _dt
import warnings
from pathlib import Path
from typing import Optional, Union
import numpy as np


class WMMUnavailableError(ImportError):
    """Raised when `pygeomag` is not installed. Never silently falls back
    to a hardcoded field value -- the book requires the number be
    reproducible from the model, not typed in by hand."""
    pass


def decimal_year(date: Optional[Union[float, int, _dt.date, _dt.datetime]] = None) -> float:
    """Convert a calendar date to a decimal year (e.g. 2026-07-05 -> ~2026.51).
    `date=None` uses today. A bare int/float is returned unchanged (already
    a decimal year)."""
    if date is None:
        warnings.warn(
            "wmm.decimal_year: date=None evaluates the WMM at TODAY, which "
            "drifts daily. Emitters of committed artifacts must pass an "
            "explicit pinned date (ruling CH13-R5).",
            stacklevel=2,
        )
        date = _dt.date.today()
    if isinstance(date, (int, float)):
        return float(date)
    if isinstance(date, _dt.datetime):
        date = date.date()
    year_start = _dt.date(date.year, 1, 1)
    year_end = _dt.date(date.year + 1, 1, 1)
    frac = (date - year_start).days / (year_end - year_start).days
    return date.year + frac


def _coefficients_file_for(epoch: float) -> Optional[str]:
    """Return the bundled pygeomag `.COF` file whose 5-year validity window
    contains `epoch`, or None to use pygeomag's default (current) model.

    pygeomag bundles several epochs (WMM_2010/2015/2020/2025). The default
    model (WMM2025) is valid 2025.0-2030.0 and RAISES a "time extends beyond
    model 5-year life span" error outside that window -- so a dataset epoch
    like BROAD's 2021.35 must be evaluated against the matching WMM2020
    coefficients, not the default. Secular drift between epochs is small
    (declination ~0.05 deg/yr, F ~tens of nT/yr), so an in-range approximate
    epoch is also a fine teaching substitute if the exact file is absent.
    """
    try:
        import pygeomag as _pg
    except ImportError:
        return None
    wmm_dir = Path(_pg.__file__).resolve().parent / "wmm"
    # (start_year, file) windows, newest first.
    windows = [(2025.0, "WMM_2025.COF"), (2020.0, "WMM_2020.COF"),
               (2015.0, "WMM_2015v2.COF"), (2010.0, "WMM_2010.COF")]
    for start, fname in windows:
        if start <= epoch < start + 5.0:
            f = wmm_dir / fname
            if f.exists():
                return str(f)
    return None


def field_at(lat_deg: float, lon_deg: float, alt_km: float = 0.0,
             date: Optional[Union[float, int, _dt.date, _dt.datetime]] = None,
             high_resolution: bool = False,
             coefficients_file: Optional[str] = None,
             auto_epoch: bool = False) -> dict:
    """Expected geomagnetic field at (lat, lon, alt, date) from the WMM.

    Returns a dict: F_uT (total intensity), H_uT (horizontal), X/Y/Z_uT
    (NED components), declination_deg, inclination_deg, decimal_year,
    source (attribution string). Raises WMMUnavailableError with install
    instructions if `pygeomag` is missing -- callers must not substitute a
    hardcoded number.

    `coefficients_file` explicitly selects a bundled WMM `.COF` epoch file.
    `auto_epoch=True` picks the bundled epoch whose 5-year window contains
    `date` -- needed for out-of-range dataset epochs (e.g. BROAD's 2021.35),
    which the default WMM2025 model would reject.
    """
    try:
        from pygeomag import GeoMag
    except ImportError as e:
        raise WMMUnavailableError(
            "pygeomag is not installed. It is MIT-licensed and bundles the "
            "official NOAA/NCEI WMM2025-2030 coefficients (public-domain US "
            "government work) -- commercial-safe, no separate data download "
            "needed. Install with:\n    pip install pygeomag\n"
            "https://pypi.org/project/pygeomag/"
        ) from e

    dyear = decimal_year(date)
    if coefficients_file is None and auto_epoch:
        coefficients_file = _coefficients_file_for(dyear)

    if coefficients_file is not None:
        gm = GeoMag(coefficients_file=coefficients_file, high_resolution=high_resolution)
        cof = Path(coefficients_file).name
    else:
        gm = GeoMag(high_resolution=high_resolution)
        cof = "WMM2025 (default)"
    r = gm.calculate(glat=lat_deg, glon=lon_deg, alt=alt_km, time=dyear)
    return {
        "F_uT": r.f / 1000.0,
        "H_uT": r.h / 1000.0,
        "X_uT": r.x / 1000.0,
        "Y_uT": r.y / 1000.0,
        "Z_uT": r.z / 1000.0,
        "declination_deg": r.d,
        "inclination_deg": r.i,
        "decimal_year": dyear,
        "lat_deg": lat_deg, "lon_deg": lon_deg, "alt_km": alt_km,
        "coefficients_file": cof,
        "source": (f"pygeomag v1.x (MIT license, github.com/boxpet/pygeomag) "
                   f"using official NOAA/NCEI WMM coefficients [{cof}] "
                   f"(Chulliat et al., doi:10.25923/prbc-s316)"),
    }


# Worked location used throughout Ch1 (sec:mag-manual-cal): Seattle, WA.
SEATTLE_LAT_DEG = 47.6
SEATTLE_LON_DEG = -122.3


def seattle_field(date=None) -> dict:
    """Convenience wrapper for the book's worked Seattle example."""
    return field_at(SEATTLE_LAT_DEG, SEATTLE_LON_DEG, alt_km=0.0, date=date)


# Worked location for Ch2 (magnetometer online calibration on BROAD data):
# TU Berlin, where BROAD was recorded (~2021.35 epoch).
BERLIN_LAT_DEG = 52.512
BERLIN_LON_DEG = 13.327
BROAD_EPOCH_DECIMAL_YEAR = 2021.35


def berlin_field(date: Optional[Union[float, int, _dt.date, _dt.datetime]] = None) -> dict:
    """WMM reference field at the TU Berlin BROAD site (Ch2 case study).

    Evaluated at BROAD's ~2021.35 recording epoch by default, against the
    matching bundled WMM2020 coefficients (the default WMM2025 model would
    raise, being valid only 2025.0-2030.0). Expected ballpark: F~50 uT,
    declination ~+4.4 deg, inclination ~68 deg.
    """
    dyear = decimal_year(BROAD_EPOCH_DECIMAL_YEAR if date is None else date)
    return field_at(BERLIN_LAT_DEG, BERLIN_LON_DEG, alt_km=0.0, date=dyear,
                    auto_epoch=True)
