"""Offline GSDC 2021 clock sensitivity study of previously studied moving starts.

From book/code run
    python examples/clock_review.py > examples/results/clock-review.json

Use --root to select another copy of the subset in sim.loaders.gsdc.
The two probes deliberately break normal filter assumptions. Neither is a
recommended operating mode. See the output protocol for limitations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

import field_review_gsdc as field
import nvmt
from sim.loaders import gsdc
from sim.pvt import bancroft
from sim.tight import RawEpoch, SatObs, snapshot_solve, snapshot_velocity_solve


def rate_probe(obs):
    """Remove only the common Doppler drift estimated at each solvable epoch."""
    times = np.unique(obs["t"])
    first = obs["t"] == times[0]
    roots = bancroft(obs["sat_pos"][first], obs["pseudorange"][first])
    if not roots:
        raise field.Unavailable("Missing initial code solution")
    # A fixed ECEF translation keeps the snapshot iterations near zero.
    center = min(roots, key=lambda x: abs(x["radius_m"] - 6371000))["x"][:3]
    adjusted = obs["range_rate"].copy()
    solves = []
    for t in times:
        rows = np.flatnonzero(obs["t"] == t)
        epoch = RawEpoch(t, [SatObs(int(obs["sat"][i]), obs["sat_pos"][i] - center,
                                    obs["pseudorange"][i], obs["pr_std"][i], obs["sat_vel"][i],
                                    obs["range_rate"][i], obs["rr_std"][i]) for i in rows])
        code = snapshot_solve(epoch)
        if not code.ok:
            continue
        rate = snapshot_velocity_solve(epoch, code.pos_ned)
        if not rate.ok:
            continue
        adjusted[rows] -= rate.clkd_ms
        solves.append((t - times[0], code.clkb_m, rate.clkd_ms))
    if len(solves) < 2:
        raise field.Unavailable("Too few paired code and Doppler solves")
    t, bias, drift = np.array(solves).T
    return dict(obs, range_rate=adjusted), dict(
        solved_epochs=len(solves), unchanged_epochs=len(times) - len(solves),
        code_bias_slope_m_per_s=float(np.polyfit(t, bias, 1)[0]),
        median_doppler_drift_m_per_s=float(np.median(drift)))


def evaluate(ref, root):
    source = gsdc.load_gsdc_imu(root, ref)
    imu = field.continuous(source)
    zero = source.meta["t0_gps_s"]
    base = gsdc.load_gsdc_baseline(root, ref)
    if base is None:
        raise field.Unavailable("No competition baseline")
    raw, rx = field.observations(gsdc.load_gsdc_derived(root, ref), zero)
    start, corr, stream, obs = field.prepare(imu, raw, rx)
    adjusted, clock = rate_probe(obs)
    tracks = {}
    for name, inputs, tuning in (("all_l1", obs, {}), ("no_gate", obs, {"gate_chi2_1dof": None}),
                                 ("subtract_drift", adjusted, {})):
        tracks[name] = nvmt.run_tight(nvmt.IMU.preset("phone", axes="FRD"), stream, inputs, tuning=tuning)
    truth = gsdc.load_gsdc_truth(root, ref)
    control = tracks["all_l1"]
    xyz = gsdc.llh_to_ecef(control.lat, control.lon, control.alt)
    initial = np.array([np.interp(control.time[0], truth["t_gps_s"] - zero, x) for x in truth["ecef_m"].T])
    down = gsdc.ned_rotation(*control.origin[:2])[2]
    keys = ("initial_codes", "codes_offered", "codes_accepted", "codes_rejected",
            "epochs_below_four_accepted", "longest_run_below_four_accepted")
    return dict(start_gps_s=float(zero + start), mount_correlation=corr, clock=clock,
                control_initial_down_error_m=float(down @ (xyz[0] - initial)),
                diagnostics={name: {k: track.tight_diagnostics[k] for k in keys}
                             for name, track in tracks.items()},
                **field.score(tracks, truth, base, zero, start))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    code = Path(nvmt.__file__).parents[1]
    files = [Path(__file__), Path(field.__file__), Path(gsdc.__file__)]
    files.extend(code / name for name in ("nvmt/tight.py", "nvmt/smooth.py", "sim/tight.py", "sim/pvt.py"))
    report = dict(version=nvmt.__version__, attribution=gsdc.ATTRIBUTION,
                  sha256={str(f.relative_to(code)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
                  records={})
    report["protocol"] = (
        "Exploratory probes selected after seeing the SF-1 Pixel4 failure. Phones share drives. "
        "Same moving-start GSDC 2021 subset, GPS L1 rows, prior 120 s mount fit, competition "
        "baseline geometry corrections and 60 s windows as field_review_gsdc.py. Compare all_l1 "
        "defaults with no_gate (disable code rejection) and subtract_drift (retain gating, "
        "subtract epoch-wise weighted least squares receiver drift from all range rates including "
        "startup, leave codes unchanged). Each solve uses its own weighted code position. "
        "Unsolved epochs are unchanged. Trend is the linear fit to solved code clock biases. "
        "Counts and trends use the selected raw window before IMU clipping. Filter counts cover "
        "post-initialization codes in the IMU span. Score horizontal metres at common SPAN "
        "and competition WLS timestamps by ECEF interpolation. Middle is seconds 20 to 40. "
        "Initial Down error uses SPAN interpolated at first filter output. The all-signal WLS "
        "uses different inputs. Removing drift alters clock dynamics and correlates measurement "
        "errors without adjusting their assigned uncertainties. Disabling gating admits outliers. "
        "Neither probe establishes a cause, a recommended setting or out-of-sample performance.")
    for ref in gsdc.SUBSET:
        try:
            row = evaluate(ref, args.root)
        except field.Unavailable as exc:
            row = dict(excluded=str(exc))
        report["records"][ref.key] = row
        print(ref.key, row.get("whole", row), file=sys.stderr, flush=True)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
