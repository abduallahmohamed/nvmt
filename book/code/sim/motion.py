"""Classical motion models as swappable process models (Ch7 `sec:mm-classical`).

Every model in the chapter's catalogue lives here behind ONE interface, so the
Ch6 tracker (or any Kalman filter) can be re-run with a different assumption
about what happens next by swapping the object, not by editing the filter:

    model.predict(x, dt, u=None)   -> propagated state
    model.jacobian(x, dt, u=None)  -> d(predict)/dx  (exact F for the linear models)
    model.Q(dt, x=None)            -> discrete process-noise covariance

The linear-Gaussian members (constant velocity, constant acceleration, Singer)
expose `F(dt)` as well, since their Jacobian does not depend on the state.

The chapter's equations are the contract; the equation label each class
implements is named in its docstring. Two deliberate implementation choices,
both of which the chapter calls out in prose:

* The Singer model uses the EXACT discrete-time covariance of the first-order
  Gauss-Markov acceleration process, not a small-`dt` approximation, because the
  chapter sells the correlation time as a dial that spans constant-acceleration
  and constant-velocity behaviour -- and the two limits only come out right if
  the algebra is exact. `singer_model` is validated against a numerical van Loan
  integration in the tests, and against the CV and CA limits.
* The coordinated-turn model is written with an explicit series expansion below a
  turn-rate threshold rather than a guard on division, because the failure the
  chapter warns about is silent: at small but non-zero turn rate the naive form
  returns a plausible position and a quietly wrong covariance.

Reference frames: the linear models are frame-agnostic and work in whatever
Cartesian frame the caller uses (the book's navigation frame is North-East-Down,
`sec:imu-frames`). The platform models are 2D in the local horizontal plane with
heading measured from the first axis toward the second, which in NED is a
compass heading.
"""
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

# Below this turn rate (rad/s) the coordinated-turn transition switches to its
# series expansion. 1e-6 rad/s is ~0.2 arcsec per hour: far below any real turn,
# and far above the point where sin(w dt)/w loses significance in float64.
CT_OMEGA_EPS = 1e-6

# Below this value of b = dt/tau the Singer process-noise covariance switches to
# its series expansion. Every closed-form numerator vanishes as b -> 0, so a long
# correlation time makes the closed form a difference of near-equal numbers
# divided by a tiny beta^5; the series has no such cancellation and its leading
# terms are exactly the constant-acceleration Q. The crossover is where the two
# branches are equally accurate against a quadrature reference (both ~2e-9
# entrywise); the whole b range is then covered to better than 1e-8.
SINGER_B_EPS = 0.03


def _poly(b: float, lead_power: int, coeffs) -> float:
    """b**lead_power * (c0 + c1 b + c2 b^2 + ...), the form the Singer series
    numerators take. Horner from the top so the small terms never dominate."""
    acc = 0.0
    for c in reversed(coeffs):
        acc = acc * b + c
    return b ** lead_power * acc


# ---------------------------------------------------------------------------
# The common interface
# ---------------------------------------------------------------------------

class MotionModel:
    """Base class: a state-transition assumption plus its process noise.

    Subclasses set `name`, `dim` (spatial dimension) and `n_state`, and implement
    `predict`, `jacobian` and `Q`. `n_input` is 0 for the models that assume a
    dynamics and non-zero for the ones driven by a measured control input.
    """
    name = "motion-model"
    dim = 2
    n_state = 4
    n_input = 0

    def predict(self, x: np.ndarray, dt: float, u: Optional[np.ndarray] = None) -> np.ndarray:
        raise NotImplementedError

    def jacobian(self, x: np.ndarray, dt: float, u: Optional[np.ndarray] = None) -> np.ndarray:
        raise NotImplementedError

    def Q(self, dt: float, x: Optional[np.ndarray] = None) -> np.ndarray:
        raise NotImplementedError

    # -- shared conveniences ------------------------------------------------
    def position(self, x: np.ndarray) -> np.ndarray:
        """The position block of a state vector (all models put it first)."""
        return np.asarray(x, float)[..., :self.dim]

    def propagate(self, x: np.ndarray, P: np.ndarray, dt: float,
                  u: Optional[np.ndarray] = None):
        """One covariance-carrying prediction step: (x, P) -> (x', P')."""
        F = self.jacobian(x, dt, u)
        return self.predict(x, dt, u), F @ np.asarray(P, float) @ F.T + self.Q(dt, x)

    def roll_out(self, x: np.ndarray, dt: float, n_steps: int,
                 P: Optional[np.ndarray] = None, u: Optional[np.ndarray] = None,
                 u_seq: Optional[Sequence] = None):
        """Predict `n_steps` intervals of `dt` with no measurements -- the open-loop
        prediction the chapter's model-zoo figure draws. Returns the (n_steps+1, n)
        state history, and the matching covariance history when `P` is given (else
        None). `u` is one input held constant over the roll-out; `u_seq` is a
        per-step sequence of inputs (kept separate rather than inferred from shape,
        because an input can itself be heterogeneous -- a thrust and a rotation)."""
        x = np.asarray(x, float).copy()
        xs = [x.copy()]
        Ps = None if P is None else [np.asarray(P, float).copy()]
        for k in range(n_steps):
            uk = u_seq[k] if u_seq is not None else u
            if Ps is None:
                x = self.predict(x, dt, uk)
            else:
                x, Pk = self.propagate(x, Ps[-1], dt, uk)
                Ps.append(Pk)
            xs.append(x.copy())
        return np.array(xs), (None if Ps is None else np.array(Ps))


# ---------------------------------------------------------------------------
# Linear-Gaussian family: CV / CA / Singer (eq:mm-cv, eq:mm-singer)
# ---------------------------------------------------------------------------

def _kron_blocks(blocks: np.ndarray, dim: int) -> np.ndarray:
    """Expand a (d,d) per-axis block matrix into the (d*dim, d*dim) matrix that
    applies it independently to each spatial axis, with the state ordered
    [all positions, all velocities, ...] as the chapter writes it."""
    return np.kron(np.asarray(blocks, float), np.eye(dim))


class LinearMotionModel(MotionModel):
    """A constant-coefficient model whose transition and process noise depend only
    on the interval. Built by `cv_model` / `ca_model` / `singer_model`, which pass
    the per-axis (n_deriv+1, n_deriv+1) blocks as functions of `dt`."""

    def __init__(self, name, dim, n_deriv, F_block, Q_block):
        self.name = name
        self.dim = int(dim)
        self.n_deriv = int(n_deriv)   # 1 = position+velocity (CV), 2 = +acceleration
        self.n_state = self.dim * (self.n_deriv + 1)
        self.n_input = 0
        self._F_block, self._Q_block = F_block, Q_block

    def F(self, dt: float) -> np.ndarray:
        return _kron_blocks(self._F_block(float(dt)), self.dim)

    def predict(self, x, dt, u=None):
        return self.F(dt) @ np.asarray(x, float)

    def jacobian(self, x, dt, u=None):
        return self.F(dt)

    def Q(self, dt, x=None):
        return _kron_blocks(self._Q_block(float(dt)), self.dim)


def stationary_model(dim: int = 2, q_pos: float = 0.01) -> LinearMotionModel:
    """The platform is not going anywhere. State [p] only; `q_pos` is the position
    random-walk density in m^2/s, which is not zero because a device held by a standing
    person sways and a filter that believes otherwise will start rejecting fixes.

    This is the bottom rung of `sec:mm-integration`'s fallback ladder written as a
    model, and the mode a bank needs in order to have something to switch OUT of: every
    real pedestrian record opens standing still, and a constant-velocity model asked to
    describe that will happily integrate its own measurement noise into a walk.
    """
    def F(dt):
        return np.array([[1.0]])

    def Q(dt):
        return np.array([[q_pos * dt]])
    m = LinearMotionModel("stationary", dim, 0, F, Q)
    m.q_pos = q_pos
    return m


def cv_model(dim: int = 2, q_accel: float = 0.5) -> LinearMotionModel:
    """Constant velocity, `eq:mm-cv`. State [p, v]; acceleration is not modelled
    but declared unmodelled, zero-mean and bounded by `q_accel`, the acceleration
    noise DENSITY in m^2/s^3 (continuous white-noise-acceleration form). The
    off-diagonal Q blocks are kept: position and velocity error accumulated over
    the same interval are correlated, and dropping them makes the filter misjudge
    how fast its position uncertainty grows.

    This is the chapter's benchmark, so tune `q_accel` from the platform's real
    acceleration band rather than leaving the default (`tune_cv_q_accel` fits it
    from data). The default 0.5 m^2/s^3 suits handheld pedestrian motion.
    """
    def F(dt):
        return np.array([[1.0, dt], [0.0, 1.0]])

    def Q(dt):
        return q_accel * np.array([[dt ** 3 / 3.0, dt ** 2 / 2.0],
                                   [dt ** 2 / 2.0, dt]])
    m = LinearMotionModel("constant velocity", dim, 1, F, Q)
    m.q_accel = q_accel
    return m


def ca_model(dim: int = 2, q_jerk: float = 1.0) -> LinearMotionModel:
    """Constant acceleration driven by white jerk, the `tau -> inf` end of
    `eq:mm-singer`. State [p, v, a]; `q_jerk` is the jerk noise density in
    m^2/s^5. The acceleration random-walks, which is exactly why this model's
    position uncertainty grows faster than CV's during an outage."""
    def F(dt):
        return np.array([[1.0, dt, 0.5 * dt ** 2],
                         [0.0, 1.0, dt],
                         [0.0, 0.0, 1.0]])

    def Q(dt):
        return q_jerk * np.array([[dt ** 5 / 20.0, dt ** 4 / 8.0, dt ** 3 / 6.0],
                                  [dt ** 4 / 8.0, dt ** 3 / 3.0, dt ** 2 / 2.0],
                                  [dt ** 3 / 6.0, dt ** 2 / 2.0, dt]])
    m = LinearMotionModel("constant acceleration", dim, 2, F, Q)
    m.q_jerk = q_jerk
    return m


def singer_model(dim: int = 2, sigma_accel: float = 1.0,
                 tau: float = 5.0) -> LinearMotionModel:
    """Singer's manoeuvre model, `eq:mm-singer`: acceleration is a first-order
    Gauss-Markov process with correlation time `tau` seconds and steady-state
    standard deviation `sigma_accel` (m/s^2). This is the chapter's continuum
    dial -- `tau -> inf` recovers `ca_model` behaviour and `tau -> 0` (with
    sigma^2*tau held fixed) recovers `cv_model` -- so the discrete-time
    covariance below is the exact integral, not a small-`dt` expansion.

    The driving-noise density that produces the stated steady state is
    q = 2 sigma^2 / tau (Singer 1970).
    """
    if tau <= 0:
        raise ValueError("Singer correlation time tau must be > 0 "
                         "(the tau -> 0 limit IS cv_model; use it directly)")
    beta = 1.0 / float(tau)
    q = 2.0 * sigma_accel ** 2 * beta        # driving white-noise density, m^2/s^5

    def F(dt):
        b = beta * dt
        e = np.exp(-b)
        if b < SINGER_B_EPS:
            # The same cancellation as in Q, and just as damaging: at a long
            # correlation time (beta*dt -> 0) both entries below are differences of
            # near-equal numbers divided by a tiny power of beta, and the acceleration
            # -to-position entry comes out several times too large while looking
            # perfectly plausible. The series has no cancellation and its leading
            # terms are exactly the CA transition, dt^2/2 and dt.
            f_pa = dt ** 2 * _poly(b, 0, (0.5, -1 / 6, 1 / 24, -1 / 120, 1 / 720))
            f_va = dt * _poly(b, 0, (1.0, -0.5, 1 / 6, -1 / 24, 1 / 120))
        else:
            f_pa = (b - 1.0 + e) / beta ** 2
            f_va = (1.0 - e) / beta
        return np.array([
            [1.0, dt, f_pa],
            [0.0, 1.0, f_va],
            [0.0, 0.0, e],
        ])

    def Q(dt):
        # Exact int_0^dt Phi(s) B q B^T Phi(s)^T ds for the [p,v,a] triple with a
        # first-order Gauss-Markov acceleration, written with b = beta*dt.
        # Validated against a van Loan matrix integration and against the CA / CV
        # limits in tests/test_motion.py.
        b = beta * dt
        if b < SINGER_B_EPS:
            # Every closed-form numerator below cancels to ZERO as b -> 0, so for a
            # long correlation time (the CA end of the dial) the closed form is
            # differences of near-equal numbers divided by beta^5: at tau = 1000 s
            # it returns a Q wrong by 12 %, silently. Use the series instead --
            # the same deliberate two-branch treatment as the turn-rate
            # singularity, for the same reason. Coefficients are the Taylor
            # expansions of those numerators (leading terms reproduce ca_model's Q
            # exactly, which is the analytic statement that tau -> inf IS CA).
            n11 = _poly(b, 5, (1 / 10, -1 / 18, 5 / 252, -1 / 180))
            n12 = _poly(b, 4, (1 / 4, -1 / 6, 5 / 72, -1 / 45, 17 / 2880))
            n13 = _poly(b, 3, (1 / 3, -1 / 3, 11 / 60, -13 / 180, 19 / 840, -1 / 168))
            n22 = _poly(b, 3, (2 / 3, -1 / 2, 7 / 30, -1 / 12, 31 / 1260, -1 / 160))
            n23 = _poly(b, 2, (1.0, -1.0, 7 / 12, -1 / 4, 31 / 360, -1 / 40, 127 / 20160))
            n33 = _poly(b, 1, (2.0, -2.0, 4 / 3, -2 / 3, 4 / 15, -4 / 45, 8 / 315, -2 / 315))
        else:
            e, e2 = np.exp(-b), np.exp(-2.0 * b)
            n11 = 1.0 - e2 + 2.0 * b + 2.0 * b ** 3 / 3.0 - 2.0 * b ** 2 - 4.0 * b * e
            n12 = e2 + 1.0 - 2.0 * e + 2.0 * b * e - 2.0 * b + b ** 2
            n13 = 1.0 - e2 - 2.0 * b * e
            n22 = 4.0 * e - 3.0 - e2 + 2.0 * b
            n23 = e2 + 1.0 - 2.0 * e
            n33 = 1.0 - e2
        q11 = n11 / (2.0 * beta ** 5)
        q12 = n12 / (2.0 * beta ** 4)
        q13, q22 = n13 / (2.0 * beta ** 3), n22 / (2.0 * beta ** 3)
        q23 = n23 / (2.0 * beta ** 2)
        q33 = n33 / (2.0 * beta)
        return q * np.array([[q11, q12, q13],
                             [q12, q22, q23],
                             [q13, q23, q33]])
    m = LinearMotionModel(f"Singer (tau={tau:g} s)", dim, 2, F, Q)
    m.tau, m.sigma_accel, m.q_driving = float(tau), float(sigma_accel), q
    return m


def tune_cv_q_accel(accel_ms2: np.ndarray, dt: float) -> float:
    """Fit the constant-velocity acceleration noise density `q_accel` from a
    record of the platform's own horizontal acceleration -- the chapter's
    "set q_a from the motion you expect" made mechanical, so the benchmark CV
    model is tuned from data rather than by eye (R4.8: the baseline must be a
    well-tuned one).

    `accel_ms2` is (N,) or (N,d) of accelerations sampled at interval `dt`. The
    white-noise-acceleration model says the velocity increment over `dt` has
    variance q*dt per axis, so q = var(a) * dt matched over one sample, which is
    the correct scaling only if the acceleration is white at that rate; real
    acceleration is correlated, so we integrate the sample autocovariance out to
    its first zero crossing to get the effective (two-sided) density instead.
    """
    a = np.asarray(accel_ms2, float)
    if a.ndim == 1:
        a = a[:, None]
    dens = []
    for c in range(a.shape[1]):
        x = a[:, c] - a[:, c].mean()
        n = x.size
        ac = np.correlate(x, x, mode="full")[n - 1:] / n      # biased autocovariance
        zero = np.argmax(ac <= 0.0) if np.any(ac <= 0.0) else len(ac)
        # two-sided integral of the autocovariance = the noise density
        dens.append(2.0 * dt * (ac[0] * 0.5 + ac[1:max(zero, 1)].sum()))
    return float(np.mean(dens))


# ---------------------------------------------------------------------------
# Coordinated turn (eq:mm-ct)
# ---------------------------------------------------------------------------

@dataclass
class CoordinatedTurnModel(MotionModel):
    """Constant speed, wandering turn rate, `eq:mm-ct`. State [x, y, vx, vy, w]
    with the turn rate in rad/s. Speed is preserved by construction, so this
    tracks a corner instead of cutting it.

    `q_omega` is the turn-rate noise density (rad^2/s^3) and `q_accel` an
    optional acceleration density, which keeps the model usable on a platform
    whose speed also changes. It is applied ISOTROPICALLY, as `q_accel * I`.

    THAT ISOTROPY IS A KNOWN DEFECT AND IT IS DELIBERATELY STILL HERE. This
    docstring and the comment inside `Q` both used to say "along-track" while the
    code applied `q_accel * I`, which is a prose-versus-code defect of the class
    this book gates for. MAESTRO RULING MP-R12 (Kalman's verdict, 2026-09-17)
    confirms the physics: the term belongs ALONG the direction of travel,
    `q_s * u u^T` with `u = v / |v|`, because cross-track uncertainty is the turn
    rate's job and this model's whole thesis is that the only thing wandering is
    the turn rate.

    The corrected model ships as
    `prediction.core.AlongTrackCoordinatedTurn` and is what
    `ch:motion-prediction` rolls forward. It is NOT applied here yet, for two
    measured reasons that the ruling could not have known and that Kalman signs
    off in his re-gate:

      1. The rank-one form makes `Q` SINGULAR in the velocity block, and the
         isotropic term was quietly acting as a numerical regulariser. Swapping
         it in breaks `tests/test_imm.py`'s adversarial fixture outright: after
         one 50 km outlier the bank's innovation covariance acquires a large
         negative eigenvalue (measured: -9869 against +35219) and the Cholesky
         fails. That is a real robustness regression, not a tolerance.
      2. `q_accel` feeds `07_switching.py`'s IMM bank and `07_classical_zoo.py`,
         so changing its meaning moves committed Chapter 7 cache magnitudes,
         which is a versioned re-publish decision rather than a code fix.

    Until both are ruled on, the honest thing is prose that matches the code.

    The 0/0 at zero turn rate is handled by an explicit series expansion below
    `CT_OMEGA_EPS`, and the expansion is exercised at EXACTLY zero in the tests:
    the chapter's warning is that this case fails silently, producing a plausible
    position and a quietly wrong covariance rather than an exception.
    """
    name: str = "coordinated turn"
    dim: int = 2
    n_state: int = 5
    q_omega: float = 0.01
    q_accel: float = 0.0

    @staticmethod
    def _sc(w: float, dt: float):
        """(sin(w dt)/w, (1-cos(w dt))/w) and their derivatives w.r.t. w, via the
        series expansion when |w| is too small for the closed form to be safe."""
        wt = w * dt
        if abs(w) < CT_OMEGA_EPS:
            s = dt - wt ** 2 * dt / 6.0                 # sin(wt)/w
            c = 0.5 * w * dt ** 2                       # (1-cos(wt))/w
            ds = -w * dt ** 3 / 3.0                     # d/dw of the above
            dc = 0.5 * dt ** 2
            return s, c, ds, dc
        s = np.sin(wt) / w
        c = (1.0 - np.cos(wt)) / w
        ds = (dt * np.cos(wt) - s) / w
        dc = (dt * np.sin(wt) - c) / w
        return s, c, ds, dc

    def predict(self, x, dt, u=None):
        x = np.asarray(x, float)
        px, py, vx, vy, w = x
        s, c, _, _ = self._sc(w, dt)
        cw, sw = np.cos(w * dt), np.sin(w * dt)
        return np.array([px + s * vx - c * vy,
                         py + c * vx + s * vy,
                         cw * vx - sw * vy,
                         sw * vx + cw * vy,
                         w])

    def jacobian(self, x, dt, u=None):
        x = np.asarray(x, float)
        _, _, vx, vy, w = x
        s, c, ds, dc = self._sc(w, dt)
        cw, sw = np.cos(w * dt), np.sin(w * dt)
        F = np.eye(5)
        F[0, 2], F[0, 3] = s, -c
        F[1, 2], F[1, 3] = c, s
        F[2, 2], F[2, 3] = cw, -sw
        F[3, 2], F[3, 3] = sw, cw
        F[0, 4] = ds * vx - dc * vy
        F[1, 4] = dc * vx + ds * vy
        F[2, 4] = -dt * (sw * vx + cw * vy)
        F[3, 4] = dt * (cw * vx - sw * vy)
        return F

    def Q(self, dt, x=None):
        Q = np.zeros((5, 5))
        # ISOTROPIC acceleration, CV-style, on the two velocity components.
        # The along-track form MP-R12 ruled correct lives in
        # `prediction.core.AlongTrackCoordinatedTurn`; see this class's
        # docstring for the two measured reasons it is not applied here yet.
        if self.q_accel > 0:
            Q[:2, :2] = self.q_accel * dt ** 3 / 3.0 * np.eye(2)
            Q[:2, 2:4] = Q[2:4, :2] = self.q_accel * dt ** 2 / 2.0 * np.eye(2)
            Q[2:4, 2:4] = self.q_accel * dt * np.eye(2)
        Q[4, 4] = self.q_omega * dt
        return Q


# ---------------------------------------------------------------------------
# Platform models driven by a measured input (eq:mm-bicycle, eq:mm-unicycle,
# eq:mm-quad) -- the input itself is sec:mm-control's problem, not theirs.
# ---------------------------------------------------------------------------

@dataclass
class BicycleModel(MotionModel):
    """Kinematic bicycle referenced at the rear axle, `eq:mm-bicycle`. State
    [x, y, psi]; input u = (speed m/s, steering angle rad AT THE ROAD WHEEL).

    `steering_ratio` divides a steering-WHEEL angle down to the road wheel, so a
    vehicle-bus signal in steering-wheel degrees can be passed through after a
    degree-to-radian conversion. On the book's comma2k19 vehicle the ratio times
    the wheelbase is measured at 46.6 m (`sec:mm-control`), which is where the
    default pair comes from.

    Integration is exact for constant input over the interval, so a coarse input
    rate does not add its own error on top of the model's.
    """
    name: str = "kinematic bicycle"
    dim: int = 2
    n_state: int = 3
    n_input: int = 2
    wheelbase_m: float = 2.66
    steering_ratio: float = 17.5
    q_speed: float = 0.05        # (m/s)^2 per s on the speed input
    q_steer: float = 1e-4        # rad^2 per s on the steering input

    def _v_omega(self, u):
        v, delta = float(u[0]), float(u[1]) / self.steering_ratio
        return v, v / self.wheelbase_m * np.tan(delta)

    def predict(self, x, dt, u=None):
        x = np.asarray(x, float)
        v, w = self._v_omega(u)
        px, py, psi = x
        if abs(w) < CT_OMEGA_EPS:
            return np.array([px + v * dt * np.cos(psi),
                             py + v * dt * np.sin(psi), psi + w * dt])
        r = v / w                                   # turn radius, exact arc
        return np.array([px + r * (np.sin(psi + w * dt) - np.sin(psi)),
                         py - r * (np.cos(psi + w * dt) - np.cos(psi)),
                         psi + w * dt])

    def jacobian(self, x, dt, u=None):
        x = np.asarray(x, float)
        v, w = self._v_omega(u)
        psi = x[2]
        F = np.eye(3)
        if abs(w) < CT_OMEGA_EPS:
            F[0, 2] = -v * dt * np.sin(psi)
            F[1, 2] = v * dt * np.cos(psi)
        else:
            r = v / w
            F[0, 2] = r * (np.cos(psi + w * dt) - np.cos(psi))
            F[1, 2] = r * (np.sin(psi + w * dt) - np.sin(psi))
        return F

    def Q(self, dt, x=None):
        # The input's own uncertainty pushed through the transition: a speed error
        # moves position along the heading, a steering error rotates it. The
        # non-holonomic constraint means there is NO lateral term -- that missing
        # term is the information the model buys, eq:mm-bicycle.
        psi = 0.0 if x is None else float(np.asarray(x, float)[2])
        Jv = np.array([np.cos(psi) * dt, np.sin(psi) * dt, 0.0])
        Jw = np.array([0.0, 0.0, dt / (self.wheelbase_m * self.steering_ratio)])
        return (self.q_speed * dt) * np.outer(Jv, Jv) + (self.q_steer * dt) * np.outer(Jw, Jw)


@dataclass
class UnicycleModel(MotionModel):
    """Differential-drive robot in unicycle form, `eq:mm-unicycle`. State
    [x, y, psi]; input u = (left wheel rate rad/s, right wheel rate rad/s).

    Speed and turn rate come from the sum and the DIFFERENCE of two similar
    numbers respectively, which is the structural weakness the chapter names: a
    small relative wheel error integrates straight into heading. `slip_ratio`
    models the non-zero-mean part of that error -- a slipping wheel reports
    motion that did not happen, always in the same direction -- and is applied to
    the right wheel so a test can show a systematic curve rather than a spread.

    SIGN: in the book's frames the yaw axis points DOWN, so a positive turn rate
    is a turn to the right, which the LEFT wheels drive. The turn rate is therefore
    (omega_L - omega_R) r / b, matching `eq:mm-unicycle` as the chapter writes it.
    A text that assumes a z-up frame will have the opposite sign; this is the same
    trap as the accelerometer-sign fieldnote, and it is why `fit_track_width`
    returns the raw slope for inspection instead of an absolute width.
    """
    name: str = "differential drive (unicycle)"
    dim: int = 2
    n_state: int = 3
    n_input: int = 2
    wheel_radius_m: float = 0.05
    track_width_m: float = 0.30
    slip_ratio: float = 0.0
    q_wheel: float = 1e-3        # (rad/s)^2 per s, per wheel

    def _v_omega(self, u):
        wl, wr = float(u[0]), float(u[1]) * (1.0 + self.slip_ratio)
        r = self.wheel_radius_m
        return 0.5 * r * (wr + wl), r * (wl - wr) / self.track_width_m

    predict = BicycleModel.predict
    jacobian = BicycleModel.jacobian

    def Q(self, dt, x=None):
        psi = 0.0 if x is None else float(np.asarray(x, float)[2])
        r, b = self.wheel_radius_m, self.track_width_m
        # d(x,y,psi)/d(wl,wr) for one interval
        J = np.array([[0.5 * r * dt * np.cos(psi), 0.5 * r * dt * np.cos(psi)],
                      [0.5 * r * dt * np.sin(psi), 0.5 * r * dt * np.sin(psi)],
                      [-r * dt / b, r * dt / b]])
        return J @ (self.q_wheel * dt * np.eye(2)) @ J.T


@dataclass
class QuadrotorModel(MotionModel):
    """Quadrotor translational dynamics, `eq:mm-quad`, in the book's frames
    (navigation North-East-Down, body Forward-Right-Down). State
    [p(3), v(3)] in the navigation frame; input u = (thrust N, body-to-nav
    rotation as a 3x3 matrix or a wxyz quaternion).

    Thrust acts along the NEGATIVE body z axis, gravity is (0,0,+g), and `K` the
    diagonal first-order rotor-drag coefficients. The drag term is what makes
    horizontal velocity partially observable from inertial data alone, so it is
    modelled rather than lumped into the noise -- but `q_drag` exists because the
    coefficient itself drifts with airspeed, propeller condition and battery
    state, which is the honest limit of that observability.
    """
    name: str = "quadrotor"
    dim: int = 3
    n_state: int = 6
    n_input: int = 2
    mass_kg: float = 1.0
    drag_coeff: Sequence[float] = (0.2, 0.2, 0.0)
    gravity_ms2: float = 9.80665
    q_thrust: float = 0.05       # N^2 per s
    q_drag: float = 0.02         # (m/s^2)^2 per s, the drag model's own error

    def specific_force_body(self, thrust_n: float, v_body: np.ndarray) -> np.ndarray:
        """The specific force the accelerometer measures, `eq:mm-quad`: thrust
        along -z plus first-order rotor drag. Its HORIZONTAL entries are
        proportional to horizontal body velocity, which is the observability the
        chapter corrects itself about."""
        K = np.diag(np.asarray(self.drag_coeff, float))
        return -np.array([0.0, 0.0, thrust_n / self.mass_kg]) - K @ np.asarray(v_body, float) / self.mass_kg

    @staticmethod
    def _rotation(R_or_q) -> np.ndarray:
        R = np.asarray(R_or_q, float)
        if R.shape == (3, 3):
            return R
        from .attitude import rotmat          # body -> nav from a wxyz quaternion
        return rotmat(R)

    def predict(self, x, dt, u=None):
        x = np.asarray(x, float)
        p, v = x[:3], x[3:6]
        R = self._rotation(u[1])                      # body -> nav
        f_b = self.specific_force_body(float(u[0]), R.T @ v)
        a = R @ f_b + np.array([0.0, 0.0, self.gravity_ms2])
        return np.concatenate([p + v * dt + 0.5 * a * dt ** 2, v + a * dt])

    def jacobian(self, x, dt, u=None):
        R = self._rotation(u[1])
        K = np.diag(np.asarray(self.drag_coeff, float))
        dadv = -R @ K @ R.T / self.mass_kg            # drag couples a to v
        F = np.eye(6)
        F[:3, 3:] = dt * np.eye(3) + 0.5 * dt ** 2 * dadv
        F[3:, 3:] = np.eye(3) + dt * dadv
        return F

    def Q(self, dt, x=None):
        Q = np.zeros((6, 6))
        qa = self.q_thrust / self.mass_kg ** 2 + self.q_drag
        Q[:3, :3] = qa * dt ** 3 / 3.0 * np.eye(3)
        Q[:3, 3:] = Q[3:, :3] = qa * dt ** 2 / 2.0 * np.eye(3)
        Q[3:, 3:] = qa * dt * np.eye(3)
        return Q


# ---------------------------------------------------------------------------
# Pedestrian step model (eq:mm-step)
# ---------------------------------------------------------------------------

@dataclass
class StepEvent:
    """One detected step: its time, the vertical-acceleration range that sets its
    length under `eq:mm-step`, and the assigned length."""
    t_s: float
    idx: int
    accel_range_ms2: float
    length_m: float


@dataclass
class StepModel(MotionModel):
    """Step-based pedestrian dead reckoning, `eq:mm-step`. Not a filter: a motion
    model whose quantum is one step, so error grows per unit DISTANCE rather than
    quadratically in time.

    `detect_steps` is the windowed-peak detector the comparative literature finds
    hard to beat, gated by a walking test on the standard deviation of
    acceleration magnitude, and `k_weinberg` is the per-subject constant of the
    fourth-root step-length relation. `calibrate_k` fits it against a known
    distance -- the constant is subject-specific and fitted, never assumed.
    """
    name: str = "step-based PDR"
    dim: int = 2
    n_state: int = 3             # [x, y, heading]
    k_weinberg: float = 0.45
    min_step_interval_s: float = 0.3
    walking_std_ms2: float = 0.6
    walking_window_s: float = 1.0

    def detect_steps(self, t_s: np.ndarray, accel_ms2: np.ndarray) -> list:
        """Detect steps in an accelerometer record. Returns a list of `StepEvent`.

        Two stages, as the literature separates them: a walking gate on the
        rolling standard deviation of |a| (is walking happening at all), then
        windowed peak detection on the same signal with a refractory interval (how
        many steps). Step LENGTH comes from the peak-to-trough range of |a| within
        the step, which is the vertical-acceleration proxy of `eq:mm-step` for a
        device whose orientation is not assumed.
        """
        t = np.asarray(t_s, float).ravel()
        mag = np.linalg.norm(np.asarray(accel_ms2, float), axis=1)
        fs = 1.0 / np.median(np.diff(t))
        win = max(3, int(round(self.walking_window_s * fs)))
        # rolling std of |a| via cumulative sums (uniform window, same length)
        pad = np.pad(mag, (win // 2, win - 1 - win // 2), mode="edge")
        c1 = np.concatenate([[0.0], np.cumsum(pad)])
        c2 = np.concatenate([[0.0], np.cumsum(pad ** 2)])
        m1 = (c1[win:] - c1[:-win]) / win
        m2 = (c2[win:] - c2[:-win]) / win
        roll_std = np.sqrt(np.maximum(m2 - m1 ** 2, 0.0))[:mag.size]
        walking = roll_std > self.walking_std_ms2

        refr = max(1, int(round(self.min_step_interval_s * fs)))
        steps = []
        last = -refr - 1
        for k in range(1, mag.size - 1):
            if not walking[k] or k - last <= refr:
                continue
            if mag[k] >= mag[k - 1] and mag[k] > mag[k + 1] and mag[k] > m1[k]:
                lo, hi = max(0, k - refr), min(mag.size, k + refr + 1)
                rng = float(mag[lo:hi].max() - mag[lo:hi].min())
                steps.append(StepEvent(float(t[k]), k, rng,
                                       self.k_weinberg * rng ** 0.25))
                last = k
        return steps

    def calibrate_k(self, steps: Sequence[StepEvent], true_distance_m: float) -> float:
        """Fit the per-subject constant so the model reproduces a known walked
        distance. Returns the new `k_weinberg` (also stored on the model)."""
        unit = sum(s.accel_range_ms2 ** 0.25 for s in steps)
        if unit <= 0:
            raise ValueError("no steps to calibrate against")
        self.k_weinberg = float(true_distance_m / unit)
        for s in steps:
            s.length_m = self.k_weinberg * s.accel_range_ms2 ** 0.25
        return self.k_weinberg

    def dead_reckon(self, steps: Sequence[StepEvent], heading_rad,
                    start_xy=(0.0, 0.0)) -> np.ndarray:
        """Advance position one step at a time along the heading, `eq:mm-step`.
        `heading_rad` is either a constant or a callable of time (the attitude
        filter's output; heading is NOT this model's problem, and a step of the
        right length in the wrong direction is a full-length error)."""
        p = np.array(start_xy, float)
        out = [p.copy()]
        for s in steps:
            psi = float(heading_rad(s.t_s)) if callable(heading_rad) else float(heading_rad)
            p = p + s.length_m * np.array([np.cos(psi), np.sin(psi)])
            out.append(p.copy())
        return np.array(out)

    def predict(self, x, dt, u=None):
        """Single-step advance, for interface parity: u = (step length, heading)."""
        x = np.asarray(x, float)
        ell = 0.0 if u is None else float(u[0])
        psi = x[2] if u is None else float(u[1])
        return np.array([x[0] + ell * np.cos(psi), x[1] + ell * np.sin(psi), psi])

    def jacobian(self, x, dt, u=None):
        return np.eye(3)

    def Q(self, dt, x=None):
        return np.zeros((3, 3))


# ---------------------------------------------------------------------------
# Platform-model calibration from real vehicle data (sec:mm-control-vehicle)
# ---------------------------------------------------------------------------

def fit_track_width(yaw_rate_rads, wheel_diff_ms, *, speed_ms=None,
                    min_yaw_rads: float = 0.05, min_speed_ms: float = 3.0) -> dict:
    """Recover a vehicle's track width from its own wheel speeds and yaw rate, by
    the differential relation of `eq:mm-unicycle`: v_right - v_left = -b * omega
    when the yaw rate is positive about the DOWN axis (a right turn, so the left
    wheels are on the outside and run faster).

    `wheel_diff_ms` is that difference, right minus left. The SIGN of the recovered
    slope is as informative as its magnitude -- a slope that comes out positive
    means the left/right assignment or the yaw convention is flipped -- so the raw
    slope is returned alongside the width rather than an absolute value. The mask
    exists because the fit is meaningless where there is no turning: see
    `fit_steering_ratio` for what including the straight-line samples does."""
    w = np.asarray(yaw_rate_rads, float).ravel()
    diff = np.asarray(wheel_diff_ms, float).ravel()
    m = np.abs(w) > min_yaw_rads
    if speed_ms is not None:
        m &= np.asarray(speed_ms, float).ravel() > min_speed_ms
    if m.sum() < 20:
        raise ValueError(f"only {m.sum()} turning samples; the differential fit needs more")
    slope, intercept = np.polyfit(w[m], diff[m], 1)
    corr = float(np.corrcoef(w[m], diff[m])[0, 1])
    return {"track_width_m": float(-slope), "slope": float(slope),
            "intercept_ms": float(intercept), "corr": corr, "n": int(m.sum()),
            "min_yaw_rads": float(min_yaw_rads), "min_speed_ms": float(min_speed_ms)}


def fit_steering_ratio(yaw_rate_rads, steering_angle_deg, speed_ms, *,
                       wheelbase_m: float = 2.66, min_steer_deg: float = 10.0,
                       min_speed_ms: float = 2.0) -> dict:
    """Fit the product (steering ratio x wheelbase) of `eq:mm-bicycle` from real
    driving, through yaw = (v / (ratio * L)) * steer_deg_in_radians.

    Select where the steering signal actually lives. Pooled over a highway log,
    where nearly every sample sits near zero steering and measurement noise
    dominates, the regression is diluted and the recovered ratio comes back close to
    double the true value -- a textbook errors-in-variables attenuation that looks
    like a plausible answer. `min_steer_deg` is the guard, and the returned
    correlation is how you check it worked."""
    w = np.asarray(yaw_rate_rads, float).ravel()
    st = np.asarray(steering_angle_deg, float).ravel()
    v = np.asarray(speed_ms, float).ravel()
    m = (np.abs(st) > min_steer_deg) & (v > min_speed_ms)
    if m.sum() < 20:
        raise ValueError(f"only {m.sum()} high-steering samples; widen the log, "
                         "do not widen the mask")
    x = st[m] * v[m]
    slope = float(np.polyfit(x, w[m], 1)[0])              # rad/s per (deg * m/s)
    ratio_times_L = abs(1.0 / np.degrees(slope))
    return {"ratio_times_wheelbase_m": ratio_times_L,
            "steering_ratio": ratio_times_L / float(wheelbase_m),
            "wheelbase_m": float(wheelbase_m), "slope": slope,
            "corr": float(np.corrcoef(x, w[m])[0, 1]), "n": int(m.sum()),
            "min_steer_deg": float(min_steer_deg)}


MODEL_FACTORIES = {
    "cv": cv_model,
    "ca": ca_model,
    "singer": singer_model,
}


def _selftest():
    rng = np.random.default_rng(20260727)
    print("=== sim.motion selftest ===")
    # CV/CA/Singer: F and Q shapes, symmetry, positive semi-definiteness
    for m in (cv_model(2, 0.5), ca_model(2, 1.0), singer_model(2, 1.0, 5.0)):
        Q = m.Q(0.1)
        assert np.allclose(Q, Q.T)
        assert np.linalg.eigvalsh(Q).min() > -1e-15, m.name
        print(f"  {m.name:26s} n_state={m.n_state}  Q ok")
    # Singer limits
    cv, sg = cv_model(1, 2.0), singer_model(1, 1.0, 1e4)
    ca = ca_model(1, 2.0 * 1.0 ** 2 / 1e4 * 2)
    assert np.allclose(sg.F(0.5)[:2, :2], ca.F(0.5)[:2, :2], atol=1e-3)
    print("  Singer(tau->inf) F matches CA")
    # coordinated turn at EXACTLY zero turn rate (the silent failure)
    ct = CoordinatedTurnModel(q_omega=0.01)
    x0 = np.array([0.0, 0.0, 3.0, 0.0, 0.0])
    x1 = ct.predict(x0, 1.0)
    assert np.allclose(x1[:2], [3.0, 0.0]) and np.all(np.isfinite(ct.jacobian(x0, 1.0)))
    print(f"  CT at omega=0 exactly: p={x1[:2]} finite Jacobian ok")
    # bicycle: a constant steering input must close a circle of radius L/tan(delta)
    bike = BicycleModel(wheelbase_m=2.66, steering_ratio=1.0)
    delta = np.deg2rad(10.0)
    R = 2.66 / np.tan(delta)
    xs, _ = bike.roll_out(np.zeros(3), 0.01, int(round(2 * np.pi * R / 10.0 / 0.01)),
                          u=np.array([10.0, delta]))
    err = abs(np.linalg.norm(xs[-1][:2] - xs[0][:2]))
    print(f"  bicycle circle closes to {err:.4f} m (R={R:.2f} m)")
    assert err < 0.05
    # unicycle: pure spin, then straight
    uni = UnicycleModel(wheel_radius_m=0.05, track_width_m=0.3)
    xs, _ = uni.roll_out(np.zeros(3), 0.01, 100, u=np.array([-4.0, 4.0]))
    print(f"  unicycle spin heading {np.rad2deg(xs[-1][2]):.2f} deg (expect "
          f"{np.rad2deg(0.05 * 8 / 0.3):.2f})")
    # quadrotor hover: thrust = mg must hold position
    q = QuadrotorModel(mass_kg=1.0)
    x = np.zeros(6)
    xs, _ = q.roll_out(x, 0.01, 200, u=(1.0 * q.gravity_ms2, np.eye(3)))
    assert np.allclose(xs[-1], 0.0, atol=1e-9)
    print("  quadrotor hover holds position at T=mg")
    print("sim.motion selftest OK")


if __name__ == "__main__":
    _selftest()
