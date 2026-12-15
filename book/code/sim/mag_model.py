"""Synthetic magnetometer error model — eq:mag-model / eq:mag-cal
(book/chapters/01-imu-eye-view.tex sec:mag-manual-cal):

    m_tilde = A_soft @ m_E + b_hard + d(t) + n_m           (eq:mag-model)
    m_est   = A_soft^{-1} (m_tilde - b_hard),  ||m_est|| = F  (eq:mag-cal)

`magnetometer_rotation` samples many random orientations (a "figure-eight"
style rotation is over-determined by design -- what matters for the
ellipsoid fit is coverage of the sphere, not a specific path) and returns
raw distorted samples + injected truth, for the ellipsoid-fit CODE-REQUEST
(book/code/01_mag_calibration).
"""
from dataclasses import dataclass, field
from typing import Callable, Optional
import numpy as np
import jax

from .schema import MagSample
from .rotations import random_orientations


@dataclass
class MagErrorParams:
    hard_iron: np.ndarray = field(default_factory=lambda: np.zeros(3))       # uT, b_hard
    soft_iron: np.ndarray = field(default_factory=lambda: np.eye(3))         # A_soft (3x3)
    noise_std_uT: np.ndarray = field(default_factory=lambda: np.zeros(3))    # n_m per-axis std
    F_uT: float = 50.0   # true local total field strength -- get this from wmm.field_at(),
                          # never hardcode (Ch1 CODE-REQUEST for 01_mag_calibration).

    def __post_init__(self):
        self.hard_iron = np.asarray(self.hard_iron, dtype=float)
        self.soft_iron = np.asarray(self.soft_iron, dtype=float)
        self.noise_std_uT = np.asarray(self.noise_std_uT, dtype=float)
        assert self.hard_iron.shape == (3,)
        assert self.soft_iron.shape == (3, 3)
        assert self.noise_std_uT.shape == (3,)


def correct_mag(m_tilde: np.ndarray, hard_iron: np.ndarray, soft_iron: np.ndarray) -> np.ndarray:
    """eq:mag-cal: m_est = A_soft^{-1} (m_tilde - b_hard). Vectorized over (N,3)."""
    m_tilde = np.asarray(m_tilde, dtype=float)
    A_inv = np.linalg.inv(np.asarray(soft_iron, dtype=float))
    return (m_tilde - np.asarray(hard_iron, dtype=float)) @ A_inv.T


def apply_mag_model(m_E_body: np.ndarray, params: MagErrorParams, seed: int,
                     interference_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
                     t: Optional[np.ndarray] = None):
    """eq:mag-model applied to a (N,3) true-Earth-field-in-body-axes array."""
    m_E_body = np.asarray(m_E_body, dtype=float)
    n = m_E_body.shape[0]
    key = jax.random.PRNGKey(seed)
    noise = np.asarray(jax.random.normal(key, (n, 3))) * params.noise_std_uT
    d_t = interference_fn(t) if (interference_fn is not None and t is not None) else np.zeros((n, 3))
    m_tilde = m_E_body @ params.soft_iron.T + params.hard_iron + d_t + noise
    return m_tilde, {"noise": noise, "interference": d_t}


def magnetometer_rotation(params: MagErrorParams, n_samples: int, seed: int = 0,
                           fs_hz: float = 50.0,
                           m_world_direction: Optional[np.ndarray] = None,
                           interference_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None
                           ) -> MagSample:
    """Rotate the sensor through `n_samples` random orientations (fixed seed)
    and emit raw distorted magnetometer samples following eq:mag-model.
    Only the field MAGNITUDE `params.F_uT` is physically meaningful (like
    gravity for the accelerometer); the world-frame direction is arbitrary
    since a full-sphere hard/soft-iron fit is rotation-invariant.
    """
    if m_world_direction is None:
        m_world_direction = np.array([1.0, 0.0, 0.0])
    m_world = (m_world_direction / np.linalg.norm(m_world_direction)) * params.F_uT

    R = random_orientations(n_samples, seed)
    m_E_body = R.inv().apply(m_world)
    t = np.arange(n_samples) / fs_hz
    m_tilde, comps = apply_mag_model(m_E_body, params, seed + 1, interference_fn, t)

    truth = {
        "hard_iron": params.hard_iron.copy(), "soft_iron": params.soft_iron.copy(),
        "F_uT": params.F_uT, "m_E_body_true": m_E_body, "m_world": m_world,
    }
    return MagSample(
        t=t, mag=m_tilde, fs_hz=fs_hz, orientation_quat=R.as_quat(),
        truth=truth, meta={"scenario": "magnetometer_rotation", "components": comps},
    )
