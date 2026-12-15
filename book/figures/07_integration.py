"""Figure: the same filter, one more correction path (fig:mm-integration),
sec:mm-integration.

Concept SCHEMATIC (no data) -- TikZ, shared warm kit (tikzstyle.tex).
Deliberately echoes fig:ot-architecture and fig:mm-dual-role: the same slate
Predict / teal Correct pair, the same curved prior-posterior arcs, so the reader
sees ONE filter gaining a path rather than a new estimator.

WHAT THE LEFT HALF ASSERTS, with Kalman's sign-off corrections folded in. The
learned model's increment enters as an additional MEASUREMENT through the SAME
Mahalanobis gate the satellite fix passes through -- the gate is drawn ONCE,
because drawing two would say the opposite. The CLONE is explicit and PARTIAL
(position and attitude, S1), which is what puts the attitude Jacobian block on
the page. The predicted-displacement junction is fed by the CLONE AND THE LIVE
STATE (M1): h is a two-epoch function, and a clone-only feed would read as a
lookup table rather than as a difference. The inertial stream carries an arrow
to the learned model as well as to Predict (M2), so the reader can see that the
SAME samples reach both ports -- which is the whole reason the two are
correlated and the section's double-counting warning exists.

AMBER IS NOW EXCLUSIVELY THE INERTIAL STREAM (S2, resolved): once the stream
gained its second arrow, amber was doing double duty on the gate as well. The
gate is a CHECKPOINT rather than a producer, so it is drawn neutral, and the
accepted measurement enters Correct in teal like every other correction.

WHAT THE RIGHT HALF ASSERTS. The five rungs of sec:mm-ladder in order, drawn as
a descending staircase with the TRIGGER on each transition. Capability descends
with saturation as well as with position (sage -> tinted sage -> slate -> tinted
slate -> gray), so the ordering survives grayscale.

LAYOUT PLAN: filter cluster left (inputs above and below the Predict/Correct
pair, gate below Correct, both measurement paths converging on it from
below-left and below-right -- a Y, so nothing crosses); ladder right, one
column, triggers hung to the RIGHT of each arrow so no label touches a rung.

Run:  python3 book/figures/07_integration.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "07_integration"

BODY = r"""
\begin{tikzpicture}[
  ekf/.style={warmblock, text width=20mm, minimum height=10mm, inner sep=5pt,
              font=\footnotesize},
  src/.style={warminput, text width=24mm, minimum height=7mm, font=\scriptsize},
  % the gate is a CHECKPOINT, not a producer, so it is neutral: that keeps amber
  % exclusively for the inertial stream now that the stream has two arrows
  gate/.style={warmblock, draw=figgray, fill=figgray!10, text width=20mm,
               minimum height=8mm, inner sep=4pt, font=\scriptsize},
  junc/.style={circle, draw=figslate, fill=white, line width=0.8pt,
               inner sep=0pt, minimum size=3.6mm, font=\scriptsize},
  rung/.style={rounded corners=3pt, draw=figgray, line width=0.9pt, align=center,
               text width=30mm, minimum height=7mm, inner sep=4pt,
               font=\scriptsize, warmshadowlite},
  trig/.style={font=\scriptsize, text=figgray, align=left, anchor=west},
  ptag/.style={font=\small, text=figgray},
]

% ══════════════════════ the filter, with one more path ═══════════════════════
\begin{scope}[local bounding box=filt]
  % Explicit coordinates: everything on the model's path shares ONE vertical
  % spine below Predict, so the live-state feed, the clone feed and the
  % junction output are all straight and cross nothing -- in particular they
  % stay clear of the prior/posterior arcs, which live between the blocks.
  \node[ekf, draw=figslate, fill=figslate!12] (pred) at (0,0) {\textbf{Predict}};
  \node[ekf, draw=figteal, fill=figteal!12] (corr) at (50mm,0) {\textbf{Correct}};
  \draw[warmflow, figslate] (pred.30) to[bend left=18]
    node[pos=0.5, above=0.5pt, font=\scriptsize, text=figgray] {prior} (corr.150);
  \draw[warmflow, figteal] (corr.210) to[bend left=18]
    node[pos=0.5, below=0.5pt, font=\scriptsize, text=figgray] {posterior} (pred.330);

  \node[src, draw=figamber, fill=figamber!10, line width=1.0pt] (imu) at (0,15mm)
    {\textbf{inertial stream}};
  \draw[warmflow, figamber] (imu) -- (pred);

  % ONE gate, every measurement path through it: the section's claim is that the
  % gate is applied to the model output UNMODIFIED, so drawing two would invert it
  \node[gate] (gate) at (50mm,-15mm) {Mahalanobis\\ gate};
  \draw[warmflowhero, figteal] (gate) -- (corr);

  % h IS A TWO-EPOCH FUNCTION: the predicted displacement is the LIVE state
  % differenced against the clone, so the junction is fed by BOTH. A clone-only
  % feed would read as a lookup table rather than as a difference.
  \node[junc] (jn) at (0,-15mm) {$-$};
  \draw[warmflow, figslate] (pred) --
    node[right=1.5pt, font=\scriptsize, text=figgray] {live state} (jn);

  % the clone: a PARTIAL copy, position and attitude, frozen at window start and
  % dashed because nothing new ever changes it
  \node[rounded corners=3pt, draw=figslate, dashed, line width=0.7pt,
        fill=figslate!6, text width=26mm, minimum height=7mm, inner sep=4pt,
        font=\scriptsize, align=center] (clone) at (0,-28mm)
    {cloned position\\ and attitude};
  \draw[warmflow, figslate] (clone) -- (jn);
  % the label sits INSIDE the arc (its own dash struck it when set above the
  % apex, where the tangent is vertical); white-backed, adjacent to its arrow
  \draw[-{Latex[length=2.0mm]}, figslate, line width=0.7pt, dashed]
    (pred.west) to[out=200, in=160]
    node[pos=0.5, right=2pt, font=\scriptsize, text=figgray, fill=white,
         inner sep=1.2pt] {freeze} (clone.west);

  \draw[warmflow, figslate] (jn) --
    node[below=1.5pt, font=\scriptsize, text=figgray] {predicted displacement}
    (gate.west);

  % the two measurements, fanning up into the one gate from below
  \node[rounded corners=3pt, draw=figsage, fill=figsage!12, line width=1.0pt,
        text width=23mm, minimum height=7mm, inner sep=4pt, font=\scriptsize,
        align=center, warmshadowlite] (mm) at (0,-42mm)
    {\textbf{learned motion}\\ \textbf{model}};
  % the fix box sits 4mm lower and 2mm narrower than the first draft: the sage
  % arrow's rise USED to slice its top-left corner (no occlusion, no break).
  % Widening the corridor between the box top and the gate's underside, and
  % flattening the sage departure, keeps the Y clean with no crossing at all.
  \node[src, text width=22mm] (fix) at (46mm,-39.5mm) {satellite fix};
  \draw[warmflow, figsage] (mm.east) to[out=0, in=225] (gate.225);
  \draw[warmflow, figteal] (fix) -- (gate);

  % THE SAME STREAM REACHES BOTH PORTS, which is exactly why the two are
  % correlated and why the section warns about double-counting.
  % unlabelled on purpose: it leaves a node already named "inertial stream" and
  % lands on the learned model in the stream's own colour, so a label would only
  % compete with the freeze arc for the same strip of space
  \draw[warmflowhero, figamber] (imu.west) to[out=180, in=180, looseness=0.95]
    (mm.west);
\end{scope}

% ══════════════════════ the fallback ladder ══════════════════════════════════
\begin{scope}[xshift=79mm, yshift=8mm, local bounding box=lad]
  \node[rung, draw=figsage, fill=figsage!14, line width=1.2pt] (r1)
    {\textbf{learned model}, healthy input};
  \node[rung, draw=figsage, fill=figsage!6, below=8mm of r1] (r2)
    {learned model, \textbf{flagged input}};
  \node[rung, draw=figslate, fill=figslate!10, below=8mm of r2] (r3)
    {\textbf{platform model} on a surviving control input};
  \node[rung, draw=figslate, fill=figslate!4, below=8mm of r3] (r4)
    {\textbf{constant velocity}, process noise inflated};
  \node[rung, draw=figgray, fill=figgray!6, below=8mm of r4] (r5)
    {\textbf{hold and inflate}};

  \foreach \a/\b/\t in {%
      r1/r2/{input flagged, or the\\ gate rejects the output},
      r2/r3/{the inertial stream\\ is gone},
      r3/r4/{no control input\\ survives},
      r4/r5/{even velocity is\\ untrustworthy}}
    \draw[warmflow, figgray] (\a) -- node[trig, xshift=2.5mm] {\t} (\b);
\end{scope}

% ── bare panel tags ──────────────────────────────────────────────────────────
\node[ptag, anchor=south west] at ([yshift=2mm]filt.north west) {(a)};
\node[ptag, anchor=south west] at ([yshift=2mm]lad.north west) {(b)};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ block/flow diagram (no numeric data). (a) the "
                "Ch.6 tracker with the learned motion model added as a SECOND "
                "correction path: both the satellite fix and the model increment "
                "pass through ONE Mahalanobis gate (drawn once, on purpose, "
                "because the section's claim is that the gate is applied "
                "unmodified), and the state CLONE at window start is explicit "
                "with a dashed feed, because the increment is valid over a window "
                "rather than at an instant. The inertial process model is "
                "unchanged. (b) the five-rung fallback ladder of sec:mm-ladder in "
                "order, with the trigger on each transition; capability descends "
                "in saturation as well as position so the ordering survives "
                "grayscale. Echoes fig:ot-architecture and fig:mm-dual-role. "
                "Style from tikzstyle.tex. Concept figure asserting filter "
                "structure and a degradation policy -> sensor-fusion / "
                "motion-tracking sign-off.",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "rungs": ["learned model, healthy input",
                  "learned model, flagged input",
                  "platform model on a surviving control input",
                  "constant velocity, process noise inflated",
                  "hold and inflate"],
        "role_colours": {"predict": "figslate", "correct": "figteal",
                         "inertial stream / gate": "figamber",
                         "learned model": "figsage", "clone": "figslate (dashed)"},
        "echoes": "fig:ot-architecture (Ch. 6), fig:mm-dual-role",
    },
)
