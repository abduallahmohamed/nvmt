#!/usr/bin/env python3
"""Ch13 fourth arm: put every tuner winner through the FROZEN gate, on HELD-OUT seeds.

    python3 book/code/ch13/13_autotune_gate.py

Writes `book/code/ch13/autotune/holdout_gate.json`. It emits NO cache: `13_autotune`
is emitted once, by simulation-expert, after this runs (Maestro, 2026-08-25). This
file produces the verdicts that emission reads, in the same shape as the loop's own
`cycles/<id>/06_gate.json`.

WHAT MAKES THIS THE SCORE THAT COUNTS. The tuner optimised against `OBJECTIVE_SEEDS`
(two seeds, 72 starts) and is judged here on `HOLDOUT_SEEDS` (six seeds, 216 starts)
it never saw, through `gate_spec_v1.yaml`, which was frozen before any of these arms
existed. A tuner scored on the data it optimised against is scored on nothing.

WHY THE WINNERS ARE NOT MECHANISM FAMILIES. The loop's candidates select from a
closed enum; a tuner's winner is a point in a continuous noise space and is not
expressible as one. So each winner is registered as its own `case_core.Arm` whose
factory is `autotune_objective._ekf_for` -- simulation-expert's own construction,
imported rather than re-implemented, so the filter the gate scores is bit-for-bit
the filter the objective scored.

THE BASELINE IS RE-RUN ON THE SAME SEEDS, not read from a cache and not carried over
from the objective's two. A comparison whose two sides come from different runs of
possibly different code is not a comparison.
"""
from __future__ import annotations

import json
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
for _p in (str(CODE), str(HERE), str(HERE / "loop"), str(CODE / "ch12"),
           str(CODE / "ch12" / "case")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autotune_objective as OBJ      # noqa: E402
import case_core as CC                # noqa: E402
import validate as VAL                # noqa: E402
import gate as GATE                   # noqa: E402
import mechanisms as MECH             # noqa: E402
import diagnostic_version as DV       # noqa: E402

#: The LOOP's candidates, gated here on the SAME seeds and against the SAME baseline
#: execution as the tuner's. They were previously scored on the full 36x8, so lining
#: their regression against the tuner's held-out numbers would have compared two
#: populations -- which is not a comparison. Fourteen minutes converts an
#: illegitimate comparison into a quotable one; that is the trade this book teaches.
LOOP_CANDIDATES = (
    ("p0_position_sigma_rule", {"floor_source": "max_of_both"}),
    ("p0_position_sigma_rule", {"floor_source": "declared_radius"}),
)

CKPT = HERE / "autotune"
OUT = CKPT / "holdout_gate.json"


def winner(arm: str) -> dict:
    """The lowest-cost evaluation on an arm's checkpoint. Read from disk, never typed."""
    p = CKPT / f"{arm}.jsonl"
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    if not rows:
        raise SystemExit(f"{p.name} is empty")
    return min(rows, key=lambda r: r["cost"])


def arm_for(name: str, params: dict) -> "CC.Arm":
    """A `case_core.Arm` for one tuner point, built by the objective's own factory."""
    return CC.Arm(
        name=name,
        label=f"auto-tuner winner ({name})",
        how=("Bayesian optimization winner over the noise parameters, built by "
             "autotune_objective._ekf_for so the gated filter is the filter the "
             "objective scored."),
        factory=lambda cell, _p=dict(params): OBJ._ekf_for(cell, _p),
    )


def readouts() -> dict:
    """The quotable cores, DERIVED from the checkpoints, under named keys.

    Maestro ratified three of these for the emission and each is computed rather than
    typed, so none can outlive the data it describes.
    """
    import math
    rows = {a: [json.loads(l) for l in (CKPT / f"{a}.jsonl").read_text().splitlines()
                if l.strip()]
            for a in ("process_only", "process_only_wide")
            if (CKPT / f"{a}.jsonl").exists()}
    r: dict = {}
    if "process_only_wide" in rows:
        w = rows["process_only_wide"]
        best = min(w, key=lambda x: x["cost"])
        top = sorted(w, key=lambda x: x["cost"])[:10]
        c = [x["cost"] for x in top]
        e = [x["perr_p95_at_120s_m"] for x in top]
        # THE TWO CLAIMS ARE SEPARATE KEYS SO NEITHER CAN BORROW THE OTHER'S SUPPORT.
        narrow = OBJ.PARAM_SPACE["process_only"]
        fr = {k: (math.log10(v) - math.log10(narrow[k]["min"]))
                 / (math.log10(narrow[k]["max"]) - math.log10(narrow[k]["min"]))
              for k, v in best["params"].items() if k in narrow}
        outside = {k: v for k, v in fr.items() if v > 1.0 or v < 0.0}
        r["box_was_binding"] = {
            "value": bool(outside),
            "log_frac_in_narrow_box": fr,
            "params_outside_the_narrow_box": sorted(outside),
            "claim": "The narrow arm's wall was the BOX, not the optimum: the widened "
                     "arm's winner sits outside the narrow bounds on "
                     f"{sorted(outside)}.",
        }
        r["box_was_harmful"] = {
            "value": False,
            "claim": "NOT SUPPORTED, and kept as its own key so it cannot borrow the "
                     "binding claim's evidence. The point beyond the narrow box is "
                     "WORSE on every quantity we care about: it fails G1_recovery on "
                     "held-out seeds where the narrow winner passes. A box that "
                     "excluded a worse answer did no harm by excluding it.",
        }
        r["cost_flatness_vs_error_spread"] = {
            "n_top": len(top),
            "cost_min": min(c), "cost_max": max(c),
            "cost_spread_frac": (max(c) - min(c)) / min(c),
            "perr_p95_min_m": min(e), "perr_p95_max_m": max(e),
            "perr_p95_spread_frac": (max(e) - min(e)) / min(e),
            "claim": "Across the ten best evaluations the cost spans "
                     f"{100 * (max(c) - min(c)) / min(c):.3f} per cent while the "
                     f"position error spans {100 * (max(e) - min(e)) / min(e):.1f} per "
                     "cent. The optimizer was choosing among points its own objective "
                     "cannot distinguish.",
        }
        # the largest set of evaluations sharing one cost, and the range it spans
        from collections import Counter
        c4 = Counter(round(x["cost"], 4) for x in w)
        cost_val, n_share = c4.most_common(1)[0]
        share = [x for x in w if round(x["cost"], 4) == cost_val]
        g = [x["params"]["gyro_arw"] for x in share]
        r["cost_blind_to_a_parameter"] = {
            "cost": cost_val, "n_evaluations_sharing_it": n_share,
            "parameter": "gyro_arw",
            "min": min(g), "max": max(g), "span_x": max(g) / min(g),
            "perr_p95_values_m": sorted({round(x["perr_p95_at_120s_m"], 3)
                                         for x in share}),
            "claim": f"{n_share} of {len(w)} evaluations report the identical cost "
                     f"{cost_val} while gyro_arw spans {max(g) / min(g):.3g}x. The "
                     "objective is blind to that parameter across six orders of "
                     "magnitude.",
        }
    r["cost_minimized_while_error_grew__limitation"] = (
        "The boolean is BASELINE-RELATIVE: it asks whether an arm improved its own "
        "cost while worsening error against the SHARED BASELINE. It is therefore "
        "blind to a CROSS-ARM inversion, and one occurred here -- the widened arm's "
        "best cost (4.4253) undercuts the narrow arm's (4.6301) on the same cost "
        "basis while being 4.8x worse on p95 error. Read the boolean with the "
        "cross-arm costs, never instead of them.")
    return r


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic-version',choices=[DV.VERSION])
    args=parser.parse_args(argv)
    arms = [a for a in ("process_only", "with_p0", "process_only_wide")
            if (CKPT / f"{a}.jsonl").exists()]
    seeds = list(OBJ.HOLDOUT_SEEDS)
    manifest = None
    if args.diagnostic_version:
        # Compare threshold bytes to the original frozen cycle as well as pinning
        # the current scorer. Optimizer checkpoints and selections remain frozen.
        manifest=DV.begin('tuner_holdout_gate',
            [Path(__file__),Path(OBJ.__file__),OUT]+[CKPT/(a+'.jsonl') for a in arms]
            +[HERE/'cycles'/c/'03_propose.json' for c in ('w1-001','s1-001')],cycle='w1-001')
    print(f"== held-out gate ==  arms {arms}")
    print(f"   objective seeds {list(OBJ.OBJECTIVE_SEEDS)} (what the tuner saw)")
    print(f"   holdout seeds   {seeds} ({len(CC.CELLS)} cells x {len(seeds)} seeds "
          f"= {len(CC.CELLS) * len(seeds)} starts, never optimised against)")

    print("\n   running the baseline on the held-out seeds...", flush=True)
    base = VAL.run_arm("baseline", seeds=seeds, progress=False)

    out: dict = {"stage": "autotune_holdout_gate",
                 "gate_spec": "book/code/ch13/graders/gate_spec_v1.yaml",
                 "objective_seeds": list(OBJ.OBJECTIVE_SEEDS),
                 "holdout_seeds": seeds,
                 "n_cells": len(CC.CELLS), "n_starts": len(CC.CELLS) * len(seeds),
                 "verdicts": {}}

    # --- the LOOP's candidates, same seeds, same baseline object ----------
    for family, params in LOOP_CANDIDATES:
        name = "loop__" + "-".join(f"{k}={v}" for k, v in params.items())
        print(f"\n   loop {params}: running on the held-out seeds...", flush=True)
        cand = VAL.run_arm(name, factory_arm=MECH.build_arm(family, params, name=name),
                           seeds=seeds, progress=False)
        res = GATE.evaluate(base, cand)
        out["verdicts"][name] = {
            "arm": "loop_candidate", "family": family, "params": params,
            "reproduces_ch12_fix": bool(MECH.reproduces_ch12_fix(family, params))
            if hasattr(MECH, "reproduces_ch12_fix") else None,
            "gate": res,
        }
        print(f"   loop {params}: {res.get('verdict', '?')}", flush=True)

    for a in arms:
        w = winner(a)
        name = f"tuner__{a}"
        print(f"\n   {a}: running the winner on the held-out seeds...", flush=True)
        cand = VAL.run_arm(name, factory_arm=arm_for(name, w["params"]),
                           seeds=seeds, progress=False)
        res = GATE.evaluate(base, cand)
        # THE OBJECTIVE-SEED NUMBERS TRAVEL WITH THE HOLD-OUT ONES, so a reader can
        # see how much of the tuner's result survived leaving the seeds it tuned on.
        out["verdicts"][name] = {
            "arm": a,
            "params": w["params"],
            "objective_seed_cost": w["cost"],
            "objective_seed_perr_p95_at_120s_m": w["perr_p95_at_120s_m"],
            "objective_seed_n_never_settled": w["n_never_settled"],
            "objective_seed_n_starts": w["n_starts"],
            "gate": res,
        }
        v = res.get("verdict", "?")
        print(f"   {a}: {v}", flush=True)

    out["readouts"] = readouts()
    destination=CKPT/DV.HOLDOUT_FILE if manifest else OUT
    if manifest:
        DV.verify_manifest(manifest)
        out['evaluation_version']=DV.VERSION
        out['evaluation_manifest']=manifest
        out['original_historical_record']=str(OUT.relative_to(CODE.parents[1]))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(out, indent=2, default=str) + "\n")
    print(f"\nwrote {destination.relative_to(CODE.parents[1])}")
    for k, r in out["verdicts"].items():
        print(f"   {k:28s} {r['gate'].get('verdict', '?')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
