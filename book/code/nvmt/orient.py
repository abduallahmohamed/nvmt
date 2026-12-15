"""Which way the device points, without any position: gyro, gravity and (if you have one) a
compass, one sample at a time.

The filters are the book's (Chapter 4, `sim.attitude`). The book runs them over whole
recordings; `_step_*` below are single steps of the same loops, built from the same functions,
and `tests/test_nvmt_orient.py` holds them to the originals number for number. New here: steps
of any length, the compass checks done live, and a stated heading error.

Inside this file the Earth frame is the book's Chapter 4 one, x East, y North, z Up.
"""
from __future__ import annotations

from collections import deque
from typing import Optional

import numpy as np

from sim import attitude as A

from .engine import MIN_HORIZONTAL
from .errors import ConfigError

UNKNOWN = np.pi / np.sqrt(3.0)                       # every direction equally likely: 104 deg
_TO_NED = np.array([[0.0, 1, 0], [1, 0, 0], [0, 0, -1]])
NORM_GATE_UT = 8.0                                   # sim.pipeline.PipelineConfig.mag_gate_uT
DIP_GATE = np.radians(15.0)
HOLD_S = 0.3                                         # a compass reading is carried this long
REFERENCE_S = 30.0                                   # "normal" field: median of this long
MAG_EVERY_S = 1.0                                    # compass errors last for seconds
SCALE_ERROR = 0.01                                   # gyro scale: 1 % of every turn


class LiveAttitude:
    """One attitude filter with its compass checks.

    kind        "madgwick", "mahony", "mekf" or "vqf"; "vqf" needs `pip install vqf`
    gating      refuse compass readings whose size or dip is not the usual one, and (for the
                book's three filters) gravity readings taken while the device is pushed
    mag_std     trust in a compass heading, rad (1 sigma)
    gyro_arw    gyro noise, rad/s per sqrt(Hz)
    acc_gate    leave out gravity readings that differ from 1 g by more than this share
    start       "sensors", or "flat": begin level and facing North and let the filter find out"""

    def __init__(self, kind="madgwick", gating=True, mag_std=np.radians(10.0), gyro_arw=1e-3,
                 acc_gate: Optional[float] = None, start="sensors", params: Optional[dict] = None):
        if acc_gate is not None and not (isinstance(acc_gate, (int, float)) and acc_gate > 0):
            raise ConfigError("attitude_gate must be a share of g such as 0.1, or none.")
        self.flat = start == "flat"
        self.kind, self.gating, self.mag_std, self.arw = kind, gating, mag_std, gyro_arw
        params = dict(params or {})
        if kind == "vqf":
            try:
                import vqf
            except ImportError as e:
                raise ConfigError('attitude "vqf" needs the vqf package: pip install "nvmt[vqf]"') from e
            self.vqf_params = dict({} if gating else {"magDistRejectionEnabled": False}, **params)
            self.vqf_class, self.f = vqf.VQF, None
        else:
            cls = {"madgwick": A.MadgwickFilter, "mahony": A.MahonyFilter, "mekf": A.MEKF}[kind]
            self.f = cls(**{"acc_gate": acc_gate, **params})
        self.b = np.zeros(3)                     # Mahony's and the MEKF's own gyro offset
        self.P = np.diag([A.MEKF.P0_att] * 3 + [A.MEKF.P0_bias] * 3)
        self.q = self.vqf = None
        self.north = False                       # has a compass ever set the heading?
        self.held = None                         # (age s, compass reading turned to now)
        self.recent: deque = deque()             # (t, size, dip) for the normal field
        self.t_mag = -np.inf
        self.H = np.zeros((2, 2))                # heading error and gyro offset error

    # -------------------------------------------------------------- start
    def start(self, acc, bias_std):
        """Level the device on a gravity reading. The heading starts at 0 and is unknown, also when
        it was known before a hole in the data: how far the device turned in it nobody saw."""
        self.b, self.vqf, self.north, self.held, self.t_mag = np.zeros(3), None, False, None, -np.inf
        self.P = np.diag([A.MEKF.P0_att] * 3 + [A.MEKF.P0_bias] * 3)
        self.recent.clear()
        if self.flat:
            up = np.array([0.0, 0.0, -1.0])      # Down axis down, Forward North
            self.q = A._init_state(up, None)
        else:
            self.q = A._init_state(np.asarray(acc, float), None)
        self._turn(np.pi / 2 - self._azimuth(np.array([1.0, 0, 0])))
        self.H = np.diag([0.0, float(bias_std) ** 2])

    def _azimuth(self, body):
        """Direction of a body vector, counter-clockwise from East, rad."""
        v = A.rotmat(self.q) @ body
        return float(np.arctan2(v[1], v[0]))

    def _turn(self, angle):
        self.q = A.qnorm(A.qmul(np.array([np.cos(angle / 2), 0, 0, np.sin(angle / 2)]), self.q))

    # -------------------------------------------------------------- compass
    def check(self, t, m):
        """True if the field looks normal: its size and its dip are what they were lately."""
        size = float(np.linalg.norm(m))
        level = A.rotmat(self.q) @ m
        if np.hypot(level[0], level[1]) < MIN_HORIZONTAL * size:
            return False                         # it points up or down: no direction in it
        dip = float(-np.arcsin(np.clip((A.rotmat(self.q) @ m)[2] / size, -1, 1)))
        if not self.recent or t - self.recent[-1][0] >= 0.1:
            self.recent.append((t, size, dip))
            while self.recent[0][0] < t - REFERENCE_S:
                self.recent.popleft()
        if not self.gating:
            return True
        _, s, d = np.median(np.array(self.recent), axis=0)
        return abs(size - s) < NORM_GATE_UT and abs(dip - d) < DIP_GATE

    def add_mag(self, t, m):
        """Use one calibrated reading (micro-tesla, body axes)."""
        if self.flat and not self.north:
            off = abs((self._azimuth(m) - np.pi / 2 + np.pi) % (2 * np.pi) - np.pi)
            if off < self.mag_std:               # the filter has turned to North by itself
                self.north, self.t_mag, self.H[0, 0] = True, t, self.mag_std ** 2
        elif not self.north or self.H[0, 0] > np.radians(30.0) ** 2:
            # too far off for the filter's small corrections: turn to North at once
            self._turn(np.pi / 2 - self._azimuth(m))
            self.vqf = None
            self.H[0, 0], self.H[0, 1], self.H[1, 0] = self.mag_std ** 2, 0.0, 0.0
            self.north, self.t_mag = True, t
        elif t - self.t_mag >= MAG_EVERY_S - 1e-6:
            K = self.H[:, 0] / (self.H[0, 0] + self.mag_std ** 2)
            self.H = self.H - np.outer(K, self.H[0])
            self.t_mag = t
        self.held = (0.0, np.asarray(m, float))

    # -------------------------------------------------------------- one IMU sample
    def step(self, gyr, acc, dt, extra_var=0.0):
        """Gyro (rad/s, offset already removed) and accelerometer (m/s^2) over `dt` seconds."""
        mag = None
        if self.held is not None:
            age, m = self.held
            if age > 0:                          # the device turned since: so did the field in it
                m = A.rotmat(A.dq_from_omega(gyr, dt)).T @ m
            mag = m if age == 0 or self.kind != "mekf" else None       # it counts every reading
            age += dt
            self.held = (age, m) if age < HOLD_S else None
        if self.kind == "vqf":
            self._step_vqf(gyr, acc, mag, dt)
        else:
            getattr(self, "_step_" + self.kind)(gyr, acc, mag, dt)
        rate = float(np.linalg.norm(gyr))
        F = np.array([[1.0, -dt], [0.0, 1.0]])
        self.H = F @ self.H @ F.T
        self.H[0, 0] += self.arw ** 2 * dt + (SCALE_ERROR * rate) ** 2 * dt + extra_var

    def _step_madgwick(self, gyr, acc, mag, dt):
        q, f = self.q, self.f
        qdot = 0.5 * A.qmul(q, np.array([0.0, *gyr]))
        an = np.linalg.norm(acc)
        if an > 1e-6 and A._acc_trusted(acc, f.acc_gate):
            grad = (A._madgwick_grad_imu(q, acc / an) if mag is None
                    else A._madgwick_grad_marg(q, acc / an, mag / np.linalg.norm(mag)))
            ng = np.linalg.norm(grad)
            if ng > 1e-12:
                qdot = qdot - f.beta * grad / ng
        self.q = A.qnorm(q + qdot * dt)

    def _step_mahony(self, gyr, acc, mag, dt):
        q, f, e = self.q, self.f, np.zeros(3)
        an = np.linalg.norm(acc)
        if an > 1e-6 and A._acc_trusted(acc, f.acc_gate):
            e += np.cross(acc / an, A.rotate_nav_to_body(q, A.G_REF_ENU))
        if mag is not None:
            m = mag / np.linalg.norm(mag)
            h = A.rotmat(q) @ m
            ref = np.array([0.0, np.hypot(h[0], h[1]), h[2]])
            e += np.cross(m, A.rotate_nav_to_body(q, ref / np.linalg.norm(ref)))
        self.b = self.b - f.ki * e * dt
        self.q = A.qnorm(A.qmul(q, A.dq_from_omega(gyr - self.b + f.kp * e, dt)))

    def _step_mekf(self, gyr, acc, mag, dt):
        f = self.f
        omega = gyr - self.b
        q = A.qnorm(A.qmul(self.q, A.dq_from_omega(omega, dt)))
        F = np.eye(6)
        F[0:3, 0:3] = np.eye(3) - A._skew(omega) * dt
        F[0:3, 3:6] = -np.eye(3) * dt
        P = F @ self.P @ F.T + np.diag([f.gyro_arw ** 2 * dt] * 3 + [f.gyro_bias_rw ** 2 * dt] * 3)
        an = np.linalg.norm(acc)
        if an > 1e-6 and A._acc_trusted(acc, f.acc_gate):
            P, dq, db = f._update(q, P, acc / an, A.G_REF_ENU, f.acc_noise ** 2)
            q, self.b = A.qnorm(A.qmul(q, dq)), self.b + db
        if mag is not None:
            m = mag / np.linalg.norm(mag)
            h = A.rotmat(q) @ m
            ref = np.array([0.0, np.hypot(h[0], h[1]), h[2]])
            P, dq, db = f._update(q, P, m, ref / np.linalg.norm(ref), f.mag_noise ** 2)
            q, self.b = A.qnorm(A.qmul(q, dq)), self.b + db
        self.q, self.P = q, P

    def _step_vqf(self, gyr, acc, mag, dt):
        """VQF keeps its own Earth frame, so only its turns are used: `q` follows them. It
        assumes a fixed rate; it is made again when the rate changes by more than 20 %."""
        if self.vqf is None or not 0.8 < dt / self.vqf_dt < 1.25:
            self.vqf_rate = deque(maxlen=20) if self.vqf is None else self.vqf_rate
            self.vqf_rate.append(dt)
            typical = float(np.median(self.vqf_rate))
            if self.vqf is None or not 0.8 < typical / self.vqf_dt < 1.25:
                self.vqf_dt, self.vqf = typical, self.vqf_class(typical, **self.vqf_params)
                self.vqf_new, self.vqf_rate = True, deque(maxlen=20)
        gyr = np.ascontiguousarray(gyr * (dt / self.vqf_dt))      # the same turn in its step
        acc = np.ascontiguousarray(acc, float)
        if mag is None:
            self.vqf.update(gyr, acc)
        else:
            self.vqf.update(gyr, acc, np.ascontiguousarray(mag, float))
        z = self.vqf.getQuat9D() if mag is not None or self.north else self.vqf.getQuat6D()
        if self.vqf_new and not self.north:      # keep the heading that was shown before
            R0, R1 = A.rotmat(self.q) @ A.rotmat(A.dq_from_omega(gyr, self.vqf_dt)), A.rotmat(z)
            D = R0 @ R1.T
            self.vqf_shift = float(np.arctan2(D[1, 0] - D[0, 1], D[0, 0] + D[1, 1]))
        self.vqf_new = False
        a = 0.0 if self.north else self.vqf_shift
        self.q = A.qmul(np.array([np.cos(a / 2), 0, 0, np.sin(a / 2)]), z)

    # -------------------------------------------------------------- output
    @property
    def quat_ned(self):
        """Attitude as the rest of nvmt writes it: Forward-Right-Down to North-East-Down."""
        return A._quat_from_rotmat(_TO_NED @ A.rotmat(self.q))

    @property
    def drift_std(self):
        """1-sigma error of the heading against its reference (North, or the start), rad."""
        return float(np.sqrt(max(self.H[0, 0], 0.0)))
