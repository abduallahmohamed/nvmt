"""Illustration: the NED navigation frame on a local tangent plane
(fig:ned-frame).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and the isometric convention it defines (world +x up-right = North, +y
down-right = East, +z straight down = Down). No numeric data: the "source" is
this TikZ code + the kit + tikzstyle.tex, recorded in the .prov.json sidecar
per the mandatory figure-provenance ruling.

Shows the local tangent plane pinned at the start point, the right-handed
N/E/D axes, and gravity as a thin companion arrow lying ALONG +Down (the nav
frame's g^n = (0,0,+g)), with the handedness note N x E = D.

DESIGN (2026-07-06 redraw, per Maestro post-ned-frame ruling):
- Start point sits at the plane's near-front corner so N and E span the plane
  receding up/right and the D axis drops in the CLEAR below the plane's front
  edge -- structurally avoiding the "arrow slices through the plane" failure.
- OCCLUSION: the short segment of D (and of gravity) that passes under the
  tangent plane is drawn dashed = hidden line; the visible part below the front
  edge is bold/solid. Each vertical arrow is BROKEN at the plane edge, never
  drawn straight through the surface uncut.
- Gravity is NOT a separate stray arrow: it is a thin coral companion
  immediately beside D, same origin height, same +Down direction -> reads as
  "gravity is along Down". The free-floating black arrow of the prior version
  is gone.
- ONE clean Earth-surface arc (not three stacked); D/gravity end above it, so
  nothing crosses it messily.

Run:  python3 figures/01_ned_frame.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_ned_frame"

BODY = r"""
\begin{tikzpicture}[bookiso]
  % ===== BACK: single Earth-surface arc (screen coords, beneath everything) ==
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \draw[figgray, line width=0.8pt] (-3.9,-2.30) arc (201:339:4.6cm and 1.85cm);
    \node[figgray, font=\footnotesize] at (2.70,-3.80) {Earth's surface};
  \end{scope}

  % ===== local tangent plane at z=0 (start point at its near-front corner) ===
  \groundplane{-0.5}{-0.5}{3.2}{3.2}{figslate!13}

  % ===== N and E axes -- lie IN the plane, drawn on top of the surface ========
  \isoaxis{bookblue}{0}{0}{0}{3.5}{0}{0}
  \node[kitlabel, bookblue] at (3.92,0,0) {$N$};
  \isoaxis{bookgreen}{0}{0}{0}{0}{3.5}{0}
  \node[kitlabel, bookgreen] at (0,3.95,0) {$E$};

  % ===== D axis: hidden stub under the plane (dashed) + visible bold below ====
  \draw[figcoral, line width=0.9pt, dash pattern=on 2.2pt off 1.8pt]
        (0,0,0) -- (0,0,0.39);
  \isoaxis{figcoral}{0}{0}{0.39}{0}{0}{2.62}
  \node[kitlabel, figcoral] at (0,0,2.98) {$D$};

  % ===== gravity: thin companion ALONG +Down, immediately beside D ===========
  \draw[figcoral!80, line width=0.5pt, dash pattern=on 1.8pt off 1.6pt]
        (0,0.22,0) -- (0,0.22,0.39);
  \draw[-{Latex[length=2.0mm,width=1.4mm]}, figcoral!80, line width=0.5pt]
        (0,0.22,0.39) -- (0,0.22,2.34);

  % ===== start-point dot (on the plane) ======================================
  \fill[figink] (0,0,0) circle (2.0pt);

  % ===== right-hand curl: N sweeps to E about D ==============================
  \rhcurl{0}{0}{0.40}{0.50}

  % ===== free-placed labels (screen coords, each in a clear pocket) ==========
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    % start point -- upper-left of the dot, short leader down to it
    \node[figink, font=\footnotesize, anchor=south east] at (-0.30,0.52) {start point};
    \draw[figink, line width=0.3pt] (-0.33,0.47) -- (-0.04,0.03);
    % gravity -- to the right of the gravity arrow, short leader onto it
    \node[figcoral, font=\footnotesize, align=left, anchor=west] at (0.92,-1.78)
      {gravity\\[-0.5pt] $\bm{g}^{\mathrm{n}}\!=\!(0,0,{+}g)$};
    \draw[figcoral!70, line width=0.3pt] (0.88,-1.72) -- (0.33,-1.55);
    % handedness note -- adjacent to (left of) the curl, not floating far off
    \node[figcoral, font=\footnotesize, anchor=east] at (-0.20,-1.02)
      {right-handed: $N\times E=D$};
    % surface identity -- inside the plane, between N and E, clear of both
    \node[figslate, font=\footnotesize] at (2.65,0.03) {local tangent plane};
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
                "+ tikzstyle.tex; no numeric data. NED navigation frame on a local "
                "tangent plane: right-handed N/E/D (N x E = D), gravity g^n=(0,0,+g) "
                "drawn as a thin companion arrow ALONG +Down beside the D axis; D and "
                "gravity broken (dashed) where they pass under the plane (occlusion).",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
