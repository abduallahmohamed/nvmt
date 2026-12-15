"""The forecast contract and the classical roll-out rungs (`sec:mp-contract`,
`sec:mp-classical`).

ONE object crosses every boundary in this chapter: a `Forecast`. It is a horizon
ladder, a displacement mean at each rung, and a covariance at each rung. Every
predictor in the chapter -- a Chapter 7 kinematic model rolled forward, the
learned head of `prediction.head`, a hold -- produces exactly that object, and
every consumer (the scorer, the filter wiring) eats exactly that object. A
predictor that reports a trajectory and no covariance cannot be fused, which is
the chapter's own argument made structural.

THE ROLL-OUT IS NEW WORK ON OLD EQUATIONS. Not one motion model is reimplemented
here. `sim.motion` owns the Chapter 7 catalogue behind a single interface
(`predict` / `jacobian` / `Q`) and this module only asks those objects a question
Chapter 7 never asked: what does the state look like `h` seconds from now, and
how wrong is that answer. Anything that looks like a model equation in this file
is a bug.

THREE COVARIANCES, AND THEY ARE NOT THE SAME NUMBER
---------------------------------------------------
Rolling a posterior forward produces three different second moments, and using
the wrong one is the failure this module is organised to prevent.

* `pos_cov_m2[k]`  -- the ABSOLUTE position covariance at horizon `h_k`. It
  contains the anchor's own position uncertainty, because the platform's future
  position is unknown partly for the boring reason that its present position is.
* `disp_cov_m2[k]` -- the DISPLACEMENT covariance of `p(t0 + h_k) - p(t0)`. The
  anchor position cancels out of that difference exactly, so this number is
  smaller and it is the one a RELATIVE measurement wants. Feeding an absolute
  covariance into a relative wiring double-counts the anchor and feeding a
  relative covariance into an absolute wiring loses it.
* `disp_anchor_cross_m2[k]` -- the cross-covariance between the anchor position
  error and the forecast displacement error. It is NOT zero for any model whose
  position and velocity errors are correlated, which is every model a filter
  produces. It is published rather than dropped because the whole hazard of
  `sec:mp-prior` lives in this block: a forecast conditioned on the filter's own
  posterior is correlated with that posterior, and a filter told otherwise
  manufactures confidence. Publishing it does not discharge the hazard; it makes
  the hazard arithmetic instead of rhetoric. See `prediction.integration`.

For a linear-Gaussian model the algebra is exact. Writing `S` for the selector
that picks the position block out of the state, `Phi` for the accumulated
transition from the anchor to the horizon and `Qacc` for the process noise
accumulated over the same interval:

    pos_cov(h)           = S (Phi P0 Phi^T + Qacc) S^T
    disp_cov(h)          = A P0 A^T + S Qacc S^T,      A = S (Phi - I)
    disp_anchor_cross(h) = S P0 A^T

and for a nonlinear model (coordinated turn, bicycle, unicycle, quadrotor) the
same expressions hold to first order in the accumulated Jacobian, which is what
an extended filter means by a covariance anyway.

The closed forms the tests pin: a constant-velocity model started from a certain
state has position variance `q h^3 / 3` per axis, and started from a state whose
velocity has variance `s^2` it has displacement variance `s^2 h^2 + q h^3 / 3`.
Those two are `eq:mm-cv`'s process noise read as a growth law, and they are the
sentence `sec:mp-contract` prints about how uncertainty grows with horizon.
"""
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence, Union

import numpy as np

from sim import metrics as MET
from sim import motion as M

# The chapter's horizon ladder, RATIFIED in Sable's protocol section 1.2
# (`agent-system/briefs/2026-09-17-motion-prediction-protocol.md`). A module
# constant rather than a per-script literal, so that two scripts cannot report
# "the two-second error" over two different ladders. Each rung is justified
# there and the justification is worth carrying: 0.5 s is below one pedestrian
# gait cycle and is where a forecast is nearly free; 1.0 s is the WIRING UNIT,
# the only rung the Chapter 8 measurement path can actually eat, so it is the
# only one the integrated tracker consumes; 2.0 s is where a pedestrian's turn
# rate starts to destroy a kinematic roll-out; 5.0 s is the ceiling, included
# expressly so the chapter can show an arm failing.
HORIZON_LADDER_S = (0.5, 1.0, 2.0, 5.0)

# The rung the filter consumes, named rather than indexed. `sec:mm-integration`'s
# measurement path is built around a one-second increment, so a forecast enters
# the filter at one second or not at all.
WIRING_HORIZON_S = 1.0

# The stride floor for any inference statistic, protocol section 2.4: forecasts
# closer together than the longest horizon share future, so a p-value computed
# over them is counting the same seconds more than once.
NONOVERLAP_STRIDE_S = max(HORIZON_LADDER_S)

# Integration step for the roll-out grid. Exact for the linear-Gaussian family
# at any step (their F and Q compose exactly), so this only binds on the
# nonlinear models, where it is the usual accuracy/cost dial.
DEFAULT_STEP_S = 0.1

_SYM_TOL = 1e-9


def _selector(dim: int, n_state: int) -> np.ndarray:
    """The matrix that picks the position block out of a state vector. Every
    `sim.motion` model puts position first, which `MotionModel.position`
    documents and the tests check."""
    S = np.zeros((dim, n_state))
    S[:, :dim] = np.eye(dim)
    return S


def _symmetrise(A: np.ndarray) -> np.ndarray:
    return 0.5 * (A + A.T)


@dataclass(frozen=True)
class Forecast:
    """What a predictor owes, per `sec:mp-contract`: a horizon ladder, a mean
    displacement at each rung, and a covariance at each rung.

    Displacements are measured FROM THE ANCHOR, so a `Forecast` is frame-local
    and can be rotated or re-anchored without recomputing it. `position_mean`
    adds the anchor position back when an absolute answer is wanted.

    `state_source` is not decoration. It records the INFORMATION DIET the
    predictor was fed at the anchor -- a constant-velocity roll-out handed the
    truth's velocity is a different predictor from one handed a filter's
    estimate, by more than most model choices are worth (the same rule
    `sim.metrics.WindowScores` enforces for the retrodictive battery). A
    `Forecast` without its diet is not a result.
    """
    t_anchor_s: float
    horizons_s: np.ndarray            # (H,) strictly increasing, all > 0
    disp_mean_m: np.ndarray           # (H, dim) displacement from the anchor
    disp_cov_m2: np.ndarray           # (H, dim, dim) relative covariance
    dim: int
    source: str                       # what produced it, e.g. "constant velocity"
    state_source: str                 # the information diet at the anchor
    pos_cov_m2: Optional[np.ndarray] = None            # (H, dim, dim) absolute
    disp_anchor_cross_m2: Optional[np.ndarray] = None  # (H, dim, dim) hazard block
    anchor_pos_m: Optional[np.ndarray] = None          # (dim,) when known

    def __post_init__(self):
        h = np.asarray(self.horizons_s, float)
        if h.ndim != 1 or h.size == 0:
            raise ValueError("horizons_s must be a non-empty 1-D ladder")
        if np.any(h <= 0):
            raise ValueError("a horizon is strictly in the future; h > 0")
        if np.any(np.diff(h) <= 0):
            raise ValueError("horizons_s must be strictly increasing")
        if self.disp_mean_m.shape != (h.size, self.dim):
            raise ValueError(f"disp_mean_m must be {(h.size, self.dim)}, "
                             f"got {self.disp_mean_m.shape}")
        if self.disp_cov_m2.shape != (h.size, self.dim, self.dim):
            raise ValueError(f"disp_cov_m2 must be {(h.size, self.dim, self.dim)}, "
                             f"got {self.disp_cov_m2.shape}")
        for k, C in enumerate(self.disp_cov_m2):
            if np.max(np.abs(C - C.T)) > _SYM_TOL * max(1.0, np.max(np.abs(C))):
                raise ValueError(f"disp_cov_m2[{k}] is not symmetric")

    def __len__(self) -> int:
        return int(np.asarray(self.horizons_s).size)

    def position_mean(self, anchor_pos_m=None) -> np.ndarray:
        """(H, dim) absolute position forecast. Uses the stored anchor unless one
        is supplied, and refuses to invent one."""
        p0 = self.anchor_pos_m if anchor_pos_m is None else anchor_pos_m
        if p0 is None:
            raise ValueError("no anchor position: pass one or build the Forecast "
                             "with anchor_pos_m")
        return np.asarray(p0, float)[: self.dim] + self.disp_mean_m

    def sigma_m(self, relative: bool = True) -> np.ndarray:
        """(H,) a SCALAR uncertainty radius per rung, defined as
        `sqrt(trace(C) / dim)` -- the per-axis 1-sigma of an isotropic covariance
        with the same total variance.

        It is a plotting and table convenience with an explicit definition, never
        the thing a filter consumes: collapsing a 2x2 to one number throws away
        the along/cross-track anisotropy that is the entire shape of a motion
        forecast. Consumers take `disp_cov_m2`.
        """
        C = self.disp_cov_m2 if relative else self.require_pos_cov()
        return np.sqrt(np.trace(C, axis1=1, axis2=2) / self.dim)

    def require_pos_cov(self) -> np.ndarray:
        if self.pos_cov_m2 is None:
            raise ValueError("this Forecast carries no absolute position "
                             "covariance (it was built without an anchor P0)")
        return self.pos_cov_m2

    def at(self, horizon_s: float, tol: float = 1e-9) -> int:
        """Index of a rung, by exact horizon. No nearest-neighbour fallback: a
        caller asking for a rung the ladder does not have has a bug, and silently
        answering the wrong horizon is how two tables end up disagreeing."""
        h = np.asarray(self.horizons_s, float)
        hit = np.flatnonzero(np.abs(h - float(horizon_s)) <= tol)
        if hit.size != 1:
            raise KeyError(f"horizon {horizon_s} s is not on this ladder "
                           f"({h.tolist()})")
        return int(hit[0])

    def rotated(self, psi_rad: float) -> "Forecast":
        """The same forecast expressed in a frame rotated by `psi_rad` (2-D).

        Needed because the learned head predicts in the window-anchored frame of
        `sec:mm-learned` and the filter lives in the navigation frame. Rotating a
        Gaussian rotates its covariance by `R C R^T`; rotating only the mean is a
        silent and very common defect.
        """
        if self.dim != 2:
            raise ValueError("rotated() is 2-D; the anchored frame is horizontal")
        c, s = np.cos(psi_rad), np.sin(psi_rad)
        R = np.array([[c, -s], [s, c]])

        def rot(C):
            return None if C is None else np.einsum("ij,kjl,ml->kim", R, C, R)

        return Forecast(
            t_anchor_s=self.t_anchor_s, horizons_s=self.horizons_s,
            disp_mean_m=self.disp_mean_m @ R.T, disp_cov_m2=rot(self.disp_cov_m2),
            dim=2, source=self.source, state_source=self.state_source,
            pos_cov_m2=rot(self.pos_cov_m2),
            disp_anchor_cross_m2=rot(self.disp_anchor_cross_m2),
            anchor_pos_m=self.anchor_pos_m)

    def inflated(self, factor: float) -> "Forecast":
        """Every covariance scaled by `factor` (a VARIANCE scale, not a sigma
        scale -- the two differ by a square and the confusion is worth a test).

        This is the crude form of the horizon-dependent recalibration
        `sec:mp-prior` argues one scalar cannot discharge. It exists so that the
        chapter can MEASURE that a single factor is not enough, which is a
        different thing from asserting it.
        """
        if factor <= 0:
            raise ValueError("a variance scale is positive")
        return Forecast(
            t_anchor_s=self.t_anchor_s, horizons_s=self.horizons_s,
            disp_mean_m=self.disp_mean_m, disp_cov_m2=self.disp_cov_m2 * factor,
            dim=self.dim, source=self.source,
            state_source=self.state_source + f" [variance x{factor:g}]",
            pos_cov_m2=(None if self.pos_cov_m2 is None
                        else self.pos_cov_m2 * factor),
            disp_anchor_cross_m2=(None if self.disp_anchor_cross_m2 is None
                                  else self.disp_anchor_cross_m2 * factor),
            anchor_pos_m=self.anchor_pos_m)

    def as_dict(self) -> dict:
        """Cache-ready arrays plus the metadata that makes them readable. Keys
        are literal so a reader can find them in the emitter by grep."""
        out = {
            "t_anchor_s": float(self.t_anchor_s),
            "horizons_s": np.asarray(self.horizons_s, float),
            "disp_mean_m": self.disp_mean_m,
            "disp_cov_m2": self.disp_cov_m2,
            "sigma_m": self.sigma_m(),
            "dim": int(self.dim),
            "source": self.source,
            "state_source": self.state_source,
        }
        if self.pos_cov_m2 is not None:
            out["pos_cov_m2"] = self.pos_cov_m2
        if self.disp_anchor_cross_m2 is not None:
            out["disp_anchor_cross_m2"] = self.disp_anchor_cross_m2
        return out


# ---------------------------------------------------------------------------
# the roll-out
# ---------------------------------------------------------------------------

def _grid(horizons: np.ndarray, step_s: float) -> list:
    """Sub-step boundaries that land EXACTLY on every horizon. Returns a list of
    (dt, is_horizon, horizon_index) in time order."""
    steps = []
    t_prev = 0.0
    for k, h in enumerate(horizons):
        gap = h - t_prev
        n = max(1, int(np.ceil(gap / step_s - 1e-12)))
        dt = gap / n
        for j in range(n):
            steps.append((dt, j == n - 1, k))
        t_prev = h
    return steps


def roll_out_forecast(model: M.MotionModel, x0, P0=None, *,
                      horizons_s: Sequence[float] = HORIZON_LADDER_S,
                      step_s: float = DEFAULT_STEP_S,
                      u: Union[None, np.ndarray, Callable] = None,
                      state_source: str = "unstated",
                      source: Optional[str] = None,
                      dim: Optional[int] = None) -> Forecast:
    """Roll a Chapter 7 motion model forward over a horizon ladder and report the
    mean and the three covariances of `Forecast`.

    `model` is any `sim.motion.MotionModel` -- nothing here knows which one.
    `x0` is the state at the anchor and `P0` its covariance (omit `P0` for a
    mean-only forecast, in which case the covariances are the process-noise
    accumulation alone and `pos_cov_m2` is that same accumulation).
    `u` is a control input for the input-driven models: an array held constant
    over the roll-out, or a callable of elapsed time returning one. Chapter 7's
    `sec:mm-control` owns where that input comes from; this function only holds
    it. A forecast that assumes the input stays at its present value is making a
    prediction about the driver, and the chapter says so out loud.

    The anchor's own process noise over the first sub-step is included, because
    the horizon starts at the anchor and the platform is already accumulating
    uncertainty at t = 0+.
    """
    h = np.asarray(horizons_s, float)
    if h.ndim != 1 or h.size == 0:
        raise ValueError("horizons_s must be a non-empty 1-D ladder")
    if np.any(h <= 0) or np.any(np.diff(h) <= 0):
        raise ValueError("horizons_s must be strictly increasing and positive")
    if step_s <= 0:
        raise ValueError("step_s must be positive")

    x = np.asarray(x0, float).copy()
    n_state = x.size
    d = int(dim if dim is not None else model.dim)
    S = _selector(d, n_state)
    P0m = (np.zeros((n_state, n_state)) if P0 is None
           else _symmetrise(np.asarray(P0, float)))
    if P0m.shape != (n_state, n_state):
        raise ValueError(f"P0 must be {(n_state, n_state)}, got {P0m.shape}")

    Phi = np.eye(n_state)
    Qacc = np.zeros((n_state, n_state))
    p0 = S @ x
    disp_mean = np.zeros((h.size, d))
    disp_cov = np.zeros((h.size, d, d))
    pos_cov = np.zeros((h.size, d, d))
    cross = np.zeros((h.size, d, d))

    t_rel = 0.0
    for dt, is_horizon, k in _grid(h, step_s):
        uk = u(t_rel) if callable(u) else u
        F = np.asarray(model.jacobian(x, dt, uk), float)
        Qk = np.asarray(model.Q(dt, x), float)
        x = np.asarray(model.predict(x, dt, uk), float)
        # Phi and Qacc advance together: Qacc(t+dt) = F Qacc F^T + Q(dt).
        Phi = F @ Phi
        Qacc = _symmetrise(F @ Qacc @ F.T + Qk)
        t_rel += dt
        if is_horizon:
            A = S @ (Phi - np.eye(n_state))
            disp_mean[k] = S @ x - p0
            disp_cov[k] = _symmetrise(A @ P0m @ A.T + S @ Qacc @ S.T)
            pos_cov[k] = _symmetrise((S @ Phi) @ P0m @ (S @ Phi).T + S @ Qacc @ S.T)
            cross[k] = (S @ P0m) @ A.T

    return Forecast(
        t_anchor_s=0.0, horizons_s=h, disp_mean_m=disp_mean, disp_cov_m2=disp_cov,
        dim=d, source=source or model.name, state_source=state_source,
        pos_cov_m2=pos_cov, disp_anchor_cross_m2=cross, anchor_pos_m=p0.copy())


# ---------------------------------------------------------------------------
# the rungs, and the anchor they are fed from
# ---------------------------------------------------------------------------

def _cv_state(v, a, dim):
    return np.concatenate([np.zeros(dim), np.asarray(v, float)[:dim]])


def _ca_state(v, a, dim):
    return np.concatenate([np.zeros(dim), np.asarray(v, float)[:dim],
                           np.asarray(a, float)[:dim]])


def _ct_state(v, a, dim):
    """[x, y, vx, vy, omega]. The turn rate is estimated from the anchor state's
    own centripetal component, `omega = (v x a)_z / |v|^2`, which is what a
    deployed system has: a filter holding velocity and acceleration can form it
    without any extra sensor. At low speed it is not identifiable and is set to
    zero, which degenerates the model to constant velocity -- stated rather than
    hidden, because a coordinated-turn model quietly reporting a CV answer under
    a different name is the collapse defect this book has already met once."""
    v = np.asarray(v, float)[:2]
    a = np.asarray(a, float)[:2]
    speed2 = float(v @ v)
    omega = 0.0 if speed2 < 0.25 else float(v[0] * a[1] - v[1] * a[0]) / speed2
    return np.array([0.0, 0.0, v[0], v[1], omega])


# A coordinated-turn model's fifth state is a turn rate, and no [p, v, a] anchor
# covariance says anything about it. Ten degrees per second, one sigma, is a
# stated default rather than a derived one: it is roughly the spread of turn
# rates in ordinary walking and driving, and it is here so the model's extra
# state is not seeded with a silent zero variance, which would tell the roll-out
# the turn rate is known exactly.
CT_OMEGA_VAR_DEFAULT = (10.0 * np.pi / 180.0) ** 2

# Below this speed the along-track term is dropped: `v / |v|` is not a direction
# of travel when the platform is barely moving, it is the direction of the last
# bit of noise.
CT_SPEED_EPS = 0.05


class AlongTrackCoordinatedTurn(M.CoordinatedTurnModel):
    """The coordinated-turn model with the process noise MP-R12 ruled correct.

    Chapter 7's `CoordinatedTurnModel` applies `q_accel` ISOTROPICALLY while its
    own prose says along-track. MAESTRO RULING MP-R12 (Kalman's verdict,
    2026-09-17) settles the physics: the term is rank one along the direction of
    travel, `q_s * u u^T` with `u = v / |v|`, with the matching `t^3/3` position
    block and `t^2/2` cross term. Cross-track uncertainty belongs to the turn
    rate, which is that model's whole thesis; adding it again here counts it
    twice.

    WHY IT IS A SUBCLASS HERE RATHER THAN A FIX THERE. Two measured consequences,
    both reported for Kalman's re-gate and neither guessable from the ruling:

      1. The rank-one form makes `Q` SINGULAR in the velocity block. The
         isotropic term was quietly regularising the IMM bank, and swapping it in
         breaks `tests/test_imm.py`'s adversarial fixture: after one 50 km
         outlier the innovation covariance acquires a large negative eigenvalue
         (measured -9869 against +35219) and the Cholesky fails.
      2. `q_accel` feeds `07_switching.py` and `07_classical_zoo.py`, so changing
         its meaning in place moves committed Chapter 7 magnitudes, which is a
         versioned re-publish rather than a code fix.

    Rolling a model FORWARD over a horizon is the one place the rank-one form is
    unambiguously safe: `prediction.core.roll_out_forecast` never inverts the
    covariance it builds, so a singular direction costs nothing there, while in a
    filter it removes the floor that kept an update numerically sane.

    `Q` depends on the STATE as well as the interval. A caller with no state, or
    a state with no finite velocity above the floor, gets the turn-rate term
    only. That is the honest answer rather than a silent isotropic fallback,
    which is how the original defect got in; it also keeps one absurd measurement
    from poisoning the covariance permanently.
    """
    name: str = "coordinated turn (along-track noise)"

    def Q(self, dt, x=None):
        Q = np.zeros((5, 5))
        u = self.along_track_unit(x)
        if self.q_accel > 0 and u is not None:
            uu = np.outer(u, u)
            Q[:2, :2] = self.q_accel * dt ** 3 / 3.0 * uu
            Q[:2, 2:4] = Q[2:4, :2] = self.q_accel * dt ** 2 / 2.0 * uu
            Q[2:4, 2:4] = self.q_accel * dt * uu
        Q[4, 4] = self.q_omega * dt
        return Q

    @staticmethod
    def along_track_unit(x):
        """`v / |v|` from the state, or None when there is no direction of travel
        to point at: no state, a non-finite velocity, or a speed below the
        floor."""
        if x is None:
            return None
        v = np.asarray(x, float)[2:4]
        speed = float(np.linalg.norm(v))
        if not np.isfinite(speed) or speed < CT_SPEED_EPS:
            return None
        return v / speed


@dataclass(frozen=True)
class Rung:
    """One classical predictor: a Chapter 7 model, how to fill its state from the
    anchor the filter supplies, and the label the chapter prints.

    `extra_var` seeds the variance of any state the anchor cannot speak about
    (the coordinated-turn model's turn rate), by state index. Every entry is a
    stated assumption and is published with the forecast that used it.
    """
    key: str
    label: str
    make_model: Callable[[int], M.MotionModel]
    make_state: Callable[[np.ndarray, np.ndarray, int], np.ndarray]
    section: str
    extra_var: dict = field(default_factory=dict)
    default_kwargs: dict = field(default_factory=dict)


# The models rolled forward in `sec:mp-classical`. Every one already exists in
# `sim.motion`; this table only says how to seat a filter's anchor state in it.
# `stationary` is on the ladder because a pedestrian record opens standing still
# and a forecast that integrates a standing person's noise into a walk is the
# first failure a reader should see.
CLASSICAL_RUNGS = {
    "stationary": Rung(
        "stationary", "stationary",
        lambda dim, **kw: M.stationary_model(dim=dim, **kw),
        lambda v, a, dim: np.zeros(dim), "sec:mm-selection"),
    "cv": Rung(
        "cv", "constant velocity",
        lambda dim, **kw: M.cv_model(dim=dim, **kw), _cv_state, "sec:mm-cv"),
    "ca": Rung(
        "ca", "constant acceleration",
        lambda dim, **kw: M.ca_model(dim=dim, **kw), _ca_state, "sec:mm-ca"),
    "singer": Rung(
        "singer", "Singer",
        lambda dim, **kw: M.singer_model(dim=dim, **kw), _ca_state, "sec:mm-ca"),
    "ct": Rung(
        "ct", "coordinated turn",
        lambda dim, **kw: AlongTrackCoordinatedTurn(**kw), _ct_state, "sec:mm-turn",
        extra_var={4: CT_OMEGA_VAR_DEFAULT},
        # The along-track density, ruled by MP-R12. Its BASIS is the variance of
        # the platform's own along-track acceleration, tuned per corpus with
        # `sim.motion.tune_cv_q_accel` fed the ALONG-TRACK PROJECTION (constant
        # velocity gets the full 2-D acceleration). The literal below is a
        # placeholder for an untuned caller, not a result: every printed number
        # passes a tuned value through `model_kwargs`, which is the brief's
        # requirement that the classical baseline be tuned with the same care as
        # the learned arm. A zero here would claim the platform's speed is
        # exactly constant, which on a real walk read about twenty-five times
        # over-confident at every rung while the displacement error tracked
        # constant velocity's to three decimals.
        default_kwargs={"q_accel": 0.5}),
}


def classical_forecaster(rung: Union[str, Rung], *, anchor,
                         horizons_s: Sequence[float] = HORIZON_LADDER_S,
                         step_s: float = DEFAULT_STEP_S, dim: int = 2,
                         model_kwargs: Optional[dict] = None,
                         state_source: Optional[str] = None) -> Callable:
    """Build the `(t_anchor) -> Forecast` callable `prediction.scoring` consumes.

    `anchor` is the information diet: a callable `(t, dim) -> (v, a, P_pva)`
    where `P_pva` is the covariance of the stacked [position, velocity,
    acceleration] estimate in the model's own state order, or None when the
    predictor is given no uncertainty at all. Build it with `anchor_from_arrays`,
    or from a filter's own posterior. Passing the truth's velocity here is the
    ORACLE diet and it must be labelled as such wherever the resulting number is
    printed.

    The anchor's POSITION block does not affect `disp_cov_m2` -- it cancels out
    of a displacement, as it should -- but it is what makes `pos_cov_m2` an
    absolute position covariance and `disp_anchor_cross_m2` the real hazard
    block rather than a row of zeros. Supply it whenever the caller has it.
    """
    r = CLASSICAL_RUNGS[rung] if isinstance(rung, str) else rung
    kw = dict(r.default_kwargs)
    kw.update(model_kwargs or {})
    model = r.make_model(dim, **kw)
    label = getattr(anchor, "label", None)

    def f(t_anchor_s: float) -> Forecast:
        v, a, P_pva = anchor(t_anchor_s, dim)
        x0 = r.make_state(v, a, dim)
        P0 = _seat_anchor_covariance(P_pva, x0.size, r.extra_var)
        fc = roll_out_forecast(model, x0, P0, horizons_s=horizons_s,
                               step_s=step_s, dim=dim, source=r.label,
                               state_source=state_source or label or "unstated")
        return Forecast(t_anchor_s=float(t_anchor_s), horizons_s=fc.horizons_s,
                        disp_mean_m=fc.disp_mean_m, disp_cov_m2=fc.disp_cov_m2,
                        dim=fc.dim, source=fc.source, state_source=fc.state_source,
                        pos_cov_m2=fc.pos_cov_m2,
                        disp_anchor_cross_m2=fc.disp_anchor_cross_m2,
                        anchor_pos_m=fc.anchor_pos_m)

    f.rung = r
    f.model = model
    return f


def _seat_anchor_covariance(P_pva, n_state: int,
                            extra_var: Optional[dict] = None) -> np.ndarray:
    """Place an anchor covariance, written in the model's own state order, into
    the model's state covariance, and seed any state the anchor cannot speak
    about from `extra_var`.

    The leading block is copied as-is, which is why `anchor_from_arrays` builds
    its matrix in [all positions, all velocities, all accelerations] order: that
    is the order every `sim.motion` model uses, and it makes the coordinated-turn
    model's first four states line up with [p, v] without a special case.

    Dropping the anchor's position block would be a tempting simplification --
    it cancels out of a displacement -- and it would silently zero the
    cross-covariance that `sec:mp-prior`'s entire hazard lives in. Keep it.
    """
    P0 = np.zeros((n_state, n_state))
    if P_pva is not None:
        A = np.asarray(P_pva, float)
        k = min(n_state, A.shape[0])
        P0[:k, :k] = A[:k, :k]
    for i, var in (extra_var or {}).items():
        if int(i) < n_state:
            P0[int(i), int(i)] = float(var)
    return _symmetrise(P0)


def anchor_from_arrays(t_s, vel_ms, *, acc_ms2=None, pos_var=None, vel_var=None,
                       acc_var=None, pos_vel_cov=None, back_s: float = 1.0,
                       label: str = "tracker estimate (FAIR)") -> Callable:
    """The fair anchor: an actual estimator's state at the anchor time, plus its
    uncertainty.

    The velocity and acceleration come from `sim.metrics.tracker_state_source`,
    CALLED rather than reimplemented -- protocol section 3.4 makes that function
    the one state source every arm reads, and a second copy of it here would be
    free to drift from the one the Chapter 8 battery uses. It already carries the
    rule that a missing acceleration is a BACKWARD difference of the estimator's
    own velocity rather than zero, because a zero acceleration silently collapses
    constant acceleration and every Singer variant onto constant velocity, and
    they then report identical numbers under different names.

    What this function adds is the part a forecast needs and a retrodictive
    window did not: the anchor's COVARIANCE. `pos_var` / `vel_var` / `acc_var`
    are (n, dim) per-axis variances, e.g. the position and velocity blocks of a
    filter's `P_diag`; `pos_vel_cov` is the (n, dim, dim) cross block, e.g. from
    `TrackResult.P_pv`. Omitting the cross block is allowed and is a real
    approximation: a filter's position and velocity errors are correlated, and
    setting that correlation to zero understates the hazard of `sec:mp-prior`.
    Say so wherever it is omitted.
    """
    t = np.asarray(t_s, float).ravel()
    base = MET.tracker_state_source(t, np.asarray(vel_ms, float),
                                    acc_ms2=(None if acc_ms2 is None
                                             else np.asarray(acc_ms2, float)),
                                    back_s=back_s, label=label)
    pv_ = None if pos_var is None else np.asarray(pos_var, float)
    vv = None if vel_var is None else np.asarray(vel_var, float)
    av = None if acc_var is None else np.asarray(acc_var, float)
    pvc = None if pos_vel_cov is None else np.asarray(pos_vel_cov, float)

    def _interp(arr, t_at, dim):
        vals = np.array([np.interp(t_at, t, arr[:, i])
                         for i in range(min(dim, arr.shape[1]))])
        out = np.zeros(dim)
        out[: vals.size] = vals
        return out

    def f(t_at: float, dim: int):
        v_at, a_at = base(float(t_at), dim)
        if pv_ is None and vv is None and av is None:
            return v_at, a_at, None
        # [all positions, all velocities, all accelerations] -- the state order
        # every sim.motion model uses.
        P = np.zeros((3 * dim, 3 * dim))
        if pv_ is not None:
            P[:dim, :dim] = np.diag(_interp(pv_, t_at, dim))
        if vv is not None:
            P[dim:2 * dim, dim:2 * dim] = np.diag(_interp(vv, t_at, dim))
        if av is not None:
            P[2 * dim:, 2 * dim:] = np.diag(_interp(av, t_at, dim))
        if pvc is not None:
            block = np.stack([np.stack(
                [np.interp(t_at, t, pvc[:, r, c]) for c in range(dim)])
                for r in range(dim)])
            P[:dim, dim:2 * dim] = block
            P[dim:2 * dim, :dim] = block.T
        return v_at, a_at, P

    f.label = getattr(base, "label", label)
    f.state_source = f.label
    return f


def tune_rung_q(rung: Union[str, Rung], vel_ms, dt_s: float) -> dict:
    """The process-noise tuning MP-R12 fixes, as code rather than as a rule
    somebody has to remember.

    `sim.motion.tune_cv_q_accel` fits an acceleration noise density from a record
    of the platform's own acceleration, and WHICH acceleration differs by rung:

      * constant velocity, constant acceleration and Singer get the FULL 2-D
        acceleration, because their process noise is isotropic by construction;
      * the coordinated turn gets the ALONG-TRACK PROJECTION only, because its
        noise is rank one along the direction of travel and feeding it the full
        2-D magnitude would tune an along-track density against cross-track
        motion the turn rate already explains.

    Getting that backwards produces a tuned number that looks careful and is
    wrong by whatever fraction of the platform's acceleration is lateral, which
    on a turning walk is most of it. Returns the `model_kwargs` for the rung, so
    a caller passes it straight through to `classical_forecaster`.

    `vel_ms` is (n, 2) velocity on a uniform `dt_s` grid, from the estimator
    whose diet the arm declares. The truth's velocity here is the ORACLE diet and
    must be labelled as such wherever the resulting number is printed.
    """
    r = CLASSICAL_RUNGS[rung] if isinstance(rung, str) else rung
    v = np.asarray(vel_ms, float)[:, :2]
    a = np.gradient(v, float(dt_s), axis=0)
    if r.key == "ct":
        speed = np.linalg.norm(v, axis=1)
        u = np.divide(v, np.maximum(speed, 1e-9)[:, None])
        return {"q_accel": float(M.tune_cv_q_accel(
            np.einsum("ij,ij->i", a, u), float(dt_s)))}
    if r.key == "ca":
        return {"q_jerk": float(M.tune_cv_q_accel(
            np.gradient(a, float(dt_s), axis=0), float(dt_s)))}
    if r.key == "singer":
        return {"sigma_accel": float(np.sqrt(np.mean(a ** 2)))}
    if r.key == "stationary":
        return {}
    return {"q_accel": float(M.tune_cv_q_accel(a, float(dt_s)))}


def hold_forecaster(horizons_s: Sequence[float] = HORIZON_LADDER_S, *, dim: int = 2,
                    sigma_m: float = 1.0) -> Callable:
    """The zero rung: predict that nothing happens. Its covariance is a stated
    constant rather than a derived one, because a hold has no dynamics to derive
    from -- which is the point. Present so the ladder has a floor that a real
    predictor must clear, exactly as `sim.metrics.hold_predictor` is the floor
    for the retrodictive battery."""
    h = np.asarray(horizons_s, float)

    def f(t_anchor_s: float) -> Forecast:
        return Forecast(
            t_anchor_s=float(t_anchor_s), horizons_s=h,
            disp_mean_m=np.zeros((h.size, dim)),
            disp_cov_m2=np.tile(np.eye(dim) * sigma_m ** 2, (h.size, 1, 1)),
            dim=dim, source="hold", state_source="none (predicts no motion)",
            anchor_pos_m=np.zeros(dim))

    return f


def cv_growth_law(q_accel: float, horizons_s: Sequence[float],
                  vel_var: float = 0.0) -> np.ndarray:
    """The closed form the roll-out must reproduce, written once so the tests and
    the chapter's arithmetic example read the SAME function rather than two
    retyped copies: the per-axis displacement variance of a constant-velocity
    roll-out is `vel_var * h^2 + q_accel * h^3 / 3`.

    The `h^3/3` term is `eq:mm-cv`'s process-noise block read as a growth law;
    the `h^2` term is the anchor's velocity uncertainty projected forward. Which
    one dominates is the whole content of "how far ahead can you predict": the
    cubic wins eventually, but for a well-observed platform the quadratic wins
    first.
    """
    h = np.asarray(horizons_s, float)
    return vel_var * h ** 2 + q_accel * h ** 3 / 3.0
