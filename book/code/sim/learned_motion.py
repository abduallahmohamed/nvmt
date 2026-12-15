"""The Ch7 case-study learned motion model (`sec:mm-learned`, `sec:mm-uncertainty`,
`sec:mm-case-study`), implemented to the MODEL SPEC in the chapter source.

A window of conditioned inertial samples goes in, a displacement over that window
and its uncertainty come out, and a filter consumes the pair as a measurement. The
model is deliberately small: the cleared commercial-safe corpus is about half an
hour of real walking (CH7-R4.1), and a network sized for a leaderboard would simply
memorise two subjects. The point of this artifact is that its failure modes are
measurable and teach the chapter, per CH7-R4.8.

Three things here are correctness, not taste, and each has a test:

  * the FRAME. Windows are rotated into a gravity-aligned, window-anchored frame,
    so the model never sees absolute heading and cannot learn the training routes'
    compass directions. Yaw-rotating an entire recording must leave the output
    unchanged in its own frame; re-orienting in roll and pitch must leave it nearly
    unchanged.
  * the SPLIT. Train and test are separated BY SUBJECT. Training windows overlap
    heavily as augmentation, so any within-track split leaks by construction --
    that is the silent error of this literature and the first thing a skeptical
    reader checks.
  * the NORMALISATION. Statistics come from the training split only, are shared
    across each sensor triad rather than per axis (per-axis scaling breaks the
    rotational symmetry the frame handling just bought), and are persisted with the
    weights.

TWO DOCUMENTED DEVIATIONS FROM THE SPEC, both forced by the data:
  1. The output is a 2D horizontal displacement plus 2 log-variances, not 3D plus 3.
     ULISS's reference trajectory is `(tow, pos_x, pos_y)` -- there is no vertical
     channel to supervise against, so a third output would be unsupervised.
  2. The anchored frame's yaw is the truth COURSE at the window start, not the
     attitude filter's own yaw. It has to be: the device-yaw-minus-course angle
     varies by about 1692 degrees across one track, which position-only truth cannot
     decompose into filter drift versus real re-orientation of the device, and which
     either way leaves a network nothing to fit but zero (measured, `track_course`). The course is an
     OPTIMISTIC stand-in for the heading a deployed tracker would supply, and it is
     applied to the input and the target alike, so it removes absolute heading
     without handing over the displacement direction. Disclosed with every number.
"""
from dataclasses import dataclass, asdict, field
from typing import Optional, Sequence

import numpy as np

from .attitude import MahonyFilter, rotmat

# The window the spec fixes, and the rate the spec fixes. Both are model
# hyperparameters rather than properties of the data, so they live here.
WINDOW_S = 1.0
INPUT_FS_HZ = 50.0
TRAIN_STRIDE_S = 0.1
EVAL_STRIDE_S = 1.0

# THE SPLIT (CH7-R4.1 / R4.3, blocking; CH7-R4.22 makes it the chapter's ONLY split).
# By SUBJECT, not by window: subject S1 trains and validates, subject S2 is the test
# set and is touched once. It lives here rather than in a script because two scripts
# use it -- the assessment battery and the case study -- and the chapter quotes ONE
# model everywhere. A second copy would be free to drift, and a case study evaluated
# on a training subject is the first thing a skeptical reader checks.
TRAIN_TRACKS = ("S1_TEST_01", "S1_TEST_02")
VAL_TRACKS = ("S1_TEST_03",)
TEST_TRACKS = ("S2_TEST_04", "S2_TEST_05", "S2_TEST_06")

# log-sigma clamp: sigma from 1 mm to 100 m over a window. Wide enough never to bind
# on a sane prediction, tight enough that an early-training excursion cannot produce
# an inf loss.
LOG_SIGMA_MIN, LOG_SIGMA_MAX = np.log(1e-3), np.log(1e2)

# ULISS's MTi-7 reads +g on its up axis: map its axes onto the book's
# Forward-Right-Down convention (_shared.md accel-sign fieldnote).
ULISS_FRAME_SIGN = (1.0, -1.0, -1.0)


# ---------------------------------------------------------------------------
# frame handling: gravity-aligned, window-anchored
# ---------------------------------------------------------------------------

def track_attitude(accel_frd: np.ndarray, gyro_frd: np.ndarray, fs_hz: float,
                   kp: float = 0.5) -> np.ndarray:
    """Per-sample body-to-world rotation for one track, from the book's own Ch3
    attitude filter (`sim.attitude.MahonyFilter`) run without a magnetometer.

    Roll and pitch are observable from gravity; yaw is not, so the yaw of the
    returned frame is an arbitrary but CONSISTENT origin -- exactly what a
    window-anchored frame needs. Returns (n,3,3)."""
    f = MahonyFilter(kp=kp, ki=0.0)
    q = f.run(np.asarray(gyro_frd, float), np.asarray(accel_frd, float),
              None, fs_hz)
    return np.stack([rotmat(qi) for qi in q], axis=0)


def _yaw_of(R: np.ndarray) -> np.ndarray:
    """Heading of a body-to-world rotation, measured in the world's horizontal
    plane: the direction the body forward axis points."""
    x = R[..., :, 0]
    return np.arctan2(x[..., 1], x[..., 0])


def track_course(t_truth_s, pos_truth_m, *, smooth_s: float = 1.0):
    """The direction of travel along a track, smoothed over one gait cycle, and a
    mask marking where it is defined.

    This is the yaw the window-anchored frame uses, and the reason is measured
    rather than stylistic. The alternative -- referencing the frame to the attitude
    filter's own yaw -- does not survive contact with a handheld whose truth is
    position-only: the device-yaw-minus-course angle VARIES by roughly 1692 degrees
    across a single 347 s ULISS track. Be careful what that number is. Position-only
    truth yields COURSE, not device yaw, so the variation cannot be decomposed into
    filter drift and the subject genuinely re-orienting the device relative to its
    direction of travel; 4.9 deg/s would be high for pure drift on this unit, so some
    of it is plausibly real re-orientation. Either way a per-track constant offset
    cannot absorb it, the target direction becomes inconsistent between windows, and
    the best model a network can fit is one that predicts nothing.

    Using the course means the frame's yaw comes from the truth here. In deployment
    the tracker supplies it -- the filter always has a heading estimate, and Ch6
    measured that estimate converging to a few degrees once motion makes it
    observable -- so this is an OPTIMISTIC stand-in for a filter heading, disclosed
    wherever the resulting numbers are reported. Both the input window and the
    target are rotated by the same angle, so it removes absolute heading without
    handing the network the answer.

    Smoothing over `smooth_s` matters for the same reason it did for the classical
    baselines: the reference is FOOT-mounted, so an instantaneous course alternates
    between stance and swing rather than tracking travel.
    """
    t = np.asarray(t_truth_s, float)
    pos = np.asarray(pos_truth_m, float)
    dt = float(np.median(np.diff(t)))
    k = max(1, int(round(smooth_s / dt)))
    ker = np.ones(k) / k
    sm = np.stack([np.convolve(pos[:, c], ker, mode="same") for c in range(pos.shape[1])],
                  axis=1)
    v = np.gradient(sm, dt, axis=0)
    sp = np.linalg.norm(v, axis=1)
    course = np.arctan2(v[:, 1], v[:, 0])
    # HOLD the last defined heading through a stop rather than dropping it. A course
    # needs displacement, so it is genuinely undefined at rest -- but dropping those
    # windows would drop the standing-still windows, and standing-still drift is the
    # single most diagnostic number for a learned motion model. Holding the last
    # heading is also what a filter does through a stop, so the anchored frame at
    # rest is the frame the deployed system would use.
    defined = sp > 0.15
    if defined.any():
        idx = np.maximum.accumulate(np.where(defined, np.arange(course.size), 0))
        course = np.unwrap(course)[idx]
    return course, sp


def _rz(psi: float) -> np.ndarray:
    c, s = np.cos(psi), np.sin(psi)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


# ---------------------------------------------------------------------------
# windowing
# ---------------------------------------------------------------------------

@dataclass
class WindowSet:
    """Windows ready for training or evaluation. `x` is (n, 6, L) with the channel
    axis second, as a 1-D convolution wants it; `y` is (n, 2) horizontal
    displacement in each window's OWN anchored frame; `frame_yaw` is the frame's
    heading in the truth frame, so a prediction can be rotated back for scoring."""
    x: np.ndarray
    y: np.ndarray
    t_start_s: np.ndarray
    frame_yaw_rad: np.ndarray
    true_speed_ms: np.ndarray
    track: np.ndarray
    fs_hz: float
    window_s: float

    def __len__(self):
        return int(self.x.shape[0])


def make_windows(tracks: dict, *, window_s: float = WINDOW_S,
                 stride_s: float = EVAL_STRIDE_S,
                 frame_sign=ULISS_FRAME_SIGN,
                 nominal_fs_hz: Optional[float] = None,
                 min_course_speed_ms: float = 0.3) -> WindowSet:
    """Cut a set of tracks into windows in the gravity-aligned, window-anchored
    frame, with the truth displacement expressed in the SAME frame.

    `tracks` is the mapping `sim.metrics.load_uliss_battery_tracks` returns, so the
    inertial stream has already been anti-alias filtered down to its target rate by
    the one shared code path.
    """
    X, Y, T0, PSI, SPD, TRK = [], [], [], [], [], []
    fs_out = None
    # ONE window length for every track and every rate. Per-track sample rates differ
    # slightly (199.8 to 201.2 Hz on ULISS), so deriving the length from each track's
    # own rate produces windows of different lengths that cannot be stacked -- and at
    # some rates it fails only on one track, which is the worst kind of bug.
    nominal = nominal_fs_hz or float(next(iter(tracks.values()))["imu_fs_hz"])
    L = int(round(window_s * nominal))
    for label, tr in tracks.items():
        sign = np.asarray(frame_sign, float)
        acc = np.asarray(tr["accel_ms2"], float) * sign
        gyr = np.asarray(tr["gyro_rads"], float) * sign
        it = np.asarray(tr["imu_t_s"], float)
        fs = float(tr["imu_fs_hz"])
        fs_out = fs if fs_out is None else fs_out
        R = track_attitude(acc, gyr, fs)
        # to a gravity-aligned frame once; its yaw origin is arbitrary and is replaced
        # per window by the anchored yaw below, so the network sees no absolute heading
        acc_w = np.einsum("nij,nj->ni", R, acc)
        gyr_w = np.einsum("nij,nj->ni", R, gyr)
        yaw = _yaw_of(R)
        step = max(1, int(round(stride_s * fs)))
        tt, pos = np.asarray(tr["t_s"], float), np.asarray(tr["pos_m"], float)
        course, course_sp = track_course(tt, pos, smooth_s=window_s)
        for j0 in range(0, len(it) - L - 1, step):
            j1 = j0 + L
            t0, t1 = it[j0], it[j1]
            if t0 < tt[0] or t1 > tt[-1]:
                continue
            psi = float(np.interp(t0, tt, course))
            # TWO anchors, and both are drift-free, which is the whole point:
            #  * the INPUT is rotated by the attitude filter's own yaw AT THE WINDOW
            #    START, so it becomes device-relative. The filter's yaw drifts badly
            #    over minutes, but this subtraction cancels the drift exactly, because
            #    the same integration produced both terms.
            #  * the TARGET is rotated by the truth COURSE at the window start, so it
            #    becomes travel-relative and is drift-free by construction.
            # What is left between the two frames is the device's physical orientation
            # relative to its direction of travel -- the carry angle, roughly constant
            # for a fixed carry mode, and a thing the network can absorb. Referencing
            # the target to the filter's yaw instead is what fails: the drift makes the
            # target direction inconsistent between windows and the best available fit
            # is a model that predicts nothing.
            a_win = (_rz(-yaw[j0]) @ acc_w[j0:j1].T).T
            g_win = (_rz(-yaw[j0]) @ gyr_w[j0:j1].T).T
            p0 = np.array([np.interp(t0, tt, pos[:, 0]), np.interp(t0, tt, pos[:, 1])])
            p1 = np.array([np.interp(t1, tt, pos[:, 0]), np.interp(t1, tt, pos[:, 1])])
            d_truth = p1 - p0
            c, s = np.cos(-psi), np.sin(-psi)
            d_frame = np.array([c * d_truth[0] - s * d_truth[1],
                                s * d_truth[0] + c * d_truth[1]])
            if a_win.shape[0] != L:
                continue
            X.append(np.concatenate([a_win, g_win], axis=1).T.astype(np.float32))
            Y.append(d_frame.astype(np.float32))
            T0.append(t0)
            PSI.append(psi)
            SPD.append(np.linalg.norm(d_truth) / (t1 - t0))
            TRK.append(label)
    return WindowSet(x=np.stack(X), y=np.stack(Y), t_start_s=np.array(T0),
                     frame_yaw_rad=np.array(PSI), true_speed_ms=np.array(SPD),
                     track=np.array(TRK), fs_hz=float(fs_out), window_s=window_s)


# ---------------------------------------------------------------------------
# normalisation: per SENSOR TRIAD, from the train split only
# ---------------------------------------------------------------------------

@dataclass
class Normaliser:
    """One scale per sensor triad, never per axis: a per-axis scale would undo the
    rotational symmetry the frame handling just established. Persisted with the
    weights, because a model and its input statistics are one artifact."""
    accel_mean: float = 0.0
    accel_scale: float = 1.0
    gyro_mean: float = 0.0
    gyro_scale: float = 1.0

    @classmethod
    def fit(cls, x: np.ndarray) -> "Normaliser":
        a, g = x[:, :3, :], x[:, 3:, :]
        return cls(accel_mean=float(a.mean()), accel_scale=float(a.std() + 1e-9),
                   gyro_mean=float(g.mean()), gyro_scale=float(g.std() + 1e-9))

    def apply(self, x: np.ndarray) -> np.ndarray:
        out = np.array(x, dtype=np.float32, copy=True)
        out[:, :3, :] = (out[:, :3, :] - self.accel_mean) / self.accel_scale
        out[:, 3:, :] = (out[:, 3:, :] - self.gyro_mean) / self.gyro_scale
        return out

    def as_dict(self):
        return asdict(self)


# ---------------------------------------------------------------------------
# the network
# ---------------------------------------------------------------------------

def build_tcn(in_ch: int = 6, channels: int = 32, blocks: int = 4,
              kernel: int = 5, out_dim: int = 2):
    """A dilated 1-D temporal convolutional stack with residual blocks, per the
    spec: dilations 1, 2, 4, 8 over `blocks` blocks, then global average pooling and
    a head emitting `out_dim` means and `out_dim` log-variances.

    The two published anchors are TLIO's 1-D ResNet-18 and TinyOdom's TCN. The
    ResNet is about eleven million parameters, two orders of magnitude past what half
    an hour of data supports, so the TCN is the honest choice here and the capacity
    ablation varies `channels` rather than swapping architecture.
    """
    import torch
    import torch.nn as nn

    class ResBlock(nn.Module):
        def __init__(self, ch, dilation):
            super().__init__()
            pad = dilation * (kernel - 1) // 2
            self.c1 = nn.Conv1d(ch, ch, kernel, padding=pad, dilation=dilation)
            self.c2 = nn.Conv1d(ch, ch, kernel, padding=pad, dilation=dilation)
            self.n1, self.n2 = nn.BatchNorm1d(ch), nn.BatchNorm1d(ch)
            self.act = nn.GELU()

        def forward(self, x):
            h = self.act(self.n1(self.c1(x)))
            h = self.n2(self.c2(h))
            return self.act(x + h)

    class TCN(nn.Module):
        def __init__(self):
            super().__init__()
            self.stem = nn.Conv1d(in_ch, channels, kernel, padding=kernel // 2)
            self.blocks = nn.Sequential(*[ResBlock(channels, 2 ** k)
                                          for k in range(blocks)])
            self.head = nn.Linear(channels, 2 * out_dim)
            self.out_dim = out_dim

        def forward(self, x):
            h = self.blocks(self.stem(x)).mean(dim=-1)
            o = self.head(h)
            mean, log_sigma = o[:, :self.out_dim], o[:, self.out_dim:]
            return mean, log_sigma.clamp(LOG_SIGMA_MIN, LOG_SIGMA_MAX)

    return TCN()


def static_cost(channels: int = 32, blocks: int = 4, kernel: int = 5,
                in_ch: int = 6, length: int = 50, out_dim: int = 2) -> dict:
    """ANALYTIC multiply-accumulate count and peak activation working set for one
    forward pass, for `sec:mm-embedded`'s cost table.

    Counted, not measured, and deliberately so: a measured energy figure needs a rig
    this book does not have, and CH7-R3.6 keeps energy claims to published sources.
    Multiply-accumulates and the activation working set are architectural facts that
    follow from the shapes, so they are ours to state exactly. Peak working set is
    the two buffers a residual block needs live at once (its input, which the skip
    connection holds, and the tensor being computed), at 4 bytes per float32."""
    macs = in_ch * channels * kernel * length                  # stem
    per_block = 2 * channels * channels * kernel * length      # two convs per block
    macs += blocks * per_block
    macs += channels * 2 * out_dim                             # head, after pooling
    act_elems = 2 * channels * length                          # skip + working tensor
    return {"channels": int(channels), "blocks": int(blocks), "kernel": int(kernel),
            "input_len": int(length), "macs": int(macs),
            "macs_per_second_at_1hz_window": int(macs),
            "peak_activation_elems": int(act_elems),
            "peak_activation_bytes_fp32": int(act_elems * 4),
            "params": int(in_ch * channels * kernel + channels
                          + blocks * (2 * (channels * channels * kernel + channels)
                                      + 4 * channels)
                          + channels * 2 * out_dim + 2 * out_dim),
            "note": "analytic counts; no energy figure (R3.6)"}


def count_params(model) -> int:
    return int(sum(p.numel() for p in model.parameters() if p.requires_grad))


def gaussian_nll(mean, log_sigma, target, beta: float = 0.0):
    """Diagonal-Gaussian negative log-likelihood, with the beta-NLL variant of
    seitzer2022betanll available: weighting each term by sigma^(2*beta) stops the
    model buying likelihood by inflating variance on the hard windows, which is
    exactly the tail the chapter cares about."""
    import torch
    var = torch.exp(2.0 * log_sigma)
    nll = 0.5 * ((target - mean) ** 2 / var + 2.0 * log_sigma)
    if beta > 0.0:
        nll = nll * var.detach() ** beta
    return nll.sum(dim=-1).mean()


@dataclass
class TrainConfig:
    channels: int = 32
    blocks: int = 4
    kernel: int = 5
    lr: float = 1e-3
    weight_decay: float = 1e-4
    batch_size: int = 128
    epochs: int = 200
    mse_epochs: int = 10
    patience: int = 25
    beta_nll: float = 0.0
    seed: int = 0
    device: str = "cpu"


@dataclass
class TrainResult:
    val_nll: float
    epochs_run: int
    n_params: int
    stage2_loss: str
    history: list = field(default_factory=list)


def train_model(train: WindowSet, val: WindowSet, norm: Normaliser,
                cfg: TrainConfig):
    """Two-stage training, the schedule the spec fixes: mean-squared error on the
    displacement first so the mean is roughly right, then the Gaussian negative
    log-likelihood so the variance means something. Early stopping is on VALIDATION
    NLL, and the validation set is a held-out TRACK of a training subject -- the test
    subject is never touched here."""
    import torch
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)
    dev = torch.device(cfg.device)
    model = build_tcn(channels=cfg.channels, blocks=cfg.blocks,
                      kernel=cfg.kernel, out_dim=train.y.shape[1]).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr,
                            weight_decay=cfg.weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=cfg.epochs)
    xt = torch.from_numpy(norm.apply(train.x)).to(dev)
    yt = torch.from_numpy(train.y).to(dev)
    xv = torch.from_numpy(norm.apply(val.x)).to(dev)
    yv = torch.from_numpy(val.y).to(dev)

    best, best_state, best_epoch, hist = np.inf, None, 0, []
    n = len(train)
    for epoch in range(cfg.epochs):
        model.train()
        perm = torch.randperm(n, device=dev)
        for k in range(0, n, cfg.batch_size):
            idx = perm[k:k + cfg.batch_size]
            mean, log_sigma = model(xt[idx])
            if epoch < cfg.mse_epochs:
                loss = ((mean - yt[idx]) ** 2).sum(dim=-1).mean()
            else:
                loss = gaussian_nll(mean, log_sigma, yt[idx], beta=cfg.beta_nll)
            opt.zero_grad()
            loss.backward()
            opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            mv, lv = model(xv)
            vnll = float(gaussian_nll(mv, lv, yv))
        hist.append(vnll)
        if epoch >= cfg.mse_epochs and vnll < best - 1e-6:
            best, best_epoch = vnll, epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        if epoch - best_epoch > cfg.patience and epoch > cfg.mse_epochs:
            break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, TrainResult(val_nll=best, epochs_run=len(hist),
                              n_params=count_params(model),
                              stage2_loss="beta-NLL" if cfg.beta_nll > 0 else "NLL",
                              history=hist)


def save_checkpoint(path, model, norm: Normaliser, cfg: TrainConfig, meta: dict):
    """Persist one trained model as ONE artifact: weights, the input statistics they
    were trained with, the config that produced them, and who is allowed to be scored
    with them.

    This exists so the chapter can quote ONE model. The assessment battery trains the
    seeds and writes its median-seed model here; the case study LOADS it rather than
    retraining, which removes the only way the two sections could end up describing
    different weights (a re-run on a non-deterministic accelerator is enough to do
    it). `meta` carries the split, so `load_checkpoint` can refuse a route the model
    was trained on."""
    import torch
    torch.save({"state_dict": {k: v.cpu() for k, v in model.state_dict().items()},
                "norm": norm.as_dict(), "cfg": asdict(cfg), "meta": dict(meta)}, path)


def load_checkpoint(path, device: str = "cpu", forbid_tracks: Sequence[str] = ()):
    """Load a `save_checkpoint` artifact. Any track in `forbid_tracks` that the model
    trained or validated on raises -- scoring a model on data it fitted is the defect
    this guard exists to make impossible, not merely unlikely."""
    import torch
    blob = torch.load(path, map_location="cpu", weights_only=True)
    meta, cfg = blob["meta"], blob["cfg"]
    seen = set(meta.get("train_tracks", ())) | set(meta.get("val_tracks", ()))
    leaked = sorted(seen.intersection(forbid_tracks))
    if leaked:
        raise ValueError(f"{path} was fitted on {leaked}; scoring it there would leak")
    model = build_tcn(channels=int(cfg["channels"]), blocks=int(cfg["blocks"]),
                      kernel=int(cfg["kernel"]),
                      out_dim=int(meta.get("out_dim", 2))).to(torch.device(device))
    model.load_state_dict(blob["state_dict"])
    model.eval()
    return model, Normaliser(**blob["norm"]), meta


def predict(model, ws: WindowSet, norm: Normaliser, device: str = "cpu"):
    """Deterministic evaluation: no dropout, fixed window order. Returns the
    predicted displacement in each window's own frame and its 1-sigma."""
    import torch
    model.eval()
    with torch.no_grad():
        x = torch.from_numpy(norm.apply(ws.x)).to(torch.device(device))
        mean, log_sigma = model(x)
    return mean.cpu().numpy(), np.exp(log_sigma.cpu().numpy())


def to_truth_frame(disp_frame: np.ndarray, frame_yaw_rad: np.ndarray) -> np.ndarray:
    """Rotate window-anchored displacements back into the truth frame, for scoring
    against a trajectory. Uses only the per-track constant heading offset baked into
    `frame_yaw_rad` (see the module docstring)."""
    c, s = np.cos(frame_yaw_rad), np.sin(frame_yaw_rad)
    return np.stack([c * disp_frame[:, 0] - s * disp_frame[:, 1],
                     s * disp_frame[:, 0] + c * disp_frame[:, 1]], axis=1)


def learned_predictor(model, norm: Normaliser, *, fs_hz: float = INPUT_FS_HZ,
                      frame_sign=ULISS_FRAME_SIGN, device: str = "cpu"):
    """Wrap a trained model as a `sim.metrics` window predictor, so the whole
    assessment battery applies to it unchanged: `f(MotionWindow) -> (displacement,
    covariance)`. This is the interface the classical models already satisfy, which
    is what makes the comparison in `sec:mm-assessment` apples-to-apples."""
    import torch

    def f(w):
        if w.accel_ms2 is None or w.gyro_rads is None:
            raise ValueError("the learned model needs the inertial window")
        sign = np.asarray(frame_sign, float)
        acc = np.asarray(w.accel_ms2, float) * sign
        gyr = np.asarray(w.gyro_rads, float) * sign
        R = track_attitude(acc, gyr, fs_hz)
        yaw0 = _yaw_of(R)[0]
        Rz = _rz(-yaw0)
        acc_w = np.einsum("nij,nj->ni", R, acc)
        gyr_w = np.einsum("nij,nj->ni", R, gyr)
        x = np.concatenate([(Rz @ acc_w.T).T, (Rz @ gyr_w.T).T], axis=1).T
        x = norm.apply(x[None, :, :].astype(np.float32))
        model.eval()
        with torch.no_grad():
            mean, log_sigma = model(torch.from_numpy(x).to(torch.device(device)))
        d = mean.cpu().numpy()[0]
        sig = np.exp(log_sigma.cpu().numpy()[0])
        # the window's own frame is anchored at its start yaw; the caller scores in
        # the truth frame, so rotate by the causal heading it already holds
        v = np.asarray(w.v0_ms, float)
        psi = np.arctan2(v[1], v[0]) if np.linalg.norm(v[:2]) > 1e-6 else 0.0
        c, s = np.cos(psi), np.sin(psi)
        d_truth = np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]])
        return d_truth[:w.dim], np.diag((sig ** 2)[:w.dim])
    return f
