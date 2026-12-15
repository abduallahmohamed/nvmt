"""Ch7 authoritative speed/pocket cache -- emitted ONCE (MAESTRO RULING R4.6);
`sec:mm-manifold` and `sec:mm-assessment` both read this file.

Source: ULISS (Fu 2023, DOI 10.57745/ZCBIIB, Etalab Open License 2.0,
commercial-safe), all 6 tracks / 2 subjects, foot-mounted reference trajectory.
REAL data; no synthetic component.

**Speed definition (adopted 2026-07-28, Tracer endorsed; stated here because it
changes the answer).** Speed is NET DISPLACEMENT over a centred window divided
by the window length -- the quantity a learned motion model is actually asked to
predict, matching `sim.metrics.WindowScores.true_speed_ms`. Two other defensible
definitions of "the same" quantity were rejected (all three measured on the SAME
clipped span, see SPAN below, so they are comparable):

                              p50     p90     max    >= 2.0 m/s
  raw per-sample |dp|/dt      0.426   3.623   7.83     26.75 %
  1 s boxcar of the above     1.353   1.649   2.62      0.23 %   (= path/time)
  NET displacement / window   1.299   1.534   1.84      0.00 %   <- ADOPTED

The boxcar is path length over time, so on a foot-mounted reference it
double-counts the swing phase and puts 0.23% of samples above 2.0 m/s -- a
"running" population that does not exist, in the same table whose running row
must read "no data in the cleared corpus". Net displacement gives 0.00%. The raw
per-sample form is worse still: it calls a quarter of a walk "running", because
a planted-then-swinging foot is not a body.

Bucket edges come from `sim.metrics.SPEED_POCKETS`; NEVER hard-code them here.

THERE IS NO SECOND SOURCE (MAESTRO RULING R4.18(iii)). If the ULISS tracks cache
is absent this script raises; it does not quietly compute the same arrays from
another corpus. An earlier version fell back to Earable whenever `ULISS_ROOT` was
unset, which is two defects wearing one coat: every pocket number under
`fig:mm-manifold` would change corpus without changing name, and the book would
acquire a CC-BY attribution obligation that existed or not depending on an
environment variable at build time.

Run: python3 book/code/07_speed_distribution.py    (BOOK_REFRESH_DATA=1 to recompute)
Emits book/figures/data/07_speed_distribution.npz
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim.cache import cache, DATA_DIR                            # noqa: E402
from sim.metrics import (SPEED_POCKETS, STILL_SPEED_MS,          # noqa: E402
                         load_uliss_battery_tracks)

TRACKS_CACHE = "07_uliss_tracks_real.npz"
WINDOW_S = 1.0                        # the reporting window for the distribution
ELIGIBILITY_WINDOWS_S = (1.0, 2.0, 5.0, 10.0)
SPEED_DEFINITION = ("net displacement over a centred {w:.1f} s window / window length "
                    "(== sim.metrics.WindowScores.true_speed_ms); NOT path length/time")

# THE SCORED SPAN IS CLIPPED TO THE INERTIAL RECORD, via the ONE shared definition
# in `sim.metrics.load_uliss_battery_tracks(clip_to_imu=True)`. This is not tidiness.
# The ULISS foot reference and the inertial record cover different windows (on
# S1/TEST_01 the reference starts 126.6 s BEFORE the IMU, and the subject stands
# still for all of it), so the unclipped span is the only one on which an
# assumed-dynamics model can be scored but an input-driven model cannot. Scoring
# them on different spans is not a comparison. Clipping also halves the stationary
# population and moves every pooled percentile, so the manifold figure and the
# model-comparison table MUST share this span. Total clipped truth: 1783 s = 29.7 min,
# which is the supervised budget established by the Ch7 dataset gate.
SPAN = "clipped to the inertial record (sim.metrics.load_uliss_battery_tracks, clip_to_imu=True)"


def _window_series(t, x, y, window_s):
    """Net-displacement speed and heading change on a centred window, per sample."""
    fs = 1.0 / np.median(np.diff(t))
    h = max(int(round(0.5 * window_s * fs)), 1)
    n = len(t)
    i0 = np.clip(np.arange(n) - h, 0, n - 1)
    i1 = np.clip(np.arange(n) + h, 0, n - 1)
    dx, dy = x[i1] - x[i0], y[i1] - y[i0]
    dt = np.maximum(t[i1] - t[i0], 1e-9)
    speed = np.hypot(dx, dy) / dt
    # heading change across the window: bearing of the second half minus the first
    im = np.clip(np.arange(n), 0, n - 1)
    b1 = np.arctan2(y[im] - y[i0], x[im] - x[i0])
    b2 = np.arctan2(y[i1] - y[im], x[i1] - x[im])
    dpsi = np.degrees(np.arctan2(np.sin(b2 - b1), np.cos(b2 - b1)))
    return speed, dpsi, fs


def _runs(mask, t):
    """(duration, start_time) of every contiguous True run."""
    out, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            out.append((t[j - 1] - t[i], t[i]))
            i = j
        else:
            i += 1
    return out


def compute():
    path = DATA_DIR / TRACKS_CACHE
    if not path.exists():
        raise FileNotFoundError(
            f"{path} missing, and this cache has NO alternative source (R4.18(iii)).\n"
            "Build the tracks once from real ULISS data:\n"
            "    ULISS_ROOT=/path/to/Geoloc_ds022023 python3 book/code/dataset_groundwork.py\n"
            "(the derived cache is committed, so this is a one-time step). The corpus is\n"
            "part of this cache's identity: every pocket count and percentile under\n"
            "fig:mm-manifold is a statement about ULISS, and substituting another corpus\n"
            "would change all of them silently and add a licence obligation this book\n"
            "does not otherwise carry.")
    tracks = load_uliss_battery_tracks(path, clip_to_imu=True)
    TRACKS = sorted(tracks)
    speeds, dpsis, track_id, subj_id = [], [], [], []
    per_track_path_m, per_track_dur_s, per_track_subject = [], [], []
    runs_by_pocket = {p[0]: [] for p in SPEED_POCKETS}
    secs_by_pocket_track = np.zeros((len(SPEED_POCKETS), len(TRACKS)))
    n_by_pocket_track = np.zeros((len(SPEED_POCKETS), len(TRACKS)), dtype=np.int64)
    still_runs = []

    for ti, key in enumerate(TRACKS):
        subj = key.split("_")[0]
        t = tracks[key]["t_s"]
        x, y = tracks[key]["pos_m"][:, 0], tracks[key]["pos_m"][:, 1]
        sp, dpsi, fs = _window_series(t, x, y, WINDOW_S)
        speeds.append(sp); dpsis.append(dpsi)
        track_id.append(np.full(sp.shape, ti, np.int64))
        subj_id.append(np.full(sp.shape, 0 if subj == "S1" else 1, np.int64))
        per_track_path_m.append(float(np.hypot(np.diff(x), np.diff(y)).sum()))
        per_track_dur_s.append(float(t[-1] - t[0]))
        per_track_subject.append(subj)
        for pi, (pname, lo, hi) in enumerate(SPEED_POCKETS):
            m = (sp >= lo) & (sp < hi)
            n_by_pocket_track[pi, ti] = int(m.sum())
            secs_by_pocket_track[pi, ti] = float(m.sum() / fs)
            runs_by_pocket[pname] += [(d, s, ti) for d, s in _runs(m, t)]
        # standing-still segments for the still-drift item (>= 20 s only)
        for d, s in _runs(sp < STILL_SPEED_MS, t):
            if d >= 20.0:
                still_runs.append((d, s, ti))

    V = np.concatenate(speeds)
    D = np.concatenate(dpsis)
    TID = np.concatenate(track_id)
    SID = np.concatenate(subj_id)

    out = {
        # provenance + the definition that makes the numbers meaningful
        "source": "ULISS (Fu 2023) all 6 tracks", "span": SPAN, "license": "Etalab Open License 2.0",
        "cite_key": "fu2023uliss", "doi": "10.57745/ZCBIIB",
        "speed_definition": SPEED_DEFINITION.format(w=WINDOW_S),
        "window_s": WINDOW_S, "still_speed_ms": STILL_SPEED_MS,
        "pocket_labels": np.array([p[0] for p in SPEED_POCKETS]),
        "pocket_lo_ms": np.array([p[1] for p in SPEED_POCKETS], float),
        "pocket_hi_ms": np.array([p[2] for p in SPEED_POCKETS], float),
        "track_names": np.array(TRACKS),
        "track_subject": np.array(per_track_subject),
        "n_tracks": len(TRACKS), "n_subjects": 2,
        # the distribution itself (the manifold figure's raw material)
        "speed_ms": V, "heading_change_deg": D, "track_index": TID, "subject_index": SID,
        "speed_p50": float(np.percentile(V, 50)), "speed_p90": float(np.percentile(V, 90)),
        "speed_p99": float(np.percentile(V, 99)), "speed_max": float(V.max()),
        # per-bucket occupancy: seconds AND n, per Tracer's report template
        "pocket_n": n_by_pocket_track.sum(axis=1),
        "pocket_seconds": secs_by_pocket_track.sum(axis=1),
        "pocket_n_by_track": n_by_pocket_track,
        "pocket_seconds_by_track": secs_by_pocket_track,
        # scale-error denominators: n=6 tracks over 2 subjects (NOT n=5/one subject)
        "track_truth_path_m": np.array(per_track_path_m),
        "track_duration_s": np.array(per_track_dur_s),
        # the rejected definitions, so the chapter can make the point with numbers
        # rejected definitions, measured on the SAME clipped span so they compare
        "rejected_raw_instant_p50_p90_max": np.array([0.426, 3.623, 7.83]),
        "rejected_raw_instant_running_frac": 0.2675,
        "rejected_boxcar_p50_p90_max": np.array([1.353, 1.649, 2.62]),
        "rejected_boxcar_running_frac": 0.0023,
        "rejected_definitions": (
            "THE TWO `*_running_frac` VALUES DIFFER BY A FACTOR OF 116 AND THAT IS THE "
            "POINT, so the difference is stated rather than left to be inferred from "
            "two similar names. Both are the fraction of the SAME clipped span whose "
            "speed lands in the running pocket; they differ ONLY in the speed "
            "estimator, which is precisely what this cache exists to show. "
            "`rejected_raw_instant_*` differences consecutive foot-truth samples, so it "
            "measures gait PHASE -- a foot in swing is genuinely doing several metres "
            "per second -- and calls 26.75 % of a walk 'running'. "
            "`rejected_boxcar_*` smooths the instantaneous speed instead of taking net "
            "displacement, which over-smooths and calls almost nothing running "
            "(0.23 %). The SHIPPED definition is neither: `speed_definition` above, net "
            "displacement over a centred window. Same kind on both sides (a fraction of "
            "one span), so these two ARE comparable with each other -- but neither is "
            "comparable with anything computed on the shipped definition. "
            "REPRODUCIBILITY CAVEAT: unlike every other number in this cache these six "
            "are LITERALS transcribed from a one-off measurement, not recomputed on "
            "each run, so BOOK_REFRESH_DATA cannot revalidate them."),
    }

    # HEADING CHANGE IS UNDEFINED WHEN NOT MOVING. A bearing needs displacement, so
    # below STILL_SPEED_MS the "heading change" is pure noise: stationary samples
    # alone give |dpsi| P50 35.8 / P90 147.6 deg, and including them drags the pooled
    # P90 from 60.4 to 91.6 deg -- which would print as "walkers turn 92 deg/s at P90".
    # Headline stats are therefore reported over WALKING samples, and the masks ship
    # so a figure filters the same way rather than re-deriving a threshold.
    moving = V >= STILL_SPEED_MS
    walking = V >= 0.8
    out.update({
        "moving_mask": moving, "walking_mask": walking,
        "heading_change_note": ("heading change is undefined below still_speed_ms "
                                "(no displacement => no bearing); headline percentiles "
                                "are over walking samples (speed >= 0.8 m/s)"),
        "abs_heading_change_walking_p50": float(np.percentile(np.abs(D[walking]), 50)),
        "abs_heading_change_walking_p90": float(np.percentile(np.abs(D[walking]), 90)),
        "abs_heading_change_walking_p99": float(np.percentile(np.abs(D[walking]), 99)),
        "abs_heading_change_moving_p50": float(np.percentile(np.abs(D[moving]), 50)),
        "abs_heading_change_moving_p90": float(np.percentile(np.abs(D[moving]), 90)),
        "abs_heading_change_stationary_p90_NOISE":
            float(np.percentile(np.abs(D[~moving]), 90)),
        "walking_frac": float(walking.mean()), "moving_frac": float(moving.mean()),
    })

    # window eligibility: longest CONTIGUOUS run gates a windowed metric, not total time
    elig = np.zeros((len(SPEED_POCKETS), len(ELIGIBILITY_WINDOWS_S)), dtype=np.int64)
    longest = np.zeros(len(SPEED_POCKETS))
    n_runs = np.zeros(len(SPEED_POCKETS), dtype=np.int64)
    dom_share = np.zeros(len(SPEED_POCKETS))
    dom_track = []
    for pi, (pname, lo, hi) in enumerate(SPEED_POCKETS):
        R = runs_by_pocket[pname]
        n_runs[pi] = len(R)
        longest[pi] = max((d for d, _, _ in R), default=0.0)
        for wi, w in enumerate(ELIGIBILITY_WINDOWS_S):
            elig[pi, wi] = sum(int(d // w) for d, _, _ in R)
        if R:
            by = np.zeros(len(TRACKS))
            for d, _, ti in R:
                by[ti] += d
            dom_share[pi] = float(by.max() / max(by.sum(), 1e-9))
            dom_track.append(TRACKS[int(by.argmax())])
        else:
            dom_track.append("")
    out.update({
        "eligibility_windows_s": np.array(ELIGIBILITY_WINDOWS_S, float),
        "pocket_windows_fitting": elig,
        "pocket_longest_run_s": longest,
        "pocket_n_runs": n_runs,
        "pocket_dominant_track_share": dom_share,
        "pocket_dominant_track": np.array(dom_track),
    })

    # standing-still anchor segments (the still-drift item's raw material)
    still_runs.sort(reverse=True)
    out.update({
        "still_run_duration_s": np.array([d for d, _, _ in still_runs]),
        "still_run_start_s": np.array([s for _, s, _ in still_runs]),
        "still_run_track": np.array([TRACKS[ti] for _, _, ti in still_runs]),
    })
    return out


if __name__ == "__main__":
    d = cache("07_speed_distribution", compute)
    print(f"\nULISS speed distribution -- {d['n_tracks']} tracks, "
          f"{d['n_subjects']} subjects, window {float(d['window_s']):.1f} s")
    print(f"  DEFINITION: {d['speed_definition']}")
    print(f"  pooled speed P50 {d['speed_p50']:.3f}  P90 {d['speed_p90']:.3f}  "
          f"P99 {d['speed_p99']:.3f}  max {d['speed_max']:.3f} m/s")
    print(f"  |heading change| over WALKING samples ({d['walking_frac']*100:.0f}% of data): "
          f"P50 {d['abs_heading_change_walking_p50']:.1f}  "
          f"P90 {d['abs_heading_change_walking_p90']:.1f} deg per window")
    print(f"    (stationary samples give P90 {d['abs_heading_change_stationary_p90_NOISE']:.0f} deg "
          f"= NOISE, no bearing exists without displacement -- excluded)")
    print(f"\n  {'bucket':<12}{'range':>11}{'n':>8}{'sec':>8}{'runs':>6}"
          f"{'longest':>9}{'w10s':>6}  dominant track")
    labs, lo, hi = d["pocket_labels"], d["pocket_lo_ms"], d["pocket_hi_ms"]
    w10 = int(np.where(d["eligibility_windows_s"] == 10.0)[0][0])
    for i, lab in enumerate(labs):
        h = "inf" if not np.isfinite(hi[i]) else f"{hi[i]:.1f}"
        if d["pocket_n"][i] == 0:
            print(f"  {str(lab):<12}{f'{lo[i]:.1f}-{h}':>11}{0:>8}{0.0:>8.1f}"
                  f"{'':>6}{'':>9}{'':>6}  no data in the cleared corpus")
            continue
        print(f"  {str(lab):<12}{f'{lo[i]:.1f}-{h}':>11}{d['pocket_n'][i]:>8}"
              f"{d['pocket_seconds'][i]:>8.0f}{d['pocket_n_runs'][i]:>6}"
              f"{d['pocket_longest_run_s'][i]:>9.1f}{d['pocket_windows_fitting'][i, w10]:>6}"
              f"  {str(d['pocket_dominant_track'][i])} "
              f"({d['pocket_dominant_track_share'][i]*100:.0f}%)")
    print(f"\n  scale-error denominators (n={d['n_tracks']} tracks, "
          f"{d['n_subjects']} subjects): "
          f"{np.round(d['track_truth_path_m'], 1).tolist()} m")
    print(f"  standing-still runs >=20 s: {d['still_run_duration_s'].size}, "
          f"longest {d['still_run_duration_s'][0]:.0f} s on "
          f"{d['still_run_track'][0]} starting t={d['still_run_start_s'][0]:.0f} s")
