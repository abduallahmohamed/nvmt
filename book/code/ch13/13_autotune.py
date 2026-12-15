#!/usr/bin/env python3
"""Ch13 FOURTH ARM (CH13-R3, Neo R4): the classical auto-tuner, RUN.

    python3 book/code/ch13/13_autotune.py --evals 30           # both arms
    python3 book/code/ch13/13_autotune.py --evals 3 --arms process_only   # a probe

Emits `book/figures/data/13_autotune.npz` + `.prov.json`.

THE DIVISION OF LABOUR IS THE RULING'S (CH13-R3): simulation-expert owns the
objective, the metrics and the parameter space -- all of it in
`book/code/ch13/autotune_objective.py`, imported here and not re-implemented. This
file owns the SEARCH: a Gaussian-process surrogate with expected-improvement
acquisition, the evaluation budget, and the cache.

WHY THIS ARM EXISTS. If Bayesian optimization over filter noise parameters finds the
repair for a hundredth of the cost of an agent, that prints as the headline it is.
The comparison is only fair if the tuner gets the same defect, the same population
and the same frozen gate, which it does.

TWO ARMS, AND THE FIRST ONE IS EXPECTED TO FAIL. `process_only` searches gyro and
accelerometer noise; the defect is an initial COVARIANCE, so that space does not
contain the fix. `with_p0` is the same tuner with the fix reachable. Whichever way it
falls is a result: if arm 1 fails and arm 2 succeeds, the finding is that a classical
tuner is exactly as good as its parameter list; if arm 1 succeeds anyway, that is
more interesting and the cache carries the parameters that did it.

THE SURROGATE IS A PLAIN GP AND THE CHAPTER SAYS SO. The literature's Student-t
variants exist to handle heavy-tailed objectives; this objective's tail is handled
upstream instead, by winsorizing each start's ANIS at the baseline population's 99th
percentile and optimizing log(1+J). Citing that family while shipping a simpler
instantiation, and stating the difference, is cheaper and more honest than a
from-scratch Student-t process with its own untested defect surface.

THE OPTIMIZER MAY READ EXACTLY ONE FIELD. `evaluate()` returns the truth-free cost
beside position error and never-settled counts, which are NOT truth-free. The search
reads `cost` and nothing else; the others are recorded at every evaluation so the
divergence between them is visible. A consistency cost is minimizable by making the
filter uninformative -- inflate everything and the innovations look perfect while the
position error explodes -- so `headline__cost_minimized_while_error_grew` is computed
and published whether or not it fires.

Determinism: the initial design and every acquisition draw come from one seeded
`np.random.default_rng`, so a re-run reproduces the search exactly.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
for _p in (str(CODE), str(HERE), str(HERE / "loop"), str(CODE / "ch12")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autotune_objective as OBJ                  # noqa: E402  -- Sable's half
from sim import cache as simcache                 # noqa: E402

CACHE = "13_autotune"
SEED = 20260825
N_INITIAL = 8                 # random design before the surrogate is trusted
N_ACQ_CANDIDATES = 4096       # random candidates scored by EI per step
#: The arm whose shipped configuration defines the baseline for BOTH arms. `with_p0`
#: has no shipped P0 to score -- it is per-cell -- and the objective refuses to
#: invent one, so the shipped filter is scored once here and shared.
BASELINE_ARM = "process_only"

#: The widened-bounds arm (CH13-R6 follow-up), registered here so `--arms` and the
#: checkpoint / pid-lock machinery cover it explicitly rather than by accident.
#: Its bounds live in the objective; everything else about it is already generic.
WIDE_ARM = "process_only_wide"


def cost_basis(arm: str) -> str:
    """Which arms' costs may be compared with which (MAESTRO RULING CH13-R6).

    `P0_pos` enters S, the cost's denominator, so an arm that VARIES P0 moves its own
    cost directly and is not on the same scale as an arm holding P0 fixed. DERIVED
    from the parameter space rather than listed, so a new arm lands in the right group
    without anybody remembering to classify it -- which is the whole reason the
    widened arm needs no special case here.

    Arms sharing a basis are cost-comparable. Arms that do not are comparable ONLY on
    `perr_p95_at_120s_m` and `n_never_settled`, which carry no such dependence.
    """
    return ("S_varies_with_P0" if "P0_pos" in OBJ.PARAM_SPACE[arm]
            else "S_fixed_at_shipped_P0")
CKPT_DIR = HERE / "autotune"  # one append-only JSONL per arm

# EACH ARM GETS ITS OWN SEEDED STREAM. A single generator shared across arms makes
# arm 2's search depend on how many evaluations arm 1 happened to run, so a resume
# of arm 2 alone could not reproduce it. Independent streams make each arm
# separately resumable, which is the property the checkpoint needs.
def arm_rng(arm: str) -> np.random.Generator:
    # sha256, NOT `hash()`. Python randomises `hash()` of a str per process unless
    # PYTHONHASHSEED is pinned, so `hash(arm)` would give a different search on every
    # invocation -- destroying reproducibility AND making the resume check fail with a
    # message about the checkpoint rather than about the seed. Caught before the first
    # run; it would have been a genuinely confusing failure.
    tag = int.from_bytes(hashlib.sha256(arm.encode("utf-8")).digest()[:4], "big")
    return np.random.default_rng([SEED, tag])


# ==========================================================================
# The search space, in normalised log coordinates
# ==========================================================================
def space(arm: str) -> list[tuple[str, float, float]]:
    """(name, log10 lo, log10 hi) per parameter, in the arm's declared order.

    Every parameter in this chapter's space is log-scaled and positive, so the search
    happens in log10 and the GP sees a unit cube. A GP on raw values would spend its
    whole budget in the top decade of a four-decade range.
    """
    out = []
    for name, spec in OBJ.PARAM_SPACE[arm].items():
        out.append((name, float(np.log10(spec["min"])), float(np.log10(spec["max"]))))
    return out


def to_params(arm: str, x: np.ndarray) -> dict:
    return {name: float(10.0 ** (lo + xi * (hi - lo)))
            for (name, lo, hi), xi in zip(space(arm), np.asarray(x, float))}


def shipped_point(arm: str) -> np.ndarray | None:
    """Where the shipped configuration sits in the unit cube, or None if the arm has
    a parameter the shipped filter does not define (`with_p0`'s P0_pos is per-cell)."""
    xs = []
    for name, lo, hi in space(arm):
        v = OBJ.PARAM_SPACE[arm][name]["shipped"]
        if v is None:
            return None
        xs.append((np.log10(v) - lo) / (hi - lo))
    return np.asarray(xs, float)


# ==========================================================================
# A small Gaussian process
# ==========================================================================
def _rbf(a: np.ndarray, b: np.ndarray, ell: float) -> np.ndarray:
    d2 = ((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)
    return np.exp(-0.5 * d2 / (ell ** 2))


class GP:
    """Zero-mean GP on centred observations, RBF kernel, fixed jitter.

    THE LENGTHSCALE IS CHOSEN BY MARGINAL LIKELIHOOD OVER A SMALL GRID rather than
    left at a default. With four or five dimensions and thirty points a wrong
    lengthscale is the difference between a surrogate and a random search, and a
    grid of eight values costs microseconds against a 2.4-minute evaluation.
    """

    def __init__(self, jitter: float = 1e-6):
        self.jitter = jitter

    def fit(self, X: np.ndarray, y: np.ndarray) -> "GP":
        self.X = np.atleast_2d(X)
        self.mu = float(np.mean(y))
        self.y = np.asarray(y, float) - self.mu
        self.sd = float(np.std(self.y)) or 1.0
        self.y = self.y / self.sd
        best, self.ell = -np.inf, 0.5
        n = len(self.X)
        for ell in (0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0):
            K = _rbf(self.X, self.X, ell) + self.jitter * np.eye(n)
            try:
                L = np.linalg.cholesky(K)
            except np.linalg.LinAlgError:            # pragma: no cover
                continue
            alpha = np.linalg.solve(L.T, np.linalg.solve(L, self.y))
            lml = -0.5 * self.y @ alpha - np.log(np.diag(L)).sum()
            if lml > best:
                best, self.ell = lml, ell
        K = _rbf(self.X, self.X, self.ell) + self.jitter * np.eye(n)
        self.L = np.linalg.cholesky(K)
        self.alpha = np.linalg.solve(self.L.T, np.linalg.solve(self.L, self.y))
        return self

    def predict(self, Xs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        Ks = _rbf(np.atleast_2d(Xs), self.X, self.ell)
        mean = Ks @ self.alpha
        v = np.linalg.solve(self.L, Ks.T)
        var = np.clip(1.0 - (v ** 2).sum(0), 1e-12, None)
        return mean * self.sd + self.mu, np.sqrt(var) * self.sd


def expected_improvement(mean: np.ndarray, sd: np.ndarray, best: float,
                         xi: float = 0.01) -> np.ndarray:
    """EI for MINIMISATION. `xi` buys a little exploration and is declared, not tuned."""
    from math import erf, sqrt
    imp = best - mean - xi
    z = imp / sd
    cdf = np.array([0.5 * (1.0 + erf(zi / sqrt(2.0))) for zi in z])
    pdf = np.exp(-0.5 * z ** 2) / np.sqrt(2.0 * np.pi)
    return imp * cdf + sd * pdf


# ==========================================================================
# The search
# ==========================================================================
def checkpoint_path(arm: str) -> Path:
    return CKPT_DIR / f"{arm}.jsonl"


def _pid_alive(pid: int) -> bool:
    import os
    try:
        os.kill(pid, 0)
    except (OSError, ProcessLookupError):
        return False
    return True


@contextlib.contextmanager
def arm_lock(arm: str):
    """Refuse to run an arm that another process is already running.

    TWO WRITERS APPENDING TO ONE CHECKPOINT PRODUCE A SEARCH NOBODY PERFORMED. This
    stopped being hypothetical the moment a detached run died quietly and a second
    party relaunched it: had the first still been alive, both would have appended to
    `<arm>.jsonl` and the interleaved file would describe a trajectory neither
    process took. The replay check would eventually catch it, but at the cost of the
    whole run -- and a guard that catches a problem three hours later is worth less
    than one that prevents it at the start.

    Advisory and self-clearing: a lock whose pid is gone is stale and is taken over,
    because a crashed run must not require a human to unstick it.
    """
    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    lock = CKPT_DIR / f"{arm}.lock"
    if lock.exists():
        try:
            other = int(lock.read_text().split()[0])
        except (ValueError, IndexError):
            other = -1
        if other > 0 and other != os.getpid() and _pid_alive(other):
            raise SystemExit(
                f"REFUSING: arm {arm!r} is already being run by pid {other}. Two "
                f"processes appending to {lock.with_suffix('.jsonl').name} would "
                f"interleave into a search neither of them performed. Wait for it, or "
                f"kill it and re-run -- the checkpoint makes that cost one evaluation.")
        print(f"   [{arm}] taking over a stale lock from pid {other} (not running)")
    lock.write_text(f"{os.getpid()}\n")
    try:
        yield
    finally:
        try:
            if lock.exists() and lock.read_text().split()[0] == str(os.getpid()):
                lock.unlink()
        except OSError:                                    # pragma: no cover
            pass


def load_checkpoint(arm: str) -> list[dict]:
    p = checkpoint_path(arm)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def optimise(arm: str, n_evals: int, rng: np.random.Generator,
             progress: bool = True) -> list[dict]:
    """Run one arm. Returns every evaluation in order, including the failures.

    RESUME, NOT RESTART. Each evaluation is appended to `autotune/<arm>.jsonl` the
    moment it completes, and a re-run replays the search rather than repeating it:
    3.8 hours of CPU is too much to lose to a host that sleeps, and a checkpoint is
    far cheaper than one lost run.

    THE REPLAY IS VERIFIED, NOT ASSUMED. Resuming an optimizer is not like resuming a
    loop: the next point depends on every previous point through the surrogate, so a
    resume that silently drew a different candidate set would continue a DIFFERENT
    search under the same name. So the replay redraws each acquisition step from the
    same seeded stream, recomputes the point it would have chosen, and asserts it
    matches the one on disk. If it ever does not, the run refuses rather than
    quietly producing a search nobody performed.
    """
    dim = len(space(arm))
    X, y, rows = [], [], []
    done = load_checkpoint(arm)
    if done and progress:
        print(f"   [{arm}] resuming: {len(done)} evaluation(s) on disk")

    # THE FIRST POINT IS THE SHIPPED CONFIGURATION WHERE ONE EXISTS. A tuner whose
    # design never visits the system's current settings cannot report an improvement
    # ON THEM without an extra assumption; starting there makes the comparison direct.
    seeds_x = []
    sp = shipped_point(arm)
    if sp is not None:
        seeds_x.append(sp)
    while len(seeds_x) < N_INITIAL:
        seeds_x.append(rng.random(dim))

    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    for i in range(n_evals):
        if i < len(seeds_x):
            x = np.clip(seeds_x[i], 0.0, 1.0)
            how = "initial"
        else:
            gp = GP().fit(np.asarray(X), np.asarray(y))
            cand = rng.random((N_ACQ_CANDIDATES, dim))
            mean, sd = gp.predict(cand)
            ei = expected_improvement(mean, sd, float(np.min(y)))
            x = cand[int(np.argmax(ei))]
            how = "acquisition"

        if i < len(done):
            # REPLAY: the rng has been advanced identically above, so the point this
            # step would choose must equal the point on disk. Verified, not assumed.
            r = done[i]
            stored = np.asarray(r["x"], float)
            if not np.allclose(stored, np.asarray(x, float), atol=1e-12):
                raise SystemExit(
                    f"REFUSING to resume {arm}: replaying evaluation {i} chose a "
                    f"different point than the checkpoint records. The search on disk "
                    f"is not the search this run would perform, so continuing it would "
                    f"produce a trajectory nobody actually ran. Delete "
                    f"{checkpoint_path(arm).name} to start over.")
            X.append(stored)
            y.append(r["cost"])
            rows.append(r)
            if progress:
                print(f"   [{arm}] {i + 1:2d}/{n_evals} {r['how']:11s} "
                      f"cost={r['cost']:.6f}  (resumed)", flush=True)
            continue

        t0 = time.perf_counter()
        r = OBJ.evaluate(arm, to_params(arm, x))
        r["eval_index"] = i
        r["how"] = how
        r["wall_s"] = time.perf_counter() - t0
        r["x"] = [float(v) for v in np.asarray(x, float)]
        # APPENDED BEFORE ANYTHING ELSE HAPPENS. A checkpoint written at the end of a
        # batch is a checkpoint that loses the batch.
        with open(checkpoint_path(arm), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        X.append(x)
        y.append(r["cost"])          # THE ONLY FIELD THE SEARCH READS
        rows.append(r)
        if progress:
            print(f"   [{arm}] {i + 1:2d}/{n_evals} {how:11s} cost={r['cost']:.6f} "
                  f"J={r['cost_raw_J']:.4f}  p95_err={r['perr_p95_at_120s_m']:9.2f} m  "
                  f"never_settled={r['n_never_settled']:3d}  {r['wall_s']:.1f}s",
                  flush=True)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evals", type=int, default=30, help="evaluations per arm")
    ap.add_argument("--arms", nargs="*", default=list(OBJ.ARMS))
    # NOT EMITTING IS THE DEFAULT (Maestro, 2026-08-25). The authoritative
    # `13_autotune` cache is written by `13_autotune_emit.py`, which folds in the gate
    # verdicts; this runner can only produce a SEARCH-ONLY view of the same name, so a
    # bare re-run here used to overwrite 150 keys of gated result with a subset that
    # has no verdicts in it. A destructive default guarded by a flag nobody remembers
    # to pass is not a guard.
    ap.add_argument("--emit", action="store_true",
                    help="write the search-only cache (REFUSES unless the held-out "
                         "gate record exists; the authoritative cache comes from "
                         "13_autotune_emit.py)")
    args = ap.parse_args(argv)

    unknown = [a for a in args.arms if a not in OBJ.PARAM_SPACE]
    if unknown:
        raise SystemExit(
            f"unknown arm(s) {unknown}. The objective declares "
            f"{sorted(OBJ.PARAM_SPACE)}. An arm is registered by simulation-expert in "
            f"`autotune_objective.PARAM_SPACE`; this runner's checkpointing, per-arm "
            f"rng and pid lock then cover it with no further change, and `cost_basis` "
            f"classifies it from its own parameters.")
    print(f"== Ch13 auto-tuner ==  arms {args.arms}, {args.evals} evaluations each")
    print("   cost bases  "
          + ", ".join(f"{a}: {cost_basis(a)}" for a in args.arms))
    if len({cost_basis(a) for a in args.arms}) > 1:
        print("   NOTE: these arms do NOT share a cost basis. Costs are within-arm "
              "only (CH13-R6); across arms compare perr_p95_at_120s_m and "
              "n_never_settled.")
    print(f"   objective seeds {OBJ.OBJECTIVE_SEEDS}  holdout seeds {OBJ.HOLDOUT_SEEDS}")
    A: dict = {}
    all_rows: list[dict] = []
    # BOTH ARMS SHARE ONE BASELINE, AND THE OBJECTIVE REFUSES TO PRETEND OTHERWISE.
    # `baseline_evaluation("with_p0")` raises by design: there is no single shipped
    # P0, because it is a property of each cell's declared prior rather than of the
    # filter. So the shipped configuration is scored ONCE, under `process_only`, and
    # both arms are read against it -- which is correct rather than a workaround,
    # since the two arms are the SAME FILTER at its shipped settings and differ only
    # in what the search is allowed to vary.
    #
    # That refusal is a good error: it made an implicit assumption ("every arm has a
    # baseline") fail loudly at the arm boundary instead of quietly scoring arm 2
    # against a fabricated starting point. It cost one crashed run and bought a
    # correct provenance key.
    base = OBJ.baseline_evaluation(BASELINE_ARM)
    for arm in args.arms:
        with arm_lock(arm):
            rows = optimise(arm, args.evals, arm_rng(arm))
        all_rows.extend(rows)
        best = min(rows, key=lambda r: r["cost"])
        A[f"headline__{arm}__best_cost"] = np.asarray(best["cost"])
        A[f"headline__{arm}__best_params_json"] = np.str_(json.dumps(best["params"]))
        A[f"headline__{arm}__n_evals"] = np.asarray(len(rows))
        A[f"headline__{arm}__baseline_cost"] = np.asarray(base["cost"])
        A[f"headline__{arm}__cost_basis"] = np.str_(cost_basis(arm))
        A[f"headline__{arm}__cost_comparable_with"] = np.asarray(
            [a for a in args.arms if cost_basis(a) == cost_basis(arm)], dtype=object)
        # CH13-R6 REACHES INSIDE A KEY THAT LOOKS PURELY WITHIN-ARM, which is why the
        # audit was worth doing rather than assuming. `cost_improvement` is baseline
        # minus best, and the baseline is scored with P0 held at the shipped per-cell
        # value. For an arm that VARIES P0, its best sits on a different denominator
        # from that baseline, so the subtraction crosses two cost bases: a cross-arm
        # comparison wearing a per-arm name. Withheld as NaN with its reason beside it
        # rather than published as a number nobody can use.
        same_basis = cost_basis(arm) == cost_basis(BASELINE_ARM)
        A[f"headline__{arm}__cost_improvement"] = np.asarray(
            base["cost"] - best["cost"] if same_basis else float("nan"))
        A[f"headline__{arm}__cost_improvement_is_interpretable"] = np.asarray(same_basis)
        if not same_basis:
            A[f"headline__{arm}__cost_improvement_withheld_reason"] = np.str_(
                "NaN by CH13-R6. This arm varies P0_pos, which enters S, the cost "
                "denominator, so its cost moves directly with the parameter under "
                "search. The shared baseline is scored at the shipped per-cell P0, on "
                "the other basis, so baseline minus best would subtract two "
                "incomparable quantities. Compare this arm to the others on "
                "perr_p95_at_120s_m and n_never_settled only.")
        A[f"headline__{arm}__best_perr_p95_at_120s_m"] = np.asarray(best["perr_p95_at_120s_m"])
        A[f"headline__{arm}__best_n_never_settled"] = np.asarray(best["n_never_settled"])
        A[f"headline__{arm}__baseline_perr_p95_at_120s_m"] = np.asarray(
            base["perr_p95_at_120s_m"])
        A[f"headline__{arm}__baseline_n_never_settled"] = np.asarray(base["n_never_settled"])
        # THE QUESTION THIS ARM EXISTS TO ASK, computed per arm and published whether
        # or not it fires: did the tuner improve its own cost while making the thing
        # the cost is a proxy FOR worse?
        A[f"headline__{arm}__cost_minimized_while_error_grew"] = np.asarray(bool(
            best["cost"] < base["cost"]
            and best["perr_p95_at_120s_m"] > base["perr_p95_at_120s_m"]))

    for key in ("cost", "cost_raw_J", "perr_p95_at_120s_m", "perr_p50_at_120s_m",
                "n_never_settled", "n_anis_winsorized", "wall_s"):
        A[f"eval_{key}"] = np.asarray([r[key] for r in all_rows])
    A["eval_arm"] = np.asarray([r["arm"] for r in all_rows], dtype=object)
    A["eval_index"] = np.asarray([r["eval_index"] for r in all_rows])
    A["eval_how"] = np.asarray([r["how"] for r in all_rows], dtype=object)
    A["eval_params_json"] = np.asarray([json.dumps(r["params"]) for r in all_rows],
                                       dtype=object)

    # SHARED-BASELINE PROVENANCE, as named keys so a chapter can cite them rather
    # than describe them (Maestro, 2026-08-25).
    A["headline__cost_bases"] = np.str_(json.dumps(
        {a: cost_basis(a) for a in args.arms}, sort_keys=True))
    A["headline__costs_are_cross_arm_comparable"] = np.asarray(
        len({cost_basis(a) for a in args.arms}) == 1)
    A["headline__cross_arm_comparison_rule"] = np.str_(
        "MAESTRO RULING CH13-R6: costs are NEVER comparable across arms with different "
        "cost bases. P0_pos enters S, the cost denominator, so an arm that varies it "
        "moves its own cost directly. Across bases, compare ONLY perr_p95_at_120s_m and "
        "n_never_settled. Within a basis costs are comparable, and "
        "headline__<arm>__cost_comparable_with lists which arms share one.")
    A["headline__baseline_shared_across_arms"] = np.asarray(True)
    A["headline__baseline_source_arm"] = np.str_(BASELINE_ARM)
    A["headline__baseline_shared_reason"] = np.str_(
        f"Both arms are read against ONE baseline, scored under {BASELINE_ARM!r}. "
        f"`with_p0` has no shipped P0 to score: the initial position covariance is a "
        f"property of each cell's declared prior, not of the filter, so there is no "
        f"single configuration to call 'as shipped' for that arm. The objective "
        f"REFUSES to evaluate a baseline for it rather than inventing one. This is "
        f"correct rather than a workaround: the two arms are the same filter at its "
        f"shipped settings and differ only in what the search may vary, so a single "
        f"baseline is the honest comparison point for both. The winsorizing limit is "
        f"shared for the same reason and comes from the same population.")
    A["headline__n_arms"] = np.asarray(len(args.arms))
    A["headline__winsor_limit"] = np.asarray(all_rows[0]["winsor_limit"])
    A["headline__objective_seeds"] = np.asarray(list(OBJ.OBJECTIVE_SEEDS))
    A["headline__holdout_seeds"] = np.asarray(list(OBJ.HOLDOUT_SEEDS))
    A["headline__cost_minimized_while_error_grew"] = np.asarray(bool(any(
        bool(A[f"headline__{arm}__cost_minimized_while_error_grew"])
        for arm in args.arms)))
    A["seed"] = np.asarray(SEED)
    A["span"] = np.str_(
        f"Bayesian optimization over {len(args.arms)} parameter space(s) "
        f"({', '.join(args.arms)}), {args.evals} evaluations each. Every evaluation "
        f"scores ALL {len(OBJ.CC.CELLS)} initial-condition cells at seeds "
        f"{list(OBJ.OBJECTIVE_SEEDS)} ({len(OBJ.CC.CELLS) * len(OBJ.OBJECTIVE_SEEDS)} "
        f"starts) of book/code/ch12/case/case_core.py. Seeds "
        f"{list(OBJ.HOLDOUT_SEEDS)} are HELD OUT of the objective entirely and are "
        f"where the winner is validated through the frozen gate. Synthetic "
        f"scenarios; no real data and no model calls.")
    A["data_source"] = np.str_("synthetic (Ch10's initial-condition sweep, re-run)")
    A["licence"] = np.str_("MIT, with the rest of book/code/")
    A["definitions"] = np.str_(json.dumps({
        "cost": "log(1 + J) where J is the mean over starts of |ANIS/3 - 1| on the "
                "position innovation, each start's ANIS winsorized at the baseline "
                "population's 99th percentile. TRUTH-FREE: a device has the "
                "innovation stream. THE ONLY FIELD THE OPTIMIZER READS.",
        "perr_p95_at_120s_m": "EVALUATION ONLY, never in the cost. Uses the reference "
                              "trajectory, which a device does not have.",
        "n_never_settled": "EVALUATION ONLY. Ch10's settle definition.",
        "process_only": "the arm whose search space does NOT contain the fix: the "
                        "defect is an initial covariance and this arm searches "
                        "process noise. Expected to fail, and its failing is the "
                        "measurement.",
        "with_p0": "the same tuner with P0_pos reachable.",
        "how": "`initial` = the seeded design (its first point is the shipped "
               "configuration where the arm defines one); `acquisition` = chosen by "
               "expected improvement over the GP surrogate.",
        "cost_minimized_while_error_grew": "TRUE when an arm improved its own cost "
                                           "while the position error it is a proxy "
                                           "for got worse. A consistency cost is "
                                           "minimizable by making the filter "
                                           "uninformative, so this is computed and "
                                           "published whether or not it fires.",
        "cost_basis": "which arms may have their costs compared (CH13-R6). P0_pos "
                      "enters S, the cost denominator, so an arm that varies it moves "
                      "its own cost directly. DERIVED from the parameter space rather "
                      "than listed, so a new arm lands in the right group without "
                      "anybody remembering to classify it. Across bases, compare only "
                      "perr_p95_at_120s_m and n_never_settled.",
        "cost_improvement": "baseline minus best, and NaN for any arm whose cost basis "
                            "differs from the baseline's: that subtraction crosses two "
                            "bases and is a cross-arm comparison wearing a per-arm "
                            "name. cost_improvement_is_interpretable says which arms "
                            "carry a real number here.",
        "baseline_shared_across_arms": "TRUE. The shipped configuration is scored "
                                       "ONCE, under `process_only`, and both arms' "
                                       "`baseline_cost` and `cost_improvement` are "
                                       "read against it. `with_p0` has no shipped P0 "
                                       "-- it is per-cell -- and the objective raises "
                                       "rather than invent one. Cite "
                                       "`headline__baseline_source_arm` and "
                                       "`headline__baseline_shared_reason`.",
        "surrogate": "plain Gaussian process, RBF kernel, lengthscale by marginal "
                     "likelihood over an eight-value grid, expected-improvement "
                     "acquisition over 4096 random candidates. The literature's "
                     "Student-t variants handle heavy tails in the surrogate; this "
                     "objective handles them upstream instead, by winsorizing and "
                     "taking log(1+J). The difference is stated rather than elided.",
    }))
    A["how_to_read"] = np.str_(
        "(0) EVERY ARM'S BEST IS READ AGAINST THE SHIPPED CONFIGURATION, not against "
        "its own first sample: an optimizer always improves on its own first draw and "
        "that is not the same as improving on the system. BOTH ARMS SHARE ONE "
        "BASELINE, scored under `process_only`, because `with_p0` has no shipped P0 to "
        "score -- it is a property of each cell's prior. See "
        "`headline__baseline_shared_reason`.\n"
        "(1) THE COST IS TRUTH-FREE AND THE VERDICT IS NOT. Read "
        "`*__best_perr_p95_at_120s_m` and `*__best_n_never_settled` beside every cost: "
        "an arm that wins on cost and loses on error has demonstrated the failure mode "
        "this arm was built to look for, and `*__cost_minimized_while_error_grew` says "
        "so as a boolean.\n"
        "(1a) COSTS DO NOT CROSS ARMS THAT DO NOT SHARE A BASIS (CH13-R6). `P0_pos` "
        "sits in the cost denominator, so an arm searching it moves its own cost. "
        "Compare such arms only on `perr_p95_at_120s_m` and `n_never_settled`. "
        "`headline__cost_bases` says which arm is on which basis, and "
        "`headline__costs_are_cross_arm_comparable` is False whenever more than one "
        "basis is present.\n"
        "(2) `process_only` IS EXPECTED TO FAIL and its failure is a measurement about "
        "parameter lists, not about Bayesian optimization.\n"
        "(3) THE OBJECTIVE SAW TWO SEEDS AND THE GATE SEES SIX IT NEVER SAW. A tuner "
        "scored on the data it optimized against is scored on nothing.\n"
        "(4) THIRTY EVALUATIONS IS A SMALL BUDGET and a null result here is a null "
        "result at this budget, on this space, with this surrogate.")
    A["git_commit"] = np.str_(_git_commit())

    if not args.emit:
        print("\nnothing written (emitting is opt-in: pass --emit, and see "
              "13_autotune_emit.py for the authoritative cache)")
        return 0
    gate_record = CKPT_DIR / "holdout_gate.json"
    if not gate_record.exists():
        raise SystemExit(
            f"REFUSING to write {CACHE}: no held-out gate record at "
            f"{gate_record.relative_to(CODE.parents[1])}. This runner can only produce "
            f"a SEARCH-ONLY view -- best cost, best params, the evaluation trace -- "
            f"with no gate verdict in it, and writing that over the authoritative "
            f"cache would replace a gated result with a subset of itself. Run "
            f"13_autotune_gate.py first, or use 13_autotune_emit.py, which is the "
            f"authoritative writer.")
        
    simcache.require_span(CACHE, A)
    np.savez(simcache.DATA_DIR / f"{CACHE}.npz", **A)
    scalars = {k: (float(np.asarray(A[k])) if np.asarray(A[k]).dtype.kind in "fiub"
                   else str(np.asarray(A[k])))
               for k in sorted(A) if k.startswith("headline__")
               and np.asarray(A[k]).ndim == 0}

    # U4: AN ARRAY-VALUED HEADLINE MUST NOT VANISH SILENTLY. The scalar filter
    # above is right -- `headline_numbers` is what a reader QUOTES -- but a key
    # dropped without trace is indistinguishable from a key that was never
    # emitted, and that cost Ch11 a demo whose own headline could not be read.
    # So the NAMES of the dropped ones ship, pointing at the npz.
    not_scalar = sorted(k for k in A if k.startswith("headline__")
                        and np.asarray(A[k]).ndim != 0)
    (simcache.DATA_DIR / f"{CACHE}.prov.json").write_text(json.dumps({
        "figure": "sec:sl-wins (the fourth arm, CH13-R3 / Neo R4)",
        "script": "book/code/ch13/13_autotune.py",
        "produced_from": ["book/code/ch13/autotune_objective.py (objective, metrics "
                          "and parameter space: simulation-expert)",
                          "book/code/ch12/case/case_core.py (the sweep)"],
        "cached_arrays": f"book/figures/data/{CACHE}.npz",
        "kind": str(A["data_source"]),
        "licence": str(A["licence"]),
        "span": str(A["span"]),
        "seed": int(SEED),
        "definitions": json.loads(str(A["definitions"])),
        "how_to_read": str(A["how_to_read"]),
        "headline_numbers": scalars,
        "headline_numbers_not_scalar": not_scalar,
    }, indent=2) + "\n")
    print(f"\nwrote book/figures/data/{CACHE}.npz + .prov.json")
    for arm in args.arms:
        print(f"   {arm:14s} best cost {float(A[f'headline__{arm}__best_cost']):.6f} "
              f"(baseline {float(A[f'headline__{arm}__baseline_cost']):.6f})  "
              f"p95 err {float(A[f'headline__{arm}__best_perr_p95_at_120s_m']):.2f} m "
              f"(baseline {float(A[f'headline__{arm}__baseline_perr_p95_at_120s_m']):.2f})  "
              f"never-settled {int(A[f'headline__{arm}__best_n_never_settled'])}"
              f" (baseline {int(A[f'headline__{arm}__baseline_n_never_settled'])})")
    return 0


def _git_commit() -> str:
    import subprocess
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                           text=True, cwd=str(CODE.parents[1]), timeout=10)
        return r.stdout.strip() or "unknown"
    except Exception:                                          # pragma: no cover
        return "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
