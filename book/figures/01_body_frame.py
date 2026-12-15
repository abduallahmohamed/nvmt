"""Illustration: the FRD body frame on a device, with the right-hand rule
(fig:body-frame).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and its isometric convention (world +x up-right = Forward, +y down-right =
Right, +z straight down = Down). No numeric data; provenance is the TikZ code
+ kit + tikzstyle.tex, recorded in the .prov.json sidecar.

Shows a stylized device (phone-like slab) with the right-handed FRD axes rooted
at its centre -- x forward, y right, z down through the bottom -- and a
right-hand-rule curl (fingers sweep x to y, thumb along z) fixing the sign of a
positive rotation.

Run:  python3 figures/01_body_frame.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_body_frame"

BODY = r"""
\begin{tikzpicture}[bookiso]
  % ---- stylized device (phone-like slab); top face at z=-0.4, height 0.4 ----
  \isoslab{-1.25}{-0.7}{-0.4}{2.5}{1.4}{0.4}{figslate!14}{figslate!30}
  % screen inset on the top face (z=-0.4), lighter, to read as a device
  \fill[figslate!7] (-1.0,-0.5,-0.4) -- (1.0,-0.5,-0.4) -- (1.0,0.5,-0.4) -- (-1.0,0.5,-0.4) -- cycle;
  \draw[kitedge, figslate!55] (-1.0,-0.5,-0.4) -- (1.0,-0.5,-0.4) -- (1.0,0.5,-0.4) -- (-1.0,0.5,-0.4) -- cycle;

  % ---- right-handed FRD axes, rooted at the top-face centre ----
  \isoaxis{bookblue}{0}{0}{-0.4}{2.7}{0}{-0.4}
  \node[kitlabel, bookblue, align=left, anchor=west] at (3.05,0,-0.4) {$x$\\[-1pt]\footnotesize forward};
  \isoaxis{bookgreen}{0}{0}{-0.4}{0}{2.0}{-0.4}
  \node[kitlabel, bookgreen, align=center] at (0,2.45,-0.4) {$y$\\[-1pt]\footnotesize right};
  \isoaxis{bookred}{0}{0}{-0.4}{0}{0}{1.9}
  \node[kitlabel, bookred, align=center] at (0.02,0,2.2) {$z$\\[-1pt]\footnotesize down};

  % ---- right-hand-rule curl about +z: fingers sweep x -> y ----
  \rhcurl{0}{0}{1.05}{0.8}
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \node[font=\footnotesize, bookred, anchor=west] at (1.25,-1.55) {positive rotation};
    \draw[figgray, thin] (1.15,-1.55) -- (0.72,-1.35);
  \end{scope}

  % ---- the rule, stated in clear space (upper-left) ----
  \node[font=\footnotesize, figink, align=left, anchor=south east] at (-1.9,-1.2,-0.4)
    {\textbf{right-hand rule}\\ fingers curl $x\!\to\!y$,\\ thumb points along $z$\\ ($x\times y=z$)};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ) via book/figures/illustration_kit.tex "
                "+ tikzstyle.tex; no numeric data. FRD body frame (x fwd, y right, "
                "z down) on a device, right-handed, with a right-hand-rule curl.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
