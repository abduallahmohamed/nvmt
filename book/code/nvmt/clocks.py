"""Map sensor clocks to tracker seconds using matched physical events."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from .errors import ConfigError, DataError


@dataclass(frozen=True)
class ClockSync:
    """Fit offset with one shared event, offset and drift with two or more.

    Call the fit on a live timestamp or array. Both sets of anchors must
    refer to the same physical events, in seconds. Fit before tracking for
    causal results. A device restart requires a new fit.
    """
    sensor_origin: float
    reference_origin: float
    rate: float
    max_residual_s: float

    @classmethod
    def fit(cls, sensor_s, reference_s, tolerance_s=0.01):
        try:
            x, y = (np.asarray(a, float) for a in (sensor_s, reference_s))
            tol = float(tolerance_s)
        except (ValueError, TypeError, OverflowError) as exc:
            raise ConfigError("Clock anchors and tolerance must be numeric seconds.") from exc
        if (x.ndim != 1 or not x.size or y.shape != x.shape or not np.isfinite(tol) or tol < 0
                or any(not np.isfinite(a).all() or (np.diff(a) <= 0).any() for a in (x, y))):
            raise ConfigError("Supply equally many increasing finite sensor_s and reference_s anchors "
                              "and a nonnegative tolerance_s.")
        # Center the fit to retain precision for Unix timestamps.
        u, v = x - x[0], y - y[0]
        centered = u - u.mean()
        rate = float(centered @ (v - v.mean()) / (centered @ centered)) if len(u) > 1 else 1.0
        offset = float(np.mean(v - rate * u))
        residual = float(np.max(np.abs(rate * u + offset - v)))
        if not 0.5 < rate < 2.0 or not np.isfinite(residual) or residual > tol + 1e-9:
            raise ConfigError(f"Clock fit failed (rate {rate:g}, maximum residual {residual:g} s). "
                              "Check units, matched events and device restarts.")
        return cls(float(x[0]), float(y[0] + offset), rate, residual)

    def __call__(self, t):
        return self.reference_origin + (np.asarray(t, float) - self.sensor_origin) * self.rate


def clock_maps(columns):
    """A measurement and its delivery can be stamped by different clocks."""
    fits = {}
    for key, field in (("clock", "t"), ("arrival_clock", "arrival")):
        if key in columns:
            try:
                fits[field] = ClockSync.fit(**columns[key])
            except TypeError as exc:
                raise ConfigError(f"{key} needs sensor_s, reference_s and optional tolerance_s.") from exc
    return fits


def synchronize(stream, columns):
    """Dict inputs use seconds. Unspecified clocks already use tracker time."""
    fits = clock_maps(columns or {})
    if not fits:
        return stream
    out = dict(stream)
    for field, fit in fits.items():
        if out.get(field) is None:
            raise DataError(f"A clock mapping was supplied but the {field} timestamps are missing.")
        # Attach provenance to the array, so dict copies and row slices keep
        # it and a replacement timestamp column can be mapped independently.
        applied = (np.asarray(out[field]).dtype.metadata or {}).get("nvmt_clock")
        if applied is None:
            dtype = np.dtype(float, metadata={"nvmt_clock": fit})
            out[field] = np.asarray(fit(out[field])).view(dtype)
        elif fit != applied:
            raise ConfigError(f"The {field} timestamps already have a different clock correction.")
    return out
