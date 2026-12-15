"""Motion prediction: forecasting a trajectory over a horizon (`ch:motion-prediction`).

Three different objects share the word "predict" in this book, and this package
implements only the third (Maestro ruling MP-R3):

  1. the filter's PROPAGATION step, which advances a state to the next epoch
     under an assumed dynamics (`sec:af-structure`, `eq:ot-process`);
  2. the learned motion model's RETRODICTIVE increment, which regresses a
     displacement that has already happened over a window of data that observed
     it (`sec:mm-learned`);
  3. FORECASTING, which extrapolates a trajectory over a horizon into a future
     that has not been observed at all.

Everything here produces or consumes one object, `Forecast`: a horizon ladder, a
displacement mean at each rung, and a covariance at each rung. The chapter's
claim is that a forecast is worth paying for only when its own uncertainty is
honest enough for a filter to decide how much of it to believe, so a predictor
that reports a trajectory and no covariance cannot even be represented here.

    core         the forecast contract, the classical roll-out rungs, the
                 covariance growth law, the ratified horizon ladder
    scoring      THE horizon-indexed evaluator; every printed number comes
                 through it
    head         a small forecast head over the existing Chapter 8 checkpoint
    integration  the Option A wiring: the forecast as a coasting prior through a
                 GNSS dropout, and the feedback hazard it does not resolve
    tracker_ext  the filter extension point, a guarded subclass rather than an
                 edit to `sim/tracker.py`, which is a pinned artifact

`prediction.head` imports PyTorch lazily, so `import prediction` works in an
environment that has none.
"""
from .core import (CLASSICAL_RUNGS, CT_SPEED_EPS, HORIZON_LADDER_S,
                   NONOVERLAP_STRIDE_S, WIRING_HORIZON_S,
                   AlongTrackCoordinatedTurn, Forecast, Rung, anchor_from_arrays,
                   classical_forecaster, cv_growth_law, hold_forecaster,
                   roll_out_forecast)
from .integration import (COVARIANCE_MODES, CoastingPriorHook, dropout_fixes,
                          forecast_priors)
from .scoring import (HorizonScores, cache_key, horizon_table_text, horizon_tag,
                      score_horizons)
from .tracker_ext import (FilterView, PriorInjectingEKF, PriorTrackResult,
                          StatePrior)

__all__ = [
    "CLASSICAL_RUNGS", "COVARIANCE_MODES", "CT_SPEED_EPS",
    "HORIZON_LADDER_S", "AlongTrackCoordinatedTurn",
    "NONOVERLAP_STRIDE_S", "WIRING_HORIZON_S", "CoastingPriorHook", "Forecast",
    "HorizonScores", "Rung", "anchor_from_arrays", "cache_key",
    "classical_forecaster", "cv_growth_law", "dropout_fixes", "forecast_priors",
    "hold_forecaster", "horizon_table_text", "horizon_tag", "roll_out_forecast",
    "score_horizons", "FilterView", "PriorInjectingEKF",
    "PriorTrackResult", "StatePrior",
]
