"""Illustration: a level accelerometer at rest on a table -- the sign-resolving
figure (fig:accel-ontable).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and its isometric convention (world +x up-right = Forward, +y down-right =
Right, +z straight DOWN = Down). No numeric data; provenance is the TikZ code +
kit + tikzstyle.tex, recorded in the .prov.json sidecar.

The one thing this figure has to make unmistakable: "the accelerometer reads
+1 g UP" and "the Down (z) axis reads -g" are the SAME fact in FRD. So it draws
gravity pulling the case DOWN, the table pushing it UP (normal), the sensed
specific force pointing UP at +1 g, the FRD z axis pointing DOWN, and a readout
box f^b = (0,0,-g).

Run:  python3 figures/01_accel_ontable.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_accel_ontable"

BODY = r"""
\begin{tikzpicture}[bookiso]
  % ---- table + device ----
  % level table: subtle warm depth gradient (back darker -> front lighter)
  \shade[top color=figamber!17, bottom color=figamber!5]
    (-2.6,-2.3,0) -- (2.6,-2.3,0) -- (2.6,2.3,0) -- (-2.6,2.3,0) -- cycle;
  \draw[kitedge] (-2.6,-2.3,0) -- (2.6,-2.3,0) -- (2.6,2.3,0) -- (-2.6,2.3,0) -- cycle;
  
  \isoslab{-1.35}{-0.8}{-0.4}{2.7}{1.6}{0.4}{figslate!15}{figslate!30}

  % ---- gravity: acts DOWN (+z). Placed just IN FRONT of the case (world
  % y=1.0 > the front face at y=0.8, i.e. NEARER the viewer) so it is genuinely
  % in front and drawn on top with CORRECT occlusion -- it starts at the case
  % (not in empty space above it) and no longer slices through the slab from the
  % far side (the old y=-1.05 sat BEHIND the slab). Black force arrow; the table
  % normal below is AMBER, so the two never share a colour. ----
  \draw[kitvec, figink, line width=1.2pt] (-1.9,1.0,-0.50) -- (-1.9,1.0,1.6);
  \node[font=\footnotesize, figink, anchor=north, align=center] at (-1.9,1.0,1.82)
    {gravity $\bm{g}$\\ (case pulled down)};

  % ---- table normal: pushes the case UP at the front contact edge (world
  % y=0.85, in front of the slab -> visible, not occluded). AMBER + thinner, a
  % distinct visual language from the black gravity arrow so the up-force and the
  % down-force are never confused (viz-reviewer 2026-07-06). ----
  \draw[kitvec, bookorange, line width=0.9pt] (1.15,0.85,0.02) -- (1.15,0.85,-0.72);
  % short 3-line stack so the label clears BOTH the figure's right edge and the
  % x-axis / specific-force cluster above it (the old one-line "table pushes up"
  % ran off the right edge)


  % ---- sensed specific force: points UP at +1 g (the hero), on the RIGHT ----
  \draw[kitaxis, bookgreen, line width=1.3pt] (0,0.95,-0.4) -- (0,0.95,-2.15);
  \node[font=\footnotesize, bookgreen, anchor=south, align=center] at (0,0.95,-2.25)
    {sensed specific force $\bm{f}$\\ \textbf{$+1\,g$ UP}};

  % ---- FRD axes rooted at the top-face centre (z Down is the point) ----
  \isoaxis{bookblue}{0}{0}{-0.4}{2.5}{0}{-0.4}
  \node[kitlabel, bookblue] at (2.75,0.02,-0.4) {$x$};
  \isoaxis{bookgreen!55!figink}{0}{0}{-0.4}{0}{1.9}{-0.4}
  \node[kitlabel, bookgreen!55!figink] at (0,2.15,-0.4) {$y$};
  \isoaxis{bookred}{0}{0}{-0.4}{0}{0}{2.55}
  \node[kitlabel, bookred, anchor=west] at (0.15,0,2.60) {$z$ (Down)};

  % Reserved labels outside the table perimeter; leaders anchor each object.
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \node[font=\footnotesize, figink, anchor=east] at (-3.90,-1.15) {level table};
    \draw[figgray, thin] (-3.80,-1.10) -- (-3.40,-0.62);
    \node[font=\footnotesize, bookorange, align=center] at (3.00,1.65)
      {table normal\\pushes up};
    \draw[figgray, thin] (2.75,1.30) -- (1.702,0.915);
  \end{scope}
  % ---- readout box + the equivalence, in screen coords ----
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \node[fill=figslate!9, draw=figslate!35, line width=0.5pt, rounded corners=3pt,
          align=left, font=\footnotesize, anchor=north west, inner sep=6pt]
      at (-6.6,3.15)
      {\textbf{body-frame reading}\\[1pt]
       $\bm{f}^{\mathrm{b}} = (0,\,0,\,-g)$\\[1pt]
       Down ($z$) reads $-9.81\,\mathrm{m/s^2}$\\
       horizontals read $0$};
    \node[fill=figcoral!10, draw=figcoral!42, line width=0.5pt, rounded corners=3pt,
          align=center, font=\footnotesize, anchor=south west, inner sep=6pt]
      at (-6.6,-3.35)
      {\textcolor{bookgreen}{``$+1\,g$ UP''} $\;\equiv\;$
       \textcolor{bookred}{$z$ axis reads $-g$}\\ (same fact, in FRD)};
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
                "+ tikzstyle.tex; no numeric data. Level IMU at rest: gravity down, "
                "table normal up, sensed specific force up (+1 g), FRD Down axis reads "
                "-g; resolves the accelerometer sign convention.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
