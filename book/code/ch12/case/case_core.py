"""Ch12 case study -- the shared substrate for the Ch10 wrong-start failure.

MAESTRO RULING CH12-R5: the Ch12 case study is a REAL failure of the book's own
system. The failure chosen by the user is Ch10's wrong starts that never recover:
of the 36 cells in `book/code/ch10/10_init_sweep.py`, five contain at least one
seed that never settles, and every one of those five has an over-confident
POSITION prior.

THIS MODULE IS THE ONE PLACE that (a) reconstructs those 36 cells, (b) runs one
cell-seed under a named REMEDY ARM, and (c) computes the consistency series the
packet and the validation both quote. Two consumers:

  book/code/ch12/12_case_packet.py      -> the failure packet (no diagnosis)
  book/code/ch12/12_case_validation.py  -> the before/after cache

ONE WRITER PER ARTIFACT, AND ONE EVALUATOR. Nothing here re-implements Ch10's
scoring: `10_init_sweep.py` is imported as a module and its `_score`,
`settle_time_s`, `run_synth_cell`, `TIERS`, `POS_TRUST`, `HEAD_TRUST`,
`HEADING_ERRS_DEG`, `SEED`, `TRANSIENT_S` are used as they stand. If Ch10's
definitions move, this module moves with them, and `test_ch12_case.py` proves the
baseline arm here is BIT-IDENTICAL to Ch10's own runner rather than merely close.

THE 36 CELLS ARE DERIVED, NOT TYPED. They are built from the imported grids in
`_build_cells()`, so a cell cannot silently drift out of agreement with the
chapter it is about.
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent          # book/code/ch12/case
CH12 = HERE.parent                              # book/code/ch12
CODE = CH12.parent                              # book/code
if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))

from sim import metrics                                          # noqa: E402
from sim import tracker as T                                     # noqa: E402


def _load_ch10():
    """Import `book/code/ch10/10_init_sweep.py` as a module. Its filename starts
    with a digit (the book's own convention), so a plain import cannot reach it."""
    p = CODE / "ch10" / "10_init_sweep.py"
    spec = importlib.util.spec_from_file_location("ch10_init_sweep", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                # module guard: main() does not run
    return mod


M = _load_ch10()

DURATION_S = 180.0        # Ch10's own synthetic duration (10_init_sweep.main)
N_SEEDS = 8               # Ch10's own n_mc
SEEDS = [M.SEED + s for s in range(N_SEEDS)]

# The two report instants CH12-R5 asks for, plus the transient boundary Ch10 scores
# everything over. 120 s sits INSIDE the 180 s record, so neither is an extrapolation.
REPORT_INSTANTS_S = (60.0, 120.0)

# chi-square interval for a SINGLE-sample 6-dof NEES at 95 %. Used for the
# "coverage" quantity only; Ch10's own arm reports an ENSEMBLE NEES against the
# n=8 bounds and both forms are published so no reader has to guess which is which.
NEES_DOF = 6


# ==========================================================================
# the 36 cells, derived from Ch10's grids
# ==========================================================================
@dataclass(frozen=True)
class Cell:
    grid: str                 # "A" | "B" | "C"
    heading_err_deg: float
    head_trust: str
    pos_tier: str
    pos_trust: str

    @property
    def key(self) -> str:
        return (f"{self.grid}__h{self.heading_err_deg:g}_{self.head_trust}"
                f"__{self.pos_tier}_{self.pos_trust}")

    @property
    def declared_pos_radius_m(self) -> float:
        """What the PRIOR SOURCE says about itself: the tier radius. This is not
        truth. A Wi-Fi lookup returns an accuracy radius, a cell-tower fix returns
        a confidence circle; that number is available to the filter at boot and is
        the one the over-confident arm ignores."""
        return float(M.TIERS[self.pos_tier])

    @property
    def told_pos_sigma_m(self) -> float:
        """The 1-sigma the filter is actually GIVEN (Ch10's POS_TRUST semantics)."""
        s = M.POS_TRUST[self.pos_trust]
        return float(max(self.declared_pos_radius_m, 1.0) if s is None else s)

    @property
    def told_head_sigma_deg(self) -> float:
        s = M.HEAD_TRUST[self.head_trust]
        if s is None:
            return float(max(abs(self.heading_err_deg), M.HONEST_HEADING_FLOOR_DEG))
        return float(s)


def build_cells() -> list[Cell]:
    """Ch10's three grids, in Ch10's own order. 12 + 15 + 9 = 36."""
    cells = []
    for he in M.HEADING_ERRS_DEG:                       # GRID A
        for tr in M.HEAD_TRUST:
            cells.append(Cell("A", float(he), tr, "truth", "honest"))
    for tier in M.TIERS:                                # GRID B
        for tr in M.POS_TRUST:
            cells.append(Cell("B", 0.0, "honest", tier, tr))
    for htr in M.HEAD_TRUST:                            # GRID C
        for ptr in M.POS_TRUST:
            cells.append(Cell("C", 180.0, htr, "city", ptr))
    return cells


CELLS = build_cells()


# ==========================================================================
# the remedy arms
# ==========================================================================
@dataclass
class GateTriggeredInflationEKF(T.LooselyCoupledEKF):
    """The TRUTH-FREE remedy: inflate the position block when the outlier gate has
    been rejecting for long enough, using nothing but quantities a shipped device
    already has.

    Ch10 `sec:cs-wrong` names the detection signal itself -- "the gate's rejection
    rate should be low and should fall, not rise" -- and states the re-initialization
    policy in four parts (trigger, hysteresis, scope, budget). This class is those
    four parts, at covariance scope:

      TRIGGER    a sustained rejection fraction over a rolling window of fixes,
                 never a single bad epoch (that is what the gate is for)
      HYSTERESIS a minimum interval between inflations, so the policy cannot flap
      SCOPE      the POSITION block only. Biases, attitude and the heading state
                 are untouched: they were estimated under conditions this failure
                 says nothing about, and Ch10 is explicit that a heading ambiguity
                 is not a covariance problem and is not cured by widening one.
      BUDGET     a cap on how many times it may fire in one session

    INFLATION IS A CONGRUENCE TRANSFORM, P <- D P D with D = diag(k on the position
    states, 1 elsewhere). That is positive-semidefinite by construction and it
    widens the position marginals by exactly k without inventing or destroying any
    correlation. Scaling a diagonal BLOCK in place would not preserve PSD.

    THE GATE IS NEVER OPENED. Ch10 measures gate-off as a MECHANISM CONTROL and
    argues against it as a remedy; this arm leaves `gate_chi2` exactly where the
    shipped filter has it.
    """
    # -- policy, all five parts visible as arguments (a policy you cannot see is a
    #    policy you cannot review; the boot-window codepointer makes the same point).
    #
    #    THE DEFAULTS WERE SELECTED BY A SWEEP, AND SAYING SO IS PART OF THE RESULT.
    #    `12_case_validation.py` runs `policy_sensitivity` over 4 settings x 3 scopes
    #    on every failing cell and publishes the whole grid, because the first policy
    #    tried here (a 10-fix window with 10 s of hysteresis) RECOVERED ONLY 2 OF 8
    #    seeds on the street cell while a 5-fix window recovered 8 of 8. Reporting the
    #    winner alone would have hidden the finding that matters: this remedy is
    #    TIME-CRITICAL, and a trigger that waits ten fixes has already lost.
    trigger_window_fixes: int = 5
    trigger_reject_frac: float = 0.80
    inflate_sigma_factor: float = 10.0
    hysteresis_s: float = 5.0
    inflation_budget: int = 5
    # SCOPE. Ch10's re-initialization policy discards position, velocity and heading
    # and keeps calibration state. At COVARIANCE scope the same question is measured
    # rather than assumed (`policy_sensitivity` carries all three), and the position
    # block is what the shipped default uses: on this scenario widening velocity as
    # well is WORSE at the same factor, which is not what the policy paragraph would
    # have predicted. Biases are never touched under any setting.
    inflate_state_indices: tuple = (0, 1, 2)

    def run(self, *a, **kw):
        # per-run state, reset here so one instance cannot leak history into the next
        self._rej_hist: list[bool] = []
        self._last_inflate_t: float = -np.inf
        self.inflation_times: list[float] = []
        return super().run(*a, **kw)

    def _armed(self, t_now: float) -> bool:
        if len(self._rej_hist) < self.trigger_window_fixes:
            return False
        if len(self.inflation_times) >= self.inflation_budget:
            return False
        if t_now - self._last_inflate_t < self.hysteresis_s:
            return False
        w = self._rej_hist[-self.trigger_window_fixes:]
        return (sum(w) / len(w)) >= self.trigger_reject_frac

    def _update(self, fix, p, v, q, bg, ba, P, clone=None):
        if self._armed(float(fix.t)):
            d = np.ones(P.shape[0])
            d[list(self.inflate_state_indices)] = self.inflate_sigma_factor
            P = (d[:, None] * P) * d[None, :]
            P = 0.5 * (P + P.T)
            self._last_inflate_t = float(fix.t)
            self.inflation_times.append(float(fix.t))
        out = super()._update(fix, p, v, q, bg, ba, P, clone)
        self._rej_hist.append(bool(out[8]))             # `rejected`, per `_update`
        return out


@dataclass(frozen=True)
class Arm:
    name: str
    label: str
    how: str
    # a factory (cell) -> (EKF, extra_note); None means "use Ch10's own runner"
    factory: object = None


def _ekf_baseline(cell: Cell):
    return T.LooselyCoupledEKF(P0_pos=cell.told_pos_sigma_m ** 2,
                               P0_heading=np.radians(cell.told_head_sigma_deg) ** 2)


def _ekf_p0_floor(cell: Cell):
    """FIX 1 -- the chapter's own rule, applied at the interface: never accept a
    position prior TIGHTER than the accuracy its source declares. The heading prior
    is left exactly as the baseline had it."""
    sig = max(cell.told_pos_sigma_m, cell.declared_pos_radius_m)
    return T.LooselyCoupledEKF(P0_pos=sig ** 2,
                               P0_heading=np.radians(cell.told_head_sigma_deg) ** 2)


def _ekf_adaptive(cell: Cell):
    """FIX 2 -- the truth-free online remedy. P0 is left AS GIVEN (this arm is not
    allowed to know the declared radius either); the only thing added is the
    gate-rejection trigger, at the swept default policy."""
    return GateTriggeredInflationEKF(P0_pos=cell.told_pos_sigma_m ** 2,
                                     P0_heading=np.radians(cell.told_head_sigma_deg) ** 2)


# The policy grid `12_case_validation.py` publishes in full. (window, frac, factor,
# hysteresis, budget) x scope. The FIRST row is the policy this arm shipped with
# before the sweep, kept in the grid so the negative result stays on the record.
POLICY_GRID = [
    {"trigger_window_fixes": 10, "trigger_reject_frac": 0.80,
     "inflate_sigma_factor": 10.0, "hysteresis_s": 10.0, "inflation_budget": 3},
    {"trigger_window_fixes": 5, "trigger_reject_frac": 0.80,
     "inflate_sigma_factor": 10.0, "hysteresis_s": 5.0, "inflation_budget": 5},
    {"trigger_window_fixes": 5, "trigger_reject_frac": 0.80,
     "inflate_sigma_factor": 100.0, "hysteresis_s": 5.0, "inflation_budget": 5},
    {"trigger_window_fixes": 3, "trigger_reject_frac": 1.00,
     "inflate_sigma_factor": 30.0, "hysteresis_s": 3.0, "inflation_budget": 5},
]
SCOPE_GRID = {
    "pos": (0, 1, 2),
    "pos_vel": (0, 1, 2, 3, 4, 5),
    "pos_vel_head": (0, 1, 2, 3, 4, 5, 8),
}


def run_cell_seed_policy(cell: Cell, seed: int, policy: dict, scope: tuple,
                         duration_s: float = DURATION_S) -> dict:
    """One run of the adaptive arm under an ARBITRARY policy, for the sensitivity
    grid. Same code path as `fix_adaptive`; only the five knobs and the scope move."""
    t, gyr, acc, fixes, tr = M._synthetic(seed, duration_s)
    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(cell.heading_err_deg))
    p0 = np.asarray(tr["pos"][0], float) + cell.declared_pos_radius_m * M._offset_dir(seed)
    ekf = GateTriggeredInflationEKF(
        P0_pos=cell.told_pos_sigma_m ** 2,
        P0_heading=np.radians(cell.told_head_sigma_deg) ** 2,
        inflate_state_indices=tuple(scope), **policy)
    res = ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0,
                  v0=np.asarray(tr["vel"][0], float))
    s = M._score(t, res, tr["pos"], truth_quat=tr["quat"])
    s["_n_inflations"] = len(ekf.inflation_times)
    return s


ARMS = {
    "baseline": Arm(
        "baseline", "as shipped",
        "Ch10's filter with Ch10's initial conditions. Reproduces 10_init_sweep.",
        _ekf_baseline),
    "fix_p0_floor": Arm(
        "fix_p0_floor", "P0 floored at the declared accuracy",
        "Position 1-sigma = max(what the filter was told, the radius the prior "
        "source declares). Uses no ground truth: the radius is the source's own "
        "reported accuracy. Heading prior untouched.",
        _ekf_p0_floor),
    "fix_adaptive": Arm(
        "fix_adaptive", "gate-triggered covariance inflation",
        "P0 as given. A sustained gate-rejection fraction over a rolling window "
        "triggers a factor-10 inflation of the position block, with hysteresis and "
        "a budget. Truth-free and online; the gate is never opened.",
        _ekf_adaptive),
}


# ==========================================================================
# one run
# ==========================================================================
def run_cell_seed(cell: Cell, seed: int, arm: str = "baseline",
                  duration_s: float = DURATION_S) -> dict:
    """Run ONE cell at ONE seed under ONE arm, scored by Ch10's evaluator.

    MIRRORS `10_init_sweep.run_synth_cell` deliberately rather than importing it,
    because that function hard-codes the filter construction and this module has to
    vary it. The mirror is not trusted: `test_ch12_case.py` asserts that the
    `baseline` arm here is bit-identical to `run_synth_cell` on a sample of cells,
    and that test is the only reason this duplication is allowed to exist.
    """
    t, gyr, acc, fixes, tr = M._synthetic(seed, duration_s)
    q0 = T.init_attitude_ned(acc[0], heading_rad=np.radians(cell.heading_err_deg))
    p0 = np.asarray(tr["pos"][0], float) + cell.declared_pos_radius_m * M._offset_dir(seed)
    v0 = np.asarray(tr["vel"][0], float)

    ekf = ARMS[arm].factory(cell)
    res = ekf.run(t, gyr, acc, fixes, q0=q0, p0=p0, v0=v0, retain_pv_covariance=True)
    s = M._score(t, res, tr["pos"], truth_quat=tr["quat"])
    s["_res"] = res
    s["_truth"] = tr
    s["_inflation_times"] = list(getattr(ekf, "inflation_times", []))
    s.update(consistency_series(res, tr))
    s.update(error_at_instants(s["_t"], s["_perr"]))
    return s


def run_scored_cell_seed(cell,seed,arm="baseline",duration_s=DURATION_S):
    """Score-only API; optional exact-input cache excludes full state trajectories."""
    import evaluation_cache
    return evaluation_cache.run(__import__("sys").modules[__name__],cell,seed,arm,duration_s)


def consistency_series(res, tru) -> dict:
    """Six-state NEES from the same-epoch full posterior position-velocity marginal.

    Time samples are correlated; subsequent within-band fractions are descriptive
    scoring features, not independent confidence-interval coverage trials.
    """
    err6 = np.concatenate([res.pos - tru["pos"], res.vel - tru["vel"]], axis=1)
    cov6 = res.P_pv
    if cov6 is None:
        raise ValueError("consistency_series requires run(..., retain_pv_covariance=True)")
    return {"_nees6": metrics.nees(err6, cov6)}


def error_at_instants(t, perr) -> dict:
    """Horizontal error sampled at the report instants. Nearest sample, not
    interpolated: the IMU grid is 100 Hz, so the nearest sample is within 5 ms."""
    t = np.asarray(t, float)
    out = {}
    for ti in REPORT_INSTANTS_S:
        out[f"perr_at_{int(ti)}s_m"] = float(perr[int(np.argmin(np.abs(t - ti)))])
    return out


def nees_bounds(n_samples: int):
    return metrics.chi2_consistency_bounds(NEES_DOF, n_samples)
