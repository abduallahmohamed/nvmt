#!/usr/bin/env python3
"""Ch5 fig:gnss-case-study + tab:gnss-case-study: synthetic per-environment GNSS
horizontal error, before conditioning and among retained finite positive-trust fixes.
Produces book/figures/data/05_case_study.npz. The raw and retained populations differ;
lower retained P50/P90 combine re-solving with selection, not paired per-epoch gains.
The open-sky maximum increases. Read accuracy together with the retained fraction.

The per-satellite simulator supplies exact injected truth and controlled multipath
(open sky, suburban, urban canyon), informed by the cited GNSS error literature.
No real corpus is read by this experiment. The GSDC-2021 loader and access are
available, but a real-data conditioning evaluation is a separate experiment, not an
automatic replacement for this synthetic result. GSDC-2021 has no dense urban canyon.

Run:  python3 book/code/05_case_study.py   [NVMT_FAST=1]  [BOOK_REFRESH_DATA=1]
"""
import json
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sim import cache, gnss_conditioning as GC       # noqa: E402

# `NVMT_DATA_DIR` redirects every WRITE, matching `sim/cache.py`. Without it a
# `pytest` run publishes straight into the committed directory: the redirect is
# only as wide as its narrowest writer, and this one was narrower than the cache
# module beside it. That is how `01_mag_calibration_table.csv` drifted twice
# during unrelated runs (2026-08-25). The READ dir (committed origins, `IN_DIR`
# where a script has one) is deliberately NOT redirected.
FIGDATA = Path(os.environ.get("NVMT_DATA_DIR")
               or HERE.parent / "figures" / "data")
FAST = os.environ.get("NVMT_FAST", "0") == "1"
SEED = 20260714


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE), text=True).strip()
    except Exception:
        return "unknown"


def compute():
    n_epoch = 150 if FAST else 500
    cond = GC.GNSSConditioner()
    out = {}
    for env in GC.ENVIRONMENTS:
        raw, con, flagged = [], [], 0
        for s in range(n_epoch):
            sat, pr, el, cn0, pt, mp = GC.simulate_gnss_epoch(env, seed=SEED + s)
            raw.append(np.linalg.norm((GC.solve_position(sat, pr)[0] - pt)[:2]))
            r = cond.condition_epoch(sat, pr, el, cn0)
            if np.isfinite(r.position).all() and r.trust > 0:
                con.append(np.linalg.norm((r.position - pt)[:2]))
            else:
                flagged += 1
        raw = np.array(raw); con = np.array(con)
        out[f"{env}_raw_p50p90max"] = np.array([np.percentile(raw, 50), np.percentile(raw, 90), raw.max()])
        out[f"{env}_cond_p50p90max"] = np.array([np.percentile(con, 50), np.percentile(con, 90), con.max()])
        out[f"{env}_raw_err"] = np.sort(raw)[::max(1, len(raw) // 300)]     # for the CDF
        out[f"{env}_cond_err"] = np.sort(con)[::max(1, len(con) // 300)]
        out[f"{env}_flagged_frac"] = float(flagged / n_epoch)
    out["environments"] = list(GC.ENVIRONMENTS.keys())
    out["n_epoch"] = n_epoch
    # R4.18 span (Nova, 2026-08-26). WRITTEN from what this emitter actually includes, not
    # generated. The third sentence is the load-bearing one: raw and conditioned percentiles in
    # the same row are computed over DIFFERENT populations, which is invisible in the printed
    # table and is exactly the defect R4.18 exists to surface.
    out["span"] = (
        f"{'FAST/smoke' if FAST else 'FULL'} arm: {n_epoch} simulated GNSS epochs PER ENVIRONMENT "
        f"across {len(GC.ENVIRONMENTS)} environments ({', '.join(GC.ENVIRONMENTS)}), "
        f"{n_epoch * len(GC.ENVIRONMENTS)} epochs in total. kind=synthetic: "
        f"sim.gnss_conditioning.simulate_gnss_epoch with exact injected truth and a controlled "
        f"multipath model; no real corpus is read (a separate real-data evaluation is outside this experiment). "
        f"Seeds {SEED}..{SEED + n_epoch - 1}, and THE SAME SEED SET IS REUSED FOR EVERY "
        f"ENVIRONMENT, so the environments are seed-paired rather than independent draws. "
        f"THE TWO ARMS OF EACH ROW COVER DIFFERENT POPULATIONS: every *_raw_* statistic is over "
        f"all {n_epoch} epochs, while every *_cond_* statistic is over ONLY those epochs for which "
        f"the conditioner returned a finite fix with trust>0. The excluded remainder is reported as "
        f"*_flagged_frac, so a conditioned percentile is a survivor-subset statistic and is NOT "
        f"paired epoch-for-epoch with the raw one beside it. The stored *_raw_err and *_cond_err "
        f"arrays are sorted and DECIMATED to roughly 300 points for plotting; every scalar "
        f"percentile above is computed over the full population, not over the decimated array."
    )
    return out


def main():
    print(f"=== 05_case_study (FAST={FAST}) ===  [synthetic per-satellite ladder; no real corpus read]")
    sfx = "_fast" if FAST else ""
    d = cache.cache("05_case_study" + sfx, compute)
    print("  per-environment horizontal error (m), RAW vs RETAINED [P50/P90/max], + retained count and flagged frac:")
    for env in [str(e) for e in d["environments"]]:
        raw = np.asarray(d[f"{env}_raw_p50p90max"]); con = np.asarray(d[f"{env}_cond_p50p90max"])
        fl = float(np.asarray(d[f"{env}_flagged_frac"]))
        retained = int(round(int(d["n_epoch"])*(1-fl)))
        print(f"    {env:13s}: RAW {raw[0]:.1f}/{raw[1]:.1f}/{raw[2]:.0f}  ->  RETAINED {con[0]:.1f}/{con[1]:.1f}/{con[2]:.0f}"
              f"  (retained {retained}/{int(d['n_epoch'])}; flagged {100*fl:.1f}%)")
    print("  Conditioned summaries cover retained finite positive-trust fixes only; raw summaries cover all epochs.")
    print("  Lower retained P50/P90 combine selection with re-solving; they do not measure paired gains or whole-distribution improvement.")
    if not FAST:
        (FIGDATA / "05_case_study.prov.json").write_text(json.dumps({
            "figure": "fig:gnss-case-study / tab:gnss-case-study", "script": "book/code/05_case_study.py",
            "cached_arrays": "book/figures/data/05_case_study.npz",
            "data_source": {"kind": "synthetic",
                            "generator": "sim.gnss_conditioning.simulate_gnss_epoch (per-satellite, exact truth)",
                            "disclosure": "Synthetic per-environment scenario with exact injected truth; "
                                          "no real corpus is read. Raw statistics cover every epoch; conditioned "
                                          "statistics cover only finite positive-trust fixes. Lower retained P50/P90 "
                                          "combine re-solving with selection, not paired gains; the open-sky "
                                          "maximum increases. GSDC-2021 access and loader are available, but a "
                                          "real evaluation is a separate experiment and that corpus has no dense urban canyon.",
                            "method": "5-defense ladder: C/N0+elev mask, weighting, DOP gate, RAIM/FDE, Huber WLS"},
            "span": str(d["span"]),
            "producer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "populations": {env: {
                "raw_epochs": int(d["n_epoch"]),
                "retained_epochs": int(round(int(d["n_epoch"])*(1-float(d[f"{env}_flagged_frac"])))),
                "retained_fraction": 1-float(d[f"{env}_flagged_frac"]),
                "raw_p50p90max_m": np.asarray(d[f"{env}_raw_p50p90max"]).tolist(),
                "retained_p50p90max_m": np.asarray(d[f"{env}_cond_p50p90max"]).tolist()
            } for env in [str(e) for e in d["environments"]]},
            "seed": SEED, "git_commit": _git()}, indent=2))
    print("\nDone.")


if __name__ == "__main__":
    main()
