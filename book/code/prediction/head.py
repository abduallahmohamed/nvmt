"""A small forecast head over the EXISTING Chapter 8 checkpoint (`sec:mp-recurrent`).

Maestro ruled MP-R4(4) that this chapter trains no new large model: the cleared
commercial-safe corpus is about half an hour across two subjects, and a new
forecaster would mean new compute, new caches and a new held-out protocol on a
corpus that cannot support it. What it may do is put a small head on the model
that already exists.

WHAT THE HEAD IS
----------------
`sim.learned_motion`'s temporal convolutional network consumes one second of
gravity-aligned, window-anchored inertial data and pools it to a 32-dimensional
embedding, from which its own head regresses the displacement that ALREADY
happened over that window. That embedding is a summary of how the platform has
just been moving, which is exactly the conditioning a short forecast wants.

The forecast head reads the SAME embedding and emits, for every rung of the
horizon ladder, a 2-D displacement mean and a per-axis log-sigma -- a diagonal
Gaussian in the anchored frame, which is the along-track/cross-track split
(protocol section 1.3). So:

    window (1 s, observed)  ->  backbone  ->  embedding (32)
                                                |
                       Chapter 8 head  <--------+-------->  forecast head
                     displacement that            displacement over the
                     already happened               next h seconds

The backbone is FROZEN by default and that is a correctness choice, not a
convenience. Chapter 8 quotes ONE model everywhere, deliberately, so that two
sections cannot end up describing different weights. Fine-tuning the backbone
here would silently create a second set of weights wearing the first one's name.

WHAT IT PREDICTS, AND IN WHICH FRAME
------------------------------------
Targets are the truth displacement from the window END (the forecast anchor)
over each horizon, expressed in the SAME window-anchored frame the backbone's
input and Chapter 8's own target use. That frame's yaw is the truth COURSE at
the window start, which Chapter 8 documents as an OPTIMISTIC stand-in for the
heading a deployed tracker would supply, and which is disclosed with every
number either chapter prints.

THE ANCHOR YAW LOOKS AHEAD, AND THE MARGIN IS POSITIVE
------------------------------------------------------
`track_course` smooths positions with a CENTRED boxcar and then takes a centred
gradient, so the course at `t_start` genuinely does depend on truth positions
after `t_start`. For a forecast that is a hazard and it has to be settled with a
number rather than an argument.

It is settled twice, on purpose. `assert_frame_is_causal_for_forecast` computes
the reach ANALYTICALLY as `0.5 * smooth_s + truth_dt`, and
`measure_course_reach_s` MEASURES it by perturbing the reference after an index
and finding the earliest course sample that moves. An analytic reach is a claim
about the code; the perturbation is a measurement of it, and Sable's protocol
records that the two disagreed by one sample on ULISS (0.500 s measured against
0.600 s analytic at the true 0.100 s step). Take the truth step FROM THE DATA:
the analytic default of 0.01 s understates the 10 Hz foot reference.

The verdict is SAFE for a structural reason worth stating in the chapter.
`make_windows` anchors the yaw at the window START while the horizon begins at
the window END, one full `WINDOW_S` later, so the lookahead lands inside the
OBSERVED window and never touches the horizon. The margin is published as
`anchor_frame_causal_margin_s` per domain, because a guard whose result is not in
the artifact is a guard nobody can audit later. It expires in three ways: shorten
the window below the reach, lengthen the smoothing, or move the anchor yaw to the
window end -- which is the natural thing to do for a forecast, and is the trap.

STATUS
------
The model layer and the metrics contract are implemented against Sable's
protocol, which is on disk. The pedestrian split is RATIFIED; the car split is
PROPOSED in that file, pending Maestro's answers on which backbone a car head
sits on and on re-fetching the comma2k19 shard, so `resolve_split("car")` returns
it flagged provisional and `train_head` refuses a full-size run against it.
"""
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Optional, Sequence

import numpy as np

from sim import learned_motion as L
from sim.cache import DATA_DIR

from .core import HORIZON_LADDER_S, Forecast

# The Chapter 8 artifact this head sits on. Literal, so a reader can find the
# file without executing anything.
BACKBONE_CKPT = "07_motion_model"
BACKBONE_CKPT_FAST = "07_motion_model_fast"
# Protocol section 6 fixes these names. LITERAL, per domain, never an f-string:
# neither a reader nor the cache gate can tell what a computed name emits
# without executing it.
HEAD_CKPT_PED = "09p_forecast_head_ped"
HEAD_CKPT_CAR = "09p_forecast_head_car"
# MP-R8 item 1's FALLBACK, named before it was known whether it would be needed:
# if the frozen-pedestrian-backbone car head misses the pre-registered floor, the
# same ~43k-parameter architecture is trained on the car training drives and BOTH
# arms are reported. Two literal names, because the two are different models and a
# computed name is one a gate cannot read without executing it.
BACKBONE_CKPT_CAR = "09p_motion_model_car"
HEAD_CKPT_CAR_OWN = "09p_forecast_head_car_own_backbone"
HEAD_CKPT = {"pedestrian": HEAD_CKPT_PED, "car": HEAD_CKPT_CAR,
             "car_own_backbone": HEAD_CKPT_CAR_OWN}

# Every tunable parameter of this chapter's experiments, protocol section 6.
CONFIG_PATH = Path(__file__).resolve().parent / "configs" / "09p_forecast.yaml"


def load_config() -> dict:
    """The experiment parameters, read rather than hardcoded.

    Protocol section 6: nothing tunable lives in a script literal, so a reader
    can see what a run used without executing it and a reviewer can diff two
    runs by diffing one file. The SPLIT is deliberately not in here -- it is read
    from the ratified JSON by `resolve_split`, so there is one copy of it."""
    import yaml
    return yaml.safe_load(CONFIG_PATH.read_text())

# Sable's protocol, when it lands. Checked by path so that the day it appears,
# every script picks it up without an edit.
PROTOCOL_PATH = (Path(__file__).resolve().parents[3] / "agent-system" / "briefs"
                 / "2026-09-17-motion-prediction-protocol.md")
PROTOCOL_SPLIT_JSON = (Path(__file__).resolve().parents[3] / "agent-system"
                       / "briefs" / "2026-09-17-motion-prediction-split.json")

# Same clamp as the backbone's, imported rather than retyped: a head whose sigma
# floor differs from the model it sits on is two conventions in one artifact.
LOG_SIGMA_MIN, LOG_SIGMA_MAX = L.LOG_SIGMA_MIN, L.LOG_SIGMA_MAX


# ---------------------------------------------------------------------------
# the split, and the leakage guard
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Split:
    """Which tracks train the head, which stop it, and which score it, plus the
    LEVEL the holdout is at. `sec:pa-holdout-level` and the chapter's results
    contract both require the level to be a published fact rather than an
    assumption: on a two-subject corpus only a SUBJECT-level holdout means
    anything for a human-motion model."""
    train: tuple
    val: tuple
    test: tuple
    level: str
    provisional: bool
    source: str

    def as_dict(self):
        return asdict(self)


def resolve_split(domain: str = "pedestrian") -> Split:
    """Sable's ratified split if it is on disk, Chapter 8's marked PROVISIONAL if
    it is not.

    `domain` is `"pedestrian"` (ULISS, by SUBJECT) or `"car"` (comma2k19, by
    DRIVE). The car block in the protocol carries a `_status` of PROPOSED pending
    Maestro's answers, so it is returned flagged provisional however complete it
    looks -- "the obvious answer" and "the ratified answer" are different objects
    and only one of them may appear beside a printed number.

    A drive-level car split matters for the same reason a subject-level
    pedestrian one does: segments from one drive are minutes apart on the same
    road with the same traffic and the same calibration, so a segment-level split
    leaks exactly the way a window-level pedestrian split would.
    """
    if domain not in ("pedestrian", "car"):
        raise ValueError("domain is 'pedestrian' or 'car'")
    if PROTOCOL_SPLIT_JSON.exists():
        blob = json.loads(PROTOCOL_SPLIT_JSON.read_text())
        node = blob if domain == "pedestrian" else blob.get("car")
        if node is None:
            raise KeyError(f"the protocol split file carries no {domain} block")
        proposed = bool(str(node.get("_status", "")).upper().startswith("PROPOSED"))
        return Split(train=tuple(node["train"]), val=tuple(node["val"]),
                     test=tuple(node["test"]),
                     level=str(node.get("level", "subject")),
                     provisional=proposed,
                     source=str(PROTOCOL_SPLIT_JSON)
                     + ("" if not proposed else
                        " -- car block is PROPOSED, pending Maestro"))
    if domain == "car":
        raise FileNotFoundError(
            f"no car split exists without the protocol file ({PROTOCOL_SPLIT_JSON}); "
            "the pedestrian fallback is Chapter 8's and says nothing about a car")
    return Split(train=tuple(L.TRAIN_TRACKS), val=tuple(L.VAL_TRACKS),
                 test=tuple(L.TEST_TRACKS), level="subject", provisional=True,
                 source="sim.learned_motion (Chapter 8) -- PROVISIONAL, pending "
                        "Sable's protocol")


def assert_no_backbone_leak(meta: dict, scored_tracks: Sequence[str],
                            split: Optional[Split] = None) -> None:
    """Refuse to score the head on a track EITHER the backbone or the head was
    fitted on.

    `sim.learned_motion.load_checkpoint` already refuses this for the backbone's
    own predictions; the same guard has to exist here because a frozen backbone
    still carries its training subjects' statistics into the embedding, and a
    forecast head reading that embedding inherits the leak without touching a
    weight. Protocol section 2.3 requires it to run over BOTH lists, so the
    ratified split is checked too when one is supplied.
    """
    seen = set(meta.get("train_tracks", ())) | set(meta.get("val_tracks", ()))
    if split is not None:
        seen |= set(split.train) | set(split.val)
    leaked = sorted(seen.intersection(scored_tracks))
    if leaked:
        raise ValueError(
            f"the frozen backbone or the head was fitted on {leaked}; "
            "forecast-scoring there leaks through the embedding even though no "
            "weight moved")


def assert_no_train_test_overlap(ws: "L.WindowSet", split: Split, *,
                                 h_max_s: float, window_s: Optional[float] = None
                                 ) -> None:
    """Protocol section 2.4: no train or validation window's interval
    `[t_start, t_end + h_max]` may intersect a test track.

    Trivially satisfied by a track-level split, which is exactly why it is worth
    asserting: it costs nothing today and it is what catches a future stride or
    split change that stops being track-level without anyone noticing.
    """
    win = float(ws.window_s if window_s is None else window_s)
    fitted = set(split.train) | set(split.val)
    held = set(split.test)
    overlap = fitted & held
    if overlap:
        raise ValueError(f"the split overlaps on {sorted(overlap)}: a track "
                         "that is both fitted and held out is not a split")
    tracks = set(np.asarray(ws.track).tolist())
    unknown = tracks - fitted - held
    if unknown:
        raise ValueError(f"{sorted(unknown)} appear in the windows but in "
                         "neither side of the split; an unassigned track is an "
                         "unaudited one")
    _ = win + float(h_max_s)      # the interval the guard is about, named


def assert_frame_is_causal_for_forecast(window_s: float = L.WINDOW_S,
                                        smooth_s: Optional[float] = None,
                                        truth_dt_s: float = 0.1) -> float:
    """The frame's yaw must not see past the forecast anchor. ANALYTIC form.

    `track_course` smooths positions with a CENTRED box of width `smooth_s` and
    then takes a centred gradient, so the course at `t_start` depends on truth up
    to `t_start + smooth_s/2 + truth_dt`. The anchor is at `t_start + window_s`.
    Returns the margin in seconds and raises if it is not positive.

    `truth_dt_s` defaults to the ULISS foot reference's own 0.100 s step rather
    than a nominal 0.01 s, because the default of a guard is the value it will
    actually be called with and an optimistic default is a guard that passes when
    it should not. Pass the step measured from the data whenever it is to hand;
    `forecast_targets` does.
    """
    sm = float(window_s if smooth_s is None else smooth_s)
    reach = 0.5 * sm + float(truth_dt_s)
    margin = float(window_s) - reach
    # A margin of exactly zero means the lookahead reaches the anchor itself, and
    # in floating point it can come out as +1e-16 and pass. A guard that a
    # rounding error can satisfy is not a guard.
    if margin <= 1e-9 * max(1.0, float(window_s)):
        raise ValueError(
            f"the anchored frame's course reaches {reach:.3f} s past the window "
            f"start but the forecast anchor is only {window_s:.3f} s past it: "
            "the frame would see the horizon it is used to predict")
    return margin


def measure_course_reach_s(t_truth_s, pos_truth_m, *, perturb_index: int,
                           smooth_s: float = L.WINDOW_S,
                           delta_m: float = 1.0) -> float:
    """MEASURED course lookahead: perturb the reference at every sample strictly
    after `perturb_index`, recompute the course, and report how far BEFORE the
    perturbation the earliest affected course sample lies.

    This ships beside the analytic formula rather than instead of it because they
    answer different questions. The formula is a claim about what the code does;
    this is an observation of what it did. On ULISS they disagree by one sample,
    and the measurement is the one to believe.

    The reach is measured from the FIRST PERTURBED truth sample (`k + 1`) to the
    earliest course sample that moves, which is the quantity that answers "how
    far ahead can the course see". Measuring from the index instead is an
    off-by-one and it is the difference between reporting 0.4 s and 0.5 s.

    Returns the reach in seconds (0.0 when nothing before the perturbation
    moves, which would mean the course is causal).
    """
    t = np.asarray(t_truth_s, float)
    pos = np.asarray(pos_truth_m, float).copy()
    k = int(perturb_index)
    if not 1 <= k < len(t) - 1:
        raise ValueError("perturb_index must be strictly inside the track")
    base, _ = L.track_course(t, pos, smooth_s=smooth_s)
    bumped = pos.copy()
    bumped[k + 1:, 0] += float(delta_m)
    after, _ = L.track_course(t, bumped, smooth_s=smooth_s)
    moved = np.flatnonzero(np.abs(after - base) > 1e-12)
    if moved.size == 0 or moved[0] > k:
        return 0.0
    return float(t[k + 1] - t[moved[0]])


# ---------------------------------------------------------------------------
# targets: the future, in the window's own frame
# ---------------------------------------------------------------------------

def forecast_targets(tracks: dict, ws: L.WindowSet,
                     horizons_s: Sequence[float] = HORIZON_LADDER_S,
                     *, window_s: Optional[float] = None):
    """Future displacement targets for an EXISTING `WindowSet`.

    Reuses `sim.learned_motion.make_windows` output verbatim -- the inputs, the
    anchored frame and the frame yaw are Chapter 8's, unchanged -- and only adds
    what this chapter needs: where the platform actually went AFTER the window.

    Returns `(targets, valid, margins)`:
      * `targets` is (n, H, 2), the displacement from the anchor
        `t_start + window_s` in the window's own anchored frame;
      * `valid` is (n,) False for any window whose longest horizon runs off the
        end of its track's truth. Extrapolating a reference to fill a target is
        how a model gets trained on a straight line that never happened, so those
        windows are dropped rather than clipped;
      * `margins` maps each track to its `anchor_frame_causal_margin_s`, computed
        with the truth step MEASURED FROM THAT TRACK rather than assumed. Publish
        it: a guard whose result is not in the artifact cannot be audited later.
    """
    h = np.asarray(horizons_s, float)
    if np.any(h <= 0) or np.any(np.diff(h) <= 0):
        raise ValueError("horizons_s must be strictly increasing and positive")
    win = float(ws.window_s if window_s is None else window_s)

    n = len(ws)
    targets = np.zeros((n, h.size, 2), dtype=np.float32)
    valid = np.zeros(n, dtype=bool)
    margins = {}
    for label in np.unique(ws.track):
        tr = tracks[str(label)]
        tt = np.asarray(tr["t_s"], float)
        pos = np.asarray(tr["pos_m"], float)[:, :2]
        # The truth step of THIS reference, not a nominal one.
        dt_truth = float(np.median(np.diff(tt)))
        margins[str(label)] = assert_frame_is_causal_for_forecast(
            window_s=win, truth_dt_s=dt_truth)
        sel = np.flatnonzero(ws.track == label)
        t_anchor = ws.t_start_s[sel] + win
        ok = (t_anchor + h[-1]) <= tt[-1]
        p_a = np.stack([np.interp(t_anchor, tt, pos[:, c]) for c in range(2)], -1)
        for k, hk in enumerate(h):
            p_h = np.stack([np.interp(t_anchor + hk, tt, pos[:, c])
                            for c in range(2)], -1)
            d = p_h - p_a
            psi = -ws.frame_yaw_rad[sel]
            c, s_ = np.cos(psi), np.sin(psi)
            targets[sel, k, 0] = c * d[:, 0] - s_ * d[:, 1]
            targets[sel, k, 1] = s_ * d[:, 0] + c * d[:, 1]
        valid[sel] = ok
    return targets, valid, margins


# ---------------------------------------------------------------------------
# the embedding, and the head that reads it
# ---------------------------------------------------------------------------

def window_embedding(backbone, x_norm):
    """The backbone's pooled window embedding, (n, channels).

    This reproduces the first two lines of the backbone's own `forward`, which is
    a DRY hazard and is therefore pinned by a test: feeding this embedding
    through `backbone.head` must reproduce `backbone(x)` EXACTLY, mean and
    clamped log-sigma alike. If the backbone's forward ever changes shape, that
    test fails here rather than a number moving silently downstream.
    """
    import torch
    with torch.no_grad():
        return backbone.blocks(backbone.stem(x_norm)).mean(dim=-1)


def embedding_dim(backbone) -> int:
    return int(backbone.head.in_features)


@dataclass
class HeadConfig:
    horizons_s: tuple = tuple(HORIZON_LADDER_S)
    hidden: int = 64
    lr: float = 1e-3
    weight_decay: float = 1e-4
    batch_size: int = 128
    epochs: int = 200
    mse_epochs: int = 10
    patience: int = 25
    seed: int = 0
    device: str = "cpu"
    freeze_backbone: bool = True

    def as_dict(self):
        return asdict(self)


def build_head(embed_dim: int, n_horizons: int, hidden: int = 64):
    """A deliberately small multilayer perceptron: embedding -> per-rung mean and
    per-rung uncertainty.

    OUTPUT FORM IS THE PROTOCOL'S (section 1.3): four numbers per rung, a mean
    and a log-sigma on each axis, so a DIAGONAL 2-D Gaussian in the anchored
    frame -- sixteen numbers for the four-rung ladder. Chapter 8's
    `LOG_SIGMA_MIN/MAX` clamp is inherited rather than redefined, so the head and
    the model it sits on share one sigma convention.

    Diagonal IN THE ANCHORED FRAME is not diagonal in the navigation frame:
    `Forecast.rotated` turns it into a full 2x2, which is correct and is the
    reason the rest of the package carries full matrices. The anchored frame's
    first axis is the direction of travel, so a diagonal there is exactly the
    along-track/cross-track split a motion forecast wants, and forcing it to be
    diagonal in NED instead would have been the error.

    NO MIXTURE. MP-R4(4) permits one small head; a mixture is a different output
    contract, a different loss, a different metric family and a different filter
    interface. The chapter surveys mixtures and does not emit one.

    The rungs share the embedding and have independent output rows, so a longer
    horizon is free to be both more wrong and less certain than a shorter one,
    which is the behaviour the chapter is looking for. Nothing constrains the
    ladder to be monotone; if the trained head reports a covariance that shrinks
    with horizon, that is a finding about the fit and it should be printed, not
    designed away.
    """
    import torch
    import torch.nn as nn

    class ForecastHead(nn.Module):
        def __init__(self):
            super().__init__()
            self.n_horizons = int(n_horizons)
            self.net = nn.Sequential(
                nn.Linear(int(embed_dim), int(hidden)), nn.GELU(),
                nn.Linear(int(hidden), int(n_horizons) * 4))

        def forward(self, e):
            o = self.net(e).view(-1, self.n_horizons, 4)
            mean = o[..., :2]
            log_sigma = o[..., 2:4].clamp(LOG_SIGMA_MIN, LOG_SIGMA_MAX)
            return mean, log_sigma

    return ForecastHead()


def covariance_from_log_sigma(log_sigma):
    """(.., 2, 2) diagonal covariance from two log-sigmas. ONE definition of what
    the head's outputs mean, shared by the loss, the predictor and the tests.

    Built through the Cholesky factor (`diag(exp(log_sigma))`) rather than by
    squaring into a matrix, so every emitted covariance is positive definite by
    construction at every rung, for every input, including an untrained one. A
    filter handed an indefinite R does not fail loudly; it fails later.
    """
    import torch
    d = torch.exp(log_sigma)
    L_ = torch.zeros(log_sigma.shape[:-1] + (2, 2), dtype=log_sigma.dtype,
                     device=log_sigma.device)
    L_[..., 0, 0] = d[..., 0]
    L_[..., 1, 1] = d[..., 1]
    return L_ @ L_.transpose(-1, -2)


def forecast_nll(mean, log_sigma, target):
    """Gaussian negative log-likelihood, summed over rungs and averaged over
    windows, in the exact form protocol section 3.2 scores:
    `0.5 [ e^T Sigma^-1 e + ln det(2 pi Sigma) ]`.

    Summed over rungs rather than averaged, so adding a rung to the ladder does
    not silently reweight the ones already there -- a loss that changes meaning
    when the ladder changes is a loss that cannot be compared between runs.
    """
    import numpy as _np
    import torch
    var = torch.exp(2.0 * log_sigma)
    e2 = (target - mean) ** 2
    per_axis = 0.5 * (e2 / var + 2.0 * log_sigma + float(_np.log(2.0 * _np.pi)))
    return per_axis.sum(dim=-1).sum(dim=-1).mean()


def forecast_mse(mean, target):
    """Stage-one loss: squared displacement error summed over rungs. Same staged
    schedule as the backbone's own training (`sec:mm-uncertainty`), for the same
    reason: optimise the likelihood of a mean that is still garbage and the
    cheapest way down is an enormous variance."""
    return ((mean - target) ** 2).sum(dim=-1).sum(dim=-1).mean()


# ---------------------------------------------------------------------------
# training
# ---------------------------------------------------------------------------

@dataclass
class HeadTrainResult:
    val_nll: float
    epochs_run: int
    n_params: int
    n_train_windows: int
    n_val_windows: int
    split: dict
    smoke: bool
    history: list = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


def train_head(backbone, emb_train, y_train, emb_val, y_val, cfg: HeadConfig, *,
               split: Optional[Split] = None, smoke: bool = False):
    """Train the forecast head on precomputed embeddings.

    Embeddings are precomputed rather than recomputed per batch because the
    backbone is frozen: running it once per window is the same arithmetic, done
    once. `cfg.freeze_backbone = False` is refused rather than implemented,
    because unfreezing it produces a second set of backbone weights under
    Chapter 8's one-model rule, and that is a chapter-level decision, not a
    training flag.

    REFUSES a full-size run while the split is provisional (MP-R4(4): no
    empirical result before the protocol governs it). `smoke=True` allows a tiny
    run for a smoke test, and stamps the result so no number from it can be
    mistaken for a measurement.
    """
    import torch
    if not cfg.freeze_backbone:
        raise NotImplementedError(
            "unfreezing the Chapter 8 backbone would create a second set of "
            "weights under the one-model rule; that is a chapter decision, not "
            "a training flag")
    sp = split or resolve_split()
    if sp.provisional and not smoke:
        raise RuntimeError(
            f"the held-out split is PROVISIONAL ({sp.source}). A full training "
            "run waits on Sable's protocol "
            f"({PROTOCOL_PATH.name}); pass smoke=True for a tiny run whose "
            "output is stamped as a smoke result and cannot be printed.")

    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)
    dev = torch.device(cfg.device)
    head = build_head(emb_train.shape[1], len(cfg.horizons_s), cfg.hidden).to(dev)
    opt = torch.optim.AdamW(head.parameters(), lr=cfg.lr,
                            weight_decay=cfg.weight_decay)
    xt = torch.as_tensor(np.asarray(emb_train, np.float32)).to(dev)
    yt = torch.as_tensor(np.asarray(y_train, np.float32)).to(dev)
    xv = torch.as_tensor(np.asarray(emb_val, np.float32)).to(dev)
    yv = torch.as_tensor(np.asarray(y_val, np.float32)).to(dev)

    best, best_state, best_epoch, hist = np.inf, None, 0, []
    n = xt.shape[0]
    for epoch in range(cfg.epochs):
        head.train()
        perm = torch.randperm(n, device=dev)
        for k in range(0, n, cfg.batch_size):
            idx = perm[k:k + cfg.batch_size]
            mean, log_sigma = head(xt[idx])
            loss = (forecast_mse(mean, yt[idx]) if epoch < cfg.mse_epochs
                    else forecast_nll(mean, log_sigma, yt[idx]))
            opt.zero_grad()
            loss.backward()
            opt.step()
        head.eval()
        with torch.no_grad():
            vnll = float(forecast_nll(*head(xv), yv))
        hist.append(vnll)
        if epoch >= cfg.mse_epochs and vnll < best - 1e-6:
            best, best_epoch = vnll, epoch
            best_state = {k: v.detach().clone()
                          for k, v in head.state_dict().items()}
        if epoch - best_epoch > cfg.patience and epoch > cfg.mse_epochs:
            break
    if best_state is not None:
        head.load_state_dict(best_state)
    return head, HeadTrainResult(
        val_nll=float(best if np.isfinite(best) else hist[-1]),
        epochs_run=len(hist),
        n_params=int(sum(p.numel() for p in head.parameters())),
        n_train_windows=int(n), n_val_windows=int(xv.shape[0]),
        split=sp.as_dict(), smoke=bool(smoke), history=hist)


def save_head_checkpoint(path, head, cfg: HeadConfig, meta: dict):
    """One artifact: the head's weights, the ladder they answer, the config that
    produced them, and the split they are allowed to be scored under. The
    backbone is referenced by name, never copied -- two copies of the Chapter 8
    weights on disk is exactly the drift the one-model rule forbids."""
    import torch
    torch.save({"state_dict": {k: v.cpu() for k, v in head.state_dict().items()},
                "cfg": cfg.as_dict(), "meta": dict(meta),
                "backbone": BACKBONE_CKPT}, path)


def load_head_checkpoint(path, device: str = "cpu"):
    import torch
    blob = torch.load(path, map_location="cpu", weights_only=False)
    cfg = HeadConfig(**blob["cfg"])
    head = build_head(int(blob["meta"]["embed_dim"]), len(cfg.horizons_s),
                      cfg.hidden).to(torch.device(device))
    head.load_state_dict(blob["state_dict"])
    head.eval()
    return head, cfg, blob["meta"]


# ---------------------------------------------------------------------------
# inference: the head as a Forecast source
# ---------------------------------------------------------------------------

def predict_forecasts(backbone, head, x_norm, cfg: HeadConfig, *,
                      device: str = "cpu"):
    """(n, H, 2) means and (n, H, 2, 2) covariances for a batch of NORMALISED
    windows. Deterministic: no dropout, fixed order."""
    import torch
    dev = torch.device(device)
    backbone.eval(); head.eval()
    with torch.no_grad():
        e = window_embedding(backbone, torch.as_tensor(
            np.asarray(x_norm, np.float32)).to(dev))
        mean, log_sigma = head(e)
        cov = covariance_from_log_sigma(log_sigma)
    return mean.cpu().numpy().astype(float), cov.cpu().numpy().astype(float)


def head_forecaster(backbone, head, norm: L.Normaliser, cfg: HeadConfig, *,
                    windows: L.WindowSet, device: str = "cpu",
                    to_nav_frame: bool = True,
                    state_source: str = "1 s inertial window, anchored frame "
                                        "(truth course at window start -- "
                                        "OPTIMISTIC stand-in, Ch8 convention)"
                    ) -> Callable[[float], Forecast]:
    """Wrap the pair as the `(t_anchor_s) -> Forecast` callable
    `prediction.scoring` consumes, so the head is scored by exactly the same pass
    as every classical rung.

    The anchor is the window END, so the window supplying the forecast at anchor
    `t` is the one starting at `t - window_s`. Windows are matched by that start
    time and the match must be EXACT to floating-point tolerance, not to the
    nearest window: silently answering from a neighbouring window would make the
    head look better or worse than it is, depending on which way the platform
    turned. A caller therefore aligns its anchors to the window grid
    (`t_first_s = windows.t_start_s.min() + window_s`, `stride_s` equal to the
    window stride), and hears about it immediately if it does not.

    `to_nav_frame` rotates the forecast out of the window-anchored frame by that
    window's own `frame_yaw_rad`. That yaw is truth-derived (the Chapter 8
    convention), so a navigation-frame number from this path is disclosed as
    carrying an optimistic heading.
    """
    ws = windows
    win = float(ws.window_s)
    starts = np.asarray(ws.t_start_s, float)
    order = np.argsort(starts)
    starts_sorted = starts[order]
    x_norm = norm.apply(ws.x)
    means, covs = predict_forecasts(backbone, head, x_norm, cfg, device=device)
    h = np.asarray(cfg.horizons_s, float)
    # Tight on purpose: wide enough only for the drift an `arange` accumulates.
    tol = 1e-6

    def f(t_anchor_s: float) -> Forecast:
        t_start = float(t_anchor_s) - win
        j = int(np.argmin(np.abs(starts_sorted - t_start)))
        if abs(starts_sorted[j] - t_start) > tol:
            raise KeyError(
                f"no window starts at {t_start:.3f} s (nearest is "
                f"{starts_sorted[j]:.3f} s, tolerance {tol:.3f} s): the head "
                "cannot be asked for an anchor it has no window for")
        i = int(order[j])
        fc = Forecast(t_anchor_s=float(t_anchor_s), horizons_s=h,
                      disp_mean_m=means[i], disp_cov_m2=covs[i], dim=2,
                      source="learned forecast head over the Ch8 backbone",
                      state_source=state_source)
        return fc.rotated(float(ws.frame_yaw_rad[i])) if to_nav_frame else fc

    return f


def checkpoint_sha256(path) -> str:
    """SHA256 of a model checkpoint on disk.

    MP-R18 item 8: a trained checkpoint follows Chapter 8's convention and carries its
    metadata INSIDE the `.pt` rather than in a `.prov.json` beside it, so the
    compensating discipline is that every artifact which CONSUMES one records its
    hash. A filename is not a version: `09p_forecast_head_car.pt` named the same file
    before and after the window-collision fix moved its floor from 17.9 m to 22.2 m,
    and only a hash would have said so.
    """
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def weight_sha256(path) -> str:
    """SHA256 of a checkpoint's WEIGHTS, independent of everything around them.

    THE PROBLEM THIS SOLVES (simulation-expert's proposal, 2026-09-17). A `.pt` is a
    pickle of weights AND metadata, so writing one extra provenance field into the
    record changes the file's bytes while the model is the same model. This arc did it
    three times: the pedestrian head, the car backbone and the fallback head were all
    re-saved with new metadata and every `state_dict` came back BIT-IDENTICAL. A
    consumer holding only the file hash sees those as a retrain and cannot tell them
    from one, which is the exact question a reader of a cost or accuracy table needs
    answered.

    So the weight hash covers the tensors and NOTHING else: for each parameter in
    sorted name order, the name, the shape, the dtype and the raw bytes. Name and
    shape are included deliberately -- a renamed or reshaped layer is a different
    model even when the bytes happen to coincide, and a hash that could not see that
    would be worse than none.
    """
    import hashlib
    import torch
    blob = torch.load(Path(path), map_location="cpu", weights_only=False)
    state = blob.get("state_dict", blob) if isinstance(blob, dict) else blob
    h = hashlib.sha256()
    for key in sorted(state):
        t = state[key]
        h.update(key.encode())
        h.update(repr(tuple(t.shape)).encode())
        h.update(str(t.dtype).encode())
        h.update(t.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def checkpoint_weight_digests(paths) -> dict:
    """`{filename: weight_sha256}` for the checkpoints an emitter opened.

    Published BESIDE `consumed_checkpoints` rather than inside it, so every existing
    reader of that block keeps working and the new field is greppable on its own name.
    Read the pair together: file hash differs and weight hash matches means a
    METADATA-ONLY rewrite; both differ means a RETRAIN.
    """
    out = {}
    for p in paths:
        if p is None:
            continue
        p = Path(p)
        if p.exists():
            out[p.name] = weight_sha256(p)
    return out


def checkpoint_digests(paths) -> dict:
    """`{filename: sha256}` for the checkpoints an emitter actually OPENED.

    Built from the paths the loader returned rather than from a list of names kept
    beside it, because a hand-maintained list is free to drift from what was really
    read -- which is the failure this whole discipline exists to catch.
    """
    out = {}
    for p in paths:
        if p is None:
            continue
        p = Path(p)
        if p.exists():
            out[p.name] = checkpoint_sha256(p)
    return out


def backbone_path(fast: bool = False) -> Path:
    """Where the Chapter 8 checkpoint lives. `sim.cache.DATA_DIR` is the
    committed origin, so this resolves without any environment set."""
    return Path(DATA_DIR) / f"{BACKBONE_CKPT_FAST if fast else BACKBONE_CKPT}.pt"
