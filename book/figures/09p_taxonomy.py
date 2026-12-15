"""Figure: three questions, three intervals, one word (fig:mp-taxonomy),
sec:mp-why of the motion-prediction chapter.

Concept DIAGRAM (no data) -- TikZ, drawn through the shared warm theme
(tikzstyle.tex) via tikz_compile, so it reads as one hand with every other
diagram in the book.

WHAT IT ARGUES (one takeaway). Propagation, retrodiction and forecasting are
not three names for one operation: they are three different INTERVALS of the
same trajectory, and they differ in what data has covered that interval. The
figure puts one trajectory across the top and the three intervals in three
lanes beneath it, on a shared time axis, so the reader sees the difference as
geometry rather than as vocabulary.

CHAPTER ROLE COLOURS (fixed across all four Ch9 concept diagrams so the
chapter reads as one system):
  teal   = observed / already measured (the increment's closed window, samples)
  slate  = the filter's own one-step propagation
  coral  = the forecast, the object this chapter introduces and warns about
  gray   = scaffold: the axis, the unobserved band, leader lines

LAYOUT PLAN (elements / bbox in mm / z-order / label anchors):
  z0  unobserved band, gray!7, x in [64,132], y in [-13,54]; its italic gray
      note anchored north-east at (130.5,30), inside the band, in the clear
      pocket BELOW the cone and RIGHT of lane A's label (which ends at x~79).
  z0  "now" dashed rule at x=64 (scaffold, drawn BEFORE the path so the path
      sits on top of it), plus one gray dashed drop at x=18 tying the window
      start on the axis lanes to the trajectory.
  z1  time axis at y=-8, x in [2,130], ticks at 18 / 64 / 78 / 124 with symbol
      labels BELOW at y=-12. All four are t-with-a-subscript -- t_{k-W}, t_k,
      t_{k+1}, t_{k+H} -- because H is a STEP COUNT (sec:mp-device) and "t_k + H"
      would add a count to a time. Caught in the sibling sweep off Neo's
      connectivity symbol fix, 2026-09-17. (t_k and t_{k+1} are 14 mm apart so the two labels
      cannot touch).
  z2  observed trajectory, x in [6,64], y in [34,40], teal-gray line with teal
      sample dots; nothing is drawn after "now" except the forecast -- the
      figure never draws a true future, because nothing observed it.
  z2  forecast cone: apex (64,40), centre ray to (124,45.4), half-width
      W*((x-64)/60)**CONE_EXPONENT with W=6.5. The polygon is SAMPLED here in
      Python rather than drawn as a triangle, because a straight-sided cone
      asserts LINEAR growth and the chapter's envelope opens faster than that
      (sec:mp-contract: the process-noise term is cubic in t, so the standard
      deviation it contributes grows like t^{3/2}). A coral dashed centre ray
      sits on top. The cone lives inside the gray band by construction.
  z3  three interval lanes, each a rounded bar + a direct label in clear space:
      A teal  y=23, x 18->64, label RIGHT-ALIGNED to end at (62,26.8) so it
        never sits on the unobserved band
      B slate y=12, x 64->78, label above the bar at (66,15.6)
      C coral y=1,  x 64->124, label above the bar at (66,4.6)
      All three labels sit ABOVE their bar -- one system. Lane spacing is 11 mm
      and each label is 3.6 mm above its own bar, leaving 2.7 mm of clear air
      between a label's cap height and the bar above it.
  No element crosses another except the scaffold "now" rule under the
  trajectory, which is deliberate and z-ordered beneath it.

CORRECTNESS: asserts the book's own interval conventions (definitionbox
"Propagation, retrodiction, forecasting"). Routed for Kalman AND Tracer
sign-off before Vista, per the chapter's figure request.

Run:  python3 book/figures/09p_taxonomy.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_taxonomy"

# ---- the forecast cone, sampled from the chapter's own growth exponent -------
# sec:mp-contract, eq:mp-horizon-cov: the process-noise term is CUBIC in t, so
# the standard deviation it contributes grows like t^{3/2}. Drawing the envelope
# with straight edges would assert linear growth, which is the one thing the
# subsection exists to deny (Tracer sign-off FIX, 2026-09-17). This is a concept
# diagram, so the cone carries the SHAPE of that growth and no magnitude.
CONE_X0, CONE_Y0 = 64.0, 40.0       # apex: the present
CONE_X1, CONE_Y1 = 124.0, 45.4      # end of the drawn horizon, on the centre ray
CONE_W = 6.5                         # half-width at the end of the horizon (mm)
CONE_EXPONENT = 1.5                  # t^{3/2}, the chapter's own figure
CONE_N = 28


def _cone_path() -> str:
    """Upper edge forward, lower edge back, as one closed TikZ polygon."""
    def pt(i, sign):
        f = i / (CONE_N - 1)
        x = CONE_X0 + f * (CONE_X1 - CONE_X0)
        ray = CONE_Y0 + f * (CONE_Y1 - CONE_Y0)
        return x, ray + sign * CONE_W * (f ** CONE_EXPONENT)

    up = [pt(i, +1) for i in range(CONE_N)]
    lo = [pt(i, -1) for i in range(CONE_N - 1, -1, -1)]
    return " -- ".join(f"({x:.2f},{y:.2f})" for x, y in up + lo) + " -- cycle"


# the drawn envelope must stay inside the unobserved band it lives in
assert CONE_Y1 + CONE_W < 54, "cone would escape the gray band"

BODY = r"""
\begin{tikzpicture}[x=1mm, y=1mm]
  % ================= z0: the unobserved band (scaffold, behind all) =========
  \fill[figgray!7] (64,-13) rectangle (132,54);
  \node[anchor=north east, align=right, font=\scriptsize\itshape, text=figgray]
    at (130.5,30) {nothing has observed\\this interval};

  % "now" rule + one window-start drop, both scaffold, both BEHIND the data
  \draw[figink!35, dashed, line width=0.5pt] (64,-9) -- (64,45);
  \draw[figgray!45, dashed, line width=0.45pt] (18,29.5) -- (18,36.3);

  % ================= z1: the shared time axis ==============================
  \draw[-{Latex[length=1.9mm]}, figgray, line width=0.6pt] (2,-8) -- (130,-8);
  \node[anchor=south east, font=\scriptsize, text=figgray] at (130,-7.2) {time};
  \foreach \x in {18,64,78,124} \draw[figgray, line width=0.6pt] (\x,-8) -- (\x,-9.8);
  \node[anchor=north, font=\small, text=figgray] at (18,-10.2) {$t_{k-W}$};
  \node[anchor=north, font=\small, text=figink]  at (64,-10.2) {$t_{k}$};
  \node[anchor=north, font=\small, text=figgray] at (78,-10.2) {$t_{k+1}$};
  \node[anchor=north, font=\small, text=figgray] at (124,-10.2) {$t_{k+H}$};

  % ================= z2: the observed trajectory ===========================
  \draw[figteal!45!figgray, line width=1.15pt, line cap=round]
    plot[smooth, tension=0.7] coordinates
    {(6,34) (13,36.2) (20,37.1) (27,36.2) (34,35.1) (41,35.6) (48,37.1)
     (55,38.6) (62,39.7) (64,40)};
  \foreach \p in {(6,34),(13,36.2),(20,37.1),(27,36.2),(34,35.1),(41,35.6),
                  (48,37.1),(55,38.6),(62,39.7)}
    \fill[figteal] \p circle (0.62mm);
  \fill[figink] (64,40) circle (0.85mm);
  \node[anchor=south east, font=\scriptsize, text=figink] at (63.2,41.6) {now};

  % ================= z2: the forecast, and only the forecast ===============
  \fill[figcoral!16] @CONE@;
  \draw[-{Latex[length=2.4mm,width=1.9mm]}, figcoral, dashed, dash pattern=on 1.6mm off 1.1mm,
        line width=1.25pt] (64,40) -- (122.6,45.4);

  % ================= z3: the three intervals, three lanes ==================
  % A -- the closed past window (teal: already observed)
  \draw[figteal, line width=2.4pt, line cap=round] (18,23) -- (64,23);
  \draw[figteal, line width=0.9pt] (18,21.2) -- (18,24.8);
  \draw[figteal, line width=0.9pt] (64,21.2) -- (64,24.8);
  % right-aligned to END at the "now" rule: the increment's label must not sit
  % on the unobserved band, which is the one place its interval never reaches.
  \node[anchor=east, font=\scriptsize, text=figink] at (62,26.8)
    {\textbf{\textcolor{figteal}{increment}} \,--\, a closed past window, already observed};

  % B -- one propagation step (slate: the filter's own predict half)
  \draw[-{Latex[length=2.2mm,width=1.8mm]}, figslate, line width=2.4pt, line cap=round]
    (64,12) -- (77.4,12);
  \node[anchor=west, font=\scriptsize, text=figink] at (66,15.6)
    {\textbf{\textcolor{figslate}{propagation}} \,--\, one step, corrected immediately};

  % C -- the forecast horizon (coral: the chapter's subject; the hero lane)
  \draw[-{Latex[length=2.4mm,width=1.9mm]}, figcoral, line width=2.8pt, line cap=round]
    (64,1) -- (123,1);
  \node[anchor=west, font=\scriptsize, text=figink] at (66,4.6)
    {\textbf{\textcolor{figcoral}{forecast}} \,--\, the horizon, and this chapter's subject};
\end{tikzpicture}
"""

BODY = BODY.replace("@CONE@", _cone_path())

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ diagram, NO numeric data and no cache. One "
                "trajectory on a shared time axis with the three intervals the "
                "word 'prediction' is used for in this book, drawn as three "
                "lanes: the increment's closed and already-observed past window "
                "[t_{k-W}, t_k] (teal), one propagation step [t_k, t_{k+1}] "
                "(slate), and the forecast horizon [t_k, t_{k+H}] (coral) reaching "
                "into a gray band nothing has observed. No true future is drawn "
                "after t_k -- only the forecast and its opening cone -- because "
                "nothing observed that interval. Asserts the chapter's own "
                "interval conventions (sec:mp-why definitionbox 'Propagation, "
                "retrodiction, forecasting') -> requires Kalman AND Tracer "
                "sign-off before Vista. Style from tikzstyle.tex.",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "chapter_role_colors": "teal=observed, slate=one-step propagation, "
                               "coral=forecast, gray=unobserved/scaffold",
        "convention": "propagation = one filter step; increment = closed observed "
                      "window; forecast = horizon no data covers (sec:mp-why)",
        "canvas_mm": "133 x 76 (drawn at final print size; include at \\linewidth)",
        "takeaway": "three intervals, not three names for one operation",
        "cone_growth_exponent": CONE_EXPONENT,
        "cone_note": "envelope half-width drawn as t**1.5, the chapter's own "
                     "t^{3/2} for the process-noise term (eq:mp-horizon-cov); "
                     "SHAPE only, no magnitude is claimed",
    },
)
