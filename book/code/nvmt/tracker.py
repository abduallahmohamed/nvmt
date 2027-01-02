"""The live tracker: feed samples in, read the state at any time.

    tracker = nvmt.Tracker(nvmt.IMU.preset("phone"), gps=nvmt.GPS(), platform="person")
    tracker.add_imu(t, gyro, accel)
    tracker.add_gps(t, lat, lon, alt, h_acc=4.0, speed=1.3, course=80.0)
    print(tracker.state)

Times are seconds on ONE clock shared by every sensor. Sensors may run at any rate, and
rates may change while running. Nothing needs a starting position or heading.

Without a GPS the same class tells which way the device points, and nothing else:

    tracker = nvmt.Tracker(nvmt.IMU.preset("phone"), mag=nvmt.Magnetometer())

Device heading and course are different things. `heading_deg` is where the device's
Forward axis points; `course_deg` is where you are going. A phone held sideways while
walking north has course 0 and heading 90.
"""
from __future__ import annotations

import datetime as _dt
from collections import Counter, deque
from dataclasses import dataclass, fields, replace
from typing import Optional, Sequence, Union

import numpy as np

from sim import conditioning as COND
from sim import units as U
from sim.baro import pressure_to_height_m
from sim.tracker import (GpsFix, _ecef_to_ned_rotation, ecef_to_geodetic, geodetic_to_ecef,
                         init_attitude_ned, ned_to_geodetic, rotmat)

from . import engine as E
from . import windows as W
from .errors import ConfigError, NvmtError, TimeOrderError
from .guard import MAX_JUMP_S, MOST, Clock, number, on_earth, triple
from .options import choice
from .orient import LiveAttitude
from .platforms import resolve
from .sensors import GPS, IMU, Barometer, Magnetometer, WheelSpeed
from .stages import BAD_SAMPLE, CLIPPED, Conditioning, LiveConditioner, OnlineHardIron

IMU_LOST_S = 2.0                                    # other sensors go on this long without it
UNKNOWN_HEADING_STD = E.UNKNOWN_HEADING             # every direction equally likely: 104 deg
MAG_SIZE_TOLERANCE = 0.15                           # against the World Magnetic Model
MAG_DIP_TOLERANCE = np.radians(15.0)


@dataclass
class Tuning:
    """Every number you may change with `tuning={...}`. The defaults are the book's or
    plain choices stated here; change one at a time and compare.

    gyro_arw, accel_vrw, gyro_bias_rw, accel_bias_rw   filter noise, SI (see sim.tracker)
    gate_chi2          how surprising a fix must be to be refused (None: never refuse)
    history_s          how late a measurement may arrive and still be used, s
    exact_timing       use measurements at their own instant, not at the next IMU sample
    recover_after, recover_after_s   refused fixes that agree with each other before the
                       track moves to them: how many, and over how long, s
    align_s            IMU time used to find "down" at the start, s
    align_timeout_s    start anyway after this long if the device never lies still, s
    coast_after_s      no accepted fix for this long means "coasting", s
    max_gap_s          a longer hole in the IMU data restarts the tracker, s
    zero_velocity      hold the speed at zero while the device is really still
                       (None: what the platform says)
    still_gyro_dps, still_accel_ms2   "still" means the readings vary less than this, beyond
                       the sensor's own noise, deg/s and m/s^2
    mag_std_deg        how far to trust a compass heading, deg (1 sigma)
    smoother_lag_s     how far a fixed-lag smoother looks ahead, s
    forecast_q         forecast noise for `predict`, m^2/s^3 (None: what the platform says)"""
    gyro_arw: Optional[float] = None
    accel_vrw: Optional[float] = None
    gyro_bias_rw: Optional[float] = None
    accel_bias_rw: Optional[float] = None
    gate_chi2: Optional[float] = 100.0
    history_s: float = 3.0
    exact_timing: bool = True
    recover_after: int = 5
    recover_after_s: float = 3.0
    align_s: float = 1.0
    align_timeout_s: float = 3.0
    coast_after_s: float = 3.0
    max_gap_s: float = 2.0
    zero_velocity: Optional[bool] = None
    still_gyro_dps: float = 0.5
    still_accel_ms2: float = 0.06
    mag_std_deg: float = 10.0
    smoother_lag_s: float = 15.0
    forecast_q: Optional[float] = None

    def __post_init__(self):
        may_be_none = ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw", "gate_chi2",
                       "zero_velocity", "forecast_q")
        may_be_zero = ("gyro_arw", "accel_vrw", "gyro_bias_rw", "accel_bias_rw", "history_s",
                       "recover_after_s", "coast_after_s", "forecast_q", "still_gyro_dps",
                       "still_accel_ms2")
        for f in fields(self):
            v = getattr(self, f.name)
            if v is None and f.name in may_be_none:
                continue
            if f.name in ("exact_timing", "zero_velocity"):
                if not isinstance(v, (bool, np.bool_)):
                    raise ConfigError(f"tuning.{f.name} must be true or false, got {v!r}.")
                continue
            low = 0 if f.name in may_be_zero else None
            if (isinstance(v, bool) or not isinstance(v, (int, float, np.number)) or not np.isfinite(v)
                    or v < 0 or (low is None and v == 0)):
                raise ConfigError(f"tuning.{f.name} must be a number "
                                  f"{'not below' if low == 0 else 'above'} zero, got {v!r}.")


@dataclass
class State:
    """The tracker's answer at one instant. Position fields are None before the first fix.

    time              s, the newest IMU sample used
    status            "waiting_imu", "aligning", "waiting_gps", "tracking", "coasting", or
                      "orienting" (no GPS in this setup: attitude only). "imu_lost" means the
                      other sensors go on but the IMU has been silent for 2 s: everything below
                      is as old as the last IMU sample. `nvmt flags` explains each
    lat, lon, alt     degrees, degrees, metres (same height datum as your GPS)
    position_ned      (3,) metres North, East, Down of `origin`, the first fix
    velocity_ned      (3,) m/s
    speed, course_deg horizontal speed m/s; direction of TRAVEL, deg clockwise from North,
                      None below 0.3 m/s
    roll_deg, pitch_deg, heading_deg   attitude of the DEVICE; heading is where its
                      Forward axis points, deg clockwise from North
    position_std_m    (3,) 1-sigma error along North, East and Down, metres. A GPS error lasts from
                      fix to fix (reflections, the same satellites for a minute), so averaging fixes
                      does not remove it, and this number does not pretend it does (platform setting
                      slow_gps_s). It is only as honest as the accuracy your receiver reports, or
                      gps.position_std_m if it reports none: then it is about that number, whatever
                      the real error is, and between tall buildings that can be many times larger
    heading_std_deg   1-sigma error of heading about the true vertical, deg; about 104
                      means "could be any direction". It stays there until a compass, a given
                      heading, or the course of a vehicle (platform course_heading) has shown the
                      heading; `heading_deg` is then only the filter's guess from motion
    heading_from      what heading counts from: "north"; "magnetic north" (compass, and no
                      position or declination to correct it with); or "start" (no compass:
                      heading is the turn since the start, and heading_std_deg stays at 104)
    heading_drift_deg orientation only: 1-sigma error of the turn since the start, or against
                      North once a compass is in use, deg
    gps_age_s         s since the last ACCEPTED fix was measured
    flags             warnings active now or in the last two seconds"""
    time: Optional[float]
    status: str
    lat: Optional[float] = None
    lon: Optional[float] = None
    alt: Optional[float] = None
    position_ned: Optional[np.ndarray] = None
    velocity_ned: Optional[np.ndarray] = None
    speed: Optional[float] = None
    course_deg: Optional[float] = None
    roll_deg: Optional[float] = None
    pitch_deg: Optional[float] = None
    heading_deg: Optional[float] = None
    position_std_m: Optional[np.ndarray] = None
    heading_std_deg: Optional[float] = None
    gps_age_s: Optional[float] = None
    flags: tuple = ()
    heading_from: str = "north"
    heading_drift_deg: Optional[float] = None


@dataclass
class Prediction:
    """Where the tracker expects to be. Each array has one row per requested horizon."""
    seconds: np.ndarray
    lat: np.ndarray
    lon: np.ndarray
    position_ned: np.ndarray            # (n, 2) North, East, metres
    std_m: np.ndarray                   # (n, 2) 1-sigma North, East, metres
    method: str = "constant velocity"


@dataclass(eq=False)
class _FixDecision:
    """One receipt, shared by copies of a fix. Replays overwrite its decision."""
    t: Optional[float]
    applied: bool = False
    initializes: bool = False


@dataclass(eq=False)
class _Fix:
    """A checked fix in the units of the Earth, before it has touched the track. t None:
    valid whenever the track starts (a starting position given by hand)."""
    t: Optional[float]
    lat: float
    lon: float
    alt: Optional[float]
    std: np.ndarray
    vel: Optional[np.ndarray] = None
    vel_std: Optional[np.ndarray] = None
    heading: Optional[tuple] = None             # (rad, std rad)
    course_speed: Optional[float] = None  # horizontal velocity only, no measured climb rate
    assumed: bool = False                       # std is the setup's guess: the receiver did not say
    decision: Optional[_FixDecision] = None


class Tracker:
    """Tracks one device from its IMU and whatever else you have.

    imu        an IMU (required; for fixes without an IMU see `FixTracker`)
    gps        a GPS; without one you get the attitude only (status "orienting")
    mag, baro, wheel   optional sensors
    platform   what carries it: "person" (hand-held), "car" (IMU fixed, Forward along the car),
               "custom", or a dict that changes one of them, {"base": "car", "top_speed_ms": 60}.
               Every setting: `nvmt platforms`, `nvmt.platforms.HELP`
    tuning     dict of `Tuning` fields
    conditioning        a `Conditioning`, or None (off)
    record              keep the samples so `session_record` can be made

    The rest are choices the book compares; `nvmt options` explains each:
    gyro_bias           "still" or "none"
    mag_calibration     "fixed" (use mag.hard_iron) or "online" (find it while running)
    mag_gate            True: refuse a disturbed compass
    attitude            without GPS: "madgwick", "mahony", "mekf" or "vqf"
    attitude_gate       without GPS: leave out gravity readings taken while pushed, a
                        fraction of g such as 0.1, or None
    attitude_start      without GPS: "sensors" or "flat"
    satellites          dict of checks for `add_satellites`: mask, weights, raim, robust, hdop_gate
    gap_aid             what carries the track while GPS is missing, besides the IMU:
                        "auto" (the platform decides), "none", "hold_speed" or "learned"
    forecast            the model behind `predict`
    late_data           "rewind", "ignore_delay" or "drop"
    start_heading       "auto", "compass", "motion" or "unknown"""

    def __init__(self, imu: IMU, gps: Optional[GPS] = None, mag: Optional[Magnetometer] = None,
                 baro: Optional[Barometer] = None, platform: Union[str, dict] = "person",
                 tuning: Optional[dict] = None, *, wheel: Optional[WheelSpeed] = None,
                 conditioning: Optional[Conditioning] = None, gyro_bias: str = "still",
                 mag_calibration: str = "fixed", mag_gate: bool = True,
                 attitude: str = "madgwick", attitude_gate: Optional[float] = None,
                 attitude_start: str = "sensors", satellites: Optional[dict] = None, gap_aid: str = "auto", forecast: str = "auto",
                 late_data: str = "rewind", start_heading: str = "auto", record: bool = False):
        choice("attitude", attitude)
        choice("attitude_start", attitude_start)
        choice("mag_gate", mag_gate)
        choice("record", record)
        if conditioning is not None and conditioning.whole_recording:
            raise ConfigError(f"conditioning.vibration {conditioning.vibration!r} needs the whole recording: "
                              'use it with nvmt.run, or "notch" live.')
        if not isinstance(imu, IMU):
            raise ConfigError('The first argument must be an IMU, for example '
                              'nvmt.IMU.preset("phone"). For fixes without an IMU use '
                              'nvmt.FixTracker.')
        known = [f.name for f in fields(Tuning)]
        for k in tuning or {}:
            if k not in known:
                raise ConfigError(f"tuning has no setting {k!r}. Known: {', '.join(known)}.")
        self.gyro_bias = choice("gyro_bias", gyro_bias)
        choice("mag_calibration", mag_calibration)
        choice("gap_aid", gap_aid)
        self.forecast = choice("forecast", forecast)
        self.late_data = choice("late_data", late_data)
        self.start_heading = choice("start_heading", start_heading)
        self.platform, self.plat = resolve(platform)
        if gap_aid == "auto":
            gap_aid = "hold_speed" if self.plat["hold_in_gaps"] and gps is not None and wheel is None else "none"
        W.check(gap_aid, self.platform, wheel, self.plat)
        if gps is None:
            for name, x in (("barometer", baro), ("wheel speed", wheel),
                            ("gap aid", gap_aid != "none")):
                if x:
                    raise ConfigError(f"Without a GPS there is no track, only the attitude, so a {name} "
                                      "has nothing to work on. Add gps, or leave it out.")
        self.imu, self.gps, self.mag, self.baro, self.wheel = imu, gps, mag, baro, wheel
        self.mag_gate = bool(mag_gate)
        self.tuning = tn = Tuning(**(tuning or {}))
        noise = imu.filter_noise(self.plat)
        noise.update({k: getattr(tn, k) for k in ("gyro_arw", "accel_vrw", "gyro_bias_rw",
                                                  "accel_bias_rw") if getattr(tn, k) is not None})
        noise["gate_chi2"] = tn.gate_chi2
        lever = np.zeros(3) if gps is None else imu._C @ np.asarray(gps.lever_arm_m, float)
        self.ekf = E.BookFilter(lever_arm=lever, **noise)
        self.ekf.exact_turn = True
        self.ekf.slow_gps_s = self.plat["slow_gps_s"] or None
        # wheel speed and the gap aids bring their own "goes where it points"
        self.rolling = bool(self.plat["no_sideslip"] and self.plat["course_heading"] and gap_aid == "none"
                            and wheel is None)
        self.gap_aid = gap_aid
        self.windows = None
        if wheel is not None or gap_aid != "none":
            self.windows = W.Windows(gap_aid, wheel, self.plat["travel_min_ms"], tn.history_s)
        by_motion = {"auto": self.plat["course_heading"], "motion": True}.get(start_heading, False)
        self.options = E.EngineOptions(
            tn.history_s, tn.exact_timing, tn.recover_after, tn.recover_after_s,
            course_heading=by_motion, course_min_ms=self.plat["course_min_ms"],
            wait_for_motion=by_motion, course_std_rad=np.radians(self.plat["course_std_deg"]),
            still_max_ms=self.plat["still_max_ms"], agree_accel=self.plat["gap_accel_ms2"],
            agree_speed=max(10.0, self.plat["top_speed_ms"]), top_speed=self.plat["top_speed_ms"],
            mag_may_seed=start_heading in ("auto", "compass"),
            keep_s=self.windows.keep_s if self.windows else tn.history_s,
            level_std_at=lambda speed, dt: level_ground_std(speed, dt, self.plat),
            window=self.windows.build if self.windows else None,
            hold_q=self.plat["forecast_q"], walking=self.plat["hold_in_gaps"],
            hold_turns=self.plat["hold_in_gaps"] and gap_aid != "none",
            hold_ring=not self.plat["hold_in_gaps"],
            # a vehicle speeds up or brakes for several seconds on end, so the seconds are not separate
            # witnesses of where down is: this is the noise of a push that lasts (Singer's model)
            level_std=None if self.plat["hold_in_gaps"] else
            self.plat["gap_accel_ms2"] * np.sqrt(2.0 * self.plat["singer_tau_s"]),
            gap_direction=self.windows._direction if self.windows and wheel is None else None,
            thin_aux=True,
            # Hand motion is not a rigid mount. Only use it to seed heading
            # when explicitly requested for that platform.
            match_heading=start_heading == "motion" or (start_heading == "auto" and not self.plat["hold_in_gaps"]))
        self.use_still = (self.plat["zero_velocity"] if tn.zero_velocity is None
                          else tn.zero_velocity)
        self.conditioner = None if conditioning is None else LiveConditioner(conditioning, imu)
        self.conditioning = conditioning
        self.hard_iron = OnlineHardIron(gate=self.mag_gate) if mag and mag_calibration == "online" else None
        self.satellites = satellite_checks(satellites)
        self.orient = None
        if gps is None:
            self.orient = LiveAttitude(attitude, self.mag_gate, np.radians(tn.mag_std_deg),
                                       noise["gyro_arw"], attitude_gate, attitude_start)
        self._bias = np.zeros(3)                 # orientation only: gyro offset, rad/s
        self.origin = None                       # (lat, lon, alt) of the first fix used
        self.engine: Optional[E.Engine] = None
        self.status = "waiting_imu"
        self.counts: Counter = Counter()         # every flag and event so far
        self._old_counts: Counter = Counter()    # counts of filters before a restart
        self._used: set[str] = set()            # input use outside rewindable history
        self._flags: dict = {}
        self._clocks: dict = {}                  # one `Clock` per kind of sensor
        self._mag_wait: list = []                # compass readings measured after the newest sample
        self._raw_t = self._t = self._newest = None
        self._align: list = []
        self._recent: deque = deque()            # (t, gyro, accel), last 1.2 s, SI
        self._dts: deque = deque(maxlen=21)
        self._startup_course_t = None
        self._early: list = []                   # `_Fix`es waiting for the track to start
        self._field = None                       # expected size, dip, declination of the field
        self._last = Counter()                   # time each throttled input was last used
        self._align_still = None
        self._record = [] if record else None
        self._record_fix: list[_FixDecision] = []
        self._mag_now = np.full(3, np.nan)
        self._height0 = self._mag_scale = None
        self.seen = None                         # list: keep every fix, for a smoother
        self.started = None                      # the filter state the track began with
        self.on_sample = None                    # called with the tracker after each sample

    # ------------------------------------------------------------------ flags
    def _flag(self, name):
        self.counts[name] += 1
        self._flags[name] = self._raw_t if self._raw_t is not None else 0.0

    def _drop(self, name):
        """Flag a measurement that is not used, and say why."""
        self._flag(name)
        return name

    # ------------------------------------------------------------------ the door
    @property
    def status(self) -> str:
        """Where the tracker stands; every word is explained by `nvmt flags`. "tracking" and
        "coasting" follow from the last ACCEPTED fix, so they are right at any moment."""
        if self._phase != "tracking":
            return self._phase
        s = self.engine.state
        return ("tracking" if s.fix_used_t is not None
                and s.t - s.fix_used_t <= self.tuning.coast_after_s else "coasting")

    @status.setter
    def status(self, phase):
        self._phase = phase

    def _clock(self, kind) -> Clock:
        if kind not in self._clocks:
            self._clocks[kind] = Clock(self.tuning.history_s + 5.0)
        return self._clocks[kind]

    def _refuse(self, kind, t, confirm=False):
        """Why a reading with this time cannot be taken, flagged, or None. Looks only."""
        clock = self._clock(kind)
        if not clock.fits(t, self._raw_t, confirm):
            return self._drop(kind + "_time_jump")
        if clock.seen(t):
            return self._drop(kind + "_duplicate")
        return None

    def _heard(self, t):
        """Another sensor spoke at time t: that is how a silent IMU is noticed."""
        self._newest = t if self._newest is None else max(self._newest, t)

    @property
    def imu_silent_s(self) -> float:
        """How long the other sensors have gone on without the IMU, s."""
        if self._raw_t is None or self._newest is None:
            return 0.0
        ahead = self._newest - self._raw_t       # from before the first IMU sample it may be
        return ahead if 0.0 < ahead <= MAX_JUMP_S else 0.0         # on another clock altogether

    @property
    def _imu_lost(self):
        return self.imu_silent_s > max(IMU_LOST_S, 10.0 * self._typical_dt())

    def _typical_dt(self):
        return float(np.median(self._dts)) if len(self._dts) > 4 else 1.0 / self.imu.rate_hz

    @property
    def flag_counts(self) -> dict:
        """How often each flag was raised since the start."""
        c = self.counts + self._old_counts
        if self.engine is not None:
            c = c + Counter(self.engine.state.counts)
        return dict(sorted(c.items()))

    def _now_flags(self):
        now = self._raw_t if self._raw_t is not None else 0.0
        out = {k for k, t in self._flags.items() if now - t <= 2.0}
        s = self.engine.state if self.engine is not None else None
        if s is not None:
            out |= {k for k, t in s.flags.items() if now - t <= 2.0}
            if s.stated_heading_std() > np.radians(45.0):
                out.add("heading_unknown")
        if self._imu_lost:
            out.add("imu_silent")
        if self.status == "orienting" and self._north_std() > np.radians(45.0):
            out.add("heading_unknown")
        if self.hard_iron is not None and self.hard_iron.settled_at is None:
            out.add("mag_not_calibrated_yet")
        return tuple(sorted(out))

    # ------------------------------------------------------------------ IMU
    def add_imu(self, t: float, gyro: Sequence[float], accel: Sequence[float]) -> str:
        """One IMU sample: time (s), gyro and accel (three numbers each, in the units and
        axes your IMU declares). Returns "used", or the flag that says why not. Times must not
        go backwards: that raises `TimeOrderError`, because it means the stream is broken."""
        t, gyro, accel = number(t), triple(gyro), triple(accel)
        if t is None or gyro is None or accel is None:
            return self._drop("imu_invalid_sample")
        g, a = self.imu.gyro_si(gyro), self.imu.accel_si(accel)
        if np.abs(g).max() > MOST["gyro"] or np.abs(a).max() > MOST["accel"]:
            return self._drop("imu_invalid_sample")
        if not self._clock("imu").fits(t, self._raw_t, confirm=True):
            return self._drop("imu_time_jump")
        if self._raw_t is not None:
            if t < self._raw_t:
                raise TimeOrderError(
                    f"IMU time went backwards: {t:.6f} s after {self._raw_t:.6f} s. Sort the "
                    "file by time, or, if the device restarted, start a new Tracker.")
            if t == self._raw_t:
                return self._drop("imu_repeated_time")
        if self.status == "waiting_imu":
            self.status = "aligning"
        if self._raw_t is not None:
            self._dts.append(t - self._raw_t)
        self._raw_t = t
        tag = self._clipped(g, a)
        if self._record is not None:
            self._record.append((t, g, a, self._mag_now))
        if self.conditioner is None:
            self._sample(t, g, a, tag, 0)
        else:
            for row in self.conditioner.push(t, g, a, tag):
                self._sample(*row)
        return "used"

    def finish(self) -> None:
        """Call once at the end of a recording, so samples still held by the conditioning
        stage are used."""
        if self.conditioner is not None:
            for row in self.conditioner.flush():
                self._sample(*row)

    def _clipped(self, g, a):
        gr, ar = self.imu.gyro_range_rads, self.imu.accel_range_ms2
        hit = ((gr is not None and np.abs(g).max() >= 0.995 * gr)
               or (ar is not None and np.abs(a).max() >= 0.995 * ar))
        if hit:
            self._flag("imu_clipped")
        return bool(hit)

    def _sample(self, t, g, a, clipped, health):
        self._use_sample(t, g, a, clipped, health)
        if self.on_sample is not None:
            self.on_sample(self)

    def _use_sample(self, t, g, a, clipped, health):
        if health & COND.HEALTH_IMPULSE:
            self.counts["spikes_cleaned"] += 1
        if health & CLIPPED:
            clipped = bool(health & BAD_SAMPLE)
        if self._t is not None:
            dt = t - self._t
            if dt > self.tuning.max_gap_s:
                self._flag("restarted_after_imu_gap")
                self._restart()
        last, last_g = self._t, self._recent[-1][1] if self._recent else None
        self._t = t
        self._recent.append((t, g, a))
        while self._recent[0][0] < t - 1.2:
            self._recent.popleft()
        if self.status not in ("waiting_gps", "tracking", "coasting", "orienting"):
            self._align.append((t, g, a))
            self._try_align()
            return
        q_att = q_vel = 0.0
        dt = t - last
        typical = self._typical_dt()
        if dt > max(5.0 * typical, 0.1):
            # nothing was measured in the hole: allow for the turning and pushing this
            # platform may have done in it
            self._flag("imu_gap")
            q_att, q_vel = self.plat["gap_rate_rads"] ** 2 * dt, self.plat["gap_accel_ms2"] ** 2 * dt
        if clipped:
            q_att += (0.25 * (self.imu.gyro_range_rads or 0.0)) ** 2 * dt
            q_vel += (0.25 * (self.imu.accel_range_ms2 or 0.0)) ** 2 * dt
        if self.status == "orienting":
            if self.gyro_bias == "still" and self._due("still", t, 0.2):
                still, gm, _, _ = self._is_still()
                if still and np.abs(gm - self._bias).max() < np.radians(0.3):
                    self._bias = self._bias + 0.1 * (gm - self._bias)
                    self.counts["gyro_bias_updated_at_rest"] += 1
            while self._mag_wait and self._mag_wait[0][0] <= t + E.EPS:
                self._use_orient_mag(*self._mag_wait.pop(0))
            # a sample is the turn rate AT its time: over the step, the mean of both ends. At 70
            # samples a second and fast turning the last one alone is a degree or more off
            middle = g if clipped or last_g is None else 0.5 * (g + last_g)
            self.orient.step(middle - self._bias, a, dt, q_att)
            return
        if self.options.walking and self.status in ("tracking", "coasting"):
            epoch = self._last.get("yaw_epoch", t)
            if t >= epoch:
                self.engine.add(E.obs(E.REBASE, epoch, None))
                self._last["yaw_epoch"] = epoch + W.WINDOW_S
        self.engine.step(t, g, a, q_att, q_vel)
        if self.status == "waiting_gps":
            if self._due("speed_prior", t, 1.0):
                self.engine.add(E.obs(E.SPEED_PRIOR, t, self.plat["top_speed_ms"]))
            self._start_if_ready()
            return
        if self.use_still and self._due("still", t, 0.2):
            quiet, mean, _, _ = self._is_still()
            if quiet:
                self.engine.add(E.obs(E.STILL, t, self._last.get("active")))
            elif mean is not None:
                self._last["active"] = t
            else:
                self._last.pop("active", None)
        if self.rolling and self._due("rolling", t, 0.2):
            self.engine.add(E.obs(E.ROLLING, t, (g, 0.2)))
        if self.windows is not None:
            self.windows.step(t)

    def _due(self, name, t, every_s):
        if name in self._last and 0 <= t - self._last[name] < every_s - 1e-6:
            return False
        self._last[name] = t
        return True

    def _restart(self):
        """After a long hole in the IMU data. Fixes that came during the hole are kept."""
        if self.engine is not None:
            self._used.update(self._filter_sensors())
            self._old_counts += Counter(self.engine.state.counts)
            self._early += [o.payload.source for o in self.engine.pending if o.sensor_id == E.GPS]
        self.engine = None
        if self.windows is not None:
            self.windows.restart(None)
        self.status = "aligning"
        self._align = []
        self._recent.clear()
        self._last.clear()
        self._startup_course_t = None

    def _filter_sensors(self):
        """Measurement sources applied in this session, after any rewinds."""
        used = self._used.copy()
        if self._t is not None:
            used.add("imu")
        if self.engine is not None:
            s = self.engine.state
            if s.fix_used_t is not None:
                used.add("gps")
            if s.mag_ready:
                used.add("mag")
            if s.baro_used:
                used.add("baro")
            if self.wheel is not None and s.counts.get("window_used"):
                used.add("wheel")
        return tuple(name for name in ("imu", "gps", "mag", "baro", "wheel") if name in used)

    # ------------------------------------------------------------------ start
    def _is_still(self, window_s=0.5):
        """(still?, mean gyro, gyro spread, mean accel) over the last `window_s`."""
        rows = [r for r in self._recent if r[0] >= self._t - window_s - 1e-9]
        if len(rows) < 5 or rows[-1][0] - rows[0][0] < 0.8 * window_s:
            return False, None, None, None
        g = np.array([r[1] for r in rows])
        a = np.array([r[2] for r in rows])
        gm, gs, am, as_ = g.mean(0), g.std(0), a.mean(0), a.std(0)
        # white noise of this sensor at this rate, so a noisy part can still be "still"
        fs = (len(rows) - 1) / (rows[-1][0] - rows[0][0])
        ng = U.white_sample_sigma(U.dps_to_radps(self.imu.gyro_noise), fs)
        na = U.white_sample_sigma(U.ug_to_ms2(self.imu.accel_noise), fs)
        still = (gs.max() < np.radians(self.tuning.still_gyro_dps) + 2 * ng
                 and as_.max() < self.tuning.still_accel_ms2 + 2 * na
                 and np.abs(gm).max() < U.dps_to_radps(3 * self.imu.gyro_bias)
                 and abs(np.linalg.norm(am) - U.G0) < 0.5)
        return bool(still), gm, gs, am

    def _try_align(self):
        t, t0 = self._t, self._align[0][0]
        if t - t0 < self.tuning.align_s:
            return
        still, gm, gs, am = self._is_still(self.tuning.align_s)
        if not still and t - t0 < self.tuning.align_timeout_s:
            return
        if not still:
            rows = np.array([r[2] for r in self._align if r[0] >= t - self.tuning.align_s])
            am = rows.mean(0)
        if not 0.3 * U.G0 < np.linalg.norm(am) < 3.0 * U.G0:
            raise NvmtError(
                f"At the start the accelerometer averages {np.linalg.norm(am):.2f} m/s^2, but "
                "it should feel gravity, about 9.8. Check accel_unit (g or m/s^2?), and that "
                "the data includes gravity. `nvmt check` finds which it is.")
        q = init_attitude_ned(am)
        use_bias = still and self.gyro_bias == "still"
        bias = gm if use_bias else np.zeros(3)
        if still and not use_bias:
            P_bg = float(U.dps_to_radps(self.imu.gyro_bias)) ** 2
            tilt = np.hypot(np.radians(2.0), self.imu.accel_bias * 1e-3)
        elif still:
            P_bg = np.maximum(gs, np.radians(0.05)) ** 2
            tilt = np.hypot(np.radians(2.0), self.imu.accel_bias * 1e-3)
        else:
            self._flag("aligned_while_moving")
            P_bg = max(self.ekf.P0_bg, float(U.dps_to_radps(self.imu.gyro_bias)) ** 2)
            tilt = np.sqrt(self.ekf.P0_att)
        self._align_still = still
        self._align = []
        if self.orient is not None:
            self._bias = bias
            self.orient.start(am, np.sqrt(np.max(P_bg)))
            self.status = "orienting"
            return
        s = E.start_state(t, q, E.tilt_heading_cov(q, tilt, UNKNOWN_HEADING_STD), bg=bias,
                          P_bg=P_bg, P_ba=self.ekf.P0_ba, P_bp=self.ekf.P0_baro_bias)
        if self.ekf.slow_gps_s:
            s.slow_C, s.slow_P = np.zeros((E.N_SLOW, 3)), np.zeros((E.N_SLOW, E.N_SLOW))
        if self.rolling:
            s.mount = E.unknown_mount(np.radians(self.plat["course_std_deg"]))
        self.engine = E.Engine(self.ekf, s, self.options)
        if self.windows is not None:
            self.windows.restart(self.engine)
        self.status = "waiting_gps"
        self._start_if_ready()

    def start_at(self, lat: float, lon: float, std_m: float, alt: Optional[float] = None,
                 alt_std_m: Optional[float] = None, heading_deg: Optional[float] = None,
                 heading_std_deg: Optional[float] = None) -> None:
        """Start from a position you already know (the last one saved, a Wi-Fi position, a
        parking space) instead of waiting for GPS. Call it before the first fix.

        std_m is how far it may be off, metres (1 sigma), and must be given: a starting
        position that claims to be better than it is makes the filter refuse good GPS fixes
        (Chapter 12). nvmt never believes better than 1 m. heading_deg is the DEVICE heading,
        clockwise from North, and needs heading_std_deg. The status is "coasting" until GPS
        confirms it."""
        if self.gps is None:
            raise ConfigError("A starting position needs a tracker with gps.")
        if self.status in ("tracking", "coasting"):
            raise NvmtError("The track has already started.")
        check_start(lat, lon, std_m, alt, alt_std_m, heading_deg, heading_std_deg)
        h = max(float(std_m), 1.0)
        v = E.NO_HEIGHT_STD if alt is None else max(alt_std_m or 2.0 * h, 2.0)
        heading = None if heading_deg is None else (np.radians(heading_deg),
                                                    np.radians(max(heading_std_deg, 1.0)))
        self._early = [f for f in self._early if f.t is not None]       # the last one given counts
        self._early.append(_Fix(None, float(lat), float(lon), None if alt is None else float(alt),
                                np.array([h, h, v]), heading=heading))
        if self.status == "waiting_gps":
            self._start_if_ready()

    def _start_if_ready(self):
        """Start the track on the best fix that has been measured by now."""
        now = self.engine.t
        ready = [f for f in self._early if f.t is None or f.t <= now + E.EPS]
        if not ready:
            return
        later = [f for f in self._early if f not in ready]
        fresh = [f for f in ready if f.t is None or f.t >= now - self.tuning.history_s]
        for _ in range(len(ready) - len(fresh)):
            self._flag("gps_too_old")
        self._early = later
        # A fix received on time can expire while we align. Its timestamp
        # still describes the receiver cadence, even though the observation
        # cannot initialize position or speed. Never use late drops for this.
        if not fresh:
            self._startup_course_t = max((f.t for f in ready if f.course_speed is not None),
                                         default=self._startup_course_t)
            return
        best = max((f for f in fresh if f.t is not None), key=lambda f: f.t, default=None)
        given = next((f for f in fresh if f.t is None), None)
        if best is None or (given is not None and given.std[0] < best.std[0]):
            best = given
        # Alignment may have buffered several fixes on the same slope. Use the
        # preceding measurement, independent of the order in which they arrived.
        if best.course_speed is not None:
            prev = max((f.t for f in ready if f.course_speed is not None and f.t < best.t),
                       default=self._startup_course_t)
            if prev is not None and prev < best.t:
                std = best.vel_std.copy()
                std[2] = level_ground_std(best.course_speed, best.t - prev, self.plat)
                best = replace(best, vel_std=std)
        heading = None if given is None else given.heading
        self._first_fix(replace(best, t=now if best.t is None else best.t, heading=heading), best is given)
        if best is given:
            self._flag("started_from_given_position")
        self._early = []
        for f in later:
            self._add_fix(f)

    def _first_fix(self, raw: _Fix, given=False):
        """Start the track on this fix, moved forward to now at its own speed. given: it is a
        starting position, not a fix, so GPS has confirmed nothing yet."""
        if self.origin is None:
            alt = 0.0 if raw.alt is None else raw.alt
            self.origin = (raw.lat, raw.lon, alt)
            self._C_ne = _ecef_to_ned_rotation(raw.lat, raw.lon)
            self._origin_ecef = geodetic_to_ecef(raw.lat, raw.lon, alt)
        fix = self._ned(raw)
        s = self.engine.state.copy()
        age = max(0.0, s.t - fix.t)
        std = np.minimum(fix.pos_std, [np.inf, np.inf, E.UNKNOWN_HEIGHT_STD])
        moved = GpsFix(fix.t, fix.pos_ned + (0 if fix.vel_ned is None else fix.vel_ned * age),
                       std, fix.vel_ned, None if fix.vel_ned is None else
                       np.hypot(fix.vel_std, self.plat["gap_accel_ms2"] * age))     # it may have sped up or turned since
        unknown = self.plat["gap_accel_ms2"] * age ** 2 / 2
        if fix.vel_ned is None:
            unknown += self.plat["top_speed_ms"] * age
        # the heading first: it decides on which side of the antenna the IMU sits
        if raw.heading is not None:
            x = rotmat(s.x[2])[:, 0]
            E.set_heading(s, raw.heading[0] - np.arctan2(x[1], x[0]), raw.heading[1])
            s.moved = s.north = True
        elif self.options.course_heading:
            E.heading_from_course(s, moved, self.options.course_min_ms, self.options.course_std_rad)
        E.move_to_fix(s, moved, self.ekf.lever_arm, unknown, self.plat["top_speed_ms"])
        if raw.course_speed is not None:
            s.level_t = fix.t
        if given:
            s.fix_t = s.fix_used_t = None
        elif raw.decision is not None:
            raw.decision.applied = raw.decision.initializes = True
        if self.options.gap_direction is not None:
            self.options.gap_direction(s)
        self.started = s
        self.engine.restart(s)
        if self.windows is not None:
            self.windows.restart(self.engine)
        self.status = "tracking"

    def _ned(self, raw: _Fix) -> GpsFix:
        """A fix in metres from the origin: the arithmetic of `sim.tracker.geodetic_to_ned`,
        with the origin's matrices kept."""
        alt = self.origin[2] if raw.alt is None else raw.alt
        pos = (geodetic_to_ecef(raw.lat, raw.lon, alt) - self._origin_ecef) @ self._C_ne.T
        fix = GpsFix(raw.t, pos, raw.std, raw.vel, raw.vel_std)
        fix.source = raw
        return fix

    # ------------------------------------------------------------------ GPS
    def add_gps(self, t: float, lat: float, lon: float, alt: Optional[float] = None,
                h_acc: Optional[float] = None, v_acc: Optional[float] = None,
                speed: Optional[float] = None, course: Optional[float] = None,
                speed_acc: Optional[float] = None,
                vel_ned: Optional[Sequence[float]] = None) -> str:
        """One GPS fix, in any order, late or not.

        t is when the fix was MEASURED (s, IMU clock). lat, lon in degrees; alt in metres;
        h_acc, v_acc 1-sigma horizontal and vertical error, metres; speed m/s and course
        (deg clockwise from North), or vel_ned (three numbers, m/s); speed_acc m/s.
        Negative speed or course means "not known", as phones report it.

        Returns what happened: "used", "queued" (measured later than the newest IMU
        sample, or the track has not started), "too_old" (older than tuning.history_s),
        "before_start" (measured before the track began), or the name of the flag that explains why not. A fix that is
        "used" can still be refused as an outlier: watch the flag "gps_outlier_refused"."""
        if self.gps is None:
            raise ConfigError("This Tracker was made without gps=nvmt.GPS(...): it gives the "
                              "attitude only.")
        lat, lon, h_acc, v_acc, t = map(number, (lat, lon, h_acc, v_acc, t))
        decision = None
        if self._record is not None or self.seen is not None:
            decision = _FixDecision(None if t is None else t - self.gps.delay_s)
            if self._record is not None:
                self._record_fix.append(decision)
        alt, course, speed_acc = number(alt, MOST["height"]), number(course), number(speed_acc)
        if speed is not None and number(speed, MOST["speed"]) is None and number(speed) is not None:
            self._flag("gps_velocity_invalid")
        speed = number(speed, MOST["speed"])
        if t is None or lat is None or lon is None:
            return self._drop("gps_invalid")
        if not on_earth(lat, lon):
            return self._drop("gps_not_on_earth")
        why = self._refuse("gps", t, confirm=self.imu is None)     # its own clock without an IMU
        if why:
            return why
        self._heard(t)
        gps = self.gps
        h = gps.position_std_m if h_acc is None or h_acc <= 0 else h_acc
        if h > gps.max_horizontal_accuracy_m:
            return self._drop("gps_poor_accuracy")
        v = 2.0 * h if v_acc is None or v_acc <= 0 else v_acc
        # Receivers are too sure of themselves: the book never believes better than 1 m,
        # 2 m and 0.3 m/s (dataset_groundwork.py), unless you declare a better receiver.
        std = np.array([max(h, min(1.0, gps.position_std_m))] * 2
                       + [max(v, min(2.0, 2 * gps.position_std_m))])
        if alt is None:
            self._flag("gps_no_altitude")
            std[2] = E.NO_HEIGHT_STD
        vel, vel_std = self._velocity(speed, course, speed_acc, vel_ned)
        when = self._when(t - gps.delay_s)
        if when is None:
            return self._drop("gps_late_dropped")
        if decision is not None:
            decision.t = when
        horizontal = vel_ned is None and vel is not None and course is not None and course >= 0
        raw = _Fix(when, lat, lon, alt, std, vel, vel_std, course_speed=speed if horizontal else None,
                   assumed=h_acc is None or h_acc <= 0, decision=decision)
        out = self._add_fix(raw)
        if out in ("used", "queued"):
            self._clock("gps").note(t, self._raw_t)
            if self.seen is not None:
                self.seen.append(raw)
        return out

    def _when(self, t):
        """The time to use a measurement at, by the `late_data` rule; None: do not use it."""
        now = self._raw_t
        if self.late_data == "rewind" or now is None:
            return t
        step = float(np.median(self._dts)) if len(self._dts) else 0.0
        if t >= now - max(0.05, 2.0 * step):
            return t
        return now if self.late_data == "ignore_delay" else None

    def _add_fix(self, raw: _Fix):
        if self.engine is None or self.status == "waiting_gps":
            now = self._raw_t
            if now is not None and raw.t < now - self.tuning.history_s:
                return self._drop("gps_too_old")
            self._early.append(raw)
            if len(self._early) > E.MAX_PENDING:
                del self._early[0]
                self._flag("queue_full")
            if self.engine is not None and raw.t <= self.engine.t + E.EPS:
                self._start_if_ready()
                return "used"
            return "queued"
        if raw.t > self._raw_t + 10.0:
            self._flag("gps_ahead_of_imu")
        out = self.engine.add(E.obs(E.GPS, raw.t, self._ned(raw), self._raw_t))
        if out not in ("used", "queued"):
            self._flag("gps_" + out)
        return out

    def _velocity(self, speed, course, speed_acc, vel_ned):
        gps = self.gps
        s = gps.velocity_std_ms if speed_acc is None or speed_acc <= 0 else speed_acc
        s = max(s, min(0.3, gps.velocity_std_ms))
        if vel_ned is not None:
            v = triple(vel_ned)                      # a copy: callers reuse their buffers
            if v is not None and np.abs(v).max() <= MOST["speed"]:
                return v, np.full(3, s)
            self._flag("gps_velocity_invalid")
            return None, None
        if speed is None or speed < 0:
            return None, None
        if course is None or course < 0:
            if speed > 1.0:
                self._flag("gps_speed_without_course")
                return None, None
            return np.zeros(3), np.array([np.hypot(s, speed)] * 2 + [self.plat["vertical_std_ms"]])
        up = level_ground_std(speed, np.inf, self.plat)
        c = np.radians(course)
        return np.array([speed * np.cos(c), speed * np.sin(c), 0.0]), np.array([s, s, up])

    def add_satellites(self, t, sat_ecef_m, pseudorange_m, cn0_dbhz=None) -> str:
        """Raw satellite ranges instead of a ready fix: bad satellites are found and left
        out (`nvmt.stages.fix_from_satellites` states the units), then used as `add_gps`."""
        from .stages import fix_from_satellites
        near = None
        if self.status in ("tracking", "coasting"):
            st = self.state
            near = (st.lat, st.lon, st.alt)
        fix = fix_from_satellites(sat_ecef_m, pseudorange_m, cn0_dbhz, near, self.satellites)
        if fix is None:
            return self._drop("satellites_no_fix")
        lat, lon, alt, h, v, res = fix
        if res.n_excluded:
            self._flag("satellite_left_out")
        return self.add_gps(t, lat, lon, alt, h_acc=h, v_acc=v)

    # ------------------------------------------------------------------ other sensors
    def add_mag(self, t: float, xyz: Sequence[float]) -> str:
        """One magnetometer sample (three numbers, the unit your Magnetometer declares)."""
        if self.mag is None:
            raise ConfigError("This Tracker was made without mag=nvmt.Magnetometer(...).")
        t, xyz = number(t), triple(xyz)
        if t is None or xyz is None:
            return self._drop("mag_invalid")
        m = self.mag.field_frd(xyz, self.imu)
        size = float(np.linalg.norm(m))
        # a zero field has no direction; a real one is 25 to 65 micro-tesla
        if not 1e-6 <= size <= MOST["field"]:
            return self._drop("mag_invalid")
        why = self._refuse("mag", t)
        if why:
            return why
        self._heard(t)
        # A sample rejected on time must not train the online calibration,
        # set the relative field scale or become the next IMU sample's field.
        if self.status == "orienting" and t < self._t - 0.2:
            return self._drop("mag_too_old")
        when = t
        if self.status in ("tracking", "coasting"):
            when = self._when(t)
            if when is None:
                return self._drop("mag_late_dropped")
            if when < self.engine.t - self.tuning.history_s - E.EPS:
                return "too_old"
            if when < self.engine.start_t - E.EPS:
                return "before_start"
        out = self._take_mag(when, m, size)
        if not out.startswith(("mag_disturbed", "mag_too_old", "mag_invalid", "mag_late")):     # it was used
            self._clock("mag").note(t, self._raw_t)
        return out

    def _take_mag(self, t, m, size):
        if self.mag.unit == "relative":                   # bring it to about micro-tesla size
            if self._mag_scale is None:
                self._mag_scale = 50.0 / size
            m = m * self._mag_scale
        self._mag_now = m
        if self.hard_iron is not None:
            if not self.hard_iron.push(t, m):
                return ("mag_not_calibrated_yet" if self.hard_iron.settled_at is None
                        else self._drop("mag_disturbed"))
            m = m - self.hard_iron.offset
        size = float(np.linalg.norm(m))
        if size < 1e-6:
            return self._drop("mag_invalid")
        if self.orient is not None:
            return self._orient_mag(t, m)
        if self.status not in ("tracking", "coasting"):
            return "waiting_for_gps"
        if self._field is None:
            self._earth_field(t)
        F, dip, decl = self._field
        known_size = self.mag.unit != "relative" or self.hard_iron
        want = self.hard_iron.radius if self.mag.unit == "relative" and self.hard_iron else F
        if self.mag_gate and known_size and abs(size / want - 1) > MAG_SIZE_TOLERANCE:
            return self._drop("mag_disturbed")
        std = np.hypot(np.radians(self.tuning.mag_std_deg), self.mag.noise_ut / (F * np.cos(dip)))
        most = MAG_DIP_TOLERANCE if self.mag_gate else np.inf
        before = self.engine.state.counts.get("mag_disturbed", 0)
        out = self.engine.add(E.obs(E.MAG, t, (m, decl, std, (dip, most)), self._raw_t))
        if out == "used" and self.engine.state.counts.get("mag_disturbed", 0) > before:
            return "mag_disturbed"
        return out

    def _orient_mag(self, t, m):
        if self.status != "orienting":
            return "waiting_for_imu"
        if t > self._t + max(0.05, 1.5 * self._typical_dt()):      # not due yet
            self._mag_wait.append((t, m))
            self._mag_wait.sort(key=lambda x: x[0])
            if len(self._mag_wait) > E.MAX_PENDING:
                del self._mag_wait[0]
                self._flag("queue_full")
            return "queued"
        return self._use_orient_mag(t, m)

    def _use_orient_mag(self, t, m):
        if not self.orient.check(t, m):
            return self._drop("mag_disturbed")
        self.orient.add_mag(t, m)
        self._used.add("mag")
        return "used"

    def _earth_field(self, t):
        """Expected field here from the World Magnetic Model, looked up once."""
        from sim.wmm import field_at
        if 1e9 < t < 4e9:                        # seconds since 1970, years 2001 to 2096
            date = _dt.datetime.fromtimestamp(t, _dt.timezone.utc).date()
        else:
            date = _dt.date.today()
            self._flag("compass_model_uses_todays_date")
        f = field_at(self.origin[0], self.origin[1], self.origin[2] / 1000.0, date=date,
                     auto_epoch=True)
        self._field = (f["F_uT"], np.radians(f["inclination_deg"]), np.radians(f["declination_deg"]))

    def add_baro(self, t: float, value: float) -> str:
        """One barometer sample: pressure, or metres, as your Barometer declares."""
        if self.baro is None:
            raise ConfigError("This Tracker was made without baro=nvmt.Barometer(...).")
        t, x = number(t), number(value)
        if t is None or x is None:
            return self._drop("baro_invalid")
        if self.baro.unit != "m":
            pa = x * (100.0 if self.baro.unit == "hPa" else 1.0)
            if not 30000.0 < pa < 110000.0:
                return self._drop("baro_out_of_range")
            x = float(pressure_to_height_m(pa))
        elif abs(x) > MOST["height"]:
            return self._drop("baro_out_of_range")
        why = self._refuse("baro", t)
        if why:
            return why
        self._heard(t)
        given, t = t, self._when(t)
        if t is None:
            return self._drop("baro_late_dropped")
        if self.status in ("tracking", "coasting"):
            if t < self.engine.t - self.tuning.history_s - E.EPS:
                return "too_old"
            if t < self.engine.start_t - E.EPS:
                return "before_start"
        self._clock("baro").note(given, self._raw_t)
        if self._height0 is None:
            self._height0 = x
        if self.status not in ("tracking", "coasting"):
            return "waiting_for_gps"
        return self.engine.add(E.obs(E.BARO, t, (x - self._height0, self.baro.noise_m),
                                     self._raw_t))

    def add_wheel_speed(self, t: float, speed: float) -> str:
        """One wheel or CAN speed sample, in the unit your WheelSpeed declares."""
        if self.wheel is None:
            raise ConfigError("This Tracker was made without wheel=nvmt.WheelSpeed(...).")
        t, speed = number(t), number(speed, MOST["speed"])
        if t is None or speed is None:
            return self._drop("wheel_invalid")
        why = self._refuse("wheel", t)
        if why:
            return why
        self._heard(t)
        given, t = t, self._when(t)
        if t is None:
            return self._drop("wheel_late_dropped")
        if self._raw_t is not None and t - self.wheel.lag_s < self._raw_t - self.tuning.history_s - E.EPS:
            return self._drop("wheel_too_old")
        self._clock("wheel").note(given, self._raw_t)
        self.windows.add_speed(t, speed / (3.6 if self.wheel.unit == "km/h" else 1.0))
        return "queued"

    # ------------------------------------------------------------------ output
    @property
    def state(self) -> State:
        """The newest answer. Cheap to read; nothing changes by reading it."""
        s = self._state()
        if self._imu_lost:
            s.status = "imu_lost"
        return s

    def _state(self) -> State:
        if self.status == "orienting":
            return self._attitude_state()
        if self.engine is None:
            return State(self._t, self.status, flags=self._now_flags())
        s = self.engine.state
        roll, pitch, heading = angles_deg(s.x[2])
        out = State(s.t, self.status, roll_deg=roll, pitch_deg=pitch, heading_deg=heading,
                    heading_std_deg=float(np.degrees(s.stated_heading_std())),
                    flags=self._now_flags())
        if self.status in ("tracking", "coasting"):
            lat, lon, alt = ned_to_geodetic(s.x[0], *self.origin)
            v = s.x[1]
            out.lat, out.lon, out.alt = float(lat), float(lon), float(alt)
            out.position_ned, out.velocity_ned = s.x[0].copy(), v.copy()
            out.speed = float(np.hypot(v[0], v[1]))
            if out.speed >= 0.3:
                out.course_deg = float(np.degrees(np.arctan2(v[1], v[0])) % 360.0)
            out.position_std_m = np.sqrt(np.maximum(np.diag(s.P)[:3], 0.0))
            out.gps_age_s = None if s.fix_used_t is None else float(s.t - s.fix_used_t)
        return out

    def _north_std(self):
        o = self.orient
        return min(o.drift_std, UNKNOWN_HEADING_STD) if o.north else UNKNOWN_HEADING_STD

    def _attitude_state(self) -> State:
        o = self.orient
        roll, pitch, heading = angles_deg(o.quat_ned)
        ref = "start"
        if o.north:
            decl = self.mag.declination_deg
            heading = (heading + (decl or 0.0)) % 360.0
            ref = "magnetic north" if decl is None else "north"
        return State(self._t, self.status, roll_deg=roll, pitch_deg=pitch, heading_deg=heading,
                     heading_std_deg=float(np.degrees(self._north_std())), flags=self._now_flags(),
                     heading_from=ref,
                     heading_drift_deg=float(np.degrees(min(o.drift_std, UNKNOWN_HEADING_STD))))

    def predict(self, seconds=1.0) -> Prediction:
        """Where you will be in `seconds` (a number or a rising list). The model is the
        setting `forecast`; the default holds the present speed and direction, which the book
        found best or tied against every fancier one."""
        from .forecast import forecast
        if self.status == "orienting":
            raise NvmtError("This tracker has no GPS, so it knows the attitude but no position: "
                            "there is nothing to predict.")
        if self.status not in ("tracking", "coasting"):
            raise NvmtError(f"Nothing to predict from yet: status is {self.status!r}.")
        return forecast(self, np.atleast_1d(np.asarray(seconds, float)))

    def system(self):
        """What is switched on, stage by stage. Print it."""
        from .system import describe
        return describe(self)

    def health(self) -> dict:
        """Plain numbers about how well the tracker is doing. No location in it.

        With GPS and record=True, gps_counts splits offered fixes into applied
        (including initialization and recovery), rejected and still pending.
        A rewind can change these decisions.
        """
        from .system import health
        return health(self)

    def session_record(self) -> dict:
        """The book's end-of-session health record (`sim.telemetry`): quality numbers only,
        no position and no time of day. Needs `Tracker(..., record=True)`.

        posfix_reject_rate uses all decided GPS receipts, including input drops.
        It is absent if no fix was decided. coast_fraction uses the final replay
        history and two receiver intervals of grace. Without GPS configured,
        both fields are absent. See health() for the unquantized GPS counts.
        """
        from .system import session_record
        return session_record(self)


def check_start(lat, lon, std_m, alt=None, alt_std_m=None, heading_deg=None, heading_std_deg=None):
    """Refuse a starting position that is not one."""
    for name, x in (("std_m", std_m), ("alt_std_m", alt_std_m), ("heading_std_deg", heading_std_deg)):
        if x is not None and not (number(x) is not None and float(x) > 0):
            raise ConfigError(f"start: {name} must be a number above zero, got {x!r}.")
    for name, x in (("alt", alt), ("heading_deg", heading_deg)):
        if x is not None and number(x, MOST["height"]) is None:
            raise ConfigError(f"start: {name} must be a number, got {x!r}.")
    if std_m is None or number(lat) is None or number(lon) is None or not on_earth(float(lat), float(lon)):
        raise ConfigError("start needs lat and lon in degrees, and std_m in metres.")
    if (heading_deg is None) != (heading_std_deg is None):
        raise ConfigError("start: give heading_deg and heading_std_deg together.")


CHECKS = {"mask": "use_mask", "weights": "use_weighting", "raim": "use_raim",
          "robust": "use_huber", "hdop_gate": "use_dop_gate"}


def satellite_checks(wanted: Optional[dict]):
    """The settings of `sim.gnss_conditioning` from {"mask": ..., "weights": ..., "raim": ...,
    "robust": ..., "hdop_gate": ...}; every check is on unless switched off."""
    from sim.gnss_conditioning import GNSSConditioningConfig
    if not isinstance(wanted or {}, dict):
        raise ConfigError(f"satellites: expected settings under it, got {wanted!r}.")
    for k, v in (wanted or {}).items():
        if k not in CHECKS or not isinstance(v, bool):
            raise ConfigError(f"satellites: {k}={v!r}. Use true or false for: {', '.join(CHECKS)}.")
    return GNSSConditioningConfig(**{CHECKS[k]: v for k, v in (wanted or {}).items()})


def angles_deg(q):
    """(roll, pitch, heading) in degrees. Heading loses its meaning when the Forward axis
    points straight up or down, like a phone held upright."""
    R = rotmat(q)
    return (float(np.degrees(np.arctan2(R[2, 1], R[2, 2]))),
            float(-np.degrees(np.arcsin(np.clip(R[2, 0], -1.0, 1.0)))),
            float(np.degrees(np.arctan2(R[1, 0], R[0, 0])) % 360.0))

def level_ground_std(speed, since, plat):
    """How sure it is that the height does not change, m/s, for a fix that has only speed and course. Roads
    are not level, and a slope lasts for hundreds of metres: the next fix, a fifth of a second later, is on
    the same slope and no second witness that there is none. So with fixes `since` seconds apart the variance
    of one slope counts 2 * (how long it lasts) / since times. Called fresh each time, "level" turned the
    sensor's pitch by the slope (5 % is 0.5 m/s^2 of made-up push)."""
    far = 2.0 * plat["slope_m"] / max(since, 1e-3)
    return float(np.sqrt(plat["vertical_std_ms"] ** 2 + plat["slope"] ** 2 * speed * max(speed, far)))
