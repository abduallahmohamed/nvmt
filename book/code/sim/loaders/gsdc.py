"""Google Smartphone Decimeter Challenge 2021 (GSDC-2021) -- Android raw GNSS +
smartphone IMU on a moving car, with survey-grade post-processed truth.

LICENCE + ATTRIBUTION
    The underlying corpus is Google's "Android smartphones high accuracy GNSS
    datasets" (Kaggle `google/android-smartphones-high-accuracy-datasets`), whose
    licence field reads **"Attribution 4.0 International (CC BY 4.0)"**. That was
    read from the STRUCTURED metadata field returned by the Kaggle API
    (`kaggle datasets metadata -p . google/android-smartphones-high-accuracy-datasets`
    -> `licenses[0].name`), not from README prose -- the book's licence rule.
    Commercial-safe WITH attribution, so every caption, data card and printed
    number sourced from it carries a reader-facing citation.

    Required attribution string (`ATTRIBUTION` below), which names the data paper
    the dataset's own description asks readers to cite:

        Fu, Guoyu (Michael), Khider, Mohammed, van Diggelen, Frank, "Android Raw
        GNSS Measurement Datasets for Precise Positioning," Proceedings of the
        33rd International Technical Meeting of the Satellite Division of The
        Institute of Navigation (ION GNSS+ 2020), September 2020, pp. 1925-1937.
        https://doi.org/10.33012/2020.17628

    Bib keys: `gsdc2021` (the dataset) + `fu2020androidraw` (the data paper).

    ONE SCOPE CAVEAT, recorded rather than glossed. The FILES this loader reads
    are downloaded from the Kaggle COMPETITION `google-smartphone-decimeter-challenge`,
    which is a different Kaggle object from the dataset whose licence field was
    read, and a competition exposes no licence field at all. Every collection in
    `SUBSET` was therefore chosen to be one that ALSO appears in the CC-BY-4.0
    standalone dataset (verified by listing both file trees and intersecting the
    collection names: the standalone dataset's 17 collections are a strict subset
    of the competition's 29 training collections). The observations and the SPAN
    truth we use are thus published under CC-BY-4.0 independently of the
    competition. `derived.csv` is the competition's own re-expression of those
    same logs and has no separate publication; the book never redistributes any
    of it -- `book/code/sim/data/` is gitignored, only derived statistics ship.

WHAT IS IN IT
    73 training traces, 29 collections, San Francisco Bay Area, 2020-05 to
    2021-04. Multiple phones logged simultaneously on one dashboard about 20 cm
    apart, so a collection is a genuine MULTI-DEVICE simultaneous recording.

    Environment, IN THE HOST'S OWN WORDS and no further (the competition's ION
    GNSS+ 2021 call, `Google_Smartphone_Decimeter_Challenge_2021.pdf`):
        "Most traces are collected in US Bay area highways with open sky. Small
        portions of some traces exhibit sparse buildings, overpasses, or trees."
    and the 2020 data paper: "These datasets were collected on highways in the US
    San Francisco Bay Area in the summer of 2020."
    **There is no urban-canyon or downtown subset in GSDC-2021.** The region code
    in a collection name (MTV, SF, SVL, RWC, SJC) is a naming convention, not an
    environment label: the two 2020-09-04-US-SF collections in `SUBSET` both START
    in Mountain View and run north on the peninsula (measured truth extent
    lat 37.41-37.63), and every trace in `SUBSET` has a median ground speed
    between 25 and 34 m/s. Any per-environment split of this corpus is a split
    over SEGMENTS inside a highway drive, keyed on a measured sky-visibility proxy,
    never a per-trace label. `gsdc_inventory` publishes those proxies.

UNITS, FRAMES, RATES (verified by loading, not from documentation)
    truth (`ground_truth.csv`)  1 Hz, WGS84 lat/lon + height above the WGS84
        ELLIPSOID (metres), plus speed (m/s) and course (deg). Post-processed
        NovAtel SPAN + Waypoint Inertial Explorer, tightly-coupled IMU+GNSS, base
        stations solved in 2020, and **the SPAN-to-phone lever arm is already
        compensated**, so the truth is the phone's own position (data paper 3.1).
    truth (`supplemental/SPAN_<Phone>_10Hz.nmea`)  the SAME solution at 10 Hz in
        NMEA GGA+RMC pairs. The 10 Hz file is the primary product; the 1 Hz CSV is
        the competition's resampling of it onto the derived epoch grid.
    derived (`<Phone>_derived.csv`)  per-epoch, per-signal satellite table:
        satellite ECEF position (m) and velocity (m/s) AT TRANSMIT TIME, satellite
        clock bias (m) and drift (m/s), raw pseudorange (m) and its reported
        1-sigma (m), inter-signal range bias (m), and modelled ionospheric and
        tropospheric delay (m). ~1 Hz. NO Doppler and NO C/N0 -- those live in the
        GnssLog and this loader JOINS them (see below).
    raw log (`<Phone>_GnssLog.txt`)  Android GnssLogger v2.0.4.2 text CSV, mixed
        record types. `Raw` = one row per satellite signal per epoch (~1 Hz):
        ReceivedSvTimeNanos, Cn0DbHz, PseudorangeRateMetersPerSecond (Doppler as a
        range rate, m/s), AccumulatedDeltaRangeMeters (carrier phase, m), State
        bitmap, MultipathIndicator, AgcDb. `Status` = the receiver's own reported
        azimuth/elevation per satellite. `UncalAccel` (m/s^2), `UncalGyro` (rad/s),
        `UncalMag` (uT) each carry the reading AND the bias/drift the platform
        would subtract; this loader returns the CALIBRATED difference and keeps the
        bias arrays in `meta`.
    baseline (`baseline_locations_train.csv`)  the competition's own weighted
        least-squares position per epoch. Treated here as an EPHEMERIS-CLASS input
        a real receiver legitimately has: it is what the Sagnac correction and the
        satellite-elevation geometry are referenced to, so no experiment has to
        borrow truth to build its own inputs.

THE EPOCH-LABEL TRAP, measured (this is the single most expensive thing to get
wrong in this dataset, and it fails SILENTLY)
    `derived.csv`'s `millisSinceGpsEpoch` is NOT the epoch's reception time. It
    labels the epoch one second LATER. `ground_truth.csv` and
    `baseline_locations_train.csv` share the true grid (verified: on all 11 traces
    of `SUBSET` the baseline's first timestamp equals the truth's EXACTLY, while
    derived's is 999-2000 ms later). Three independent confirmations:
      1. the reception time IMPLIED by the row itself,
         `receivedSvTimeInGpsNanos*1e-9 + rawPrM/c`, sits -999.05 ms from its own
         `millisSinceGpsEpoch` (p10..p90 -1015.4..-986.4 ms, the spread being the
         receiver clock bias wandering);
      2. the raw log's own clock, `TimeNanos - FullBiasNanos - BiasNanos`, spans
         exactly the ground-truth timestamps to the millisecond;
      3. interpolating truth to each epoch, the per-satellite residual about the
         epoch's own clock is 17.69 m on the label grid and 12.65 m on the implied
         grid (the minimum of a sweep over +-2 s of shift).
    Cost of believing the label, measured end to end on 2020-09-04-US-SF-1/Pixel4:
    a weighted least-squares fix built on this loader's corrected pseudoranges
    scores **p50 3.93 m / p95 13.85 m** horizontal against truth when the epoch
    time is taken from the data (the competition's own baseline scores 3.72 /
    10.80 on the same trace, so the reconstruction is right), and **p50 24.68 m /
    p95 35.30 m** when the label is believed -- six times worse, with no error, no
    warning, and a perfectly plausible-looking number.
    `epoch_time` selects between them, and `"label"` is kept ON PURPOSE so an
    experiment can MEASURE the cost rather than assert it (the same reason
    `sim.tight.epochs_from_scenario` keeps `sigma_from="constant"`).

THE PSEUDORANGE CORRECTION, verified against truth
        corrected_pr = rawPrM + satClkBiasM - isrbM - ionoDelayM - tropoDelayM
    and the receiver clock bias is LEFT IN, because that is what
    `sim.tight.TightlyCoupledEKF` estimates (`pseudorange_row` predicts
    `range + clkb`). `isrbM` is not optional: dropping it takes the residual about
    a single common clock from 12.65 m to 219.93 m. The satellite position is
    published at TRANSMIT time, so a Sagnac rotation into the reception-time ECEF
    frame is required -- omitting it costs 18.25 m against 12.65 m on the same
    epochs. `sagnac_rotate` does it, referenced to the baseline position.

WHAT IS NOT UNIFORMLY PRESENT -- check before you plan an experiment
    Measured over `SUBSET` and published as data by `gsdc_inventory`:

      * INERTIAL PRESENCE IS PER TRACE. 8 of 11 carry UncalAccel/UncalGyro/UncalMag;
        all three 2020-08-06-US-MTV-2 traces carry Raw and NO inertial stream at all.
      * AND PRESENCE IS NOT COVERAGE. Of the 8, only 6 cover more than 90 % of their
        drive. The two Mi8 traces log at a nominal 200 Hz and stop after about three
        minutes, in a SINGLE jump -- coverage 0.10 and 0.07, with maximum gaps of
        1518 s and 2278 s. `has_imu` is the wrong filter; `imu_coverage_frac` is the
        right one. Nominal rates across the subset run 100 Hz to 500 Hz.
      * THE BIAS COLUMNS ARE NOT ALWAYS THERE, under the SAME logger version string.
        The May-2020 traces write `UncalAccel` with three columns and no bias; the
        September ones write six. So two traces in `SUBSET` return an UNCALIBRATED
        stream, and `imu.meta["bias_columns_present"]` is the only thing that says so.
      * The three Mi8 traces carry NO `Status` records, so no receiver-reported
        azimuth or elevation; this loader computes the geometry instead.
      * No trace in `SUBSET` carries `Fix` or `OrientationDeg` records.

    THE DEVICE FRAME IS NOT THE VEHICLE FRAME AND THE MOUNTING IS NOT PUBLISHED.
    Android's sensor frame is x right / y up / z out of the screen, and the phones
    sit in a dashboard cradle, so the inertial stream is NOT in the book's FRD body
    frame and no fixed rotation can be assumed. This loader does NOT rotate it. It
    reports the measured static gravity direction in `meta` so a caller can see
    which axis gravity is on, and any navigation use owes a device-to-vehicle
    alignment estimated from the data.

Fetch (see `fetch_gsdc_subset`): needs an accepted-rules Kaggle account and the
Kaggle CLI. The token is read from the environment and never printed or logged.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from ..schema import IMUSample, DatasetNotFoundError

# --------------------------------------------------------------------------
# provenance constants
# --------------------------------------------------------------------------
LICENSE = "CC-BY-4.0"
LICENSE_SOURCE = ("Kaggle API structured metadata field, dataset "
                  "google/android-smartphones-high-accuracy-datasets, "
                  "licenses[0].name == 'Attribution 4.0 International (CC BY 4.0)'")
CITE_KEYS = ("gsdc2021", "fu2020androidraw")
ATTRIBUTION = (
    "Google Android GPS team, Android smartphones high accuracy GNSS datasets "
    "(CC BY 4.0). Cite: Fu, Guoyu (Michael), Khider, Mohammed, van Diggelen, "
    "Frank, \"Android Raw GNSS Measurement Datasets for Precise Positioning,\" "
    "Proceedings of the 33rd International Technical Meeting of the Satellite "
    "Division of The Institute of Navigation (ION GNSS+ 2020), September 2020, "
    "pp. 1925-1937. https://doi.org/10.33012/2020.17628"
)
TRUTH_KIND = ("post-processed NovAtel SPAN ISA-100C + Waypoint Inertial Explorer, "
              "tightly-coupled IMU+GNSS, WGS84, lever arm compensated to the phone; "
              "10 Hz NMEA primary, 1 Hz CSV on the derived epoch grid")
COMPETITION = "google-smartphone-decimeter-challenge"

# The host's own environment sentence. Quoted, never paraphrased into a label.
HOST_ENVIRONMENT_STATEMENT = (
    "Most traces are collected in US Bay area highways with open sky. Small "
    "portions of some traces exhibit sparse buildings, overpasses, or trees. "
    "(Google Android GPS Team, GSDC at ION GNSS+ 2021 call for abstracts, "
    "2021-05-12)"
)

# --------------------------------------------------------------------------
# constants (WGS84 + GNSS). None of these is a dataset number.
# --------------------------------------------------------------------------
C_LIGHT = 299792458.0                  # m/s, exact by definition
WGS84_A = 6378137.0                    # m
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)
OMEGA_EARTH = 7.2921151467e-5          # rad/s, WGS84 earth rotation rate
GPS_UTC_EPOCH_OFFSET_MS = 315964800000  # 1980-01-06 vs 1970-01-01, leap seconds NOT included

CONSTELLATION_NAMES = {0: "UNKNOWN", 1: "GPS", 2: "SBAS", 3: "GLONASS", 4: "QZSS",
                       5: "BEIDOU", 6: "GALILEO", 7: "IRNSS"}

# derived `signalType` -> the carrier band its GnssLog twin will be found on.
SIGNAL_BAND = {
    "GPS_L1": "L1", "GPS_L5": "L5", "GAL_E1": "L1", "GAL_E5A": "L5",
    "GLO_G1": "G1", "GLO_G2": "G2", "BDS_B1I": "B1", "BDS_B1C": "L1",
    "BDS_B2A": "L5", "QZS_J1": "L1", "QZS_J5": "L5", "GAL_E5B": "E5B",
    "GPS_L2": "L2",
}
# QZSS is numbered 193..202 by the Android API and 1..10 in `derived.csv`.
# Found by loading: derived carries svid 2 where the raw log carries 194.
QZSS_SVID_OFFSET = 192

# --------------------------------------------------------------------------
# the curated subset
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class TraceRef:
    """One (collection, phone) pair -- the unit of everything in this module."""
    collection: str
    phone: str

    @property
    def key(self) -> str:
        return f"{self.collection}/{self.phone}"


#: The curated subset the book keeps on disk. Chosen under three constraints,
#: all of which are checkable rather than asserted:
#:   (1) every collection here ALSO appears in the CC-BY-4.0 standalone dataset,
#:       so the licence does not depend on the competition's terms;
#:   (2) at least three distinct phone models across at least two collections,
#:       and three collections carry all three simultaneously, which is what
#:       makes a same-instant device-to-device comparison possible;
#:   (3) the widest span of sky/route conditions the host's OWN descriptions
#:       admit, which for GSDC-2021 is highway with varying build-up and terrain
#:       -- not open-sky-vs-canyon, because this corpus has no canyon.
#: 2020-05-21-US-MTV-2 is in for a fourth reason: its Pixel logs run at ~408 Hz,
#: which is where the inertial-rate spread across the corpus shows up.
SUBSET: Tuple[TraceRef, ...] = (
    TraceRef("2020-09-04-US-SF-1", "Mi8"),
    TraceRef("2020-09-04-US-SF-1", "Pixel4"),
    TraceRef("2020-09-04-US-SF-1", "Pixel4XL"),
    TraceRef("2020-09-04-US-SF-2", "Mi8"),
    TraceRef("2020-09-04-US-SF-2", "Pixel4"),
    TraceRef("2020-09-04-US-SF-2", "Pixel4XL"),
    TraceRef("2020-08-06-US-MTV-2", "Mi8"),
    TraceRef("2020-08-06-US-MTV-2", "Pixel4"),
    TraceRef("2020-08-06-US-MTV-2", "Pixel4XL"),
    TraceRef("2020-05-21-US-MTV-2", "Pixel4"),
    TraceRef("2020-05-21-US-MTV-2", "Pixel4XL"),
)

SHARED_FILES: Tuple[str, ...] = (
    "metadata/constellation_type_mapping.csv",
    "metadata/raw_state_bit_map.json",
    "metadata/accumulated_delta_range_state_bit_map.json",
    "baseline_locations_train.csv",
)


def subset_files(subset: Sequence[TraceRef] = SUBSET) -> List[str]:
    """The exact competition-relative paths `fetch_gsdc_subset` pulls."""
    out = list(SHARED_FILES)
    for tr in subset:
        c, p = tr.collection, tr.phone
        out += [f"train/{c}/{p}/ground_truth.csv",
                f"train/{c}/{p}/{p}_derived.csv",
                f"train/{c}/{p}/supplemental/SPAN_{p}_10Hz.nmea",
                f"train/{c}/{p}/{p}_GnssLog.txt"]
    return out


FETCH_INSTRUCTIONS = """\
GSDC-2021 data not found locally. It is ~870 MB for the curated subset and is
NEVER committed (book/code/sim/data/ is gitignored).

  1. Create a Kaggle account, open
     https://www.kaggle.com/competitions/google-smartphone-decimeter-challenge
     and ACCEPT THE COMPETITION RULES (the download 403s otherwise).
  2. Put your API token where this loader can read it, WITHOUT committing it:
       export KAGGLE_API_TOKEN=...        # or ~/.kaggle/kaggle.json
  3. python3 -c "from sim.loaders.gsdc import fetch_gsdc_subset; fetch_gsdc_subset()"

`fetch_gsdc_subset` is idempotent (it skips files already on disk) and writes
`manifest.json` recording every file's size and md5.
"""


def gsdc_root(root_dir: Optional[Union[str, Path]] = None) -> Path:
    """Where the raw data lives. `book/code/sim/data/gsdc` unless overridden by
    the caller or by `NVMT_GSDC_DIR`."""
    if root_dir is not None:
        return Path(root_dir)
    env = os.environ.get("NVMT_GSDC_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1] / "data" / "gsdc"


def trace_dir(root: Path, tr: TraceRef) -> Path:
    return root / "train" / tr.collection / tr.phone


# --------------------------------------------------------------------------
# fetch + manifest
# --------------------------------------------------------------------------
def _kaggle_cli() -> str:
    """Locate the Kaggle CLI. Never reads, prints or logs the token."""
    for cand in (os.environ.get("KAGGLE_CLI"),
                 str(Path.home() / "Library/Python/3.13/bin/kaggle"),
                 "kaggle"):
        if not cand:
            continue
        try:
            subprocess.run([cand, "--version"], capture_output=True, check=True)
            return cand
        except Exception:
            continue
    raise RuntimeError("kaggle CLI not found; `pip install kaggle` and retry.\n"
                       + FETCH_INSTRUCTIONS)


def fetch_gsdc_subset(root_dir: Optional[Union[str, Path]] = None,
                      subset: Sequence[TraceRef] = SUBSET,
                      *, quiet: bool = False) -> Path:
    """Download the curated subset, skipping anything already present.

    Requires an accepted-rules Kaggle account. The token is taken from the
    environment (`KAGGLE_API_TOKEN`) or `~/.kaggle/kaggle.json` by the CLI itself;
    this function never reads, echoes or stores it.
    """
    root = gsdc_root(root_dir)
    root.mkdir(parents=True, exist_ok=True)
    cli = _kaggle_cli()
    for rel in subset_files(subset):
        dest = root / rel
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        cmd = [cli, "competitions", "download", "-c", COMPETITION,
               "-f", rel, "-p", str(dest.parent), "-q"]
        if not quiet:
            print(f"fetching {rel}")
        subprocess.run(cmd, check=True)
        zipped = dest.parent / (dest.name + ".zip")
        if zipped.exists():
            import zipfile
            with zipfile.ZipFile(zipped) as z:
                z.extractall(dest.parent)
            zipped.unlink()
        if not dest.exists():
            raise RuntimeError(f"kaggle did not produce {dest}")
    write_manifest(root, subset)
    return root


def _md5(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def write_manifest(root_dir: Optional[Union[str, Path]] = None,
                   subset: Sequence[TraceRef] = SUBSET) -> Path:
    """Record exactly what is on disk: path, byte size, md5. This is the only
    statement anyone downstream gets about WHICH bytes a number came from, since
    the bytes themselves are never committed."""
    root = gsdc_root(root_dir)
    files = []
    total = 0
    for rel in subset_files(subset):
        p = root / rel
        if not p.exists():
            files.append({"path": rel, "present": False})
            continue
        n = p.stat().st_size
        total += n
        files.append({"path": rel, "present": True, "bytes": n, "md5": _md5(p)})
    man = {
        "dataset": "GSDC-2021 (Google Smartphone Decimeter Challenge 2021)",
        "source": f"Kaggle competition {COMPETITION}",
        "license": LICENSE,
        "license_source": LICENSE_SOURCE,
        "attribution": ATTRIBUTION,
        "cite_keys": list(CITE_KEYS),
        "truth": TRUTH_KIND,
        "host_environment_statement": HOST_ENVIRONMENT_STATEMENT,
        "subset": [t.key for t in subset],
        "n_files": len(files),
        "n_present": sum(1 for f in files if f.get("present")),
        "total_bytes": total,
        "files": files,
    }
    out = root / "manifest.json"
    out.write_text(json.dumps(man, indent=2))
    return out


def read_manifest(root_dir: Optional[Union[str, Path]] = None) -> dict:
    p = gsdc_root(root_dir) / "manifest.json"
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    return json.loads(p.read_text())


def list_gsdc_traces(root_dir: Optional[Union[str, Path]] = None,
                     subset: Sequence[TraceRef] = SUBSET) -> List[TraceRef]:
    """The traces actually present on disk (derived + truth both readable)."""
    root = gsdc_root(root_dir)
    out = []
    for tr in subset:
        d = trace_dir(root, tr)
        if (d / "ground_truth.csv").exists() and (d / f"{tr.phone}_derived.csv").exists():
            out.append(tr)
    return out


# --------------------------------------------------------------------------
# geodesy
# --------------------------------------------------------------------------
def llh_to_ecef(lat_deg, lon_deg, h_m) -> np.ndarray:
    """WGS84 geodetic -> ECEF, metres. Height is above the ELLIPSOID (which is
    what `heightAboveWgs84EllipsoidM` is; feeding it a mean-sea-level height puts
    the position tens of metres out vertically)."""
    lat = np.radians(np.asarray(lat_deg, float))
    lon = np.radians(np.asarray(lon_deg, float))
    h = np.asarray(h_m, float)
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat) ** 2)
    return np.stack([(n + h) * np.cos(lat) * np.cos(lon),
                     (n + h) * np.cos(lat) * np.sin(lon),
                     (n * (1.0 - WGS84_E2) + h) * np.sin(lat)], axis=-1)


def ned_rotation(lat_deg: float, lon_deg: float) -> np.ndarray:
    """R such that `R @ (x_ecef - x0_ecef)` is NED at (lat, lon)."""
    la, lo = np.radians(float(lat_deg)), np.radians(float(lon_deg))
    return np.array([
        [-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo),  np.cos(la)],
        [-np.sin(lo),               np.cos(lo),               0.0],
        [-np.cos(la) * np.cos(lo), -np.cos(la) * np.sin(lo), -np.sin(la)],
    ])


def sagnac_rotate(sat_ecef: np.ndarray, rx_ecef: np.ndarray) -> np.ndarray:
    """Rotate satellite positions published at TRANSMIT time into the ECEF frame
    at RECEPTION time (the Sagnac / earth-rotation correction).

    Measured cost of skipping it on 2020-09-04-US-SF-1/Pixel4: the per-satellite
    residual about the epoch clock goes from 12.65 m to 18.25 m. `rx_ecef` only
    needs to be good to tens of metres, so the competition baseline is enough and
    truth is never required.
    """
    sat = np.atleast_2d(np.asarray(sat_ecef, float))
    rx = np.asarray(rx_ecef, float)
    tau = np.linalg.norm(sat - rx, axis=-1) / C_LIGHT
    th = OMEGA_EARTH * tau
    out = np.empty_like(sat)
    out[:, 0] = np.cos(th) * sat[:, 0] + np.sin(th) * sat[:, 1]
    out[:, 1] = -np.sin(th) * sat[:, 0] + np.cos(th) * sat[:, 1]
    out[:, 2] = sat[:, 2]
    return out.reshape(np.shape(sat_ecef))


def elevation_azimuth_deg(sat_ecef: np.ndarray, rx_ecef: np.ndarray,
                          lat_deg: float, lon_deg: float) -> Tuple[np.ndarray, np.ndarray]:
    """Geometric elevation and azimuth (deg) of satellites seen from `rx_ecef`."""
    d = np.atleast_2d(np.asarray(sat_ecef, float)) - np.asarray(rx_ecef, float)
    ned = d @ ned_rotation(lat_deg, lon_deg).T
    horiz = np.hypot(ned[:, 0], ned[:, 1])
    elev = np.degrees(np.arctan2(-ned[:, 2], horiz))
    azim = np.degrees(np.arctan2(ned[:, 1], ned[:, 0])) % 360.0
    return elev, azim


# --------------------------------------------------------------------------
# csv helpers (numpy + stdlib csv only -- no pandas anywhere in `sim`)
# --------------------------------------------------------------------------
def _read_csv_columns(path: Path) -> Dict[str, np.ndarray]:
    with open(path, newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        cols: List[List[str]] = [[] for _ in header]
        for row in rdr:
            for i, v in enumerate(row):
                cols[i].append(v)
    out = {}
    for name, vals in zip(header, cols):
        arr = np.array(vals, dtype=object)
        try:
            out[name] = np.array(vals, dtype=np.int64)
            continue
        except (ValueError, OverflowError):
            pass
        try:
            out[name] = np.array([float(v) if v not in ("", "null", "NA") else np.nan
                                  for v in vals], dtype=float)
        except ValueError:
            out[name] = arr.astype(str)
    return out


# --------------------------------------------------------------------------
# truth
# --------------------------------------------------------------------------
def load_gsdc_truth(root_dir: Optional[Union[str, Path]], tr: TraceRef) -> dict:
    """The 1 Hz `ground_truth.csv`, on the SHARED clock (GPS seconds).

    Keys: `t_gps_s`, `lat_deg`, `lon_deg`, `height_ellipsoid_m`, `speed_ms`,
    `course_deg`, `hdop`, `vdop`, `ecef_m` (N,3), plus `meta`.
    """
    root = gsdc_root(root_dir)
    p = trace_dir(root, tr) / "ground_truth.csv"
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    c = _read_csv_columns(p)
    t = np.asarray(c["millisSinceGpsEpoch"], float) / 1000.0
    lat = np.asarray(c["latDeg"], float)
    lon = np.asarray(c["lngDeg"], float)
    h = np.asarray(c["heightAboveWgs84EllipsoidM"], float)
    return {
        "t_gps_s": t,
        "lat_deg": lat, "lon_deg": lon, "height_ellipsoid_m": h,
        "speed_ms": np.asarray(c["speedMps"], float),
        "course_deg": np.asarray(c["courseDegree"], float),
        "hdop": np.asarray(c["hDop"], float), "vdop": np.asarray(c["vDop"], float),
        "ecef_m": llh_to_ecef(lat, lon, h),
        "meta": {"source": f"GSDC-2021 {tr.key} ground_truth.csv", "rate_hz": 1.0,
                 "kind": TRUTH_KIND, "license": LICENSE, "cite_keys": list(CITE_KEYS),
                 "height_datum": "WGS84 ellipsoid"},
    }


def load_gsdc_span_nmea(root_dir: Optional[Union[str, Path]], tr: TraceRef) -> Optional[dict]:
    """The 10 Hz SPAN NMEA truth (GGA position + RMC speed/course).

    Returns None when the supplemental file was not downloaded. Time is NMEA
    UTC-of-day, so it is returned as `t_utc_s_of_day` PLUS `t_gps_s` reconstructed
    from the date in the RMC sentence; the day rollover is handled by unwrapping.
    """
    root = gsdc_root(root_dir)
    p = trace_dir(root, tr) / "supplemental" / f"SPAN_{tr.phone}_10Hz.nmea"
    if not p.exists():
        return None
    lat, lon, alt, tod, spd, crs, geoid = [], [], [], [], [], [], []
    last_gga = None
    for line in open(p, errors="replace"):
        f = line.strip().split("*")[0].split(",")
        if f[0].endswith("GGA") and len(f) >= 12 and f[2]:
            hh = float(f[1][0:2]) * 3600 + float(f[1][2:4]) * 60 + float(f[1][4:])
            la = float(f[2][:2]) + float(f[2][2:]) / 60.0
            if f[3] == "S":
                la = -la
            lo = float(f[4][:3]) + float(f[4][3:]) / 60.0
            if f[5] == "W":
                lo = -lo
            last_gga = (hh, la, lo, float(f[9]), float(f[11]) if f[11] else np.nan)
        elif f[0].endswith("RMC") and last_gga is not None and len(f) >= 9:
            hh, la, lo, al, ge = last_gga
            tod.append(hh); lat.append(la); lon.append(lo); alt.append(al); geoid.append(ge)
            spd.append(float(f[7]) * 0.514444 if f[7] else np.nan)   # knots -> m/s
            crs.append(float(f[8]) if f[8] else np.nan)
            last_gga = None
    if not tod:
        return None
    tod = np.asarray(tod, float)
    tod = tod + 86400.0 * np.cumsum(np.concatenate([[0.0], (np.diff(tod) < -43200.0).astype(float)]))
    lat = np.asarray(lat); lon = np.asarray(lon); alt = np.asarray(alt); geoid = np.asarray(geoid)
    return {
        "t_utc_s_of_day": tod, "lat_deg": lat, "lon_deg": lon,
        "altitude_msl_m": alt, "geoid_separation_m": geoid,
        # GGA altitude is above MEAN SEA LEVEL and the geoid separation is in the
        # same sentence, so the ellipsoidal height the CSV truth uses is the sum.
        "height_ellipsoid_m": alt + geoid,
        "speed_ms": np.asarray(spd), "course_deg": np.asarray(crs),
        "meta": {"source": f"GSDC-2021 {tr.key} SPAN_{tr.phone}_10Hz.nmea",
                 "rate_hz": 10.0, "kind": TRUTH_KIND, "license": LICENSE,
                 "time_base": "NMEA UTC time of day, unwrapped over midnight; NOT "
                              "GPS seconds. Align to the 1 Hz CSV truth, which is on "
                              "the shared GPS clock."},
    }


def load_gsdc_baseline(root_dir: Optional[Union[str, Path]], tr: TraceRef) -> Optional[dict]:
    """The competition's own weighted-least-squares fix for this trace.

    An EPHEMERIS-CLASS input: a real receiver has a coarse position solution, so
    referencing the Sagnac rotation and the elevation geometry to this instead of
    to truth keeps every derived quantity free of truth (my banked rule --
    reconstructing a filter input from truth is exact and still makes the diet
    arguable). Returns None when `baseline_locations_train.csv` is absent.
    """
    root = gsdc_root(root_dir)
    p = root / "baseline_locations_train.csv"
    if not p.exists():
        return None
    c = _read_csv_columns(p)
    m = (c["collectionName"].astype(str) == tr.collection) & \
        (c["phoneName"].astype(str) == tr.phone)
    if not m.any():
        return None
    lat = np.asarray(c["latDeg"], float)[m]
    lon = np.asarray(c["lngDeg"], float)[m]
    h = np.asarray(c["heightAboveWgs84EllipsoidM"], float)[m]
    return {"t_gps_s": np.asarray(c["millisSinceGpsEpoch"], float)[m] / 1000.0,
            "lat_deg": lat, "lon_deg": lon, "height_ellipsoid_m": h,
            "ecef_m": llh_to_ecef(lat, lon, h),
            "meta": {"source": "GSDC-2021 baseline_locations_train.csv",
                     "kind": "the competition's own WLS position solution",
                     "license": LICENSE}}


# --------------------------------------------------------------------------
# the raw log
# --------------------------------------------------------------------------
_STREAM_PREFIXES = ("Raw", "Status", "UncalAccel", "UncalGyro", "UncalMag",
                    "Fix", "OrientationDeg")


def _parse_gnsslog(path: Path, streams: Sequence[str]) -> Tuple[Dict[str, dict], dict]:
    """One pass over the GnssLogger text file, bucketing rows by record type.

    Returns ({record_type: {column: array}}, header_meta). Only the requested
    record types are materialised, because a `Raw`-only read of a 150 MB log
    should not pay for 800 000 accelerometer rows.
    """
    want = set(streams)
    headers: Dict[str, List[str]] = {}
    rows: Dict[str, List[List[str]]] = {k: [] for k in want}
    version = ""
    with open(path, errors="replace") as f:
        for line in f:
            if line[0] == "#":
                s = line[1:].strip()
                if s.startswith("Version:"):
                    version = s
                for pref in _STREAM_PREFIXES:
                    if s.startswith(pref + ","):
                        headers[pref] = s.split(",")
                continue
            i = line.find(",")
            if i < 0:
                continue
            kind = line[:i]
            if kind in want:
                rows[kind].append(line.rstrip("\n").split(","))
    out: Dict[str, dict] = {}
    for kind, rr in rows.items():
        hdr = headers.get(kind)
        if hdr is None or not rr:
            out[kind] = {}
            continue
        cols: Dict[str, np.ndarray] = {}
        ncol = len(hdr)
        for j, name in enumerate(hdr):
            if j == 0:
                continue
            vals = [r[j] if j < len(r) else "" for r in rr]
            try:
                cols[name] = np.array(vals, dtype=np.int64)
                continue
            except (ValueError, OverflowError):
                pass
            try:
                cols[name] = np.array([float(v) if v not in ("", "null") else np.nan
                                       for v in vals], dtype=float)
            except ValueError:
                # e.g. `CodeType` ('C', 'Q', ...). Kept as text rather than dropped.
                cols[name] = np.array(vals, dtype=str)
        cols["__n__"] = np.array(len(rr))
        out[kind] = cols
        del ncol
    return out, {"version": version, "path": str(path)}


def _carrier_band(freq_hz: np.ndarray) -> np.ndarray:
    """Carrier frequency -> band name, matching `SIGNAL_BAND`'s vocabulary.
    GLONASS G1 is FDMA (1598-1606 MHz), so it is a RANGE, not a value."""
    f = np.asarray(freq_hz, float)
    b = np.full(f.shape, "OTHER", dtype=object)
    b[np.abs(f - 1575.42e6) < 2e6] = "L1"
    b[np.abs(f - 1176.45e6) < 2e6] = "L5"
    b[np.abs(f - 1561.098e6) < 2e6] = "B1"
    b[np.abs(f - 1207.14e6) < 2e6] = "E5B"
    b[np.abs(f - 1227.60e6) < 2e6] = "L2"
    b[(f > 1592e6) & (f < 1612e6)] = "G1"
    b[(f > 1240e6) & (f < 1256e6)] = "G2"
    return b


def load_gsdc_imu(root_dir: Optional[Union[str, Path]], tr: TraceRef,
                  parsed: Optional[Dict[str, dict]] = None) -> Optional[IMUSample]:
    """The phone's own inertial stream, or None when the trace has none.

    Accelerometer and gyroscope are returned CALIBRATED (`Uncal* - Bias*`), which
    is the reading the platform itself would use; the raw uncalibrated arrays and
    the bias arrays both survive in `meta` so nothing is destroyed. Gyro and
    magnetometer are resampled onto the ACCELEROMETER's timestamps by linear
    interpolation, matching `loaders/uliss.py`.

    `t` starts at 0 at the FIRST ACCELEROMETER SAMPLE, and `meta["t0_gps_s"]` says
    what that zero is on the shared GPS clock -- the two streams of one recording
    do not start together and a time offset without its zero is unreadable.

    THE FRAME IS ANDROID'S DEVICE FRAME (x right, y up the screen, z out of the
    screen), NOT the book's FRD body frame, and the dashboard mounting is not
    published. `meta["static_gravity_axis_ms2"]` reports the measured mean
    specific force over the quietest 10 s so a caller can see where gravity sits,
    but no rotation is applied and none should be assumed.
    """
    root = gsdc_root(root_dir)
    p = trace_dir(root, tr) / f"{tr.phone}_GnssLog.txt"
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    if parsed is None:
        parsed, _ = _parse_gnsslog(p, ("Raw", "UncalAccel", "UncalGyro", "UncalMag"))
    acc = parsed.get("UncalAccel") or {}
    gyr = parsed.get("UncalGyro") or {}
    if not acc or not gyr:
        return None

    # UTC -> GPS seconds, with the offset MEASURED from this log's own Raw rows
    # rather than hardcoded, so the leap-second count comes from the data.
    raw = parsed.get("Raw") or {}
    if raw:
        trx_ms = (raw["TimeNanos"] - raw["FullBiasNanos"] - raw["BiasNanos"]) / 1e6
        off_ms = float(np.median(trx_ms - raw["utcTimeMillis"]))
    else:
        off_ms = -float(GPS_UTC_EPOCH_OFFSET_MS)
    # GPS time runs AHEAD of UTC by the leap-second count, so with
    # off_ms = gps_ms - utc_ms = -(GPS_UTC_EPOCH_OFFSET_MS - leap_ms) the count is
    # the epoch offset PLUS off_ms. Written out because the first version had the
    # sign inverted and reported -18 s, which is a number no recording can have.
    leap_s = (GPS_UTC_EPOCH_OFFSET_MS + off_ms) / 1000.0

    t_utc = np.asarray(acc["utcTimeMillis"], float)
    t_gps = (t_utc + off_ms) / 1000.0
    t0 = float(t_gps[0])
    t = t_gps - t0
    a_uncal = np.stack([acc["UncalAccelXMps2"], acc["UncalAccelYMps2"],
                        acc["UncalAccelZMps2"]], axis=1)

    def _bias(cols: dict, names) -> Optional[np.ndarray]:
        """The bias/drift triple, or None when the log does not carry one.

        FOUND BY LOADING, not from documentation: the May-2020 traces
        (2020-05-21-US-MTV-2) log `UncalAccel` with THREE columns and no bias at
        all, while the September traces log six -- under the SAME GnssLogger
        version string, `v2.0.4.2`. The header is the only authority; the version
        is not. A loader that indexed the bias columns positionally would read a
        KeyError on one half of the corpus and, worse, a loader that assumed zero
        without saying so would report the September traces as calibrated and the
        May ones as calibrated too."""
        if not all(k in cols for k in names):
            return None
        return np.stack([cols[k] for k in names], axis=1)

    a_bias = _bias(acc, ("BiasXMps2", "BiasYMps2", "BiasZMps2"))
    accel = a_uncal if a_bias is None else a_uncal - a_bias

    def _resample(src_t_utc, cols):
        st = (np.asarray(src_t_utc, float) + off_ms) / 1000.0 - t0
        vals = np.stack(cols, axis=1)
        out = np.empty((t.shape[0], vals.shape[1]))
        for k in range(vals.shape[1]):
            out[:, k] = np.interp(t, st, vals[:, k])
        return out

    g_uncal = _resample(gyr["utcTimeMillis"], [gyr["UncalGyroXRadPerSec"],
                                               gyr["UncalGyroYRadPerSec"],
                                               gyr["UncalGyroZRadPerSec"]])
    has_drift = all(k in gyr for k in ("DriftXRadPerSec", "DriftYRadPerSec",
                                       "DriftZRadPerSec"))
    g_drift = (_resample(gyr["utcTimeMillis"], [gyr["DriftXRadPerSec"],
                                                gyr["DriftYRadPerSec"],
                                                gyr["DriftZRadPerSec"]])
               if has_drift else None)
    gyro = g_uncal if g_drift is None else g_uncal - g_drift

    mag = None
    mag_bias = None
    mg = parsed.get("UncalMag") or {}
    if mg:
        m_uncal = _resample(mg["utcTimeMillis"], [mg["UncalMagXMicroT"],
                                                  mg["UncalMagYMicroT"],
                                                  mg["UncalMagZMicroT"]])
        if all(k in mg for k in ("BiasXMicroT", "BiasYMicroT", "BiasZMicroT")):
            mag_bias = _resample(mg["utcTimeMillis"], [mg["BiasXMicroT"], mg["BiasYMicroT"],
                                                       mg["BiasZMicroT"]])
            mag = m_uncal - mag_bias
        else:
            mag = m_uncal

    dt = np.diff(t)
    fs = float(1.0 / np.median(dt)) if dt.size else 0.0
    # quietest 10 s window, by gyro magnitude -- a diagnostic, never a correction
    w = max(1, int(round(fs * 10.0)))
    gnorm = np.linalg.norm(gyro, axis=1)
    if gnorm.size > w:
        csum = np.concatenate([[0.0], np.cumsum(gnorm)])
        means = (csum[w:] - csum[:-w]) / w
        i0 = int(np.argmin(means))
        g_axis = accel[i0:i0 + w].mean(axis=0)
    else:
        g_axis = accel.mean(axis=0)

    return IMUSample(
        t=t, accel=accel, gyro=gyro, mag=mag, fs_hz=fs,
        meta={
            "source": f"GSDC-2021 {tr.key} GnssLog UncalAccel/UncalGyro/UncalMag",
            "license": LICENSE, "cite_keys": list(CITE_KEYS),
            "frame": "ANDROID DEVICE FRAME (x right, y up the screen, z out of the "
                     "screen). NOT the book's FRD body frame. The dashboard mounting "
                     "is not published, so no fixed rotation to the vehicle exists; "
                     "estimate the alignment from the data before any navigation use.",
            "calibration": ("accel and gyro are Uncal minus the log's own Bias/Drift "
                            "columns and mag is UncalMag minus BiasMicroT, WHEN THOSE "
                            "COLUMNS EXIST. They do not exist in every trace: see "
                            "`bias_columns_present`, which is False for the May-2020 "
                            "traces, whose streams are therefore UNCALIBRATED."),
            "bias_columns_present": {"accel": a_bias is not None,
                                     "gyro": g_drift is not None,
                                     "mag": bool(mg) and mag_bias is not None},
            "t0_gps_s": t0,
            "t_zero_is": "the first UncalAccel sample of this trace, expressed in GPS "
                         "seconds by t0_gps_s. GNSS epochs are on the same clock.",
            "utc_to_gps_offset_ms": off_ms,
            "leap_seconds_implied_s": leap_s,
            "gyro_mag_resampled_onto": "the accelerometer's own timestamps (linear)",
            "static_gravity_axis_ms2": g_axis.tolist(),
            "accel_bias_reported": a_bias,
            "gyro_drift_reported": g_drift,
            "mag_bias_reported": mag_bias,
            "n_accel": int(a_uncal.shape[0]),
            "n_gyro": int(np.asarray(gyr["utcTimeMillis"]).shape[0]),
            "n_mag": int(np.asarray(mg["utcTimeMillis"]).shape[0]) if mg else 0,
        },
    )


# --------------------------------------------------------------------------
# the per-epoch satellite table
# --------------------------------------------------------------------------
def load_gsdc_derived(root_dir: Optional[Union[str, Path]], tr: TraceRef,
                      *, epoch_time: str = "implied",
                      join_gnsslog: bool = True,
                      receiver_ref: str = "baseline") -> dict:
    """The per-epoch satellite table: one flat record per satellite signal, with an
    epoch index beside it (a ragged per-epoch list is the shape that makes a
    consumer re-derive the segmentation, so the segmentation ships as data).

    `epoch_time`
        `"implied"`  (default) epoch time = median over the epoch's satellites of
                     `receivedSvTimeInGpsNanos*1e-9 + rawPrM/c`, i.e. the reception
                     time the measurements themselves define, exact to the receiver
                     clock bias (a few ms). This is the one that agrees with truth.
        `"label"`    `millisSinceGpsEpoch/1000`, the value printed in the file. It
                     is ONE SECOND LATE and is kept only so an experiment can
                     MEASURE what believing it costs (24.68 m vs 4.00 m p50 on a
                     WLS fix; see the module docstring).

    `receiver_ref` selects the coarse position the Sagnac rotation and the
    elevation/azimuth geometry are referenced to: `"baseline"` (the competition's
    own WLS solution -- truth-free), or `"truth"` (diagnostics only; it borrows the
    reference an experiment is trying to score against).

    Returned arrays are flat over (epoch, satellite) with `epoch_index` mapping
    each row to `t_gps_s`.
    """
    if epoch_time not in ("implied", "label"):
        raise ValueError(f"epoch_time must be 'implied' or 'label', got {epoch_time!r}")
    if receiver_ref not in ("baseline", "truth"):
        raise ValueError(f"receiver_ref must be 'baseline' or 'truth', got {receiver_ref!r}")
    root = gsdc_root(root_dir)
    p = trace_dir(root, tr) / f"{tr.phone}_derived.csv"
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    c = _read_csv_columns(p)

    label_ms = np.asarray(c["millisSinceGpsEpoch"], np.int64)
    recv_ns = np.asarray(c["receivedSvTimeInGpsNanos"], np.int64)
    raw_pr = np.asarray(c["rawPrM"], float)
    implied_s = recv_ns * 1e-9 + raw_pr / C_LIGHT

    # epoch grouping is on the FILE'S OWN LABEL (which is a faithful grouping key
    # even though it is a wrong timestamp); only the epoch's TIME VALUE changes.
    uniq, epoch_index = np.unique(label_ms, return_inverse=True)
    n_ep = uniq.shape[0]
    t_implied = np.empty(n_ep)
    for k in range(n_ep):
        t_implied[k] = np.median(implied_s[epoch_index == k])
    t_label = uniq / 1000.0
    t_gps = t_implied if epoch_time == "implied" else t_label

    corrected = (raw_pr + np.asarray(c["satClkBiasM"], float)
                 - np.asarray(c["isrbM"], float)
                 - np.asarray(c["ionoDelayM"], float)
                 - np.asarray(c["tropoDelayM"], float))
    sat_pos = np.stack([c["xSatPosM"], c["ySatPosM"], c["zSatPosM"]], axis=1).astype(float)
    sat_vel = np.stack([c["xSatVelMps"], c["ySatVelMps"], c["zSatVelMps"]], axis=1).astype(float)
    con = np.asarray(c["constellationType"], np.int64)
    svid = np.asarray(c["svid"], np.int64)
    signal = np.asarray(c["signalType"]).astype(str)

    # --- reference position per epoch (truth-free by default)
    ref = load_gsdc_baseline(root, tr) if receiver_ref == "baseline" else None
    if ref is None:
        ref = load_gsdc_truth(root, tr)
        used_ref = "truth" if receiver_ref == "truth" else "truth (baseline absent)"
    else:
        used_ref = "baseline"
    ref_ecef = np.stack([np.interp(t_gps, ref["t_gps_s"], ref["ecef_m"][:, i])
                         for i in range(3)], axis=1)
    ref_lat = np.interp(t_gps, ref["t_gps_s"], ref["lat_deg"])
    ref_lon = np.interp(t_gps, ref["t_gps_s"], ref["lon_deg"])

    sat_pos_rx = np.empty_like(sat_pos)
    elev = np.empty(sat_pos.shape[0])
    azim = np.empty(sat_pos.shape[0])
    for k in range(n_ep):
        m = epoch_index == k
        rot = sagnac_rotate(sat_pos[m], ref_ecef[k])
        sat_pos_rx[m] = rot
        e, a = elevation_azimuth_deg(rot, ref_ecef[k], ref_lat[k], ref_lon[k])
        elev[m] = e
        azim[m] = a

    out = {
        "t_gps_s": t_gps,
        "t_gps_s_implied": t_implied,
        "t_gps_s_label": t_label,
        "epoch_index": epoch_index,
        "n_epochs": n_ep,
        "constellation": con,
        "constellation_name": np.array([CONSTELLATION_NAMES.get(int(x), "?") for x in con]),
        "svid": svid,
        "signal_type": signal,
        "sat_pos_ecef_tx_m": sat_pos,
        "sat_pos_ecef_rx_m": sat_pos_rx,
        "sat_vel_ecef_ms": sat_vel,
        "raw_pr_m": raw_pr,
        "corrected_pr_m": corrected,
        "pr_unc_m": np.asarray(c["rawPrUncM"], float),
        "sat_clk_bias_m": np.asarray(c["satClkBiasM"], float),
        "sat_clk_drift_ms": np.asarray(c["satClkDriftMps"], float),
        "isrb_m": np.asarray(c["isrbM"], float),
        "iono_delay_m": np.asarray(c["ionoDelayM"], float),
        "tropo_delay_m": np.asarray(c["tropoDelayM"], float),
        "elev_deg": elev,
        "azim_deg": azim,
        "ref_ecef_m": ref_ecef,
        "meta": {
            "source": f"GSDC-2021 {tr.key} {tr.phone}_derived.csv",
            "license": LICENSE, "cite_keys": list(CITE_KEYS),
            "epoch_time": epoch_time,
            "epoch_time_note": (
                "`label` (millisSinceGpsEpoch) is ONE SECOND LATE; the measured "
                "median offset of the implied reception time from the label is "
                f"{1000.0 * float(np.median(t_implied - t_label)):.1f} ms on this trace. "
                "ground_truth.csv and baseline_locations_train.csv are on the IMPLIED "
                "grid, not the label grid."),
            "receiver_reference": used_ref,
            "correction": "corrected_pr_m = rawPrM + satClkBiasM - isrbM - ionoDelayM "
                          "- tropoDelayM; the RECEIVER clock bias is deliberately left "
                          "in, because that is the state a tightly-coupled filter "
                          "estimates.",
            "sagnac": "sat_pos_ecef_rx_m is sat_pos_ecef_tx_m rotated into the ECEF "
                      "frame at reception; elevation/azimuth are computed from it.",
            "elev_azim_source": "computed geometry (not the receiver's reported values; "
                                "those are joined in as *_reported when a Status stream "
                                "exists, which the Mi8 traces do not have).",
        },
    }

    if join_gnsslog:
        out.update(_join_gnsslog(root, tr, out))
    return out


def _join_gnsslog(root: Path, tr: TraceRef, der: dict) -> dict:
    """Attach the observables `derived.csv` does not carry -- Doppler (as a range
    rate), C/N0, carrier phase, the tracking-state bitmap, AGC, the multipath
    indicator -- plus the receiver's own reported azimuth/elevation.

    Join key: (epoch second on the raw log's own GPS clock, constellation, svid,
    carrier band). Measured match rate on 2020-09-04-US-SF-1/Pixel4: 99.99 % for
    `Raw` and 94.4 % for `Status`, once QZSS's two numbering conventions are
    reconciled (`derived` svid 2 is the raw log's svid 194; before that fix 3.78 %
    of rows missed, ALL of them QZSS).
    """
    p = trace_dir(root, tr) / f"{tr.phone}_GnssLog.txt"
    if not p.exists():
        return {}
    parsed, _ = _parse_gnsslog(p, ("Raw", "Status"))
    raw = parsed.get("Raw") or {}
    n = der["raw_pr_m"].shape[0]
    nan = np.full(n, np.nan)
    add = {"range_rate_ms": nan.copy(), "range_rate_unc_ms": nan.copy(),
           "cn0_dbhz": nan.copy(), "adr_m": nan.copy(), "adr_unc_m": nan.copy(),
           "adr_state": np.full(n, -1, np.int64), "track_state": np.full(n, -1, np.int64),
           "multipath_indicator": np.full(n, -1, np.int64), "agc_db": nan.copy(),
           "elev_deg_reported": nan.copy(), "azim_deg_reported": nan.copy()}
    if not raw:
        return add

    trx_s = (raw["TimeNanos"] - raw["FullBiasNanos"] - raw["BiasNanos"]
             + raw["TimeOffsetNanos"]) / 1e9
    r_ep = np.round(trx_s).astype(np.int64)
    r_band = _carrier_band(raw["CarrierFrequencyHz"])
    r_sv = np.asarray(raw["Svid"], np.int64)
    r_con = np.asarray(raw["ConstellationType"], np.int64)
    index = {}
    for i in range(r_sv.shape[0]):
        index.setdefault((int(r_ep[i]), int(r_con[i]), int(r_sv[i]), r_band[i]), i)

    # Status: the receiver's own azimuth/elevation. Absent on every Mi8 trace.
    st = parsed.get("Status") or {}
    st_index = {}
    if st:
        # `Status` is stamped in UTC while `Raw` carries the receiver's GPS clock, so
        # the two differ by the LEAP SECONDS. Measure that offset from this log's own
        # Raw rows rather than hardcoding 18 s: a hardcoded leap count silently breaks
        # on any recording from a different epoch, and the failure mode is a join that
        # matches NOTHING while looking like an absent stream.
        off_ms = float(np.median(trx_s * 1000.0 - raw["utcTimeMillis"]))
        s_ep = np.round((np.asarray(st["UnixTimeMillis"], float)
                         + off_ms) / 1000.0).astype(np.int64)
        s_band = _carrier_band(st["CarrierFrequencyHz"])
        s_sv = np.asarray(st["Svid"], np.int64)
        s_con = np.asarray(st["ConstellationType"], np.int64)
        for i in range(s_sv.shape[0]):
            st_index.setdefault((int(s_ep[i]), int(s_con[i]), int(s_sv[i]), s_band[i]), i)

    ep_s = der["t_gps_s_implied"][der["epoch_index"]]
    ep_round = np.round(ep_s).astype(np.int64)
    hits = 0
    st_hits = 0
    for j in range(n):
        con = int(der["constellation"][j])
        sv = int(der["svid"][j])
        if con == 4:                                   # QZSS renumbering
            sv += QZSS_SVID_OFFSET
        band = SIGNAL_BAND.get(str(der["signal_type"][j]), "OTHER")
        key = (int(ep_round[j]), con, sv, band)
        i = index.get(key)
        if i is not None:
            hits += 1
            add["range_rate_ms"][j] = raw["PseudorangeRateMetersPerSecond"][i]
            add["range_rate_unc_ms"][j] = raw["PseudorangeRateUncertaintyMetersPerSecond"][i]
            add["cn0_dbhz"][j] = raw["Cn0DbHz"][i]
            add["adr_m"][j] = raw["AccumulatedDeltaRangeMeters"][i]
            add["adr_unc_m"][j] = raw["AccumulatedDeltaRangeUncertaintyMeters"][i]
            add["adr_state"][j] = int(raw["AccumulatedDeltaRangeState"][i])
            add["track_state"][j] = int(raw["State"][i])
            add["multipath_indicator"][j] = int(raw["MultipathIndicator"][i])
            if "AgcDb" in raw:
                add["agc_db"][j] = raw["AgcDb"][i]
        k = st_index.get(key)
        if k is not None:
            st_hits += 1
            add["elev_deg_reported"][j] = st["ElevationDegrees"][k]
            add["azim_deg_reported"][j] = st["AzimuthDegrees"][k]
    add["gnsslog_join_rate"] = np.array(hits / max(n, 1))
    add["status_join_rate"] = np.array(st_hits / max(n, 1))
    return add


# --------------------------------------------------------------------------
# composite
# --------------------------------------------------------------------------
def load_gsdc_trace(root_dir: Optional[Union[str, Path]] = None,
                    collection: str = "2020-09-04-US-SF-1",
                    phone: str = "Pixel4",
                    *, epoch_time: str = "implied",
                    with_imu: bool = True,
                    with_span_nmea: bool = False,
                    receiver_ref: str = "baseline") -> dict:
    """Load one trace: truth, baseline, per-epoch satellite table, and IMU.

    Returns a dict with `truth`, `truth_10hz` (optional), `baseline`, `derived`,
    `imu` (may be None -- two traces in `SUBSET` carry no inertial stream at all)
    and `meta`.
    """
    tr = TraceRef(collection, phone)
    root = gsdc_root(root_dir)
    truth = load_gsdc_truth(root, tr)
    der = load_gsdc_derived(root, tr, epoch_time=epoch_time, receiver_ref=receiver_ref)
    imu = None
    if with_imu:
        p = trace_dir(root, tr) / f"{tr.phone}_GnssLog.txt"
        if p.exists():
            imu = load_gsdc_imu(root, tr)
    return {
        "truth": truth,
        "truth_10hz": load_gsdc_span_nmea(root, tr) if with_span_nmea else None,
        "baseline": load_gsdc_baseline(root, tr),
        "derived": der,
        "imu": imu,
        "meta": {"collection": collection, "phone": phone, "key": tr.key,
                 "license": LICENSE, "license_source": LICENSE_SOURCE,
                 "attribution": ATTRIBUTION, "cite_keys": list(CITE_KEYS),
                 "truth_kind": TRUTH_KIND,
                 "host_environment_statement": HOST_ENVIRONMENT_STATEMENT,
                 "root_dir": str(root),
                 "has_imu": imu is not None},
    }


def gsdc_raw_epochs(trace: dict, *, sigma_from: str = "reported",
                    elev_floor_deg: float = 5.0,
                    sigma_floor_m: float = 1.0,
                    sigma_scale: float = 1.0,
                    anchor: str = "first_truth_fix"):
    """Turn a loaded trace into the `sim.tight.RawEpoch` list the Ch9 tightly
    coupled EKF consumes -- WITHOUT changing that filter.

    The filter wants satellite positions and velocities already in the tracker's
    local NED frame and a pseudorange that still carries the receiver clock bias,
    which is exactly what `load_gsdc_derived` produces. The NED frame is anchored
    at the first truth fix (`anchor`), matching every other real-data path in the
    book.

    `sigma_from`
        `"reported"`  the receiver's own `rawPrUncM`, floored at `sigma_floor_m`.
                      MEASURED, and the answer depends on which residual you ask
                      about (`gsdc_inventory` publishes both). On
                      2020-09-04-US-SF-1/Pixel4 the reported code sigma is 3.60 m.
                      Against the residual about a per-constellation epoch clock,
                      11.35 m, the receiver looks optimistic by 3.2x -- but half
                      that residual is a CONSTANT PER-SIGNAL OFFSET (48 signals,
                      median |offset| 9.72 m, largest 29.45 m, steady across the
                      whole record), which is not the epoch-to-epoch noise the
                      receiver's sigma is a statement about. Remove those constants
                      and the residual is 4.84 m, so the like-for-like optimism is
                      1.35x. Meanwhile the reported Doppler sigma of 0.118 m/s is
                      CONSERVATIVE against a 0.036 m/s residual (0.31x). Code and
                      Doppler are not equally trustworthy on a phone and the
                      receiver does not say so.
        `"elevation"` an elevation-weighted sigma, `sigma_floor / sin(elev)`,
                      the shape `sec:tc-integrity` argues for.
        `"constant"`  one number for every satellite -- the naive choice, kept so
                      an experiment can MEASURE what weighting buys.

    An epoch with no usable satellites is KEPT as an empty `RawEpoch`: an outage
    is an epoch with an empty list, not a missing epoch.
    """
    from ..tight import RawEpoch, SatObs           # local import: no cycle at package load

    if sigma_from not in ("reported", "elevation", "constant"):
        raise ValueError("sigma_from must be 'reported', 'elevation' or 'constant', "
                         f"got {sigma_from!r}")
    if anchor != "first_truth_fix":
        raise ValueError(f"anchor must be 'first_truth_fix', got {anchor!r}")
    der = trace["derived"]
    truth = trace["truth"]
    lat0, lon0, h0 = (float(truth["lat_deg"][0]), float(truth["lon_deg"][0]),
                      float(truth["height_ellipsoid_m"][0]))
    origin = llh_to_ecef(lat0, lon0, h0)
    rot = ned_rotation(lat0, lon0)

    sat_ned = (der["sat_pos_ecef_rx_m"] - origin) @ rot.T
    vel_ned = der["sat_vel_ecef_ms"] @ rot.T
    elev = der["elev_deg"]
    unc = np.maximum(der["pr_unc_m"], sigma_floor_m)
    if sigma_from == "reported":
        sig = unc
    elif sigma_from == "elevation":
        sig = sigma_floor_m / np.sin(np.radians(np.clip(elev, elev_floor_deg, 90.0)))
    else:
        sig = np.full(unc.shape, float(np.median(unc)))
    # Zero-effect by default (1.0 leaves every epoch bit-identical). It exists
    # because the receiver's own code sigma is MEASURED to be optimistic by ~3.5x
    # and a chi-square gate sized on it rejects almost every measurement: on
    # 2020-09-04-US-SF-1/Pixel4 the shipped Ch9 filter rejects 0.968 of the
    # pseudoranges at scale 1.0, 0.699 at 3.5 and 0.383 at 10, with median
    # horizontal error 232 / 81 / 8.7 m. Choosing the scale is a chapter's
    # experiment; offering the knob is the loader's job.
    sig = sig * float(sigma_scale)
    rr = der.get("range_rate_ms")
    rr_sig = der.get("range_rate_unc_ms")
    cn0 = der.get("cn0_dbhz", np.full(elev.shape, np.nan))

    keep = elev >= elev_floor_deg
    ei = der["epoch_index"]
    t = der["t_gps_s"]
    epochs = []
    for k in range(int(der["n_epochs"])):
        m = (ei == k) & keep
        sats = []
        for j in np.flatnonzero(m):
            sats.append(SatObs(
                sat_id=int(der["constellation"][j]) * 1000 + int(der["svid"][j]),
                pos_ned=sat_ned[j],
                pseudorange_m=float(der["corrected_pr_m"][j]),
                pr_std_m=float(sig[j]),
                vel_ned=vel_ned[j],
                range_rate_ms=(None if rr is None or not np.isfinite(rr[j])
                               else float(rr[j])),
                rr_std_ms=(None if rr_sig is None or not np.isfinite(rr_sig[j])
                           else float(rr_sig[j])),
                cn0_dbhz=float(cn0[j]) if np.isfinite(cn0[j]) else float("nan"),
                elev_deg=float(elev[j])))
        epochs.append(RawEpoch(t=float(t[k] - t[0]), sats=sats))
    meta = {
        "frame": f"local NED anchored at the first truth fix "
                 f"(lat {lat0:.7f}, lon {lon0:.7f}, h {h0:.2f} m ellipsoidal)",
        "t_zero_is": "the FIRST GNSS EPOCH of this trace; add t_gps_s[0] to recover "
                     "GPS seconds. The IMU's own zero is its first accelerometer "
                     "sample and is NOT the same instant.",
        "t0_gps_s": float(t[0]),
        "sigma_from": sigma_from,
        "sigma_scale": float(sigma_scale),
        "elev_floor_deg": elev_floor_deg,
        "range_rate_sign": "SatObs.range_rate_ms is the RANGE rate (positive when the "
                           "range grows) and Android's PseudorangeRateMetersPerSecond "
                           "ALREADY uses that convention, so NO negation is applied. "
                           "Verified against an independent quantity rather than assumed: "
                           "against the range rate predicted from the truth velocity and "
                           "the published satellite velocities, the logged sign correlates "
                           "+0.9998 and the flipped sign -0.9998. The first draft of this "
                           "loader negated it; the check is what caught that.",
        "sat_id": "constellationType*1000 + svid, so two constellations cannot collide "
                  "on one id.",
        "n_dropped_below_elev_floor": int(np.sum(~keep)),
        "license": LICENSE, "cite_keys": list(CITE_KEYS),
    }
    return epochs, meta


def estimate_device_to_frd(imu: IMUSample, ref_t_s, ref_vel_ned_ms,
                           *, smooth_s: float = 5.0) -> dict:
    """Estimate the constant rotation from Android's DEVICE frame to the vehicle's
    FRD body frame, from the data and WITHOUT truth.

    GSDC does not publish how the phones sat in the dashboard cradle, so a caller
    that wants the book's FRD convention has to estimate the mounting. Doing it
    once, here, keeps every consumer on one answer.

    Method, two axes and a cross product:
      * DOWN is the direction gravity pulls: over a whole drive the mean specific
        force is -g to within the mean acceleration, which is ~0 for a trip that
        starts and ends at rest, so `down = -mean(accel)/|mean(accel)|`.
      * FORWARD is fitted against the reference's own LONGITUDINAL ACCELERATION.
        The horizontal (perpendicular-to-down) specific force is low-passed and
        projected onto d|v|/dt; the maximising direction is the sum of the
        horizontal specific force weighted by d|v|/dt.
      * RIGHT closes the frame, `down x forward`.

    `ref_t_s` / `ref_vel_ned_ms` must be on the IMU's clock (`imu.meta["t0_gps_s"]`).
    The intended source is the DOPPLER velocity solve -- `sim.tight.
    snapshot_velocity_solve` on the epochs `gsdc_raw_epochs` produces -- whose speed
    error against SPAN truth measures p50 0.028 m/s on 2020-09-04-US-SF-1/Pixel4.
    Differencing the competition's 1 Hz baseline POSITIONS is not an acceptable
    substitute: it is 3.7 m accurate at 1 Hz, so the differenced course rate is
    almost entirely noise and the fit collapses (the forward correlation falls from
    0.865 to 0.217).

    VALIDATED AGAINST A QUANTITY THE FIT NEVER SAW. After alignment the gyro's
    Down component correlates **+0.953** with the SPAN truth's own course rate on
    2020-09-04-US-SF-1/Pixel4, and the lateral specific force correlates +0.762
    with `speed * yaw rate`. Truth is used ONLY in that check, never in the fit.

    Returns `{"R_dev_to_frd", "down_dev", "forward_dev", "right_dev",
    "gravity_mean_ms2", "corr_forward"}`. A caller applies it as
    `accel_frd = imu.accel @ R.T`.

    CAVEATS, both real. The rotation is assumed CONSTANT, which a phone in a cradle
    only approximately is. And a trip with no sustained longitudinal acceleration
    leaves FORWARD unidentified -- `corr_forward` is published so a caller can see
    when that has happened rather than receive a confident wrong frame.
    """
    fs = float(imu.fs_hz) if imu.fs_hz else 1.0 / float(np.median(np.diff(imu.t)))
    w = max(1, int(round(fs * float(smooth_s))))
    kern = np.ones(w) / w

    def _smooth(x):
        return np.stack([np.convolve(x[:, i], kern, mode="same")
                         for i in range(x.shape[1])], axis=1)

    a = np.asarray(imu.accel, float)
    g_mean = a.mean(axis=0)
    down = -g_mean / np.linalg.norm(g_mean)
    a_s = _smooth(a)
    horiz = a_s - np.outer(a_s @ down, down)
    ref_t = np.asarray(ref_t_s, float)
    vel = np.asarray(ref_vel_ned_ms, float)
    speed = np.hypot(vel[:, 0], vel[:, 1])
    dvdt = np.gradient(speed, ref_t)
    dv = np.interp(imu.t, ref_t, dvdt)
    fwd = (horiz * dv[:, None]).sum(axis=0)
    fwd = fwd - down * (fwd @ down)
    n = np.linalg.norm(fwd)
    if n <= 0:
        raise ValueError("forward direction is unidentified: the reference velocity "
                         "carries no longitudinal acceleration at all")
    fwd = fwd / n
    right = np.cross(down, fwd)
    rot = np.stack([fwd, right, down])
    a_frd = a_s @ rot.T
    corr = float(np.corrcoef(a_frd[:, 0], dv)[0, 1])
    return {"R_dev_to_frd": rot, "down_dev": down, "forward_dev": fwd,
            "right_dev": right, "gravity_mean_ms2": float(np.linalg.norm(g_mean)),
            "corr_forward": corr,
            "note": "R_dev_to_frd @ v_device = v_frd; apply to an (N,3) array as "
                    "`arr @ R_dev_to_frd.T`. Assumed CONSTANT over the trace."}


def wls_fix(der: dict, epoch: int, x0: Optional[np.ndarray] = None,
            *, max_iter: int = 10, tol: float = 1e-3) -> Optional[dict]:
    """A single-epoch weighted least-squares position + per-constellation clock.

    Present for ONE reason: it is the check that proves the reconstruction. On
    2020-09-04-US-SF-1/Pixel4 it scores p50 3.93 m / p95 13.85 m horizontal
    against truth, against the competition's own baseline at 3.72 / 10.80 -- so
    the corrections, the Sagnac rotation and the epoch time are right. It is not
    a positioning engine and no chapter should treat it as one.

    Returns None when the epoch has fewer than 4 + (number of constellations)
    usable rows. One clock per constellation, because the inter-system bias is a
    real unknown and folding it into one clock is what makes a mixed-constellation
    fix worse than a GPS-only one.
    """
    m = der["epoch_index"] == epoch
    if not m.any():
        return None
    # A constellation contributing ONE satellite contributes one equation AND one
    # clock unknown, so it carries no position information at all. Dropping it is
    # correct on those grounds alone and costs nothing.
    #
    # ⚠ A RETRACTION, kept because the retracted claim is the useful part. I added
    # this filter believing it explained the Mi8's horizontal ANEES of 7816 on
    # 2020-09-04-US-SF-1 (55 of 200 epochs there carry a singleton constellation).
    # It does not: with the filter in place that ANEES is 7816.14, bit for bit.
    # The real cause is a handful of GROSSLY DIVERGED epochs -- the worst is 8378 m
    # out with a perfectly ordinary formal sigma of 2.08 m -- and ANEES is a MEAN, so
    # a few of those destroy it while the median NEES stays at 3.06 and the mean over
    # the lowest 99 % is 4.30. Report NEES by MEDIAN and count the gross outliers;
    # a bare ANEES on real GNSS is a statistic about its own worst epoch.
    con_all = der["constellation"][m]
    counts = {int(c): int(np.sum(con_all == c)) for c in np.unique(con_all)}
    keep = np.array([counts[int(c)] >= 2 for c in con_all])
    if not keep.any():
        return None
    idx = np.flatnonzero(m)[keep]
    pr = der["corrected_pr_m"][idx]
    sat = der["sat_pos_ecef_tx_m"][idx]
    con = der["constellation"][idx]
    unc = np.maximum(der["pr_unc_m"][idx], 0.5)
    ucon = np.unique(con)
    if pr.shape[0] < 4 + ucon.shape[0]:
        return None
    x = np.asarray(x0, float).copy() if x0 is not None else der["ref_ecef_m"][epoch].copy()
    b = np.zeros(ucon.shape[0])
    col = np.searchsorted(ucon, con)
    w = 1.0 / unc ** 2
    for _ in range(max_iter):
        rot = sagnac_rotate(sat, x)
        d = rot - x
        r = np.linalg.norm(d, axis=1)
        u = d / r[:, None]
        h = np.zeros((pr.shape[0], 3 + ucon.shape[0]))
        h[:, :3] = -u
        h[np.arange(pr.shape[0]), 3 + col] = 1.0
        res = pr - (r + b[col])
        hw = h * w[:, None]
        dx = np.linalg.lstsq(h.T @ hw, hw.T @ res, rcond=None)[0]
        x = x + dx[:3]
        b = b + dx[3:]
        if np.linalg.norm(dx[:3]) < tol:
            break
    # The solution covariance, so a fix can be consumed as a MEASUREMENT with an R
    # rather than as a point. `cov_ecef_m2` is the position block of (H^T W H)^-1 with
    # W = diag(1/sigma^2) from the receiver's own `rawPrUncM`, so it is the receiver's
    # own uncertainty propagated through the geometry -- which is exactly the thing a
    # consistency check (NEES) is meant to test rather than to assume.
    cov = np.linalg.pinv(h.T @ hw)
    return {"ecef_m": x, "clock_bias_m": b, "constellations": ucon,
            "n_sats": int(pr.shape[0]),
            "n_dropped_singleton_constellation": int(np.sum(~keep)),
            "cov_ecef_m2": cov[:3, :3],
            "cov_full": cov, "dop_trace_m": float(np.sqrt(np.trace(cov[:3, :3])))}
