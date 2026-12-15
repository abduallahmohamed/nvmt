"""Checkpointable adapter of sim.tracker's loose INS model, shared by all arms.

Uses its GpsFix, LooselyCoupledEKF._update, configuration, frames and quaternion
utilities. Differences from the historical batch implementation are deliberate:
no fictitious first dt, event-epoch interval splitting, Joseph covariance correction
and first-order right-error attitude reset. Numerical results are NOT the original
Ch6 benchmark. Held IMU values are the prepared recording's left endpoint samples.
"""
from dataclasses import dataclass
import numpy as np
from sim.tracker import (LooselyCoupledEKF, GpsFix, G_NED, rotmat, _skew,
                         dq_from_omega, qnorm, qmul, init_attitude_ned)

@dataclass
class INSState:
    p: np.ndarray
    v: np.ndarray
    q: np.ndarray
    bg: np.ndarray
    ba: np.ndarray
    covariance: np.ndarray

    def copy(self):
        return INSState(*(a.copy() for a in (self.p, self.v, self.q, self.bg, self.ba, self.covariance)))

    @property
    def mean(self):
        return np.r_[self.p, self.v, self.q, self.bg, self.ba]

    @property
    def nbytes(self):
        return self.mean.nbytes+self.covariance.nbytes


class TimingINS(LooselyCoupledEKF):
    def __init__(self, t, accel, gyro, **config):
        super().__init__(**config)
        self.input_t, self.accel, self.gyro = t, accel, gyro

    def prior(self, first_fix, start):
        i = max(0, np.searchsorted(self.input_t, start, side='right')-1)
        P = np.diag([self.P0_pos]*3+[self.P0_vel]*3+[self.P0_att]*2+[self.P0_heading]+[self.P0_bg]*3+[self.P0_ba]*3)
        return INSState(first_fix.pos_ned.copy(), first_fix.vel_ned.copy(), init_attitude_ned(self.accel[i]),
                        np.zeros(3), np.zeros(3), P)

    def propagate(self, state, a, b):
        out = state.copy()
        # Normally one interval because the scheduler visits every input boundary;
        # the loop also makes the reusable API safe for a larger propagation span.
        times = self.input_t[(self.input_t > a+1e-10) & (self.input_t < b-1e-10)]
        for target in [*times, b]:
            dt = target-a
            i = max(0, np.searchsorted(self.input_t, a+1e-10, side='right')-1)
            omega, force = self.gyro[i]-out.bg, self.accel[i]-out.ba
            R = rotmat(out.q)
            anav = R @ force+G_NED
            out.p += out.v*dt+0.5*anav*dt**2
            out.v += anav*dt
            out.q = qnorm(qmul(out.q, dq_from_omega(omega, dt)))
            F = np.eye(15)
            F[:3, 3:6] = np.eye(3)*dt
            F[3:6, 6:9] = -R @ _skew(force)*dt
            F[3:6, 12:15] = -R*dt
            F[6:9, 6:9] -= _skew(omega)*dt
            F[6:9, 9:12] = -np.eye(3)*dt
            Q = np.diag([0.]*3+[self.accel_vrw**2*dt]*3+[self.gyro_arw**2*dt]*3+
                        [self.gyro_bias_rw**2*dt]*3+[self.accel_bias_rw**2*dt]*3)
            P = F @ out.covariance @ F.T+Q
            out.covariance = (P+P.T)/2
            a = target
        return out

    def observe(self, state, event):
        fix = GpsFix(event.t_measure_s, event.values[:3], np.sqrt(np.diag(event.covariance)[:3]),
                     event.values[3:], np.sqrt(np.diag(event.covariance)[3:]))
        result = self._update(fix, state.p, state.v, state.q, state.bg, state.ba, state.covariance)
        return INSState(*result[:6]), {'nis': result[6], 'rejected': bool(result[8])}

    @staticmethod
    def _apply(H, S, innov, p, v, q, bg, ba, P, clone=None):
        if clone is not None:
            raise ValueError('Use HistoricalKF for the linear cloning witness')
        K = np.linalg.solve(S, H @ P).T
        dx = K @ innov
        R = (S-H @ P @ H.T)
        A = np.eye(15)-K @ H
        cov = A @ P @ A.T+K @ R @ K.T
        reset = np.eye(15)
        reset[6:9, 6:9] -= 0.5*_skew(dx[6:9])
        cov = reset @ cov @ reset.T
        q = qnorm(qmul(q, np.r_[1., .5*dx[6:9]]))
        return p+dx[:3], v+dx[3:6], q, bg+dx[9:12], ba+dx[12:15], (cov+cov.T)/2
