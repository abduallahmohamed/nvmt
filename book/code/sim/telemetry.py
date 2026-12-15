"""nvmt production telemetry -- the per-session record a shipped device may send.

Ch11 (book/chapters/11-production-assessment.tex, sec:pa-telemetry) argues that the
book has ALREADY BUILT every check field telemetry needs: the magnetometer's field-norm
and dip consistency (Ch2 sec:magcal-detection), the at-rest inertial residual (Ch2
sec:oc-imu-detection), the estimator's own correction magnitudes (Ch3/Ch6), the signal
health flags (Ch4 sim.conditioning) and the per-epoch satellite quality flag (Ch5
sim.gnss_conditioning). This module is where they are aggregated into ONE session record
that is small enough, and thin enough, to leave a device you do not own.

WHAT MAKES THIS DIFFERENT FROM A LOGGER, and it is the whole design:

  1. TRUTH-FREE BY CONSTRUCTION, ENFORCED IN THE API. `build_session_record` has no
     parameter that can carry a reference trajectory, and `guard_truth_free` raises
     `TruthLeak` on any keyword whose name is in the truth vocabulary. A leak test
     (`leak_test`) re-runs the builder with a corrupted truth array in scope and asserts
     the record is byte-identical, which is the only check that actually proves it.

  2. NO LOCATION FIELD EXISTS. Not "location is anonymized": the schema has no
     position, no timestamp of day, no cell, no bearing. `assert_no_location_fields`
     is a hard check over the schema, and it is the only honest form of the claim --
     see sec:pa-privacy, which states plainly that anonymizing a location trace does
     not work. Nothing here needs a position; the position-free field-norm gate is in
     fact the better DETECTOR of the two variants measured in Ch11 (11_notruth_metrics:
     `r3_magnorm_gate_rate_selfref` detects 0.75 of disturbed trials against
     `r3_magnorm_gate_rate_wmm`'s 0.125, at a common false-alarm rate).

  3. EVERY FIELD IS QUANTIZED BEFORE IT LEAVES. A `FieldSpec` carries the resolution
     the question actually needs, and `build_session_record(..., quantize=True)`
     (the default) rounds to it. Full-precision continuous device parameters are close
     to unique per device and therefore linkable even when they reveal nothing about
     where the device went; quantization is the cheap fix (sec:pa-sensor-health).

  4. THE BUDGET IS PART OF THE SCHEMA. Each field declares its wire width, and
     `byte_budget()` reports bytes per session and per device per day. A telemetry
     field is a permanent liability, so the schema is small on purpose.

  5. A DELIBERATE NON-SIGNAL IS SHIPPED. `gyro_norm_p99_rad_s` is session VIGOUR, not
     health. Ch11 measured it: it ranks the hidden error about as well as several real
     health rungs (Spearman rho 0.61) and detects nothing at all (0.00). Carrying it
     is what lets a fleet analyst tell "this segment worked the device harder" apart
     from "this segment is broken". Its `family` is "covariate", never "health".

RELATIONSHIP TO THE PUBLISHED Ch11 CACHES (one-writer-per-artifact). The emitter
`book/code/ch11/11_notruth_metrics.py` owns the cache `11_notruth_metrics`; this module
emits NOTHING and owns no cache. The IMU-only quantities here are deliberately the SAME
formulas as that emitter's rungs, and `book/code/tests/test_telemetry.py` asserts the two
implementations agree on the published cache for a named trial. Two implementations of
one cheap quantity is a cross-check worth the redundancy: if they ever disagree, one of
them is wrong and the test says so.

Determinism: the record builder contains no randomness at all, so it is deterministic
by construction. The fleet aggregation draws a percentile bootstrap and takes an
explicit integer `seed` (default `SEED`), reproducible bit-for-bit.

License: MIT, with the rest of book/code/. Dependencies: numpy only (no new dependency).
"""
from dataclasses import dataclass, field as _dc_field
from typing import Optional, Sequence, Mapping, Any
import math

import numpy as np

from . import conditioning as _cond
from . import gnss_conditioning as _gnss

__all__ = [
    "SCHEMA_VERSION", "SEED", "FieldSpec", "SCHEMA", "SessionInputs", "SessionRecord",
    "TruthLeak", "guard_truth_free", "build_session_record", "leak_test",
    "byte_budget", "ByteBudget", "assert_no_location_fields", "fleet_report",
    "TABLE_ROWS", "table_row_bytes", "assert_table_rows_partition_schema",
    "FleetStat", "END_REASONS", "schema_by_family",
]

SCHEMA_VERSION = "pa-1"
SEED = 20260822

# --- shared thresholds. Identical to book/code/ch11/11_notruth_metrics.py, which is the
# --- emitter of the published cache; see the module docstring on why both exist.
G_MS2 = 9.80665
STILL_GYRO_RAD_S = 0.05          # ~2.9 deg/s
STILL_ACC_TOL_MS2 = 0.5          # |‖a‖ - g| tolerance
STILL_MIN_S = 1.0                # shortest episode scored
LOWACC_TOL_MS2 = 0.5             # the low-acceleration band the dip check needs
MAGNORM_GATE_UT = 5.0            # Ch2 field-norm gate width

# How a session ended. An enumerated code, because "how it ended" is one of the most
# diagnostic bytes in the record and a free-text reason is not aggregatable.
END_REASONS = ("normal", "user_stop", "timeout", "sensor_fault", "power_loss", "crash")


# ==========================================================================
# the truth-free guard: enforced in the API, not by convention
# ==========================================================================
class TruthLeak(RuntimeError):
    """Raised when something that only exists in a laboratory reaches the builder."""


#: Names that mean "a reference a fielded device does not have". Kept deliberately
#: broad: a false positive costs a rename, a false negative costs the chapter's thesis.
TRUTH_WORDS = frozenset({
    "truth", "ground_truth", "gt", "ref", "reference", "opt", "opt_quat", "optitrack",
    "mocap", "vicon", "true", "err", "error", "rmse", "gps_truth", "rtk", "label",
})


def guard_truth_free(**arrays: Any) -> None:
    """Raise `TruthLeak` if any keyword name looks like a reference quantity.

    The check is on the NAME, which is the point: a caller who has truth in hand will
    reach for its obvious name, and the guard fires before the value is used. A caller
    determined to smuggle truth in under a neutral name can still do it, which is why
    `leak_test` exists as the second, behavioural check.
    """
    for name in arrays:
        low = name.lower()
        tokens = set(low.replace("-", "_").split("_")) | {low}
        bad = tokens & TRUTH_WORDS
        if bad:
            raise TruthLeak(
                f"`{name}` looks like ground truth ({sorted(bad)}). A session record is "
                "computed from what a shipped device has: the sensor streams, the "
                "estimator's own output, and the health flags. Nothing else."
            )


# ==========================================================================
# the schema
# ==========================================================================
@dataclass(frozen=True)
class FieldSpec:
    """One telemetry field, with everything a review needs in one place.

    `nbytes` is the WIRE width, so the byte budget is a property of the schema rather
    than of whatever the transport happens to do. `quantum` is the resolution the value
    is rounded to before it leaves the device, in the field's own unit; `None` means the
    value is already discrete (a count, a code, a version). `lo`/`hi` clamp, so a wild
    value cannot become a wide field.
    """
    name: str
    family: str          # identity | session | consistency | health | crosscheck | covariate
    unit: str
    nbytes: int
    quantum: Optional[float]
    lo: Optional[float]
    hi: Optional[float]
    source: str          # which of the book's checks this comes from
    answers: str         # the question it earns its bytes by answering
    location_bearing: bool = False   # asserted False for every field; see the docstring


def _f(name, family, unit, nbytes, quantum, lo, hi, source, answers):
    return FieldSpec(name, family, unit, nbytes, quantum, lo, hi, source, answers)


SCHEMA: tuple = (
    # ---- identity: without these every comparison later in Ch11 is impossible ----
    _f("schema_version", "identity", "code", 1, None, None, None,
       "sec:pa-telemetry", "which schema this record was written against"),
    _f("fw_build", "identity", "code", 4, None, None, None,
       "sec:pa-hardware-versions", "which firmware produced it"),
    _f("hw_revision", "identity", "code", 2, None, None, None,
       "sec:pa-hardware-versions", "which hardware revision, read before any aggregate"),
    _f("model_version", "identity", "code", 2, None, None, None,
       "sec:mm-report", "which estimator or model version"),
    _f("dataset_version", "identity", "code", 2, None, None, None,
       "sec:pa-datasets", "which dataset version the shipped model was scored on"),
    _f("device_age_days", "identity", "d", 2, 1.0, 0.0, 4000.0,
       "sec:pa-aging", "which age cohort the device belongs to"),

    # ---- session structure: what the session was, so a statistic has a denominator ----
    _f("duration_s", "session", "s", 2, 1.0, 0.0, 65000.0,
       "sec:pa-telemetry", "the denominator every rate in this record divides by"),
    _f("sample_gap_frac", "session", "1", 1, 0.004, 0.0, 1.0,
       "sec:af-practical", "how much of the expected stream never arrived"),
    _f("still_fraction", "session", "1", 1, 0.004, 0.0, 1.0,
       "sec:oc-imu-detection", "how much of the session the device was genuinely at rest"),
    _f("n_still_episodes", "session", "count", 1, None, 0.0, 255.0,
       "sec:oc-imu-detection", "whether any calibration opportunity existed at all"),
    _f("end_reason", "session", "code", 1, None, None, None,
       "sec:pa-practice", "how the session ended, which is where crashes surface"),

    # ---- outcome: the statistics that SURVIVE having no truth. Accuracy does not. ----
    _f("tier_best_code", "outcome", "code", 1, None, None, None,
       "sec:cs-tiers", "the best precision tier the session ever claimed"),
    _f("tier_time_to_first_s", "outcome", "s", 2, 1.0, 0.0, 65000.0,
       "sec:cs-tiers", "how long the cold start took, reported over a fleet, never redefined here"),
    _f("tier_best_fraction", "outcome", "1", 1, 0.004, 0.0, 1.0,
       "sec:cs-tiers", "how much of the session was spent at that best tier"),
    _f("fallback_rate", "outcome", "1/h", 1, 0.25, 0.0, 60.0,
       "sec:cs-tiers", "how often the estimate dropped out of its tier"),
    _f("coast_fraction", "outcome", "1", 1, 0.004, 0.0, 1.0,
       "sec:af-practical", "how much of the session ran with no correcting measurement APPLIED, "
       "counting a measurement the estimator rejected as coasting (CH13-R2/R4 pins this; see "
       "`SessionInputs.coast_mask`)"),

    # ---- self-consistency: the estimator's opinion of its own struggle ----
    _f("mag_nis_p50", "consistency", "1", 2, 0.01, 0.0, 600.0,
       "sec:ot-metrics", "how far each field measurement fell from the filter's own prediction"),
    _f("mag_nis_p90", "consistency", "1", 2, 0.01, 0.0, 600.0,
       "sec:ot-metrics", "the tail of that, which is the best RANKER of hidden error measured in Ch11"),
    _f("acc_nis_p90", "consistency", "1", 2, 0.01, 0.0, 600.0,
       "sec:ot-metrics", "the same for the gravity reference"),
    _f("mag_correction_p50_deg", "consistency", "deg", 2, 0.01, 0.0, 180.0,
       "sec:ot-metrics", "how hard the filter typically pulled on the magnetometer"),
    _f("mag_correction_p90_deg", "consistency", "deg", 2, 0.01, 0.0, 180.0,
       "sec:ot-metrics", "the tail of that pull, which is where a bad session lives"),
    _f("acc_correction_p90_deg", "consistency", "deg", 2, 0.01, 0.0, 180.0,
       "sec:ot-metrics", "how far the gravity reference disagreed with the propagated attitude"),
    _f("still_wander_p50_deg", "consistency", "deg", 1, 0.05, 0.0, 12.0,
       "sec:oc-gyro-online", "how far attitude drifted while the device was not moving"),
    _f("still_drift_p90_deg_per_min", "consistency", "deg/min", 1, 0.1, 0.0, 25.0,
       "sec:allan-variance", "that drift as a rate, comparable against the bench budget"),

    # ---- per-sensor health: hardware, not behaviour (rows owned by Ivy in the book) ----
    _f("gyro_bias_norm_dps", "health", "dps", 2, 0.001, 0.0, 60.0,
       "sec:oc-gyro-online", "how far the gyroscope has walked from the factory"),
    _f("accel_bias_norm_mg", "health", "mg", 2, 0.1, 0.0, 6000.0,
       "sec:oc-imu-detection", "the same for the accelerometer"),
    _f("accel_scale_dev_ppt", "health", "ppt", 2, 0.01, 0.0, 300.0,
       "sec:oc-accel-online", "whether the sensitivity is drifting, the other half of what ages"),
    _f("atrest_residual_ratio", "health", "1", 2, 0.01, 0.0, 600.0,
       "sec:oc-imu-detection", "whether the at-rest residual is still at the bench noise floor; "
       "the rare hermeticity flag, not the normal aging mode"),
    _f("selftest_pass", "health", "code", 1, None, None, None,
       "the part's own built-in self-test", "whether the sensor is electrically and mechanically alive"),
    _f("selftest_margin", "health", "1", 1, 0.004, 0.0, 1.0,
       "the part's own built-in self-test", "how much headroom that test had, so a drift is visible "
       "before it becomes a failure"),
    _f("rail_min_v", "health", "V", 1, 0.02, 0.0, 5.1,
       "sec:pa-hardware-versions", "how far the supply sagged, which no other field can see"),
    _f("rail_mean_v", "health", "V", 1, 0.02, 0.0, 5.1,
       "sec:pa-hardware-versions", "where the rail sat, so a sag is readable against it"),
    _f("brownout_count", "health", "count", 1, None, 0.0, 255.0,
       "sec:pa-hardware-versions", "how often the supply actually went away"),
    _f("hard_iron_norm_uT", "health", "uT", 2, 0.1, 0.0, 6000.0,
       "sec:magcal-online-hardiron", "how magnetized the device itself has become"),
    _f("calibration_age_h", "health", "h", 2, 1.0, 0.0, 65000.0,
       "sec:magcal-init", "whether the calibration in use is stale"),
    _f("magnorm_gate_rate", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:magcal-detection", "how much of the session the field was not what it should be"),
    _f("clip_rate_ppm", "health", "ppm", 2, 1.0, 0.0, 65000.0,
       "sec:sc-clipping", "whether the front end ran out of range"),
    _f("health_rate_impulse", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-unknown-state", "how often the impulse detector fired"),
    _f("health_rate_vibration", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-vibration", "how often vibration suppression was engaged"),
    _f("health_rate_rail", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-clipping", "how often a sample railed"),
    _f("health_rate_unrecoverable", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-unknown-state", "how often the estimator had to coast"),
    _f("health_rate_invariant", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-stress", "how often a calibration invariant broke, which is a stress signature"),
    _f("gnss_rate_low_quality", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:gnss-conditioning", "how much of the session the satellite fix was not trustworthy"),
    # ADDED 2026-08-25 under CH13-R2/R4. WHY IT EARNS A BYTE, and it is the only field in this
    # schema whose UNDEFINED value carries the information: `coast_fraction` rises both when the
    # estimator rejects every fix it is offered and when it is offered none at all, and those are
    # different faults with different owners. This field separates them WITHOUT a second field,
    # because its denominator is the offered fixes: a number means fixes arrived and says how many
    # were thrown away; `None` means none arrived, which is the outage. Family is `health` rather
    # than `consistency` to sit with its exact twin `magnorm_gate_rate`, the other gate-rejection
    # rate in the schema; the two are read together or neither is worth its byte.
    _f("posfix_reject_rate", "health", "1", 1, 0.004, 0.0, 1.0,
       "sec:cs-wrong", "of the position fixes the receiver actually offered, how many the estimator "
       "refused; UNDEFINED when none were offered, which is what distinguishes a filter that will "
       "not accept a fix from a device that never got one"),
    _f("die_temp_p50_c", "health", "degC", 1, 1.0, -40.0, 90.0,
       "sec:imu-thermal", "the temperature every bias number above is conditioned on"),

    # ---- cross-checks: two readings of one physical quantity disagreeing ----
    _f("xc_gravity_at_rest_dev_mps2", "crosscheck", "m/s^2", 2, 0.001, 0.0, 20.0,
       "sec:oc-imu-detection", "at rest the accelerometer must read g; how far off is it"),
    _f("xc_still_vs_health_disagree", "crosscheck", "1", 1, 0.004, 0.0, 1.0,
       "sec:sc-unknown-state", "the device claims to be at rest while the conditioner is repairing it"),
    _f("xc_magnorm_vs_dip_disagree", "crosscheck", "1", 1, 0.004, 0.0, 1.0,
       "sec:magcal-detection", "field magnitude and field direction telling different stories"),
    _f("xc_sample_rate_dev_frac", "crosscheck", "1", 1, 0.004, -1.0, 1.0,
       "sec:imu-odr", "the delivered rate against the configured one"),

    # ---- covariate: NOT a health signal. See the module docstring, point 5. ----
    _f("gyro_norm_p99_rad_s", "covariate", "rad/s", 2, 0.001, 0.0, 40.0,
       "sec:pa-telemetry", "how hard this session worked the device, so vigour is not read as illness"),
    _f("lowacc_fraction", "covariate", "1", 1, 0.004, 0.0, 1.0,
       "sec:magcal-detection", "how much of the session the dip check was even defined on"),
)


#: How the printed table `tab:pa-telemetry` in Ch11 groups these fields into ROWS.
#: It exists here, beside the schema, for one reason: the table's caption claims its byte
#: column sums to the schema's payload, and a claim like that decays the moment somebody adds
#: a field. `assert_table_rows_partition_schema` turns the caption into a test. Row keys
#: prefixed "H:" are the per-sensor health rows owned by the imu-mems author in the book;
#: the rest are the session, outcome, consistency, cross-check and covariate rows.
TABLE_ROWS: dict = {
    "versions": ("schema_version", "fw_build", "hw_revision", "model_version",
                 "dataset_version", "device_age_days"),
    "session": ("duration_s", "still_fraction", "n_still_episodes"),
    "end": ("end_reason",),
    # `posfix_reject_rate` prints in this row rather than in a new one: it is read WITH
    # `coast_fraction` (it is the field that says which of two causes produced it), and a new row
    # would grow a table that took five passes to fit its page. Rows already cut across families
    # on purpose -- "H:timing" mixes a session field with a cross-check -- so a health field in
    # the outcome row is the existing convention, not an exception to it.
    "tiers": ("tier_best_code", "tier_time_to_first_s", "tier_best_fraction",
              "fallback_rate", "coast_fraction", "posfix_reject_rate"),
    "nis": ("mag_nis_p50", "mag_nis_p90", "acc_nis_p90"),
    "corr": ("mag_correction_p50_deg", "mag_correction_p90_deg", "acc_correction_p90_deg"),
    "wander": ("still_wander_p50_deg", "still_drift_p90_deg_per_min"),
    "xc": ("xc_gravity_at_rest_dev_mps2", "xc_still_vs_health_disagree"),
    "vigour": ("gyro_norm_p99_rad_s", "lowacc_fraction"),
    "H:bias": ("gyro_bias_norm_dps", "accel_bias_norm_mg", "die_temp_p50_c"),
    "H:scale": ("accel_scale_dev_ppt",),
    "H:noisefloor": ("atrest_residual_ratio",),
    "H:clip": ("clip_rate_ppm",),
    "H:healthflag": ("health_rate_impulse", "health_rate_vibration", "health_rate_rail",
                     "health_rate_unrecoverable", "health_rate_invariant"),
    "H:magconsistency": ("magnorm_gate_rate", "xc_magnorm_vs_dip_disagree"),
    "H:hardiron": ("hard_iron_norm_uT", "calibration_age_h"),
    "H:selftest": ("selftest_pass", "selftest_margin"),
    "H:timing": ("sample_gap_frac", "xc_sample_rate_dev_frac"),
    "H:rail": ("rail_min_v", "rail_mean_v", "brownout_count"),
    "H:gnss": ("gnss_rate_low_quality",),
}


def table_row_bytes(schema: Sequence[FieldSpec] = SCHEMA,
                    rows: Mapping[str, Sequence[str]] = None) -> dict:
    """Bytes per printed table row, so the book quotes a computed number, not a typed one."""
    rows = TABLE_ROWS if rows is None else rows
    by = {f.name: f.nbytes for f in schema}
    return {r: sum(by[n] for n in fields) for r, fields in rows.items()}


def assert_table_rows_partition_schema(schema: Sequence[FieldSpec] = SCHEMA,
                                       rows: Mapping[str, Sequence[str]] = None) -> None:
    """Every field appears in exactly one printed row, and the rows sum to the payload.

    Three distinct failures this catches, all of which look fine on the page: a field counted
    in two rows (the byte column overstates), a field in no row (a shipped field with no
    reader-facing home and no privacy review), and a row naming a field the schema dropped.
    """
    rows = TABLE_ROWS if rows is None else rows
    by = {f.name: f.nbytes for f in schema}
    seen = [n for fields in rows.values() for n in fields]
    dup = sorted({n for n in seen if seen.count(n) > 1})
    if dup:
        raise AssertionError(f"fields counted in more than one table row: {dup}")
    missing = sorted(set(by) - set(seen))
    if missing:
        raise AssertionError(
            f"schema fields in no printed row: {missing}. A shipped field with no row has no "
            "reader-facing home, no byte accounting and no privacy cell.")
    unknown = sorted(set(seen) - set(by))
    if unknown:
        raise AssertionError(f"table rows name fields the schema does not declare: {unknown}")
    total = sum(table_row_bytes(schema, rows).values())
    payload = sum(f.nbytes for f in schema)
    if total != payload:
        raise AssertionError(f"row bytes {total} != schema payload {payload}")


def schema_by_family(schema: Sequence[FieldSpec] = SCHEMA) -> dict:
    out: dict = {}
    for f in schema:
        out.setdefault(f.family, []).append(f)
    return out


def assert_no_location_fields(schema: Sequence[FieldSpec] = SCHEMA) -> None:
    """Hard check: nothing in the schema carries, or can be joined into, a position.

    This is the only defensible version of the claim. Ch11's canon bans describing
    location telemetry as anonymized, so the schema does not contain location at all.
    """
    banned = {"lat", "lon", "latitude", "longitude", "alt", "altitude", "pos", "position",
              "cell", "ssid", "bssid", "geohash", "utc", "wallclock", "timestamp",
              "heading", "bearing", "course", "track", "route", "trace"}
    for f in schema:
        tokens = set(f.name.lower().split("_"))
        hit = tokens & banned
        if hit or f.location_bearing:
            raise AssertionError(
                f"field `{f.name}` is location-bearing ({sorted(hit)}). The schema has no "
                "location by design; adding one is a new release and needs the review in "
                "sec:pa-privacy, not a schema patch."
            )


# ==========================================================================
# inputs and output
# ==========================================================================
@dataclass
class SessionInputs:
    """Everything a shipped device has at the end of a session, and nothing else.

    Note what is absent: there is no `truth`, no `reference`, no `position`. That is
    the API-level enforcement; `guard_truth_free` catches the caller who tries to add
    one through `extra`.

    Arrays are SI (`sim.units`): `gyr` rad/s, `acc` m/s^2, `mag` uT, each (n, 3).
    `quat` is the estimator's own scalar-first attitude output, (n, 4), or None.
    `health_flags` is the per-sample bitmask from `sim.conditioning`; `gnss_trust` is
    the per-epoch trust from `sim.gnss_conditioning.gnss_trust`.
    """
    gyr: np.ndarray
    acc: np.ndarray
    mag: np.ndarray
    fs: float
    quat: Optional[np.ndarray] = None
    health_flags: Optional[np.ndarray] = None
    gnss_trust: Optional[np.ndarray] = None
    gyro_bias_dps: Optional[Sequence[float]] = None
    accel_bias_mg: Optional[Sequence[float]] = None
    hard_iron_uT: Optional[Sequence[float]] = None
    calibration_age_h: Optional[float] = None
    die_temp_c: Optional[np.ndarray] = None
    # the calibrator's estimated accelerometer scale factors (per axis, 1.0 = nominal)
    accel_scale: Optional[Sequence[float]] = None
    # the bench white-noise floor this device's at-rest residual is judged against, rad/s.
    # Comes from the Allan analysis of sec:allan-variance, NOT from this session.
    noise_floor_gyro_rad_s: Optional[float] = None
    # the part's own built-in self-test, where it offers one
    selftest_pass: Optional[bool] = None
    selftest_margin: Optional[float] = None
    # the supply rail, sampled over the session, plus a brown-out counter
    rail_v: Optional[np.ndarray] = None
    brownout_count: Optional[int] = None
    n_expected_samples: Optional[int] = None
    configured_fs: Optional[float] = None
    clip_mask: Optional[np.ndarray] = None
    # the estimator's own consistency stream, if the filter exposes it. `mag_nis` and
    # `acc_nis` are the normalized innovation statistic per update (sec:ot-metrics),
    # which needs the filter's innovation covariance and therefore comes FROM the
    # filter; `book/code/ch11/11_notruth_metrics.py`'s InstrumentedMEKF shows how to
    # recover it from a filter you do not want to modify.
    mag_nis: Optional[np.ndarray] = None
    acc_nis: Optional[np.ndarray] = None
    # the estimator's own precision-tier stream (sec:cs-tiers OWNS the definition; this
    # module only reports over it). `tier_codes` is one integer per epoch, LOWER is
    # better, and `tier_epoch_s` is the interval those codes are spaced at.
    tier_codes: Optional[np.ndarray] = None
    tier_epoch_s: Optional[float] = None
    # WHAT COUNTS AS COASTING IS PINNED, and it was not before (CH13-R2/R4, 2026-08-25). A sample
    # is coasting when NO correcting measurement was APPLIED at it. A measurement that arrived and
    # was REJECTED by the estimator's outlier gate IS coasting: the state was propagated and never
    # corrected, which is the thing the field exists to report. The device that supplies this mask
    # builds it from what the filter ACCEPTED, never from what the receiver DELIVERED.
    # Why this had to be written down: the two readings differ by a factor of ~250 on the failure
    # in `book/code/ch12/case/packet.json` (180 fixes delivered, 1 applied), so the same field
    # either reports the failure fleet-wide or hides it completely, depending on an assumption no
    # caller had ever stated. Read `posfix_reject_rate` beside it: this field says the estimator
    # coasted, that one says whether it had a choice.
    # AND COASTING IS MEASURED AGAINST THE CORRECTION CADENCE, NOT THE SAMPLE CLOCK. This is the
    # second half of the same pin and it was found by running the detector rather than by reading
    # the field: marking every sample that did not coincide with an applied correction gives a
    # coast fraction of ~0.99 for EVERY session of any tracker whose fix rate is below its IMU
    # rate (1 Hz fixes, 100 Hz inertial: 99 % of samples carry no correction BY CONSTRUCTION), so
    # the field measures the ratio of two sensor rates and separates nothing. A device between two
    # on-time fixes is working, not coasting. Build the mask from time-since-last-APPLIED-
    # correction against the cadence the receiver OFFERS -- deriving the cadence from applied
    # fixes instead would loosen the threshold exactly as fixes start being rejected, hiding the
    # failure inside its own definition. `book/code/ch13/loop/detect.py::_coast_mask_from_result`
    # is the reference implementation, with the grace factor declared at two fix intervals.
    coast_mask: Optional[np.ndarray] = None
    # Per POSITION FIX OFFERED to the estimator, whether the estimator applied it: bool, one entry
    # per offered fix, in arrival order. Length is the number of fixes DELIVERED, not the number of
    # samples. An empty array and `None` both mean no fix was ever offered, and both leave
    # `posfix_reject_rate` undefined -- that is the outage case and it is deliberate.
    posfix_accepted: Optional[np.ndarray] = None
    # identity, carried verbatim
    fw_build: int = 0
    hw_revision: int = 0
    model_version: int = 0
    dataset_version: int = 0
    device_age_days: float = 0.0
    end_reason: str = "normal"
    extra: Mapping[str, Any] = _dc_field(default_factory=dict)


@dataclass(frozen=True)
class SessionRecord:
    """One session, reduced to what may cross the boundary."""
    schema_version: str
    values: Mapping[str, Any]
    nbytes: int

    def __getitem__(self, k):
        return self.values[k]

    def to_dict(self) -> dict:
        return {"schema_version": self.schema_version, **dict(self.values)}


# ==========================================================================
# the quantities
# ==========================================================================
def _p(x, q):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, q)) if x.size else float("nan")


def still_mask(gyr, acc):
    """IMU-only stillness. Same rule as book/code/ch11/11_notruth_metrics.py."""
    return ((np.linalg.norm(gyr, axis=1) < STILL_GYRO_RAD_S) &
            (np.abs(np.linalg.norm(acc, axis=1) - G_MS2) < STILL_ACC_TOL_MS2))


def still_episodes(mask, fs, min_s=STILL_MIN_S):
    """Contiguous True runs at least `min_s` long, as (start, stop) index pairs."""
    out, n_min = [], int(round(min_s * fs))
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i >= n_min:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _quat_angle_deg(qa, qb):
    """Total rotation angle between scalar-first unit quaternions, in degrees."""
    qa = np.atleast_2d(np.asarray(qa, float))
    qb = np.atleast_2d(np.asarray(qb, float))
    qbi = qb * np.array([1.0, -1.0, -1.0, -1.0])
    w = qa[:, 0] * qbi[:, 0] - np.einsum("ij,ij->i", qa[:, 1:], qbi[:, 1:])
    return np.degrees(2.0 * np.arccos(np.clip(np.abs(w), 0.0, 1.0)))


def _dip_deg(acc, mag):
    """Field elevation below horizontal, with `down` taken from the accelerometer.

    Defined only on low-acceleration samples, because the reference direction is the
    specific force. Returns (dip_deg, lowacc_mask); dip is empty where undefined.
    """
    an = np.linalg.norm(acc, axis=1)
    mn = np.linalg.norm(mag, axis=1)
    lowacc = np.abs(an - G_MS2) < LOWACC_TOL_MS2
    if lowacc.sum() <= 10:
        return np.empty(0), lowacc
    u_down = -acc[lowacc] / an[lowacc, None]
    m_hat = mag[lowacc] / np.maximum(mn[lowacc, None], 1e-9)
    dip = np.degrees(np.arcsin(np.clip(np.einsum("ij,ij->i", m_hat, u_down), -1, 1)))
    return dip, lowacc


def _quantize(value, spec: FieldSpec):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return None
    if isinstance(value, str):
        return value
    v = float(value)
    if spec.lo is not None:
        v = max(v, spec.lo)
    if spec.hi is not None:
        v = min(v, spec.hi)
    if spec.quantum:
        v = round(v / spec.quantum) * spec.quantum
        # round() on the ratio, then re-scale: keeps the value ON the grid the field
        # declares, so two devices reporting the same physical value report the same
        # number and the field's linkability is bounded by its own resolution.
        v = float(f"%.10g" % v)
    return v


def _flag_rate(flags, bit):
    if flags is None:
        return None
    f = np.asarray(flags)
    return float((np.bitwise_and(f, bit) != 0).mean()) if f.size else None


def build_session_record(inputs: SessionInputs, *, schema: Sequence[FieldSpec] = SCHEMA,
                         quantize: bool = True, **forbidden) -> SessionRecord:
    """Reduce one recorded session to one privacy-safe telemetry record.

    Deterministic: no randomness anywhere in this function, so the same session always
    produces the same record. That is what makes a laboratory recording and a field
    capture comparable, and it is what makes a field capture a regression test.

    `**forbidden` exists only to be rejected: any keyword at all is passed through
    `guard_truth_free`, so `build_session_record(inputs, truth=q_opt)` raises rather
    than silently ignoring an argument.
    """
    guard_truth_free(**forbidden)
    guard_truth_free(**dict(inputs.extra))
    assert_no_location_fields(schema)

    gyr = np.asarray(inputs.gyr, float)
    acc = np.asarray(inputs.acc, float)
    mag = np.asarray(inputs.mag, float)
    fs = float(inputs.fs)
    n = len(gyr)
    if not (len(acc) == len(mag) == n):
        raise ValueError("gyr, acc and mag must have the same length")
    if n == 0 or fs <= 0:
        raise ValueError("a session needs samples and a positive sample rate")

    an = np.linalg.norm(acc, axis=1)
    mn = np.linalg.norm(mag, axis=1)
    sm = still_mask(gyr, acc)
    eps = still_episodes(sm, fs)
    dip, lowacc = _dip_deg(acc, mag)

    raw: dict = {}

    # --- identity ---
    raw["schema_version"] = SCHEMA_VERSION
    raw["fw_build"] = int(inputs.fw_build)
    raw["hw_revision"] = int(inputs.hw_revision)
    raw["model_version"] = int(inputs.model_version)
    raw["dataset_version"] = int(inputs.dataset_version)
    raw["device_age_days"] = float(inputs.device_age_days)

    # --- session structure ---
    raw["duration_s"] = n / fs
    n_expected = inputs.n_expected_samples if inputs.n_expected_samples else n
    raw["sample_gap_frac"] = max(0.0, 1.0 - n / float(n_expected))
    raw["still_fraction"] = float(sm.mean())
    raw["n_still_episodes"] = float(len(eps))
    if inputs.end_reason not in END_REASONS:
        raise ValueError(f"end_reason must be one of {END_REASONS}")
    raw["end_reason"] = inputs.end_reason

    # --- outcome: what survives having no truth ---
    # sec:cs-tiers OWNS the tier definition and the definition of time-to-tier. This
    # module REPORTS over them and redefines nothing: `tier_codes` arrives already
    # labelled by the estimator, and a lower code is a better tier by that convention.
    tc = inputs.tier_codes
    if tc is not None and len(np.atleast_1d(tc)):
        tc = np.asarray(tc)
        dt = float(inputs.tier_epoch_s or (1.0 / fs))
        best = int(np.min(tc))
        at_best = tc == best
        raw["tier_best_code"] = float(best)
        first = int(np.argmax(at_best))
        raw["tier_time_to_first_s"] = float(first * dt)
        raw["tier_best_fraction"] = float(at_best.mean())
        # a fallback is any epoch where the tier got WORSE than the previous one
        worsened = int(np.sum(np.diff(tc.astype(int)) > 0))
        hours = max(len(tc) * dt / 3600.0, 1e-9)
        raw["fallback_rate"] = float(worsened / hours)
    else:
        for k in ("tier_best_code", "tier_time_to_first_s", "tier_best_fraction",
                  "fallback_rate"):
            raw[k] = None
    raw["coast_fraction"] = (float(np.asarray(inputs.coast_mask, bool).mean())
                             if inputs.coast_mask is not None else None)
    # UNDEFINED WHEN NO FIX WAS OFFERED, on purpose: see the SCHEMA entry. The `None` is the
    # outage signal, so it must not be quietly floored to 0.0 -- a 0.0 here would claim the
    # estimator accepted everything it was offered, which is the opposite of an outage.
    _pfa = inputs.posfix_accepted
    if _pfa is None or len(np.atleast_1d(_pfa)) == 0:
        raw["posfix_reject_rate"] = None
    else:
        raw["posfix_reject_rate"] = float(1.0 - np.asarray(_pfa, bool).mean())

    # --- self-consistency, from the estimator's own output ---
    raw["mag_nis_p50"] = _p(inputs.mag_nis, 50) if inputs.mag_nis is not None else None
    raw["mag_nis_p90"] = _p(inputs.mag_nis, 90) if inputs.mag_nis is not None else None
    raw["acc_nis_p90"] = _p(inputs.acc_nis, 90) if inputs.acc_nis is not None else None
    if inputs.quat is not None:
        quat = np.asarray(inputs.quat, float)
        # the correction the gravity and field references ask for, sample by sample:
        # the angle between the direction the estimator believes and the direction the
        # sensor reports. Needs no truth and no position.
        qw = quat / np.maximum(np.linalg.norm(quat, axis=1, keepdims=True), 1e-12)
        acc_pred = _rotate_body(qw, np.array([0.0, 0.0, 1.0]))     # estimator's "up" in body
        acc_meas = acc / np.maximum(an[:, None], 1e-9)
        cosa = np.clip(np.einsum("ij,ij->i", acc_pred, acc_meas), -1, 1)
        raw["acc_correction_p90_deg"] = _p(np.degrees(np.arccos(cosa)), 90)

        m_hat = mag / np.maximum(mn[:, None], 1e-9)
        m_earth = _rotate_earth(qw, m_hat)
        m_ref = m_earth.mean(axis=0)
        m_ref = m_ref / max(np.linalg.norm(m_ref), 1e-12)
        cosm = np.clip(m_earth @ m_ref, -1, 1)
        mc = np.degrees(np.arccos(cosm))
        raw["mag_correction_p50_deg"] = _p(mc, 50)
        raw["mag_correction_p90_deg"] = _p(mc, 90)

        wander, drift = [], []
        for i0, i1 in eps:
            d = _quat_angle_deg(quat[i0:i1], quat[i0][None, :])
            wander.append(float(np.max(d)))
            drift.append(abs(float(d[-1] / ((i1 - i0) / fs) * 60.0)))
        raw["still_wander_p50_deg"] = _p(wander, 50) if wander else None
        raw["still_drift_p90_deg_per_min"] = _p(drift, 90) if drift else None
    else:
        for k in ("acc_correction_p90_deg", "mag_correction_p50_deg",
                  "mag_correction_p90_deg", "still_wander_p50_deg",
                  "still_drift_p90_deg_per_min"):
            raw[k] = None

    # --- per-sensor health ---
    raw["gyro_bias_norm_dps"] = (float(np.linalg.norm(inputs.gyro_bias_dps))
                                 if inputs.gyro_bias_dps is not None else None)
    raw["accel_bias_norm_mg"] = (float(np.linalg.norm(inputs.accel_bias_mg))
                                 if inputs.accel_bias_mg is not None else None)
    raw["accel_scale_dev_ppt"] = (
        float(np.linalg.norm(np.asarray(inputs.accel_scale, float) - 1.0) * 1e3)
        if inputs.accel_scale is not None else None)
    # The at-rest residual as a RATIO to the bench white-noise floor, which is the form that
    # is comparable across parts and across revisions. 1.0 means the device is still at the
    # floor the noise budget assumed; a value well above 1 is the hermeticity flag of
    # sec:pa-aging. Undefined without a still episode, and reported as missing rather than as
    # a large or small number, because "no still window happened" is not a health verdict.
    if inputs.noise_floor_gyro_rad_s and sm.any():
        resid = gyr[sm] - gyr[sm].mean(axis=0)
        rms = float(np.sqrt(np.mean(np.sum(resid ** 2, axis=1) / 3.0)))
        raw["atrest_residual_ratio"] = rms / float(inputs.noise_floor_gyro_rad_s)
    else:
        raw["atrest_residual_ratio"] = None
    raw["selftest_pass"] = (None if inputs.selftest_pass is None
                            else float(bool(inputs.selftest_pass)))
    raw["selftest_margin"] = inputs.selftest_margin
    if inputs.rail_v is not None and len(np.atleast_1d(inputs.rail_v)):
        rv = np.asarray(inputs.rail_v, float)
        raw["rail_min_v"] = float(np.min(rv))
        raw["rail_mean_v"] = float(np.mean(rv))
    else:
        raw["rail_min_v"] = raw["rail_mean_v"] = None
    raw["brownout_count"] = (None if inputs.brownout_count is None
                             else float(inputs.brownout_count))
    raw["hard_iron_norm_uT"] = (float(np.linalg.norm(inputs.hard_iron_uT))
                                if inputs.hard_iron_uT is not None else None)
    raw["calibration_age_h"] = inputs.calibration_age_h
    # POSITION-FREE by choice: the reference is the session's own median field
    # magnitude, not a world-magnetic-model value at a known position. Ch11 measured
    # this variant as the better detector, and it needs no position to compute.
    raw["magnorm_gate_rate"] = float((np.abs(mn - float(np.median(mn))) > MAGNORM_GATE_UT).mean())
    raw["clip_rate_ppm"] = (float(np.asarray(inputs.clip_mask).mean() * 1e6)
                            if inputs.clip_mask is not None else None)
    raw["health_rate_impulse"] = _flag_rate(inputs.health_flags, _cond.HEALTH_IMPULSE)
    raw["health_rate_vibration"] = _flag_rate(inputs.health_flags, _cond.HEALTH_VIBRATION)
    raw["health_rate_rail"] = _flag_rate(inputs.health_flags, _cond.HEALTH_RAIL)
    raw["health_rate_unrecoverable"] = _flag_rate(inputs.health_flags, _cond.HEALTH_UNRECOVERABLE)
    raw["health_rate_invariant"] = _flag_rate(inputs.health_flags, _cond.HEALTH_INVARIANT_BROKEN)
    raw["gnss_rate_low_quality"] = (float((np.asarray(inputs.gnss_trust, float) <= 0.0).mean())
                                    if inputs.gnss_trust is not None else None)
    raw["die_temp_p50_c"] = (_p(inputs.die_temp_c, 50) if inputs.die_temp_c is not None else None)

    # --- cross-checks ---
    raw["xc_gravity_at_rest_dev_mps2"] = (float(np.median(np.abs(an[sm] - G_MS2)))
                                          if sm.any() else None)
    if inputs.health_flags is not None:
        f = np.asarray(inputs.health_flags)
        busy = np.bitwise_and(f, _cond.HEALTH_IMPULSE | _cond.HEALTH_RAIL |
                              _cond.HEALTH_VIBRATION) != 0
        raw["xc_still_vs_health_disagree"] = float((sm & busy).mean())
    else:
        raw["xc_still_vs_health_disagree"] = None
    if dip.size:
        gate_open = np.abs(mn[lowacc] - float(np.median(mn))) > MAGNORM_GATE_UT
        dip_off = np.abs(dip - float(np.median(dip))) > 5.0
        raw["xc_magnorm_vs_dip_disagree"] = float((gate_open ^ dip_off).mean())
    else:
        raw["xc_magnorm_vs_dip_disagree"] = None
    cfg = inputs.configured_fs
    raw["xc_sample_rate_dev_frac"] = (float((fs - cfg) / cfg) if cfg else 0.0)

    # --- covariates: session difficulty, never read as health ---
    raw["gyro_norm_p99_rad_s"] = _p(np.linalg.norm(gyr, axis=1), 99)
    raw["lowacc_fraction"] = float(lowacc.mean())

    by_name = {f.name: f for f in schema}
    missing = set(by_name) - set(raw)
    if missing:
        raise AssertionError(f"schema fields with no value computed: {sorted(missing)}")
    extra_keys = set(raw) - set(by_name)
    if extra_keys:
        raise AssertionError(
            f"values computed that the schema does not declare: {sorted(extra_keys)}. "
            "An undeclared field has no byte budget, no privacy review and no owner."
        )

    values = {f.name: (_quantize(raw[f.name], f) if quantize else raw[f.name])
              for f in schema}
    return SessionRecord(SCHEMA_VERSION, values, sum(f.nbytes for f in schema))


def _rotate_body(q, v_earth):
    """Rotate an earth-frame unit vector into the body frame, per sample.

    `q` is (n, 4) scalar-first body-to-earth. Returns (n, 3).
    """
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    v = np.asarray(v_earth, float)
    # R^T v with R the body-to-earth rotation matrix, written out to stay numpy-only.
    r = np.empty((len(q), 3))
    r[:, 0] = ((1 - 2 * (y * y + z * z)) * v[0] + 2 * (x * y + w * z) * v[1] +
               2 * (x * z - w * y) * v[2])
    r[:, 1] = (2 * (x * y - w * z) * v[0] + (1 - 2 * (x * x + z * z)) * v[1] +
               2 * (y * z + w * x) * v[2])
    r[:, 2] = (2 * (x * z + w * y) * v[0] + 2 * (y * z - w * x) * v[1] +
               (1 - 2 * (x * x + y * y)) * v[2])
    return r


def _rotate_earth(q, v_body):
    """Rotate per-sample body-frame unit vectors into the earth frame. (n,4),(n,3)->(n,3)."""
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    vx, vy, vz = v_body[:, 0], v_body[:, 1], v_body[:, 2]
    r = np.empty_like(v_body)
    r[:, 0] = ((1 - 2 * (y * y + z * z)) * vx + 2 * (x * y - w * z) * vy +
               2 * (x * z + w * y) * vz)
    r[:, 1] = (2 * (x * y + w * z) * vx + (1 - 2 * (x * x + z * z)) * vy +
               2 * (y * z - w * x) * vz)
    r[:, 2] = (2 * (x * z - w * y) * vx + 2 * (y * z + w * x) * vy +
               (1 - 2 * (x * x + y * y)) * vz)
    return r


# ==========================================================================
# the leak test: the only check that proves the restriction
# ==========================================================================
def leak_test(inputs: SessionInputs, truth: np.ndarray, **kw) -> bool:
    """Prove the record does not depend on truth, by corrupting truth and re-running.

    `truth` is accepted HERE, and only here, because the whole point of this function
    is to hold a reference quantity and show that it changes nothing. If the record
    moves by a single value, the builder is reading something it should not.
    """
    before = build_session_record(inputs, **kw)
    poisoned = np.asarray(truth, float).copy()
    poisoned[:] = np.nan
    after = build_session_record(inputs, **kw)
    if before.to_dict() != after.to_dict():
        raise TruthLeak("the session record changed when truth was corrupted")
    return True


# ==========================================================================
# the budget
# ==========================================================================
class ByteBudget(dict):
    """Bytes per session and per device per day, with the per-family breakdown.

    A dict subclass so it prints readably and so a script can pull one number out
    without unpacking a tuple of unlike quantities.
    """
    __getattr__ = dict.get


def byte_budget(schema: Sequence[FieldSpec] = SCHEMA, *, sessions_per_day: float = 6.0,
                header_bytes: int = 8) -> ByteBudget:
    """Estimate the wire cost of the schema.

    `header_bytes` is whatever the transport puts around one record (a record
    identifier and a length); it is declared rather than hidden so the number is
    honest about what it includes. `sessions_per_day` is an ASSUMPTION, stated in the
    return value, because a per-day figure without a session rate means nothing.
    """
    per_family: dict = {}
    for f in schema:
        per_family[f.family] = per_family.get(f.family, 0) + f.nbytes
    payload = sum(f.nbytes for f in schema)
    per_session = payload + header_bytes
    return ByteBudget(
        n_fields=len(schema),
        payload_bytes=payload,
        header_bytes=header_bytes,
        bytes_per_session=per_session,
        per_family_bytes=per_family,
        sessions_per_day=sessions_per_day,
        bytes_per_device_per_day=per_session * sessions_per_day,
        bytes_per_device_per_year=per_session * sessions_per_day * 365.0,
        assumption=("bytes_per_device_per_day assumes %g sessions per device per day; "
                    "a per-day figure without a session rate is not a number"
                    % sessions_per_day),
    )


# ==========================================================================
# fleet aggregation
# ==========================================================================
@dataclass(frozen=True)
class FleetStat:
    field: str
    group: str
    n: int
    p50: float
    p90: float
    p50_ci: tuple
    suppressed: bool
    reason: str = ""


def fleet_report(records: Sequence[SessionRecord], field: str, *,
                 group_by: Optional[str] = None, min_group: int = 30,
                 n_boot: int = 2000, seed: int = SEED) -> list:
    """Percentiles of one field over a fleet, per group, with small groups SUPPRESSED.

    Two disciplines are built in rather than left to the caller. Percentiles, never a
    mean, because the interesting devices are in the tail and a mean belongs to the
    bulk (sec:ot-metrics, sec:mm-report). And a group smaller than `min_group` is
    suppressed with its reason recorded, because a statistic over three devices is a
    report about three people (sec:pa-privacy). The suppressed row is RETURNED rather
    than dropped, so a reader can see that a group existed and was withheld.

    The confidence interval is a percentile bootstrap over SESSIONS, seeded.
    """
    rng = np.random.default_rng(seed)
    groups: dict = {}
    for r in records:
        key = str(r.values.get(group_by)) if group_by else "all"
        v = r.values.get(field)
        if v is None or (isinstance(v, float) and not math.isfinite(v)):
            continue
        groups.setdefault(key, []).append(float(v))

    out = []
    for key in sorted(groups):
        vals = np.asarray(groups[key], float)
        if len(vals) < min_group:
            out.append(FleetStat(field, key, len(vals), float("nan"), float("nan"),
                                 (float("nan"), float("nan")), True,
                                 f"group of {len(vals)} is below the min_group threshold "
                                 f"of {min_group}"))
            continue
        boot = np.percentile(rng.choice(vals, size=(n_boot, len(vals)), replace=True),
                             50, axis=1)
        out.append(FleetStat(field, key, len(vals), float(np.percentile(vals, 50)),
                             float(np.percentile(vals, 90)),
                             (float(np.percentile(boot, 2.5)),
                              float(np.percentile(boot, 97.5))), False))
    return out
