# nvmt -- Non-Visual Motion Tracking

Runnable companion code for **"The Field Guide to Non-Visual Motion Tracking:
From Sensors to Self-Improving Systems"** (Abduallah Mohamed and Christian Claudel). The source repository contains the chapter scripts, datasets and scoring tools. The Python distribution installs the tracker.

This directory (`book/code/`) is the code root: clone the book's repository
and `cd` here, or vendor this directory on its own -- it is a self-contained,
MIT-licensed Python package plus a set of standalone runnable chapter scripts.

## The library

`pip install nvmt` gives you `nvmt`: a tracker for your own IMU, GPS, compass, barometer and wheel speed,
from files or live. **[Read the library guide](https://abduallahmohamed.com/nvmt/library/).** See [chapter coverage and remaining tests](https://github.com/abduallahmohamed/nvmt/blob/v0.6.1/book/code/COVERAGE.md).

### New in 0.6.1

Version 0.6.1 adds input checks for GPS-only, wheel, steering and satellite recordings, per-pass sensor lists, GPS decision counts and tight-fusion diagnostics. Both smoothers and the raw satellite filter now apply corrections at measurement time. Install with `python -m pip install --upgrade nvmt==0.6.1`. See the [field review](https://github.com/abduallahmohamed/nvmt/blob/v0.6.1/book/code/FIELD-REVIEW.md) for external recordings and limitations.

### Changes introduced in 0.6.0

Align measurement and delivery clocks independently with `nvmt.ClockSync`. Delayed wheel and steering readings now respect the history window. The walking tracker accounts for turns after the last fix and can stop applying an old speed after sustained rest. Use `nvmt.PositionCalibration` to evaluate horizontal uncertainty against separate reference recordings. This optional step leaves filter gains and positions unchanged.

See the [0.6.1 results and examples](https://abduallahmohamed.com/nvmt/library/#tracker-review). The benchmark covers six walks, 64 car segments plus two higher-rate repeats, pressure on one walk and 39 BROAD orientation trials. Some routes became less accurate. Validate on your own hardware.

## What's here

- `nvmt/` -- the library, and `examples/` -- runnable examples with short real recordings

- `sim/` -- the shared, importable simulation/analysis engine: synthetic IMU
  and magnetometer error models with injected ground truth (`sim.scenarios`,
  `sim.imu_model`, `sim.mag_model`), Allan-variance analysis (`sim.allan`),
  the World Magnetic Model (`sim.wmm`), real-dataset loaders (`sim.loaders`),
  non-naive metrics (`sim.metrics`), and a data cache (`sim.cache`). Every
  chapter script builds on this package rather than reimplementing sensor
  models from scratch.
- `01_*.py` -- Chapter 1 (IMU eye-view) runnable scripts, one per worked
  example (noise budget / Allan variance, accelerometer calibration,
  gyroscope calibration, magnetometer calibration, walking-vs-driving PSD,
  aliasing demo). Filenames intentionally start with a chapter number and are
  meant to be **run directly** (`python3 book/code/01_noise_budget.py`), not
  imported -- see "Running the chapter scripts" below.
- `tests/` -- pytest smoke tests: import the package, run its self-test, and
  run every chapter script in a fast mode, asserting they produce
  deterministic output.
- `LICENSE` -- MIT (this code only; the book's text is copyrighted
  separately -- see the book's root `README`/colophon).

## Install

```bash
cd book/code
pip install -e .            # editable install: `import sim` works from anywhere
pip install -e ".[test]"     # + pytest, for running the test suite
```

Core dependencies: `numpy`, `scipy`, `jax` (autodiff Jacobians for the
Levenberg-Marquardt calibration fits), `pyyaml` (injected-truth configs),
`pygeomag` (MIT-licensed World Magnetic Model, bundles the official NOAA/NCEI
WMM2025-2030 coefficients -- public domain), `py7zr` (extracts the ULISS
dataset's nested 7z archives), `matplotlib` (used by the book's separate
`book/figures/` plotting layer, listed here so the same environment can run
both). PyTorch is an optional extra (`pip install -e ".[ml]"`), only pulled
in for later ML/AI chapters.

## Reproducibility conventions

- **Fixed seeds everywhere.** Every stochastic generator takes an explicit
  integer `seed`; recursive noise processes use JAX's `jax.random.PRNGKey` +
  `lax.scan`, so results are bit-for-bit reproducible given the same seed and
  JAX version.
- **Synthetic = injected truth, real = honest limitations.** Every synthetic
  scenario returns its ground truth (`IMUSample.truth` / `MagSample.truth`);
  every recovered-vs-injected comparison is reported with **P50/P90/mean/max**
  (`sim.metrics.summarize`), never a bare mean. Where a real dataset cannot
  support a claim (e.g. no real six-position calibration sequence exists in
  the datasets we found), the script says so explicitly instead of
  substituting a synthetic result unlabeled.
- **Cached data, not re-hosted raw data.** Multi-GB raw datasets (TUM VI's
  111-hour `imu-static` log, etc.) are never committed to this repository.
  Each script computes its real-data analysis ONCE against a local copy of
  the raw dataset and caches only the small DERIVED arrays (Allan curves,
  decimated previews, fit results) to `book/figures/data/<name>.npz` -- these
  small `.npz` files ARE committed, so a fresh clone reproduces every number
  and figure without downloading anything. Set `BOOK_REFRESH_DATA=1` to force
  a script to recompute from raw data (see "Fetching datasets" below for
  where to point it).
- **Figure provenance.** This code does not render figures (that is
  `book/figures/*.py`'s job, using the arrays cached here); every cached
  `.npz` this code writes carries enough metadata (source, license, seed,
  parameters) for a figure script to build a provenance sidecar per
  `book/STYLEGUIDE.md`.

## Running the chapter scripts

Each script is runnable standalone once `sim` is importable (either via
`pip install -e .`, or the scripts' own fallback that adds their own
directory to `sys.path` -- so `python3 book/code/01_noise_budget.py` works
even without installing anything):

```bash
python3 book/code/01_noise_budget.py          # Allan-variance noise budget (tab:noise-budget)
python3 book/code/01_accel_calibration.py     # six-position + full LM accelerometer calibration
python3 book/code/01_gyro_calibration.py      # rate-table + accel-aided gyro self-calibration
python3 book/code/01_mag_calibration.py       # ellipsoid fit + WMM cross-check
python3 book/code/01_psd_walk_drive.py        # walking vs. driving accelerometer PSD
python3 book/code/01_aliasing_demo.py         # 95 Hz tone @ 100 Hz -> 5 Hz aliasing ghost
```

Set `NVMT_FAST=1` to run any script in a short smoke-test mode (shorter
synthetic logs, fewer poses) -- used by the test suite, useful for a quick
sanity check on a slow machine. Every script writes its cached arrays to
`book/figures/data/` and prints a plain-text summary (including P50/P90
recovered-vs-injected error where applicable).

## Fetching datasets

None of the raw datasets are bundled here (license + size). The book's
worked examples anchor on two, both commercial-safe (checked against
KDP/IngramSpark's for-sale requirement):

- **TUM VI** (Schubert et al. 2018, IROS) -- `imu-static` (long stationary
  log, Allan-variance) and `imu-calib` (6-DOF excitation + mocap ground
  truth). **CC BY 4.0.** Fetch instructions + exact on-disk layout:
  `sim/loaders/tumvi.py` (`STATIC_INSTRUCTIONS`, `IMU_CALIB_INSTRUCTIONS`).
  Point `01_noise_budget.py` at a local copy via the `TUMVI_STATIC_NPY`
  environment variable to regenerate its real-data cache from scratch.
- **ULISS Pedestrian Inertial Navigation Dataset** (Fu 2023, DOI
  10.57745/ZCBIIB) -- handheld Xsens MTi-7 IMU + magnetometer + dual-frequency
  GNSS + foot-mounted reference trajectory. **Etalab Open License 2.0**
  (commercial-safe with attribution). Fetch instructions + on-disk layout:
  `sim/loaders/uliss.py` (`FETCH_INSTRUCTIONS`; needs `py7zr` for the nested
  archives). Point `01_psd_walk_drive.py` at a local extraction via the
  `ULISS_ROOT` environment variable to regenerate its real-data cache.

Both datasets' small derived-array caches under `book/figures/data/` are
already committed, so **you do not need to fetch anything to run the scripts
or the test suite** -- fetching is only needed to regenerate a cache from
scratch (e.g. after `BOOK_REFRESH_DATA=1`) or to extend the analysis (more
tracks, more sequences).

`sim.wmm` additionally bundles the official NOAA/NCEI WMM2025-2030
coefficients via the `pygeomag` package (MIT license, public-domain US
government coefficient data) -- no separate fetch needed for the World
Magnetic Model.

## Tests

```bash
pip install -e ".[test]"
pytest
```

The suite: imports `sim` and runs its internal reproducibility self-test
(`sim.selftest`), then runs every `01_*.py` chapter script with `NVMT_FAST=1`
and asserts each exits cleanly and (re-)produces its expected cached `.npz`
files deterministically (same seed -> same cached arrays on a second run).

## Package name

The importable package is `sim` (matching the rest of the book's internal
references, e.g. `book/chapters/01-imu-eye-view.tex`'s CODE-REQUEST comments);
the pip-installable **distribution** name is `nvmt` (Non-Visual Motion
Tracking, matching the book's title) so `pip install nvmt`
reads naturally, while `import sim` stays short inside every chapter script.

The wheel on PyPI installs one top-level name only, `nvmt`: `scripts/build-wheel.py`
builds it from a copy in which `sim`, `timing` and `prediction` become `nvmt._sim`,
`nvmt._timing` and `nvmt._prediction`. The chapter scripts need this folder, not the wheel.

## License

Code in this directory is MIT-licensed (see `LICENSE`) -- reuse it in
commercial products freely, with attribution appreciated. The book's prose is
copyrighted separately.
