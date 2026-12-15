"""Figure: the families of the survey on two axes (fig:mp-survey-map),
sec:mp-survey of the motion-prediction chapter.

Concept DIAGRAM, TikZ, no data. A grid:
  across  "what the predictor may know": own motion | + maneuver or goal |
          + other agents | + map | + language   (each step an input that has to
          exist at run time)
  down    "how the mapping is obtained": classical (written-down dynamics) |
          data-driven (fitted) | language-based   (each step more data and
          compute)
Families placed as the chapter's request block specifies:
  classical roll-out          own motion,        classical      [measured]
  maneuver-based              maneuver or goal,  classical
  sequence models             own motion,        data-driven    [measured]
  interaction and graph       other agents,      data-driven
  goal- and intent-cond.      maneuver or goal,  data-driven, with a thin
                              classical sliver "planning-based" above it
  map-conditioned, generative map,               data-driven
  language-based              language,          language-based
The two cells this book measures carry the teal accent (thick teal border and
a teal dot), keyed once under the grid.

DEVIATIONS FROM THE REQUEST, flagged in the report rather than substituted:
  * subsection NUMBERS are not printed: the request asks for them, the
    dispatch forbids chapter numbers in figure text, and every number here
    would start "9." (and would go stale on the next renumber). Names only.
  * no platform column: the request block draws the first two questions only
    (the prose says so: "draws the first two"); platforms live in
    tab:mp-platforms.

LAYOUT PLAN (mm; drawn for \\linewidth = 101.6 mm, include at \\linewidth)
  row-header column x 0..19; five columns of 16 mm at x 20..100.
  header row y 47.2..55 (2-line column heads); axis arrow above at y 57.
  bands: classical y 29..46, data-driven y 11..28, language y 1..10.
  family boxes inset 0.8 mm inside their cell; the sliver is a strip at
  the bottom of the (maneuver, classical) cell (6.4 mm, two lines), same fill
  as the goal box and joined to it across the band gap, so it reads as one
  family. The two cost notes sit on their axes (top right; under the left
  arrow); the teal key sits under the grid.

Run:  python3 book/figures/09p_survey_map.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_survey_map"

COL_X0, COL_W, NCOL = 20.0, 16.0, 5
ROWS = {  # name: (y0, y1)
    "classical": (29.0, 46.0),
    "data": (11.0, 28.0),
    "language": (1.0, 10.0),
}
ROW_COLOR = {"classical": "figslate", "data": "figamber", "language": "figsage"}
PAD = 0.8


def cx(i):
    return COL_X0 + COL_W * i


def box(col0, col1, row, label, measured=False, y0=None, y1=None, name=None):
    ry0, ry1 = ROWS[row]
    y0 = ry0 + PAD if y0 is None else y0
    y1 = ry1 - PAD if y1 is None else y1
    c = ROW_COLOR[row]
    border = "draw=figteal, line width=1.3pt" if measured else f"draw={c}, line width=0.7pt"
    nm = f"({name})" if name else ""
    s = (rf"\node{nm}[{border}, fill={c}!20, rounded corners=2pt, warmshadowlite, "
         rf"inner sep=0pt, minimum width={(col1 - col0 + 1) * COL_W - 2 * PAD:.2f}mm, "
         rf"minimum height={y1 - y0:.2f}mm, align=center, text=figink, "
         rf"font=\fontsize{{6.8}}{{7.9}}\selectfont] at "
         rf"({(cx(col0) + cx(col1 + 1)) / 2:.2f},{(y0 + y1) / 2:.2f}) {{{label}}};")
    if measured:
        s += rf"\fill[figteal] ({cx(col1 + 1) - PAD - 1.7:.2f},{y1 - 1.7:.2f}) circle (0.75mm);"
    return s


SLIVER_Y0 = ROWS["classical"][0] + PAD
SLIVER_Y1 = SLIVER_Y0 + 6.4
CELLS = "\n".join([
    box(0, 0, "classical", r"classical\\roll-out", measured=True),
    box(1, 1, "classical", r"maneuver-\\based", y0=SLIVER_Y1 + 0.9),
    box(0, 0, "data", r"sequence\\models", measured=True),
    box(2, 2, "data", r"interaction\\and graph\\models"),
    box(3, 3, "data", r"map-\\conditioned\\and\\generative"),
    box(4, 4, "language", r"language-\\based"),
])
# goal / intent: data-driven cell plus a thin classical sliver (planning-based)
GX0, GX1 = cx(1) + PAD, cx(2) - PAD
GOAL = rf"""
  \fill[figamber!20, rounded corners=2pt] ({GX0:.2f},{SLIVER_Y0:.2f}) rectangle ({GX1:.2f},{SLIVER_Y1:.2f});
  \draw[figamber, line width=0.7pt, rounded corners=2pt] ({GX0:.2f},{SLIVER_Y0:.2f}) rectangle ({GX1:.2f},{SLIVER_Y1:.2f});
  \node[text=figink, align=center, font=\fontsize{{6.6}}{{7.4}}\selectfont] at ({(GX0 + GX1) / 2:.2f},{(SLIVER_Y0 + SLIVER_Y1) / 2:.2f}) {{planning-\\based}};
  \draw[figamber, line width=0.7pt] ({(GX0 + GX1) / 2:.2f},{SLIVER_Y0:.2f}) -- ({(GX0 + GX1) / 2:.2f},{ROWS['data'][1] - PAD:.2f});
  {box(1, 1, "data", r"goal- and\\intent-\\conditioned")}
"""

HEADS = [r"own\\motion", r"+ maneuver\\or goal", r"+ other\\agents", r"+ map", r"+ language"]
ROWHEADS = {
    "classical": r"classical\\[-0.2ex]{\normalfont\color{figgray}\fontsize{6.6}{7.3}\selectfont written-down}\\[-0.4ex]{\normalfont\color{figgray}\fontsize{6.6}{7.3}\selectfont dynamics}",
    "data": r"data-driven\\[-0.2ex]{\normalfont\color{figgray}\fontsize{6.6}{7.3}\selectfont fitted to}\\[-0.4ex]{\normalfont\color{figgray}\fontsize{6.6}{7.3}\selectfont trajectories}",
    "language": r"language-\\based",
}

grid = []
for r, (y0, y1) in ROWS.items():
    c = ROW_COLOR[r]
    grid.append(rf"\fill[{c}!6] (0,{y0}) rectangle ({cx(NCOL)},{y1});")
    grid.append(rf"\node[anchor=west, align=left, text=figink, font=\scriptsize\bfseries] "
                rf"at (2.2,{(y0 + y1) / 2:.2f}) {{{ROWHEADS[r]}}};")
for i in range(1, NCOL):
    grid.append(rf"\draw[white, line width=1.2pt] ({cx(i)},0.5) -- ({cx(i)},46.5);")
for i, h in enumerate(HEADS):
    grid.append(rf"\node[anchor=south, align=center, text=figink, font=\scriptsize] "
                rf"at ({cx(i) + COL_W / 2:.2f},47.2) {{{h}}};")
GRID = "\n".join(grid)

BODY = r"""
\begin{tikzpicture}[x=1mm, y=1mm, font=\scriptsize]
  @GRID@
  % axis arrows and what each step costs
  \draw[-{Latex[length=1.9mm]}, figgray, line width=0.8pt] (20.5,57.0) -- (99.5,57.0);
  \node[anchor=south west, text=figink, font=\scriptsize\bfseries] at (20.3,61.0)
    {what the predictor may know};
  \node[anchor=south east, text=figgray] at (99.7,57.8) {each step: one more input at run time};
  \draw[-{Latex[length=1.9mm]}, figgray, line width=0.8pt] (0.7,45.5) -- (0.7,1.5);
  \node[anchor=south west, align=left, text=figink, font=\scriptsize\bfseries] at (-0.2,47.2)
    {how the\\mapping is\\obtained};
  \node[anchor=north west, align=left, text=figgray] at (-0.2,0.2)
    {each step: more\\data and compute};
  @CELLS@
  @GOAL@
  % key + the takeaway
  \node[anchor=east, text=figink] (key) at (100,-2.0) {measured on this book's own recordings};
  \fill[figteal] ($(key.west)+(-0.9,0)$) circle (0.75mm);
\end{tikzpicture}
"""
BODY = BODY.replace("@GRID@", GRID).replace("@CELLS@", CELLS).replace("@GOAL@", GOAL)

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "schematic, no data. The survey's families placed on two axes "
                "(what the predictor may know; how the mapping is obtained), as "
                "specified in the FIGURE-REQUEST block at fig:mp-survey-map. "
                "Teal accent = the two families measured in sec:mp-measured "
                "(classical roll-out, sequence head).",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "illustrates": "sec:mp-survey parent map (sec:mp-classical, sec:mp-maneuver, "
                       "sec:mp-recurrent, sec:mp-graph, sec:mp-intent, "
                       "sec:mp-datadriven, sec:mp-language)",
        "columns": ["own motion", "+ maneuver or goal", "+ other agents", "+ map",
                    "+ language"],
        "rows": ["classical", "data-driven", "language-based"],
        "measured_cells": ["classical roll-out", "sequence models"],
        "omitted_on_purpose": "subsection numbers (would carry the chapter number "
                              "and go stale); platform column (tab:mp-platforms)",
        "include": "width=\\linewidth (chapter currently has 0.92\\linewidth)",
    },
)
