"""Satellite constellation geometry for the tightly-coupled chapter
(`ch:gnss-imu-fusion`, `sec:tc-measurement`).

A tightly-coupled filter needs one thing the loosely-coupled filter of
`ch:outdoor-tracking` never asked for: it needs to know where each satellite
WAS when it transmitted, so that it can predict a pseudorange instead of
consuming a position somebody else already solved. That is what this module
supplies. It is the geometry half of `eq:tc-los`; the observables built on top
of it live in `gnss_scenario.py`.

WHAT THIS IS, STATED PLAINLY
---------------------------
A Walker 24/6/2 constellation at GPS-like altitude and inclination, propagated
on circular orbits. It is a TEXTBOOK IDEALIZATION, not a broadcast almanac: the
real GPS constellation has unequal in-plane spacing, eccentricity of order
1e-2, and a drifting right ascension of the ascending node, and this module has
none of that. Every downstream artifact discloses `kind: synthetic`.

The idealization is deliberate rather than lazy. Everything the chapter argues
about tight coupling -- that a pseudorange is a prediction, that a partial
constellation is a partial covariance update, that one bad satellite can be
rejected on its own -- turns on the DIRECTIONS of the lines of sight and how
they change over minutes. A circular orbit at the right radius and inclination
reproduces those directions and their rates to well within the accuracy any of
those arguments needs, and it does so with parameters a reader can check by
hand. Anything the idealization would change (real ephemeris error, satellite
clock error, ionospheric delay) is a per-satellite RANGE error, which
`gnss_scenario.py` injects explicitly and with a stated budget rather than
inheriting silently from an orbit model.

THE THREE THINGS THAT ARE EXACT
-------------------------------
1. `transmit_geometry` iterates the signal transit time to convergence and
   applies the Earth-rotation (Sagnac) rotation, so the satellite position is
   expressed in the SAME Earth-centered Earth-fixed frame realization as the
   receiver position it is differenced against. Skipping that is the frame trap
   `sec:tc-measurement` names, and this module reports the size of the error it
   would have made (`sagnac_m`) rather than asserting it is large.
2. Satellite velocity is the analytic derivative of the orbit, transformed with
   the frame-rotation term included, so the Doppler observable is not a finite
   difference of a noisy position.
3. The range RATE returned by `transmit_geometry` accounts for the change in
   transit time, which is the term most implementations drop. It is small (of
   order 1e-6 relative) and the tests measure it rather than assuming it.

FRAMES
------
Positions and velocities are Earth-centered Earth-fixed (`sec:gnss-frames`)
unless a name says `_ned`. The local North-East-Down conversion reuses
`tracker.py`'s WGS-84 helpers, which are the ones the book's tracker already
runs on; there is deliberately no second implementation of a frame transform in
this package.

Time is seconds since the scenario epoch. The Earth-fixed and inertial frames
are taken to coincide at t = 0, which fixes the constellation's absolute
azimuth on the sky. That is a CONVENTION, not a claim about any real epoch, and
it is recorded in every cache this feeds.
"""
from dataclasses import dataclass, field
from typing import NamedTuple, Optional, Sequence

import numpy as np

from .gnss_conditioning import dop
from .tracker import _ecef_to_ned_rotation, geodetic_to_ecef

# --- constants, all from IS-GPS-200 (the GPS interface specification) ---------
# These are DEFINITIONS of the GPS reference frame rather than measurements, so
# they are quoted to their full published precision.
GM_EARTH = 3.986005e14              # m^3/s^2, WGS-84 gravitational parameter as
                                    # used by GPS (IS-GPS-200 sec. 20.3.3.4.3.1)
OMEGA_E_RAD_S = 7.2921151467e-5     # rad/s, WGS-84 Earth rotation rate (same table)
C_LIGHT_M_S = 299792458.0           # m/s, exact by definition of the metre

# Nominal GPS orbit: 26 559 800 m semi-major axis (~20 200 km altitude), 55 deg
# inclination, six planes. The resulting period is 43 077.3 s, which is 4.8 s
# SHORT of half a sidereal day (43 082.05 s), or -111 ppm. Over the minutes-long
# scenarios in this chapter that is nothing; over a day the ground track slips
# about 9.6 s, so nothing built on this module may claim a repeating ground
# track. The tests measure the period rather than assuming it.
GPS_SEMI_MAJOR_M = 26559800.0
GPS_INCLINATION_DEG = 55.0


def _rot_z(angle_rad: np.ndarray) -> np.ndarray:
    """Rotation about +z by `angle_rad`, as a (..., 3, 3) matrix."""
    a = np.asarray(angle_rad, float)
    c, s = np.cos(a), np.sin(a)
    z, o = np.zeros_like(c), np.ones_like(c)
    return np.stack([np.stack([c, -s, z], axis=-1),
                     np.stack([s, c, z], axis=-1),
                     np.stack([z, z, o], axis=-1)], axis=-2)


@dataclass
class Constellation:
    """A Walker `n_sats`/`n_planes`/`phasing` circular constellation.

    The default is Walker 24/6/2 at GPS altitude and inclination: 24 satellites,
    six equally spaced orbital planes, and a phasing factor of 2, meaning that
    consecutive planes are offset by 2 * 360 / 24 degrees of argument of
    latitude. That pattern is what gives a well-mixed sky rather than satellites
    arriving in lockstep rows.

    `raan_offset_deg` and `phase_offset_deg` rigidly rotate the whole pattern.
    They exist so a scenario can choose which part of the sky is busy without
    changing the constellation's structure -- and, more importantly, so that a
    reviewer can vary them and confirm that a result does not depend on one
    lucky geometry.
    """
    n_sats: int = 24
    n_planes: int = 6
    phasing: int = 2
    semi_major_m: float = GPS_SEMI_MAJOR_M
    inclination_deg: float = GPS_INCLINATION_DEG
    raan_offset_deg: float = 0.0
    phase_offset_deg: float = 0.0

    def __post_init__(self):
        if self.n_sats % self.n_planes:
            raise ValueError(
                f"a Walker pattern needs n_sats ({self.n_sats}) divisible by "
                f"n_planes ({self.n_planes})")
        self.n_per_plane = self.n_sats // self.n_planes

    # -- identifiers ---------------------------------------------------------
    @property
    def sat_ids(self) -> np.ndarray:
        """`G01`..`Gnn`, in plane-major order. These are LABELS for a synthetic
        constellation and deliberately do not claim to be real GPS PRNs."""
        return np.array([f"G{i + 1:02d}" for i in range(self.n_sats)])

    @property
    def plane_index(self) -> np.ndarray:
        return np.repeat(np.arange(self.n_planes), self.n_per_plane)

    # -- orbit ---------------------------------------------------------------
    def mean_motion_rad_s(self) -> float:
        return float(np.sqrt(GM_EARTH / self.semi_major_m ** 3))

    def orbital_period_s(self) -> float:
        return float(2.0 * np.pi / self.mean_motion_rad_s())

    def _elements(self):
        """(right ascension of the ascending node, argument of latitude at t=0),
        both in radians, one entry per satellite."""
        j = self.plane_index
        k = np.tile(np.arange(self.n_per_plane), self.n_planes)
        raan = np.radians(self.raan_offset_deg + j * 360.0 / self.n_planes)
        u0 = np.radians(self.phase_offset_deg
                        + k * 360.0 / self.n_per_plane
                        + self.phasing * j * 360.0 / self.n_sats)
        return raan, u0

    def eci_state(self, t_s):
        """Inertial position (m) and velocity (m/s), shape (..., n_sats, 3).

        Exact for a circular orbit: position on the orbital circle rotated by the
        inclination and then by the right ascension of the ascending node, and
        velocity its analytic derivative.
        """
        t = np.atleast_1d(np.asarray(t_s, float))
        raan, u0 = self._elements()
        n = self.mean_motion_rad_s()
        a = self.semi_major_m
        u = u0[None, :] + n * t[:, None]                 # (T, S)
        inc = np.radians(self.inclination_deg)
        ci, si = np.cos(inc), np.sin(inc)
        cO, sO = np.cos(raan)[None, :], np.sin(raan)[None, :]
        cu, su = np.cos(u), np.sin(u)
        pos = a * np.stack([cO * cu - sO * su * ci,
                            sO * cu + cO * su * ci,
                            su * si], axis=-1)
        vel = a * n * np.stack([-cO * su - sO * cu * ci,
                                -sO * su + cO * cu * ci,
                                cu * si], axis=-1)
        return pos, vel

    def ecef_state(self, t_s):
        """Earth-fixed position (m) and velocity (m/s), shape (..., n_sats, 3).

        The Earth-fixed frame is taken to coincide with the inertial one at
        t = 0 (module docstring). The velocity carries the frame-rotation term
        -omega x r, without which every Doppler measurement would be wrong by
        several hundred metres per second.
        """
        t = np.atleast_1d(np.asarray(t_s, float))
        p_i, v_i = self.eci_state(t)
        R = _rot_z(-OMEGA_E_RAD_S * t)                    # (T, 3, 3)
        p_e = np.einsum("tij,tsj->tsi", R, p_i)
        v_rot = np.einsum("tij,tsj->tsi", R, v_i)
        omega = np.array([0.0, 0.0, OMEGA_E_RAD_S])
        v_e = v_rot - np.cross(omega, p_e)
        return p_e, v_e


# ---------------------------------------------------------------------------
# transmit-time geometry: the Sagnac-consistent line of sight of eq:tc-los
# ---------------------------------------------------------------------------
@dataclass
class TransmitGeometry:
    """Everything `eq:tc-los` and the Doppler row need, for ONE reception epoch.

    All arrays are per-satellite, shape (n_sats,) or (n_sats, 3).

    sat_pos_ecef      satellite position rotated into the RECEPTION epoch's
                      Earth-fixed frame -- the position that may legitimately be
                      differenced against the receiver position
    sat_vel_ecef      its velocity in the same frame
    range_m           geometric range, the |p_sat - p_rx| of eq:pseudorange
    range_rate_m_s    d(range)/dt, the geometric part of the Doppler observable
    los_ecef          unit vector RECEIVER -> SATELLITE (eq:tc-los)
    los_ned           the same vector rotated into the local navigation frame
    elevation_deg     elevation above the local horizon
    azimuth_deg       azimuth clockwise from North
    transit_s         signal flight time
    sagnac_m          how much LONGER the range would be computed if the
                      Earth-rotation correction were skipped, i.e. the size of
                      the error the frame trap produces on this line of sight.
                      Signed: positive means skipping it OVERSTATES the range.
    """
    t_s: float
    sat_pos_ecef: np.ndarray
    sat_vel_ecef: np.ndarray
    range_m: np.ndarray
    range_rate_m_s: np.ndarray
    los_ecef: np.ndarray
    los_ned: np.ndarray
    elevation_deg: np.ndarray
    azimuth_deg: np.ndarray
    transit_s: np.ndarray
    sagnac_m: np.ndarray


def transmit_geometry(const: Constellation, t_s: float,
                      rx_pos_ecef: np.ndarray,
                      rx_vel_ecef: Optional[np.ndarray] = None,
                      *, C_e_n: Optional[np.ndarray] = None,
                      n_iter: int = 4,
                      apply_sagnac: bool = True) -> TransmitGeometry:
    """Line-of-sight geometry at reception time `t_s`, Sagnac-consistent.

    The transit time is solved by fixed-point iteration:

        tau <- || Rz(-omega_e tau) p_sat(t - tau) - p_rx || / c

    starting from a flat 70 ms. Each iteration multiplies the error by roughly
    |range_rate| / c ~ 1e-5, so four iterations take a 70 ms guess to well below
    a micrometre and the count is not a tuning parameter.

    `apply_sagnac=False` returns the UNCORRECTED geometry. That exists so the
    chapter's frame trap can be measured rather than asserted, and so a test can
    confirm the correction is doing what it claims; it is never the path a
    scenario runs on.
    """
    p_rx = np.asarray(rx_pos_ecef, float)
    v_rx = np.zeros(3) if rx_vel_ecef is None else np.asarray(rx_vel_ecef, float)

    tau = np.full(const.n_sats, 0.07)
    for _ in range(n_iter):
        p_tx, _ = const.ecef_state(t_s - tau)             # (S_tau, S, 3) diagonal wanted
        p_tx = np.einsum("ssj->sj", p_tx)                 # each satellite at its own tau
        p_rot = _sagnac_rotate(p_tx, tau) if apply_sagnac else p_tx
        tau = np.linalg.norm(p_rot - p_rx, axis=1) / C_LIGHT_M_S

    p_tx, v_tx = const.ecef_state(t_s - tau)
    p_tx = np.einsum("ssj->sj", p_tx)
    v_tx = np.einsum("ssj->sj", v_tx)
    if apply_sagnac:
        p_sat = _sagnac_rotate(p_tx, tau)
        v_sat = _sagnac_rotate(v_tx, tau)
    else:
        p_sat, v_sat = p_tx, v_tx

    d = p_sat - p_rx
    rng = np.linalg.norm(d, axis=1)
    u = d / rng[:, None]

    # d(range)/dt, done properly. The satellite position is evaluated at
    # t - tau(t) and rotated by an angle that itself depends on tau, so
    #
    #   d/dt [ Rz(-w tau) p_tx(t - tau) ]
    #       = (1 - tau_dot) Rz(-w tau) v_tx  -  tau_dot * w * (zhat x p_sat) ,
    #
    # and tau_dot = range_rate / c closes the loop. Writing a = u.v_sat,
    # b = u.(w zhat x p_sat) and s = u.v_rx gives range_rate = (a - s)/(1 + (a+b)/c),
    # which is exact and costs one division.
    #
    # Both correction terms are of order 1e-5 relative -- under a hundredth of a
    # metre per second on an 800 m/s rate, well inside any Doppler noise. They are
    # here because a scenario generator's job is to be the reference the estimator
    # is scored against, so its residual budget should not include its own algebra.
    a = np.einsum("sj,sj->s", u, v_sat)
    s = np.einsum("sj,sj->s", u, v_rx[None, :])
    b = np.einsum("sj,sj->s", u,
                  np.cross(np.array([0.0, 0.0, OMEGA_E_RAD_S]), p_sat))
    range_rate = (a - s) / (1.0 + (a + b) / C_LIGHT_M_S)

    sagnac = np.zeros_like(rng)
    if apply_sagnac:
        sagnac = np.linalg.norm(p_tx - p_rx, axis=1) - rng

    if C_e_n is None:
        los_ned = np.full_like(u, np.nan)
        elev = np.full(const.n_sats, np.nan)
        azim = np.full(const.n_sats, np.nan)
    else:
        los_ned = u @ np.asarray(C_e_n, float).T
        elev = np.degrees(np.arcsin(np.clip(-los_ned[:, 2], -1.0, 1.0)))
        azim = np.degrees(np.arctan2(los_ned[:, 1], los_ned[:, 0])) % 360.0

    return TransmitGeometry(
        t_s=float(t_s), sat_pos_ecef=p_sat, sat_vel_ecef=v_sat,
        range_m=rng, range_rate_m_s=range_rate, los_ecef=u, los_ned=los_ned,
        elevation_deg=elev, azimuth_deg=azim, transit_s=tau, sagnac_m=sagnac)


def _sagnac_rotate(p_tx: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """Rotate a transmit-epoch Earth-fixed vector into the reception epoch's
    realization of that frame: Rz(-omega_e * tau), applied per satellite.

    Derivation, because the sign is the whole point. Writing theta(t) for the
    angle the Earth-fixed frame has turned through, a vector's coordinates are
    x_fixed(t) = Rz(-theta(t)) x_inertial. The same inertial vector expressed at
    the transmit epoch is Rz(-theta(t - tau)) x_inertial, so converting between
    the two costs Rz(-theta(t) + theta(t - tau)) = Rz(-omega_e tau).
    """
    a = OMEGA_E_RAD_S * np.asarray(tau, float)
    c, s = np.cos(a), np.sin(a)
    x, y, z = p_tx[:, 0], p_tx[:, 1], p_tx[:, 2]
    return np.stack([c * x + s * y, -s * x + c * y, z], axis=1)


# ---------------------------------------------------------------------------
# local-frame helpers
# ---------------------------------------------------------------------------
def anchor_frame(lat_deg: float, lon_deg: float, h_m: float):
    """(anchor position in Earth-fixed metres, rotation Earth-fixed -> NED)."""
    return geodetic_to_ecef(lat_deg, lon_deg, h_m), _ecef_to_ned_rotation(lat_deg, lon_deg)


def dop_from_los_ned(los_ned: np.ndarray):
    """(GDOP, HDOP, VDOP) from unit lines of sight already in the navigation
    frame. Delegates to `gnss_conditioning.dop`, which is the book's one dilution
    of precision implementation (`sec:gnss-errors`); this wrapper only spares the
    caller from manufacturing satellite positions it does not have."""
    u = np.asarray(los_ned, float)
    if len(u) < 4:
        return np.inf, np.inf, np.inf
    # `dop` rebuilds the unit vectors from (sat_pos - p); handing it unit vectors
    # as positions about the origin reproduces them exactly.
    return dop(u, np.zeros(3))


class HorizontalInformation(NamedTuple):
    """Return type of `horizontal_information_geometry`.

    A NamedTuple rather than a bare tuple, and the reason is a real defect: a
    consumer guessed the signature, read the LAST element as the anisotropy, got
    an azimuth in degrees, and published 27.5 against 16.4 -- a number of
    plausible magnitude that REVERSED the direction of the claim it supported.
    Nothing caught it except that the same quantity had been published elsewhere
    and the two did not agree. A type error that returns a float is invisible to
    every gate, so the fix belongs in the type, not in a docstring warning.

    `major` and `minor` are eigenvalues in the same units; `azimuth_deg` is an
    angle. Unpacking still works, so existing callers are unaffected.
    """
    major: float
    minor: float
    azimuth_deg: float

    @property
    def anisotropy(self) -> float:
        """major / minor: how much better constrained the best horizontal
        direction is than the worst. Infinite when the worst direction is
        genuinely unconstrained (one satellite, or perfectly parallel lines of
        sight) -- that is a real answer and not an error, and a caller that
        cannot plot an infinity must say what it does at zero rather than
        silently dropping the epoch.

        The zero test is RELATIVE to `major`, not against 0.0: one satellite
        leaves an eigenvalue at the 1e-17 level rather than exactly zero, and an
        absolute test reports 4e16 -- a finite-looking number for a direction
        that carries no information at all. Relative is the honest comparison
        because both operands are eigenvalues of the same matrix."""
        if self.minor <= self.major * 1e-12:
            return np.inf
        return self.major / self.minor


def horizontal_information_geometry(los_ned: np.ndarray) -> "HorizontalInformation":
    """How lopsided the horizontal information from a set of lines of sight is.

    `sec:tc-partial` argues that a partial constellation is a partial covariance
    update: each pseudorange adds information along its own line of sight and
    none across it. Dilution of precision cannot express that, because it is
    undefined below four satellites -- which is precisely the case the section is
    about. This does express it.

    Stacking the horizontal components of the unit lines of sight as the rows of
    A, the matrix A^T A is the horizontal information a unit-variance set of
    range measurements contributes. Its eigenvalues are the information along the
    two principal horizontal directions, in the SAME units for both, so their
    ratio is a like-for-like statement about anisotropy rather than a mixed-kind
    ratio: `major` is the best-constrained horizontal direction and `minor` the
    worst.

    UNSTATED CONDITIONING, NOW STATED (corrected 2026-07-29 after coder-expert
    pointed it out): this quantity assumes the RECEIVER CLOCK IS KNOWN. It uses
    the line-of-sight directions alone and ignores the clock column of the
    geometry matrix, so it answers "how much horizontal information do these
    ranges carry once the clock is pinned". If the clock is instead a free
    unknown, a common-mode shift on every range is absorbed by the clock and the
    invisible direction comes from the null space of the full `[-u | 1]`, not
    from the directions alone. The two genuinely differ: on a clustered
    two-satellite pair, major information is 0.91 with the clock known and 0.021
    with it marginalised, and the minor eigenvalue drops to exactly zero.

    A filter sits between those extremes -- it carries the clock as a state with
    a prior, which is `sec:tc-partial`'s whole point -- so neither number is
    universally "the" answer, and any consumer must say which it is quoting.
    Use this one for the geometry of the directions themselves; use the null
    space of `[-u | 1]` when the question is which direction the epoch genuinely
    cannot see.

    Returns (major, minor, azimuth_of_major_deg). The azimuth is measured
    clockwise from North, modulo 180 degrees, because a principal axis is a line
    and not an arrow.

    Two satellites give a rank-2 matrix whose minor eigenvalue is small but not
    zero when their azimuths differ; one satellite gives an exactly singular
    matrix with minor = 0. Both are reported as they are. A zero here is a real
    unconstrained direction, not a numerical accident, and callers must not
    divide by it without saying what they do at zero.
    """
    u = np.asarray(los_ned, float)
    if u.ndim != 2 or u.shape[0] == 0:
        return HorizontalInformation(0.0, 0.0, float("nan"))
    A = u[:, :2]
    M = A.T @ A
    w, V = np.linalg.eigh(M)                     # ascending
    minor, major = float(w[0]), float(w[1])
    v = V[:, 1]
    azim = float(np.degrees(np.arctan2(v[1], v[0])) % 180.0)
    return HorizontalInformation(major, minor, azim)


def visible_mask(elevation_deg: np.ndarray, elev_mask_deg: float = 10.0) -> np.ndarray:
    """Satellites above the elevation cutoff. The cutoff is a receiver setting,
    not a fact about the sky, so it travels as a parameter everywhere."""
    return np.asarray(elevation_deg, float) >= elev_mask_deg


def _selftest():
    """Cheap invariants, runnable without pytest: `python3 -m sim.gnss_constellation`."""
    c = Constellation()
    period_h = c.orbital_period_s() / 3600.0
    assert 11.9 < period_h < 12.0, period_h
    p, v = c.ecef_state(0.0)
    assert p.shape == (1, 24, 3)
    assert abs(np.linalg.norm(p[0], axis=1).mean() - c.semi_major_m) < 1.0

    anchor, C_e_n = anchor_frame(48.8584, 2.2945, 35.0)
    g = transmit_geometry(c, 0.0, anchor, C_e_n=C_e_n)
    # 0.067 s straight overhead, 0.110 s to a satellite on the far side of the Earth
    assert np.all(g.transit_s > 0.065) and np.all(g.transit_s < 0.111)
    vis = visible_mask(g.elevation_deg)
    print(f"period {period_h:.3f} h | {vis.sum()} of {c.n_sats} above 10 deg | "
          f"transit {g.transit_s.min():.4f}-{g.transit_s.max():.4f} s | "
          f"|sagnac| max {np.abs(g.sagnac_m).max():.1f} m")
    gdop, hdop, vdop = dop_from_los_ned(g.los_ned[vis])
    print(f"GDOP {gdop:.2f} HDOP {hdop:.2f} VDOP {vdop:.2f}")


if __name__ == "__main__":
    _selftest()
