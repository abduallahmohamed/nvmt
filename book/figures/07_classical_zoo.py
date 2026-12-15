"""Figure: four motion models propagated through the same turn
(fig:mm-classical-zoo), sec:mm-classical.

VISUALIZE-ONLY. Every track, every envelope and every number is read from the
committed cache `book/figures/data/07_classical_zoo.npz`. Same real comma2k19
segment as fig:mm-control, named by id rather than row index, and the same local
NED frame (`frame`), so the two figures cannot show different driving.

WHAT IS DRAWN. Small multiples, one model per panel on IDENTICAL axes, because
the comparison is between four shapes and a single overlay of four tracks plus
four growing envelopes is unreadable. Each panel carries the pseudo-truth
reference in gray, the model's open-loop track in its own colour, and its
1-sigma position envelope drawn as oriented ellipses at one-second steps from
the full 2x2 covariance block (never a radius from a scalar).

CONTAINMENT IS ANNOTATED WITH THE MAHALANOBIS DISTANCE, not the ratio (the hold
on this figure is released: CodyG emitted `{rung}__final_mahalanobis_d`).
`err_over_sigma` is only a LOWER bound -- it equals d when the error runs along
the major axis and understates it badly otherwise -- so every panel now prints
d, and the panels also print BOTH semi-axes, because the envelope's SHAPE is
what makes the two diverge.

THE KINEMATIC BICYCLE IS THE RUNG THAT PROVES THE POINT, and it is why the
number has to be on the page. It is by far the most ACCURATE rung and its
envelope looks small and only just missed; but that envelope is a long thin
ellipse and the error runs across its SHORT axis, so d is more than twice the
err/sigma_major ratio an eyeball would read. Accuracy and calibration are
different axes and this rung separates them. (No metre or d value is written
here: they moved under the RW2-R7 re-emit and a literal in this plan went stale
with them. The drawing reads every one by key; the sidecar records them.)

EACH RUNG IS JUDGED BY THE BOOK'S OWN GATE, not by an ad-hoc "inside 1 sigma"
(Kalman, via CodyG's round-2 emission of `final_mahalanobis_d2`). The panels read
d^2 against the same 2-dof contours the Ch.6 tracker applies to a measurement,
computed in closed form here rather than tabulated: 5.99 at 95 per cent, 9.21 at
99 per cent. The verdict is two in and two out -- constant velocity and
coordinated turn inside the 95 per cent ellipse, Gauss-Markov and the kinematic
bicycle outside the 99 per cent one. The footer's verdict WORDS are derived
from each rung's d^2 against the same gate (gate_words), and the contrast itself
is asserted on the FULL arm (claim asserts below the gate constants). That also retires the
1-sigma framing, and with it the need to caveat that a 2-D 1-sigma ellipse holds
only 39.3 per cent; the guard now lives in the caption and prose, where the
1-sigma envelopes drawn on the panels are discussed.

THE START IS DISCLOSED, NOT REMOVED. All four tracks begin from the estimator's
own state, which sits `start_offset_m` from the reference at t=0 (headings agree
to 0.2 deg, speed to 0.6 per cent). That offset is the floor beneath every final
error: negligible against the generic rungs' tens of metres, about a fifth of
the bicycle rung's. Anchoring the tracks on the reference instead would hand all
four models the quantity they are scored against, so the figure prints the
offset and leaves it in.

ONE HORIZON IS ONE DRAW, which this chapter insists on everywhere else, so each
panel also carries the cache's 20-start sweep split into straight and turning
horizons. The single horizon shows the shapes; the sweep says whether the
ordering survives.

Run:  python3 book/figures/07_classical_zoo.py              (FULL arm -> out/)
      FIG_ARM=fast python3 book/figures/07_classical_zoo.py  (FAST caches -> scratch dir)
"""
import json
import os
import tempfile
from pathlib import Path as _P

import hashlib
import numpy as np
from matplotlib.patches import Ellipse, FancyArrowPatch
from matplotlib.path import Path

from plotstyle import (fig, save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, WBOX,
                       tint)
from provenance import write_prov
import plotstyle

ARM = os.environ.get("FIG_ARM", "full")
assert ARM in ("full", "fast"), ARM
_SUF = "_fast" if ARM == "fast" else ""
if ARM == "fast":        # smoke render: never overwrite the book PDF or its sidecar
    plotstyle.OUT = _P(os.environ.get("FIG_FAST_OUT", tempfile.mkdtemp()))
NPZ = DATA / f"07_classical_zoo{_SUF}.npz"
z = np.load(NPZ, allow_pickle=True)

# The SAME 2-dof gate the tracker of Ch.6 applies to a measurement, so the zoo
# is judged by the book's own rule rather than by an ad-hoc "inside 1 sigma".
# Closed form for chi-square with 2 degrees of freedom: F(x) = 1 - exp(-x/2),
# so the contour at probability p is -2 ln(1 - p). No table, no hardcode.
GATE95, GATE99 = (float(-2.0 * np.log(1.0 - q)) for q in (0.95, 0.99))

# VERDICT asserts: the footer prints "the bicycle ... beyond 99 %; the turn model
# ... inside" as words, so a re-emit that moves either rung across a gate must
# break the render rather than leave the words lying about the drawn distances.
# The footer's verdict WORDS are now derived from the same gate as the panels
# (gate_words below), so they cannot lie on any cache; these asserts guard the
# figure's CLAIM (the accuracy-vs-calibration contrast) on the FULL arm, and the
# fast smoke cache, which does not carry it, only warns.
def claim(ok, msg):
    if ARM == "full":
        assert ok, msg
    elif not ok:
        print(f"WARNING ({ARM} arm, smoke only): {msg}")


claim(float(z["kinematic_bicycle__final_mahalanobis_d2"]) > GATE99,
      "the bicycle is no longer beyond the 99 % ellipse (the contrast the footer draws)")
claim(float(z["coordinated_turn__final_mahalanobis_d2"]) <= GATE95,
      "the turn model is no longer inside the 95 % ellipse")
claim(float(z["kinematic_bicycle__final_err_m"])
      < min(float(z[f"{k}__final_err_m"]) for k in
            ("constant_velocity", "Gauss_Markov_acceleration", "coordinated_turn")),
      "the bicycle is no longer the most accurate rung")


def gate_words(key):
    """Verdict phrase for a rung, from its d^2 against the SAME 2-dof gate."""
    d2 = float(z[f"{key}__final_mahalanobis_d2"])
    if d2 <= GATE95:
        return r"inside 95\,\%"     # short form (Vista3): says WHICH ellipse, stays narrow
    if d2 <= GATE99:
        return r"beyond 95\,\%"
    return r"beyond 99\,\%"
_CAN = np.load(DATA / f"07_can_control{_SUF}.npz", allow_pickle=True)   # sidecar only

NAMES = [str(s) for s in z["model_names"]]
KEYS = [n.replace(" ", "_").replace("-", "_") for n in NAMES]
COLS = [WARM_PALETTE[0], WARM_PALETTE[3], WARM_PALETTE[1], WARM_PALETTE[2]]
# slate = constant velocity, amber = Gauss-Markov, coral = coordinated turn,
# teal = kinematic bicycle (the one that reads a control input)

t = np.asarray(z["fig_t_s"], float)
t = t - t[0]
ref = np.asarray(z["fig_ref_xy_m"], float)          # NED: column 0 = North, 1 = East
DT = float(np.median(np.diff(t)))
STEP = int(round(1.0 / DT))                          # one ellipse per second


def E(x):
    return x[:, 1]                                   # East -> plot x


def N(x):
    return x[:, 0]                                   # North -> plot y


f, axes = fig(2, 2, figsize=(6.0, 4.75), sharex=True, sharey=True,
              gridspec_kw={"wspace": 0.07, "hspace": 0.60, "left": 0.095,
                           "right": 0.985, "top": 0.82, "bottom": 0.25})
axes = axes.ravel()

for k, (ax, name, key, col) in enumerate(zip(axes, NAMES, KEYS, COLS)):
    xy = np.asarray(z[f"{key}__xy_m"], float)
    cov = np.asarray(z[f"{key}__cov_xy_m2"], float)

    # the reference the model is judged against: gray, recessive, in every panel
    ax.plot(E(ref), N(ref), "-", color=NEUTRAL_GRAY, lw=1.6, alpha=0.45,
            solid_capstyle="round", zorder=2)

    # the 1-sigma envelope, one oriented ellipse per second, growing
    for i in range(STEP, len(t), STEP):
        c = cov[i]                                   # [[NN, NE], [EN, EE]]
        vals, vecs = np.linalg.eigh(c)
        order = vals.argsort()[::-1]
        vals, vecs = vals[order], vecs[:, order]
        # eigenvector components are (North, East); the plot axes are (East, North)
        ang = np.degrees(np.arctan2(vecs[0, 0], vecs[1, 0]))
        ax.add_patch(Ellipse((xy[i, 1], xy[i, 0]),
                             2 * np.sqrt(vals[0]), 2 * np.sqrt(vals[1]),
                             angle=ang, facecolor=tint(col, 0.86),
                             edgecolor=tint(col, 0.55), lw=0.4, alpha=0.75,
                             zorder=1))

    ax.plot(E(xy), N(xy), "-", color=col, lw=2.1, zorder=5, solid_capstyle="round")
    ax.plot(E(xy)[0], N(xy)[0], "o", color=NEUTRAL_GRAY, ms=4.0, zorder=6)
    ax.plot(E(xy)[-1], N(xy)[-1], "o", color=col, ms=5.0, zorder=6)

    ferr = float(z[f"{key}__final_err_m"])
    fsig = float(z[f"{key}__final_sigma_major_m"])
    fmin = float(np.asarray(z[f"{key}__sigma_minor_m"], float)[-1])
    dmah = float(z[f"{key}__final_mahalanobis_d"])
    dsq = float(z[f"{key}__final_mahalanobis_d2"])
    ecc = float(z[f"{key}__final_cov_eccentricity"])
    ratio = float(z[f"{key}__err_over_sigma"])
    sstr = float(z[f"{key}__sweep_straight_p50_m"])
    sturn = float(z[f"{key}__sweep_turning_p50_m"])
    covered = dsq <= GATE95

    f.text(.075 + .48*(k%2), .990 - .425*(k//2), f"({'abcd'[k]})  " + name,
            fontsize=7.8, color=col, ha="left", va="top", fontweight="bold")
    # both semi-axes, because the SHAPE of the envelope is what makes the
    # Mahalanobis distance diverge from the eyeball reading on the bicycle rung
    f.text(.075 + .48*(k%2), .960 - .425*(k//2),
            rf"{t[-1]:.0f}\,s: {ferr:.0f}\,m off; envelope "
            rf"{fsig:.1f}$\times${fmin:.1f}\,m",
            fontsize=7.3, color=NEUTRAL_GRAY,
            ha="left", va="top")
    # judged against the tracker's OWN gate, not against an ad-hoc 1-sigma
    if dsq <= GATE95:
        verdict, vcol = r"inside the 95\,\% ellipse", NEUTRAL_GRAY
    elif dsq <= GATE99:
        # INK, not a palette hue: amber and coral are the Gauss-Markov and turn
        # SERIES colours, so a coloured verdict put one model's hue on another's
        # panel (Vista3). Weight carries the alarm instead.
        verdict, vcol = r"\textbf{outside the 95\,\% ellipse}", INK
    else:
        verdict, vcol = r"\textbf{outside the 99\,\% ellipse}", INK
    f.text(.075 + .48*(k%2), .930 - .425*(k//2),
            rf"$d = {dmah:.2f}$ ($d^2 = {dsq:.1f}$): " + verdict,
            fontsize=7.3, color=vcol,
            ha="left", va="top", linespacing=1.4)
    # 0.035, and it is not the corner-flush defect repaired in case-study: the
    # descenders clear the inward tick stubs by ~2.5pt here. Do not "sweep" this
    # line upward -- 0.075 was tried and put it INTO the reference track's tail,
    # which ends about a line-height above. This is the only place it fits.
    f.text(.075 + .48*(k%2), .900 - .425*(k//2),
            rf"20 horizons: {sstr:.1f}\,m straight, {sturn:.1f}\,m turning",
            fontsize=7.3, color=NEUTRAL_GRAY,
            ha="left", va="top")

    ax.set_aspect("equal")
    ax.grid(False)
    ax.tick_params(labelsize=7.3)

# limits from every track and every envelope, so nothing is cropped
xs = [E(ref)]
ys = [N(ref)]
for key in KEYS:
    xy = np.asarray(z[f"{key}__xy_m"], float)
    pad = np.asarray(z[f"{key}__sigma_major_m"], float)
    xs += [xy[:, 1] - pad, xy[:, 1] + pad]
    ys += [xy[:, 0] - pad, xy[:, 0] + pad]
x0, x1 = min(a.min() for a in xs), max(a.max() for a in xs)
y0, y1 = min(a.min() for a in ys), max(a.max() for a in ys)
mx, my = 0.04 * (x1 - x0), 0.04 * (y1 - y0)
axes[0].set_xlim(x0 - mx, x1 + mx)
axes[0].set_ylim(y0 - my, y1 + my)

for ax in axes[2:]:
    ax.set_xlabel("East (m)", fontsize=8.4, labelpad=6)
for ax in (axes[0], axes[2]):
    ax.set_ylabel("North (m)", fontsize=8.4)

# Name the reference above the track, then route through the clear left/bottom
# lane to its gray endpoint. A simple arc crosses the adjacent teal end marker.
axes[3].text(x0 + 0.05 * (x1 - x0), y0 + 0.59 * (y1 - y0),
             "the measured path", fontsize=7.3, color=NEUTRAL_GRAY,
             ha="left", va="center")
reference_leader = Path(
    [(x0 + 0.38 * (x1 - x0), y0 + 0.52 * (y1 - y0)),
     (x0 + 0.18 * (x1 - x0), y0 + 0.08 * (y1 - y0)),
     (E(ref)[-1] - 12, N(ref)[-1] - 16),
     (E(ref)[-1], N(ref)[-1])],
    [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4])
axes[3].add_patch(FancyArrowPatch(path=reference_leader, arrowstyle="->",
                                 mutation_scale=8, lw=0.7,
                                 color=NEUTRAL_GRAY, zorder=7))

# The four tracks start from the ESTIMATOR's state, not the reference's, so a
# small offset exists at t=0 and is DISCLOSED rather than removed -- anchoring
# on the reference would hand every model the quantity it is scored against.
# Guarded, so a re-emission that anchors on the pose simply drops the line.
OFFSET = float(z["start_offset_m"]) if "start_offset_m" in z.files else 0.0
# the cross-panel reading the distances now make possible, in the footer
# because it belongs to no single panel; every figure comes from the cache
_bik = dict(zip(KEYS, NAMES))
_d = {k: float(z[f"{k}__final_mahalanobis_d"]) for k in KEYS}
_e = {k: float(z[f"{k}__final_err_m"]) for k in KEYS}
# Compact shared footer: the definition, gate, contrast and start disclosure
# retain their original type size. Four equal-aspect panels occupy two tight
# rows; annotation bands stay above each panel, never over tracks/envelopes.
f.text(0.5, 0.090,
       r"$d$: final-error Mahalanobis distance in each model's own envelope; "
       r"the tracker's 2-dof gate is" "\n"
       rf"$d^2 = {GATE95:.2f}$ at 95\,\% and ${GATE99:.2f}$ at 99\,\%.",
       fontsize=7.3, color=NEUTRAL_GRAY, ha="center", va="top",
       linespacing=1.2)
f.text(0.5, 0.035,
       "accuracy and calibration differ: the bicycle is "
       + f"{_e['kinematic_bicycle']:.0f}" + r"\,m off yet "
       + gate_words("kinematic_bicycle") + "; the turn model "
       + f"{_e['coordinated_turn']:.0f}" + r"\,m off and "
       + gate_words("coordinated_turn") + ".",
       fontsize=7.3, color=INK, ha="center", va="top")
if OFFSET > 0.05:
    f.text(0.5, 0.005,
           rf"all four start where the estimator thought the car was, "
           rf"{OFFSET:.2f}\,m from the reference.",
           fontsize=7.3, color=NEUTRAL_GRAY, ha="center", va="top")

for k,ax in enumerate(axes):
    ax.set_position([.095+.48*(k%2), .605-.425*(k//2), .405, .26])

save(f, "07_classical_zoo")
if ARM != "full":
    raise SystemExit(0)       # fast smoke render: no sidecar


# accessors so the note above reads the CACHE, not a memory of it
def _k(model, field):
    tag = model.replace(" ", "_").replace("-", "_")
    return float(z[f"{tag}__{field}"])

def _dist(model):
    return _k(model, "final_mahalanobis_d")

def _smaj(model):
    return _k(model, "final_sigma_major_m")

def _smin(model):
    return _smaj(model) / max(_k(model, "final_cov_eccentricity"), 1e-12)

def _ratio(model):
    return _k(model, "final_err_m") / max(_smaj(model), 1e-12)

_start_off = float(z["start_offset_m"]) if "start_offset_m" in z.files else 1.3

write_prov(
    "07_classical_zoo",
    script="book/figures/07_classical_zoo.py",
    data_source={
        "cache_sha256": hashlib.sha256((DATA / "07_classical_zoo.npz").read_bytes()).hexdigest(),
        "kind": "real",
        "dataset": "comma2k19 segment b0c9d2329ad1606b|2018-07-29--11-17-20/4 "
                   "(the same segment as fig:mm-control, named by id)",
        "version": "book/code/07_control_inputs.py / zoo emitter -> "
                   "07_classical_zoo.npz",
        "license": "MIT (comma2k19)",
        "cached_array": "book/figures/data/07_classical_zoo.npz",
        "cache_key": "fig_t_s, fig_ref_xy_m, <model>__xy_m, <model>__cov_xy_m2, "
                     "<model>__sigma_major_m, <model>__final_err_m, "
                     "<model>__final_sigma_major_m, <model>__sigma_minor_m, "
                     "<model>__final_mahalanobis_d, <model>__err_over_sigma, "
                     "<model>__sweep_{straight,turning}_p50_m",
        # EVERY NUMBER IN THIS NOTE IS READ FROM THE CACHE. It used to be a literal
        # and it drifted: it said the coordinated turn sits "at 0.95" while the cache
        # key read 0.9562, and the four distances beside it were pre-fix values. A
        # sidecar that disagrees with its own cache is worse than one that says less,
        # because a reader has no way to tell which half is current (S5/S6, 2026-08-22).

        "note": (f"One {float(z['horizon_s']):.0f} s open-loop horizon starting at the "
                 "segment's longest "
                 "sustained turn (the placement is computed, not chosen). All four "
                 "models start from ONE state supplied by the Ch6 tracker, never "
                 "from the reference; only the bicycle reads a signal over the "
                 "horizon, which is what a control-input model is. Envelopes are "
                 "oriented 1-sigma ellipses from the full 2x2 position covariance "
                 "block. The reference is the dataset's vision-aided PSEUDO-truth "
                 "and the tracker supplying the initial state itself sits about "
                 f"{_start_off:.1f} m from it. CONTAINMENT IS ANNOTATED WITH THE "
                 "MAHALANOBIS DISTANCE (final_mahalanobis_d), never with "
                 "err_over_sigma, which is only a lower bound: the two agree for "
                 f"CV ({_ratio('constant velocity'):.2f}) and Gauss-Markov "
                 f"({_ratio('Gauss-Markov acceleration'):.2f}), whose errors run "
                 "along the major axis, but the kinematic bicycle reads "
                 f"{_ratio('kinematic bicycle'):.2f} as a ratio and "
                 f"{_dist('kinematic bicycle'):.2f} as a distance because its "
                 f"envelope is {_smaj('kinematic bicycle'):.1f} by "
                 f"{_smin('kinematic bicycle'):.1f} m and the error "
                 "crosses the SHORT axis -- the rung where an eyeball reading of "
                 "'just outside' is wrong by more than a factor of "
                 f"{_dist('kinematic bicycle') / max(_ratio('kinematic bicycle'), 1e-9):.1f}"
                 ". Both semi-axes are printed. The panels and footer judge "
                 "the squared Mahalanobis distance against the same 2-dof "
                 "95/99 percent gate as the tracker; the plotted envelopes "
                 "remain one-sigma contours. Per-model distances and gate "
                 "thresholds are recorded in params below. " + str(z["span"])),
    },
    seed=None,
    params={
        "segment_id": str(z["segment_id"]),
        "frame": str(z["frame"]),
        "horizon_start_s": float(z["horizon_start_s"]),
        "horizon_s": float(z["horizon_s"]),
        "horizon_turn_deg": float(z["horizon_turn_deg"]),
        "gate_d2_95_99": [GATE95, GATE99],
        "gate_note": "chi-square 2-dof contours, -2 ln(1-p); the same gate Ch.6's "
                     "tracker applies to a measurement",
        "ellipse_step_s": 1.0,
        "ellipse_nsigma": 1.0,
        "tracker_p50_vs_reference_m": float(z["tracker_p50_vs_reference_m"]),
        "start_offset_m": OFFSET,
        "start_speed_ms": float(z["start_speed_ms"]) if "start_speed_ms" in z.files else None,
        "start_heading_deg": float(z["start_heading_deg"]) if "start_heading_deg" in z.files else None,
        "start_turn_rate_deg_s": (float(z["start_turn_rate_deg_s"])
                                  if "start_turn_rate_deg_s" in z.files else None),
        "steering_ratio_source": ("steering_ratio_fitted %.1f from 07_can_control, "
                                  "never the %.1f dilution-trap value (both read "
                                  "from that cache)" % (float(_CAN["steering_ratio_fitted"]),
                                                        float(_CAN["steering_ratio_diluted"]))),
        "coordinated_turn_branch": "on most of this segment the turn rate is near "
                                   "zero, so the coordinated-turn rung sits in its "
                                   "series-expansion branch with a q_omega-dominated "
                                   "envelope; the DRAWN horizon is deliberately one "
                                   "of the few with a large turn rate, and the "
                                   "straight rows of the placement sweep are where "
                                   "that branch shows",
        "per_model": {n: {"final_err_m": float(z[f"{k}__final_err_m"]),
                          "final_sigma_major_m": float(z[f"{k}__final_sigma_major_m"]),
                          "err_over_sigma_lower_bound": float(z[f"{k}__err_over_sigma"]),
                          "final_mahalanobis_d": float(z[f"{k}__final_mahalanobis_d"]),
                          "final_mahalanobis_d2": float(z[f"{k}__final_mahalanobis_d2"]),
                          "final_cov_eccentricity": float(z[f"{k}__final_cov_eccentricity"]),
                          "sweep_straight_p50_m": float(z[f"{k}__sweep_straight_p50_m"]),
                          "sweep_turning_p50_m": float(z[f"{k}__sweep_turning_p50_m"])}
                      for n, k in zip(NAMES, KEYS)},
        "sweep_wins": json.loads(str(z["sweep_wins_json"])),
        "sweep_n_straight_turning": [int(z["sweep_n_straight"]), int(z["sweep_n_turning"])],
    },
)
