"""sim.pvt: the watched pseudorange solve (Ch5 worked example)."""
import numpy as np
import pytest

from sim import pvt
from sim.gnss_conditioning import solve_position
from sim.gnss_constellation import GPS_SEMI_MAJOR_M

EL = [68.0, 41.0, 27.0, 21.0]
AZ = [35.0, 148.0, 262.0, 318.0]


@pytest.fixture
def epoch():
    sat, p = pvt.satellites_from_sky(47.2184, -1.5536, 40.0, EL, AZ, GPS_SEMI_MAJOR_M)
    return sat, p, pvt.pseudoranges(sat, p, 300.0)


def test_sky_round_trip(epoch):
    sat, p, _ = epoch
    el, az = pvt.sky_from_ecef(sat, p)
    assert np.allclose(el, EL, atol=1e-9) and np.allclose(az, AZ, atol=1e-9)
    assert np.allclose(np.linalg.norm(sat, axis=1), GPS_SEMI_MAJOR_M, rtol=1e-12)


def test_gauss_newton_from_earth_centre_matches_working_solver(epoch):
    sat, p, rho = epoch
    tr = pvt.gauss_newton_trace(sat, rho, np.zeros(4))
    assert tr.converged and np.linalg.norm(tr.x[:3] - p) < 1e-6 and abs(tr.x[3] - 300.0) < 1e-6
    # residual falls monotonically to machine level, sub-metre by update 4
    err = np.linalg.norm(tr.iterates[:, :3] - p, axis=1)
    assert err[4] < 1.0 and err[3] > 1.0
    p_ws, b_ws, _ = solve_position(sat, rho, p0=np.zeros(3), iters=20)
    assert np.linalg.norm(p_ws - tr.x[:3]) < 1e-6 and abs(b_ws - tr.x[3]) < 1e-6


def test_bancroft_two_roots_one_spurious(epoch):
    sat, p, rho = epoch
    sols = pvt.bancroft(sat, rho)
    assert len(sols) == 2
    good = [s for s in sols if np.linalg.norm(s["x"][:3] - p) < 1e-3]
    bad = [s for s in sols if np.linalg.norm(s["x"][:3] - p) > 1e3]
    assert len(good) == 1 and len(bad) == 1
    assert good[0]["range_sign_ok"] and good[0]["resid_norm_m"] < 1e-6
    # spurious: solves the squared system only -> negative distance, large residual
    assert not bad[0]["range_sign_ok"] and bad[0]["resid_norm_m"] > 1e6


def test_noise_switch_default_off(epoch):
    sat, p, rho = epoch
    assert np.array_equal(rho, pvt.pseudoranges(sat, p, 300.0, noise_sigma_m=0.0, seed=7))
    assert not np.array_equal(rho, pvt.pseudoranges(sat, p, 300.0, noise_sigma_m=1.0, seed=7))
