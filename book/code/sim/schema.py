"""Common IMU sample schema — shared by the synthetic generator AND every
real-data loader (`book/code/sim/loaders/`), so a chapter script can swap a
synthetic log for a real one without touching downstream code.

All arrays are SI per `book/code/sim/units.py`: accel m/s^2, gyro rad/s,
mag microtesla, t seconds, temperature Celsius.
"""
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
import numpy as np


@dataclass
class IMUSample:
    t: np.ndarray                       # (N,) seconds, monotonic, starts at 0
    accel: np.ndarray                   # (N,3) m/s^2, body frame
    gyro: np.ndarray                    # (N,3) rad/s, body frame
    mag: Optional[np.ndarray] = None    # (N,3) uT, body frame, or None
    temperature_C: Optional[np.ndarray] = None   # (N,) or None
    fs_hz: float = 0.0                  # nominal sample rate
    static_mask: Optional[np.ndarray] = None     # (N,) bool, True during known-static dwells
    pose_id: Optional[np.ndarray] = None         # (N,) int, static-pose index (-1 if moving)
    truth: Dict[str, Any] = field(default_factory=dict)   # injected/known ground truth
    meta: Dict[str, Any] = field(default_factory=dict)    # source, license, notes

    def __post_init__(self):
        self.t = np.asarray(self.t, dtype=float)
        self.accel = np.asarray(self.accel, dtype=float)
        self.gyro = np.asarray(self.gyro, dtype=float)
        n = self.t.shape[0]
        assert self.accel.shape == (n, 3), f"accel shape {self.accel.shape} != ({n},3)"
        assert self.gyro.shape == (n, 3), f"gyro shape {self.gyro.shape} != ({n},3)"
        if self.mag is not None:
            self.mag = np.asarray(self.mag, dtype=float)
            assert self.mag.shape == (n, 3)
        if self.temperature_C is not None:
            self.temperature_C = np.asarray(self.temperature_C, dtype=float)
            assert self.temperature_C.shape == (n,)

    def __len__(self):
        return self.t.shape[0]

    def slice(self, i0: int, i1: int) -> "IMUSample":
        """Return a new IMUSample over samples [i0, i1)."""
        return IMUSample(
            t=self.t[i0:i1] - self.t[i0],
            accel=self.accel[i0:i1],
            gyro=self.gyro[i0:i1],
            mag=None if self.mag is None else self.mag[i0:i1],
            temperature_C=None if self.temperature_C is None else self.temperature_C[i0:i1],
            fs_hz=self.fs_hz,
            static_mask=None if self.static_mask is None else self.static_mask[i0:i1],
            pose_id=None if self.pose_id is None else self.pose_id[i0:i1],
            truth=dict(self.truth),
            meta=dict(self.meta),
        )


@dataclass
class MagSample:
    """Magnetometer-only sample (used by the rotation/ellipsoid-fit
    scenarios and the real-data mag channel, when present)."""
    t: np.ndarray                                # (N,) seconds
    mag: np.ndarray                              # (N,3) uT, body frame
    fs_hz: float = 0.0
    orientation_quat: Optional[np.ndarray] = None   # (N,4) scipy scalar-last, if known
    truth: Dict[str, Any] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.t = np.asarray(self.t, dtype=float)
        self.mag = np.asarray(self.mag, dtype=float)
        assert self.mag.shape == (self.t.shape[0], 3)

    def __len__(self):
        return self.t.shape[0]


class DatasetNotFoundError(FileNotFoundError):
    """Raised by loaders when the real data file is not present locally.

    Carries fetch instructions so a script fails with an actionable message
    instead of a bare traceback (and never fabricates data).
    """
    def __init__(self, path, instructions: str):
        super().__init__(f"Dataset file not found: {path}\n{instructions}")
        self.path = path
        self.instructions = instructions
