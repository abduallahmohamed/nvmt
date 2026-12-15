"""Synthetic raw-GNSS + inertial scenarios for the tightly-coupled chapter
(`ch:gnss-imu-fusion`).

This is the SCENARIO layer: it produces the stream a tightly-coupled filter
eats -- per-satellite pseudoranges and Doppler measurements with their line-of-
sight geometry, an inertial record at 100 Hz, a receiver clock that drifts the
way a real one does, and exact ground truth for every one of those things. The
filter itself is not here.

WHY SYNTHETIC, STATED HONESTLY
------------------------------
The book prefers real data and says so. Three of this chapter's four claims
cannot be demonstrated on any commercial-safe real corpus available to it:

* a controlled satellite dropout to two or three satellites, with truth
  throughout, is not something a public raw-GNSS dataset schedules for you;
* a per-satellite integrity experiment needs to know WHICH satellite was
  corrupted, which is exactly what a real log does not label;
* the observability triple needs three drives that differ in angular motion and
  in nothing else, which no recorded corpus contains by construction.

So the scenario is synthetic and every artifact it produces discloses that in
its caption and its `prov.json`. What synthetic buys is the thing the chapter
actually needs: an exact reference, so that a consistency statistic means what
it says. What it costs is realism in the error models, which is why every error
term here is named, parameterized in `configs/09_tight_scenario.yaml`, and kept
deliberately simple rather than tuned to flatter a filter.

FRAMES AND UNITS (the book's canon, not a local choice)
-------------------------------------------------------
* Navigation frame: local North-East-Down, anchored at the configured geodetic
  point (`sec:ot-frames`). Gravity is (0, 0, +g).
* Body frame: Forward-Right-Down. A level vehicle's specific force is
  (0, 0, -g), matching `sim.tracker` exactly, because the filter that consumes
  this is `sim.tracker`'s extended by `ch:gnss-imu-fusion`.
* Satellite geometry is Earth-centered Earth-fixed and Sagnac-consistent; see
  `gnss_constellation.py`.
* The receiver clock is carried in METRES and metres per second (MAESTRO RULING
  CH9-R6(iv)), never in seconds, so it is commensurate with a range residual.

WHAT THE TRUTH DICTIONARY CARRIES
---------------------------------
Everything injected, without exception: the trajectory, the attitude, the
inertial biases, the clock states at every epoch, the lever arm, the faulted
satellite and its bias, the per-measurement noise standard deviations, and the
noiseless range and range rate behind every observable. A consumer should never
need to re-derive an injected quantity, and if it needs one that is missing that
is a defect in this module.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

from . import config as sim_config
from .attitude import rotmat
from .gnss_constellation import (C_LIGHT_M_S, Constellation, anchor_frame,
                                 dop_from_los_ned, transmit_geometry,
                                 visible_mask)
from .imu_model import IMUErrorParams, apply_measurement_model
from .tracker import G_NED, _quat_ypr

CONFIG_FILE = "09_tight_scenario.yaml"

# Sub-stream indices, so that changing one part of a scenario does not reshuffle
# the noise in another. Adding a channel appends; it never renumbers.
_STREAM_CLOCK = 1
_STREAM_PSEUDORANGE = 2
_STREAM_DOPPLER = 3
_STREAM_CN0 = 4
_STREAM_IMU = 5


def _rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(stream)])


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
@dataclass
class Leg:
    """One stretch of driving, with an analytic speed and yaw-rate program.

    speed:      v(t) = speed_ms + (speed_end_ms - speed_ms) * t / duration_s
    yaw rate:   r(t) = yaw_rate_deg_s + yaw_osc_deg_s * sin(2 pi t / yaw_osc_period_s)

    The three yaw regimes `sec:tc-unified` distinguishes are the three settings
    of this one field: no yaw term at all (translation), a constant term
    (constant turn rate), and an oscillating term (changing angular velocity).
    """
    name: str
    duration_s: float
    speed_ms: float = 12.0
    speed_end_ms: Optional[float] = None
    yaw_rate_deg_s: float = 0.0
    yaw_osc_deg_s: float = 0.0
    yaw_osc_period_s: float = 60.0


@dataclass
class VisibilityWindow:
    """Which satellites the receiver is allowed to see over `[t0_s, t1_s)`.

    policy:
      all       every satellite above the elevation mask
      keep_n    the `n_keep` highest satellites above the mask
      canyon    the `n_keep` satellites whose azimuth lies closest to the street
                axis `street_heading_deg` (modulo 180 degrees), i.e. the ones a
                street-canyon leaves a view of. This is the policy that produces
                the CLUSTERED geometry `fig:tc-partial` is about: the surviving
                lines of sight share an azimuth, so the update tightens along the
                street and barely at all across it.
      outage    nothing at all

    The windows are half-open and must tile the scenario; `load_scenario` checks
    that they do, because a gap would silently drop epochs.
    """
    t0_s: float
    t1_s: float
    policy: str = "all"
    n_keep: int = 3
    street_heading_deg: float = 0.0


@dataclass
class Fault:
    """One corrupted-measurement channel, for `sec:tc-integrity`.

    kind `nlos` adds a POSITIVE pseudorange bias (a reflected path is a longer
    path, never a shorter one) and drops that satellite's C/N0, over
    `[t0_s, t1_s)`. The Doppler measurement is left alone, which is the
    mechanism `sec:tc-measurement` describes: a reflection corrupts a range far
    more readily than a rate of change.

    `select` picks the victim ONCE, at the first epoch of the window, and holds
    it. `lowest_elevation` chooses among the satellites the visibility policy
    kept; `sat_id` names one outright.
    """
    kind: str = "nlos"
    select: str = "lowest_elevation"
    sat_id: Optional[str] = None
    t0_s: float = 0.0
    t1_s: float = 0.0
    bias_m: float = 50.0
    cn0_drop_db: float = 8.0


@dataclass
class ScenarioConfig:
    name: str
    description: str = ""
    seed: int = 0
    epoch_s: float = 0.0
    anchor: Dict[str, float] = field(default_factory=dict)
    constellation: Dict[str, float] = field(default_factory=dict)
    receiver: Dict[str, float] = field(default_factory=dict)
    clock: Dict[str, float] = field(default_factory=dict)
    observables: Dict[str, float] = field(default_factory=dict)
    legs: List[Leg] = field(default_factory=list)
    visibility: List[VisibilityWindow] = field(default_factory=list)
    faults: List[Fault] = field(default_factory=list)
    imu_config: str = "noise_budget.yaml"

    @property
    def duration_s(self) -> float:
        return float(sum(leg.duration_s for leg in self.legs))

    def as_params(self) -> dict:
        """A JSON-friendly dump of everything injected, for a `prov.json`."""
        return {
            "name": self.name, "seed": self.seed, "epoch_s": self.epoch_s,
            "duration_s": self.duration_s, "anchor": self.anchor,
            "constellation": self.constellation, "receiver": self.receiver,
            "clock": self.clock, "observables": self.observables,
            "imu_config": self.imu_config,
            "legs": [vars(leg) for leg in self.legs],
            "visibility": [vars(w) for w in self.visibility],
            "faults": [vars(f) for f in self.faults],
        }


def load_scenario(name: str, path: Optional[str] = None,
                  **overrides) -> ScenarioConfig:
    """Read one named scenario from `configs/09_tight_scenario.yaml`.

    `overrides` set top-level fields after the merge, which is how a sweep varies
    one parameter without editing the file. Anything overridden lands in
    `as_params()` and therefore in the provenance sidecar, so a swept artifact
    cannot be mistaken for the configured one.
    """
    d = sim_config.load_yaml(path or CONFIG_FILE)
    if name not in d.get("scenarios", {}):
        raise KeyError(f"no scenario {name!r} in {path or CONFIG_FILE}; "
                       f"have {sorted(d.get('scenarios', {}))}")
    base = dict(d.get("defaults", {}))
    spec = dict(d["scenarios"][name])
    for k, v in spec.items():
        base[k] = v
    cfg = ScenarioConfig(
        name=name,
        description=str(base.get("description", "")).strip(),
        seed=int(base["seed"]),
        epoch_s=float(base["epoch_s"]),
        anchor=dict(base["anchor"]),
        constellation=dict(base["constellation"]),
        receiver=dict(base["receiver"]),
        clock=dict(base["clock"]),
        observables=dict(base["observables"]),
        legs=[Leg(**leg) for leg in base["legs"]],
        visibility=[VisibilityWindow(**w) for w in base["visibility"]],
        faults=[Fault(**f) for f in base.get("faults", [])],
        imu_config=str(base.get("imu_config", "noise_budget.yaml")),
    )
    for k, v in overrides.items():
        if not hasattr(cfg, k):
            raise KeyError(f"unknown ScenarioConfig field {k!r}")
        setattr(cfg, k, v)
    _check_visibility_tiles(cfg)
    return cfg


def _check_visibility_tiles(cfg: ScenarioConfig) -> None:
    """A visibility gap drops epochs without saying so, which is exactly the
    class of defect a scenario generator must not be capable of."""
    w = sorted(cfg.visibility, key=lambda x: x.t0_s)
    if not w:
        raise ValueError(f"scenario {cfg.name!r} has no visibility windows")
    if abs(w[0].t0_s) > 1e-9:
        raise ValueError(f"scenario {cfg.name!r} visibility starts at {w[0].t0_s}, not 0")
    for a, b in zip(w, w[1:]):
        if abs(a.t1_s - b.t0_s) > 1e-9:
            raise ValueError(
                f"scenario {cfg.name!r} visibility windows do not tile: "
                f"{a.t1_s} -> {b.t0_s}")
    if abs(w[-1].t1_s - cfg.duration_s) > 1e-9:
        raise ValueError(
            f"scenario {cfg.name!r} visibility ends at {w[-1].t1_s} but the legs "
            f"run to {cfg.duration_s}")


# ---------------------------------------------------------------------------
# trajectory
# ---------------------------------------------------------------------------
def build_trajectory(cfg: ScenarioConfig, fs_hz: Optional[float] = None) -> dict:
    """Exact kinematic truth on a uniform grid at `fs_hz` (default the IMU rate).

    Heading, speed and acceleration are ANALYTIC: the yaw-rate program is
    integrated in closed form rather than accumulated, so the attitude truth
    carries no integration drift of its own. Position is the cumulative
    trapezoid of the analytic velocity, which is the one discretization in here;
    `_selftest` measures it against a refined grid rather than assuming it small.

    Returns a dict with `t_s`, `pos_ned_m`, `vel_ned_m_s`, `acc_ned_m_s2`,
    `yaw_rad`, `yaw_rate_rad_s`, `speed_m_s`, `quat_b_n`, `omega_body_rad_s`,
    `f_body_m_s2`, and `leg_index` / `leg_names`.
    """
    fs = float(cfg.receiver["imu_fs_hz"] if fs_hz is None else fs_hz)
    dt = 1.0 / fs
    n_total = int(round(cfg.duration_s * fs))
    t = np.arange(n_total) * dt

    speed = np.zeros(n_total)
    accel_along = np.zeros(n_total)
    yaw = np.zeros(n_total)
    yaw_rate = np.zeros(n_total)
    leg_index = np.zeros(n_total, dtype=int)

    psi = 0.0
    i0 = 0
    for li, leg in enumerate(cfg.legs):
        n = int(round(leg.duration_s * fs))
        sl = slice(i0, i0 + n)
        tl = np.arange(n) * dt
        v0 = float(leg.speed_ms)
        v1 = v0 if leg.speed_end_ms is None else float(leg.speed_end_ms)
        vdot = (v1 - v0) / leg.duration_s
        speed[sl] = v0 + vdot * tl
        accel_along[sl] = vdot

        r_c = np.radians(leg.yaw_rate_deg_s)
        amp = np.radians(leg.yaw_osc_deg_s)
        T = float(leg.yaw_osc_period_s)
        w = 2.0 * np.pi / T
        yaw_rate[sl] = r_c + amp * np.sin(w * tl)
        yaw[sl] = psi + r_c * tl + (amp / w) * (1.0 - np.cos(w * tl))
        # heading at the END of the leg, evaluated at t = duration (not at the
        # last sample), so a leg boundary does not lose or double one step
        psi = psi + r_c * leg.duration_s + (amp / w) * (1.0 - np.cos(w * leg.duration_s))
        leg_index[sl] = li
        i0 += n

    cy, sy = np.cos(yaw), np.sin(yaw)
    vel = np.stack([speed * cy, speed * sy, np.zeros(n_total)], axis=1)
    acc = np.stack([accel_along * cy - speed * yaw_rate * sy,
                    accel_along * sy + speed * yaw_rate * cy,
                    np.zeros(n_total)], axis=1)
    pos = np.zeros_like(vel)
    pos[1:] = np.cumsum(0.5 * (vel[1:] + vel[:-1]) * dt, axis=0)

    quat = np.array([_quat_ypr(y, 0.0, 0.0) for y in yaw])
    # level, yaw-only motion: the body Down axis IS the yaw axis, so the true
    # angular rate is the yaw rate on the third body axis and nothing else.
    omega_body = np.stack([np.zeros(n_total), np.zeros(n_total), yaw_rate], axis=1)
    f_body = np.einsum("nji,nj->ni", np.array([rotmat(q) for q in quat]), acc - G_NED)

    return {
        "t_s": t, "pos_ned_m": pos, "vel_ned_m_s": vel, "acc_ned_m_s2": acc,
        "yaw_rad": yaw, "yaw_rate_rad_s": yaw_rate, "speed_m_s": speed,
        "quat_b_n": quat, "omega_body_rad_s": omega_body, "f_body_m_s2": f_body,
        "leg_index": leg_index,
        "leg_names": np.array([leg.name for leg in cfg.legs]),
    }


def antenna_states(traj: dict, lever_arm_frd_m: Sequence[float]):
    """(antenna position, antenna velocity) in the navigation frame.

    The satellite measures the ANTENNA, not the inertial sensor, so the scenario
    generates its observables there. Both terms of `p + C^n_b l` and
    `v + C^n_b (omega x l)` are included. The second is the one `eq:tc-hrow`
    deliberately drops in the Doppler row, so a filter that drops it is being
    scored against a truth that did not -- which is the honest arrangement, and
    is recorded in the cache definitions rather than hidden.
    """
    l_b = np.asarray(lever_arm_frd_m, float)
    C = np.array([rotmat(q) for q in traj["quat_b_n"]])          # C^n_b
    p_ant = traj["pos_ned_m"] + np.einsum("nij,j->ni", C, l_b)
    w_cross_l = np.cross(traj["omega_body_rad_s"], l_b)
    v_ant = traj["vel_ned_m_s"] + np.einsum("nij,nj->ni", C, w_cross_l)
    return p_ant, v_ant


# ---------------------------------------------------------------------------
# receiver clock: the two states of eq:tc-clockstate, in metres
# ---------------------------------------------------------------------------
def clock_spectral_densities(h0: float, h_minus2: float):
    """(S_b, S_d) in m^2/s and m^2/s^3 from the oscillator's Allan coefficients.

    The standard two-state receiver-clock model takes the white-frequency
    coefficient h0 and the random-walk-frequency coefficient h_-2 of the Allan
    variance and maps them to the phase and frequency process-noise densities as
    S_b = c^2 h0 / 2 and S_d = 2 pi^2 c^2 h_-2, the factor c^2 being what carries
    them from fractional-frequency units into the metres CH9-R6(iv) requires.

    PROVENANCE NOTE, deliberately loud: this pair of constants is the one thing
    in this module that is quoted from the standard treatment (Brown & Hwang's
    two-state clock model) rather than derived here or measured. `sec:tc-measurement`
    made the same call and chose NOT to print them pending a page reference. So
    they are used here to GENERATE a scenario -- where their exact value changes
    only how fast the synthetic clock wanders, and nothing a reader is asked to
    believe -- and no artifact of this module prints them as fact. If a chapter
    ever wants them in text, they need pinning first.
    """
    c2 = C_LIGHT_M_S ** 2
    return 0.5 * c2 * float(h0), 2.0 * np.pi ** 2 * c2 * float(h_minus2)


def clock_process_noise(S_b: float, S_d: float, dt: float) -> np.ndarray:
    """`eq:tc-clockq`: the discrete process noise of the two-state clock over
    `dt`, in metres. Written exactly as the chapter writes it, so the estimator
    and the generator cannot drift apart."""
    return np.array([[S_b * dt + S_d * dt ** 3 / 3.0, S_d * dt ** 2 / 2.0],
                     [S_d * dt ** 2 / 2.0, S_d * dt]])


def simulate_clock(cfg: ScenarioConfig, t_epoch_s: np.ndarray):
    """Receiver clock bias and drift at each GNSS epoch, both in metres
    (bias) and metres per second (drift).

    Propagated as the same two-state integrator the filter carries, driven by
    `clock_process_noise`. The bias integrates the drift over each step exactly,
    so the truth obeys the model the estimator assumes and any inconsistency the
    filter shows is the filter's.
    """
    S_b, S_d = clock_spectral_densities(cfg.clock["h0"], cfg.clock["h_minus2"])
    n = len(t_epoch_s)
    x = np.array([float(cfg.clock["bias0_m"]), float(cfg.clock["drift0_m_s"])])
    out = np.zeros((n, 2))
    out[0] = x
    rng = _rng(cfg.seed, _STREAM_CLOCK)
    for k in range(1, n):
        dt = float(t_epoch_s[k] - t_epoch_s[k - 1])
        Q = clock_process_noise(S_b, S_d, dt)
        L = np.linalg.cholesky(Q)
        x = np.array([x[0] + x[1] * dt, x[1]]) + L @ rng.standard_normal(2)
        out[k] = x
    return out[:, 0], out[:, 1], (S_b, S_d)


# ---------------------------------------------------------------------------
# visibility policies
# ---------------------------------------------------------------------------
def _window_for(cfg: ScenarioConfig, t: float) -> VisibilityWindow:
    for w in cfg.visibility:
        if w.t0_s - 1e-9 <= t < w.t1_s - 1e-9:
            return w
    return cfg.visibility[-1]


def apply_visibility(window: VisibilityWindow, elev_deg: np.ndarray,
                     azim_deg: np.ndarray, elev_mask_deg: float) -> np.ndarray:
    """Boolean keep-mask over all satellites, for one epoch."""
    above = visible_mask(elev_deg, elev_mask_deg)
    if window.policy == "outage":
        return np.zeros_like(above)
    if window.policy == "all":
        return above
    idx = np.flatnonzero(above)
    if len(idx) == 0:
        return above
    if window.policy == "keep_n":
        order = idx[np.argsort(-elev_deg[idx])]
    elif window.policy == "canyon":
        # angular distance from the street axis, modulo 180 degrees: a street
        # lets through the satellites in front of and behind you, not the ones
        # over the buildings on either side.
        d = np.abs((azim_deg[idx] - window.street_heading_deg + 90.0) % 180.0 - 90.0)
        order = idx[np.argsort(d)]
    else:
        raise ValueError(f"unknown visibility policy {window.policy!r}")
    keep = np.zeros_like(above)
    keep[order[:int(window.n_keep)]] = True
    return keep


# ---------------------------------------------------------------------------
# the scenario itself
# ---------------------------------------------------------------------------
@dataclass
class TightScenario:
    """One built scenario. Arrays only; nothing here needs recomputing.

    INERTIAL (uniform, at `imu_fs_hz`)
      t_imu_s, gyro_rad_s, accel_m_s2      measured (biased, noisy)
      truth[...]                            everything injected, see `build_scenario`

    GNSS (one row per epoch)
      t_gnss_s, n_visible, gdop/hdop/vdop, clock_bias_m, clock_drift_m_s,
      window_policy, leg_index_at_epoch

    OBSERVATIONS (one row per satellite per epoch -- a flat table, because the
    number of satellites changes and a ragged array helps nobody)
      obs_epoch, obs_sat, obs_pseudorange_m, obs_doppler_m_s, obs_cn0_dbhz,
      obs_elev_deg, obs_azim_deg, obs_los_ned, obs_sigma_pr_m,
      obs_sigma_doppler_m_s, obs_is_faulted, obs_range_true_m,
      obs_range_rate_true_m_s, obs_sagnac_m, obs_sat_pos_ned_m,
      obs_sat_vel_ned_m_s

    A note on which of those an ESTIMATOR may eat. `obs_sat_pos_ned_m` and
    `obs_sat_vel_ned_m_s` are ephemeris-class inputs: a real receiver computes
    them from the broadcast navigation message, so a filter consuming them is
    not consuming truth. `obs_range_true_m`, `obs_range_rate_true_m_s` and
    everything under `truth` ARE truth and belong only in scoring.
    """
    cfg: ScenarioConfig
    t_imu_s: np.ndarray
    gyro_rad_s: np.ndarray
    accel_m_s2: np.ndarray
    t_gnss_s: np.ndarray
    n_visible: np.ndarray
    gdop: np.ndarray
    hdop: np.ndarray
    vdop: np.ndarray
    clock_bias_m: np.ndarray
    clock_drift_m_s: np.ndarray
    window_policy: np.ndarray
    obs_epoch: np.ndarray
    obs_sat: np.ndarray
    obs_pseudorange_m: np.ndarray
    obs_doppler_m_s: np.ndarray
    obs_cn0_dbhz: np.ndarray
    obs_elev_deg: np.ndarray
    obs_azim_deg: np.ndarray
    obs_los_ned: np.ndarray
    obs_sigma_pr_m: np.ndarray
    obs_sigma_doppler_m_s: np.ndarray
    obs_is_faulted: np.ndarray
    obs_range_true_m: np.ndarray
    obs_range_rate_true_m_s: np.ndarray
    obs_sagnac_m: np.ndarray
    obs_sat_pos_ned_m: np.ndarray
    obs_sat_vel_ned_m_s: np.ndarray
    truth: dict
    meta: dict

    def epoch_slice(self, k: int) -> slice:
        """Rows of the observation table belonging to epoch `k`. The table is
        built epoch-major, so this is a contiguous slice and stays one."""
        lo = int(np.searchsorted(self.obs_epoch, k, side="left"))
        hi = int(np.searchsorted(self.obs_epoch, k, side="right"))
        return slice(lo, hi)


def build_scenario(cfg: ScenarioConfig) -> TightScenario:
    """Build the whole thing. Deterministic given `(cfg.seed, numpy version)`.

    Order of operations matters for reproducibility and is fixed: trajectory,
    then inertial measurements, then the clock, then per-epoch observables. Each
    noise channel draws from its own sub-stream (`_rng`), so adding a fault or
    changing a visibility window does not shift the inertial noise.
    """
    rx = cfg.receiver
    obs_cfg = cfg.observables
    traj = build_trajectory(cfg)
    imu_params = sim_config.imu_params_from_yaml(cfg.imu_config)
    accel_meas, gyro_meas, comps = apply_measurement_model(
        traj["f_body_m_s2"], traj["omega_body_rad_s"], imu_params,
        float(rx["imu_fs_hz"]), int(cfg.seed) + _STREAM_IMU)

    p_ant_ned, v_ant_ned = antenna_states(traj, rx["lever_arm_frd_m"])

    const = Constellation(**{k: v for k, v in cfg.constellation.items()})
    anchor_ecef, C_e_n = anchor_frame(cfg.anchor["lat_deg"], cfg.anchor["lon_deg"],
                                      cfg.anchor["h_m"])
    C_n_e = C_e_n.T

    gnss_fs = float(rx["gnss_fs_hz"])
    step = int(round(float(rx["imu_fs_hz"]) / gnss_fs))
    epoch_idx = np.arange(0, len(traj["t_s"]), step)
    t_epoch = traj["t_s"][epoch_idx]
    n_epoch = len(t_epoch)

    clk_b, clk_d, (S_b, S_d) = simulate_clock(cfg, t_epoch)

    rng_pr = _rng(cfg.seed, _STREAM_PSEUDORANGE)
    rng_do = _rng(cfg.seed, _STREAM_DOPPLER)
    rng_cn = _rng(cfg.seed, _STREAM_CN0)

    sigma_pr_zenith = float(obs_cfg["pseudorange_sigma_zenith_m"])
    sigma_do_zenith = float(obs_cfg["doppler_sigma_zenith_m_s"])
    cn0_z = float(obs_cfg["cn0_zenith_dbhz"])
    cn0_h = float(obs_cfg["cn0_horizon_dbhz"])
    cn0_sd = float(obs_cfg["cn0_sigma_db"])
    iono_z = float(obs_cfg.get("residual_iono_zenith_m", 0.0))
    tropo_z = float(obs_cfg.get("residual_tropo_zenith_m", 0.0))
    elev_mask = float(rx["elev_mask_deg"])

    cols = {k: [] for k in (
        "epoch", "sat", "pr", "doppler", "cn0", "elev", "azim", "los",
        "sigma_pr", "sigma_do", "faulted", "range_true", "rate_true", "sagnac",
        "sat_pos_ned", "sat_vel_ned")}
    n_vis = np.zeros(n_epoch, dtype=int)
    gdop = np.full(n_epoch, np.inf)
    hdop = np.full(n_epoch, np.inf)
    vdop = np.full(n_epoch, np.inf)
    policies = np.empty(n_epoch, dtype=object)
    fault_sat = {}                     # fault index -> satellite index, chosen once
    fault_log = []

    for k, (i_imu, t) in enumerate(zip(epoch_idx, t_epoch)):
        p_ecef = anchor_ecef + C_n_e @ p_ant_ned[i_imu]
        v_ecef = C_n_e @ v_ant_ned[i_imu]
        g = transmit_geometry(const, cfg.epoch_s + float(t), p_ecef, v_ecef, C_e_n=C_e_n)

        window = _window_for(cfg, float(t))
        policies[k] = window.policy
        keep = apply_visibility(window, g.elevation_deg, g.azimuth_deg, elev_mask)
        sats = np.flatnonzero(keep)
        n_vis[k] = len(sats)
        if len(sats) >= 4:
            gdop[k], hdop[k], vdop[k] = dop_from_los_ned(g.los_ned[sats])

        if len(sats) == 0:
            continue

        el = g.elevation_deg[sats]
        sin_el = np.sin(np.radians(np.maximum(el, 5.0)))
        sig_pr = sigma_pr_zenith / sin_el
        sig_do = sigma_do_zenith / sin_el
        atmos = (iono_z + tropo_z) / sin_el

        pr = (g.range_m[sats] + clk_b[k] + atmos
              + rng_pr.standard_normal(len(sats)) * sig_pr)
        do = (g.range_rate_m_s[sats] + clk_d[k]
              + rng_do.standard_normal(len(sats)) * sig_do)
        cn0 = (cn0_h + (cn0_z - cn0_h) * np.clip(el, 0.0, 90.0) / 90.0
               + rng_cn.standard_normal(len(sats)) * cn0_sd)

        faulted = np.zeros(len(sats), dtype=bool)
        for fi, f in enumerate(cfg.faults):
            if not (f.t0_s - 1e-9 <= t < f.t1_s - 1e-9):
                continue
            if fi not in fault_sat:
                fault_sat[fi] = _choose_fault_sat(f, sats, g, const)
                fault_log.append({"fault": fi, "kind": f.kind,
                                  "sat": str(const.sat_ids[fault_sat[fi]]),
                                  "sat_index": int(fault_sat[fi]),
                                  "t0_s": f.t0_s, "t1_s": f.t1_s,
                                  "bias_m": f.bias_m,
                                  "elev_at_onset_deg": float(g.elevation_deg[fault_sat[fi]])})
            hit = sats == fault_sat[fi]
            if not hit.any():
                continue
            pr[hit] += f.bias_m
            cn0[hit] -= f.cn0_drop_db
            faulted |= hit

        cols["epoch"].append(np.full(len(sats), k, dtype=int))
        cols["sat"].append(sats)
        cols["pr"].append(pr)
        cols["doppler"].append(do)
        cols["cn0"].append(cn0)
        cols["elev"].append(el)
        cols["azim"].append(g.azimuth_deg[sats])
        cols["los"].append(g.los_ned[sats])
        cols["sigma_pr"].append(sig_pr)
        cols["sigma_do"].append(sig_do)
        cols["faulted"].append(faulted)
        cols["range_true"].append(g.range_m[sats])
        cols["rate_true"].append(g.range_rate_m_s[sats])
        cols["sagnac"].append(g.sagnac_m[sats])
        # The satellite's own state, in the navigation frame, relative to the
        # scenario anchor. This is an EPHEMERIS-CLASS input, not truth about the
        # receiver: a real filter computes exactly this from the broadcast
        # navigation message and its own clock. Publishing it means an estimator
        # can predict a pseudorange at ITS OWN position estimate without touching
        # any truth array -- which makes its information diet checkable by
        # inspection instead of by argument (coder-expert's request, 2026-07-29).
        cols["sat_pos_ned"].append((g.sat_pos_ecef[sats] - anchor_ecef) @ C_e_n.T)
        cols["sat_vel_ned"].append(g.sat_vel_ecef[sats] @ C_e_n.T)

    def _cat(key, dtype=float, width=None):
        if not cols[key]:
            return np.zeros((0, width) if width else 0, dtype=dtype)
        return np.concatenate(cols[key]).astype(dtype)

    truth = dict(traj)
    truth.update({
        "antenna_pos_ned_m": p_ant_ned,
        "antenna_vel_ned_m_s": v_ant_ned,
        "lever_arm_frd_m": np.asarray(rx["lever_arm_frd_m"], float),
        "accel_bias_m_s2": imu_params.accel.bias.copy(),
        "gyro_bias_rad_s": imu_params.gyro.bias.copy(),
        "accel_noise_density": imu_params.accel.noise_density.copy(),
        "gyro_noise_density": imu_params.gyro.noise_density.copy(),
        "clock_bias_m": clk_b,
        "clock_drift_m_s": clk_d,
        "clock_S_b_m2_s": S_b,
        "clock_S_d_m2_s3": S_d,
        "anchor_ecef_m": anchor_ecef,
        "C_ecef_to_ned": C_e_n,
        "epoch_imu_index": epoch_idx,
        "faults": fault_log,
    })

    meta = {
        "scenario": cfg.name,
        "description": cfg.description,
        "kind": "synthetic",
        "sat_ids": const.sat_ids,
        "orbital_period_s": const.orbital_period_s(),
        "imu_config": cfg.imu_config,
        "imu_components": comps,
    }

    return TightScenario(
        cfg=cfg,
        t_imu_s=traj["t_s"], gyro_rad_s=gyro_meas, accel_m_s2=accel_meas,
        t_gnss_s=t_epoch, n_visible=n_vis, gdop=gdop, hdop=hdop, vdop=vdop,
        clock_bias_m=clk_b, clock_drift_m_s=clk_d,
        window_policy=policies.astype(str),
        obs_epoch=_cat("epoch", int), obs_sat=_cat("sat", int),
        obs_pseudorange_m=_cat("pr"), obs_doppler_m_s=_cat("doppler"),
        obs_cn0_dbhz=_cat("cn0"), obs_elev_deg=_cat("elev"),
        obs_azim_deg=_cat("azim"),
        obs_los_ned=(np.concatenate(cols["los"]) if cols["los"]
                     else np.zeros((0, 3))),
        obs_sigma_pr_m=_cat("sigma_pr"), obs_sigma_doppler_m_s=_cat("sigma_do"),
        obs_is_faulted=_cat("faulted", bool),
        obs_range_true_m=_cat("range_true"),
        obs_range_rate_true_m_s=_cat("rate_true"),
        obs_sagnac_m=_cat("sagnac"),
        obs_sat_pos_ned_m=(np.concatenate(cols["sat_pos_ned"])
                           if cols["sat_pos_ned"] else np.zeros((0, 3))),
        obs_sat_vel_ned_m_s=(np.concatenate(cols["sat_vel_ned"])
                             if cols["sat_vel_ned"] else np.zeros((0, 3))),
        truth=truth, meta=meta)


def _choose_fault_sat(f: Fault, sats: np.ndarray, g, const: Constellation) -> int:
    if f.sat_id is not None:
        idx = np.flatnonzero(const.sat_ids == f.sat_id)
        if not len(idx):
            raise ValueError(f"fault names satellite {f.sat_id!r}, which is not in "
                             f"this constellation")
        return int(idx[0])
    if f.select == "lowest_elevation":
        return int(sats[np.argmin(g.elevation_deg[sats])])
    if f.select == "highest_elevation":
        return int(sats[np.argmax(g.elevation_deg[sats])])
    raise ValueError(f"unknown fault selection {f.select!r}")


# ---------------------------------------------------------------------------
# the observability triple
# ---------------------------------------------------------------------------
OBSERVABILITY_ARMS = ("obs_straight", "obs_constant_turn", "obs_changing_turn")


def observability_triple(path: Optional[str] = None) -> Dict[str, TightScenario]:
    """The three arms of `fig:tc-observability`, built and checked as a set.

    `sec:tc-unified` claims a lever arm is estimable under CHANGING angular
    velocity and not under translation or a CONSTANT turn rate. Two arms cannot
    test that: a straight-versus-weaving pair would also be explained by "any
    rotation helps", which is the reading the constant-turn arm exists to kill.

    The function asserts the same-diet property rather than trusting the YAML:
    the three arms must agree on seed, duration, sky, clock and speed profile,
    and differ only in the yaw program. If someone edits one arm's speed the
    build fails here instead of producing a comparison that silently measures
    two things at once.
    """
    arms = {name: load_scenario(name, path) for name in OBSERVABILITY_ARMS}
    ref = arms[OBSERVABILITY_ARMS[0]]
    for name, cfg in arms.items():
        for fieldname in ("seed", "epoch_s", "anchor", "constellation",
                          "receiver", "clock", "observables"):
            if getattr(cfg, fieldname) != getattr(ref, fieldname):
                raise ValueError(
                    f"observability arms must share {fieldname}; {name} differs "
                    f"from {ref.name}. See the same-diet rule (playbook §7).")
        if abs(cfg.duration_s - ref.duration_s) > 1e-9:
            raise ValueError(f"observability arm {name} has a different duration")
        speeds = [(leg.speed_ms, leg.speed_end_ms) for leg in cfg.legs]
        ref_speeds = [(leg.speed_ms, leg.speed_end_ms) for leg in ref.legs]
        if speeds != ref_speeds:
            raise ValueError(
                f"observability arm {name} has a different speed profile "
                f"{speeds} vs {ref_speeds}; only the yaw program may differ")
    return {name: build_scenario(cfg) for name, cfg in arms.items()}


# ---------------------------------------------------------------------------
def _selftest():
    """`python3 -m sim.gnss_scenario` -- the invariants worth checking by hand."""
    cfg = load_scenario("tc_urban_drive")
    sc = build_scenario(cfg)
    print(f"{cfg.name}: {cfg.duration_s:.0f} s, {len(sc.t_gnss_s)} epochs, "
          f"{len(sc.obs_epoch)} observations")
    for pol in ("all", "canyon", "outage"):
        m = sc.window_policy == pol
        if m.any():
            print(f"  {pol:8s} epochs {m.sum():4d}  visible sats "
                  f"{sc.n_visible[m].min()}-{sc.n_visible[m].max()}")
    print(f"  clock bias {sc.clock_bias_m[0]:.1f} -> {sc.clock_bias_m[-1]:.1f} m, "
          f"drift {sc.clock_drift_m_s[0]:.2f} -> {sc.clock_drift_m_s[-1]:.2f} m/s")
    print(f"  faults: {sc.truth['faults']}")
    # trajectory discretization: compare against a 10x finer grid
    fine = build_trajectory(cfg, fs_hz=float(cfg.receiver["imu_fs_hz"]) * 10)
    err = np.linalg.norm(fine["pos_ned_m"][::10] - sc.truth["pos_ned_m"], axis=1)
    print(f"  position integration error vs a 10x grid: max {err.max() * 1e3:.3f} mm "
          f"over {np.linalg.norm(np.diff(sc.truth['pos_ned_m'], axis=0), axis=1).sum():.0f} m of path")


if __name__ == "__main__":
    _selftest()
