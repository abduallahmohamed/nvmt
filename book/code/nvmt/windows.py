"""One-second motion windows: wheel speed, or a gap aid, turned into a distance travelled.

The filter calls `Windows.build` each time it passes the start of a window, also when it goes
back because data came late. So a window always rests on the corrected track."""
from __future__ import annotations

from bisect import bisect_right

import numpy as np

from sim.tracker import dq_from_omega, qmul, qnorm, rotmat

from . import engine as E
from .errors import ConfigError

WINDOW_S = 1.0
MAX_WHEEL_GAP_S = 0.5                     # wheel readings further apart than this are a hole
# The seconds inside one GPS gap err together, not independently, so each one is trusted
# less. 60 makes the stated error match the real one (mean squared ratio 1.0 to 1.3) over
# 60 s gaps on ONE validation walk, ULISS S1/TEST_03; the test walks were not used.
GAP_AID_VARIANCE = 60.0
GAP_AIDS = ("none", "hold_speed", "learned")


class Windows:
    """Schedules and builds the windows of one tracker."""

    def __init__(self, gap_aid, wheel, min_speed_ms, history_s):
        self.gap_aid, self.wheel, self.min_speed = gap_aid, wheel, min_speed_ms
        self.learned = None
        if gap_aid == "learned":
            from .stages import LearnedMotion
            self.learned = LearnedMotion()
        self.lag = 0.1 + max(0.0, wheel.lag_s) if wheel is not None else 0.0
        self.keep_s = max(history_s, 0.0) + WINDOW_S + self.lag + 1.0
        self.speeds: list = []                # (t, m/s) from the wheels, in time order
        self.next = None
        self.engine: E.Engine = None

    def restart(self, engine):
        self.engine, self.next = engine, None

    def add_speed(self, t, v):
        """A wheel reading. One that comes after its window was built has it built again."""
        # Store receiver stamps, but replay on the IMU clock. A new right
        # interpolation endpoint also changes the interval just before it.
        i = bisect_right(self.speeds, (t, v))
        prev = self.speeds[i - 1][0] if i else t - MAX_WHEEL_GAP_S
        self.speeds.insert(i, (t, v))
        while self.speeds[0][0] < self.speeds[-1][0] - self.keep_s - 1.0:
            del self.speeds[0]
        first = max(prev, t - MAX_WHEEL_GAP_S) - self.wheel.lag_s
        if self.next is not None and first < self.next - E.EPS:
            self.engine.replay_from(first - WINDOW_S)

    def step(self, t):
        """Once a second, hand the filter the window that has just become complete."""
        if self.next is None:
            self.next = t
            return
        w0 = self.next
        if t < w0 + WINDOW_S + self.lag:
            return
        self.next = w0 + WINDOW_S if t < w0 + 2.5 * WINDOW_S else t
        self.engine.add_many([E.obs(E.OPEN, w0, w0), E.obs(E.CLOSE, w0 + WINDOW_S, w0)], derived=True)

    # ---------------------------------------------------------------- building
    def build(self, w0, s):
        """The `sim.tracker.WindowIncrement` for the second after state `s`, or None."""
        psi = self._direction(s)
        if psi is None:
            return None
        return self._wheel_window(w0, s, *psi) if self.wheel else self._gap_window(w0, s, *psi)

    def _direction(self, s, fix=None):
        """(direction of travel now, its std), rad; taken from the track while GPS is good."""
        v = s.x[1]
        speed = float(np.hypot(v[0], v[1]))
        # A filtered velocity lags a turn. Use the latest accepted Doppler
        # course if its direction is resolved, retaining the filtered speed.
        std = float(np.sqrt((s.P[3, 3] + s.P[4, 4]) / 2))
        if fix is not None and speed <= self.min_speed:
            s.dir = None
        if fix is not None and fix.vel_ned is not None:
            measured = np.linalg.norm(fix.vel_ned[:2])
            noise = max(fix.vel_std[:2])
            if measured > max(self.min_speed, 3 * noise):
                v, std = fix.vel_ned, max(std, noise * speed / measured)
        if s.fix_used_t is not None and s.t - s.fix_used_t < 1.5 and speed > self.min_speed:
            s.dir = E.Direction(s.t, float(np.arctan2(v[1], v[0])), s.turned, s.x[3],
                                float(np.sqrt(s.P[11, 11])),
                                std / speed, speed)
        d = s.dir
        if d is None:
            return None
        return (d.psi + s.turned - d.turned, float(np.hypot(d.std, d.bias_std * (s.t - d.t))))

    def _ahead(self, w0, s, t1):
        """Samples from w0 to t1 and the attitude at each, carried by the gyro from `s`."""
        ts, gyr, acc = self.engine.samples(w0, t1)
        q, t, quats = s.x[2], w0, []
        for tk, g in zip(ts, gyr):
            q = qnorm(qmul(q, dq_from_omega(g - s.dir.bias, tk - t)))
            t = tk
            quats.append(q)
        return ts, gyr, acc, quats

    def _wheel_window(self, w0, s, psi, off):
        from prediction.increments import can_increments
        w = self.wheel
        # the car turns during the second: its straight-line displacement points along the
        # direction half way through
        ts, gyr, _, quats = self._ahead(w0, s, w0 + WINDOW_S / 2)
        turn, t = 0.0, w0
        for tk, g, q in zip(ts, gyr, quats):
            turn += float(rotmat(q)[2] @ (g - s.dir.bias)) * (min(tk, w0 + WINDOW_S / 2) - t)
            t = tk
        inc = []
        if len(self.speeds) >= 2:
            ts, v = np.array(self.speeds).T
            # `can_increments` adds up the readings that fall inside the second. A slow stream (20
            # a second) then misses up to a twentieth of the way at the ends, so it gets readings
            # at the very ends of the second and in between, drawn from the real ones
            ts = ts - w.lag_s
            at = np.linspace(w0, w0 + WINDOW_S, 101)
            near = (ts >= at[0] - MAX_WHEEL_GAP_S) & (ts <= at[-1] + MAX_WHEEL_GAP_S)
            known = ts[near]
            if len(known) >= 2 and known[0] <= at[0] + 0.05 and known[-1] >= at[-1] - 0.15 \
                    and np.diff(known).max() <= MAX_WHEEL_GAP_S:
                u = np.interp(at, known, v[near])
                inc = can_increments(at, u, w0, w0 + WINDOW_S, scale=w.scale, lag_s=0.0,
                                     heading_rad_at=lambda _: psi + turn, sigma_along_m=w.sigma_along_m,
                                     sigma_cross_m=np.hypot(w.sigma_cross_m, off * float(np.mean(u))))
        if not inc:
            s.flag("wheel_no_data")
            return None
        return inc[0]

    def _gap_window(self, w0, s, psi, off):
        """GPS missing: one second of motion from the gap aid."""
        if s.fix_used_t is not None and w0 - s.fix_used_t < 1.5:
            return None                                  # with GPS it only makes things worse
        if s.still_t is not None and w0 - s.still_t < 0.3:
            return None                                  # do not reapply the pre-stop speed
        if self.learned is None:
            from prediction.increments import cv_increments
            inc = cv_increments([w0], [psi], s.dir.speed)[0]
        else:
            ts, gyr, acc, quats = self._ahead(w0, s, w0 + WINDOW_S)
            if len(ts) < 25:
                s.flag("learned_needs_25_hz")
                return None
            inc = self.learned.window(ts, gyr, acc, rotmat(s.x[2]), quats, psi)
            inc.t_start, inc.t_end = w0, w0 + WINDOW_S
        inc.R_m[1, 1] += (off * inc.z_m[0]) ** 2
        inc.R_m[:2, :2] *= GAP_AID_VARIANCE
        return inc


def check(gap_aid, platform_name, wheel, plat):
    """Refuse combinations that cannot work."""
    if gap_aid not in GAP_AIDS:
        raise ConfigError(f"gap_aid must be one of: {', '.join(GAP_AIDS)}.")
    if gap_aid == "learned" and not platform_name.startswith("person"):
        raise ConfigError('gap_aid "learned" was trained on hand-held walking only: use it with '
                          'platform "person".')
    if wheel is not None and not plat["course_heading"]:
        raise ConfigError("wheel speed needs a platform whose Forward axis points where it "
                          'travels: platform "car", or course_heading: true in your own.')
    if wheel is not None and gap_aid != "none":
        raise ConfigError("wheel speed already carries the track through GPS gaps: set "
                          "gap_aid to none.")
