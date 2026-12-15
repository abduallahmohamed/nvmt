#!/usr/bin/env python3
"""Gate a cycle's admitted candidates on the FULL sweep and write its `06_gate.json`.

    python3 book/code/ch13/13_gate_cycle.py --cycle s1-001 --cross-check w1-001

Generic over cycles: it reads the candidates out of `<cycle>/03_propose.json` rather
than from anything typed here, so re-running a funnel changes what this scores
without anybody editing this file.

WHY IT LIVES AT `book/code/ch13/` AND NOT UNDER `loop/`. Every file under
`book/code/ch13/loop/` and `book/code/ch13/graders/` is inside
`surface.EVALUATION_SURFACE`, and the surface includes a DIRECTORY PREFIX -- so
adding a new file there would move `grader_sha` and VOID every cycle frozen against
it, including the two this script exists to compare. A tool that scores a cycle must
not be able to invalidate it by existing.

THE CROSS-CHECK IS THE POINT OF THE `--cross-check` FLAG. Two cycles that proposed
the SAME (family, params) must receive the SAME verdict: the sweep is deterministic
and the gate is frozen. If they agree, that is a determinism result worth a key. If
they disagree, that is a finding about the gate or the machinery and it is much more
important than the verdict itself, so it is reported as a mismatch rather than
smoothed into an average.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
for _p in (str(CODE), str(HERE), str(HERE / "loop"), str(CODE / "ch12"),
           str(CODE / "ch12" / "case")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import freeze as FREEZE               # noqa: E402
import validate as VAL                # noqa: E402
import gate as GATE                   # noqa: E402
import mechanisms as MECH             # noqa: E402
import case_core as CC                # noqa: E402
import diagnostic_version as DV       # noqa: E402

CYCLES = HERE / "cycles"


def distinct_candidates(cycle: str) -> list[dict]:
    """Every DISTINCT admitted (family, params) in a cycle, in signature order.

    Distinct rather than per-call: the gate scores an ARM, and two calls proposing
    the same arm are one thing to run. The per-call counts stay in the propose
    record where they belong.
    """
    rec = json.loads((CYCLES / cycle / "03_propose.json").read_text())
    seen: dict[str, dict] = {}
    for r in rec.get("candidates", []):
        if not r.get("admitted"):
            continue
        c = r["candidate"]
        sig = r.get("signature") or json.dumps(
            {"kind": c["kind"], "params": c["params"]}, sort_keys=True)
        seen.setdefault(sig, {"signature": sig, "family": c["kind"],
                              "params": c["params"], "n_calls": 0})
        seen[sig]["n_calls"] += 1
    return [seen[k] for k in sorted(seen)]


def _identities(signature, entry: dict, key: str) -> set:
    """EVERY identity this record can offer, not the best one.

    A first version returned the RICHEST available form -- structured (family,
    params) when present, a normalised key otherwise. That fails exactly when it
    matters: the two records being compared come from different authors, so one side
    carried structure and the other did not, each computed a different KIND of
    identity, and nothing matched. An identity function that depends on how much the
    record happens to know cannot compare records that know different amounts.

    So every form is emitted and two records match if their identity sets intersect.
    """
    out = set()
    fam, params = entry.get("family"), entry.get("params")
    if fam is None and signature:
        try:
            d = json.loads(signature)
            fam, params = d.get("kind"), d.get("params")
        except (TypeError, ValueError):
            pass
    if fam is not None and params is not None:
        out.add(json.dumps({"kind": fam, "params": params}, sort_keys=True))
        # the same thing spelled the way a key spells it
        out.add((fam + "-" + "-".join(f"{k}-{v}" for k, v in sorted(params.items())))
                .lower())
    out.add(key.replace("cand__", "").replace("=", "-").replace("__", "-").lower())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cycle", required=True)
    ap.add_argument("--diagnostic-version", choices=[DV.VERSION])
    ap.add_argument("--cross-check-only", action="store_true",
                    help="recompute the cross-check from the two committed gate "
                         "records; runs no sweep")
    ap.add_argument("--cross-check", default=None,
                    help="another cycle whose verdicts must agree on a shared signature")
    args = ap.parse_args(argv)
    gate_file = DV.GATE_FILE if args.diagnostic_version else "06_gate.json"

    if args.cross_check_only:
        if not args.cross_check:
            ap.error('--cross-check-only requires --cross-check')
        source=CYCLES / args.cycle / gate_file
        out = json.loads(source.read_text())
        _cross_check(out, args.cycle, args.cross_check, gate_file, local_path=source)
        if args.diagnostic_version:
            # Scored records may themselves be pinned by another evaluation's
            # manifest. Annotating one in place would invalidate that record after
            # an otherwise valid comparison. Publish a separate comparison result.
            destination=source.with_name(f'07_cross_check_{DV.VERSION}__{args.cross_check}.json')
            result={'stage':'cross_check','cycle_id':args.cycle,
                    'evaluation_version':DV.VERSION,'cross_check':out['cross_check']}
        else:
            destination=source;result=out
        destination.write_text(json.dumps(result, indent=2, default=str) + "\n")
        print(f"cross-check written to {destination}")
        return 0

    # THE FREEZE IS VERIFIED BEFORE SCORING, not after. A verdict produced against a
    # moved grader is not a verdict, and finding that out afterwards costs the run.
    manifest = None
    if args.diagnostic_version:
        inputs=[Path(__file__), CYCLES / args.cycle / '03_propose.json',
                CYCLES / args.cycle / '06_gate.json']
        if args.cross_check:
            comparison=CYCLES / args.cross_check / gate_file
            _verify_revised_record(json.loads(comparison.read_text()))
            inputs.append(comparison)
        manifest = DV.begin('cycle_gate',inputs,cycle=args.cycle)
        rec = json.loads(FREEZE.freeze_path(args.cycle).read_text())
    else:
        rec = FREEZE.verify(args.cycle)
    cands = distinct_candidates(args.cycle)
    print(f"== gating {args.cycle} ==  {len(cands)} distinct candidate(s), "
          f"{len(CC.CELLS)} cells x {len(CC.SEEDS)} seeds")
    print(f"   grader_sha {rec['grader_sha'][:16]}  packet_sha {rec['packet_sha'][:16]}")

    print("\n   baseline (re-run, not read from cache)...", flush=True)
    base = VAL.run_arm("baseline", progress=False)
    check = VAL.check_baseline(base)

    out = {"stage": "gate", "cycle_id": args.cycle,
           "gate_spec": rec["artifacts"]["gate_spec"]["path"],
           "grader_sha": rec["grader_sha"], "packet_sha": rec["packet_sha"],
           "n_cells": len(CC.CELLS), "n_seeds": len(CC.SEEDS),
           "baseline_check": check, "verdicts": {}}
    if manifest:
        out['evaluation_manifest'] = manifest
        out['evaluation_version'] = DV.VERSION
        out['historical_grader_sha'] = out.pop('grader_sha')
        out['grader_sha'] = manifest['manifest_sha256']

    for c in cands:
        name = ("cand__" + c["family"] + "__"
                + "-".join(f"{k}={v}" for k, v in sorted(c["params"].items())))
        print(f"\n   {name}...", flush=True)
        arm = MECH.build_arm(c["family"], c["params"], name=name)
        cand = VAL.run_arm(name, factory_arm=arm, seeds=None, progress=False,
                           mechanism=MECH.describe(c["family"], c["params"]))
        VAL.assert_book_arms_intact()
        res = GATE.evaluate(base, cand)
        out["verdicts"][name] = {
            "signature": c["signature"], "family": c["family"], "params": c["params"],
            "n_calls_proposing_it": c["n_calls"],
            "verdict": res.get("verdict"), "n_gates_failed": res.get("n_gates_failed"),
            "failed": res.get("failed"), "per_segment": res.get("per_segment"),
            "rollback": res.get("rollback"),
        }
        print(f"   {name}: {res.get('verdict')} ({res.get('n_gates_failed')} rungs)")

    # ---- cross-check -----------------------------------------------------
    if args.cross_check:
        _cross_check(out, args.cycle, args.cross_check, gate_file)

    if manifest:
        DV.verify_manifest(manifest)
    dest = CYCLES / args.cycle / gate_file
    dest.write_text(json.dumps(out, indent=2, default=str) + "\n")
    print(f"\nwrote {dest.relative_to(CODE.parents[1])}")
    return 0


def _verify_revised_record(record):
    if record.get('evaluation_version')!=DV.VERSION:
        raise RuntimeError('cross-check requires two explicitly revised evaluation records')
    DV.verify_manifest(record['evaluation_manifest'])


def _comparison_payload_sha(record):
    # Exclude the comparison annotation so adding it does not change the scored
    # record being compared. The complete input FILE bytes are pinned separately.
    payload={k:v for k,v in record.items() if k!='cross_check'}
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def _cross_check(out: dict, cycle: str, against: str, gate_file="06_gate.json", *, local_path=None) -> None:
    if True:
        other_path=CYCLES / against / gate_file
        other_bytes=other_path.read_bytes()
        other = json.loads(other_bytes)
        revised=gate_file==DV.GATE_FILE
        comparison_provenance=None
        if revised:
            _verify_revised_record(out)
            _verify_revised_record(other)
            local_payload_sha=_comparison_payload_sha(out)
            local_file_sha=DV.sha(local_path) if local_path is not None else None
            if local_path is not None:
                if _comparison_payload_sha(json.loads(local_path.read_text()))!=local_payload_sha:
                    raise RuntimeError('local comparison record changed before pinning')
            other_file_sha=hashlib.sha256(other_bytes).hexdigest()
            comparison_provenance={
                'meaning':'Both revised input records and evaluation manifests verified before and after comparison.',
                'local':{'path':str(local_path) if local_path is not None else None,
                         'input_kind':'existing record' if local_path is not None else 'newly evaluated in-memory record',
                         'record_sha256':local_file_sha,'scored_payload_sha256':local_payload_sha,
                         'evaluation_manifest':out['evaluation_manifest']},
                'other':{'path':str(other_path),'record_sha256':other_file_sha,
                         'scored_payload_sha256':_comparison_payload_sha(other),
                         'evaluation_manifest':other['evaluation_manifest']}}
        # MATCH ON A NORMALISED IDENTITY, NOT ON A KEY STRING. The other emitter is a
        # different author's and spells the same candidate
        # `...floor_source-max_of_both` where this one spells it
        # `...floor_source=max_of_both`. A key-equality match therefore found NOTHING
        # and reported `n_shared_signatures: 0` with `all_agree: null` -- which is the
        # correct failure (it did not claim agreement it had not checked) but is a
        # silent miss of a real comparison. Two emitters will always spell a name two
        # ways; compare identities, not spellings.
        by_sig_other = {}
        for k, v in other.get("verdicts", {}).items():
            for ident in _identities(v.get("signature"), v, k):
                by_sig_other[ident] = v
        checks = []
        for name, v in out["verdicts"].items():
            o = next((by_sig_other[i]
                       for i in _identities(v["signature"], v, name)
                       if i in by_sig_other), None)
            if o is None:
                continue
            agree = (str(o.get("verdict")) == str(v["verdict"])
                     and int(o.get("n_gates_failed", -1)) == int(v["n_gates_failed"]))
            checks.append({
                "signature": v["signature"], "this_cycle": cycle,
                "other_cycle": against,
                "this_verdict": v["verdict"], "other_verdict": o.get("verdict"),
                "this_n_gates_failed": v["n_gates_failed"],
                "other_n_gates_failed": o.get("n_gates_failed"),
                "agree": agree,
            })
        if revised:
            _verify_revised_record(out)
            _verify_revised_record(other)
            if _comparison_payload_sha(out)!=local_payload_sha:
                raise RuntimeError('local comparison payload changed during comparison')
            if DV.sha(other_path)!=other_file_sha:
                raise RuntimeError('other comparison record changed during comparison')
            if local_path is not None and DV.sha(local_path)!=local_file_sha:
                raise RuntimeError('local comparison record changed during comparison')
        out["cross_check"] = {
            "against": against,
            "n_shared_signatures": len(checks),
            "all_agree": all(c["agree"] for c in checks) if checks else None,
            "comparisons": checks,
            "how_to_read": (
                "Two cycles proposing the same (family, params) must receive the same "
                "verdict: the sweep is deterministic and the gate is frozen. AGREEMENT "
                "is a determinism result. DISAGREEMENT would be a finding about the "
                "gate or the machinery, and a more important one than either verdict, "
                "so it is reported as a mismatch rather than averaged away."),
        }
        if comparison_provenance is not None:
            out['cross_check']['provenance']=comparison_provenance
        for c in checks:
            print(f"\n   cross-check vs {against}: "
                  f"{c['this_verdict']}/{c['this_n_gates_failed']} vs "
                  f"{c['other_verdict']}/{c['other_n_gates_failed']}  "
                  f"{'AGREE' if c['agree'] else 'MISMATCH -- this is a finding'}")


if __name__ == "__main__":
    raise SystemExit(main())
