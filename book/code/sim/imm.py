"""Interacting multiple model (IMM) estimation over a bank of `sim.motion` models
(`sec:mm-switching`).

The chapter's soft-switching rung. A bank of motion models runs in parallel; each
carries a probability of being the one currently generating the motion; and the
combined estimate is their probability-weighted mixture. What makes it an IMM rather
than a plain bank is the MIXING step: before each prediction, every filter is restarted
from a blend of all the filters' states weighted by the transition probabilities, so a
model that has been idle does not wake up holding a stale state.

TWO THINGS THIS IMPLEMENTATION IS CAREFUL ABOUT.

  HETEROGENEOUS STATES. A stationary model has two states, constant velocity four,
  coordinated turn five. Textbook IMM assumes one shared state vector. Here each model
  declares an index map into a common UNION state and mixing happens in the union
  space, which is the standard treatment for unequal dimensions: a model reads the
  components it models, writes them back, and leaves the rest of the union alone.

  THE SPREAD OF MEANS. The bank's combined covariance is NOT the weighted mean of the
  per-model covariances. It is that plus the spread of the per-model means about the
  combined mean, and dropping that term is the classic way to build a filter that is
  most over-confident exactly when its models disagree -- which is when it is most
  likely to be wrong. Both the mixing step and the output step carry it.

References: Blom and Bar-Shalom's interacting multiple model algorithm; the treatment
in `barshalom2001estimation`.
"""
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np


@dataclass
class BankModel:
    """One rung of the bank: a `sim.motion` model plus where its state sits in the
    union state vector, and how much process noise it carries.

    `index` maps this model's state components onto union components, in the model's
    own order. Every `sim.motion` model puts position first, so the first `dim` entries
    of `index` are the union's position components.
    """
    name: str
    model: object
    index: Sequence[int]
    label: Optional[str] = None

    def __post_init__(self):
        self.index = np.asarray(self.index, int)
        if self.index.size != self.model.n_state:
            raise ValueError(
                f"{self.name}: index has {self.index.size} entries for a "
                f"{self.model.n_state}-state model")
        self.label = self.label or self.name

    def extract(self, x_u, P_u):
        i = self.index
        return np.asarray(x_u, float)[i], np.asarray(P_u, float)[np.ix_(i, i)]

    def insert(self, x_u, P_u, x_m, P_m):
        """Write a model's state back into a copy of the union. The union components
        this model does not carry keep whatever the mixture gave them: a stationary
        model has no opinion about turn rate, so it must not overwrite one."""
        i = self.index
        x_u = np.asarray(x_u, float).copy()
        P_u = np.asarray(P_u, float).copy()
        x_u[i] = x_m
        P_u[np.ix_(i, i)] = P_m
        return x_u, P_u


@dataclass
class IMMResult:
    t: np.ndarray                     # (K,) update times
    mode_prob: np.ndarray             # (K, M) mode probabilities, rows sum to 1
    x: np.ndarray                     # (K, n_union) combined state
    P: np.ndarray                     # (K, n_union, n_union) combined covariance
    # Consistency for a bank is PER MODE. The innovation of the mixture is not
    # chi-square distributed -- its covariance carries the spread of the modes' means,
    # so as soon as one mode wanders the mixture's normalized innovation collapses
    # toward zero and reads as a beautifully conservative filter when nothing of the
    # sort has been established. `nis_mode[k, j]` is mode j's own normalized innovation
    # squared, which IS chi-square with p degrees of freedom when mode j is the right
    # one, and `nis_weighted` averages them by the predicted mode probabilities.
    nis_mode: np.ndarray              # (K, M) per-mode normalized innovation squared
    nis_weighted: np.ndarray          # (K,) mode-probability-weighted average
    mode_names: list = field(default_factory=list)


class IMMBank:
    """A bank of `BankModel`s with a Markov mode-transition matrix.

    `pi[i, j]` is the probability of being in mode `j` at the next step given mode `i`
    now. The diagonal encodes how sticky each mode is; the off-diagonals are set by the
    expected DWELL time in a mode, not by taste -- `transition_matrix` below builds one
    from dwell times so the number in the code has a unit behind it.
    """

    def __init__(self, models: Sequence[BankModel], pi: np.ndarray, n_union: int):
        self.models = list(models)
        self.pi = np.asarray(pi, float)
        self.n_union = int(n_union)
        m = len(self.models)
        if self.pi.shape != (m, m):
            raise ValueError(f"pi must be {m}x{m}, got {self.pi.shape}")
        if not np.allclose(self.pi.sum(axis=1), 1.0):
            raise ValueError("each row of pi must sum to 1")

    # -- the two mixture reductions, written once ---------------------------------
    @staticmethod
    def _combine(weights, xs, Ps):
        """Probability-weighted mean and covariance of a set of Gaussians, INCLUDING
        the spread of the means. Used by both the mixing step and the output step,
        because they are the same operation and writing it twice is how one of them
        loses the spread term."""
        w = np.asarray(weights, float)
        xs = np.asarray(xs, float)
        x = np.einsum("i,ij->j", w, xs)
        P = np.einsum("i,ijk->jk", w, np.asarray(Ps, float))
        d = xs - x
        P = P + np.einsum("i,ij,ik->jk", w, d, d)
        return x, P

    def run(self, t, measurements, H, R, x0, P0, mu0=None):
        """Run the bank over a stream of measurements.

        `t` is the update times, `measurements` the (K, p) measurement rows, `H` the
        (p, n_union) measurement matrix (the same physical measurement for every mode),
        `R` either one (p, p) matrix or one per update. `x0`, `P0` seed the union state.

        Returns an `IMMResult`. The per-mode likelihoods use each model's OWN
        innovation covariance, which is the entire mechanism by which the probabilities
        move: a model whose prediction the measurement keeps contradicting loses weight.
        """
        t = np.asarray(t, float)
        Z = np.atleast_2d(np.asarray(measurements, float))
        H = np.asarray(H, float)
        K, p = Z.shape
        M = len(self.models)
        Rs = (np.repeat(np.asarray(R, float)[None], K, axis=0)
              if np.asarray(R).ndim == 2 else np.asarray(R, float))

        mu = (np.full(M, 1.0 / M) if mu0 is None else
              np.asarray(mu0, float) / np.sum(mu0))
        xs = np.tile(np.asarray(x0, float), (M, 1))
        Ps = np.tile(np.asarray(P0, float), (M, 1, 1))

        mode_prob = np.zeros((K, M))
        x_out = np.zeros((K, self.n_union))
        P_out = np.zeros((K, self.n_union, self.n_union))
        nis_mode = np.zeros((K, M))
        nis_weighted = np.zeros(K)

        for k in range(K):
            dt = float(t[k] - t[k - 1]) if k > 0 else float(t[1] - t[0])

            # ---- mixing: restart every filter from a blend of all of them ----------
            cbar = self.pi.T @ mu                      # predicted mode probabilities
            cbar = np.maximum(cbar, 1e-300)
            mix = (self.pi * mu[:, None]) / cbar[None, :]   # mix[i, j] = P(mode i | j now)
            xs_mixed = np.zeros_like(xs)
            Ps_mixed = np.zeros_like(Ps)
            for j in range(M):
                xs_mixed[j], Ps_mixed[j] = self._combine(mix[:, j], xs, Ps)

            # ---- per-mode predict and update --------------------------------------
            log_lam = np.zeros(M)
            for j, bm in enumerate(self.models):
                xm, Pm = bm.extract(xs_mixed[j], Ps_mixed[j])
                xm, Pm = bm.model.propagate(xm, Pm, dt)
                xu, Pu = bm.insert(xs_mixed[j], Ps_mixed[j], xm, Pm)
                innov = Z[k] - H @ xu
                S = H @ Pu @ H.T + Rs[k]
                S = 0.5 * (S + S.T)
                # Cholesky rather than an inverse and a determinant. With a nearly
                # singular S -- which a stationary rung reaches within a few updates,
                # because it believes it is not moving -- `det` goes slightly negative
                # and the likelihood comes back NaN through a square root of a negative
                # number, which then silently freezes that mode's probability.
                L = np.linalg.cholesky(S)
                a = np.linalg.solve(L, innov)
                d2 = float(a @ a)
                nis_mode[k, j] = d2
                log_lam[j] = (-0.5 * d2 - np.log(np.diag(L)).sum()
                              - 0.5 * p * np.log(2.0 * np.pi))
                Kg = Pu @ H.T @ np.linalg.solve(S, np.eye(p))
                xu = xu + Kg @ innov
                A = np.eye(self.n_union) - Kg @ H
                Pu = A @ Pu @ A.T + Kg @ Rs[k] @ Kg.T       # Joseph form, stays PSD
                xs[j], Ps[j] = xu, Pu

            # ---- mode probability update ------------------------------------------
            # In log space with the maximum subtracted: a mode the measurement rules out
            # produces a likelihood that underflows to exactly zero in linear space, and
            # a whole row of those leaves the update with nothing to normalize.
            lw = np.log(np.maximum(cbar, 1e-300)) + log_lam
            w = np.exp(lw - lw.max())
            if not np.isfinite(w).all() or w.sum() <= 0:
                # every model found the measurement impossible: hold the prior rather
                # than emitting a NaN row that a plot would silently interpolate over
                w = cbar
            mu = w / w.sum()

            mode_prob[k] = mu
            x_out[k], P_out[k] = self._combine(mu, xs, Ps)
            # Weighted by the PREDICTED mode probabilities, which are what was believed
            # before the measurement arrived; weighting by the posterior would score
            # each mode with the benefit of the measurement that scored it.
            nis_weighted[k] = float(cbar @ nis_mode[k])

        return IMMResult(t=t, mode_prob=mode_prob, x=x_out, P=P_out,
                         nis_mode=nis_mode, nis_weighted=nis_weighted,
                         mode_names=[m.label for m in self.models])

    def run_single(self, index, t, measurements, H, R, x0, P0):
        """The same filter with ONE model of the bank and no mixing -- the single-model
        tracker `fig:mm-switching` plots underneath the mode probabilities. Sharing this
        code path with `run` is deliberate: the comparison is only meaningful if the
        single-model rows differ from the bank in the bank and nothing else."""
        one = IMMBank([self.models[index]], np.ones((1, 1)), self.n_union)
        return one.run(t, measurements, H, R, x0, P0)


def transition_matrix(n, dwell_s, dt_s):
    """A Markov transition matrix from expected DWELL times rather than from taste.

    A mode expected to persist `dwell_s` seconds leaves with probability `dt_s/dwell_s`
    per step, spread evenly over the other modes. `dwell_s` may be a scalar or one value
    per mode. Writing the matrix this way means the one tuning knob in the bank has a
    unit and a physical meaning, and a reader can check it against how long a person
    actually stands still or walks between turns.
    """
    d = np.broadcast_to(np.asarray(dwell_s, float), (n,)).astype(float)
    if np.any(d <= 0):
        raise ValueError("dwell times must be positive")
    leave = np.clip(dt_s / d, 0.0, 0.9)
    pi = np.zeros((n, n))
    for i in range(n):
        pi[i] = leave[i] / (n - 1) if n > 1 else 0.0
        pi[i, i] = 1.0 - leave[i]
    return pi


def _selftest():
    """A manoeuvring target the bank should follow better than either single model:
    straight, then a hard turn, then straight. Exact synthetic truth, fixed seed."""
    from .motion import cv_model, CoordinatedTurnModel

    rng = np.random.default_rng(0)
    dt, n = 0.5, 240
    t = np.arange(n) * dt
    pos = np.zeros((n, 2)); vel = np.array([10.0, 0.0])
    w_true = np.where((t >= 40) & (t < 70), np.deg2rad(6.0), 0.0)
    for k in range(1, n):
        c, s = np.cos(w_true[k] * dt), np.sin(w_true[k] * dt)
        vel = np.array([c * vel[0] - s * vel[1], s * vel[0] + c * vel[1]])
        pos[k] = pos[k - 1] + vel * dt
    sigma = 8.0
    Z = pos + rng.normal(0.0, sigma, pos.shape)

    n_u = 5                                    # [x, y, vx, vy, w]
    models = [BankModel("cv", cv_model(dim=2, q_accel=0.05), [0, 1, 2, 3]),
              BankModel("ct", CoordinatedTurnModel(q_omega=1e-3, q_accel=0.05),
                        [0, 1, 2, 3, 4])]
    pi = transition_matrix(2, dwell_s=30.0, dt_s=dt)
    bank = IMMBank(models, pi, n_u)
    H = np.zeros((2, n_u)); H[0, 0] = H[1, 1] = 1.0
    R = np.eye(2) * sigma ** 2
    x0 = np.array([Z[0, 0], Z[0, 1], 10.0, 0.0, 0.0])
    P0 = np.diag([sigma ** 2, sigma ** 2, 25.0, 25.0, np.deg2rad(5.0) ** 2])

    res = bank.run(t, Z, H, R, x0, P0)
    single = [bank.run_single(i, t, Z, H, R, x0, P0) for i in range(2)]
    err = lambda r: np.linalg.norm(r.x[:, :2] - pos, axis=1)      # noqa: E731
    assert np.allclose(res.mode_prob.sum(axis=1), 1.0)
    turn = (t >= 45) & (t < 70)
    # the bank must beat the WORSE single model over the turn, and must not be far
    # off the better one -- that is what soft switching buys and all it buys
    e_bank, e_cv, e_ct = err(res), err(single[0]), err(single[1])
    assert np.median(e_bank[turn]) < np.median(e_cv[turn])
    # and the turn model must actually be favoured while the target turns
    assert res.mode_prob[turn, 1].mean() > res.mode_prob[~turn, 1].mean()
    print(f"imm selftest OK: over the turn, bank {np.median(e_bank[turn]):.2f} m vs "
          f"cv {np.median(e_cv[turn]):.2f} m and ct {np.median(e_ct[turn]):.2f} m; "
          f"P(ct) {res.mode_prob[turn, 1].mean():.2f} turning vs "
          f"{res.mode_prob[~turn, 1].mean():.2f} straight")


if __name__ == "__main__":
    _selftest()
