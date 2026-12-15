# Motion prediction: forecasting over a horizon

Runnable code for printed Chapter 9, `ch:motion-prediction`. Install with
`pip install -e book/code`, which puts `prediction` beside `sim` and `timing`.
Run the tests with
`PYTHONPATH=book/code python3 -m pytest book/code/tests/test_prediction.py`.

Three different objects share the word "predict" in this book and this package
implements only the third (ruling MP-R3): the filter's propagation step is the
attitude-filter chapter's, the learned model's observed-window increment is
Chapter 8's, and trajectory forecasting over a data-free horizon is this one.
Nothing here re-implements a motion model. `sim.motion` owns the Chapter 7
catalogue behind a single `predict` / `jacobian` / `Q` interface and this
package asks those objects a question Chapter 7 never asked.

Every choice below is governed by
`agent-system/briefs/2026-09-17-motion-prediction-protocol.md`, which is read at
run time rather than copied into the code. Its machine-readable sibling
`…-motion-prediction-split.json` is the split; the day it changes, every script
here follows it without an edit.

## The one object

`core.Forecast` is a horizon ladder, a displacement mean at each rung, and a
covariance at each rung. Every predictor produces it and every consumer eats it.
A predictor that reports a trajectory and no covariance cannot be represented,
which is the chapter's argument made structural.

The ratified ladder is **0.5, 1.0, 2.0, 5.0 s**. Only **1.0 s** ever reaches the
filter, because the Chapter 8 measurement path consumes one-second increments;
the rest is forecast-quality evidence and the covariance-growth demonstration.

Displacements are measured FROM THE ANCHOR, so a `Forecast` is frame-local.
`rotated` carries it between the window-anchored frame and the navigation frame
and rotates the covariance with the mean, which is the step that gets skipped.

**Three covariances, and they are not the same number.** `disp_cov_m2` is the
displacement covariance, which is what a relative measurement wants because the
anchor position cancels out of a difference. `pos_cov_m2` is the absolute
position covariance and contains the anchor's own uncertainty. `disp_anchor_cross_m2`
is the cross-covariance between the two, and it is where the whole hazard of
`sec:mp-prior` lives. They satisfy
`Var(pos) = Var(anchor) + Var(disp) + 2 Cov(anchor, disp)`, which is a test.

`state_source` records the INFORMATION DIET at the anchor and is not decoration.
A constant-velocity roll-out handed the truth's velocity is a different predictor
from one handed a filter's estimate, by more than most model choices are worth.
A `Forecast` without its diet is not a result, and the scorer refuses a pass
whose diet changes halfway through.

## The classical rungs

`CLASSICAL_RUNGS` seats a filter's anchor state in `stationary`, `cv`, `ca`,
`singer` and `ct` and rolls each forward. For the linear-Gaussian family the
algebra is exact at any step size; the coordinated-turn rung is exact to first
order in its accumulated Jacobian. `cv_growth_law` is the closed form the tests
pin: per-axis displacement variance `vel_var * h^2 + q_accel * h^3 / 3`.

Two stated modelling choices, both published with any number that uses them.
The coordinated-turn rung estimates its turn rate from the anchor's own
centripetal component and degenerates to constant velocity below a speed floor,
which is said out loud rather than allowed to produce a constant-velocity answer
under another name. And it carries a non-zero along-track acceleration density,
because the zero default claims the platform's speed is exactly constant: rolled
forward on a real ULISS walk that produced a rung about twenty-five times
over-confident at every rung of the ladder while its displacement error tracked
constant velocity's almost exactly. Both rungs are then tuned from the data with
`sim.motion.tune_cv_q_accel` before any printed number.

## The scorer

`scoring.score_horizons` is THE evaluator. A second implementation of the horizon
error is a defect even if it is correct today; this book has twice had two DRY
copies of a scoring pass drift apart and surface as two tables disagreeing about
one recording.

It reports FDE and ADE at every rung with P50, mean, P90, P99, max and n, and
beside them the calibration family: `nsq`, negative log-likelihood, per-axis and
radial coverage, the reliability curve, and the log-log growth exponents of
predicted sigma and measured error. Accuracy and covariance fail independently
and only one of those columns can see an over-confident predictor.

The "A" in average displacement error is an average WITHIN one forecast while the
book's non-naive-metric rule applies ACROSS forecasts, so every printed ADE is a
percentile of a per-forecast average and `ade_basis` says which rungs the inner
average ran over.

A windowed predictor needs `anchors_s`, not `stride_s`. `make_windows` snaps
window starts to actual inertial samples, so on a nominal 50 Hz stream that is
really 50.3 Hz a uniform `arange` walks off the grid after the first anchor.
Pass `windows.t_start_s + window_s`.

Consecutive forecasts at a one-second stride share up to four seconds of future.
Curves and percentiles use the dense population; anything inferential uses
`nonoverlap_mask`. Both counts are published. `min_over_k` is deliberately
absent: it improves with sample count alone and never scores a covariance.

## The forecast head

`head` puts a small multilayer perceptron on the FROZEN Chapter 8 checkpoint's
pooled window embedding. Four numbers per rung, a mean and a log-sigma on each
axis, so a diagonal Gaussian in the window-anchored frame, which is the
along-track/cross-track split; `rotated` makes it a full matrix in NED. No
mixture: MP-R4 item 4 permits one small head, and a mixture is a different output
contract, loss, metric family and filter interface.

The backbone is never written. Chapter 8 quotes one model everywhere, so a second
set of weights wearing its name is the drift that rule forbids, and
`train_head` refuses `freeze_backbone=False` rather than implementing it.

`window_embedding` repeats two lines of the backbone's own `forward`, which is a
DRY hazard, so a test asserts that feeding its output through `backbone.head`
reproduces `backbone(x)` exactly. If the backbone changes shape, that fails here
rather than moving a number downstream.

**The anchor yaw looks ahead, and the margin is positive.** `track_course` uses a
centred boxcar and a centred gradient, so the course at a window start does
depend on truth after it. That is settled twice: `assert_frame_is_causal_for_forecast`
computes the reach analytically and `measure_course_reach_s` measures it by
perturbing the reference. On the real ULISS tracks the measurement is 0.4977 s
against an analytic 0.5995 s, one sample apart, reproducing the protocol's
independent figure. Either way the lookahead lands inside the OBSERVED window and
never touches the horizon, because the yaw is anchored at the window START while
the horizon begins at the window END. The margin is published per track. It
expires in three ways: shorten the window, lengthen the smoothing, or move the
anchor yaw to the window end, which is the natural thing to do for a forecast and
is the trap.

Train with:

```bash
python3 book/code/prediction/09p_train_head.py              # full, 5 seeds
NVMT_FAST=1 python3 book/code/prediction/09p_train_head.py  # smoke, 1 seed
```

Five seeds, median selected by VALIDATION negative log-likelihood, never by test;
the full spread is published and the best seed is never quoted. The script writes
the head checkpoint and a JSON run record beside the backbone. It writes no book
cache: the printed numbers come from the scoring emitters, and one artifact has
one writer.

## Wiring a forecast into the filter

`integration` implements the default wiring (MP-R4 item 5, Tracer's Option A):
the forecast as a coasting prior through a satellite dropout. During a dropout
the Chapter 8 integrated tracker coasts on its process model; a forecast gives it
something to coast on.

`tracker_ext.PriorInjectingEKF` is that filter plus exactly one optional
parameter, `prior_hook`, consulted once per epoch and free to return nothing. With
no hook installed it is bit-identical to `sim.tracker.LooselyCoupledEKF`, and a
test pins that rather than asserting it, on the plain arm AND on the cloning arm.

It is a SUBCLASS rather than an edit to `sim/tracker.py`, and the reason is
measured. That file is a pinned artifact of Chapter 13's frozen evaluation
manifest and its hash is folded into the key of every one of the 1582 cached
Chapter 12 and 13 scores. With the file at its pinned content
`python3 book/code/ch13/13_loop_cycle.py --check` reports 34 matching copies; with
a one-parameter additive edit it raises `revised evaluation manifest changed`, the
book build stops, and re-pinning means recomputing every cached score. Paying that
for one chapter's hook is the wrong trade. The copied loop is the price, and it is
guarded by the bit-identity tests rather than trusted. If the manifest is ever
re-pinned deliberately, this file collapses back into a parameter on the parent. A prior enters through the same update
path as a fix, with the same gate available and the same clone bookkeeping
honoured, and is logged separately, because calling a forecast a fix in the log is
how an arm's information diet goes missing.

`forecast_priors` REFUSES to pick a covariance for you. `covariance_mode` has no
default: `"displacement"` omits the anchor's own position uncertainty and is the
naive wiring people actually build, `"absolute"` carries it forward and is
correctly sized. Neither removes the correlation between a forecast and the
posterior that conditioned it. The remedy is Sable's protocol item 4 and Kalman's
estimator call, and it is not guessed here; what ships is the plumbing plus the
instrumentation that lets the decision be made on numbers.

## What is not here

No mixture head, no graph predictor, no multi-object tracker, no
predicted-maneuver bank, and no gate-centre arm. Each is named in the chapter and
not built, for a reason recorded in the brief or the rulings rather than left to
be rediscovered.
