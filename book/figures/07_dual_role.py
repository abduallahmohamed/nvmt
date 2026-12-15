"""Figure: the inertial sensor wears two hats (fig:mm-dual-role),
sec:mm-dual-role.

Concept SCHEMATIC (no data) -- TikZ, shared warm kit (tikzstyle.tex).
Deliberately reuses fig:ot-architecture's block vocabulary (slate Predict, teal
Correct, curved role-coloured prior/posterior arcs, light input nodes) so the
reader recognises the Ch.6 filter rather than reading a new one.

THE ARGUMENT, and the layout rule that carries it: the two panels are
GEOMETRICALLY IDENTICAL -- same Predict block, same Correct block, same cycle
arcs, same slot above and below -- so the ONLY visible difference is which port
the inertial arrow lands on. The inertial stream keeps one colour (amber) and
one node style in both panels, so the eye tracks the same actor moving from the
prediction port (left) to the correction port (right).

ROLE COLOURS, consistent with the rest of the chapter's diagrams
(07_learned_arch, 07_integration): slate = predict/structure, teal =
correct/output, amber = the inertial stream (the actor that moves), sage = the
learned motion model, gray = a generic input.

LAYOUT PLAN (elements / position / z-order / label anchors):
  (a) LEFT panel   -- inertial stream ABOVE Predict, arrow down into Predict;
                      satellite fix BELOW Correct, arrow up into Correct.
  (b) LOWER panel  -- assumed dynamics ABOVE Predict (same slot the inertial
                      stream vacated); the SATELLITE FIX KEEPS ITS SLOT above
                      Correct, unmoved; and the inertial stream, now on the
                      correction side at the bottom left, feeds a motion model
                      whose increment + covariance enter the SAME port the fix
                      uses.
  KEEPING THE FIX IN (b) IS A CORRECTNESS FIX, not decoration (Kalman, M2):
  drawn without it, (b) is a filter with no absolute measurement at all, which
  invites exactly the inference the prose denies -- the model SUPPLEMENTS the
  inertial stream and the fix, it does not replace either. With the fix node in
  place the caption's "only the port the inertial arrow lands on has moved"
  becomes nearly literally true of the drawing.
  The output node was dropped from BOTH panels to make room without breaking
  the geometric identity the argument rests on.
  z-order: flat 2-D, every arrow edge-to-edge, no arrow crosses a block or
  another arrow; the two panels are separated by whitespace, not a rule.
  Panel tags are bare (a)/(b) at the top-left of each panel.

Run:  python3 book/figures/07_dual_role.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "07_dual_role"

BODY = r"""
\begin{tikzpicture}[
  ekfpred/.style={warmblock, draw=figslate, fill=figslate!12, text width=24mm,
                  minimum height=11mm},
  ekfcorr/.style={warmblock, draw=figteal,  fill=figteal!12,  text width=24mm,
                  minimum height=11mm},
  slot/.style={warminput, text width=27mm, minimum height=7mm},
  imunode/.style={warminput, draw=figamber, fill=figamber!10, line width=1.0pt,
                  text width=27mm, minimum height=7mm},
  mmnode/.style={warmblock, draw=figsage, fill=figsage!12, text width=24mm,
                 minimum height=9mm, font=\footnotesize},
  ptag/.style={font=\small, text=figgray},
]

% ══════════════ (a) the arrangement of the previous chapter ══════════════════
% Both panels share ONE geometry: a slot above Predict, a slot above Correct
% holding the satellite fix, and the Predict/Correct cycle between them. Only
% the inertial stream moves.
\begin{scope}[local bounding box=panA]
  \node[ekfpred] (pA) at (0,0) {\textbf{Predict}};
  \node[ekfcorr] (cA) at (52mm,0) {\textbf{Correct}};
  \draw[warmflow, figslate] (pA.30) to[bend left=16]
    node[pos=0.5, above=1pt, font=\scriptsize, text=figgray] {prior} (cA.150);
  \draw[warmflow, figteal] (cA.210) to[bend left=16]
    node[pos=0.5, below=1pt, font=\scriptsize, text=figgray] {posterior} (pA.330);

  \node[imunode] (iA) at (0,17mm) {\textbf{inertial stream}};
  \draw[warmflowhero, figamber] (iA) --
    node[left=2pt, font=\scriptsize, text=figambertext] {the input} (pA);

  % the absolute measurement, in the slot it keeps in BOTH panels
  \node[slot] (fA) at (52mm,17mm) {satellite fix};
  \draw[warmflow, figteal] (fA) --
    node[right=2pt, font=\scriptsize, text=figteal] {a measurement} (cA);
\end{scope}

% ══════════════ (b) this chapter's arrangement ═══════════════════════════════
\begin{scope}[yshift=-50mm, local bounding box=panB]
  \node[ekfpred] (pB) at (0,0) {\textbf{Predict}};
  \node[ekfcorr] (cB) at (52mm,0) {\textbf{Correct}};
  \draw[warmflow, figslate] (pB.30) to[bend left=16]
    node[pos=0.5, above=1pt, font=\scriptsize, text=figgray] {prior} (cB.150);
  \draw[warmflow, figteal] (cB.210) to[bend left=16]
    node[pos=0.5, below=1pt, font=\scriptsize, text=figgray] {posterior} (pB.330);

  % the slot the inertial stream vacated, now filled by an assumed dynamics
  \node[slot] (dB) at (0,17mm) {assumed dynamics\\ or a control input};
  \draw[warmflow, figslate] (dB) -- (pB);

  % THE SATELLITE FIX KEEPS ITS SLOT: the model supplements it, never replaces it
  \node[slot] (fB) at (52mm,17mm) {satellite fix};
  \draw[warmflow, figteal] (fB) -- (cB);

  % ...and the same inertial stream, moved to the correction side, into the
  % SAME port the fix uses
  \node[imunode] (iB) at (-6mm,-21mm) {\textbf{inertial stream}};
  \node[mmnode] (mB) at (34mm,-21mm) {motion model};
  \draw[warmflowhero, figamber] (iB) -- (mB);
  \node[font=\scriptsize, text=figambertext] at (14mm,-32mm) {read as evidence};
  \draw[warmflow, figsage] (mB) to[out=50, in=262] (cB.262);
  \node[font=\scriptsize, text=figsage, align=left, anchor=west]
    at (56mm,-13mm) {increment\\ $+$ covariance};
\end{scope}

% ── bare panel tags, top-left of each panel ──────────────────────────────────
\node[ptag, anchor=south east] at ([xshift=-3mm, yshift=-1mm]panA.north west) {(a)};
\node[ptag, anchor=south east] at ([xshift=-3mm, yshift=-1mm]panB.north west) {(b)};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ block/flow diagram (no numeric data): one "
                "extended Kalman filter drawn twice. (a) the Ch.6 arrangement -- "
                "the inertial stream is the INPUT that drives Predict, the "
                "satellite fix corrects. (b) the same filter with the inertial "
                "stream read as EVIDENCE: it feeds a motion model whose "
                "increment and covariance enter the SAME correction port, while "
                "an assumed dynamics or a control input drives Predict. The two "
                "panels are geometrically identical by construction so the only "
                "visible difference is which port the inertial arrow lands on. "
                "Block vocabulary echoes fig:ot-architecture. Style from "
                "tikzstyle.tex. Concept figure asserting a filter-structure "
                "claim -> sensor-fusion / motion-tracking sign-off.",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "role_colours": {"predict": "figslate", "correct": "figteal",
                         "inertial stream": "figamber",
                         "learned motion model": "figsage",
                         "generic input": "figgray"},
        "echoes": "fig:ot-architecture (Ch. 6)",
    },
)
