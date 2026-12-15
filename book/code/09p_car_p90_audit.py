"""Chapter 9 car whole-record P90 audit (MAESTRO RULING RW2-R11, 2026-09-22).

OWNER: simulation-expert (Sable), sole writer of 09p_car_p90_audit.npz + .prov.json
(RW2-R11 option A). There is NO fast arm, by design: see FAST_ARM_NOTE.

After RW2-R7 moved every comma2k19 fix from its arrival time to its validity time
(`GNSS_FIX_LATENCY_S`), the car whole-record MEDIAN roughly halved on every arm of
`09p_case_study`, yet the whole-record P90 ROSE by 0.1-0.2 m on every arm. This emitter
decomposes that rise. It re-runs the case study's own car corpus (`_corpus("car")`, the
exact function that wrote the printed numbers) at two fix times and two scorings:

  fix time  prefix = arrival stamp (lag 0)      post = arrival - GNSS_FIX_LATENCY_S
  scoring   aligned = the chapter's per-record rigid 2-D alignment (as printed)
            unaligned = identity transform (the pose is already in the fixes' frame)

What it establishes (numbers in the cache, never here):
  * Unaligned, the P90 FALLS on every arm: the timestamps improved the tail.
  * With the one segment that owns the pooled top decile removed, the aligned P90 also
    falls on every arm. That segment carries an interchange turn where fixes and the
    reference disagree by metres at EITHER fix time, so the least-squares alignment
    spreads the turn residual over the straight part of the record.
  * A paired segment bootstrap of the aligned P90 change spans zero on every arm.
Four other explanations were tested and FALSIFIED in the audit (gap-boundary crossing,
per-segment lag, pose interpolation, sample count); see simulation-expert memory.

The fix-time constant is applied HERE from `gnss_t_arrival_s`, never on top of
`gnss_t_s`: `_fix_lag` asserts that the post arm rebuilds the cached `gnss_t_s` exactly,
so the constant cannot be subtracted twice. Read-only on every other cache.

    python3 book/code/09p_car_p90_audit.py
"""
import contextlib
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from prediction import corpora as CO                      # noqa: E402
from prediction import dropout as DR                      # noqa: E402
from sim.cache import DATA_DIR, require_span              # noqa: E402
from sim.loaders.comma2k19 import GNSS_FIX_LATENCY_S      # noqa: E402

SEED = 20260922
N_BOOT = 5000
LAG_PREFIX_S = 0.0
LAG_POST_S = GNSS_FIX_LATENCY_S
# The segment the audit found. Located MECHANICALLY (largest share of the pooled top
# decile, baseline arm, post fix time); this literal only asserts the finding still holds.
EXPECTED_SEG22_ID = "b0c9d2329ad1606b|2018-07-30--13-03-07/22"
TURN_YAW_DEG_S = 3.0          # |yaw rate| threshold that defines the turn window
TURN_SMOOTH_S = 2.0           # moving-average length applied to the yaw rate first
SPEED_MIN_MS = 2.0            # fixes below this speed carry no heading
FAST_ARM_NOTE = ("No fast arm, by design (RW2-R11): this cache audits the PRINTED full-arm "
                 "numbers of 09p_case_study.npz, and a smoke arm would describe numbers no "
                 "chapter prints. Running with NVMT_FAST=1 exits without writing.")


def _load_case_study():
    if os.environ.get("NVMT_FAST") == "1":
        raise SystemExit("09p_car_p90_audit: " + FAST_ARM_NOTE)
    spec = importlib.util.spec_from_file_location("case_study_09p",
                                                  HERE / "09p_case_study.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CS = _load_case_study()
ARMS = tuple(DR.ARMS)


class _Lagged:
    """The committed car cache with every `{tok}__gnss_t_s` rebuilt as
    `{tok}__gnss_t_arrival_s - lag`. Every other key passes through untouched."""

    def __init__(self, z, lag_s: float):
        self.z, self.lag_s, self.files = z, float(lag_s), z.files

    def __getitem__(self, key):
        if key.endswith("__gnss_t_s"):
            arr = self.z[key[: -len("gnss_t_s")] + "gnss_t_arrival_s"]
            return np.asarray(arr, float) - self.lag_s
        return self.z[key]

    def __contains__(self, key):
        return key in self.z.files


@contextlib.contextmanager
def _fix_lag(lag_s: float):
    z = CO.load_car_cache()
    lagged = _Lagged(z, lag_s)
    if abs(lag_s - GNSS_FIX_LATENCY_S) < 1e-12:
        # the post arm must BE the committed fix time, bit for bit up to rounding:
        # this is the guard against subtracting the loader's constant twice
        for k in (k for k in z.files if k.endswith("__gnss_t_s")):
            if not np.allclose(lagged[k], z[k], rtol=0, atol=1e-9):
                raise RuntimeError(f"{k}: arrival - {lag_s} s does not rebuild the "
                                   "cached fix time; the cache and loader disagree")
    orig = CO.load_car_cache
    CO.load_car_cache = lambda: lagged
    try:
        yield
    finally:
        CO.load_car_cache = orig


_FIT = DR.fit_alignment


def _fit_identity(res_full, record):
    al = _FIT(res_full, record)
    al.A = np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]])
    return al


@contextlib.contextmanager
def _scoring(mode: str, arms=None):
    fit = {"aligned": _FIT, "unaligned": _fit_identity}[mode]
    old_fit, old_arms = DR.fit_alignment, DR.ARMS
    DR.fit_alignment = fit
    if arms is not None:
        DR.ARMS = tuple(arms)
    try:
        yield
    finally:
        DR.fit_alignment, DR.ARMS = old_fit, old_arms


def record_pools(lag_s: float, mode: str, arms=None) -> dict:
    """Whole-record horizontal errors per arm per segment token, from the case
    study's own `_corpus("car")`, at one fix time and one scoring."""
    with _fix_lag(lag_s), _scoring(mode, arms):
        b = CS._corpus("car")
    labels = [p[0] for p in b["placements"]]
    tokens = list(dict.fromkeys(labels))
    pools = {arm: {tok: np.concatenate([e for e, lab in zip(pool["record"], labels)
                                        if lab == tok]) for tok in tokens}
             for arm, pool in b["pools"].items()}
    return {"pools": pools, "tokens": tokens, "records": b["records"],
            "placements": b["placements"], "gap_s": float(b["grid"]["gap_s"])}


def _p(x, q):
    return float(np.percentile(x, q))


def _pooled(by_tok, tokens):
    return np.concatenate([by_tok[t] for t in tokens])


def _seg_kinematics(rec, lag_s: float):
    """Reference heading span, the turn window, and fix-minus-reference distance
    inside/outside it, for one record at one fix time."""
    tt = np.asarray(rec.truth_t_s, float)
    xy = np.asarray(rec.truth_pos_m, float)[:, :2]
    v = np.gradient(xy, tt, axis=0)
    spd = np.linalg.norm(v, axis=1)
    hd = np.degrees(np.unwrap(np.arctan2(v[:, 1], v[:, 0])))
    yaw = np.gradient(hd, tt)
    n = max(1, int(round(TURN_SMOOTH_S / float(np.median(np.diff(tt))))))
    yaw_s = np.convolve(yaw, np.ones(n) / n, mode="same")
    turn = np.abs(yaw_s) > TURN_YAW_DEG_S
    idx = np.flatnonzero(turn)
    t0, t1 = (float(tt[idx[0]]), float(tt[idx[-1]])) if idx.size else (np.nan, np.nan)
    with _fix_lag(lag_s):
        z = CO.load_car_cache()
        r = CO.load_car_record(z, rec.label)
    ft = np.array([f.t for f in r.fixes])
    fp = np.array([f.pos_ned[:2] for f in r.fixes])
    ok = (ft >= tt[0]) & (ft <= tt[-1]) & (np.interp(ft, tt, spd) > SPEED_MIN_MS)
    ref = np.stack([np.interp(ft, tt, xy[:, i]) for i in (0, 1)], axis=1)
    d = np.linalg.norm(fp - ref, axis=1)
    inside = ok & (ft >= t0) & (ft <= t1)
    outside = ok & ~((ft >= t0) & (ft <= t1))
    return {"heading_span_deg": float(hd.max() - hd.min()),
            "turn_t0_s": t0 - float(tt[0]), "turn_t1_s": t1 - float(tt[0]),
            "turn_p50": float(np.median(d[inside])), "turn_max": float(d[inside].max()),
            "outside_p50": float(np.median(d[outside]))}


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _git() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(HERE),
                                       text=True).strip()
    except Exception:
        return "unknown"


DEFINITIONS = {
    "prefix / post": "fix time = arrival stamp (lag_prefix_s) / arrival minus the "
                     "loader's GNSS_FIX_LATENCY_S (lag_post_s, what 09p_case_study used)",
    "car_{arm}__record_p50/p90_{prefix,post}_m": "whole-record horizontal error "
        "percentile, pooled over every placement's whole record, scored exactly as "
        "09p_case_study does (per-record rigid 2-D alignment fitted once on the "
        "full-fix run). The post values reproduce car_{arm}__record_pos_err__p*_m.",
    "car_{arm}__dp90_m": "record_p90_post_m - record_p90_prefix_m",
    "car_{arm}__record_p90_unaligned_{prefix,post}_m": "same pool, identity transform "
        "instead of the fitted alignment (the reference is already lowered into the "
        "fixes' tangent plane, so no frame offset is being hidden)",
    "car_{arm}__record_p90_excl_seg22_{prefix,post}_m": "aligned pool with the "
        "seg22 segment's placements removed",
    "car_{arm}__seg22_p90_{prefix,post}_m": "aligned P90 of the seg22 segment alone",
    "car_{arm}__seg22_top_decile_share_{prefix,post}": "fraction of the pooled samples "
        "above the pooled aligned P90 that come from the seg22 segment",
    "car_{arm}__dp90_seg_boot_ci95_{lo,hi}_m": "95 % percentile interval of the aligned "
        "dP90 under a PAIRED segment bootstrap: n_segments segments drawn with "
        "replacement (placements travel with their segment), the same draw scored at "
        "both fix times; n_boot draws, one index matrix from `seed` shared by all arms",
    "car_{arm}__dp90_seg_boot_p_positive": "fraction of bootstrap draws with dP90 > 0",
    "seg22_*": "the segment owning the largest share of the pooled top decile (baseline "
        "arm, post, aligned), located mechanically; seg22_id is its comma2k19 id",
    "seg22_heading_span_deg": "max minus min of the reference heading over the segment",
    "seg22_turn_t0_s / t1_s": "first/last reference sample whose 2 s moving-average "
        "|yaw rate| exceeds turn_yaw_deg_s, seconds from the segment's reference start",
    "seg22_turn_fix_vs_pose_{p50,max}_{prefix,post}_m": "distance between each fix and "
        "the reference interpolated at the fix time, fixes inside the turn window above "
        "speed_min_ms, no alignment",
    "seg22_outside_turn_fix_vs_pose_p50_{prefix,post}_m": "same, fixes outside the turn",
    "seg22_top_decile_share": "car_baseline__seg22_top_decile_share_post",
}


def compute() -> dict:
    runs = {(lag, mode): record_pools(lag, mode)
            for lag in (LAG_PREFIX_S, LAG_POST_S) for mode in ("aligned", "unaligned")}
    pre, post = runs[(LAG_PREFIX_S, "aligned")], runs[(LAG_POST_S, "aligned")]
    tokens = post["tokens"]
    assert tokens == pre["tokens"], "segment order differs between fix times"
    assert [p[2] for p in pre["placements"]] == [p[2] for p in post["placements"]], \
        "snapped gap starts moved with the fix time"

    # locate seg22 mechanically: largest share of the pooled top decile, baseline, post
    base = post["pools"]["baseline"]
    allv = _pooled(base, tokens)
    thr = _p(allv, 90)
    share = {t: float((base[t] > thr).sum() / (allv > thr).sum()) for t in tokens}
    seg_tok = max(share, key=share.get)
    rec = {r.label: r for r in post["records"]}[seg_tok]
    seg_id = str(rec.extra["segment_id"])
    if seg_id != EXPECTED_SEG22_ID:
        raise RuntimeError(f"the top-decile segment is now {seg_id}, not "
                           f"{EXPECTED_SEG22_ID}: the audit's finding no longer holds")
    rest = [t for t in tokens if t != seg_tok]

    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(tokens), size=(N_BOOT, len(tokens)))

    out = {}
    for arm in ARMS:
        a0, a1 = pre["pools"][arm], post["pools"][arm]
        u0 = runs[(LAG_PREFIX_S, "unaligned")]["pools"][arm]
        u1 = runs[(LAG_POST_S, "unaligned")]["pools"][arm]
        k = f"car_{arm}__"
        for tag, pools in (("prefix", a0), ("post", a1)):
            pooled = _pooled(pools, tokens)
            p90 = _p(pooled, 90)
            out[k + f"record_p50_{tag}_m"] = _p(pooled, 50)
            out[k + f"record_p90_{tag}_m"] = p90
            out[k + f"record_p90_excl_seg22_{tag}_m"] = _p(_pooled(pools, rest), 90)
            out[k + f"seg22_p90_{tag}_m"] = _p(pools[seg_tok], 90)
            out[k + f"seg22_top_decile_share_{tag}"] = float(
                (pools[seg_tok] > p90).sum() / (pooled > p90).sum())
        for tag, pools in (("prefix", u0), ("post", u1)):
            out[k + f"record_p90_unaligned_{tag}_m"] = _p(_pooled(pools, tokens), 90)
        out[k + "dp90_m"] = out[k + "record_p90_post_m"] - out[k + "record_p90_prefix_m"]
        boot = np.array([_p(_pooled(a1, [tokens[i] for i in row]), 90)
                         - _p(_pooled(a0, [tokens[i] for i in row]), 90)
                         for row in draws])
        out[k + "dp90_seg_boot_ci95_lo_m"] = _p(boot, 2.5)
        out[k + "dp90_seg_boot_ci95_hi_m"] = _p(boot, 97.5)
        out[k + "dp90_seg_boot_p_positive"] = float(np.mean(boot > 0))

    kin = {tag: _seg_kinematics(rec, lag)
           for tag, lag in (("prefix", LAG_PREFIX_S), ("post", LAG_POST_S))}
    out.update({
        "seg22_id": seg_id, "seg22_token": seg_tok,
        "seg22_heading_span_deg": kin["post"]["heading_span_deg"],
        "seg22_turn_t0_s": kin["post"]["turn_t0_s"],
        "seg22_turn_t1_s": kin["post"]["turn_t1_s"],
        "seg22_top_decile_share": out["car_baseline__seg22_top_decile_share_post"],
    })
    for tag in ("prefix", "post"):
        out[f"seg22_turn_fix_vs_pose_p50_{tag}_m"] = kin[tag]["turn_p50"]
        out[f"seg22_turn_fix_vs_pose_max_{tag}_m"] = kin[tag]["turn_max"]
        out[f"seg22_outside_turn_fix_vs_pose_p50_{tag}_m"] = kin[tag]["outside_p50"]

    n_rec = int(allv.size)
    out.update({
        "n_segments": len(tokens), "n_placements": len(post["placements"]),
        "record_pos_err_n": n_rec, "gap_s": post["gap_s"],
        "n_boot": N_BOOT, "seed": SEED,
        "lag_prefix_s": LAG_PREFIX_S, "lag_post_s": LAG_POST_S,
        "turn_yaw_deg_s": TURN_YAW_DEG_S, "turn_smooth_s": TURN_SMOOTH_S,
        "speed_min_ms": SPEED_MIN_MS,
        "arms": np.array(ARMS),
        "source_case_study_sha256": _sha(Path(DATA_DIR) / "09p_case_study.npz"),
        "definitions": json.dumps(DEFINITIONS, sort_keys=True),
        "fast_arm_note": FAST_ARM_NOTE,
        "is_a_measurement": True,
    })
    out["span"] = (
        f"comma2k19 car held-out population of 09p_case_study: {len(tokens)} segments, "
        f"{len(post['placements'])} placements of {post['gap_s']:g} s, whole-record "
        f"horizontal error against comma's own vision-aided pose (pseudo-truth), "
        f"{n_rec} pooled samples per arm; fix time at the arrival stamp (prefix) and at "
        f"arrival minus {LAG_POST_S} s (post); segment bootstrap with {N_BOOT} draws")
    return out


def write_prov(d: dict) -> Path:
    root = HERE.parents[1]
    sources = [HERE / "09p_car_p90_audit.py", HERE / "09p_case_study.py",
               HERE / "prediction" / "dropout.py", HERE / "prediction" / "corpora.py",
               HERE / "sim" / "loaders" / "comma2k19.py", HERE / "sim" / "tracker.py"]
    scalars = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in d.items()
               if isinstance(v, (int, float, str, bool, np.generic))
               and k not in ("definitions", "span", "fast_arm_note")}
    prov = {
        "figure": "none (audit cache; prints into the Ch9 whole-record subsection)",
        "script": "book/code/09p_car_p90_audit.py",
        "owner": "simulation-expert (sole writer, RW2-R11 option A)",
        "cached_arrays": "book/figures/data/09p_car_p90_audit.npz",
        "ruling": "RW2-R11 (2026-09-22)",
        "fast_arm": FAST_ARM_NOTE,
        "gnss_fix_time": CO.car_fix_time_disclosure(),
        "span": d["span"],
        "seed": SEED,
        "git_commit": _git(),
        "definitions": DEFINITIONS,
        "headline_numbers": scalars,
        "derived_input": {
            "cache": "book/figures/data/09p_case_study.npz",
            "cache_sha256": d["source_case_study_sha256"],
            "what_for": "the post/aligned arm must reproduce this cache's "
                        "car_{arm}__record_pos_err__p50/p90_m (asserted by "
                        "tests/test_car_p90_audit.py); nothing is read from it",
        },
        "data_source": {"kind": "real", "datasets": ["comma2k19 (Schafer et al. 2018)"],
                        "licence": "MIT (comma2k19)", "cite": ["comma2k19"]},
        "falsified": ["gap-boundary crossing (snapped gap starts identical, gap P90 "
                      "falls)", "per-segment lag (all six segments zero their along-"
                      "track fix error at 0.06-0.10 s)", "pose interpolation at fix "
                      "stamps (never done in Ch9)", "sample count (pool size fixed)"],
        "source_sha256": {str(p.relative_to(root)): _sha(p) for p in sources
                          if p.exists()},
        "is_a_measurement": True,
    }
    out = Path(DATA_DIR) / "09p_car_p90_audit.prov.json"
    out.write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n")
    return out


def main() -> int:
    d = compute()
    require_span("09p_car_p90_audit", d)
    # literal name, no parentheses before it: the one-writer gate's regex reads this line
    np.savez(DATA_DIR / "09p_car_p90_audit.npz", **d)
    print(f"wrote {Path(DATA_DIR) / '09p_car_p90_audit.npz'}")
    print(f"wrote {write_prov(d)}")
    print(f"\nspan: {d['span']}\n")
    print(f"seg22 = {d['seg22_id']} ({d['seg22_token']}), heading span "
          f"{d['seg22_heading_span_deg']:.1f} deg, turn {d['seg22_turn_t0_s']:.1f}-"
          f"{d['seg22_turn_t1_s']:.1f} s, fix-vs-pose in turn p50 "
          f"{d['seg22_turn_fix_vs_pose_p50_prefix_m']:.2f}/"
          f"{d['seg22_turn_fix_vs_pose_p50_post_m']:.2f} m, outside "
          f"{d['seg22_outside_turn_fix_vs_pose_p50_prefix_m']:.2f}/"
          f"{d['seg22_outside_turn_fix_vs_pose_p50_post_m']:.2f} m (prefix/post)")
    print(f"{'arm':>10} {'P90 pre':>8} {'post':>7} {'dP90':>7} {'CI95':>16} "
          f"{'unal pre':>9} {'post':>6} {'excl pre':>9} {'post':>6} {'share':>11}")
    for arm in ARMS:
        k = f"car_{arm}__"
        print(f"{arm:>10} {d[k+'record_p90_prefix_m']:8.3f} {d[k+'record_p90_post_m']:7.3f} "
              f"{d[k+'dp90_m']:+7.3f} [{d[k+'dp90_seg_boot_ci95_lo_m']:+.2f}, "
              f"{d[k+'dp90_seg_boot_ci95_hi_m']:+.2f}] "
              f"{d[k+'record_p90_unaligned_prefix_m']:9.2f} "
              f"{d[k+'record_p90_unaligned_post_m']:6.2f} "
              f"{d[k+'record_p90_excl_seg22_prefix_m']:9.2f} "
              f"{d[k+'record_p90_excl_seg22_post_m']:6.2f} "
              f"{d[k+'seg22_top_decile_share_prefix']:.2f}->"
              f"{d[k+'seg22_top_decile_share_post']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
