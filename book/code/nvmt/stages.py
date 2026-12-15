"""Optional stages around the filter. Each one calls the book's module for the maths.

conditioning        sim.conditioning.IMUConditioner on a sliding window (Chapter 3)
online hard iron    the recursive fit and the seed rule of 02_mag_online_calibration.py
satellites          sim.gnss_conditioning.GNSSConditioner (Chapter 5)
learned motion      sim.learned_motion with the book's trained weights (Chapter 8)
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

from sim.conditioning import (HEALTH_RAIL, HEALTH_RECONSTRUCTED, HEALTH_UNRECOVERABLE,
                              ConditioningConfig, IMUConditioner, lms_canceler,
                              oscillator_reference, running_median, spectral_subtraction)

from .errors import ConfigError
from .guard import number


# --------------------------------------------------------------------------
# conditioning
# --------------------------------------------------------------------------
@dataclass
class Conditioning:
    """Clean the IMU before the filter sees it. Off unless you ask for it.

    spikes      "none"; "hampel" (replace samples far from the local median; true means this);
                "median" (replace every sample by the median of three)
    vibration   "none"; "notch" (remove one steady line at notch_hz; giving notch_hz alone means
                this); "lms" (follow a line near notch_hz as it drifts) or "spectral" (subtract
                the spectrum of the first quiet_s seconds). The last two need the whole
                recording: they work in `nvmt.run`, not live
    clipping    rebuild short clipped stretches, mark long ones as not usable

    COST: these methods look at samples AFTER the one they clean, so the track runs
    late by `delay_samples` + up to `block` samples.

    WARNING: `spikes` is for taps and glitches. A footstep or a quick turn of the hand
    looks like a spike too: on the book's two real walks "hampel" changed 10 to 18 % of the
    samples and made the track WORSE (walking median 0.7 m to 1.0 m on one, 6 m to 26 m
    with the track lost for a while on the other). Compare before you keep it on."""
    spikes: object = "none"
    notch_hz: Optional[float] = None
    vibration: Optional[str] = None
    clipping: bool = False
    quiet_s: float = 5.0
    window: int = 200
    block: int = 8

    def __post_init__(self):
        from .options import choice
        if isinstance(self.spikes, bool) or self.spikes is None:
            self.spikes = "hampel" if self.spikes else "none"
        choice("spikes", self.spikes)
        if self.vibration is None:
            self.vibration = "none" if self.notch_hz is None else "notch"
        choice("vibration", self.vibration)
        choice("clipping", self.clipping)
        if self.vibration in ("notch", "lms") and not (self.notch_hz and self.notch_hz > 0):
            raise ConfigError(f"conditioning.vibration {self.vibration!r} needs notch_hz, the frequency of "
                              "the line in Hz.")
        for name in ("notch_hz", "quiet_s"):
            v = getattr(self, name)
            if v is not None and (number(v) is None or v <= 0):
                raise ConfigError(f"conditioning.{name} must be a number above zero, got {v!r}.")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (self.window, self.block)) \
                or self.window < 50 or self.block < 1:
            raise ConfigError("conditioning: window must be at least 50 samples, block at least 1.")

    @property
    def whole_recording(self) -> bool:
        """True if a method needs the whole recording, so it cannot run live."""
        return self.vibration in ("lms", "spectral")

    @property
    def delay_samples(self) -> int:
        cfg = ConditioningConfig()
        need = [0]
        if self.spikes == "hampel":
            need.append(2 * cfg.hampel_k)                 # median, then median of the spread
        if self.spikes == "median":
            need.append(1)
        if self.clipping:
            need.append(cfg.max_reconstruct_gap + 4)      # gap plus the clean points after it
        return max(need)


def condition_recording(c: Conditioning, t, gyr, acc):
    """(gyro, accel) with the vibration taken out of a whole recording, by the two methods that
    cannot run live. SI units, (n, 3). The mean is put back: both methods expect a signal that
    varies about zero, and an accelerometer does not."""
    fs = 1.0 / float(np.median(np.diff(t)))
    out = []
    for x in (gyr, acc):
        x = np.asarray(x, float)
        mean = x.mean(0)
        y = np.empty_like(x)
        for i in range(3):
            if c.vibration == "lms":
                y[:, i] = lms_canceler(x[:, i] - mean[i], oscillator_reference(c.notch_hz, fs, len(x)))[0]
            else:
                quiet = x[t <= t[0] + c.quiet_s, i]
                y[:, i] = spectral_subtraction(x[:, i] - mean[i], fs, quiet - quiet.mean())
        out.append(y + mean)
    return out


class LiveConditioner:
    """Feeds `sim.conditioning.IMUConditioner` a sliding window and passes on the samples
    that already have enough later samples behind them."""

    def __init__(self, c: Conditioning, imu):
        self.c = c
        self.cfg = ConditioningConfig(
            do_impulse=c.spikes == "hampel", do_vibration=c.vibration == "notch", notch_f0=c.notch_hz,
            do_clipping=c.clipping, accel_fs_range=imu.accel_range_ms2,
            gyro_fs_range=imu.gyro_range_rads)
        if c.clipping and imu.accel_range_ms2 is None:
            raise ConfigError("conditioning.clipping needs imu.accel_range (in g).")
        self.run = IMUConditioner(self.cfg).run
        self.buf: deque = deque(maxlen=c.window + c.block)
        self.waiting = 0

    def reset(self):
        self.buf.clear()
        self.waiting = 0

    def push(self, t, gyr, acc, tag):
        self.buf.append((t, gyr, acc, tag))
        self.waiting += 1
        if self.waiting < self.c.delay_samples + self.c.block:
            return []
        return self._emit(self.waiting - self.c.delay_samples)

    def flush(self):
        """The last samples, cleaned with whatever is available."""
        return self._emit(self.waiting) if self.waiting else []

    def _emit(self, n):
        rows = list(self.buf)
        if len(rows) < 8:                                  # too short to judge: pass on as is
            out = rows[-self.waiting:][:n]
            self.waiting -= n
            return [(*r, 0) for r in out]
        t = np.array([r[0] for r in rows])
        fs = 1.0 / np.median(np.diff(t))
        g, a = np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
        if self.c.spikes == "median":
            g, a = running_median(g, 3), running_median(a, 3)
        res = self.run(a, g, fs=fs)
        i0 = len(rows) - self.waiting
        self.waiting -= n
        return [(rows[i][0], res.gyro[i], res.accel[i], rows[i][3], int(res.health[i]))
                for i in range(i0, i0 + n)]


BAD_SAMPLE = HEALTH_UNRECOVERABLE
CLIPPED = HEALTH_RAIL | HEALTH_RECONSTRUCTED | HEALTH_UNRECOVERABLE


# --------------------------------------------------------------------------
# online hard iron
# --------------------------------------------------------------------------
class OnlineHardIron:
    """Finds the magnetometer's constant offset while you use the device.

    A one-sample-at-a-time form of `online_hard_iron` and `seed_index` in the book's
    `02_mag_online_calibration.py` (that script cannot be imported after an install);
    `tests/test_nvmt_stages.py` holds it to the original. The seed rule: nothing is
    rejected, and nothing is used for heading, until the offset has stopped moving AND
    the device has been turned enough to see the sphere. Samples in micro-tesla."""
    GATE_UT = 5.0
    SETTLE_WIN_S = 5.0
    SETTLE_TOL_UT = 1.0
    COVERAGE_MIN = 0.005

    def __init__(self, gate=True):
        self.gate = gate                 # False: use disturbed samples too (the naive way)
        self.theta, self.P = np.zeros(4), np.eye(4) * 1e4
        self.n, self.sum, self.outer = 0, np.zeros(3), np.zeros((3, 3))
        self.past: deque = deque()
        self.settled_at: Optional[float] = None
        self.t0: Optional[float] = None
        self.coverage = 0.0

    @property
    def offset(self):
        return self.theta[:3].copy()

    @property
    def radius(self):
        b = self.theta[:3]
        return float(np.sqrt(max(self.theta[3] + b @ b, 1e-9)))

    def push(self, t, m) -> bool:
        """Add one sample; True when the offset may be trusted and this sample fits it."""
        if self.t0 is None:
            self.t0 = t
        fits = abs(np.linalg.norm(m - self.theta[:3]) - self.radius) < self.GATE_UT
        if self.gate and self.settled_at is not None and not fits:
            return False
        h = np.array([2 * m[0], 2 * m[1], 2 * m[2], 1.0])
        Ph = self.P @ h
        K = Ph / (1.0 + h @ Ph)
        self.theta = self.theta + K * (m @ m - h @ self.theta)
        self.P = self.P - np.outer(K, Ph)
        if self.settled_at is not None:
            return True
        self.n += 1
        self.sum = self.sum + m
        self.outer = self.outer + np.outer(m, m)
        self.past.append((t, self.offset))
        while self.past[0][0] < t - self.SETTLE_WIN_S - 1e-9:
            self.past.popleft()
        if t - self.t0 >= self.SETTLE_WIN_S - 1e-9:
            mean, second = self.sum / self.n, self.outer / self.n
            self.coverage = float(np.linalg.eigvalsh(second - np.outer(mean, mean))[0]
                                  / np.trace(second))
            if self.coverage >= self.COVERAGE_MIN:
                old = np.array([b for _, b in self.past])
                if np.sqrt(((old - self.offset) ** 2).sum(axis=1).max()) < self.SETTLE_TOL_UT:
                    self.settled_at = t
                    self.past.clear()
                    return True
        return False


# --------------------------------------------------------------------------
# raw satellites to one clean fix
# --------------------------------------------------------------------------
def fix_from_satellites(sat_ecef_m, pseudorange_m, cn0_dbhz=None, near_lat_lon_alt=None,
                        checks=None):
    """One position fix from raw satellite ranges, with bad satellites left out.

    sat_ecef_m      (n, 3) satellite positions when the signal left, Earth-fixed metres,
                    already turned for the Earth's rotation during the flight
    pseudorange_m   (n,) ranges, metres, already corrected for the satellite clock and
                    the atmosphere (receivers and RINEX tools provide these)
    cn0_dbhz        (n,) signal strength; 45 is assumed if missing
    checks          `sim.gnss_conditioning.GNSSConditioningConfig`; None: every check on
    Returns (lat, lon, alt, horizontal std m, vertical std m, result) or None. `result`
    is `sim.gnss_conditioning.GNSSFixResult`.

    The std is the remaining disagreement between satellites (never below 3 m per range,
    an assumed value) times the geometry factor."""
    from sim.gnss_conditioning import (GNSS_HIGH_DOP, GNSS_INCONSISTENT, GNSS_TOO_FEW_SATS,
                                       GNSSConditioner)
    from sim.pvt import bancroft, sky_from_ecef
    from sim.tracker import (_ecef_to_ned_rotation, ecef_to_geodetic, geodetic_to_ecef)
    sat, pr = np.asarray(sat_ecef_m, float), np.asarray(pseudorange_m, float)
    if sat.ndim != 2 or sat.shape[1:] != (3,) or len(sat) != len(pr):
        raise ConfigError("satellites: need (n, 3) positions and n ranges.")
    if len(pr) < 4:
        return None
    if near_lat_lon_alt is None:
        roots = bancroft(sat, pr)
        if not roots:
            return None
        guess = min(roots, key=lambda r: abs(r["radius_m"] - 6.371e6))["x"][:3]
    else:
        guess = geodetic_to_ecef(*near_lat_lon_alt)
    lat, lon, _ = ecef_to_geodetic(guess)
    C = _ecef_to_ned_rotation(lat, lon)
    elev = np.asarray(sky_from_ecef(sat, guess)[0], float)
    cn0 = np.full(len(pr), 45.0) if cn0_dbhz is None else np.asarray(cn0_dbhz, float)
    res = GNSSConditioner(checks).condition_epoch((sat - guess) @ C.T, pr, elev, cn0)
    # the flags, not `res.trust`: that one refuses poor geometry even with the gate switched off
    if (not np.all(np.isfinite(res.position)) or not np.isfinite(res.hdop)
            or res.flags & (GNSS_HIGH_DOP | GNSS_INCONSISTENT | GNSS_TOO_FEW_SATS)):
        return None
    la, lo, al = ecef_to_geodetic(guess + C.T @ res.position)
    sigma = max(3.0, res.resid_rms)
    return float(la), float(lo), float(al), sigma * res.hdop, sigma * res.vdop, res


# --------------------------------------------------------------------------
# learned motion
# --------------------------------------------------------------------------
WEIGHTS = Path(__file__).with_name("data") / "walking_motion_model.pt"
# 07_recal_val: how much to widen the model's stated variance, from a validation walk
LEARNED_VARIANCE_FACTOR = 2.624983483740743


class LearnedMotion:
    """The book's small network: one second of IMU in, the distance walked out.

    EXPERIMENTAL, HAND-HELD WALKING ONLY. It was trained on two walks by ONE person and
    tested on another person; nobody has shown it working for running, cars, a pocket or
    a wrist. In the book's test the direction of travel came from the reference track.
    Here it comes from the tracker itself, which is harder. Needs PyTorch
    (`pip install "nvmt[learned]"`)."""

    def __init__(self):
        try:
            import torch                                  # noqa: F401
        except ImportError as e:
            raise ConfigError('The learned motion model needs PyTorch: '
                              'pip install "nvmt[learned]"') from e
        from sim import learned_motion as L
        self.L = L
        self.model, self.norm, self.meta = L.load_checkpoint(WEIGHTS)

    def window(self, t, gyr, acc, R0, quats, course):
        """A `sim.tracker.WindowIncrement` for the second starting at t[0].

        t, gyr, acc: samples covering one second, SI, Forward-Right-Down; quats: the
        tracker's attitude at each sample; course: direction of travel at t[0], rad."""
        from prediction.increments import INC_GATE_CHI2, VERTICAL_SIGMA_M, _C_of
        from sim.tracker import WindowIncrement
        L = self.L
        x = self.network_input(t, gyr, acc, R0, quats)
        ws = L.WindowSet(x=x, y=np.zeros((1, 2), np.float32), t_start_s=t[:1],
                         frame_yaw_rad=np.zeros(1), true_speed_ms=np.zeros(1),
                         track=np.array(["live"]), fs_hz=L.INPUT_FS_HZ, window_s=L.WINDOW_S)
        mean, sig = L.predict(self.model, ws, self.norm)
        s = np.r_[sig[0] * np.sqrt(LEARNED_VARIANCE_FACTOR), VERTICAL_SIGMA_M]
        return WindowIncrement(float(t[0]), float(t[0]) + L.WINDOW_S,
                               np.r_[mean[0], 0.0], np.diag(s ** 2), _C_of(float(course)),
                               gate_chi2=INC_GATE_CHI2)

    def network_input(self, t, gyr, acc, R0, quats):
        """(1, 6, 50) array: the second in the frame the network was trained in."""
        from sim.attitude import rotmat
        L = self.L
        grid = t[0] + np.arange(int(L.WINDOW_S * L.INPUT_FS_HZ)) / L.INPUT_FS_HZ
        R = np.stack([rotmat(q) for q in quats])
        yaw0 = L._yaw_of(R0)
        # The network was trained in an East-North-Up style frame whose third axis is UP
        # for this sensor (sim.learned_motion.track_attitude): turn Down to Up, keeping
        # the frame right-handed by also turning Right to Left.
        flip = np.array([1.0, -1.0, -1.0])
        turn = L._rz(-yaw0)
        a = np.einsum("nij,nj->ni", R, acc) @ turn.T * flip
        g = np.einsum("nij,nj->ni", R, gyr) @ turn.T * flip
        return np.stack([np.interp(grid, t, c) for c in np.c_[a, g].T])[None].astype(np.float32)
