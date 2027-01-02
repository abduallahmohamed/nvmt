"""The YAML file that describes a setup."""
from __future__ import annotations

import copy
import difflib
from dataclasses import fields
from pathlib import Path
from typing import Union

import yaml

from .clocks import clock_maps
from .errors import ConfigError
from .options import choice
from .points import FixTracker
from .sensors import GPS, IMU, Barometer, Magnetometer, Steering, WheelSpeed
from .stages import Conditioning
from .tracker import Tracker, Tuning, check_start

TOP = ("setup", "platform", "imu", "gps", "mag", "baro", "wheel", "steering", "start", "stages",
       "tuning", "record", "files", "about")
STAGES = ("conditioning", "gyro_bias", "mag_calibration", "mag_gate", "attitude", "attitude_gate",
          "attitude_start", "satellites", "fusion", "motion_model", "gap_aid", "forecast", "smoother",
          "late_data", "start_heading")
START = ("lat", "lon", "std_m", "alt", "alt_std_m", "heading_deg", "heading_std_deg")
SENSORS = {"gps": GPS, "mag": Magnetometer, "baro": Barometer, "wheel": WheelSpeed, "steering": Steering}

TEMPLATE = """\
# nvmt setup file. Lines starting with # are comments.
# Check it against your data first:  nvmt check this.yaml --imu imu.csv --gps gps.csv

# setup: car_gps            # start from a ready setup and change only what you write here

platform: person            # person (hand-held), car (IMU fixed, Forward along the car), custom;
                            # "nvmt platforms" lists every assumption and how to change one

imu:
  preset: phone             # phone, consumer or industrial: typical datasheet values
  axes: phone               # where x, y, z point: FRD, FLU, RFU, phone, or a 3x3 matrix M
                            # so that (Forward, Right, Down) = M times (x, y, z)
  gyro_unit: rad/s          # rad/s or deg/s
  accel_unit: m/s^2         # m/s^2, g or mg; gravity must be included
  # From your datasheet, if you have it (these replace the preset):
  # rate_hz: 100            # nominal rate for checks and session reports
  # gyro_noise: 0.007       # deg/s per sqrt(Hz)
  # accel_noise: 150        # micro-g per sqrt(Hz)
  # gyro_bias: 1.0          # deg/s
  # accel_bias: 40          # milli-g
  # gyro_range: 2000        # deg/s
  # accel_range: 8          # g

gps:
  position_std_m: 5.0       # used when a fix does not say how good it is, metres
  velocity_std_ms: 0.5      # the same for speed, m/s
  max_horizontal_accuracy_m: 100   # ignore fixes worse than this
  # lever_arm_m: [0, 0, 0]  # antenna position from the IMU, metres, in IMU axes
  # delay_s: 0.0            # only if your time stamps say when a fix ARRIVED

# mag:                      # a compass sensor, if you have one
#   unit: uT
#   hard_iron: [0, 0, 0]    # from: nvmt calibrate mag mag.csv
# baro:
#   unit: hPa               # hPa, Pa, or m
#   noise_m: 0.4
# wheel:                    # cars only
#   unit: m/s

# stages:                   # all choices, and what the book found: nvmt options
#   conditioning: {spikes: hampel}    # clean spikes; adds a small delay
#   mag_calibration: online           # find hard_iron while running
#   gap_aid: hold_speed               # walking with GPS gaps: none, hold_speed, learned

# tuning:                   # see: python -c "import nvmt; help(nvmt.Tuning)"
#   history_s: 3.0          # how late a fix may arrive and still be used, seconds

# files:                    # only if your column names differ from t,gx,gy,gz,ax,ay,az
#   imu: {time: t, time_unit: s, gyro: [gx, gy, gz], accel: [ax, ay, az]}
#   gps: {time: t, lat: lat, lon: lon, alt: alt, h_acc: h_acc, speed: speed, course: course}
"""


def _check(keys, known, where):
    for k in keys:
        if k not in known:
            near = difflib.get_close_matches(str(k), known, 1)
            hint = f" Did you mean {near[0]!r}?" if near else f" Known: {', '.join(known)}."
            raise ConfigError(f"{where}: unknown setting {k!r}.{hint}")


def _build(cls, section, where):
    if section is None:
        section = {}
    if not isinstance(section, dict):
        raise ConfigError(f"{where}: expected settings under it, got {section!r}.")
    section = dict(section)
    preset = section.pop("preset", None) if cls is IMU else None
    _check(section, [f.name for f in fields(cls) if f.init], where)
    try:
        return IMU.preset(preset, **section) if preset is not None else cls(**section)
    except TypeError as e:
        raise ConfigError(f"{where}: a value has the wrong type ({e}).") from e


# With which fusion each stage has something to do. "attitude": no GPS in the setup. A stage set
# where nothing would use it is an error, not ignored.
_TRACK = ("loose",)
USED_BY = {"conditioning": ("loose", "attitude"), "gyro_bias": ("loose", "attitude"),
           "mag_calibration": ("loose", "attitude"), "mag_gate": ("loose", "attitude"),
           "attitude": ("attitude",), "attitude_gate": ("attitude",), "attitude_start": ("attitude",),
           "satellites": _TRACK, "gap_aid": _TRACK, "forecast": _TRACK, "start_heading": _TRACK,
           "late_data": ("loose", "position_only"), "smoother": ("loose", "tight"),
           "motion_model": ("position_only",)}
_WHAT = {"loose": "IMU with GPS", "attitude": "a setup without GPS", "tight": "fusion: tight",
         "position_only": "fusion: position_only"}


def _section(data, key, where=None) -> dict:
    """The settings under `key`, or {}; an error if something else stands there."""
    x = data.get(key)
    if x is None:
        return {}
    if not isinstance(x, dict):
        raise ConfigError(f"{where or key}: expected settings under it, got {x!r}.")
    return x


def merge(base: dict, change: dict) -> dict:
    """`base` with `change` written over it, field by field."""
    out = copy.deepcopy(base)
    for k, v in (change or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        elif k == "platform" and isinstance(v, dict) and "base" not in v and isinstance(out.get(k), str):
            out[k] = {"base": out[k], **v}
        else:
            out[k] = copy.deepcopy(v)
    return out


class Config:
    """A checked setup. `Config.load(path, name or dict).tracker()` gives a fresh tracker;
    `Config.setup("car_gps", gps={"position_std_m": 2})` starts from a ready one. Its content
    is `data`, with nothing hidden: `print(cfg.to_yaml())`."""

    def __init__(self, data: dict):
        if not isinstance(data, dict):
            raise ConfigError("The config must be a set of 'name: value' lines.")
        _check(data, TOP, "config")
        if data.get("setup") is not None:
            from .setups import load_setup
            data = merge(load_setup(data["setup"]), {k: v for k, v in data.items() if k != "setup"})
        self.data = data = copy.deepcopy({k: v for k, v in data.items() if k != "setup"})
        stages = _section(data, "stages")
        _check(stages, STAGES, "stages")
        files = _section(data, "files")
        _check(files, ("imu", "sat", *SENSORS), "files")
        for k in files:
            clock_maps(_section(files, k, f"files.{k}"))
        self.fusion = choice("fusion", stages.get("fusion", "loose"))
        self.smoother = choice("smoother", stages.get("smoother", "none"))
        self.imu = _build(IMU, data.get("imu"), "imu")
        self.parts = {k: _build(c, data[k], k) for k, c in SENSORS.items()
                      if k in data and data[k] is not False}
        self.options = {"platform": data.get("platform", "person"), "tuning": _section(data, "tuning"),
                        "record": choice("record", data.get("record", False))}
        for k in ("gyro_bias", "mag_calibration", "mag_gate", "attitude", "attitude_gate",
                  "attitude_start", "satellites", "gap_aid", "forecast", "late_data", "start_heading"):
            if k in stages:
                v = stages[k]
                v = "none" if v is None and k in ("gap_aid", "gyro_bias") else v
                if k not in ("attitude_gate", "satellites"):
                    choice(k, v)
                self.options[k] = v
        self.motion_model = choice("motion_model", stages.get("motion_model", "cv"))
        mode = "attitude" if self.fusion == "loose" and "gps" not in self.parts else self.fusion
        idle = {"smoother": "none", "conditioning": None, "gap_aid": "none"}
        for k in stages:
            if k in USED_BY and mode not in USED_BY[k] and stages[k] not in (idle.get(k, "-"), None, False):
                raise ConfigError(f"stages.{k} does nothing here: it is for "
                                  f"{' or '.join(_WHAT[m] for m in USED_BY[k])}. Leave it out.")
        for k, modes in (("start", ("loose",)), ("record", ("loose", "attitude"))):
            if data.get(k) and mode not in modes:
                raise ConfigError(f"{k}: does nothing with {_WHAT[mode]}. Leave it out.")
        if mode == "tight" and "gps" in self.parts and self.parts["gps"].delay_s:
            raise ConfigError("fusion tight needs measurement times. Leave out gps.delay_s.")
        if mode == "tight" and set(self.parts) - {"gps"}:
            raise ConfigError(f"fusion tight does not use {', '.join(sorted(set(self.parts) - {'gps'}))}: "
                              "leave it out.")
        if "steering" in self.parts and self.motion_model != "bicycle":
            raise ConfigError("steering: is used by stages.motion_model: bicycle only.")
        _check(self.options["tuning"], [f.name for f in fields(Tuning)] if self.fusion != "tight" else
               [*self.options["tuning"], "smoother_lag_s"], "tuning")
        self.start = data.get("start")
        if self.start is not None:
            if not isinstance(self.start, dict):
                raise ConfigError("start: needs lat, lon and std_m.")
            _check(self.start, START, "start")
            if not {"lat", "lon", "std_m"} <= set(self.start):
                raise ConfigError("start: needs lat, lon and std_m (how far off it may be, metres).")
            check_start(**self.start)
        cond = stages.get("conditioning")
        if cond is True:
            cond = {"spikes": "hampel"}
        if isinstance(cond, dict) and cond and "spikes" not in cond:
            cond = {"spikes": "none", **cond}
        self.options["conditioning"] = (None if cond in (None, False)
                                        else _build(Conditioning, cond, "stages.conditioning"))

    @classmethod
    def setup(cls, name: str, **changes) -> "Config":
        """A ready setup with your changes written over it, section by section:
        Config.setup("car_gps", gps={"position_std_m": 2.0}, tuning={"history_s": 5})."""
        return cls({**changes, "setup": name})

    @classmethod
    def load(cls, source: Union[str, Path, dict]) -> "Config":
        """From a YAML file, the name of a ready setup, or a dict."""
        if isinstance(source, dict):
            return cls(source)
        path = Path(source)
        if not path.exists():
            from .setups import names
            if str(source) in names():
                return cls.setup(str(source))
            raise ConfigError(f"Config file not found: {path}, and there is no setup of that name. Make one "
                              f"with: nvmt init {path}. Ready setups: {', '.join(names())}.")
        try:
            return cls(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        except yaml.YAMLError as e:
            raise ConfigError(f"{path.name} is not valid YAML: {e}") from e

    def to_yaml(self) -> str:
        """The whole setup as it will be used."""
        return yaml.safe_dump(self.data, sort_keys=False, allow_unicode=True)

    def columns(self, kind):
        return (self.data.get("files") or {}).get(kind)

    def test(self) -> None:
        """Build what `nvmt.run` would build, so that a setup it refuses is refused here too."""
        if self.fusion != "tight":
            self.tracker(_file=True)
            return
        from .tight import make_filter
        make_filter(self.imu, self.options["platform"], self.parts["gps"].lever_arm_m if "gps" in self.parts
                    else (0, 0, 0), self.tight_tuning(), self.smoother)

    def tight_tuning(self) -> dict:
        """Tuning for `sim.tight`, without the one setting that is the smoother's."""
        return {k: v for k, v in self.options["tuning"].items() if k != "smoother_lag_s"}

    def tracker(self, _file=False, **extra) -> Union[Tracker, FixTracker]:
        """A fresh tracker: `Tracker`, or `FixTracker` for fusion position_only."""
        opt = {**self.options, **extra}
        if self.fusion == "tight":
            raise ConfigError("fusion tight works on whole recordings: use nvmt.run(config, imu=..., sat=...).")
        if self.smoother != "none" and not _file:
            raise ConfigError("A smoother looks ahead, so it cannot run live. Use nvmt.run, or smoother: none.")
        if self.fusion == "position_only":
            if "gps" not in self.parts:
                raise ConfigError("fusion position_only needs a gps: section.")
            for k in ("mag", "baro"):
                if k in self.parts:
                    raise ConfigError(f"fusion position_only does not use {k}: leave it out.")
            if "wheel" in self.parts and self.motion_model != "bicycle":
                raise ConfigError("With position_only, wheel speed is used by motion_model: bicycle only.")
            return FixTracker(self.parts["gps"], opt["platform"], self.motion_model, opt["tuning"],
                              wheel=self.parts.get("wheel"), steering=self.parts.get("steering"),
                              late_data=opt.get("late_data", "rewind"))
        self.whole = None
        c = opt["conditioning"]
        if _file and c is not None and c.whole_recording:
            self.whole = c
            opt["conditioning"] = None
            if c.spikes != "none" or c.clipping:
                opt["conditioning"] = Conditioning(spikes=c.spikes, clipping=c.clipping, window=c.window,
                                                   block=c.block)
        tr = Tracker(self.imu, **self.parts, **opt)
        if self.smoother != "none":
            tr.seen = []
        if self.start is not None:
            tr.start_at(**self.start)
        return tr
