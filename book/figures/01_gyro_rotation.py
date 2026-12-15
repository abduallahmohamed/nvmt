r"""Illustration: right-hand rotation about each body axis (fig:gyro-rotation).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and its isometric convention (world +x up-right = Forward, +y down-right = Right,
+z straight DOWN = Down; right-handed, x cross y = z). No numeric data; the
"source" is this TikZ code + kit + tikzstyle.tex, recorded in the .prov.json.

Three small devices, one per body axis, each showing the POSITIVE (right-hand)
rotation sense the gyroscope reads (FRD, aerospace roll/pitch/yaw):
 - Roll about +x  : +y -> +z  (right side down)      reads +omega_x
 - Pitch about +y : +z -> +x  (nose up)              reads +omega_y
 - Yaw about +z   : +x -> +y  (nose turns right,      reads +omega_z
                                clockwise from above)
In each panel the rotation axis is drawn bold (the right-hand "thumb"); the
curled arrow around it (the "fingers") gives the positive sense.

CORRECTNESS FIGURE -> needs imu-mems DOMAIN SIGN-OFF that the drawn senses match
the book's FRD gyro convention (agent-system/memory/_shared.md Frame conventions,
sec:gyro-signals).

Run:  python3 figures/01_gyro_rotation.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_gyro_rotation"

# One panel = device slab + FRD triad (rotation axis bold, others thin gray) +
# a curled arrow about the rotation axis in the correct positive sense. Panels
# are laid out left-to-right with a screen-space xshift.
BODY = r"""
\begin{tikzpicture}[bookiso]

% ============================ Panel 1: ROLL (+x) ==========================
\begin{scope}[scale=0.86, xshift=0cm]
  \isoslab{-0.85}{-0.55}{-0.24}{1.7}{1.1}{0.24}{figslate!14}{figslate!26}
  % non-emphasised axes (thin gray)
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (0,1.15,-0.24);
  \node[font=\scriptsize, figgray] at (0,1.44,-0.24) {$+y$};
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (0,0,0.80);
  \node[font=\scriptsize, figgray, anchor=west] at (0.08,0,0.86) {$+z$};
  % emphasised roll axis (the thumb), bold slate
  \isoaxis{bookblue}{0}{0}{-0.24}{1.55}{0}{-0.24}
  \node[font=\scriptsize\bfseries, bookblue, anchor=west] at (1.62,0.02,-0.24) {$+x$ (thumb)};
  % roll curl about +x at x=1.15: +y -> +z (right side down), bold slate
  \draw[-{Latex[length=2.3mm,width=1.8mm]}, bookblue, line width=0.95pt]
    (1.15,{0.52*cos(-35)},{0.52*sin(-35)})
    \foreach \a in {-20,-5,10,25,40,55,70,85,100}{
      -- (1.15,{0.52*cos(\a)},{0.52*sin(\a)})};
  \node[font=\scriptsize\bfseries, bookblue] at (1.15,0.92,0.02) {$+\omega_x$};
\end{scope}

% ============================ Panel 2: PITCH (+y) =========================
\begin{scope}[scale=0.86, xshift=4.5cm]
  \isoslab{-0.85}{-0.55}{-0.24}{1.7}{1.1}{0.24}{figslate!14}{figslate!26}
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (1.55,0,-0.24);
  \node[font=\scriptsize, figgray, anchor=west] at (1.62,0.02,-0.24) {$+x$};
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (0,0,0.80);
  \node[font=\scriptsize, figgray, anchor=west] at (0.08,0,0.86) {$+z$};
  % emphasised pitch axis (thumb), bold teal
  \isoaxis{bookgreen}{0}{0}{-0.24}{0}{1.35}{-0.24}
  % Stack the thumb cue below its axis tip, within the Pitch panel.
  \node[font=\scriptsize\bfseries, bookgreen, anchor=north, align=center, xshift=8pt] at (0.03,1.50,-0.04) {$+y$\\[-1pt](thumb)};
  % pitch curl about +y at y=0.95: +z -> +x (nose up), bold teal
  \draw[-{Latex[length=2.3mm,width=1.8mm]}, bookgreen, line width=0.95pt]
    ({0.52*sin(-35)},0.95,{0.52*cos(-35)})
    \foreach \a in {-20,-5,10,25,40,55,70,85,100}{
      -- ({0.52*sin(\a)},0.95,{0.52*cos(\a)})};
  \node[font=\scriptsize\bfseries, bookgreen] at (0.86,0.95,-0.60) {$+\omega_y$};
\end{scope}

% ============================ Panel 3: YAW (+z) ===========================
\begin{scope}[scale=0.86, xshift=9.0cm]
  \isoslab{-0.85}{-0.55}{-0.24}{1.7}{1.1}{0.24}{figslate!14}{figslate!26}
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (1.55,0,-0.24);
  \node[font=\scriptsize, figgray, anchor=west] at (1.62,0.02,-0.24) {$+x$};
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,-0.24) -- (0,1.15,-0.24);
  \node[font=\scriptsize, figgray] at (0,1.36,-0.24) {$+y$};
  % emphasised yaw axis (thumb), bold coral -- points DOWN (+z)
  \isoaxis{bookred}{0}{0}{-0.24}{0}{0}{0.95}
  \node[font=\scriptsize\bfseries, bookred, anchor=west] at (0.16,0.06,1.02) {$+z$ (thumb)};
  % yaw curl about +z at z=0.55 (below): +x -> +y (nose right), bold coral
  \draw[-{Latex[length=2.3mm,width=1.8mm]}, bookred, line width=0.95pt]
    ({0.52*cos(-35)},{0.52*sin(-35)},0.55)
    \foreach \a in {-20,-5,10,25,40,55,70,85,100}{
      -- ({0.52*cos(\a)},{0.52*sin(\a)},0.55)};
  \node[font=\scriptsize\bfseries, bookred, anchor=east] at (-0.70,0.18,0.42) {$+\omega_z$};
\end{scope}

% ===================== titles + shared right-hand note ====================
% screen-coordinate scope so the text stays upright and is pixel-placeable;
% panel centres sit at screen x = 0, 5.1, 10.2 (the xshifts above).
\begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
  \node[font=\small\bfseries, figink] at (0.55,2.50) {Roll};
  \node[font=\scriptsize, figgray, align=center] at (0.55,1.90)
    {about $+x$\\[-1pt] (right side down)};
  \node[font=\small\bfseries, figink] at (4.45,2.50) {Pitch};
  \node[font=\scriptsize, figgray, align=center] at (4.45,1.90)
    {about $+y$\\[-1pt] (nose up)};
  \node[font=\small\bfseries, figink] at (8.30,2.50) {Yaw};
  \node[font=\scriptsize, figgray, align=center] at (8.30,1.90)
    {about $+z$\\[-1pt] (nose turns right)};
  % shared right-hand-rule cue, centred under the triptych (below all curls)
  \node[font=\footnotesize, figink, align=center] at (4.45,-1.85)
    {\textbf{Right-hand rule:} point the thumb along the $+$axis; the curled\\
     fingers give the positive rotation $+\omega$ the gyroscope reads.};
\end{scope}

\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ) via book/figures/illustration_kit.tex "
                "+ tikzstyle.tex; no numeric data. Right-hand rotation about each FRD "
                "body axis: roll +x (+y->+z, right side down), pitch +y (+z->+x, nose up), "
                "yaw +z (+x->+y, nose turns right, cw from above); rotation axis bold "
                "(thumb), curled arrow gives the positive sense. Asserts the gyro sign "
                "convention -> needs imu-mems domain sign-off.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
