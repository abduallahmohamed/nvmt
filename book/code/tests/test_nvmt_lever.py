"""Antenna sweep in the first Doppler solve and later updates."""
import numpy as np
import pytest

import nvmt
from sim.tracker import _ecef_to_ned_rotation, geodetic_to_ecef
from test_nvmt_regressions import _ranges, still_imu

RATE = dict(include_doppler_lever_rate=True)


def measurement(velocity, t=0., displacement=(0., 0., 0.)):
    raw = _ranges(t=t)
    los = (raw["sat_pos"] - geodetic_to_ecef(48, 2, 100)) @ _ecef_to_ned_rotation(48, 2).T
    los -= displacement
    raw["pseudorange"] = np.linalg.norm(los, axis=1)
    raw["range_rate"] = -(los @ velocity) / raw["pseudorange"]
    raw["rr_std"] = np.full(6, .02)
    return raw


def turn(rate):
    imu = still_imu(np.arange(201) / 100)
    imu["gyro"][:, 2] = rate
    return imu


@pytest.mark.parametrize("rate", [1., -1.])
def test_spinning_in_place_keeps_imu_fixed_even_after_another_epoch(rate):
    # Start facing east. A long arm gives the antenna a speed above the
    # car course threshold even though the centre of rotation is stationary.
    arm = 4.
    def epoch(t):
        angle = np.pi / 2 + rate * t
        x, y = arm * np.cos(angle), arm * np.sin(angle)
        return measurement([-rate * y, rate * x, 0.], t, [x, y - arm, 0.])
    a, b = epoch(0.), epoch(1.)
    raw = {k: np.concatenate((a[k], b[k])) for k in a}
    tr = nvmt.run_tight(nvmt.IMU(), turn(rate), raw, lever_arm_m=(arm, 0., 0.), tuning=RATE)
    assert not tr.tight_diagnostics["heading_observed"]
    assert tr.tight_diagnostics["initial_speed_ms"] < 1e-7
    assert tr.tight_diagnostics["codes_accepted"] == 6
    np.testing.assert_allclose(tr.velocity_ned, 0., atol=1e-6)
    np.testing.assert_allclose(tr.position_ned - tr.position_ned[0], 0., atol=1e-6)


@pytest.mark.parametrize("yaw", [0., 90., 220.])
def test_moving_turn_recovers_forward_speed_and_course(yaw):
    # Lever (1, 2, 0) and yaw rate 1 give sweep (-2, 1, 0) in body axes.
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    raw = measurement([8*c - s, 8*s + c, 0.])
    tr = nvmt.run_tight(nvmt.IMU(), turn(1.), raw, lever_arm_m=(1., 2., 0.), tuning=RATE)
    assert tr.tight_diagnostics["heading_observed"]
    assert tr.tight_diagnostics["initial_speed_ms"] == pytest.approx(10.)
    assert (tr.heading_deg[0] - yaw + 180) % 360 == pytest.approx(180.)
    np.testing.assert_allclose(tr.velocity_ned[0], [10*c, 10*s, 0.], atol=1e-7)


def test_backward_sweep_with_two_forward_solutions_cannot_determine_heading():
    tr = nvmt.run_tight(nvmt.IMU(), turn(1.), measurement([4., 0., 0.]),
                        lever_arm_m=(0., 6., 0.), tuning=RATE)
    assert not tr.tight_diagnostics["heading_observed"]


def test_zero_lever_keeps_snapshot_and_default_retains_antenna_velocity():
    raw = measurement([10., 1., 0.])
    imu = turn(1.)
    default = nvmt.run_tight(nvmt.IMU(), imu, raw)
    explicit = nvmt.run_tight(nvmt.IMU(), imu, raw, tuning=RATE)
    assert default.tight_diagnostics == explicit.tight_diagnostics
    for key in ("position_ned", "velocity_ned", "heading_deg", "position_std_m"):
        np.testing.assert_array_equal(getattr(default, key), getattr(explicit, key))
    uncorrected = nvmt.run_tight(nvmt.IMU(), imu, raw, lever_arm_m=(1., 0., 0.))
    np.testing.assert_allclose(uncorrected.velocity_ned[0], [10., 1., 0.], atol=1e-7)
