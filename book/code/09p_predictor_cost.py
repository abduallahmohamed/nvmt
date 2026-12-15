"""`09p_predictor_cost` -- what a forecast costs (`sec:mp-device`, `tab:mp-device`).

    python3 book/code/09p_predictor_cost.py               # full
    NVMT_FAST=1 python3 book/code/09p_predictor_cost.py   # smoke arm

TWO COLUMNS THAT ANSWER DIFFERENT QUESTIONS, AND THE TABLE MUST NOT AVERAGE THEM
--------------------------------------------------------------------------------
Parameters, multiply-accumulates and the peak activation working set are COUNTED.
They follow from the shapes, they are ours to state exactly, and they are properties
of the METHOD. Latency is MEASURED on one host on one run, and it is a property of an
IMPLEMENTATION: the classical roll-out is a NumPy reference implementation stepping a
small matrix in a Python loop, and the forecast head is a fused Torch forward pass.

THE DEFECT SABLE PREDICTED BEFORE ANY NUMBER EXISTED, AND ITS GUARD
-------------------------------------------------------------------
On a laptop CPU the Python loop can easily time SLOWER than the network, and this
table would then print, in the chapter whose thesis is that the classical arm is
nearly free, that constant velocity costs more than a neural network. That conclusion
would be an artefact of interpreter overhead.

The guard runs AFTER the cache is written, so the evidence survives even when it
fires: the ordering of the arms by `mmacs_per_forecast` is compared against the
ordering by `latency_ms_p50`, and `latency_ordering_contradicts_macs` is published
EITHER WAY -- as a boolean, plus the two orderings themselves, so a reader never has
to take the boolean on trust. When it is true the prose MAY NOT RANK THE ARMS BY
LATENCY: it ranks by multiply-accumulates, which is an architectural fact, and reports
the latency as what this implementation on this host did.

ENERGY STAYS BLANK, with the reason in the cell (CH7-R3.6): a measured energy figure
needs a rig this book does not have, and a blank cell is never estimated.
"""
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prediction import core as C                          # noqa: E402
from prediction import corpora as CO                      # noqa: E402
from prediction import head as HD                         # noqa: E402
from prediction import rungs as RG                        # noqa: E402
from prediction import sidecar as SC                      # noqa: E402
from sim import learned_motion as L                       # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402

FAST = os.environ.get("NVMT_FAST") == "1"
NAME = "09p_predictor_cost_fast" if FAST else "09p_predictor_cost"   # LITERAL

N_REPEATS = 20 if FAST else 200           # protocol 5: at least 200, warm-up discarded
N_WARMUP = 5 if FAST else 20
H_SHORT_S, H_LONG_S = RG.H_SHORT_S, RG.H_LONG_S
SETTINGS = {"h_short": H_SHORT_S, "h_long": H_LONG_S}

# The arms this cache costs. `tab:mp-device` prints two of them (the classical
# roll-out `cv` and the forecast head) at two horizon settings, which is its four
# rows; the cache carries every standalone arm so the table reads keys rather than
# being typed.
CLASSICAL_ARMS = ("hold", "stationary", "cv", "ca", "singer", "ct")
HEAD_ARMS = ("learned_head",)
FLOAT64_BYTES, FLOAT32_BYTES = 8, 4

HEADLINE_FAMILIES = {
    "*__params*": "trainable parameters for a learned arm, ANALYTIC and framework "
        "counts published separately and asserted equal; for a classical rung, the "
        "number of stated process-noise constants it carries.",
    "*__mmacs_per_forecast": "millions of multiply-accumulates for ONE forecast at "
        "that setting, counted from the shapes. An architectural fact and THE COLUMN "
        "THE PROSE RANKS BY.",
    "*__macs*": "the same count unscaled, and its backbone/head split.",
    "*__peak_activation_bytes": "the working set live at once, at the arm's own dtype.",
    "*__activation_dtype": "which dtype that is; the two arms do not share one.",
    "*__latency_ms_*": "wall-clock per forecast on ONE host on ONE run. P50 and P90, "
        "never a bare mean: a forecaster that misses its deadline one time in ten "
        "misses it. A property of an IMPLEMENTATION, not of the method.",
    "*__n_substeps": "the classical roll-out's integration grid; its cost is linear in "
        "this, which is why its latency grows with the horizon and the head's does not.",
    "*__substep_s": "the sub-step of that grid.",
    "*__n_state": "the roll-out's state dimension.",
    "*__rungs_*": "how many ladder rungs fall at or below the setting, and how many "
        "the head EMITS regardless.",
    "*__n_repeats": "timing repeats behind the percentiles.",
    "*__warmup_discarded": "warm-up passes thrown away before timing.",
    "latency_ordering_*": "THE GUARD. Whether the arm ordering by multiply-accumulates "
        "and by measured latency disagree, recorded EITHER WAY with both orderings "
        "beside it. When true the prose MAY NOT RANK THE ARMS BY LATENCY.",
    "energy_*": "BLANK ON PURPOSE (CH7-R3.6), with the reason in the cell.",
    "host": "the machine.",
    "part_class": "laptop-class CPU, NOT an embedded part.",
    "runtime": "interpreter and framework versions.",
    "device": "cpu.",
    "activation_dtype": "the per-arm dtypes, stated together.",
    "n_repeats": "repeats per cell.",
    "warmup_discarded": "warm-up passes discarded per cell.",
    "runtime_conditions": "the shared-host caveat in full: no exclusive-idle "
        "guarantee, no controlled speed ranking, no rerun selected for a good time.",
    "implementation_caveat": "a classical arm's latency is a property of an "
        "implementation. This is a KEY because a latency number travels without its "
        "caption.",
    "scaling_note": "what is measured against horizons and what is STATED but not "
        "measured against agents.",
    "h_*_s": "the two named horizon settings.",
    "*_absent_by_design": "quantities this cache deliberately does NOT carry, and why.",
}


def _git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).parent),
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unavailable"


def _thread_env() -> dict:
    keys = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
    return {k: os.environ.get(k, "unset") for k in keys}


def _rollout_macs(n_state: int, dim: int, n_steps: int) -> int:
    """ANALYTIC multiply-accumulate count for a classical roll-out.

    Per sub-step the roll-out does one state propagation (`F @ x`, n^2) and two
    n x n matrix products for the covariance (`F @ Qacc` and the result times `F.T`,
    2 n^3), plus `Phi = F @ Phi` (another n^3). Per HORIZON rung it forms the
    displacement blocks, which are dim x n times n x n times n x dim (2 n^2 dim) three
    times over. Counted from the shapes the code actually uses, which is why
    `n_state` is read from the model rather than assumed.
    """
    per_step = n_state ** 2 + 3 * n_state ** 3
    per_rung = 3 * (2 * n_state ** 2 * dim)
    return int(n_steps * per_step + per_rung)


def _time_callable(fn, *, repeats: int, warmup: int) -> dict:
    for _ in range(warmup):
        fn()
    samples = np.empty(repeats)
    for i in range(repeats):
        t0 = time.perf_counter()
        fn()
        samples[i] = (time.perf_counter() - t0) * 1e3
    return {"latency_ms_p50": float(np.percentile(samples, 50)),
            "latency_ms_p90": float(np.percentile(samples, 90)),
            "latency_ms_min": float(samples.min()),
            "latency_ms_mean": float(samples.mean()),
            "n_repeats": int(repeats), "warmup_discarded": int(warmup)}


def _classical_row(arm, setting_h, tuned, anchor_fn):
    ladder = tuple(h for h in C.HORIZON_LADDER_S if h <= setting_h + 1e-9)
    kw = {} if arm == "hold" else dict(tuned[arm])
    if arm == "hold":
        f = C.hold_forecaster(ladder, dim=2, sigma_m=1.0)
        n_state, n_steps = 0, 0
        macs = 0
        params = 1                     # the stated sigma; a hold has no fitted state
    else:
        f = C.classical_forecaster(arm, anchor=anchor_fn, horizons_s=ladder, dim=2,
                                   model_kwargs=kw)
        x0 = f.rung.make_state(np.zeros(2), np.zeros(2), 2)
        n_state = int(x0.size)
        n_steps = int(np.ceil(setting_h / C.DEFAULT_STEP_S))
        macs = _rollout_macs(n_state, 2, n_steps)
        # A classical rung's "parameters" are its stated process-noise constants,
        # counted rather than left implicit: a rung with one tuned density is not the
        # same object as one with a density and a turn-rate variance.
        params = len(kw) + len(f.rung.extra_var)
    timing = _time_callable(lambda: f(0.0), repeats=N_REPEATS, warmup=N_WARMUP)
    # working set: the state, the transition, the accumulated process noise and the
    # anchor covariance live at once, at float64.
    act_elems = (n_state + 3 * n_state ** 2) if n_state else 4
    return {
        "params": int(params),
        "params_framework": int(params),
        "mmacs_per_forecast": float(macs / 1e6),
        "macs_per_forecast": int(macs),
        "peak_activation_bytes": int(act_elems * FLOAT64_BYTES),
        "activation_dtype": "float64 (NumPy reference implementation)",
        "n_state": int(n_state), "n_substeps": int(n_steps),
        "substep_s": float(C.DEFAULT_STEP_S),
        "rungs_answered": len(ladder),
        **timing,
    }


def _head_row(setting_h, backbone, head, norm, hcfg, x_window):
    import torch
    n_rungs_total = len(hcfg.horizons_s)
    n_rungs = len([h for h in hcfg.horizons_s if h <= setting_h + 1e-9])
    cost = L.static_cost(length=int(x_window.shape[-1]))
    embed = HD.embedding_dim(backbone)
    head_macs = embed * hcfg.hidden + hcfg.hidden * n_rungs_total * 4
    head_params = (embed * hcfg.hidden + hcfg.hidden
                   + hcfg.hidden * n_rungs_total * 4 + n_rungs_total * 4)
    bb_params = int(sum(p.numel() for p in backbone.parameters()))
    hd_params = int(sum(p.numel() for p in head.parameters()))
    # The analytic count is CROSS-CHECKED against the framework's own count and both
    # are published, exactly as 08:1248-1259 did it. A count nobody checked is a
    # claim; two counts that agree are a measurement of the claim.
    if head_params != hd_params:
        raise SystemExit(f"analytic head parameter count {head_params} disagrees with "
                         f"the framework's {hd_params}; one of them is wrong and "
                         "neither may be printed until they agree")
    if int(cost["params"]) != bb_params:
        raise SystemExit(f"analytic backbone parameter count {cost['params']} "
                         f"disagrees with the framework's {bb_params}")
    xn = torch.from_numpy(norm.apply(x_window))
    backbone.eval(); head.eval()

    def once():
        with torch.no_grad():
            e = HD.window_embedding(backbone, xn)
            head(e)
    timing = _time_callable(once, repeats=N_REPEATS, warmup=N_WARMUP)
    macs = int(cost["macs"] + head_macs)
    act = int(cost["peak_activation_elems"] + embed + hcfg.hidden
              + n_rungs_total * 4)
    return {
        "params": int(bb_params + hd_params),
        "params_framework": int(bb_params + hd_params),
        "params_backbone": int(bb_params), "params_head": int(hd_params),
        "params_analytic_backbone": int(cost["params"]),
        "params_analytic_head": int(head_params),
        "mmacs_per_forecast": float(macs / 1e6),
        "macs_per_forecast": int(macs),
        "macs_backbone": int(cost["macs"]), "macs_head": int(head_macs),
        "peak_activation_bytes": int(act * FLOAT32_BYTES),
        "activation_dtype": "float32 (Torch)",
        "n_state": 0, "n_substeps": 0, "substep_s": float("nan"),
        "rungs_answered": int(n_rungs),
        "rungs_emitted": int(n_rungs_total),
        **timing,
    }


def compute() -> dict:
    import torch
    suffix = "_fast" if FAST else ""
    backbone_path = HD.backbone_path(fast=FAST)
    head_path = Path(DATA_DIR) / f"{HD.HEAD_CKPT['pedestrian']}{suffix}.pt"
    backbone, norm, _meta = L.load_checkpoint(backbone_path)
    head, hcfg, _hrec = HD.load_head_checkpoint(head_path)
    tuning = RG.frozen_tuning("ped", fast=FAST)
    tuned = tuning["bare"]

    # One real window and one real anchor, so the measured pass is the pass the
    # chapter ships rather than a synthetic stand-in of it.
    rec = CO.load_ped_record(RG.corpus_spec("ped", fast=FAST)["test_labels"][0])
    ws_by, _tracks = RG.windows_per_record([rec], frame_sign=(1.0, -1.0, -1.0))
    ws = ws_by[rec.label]
    x_window = np.asarray(ws.x[:1], np.float32)
    res = CO.run_tracker(rec, CO.ped_cfg())
    anchor_fn = CO.tracker_anchor(res)
    t_anchor = float(RG.anchors_of(ws)[len(ws) // 2])

    def anchor_at_zero(_t, dim):
        return anchor_fn(t_anchor, dim)
    anchor_at_zero.label = anchor_fn.label

    out, rows = {}, {}
    for setting, h in SETTINGS.items():
        for arm in CLASSICAL_ARMS:
            rows[(arm, setting)] = _classical_row(arm, h, tuned, anchor_at_zero)
        for arm in HEAD_ARMS:
            rows[(arm, setting)] = _head_row(h, backbone, head, norm, hcfg, x_window)

    for (arm, setting), row in rows.items():
        for k, v in row.items():
            key = f"{arm}__{setting}__{k}"
            out[key] = v if not isinstance(v, str) else str(v)

    # --- the guard, run AFTER every number exists, and RECORDED either way ------
    fired = {}
    for setting in SETTINGS:
        arms = [a for a in CLASSICAL_ARMS + HEAD_ARMS
                if rows[(a, setting)]["macs_per_forecast"] > 0]
        by_macs = sorted(arms, key=lambda a: rows[(a, setting)]["macs_per_forecast"])
        by_lat = sorted(arms, key=lambda a: rows[(a, setting)]["latency_ms_p50"])
        fired[setting] = by_macs != by_lat
        out[f"{setting}__arm_order_by_macs"] = np.array(by_macs, dtype=object)
        out[f"{setting}__arm_order_by_latency_p50"] = np.array(by_lat, dtype=object)
        out[f"{setting}__latency_ordering_contradicts_macs"] = bool(fired[setting])
    out["latency_ordering_contradicts_macs"] = bool(any(fired.values()))
    out["latency_ordering_guard_fired"] = bool(any(fired.values()))
    out["latency_ordering_guard_note"] = (
        "The guard compares the arm ordering by mmacs_per_forecast against the "
        "ordering by latency_ms_p50, at each horizon setting, and is recorded EITHER "
        "WAY so a reader never takes the boolean on trust: both orderings are "
        "published beside it. WHEN IT IS TRUE the prose MAY NOT RANK THE ARMS BY "
        "LATENCY. It ranks by multiply-accumulates, which is an architectural fact, "
        "and reports the latency as what this implementation on this host did. The "
        "cause is interpreter overhead: the classical roll-out is a NumPy reference "
        "implementation stepping a small matrix in a Python loop and the head is a "
        "fused Torch forward pass. `hold` is excluded from both orderings because it "
        "does no arithmetic at all (zero multiply-accumulates), so it has no place "
        "in an ordering by them."
        + (" MEASURED THIS RUN: THE GUARD FIRED." if any(fired.values())
           else " MEASURED THIS RUN: the two orderings AGREE, so the guard cost "
                "nothing and says so."))

    # MP-R18 item 8: a checkpoint carries its metadata inside the .pt, so the artifact
    # that consumes one records its hash. It matters more here than anywhere: this
    # cache's parameter and multiply-accumulate counts are properties OF THOSE WEIGHTS.
    out["consumed_checkpoints"] = json.dumps(
        HD.checkpoint_digests([head_path, backbone_path]), sort_keys=True)
    out["consumed_checkpoint_weights"] = json.dumps(
        HD.checkpoint_weight_digests([head_path, backbone_path]), sort_keys=True)
    out["arms"] = np.array(list(CLASSICAL_ARMS + HEAD_ARMS), dtype=object)
    out["settings"] = np.array(list(SETTINGS), dtype=object)
    out["h_short_s"], out["h_long_s"] = float(H_SHORT_S), float(H_LONG_S)
    out["table_rows"] = json.dumps({
        "tab:mp-device prints four rows": "the classical roll-out at h_short and "
            "h_long, and the forecast head at h_short and h_long. The classical "
            "roll-out row takes the BARE `cv` arm and the forecast head row takes "
            "`learned_head`. No `oracle_` row exists here or may be added: an oracle "
            "twin differs from its bare arm ONLY IN DIET, and diet changes what an "
            "arm SCORES and nothing about what it COSTS. Four identical rows would "
            "imply a second implementation exists.",
        "row_to_key": {
            "classical roll-out, h_short": "cv__h_short__*",
            "classical roll-out, h_long": "cv__h_long__*",
            "forecast head, h_short": "learned_head__h_short__*",
            "forecast head, h_long": "learned_head__h_long__*"},
    }, sort_keys=True)

    # --- host and runtime conditions, in the canonical 09_methods form ---------
    out["host"] = f"{platform.machine()} {platform.system()} {platform.release()}"
    out["part_class"] = (
        "laptop-class CPU, NOT an embedded part. Every latency here is a "
        "laptop-CPU number and is not a claim about a microcontroller or a phone; "
        "sec:mm-embedded's costing method is the one to reach for when a part is "
        "named.")
    out["runtime"] = f"CPython {platform.python_version()}, PyTorch {torch.__version__}"
    out["device"] = "cpu"
    out["activation_dtype"] = (
        "float32 for the learned arm (Torch); float64 for the classical arms (the "
        "NumPy reference implementation). The two columns are not the same dtype and "
        "the peak working sets are not comparable without saying so.")
    out["n_repeats"] = int(N_REPEATS)
    out["warmup_discarded"] = int(N_WARMUP)
    out["thread_env"] = json.dumps(_thread_env(), sort_keys=True)
    out["git_head"] = _git_head()
    # TWO DECLARED ABSENCES. A missing key reads as an oversight unless the artifact
    # says otherwise, and both of these are absent for the same reason: a cost run has
    # no population. It scores nothing and is compared against nothing.
    out["holdout_level_absent_by_design"] = (
        "A COST RUN HAS NO HOLDOUT. Nothing here is scored against a reference, so "
        "there is no population to hold out and no leak a split could prevent: the "
        "counts are analytic properties of the shipped architectures and the latencies "
        "are wall-clock on one host. The learned arm's own holdout is published by "
        "09p_horizon, which is where its ACCURACY lives.")
    out["truth_grade_absent_by_design"] = (
        "A COST RUN HAS NO TRUTH. No quantity here is an error against a reference, so "
        "there is nothing for a truth grade to grade. The one real ULISS window and "
        "the one real tracker anchor exist so the timed pass is the pass the chapter "
        "ships, not so anything is scored.")
    out["energy_j_per_forecast"] = float("nan")
    out["energy_note"] = (
        "BLANK ON PURPOSE (CH7-R3.6). A measured energy figure needs a rig this book "
        "does not have, and a blank cell is never estimated. The cell carries this "
        "reason rather than a number.")
    out["scaling_note"] = (
        "Time against the NUMBER OF HORIZONS is MEASURED here: the classical arm "
        "pays for more sub-steps at a longer horizon while the head answers the "
        "whole ladder in one pass, so its latency is horizon-independent BY "
        "CONSTRUCTION (same forward pass, a wider output row). Time against the "
        "NUMBER OF TRACKED AGENTS is STATED AS LINEAR AND NOT MEASURED, because this "
        "book has one platform and an unmeasured claim gets no number.")
    out["implementation_caveat"] = (
        "A classical arm's latency is a property of an IMPLEMENTATION, not of the "
        "method. tab:mp-device is the most quotable object in this chapter and a "
        "latency number travels without its caption, so this sentence is a key.")
    out["runtime_conditions"] = (
        f"Timings from ONE measured run on {out['host']} under {out['runtime']}, "
        f"{N_REPEATS} repeats per cell with {N_WARMUP} warm-up passes discarded, "
        f"thread limits {json.dumps(_thread_env(), sort_keys=True)}. Other work was "
        "running on this machine during the session that produced this cache. There "
        "is NO exclusive idle-host guarantee, NO controlled algorithm speed ranking, "
        "and NO rerun was selected for a favourable time. These numbers describe what "
        "this implementation did on this host on this run and nothing more.")
    out["definitions"] = json.dumps({
        "consumed_checkpoint_weights": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
        "consumed_checkpoints": "{filename: sha256} for every model checkpoint this "
            "emitter OPENED (MP-R18 item 8). The counts below are properties of those "
            "exact weights, so the hash is part of the claim.",
        "params": "trainable parameters for a learned arm, cross-checked between the "
            "ANALYTIC count and the framework's own and asserted equal before "
            "anything is written; for a classical rung, the number of stated "
            "process-noise constants it carries, counted rather than left implicit.",
        "mmacs_per_forecast": "millions of multiply-accumulates for ONE forecast at "
            "that horizon setting, counted analytically from the shapes the code "
            "actually uses. An architectural fact and the column the prose ranks by.",
        "peak_activation_bytes": "the working set live at once, at the arm's own "
            "dtype, which is stated per arm because the two arms do not share one.",
        "latency_ms_p50 / latency_ms_p90": "wall-clock per forecast, P50 and P90 over "
            f"{N_REPEATS} repeats with warm-up discarded. NEVER a bare mean: a "
            "forecaster that misses its deadline one time in ten misses it, and a "
            "mean hides exactly that.",
        "n_substeps / substep_s": "the classical roll-out's integration grid. Its "
            "cost is linear in the number of sub-steps, which is why its latency "
            "grows with the horizon and the head's does not.",
        "rungs_answered": "how many ladder rungs fall at or below this setting. The "
            "head EMITS all four whatever the setting (rungs_emitted), so its cost "
            "is horizon-independent by construction.",
        "hold": "does no arithmetic: zero multiply-accumulates, and it is excluded "
            "from the MAC ordering for that reason rather than ranked at zero.",
    }, sort_keys=True)
    out["how_to_read"] = json.dumps({
        "counted_vs_measured": "parameters, multiply-accumulates and the working set "
            "are COUNTED and are properties of the method. Latency is MEASURED on one "
            "host on one run and is a property of an implementation. The table must "
            "not average the two columns; they answer different questions.",
        "latency_ordering_contradicts_macs": bool(out["latency_ordering_guard_fired"]),
        "latency_ordering_note": out["latency_ordering_guard_note"],
        "energy": out["energy_note"],
        "agents": out["scaling_note"],
    }, sort_keys=True)
    out["span_integers_not_counts"] = np.array([50], dtype=int)
    out["span"] = (
        f"ANALYTIC counts plus ONE measured timing run: {len(CLASSICAL_ARMS) + len(HEAD_ARMS)} "
        f"standalone forecaster arms at two horizon settings (h_short = {H_SHORT_S:g} s, "
        f"h_long = {H_LONG_S:g} s), {N_REPEATS} repeats per cell with {N_WARMUP} "
        f"warm-up passes discarded, on {out['host']} under {out['runtime']}, device "
        f"{out['device']}. The learned arm is the shipped pedestrian head over the "
        f"frozen Chapter 8 backbone, timed on one REAL 1 s window; the classical arms "
        f"are timed on one REAL tracker-posterior anchor. Counts are exact; timings "
        f"describe one run on a shared host with no exclusive-idle guarantee. Energy "
        f"is blank with its reason (CH7-R3.6)"
        + (" -- SMOKE ARM, no number from it may be printed" if FAST else ""))
    out["is_a_measurement"] = not FAST
    return out


def _sha(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_prov(d: dict) -> Path:
    here = Path(__file__).resolve()
    root = here.parents[2]
    sources = [here, here.parent / "prediction" / "core.py",
               here.parent / "prediction" / "head.py",
               here.parent / "prediction" / "rungs.py",
               here.parent / "sim" / "learned_motion.py"]
    arms = [str(a) for a in d["arms"]]
    prov = {
        "figure": NAME,
        "script": str(here.relative_to(root)),
        "cached_arrays": f"book/figures/data/{NAME}.npz",
        "span": d["span"],
        "definitions": json.loads(str(d["definitions"])),
        "how_to_read": json.loads(str(d["how_to_read"])),
        "table_rows": json.loads(str(d["table_rows"])),
        "model": {
            "consumed_checkpoints": json.loads(str(d["consumed_checkpoints"])),
            "consumed_checkpoint_weights": json.loads(
                str(d["consumed_checkpoint_weights"])),
            "weight_hash_note": "{filename: sha256 of the WEIGHTS ALONE} (simulation-expert's proposal, MP-R18 item 8 extended). A `.pt` pickles weights AND metadata, so writing one provenance field changes the file's bytes while the model is unchanged. READ THE PAIR: file hash differs and weight hash matches means a METADATA-ONLY REWRITE; both differ means a RETRAIN.",
            "checkpoint_hash_note":
                "MP-R18 item 8. A trained checkpoint carries its metadata INSIDE the "
                ".pt (Chapter 8's convention) and has no .prov.json of its own, so "
                "every artifact that consumes one records its SHA256 here. It matters "
                "most in this cache, whose parameter and multiply-accumulate counts "
                "are properties of those exact weights.",
        },
        "host": str(d["host"]), "part_class": str(d["part_class"]),
        "runtime": str(d["runtime"]), "device": str(d["device"]),
        "activation_dtype": str(d["activation_dtype"]),
        "n_repeats": int(d["n_repeats"]),
        "warmup_discarded": int(d["warmup_discarded"]),
        "runtime_conditions": str(d["runtime_conditions"]),
        "energy_note": str(d["energy_note"]),
        "implementation_caveat": str(d["implementation_caveat"]),
        "latency_ordering_contradicts_macs": bool(
            d["latency_ordering_contradicts_macs"]),
        "latency_ordering_guard_note": str(d["latency_ordering_guard_note"]),
        "data_source": {
            "kind": "mixed",
            "datasets": ["analytic counts from the shipped architectures",
                         "one real ULISS window and one real tracker anchor for the "
                         "timed pass (Fu et al. 2023, DOI 10.57745/ZCBIIB)"],
            "licence": "Etalab Open Licence 2.0 (ULISS)",
            "cite": "fu2023uliss",
        },
        "headline_numbers": SC.scalars_matching(d, HEADLINE_FAMILIES),
        "headline_definitions": SC.family_definitions(HEADLINE_FAMILIES, d),
        "headline_note":
            "the whole cost table for every arm at both settings, plus the guard's "
            "verdict and the conditions the timings were taken under.",
        "absent_by_design": {
            "holdout_level": str(d["holdout_level_absent_by_design"]),
            "truth_grade": str(d["truth_grade_absent_by_design"]),
        },
        "source_sha256": {str(p_.relative_to(root)): _sha(p_)
                          for p_ in sources if p_.exists()},
        "is_a_measurement": bool(d["is_a_measurement"]),
    }
    out = Path(DATA_DIR) / f"{NAME}.prov.json"
    prov["emission"] = SC.emission_stamp()        # MP-R21: emission id at emit time
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span(NAME, d)
    np.savez(Path(DATA_DIR) / f"{NAME}.npz", **d)
    print(f"wrote {Path(DATA_DIR) / (NAME + '.npz')}")
    print(f"wrote {write_prov(d)}")
    print(f"\nhost: {d['host']}   runtime: {d['runtime']}   device: {d['device']}")
    for setting in ("h_short", "h_long"):
        print(f"\n--- {setting} = {float(d[setting + '_s']):g} s")
        print(f"{'arm':>14} {'params':>9} {'peak act B':>11} {'MMACs':>10} "
              f"{'P50 ms':>9} {'P90 ms':>9}")
        for arm in [str(a) for a in d["arms"]]:
            p = f"{arm}__{setting}__"
            print(f"{arm:>14} {int(d[p + 'params']):9d} "
                  f"{int(d[p + 'peak_activation_bytes']):11d} "
                  f"{d[p + 'mmacs_per_forecast']:10.5f} "
                  f"{d[p + 'latency_ms_p50']:9.4f} {d[p + 'latency_ms_p90']:9.4f}")
        print(f"   by MACs   : {list(d[setting + '__arm_order_by_macs'])}")
        print(f"   by latency: {list(d[setting + '__arm_order_by_latency_p50'])}")
        print(f"   guard fired: "
              f"{bool(d[setting + '__latency_ordering_contradicts_macs'])}")
    print(f"\nlatency_ordering_contradicts_macs (any setting): "
          f"{bool(d['latency_ordering_contradicts_macs'])}")
    if FAST:
        print("\nSMOKE ARM: no number above may be printed in the book.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
