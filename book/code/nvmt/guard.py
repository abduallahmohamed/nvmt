"""What every reading must pass before it may touch any state: real numbers, possible values, a
time that fits the clock of the stream, and not given before."""
from __future__ import annotations

from bisect import bisect_left, insort
from typing import Optional

import numpy as np

# A stamp this far ahead of the stream is a broken or foreign clock (milliseconds, 1970 against
# start-up), not a late or early reading, s.
MAX_JUMP_S = 3600.0
SAME_S = 1e-9                            # two readings closer than this are one reading
# Far beyond any sensor or vehicle; larger numbers are broken readings and would overflow.
MOST = {"gyro": 1e3, "accel": 1e5, "speed": 1e4, "height": 1e7, "field": 1e7, "angle": 1e3}


def number(x, most: float = np.inf) -> Optional[float]:
    """A finite float no larger than `most`, or None. Never raises: one broken reading must not
    stop a live loop."""
    try:
        x = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if np.isfinite(x) and abs(x) <= most else None


def triple(x) -> Optional[np.ndarray]:
    """Three finite numbers as a new array, or None."""
    try:
        v = np.array(x, dtype=float)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if v.shape == (3,) and np.isfinite(v).all() else None


def on_earth(lat, lon):
    """True where latitude and longitude, deg, exist (numbers or arrays)."""
    return (np.abs(lat) <= 90.0) & (np.abs(lon) <= 360.0)


class Clock:
    """Stamps of one stream: which were given before, and which cannot belong to it."""

    def __init__(self, keep_s: float):
        self.keep_s, self.times, self.jump = keep_s, [], None

    def seen(self, t) -> bool:
        i = bisect_left(self.times, t - SAME_S)
        return i < len(self.times) and self.times[i] <= t + SAME_S

    def note(self, t, now) -> None:
        insort(self.times, t)
        if len(self.times) > 256 and now is not None:
            del self.times[:bisect_left(self.times, now - self.keep_s)]
        del self.times[:-20000]

    def fits(self, t, now, confirm=False) -> bool:
        """False for a stamp more than MAX_JUMP_S ahead of `now`. confirm: for the stream that
        IS the clock; a second stamp that agrees with the first strange one is believed, because
        a device may really have been off that long."""
        if now is None or t <= now + MAX_JUMP_S:
            self.jump = None
            return True
        before, self.jump = self.jump, t
        return confirm and before is not None and 0.0 <= t - before <= MAX_JUMP_S
