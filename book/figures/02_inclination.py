"""Figure: what magnetic INCLINATION (dip angle) is, and its range
(fig:mag-inclination), the sec:magcal-detection concept illustration.

CONCEPT DIAGRAM — no dataset. Line-art schematic composed here (my
illustration wing), palette-matched via tikzstyle.tex. Provenance kind =
schematic/synthetic; the caption need not disclose (it is a definitional
diagram, not data masquerading as measurement).

Two parts in one figure:
  LEFT (definition) — a side elevation. The local horizontal plane (edge-on)
  is the reference; the Earth's field vector B tilts into the ground at the
  dip angle I, drawn as an arc from the horizontal down to B (the hero,
  teal). Its horizontal component B_H points toward magnetic north; its
  vertical component B_V points down. The down / gravity arrow (coral) is
  drawn with a right-angle marker at the origin: the local horizontal is
  perpendicular to down, and the accelerometer's gravity vector is what
  supplies that down (the sec:magcal-detection point that an inclination
  check needs a down vector). The complement arc 90-I between B and down
  makes that relation explicit: I (from horizontal) + (90-I) (to down) = 90.

  RIGHT (range) — a quarter Earth from equator to pole, with the LOCAL field
  vector drawn at three magnetic latitudes. Dip steepens from ~0 deg at the
  equator (field along the surface) through ~68 deg at mid-latitudes (the
  book's Berlin/Seattle regime) to 90 deg at the pole (field straight into
  the ground). Latitudes/dips follow tan I = 2 tan(lambda), so 68 deg sits
  near lambda ~ 52 deg (Berlin). This is what dip "looks like" across the
  globe, not one static angle.

PHYSICS figure (magnetic geometry) -> needs imu-mems (Ivy) domain sign-off:
dip measured from the local horizontal, field points down-and-north (into
the ground) in the N hemisphere, dip 0 at equator -> 90 at pole, relation to
gravity/down. Vista visual-gates it.

Run:  python3 figures/02_inclination.py
"""
import numpy as np
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "02_inclination"

# ── LEFT panel: definition geometry (cm) ─────────────────────────────────
I_MAIN = 50.0                       # a clean, legible generic dip for the def.
L_B = 4.3                           # field-vector length
qx, qy = L_B * np.cos(np.radians(I_MAIN)), -L_B * np.sin(np.radians(I_MAIN))
px = qx                             # foot of the vertical component on horizon
r_dip = 1.25                        # dip-arc radius
r_comp = 0.85                       # complement-arc radius
i_lab_x, i_lab_y = 1.55 * np.cos(np.radians(25)), -1.55 * np.sin(np.radians(25))

# ── RIGHT panel: quarter-Earth range (globe scope, cm) ───────────────────
R = 2.2
LARR = 0.98                         # field-arrow length at each latitude
lats = [0.0, 52.0, 90.0]           # magnetic latitude of each sample point
lat_tags = ["equator", "mid-latitude", "pole"]
globe = []
for L, tag in zip(lats, lat_tags):
    Lr = np.radians(L)
    S = np.array([R * np.cos(Lr), R * np.sin(Lr)])          # surface point
    t = np.array([-np.sin(Lr), np.cos(Lr)])                 # poleward tangent
    rin = np.array([-np.cos(Lr), -np.sin(Lr)])              # inward radial = down
    I = np.degrees(np.arctan2(2 * np.tan(Lr), 1.0)) if L < 89.9 else 90.0
    Ir = np.radians(I)
    fvec = np.cos(Ir) * t + np.sin(Ir) * rin                # field direction
    H = S + LARR * fvec                                     # arrow head
    tang0, tang1 = S - 0.55 * t, S + 0.55 * t               # local-horizon dash
    ang_t = np.degrees(np.arctan2(t[1], t[0]))
    ang_f = np.degrees(np.arctan2(fvec[1], fvec[0]))
    globe.append(dict(tag=tag, I=I, S=S, H=H, t0=tang0, t1=tang1,
                      ang_t=ang_t, ang_f=ang_f))


def pt(a):
    return f"({a[0]:.3f},{a[1]:.3f})"


# arcs for the globe dip angles (skip equator: dip 0). Start point computed
# here (S + r*[cos a0, sin a0]); angle sweep wrapped to the short direction.
def dip_arc(g):
    if g["I"] < 1:
        return ""
    a0 = g["ang_t"]
    delta = ((g["ang_f"] - a0 + 180) % 360) - 180
    a1 = a0 + delta
    r = 0.42
    start = g["S"] + r * np.array([np.cos(np.radians(a0)), np.sin(np.radians(a0))])
    return (rf"\draw[figteal,line width=0.7pt] {pt(start)} "
            rf"arc[start angle={a0:.1f},end angle={a1:.1f},radius={r}];")


GLOBE_LINES = []
# light Earth body + surface arc + axis
GLOBE_LINES.append(
    rf"\fill[figgray!7] (0,0) -- ({R},0) arc[start angle=0,end angle=90,"
    rf"radius={R}] -- cycle;")
GLOBE_LINES.append(
    rf"\draw[figgray,line width=1.1pt] ({R},0) arc[start angle=0,end angle=90,"
    rf"radius={R}];")
GLOBE_LINES.append(rf"\draw[figgray!55,dashed,line width=0.4pt] (0,0) -- (0,{R+0.35});")
GLOBE_LINES.append(rf"\fill[figgray] (0,0) circle (0.03);")
GLOBE_LINES.append(rf"\node[figgray,font=\scriptsize,anchor=north] at ({R},-0.08) {{equator}};")
GLOBE_LINES.append(rf"\node[figgray,font=\scriptsize,anchor=south] at (0,{R+0.33}) {{N pole}};")
for g in globe:
    # local-horizon tangent dash
    GLOBE_LINES.append(
        rf"\draw[figgray!70,dashed,line width=0.45pt] {pt(g['t0'])} -- {pt(g['t1'])};")
    # field vector
    GLOBE_LINES.append(
        rf"\draw[figslate,line width=1.5pt,-{{Latex[length=2mm]}}] "
        rf"{pt(g['S'])} -- {pt(g['H'])};")
    GLOBE_LINES.append(dip_arc(g))
# per-point labels, hand-placed in clear space (outside the arc, off arrows)
GLOBE_LINES.append(
    r"\node[figteal,font=\scriptsize,anchor=west] at "
    rf"({globe[0]['S'][0]+0.16:.3f},{globe[0]['S'][1]+0.50:.3f}) "
    r"{$I\!\approx\!0^\circ$};")
GLOBE_LINES.append(
    r"\node[figteal,font=\scriptsize,anchor=south west] at "
    rf"({globe[1]['S'][0]+0.14:.3f},{globe[1]['S'][1]+0.20:.3f}) "
    r"{$I\!\approx\!68^\circ$};")
GLOBE_LINES.append(
    r"\node[figteal,font=\scriptsize,anchor=east] at "
    rf"({globe[2]['S'][0]-0.16:.3f},{globe[2]['S'][1]-0.55:.3f}) "
    r"{$I\!\approx\!90^\circ$};")
GLOBE = "\n".join(GLOBE_LINES)

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.4mm]}}]

  %% ================= LEFT: definition =================
  % faint ground below the local horizon
  \fill[figgray!6] (-1.35,0) rectangle (5.35,-4.35);
  % local horizontal (surface), edge-on
  \draw[figgray,line width=1.0pt] (-1.35,0) -- (5.35,0);
  \node[figgray,font=\scriptsize,anchor=south west] at (-1.33,0.26)
    {{local horizontal (surface)}};
  \node[figgray,font=\scriptsize,anchor=south] at (4.15,0.05)
    {{magnetic north $\rightarrow$}};

  % down / gravity
  \draw[figcoral,line width=1.4pt,->] (0,0) -- (0,-1.75);
  \node[figcoral,font=\footnotesize,anchor=north,align=center] at (0.02,-1.9)
    {{down\\(gravity $\bm{{g}}$)}};
  % right-angle marker: horizontal perp down. Drawn on the -x (left) side of
  % the horizon so the slate B vector (which lies in the +x,-y wedge) never
  % clips it -- B bisects the +x horizontal-to-down quadrant, so a marker there
  % is unavoidably crossed (Vista occlusion fix).
  \draw[figgray,line width=0.6pt] (-0.32,0) -- (-0.32,-0.32) -- (0,-0.32);
  % tie-in note with leader to the right-angle marker
  \node[figgray,font=\scriptsize,anchor=south west,align=left] at (-1.25,1.0)
    {{horizontal $\perp$ down\\(from the accelerometer)}};
  \draw[figgray!70,line width=0.4pt] (-1.25,0.90) -- (-1.55,0.90) -- (-1.55,-0.16) -- (-0.16,-0.16);

  % vertical component B_V (dashed) + horizontal component B_H
  \draw[figgray,dashed,line width=0.7pt] ({px:.3f},0) -- ({qx:.3f},{qy:.3f});
  \node[figgray,font=\footnotesize,anchor=west] at ({qx+0.12:.3f},{qy/2:.3f})
    {{$B_V$}};
  \node[figgray,font=\footnotesize,anchor=north] at (2.0,-0.16)
    {{$B_H$}};

  % dip angle I (hero) + complement 90-I to the down vector
  \draw[figteal,line width=1.1pt] (1.25,0)
    arc[start angle=0,end angle=-{I_MAIN},radius={r_dip}];
  \node[figteal,font=\normalsize\bfseries] at ({i_lab_x:.3f},{i_lab_y:.3f}) {{$I$}};
  \node[figteal,font=\scriptsize,anchor=west] at (3.15,-0.75)
    {{inclination (dip)}};
  \draw[figamber,line width=0.7pt] ({r_comp*np.cos(np.radians(I_MAIN)):.3f},{-r_comp*np.sin(np.radians(I_MAIN)):.3f})
    arc[start angle=-{I_MAIN},end angle=-90,radius={r_comp}];
  \node[figamber,font=\scriptsize,anchor=north] at (-0.55,-1.02) {{$90^\circ\!-\!I$}};

  % field vector B (bold) + label
  \draw[figslate,line width=1.9pt,->] (0,0) -- ({qx:.3f},{qy:.3f});
  \node[figslate,font=\footnotesize,anchor=north west,align=left]
    at ({qx+0.1:.3f},{qy+0.05:.3f})
    {{$\bm{{B}}$, Earth's field\\{{\scriptsize points down \& north,}}\\{{\scriptsize into the ground}}}};

  %% ================= RIGHT: range across latitude =================
  \begin{{scope}}[xshift=8.35cm,yshift=-1.95cm]
    \node[figink,font=\footnotesize\bfseries,anchor=south] at ({R/2:.2f},{R+0.62:.2f})
      {{dip steepens toward the poles}};
{GLOBE}
  \end{{scope}}
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "schematic",
        "note": "conceptual TikZ line-art diagram of magnetic INCLINATION (dip): "
                "LEFT a side-elevation definition (field vector B dipping into the "
                "ground at angle I below the local horizontal, horizontal/vertical "
                "components B_H toward magnetic north and B_V, the down/gravity "
                "vector with a right-angle marker showing horizontal perp down and "
                "the complement 90-I tying B to the vertical the accelerometer "
                "senses); RIGHT a quarter-Earth showing dip vary with latitude "
                "0 deg (equator) -> ~68 deg (mid-lat, Berlin regime) -> 90 deg "
                "(pole), latitudes/dips from tan I = 2 tan(lambda). No dataset; a "
                "definitional geometry figure. Asserts magnetic-field geometry -> "
                "needs imu-mems domain sign-off (dip from horizontal, field into "
                "ground in N hemisphere, equator->pole progression, gravity relation).",
    },
    seed=None,
    params={
        "def_dip_deg": I_MAIN,
        "globe_latitudes_deg": lats,
        "globe_dips_deg": [round(float(g["I"]), 1) for g in globe],
        "dip_latitude_relation": "tan I = 2 tan(lambda)",
        "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex",
    },
)
