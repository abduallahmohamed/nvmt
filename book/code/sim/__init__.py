"""book.code.sim -- the book's reproducibility backbone.

Trajectory + sensor emulation, ground-truth generation, real-data loaders,
Allan-variance/noise analysis, and non-naive metrics shared by every
chapter's runnable scripts (starting with Ch1's 01_noise_budget,
01_accel_calibration, 01_gyro_calibration, 01_mag_calibration).

Public API (stable; chapter scripts should only import from here):

    from sim import units, imu_model, mag_model, scenarios, allan, wmm, metrics, config, cache
    from sim.schema import IMUSample, MagSample, DatasetNotFoundError
    from sim.loaders import load_tumvi_imu_static, load_tumvi_imu_calib, load_uliss_track

Conventions (see units.py for exact formulas):
  - Internal arrays are SI: accel m/s^2, gyro rad/s, mag uT, t seconds,
    temperature Celsius. Convert to datasheet units only at print/plot time.
  - Every scenario/loader returns `IMUSample`/`MagSample` (schema.py) with a
    `truth` dict (injected ground truth, synthetic) or `meta` dict (source +
    license, real data) -- never a bare array.
  - Every stochastic generator takes an explicit integer `seed` and is
    reproducible bit-for-bit given the same seed + JAX/numpy versions.
  - No hardcoded magnetic-field or dataset numbers anywhere: WMM values
    come from `wmm.field_at()` at run time; noise-budget truth comes from
    `configs/*.yaml` via `config.py`.

License: this package (book/code/) is MIT, shipped with the book as an
open-source companion. Third-party deps used here: JAX (Apache-2.0),
SciPy/NumPy (BSD-3), PyYAML (MIT), pygeomag (MIT, optional, only imported
by wmm.py) -- all commercial-safe.
"""
from . import units, schema, imu_model, mag_model, rotations, scenarios, allan, wmm, metrics, cache, config, telemetry

__all__ = [
    "units", "schema", "imu_model", "mag_model", "rotations", "scenarios",
    "allan", "wmm", "metrics", "cache", "config", "telemetry",
]

__version__ = "0.1.0"
