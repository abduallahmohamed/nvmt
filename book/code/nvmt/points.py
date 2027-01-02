"""Tracking from fixes alone, without an IMU: a motion model carries the track between them.

    tracker = nvmt.FixTracker(nvmt.GPS(), platform="car", motion_model="cv")
    tracker.add_gps(t, lat, lon, alt, h_acc=4.0, speed=12.0, course=80.0)
    tracker.advance(now)                # the state at `now`, with or without a newer fix
    print(tracker.state)

The models are `sim.motion` and the filter is `sim.imm.IMMBank` (Chapter 7), run one fix at a
time; one model is a bank of one. New here: late fixes are rewound, wild ones refused."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import fields
from typing import Optional, Union

import numpy as np

from sim import motion as M
from sim.imm import BankModel, IMMBank, transition_matrix
from sim.tracker import GpsFix, _ecef_to_ned_rotation, geodetic_to_ecef, ned_to_geodetic

from .errors import ConfigError, NvmtError
from .engine import NO_HEIGHT_STD, UNKNOWN_HEIGHT_STD
from .forecast import NAMES, make, model_settings
from .guard import MOST, number
from .options import choice
from .platforms import resolve
from .sensors import GPS, Steering, WheelSpeed
from .tracker import Prediction, State, Tracker, Tuning, _Fix, level_ground_std

DWELL_S = 8.0                           # 07_switching.py: how long a person keeps one way of moving
NOTHING = 1e8                           # variance of a reading that was not there


class LiveBank(IMMBank):
    """`IMMBank` that can stop after each measurement and go on later. `IMMBank.run` starts
    every model from one common state and returns only the mixture; here each model's own state
    is put back in before the mixing step and taken out after the update. Nothing else."""
    modes = None
    _left = 0

    def _combine(self, weights, xs, Ps):
        if self._left:                  # mixing step: go on from the stored states
            self._left -= 1
            if self.modes is not None:
                xs, Ps = self.modes
        else:                           # output step: the updated states
            self.after = (np.array(xs), np.array(Ps))
        return IMMBank._combine(weights, xs, Ps)

    def step(self, state, dt, z, H, R, dwell_s=DWELL_S):
        """One measurement `dt` seconds after `state` = (mode states, mode probabilities,
        mean, covariance); returns the same kind of state."""
        modes, mu, x, P = state
        n = len(self.models)
        self.pi = transition_matrix(n, dwell_s, max(dt, 1e-6)) if n > 1 else np.ones((1, 1))
        self.modes, self._left = modes, n
        r = self.run(np.array([0.0, dt]), z[None], H, R, x, P, mu0=mu)
        return self.after, r.mode_prob[0], r.x[0], r.P[0]


class _Driven:
    """`sim.motion.BicycleModel` fed with the recorded speed and steering angle, in short
    steps, over the time between two fixes."""
    n_state = 3

    def __init__(self, steering: Steering, wheel: WheelSpeed, speeds, angles):
        self.m = M.BicycleModel(wheelbase_m=steering.wheelbase_m, steering_ratio=steering.ratio)
        self.st, self.wheel, self.speeds, self.angles = steering, wheel, speeds, angles
        self.t = 0.0
        self.used = set()

    def speed(self, t):
        if self.speeds:
            self.used.add("wheel")
        ts, v = np.array(self.speeds).T if self.speeds else (np.zeros(1), np.zeros(1))
        return float(np.interp(t + self.wheel.lag_s, ts, v)) * self.wheel.scale

    def propagate(self, x, P, dt, u=None):
        # The controls stay fixed through all substeps of this propagation.
        if self.speeds:
            self.used.add("wheel")
            if self.angles:
                self.used.add("steering")
        a = np.array(self.angles).T if self.angles else (np.zeros(1), np.zeros(1))
        ts, v = np.array(self.speeds).T if self.speeds else (np.zeros(1), np.zeros(1))
        ts, v = np.ascontiguousarray(ts), np.ascontiguousarray(v)
        n = max(1, int(np.ceil(dt / 0.05)))
        t = self.t
        for _ in range(n):
            mid = t + dt / n / 2
            speed = float(np.interp(mid + self.wheel.lag_s, ts, v)) * self.wheel.scale
            x, P = self.m.propagate(x, P, dt / n, (speed, float(np.interp(mid, *a))))
            t += dt / n
        return x, P + np.diag([0.0, 0.0, np.radians(0.3) ** 2 * dt])


class FixTracker:
    """Tracks from GPS (or any other position source) without an IMU.

    gps            how good the fixes are
    platform       as `Tracker`
    motion_model   "cv", "ca", "singer", "ct", "stationary", "imm", or "bicycle" (a car with
                   wheel=... and steering=...)
    tuning         `Tuning` fields; gate_chi2, history_s, recover_after, recover_after_s,
                   coast_after_s and forecast_q are used here
    late_data      "rewind", "ignore_delay" or "drop"

    The state has no roll, pitch or device heading: only an IMU can give those. `course_deg` is
    the direction of travel."""
    imu = mag = baro = None

    def __init__(self, gps: GPS, platform: Union[str, dict] = "person", motion_model: str = "cv",
                 tuning: Optional[dict] = None, *, wheel: Optional[WheelSpeed] = None,
                 steering: Optional[Steering] = None, late_data: str = "rewind"):
        if not isinstance(gps, GPS):
            raise ConfigError("The first argument must be a GPS, for example nvmt.GPS().")
        self.kind = choice("motion_model", motion_model)
        self.late_data = choice("late_data", late_data)
        self.platform, self.plat = resolve(platform)
        known = [f.name for f in fields(Tuning)]
        for k in tuning or {}:
            if k not in known:
                raise ConfigError(f"tuning has no setting {k!r}. Known: {', '.join(known)}.")
        self.tuning = Tuning(**(tuning or {}))
        if motion_model == "bicycle" and (wheel is None or steering is None):
            raise ConfigError("motion_model bicycle needs wheel: and steering: sections.")
        self.gps, self.wheel, self.steering = gps, wheel, steering
        self.speeds, self.angles = [], []
        self.bank, self.H = self._make()
        self.up = LiveBank([BankModel("cv", M.cv_model(dim=1, q_accel=0.05), [0, 1])], np.ones((1, 1)), 2)
        self.past: list = []                     # (t, fix, state after it, height state, reject)
        self.origin = None
        self.counts: Counter = Counter()
        self._flags: dict = {}
        self._past_flags = []
        self._clocks: dict = {}
        self.now = None
        self.orient = self.engine = None
        self.on_sample = None

    def _make(self):
        kw = model_settings(self.plat)
        if self.tuning.forecast_q is not None:
            kw["cv"] = {"q_accel": self.tuning.forecast_q}
        k = self.kind
        H = np.zeros((4, 6 if k in ("ca", "singer") else 5))
        H[range(4), range(4)] = 1.0
        if k == "imm":                           # the bank of the book's 07_switching.py
            q = kw["cv"]["q_accel"]
            models = [
                BankModel("stationary", M.stationary_model(dim=2, q_pos=0.02), [0, 1]),
                BankModel("cv_slow", M.cv_model(dim=2, q_accel=0.25 * q), [0, 1, 2, 3]),
                BankModel("cv_agile", M.cv_model(dim=2, q_accel=4.0 * q), [0, 1, 2, 3]),
                BankModel("ct", M.CoordinatedTurnModel(q_omega=self.plat["turn_rate_q"], q_accel=q),
                          [0, 1, 2, 3, 4])]
        elif k == "bicycle":
            H = np.eye(3)
            models = [BankModel("bicycle", _Driven(self.steering, self.wheel, self.speeds, self.angles),
                                [0, 1, 2])]
        else:
            make_model = {"stationary": M.stationary_model, "cv": M.cv_model, "ca": M.ca_model,
                          "singer": M.singer_model}.get(k)
            model = (M.CoordinatedTurnModel(q_omega=kw["ct"]["q_omega"], q_accel=kw["ct"]["q_accel"])
                     if k == "ct" else make_model(dim=2, **kw[k]))
            models = [BankModel(k, model, range(model.n_state))]
        n = len(models)
        return LiveBank(models, np.eye(n), H.shape[1]), H

    # ------------------------------------------------------------------ input
    _flag = Tracker._flag
    _drop = Tracker._drop
    _clock = Tracker._clock
    _refuse = Tracker._refuse

    @property
    def _raw_t(self):
        return self.now

    @property
    def _t(self):
        return self.now

    _dts = ()
    _when = Tracker._when
    _velocity = Tracker._velocity
    add_gps = Tracker.add_gps
    _record = seen = None

    def _heard(self, t):
        """Only an IMU can fall silent."""

    _ned = Tracker._ned

    def add_wheel_speed(self, t: float, speed: float) -> str:
        """One wheel or CAN speed sample (motion_model bicycle)."""
        if self.wheel is None:
            raise ConfigError("This FixTracker was made without wheel=nvmt.WheelSpeed(...).")
        return self._input(self.speeds, t, speed, 1 / 3.6 if self.wheel.unit == "km/h" else 1.0, "wheel")

    def add_steering(self, t: float, angle: float) -> str:
        """One steering-wheel angle, in the unit and sign your Steering declares."""
        if self.steering is None:
            raise ConfigError("This FixTracker was made without steering=nvmt.Steering(...).")
        return self._input(self.angles, t, angle, self.steering.to_rad, "steering")

    def _input(self, store, t, x, scale, name):
        t, x = number(t), number(x, MOST["speed" if name == "wheel" else "angle"] / abs(scale))
        if t is None or x is None:
            return self._drop(name + "_invalid")
        why = self._refuse(name, t)
        if why:
            return why
        given, t = t, self._when(t)
        if t is None:
            return self._drop(name + "_late_dropped")
        lag = self.wheel.lag_s if name == "wheel" else 0.0
        if self.now is not None and t - lag < self.now - self.tuning.history_s - 1e-9:
            return self._drop(name + "_too_old")
        self._clock(name).note(given, self.now)
        j = bisect_right(store, (t, np.inf))
        # Linear interpolation changes the interval starting at the preceding sample.
        start = store[j - 1][0] - lag if j else -np.inf
        store.insert(j, (t, x * scale))
        if len(self.past) > 1 and start < self.past[-1][1].t:
            i = max(1, bisect_right([p[1].t for p in self.past], start))
            self._replay(i)
        while store[0][0] < store[-1][0] - self.tuning.history_s - 120.0:
            del store[0]
        return "queued"

    def _replay(self, i, insert=None):
        """Restore only filter decisions. Input drops are counted once at receipt."""
        decisions = ("gps_outlier_refused", "position_reset_to_gps")
        again = [p[1] for p in self.past[i:]]
        if again:
            for name, (count, stamp) in zip(decisions, self._past_flags[i]):
                if count:
                    self.counts[name] = count
                    self._flags[name] = stamp
                else:
                    self.counts.pop(name, None)
                    self._flags.pop(name, None)
            del self.past[i:]
            del self._past_flags[i:]
        if insert is not None:
            again.insert(0, insert)
        for fix in again:
            self._past_flags.append([(self.counts[k], self._flags.get(k)) for k in decisions])
            self.past.append(self._update(fix))

    def _add_fix(self, raw: _Fix) -> str:
        if self.now is not None and raw.t < self.now - self.tuning.history_s:
            return self._drop("gps_too_old")
        if self.origin is None:
            self.origin = (raw.lat, raw.lon, 0.0 if raw.alt is None else raw.alt)
            self._C_ne = _ecef_to_ned_rotation(raw.lat, raw.lon)
            self._origin_ecef = geodetic_to_ecef(*self.origin)
        times = [p[1].t for p in self.past]      # when measured, also of fixes that were refused
        i = bisect_left(times, raw.t - 1e-9)
        if i < len(times) and abs(times[i] - raw.t) < 1e-9:
            return self._drop("gps_duplicate")
        if i == 0 and self.past:
            return self._drop("gps_before_start")
        self._replay(i, self._ned(raw))
        self.now = raw.t if self.now is None else max(self.now, raw.t)
        while len(self.past) > 2 and self.past[1][1].t < self.now - self.tuning.history_s - 1.0:
            del self.past[0]
            del self._past_flags[0]
        return "used"

    def _reading(self, fix: GpsFix):
        s, v = fix.pos_std, fix.vel_ned
        if self.kind == "bicycle":               # position, and course as the car's heading
            speed = 0.0 if v is None else float(np.hypot(v[0], v[1]))
            if speed < self.plat["course_min_ms"]:
                return np.r_[fix.pos_ned[:2], 0.0], np.diag([s[0] ** 2, s[1] ** 2, NOTHING])
            return (np.r_[fix.pos_ned[:2], np.arctan2(v[1], v[0])],
                    np.diag([s[0] ** 2, s[1] ** 2, (fix.vel_std[0] / speed) ** 2 + np.radians(1.0) ** 2]))
        if v is None:
            return np.r_[fix.pos_ned[:2], 0, 0], np.diag([s[0] ** 2, s[1] ** 2, NOTHING, NOTHING])
        return np.r_[fix.pos_ned[:2], v[:2]], np.diag(np.r_[s[:2], fix.vel_std[:2]] ** 2)

    def _begin(self, fix):
        z, R = self._reading(fix)
        n = self.H.shape[1]
        x, P = np.zeros(n), np.eye(n)
        m = len(z)
        x[:m] = z
        # a speed or direction that was not measured is limited by what is possible
        most = np.pi if self.kind == "bicycle" else self.plat["top_speed_ms"]
        P[range(m), range(m)] = np.r_[np.diag(R)[:2], np.minimum(np.diag(R)[2:], most ** 2)]
        if self.kind in ("ca", "singer"):
            P[[4, 5], [4, 5]] = self.plat["singer_accel_ms2"] ** 2
        elif n == 5:
            P[4, 4] = np.radians(10.0) ** 2
        k = len(self.bank.models)
        mu = np.full(k, 1.0 / k)
        climb, sure = (0.0, 1.0) if fix.vel_ned is None else (fix.vel_ned[2], min(fix.vel_std[2], 1.0))
        up = (np.array([fix.pos_ned[2], climb]),
              np.diag([min(fix.pos_std[2], UNKNOWN_HEIGHT_STD) ** 2, sure ** 2]))
        return ((np.tile(x, (k, 1)), np.tile(P, (k, 1, 1))), mu, x, P), ((up[0][None], up[1][None]),
                                                                       np.ones(1), *up)

    def _update(self, fix):
        if not self.past:
            return (fix.t, fix, *self._begin(fix), None)
        t0, _, state, height, reject = self.past[-1]
        dt = fix.t - t0
        x, P = self._ahead(t0, state, dt)
        z, R = self._reading(fix)
        if self.kind == "bicycle":
            z[2] = x[2] + (z[2] - x[2] + np.pi) % (2 * np.pi) - np.pi
        gate = self.tuning.gate_chi2
        S = P[:2, :2] + R[:2, :2]
        d = z[:2] - x[:2]
        h, Ph = self._ahead(t0, height, dt, self.up)
        # the gate looks at all three directions, as the one of `Tracker`
        wild = d @ np.linalg.solve(S, d) + (fix.pos_ned[2] - h[0]) ** 2 / (Ph[0, 0] + fix.pos_std[2] ** 2)
        if gate is not None and wild > gate:
            self._flag("gps_outlier_refused")
            n, since, last = reject or (0, fix.t, None)
            if last is not None:
                v = np.zeros(3) if last.vel_ned is None else last.vel_ned
                gap = fix.t - last.t
                room = 3.0 * max(fix.pos_std[0], last.pos_std[0]) + self.plat["gap_accel_ms2"] * gap
                if last.vel_ned is None:
                    room += max(10.0, self.plat["top_speed_ms"]) * gap
                if np.linalg.norm((fix.pos_ned - last.pos_ned - v * gap)[:2]) > room:
                    n, since = 0, fix.t
            n += 1
            if n >= self.tuning.recover_after and fix.t - since >= self.tuning.recover_after_s:
                self._flag("position_reset_to_gps")
                plane, up = self._begin(fix)
                if fix.pos_std[2] >= NO_HEIGHT_STD:              # no height in this fix: keep ours
                    up = ((h[None], Ph[None]), np.ones(1), h, Ph)
                return (fix.t, fix, plane, up, None)
            # the track goes on as if the fix had not come
            return (t0, fix, state, height, (n, since, fix))
        if self.kind == "bicycle":
            self.bank.models[0].model.t = t0
        state = self.bank.step(state, dt, z, self.H, R)
        zh = np.r_[fix.pos_ned[2], 0.0 if fix.vel_ned is None else fix.vel_ned[2]]
        vz_var = NOTHING if fix.vel_ned is None else fix.vel_std[2] ** 2
        if fix.source.course_speed is not None:
            # The last accepted course can change during out-of-order replay.
            last = next((f.t for _, f, _, _, r in reversed(self.past)
                         if r is None and f.source.course_speed is not None), None)
            if last is not None:
                vz_var = level_ground_std(fix.source.course_speed, fix.t - last, self.plat) ** 2
        Rh = np.diag([fix.pos_std[2] ** 2, vz_var])
        return (fix.t, fix, state, self.up.step(height, dt, zh, np.eye(2), Rh), None)

    # ------------------------------------------------------------------ output
    def _filter_sensors(self):
        if not self.past:
            return ()
        used = self.bank.models[0].model.used if self.kind == "bicycle" else set()
        return ("gps", *(k for k in ("wheel", "steering") if k in used))

    def _ahead(self, t0, state, dt, bank=None):
        """Mean and covariance `dt` seconds after a stored state."""
        bank = bank or self.bank
        (xs, Ps), mu, x, P = state
        if dt <= 0:
            return x, P
        out = []
        for j, bm in enumerate(bank.models):
            if isinstance(bm.model, _Driven):
                bm.model.t = t0
            xm, Pm = bm.model.propagate(*bm.extract(xs[j], Ps[j]), dt)
            out.append(bm.insert(xs[j], Ps[j], xm, Pm))
        return IMMBank._combine(mu, [o[0] for o in out], [o[1] for o in out])

    def advance(self, t: float) -> None:
        """Move "now" forward without a fix, so `state` coasts on the motion model."""
        t = number(t)
        if t is None:
            raise NvmtError("advance() needs a time.")
        self.now = t if self.now is None else max(self.now, t)

    def finish(self):
        """Nothing is held back here; present so it can stand in for a `Tracker`."""

    @property
    def status(self):
        """"waiting_gps", "tracking" or "coasting"."""
        if not self.past:
            return "waiting_gps"
        return "tracking" if self.now - self.past[-1][0] <= self.tuning.coast_after_s else "coasting"

    @property
    def flag_counts(self):
        return dict(sorted(self.counts.items()))

    def _now_flags(self):
        return tuple(sorted(k for k, t in self._flags.items() if self.now is None or self.now - t <= 2.0))

    @property
    def model_probability(self) -> dict:
        """How much each model of the bank is believed now."""
        if not self.past:
            return {}
        return {m.name: float(p) for m, p in zip(self.bank.models, self.past[-1][2][1])}

    def at(self, t):
        """(position NED, velocity NED, 1-sigma position) at time `t`, from the last fix on."""
        t0, _, state, height, _ = self.past[-1]
        x, P = self._ahead(t0, state, t - t0)
        h, Ph = self._ahead(t0, height, t - t0, self.up)
        if self.kind == "bicycle":
            s = self.bank.models[0].model.speed(t)
            v = np.array([s * np.cos(x[2]), s * np.sin(x[2])])
        else:
            v = np.zeros(2) if self.kind == "stationary" else x[2:4]
        return (np.r_[x[:2], h[0]], np.r_[v, h[1]],
                np.sqrt(np.maximum(np.r_[np.diag(P)[:2], Ph[0, 0]], 0)), P)

    @property
    def state(self) -> State:
        if not self.past:
            return State(self.now, self.status, flags=self._now_flags())
        p, v, std, _ = self.at(self.now)
        lat, lon, alt = ned_to_geodetic(p, *self.origin)
        speed = float(np.hypot(v[0], v[1]))
        return State(self.now, self.status, float(lat), float(lon), float(alt), p, v, speed,
                     float(np.degrees(np.arctan2(v[1], v[0])) % 360) if speed >= 0.3 else None,
                     position_std_m=std, gps_age_s=float(self.now - self.past[-1][0]),
                     flags=self._now_flags())

    def predict(self, seconds=1.0) -> Prediction:
        """Where it will be in `seconds`, by the same motion model."""
        if not self.past:
            raise NvmtError("Nothing to predict from yet: status is 'waiting_gps'.")
        if self.kind == "bicycle":
            raise NvmtError("The bicycle model needs future speed and steering, which nobody has.")
        h = np.atleast_1d(np.asarray(seconds, float))
        if not np.isfinite(h).all() or (h <= 0).any():
            raise NvmtError("predict() needs seconds above zero.")
        p, *_ = self.at(self.now)
        rows = [self.at(self.now + x) for x in h]
        return make(Prediction, p, np.array([r[0][:2] - p[:2] for r in rows]),
                    np.array([r[3][:2, :2] for r in rows]), h,
                    "hold" if self.kind == "stationary" else self.kind, self.origin)

    def system(self):
        """What is switched on. Print it."""
        from .system import describe
        return describe(self)

    def health(self) -> dict:
        """Plain numbers about how well the tracker is doing. No location in it."""
        return {"status": self.status, "flags_now": list(self._now_flags()),
                "flag_counts": self.flag_counts, "model_probability": self.model_probability,
                "gps_age_s": None if not self.past else float(self.now - self.past[-1][0])}

    def session_record(self):
        raise NvmtError("A session record is made from IMU samples; this tracker has none.")


NAMES.setdefault("stationary", "stay where you are")
NAMES.setdefault("imm", "bank of motion models")
