"""A matched frame change separates Madgwick's update from initialization."""
import sys

import numpy as np
import pytest

from nvmt_data import CODE

sys.path.insert(0, str(CODE / "examples"))
import attitude_review as review  # noqa: E402
from sim import attitude as A  # noqa: E402


@pytest.mark.parametrize("with_field", [True, False])
def test_matched_madgwick_updates(with_field):
    t = np.arange(500) / 100
    gyro = np.c_[np.cos(t), np.sin(2*t), np.sin(t)]
    accel = np.c_[np.sin(t), 2*np.cos(t), 9.81 + np.sin(t)]
    mag = np.c_[15 + np.cos(t), 23 + np.sin(t), 41 + np.cos(t)]
    if not with_field:
        mag[1:] = 0  # preserve the common initial heading, exercise the gravity-only update
    reference = A.MadgwickFilter(beta=.08).run(gyro, accel, mag, 100.)
    control, _, before = review.matched_frames(gyro, accel, mag, 100., .08, tangent=False)
    np.testing.assert_allclose(control, reference, atol=1e-13, rtol=0)
    assert before > 1e-4
    original, restored, after = review.matched_frames(gyro, accel, mag, 100., .08, tangent=True)
    assert after < 1e-12
    np.testing.assert_allclose(np.linalg.norm(original, axis=1), 1., atol=1e-14, rtol=0)
    np.testing.assert_allclose(np.abs((original * restored).sum(1)), 1., atol=1e-14, rtol=0)
