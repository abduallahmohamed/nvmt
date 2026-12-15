"""Figure: the loosely-coupled outdoor tracker architecture
(fig:ot-architecture), sec:ot-problem.

Concept SCHEMATIC (no data) -- TikZ block/flow diagram via the shared
bookblock/bookline styles (tikzstyle.tex), palette-matched. Deliberately reuses
the attitude-filter predict-correct visual language (fig:af-predict-correct): the SAME
predict<->correct cycle, now extended with position and velocity, so the reader
recognizes the attitude filter the chapter extends rather than re-derives.

The conditioned IMU drives PREDICT at a high rate (propagate p, v, q; grow P by
Q). The conditioned GPS fix drives CORRECT sparsely, at its measurement epoch (pull p, v toward
the measured fix; weight R vs P via the gain K). The corrected posterior feeds
back into the next prediction. Output: one position + velocity track. The single
takeaway is the rate contrast -- IMU predicts fast, GPS corrects slow -- so the
two feed arrows carry their rates. A muted inset contrasts the tightly-coupled
form (fuse raw observables directly) taken up in the tightly coupled GNSS/IMU
chapter, "Tightly-Coupled Fusion: One Filter, All the States". Per
CH6-R4 the estimator is the ERROR-STATE (indirect) 15-DOF EKF.

LAYOUT PLAN (elements / bbox / z-order / anchors):
  - Center: PREDICT (slate, left) and CORRECT (teal, right); the prior/posterior
    cycle between them (prior out top, posterior/feedback back bottom).
  - IMU input ABOVE predict (feeds down, "high rate"); GPS input BELOW correct
    (feeds up, "sparse fix") -- mirrors fig:af-predict-correct, no crossings.
  - Output track right of correct (bold arrow).
  - Error-state / 15-DOF tag under the two blocks; tightly-coupled inset
    (dashed, muted gray) below that, clearly secondary.
  - z-order: flat 2-D; every arrow edge-to-edge, no arrow slices a block.

NOTATION: MATRICES ARE BOLD, per MP-R13 and book/notation.tex, which is a
hard-truth file and expands the matrix macro to bm exactly as it expands the
vector macro. This diagram, 06_architecture and 09p_prior carry ONE convention
and were brought to it together, which is what MP-R13 requires; changing one
alone is what creates the drift the ruling exists to stop.

Run:  python3 figures/06_architecture.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "06_architecture"

BODY = r"""
\begin{tikzpicture}
  % ---- the two core blocks (the extended predict-correct cycle; SAME warm
  %      visual language as fig:af-predict-correct: slate predict, teal correct)
  \node[warmblock, draw=figslate, fill=figslate!12, text width=33mm] (pred)
    {\textbf{Predict}\\[2pt]{\footnotesize propagate $\bm{p},\bm{v},\bm{q}$}\\[-1pt]
     {\footnotesize grow $\bm{P}$ by process noise $\bm{Q}$}};
  \node[warmblock, draw=figteal, fill=figteal!12, text width=33mm,
        right=28mm of pred] (corr)
    {\textbf{Correct}\\[2pt]{\footnotesize pull $\bm{p},\bm{v}$ toward the fix}\\[-1pt]
     {\footnotesize weight $\bm{R}$ vs $\bm{P}$ (gain $\bm{K}$)}};

  % ---- predict <-> correct cycle: two curved arcs in the central gap ----
  \draw[warmflow, figslate] (pred.25) to[bend left=20]
    node[pos=0.5, above=1.5pt, font=\scriptsize, text=figgray] {prior $\hat{\bm{x}}^{-},\bm{P}^{-}$}
    (corr.155);
  \draw[warmflow, figteal] (corr.205) to[bend left=20]
    node[pos=0.5, below=1.5pt, font=\scriptsize, text=figgray]
      {posterior $\hat{\bm{x}}^{+},\bm{P}^{+}$ (feedback)}
    (pred.335);

  % ---- IMU feeds predict from above (HIGH RATE); GPS feeds correct from above
  %      (SPARSE) -- both from above, keeping the bottom band clear for the tags
  \node[warminput, text width=29mm, above=13mm of pred] (imu)
    {\textbf{conditioned IMU}\\ accelerometer $+$ gyroscope};
  \draw[warmflow, figslate] (imu) -- node[right=2pt, font=\scriptsize, text=figslate]
    {high rate ($100$--$200$\,Hz)} (pred);

  \node[warminput, text width=29mm, above=13mm of corr] (gps)
    {\textbf{conditioned GPS fix}\\ position $+$ velocity};
  \draw[warmflow, figteal] (gps) -- node[right=2pt, font=\scriptsize, text=figteal]
    {sparse ($\sim\!1$\,Hz)} (corr);

  % ---- output track ----
  \node[warmio, text width=20mm, right=9mm of corr] (out)
    {position $+$ velocity track};
  \draw[warmflowhero, figteal] (corr) -- (out);

  % ---- error-state / 15-DOF descriptor: a light structural strip under the cycle
  \node[align=center, font=\footnotesize, text=figink, text width=92mm]
    at ($(pred.south)!0.5!(corr.south)+(0,-1.75)$)
    {\textbf{\textcolor{figslate}{error-state (indirect) EKF}}, $15$ degrees of
     freedom $[\,\bm{p};\bm{v};\bm{q};\bm{b}_g;\bm{b}_a\,]$: the attitude
     filter, extended with position and velocity};

  % ---- tightly-coupled forward-ref: a soft WARM dashed panel (amber field-note
  %      tone for "what's coming next"), integrated + clearly subordinate ----
  \node[rounded corners=4pt, align=center, font=\scriptsize, text=figgray,
        inner sep=7pt, fill=figamber!8, draw=figamber!48, dashed, line width=0.6pt,
        text width=118mm]
        (tight) at ($(pred.south)!0.5!(corr.south)+(0,-3.35)$)
    {\emph{Tightly coupled} (the tightly-coupled-fusion chapter): fuse the raw satellite observables
     (pseudoranges and Doppler) \emph{before} the position solve, so a
     partial outage of only two or three satellites still helps.};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ block/flow diagram (no numeric data): the "
                "loosely-coupled outdoor tracker. Conditioned IMU -> Predict "
                "(propagate p,v,q; grow P by Q) at high rate; conditioned GPS fix "
                "-> Correct (pull p,v toward the fix; weight R vs P via gain K) "
                "sparsely; posterior fed back; position+velocity track out. "
                "Error-state (indirect) 15-DOF EKF per CH6-R4, reusing the "
                "attitude filter's predict-correct cycle. Tightly-coupled form shown as a muted "
                "contrast inset. Style from tikzstyle.tex. Concept figure -> "
                "motion-tracking (Tracer) sign-off.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex",
            "convention": "loosely-coupled, error-state EKF (CH6-R4)"},
)
