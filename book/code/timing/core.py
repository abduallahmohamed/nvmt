"""Small, inspectable timing primitives. Time ties use (epoch, sensor_id, event_id).

Replay retains candidate measurements, including gated-out ones. Checkpoints are
post-update snapshots; insertion always restores one STRICTLY before the epoch.
The retained base is older than the admission boundary by at most one grid step.
Deduplication IDs and policy audit are separately accounted, lifetime metadata.
"""
from dataclasses import dataclass
import numpy as np

EPS = 1e-10

@dataclass(frozen=True)
class Event:
    event_id: str
    sensor_id: str
    t_measure_s: float
    t_arrival_s: float
    values: np.ndarray
    covariance: np.ndarray
    kind: str = 'position'

    @property
    def key(self):
        return self.t_measure_s, self.sensor_id, self.event_id

@dataclass
class GaussianState:
    mean: np.ndarray
    covariance: np.ndarray

    def copy(self):
        return GaussianState(self.mean.copy(), self.covariance.copy())

    @property
    def nbytes(self):
        return self.mean.nbytes + self.covariance.nbytes


def joseph(state, H, values, R):
    """Stable Gaussian correction; no inversion of the state covariance."""
    P = state.covariance
    residual = np.asarray(values) - H @ state.mean
    S = H @ P @ H.T + R
    K = np.linalg.solve(S, H @ P).T
    A = np.eye(len(P)) - K @ H
    cov = A @ P @ A.T + K @ R @ K.T
    return GaussianState(state.mean + K @ residual, (cov + cov.T)/2), float(residual @ np.linalg.solve(S, residual))


class LinearMotion:
    """[position, velocity], continuous white acceleration spectral density q."""
    def __init__(self, q=0.2):
        self.q = q

    def matrices(self, dt):
        if dt < -EPS:
            raise ValueError('Backward propagation is not a delayed update')
        F = np.array([[1., dt], [0., 1.]])
        Q = self.q * np.array([[dt**3/3, dt**2/2], [dt**2/2, dt]])
        return F, Q

    def propagate(self, state, a, b):
        F, Q = self.matrices(b-a)
        return GaussianState(F @ state.mean, F @ state.covariance @ F.T + Q)

    def observe(self, state, event):
        H = np.array([[1., 0.]]) if event.kind == 'position' else np.array([[0., 1.]])
        out, nis = joseph(state, H, event.values, event.covariance)
        return out, {'nis': nis, 'rejected': False}


def chronological(model, state, start, end, events, grid):
    """Fresh ordered solve from a stated prior; each candidate is processed once.

    All fixed integration boundaries are visited, even when a measurement has not
    arrived. This makes nonlinear replay's discretization identical across arms.
    Returns snapshots, per-event innovation diagnostics, propagation work.
    """
    events = sorted(events, key=lambda e: e.key)
    by_time = {}
    for e in events:
        if e.t_measure_s < start-EPS or e.t_measure_s > end+EPS:
            raise ValueError('Measurement outside solve interval')
        by_time.setdefault(e.t_measure_s, []).append(e)
    times = sorted(set(float(t) for t in grid if start+EPS < t <= end+EPS)
                   | set(by_time) | {float(end)})
    t = start
    out = state.copy()
    snapshots, diagnostics = [], {}
    work = 0
    for target in times:
        if target > t+EPS:
            out = model.propagate(out, t, target)
            work += 1
        for e in by_time.get(target, []):
            out, diagnostics[e.event_id] = model.observe(out, e)
        snapshots.append((target, out.copy()))
        t = target
    return out, snapshots, diagnostics, work


class ReplayFilter:
    """Bounded checkpoint/candidate replay, or explicit wrong-current/drop arms.

    `grid` contains model integration boundaries, not sensor observations; missing
    observations do not become measurements. An output call admits only arrivals
    available by `now`. Policy `drop_late` rejects positive processing age; `wrong`
    deliberately applies a received old value to the current epoch. `replay` inserts
    at the physical epoch and reruns ALL later candidates and model steps.
    """
    def __init__(self, model, prior, start, grid, history_s=2., policy='replay'):
        if policy not in {'replay', 'drop_late', 'wrong'}:
            raise ValueError(policy)
        self.model, self.grid, self.history_s, self.policy = model, np.asarray(grid), history_s, policy
        self.now = self.base_time = self.initial_time = float(start)
        self.state = prior.copy()
        self.base_state = prior.copy()
        self.checkpoints, self.events = [], []
        self.seen, self.admitted = set(), set()
        self.audit, self.diagnostics = [], {}
        self.total_propagations = self.total_updates = 0
        self.peak_checkpoints = self.peak_events = self.peak_payload_bytes = 0
        self.last_work = (0, 0)

    def advance(self, now, arrivals=()):
        if now < self.now-EPS:
            raise ValueError('Output clock moved backward; reset explicitly')
        new = []
        for event in sorted(arrivals, key=lambda e: (e.t_arrival_s, e.sensor_id, e.event_id)):
            if event.t_arrival_s > now+EPS:
                raise ValueError('Arrival is not available yet')
            reason = 'admitted'
            if event.event_id in self.seen:
                reason = 'duplicate'
            elif event.t_measure_s > now+EPS:
                reason = 'future_timestamp'
            elif event.t_measure_s < self.initial_time-EPS:
                reason = 'before_initialization'
            elif event.t_measure_s < now-self.history_s-EPS:
                reason = 'outside_history'
            elif self.policy == 'drop_late' and event.t_measure_s < now-EPS:
                reason = 'late'
            self.seen.add(event.event_id)
            self.audit.append((event.event_id, now, reason))
            if reason == 'admitted':
                self.admitted.add(event.event_id)
                if self.policy == 'wrong':
                    event = Event(event.event_id, event.sensor_id, now, event.t_arrival_s,
                                  event.values, event.covariance, event.kind)
                new.append(event)
        # Audit duplicate/rejected deliveries, but a second call at the same
        # epoch with no admitted observation has no filtering work. In particular
        # do not append chronological(start=end)'s duplicate endpoint snapshot.
        # New independent same-time observations MUST still take the update path.
        # Preserve the initial call's bookkeeping (peak_checkpoints is then zero).
        if now == self.now and not new and self.peak_checkpoints:
            self.last_work = (0, 0)
            return self.state
        if self.policy != 'replay':
            self.state, _, info, nprop = chronological(self.model, self.state, self.now, now, new, self.grid)
            self.diagnostics.update(info)
            self.last_work = (nprop, len(new))
            self.total_propagations += nprop
            self.total_updates += len(new)
            self.now = now
            self.peak_checkpoints = 1
            self.peak_payload_bytes = self.state.nbytes
            return self.state
        self.events.extend(new)
        if new:
            first = min(e.t_measure_s for e in new)
            valid = [c for c in self.checkpoints if c[0] < first-EPS]
            if valid:
                start, state = valid[-1]
                self.checkpoints = valid
                replay = [e for e in self.events if e.t_measure_s > start+EPS]
            else:
                start, state = self.base_time, self.base_state
                self.checkpoints = []
                replay = list(self.events)
        else:
            start, state, replay = self.now, self.state, []
        self.state, cps, info, nprop = chronological(self.model, state, start, now, replay, self.grid)
        self.checkpoints.extend(cps)
        self.diagnostics.update(info)
        self.last_work = (nprop, len(replay))
        self.total_propagations += nprop
        self.total_updates += len(replay)
        self.now = now
        old = [c for c in self.checkpoints if c[0] < now-self.history_s-EPS]
        if old:
            self.base_time, self.base_state = old[-1]
            self.checkpoints = [c for c in self.checkpoints if c[0] > self.base_time+EPS]
            self.events = [e for e in self.events if e.t_measure_s > self.base_time+EPS]
        self.peak_checkpoints = max(self.peak_checkpoints, len(self.checkpoints)+1)
        self.peak_events = max(self.peak_events, len(self.events))
        payload = self.base_state.nbytes + sum(s.nbytes for _, s in self.checkpoints)
        payload += sum(e.values.nbytes+e.covariance.nbytes+16 for e in self.events)
        self.peak_payload_bytes = max(self.peak_payload_bytes, payload)
        return self.state


class HistoricalKF:
    """Current [p,v] plus exact scheduled historical nodes, covariance-form window.

    Each node is a duplicate at birth (singular joint covariance is expected).
    All blocks participate in updates. Removing expired nodes takes their Gaussian
    marginal by slicing. This is a real linear Gaussian fixed-window estimator;
    it has no nonlinear optimizer and does not claim relinearization.
    """
    def __init__(self, model, prior, start, clone_times, history_s=2.):
        self.model, self.now = model, start
        self.state = prior.copy()
        self.clone_times = sorted(set(float(t) for t in clone_times))
        self.history_s, self.times = history_s, []
        self.seen, self.admitted, self.audit = set(), set(), []
        self.peak_dimension = 2
        if start in self.clone_times:
            self._clone()

    def _propagate(self, target):
        F, Q = self.model.matrices(target-self.now)
        P = self.state.covariance
        self.state.mean[:2] = F @ self.state.mean[:2]
        P[:2, 2:] = F @ P[:2, 2:]
        P[2:, :2] = P[:2, 2:].T
        P[:2, :2] = F @ P[:2, :2] @ F.T + Q
        self.now = target

    def _clone(self):
        P, x = self.state.covariance, self.state.mean
        self.state = GaussianState(np.r_[x, x[:2]], np.block([[P, P[:, :2]], [P[:2, :], P[:2, :2]]]))
        self.times.append(self.now)
        self.peak_dimension = max(self.peak_dimension, len(self.state.mean))

    def advance(self, now, arrivals=()):
        if now < self.now-EPS:
            raise ValueError('Output clock moved backward; reset explicitly')
        for epoch in self.clone_times:
            if self.now+EPS < epoch <= now+EPS:
                self._propagate(epoch)
                self._clone()
        self._propagate(now)
        keep_nodes = [i for i, t in enumerate(self.times) if t >= now-self.history_s-EPS]
        keep = [0, 1] + [j for i in keep_nodes for j in [2+2*i, 3+2*i]]
        self.state = GaussianState(self.state.mean[keep], self.state.covariance[np.ix_(keep, keep)])
        self.times = [self.times[i] for i in keep_nodes]
        for e in sorted(arrivals, key=lambda e: (e.t_arrival_s, e.sensor_id, e.event_id)):
            if e.t_arrival_s > now+EPS:
                raise ValueError('Arrival unavailable')
            reason = 'admitted'
            if e.event_id in self.seen:
                reason = 'duplicate'
            elif e.t_measure_s < now-self.history_s-EPS:
                reason = 'outside_history'
            elif e.t_measure_s not in self.times:
                reason = 'missing_historical_state'
            self.seen.add(e.event_id)
            self.audit.append((e.event_id, now, reason))
            if reason != 'admitted':
                continue
            self.admitted.add(e.event_id)
            i = self.times.index(e.t_measure_s)
            H = np.zeros((1, len(self.state.mean)))
            H[0, 2+2*i+(e.kind == 'velocity')] = 1
            self.state, _ = joseph(self.state, H, e.values, e.covariance)
        return GaussianState(self.state.mean[:2].copy(), self.state.covariance[:2, :2].copy())


def scalar_witness():
    prior = GaussianState(np.zeros(2), np.array([[5., 4.], [4., 4.]]))
    posterior, _ = joseph(prior, np.array([[0., 1.]]), np.ones(1), np.ones((1, 1)))
    P, mean = posterior.covariance, posterior.mean
    information = np.linalg.solve(P, np.eye(2))
    eta = information @ mean
    info_marginal = information[:1, :1] - information[:1, 1:] @ np.linalg.solve(information[1:, 1:], information[1:, :1])
    eta_marginal = eta[:1] - information[:1, 1:] @ np.linalg.solve(information[1:, 1:], eta[1:])
    broken, _ = joseph(GaussianState(prior.mean, np.diag(np.diag(prior.covariance))), np.array([[0., 1.]]), np.ones(1), np.ones((1, 1)))
    return dict(prior_covariance_m2=prior.covariance, posterior_covariance_m2=P,
                posterior_mean_m=mean, gain=prior.covariance[:, 1]/(prior.covariance[1, 1]+1.),
                marginal_variance_m2=P[0, 0], conditional_variance_m2=P[0, 0]-P[0, 1]**2/P[1, 1],
                information_marginal_variance_m2=np.linalg.solve(info_marginal, np.eye(1))[0, 0],
                information_marginal_mean_m=np.linalg.solve(info_marginal, eta_marginal)[0],
                zero_cross_current_correction_m=broken.mean[0])
