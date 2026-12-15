"""nvmt fixed-lag / batch MAP smoother over the Ch9 tightly-coupled state
(`sec:tc-methods`, `eq:tc-window`); the same solver serves Ch10's boot window
(`sec:cs-batch`), which is CH9-R12's "one solver, two homes".

WHAT THIS IS, AND WHAT IT DELIBERATELY IS NOT
---------------------------------------------
This is NOT a second estimator with its own model. It is a different MACHINE for
solving the problem `sim/tight.py` already states: the same 17-state vector, the same
process model, and -- this is the part that matters for the comparison to mean
anything -- literally the same measurement rows, obtained by calling
`TightlyCoupledEKF.pseudorange_row` / `.range_rate_row`. The same-diet rule is
enforced in code rather than promised in prose: there is exactly one `h` in this book
for a tightly-coupled pseudorange, and both arms call it.

The objective is `eq:tc-window`: over a window of epochs j = 0..W-1,

    argmin  || x_0 (-) x_0^prior ||^2_{Lambda_prior}
          + sum_j || x_{j+1} (-) f(x_j) ||^2_{Q_j^-1}
          + sum_j sum_k || rho_{k,j} - h_k(x_j) ||^2_{sigma_{k,j}^-2}

solved by Gauss-Newton on the SAME error-state parameterization the filter uses (local
body-frame attitude error, `_apply_dx`), so a solution here and a solution there are
the same object and may be differenced directly. That is what makes the falsifier
below a real test rather than a shape check.

THE DEGENERATION IDENTITY, WHICH IS THE POINT
---------------------------------------------
At W = 1 with a single Gauss-Newton iteration this reduces ALGEBRAICALLY to one
extended-Kalman update in information form:

    delta = (P^-1 + H^T R^-1 H)^-1 H^T R^-1 nu

which is the information form of the Kalman correction. So the filter is not a
different species; it is the W = 1 corner of this graph. Finite precision and the
declared numerical ridge are outside that algebraic identity: the strict regression
in `tests/test_smoother.py` must pass before the numerical implementation is called
equivalent. With k iterations at W = 1 it is an ITERATED EKF.

IMPORTANT, and it is a fairness condition rather than a detail: the shipped filter's
DEFAULT configuration is `sequential=True, relinearize_each=True`, which re-linearizes
each satellite row against the state the previous satellites already moved. That is a
different algorithm from one batch linearization, and the chapter says so
(`sec:tc-measurement`). The degeneration identity therefore holds against the filter
run in its BATCH form (`sequential=False`), or equivalently `relinearize_each=False`.
Comparing against the relinearizing default and calling the residual "solver
tolerance" would be quietly grading on a curve.

MARGINALIZATION, AND ITS TWO COSTS
-----------------------------------
When the window slides, the oldest node is not deleted -- deleting it would throw away
everything it knew. It is MARGINALIZED by Schur complement:

    Lambda' = Lambda_kk - Lambda_km Lambda_mm^-1 Lambda_mk
    eta'    = eta_k     - Lambda_km Lambda_mm^-1 eta_m

Two costs follow and both are real. (1) FILL-IN: every pair of states that were
connected to the marginalized node become connected to each other, so a sparse graph
densifies -- this is why `fig:tc-methods` panel (a) must actually draw those edges.
(2) The prior is anchored at the LINEARIZATION POINT the marginalization was performed
at, and no later iteration may move it. Re-linearizing a marginalized prior is the
standard way to make a sliding-window estimator inconsistent, so this code does not do
it, and `prior_anchor_state` records the point so a caller can check.

Zero new dependencies: NumPy, plus SciPy's banded Cholesky where it helps (both are
already required by `sim/`).
"""
from dataclasses import dataclass, field
from typing import Optional, Sequence
import time

import numpy as np

from .attitude import qmul, qnorm, rotmat, dq_from_omega
from .tight import (G_NED, RawEpoch, TightlyCoupledEKF, TightResult,
                    _IP, _IV, _ITH, _IBG, _IBA, _ICB, _ICD, _N_BASE, _skew)

__all__ = ["FixedLagSmoother", "SmootherResult", "boxminus_state", "state_floats"]


# --------------------------------------------------------------------------
# the window node: a linearization point, i.e. one full state at one epoch
# --------------------------------------------------------------------------
@dataclass
class Node:
    t: float
    p: np.ndarray
    v: np.ndarray
    q: np.ndarray
    bg: np.ndarray
    ba: np.ndarray
    clkb: float
    clkd: float
    ep: Optional[RawEpoch] = None       # raw satellite epoch attaching here (Ch9)
    fix: object = None                  # OR a loosely-coupled GpsFix (Ch6/Ch10)
    imu_i0: int = 0                     # IMU sample range that produced this node
    imu_i1: int = 0

    def copy(self):
        nd = Node(self.t, self.p.copy(), self.v.copy(), self.q.copy(),
                  self.bg.copy(), self.ba.copy(), float(self.clkb),
                  float(self.clkd), self.ep, self.fix, self.imu_i0, self.imu_i1)
        return nd


def boxminus_state(a: Node, b: Node, n_state: int) -> np.ndarray:
    """`a (-) b`: the error-state vector that `_apply_dx` would add to `b` to reach
    `a`, in the SAME parameterization the filter uses. The attitude part is the local
    (body, right-multiplicative) error, recovered from the small-angle form of
    `q_a = q_b (x) dq(dtheta)`; using any other convention here would make the
    W=1 falsifier fail for a reason that has nothing to do with either estimator."""
    dx = np.zeros(n_state)
    dx[_IP] = a.p - b.p
    dx[_IV] = a.v - b.v
    dq = qmul(np.array([b.q[0], -b.q[1], -b.q[2], -b.q[3]]), a.q)
    dq = dq if dq[0] >= 0 else -dq          # shortest rotation
    dx[_ITH] = 2.0 * dq[1:]
    dx[_IBG] = a.bg - b.bg
    dx[_IBA] = a.ba - b.ba
    dx[_ICB] = a.clkb - b.clkb
    dx[_ICD] = a.clkd - b.clkd
    return dx


def _apply_to_node(cfg: TightlyCoupledEKF, nd: Node, dx: np.ndarray) -> None:
    """In-place `nd <- nd (+) dx`, routed through the filter's own `_apply_dx` so the
    two estimators cannot drift apart on the retraction."""
    p, v, q, bg, ba, clkb, clkd, _, _ = cfg._apply_dx(
        dx, nd.p, nd.v, nd.q, nd.bg, nd.ba, nd.clkb, nd.clkd, np.zeros(3), 1.0)
    nd.p, nd.v, nd.q, nd.bg, nd.ba = p, v, q, bg, ba
    nd.clkb, nd.clkd = float(clkb), float(clkd)


def state_floats(n_state: int, n_nodes: int) -> int:
    """The ANALYTIC memory claim: how many float64 slots the estimator's live state
    occupies -- the nodes themselves plus the information matrix it must hold.

    This is the portable number and it is the one the chapter should quote. Peak
    resident bytes is a fact about CPython on one machine and is published beside it
    as `<arm>_peak_rss_mb`, never as the headline. Counting: `n_nodes` states of
    `n_state` floats, plus a symmetric (n_nodes*n_state)^2 information matrix. A
    filter is the n_nodes = 1 case and lands on n + n^2, which is exactly the state
    vector plus its covariance.
    """
    n = int(n_state) * int(n_nodes)
    return int(n + n * n)


# --------------------------------------------------------------------------
@dataclass
class SmootherResult:
    """Per-epoch estimates, plus the accounting the methods comparison needs."""
    epoch_t: np.ndarray
    pos: np.ndarray                     # (E,3) estimate AT each epoch, after solving
    vel: np.ndarray
    quat: np.ndarray
    clk: np.ndarray                     # (E,2)
    P_diag: np.ndarray                  # (E,n) marginal variance of the NEWEST node
    epoch_ms: np.ndarray                # (E,) wall time to absorb that epoch
    n_iters: np.ndarray                 # (E,) Gauss-Newton iterations actually run
    n_nodes: np.ndarray                 # (E,) window occupancy after the slide
    state_floats: int = 0
    n_relinearizations: int = 0
    prior_anchor_t: float = float("nan")
    # THE SMOOTHED OUTPUT, and it is the one a fixed-lag smoother actually produces.
    # `pos` above is the NEWEST node at each epoch -- which is the filtered estimate,
    # refined by nothing, because a node only benefits from later measurements while it
    # sits in the window. Scoring a smoother on its newest node compares the filter to
    # itself and hides the entire point of the method. These arrays hold each node's
    # FINAL value, taken as it is marginalized out (or at the end of the run), which is
    # available only after a delay of about one window -- and that latency is the price
    # the accuracy is bought with, published as `latency_s`.
    sm_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    sm_pos: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    sm_vel: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    sm_quat: np.ndarray = field(default_factory=lambda: np.zeros((0, 4)))
    sm_clk: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    sm_P_diag: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))
    latency_s: float = 0.0
    P_pv: Optional[np.ndarray] = None
    sm_P_pv: Optional[np.ndarray] = None
    # (K,3,3) attitude block of each finalized node's marginal, BODY axes, paired with
    # sm_quat: what `sim.heading.heading_variance` needs. sm_P_diag[:, 8] is body z.
    sm_P_att: np.ndarray = field(default_factory=lambda: np.zeros((0, 3, 3)))


@dataclass
class FixedLagSmoother:
    """Fixed-lag Gauss-Newton smoother over `eq:tc-window`.

    `window_s = None` means FULL BATCH (never marginalize): the accuracy ceiling, and
    explicitly not a real-time claim.

    `relin_threshold` implements the incremental arm. The iSAM2 IDEA -- do not
    re-linearize a variable whose estimate has barely moved -- measured in-house
    rather than by taking a GTSAM dependency; the Bayes-tree machinery itself is cited
    (`kaess2012isam2`) and not reimplemented. A threshold of 0 re-linearizes always,
    which is the plain fixed-lag arm.
    """
    cfg: TightlyCoupledEKF = field(default_factory=TightlyCoupledEKF)
    window_s: Optional[float] = 15.0
    max_iters: int = 3
    tol: float = 1e-7                   # max |dx| that ends the Gauss-Newton loop
    relin_threshold: float = 0.0
    ridge: float = 1e-9                 # numerical floor on the normal equations

    # ---------------- process factor ----------------
    def _propagate(self, nd: Node, t, gyr, acc, i0, i1):
        """Strapdown from `nd` over IMU samples [i0, i1), accumulating the linearized
        transition and process noise. This is `sim/tight.py`'s propagation loop, and it
        is repeated here rather than imported because the filter's version is fused
        into its run loop; the FQ construction itself IS imported (`cfg._FQ`), so the
        two share the model even though they do not share the loop.
        """
        cfg = self.cfg
        n = cfg.n_state
        p, v, q = nd.p.copy(), nd.v.copy(), nd.q.copy()
        bg, ba = nd.bg.copy(), nd.ba.copy()
        clkb, clkd = float(nd.clkb), float(nd.clkd)
        F_acc = np.eye(n)
        Q_acc = np.zeros((n, n))
        for i in range(i0, i1):
            dt = t[i] - t[i - 1] if i > 0 else (t[1] - t[0] if len(t) > 1 else 0.01)
            omega = gyr[i] - bg
            R = rotmat(q)
            f = acc[i] - ba
            a_nav = R @ f + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            clkb = clkb + clkd * dt
            F, Q = cfg._FQ(dt, R, f, omega)
            F_acc = F @ F_acc
            Q_acc = F @ Q_acc @ F.T + Q
        out = Node(t[i1 - 1] if i1 > i0 else nd.t, p, v, q, bg, ba, clkb, clkd)
        Q_acc = 0.5 * (Q_acc + Q_acc.T)
        return out, F_acc, Q_acc

    # ---------------- the normal equations ----------------
    def _build(self, nodes, links, prior, measurement_nodes=None, rows_out=None):
        """Assemble Lambda (information) and eta (information vector) for the window.

        Blocks, in the order `eq:tc-window` prints them:
          * the marginalization prior on node 0 (absent for the first window and for
            full batch);
          * one process factor per consecutive pair, residual `x_{j+1} (-) f(x_j)`
            with Jacobians (-F, +I) and weight Q^-1;
          * every satellite row at every node, weight 1/sigma^2.
        """
        cfg = self.cfg
        n = cfg.n_state
        W = len(nodes)
        Lam = np.zeros((W * n, W * n))
        eta = np.zeros(W * n)

        def blk(j):
            return slice(j * n, (j + 1) * n)

        if prior is not None:
            Lam_p, eta_p, anchor = prior
            # residual of the CURRENT node 0 against the anchor the prior was built at.
            # The prior may not be re-linearized (see the module docstring), so the
            # anchor is fixed and the residual carries the drift since.
            d0 = boxminus_state(nodes[0], anchor, n)
            Lam[blk(0), blk(0)] += Lam_p
            eta[blk(0)] += eta_p - Lam_p @ d0

        for j, (pred, F, Q) in enumerate(links):
            # r = x_{j+1} (-) pred, and pred is f(x_j) evaluated at the CURRENT x_j
            r = boxminus_state(nodes[j + 1], pred, n)
            try:
                Qi = np.linalg.inv(Q + np.eye(n) * self.ridge)
            except np.linalg.LinAlgError:
                Qi = np.linalg.pinv(Q)
            Qi = 0.5 * (Qi + Qi.T)
            # d r / d x_j = -F ; d r / d x_{j+1} = +I
            Lam[blk(j), blk(j)] += F.T @ Qi @ F
            Lam[blk(j), blk(j + 1)] += -F.T @ Qi
            Lam[blk(j + 1), blk(j)] += -Qi @ F
            Lam[blk(j + 1), blk(j + 1)] += Qi
            eta[blk(j)] += F.T @ Qi @ r
            eta[blk(j + 1)] += -Qi @ r

        for j, nd in enumerate(nodes):
            if measurement_nodes is not None and j not in measurement_nodes:
                continue
            if nd.fix is not None:
                # LOOSELY-COUPLED position (and optional velocity) factor. This is the
                # same residual `sim/tracker.py` uses, which is what lets ONE solver
                # serve both the tightly-coupled methods comparison (raw pseudoranges)
                # and Ch10's boot window on a real ULISS log, where all that exists is
                # the receiver's NAV-PVT solution.
                f = nd.fix
                std = np.asarray(f.pos_std, float)
                nu = np.asarray(f.pos_ned, float) - (nd.p + rotmat(nd.q) @ cfg.lever_arm)
                for ax in range(3):
                    h = np.zeros(n)
                    h[_IP.start + ax] = 1.0
                    w = 1.0 / max(float(std[ax]), 1e-6) ** 2
                    if rows_out is not None:rows_out.append((j,h.copy(),float(nu[ax]),w))
                    Lam[blk(j), blk(j)] += w * np.outer(h, h)
                    eta[blk(j)] += w * h * nu[ax]
                if getattr(f, "vel_ned", None) is not None:
                    vstd = np.asarray(f.vel_std, float) if f.vel_std is not None \
                        else np.full(3, 0.3)
                    nuv = np.asarray(f.vel_ned, float) - nd.v
                    for ax in range(3):
                        h = np.zeros(n)
                        h[_IV.start + ax] = 1.0
                        w = 1.0 / max(float(np.atleast_1d(vstd)[ax]), 1e-6) ** 2
                        if rows_out is not None:rows_out.append((j,h.copy(),float(nuv[ax]),w))
                        Lam[blk(j), blk(j)] += w * np.outer(h, h)
                        eta[blk(j)] += w * h * nuv[ax]
            if nd.ep is None:
                continue
            for sat in nd.ep.sats:
                h, pred = cfg.pseudorange_row(sat, nd.p, nd.q, nd.clkb,
                                              cfg.lever_arm, None)
                nu = float(sat.pseudorange_m) - pred
                w = 1.0 / float(sat.pr_std_m) ** 2
                if rows_out is not None:rows_out.append((j,h.copy(),nu,w))
                Lam[blk(j), blk(j)] += w * np.outer(h, h)
                eta[blk(j)] += w * h * nu
                if cfg.use_doppler and sat.range_rate_ms is not None:
                    hv, predv = cfg.range_rate_row(sat, nd.p, nd.v, nd.q, nd.clkd,
                                                   cfg.lever_arm)
                    rr_std = sat.rr_std_ms if sat.rr_std_ms is not None else 0.3
                    nv = float(sat.range_rate_ms) - predv
                    wv = 1.0 / float(rr_std) ** 2
                    if rows_out is not None:rows_out.append((j,hv.copy(),nv,wv))
                    Lam[blk(j), blk(j)] += wv * np.outer(hv, hv)
                    eta[blk(j)] += wv * hv * nv
        return Lam, eta

    def _startup_posterior(self,P0,F,Q,rows):
        """Same first centered two-node quadratic, evaluated in covariance space.

        The process ridge and outer normal-equation ridge BOTH remain present.
        This route is only used for the first accepted linearization when one
        iteration was requested; moved anchors/later iterations use the usual path.
        `rows` are captured from _build, so no sensor is re-evaluated here.
        """
        n=len(P0);I=np.eye(2*n)
        C=np.block([[P0,P0@F.T],[F@P0,F@P0@F.T+Q+self.ridge*np.eye(n)]])
        Cb=np.linalg.solve(I+self.ridge*C,C) if self.ridge else C
        Cb=0.5*(Cb+Cb.T)
        if not rows:
            return np.zeros(2*n),Cb
        H=np.zeros((len(rows),2*n));nu=np.empty(len(rows));R=np.zeros((len(rows),len(rows)))
        for i,(j,h,innov,w) in enumerate(rows):
            H[i,j*n:(j+1)*n]=h;nu[i]=innov;R[i,i]=1./w
        S=H@Cb@H.T+R
        K=np.linalg.solve(S,(Cb@H.T).T).T
        A=I-K@H
        post=A@Cb@A.T+K@R@K.T
        return K@nu,0.5*(post+post.T)

    def _solve(self, Lam, eta):
        n = Lam.shape[0]
        A = Lam + np.eye(n) * self.ridge
        try:
            return np.linalg.solve(A, eta)
        except np.linalg.LinAlgError:
            return np.linalg.lstsq(A, eta, rcond=None)[0]

    # ---------------- marginalization ----------------
    def _marginal_prior(self, nd0, nd1, link, prior, complete_posterior=None):
        """Marginalize node 0 out and return the prior it leaves on node 1.

        `complete_posterior` is used only when the ENTIRE old graph retires; it is
        that graph's last own-node marginal and all old factors leave with it.
        The restricted-factor rules below apply when old nodes/factors remain.

        THE FACTOR SET MATTERS AND GETTING IT WRONG IS SILENT. Only the factors that
        TOUCH node 0 may enter this computation: the incoming prior, node 0's own
        measurement rows, and the process link 0->1. Node 1's own measurements must NOT
        be here -- they are rebuilt from scratch on every window assembly, so including
        them would fold them into the prior and then add them a second time next epoch.
        Double-counting a measurement makes the estimator over-confident and the error
        it produces looks exactly like a mis-tuned R, which is why this is worth a
        paragraph instead of a line. (Found by the W=1 falsifier at 7.6 m.)

        NUMERICS, AND THE FALSIFIER FOUND THIS TOO. The textbook route is to form the
        two-node information matrix and Schur-complement node 0 out, which needs the
        process factor's weight `Q^-1`. The ACCUMULATED `Q` over a one-second segment
        spans about fourteen orders of magnitude (its position block is driven only
        indirectly, through velocity, while its bias blocks are ~1e-10), so inverting
        it and then inverting the resulting information matrix loses roughly four
        digits -- which showed up as a stubborn ~3e-4 m floor between the two arms that
        did NOT shrink when the updates were made smaller, i.e. was not the
        second-order relinearization term it looked like.

        The identical operation in COVARIANCE space is `P1 = F P0 F' + Q`, which is
        the ordinary Kalman prediction, needs no inverse of Q at all, and is what makes
        the W=1 identity exact rather than approximate. Both forms are the same Schur
        complement; only one of them is numerically usable here, and
        `tests/test_smoother.py` pins that they agree where conditioning permits.
        """
        cfg = self.cfg
        n = cfg.n_state
        # node 0's posterior: its incoming prior plus its OWN measurement rows. Node 1's
        # rows are excluded (see above) and are rebuilt on every window assembly.
        if complete_posterior is None:
            Lam0, eta0 = self._build([nd0], [], prior, measurement_nodes=(0,))
            P0 = self._inv_spd(Lam0)
            d0 = P0 @ eta0
        else:
            # This boundary marginal summarizes a completely retiring old graph.
            # Its saved mean and accepted covariance already are the posterior;
            # rebuilding its nonlinear rows would silently perform another update.
            P0 = complete_posterior
            d0 = np.zeros(n)
        # The node's joint-window mean need not equal the local factor-set mean:
        # future measurements may already have moved it. Keep the positive local
        # information correction because _build solves Lam*delta=eta. Zeroing it
        # feeds that future-informed mean into the successor prior, then counts the
        # same future factors again when the remaining window is rebuilt.
        pred, F, Q = link
        # propagate the posterior through the SAME linearized process model the factor
        # carries, which is what the Schur complement of that factor computes.
        P1 = F @ P0 @ F.T + Q
        P1 = 0.5 * (P1 + P1.T)
        Lam1 = self._inv_spd(P1)
        # the mean offset rides along; the anchor is nd1's current point, and the
        # residual of the process factor at that point is (nd1 (-) pred).
        d1 = F @ d0 - boxminus_state(nd1, pred, n)
        return Lam1, Lam1 @ d1, nd1.copy()

    @staticmethod
    def _inv_spd(A):
        """Inverse of a symmetric positive-definite matrix via Cholesky, falling back
        to a pseudo-inverse. Cholesky rather than `inv` because these matrices are
        ill-conditioned by construction and `inv` on a general matrix throws away the
        symmetry that keeps the factorization stable."""
        A = 0.5 * (np.asarray(A, float) + np.asarray(A, float).T)
        try:
            L = np.linalg.cholesky(A)
            I = np.eye(A.shape[0])
            Li = np.linalg.solve(L, I)
            out = Li.T @ Li
            return 0.5 * (out + out.T)
        except np.linalg.LinAlgError:
            out = np.linalg.pinv(A)
            return 0.5 * (out + out.T)

    def _marginalize_schur(self, Lam, eta, n, anchor):
        """The TEXTBOOK Schur complement, kept because it is the form `eq:tc-window`'s
        prose describes and because `tests/test_smoother.py` checks that it agrees with
        the covariance-form `_marginal_prior` where conditioning permits. It is NOT the
        production path: see the numerics note in `_marginal_prior`.

        A STRUCTURAL FINDING WORTH REPORTING, because it contradicts a figure spec.
        `Lam_km Lam_mm^-1 Lam_mk` is dense over everything the dropped node touched --
        but in THIS problem the dropped node touches only its own (unary) measurement
        rows and the single process factor to its successor. A satellite-and-inertial
        window is a CHAIN, so marginalizing its oldest node creates NO new edges: the
        Schur term lands entirely on the successor's own block. Fill-in is real in
        graphs where a node touches many others (landmarks, loop closures); it is not
        real here. `fig:tc-methods` panel (a) asks for "the FILL-IN EDGES ACTUALLY
        DRAWN" and on this graph there are none to draw -- flagged to Kalman and Fig
        rather than drawn anyway.
        """
        m = slice(0, n)
        k = slice(n, Lam.shape[0])
        Lmm = Lam[m, m] + np.eye(n) * self.ridge
        try:
            Lmm_inv = np.linalg.inv(Lmm)
        except np.linalg.LinAlgError:
            Lmm_inv = np.linalg.pinv(Lmm)
        Lkm = Lam[k, m]
        Lam_new = Lam[k, k] - Lkm @ Lmm_inv @ Lam[m, k]
        eta_new = eta[k] - Lkm @ Lmm_inv @ eta[m]
        Lam_new = 0.5 * (Lam_new + Lam_new.T)
        # only the block on the (new) node 0 survives as a PRIOR; the rest of the
        # window is rebuilt from its own factors next epoch, so keeping the whole
        # marginal here would double-count them.
        return Lam_new[0:n, 0:n], eta_new[0:n], anchor

    # ---------------- the run ----------------
    def run(self, t, gyr, acc, epochs: Sequence[RawEpoch], q0, p0=None, v0=None,
            bg0=None, ba0=None, clk0=(0.0, 0.0), P0=None, fixes=None,
            retain_pv_covariance=False):
        """`epochs` are raw satellite epochs (Ch9). `fixes` are loosely-coupled
        `sim.tracker.GpsFix` objects (Ch6/Ch10); pass one or the other. Both build a
        node per measurement time, so the window machinery is identical either way."""
        cfg = self.cfg
        n = cfg.n_state
        t = np.asarray(t, float)
        gyr = np.asarray(gyr, float)
        acc = np.asarray(acc, float)
        if fixes:
            # a loosely-coupled run: each fix becomes a node, carrying the position
            # residual instead of a satellite list.
            epochs = sorted(fixes, key=lambda f: f.t)
            _is_fix = True
        else:
            epochs = sorted(epochs or [], key=lambda e: e.t)
            _is_fix = False

        nd0 = Node(float(t[0]),
                   np.zeros(3) if p0 is None else np.asarray(p0, float).copy(),
                   np.zeros(3) if v0 is None else np.asarray(v0, float).copy(),
                   qnorm(np.asarray(q0, float)),
                   np.zeros(3) if bg0 is None else np.asarray(bg0, float).copy(),
                   np.zeros(3) if ba0 is None else np.asarray(ba0, float).copy(),
                   float(clk0[0]), float(clk0[1]))
        P0m = cfg.P0() if P0 is None else np.asarray(P0, float)
        # the initial prior is the initial covariance, in information form, anchored
        # at the initial state -- the same object the filter starts from.
        prior = (np.linalg.inv(P0m), np.zeros(n), nd0.copy())

        nodes = [nd0]
        links = []                       # links[j] = (pred, F, Q) between j and j+1
        # -1 so the FIRST segment is range(0, i1): the filter propagates once before it
        # processes its first epoch, and a smoother that skips that step starts from a
        # different place than the arm it is being compared against.
        i_imu = -1
        out_t, out_p, out_v, out_q, out_c, out_P = [], [], [], [], [], []
        out_ms, out_it, out_nn = [], [], []
        n_relin = 0
        max_nodes = 1
        sm_t, sm_p, sm_v, sm_q, sm_c, sm_P = [], [], [], [], [], []
        sm_Patt = []

        out_Ppv = [] if retain_pv_covariance else None
        sm_Ppv = [] if retain_pv_covariance else None
        # Before the first solve only the initial prior has been assimilated. Later
        # `cov` is the previous solved window's joint covariance, matching the means
        # that can be retired BEFORE this epoch's new observation is solved.
        cov = P0m

        def _retire(nd, marginal):
            """Record this node's own marginal at its finalized mean's information epoch.

            This is not the successor prior. Future evidence already assimilated
            while the node lived is included; the just-arrived unsolved epoch is not.
            """
            sm_t.append(nd.t); sm_p.append(nd.p.copy()); sm_v.append(nd.v.copy())
            sm_q.append(nd.q.copy()); sm_c.append([nd.clkb, nd.clkd])
            sm_P.append(np.clip(np.diag(marginal), 0.0, None))
            sm_Patt.append(marginal[6:9, 6:9].copy())
            if sm_Ppv is not None:
                sm_Ppv.append(marginal[:6,:6].copy())

        for ep in epochs:
            t_start = time.perf_counter()
            i1 = int(np.searchsorted(t, ep.t, side="right"))
            i1 = max(i1, i_imu + 1)
            i1 = min(i1, len(t))
            seg = (i_imu + 1, i1)
            pred, F, Q = self._propagate(nodes[-1], t, gyr, acc, *seg)
            i_imu = i1 - 1
            new = pred.copy()
            new.t = float(ep.t)
            if _is_fix:
                new.fix = ep
            else:
                new.ep = ep
            # the IMU span that produced this node, stored so a later Gauss-Newton
            # iteration can re-propagate the SAME samples from a moved linearization
            # point. Without it the process factors keep their first-iteration
            # predictions and the solver silently stops being Gauss-Newton.
            new.imu_i0, new.imu_i1 = seg
            nodes.append(new)
            links.append((pred, F, Q))

            # SLIDE BEFORE SOLVING. This is not a stylistic choice: the filter is the
            # W=1 corner of this graph only if the window holds exactly ONE node when
            # the solve happens. Slide afterwards and W=1 still has two nodes in the
            # window, so the new measurement moves the PREVIOUS state too -- which is a
            # two-node smoother, not a filter, and the degeneration identity fails by a
            # small, plausible-looking margin (0.035 m when I got this wrong; the
            # falsifier is what found it). `_marginal_prior` restricts the factor set,
            # so sliding early cannot double-count.
            if self.window_s is not None:
                n_retire = 0
                while (n_retire < len(nodes)-1
                       and nodes[-1].t-nodes[n_retire].t > self.window_s):
                    n_retire += 1
                if n_retire == len(nodes)-1:
                    # Only unary observations and consecutive Markov links exist
                    # in this graph. If EVERY old node leaves, its last marginal
                    # summarizes all old evidence; no old factor will be rebuilt.
                    # Use the appended last->new link once, not a sequence of
                    # freshly relinearized eliminations of an already solved graph.
                    for j,nd in enumerate(nodes[:-1]):
                        sl=slice(j*n,(j+1)*n)
                        _retire(nd,cov[sl,sl])
                    prior=self._marginal_prior(
                        nodes[-2],nodes[-1],links[-1],prior,
                        complete_posterior=cov[-n:,-n:])
                    nodes=nodes[-1:]
                    links=[]
                    n_retire=0
                for retired_from_previous in range(n_retire):
                    # Stable indices into the previous solved window even if one
                    # arrival retires several nodes. The new node has not been solved.
                    sl = slice(retired_from_previous*n,(retired_from_previous+1)*n)
                    _retire(nodes[0], cov[sl,sl])
                    prior = self._marginal_prior(
                        nodes[0], nodes[1], links[0], prior)
                    nodes.pop(0)
                    links.pop(0)

            # Gauss-Newton. The incremental arm skips the whole solve when the previous
            # epoch's correction was already below threshold -- that is the iSAM2 idea
            # (do not re-linearize what has not moved), measured rather than assumed.
            iters = 0
            startup_cov=None
            for _ in range(self.max_iters):
                centered_startup=(not out_t and len(nodes)==2 and iters==0 and self.max_iters==1)
                rows=[] if centered_startup else None
                Lam, eta = self._build(nodes, links, prior,rows_out=rows)
                if centered_startup:
                    _,F0,Q0=links[0]
                    dx,startup_cov=self._startup_posterior(P0m,F0,Q0,rows)
                else:
                    dx = self._solve(Lam, eta)
                iters += 1
                step = float(np.max(np.abs(dx))) if dx.size else 0.0
                for j, nd in enumerate(nodes):
                    _apply_to_node(cfg, nd, dx[j * n:(j + 1) * n])
                n_relin += 1
                if step < max(self.tol, self.relin_threshold):
                    break
                # re-propagate the window's predictions at the MOVED linearization
                # point. Skipping this leaves the process factors pinned to their
                # first-iteration predictions, which silently stops being Gauss-Newton
                # and converges to the wrong thing.
                for j in range(len(links)):
                    nxt = nodes[j + 1]
                    if nxt.imu_i1 > nxt.imu_i0:
                        links[j] = self._propagate(nodes[j], t, gyr, acc,
                                                   nxt.imu_i0, nxt.imu_i1)

            # Retain the joint quadratic that actually produced the last accepted
            # update, in the reference batch EKF's existing correction convention.
            # This includes a coincident-timestamp two-node startup. Rebuilding
            # after correction would report a different nonlinear factor system.
            try:
                cov = startup_cov if startup_cov is not None else np.linalg.inv(Lam + np.eye(Lam.shape[0]) * self.ridge)
            except np.linalg.LinAlgError:
                cov = np.linalg.pinv(Lam)
            last = slice((len(nodes) - 1) * n, len(nodes) * n)
            out_P.append(np.clip(np.diag(cov[last, last]), 0.0, None))
            if out_Ppv is not None:
                out_Ppv.append(cov[last,last][:6,:6].copy())
            nd = nodes[-1]
            out_t.append(nd.t); out_p.append(nd.p.copy()); out_v.append(nd.v.copy())
            out_q.append(nd.q.copy()); out_c.append([nd.clkb, nd.clkd])
            out_ms.append((time.perf_counter() - t_start) * 1e3)
            out_it.append(iters); out_nn.append(len(nodes))
            max_nodes = max(max_nodes, len(nodes))

        # flush whatever is still in the window: those nodes are as refined as they
        # will ever get, so they belong in the smoothed output too.
        cov_all = cov
        for j, nd in enumerate(nodes):
            sl = slice(j * n, (j + 1) * n)
            _retire(nd,cov_all[sl,sl])
        o = np.argsort(np.asarray(sm_t, float))

        return SmootherResult(
            epoch_t=np.asarray(out_t, float),
            pos=np.asarray(out_p, float), vel=np.asarray(out_v, float),
            quat=np.asarray(out_q, float), clk=np.asarray(out_c, float),
            P_diag=np.asarray(out_P, float), epoch_ms=np.asarray(out_ms, float),
            n_iters=np.asarray(out_it, float), n_nodes=np.asarray(out_nn, float),
            state_floats=state_floats(n, max_nodes),
            n_relinearizations=n_relin,
            prior_anchor_t=float(prior[2].t) if prior is not None else float("nan"),
            sm_t=np.asarray(sm_t, float)[o],
            sm_pos=np.asarray(sm_p, float)[o],
            sm_vel=np.asarray(sm_v, float)[o],
            sm_quat=np.asarray(sm_q, float)[o],
            sm_clk=np.asarray(sm_c, float)[o],
            sm_P_diag=np.asarray(sm_P, float)[o],
            P_pv=np.asarray(out_Ppv) if out_Ppv is not None else None,
            sm_P_pv=np.asarray(sm_Ppv)[o] if sm_Ppv is not None else None,
            sm_P_att=np.asarray(sm_Patt, float).reshape(-1, 3, 3)[o],
            latency_s=float(self.window_s) if self.window_s is not None else float("inf"),
        )
