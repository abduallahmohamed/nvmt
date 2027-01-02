"""Describe YOUR sensors. Datasheet units go in here, and nowhere else.

Inside nvmt everything is SI in one body frame: Forward, Right, Down (FRD). The
classes below hold what the datasheet says and convert each sample exactly once.

Why the filter is looser than the datasheet
-------------------------------------------
A datasheet gives the noise of the chip lying still on a bench. In a hand or a car
the larger error is that a small tilt mistake turns part of gravity into a false
sideways push. The book fitted noise values that cover this on real recordings, one
set for a person and one for a car, and nvmt uses those as its floor. Your datasheet
numbers only take over when your sensor is WORSE than that floor (see `filter_noise`).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Optional, Sequence, Union

import numpy as np

from sim import units as U
from .errors import ConfigError
from .guard import number
from .platforms import PLATFORMS

Axes = Union[str, Sequence[Sequence[float]], np.ndarray]

# Each matrix turns a reading in the sensor's own axes into Forward-Right-Down.
_AXES = {
    "FRD": np.eye(3),
    "FLU": np.diag([1.0, -1.0, -1.0]),
    "RFU": np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, -1.0]]),
}
_AXES["PHONE"] = _AXES["RFU"]

_GYRO = {"rad/s": 1.0, "deg/s": float(U.dps_to_radps(1.0))}
_ACCEL = {"m/s^2": 1.0, "g": U.G0, "mg": float(U.mg_to_ms2(1.0))}
_MAG = {"uT": 1.0, "nT": 1e-3, "gauss": 100.0, "mG": 0.1, "relative": 1.0}
_BARO = ("hPa", "Pa", "m")


def axes_matrix(axes: Axes) -> np.ndarray:
    """The 3x3 rotation that takes sensor readings to Forward-Right-Down.

    Names list the directions in which the sensor's x, y and z axes point:
    "FRD", "FLU" (most robot boards, Xsens), "RFU", or "phone" (x right, y to the top
    edge, z out of the screen, as on Android and iOS). A custom 3x3 matrix must be a
    rotation: rows are the Forward, Right and Down directions in sensor axes."""
    if isinstance(axes, str):
        m = _AXES.get(axes.upper())
        if m is None:
            raise ConfigError(f"axes={axes!r} is not known. Use FRD, FLU, RFU, phone, "
                              "or a 3x3 matrix.")
        return m.copy()
    m = np.asarray(axes, float)
    if m.shape != (3, 3):
        raise ConfigError(f"axes must be a name or a 3x3 matrix, got shape {m.shape}.")
    if np.abs(m @ m.T - np.eye(3)).max() > 1e-3:
        raise ConfigError("axes is not a rotation: its rows must have length 1 and be at "
                          "right angles. Fix scale in the sensor driver, not here.")
    if np.linalg.det(m) < 0:
        raise ConfigError("axes is a mirror image, not a rotation (its determinant is -1). "
                          "One axis has the wrong sign. Curl the right hand from x to y: "
                          "the thumb must point along z.")
    return m


def _unit(table, value, name):
    if value not in table:
        raise ConfigError(f"{name}={value!r} is not known. Use one of: {', '.join(table)}.")
    return value


def three(x, name) -> tuple:
    """Three finite numbers, copied."""
    try:
        v = np.array(x, dtype=float)
    except (TypeError, ValueError):
        v = np.zeros(0)
    if v.shape != (3,) or not np.isfinite(v).all():
        raise ConfigError(f"{name} needs three numbers: x, y, z. Got {x!r}.")
    return tuple(float(a) for a in v)


def matrix3(x, name) -> np.ndarray:
    """A finite 3x3 matrix, copied; None gives "no change"."""
    try:
        m = np.eye(3) if x is None else np.array(x, dtype=float)
    except (TypeError, ValueError):
        m = np.zeros(0)
    if m.shape != (3, 3) or not np.isfinite(m).all():
        raise ConfigError(f"{name} must be a 3x3 matrix.")
    return m


def _positive(obj, names):
    for n in names:
        v = getattr(obj, n)
        if v is not None and (isinstance(v, (bool, str)) or not (np.isfinite(v) and v > 0)):
            raise ConfigError(f"{type(obj).__name__}.{n} must be a number above zero, got {v!r}.")


@dataclass
class IMU:
    """Gyroscope and accelerometer, as the datasheet describes them.

    rate_hz      samples per second. Nominal rate for checks and session reports. The tracker
                 always uses the real timestamps, so the rate may change at any time
    gyro_noise   noise density, deg/s per sqrt(Hz)
    accel_noise  noise density, micro-g per sqrt(Hz)
    gyro_bias    turn-on offset, deg/s
    accel_bias   turn-on offset, milli-g
    gyro_range   full scale, deg/s (None: clipping is not checked)
    accel_range  full scale, g (None: clipping is not checked)
    axes         where x, y, z point: "FRD", "FLU", "RFU", "phone" or a 3x3 matrix
    gyro_unit    unit of YOUR samples: "rad/s" or "deg/s"
    accel_unit   unit of YOUR samples: "m/s^2", "g" or "mg"

    accel_matrix, accel_offset   correction from `nvmt calibrate accel`: the true reading is
                 accel_matrix times (your reading - accel_offset), in YOUR unit and axes

    The accelerometer must include gravity and read about +1 g on the axis that points
    UP when the device lies still. Set `accel_sign=-1` if yours reads -1 g there
    (raw iOS data does)."""
    rate_hz: float = 100.0
    gyro_noise: float = 0.007
    accel_noise: float = 150.0
    gyro_bias: float = 1.0
    accel_bias: float = 40.0
    gyro_range: Optional[float] = 2000.0
    accel_range: Optional[float] = 8.0
    axes: Axes = "FRD"
    gyro_unit: str = "rad/s"
    accel_unit: str = "m/s^2"
    accel_sign: int = 1
    accel_matrix: Optional[Sequence[Sequence[float]]] = None
    accel_offset: Sequence[float] = (0.0, 0.0, 0.0)
    _C: np.ndarray = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        _positive(self, ("rate_hz", "gyro_noise", "accel_noise", "gyro_bias", "accel_bias",
                         "gyro_range", "accel_range"))
        _unit(_GYRO, self.gyro_unit, "gyro_unit")
        _unit(_ACCEL, self.accel_unit, "accel_unit")
        if self.accel_sign not in (1, -1):
            raise ConfigError("accel_sign must be 1 or -1.")
        self._C = axes_matrix(self.axes)
        self.accel_offset = three(self.accel_offset, "IMU.accel_offset")
        self._A = matrix3(self.accel_matrix, "IMU.accel_matrix")

    @classmethod
    def preset(cls, name: str, **changes) -> "IMU":
        """Typical values for a class of sensor; change any field by name.

        "phone"       the chip in a telephone, phone axes
        "consumer"    a hobby board such as the MPU-6050 or BMI160
        "industrial"  a calibrated module such as the Xsens MTi-7
        These are round numbers for the class. Use your own datasheet when you have it."""
        if name not in PRESETS:
            raise ConfigError(f"IMU preset {name!r} is not known. Use one of: "
                              f"{', '.join(PRESETS)}.")
        return replace(cls(**PRESETS[name]), **changes)

    def gyro_si(self, xyz) -> np.ndarray:
        """Your gyro sample(s) to rad/s in Forward-Right-Down."""
        return np.asarray(xyz, float) @ self._C.T * _GYRO[self.gyro_unit]

    def accel_si(self, xyz) -> np.ndarray:
        """Your accelerometer sample(s) to m/s^2 in Forward-Right-Down."""
        x = (np.asarray(xyz, float) - self.accel_offset) @ self._A.T
        return x @ self._C.T * (_ACCEL[self.accel_unit] * self.accel_sign)

    @property
    def gyro_range_rads(self) -> Optional[float]:
        return None if self.gyro_range is None else float(U.dps_to_radps(self.gyro_range))

    @property
    def accel_range_ms2(self) -> Optional[float]:
        return None if self.accel_range is None else float(U.g_to_ms2(self.accel_range))

    def filter_noise(self, platform="person") -> dict:
        """Noise settings the filter will use: the platform's values, raised where this
        sensor's datasheet is worse. Keys as `sim.tracker`."""
        plat = PLATFORMS[platform] if isinstance(platform, str) else platform
        cfg = {k: plat[k] for k in ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw")}
        cfg["gyro_arw"] = max(cfg["gyro_arw"], float(U.dps_to_radps(self.gyro_noise)))
        cfg["accel_vrw"] = max(cfg["accel_vrw"], float(U.ug_to_ms2(self.accel_noise)))
        return cfg


# "industrial" is the Xsens MTi-7 budget the book prints (sim/configs/noise_budget.yaml)
PRESETS = {
    "phone": dict(rate_hz=100.0, gyro_noise=0.007, accel_noise=150.0, gyro_bias=1.0,
                  accel_bias=40.0, gyro_range=2000.0, accel_range=8.0, axes="phone"),
    "consumer": dict(rate_hz=100.0, gyro_noise=0.01, accel_noise=400.0, gyro_bias=5.0,
                     accel_bias=60.0, gyro_range=2000.0, accel_range=16.0),
    "industrial": dict(rate_hz=100.0, gyro_noise=0.003, accel_noise=70.0, gyro_bias=0.2,
                       accel_bias=5.0, gyro_range=2000.0, accel_range=16.0),
}


@dataclass
class GPS:
    """A receiver that reports position, and speed if it can.

    position_std_m    horizontal error (1 sigma, m) used when a fix has no h_acc
    velocity_std_ms   speed error (1 sigma, m/s) used when a fix has no speed_acc
    lever_arm_m       antenna position measured from the IMU, metres, in the same axes
                      as your IMU samples. Without an IMU it cannot be used: the track is then
                      the antenna's
    max_horizontal_accuracy_m   fixes reporting a larger h_acc are ignored and flagged
    delay_s           set this only if your time stamps say when the fix ARRIVED:
                      the seconds between the measurement and the stamp"""
    position_std_m: float = 5.0
    velocity_std_ms: float = 0.5
    lever_arm_m: Sequence[float] = (0.0, 0.0, 0.0)
    max_horizontal_accuracy_m: float = 100.0
    delay_s: float = 0.0

    def __post_init__(self):
        _positive(self, ("position_std_m", "velocity_std_ms", "max_horizontal_accuracy_m"))
        self.lever_arm_m = three(self.lever_arm_m, "GPS.lever_arm_m")
        if number(self.delay_s) is None or not 0 <= self.delay_s < 60:
            raise ConfigError("GPS.delay_s is in seconds and must be between 0 and 60.")


@dataclass
class Magnetometer:
    """A compass sensor. It gives the device heading, which GPS alone cannot give
    while you stand still.

    hard_iron   constant offset in YOUR unit and axes; get it from `nvmt calibrate mag`
    soft_iron   3x3 correction applied after the offset (identity if unknown)
    noise_ut    white noise, micro-tesla
    unit        "uT", "nT", "gauss", "mG", or "relative" (unknown scale)
    axes        None: the same axes as the IMU
    declination_deg   only without GPS: how far magnetic North lies East of true North where
                you are (with GPS it is looked up)"""
    hard_iron: Sequence[float] = (0.0, 0.0, 0.0)
    soft_iron: Optional[Sequence[Sequence[float]]] = None
    noise_ut: float = 0.5
    unit: str = "uT"
    axes: Optional[Axes] = None
    declination_deg: Optional[float] = None

    def __post_init__(self):
        _positive(self, ("noise_ut",))
        _unit(_MAG, self.unit, "Magnetometer unit")
        self.hard_iron = three(self.hard_iron, "Magnetometer.hard_iron")
        self._S = matrix3(self.soft_iron, "Magnetometer.soft_iron")
        if self.declination_deg is not None and not abs(
                number(self.declination_deg) if number(self.declination_deg) is not None else 999) <= 180:
            raise ConfigError("Magnetometer.declination_deg must be between -180 and 180.")
        self._C = None if self.axes is None else axes_matrix(self.axes)

    def field_frd(self, xyz, imu: IMU) -> np.ndarray:
        """Your sample(s) to a calibrated field in Forward-Right-Down, micro-tesla."""
        C = imu._C if self._C is None else self._C
        return ((np.asarray(xyz, float) - np.asarray(self.hard_iron, float))
                @ self._S.T @ C.T) * _MAG[self.unit]


@dataclass
class Barometer:
    """A pressure sensor. It steadies the height; it cannot give absolute height.

    noise_m   height noise, metres (the book measured 0.39 m on a BMP280)
    unit      what you feed in: "hPa", "Pa", or "m" (a height or relative altitude)"""
    noise_m: float = 0.4
    unit: str = "hPa"

    def __post_init__(self):
        _positive(self, ("noise_m",))
        if self.unit not in _BARO:
            raise ConfigError(f"Barometer unit={self.unit!r}. Use one of: {', '.join(_BARO)}.")


@dataclass
class WheelSpeed:
    """Vehicle speed from the wheels or the CAN bus. The IMU's Forward axis must point where
    the vehicle drives.

    scale, lag_s, sigma_along_m, sigma_cross_m: the book measured the defaults on ONE
    car model (comma2k19 training drives). Measure your own if you can."""
    scale: float = 1.0088673257063432
    lag_s: float = -0.045
    sigma_along_m: float = 0.34899121203078354
    sigma_cross_m: float = 0.351328238738976
    unit: str = "m/s"

    def __post_init__(self):
        _positive(self, ("scale", "sigma_along_m", "sigma_cross_m"))
        if number(self.lag_s) is None or abs(self.lag_s) > 1.0:
            raise ConfigError("WheelSpeed.lag_s must be a number between -1 and 1, seconds.")
        if self.unit not in ("m/s", "km/h"):
            raise ConfigError("WheelSpeed.unit must be 'm/s' or 'km/h'.")


@dataclass
class Steering:
    """Steering angle of a car, for `motion_model: bicycle`.

    ratio        how many times the steering wheel turns further than the road wheels; 1 if you
                 measure the road wheels themselves
    wheelbase_m  distance between the axles, metres
    unit         "deg" or "rad"
    sign         1 if the angle grows when steering right, -1 if it grows when steering left
    The defaults fit the ONE car in the book's drives; only ratio times wheelbase matters. The
    book measured 46.6 m for it."""
    ratio: float = 17.5
    wheelbase_m: float = 2.66
    unit: str = "deg"
    sign: int = -1

    def __post_init__(self):
        _positive(self, ("ratio", "wheelbase_m"))
        if self.unit not in ("deg", "rad"):
            raise ConfigError("Steering.unit must be 'deg' or 'rad'.")
        if self.sign not in (1, -1):
            raise ConfigError("Steering.sign must be 1 or -1.")

    @property
    def to_rad(self) -> float:
        """Factor from your reading to radians, positive to the right."""
        return self.sign * (np.pi / 180.0 if self.unit == "deg" else 1.0)
