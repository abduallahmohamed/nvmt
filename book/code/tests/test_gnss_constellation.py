"""Tests for `sim.gnss_constellation` that DISCRIMINATE.

The module's own `_selftest` already covers the cheap invariants (period, array
shapes, orbit radius, transit-time bounds). These are the checks that would
actually fail if the two hardest parts were wrong, both of which the module
itself calls out as the point:

  - the Sagnac rotation DIRECTION. A sign flip there still produces plausible
    ranges, still converges, and still passes every magnitude check -- it just
    puts the correction on the wrong side. What pins the sign down is that the
    error must follow the EAST/WEST geometry: skipping the correction overstates
    the range to satellites in the east and understates it in the west.
  - the range rate's transit-time term, which the docstring claims is exact.
    A finite difference of the module's own range is an independent oracle.
"""
import numpy as np
import pytest

from sim import gnss_constellation as gc

LAT, LON, H = 48.8584, 2.2945, 60.0          # Paris
SIDEREAL_DAY_S = 86164.0905


@pytest.fixture(scope="module")
def setup():
    const = gc.Constellation()
    anchor, C_e_n = gc.anchor_frame(LAT, LON, H)
    return const, np.asarray(anchor, float).reshape(3), C_e_n


def _geom(setup, t, **kw):
    const, anchor, C_e_n = setup
    return gc.transmit_geometry(const, float(t), anchor, C_e_n=C_e_n, **kw)


def test_sagnac_error_follows_east_west_geometry(setup):
    """The discriminating test for the rotation direction.

    The Earth turns eastward under the signal, so omitting the correction makes
    the computed range too LONG for a satellite in the east and too SHORT for one
    in the west. Both signs must appear, and the split must fall on the
    east/west line rather than anywhere else."""
    g = _geom(setup, 0.0)
    vis = gc.visible_mask(g.elevation_deg, 10.0)
    assert vis.sum() >= 5
    az, s = g.azimuth_deg[vis], g.sagnac_m[vis]
    east = (az < 180.0)
    assert (s > 0).any() and (s < 0).any(), "one-signed Sagnac means a wrong rotation"
    # allow the near-meridian satellites (|sagnac| tiny) to sit either side
    strong = np.abs(s) > 2.0
    assert np.all(s[strong & east] > 0), (az[strong & east], s[strong & east])
    assert np.all(s[strong & ~east] < 0), (az[strong & ~east], s[strong & ~east])


def test_sagnac_is_not_a_rounding_detail(setup):
    """The chapter claims skipping it is a tens-of-metres error, not a nicety."""
    g = _geom(setup, 0.0)
    vis = gc.visible_mask(g.elevation_deg, 10.0)
    assert np.abs(g.sagnac_m[vis]).max() > 10.0
    # and it is a RANGE error, not a rate error: the Doppler barely notices
    g_no = _geom(setup, 0.0, apply_sagnac=False)
    assert np.abs(g.range_m - g_no.range_m).max() > 10.0
    assert np.abs(g.range_rate_m_s - g_no.range_rate_m_s).max() < 0.05


def test_range_rate_matches_a_central_difference_of_range(setup):
    """Independent oracle for the module's 'exact' range-rate claim, including
    the transit-time term most implementations drop."""
    dt = 0.5
    fd = (_geom(setup, +dt).range_m - _geom(setup, -dt).range_m) / (2.0 * dt)
    an = _geom(setup, 0.0).range_rate_m_s
    assert np.abs(an).max() > 100.0                       # the rates are real, not ~0
    rel = np.abs((an - fd) / np.maximum(np.abs(fd), 1.0))
    assert rel.max() < 1e-5, rel.max()


def test_light_time_iteration_converges(setup):
    """range == c * transit to numerical precision, i.e. the fixed point is
    actually reached rather than merely approached."""
    g = _geom(setup, 0.0)
    assert np.abs(g.range_m - g.transit_s * gc.C_LIGHT_M_S).max() < 1e-6


def test_ned_convention_a_satellite_above_the_horizon_has_negative_down(setup):
    """North-East-DOWN. Getting this backwards flips the sky and every elevation
    mask then keeps precisely the satellites it was meant to reject."""
    g = _geom(setup, 0.0)
    above = g.elevation_deg > 0.0
    assert above.any() and (~above).any()
    assert np.all(g.los_ned[above, 2] < 0.0)
    assert np.all(g.los_ned[~above, 2] > 0.0)
    assert np.allclose(np.linalg.norm(g.los_ecef, axis=1), 1.0)
    assert np.all((g.azimuth_deg >= 0.0) & (g.azimuth_deg < 360.0))


def test_omitting_the_local_frame_yields_nan_not_a_plausible_default(setup):
    """Design lock-in: without an anchor rotation there IS no elevation, and the
    module says so with NaN instead of quietly assuming a frame. A default here
    would produce confident, wrong elevations that no downstream check catches."""
    const, anchor, _ = setup
    g = gc.transmit_geometry(const, 0.0, anchor)          # no C_e_n
    assert np.all(np.isnan(g.elevation_deg))
    assert np.all(np.isnan(g.azimuth_deg))
    assert np.all(np.isnan(g.los_ned))
    # and a NaN elevation must not sneak past the visibility mask
    assert gc.visible_mask(g.elevation_deg, 10.0).sum() == 0


def test_dop_degrades_with_geometry_and_refuses_underdetermined_sets(setup):
    g = _geom(setup, 0.0)
    vis = gc.visible_mask(g.elevation_deg, 10.0)
    u = g.los_ned[vis]
    gdop_all, hdop_all, vdop_all = gc.dop_from_los_ned(u)
    assert 0.0 < hdop_all < 5.0
    assert vdop_all > hdop_all          # satellites only ever sit above a receiver
    gdop_4, _, _ = gc.dop_from_los_ned(u[:4])
    assert gdop_4 > gdop_all            # fewer satellites, weaker geometry
    assert gc.dop_from_los_ned(u[:3]) == (np.inf, np.inf, np.inf)


def test_geometry_stays_usable_across_a_whole_sidereal_day(setup):
    """A Walker constellation exists so the geometry never collapses. If a
    phasing or RAAN change ever makes planes line up, this catches it."""
    n_vis, hdop = [], []
    for t in np.arange(0.0, SIDEREAL_DAY_S, 1200.0):
        g = _geom(setup, t)
        m = gc.visible_mask(g.elevation_deg, 10.0)
        n_vis.append(int(m.sum()))
        if m.sum() >= 4:
            hdop.append(gc.dop_from_los_ned(g.los_ned[m])[1])
    n_vis, hdop = np.array(n_vis), np.array(hdop)
    assert n_vis.min() >= 4, n_vis.min()
    assert np.median(n_vis) >= 6
    assert np.percentile(hdop, 90) < 4.0, np.percentile(hdop, 90)


def test_orbit_is_circular_and_closes_on_itself(setup):
    const, _, _ = setup
    T = const.orbital_period_s()
    p0, _ = const.ecef_state(0.0)
    r = np.linalg.norm(p0[0], axis=1)
    assert np.allclose(r, const.semi_major_m, rtol=1e-12)
    # ECI closes after one period; ECEF does not, because the Earth has turned
    pT, _ = const.ecef_state(T)
    turned = gc.OMEGA_E_RAD_S * T
    assert turned > 3.0, turned                # ~pi radians in half a sidereal day
    assert not np.allclose(p0, pT, atol=1.0)
