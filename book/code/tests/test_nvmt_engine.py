"""The live engine against the book's whole-record code, and its handling of late data."""
import numpy as np
import pytest

from nvmt_data import WALKS, T, walk
from nvmt import engine as E
from sim.baro import BaroAidedEKF, BaroMeasurements
from timing.core import chronological

CFG = T.ULISS_REAL_CFG


def setup(name, n=None):
    z, imu, _ = walk(name)
    t = imu["t"][:n]
    g, a = (imu[k][:n] * T.ULISS_FLU_TO_FRD for k in ("gyro", "accel"))
    fixes = [T.GpsFix(float(z["gnss_t_s"][k]), z["gnss_pos_ned_m"][k], z["gnss_pos_std_m"][k],
                      z["gnss_vel_ned_ms"][k], np.full(3, z["gnss_vel_std_ms"][k]))
             for k in range(len(z["gnss_t_s"])) if z["gnss_t_s"][k] <= t[-1]]
    return t, g, a, fixes


def book_start(t, a, fix, f):
    """The initial state `sim.tracker.run_route_cache` uses, first time step included."""
    return E.start_state(t[0] - (t[1] - t[0]), T.init_attitude_ned(a[0]),
                         np.diag([f.P0_att, f.P0_att, f.P0_heading]), p=fix.pos_ned, v=fix.vel_ned,
                         P_pos=f.P0_pos, P_vel=f.P0_vel, P_bg=f.P0_bg, P_ba=f.P0_ba)


def play(e, t, g, a):
    out = []
    for i in range(len(t)):
        e.step(t[i], g[i], a[i])
        out.append(np.r_[e.state.x[0], e.state.x[1], e.state.x[2]])
    return np.array(out)


@pytest.mark.parametrize("name", WALKS)
def test_streaming_is_the_books_tracker(name):
    t, g, a, fixes = setup(name)
    ref = T.LooselyCoupledEKF(**CFG).run(t, g, a, fixes, q0=T.init_attitude_ned(a[0]),
                                         p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)
    f = E.BookFilter(**CFG)
    e = E.Engine(f, book_start(t, a, fixes[0], f), E.EngineOptions(exact_timing=False))
    for x in fixes:
        e.add(E.obs(E.GPS, x.t, x))
    got = play(e, t, g, a)
    assert np.abs(got[:, :3] - ref.pos).max() < 1e-9
    assert np.abs(got[:, 3:6] - ref.vel).max() < 1e-9
    assert np.abs(got[:, 6:] - ref.quat).max() < 1e-9
    P = np.diag(e.state.P)[:15]
    assert np.abs(P / ref.P_diag[-1] - 1).max() < 1e-9


def test_streaming_with_barometer_is_the_books_baro_filter():
    t, g, a, fixes = setup(WALKS[0], 5000)
    bt = t[10::7]
    bh = 0.3 * np.sin(bt / 9.0)
    ref = BaroAidedEKF(**CFG).run(t, g, a, fixes, q0=T.init_attitude_ned(a[0]), p0=fixes[0].pos_ned,
                                  v0=fixes[0].vel_ned, baro=BaroMeasurements(bt, bh, np.full(len(bt), 0.4)))
    f = E.BookFilter(**CFG)
    s = book_start(t, a, fixes[0], f)
    s.baro_ready = True
    e = E.Engine(f, s, E.EngineOptions(exact_timing=False))
    for x in fixes:
        e.add(E.obs(E.GPS, x.t, x))
    for tb, h in zip(bt, bh):
        e.add(E.obs(E.BARO, tb, (h, 0.4)))
    assert np.abs(play(e, t, g, a)[:, :3] - ref.pos).max() < 1e-9


def test_streaming_windows_are_the_books_windows():
    """Wheel, learned and hold-speed aids all use this path."""
    t, g, a, fixes = setup(WALKS[1], 9000)
    fixes = [x for x in fixes if not 60 < x.t < 120]
    incs = [T.WindowIncrement(w, w + 1.0, np.array([1.2, 0, 0]), np.eye(3) * 0.09, np.eye(3), 100.0)
            for w in np.arange(60.0, 119.0)]
    ref = T.LooselyCoupledEKF(**CFG).run(t, g, a, fixes, q0=T.init_attitude_ned(a[0]),
                                         p0=fixes[0].pos_ned, v0=fixes[0].vel_ned, increments=incs)
    assert ref.inc_applied > 50
    f = E.BookFilter(**CFG)
    # recovery from refused fixes is nvmt's own and fires here after the gap: off
    e = E.Engine(f, book_start(t, a, fixes[0], f), E.EngineOptions(exact_timing=False,
                                                                  recover_after=10**9))
    for x in fixes:
        e.add(E.obs(E.GPS, x.t, x))
    for w in incs:
        e.add_many([E.obs(E.OPEN, w.t_start, w), E.obs(E.CLOSE, w.t_end, w)])
    assert np.abs(play(e, t, g, a)[:, :3] - ref.pos).max() < 1e-7


class _Referee:
    """The engine's arithmetic driven by `timing.core.chronological`, the book's own
    from-scratch, in-order solver."""

    def __init__(self, engine, t, g, a):
        self.e, self.t, self.g, self.a = engine, t, g, a

    def propagate(self, s, _, b):
        i = int(np.searchsorted(self.t, b - 1e-9))
        s = s.copy()
        self.e.ekf.propagate(s, self.g[i], self.a[i], b - s.t)
        s.t = b
        return s

    def observe(self, s, o):
        s = s.copy()
        self.e._observe(s, o)
        return s, {}


@pytest.mark.parametrize("delay", [0.5, 2.0])
def test_late_fixes_end_exactly_where_on_time_fixes_do(delay):
    t, g, a, fixes = setup(WALKS[1], 5000)
    t0 = t[0] - (t[1] - t[0])
    events = [E.obs(E.GPS, x.t, x) for x in fixes if x.t < t[-1] - delay - 1]
    rng = np.random.default_rng(3)
    arrive = sorted((o.t_measure_s + delay * rng.uniform(0.2, 1.0), i) for i, o in enumerate(events))

    def engine(history):
        f = E.BookFilter(**CFG)
        return E.Engine(f, book_start(t, a, fixes[0], f), E.EngineOptions(history_s=history))

    late = engine(3.0)
    k = 0
    for i in range(len(t)):
        late.step(t[i], g[i], a[i])
        while k < len(arrive) and arrive[k][0] <= t[i]:
            assert late.add(events[arrive[k][1]]) == "used"
            k += 1
    e = engine(3.0)
    ref, *_ = chronological(_Referee(e, t, g, a), e.state, t0, t[-1], events, t)
    assert k == len(events)
    assert np.abs(late.state.x[0] - ref.x[0]).max() < 1e-9
    assert np.abs(late.state.P - ref.P).max() < 1e-9
    # and the test can fail: with no memory the same fixes are refused
    short = engine(0.1)
    k = 0
    said = set()
    for i in range(len(t)):
        short.step(t[i], g[i], a[i])
        while k < len(arrive) and arrive[k][0] <= t[i]:
            said.add(short.add(events[arrive[k][1]]))
            k += 1
    assert "too_old" in said
    assert np.abs(short.state.x[0] - ref.x[0]).max() > 0.01


def test_memory_stays_bounded_and_repeats_are_dropped():
    t, g, a, fixes = setup(WALKS[1], 9000)
    f = E.BookFilter(**CFG)
    e = E.Engine(f, book_start(t, a, fixes[0], f), E.EngineOptions())
    most = 0
    for i in range(len(t)):
        e.step(t[i], g[i], a[i])
        most = max(most, len(e.steps))
    assert most < 4 * 50 * 3.0
    o = E.obs(E.GPS, t[-1] - 1.0, fixes[-1])
    assert [e.add(o), e.add(o)] == ["used", "duplicate"]
    assert e.add(E.obs(E.GPS, t[-1] - 10.0, fixes[-1])) == "too_old"


def test_noise_grows_with_time_not_with_samples():
    """One second of stillness in 200, 50 or 10 steps gives the same uncertainty."""
    P = []
    for hz in (200, 50, 10):
        f = E.BookFilter(**CFG)
        e = E.Engine(f, E.start_state(0.0, [1, 0, 0, 0], np.eye(3) * 0.01), E.EngineOptions())
        for i in range(hz):
            e.step((i + 1) / hz, np.zeros(3), np.array([0, 0, -T.G]))
        P.append(np.sqrt(np.diag(e.state.P)[:9]))
    assert np.abs(P[1] / P[0] - 1).max() < 0.02
    assert np.abs(P[2] / P[0] - 1).max() < 0.12
