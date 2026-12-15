"""Figure: where conditioning sits on the signal chain (fig:sc-chain),
sec:sc-problem.

Concept SCHEMATIC (no data) -- TikZ block/flow diagram via the shared
bookblock/bookline styles (tikzstyle.tex), palette-matched. Provenance =
the TikZ source, recorded in the sidecar.

The signal chain runs left to right: the RAW SENSOR feeds CONDITIONING (this
chapter, the hero block), which feeds CALIBRATION (sensor errors: bias, scale,
axis misalignment, temperature drift across accel/gyro/mag), which feeds the
FILTER (attitude), which produces the STATE estimate. Three kinds of external corruption --
a transient/tap, continuous vibration, and mechanical stress -- all break in at
the conditioning stage, so three coral arrows converge on the conditioning block
from above. Downstream calibration and filtering both assume the corruption has
already been handled here; that is the single takeaway.

LAYOUT PLAN (elements / bbox / z-order / anchors):
  - Row (y=0), left->right: raw (gray io text) -> COND (teal hero block) ->
    CAL (slate block, "sensor errors") -> FILT (slate block, "attitude") -> state (io text).
    Flow arrows edge-to-edge (ink). No crossings.
  - Above COND: three coral corruption source tags in a row wider than COND;
    coral arrows angle down INTO COND's north edge (stop at the edge, never
    slice through it). A gray bracket-label "external corruption" spans them.
  - z-order: flat 2-D; corruption arrows terminate at the COND top edge.
  - labels: block titles centered inside; a role tag as a small line inside
    CAL/FILT ("sensor errors" / "attitude" -- NEVER a chapter number,
    RW2-R15: chapters reorder, role names don't); corruption labels inside
    their coral tags (spread, no overlap).

Run:  python3 figures/04_signal_chain.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "04_signal_chain"

BODY = r"""
\begin{tikzpicture}
  % ---- the signal chain (left -> right): raw -> COND(hero) -> CAL -> FILT -> state
  \node[warmio, text width=20mm, text=figgray] (raw)
    {raw sensor\\[1pt]{\footnotesize\mdseries accel $\cdot$ gyro $\cdot$ mag}};
  \node[warmblock, warmhero, draw=figteal, fill=figteal!14, text width=27mm,
        minimum height=17mm, right=12mm of raw] (cond)
    {\textbf{Conditioning}\\[1pt]{\footnotesize\itshape this chapter}};
  \node[warmblock, draw=figslate, fill=figslate!11, text width=22mm,
        right=13mm of cond] (cal)
    {\textbf{Calibration}\\[1pt]{\footnotesize\mdseries (sensor errors)}};
  \node[warmblock, draw=figslate, fill=figslate!11, text width=22mm,
        right=11mm of cal] (filt)
    {\textbf{Filter}\\[1pt]{\footnotesize\mdseries (attitude)}};
  \node[warmio, text width=20mm, right=12mm of filt] (state)
    {state\\[1pt]{\footnotesize\mdseries estimate}};

  % uniform slate chain flow; the hero is the CONDITIONING block (teal, thicker)
  \draw[warmflow, figslate] (raw) -- (cond);
  \draw[warmflow, figslate] (cond) -- (cal);
  \draw[warmflow, figslate] (cal) -- (filt);
  \draw[warmflow, figslate] (filt) -- (state);

  % ---- the three external corruptions, fanning down INTO Conditioning ----
  \node[warminput, draw=figcoral, fill=figcoral!10, text width=22mm]
    (tap)    at ($(cond.north)+(-3.3,2.3)$) {transient / tap};
  \node[warminput, draw=figcoral, fill=figcoral!10, text width=22mm]
    (vib)    at ($(cond.north)+(0,2.3)$)    {continuous vibration};
  \node[warminput, draw=figcoral, fill=figcoral!10, text width=22mm]
    (stress) at ($(cond.north)+(3.3,2.3)$)  {mechanical stress};

  \draw[warmflow, figcoral] (tap.south)    to[bend left=8]  (cond.150);
  \draw[warmflow, figcoral] (vib.south)    --               (cond.90);
  \draw[warmflow, figcoral] (stress.south) to[bend right=8] (cond.30);

  % corruption-band label (clear space above the tags)
  \node[font=\footnotesize, text=figgray, anchor=south]
    at ($(vib.north)+(0,0.30)$)
    {\textbf{\textcolor{figcoral}{external corruption}} is caught at the conditioning stage};

  % ---- one-line framing under the chain (the takeaway, clear band) ----
  \node[align=center, font=\footnotesize, text=figgray, text width=120mm]
    at ($(cond.south)!0.5!(filt.south)+(0,-1.05)$)
    {each corruption needs a different recovery tool;\\
     calibration and the filter assume it is already handled};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ block/flow diagram (no numeric data): the signal "
                "chain RAW SENSOR -> CONDITIONING (this chapter, hero) -> "
                "CALIBRATION (sensor errors: bias, scale, axis misalignment, "
                "temperature drift, accel/gyro/mag) -> FILTER (attitude) -> STATE. Three external "
                "corruptions (transient/tap, continuous vibration, mechanical "
                "stress) converge on the conditioning block from above; downstream "
                "stages assume the corruption is already handled here. Style from "
                "tikzstyle.tex. Concept figure -> imu-mems (Ivy) sign-off.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex"},
)
