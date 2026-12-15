"""Config-driven injected ground truth. Chapter scripts should load their
"truth" parameters from a YAML file here (not hardcode magic numbers), so
a reviewer can see exactly what was injected and reproduce it. Every field
is written in DATASHEET units (matches book/chapters/01-imu-eye-view.tex
tables) and converted to internal SI via `units.py` on load.

See `book/code/sim/configs/*.yaml` for the four Ch1 scenario configs
(noise_budget, accel_calibration, gyro_calibration, mag_calibration).
"""
from pathlib import Path
from typing import Union
import numpy as np
import yaml

from . import units
from .imu_model import AxisParams, IMUErrorParams
from .mag_model import MagErrorParams

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


def load_yaml(path: Union[str, Path]) -> dict:
    path = Path(path)
    if not path.is_absolute() and not path.exists():
        candidate = CONFIG_DIR / path
        if candidate.exists():
            path = candidate
    with open(path, "r") as f:
        return yaml.safe_load(f)


def _misalignment_from_mrad(off_diag_mrad) -> np.ndarray:
    """Unit-diagonal misalignment matrix from an off-diagonal mrad matrix
    (small-angle cross-axis coupling; diagonal is always forced to 1)."""
    M = np.eye(3) + np.asarray(off_diag_mrad, dtype=float) * 1e-3
    np.fill_diagonal(M, 1.0)
    return M


def axis_params_from_dict(d: dict, kind: str) -> AxisParams:
    """kind: 'accel' (ug, m/s^2/sqrt(Hz)-from-ug, mg/K, %/K) or
    'gyro' (deg/h, deg/s/sqrt(Hz), deg/s/K, %/K).

    Also accepts the (optional, all-default-zero) temperature-HYSTERESIS
    extension fields (`imu_model.py` module docstring, sec:imu-case-study):
    `bias_tco_nonlin_{mg,dps}_per_K2`, `bias_hysteresis_{mg,dps}`,
    `hysteresis_rate_scale_K_per_s`, `thermal_die_lag_tau_s`. Omit them (as
    every existing Ch1 config does) and behavior is unchanged.
    """
    if kind == "accel":
        return AxisParams(
            bias=units.ug_to_ms2(d.get("bias_ug", [0, 0, 0])),
            scale=np.asarray(d.get("scale_pct", [0, 0, 0])) / 100.0,
            misalignment=_misalignment_from_mrad(d.get("misalignment_mrad", np.zeros((3, 3)))),
            noise_density=units.ug_to_ms2(d.get("noise_density_ug_sqrthz", [0, 0, 0])),
            bias_instability=units.ug_to_ms2(d.get("bias_instability_ug", [0, 0, 0])),
            bias_instability_tau_s=float(d.get("bias_instability_tau_s", 100.0)),
            rate_random_walk=units.ug_to_ms2(d.get("rate_random_walk_ug_sqrth", [0, 0, 0])),
            bias_tco=units.mg_to_ms2(d.get("bias_tco_mg_per_K", [0, 0, 0])),
            scale_tco=np.asarray(d.get("scale_tco_pct_per_K", [0, 0, 0])) / 100.0,
            bias_tco_nonlin=units.mg_to_ms2(d.get("bias_tco_nonlin_mg_per_K2", [0, 0, 0])),
            bias_hysteresis=units.mg_to_ms2(d.get("bias_hysteresis_mg", [0, 0, 0])),
            hysteresis_rate_scale_K_per_s=float(d.get("hysteresis_rate_scale_K_per_s", 0.02)),
            thermal_die_lag_tau_s=float(d.get("thermal_die_lag_tau_s", 0.0)),
        )
    elif kind == "gyro":
        return AxisParams(
            bias=units.dph_to_radps(d.get("bias_dph", [0, 0, 0])),
            scale=np.asarray(d.get("scale_pct", [0, 0, 0])) / 100.0,
            misalignment=_misalignment_from_mrad(d.get("misalignment_mrad", np.zeros((3, 3)))),
            noise_density=units.dps_to_radps(d.get("noise_density_dps_sqrthz", [0, 0, 0])),
            bias_instability=units.dph_to_radps(d.get("bias_instability_dph", [0, 0, 0])),
            bias_instability_tau_s=float(d.get("bias_instability_tau_s", 100.0)),
            rate_random_walk=units.dph_to_radps(d.get("rate_random_walk_dph_sqrth", [0, 0, 0])),
            bias_tco=units.dps_to_radps(d.get("bias_tco_dps_per_K", [0, 0, 0])),
            scale_tco=np.asarray(d.get("scale_tco_pct_per_K", [0, 0, 0])) / 100.0,
            bias_tco_nonlin=units.dps_to_radps(d.get("bias_tco_nonlin_dps_per_K2", [0, 0, 0])),
            bias_hysteresis=units.dps_to_radps(d.get("bias_hysteresis_dps", [0, 0, 0])),
            hysteresis_rate_scale_K_per_s=float(d.get("hysteresis_rate_scale_K_per_s", 0.02)),
            thermal_die_lag_tau_s=float(d.get("thermal_die_lag_tau_s", 0.0)),
        )
    raise ValueError(f"kind must be 'accel' or 'gyro', got {kind!r}")


def imu_params_from_yaml(path: Union[str, Path]) -> IMUErrorParams:
    d = load_yaml(path)
    accel = axis_params_from_dict(d.get("accel", {}), "accel")
    gyro = axis_params_from_dict(d.get("gyro", {}), "gyro")
    g_sens_dps_per_g = np.asarray(d.get("g_sensitivity_dps_per_g", np.zeros((3, 3))), dtype=float)
    g_sensitivity = units.dps_to_radps(g_sens_dps_per_g) / units.G0  # rad/s per (m/s^2)
    return IMUErrorParams(accel=accel, gyro=gyro, g_sensitivity=g_sensitivity,
                           T_ref_C=float(d.get("T_ref_C", 25.0)))


def mag_params_from_yaml(path: Union[str, Path]) -> MagErrorParams:
    d = load_yaml(path)
    m = d.get("mag", d)
    return MagErrorParams(
        hard_iron=np.asarray(m.get("hard_iron_uT", [0, 0, 0]), dtype=float),
        soft_iron=np.asarray(m.get("soft_iron", np.eye(3).tolist()), dtype=float),
        noise_std_uT=np.asarray(m.get("noise_std_uT", [0, 0, 0]), dtype=float),
        F_uT=float(m.get("F_uT", 50.0)),
    )


def stress_event_from_yaml(path: Union[str, Path]):
    """Load the DOCUMENTED-SYNTHETIC mechanical-stress scenario config
    (`configs/stress_event.yaml`, Ch4 sec:sc-stress). Datasheet units in the
    YAML (mg, dps, uT) are converted to SI here.

    Returns `(imu_params, mag_params, kwargs)` ready to splat:
        imu_params, mag_params, kwargs = config.stress_event_from_yaml("stress_event.yaml")
        sample = scenarios.stress_event_log(imu_params, mag_params, **kwargs)

    NOTE the injected step magnitudes are order-of-magnitude synthetic, NOT
    datasheet values -- see the YAML header and the scenario docstring. Every
    figure/number built from this must disclose "synthetic (documented model,
    not measured)".
    """
    d = load_yaml(path)
    imu = d.get("imu", {})
    imu_params = IMUErrorParams(
        accel=axis_params_from_dict(imu.get("accel", {}), "accel"),
        gyro=axis_params_from_dict(imu.get("gyro", {}), "gyro"),
        T_ref_C=float(imu.get("T_ref_C", 25.0)),
    )
    mag_params = mag_params_from_yaml(path)

    field = d.get("field", {})
    imu_step = d.get("imu_step", {})
    mag_step = d.get("mag_step", {})
    ev = d.get("event_time_s", None)
    fuT = field.get("F_uT", None)
    kwargs = dict(
        duration_s=float(d.get("duration_s", 120.0)),
        fs_hz=float(d.get("fs_hz", 100.0)),
        seed=int(d.get("seed", 0)),
        event_time_s=(None if ev is None else float(ev)),
        rate_dps=float(d.get("rate_dps", 18.0)),
        axis=tuple(float(x) for x in d.get("axis", (1.0, 1.0, 1.0))),
        F_uT=(None if fuT is None else float(fuT)),
        inclination_deg=float(field.get("inclination_deg", 68.0)),
        declination_deg=float(field.get("declination_deg", 0.0)),
        accel_bias_step=units.mg_to_ms2(np.asarray(imu_step.get("accel_bias_step_mg", [0, 0, 0]), dtype=float)),
        gyro_bias_step=units.dps_to_radps(np.asarray(imu_step.get("gyro_bias_step_dps", [0, 0, 0]), dtype=float)),
        mag_hard_iron_step=np.asarray(mag_step.get("hard_iron_step_uT", [0, 0, 0]), dtype=float),
        mag_soft_iron_delta=np.asarray(mag_step.get("soft_iron_delta", np.zeros((3, 3)).tolist()), dtype=float),
    )
    return imu_params, mag_params, kwargs
