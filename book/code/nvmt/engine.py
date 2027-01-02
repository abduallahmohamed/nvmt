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
from copy import copy
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

from sim.baro import I_BP, N_STATE, BaroAidedEKF
from sim.heading import heading_variance
from sim.tracker import (G_NED, GpsFix, WindowIncrement, _inject_clone_and_reset,
                         _joint_current_observation, _reset_current_covariance, _skew,
                         cloned_increment_update, dq_from_omega, fixed_frame_increment_H, qmul, qnorm, rotmat)
from timing.core import EPS, Event

from .errors import NvmtError

UNKNOWN_HEADING = np.pi / np.sqrt(3.0)          # every direction equally likely: 104 deg

# the first character fixes the order of sensors that share one instant
GPS, BARO, MAG, STILL, SPEED_PRIOR, ROLLING = "1_gps", "2_baro", "3_mag", "4_still", "5_speed", "6_rolling"
CLOSE, REBASE, OPEN = "8_close", "8_rebase", "9_open"
NO_HEIGHT_STD = 1e6           # a fix without altitude: its height row must weigh nothing, however
#                               often it comes (1000 m, repeated 300 times, reads as 58 m)
UNKNOWN_HEIGHT_STD = 1000.0   # what is said about a height nothing has shown yet, m
MIN_HORIZONTAL = 0.1          # a field with less of itself level than this shows no direction
MAX_PENDING = 2000            # measurements waiting for the IMU to catch up; oldest go first
_NONE = np.zeros(0)
_I3 = np.eye(3)
_V = slice(3, 6)
_TH = slice(6, 9)
_BA = slice(12, 15)
N_SLOW = N_STATE + 2          # the slow GPS error is followed in the 16 states and the two mounting angles

# A horizontal push turned by a heading that is wrong by d is off by 2 sin(d / 2) of its size. With a
# heading error of standard deviation h the mean square of that is 2 (1 - exp(-h^2 / 2)). Above
# h = sqrt(2 ln 2), 67 degrees, this exceeds 1: using the push is then worse than leaving it out.
USABLE_HEADING_VAR = 2.0 * np.log(2.0)
SCATTER_S = 1.0               # fixes this far apart show how much of the GPS error is new each time
SCATTER_PRIOR = 5.0           # until then all of it counts as slow, as if this many pairs had said so
SCATTER_MEMORY_S = 120.0      # streets change
LEVEL_S = 1.0                 # the push is averaged over this long before it is held against gravity
GPS_SPEED_STD = 0.3           # the book never believes a GPS speed better than this, m/s

# How well a wheeled vehicle goes where it points (see `Engine._rolling`).
SLIP = 0.0075                 # rear tyres: sideways angle per sideways push, rad per m/s^2. About
#                               750 kg on the rear axle over 100 kN/rad, a middle-sized car
GRIP_MS2 = 4.0                # the tyre rule is straight up to about 0.4 g; beyond it, no claim
CRAB = np.radians(0.3)        # axle out of true, road camber
DIVE = np.radians(0.5)        # the body pitches on its springs when braking and over bumps
SWAY_MS = 0.05                # the body rocks also when it barely rolls
REAR_AXLE_M = 1.5             # the rule holds at the rear axle; the IMU sits about this far from it
MATCH_S = 1.0                 # heading from motion: velocity changes over at least this long
MATCH_CHANCE = 1e-4           # and unrelated ones would line up as well only this often
MATCH_MEMORY_S = 60.0         # and older ones fade, because the gyro drifts meanwhile
ROLLING_S = 1.0               # these errors last about this long, so they count once per second


@dataclass(frozen=True)
class Obs(Event):
    """A `timing.core.Event` that carries a ready-made measurement object."""
    payload: object = None


def obs(sensor: str, t: float, payload, t_arrival: Optional[float] = None) -> Obs:
    return Obs(f"{sensor}@{t:.9f}", sensor, float(t), float(t if t_arrival is None else t_arrival),
               _NONE, _NONE, sensor, payload)


class FilterState:
    """Everything the filter knows at one instant. Treated as read-only once stored."""
    __slots__ = ("t", "x", "Pf", "clone", "fix_t", "fix_used_t", "fix_speed", "reject",
                 "baro_n", "baro_ready", "mag_ready", "flags", "counts", "nis", "turned", "dir", "moved", "north",
                 "slow_C", "slow_P", "slow_clone", "mount", "push", "match", "anchor",
                 "ring", "scatter", "level_t", "still_t", "baro_t", "mag_t", "baro_used")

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
    def P(self):
        """The covariance to TELL: what the gains use (`Pf`), plus what the slow part of the GPS error
        adds to it (see `BookFilter.slow_gps_s`)."""
        return self.Pf if self.slow_P is None else self.Pf + self.slow_P[:N_STATE, :N_STATE]

    @P.setter
    def P(self, P):
        self.Pf = P

    @property
    def quat(self):
        return self.x[2]

    def heading_var(self):
        return heading_variance(self.Pf[_TH, _TH], self.x[2])

    def heading_usable(self):
        """May a horizontal push be turned into the world with this heading?"""
        return self.north and self.heading_var() < USABLE_HEADING_VAR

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
    # GPS errors are mostly slow: the same satellites, air and reflections from one fix to the next
    # (on the six walks the error keeps its value for about 25 s). A filter that takes each fix as a fresh
    # reading averages them and then states far too little. The gains are left as they are; what the slow
    # error does to the estimate is followed beside them, as in any covariance analysis of a filter whose
    # model is simpler than the world. How much of the error is slow is measured (`Engine._scatter`): what
    # differs from one fix to the next is not. `slow_C` is the covariance of the state error with the slow error
    # (in units of the fix's own accuracy), `slow_P` what must be added to the filter's covariance. It fades
    # over `slow_gps_s`; the time hardly matters as long as it is longer than the filter's memory of a few seconds. Why not
    # estimate the slow error as a state? That would hold the track to the GPS speed for a minute at a
    # time, and a small steady speed error would then become metres. None: off, the book's own numbers.
    slow_gps_s = None
    side = None                       # the state being updated
    slow_std = None                   # the accuracy of the fix being used

    def _apply16(self, H, S, innov, x, P):
        if self.side is not None:
            self._carry(self.side, H, S, innov, P)
        if self.clone is None:
            return BaroAidedEKF._apply16(H, S, innov, x, P)
        c = self.clone
        dx, dc, P, cross, past = _joint_current_observation(P, c[2], c[1], H, S, innov)
        c[1], c[2] = past, cross
        P = _inject_clone_and_reset(P, c, dx, dc)
        return inject(x, dx), P

    def _carry(self, s, H, S, innov, P):
        """What an update of the 16 states does to the slow GPS error and to the mounting angles."""
        if s.slow_P is None and s.mount is None:
            return
        K, Km = np.linalg.solve(S, H @ P).T, None
        if s.mount is not None:
            m, Pm, C = s.mount
            Km = np.linalg.solve(S, H @ C).T
            s.mount = (m + Km @ innov, Pm - Km @ S @ Km.T, C - K @ S @ Km.T)
        if s.slow_P is not None:
            self._carry_slow(s, K, H, None if self.clone is None else np.linalg.solve(S, H @ self.clone[2]).T, Km=Km)

    def _carry_slow(self, s, K, H, Kc=None, Hc=None, Km=None, Hm=None):
        """One update with gain K, seen by the slow error. Km, Hm: gain of the mounting angles, and what is
        measured of them. While a motion window is open the state at its start is carried as well: Kc is
        its gain. Hc: what the closing window measures of that start."""
        n, none = N_SLOW, np.zeros((len(H), 2))
        K, H = np.vstack([K, none.T if Km is None else Km]), np.hstack([H, none if Hm is None else Hm])
        Kc, Hc = None if Kc is None else np.vstack([Kc, none.T]), None if Hc is None else np.hstack([Hc, none])
        C, D = s.slow_C, s.slow_P
        pair = s.clone is not None and s.slow_clone is not None and (Kc is not None or Hc is not None)
        if pair:
            X, Y, Cc = s.slow_clone
            C, D = np.vstack([C, Cc]), np.block([[D, X], [X.T, Y]])
            K = np.vstack([K, np.zeros_like(K) if Kc is None else Kc])
            H = np.hstack([H, np.zeros_like(H) if Hc is None else Hc])
        A = np.eye(len(D)) - K @ H
        C, D = A @ C, A @ D @ A.T
        if self.slow_std is not None:                      # this update IS the fix's position
            add = K * self.slow_std
            X = C @ add.T
            C, D = C + add, D + X + X.T
            self.slow_std = None
        s.slow_C, s.slow_P = C[:n], D[:n, :n]
        if pair:
            s.slow_clone = (D[:n, n:], D[n:, n:], C[n:])

    def update(self, s: FilterState, H, R, innov):
        """One linear measurement on state `s`."""
        S = H @ s.Pf @ H.T + R
        s.x, s.Pf = self._apply16(H, S, innov, s.x, s.Pf)

    def propagate(self, s: FilterState, gyr, acc, dt, q_att=0.0, q_vel=0.0, hold_q=None, turn=0.0):
        """One step of `sim.baro.BaroAidedEKF._run16`. `q_att` (rad^2/s) and `q_vel`
        (m^2/s^3) are extra noise for stretches where the IMU cannot be believed.

        hold_q (m^2/s^3): the heading is not known, so nobody can say which way the horizontal push
        points. The horizontal velocity is then held, turned by `turn` (rad), with this much noise, and
        the push is only added up in `s.push` for `Engine._level`. Because the velocity no longer rests
        on attitude and accelerometer offset, later fixes cannot push their surprise into those."""
        p, v, q, bg, ba, bp = s.x
        omega, force = gyr - bg, acc - ba
        R = rotmat(q)
        a = R @ force + G_NED
        F = np.eye(N_STATE)
        F[0, 3] = F[1, 4] = F[2, 5] = dt
        F[_V, _TH] = -R @ _skew(force) * dt
        F[_V, 12:15] = -R * dt
        q_level, ring = self.accel_vrw ** 2, None
        if hold_q is not None:
            t0, w = s.push or (s.t, np.zeros(2))
            s.push = None if q_vel else (t0, w + a[:2] * dt)
            if s.match is not None:
                s.match = None if q_vel else (*s.match[:2], s.match[2] + complex(a[0], a[1]) * dt, s.match[3])
            if s.ring is not None and s.clone is None:
                # the push says how far it went, not which way: the answer is a ring around the held
                # track. w, d: speed gained and way made since the last fix; over all directions each
                # axis has half of their squares
                w, d = s.ring
                w1, d1 = w + a[:2] * dt, d + w * dt + 0.5 * a[:2] * dt * dt
                s.ring = (w1, d1)
                step = np.array([[1.0, dt], [0.0, 1.0]])
                old, new = (np.array([[y @ y, x @ y], [x @ y, x @ x]]) / 2 for x, y in ((w, d), (w1, d1)))
                ring = new - step @ old @ step.T
            a = np.array([0.0, 0.0, a[2]])
            F[3:5, _TH] = F[3:5, _BA] = 0.0
            q_level = hold_q
            if turn:
                c, k = np.cos(turn), np.sin(turn)
                F[3:5, 3:5] = [[c, -k], [k, c]]
                F[:2, 3:5] = dt * F[3:5, 3:5]
                v = np.r_[F[3:5, 3:5] @ v[:2], v[2]]
        if s.scatter is not None:
            s.scatter = (*s.scatter[:2], s.scatter[2] + v[:2] * dt + 0.5 * a[:2] * dt * dt, *s.scatter[3:])
        dq = dq_from_omega(omega, dt)
        s.x = [p + v * dt + 0.5 * a * dt * dt, v + a * dt, qnorm(qmul(q, dq)), bg, ba, bp]
        F[_TH, _TH] = rotmat(dq).T if self.exact_turn else _I3 - _skew(omega) * dt
        F[6, 9] = F[7, 10] = F[8, 11] = -dt
        P = F @ s.Pf @ F.T
        if ring is not None:
            for i in (0, 1):
                P[np.ix_([i, i + 3], [i, i + 3])] += ring
        d = P.ravel()[::N_STATE + 1]                     # a view of the diagonal
        d[3:5] += (q_level + q_vel) * dt
        d[5] += (self.accel_vrw ** 2 + q_vel) * dt
        d[6:9] += (self.gyro_arw ** 2 + q_att) * dt
        d[9:12] += self.gyro_bias_rw ** 2 * dt
        d[12:15] += self.accel_bias_rw ** 2 * dt
        d[I_BP] += self.baro_bias_rw_m ** 2 * dt
        s.Pf = P
        if s.clone is not None:
            c = list(s.clone)
            c[2] = F @ c[2]
            s.clone = c
        if s.mount is not None:
            s.mount = (*s.mount[:2], F @ s.mount[2])
        if s.slow_P is not None:
            F = wide(F)
            s.slow_P = F @ s.slow_P @ F.T
            fade = np.exp(-dt / self.slow_gps_s)
            s.slow_C = F @ s.slow_C * fade
            if s.clone is not None and s.slow_clone is not None:
                X, Y, Cc = s.slow_clone
                s.slow_clone = (F @ X, Y, Cc * fade)


def wide(T):
    """A 16-state matrix that leaves the two mounting angles alone."""
    out = np.eye(N_SLOW)
    out[:N_STATE, :N_STATE] = T
    return out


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
    s.Pf = P
    s.slow_C = s.slow_P = s.slow_clone = None       # see `BookFilter.slow_gps_s`
    s.mount = None                   # see `Engine._rolling`
    s.still_t = s.level_t = s.baro_t = s.mag_t = None
    s.ring = s.scatter = None        # see `BookFilter.propagate` and `Engine._scatter`
    s.push = s.match = s.anchor = None       # see `Engine._level`, `_match` and `_course_of`
    s.clone = None
    s.fix_t = s.fix_used_t = s.fix_speed = None
    s.reject = None                  # (count, time of first, last fix) while fixes are refused
    s.baro_n, s.baro_ready, s.mag_ready = 0, False, False
    s.baro_used = False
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
    window            builds the motion window that starts at a state; see `_open`
    hold_q            how unsteady the velocity is while the heading is not known and the
                      horizontal push therefore not used, m^2/s^3; None: always use it, as the book
    hold_turns        turn the held velocity with the gyro once GPS has been away for a while: right
                      for a body that turns with its path and keeps its speed, a walker
    hold_ring         the push, whose direction is not known, widens the stated error by as far as it
                      says the thing moved: right for what may speed away, not for a walking hand,
                      whose push is gait
    level_std         how much the speed may really change, when the push is held against gravity,
                      m/s per square root of a second; None: from hold_q
    match_heading     may the heading be learned from how push and GPS velocity line up; see `_match`"""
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
    hold_q: Optional[float] = None
    walking: bool = False
    hold_turns: bool = False
    hold_ring: bool = False
    level_std: Optional[float] = None
    gap_direction: Optional[Callable] = None
    thin_aux: bool = False
    match_heading: bool = True
    level_std_at: Optional[Callable[[float, float], float]] = None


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
                if self._thinned(s, o):
                    continue
                if o.t_measure_s > s.t + EPS:
                    self._advance(s, st, o.t_measure_s)
                self._observe(s, o)
        if st.t > s.t:
            self._advance(s, st, st.t)
        if not self.opt.exact_timing:
            for o in st.obs:
                if not self._thinned(s, o):
                    self._observe(s, o)
        self.state = s

    def _advance(self, s, st, t):
        if self.opt.window is not None:
            bias = s.x[3] if s.dir is None else s.dir.bias
            s.turned += float(rotmat(s.x[2])[2] @ (st.gyr - bias)) * (t - s.t)
        dt = t - s.t
        if self.opt.hold_q is None or s.heading_usable():
            s.push = s.match = s.ring = None
            self.ekf.propagate(s, st.gyr, st.acc, dt, st.q_att, st.q_vel)
            s.t = t
            return
        if self.opt.hold_ring and s.ring is None:
            s.ring = (np.zeros(2), np.zeros(2))
        turn = 0.0
        if self.opt.hold_turns and s.fix_used_t is not None and t - s.fix_used_t > 1.5:
            turn = float(rotmat(s.x[2])[2] @ (st.gyr - (s.x[3] if s.dir is None else s.dir.bias))) * dt
            if s.t - s.fix_used_t <= 1.5 and s.dir is not None and abs(s.dir.t - s.fix_used_t) <= EPS:
                # We know it is an outage only now. Include the turn since
                # the fix, including the interval spent waiting for the next.
                turn = s.dir.psi + s.turned - s.dir.turned - np.arctan2(s.x[1][1], s.x[1][0])
        self.ekf.propagate(s, st.gyr, st.acc, dt, st.q_att, st.q_vel, self.opt.hold_q, turn)
        s.t = t
        if s.push is not None and t - s.push[0] >= LEVEL_S - EPS and (
                s.fix_speed is None or s.fix_used_t is None or t - s.fix_used_t > 1.5 * LEVEL_S):
            self._level(s)                                 # otherwise the next fix does it, and knows more

    def _level(self, s, change=None):
        """While the heading is unknown the horizontal push is not used for the track, but it still
        shows which way is down: over a second it must add up to the change of speed, which is small.
        `change`: how large GPS says it can have been, m/s, when it has seen both ends."""
        (t0, w), s.push = s.push, None
        T = s.t - t0
        std = np.sqrt(self.opt.hold_q * T) if self.opt.level_std is None else self.opt.level_std * np.sqrt(T)
        if change is not None:
            std = min(std, change)
        R = rotmat(s.x[2])
        H = np.zeros((2, N_STATE))
        H[:, _TH] = -T * (_skew(np.r_[w / T, 0.0] - G_NED) @ R)[:2]
        H[:, _BA] = -T * R[:2]
        S = H @ s.Pf @ H.T + np.eye(2) * std ** 2
        if w @ np.linalg.solve(S, w) > 25.0:               # it is really speeding up
            return
        self._with(s, lambda: self.ekf.update(s, H, np.eye(2) * std ** 2, -w))

    def _level_at_fix(self, s, was):
        """`was`: the speed the fix before this one saw."""
        if s.push is None or s.fix_speed is None or s.t - s.push[0] < LEVEL_S - EPS or s.heading_usable():
            return
        if was is None:
            s.push = None
            return
        self._level(s, np.sqrt(2.0) * GPS_SPEED_STD + was + s.fix_speed)

    def _with(self, s, do):
        """Run an update that also reaches an open window and what is carried beside the filter."""
        if s.clone is not None:
            s.clone = list(s.clone)
        self.ekf.clone, self.ekf.side = s.clone, s
        try:
            do()
        finally:
            self.ekf.clone = self.ekf.side = self.ekf.slow_std = None

    # -- measurements ----------------------------------------------------------------
    def _thinned(self, s, o):
        # Test before splitting an IMU interval. An unused observation must
        # not change integration, and inserting an earlier reading may change
        # which of the later candidates should be used.
        if self.opt.gap_direction is not None:
            if o.sensor_id == CLOSE and s.clone is None:
                return True
            if o.sensor_id == OPEN and s.fix_used_t is not None and o.t_measure_s - s.fix_used_t < 1.5:
                # Carry the last observed travel direction without splitting
                # this IMU step just because a gap aid is armed.
                return True
        if not self.opt.thin_aux:
            return False
        if o.sensor_id == BARO:
            return s.baro_t is not None and o.t_measure_s < s.baro_t + 0.2 - 1e-6
        if o.sensor_id == MAG:
            return s.mag_t is not None and o.t_measure_s < s.mag_t + 1.0 - 1e-6
        return False

    def _observe(self, s, o):
        if o.sensor_id == REBASE:
            # With no absolute yaw a linearized heading correlation cannot
            # be carried across successive walking windows. This also
            # applies when no displacement aid is selected.
            if not s.north and s.clone is None and s.heading_var() > np.radians(45.0) ** 2:
                set_heading(s, 0.0, np.sqrt(s.heading_var()))
            return
        if o.sensor_id == CLOSE:
            return self._close(s, o.payload)
        if o.sensor_id == OPEN:
            return self._open(s, o.payload)
        counts = s.counts
        self._with(s, lambda: getattr(self, "_" + o.sensor_id[2:])(s, o.payload))
        if o.sensor_id == GPS:
            # The update or a recovery reset applied this fix iff it cleared
            # the rejection run. A rewind revisits the same receipt.
            decision = getattr(getattr(o.payload, "source", None), "decision", None)
            if decision is not None:
                decision.applied = s.reject is None
        elif o.sensor_id == BARO:
            s.baro_t = o.t_measure_s
        elif o.sensor_id == MAG and s.counts.get("mag_disturbed") == counts.get("mag_disturbed"):
            s.mag_t = o.t_measure_s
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
            inc = self.opt.window(inc, s)
            if inc is None:
                return
            if s.heading_var() > np.radians(45.0) ** 2:
                # The filter is linear in the heading error. While that may be any angle, a chain
                # of windows bends the heading further each time; one real recording (S1/TEST_01,
                # GPS bursts) went to infinity. So each window begins without the old link
                # between heading and speed.
                set_heading(s, 0.0, np.sqrt(s.heading_var()))
        if s.clone is not None:
            return s.flag("window_overlap")
        s.clone = [s.x[0], s.Pf, s.Pf, inc, rotmat(s.x[2])]
        s.slow_clone = None if s.slow_P is None else (s.slow_P, s.slow_P, s.slow_C)

    def weight_course(self, fix, last):
        """Weight the assumed zero climb in measurement order, also during replay and smoothing."""
        speed = getattr(getattr(fix, "source", None), "course_speed", None)
        if speed is None or self.opt.level_std_at is None:
            return fix, last
        if last is not None:
            fix = copy(fix)
            fix.vel_std = fix.vel_std.copy()
            fix.vel_std[2] = self.opt.level_std_at(speed, fix.t - last)
        return fix, fix.t

    def _gps(self, s, fix: GpsFix):
        # tried on a copy: a fix that is refused must leave no trace but its flag
        fix, level_t = self.weight_course(fix, s.level_t)
        new = s
        fast = fix.vel_ned is not None and np.hypot(*fix.vel_ned[:2]) > self.opt.course_min_ms
        shows = self._course_of(s, fix, fast)
        if shows is not None and s.heading_var() > np.radians(60.0) ** 2:
            new = s.copy()
            self._course(new, shows)
            self.ekf.clone, self.ekf.side = new.clone, new
        if new.slow_P is not None:
            now, slow = self._scatter(s, fix)
            self.ekf.slow_std = np.where(fix.pos_std < UNKNOWN_HEIGHT_STD, fix.pos_std, 0.0) * np.sqrt(slow)
        x, P, d2, _, refused, _, _ = self.ekf._gnss_update16(fix, new.x, new.Pf)
        if not refused:
            for k in ("flags", "counts", "clone", "north", "slow_C", "slow_P", "slow_clone", "mount", "push", "match"):
                setattr(s, k, getattr(new, k))
            s.level_t = level_t
            s.fix_t, s.nis = fix.t, d2
            s.x, s.Pf, s.reject, s.fix_used_t, s.ring = x, P, None, fix.t, None
            if s.slow_P is not None:
                s.scatter = now
            was, s.fix_speed = s.fix_speed, None if fix.vel_ned is None else float(np.hypot(*fix.vel_ned[:2]))
            if self.opt.hold_q is not None:
                self._level_at_fix(s, was)
            if (self.opt.match_heading and self.opt.hold_q is not None and fix.vel_ned is not None
                    and not s.heading_usable()):
                self._match(s, fix)
            if self.opt.gap_direction is not None:
                self.opt.gap_direction(s, fix)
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
                self._course(s, shows)
            move_to_fix(s, fix, self.ekf.lever_arm, speed_std=self.opt.top_speed)
            s.level_t = level_t
            if self.opt.gap_direction is not None:
                self.opt.gap_direction(s, fix)
            s.flag("position_reset_to_gps")

    def _scatter(self, s, fix):
        """(what to remember, share of the GPS error that is slow). Two fixes a second or more apart
        differ by the way made between them, which the track knows, and by the part of their errors that is
        new each time. If that part is as large as the accuracy the receiver states, nothing is left that
        could be slow; if the fixes fit together much better than stated, the rest is an error they share.
        That sum is only known if the receiver states it. An accuracy taken from the setup is a guess, and then
        what is new each time says nothing about how large the rest is: all of it stays slow."""
        here = (fix.t, fix.pos_ned[:2], np.zeros(2), fix.pos_std[0] ** 2)
        if s.scatter is None:
            return (*here, 0.0, 0.0), 1.0
        t0, z0, way, var0, n, new = s.scatter
        dt = fix.t - t0
        if dt >= SCATTER_S - EPS:
            if dt < 10.0 * SCATTER_S:                      # after a longer time the way is not known well
                off = fix.pos_ned[:2] - z0 - way
                by_speed = (s.Pf[3, 3] + s.Pf[4, 4]) / 2 * dt ** 2
                fade = np.exp(-dt / SCATTER_MEMORY_S)
                # pairs whose way is less sure than the fixes say little about the fixes
                trust = 1.0 / (1.0 + by_speed / (here[3] + var0)) ** 2
                n, new = n * fade + trust, new * fade + trust * (off @ off / 2 - by_speed) / (here[3] + var0)
            out = (*here, n, new)
        else:
            out = s.scatter
        if getattr(getattr(fix, "source", None), "assumed", False):
            return out, 1.0
        return out, 1.0 - min(max(new / (n + SCATTER_PRIOR), 0.0), 1.0)

    def _match(self, s, fix):
        """Heading from motion, when the motion shows it: the push the IMU felt, added up between two
        fixes, and the change of the GPS velocity are the same arrow seen in two frames. The angle between
        them is the heading error. It is taken only if, turned by that one angle, the push explains at
        least half of the velocity changes, so that using it is better than holding the velocity, and if
        unrelated motion would hardly ever agree as well. Smooth motion repeats itself from second to
        second, so it counts as fewer, separate seconds (Bartlett's rule). A drone passes within a minute. A device in a walking
        hand does not: its push is mostly gait and tilt, and its heading then stays unknown. Constant parts
        are left out (a tilt error looks like a steady push)."""
        v = complex(*fix.vel_ned[:2])
        if s.match is None:
            s.match = (fix.t, v, 0j, np.zeros(10, complex))
            return
        t0, v0, w, a = s.match
        dt = fix.t - t0
        if dt < MATCH_S - EPS:
            return
        if dt > 3.0 * MATCH_S:                             # GPS was away: begin the next pair here
            s.match = (fix.t, v, 0j, a)
            return
        u = v - v0
        # sums over the pairs, then the pair before this one
        a = np.r_[a[:8] * np.exp(-dt / MATCH_MEMORY_S) + np.array([
            1, w, u, abs(w) ** 2, abs(u) ** 2, w.conjugate() * u, a[8].conjugate() * w, a[9].conjugate() * u]), w, u]
        s.match = (fix.t, v, 0j, a)
        n = a[0].real
        ww, uu = a[3].real - abs(a[1]) ** 2 / n, a[4].real - abs(a[2]) ** 2 / n
        wu = a[5] - a[1].conjugate() * a[2] / n
        left = ww + uu - 2.0 * abs(wu)                     # of the velocity changes, once the push is turned
        if n < 10 or ww <= 0 or left > 0.5 * uu:
            return
        again = min(max(((a[6] - abs(a[1]) ** 2 / n) / ww * ((a[7] - abs(a[2]) ** 2 / n) / uu).conjugate()).real, 0.0), 0.99)
        separate = n * (1.0 - again) / (1.0 + again)
        if separate < 2.0 or (1.0 - min(abs(wu) ** 2 / (ww * uu), 1.0)) ** (separate - 1.0) > MATCH_CHANCE:
            return
        std = np.sqrt(max(left, 0.0) / max(2.0 * separate - 3.0, 1.0) / ww)
        if std > np.radians(20.0) / 2.0:
            return
        set_heading(s, float(np.angle(wu)), max(2.0 * std, np.radians(5.0)))
        s.moved = s.north = True
        s.match = None
        s.flag("heading_taken_from_motion")

    def _course_of(self, s, fix, fast):
        """A fix that shows the direction of travel of a vehicle: this one if it says its velocity and is
        moving, else one with the velocity worked out from a fix of the last seconds, once they lie far
        enough apart to show a direction. None: not a vehicle, or not moving."""
        if not self.opt.course_heading:
            return None
        if fix.vel_ned is not None:
            return fix if fast else None
        if s.anchor is None or fix.t - s.anchor.t > 5.0:
            s.anchor = fix
            return None
        way, dt = (fix.pos_ned - s.anchor.pos_ned)[:2], fix.t - s.anchor.t
        far, off = float(np.hypot(*way)), float(np.hypot(fix.pos_std[0], s.anchor.pos_std[0]))
        if dt <= 0 or far < self.opt.course_min_ms * dt or off > np.radians(20.0) * far:
            return None
        return GpsFix(fix.t, fix.pos_ned, fix.pos_std, np.r_[way / dt, 0.0], np.full(3, off / dt))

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
            P = s.Pf.copy()
            P[I_BP, :] = P[2, :]
            P[:, I_BP] = P[:, 2]
            P[I_BP, I_BP] = P[2, 2] + std ** 2
            s.Pf = P
            if s.slow_P is not None:
                T = np.eye(N_STATE)
                T[I_BP, I_BP], T[I_BP, 2] = 0.0, 1.0
                T = wide(T)
                s.slow_C, s.slow_P = T @ s.slow_C, T @ s.slow_P @ T.T
            if s.clone is not None:
                cross = s.clone[2].copy()
                cross[I_BP, :] = cross[2, :]
                s.clone[2] = cross
            s.baro_ready = True
            return
        H = np.zeros((1, N_STATE))
        H[0, 2], H[0, I_BP] = -1.0, 1.0
        innov = np.array([h + s.x[0][2] - s.x[5]])
        if innov[0] ** 2 > 100.0 * ((H @ s.Pf @ H.T)[0, 0] + std ** 2):
            s.flag("baro_outlier_refused")
            s.baro_n += 1
            if s.baro_n >= 10:
                s.baro_ready, s.baro_n = False, 0
                s.flag("baro_reset")
            return
        s.baro_n = 0
        self.ekf.update(s, H, np.array([[std ** 2]]), innov)
        s.baro_used = True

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
        var = float(row @ s.Pf[_TH, _TH] @ row)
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

    def _still(self, s, last_active):
        if s.fix_speed is not None and s.fix_speed > self.opt.still_max_ms:
            # For walking, a transition from motion to sustained quiet after
            # losing GPS can supersede an old speed. A smooth ride alone cannot.
            if (not self.opt.walking or last_active is None or s.fix_used_t is None
                    or last_active <= s.fix_used_t or s.t - last_active < 1.5):
                return
        H = np.zeros((3, N_STATE))
        H[:, _V] = _I3
        R = _I3 * self.opt.still_std_ms ** 2
        v = s.x[1]
        if v @ np.linalg.solve(s.Pf[_V, _V] + R, v) > 25.0:
            return s.flag("stillness_contradicts_track")
        self.ekf.update(s, H, R, -v)
        s.still_t = s.t
        s.counts = {**s.counts, "zero_velocity_used": s.counts.get("zero_velocity_used", 0) + 1}

    def _rolling(self, s, omega):
        """A wheeled vehicle goes where it points: no speed sideways, none up or down out of its floor.
        `omega`: (gyro reading in body axes, rad/s; time between two such updates, s).

        How it is mounted is not known, and a mount two degrees askew is 1 m/s "sideways" at 30 m/s, the
        same way all day. Called noise, that would turn a true heading false. So the two angles that matter,
        heading and pitch of the sensor against the vehicle, are estimated beside the filter (`mount`: the
        angles, their covariance, and their covariance with the state), and only what really changes from
        second to second is noise: tyre slip in a bend, the turn times the distance to the rear axle,
        the body moving on its springs. Off while the heading is unknown (it would fix a wrong one for
        good), when slow (standing still says nothing about direction), and past the grip of the tyres."""
        omega, every = omega
        v = s.x[1]
        speed = float(np.hypot(v[0], v[1]))
        if s.mount is None or speed < self.opt.course_min_ms or not s.heading_usable():
            return
        R = rotmat(s.x[2])
        rate = abs(float(R[2] @ (omega - s.x[3])))
        if rate * speed > GRIP_MS2:
            return
        m, Pm, C = s.mount
        vb = R.T @ v
        M = mount_matrix(m)
        y = (M @ vb)[1:]
        H = np.zeros((2, N_STATE))
        H[:, _V] = (M @ R.T)[1:]
        H[:, _TH] = (M @ _skew(vb))[1:]
        e = 1e-4
        Hm = np.stack([((mount_matrix(m + d) - mount_matrix(m - d)) @ vb)[1:] / (2 * e) for d in e * np.eye(2)], 1)
        side = np.sqrt((speed * SLIP * rate * speed) ** 2 + (speed * CRAB) ** 2 + (rate * REAR_AXLE_M) ** 2
                       + SWAY_MS ** 2)
        up = np.sqrt((speed * DIVE) ** 2 + SWAY_MS ** 2)
        Rn = np.diag([side ** 2, up ** 2]) * max(1.0, ROLLING_S / every)
        PH, CH = s.Pf @ H.T + C @ Hm.T, C.T @ H.T + Pm @ Hm.T
        S = H @ PH + Hm @ CH + Rn
        if y @ np.linalg.solve(S, y) > 25.0:
            return s.flag("rolling_refused")               # skidding, or not mounted as believed
        K, Km = np.linalg.solve(S, PH.T).T, np.linalg.solve(S, CH.T).T
        if s.slow_P is not None:
            self.ekf._carry_slow(s, K, H, Km=Km, Hm=Hm)
        P = s.Pf - K @ S @ K.T
        s.x, s.Pf = inject(s.x, -K @ y), 0.5 * (P + P.T)
        Pm = Pm - Km @ S @ Km.T
        s.mount = (m - Km @ y, 0.5 * (Pm + Pm.T), C - K @ S @ Km.T)
        s.counts = {**s.counts, "rolling_used": s.counts.get("rolling_used", 0) + 1}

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
        dx, P, _, S, d2 = cloned_increment_update(
            s.x[0], p_i, s.Pf, cross, P_i, inc.C_w_n, inc.z_m, inc.R_m, C, n_state=N_STATE)
        if inc.gate_chi2 is not None and d2 > inc.gate_chi2:
            return s.flag("window_refused")
        if s.slow_P is not None and s.slow_clone is not None:
            Hj, Hi = fixed_frame_increment_H(inc.C_w_n, n_state=N_STATE)
            s.clone = ()                                  # the pair is still there for this one step
            self.ekf._carry_slow(s, np.linalg.solve(S, Hj @ s.Pf + Hi @ cross.T).T, Hj, None, Hi)
            s.clone = s.slow_clone = None
        s.x, s.Pf = inject(s.x, dx), _reset_current_covariance(P, dx)
        s.counts = {**s.counts, "window_used": s.counts.get("window_used", 0) + 1}


def move_to_fix(s: FilterState, fix: GpsFix, lever_arm, extra_std=0.0, speed_std=5.0):
    """Put position and velocity on a fix and forget what they were. `speed_std`: what is known
    of the velocity if the fix does not say, m/s."""
    v = np.zeros(3) if fix.vel_ned is None else np.asarray(fix.vel_ned, float)
    p = fix.pos_ned - rotmat(s.x[2]) @ lever_arm
    std = np.array(fix.pos_std, float)
    if std[2] >= NO_HEIGHT_STD:                           # the fix has no height: keep ours
        p[2], std[2] = s.x[0][2], np.sqrt(s.Pf[2, 2])
    s.x = [p, v, *s.x[2:]]
    P = s.Pf.copy()
    P[:6, :] = 0.0
    P[:, :6] = 0.0
    vs = np.full(3, speed_std) if fix.vel_ned is None else np.asarray(fix.vel_std, float)
    P[range(6), range(6)] = np.r_[std ** 2 + extra_std ** 2, vs ** 2]
    s.Pf, s.clone, s.reject, s.push, s.ring, s.scatter = P, None, None, None, None, None
    if s.slow_P is not None:                              # the position is this fix, slow error and all
        s.slow_C, s.slow_P = s.slow_C.copy(), s.slow_P.copy()
        s.slow_C[:6], s.slow_P[:6], s.slow_P[:, :6] = 0.0, 0.0, 0.0
        s.slow_C[range(3), range(3)] = np.where(std < UNKNOWN_HEIGHT_STD, std, 0.0)
    if s.mount is not None:
        C = s.mount[2].copy()
        C[:6] = 0.0
        s.mount = (*s.mount[:2], C)
    s.fix_t = s.fix_used_t = fix.t
    s.fix_speed = None if fix.vel_ned is None else float(np.hypot(v[0], v[1]))


def heading_from_course(s: FilterState, fix: GpsFix, min_ms=3.0, std_rad=np.radians(20.0)):
    """For an IMU whose Forward axis points along a vehicle: heading = direction of travel."""
    if fix.vel_ned is None or np.hypot(*fix.vel_ned[:2]) < min_ms:
        return
    x = rotmat(s.x[2])[:, 0]
    turn = np.arctan2(fix.vel_ned[1], fix.vel_ned[0]) - np.arctan2(x[1], x[0])
    if s.mount is None:
        set_heading(s, turn, std_rad)
    else:                                                 # sensor heading = course + how it is mounted
        m, Pm, _ = s.mount
        off = float(np.max(fix.vel_std[:2]) / np.hypot(*fix.vel_ned[:2]))
        set_heading(s, turn + m[0], np.hypot(np.sqrt(Pm[0, 0]), off))
        C = s.mount[2].copy()
        C[_TH] += np.outer(rotmat(s.x[2])[2], Pm[0])
        s.mount = (m, Pm, C)
        if s.slow_P is not None:
            W = np.eye(N_SLOW)
            W[_TH, N_STATE] = rotmat(s.x[2])[2]
            s.slow_C, s.slow_P = W @ s.slow_C, W @ s.slow_P @ W.T
    s.moved = s.north = True
    s.flag("heading_taken_from_course")


def set_heading(s: FilterState, turn_rad, std_rad):
    """Turn the attitude about the vertical and restate how well the heading is known.
    Roll and pitch, and what is known about them, are left alone."""
    q = qnorm(qmul(np.array([np.cos(turn_rad / 2), 0, 0, np.sin(turn_rad / 2)]), s.x[2]))
    r = rotmat(q)[2]                                      # the vertical, in body axes
    T = np.eye(N_STATE)
    T[_TH, _TH] -= np.outer(r, r)
    P = T @ s.Pf @ T.T
    P[_TH, _TH] += np.outer(r, r) * std_rad ** 2
    s.x = [*s.x[:2], q, *s.x[3:]]
    s.Pf, s.clone, s.push = P, None, None
    if s.slow_P is not None:
        W = wide(T)
        s.slow_C, s.slow_P = W @ s.slow_C, W @ s.slow_P @ W.T
    if s.mount is not None:
        s.mount = (*s.mount[:2], T @ s.mount[2])


def mount_matrix(m):
    """Sensor axes to vehicle axes. m: heading and pitch of the sensor against the vehicle, rad."""
    (c, k), (d, j) = (np.cos(m[0]), np.sin(m[0])), (np.cos(m[1]), np.sin(m[1]))
    return np.array([[c, -k, 0.0], [k, c, 0.0], [0.0, 0.0, 1.0]]) @ np.array([[d, 0.0, j], [0.0, 1.0, 0.0], [-j, 0.0, d]])


def unknown_mount(std_rad):
    return np.zeros(2), np.eye(2) * std_rad ** 2, np.zeros((N_STATE, 2))


def tilt_heading_cov(q, tilt_std, heading_std):
    """3x3 attitude covariance in body axes from a tilt and a true (vertical) heading std."""
    r = rotmat(q)[2]
    vert = np.outer(r, r)
    return (_I3 - vert) * tilt_std ** 2 + vert * heading_std ** 2
