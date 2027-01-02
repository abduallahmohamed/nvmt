"""Chapter 9 matched endpoint forecasts. PYTHONPATH=. python examples/forecast_review.py"""
import hashlib
import json
from pathlib import Path

import numpy as np
import benchmark as B
import nvmt
from nvmt.files import feed
from nvmt.forecast import HEAD

MODELS = ("hold", "cv", "ca", "singer", "ct", "learned")
HORIZONS = np.array([0.5, 1., 2., 5.])


def predict_all(tr, models=MODELS):
    """No new measurements or state propagation between calls."""
    saved = tr.forecast
    forecasts = {}
    try:
        for kind in models:
            tr.forecast = kind
            forecasts[kind] = tr.predict(HORIZONS).position_ned.copy()
    finally:
        tr.forecast = saved
    return forecasts


def score(times, xy, epochs, estimates):
    """Interpolate the reference only. Never extrapolate."""
    at = np.asarray(epochs)[:, None] + HORIZONS
    if not len(at) or at.min() < times[0] or at.max() > times[-1] or np.any(np.diff(times) <= 0):
        raise ValueError("Need endpoints inside a strictly ordered reference")
    truth = np.stack([np.interp(at, times, axis) for axis in xy.T], axis=-1)
    out = {}
    for name, pred in estimates.items():
        pred = np.asarray(pred)
        if pred.shape != truth.shape or not np.isfinite(pred).all():
            raise ValueError(f"Missing or invalid matched forecasts for {name}")
        err = np.linalg.norm(pred - truth, axis=-1)
        out[name] = {str(h): dict(zip(("p50_m", "p90_m", "max_m"), np.percentile(e, [50, 90, 100])))
                     for h, e in zip(HORIZONS, err.T)}
    return out


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(name):
    cache = B.WALKS[name]
    imu, gps, foot = B.walk(cache)
    start, end = B.walk_interval_s(foot[:, 0], foot[:, 1:])
    targets = np.arange(np.ceil(max(start, 5)), min(end, imu["t"][-1]) - HORIZONS[-1], 5.)
    epochs, predictions = [], {m: [] for m in MODELS}

    def launch(tr):
        if len(epochs) == len(targets) or tr.engine is None:
            return
        now = tr.engine.state.t
        if now < targets[len(epochs)]:
            return
        if now - targets[len(epochs)] > .05 or now + HORIZONS[-1] > end:
            raise ValueError("Missed forecast epoch")
        for model, pos in predict_all(tr).items():
            predictions[model].append(pos)
        epochs.append(now)

    tr = nvmt.Config.setup("walk_gps", **B.XSENS).tracker()
    feed(tr, dict(imu=imu, gps=gps), each=launch)
    if len(epochs) != len(targets):
        raise ValueError("Advertised forecasts were missing")
    ref = B.reference(foot, gps, tr.origin)
    return dict(n=len(epochs), epochs_s=epochs, errors=score(foot[:, 0], ref, epochs, predictions),
                input_sha256=digest(B.DATA / (cache + ".npz")))


def main():
    import torch
    from prediction.head import load_head_checkpoint
    torch.set_num_threads(1)
    _, cfg, meta = load_head_checkpoint(HEAD)
    split = {k: meta["split"][k] for k in ("train", "val", "test")}
    if set(split["test"]) != {"S2_TEST_04", "S2_TEST_05", "S2_TEST_06"} or any(
            x.startswith("S2_") for k in ("train", "val") for x in split[k]):
        raise ValueError("Unexpected checkpoint split")
    if not np.array_equal(cfg.horizons_s, HORIZONS):
        raise ValueError("Unexpected forecast horizons")
    routes = {name.replace("_", "/", 1): evaluate(name.replace("_", "/", 1)) for name in split["test"]}
    summary = {m: {str(h): float(np.median([r["errors"][m][str(h)]["p90_m"] for r in routes.values()]))
                   for h in HORIZONS} for m in MODELS}
    data = dict(version=nvmt.__version__, head_sha256=digest(HEAD), split=split, routes=routes,
                median_route_p90_m=summary, notes="ULISS foot reference aligned once to GPS for scoring only. "
                "S2 was excluded from fitting, but influenced backbone seed selection. One participant. "
                "Errors are horizontal endpoint distances including current position error.")
    Path(__file__).with_name("results").joinpath("forecast-review.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
