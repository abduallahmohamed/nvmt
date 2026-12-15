"""Illustration: datasheet x/y/z axes on an IMU package becoming the body axes
once mounted (fig:sensor-axes).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and its isometric convention. No numeric data; provenance is the TikZ code +
kit + tikzstyle.tex, recorded in the .prov.json sidecar.

Left: an IMU chip package with a pin-1 dot and the datasheet x/y/z axes printed
on it. Right: a device (phone-like slab) carrying the SAME axes as its body
frame. A "mount" arrow between them makes the point: the chip's printed axes
ARE the body axes once the part is mounted, so mounting is choosing that
alignment.

Run:  python3 figures/01_sensor_axes.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_sensor_axes"

BODY = r"""
\begin{tikzpicture}[bookiso]
  % =============================== LEFT: the IMU chip package ===============
  \begin{scope}[xshift=-3.4cm]
    \imuchip{-0.75}{-0.75}{-0.42}{1.5}
    % Dedicated upper-left lane: pin label never touches the package outline.
    \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
      \node[font=\footnotesize, figink, anchor=east] at (-1.45,1.05) {pin 1};
      \draw[figgray, thin] (-1.35,1.05) -- (-0.851,0.385);
    \end{scope}
    % datasheet axes printed on the chip (rooted at top-face centre)
    \isoaxis{bookblue}{0}{0}{-0.42}{1.7}{0}{-0.42}
    \node[kitlabel, bookblue] at (1.95,0.02,-0.42) {$x$};
    \isoaxis{bookgreen}{0}{0}{-0.42}{0}{1.35}{-0.42}
    \node[kitlabel, bookgreen] at (0,1.6,-0.42) {$y$};
    \isoaxis{bookred}{0}{0}{-0.42}{0}{0}{1.15}
    \node[kitlabel, bookred] at (0.02,0,1.4) {$z$};
    \node[font=\footnotesize, figink, align=center, anchor=north] at (-0.1,-1.5,1.15)
      {IMU package\\ (datasheet axes)};
  \end{scope}

  % =============================== RIGHT: the mounted device ================
  \begin{scope}[xshift=3.5cm]
    \isoslab{-1.25}{-0.7}{-0.4}{2.5}{1.4}{0.4}{figslate!14}{figslate!30}
    \fill[figslate!7] (-1.0,-0.5,-0.4) -- (1.0,-0.5,-0.4) -- (1.0,0.5,-0.4) -- (-1.0,0.5,-0.4) -- cycle;
    \draw[kitedge, figslate!55] (-1.0,-0.5,-0.4) -- (1.0,-0.5,-0.4) -- (1.0,0.5,-0.4) -- (-1.0,0.5,-0.4) -- cycle;
    % the SAME axes, now the body frame
    \isoaxis{bookblue}{0}{0}{-0.4}{2.4}{0}{-0.4}
    \node[kitlabel, bookblue] at (2.65,0.02,-0.4) {$x$};
    \isoaxis{bookgreen}{0}{0}{-0.4}{0}{1.75}{-0.4}
    \node[kitlabel, bookgreen] at (0,2.0,-0.4) {$y$};
    \isoaxis{bookred}{0}{0}{-0.4}{0}{0}{1.55}
    \node[kitlabel, bookred] at (0.02,0,1.8) {$z$};
    \node[font=\footnotesize, figink, align=center, anchor=north] at (-0.1,-1.55,1.55)
      {device body\\ (body frame)};
  \end{scope}

  % =============================== MIDDLE: mount arrow ======================
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \draw[-{Latex[length=3mm,width=2.4mm]}, figink, line width=1.5pt] (-0.95,0.15) -- (1.0,0.15);
    \node[font=\footnotesize\bfseries, figink] at (0.03,0.7) {mount};
    \node[font=\footnotesize, figgray, align=center] at (0.03,-0.55)
      {printed axes\\ become body axes};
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
                "+ tikzstyle.tex; no numeric data. IMU package datasheet x/y/z + pin-1 "
                "becoming the device body frame once mounted.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
