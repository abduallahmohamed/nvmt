"""Optional, device-specific calibration of reported horizontal standard deviations."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .errors import ConfigError, DataError


@dataclass(frozen=True)
class PositionCalibration:
    """Compare a fixed setup against a reference on separate calibration runs.

    Use a representative receiver, environment and independent position
    reference. Validate on other runs before use. This corrects the reported
    horizontal spread only. It cannot detect a new common GPS bias, guarantee
    containment, or improve the estimate itself. The raw covariance is kept.
    """
    fresh: float
    outage: float
    max_age_s: float

    def __post_init__(self):
        if any(not isinstance(x, (int, float)) or not 0 < x < np.inf
               for x in (self.fresh, self.outage, self.max_age_s)) or self.max_age_s <= 1.5:
            raise ConfigError("Use positive finite scales and max_age_s above 1.5 seconds.")

    @classmethod
    def fit(cls, recordings, max_age_s=30.0):
        """Fit from (track, reference_ne_m) pairs on the track's grid and origin.

        Each recording has equal weight within each regime. Average the
        squared normalized error per horizontal axis, whose target is one.
        Allow two between-recording standard errors on this mean when
        shrinking the reported spread. This margin guards against an
        unusually quiet calibration set without assuming independent
        samples within a drive. It does not guarantee 95% coverage.
        Use only epochs with a resolved heading. Require three recordings
        per regime to avoid calibrating a whole setup from a single gap.
        """
        groups = [], []
        for track, ref in recordings:
            ref = np.asarray(ref, float)
            if ref.shape != (len(track.time), 2):
                raise DataError("Reference needs one North, East pair per output timestamp.")
            age, std = track.gps_age_s, track.position_std_m[:, :2]
            good = (track.located & (track.heading_std_deg <= 45) & np.isfinite(ref).all(1)
                    & (age >= 0) & (age <= max_age_s) & np.isfinite(std).all(1) & (std > 0).all(1))
            for group, mask in zip(groups, (age <= 1.5, age > 1.5)):
                k = good & mask
                if k.any():
                    error = track.position_ned[k, :2] - ref[k]
                    group.append(np.mean((error / std[k]) ** 2))
        if min(map(len, groups)) < 3:
            raise DataError("Need three recordings each with fresh fixes and outages at known heading.")

        def scale(group):
            mse = np.mean(group)
            if mse < 1.0:
                margin = 2 * np.std(group, ddof=1) / np.sqrt(len(group))
                mse = min(1.0, mse + margin)
            return float(np.sqrt(mse))

        return cls(*(scale(g) for g in groups), float(max_age_s))

    def position_std_m(self, result):
        """Return a copy of a State or Track's sigmas. Never shrink outside the fitted conditions."""
        if result.position_std_m is None:
            raise DataError("No position to calibrate.")
        std = np.array(result.position_std_m, float, copy=True)
        age = np.asarray(result.gps_age_s, float)
        known = np.asarray(result.heading_std_deg, float) <= 45
        scale = np.where(age <= 1.5, self.fresh, self.outage)
        # Retain the larger bound when extrapolating beyond the calibrated gap.
        scale = np.where(age > self.max_age_s, np.maximum(scale, 1.0), scale)
        std[..., :2] *= np.where(known & (age >= 0), scale, 1.0)[..., None]
        return std
