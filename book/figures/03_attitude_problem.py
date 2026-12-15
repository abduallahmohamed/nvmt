"""Illustration: the attitude problem in one picture (fig:af-attitude-problem),
sec:af-problem.

TikZ line-art via the shared illustration KIT (illustration_kit.tex) + its
isometric convention, reusing the Ch1 frame style (fig:ned-frame /
fig:body-frame) so the cast stays consistent book-wide. No numeric data;
provenance is the TikZ code + kit, recorded in the sidecar.

Shows the Earth-fixed NED navigation frame (N/E/D, muted, on a local-horizontal
ground plane) and, offset from it, a tilted device carrying its FRD body frame
(x/y/z, accent) rotated relative to NED. A curved arrow labels the rotation
between them as the unit quaternion q (Hamilton, scalar-first, rotating body to
navigation) -- exactly the quantity the attitude filter estimates.

The body-frame axes are a genuine SO(3) rotation of NED (yaw 15, pitch 15,
roll 40 deg) computed here and drawn via the kit's isometric projection, so the
tilt is a real rotation, not eyeballed. The angles are chosen so the three body
axes project to well-separated screen directions (>= ~70 deg apart) while
z-body still points generally down (the FRD frame stays readable).

Run:  python3 figures/03_attitude_problem.py
"""
import numpy as np
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "03_attitude_problem"

# ---- a real SO(3) body rotation (illustrative attitude) ----
yaw, pitch, roll = np.radians([15.0, 15.0, 40.0])
Rz = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
Ry = np.array([[np.cos(pitch), 0, np.sin(pitch)], [0, 1, 0], [-np.sin(pitch), 0, np.cos(pitch)]])
Rx = np.array([[1, 0, 0], [0, np.cos(roll), -np.sin(roll)], [0, np.sin(roll), np.cos(roll)]])
R = Rz @ Ry @ Rx                                  # body -> world (nav)

O_dev = np.array([1.15, 2.55, -1.75])             # device origin (world)
Lb = 1.75                                         # body axis length
xb, yb, zb = R[:, 0], R[:, 1], R[:, 2]            # body axes in world coords

# device card: a rectangle in the body x-y plane, centred at O_dev
c = [O_dev + sx * 0.78 * xb + sy * 0.52 * yb for sx, sy in
     [(+1, +1), (+1, -1), (-1, -1), (-1, +1)]]


def w(v):  # world-coord tuple for TikZ (x,y,z)
    return f"({v[0]:.3f},{v[1]:.3f},{v[2]:.3f})"


# bookiso screen projection (for the abstract q-arrow drawn in screen space)
def scr(v):
    return (0.80 * v[0] + 0.92 * v[1], 0.45 * v[0] - 0.38 * v[1] - 1.00 * v[2])


s_nav, s_dev = scr(np.zeros(3)), scr(O_dev)

bx_tip, by_tip, bz_tip = O_dev + Lb * xb, O_dev + Lb * yb, O_dev + Lb * zb

BODY = rf"""
\begin{{tikzpicture}}[bookiso, >={{Latex[length=2.4mm]}}]

  %% ===== NED navigation frame (the Earth-fixed reference) =====
  \isoaxis{{figgray}}{{0}}{{0}}{{0}}{{0}}{{0}}{{1.7}}
  % D lies behind the ground plane; its hidden shaft is occluded.
  % local-horizontal plane: soft SAGE tint + depth gradient (warm, subordinate)
  \shade[top color=figsage!17, bottom color=figsage!4]
    (-1.0,-1.0,0) -- (2.0,-1.0,0) -- (2.0,2.0,0) -- (-1.0,2.0,0) -- cycle;
  \draw[kitedge] (-1.0,-1.0,0) -- (2.0,-1.0,0) -- (2.0,2.0,0) -- (-1.0,2.0,0) -- cycle;
  \node[font=\scriptsize, figgray, anchor=north east] at (-1.15,-1.10,0) {{local horizontal}};
  \isoaxis{{figgray}}{{0}}{{0}}{{0}}{{2.0}}{{0}}{{0}}
  \node[kitlabel, figgray] at (2.25,0.1,0) {{N}};
  \isoaxis{{figgray}}{{0}}{{0}}{{0}}{{0}}{{2.0}}{{0}}
  \node[kitlabel, figgray] at (0,2.25,0) {{E}};

  \node[kitlabel, figgray] at (0.02,-0.02,1.95) {{D}};
  \node[font=\footnotesize\bfseries, figgray, anchor=north, xshift=8pt] at (0.4,1.2,0.9)
    {{NED (navigation)}};

  %% ===== the device, carrying its FRD body frame (rotated) =====
  % device card in the body x-y plane
  \fill[figslate!16] {w(c[0])} -- {w(c[1])} -- {w(c[2])} -- {w(c[3])} -- cycle;
  \draw[kitedge, figslate!60] {w(c[0])} -- {w(c[1])} -- {w(c[2])} -- {w(c[3])} -- cycle;
  % FRD body triad rooted at the device centre
  \isoaxis{{bookblue}}{{{O_dev[0]:.3f}}}{{{O_dev[1]:.3f}}}{{{O_dev[2]:.3f}}}{{{bx_tip[0]:.3f}}}{{{bx_tip[1]:.3f}}}{{{bx_tip[2]:.3f}}}
  \node[kitlabel, bookblue] at {w(O_dev + (Lb+0.28)*xb)} {{$x$}};
  \isoaxis{{bookgreen}}{{{O_dev[0]:.3f}}}{{{O_dev[1]:.3f}}}{{{O_dev[2]:.3f}}}{{{by_tip[0]:.3f}}}{{{by_tip[1]:.3f}}}{{{by_tip[2]:.3f}}}
  \node[kitlabel, bookgreen] at {w(O_dev + (Lb+0.28)*yb)} {{$y$}};
  \isoaxis{{bookred}}{{{O_dev[0]:.3f}}}{{{O_dev[1]:.3f}}}{{{O_dev[2]:.3f}}}{{{bz_tip[0]:.3f}}}{{{bz_tip[1]:.3f}}}{{{bz_tip[2]:.3f}}}
  \node[kitlabel, bookred, anchor=east, xshift=-4pt, yshift=5pt] at {w(O_dev + (Lb+0.28)*zb)} {{$z$}};
  \node[font=\footnotesize\bfseries, figslate, anchor=south, yshift=7pt] at {w(O_dev + 0.2*xb - 1.15*zb)}
    {{FRD (body)}};

  %% ===== the rotation q, drawn as an abstract connector in screen space =====
  % q connector in AMBER (distinct from the blue/green/coral body triad -- the
  % body z-axis is bookred=figcoral, so the rotation arrow must not also be coral)
  \begin{{scope}}[x={{(1cm,0)}}, y={{(0cm,1cm)}}]
    % arc peaks in the clear top strip, well above the N axis + ground plane.
    % Arrowhead at the NAV end (path start) so the arrow direction and the
    % "body -> nav" label AGREE (q rotates body to nav, Hamilton; Kalman ITEM B).
    \draw[{{Latex[length=2.8mm]}}-, figamber, line width=1.7pt]
      ({s_nav[0]+0.60:.3f},{s_nav[1]+0.90:.3f})
      .. controls ({(s_nav[0]+s_dev[0])/2-0.35:.3f},{max(s_nav[1],s_dev[1])+1.75:.3f})
      and ({s_dev[0]-0.85:.3f},{s_dev[1]+0.95:.3f})
      .. ({s_dev[0]-0.55:.3f},{s_dev[1]+0.12:.3f});
    \node[figamber, font=\large\bfseries]
      at ({(s_nav[0]+s_dev[0])/2-0.55:.3f},{max(s_nav[1],s_dev[1])+1.62:.3f}) {{$\bm{{q}}$}};
    \node[figgray, font=\scriptsize, align=left, anchor=west]
      at ({(s_nav[0]+s_dev[0])/2-0.30:.3f},{max(s_nav[1],s_dev[1])+1.68:.3f})
      {{rotation body $\to$ nav\\(what the filter estimates)}};
  \end{{scope}}
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ) via illustration_kit.tex + "
                "tikzstyle.tex; no measured data. The NED navigation frame (N/E/D) "
                "and a tilted device carrying its FRD body frame (x/y/z), rotated "
                "by an illustrative SO(3) attitude (yaw 15, pitch 15, roll 40 deg, "
                "computed not eyeballed), with the rotation labeled as the unit "
                "quaternion q (Hamilton, scalar-first, body->nav). Concept/physics "
                "figure -> sensor-fusion (Kalman) domain sign-off, they own Ch3.",
    },
    seed=None,
    params={"attitude_deg_zyx": [15.0, 15.0, 40.0],
            "convention": "Hamilton scalar-first, q rotates body->nav",
            "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
