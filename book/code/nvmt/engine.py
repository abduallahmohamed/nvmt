"""The live filter: the book's tracker, one sample at a time, with a short memory.

What is reused and what is new
------------------------------
Every measurement update is the book's code: `sim.baro.BaroAidedEKF` (the Chapter 6
tracker with the barometer state) and the window updates of `sim.tracker`. New here:
the single-sample propagation step (the book only ships it inside whole-record loops;
`tests/test_nvmt_engine.py` holds the copy to the original) and the history.

Late data
---------
The ordering rules are those of `timing.core` (printed Chapter 11): each measurement is
a `timing.core.Event`, sorted by (time measured, sensor, id), a repeat is dropped, and a
late one is inserted at its own time by restoring the state strictly before it and
replaying everything after. `timing.core.ReplayFilter` itself is not used live because it
needs every integration time in advance and keeps its bookkeeping for ever;
`timing.ins.TimingINS` is not used because it needs the whole IMU record and holds each
sample forward where `sim.tracker` holds it backward, so it cannot match the book's
tracker number for number. The tests use `timing.core.chronological` as the referee.
"""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from typing import Optional

import numpy as np

from sim.baro import I_BP, N_STATE, BaroAidedEKF
from sim.heading import heading_variance
from sim.tracker import (G_NED, GpsFix, WindowIncrement, _inject_clone_and_reset,
                         _joint_current_observation, _reset_current_covariance, _skew,
                         cloned_increment_update, dq_from_omega, qmul, qnorm, rotmat)
from timing.core import EPS, Event

from .errors import NvmtError

UNKNOWN_HEADING = np.pi / np.sqrt(3.0)          # every direction equally likely: 104 deg

# the first character fixes the order of sensors that share one instant
GPS, BARO, MAG, STILL, SPEED_PRIOR = "1_gps", "2_baro", "3_mag", "4_still", "5_speed"
CLOSE, OPEN = "8_close", "9_open"
NO_HEIGHT_STD = 1e6           # a fix without altitude: its height row must weigh nothing, however
#                               often it comes (1000 m, repeated 300 times, reads as 58 m)
UNKNOWN_HEIGHT_STD = 1000.0   # what is said about a height nothing has shown yet, m
MIN_HORIZONTAL = 0.1          # a field with less of itself level than this shows no direction
MAX_PENDING = 2000            # measurements waiting for the IMU to catch up; oldest go first
_NONE = np.zeros(0)
_I3 = np.eye(3)
_V = slice(3, 6)
_TH = slice(6, 9)


@dataclass(frozen=True)
class Obs(Event):
    """A `timing.core.Event` that carries a ready-made measurement object."""
    payload: object = None


def obs(sensor: str, t: float, payload, t_arrival: Optional[float] = None) -> Obs:
    return Obs(f"{sensor}@{t:.9f}", sensor, float(t), float(t if t_arrival is None else t_arrival),
               _NONE, _NONE, sensor, payload)


class FilterState:
    """Everything the filter knows at one instant. Treated as read-only once stored."""
    __slots__ = ("t", "x", "P", "clone", "fix_t", "fix_used_t", "fix_speed", "reject",
                 "baro_n", "baro_ready", "mag_ready", "flags", "counts", "nis", "turned", "dir", "moved", "north")

    def copy(self):
        s = FilterState.__new__(FilterState)
        for k in FilterState.__slots__:
            setattr(s, k, getattr(self, k))
        return s

    def flag(self, name):
        """Note an event in a way that survives, and is undone by, a replay."""
        self.flags = {**self.flags, name: self.t}
        self.counts = {**self.counts, name: self.counts.get(name, 0) + 1}

    @property
    def quat(self):
        return self.x[2]

    def heading_var(self):
        return heading_variance(self.P[_TH, _TH], self.x[2])

    def stated_heading_std(self):
        """What may honestly be told to the user, rad: unknown until something other than motion
        has shown the heading. The filter itself soon claims about 10 deg. But on each of the six
        real walks, starting it from four guesses 90 deg apart gave headings that disagree by
        more than 90 deg, all equally sure."""
        return min(float(np.sqrt(self.heading_var())), UNKNOWN_HEADING) if self.north else UNKNOWN_HEADING


class _Step:
    __slots__ = ("t0", "t", "gyr", "acc", "q_att", "q_vel", "obs", "before")

    def __init__(self, t0, t, gyr, acc, q_att, q_vel):
        self.t0, self.t, self.gyr, self.acc = t0, t, gyr, acc
        self.q_att, self.q_vel = q_att, q_vel
        self.obs, self.before = [], None


class BookFilter(BaroAidedEKF):
    """The book's tracker with its update routed through an open window when there is one.

    exact_turn: the book carries the attitude error through one step with I - [w dt]x, which
    stretches it by 1 + (w dt)^2 / 2. Turned fast in the hand (S1/TEST_01, several rad/s) with
    an unknown heading, the uncertainty then grew a million times in 25 s without GPS. The
    rotation matrix of the step has no such error. False is the book's step, for the tests."""
    clone = None
    exact_turn = False

    def _apply16(self, H, S, innov, x, P):
        if self.clone is None:
            return BaroAidedEKF._apply16(H, S, innov, x, P)
        c = self.clone
        dx, dc, P, cross, past = _joint_current_observation(P, c[2], c[1], H, S, innov)
        c[1], c[2] = past, cross
        P = _inject_clone_and_reset(P, c, dx, dc)
        return inject(x, dx), P

    def update(self, s: FilterState, H, R, innov):
        """One linear measurement on state `s`."""
        S = H @ s.P @ H.T + R
        s.x, s.P = self._apply16(H, S, innov, s.x, s.P)

    def propagate(self, s: FilterState, gyr, acc, dt, q_att=0.0, q_vel=0.0):
        """One step of `sim.baro.BaroAidedEKF._run16`. `q_att` (rad^2/s) and `q_vel`
        (m^2/s^3) are extra noise for stretches where the IMU cannot be believed."""
        p, v, q, bg, ba, bp = s.x
        omega, force = gyr - bg, acc - ba
        R = rotmat(q)
        a = R @ force + G_NED
        dq = dq_from_omega(omega, dt)
        s.x = [p + v * dt + 0.5 * a * dt * dt, v + a * dt, qnorm(qmul(q, dq)), bg, ba, bp]
        F = np.eye(N_STATE)
        F[0, 3] = F[1, 4] = F[2, 5] = dt
        F[_V, _TH] = -R @ _skew(force) * dt
        F[_V, 12:15] = -R * dt
        F[_TH, _TH] = rotmat(dq).T if self.exact_turn else _I3 - _skew(omega) * dt
        F[6, 9] = F[7, 10] = F[8, 11] = -dt
        P = F @ s.P @ F.T
        d = P.ravel()[::N_STATE + 1]                     # a view of the diagonal
        d[3:6] += (self.accel_vrw ** 2 + q_vel) * dt
        d[6:9] += (self.gyro_arw ** 2 + q_att) * dt
        d[9:12] += self.gyro_bias_rw ** 2 * dt
        d[12:15] += self.accel_bias_rw ** 2 * dt
        d[I_BP] += self.baro_bias_rw_m ** 2 * dt
        s.P = P
        if s.clone is not None:
            c = list(s.clone)
            c[2] = F @ c[2]
            s.clone = c


def inject(x, dx):
    p, v, q, bg, ba, bp = x
    th = dx[_TH]
    return [p + dx[0:3], v + dx[3:6],
            qnorm(qmul(q, np.array([1.0, 0.5 * th[0], 0.5 * th[1], 0.5 * th[2]]))),
            bg + dx[9:12], ba + dx[12:15], bp + (dx[I_BP] if len(dx) > I_BP else 0.0)]


def start_state(t, q, P_att, p=None, v=None, bg=None, ba=None, P_pos=25.0, P_vel=25.0,
                P_bg=0.0, P_ba=0.25, P_bp=25.0) -> FilterState:
    """A fresh state. Variances may be numbers or three-vectors; `P_att` is 3x3, body axes."""
    s = FilterState.__new__(FilterState)
    z = np.zeros(3)
    s.t = float(t)
    s.x = [z if p is None else np.asarray(p, float), z if v is None else np.asarray(v, float),
           qnorm(np.asarray(q, float)), z if bg is None else np.asarray(bg, float),
           z if ba is None else np.asarray(ba, float), 0.0]
    P = np.zeros((N_STATE, N_STATE))
    for k, var in ((0, P_pos), (3, P_vel), (9, P_bg), (12, P_ba)):
        P[range(k, k + 3), range(k, k + 3)] = var
    P[_TH, _TH] = P_att
    P[I_BP, I_BP] = P_bp
    s.P = P
    s.clone = None
    s.fix_t = s.fix_used_t = s.fix_speed = None
    s.reject = None                  # (count, time of first, last fix) while fixes are refused
    s.baro_n, s.baro_ready, s.mag_ready = 0, False, False
    s.flags, s.counts, s.nis = {}, {}, None
    s.turned, s.dir = 0.0, None      # see `Direction`
    s.north = False                  # has a compass, a course or the user given the heading?
    s.moved = False                  # has anything yet shown which way is North? see `_hold`
    return s


@dataclass(frozen=True)
class Direction:
    """The direction of travel, taken from the track while GPS is good and carried by the
    gyro alone when it is not. It must not come from the filter's own heading: a window
    update would then confirm whatever the filter already believes and the two would run
    away together (the arrangement of `prediction.can_rung.gyro_heading`).

    It is part of the filter state, so a rewind restores it and works it out again.
    The direction at a later time is `psi` + (turned then - `turned`)."""
    t: float                          # s, when it was last taken from the track
    psi: float                        # rad, clockwise from North
    turned: float                     # rad, the gyro's turn count at that time
    bias: np.ndarray                  # gyro bias then, rad/s: frozen from there on
    bias_std: float
    std: float                        # rad
    speed: float                      # m/s


@dataclass
class EngineOptions:
    """history_s        how late a measurement may be and still be used, seconds
    exact_timing      use each measurement at its own instant; False waits for the next
                      IMU sample, which is what the book's Chapter 6 loop does
    recover_after     a run of this many refused fixes that agree with each other, over
    recover_after_s   at least this long, moves the track to them
    course_heading    the IMU looks along the direction of travel (a car, a wheeled robot),
                      so a moving fix gives the first heading
    course_min_ms     speed above which that is believed, m/s
    wait_for_motion   keep the heading declared unknown until a compass, a given heading or a
                      speed above course_min_ms has said something about it; see `_hold`
    course_std_rad    allowance for a mount that is not quite straight, rad
    still_max_ms      a GPS speed above this overrules "the device lies still", m/s
    agree_accel, agree_speed   how far two refused fixes may differ per second and still
                      count as agreeing, with and without a reported speed, m/s^2 and m/s
    top_speed         speed error assumed after a jump to a fix without speed, m/s
    mag_may_seed      may a compass reading set a heading that is still unknown
    keep_s            how much history to store: at least history_s, longer when motion
                      windows need it
    window            builds the motion window that starts at a state; see `_open`"""
    history_s: float = 3.0
    exact_timing: bool = True
    recover_after: int = 5
    recover_after_s: float = 3.0
    still_std_ms: float = 0.05
    course_heading: bool = False
    course_min_ms: float = 3.0
    wait_for_motion: bool = False
    course_std_rad: float = np.radians(20.0)
    still_max_ms: float = 0.7
    agree_accel: float = 2.0
    agree_speed: float = 10.0
    top_speed: float = 5.0
    mag_may_seed: bool = True
    keep_s: float = 0.0
    window: Optional[object] = None


class Engine:
    """Filter plus history. Feed IMU steps in order and measurements in any order."""

    def __init__(self, ekf: BookFilter, state: FilterState, options: EngineOptions):
        self.ekf, self.opt = ekf, options
        self.restart(state)

    def restart(self, state: FilterState):
        self.state = state
        self.start_t = state.t
        self.start_p = state.x[0][:2]
        self.steps: list[_Step] = []
        self.times: list[float] = []             # end time of each stored step
        self.pending: list[Obs] = []             # measured later than the newest IMU sample

    @property
    def t(self):
        return self.state.t

    # -- input -------------------------------------------------------------------
    def step(self, t, gyr, acc, q_att=0.0, q_vel=0.0):
        s = _Step(self.state.t, float(t), gyr, acc, q_att, q_vel)
        if self.pending and self.pending[0].t_measure_s <= t + EPS:
            n = sum(o.t_measure_s <= t + EPS for o in self.pending)
            s.obs, self.pending = self.pending[:n], self.pending[n:]
        self.steps.append(s)
        self.times.append(s.t)
        self._run(len(self.steps) - 1)
        limit = t - max(self.opt.history_s, self.opt.keep_s)
        if len(self.times) > 64 and self.times[len(self.times) // 4] < limit:
            n = bisect_left(self.times, limit)
            del self.steps[:n], self.times[:n]

    def add(self, o: Obs) -> str:
        """Returns "used", "queued", "duplicate", "too_old" or "before_start"."""
        return self.add_many([o])

    def add_many(self, new, derived=False) -> str:
        """`derived`: motion windows, which look back further than measurements may."""
        times = [o.t_measure_s for o in new]
        if not np.isfinite(times).all():
            raise NvmtError("A measurement has no valid time.")
        t = min(times)
        if t < self.t - (self.opt.keep_s if derived else self.opt.history_s) - EPS:
            return "too_old"
        if t < self.start_t - EPS or (t <= self.t + EPS and not self.steps):
            return "before_start"
        first, queued = None, False
        for o in new:
            late = o.t_measure_s <= self.t + EPS
            i = bisect_left(self.times, o.t_measure_s - EPS) if late else None
            box = self.steps[i].obs if late else self.pending
            if any(e.event_id == o.event_id for e in box):
                return "duplicate"
            box.append(o)
            box.sort(key=lambda e: e.key)
            queued |= not late
            if late:
                first = i if first is None else min(first, i)
        while len(self.pending) > MAX_PENDING:
            del self.pending[0]
            self.state = self.state.copy()
            self.state.flag("queue_full")
        if first is not None:
            self._replay(first)
        return "queued" if first is None and queued else "used"

    def _replay(self, first):
        self.state = self.steps[first].before
        for k in range(first, len(self.steps)):
            self._run(k)

    def replay_from(self, t):
        """Work everything out again from time `t`: an input of a motion window changed."""
        if self.steps and t <= self.t + EPS:
            self._replay(bisect_left(self.times, t - EPS))

    def samples(self, t0, t1):
        """(end times, gyro, accel) of the stored IMU steps that overlap [t0, t1]."""
        i = bisect_left(self.times, t0 + EPS)
        j = min(bisect_left(self.times, t1 - EPS) + 1, len(self.steps))
        st = self.steps[i:j]
        return (np.array([x.t for x in st]), np.array([x.gyr for x in st]).reshape(-1, 3),
                np.array([x.acc for x in st]).reshape(-1, 3))

    def state_at(self, t) -> Optional[FilterState]:
        """The stored state at the first IMU sample at or after `t`, if still held."""
        i = bisect_left(self.times, t - EPS)
        if i >= len(self.steps) or self.times[0] - 1.0 > t:
            return None
        return self.state if i + 1 == len(self.steps) else self.steps[i + 1].before

    # -- one IMU interval ----------------------------------------------------------
    def _run(self, k):
        st = self.steps[k]
        st.before = self.state
        s = self.state.copy()
        if self.opt.exact_timing:
            for o in st.obs:
                if o.t_measure_s > s.t + EPS:
                    self._advance(s, st, o.t_measure_s)
                self._observe(s, o)
        if st.t > s.t:
            self._advance(s, st, st.t)
        if not self.opt.exact_timing:
            for o in st.obs:
                self._observe(s, o)
        self.state = s

    def _advance(self, s, st, t):
        if self.opt.window is not None:
            bias = s.x[3] if s.dir is None else s.dir.bias
            s.turned += float(rotmat(s.x[2])[2] @ (st.gyr - bias)) * (t - s.t)
        self.ekf.propagate(s, st.gyr, st.acc, t - s.t, st.q_att, st.q_vel)
        s.t = t

    # -- measurements ----------------------------------------------------------------
    def _observe(self, s, o):
        if o.sensor_id == CLOSE:
            return self._close(s, o.payload)
        if o.sensor_id == OPEN:
            return self._open(s, o.payload)
        if s.clone is not None:
            s.clone = list(s.clone)
        self.ekf.clone = s.clone
        try:
            getattr(self, "_" + o.sensor_id[2:])(s, o.payload)
        finally:
            self.ekf.clone = None
        if self.opt.wait_for_motion and (not s.moved or s.heading_var() > 1.1 * UNKNOWN_HEADING ** 2):
            self._hold(s)

    def _hold(self, s):
        """Gravity leaves the heading free, and at rest nothing else shows it (Chapter 12: "wait
        for motion to buy heading"). But the filter is linear about its own guess, and with a
        guess that may be off by any angle it turns the noise of fixes at rest into a heading it
        then believes: in simulation a boat at anchor stated 40 deg while 136 deg wrong, and lost
        the track later. So until it has moved the heading stays unknown."""
        if abs(s.heading_var() / UNKNOWN_HEADING ** 2 - 1) > 1e-6:     # more than unknown is nonsense too
            set_heading(s, 0.0, UNKNOWN_HEADING)

    def _open(self, s, inc):
        """Start a motion window at this state. `inc` is a ready `WindowIncrement`, or a
        start time: then `options.window` builds it HERE, from this state and the stored
        samples, so a rewind that changes this state also rebuilds the window."""
        if not isinstance(inc, WindowIncrement):
            if s.heading_var() > np.radians(45.0) ** 2:
                # The filter is linear in the heading error. While that may be any angle, a chain
                # of windows bends the heading further each time; one real recording (S1/TEST_01,
                # GPS bursts) went to infinity. So each window begins without the old link
                # between heading and speed.
                set_heading(s, 0.0, np.sqrt(s.heading_var()))
            inc = self.opt.window(inc, s)
            if inc is None:
                return
        if s.clone is not None:
            return s.flag("window_overlap")
        s.clone = [s.x[0], s.P, s.P, inc, rotmat(s.x[2])]

    def _gps(self, s, fix: GpsFix):
        # tried on a copy: a fix that is refused must leave no trace but its flag
        new = s
        fast = fix.vel_ned is not None and np.hypot(*fix.vel_ned[:2]) > self.opt.course_min_ms
        if self.opt.course_heading and fast and s.heading_var() > np.radians(60.0) ** 2:
            new = s.copy()
            self._course(new, fix)
            self.ekf.clone = new.clone
        x, P, d2, _, refused, _, _ = self.ekf._gnss_update16(fix, new.x, new.P)
        if not refused:
            for k in ("flags", "counts", "clone", "north"):
                setattr(s, k, getattr(new, k))
            s.fix_t, s.nis = fix.t, d2
            s.x, s.P, s.reject, s.fix_used_t = x, P, None, fix.t
            s.fix_speed = None if fix.vel_ned is None else float(np.hypot(*fix.vel_ned[:2]))
            s.moved = s.moved or fast or (fix.vel_ned is None and self._came_far(s, fix))
            return
        s.fix_t, s.nis = fix.t, d2
        s.flag("gps_outlier_refused")
        n, t0 = 1, fix.t
        if s.reject is not None:
            count, first, last = s.reject
            dt = fix.t - last.t
            v = last.vel_ned if last.vel_ned is not None else np.zeros(3)
            spread = 3.0 * np.hypot(fix.pos_std, last.pos_std)[:2].max() + self.opt.agree_accel * dt
            if last.vel_ned is None:
                spread += self.opt.agree_speed * dt
            if np.linalg.norm((fix.pos_ned - last.pos_ned - v * dt)[:2]) < spread:
                n, t0 = count + 1, first
        s.reject = (n, t0, fix)
        if n >= self.opt.recover_after and fix.t - t0 >= self.opt.recover_after_s:
            if new is not s:
                self._course(s, fix)
            move_to_fix(s, fix, self.ekf.lever_arm, speed_std=self.opt.top_speed)
            s.flag("position_reset_to_gps")

    def _came_far(self, s, fix):
        """For fixes without speed: clearly away from where the track began?"""
        return np.linalg.norm(fix.pos_ned[:2] - self.start_p) > 10.0 + 5.0 * fix.pos_std[0]

    def _course(self, s, fix):
        heading_from_course(s, fix, self.opt.course_min_ms, self.opt.course_std_rad)

    def _baro(self, s, m):
        h, std = m
        if not s.baro_ready:                              # tie the pressure zero to the track
            # zero = measured height + down position, so its error IS the position's error
            # plus the reading's: one reading of a relative sensor says nothing new
            s.x = [*s.x[:5], h + s.x[0][2]]
            P = s.P.copy()
            P[I_BP, :] = P[2, :]
            P[:, I_BP] = P[:, 2]
            P[I_BP, I_BP] = P[2, 2] + std ** 2
            s.P = P
            if s.clone is not None:
                cross = s.clone[2].copy()
                cross[I_BP, :] = cross[2, :]
                s.clone[2] = cross
            s.baro_ready = True
            return
        H = np.zeros((1, N_STATE))
        H[0, 2], H[0, I_BP] = -1.0, 1.0
        innov = np.array([h + s.x[0][2] - s.x[5]])
        if innov[0] ** 2 > 100.0 * ((H @ s.P @ H.T)[0, 0] + std ** 2):
            s.flag("baro_outlier_refused")
            s.baro_n += 1
            if s.baro_n >= 10:
                s.baro_ready, s.baro_n = False, 0
                s.flag("baro_reset")
            return
        s.baro_n = 0
        self.ekf.update(s, H, np.array([[std ** 2]]), innov)

    def _mag(self, s, m):
        """Heading from the horizontal field. `m` = (body field, declination rad, std rad,
        (expected dip below the horizon, largest difference), rad)."""
        field, decl, std, (dip, most) = m
        n = rotmat(s.x[2]) @ field
        if np.hypot(n[0], n[1]) < MIN_HORIZONTAL * np.linalg.norm(field):
            return s.flag("mag_disturbed")
        if abs(np.arcsin(np.clip(n[2] / np.linalg.norm(field), -1, 1)) - dip) > most:
            return s.flag("mag_disturbed")
        err = (decl - np.arctan2(n[1], n[0]) + np.pi) % (2 * np.pi) - np.pi
        row = rotmat(s.x[2])[2]
        var = float(row @ s.P[_TH, _TH] @ row)
        if var > np.radians(30.0) ** 2 and not self.opt.mag_may_seed:
            return s.flag("mag_waits_for_heading")
        if not s.mag_ready and var > np.radians(30.0) ** 2:
            set_heading(s, err, std)                      # too far off for a small correction
            s.mag_ready = s.moved = s.north = True
            return
        if err ** 2 > 16.0 * (var + std ** 2):
            return s.flag("mag_outlier_refused")
        s.mag_ready = s.moved = s.north = True
        H = np.zeros((1, N_STATE))
        H[0, _TH] = row
        self.ekf.update(s, H, np.array([[std ** 2]]), np.array([err]))

    def _still(self, s, _):
        if s.fix_speed is not None and s.fix_speed > self.opt.still_max_ms:
            return
        H = np.zeros((3, N_STATE))
        H[:, _V] = _I3
        R = _I3 * self.opt.still_std_ms ** 2
        v = s.x[1]
        if v @ np.linalg.solve(s.P[_V, _V] + R, v) > 25.0:
            return s.flag("stillness_contradicts_track")
        self.ekf.update(s, H, R, -v)
        s.counts = {**s.counts, "zero_velocity_used": s.counts.get("zero_velocity_used", 0) + 1}

    def _speed(self, s, std):
        """Before the first fix: "this platform does not move faster than about `std`"."""
        H = np.zeros((3, N_STATE))
        H[:, _V] = _I3
        self.ekf.update(s, H, _I3 * std ** 2, -s.x[1])

    def _close(self, s, inc: WindowIncrement):
        if isinstance(inc, WindowIncrement):
            if s.clone is None or s.clone[3] is not inc:
                return s.flag("window_dropped")
        elif s.clone is None or abs(s.clone[3].t_start - inc) > EPS:
            return None                       # not built, or dropped by a reset since
        p_i, P_i, cross, inc, C = s.clone
        s.clone = None
        dx, P, _, _, d2 = cloned_increment_update(
            s.x[0], p_i, s.P, cross, P_i, inc.C_w_n, inc.z_m, inc.R_m, C, n_state=N_STATE)
        if inc.gate_chi2 is not None and d2 > inc.gate_chi2:
            return s.flag("window_refused")
        s.x, s.P = inject(s.x, dx), _reset_current_covariance(P, dx)
        s.counts = {**s.counts, "window_used": s.counts.get("window_used", 0) + 1}


def move_to_fix(s: FilterState, fix: GpsFix, lever_arm, extra_std=0.0, speed_std=5.0):
    """Put position and velocity on a fix and forget what they were. `speed_std`: what is known
    of the velocity if the fix does not say, m/s."""
    v = np.zeros(3) if fix.vel_ned is None else np.asarray(fix.vel_ned, float)
    p = fix.pos_ned - rotmat(s.x[2]) @ lever_arm
    std = np.array(fix.pos_std, float)
    if std[2] >= NO_HEIGHT_STD:                           # the fix has no height: keep ours
        p[2], std[2] = s.x[0][2], np.sqrt(s.P[2, 2])
    s.x = [p, v, *s.x[2:]]
    P = s.P.copy()
    P[:6, :] = 0.0
    P[:, :6] = 0.0
    vs = np.full(3, speed_std) if fix.vel_ned is None else np.asarray(fix.vel_std, float)
    P[range(6), range(6)] = np.r_[std ** 2 + extra_std ** 2, vs ** 2]
    s.P, s.clone, s.reject = P, None, None
    s.fix_t = s.fix_used_t = fix.t
    s.fix_speed = None if fix.vel_ned is None else float(np.hypot(v[0], v[1]))


def heading_from_course(s: FilterState, fix: GpsFix, min_ms=3.0, std_rad=np.radians(20.0)):
    """For an IMU whose Forward axis points along a vehicle: heading = direction of travel."""
    if fix.vel_ned is None or np.hypot(*fix.vel_ned[:2]) < min_ms:
        return
    x = rotmat(s.x[2])[:, 0]
    turn = np.arctan2(fix.vel_ned[1], fix.vel_ned[0]) - np.arctan2(x[1], x[0])
    set_heading(s, turn, std_rad)
    s.moved = s.north = True
    s.flag("heading_taken_from_course")


def set_heading(s: FilterState, turn_rad, std_rad):
    """Turn the attitude about the vertical and restate how well the heading is known.
    Roll and pitch, and what is known about them, are left alone."""
    q = qnorm(qmul(np.array([np.cos(turn_rad / 2), 0, 0, np.sin(turn_rad / 2)]), s.x[2]))
    r = rotmat(q)[2]                                      # the vertical, in body axes
    T = np.eye(N_STATE)
    T[_TH, _TH] -= np.outer(r, r)
    P = T @ s.P @ T.T
    P[_TH, _TH] += np.outer(r, r) * std_rad ** 2
    s.x = [*s.x[:2], q, *s.x[3:]]
    s.P, s.clone = P, None


def tilt_heading_cov(q, tilt_std, heading_std):
    """3x3 attitude covariance in body axes from a tilt and a true (vertical) heading std."""
    r = rotmat(q)[2]
    vert = np.outer(r, r)
    return (_I3 - vert) * tilt_std ** 2 + vert * heading_std ** 2
