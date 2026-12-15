"""Figure: the predict-correct loop shared by every attitude filter
(fig:af-predict-correct), sec:af-structure.

Concept SCHEMATIC (no data) -- TikZ block/flow diagram via the shared
bookblock/bookline styles (tikzstyle.tex), palette-matched. Provenance =
the TikZ source, recorded in the sidecar.

The gyroscope drives PREDICT (propagate the orientation, grow the
uncertainty P by the process noise Q); the accelerometer and magnetometer
drive CORRECT (pull the prediction toward the gravity and field references,
weighted by their noise R against the state uncertainty P via the Kalman
gain). Predict and correct form a cycle: predict emits the prior, correct
returns the posterior. The gyro-drift vs reference-noise trade is annotated
at the correction -- drift accumulates in predict, reference noise enters in
correct, and the weight trades one against the other.

NOTATION: MATRICES ARE BOLD, per MP-R13 and book/notation.tex, which is a
hard-truth file and expands the matrix macro to bm exactly as it expands the
vector macro. This diagram, 06_architecture and 09p_prior carry ONE convention
and were brought to it together, which is what MP-R13 requires; changing one
alone is what creates the drift the ruling exists to stop.

⚠ THE QUATERNION WAS BOLDED HERE TOO, and that goes past the literal MP-R13
wording ("bold matrices; vectors already bold"). Vectors were NOT already bold in
this file: the attitude quaternion was plain italic in five places, while
06_architecture -- the diagram this one is echoed BY -- already set it bold.
notation.tex line 58 settles it: the quaternion macro expands to bm and its own
comment says "rendered bold like a vector". Leaving it plain would have left the
three diagrams inconsistent on exactly the axis MP-R13 is about. Reported as an
addition rather than folded in silently.

Run:  python3 figures/03_predict_correct.py

LAYOUT PLAN (warm block-diagram kit; elements / bbox / z-order / anchors):
  - Row center: PREDICT (slate warmblock) and CORRECT (teal warmblock), 42mm
    apart, rounded + role-tinted + soft depth.
  - The cycle = TWO curved arcs in the central gap: prior (slate, top arc,
    pred.25 -> corr.155) and posterior (teal, bottom arc, corr.205 -> pred.335),
    labels riding each arc. This reads as a loop, not two straight lines.
  - gyro (warminput) above predict -> straight slate flow down into predict.
  - accel + mag (warminput) below correct -> teal flow arcs UP into correct's
    bottom edge (corr.265/.295), kept RIGHT of the posterior arc's corr.205 exit
    so nothing crosses.
  - attitude output (warmio) right of correct, teal hero flow arrow.
  - "The trade" = an integrated tinted amber warmnote in the balanced top-right,
    tied to correct with a soft warmlead leader (not a floating framed box).
  - z-order: flat 2D; every arrow edge-to-edge; no arrow slices a block; the two
    cycle arcs occupy the top/bottom of the gap, inputs enter from outside it.
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "03_predict_correct"

BODY = r"""
\begin{tikzpicture}
  % ---- the two core blocks (the cycle: slate predict, teal correct) ----
  \node[warmblock, draw=figslate, fill=figslate!12, text width=36mm] (pred)
    {\textbf{Predict}\\[2pt]{\footnotesize propagate $\hat{\bm{q}}$ with the gyro}\\[-1pt]
     {\footnotesize grow $\bm{P}$ by process noise $\bm{Q}$}};
  \node[warmblock, draw=figteal, fill=figteal!12, text width=36mm,
        right=30mm of pred] (corr)
    {\textbf{Correct}\\[2pt]{\footnotesize pull $\hat{\bm{q}}$ toward gravity $+$ field}\\[-1pt]
     {\footnotesize weight $\bm{R}$ vs $\bm{P}$ (gain $\bm{K}$)}};

  % ---- predict <-> correct cycle: two curved arcs in the central gap ----
  \draw[warmflow, figslate] (pred.25) to[bend left=20]
    node[pos=0.5, above=1.5pt, font=\scriptsize, text=figgray] {prior $\hat{\bm{q}}^{-},\,\bm{P}^{-}$}
    (corr.155);
  \draw[warmflow, figteal] (corr.205) to[bend left=20]
    node[pos=0.5, below=1.5pt, font=\scriptsize, text=figgray] {posterior $\hat{\bm{q}}^{+},\,\bm{P}^{+}$}
    (pred.335);

  % ---- gyro feeds predict from above (straight vertical feed) ----
  \node[warminput, text width=26mm, above=13mm of pred] (gyro)
    {\textbf{Gyroscope}\\ angular rate $\bm{\omega}$};
  \draw[warmflow, figslate] (gyro) -- (pred);

  % ---- accel + mag feed correct from below (right of the posterior arc exit) ----
  \node[warminput, text width=26mm] (acc) at ($(corr.south)+(-1.55,-1.65)$)
    {\textbf{Accelerometer}\\ gravity reference};
  \node[warminput, text width=26mm] (mag) at ($(corr.south)+(1.65,-1.65)$)
    {\textbf{Magnetometer}\\ field reference};
  \draw[warmflow, figteal] (acc) to[bend right=10] (corr.265);
  \draw[warmflow, figteal] (mag) to[bend left=10] (corr.295);

  % ---- attitude output ----
  \node[warmio, text width=18mm, right=11mm of corr] (out) {attitude\\ $\hat{\bm{q}}$};
  \draw[warmflowhero, figteal] (corr) -- (out);

  % ---- the drift-vs-noise trade: integrated tinted note, leader to correct ----
  \node[warmnote, text width=50mm, above=12mm of corr] (trade)
    {\textbf{The trade.} Gyro drift accumulates in \emph{predict} (it grows $\bm{P}$);
     reference noise enters in \emph{correct} (through $\bm{R}$). The gain $\bm{K}$ weights
     one against the other.};
  \draw[warmlead] (trade.south) to[bend left=12] (corr.north);
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ block/flow diagram (no numeric data): the shared "
                "predict-correct loop of every attitude filter. Gyro -> Predict "
                "(propagate q, grow P by Q); accel+mag -> Correct (pull toward "
                "gravity+field refs, weight R vs P via gain K); predict/correct "
                "form a cycle (prior out, posterior back); attitude q out. The "
                "gyro-drift vs reference-noise trade annotated. Style from "
                "tikzstyle.tex. Concept figure -> sensor-fusion (Kalman) sign-off.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex"},
)
