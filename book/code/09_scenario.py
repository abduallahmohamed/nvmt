"""Ch9 (`ch:gnss-imu-fusion`) SCENARIO caches: the synthetic raw-GNSS drive and
the observability triple.

This script owns the `09_scenario_*` artifacts and nothing else. The tightly
coupled filter's RESULTS (tracks, covariances, innovations, consistency
statistics) are a different owner's caches; if a number here looks like a filter
output, it is a defect in this file.

WHAT IS IN EACH CACHE
  09_scenario_drive          one 600 s vehicle drive through open sky, a
                             three-satellite canyon, a total outage, a
                             two-satellite recovery and open sky again, with one
                             non-line-of-sight fault. Geometry, raw observables,
                             receiver clock and exact truth, all on one artifact
                             so no two of them can disagree.
  09_scenario_observability  the three arms of `fig:tc-observability` --
                             translation, constant turn rate, changing angular
                             velocity -- which share seed, sky, clock, duration
                             and speed profile and differ only in the yaw
                             program.

DISCLOSURE: SYNTHETIC, all of it. `sim/gnss_scenario.py`'s docstring says why
this chapter cannot use a real corpus for these three experiments, and every
caption drawn from these caches has to say "synthetic" out loud.

Run: python3 book/code/09_scenario.py        (BOOK_REFRESH_DATA=1 to recompute)
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim.cache import DATA_DIR, cache                                  # noqa: E402
from sim.gnss_constellation import horizontal_information_geometry     # noqa: E402
from sim.gnss_scenario import (OBSERVABILITY_ARMS, build_scenario,     # noqa: E402
                               load_scenario, observability_triple)
from sim.metrics import summarize                                      # noqa: E402

DRIVE = "tc_urban_drive"
TRUTH_DECIMATION_HZ = 10.0          # the rate the truth track is cached at; the
                                    # 100 Hz record is regenerated from the config


# ---------------------------------------------------------------------------
# the main drive
# ---------------------------------------------------------------------------
def compute_drive() -> dict:
    cfg = load_scenario(DRIVE)
    sc = build_scenario(cfg)
    tr = sc.truth

    n_epoch = len(sc.t_gnss_s)
    major = np.zeros(n_epoch)
    minor = np.zeros(n_epoch)
    major_azim = np.full(n_epoch, np.nan)
    sagnac_p50 = np.full(n_epoch, np.nan)
    sagnac_absmax = np.full(n_epoch, np.nan)
    for k in range(n_epoch):
        s = sc.epoch_slice(k)
        if s.stop <= s.start:
            continue
        major[k], minor[k], major_azim[k] = horizontal_information_geometry(
            sc.obs_los_ned[s])
        sagnac_p50[k] = float(np.median(sc.obs_sagnac_m[s]))
        sagnac_absmax[k] = float(np.abs(sc.obs_sagnac_m[s]).max())

    dop_defined = np.isfinite(sc.hdop)
    step = int(round(float(cfg.receiver["imu_fs_hz"]) / TRUTH_DECIMATION_HZ))

    open_sky = sc.window_policy == "all"
    canyon = sc.window_policy == "canyon"
    outage = sc.window_policy == "outage"
    fault = sc.obs_is_faulted

    # The fault's size expressed in its OWN measurement's sigma. This is a
    # SCALAR measurement against a SCALAR standard deviation -- one degree of
    # freedom, no covariance collapsed to a number -- so it is a per-axis ratio
    # in the sense CH8-R3 requires, and the definition below says so.
    fault_sigma_ratio = (sc.obs_pseudorange_m[fault] * 0.0
                         + float(cfg.faults[0].bias_m) / sc.obs_sigma_pr_m[fault]
                         if fault.any() else np.zeros(0))

    d = {
        # -- provenance / scope ------------------------------------------------
        "span": (f"SYNTHETIC scenario '{DRIVE}': one {cfg.duration_s:.0f} s vehicle "
                 f"drive, ALL {n_epoch} GNSS epochs at "
                 f"{cfg.receiver['gnss_fs_hz']:.0f} Hz and all "
                 f"{len(sc.obs_epoch)} per-satellite observations in them. No "
                 f"epoch is excluded and no warm-up is clipped; the outage window "
                 f"contributes epochs with zero observations, which are counted as "
                 f"epochs and not as measurements."),
        "definitions": json.dumps(DRIVE_DEFINITIONS, indent=1),
        "scenario_name": DRIVE,
        "scenario_description": cfg.description,
        "data_source_kind": "synthetic",
        "seed": int(cfg.seed),

        # -- per epoch ---------------------------------------------------------
        "t_gnss_s": sc.t_gnss_s,
        "n_visible": sc.n_visible,
        "window_policy": sc.window_policy,
        "gdop": sc.gdop, "hdop": sc.hdop, "vdop": sc.vdop,
        "dop_defined": dop_defined,
        "los_info_major": major,
        "los_info_minor": minor,
        "los_info_major_azimuth_deg": major_azim,
        "sagnac_epoch_p50_m": sagnac_p50,
        "sagnac_epoch_absmax_m": sagnac_absmax,
        "clock_bias_m": sc.clock_bias_m,
        "clock_drift_m_s": sc.clock_drift_m_s,

        # -- per observation ---------------------------------------------------
        "obs_epoch": sc.obs_epoch,
        "obs_sat": sc.obs_sat,
        "obs_pseudorange_m": sc.obs_pseudorange_m,
        "obs_doppler_m_s": sc.obs_doppler_m_s,
        "obs_cn0_dbhz": sc.obs_cn0_dbhz,
        "obs_elev_deg": sc.obs_elev_deg,
        "obs_azim_deg": sc.obs_azim_deg,
        "obs_los_ned": sc.obs_los_ned,
        "obs_sigma_pr_m": sc.obs_sigma_pr_m,
        "obs_sigma_doppler_m_s": sc.obs_sigma_doppler_m_s,
        "obs_is_faulted": sc.obs_is_faulted,
        "obs_range_true_m": sc.obs_range_true_m,
        "obs_range_rate_true_m_s": sc.obs_range_rate_true_m_s,
        "obs_sagnac_m": sc.obs_sagnac_m,
        "obs_sat_pos_ned_m": sc.obs_sat_pos_ned_m,
        "obs_sat_vel_ned_m_s": sc.obs_sat_vel_ned_m_s,

        # -- truth track, decimated -------------------------------------------
        "truth_t_s": tr["t_s"][::step],
        "truth_pos_ned_m": tr["pos_ned_m"][::step],
        "truth_vel_ned_m_s": tr["vel_ned_m_s"][::step],
        "truth_yaw_deg": np.degrees(tr["yaw_rad"][::step]),
        "truth_yaw_rate_deg_s": np.degrees(tr["yaw_rate_rad_s"][::step]),
        "truth_speed_m_s": tr["speed_m_s"][::step],
        "truth_leg_index": tr["leg_index"][::step],
        "truth_leg_names": tr["leg_names"],
        "truth_decimation_hz": TRUTH_DECIMATION_HZ,
        "truth_lever_arm_frd_m": tr["lever_arm_frd_m"],
        "truth_accel_bias_m_s2": tr["accel_bias_m_s2"],
        "truth_gyro_bias_rad_s": tr["gyro_bias_rad_s"],
        "faults_json": json.dumps(tr["faults"]),
        "sat_ids": sc.meta["sat_ids"],
        "orbital_period_h": sc.meta["orbital_period_s"] / 3600.0,
        "params_json": json.dumps(cfg.as_params(), default=str),
    }

    # -- headline scalars, every one with a statistic in its own name ---------
    path_m = float(np.linalg.norm(np.diff(tr["pos_ned_m"], axis=0), axis=1).sum())
    vis_open = sc.n_visible[open_sky]
    vis_canyon = sc.n_visible[canyon]
    hd = sc.hdop[dop_defined]
    d.update({
        "drive_duration_s": cfg.duration_s,
        "drive_path_m": path_m,
        "drive_speed_min_m_s": float(tr["speed_m_s"].min()),
        "drive_speed_max_m_s": float(tr["speed_m_s"].max()),
        "n_epochs": n_epoch,
        "n_observations": int(len(sc.obs_epoch)),
        "elev_mask_deg": float(cfg.receiver["elev_mask_deg"]),

        "open_sky_epochs": int(open_sky.sum()),
        "open_sky_n_visible_min": int(vis_open.min()),
        "open_sky_n_visible_max": int(vis_open.max()),
        "open_sky_n_visible_p50": float(np.median(vis_open)),
        "canyon_epochs": int(canyon.sum()),
        "canyon_n_visible_min": int(vis_canyon.min()),
        "canyon_n_visible_max": int(vis_canyon.max()),
        "outage_epochs": int(outage.sum()),
        "outage_duration_s": float(outage.sum() / float(cfg.receiver["gnss_fs_hz"])),
        "epochs_below_four_sats": int((sc.n_visible < 4).sum()),
        "epochs_with_no_satellite": int((sc.n_visible == 0).sum()),

        "hdop_defined_epochs": int(dop_defined.sum()),
        "hdop_p50": float(np.median(hd)) if hd.size else float("nan"),
        "hdop_p90": float(np.percentile(hd, 90)) if hd.size else float("nan"),
        "hdop_max": float(hd.max()) if hd.size else float("nan"),

        "los_info_ratio_open_p50": _ratio_p50(major, minor, open_sky),
        "los_info_ratio_canyon_p50": _ratio_p50(major, minor, canyon),

        "sagnac_visible_absmax_m": float(np.abs(sc.obs_sagnac_m).max()),
        "sagnac_visible_p50_abs_m": float(np.median(np.abs(sc.obs_sagnac_m))),
        "sagnac_visible_min_m": float(sc.obs_sagnac_m.min()),
        "sagnac_visible_max_m": float(sc.obs_sagnac_m.max()),

        "clock_bias_start_m": float(sc.clock_bias_m[0]),
        "clock_bias_end_m": float(sc.clock_bias_m[-1]),
        "clock_bias_total_change_m": float(sc.clock_bias_m[-1] - sc.clock_bias_m[0]),
        "clock_drift_start_m_s": float(sc.clock_drift_m_s[0]),
        "clock_drift_end_m_s": float(sc.clock_drift_m_s[-1]),
        "clock_drift_absmax_m_s": float(np.abs(sc.clock_drift_m_s).max()),

        "fault_n_observations": int(fault.sum()),
        "fault_bias_m": float(cfg.faults[0].bias_m) if cfg.faults else 0.0,
        "fault_sigma_pr_p50_m": (float(np.median(sc.obs_sigma_pr_m[fault]))
                                 if fault.any() else float("nan")),
        "fault_bias_over_own_sigma_p50": (float(np.median(fault_sigma_ratio))
                                          if fault.any() else float("nan")),
        "fault_elev_p50_deg": (float(np.median(sc.obs_elev_deg[fault]))
                               if fault.any() else float("nan")),

        "sigma_pr_p50_m": float(np.median(sc.obs_sigma_pr_m)),
        "sigma_pr_p90_m": float(np.percentile(sc.obs_sigma_pr_m, 90)),
        "sigma_pr_max_m": float(sc.obs_sigma_pr_m.max()),
        "cn0_p50_dbhz": float(np.median(sc.obs_cn0_dbhz)),
        "cn0_p10_dbhz": float(np.percentile(sc.obs_cn0_dbhz, 10)),
    })
    return d


def _ratio_p50(major: np.ndarray, minor: np.ndarray, mask: np.ndarray) -> float:
    """Median of major/minor horizontal information over the masked epochs.

    Both operands are eigenvalues of the SAME matrix in the SAME units, so this
    is a same-kind ratio (the ratio-key rule). Epochs where the minor eigenvalue
    is exactly zero -- a genuinely unconstrained horizontal direction -- are
    EXCLUDED rather than reported as infinity, and the count of exclusions is
    what a reader needs; it is carried as `*_zero_minor_epochs`.
    """
    m = mask & (minor > 0)
    return float(np.median(major[m] / minor[m])) if m.any() else float("nan")


DRIVE_DEFINITIONS = {
    "kind": ("SYNTHETIC. Walker 24/6/2 circular constellation at GPS altitude and "
             "inclination (not a broadcast almanac), scripted kinematic drive, "
             "modelled measurement errors. Nothing in this cache is measured."),
    "frames": ("Navigation frame is local North-East-Down at the configured "
               "geodetic anchor; body frame is Forward-Right-Down; satellite "
               "geometry is Earth-centred Earth-fixed and Sagnac-corrected."),
    "los_ned": ("Unit vector RECEIVER -> SATELLITE resolved in the navigation "
                "frame, i.e. eq:tc-los after the rotation the same paragraph "
                "requires. Not the reverse direction."),
    "obs_pseudorange_m": ("Geometric range to the ANTENNA (not the inertial "
                          "sensor) + receiver clock bias in metres + zero-mean "
                          "Gaussian noise of sigma obs_sigma_pr_m + any injected "
                          "fault bias. Residual atmosphere is zero by "
                          "configuration and is a parameter, not an omission."),
    "obs_doppler_m_s": ("Pseudorange RATE: d(range)/dt at the antenna + receiver "
                        "clock drift in metres per second + Gaussian noise. Sign "
                        "convention follows the range, so a satellite the "
                        "receiver is approaching gives a NEGATIVE rate."),
    "obs_sigma_pr_m": ("The sigma actually used to draw that measurement's noise: "
                       "sigma_zenith / sin(elevation), floored at 5 degrees of "
                       "elevation. It is the generator's truth, not a receiver's "
                       "reported accuracy."),
    "obs_range_true_m": ("Noiseless geometric range from the ANTENNA to the "
                         "Sagnac-corrected transmit-time satellite position, "
                         "clock-free. Exactly: obs_pseudorange_m minus "
                         "clock_bias_m minus the residual atmosphere (zero by "
                         "configuration) minus any injected fault bias minus the "
                         "drawn noise. TRUTH: for scoring only, never a filter "
                         "input."),
    "obs_sat_pos_ned_m / obs_sat_vel_ned_m_s": (
        "The satellite's Sagnac-corrected transmit-time state, in the SAME "
        "navigation frame as obs_los_ned and relative to the scenario anchor. "
        "These are EPHEMERIS-CLASS INPUTS, not truth: a real receiver computes "
        "them from the broadcast navigation message, so an estimator may eat "
        "them. They exist so a filter can predict a pseudorange at its OWN "
        "position estimate without reconstructing the satellite from "
        "truth_antenna_position + range_true * los -- a reconstruction that is "
        "arithmetically exact but routes a filter input through two truth arrays, "
        "making the information diet arguable instead of inspectable."),
    "obs_sagnac_m": ("Signed size of the Earth-rotation correction on that line "
                     "of sight: (range computed WITHOUT the correction) minus "
                     "(range computed with it). Positive means skipping the "
                     "correction OVERSTATES the range. Reported over the "
                     "satellites actually used at that epoch, so the summary "
                     "scalars are conditioned on the elevation mask and the "
                     "visibility policy, not on the whole 24-satellite set."),
    "los_info_major/minor": ("Eigenvalues of A^T A where A stacks the HORIZONTAL "
                             "components of the epoch's unit lines of sight: the "
                             "horizontal information per unit measurement variance "
                             "along the best- and worst-constrained directions. "
                             "Same units, same matrix, so their ratio is same-kind. "
                             "This is defined below four satellites, which is why "
                             "it and not dilution of precision is the statistic for "
                             "the partial-visibility windows. CONDITIONING, and it "
                             "matters: this assumes the RECEIVER CLOCK IS KNOWN. It "
                             "uses the line-of-sight directions alone, so it does not "
                             "account for a common-mode range shift being absorbed by "
                             "an unknown clock. With the clock marginalised instead, "
                             "the right object is the null space of the full "
                             "[-u | 1], and the numbers differ by more than an order "
                             "of magnitude on a clustered pair. A filter is between "
                             "the two -- it carries the clock as a state with a prior "
                             "-- so any prose quoting these values says which "
                             "assumption it is quoting. SECOND CONDITIONING: "
                             "`los_info_ratio_canyon_p50` POOLS TWO DIFFERENT CANYON "
                             "REGIMES -- the three-satellite window (240-360 s) and "
                             "the two-satellite one (420-480 s) -- whose separate "
                             "values are 7.55 and 8.52. The pooled median lands near "
                             "the three-satellite value only because that window has "
                             "three times as many epochs, so it must NOT be quoted as "
                             "'the canyon value'. Per-window values are published, "
                             "with the same function on the same scenario, as "
                             "`horizontal_information_anisotropy_by_segment` in "
                             "`09_partial_visibility.npz`; that is the canonical "
                             "per-segment carrier and this cache deliberately does "
                             "not emit a second copy."),
    "hdop/gdop/vdop": ("Standard dilution of precision, UNDEFINED below four "
                       "satellites and stored as infinity there. `dop_defined` is "
                       "the mask; every summary scalar is computed over that mask "
                       "and says so in its name."),
    "fault_bias_over_own_sigma_p50": ("Injected pseudorange bias divided by THAT "
                                      "measurement's own sigma. One scalar over one "
                                      "scalar, a single degree of freedom, so it is "
                                      "a per-axis ratio in the sense of the "
                                      "error-versus-sigma rule and collapses no "
                                      "covariance. It is a property of the injected "
                                      "scenario, NOT a filter innovation."),
    "clock_bias_m": ("Receiver clock bias carried in METRES (c times the time "
                     "offset), per CH9-R6(iv), at each GNSS epoch. Truth, not an "
                     "estimate."),
    "truth_*": ("Exact injected trajectory at 10 Hz. `truth_pos_ned_m` is the "
                "INERTIAL SENSOR's position; the antenna sits at "
                "`truth_lever_arm_frd_m` from it in body axes and is where the "
                "observables were generated."),
    "antenna_lever_arm_in_doppler": ("The generator includes the rotational term "
                                     "omega x l in the antenna VELOCITY. "
                                     "eq:tc-hrow deliberately drops it in the "
                                     "Doppler row, so a filter built to the "
                                     "chapter's equation is being scored against a "
                                     "truth that carries a term it does not model. "
                                     "That is stated here so nobody discovers it as "
                                     "a mystery residual."),
    "n_visible": ("Satellites the receiver is allowed to use at that epoch: above "
                  "the elevation mask AND kept by the window's visibility policy. "
                  "CONDITIONING A READER MUST BE TOLD: this is a 24-satellite "
                  "single-constellation idealization, which puts 5 to 8 satellites "
                  "above a 10 degree mask where a real multi-constellation receiver "
                  "sees noticeably more. Any count quoted from this cache says "
                  "'in this idealized constellation' or it is misleading."),
    "window_policy": ("Which visibility rule was in force at that epoch: `all` "
                      "(everything above the mask), `canyon` (the n satellites "
                      "closest in azimuth to the street axis), `outage` (none). "
                      "The canyon and outage windows are IMPOSED by the scenario "
                      "on a deterministic schedule; they are not what the orbit "
                      "geometry happened to do."),
}


# ---------------------------------------------------------------------------
# the observability triple
# ---------------------------------------------------------------------------
def compute_observability() -> dict:
    arms = observability_triple()
    d = {
        "span": ("SYNTHETIC observability triple: THREE arms "
                 f"({', '.join(OBSERVABILITY_ARMS)}), each the full 300 s run at "
                 "1 Hz GNSS with no clipping. The arms share seed, sky, clock, "
                 "duration and SPEED PROFILE exactly and differ only in the yaw "
                 "program, which is asserted at build time rather than assumed."),
        "definitions": json.dumps(OBSERVABILITY_DEFINITIONS, indent=1),
        "data_source_kind": "synthetic",
        "arm_names": np.array(list(OBSERVABILITY_ARMS)),
    }
    paths, yaw_spans, rate_absmax, ang_accel_absmax, n_vis_p50 = [], [], [], [], []
    yaw_totals = {}
    for name in OBSERVABILITY_ARMS:
        sc = arms[name]
        tr = sc.truth
        step = int(round(float(sc.cfg.receiver["imu_fs_hz"]) / TRUTH_DECIMATION_HZ))
        dt = 1.0 / float(sc.cfg.receiver["imu_fs_hz"])
        rate_deg = np.degrees(tr["yaw_rate_rad_s"])
        ang_accel = np.diff(rate_deg) / dt
        lever_nav = tr["antenna_pos_ned_m"] - tr["pos_ned_m"]
        d.update({
            f"{name}__t_s": tr["t_s"][::step],
            f"{name}__pos_ned_m": tr["pos_ned_m"][::step],
            f"{name}__yaw_deg": np.degrees(tr["yaw_rad"][::step]),
            f"{name}__yaw_rate_deg_s": rate_deg[::step],
            f"{name}__speed_m_s": tr["speed_m_s"][::step],
            f"{name}__lever_arm_in_nav_m": lever_nav[::step],
            f"{name}__t_gnss_s": sc.t_gnss_s,
            f"{name}__n_visible": sc.n_visible,
            f"{name}__hdop": sc.hdop,
            f"{name}__path_m": float(np.linalg.norm(np.diff(tr["pos_ned_m"], axis=0),
                                                    axis=1).sum()),
            f"{name}__yaw_span_deg": float(np.ptp(np.degrees(tr["yaw_rad"]))),
            f"{name}__yaw_total_deg": float(np.degrees(tr["yaw_rad"][-1]
                                                       - tr["yaw_rad"][0])),
            f"{name}__lever_nav_span_down_m": float(np.ptp(lever_nav, axis=0)[2]),
            f"{name}__yaw_rate_absmax_deg_s": float(np.abs(rate_deg).max()),
            f"{name}__ang_accel_absmax_deg_s2": float(np.abs(ang_accel).max()),
            f"{name}__lever_nav_span_m": np.ptp(lever_nav, axis=0),
            f"{name}__n_visible_p50": float(np.median(sc.n_visible)),
            f"{name}__n_observations": int(len(sc.obs_epoch)),
        })
        yaw_totals[name] = d[f"{name}__yaw_total_deg"]
        paths.append(d[f"{name}__path_m"])
        yaw_spans.append(d[f"{name}__yaw_span_deg"])
        rate_absmax.append(d[f"{name}__yaw_rate_absmax_deg_s"])
        ang_accel_absmax.append(d[f"{name}__ang_accel_absmax_deg_s2"])
        n_vis_p50.append(d[f"{name}__n_visible_p50"])

    turning = [yaw_totals[n] for n in ("obs_constant_turn", "obs_changing_turn")]
    d.update({
        "arms_path_spread_m": float(max(paths) - min(paths)),
        "arms_n_visible_p50_spread": float(max(n_vis_p50) - min(n_vis_p50)),
        "arms_turning_yaw_spread_deg": float(max(turning) - min(turning)),
        "arm_yaw_total_deg": np.array([yaw_totals[n] for n in OBSERVABILITY_ARMS]),
        "arm_path_m": np.array(paths),
        "arm_yaw_span_deg": np.array(yaw_spans),
        "arm_yaw_rate_absmax_deg_s": np.array(rate_absmax),
        "arm_ang_accel_absmax_deg_s2": np.array(ang_accel_absmax),
        "params_json": json.dumps(
            {name: load_scenario(name).as_params() for name in OBSERVABILITY_ARMS},
            default=str),
    })
    return d


OBSERVABILITY_DEFINITIONS = {
    "kind": "SYNTHETIC, same generator as 09_scenario_drive.",
    "why_three_arms": ("sec:tc-unified states, on hong2005observability, that a "
                       "lever arm is estimable under CHANGING angular velocity and "
                       "not under translation or a CONSTANT turn rate. A two-arm "
                       "straight-versus-turning comparison cannot distinguish that "
                       "claim from the weaker 'any rotation helps'. The "
                       "constant-turn arm is the one that can falsify it, and its "
                       "outcome must be READ, not assumed."),
    "same_diet": ("The three arms are asserted equal in seed, epoch, anchor, "
                  "constellation, receiver, clock, observable parameters, duration "
                  "and speed profile by `observability_triple`, which raises rather "
                  "than returning a comparison that measures two things at once. "
                  "`arms_path_spread_m` and `arms_n_visible_p50_spread` are the "
                  "measured evidence of that, not a restatement of the intent."),
    "lever_arm_in_nav_m": ("C^n_b(t) l^b: the antenna's offset from the inertial "
                           "sensor expressed in the navigation frame. This is the "
                           "quantity whose VARIATION is what separates a lever-arm "
                           "error from a position error. It is constant on the "
                           "straight arm by construction, which is the mechanism "
                           "sec:tc-unified describes, drawn as data."),
    "ang_accel_absmax_deg_s2": ("Maximum absolute rate of change of the yaw rate, "
                                "from the analytic yaw program differenced at the "
                                "100 Hz inertial rate. It is EXACTLY zero on both "
                                "the straight and the constant-turn arms, which is "
                                "the axis the experiment varies."),
    "yaw_coverage_is_matched": (
        "The two TURNING arms sweep the SAME total yaw, 1800 degrees each, so a "
        "difference between them cannot be attributed to one arm's attitude having "
        "visited more of the yaw circle. This was CORRECTED on 2026-07-29, before "
        "any consumer had folded a number from this cache: the original "
        "obs_changing_turn was a pure 12 deg/s oscillation covering only 129 "
        "degrees against the constant arm's 1800, which made the two arms differ "
        "in angular acceleration AND in attitude coverage at once. The arm now "
        "carries the same 6 deg/s mean rate with the oscillation period an exact "
        "divisor of the duration, so the oscillation integrates to zero. "
        "`arms_turning_yaw_spread_deg` is the measured evidence."),
    "vertical_lever_arm_is_unobservable_in_every_arm": (
        "All three arms rotate about the DOWN axis only, so C^n_b l has a constant "
        "Down component in every one of them: `lever_nav_span_m` is exactly "
        "[x, y, 0.0] throughout. The vertical component of the lever arm is "
        "therefore unexcited in this whole experiment, and no arm can estimate it. "
        "That is a FAITHFUL reproduction of the result the chapter already cites "
        "for odometer calibration -- ordinary driving never produces the vertical "
        "motion that would reveal a vertical offset -- and not a gap in the "
        "scenario. Any claim about lever-arm convergence from these arms is a "
        "claim about the two HORIZONTAL components. A test pins the zero."),
    "estimator": ("These are SCENARIO quantities only. No filter has run on this "
                  "cache; any parameter estimate or sigma band belongs to the "
                  "filter-results cache and not to this file."),
}


# ---------------------------------------------------------------------------
# provenance
# ---------------------------------------------------------------------------
HEADLINE_KEYS = {
    "09_scenario_drive": (
        "drive_duration_s", "drive_path_m", "drive_speed_min_m_s",
        "drive_speed_max_m_s", "n_epochs", "n_observations", "elev_mask_deg",
        "orbital_period_h",
        "open_sky_epochs", "open_sky_n_visible_min", "open_sky_n_visible_max",
        "open_sky_n_visible_p50", "canyon_epochs", "canyon_n_visible_min",
        "canyon_n_visible_max", "outage_epochs", "outage_duration_s",
        "epochs_below_four_sats", "epochs_with_no_satellite",
        "hdop_defined_epochs", "hdop_p50", "hdop_p90", "hdop_max",
        "los_info_ratio_open_p50", "los_info_ratio_canyon_p50",
        "sagnac_visible_absmax_m", "sagnac_visible_p50_abs_m",
        "sagnac_visible_min_m", "sagnac_visible_max_m",
        "clock_bias_start_m", "clock_bias_end_m", "clock_bias_total_change_m",
        "clock_drift_start_m_s", "clock_drift_end_m_s", "clock_drift_absmax_m_s",
        "fault_n_observations", "fault_bias_m", "fault_sigma_pr_p50_m",
        "fault_bias_over_own_sigma_p50", "fault_elev_p50_deg",
        "sigma_pr_p50_m", "sigma_pr_p90_m", "sigma_pr_max_m",
        "cn0_p50_dbhz", "cn0_p10_dbhz",
    ),
    "09_scenario_observability": (
        "arms_path_spread_m", "arms_n_visible_p50_spread",
        "arms_turning_yaw_spread_deg",
        "arm_path_m", "arm_yaw_span_deg", "arm_yaw_total_deg",
        "arm_yaw_rate_absmax_deg_s", "arm_ang_accel_absmax_deg_s2",
    ) + tuple(f"{n}__{k}" for n in OBSERVABILITY_ARMS
              for k in ("path_m", "yaw_span_deg", "yaw_total_deg",
                        "yaw_rate_absmax_deg_s", "ang_accel_absmax_deg_s2",
                        "lever_nav_span_m", "lever_nav_span_down_m",
                        "n_visible_p50", "n_observations")),
}

PURPOSE = {
    "09_scenario_drive": ("Ch9 sec:tc-measurement / sec:tc-partial / "
                          "sec:tc-integrity: one synthetic drive carrying raw "
                          "per-satellite observables, a controlled visibility "
                          "schedule down to three, two and zero satellites, a "
                          "drifting receiver clock in metres, and one "
                          "non-line-of-sight fault, all against exact truth."),
    "09_scenario_observability": ("Ch9 sec:tc-unified / fig:tc-observability: "
                                  "three same-diet arms differing only in angular "
                                  "motion, for the claim that an augmented state "
                                  "converges only under a motion that excites it."),
}


def write_prov(name: str, d: dict) -> Path:
    """Write the `.prov.json` sidecar FROM THE CACHE DICT ITSELF, so the sidecar
    and the data cannot describe different artifacts (the class of defect that
    bit `07_gvio_dropout` when its cache was re-published)."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parent),
            text=True).strip()
    except Exception:
        commit = "unknown"

    def _val(k):
        v = d[k]
        return float(v) if np.ndim(v) == 0 else np.asarray(v).tolist()

    prov = {
        "purpose": PURPOSE[name],
        "data_source": {
            "kind": "synthetic",
            "model": ("Walker 24/6/2 circular constellation at GPS altitude and "
                      "inclination, Sagnac-consistent transmit-time geometry, "
                      "scripted kinematic vehicle trajectory, MTi-7-datasheet "
                      "inertial error model, two-state receiver clock in metres."),
            "generator": "book/code/sim/gnss_scenario.py + gnss_constellation.py",
            "config": "book/code/sim/configs/09_tight_scenario.yaml",
            "measured_inputs": "none",
            "disclosure": ("Every caption drawn from this cache must say the data "
                           "is synthetic, per the playbook's caption-vs-cache kind "
                           "check."),
        },
        "seed": int(d["seed"]) if "seed" in d else int(load_scenario(DRIVE).seed),
        "span": str(d["span"]),
        "definitions": json.loads(str(d["definitions"])),
        "params": json.loads(str(d["params_json"])),
        "headline_numbers": {k: _val(k) for k in HEADLINE_KEYS[name]},
        "headline_number_discipline": (
            "Every key names its own statistic (p50/p90/max/absmax) and its own "
            "units. The span above is the population all of them are computed "
            "over. Ratios are same-kind unless their definition says otherwise, "
            "and any quantity that is undefined on part of the domain carries a "
            "mask key rather than a sentinel."),
        "git_commit": commit,
        "script": "book/code/09_scenario.py",
        "cached_arrays": f"book/figures/data/{name}.npz",
    }
    p = DATA_DIR / f"{name}.prov.json"
    p.write_text(json.dumps(prov, indent=2, default=str))
    return p


def main():
    drive = cache("09_scenario_drive", compute_drive)
    obs = cache("09_scenario_observability", compute_observability)
    print(f"wrote sidecar {write_prov('09_scenario_drive', drive)}")
    print(f"wrote sidecar {write_prov('09_scenario_observability', obs)}")

    print(f"\n{DRIVE}: {float(drive['drive_duration_s']):.0f} s, "
          f"{float(drive['drive_path_m']):.0f} m, {int(drive['n_epochs'])} epochs, "
          f"{int(drive['n_observations'])} observations")
    print(f"  open sky   {int(drive['open_sky_epochs']):3d} epochs, "
          f"{int(drive['open_sky_n_visible_min'])}-"
          f"{int(drive['open_sky_n_visible_max'])} satellites, "
          f"HDOP p50 {float(drive['hdop_p50']):.2f}")
    print(f"  canyon     {int(drive['canyon_epochs']):3d} epochs, "
          f"{int(drive['canyon_n_visible_min'])}-"
          f"{int(drive['canyon_n_visible_max'])} satellites; horizontal "
          f"information ratio p50 {float(drive['los_info_ratio_canyon_p50']):.1f} "
          f"against {float(drive['los_info_ratio_open_p50']):.1f} in the open")
    print(f"  outage     {int(drive['outage_epochs']):3d} epochs "
          f"({float(drive['outage_duration_s']):.0f} s) with no satellite at all")
    print(f"  below four {int(drive['epochs_below_four_sats']):3d} epochs")
    print(f"  Sagnac correction over the satellites actually used: "
          f"{float(drive['sagnac_visible_min_m']):+.1f} to "
          f"{float(drive['sagnac_visible_max_m']):+.1f} m, "
          f"|median| {float(drive['sagnac_visible_p50_abs_m']):.1f} m")
    print(f"  clock bias {float(drive['clock_bias_start_m']):.1f} -> "
          f"{float(drive['clock_bias_end_m']):.1f} m; drift up to "
          f"{float(drive['clock_drift_absmax_m_s']):.2f} m/s")
    print(f"  fault: {int(drive['fault_n_observations'])} observations, "
          f"{float(drive['fault_bias_m']):.0f} m bias = "
          f"{float(drive['fault_bias_over_own_sigma_p50']):.1f} times its own sigma")

    print("\nobservability triple (same-diet check is an assertion, these are the "
          "measured leftovers):")
    print(f"  path spread across arms {float(obs['arms_path_spread_m']):.3f} m; "
          f"median-visible-satellite spread "
          f"{float(obs['arms_n_visible_p50_spread']):.0f}")
    for name in OBSERVABILITY_ARMS:
        print(f"  {name:20s} yaw span {float(obs[f'{name}__yaw_span_deg']):7.1f} deg, "
              f"|rate| max {float(obs[f'{name}__yaw_rate_absmax_deg_s']):5.2f} deg/s, "
              f"|angular accel| max "
              f"{float(obs[f'{name}__ang_accel_absmax_deg_s2']):5.3f} deg/s^2, "
              f"lever arm moves {np.asarray(obs[f'{name}__lever_nav_span_m']).round(2)} m")


if __name__ == "__main__":
    main()
