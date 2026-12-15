"""The filter extension point, living OUTSIDE `sim/tracker.py` on purpose.

WHY THIS FILE EXISTS, AND WHY IT IS NOT AN EDIT TO `sim.tracker`
---------------------------------------------------------------
`book/code/sim/tracker.py` is a PINNED ARTIFACT of a frozen scientific record.
Chapter 13's cycle `w1-001` carries an evaluation manifest
(`ch13/cycles/w1-001/06_gate_full_marginal_v2.json`) that stores its SHA256, and
`ch12/case/evaluation_cache.identity()` folds the same hash into the key of every
one of the 1582 cached scores behind Chapters 12 and 13. So ANY edit to that
file, however additive and however behaviour-neutral, does two things: it fails
`python3 book/code/ch13/ch13/13_loop_cycle.py --check` and blocks the book build,
and it invalidates every cached score so that re-pinning means recomputing all of
them and re-emitting frozen records.

Measured, not assumed: with `sim/tracker.py` at its pinned content the check
reports "34 copies still match their sources on disk"; with a one-parameter
additive edit it raises `revised evaluation manifest changed`.

Paying that price to add a hook for ONE chapter is the wrong trade. So the hook
lives here, in the chapter's own package, as a subclass.

THE COST OF THIS CHOICE, STATED PLAINLY
---------------------------------------
`PriorInjectingEKF.run` is a COPY of `LooselyCoupledEKF.run` with one block
inserted. A copied loop is a DRY defect and this book has been bitten by DRY
copies twice. What makes it survivable is that the copy is GUARDED rather than
trusted: `tests/test_prediction.py` runs the parent and this subclass on the same
synthetic scenario and asserts the outputs are BIT-IDENTICAL, array by array,
whenever no hook is installed. If the parent's loop changes and this copy does
not, that test fails loudly and immediately, which is exactly the failure mode a
silent divergence does not have.

If Maestro ever authorises re-pinning the Chapter 13 manifest, this file should
collapse back into a `prior_hook=` parameter on the parent and the subclass should
be deleted. The public API here is deliberately identical to what that parameter
would be, so the migration is a delete.

WHAT A PRIOR IS
---------------
An externally supplied prior on the platform's CURRENT state, entering exactly
like `eq:ot-measurement` with its own R. It is logged SEPARATELY from the fixes,
because calling a forecast a fix in the log is how an arm's information diet goes
missing. And it gets no exemption from the correlation question: a forecast
conditioned on this filter's own posterior is correlated with the state it
corrects, which is `sec:mp-prior`'s hazard and is not resolved by any dataclass
here. See `prediction.integration`.
"""
from dataclasses import dataclass, field, fields
from typing import Optional

import numpy as np

from sim import tracker as T
# The parent's own helpers, imported rather than re-prefixed one call at a time.
# Importing them by name is also the cheapest possible drift alarm: if any of
# these disappears from `sim.tracker`, this module fails at IMPORT, not halfway
# through a filter run.
from sim.tracker import (G_NED, TrackResult, _IBA, _IBG, _IP, _ITH, _IV,
                         _reset_current_covariance, _skew,
                         cloned_increment_update, dq_from_omega, qmul, qnorm,
                         rotmat)


@dataclass(frozen=True)
class FilterView:
    """A read-only snapshot of the filter at one epoch, handed to a `prior_hook`.

    It exists so an external predictor (`ch:motion-prediction`) can be asked for a
    forecast using exactly what the filter holds at that instant and nothing else.
    The arrays are copies: a hook is a consumer of the filter's state, not a
    second author of it.
    """
    t: float
    pos: np.ndarray                       # (3,) NED position
    vel: np.ndarray                       # (3,) NED velocity
    quat: np.ndarray                      # (4,) scalar-first, body->NED
    bias_g: np.ndarray                    # (3,)
    bias_a: np.ndarray                    # (3,)
    P: np.ndarray                         # (15,15) error-state covariance


@dataclass
class StatePrior:
    """One prior packet: a measurement of position or velocity, with its own R.

    This is the packet form of `sec:mp-prior`'s wiring. A motion forecast made at
    some earlier anchor, evaluated at this epoch, offered to the filter as a
    pseudo-measurement. The filter does not know or care where it came from, which
    is the point: the machinery being reused is the machinery the reader already
    has.

    HAZARD, and it is not resolved by this dataclass. A forecast conditioned on
    this filter's own posterior is CORRELATED with the state it is being used to
    correct, and a Kalman update assumes it is not. The reported covariance then
    shrinks while the true error does not. This is a different correlation from
    the one stochastic cloning solves (`sec:mm-cloning`), which is between two
    epochs the filter itself holds.
    """
    t: float
    z: np.ndarray                         # (3,) NED measurement
    R: np.ndarray                         # (3,3) its covariance
    kind: str = "position"                # 'position' or 'velocity'
    gate_chi2: Optional[float] = None     # None disables the gate for this packet
    label: str = "prior"
    # GATING-ONLY packets (`apply=False`) are tested against the gate and then
    # DISCARDED. The arm that uses them changes what is ACCEPTED without changing
    # what is BELIEVED, which is the cleanest demonstration in the chapter that
    # those are two different acts -- and it makes the identity explicit: a run of
    # gating-only packets is bit-identical to the same run with no hook at all, so
    # its value is the acceptance statistics rather than the trajectory. The
    # stronger form, replacing the GNSS gate centre with the forecast, is Option B
    # and MP-R4.5 ruled it prose plus literature, not built.
    apply: bool = True


@dataclass
class PriorTrackResult(TrackResult):
    """`TrackResult` plus the prior log. Separate from the parent's dataclass for
    the same reason the loop is: the parent's file may not change.

    Empty arrays unless a hook was installed, so an arm that runs without one is
    indistinguishable from a parent run in its result object as well as in its
    numbers."""
    prior_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    prior_innov: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    prior_d2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    prior_kind: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=object))
    prior_label: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=object))
    prior_applied: int = 0
    prior_rejected: int = 0
    prior_gated_only: int = 0

    @classmethod
    def from_parent(cls, base: TrackResult, **extra):
        """Widen a parent result without retyping its field list, so a new field on
        `TrackResult` arrives here automatically instead of being silently dropped."""
        return cls(**{f.name: getattr(base, f.name) for f in fields(TrackResult)},
                   **extra)


@dataclass
class PriorInjectingEKF(T.LooselyCoupledEKF):
    """The Chapter 6 / Chapter 8 filter, plus one optional per-epoch hook.

    `prior_hook` is a callable `(FilterView) -> iterable of StatePrior`, consulted
    once per epoch AFTER that epoch's fixes and BEFORE any cloning window closes.
    Returning None or an empty sequence is free. A prior enters through the
    parent's own `_apply`, so an open clone's cross-covariance is honoured and the
    arithmetic is the same arithmetic every other update uses.

    With `prior_hook=None` this is the parent, bit for bit. That is a test, not a
    claim.
    """

    def run(self, t, gyr, acc, fixes, q0, p0=None, v0=None, bg0=None, ba0=None,
            increments=None, retain_pv_covariance=False, prior_hook=None):
        """`increments` optionally feeds learned (or any) window displacement
        measurements through stochastic cloning (`sec:mm-integration`). Each entry is
        a `WindowIncrement`. The bookkeeping the cloning needs is small but must be
        right: at the window start the live covariance is snapshotted as the clone and
        the cross-covariance is initialised to it; every propagation step advances the
        cross-covariance by F (the clone itself does not move); every intervening
        measurement update multiplies it by the same (I - KH); and at the window end
        the increment is applied against the pair. Dropping any of those steps turns
        the cross-covariance into zero, which is the over-confidence failure this
        machinery exists to avoid."""
        t = np.asarray(t, float)
        gyr = np.asarray(gyr, float); acc = np.asarray(acc, float)
        n = len(t)
        q = qnorm(np.asarray(q0, float))
        p = np.zeros(3) if p0 is None else np.asarray(p0, float).copy()
        v = np.zeros(3) if v0 is None else np.asarray(v0, float).copy()
        bg = np.zeros(3) if bg0 is None else np.asarray(bg0, float).copy()
        ba = np.zeros(3) if ba0 is None else np.asarray(ba0, float).copy()
        P = np.diag([self.P0_pos]*3 + [self.P0_vel]*3
                    + [self.P0_att, self.P0_att, self.P0_heading]
                    + [self.P0_bg]*3 + [self.P0_ba]*3).astype(float)

        fixes = sorted(fixes, key=lambda f: f.t)
        fi = 0
        incs = sorted(increments or [], key=lambda w: w.t_start)
        ii = 0
        clone = None          # (p_i, P_clone, P_cross, increment) while a window is open
        inc_innov = []; inc_d2 = []; inc_t = []; inc_applied = 0; inc_rejected = 0
        pos = np.zeros((n, 3)); vel = np.zeros((n, 3)); quat = np.zeros((n, 4))
        bgs = np.zeros((n, 3)); bas = np.zeros((n, 3)); Pdiag = np.zeros((n, 15))
        Ppv = np.empty((n, 6, 6)) if retain_pv_covariance else None
        fix_t = []; nis_list = []; innov_list = []; rejected = []
        innov_vec_list = []; S_list = []; dpos_list = []
        pr_t = []; pr_innov = []; pr_d2 = []; pr_kind = []; pr_label = []
        pr_applied = 0; pr_rejected = 0; pr_gated_only = 0

        for i in range(n):
            dt = t[i] - t[i-1] if i > 0 else (t[1] - t[0] if n > 1 else 0.01)
            # ---- nominal propagation (strapdown) ----
            omega = gyr[i] - bg
            R = rotmat(q)
            a_nav = R @ (acc[i] - ba) + G_NED
            p = p + v * dt + 0.5 * a_nav * dt * dt
            v = v + a_nav * dt
            q = qnorm(qmul(q, dq_from_omega(omega, dt)))
            # ---- error-state covariance propagation ----
            F = np.eye(15)
            F[_IP, _IV] = np.eye(3) * dt
            F[_IV, _ITH] = -R @ _skew(acc[i] - ba) * dt
            F[_IV, _IBA] = -R * dt
            F[_ITH, _ITH] = np.eye(3) - _skew(omega) * dt
            F[_ITH, _IBG] = -np.eye(3) * dt
            Q = np.zeros((15, 15))
            Q[_IV, _IV] = np.eye(3) * self.accel_vrw**2 * dt
            Q[_ITH, _ITH] = np.eye(3) * self.gyro_arw**2 * dt
            Q[_IBG, _IBG] = np.eye(3) * self.gyro_bias_rw**2 * dt
            Q[_IBA, _IBA] = np.eye(3) * self.accel_bias_rw**2 * dt
            P = F @ P @ F.T + Q
            if clone is not None:
                clone[2] = F @ clone[2]           # cross-covariance advances by F only
            # ---- GPS updates whose timestamp has arrived ----
            while fi < len(fixes) and fixes[fi].t <= t[i] + 1e-9:
                fix = fixes[fi]; fi += 1
                p_before = p.copy()
                p, v, q, bg, ba, P, d2, innm, rej, innv, Sm = self._update(fix, p, v, q, bg, ba, P, clone)
                fix_t.append(fix.t); nis_list.append(d2)
                innov_list.append(innm); rejected.append(rej)
                innov_vec_list.append(innv); S_list.append(Sm); dpos_list.append(p - p_before)
            # ===== THE ONLY DIVERGENCE FROM THE PARENT'S LOOP =====
            # Consulted after this epoch's fixes and before a window closes. With
            # `prior_hook=None` this branch is not taken and the loop is the
            # parent's, which is what the bit-identity test asserts.
            if prior_hook is not None:
                view = FilterView(t=float(t[i]), pos=p.copy(), vel=v.copy(),
                                  quat=q.copy(), bias_g=bg.copy(), bias_a=ba.copy(),
                                  P=P.copy())
                for pr in (prior_hook(view) or ()):
                    H = np.zeros((3, 15))
                    if pr.kind == "position":
                        H[:, _IP] = np.eye(3); h_pred = p
                    elif pr.kind == "velocity":
                        H[:, _IV] = np.eye(3); h_pred = v
                    else:
                        raise ValueError(f"unknown StatePrior kind {pr.kind!r}; "
                                         "a prior is on position or velocity")
                    Rp = np.asarray(pr.R, float)
                    innov_p = np.asarray(pr.z, float) - h_pred
                    Sp = H @ P @ H.T + Rp
                    d2p = float(innov_p @ np.linalg.solve(Sp, innov_p))
                    pr_t.append(float(t[i])); pr_innov.append(innov_p.copy())
                    pr_d2.append(d2p); pr_kind.append(pr.kind)
                    pr_label.append(pr.label)
                    if pr.gate_chi2 is not None and d2p > pr.gate_chi2:
                        pr_rejected += 1
                        continue
                    if not getattr(pr, "apply", True):
                        # passed the gate, deliberately not believed
                        pr_gated_only += 1
                        continue
                    p, v, q, bg, ba, P = self._apply(H, Sp, innov_p, p, v, q,
                                                     bg, ba, P, clone)
                    pr_applied += 1
            # ===== END OF THE DIVERGENCE =====
            # ---- close an open window and apply its increment ----
            if clone is not None and t[i] >= clone[3].t_end:
                p_i, P_clone, P_cross, inc, C_b_n_i = clone
                # Historical nominal attitude is maintained with its error chart.
                # This packet's fixed supplied C_w_n has zero attitude derivative;
                # the uncertain-anchor analytical helper is a different model.
                dx, P_new, innov, S, d2 = cloned_increment_update(
                    p, p_i, P, P_cross, P_clone, inc.C_w_n, inc.z_m, inc.R_m,
                    C_b_n_i)
                inc_innov.append(innov); inc_d2.append(d2); inc_t.append(float(t[i]))
                if inc.gate_chi2 is None or d2 <= inc.gate_chi2:
                    p = p + dx[_IP]; v = v + dx[_IV]
                    q = qnorm(qmul(q, np.concatenate([[1.0], 0.5 * dx[_ITH]])))
                    bg = bg + dx[_IBG]; ba = ba + dx[_IBA]
                    P = _reset_current_covariance(P_new, dx)
                    inc_applied += 1
                else:
                    inc_rejected += 1
                clone = None
            # ---- open a clone if a window starts here ----
            # AFTER the close above, in the SAME step: back-to-back windows share an
            # instant, and if the opening check runs first a closing step can never
            # also be an opening step, so every window after the first starts one
            # sample late and its predicted displacement is short by one sample. One
            # sample in a hundred is a percent of the window, which lands straight in
            # the increment residual (`sim/tight.py` carries the same ordering and the
            # same comment; there it biased a scale state by twenty sigma).
            if clone is None and incs:
                # skip any window whose end has already passed (nothing to measure)
                while ii < len(incs) and incs[ii].t_end <= t[i]:
                    ii += 1
                if ii < len(incs) and incs[ii].t_start <= t[i]:
                    clone = [p.copy(), P.copy(), P.copy(), incs[ii], rotmat(q)]
                    ii += 1
            pos[i] = p; vel[i] = v; quat[i] = q; bgs[i] = bg; bas[i] = ba
            Pdiag[i] = np.diag(P)
            if Ppv is not None:
                Ppv[i] = P[:6, :6].copy()

        base = TrackResult(
            t=t, pos=pos, vel=vel, quat=quat, bias_g=bgs, bias_a=bas, P_diag=Pdiag,
            fix_t=np.array(fix_t), nis=np.array(nis_list), fix_innov_m=np.array(innov_list),
            fix_rejected=np.array(rejected, dtype=bool),
            fix_innov=np.array(innov_vec_list).reshape(-1, 3),
            fix_S=np.array(S_list).reshape(-1, 3, 3),
            fix_dpos_m=np.array(dpos_list).reshape(-1, 3),
            inc_t=np.array(inc_t),
            inc_innov=(np.array(inc_innov).reshape(-1, 3) if inc_innov
                       else np.zeros((0, 3))),
            inc_d2=np.array(inc_d2), inc_applied=inc_applied,
            inc_rejected=inc_rejected, P_pv=Ppv)
        return PriorTrackResult.from_parent(
            base, prior_t=np.array(pr_t),
            prior_innov=(np.array(pr_innov).reshape(-1, 3) if pr_innov
                         else np.zeros((0, 3))),
            prior_d2=np.array(pr_d2),
            prior_kind=np.array(pr_kind, dtype=object),
            prior_label=np.array(pr_label, dtype=object),
            prior_applied=pr_applied, prior_rejected=pr_rejected,
            prior_gated_only=pr_gated_only)

