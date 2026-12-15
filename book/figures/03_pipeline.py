"""Figure: the configurable capstone pipeline (calibration + attitude filter;
conditioning sits upstream) (fig:af-pipeline),
sec:af-library capstone architecture.

Concept SCHEMATIC (no data) -- TikZ architecture block diagram via the shared
bookblock/bookline styles (tikzstyle.tex), palette-matched.

Raw sensors enter a switchable CALIBRATION stack (gyro bias + accel scale/bias
+ hard-iron sphere fit, each switchable), then a method-selectable 3DOF FILTER
(four of the sec:af-methods filters), producing a robust attitude. The
configuration knobs the earlier sections taught -- per-stage calibration
on/off, 6DOF vs 9DOF, filter choice, disturbance-gating aggressiveness -- are
annotated above the blocks they parameterize.

RW2-R16 (Kalman, 2026-09-22, two rounds): the pipeline runs three BATCH
calibration fits (gyro bias from stillness windows, per-axis accel scale+bias
so ||f||=g, a magnetometer hard-iron sphere fit). It does NOT estimate
misalignment (the accel scale matrix is diagonal) or soft-iron (not modelled
at all), and neither "static" nor "online" honestly describes a batch fit, so
calibration labels name the STAGE and its METHOD, never a timing adjective or
a chapter number. The field-norm disturbance gate is NOT a calibration stage:
it is a per-sample magnetometer-update rejection INSIDE the filter, on the
MEKF branch only (`sim/pipeline.py` lines 146-147), so it is drawn in the
FILTER block. The filter list is Mahony's complementary filter, Madgwick,
MEKF (the Kalman option) and VQF (tuning-free); "complementary" and "Mahony"
are the SAME filter, never two entries. See `sim/pipeline.py`
AttitudePipeline.run and PipelineConfig.filter.

Run:  python3 figures/03_pipeline.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "03_pipeline"

BODY = r"""
\begin{tikzpicture}
  % ---- inputs (stacked, left) ----
  \node[warminput, text width=24mm] (imu)
    {\textbf{IMU}\\ accelerometer $+$ gyroscope};
  \node[warminput, text width=24mm, below=6mm of imu] (mag) {\textbf{Magnetometer}};

  % ---- calibration stack (slate) ----
  \node[warmblock, draw=figslate, fill=figslate!12, text width=29mm,
        minimum height=23mm, right=8mm of imu.east, anchor=west, yshift=-8mm] (cal)
    {\textbf{Calibration}\\[2pt]{\footnotesize\itshape switchable stack}\\[3pt]
     {\scriptsize gyro bias\\[-2pt] (stillness windows)}\\[2pt]
     {\scriptsize accel scale $\cdot$ bias\\[-2pt] ($\lVert\bm{f}\rVert = g$)}\\[2pt]
     {\scriptsize magnetometer hard-iron\\[-2pt] (sphere fit)}};

  % ---- filter (teal) ----
  \node[warmblock, draw=figteal, fill=figteal!12, text width=30mm,
        minimum height=23mm, right=10mm of cal] (filt)
    {\textbf{3DOF filter}\\[2pt]{\footnotesize\itshape method-selectable}\\[3pt]
     {\scriptsize complementary (Mahony)\\[-2pt] $\cdot$ Madgwick}\\[2pt]
     {\scriptsize Kalman (MEKF)\\[-2pt] $\cdot$ tuning-free (VQF)}\\[2pt]
     {\scriptsize field-norm gate\\[-2pt] (Kalman only)}};

  % ---- output ----
  \node[warmio, text width=19mm, right=8mm of filt] (out)
    {robust\\ attitude $\hat q$};

  % ---- flow: inputs feed the calibration stack; teal hero flow onward ----
  \draw[warmflow, figslate] (imu.east) -- (cal.west |- imu.east);
  \draw[warmflow, figslate] (mag.east) -- (cal.west |- mag.east);
  \draw[warmflowhero, figteal] (cal) -- (filt);
  \draw[warmflowhero, figteal] (filt) -- (out);

  % ---- config knobs: integrated amber notes, tied to their stage with leaders
  \node[warmnote, text width=31mm] (kcal) at ($(cal.north)+(0,1.6)$)
    {\textbf{config:} each calibration stage on/off};
  \node[warmnote, text width=37mm] (kfilt) at ($(filt.north)+(0,1.6)$)
    {\textbf{config:} 6DOF vs 9DOF\\ $\cdot$ filter method\\
     $\cdot$ mag-disturbance gate\\ \hspace*{1.4mm}aggressiveness};
  \draw[warmlead] (kcal.south) to[bend right=10] (cal.north);
  \draw[warmlead] (kfilt.south) to[bend right=10] (filt.north);

  % ---- one-line framing under the flow (the takeaway) ----
  \node[align=center, font=\footnotesize, text=figgray, text width=100mm]
    at ($(cal.south)!0.5!(filt.south) + (0,-1.35)$)
    {one configurable library: every knob is a decision the earlier sections taught};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ architecture block diagram (no numeric data): the "
                "capstone pipeline (calibration + attitude filter; conditioning "
                "sits upstream). Raw IMU + magnetometer -> "
                "switchable calibration stack (gyro bias + accel scale/bias + "
                "hard-iron sphere fit, each switchable) -> method-selectable 3DOF "
                "filter (Mahony complementary / Madgwick / MEKF / VQF; field-norm "
                "gate on MEKF only) -> robust attitude q. Config knobs (per-stage "
                "calibration on/off, 6/9DOF, filter method, gate aggressiveness) "
                "annotated above the blocks. RW2-R16 (Kalman, two rounds): three "
                "batch calibration fits, no misalignment or soft-iron modelled; "
                "the field-norm gate is a filter-side, MEKF-only stage, not a "
                "calibration stage -- see sim/pipeline.py AttitudePipeline.run. "
                "Style from tikzstyle.tex.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex"},
)
